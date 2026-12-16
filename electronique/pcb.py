"""Écrit le circuit imprimé KiCad (``eumaios.kicad_pcb``) et son projet. Porté de thyra.

Les composants viennent de ``carte.py``, leur place de ``implantation.py``, les
empreintes de ``empreintes.pretty`` et les pistes de ``eumaios.pistes.json``, que
``router.py`` a écrit une fois. Les plans de cuivre ne sont pas remplis dans le
fichier : KiCad les remplit avant chaque contrôle et chaque export
(``fabrication.py``). Dans KiCad, touche B.

Deux générations donnent le même fichier, octet pour octet.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import kicad
from implantation import HAUTEUR, LARGEUR, PIECES, PLANS, SANS_CUIVRE, VIS, Piece, piece, textes
from kicad import Sym, _uuid, ecrire

ICI = Path(__file__).resolve().parent
EMPREINTES = ICI / "empreintes.pretty"
NOM = "eumaios"
PISTES = ICI / f"{NOM}.pistes.json"

VERSION = 20260206  # format des circuits de KiCad 10
X0, Y0 = 50.0, 50.0  # le coin haut gauche de la carte sur la feuille de KiCad
EPAISSEUR = 1.6

# Ce que le fabricant sait faire en deux couches sans supplément, avec de la marge.
ISOLEMENT = 0.2
PISTE_FINE = 0.25
PISTE_MIN = 0.2
TRAVERSEE = (0.6, 0.3)
BORD = 0.3


@dataclass(frozen=True)
class Piste:
    reseau: str
    couche: str  # « F.Cu » (dessus) ou « B.Cu » (dessous)
    largeur: float
    points: tuple[tuple[float, float], ...]


@dataclass(frozen=True)
class Traversee:
    reseau: str
    x: float
    y: float
    diametre: float
    percage: float


# --- Lecture des empreintes ---------------------------------------------------------

_JETON = re.compile(r'"((?:[^"\\]|\\.)*)"|([()])|([^\s()"]+)')


def lire(texte: str) -> list:
    """Une S-expression en listes imbriquées ; un mot nu est un ``Sym``."""
    pile: list[list] = [[]]
    for chaine, parenthese, mot in _JETON.findall(texte):
        if parenthese == "(":
            pile.append([])
        elif parenthese == ")":
            fini = pile.pop()
            pile[-1].append(fini)
        elif mot:
            pile[-1].append(Sym(mot))
        else:
            pile[-1].append(chaine.replace('\\"', '"').replace("\\\\", "\\"))
    return pile[0][0]


@lru_cache(maxsize=None)
def _texte_empreinte(nom: str) -> str:
    return (EMPREINTES / f"{nom}.kicad_mod").read_text("utf-8")


def empreinte(nom: str) -> list:
    return lire(_texte_empreinte(nom))


def enfant(expr: list, cle: str) -> list | None:
    return next((e for e in expr if isinstance(e, list) and e[0] == cle), None)


def pastilles(nom: str) -> list[tuple[str, float, float, float, float, float | None]]:
    """(numéro, x, y, largeur, hauteur, perçage), repère de l’empreinte, y vers le haut."""
    sortie = []
    for e in empreinte(nom):
        if isinstance(e, list) and e[0] == "pad":
            ou, taille, percage = enfant(e, "at"), enfant(e, "size"), enfant(e, "drill")
            sortie.append((str(e[1]), float(ou[1]), -float(ou[2]), float(taille[1]), float(taille[2]),
                           float(percage[-1]) if percage else None))
    return sortie


def _tourner(x: float, y: float, degres: float) -> tuple[float, float]:
    a = math.radians(degres)
    return x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)


def place(p: Piece, x: float, y: float) -> tuple[float, float]:
    """Un point de l’empreinte (y vers le haut), dans le repère de la carte."""
    dx, dy = _tourner(x, y, p.angle)
    return round(p.x + dx, 4), round(p.y + dy, 4)


@dataclass(frozen=True)
class Pastille:
    """Une pastille de cuivre à sa place sur la carte : centre et demi-côtés."""
    reference: str
    numero: str
    reseau: str | None
    x: float
    y: float
    dx: float
    dy: float
    faces: frozenset

    @property
    def cle(self) -> tuple[str, str]:
        return self.reference, self.numero


@lru_cache(maxsize=None)
def pastilles_posees() -> tuple[Pastille, ...]:
    sortie = []
    for p in PIECES:
        for e in empreinte(p.empreinte):
            if not isinstance(e, list) or e[0] != "pad":
                continue
            couches = [str(c) for c in enfant(e, "layers")[1:]]
            traverse = any(c in ("*.Cu", "F&B.Cu") for c in couches)
            faces = {"F.Cu", "B.Cu"} if traverse else {c for c in couches if c in _FACES_CUIVRE}
            if not faces:
                continue
            ou, taille = enfant(e, "at"), enfant(e, "size")
            a = math.radians((float(ou[3]) if len(ou) > 3 else 0) + p.angle)
            l, h = float(taille[1]) / 2, float(taille[2]) / 2
            x, y = place(p, float(ou[1]), -float(ou[2]))
            sortie.append(Pastille(p.reference, str(e[1]), p.reseau(str(e[1])), x, y,
                                   round(abs(l * math.cos(a)) + abs(h * math.sin(a)), 6),
                                   round(abs(l * math.sin(a)) + abs(h * math.cos(a)), 6), frozenset(faces)))
    return tuple(sortie)


def emprise(p: Piece) -> tuple[float, float, float, float]:
    """(x0, x1, y0, y1) : la place réservée à la pièce (« courtyard »)."""
    points = []
    for e in empreinte(p.empreinte):
        couche = enfant(e, "layer") if isinstance(e, list) else None
        if couche is None or not str(couche[1]).endswith(".CrtYd"):
            continue
        if e[0] == "fp_circle":
            c, b = enfant(e, "center"), enfant(e, "end")
            cx, cy = float(c[1]), float(c[2])
            rayon = math.dist((cx, cy), (float(b[1]), float(b[2])))
            points += [(cx - rayon, cy - rayon), (cx + rayon, cy + rayon)]
            continue
        bouts = enfant(e, "pts")[1:] if e[0] == "fp_poly" else [enfant(e, n) for n in ("start", "mid", "end")]
        points += [(float(b[1]), float(b[2])) for b in bouts if b]
    ou = [place(p, x, -y) for x, y in points]
    xs, ys = [x for x, _ in ou], [y for _, y in ou]
    return min(xs), max(xs), min(ys), max(ys)


def centre(p: Piece) -> tuple[float, float]:
    """Le milieu des pastilles : c’est lui que la machine de pose vise."""
    ou = [place(p, x, y) for numero, x, y, *_ in pastilles(p.empreinte) if numero]
    xs, ys = [x for x, _ in ou], [y for _, y in ou]
    return round((min(xs) + max(xs)) / 2, 4), round((min(ys) + max(ys)) / 2, 4)


def broche_en(reference: str, numero: str) -> tuple[float, float]:
    """Où est la première pastille de ce numéro, dans le repère de la carte."""
    p = piece(reference)
    return next(place(p, x, y) for n, x, y, *_ in pastilles(p.empreinte) if n == numero)


# --- Le circuit imprimé --------------------------------------------------------------------

def _xy(x: float, y: float) -> tuple[float, float]:
    return round(X0 + x, 4), round(Y0 + HAUTEUR - y, 4)


def _nom_reseau(reseau: str) -> str:
    """Une étiquette de la feuille racine : KiCad la préfixe de « / »."""
    return f"/{reseau}"


def _reseau_pastille(p: Piece, numero: str) -> str | None:
    broche = next((b for b in p.composant.broches if b.numero == numero), None)
    if broche is None:
        return None
    if broche.reseau is None:
        return f"unconnected-({p.reference}-{broche.nom}-Pad{numero})"
    return _nom_reseau(broche.reseau)


_FACES_CUIVRE = ("F.Cu", "B.Cu")


def _angle(expr: list, angle: float) -> list:
    """L’angle d’une pastille ou d’un texte s’écrit dans le repère de la carte."""
    sortie = []
    for e in expr:
        if isinstance(e, list) and e[0] == "at":
            total = (float(e[3]) if len(e) > 3 else 0) + angle
            e = [e[0], e[1], e[2], total % 360]
        sortie.append(e)
    return sortie


def _poser(p: Piece) -> list:
    """L’empreinte d’une pièce, à sa place, ses pastilles sur leurs réseaux."""
    x, y = _xy(p.x, p.y)
    sortie = [Sym("footprint"), f"eumaios:{p.empreinte}", [Sym("layer"), "F.Cu"],
              [Sym("uuid"), _uuid("empreinte", p.reference)], [Sym("at"), x, y, p.angle % 360]]
    suite = []
    for e in empreinte(p.empreinte)[2:]:
        if not isinstance(e, list) or e[0] in ("version", "generator", "generator_version", "layer"):
            continue
        e = [s for s in e if not (isinstance(s, list) and s[0] == "uuid")]
        if e[0] in ("pad", "fp_text", "property"):
            e = _angle(e, p.angle)
        if e[0] == "property" and e[1] in ("Reference", "Value"):
            e = [e[0], e[1], p.reference if e[1] == "Reference" else p.composant.valeur, *e[3:]]
            if e[1] == "Reference":  # imprimée par ``textes()`` quand elle sert au propriétaire
                e.insert(5, [Sym("hide"), Sym("yes")])
        if e[0] == "pad":
            nom = _reseau_pastille(p, str(e[1]))
            if nom:
                e = [*e, [Sym("net"), nom]]
        suite.append(e)
    suite = [e for e in suite if not (e[0] == "property" and e[1] == "Description")]
    suite.insert(0, [Sym("property"), "Description", p.composant.role, [Sym("at"), 0, 0, p.angle % 360],
                     [Sym("layer"), "F.Fab"], [Sym("hide"), Sym("yes")],
                     [Sym("effects"), [Sym("font"), [Sym("size"), 1.27, 1.27]]]])
    # KiCad veut le lien vers le symbole après les propriétés, avant les dessins.
    rang = next(i for i, e in enumerate(suite) if e[0] == "attr")
    lien = [[Sym("path"), f"/{_uuid('symbole', p.reference)}"], [Sym("sheetname"), "/"],
            [Sym("sheetfile"), f"{NOM}.kicad_sch"]]
    return sortie + suite[:rang] + lien + suite[rang:]


def _trou_de_vis(i: int, x: float, y: float) -> list:
    sortie = [Sym("footprint"), "eumaios:MountingHole_3.2mm_M3", [Sym("layer"), "F.Cu"],
              [Sym("uuid"), _uuid("vis", str(i))], [Sym("at"), *_xy(x, y)]]
    for e in empreinte("MountingHole_3.2mm_M3")[2:]:
        if e[0] in ("version", "generator", "generator_version", "layer"):
            continue
        if e[0] == "property" and e[1] == "Reference":
            e = [e[0], e[1], f"H{i}", *e[3:5], [Sym("hide"), Sym("yes")], *e[5:]]
        if e[0] == "attr":
            e = [*e, Sym("board_only")]
        sortie.append(e)
    return sortie


def _pistes(pistes, traversees) -> list:
    sortie = []
    for i, p in enumerate(pistes):
        for j, (a, b) in enumerate(zip(p.points, p.points[1:])):
            sortie.append([Sym("segment"), [Sym("start"), *_xy(*a)], [Sym("end"), *_xy(*b)],
                           [Sym("width"), p.largeur], [Sym("layer"), p.couche], [Sym("net"), _nom_reseau(p.reseau)],
                           [Sym("uuid"), _uuid("piste", str(i), str(j))]])
    for i, t in enumerate(traversees):
        sortie.append([Sym("via"), [Sym("at"), *_xy(t.x, t.y)], [Sym("size"), t.diametre],
                       [Sym("drill"), t.percage], [Sym("layers"), "F.Cu", "B.Cu"], [Sym("net"), _nom_reseau(t.reseau)],
                       [Sym("uuid"), _uuid("traversee", str(i))]])
    return sortie


def _zone(contour, couches, cle: str, reseau: str = "", priorite: int = 0) -> list:
    z = [Sym("zone")]
    if reseau:
        z.append([Sym("net"), _nom_reseau(reseau)])
    z += [[Sym("layers"), *couches], [Sym("uuid"), _uuid("plan", cle)], [Sym("hatch"), Sym("edge"), 0.5]]
    if priorite:
        z.append([Sym("priority"), priorite])
    if reseau:
        # Les plans de puissance touchent leurs pastilles en plein ; la masse, par
        # quatre rayons, pour rester soudable.
        z += [[Sym("connect_pads"), *([Sym("yes")] if priorite else []), [Sym("clearance"), ISOLEMENT + 0.05]], [Sym("min_thickness"), 0.25],
              [Sym("fill"), Sym("yes"), [Sym("thermal_gap"), 0.3], [Sym("thermal_bridge_width"), 0.5]]]
    else:
        z += [[Sym("connect_pads"), [Sym("clearance"), 0]], [Sym("min_thickness"), 0.25],
              [Sym("keepout"), [Sym("tracks"), Sym("not_allowed")], [Sym("vias"), Sym("not_allowed")],
               [Sym("pads"), Sym("allowed")], [Sym("copperpour"), Sym("not_allowed")],
               [Sym("footprints"), Sym("allowed")]],
              [Sym("fill"), [Sym("thermal_gap"), 0.3], [Sym("thermal_bridge_width"), 0.5]]]
    z.append([Sym("polygon"), [Sym("pts"), *([Sym("xy"), *_xy(*pt)] for pt in contour)]])
    return z


_COUCHES = ((0, "F.Cu", "signal", ""), (2, "B.Cu", "signal", ""), (9, "F.Adhes", "user", "F.Adhesive"),
            (11, "B.Adhes", "user", "B.Adhesive"), (13, "F.Paste", "user", ""), (15, "B.Paste", "user", ""),
            (5, "F.SilkS", "user", "F.Silkscreen"), (7, "B.SilkS", "user", "B.Silkscreen"),
            (1, "F.Mask", "user", ""), (3, "B.Mask", "user", ""), (17, "Dwgs.User", "user", "User.Drawings"),
            (19, "Cmts.User", "user", "User.Comments"), (21, "Eco1.User", "user", "User.Eco1"),
            (23, "Eco2.User", "user", "User.Eco2"), (25, "Edge.Cuts", "user", ""), (27, "Margin", "user", ""),
            (31, "F.CrtYd", "user", "F.Courtyard"), (29, "B.CrtYd", "user", "B.Courtyard"),
            (35, "F.Fab", "user", ""), (33, "B.Fab", "user", ""))


def pistes_du_routeur() -> tuple[list[Piste], list[Traversee]]:
    if not PISTES.is_file():
        return [], []
    donnees = json.loads(PISTES.read_text("utf-8"))
    return ([Piste(p["reseau"], p["couche"], p["largeur"], tuple(map(tuple, p["points"]))) for p in donnees["pistes"]],
            [Traversee(t["reseau"], t["x"], t["y"], t["diametre"], t["percage"]) for t in donnees["traversees"]])


def carte_imprimee() -> str:
    """Le contenu de ``eumaios.kicad_pcb``."""
    expr = [Sym("kicad_pcb"), [Sym("version"), VERSION], [Sym("generator"), "eumaios-generer"],
            [Sym("generator_version"), "10.0"], [Sym("general"), [Sym("thickness"), EPAISSEUR],
                                                [Sym("legacy_teardrops"), Sym("no")]],
            [Sym("paper"), "A4"],
            [Sym("title_block"), [Sym("title"), kicad.TITRE], [Sym("rev"), kicad.REVISION],
             [Sym("company"), kicad.SOCIETE]],
            [Sym("layers"), *([Sym(str(n)), nom, Sym(genre), *([alias] if alias else [])]
                              for n, nom, genre, alias in _COUCHES)],
            [Sym("setup"), [Sym("pad_to_mask_clearance"), 0], [Sym("allow_soldermask_bridges_in_footprints"), Sym("no")],
             [Sym("aux_axis_origin"), *_xy(0, 0)]]]
    expr += [_poser(p) for p in PIECES]
    expr += [_trou_de_vis(i, x, y) for i, (x, y) in enumerate(VIS, start=1)]
    expr.append([Sym("gr_rect"), [Sym("start"), *_xy(0, HAUTEUR)], [Sym("end"), *_xy(LARGEUR, 0)],
                 [Sym("stroke"), [Sym("width"), 0.1], [Sym("type"), Sym("solid")]], [Sym("fill"), Sym("no")],
                 [Sym("layer"), "Edge.Cuts"], [Sym("uuid"), _uuid("contour")]])
    for i, t in enumerate(textes()):
        expr.append([Sym("gr_text"), t.texte, [Sym("at"), *_xy(t.x, t.y), t.angle], [Sym("layer"), t.couche],
                     [Sym("uuid"), _uuid("texte", str(i))],
                     [Sym("effects"), [Sym("font"), [Sym("size"), t.taille, t.taille], [Sym("thickness"), 0.15]],
                      *([[Sym("justify"), Sym("mirror")]] if t.couche.startswith("B.") else [])]])
    expr += _pistes(*pistes_du_routeur())
    for i, (x0, y0, x1, y1) in enumerate(SANS_CUIVRE):
        expr.append(_zone(((x0, y0), (x1, y0), (x1, y1), (x0, y1)), ("F.Cu", "B.Cu"), f"sans-cuivre/{i}"))
    for i, plan in enumerate(PLANS):
        expr.append(_zone(plan.contour, (plan.couche,), str(i), plan.reseau, plan.priorite))
    expr.append([Sym("embedded_fonts"), Sym("no")])
    return ecrire(expr) + "\n"


# --- Le projet : les règles que le DRC applique --------------------------------------------

def projet() -> str:
    return json.dumps({
        "board": {"design_settings": {
            "rules": {"min_clearance": ISOLEMENT, "min_track_width": PISTE_MIN, "min_copper_edge_clearance": BORD,
                      "min_via_diameter": TRAVERSEE[0], "min_through_hole_diameter": 0.2,
                      "min_via_annular_width": 0.13, "min_hole_to_hole": 0.25, "min_hole_clearance": 0.25,
                      "min_resolved_spokes": 1, "min_text_height": 0.8, "min_text_thickness": 0.12},
            "track_widths": [], "via_dimensions": []}},
        "meta": {"filename": f"{NOM}.kicad_pro", "version": 3},
        "net_settings": {
            "classes": [{"name": "Default", "clearance": ISOLEMENT, "track_width": PISTE_FINE,
                         "via_diameter": TRAVERSEE[0], "via_drill": TRAVERSEE[1], "microvia_diameter": 0.3,
                         "microvia_drill": 0.1, "diff_pair_gap": 0.25, "diff_pair_via_gap": 0.25,
                         "diff_pair_width": 0.2, "line_style": 0, "wire_width": 6, "bus_width": 12,
                         "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)",
                         "priority": 2147483647}],
            "meta": {"version": 5}},
    }, ensure_ascii=False, indent=2) + "\n"


def table_des_empreintes() -> str:
    return ('(fp_lib_table\n\t(version 7)\n\t(lib (name "eumaios") (type "KiCad") '
            '(uri "${KIPRJMOD}/empreintes.pretty") (options "") (descr "Empreintes de la carte Eumaios"))\n)\n')
