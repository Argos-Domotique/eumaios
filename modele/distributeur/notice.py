"""La notice de montage : des étapes dans l’ordre, chacune en sous-étapes, avec les pièces,
la visserie, les cotes et les câbles de chacune. Portée de thyra (modele/porte/notice.py).

ETAPES dit l’ordre ; le reste vient du modèle et de la liste d’achat. Elle ne couvre encore
que le bloc de dosage : une de ses pièces, ou une de ses vis, qu’aucune étape ne pose est
refusée. Une étape se monte dans un ensemble : le châssis, ou ce qu’on prépare à part sur
l’établi, puis qu’une sous-étape y apporte (`reunit`).

Gauche et droite se lisent vues de devant, le côté du moteur du bec, comme dans le modèle.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass

from distributeur import dosage
from distributeur.chiffrage import ARTICLES, Chiffrage
from distributeur.corps import passage_cables
from distributeur.dessin import mm
from distributeur.fabrication import EN_PLUSIEURS
from distributeur.modele import Modele
from distributeur.piece import Fixation, Piece
from parametres import Parametres

Point = tuple[float, float, float]
Vecteur = tuple[float, float, float]

# D’où l’on regarde, depuis le bloc.
DEVANT, DERRIERE, DESSOUS = (1, -2, 1.2), (1, 2, 1.2), (1, -2, -1.4)
GAUCHE, DROITE = (-1.6, -1.6, 1.2), (1.7, -1.6, 0.8)
CHASSIS, PESEE, DOSEUR = "châssis", "pesée", "doseur"

VIS_BOIS, COLLE, PEINTURE, ABRASIF = "VIS-BOIS-3,5x25", "COLLE-BOIS", "PEINTURE", "ABRASIF"
JOUES_TABLETTE, JOUES_PLATINE = "tablette", "platine"


class PieceOubliee(ValueError):
    """Une pièce ou une vis du bloc n’est posée par aucune étape."""


@dataclass(frozen=True)
class Cote:
    """Une distance entre deux points du modèle : la ligne de l’image et sa phrase, où
    « # » est la distance."""

    objet: str
    phrase: str
    de: Point
    a: Point

    @property
    def ligne(self) -> str:
        distance = sum((x - y) ** 2 for x, y in zip(self.de, self.a)) ** 0.5
        return f"{self.objet} : {self.phrase.replace('#', f'{mm(distance)} mm')}"


@dataclass(frozen=True)
class SousEtape:
    titre: str
    consignes: tuple[str, ...]
    pieces: tuple[str, ...] = ()  # désignations, vis comprises
    chassis: str = ""  # les vis du bois qu’elle pose (vis_du_chassis)
    fournitures: tuple[tuple[str, str], ...] = ()  # (référence, usage)
    cotes: Callable[[_Scene], list[Cote]] | None = None
    cables: tuple[str, ...] = ()  # où ils passent, pas comment ils se branchent
    reunit: str = ""  # l’ensemble monté à part qu’elle apporte
    montre: tuple[str, ...] = ()  # déjà posées, mises en valeur
    vue: Vecteur = DEVANT
    ensemble: str = ""  # celui de l’étape si vide
    apercu: bool = False  # le bloc fini
    zoom: float = 0  # mm gardés autour de ce qu’elle pose ; 0 : toute la scène


@dataclass(frozen=True)
class Etape:
    titre: str
    ensemble: str
    sous_etapes: tuple[SousEtape, ...]


class _Scene:
    """Le modèle, vu par les cotes."""

    def __init__(self, modele: Modele):
        self.modele, self.p, self.d = modele, modele.parametres, modele.parametres.dosage
        self.dessus, self.dessous = dosage.dessus_platine(self.p), dosage.dessus_fond(self.p)

    def boite(self, designation: str):
        return self.modele.piece(f"{designation} 1").forme.BoundBox

    def vis(self, designation: str) -> list[Point]:
        return [f.point for f in self.modele.piece(f"{designation} 1").fixations]


# --- La visserie ------------------------------------------------------------------------------


