"""L’îlot entier : socle, gamelles, corps, réservoir, bloc de dosage, carte et
batterie, bloc d’eau. Cotes dans parametres.py, composants et carte dans
sources.py. Le bloc de dosage est dessiné en détail dans dosage.py ; le corps, le
réservoir, la carte et la batterie dans corps.py. Le socle et l’eau ne sont encore
que de grands volumes.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from functools import cached_property

import FreeCAD
import Part

from distributeur import corps, dosage, sources
from distributeur.corps import a_l_angle, dessus_socle
from distributeur.piece import (
    ACIER, BOULEAU, CAOUTCHOUC, COMPOSANT, DENSITES_G_CM3, INOX, PEINT, PLASTIQUE, Collecte, Piece, boite, cylindre,
    cylindre_x,
)
from parametres import Parametres

GROUPES = ("Socle", "Gamelles", "Corps", "Réservoir", dosage.GROUPE, "Carte et batterie", "Bloc d’eau")
VIDE = 1.0  # mm³ : en dessous, deux pièces ne font que se toucher


def _v(x, y, z=0.0) -> FreeCAD.Vector:
    return FreeCAD.Vector(x, y, z)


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


def angles_gamelles(p: Parametres) -> list[float]:
    """Degrés depuis l’avant, de la gauche vers la droite."""
    return [(i - (p.gamelles - 1) / 2) * p.gamelle_pas for i in range(p.gamelles)]


def points_patins(p: Parametres) -> list[tuple[float, float]]:
    """Les patins suivent le bord du socle : c’est sur eux que l’îlot bascule."""
    r = p.socle_rayon - p.patin_retrait
    avant = [a_l_angle(r, a) for a in range(-90, 91, 30)]
    cx, cy = p.socle_rayon - p.socle_angle, p.socle_arriere - p.socle_angle
    d = p.socle_angle - p.patin_retrait
    diagonale = d * math.sqrt(0.5)
    droite = [(r, cy / 2), (cx + diagonale, cy + diagonale), (cx, cy + d)]
    return avant + droite + [(-x, y) for x, y in droite]


def _contour_socle(p: Parametres) -> Part.Shape:
    r, arriere, a = p.socle_rayon, p.socle_arriere, p.socle_angle
    c = r - a, arriere - a
    k = a * math.sqrt(0.5)
    aretes = [
        Part.Arc(_v(-r, 0), _v(0, -r), _v(r, 0)).toShape(),
        Part.makeLine(_v(r, 0), _v(r, c[1])),
        Part.Arc(_v(r, c[1]), _v(c[0] + k, c[1] + k), _v(c[0], arriere)).toShape(),
        Part.makeLine(_v(c[0], arriere), _v(-c[0], arriere)),
        Part.Arc(_v(-c[0], arriere), _v(-c[0] - k, c[1] + k), _v(-r, c[1])).toShape(),
        Part.makeLine(_v(-r, c[1]), _v(-r, 0)),
    ]
    return Part.Face(Part.Wire(aretes))


def _socle(c: Collecte, p: Parametres) -> None:
    plateau = _contour_socle(p).extrude(_v(0, 0, p.socle_epaisseur))
    plateau.translate(_v(0, 0, p.patin_hauteur))
    c.ajouter("Socle", "Plateau du socle", BOULEAU, f"Épaisseur {p.socle_epaisseur:g} mm", plateau)
    for x, y in points_patins(p):
        c.ajouter("Socle", "Patin", CAOUTCHOUC, f"Ø {2 * p.patin_rayon:g} × {p.patin_hauteur:g} mm",
                  cylindre(p.patin_rayon, 0, p.patin_hauteur, x, y))
    if p.lest_kg:
        x, y0 = p.pied_demi_largeur - p.pied_paroi, p.pied_avant + p.pied_paroi
        y1 = p.pied_arriere - p.pied_paroi
        hauteur = p.lest_kg * 1e6 / DENSITES_G_CM3[ACIER] / (2 * x * (y1 - y0))
        z = dessus_socle(p)
        c.ajouter("Socle", "Lest", ACIER, f"{p.lest_kg:g} kg", boite(-x, x, y0, y1, z, z + hauteur))


def _bol(diametre, z, hauteur, x, y, paroi=1.0) -> Part.Shape:
    """Une gamelle du commerce, réduite à un bol droit."""
    r = diametre / 2
    return cylindre(r, z, z + hauteur, x, y).cut(cylindre(r - paroi, z + paroi, z + hauteur, x, y))


def _gamelles(c: Collecte, p: Parametres) -> None:
    for angle in angles_gamelles(p):
        x, y = a_l_angle(p.gamelle_distance, angle)
        c.ajouter("Gamelles", "Gamelle", INOX, f"Ø {p.gamelle_diametre:g} × {p.gamelle_hauteur:g} mm au plus",
                  _bol(p.gamelle_diametre, dessus_socle(p), p.gamelle_hauteur, x, y))


def _bloc_d_eau(c: Collecte, p: Parametres) -> None:
    G = "Bloc d’eau"
    X, e, z0 = p.eau_demi_largeur, p.eau_paroi, dessus_socle(p)
    caisse = boite(-X, X, p.eau_avant, p.eau_arriere, z0, p.eau_haut - e)
    dedans = (-X + e, X - e, p.eau_avant + e, p.eau_arriere - e)
    caisse = caisse.cut(boite(*dedans, z0, p.bidon_bas - e)).cut(boite(*dedans, p.bidon_bas, p.eau_haut - e))
    c.ajouter(G, "Caisse de l’eau", PEINT, f"Contreplaqué de {e:g} mm", caisse)
    c.ajouter(G, "Couvercle de l’eau", BOULEAU, f"Épaisseur {e:g} mm",
              boite(-X, X, p.eau_avant, p.eau_arriere, p.eau_haut - e, p.eau_haut))
    l, w, h = p.bidon
    y = (p.eau_avant + p.eau_arriere) / 2
    ext = boite(-l / 2, l / 2, y - w / 2, y + w / 2, p.bidon_bas, p.bidon_bas + h)
    c.ajouter(G, "Bidon d’eau", PLASTIQUE, f"{p.bidon_litres:g} L, {l:g} × {w:g} × {h:g} mm",
              ext.cut(interieur_bidon(p)))
    d, ep = sources.cotes("niveau-eau", "Ø # × # mm")
    c.ajouter(G, "Capteur du bidon", COMPOSANT, f"Ø {d:g} × {ep:g} mm",
              cylindre_x(d / 2, l / 2, l / 2 + ep, y, p.bidon_bas + 30), sources.masse_g("niveau-eau"))
    c.ajouter(G, "Gamelle d’eau", INOX, f"Ø {p.gamelle_diametre:g} × {p.gamelle_hauteur:g} mm",
              _bol(p.gamelle_diametre, z0, p.gamelle_hauteur, 0, p.gamelle_eau_centre))


def interieur_bidon(p: Parametres) -> Part.Shape:
    """Ce que le bidon contient, plein."""
    l, w, h = p.bidon
    e = p.bidon_paroi
    y = (p.eau_avant + p.eau_arriere) / 2
    return boite(-l / 2 + e, l / 2 - e, y - w / 2 + e, y + w / 2 - e, p.bidon_bas + e, p.bidon_bas + h - e)


def construire(p: Parametres) -> Modele:
    c = Collecte(GROUPES)
    for dessiner in (_socle, _gamelles, corps.ajouter_corps, corps.ajouter_reservoir, dosage.ajouter,
                     corps.ajouter_carte_et_batterie, _bloc_d_eau):
        dessiner(c, p)
    return Modele(p, tuple(c.liste()))


def bloc_seul(modele: Modele) -> Modele:
    """Le bloc de dosage sans le meuble, rangé par fonction."""
    pieces = tuple(replace(piece, groupe=piece.sous_groupe) for piece in modele.groupe(dosage.GROUPE))
    return Modele(modele.parametres, pieces, dosage.SOUS_GROUPES)
