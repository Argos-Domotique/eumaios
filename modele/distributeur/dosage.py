"""Le bloc de dosage : le doseur, la pesée et le bec, avec leurs moteurs, leurs
capteurs et leurs fixations, sur une platine qui se pose sur le fond du corps.

De haut en bas : la trémie du carter sous le réservoir, la roue à palettes, le
bac en U qui bascule vers l’avant, l’entonnoir fixe, le col du bec.

Ce qui se lave sort sans outil : le doseur glisse vers la gauche, hors de
l’entraîneur du moteur, puis vers l’arrière ; le bac se soulève de ses berceaux ;
l’entonnoir se soulève ; le bec descend quand on tourne ses trois taquets. Les
moteurs et le capteur de poids restent en place.

Cotes dans parametres.py (Dosage), composants dans sources.py. Les pièces de bois
se collent et se vissent : leurs vis ne sont pas encore dessinées.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import FreeCAD
import Part

from distributeur import sources
from distributeur.piece import (
    ACIER, COMPOSANT, PA12, PA12_ORDINAIRE, PEINT, SILICONE, Collecte, Fixation, Piece, boite, cylindre, cylindre_x,
    cylindre_y, tronc,
)
from parametres import CROQUETTES_KG_PAR_LITRE, Parametres

GROUPE = "Bloc de dosage"
BERCEAU_X, TRAVERSE = 63.5, 8  # support de la pesée : de l’axe à un berceau ; épaisseur de la traverse
SOUS_GROUPES = ("Doseur", "Pesée", "Bec", "Châssis")

# Ce que le propriétaire sort pour le laver, sans outil.
DOSEUR_AMOVIBLE = ("Carter du doseur", "Couvercle du carter", "Roue du doseur", "Palettes souples")
LOQUETS = ("Loquet arrière du doseur", "Loquet gauche du doseur", "Taquet du bec")
# Ce que le capteur de poids porte, sans les croquettes.
PESES = ("Bac de la pesée", "Support de la pesée", "Moteur de bascule", "Palonnier de bascule", "Contact de bascule",
         "Vis du moteur de bascule", "Vis du contact de bascule", "Cale haute du capteur", "Vis haute du capteur")
# Chaque pièce imprimée déjà estimée par choix-doseur (composants.json). Le
# carter y était compté fermé par deux disques : son couvercle en fait partie.
ESTIMEES = {
    "Roue du doseur": "roue", "Carter du doseur": "carter-roue", "Couvercle du carter": "carter-roue",
    "Bac de la pesée": "bac-pesee", "Bec": "bec",
}
G = 9.81
X, Z = FreeCAD.Vector(1, 0, 0), FreeCAD.Vector(0, 0, 1)
ORIGINE = FreeCAD.Vector(0, 0, 0)


def _v(x, y, z=0.0) -> FreeCAD.Vector:
    return FreeCAD.Vector(x, y, z)


def _tourne(forme, centre, axe, degres) -> Part.Shape:
    forme = forme.copy()
    forme.rotate(centre, axe, degres)
    return forme


def _prisme_x(points, x0, x1) -> Part.Shape:
    """Un contour (y, z) tiré de x0 à x1."""
    contour = [_v(x0, y, z) for y, z in points]
    return Part.Face(Part.makePolygon([*contour, contour[0]])).extrude(_v(x1 - x0, 0, 0))


# --- Cotes déduites -------------------------------------------------------------


def dessus_fond(p: Parametres) -> float:
    return p.corps_bas + p.fond_epaisseur


def dessus_platine(p: Parametres) -> float:
    return dessus_fond(p) + p.dosage.platine_epaisseur


def entraxe(p: Parametres) -> float:
    """De l’axe du bec à celui de son moteur, posé devant."""
    return p.dosage.denture_module * p.dosage.denture_dents


def diametre_bec() -> float:
    return sources.forme("bec", "Tube de # mm de diamètre intérieur")[0]


def sortie_bec(p: Parametres) -> tuple[float, float]:
    """Distance à l’axe de rotation et hauteur du centre de la sortie du bec."""
    d = p.dosage
    return d.bec_portee, d.bec_coude - d.bec_portee * math.tan(math.radians(d.bec_pente))


def pivot_bac(p: Parametres) -> float:
    """De l’axe de bascule au-dessous du bac. L’axe est à égale distance du fond
    et des deux lèvres : c’est le plus petit cercle que le bac balaie."""
    d = p.dosage
    return ((d.bac_largeur / 2) ** 2 + d.bac_hauteur ** 2) / (2 * d.bac_hauteur)


def carter_retenu() -> tuple[float, float]:
    """Le rayon intérieur du carter et sa demi-longueur."""
    diametre, longueur = sources.forme("carter-roue", "Tube de # mm de diamètre intérieur et # mm de long")
    return diametre / 2, longueur / 2


def haut_tremie(p: Parametres) -> float:
    return p.dosage.doseur_axe + carter_retenu()[0] + p.dosage.tremie_hauteur


def roue_retenue() -> tuple[float, float, int]:
    """Rayon du moyeu, demi-longueur, nombre de palettes."""
    diametre, longueur, nombre = sources.forme(
        "roue", "Tube de # mm de diamètre et # mm de long, paroi de 3 mm, et # porte-palettes")
    return diametre / 2, longueur / 2, int(nombre)


def poche_g(p: Parametres) -> float:
    """Les croquettes d’une poche pleine, entre deux palettes."""
    r, m, nombre = roue_retenue()
    surface = math.pi * (carter_retenu()[0] ** 2 - r ** 2) / nombre
    return surface * 2 * m / 1e6 * CROQUETTES_KG_PAR_LITRE * 1000


# --- Formes ---------------------------------------------------------------------


def _denture(p: Parametres, z0: float, z1: float) -> Part.Shape:
    """Une roue dentée à développante (20°), une dent vers l’avant (−y)."""
    d = p.dosage
    m, n = d.denture_module, d.denture_dents
    primitif = m * n / 2
    base = primitif * math.cos(math.radians(20))

    def inv(a):
        return math.tan(a) - a

    def demi_dent(r):
        return (math.pi * m / 2 - d.denture_jeu) / (2 * primitif) + inv(math.radians(20)) - inv(math.acos(base / r))

    rayons = [primitif + m * k for k in (-1.2, -0.4, 0.3, 1)]
    points = []
    for i in range(n):
        milieu = -math.pi / 2 + 2 * math.pi * i / n
        flanc = [(r, demi_dent(r)) for r in rayons]
        for r, a in [(r, -a) for r, a in flanc] + flanc[::-1]:
            points.append(_v(r * math.cos(milieu + a), r * math.sin(milieu + a), z0))
    return Part.Face(Part.makePolygon([*points, points[0]])).extrude(_v(0, 0, z1 - z0))


def _couronne(p: Parametres, moyeu: float) -> Part.Shape:
    """La roue dentée, évidée entre son moyeu et sa jante."""
    d = p.dosage
    z = dessus_fond(p) + 1
    forme = _denture(p, z, z + d.denture_epaisseur)
    jante = d.denture_module * (d.denture_dents / 2 - 1.2) - 2
    creux = cylindre(jante, z + 2, z + d.denture_epaisseur).cut(cylindre(moyeu, z + 2, z + d.denture_epaisseur))
    return forme.cut(creux)


def bec(p: Parametres, angle: float = 0.0) -> Part.Shape:
    """Le bec tourné vers `angle` (degrés depuis l’avant) : sa couronne dentée, son
    col sur l’axe, son tube en pente coupé à plat."""
    d = p.dosage
    pente = math.radians(d.bec_pente)
    haut = dessus_fond(p) + 1 + d.denture_epaisseur
    coude = _v(0, 0, d.bec_coude)
    axe = _v(0, -math.cos(pente), -math.sin(pente))

    def plein(col, tube):
        return (cylindre(col, d.bec_coude, haut).fuse(Part.makeSphere(col, coude))
                .fuse(Part.makeCylinder(tube, 2 * d.bec_portee, coude, axe)))

    r = diametre_bec() / 2
    forme = plein(d.bec_col + d.paroi, r + d.paroi).fuse(_couronne(p, d.bec_col + d.paroi))
    forme = forme.cut(plein(d.bec_col, r)).cut(cylindre(d.bec_col, d.bec_coude, haut + 1))
    forme = forme.common(boite(-500, 500, -500, 500, sortie_bec(p)[1], haut))
    return _tourne(forme, ORIGINE, Z, angle)


def pignon(p: Parametres, angle: float = 0.0) -> Part.Shape:
    """Le pignon du moteur, quand le bec est tourné vers `angle`."""
    centre = _v(0, -entraxe(p))
    z = dessus_fond(p) + 1
    forme = _couronne(p, 10)
    for i in range(6):  # allégé
        a = math.radians(60 * i)
        forme = forme.cut(cylindre(10, z, z + 2, 26 * math.cos(a), 26 * math.sin(a)))
    # Une dent de la couronne est devant : le pignon y présente un creux.
    forme = _tourne(forme, ORIGINE, Z, 180 + 180 / p.dosage.denture_dents)
    forme.translate(centre)
    forme = forme.cut(cylindre(3, z - 1, z + 20, 0, -entraxe(p)))
    return _tourne(forme, centre, Z, -angle)


def entonnoir(p: Parametres) -> Part.Shape:
    """Fixe, posé sur la platine : il rassemble ce que le bac verse dans le col."""
    d = p.dosage
    z, pente, e = dessus_platine(p), math.radians(d.entonnoir_pente), d.paroi
    h = 85
    en_plus = e / math.sin(pente)

    def forme(cone, mur, dessous):
        corps = tronc(d.entonnoir_sortie + cone, d.entonnoir_sortie + cone + h / math.tan(pente), z, z + h)
        l = d.entonnoir_demi_largeur + mur
        corps = corps.common(boite(-l, l, -d.entonnoir_avant - mur, d.entonnoir_arriere + mur, z, z + h))
        return corps.fuse(cylindre(d.entonnoir_sortie + mur, z - dessous, z + 1))

    dehors = forme(en_plus, e, 12).fuse(cylindre(d.entonnoir_sortie + 14, z, z + 2))
    coque = dehors.cut(forme(0, 0, 13))
    # Plus haut devant, où les croquettes arrivent ; plus bas derrière.
    garde = _prisme_x([(-90, z - 20), (90, z - 20), (90, z + 42), (25, z + 42), (-25, z + 58), (-50, z + h),
                       (-90, z + h)], -90, 90)
    return coque.common(garde)


def _u(p: Parametres, retrait: float, x: float) -> Part.Shape:
    """Le volume du bac, rétréci de `retrait`, de −x à x."""
    d = p.dosage
    bas = d.pesee_axe - pivot_bac(p)
    r = d.bac_largeur / 2
    return (cylindre_x(r - retrait, -x, x, 0, bas + r)
            .fuse(boite(-x, x, -r + retrait, r - retrait, bas + r, bas + d.bac_hauteur)))


def interieur_bac(p: Parametres) -> Part.Shape:
    return _u(p, p.dosage.paroi, p.dosage.bac_longueur / 2 - p.dosage.paroi)


def bac(p: Parametres, degres: float = 0.0) -> Part.Shape:
    """Le bac de la pesée, basculé vers l’avant de `degres`."""
    d = p.dosage
    x, z, r, bout = d.bac_longueur / 2, d.pesee_axe, d.tourillon, d.tourillon_bout
    forme = _u(p, 0, x).cut(interieur_bac(p))
    for x0, x1 in ((x, bout), (-bout, -x)):
        forme = forme.fuse(cylindre_x(r, x0, x1, 0, z).cut(cylindre_x(r - 2, x0, x1, 0, z)))
    # À droite, une fente verticale reçoit la languette du moteur.
    forme = forme.cut(boite(bout - 5.5, bout + 1, -1.8, 1.8, z - r, z + r))
    # À gauche, un doigt appuie sur le contact quand le bac est revenu.
    forme = forme.fuse(boite(-bout - 4, -bout, -r, 30, z - 7, z - 1))
    return _tourne(forme, _v(0, 0, z), X, degres)


def _tremie(p: Parametres, mur: float) -> Part.Shape:
    """Du rond du réservoir au rectangle de la roue : quatre plans dans un cylindre."""
    d = p.dosage
    rayon, l = carter_retenu()
    z = d.doseur_axe + rayon
    r = d.tremie_rayon

    def rectangle(x, y, z):
        coins = [_v(-x, -y, z), _v(x, -y, z), _v(x, y, z), _v(-x, y, z)]
        return Part.makePolygon([*coins, coins[0]])

    # `mur` se mesure à travers la paroi : en pente, elle est plus large à l’horizontale.
    mur_x, mur_y = (mur / math.sin(math.atan(d.tremie_hauteur / (r - bas))) for bas in (l, d.carter_entree))
    pans = Part.makeLoft([rectangle(l + mur_x, d.carter_entree + mur_y, z),
                          rectangle(r + mur_x, r + mur_y, z + d.tremie_hauteur)], True, True)
    return pans.common(cylindre(r + mur, z, z + d.tremie_hauteur))


def carter(p: Parametres) -> Part.Shape:
    """Le carter et sa trémie, d’une pièce, ouvert à gauche pour passer la roue."""
    d = p.dosage
    r, l = carter_retenu()
    z, e, m = d.doseur_axe, d.carter_paroi, d.paroi
    bas, entree = z - d.carter_coupe, d.carter_entree
    dehors = (cylindre_x(r + e, -l, l + m, 0, z)
              .fuse(boite(-l - m, l + m, -entree - m, entree + m, z + 35, z + r))
              .fuse(_tremie(p, m)))
    dedans = (cylindre_x(r, -l, l, 0, z)
              .fuse(boite(-l, l, -entree, entree, z + 35, z + r))
              .fuse(_tremie(p, 0)))
    # À gauche de la roue, la place du couvercle.
    forme = dehors.cut(cylindre_x(r + e + 0.2, -l - 10, -l, 0, z)).cut(dedans)
    for cote in (0, 180):  # nervures où les clips du couvercle s’accrochent
        forme = forme.fuse(_tourne(_secteur_x(r + e - 0.5, r + e + 1.2, 12, -l + 8, -l + 10, z), _v(0, 0, z), X, cote))
    forme = forme.cut(boite(-200, 200, -200, 200, bas - 100, bas))
    semelle = boite(-l - 15, l + 15, -l - 15, l + 15, bas, bas + 2)
    semelle = semelle.fuse(boite(l + 13, l + 15, -44, -16, bas, bas + 17))  # appuie sur le contact « doseur en place »
    semelle = semelle.cut(boite(-l, l, -d.carter_sortie, d.carter_sortie, bas - 1, bas + 3))
    forme = forme.fuse(semelle).cut(cylindre_x(r, -l, l, 0, z))
    return forme.cut(cylindre_x(10, l - 1, l + 5, 0, z))


def _secteur_x(r0, r1, demi_angle, x0, x1, z) -> Part.Shape:
    """Un secteur d’anneau autour d’un axe le long de x, centré vers +y."""
    a = math.radians(demi_angle)
    coin = _prisme_x([(0, z), (2 * r1 * math.cos(a), z - 2 * r1 * math.sin(a)),
                      (2 * r1 * math.cos(a), z + 2 * r1 * math.sin(a))], x0, x1)
    return cylindre_x(r1, x0, x1, 0, z).cut(cylindre_x(r0, x0, x1, 0, z)).common(coin)


def couvercle_carter(p: Parametres) -> Part.Shape:
    """Il ferme le carter à gauche et porte le bout de la roue. Deux clips."""
    d = p.dosage
    r, l = carter_retenu()
    z, e, m = d.doseur_axe, d.carter_paroi, d.paroi
    bord = r + e
    forme = cylindre_x(bord, -l - m, -l, 0, z)
    moyeu = roue_retenue()[0] + d.jeu_impression
    forme = forme.fuse(cylindre_x(moyeu + m, -l, -l + 5, 0, z).cut(cylindre_x(moyeu, -l, -l + 5, 0, z)))
    for cote in (0, 180):
        clip = (_secteur_x(bord - 2, bord + 3, 10, -l - m, -l, z)
                .fuse(_secteur_x(bord + 1.5, bord + 3, 10, -l - m, -l + 12, z))
                .fuse(_secteur_x(bord + 0.3, bord + 3, 10, -l + 10.2, -l + 12, z)))
        forme = forme.fuse(_tourne(clip, _v(0, 0, z), X, cote))
    # En bas, il s’arrête au-dessus de la semelle du carter.
    return forme.cut(boite(-200, 200, -200, 200, z - 200, z - d.carter_coupe + 2.3))


def _hexagone(plat, x0, x1, z) -> Part.Shape:
    r = plat / math.sqrt(3)
    return _prisme_x([(r * math.cos(math.radians(60 * i)), z + r * math.sin(math.radians(60 * i))) for i in range(6)],
                     x0, x1)


def _autour(forme, p: Parametres, i: int) -> Part.Shape:
    return _tourne(forme, _v(0, 0, p.dosage.doseur_axe), X, 360 * i / roue_retenue()[2])


def roue(p: Parametres) -> Part.Shape:
    """Un moyeu creux à six fentes ; deux nervures tiennent chaque palette droite."""
    d = p.dosage
    r, m, nombre = roue_retenue()
    z, e, paroi = d.doseur_axe, d.palette_epaisseur, d.roue_paroi
    _, l = carter_retenu()
    forme = cylindre_x(r, -m, m, 0, z)
    for i in range(nombre):
        forme = forme.fuse(_autour(boite(-m + 5, m, -e / 2 - 0.2 - d.paroi, e / 2 + 0.2 + d.paroi, z + r - 1, z + r + 6),
                                   p, i))
    forme = forme.cut(cylindre_x(r - paroi, -m, m - 2, 0, z))
    for i in range(nombre):
        forme = forme.cut(_autour(boite(-m + 4.5, m - 4.5, -e / 2 - 0.2, e / 2 + 0.2, z + 10, z + r + 7), p, i))
    # Le bout du moyeu tourne dans le carter et reçoit l’entraîneur du moteur.
    forme = forme.fuse(cylindre_x(9.5, m - 2, l + 14, 0, z))
    return forme.cut(_hexagone(11, l, l + 15, z))


def palettes(p: Parametres) -> Part.Shape:
    """Les palettes au repos. Deux encoches les bloquent dans leur fente : le
    silicone plie pour y entrer."""
    d = p.dosage
    r, _, nombre = roue_retenue()
    (longueur, hauteur), e, z = d.palette, d.palette_epaisseur, d.doseur_axe
    haut = z + carter_retenu()[0] - 0.5
    plaque = boite(-longueur / 2, longueur / 2, -e / 2, e / 2, haut - hauteur, haut)
    for cote in (-1, 1):
        x = sorted((cote * longueur / 2, cote * (longueur / 2 - 5)))
        plaque = plaque.cut(boite(*x, -e, e, z + r - d.roue_paroi - 0.5, z + r + 6.5))
    # À droite, le fond du moyeu.
    plaque = plaque.cut(boite(longueur / 2 - d.roue_paroi - 0.5, longueur / 2, -e, e, z, z + r))
    return Part.makeCompound([_autour(plaque, p, i) for i in range(nombre)])


# --- Composants du commerce -------------------------------------------------------


@dataclass(frozen=True)
class Servomoteur:
    """Le DSS-M15S dans son repère : l’axe de sortie le long de z, qui pointe vers
    le bas et finit en z = 0 ; corps et pattes le long de x. Le plan ne donne pas la
    hauteur des pattes : 10 mm sous la face de l’axe, une estimation à mesurer."""

    forme: Part.Shape
    trous: tuple[tuple[float, float], ...]
    face: float  # de z = 0 à la face d’où sort l’axe
    pattes: float  # de z = 0 au-dessous des pattes
    long_corps: tuple[float, float]


AXE_SERVO, PATTES_SERVO, PATTES_EPAISSEUR = 7.0, 10.0, 2.5


def servomoteur(id_: str) -> Servomoteur:
    total, largeur, hauteur = sources.cotes(id_)
    corps, = sources.cotes(id_, "corps de # mm")
    bord, = sources.cotes(id_, "à # mm du bord")
    trou, long_, large = sources.lire("Ø # mm, entraxes de # × # mm", sources.fixation(id_))
    x0, x1, y = -bord, corps - bord, largeur / 2
    milieu, z = (x0 + x1) / 2, AXE_SERVO + PATTES_SERVO
    forme = boite(x0, x1, -y, y, AXE_SERVO, hauteur).fuse(
        boite(milieu - total / 2, milieu + total / 2, -y, y, z, z + PATTES_EPAISSEUR))
    trous = tuple((milieu + a * long_ / 2, b * large / 2) for a in (-1, 1) for b in (-1, 1))
    for a, b in trous:
        forme = forme.cut(cylindre(trou / 2, z, z + PATTES_EPAISSEUR, a, b))
    return Servomoteur(forme.fuse(cylindre(2.9, 0, AXE_SERVO)), trous, AXE_SERVO, z, (x0, x1))


# --- Assemblage -------------------------------------------------------------------


@dataclass
class _Bloc:
    """Les pièces du bloc, percées avant d’être ajoutées au modèle."""

    collecte: Collecte
    formes: dict[str, Part.Shape] = field(default_factory=dict)
    details: dict[str, tuple] = field(default_factory=dict)

    def poser(self, sous_groupe, designation, materiau, section, forme, masse_g=None, fixations=()) -> None:
        self.formes[designation] = forme
        self.details[designation] = (sous_groupe, materiau, section, masse_g, fixations)

    def visser(self, sous_groupe, designation, filetage, longueur, places, sens, dans, ecrou=False, noyee=False) -> None:
        """Des vis identiques : `places`, le dessous de chaque tête ; `sens`, vers
        la pointe. Elles percent les pièces `dans`. Une tête `noyee` perce aussi."""
        corps, d = [], filetage
        for place in places:
            tige = Part.makeCylinder(d / 2, longueur, place, sens)
            recul = sens * (-0.6 * d)
            tete = Part.makeCylinder(d * 0.95, 0.6 * d, place if noyee else place + recul, sens)
            vis = tige.fuse(tete)
            if ecrou:
                vis = vis.fuse(Part.makeCylinder(d * 0.95, 0.8 * d, place + sens * (longueur - 0.8 * d), sens))
            corps.append(vis)
            for nom in dans:
                self.formes[nom] = self.formes[nom].cut(tige)
                if noyee:
                    self.formes[nom] = self.formes[nom].cut(tete)
        nom = f"M{d:g}" if d == int(d) else f"Ø {d:g}".replace(".", ",")  # métrique, ou à bois
        self.poser(sous_groupe, designation, ACIER, f"{len(places)} × {nom} × {longueur:g} mm", Part.makeCompound(corps),
                   fixations=[Fixation(tuple(place), tuple(sens), longueur) for place in places])

    def finir(self) -> None:
        for designation, (sous_groupe, materiau, section, masse_g, fixations) in self.details.items():
            self.collecte.ajouter(GROUPE, designation, materiau, section, self.formes[designation], masse_g,
                                  sous_groupe=sous_groupe, fixations=fixations)


def _platine(b: _Bloc, p: Parametres) -> None:
    d = p.dosage
    z0, z1 = dessus_fond(p), dessus_platine(p)
    y = -entraxe(p)
    logement = entraxe(p) / 2 + d.denture_module + 1.5
    forme = cylindre(d.platine_rayon, z0, z1).cut(cylindre(d.entonnoir_sortie + d.paroi + 1, z0, z1))
    forme = forme.cut(cylindre(logement, z0, z0 + d.logement)).cut(cylindre(logement, z0, z0 + d.logement, 0, y))
    forme = forme.cut(cylindre(8, z0, z1, 0, y))
    b.poser("Châssis", "Platine", PEINT, f"Ø {2 * d.platine_rayon:g} × {d.platine_epaisseur:g} mm", forme)


def _joues(b: _Bloc, p: Parametres) -> None:
    d = p.dosage
    z0, z1, e = dessus_platine(p), d.joue_haut, d.joue_epaisseur
    tablette = d.doseur_axe - d.carter_coupe
    contour = [(-85, z0), (-45, z0), (-45, 655), (85, 655), (85, z0), (115, z0), (115, z1), (-85, z1)]
    b.poser("Châssis", "Joue gauche", PEINT, f"Contreplaqué de {e:g} mm",
            _prisme_x(contour, -d.joue_gauche - e, -d.joue_gauche))
    b.poser("Châssis", "Joue droite", PEINT, f"Contreplaqué de {e:g} mm",
            _prisme_x(contour, d.joue_droite, d.joue_droite + e))
    _, l = carter_retenu()
    forme = boite(-d.joue_gauche, d.joue_droite, -70, 85, tablette - d.tablette_epaisseur, tablette)
    forme = forme.cut(boite(-l - 2, l + 2, -d.carter_sortie - 3, d.carter_sortie + 3, 0, tablette))
    b.poser("Châssis", "Tablette du doseur", PEINT, f"Contreplaqué de {d.tablette_epaisseur:g} mm", forme)
    b.poser("Châssis", "Butée du doseur", PEINT, "Tasseau de 8 × 8 mm", boite(-57, 57, -65.5, -57.5, tablette, tablette + 8))
    b.poser("Châssis", "Loquet arrière du doseur", PA12_ORDINAIRE, "40 × 8 × 4 mm",
            boite(-20, 20, 57.5, 65.5, tablette, tablette + 4))
    b.poser("Châssis", "Loquet gauche du doseur", PA12_ORDINAIRE, "30 × 10 × 4 mm",
            boite(-d.joue_gauche + 0.5, -l - 15.5, -5, 5, tablette, tablette + 4))
    for designation, x, y in (("Loquet arrière du doseur", 14, 61.5), ("Loquet gauche du doseur", -82, 0)):
        b.visser("Châssis", f"Vis du {designation[0].lower()}{designation[1:]}", 4, 12, [_v(x, y, tablette + 4)], -Z,
                 (designation, "Tablette du doseur"))


def _doseur(b: _Bloc, p: Parametres) -> None:
    S, d, z = "Doseur", p.dosage, p.dosage.doseur_axe
    r, l = carter_retenu()
    r_roue, m, nombre = roue_retenue()
    b.poser(S, "Carter du doseur", PA12, f"Intérieur Ø {2 * r:g} × {2 * l:g} mm, avec sa trémie", carter(p))
    b.poser(S, "Couvercle du carter", PA12, f"Ø {2 * (r + d.carter_paroi):g} mm, deux clips", couvercle_carter(p))
    b.poser(S, "Roue du doseur", PA12, f"Ø {2 * r_roue:g} × {2 * m:g} mm, {nombre} fentes", roue(p))
    b.poser(S, "Palettes souples", SILICONE,
            f"{nombre} palettes de {d.palette[0]:g} × {d.palette[1]:g} × {d.palette_epaisseur:g} mm", palettes(p))

    # Le moteur, dans un logement de 5 mm creusé dans la joue droite.
    id_ = "moteur-doseur"
    d_mot, l_mot = sources.cotes(id_, "Ø # × # mm")
    l_axe, = sources.cotes(id_, "plus # mm d’axe")
    d_axe, = sources.cotes(id_, "axe de Ø # mm")
    decalage, = sources.cotes(id_, "décalé de # mm")
    cercle, = sources.lire("cercle de # mm", sources.fixation(id_))
    face = d.joue_droite + 5
    zm = z - decalage
    b.formes["Joue droite"] = (b.formes["Joue droite"].cut(cylindre_x(d_mot / 2 + 1, face, face + 10, 0, zm))
                               .cut(cylindre_x(10, d.joue_droite - 1, face, 0, z)))
    b.poser(S, "Moteur du doseur", COMPOSANT, f"Ø {d_mot:g} × {l_mot:g} mm",
            cylindre_x(d_mot / 2, face, face + l_mot, 0, zm).fuse(cylindre_x(d_axe / 2, face - l_axe, face, 0, z)),
            sources.masse_g(id_))
    # Les deux trous du haut sont pris par le passage de l’axe : quatre vis suffisent.
    places = [_v(d.joue_droite, cercle / 2 * math.cos(a), zm + cercle / 2 * math.sin(a))
              for a in (math.radians(g) for g in (0, 180, 240, 300))]
    b.visser(S, "Vis du moteur du doseur", 3, 8, places, X, ("Joue droite", "Moteur du doseur"))
    entraineur = cylindre_x(9, l + 15.5, d.joue_droite - 0.5, 0, z).fuse(_hexagone(10.5, l + 3, l + 15.5, z))
    b.poser(S, "Entraîneur du doseur", PA12_ORDINAIRE, "Six pans de 10,5 mm, sur l’axe du moteur",
            entraineur.cut(cylindre_x(d_axe / 2, face - l_axe, face, 0, z)))

    # Le contact « doseur en place » : le même microrupteur que pour la bascule.
    long_, large, haut = sources.cotes("fin-bascule")
    x, z0 = d.joue_droite, z - d.carter_coupe + 1
    b.poser(S, "Contact « doseur en place »", COMPOSANT, f"{long_:g} × {large:g} × {haut:g} mm",
            boite(x - large, x, -30 - long_ / 2, -30 + long_ / 2, z0, z0 + haut), sources.masse_g("fin-bascule"))
    _visser_contact(b, S, "Contact « doseur en place »", "Vis du contact « doseur en place »", "Joue droite",
                    x - large, 1, -30, z0 + haut / 2, 25)


def _visser_contact(b, sous_groupe, contact, designation, support, x, sens, y, z, longueur, noyee=False) -> None:
    trou, ecart_y, ecart_z = sources.lire("Ø # mm, entraxes de # × # mm", sources.fixation("fin-bascule"))
    assert trou > 3
    places = [_v(x, y + c * ecart_y / 2, z + c * ecart_z / 2) for c in (-1, 1)]
    b.visser(sous_groupe, designation, 3, longueur, places, X * sens, (contact, support), ecrou=True, noyee=noyee)


def _pesee(b: _Bloc, p: Parametres) -> None:
    S, d, z = "Pesée", p.dosage, p.dosage.pesee_axe
    bas, t = dessus_platine(p), d.tole
    b.poser(S, "Bac de la pesée", PA12,
            f"{d.bac_longueur:g} × {d.bac_largeur:g} × {d.bac_hauteur:g} mm, fond rond", bac(p))

    # Le capteur est une poutre : fixé à gauche à la platine, il porte tout à droite.
    long_, large, haut = sources.cotes("capteur-poids")
    y0, cale, cale_haute = 62, 4, 3
    ym, dessus = y0 + large / 2, bas + cale + haut + cale_haute
    b.poser(S, "Cale basse du capteur", PEINT, f"25 × {large:g} × {cale} mm",
            boite(-long_ / 2, -long_ / 2 + 25, y0, y0 + large, bas, bas + cale))
    b.poser(S, "Capteur de poids", COMPOSANT, f"{long_:g} × {large:g} × {haut:g} mm",
            boite(-long_ / 2, long_ / 2, y0, y0 + large, bas + cale, bas + cale + haut), sources.masse_g("capteur-poids"))
    b.poser(S, "Cale haute du capteur", PEINT, f"25 × {large:g} × {cale_haute} mm",
            boite(long_ / 2 - 25, long_ / 2, y0, y0 + large, dessus - cale_haute, dessus))

    # Le support : une traverse, deux berceaux ouverts en haut, la plaque du moteur.
    servo = servomoteur("moteur-bascule")
    x0 = d.tourillon_bout + 2  # le bout de l’axe du moteur
    xb, xm = BERCEAU_X, x0 + servo.pattes - t  # les berceaux ; la plaque, derrière les pattes
    arriere = (60, 79)
    traverse = boite(-xb - t, xm + t, *arriere, dessus, dessus + TRAVERSE)

    def berceau(x, dessous):
        bras = boite(x, x + t, -14, arriere[1], dessous, z + 1).fuse(boite(x, x + t, *arriere, dessus, z + 1))
        encoche = d.tourillon + 0.3
        return bras.cut(cylindre_x(encoche, x - 1, x + t + 1, 0, z)).cut(boite(x - 1, x + t + 1, -encoche, encoche, z, z + 9))

    y_s, z_s = servo.long_corps, 10.3
    plaque = boite(xm, xm + t, y_s[0] - 13, arriere[1], z - 17, z + 17).fuse(boite(xm, xm + t, *arriere, dessus, z + 17))
    plaque = plaque.cut(boite(xm - 1, xm + t + 1, y_s[0] - 0.5, y_s[1] + 0.5, z - z_s, z + z_s))
    support = traverse.fuse(berceau(xb, z - 25)).fuse(berceau(-xb - t, z - 45)).fuse(plaque)
    b.poser(S, "Support de la pesée", PEINT, f"Contreplaqué de {t:g} et 8 mm", support)

    # Le moteur de bascule, son axe vers la gauche : z → −x, x → y.
    matrice = FreeCAD.Matrix(0, 0, 1, x0, 1, 0, 0, 0, 0, 1, 0, z, 0, 0, 0, 1)
    l_s, e_s, h_s = sources.cotes("moteur-bascule")
    b.poser(S, "Moteur de bascule", COMPOSANT, f"{l_s:g} × {e_s:g} × {h_s:g} mm",
            servo.forme.transformGeometry(matrice), sources.masse_g("moteur-bascule"))
    palonnier = cylindre_x(10, x0 - 1, x0 + 4, 0, z).fuse(boite(x0 - 6, x0 - 1, -1.4, 1.4, z - 7.5, z + 7.5))
    b.poser(S, "Palonnier de bascule", PA12_ORDINAIRE, "Languette de 2,8 × 15 mm", palonnier.cut(
        cylindre_x(2.9, x0, x0 + 10, 0, z)))
    xp = x0 + servo.pattes + PATTES_EPAISSEUR
    b.visser(S, "Vis du moteur de bascule", 4, 14, [_v(xp, a, z + c) for a, c in servo.trous], -X,
             ("Support de la pesée", "Moteur de bascule"), ecrou=True)

    # Le contact de bascule, sous le doigt du bac.
    long_c, large_c, haut_c = sources.cotes("fin-bascule")
    xg, zc = -xb - t, z - 43 + haut_c / 2
    b.poser(S, "Contact de bascule", COMPOSANT, f"{long_c:g} × {large_c:g} × {haut_c:g} mm",
            boite(xg - large_c, xg, 8, 8 + long_c, zc - haut_c / 2, zc + haut_c / 2), sources.masse_g("fin-bascule"))
    _visser_contact(b, S, "Contact de bascule", "Vis du contact de bascule", "Support de la pesée",
                    -xb, -1, 8 + long_c / 2, zc, 18, noyee=True)

    # Les vis du capteur : M4 sous la platine, M5 sur la traverse.
    b.visser(S, "Vis basse du capteur", 4, 30, [_v(-long_ / 2 + a, ym, bas - d.platine_epaisseur) for a in (5, 20)], Z,
             ("Platine", "Cale basse du capteur", "Capteur de poids"), noyee=True)
    b.visser(S, "Vis haute du capteur", 5, 20, [_v(long_ / 2 - a, ym, dessus + TRAVERSE) for a in (5, 20)], -Z,
             ("Support de la pesée", "Cale haute du capteur", "Capteur de poids"))


ANGLES_TAQUETS = (70, 180, 290)


def _taquet(p: Parametres, angle: float, ouvert: bool = False) -> Part.Shape:
    """Une patte sous la couronne du bec ; ouverte, elle tourne d’un quart de tour."""
    z = dessus_fond(p)
    forme = boite(-6, 6, -70, -41, z - 4, z).cut(cylindre(2, z - 4, z, 0, -64))
    if ouvert:
        forme = _tourne(forme, _v(0, -64), Z, 90)
    return _tourne(forme, ORIGINE, Z, angle)


def taquets(p: Parametres, ouverts: bool = False) -> Part.Shape:
    return Part.makeCompound([_taquet(p, a, ouverts) for a in ANGLES_TAQUETS])


def _bec(b: _Bloc, p: Parametres) -> None:
    S, d = "Bec", p.dosage
    z, bas, y = dessus_fond(p), dessus_platine(p), -entraxe(p)
    b.poser(S, "Entonnoir du bec", PA12, f"Sortie Ø {2 * d.entonnoir_sortie:g} mm, posé sur la platine", entonnoir(p))
    b.poser(S, "Bec", PA12, f"Tube de {diametre_bec():g} mm de diamètre intérieur, couronne de {d.denture_dents} dents",
            bec(p))
    b.poser(S, "Pignon du bec", PA12_ORDINAIRE, f"{d.denture_dents} dents, module {d.denture_module:g}", pignon(p))
    b.poser(S, "Taquet du bec", PA12_ORDINAIRE, "3 pattes de 29 × 12 × 4 mm", taquets(p))
    places = []
    for a in ANGLES_TAQUETS:
        angle = math.radians(a)
        places.append(_v(64 * math.sin(angle), -64 * math.cos(angle), z - 4))
    b.visser(S, "Vis des taquets", 4, 16, places, Z, ("Platine", "Taquet du bec"))

    servo = servomoteur("moteur-bec")
    matrice = FreeCAD.Matrix(1, 0, 0, 0, 0, 1, 0, y, 0, 0, 1, bas - 5, 0, 0, 0, 1)
    l, e, h = sources.cotes("moteur-bec")
    b.poser(S, "Moteur du bec", COMPOSANT, f"{l:g} × {e:g} × {h:g} mm", servo.forme.transformGeometry(matrice),
            sources.masse_g("moteur-bec"))
    b.formes["Pignon du bec"] = b.formes["Pignon du bec"].cut(b.formes["Moteur du bec"])
    pattes = bas - 5 + servo.pattes
    milieu = sum(servo.long_corps) / 2
    cales = [boite(*sorted((milieu + c * 20.3, milieu + c * (l / 2 + 2))), y - e / 2, y + e / 2, bas, pattes) for c in (-1, 1)]
    b.poser(S, "Cales du moteur du bec", PEINT, f"2 cales de {pattes - bas:g} mm", Part.makeCompound(cales))
    b.visser(S, "Vis du moteur du bec", 3.5, 20, [_v(a, y + c, pattes + PATTES_EPAISSEUR) for a, c in servo.trous], -Z,
             ("Cales du moteur du bec", "Platine"))


def ajouter(c: Collecte, p: Parametres) -> None:
    """Ajoute le bloc au modèle, à sa place dans le corps."""
    b = _Bloc(c)
    for dessiner in (_platine, _joues, _doseur, _pesee, _bec):
        dessiner(b, p)
    b.finir()


# --- Ce que le bloc garantit --------------------------------------------------------


@dataclass(frozen=True)
class ChargePesee:
    """Ce que voit le capteur de poids, au pire."""

    pieces_g: float
    croquettes_g: float
    choc_g: float  # une poche pleine qui tombe d’un coup, l’effort ramené en grammes

    @property
    def total_g(self) -> float:
        return self.pieces_g + self.croquettes_g + self.choc_g


def charge_pesee(p: Parametres, pieces: tuple[Piece, ...]) -> ChargePesee:
    d = p.dosage
    portees = sum(x.masse_kg * 1000 for x in pieces if x.designation in PESES)
    chute = (d.doseur_axe - d.carter_coupe - d.pesee_axe + pivot_bac(p)) / 1000
    vitesse = math.sqrt(2 * G * chute)
    return ChargePesee(portees, d.versement_g, poche_g(p) * vitesse / d.choc_arret_s / G)


def places_de_repli(p: Parametres) -> dict[str, tuple[Part.Shape, tuple[str, ...]]]:
    """Par remplaçant (composants.json) : son encombrement à sa place, et les
    pièces qu’il remplace ou qui se redessinent avec lui."""
    d = p.dosage
    places = {}

    diametre, total, axe = sources.cotes_de("37Y3530-131", "Ø # × # mm, dont # mm d’axe")
    decalage, = sources.cotes_de("37Y3530-131", "décalé de # mm")
    face, z = d.joue_droite + 5, d.doseur_axe
    places["37Y3530-131"] = (
        cylindre_x(diametre / 2, face, face + total - axe, 0, z - decalage).fuse(cylindre_x(3, face - axe, face, 0, z)),
        ("Moteur du doseur", "Vis du moteur du doseur", "Entraîneur du doseur"))

    l, e, h = sources.cotes_de("17HM15-0904S")
    y, bas = -entraxe(p), dessus_platine(p)
    places["17HM15-0904S"] = (
        boite(-l / 2, l / 2, y - e / 2, y + e / 2, bas, bas + h).fuse(cylindre(2.5, bas - 14, bas, 0, y)),
        ("Moteur du bec", "Cales du moteur du bec", "Vis du moteur du bec", "Pignon du bec"))

    l, e, h = sources.cotes_de("KY003HMS (A3141)")
    z = dessus_fond(p)
    places["KY003HMS (A3141)"] = (_tourne(boite(-l / 2, l / 2, -60 - e, -60, z - h, z), ORIGINE, Z, 125), ())

    l, e, h = sources.cotes_de("SER0030")
    x = d.tourillon_bout + 2 + AXE_SERVO
    places["SER0030"] = (boite(x, x + e, -10, l - 10, d.pesee_axe - h / 2, d.pesee_axe + h / 2),
                         ("Moteur de bascule", "Vis du moteur de bascule", "Palonnier de bascule"))

    l, e, h = sources.cotes_de("CZL635, 5 kg")
    places["CZL635, 5 kg"] = (boite(-l / 2, l / 2, 62, 62 + e, bas + 4, bas + 4 + h),
                              ("Capteur de poids", "Vis basse du capteur", "Vis haute du capteur",
                               "Cale basse du capteur", "Cale haute du capteur"))

    l, e, h = sources.cotes_de("Grove HX711 (101020712)")
    places["Grove HX711 (101020712)"] = (boite(-l / 2, l / 2, 100, 100 + e, bas, bas + h), ())
    return places
