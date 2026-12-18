"""Les cotes de pose de la notice : pour chaque sous-étape, ce qu’on mesure en posant, lu sur
le modèle. notice.py dit quelle sous-étape les montre.
"""

from __future__ import annotations

from dataclasses import dataclass

from distributeur import dosage
from distributeur.assemblage import (
    BLOC_FOND, CAGE_FOND, FOND, PIED, PIED_SOCLE, PLATINE, TABLETTE, TASSEAU, joints,
)
from distributeur.corps import a_l_angle, passage_cables
from distributeur.dessin import mm
from distributeur.modele import Modele
from distributeur.socle import axe_robinet, distance_gamelle
from parametres import PLACE_POUR_BOIRE

Point = tuple[float, float, float]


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


class Scene:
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


# --- Les cotes de pose ----------------------------------------------------------------------------


def bloc(s: Scene) -> list[Cote]:
    bas, haut, r = s.boite("Bec").ZMin, s.boite("Carter du doseur").ZMax, s.d.platine_rayon
    return [Cote("Hauteur du bloc", "# du bout du bec au haut de la trémie", (r, 0, bas), (r, 0, haut)),
            Cote("Largeur", "#, celle de la platine ronde", (-r, 0, s.dessous), (r, 0, s.dessous))]


def butee(s: Scene) -> list[Cote]:
    t, b = s.boite("Tablette du doseur"), s.boite("Butée du doseur")
    z, y = t.ZMax, b.Center.y
    return [
        Cote("Butée", "à # du bord avant de la tablette", (b.XMax - 10, t.YMin, z), (b.XMax - 10, b.YMin, z)),
        Cote("Butée", "son bout gauche à # du bord gauche de la tablette", (t.XMin, y, z), (b.XMin, y, z)),
        Cote("Butée", "son bout droit à # du bord droit", (b.XMax, y, z), (t.XMax, y, z))]


def tablette(s: Scene) -> list[Cote]:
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


def joues(s: Scene) -> list[Cote]:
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


def support(s: Scene) -> list[Cote]:
    b, t = s.boite("Support de la pesée"), s.d.tole
    y, z = b.YMax, b.ZMin + dosage.TRAVERSE
    droit = dosage.BERCEAU_X
    return [
        Cote("Berceau gauche", "au ras du bout gauche de la traverse ; # entre les deux berceaux",
             (-droit, y, z + 20), (droit, y, z + 20)),
        Cote("Plaque du moteur", "au ras du bout droit ; # entre elle et le berceau droit",
             (droit + t, y, z + 35), (b.XMax - t, y, z + 35))]


def loquets(s: Scene) -> list[Cote]:
    t = s.boite("Tablette du doseur")
    (xa, ya, z), (xg, yg, _) = s.vis("Vis du loquet arrière du doseur")[0], s.vis("Vis du loquet gauche du doseur")[0]
    return [
        Cote("Vis du loquet arrière", "à # du bord arrière de la tablette", (xa, t.YMax, z), (xa, ya, z)),
        Cote("Vis du loquet arrière", "à # de la joue droite", (t.XMax, ya, z), (xa, ya, z)),
        Cote("Vis du loquet gauche", "à # de la joue gauche", (t.XMin, yg, z), (xg, yg, z)),
        Cote("Vis du loquet gauche", "à # du bord avant de la tablette", (xg, t.YMin, z), (xg, yg, z))]


def moteur_bascule(s: Scene) -> list[Cote]:
    b, y = s.boite("Support de la pesée"), s.boite("Moteur de bascule").YMin
    pose = b.ZMin + dosage.TRAVERSE
    a, *_, c = sorted(s.vis("Vis du moteur de bascule"))
    return [
        Cote("Axe du moteur", "à # au-dessus de la traverse", (b.XMax, 0, pose), (b.XMax, 0, s.d.pesee_axe)),
        Cote("Vis", "deux devant, deux derrière, à # d’entraxe", a, (c[0], c[1], a[2])),
        Cote("Moteur", "son bout avant à # du bord avant de la plaque", (b.XMax, b.YMin, s.d.pesee_axe - 14),
             (b.XMax, y, s.d.pesee_axe - 14))]


