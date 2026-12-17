"""Le corps et ce qu’il cache : le réservoir, la carte et la batterie.

La cuve retenue (composants.json, `reservoirs`) pend par son entonnoir dans
l’anneau porteur. Elle entre et sort par le haut. Le corps est une peau cintrée
collée sur quatre anneaux ; leurs vis sont toutes à l’arrière.

Sans outil : le couvercle se soulève après avoir tiré le verrou arrière et tourné
de quelques degrés ; la porte et la trappe, après un quart de tour de leur loquet.

Cotes dans parametres.py, composants et cuve dans sources.py. Ne sont pas
dessinés : les vis à bois (assemblage.py) et les câbles.
"""

from __future__ import annotations

import math

import FreeCAD
import Part

from distributeur import sources
from distributeur.piece import (
    ACIER, BOULEAU, CAOUTCHOUC, CINTRABLE, CIRCUIT, COMPOSANT, INOX, PEINT, Collecte, Fixation, boite, cylindre,
    cylindre_x, cylindre_y, tronc,
)
from parametres import Parametres

JEU = 2.0  # mm, entre deux pièces dont l’une bouge ou se retire
MASSE_CARTE_G = 150  # estimée : carte assemblée et ESP32-S3 enfiché
Z = FreeCAD.Vector(0, 0, 1)
ORIGINE = FreeCAD.Vector(0, 0, 0)

# Angles comptés depuis l’avant : 180 est à l’arrière.
ANGLES_PIONS = (60, 180, 300)
ANGLES_VIS = (120, 160, 200, 240)
ANGLES_VIS_PORTE = (112, 128, 232, 248)  # de part et d’autre de la porte, jamais dedans
COURSE_COUVERCLE = 8  # degrés, entre couvercle posé et couvercle fermé
RAYON_PIONS = 218
LOQUET_TRAPPE_X = 45  # à côté de la carte


def _v(x, y, z=0.0) -> FreeCAD.Vector:
    return FreeCAD.Vector(x, y, z)


def dessus_socle(p: Parametres) -> float:
    return p.patin_hauteur + p.socle_epaisseur


def a_l_angle(distance: float, angle: float) -> tuple[float, float]:
    """Le point (x, y) à cette distance de l’axe du bec, à cet angle de l’avant."""
    a = math.radians(angle)
    return distance * math.sin(a), -distance * math.cos(a)


def tourne(forme: Part.Shape, degres: float) -> Part.Shape:
    forme = forme.copy()
    forme.rotate(ORIGINE, Z, degres)
    return forme


def secteur(r0, r1, a0, a1, z0, z1) -> Part.Shape:
    """Un bout d’anneau, de l’angle a0 à l’angle a1."""
    coin = Part.makeCylinder(r1, z1 - z0, _v(0, 0, z0), Z, a1 - a0)
    coin.rotate(ORIGINE, Z, a0 - 90)
    return coin.cut(cylindre(r0, z0 - 1, z1 + 1))


def radial(rayon, r0, r1, angle, z) -> Part.Shape:
    """Un cylindre couché, de la distance r0 à la distance r1 de l’axe."""
    return tourne(cylindre_y(rayon, -r1, -r0, 0, z), angle)


# --- Le réservoir ---------------------------------------------------------------


def _pente() -> float:
    return math.radians(sources.reservoir()["penteDeg"])


def rayon_reservoir(p: Parametres, z: float) -> float:
    """Le rayon extérieur du réservoir à cette hauteur."""
    cuve = sources.reservoir()
    bas = p.reservoir_sortie / 2 + cuve["epaisseurMm"] / math.sin(_pente())
    return min(cuve["diametreMm"] / 2, bas + (z - p.reservoir_bas) / math.tan(_pente()))


def _volume_reservoir(p: Parametres, bas: float, r: float) -> Part.Shape:
    z = p.reservoir_bas + (r - bas) * math.tan(_pente())
    return tronc(bas, r, p.reservoir_bas, z).fuse(cylindre(r, z, p.reservoir_haut))


def interieur_reservoir(p: Parametres) -> Part.Shape:
    """Ce que le réservoir contient, plein à ras bord."""
    cuve = sources.reservoir()
    return _volume_reservoir(p, p.reservoir_sortie / 2, cuve["diametreMm"] / 2 - cuve["epaisseurMm"])