def vis_du_chassis(p: Parametres) -> dict[tuple[str, ...], list[Fixation]]:
    """Les vis à bois du châssis, par pièces assemblées. Le modèle ne les dessine pas : elles
    se percent au montage, à travers la première pièce, dans le chant de l’autre."""
    d, long_ = p.dosage, 25.0
    z = d.doseur_axe - d.carter_coupe - d.tablette_epaisseur / 2
    milieu, dessous = d.joue_epaisseur / 2, dosage.dessus_fond(p)
    places = {}
    for joue, face, sens in (("Joue gauche", -d.joue_gauche, 1.0), ("Joue droite", d.joue_droite, -1.0)):
        dehors, axe = face - sens * d.joue_epaisseur, face - sens * milieu
        places[joue, "Tablette du doseur"] = [
            Fixation((dehors, y, z), (sens, 0.0, 0.0), long_) for y in (-55.0, -15.0, 25.0, 65.0)]
        places["Platine", joue] = [
            Fixation((axe, y, dessous), (0.0, 0.0, 1.0), long_) for y in (-75.0, -55.0, 92.0, 108.0)]
    return places


def emplacements(piece: Piece) -> list[tuple[str, Fixation]]:
    """Chaque article d’une pièce faite de vis : la vis à sa tête, l’écrou à sa pointe."""
    sortie = []
    for regle in ARTICLES.get(piece.designation, ()):
        for f in piece.fixations:
            if regle.reference.startswith("ECROU"):
                bout = tuple(x + s * f.longueur for x, s in zip(f.point, f.sens))
                f = Fixation(bout, tuple(-s for s in f.sens), f.longueur)
            sortie.append((regle.reference, f))
    return sortie


def _est_visserie(piece: Piece) -> bool:
    return bool(piece.fixations)


# --- Les cotes de pose ----------------------------------------------------------------------------


def _c_bloc(s: _Scene) -> list[Cote]:
    bas, haut, r = s.boite("Bec").ZMin, s.boite("Carter du doseur").ZMax, s.d.platine_rayon
    return [Cote("Hauteur du bloc", "# du bout du bec au haut de la trémie", (r, 0, bas), (r, 0, haut)),
            Cote("Largeur", "#, celle de la platine ronde", (-r, 0, s.dessous), (r, 0, s.dessous))]


def _c_butee(s: _Scene) -> list[Cote]:
    t, b = s.boite("Tablette du doseur"), s.boite("Butée du doseur")
    z, y = t.ZMax, b.Center.y
    return [
        Cote("Butée", "à # du bord avant de la tablette", (b.XMax - 10, t.YMin, z), (b.XMax - 10, b.YMin, z)),
        Cote("Butée", "son bout gauche à # du bord gauche de la tablette", (t.XMin, y, z), (b.XMin, y, z)),
        Cote("Butée", "son bout droit à # du bord droit", (b.XMax, y, z), (t.XMax, y, z))]


def _c_tablette(s: _Scene) -> list[Cote]:
    t, j = s.boite("Tablette du doseur"), s.boite("Joue droite")
    x = j.XMax
    vis = sorted(vis_du_chassis(s.p)["Joue droite", "Tablette du doseur"], key=lambda f: f.point[1])
    y0, y1, z = vis[0].point[1], vis[1].point[1], vis[0].point[2]
    return [
        Cote("Tablette", "son dessus à # du bas des joues", (x, j.YMax, j.ZMin), (x, j.YMax, t.ZMax)),
        Cote("Tablette", "son bord avant à # du bord avant des joues", (x, j.YMin, t.ZMax), (x, t.YMin, t.ZMax)),
        Cote("Première vis", "à # du bord avant des joues, au milieu de l’épaisseur de la tablette",
             (x, j.YMin, z), (x, y0, z)),
        Cote("Vis suivantes", "tous les #, quatre par joue", (x, y0, z), (x, y1, z))]


def _c_joues(s: _Scene) -> list[Cote]:
    g, d, z = s.boite("Joue gauche"), s.boite("Joue droite"), s.dessous
    vis = sorted(f.point for f in vis_du_chassis(s.p)["Platine", "Joue droite"])
    devant, derriere = vis[:2], vis[2:]
    x = vis[0][0]
    return [
        Cote("Platine", "# de diamètre", (-s.d.platine_rayon, 0, z), (s.d.platine_rayon, 0, z)),
        Cote("Joue gauche", "sa face intérieure à # du centre de la platine", (0, g.YMax, z), (g.XMax, g.YMax, z)),
        Cote("Joue droite", "sa face intérieure à # du centre", (0, g.YMax - 12, z), (d.XMin, g.YMax - 12, z)),
        Cote("Joues", "leur bord avant à # devant le centre", (d.XMax, 0, z), (d.XMax, d.YMin, z)),
        Cote("Vis de devant", "à # l’une de l’autre, au milieu de chaque pied", devant[0], devant[1]),
        Cote("Vis de derrière", "à # l’une de l’autre", (x, derriere[0][1], z), (x, derriere[1][1], z))]