def palonnier(s: Scene) -> list[Cote]:
    b, m = s.boite("Palonnier de bascule"), s.boite("Moteur de bascule")
    return [
        Cote("Palonnier", "enfoncé de # sur l’axe du moteur", (m.XMin, 0, b.ZMax), (b.XMax, 0, b.ZMax)),
        Cote("Languette", "debout ; son centre à # au-dessus de la traverse",
             (b.XMin, 0, s.boite("Support de la pesée").ZMin + dosage.TRAVERSE), (b.XMin, 0, s.d.pesee_axe))]


def contact_bascule(s: Scene) -> list[Cote]:
    c = s.boite("Contact de bascule")
    x, avant = c.XMin, -14.0  # le bord avant des berceaux
    devant, derriere = sorted(s.vis("Vis du contact de bascule"), key=lambda q: q[1])
    return [
        Cote("Contact", "son bord avant à # du bord avant du berceau", (x, avant, c.ZMax), (x, c.YMin, c.ZMax)),
        Cote("Contact", "son dessus à # sous l’axe de bascule", (x, 0, s.d.pesee_axe), (x, 0, c.ZMax)),
        Cote("Vis", "en diagonale, à # l’une de l’autre", (x, *devant[1:]), (x, *derriere[1:]))]


def capteur(s: Scene) -> list[Cote]:
    c, b, h = s.boite("Capteur de poids"), s.boite("Support de la pesée"), s.boite("Cale haute du capteur")
    vis, y = sorted(s.vis("Vis haute du capteur")), b.YMax
    return [
        Cote("Capteur", "son bout gauche à # du bout gauche de la traverse", (b.XMin, y, c.ZMax), (c.XMin, y, c.ZMax)),
        Cote("Cale haute", "au ras du bout droit du capteur ; longue de #", (h.XMin, y, h.ZMin), (h.XMax, y, h.ZMin)),
        Cote("Vis", "à # l’une de l’autre", vis[0], vis[1])]


def pose_pesee(s: Scene) -> list[Cote]:
    (x1, y, _), (x2, _, _) = sorted(s.vis("Vis basse du capteur"))
    z = s.dessus
    return [
        Cote("Vis", "à # derrière le centre de la platine", (x2, 0, z), (x2, y, z)),
        Cote("Vis de droite", "à # à gauche du centre", (0, y, z), (x2, y, z)),
        Cote("Vis de gauche", "à # de l’autre", (x2, y, z), (x1, y, z))]


def entonnoir(s: Scene) -> list[Cote]:
    b, d = s.boite("Entonnoir du bec"), s.d
    x = d.entonnoir_demi_largeur
    return [
        Cote("Paroi la plus haute", "devant ; # au-dessus de la platine", (x, -d.entonnoir_avant, s.dessus),
             (x, -d.entonnoir_avant, b.ZMax)),
        Cote("Col", "# dans le trou de la platine", (0, 0, s.dessus), (0, 0, b.ZMin))]


def bac(s: Scene) -> list[Cote]:
    b = s.boite("Bac de la pesée")
    return [Cote("Bac", "en place, son fond est à # au-dessus de la platine", (0, b.YMax, s.dessus), (0, b.YMax, b.ZMin)),
            Cote("Bac", "à lever de # pour l’ôter de ses berceaux", (0, 0, b.ZMax), (0, 0, b.ZMax + s.d.bac_levee))]


def moteur_doseur(s: Scene) -> list[Cote]:
    m, t, j = s.boite("Moteur du doseur"), s.boite("Tablette du doseur"), s.boite("Joue droite")
    vis = sorted(s.vis("Vis du moteur du doseur"), key=lambda q: q[1])
    x = m.XMax
    return [
        Cote("Axe du moteur", "à # au-dessus de la tablette", (j.XMax, 0, t.ZMax), (j.XMax, 0, s.d.doseur_axe)),
        Cote("Vis", "les deux du haut à # l’une de l’autre", vis[0], vis[-1]),
        Cote("Moteur", "dépasse de # à droite de la joue", (j.XMax, 0, m.ZMax), (x, 0, m.ZMax))]


