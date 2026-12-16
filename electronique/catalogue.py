"""Les articles du catalogue de JLCPCB que le fabricant posera, et leur précision.

Stock lu sur le catalogue du fabricant à ``DATE_RELEVE`` ; la page de chaque
article est ``Article.page``. Rien n’a été commandé. ``stock_a_confirmer`` : le
nombre vient d’ailleurs que du catalogue ; à relire avant de commander (aucun
article aujourd’hui).
"""

from __future__ import annotations

from dataclasses import dataclass

DATE_RELEVE = "2026-12-15"
CATALOGUE = "https://jlcpcb.com/partdetail/"
ECART_TEMPERATURE = 40  # °C d’écart avec les 25 °C des fiches, dans un boîtier en intérieur


@dataclass(frozen=True)
class Article:
    code: str
    modele: str
    boitier: str
    stock: int
    base: bool = False      # « basic » : déjà sur ses machines, sans supplément
    tolerance: float = 0.0  # résistances : écart à 25 °C
    derive_ppm: float = 0.0  # résistances : dérive par °C
    fiche: str = ""
    stock_a_confirmer: bool = False
    remplacant: str = ""    # même forme, mêmes broches ; ou la mention qu’il n’y en a pas

    @property
    def page(self) -> str:
        return CATALOGUE + self.code

    @property
    def ecart(self) -> float:
        """L’écart relatif au pire cas, température comprise."""
        return self.tolerance + self.derive_ppm * 1e-6 * ECART_TEMPERATURE


def _r1(code: str, modele: str, stock: int, base: bool = False) -> Article:
    return Article(code, modele, "0603", stock, base, 0.01, 100)


def _r01(code: str, modele: str, stock: int) -> Article:
    return Article(code, modele, "0603", stock, False, 0.001, 25)


_TI = "https://www.ti.com/lit/ds/symlink/"
_AOS = "https://www.aosmd.com/pdfs/datasheet/"

