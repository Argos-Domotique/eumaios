"""Les contrôles au multimètre de la première mise sous tension, dans l’ordre.

La page « Cartes électroniques » les affiche et ``banc-essai`` les suivra, par
``carte.json``. Chaque valeur attendue est calculée par ``energie.py`` et
``moteurs.py`` depuis ``carte.py`` : aucune n’est recopiée, même dans les textes.

Les points de mesure sont des bornes et des broches déjà sur la carte, dont le
nom est imprimé : aucune pastille n’a été ajoutée, le circuit contrôlé chez le
fabricant n’a donc pas changé. L’ESP32-S3 reste hors de son support.

Sans batterie, le chargeur (BQ24650) cherche sans cesse s’il y en a une et sa
sortie saute entre deux tensions : rien à lire. Une résistance sur ``J2`` la
remplace. Elle doit tirer assez pour être prise pour une batterie, et assez peu
pour que le petit courant du départ suffise (``resistance_prise_pour_une_batterie``).
"""

from __future__ import annotations

from dataclasses import dataclass
from math import ceil, floor, log

import energie
import moteurs
import pcb
from carte import COMPOSANTS, composant
from energie import Plage, _resistance
from implantation import piece

# --- Ce qu’on attend ---------------------------------------------------------------


@dataclass(frozen=True)
class Attendu:
    """Les bornes sont élargies au dixième : une carte juste ne doit pas inquiéter."""
    unite: str
    nominal: float | None = None
    mini: float | None = None
    maxi: float | None = None

    @property
    def texte(self) -> str:
        if self.maxi is None:
            return f"plus de {_fr(self.mini)} {self.unite}"
        if self.mini is None:
            return f"presque 0 {self.unite} : {_fr(self.maxi)} {self.unite} au plus, dans un sens ou dans l’autre"
        bornes = f"{_fr(self.mini)} à {_fr(self.maxi)} {self.unite}"
        return bornes if self.nominal is None else f"{_fr(self.nominal)} {self.unite} (de {bornes})"


def _fr(x: float) -> str:
    return f"{round(x, 1):g}".replace(".", ",")


def _bas(x: float) -> float:
    return floor(round(x * 10, 6)) / 10


def _haut(x: float) -> float:
    return ceil(round(x * 10, 6)) / 10


def _volts(p: Plage) -> Attendu:
    return Attendu("V", round(p.nominal, 1), _bas(p.mini), _haut(p.maxi))


def _entre(mini: float, maxi: float) -> Attendu:
    return Attendu("V", None, _bas(mini), _haut(maxi))


COURT_CIRCUIT_OHM = 100        # au-dessous, une soudure touche sa voisine ou une puce est abîmée
MOTEURS_COUPES_MAX_V = 0.5     # ce qu’on admet sur V_MOTEURS, interrupteur ouvert
PONT_FREINE_MAX_V = 0.1        # entre M1 et M2, les deux reliées à la masse


def attente_s() -> int:
    """Le temps de vider V_MOTEURS dans R38, moteurs débranchés, à la dizaine de
    secondes. Le convertisseur y renvoie aussi la réserve du 6 V, par son transistor."""
    farads = sum(moteurs._farads(c.valeur) for c in COMPOSANTS if c.forme in ("C", "CP")
                 and {b.reseau for b in c.broches} in ({"V_MOTEURS", "GND"}, {"+6V", "GND"}))
    duree = _resistance("R38")[0] * farads * 1.2 * log(energie.ENTREE_V[1] / MOTEURS_COUPES_MAX_V)
    return ceil(duree / 10) * 10


# --- La résistance qui remplace la batterie --------------------------------------------

RESISTANCE_OHM, RESISTANCE_ECART, RESISTANCE_W = 180, 0.05, 5

# BQ24650, tensions sur la résistance de mesure R8 : recherche d’une batterie,
# charge lente du départ, arrêt « batterie pleine ».
RECHERCHE_MAX_V = 0.002                   # 200 mA au plus sur 10 mΩ
DEPART_MINI_V = ARRET_MAXI_V = 0.004      # ± 25 %
ECART_PETITS_COURANTS = 0.25
VFB_RECHARGE_MINI_V = 2.1 - 0.065         # au-dessus : « pas de batterie »
VFB_FIN_DU_DEPART_V = 1.56 + 0.1          # au-dessus : charge à plein courant


