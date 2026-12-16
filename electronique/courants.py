"""Le courant de chaque piste de puissance et la largeur qu’il demande.

Règle IPC-2221, couche extérieure : I = 0,048 × ΔT^0,44 × A^0,725 (A en mil²).
Les deux faces sont extérieures, cuivre de 35 µm, échauffement admis 20 °C.

Le retour des courants passe par les plans de masse des deux faces ; seules les
autres pistes sont listées ici. ``router.py`` les trace à cette largeur, les
tests relisent le tracé (``trace_puissance.py``).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import capteurs
import energie
import moteurs

ECHAUFFEMENT_C = 20.0
CUIVRE_MM = 0.035
_MIL = 0.0254

# Les courants, au pire (A).
FUSIBLE_A = float(energie.FUSIBLE_A)  # le fusible de la batterie le laisse passer sans fin
MOTEUR_A = energie.COURANT_DOSEUR_MAX_A
SORTIE_6V_A = energie.COURANT_ANNONCE_6V_A
ENTREE_6V_A = SORTIE_6V_A * energie.tension_6v().maxi / energie.v_module_sur_batterie_mini() / energie.RENDEMENT_6V
CHARGE_A = energie.courant_de_charge().maxi
SORTIE_12V_A = moteurs.COURANT_12V_A
PAS_A_PAS_A = 2 * moteurs.COURANT_PAS_A_PAS_A
CINQ_VOLTS_A = capteurs.courant_total("5 V")


@dataclass(frozen=True)
class Trajet:
    """Des pastilles d’un même réseau, à relier par des pistes qui portent ``courant``."""
    reseau: str
    courant: float
    pastilles: tuple[tuple[str, str], ...]  # (référence, numéro)


def _trajet(reseau: str, courant: float, pastilles: str) -> Trajet:
    return Trajet(reseau, courant, tuple(tuple(p.split(".")) for p in pastilles.split()))


TRAJETS: tuple[Trajet, ...] = (
    _trajet("PRISE_PLUS", energie.COURANT_ENTREE_MAX_A, "J1.1 Q1.6"),
    _trajet("V_SECTEUR", energie.COURANT_ENTREE_MAX_A, "Q1.2 D1.1 C1.1 D3.2 D2.2"),
    _trajet("V_CHARGEUR", CHARGE_A, "D3.1 C5.1 C6.1 Q2.7"),
    _trajet("CHG_PH", CHARGE_A, "Q2.6 Q2.1 L1.1"),
    _trajet("CHG_SRP", CHARGE_A, "L1.2 R8.1"),
    _trajet("V_BATTERIE", FUSIBLE_A, "Q4.2 Q6.2"),
    _trajet("V_BATTERIE", CHARGE_A, "R8.2 C12.1 C13.1 Q6.2"),
    _trajet("BORNE_BATTERIE", FUSIBLE_A, "J2.1 Q4.6"),
    _trajet("V_SECOURS", FUSIBLE_A, "Q6.6 D6.2"),
    _trajet("V_MODULE", FUSIBLE_A, "D2.1 D6.1 C3.1 Q8.2"),
    _trajet("V_MODULE", CINQ_VOLTS_A, "Q8.2 C26.1"),
    _trajet("V_MOTEURS", FUSIBLE_A, "Q8.6 D7.1 C36.1 C47.1 Q9.7 Q10.7 Q11.7 Q12.7"),
    _trajet("V_MOTEURS", ENTREE_6V_A, "Q8.6 C18.1 U4.2"),
    _trajet("V_MOTEURS", PAS_A_PAS_A, "Q8.6 C83.1 J11.1"),
    _trajet("V_MOTEURS", SORTIE_12V_A, "Q8.6 C84.1"),
    *(t for nom, q, j, r in (("DOSEUR", 9, 5, 40), ("RESERVE", 11, 6, 60)) for t in (
        _trajet(f"{nom}_M1", MOTEUR_A, f"Q{q}.6 Q{q}.1 J{j}.1"),
        _trajet(f"{nom}_M2", MOTEUR_A, f"Q{q + 1}.6 Q{q + 1}.1 J{j}.2"),
        _trajet(f"{nom}_SHUNT", MOTEUR_A, f"Q{q}.3 Q{q + 1}.3 R{r}.1"))),
    _trajet("6V_SW", SORTIE_6V_A, "U4.8 L2.1"),
    _trajet("+6V", SORTIE_6V_A, "L2.2 C82.1 J7.2 J8.2 J9.2"),
    _trajet("5V_SW", CINQ_VOLTS_A, "U5.5 L3.1"),
    _trajet("+5V", CINQ_VOLTS_A, "L3.2 C31.1 P1.21"),
    _trajet("12V_SW", SORTIE_12V_A, "U14.5 L4.1"),
    _trajet("+12V_RESERVE", SORTIE_12V_A, "L4.2 C88.1 D8.1 J14.1"),
    *(_trajet(f"PAS_{b}", moteurs.COURANT_PAS_A_PAS_A, f"J11.{i} J12.{j}")
      for b, i, j in (("2B", 3, 4), ("2A", 4, 3), ("1A", 5, 1), ("1B", 6, 2))),
)

# Les fils qui mesurent un courant : la broche de la puce, et la pastille de la
# résistance d’où ils partent, avant toute piste de puissance.
MESURES = (
    (("U7", "21"), ("R40", "1")), (("U10", "21"), ("R60", "1")),
    (("U2", "10"), ("R8", "1")), (("U2", "9"), ("R8", "2")),
)


def largeur_min(courant: float, echauffement: float = ECHAUFFEMENT_C) -> float:
    """La plus petite largeur (mm) qui porte ce courant."""
    section_mil2 = (courant / (0.048 * echauffement ** 0.44)) ** (1 / 0.725)
    return section_mil2 * _MIL ** 2 / CUIVRE_MM


PAROI_TRAVERSEE_MM = 0.020


def courant_d_une_traversee(percage: float, echauffement: float = ECHAUFFEMENT_C) -> float:
    """Une traversée, sa paroi de 20 µm, à la constante prudente des couches intérieures."""
    section_mil2 = math.pi * percage * PAROI_TRAVERSEE_MM / _MIL ** 2
    return 0.024 * echauffement ** 0.44 * section_mil2 ** 0.725
