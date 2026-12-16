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

Tous les moteurs prennent leur énergie sur ``V_MOTEURS``, derrière un seul
interrupteur (``Q8``). Le contact « doseur en place » le tient fermé ; ouvert ou
débranché, il coupe tout, sans passer par le programme.

Les capteurs reçoivent 3,3 V, sauf le capteur d’eau SEN0204, en 5 V. Les
contacts ferment vers la masse : un fil coupé se lit « ouvert ». L’horloge
(``U16``) a sa propre pile, que rien d’autre ne vide.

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

    @property
    def nom_imprime(self) -> str:
        """Le nom tel qu’il est écrit sur la carte, à côté de la broche."""
        return self.nom.replace("−", "-").replace(" V", "V").replace(",", ".")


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


def _ao4882(reference, role, bloc, s1, g1, d1, s2, g2, d2):
    """AO4882, SO-8 : deux transistors N."""
    return _module(reference, "AO4882", role, bloc,
                   ("S2", s2), ("G2", g2), ("S1", s1), ("G1", g1),
                   ("D1", d1, "droite"), ("D1 bis", d1, "droite"),
                   ("D2", d2, "droite"), ("D2 bis", d2, "droite"), article="AO4882", puce=True)


def _tps62933(reference, role, bloc, prefixe, entree, marche=None, note=""):
    return _module(reference, "TPS62933", role, bloc,
                   ("RT", None), ("EN", marche), ("VIN", entree), ("GND", "GND"),
                   ("SW", f"{prefixe}_SW", "droite"), ("BST", f"{prefixe}_BST", "droite"),
                   ("SS", f"{prefixe}_SS", "droite"), ("FB", f"{prefixe}_FB", "droite"),
                   article="TPS62933", puce=True, note=note)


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
    "GPIO4": ("DOSEUR_COURANT", "Courant du doseur (ADC1)"),
    "GPIO5": ("RESERVE_COURANT", "Courant du moteur de réserve (ADC1)"),
    "GPIO6": ("RETOUR_BEC", "Position du bec (ADC1)"),
    "GPIO7": ("RETOUR_BASCULE", "Position de la pesée (ADC1)"),
    "GPIO8": ("SDA", "I2C, données : extenseur, horloge, niveau du réservoir, réserve"),
    "GPIO9": ("SCL", "I2C, horloge"),
    "GPIO15": ("DOSEUR_MARCHE", "Vitesse du doseur (PWM ; 0 : frein)"),
    "GPIO16": ("DOSEUR_LIMITE", "Limite de courant du doseur (PWM filtré)"),
    "GPIO17": ("DOSEUR_ENCODEUR_A", "Encodeur du doseur, voie A"),
    "GPIO18": ("DOSEUR_ENCODEUR_B", "Encodeur du doseur, voie B"),
    "GPIO10": ("RESERVE_MARCHE", "Vitesse du moteur de réserve (PWM ; 0 : frein)"),
    "GPIO11": ("RESERVE_LIMITE", "Limite de courant du moteur de réserve (PWM filtré)"),
    "GPIO12": ("RESERVE_ENCODEUR_A", "Encodeur de réserve, voie A"),
    "GPIO13": ("RESERVE_ENCODEUR_B", "Encodeur de réserve, voie B"),
    "GPIO14": ("BEC", "Servomoteur du bec, ou pas du moteur pas à pas qui le remplace"),
    "GPIO21": ("BASCULE", "Servomoteur de la pesée"),
    "GPIO47": ("SERVO_RESERVE", "Servomoteur de réserve"),
    "GPIO39": ("POIDS_SCK", "Horloge des deux convertisseurs de poids (au repos : 0)"),
    "GPIO40": ("POIDS_DT", "Poids, puce HX711 de la carte (0 : mesure prête)"),
    "GPIO41": ("POIDS_EXTERNE", "Poids, convertisseur externe en repli (0 : mesure prête)"),
    "GPIO42": ("BOUTON", "Bouton en façade (0 : appuyé)"),
}