def resistance_prise_pour_une_batterie(ohms: float) -> bool:
    """Au pire cas, sans cavalier : la recherche ne l’amène pas au seuil « absente »,
    et le courant du départ la fait quand même monter jusqu’à la pleine charge."""
    mesure, ecart = _resistance("R8")
    charge = energie.tension_de_charge(False)
    recherche = RECHERCHE_MAX_V / (mesure * (1 - ecart)) * ohms * (1 + RESISTANCE_ECART)
    depart = DEPART_MINI_V * (1 - ECART_PETITS_COURANTS) / (mesure * (1 + ecart)) * ohms * (1 - RESISTANCE_ECART)
    return (recherche < charge.mini * VFB_RECHARGE_MINI_V / 2.1
            and depart > charge.maxi * VFB_FIN_DU_DEPART_V / 2.1)


def charge_maintenue_avec_cavalier(ohms: float) -> bool:
    """Le cavalier autorise l’arrêt « batterie pleine » : il faut tirer plus que ce seuil."""
    mesure, ecart = _resistance("R8")
    arret = ARRET_MAXI_V * (1 + ECART_PETITS_COURANTS) / (mesure * (1 - ecart))
    return energie.tension_de_charge(True).mini / (ohms * (1 + RESISTANCE_ECART)) > arret


# --- Où poser les pointes ------------------------------------------------------------------


@dataclass(frozen=True)
class Point:
    reference: str
    broche: str                     # son nom dans carte.py
    etiquette: tuple[float, float]  # où écrire la lettre sur l’image, en mm depuis la broche

    @property
    def imprime(self) -> str:
        """Le nom imprimé à côté de la broche."""
        return self.broche.replace("−", "-").replace(" V", "V").replace(",", ".")

    @property
    def reseau(self) -> str | None:
        return composant(self.reference).broche(self.broche).reseau

    @property
    def place(self) -> tuple[float, float]:
        return pcb.broche_en(self.reference, composant(self.reference).broche(self.broche).numero)


POINTS: dict[str, Point] = {
    "A": Point("J14", "0 V", (-12, -5.5)),
    "B": Point("J21", "5 V", (11, 6.5)),
    "C": Point("J20", "3,3 V", (12, -12)),
    "D": Point("J9", "6 V", (12, 12)),
    "E": Point("J11", "VMOT", (6, 8)),
    "F": Point("J2", "+", (-12, -4)),
    "G": Point("J2", "−", (-12, 4)),
    "H": Point("J5", "M1", (-5, 14)),
    "I": Point("J5", "M2", (5, 14)),
}

# Ce qu’on branche ou retire pendant les contrôles, encadré sur l’image.
A_MANIPULER = {
    "J1": "le bloc secteur", "J3": "la sonde de température", "JP1": "le cavalier de la LiFePO4",
    "J4": "le contact « doseur en place »", "JP2": "le cavalier qui remplace ce contact",
    "J7": "le servomoteur du bec", "J8": "le servomoteur de la pesée",
}


@dataclass(frozen=True)
class Controle:
    cle: str
    titre: str
    gestes: tuple[str, ...]
    rouge: tuple[str, ...]  # clés de POINTS ; plusieurs : l’un après l’autre
    noir: str
    attendu: Attendu
    si_faux: str
    hors_carte: str = ""    # où poser les pointes quand la mesure n’est pas sur la carte


@dataclass(frozen=True)
class Phase:
    cle: str
    titre: str
    avant: str
    controles: tuple[Controle, ...]


