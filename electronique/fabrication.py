"""Les fichiers que demande le fabricant (JLCPCB), et leur contrôle. Porté de thyra.

    python3 electronique/fabrication.py             # écrit l’archive et le dessin de la carte
    python3 electronique/fabrication.py --verifier  # DRC, puis compare au fichier commité

Dans ``docs-site/static/electronique/fabrication/`` :

- ``eumaios-gerbers.zip`` : les couches et les perçages, tirés de
  ``eumaios.kicad_pcb`` par ``kicad-cli`` ; dates retirées, donc reproductible ;
- ``eumaios-composants.csv`` : les composants, avec l’article de chacun au
  catalogue du fabricant (« BOM ») ;
- ``eumaios-positions.csv`` : où et dans quel sens les poser (« CPL ») ;
- ``carte-dessus.svg`` : la carte vue des composants, pour la page ;
- ``fabrication.json`` : cotes, trous de vis, hauteurs, place de chaque
  connecteur et de ses bornes, articles et stocks. Les plans le relisent.

Les CSV et le JSON ne demandent pas KiCad : ``generer.py`` les écrit.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
import tempfile
import zipfile
from pathlib import Path

import carte
import dissipation
import implantation
import pcb
from catalogue import ARTICLES, DATE_RELEVE
from exporter import DEPOT, LIVRABLES, _kicad_cli, normaliser_svg
from implantation import HAUTEUR, LARGEUR, PIECES, VIS, Piece

DOSSIER = LIVRABLES / "fabrication"
NOM_JSON = "fabrication.json"
GERBERS, COMPOSANTS, POSITIONS = (f"{pcb.NOM}-{quoi}" for quoi in ("gerbers.zip", "composants.csv", "positions.csv"))
DESSIN = "carte-dessus.svg"
COUCHES = ("F.Cu", "B.Cu", "F.Mask", "B.Mask", "F.Paste", "B.Paste", "F.SilkS", "B.SilkS", "Edge.Cuts")

# Le zéro d’un boîtier n’est pas tourné pareil dans KiCad et chez le fabricant :
# degrés à ajouter. Calculés en superposant nos pastilles à celles de son
# catalogue, article par article, le 15 décembre 2026, et contrôlés dans son
# aperçu le 16 (``tests/test_commande.py`` retient les listes contrôlées).
ROTATIONS = {
    "SOT-23": 180, "SOT-23-5": 180, "SOT-583-8": 180, "SOT-363_SC-70-6": 180, "LED_0603_1608Metric": 180,
    **{f"PinHeader_1x0{n}_P2.54mm_Vertical": 270 for n in (2, 3, 4, 6)}, "PinSocket_1x08_P2.54mm_Vertical": 270,
    "SOIC-8_3.9x4.9mm_P1.27mm": 270, "SOIC-14_3.9x8.7mm_P1.27mm": 270, "SOIC-16_3.9x9.9mm_P1.27mm": 270,
    "SOIC-16W_7.5x10.3mm_P1.27mm": 270, "TSSOP-24_4.4x7.8mm_P0.65mm": 270, "SOT-23-6": 270,
    "Texas_RVA_VQFN-16-1EP_3.5x3.5mm_P0.5mm_EP2.14x2.14mm_ThermalVias": 270,
    "VQFN-24-1EP_4x4mm_P0.5mm_EP2.45x2.45mm_ThermalVias": 270,
}


def _ordre(reference: str) -> tuple[str, int]:
    lettres, chiffres = re.fullmatch(r"([A-Z]+)(\d+)", reference).groups()
    return lettres, int(chiffres)


PIECES_TRIEES = tuple(sorted(PIECES, key=lambda p: _ordre(p.reference)))


def _csv(lignes: list[tuple]) -> str:
    sortie = io.StringIO()
    csv.writer(sortie, lineterminator="\n").writerows(lignes)
    return sortie.getvalue()


def par_article() -> dict[str, list[str]]:
    groupes: dict[str, list[str]] = {}
    for p in PIECES_TRIEES:
        groupes.setdefault(p.article, []).append(p.reference)
    return groupes


def composants_csv() -> str:
    """La liste des composants, aux noms de colonnes que le fabricant reconnaît."""
    lignes = [("Comment", "Designator", "Footprint", "LCSC Part #")]
    for article, refs in par_article().items():
        a = ARTICLES[article]
        boitier = a.boitier.translate(str.maketrans({"×": "x", "Ø": "D", "à": "a", "é": "e"}))  # son site abîme ces signes
        lignes.append((a.modele, ",".join(refs), boitier, a.code))
    return _csv(lignes)


def rotation(p: Piece) -> int:
    return (p.angle + ROTATIONS.get(p.empreinte, 0)) % 360


def positions_csv() -> str:
    """Le centre de chaque composant, en mm depuis le coin bas gauche de la
    carte vue du dessus : l’origine des perçages dans les Gerbers."""
    lignes = [("Designator", "Mid X", "Mid Y", "Layer", "Rotation")]
    for p in PIECES_TRIEES:
        x, y = pcb.centre(p)
        lignes.append((p.reference, f"{x:.3f}mm", f"{y:.3f}mm", "Top", f"{rotation(p)}"))
    return _csv(lignes)


def _bord(p: Piece) -> str:
    x0, x1, y0, y1 = pcb.emprise(p)
    ecarts = {"gauche": x0, "droite": LARGEUR - x1, "bas": y0, "haut": HAUTEUR - y1}
    return min(ecarts, key=ecarts.get)


def _connecteurs() -> list[dict]:
    """Ce qui se branche, et où. P1 et P2 reçoivent la DevKitC-1."""
    lignes = []
    for c in carte.CONNECTEURS:
        p = implantation.piece(c["reference"])
        sur_un_bord = p.reference in implantation.SUR_UN_BORD
        lignes.append({
            "reference": p.reference, "branche": c["branche"], "bord": _bord(p) if sur_un_bord else None,
            "emprise_mm": [round(v, 2) for v in pcb.emprise(p)], "hauteur_mm": p.boitier.hauteur,
            "bornes": [{"nom": b.nom, "x": x, "y": y} for b in p.composant.broches
                       for x, y in [pcb.broche_en(p.reference, b.numero)]],
        })
    return lignes


def description() -> dict:
    """Ce que dit ``fabrication.json``. Repère : mm, depuis le coin bas gauche vu des composants."""
    esp32 = implantation.DEVKITC_1
    return {
        "source": "electronique/implantation.py",
        "avertissement": "Carte jamais commandée ni essayée (version banc-essai).",
        "repere": "mm, depuis le coin bas gauche, vu du côté des composants ; emprise : x0, x1, y0, y1",
        "largeur_mm": LARGEUR, "hauteur_mm": HAUTEUR, "epaisseur_mm": pcb.EPAISSEUR, "couches": 2,
        "face_equipee": "dessus",
        "trous_de_vis": [{"x": x, "y": y, "diametre_mm": 3.2, "vis": "M3"} for x, y in VIS],
        "hauteur_au_dessus_mm": esp32["hauteur_mm"],
        "degagement_dessous_mm": implantation.DEGAGEMENT_DESSOUS_MM,
        "esp32": esp32,
        "connecteurs": _connecteurs(),
        "composants": [{
            "reference": p.reference, "valeur": p.composant.valeur, "role": p.composant.role,
            "article": ARTICLES[p.article].code, "emprise_mm": [round(v, 2) for v in pcb.emprise(p)],
            "hauteur_mm": p.boitier.hauteur, "hauteur_estimee": p.boitier.hauteur_estimee,
        } for p in PIECES_TRIEES],
        "dissipation": dissipation.description(),
        "catalogue": {"fabricant": "JLCPCB", "releve_le": DATE_RELEVE},
        "articles": [{
            "code": ARTICLES[a].code, "modele": ARTICLES[a].modele, "boitier": ARTICLES[a].boitier,
            "stock": ARTICLES[a].stock, "de_base": ARTICLES[a].base, "page": ARTICLES[a].page,
            "stock_a_confirmer": ARTICLES[a].stock_a_confirmer, "remplacant": ARTICLES[a].remplacant or None,
            "references": refs,
        } for a, refs in par_article().items()],
        "fichiers": [GERBERS, COMPOSANTS, POSITIONS],
    }


def fichiers_sans_kicad() -> dict[str, str]:
    """Nom de fichier → contenu, pour tout ce qui ne demande pas ``kicad-cli``."""
    return {NOM_JSON: json.dumps(description(), ensure_ascii=False, indent=2) + "\n",
            COMPOSANTS: composants_csv(), POSITIONS: positions_csv()}


# --- Avec KiCad -------------------------------------------------------------------------

_DATES = (
    (re.compile(r"(CreationDate,)[^*\n]*"), r"\g<1>2026-01-01T00:00:00+00:00"),
    (re.compile(r"(G04 Created by KiCad \(PCBNEW [^)]*\)) date [^*\n]*"), r"\1"),
    (re.compile(r"(; DRILL file \{?KiCad [^}\n]*?\}?) date [^\n]*"), r"\1"),
)
_SOURCE = "{depot}/" + str((pcb.ICI / f"{pcb.NOM}.kicad_pcb").relative_to(DEPOT))


def normaliser(texte: str) -> str:
    """Retire les dates d’un Gerber ou d’un fichier de perçage."""
    for motif, remplacement in _DATES:
        texte = motif.sub(remplacement, texte)
    return texte


def gerbers(docker: bool = False) -> bytes:
    """L’archive à envoyer au fabricant. KiCad remplit d’abord les plans de masse."""
    with tempfile.TemporaryDirectory() as tmp:
        sortie = Path(tmp)
        _kicad_cli(sortie, ["pcb", "export", "gerbers", "--layers", ",".join(COUCHES), "--check-zones",
                            "--use-drill-file-origin", "-o", "{sortie}/", _SOURCE], docker)
        _kicad_cli(sortie, ["pcb", "export", "drill", "--format", "excellon", "--drill-origin", "plot",
                            "--excellon-separate-th", "-o", "{sortie}/", _SOURCE], docker)
        contenus = {f.name: normaliser(f.read_text("utf-8")) for f in sorted(sortie.iterdir())
                    if f.suffix != ".gbrjob"}
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_STORED) as z:
        for nom, texte in contenus.items():
            entree = zipfile.ZipInfo(nom, (2026, 1, 1, 0, 0, 0))
            entree.create_system, entree.external_attr = 3, 0o644 << 16
            z.writestr(entree, texte)
    return archive.getvalue()


def dessin(docker: bool = False) -> bytes:
    """La carte vue de dessus : contour, pastilles et textes imprimés, sur fond blanc."""
    with tempfile.TemporaryDirectory() as tmp:
        _kicad_cli(Path(tmp), ["pcb", "export", "svg", "--layers", "F.Mask,F.SilkS,Edge.Cuts", "--mode-single",
                               "--page-size-mode", "2", "--exclude-drawing-sheet", "--black-and-white",
                               "-o", "{sortie}/" + DESSIN, _SOURCE], docker)
        svg = normaliser_svg((Path(tmp) / DESSIN).read_text("utf-8"))
    svg = re.sub(r'width="[\d.]+mm" height="[\d.]+mm"', f'width="{LARGEUR * 10}" height="{HAUTEUR * 10}"', svg, count=1)
    return svg.replace("</desc>", '</desc>\n<rect width="100%" height="100%" fill="#fff"/>', 1).encode("utf-8")


def fichiers_de_kicad(docker: bool = False) -> dict[str, bytes]:
    return {GERBERS: gerbers(docker), DESSIN: dessin(docker)}


def verifier_drc(docker: bool = False) -> None:
    """Échoue sur la moindre violation : règles de dessin, liaison manquante, ou
    écart entre le circuit et son schéma."""
    with tempfile.TemporaryDirectory() as tmp:
        try:
            _kicad_cli(Path(tmp), ["pcb", "drc", "--severity-all", "--schematic-parity", "--refill-zones",
                                   "--exit-code-violations", "-o", "{sortie}/drc.rpt", _SOURCE], docker)
        except Exception:
            rapport = Path(tmp) / "drc.rpt"
            if rapport.is_file():
                print(rapport.read_text("utf-8"), file=sys.stderr)
            raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--verifier", action="store_true", help="contrôle et compare au lieu d’écrire")
    parser.add_argument("--docker", action="store_true", help="kicad-cli de l’image Docker même s’il est installé")
    args = parser.parse_args(argv)
    if args.verifier:
        verifier_drc(args.docker)
        print("DRC sans violation, tout est relié")
    fichiers = fichiers_de_kicad(args.docker)
    if not args.verifier:
        DOSSIER.mkdir(parents=True, exist_ok=True)
        for nom, contenu in fichiers.items():
            (DOSSIER / nom).write_bytes(contenu)
            print((DOSSIER / nom).relative_to(DEPOT))
        return 0
    differents = [nom for nom, contenu in fichiers.items()
                  if not (DOSSIER / nom).is_file() or (DOSSIER / nom).read_bytes() != contenu]
    for nom in differents:
        print(f"{nom} ne correspond plus à electronique/{pcb.NOM}.kicad_pcb", file=sys.stderr)
    return 1 if differents else 0


if __name__ == "__main__":
    sys.exit(main())
