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

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Dosage:
    """Le bloc de dosage. Les hauteurs s’empilent depuis le fond du corps : une
    cote qui grandit pousse le réservoir, donc la hauteur où verser le sac."""

    paroi: float = 1.5                # pas moins que PAROI_MIN_MM
    jeu_impression: float = 0.5       # entre deux pièces imprimées qui glissent

    # Platine : elle porte tout le bloc et loge les deux engrenages
    platine_rayon: float = 165
    platine_epaisseur: float = 15
    logement: float = 7.5             # profondeur, sous la platine

    # Bec : un col debout qui tourne sur l’axe, puis un tube en pente
    bec_col: float = 36               # rayon intérieur
    bec_coude: float = 481            # hauteur où le tube quitte l’axe
    bec_portee: float = 222           # de l’axe au centre de la sortie
    bec_pente: float = 45
    denture_module: float = 2
    denture_dents: int = 48           # autant au pignon : le servomoteur fait 270°
    denture_epaisseur: float = 6
    denture_jeu: float = 0.25

    # Entonnoir fixe, entre la pesée et le bec
    entonnoir_sortie: float = 34      # rayon
    entonnoir_pente: float = 50
    entonnoir_demi_largeur: float = 60
    entonnoir_avant: float = 64
    entonnoir_arriere: float = 40

    # Pesée : un bac en U, qui bascule vers l’avant
    bac_longueur: float = 116
    bac_largeur: float = 90
    bac_hauteur: float = 95
    pesee_axe: float = 605
    bascule: float = 145              # degrés
    versement_g: float = 250
    tourillon: float = 8              # rayon
    tourillon_bout: float = 72        # du milieu au bout du tourillon
    bac_levee: float = 18             # pour sortir le bac de ses berceaux
    choc_arret_s: float = 0.05        # hypothèse : une poche s’arrête en 1/20 s

    # Doseur
    doseur_axe: float = 731
    palette: tuple[float, float] = (80, 50)
    palette_epaisseur: float = 2
    roue_paroi: float = 2
    carter_paroi: float = 2
    carter_coupe: float = 50          # du dessous du carter à l’axe de la roue
    carter_entree: float = 50         # demi-ouverture, en haut
    carter_sortie: float = 41         # demi-ouverture, en bas
    tremie_rayon: float = 72          # à peine plus large que la sortie du réservoir
    tremie_hauteur: float = 52
    doseur_glisse: float = 13         # vers la gauche, pour quitter le moteur

    # Châssis
    joue_gauche: float = 88           # de l’axe à sa face intérieure
    joue_droite: float = 78
    joue_epaisseur: float = 10
    joue_haut: float = 770
    tablette_epaisseur: float = 8
    tole: float = 5                   # plaques du support de la pesée