def phases() -> tuple[Phase, ...]:
    """Calculées à chaque appel : une valeur changée dans ``carte.py`` change la page."""
    attente = attente_s()
    eteindre = f"Débranchez le bloc et attendez {attente} secondes."
    coupes = Attendu("V", maxi=MOTEURS_COUPES_MAX_V)
    module = _entre(*energie.v_module_sur_secteur())
    v5, v6 = _volts(energie.tension_5v()), _volts(energie.tension_6v())
    sans, avec = energie.tension_de_charge(False), energie.tension_de_charge(True)
    coupure, remise = energie.seuil_de_coupure(), energie.seuil_de_remise()
    depart = _fr(_haut(remise.maxi) + 0.3)
    return (
        Phase("sans-batterie", "Sans batterie ni moteur",
              "Rien n’est branché sur la carte, l’ESP32-S3 n’est pas enfiché, JP1 et JP2 sont sans cavalier.", (
                  Controle("court-circuit", "Aucun court-circuit, carte éteinte",
                           ("Réglez le multimètre sur Ω.",
                            "Touchez les cinq points l’un après l’autre. Laissez la valeur monter quelques secondes."),
                           ("B", "C", "D", "E", "F"), "A", Attendu("Ω", mini=COURT_CIRCUIT_OHM),
                           "N’alimentez pas la carte. Cherchez à la loupe une goutte de soudure entre deux broches ; "
                           "si vous n’en voyez pas, prenez la seconde carte."),
                  Controle("bloc", "Le bloc secteur, avant de le brancher à la carte",
                           ("Réglez le multimètre sur V continu (V⎓), et gardez ce réglage jusqu’à la fin.",
                            "Branchez le bloc à la prise murale, pas encore à la carte.",
                            "Ne touchez pas le centre et l’extérieur de la fiche avec la même pointe."),
                           (), "", _entre(*energie.ENTREE_V),
                           "Un signe « − » : le positif n’est pas au centre. Une autre tension : ce n’est pas le bon "
                           "bloc. Dans les deux cas, ne le branchez pas.",
                           hors_carte="rouge au centre de la fiche, noire sur l’extérieur"),
                  Controle("5v", "Le 5 V", ("Branchez le bloc sur J1.",), ("B",), "A", v5,
                           "Débranchez aussitôt. N’enfichez jamais l’ESP32-S3 sur cette carte : il serait détruit si "
                           "la tension est trop haute. À 0 V, vérifiez d’abord la fiche du bloc."),
                  Controle("3v3", "Le 3,3 V", (), ("C",), "A", _volts(energie.tension_3v3()),
                           "Débranchez. Le régulateur U6 est en cause : ne branchez aucun capteur."),
                  Controle("contact-ouvert", "Moteurs coupés tant que le doseur n’est pas là",
                           ("J4 et JP2 restent vides : pour la carte, le doseur est retiré.",
                            f"Attendez {attente} secondes après avoir branché le bloc : les moteurs peuvent recevoir "
                            "une brève pointe, qui se vide lentement."), ("E",), "A", coupes,
                           "Débranchez. La sécurité ne marche pas (Q7 ou Q8) : ne branchez aucun moteur."),
                  Controle("contact-ferme", "Moteurs alimentés, doseur en place",
                           (eteindre, "Posez un cavalier sur JP2 : il remplace le contact. Rebranchez le bloc."),
                           ("E",), "A", module,
                           "Vérifiez que le cavalier couvre les deux broches de JP2. Sinon, débranchez : Q7, Q8 ou "
                           "leur commande est en cause."),
                  Controle("6v", "Le 6 V des servomoteurs", (), ("D",), "A", v6,
                           "Débranchez. Ne branchez aucun servomoteur : le réglage du 6 V (U4, R29, R30) est en "
                           "cause."),
                  Controle("contact-rouvert", "La coupure quand le doseur est retiré",
                           (f"Retirez le cavalier de JP2, carte allumée, et attendez {attente} secondes : sans "
                            "moteur, la réserve se vide lentement.",), ("E",), "A", coupes,
                           "Débranchez. La sécurité ne marche pas : ne branchez aucun moteur."),
              )),
        Phase("charge", "La tension de charge",
              "Toujours sans batterie. Sans elle, la tension saute sans cesse : une résistance prend sa place.", (
                  Controle("sans-cavalier", "Sans cavalier, pour les deux batteries",
                           (eteindre, "Vérifiez que JP1 est sans cavalier.",
                            "Vissez la sonde de température sur J3 et gardez-la à la température de la pièce : sans "
                            "elle, la carte ne charge pas.",
                            f"Vissez une résistance de {RESISTANCE_OHM} Ω sur J2, dans n’importe quel sens, puis "
                            "rebranchez le bloc. Elle devient brûlante : ne la touchez pas."),
                           ("F",), "G", _volts(sans),
                           "Débranchez, et ne branchez aucune batterie. À 0 V ou si la valeur saute, vérifiez la "
                           "sonde et la résistance ; sinon, le réglage de la charge (R10 à R14) est en cause."),
                  Controle("avec-cavalier", "Avec le cavalier, seulement pour une LiFePO4",
                           ("Avec une batterie au plomb, sautez ce contrôle et laissez JP1 vide.",
                            "Gardez la carte allumée. Reliez la deuxième résistance aux pattes de la première, par "
                            "deux cordons à pinces.",
                            "Posez le cavalier sur JP1."),
                           ("F",), "G", _volts(avec),
                           "Débranchez. Laissez JP1 vide : la LiFePO4 se charge aussi sans cavalier, un peu moins."),
              )),
        Phase("batterie", "La batterie",
              f"{eteindre} Retirez les résistances de J2 et le cavalier de JP1. Laissez la sonde.", (
                  Controle("coupure", "La coupure sur batterie faible",
                           ("Une alimentation réglable remplace la batterie : sa tension peut baisser sans rien "
                            f"abîmer. Réglez-la sur {depart} V et 0,5 A au plus, puis éteignez-la.",
                            "Vissez-la sur J2, + sur +, et allumez-la. Le bloc reste débranché.",
                            f"Vérifiez qu’il y a 5 V entre B et A, puis baissez la tension de 0,1 V à la fois, "
                            "jusqu’à ce que ce 5 V disparaisse.",
                            "Sans toucher au réglage, mesurez alors la tension sur J2."),
                           ("F",), "G", _volts(coupure),
                           "Ne branchez pas de batterie : coupée trop bas, ou jamais, elle s’abîmerait. Le réglage "
                           "de la coupure (U3, R20 à R22) est en cause."),
                  Controle("remise", "Le retour après la coupure",
                           ("Remontez la tension de 0,1 V à la fois, jusqu’à ce que le 5 V revienne entre B et A.",
                            "Mesurez alors la tension sur J2."),
                           ("F",), "G", _volts(remise),
                           "Ne branchez pas de batterie : la carte pourrait s’allumer et s’éteindre sans fin."),
                  Controle("branchement", "La batterie, dans le bon sens",
                           ("Éteignez et retirez l’alimentation réglable.",
                            f"Retirez le fusible du câble, vissez le câble sur J2, + sur +, puis branchez-le à la "
                            "batterie.",
                            f"Mettez le fusible de {energie.FUSIBLE_A} A en dernier."),
                           ("F",), "G", _entre(coupure.maxi, avec.maxi),
                           "Retirez le fusible. Un signe « − » : les fils sont inversés. Une tension trop basse : la "
                           "batterie est vide ou abîmée, rechargez-la à part avant de recommencer."),
                  Controle("charge-batterie", "La charge de la batterie",
                           ("Branchez le bloc : la tension doit monter lentement.",
                            "Relevez-la toutes les dix minutes pendant la première heure, sans vous éloigner."),
                           ("F",), "G", _entre(coupure.maxi, sans.maxi),
                           "Au-dessus, débranchez le bloc, puis le fusible. Si la tension ne monte pas, vérifiez la "
                           "sonde. Batterie chaude ou gonflée : débranchez tout et sortez-la."),
                  Controle("relais", "Le relais pendant une coupure de courant",
                           (f"Attendez que la tension de J2 dépasse {_fr(_haut(remise.maxi))} V.",
                            "Gardez les pointes en place et débranchez le bloc : la valeur ne doit pas bouger."),
                           ("B",), "A", v5,
                           "Retirez le fusible. La batterie ne prend pas le relais : Q6 ou D6 est en cause."),
              )),
        Phase("moteurs", "Les moteurs",
              "Batterie débranchée : retirez d’abord son fusible. Le bloc est débranché et JP2 sans cavalier. "
              "L’ESP32-S3 n’est toujours pas enfiché : sans programme, rien ne doit tourner.", (
                  Controle("vrai-contact", "Le vrai contact, doseur en place",
                           ("Vissez le contact « doseur en place » sur J4. S’il n’est pas encore choisi, un fil entre "
                            "les deux bornes le remplace.",
                            "Mettez le doseur en place, puis branchez le bloc."),
                           ("E",), "A", module,
                           "Débranchez. Le contact ne se ferme pas, ou un fil est mal vissé."),
                  Controle("vrai-contact-ouvert", "Le vrai contact, doseur retiré",
                           (f"Retirez le doseur (ou dévissez un bout du fil) et attendez {attente} secondes.",),
                           ("E",), "A", coupes,
                           "Débranchez et ne branchez aucun moteur. Vérifiez que JP2 est vide : son cavalier "
                           "supprime la sécurité."),
                  Controle("pont", "Le moteur du doseur reste freiné",
                           ("Remettez le doseur en place. Rien n’est encore branché sur J5.",),
                           ("H",), "I", Attendu("V", maxi=PONT_FREINE_MAX_V),
                           "Débranchez et ne branchez pas le moteur : il tournerait tout seul."),
                  Controle("moteurs-branches", "Les moteurs branchés, immobiles",
                           (eteindre, "Branchez le moteur du doseur sur J5, les servomoteurs sur J7 et J8.",
                            "Éloignez les doigts et rebranchez le bloc. Un servomoteur peut sursauter, puis tout "
                            "reste immobile."),
                           ("D",), "A", v6,
                           "Débranchez. Retirez un moteur à la fois pour trouver celui qui fait baisser la tension "
                           "ou qui bouge."),
                  Controle("coupure-des-moteurs", "Retirer le doseur coupe tout",
                           (f"Retirez le doseur et attendez {attente} secondes.",), ("E",), "A", coupes,
                           "Débranchez. N’approchez plus les doigts du doseur tant que la coupure ne marche pas."),
              )),
    )


