"""Le catalogue de quincaillerie : pour chaque vis, écrou, aimant… de la liste d’achat,
une fiche et un modèle 3D. Porté de thyra (modele/porte/catalogue.py).

Les cotes sont celles de la norme quand l’article en suit une, sinon celles du vendeur ou
du modèle : rien n’a été mesuré. Le filet d’une vis est figuré par des nervures, pas par
une hélice. Un article sans fiche est refusé, une fiche sans article aussi (test).
"""

from __future__ import annotations

import json
import math
from collections.abc import Callable
from dataclasses import dataclass

import FreeCAD
import Part

from distributeur.chiffrage import QUINCAILLERIE, Chiffrage, Ligne
from distributeur.export import MATERIAUX, Rendu, Tampon, materiau_gltf, triangles
from distributeur.piece import ACIER, CAOUTCHOUC, INOX, boite, cylindre, cylindre_y

TOLERANCE = 0.1  # mm : de petits articles, vus de près
DECIMALES = 5  # m : au centième de millimètre
ECART_MM = 15  # entre deux articles

NYLON, NICKEL = "Plastique", "Nickelé"
RENDUS = {INOX: MATERIAUX[INOX], ACIER: MATERIAUX[ACIER], CAOUTCHOUC: MATERIAUX[CAOUTCHOUC],
          NYLON: Rendu((0.92, 0.92, 0.88), 0.0, 0.55), NICKEL: Rendu((0.80, 0.78, 0.74), 1.0, 0.18)}


class QuincaillerieSansFiche(ValueError):
    """Un article de quincaillerie n’a pas de fiche : l’ajouter à CATALOGUE."""


@dataclass(frozen=True)
class Fiche:
    designation: str
    cotes: tuple[tuple[str, str], ...]
    matiere: str
    norme: str
    recherche: str  # les mots pour le trouver chez un autre vendeur
    rendu: str
    forme: Callable[[], Part.Shape]
    encombrement_mm: tuple[float, float, float]


# --- Formes (mm, axe z) ------------------------------------------------------------------


def _revolution(profil: list[tuple[float, float]]) -> Part.Shape:
    """Autour de z, un profil fermé de points (rayon, z)."""
    points = [FreeCAD.Vector(r, 0, z) for r, z in profil]
    return Part.Face(Part.makePolygon([*points, points[0]])).revolve(
        FreeCAD.Vector(0, 0, 0), FreeCAD.Vector(0, 0, 1), 360)


def _hexagone(surplat: float, z0: float, hauteur: float) -> Part.Shape:
    """Deux sommets sur l’axe x."""
    e = surplat / math.sqrt(3)
    points = [FreeCAD.Vector(e * math.cos(math.pi / 3 * i), e * math.sin(math.pi / 3 * i), z0) for i in range(6)]
    return Part.Face(Part.makePolygon([*points, points[0]])).extrude(FreeCAD.Vector(0, 0, hauteur))


def _tige(d: float, longueur: float, pas: float, a_bois: bool) -> list[tuple[float, float]]:
    """Le profil d’une tige filetée, pointe en z = 0."""
    crete, fond = d / 2, round(0.62 * d / 2 if a_bois else 0.82 * d / 2, 3)
    z = 1.2 * d if a_bois else 0.0
    profil = [(0, 0)] if a_bois else [(0, 0), (fond, 0)]
    while z + pas <= longueur - 0.5 * pas:
        profil += [(fond, round(z, 3)), (crete, round(z + 0.4 * pas, 3))]
        z += pas
    if not a_bois:
        del profil[1]  # le même point que le premier fond de filet
    return [*profil, (fond, round(z, 3)), (fond, longueur)]


def _croix(largeur: float, haut: float, profondeur: float) -> Part.Shape:
    l, e = largeur / 2, 0.11 * largeur
    return boite(-l, l, -e, e, haut - profondeur, haut + 1).fuse(
        boite(-e, e, -l, l, haut - profondeur, haut + 1)).removeSplitter()


def _vis_chc(d: float, longueur: float, pas: float, tete: float, cle: float) -> Callable[[], Part.Shape]:
    """ISO 4762 : la tête, aussi haute que la vis est grosse, s’ajoute à la longueur."""
    def forme() -> Part.Shape:
        haut = longueur + d
        corps = _revolution([*_tige(d, longueur, pas, False), (tete / 2, longueur), (tete / 2, haut - 0.1 * d),
                             (0.45 * tete, haut), (0, haut)])
        return corps.cut(_hexagone(cle, haut - 0.5 * d, d))
    return forme


