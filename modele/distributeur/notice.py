"""La notice de montage : des étapes dans l’ordre, chacune en sous-étapes, avec les pièces,
la visserie, les cotes et les câbles de chacune. Portée de thyra (modele/porte/notice.py).

ETAPES dit l’ordre ; le reste vient du modèle et de la liste d’achat. Deux parties : le bloc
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

from distributeur import dosage
from distributeur.assemblage import (
    BLOC_FOND, CAGE, CAGE_FOND, CAISSE, CAISSE_SOCLE, CALES, FOND, PIED, PIED_SOCLE, PLATINE, TABLETTE, TASSEAU, joints,
)
from distributeur.chiffrage import ARTICLES, Chiffrage, nombre_de
from distributeur.corps import a_l_angle, passage_cables
from distributeur.dessin import mm
from distributeur.fabrication import EN_PLUSIEURS
from distributeur.modele import Modele
from distributeur.piece import Fixation, Piece
from distributeur.socle import axe_robinet, distance_gamelle
from parametres import Parametres

Point = tuple[float, float, float]
Vecteur = tuple[float, float, float]

# D’où l’on regarde, depuis le bloc.
DEVANT, DERRIERE, DESSOUS = (1, -2, 1.2), (1, 2, 1.2), (1, -2, -1.4)
GAUCHE, DROITE = (-1.6, -1.6, 1.2), (1.7, -1.6, 0.8)
DESSUS, BAS_ARRIERE, GAUCHE_ARRIERE = (1, -1.5, 2.6), (1, 2, -1.4), (-1.6, 2, 1.2)
PLACE_POUR_BOIRE = 800  # mm, de l’arrière au mur (spec plans-distributeur)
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
    joint: str = ""  # les vis à bois qu’elle pose (assemblage.py)
    fournitures: tuple[tuple[str, str], ...] = ()  # (référence, usage)
    cotes: Callable[[_Scene], list[Cote]] | None = None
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


class _Scene:
    """Le modèle, vu par les cotes."""

    def __init__(self, modele: Modele):
        self.modele, self.p, self.d = modele, modele.parametres, modele.parametres.dosage
        self.dessus, self.dessous = dosage.dessus_platine(self.p), dosage.dessus_fond(self.p)

    def boite(self, designation: str):
        return self.modele.piece(f"{designation} 1").forme.BoundBox

    def vis(self, designation: str) -> list[Point]:
        return [f.point for f in self.modele.piece(f"{designation} 1").fixations]

    def bois(self, assemblage: str, piece: str) -> list[Point]:
        """Les têtes des vis à bois d’un assemblage qui entrent dans cette pièce, ou en partent."""
        return [f.point for j in joints(self.p) if j.assemblage == assemblage and piece in j.pieces for f in j.places]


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
    vis = sorted(s.bois(TABLETTE, "Joue droite"), key=lambda q: q[1])
    y0, y1, z = vis[0][1], vis[1][1], vis[0][2]
    return [
        Cote("Tablette", "son dessus à # du bas des joues", (x, j.YMax, j.ZMin), (x, j.YMax, t.ZMax)),
        Cote("Tablette", "son bord avant à # du bord avant des joues", (x, j.YMin, t.ZMax), (x, t.YMin, t.ZMax)),
        Cote("Première vis", "à # du bord avant des joues, au milieu de l’épaisseur de la tablette",
             (x, j.YMin, z), (x, y0, z)),
        Cote("Vis suivantes", "tous les #, quatre par joue", (x, y0, z), (x, y1, z))]


def _c_joues(s: _Scene) -> list[Cote]:
    g, d, z = s.boite("Joue gauche"), s.boite("Joue droite"), s.dessous
    vis = sorted(s.bois(PLATINE, "Joue droite"))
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


# --- Les cotes de pose du meuble ------------------------------------------------------------------


def _c_meuble(s: _Scene) -> list[Cote]:
    b, haut = s.boite("Plateau du socle"), s.boite("Couvercle").ZMax
    return [Cote("Largeur", "#", (b.XMin, 0, 0), (b.XMax, 0, 0)),
            Cote("Longueur", "#", (b.XMax, b.YMin, 0), (b.XMax, b.YMax, 0)),
            Cote("Hauteur", "# du sol au dessus du couvercle", (b.XMax, 0, 0), (b.XMax, 0, haut))]


def _c_pied(s: _Scene) -> list[Cote]:
    b, e, p = s.boite("Pied"), s.p.pied_paroi, s.p
    y = b.YMax
    vis = sorted({q for q in s.bois(PIED, "Pied, dos") if q[0] > 0}, key=lambda q: q[2])
    return [
        Cote("Étagère", "son dessus à # du bas", (b.XMax, y, b.ZMin), (b.XMax, y, p.pied_etagere)),
        Cote("Dos", "au ras du bord arrière ; son haut touche l’étagère, à # du bas",
             (b.XMin, y, b.ZMin), (b.XMin, y, p.pied_etagere - e)),
        Cote("Côtés", "à # l’un de l’autre", (b.XMin + e, y, b.ZMax), (b.XMax - e, y, b.ZMax)),
        Cote("Vis du dos", "la première à # du bas, au milieu de l’épaisseur", (b.XMax, vis[0][1], b.ZMin), vis[0])]


def _c_cloison(s: _Scene) -> list[Cote]:
    c, t, b, e = s.boite("Cloison de la carte"), s.boite("Tasseau de la trappe"), s.boite("Pied"), s.p.pied_paroi
    vis = sorted(s.bois(TASSEAU, "Tasseau de la trappe"))
    return [
        Cote("Cloison", "sa face droite à # du côté droit du pied", (c.XMax, c.YMax, c.ZMin), (b.XMax - e, c.YMax, c.ZMin)),
        Cote("Cloison", "son bord arrière à # du bord du pied", (c.XMin, c.YMax, c.ZMin), (c.XMin, b.YMax, c.ZMin)),
        Cote("Tasseau", "à # du bord arrière", (t.XMin, t.YMax, t.ZMin), (t.XMin, b.YMax, t.ZMin)),
        Cote("Vis du tasseau", "à # l’une de l’autre", vis[0], vis[1])]


def _c_fond(s: _Scene) -> list[Cote]:
    b, f = s.boite("Pied"), s.boite("Fond du corps")
    z, vis = f.ZMax, sorted(s.bois(FOND, "Pied, devant"))
    return [
        Cote("Fond", "# de diamètre", (f.XMin, 0, z), (f.XMax, 0, z)),
        Cote("Pied", "sa face avant à # derrière le centre du grand trou", (0, 0, z), (0, b.YMin, z)),
        Cote("Vis de devant", "à # l’une de l’autre", vis[0], vis[1])]


def _c_cone(s: _Scene) -> list[Cote]:
    c, b = s.boite("Cône fixe"), s.boite("Pied")
    y = s.p.pied_avant
    return [Cote("Cône", "# de haut", (c.XMax, 0, c.ZMin), (c.XMax, 0, c.ZMax)),
            Cote("Cône", "sa fente à # de chaque côté du pied", (b.XMax, y, c.ZMin), (b.XMax + 2, y, c.ZMin))]


def _c_cage(s: _Scene) -> list[Cote]:
    bas, haut = s.boite("Anneau du bas"), s.boite("Anneau de la porte")
    d, g = s.boite("Montant de la porte"), s.modele.piece("Montant de la porte 2").forme.BoundBox
    z = bas.ZMax
    return [
        Cote("Montants", "# entre les deux anneaux", (d.XMax, d.YMax, bas.ZMax), (d.XMax, d.YMax, haut.ZMin)),
        Cote("Ouverture de la porte", "# entre les bords arrière des montants", (g.XMax, g.YMax, z), (d.XMin, d.YMax, z)),
        Cote("Hauteur", "# en tout", (bas.XMin, 0, bas.ZMin), (bas.XMin, 0, haut.ZMax))]


def _c_pose_cage(s: _Scene) -> list[Cote]:
    f, a = s.boite("Fond du corps"), s.boite("Anneau du bas")
    vis = sorted(s.bois(CAGE_FOND, "Fond du corps"), key=lambda q: abs(q[1]))
    return [Cote("Anneau du bas", "en retrait de # tout autour : la place de la peau",
                 (a.XMax, 0, f.ZMax), (f.XMax, 0, f.ZMax)),
            Cote("Vis", "au milieu de l’anneau ; les deux des côtés à # l’une de l’autre", vis[0], vis[1])]


def _c_anneaux(s: _Scene) -> list[Cote]:
    porte, porteur, haut = (s.boite(f"Anneau {n}") for n in ("de la porte", "porteur", "du haut"))
    x = porteur.XMax
    return [Cote("Anneau porteur", "à # au-dessus de l’anneau de la porte", (x, 0, porte.ZMax), (x, 0, porteur.ZMin)),
            Cote("Anneau du haut", "à # au-dessus de l’anneau porteur", (x, 0, porteur.ZMax), (x, 0, haut.ZMin)),
            Cote("Hauteur", "# du fond au dessus du dernier anneau", (-x, 0, s.dessous), (-x, 0, haut.ZMax))]


def _c_peau(s: _Scene) -> list[Cote]:
    b, o = s.boite("Peau du corps"), s.boite("Porte arrière")
    y = b.YMax
    vis = sorted(s.vis("Vis des anneaux"), key=lambda q: (q[2], q[0]))
    return [Cote("Peau", "# de haut", (b.XMin, 0, b.ZMin), (b.XMin, 0, b.ZMax)),
            Cote("Ouverture de la porte", "commence à # du fond", (0, y, b.ZMin), (0, y, o.ZMin - 2)),
            Cote("Vis du bas", "à # du bord de la peau", (vis[0][0], vis[0][1], b.ZMin), vis[0])]


def _c_porte(s: _Scene) -> list[Cote]:
    b, l, e = s.boite("Porte arrière"), s.boite("Loquet de la porte"), s.boite("Ergots de la porte")
    z = s.p.porte_haut - 25
    return [
        Cote("Porte", "# de haut", (b.XMin, b.YMin, b.ZMin), (b.XMin, b.YMin, b.ZMax)),
        Cote("Loquet", "au milieu, à # du haut", (0, l.YMax, z), (0, l.YMax, b.ZMax)),
        Cote("Ergots", "dépassent de # sous la porte", (e.XMax, e.YMax, e.ZMin), (e.XMax, e.YMax, b.ZMin))]


def _c_caisse(s: _Scene) -> list[Cote]:
    b, e, p = s.boite("Caisse de l’eau"), s.p.eau_paroi, s.p
    y = b.YMax
    return [
        Cote("Plancher", "son dessus à # du bas", (b.XMin + e, y, b.ZMin), (b.XMin + e, y, p.bidon_bas)),
        Cote("Côtés", "à # l’un de l’autre", (b.XMin + e, y, b.ZMax), (b.XMax - e, y, b.ZMax)),
        Cote("Fente du robinet", "# entre les deux frontons", (-p.eau_fente, y, b.ZMax - 40), (p.eau_fente, y, b.ZMax - 40))]


def _c_cales(s: _Scene) -> list[Cote]:
    g, d, b = s.boite("Cale du bidon"), s.modele.piece("Cale du bidon 2").forme.BoundBox, s.boite("Caisse de l’eau")
    return [
        Cote("Cales", "# entre elles, la place du bidon", (g.XMax, g.YMax, g.ZMax), (d.XMin, d.YMax, d.ZMax)),
        Cote("Cales", "leur bout arrière à # du dehors du fronton", (d.XMax, d.YMax, d.ZMax), (d.XMax, b.YMax, d.ZMax))]


def _c_couvercle_eau(s: _Scene) -> list[Cote]:
    b, e, p = s.boite("Couvercle de l’eau"), s.p.eau_paroi, s.p
    x, sous = 115, b.ZMax - e
    return [
        Cote("Languette", "au ras du bord arrière ; descend de # sous le dessus", (p.eau_fente, b.YMax, b.ZMin),
             (p.eau_fente, b.YMax, sous)),
        Cote("Tasseaux", "leur face arrière à # du bord arrière", (x, b.YMax - e - 1, sous), (x, b.YMax, sous)),
        Cote("Tasseaux", "leur milieu à # de part et d’autre du milieu", (0, b.YMax - e - 1, sous), (x, b.YMax - e - 1, sous))]


def _c_plateau(s: _Scene) -> list[Cote]:
    b, p = s.boite("Plateau du socle"), s.p
    return [Cote("Plateau", "# de large", (b.XMin, 0, b.ZMax), (b.XMax, 0, b.ZMax)),
            Cote("Plateau", "# de long", (b.XMax, b.YMin, b.ZMax), (b.XMax, b.YMax, b.ZMax)),
            Cote("Trou du câble", "à # derrière le centre du demi-cercle", (p.cable_x, 0, b.ZMax),
                 (p.cable_x, p.cable_y, b.ZMax))]


def _c_pied_socle(s: _Scene) -> list[Cote]:
    b, f = s.boite("Plateau du socle"), s.boite("Pied")
    z, vis = b.ZMin, sorted(s.bois(PIED_SOCLE, "Pied, devant"))
    return [
        Cote("Pied", "sa face arrière à # du bord arrière du plateau", (f.XMin, f.YMax, z), (f.XMin, b.YMax, z)),
        Cote("Pied", "son côté à # du bord du plateau", (f.XMax, f.YMax, z), (b.XMax, f.YMax, z)),
        Cote("Vis de devant", "à # l’une de l’autre", vis[0], vis[1])]


def _c_caisse_socle(s: _Scene) -> list[Cote]:
    b, f, c = s.boite("Plateau du socle"), s.boite("Pied"), s.boite("Caisse de l’eau")
    z = b.ZMax
    return [
        Cote("Caisse", "à # du pied", (c.XMin, f.YMax, z), (c.XMin, c.YMin, z)),
        Cote("Caisse", "sa face arrière à # du bord arrière", (c.XMax, c.YMax, z), (c.XMax, b.YMax, z)),
        Cote("Caisse", "son côté à # du bord du plateau", (c.XMax, c.YMin + 60, z), (b.XMax, c.YMin + 60, z))]


def _c_cable(s: _Scene) -> list[Cote]:
    b, z = s.boite("Plateau du socle"), s.boite("Plateau du socle").ZMin
    brides = sorted(s.modele.piece(f"Bride du câble {i}").forme.BoundBox.Center.y for i in (1, 2, 3))
    x = s.p.cable_x + 20
    return [Cote("Rainure", "à # du milieu du plateau", (0, b.YMax, z), (s.p.cable_x, b.YMax, z)),
            Cote("Première bride", "à # du bord arrière", (x, brides[2], z), (x, b.YMax, z)),
            Cote("Dernière bride", "à # derrière le trou du câble", (x, s.p.cable_y, z), (x, brides[0], z))]


def _c_patins(s: _Scene) -> list[Cote]:
    b, p = s.boite("Plateau du socle"), s.p
    r = p.socle_rayon
    return [Cote("Patins", "leur centre à # du bord", (r - p.patin_retrait, 0, 0), (r, 0, 0)),
            Cote("Patins de devant", "tous les 30° sur le demi-cercle, soit # de l’un à l’autre",
                 (*a_l_angle(r - p.patin_retrait, 0), 0), (*a_l_angle(r - p.patin_retrait, 30), 0))]


def _c_carte(s: _Scene) -> list[Cote]:
    c, e, b = s.boite("Carte"), s.boite("Entretoises de la carte"), s.boite("Pied")
    return [Cote("Carte", "à # de la cloison, sur ses entretoises", (e.XMin, c.YMax, c.ZMax), (e.XMax, c.YMax, c.ZMax)),
            Cote("Carte", "son bord arrière à # du bord du pied", (c.XMax, c.YMax, c.ZMin), (c.XMax, b.YMax, c.ZMin))]


def _c_batterie(s: _Scene) -> list[Cote]:
    a, b, c = s.boite("Batterie"), s.boite("Pied"), s.boite("Cloison de la carte")
    return [Cote("Batterie", "# entre elle et la cloison", (a.XMax, a.YMax, a.ZMin + 20), (c.XMin, a.YMax, a.ZMin + 20)),
            Cote("Batterie", "son bord arrière à # du bord du pied", (a.XMin, a.YMax, a.ZMax), (a.XMin, b.YMax, a.ZMax))]


def _c_trappe(s: _Scene) -> list[Cote]:
    t, l, b = s.boite("Trappe"), s.boite("Loquet de la trappe"), s.boite("Aimants de la trappe")
    y, z = t.YMax, s.p.corps_bas - s.p.pied_paroi - 22
    x = l.Center.x
    return [
        Cote("Loquet", "à # du bord droit de la trappe", (x, y, z), (t.XMax, y, z)),
        Cote("Loquet", "à # du bord du haut", (x, y, z), (x, y, t.ZMax)),
        Cote("Aimants", "leur centre à # des bords gauche et droit", (t.XMin, y, b.ZMin + 4), (t.XMin + 6, y, b.ZMin + 4))]


def _c_facade(s: _Scene) -> list[Cote]:
    b, v, f = s.boite("Bouton"), s.boite("Voyant"), s.boite("Fond du corps")
    y = b.YMin
    return [Cote("Bouton", "à # au-dessus du fond", (0, y, f.ZMax), (0, y, b.Center.z)),
            Cote("Voyant", "à # au-dessus du bouton", (0, y, b.Center.z), (0, y, v.Center.z))]


def _c_bloc_pose(s: _Scene) -> list[Cote]:
    a, r, z = s.p.anneau_interieur, s.d.platine_rayon, s.dessus
    vis = sorted(q for q in s.bois(BLOC_FOND, "Platine") if q[1] < 0)
    return [Cote("Platine", "au centre : # tout autour, jusqu’à l’anneau", (r, 0, z), (a, 0, z)),
            Cote("Vis de devant", "à # l’une de l’autre", vis[0], vis[1])]


def _c_bec_pose(s: _Scene) -> list[Cote]:
    bas, b = s.boite("Bec").ZMin, s.boite("Fond du corps")
    portee, _ = dosage.sortie_bec(s.p)
    return [Cote("Bec", "descend à # sous le fond", (0, -s.d.platine_rayon, b.ZMin), (0, -s.d.platine_rayon, bas)),
            Cote("Bec", "le milieu de sa sortie à # du centre", (0, 0, bas), (0, -portee, bas))]


def _c_joint(s: _Scene) -> list[Cote]:
    j, a = s.boite("Joint du réservoir"), s.boite("Anneau porteur")
    return [Cote("Joint", "# de diamètre, au milieu de l’anneau porteur", (j.XMin, 0, j.ZMax), (j.XMax, 0, j.ZMax)),
            Cote("Joint", "son bord à # de celui de l’anneau", (0, j.YMin, j.ZMax), (0, a.YMin, j.ZMax))]


def _c_reservoir(s: _Scene) -> list[Cote]:
    c, a, t = s.boite("Réservoir"), s.boite("Anneau du haut"), s.boite("Carter du doseur")
    return [Cote("Cuve", "son bord à # sous le dessus du corps", (0, c.YMin, c.ZMax), (0, c.YMin, a.ZMax)),
            Cote("Sortie", "à # au-dessus de la trémie du doseur, sans la toucher", (0, -80, t.ZMax), (0, -80, c.ZMin))]


def _c_couvercle(s: _Scene) -> list[Cote]:
    b, c, z = s.boite("Couvercle"), s.boite("Capteur de niveau"), s.boite("Couvercle").ZMin
    pions = [sol.CenterOfMass for sol in s.modele.piece("Pions du couvercle 1").forme.Solids]
    arriere = max(pions, key=lambda q: q.y)
    return [Cote("Pions", "chacun à # du centre du couvercle", (0, 0, z), (arriere.x, arriere.y, z)),
            Cote("Pions", "dépassent de # sous le couvercle", (arriere.x, arriere.y, s.boite("Pions du couvercle").ZMin),
                 (arriere.x, arriere.y, z)),
            Cote("Capteur", "son milieu au centre, à # du bord", (c.Center.x, c.Center.y, z), (b.XMax, 0, z))]


def _c_fermer(s: _Scene) -> list[Cote]:
    b, v, a = s.boite("Couvercle"), s.boite("Verrou du couvercle"), s.boite("Peau du corps")
    return [Cote("Couvercle", "dépasse de # tout autour", (a.XMax, 0, b.ZMin), (b.XMax, 0, b.ZMin)),
            Cote("Verrou", "son axe à # sous le couvercle", (v.Center.x, v.YMax, v.Center.z), (v.Center.x, v.YMax, b.ZMin))]


def _c_capteur_eau(s: _Scene) -> list[Cote]:
    c, k = s.boite("Capteur du bidon"), s.modele.piece("Cale du bidon 2").forme.BoundBox
    return [Cote("Capteur", "son milieu à # du bout avant de la cale", (c.XMin, k.YMin, c.Center.z), (c.XMin, c.Center.y, c.Center.z)),
            Cote("Capteur", "dépasse de # de la cale, vers le bidon", (c.XMin, c.Center.y, c.ZMax), (k.XMin, c.Center.y, c.ZMax))]


def _c_bidon(s: _Scene) -> list[Cote]:
    b, (y, _), r = s.boite("Bidon d’eau"), axe_robinet(s.p), s.boite("Robinet du bidon")
    socle = s.boite("Plateau du socle").ZMax
    return [Cote("Bout du robinet", "à # au-dessus du socle : l’eau s’arrêtera là", (0, y, socle), (0, y, r.ZMin)),
            Cote("Bidon", "pendant le service, son dos à # de la caisse côté pied",
                 (0, s.p.eau_avant + s.p.eau_paroi, b.ZMax), (0, b.YMin, b.ZMax))]


def _c_poser_couvercle_eau(s: _Scene) -> list[Cote]:
    b, f = s.boite("Couvercle de l’eau"), s.boite("Trappe")
    return [Cote("Couvercle", "son bord avant à # de la trappe", (f.XMax, f.YMax, b.ZMax), (f.XMax, b.YMin, b.ZMax))]


def _c_lest(s: _Scene) -> list[Cote]:
    l, c = s.boite("Lest"), s.boite("Caisse de l’eau")
    return [Cote("Plaques", "leur bord arrière à # du dehors de la caisse", (l.XMax, l.YMax, l.ZMin), (l.XMax, c.YMax, l.ZMin))]


def _c_plinthe(s: _Scene) -> list[Cote]:
    n, c = s.boite("Plinthe"), s.boite("Caisse de l’eau")
    return [Cote("Plinthe", "à # du dehors de la caisse", (n.XMin, n.YMax, n.ZMin), (n.XMin, c.YMax, n.ZMin))]


def _c_gamelles(s: _Scene) -> list[Cote]:
    z, d, p = s.boite("Gamelle").ZMax, distance_gamelle(s.p), s.p
    a, b = (a_l_angle(d, (i - 0.5) * p.gamelle_pas) for i in (0, 1))
    eau, dos = s.boite("Gamelle d’eau"), s.boite("Plateau du socle")
    return [Cote("Gamelles", "leur centre à # de l’axe du bec", (0, 0, z), (*b, z)),
            Cote("Gamelles", "# d’un centre à l’autre", (*a, z), (*b, z)),
            Cote("Gamelle d’eau", "à # du bord arrière", (0, eau.YMax, eau.ZMin), (0, dos.YMax, eau.ZMin))]


def _c_place(s: _Scene) -> list[Cote]:
    b = s.boite("Plateau du socle")
    return [Cote("Derrière", "# jusqu’au mur", (0, b.YMax, 0), (0, b.YMax + PLACE_POUR_BOIRE, 0)),
            Cote("Socle", "# de large", (b.XMin, 0, 0), (b.XMax, 0, 0)),
            Cote("Socle", "# de long", (b.XMax, b.YMin, 0), (b.XMax, b.YMax, 0))]


def _c_sortie_cable(s: _Scene) -> list[Cote]:
    b, z = s.boite("Plateau du socle"), s.p.patin_hauteur
    return [Cote("Câble", "sort à # à droite du milieu", (0, b.YMax, z), (s.p.cable_x, b.YMax, z))]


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
          pieces=("Joue gauche", "Joue droite"), joint=TABLETTE, fournitures=((COLLE, "sur les chants"),),
          cotes=_c_tablette, vue=DROITE),
        S("Fixer les joues sur la platine",
          ("L’image montre le dessous. Les deux creux ronds de la platine restent dessous, et son petit trou va devant.",
           "Encollez le pied des joues et posez-les sur l’autre face, aux cotes.",
           "Vissez par-dessous. Aucune tête ne doit dépasser : la platine se posera à plat dans le meuble."),
          pieces=("Platine",), joint=PLATINE, fournitures=((COLLE, "sous les joues"),), cotes=_c_joues,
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
           "Laissez sécher avant de continuer : les temps sont plus bas."),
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
          cotes=_c_meuble, apercu=True),
    ), TOUT),
    Etape("Assembler le pied et le fond", CORPS, (
        S("Coller et visser le pied",
          ("Repérez les six panneaux sur la planche 3 des plans. Les creux ronds des aimants vont à l’arrière.",
           "Encollez les bords du devant, du dos, de l’étagère et du dessus, puis serrez-les entre les deux côtés.",
           "Vérifiez l’équerre, percez, puis vissez par les côtés, têtes au ras du bois : la peinture les couvrira."),
          pieces=("Pied",), joint=PIED, fournitures=((COLLE, "sur les bords des quatre panneaux du milieu"),), cotes=_c_pied,
          vue=DERRIERE),
        S("Fixer la cloison et le tasseau",
          ("Collez la cloison debout sur l’étagère, ses petits trous en face de la place de la carte. Elle est trop mince "
           "pour une vis : calez-la bien droite.",
           "Collez le tasseau sous le dessus du pied, puis vissez-le par-dessous. Le loquet de la trappe s’y accrochera."),
          pieces=("Cloison de la carte", "Tasseau de la trappe"), joint=TASSEAU,
          fournitures=((COLLE, "sous la cloison et sur le tasseau"),), cotes=_c_cloison, vue=DERRIERE, zoom=80),
        S("Fixer le fond sur le pied",
          ("Posez le fond sur le pied, son petit trou au-dessus de celui du pied : les câbles passeront là.",
           "Collez, percez, puis vissez par le dessus. Aucune tête ne doit dépasser : la platine s’y posera."),
          pieces=("Fond du corps",), joint=FOND, fournitures=((COLLE, "sur le haut du pied"),), cotes=_c_fond, vue=DESSUS),
        S("Coller le cône",
          ("Retournez l’ensemble, le fond sur l’établi. L’image le montre par-dessous.",
           "Cintrez le cône, sa fente sur le pied, et collez son grand bord sous le fond, au ras du bord.",
           "Tenez-le avec une sangle jusqu’à la prise. Il cachera le bec et ne porte rien : ne soulevez jamais le meuble par lui."),
          pieces=("Cône fixe",), fournitures=((COLLE, "sur le grand bord du cône"),), cotes=_c_cone, vue=DESSOUS),
    ), TOUT),
    Etape("Monter le corps rond", CORPS, (
        S("Visser les deux montants de la porte",
          ("Posez les montants entre l’anneau le plus mince, en bas, et l’anneau de la porte. Leurs creux d’aimants regardent "
           "vers l’extérieur.",
           "Collez, percez, puis vissez à travers chaque anneau, au milieu de sa largeur."),
          pieces=("Anneau du bas", "Montant de la porte", "Anneau de la porte"), joint=CAGE,
          fournitures=((COLLE, "aux deux bouts des montants"),), cotes=_c_cage, ensemble="cage", vue=DERRIERE),
        S("Fixer cette cage sur le fond",
          ("Posez la cage sur le fond, l’ouverture de la porte à l’arrière, du côté du pied.",
           "Collez l’anneau du bas au milieu du fond, puis vissez par le dessus."),
          reunit="cage", joint=CAGE_FOND, fournitures=((COLLE, "sous l’anneau du bas"),), cotes=_c_pose_cage, vue=DERRIERE),
        S("Cintrer la porte",
          ("Découpez deux couches de 5 mm. Protégez les montants et les anneaux avec un sac en plastique ouvert.",
           "Collez les deux couches l’une sur l’autre et sanglez-les contre les montants : elles y prennent leur arrondi.",
           "Après 24 heures, ôtez la porte et mettez-la de côté."),
          pieces=("Porte arrière",), fournitures=((COLLE, "entre les deux couches"),),
          cotes=lambda s: _c_porte(s)[:1], ensemble=PORTE, vue=DERRIERE),
        S("Placer les deux anneaux du haut",
          ("Calez l’anneau porteur, celui au trou le plus étroit, avec des chutes de bois coupées à la cote.",
           "Faites de même pour l’anneau du haut. Son trou de 6 mm, dans l’épaisseur, va à l’arrière : c’est la place du verrou.",
           "Vérifiez que les quatre anneaux sont bien l’un au-dessus de l’autre. La peau les tiendra."),
          pieces=("Anneau porteur", "Anneau du haut"), cotes=_c_anneaux, vue=DERRIERE),
        S("Coller la peau",
          ("Essayez d’abord les deux couches de 5 mm à sec, la jointure à l’arrière. Les trous du bouton et du voyant vont devant.",
           "Encollez les anneaux et les montants, enroulez la première couche, puis sanglez. Après la prise, collez la seconde.",
           "Travaillez à deux et préparez tout : la colle n’attend pas plus de 10 minutes.",
           "Percez, puis vissez à travers les anneaux, à l’arrière seulement. Devant, la peau est seulement collée.",
           "Ôtez les cales quand la colle a pris."),
          pieces=("Peau du corps", "Vis des anneaux"), fournitures=((COLLE, "sur les anneaux, puis entre les deux couches"),),
          cotes=_c_peau, vue=DERRIERE),
    ), TOUT),
    Etape("Assembler la caisse de l’eau", EAU, (
        S("Coller et visser la caisse",
          ("Mesurez d’abord le robinet de votre bidon : ses cotes sont estimées sur des photos.",
           "Collez les côtés contre le panneau de devant, celui qui sera face au pied. Glissez le plancher et les deux frontons entre eux.",
           "Percez, puis vissez par le devant et par les côtés, têtes au ras du bois."),
          pieces=("Caisse de l’eau",), joint=CAISSE, fournitures=((COLLE, "sur les bords du plancher, des côtés et des frontons"),),
          cotes=_c_caisse, vue=DERRIERE),
        S("Fixer les cales du bidon",
          ("La cale creusée va à droite : elle recevra le capteur. Sa rainure, vers le haut, guidera le fil.",
           "Collez les cales contre les côtés, sur le plancher, puis vissez par l’extérieur."),
          pieces=("Cale du bidon",), joint=CALES, fournitures=((COLLE, "derrière les cales"),), cotes=_c_cales,
          vue=(-1, 1.5, 2.6)),
        S("Coller le couvercle de l’eau",
          ("Retournez le dessus. Collez la languette au milieu du bord arrière, debout, puis les deux tasseaux.",
           "Serrez sans visser : les panneaux sont minces et le dessus reste visible."),
          pieces=("Couvercle de l’eau",), fournitures=((COLLE, "sous la languette et les deux tasseaux"),),
          cotes=_c_couvercle_eau, ensemble=COUVERCLE_EAU, vue=BAS_ARRIERE),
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
          pieces=("Plateau du socle",), fournitures=((VERNIS, "sur les trois pièces en bois clair"),), cotes=_c_plateau,
          ensemble=MEUBLE, vue=DESSUS),
    ), TOUT),
    Etape("Assembler le meuble", MEUBLE, (
        S("Fixer le corps sur le plateau",
          ("À deux, couchez le corps sur une couverture. L’image montre le dessous du plateau.",
           "Collez le pied à sa place. Le trou du plateau tombe dans le pied, à droite.",
           "Percez à travers le plateau, puis vissez par-dessous : ces longues vis tiennent tout le corps."),
          reunit=CORPS, joint=PIED_SOCLE, fournitures=((COLLE, "sous le pied"),), cotes=_c_pied_socle, vue=DESSOUS),
        S("Fixer la caisse de l’eau",
          ("Collez la caisse derrière le pied, sa fente vers l’arrière du socle.",
           "Percez à travers le plateau, puis vissez par-dessous."),
          reunit=EAU, joint=CAISSE_SOCLE, fournitures=((COLLE, "sous la caisse"),), cotes=_c_caisse_socle, vue=DERRIERE),
        S("Passer le câble 18 V",
          ("Entrez la petite fiche par le trou du plateau, puis montez-la dans le pied et par le trou de l’étagère.",
           "Couchez le câble dans sa rainure, sous le plateau, et tenez-le avec les trois brides. Ne le pincez pas.",
           "Le reste du câble sort à l’arrière."),
          pieces=("Câble 18 V", "Bride du câble"), cotes=_c_cable, vue=BAS_ARRIERE,
          cables=("Le câble 18 V entre à l’arrière, au ras du sol, passe sous le plateau et monte dans le pied jusqu’à la carte.",
                  "Laissez sa fiche libre : elle ne se branche pas encore.")),
        S("Visser les patins",
          ("Vissez les treize patins sous le plateau. Aucun ne doit couvrir la rainure du câble.",
           "À deux, remettez le meuble debout."),
          pieces=("Patin",), cotes=_c_patins, vue=DESSOUS),
    ), TOUT),
    Etape("Loger la carte et la batterie", MEUBLE, (
        S("Visser la carte",
          ("Touchez un objet en métal relié à la terre avant de prendre la carte, et tenez-la par les bords.",
           "Présentez la carte debout contre la cloison, sa prise USB vers l’arrière. Glissez une entretoise derrière chaque trou.",
           "Vissez doucement dans la cloison."),
          pieces=("Carte", "Entretoises de la carte", "Vis de la carte"), cotes=_c_carte, vue=(1.3, 2, 1), zoom=60,
          cables=("La carte reste débranchée. Tous les câbles du meuble arriveront ici, dans le haut du pied.",)),
        S("Glisser la batterie",
          ("Posez la batterie sur l’étagère, à gauche de la cloison, ses cosses vers le haut et vers vous.",
           "Laissez les capuchons de ses cosses : deux cosses reliées par un outil en métal font un court-circuit."),
          pieces=("Batterie",), cotes=_c_batterie, vue=GAUCHE_ARRIERE, zoom=80,
          cables=("Le câble de la batterie et sa sonde resteront dans ce compartiment. Ne les branchez pas encore.",)),
        S("Fermer la trappe",
          ("Collez les aimants dans leurs creux, sur le pied et sur la trappe. Vérifiez avant : chaque paire doit s’attirer.",
           "Montez le loquet dans son trou, sa came à l’intérieur.",
           "Posez la trappe et tournez le loquet d’un quart de tour. Elle se rouvrira pour le branchement."),
          pieces=("Trappe", "Aimants de la trappe", "Loquet de la trappe"), 
          fournitures=((EPOXY, "sur les aimants ; son temps de prise est sur l’emballage"),), cotes=_c_trappe, vue=DERRIERE, zoom=90),
    ), TOUT),
    Etape("Poser le bloc de dosage dans le corps", MEUBLE, (
        S("Monter le bouton et le voyant",
          ("Entrez le bouton par devant et serrez son écrou de l’intérieur, par le haut du corps.",
           "Poussez le voyant dans son trou, au-dessus."),
          pieces=("Bouton", "Voyant"), cotes=_c_facade, zoom=400,
          cables=("Les fils du bouton et du voyant descendent contre l’intérieur de la peau, puis vers l’arrière.",)),
        S("Descendre le bloc",
          ("Reprenez le bloc de dosage, tel que vous l’avez monté. Ôtez seulement son bec, d’un quart de tour des trois taquets.",
           "À deux, descendez le bloc par le haut du corps, le petit moteur du bec vers l’avant. Les câbles suivent.",
           "Centrez la platine, percez, puis vissez-la sur le fond : devant par le haut, derrière par la porte.",
           "L’image est dessinée sans la peau, pour voir dedans. Elle montre le bec déjà remis."),
          reunit=CHASSIS, joint=BLOC_FOND, cotes=_c_bloc_pose, vue=DERRIERE, masque=("Peau du corps",),
          cables=("Les six câbles du bloc descendent par le petit trou du fond, derrière la platine, jusqu’à la carte.",)),
        S("Remettre le bec",
          ("Passez sous le cône, par devant. Tournez le bec vers l’avant et montez sa couronne par le grand trou du fond.",
           "Une dent entre dans un creux du pignon. Refermez les trois taquets d’un quart de tour.",
           "L’image est dessinée sans le socle ni le cône, pour voir dessous."),
          montre=("Bec", "Taquet du bec"), cotes=_c_bec_pose, vue=DESSOUS,
          masque=("Plateau du socle", "Patin", "Câble 18 V", "Bride du câble", "Cône fixe", "Caisse de l’eau", "Cale du bidon")),
    ), TOUT),
    Etape("Accrocher la porte", PORTE, (
        S("Équiper la porte",
          ("Collez les deux ergots, enfoncés de 10 mm, dans le bas de la porte.",
           "Collez quatre aimants dans la porte et quatre dans les montants. Vérifiez avant : chaque paire doit s’attirer.",
           "Montez le loquet dans son trou, sa came à l’intérieur."),
          pieces=("Ergots de la porte", "Aimants de la porte", "Loquet de la porte"),
          fournitures=((EPOXY, "sur les ergots et les aimants"),), cotes=lambda s: _c_porte(s)[1:],
          vue=DERRIERE),
        S("Poser la porte",
          ("Penchez la porte vers vous, entrez ses ergots dans les deux trous du bas, puis redressez-la contre les aimants.",
           "Tournez le loquet d’un quart de tour. La porte doit s’ouvrir et se fermer sans frotter."),
          reunit=PORTE, cotes=lambda s: _c_porte(s)[:1], ensemble=MEUBLE, vue=DERRIERE),
    ), TOUT),
    Etape("Poser le réservoir et le couvercle", MEUBLE, (
        S("Poser le joint",
          ("Découpez le joint dans la feuille de caoutchouc, d’après la planche 6 des plans.",
           "Posez-le à plat sur l’anneau porteur, par le haut. Ne le collez pas : il se lave avec le réservoir.",
           "L’image est dessinée sans la peau, pour voir dedans."),
          pieces=("Joint du réservoir",), cotes=_c_joint, vue=DESSUS, masque=("Peau du corps", "Porte arrière"), zoom=80),
        S("Descendre le réservoir",
          ("Lavez la cuve, puis descendez-la par ses deux anses, une de chaque côté, jusqu’à ce qu’elle repose sur le joint.",
           "Elle ne doit pas toucher le doseur, en dessous. Regardez par la porte arrière.",
           "Posez son couvercle en inox. N’y versez rien encore.",
           "L’image est dessinée sans la peau, pour voir dedans."),
          pieces=("Réservoir", "Couvercle du réservoir"), cotes=_c_reservoir,
          masque=("Peau du corps", "Porte arrière")),
        S("Équiper le couvercle rond",
          ("L’image montre le dessous du couvercle.",
           "Collez les trois pions dans leurs trous, tête en bas.",
           "Vissez le capteur de niveau dans son creux, au milieu, sa face sensible vers le bas. Ne serrez pas fort : ce sont de "
           "très petites vis."),
          pieces=("Couvercle", "Pions du couvercle", "Capteur de niveau", "Vis du capteur de niveau"),
          fournitures=((EPOXY, "dans les trous des pions"),), cotes=_c_couvercle,
          ensemble=COUVERCLE, vue=DESSOUS,
          cables=("Le câble du capteur de niveau descend le long de la peau, par le petit trou de l’anneau porteur, puis vers "
                  "l’arrière. Laissez du mou pour ôter le couvercle.",)),
        S("Verrouiller le couvercle",
          ("Montez le verrou à l’arrière, dans le trou de l’anneau du haut.",
           "Posez le couvercle, les têtes des pions dans les trous larges. Tirez le verrou et tournez le couvercle de quelques degrés.",
           "Lâchez le verrou : le couvercle ne doit plus ni tourner ni se soulever."),
          pieces=("Verrou du couvercle",), reunit=COUVERCLE, cotes=_c_fermer, vue=DERRIERE, zoom=100),
    ), TOUT),
    Etape("Équiper le compartiment d’eau", MEUBLE, (
        S("Placer le capteur du bidon",
          ("Glissez la mousse, puis le capteur dans le creux de la cale de droite. La mousse le pousse contre le bidon.",
           "Couchez son fil dans la rainure, vers le haut."),
          pieces=("Capteur du bidon", "Mousse du capteur"), cotes=_c_capteur_eau, vue=(-1.6, 1, 2.2), zoom=170,
          cables=("Le fil du capteur du bidon passe par le petit trou en haut de la caisse, entre dans le pied sous l’étagère, puis "
                  "monte jusqu’à la carte avec le câble 18 V.",)),
    ), TOUT),
    Etape("Mettre en place", MEUBLE, (
        S("Choisir la place et tourner l’arrière",
          ("À l’intérieur, au sec, sur un sol plat, à 2 m au plus d’une prise.",
           "Tournez l’arrière vers un mur, à environ 80 cm : la place pour boire, remplir l’eau et ouvrir la porte et la trappe.",
           "Laissez le devant et les côtés libres : les animaux y mangent.",
           "Vérifiez l’aplomb avec le niveau, dans les deux sens."),
          montre=("Plateau du socle",), cotes=_c_place, vue=DERRIERE),
        S("Glisser le lest",
          ("Le lest se pose ici, en dernier : après, le meuble se déplace mal.",
           "Glissez les deux plaques sous le plancher de la caisse, par l’arrière, l’une sur l’autre, jusqu’au fond.",
           "Elles pèsent 5 kg chacune : gardez les doigts dessus, pas dessous."),
          pieces=("Lest",), cotes=_c_lest, vue=(0.6, 2, 0.25), zoom=120),
        S("Poser la plinthe",
          ("Posez la plinthe debout devant le lest, entre les côtés de la caisse. Elle n’est pas fixée.",
           "Posez-la avant le bidon : son robinet l’empêcherait de passer.",),
          pieces=("Plinthe",), cotes=_c_plinthe, vue=DERRIERE, zoom=120),
        S("Poser le bidon",
          ("Vissez le robinet sur le bidon, fermé, et lavez-les.",
           "Descendez le bidon vide, couché, entre les deux cales, le robinet à l’arrière, dans la fente.",
           "Il doit coulisser de 3 cm vers le pied : c’est ainsi que se retire la gamelle d’eau."),
          pieces=("Bidon d’eau", "Robinet du bidon"), cotes=_c_bidon, vue=DERRIERE, zoom=120),
        S("Fermer le couvercle de l’eau",
          ("Posez le couvercle, sa languette au-dessus du robinet et ses deux tasseaux à l’intérieur.",
           "Pour l’ôter, soulevez-le de 2 cm, puis tirez-le vers vous."),
          reunit=COUVERCLE_EAU, cotes=_c_poser_couvercle_eau, vue=DERRIERE, zoom=100),
        S("Poser les gamelles",
          ("Posez les six gamelles de croquettes au plus près du pied : plus loin, des croquettes tomberaient à côté.",
           "Poussez le bidon vers le pied, posez la gamelle d’eau, puis ramenez le bidon. Son robinet entre dans la gamelle."),
          pieces=("Gamelle", "Gamelle d’eau"), cotes=_c_gamelles, vue=(1, 2, 2.4)),
        S("Protéger le câble au sol",
          ("Coupez le passe-câble à la longueur entre le meuble et le mur, 2 m au plus. Vérifiez qu’il est fendu : sinon la fiche "
           "n’y passe pas.",
           "Couchez le câble dans le passe-câble, à plat, sans boucle : on ne trébuche pas et un animal ne le mord pas.",
           "Laissez contre le mur la jonction avec le bloc secteur : elle est trop grosse pour le passe-câble. Aucun 230 V n’approche du "
           "meuble.",
           "Ne branchez pas encore le bloc secteur."),
          montre=("Câble 18 V",), fournitures=((PASSE_CABLE, "du meuble au mur"),), cotes=_c_sortie_cable, vue=BAS_ARRIERE,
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
    scene = _Scene(modele)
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