def materiel() -> list[str]:
    return [
        "Un multimètre : volts continus et ohms",
        f"Deux résistances de {RESISTANCE_OHM} Ω, {RESISTANCE_W} W ; une seule avec une batterie au plomb",
        f"Une alimentation de laboratoire réglable jusqu’à {ceil(energie.seuil_de_remise().maxi) + 1} V",
        "Des cordons à pinces crocodile, dont un à broche mâle pour le support J11",
        "La sonde de température, deux cavaliers et le fusible de "
        f"{energie.FUSIBLE_A} A, déjà dans les achats de la carte",
    ]


def description() -> dict:
    """Ce que dit ``carte.json``. Repère des places : celui de ``implantation.py``."""
    return {
        "avertissement": "Contrôles jamais essayés : la carte n’a été ni commandée ni allumée.",
        "materiel": materiel(),
        "points": [{"lettre": lettre, "connecteur": p.reference, "imprime": p.imprime, "reseau": p.reseau,
                    "x": p.place[0], "y": p.place[1],
                    "etiquette": [round(p.place[0] + p.etiquette[0], 2), round(p.place[1] + p.etiquette[1], 2)]}
                   for lettre, p in POINTS.items()],
        "a_manipuler": [{"reference": ref, "quoi": quoi, "emprise_mm": [round(v, 2) for v in pcb.emprise(piece(ref))]}
                        for ref, quoi in A_MANIPULER.items()],
        "phases": [{"cle": phase.cle, "titre": phase.titre, "avant": phase.avant, "controles": [{
            "cle": c.cle, "titre": c.titre, "gestes": list(c.gestes), "rouge": list(c.rouge), "noir": c.noir or None,
            "hors_carte": c.hors_carte or None,
            "attendu": {"texte": c.attendu.texte, "unite": c.attendu.unite, "nominal": c.attendu.nominal,
                        "mini": c.attendu.mini, "maxi": c.attendu.maxi},
            "si_faux": c.si_faux,
        } for c in phase.controles]} for phase in phases()],
    }
