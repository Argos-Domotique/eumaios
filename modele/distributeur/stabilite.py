"""L’îlot tient-il debout, un grand chien dressé contre lui ?

Le chien tient sur ses pattes arrière et s’appuie au corps. À l’équilibre, ce
que ses pattes avant poussent vaut : poids × recul du centre de gravité ÷ hauteur
des pattes. On le majore (`elan`). L’îlot bascule autour d’un bord de ses patins ;
on retient le bord le plus défavorable, donc toutes les directions.

Ce qui retient l’îlot est compté au plus bas : sans les gamelles, que l’on
retire, et sans ce que le chien appuie vers le bas. Les masses sont estimées : il
faut donc tenir une poussée plus forte encore, de MARGE_MASSES. Le glissement n’est pas
étudié. Rien n’a été essayé.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from distributeur.corps import interieur_reservoir
from distributeur.modele import Modele, interieur_bidon, points_patins
from parametres import CROQUETTES_KG_PAR_LITRE, MARGE_MASSES, ChienDresse

G = 9.81


@dataclass(frozen=True)
class Cas:
    reservoir_plein: bool
    bidon_plein: bool
    masse_kg: float  # lest compris
    # À la hauteur des pattes ; au-delà, l’îlot bascule.
    poussee_max_sans_lest_n: float
    poussee_max_n: float
    chien_max_kg: float  # le chien qui pousse autant, élan compris
    lest_necessaire_kg: float  # dans le pied, marge comprise ; 0 si rien


def poussee(chien: ChienDresse) -> float:
    """La poussée horizontale des pattes avant (N), élan compris."""
    return chien.masse_kg * G * chien.recul_centre / chien.hauteur_pattes * chien.elan


def enveloppe(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Le contour convexe des patins, dans le sens direct."""
    tries = sorted(set(points))

    def moitie(liste):
        pile: list[tuple[float, float]] = []
        for q in liste:
            while len(pile) > 1 and ((pile[-1][0] - pile[-2][0]) * (q[1] - pile[-2][1])
                                     - (pile[-1][1] - pile[-2][1]) * (q[0] - pile[-2][0])) <= 1e-9:
                pile.pop()
            pile.append(q)
        return pile[:-1]

    return moitie(tries) + moitie(tries[::-1])


def distances_aux_bords(point: tuple[float, float], contour: list[tuple[float, float]]) -> list[float]:
    """La distance (mm) du point à chaque bord, positive dedans."""
    distances = []
    for (xa, ya), (xb, yb) in zip(contour, contour[1:] + contour[:1]):
        dx, dy = xb - xa, yb - ya
        distances.append((dx * (point[1] - ya) - dy * (point[0] - xa)) / math.hypot(dx, dy))
    return distances


Charge = tuple[float, float, float]  # masse en kg, x, y


def _charges(modele: Modele, reservoir_plein: bool, bidon_plein: bool) -> list[Charge]:
    """Tout ce qui pèse sur les patins, sauf le lest."""
    charges = []
    for piece in modele.pieces:
        if piece.groupe != "Gamelles" and piece.designation not in ("Gamelle d’eau", "Lest"):
            centre = piece.centre
            charges.append((piece.masse_kg, centre.x, centre.y))
    p = modele.parametres
    if reservoir_plein:
        charges.append((p.reservoir_litres * CROQUETTES_KG_PAR_LITRE, 0.0, 0.0))
    if bidon_plein:
        centre = interieur_bidon(p).BoundBox.Center
        charges.append((p.bidon_litres, centre.x, centre.y))
    return charges


def _retenues(charges: list[Charge], contour) -> list[float]:
    """Par bord, masse × distance au bord (kg·mm) : ce qui retient l’îlot."""
    par_charge = [[m * d for d in distances_aux_bords((x, y), contour)] for m, x, y in charges]
    return [sum(bord) for bord in zip(*par_charge)]


def calculer(modele: Modele, chien: ChienDresse) -> list[Cas]:
    """Les quatre cas : réservoir et bidon, pleins et vides."""
    p = modele.parametres
    contour = enveloppe(points_patins(p))
    lieu_lest = (0.0, (p.pied_avant + p.pied_arriere) / 2)
    bras_lest = distances_aux_bords(lieu_lest, contour)
    voulu = poussee(chien) * chien.hauteur_pattes / G * MARGE_MASSES  # kg·mm
    cas = []
    for reservoir_plein in (True, False):
        for bidon_plein in (True, False):
            charges = _charges(modele, reservoir_plein, bidon_plein)
            sans = _retenues(charges, contour)
            avec = [r + p.lest_kg * b for r, b in zip(sans, bras_lest)]
            maxi_sans, maxi = (min(r) * G / chien.hauteur_pattes for r in (sans, avec))
            cas.append(Cas(reservoir_plein, bidon_plein, sum(m for m, _, _ in charges) + p.lest_kg,
                           maxi_sans, maxi, chien.masse_kg * maxi / poussee(chien),
                           max(0.0, *((voulu - r) / b for r, b in zip(sans, bras_lest)))))
    return cas


def volumes_l(modele: Modele) -> tuple[float, float]:
    """Le volume intérieur du réservoir et du bidon, en litres."""
    p = modele.parametres
    return interieur_reservoir(p).Volume / 1e6, interieur_bidon(p).Volume / 1e6