def _c_support(s: _Scene) -> list[Cote]:
    b, t = s.boite("Support de la pesée"), s.d.tole
    y, z = b.YMax, b.ZMin + dosage.TRAVERSE
    droit = dosage.BERCEAU_X
    return [
        Cote("Berceau gauche", "au ras du bout gauche de la traverse ; # entre les deux berceaux",
             (-droit, y, z + 20), (droit, y, z + 20)),
        Cote("Plaque du moteur", "au ras du bout droit ; # entre elle et le berceau droit",
             (droit + t, y, z + 35), (b.XMax - t, y, z + 35))]


def _c_loquets(s: _Scene) -> list[Cote]:
    t = s.boite("Tablette du doseur")
    (xa, ya, z), (xg, yg, _) = s.vis("Vis du loquet arrière du doseur")[0], s.vis("Vis du loquet gauche du doseur")[0]
    return [
        Cote("Vis du loquet arrière", "à # du bord arrière de la tablette", (xa, t.YMax, z), (xa, ya, z)),
        Cote("Vis du loquet arrière", "à # de la joue droite", (t.XMax, ya, z), (xa, ya, z)),
        Cote("Vis du loquet gauche", "à # de la joue gauche", (t.XMin, yg, z), (xg, yg, z)),
        Cote("Vis du loquet gauche", "à # du bord avant de la tablette", (xg, t.YMin, z), (xg, yg, z))]


def _c_moteur_bascule(s: _Scene) -> list[Cote]:
    b, y = s.boite("Support de la pesée"), s.boite("Moteur de bascule").YMin
    pose = b.ZMin + dosage.TRAVERSE
    a, *_, c = sorted(s.vis("Vis du moteur de bascule"))
    return [
        Cote("Axe du moteur", "à # au-dessus de la traverse", (b.XMax, 0, pose), (b.XMax, 0, s.d.pesee_axe)),
        Cote("Vis", "deux devant, deux derrière, à # d’entraxe", a, (c[0], c[1], a[2])),
        Cote("Moteur", "son bout avant à # du bord avant de la plaque", (b.XMax, b.YMin, s.d.pesee_axe - 14),
             (b.XMax, y, s.d.pesee_axe - 14))]


def _c_palonnier(s: _Scene) -> list[Cote]:
    b, m = s.boite("Palonnier de bascule"), s.boite("Moteur de bascule")
    return [
        Cote("Palonnier", "enfoncé de # sur l’axe du moteur", (m.XMin, 0, b.ZMax), (b.XMax, 0, b.ZMax)),
        Cote("Languette", "debout ; son centre à # au-dessus de la traverse",
             (b.XMin, 0, s.boite("Support de la pesée").ZMin + dosage.TRAVERSE), (b.XMin, 0, s.d.pesee_axe))]


def _c_contact_bascule(s: _Scene) -> list[Cote]:
    c, b = s.boite("Contact de bascule"), s.boite("Support de la pesée")
    x, avant = c.XMin, -14.0  # le bord avant des berceaux
    devant, derriere = sorted(s.vis("Vis du contact de bascule"), key=lambda q: q[1])
    return [
        Cote("Contact", "son bord avant à # du bord avant du berceau", (x, avant, c.ZMax), (x, c.YMin, c.ZMax)),
        Cote("Contact", "son dessus à # sous l’axe de bascule", (x, 0, s.d.pesee_axe), (x, 0, c.ZMax)),
        Cote("Vis", "en diagonale, à # l’une de l’autre", (x, *devant[1:]), (x, *derriere[1:]))]


def _c_capteur(s: _Scene) -> list[Cote]:
    c, b, h = s.boite("Capteur de poids"), s.boite("Support de la pesée"), s.boite("Cale haute du capteur")
    vis, y = sorted(s.vis("Vis haute du capteur")), b.YMax
    return [
        Cote("Capteur", "son bout gauche à # du bout gauche de la traverse", (b.XMin, y, c.ZMax), (c.XMin, y, c.ZMax)),
        Cote("Cale haute", "au ras du bout droit du capteur ; longue de #", (h.XMin, y, h.ZMin), (h.XMax, y, h.ZMin)),
        Cote("Vis", "à # l’une de l’autre", vis[0], vis[1])]


def _c_pose_pesee(s: _Scene) -> list[Cote]:
    (x1, y, _), (x2, _, _) = sorted(s.vis("Vis basse du capteur"))
    z = s.dessus
    return [
        Cote("Vis", "à # derrière le centre de la platine", (x2, 0, z), (x2, y, z)),
        Cote("Vis de droite", "à # à gauche du centre", (0, y, z), (x2, y, z)),
        Cote("Vis de gauche", "à # de l’autre", (x2, y, z), (x1, y, z))]


