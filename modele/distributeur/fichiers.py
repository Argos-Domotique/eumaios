"""Les fichiers à envoyer aux fabricants : DXF pour ce qui se découpe à plat, STL
pour ce qui s’imprime. En millimètres, écrits toujours pareil.

DXF : format R12, le plus ancien, que tous lisent ; contours fermés (POLYLINE et
CIRCLE), à l’échelle 1. Un calque par usinage : DECOUPE traverse le panneau,
POCHE_DESSUS_5MM s’arrête à 5 mm, depuis la face vue. Les perçages de chant n’y sont
pas : une fraiseuse à plat ne les fait pas, ils sont sur les planches.
"""

from __future__ import annotations

import struct

import MeshPart
import Part

from distributeur.decoupe import DECOUPE, Contour, Profil

# Fins : la couronne dentée et les clips doivent rester justes à l’impression.
FLECHE_STL, ANGLE_STL = 0.05, 0.2
COULEURS = {"DECOUPE": 7, "POCHE_DESSUS": 1, "POCHE_DESSOUS": 5}


def calque(contour: Contour) -> str:
    if contour.face == DECOUPE:
        return "DECOUPE"
    profondeur = f"{round(contour.profondeur, 1):g}".replace(".", "-")
    return f"POCHE_{contour.face.upper()}_{profondeur}MM"


def _n(valeur: float) -> str:
    return f"{round(valeur, 5) + 0.0:.5f}".rstrip("0").rstrip(".") or "0"


def dxf(profil: Profil) -> str:
    lignes: list[str] = []

    def ecrire(*paires) -> None:
        for code, valeur in zip(paires[::2], paires[1::2]):
            lignes.extend((str(code), _n(valeur) if isinstance(valeur, float) else str(valeur)))

    calques = list(dict.fromkeys(calque(c) for c in profil.contours))
    ecrire(0, "SECTION", 2, "HEADER", 9, "$ACADVER", 1, "AC1009", 9, "$INSUNITS", 70, 4,
           9, "$EXTMIN", 10, 0.0, 20, 0.0, 9, "$EXTMAX", 10, float(profil.largeur), 20, float(profil.hauteur),
           0, "ENDSEC")
    ecrire(0, "SECTION", 2, "TABLES", 0, "TABLE", 2, "LTYPE", 70, 1, 0, "LTYPE", 2, "CONTINUOUS", 70, 0,
           3, "Solid line", 72, 65, 73, 0, 40, 0.0, 0, "ENDTAB", 0, "TABLE", 2, "LAYER", 70, len(calques))
    for nom in calques:
        couleur = next(c for debut, c in COULEURS.items() if nom.startswith(debut))
        ecrire(0, "LAYER", 2, nom, 70, 0, 62, couleur, 6, "CONTINUOUS")
    ecrire(0, "ENDTAB", 0, "ENDSEC", 0, "SECTION", 2, "ENTITIES")
    for contour in profil.contours:
        nom = calque(contour)
        if contour.cercle:
            x, y, r = contour.cercle
            ecrire(0, "CIRCLE", 8, nom, 10, x, 20, y, 40, r)
            continue
        ecrire(0, "POLYLINE", 8, nom, 66, 1, 70, 1, 10, 0.0, 20, 0.0)
        for x, y, bombement in contour.sommets:
            ecrire(0, "VERTEX", 8, nom, 10, x, 20, y)
            if bombement:
                ecrire(42, bombement)
        ecrire(0, "SEQEND", 8, nom)
    ecrire(0, "ENDSEC", 0, "EOF")
    return "\r\n".join(lignes) + "\r\n"


def stl(forme: Part.Shape) -> bytes:
    """STL binaire, la pièce posée au coin de son repère."""
    maille = MeshPart.meshFromShape(Shape=forme, LinearDeflection=FLECHE_STL, AngularDeflection=ANGLE_STL,
                                    Relative=False)
    if not maille.isSolid():
        raise ValueError("maillage ouvert : le fabricant refuserait ce fichier")
    points, faces = maille.Topology
    mini = [min(getattr(q, axe) for q in points) for axe in "xyz"]
    sommets = [tuple(round(getattr(q, axe) - m, 4) + 0.0 for axe, m in zip("xyz", mini)) for q in points]
    sortie = bytearray(b"Eumaios, en millimetres".ljust(80) + struct.pack("<I", len(faces)))
    for triangle in faces:
        a, b, c = (sommets[i] for i in triangle)
        # Normale nulle : le lecteur la déduit de l’ordre des sommets, comme le format le permet.
        sortie += struct.pack("<12fH", 0, 0, 0, *a, *b, *c, 0)
    return bytes(sortie)
