"""Le circuit imprimé : l’empreinte et la place de chaque pièce, les vis, les textes.

Les composants et leurs réseaux viennent de ``carte.py`` ; ce fichier ne dit que
où ils sont. Repère : X vers la droite, Y vers le haut, en mm, depuis le coin bas
gauche, vu du côté des composants. Les pistes viennent de ``router.py``, lancé à
la main et enregistré dans ``eumaios.pistes.json`` ; KiCad remplit les plans de
masse. Après avoir bougé une pièce : router, générer, fabriquer (voir README).

Toutes les pièces sont du même côté. Les connecteurs bordent la carte, l’entrée
des fils vers l’extérieur. La DevKitC-1 s’enfiche dans ``P1`` et ``P2``, sa prise
USB au bord gauche ; des pièces basses sont dessous.

La carte n’a été ni commandée ni essayée.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache

import carte
from carte import Composant

LARGEUR, HAUTEUR = 120.0, 100.0
VIS = ((3.5, 3.5), (116.5, 3.5), (3.5, 96.5), (116.5, 96.5))


@dataclass(frozen=True)
class Boitier:
    empreinte: str
    hauteur: float             # mm au-dessus de la carte, fil ou prise enfichée non compris
    hauteur_estimee: bool = False  # cote absente des sources lues


# Par article du catalogue.
BOITIERS: dict[str, Boitier] = {
    **dict.fromkeys(("BQ24650",), Boitier("Texas_RVA_VQFN-16-1EP_3.5x3.5mm_P0.5mm_EP2.14x2.14mm_ThermalVias", 1.0)),
    "DRV8701P": Boitier("VQFN-24-1EP_4x4mm_P0.5mm_EP2.45x2.45mm_ThermalVias", 1.0),
    "TPS3700": Boitier("SOT-23-6", 1.45),
    "LMR33630": Boitier("Texas_HSOP-8-1EP_3.9x4.9mm_P1.27mm_ThermalVias", 1.7),
    "TPS62933": Boitier("SOT-583-8", 0.6),
    "AP2112K-3.3": Boitier("SOT-23-5", 1.45),
    **dict.fromkeys(("AO4407A", "AO4882"), Boitier("SOIC-8_3.9x4.9mm_P1.27mm", 1.75)),
    "SN74LVC00A": Boitier("SOIC-14_3.9x8.7mm_P1.27mm", 1.75),
    "74LVC2G17": Boitier("SOT-363_SC-70-6", 1.1),
    "TCA9535": Boitier("TSSOP-24_4.4x7.8mm_P0.65mm", 1.2),
    "HX711": Boitier("SOIC-16_3.9x9.9mm_P1.27mm", 1.75),
    "DS3231SN": Boitier("SOIC-16W_7.5x10.3mm_P1.27mm", 2.65),
    "2N7002": Boitier("SOT-23", 1.1),
    **dict.fromkeys(("SK56B", "SMBJ20A"), Boitier("D_SMB", 2.5)),
    "B5819W": Boitier("D_SOD-123", 1.35),
    "LED verte": Boitier("LED_0603_1608Metric", 0.6),
    "15µ": Boitier("L_FXL0630", 3.0),
    "10µH 7 A": Boitier("L_PSPMAA1040H", 4.0),
    "6µ8": Boitier("L_Sunlord_SWPA6045S", 4.5),
    **dict.fromkeys(("0R04", "0R06"), Boitier("R_2512_6332Metric", 0.8)),
    "10µ 25V": Boitier("C_0805_2012Metric", 1.45),
    **dict.fromkeys(("10µ 50V", "22µ 25V"), Boitier("C_1206_3216Metric", 1.8)),
    "100µ 35V": Boitier("CP_Elec_6.3x7.7", 7.7),
    "Prise du bloc": Boitier("Prise_DC-005-5A-2.0", 11.0, True),
    "Bornier 2": Boitier("Bornier_DB128V-5.08-2P", 14.0),
    "Bornier 4": Boitier("Bornier_DB128V-5.08-4P", 14.0),
    "Broches 3": Boitier("PinHeader_1x03_P2.54mm_Vertical", 8.5, True),
    "Broches 4": Boitier("PinHeader_1x04_P2.54mm_Vertical", 8.5, True),
    "Broches 6": Boitier("PinHeader_1x06_P2.54mm_Vertical", 8.5, True),
    "Cavalier": Boitier("PinHeader_1x02_P2.54mm_Vertical", 8.5, True),
    "Prise Qwiic": Boitier("JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal", 2.9),
    "Support de pile": Boitier("Support_CR2032_XDCR-2032-603", 6.0, True),
    "Barrette 22": Boitier("Barrette_femelle_1x22_P2.54mm", 8.5),
    "Support 8": Boitier("PinSocket_1x08_P2.54mm_Vertical", 8.5),
}


def boitier(article: str) -> Boitier:
    """Les petites résistances et les petits condensateurs sont tous des 0603."""
    if article in BOITIERS:
        return BOITIERS[article]
    condensateur = article[-1] in "µnp"
    return Boitier("C_0603_1608Metric", 0.95) if condensateur else Boitier("R_0603_1608Metric", 0.55)


@dataclass(frozen=True)
class Piece:
    """Un composant posé sur le circuit imprimé."""
    composant: Composant
    boitier: Boitier
    x: float  # l’origine de l’empreinte
    y: float
    angle: int  # degrés, sens direct, vu du dessus

    @property
    def reference(self) -> str:
        return self.composant.reference

    @property
    def empreinte(self) -> str:
        return self.boitier.empreinte

    @property
    def article(self) -> str:
        return self.composant.article

    def reseau(self, pastille: str) -> str | None:
        return next((b.reseau for b in self.composant.broches if b.numero == pastille), None)


# La place de chaque pièce : (x, y, angle).
PLACES: dict[str, tuple[float, float, int]] = {
    # Bloc secteur
    "J1": (109.4, 88.5, 180), "Q1": (102.25, 82, 90), "R1": (103.5, 77.25, 0), "R2": (106.75, 79.5, 0),
    "D1": (97, 81.75, 90), "C1": (89.75, 79.5, 180), "D2": (81.75, 58.75, 90), "D3": (100.75, 60.25, 90),
    "R3": (80, 64.25, 180), "R4": (48.25, 66.25, 90), "C2": (46.25, 66.25, 90), "C3": (81.75, 34.5, 270),
    # Charge de la batterie
    "U2": (91, 60.75, 180), "Q2": (95.5, 53.75, 270), "R5": (97, 59.25, 90), "C4": (95.25, 59.25, 270),
    "C5": (99.75, 53.5, 90), "C6": (96, 48.5, 180), "R6": (96, 63.5, 180), "R7": (94.75, 66, 90),
    "C7": (86.75, 59.25, 90), "C8": (92, 65, 0), "D4": (86.75, 56.25, 180), "C9": (91, 56.5, 180),
    "L1": (88, 51.25, 180), "R8": (83.75, 66.5, 90), "C10": (86.75, 62.5, 90), "C11": (85, 60.25, 270),
    "C12": (83.75, 73, 90), "C13": (80.25, 68, 270), "R9": (94.75, 69.25, 90), "D5": (93, 69.25, 90),
    "R10": (91, 66.75, 180), "C14": (88.75, 65, 0), "R11": (87.75, 66.75, 180), "R12": (87, 69.25, 90),
    "JP1": (95.75, 73, 270), "R13": (91.25, 69.25, 90), "Q3": (89.5, 73, 270), "R14": (89.5, 69.25, 90),
    "J3": (114.5, 61.5, 90), "R15": (96.5, 61.75, 0), "R16": (104.75, 61, 90),
    # Batterie et coupure basse
    "J2": (114.5, 73, 90), "Q4": (102, 69.5, 0), "R17": (98.25, 65.75, 0), "R18": (101.5, 65.75, 0),
    "U3": (72, 67.5, 270), "R19": (69.5, 64.5, 0), "C15": (72.75, 64.5, 0), "R20": (70.25, 62.25, 180),
    "R21": (70, 60.25, 180), "R22": (71.5, 57.25, 90), "C16": (69, 67.75, 270), "R23": (72.25, 70.5, 0),
    "Q5": (76, 68, 0), "R24": (76, 63.5, 180), "R25": (76, 65.25, 0), "Q6": (75.25, 58.75, 270),
    "R26": (72.5, 53.75, 180), "D6": (79.25, 52.5, 180), "R27": (62, 62, 180), "R28": (51.75, 60.75, 180),
    "C17": (48.75, 60, 270),
    # 6 V des servomoteurs
    "U4": (58.25, 41.75, 0), "C18": (55.5, 47.25, 90), "C19": (53.25, 43, 90), "C20": (65, 42, 90),
    "C21": (63.25, 43, 90), "L2": (62.25, 51.75, 90), "C22": (59, 59.75, 180), "C23": (69, 55, 270),
    "C24": (64, 59.75, 0), "C25": (54.25, 56.5, 180), "R29": (61, 37, 90), "R30": (63.25, 39, 270),
    # 5 V et 3,3 V
    "U5": (98.25, 42.25, 270), "C26": (95.25, 44.5, 90), "C27": (98.25, 45, 180), "C28": (97.25, 39.5, 180),
    "C29": (94.75, 41.25, 180), "L3": (97.5, 35, 270), "C30": (91.75, 32.75, 180), "C31": (97.5, 29, 270),
    "R31": (100.5, 39.5, 180), "R32": (101.75, 41.5, 0), "U6": (25.75, 68.75, 90), "C32": (24, 65.75, 180),
    "C33": (24.75, 72.75, 90),
    # ESP32-S3
    "P1": (29.67, 86, 180), "P2": (29.67, 63.14, 180),
    # Coupure des moteurs
    "J4": (114.5, 50, 90), "JP2": (104, 47.5, 0), "R33": (100.5, 47.5, 0), "R34": (91.25, 44.75, 90),
    "C34": (71.75, 47.5, 180), "R35": (62.75, 34, 180), "Q7": (88.75, 41.25, 180), "R36": (84, 41.75, 90),
    "R37": (85.75, 42, 270), "Q8": (79.25, 42.25, 180), "C35": (84, 45, 90), "C36": (71.75, 41.5, 270),
    "D7": (79.25, 47.5, 0), "R38": (47, 22.25, 180),
    # Moteur du doseur
    "J5": (95, 4.6, 90), "U7": (86.25, 23.5, 180), "U8": (47.5, 27.5, 90), "U9": (38.75, 74.75, 90),
    "Q9": (79, 18.25, 180), "Q10": (90, 16.25, 270), "R40": (85, 16, 270), "R41": (75.25, 29.5, 0),
    "R42": (78.75, 27.75, 0), "R43": (84.25, 28, 180), "R44": (50.5, 43.5, 90), "R45": (78.75, 24.75, 90),
    "R46": (94.75, 25, 90), "R47": (45.5, 72.75, 90), "R48": (54.25, 67.5, 180), "R49": (42, 79, 180),
    "R50": (37, 65.75, 0), "R51": (41.75, 24.5, 270), "R52": (39.25, 25, 180), "C40": (91.5, 26.25, 0),
    "C41": (49.5, 83.5, 0), "C42": (90.75, 21.75, 270), "C43": (91.5, 24.25, 180), "C44": (88.5, 28.75, 90),
    "C45": (86.75, 28.75, 90), "C46": (92.5, 21.75, 270), "C47": (78.5, 13.75, 0), "C48": (44.5, 32.5, 0),
    "C49": (38.75, 78.25, 90),
    # Moteur de réserve
    "J6": (76.5, 4.6, 90), "U10": (69, 25.75, 180), "U11": (56.5, 29.75, 0), "U12": (15, 83, 180),
    "Q11": (65.5, 15.25, 180), "Q12": (72.25, 17.75, 270), "R60": (65.5, 20.25, 180), "R61": (63, 29.75, 0),
    "R62": (63, 27.5, 180), "R63": (67.75, 31, 90), "R64": (55, 52.5, 90), "R65": (49, 79.25, 90),
    "R66": (37.5, 71.75, 0), "R67": (22.75, 81.75, 180), "R68": (33, 72.5, 180), "R69": (27.25, 79, 90),
    "R70": (51.75, 40.25, 0), "R71": (48, 33.25, 90), "R72": (51, 33.25, 90), "C60": (71.75, 31, 90),
    "C61": (46.25, 82.75, 270), "C62": (73.5, 23.5, 270), "C63": (74.25, 26, 180), "C64": (74.25, 27.75, 0),
    "C65": (69.75, 31, 90), "C66": (75.25, 23.5, 270), "C67": (60.25, 16.75, 90), "C68": (59, 36.25, 90),
    "C69": (11.5, 83, 180),
    # Servomoteurs
    "J7": (41.5, 4.6, 90), "J8": (54, 4.6, 90), "J9": (66.5, 4.6, 90), "R80": (44.25, 15.25, 0),
    "R81": (15.75, 18.25, 270), "R82": (42, 22, 0), "R83": (26, 29.25, 0), "R84": (48.5, 17, 270),
    "R85": (22.75, 26, 0), "R86": (46.25, 17.75, 90), "R87": (45.5, 37.5, 90), "C80": (44.5, 88.5, 0),
    "R88": (43.25, 37.75, 90), "R89": (40.5, 68.25, 180), "C81": (40.25, 83.5, 180), "C82": (55.25, 17, 90),
    # Moteur pas à pas, en repli
    "J10": (19, 34, 0), "J11": (31.7, 34, 0), "J12": (27, 5.5, 0), "R90": (23, 33, 0), "R91": (21.75, 23.25, 270),
    "R92": (38.5, 21.25, 270), "C83": (34.5, 39.5, 0), "J13": (9.5, 4.6, 90), "R93": (27, 23.75, 0),
    # Sortie 12 V de réserve
    "U14": (97.5, 21, 0), "R94": (80.75, 24, 90), "C84": (95.25, 18, 180), "C85": (94.75, 21, 270),
    "C86": (100.25, 20, 270), "C87": (98.5, 17.5, 270), "L4": (108, 20.25, 0), "C88": (117.25, 17.75, 0),
    "C89": (117.25, 20.25, 0), "C90": (117.25, 22.75, 0), "R95": (111, 26.75, 180), "R96": (100.25, 23.25, 270),
    "R97": (98.25, 24.5, 90), "D8": (116.25, 30.75, 0), "J14": (114.5, 38.5, 90),
    # Extenseur de broches
    "U13": (38, 31, 180), "C91": (35.25, 24.5, 270), "R98": (24, 76.75, 270), "R99": (32.5, 76.75, 90),
    # Capteur de poids
    "J15": (91, 94.5, 180), "U15": (72.25, 81.5, 180), "R100": (74.75, 88, 0), "C100": (80, 79.5, 0),
    "C101": (77.25, 78.75, 270), "C102": (69, 75, 180), "C103": (78, 83, 0), "R101": (78, 88, 180),
    "R102": (79.75, 84.75, 180), "C104": (77.25, 85.5, 270), "R103": (51, 66.25, 90), "J16": (70.5, 95.4, 90),
    "R104": (71, 88, 0), "R105": (51.75, 78, 270), "R106": (47.5, 76.75, 180),
    # Niveaux et prise I2C
    "J18": (45, 96.7, 180), "J25": (35, 96.7, 180), "C105": (45.5, 91.5, 270), "J19": (52.5, 95.4, 90),
    "J20": (61.5, 95.4, 90), "R107": (50, 56, 270), "R108": (46, 42.5, 90), "C106": (40.75, 37.75, 90),
    # Contacts et bouton
    "J17": (5.5, 18.5, 270), "R110": (16, 25.75, 90), "R111": (26.75, 27.5, 0), "C110": (29, 31.5, 90),
    "J22": (5.5, 30.5, 270), "R112": (15.75, 34.5, 90), "R113": (20.75, 41.25, 0), "C111": (40.75, 41, 270),
    "J23": (13.5, 94.5, 180), "R114": (18.75, 81.75, 0), "R115": (21.5, 74.5, 0), "C112": (29.75, 74.25, 0),
    "J24": (24.5, 94.5, 180), "R116": (27.25, 82.75, 270), "R117": (29.75, 78.25, 270), "C113": (32.75, 68, 180),
    # Horloge
    "U16": (13.75, 70.5, 0), "BT2": (31.5, 52.75, 0), "C130": (6, 73.75, 180), "C131": (21.5, 72.5, 0),
    # Voyant tricolore
    "J21": (5.5, 47, 270), "Q13": (27.25, 41.5, 180), "R130": (20.25, 43.5, 0), "R131": (28, 37.5, 180),
    "Q14": (18.75, 38.25, 180), "R132": (16.75, 41, 0), "R133": (28.5, 34.75, 90), "Q15": (23.25, 36, 180),
    "R134": (15, 37.75, 270), "R135": (26.25, 32.5, 90),
}

PIECES: tuple[Piece, ...] = tuple(Piece(c, boitier(c.article), *PLACES[c.reference])
                                  for c in carte.COMPOSANTS if c.article)


def piece(reference: str) -> Piece:
    return next(p for p in PIECES if p.reference == reference)


# Les connecteurs posés au ras d’un bord. Les autres (cavaliers, support de pile,
# support du pilote pas à pas) sont à l’intérieur.
SUR_UN_BORD = ("J1", "J2", "J3", "J4", "J5", "J6", "J7", "J8", "J9", "J12", "J13", "J14", "J15", "J16", "J17", "J18",
               "J19", "J20", "J21", "J22", "J23", "J24", "J25")

# La DevKitC-1 une fois enfichée. Cotes de son circuit : documentation Espressif ;
# hauteur : barrette de 8,5 mm, broches, circuit et prise USB, additionnés.
DEVKITC_1 = {
    "reference": "U1", "barrettes": ["P1", "P2"],
    "emprise_mm": [1.5, 64.3, 60.5, 88.6],
    "hauteur_mm": 17.0, "hauteur_estimee": True,
    "usb": {"bord": "gauche", "y_mm": [63.1, 86.0], "z_mm": [11.0, 17.0],
            "note": "deux prises USB, qui s’ouvrent vers la gauche : y laisser un passage pour la fiche"},
    "antenne": {"emprise_mm": [57.75, 66.5, 64.75, 84.5], "note": "ni métal ni cuivre autour"},
}

# Les pattes des pièces traversantes dépassent sous la carte.
DEGAGEMENT_DESSOUS_MM = 4.0

# Sous l’antenne de l’ESP32-S3, ni cuivre ni pièce : x0, y0, x1, y1.
SANS_CUIVRE = ((57.75, 64.75, 66.5, 84.5),)


@dataclass(frozen=True)
class Plan:
    """Un plan de cuivre, que KiCad remplit autour des pistes."""
    reseau: str
    couche: str
    contour: tuple[tuple[float, float], ...]
    priorite: int = 0


def _rectangle(x0: float, y0: float, x1: float, y1: float) -> tuple[tuple[float, float], ...]:
    return (x0, y0), (x1, y0), (x1, y1), (x0, y1)


PLANS: tuple[Plan, ...] = (
    *(Plan("GND", couche, _rectangle(0.3, 0.3, LARGEUR - 0.3, HAUTEUR - 0.3)) for couche in ("F.Cu", "B.Cu")),
    # Du cuivre en plus autour des pièces qui chauffent : diodes d’entrée et interrupteurs.
    Plan("V_MODULE", "F.Cu", _rectangle(79.2, 33.5, 84.8, 59.5), 1),
    Plan("V_MOTEURS", "F.Cu", _rectangle(67.5, 37.0, 78.5, 49.4), 1),
    Plan("V_SECOURS", "F.Cu", _rectangle(72.8, 50.0, 78.4, 57.5), 1),
    Plan("V_CHARGEUR", "F.Cu", _rectangle(98.0, 49.5, 103.5, 60.0), 1),
)


@dataclass(frozen=True)
class Texte:
    texte: str
    x: float  # le milieu
    y: float
    taille: float = 1.0
    angle: int = 0
    couche: str = "F.SilkS"


# Ce qui est imprimé à côté de chaque connecteur : son nom, où (milieu) et l’angle.
NOMS_IMPRIMES: dict[str, tuple[str, float, float, int]] = {
    "J1": ("J1 SECTEUR", 104.2, 93.4, 90),
    "J2": ("J2 BATTERIE", 106.9, 73, 90), "J3": ("J3 SONDE BAT.", 107.8, 61.5, 90),
    "J4": ("J4 DOSEUR", 107.8, 50, 90), "J14": ("J14 RÉSERVE", 106.9, 38.2, 90),
    "J5": ("J5 MOTEUR DOSEUR", 101.35, 1.6, 0), "J6": ("J6 MOTEUR RÉSERVE", 82.85, 1.6, 0),
    "J7": ("J7 BEC", 45.3, 1.6, 0), "J8": ("J8 PESÉE", 57.8, 1.6, 0), "J9": ("J9 RÉSERVE", 69.0, 1.6, 0),
    "J12": ("J12 PAS À PAS", 27, 13.4, 0), "J13": ("J13 HALL", 12.0, 1.6, 0),
    "J15": ("J15 POIDS", 91, 86.7, 0), "J16": ("J16 HX711", 74.3, 98.4, 0),
    "J17": ("J17 BASCULE", 12.2, 18.5, 90), "J22": ("J22 BOUTON", 12.2, 30.5, 90),
    "J21": ("J21 VOYANT", 13.4, 47, 90),
    "J18": ("J18 NIVEAU", 40.4, 91.9, 0), "J25": ("J25 I2C", 32.8, 91.9, 0),
    "J19": ("J19 EAU 5V", 55.05, 98.4, 0), "J20": ("J20 EAU 3V3", 64.1, 98.4, 0),
    "J23": ("J23 RÉSERVE", 13.5, 88.4, 0), "J24": ("J24 RÉSERVE", 24.5, 88.4, 0),
}
TAILLES = {"J4": 0.8, "J3": 0.8, "J18": 0.8, "J25": 0.8, "J19": 0.8, "J20": 0.8, "J9": 0.8, "J23": 0.8, "J24": 0.8,
           "J6": 0.9, "J5": 0.9, "J17": 0.9}

# Les bornes dont le sens compte : le nom de chacune, à cette ordonnée (bords du
# haut et du bas) ou à cette abscisse (bords de gauche et de droite).
BORNES_IMPRIMEES: dict[str, tuple[str, float, int]] = {
    "J2": ("x", 108.5, 0), "J14": ("x", 108.5, 90), "J21": ("x", 11.7, 90),
    "J12": ("y", 11.7, 0), "J15": ("y", 88.4, 0),
    **{j: ("y", 9.4, 90) for j in ("J5", "J6", "J7", "J8", "J9", "J13")},
    **{j: ("y", 90.6, 90) for j in ("J16", "J19", "J20")},
}


def _textes_des_connecteurs() -> tuple[Texte, ...]:
    sortie = [Texte(nom, x, y, TAILLES.get(ref, 1.0), angle) for ref, (nom, x, y, angle) in NOMS_IMPRIMES.items()]
    for ref, (axe, ligne, angle) in BORNES_IMPRIMEES.items():
        for b in piece(ref).composant.broches:
            x, y = _borne(ref, b.numero)
            x, y = (ligne, y) if axe == "x" else (x, ligne)
            sortie.append(Texte(b.nom.replace("−", "-").replace(" V", "V").replace(",", "."), round(x, 3), round(y, 3),
                                0.9, angle))
    return tuple(sortie)


def _borne(reference: str, numero: str) -> tuple[float, float]:
    from pcb import broche_en  # pcb importe ce module
    return broche_en(reference, numero)


AVERTISSEMENT_IMPRIME = "JAMAIS ESSAYÉE"


@cache
def textes() -> tuple[Texte, ...]:
    """Tout ce qui est imprimé sur la carte."""
    return (
        *_textes_des_connecteurs(),
        Texte("+ AU CENTRE", 102.6, 93.4, 0.8, 90),
        Texte("EN", 21.4, 34.0, 0.8), Texte("VMOT", 33.7, 34.3, 0.8, 90), Texte("J10", 16.5, 22.75, 0.9, 90),
        Texte("J11", 29.2, 24.0, 0.9, 90),
        Texte("JP1 LiFePO4", 98.5, 75.5, 0.8), Texte("JP2 ESSAI", 106.4, 48.2, 0.8, 90),
        Texte("BT2 CR2032", 31.0, 43.75, 1.0), Texte("+", 14.3, 52.75, 1.2),
        Texte("ESP32, USB à gauche", 50.0, 70.0, 0.8),
        Texte("Eumaios, carte électronique", 75.0, 24.0, 2.0, 0, "B.SilkS"),
        Texte("version banc-essai : " + AVERTISSEMENT_IMPRIME, 75.0, 20.0, 1.5, 0, "B.SilkS"),
    )
