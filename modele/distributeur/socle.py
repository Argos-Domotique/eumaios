"""Le socle, les gamelles, le bloc d’eau et l’arrivée du câble.

Le bidon est couché sur le côté de son ouverture : il se vide en entier. Son
robinet a deux conduits, un pour l’eau, un pour l’air ; quand le bout trempe, l’air
n’entre plus et l’eau s’arrête. Le niveau de la gamelle est donc celui du bout.

Une fuite ne s’accumule pas dans la caisse : elle est ouverte à l’arrière, au ras
de son plancher. Le capteur de niveau touche le bidon, poussé par une mousse.

Cotes dans parametres.py ; gamelle, bidon et rallonge dans sources.py. Les cotes du
robinet, les arrondis du bidon et sa paroi sont estimés d’après les photos du
vendeur. Ne sont pas dessinés : les vis de la caisse (assemblage.py) et le câble
du capteur d’eau.
"""

from __future__ import annotations

import math

import FreeCAD
import Part

from distributeur import sources
from distributeur.corps import JEU, a_l_angle, dessus_socle
from distributeur.piece import (
    ACIER, BOULEAU, CAOUTCHOUC, COMPOSANT, DENSITES_G_CM3, INOX, PEINT, PLASTIQUE, Collecte, Fixation, boite, cylindre,
    cylindre_x, cylindre_y,
)
from parametres import LARGEUR_LEST, PLAQUES_LEST, PROFONDEUR_LEST, TASSEAU, Parametres

EAU = "Bloc d’eau"
# Robinet du bidon (mm), estimé : rayon du bouchon, du corps, du bout ; du
# bouchon à l’axe du corps ; de l’axe du bouchon au bas du bout.
BOUCHON, CORPS_ROBINET, BOUT = 30, 13, 10
ROBINET_SAILLIE, ROBINET_DESCENTE = 17, 55
ARRONDI_BIDON = 45
MOUSSE = 6  # derrière le capteur, comprimée


def _v(x, y, z=0.0) -> FreeCAD.Vector:
    return FreeCAD.Vector(x, y, z)


def angles_gamelles(p: Parametres) -> list[float]:
    """Degrés depuis l’avant, de la gauche vers la droite."""
    return [(i - (p.gamelles - 1) / 2) * p.gamelle_pas for i in range(p.gamelles)]


# --- Le socle et son lest -----------------------------------------------------------


def points_patins(p: Parametres) -> list[tuple[float, float]]:
    """Les patins suivent le bord du socle : c’est sur eux que l’îlot bascule."""
    r = p.socle_rayon - p.patin_retrait
    avant = [a_l_angle(r, a) for a in range(-90, 91, 30)]
    cx, cy = p.socle_rayon - p.socle_angle, p.socle_arriere - p.socle_angle
    d = p.socle_angle - p.patin_retrait
    diagonale = d * math.sqrt(0.5)
    droite = [(r, cy / 2), (cx + diagonale, cy + diagonale), (cx, cy + d)]
    return avant + droite + [(-x, y) for x, y in droite]


def _contour_socle(p: Parametres) -> Part.Shape:
    r, arriere, a = p.socle_rayon, p.socle_arriere, p.socle_angle
    c = r - a, arriere - a
    k = a * math.sqrt(0.5)
    aretes = [
        Part.Arc(_v(-r, 0), _v(0, -r), _v(r, 0)).toShape(),
        Part.makeLine(_v(r, 0), _v(r, c[1])),
        Part.Arc(_v(r, c[1]), _v(c[0] + k, c[1] + k), _v(c[0], arriere)).toShape(),
        Part.makeLine(_v(c[0], arriere), _v(-c[0], arriere)),
        Part.Arc(_v(-c[0], arriere), _v(-c[0] - k, c[1] + k), _v(-r, c[1])).toShape(),
        Part.makeLine(_v(-r, c[1]), _v(-r, 0)),
    ]
    return Part.Face(Part.Wire(aretes))