# Les commandes lentes passent par un extenseur I2C (U13) : l’ESP32-S3 n’a pas
# assez de broches. Au démarrage, toutes les siennes sont des entrées ; les
# résistances de rappel gardent alors les moteurs arrêtés.
AFFECTATION_EXTENSION: dict[str, tuple[str, str]] = {
    "P00": ("DOSEUR_AVANT", "Sens du doseur : avant"),
    "P01": ("DOSEUR_ARRIERE", "Sens du doseur : arrière"),
    "P02": ("RESERVE_AVANT", "Sens du moteur de réserve : avant"),
    "P03": ("RESERVE_ARRIERE", "Sens du moteur de réserve : arrière"),
    "P04": ("MARCHE_12V", "Sortie 12 V de réserve (1 : allumée)"),
    "P05": ("PAS_ARRET", "Pilote pas à pas (1 : arrêté)"),
    "P06": ("PAS_SENS", "Sens du moteur pas à pas"),
    "P07": ("LECTURE_CONTACT", "Doseur en place (1 : oui)"),
    "P10": ("EFFET_HALL", "Capteur à effet Hall du bec (0 : aimant devant)"),
    "P11": ("FIN_BASCULE", "Pesée revenue en place (0 : oui)"),
    "P12": ("NIVEAU_EAU", "Capteur du niveau d’eau"),
    "P13": ("VOYANT_ROUGE", "Voyant, rouge (1 : allumé)"),
    "P14": ("VOYANT_VERT", "Voyant, vert (1 : allumé)"),
    "P15": ("VOYANT_BLEU", "Voyant, bleu (1 : allumé)"),
    "P16": ("CONTACT_RESERVE_1", "Contact de réserve 1 (0 : fermé)"),
    "P17": ("CONTACT_RESERVE_2", "Contact de réserve 2 (0 : fermé)"),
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


BARRETTES = "Barrettes de l’ESP32-S3"


def _barrette(reference: str, connecteur: str) -> Composant:
    """Une des deux barrettes où s’enfiche la DevKitC-1, broche pour broche."""
    broches = tuple(Broche(b.numero.removeprefix(f"{connecteur}-"), b.nom, b.reseau, b.cote)
                    for b in _esp32().broches if b.numero.startswith(f"{connecteur}-"))
    return Composant(reference, f"Barrette femelle 22 ({connecteur})", f"Reçoit le connecteur {connecteur} de la "
                     "DevKitC-1", "module", BARRETTES, broches, "Barrette 22")


SECTEUR, CHARGE, BATTERIE = "Bloc secteur", "Charge de la batterie", "Batterie et coupure basse"
RAIL_6V, RAILS_BAS = "6 V des servomoteurs", "5 V et 3,3 V"
COUPURE, EXTENSEUR = "Coupure des moteurs", "Extenseur de broches"
MOTEUR_DOSEUR, MOTEUR_RESERVE = "Moteur du doseur", "Moteur de réserve"
SERVOMOTEURS, PAS_A_PAS, RESERVE_12V = "Servomoteurs", "Moteur pas à pas, en repli", "Sortie 12 V de réserve"
POIDS, NIVEAUX, CONTACTS = "Capteur de poids", "Niveaux et prise I2C", "Contacts et bouton"
HORLOGE, VOYANT = "Horloge", "Voyant tricolore"


def _sortie_moteur(nom: str, bloc: str, u: int, q: int, r: int, c: int, j: int) -> tuple[Composant, ...]:
    """Une sortie pour moteur à courant continu et son encodeur. Le doseur et la
    réserve sont deux appels de cette fonction : les deux sorties sont identiques.

    Les portes de U(u+1) font de ``MARCHE`` et des deux sens les commandes du
    pont : ``MARCHE`` à 0 freine, quel que soit le sens. Les deux dernières
    recopient ``LIMITE`` au niveau du 3,3 V de la carte, plus précis que celui
    de la DevKitC-1 : c’est lui qui borne le courant."""
    def n(suffixe):
        return f"{nom}_{suffixe}"
    return (
        _module(f"J{j}", "Connecteur de moteur", "Moteur et son encodeur", bloc,
                ("M1", n("M1"), "droite"), ("M2", n("M2"), "droite"), ("0 V", "GND", "droite"),
                ("5 V", "+5V", "droite"), ("A", n("ENCODEUR_A_5V"), "droite"),
                ("B", n("ENCODEUR_B_5V"), "droite"), article="Broches 6"),
        _module(f"U{u}", "DRV8701P", "Commande le pont du moteur et limite son courant", bloc,
                ("VM", "V_MOTEURS"), ("VCP", n("VCP")), ("CPH", n("CPH")), ("CPL", n("CPL")), ("GND", "GND"),
                ("VREF", n("VREF")), ("AVDD", n("AVDD")), ("DVDD", n("DVDD")), ("nFAULT", None), ("SNSOUT", None),
                ("SO", n("MESURE"), "droite"), ("IDRIVE", n("IDRIVE"), "droite"),
                ("nSLEEP", "DOSEUR_EN_PLACE", "droite"), ("IN2", n("IN2"), "droite"), ("IN1", n("IN1"), "droite"),
                ("GND bis", "GND", "droite"), ("GH1", n("GH1"), "droite"), ("SH1", n("M1"), "droite"),
                ("GL1", n("GL1"), "droite"), ("SN", "GND", "droite"), ("SP", n("SHUNT"), "droite"),
                ("GL2", n("GL2"), "droite"), ("SH2", n("M2"), "droite"), ("GH2", n("GH2"), "droite"),
                ("EP", "GND", "droite"), article="DRV8701P", puce=True),
        _module(f"U{u + 1}", "SN74LVC00A", "Sens et frein du moteur ; borne la consigne de courant", bloc,
                ("1A", n("MARCHE")), ("1B", n("ARRIERE")), ("1Y", n("IN1")),
                ("2A", n("MARCHE")), ("2B", n("AVANT")), ("2Y", n("IN2")), ("GND", "GND"),
                ("3Y", n("LIMITE_INVERSE"), "droite"), ("3A", n("LIMITE"), "droite"), ("3B", n("LIMITE"), "droite"),
                ("4Y", n("CONSIGNE"), "droite"), ("4A", n("LIMITE_INVERSE"), "droite"),
                ("4B", n("LIMITE_INVERSE"), "droite"), ("VCC", "+3V3", "droite"), article="SN74LVC00A", puce=True),
        _module(f"U{u + 2}", "74LVC2G17", "Abaisse à 3,3 V les signaux de l’encodeur", bloc,
                ("1A", n("ENCODEUR_A_LU")), ("GND", "GND"), ("2A", n("ENCODEUR_B_LU")),
                ("2Y", n("ENCODEUR_B"), "droite"), ("VCC", "+3V3", "droite"), ("1Y", n("ENCODEUR_A"), "droite"),
                article="74LVC2G17", puce=True),
        _ao4882(f"Q{q}", "Pont du moteur, borne M1", bloc, s1=n("SHUNT"), g1=n("GL1"), d1=n("M1"),
                s2=n("M1"), g2=n("GH1"), d2="V_MOTEURS"),
        _ao4882(f"Q{q + 1}", "Pont du moteur, borne M2", bloc, s1=n("SHUNT"), g1=n("GL2"), d1=n("M2"),
                s2=n("M2"), g2=n("GH2"), d2="V_MOTEURS"),
        _r(f"R{r}", "0R06", "Mesure du courant du moteur", bloc, n("SHUNT"), "GND"),
        _r(f"R{r + 1}", "15k", "Courant limite : diviseur, haut", bloc, n("CONSIGNE"), n("VREF")),
        _r(f"R{r + 2}", "100k", "Courant limite : diviseur, bas", bloc, n("VREF"), "GND"),
        _r(f"R{r + 3}", "33k", "Vitesse de commutation du pont", bloc, n("IDRIVE"), "GND"),
        _r(f"R{r + 4}", "10k", "Mesure du courant : filtre", bloc, n("MESURE"), n("COURANT")),
        _r(f"R{r + 5}", "10k", "Encodeur A : rappel", bloc, "+5V", n("ENCODEUR_A_5V")),
        _r(f"R{r + 6}", "10k", "Encodeur B : rappel", bloc, "+5V", n("ENCODEUR_B_5V")),
        _r(f"R{r + 7}", "1k", "Encodeur A : protection", bloc, n("ENCODEUR_A_5V"), n("ENCODEUR_A_LU")),
        _r(f"R{r + 8}", "1k", "Encodeur B : protection", bloc, n("ENCODEUR_B_5V"), n("ENCODEUR_B_LU")),
        _r(f"R{r + 9}", "10k", "Sans programme : frein", bloc, n("MARCHE"), "GND"),
        _r(f"R{r + 10}", "10k", "Sans programme : pas de courant", bloc, n("LIMITE"), "GND"),
        _r(f"R{r + 11}", "10k", "Sans programme : pas de sens", bloc, n("AVANT"), "GND"),
        _r(f"R{r + 12}", "10k", "Sans programme : pas de sens", bloc, n("ARRIERE"), "GND"),
        _c(f"C{c}", "10µ 25V", "Courant limite : filtre", bloc, n("VREF")),
        _c(f"C{c + 1}", "100n", "Mesure du courant : filtre", bloc, n("COURANT")),
        _c(f"C{c + 2}", "1µ", "Pilote : pompe de charge", bloc, n("VCP"), "V_MOTEURS"),
        _c(f"C{c + 3}", "100n", "Pilote : pompe de charge", bloc, n("CPH"), n("CPL")),
        _c(f"C{c + 4}", "1µ", "Pilote : 4,8 V interne", bloc, n("AVDD")),
        _c(f"C{c + 5}", "1µ", "Pilote : 3,3 V interne", bloc, n("DVDD")),
        _c(f"C{c + 6}", "100n", "Pilote : alimentation, au plus près", bloc, "V_MOTEURS"),
        _c(f"C{c + 7}", "10µ 50V", "Pont : alimentation", bloc, "V_MOTEURS"),
        _c(f"C{c + 8}", "100n", "Portes : alimentation", bloc, "+3V3"),
        _c(f"C{c + 9}", "100n", "Encodeur : alimentation de la puce", bloc, "+3V3"),
    )


def _extenseur() -> Composant:
    def port(nom):
        return AFFECTATION_EXTENSION.get(nom, (None,))[0]
    return _module("U13", "TCA9535", "Seize broches de plus, pour les commandes lentes", EXTENSEUR,
                   ("INT", None), ("A1", "GND"), ("A2", "GND"), *((f"P0{i}", port(f"P0{i}")) for i in range(8)),
                   ("GND", "GND"), *((f"P1{i}", port(f"P1{i}"), "droite") for i in range(8)),
                   ("A0", "GND", "droite"), ("SCL", "SCL", "droite"), ("SDA", "SDA", "droite"),
                   ("VCC", "+3V3", "droite"), article="TCA9535", puce=True, note="adresse I2C 0x20")


def _contact(j: int, r: int, c: int, signal: str, nom: str, role: str) -> tuple[Composant, ...]:
    """Une entrée de contact, fermée vers la masse : 3 mA dans le contact, puis
    un filtre de 1 ms qui protège aussi la broche."""
    fil = f"{signal}_FIL"
    return (
        _module(f"J{j}", nom, role, CONTACTS, ("1", fil, "droite"), ("2", "GND", "droite"), article="Bornier 2"),
        _r(f"R{r}", "1k", f"{role} : courant du contact", CONTACTS, "+3V3", fil),
        _r(f"R{r + 1}", "10k", f"{role} : filtre et protection", CONTACTS, fil, signal),
        _c(f"C{c}", "100n", f"{role} : filtre", CONTACTS, signal),
    )


def _prise_i2c(reference: str, role: str) -> Composant:
    """L’ordre des contacts est celui de Qwiic et Stemma QT."""
    return _module(reference, "Prise I2C Qwiic", role, NIVEAUX, ("0 V", "GND", "droite"), ("3,3 V", "+3V3", "droite"),
                   ("SDA", "SDA", "droite"), ("SCL", "SCL", "droite"), article="Prise Qwiic")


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
    _ao4882("Q2", "Les deux interrupteurs du chargeur", CHARGE,
            s1="GND", g1="CHG_BAS", d1="CHG_PH", s2="CHG_PH", g2="CHG_HAUT", d2="V_CHARGEUR"),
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
            ("PGND", "GND"), ("VIN", "V_MOTEURS"), ("EN", "V_MOTEURS"), ("PG", None),
            ("FB", "6V_FB", "droite"), ("VCC", "6V_VCC", "droite"), ("BOOT", "6V_BOOT", "droite"),
            ("SW", "6V_SW", "droite"), ("EP", "GND", "droite"), article="LMR33630", puce=True),
    _c("C18", "10µ 50V", "6 V : entrée", RAIL_6V, "V_MOTEURS"),
    _c("C19", "220n", "6 V : entrée, au plus près", RAIL_6V, "V_MOTEURS"),
    _c("C20", "1µ", "6 V : alimentation interne", RAIL_6V, "6V_VCC"),
    _c("C21", "100n", "6 V : amorçage", RAIL_6V, "6V_BOOT", "6V_SW"),
    _dipole("L2", "10µH 7 A", "6 V : bobine", "L", RAIL_6V, "6V_SW", "+6V"),
    *(_c(f"C{n}", "22µ 25V", "6 V : sortie", RAIL_6V, "+6V") for n in range(22, 26)),
    _r("R29", "100k", "Réglage du 6 V, haut", RAIL_6V, "+6V", "6V_FB"),
    _r("R30", "20k", "Réglage du 6 V, bas", RAIL_6V, "6V_FB", "GND"),

    # --- 5 V et 3,3 V ---
    _tps62933("U5", "Fait le 5 V : ESP32-S3 et capteurs", RAILS_BAS, "5V", "V_MODULE",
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

    _barrette("P1", "J1"),
    _barrette("P2", "J3"),

    # --- Coupure des moteurs ---
    _module("J4", "Bornier du contact", "Contact « doseur en place », fermé quand le doseur est là", COUPURE,
            ("1", "CONTACT_ALIM", "droite"), ("2", "DOSEUR_EN_PLACE", "droite"), article="Bornier 2"),
    _module("JP2", "Cavalier du contact", "Remplace le contact au banc d’essai", COUPURE,
            ("1", "CONTACT_ALIM", "droite"), ("2", "DOSEUR_EN_PLACE", "droite"), article="Cavalier"),
    _r("R33", "510", "Contact : borne le courant si un fil touche la masse", COUPURE, "+5V", "CONTACT_ALIM"),
    _r("R34", "2k2", "Contact ouvert : coupe", COUPURE, "DOSEUR_EN_PLACE", "GND"),
    _c("C34", "100n", "Contact : ignore les rebonds", COUPURE, "DOSEUR_EN_PLACE"),
    _r("R35", "100k", "Lecture du contact : empêche l’extenseur de le fausser", COUPURE, "DOSEUR_EN_PLACE",
       "LECTURE_CONTACT"),
    _nmos("Q7", "Commande Q8", COUPURE, "DOSEUR_EN_PLACE", "MOTEURS_TIRAGE"),
    _r("R36", "100k", "Q8 reste ouvert sans contact", COUPURE, "V_MODULE", "MOTEURS_GRILLE"),
    _r("R37", "39k", "Grille de Q8", COUPURE, "MOTEURS_GRILLE", "MOTEURS_TIRAGE"),
    _pmos("Q8", "Seul passage vers tous les moteurs", COUPURE, "V_MODULE", "MOTEURS_GRILLE", "V_MOTEURS"),
    _c("C35", "33n", "Remet les moteurs en tension en douceur", COUPURE, "MOTEURS_GRILLE", "V_MOTEURS"),
    _c("C36", "100µ 35V", "Réserve des moteurs", COUPURE, "V_MOTEURS"),
    _diode("D7", "SMBJ20A", "Écrête ce que renvoie un moteur freiné", COUPURE, "GND", "V_MOTEURS"),
    _r("R38", "10k", "Vide la réserve des moteurs une fois coupés", COUPURE, "V_MOTEURS", "GND"),

    # --- Moteurs à courant continu ---
    *_sortie_moteur("DOSEUR", MOTEUR_DOSEUR, u=7, q=9, r=40, c=40, j=5),
    *_sortie_moteur("RESERVE", MOTEUR_RESERVE, u=10, q=11, r=60, c=60, j=6),

    # --- Servomoteurs ---
    _module("J7", "Servomoteur du bec", "Bec pivotant", SERVOMOTEURS, ("0 V", "GND", "droite"),
            ("6 V", "+6V", "droite"), ("SIGNAL", "BEC_SORTIE", "droite"), ("RETOUR", "RETOUR_BEC_BRUT", "droite"),
            article="Broches 4"),
    _module("J8", "Servomoteur de la pesée", "Basculement de la pesée", SERVOMOTEURS, ("0 V", "GND", "droite"),
            ("6 V", "+6V", "droite"), ("SIGNAL", "BASCULE_SORTIE", "droite"),
            ("RETOUR", "RETOUR_BASCULE_BRUT", "droite"), article="Broches 4"),
    _module("J9", "Servomoteur de réserve", "Un servomoteur de plus au banc d’essai", SERVOMOTEURS,
            ("0 V", "GND", "droite"), ("6 V", "+6V", "droite"), ("SIGNAL", "SERVO_RESERVE_SORTIE", "droite"),
            article="Broches 3"),
    *(c for i, (signal, role) in enumerate((("BEC", "Bec"), ("BASCULE", "Pesée"), ("SERVO_RESERVE", "Réserve")))
      for c in (_r(f"R{80 + 2 * i}", "510", f"{role} : protège la broche", SERVOMOTEURS, signal, f"{signal}_SORTIE"),
                _r(f"R{81 + 2 * i}", "10k", f"{role} : immobile sans programme", SERVOMOTEURS, signal, "GND"))),
    *(c for i, (retour, role) in enumerate((("RETOUR_BEC", "Bec"), ("RETOUR_BASCULE", "Pesée")))
      for c in (_r(f"R{86 + 2 * i}", "100k", f"{role}, position : diviseur, haut", SERVOMOTEURS, f"{retour}_BRUT",
                   retour),
                _r(f"R{87 + 2 * i}", "523k", f"{role}, position : diviseur, bas", SERVOMOTEURS, retour, "GND"),
                _c(f"C{80 + i}", "100n", f"{role}, position : filtre", SERVOMOTEURS, retour))),
    _c("C82", "100µ 35V", "Réserve des servomoteurs", SERVOMOTEURS, "+6V"),

    # --- Moteur pas à pas ---
    _module("J10", "Support du pilote, commande", "Support vide : rangée de EN à DIR", PAS_A_PAS,
            ("EN", "PAS_ARRET", "droite"), ("MS1", "+3V3", "droite"), ("MS2", "+3V3", "droite"),
            ("MS3", "+3V3", "droite"), ("RESET", "PAS_REVEIL", "droite"), ("SLEEP", "PAS_REVEIL", "droite"),
            ("STEP", "BEC", "droite"), ("DIR", "PAS_SENS", "droite"), article="Support 8"),
    _module("J11", "Support du pilote, puissance", "Support vide : rangée de VMOT à GND", PAS_A_PAS,
            ("VMOT", "V_MOTEURS", "droite"), ("GND", "GND", "droite"), ("2B", "PAS_2B", "droite"),
            ("2A", "PAS_2A", "droite"), ("1A", "PAS_1A", "droite"), ("1B", "PAS_1B", "droite"),
            ("VDD", "+3V3", "droite"), ("GND bis", "GND", "droite"), article="Support 8",
            note="pour un pilote A4988 ou DRV8825, qui se règle à 0,9 A par phase avant d’y brancher le moteur"),
    _module("J12", "Bornier du pas à pas", "Les quatre fils du moteur pas à pas", PAS_A_PAS,
            ("A+", "PAS_1A", "droite"), ("A−", "PAS_1B", "droite"), ("B+", "PAS_2A", "droite"),
            ("B−", "PAS_2B", "droite"), article="Bornier 4"),
    _r("R90", "10k", "Sans programme : pilote arrêté", PAS_A_PAS, "+3V3", "PAS_ARRET"),
    _r("R91", "10k", "Pilote réveillé", PAS_A_PAS, "+3V3", "PAS_REVEIL"),
    _r("R92", "10k", "Sens défini sans programme", PAS_A_PAS, "PAS_SENS", "GND"),
    _c("C83", "100µ 35V", "Réserve du pilote, au plus près", PAS_A_PAS, "V_MOTEURS"),
    _module("J13", "Capteur à effet Hall", "Repère le départ du bec", PAS_A_PAS, ("SIGNAL", "EFFET_HALL", "droite"),
            ("5 V", "+5V", "droite"), ("0 V", "GND", "droite"), article="Broches 3"),
    _r("R93", "10k", "Capteur à effet Hall : rappel", PAS_A_PAS, "+5V", "EFFET_HALL"),

    # --- 12 V de réserve ---
    _tps62933("U14", "Fait le 12 V de la sortie de réserve", RESERVE_12V, "12V", "V_MOTEURS",
              "MARCHE_12V"),
    _r("R94", "10k", "Sans programme : sortie éteinte", RESERVE_12V, "MARCHE_12V", "GND"),
    _c("C84", "10µ 50V", "12 V : entrée", RESERVE_12V, "V_MOTEURS"),
    _c("C85", "100n", "12 V : entrée, au plus près", RESERVE_12V, "V_MOTEURS"),
    _c("C86", "100n", "12 V : amorçage", RESERVE_12V, "12V_BST", "12V_SW"),
    _c("C87", "33n", "12 V : démarrage progressif", RESERVE_12V, "12V_SS"),
    _dipole("L4", "10µH 7 A", "12 V : bobine", "L", RESERVE_12V, "12V_SW", "+12V_RESERVE"),
    *(_c(f"C{n}", "22µ 25V", "12 V : sortie", RESERVE_12V, "+12V_RESERVE") for n in range(88, 91)),
    _r("R95", "100k", "Réglage du 12 V, haut", RESERVE_12V, "+12V_RESERVE", "12V_FB_HAUT"),
    _r("R96", "39k", "Réglage du 12 V, haut, appoint", RESERVE_12V, "12V_FB_HAUT", "12V_FB"),
    _r("R97", "10k", "Réglage du 12 V, bas", RESERVE_12V, "12V_FB", "GND"),
    _diode("D8", "SK56B", "Protège la sortie d’une charge bobinée", RESERVE_12V, "GND", "+12V_RESERVE"),
    _module("J14", "Bornier 12 V de réserve", "Une charge de plus au banc d’essai", RESERVE_12V,
            ("12 V", "+12V_RESERVE", "droite"), ("0 V", "GND", "droite"), article="Bornier 2"),

    # --- Extenseur ---
    _extenseur(),
    _c("C91", "100n", "Extenseur : alimentation", EXTENSEUR, "+3V3"),
    _r("R98", "4k7", "I2C : rappel", EXTENSEUR, "+3V3", "SDA"),
    _r("R99", "4k7", "I2C : rappel", EXTENSEUR, "+3V3", "SCL"),

    # --- Capteur de poids ---
    _module("J15", "Bornier du capteur de poids", "Les quatre fils nus du capteur de poids", POIDS,
            ("E+", "POIDS_ALIM", "droite"), ("E−", "GND", "droite"), ("A+", "POIDS_PLUS", "droite"),
            ("A−", "POIDS_MOINS", "droite"), article="Bornier 4"),
    _module("U15", "HX711", "Lit le capteur de poids", POIDS,
            ("VSUP", "+3V3"), ("BASE", None), ("AVDD", "POIDS_ALIM"), ("VFB", "GND"), ("AGND", "GND"),
            ("VBG", "POIDS_VBG"), ("INA−", "POIDS_MOINS_LU"), ("INA+", "POIDS_PLUS_LU"),
            ("INB−", "GND", "droite"), ("INB+", "GND", "droite"), ("PD_SCK", "POIDS_SCK", "droite"),
            ("DOUT", "POIDS_DT", "droite"), ("XO", None, "droite"), ("XI", "GND", "droite"),
            ("RATE", "GND", "droite"), ("DVDD", "+3V3", "droite"), article="HX711", puce=True,
            note="régulateur interne inutilisé, 10 mesures par seconde"),
    _r("R100", "10", "Capteur de poids : filtre d’alimentation", POIDS, "+3V3", "POIDS_ALIM"),
    _c("C100", "10µ 25V", "Capteur de poids : filtre d’alimentation", POIDS, "POIDS_ALIM"),
    _c("C101", "100n", "Capteur de poids : alimentation, au plus près", POIDS, "POIDS_ALIM"),
    _c("C102", "100n", "HX711 : alimentation, au plus près", POIDS, "+3V3"),
    _c("C103", "100n", "HX711 : référence", POIDS, "POIDS_VBG"),
    _r("R101", "510", "Signal du poids : filtre", POIDS, "POIDS_PLUS", "POIDS_PLUS_LU"),
    _r("R102", "510", "Signal du poids : filtre", POIDS, "POIDS_MOINS", "POIDS_MOINS_LU"),
    _c("C104", "100n", "Signal du poids : filtre", POIDS, "POIDS_PLUS_LU", "POIDS_MOINS_LU"),
    _r("R103", "10k", "Sans programme : convertisseurs en marche", POIDS, "POIDS_SCK", "GND"),
    _module("J16", "Convertisseur externe", "Repli de la puce HX711", POIDS, ("0 V", "GND", "droite"),
            ("3,3 V", "+3V3", "droite"), ("DT", "POIDS_EXTERNE_BRUT", "droite"),
            ("SCK", "POIDS_SCK_EXTERNE", "droite"), article="Broches 4"),
    _r("R104", "510", "Convertisseur externe : protège l’horloge", POIDS, "POIDS_SCK", "POIDS_SCK_EXTERNE"),
    _r("R105", "510", "Convertisseur externe : protège la broche", POIDS, "POIDS_EXTERNE_BRUT", "POIDS_EXTERNE"),
    _r("R106", "10k", "Convertisseur externe absent : pas de mesure", POIDS, "+3V3", "POIDS_EXTERNE"),

    # --- Niveaux ---
    _prise_i2c("J18", "Niveau du réservoir"),
    _prise_i2c("J25", "Réserve"),
    _c("C105", "10µ 25V", "Prises I2C : réserve", NIVEAUX, "+3V3"),
    _module("J19", "Niveau d’eau, 5 V", "Capteur d’eau SEN0204", NIVEAUX, ("SIGNAL", "NIVEAU_EAU_BRUT", "droite"),
            ("5 V", "+5V", "droite"), ("0 V", "GND", "droite"), article="Broches 3"),
    _module("J20", "Niveau d’eau, 3,3 V", "Capteur d’eau SEN0715, en repli", NIVEAUX,
            ("SIGNAL", "NIVEAU_EAU_BRUT", "droite"), ("3,3 V", "+3V3", "droite"), ("0 V", "GND", "droite"),
            article="Broches 3"),
    _r("R107", "10k", "Niveau d’eau : protège l’extenseur", NIVEAUX, "NIVEAU_EAU_BRUT", "NIVEAU_EAU"),
    _r("R108", "100k", "Capteur d’eau débranché : bidon vide", NIVEAUX, "NIVEAU_EAU", "GND"),
    _c("C106", "100n", "Niveau d’eau : filtre", NIVEAUX, "NIVEAU_EAU"),

    # --- Contacts ---
    *_contact(17, 110, 110, "FIN_BASCULE", "Bornier de fin de bascule", "Pesée revenue en place"),
    *_contact(22, 112, 111, "BOUTON", "Bornier du bouton", "Bouton en façade"),
    *_contact(23, 114, 112, "CONTACT_RESERVE_1", "Bornier de réserve 1", "Contact de réserve 1"),
    *_contact(24, 116, 113, "CONTACT_RESERVE_2", "Bornier de réserve 2", "Contact de réserve 2"),

    # --- Horloge ---
    _module("U16", "DS3231SN", "Garde l’heure sans Wi-Fi ni courant", HORLOGE,
            ("32KHZ", None), ("VCC", "+3V3"), ("INT", None), ("RST", None),
            *((f"NC{i}", "GND") for i in range(5, 9)), *((f"NC{i}", "GND", "droite") for i in range(9, 13)),
            ("GND", "GND", "droite"), ("VBAT", "PILE", "droite"), ("SDA", "SDA", "droite"),
            ("SCL", "SCL", "droite"), article="DS3231SN", puce=True, note="adresse I2C 0x68, quartz intégré"),
    _module("BT2", "Support CR2032", "Pile de l’horloge, achetée à part", HORLOGE,
            ("+", "PILE", "droite"), ("−", "GND", "droite"), article="Support de pile"),
    _c("C130", "100n", "Horloge : alimentation", HORLOGE, "+3V3"),
    _c("C131", "100n", "Horloge : pile", HORLOGE, "PILE"),

    # --- Voyant ---
    _module("J21", "Bornier du voyant", "Voyant tricolore en façade, à anode commune", VOYANT,
            ("5 V", "+5V", "droite"), ("ROUGE", "VOYANT_ROUGE_FIL", "droite"), ("VERT", "VOYANT_VERT_FIL", "droite"),
            ("BLEU", "VOYANT_BLEU_FIL", "droite"), article="Bornier 4"),
    *(c for i, couleur in enumerate(("ROUGE", "VERT", "BLEU")) for c in (
        _nmos(f"Q{13 + i}", f"Voyant, {couleur.lower()}", VOYANT, f"VOYANT_{couleur}", f"VOYANT_{couleur}_TIRAGE"),
        _r(f"R{130 + 2 * i}", "510", f"Voyant, {couleur.lower()} : courant", VOYANT, f"VOYANT_{couleur}_FIL",
           f"VOYANT_{couleur}_TIRAGE"),
        _r(f"R{131 + 2 * i}", "10k", f"Voyant, {couleur.lower()} : éteint sans programme", VOYANT,
           f"VOYANT_{couleur}", "GND"))),
)