def entraineur(s: Scene) -> list[Cote]:
    b, z = s.boite("Entraîneur du doseur"), s.d.doseur_axe
    return [Cote("Entraîneur", "son bout à # de la joue droite", (s.d.joue_droite, b.YMin, z), (b.XMin, b.YMin, z))]


def contact_doseur(s: Scene) -> list[Cote]:
    c, t, j = s.boite("Contact « doseur en place »"), s.boite("Tablette du doseur"), s.boite("Joue droite")
    devant, derriere = sorted(s.vis("Vis du contact « doseur en place »"), key=lambda q: q[1])
    return [
        Cote("Contact", "son bord avant à # du bord avant de la joue", (c.XMin, j.YMin, c.ZMax), (c.XMin, c.YMin, c.ZMax)),
        Cote("Contact", "son dessous à # au-dessus de la tablette", (c.XMin, c.YMax, t.ZMax), (c.XMin, c.YMax, c.ZMin)),
        Cote("Vis", "en diagonale, à # l’une de l’autre", devant, derriere)]


def palettes(s: Scene) -> list[Cote]:
    haut, (rayon, _, _), z = s.boite("Palettes souples").ZMax, dosage.roue_retenue(), s.d.doseur_axe
    return [Cote("Palettes", "dépassent de # du moyeu", (0, 0, z + rayon), (0, 0, haut))]


def carter(s: Scene) -> list[Cote]:
    c, z = s.boite("Couvercle du carter"), s.d.doseur_axe
    return [Cote("Couvercle", "ses clips avancent de # sur le carter", (c.XMin, c.YMin, z), (c.XMax, c.YMin, z))]


def doseur(s: Scene) -> list[Cote]:
    b, t = s.boite("Carter du doseur"), s.boite("Tablette du doseur")
    semelle = -dosage.carter_retenu()[1] - 15  # son bord gauche, sur la tablette
    return [Cote("Doseur", "entre # trop à gauche, puis glisse vers la droite",
                 (semelle - s.d.doseur_glisse, t.YMax, t.ZMax), (semelle, t.YMax, t.ZMax)),
            Cote("Trémie", "son bord à # au-dessus des joues", (0, b.YMax, s.d.joue_haut), (0, b.YMax, b.ZMax))]


def moteur_bec(s: Scene) -> list[Cote]:
    c, y, z = s.boite("Cales du moteur du bec"), -dosage.entraxe(s.p), s.dessus
    a, *_, b = sorted(s.vis("Vis du moteur du bec"))
    return [
        Cote("Axe du moteur", "à # devant le centre de la platine", (0, 0, z), (0, y, z)),
        Cote("Cales", "# de haut", (c.XMax, c.YMin, c.ZMin), (c.XMax, c.YMin, c.ZMax)),
        Cote("Vis", "à # d’entraxe, deux par cale", a, (b[0], a[1], a[2]))]


def pignon(s: Scene) -> list[Cote]:
    b, y = s.boite("Pignon du bec"), -dosage.entraxe(s.p)
    return [Cote("Pignon", "son centre à # devant celui de la platine", (0, 0, b.ZMin), (0, y, b.ZMin)),
            Cote("Axe du moteur", "s’arrête # au-dessus du pignon : la pièce qui les relie reste à choisir",
                 (0, y, b.ZMax), (0, y, s.boite("Moteur du bec").ZMin))]


def bec(s: Scene) -> list[Cote]:
    portee, _ = dosage.sortie_bec(s.p)
    bas = s.boite("Bec").ZMin
    x, y, z = s.vis("Vis des taquets")[0]
    return [
        Cote("Taquets", "chaque vis à # du centre de la platine", (0, 0, z), (x, y, z)),
        Cote("Bec", "le milieu de sa sortie à # du centre", (0, 0, bas), (0, -portee, bas)),
        Cote("Bec", "descend à # sous la platine", (0, -s.d.platine_rayon, s.dessous), (0, -s.d.platine_rayon, bas))]


def cables(s: Scene) -> list[Cote]:
    y, r, z = passage_cables(s.p).BoundBox.Center.y, s.d.platine_rayon, s.dessous
    return [Cote("Trou du meuble pour les câbles", "à # derrière le bord de la platine", (0, r, z), (0, y, z))]