@dataclass(frozen=True)
class Parametres:
    # Socle : demi-disque devant, côtés droits, angles arrondis derrière
    socle_rayon: float = 450          # sa moitié de largeur
    socle_arriere: float = 920        # de l’axe du bec au bord arrière
    socle_angle: float = 250          # rayon des angles arrière
    socle_epaisseur: float = 30
    patin_hauteur: float = 10
    patin_rayon: float = 20
    patin_retrait: float = 35         # du bord du socle à l’axe d’un patin

    # Gamelles : six places identiques
    gamelles: int = 6
    gamelle_diametre: float = 240     # au plus ; celle du commerce est dans composants.json
    gamelle_hauteur: float = 70       # au plus
    gamelle_distance: float = 286     # de l’axe du bec au milieu de la place
    gamelle_pas: float = 52           # degrés entre deux gamelles

    # Corps : peau en contreplaqué cintrable, pied, jupe conique fixe
    corps_rayon: float = 240
    corps_peau: float = 10
    corps_bas: float = 488            # dessous du fond
    fond_epaisseur: float = 12
    fond_passage: float = 100         # rayon du trou où passent les croquettes
    corps_haut: float = 1293          # sous le couvercle
    couvercle_epaisseur: float = 30
    couvercle_debord: float = 5       # pour le prendre à deux mains
    jupe_bas: float = 325
    jupe_rayon_bas: float = 215
    jupe_epaisseur: float = 5
    porte_bas: float = 517            # laisse 15 mm à l’anneau du bas, une épaisseur du commerce
    porte_haut: float = 870
    porte_angle: float = 45           # degrés, de part et d’autre de l’arrière
    anneau_epaisseur: float = 18
    anneau_interieur: float = 205     # rayon ; la cuve passe dedans
    anneau_porteur_bas: float = 1000
    facade_hauteur: float = 940       # le bouton ; le voyant est 30 mm au-dessus
    pied_demi_largeur: float = 92
    pied_avant: float = 155
    pied_arriere: float = 350
    pied_paroi: float = 12
    pied_etagere: float = 348         # dessus de l’étagère de la batterie et de la carte

    # Réservoir : diamètre, épaisseur et pente viennent de la cuve retenue
    # (composants.json, reservoirs)
    reservoir_litres: float = 40
    reservoir_bas: float = 850
    reservoir_haut: float = 1288
    reservoir_sortie: float = 140     # diamètre intérieur ; 140 à 180 mm selon la recherche
    vue_capteur: float = 15           # rayon du trou par où le capteur voit le niveau

    dosage: Dosage = field(default_factory=Dosage)

    carte_x: float = 7                # sa face arrière, derrière sa cloison

    # Bloc d’eau : une caisse étroite, le bidon couché dedans, la gamelle derrière.
    # Les cotes du bidon et de la gamelle viennent de composants.json (socle).
    eau_avant: float = 360      # le couvercle passe devant la trappe
    eau_arriere: float = 716
    eau_demi_largeur: float = 136
    eau_haut: float = 343             # sous la trappe de la carte
    eau_paroi: float = 10
    eau_fente: float = 50             # demi-largeur, pour le robinet
    bidon_litres: float = 10
    bidon_bas: float = 103
    bidon_paroi: float = 1.3          # d’après sa masse
    bidon_avance: float = 28          # vers le pied, pour libérer la gamelle d’eau
    gamelle_eau_jeu: float = 6        # du bout du robinet au bord extérieur
    capteur_eau_y: float = 540
    capteur_eau_hauteur: float = 62   # sur la partie plate de la paroi
    capteur_eau_creux: tuple[float, float] = (36, 31)

    # Câble 18 V : sous le plateau, puis debout dans le pied
    cable_x: float = 55
    cable_y: float = 180
    cable_passage: float = 8          # rayon : la fiche y passe
    cable_rainure: float = 8          # profondeur, sous le plateau
    cable_fiche: float = 11           # diamètre du corps de la fiche, estimé

    # Lest caché sous le bidon (kg) ; 0 : aucune pièce. Un test refuse moins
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
# Impression, à la maison sur une Sovol SV08 (350 × 350 × 345 mm) : le bec y tient
# entier. La paroi minimale reste celle des fabricants (composants-et-matieres.md).
PAROI_MIN_MM = 1.5
IMPRESSION_MAX_MM = (350, 350, 345)
# Le temps et le courant d’une impression, estimés : du PETG à environ 12 cm³ par
# heure, plateau chauffé compris, autour de 200 W en moyenne.
IMPRESSION_CM3_PAR_HEURE = 12
IMPRESSION_KW = 0.2
CAPTEUR_POIDS_MAX_G = 1000            # SEN-HX711-01, 1 kg
LEST_MAX_KG = 15                      # spec plans-distributeur
DISTANCE_PRISE_M = 2.0                # du meuble à la prise, au plus (spec plans-distributeur)
PLACE_POUR_BOIRE = 800                # mm, de l’arrière au mur (spec plans-distributeur)
G = 9.81                              # m/s²
# Le distributeur complet, cartes comprises (spec plans-distributeur) : un repère, pas un plafond.
REPERE_EUR = 1200

# Choix de construction (mm)
LARGEUR_LEST, PROFONDEUR_LEST, PLAQUES_LEST = 240, 200, 2
TASSEAU = 12                          # sous le couvercle de l’eau
RAYON_PIONS = 218                     # de l’axe aux pions du couvercle
BERCEAU_X, TRAVERSE = 63.5, 8         # support de la pesée : de l’axe à un berceau ; épaisseur de la traverse
