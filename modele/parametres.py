"""Le seul fichier de paramètres du distributeur.

Change une cote ci-dessous, puis relance la génération :

    freecadcmd modele/generer.py

Repère (mm) : l’axe du bec est en x = 0, y = 0 ; x vers la droite et y vers
l’arrière, vus de devant ; z vers le haut, le sol en z = 0. Les angles se
comptent depuis l’avant, positifs vers la droite.

Les cotes des composants achetés et de la carte ne sont pas ici : elles sont
relues dans composants/ et dans docs-site/static/electronique/ (voir
distributeur/sources.py). Aucune cote n’a été essayée.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Parametres:
    # Socle : demi-disque devant, côtés droits, angles arrondis derrière
    socle_rayon: float = 450          # sa moitié de largeur
    socle_arriere: float = 870        # de l’axe du bec au bord arrière
    socle_angle: float = 250          # rayon des angles arrière
    socle_epaisseur: float = 30
    patin_hauteur: float = 10
    patin_rayon: float = 20
    patin_retrait: float = 35         # du bord du socle à l’axe d’un patin

    # Gamelles : six places identiques
    gamelles: int = 6
    gamelle_diametre: float = 240
    gamelle_hauteur: float = 70
    gamelle_distance: float = 290     # de l’axe du bec à celui de la gamelle
    gamelle_pas: float = 52           # degrés entre deux gamelles

    # Corps : peau en contreplaqué cintrable, pied, jupe conique fixe
    corps_rayon: float = 240
    corps_peau: float = 10
    corps_bas: float = 488            # dessous du fond
    fond_epaisseur: float = 12
    fond_passage: float = 100         # rayon du trou où passent les croquettes
    corps_haut: float = 1235          # sous le couvercle
    couvercle_epaisseur: float = 30
    jupe_bas: float = 352
    jupe_rayon_bas: float = 230
    jupe_epaisseur: float = 5
    porte_bas: float = 515
    porte_haut: float = 795
    porte_angle: float = 45           # degrés, de part et d’autre de l’arrière
    anneau_epaisseur: float = 18
    anneau_porteur_bas: float = 1000
    pied_demi_largeur: float = 92
    pied_avant: float = 155
    pied_arriere: float = 350
    pied_paroi: float = 12
    pied_etagere: float = 335         # dessus de l’étagère de la batterie et de la carte

    # Réservoir
    reservoir_litres: float = 40
    reservoir_bas: float = 810
    reservoir_haut: float = 1230
    reservoir_rayon: float = 215
    reservoir_paroi: float = 4
    reservoir_sortie: float = 150     # diamètre ; 140 à 180 mm selon la recherche
    reservoir_pente: float = 60       # degrés sur l’horizontale ; plus de 58

    # Bloc de dosage
    bec_entree: float = 460           # hauteur du plan d’entrée du bec
    bec_decalage: float = 45          # de l’axe de rotation au centre de l’entrée
    bec_pente: float = 45
    pesee_axe: float = 590            # hauteur de l’axe de bascule
    doseur_axe: float = 735           # hauteur de l’axe de la roue
    chassis_demi_largeur: float = 135

    # Bloc d’eau
    eau_avant: float = 355
    eau_arriere: float = 600
    eau_demi_largeur: float = 175
    eau_haut: float = 330
    eau_paroi: float = 12
    bidon_litres: float = 10
    bidon: tuple[float, float, float] = (280, 210, 185)
    bidon_bas: float = 124            # au-dessus du bord de la gamelle d’eau
    bidon_paroi: float = 2
    gamelle_eau_centre: float = 735

    # Lest caché dans le bas du pied (kg) ; 0 : aucune pièce. Un test refuse moins
    # que ce que demande le calcul de stabilité.
    lest_kg: float = 10


PARAMETRES = Parametres()

# Au-dessus, verser un sac devient difficile (spec plans-distributeur).
HAUTEUR_DE_VERSEMENT_MAX = 1300


@dataclass(frozen=True)
class ChienDresse:
    """Un grand chien debout sur ses pattes arrière, les pattes avant contre le
    corps. Aucune mesure publiée n’a été trouvée : ce sont des hypothèses."""

    masse_kg: float = 40
    hauteur_pattes: float = 1100      # mm
    # Distance horizontale des pattes arrière au centre de gravité du chien :
    # environ la moitié de 60 cm, des pattes arrière au meuble.
    recul_centre: float = 300
    # Il ne se pose pas doucement : la poussée est majorée de moitié.
    elan: float = 1.5


CHIEN = ChienDresse()
CROQUETTES_KG_PAR_LITRE = 0.35        # docs/dev/recherches/doseurs-et-croquettes.md
# Les masses des pièces sont estimées : l’îlot doit tenir 20 % de plus que la
# poussée du chien.
MARGE_MASSES = 1.2
LEST_MAX_KG = 15                      # spec plans-distributeur
