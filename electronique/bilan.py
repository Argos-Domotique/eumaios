"""Puissance prise au bloc, autonomie sur batterie et durée de recharge.

Tout ici est une **estimation** : les rendements, la consommation moyenne et
la forme de la recharge restent à mesurer au ``banc-essai``. Les tensions et
les courants de charge viennent de ``energie.py``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import energie

PUISSANCE_BLOC_W = 60
TENSION_MOTEUR_V = 12
RENDEMENT_PILOTE = 0.95       # pilote du moteur, sans convertisseur : 0,2 Ω sous 3 A
RENDEMENT_CHARGEUR = 0.90
RENDEMENT_6V = 0.90
COURANT_SERVOMOTEUR_BLOQUE_A = 1.8

PUISSANCE_MOYENNE_W = 1.0     # carte et Wi-Fi, prise sur V_MODULE
ENERGIE_PAR_REPAS_WH = 2.0    # 6 portions
TENSION_BATTERIE_MOYENNE_V = 12.2


@dataclass(frozen=True)
class Batterie:
    nom: str
    tension_V: float
    capacite_Ah: float
    part_utile: float  # ce qu’on s’autorise à vider


BATTERIES = {
    "plomb": Batterie("Plomb 12 V 7 Ah, retenue", 12.0, 7.0, 0.5),
    "lifepo4": Batterie("LiFePO4 12,8 V 7,5 Ah, repli", 12.8, 7.5, 0.8),
}


def _perte_diode(tension: float) -> float:
    """Ce que la diode d’entrée ajoute, en proportion."""
    return 1 + energie.CHUTE_SCHOTTKY_V / (tension - energie.CHUTE_SCHOTTKY_V)


def puissance_du_bloc(courant_doseur_A: float, cavalier: bool = False) -> dict:
    """Le pire cas : le doseur force pendant la recharge, bloc au plus bas."""
    diode = _perte_diode(energie.ENTREE_V[0])
    charge = (energie.tension_de_charge(cavalier).maxi * energie.courant_de_charge().maxi
              / RENDEMENT_CHARGEUR * diode)
    doseur = TENSION_MOTEUR_V * courant_doseur_A / RENDEMENT_PILOTE * diode
    carte = energie.PUISSANCE_CARTE_POINTE_W / energie.RENDEMENT_CARTE * diode
    total = charge + doseur + carte
    return {
        "courant_doseur_A": courant_doseur_A,
        "postes": [
            {"poste": "Charge de la batterie", "puissance_W": round(charge, 1)},
            {"poste": "Moteur du doseur", "puissance_W": round(doseur, 1)},
            {"poste": "Carte et Wi-Fi, en pointe", "puissance_W": round(carte, 1)},
        ],
        "total_W": round(total, 1),
        "marge_W": round(PUISSANCE_BLOC_W - total, 1),
    }


def puissance_servomoteurs_W() -> float:
    """Les deux servomoteurs bloqués ensemble, sans le doseur ni la charge."""
    return (2 * COURANT_SERVOMOTEUR_BLOQUE_A * energie.tension_6v().nominal / RENDEMENT_6V
            * _perte_diode(energie.ENTREE_V[0]))


def autonomie_jours(batterie: str, repas_par_jour: int) -> float:
    b = BATTERIES[batterie]
    utile = b.tension_V * b.capacite_Ah * b.part_utile
    par_jour = ((PUISSANCE_MOYENNE_W * 24 + ENERGIE_PAR_REPAS_WH * repas_par_jour)
                * _perte_diode(TENSION_BATTERIE_MOYENNE_V))
    return utile / par_jour


# Recharge : 1 A jusqu’à un coude, puis un courant qui diminue. Le coude et les
# pertes sont des hypothèses prudentes, pas des données de fiche.
FIN_DE_RECHARGE = 0.95
_RECHARGE = {  # (batterie, cavalier) → (coude, Ah fournis par Ah rendu)
    ("plomb", False): (0.60, 1.15),
    ("lifepo4", False): (0.90, 1.02),
    ("lifepo4", True): (0.95, 1.02),
}


def recharge(batterie: str, cavalier: bool = False) -> dict:
    """De la part utile vidée jusqu’à 95 %, au courant de charge le plus faible."""
    if (batterie, cavalier) not in _RECHARGE:
        raise ValueError("le cavalier est réservé à la LiFePO4")
    coude, pertes = _RECHARGE[batterie, cavalier]
    b = BATTERIES[batterie]
    depart = 1 - b.part_utile
    heures_par_part = b.capacite_Ah * pertes / energie.courant_de_charge().mini
    duree = (coude - depart) * heures_par_part
    if coude < FIN_DE_RECHARGE:
        duree += (1 - coude) * heures_par_part * math.log((1 - coude) / (1 - FIN_DE_RECHARGE))
    return {
        "depart": depart,
        "fin": FIN_DE_RECHARGE,
        "a_rendre_Ah": (FIN_DE_RECHARGE - depart) * b.capacite_Ah * pertes,
        "duree_h": duree,
    }