def _c_entonnoir(s: _Scene) -> list[Cote]:
    b, d = s.boite("Entonnoir du bec"), s.d
    x = d.entonnoir_demi_largeur
    return [
        Cote("Paroi la plus haute", "devant ; # au-dessus de la platine", (x, -d.entonnoir_avant, s.dessus),
             (x, -d.entonnoir_avant, b.ZMax)),
        Cote("Col", "# dans le trou de la platine", (0, 0, s.dessus), (0, 0, b.ZMin))]


def _c_bac(s: _Scene) -> list[Cote]:
    b = s.boite("Bac de la pesée")
    return [Cote("Bac", "en place, son fond est à # au-dessus de la platine", (0, b.YMax, s.dessus), (0, b.YMax, b.ZMin)),
            Cote("Bac", "à lever de # pour l’ôter de ses berceaux", (0, 0, b.ZMax), (0, 0, b.ZMax + s.d.bac_levee))]


def _c_moteur_doseur(s: _Scene) -> list[Cote]:
    m, t, j = s.boite("Moteur du doseur"), s.boite("Tablette du doseur"), s.boite("Joue droite")
    vis = sorted(s.vis("Vis du moteur du doseur"), key=lambda q: q[1])
    x = m.XMax
    return [
        Cote("Axe du moteur", "à # au-dessus de la tablette", (j.XMax, 0, t.ZMax), (j.XMax, 0, s.d.doseur_axe)),
        Cote("Vis", "les deux du haut à # l’une de l’autre", vis[0], vis[-1]),
        Cote("Moteur", "dépasse de # à droite de la joue", (j.XMax, 0, m.ZMax), (x, 0, m.ZMax))]


def _c_entraineur(s: _Scene) -> list[Cote]:
    b, z = s.boite("Entraîneur du doseur"), s.d.doseur_axe
    return [Cote("Entraîneur", "son bout à # de la joue droite", (s.d.joue_droite, b.YMin, z), (b.XMin, b.YMin, z))]


def _c_contact_doseur(s: _Scene) -> list[Cote]:
    c, t, j = s.boite("Contact « doseur en place »"), s.boite("Tablette du doseur"), s.boite("Joue droite")
    devant, derriere = sorted(s.vis("Vis du contact « doseur en place »"), key=lambda q: q[1])
    return [
        Cote("Contact", "son bord avant à # du bord avant de la joue", (c.XMin, j.YMin, c.ZMax), (c.XMin, c.YMin, c.ZMax)),
        Cote("Contact", "son dessous à # au-dessus de la tablette", (c.XMin, c.YMax, t.ZMax), (c.XMin, c.YMax, c.ZMin)),
        Cote("Vis", "en diagonale, à # l’une de l’autre", devant, derriere)]


def _c_palettes(s: _Scene) -> list[Cote]:
    haut, (rayon, _, _), z = s.boite("Palettes souples").ZMax, dosage.roue_retenue(), s.d.doseur_axe
    return [Cote("Palettes", "dépassent de # du moyeu", (0, 0, z + rayon), (0, 0, haut))]


def _c_carter(s: _Scene) -> list[Cote]:
    c, z = s.boite("Couvercle du carter"), s.d.doseur_axe
    return [Cote("Couvercle", "ses clips avancent de # sur le carter", (c.XMin, c.YMin, z), (c.XMax, c.YMin, z))]


def _c_doseur(s: _Scene) -> list[Cote]:
    b, t = s.boite("Carter du doseur"), s.boite("Tablette du doseur")
    semelle = -dosage.carter_retenu()[1] - 15  # son bord gauche, sur la tablette
    return [Cote("Doseur", "entre # trop à gauche, puis glisse vers la droite",
                 (semelle - s.d.doseur_glisse, t.YMax, t.ZMax), (semelle, t.YMax, t.ZMax)),
            Cote("Trémie", "son bord à # au-dessus des joues", (0, b.YMax, s.d.joue_haut), (0, b.YMax, b.ZMax))]


def _c_moteur_bec(s: _Scene) -> list[Cote]:
    c, y, z = s.boite("Cales du moteur du bec"), -dosage.entraxe(s.p), s.dessus
    a, *_, b = sorted(s.vis("Vis du moteur du bec"))
    return [
        Cote("Axe du moteur", "à # devant le centre de la platine", (0, 0, z), (0, y, z)),
        Cote("Cales", "# de haut", (c.XMax, c.YMin, c.ZMin), (c.XMax, c.YMin, c.ZMax)),
        Cote("Vis", "à # d’entraxe, deux par cale", a, (b[0], a[1], a[2]))]