def places_lest(p: Parametres) -> list[Part.Shape]:
    """Des plaques d’acier à plat sous le plancher du bidon."""
    if not p.lest_kg:
        return []
    e = p.lest_kg * 1e6 / DENSITES_G_CM3[ACIER] / (LARGEUR_LEST * PROFONDEUR_LEST) / PLAQUES_LEST
    x, y, z = LARGEUR_LEST / 2, p.eau_avant + p.eau_paroi + JEU, dessus_socle(p)
    return [boite(-x, x, y, y + PROFONDEUR_LEST, z + i * e, z + (i + 1) * e) for i in range(PLAQUES_LEST)]


def lieu_lest(p: Parametres) -> tuple[float, float]:
    return 0.0, p.eau_avant + p.eau_paroi + JEU + PROFONDEUR_LEST / 2


def ajouter_socle(c: Collecte, p: Parametres) -> None:
    plateau = _contour_socle(p).extrude(_v(0, 0, p.socle_epaisseur))
    plateau.translate(_v(0, 0, p.patin_hauteur))
    x, y, r = p.cable_x, p.cable_y, p.cable_passage
    bas = p.patin_hauteur
    plateau = plateau.cut(cylindre(r, bas, dessus_socle(p), x, y))
    plateau = plateau.cut(boite(x - r / 2, x + r / 2, y, p.socle_arriere + 1, bas, bas + p.cable_rainure))
    c.ajouter("Socle", "Plateau du socle", BOULEAU, f"Épaisseur {p.socle_epaisseur:g} mm", plateau)
    for xp, yp in points_patins(p):
        c.ajouter("Socle", "Patin", CAOUTCHOUC, f"Ø {2 * p.patin_rayon:g} × {p.patin_hauteur:g} mm",
                  cylindre(p.patin_rayon, 0, p.patin_hauteur, xp, yp),
                  fixations=[Fixation((xp, yp, p.patin_hauteur / 2), (0.0, 0.0, 1.0), 20.0)])
    for plaque in places_lest(p):
        c.ajouter("Socle", "Lest", ACIER, f"{p.lest_kg / PLAQUES_LEST:g} kg, {LARGEUR_LEST} × {PROFONDEUR_LEST} × "
                  f"{plaque.BoundBox.ZLength:.1f} mm".replace(".", ","), plaque)


# --- Les gamelles ---------------------------------------------------------------------


def cotes_gamelle() -> tuple[float, float]:
    """Diamètre et hauteur (mm) de la gamelle du commerce retenue."""
    d, h = sources.cotes_socle("gamelle", "Ø # × # cm")
    return 10 * d, 10 * h


def _gamelle(c: Collecte, groupe: str, designation: str, z: float, x: float, y: float) -> None:
    """Réduite à un bol droit : le vendeur ne donne pas son diamètre en bas."""
    d, h = cotes_gamelle()
    bol = cylindre(d / 2, z, z + h, x, y).cut(cylindre(d / 2 - 1, z + 1, z + h, x, y))
    c.ajouter(groupe, designation, INOX, f"Ø {d:g} × {h:g} mm", bol, sources.masse_socle_g("gamelle"))


def distance_gamelle(p: Parametres) -> float:
    """Une gamelle plus petite que sa place se pose au bord intérieur, sous le bec :
    au milieu, une partie des croquettes tomberait à côté."""
    return p.gamelle_distance - (p.gamelle_diametre - cotes_gamelle()[0]) / 2


def ajouter_gamelles(c: Collecte, p: Parametres) -> None:
    for angle in angles_gamelles(p):
        _gamelle(c, "Gamelles", "Gamelle", dessus_socle(p), *a_l_angle(distance_gamelle(p), angle))


# --- L’eau ----------------------------------------------------------------------------


def cotes_bidon() -> tuple[float, float, float]:
    """Couché (mm) : largeur en x, longueur en y, hauteur en z."""
    haut, large, long_ = sources.cotes_socle("bidon", "# × # × # cm")
    return 10 * large, 10 * long_, 10 * haut