def _vis_fraisee(d: float, longueur: float, pas: float, tete: float, cle: float = 0) -> Callable[[], Part.Shape]:
    """La tête conique est comprise dans la longueur. `cle` : six pans creux, sinon une croix."""
    def forme() -> Part.Shape:
        hauteur = (tete - d) / 2
        corps = _revolution([*_tige(d, longueur - hauteur - 0.2, pas, not cle), (tete / 2, longueur - 0.2),
                             (tete / 2, longueur), (0, longueur)])
        creux = _hexagone(cle, longueur - 0.5 * d, d) if cle else _croix(0.55 * tete, longueur, 0.5 * d)
        return corps.cut(creux)
    return forme


def _ecrou(d: float, surplat: float, hauteur: float) -> Callable[[], Part.Shape]:
    return lambda: _hexagone(surplat, 0, hauteur).cut(cylindre(0.43 * d, -1, hauteur + 1))


def _tube(dehors: float, dedans: float, hauteur: float) -> Callable[[], Part.Shape]:
    return lambda: cylindre(dehors / 2, 0, hauteur).cut(cylindre(dedans / 2, -1, hauteur + 1))


def _arrondi(d: float, hauteur: float, bord: float) -> Callable[[], Part.Shape]:
    """Un cylindre aux bords chanfreinés : goupille, aimant."""
    r = d / 2
    return lambda: _revolution([(0, 0), (r - bord, 0), (r, bord), (r, hauteur - bord), (r - bord, hauteur), (0, hauteur)])


def _patin() -> Part.Shape:
    return _revolution([(3.25, 0), (17.5, 0), (19, 10), (3.25, 10)]).cut(
        _revolution([(0, -1), (8, -1), (8, 5), (0, 5)]))


def _loquet() -> Part.Shape:
    """Le bouton, son canon, et la came qui passe derrière le panneau."""
    bouton = cylindre(12, 24, 28).fuse(boite(-10, 10, -2.5, 2.5, 28, 38))
    return bouton.fuse(cylindre(4, 0, 24)).fuse(boite(-8, 8, -8, 30, 0, 4)).removeSplitter()


def _pion() -> Part.Shape:
    return _revolution([(0, 0), (2.5, 0), (3, 0.5), (3, 30), (6.5, 30), (6.5, 34), (0, 34)])


def _doigt() -> Part.Shape:
    return _revolution([(0, 0), (2.5, 0), (3, 1), (3, 8), (6, 8), (6, 26), (4, 26), (4, 30), (8, 30), (10, 33), (10, 44),
                        (8, 46), (0, 46)])


def _bride() -> Part.Shape:
    plaque = boite(-20, 20, -6, 6, 0, 1)
    for x in (-15, 15):
        plaque = plaque.cut(cylindre(2, -1, 2, x, 0))
    return plaque


# --- Les fiches ---------------------------------------------------------------------------

A2 = "Acier inoxydable A2 (304)"
COMMERCE = "Aucune : article du commerce"
# Diamètre : pas, diamètre de tête et clé (ISO 4762, filetage ISO 261).
CHC = {2: (0.4, 3.8, 1.5), 3: (0.5, 5.5, 2.5), 4: (0.7, 7, 3), 5: (0.8, 8.5, 4)}


def _v(x: float) -> str:
    return f"{x:g}".replace(".", ",")


def _hex(surplat: float) -> float:
    return 2 * surplat / math.sqrt(3)


def _chc(d: int, longueur: int, *en_plus: tuple[str, str]) -> tuple[str, Fiche]:
    pas, tete, cle = CHC[d]
    return f"VIS-M{d}x{longueur}", Fiche(
        f"Vis à tête cylindrique six pans creux M{d} × {longueur}",
        (("Diamètre", f"M{d}, pas de {_v(pas)} mm"), ("Longueur", f"{longueur} mm, sans la tête"),
         ("Tête", f"Ø {_v(tete)} mm, hauteur {d} mm"), ("Clé", f"six pans de {_v(cle)} mm"), *en_plus),
        A2, "ISO 4762 (DIN 912)", f"vis CHC M{d}x{longueur} inox A2 ISO 4762", INOX,
        _vis_chc(d, longueur, pas, tete, cle), (tete, tete, longueur + d))