def ajouter_reservoir(c: Collecte, p: Parametres) -> None:
    G, cuve = "Réservoir", sources.reservoir()
    r, e, haut = cuve["diametreMm"] / 2, cuve["epaisseurMm"], p.reservoir_haut
    dehors = _volume_reservoir(p, rayon_reservoir(p, p.reservoir_bas), r)
    # Deux anses sous le bord, pour le soulever : à demander au fabricant.
    for cote in (90, -90):
        anse = boite(-38, 38, -r - 22, -r + 2, haut - 14, haut - 8)
        dehors = dehors.fuse(tourne(anse.cut(boite(-32, 32, -r - 16, -r + 3, haut - 15, haut)), cote))
    c.ajouter(G, "Réservoir", INOX, f"{p.reservoir_litres:g} L, Ø {2 * r:g} mm, sortie Ø {p.reservoir_sortie:g} mm",
              dehors.cut(interieur_reservoir(p)))
    z = p.anneau_porteur_bas + p.anneau_epaisseur
    c.ajouter(G, "Joint du réservoir", CAOUTCHOUC, "Anneau de 3 mm, sur l’anneau porteur",
              cylindre(rayon_reservoir(p, z) + 25, z, z + 3).cut(cylindre(rayon_reservoir(p, z + 3), z, z + 3)))
    # Posé sur la cuve : les croquettes ne voient que lui, jamais le bois.
    couvercle = cylindre(r + 2, haut, haut + e).fuse(
        cylindre(r + 2, haut - 6, haut).cut(cylindre(r + 0.5, haut - 6, haut)))
    c.ajouter(G, "Couvercle du réservoir", INOX, f"Ø {2 * r + 4:g} mm, percé au milieu",
              couvercle.cut(cylindre(p.vue_capteur, haut - 1, haut + e + 1)))


def ajouter_capteur_niveau(c: Collecte, p: Parametres, couvercle: Part.Shape) -> Part.Shape:
    """Dans une poche sous le couvercle en bois ; rend le couvercle creusé."""
    id_ = "niveau-reservoir"
    l, w, h = sources.cotes(id_)
    trou, long_, large = sources.lire("# trous de # mm, entraxes de # × # mm", sources.fixation(id_))[1:]
    bas = p.corps_haut + 1
    couvercle = couvercle.cut(boite(-l / 2 - 1, l / 2 + 1, -w / 2 - 1, w / 2 + 1, p.corps_haut, bas + h))
    capteur = boite(-l / 2, l / 2, -w / 2, w / 2, bas, bas + h)
    vis, places = [], []
    for x in (-long_ / 2, long_ / 2):
        for y in (-large / 2, large / 2):
            capteur = capteur.cut(cylindre(trou / 2, bas, bas + h, x, y))
            tige = cylindre(1, bas, bas + h + 8, x, y)
            couvercle = couvercle.cut(tige)
            vis.append(tige.fuse(cylindre(1.9, bas - 1, bas, x, y)))
            places.append(Fixation((x, y, bas), (0.0, 0.0, 1.0), 12.0))
    c.ajouter("Réservoir", "Capteur de niveau", COMPOSANT, f"{l:g} × {w:g} × {h:g} mm", capteur, sources.masse_g(id_))
    c.ajouter("Réservoir", "Vis du capteur de niveau", ACIER, "4 × M2 × 12 mm", Part.makeCompound(vis),
              fixations=places)
    return couvercle


# --- Le corps -------------------------------------------------------------------


def _pied(p: Parametres) -> Part.Shape:
    """Une boîte ouverte à l’arrière, au-dessus du bloc d’eau ; une étagère."""
    x, e = p.pied_demi_largeur, p.pied_paroi
    z0, z1 = dessus_socle(p), p.corps_bas
    caisse = boite(-x, x, p.pied_avant, p.pied_arriere, z0, z1)
    dedans = (-x + e, x - e, p.pied_avant + e)
    bas = boite(*dedans, p.pied_arriere - e, z0, p.pied_etagere - e)
    haut = boite(*dedans, p.pied_arriere, p.pied_etagere, z1 - e)
    return caisse.cut(bas).cut(haut)


