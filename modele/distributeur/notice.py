"""La notice de montage : des étapes dans l’ordre, chacune en sous-étapes, avec les pièces,
la visserie, les cotes et les câbles de chacune. Portée de thyra (modele/porte/notice.py).

ETAPES dit l’ordre, mesures.py les cotes ; le reste vient du modèle et de la liste d’achat. Deux parties : le bloc
de dosage, qui se monte et s’essaie seul, puis le meuble, où il entre tel quel. Une pièce ou
une vis qu’aucune étape ne pose est refusée. Une étape se monte dans un ensemble : le
châssis, le meuble, ou ce qu’on prépare à part sur l’établi, puis qu’une sous-étape y
apporte (`reunit`).

Gauche et droite se lisent vues de devant, le côté du moteur du bec, comme dans le modèle.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass

from distributeur import dosage, mesures
from distributeur.assemblage import (
    BLOC_FOND, CAGE, CAGE_FOND, CAISSE, CAISSE_SOCLE, CALES, FOND, PIED, PIED_SOCLE, PLATINE, TABLETTE, TASSEAU, joints,
)
from distributeur.chiffrage import ARTICLES, Chiffrage, nombre_de
from distributeur.fabrication import EN_PLUSIEURS
from distributeur.mesures import Cote, Scene
from distributeur.modele import Modele
from distributeur.piece import Fixation, Piece
from distributeur.planches import numero_planche

Vecteur = tuple[float, float, float]

# D’où l’on regarde, depuis le bloc.
DEVANT, DERRIERE, DESSOUS = (1, -2, 1.2), (1, 2, 1.2), (1, -2, -1.4)
GAUCHE, DROITE = (-1.6, -1.6, 1.2), (1.7, -1.6, 0.8)
DESSUS, BAS_ARRIERE, GAUCHE_ARRIERE = (1, -1.5, 2.6), (1, 2, -1.4), (-1.6, 2, 1.2)
CHASSIS, PESEE, DOSEUR = "châssis", "pesée", "doseur"
MEUBLE, CORPS, PORTE, EAU = "meuble", "corps", "porte", "caisse de l’eau"
COUVERCLE, COUVERCLE_EAU = "couvercle", "couvercle de l’eau"
BLOC, TOUT = "Le bloc de dosage", "Le meuble"  # les deux parties

COLLE, EPOXY, PEINTURE, VERNIS = "COLLE-BOIS", "COLLE-EPOXY", "PEINTURE", "VERNIS"
ABRASIF, PASSE_CABLE = "ABRASIF", "PASSE-CABLE"


class PieceOubliee(ValueError):
    """Une pièce ou une vis du modèle n’est posée par aucune étape."""


class VisOubliee(ValueError):
    """Des vis à bois (assemblage.py) ne sont vissées par aucune étape."""


@dataclass(frozen=True)
class Sechage:
    texte: str
    lien: str  # où on l’a lu


# Lus le 17 décembre 2026. Le pot fait foi.
SECHAGES = {
    COLLE: Sechage("assemblez dans les 10 minutes, serrez 5 minutes environ à 20 °C ; prise complète en 24 h. Pas sous 5 °C "
                   "(fiche technique Pattex Bois Express)",
                   "https://datasheets.tdx.henkel.com/PATTEX-Wood-Express-fr_FR.pdf"),
    PEINTURE: Sechage("le temps de séchage de ce pot n’est pas publié. Pour une autre peinture satinée de la marque Ripolin, O’Pur : "
                      "sec au toucher en 2 h, seconde couche après 12 h. Lisez le pot",
                      "https://peinture-destock.com/peintures-multi-supports/"
                      "12612-peinture-murs-boiseries-radiateurs-ripolin-opur-satin-blanc-casse-pas-cher.html"),
    VERNIS: Sechage("deux couches ; sec au toucher en 2 h, séchage en 12 h (fiche du pot de 750 ml du même fabricant). "
                    "Lisez le pot",
                    "https://www.castorama.fr/vernis-pour-meubles-incolore-mat-750ml/5059340714707_CAFR.prd"),
}


@dataclass(frozen=True)
class SousEtape:
    titre: str
    consignes: tuple[str, ...]
    pieces: tuple[str, ...] = ()  # désignations, vis comprises
    joint: str = ""  # les vis à bois qu’elle pose (assemblage.py)
    fournitures: tuple[tuple[str, str], ...] = ()  # (référence, usage)
    cotes: Callable[[Scene], list[Cote]] | None = None
    cables: tuple[str, ...] = ()  # où ils passent, pas comment ils se branchent
    reunit: str = ""  # l’ensemble monté à part qu’elle apporte
    montre: tuple[str, ...] = ()  # déjà posées, mises en valeur
    vue: Vecteur = DEVANT
    ensemble: str = ""  # celui de l’étape si vide
    masque: tuple[str, ...] = ()  # déjà posées, absentes de l’image pour voir dedans : une consigne le dit
    apercu: bool = False  # la partie finie
    zoom: float = 0  # mm gardés autour de ce qu’elle pose ; 0 : toute la scène


@dataclass(frozen=True)
class Etape:
    titre: str
    ensemble: str
    sous_etapes: tuple[SousEtape, ...]
    partie: str = BLOC


# --- La visserie ------------------------------------------------------------------------------


def emplacements(piece: Piece) -> list[tuple[str, Fixation]]:
    """Chaque vis d’une pièce faite de vis, ou qui se visse : la vis à sa tête, l’écrou à sa pointe."""
    sortie = []
    for regle in ARTICLES.get(piece.designation, ()):
        if not regle.reference.startswith(("VIS", "ECROU")):
            continue  # le patin, la bride : la pièce elle-même
        for f in piece.fixations:
            if regle.reference.startswith("ECROU"):
                bout = tuple(x + s * f.longueur for x, s in zip(f.point, f.sens))
                f = Fixation(bout, tuple(-s for s in f.sens), f.longueur)
            sortie.append((regle.reference, f))
    return sortie


def _est_visserie(piece: Piece) -> bool:
    return piece.designation.startswith("Vis ")


# --- L’ordre du montage ---------------------------------------------------------------------------

S = SousEtape
ETAPES: list[Etape] = [
    Etape("Voir le bloc fini", CHASSIS, (
        S("Ce que vous allez monter",
          ("De haut en bas : le doseur, la pesée qui bascule, puis le bec qui tourne.",
           "Le devant est le côté du petit moteur posé sur la platine. Gauche et droite se lisent toujours vues "
           "de devant, même quand l’image montre l’arrière ou le dessous.",
           "Percez un avant-trou de 2 mm avant chaque vis à bois : le contreplaqué se fend vite près d’un bord."),
          cotes=mesures.bloc, apercu=True),
    )),
    Etape("Assembler les pièces en bois", CHASSIS, (
        S("Coller la butée sur la tablette",
          ("Repérez le sens de la tablette : la bande la plus large, à côté du trou, va à gauche.",
           "Collez la butée devant le trou. Elle arrêtera le doseur."),
          pieces=("Tablette du doseur", "Butée du doseur"), fournitures=((COLLE, "sous la butée"),), cotes=mesures.butee),
        S("Visser la tablette entre les joues",
          ("Placez la joue droite du bon côté : son creux rond, où se logera le moteur, regarde vers l’extérieur.",
           "Encollez les chants de la tablette, puis serrez-la entre les joues avec les serre-joints.",
           "Vérifiez l’équerre, percez, puis vissez."),
          pieces=("Joue gauche", "Joue droite"), joint=TABLETTE, fournitures=((COLLE, "sur les chants"),),
          cotes=mesures.tablette, vue=DROITE),
        S("Fixer les joues sur la platine",
          ("L’image montre le dessous. Les deux creux ronds de la platine restent dessous, et son petit trou va devant.",
           "Encollez le pied des joues et posez-les sur l’autre face, aux cotes.",
           "Vissez par-dessous. Aucune tête ne doit dépasser : la platine se posera à plat dans le meuble."),
          pieces=("Platine",), joint=PLATINE, fournitures=((COLLE, "sous les joues"),), cotes=mesures.joues,
          vue=DESSOUS),
        S("Coller le support de la pesée",
          ("Collez les deux berceaux et la plaque du moteur debout sur la traverse. Le berceau au bras le plus haut va à gauche.",
           "Gardez les trois panneaux bien parallèles : le bac tournera entre eux.",
           "Laissez sécher sous serre-joints. Ces panneaux de 5 mm sont trop minces pour une vis."),
          pieces=("Support de la pesée",), fournitures=((COLLE, "sous les trois panneaux"),), cotes=mesures.support,
          ensemble=PESEE, vue=DERRIERE),
        S("Poncer et peindre",
          ("Poncez le châssis, le support de la pesée et les cales, puis ôtez la poussière.",
           "Peignez-les. Ne bouchez ni les trous ni les encoches des berceaux.",
           "Laissez sécher avant de continuer : les temps sont plus bas."),
          fournitures=((ABRASIF, "avant la peinture"), (PEINTURE, "sur tout le bois")),
          montre=("Platine", "Joue gauche", "Joue droite", "Tablette du doseur", "Butée du doseur")),
        S("Poser les deux loquets",
          ("Percez la tablette à 3,3 mm aux cotes, puis vissez les loquets.",
           "Ne bloquez pas les vis : chaque loquet doit tourner à la main, sans outil."),
          pieces=("Loquet arrière du doseur", "Vis du loquet arrière du doseur", "Loquet gauche du doseur",
                  "Vis du loquet gauche du doseur"), cotes=mesures.loquets, vue=DERRIERE),
    )),
    Etape("Préparer la pesée sur l’établi", PESEE, (
        S("Visser le moteur de bascule",
          ("Passez le moteur dans l’ouverture de la plaque, par la droite, son axe vers la gauche.",
           "Posez les quatre vis par la droite et leurs écrous de l’autre côté."),
          pieces=("Moteur de bascule", "Vis du moteur de bascule"), cotes=mesures.moteur_bascule,
          cables=("Le câble du moteur de bascule part vers l’arrière.",)),
        S("Enfiler le palonnier",
          ("Enfilez le palonnier sur l’axe du moteur, sa languette debout.",
           "Ne forcez pas l’axe à la main. L’angle exact se réglera à la première mise sous tension."),
          pieces=("Palonnier de bascule",), cotes=mesures.palonnier, vue=GAUCHE),
        S("Visser le contact de bascule",
          ("Plaquez le contact sur la face extérieure du berceau gauche, son levier vers le haut.",
           "Passez les vis depuis l’intérieur : leurs têtes se noient dans le berceau. Les écrous vont dehors."),
          pieces=("Contact de bascule", "Vis du contact de bascule"), cotes=mesures.contact_bascule, vue=GAUCHE,
          cables=("Les fils du contact de bascule partent vers l’arrière, sans passer sous le bac.",)),
        S("Visser le capteur de poids sous la traverse",
          ("Repérez les deux trous les plus gros du capteur (M5) : ils vont à droite.",
           "Glissez la cale haute entre le capteur et la traverse, puis vissez par le dessus.",
           "Ne pliez pas le capteur : il mesure sa propre déformation."),
          pieces=("Capteur de poids", "Cale haute du capteur", "Vis haute du capteur"), cotes=mesures.capteur, vue=DERRIERE,
          cables=("Les fils fins du capteur partent vers l’arrière, avec du mou : tendus, ils fausseraient le poids.",)),
    )),
    Etape("Poser la pesée et l’entonnoir", CHASSIS, (
        S("Fixer la pesée sur la platine",
          ("Entrez la pesée par la fenêtre de la joue droite, capteur en bas et à l’arrière.",
           "Glissez la cale basse sous le bout gauche du capteur, puis vissez par-dessous, têtes noyées.",
           "Rien d’autre que le capteur ne doit toucher le châssis, sinon le poids serait faux."),
          pieces=("Cale basse du capteur", "Vis basse du capteur"), reunit=PESEE, cotes=mesures.pose_pesee, vue=DERRIERE,
          cables=("Les câbles de la pesée passent par-dessus la platine, vers l’arrière.",)),
        S("Poser l’entonnoir",
          ("Entrez l’entonnoir par l’arrière, au-dessus du support, puis descendez son col dans le trou.",
           "Sa paroi la plus haute va devant. Il tient par son poids et se retire pour le laver."),
          pieces=("Entonnoir du bec",), cotes=mesures.entonnoir),
        S("Poser le bac",
          ("Entrez le bac par l’arrière, puis descendez-le dans les encoches des berceaux.",
           "À droite, sa fente coiffe la languette du moteur. À gauche, son doigt appuie sur le contact."),
          pieces=("Bac de la pesée",), cotes=mesures.bac),
    )),
    Etape("Monter le doseur", CHASSIS, (
        S("Visser le moteur du doseur",
          ("Logez le moteur dans le creux de la joue droite, son axe en haut : il n’est pas au milieu du moteur.",
           "Vissez depuis l’intérieur, entre les joues. Pas de vis plus longue : elle abîmerait les engrenages."),
          pieces=("Moteur du doseur", "Vis du moteur du doseur"), cotes=mesures.moteur_doseur, zoom=110,
          cables=("Le câble du moteur du doseur descend le long de la joue droite, vers l’arrière.",)),
        S("Enfiler l’entraîneur",
          ("Enfilez l’entraîneur sur l’axe du moteur, ses six pans vers la gauche.",),
          pieces=("Entraîneur du doseur",), cotes=mesures.entraineur, vue=GAUCHE, zoom=90),
        S("Visser le contact « doseur en place »",
          ("Plaquez le contact contre l’intérieur de la joue droite, son levier vers la gauche.",
           "Passez les vis depuis l’intérieur et serrez les écrous dehors, sous le moteur.",
           "Ce contact coupera les moteurs dès que le doseur est retiré."),
          pieces=("Contact « doseur en place »", "Vis du contact « doseur en place »"), cotes=mesures.contact_doseur,
          vue=GAUCHE, zoom=70,
          cables=("Les fils du contact « doseur en place » longent la joue droite, vers l’arrière.",)),
        S("Glisser les palettes dans la roue",
          (f"Découpez les six palettes dans la feuille de silicone, d’après la planche {numero_planche('Palettes souples')} des plans.",
           "Pliez chaque palette pour l’entrer dans sa fente : ses encoches la bloquent ensuite."),
          pieces=("Roue du doseur", "Palettes souples"), cotes=mesures.palettes, ensemble=DOSEUR, vue=GAUCHE),
        S("Fermer le carter",
          ("Entrez la roue dans le carter par la gauche, son bout creux vers la droite.",
           "Posez le couvercle et appuyez jusqu’à ce que ses deux clips s’accrochent.",
           "Tournez la roue à la main : les palettes frôlent le carter sans coincer."),
          pieces=("Carter du doseur", "Couvercle du carter"), cotes=mesures.carter, ensemble=DOSEUR, vue=GAUCHE),
        S("Glisser le doseur sur son moteur",
          ("Ouvrez les deux loquets. Entrez le doseur par l’arrière, décalé vers la gauche, jusqu’à la butée.",
           "Poussez-le vers la droite : la roue s’emboîte sur les six pans. Tournez-la un peu si elle bute.",
           "Le contact doit cliquer. Refermez les deux loquets."),
          reunit=DOSEUR, montre=dosage.LOQUETS[:2], cotes=mesures.doseur, vue=DERRIERE),
    )),
    Etape("Monter le bec", CHASSIS, (
        S("Visser le moteur du bec",
          ("Posez les deux cales devant, de part et d’autre du petit trou de la platine.",
           "Posez le moteur dessus, son axe vers le bas dans le trou, puis vissez à travers les cales."),
          pieces=("Moteur du bec", "Cales du moteur du bec", "Vis du moteur du bec"), cotes=mesures.moteur_bec, zoom=60,
          cables=("Le câble du moteur du bec contourne la joue droite par l’extérieur, vers l’arrière.",)),
        S("Poser le pignon",
          ("Posez le bloc entre deux tables, la platine au-dessus du vide, pour travailler par-dessous.",
           "Présentez le pignon dans le creux de devant, en face de l’axe du moteur.",
           "Sa fixation n’est pas encore dessinée : regardez d’abord les pièces livrées avec le moteur."),
          pieces=("Pignon du bec",), cotes=mesures.pignon, vue=DESSOUS, zoom=90),
        S("Accrocher le bec",
          ("Tournez le bec vers l’avant et montez sa couronne dans le creux du milieu. Une dent de la couronne entre "
           "dans un creux du pignon.",
           "Vissez les trois taquets sous la couronne, sans les bloquer : un quart de tour à la main libère le bec.",
           "Ne posez plus le bloc sur la platine : le bec dépasse dessous."),
          pieces=("Bec", "Taquet du bec", "Vis des taquets"), cotes=mesures.bec, vue=DESSOUS),
    )),
    Etape("Ranger les câbles et vérifier", CHASSIS, (
        S("Amener les câbles à l’arrière",
          ("Réunissez les six câbles derrière la platine, sans les tendre.",
           "Aucun ne doit toucher le bac, son support, le bec ni les engrenages."),
          montre=("Moteur du doseur", "Moteur de bascule", "Moteur du bec", "Capteur de poids", "Contact de bascule",
                  "Contact « doseur en place »"), cotes=mesures.cables, vue=DERRIERE,
          cables=("Dans le meuble, les six câbles descendront à l’arrière, par un trou du fond, jusqu’à la carte dans "
                  "le pied.",
                  "Ne branchez rien encore : le branchement aura sa propre notice.")),
        S("Vérifier à la main",
          ("Ouvrez les loquets, glissez le doseur vers la gauche et sortez-le. Le contact clique. Remettez-le.",
           "Levez le bac et sortez-le, puis l’entonnoir. Remettez-les.",
           "Un quart de tour des trois taquets : le bec descend. Il se retirera ainsi pour poser le bloc dans le meuble.",
           "Ne tournez pas les moteurs à la main : leurs engrenages s’useraient."),
          montre=(*dosage.DOSEUR_AMOVIBLE, "Bac de la pesée", "Entonnoir du bec", "Bec")),
    )),
    Etape("Voir le distributeur fini", MEUBLE, (
        S("Le meuble que vous allez monter",
          ("Le bloc de dosage est prêt. Reste à construire le meuble qui le porte : un socle, un pied, un corps rond, le "
           "réservoir et l’eau.",
           "Les gamelles sont devant et sur les côtés, l’eau et les portes à l’arrière.",
           "Prévoyez quelqu’un pour vous aider : le corps est haut et le meuble est lourd.",
           "Percez toujours un avant-trou : 2 mm pour une vis de 3,5 mm, 2,5 mm pour une vis de 4 ou 4,5 mm."),
          cotes=mesures.meuble, apercu=True),
    ), TOUT),
    Etape("Assembler le pied et le fond", CORPS, (
        S("Coller et visser le pied",
          (f"Repérez les six panneaux sur la planche {numero_planche('Pied')} des plans. Les creux ronds des aimants vont à l’arrière.",
           "Encollez les bords du devant, du dos, de l’étagère et du dessus, puis serrez-les entre les deux côtés.",
           "Vérifiez l’équerre, percez, puis vissez par les côtés, têtes au ras du bois : la peinture les couvrira."),
          pieces=("Pied",), joint=PIED, fournitures=((COLLE, "sur les bords des quatre panneaux du milieu"),), cotes=mesures.pied,
          vue=DERRIERE),
        S("Fixer la cloison et le tasseau",
          ("Collez la cloison debout sur l’étagère, ses petits trous en face de la place de la carte. Elle est trop mince "
           "pour une vis : calez-la bien droite.",
           "Collez le tasseau sous le dessus du pied, puis vissez-le par-dessous. Le loquet de la trappe s’y accrochera."),
          pieces=("Cloison de la carte", "Tasseau de la trappe"), joint=TASSEAU,
          fournitures=((COLLE, "sous la cloison et sur le tasseau"),), cotes=mesures.cloison, vue=DERRIERE, zoom=80),
        S("Fixer le fond sur le pied",
          ("Posez le fond sur le pied, son petit trou au-dessus de celui du pied : les câbles passeront là.",
           "Collez, percez, puis vissez par le dessus. Aucune tête ne doit dépasser : la platine s’y posera."),
          pieces=("Fond du corps",), joint=FOND, fournitures=((COLLE, "sur le haut du pied"),), cotes=mesures.fond, vue=DESSUS),
        S("Coller le cône",
          ("Retournez l’ensemble, le fond sur l’établi. L’image le montre par-dessous.",
           "Cintrez le cône, sa fente sur le pied, et collez son grand bord sous le fond, au ras du bord.",
           "Tenez-le avec une sangle jusqu’à la prise. Il cachera le bec et ne porte rien : ne soulevez jamais le meuble par lui."),
          pieces=("Cône fixe",), fournitures=((COLLE, "sur le grand bord du cône"),), cotes=mesures.cone, vue=DESSOUS),
    ), TOUT),
    Etape("Monter le corps rond", CORPS, (
        S("Visser les deux montants de la porte",
          ("Posez les montants entre l’anneau le plus mince, en bas, et l’anneau de la porte. Leurs creux d’aimants regardent "
           "vers l’extérieur.",
           "Collez, percez, puis vissez à travers chaque anneau, au milieu de sa largeur."),
          pieces=("Anneau du bas", "Montant de la porte", "Anneau de la porte"), joint=CAGE,
          fournitures=((COLLE, "aux deux bouts des montants"),), cotes=mesures.cage, ensemble="cage", vue=DERRIERE),
        S("Fixer cette cage sur le fond",
          ("Posez la cage sur le fond, l’ouverture de la porte à l’arrière, du côté du pied.",
           "Collez l’anneau du bas au milieu du fond, puis vissez par le dessus."),
          reunit="cage", joint=CAGE_FOND, fournitures=((COLLE, "sous l’anneau du bas"),), cotes=mesures.pose_cage, vue=DERRIERE),
        S("Cintrer la porte",
          ("Découpez deux couches de 5 mm. Protégez les montants et les anneaux avec un sac en plastique ouvert.",
           "Collez les deux couches l’une sur l’autre et sanglez-les contre les montants : elles y prennent leur arrondi.",
           "Après 24 heures, ôtez la porte et mettez-la de côté."),
          pieces=("Porte arrière",), fournitures=((COLLE, "entre les deux couches"),),
          cotes=lambda s: mesures.porte(s)[:1], ensemble=PORTE, vue=DERRIERE),
        S("Placer les deux anneaux du haut",
          ("Calez l’anneau porteur, celui au trou le plus étroit, avec des chutes de bois coupées à la cote.",
           "Faites de même pour l’anneau du haut. Son trou de 6 mm, dans l’épaisseur, va à l’arrière : c’est la place du verrou.",
           "Vérifiez que les quatre anneaux sont bien l’un au-dessus de l’autre. La peau les tiendra."),
          pieces=("Anneau porteur", "Anneau du haut"), cotes=mesures.anneaux, vue=DERRIERE),
        S("Coller la peau",
          ("Essayez d’abord les deux couches de 5 mm à sec, la jointure à l’arrière. Les trous du bouton et du voyant vont devant.",
           "Encollez les anneaux et les montants, enroulez la première couche, puis sanglez. Après la prise, collez la seconde.",
           "Travaillez à deux et préparez tout : la colle n’attend pas plus de 10 minutes.",
           "Percez, puis vissez à travers les anneaux, à l’arrière seulement. Devant, la peau est seulement collée.",
           "Ôtez les cales quand la colle a pris."),
          pieces=("Peau du corps", "Vis des anneaux"), fournitures=((COLLE, "sur les anneaux, puis entre les deux couches"),),
          cotes=mesures.peau, vue=DERRIERE),
    ), TOUT),
    Etape("Assembler la caisse de l’eau", EAU, (
        S("Coller et visser la caisse",
          ("Mesurez d’abord le robinet de votre bidon : ses cotes sont estimées sur des photos.",
           "Collez les côtés contre le panneau de devant, celui qui sera face au pied. Glissez le plancher et les deux frontons entre eux.",
           "Percez, puis vissez par le devant et par les côtés, têtes au ras du bois : la peinture les couvrira."),
          pieces=("Caisse de l’eau",), joint=CAISSE, fournitures=((COLLE, "sur les bords du plancher, des côtés et des frontons"),),
          cotes=mesures.caisse, vue=DERRIERE),
        S("Fixer les cales du bidon",
          ("La cale creusée va à droite : elle recevra le capteur. Sa rainure, vers le haut, guidera le fil.",
           "Collez les cales contre les côtés, sur le plancher, puis vissez par l’extérieur."),
          pieces=("Cale du bidon",), joint=CALES, fournitures=((COLLE, "derrière les cales"),), cotes=mesures.cales,
          vue=(-1, 1.5, 2.6)),
        S("Coller le couvercle de l’eau",
          ("Retournez le dessus. Collez la languette au milieu du bord arrière, debout, puis les deux tasseaux.",
           "Serrez sans visser : les panneaux sont minces et le dessus reste visible."),
          pieces=("Couvercle de l’eau",), fournitures=((COLLE, "sous la languette et les deux tasseaux"),),
          cotes=mesures.couvercle_eau, ensemble=COUVERCLE_EAU, vue=BAS_ARRIERE),
    ), TOUT),
    Etape("Poncer, peindre et vernir", CORPS, (
        S("Poncer",
          ("Attendez la prise complète de la colle, puis poncez le corps, la porte, la caisse, la trappe et la plinthe.",
           "Poncez aussi le plateau, le couvercle rond et celui de l’eau, dans le sens du bois. Arrondissez un peu les bords.",
           "Ôtez toute la poussière."),
          fournitures=((ABRASIF, "grain 120, puis sans appuyer entre deux couches"),),
          montre=("Pied", "Cône fixe", "Peau du corps")),
        S("Peindre",
          ("Peignez en blanc cassé le corps, le pied, le cône, la porte, la caisse, la trappe et la plinthe. Deux couches.",
           "Ne peignez ni le dessous du pied ni celui de la caisse : la colle du socle tient sur du bois nu.",
           "Laissez libres les trous, les creux des aimants et la fente de la porte.",
           "Demandez au vendeur si cette peinture veut une sous-couche sur du bois brut : sa fiche ne le dit pas."),
          fournitures=((PEINTURE, "sur le corps et la caisse de l’eau"),), montre=("Pied", "Cône fixe", "Peau du corps")),
        S("Vernir",
          ("Vernissez le plateau, le couvercle rond et celui de l’eau, dessus, dessous et sur les bords.",
           "Laissez nue, sur le plateau, la place du pied et de la caisse : tracez-les d’après les cotes de l’étape suivante.",
           "Le couvercle rond a un creux dessous, pour le capteur : n’y laissez pas de vernis."),
          pieces=("Plateau du socle",), fournitures=((VERNIS, "sur les trois pièces en bois clair"),), cotes=mesures.plateau,
          ensemble=MEUBLE, vue=DESSUS),
    ), TOUT),
    Etape("Assembler le meuble", MEUBLE, (
        S("Fixer le corps sur le plateau",
          ("À deux, couchez le corps sur une couverture. L’image montre le dessous du plateau.",
           "Collez le pied à sa place. Le trou du plateau tombe dans le pied, à droite.",
           "Percez à travers le plateau, puis vissez par-dessous : ces longues vis tiennent tout le corps."),
          reunit=CORPS, joint=PIED_SOCLE, fournitures=((COLLE, "sous le pied"),), cotes=mesures.pied_socle, vue=DESSOUS),
        S("Fixer la caisse de l’eau",
          ("Collez la caisse derrière le pied, sa fente vers l’arrière du socle.",
           "Percez à travers le plateau, puis vissez par-dessous."),
          reunit=EAU, joint=CAISSE_SOCLE, fournitures=((COLLE, "sous la caisse"),), cotes=mesures.caisse_socle, vue=DERRIERE),
        S("Passer le câble 18 V",
          ("Entrez la petite fiche par le trou du plateau, puis montez-la dans le pied et par le trou de l’étagère.",
           "Couchez le câble dans sa rainure, sous le plateau, et tenez-le avec les trois brides. Ne le pincez pas.",
           "Le reste du câble sort à l’arrière."),
          pieces=("Câble 18 V", "Bride du câble"), cotes=mesures.cable, vue=BAS_ARRIERE,
          cables=("Le câble 18 V entre à l’arrière, au ras du sol, passe sous le plateau et monte dans le pied jusqu’à la carte.",
                  "Laissez sa fiche libre : elle ne se branche pas encore.")),
        S("Visser les patins",
          ("Vissez les treize patins sous le plateau. Aucun ne doit couvrir la rainure du câble.",
           "À deux, remettez le meuble debout."),
          pieces=("Patin",), cotes=mesures.patins, vue=DESSOUS),
    ), TOUT),
    Etape("Loger la carte et la batterie", MEUBLE, (
        S("Visser la carte",
          ("Touchez un objet en métal relié à la terre avant de prendre la carte, et tenez-la par les bords.",
           "Présentez la carte debout contre la cloison, sa prise USB vers l’arrière. Glissez une entretoise derrière chaque trou.",
           "Vissez doucement dans la cloison."),
          pieces=("Carte", "Entretoises de la carte", "Vis de la carte"), cotes=mesures.carte, vue=(1.3, 2, 1), zoom=60,
          cables=("La carte reste débranchée. Tous les câbles du meuble arriveront ici, dans le haut du pied.",)),
        S("Glisser la batterie",
          ("Posez la batterie sur l’étagère, à gauche de la cloison, ses cosses vers le haut et vers vous.",
           "Laissez les capuchons de ses cosses : deux cosses reliées par un outil en métal font un court-circuit."),
          pieces=("Batterie",), cotes=mesures.batterie, vue=GAUCHE_ARRIERE, zoom=80,
          cables=("Le câble de la batterie et sa sonde resteront dans ce compartiment. Ne les branchez pas encore.",)),
        S("Fermer la trappe",
          ("Collez les aimants dans leurs creux, sur le pied et sur la trappe. Vérifiez avant : chaque paire doit s’attirer.",
           "Montez le loquet dans son trou, sa came à l’intérieur.",
           "Posez la trappe et tournez le loquet d’un quart de tour. Elle se rouvrira pour le branchement."),
          pieces=("Trappe", "Aimants de la trappe", "Loquet de la trappe"), 
          fournitures=((EPOXY, "sur les aimants ; son temps de prise est sur l’emballage"),), cotes=mesures.trappe, vue=DERRIERE, zoom=90),
    ), TOUT),
    Etape("Poser le bloc de dosage dans le corps", MEUBLE, (
        S("Monter le bouton et le voyant",
          ("Entrez le bouton par devant et serrez son écrou de l’intérieur, par le haut du corps.",
           "Poussez le voyant dans son trou, au-dessus."),
          pieces=("Bouton", "Voyant"), cotes=mesures.facade, zoom=400,
          cables=("Les fils du bouton et du voyant descendent contre l’intérieur de la peau, puis vers l’arrière.",)),
        S("Descendre le bloc",
          ("Reprenez le bloc de dosage, tel que vous l’avez monté. Ôtez seulement son bec, d’un quart de tour des trois taquets.",
           "À deux, descendez le bloc par le haut du corps, le petit moteur du bec vers l’avant. Les câbles suivent.",
           "Centrez la platine, percez, puis vissez-la sur le fond : devant par le haut, derrière par la porte.",
           "L’image est dessinée sans la peau, pour voir dedans. Elle montre le bec déjà remis."),
          reunit=CHASSIS, joint=BLOC_FOND, cotes=mesures.bloc_pose, vue=DERRIERE, masque=("Peau du corps",),
          cables=("Les six câbles du bloc descendent par le petit trou du fond, derrière la platine, jusqu’à la carte.",)),
        S("Remettre le bec",
          ("Passez sous le cône, par devant. Tournez le bec vers l’avant et montez sa couronne par le grand trou du fond.",
           "Une dent entre dans un creux du pignon. Refermez les trois taquets d’un quart de tour.",
           "L’image est dessinée sans le socle ni le cône, pour voir dessous."),
          montre=("Bec", "Taquet du bec"), cotes=mesures.bec_pose, vue=DESSOUS,
          masque=("Plateau du socle", "Patin", "Câble 18 V", "Bride du câble", "Cône fixe", "Caisse de l’eau", "Cale du bidon")),
    ), TOUT),
    Etape("Accrocher la porte", PORTE, (
        S("Équiper la porte",
          ("Collez les deux ergots, enfoncés de 10 mm, dans le bas de la porte.",
           "Collez quatre aimants dans la porte et quatre dans les montants. Vérifiez avant : chaque paire doit s’attirer.",
           "Montez le loquet dans son trou, sa came à l’intérieur."),
          pieces=("Ergots de la porte", "Aimants de la porte", "Loquet de la porte"),
          fournitures=((EPOXY, "sur les ergots et les aimants"),), cotes=lambda s: mesures.porte(s)[1:],
          vue=DERRIERE),
        S("Poser la porte",
          ("Penchez la porte vers vous, entrez ses ergots dans les deux trous du bas, puis redressez-la contre les aimants.",
           "Tournez le loquet d’un quart de tour. La porte doit s’ouvrir et se fermer sans frotter."),
          reunit=PORTE, cotes=lambda s: mesures.porte(s)[:1], ensemble=MEUBLE, vue=DERRIERE),
    ), TOUT),
    Etape("Poser le réservoir et le couvercle", MEUBLE, (
        S("Poser le joint",
          (f"Découpez le joint dans la feuille de caoutchouc, d’après la planche {numero_planche('Joint du réservoir')} des plans.",
           "Posez-le à plat sur l’anneau porteur, par le haut. Ne le collez pas : il se lave avec le réservoir.",
           "L’image est dessinée sans la peau, pour voir dedans."),
          pieces=("Joint du réservoir",), cotes=mesures.joint, vue=DESSUS, masque=("Peau du corps", "Porte arrière"), zoom=80),
        S("Descendre le réservoir",
          ("Lavez la cuve, puis descendez-la par ses deux anses, une de chaque côté, jusqu’à ce qu’elle repose sur le joint.",
           "Elle ne doit pas toucher le doseur, en dessous. Regardez par la porte arrière.",
           "Posez son couvercle en inox. N’y versez rien encore.",
           "L’image est dessinée sans la peau, pour voir dedans."),
          pieces=("Réservoir", "Couvercle du réservoir"), cotes=mesures.reservoir,
          masque=("Peau du corps", "Porte arrière")),
        S("Équiper le couvercle rond",
          ("L’image montre le dessous du couvercle.",
           "Collez les trois pions dans leurs trous, tête en bas.",
           "Vissez le capteur de niveau dans son creux, au milieu, sa face sensible vers le bas. Ne serrez pas fort : ce sont de "
           "très petites vis."),
          pieces=("Couvercle", "Pions du couvercle", "Capteur de niveau", "Vis du capteur de niveau"),
          fournitures=((EPOXY, "dans les trous des pions"),), cotes=mesures.couvercle,
          ensemble=COUVERCLE, vue=DESSOUS,
          cables=("Le câble du capteur de niveau descend le long de la peau, par le petit trou de l’anneau porteur, puis vers "
                  "l’arrière. Laissez du mou pour ôter le couvercle.",)),
        S("Verrouiller le couvercle",
          ("Montez le verrou à l’arrière, dans le trou de l’anneau du haut.",
           "Posez le couvercle, les têtes des pions dans les trous larges. Tirez le verrou et tournez le couvercle de quelques degrés.",
           "Lâchez le verrou : le couvercle ne doit plus ni tourner ni se soulever."),
          pieces=("Verrou du couvercle",), reunit=COUVERCLE, cotes=mesures.fermer, vue=DERRIERE, zoom=100),
    ), TOUT),
    Etape("Équiper le compartiment d’eau", MEUBLE, (
        S("Placer le capteur du bidon",
          ("Glissez la mousse, puis le capteur dans le creux de la cale de droite. La mousse le pousse contre le bidon.",
           "Couchez son fil dans la rainure, vers le haut."),
          pieces=("Capteur du bidon", "Mousse du capteur"), cotes=mesures.capteur_eau, vue=(-1.6, 1, 2.2), zoom=170,
          cables=("Le fil du capteur du bidon passe par le petit trou en haut de la caisse, entre dans le pied sous l’étagère, puis "
                  "monte jusqu’à la carte avec le câble 18 V.",)),
    ), TOUT),
    Etape("Mettre en place", MEUBLE, (
        S("Choisir la place et tourner l’arrière",
          ("À l’intérieur, au sec, sur un sol plat, à 2 m au plus d’une prise.",
           "Tournez l’arrière vers un mur, à environ 80 cm : la place pour boire, remplir l’eau et ouvrir la porte et la trappe.",
           "Laissez le devant et les côtés libres : les animaux y mangent.",
           "Vérifiez l’aplomb avec le niveau, dans les deux sens."),
          montre=("Plateau du socle",), cotes=mesures.place, vue=DERRIERE),
        S("Glisser le lest",
          ("Le lest se pose ici, en dernier : après, le meuble se déplace mal.",
           "Glissez les deux plaques sous le plancher de la caisse, par l’arrière, l’une sur l’autre, jusqu’au fond.",
           "Elles pèsent 5 kg chacune : gardez les doigts dessus, pas dessous."),
          pieces=("Lest",), cotes=mesures.lest, vue=(0.6, 2, 0.25), zoom=120),
        S("Poser la plinthe",
          ("Posez la plinthe debout devant le lest, entre les côtés de la caisse. Elle n’est pas fixée.",
           "Posez-la avant le bidon : son robinet l’empêcherait de passer.",),
          pieces=("Plinthe",), cotes=mesures.plinthe, vue=DERRIERE, zoom=120),
        S("Poser le bidon",
          ("Vissez le robinet sur le bidon, fermé, et lavez-les.",
           "Descendez le bidon vide, couché, entre les deux cales, le robinet à l’arrière, dans la fente.",
           "Il doit coulisser de 3 cm vers le pied : c’est ainsi que se retire la gamelle d’eau."),
          pieces=("Bidon d’eau", "Robinet du bidon"), cotes=mesures.bidon, vue=DERRIERE, zoom=120),
        S("Fermer le couvercle de l’eau",
          ("Posez le couvercle, sa languette au-dessus du robinet et ses deux tasseaux à l’intérieur.",
           "Pour l’ôter, soulevez-le de 2 cm, puis tirez-le vers vous."),
          reunit=COUVERCLE_EAU, cotes=mesures.poser_couvercle_eau, vue=DERRIERE, zoom=100),
        S("Poser les gamelles",
          ("Posez les six gamelles de croquettes au plus près du pied : plus loin, des croquettes tomberaient à côté.",
           "Poussez le bidon vers le pied, posez la gamelle d’eau, puis ramenez le bidon. Son robinet entre dans la gamelle."),
          pieces=("Gamelle", "Gamelle d’eau"), cotes=mesures.gamelles, vue=(1, 2, 2.4)),
        S("Protéger le câble au sol",
          ("Coupez le passe-câble à la longueur entre le meuble et le mur, 2 m au plus. Vérifiez qu’il est fendu : sinon la fiche "
           "n’y passe pas.",
           "Couchez le câble dans le passe-câble, à plat, sans boucle : on ne trébuche pas et un animal ne le mord pas.",
           "Laissez contre le mur la jonction avec le bloc secteur : elle est trop grosse pour le passe-câble. Aucun 230 V n’approche du "
           "meuble.",
           "Ne branchez pas encore le bloc secteur."),
          montre=("Câble 18 V",), fournitures=((PASSE_CABLE, "du meuble au mur"),), cotes=mesures.sortie_cable, vue=BAS_ARRIERE,
          cables=("Au sol, le câble 18 V va droit de l’arrière du meuble au mur, sous le passe-câble.",)),
        S("Vérifier, et s’arrêter là",
          ("Poussez le haut du corps à la main : le meuble ne doit ni basculer ni grincer.",
           "Ouvrez et refermez la porte, la trappe, le couvercle rond et celui de l’eau.",
           "Retirez et reposez chaque gamelle.",
           "Ne branchez rien et ne versez ni croquettes ni eau : le branchement aura sa propre notice."),
          montre=("Porte arrière", "Trappe", "Couvercle", "Couvercle de l’eau"), vue=DERRIERE),
    ), TOUT),
]


# --- Les étapes sur le modèle -------------------------------------------------------------------------


@dataclass(frozen=True)
class Posee:
    """Une sous-étape sur le modèle : ce qu’elle pose, et ce que montre son image."""

    numero: int
    sous: int
    etape: Etape
    sous_etape: SousEtape
    nouvelles: tuple[Piece, ...]  # vis comprises
    reunies: tuple[Piece, ...]
    en_valeur: tuple[Piece, ...]
    deja_posees: tuple[Piece, ...]
    autres: tuple[Piece, ...]  # montées à part : la vignette
    fixations: tuple[tuple[str, Fixation], ...]
    cotes: tuple[Cote, ...]

    @property
    def vue(self) -> Vecteur:
        return self.sous_etape.vue

    @property
    def apercu(self) -> bool:
        return self.sous_etape.apercu


def _apporte_tout(modele: Modele, partie: str) -> tuple[Piece, ...]:
    return tuple(modele.groupe(dosage.GROUPE)) if partie == BLOC else modele.pieces


def poser(modele: Modele, etapes: list[Etape] | None = None) -> list[Posee]:
    """Les sous-étapes dans l’ordre. Refuse une pièce posée deux fois ou inconnue, et une
    pièce ou une vis à bois jamais posée."""
    restantes: dict[str, list[Piece]] = {}
    for p in modele.pieces:
        restantes.setdefault(p.designation, []).append(p)
    vis: dict[str, list[tuple[str, Fixation]]] = {}
    for j in joints(modele.parametres):
        vis.setdefault(j.assemblage, []).extend((j.reference, f) for f in j.places)
    scene = Scene(modele)
    ensembles: dict[str, list[Piece]] = {}
    commences: dict[str, str] = {}  # la partie où chaque ensemble se monte
    posees = []
    for numero, etape in enumerate(ETAPES if etapes is None else etapes, 1):
        for sous, se in enumerate(etape.sous_etapes, 1):
            cotes = tuple(se.cotes(scene)) if se.cotes else ()
            if se.apercu:
                posees.append(Posee(numero, sous, etape, se, (), (), _apporte_tout(modele, etape.partie), (), (), (), cotes))
                continue
            inconnues = [n for n in se.pieces if n not in restantes]
            if inconnues:
                raise ValueError(f"étape {numero}.{sous} : {', '.join(inconnues)}, déjà posée ou absente du modèle")
            if se.joint and se.joint not in vis:
                raise ValueError(f"étape {numero}.{sous} : {se.joint}, déjà vissé ou absent de assemblage.py")
            nouvelles = [p for n in se.pieces for p in restantes.pop(n)]
            nom = se.ensemble or etape.ensemble
            reunies = ensembles.pop(se.reunit) if se.reunit else []
            deja = ensembles.setdefault(nom, [])
            commences.setdefault(nom, etape.partie)
            montrees = [p for p in deja if p.designation in se.montre]
            posees.append(Posee(
                numero, sous, etape, se, tuple(nouvelles), tuple(reunies),
                tuple(p for p in [*nouvelles, *reunies, *montrees] if p not in nouvelles or not _est_visserie(p)),
                tuple(p for p in deja if p not in montrees),
                tuple(p for e, pieces in ensembles.items() if e != nom and commences[e] == etape.partie for p in pieces),
                (*(x for p in nouvelles for x in emplacements(p)), *(vis.pop(se.joint) if se.joint else ())), cotes))
            deja += [*reunies, *nouvelles]
    if restantes:
        raise PieceOubliee(f"posées par aucune étape : {', '.join(restantes)} (notice.ETAPES)")
    if vis:
        raise VisOubliee(f"vis à bois posées par aucune étape : {', '.join(vis)} (notice.ETAPES)")
    return posees


# --- Ce qui se publie ------------------------------------------------------------------------------------


def nom_image(x: Posee) -> str:
    return f"notice-{x.numero:02}-{x.sous}.svg"


def _pieces(x: Posee, chiffrage: Chiffrage) -> list[dict]:
    par_nom: dict[str, list[Piece]] = {}
    for p in x.nouvelles:
        if not _est_visserie(p):
            par_nom.setdefault(p.designation, []).append(p)
    return [{"designation": nom, "section": re.sub(r"(?<=\d)\.(?=\d)", ",", pieces[0].section),
             "quantite": sum(len(p.forme.Solids) if nom in EN_PLUSIEURS else nombre_de(p) for p in pieces),
             "du_bloc": pieces[0].groupe == dosage.GROUPE,
             "references": [l.reference for l in chiffrage.lignes if nom in l.pieces]}
            for nom, pieces in par_nom.items()]


def _visserie(x: Posee, articles: dict[str, str]) -> list[dict]:
    nombres: dict[str, int] = {}
    for reference, _ in x.fixations:
        nombres[reference] = nombres.get(reference, 0) + 1
    return [{"reference": r, "article": articles[r], "quantite": n} for r, n in nombres.items()]


def _reprend(numero: int, posees: list[Posee]) -> list[int]:
    """Les étapes où l’on a monté à part ce que celle-ci apporte."""
    noms = {p.nom for x in posees if x.numero == numero for p in x.reunies}
    return sorted({x.numero for x in posees if x.numero < numero and noms & {p.nom for p in x.nouvelles}})


def notice(modele: Modele, chiffrage: Chiffrage, posees: list[Posee] | None = None) -> dict:
    """Ce que lisent la page et le PDF. `chiffrage` : la liste d’achat complète."""
    posees = poser(modele) if posees is None else posees
    articles = {l.reference: l.article for l in chiffrage.lignes}
    etapes: dict[int, dict] = {}
    for x in posees:
        etape = etapes.setdefault(x.numero, {"numero": x.numero, "titre": x.etape.titre, "partie": x.etape.partie,
                                             "reprend": _reprend(x.numero, posees), "sous_etapes": []})
        etape["sous_etapes"].append({
            "numero": x.sous, "titre": x.sous_etape.titre, "image": nom_image(x),
            "consignes": list(x.sous_etape.consignes), "cables": list(x.sous_etape.cables),
            "cotes": [c.ligne for c in x.cotes], "pieces": _pieces(x, chiffrage), "visserie": _visserie(x, articles),
            "fournitures": [{"reference": r, "article": articles[r], "usage": usage,
                             "sechage": SECHAGES[r].texte if r in SECHAGES else "",
                             "lien_sechage": SECHAGES[r].lien if r in SECHAGES else ""}
                            for r, usage in x.sous_etape.fournitures]})
    return {"titre": "Monter le distributeur", "etapes": list(etapes.values())}


def json_notice(contenu: dict) -> str:
    return json.dumps(contenu, ensure_ascii=False, indent=1) + "\n"
