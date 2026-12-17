"""La vue 3D du distributeur en glTF 2.0 binaire (.glb) : un nœud par groupe, un
nœud enfant par pièce, un matériau 3D par matériau réel.

Porté de thyra (modele/porte/export.py).
La sortie est déterministe (coordonnées arrondies au dixième de millimètre,
normales au millième, ordre fixe) ; la CI régénère et compare avec les
livrables commités (comparer_livrables.py).
"""

from __future__ import annotations

import json
import math
import struct
from array import array
from dataclasses import dataclass

import MeshPart

from distributeur.modele import Modele
from distributeur.piece import (
    ACIER, BOULEAU, CAOUTCHOUC, CINTRABLE, CIRCUIT, COMPOSANT, INOX, PA12, PA12_ORDINAIRE, PEINT, PLASTIQUE,
    SILICONE, Piece,
)

# Écart de corde de la triangulation (mm) : des pièces bien plus grandes que
# celles de thyra.
TOLERANCE_MAILLAGE = 0.5
# Angle entre deux facettes (radians) : il limite les petits cylindres, une vis par
# exemple, que la flèche seule laisserait presque carrés.
ANGLE_MAILLAGE = 0.4
DECIMALES = 4  # en mètres : au dixième de millimètre


@dataclass(frozen=True)
class Rendu:
    """L’aspect d’un matériau réel : couleur (RVB linéaire) et brillance."""
    couleur: tuple[float, float, float]
    metal: float
    rugosite: float


# Un rendu par matériau du modèle, sans couleur par défaut : un nouveau
# matériau doit être ajouté ici (l’export le refuse sinon).
MATERIAUX = {
    BOULEAU: Rendu((0.50, 0.33, 0.17), 0.0, 0.55),
    CINTRABLE: Rendu((0.62, 0.58, 0.49), 0.0, 0.60),
    PEINT: Rendu((0.55, 0.51, 0.43), 0.0, 0.65),
    PLASTIQUE: Rendu((0.55, 0.68, 0.74), 0.0, 0.35),
    PA12: Rendu((0.03, 0.16, 0.50), 0.0, 0.55),
    PA12_ORDINAIRE: Rendu((0.75, 0.74, 0.70), 0.0, 0.60),
    SILICONE: Rendu((0.80, 0.30, 0.16), 0.0, 0.70),
    INOX: Rendu((0.70, 0.70, 0.72), 0.9, 0.25),
    CAOUTCHOUC: Rendu((0.03, 0.03, 0.03), 0.0, 0.90),
    ACIER: Rendu((0.45, 0.46, 0.48), 0.8, 0.40),
    COMPOSANT: Rendu((0.08, 0.08, 0.09), 0.0, 0.50),
    CIRCUIT: Rendu((1.0, 1.0, 1.0), 0.0, 0.50),  # la couleur vient de ses éléments (TEINTES)
}

# La couleur (RVB linéaire) de chaque élément visible d’une pièce (Piece.teintes) :
# elle multiplie celle du matériau, blanc, et voyage dans les sommets (COLOR_0).
# Une seule primitive par pièce : le site cherche un mesh par pièce.
TEINTES = {
    "circuit noir": (0.015, 0.015, 0.02),
    "circuit vert": (0.01, 0.14, 0.04),
    "bornier vert": (0.05, 0.38, 0.12),
}


def _materiau(nom: str) -> dict:
    if nom not in MATERIAUX:
        raise KeyError(f"matériau sans rendu dans la vue 3D : {nom!r} ; l’ajouter à export.MATERIAUX")
    return materiau_gltf(nom, MATERIAUX[nom])


def _sommet(v, decimales: int = DECIMALES) -> tuple[float, float, float]:
    """FreeCAD (mm, z vers le haut) → glTF (m, y vers le haut)."""
    return (round(v.x / 1000, decimales) + 0.0, round(v.z / 1000, decimales) + 0.0,
            round(-v.y / 1000, decimales) + 0.0)


def materiau_gltf(nom: str, rendu: Rendu) -> dict:
    return {"name": nom, "pbrMetallicRoughness": {
        "baseColorFactor": [*rendu.couleur, 1.0],
        "metallicFactor": rendu.metal,
        "roughnessFactor": rendu.rugosite,
    }}


def triangles(forme, tolerance: float = TOLERANCE_MAILLAGE, decimales: int = DECIMALES) -> tuple[array, array]:
    """Positions et normales à plat (un sommet par coin de triangle)."""
    points, faces = MeshPart.meshFromShape(Shape=forme, LinearDeflection=tolerance,
                                           AngularDeflection=ANGLE_MAILLAGE, Relative=False).Topology
    sommets = [_sommet(p, decimales) for p in points]
    positions, normales = array("f"), array("f")
    for a, b, c in faces:
        pa, pb, pc = sommets[a], sommets[b], sommets[c]
        u = [pb[i] - pa[i] for i in range(3)]
        w = [pc[i] - pa[i] for i in range(3)]
        n = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0])
        norme = math.sqrt(sum(x * x for x in n))
        if norme < 1e-12:
            continue  # triangle dégénéré après arrondi
        n = tuple(round(x / norme, 3) + 0.0 for x in n)
        for p in (pa, pb, pc):
            positions.extend(p)
            normales.extend(n)
    return positions, normales