def passage_cables(p: Parametres) -> Part.Shape:
    """Du compartiment de la carte au corps, derrière la platine."""
    return cylindre(10, p.corps_bas - p.pied_paroi - 1, p.corps_bas + p.fond_epaisseur + 1, 0, 185)


def pions(p: Parametres, degres: float = 0.0) -> Part.Shape:
    """Les pions du couvercle fermé, ou tourné de `degres` pour l’ouvrir."""
    haut, tete = p.corps_haut, p.corps_haut - p.anneau_epaisseur - 1
    formes = []
    for angle in ANGLES_PIONS:
        x, y = a_l_angle(RAYON_PIONS, angle)
        formes.append(tourne(cylindre(3, tete, haut + 15, x, y).fuse(cylindre(6.5, tete - 4, tete, x, y)), degres))
    return Part.makeCompound(formes)


def verrou(p: Parametres, tire: float = 0.0) -> Part.Shape:
    """Un doigt à ressort derrière le pion arrière, pour qu’il ne recule pas."""
    z, R = p.corps_haut - p.anneau_epaisseur / 2, p.corps_rayon
    return radial(3, 212 + tire, R + 4 + tire, 180 + 2, z).fuse(radial(8, R + 4 + tire, R + 20 + tire, 180 + 2, z))


def _anneau_du_haut(p: Parametres, r: float) -> Part.Shape:
    z1 = p.corps_haut
    z0 = z1 - p.anneau_epaisseur
    forme = cylindre(r, z0, z1).cut(cylindre(p.anneau_interieur, z0, z1))
    for angle in ANGLES_PIONS:  # une boutonnière par pion
        fin = angle + COURSE_COUVERCLE
        forme = forme.cut(cylindre(7.5, z0, z1, *a_l_angle(RAYON_PIONS, fin)))
        forme = forme.cut(secteur(RAYON_PIONS - 3.75, RAYON_PIONS + 3.75, angle, fin, z0, z1))
        forme = forme.cut(cylindre(3.75, z0, z1, *a_l_angle(RAYON_PIONS, angle)))
    for cote in (90, 270):  # la place des anses et des doigts
        forme = forme.cut(secteur(p.anneau_interieur - 1, r - 3, cote - 13, cote + 13, z0, z1))
    return forme


def _facade(c: Collecte, p: Parametres, peau: Part.Shape) -> Part.Shape:
    """Le bouton et le voyant, devant ; rend la peau percée. Leur longueur dans le
    corps est estimée."""
    R, z = p.corps_rayon, p.facade_hauteur
    d_bouton, = sources.lire(", # mm", sources.achat_carte("bouton")["reference"])
    d_voyant, = sources.lire(", # mm", sources.achat_carte("voyant")["reference"])
    c.ajouter("Corps", "Bouton", COMPOSANT, f"Ø {d_bouton:g} mm, écrou à l’intérieur",
              radial(d_bouton / 2, R - 35, R + 0.2, 0, z).fuse(radial(d_bouton / 2 + 1.5, R + 0.2, R + 2.5, 0, z))
              .fuse(radial(d_bouton / 2 + 3, R - p.corps_peau - 4, R - p.corps_peau - 0.5, 0, z)))
    c.ajouter("Corps", "Voyant", COMPOSANT, f"Ø {d_voyant:g} mm", radial(d_voyant / 2, R - 10, R + 1.5, 0, z + 30))
    return peau.cut(radial(d_bouton / 2 + 0.2, R - 20, R + 5, 0, z)).cut(radial(d_voyant / 2 + 0.1, R - 20, R + 5, 0, z + 30))


