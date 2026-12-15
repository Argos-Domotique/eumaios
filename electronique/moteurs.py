"""Ce que la carte garantit aux moteurs, calculé au pire cas.

Même méthode que ``energie.py`` : les valeurs viennent de ``carte.py``, leur
précision de ``catalogue.py``, les limites des puces de leurs fiches. Une
**estimation** est signalée comme telle : le ``banc-essai`` la mesurera.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import log

import energie
from carte import COMPOSANTS, composant
from energie import Plage, _autour, _pire_cas, _resistance

# Les résistances de chaque sortie : mesure du courant, puis diviseur de la consigne.
_RESISTANCES = {"DOSEUR": ("R40", "R41", "R42"), "RESERVE": ("R60", "R61", "R62")}

# --- Limite de courant (DRV8701P) --------------------------------------------------

GAIN_DRV8701 = (20.0, 18.0, 22.0)        # entre 50 et 200 mV sur la résistance de mesure
DECALAGE_DRV8701_V = (0.050, 0.0, 0.250)
CHUTE_PORTE_V = (0.0, 0.0, 0.2)          # sortie haute du SN74LVC00A, sous 0,1 mA
DELAI_DRV8701_S = 3.5e-6                 # 2 µs de masquage, 1,5 µs d’établissement
INDUCTANCE_MOTEUR_MINI_H = 0.5e-3        # estimation : ni Pololu ni GoTronic ne la publient


def _depassement_A() -> float:
    """Ce que le courant gagne encore entre le seuil et la coupure."""
    return energie.ENTREE_V[1] / INDUCTANCE_MOTEUR_MINI_H * DELAI_DRV8701_S


def limite_de_courant(sortie: str, consigne: float) -> Plage:
    """Le courant que le circuit laisse passer, pour une ``consigne`` de 0 à 1
    (le rapport cyclique que le programme envoie sur ``LIMITE``)."""
    v33 = energie.tension_3v3()

    def limite(gain, decalage, alimentation, chute, mesure, haut, bas):
        reference = consigne * max(0.0, alimentation - chute) * bas / (haut + bas)
        return max(0.0, reference - decalage) / (gain * mesure)
    p = _pire_cas(limite, GAIN_DRV8701, DECALAGE_DRV8701_V, (v33.nominal, v33.mini, v33.maxi), CHUTE_PORTE_V,
                  references=_RESISTANCES[sortie])
    return Plage(p.nominal, p.mini, p.maxi + _depassement_A() if consigne else p.maxi)


def consigne_pour(sortie: str, courant: float) -> float:
    """La consigne à envoyer pour un courant limite donné, pièces à leur valeur prévue."""
    mesure, haut, bas = (_resistance(r)[0] for r in _RESISTANCES[sortie])
    return (courant * GAIN_DRV8701[0] * mesure + DECALAGE_DRV8701_V[0]) * (haut + bas) / bas / 3.3


def commande_du_pont(marche: int, avant: int, arriere: int) -> tuple[int, int]:
    """(IN1, IN2) du pilote. (1, 1) freine, (0, 0) laisse en roue libre."""
    return int(not (marche and arriere)), int(not (marche and avant))


# --- Signaux lus par l’ESP32-S3 ------------------------------------------------------

RETOUR_SERVOMOTEUR_MAX_V = 3.3  # fiche du SER0044


def signaux_lus() -> dict[str, float]:
    """La tension la plus haute de chaque signal de moteur, à la broche de l’ESP32-S3."""
    v33 = energie.tension_3v3().maxi
    lus = {}
    for sortie, (mesure, haut, bas) in _RESISTANCES.items():
        # L’amplificateur s’arrête à la consigne, plus ce que le courant gagne avant la coupure.
        consigne = _pire_cas(lambda h, b: v33 * b / (h + b), references=(haut, bas)).maxi
        lus[f"{sortie}_COURANT"] = consigne + _depassement_A() * GAIN_DRV8701[2] * _resistance(mesure)[0]
        for voie in "AB":  # puce alimentée par le 3,3 V de la carte
            lus[f"{sortie}_ENCODEUR_{voie}"] = v33
    for retour, diviseur in (("RETOUR_BEC", ("R86", "R87")), ("RETOUR_BASCULE", ("R88", "R89"))):
        lus[retour] = _pire_cas(lambda h, b: RETOUR_SERVOMOTEUR_MAX_V * b / (h + b), references=diviseur).maxi
    return lus


# --- Contact « doseur en place » ---------------------------------------------------------

SEUIL_MINI_2N7002_V = 1.0
SEUIL_AO4407A_V = 2.3
RAPPEL_INTERNE_MINI_OHM = 64e3  # nSLEEP de chaque DRV8701P


def _rappel_du_contact() -> float:
    """R34 et les rappels internes des deux pilotes."""
    return 1 / (1 / _resistance("R34")[0] + 2 / RAPPEL_INTERNE_MINI_OHM)


def tension_du_contact(contact_ferme: bool) -> float:
    if not contact_ferme:
        return 0.0
    rappel = _rappel_du_contact()
    return energie.tension_5v().mini * rappel / (rappel + _resistance("R33")[0])


def contact_force_par_l_extenseur() -> float:
    """Contact ouvert, extenseur réglé par erreur en sortie haute."""
    rappel = _resistance("R34")[0]
    return energie.tension_3v3().maxi * rappel / (rappel + _resistance("R35")[0])


def contact_lu(ferme: bool) -> float:
    """À l’entrée de l’extenseur, dont la fuite (1 µA) traverse R35."""
    return tension_du_contact(ferme) - 1e-6 * _resistance("R35")[0]


def grille_de_l_interrupteur(tension: float, contact_ferme: bool) -> float:
    """La tension entre source et grille de Q8."""
    if tension_du_contact(contact_ferme) <= 2.5:  # seuil au plus haut du 2N7002
        return 0.0
    haut, bas = _resistance("R36")[0], _resistance("R37")[0]
    return tension * haut / (haut + bas)


def _farads(valeur: str) -> float:
    nombre = valeur.split()[0]
    return float(nombre[:-1]) * {"µ": 1e-6, "n": 1e-9, "p": 1e-12}[nombre[-1]]


def duree_de_coupure_s() -> float:
    """Contact ouvert : C34 se vide, Q8 se ferme, puis V_MOTEURS tombe au
    rythme de C35. Les deux ponts, eux, s’arrêtent dès que C34 est vide."""
    contact = _resistance("R34")[0] * _farads(composant("C34").valeur) * log(5.25 / SEUIL_MINI_2N7002_V)
    haut, c = _resistance("R36")[0], _farads(composant("C35").valeur)
    tension = energie.ENTREE_V[1]
    grille = haut * c * log(grille_de_l_interrupteur(tension, True) / SEUIL_AO4407A_V)
    descente = tension * c * haut / SEUIL_AO4407A_V
    return contact + grille + descente


def appel_a_la_fermeture_A() -> float:
    """Le courant qui remplit les condensateurs de V_MOTEURS quand le contact se referme."""
    reserve = sum(_farads(c.valeur) for c in COMPOSANTS if c.forme in ("C", "CP")
                  and {b.reseau for b in c.broches} == {"V_MOTEURS", "GND"})
    tension = energie.ENTREE_V[1]
    grille = (tension - SEUIL_AO4407A_V) / _resistance("R37")[0] - SEUIL_AO4407A_V / _resistance("R36")[0]
    return reserve * grille / _farads(composant("C35").valeur)


# SMBJ20A : 24,5 V au plus sous 1 mA, 32,4 V sous 18,5 A.
CLAQUAGE_SMBJ20A_V, COURANT_SMBJ20A_A = 24.5, 18.5


def pointe_au_freinage_V() -> float:
    """V_MOTEURS si tout le courant limite revient du moteur."""
    pente = (energie.ECRETEUR_MAX_V - CLAQUAGE_SMBJ20A_V) / COURANT_SMBJ20A_A
    return CLAQUAGE_SMBJ20A_V + pente * energie.COURANT_DOSEUR_MAX_A


# --- Tensions et courants aux connecteurs ---------------------------------------------------

TENSION_MOTEUR_V = 12.0
COURANT_PROGRAMME_A = 2.0        # la limite que le programme demande au doseur
COURANT_12V_A = 1.0              # annoncé ; la puce et sa bobine en admettent plus
COURANT_PAS_A_PAS_A = 1.0        # par phase, pilote A4988 sans radiateur (Pololu)
COURANT_BROCHE_5V_A = 0.1
RDSON_AO4882_OHM = 0.027 * 1.5   # fiche, à 4,5 V, transistor chaud


def tension_12v() -> Plage:
    """Sur secteur. Sur batterie, la sortie suit la batterie, un peu plus bas."""
    return _pire_cas(lambda v, haut, appoint, bas: v * (1 + (haut + appoint) / bas), _autour(0.8, 0.015),
                     references=("R95", "R96", "R97"))


def v_moteurs_mini() -> float:
    """Batterie juste avant sa coupure, doseur à fond."""
    return energie.v_module_sur_batterie_mini() - energie.COURANT_DOSEUR_MAX_A * energie.RDSON_AO4407A_OHM


def rapport_cyclique(tension: float) -> float:
    """Ce que le programme ne doit pas dépasser pour donner 12 V au moteur."""
    return min(1.0, TENSION_MOTEUR_V / tension)


@dataclass(frozen=True)
class Alimentation:
    mini_V: float
    maxi_V: float
    courant_A: float
    texte: str


def alimentation(connecteur: str) -> Alimentation | None:
    """Ce que la carte fournit à un connecteur de moteur, au pire cas."""
    if connecteur in ("J5", "J6"):
        sortie = {"J5": "DOSEUR", "J6": "RESERVE"}[connecteur]
        v = v_moteurs_mini()
        pertes = COURANT_PROGRAMME_A * (2 * RDSON_AO4882_OHM + _resistance(_RESISTANCES[sortie][0])[0])
        return Alimentation(rapport_cyclique(v) * v - pertes, TENSION_MOTEUR_V, COURANT_PROGRAMME_A,
                            "12 V dans les deux sens, 2 A réglés, 3 A au plus ; encodeur en 5 V")
    if connecteur in ("J7", "J8", "J9"):
        v = energie.tension_6v()
        return Alimentation(v.mini, v.maxi, energie.courant_disponible_6v(), "6 V, 3 A pour les trois sorties")
    if connecteur in ("J10", "J12"):
        return Alimentation(v_moteurs_mini(), energie.ENTREE_V[1], COURANT_PAS_A_PAS_A,
                            "10 à 20 V au pilote, qui limite le courant ; 0,9 A par phase à régler")
    if connecteur == "J13":
        v = energie.tension_5v()
        return Alimentation(v.mini, v.maxi, COURANT_BROCHE_5V_A, "5 V")
    if connecteur == "J14":
        return Alimentation(v_moteurs_mini() - 0.5, tension_12v().maxi, COURANT_12V_A,
                            "12 V allumés par le programme, 1 A ; environ 10 V sur batterie faible")
    return None