def _a_bois(d: float, longueur: int, pas: float, tete: float, matiere: str, rendu: str) -> tuple[str, Fiche]:
    return f"VIS-BOIS-{_v(d)}x{longueur}", Fiche(
        f"Vis à bois à tête fraisée {_v(d)} × {longueur}",
        (("Diamètre", f"{_v(d)} mm"), ("Longueur", f"{longueur} mm, tête comprise"), ("Tête", f"fraisée, Ø {_v(tete)} mm"),
         ("Empreinte", "en croix ou en étoile, selon le vendeur")),
        matiere, "Aucune : vis à bois et aggloméré du commerce", f"vis bois aggloméré tête fraisée {_v(d)}x{longueur}", rendu,
        _vis_fraisee(d, longueur, pas, tete), (tete, tete, longueur))


def _aimant(d: int) -> tuple[str, Fiche]:
    return f"AIMANT-{d}x3", Fiche(
        f"Aimant disque Ø {d} × 3 mm", (("Diamètre", f"{d} mm"), ("Épaisseur", "3 mm"),
                                        ("Pose", "collé dans son logement, par paires qui s’attirent")),
        "Néodyme (NdFeB), nickelé", COMMERCE, f"aimant néodyme disque {d}x3 mm", NICKEL, _arrondi(d, 3, 0.3), (d, d, 3))


def _fiche_ecrou(d: int, surplat: float, hauteur: float) -> tuple[str, Fiche]:
    return f"ECROU-M{d}", Fiche(
        f"Écrou hexagonal M{d}", (("Filetage", f"M{d}"), ("Surplat", f"{_v(surplat)} mm"), ("Hauteur", f"{_v(hauteur)} mm")),
        A2, "DIN 934 (proche de l’ISO 4032)", f"écrou hexagonal M{d} inox A2 DIN 934", INOX, _ecrou(d, surplat, hauteur),
        (_hex(surplat), surplat, hauteur))


CATALOGUE: dict[str, Fiche] = dict((
    _chc(2, 12), _chc(3, 8),
    _chc(3, 18, ("Contact de bascule", "tête noyée de 3 mm dans le support")),
    _chc(3, 25), _chc(4, 12), _chc(4, 14), _chc(4, 16), _chc(5, 20),
    ("VIS-FRAISEE-M4x30", Fiche(
        "Vis à tête fraisée six pans creux M4 × 30",
        (("Diamètre", "M4, pas de 0,7 mm"), ("Longueur", "30 mm, tête comprise"), ("Tête", "fraisée à 90°, Ø 8 mm"),
         ("Clé", "six pans de 2,5 mm")),
        A2, "ISO 10642 (DIN 7991)", "vis FHC M4x30 inox A2 DIN 7991", INOX, _vis_fraisee(4, 30, 0.7, 8, 2.5), (8, 8, 30))),
    _a_bois(3.5, 16, 1.6, 7, A2, INOX), _a_bois(3.5, 20, 1.6, 7, A2, INOX), _a_bois(3.5, 25, 1.6, 7, A2, INOX),
    _a_bois(4, 50, 1.8, 8, A2, INOX), _a_bois(4.5, 20, 2, 9, "Acier", ACIER),
    _fiche_ecrou(3, 5.5, 2.4), _fiche_ecrou(4, 7, 3.2),
    ("GOUPILLE-5x20", Fiche(
        "Goupille cylindrique 5 × 20", (("Diamètre", "5 mm"), ("Longueur", "20 mm"), ("Pose", "dix millimètres dans la porte")),
        "Acier inoxydable A1 (303)", "ISO 2338 (DIN 7)", "goupille cylindrique 5x20 inox DIN 7", INOX,
        _arrondi(5, 20, 0.6), (5, 5, 20))),
    _aimant(10), _aimant(8),
    ("PATIN-38x10", Fiche(
        "Patin en caoutchouc Ø 38 × 10",
        (("Diamètre", "38 mm ; 40 mm sur les plans"), ("Hauteur", "10 mm"), ("Trou", "6,5 mm, rondelle en métal à l’intérieur")),
        "Caoutchouc et acier", COMMERCE, "patin caoutchouc à visser 38x10 mm", CAOUTCHOUC, _patin, (38, 38, 10))),
    ("LOQUET-QUART-DE-TOUR", Fiche(
        "Loquet quart de tour à came",
        (("Perçage", "environ 8 mm"), ("Panneau", "8 mm pour la trappe, 10 mm pour la porte"),
         ("Came", "38 × 16 mm, à recouper au besoin"), ("Ouverture", "un bouton à tourner, sans clé")),
        "Acier ou zinc", COMMERCE, "loquet quart de tour à came bouton papillon sans clé", ACIER, _loquet, (24, 42, 38))),
    ("PION-6x30", Fiche(
        "Axe à épaulement Ø 6, tête de 13 mm",
        (("Diamètre", "6 mm"), ("Longueur", "30 mm sous la tête"), ("Tête", "Ø 13 mm, hauteur 4 mm"),
         ("Pose", "collé ou vissé de 15 mm dans le couvercle")),
        "Acier", "Aucune à ces cotes ; l’ISO 2341 (axe à tête) s’en approche", "axe à tête plate 6x30 mm", ACIER, _pion,
        (13, 13, 34))),
    ("DOIGT-INDEXAGE-6", Fiche(
        "Doigt d’indexage à ressort, pointe de 6 mm",
        (("Pointe", "Ø 6 mm"), ("Course", "6 mm au moins"), ("Corps", "12 mm environ, selon le modèle"), ("Bouton", "à tirer")),
        "Acier", COMMERCE, "doigt d’indexage à ressort 6 mm bouton", ACIER, _doigt, (20, 20, 46))),
    ("ENTRETOISE-6x12", Fiche(
        "Entretoise lisse Ø 6 × 12, pour vis M3",
        (("Diamètre", "6 mm"), ("Trou", "3,2 mm, sans filet"), ("Longueur", "12 mm")),
        "Plastique (nylon)", COMMERCE, "entretoise lisse nylon M3 12 mm", NYLON, _tube(6, 3.2, 12), (6, 6, 12))),
    ("BRIDE-CABLE", Fiche(
        "Patte d’acier 40 × 12 × 1", (("Taille", "40 × 12 × 1 mm"), ("Trous", "2, Ø 4 mm (non dessinés sur les plans)"),
                                      ("Câble", "3,5 mm, dans sa rainure")),
        "Acier", COMMERCE, "patte d’assemblage plate 40x12 mm", ACIER, _bride, (40, 12, 1))),
))