def _porte(c: Collecte, p: Parametres, peau: Part.Shape, montants: list[Part.Shape]) -> Part.Shape:
    """La porte, ses ergots, ses aimants et son loquet ; rend la peau ouverte."""
    R, r = p.corps_rayon, p.corps_rayon - p.corps_peau
    z0, z1, demi = p.porte_bas, p.porte_haut, p.porte_angle
    jeu = math.degrees(JEU / R)
    porte = peau.common(secteur(r - 5, R + 5, 180 - demi, 180 + demi, z0, z1))
    peau = peau.cut(secteur(r - 5, R + 5, 180 - demi - jeu, 180 + demi + jeu, z0 - JEU, z1 + JEU))

    ergots = []
    for angle in (150, 210):
        x, y = a_l_angle(R - p.corps_peau / 2, angle)
        ergots.append(cylindre(2.5, z0 - 10, z0 + 10, x, y))
        porte = porte.cut(ergots[-1])
        peau = peau.cut(cylindre(3, z0 - 11, z0, x, y))
    aimants = []
    for angle in (180 - demi + 2.5, 180 + demi - 2.5):
        for z in (z0 + 60, z1 - 60):
            dans_montant, dans_porte = radial(5, r - 3.5, r - 0.5, angle, z), radial(5, r + 0.5, r + 3.5, angle, z)
            aimants += [dans_montant, dans_porte]
            montants[:] = [m.cut(radial(5, r - 3.5, r + 1, angle, z)) for m in montants]
            porte = porte.cut(radial(5, r - 1, r + 3.5, angle, z))
    axe = z1 - 25
    porte = porte.cut(radial(4.2, r - 5, R + 5, 180, axe))
    c.ajouter("Corps", "Porte arrière", CINTRABLE, f"Hauteur {z1 - z0:g} mm", porte)
    c.ajouter("Corps", "Ergots de la porte", ACIER, "2 × Ø 5 × 20 mm", Part.makeCompound(ergots))
    c.ajouter("Corps", "Aimants de la porte", ACIER, f"{len(aimants)} × Ø 10 × 3 mm", Part.makeCompound(aimants))
    c.ajouter("Corps", "Loquet de la porte", ACIER, "Un quart de tour", loquet_porte(p))
    return peau


def loquet_porte(p: Parametres, ouvert: bool = False) -> Part.Shape:
    """Sa came passe derrière l’anneau de la porte ; ouverte, elle est couchée."""
    R, axe, dos = p.corps_rayon, p.porte_haut - 25, p.anneau_interieur - 1
    came = boite(-8, 8, dos - 4, dos, axe - 8, axe + 30)
    if ouvert:
        came.rotate(_v(0, 0, axe), _v(0, 1, 0), 90)
    return cylindre_y(4, dos - 4, R + 2, 0, axe).fuse(came).fuse(cylindre_y(12, R + 2, R + 14, 0, axe))


