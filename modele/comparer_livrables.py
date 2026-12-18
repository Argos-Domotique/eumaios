"""Compare les livrables commités à ceux que la CI vient de régénérer.

    python3 modele/comparer_livrables.py <dossier commité> <dossier régénéré>

Les DXF, les JSON et les CSV se comparent octet pour octet. Les .glb non : OCC ne découpe
pas une même forme en triangles de la même façon sous macOS (où l’on génère) et
sous Linux (la CI), même à version de FreeCAD égale. Un .glb se compare donc par
ce qu’il dit du modèle : les nœuds et les données de chaque pièce, le nom et
les matériaux de son mesh, la scène et ses étapes, les matériaux, les textures
(octet pour octet), et la boîte englobante de chaque pièce à TOLERANCE_POSITION_M
près. Le nombre de sommets, l’agencement du buffer et le partage des meshes
entre pièces, qui ne dépendent que de la tessellation, sont ignorés.

Un .stl, triangulé lui aussi, se compare par sa boîte englobante et son volume ; un
.zip, par les fichiers qu’il contient.

Un plan ou une image de notice (.svg, .pdf) garde ses textes, ses styles et l’ordre de ses
éléments à l’identique. Seuls ses tracés ont une tolérance : les lignes cachées d’OCC
ajoutent ou retirent quelques points d’une courbe d’un système à l’autre. Deux tracés
sont les mêmes si chacun passe partout à TOLERANCE_TRACE de l’autre.

Porté de thyra. Pur Python, sans FreeCAD : sort 1 et liste les écarts s’il y en a.
"""

from __future__ import annotations

import json
import math
import re
import struct
import sys
import zipfile
from io import BytesIO
from pathlib import Path

# La tessellation suit une flèche de 0,5 mm (distributeur.export.TOLERANCE_MAILLAGE) ; une
# boîte englobante bouge donc d’au plus 0,5 mm d’un système à l’autre. En mètres.
TOLERANCE_POSITION_M = 0.002
# Les STL suivent une flèche de 0,05 mm (distributeur.fichiers.FLECHE_STL).
TOLERANCE_STL_MM = 0.1
TOLERANCE_STL_VOLUME = 0.005
# Dans l’unité du dessin : pixel d’une image de notice, point (0,35 mm de papier) d’un plan.
# Mesuré entre macOS et Linux, le 18 décembre 2026 : 0,2 au plus.
TOLERANCE_TRACE = 0.3
PAS_TRACE = 2.0  # un trait est contrôlé au moins tous les PAS_TRACE, pas seulement à ses bouts

_N = r"-?\d+(?:\.\d+)?"
# Une suite de lignes brisées, telle que l’écrivent distributeur.pdf et distributeur.notice_image.
_TRACES = {
    ".svg": re.compile(rf'(?<= points="){_N},{_N}(?: {_N},{_N})*(?=")'
                       rf'|(?<= d=")(?:M{_N} {_N}(?: L{_N} {_N})*)+(?=")'),
    ".pdf": re.compile(rf"(?<![\d.-]){_N} {_N} m(?: {_N} {_N} [ml])*(?= |$)", re.MULTILINE),
}


def _lire(octets: bytes) -> tuple[dict, bytes]:
    magie, version, longueur = struct.unpack_from("<4sII", octets, 0)
    if magie != b"glTF" or version != 2 or longueur != len(octets):
        raise ValueError("en-tête glTF invalide")
    taille, type_ = struct.unpack_from("<I4s", octets, 12)
    if type_ != b"JSON":
        raise ValueError("premier chunk autre que JSON")
    document = json.loads(octets[20:20 + taille].decode("utf-8"))
    binaire = b""
    suite = 20 + taille
    if suite < longueur:
        taille_bin, type_bin = struct.unpack_from("<I4s", octets, suite)
        if type_bin != b"BIN\x00":
            raise ValueError("second chunk autre que BIN")
        binaire = octets[suite + 8:suite + 8 + taille_bin]
    return document, binaire


def _vue(document: dict, binaire: bytes, index: int) -> bytes:
    vue = document["bufferViews"][index]
    debut = vue.get("byteOffset", 0)
    return binaire[debut:debut + vue["byteLength"]]


def _boite(document: dict, mesh: dict) -> list[float]:
    """min puis max des sommets de toutes les primitives d’un mesh."""
    bornes = [document["accessors"][p["attributes"]["POSITION"]] for p in mesh["primitives"]]
    return ([min(a["min"][i] for a in bornes) for i in range(3)]
            + [max(a["max"][i] for a in bornes) for i in range(3)])