# --- Les cotes de pose du meuble ------------------------------------------------------------------


def meuble(s: Scene) -> list[Cote]:
    b, haut = s.boite("Plateau du socle"), s.boite("Couvercle").ZMax
    return [Cote("Largeur", "#", (b.XMin, 0, 0), (b.XMax, 0, 0)),
            Cote("Longueur", "#", (b.XMax, b.YMin, 0), (b.XMax, b.YMax, 0)),
            Cote("Hauteur", "# du sol au dessus du couvercle", (b.XMax, 0, 0), (b.XMax, 0, haut))]


def pied(s: Scene) -> list[Cote]:
    b, e, p = s.boite("Pied"), s.p.pied_paroi, s.p
    y = b.YMax
    vis = sorted({q for q in s.bois(PIED, "Pied, dos") if q[0] > 0}, key=lambda q: q[2])
    return [
        Cote("Étagère", "son dessus à # du bas", (b.XMax, y, b.ZMin), (b.XMax, y, p.pied_etagere)),
        Cote("Dos", "au ras du bord arrière ; son haut touche l’étagère, à # du bas",
             (b.XMin, y, b.ZMin), (b.XMin, y, p.pied_etagere - e)),
        Cote("Côtés", "à # l’un de l’autre", (b.XMin + e, y, b.ZMax), (b.XMax - e, y, b.ZMax)),
        Cote("Vis du dos", "la première à # du bas, au milieu de l’épaisseur", (b.XMax, vis[0][1], b.ZMin), vis[0])]


def cloison(s: Scene) -> list[Cote]:
    c, t, b, e = s.boite("Cloison de la carte"), s.boite("Tasseau de la trappe"), s.boite("Pied"), s.p.pied_paroi
    vis = sorted(s.bois(TASSEAU, "Tasseau de la trappe"))
    return [
        Cote("Cloison", "sa face droite à # du côté droit du pied", (c.XMax, c.YMax, c.ZMin), (b.XMax - e, c.YMax, c.ZMin)),
        Cote("Cloison", "son bord arrière à # du bord du pied", (c.XMin, c.YMax, c.ZMin), (c.XMin, b.YMax, c.ZMin)),
        Cote("Tasseau", "à # du bord arrière", (t.XMin, t.YMax, t.ZMin), (t.XMin, b.YMax, t.ZMin)),
        Cote("Vis du tasseau", "à # l’une de l’autre", vis[0], vis[1])]


def fond(s: Scene) -> list[Cote]:
    b, f = s.boite("Pied"), s.boite("Fond du corps")
    z, vis = f.ZMax, sorted(s.bois(FOND, "Pied, devant"))
    return [
        Cote("Fond", "# de diamètre", (f.XMin, 0, z), (f.XMax, 0, z)),
        Cote("Pied", "sa face avant à # derrière le centre du grand trou", (0, 0, z), (0, b.YMin, z)),
        Cote("Vis de devant", "à # l’une de l’autre", vis[0], vis[1])]


def cone(s: Scene) -> list[Cote]:
    c, b = s.boite("Cône fixe"), s.boite("Pied")
    y = s.p.pied_avant
    return [Cote("Cône", "# de haut", (c.XMax, 0, c.ZMin), (c.XMax, 0, c.ZMax)),
            Cote("Cône", "sa fente à # de chaque côté du pied", (b.XMax, y, c.ZMin), (b.XMax + 2, y, c.ZMin))]


def cage(s: Scene) -> list[Cote]:
    bas, haut = s.boite("Anneau du bas"), s.boite("Anneau de la porte")
    d, g = s.boite("Montant de la porte"), s.modele.piece("Montant de la porte 2").forme.BoundBox
    z = bas.ZMax
    return [
        Cote("Montants", "# entre les deux anneaux", (d.XMax, d.YMax, bas.ZMax), (d.XMax, d.YMax, haut.ZMin)),
        Cote("Ouverture de la porte", "# entre les bords arrière des montants", (g.XMax, g.YMax, z), (d.XMin, d.YMax, z)),
        Cote("Hauteur", "# en tout", (bas.XMin, 0, bas.ZMin), (bas.XMin, 0, haut.ZMax))]