def _c_pignon(s: _Scene) -> list[Cote]:
    b, y = s.boite("Pignon du bec"), -dosage.entraxe(s.p)
    return [Cote("Pignon", "son centre à # devant celui de la platine", (0, 0, b.ZMin), (0, y, b.ZMin)),
            Cote("Axe du moteur", "s’arrête # au-dessus du pignon : la pièce qui les relie reste à choisir",
                 (0, y, b.ZMax), (0, y, s.boite("Moteur du bec").ZMin))]


def _c_bec(s: _Scene) -> list[Cote]:
    portee, _ = dosage.sortie_bec(s.p)
    bas = s.boite("Bec").ZMin
    x, y, z = s.vis("Vis des taquets")[0]
    return [
        Cote("Taquets", "chaque vis à # du centre de la platine", (0, 0, z), (x, y, z)),
        Cote("Bec", "le milieu de sa sortie à # du centre", (0, 0, bas), (0, -portee, bas)),
        Cote("Bec", "descend à # sous la platine", (0, -s.d.platine_rayon, s.dessous), (0, -s.d.platine_rayon, bas))]


def _c_cables(s: _Scene) -> list[Cote]:
    y, r, z = passage_cables(s.p).BoundBox.Center.y, s.d.platine_rayon, s.dessous
    return [Cote("Trou du meuble pour les câbles", "à # derrière le bord de la platine", (0, r, z), (0, y, z))]


# --- L’ordre du montage ---------------------------------------------------------------------------

