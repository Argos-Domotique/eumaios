"""Ce que la carte garantit aux capteurs, à l’horloge et à la façade.

Même méthode que ``energie.py`` et ``moteurs.py`` : pire cas, d’après les
valeurs de ``carte.py`` et les fiches. Une **estimation** est signalée comme
telle : le ``banc-essai`` la mesurera.
"""

from __future__ import annotations

from dataclasses import dataclass

import energie
from energie import Plage, _pire_cas, _resistance
from moteurs import Alimentation

ADRESSES_I2C = {
    "Extenseur de broches (U13)": 0x20,
    "Niveau du réservoir (VL53L4CD, J18)": 0x29,
    "Horloge (U16)": 0x68,
}

# --- Capteur de poids (HX711) ----------------------------------------------------------

COURANT_HX711_A = 0.0015
PONT_DE_JAUGES_MINI_OHM = 800     # estimation ; 1 130 Ω pour le CZL635, non publié pour le 1 kg
SENSIBILITE_V_PAR_V = 1e-3        # CZL635 ; non publiée pour le 1 kg
BRUIT_HX711_V = 50e-9             # gain de 128, 10 mesures par seconde


def excitation() -> Plage:
    """Entre E+ et E−, derrière R100 : la puce et le capteur y prennent leur courant."""
    v33 = energie.tension_3v3()
    return _pire_cas(lambda v, serie: (v - COURANT_HX711_A * serie) / (1 + serie / PONT_DE_JAUGES_MINI_OHM),
                     (v33.nominal, v33.mini, v33.maxi), references=("R100",))


def bruit_de_pesee_g(capacite_g: float) -> float:
    """Le bruit de la puce seule, ramené en grammes."""
    return BRUIT_HX711_V / (SENSIBILITE_V_PAR_V * excitation().mini) * capacite_g


# --- Signaux lus --------------------------------------------------------------------------

def signaux_lus_par_l_esp32() -> dict[str, float]:
    """Tous viennent du 3,3 V de la carte : puces et rappels n’ont pas d’autre alimentation."""
    v33 = energie.tension_3v3().maxi
    return {signal: v33 for signal in ("SDA", "SCL", "POIDS_DT", "POIDS_EXTERNE", "BOUTON")}


def niveau_eau_lu(tension_du_capteur: float) -> Plage:
    """À l’entrée de l’extenseur, capteur à l’état haut."""
    return _pire_cas(lambda serie, rappel: tension_du_capteur * rappel / (serie + rappel), references=("R107", "R108"))


def courant_d_un_contact_A() -> float:
    return energie.tension_3v3().maxi / (_resistance("R110")[0] * (1 - _resistance("R110")[1]))


# --- Voyant -------------------------------------------------------------------------------------

def courant_du_voyant(tension_led: float) -> Plage:
    """Dans une couleur ; le transistor ne perd presque rien à ce courant."""
    v5 = energie.tension_5v()
    return _pire_cas(lambda v, r: (v - tension_led) / r, (v5.nominal, v5.mini, v5.maxi), references=("R130",))


# --- Horloge (DS3231) ------------------------------------------------------------------------------

CAPACITE_CR2032_AH = 0.220
COURANT_DS3231_PILE_A = 3.5e-6   # au plus, module éteint en permanence
PART_UTILE_CR2032 = 0.8          # estimation : la pile perd aussi un peu seule
DERIVE_DS3231 = 2e-6             # de 0 à 40 °C
_HEURES_PAR_AN = 24 * 365


def duree_de_la_pile_ans() -> float:
    return CAPACITE_CR2032_AH * PART_UTILE_CR2032 / COURANT_DS3231_PILE_A / _HEURES_PAR_AN


def derive_s_par_an() -> float:
    return DERIVE_DS3231 * _HEURES_PAR_AN * 3600


# --- Consommation ---------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Consommation:
    nom: str
    rail: str
    courant_A: float  # au plus
    connecteurs: tuple[str, ...] = ()