def pose_cage(s: Scene) -> list[Cote]:
    f, a = s.boite("Fond du corps"), s.boite("Anneau du bas")
    vis = sorted(s.bois(CAGE_FOND, "Fond du corps"), key=lambda q: abs(q[1]))
    return [Cote("Anneau du bas", "en retrait de # tout autour : la place de la peau",
                 (a.XMax, 0, f.ZMax), (f.XMax, 0, f.ZMax)),
            Cote("Vis", "au milieu de l’anneau ; les deux des côtés à # l’une de l’autre", vis[0], vis[1])]


def anneaux(s: Scene) -> list[Cote]:
    porte, porteur, haut = (s.boite(f"Anneau {n}") for n in ("de la porte", "porteur", "du haut"))
    x = porteur.XMax
    return [Cote("Anneau porteur", "à # au-dessus de l’anneau de la porte", (x, 0, porte.ZMax), (x, 0, porteur.ZMin)),
            Cote("Anneau du haut", "à # au-dessus de l’anneau porteur", (x, 0, porteur.ZMax), (x, 0, haut.ZMin)),
            Cote("Hauteur", "# du fond au dessus du dernier anneau", (-x, 0, s.dessous), (-x, 0, haut.ZMax))]


def peau(s: Scene) -> list[Cote]:
    b, o = s.boite("Peau du corps"), s.boite("Porte arrière")
    y = b.YMax
    vis = sorted(s.vis("Vis des anneaux"), key=lambda q: (q[2], q[0]))
    return [Cote("Peau", "# de haut", (b.XMin, 0, b.ZMin), (b.XMin, 0, b.ZMax)),
            Cote("Ouverture de la porte", "commence à # du fond", (0, y, b.ZMin), (0, y, o.ZMin - 2)),
            Cote("Vis du bas", "à # du bord de la peau", (vis[0][0], vis[0][1], b.ZMin), vis[0])]


def porte(s: Scene) -> list[Cote]:
    b, l, e = s.boite("Porte arrière"), s.boite("Loquet de la porte"), s.boite("Ergots de la porte")
    z = s.p.porte_haut - 25
    return [
        Cote("Porte", "# de haut", (b.XMin, b.YMin, b.ZMin), (b.XMin, b.YMin, b.ZMax)),
        Cote("Loquet", "au milieu, à # du haut", (0, l.YMax, z), (0, l.YMax, b.ZMax)),
        Cote("Ergots", "dépassent de # sous la porte", (e.XMax, e.YMax, e.ZMin), (e.XMax, e.YMax, b.ZMin))]


def caisse(s: Scene) -> list[Cote]:
    b, e, p = s.boite("Caisse de l’eau"), s.p.eau_paroi, s.p
    y = b.YMax
    return [
        Cote("Plancher", "son dessus à # du bas", (b.XMin + e, y, b.ZMin), (b.XMin + e, y, p.bidon_bas)),
        Cote("Côtés", "à # l’un de l’autre", (b.XMin + e, y, b.ZMax), (b.XMax - e, y, b.ZMax)),
        Cote("Fente du robinet", "# entre les deux frontons", (-p.eau_fente, y, b.ZMax - 40), (p.eau_fente, y, b.ZMax - 40))]


def cales(s: Scene) -> list[Cote]:
    g, d, b = s.boite("Cale du bidon"), s.modele.piece("Cale du bidon 2").forme.BoundBox, s.boite("Caisse de l’eau")
    return [
        Cote("Cales", "# entre elles, la place du bidon", (g.XMax, g.YMax, g.ZMax), (d.XMin, d.YMax, d.ZMax)),
        Cote("Cales", "leur bout arrière à # du dehors du fronton", (d.XMax, d.YMax, d.ZMax), (d.XMax, b.YMax, d.ZMax))]


