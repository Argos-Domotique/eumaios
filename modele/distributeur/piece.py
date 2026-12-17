"""Une pièce du modèle : sa forme FreeCAD, sa matière et sa masse. Porté de
thyra (modele/porte/piece.py)."""

from __future__ import annotations

from dataclasses import dataclass, replace

import FreeCAD
import Part

# Masse volumique (g/cm³) : valeurs usuelles, estimées, à remplacer par celles
# des matières achetées.
BOULEAU = "Contreplaqué de bouleau verni"
CINTRABLE = "Contreplaqué cintrable peint"
PEINT = "Contreplaqué peint"
PLASTIQUE = "Plastique alimentaire"
PA12 = "PA12 alimentaire bleu"
PA12_ORDINAIRE = "PA12 ordinaire"  # imprimé aussi, jamais au contact des croquettes
SILICONE = "Silicone alimentaire"
INOX = "Inox"
CAOUTCHOUC = "Caoutchouc"
ACIER = "Acier"
COMPOSANT = "Composant du commerce"
CIRCUIT = "Carte électronique"
DENSITES_G_CM3 = {
    BOULEAU: 0.68, CINTRABLE: 0.50, PEINT: 0.50, PLASTIQUE: 0.95, PA12: 1.01,
    PA12_ORDINAIRE: 1.01,
    SILICONE: 1.15, INOX: 7.9, CAOUTCHOUC: 1.2, ACIER: 7.85, COMPOSANT: 1.4, CIRCUIT: 1.85,
}
IMPRIMES = (PA12, PA12_ORDINAIRE)


@dataclass(frozen=True)
class Fixation:
    """Où entre une vis : le dessous de sa tête, son sens vers la pointe (modèle, mm)."""

    point: tuple[float, float, float]
    sens: tuple[float, float, float]
    longueur: float


@dataclass(frozen=True)
class Piece:
    nom: str  # unique dans le modèle, ex. « Gamelle 2 »
    groupe: str  # ce que la vue 3D affiche ou masque
    designation: str
    materiau: str
    section: str  # ses dimensions, en clair
    locale: Part.Shape  # la forme dans son propre repère
    position: FreeCAD.Vector  # où son repère est posé (mm)
    masse_annoncee_g: float | None = None  # celle du vendeur, sinon estimée au volume
    # Ses éléments colorés (forme dans son repère, teinte de export.TEINTES).
    teintes: tuple[tuple[Part.Shape, str], ...] = ()
    # Sa place dans le bloc de dosage montré seul (dosage.SOUS_GROUPES).
    sous_groupe: str = ""
    # Une pièce faite de vis : la place de chacune, que la notice dessine.
    fixations: tuple[Fixation, ...] = ()

    @property
    def imprimee(self) -> bool:
        return self.materiau in IMPRIMES

    @property
    def forme(self) -> Part.Shape:
        """La forme à sa place dans le modèle."""
        forme = self.locale.copy()
        forme.translate(self.position)
        return forme

    @property
    def masse_kg(self) -> float:
        if self.masse_annoncee_g is not None:
            return self.masse_annoncee_g / 1000
        return self.locale.Volume / 1000 * DENSITES_G_CM3[self.materiau] / 1000

    @property
    def centre(self) -> FreeCAD.Vector:
        """Le centre de gravité, à sa place."""
        solides = self.forme.Solids
        volume = sum(s.Volume for s in solides)
        somme = FreeCAD.Vector(0, 0, 0)
        for s in solides:
            somme += s.CenterOfMass * (s.Volume / volume)
        return somme


def boite(x0, x1, y0, y1, z0, z1) -> Part.Shape:
    """Un pavé donné par ses bornes (mm)."""
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, FreeCAD.Vector(x0, y0, z0))


def cylindre(rayon, z0, z1, x=0.0, y=0.0) -> Part.Shape:
    """Un cylindre debout."""
    return Part.makeCylinder(rayon, z1 - z0, FreeCAD.Vector(x, y, z0))


def cylindre_x(rayon, x0, x1, y, z) -> Part.Shape:
    """Un cylindre couché le long de x."""
    return Part.makeCylinder(rayon, x1 - x0, FreeCAD.Vector(x0, y, z), FreeCAD.Vector(1, 0, 0))


def cylindre_y(rayon, y0, y1, x, z) -> Part.Shape:
    """Un cylindre couché le long de y."""
    return Part.makeCylinder(rayon, y1 - y0, FreeCAD.Vector(x, y0, z), FreeCAD.Vector(0, 1, 0))


def tronc(r0, r1, z0, z1) -> Part.Shape:
    """Un tronc de cône debout, sur l’axe du bec."""
    return Part.makeCone(r0, r1, z1 - z0, FreeCAD.Vector(0, 0, z0))


class Collecte:
    """Rassemble les pièces par groupe et leur donne un nom unique :
    « <désignation> <n> »."""

    def __init__(self, groupes: tuple[str, ...]):
        self.groupes = groupes
        self.par_groupe: dict[str, list[Piece]] = {g: [] for g in groupes}
        self.compte: dict[str, int] = {}

    def ajouter(self, groupe, designation, materiau, section, forme, masse_g=None, teintes=(),
                sous_groupe="", fixations=()) -> Piece:
        """`forme` est à sa place : le repère de la pièce est posé au coin bas
        de sa boîte englobante."""
        self.compte[designation] = self.compte.get(designation, 0) + 1
        b = forme.BoundBox
        position = FreeCAD.Vector(round(b.XMin, 3), round(b.YMin, 3), round(b.ZMin, 3))

        def locale(f: Part.Shape) -> Part.Shape:
            f = f.copy()
            f.translate(-position)
            return f

        piece = Piece(f"{designation} {self.compte[designation]}", groupe, designation, materiau, section,
                      locale(forme), position, masse_g, tuple((locale(f), t) for f, t in teintes), sous_groupe,
                      tuple(fixations))
        self.par_groupe[groupe].append(piece)
        return piece

    def percer(self, nom: str, outils: list[Part.Shape]) -> None:
        """Retire ces formes, à leur place, d’une pièce déjà ajoutée."""
        for pieces in self.par_groupe.values():
            for i, piece in enumerate(pieces):
                if piece.nom == nom:
                    forme = piece.forme.cut(outils)
                    forme.translate(-piece.position)
                    pieces[i] = replace(piece, locale=forme)

    def liste(self) -> list[Piece]:
        return [piece for g in self.groupes for piece in self.par_groupe[g]]