def ajouter_corps(c: Collecte, p: Parametres) -> None:
    G, R, r, e = "Corps", p.corps_rayon, p.corps_rayon - p.corps_peau, p.anneau_epaisseur
    fond_haut, dedans = p.corps_bas + p.fond_epaisseur, p.anneau_interieur
    cables = passage_cables(p)
    c.ajouter(G, "Pied", PEINT, f"Contreplaqué de {p.pied_paroi:g} mm", _pied(p).cut(cables))
    jupe = tronc(p.jupe_rayon_bas, R, p.jupe_bas, p.corps_bas).cut(
        tronc(p.jupe_rayon_bas - p.jupe_epaisseur, R - p.jupe_epaisseur, p.jupe_bas, p.corps_bas))
    x = p.pied_demi_largeur + JEU
    jupe = jupe.cut(boite(-x, x, p.pied_avant - JEU, p.pied_arriere + JEU, p.jupe_bas - 1, p.corps_bas + 1))
    c.ajouter(G, "Cône fixe", CINTRABLE, f"Épaisseur {p.jupe_epaisseur:g} mm", jupe)
    c.ajouter(G, "Fond du corps", PEINT, f"Ø {2 * R:g} × {p.fond_epaisseur:g} mm",
              cylindre(R, p.corps_bas, fond_haut).cut(cylindre(p.fond_passage, p.corps_bas, fond_haut)).cut(cables))

    def anneau(z0, z1, interieur):
        return cylindre(r, z0, z1).cut(cylindre(interieur, z0, z1))

    bas_porte, bas_porteur = p.porte_haut - 10, p.anneau_porteur_bas
    porteur = anneau(bas_porteur, bas_porteur + e, rayon_reservoir(p, bas_porteur + e) + JEU)
    anneaux = {
        # Sous la porte : plus mince que les autres.
        "Anneau du bas": anneau(fond_haut, p.porte_bas - JEU, dedans),
        "Anneau de la porte": anneau(bas_porte, bas_porte + e, dedans),
        # Percé pour le câble du capteur de niveau.
        "Anneau porteur": porteur.cut(cylindre(8, bas_porteur, bas_porteur + e, *a_l_angle(212, 100))),
        "Anneau du haut": _anneau_du_haut(p, r),
    }
    peau = cylindre(R, fond_haut, p.corps_haut).cut(cylindre(r, fond_haut, p.corps_haut))
    vis, places = [], []
    for designation, forme in anneaux.items():
        z = forme.BoundBox.Center.z
        for angle in ANGLES_VIS_PORTE if designation == "Anneau de la porte" else ANGLES_VIS:
            corps = radial(1.75, R - 25, R, angle, z).fuse(radial(3.5, R - 2.5, R - 0.2, angle, z))
            vis.append(corps)
            x, y = a_l_angle(1, angle)
            places.append(Fixation((x * (R - 0.2), y * (R - 0.2), z), (-x, -y, 0.0), 25.0))
            peau, anneaux[designation] = peau.cut(corps), anneaux[designation].cut(corps)
    montants = [secteur(dedans, r, a, a + 12, p.porte_bas - JEU, bas_porte)
                for a in (180 - p.porte_angle - 7, 180 + p.porte_angle - 5)]
    peau = _facade(c, p, _porte(c, p, peau, montants))

    libre = radial(3.2, 200, R + 5, 180 + 2, p.corps_haut - e / 2)
    peau, anneaux["Anneau du haut"] = peau.cut(libre), anneaux["Anneau du haut"].cut(libre)
    c.ajouter(G, "Peau du corps", CINTRABLE, f"Ø {2 * R:g} mm, épaisseur {p.corps_peau:g} mm", peau)
    for designation, forme in anneaux.items():
        c.ajouter(G, designation, PEINT, f"Ø {2 * r:g} × {forme.BoundBox.ZLength:g} mm", forme)
    for forme in montants:
        c.ajouter(G, "Montant de la porte", PEINT, f"Hauteur {forme.BoundBox.ZLength:g} mm", forme)
    c.ajouter(G, "Vis des anneaux", ACIER, f"{len(vis)} × Ø 3,5 × 25 mm, à l’arrière", Part.makeCompound(vis),
              fixations=places)

    haut, bord = p.corps_haut, R + p.couvercle_debord
    couvercle = cylindre(bord, haut, haut + p.couvercle_epaisseur).cut(pions(p))
    c.ajouter(G, "Couvercle", BOULEAU, f"Ø {2 * bord:g} × {p.couvercle_epaisseur:g} mm",
              ajouter_capteur_niveau(c, p, couvercle))
    c.ajouter(G, "Pions du couvercle", ACIER, f"{len(ANGLES_PIONS)} × Ø 6 mm, tête de 13 mm", pions(p))
    c.ajouter(G, "Verrou du couvercle", ACIER, "Doigt à ressort de 6 mm", verrou(p))


# --- La carte et la batterie --------------------------------------------------------


def loquet_trappe(p: Parametres, ouvert: bool = False) -> Part.Shape:
    """Sa came passe derrière un tasseau, sous le dessus du pied."""
    x, y, axe = LOQUET_TRAPPE_X, p.pied_arriere, p.corps_bas - p.pied_paroi - 22
    came = boite(x - 6, x + 6, y - 19, y - 15, axe - 6, axe + 18)
    if ouvert:
        came.rotate(_v(x, 0, axe), _v(0, 1, 0), 90)
    return cylindre_y(4, y - 19, y + 10, x, axe).fuse(came).fuse(cylindre_y(10, y + 10, y + 20, x, axe))


def place_batterie(p: Parametres, id_reference: str | None = None) -> Part.Shape:
    """La batterie retenue, ou son remplaçant, dans le même logement."""
    if id_reference is None:
        l, e, _ = sources.cotes("batterie")
        h, = sources.cotes("batterie", "# mm avec les cosses")
    else:
        l, e, h = sources.cotes_de(id_reference)
    x, y = -p.pied_demi_largeur + p.pied_paroi + JEU, p.pied_avant + p.pied_paroi + JEU
    return boite(x, x + e, y, y + l, p.pied_etagere, p.pied_etagere + h)


