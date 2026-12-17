"""Les vis à bois que le modèle ne dessine pas : elles se percent au montage, à travers un
panneau, dans le suivant. La notice les montre, la liste d’achat les compte.

Un panneau porte le nom de fabrication.py (« Pied, dos »), une pièce entière sa désignation.
Un test refuse une vis qui sort de ses deux panneaux, ou qui en touche un troisième.
"""

from __future__ import annotations

from dataclasses import dataclass

from distributeur import dosage
from distributeur.corps import a_l_angle, dessus_socle
from distributeur.piece import Fixation
from parametres import Parametres

VIS_25, VIS_20, VIS_50 = "VIS-BOIS-3,5x25", "VIS-BOIS-3,5x20", "VIS-BOIS-4x50"
LONGUEURS = {VIS_25: 25.0, VIS_20: 20.0, VIS_50: 50.0}
HAUT, BAS, ARRIERE = (0.0, 0.0, 1.0), (0.0, 0.0, -1.0), (0.0, 1.0, 0.0)

# Les assemblages, par la sous-étape qui les visse.
TABLETTE, PLATINE = "tablette", "platine"
PIED, TASSEAU, FOND, CAGE, CAGE_FOND = "pied", "tasseau", "fond", "cage", "cage sur le fond"
CAISSE, CALES, PIED_SOCLE, CAISSE_SOCLE, BLOC_FOND = (
    "caisse", "cales", "pied sur le socle", "caisse sur le socle", "bloc sur le fond")
DU_BLOC = (TABLETTE, PLATINE)


@dataclass(frozen=True)
class Joint:
    """Des vis identiques, de `pieces[0]`, où est leur tête, dans `pieces[1]`."""

    assemblage: str
    reference: str
    pieces: tuple[str, str]
    places: tuple[Fixation, ...]


def _joint(assemblage, reference, dans, vers, sens, points) -> Joint:
    return Joint(assemblage, reference, (dans, vers),
                 tuple(Fixation(tuple(map(float, q)), sens, LONGUEURS[reference]) for q in points))


def joints(p: Parametres) -> list[Joint]:
    return [*_chassis(p), *_pied(p), *_corps(p), *_eau(p)]


def _chassis(p: Parametres) -> list[Joint]:
    d = p.dosage
    z = d.doseur_axe - d.carter_coupe - d.tablette_epaisseur / 2
    milieu, dessous = d.joue_epaisseur / 2, dosage.dessus_fond(p)
    sortie = []
    for joue, face, sens in (("Joue gauche", -d.joue_gauche, 1.0), ("Joue droite", d.joue_droite, -1.0)):
        dehors, axe = face - sens * d.joue_epaisseur, face - sens * milieu
        sortie += [
            _joint(TABLETTE, VIS_25, joue, "Tablette du doseur", (sens, 0.0, 0.0),
                   [(dehors, y, z) for y in (-55, -15, 25, 65)]),
            _joint(PLATINE, VIS_25, "Platine", joue, HAUT, [(axe, y, dessous) for y in (-75, -55, 92, 108)])]
    return sortie


def _pied(p: Parametres) -> list[Joint]:
    x, e, y0, y1 = p.pied_demi_largeur, p.pied_paroi, p.pied_avant, p.pied_arriere
    z0, sous_plateau, fond = dessus_socle(p), p.patin_hauteur, p.corps_bas + p.fond_epaisseur
    axe, devant, dos = x - e / 2, y0 + e / 2, y1 - e / 2
    sortie = []
    for cote, s in (("Pied, côté gauche", -1), ("Pied, côté droit", 1)):
        for panneau, points in (
                ("Pied, devant", [(devant, z0 + h) for h in (60, 200, 360)]),
                ("Pied, dessus", [(y1 - d, p.corps_bas - e / 2) for d in (110, 40)]),
                ("Pied, étagère", [(y1 - d, p.pied_etagere - e / 2) for d in (110, 40)]),
                ("Pied, dos", [(dos, z0 + h) for h in (60, 150, 250)])):
            sortie.append(_joint(PIED, VIS_25, cote, panneau, (-s, 0.0, 0.0), [(s * x, y, z) for y, z in points]))
        sortie += [
            _joint(PIED_SOCLE, VIS_50, "Plateau du socle", cote, HAUT,
                   [(s * axe, y, sous_plateau) for y in (y0 + 45, y1 - 40)]),
            _joint(FOND, VIS_25, "Fond du corps", cote, BAS, [(s * axe, y, fond) for y in (y0 + 25, y0 + 50)])]
    return [*sortie,
            _joint(PIED_SOCLE, VIS_50, "Plateau du socle", "Pied, devant", HAUT,
                   [(a, devant, sous_plateau) for a in (-40, 40)]),
            _joint(PIED_SOCLE, VIS_50, "Plateau du socle", "Pied, dos", HAUT,
                   [(a, dos, sous_plateau) for a in (-30, 30)]),
            _joint(FOND, VIS_25, "Fond du corps", "Pied, devant", BAS, [(a, devant, fond) for a in (-40, 40)]),
            _joint(TASSEAU, VIS_20, "Tasseau de la trappe", "Pied, dessus", HAUT,
                   [(a, y1 - 9, p.corps_bas - e - 12) for a in (-60, 60)])]