@dataclass(frozen=True)
class Connecteur:
    """Ce qui se branche sur la carte. Les tensions et les courants fournis sont
    dans ``moteurs.alimentation`` et ``capteurs.alimentation``."""
    reference: str
    branche: str
    sens: str
    pieces: tuple[str, ...] = ()  # références de composants/composants.json, replis compris
    moteur: bool = False          # coupé quand le doseur est retiré
    alimente_par: str = ""        # le connecteur qui porte l’énergie du moteur
    reserve: bool = False


_MOTEURS_CONTINUS = ("Pololu 4756", "37Y3530-131")
_SENS_MOTEUR = ("Pololu : rouge sur M1, puis noir, vert, bleu, jaune et blanc sur B. "
                "37Y3530-131 : ordre des fils non publié, à relever avant de brancher")
_SENS_SERVO = "Masse (noir ou marron) sur 0 V, rouge sur 6 V, commande sur SIGNAL"

CONNECTEURS: tuple[Connecteur, ...] = (
    Connecteur(reference="J1", branche="Bloc secteur", sens="Fiche de 5,5 × 2,1 mm, positif au centre"),
    Connecteur(reference="J2", branche="Batterie, par son fusible", sens="+ et − marqués sur la carte"),
    Connecteur(reference="J3", branche="Sonde de température de la batterie", sens="Les deux fils se valent"),
    Connecteur(reference="JP1", branche="Cavalier", sens="Seulement avec une batterie LiFePO4"),
    Connecteur(reference="J4", branche="Contact « doseur en place »", sens="Les deux fils se valent"),
    Connecteur(reference="JP2", branche="Cavalier, à la place du contact",
               sens="Au banc d’essai seulement : il supprime la sécurité"),
    Connecteur(reference="J5", branche="Moteur du doseur et son encodeur", pieces=_MOTEURS_CONTINUS,
               moteur=True, alimente_par="J5", sens=_SENS_MOTEUR),
    Connecteur(reference="J7", branche="Servomoteur du bec", pieces=("DSS-M15S-FB",),
               moteur=True, alimente_par="J7", sens=f"{_SENS_SERVO}, quatrième fil sur RETOUR"),
    Connecteur(reference="J8", branche="Servomoteur de la pesée", pieces=("DSS-M15S-FB", "SER0030"),
               moteur=True, alimente_par="J8",
               sens=f"{_SENS_SERVO}, quatrième fil sur RETOUR. Le SER0030 n’en a pas : RETOUR reste vide"),
    Connecteur(reference="J10", branche="Pilote A4988 ou DRV8825, seulement pour le moteur pas à pas",
               moteur=True, alimente_par="J11",
               sens="Sur J10 et J11 : EN du pilote sur EN, VMOT sur VMOT. À l’envers, il est détruit"),
    Connecteur(reference="J12", branche="Moteur pas à pas du bec", pieces=("17HM15-0904S",),
               moteur=True, alimente_par="J11",
               sens="Noir sur A+, vert sur A−, rouge sur B+, bleu sur B−. Jamais carte allumée"),
    Connecteur(reference="J13", branche="Capteur à effet Hall du bec", pieces=("KY003HMS (A3141)",),
               sens="Signal, alimentation et masse du capteur sur SIGNAL, 5 V et 0 V"),
    Connecteur(reference="J6", branche="Réserve : un moteur comme celui du doseur", pieces=_MOTEURS_CONTINUS,
               moteur=True, alimente_par="J6", reserve=True, sens="Comme J5"),
    Connecteur(reference="J9", branche="Réserve : un servomoteur", pieces=("SER0030",),
               moteur=True, alimente_par="J9", reserve=True, sens=_SENS_SERVO),
    Connecteur(reference="J14", branche="Réserve : une charge en 12 V", moteur=True, alimente_par="J14",
               reserve=True, sens="+ sur 12 V, − sur 0 V"),
    Connecteur(reference="J15", branche="Capteur de poids", pieces=("SEN-HX711-01, 1 kg", "CZL635, 5 kg"),
               sens="Rouge sur E+, noir sur E−. Capteur de 1 kg : blanc sur A+, vert sur A−. CZL635 : vert sur A+, "
                    "blanc sur A−"),
    Connecteur(reference="J16", branche="Convertisseur de poids externe, seulement si la puce HX711 ne convient pas",
               pieces=("Grove HX711 (101020712)",),
               sens="GND sur 0 V, VCC sur 3,3 V, DOUT sur DT, PSCK sur SCK. Le capteur de poids se visse alors sur ce "
                    "convertisseur, pas sur J15"),
    Connecteur(reference="J17", branche="Contact de fin de bascule", pieces=("MS12R",),
               sens="Commun et contact ouvert au repos ; les deux fils se valent"),
    Connecteur(reference="J18", branche="Capteur du niveau du réservoir", pieces=("VL53L4CD (ADA5396)",),
               sens="Un seul sens possible"),
    Connecteur(reference="J19", branche="Capteur du niveau d’eau, en 5 V", pieces=("SEN0204",),
               sens="Sortie OUT, VCC et GND de sa platine sur SIGNAL, 5 V et 0 V"),
    Connecteur(reference="J20", branche="Capteur du niveau d’eau, en 3,3 V", pieces=("SEN0715",),
               sens="Noir sur SIGNAL, marron sur 3,3 V, bleu sur 0 V. Jamais avec J19"),
    Connecteur(reference="J21", branche="Voyant tricolore en façade",
               sens="Fil commun sur 5 V : il faut un voyant à anode commune (+ commun). Puis rouge, vert et bleu"),
    Connecteur(reference="J22", branche="Bouton en façade", sens="Les deux fils se valent"),
    Connecteur(reference="BT2", branche="Pile CR2032 de l’horloge", sens="Face marquée + vers le contact +"),
    Connecteur(reference="J23", branche="Réserve : un contact", reserve=True, sens="Les deux fils se valent"),
    Connecteur(reference="J24", branche="Réserve : un contact", reserve=True, sens="Les deux fils se valent"),
    Connecteur(reference="J25", branche="Réserve : un capteur I2C en 3,3 V", reserve=True,
               sens="Prise Qwiic ou Stemma QT, un seul sens possible"),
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