def _arriere_bidon(p: Parametres) -> float:
    return p.eau_arriere - p.eau_paroi - JEU


def axe_robinet(p: Parametres) -> tuple[float, float]:
    """y et z du point où le corps du robinet croise l’axe du bouchon."""
    return _arriere_bidon(p) + ROBINET_SAILLIE, p.bidon_bas + BOUCHON + JEU


def niveau_eau(p: Parametres) -> float:
    """La hauteur où l’eau de la gamelle s’arrête : celle du bout du robinet."""
    return axe_robinet(p)[1] - ROBINET_DESCENTE


def _volume_bidon(p: Parametres, retrait: float) -> Part.Shape:
    l, w, h = cotes_bidon()
    y1, z = _arriere_bidon(p), p.bidon_bas
    forme = boite(-l / 2 + retrait, l / 2 - retrait, y1 - w + retrait, y1 - retrait, z + retrait, z + h - retrait)
    # Arrondi partout, sauf au bout du bouchon.
    vives = [a for a in forme.Edges if a.BoundBox.YMin < y1 - retrait - 1]
    forme = forme.makeFillet(ARRONDI_BIDON - retrait, vives)
    # Le bouchon est dans un creux, comme la poignée au-dessus de lui.
    n = BOUCHON + 6 + retrait
    creux = boite(-n, n, y1 - 25 - retrait, y1 + 1, z - 1, z + 2 * n)
    poignee = boite(-l / 2 + 30 - retrait, l / 2 - 30 + retrait, y1 - 90 - retrait, y1 + 1, z + 2 * n, z + h - 25 + retrait)
    return forme.cut([creux, poignee])


def interieur_bidon(p: Parametres) -> Part.Shape:
    """Ce que le bidon contient, plein à ras bord."""
    return _volume_bidon(p, p.bidon_paroi)


def _bidon(p: Parametres) -> Part.Shape:
    """La poignée est une barre dans son creux : elle n’est pas dessinée."""
    return _volume_bidon(p, 0).cut(interieur_bidon(p))


def _robinet(p: Parametres) -> Part.Shape:
    y, z = axe_robinet(p)
    y1 = _arriere_bidon(p)
    forme = cylindre_y(BOUCHON, y1 - 24, y1, 0, z).fuse(cylindre_y(10, y1, y, 0, z))
    forme = forme.fuse(cylindre(CORPS_ROBINET, z - 22, z + 30, 0, y)).fuse(cylindre(BOUT, niveau_eau(p), z - 22, 0, y))
    return forme.fuse(boite(-45, 0, y - 5, y + 5, z + 22, z + 30))  # le levier


def bloc_bidon(p: Parametres, avance: float = 0.0, leve: float = 0.0) -> Part.Shape:
    """Le bidon et son robinet, poussés vers le pied ou soulevés."""
    forme = Part.makeCompound([_bidon(p), _robinet(p)])
    forme.translate(_v(0, -avance, leve))
    return forme


def _place_capteur(p: Parametres) -> tuple[float, float, float]:
    """Le point de la paroi du bidon que le capteur touche."""
    return cotes_bidon()[0] / 2, p.capteur_eau_y, p.bidon_bas + p.capteur_eau_hauteur


def capteur_eau(p: Parametres, reference: str | None = None) -> Part.Shape:
    """Le capteur retenu, ou son remplaçant, contre la même paroi."""
    x, y, z = _place_capteur(p)
    if reference is None:
        d, e = sources.cotes("niveau-eau", "Ø # × # mm")
        return cylindre_x(d / 2, x, x + e, y, z)
    l, w, e = sources.cotes_de(reference)
    return boite(x, x + e, y - l / 2, y + l / 2, z - w / 2, z + w / 2)


