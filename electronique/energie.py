"""Ce que l’alimentation garantit, calculé au pire cas.

Les valeurs des pièces viennent de ``carte.py``, leur précision de
``catalogue.py``, les limites des puces de leurs fiches (``Article.fiche``).
Chaque résultat est une ``Plage`` : la valeur prévue et ses deux extrêmes,
quand toutes les tolérances s’ajoutent dans le mauvais sens.
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass
from itertools import product

from carte import COMPOSANTS, composant
from catalogue import ARTICLES


@dataclass(frozen=True)
class Plage:
    nominal: float
    mini: float
    maxi: float


_PREFIXES = {"R": 1.0, "k": 1e3, "M": 1e6}


def ohms(valeur: str) -> float:
    """« 5k1 » → 5100, « 0R04 » → 0,04, « 510 » → 510."""
    for lettre, facteur in _PREFIXES.items():
        if lettre in valeur:
            entier, _, decimales = valeur.partition(lettre)
            return float(f"{entier}.{decimales or 0}") * facteur
    return float(valeur)


def resistance(reference: str) -> tuple[float, float]:
    """La valeur (Ω) et son écart relatif au pire cas."""
    c = composant(reference)
    return ohms(c.valeur), ARTICLES[c.article].ecart


def pire_cas(f, *grandeurs: tuple[float, float, float], references: tuple[str, ...] = ()) -> Plage:
    """``f`` aux valeurs nominales, puis à tous les extrêmes. Les grandeurs sont
    des (nominal, mini, maxi) ; les résistances suivent, par référence."""
    toutes = list(grandeurs)
    for r in references:
        toutes.append(autour(*resistance(r)))
    resultats = [f(*coin) for coin in product(*[(g[1], g[2]) for g in toutes])]
    return Plage(f(*[g[0] for g in toutes]), min(resultats), max(resultats))


def autour(nominal: float, ecart: float) -> tuple[float, float, float]:
    return nominal, nominal * (1 - ecart), nominal * (1 + ecart)


# --- Entrée ------------------------------------------------------------------------

ENTREE_V = (17.46, 19.76)  # du bloc de 18 V − 3 % au bloc de 19 V + 4 %
CHUTE_SCHOTTKY_V = 0.55    # SK56B sous 3 à 4 A ; 0,75 V au plus sous 5 A d’après le catalogue
RDSON_AO4407A_OHM = 0.020  # fiche : 17 mΩ au plus à −6 V ; arrondi vers le haut, il chauffe
TENSION_MAX_AO4407A_V = 30
ECRETEUR_REPOS_V, ECRETEUR_MAX_V = 20.0, 32.4  # SMBJ20A
TENSION_MAX_CHARGEUR_V = 33  # BQ24650, VCC, limite absolue
PUISSANCE_BLOC_W = 60
COURANT_ENTREE_MAX_A = PUISSANCE_BLOC_W / ENTREE_V[0]


def tension_grille(reference: str, tension: float) -> float:
    """La tension entre grille et source de Q1 ou Q4, par son diviseur."""
    haut, bas = {"Q1": ("R1", "R2"), "Q4": ("R17", "R18")}[reference]
    h, b = resistance(haut)[0], resistance(bas)[0]
    return tension * h / (h + b)


def tension_mini_au_chargeur() -> float:
    return ENTREE_V[0] - COURANT_ENTREE_MAX_A * RDSON_AO4407A_OHM - CHUTE_SCHOTTKY_V


def v_module_sur_secteur() -> tuple[float, float]:
    return tension_mini_au_chargeur(), ENTREE_V[1]


# --- Charge (BQ24650) ----------------------------------------------------------------

VFB_V = autour(2.1, 0.005)          # ± 0,5 % de 0 à 85 °C
FUITE_VFB_A = (0.0, -100e-9, 100e-9)
FUITE_Q3_A = (0.0, 0.0, 100e-9)      # estimation : la fiche ne donne que 1 µA sous 60 V, ici 2,1 V
MESURE_COURANT_V = autour(0.040, 0.03)
VMPPSET_V = autour(1.2, 0.006)
FUITE_MPPSET_A = (0.0, 0.0, 1e-6)
VREF_V = 3.3
COURANT_TERM_EN_A = 60e-6


def tension_de_charge(cavalier: bool) -> Plage:
    if cavalier:
        def avec(vfb, fuite, haut, bas, appoint, ajout):
            r = bas + appoint
            return vfb * (1 + haut / (r * ajout / (r + ajout))) + fuite * haut
        return pire_cas(avec, VFB_V, FUITE_VFB_A, references=("R10", "R11", "R12", "R14"))

    def sans(vfb, fuite, fuite_q3, haut, bas, appoint):
        return vfb * (1 + haut / (bas + appoint)) + (fuite + fuite_q3) * haut
    return pire_cas(sans, VFB_V, FUITE_VFB_A, FUITE_Q3_A, references=("R10", "R11", "R12"))


def tension_term_en(cavalier: bool) -> float:
    return VREF_V if cavalier else COURANT_TERM_EN_A * resistance("R13")[0]


def courant_de_charge() -> Plage:
    return pire_cas(lambda v, r: v / r, MESURE_COURANT_V, references=("R8",))


def seuil_bloc_faible() -> Plage:
    """Sous cette tension du bloc, le chargeur réduit son courant."""
    return pire_cas(lambda v, fuite, haut, bas: v * (1 + haut / bas) + fuite * haut,
                    VMPPSET_V, FUITE_MPPSET_A, references=("R6", "R7"))


# --- Température de la batterie ---------------------------------------------------------

# Sonde Semitec 103AT-2, kΩ par °C (fiche « AT Thermistor »).
SONDE_KOHM = {-10: 42.47, 0: 27.28, 10: 17.96, 20: 12.09, 25: 10.0, 30: 8.313, 40: 5.827, 50: 4.160, 60: 3.020}
ECART_SONDE = 0.022  # 1 % sur la résistance, 1 % sur le coefficient B
SEUIL_FROID = (0.735, 0.725, 0.745)  # part de VREF ; au-dessus : trop froid
SEUIL_CHAUD = (0.450, 0.443, 0.457)  # au-dessous : trop chaud, arrêt


def _temperature(kohm: float) -> float:
    """Interpolée entre deux points de la fiche, en 1/T comme une thermistance."""
    points = sorted(SONDE_KOHM)
    for a, b in zip(points, points[1:]):
        if SONDE_KOHM[a] >= kohm >= SONDE_KOHM[b]:
            part = math.log(kohm / SONDE_KOHM[a]) / math.log(SONDE_KOHM[b] / SONDE_KOHM[a])
            ka, kb = a + 273.15, b + 273.15
            return 1 / (1 / ka + part * (1 / kb - 1 / ka)) - 273.15
    raise ValueError(f"{kohm} kΩ : hors de la table de la sonde")


@dataclass(frozen=True)
class Fenetre:
    froid: Plage
    chaud: Plage


def fenetre_de_temperature() -> Fenetre:
    def limite(seuil, ecart_sonde, haut, bas):
        ensemble = haut * seuil / (1 - seuil)       # sonde et R16, en parallèle
        sonde = ensemble * bas / (bas - ensemble)   # la sonde seule
        return _temperature(sonde / 1000 / (1 + ecart_sonde))
    sonde = (0.0, -ECART_SONDE, ECART_SONDE)
    return Fenetre(*(pire_cas(limite, seuil, sonde, references=("R15", "R16"))
                     for seuil in (SEUIL_FROID, SEUIL_CHAUD)))


def charge_permise(resistance_sonde_kohm: float) -> bool:
    haut, bas = resistance("R15")[0], resistance("R16")[0]
    sonde = resistance_sonde_kohm * 1000
    ensemble = bas if math.isinf(sonde) else sonde * bas / (sonde + bas)
    return SEUIL_CHAUD[0] < ensemble / (ensemble + haut) < SEUIL_FROID[0]


# --- Coupure basse (TPS3700) ---------------------------------------------------------------

VIT_BAISSE_V = (0.3945, 0.387, 0.400)
VIT_HAUSSE_V = (0.400, 0.396, 0.404)
FUITE_INA_A = (0.0, -25e-9, 25e-9)


def seuil_de_coupure() -> Plage:
    """Q6 fermé : R22 est en parallèle de R20."""
    def tension(vit, fuite, haut, bas, retour):
        ensemble = haut * retour / (haut + retour)
        return vit * (1 + ensemble / bas) + fuite * ensemble
    return pire_cas(tension, VIT_BAISSE_V, FUITE_INA_A, references=("R20", "R21", "R22"))


def seuil_de_remise() -> Plage:
    """Q6 ouvert : R22 est ramenée au 0 V par R26."""
    def tension(vit, fuite, haut, bas, retour, rappel):
        return vit * (1 + haut / bas + haut / (retour + rappel)) + fuite * haut
    return pire_cas(tension, VIT_HAUSSE_V, FUITE_INA_A, references=("R20", "R21", "R22", "R26"))


COURANT_CHARGEUR_SOMMEIL_UA = 15  # BQ24650, secteur absent
COURANT_TPS3700_UA = 13
FUITE_TRANSISTORS_UA = 2


def courant_apres_coupure_uA(tension: float = 11.0) -> float:
    """Ce qui vide encore la batterie, tout le module étant coupé."""
    chaines = (("R10", "R11", "R12"), ("R17", "R18"), ("R20", "R21"), ("R23",), ("R27", "R28"))
    diviseurs = sum(tension / sum(resistance(r)[0] for r in chaine) for chaine in chaines) * 1e6
    return diviseurs + COURANT_CHARGEUR_SOMMEIL_UA + COURANT_TPS3700_UA + FUITE_TRANSISTORS_UA


def jours_apres_coupure(reserve_Ah: float) -> float:
    return reserve_Ah / (courant_apres_coupure_uA() * 1e-6) / 24


# --- Passage sur la batterie --------------------------------------------------------------------

FUSIBLE_A = 5
COURANT_DOSEUR_MAX_A = 3.0   # plafond du circuit moteur, tenu par lui : moteurs.limite_de_courant
PUISSANCE_CARTE_POINTE_W = 3.0
RENDEMENT_CARTE = 0.85
ENTREE_MINI_6V_V = 7.0  # LMR33630 : 6,2 V / 0,95 de rapport cyclique, plus ses pertes sous 3 A
ENTREE_MINI_5V_V = 6.0  # TPS62933 : 5,2 V / 0,9, plus ses pertes


def courant_batterie_max_A() -> float:
    """Batterie presque vide : le pilote du moteur ne peut plus abaisser la
    tension, le moteur prend tout son courant à la batterie."""
    tension = seuil_de_coupure().mini - CHUTE_SCHOTTKY_V
    return COURANT_DOSEUR_MAX_A + PUISSANCE_CARTE_POINTE_W / RENDEMENT_CARTE / tension


def v_module_sur_batterie_mini() -> float:
    return (seuil_de_coupure().mini - CHUTE_SCHOTTKY_V
            - courant_batterie_max_A() * RDSON_AO4407A_OHM)  # Q6 ; Q4 est avant la mesure


# --- Mesures --------------------------------------------------------------------------------------

_DIVISEURS = {"PRESENCE_SECTEUR": ("R3", "R4"), "MESURE_BATTERIE": ("R27", "R28")}


def tension_mesuree(mesure: str, tension: float) -> Plage:
    return pire_cas(lambda haut, bas: tension * bas / (haut + bas), references=_DIVISEURS[mesure])


# --- 6 V, 5 V et 3,3 V -----------------------------------------------------------------------------

FREQUENCE_6V_HZ = 400e3
BOBINE_6V_H = 10e-6
LIMITE_VALLEE_6V_A = 2.9   # LMR33630, au plus bas
LIMITE_CRETE_6V_A = 5.05   # LMR33630, au plus haut
SATURATION_BOBINE_6V_A = 7.0
COURANT_ANNONCE_6V_A = 3.0
RENDEMENT_6V = 0.90            # estimation
# Ce que la carte peut fournir sans fin : 5 V, par les pistes et les traversées les
# plus fines ; 3,3 V, par la chaleur du régulateur (capteurs.temperature_regulateur_3v3).
# Les puces seules annoncent 3 A et 0,6 A.
COURANTS_MAX_A = {"5 V": 1.0, "3,3 V": 0.2}


def tension_6v() -> Plage:
    return pire_cas(lambda v, haut, bas: v * (1 + haut / bas), autour(1.0, 0.015), references=("R29", "R30"))


def courant_disponible_6v() -> float:
    """Le plus petit de ce que la fiche annonce et de ce que la limite de
    courant laisse passer, bobine à + 20 %, batterie presque vide."""
    entree = v_module_sur_batterie_mini() - COURANT_ANNONCE_6V_A * RDSON_AO4407A_OHM  # Q8
    sortie = tension_6v().nominal
    ondulation = (entree - sortie) * sortie / entree / (FREQUENCE_6V_HZ * BOBINE_6V_H * 1.2)
    return min(COURANT_ANNONCE_6V_A, LIMITE_VALLEE_6V_A + ondulation / 2)


def tension_5v() -> Plage:
    return pire_cas(lambda v, haut, bas: v * (1 + haut / bas), autour(0.8, 0.015), references=("R31", "R32"))


def tension_3v3() -> Plage:
    return Plage(*autour(3.3, 0.015))


# --- Chemins -----------------------------------------------------------------------------------------

def _passages() -> dict[str, set[str]]:
    """Où le courant fort peut passer : diodes dans leur sens, transistors de
    puissance, convertisseurs, bobines, fusible et résistances de mesure."""
    suites: dict[str, set[str]] = {}

    def relie(a, b, deux_sens=True):
        suites.setdefault(a, set()).add(b)
        if deux_sens:
            suites.setdefault(b, set()).add(a)

    for c in COMPOSANTS:
        noms = {b.nom: b.reseau for b in c.broches}
        if c.forme == "DK" and "GND" not in noms.values():
            relie(noms["A"], noms["K"], deux_sens=False)
        elif c.valeur == "AO4407A":
            relie(noms["S1"], noms["D1"])
        elif c.valeur == "AO4882":
            relie(noms["S2"], noms["D2"])  # dans l’autre sens, sa diode interne
        elif c.valeur in ("LMR33630", "TPS62933"):
            relie(noms["VIN"], noms["SW"], deux_sens=False)
        elif c.forme in ("L", "F") or (c.forme == "R" and c.article and ohms(c.valeur) < 1):
            relie(noms["1"], noms["2"])
    return suites


def reseaux_traverses(depart: str, arrivee: str, sans: tuple[str, ...] = ()) -> list[str]:
    """Le plus court chemin du courant fort d’un réseau à l’autre ; vide s’il
    n’y en a pas. ``sans`` : réseaux interdits."""
    suites, file, vus = _passages(), deque([[depart]]), {depart}
    while file:
        chemin = file.popleft()
        if chemin[-1] == arrivee:
            return chemin
        for suivant in sorted(suites.get(chemin[-1], ())):
            if suivant not in vus and suivant not in sans:
                vus.add(suivant)
                file.append([*chemin, suivant])
    return []