def ajouter_carte_et_batterie(c: Collecte, p: Parametres) -> None:
    G, z, fond = "Carte et batterie", p.pied_etagere, p.pied_arriere
    batterie = place_batterie(p)
    b = batterie.BoundBox
    c.ajouter(G, "Batterie", COMPOSANT, f"{b.YLength:g} × {b.XLength:g} × {b.ZLength:g} mm", batterie,
              sources.masse_g("batterie"))

    # La carte est debout, sa prise USB (bord gauche) vers l’arrière. Dessinée à
    # plat dans son repère, puis relevée : x → −y, y → z, dessus → +x.
    f = sources.carte()
    l, h, e = f["largeur_mm"], f["hauteur_mm"], f["epaisseur_mm"]
    x, x_cloison = p.carte_x, b.XMax + JEU
    matrice = FreeCAD.Matrix(0, 0, 1, x, -1, 0, 0, fond - 15, 0, 1, 0, z + 5, 0, 0, 0, 1)
    circuit = boite(0, l, 0, h, 0, e)
    cloison = boite(x_cloison, x_cloison + 6, fond - 15 - l, fond - 15, z, z + 5 + h)
    entretoises, vis, places = [], [], []
    for t in f["trous_de_vis"]:
        circuit = circuit.cut(cylindre(t["diametre_mm"] / 2, 0, e, t["x"], t["y"]))
        yt, zt = fond - 15 - t["x"], z + 5 + t["y"]
        tige = cylindre_x(1.5, x_cloison + 1, x + e, yt, zt)
        entretoises.append(cylindre_x(3, x_cloison + 6, x, yt, zt).cut(tige))
        cloison = cloison.cut(tige)
        vis.append(tige.fuse(cylindre_x(2.75, x + e, x + e + 2, yt, zt)))
        places.append(Fixation((x + e, yt, zt), (-1.0, 0.0, 0.0), 18.0))
    blocs = [(circuit, "circuit vert")]
    for k in f["connecteurs"]:
        blocs.append((boite(*k["emprise_mm"], e, e + k["hauteur_mm"]), "bornier vert"))
    esp = f["esp32"]
    dessous = esp["usb"]["z_mm"][0] - 2  # la DevKitC-1, sur ses barrettes
    blocs.append((boite(*esp["emprise_mm"], e + dessous, e + esp["hauteur_mm"]), "circuit noir"))
    poses = [(bloc.transformGeometry(matrice), t) for bloc, t in blocs]
    entiere = poses[0][0].fuse([bloc for bloc, _ in poses[1:]])
    c.ajouter(G, "Cloison de la carte", PEINT, "Contreplaqué de 6 mm", cloison)
    c.ajouter(G, "Entretoises de la carte", COMPOSANT, f"{len(vis)} × Ø 6 × {x - x_cloison - 6:g} mm",
              Part.makeCompound(entretoises))
    c.ajouter(G, "Carte", CIRCUIT, f"{l:g} × {h:g} mm", entiere, MASSE_CARTE_G, poses)
    c.ajouter(G, "Vis de la carte", ACIER, f"{len(vis)} × M3 × 18 mm", Part.makeCompound(vis), fixations=places)

    # La trappe ferme le compartiment : quatre aimants et un loquet.
    X, haut = p.pied_demi_largeur, p.corps_bas
    trappe = boite(-X, X, fond, fond + 8, z - 3, haut)
    aimants, pied = [], []
    for cote in (-X + 6, X - 6):
        for za in (z + 25, haut - 20):
            aimants += [cylindre_y(4, fond - 3, fond, cote, za), cylindre_y(4, fond, fond + 3, cote, za)]
            pied.append(aimants[-2])
            trappe = trappe.cut(aimants[-1])
    loquet = loquet_trappe(p)
    c.ajouter(G, "Trappe", PEINT, f"{2 * X:g} × {haut - z + 3:g} × 8 mm",
              trappe.cut(cylindre_y(4.2, fond - 1, fond + 9, LOQUET_TRAPPE_X, p.corps_bas - p.pied_paroi - 22)))
    c.ajouter(G, "Aimants de la trappe", ACIER, f"{len(aimants)} × Ø 8 × 3 mm", Part.makeCompound(aimants))
    c.ajouter(G, "Loquet de la trappe", ACIER, "Un quart de tour", loquet)
    dessus = haut - p.pied_paroi
    c.ajouter(G, "Tasseau de la trappe", PEINT, "Tasseau de 12 × 10 mm",
              boite(-X + p.pied_paroi, X - p.pied_paroi, fond - 14, fond - 4, dessus - 12, dessus))
    c.percer("Pied 1", pied)
