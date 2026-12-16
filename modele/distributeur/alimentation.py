"""Le câble 18 V : va-t-il jusqu’à la prise, et que reste-t-il à la carte ?

Le pire cas : un bloc à sa tension la plus basse, la batterie qui se recharge à son
réglage le plus haut et le doseur qui force à 2 A, la limite du programme. La carte
prend alors une puissance fixe : plus la tension baisse, plus le courant monte.

Deux valeurs sont estimées : la résistivité du cuivre tiède et celle de la jonction
ajoutée. Rien n’a été mesuré.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from distributeur import sources
from distributeur.socle import longueur_cable_m
from parametres import Parametres

CUIVRE_OHM_MM2_M = 0.0185  # vers 35 °C
JONCTION_OHM = 0.05        # la fiche et la prise ajoutées
DISTANCE_PRISE_M = 2.0     # spec plans-distributeur


@dataclass(frozen=True)
class Alimentation:
    cable_bloc_m: float
    rallonge_m: float
    dans_le_meuble_m: float
    section_mm2: float
    puissance_w: float
    courant_a: float
    courant_max_a: float  # ce que la rallonge accepte
    tension_bloc_v: float
    chute_v: float
    tension_carte_v: float
    # Dessous, le chargeur réduit son courant : le pire des composants de la carte.
    entree_min_v: float

    @property
    def portee_m(self) -> float:
        """Du meuble au bloc, posé près de la prise."""
        return self.cable_bloc_m + self.rallonge_m - self.dans_le_meuble_m


def courant(puissance: float, tension: float, resistance: float) -> float:
    """Le courant qui apporte cette puissance au bout du câble."""
    reste = tension ** 2 - 4 * resistance * puissance
    if reste < 0:
        raise ValueError("le câble ne peut pas apporter cette puissance")
    return (tension - math.sqrt(reste)) / (2 * resistance)


def alimentation(p: Parametres) -> Alimentation:
    carte = sources.alimentation_carte()
    bloc = sources.composant("bloc-secteur")["reference"]
    cable_bloc, = sources.lire("câble de # m", sources.technique(bloc, "connecteur"))
    longueur, = sources.cotes_socle("rallonge", "^# m ;")
    brins, diametre = sources.cotes_socle("rallonge", "conducteurs de # × # mm")
    limite, = sources.lire("# A au plus", sources.socle("rallonge")["declare"])
    section = brins * math.pi * diametre ** 2 / 4
    resistance = 2 * longueur * CUIVRE_OHM_MM2_M / section + JONCTION_OHM
    tension = carte["entree_V"][0]
    puissance = next(b["total_W"] for b in carte["bilan"]["avec_cavalier"] if b["courant_doseur_A"] == 2)
    i = courant(puissance, tension, resistance)
    return Alimentation(cable_bloc, longueur, longueur_cable_m(p), section, puissance, i, limite, tension,
                        i * resistance, tension - i * resistance, carte["charge"]["bloc_faible_V"]["maxi"])
