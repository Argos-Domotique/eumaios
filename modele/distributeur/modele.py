"""L’îlot entier : socle, gamelles, corps, réservoir, bloc de dosage, carte et
batterie, bloc d’eau. Cotes dans parametres.py, composants et carte dans
sources.py. Le bloc de dosage est dessiné dans dosage.py ; le corps, le réservoir,
la carte et la batterie dans corps.py ; le socle, les gamelles, l’eau et le câble
dans socle.py.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from functools import cached_property

import FreeCAD

from distributeur import corps, dosage, socle
from distributeur.piece import Collecte, Piece
from parametres import Parametres

GROUPES = ("Socle", "Gamelles", "Corps", "Réservoir", dosage.GROUPE, "Carte et batterie", socle.EAU)
VIDE = 1.0  # mm³ : en dessous, deux pièces ne font que se toucher


@dataclass(frozen=True)
class Modele:
    parametres: Parametres
    pieces: tuple[Piece, ...]
    noms_groupes: tuple[str, ...] = GROUPES

    def groupes(self) -> list[str]:
        return list(self.noms_groupes)

    def groupe(self, nom: str) -> list[Piece]:
        return [p for p in self.pieces if p.groupe == nom]

    def piece(self, nom: str) -> Piece:
        return next(p for p in self.pieces if p.nom == nom)

    @cached_property
    def boite_englobante(self) -> FreeCAD.BoundBox:
        b = FreeCAD.BoundBox()
        for p in self.pieces:
            b.add(p.forme.BoundBox)
        return b

    @property
    def masse_kg(self) -> float:
        """À vide : ni croquettes, ni eau."""
        return sum(p.masse_kg for p in self.pieces)

    def traversees(self) -> list[tuple[str, str, float]]:
        """Les paires de pièces qui se traversent, et leur volume commun (mm³)."""
        formes = [(p.nom, p.forme, p.forme.BoundBox) for p in self.pieces]
        trouvees = []
        for i, (nom_a, a, ba) in enumerate(formes):
            for nom_b, b, bb in formes[i + 1:]:
                if not ba.intersect(bb):
                    continue
                volume = a.common(b).Volume
                if volume > VIDE:
                    trouvees.append((nom_a, nom_b, volume))
        return trouvees


def construire(p: Parametres) -> Modele:
    c = Collecte(GROUPES)
    for dessiner in (socle.ajouter_socle, socle.ajouter_gamelles, corps.ajouter_corps, corps.ajouter_reservoir,
                     dosage.ajouter, corps.ajouter_carte_et_batterie, socle.ajouter_eau, socle.ajouter_cable):
        dessiner(c, p)
    return Modele(p, tuple(c.liste()))


def bloc_seul(modele: Modele) -> Modele:
    """Le bloc de dosage sans le meuble, rangé par fonction."""
    pieces = tuple(replace(piece, groupe=piece.sous_groupe) for piece in modele.groupe(dosage.GROUPE))
    return Modele(modele.parametres, pieces, dosage.SOUS_GROUPES)