def couvercle_eau(s: Scene) -> list[Cote]:
    b, e, p = s.boite("Couvercle de l’eau"), s.p.eau_paroi, s.p
    x, sous = 115, b.ZMax - e
    return [
        Cote("Languette", "au ras du bord arrière ; descend de # sous le dessus", (p.eau_fente, b.YMax, b.ZMin),
             (p.eau_fente, b.YMax, sous)),
        Cote("Tasseaux", "leur face arrière à # du bord arrière", (x, b.YMax - e - 1, sous), (x, b.YMax, sous)),
        Cote("Tasseaux", "leur milieu à # de part et d’autre du milieu", (0, b.YMax - e - 1, sous), (x, b.YMax - e - 1, sous))]


def plateau(s: Scene) -> list[Cote]:
    b, p = s.boite("Plateau du socle"), s.p
    return [Cote("Plateau", "# de large", (b.XMin, 0, b.ZMax), (b.XMax, 0, b.ZMax)),
            Cote("Plateau", "# de long", (b.XMax, b.YMin, b.ZMax), (b.XMax, b.YMax, b.ZMax)),
            Cote("Trou du câble", "à # derrière le centre du demi-cercle", (p.cable_x, 0, b.ZMax),
                 (p.cable_x, p.cable_y, b.ZMax))]


def pied_socle(s: Scene) -> list[Cote]:
    b, f = s.boite("Plateau du socle"), s.boite("Pied")
    z, vis = b.ZMin, sorted(s.bois(PIED_SOCLE, "Pied, devant"))
    return [
        Cote("Pied", "sa face arrière à # du bord arrière du plateau", (f.XMin, f.YMax, z), (f.XMin, b.YMax, z)),
        Cote("Pied", "son côté à # du bord du plateau", (f.XMax, f.YMax, z), (b.XMax, f.YMax, z)),
        Cote("Vis de devant", "à # l’une de l’autre", vis[0], vis[1])]


def caisse_socle(s: Scene) -> list[Cote]:
    b, f, c = s.boite("Plateau du socle"), s.boite("Pied"), s.boite("Caisse de l’eau")
    z = b.ZMax
    return [
        Cote("Caisse", "à # du pied", (c.XMin, f.YMax, z), (c.XMin, c.YMin, z)),
        Cote("Caisse", "sa face arrière à # du bord arrière", (c.XMax, c.YMax, z), (c.XMax, b.YMax, z)),
        Cote("Caisse", "son côté à # du bord du plateau", (c.XMax, c.YMin + 60, z), (b.XMax, c.YMin + 60, z))]


def cable(s: Scene) -> list[Cote]:
    b, z = s.boite("Plateau du socle"), s.boite("Plateau du socle").ZMin
    brides = sorted(s.modele.piece(f"Bride du câble {i}").forme.BoundBox.Center.y for i in (1, 2, 3))
    x = s.p.cable_x + 20
    return [Cote("Rainure", "à # du milieu du plateau", (0, b.YMax, z), (s.p.cable_x, b.YMax, z)),
            Cote("Première bride", "à # du bord arrière", (x, brides[2], z), (x, b.YMax, z)),
            Cote("Dernière bride", "à # derrière le trou du câble", (x, s.p.cable_y, z), (x, brides[0], z))]


def patins(s: Scene) -> list[Cote]:
    p = s.p
    r = p.socle_rayon
    return [Cote("Patins", "leur centre à # du bord", (r - p.patin_retrait, 0, 0), (r, 0, 0)),
            Cote("Patins de devant", "tous les 30° sur le demi-cercle, soit # de l’un à l’autre",
                 (*a_l_angle(r - p.patin_retrait, 0), 0), (*a_l_angle(r - p.patin_retrait, 30), 0))]


def carte(s: Scene) -> list[Cote]:
    c, e, b = s.boite("Carte"), s.boite("Entretoises de la carte"), s.boite("Pied")
    return [Cote("Carte", "à # de la cloison, sur ses entretoises", (e.XMin, c.YMax, c.ZMax), (e.XMax, c.YMax, c.ZMax)),
            Cote("Carte", "son bord arrière à # du bord du pied", (c.XMax, c.YMax, c.ZMin), (c.XMax, b.YMax, c.ZMin))]