def _sans_tessellation(document: dict) -> dict:
    """Le document sans ce qui ne dépend que de la tessellation. L’export
    partage un mesh entre pièces aux sommets identiques à l’octet près : ce
    partage change avec la triangulation, donc chaque nœud porte la description
    de son mesh (nom, matériaux, attributs) plutôt que son indice."""
    reste = {k: v for k, v in document.items()
             if k not in ("accessors", "bufferViews", "buffers", "images", "meshes", "nodes")}
    reste["images"] = [{k: v for k, v in i.items() if k != "bufferView"}
                       for i in document.get("images", [])]
    noeuds = []
    for noeud in document.get("nodes", []):
        noeud = dict(noeud)
        if "mesh" in noeud:
            mesh = document["meshes"][noeud.pop("mesh")]
            noeud["mesh"] = {"name": mesh.get("name"), "primitives": [
                {"material": p.get("material"), "mode": p.get("mode", 4),
                 "attributs": sorted(p["attributes"])} for p in mesh["primitives"]]}
        noeuds.append(noeud)
    reste["nodes"] = noeuds
    return reste


def comparer_glb(commite: bytes, regenere: bytes) -> list[str]:
    """Les écarts de modèle entre deux .glb ; vide s’ils disent la même chose."""
    doc_a, bin_a = _lire(commite)
    doc_b, bin_b = _lire(regenere)
    ecarts = []

    sans_a, sans_b = _sans_tessellation(doc_a), _sans_tessellation(doc_b)
    for cle in sorted(set(sans_a) | set(sans_b)):
        if sans_a.get(cle) != sans_b.get(cle):
            ecarts.append(f"{cle} : différent")
    if ecarts:
        return ecarts

    for i, image in enumerate(doc_a.get("images", [])):
        if _vue(doc_a, bin_a, image["bufferView"]) != _vue(doc_b, bin_b, doc_b["images"][i]["bufferView"]):
            ecarts.append(f"texture « {image.get('name', i)} » : contenu différent")

    for noeud_a, noeud_b in zip(doc_a.get("nodes", []), doc_b.get("nodes", [])):
        if "mesh" not in noeud_a:
            continue
        a = _boite(doc_a, doc_a["meshes"][noeud_a["mesh"]])
        b = _boite(doc_b, doc_b["meshes"][noeud_b["mesh"]])
        ecart = max(abs(x - y) for x, y in zip(a, b))
        if ecart > TOLERANCE_POSITION_M:
            ecarts.append(f"pièce « {noeud_a.get('name')} » : boîte englobante "
                          f"décalée de {ecart * 1000:.1f} mm")
    return ecarts


def mesurer_stl(octets: bytes) -> tuple[list[float], float]:
    """La taille (x, y, z) et le volume d’un STL binaire, en mm et mm³."""
    nombre, = struct.unpack_from("<I", octets, 80)
    if len(octets) != 84 + 50 * nombre:
        raise ValueError("STL tronqué")
    mini, maxi, volume = [float("inf")] * 3, [float("-inf")] * 3, 0.0
    for i in range(nombre):
        a, b, c = (struct.unpack_from("<3f", octets, 84 + 50 * i + 12 * k) for k in (1, 2, 3))
        for q in (a, b, c):
            mini, maxi = list(map(min, mini, q)), list(map(max, maxi, q))
        volume += (a[0] * (b[1] * c[2] - b[2] * c[1]) + a[1] * (b[2] * c[0] - b[0] * c[2])
                   + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6
    return [h - b for b, h in zip(mini, maxi)], volume


def comparer_stl(commite: bytes, regenere: bytes) -> list[str]:
    (taille_a, volume_a), (taille_b, volume_b) = mesurer_stl(commite), mesurer_stl(regenere)
    ecarts = []
    ecart = max(abs(x - y) for x, y in zip(taille_a, taille_b))
    if ecart > TOLERANCE_STL_MM:
        ecarts.append(f"taille différente de {ecart:.2f} mm")
    if abs(volume_a - volume_b) > TOLERANCE_STL_VOLUME * abs(volume_a):
        ecarts.append(f"volume différent ({volume_a:.0f} et {volume_b:.0f} mm³)")
    return ecarts


def comparer_zip(commite: bytes, regenere: bytes) -> list[str]:
    with zipfile.ZipFile(BytesIO(commite)) as a, zipfile.ZipFile(BytesIO(regenere)) as b:
        if a.namelist() != b.namelist():
            return ["pas les mêmes fichiers dedans"]
        return [e for nom in a.namelist() for e in comparer_fichier(nom, a.read(nom), b.read(nom))]


def _segments(trace: str) -> list[tuple[float, ...]]:
    """Les segments d’une suite de lignes brisées, écrite en SVG ou en PDF."""
    if trace.endswith((" m", " l")):
        lignes = re.split(rf"(?={_N} {_N} m)(?<![\d.-])", trace)
    else:
        lignes = trace.split("M")
    segments = []
    for ligne in lignes:
        nombres = [float(n) for n in re.findall(_N, ligne)]
        points = list(zip(nombres[::2], nombres[1::2]))
        segments += [(*a, *b) for a, b in zip(points, points[1:])]
    return segments


def _distance(x: float, y: float, segment: tuple[float, ...]) -> float:
    ax, ay, bx, by = segment
    dx, dy = bx - ax, by - ay
    carre = dx * dx + dy * dy
    t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / carre)) if carre else 0.0
    return math.hypot(x - ax - t * dx, y - ay - t * dy)