def _lignes(complet: Chiffrage) -> list[tuple[Ligne, Fiche]]:
    """La liste complète contient tous les articles du bloc seul."""
    sortie = []
    for l in complet.lignes:
        if l.categorie == QUINCAILLERIE:
            if l.reference not in CATALOGUE:
                raise QuincaillerieSansFiche(f"{l.reference} : sa fiche manque à catalogue.CATALOGUE")
            sortie.append((l, CATALOGUE[l.reference]))
    return sortie


def _donnees(l: Ligne, f: Fiche) -> dict:
    return {"reference": l.reference, "designation": f.designation,
            "cotes": [{"cote": nom, "valeur": valeur} for nom, valeur in f.cotes],
            "matiere": f.matiere, "norme": f.norme, "recherche": f.recherche, "besoin": round(l.besoin),
            "article": l.article, "conditionnement": l.unite_achat, "vendeur": l.vendeur, "lien": l.lien,
            "pieces": l.designation}


def json_catalogue(complet: Chiffrage) -> str:
    return json.dumps([_donnees(l, f) for l, f in _lignes(complet)], ensure_ascii=False, indent=1) + "\n"


def glb_catalogue(complet: Chiffrage) -> bytes:
    """Un nœud par article, nommé par sa référence, côte à côte ; sa fiche dans ses extras."""
    tampon, maillages, noeuds, rendus, x = Tampon(), [], [], list(RENDUS), 0.0
    for l, f in _lignes(complet):
        forme = f.forme()
        positions, normales = triangles(forme, TOLERANCE, DECIMALES)
        maillages.append({"name": l.reference, "primitives": [{
            "attributes": {"POSITION": tampon.ajouter(positions, avec_bornes=True), "NORMAL": tampon.ajouter(normales)},
            "material": rendus.index(f.rendu)}]})
        noeuds.append({"name": l.reference, "mesh": len(maillages) - 1, "extras": _donnees(l, f),
                       "translation": [round((x + f.encombrement_mm[0] / 2) / 1000, DECIMALES), 0.0, 0.0]})
        x += f.encombrement_mm[0] + ECART_MM
    scene = {"name": "Catalogue de quincaillerie", "nodes": list(range(len(noeuds)))}
    return tampon.glb(scene, noeuds, maillages, [materiau_gltf(nom, r) for nom, r in RENDUS.items()])
