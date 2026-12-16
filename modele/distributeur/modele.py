"""L’îlot entier, aux grands volumes : socle, gamelles, corps, réservoir, bloc de
dosage, carte et batterie, bloc d’eau. Cotes dans parametres.py, composants et
carte dans sources.py.

Les assemblages fins (poches, aimants, logements, bascule, entraînement du bec)
ne sont pas encore dessinés.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import cached_property

import FreeCAD
import Part

from distributeur import sources
from distributeur.piece import (
    ACIER, BOULEAU, CAOUTCHOUC, CINTRABLE, CIRCUIT, COMPOSANT, DENSITES_G_CM3, INOX, PA12, PEINT,
    PLASTIQUE, SILICONE, Collecte, Piece, boite, cylindre, cylindre_x, tronc,
)
from parametres import Parametres

GROUPES = ("Socle", "Gamelles", "Corps", "Réservoir", "Bloc de dosage", "Carte et batterie", "Bloc d’eau")
JEU = 2.0  # mm, entre deux pièces dont l’une bouge ou se retire
MASSE_CARTE_G = 150  # estimée : carte assemblée et ESP32-S3 enfiché
VIDE = 1.0  # mm³ : en dessous, deux pièces ne font que se toucher


def _v(x, y, z=0.0) -> FreeCAD.Vector:
    return FreeCAD.Vector(x, y, z)


@dataclass(frozen=True)
class Modele:
    parametres: Parametres
    pieces: tuple[Piece, ...]

    def groupes(self) -> list[str]:
        return list(GROUPES)

    def groupe(self, nom: str) -> list[Piece]:
        return [p for p in self.pieces if p.groupe == nom]

    def piece(self, nom: str) -> Piece:
        return next(p for p in self.pieces if p.nom == nom)

    @cached_property
    def boite_englobante(self) -> FreeCAD.BoundBox:
        b = FreeCAD.BoundBox()
        for p in self.pieces:
            b.add(p.forme.BoundBox)
        return b

    @property
    def masse_kg(self) -> float:
        """À vide : ni croquettes, ni eau."""
        return sum(p.masse_kg for p in self.pieces)

    def traversees(self) -> list[tuple[str, str, float]]:
        """Les paires de pièces qui se traversent, et leur volume commun (mm³)."""
        formes = [(p.nom, p.forme, p.forme.BoundBox) for p in self.pieces]
        trouvees = []
        for i, (nom_a, a, ba) in enumerate(formes):
            for nom_b, b, bb in formes[i + 1:]:
                if not ba.intersect(bb):
                    continue
                volume = a.common(b).Volume
                if volume > VIDE:
                    trouvees.append((nom_a, nom_b, volume))
        return trouvees


def angles_gamelles(p: Parametres) -> list[float]:
    """Degrés depuis l’avant, de la gauche vers la droite."""
    return [(i - (p.gamelles - 1) / 2) * p.gamelle_pas for i in range(p.gamelles)]


def a_l_angle(distance: float, angle: float) -> tuple[float, float]:
    """Le point (x, y) à cette distance de l’axe du bec, à cet angle de l’avant."""
    a = math.radians(angle)
    return distance * math.sin(a), -distance * math.cos(a)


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


def dessus_socle(p: Parametres) -> float:
    return p.patin_hauteur + p.socle_epaisseur


def _socle(c: Collecte, p: Parametres) -> None:
    plateau = _contour_socle(p).extrude(_v(0, 0, p.socle_epaisseur))
    plateau.translate(_v(0, 0, p.patin_hauteur))
    c.ajouter("Socle", "Plateau du socle", BOULEAU, f"Épaisseur {p.socle_epaisseur:g} mm", plateau)
    for x, y in points_patins(p):
        c.ajouter("Socle", "Patin", CAOUTCHOUC, f"Ø {2 * p.patin_rayon:g} × {p.patin_hauteur:g} mm",
                  cylindre(p.patin_rayon, 0, p.patin_hauteur, x, y))
    if p.lest_kg:
        x, y0 = p.pied_demi_largeur - p.pied_paroi, p.pied_avant + p.pied_paroi
        y1 = p.pied_arriere - p.pied_paroi
        hauteur = p.lest_kg * 1e6 / DENSITES_G_CM3[ACIER] / (2 * x * (y1 - y0))
        z = dessus_socle(p)
        c.ajouter("Socle", "Lest", ACIER, f"{p.lest_kg:g} kg", boite(-x, x, y0, y1, z, z + hauteur))


def _bol(diametre, z, hauteur, x, y, paroi=1.0) -> Part.Shape:
    """Une gamelle du commerce, réduite à un bol droit."""
    r = diametre / 2
    return cylindre(r, z, z + hauteur, x, y).cut(cylindre(r - paroi, z + paroi, z + hauteur, x, y))


def _gamelles(c: Collecte, p: Parametres) -> None:
    for angle in angles_gamelles(p):
        x, y = a_l_angle(p.gamelle_distance, angle)
        c.ajouter("Gamelles", "Gamelle", INOX, f"Ø {p.gamelle_diametre:g} × {p.gamelle_hauteur:g} mm au plus",
                  _bol(p.gamelle_diametre, dessus_socle(p), p.gamelle_hauteur, x, y))


def _pied(p: Parametres) -> Part.Shape:
    """Une boîte ouverte à l’arrière, au-dessus du bloc d’eau ; une étagère."""
    x, e = p.pied_demi_largeur, p.pied_paroi
    z0, z1 = dessus_socle(p), p.corps_bas
    caisse = boite(-x, x, p.pied_avant, p.pied_arriere, z0, z1)
    dedans = (-x + e, x - e, p.pied_avant + e)
    bas = boite(*dedans, p.pied_arriere - e, z0, p.pied_etagere - e)
    haut = boite(*dedans, p.pied_arriere, p.pied_etagere, z1 - e)
    return caisse.cut(bas).cut(haut)


def _corps(c: Collecte, p: Parametres) -> None:
    R, r = p.corps_rayon, p.corps_rayon - p.corps_peau
    fond_haut = p.corps_bas + p.fond_epaisseur
    c.ajouter("Corps", "Pied", PEINT, f"Contreplaqué de {p.pied_paroi:g} mm", _pied(p))
    jupe = tronc(p.jupe_rayon_bas, R, p.jupe_bas, p.corps_bas).cut(
        tronc(p.jupe_rayon_bas - p.jupe_epaisseur, R - p.jupe_epaisseur, p.jupe_bas, p.corps_bas))
    x = p.pied_demi_largeur + JEU
    jupe = jupe.cut(boite(-x, x, p.pied_avant - JEU, p.pied_arriere + JEU, p.jupe_bas - 1, p.corps_bas + 1))
    c.ajouter("Corps", "Cône fixe", CINTRABLE, f"Épaisseur {p.jupe_epaisseur:g} mm", jupe)
    c.ajouter("Corps", "Fond du corps", PEINT, f"Ø {2 * R:g} × {p.fond_epaisseur:g} mm",
              cylindre(R, p.corps_bas, fond_haut).cut(cylindre(p.fond_passage, p.corps_bas, fond_haut)))

    peau = cylindre(R, fond_haut, p.corps_haut).cut(cylindre(r, fond_haut, p.corps_haut))

    def secteur(demi_angle, z0, z1):
        coin = Part.makeCylinder(R + 10, z1 - z0, _v(0, 0, z0), _v(0, 0, 1), 2 * demi_angle)
        coin.rotate(_v(0, 0, 0), _v(0, 0, 1), 90 - demi_angle)
        return coin

    jeu_angle = math.degrees(JEU / R)
    porte = peau.common(secteur(p.porte_angle, p.porte_bas, p.porte_haut))
    peau = peau.cut(secteur(p.porte_angle + jeu_angle, p.porte_bas - JEU, p.porte_haut + JEU))
    c.ajouter("Corps", "Peau du corps", CINTRABLE, f"Ø {2 * R:g} mm, épaisseur {p.corps_peau:g} mm", peau)
    c.ajouter("Corps", "Porte arrière", CINTRABLE, f"Hauteur {p.porte_haut - p.porte_bas:g} mm", porte)

    e = p.anneau_epaisseur
    z = p.anneau_porteur_bas
    passage = rayon_reservoir(p, z + e) + JEU
    c.ajouter("Corps", "Anneau porteur", PEINT, f"Ø {2 * r:g} × {e:g} mm",
              cylindre(r, z, z + e).cut(cylindre(passage, z, z + e)))
    z = p.corps_haut - e
    c.ajouter("Corps", "Anneau du haut", PEINT, f"Ø {2 * r:g} × {e:g} mm",
              cylindre(r, z, z + e).cut(cylindre(p.reservoir_rayon + JEU, z, z + e)))
    c.ajouter("Corps", "Couvercle", BOULEAU, f"Ø {2 * R:g} × {p.couvercle_epaisseur:g} mm",
              cylindre(R, p.corps_haut, p.corps_haut + p.couvercle_epaisseur))


def _hauteur_entonnoir(p: Parametres, rayon: float, sortie: float) -> float:
    return (rayon - sortie) * math.tan(math.radians(p.reservoir_pente))


def rayon_reservoir(p: Parametres, z: float) -> float:
    """Le rayon extérieur du réservoir à cette hauteur."""
    sortie = p.reservoir_sortie / 2 + p.reservoir_paroi
    return min(p.reservoir_rayon, sortie + (z - p.reservoir_bas) / math.tan(math.radians(p.reservoir_pente)))


def interieur_reservoir(p: Parametres) -> Part.Shape:
    """Ce que le réservoir contient, plein à ras bord."""
    sortie, r = p.reservoir_sortie / 2, p.reservoir_rayon - p.reservoir_paroi
    z = p.reservoir_bas + _hauteur_entonnoir(p, r, sortie)
    return tronc(sortie, r, p.reservoir_bas, z).fuse(cylindre(r, z, p.reservoir_haut))


def _reservoir(c: Collecte, p: Parametres) -> None:
    sortie = p.reservoir_sortie / 2 + p.reservoir_paroi
    z = p.reservoir_bas + _hauteur_entonnoir(p, p.reservoir_rayon, sortie)
    dehors = tronc(sortie, p.reservoir_rayon, p.reservoir_bas, z).fuse(cylindre(p.reservoir_rayon, z, p.reservoir_haut))
    c.ajouter("Réservoir", "Réservoir", PLASTIQUE, f"{p.reservoir_litres:g} L, sortie Ø {p.reservoir_sortie:g} mm",
              dehors.cut(interieur_reservoir(p)))
    l, w, h = sources.cotes("niveau-reservoir")
    c.ajouter("Réservoir", "Capteur de niveau", COMPOSANT, f"{l:g} × {w:g} × {h:g} mm",
              boite(-l / 2, l / 2, -w / 2, w / 2, p.corps_haut - h, p.corps_haut), sources.masse_g("niveau-reservoir"))


def bec(p: Parametres, angle: float = 0.0) -> Part.Shape:
    """Le bec tourné vers `angle` (degrés depuis l’avant), coupé à plat en haut
    et en bas."""
    diametre, longueur, paroi = sources.forme("bec", "Tube de # mm de diamètre intérieur et # mm de long, paroi de # mm")
    pente = math.radians(p.bec_pente)
    axe = _v(0, -math.cos(pente), -math.sin(pente))
    entree = _v(0, -p.bec_decalage, p.bec_entree)
    marge = diametre + 2 * paroi
    depart = entree - axe * marge
    total = longueur + 2 * marge
    r = diametre / 2
    tube = Part.makeCylinder(r + paroi, total, depart, axe).cut(Part.makeCylinder(r, total, depart, axe))
    tranche = boite(-500, 500, -800, 800, sortie_bec(p)[1], p.bec_entree)
    forme = tube.common(tranche)
    forme.rotate(_v(0, 0, 0), _v(0, 0, 1), angle)
    return forme


def sortie_bec(p: Parametres) -> tuple[float, float]:
    """Distance à l’axe de rotation et hauteur du centre de la sortie du bec."""
    _, longueur, _ = sources.forme("bec", "Tube de # mm de diamètre intérieur et # mm de long, paroi de # mm")
    pente = math.radians(p.bec_pente)
    return p.bec_decalage + longueur * math.cos(pente), p.bec_entree - longueur * math.sin(pente)


def _bloc_de_dosage(c: Collecte, p: Parametres) -> None:
    G = "Bloc de dosage"
    z_fond = p.corps_bas + p.fond_epaisseur

    # Châssis : deux joues, du fond au réservoir.
    for cote in (-1, 1):
        x = sorted((cote * p.chassis_demi_largeur, cote * (p.chassis_demi_largeur - 10)))
        c.ajouter(G, "Joue du châssis", PEINT, "Contreplaqué de 10 mm",
                  boite(*x, -80, 130, z_fond, p.porte_haut))

    # Doseur : le carter, la roue, ses palettes, le moteur.
    d_int, long, d_ext, paroi = sources.forme(
        "carter-roue", "Tube de # mm de diamètre intérieur et # mm de long, fermé par 2 disques de # mm, paroi de # mm")
    z, l = p.doseur_axe, long / 2
    axe_moteur, = sources.cotes("moteur-doseur", "axe de Ø # mm")
    carter = cylindre_x(d_ext / 2, -l - paroi, l + paroi, 0, z).cut(cylindre_x(d_int / 2, -l, l, 0, z))
    ouverture = d_int / 2 - 15
    carter = carter.cut(boite(-l, l, -ouverture, ouverture, z - d_ext, z + d_ext))
    carter = carter.cut(cylindre_x(axe_moteur / 2 + 1, 0, l + paroi, 0, z))
    c.ajouter(G, "Carter du doseur", PA12, f"Ø {d_ext:g} × {long + 2 * paroi:g} mm", carter)

    d_roue, l_roue, e_roue, nombre, e_porte, _, h_porte = sources.forme(
        "roue", "Tube de # mm de diamètre et # mm de long, paroi de # mm, et # porte-palettes de # × # × # mm")
    m = l_roue / 2
    roue = cylindre_x(d_roue / 2, -m, m, 0, z).cut(cylindre_x(d_roue / 2 - e_roue, -m, m, 0, z))
    palettes = []
    for i in range(int(nombre)):
        def tournee(f, i=i):
            f.rotate(_v(0, 0, z), _v(1, 0, 0), i * 360 / nombre)
            return f
        porte = boite(-m, m, -e_porte / 2, e_porte / 2, z + d_roue / 2 - e_roue / 2, z + d_roue / 2 + h_porte)
        roue = roue.fuse(tournee(porte))
        palettes.append(tournee(boite(-m, m, -1, 1, z + d_roue / 2 + h_porte, z + d_int / 2 - 1)))
    c.ajouter(G, "Roue du doseur", PA12, f"Ø {d_roue:g} × {l_roue:g} mm, {nombre:g} porte-palettes", roue)
    c.ajouter(G, "Palettes souples", SILICONE, f"{nombre:g} palettes de 2 mm", Part.makeCompound(palettes))

    d_mot, l_mot = sources.cotes("moteur-doseur", "Ø # × # mm")
    l_axe, = sources.cotes("moteur-doseur", "plus # mm d’axe")
    decalage, = sources.cotes("moteur-doseur", "décalé de # mm")
    x = l + paroi
    moteur = cylindre_x(d_mot / 2, x, x + l_mot, 0, z - decalage).fuse(cylindre_x(axe_moteur / 2, x - l_axe, x, 0, z))
    c.ajouter(G, "Moteur du doseur", COMPOSANT, f"Ø {d_mot:g} × {l_mot:g} mm", moteur, sources.masse_g("moteur-doseur"))

    # Pesée : le bac bascule autour d’un axe qui passe par son milieu.
    lx, ly, lz, e = sources.forme("bac-pesee", "Boîte ouverte de # × # × # mm, paroi de # mm")
    z = p.pesee_axe
    bac = boite(-lx / 2, lx / 2, -ly / 2, ly / 2, z - lz / 2, z + lz / 2).cut(
        boite(-lx / 2 + e, lx / 2 - e, -ly / 2 + e, ly / 2 - e, z - lz / 2 + e, z + lz / 2))
    c.ajouter(G, "Bac de la pesée", PA12, f"{lx:g} × {ly:g} × {lz:g} mm", bac)
    s_l, s_e, s_h = sources.cotes("moteur-bascule")
    c.ajouter(G, "Moteur de bascule", COMPOSANT, f"{s_l:g} × {s_e:g} × {s_h:g} mm",
              boite(lx / 2 + JEU, lx / 2 + JEU + s_h, -10, s_l - 10, z - s_e / 2, z + s_e / 2),
              sources.masse_g("moteur-bascule"))
    a, b, h = sources.cotes("fin-bascule")
    c.ajouter(G, "Contact de bascule", COMPOSANT, f"{a:g} × {b:g} × {h:g} mm",
              boite(-lx / 2 - JEU - a, -lx / 2 - JEU, -b / 2, b / 2, z - h / 2, z + h / 2), sources.masse_g("fin-bascule"))
    a, b, h = sources.cotes("capteur-poids")
    y = p.fond_passage
    c.ajouter(G, "Capteur de poids", COMPOSANT, f"{a:g} × {b:g} × {h:g} mm",
              boite(-a / 2, a / 2, y, y + b, z_fond, z_fond + h), sources.masse_g("capteur-poids"))

    # Bec, vers l’avant, et son moteur posé sur le fond.
    c.ajouter(G, "Bec", PA12, sources.composant("bec")["forme"], bec(p))
    s_l, s_e, s_h = sources.cotes("moteur-bec")
    c.ajouter(G, "Moteur du bec", COMPOSANT, f"{s_l:g} × {s_e:g} × {s_h:g} mm",
              boite(-s_l / 2, s_l / 2, -p.fond_passage - 40 - s_e, -p.fond_passage - 40, z_fond, z_fond + s_h),
              sources.masse_g("moteur-bec"))


def _carte_et_batterie(c: Collecte, p: Parametres) -> None:
    G = "Carte et batterie"
    z = p.pied_etagere
    milieu = (p.pied_avant + p.pied_paroi + p.pied_arriere) / 2
    lb, eb, _ = sources.cotes("batterie")
    hb, = sources.cotes("batterie", "# mm avec les cosses")
    x = -p.pied_demi_largeur + p.pied_paroi + JEU
    c.ajouter(G, "Batterie", COMPOSANT, f"{lb:g} × {eb:g} × {hb:g} mm",
              boite(x, x + eb, milieu - lb / 2, milieu + lb / 2, z, z + hb), sources.masse_g("batterie"))

    # La carte est debout, sa prise USB (bord gauche) vers l’arrière. Dessinée à
    # plat dans son repère, puis relevée : x → −y, y → z, dessus → +x.
    f = sources.carte()
    l, h, e = f["largeur_mm"], f["hauteur_mm"], f["epaisseur_mm"]
    circuit = boite(0, l, 0, h, 0, e)
    for t in f["trous_de_vis"]:
        circuit = circuit.cut(cylindre(t["diametre_mm"] / 2, 0, e, t["x"], t["y"]))
    blocs = [(circuit, "circuit vert")]
    for k in f["connecteurs"]:
        blocs.append((boite(*k["emprise_mm"], e, e + k["hauteur_mm"]), "bornier vert"))
    esp = f["esp32"]
    dessous = esp["usb"]["z_mm"][0] - 2  # la DevKitC-1, sur ses barrettes
    blocs.append((boite(*esp["emprise_mm"], e + dessous, e + esp["hauteur_mm"]), "circuit noir"))

    matrice = FreeCAD.Matrix(0, 0, 1, x + eb + 20, -1, 0, 0, p.pied_arriere - 15, 0, 1, 0, z + 5, 0, 0, 0, 1)
    poses = [(b.transformGeometry(matrice), t) for b, t in blocs]
    entiere = poses[0][0].fuse([b for b, _ in poses[1:]])
    c.ajouter(G, "Carte", CIRCUIT, f"{l:g} × {h:g} mm", entiere, MASSE_CARTE_G, poses)


def _bloc_d_eau(c: Collecte, p: Parametres) -> None:
    G = "Bloc d’eau"
    X, e, z0 = p.eau_demi_largeur, p.eau_paroi, dessus_socle(p)
    caisse = boite(-X, X, p.eau_avant, p.eau_arriere, z0, p.eau_haut - e)
    dedans = (-X + e, X - e, p.eau_avant + e, p.eau_arriere - e)
    caisse = caisse.cut(boite(*dedans, z0, p.bidon_bas - e)).cut(boite(*dedans, p.bidon_bas, p.eau_haut - e))
    c.ajouter(G, "Caisse de l’eau", PEINT, f"Contreplaqué de {e:g} mm", caisse)
    c.ajouter(G, "Couvercle de l’eau", BOULEAU, f"Épaisseur {e:g} mm",
              boite(-X, X, p.eau_avant, p.eau_arriere, p.eau_haut - e, p.eau_haut))
    l, w, h = p.bidon
    y = (p.eau_avant + p.eau_arriere) / 2
    ext = boite(-l / 2, l / 2, y - w / 2, y + w / 2, p.bidon_bas, p.bidon_bas + h)
    c.ajouter(G, "Bidon d’eau", PLASTIQUE, f"{p.bidon_litres:g} L, {l:g} × {w:g} × {h:g} mm",
              ext.cut(interieur_bidon(p)))
    d, ep = sources.cotes("niveau-eau", "Ø # × # mm")
    c.ajouter(G, "Capteur du bidon", COMPOSANT, f"Ø {d:g} × {ep:g} mm",
              cylindre_x(d / 2, l / 2, l / 2 + ep, y, p.bidon_bas + 30), sources.masse_g("niveau-eau"))
    c.ajouter(G, "Gamelle d’eau", INOX, f"Ø {p.gamelle_diametre:g} × {p.gamelle_hauteur:g} mm",
              _bol(p.gamelle_diametre, z0, p.gamelle_hauteur, 0, p.gamelle_eau_centre))


def interieur_bidon(p: Parametres) -> Part.Shape:
    """Ce que le bidon contient, plein."""
    l, w, h = p.bidon
    e = p.bidon_paroi
    y = (p.eau_avant + p.eau_arriere) / 2
    return boite(-l / 2 + e, l / 2 - e, y - w / 2 + e, y + w / 2 - e, p.bidon_bas + e, p.bidon_bas + h - e)


def construire(p: Parametres) -> Modele:
    c = Collecte(GROUPES)
    for dessiner in (_socle, _gamelles, _corps, _reservoir, _bloc_de_dosage, _carte_et_batterie, _bloc_d_eau):
        dessiner(c, p)
    return Modele(p, tuple(c.liste()))