S = SousEtape
ETAPES: list[Etape] = [
    Etape("Voir le bloc fini", CHASSIS, (
        S("Ce que vous allez monter",
          ("De haut en bas : le doseur, la pesée qui bascule, puis le bec qui tourne.",
           "Le devant est le côté du petit moteur posé sur la platine. Gauche et droite se lisent toujours vues "
           "de devant, même quand l’image montre l’arrière ou le dessous.",
           "Percez un avant-trou de 2 mm avant chaque vis à bois : le contreplaqué se fend vite près d’un bord."),
          cotes=_c_bloc, apercu=True),
    )),
    Etape("Assembler les pièces en bois", CHASSIS, (
        S("Coller la butée sur la tablette",
          ("Repérez le sens de la tablette : la bande la plus large, à côté du trou, va à gauche.",
           "Collez la butée devant le trou. Elle arrêtera le doseur."),
          pieces=("Tablette du doseur", "Butée du doseur"), fournitures=((COLLE, "sous la butée"),), cotes=_c_butee),
        S("Visser la tablette entre les joues",
          ("Placez la joue droite du bon côté : son creux rond, où se logera le moteur, regarde vers l’extérieur.",
           "Encollez les chants de la tablette, puis serrez-la entre les joues avec les serre-joints.",
           "Vérifiez l’équerre, percez, puis vissez."),
          pieces=("Joue gauche", "Joue droite"), chassis=JOUES_TABLETTE, fournitures=((COLLE, "sur les chants"),),
          cotes=_c_tablette, vue=DROITE),
        S("Fixer les joues sur la platine",
          ("L’image montre le dessous. Les deux creux ronds de la platine restent dessous, et son petit trou va devant.",
           "Encollez le pied des joues et posez-les sur l’autre face, aux cotes.",
           "Vissez par-dessous. Aucune tête ne doit dépasser : la platine se posera à plat dans le meuble."),
          pieces=("Platine",), chassis=JOUES_PLATINE, fournitures=((COLLE, "sous les joues"),), cotes=_c_joues,
          vue=DESSOUS),
        S("Coller le support de la pesée",
          ("Collez les deux berceaux et la plaque du moteur debout sur la traverse. Le berceau au bras le plus haut va à gauche.",
           "Gardez les trois panneaux bien parallèles : le bac tournera entre eux.",
           "Laissez sécher sous serre-joints. Ces panneaux de 5 mm sont trop minces pour une vis."),
          pieces=("Support de la pesée",), fournitures=((COLLE, "sous les trois panneaux"),), cotes=_c_support,
          ensemble=PESEE, vue=DERRIERE),
        S("Poncer et peindre",
          ("Poncez le châssis, le support de la pesée et les cales, puis ôtez la poussière.",
           "Peignez-les. Ne bouchez ni les trous ni les encoches des berceaux.",
           "Respectez le temps de séchage écrit sur le pot avant de continuer."),
          fournitures=((ABRASIF, "avant la peinture"), (PEINTURE, "sur tout le bois")),
          montre=("Platine", "Joue gauche", "Joue droite", "Tablette du doseur", "Butée du doseur")),
        S("Poser les deux loquets",
          ("Percez la tablette à 3,3 mm aux cotes, puis vissez les loquets.",
           "Ne bloquez pas les vis : chaque loquet doit tourner à la main, sans outil."),
          pieces=("Loquet arrière du doseur", "Vis du loquet arrière du doseur", "Loquet gauche du doseur",
                  "Vis du loquet gauche du doseur"), cotes=_c_loquets, vue=DERRIERE),
    )),
    Etape("Préparer la pesée sur l’établi", PESEE, (
        S("Visser le moteur de bascule",
          ("Passez le moteur dans l’ouverture de la plaque, par la droite, son axe vers la gauche.",
           "Posez les quatre vis par la droite et leurs écrous de l’autre côté."),
          pieces=("Moteur de bascule", "Vis du moteur de bascule"), cotes=_c_moteur_bascule,
          cables=("Le câble du moteur de bascule part vers l’arrière.",)),
        S("Enfiler le palonnier",
          ("Enfilez le palonnier sur l’axe du moteur, sa languette debout.",
           "Ne forcez pas l’axe à la main. L’angle exact se réglera à la première mise sous tension."),
          pieces=("Palonnier de bascule",), cotes=_c_palonnier, vue=GAUCHE),
        S("Visser le contact de bascule",
          ("Plaquez le contact sur la face extérieure du berceau gauche, son levier vers le haut.",
           "Passez les vis depuis l’intérieur : leurs têtes se noient dans le berceau. Les écrous vont dehors."),
          pieces=("Contact de bascule", "Vis du contact de bascule"), cotes=_c_contact_bascule, vue=GAUCHE,
          cables=("Les fils du contact de bascule partent vers l’arrière, sans passer sous le bac.",)),
        S("Visser le capteur de poids sous la traverse",
          ("Repérez les deux trous les plus gros du capteur (M5) : ils vont à droite.",
           "Glissez la cale haute entre le capteur et la traverse, puis vissez par le dessus.",
           "Ne pliez pas le capteur : il mesure sa propre déformation."),
          pieces=("Capteur de poids", "Cale haute du capteur", "Vis haute du capteur"), cotes=_c_capteur, vue=DERRIERE,
          cables=("Les fils fins du capteur partent vers l’arrière, avec du mou : tendus, ils fausseraient le poids.",)),
    )),
    Etape("Poser la pesée et l’entonnoir", CHASSIS, (
        S("Fixer la pesée sur la platine",
          ("Entrez la pesée par la fenêtre de la joue droite, capteur en bas et à l’arrière.",
           "Glissez la cale basse sous le bout gauche du capteur, puis vissez par-dessous, têtes noyées.",
           "Rien d’autre que le capteur ne doit toucher le châssis, sinon le poids serait faux."),
          pieces=("Cale basse du capteur", "Vis basse du capteur"), reunit=PESEE, cotes=_c_pose_pesee, vue=DERRIERE,
          cables=("Les câbles de la pesée passent par-dessus la platine, vers l’arrière.",)),
        S("Poser l’entonnoir",
          ("Entrez l’entonnoir par l’arrière, au-dessus du support, puis descendez son col dans le trou.",
           "Sa paroi la plus haute va devant. Il tient par son poids et se retire pour le laver."),
          pieces=("Entonnoir du bec",), cotes=_c_entonnoir),
        S("Poser le bac",
          ("Entrez le bac par l’arrière, puis descendez-le dans les encoches des berceaux.",
           "À droite, sa fente coiffe la languette du moteur. À gauche, son doigt appuie sur le contact."),
          pieces=("Bac de la pesée",), cotes=_c_bac),
    )),
    Etape("Monter le doseur", CHASSIS, (
        S("Visser le moteur du doseur",
          ("Logez le moteur dans le creux de la joue droite, son axe en haut : il n’est pas au milieu du moteur.",
           "Vissez depuis l’intérieur, entre les joues. Pas de vis plus longue : elle abîmerait les engrenages."),
          pieces=("Moteur du doseur", "Vis du moteur du doseur"), cotes=_c_moteur_doseur, zoom=110,
          cables=("Le câble du moteur du doseur descend le long de la joue droite, vers l’arrière.",)),
        S("Enfiler l’entraîneur",
          ("Enfilez l’entraîneur sur l’axe du moteur, ses six pans vers la gauche.",),
          pieces=("Entraîneur du doseur",), cotes=_c_entraineur, vue=GAUCHE, zoom=90),
        S("Visser le contact « doseur en place »",
          ("Plaquez le contact contre l’intérieur de la joue droite, son levier vers la gauche.",
           "Passez les vis depuis l’intérieur et serrez les écrous dehors, sous le moteur.",
           "Ce contact coupera les moteurs dès que le doseur est retiré."),
          pieces=("Contact « doseur en place »", "Vis du contact « doseur en place »"), cotes=_c_contact_doseur,
          vue=GAUCHE, zoom=70,
          cables=("Les fils du contact « doseur en place » longent la joue droite, vers l’arrière.",)),
        S("Glisser les palettes dans la roue",
          ("Découpez les six palettes dans la feuille de silicone, d’après la planche 10 des plans.",
           "Pliez chaque palette pour l’entrer dans sa fente : ses encoches la bloquent ensuite."),
          pieces=("Roue du doseur", "Palettes souples"), cotes=_c_palettes, ensemble=DOSEUR, vue=GAUCHE),
        S("Fermer le carter",
          ("Entrez la roue dans le carter par la gauche, son bout creux vers la droite.",
           "Posez le couvercle et appuyez jusqu’à ce que ses deux clips s’accrochent.",
           "Tournez la roue à la main : les palettes frôlent le carter sans coincer."),
          pieces=("Carter du doseur", "Couvercle du carter"), cotes=_c_carter, ensemble=DOSEUR, vue=GAUCHE),
        S("Glisser le doseur sur son moteur",
          ("Ouvrez les deux loquets. Entrez le doseur par l’arrière, décalé vers la gauche, jusqu’à la butée.",
           "Poussez-le vers la droite : la roue s’emboîte sur les six pans. Tournez-la un peu si elle bute.",
           "Le contact doit cliquer. Refermez les deux loquets."),
          reunit=DOSEUR, montre=dosage.LOQUETS[:2], cotes=_c_doseur, vue=DERRIERE),
    )),
    Etape("Monter le bec", CHASSIS, (
        S("Visser le moteur du bec",
          ("Posez les deux cales devant, de part et d’autre du petit trou de la platine.",
           "Posez le moteur dessus, son axe vers le bas dans le trou, puis vissez à travers les cales."),
          pieces=("Moteur du bec", "Cales du moteur du bec", "Vis du moteur du bec"), cotes=_c_moteur_bec, zoom=60,
          cables=("Le câble du moteur du bec contourne la joue droite par l’extérieur, vers l’arrière.",)),
        S("Poser le pignon",
          ("Posez le bloc entre deux tables, la platine au-dessus du vide, pour travailler par-dessous.",
           "Présentez le pignon dans le creux de devant, en face de l’axe du moteur.",
           "Sa fixation n’est pas encore dessinée : regardez d’abord les pièces livrées avec le moteur."),
          pieces=("Pignon du bec",), cotes=_c_pignon, vue=DESSOUS, zoom=90),
        S("Accrocher le bec",
          ("Tournez le bec vers l’avant et montez sa couronne dans le creux du milieu. Une dent de la couronne entre "
           "dans un creux du pignon.",
           "Vissez les trois taquets sous la couronne, sans les bloquer : un quart de tour à la main libère le bec.",
           "Ne posez plus le bloc sur la platine : le bec dépasse dessous."),
          pieces=("Bec", "Taquet du bec", "Vis des taquets"), cotes=_c_bec, vue=DESSOUS),
    )),
    Etape("Ranger les câbles et vérifier", CHASSIS, (
        S("Amener les câbles à l’arrière",
          ("Réunissez les six câbles derrière la platine, sans les tendre.",
           "Aucun ne doit toucher le bac, son support, le bec ni les engrenages."),
          montre=("Moteur du doseur", "Moteur de bascule", "Moteur du bec", "Capteur de poids", "Contact de bascule",
                  "Contact « doseur en place »"), cotes=_c_cables, vue=DERRIERE,
          cables=("Dans le meuble, les six câbles descendront à l’arrière, par un trou du fond, jusqu’à la carte dans "
                  "le pied.",
                  "Ne branchez rien encore : le branchement aura sa propre notice.")),
        S("Vérifier à la main",
          ("Ouvrez les loquets, glissez le doseur vers la gauche et sortez-le. Le contact clique. Remettez-le.",
           "Levez le bac et sortez-le, puis l’entonnoir. Remettez-les.",
           "Un quart de tour des trois taquets : le bec descend. Il se retire ainsi pour poser le bloc dans le meuble.",
           "Ne tournez pas les moteurs à la main : leurs engrenages s’useraient."),
          montre=(*dosage.DOSEUR_AMOVIBLE, "Bac de la pesée", "Entonnoir du bec", "Bec")),
    )),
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


def _fixations(modele: Modele, sous_etape: SousEtape, nouvelles: list[Piece]) -> list[tuple[str, Fixation]]:
    sortie = [x for p in nouvelles for x in emplacements(p)]
    for pieces, places in vis_du_chassis(modele.parametres).items():
        if sous_etape.chassis and sous_etape.chassis == (JOUES_PLATINE if "Platine" in pieces else JOUES_TABLETTE):
            sortie += [(VIS_BOIS, f) for f in places]
    return sortie


def poser(modele: Modele, etapes: list[Etape] | None = None) -> list[Posee]:
    """Les sous-étapes dans l’ordre. Refuse une pièce posée deux fois ou inconnue, et une
    pièce du bloc jamais posée."""
    restantes = {p.designation: p for p in modele.groupe(dosage.GROUPE)}
    toutes, scene = tuple(restantes.values()), _Scene(modele)
    ensembles: dict[str, list[Piece]] = {}
    posees = []
    for numero, etape in enumerate(ETAPES if etapes is None else etapes, 1):
        for sous, se in enumerate(etape.sous_etapes, 1):
            cotes = tuple(se.cotes(scene)) if se.cotes else ()
            if se.apercu:
                posees.append(Posee(numero, sous, etape, se, (), (), toutes, (), (), (), cotes))
                continue
            inconnues = [n for n in se.pieces if n not in restantes]
            if inconnues:
                raise ValueError(f"étape {numero}.{sous} : {', '.join(inconnues)}, déjà posée ou absente du bloc")
            nouvelles = [restantes.pop(n) for n in se.pieces]
            nom = se.ensemble or etape.ensemble
            reunies = ensembles.pop(se.reunit) if se.reunit else []
            deja = ensembles.setdefault(nom, [])
            montrees = [p for p in deja if p.designation in se.montre]
            posees.append(Posee(
                numero, sous, etape, se, tuple(nouvelles), tuple(reunies),
                tuple(p for p in [*nouvelles, *reunies, *montrees] if p not in nouvelles or not _est_visserie(p)),
                tuple(p for p in deja if p not in montrees),
                tuple(p for e, pieces in ensembles.items() if e != nom for p in pieces),
                tuple(_fixations(modele, se, nouvelles)), cotes))
            deja += [*reunies, *nouvelles]
    if restantes:
        raise PieceOubliee(f"posées par aucune étape : {', '.join(restantes)} (notice.ETAPES)")
    return posees


# --- Ce qui se publie ------------------------------------------------------------------------------------


def nom_image(x: Posee) -> str:
    return f"notice-{x.numero:02}-{x.sous}.svg"


def _pieces(x: Posee, chiffrage: Chiffrage) -> list[dict]:
    return [{"designation": p.designation, "section": re.sub(r"(?<=\d)\.(?=\d)", ",", p.section),
             "quantite": len(p.forme.Solids) if p.designation in EN_PLUSIEURS else 1,
             "references": [l.reference for l in chiffrage.lignes if p.designation in l.pieces]}
            for p in x.nouvelles if not _est_visserie(p)]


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
    """Ce que lisent la page et le PDF. `chiffrage` : la liste d’achat du bloc seul."""
    posees = poser(modele) if posees is None else posees
    articles = {l.reference: l.article for l in chiffrage.lignes}
    etapes: dict[int, dict] = {}
    for x in posees:
        etape = etapes.setdefault(x.numero, {"numero": x.numero, "titre": x.etape.titre,
                                             "reprend": _reprend(x.numero, posees), "sous_etapes": []})
        etape["sous_etapes"].append({
            "numero": x.sous, "titre": x.sous_etape.titre, "image": nom_image(x),
            "consignes": list(x.sous_etape.consignes), "cables": list(x.sous_etape.cables),
            "cotes": [c.ligne for c in x.cotes], "pieces": _pieces(x, chiffrage), "visserie": _visserie(x, articles),
            "fournitures": [{"reference": r, "article": articles[r], "usage": usage}
                            for r, usage in x.sous_etape.fournitures]})
    return {"titre": "Monter le bloc de dosage", "etapes": list(etapes.values())}


def json_notice(contenu: dict) -> str:
    return json.dumps(contenu, ensure_ascii=False, indent=1) + "\n"