ARTICLES: dict[str, Article] = {
    # Puces
    "BQ24650": Article("C53712", "BQ24650RVAR", "VQFN-16 3,5×3,5", 5700, fiche=_TI + "bq24650.pdf",
                       remplacant="aucun de même forme chez un autre fabricant ; même puce en petite bobine : "
                                  "BQ24650RVAT (C2876745)"),
    "TPS3700": Article("C33002", "TPS3700DDCR", "SOT-23-6", 10396, fiche=_TI + "tps3700.pdf",
                       remplacant="aucun de même forme ; même puce en petite bobine : TPS3700DDCT (C702147)"),
    "LMR33630": Article("C841384", "LMR33630ADDAR", "SO-8 à plot", 10181, fiche=_TI + "lmr33630.pdf",
                        remplacant="LMR33640DDDAR (C1852154), 4 A, mêmes broches"),
    "TPS62933": Article("C3200405", "TPS62933DRLR", "SOT-583", 13873, fiche=_TI + "tps62933.pdf",
                        remplacant="TPS62933FDRLR (C5219272), mêmes broches"),
    "AP2112K-3.3": Article("C23380830", "AP2112K-3.3TRG1", "SOT-23-5", 93463,
                           fiche="https://www.diodes.com/assets/Datasheets/AP2112.pdf",
                           remplacant="TPAP2112K-3.3TRG1 (C3021085), mêmes broches"),
    "AO4407A": Article("C16072", "AO4407A", "SO-8", 32591, fiche=_AOS + "AO4407A.pdf",
                       remplacant="AO4407C (C469397), mêmes broches"),
    "AO4882": Article("C477943", "AO4882", "SO-8", 4717, fiche=_AOS + "AO4882.pdf",
                      remplacant="AO4828 (C357835), mêmes broches"),
    "DRV8701P": Article("C114178", "DRV8701PRGER", "VQFN-24 4×4", 2539, fiche=_TI + "drv8701.pdf",
                        remplacant="aucun de même forme chez un autre fabricant ; le DRV8701E a les mêmes "
                                   "broches mais une autre commande"),
    "SN74LVC00A": Article("C485072", "SN74LVC00ADR", "SO-14", 5524, fiche=_TI + "sn74lvc00a.pdf",
                          remplacant="toute porte 74LVC00A en SO-14, mêmes broches ; aucune autre relevée en stock"),
    # Boîtier SOT-363, que le fabricant nomme TSSOP-6 : sous l’autre nom, il laisse la ligne décochée.
    # Stock relevé le 16 décembre 2026.
    "74LVC2G17": Article("C80500", "74LVC2G17GW,125", "TSSOP-6", 12802, fiche=_TI + "sn74lvc2g17.pdf",
                         remplacant="SN74LVC2G17DCKR (C50714), mêmes broches"),
    "TCA9535": Article("C130204", "TCA9535PWR", "TSSOP-24", 6092, fiche=_TI + "tca9535.pdf",
                       remplacant="TCA9555PWR (C465732), mêmes broches"),
    "HX711": Article("C6705483", "HX711", "SOP-16", 185710,
                     fiche="https://e2e.ti.com/cfs-file/__key/communityserver-discussions-components-files/73/HX711.pdf",
                     remplacant="aucun de même forme chez un autre fabricant ; même puce sous un autre article "
                                "(C43656), ou un convertisseur externe sur J16"),
    "DS3231SN": Article("C9866", "DS3231SN#T&R", "SOIC-16 large", 1072,
                        fiche="https://www.analog.com/media/en/technical-documentation/data-sheets/DS3231.pdf",
                        remplacant="DS3231S#T&R (C2651514), mêmes broches, stock non relevé"),
    "2N7002": Article("C8545", "2N7002", "SOT-23", 4838449, True),
    # Diodes
    "SK56B": Article("C135499", "SK56B-LTP", "SMB", 28337),
    "B5819W": Article("C8598", "B5819W SL", "SOD-123", 1643828, True),
    "SMBJ20A": Article("C151257", "SMBJ20A", "SMB", 7950),
    "LED verte": Article("C2986030", "19-217/G7C-AN1P2/6T", "0603", 1541004),
    # Bobines
    "15µ": Article("C177243", "FXL0630-150-M", "7×6,6", 112919),
    "10µH 7 A": Article("C705343", "PSPMAA1040H-100M-ANP", "11×10", 18866),
    "6µ8": Article("C57254", "SWPA6045S6R8MT", "6×6", 19110),
    # Résistances à 0,1 % : celles qui fixent une tension de batterie
    "200k 0,1%": _r01("C728585", "RT0603BRD07200KL", 216660),
    "36k 0,1%": _r01("C136964", "RT0603BRD0736KL", 25712),
    "499k 0,1%": _r01("C515607", "RT0603BRD07499KL", 83436),
    "16k 0,1%": _r01("C326732", "RT0603BRD0716KL", 14972),
    # Résistances à 1 %
    "0R04": Article("C5375473", "HoYLR2512-3W-40mR-1%", "2512", 37736, False, 0.01, 50),
    "0R06": Article("C2985727", "HoLLR2512-3W-60mR-1%", "2512", 3563, False, 0.01, 50),
    "10": Article("C22859", "0603WAF100JT5E", "0603", 4909033, True, 0.01, 400),
    "510": _r1("C23193", "0603WAF5100T5E", 3413059, True),
    "1k": _r1("C21190", "0603WAF1001T5E", 32849166, True),
    "2k2": _r1("C4190", "0603WAF2201T5E", 5380509, True),
    "4k7": _r1("C23162", "0603WAF4701T5E", 17470982, True),
    "5k1": _r1("C23186", "0603WAF5101T5E", 13600214, True),
    "10k": _r1("C25804", "0603WAF1002T5E", 43180432, True),
    "15k": _r1("C22809", "0603WAF1502T5E", 2612374, True),
    "19k1": _r1("C22897", "0603WAF1912T5E", 197697),
    "20k": _r1("C4184", "0603WAF2002T5E", 6334970, True),
    "22k": _r1("C31850", "0603WAF2202T5E", 2266804, True),
    "33k": _r1("C4216", "0603WAF3302T5E", 2133054, True),  # stock relevé le 14 décembre 2026
    "39k": _r1("C23153", "0603WAF3902T5E", 614529, True),
    "100k": _r1("C25803", "0603WAF1003T5E", 17803441, True),
    "124k": _r1("C137800", "RC0603FR-07124KL", 8441),
    "180k": _r1("C123419", "RC0603FR-07180KL", 468827),
    "523k": _r1("C185324", "RC0603FR-07523KL", 8544),
    "1M": _r1("C22935", "0603WAF1004T5E", 5591764, True),
    "3M9": _r1("C141689", "RC0603FR-073M9L", 27430),
    # Condensateurs
    "22p": Article("C1653", "CL10C220JB8NNNC", "0603", 2317550, True),
    "33n": Article("C21117", "CL10B333KB8NNNC", "0603", 770809, True),
    "100n": Article("C14663", "CC0603KRX7R9BB104", "0603", 34038497, True),
    "220n": Article("C64705", "CL10B224KB8NNNC", "0603", 465916),
    "1µ": Article("C15849", "CL10A105KB8NNNC", "0603", 14143907, True),
    "10µ 25V": Article("C15850", "CL21A106KAYNNNE", "0805", 5492935, True),
    "10µ 50V": Article("C13585", "CL31A106KBHNNNE", "1206", 3679836, True),
    "22µ 25V": Article("C12891", "CL31A226KAHNNNE", "1206", 2519126, True),
    # Pas C72478 : le fabricant le réserve à l’assemblage « Standard », plus cher. Stock relevé le 16 décembre 2026.
    "100µ 35V": Article("C2836442", "RVT100UF35V67RV0034", "Ø 6,3×7,7", 55409),
    # Connecteurs
    "Prise du bloc": Article("C381116", "DC-005-5A-2.0", "traversant", 44778),
    "Bornier 2": Article("C2915639", "DB128V-5.08-2P-GN-S", "traversant, pas 5,08", 34500),
    "Bornier 4": Article("C2915641", "DB128V-5.08-4P-GN-S", "traversant, pas 5,08", 47761),
    "Broches 3": Article("C7430359", "DS1021-1x3SF11-B", "traversant, pas 2,54", 50096),
    "Broches 4": Article("C2691448", "PZ254V-11-04P", "traversant, pas 2,54", 854553),
    "Broches 6": Article("C190819", "Z-211-0611-0021-001", "traversant, pas 2,54", 3390),
    "Prise Qwiic": Article("C160404", "SM04B-SRSS-TB(LF)(SN)", "JST SH, pas 1", 94719),
    "Support de pile": Article("C7498148", "XDCR-2032-603", "CMS, pile CR2032", 27272),
    "Barrette 22": Article("C41376161", "HC-PM254-8.5H-1x22PZ", "traversant, pas 2,54", 22801),
    "Support 8": Article("C42431840", "PM2.54-1X8PM-H85", "traversant, pas 2,54", 13657),
    "Cavalier": Article("C32713268", "HX PZ2.54-1x2P ZZ", "traversant, pas 2,54", 115512),
}