def _corps(p: Parametres) -> list[Joint]:
    milieu = (p.anneau_interieur + p.corps_rayon - p.corps_peau) / 2
    fond, porte = p.corps_bas + p.fond_epaisseur, p.porte_haut - 10 + p.anneau_epaisseur
    sortie = []
    for montant, angle in (("Montant de la porte droit", 179 - p.porte_angle),
                           ("Montant de la porte gauche", 181 + p.porte_angle)):
        x, y = a_l_angle(milieu, angle)
        sortie += [_joint(CAGE, VIS_25, "Anneau du bas", montant, HAUT, [(x, y, fond)]),
                   _joint(CAGE, VIS_25, "Anneau de la porte", montant, BAS, [(x, y, porte)])]
    return [*sortie,
            _joint(CAGE_FOND, VIS_25, "Anneau du bas", "Fond du corps", BAS,
                   [(*a_l_angle(milieu, a), p.porte_bas - 2) for a in (0, 50, 90, 180, 270, 310)]),
            _joint(BLOC_FOND, VIS_25, "Platine", "Fond du corps", BAS,
                   [(*a_l_angle(p.dosage.platine_rayon - 15, a), dosage.dessus_platine(p)) for a in (35, 150, 210, 325)])]


def _eau(p: Parametres) -> list[Joint]:
    X, e, y0, y1 = p.eau_demi_largeur, p.eau_paroi, p.eau_avant, p.eau_arriere
    z0, plancher, sous_plateau = dessus_socle(p), p.bidon_bas - e / 2, p.patin_hauteur
    nom = "Caisse de l’eau, "
    sortie = [_joint(CAISSE, VIS_25, f"{nom}devant", f"{nom}plancher", ARRIERE, [(a, y0, plancher) for a in (-70, 70)])]
    for cote, cale, fronton, s in (("côté gauche", "gauche", "fronton gauche", -1),
                                   ("côté droit", "droite", "fronton droit", 1)):
        dedans = (-s, 0.0, 0.0)
        sortie += [
            _joint(CAISSE, VIS_25, f"{nom}devant", nom + cote, ARRIERE,
                   [(s * (X - e / 2), y0, z0 + h) for h in (30, 140, 250)]),
            _joint(CAISSE, VIS_25, nom + cote, f"{nom}plancher", dedans, [(s * X, y0 + d, plancher) for d in (90, 240)]),
            _joint(CAISSE, VIS_25, nom + cote, nom + fronton, dedans, [(s * X, y1 - e / 2, z0 + h) for h in (120, 250)]),
            _joint(CALES, VIS_25, nom + cote, f"Cale du bidon {cale}", dedans,
                   [(s * X, y0 + d, p.bidon_bas + 45) for d in (70, 290)]),
            _joint(CAISSE_SOCLE, VIS_50, "Plateau du socle", nom + cote, HAUT,
                   [(s * (X - e / 2), y0 + d, sous_plateau) for d in (60, 280)])]
    return [*sortie, _joint(CAISSE_SOCLE, VIS_50, "Plateau du socle", f"{nom}devant", HAUT,
                            [(a, y0 + e / 2, sous_plateau) for a in (-90, 90)])]


def nombres(p: Parametres, bloc: bool = False) -> dict[str, int]:
    """Combien de chaque vis : le distributeur entier, ou le bloc de dosage seul."""
    sortie: dict[str, int] = {}
    for j in joints(p):
        if not bloc or j.assemblage in DU_BLOC:
            sortie[j.reference] = sortie.get(j.reference, 0) + len(j.places)
    return sortie