def _caisse(p: Parametres) -> Part.Shape:
    """Deux joues, un dos côté pied, un plancher et un fronton fendu pour le robinet."""
    X, e, y0, y1 = p.eau_demi_largeur, p.eau_paroi, p.eau_avant, p.eau_arriere
    z0, plancher, haut = dessus_socle(p), p.bidon_bas, p.eau_haut - p.eau_paroi
    recul = y1 - 18  # sous le fronton, la gamelle glisse
    rebord = z0 + p.gamelle_hauteur + JEU + 1
    forme = boite(-X, X, y0, y0 + e, z0, haut).fuse(boite(-X, X, y0, recul, plancher - e, plancher))
    for x in (-X, X - e):
        forme = forme.fuse([boite(x, x + e, y0, recul, z0, haut), boite(x, x + e, recul, y1, rebord, haut)])
    fronton = boite(-X, X, y1 - e, y1, rebord, haut)
    fente = boite(-p.eau_fente, p.eau_fente, y1 - e, y1, rebord, haut)
    forme = forme.fuse(fronton.cut(fente))
    # Le bout du robinet passe dans le plancher quand on pousse le bidon.
    forme = forme.cut(boite(-BOUT - 4, BOUT + 4, axe_robinet(p)[0] - p.bidon_avance - BOUT - 4, y1,
                            plancher - e, plancher))
    return forme.cut(passage_capteur_eau(p)).removeSplitter()


def passage_capteur_eau(p: Parametres) -> Part.Shape:
    """Du haut de la caisse au bas du pied, sous l’étagère."""
    return cylindre_y(4, p.pied_arriere - p.pied_paroi - 1, p.eau_avant + p.eau_paroi + 1, 65, p.eau_haut - 25)


def ajouter_eau(c: Collecte, p: Parametres) -> None:
    X, e, y0, y1 = p.eau_demi_largeur, p.eau_paroi, p.eau_avant, p.eau_arriere
    z0, haut = dessus_socle(p), p.eau_haut - e
    c.ajouter(EAU, "Caisse de l’eau", PEINT, f"Contreplaqué de {e:g} mm", _caisse(p))
    c.percer("Pied 1", [passage_capteur_eau(p)])
    # La languette ferme la fente, au-dessus du robinet.
    b = p.eau_fente - 1
    couvercle = boite(-X, X, y0, y1, haut, haut + e).fuse(
        boite(-b, b, y1 - e, y1, axe_robinet(p)[1] + 40, haut)).removeSplitter()
    # Deux tasseaux, dedans contre le fronton : il faut le soulever pour le tirer.
    couvercle = couvercle.fuse([boite(x - 10, x + 10, y1 - e - 16, y1 - e - 1, haut - TASSEAU, haut)
                                for x in (-115, 115)]).removeSplitter()
    c.ajouter(EAU, "Couvercle de l’eau", BOULEAU, f"Épaisseur {e:g} mm, posé", couvercle)
    c.ajouter(EAU, "Plinthe", PEINT, f"Contreplaqué de {e:g} mm, devant le lest",
              boite(-X + e + 1, X - e - 1, y1 - 50, y1 - 50 + e, z0, p.bidon_bas - e - 1))

    l, w, h = cotes_bidon()
    c.ajouter(EAU, "Bidon d’eau", PLASTIQUE, f"{p.bidon_litres:g} L, {w:g} × {h:g} × {l:g} mm, couché", _bidon(p),
              sources.masse_socle_g("bidon"))
    c.ajouter(EAU, "Robinet du bidon", PLASTIQUE, f"Bout de {2 * BOUT} mm, livré avec le bidon", _robinet(p))

    # Deux cales guident le bidon ; celle de droite porte le capteur.
    x, yc, zc = _place_capteur(p)
    creux = boite(x, X, yc - p.capteur_eau_creux[0] / 2, yc + p.capteur_eau_creux[0] / 2,
                  zc - p.capteur_eau_creux[1] / 2, zc + p.capteur_eau_creux[1] / 2)
    for cote in (-1, 1):
        xa, xb = sorted((cote * (x + JEU), cote * (X - e)))
        cale = boite(xa, xb, y0 + e, y1 - 20, p.bidon_bas, zc + 40)
        if cote > 0:  # et la rainure de son fil, vers le haut
            cale = cale.cut(creux).cut(boite(X - e - 5, X - e, yc - 3, yc + 3, zc, zc + 41))
        c.ajouter(EAU, "Cale du bidon", PEINT, f"Contreplaqué de {xb - xa:g} mm", cale)
    capteur = capteur_eau(p)
    d = capteur.BoundBox.ZLength
    c.ajouter(EAU, "Capteur du bidon", COMPOSANT, f"Ø {d:g} × {capteur.BoundBox.XLength:g} mm", capteur,
              sources.masse_g("niveau-eau"))
    c.ajouter(EAU, "Mousse du capteur", CAOUTCHOUC, f"Ø {d:g} mm, comprimée à {MOUSSE} mm",
              cylindre_x(d / 2, capteur.BoundBox.XMax, X - e, yc, zc))
    _gamelle(c, EAU, "Gamelle d’eau", z0, 0, centre_gamelle_eau(p))


