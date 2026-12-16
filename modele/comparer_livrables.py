"""Compare les livrables commités à ceux que la CI vient de régénérer.

    python3 modele/comparer_livrables.py <dossier commité> <dossier régénéré>

Les plans (PDF, SVG), les DXF et les JSON se comparent octet pour octet. Les .glb non : OCC ne découpe
pas une même forme en triangles de la même façon sous macOS (où l’on génère) et
sous Linux (la CI), même à version de FreeCAD égale. Un .glb se compare donc par
ce qu’il dit du modèle : les nœuds et les données de chaque pièce, le nom et
les matériaux de son mesh, la scène et ses étapes, les matériaux, les textures
(octet pour octet), et la boîte englobante de chaque pièce à TOLERANCE_POSITION_M
près. Le nombre de sommets, l’agencement du buffer et le partage des meshes
entre pièces, qui ne dépendent que de la tessellation, sont ignorés.

Un .stl, triangulé lui aussi, se compare par sa boîte englobante et son volume ; un
.zip, par les fichiers qu’il contient.

Porté de thyra. Pur Python, sans FreeCAD : sort 1 et liste les écarts s’il y en a.
"""

from __future__ import annotations

import json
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


def comparer_fichier(nom: str, a: bytes, b: bytes) -> list[str]:
    if a == b:
        return []
    comparer = {".glb": comparer_glb, ".stl": comparer_stl, ".zip": comparer_zip}.get(Path(nom).suffix)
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
