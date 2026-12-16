"""La chaleur des puces et des pièces de puissance, au pire cas.

Température de la puce = air du boîtier + puissance perdue × résistance
thermique. Les résistances sont celles des fiches, en régime établi, à leur
valeur la plus haute ; celles des diodes et du 6 V sont des **estimations**
(la fiche ne les donne pas pour une carte à deux couches). Le ``banc-essai``
mesurera les températures.
"""

from __future__ import annotations

from dataclasses import dataclass

import bilan
import capteurs
import energie
import moteurs

AIR_C = 40.0  # dans le boîtier, en intérieur
MARGE_C = 5.0


@dataclass(frozen=True)
class Echauffement:
    references: tuple[str, ...]
    cas: str
    puissance_W: float
    resistance_C_par_W: float
    maximum_C: float
    estimation: bool = False

    @property
    def temperature_C(self) -> float:
        return AIR_C + self.puissance_W * self.resistance_C_par_W


# Fiches, régime établi (°C/W).
SO8_AO4407A, SO8_AO4882 = 75, 90
SOT583_TPS62933, VQFN_DRV8701, VQFN_BQ24650 = 112, 35, 44
SMB, HSOIC_LMR33630 = 65, 50  # estimations, avec le cuivre de leurs plans
R2512 = 55                    # estimation ; 3 W sur une pastille froide

COURANT_DRV8701_A = 0.0095    # fiche
COURANT_BQ24650_A = 0.025     # fiche, avec la commande de ses deux transistors
PERTE_COMMUTATION_PONT_W = 0.1  # estimation, à 20 kHz


def _courant(puissance: float) -> float:
    """Ce que D2 porte : le bloc au plus bas, le chargeur passe par D3."""
    return puissance / energie.tension_mini_au_chargeur()


def courant_du_module_sur_secteur(doseur_A: float) -> float:
    return _courant(moteurs.TENSION_MOTEUR_V * doseur_A / bilan.RENDEMENT_PILOTE
                    + energie.PUISSANCE_CARTE_POINTE_W / energie.RENDEMENT_CARTE)


def courant_du_module_sur_batterie(doseur_A: float) -> float:
    """Batterie presque vide : le moteur prend tout son courant à la batterie."""
    return energie.courant_batterie_max_A() - energie.COURANT_DOSEUR_MAX_A + doseur_A


def _perte(sortie_W: float, rendement: float, courant: float = 0.0, bobine_ohm: float = 0.0) -> float:
    """Ce que perd la puce d’un abaisseur, sa bobine déduite."""
    return sortie_W * (1 / rendement - 1) - courant ** 2 * bobine_ohm


def echauffements() -> tuple[Echauffement, ...]:
    doseur, programme = energie.COURANT_DOSEUR_MAX_A, moteurs.COURANT_PROGRAMME_A
    cinq = capteurs.courant_total("5 V")
    chute = energie.CHUTE_SCHOTTKY_V
    return (
        Echauffement(("Q4", "Q6", "Q8"), "5 A, la limite du fusible, sans fin",
                     energie.FUSIBLE_A ** 2 * energie.RDSON_AO4407A_OHM, SO8_AO4407A, 150),
        Echauffement(("Q1",), "Bloc de 60 W à fond", energie.COURANT_ENTREE_MAX_A ** 2 * energie.RDSON_AO4407A_OHM,
                     SO8_AO4407A, 150),
        Echauffement(("D2",), "Doseur à 3 A sur secteur, sans fin", courant_du_module_sur_secteur(doseur) * chute,
                     SMB, 150, True),
        Echauffement(("D6",), "Doseur à 2 A, la limite du programme, batterie presque vide, sans fin",
                     courant_du_module_sur_batterie(programme) * chute, SMB, 150, True),
        Echauffement(("D3",), "Charge à 1 A", energie.courant_de_charge().maxi * chute, SMB, 150, True),
        Echauffement(("Q2",), "Charge à 1 A",
                     energie.courant_de_charge().maxi ** 2 * moteurs.RDSON_AO4882_OHM + PERTE_COMMUTATION_PONT_W * 3,
                     SO8_AO4882, 150),
        Echauffement(("U2",), "Charge, bloc au plus haut", energie.ENTREE_V[1] * COURANT_BQ24650_A, VQFN_BQ24650, 125),
        Echauffement(("Q9", "Q10", "Q11", "Q12"), "Moteur à 3 A, sans fin",
                     doseur ** 2 * moteurs.RDSON_AO4882_OHM + PERTE_COMMUTATION_PONT_W, SO8_AO4882, 150),
        Echauffement(("U7", "U10"), "Bloc au plus haut", energie.ENTREE_V[1] * COURANT_DRV8701_A, VQFN_DRV8701, 150),
        Echauffement(("R40", "R60"), "Moteur à 3 A, sans fin", doseur ** 2 * 0.06, R2512, 155, True),
        Echauffement(("U4",), "Servomoteurs à 3 A, sans fin",
                     _perte(energie.COURANT_ANNONCE_6V_A * energie.tension_6v().nominal, energie.RENDEMENT_6V,
                            energie.COURANT_ANNONCE_6V_A, 0.045), HSOIC_LMR33630, 125, True),
        Echauffement(("U5",), "Toute l’électronique allumée", _perte(cinq * 5, 0.85), SOT583_TPS62933, 150),
        Echauffement(("U14",), "1 A en 12 V, sans fin", _perte(12 * moteurs.COURANT_12V_A, 0.93,
                                                              moteurs.COURANT_12V_A, 0.045), SOT583_TPS62933, 150),
        Echauffement(("U6",), "Tous les capteurs en 3,3 V",
                     capteurs.temperature_regulateur_3v3(0, capteurs.courant_total("3,3 V"))
                     / capteurs.RESISTANCE_THERMIQUE_AP2112K,
                     capteurs.RESISTANCE_THERMIQUE_AP2112K, 125),
    )


def description() -> dict:
    return {
        "air_C": AIR_C,
        "pieces": [{
            "references": list(e.references), "cas": e.cas, "puissance_W": round(e.puissance_W, 2),
            "temperature_C": round(e.temperature_C), "maximum_C": e.maximum_C, "estimation": e.estimation,
        } for e in echauffements()],
    }