COURANT_PESEE_A = COURANT_HX711_A + 3.35 / PONT_DE_JAUGES_MINI_OHM
COURANT_RESERVE_I2C_A = 0.050  # ce qu’on s’autorise à y brancher

CONSOMMATIONS = (
    Consommation("ESP32-S3, Wi-Fi en émission (estimation)", "5 V", 0.36),
    Consommation("Encodeurs du doseur et de la réserve", "5 V", 0.022),
    Consommation("Capteur à effet Hall et contact du doseur", "5 V", 0.012),
    Consommation("Voyant, trois couleurs allumées", "5 V", 3 * courant_du_voyant(1.8).maxi, ("J21",)),
    Consommation("Capteur d’eau SEN0204", "5 V", 0.005, ("J19",)),
    Consommation("Capteur de poids et sa puce HX711", "3,3 V", COURANT_PESEE_A, ("J15",)),
    Consommation("Convertisseur de poids externe, en repli", "3,3 V", COURANT_PESEE_A, ("J16",)),
    Consommation("Niveau du réservoir VL53L4CD", "3,3 V", 0.040, ("J18",)),
    Consommation("Capteur d’eau SEN0715, en repli", "3,3 V", 0.007, ("J20",)),
    Consommation("Quatre contacts fermés : bascule, bouton et réserve", "3,3 V", 4 * courant_d_un_contact_A(),
                 ("J17", "J22", "J23", "J24")),
    Consommation("Horloge, extenseur et autres puces (estimation)", "3,3 V", 0.015),
    Consommation("Pilote pas à pas, en repli (estimation)", "3,3 V", 0.008),
    Consommation("Prise I2C de réserve, à ne pas dépasser", "3,3 V", COURANT_RESERVE_I2C_A, ("J25",)),
)


def courant_total(rail: str) -> float:
    """Tout en même temps. Le 3,3 V est tiré du 5 V, au même courant (régulateur linéaire)."""
    total = sum(c.courant_A for c in CONSOMMATIONS if c.rail == rail)
    return total + courant_total("3,3 V") if rail == "5 V" else total


RESISTANCE_THERMIQUE_AP2112K = 187  # °C/W, SOT-23-5, fiche


def temperature_regulateur_3v3(ambiante: float) -> float:
    chute = energie.tension_5v().maxi - energie.tension_3v3().mini
    return ambiante + chute * courant_total("3,3 V") * RESISTANCE_THERMIQUE_AP2112K


# --- Connecteurs ------------------------------------------------------------------------------------------

def alimentation(connecteur: str) -> Alimentation | None:
    """Ce que la carte fournit à un connecteur de capteur ou de façade, au pire cas."""
    v33, v5 = energie.tension_3v3(), energie.tension_5v()
    if connecteur == "J15":
        e = excitation()
        return Alimentation(e.mini, e.maxi, e.mini / PONT_DE_JAUGES_MINI_OHM + 0.001,
                            "3,3 V filtrés ; lu par la puce HX711 de la carte")
    en_3v3 = {"J16": (0.020, "3,3 V"), "J18": (0.050, "3,3 V et I2C"), "J20": (0.020, "3,3 V"),
              "J25": (COURANT_RESERVE_I2C_A, "3,3 V et I2C, 50 mA au plus")}
    if connecteur in en_3v3:
        courant, texte = en_3v3[connecteur]
        return Alimentation(v33.mini, v33.maxi, courant, texte)
    if connecteur == "J19":
        return Alimentation(v5.mini, v5.maxi, 0.020, "5 V")
    if connecteur in ("J17", "J22", "J23", "J24"):
        return Alimentation(v33.mini, v33.maxi, courant_d_un_contact_A(), "Lit un contact : 3,3 V, 3 mA")
    if connecteur == "J21":
        return Alimentation(v5.mini, v5.maxi, 3 * courant_du_voyant(1.8).maxi,
                            "5 V ; 3 à 7 mA par couleur, résistances comprises")
    return None
