"""Ce qui se fabrique : chaque pièce imprimée, découpée ou faite sur mesure, en
éléments à commander un par un, avec son fichier.

Une pièce de bois collée (le pied, la caisse de l’eau…) se débite en panneaux ; une
peau ronde se déroule à plat. Les pièces du commerce sont nommées dans ACHETEES : une
pièce nouvelle qui n’est ni l’une ni l’autre est refusée.
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass

import FreeCAD
import Part

from distributeur import dosage
from distributeur.corps import dessus_socle
from distributeur.decoupe import Enroulement, Profil, derouler, profil
from distributeur.modele import Modele
from distributeur.piece import BOULEAU, CINTRABLE, PEINT, Piece, boite
from distributeur.socle import axe_robinet
from parametres import TASSEAU, Parametres

IMPRESSION, BOIS, AUTRE, SUR_MESURE = "impression", "bois", "autre", "sur-mesure"
EXTENSIONS = {IMPRESSION: "stl", BOIS: "dxf", AUTRE: "dxf"}

DEVANT, DROITE, GAUCHE, DERRIERE = (0, -1, 0), (1, 0, 0), (-1, 0, 0), (0, 1, 0)
HAUT, BAS = (0, 0, 1), (0, 0, -1)
ORIGINE, Z = FreeCAD.Vector(0, 0, 0), FreeCAD.Vector(0, 0, 1)

ACHETEES = frozenset((
    "Patin", "Gamelle", "Ergots de la porte", "Aimants de la porte", "Loquet de la porte", "Bouton", "Voyant",
    "Vis des anneaux", "Pions du couvercle", "Verrou du couvercle", "Capteur de niveau", "Vis du capteur de niveau",
    "Vis du loquet arrière du doseur", "Vis du loquet gauche du doseur", "Moteur du doseur", "Vis du moteur du doseur",
    "Contact « doseur en place »", "Vis du contact « doseur en place »", "Capteur de poids", "Moteur de bascule",
    "Vis du moteur de bascule", "Contact de bascule", "Vis du contact de bascule", "Vis basse du capteur",
    "Vis haute du capteur", "Vis des taquets", "Moteur du bec", "Vis du moteur du bec", "Batterie",
    "Entretoises de la carte", "Carte", "Vis de la carte", "Aimants de la trappe", "Loquet de la trappe", "Câble 18 V",
    "Bidon d’eau", "Robinet du bidon", "Capteur du bidon", "Gamelle d’eau",
))
CUVE = ("Réservoir", "Couvercle du réservoir")

# Les pièces d’un seul panneau : d’où on regarde leur dessus. Celui d’une pièce
# fraisée d’un seul côté est ce côté-là.
PLATES = {
    "Plateau du socle": BAS, "Lest": HAUT, "Bride du câble": HAUT, "Fond du corps": HAUT, "Anneau du bas": HAUT,
    "Anneau de la porte": HAUT, "Anneau porteur": HAUT, "Anneau du haut": HAUT, "Montant de la porte": HAUT,
    "Couvercle": BAS, "Joint du réservoir": HAUT, "Platine": BAS, "Joue gauche": GAUCHE, "Joue droite": DROITE,
    "Tablette du doseur": HAUT, "Butée du doseur": HAUT, "Cale basse du capteur": HAUT, "Cale haute du capteur": HAUT,
    "Cales du moteur du bec": HAUT, "Cloison de la carte": DROITE, "Trappe": DEVANT, "Tasseau de la trappe": DEVANT,
    "Plinthe": DEVANT, "Cale du bidon": DROITE, "Mousse du capteur": DROITE, "Palettes souples": DEVANT,
}
# Une pièce du modèle qui réunit plusieurs exemplaires tournés.
EN_PLUSIEURS = ("Palettes souples", "Taquet du bec", "Cales du moteur du bec")
DEROULEES = ("Peau du corps", "Porte arrière", "Cône fixe")


@dataclass(frozen=True)
class Element:
    """Une chose à commander : un panneau, une pièce imprimée, une tôle."""

    piece: str  # la désignation dans le modèle
    nom: str  # ce qu’on lit sur la planche
    famille: str
    materiau: str
    quantite: int
    forme: Part.Shape  # un seul exemplaire, à sa place dans le modèle
    profil: Profil | None = None  # les pièces plates ou déroulées

    @property
    def fichier(self) -> str:
        """Vide : la planche seule suffit (la cuve, sur devis)."""
        return f"{slug(self.nom)}.{EXTENSIONS[self.famille]}" if self.famille in EXTENSIONS else ""

    @property
    def cotes(self) -> tuple[float, float, float]:
        """Largeur, hauteur et épaisseur d’une pièce plate, vue de son dessus ; sinon
        x, y et z, mesurés sur ses points."""
        if self.profil:
            return self.profil.largeur, self.profil.hauteur, self.profil.epaisseur
        points, _ = self.forme.tessellate(0.05)
        return tuple(max(a) - min(a) for a in zip(*((q.x, q.y, q.z) for q in points)))


class PieceInconnue(ValueError):
    """Une pièce du modèle n’est ni fabriquée ni achetée : la ranger."""


class DebitFaux(ValueError):
    """Les panneaux d’une pièce ne la reconstituent pas."""


def slug(nom: str) -> str:
    """« Caisse de l’eau, devant » → « caisse-de-l-eau-devant »."""
    ascii_ = unicodedata.normalize("NFD", nom.replace("’", "-")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_.lower()).strip("-")


# --- Les pièces collées, panneau par panneau ---------------------------------------------

Panneaux = list[tuple[str, Part.Shape, tuple[int, int, int]]]  # nom, boîte où le prendre, dessus


def _pied(p: Parametres, _forme) -> Panneaux:
    x, e, y0, y1 = p.pied_demi_largeur, p.pied_paroi, p.pied_avant, p.pied_arriere
    z0, z1, etagere = dessus_socle(p), p.corps_bas, p.pied_etagere
    xi = x - e
    return [
        ("Pied, côté gauche", boite(-x, -xi, y0, y1, z0, z1), GAUCHE),
        ("Pied, côté droit", boite(xi, x, y0, y1, z0, z1), DROITE),
        ("Pied, devant", boite(-xi, xi, y0, y0 + e, z0, z1), DEVANT),
        ("Pied, dessus", boite(-xi, xi, y0 + e, y1, z1 - e, z1), HAUT),
        ("Pied, étagère", boite(-xi, xi, y0 + e, y1, etagere - e, etagere), HAUT),
        ("Pied, dos", boite(-xi, xi, y1 - e, y1, z0, etagere - e), DERRIERE),
    ]


def _caisse(p: Parametres, _forme) -> Panneaux:
    X, e, y0, y1 = p.eau_demi_largeur, p.eau_paroi, p.eau_avant, p.eau_arriere
    z0, haut, sol = dessus_socle(p), p.eau_haut - e, p.bidon_bas
    return [
        ("Caisse de l’eau, devant", boite(-X, X, y0, y0 + e, z0, haut), DEVANT),
        ("Caisse de l’eau, côté gauche", boite(-X, -X + e, y0 + e, y1, z0, haut), GAUCHE),
        ("Caisse de l’eau, côté droit", boite(X - e, X, y0 + e, y1, z0, haut), DROITE),
        ("Caisse de l’eau, plancher", boite(-X + e, X - e, y0 + e, y1 - e, sol - e, sol), HAUT),
        ("Caisse de l’eau, fronton gauche", boite(-X + e, 0, y1 - e, y1, z0, haut), DERRIERE),
        ("Caisse de l’eau, fronton droit", boite(0, X - e, y1 - e, y1, z0, haut), DERRIERE),
    ]


def _couvercle_eau(p: Parametres, _forme) -> Panneaux:
    X, e, y0, y1, haut = p.eau_demi_largeur, p.eau_paroi, p.eau_avant, p.eau_arriere, p.eau_haut - p.eau_paroi
    return [
        ("Couvercle de l’eau, dessus", boite(-X, X, y0, y1, haut, haut + e), HAUT),
        ("Couvercle de l’eau, languette", boite(-X, X, y1 - e, y1, axe_robinet(p)[1], haut), DERRIERE),
        ("Couvercle de l’eau, tasseau gauche", boite(-X, 0, y0, y1 - e, haut - TASSEAU, haut), HAUT),
        ("Couvercle de l’eau, tasseau droit", boite(0, X, y0, y1 - e, haut - TASSEAU, haut), HAUT),
    ]


def _support_pesee(p: Parametres, forme: Part.Shape) -> Panneaux:
    b, e = forme.BoundBox, p.dosage.tole
    y, pose = (b.YMin - 1, b.YMax + 1), b.ZMin + dosage.TRAVERSE
    z, x = (pose, b.ZMax + 1), dosage.BERCEAU_X
    return [
        ("Support de la pesée, traverse", boite(b.XMin, b.XMax, *y, b.ZMin, pose), HAUT),
        ("Support de la pesée, berceau gauche", boite(-x - e, -x, *y, *z), GAUCHE),
        ("Support de la pesée, berceau droit", boite(x, x + e, *y, *z), DROITE),
        ("Support de la pesée, plaque du moteur", boite(b.XMax - e, b.XMax, *y, *z), DROITE),
    ]


COLLEES: dict[str, Callable[[Parametres, Part.Shape], Panneaux]] = {
    "Pied": _pied, "Caisse de l’eau": _caisse, "Couvercle de l’eau": _couvercle_eau,
    "Support de la pesée": _support_pesee,
}


def _debiter(piece: Piece, p: Parametres) -> list[tuple[str, Part.Shape, Profil]]:
    forme, sortie = piece.forme, []
    for nom, place, dessus in COLLEES[piece.designation](p, forme):
        panneau = forme.common(place).removeSplitter()
        sortie.append((nom, panneau, profil(panneau, dessus)))
    total = sum(panneau.Volume for _, panneau, _ in sortie)
    if abs(total - forme.Volume) > 1:
        raise DebitFaux(f"{piece.designation} : {forme.Volume:.0f} mm³, ses panneaux {total:.0f} mm³")
    return sortie


# --- Les peaux rondes ------------------------------------------------------------------


def enroulement(p: Parametres, designation: str) -> Enroulement:
    if designation == "Cône fixe":
        e = p.cone_epaisseur
        return Enroulement(p.cone_rayon_bas - e / 2, p.corps_rayon - e / 2, p.cone_bas, p.corps_bas, e)
    r = p.corps_rayon - p.corps_peau / 2
    bas, haut = ((p.porte_bas, p.porte_haut) if designation == "Porte arrière"
                 else (p.corps_bas + p.fond_epaisseur, p.corps_haut))
    return Enroulement(r, r, bas, haut, p.corps_peau)


def _derouler(p: Parametres, piece: Piece) -> Profil:
    forme = piece.forme
    if piece.designation == "Porte arrière":  # la jointure est à l’arrière : on l’en éloigne
        forme.rotate(ORIGINE, Z, 180)
    return derouler(forme, enroulement(p, piece.designation))


# --- L’inventaire -------------------------------------------------------------------------


def _au_coin(forme: Part.Shape) -> Part.Shape:
    forme = forme.copy()
    b = forme.BoundBox
    forme.translate(FreeCAD.Vector(-b.XMin, -b.YMin, -b.ZMin))
    return forme


def _identiques(a: Part.Shape, b: Part.Shape) -> bool:
    a, b = _au_coin(a), _au_coin(b)
    return abs(a.Volume - b.Volume) < 1 and abs(a.common(b).Volume - a.Volume) < 1


def _exemplaires(pieces: list[Piece]) -> list[tuple[Part.Shape, int]]:
    """Les formes différentes sous une même désignation, et combien de chaque."""
    if pieces[0].designation in EN_PLUSIEURS:
        solides = pieces[0].forme.Solids
        forme = solides[0].copy()
        if pieces[0].designation == "Taquet du bec":
            forme.rotate(ORIGINE, Z, -dosage.ANGLES_TAQUETS[0])
        return [(forme, len(solides))]
    formes: list[tuple[Part.Shape, int]] = []
    for piece in pieces:
        for i, (forme, nombre) in enumerate(formes):
            if _identiques(forme, piece.forme):
                formes[i] = forme, nombre + 1
                break
        else:
            formes.append((piece.forme, 1))
    return formes


def _famille(piece: Piece) -> str:
    if piece.imprimee:
        return IMPRESSION
    if piece.designation in CUVE:
        return SUR_MESURE
    return BOIS if piece.materiau in (BOULEAU, CINTRABLE, PEINT) else AUTRE


def _cote(forme: Part.Shape, designation: str) -> str:
    if forme.BoundBox.Center.x < 0:
        return " gauche"
    return " droite" if designation.startswith("Cale") else " droit"


def _de_face(forme: Part.Shape) -> Part.Shape:
    """Un morceau d’anneau ramené devant : sa section se dessine droite."""
    centre = forme.Solids[0].CenterOfMass
    forme = forme.copy()
    forme.rotate(ORIGINE, Z, -math.degrees(math.atan2(centre.x, -centre.y)))
    return forme


def _parties(piece: Piece, pieces: list[Piece], p: Parametres) -> list[tuple[str, int, Part.Shape, Profil | None]]:
    """Nom, quantité, forme et profil de chaque élément d’une désignation."""
    nom = piece.designation
    if nom in COLLEES:
        return [(panneau, 1, forme, plat) for panneau, forme, plat in _debiter(piece, p)]
    if nom in DEROULEES:
        return [(nom, 1, piece.forme, _derouler(p, piece))]
    formes = _exemplaires(pieces)
    if nom in PLATES:
        return [(nom + (_cote(forme, nom) if len(formes) > 1 else ""), nombre, forme,
                 profil(_de_face(forme) if nom == "Montant de la porte" else forme, PLATES[nom]))
                for forme, nombre in formes]
    if piece.imprimee or nom in CUVE:
        return [(nom, nombre, forme, None) for forme, nombre in formes]
    raise PieceInconnue(f"{nom} : ni fabriquée (PLATES, COLLEES, DEROULEES, CUVE) ni achetée (ACHETEES)")


def elements(modele: Modele) -> list[Element]:
    """Tout ce qui se fabrique, dans l’ordre du modèle."""
    par_designation: dict[str, list[Piece]] = {}
    for piece in modele.pieces:
        if piece.designation not in ACHETEES:
            par_designation.setdefault(piece.designation, []).append(piece)
    return [Element(designation, nom, _famille(pieces[0]), pieces[0].materiau, quantite, forme, plat)
            for designation, pieces in par_designation.items()
            for nom, quantite, forme, plat in _parties(pieces[0], pieces, modele.parametres)]