def _colorier(piece: Piece) -> tuple[array, array, array]:
    """Positions, normales et couleurs d’une pièce, élément par élément."""
    positions, normales, couleurs = array("f"), array("f"), array("f")
    for forme, teinte in piece.teintes:
        if teinte not in TEINTES:
            raise KeyError(f"teinte inconnue : {teinte!r} ; l’ajouter à export.TEINTES")
        p, n = triangles(forme)
        positions.extend(p)
        normales.extend(n)
        couleurs.extend(TEINTES[teinte] * (len(p) // 3))
    return positions, normales, couleurs


def _extras(piece: Piece) -> dict:
    return {
        "designation": piece.designation,
        "section": piece.section,
        "materiau": piece.materiau,
        "masse_kg": round(piece.masse_kg, 2) + 0.0,
    }


def _chunk(type_: bytes, contenu: bytes, bourrage: bytes) -> bytes:
    contenu += bourrage * (-len(contenu) % 4)
    return struct.pack("<I4s", len(contenu), type_) + contenu


class Tampon:
    """Les données binaires d’un .glb : chaque liste de sommets, normales ou
    couleurs y prend une vue et un accesseur, puis le fichier s’écrit."""

    def __init__(self) -> None:
        self.donnees = bytearray()
        self.vues: list[dict] = []
        self.accesseurs: list[dict] = []

    def ajouter(self, valeurs: array, avec_bornes: bool = False) -> int:
        """Le numéro de l’accesseur ; glTF veut les bornes des positions."""
        self.donnees.extend(b"\x00" * (-len(self.donnees) % 4))
        octets = valeurs.tobytes()
        self.vues.append({"buffer": 0, "byteOffset": len(self.donnees), "byteLength": len(octets),
                          "target": 34962})
        self.donnees.extend(octets)
        accesseur = {"bufferView": len(self.vues) - 1, "componentType": 5126,
                     "count": len(valeurs) // 3, "type": "VEC3"}
        if avec_bornes:
            accesseur["min"] = [min(valeurs[i::3]) for i in range(3)]
            accesseur["max"] = [max(valeurs[i::3]) for i in range(3)]
        self.accesseurs.append(accesseur)
        return len(self.accesseurs) - 1

    def glb(self, scene: dict, noeuds: list[dict], maillages: list[dict], materiaux: list[dict]) -> bytes:
        document = {
            "asset": {"version": "2.0", "generator": "eumaios/modele"},
            "scene": 0,
            "scenes": [scene],
            "nodes": noeuds,
            "meshes": maillages,
            "materials": materiaux,
            "accessors": self.accesseurs,
            "bufferViews": self.vues,
            "buffers": [{"byteLength": len(self.donnees)}],
        }
        texte = json.dumps(document, ensure_ascii=False, separators=(",", ":"))
        chunks = (_chunk(b"JSON", texte.encode("utf-8"), b" ")
                  + _chunk(b"BIN\x00", bytes(self.donnees), b"\x00"))
        return struct.pack("<4sII", b"glTF", 2, 12 + len(chunks)) + chunks


def glb(modele: Modele) -> bytes:
    """Le modèle en glTF 2.0 binaire : un nœud par groupe, un nœud enfant par
    pièce, ses données dans ses extras."""
    tampon = Tampon()
    maillages, noeuds, racines = [], [], []
    noms = list(dict.fromkeys(p.materiau for g in modele.groupes() for p in modele.groupe(g)))
    materiaux = [_materiau(nom) for nom in noms]

    for groupe in modele.groupes():
        enfants = []
        for piece in modele.groupe(groupe):
            if piece.teintes:
                positions, normales, couleurs = _colorier(piece)
            else:
                (positions, normales), couleurs = triangles(piece.locale), None
            attributs = {"POSITION": tampon.ajouter(positions, avec_bornes=True), "NORMAL": tampon.ajouter(normales)}
            if couleurs is not None:
                attributs["COLOR_0"] = tampon.ajouter(couleurs)
            maillages.append({"name": piece.designation, "primitives": [{
                "attributes": attributs, "material": noms.index(piece.materiau)}]})
            noeuds.append({"name": piece.nom, "mesh": len(maillages) - 1,
                           "translation": list(_sommet(piece.position)),
                           "extras": _extras(piece)})
            enfants.append(len(noeuds) - 1)
        noeuds.append({"name": groupe, "children": enfants})
        racines.append(len(noeuds) - 1)

    return tampon.glb({"name": "Distributeur", "nodes": racines}, noeuds, maillages, materiaux)