def _ecart_trace(a: list[tuple[float, ...]], b: list[tuple[float, ...]]) -> float:
    """La plus grande distance d’un point de `a` à `b`."""
    if not a or not b:
        return math.inf if a else 0.0
    pire, communs = 0.0, set(b)
    for ax, ay, bx, by in a:
        if (ax, ay, bx, by) in communs:
            continue
        pas = max(1, math.ceil(math.hypot(bx - ax, by - ay) / PAS_TRACE))
        for i in range(pas + 1):
            x, y = ax + (bx - ax) * i / pas, ay + (by - ay) * i / pas
            pire = max(pire, min(_distance(x, y, s) for s in b))
    return pire


def _sans_decalages(octets: bytes) -> str:
    """Un PDF sans la longueur de ses flux ni leur place, qui suivent le nombre de points."""
    return re.sub(r"\nxref\n.*", "", re.sub(r"/Length \d+", "/Length", octets.decode("latin-1")), flags=re.DOTALL)


def comparer_dessin(commite: bytes, regenere: bytes, suffixe: str) -> list[str]:
    """Les écarts entre deux dessins (.svg ou .pdf) écrits par le modèle."""
    motif = _TRACES[suffixe]
    a, b = ((_sans_decalages(o) if suffixe == ".pdf" else o.decode("utf-8")) for o in (commite, regenere))
    if motif.sub("tracé", a) != motif.sub("tracé", b):
        return ["contenu différent"]
    pire = 0.0
    for x, y in zip(motif.findall(a), motif.findall(b)):
        if x != y:
            x, y = _segments(x), _segments(y)
            pire = max(pire, _ecart_trace(x, y), _ecart_trace(y, x))
    return [f"tracé décalé de {pire:.2f}"] if pire > TOLERANCE_TRACE else []


def comparer_svg(commite: bytes, regenere: bytes) -> list[str]:
    return comparer_dessin(commite, regenere, ".svg")


def comparer_pdf(commite: bytes, regenere: bytes) -> list[str]:
    return comparer_dessin(commite, regenere, ".pdf")


def comparer_fichier(nom: str, a: bytes, b: bytes) -> list[str]:
    if a == b:
        return []
    comparer = {".glb": comparer_glb, ".stl": comparer_stl, ".zip": comparer_zip,
                ".svg": comparer_svg, ".pdf": comparer_pdf}.get(Path(nom).suffix)
    return [f"{nom} : {e}" for e in (comparer(a, b) if comparer else ["contenu différent"])]


def comparer_dossiers(commites: Path, regeneres: Path) -> list[str]:
    noms_a, noms_b = ({f.relative_to(d).as_posix() for f in d.rglob("*") if f.is_file()}
                      for d in (commites, regeneres))
    ecarts = [f"{n} : absent des livrables régénérés" for n in sorted(noms_a - noms_b)]
    ecarts += [f"{n} : absent des livrables commités" for n in sorted(noms_b - noms_a)]
    for nom in sorted(noms_a & noms_b):
        ecarts += comparer_fichier(nom, (commites / nom).read_bytes(), (regeneres / nom).read_bytes())
    return ecarts


def main(arguments: list[str]) -> int:
    if len(arguments) != 2:
        sys.stderr.write(__doc__)
        return 2
    ecarts = comparer_dossiers(Path(arguments[0]), Path(arguments[1]))
    for ecart in ecarts:
        print(ecart)
    return 1 if ecarts else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