def batterie(s: Scene) -> list[Cote]:
    a, b, c = s.boite("Batterie"), s.boite("Pied"), s.boite("Cloison de la carte")
    return [Cote("Batterie", "# entre elle et la cloison", (a.XMax, a.YMax, a.ZMin + 20), (c.XMin, a.YMax, a.ZMin + 20)),
            Cote("Batterie", "son bord arrière à # du bord du pied", (a.XMin, a.YMax, a.ZMax), (a.XMin, b.YMax, a.ZMax))]


def trappe(s: Scene) -> list[Cote]:
    t, l, b = s.boite("Trappe"), s.boite("Loquet de la trappe"), s.boite("Aimants de la trappe")
    y, z = t.YMax, s.p.corps_bas - s.p.pied_paroi - 22
    x = l.Center.x
    return [
        Cote("Loquet", "à # du bord droit de la trappe", (x, y, z), (t.XMax, y, z)),
        Cote("Loquet", "à # du bord du haut", (x, y, z), (x, y, t.ZMax)),
        Cote("Aimants", "leur centre à # des bords gauche et droit", (t.XMin, y, b.ZMin + 4), (t.XMin + 6, y, b.ZMin + 4))]


def facade(s: Scene) -> list[Cote]:
    b, v, f = s.boite("Bouton"), s.boite("Voyant"), s.boite("Fond du corps")
    y = b.YMin
    return [Cote("Bouton", "à # au-dessus du fond", (0, y, f.ZMax), (0, y, b.Center.z)),
            Cote("Voyant", "à # au-dessus du bouton", (0, y, b.Center.z), (0, y, v.Center.z))]


def bloc_pose(s: Scene) -> list[Cote]:
    a, r, z = s.p.anneau_interieur, s.d.platine_rayon, s.dessus
    vis = sorted(q for q in s.bois(BLOC_FOND, "Platine") if q[1] < 0)
    return [Cote("Platine", "au centre : # tout autour, jusqu’à l’anneau", (r, 0, z), (a, 0, z)),
            Cote("Vis de devant", "à # l’une de l’autre", vis[0], vis[1])]


def bec_pose(s: Scene) -> list[Cote]:
    bas, b = s.boite("Bec").ZMin, s.boite("Fond du corps")
    portee, _ = dosage.sortie_bec(s.p)
    return [Cote("Bec", "descend à # sous le fond", (0, -s.d.platine_rayon, b.ZMin), (0, -s.d.platine_rayon, bas)),
            Cote("Bec", "le milieu de sa sortie à # du centre", (0, 0, bas), (0, -portee, bas))]


def joint(s: Scene) -> list[Cote]:
    j, a = s.boite("Joint du réservoir"), s.boite("Anneau porteur")
    return [Cote("Joint", "# de diamètre, au milieu de l’anneau porteur", (j.XMin, 0, j.ZMax), (j.XMax, 0, j.ZMax)),
            Cote("Joint", "son bord à # de celui de l’anneau", (0, j.YMin, j.ZMax), (0, a.YMin, j.ZMax))]


def reservoir(s: Scene) -> list[Cote]:
    c, a, t = s.boite("Réservoir"), s.boite("Anneau du haut"), s.boite("Carter du doseur")
    return [Cote("Cuve", "son bord à # sous le dessus du corps", (0, c.YMin, c.ZMax), (0, c.YMin, a.ZMax)),
            Cote("Sortie", "à # au-dessus de la trémie du doseur, sans la toucher", (0, -80, t.ZMax), (0, -80, c.ZMin))]


def couvercle(s: Scene) -> list[Cote]:
    b, c, z = s.boite("Couvercle"), s.boite("Capteur de niveau"), s.boite("Couvercle").ZMin
    pions = [sol.CenterOfMass for sol in s.modele.piece("Pions du couvercle 1").forme.Solids]
    arriere = max(pions, key=lambda q: q.y)
    return [Cote("Pions", "chacun à # du centre du couvercle", (0, 0, z), (arriere.x, arriere.y, z)),
            Cote("Pions", "dépassent de # sous le couvercle", (arriere.x, arriere.y, s.boite("Pions du couvercle").ZMin),
                 (arriere.x, arriere.y, z)),
            Cote("Capteur", "son milieu au centre, à # du bord", (c.Center.x, c.Center.y, z), (b.XMax, 0, z))]