def centre_gamelle_eau(p: Parametres) -> float:
    """Son bord passe juste devant le bout du robinet."""
    return axe_robinet(p)[0] - BOUT - p.gamelle_eau_jeu + cotes_gamelle()[0] / 2


# --- Le câble 18 V ----------------------------------------------------------------------


def points_cable(p: Parametres) -> list[FreeCAD.Vector]:
    """Du bord arrière du socle à la prise J1 de la carte : sous le plateau, puis
    dans le pied."""
    carte = sources.carte()
    prise = next(k for k in carte["connecteurs"] if k["reference"] == "J1")
    x0, x1, y0, y1 = prise["emprise_mm"]
    devant = p.pied_arriere - 15 - x1
    x = p.carte_x + carte["epaisseur_mm"] + prise["hauteur_mm"] / 2
    z = p.pied_etagere + 5 + (y0 + y1) / 2
    bas = p.patin_hauteur + p.cable_rainure / 2
    return [_v(p.cable_x, p.socle_arriere, bas), _v(p.cable_x, p.cable_y, bas), _v(p.cable_x, p.cable_y, z),
            _v(x, p.cable_y, z), _v(x, devant, z)]


def longueur_cable_m(p: Parametres) -> float:
    """Ce que le meuble prend du câble."""
    points = points_cable(p)
    return sum((b - a).Length for a, b in zip(points, points[1:])) / 1000


def ajouter_cable(c: Collecte, p: Parametres) -> None:
    d, = sources.cotes_socle("rallonge", "câble de # mm")
    longueur, = sources.cotes_socle("rallonge", "^# m ;")
    points, r = points_cable(p), d / 2
    morceaux = []
    for a, b in zip(points, points[1:]):
        morceaux.append(Part.makeCylinder(r, (b - a).Length, a, b - a))
        morceaux.append(Part.makeSphere(r, b))
    fiche = Part.makeCylinder(p.cable_fiche / 2, 20, points[-1] - _v(0, 20), _v(0, 1))
    cable = morceaux[0].fuse(morceaux[1:-1]).fuse(fiche)
    c.ajouter("Carte et batterie", "Câble 18 V", COMPOSANT, f"Ø {d:g} mm, rallonge de {longueur:g} m", cable)
    z = p.patin_hauteur
    for y in (p.socle_arriere - 30, (p.socle_arriere + p.cable_y) / 2, p.cable_y + 60):
        c.ajouter("Socle", "Bride du câble", ACIER, "40 × 12 × 1 mm, vissée sous le plateau",
                  boite(p.cable_x - 20, p.cable_x + 20, y - 6, y + 6, z - 1, z),
                  fixations=[Fixation((p.cable_x + a, y, z - 1), (0.0, 0.0, 1.0), 16.0) for a in (-15, 15)])
    c.percer("Pied 1", [cylindre(p.cable_passage, p.pied_etagere - p.pied_paroi - 1, p.pied_etagere + 1,
                                 p.cable_x, p.cable_y)])
