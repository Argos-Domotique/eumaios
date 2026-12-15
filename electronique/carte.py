"""La carte d’Eumaios : **la seule source** du schéma électronique.

Chaque composant, chaque broche et le réseau qui la relie aux autres sont
écrits ici ; ``python3 electronique/generer.py`` en tire le projet KiCad
(``electronique/eumaios.kicad_sch``) et les données du site
(``docs-site/static/electronique/carte.json``). Ne retouche pas le
``.kicad_sch`` à la main : change ce fichier et régénère.

L’énergie circule ainsi :

- le bloc secteur alimente deux branches séparées, le module (``D2``) et le
  chargeur (``D3``). Le chargeur ne mesure donc que le courant de la batterie ;
- la batterie alimente le module par un interrupteur (``Q6``), ouvert avant la
  décharge profonde, puis par ``D6`` ;
- ``D2`` et ``D6`` se rejoignent sur ``V_MODULE`` : la tension la plus haute
  l’emporte, sans commande ni programme. Une coupure ne laisse donc aucun trou.

``D3`` sert aussi à la coupure basse : sans elle, la batterie remonterait par
la diode interne du transistor du chargeur jusqu’à ``V_MODULE``, et
contournerait ``Q6``.

La carte n’a été ni commandée ni essayée (version ``banc-essai``).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Broche:
    numero: str
    nom: str
    reseau: str | None  # None : non connectée (croix sur le schéma)
    cote: str = "gauche"  # côté du symbole : gauche ou droite


@dataclass(frozen=True)
class Composant:
    reference: str
    valeur: str
    role: str
    forme: str  # dessin du symbole : module, R, C, CP, DK, F, L
    bloc: str   # bloc du schéma où il est dessiné
    broches: tuple[Broche, ...]
    article: str = ""   # clé de catalogue.ARTICLES ; vide : hors de la carte, ou enfiché
    puce: bool = False  # présentée dans le tableau des puces
    note: str = ""

    def broche(self, nom: str) -> Broche:
        for b in self.broches:
            if b.nom == nom:
                return b
        raise KeyError(f"{self.reference} n’a pas de broche {nom!r}")


def _broches(*spec: tuple) -> tuple[Broche, ...]:
    """Broches numérotées dans l’ordre du boîtier : (nom, réseau[, côté])."""
    return tuple(Broche(str(i), s[0], s[1], s[2] if len(s) > 2 else "gauche")
                 for i, s in enumerate(spec, start=1))


def _module(reference, valeur, role, bloc, *broches, article="", puce=False, note="") -> Composant:
    return Composant(reference, valeur, role, "module", bloc, _broches(*broches), article, puce, note)


def _dipole(reference, valeur, role, forme, bloc, a, b, article=None, note="") -> Composant:
    return Composant(reference, valeur, role, forme, bloc,
                     _broches(("1", a, "gauche"), ("2", b, "droite")),
                     valeur if article is None else article, note=note)


def _r(reference, valeur, role, bloc, a, b, article=None):
    return _dipole(reference, valeur, role, "R", bloc, a, b, article)


def _c(reference, valeur, role, bloc, a, b="GND"):
    return _dipole(reference, valeur, role, "CP" if valeur.startswith("100µ") else "C", bloc, a, b)


def _diode(reference, valeur, role, bloc, anode, cathode):
    """Broche 1 : la cathode, comme sur les empreintes."""
    return Composant(reference, valeur, role, "DK", bloc,
                     (Broche("1", "K", cathode, "droite"), Broche("2", "A", anode, "gauche")), valeur)


def _pmos(reference, role, bloc, source, grille, drain):
    """AO4407A, SO-8 : 1 à 3 la source, 4 la grille, 5 à 8 le drain."""
    return _module(reference, "AO4407A", role, bloc,
                   ("S1", source), ("S2", source), ("S3", source), ("G", grille),
                   ("D1", drain, "droite"), ("D2", drain, "droite"), ("D3", drain, "droite"),
                   ("D4", drain, "droite"), article="AO4407A", puce=True)


def _nmos(reference, role, bloc, grille, drain):
    return _module(reference, "2N7002", role, bloc,
                   ("G", grille), ("S", "GND"), ("D", drain, "droite"), article="2N7002")


# --- ESP32-S3 DevKitC-1 ------------------------------------------------------
# Les deux connecteurs de la carte, broche par broche (documentation Espressif,
# ESP32-S3-DevKitC-1 v1.1) : J1 à gauche, J3 à droite, USB en bas.
ESP32_DEVKITC_1: tuple[tuple[str, str], ...] = tuple(
    [(f"J1-{i}", n) for i, n in enumerate(
        ["3V3", "3V3", "RST", "GPIO4", "GPIO5", "GPIO6", "GPIO7", "GPIO15",
         "GPIO16", "GPIO17", "GPIO18", "GPIO8", "GPIO3", "GPIO46", "GPIO9",
         "GPIO10", "GPIO11", "GPIO12", "GPIO13", "GPIO14", "5V", "GND"], start=1)]
    + [(f"J3-{i}", n) for i, n in enumerate(
        ["GND", "GPIO43", "GPIO44", "GPIO1", "GPIO2", "GPIO42", "GPIO41",
         "GPIO40", "GPIO39", "GPIO38", "GPIO37", "GPIO36", "GPIO35", "GPIO0",
         "GPIO45", "GPIO48", "GPIO47", "GPIO21", "GPIO20", "GPIO19", "GND",
         "GND"], start=1)]
)

# Broches qu’on n’affecte pas, et pourquoi.
BROCHES_A_EVITER = {
    "GPIO0": "broche de démarrage (strapping)",
    "GPIO3": "broche de démarrage (strapping)",
    "GPIO45": "broche de démarrage (strapping)",
    "GPIO46": "broche de démarrage (strapping)",
    "GPIO19": "USB natif (D−)",
    "GPIO20": "USB natif (D+)",
    "GPIO35": "PSRAM octale des modules N8R8",
    "GPIO36": "PSRAM octale des modules N8R8",
    "GPIO37": "PSRAM octale des modules N8R8",
    "GPIO38": "LED RGB de la DevKitC-1 v1.1",
    "GPIO48": "LED RGB de la DevKitC-1 v1.0",
    "GPIO43": "UART0 (console et programmation)",
    "GPIO44": "UART0 (console et programmation)",
}

# Affectation des broches : GPIO → (réseau, usage). Les mesures analogiques
# sont sur l’ADC1 : l’ADC2 ne se lit pas pendant que le Wi-Fi marche.
AFFECTATION_ESP32: dict[str, tuple[str, str]] = {
    "GPIO1": ("MESURE_BATTERIE", "Tension de la batterie (ADC1)"),
    "GPIO2": ("PRESENCE_SECTEUR", "Présence du secteur (ADC1)"),
}

# Le 3,3 V de la DevKitC-1 reste seul : la carte fait le sien (U6).
_RESEAU_FIXE = {"5V": "+5V", "GND": "GND"}


def _esp32() -> Composant:
    broches = tuple(
        Broche(numero, nom, _RESEAU_FIXE.get(nom) or AFFECTATION_ESP32.get(nom, (None,))[0],
               "gauche" if numero.startswith("J1") else "droite")
        for numero, nom in ESP32_DEVKITC_1)
    return Composant("U1", "ESP32-S3 DevKitC-1", "Microcontrôleur, enfiché : il porte le programme",
                     "module", "ESP32-S3", broches,
                     note="son 3,3 V n’alimente pas la carte : deux régulateurs reliés se combattraient")


SECTEUR, CHARGE, BATTERIE = "Bloc secteur", "Charge de la batterie", "Batterie et coupure basse"
RAIL_6V, RAILS_BAS = "6 V des servomoteurs", "5 V et 3,3 V"

COMPOSANTS: tuple[Composant, ...] = (
    # --- Bloc secteur ---
    _module("PS1", "Bloc secteur 18 V 60 W", "Hors du module : aucun 230 V n’entre dans le distributeur", SECTEUR,
            ("+", "PRISE_PLUS", "droite"), ("−", "GND", "droite")),
    _module("J1", "Prise 5,5 × 2,1 mm", "Reçoit la fiche du bloc secteur, positif au centre", SECTEUR,
            ("CENTRE", "PRISE_PLUS", "droite"), ("CORPS", "GND", "droite"), ("CONTACT", None, "droite"),
            article="Prise du bloc"),
    _pmos("Q1", "Arrête un bloc branché à l’envers", SECTEUR, "V_SECTEUR", "SECTEUR_GRILLE", "PRISE_PLUS"),
    _r("R1", "100k", "Grille de Q1, haut", SECTEUR, "V_SECTEUR", "SECTEUR_GRILLE"),
    _r("R2", "100k", "Grille de Q1, bas", SECTEUR, "SECTEUR_GRILLE", "GND"),
    _diode("D1", "SMBJ20A", "Écrête les pointes au branchement", SECTEUR, "GND", "V_SECTEUR"),
    _c("C1", "100µ 35V", "Amortit le branchement du bloc", SECTEUR, "V_SECTEUR"),
    _diode("D2", "SK56B", "Du secteur vers le module", SECTEUR, "V_SECTEUR", "V_MODULE"),
    _diode("D3", "SK56B", "Du secteur vers le chargeur ; empêche la batterie de contourner Q6", SECTEUR,
           "V_SECTEUR", "V_CHARGEUR"),
    _r("R3", "100k", "Présence du secteur : diviseur, haut", SECTEUR, "V_SECTEUR", "PRESENCE_SECTEUR"),
    _r("R4", "15k", "Présence du secteur : diviseur, bas", SECTEUR, "PRESENCE_SECTEUR", "GND"),
    _c("C2", "100n", "Présence du secteur : filtre", SECTEUR, "PRESENCE_SECTEUR"),
    _c("C3", "100µ 35V", "Réserve du module", SECTEUR, "V_MODULE"),

    # --- Charge ---
    _module("U2", "BQ24650", "Chargeur : 1 A, puis tension constante ; surveille la température", CHARGE,
            ("VCC", "CHG_VCC"), ("MPPSET", "CHG_MPP"), ("STAT1", "CHG_TEMOIN"), ("TS", "CHG_TS"),
            ("STAT2", None), ("VREF", "CHG_VREF"), ("TERM_EN", "MODE_LIFEPO4"), ("VFB", "CHG_VFB"),
            ("SRN", "V_BATTERIE", "droite"), ("SRP", "CHG_SRP", "droite"), ("GND", "GND", "droite"),
            ("REGN", "CHG_REGN", "droite"), ("LODRV", "CHG_BAS", "droite"), ("PH", "CHG_PH", "droite"),
            ("HIDRV", "CHG_HAUT", "droite"), ("BTST", "CHG_BTST", "droite"), ("EP", "GND", "droite"),
            article="BQ24650", puce=True),
    _module("Q2", "AO4882", "Les deux interrupteurs du chargeur", CHARGE,
            ("S2", "CHG_PH"), ("G2", "CHG_HAUT"), ("S1", "GND"), ("G1", "CHG_BAS"),
            ("D1", "CHG_PH", "droite"), ("D1 bis", "CHG_PH", "droite"),
            ("D2", "V_CHARGEUR", "droite"), ("D2 bis", "V_CHARGEUR", "droite"),
            article="AO4882", puce=True),
    _r("R5", "10", "Chargeur : filtre d’alimentation", CHARGE, "V_CHARGEUR", "CHG_VCC"),
    _c("C4", "1µ", "Chargeur : filtre d’alimentation", CHARGE, "CHG_VCC"),
    _c("C5", "10µ 50V", "Chargeur : entrée", CHARGE, "V_CHARGEUR"),
    _c("C6", "10µ 50V", "Chargeur : entrée", CHARGE, "V_CHARGEUR"),
    _r("R6", "124k", "Réduit la charge si le bloc faiblit : diviseur, haut", CHARGE, "V_SECTEUR", "CHG_MPP"),
    _r("R7", "10k", "Réduit la charge si le bloc faiblit : diviseur, bas", CHARGE, "CHG_MPP", "GND"),
    _c("C7", "1µ", "Chargeur : 6 V interne", CHARGE, "CHG_REGN"),
    _c("C8", "1µ", "Chargeur : référence 3,3 V", CHARGE, "CHG_VREF"),
    _diode("D4", "B5819W", "Chargeur : amorçage", CHARGE, "CHG_REGN", "CHG_BTST"),
    _c("C9", "100n", "Chargeur : amorçage", CHARGE, "CHG_BTST", "CHG_PH"),
    _dipole("L1", "15µ", "Chargeur : bobine", "L", CHARGE, "CHG_PH", "CHG_SRP"),
    _r("R8", "0R04", "Mesure du courant de charge, celui de la batterie seule", CHARGE, "CHG_SRP", "V_BATTERIE"),
    _c("C10", "100n", "Mesure du courant : filtre", CHARGE, "CHG_SRP", "V_BATTERIE"),
    _c("C11", "100n", "Mesure du courant : filtre", CHARGE, "CHG_SRP"),
    _c("C12", "10µ 50V", "Chargeur : sortie", CHARGE, "V_BATTERIE"),
    _c("C13", "10µ 50V", "Chargeur : sortie", CHARGE, "V_BATTERIE"),
    _r("R9", "1k", "Témoin de charge : courant", CHARGE, "CHG_VREF", "CHG_TEMOIN_A"),
    _diode("D5", "LED verte", "Témoin de charge, sur la carte", CHARGE, "CHG_TEMOIN_A", "CHG_TEMOIN"),
    _r("R10", "200k", "Tension de charge : diviseur, haut", CHARGE, "V_BATTERIE", "CHG_VFB", "200k 0,1%"),
    _c("C14", "22p", "Tension de charge : stabilité", CHARGE, "V_BATTERIE", "CHG_VFB"),
    _r("R11", "36k", "Tension de charge : diviseur, bas", CHARGE, "CHG_VFB", "CHG_FB_BAS", "36k 0,1%"),
    _r("R12", "510", "Tension de charge : diviseur, appoint", CHARGE, "CHG_FB_BAS", "GND"),
    _module("JP1", "Cavalier LiFePO4", "Absent : 13,6 V, pour les deux batteries. Présent : 14,4 V, LiFePO4 seulement",
            CHARGE, ("1", "CHG_VREF", "droite"), ("2", "MODE_LIFEPO4", "droite"), article="Cavalier"),
    _r("R13", "2k2", "Sans cavalier, garde 13,6 V", CHARGE, "MODE_LIFEPO4", "GND"),
    _nmos("Q3", "Avec le cavalier, ajoute R14", CHARGE, "MODE_LIFEPO4", "CHG_LIFEPO4"),
    _r("R14", "523k", "Passe la charge de 13,6 à 14,4 V", CHARGE, "CHG_VFB", "CHG_LIFEPO4"),
    _module("J3", "Bornier de la sonde", "Les deux fils de la sonde de température", CHARGE,
            ("SONDE", "CHG_TS", "droite"), ("0V", "GND", "droite"), article="Bornier 2"),
    _dipole("RT1", "Sonde 103AT-2", "Collée à la batterie : 10 kΩ à 25 °C", "R", CHARGE, "CHG_TS", "GND", ""),
    _r("R15", "5k1", "Fenêtre de température : haut", CHARGE, "CHG_VREF", "CHG_TS"),
    _r("R16", "39k", "Fenêtre de température : bas", CHARGE, "CHG_TS", "GND"),

    # --- Batterie ---
    _module("BT1", "Batterie 12 V", "Plomb 12 V 7 Ah, ou LiFePO4 12,8 V", BATTERIE,
            ("+", "BATTERIE_PLUS", "droite"), ("−", "GND", "droite")),
    _dipole("F1", "Fusible 5 A", "Dans le câble, au ras de la batterie", "F", BATTERIE, "BATTERIE_PLUS",
            "BORNE_BATTERIE", ""),
    _module("J2", "Bornier de la batterie", "Les deux fils de la batterie", BATTERIE,
            ("+", "BORNE_BATTERIE", "droite"), ("−", "GND", "droite"), article="Bornier 2"),
    _pmos("Q4", "Arrête une batterie branchée à l’envers", BATTERIE, "V_BATTERIE", "BATTERIE_GRILLE",
          "BORNE_BATTERIE"),
    _r("R17", "1M", "Grille de Q4, haut", BATTERIE, "V_BATTERIE", "BATTERIE_GRILLE"),
    _r("R18", "1M", "Grille de Q4, bas", BATTERIE, "BATTERIE_GRILLE", "GND"),
    _module("U3", "TPS3700", "Surveille la batterie et commande sa coupure", BATTERIE,
            ("OUTA", "COUPURE"), ("GND", "GND"), ("INA+", "BATTERIE_SEUIL"), ("INB−", "GND", "droite"),
            ("VDD", "U3_VDD", "droite"), ("OUTB", None, "droite"), article="TPS3700", puce=True),
    _r("R19", "1k", "U3 : filtre d’alimentation", BATTERIE, "V_BATTERIE", "U3_VDD"),
    _c("C15", "100n", "U3 : filtre d’alimentation", BATTERIE, "U3_VDD"),
    _r("R20", "499k", "Seuil de coupure : diviseur, haut", BATTERIE, "V_BATTERIE", "BATTERIE_SEUIL", "499k 0,1%"),
    _r("R21", "16k", "Seuil de coupure : diviseur, bas", BATTERIE, "BATTERIE_SEUIL", "GND", "16k 0,1%"),
    _r("R22", "3M9", "Écarte la remise en marche de la coupure", BATTERIE, "V_SECOURS", "BATTERIE_SEUIL"),
    _c("C16", "10µ 25V", "Ignore les creux brefs du démarrage d’un moteur", BATTERIE, "BATTERIE_SEUIL"),
    _r("R23", "1M", "Rappel de la commande de coupure", BATTERIE, "V_BATTERIE", "COUPURE"),
    _nmos("Q5", "Commande Q6", BATTERIE, "COUPURE", "COUPURE_TIRAGE"),
    _r("R24", "100k", "Q6 reste ouvert sans commande", BATTERIE, "V_BATTERIE", "COUPURE_GRILLE"),
    _r("R25", "100k", "Grille de Q6", BATTERIE, "COUPURE_GRILLE", "COUPURE_TIRAGE"),
    _pmos("Q6", "Coupe la batterie avant la décharge profonde", BATTERIE, "V_BATTERIE", "COUPURE_GRILLE",
          "V_SECOURS"),
    _r("R26", "22k", "Ramène V_SECOURS à 0 V une fois coupé", BATTERIE, "V_SECOURS", "GND"),
    _diode("D6", "SK56B", "De la batterie vers le module", BATTERIE, "V_SECOURS", "V_MODULE"),
    _r("R27", "1M", "Mesure de la batterie : diviseur, haut", BATTERIE, "V_BATTERIE", "MESURE_BATTERIE"),
    _r("R28", "180k", "Mesure de la batterie : diviseur, bas", BATTERIE, "MESURE_BATTERIE", "GND"),
    _c("C17", "100n", "Mesure de la batterie : filtre", BATTERIE, "MESURE_BATTERIE"),

    # --- 6 V ---
    _module("U4", "LMR33630", "Fait le 6 V des servomoteurs, 3 A", RAIL_6V,
            ("PGND", "GND"), ("VIN", "V_MODULE"), ("EN", "V_MODULE"), ("PG", None),
            ("FB", "6V_FB", "droite"), ("VCC", "6V_VCC", "droite"), ("BOOT", "6V_BOOT", "droite"),
            ("SW", "6V_SW", "droite"), ("EP", "GND", "droite"), article="LMR33630", puce=True),
    _c("C18", "10µ 50V", "6 V : entrée", RAIL_6V, "V_MODULE"),
    _c("C19", "220n", "6 V : entrée, au plus près", RAIL_6V, "V_MODULE"),
    _c("C20", "1µ", "6 V : alimentation interne", RAIL_6V, "6V_VCC"),
    _c("C21", "100n", "6 V : amorçage", RAIL_6V, "6V_BOOT", "6V_SW"),
    _dipole("L2", "10µH 7 A", "6 V : bobine", "L", RAIL_6V, "6V_SW", "+6V"),
    *(_c(f"C{n}", "22µ 25V", "6 V : sortie", RAIL_6V, "+6V") for n in range(22, 26)),
    _r("R29", "100k", "Réglage du 6 V, haut", RAIL_6V, "+6V", "6V_FB"),
    _r("R30", "20k", "Réglage du 6 V, bas", RAIL_6V, "6V_FB", "GND"),

    # --- 5 V et 3,3 V ---
    _module("U5", "TPS62933", "Fait le 5 V : ESP32-S3 et capteurs", RAILS_BAS,
            ("RT", None), ("EN", None), ("VIN", "V_MODULE"), ("GND", "GND"),
            ("SW", "5V_SW", "droite"), ("BST", "5V_BST", "droite"), ("SS", "5V_SS", "droite"),
            ("FB", "5V_FB", "droite"), article="TPS62933", puce=True,
            note="RT libre : 500 kHz ; EN libre : toujours en marche"),
    _c("C26", "10µ 50V", "5 V : entrée", RAILS_BAS, "V_MODULE"),
    _c("C27", "100n", "5 V : entrée, au plus près", RAILS_BAS, "V_MODULE"),
    _c("C28", "100n", "5 V : amorçage", RAILS_BAS, "5V_BST", "5V_SW"),
    _c("C29", "33n", "5 V : démarrage progressif", RAILS_BAS, "5V_SS"),
    _dipole("L3", "6µ8", "5 V : bobine", "L", RAILS_BAS, "5V_SW", "+5V"),
    _c("C30", "22µ 25V", "5 V : sortie", RAILS_BAS, "+5V"),
    _c("C31", "22µ 25V", "5 V : sortie", RAILS_BAS, "+5V"),
    _r("R31", "100k", "Réglage du 5 V, haut", RAILS_BAS, "+5V", "5V_FB"),
    _r("R32", "19k1", "Réglage du 5 V, bas", RAILS_BAS, "5V_FB", "GND"),
    _module("U6", "AP2112K-3.3", "Fait le 3,3 V des capteurs", RAILS_BAS,
            ("VIN", "+5V"), ("GND", "GND"), ("EN", "+5V"), ("NC", None, "droite"), ("VOUT", "+3V3", "droite"),
            article="AP2112K-3.3", puce=True),
    _c("C32", "1µ", "3,3 V : entrée", RAILS_BAS, "+5V"),
    _c("C33", "10µ 25V", "3,3 V : sortie", RAILS_BAS, "+3V3"),

    # --- ESP32-S3 ---
    _esp32(),
)

# Ce qui se branche sur la carte, dans ce ticket : l’énergie.
CONNECTEURS = (
    {"reference": "J1", "branche": "Bloc secteur", "sens": "Fiche de 5,5 × 2,1 mm, positif au centre"},
    {"reference": "J2", "branche": "Batterie, par son fusible", "sens": "+ et − marqués sur la carte"},
    {"reference": "J3", "branche": "Sonde de température de la batterie", "sens": "Les deux fils se valent"},
    {"reference": "JP1", "branche": "Cavalier", "sens": "Seulement avec une batterie LiFePO4"},
)


def composant(reference: str) -> Composant:
    for c in COMPOSANTS:
        if c.reference == reference:
            return c
    raise KeyError(reference)


def reseaux() -> dict[str, list[tuple[str, str]]]:
    """Chaque réseau et ses broches (référence, numéro), triés."""
    resultat: dict[str, list[tuple[str, str]]] = {}
    for c in COMPOSANTS:
        for b in c.broches:
            if b.reseau is not None:
                resultat.setdefault(b.reseau, []).append((c.reference, b.numero))
    return dict(sorted(resultat.items()))