def fermer(s: Scene) -> list[Cote]:
    b, v, a = s.boite("Couvercle"), s.boite("Verrou du couvercle"), s.boite("Peau du corps")
    return [Cote("Couvercle", "dépasse de # tout autour", (a.XMax, 0, b.ZMin), (b.XMax, 0, b.ZMin)),
            Cote("Verrou", "son axe à # sous le couvercle", (v.Center.x, v.YMax, v.Center.z), (v.Center.x, v.YMax, b.ZMin))]


def capteur_eau(s: Scene) -> list[Cote]:
    c, k = s.boite("Capteur du bidon"), s.modele.piece("Cale du bidon 2").forme.BoundBox
    return [Cote("Capteur", "son milieu à # du bout avant de la cale", (c.XMin, k.YMin, c.Center.z), (c.XMin, c.Center.y, c.Center.z)),
            Cote("Capteur", "dépasse de # de la cale, vers le bidon", (c.XMin, c.Center.y, c.ZMax), (k.XMin, c.Center.y, c.ZMax))]


def bidon(s: Scene) -> list[Cote]:
    b, (y, _), r = s.boite("Bidon d’eau"), axe_robinet(s.p), s.boite("Robinet du bidon")
    socle = s.boite("Plateau du socle").ZMax
    return [Cote("Bout du robinet", "à # au-dessus du socle : l’eau s’arrêtera là", (0, y, socle), (0, y, r.ZMin)),
            Cote("Bidon", "pendant le service, son dos à # de la caisse côté pied",
                 (0, s.p.eau_avant + s.p.eau_paroi, b.ZMax), (0, b.YMin, b.ZMax))]


def poser_couvercle_eau(s: Scene) -> list[Cote]:
    b, f = s.boite("Couvercle de l’eau"), s.boite("Trappe")
    return [Cote("Couvercle", "son bord avant à # de la trappe", (f.XMax, f.YMax, b.ZMax), (f.XMax, b.YMin, b.ZMax))]


def lest(s: Scene) -> list[Cote]:
    l, c = s.boite("Lest"), s.boite("Caisse de l’eau")
    return [Cote("Plaques", "leur bord arrière à # du dehors de la caisse", (l.XMax, l.YMax, l.ZMin), (l.XMax, c.YMax, l.ZMin))]


def plinthe(s: Scene) -> list[Cote]:
    n, c = s.boite("Plinthe"), s.boite("Caisse de l’eau")
    return [Cote("Plinthe", "à # du dehors de la caisse", (n.XMin, n.YMax, n.ZMin), (n.XMin, c.YMax, n.ZMin))]


def gamelles(s: Scene) -> list[Cote]:
    z, d, p = s.boite("Gamelle").ZMax, distance_gamelle(s.p), s.p
    a, b = (a_l_angle(d, (i - 0.5) * p.gamelle_pas) for i in (0, 1))
    eau, dos = s.boite("Gamelle d’eau"), s.boite("Plateau du socle")
    return [Cote("Gamelles", "leur centre à # de l’axe du bec", (0, 0, z), (*b, z)),
            Cote("Gamelles", "# d’un centre à l’autre", (*a, z), (*b, z)),
            Cote("Gamelle d’eau", "à # du bord arrière", (0, eau.YMax, eau.ZMin), (0, dos.YMax, eau.ZMin))]


def place(s: Scene) -> list[Cote]:
    b = s.boite("Plateau du socle")
    return [Cote("Derrière", "# jusqu’au mur", (0, b.YMax, 0), (0, b.YMax + PLACE_POUR_BOIRE, 0)),
            Cote("Socle", "# de large", (b.XMin, 0, 0), (b.XMax, 0, 0)),
            Cote("Socle", "# de long", (b.XMax, b.YMin, 0), (b.XMax, b.YMax, 0))]


def sortie_cable(s: Scene) -> list[Cote]:
    b, z = s.boite("Plateau du socle"), s.p.patin_hauteur
    return [Cote("Câble", "sort à # à droite du milieu", (0, b.YMax, z), (s.p.cable_x, b.YMax, z))]
