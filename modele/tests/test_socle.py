"""Ce que garantissent le socle, l’eau et l’arrivée du câble."""

from dataclasses import replace

import FreeCAD
import pytest

from distributeur import socle, sources
from distributeur.alimentation import DISTANCE_PRISE_M, alimentation, courant
from distributeur.corps import a_l_angle, dessus_socle
from distributeur.dosage import bec
from distributeur.modele import construire
from distributeur.piece import boite, cylindre
from distributeur.stabilite import volumes_l
from parametres import LEST_MAX_KG, PARAMETRES

P = PARAMETRES
BIDON = ("Bidon d’eau", "Robinet du bidon")
ELECTRONIQUE = ("Carte", "Batterie", "Cloison de la carte", "Vis de la carte", "Entretoises de la carte")


@pytest.fixture(scope="module")
def modele():
    return construire(P)


def _touche(modele, forme, sauf=()):
    return sorted(p.nom for p in modele.pieces if p.designation not in sauf and p.nom not in sauf
                  and p.forme.BoundBox.intersect(forme.BoundBox) and p.forme.common(forme).Volume > 1)


def _deplace(forme, x=0.0, y=0.0, z=0.0):
    forme = forme.copy()
    forme.translate(FreeCAD.Vector(x, y, z))
    return forme


def _forme(modele, designation):
    return modele.piece(f"{designation} 1").forme


# --- Des modèles du commerce ---------------------------------------------------


def test_gamelles_et_bidon_ont_les_cotes_du_vendeur(modele):
    for nom in ("Gamelle", "Gamelle d’eau"):
        b = _forme(modele, nom).BoundBox
        assert (b.XLength, b.ZLength) == (pytest.approx(210, abs=0.1), pytest.approx(70, abs=0.1))
        assert b.XLength <= P.gamelle_diametre and b.ZLength <= P.gamelle_hauteur
    b = _forme(modele, "Bidon d’eau").BoundBox
    assert [b.XLength, b.YLength, b.ZLength] == pytest.approx([204, 306, 228], abs=0.5)
    assert P.bidon_litres <= volumes_l(modele)[1]
    assert sources.socle("gamelle")["quantite"] == P.gamelles + 1


# --- Tout se retire ------------------------------------------------------------


def test_le_bidon_sort_par_le_haut_sans_ouvrir_le_reste(modele):
    """Seul le couvercle de l’eau est ôté : ni la trappe, ni la porte."""
    for leve in range(0, 301, 20):
        assert _touche(modele, socle.bloc_bidon(P, leve=leve), (*BIDON, "Couvercle de l’eau")) == [], leve
    couvercle = _forme(modele, "Couvercle de l’eau")
    for y, z in ((0, 5), (0, 14), (50, 14), (200, 14), (400, 14)):  # soulevé, puis tiré
        assert _touche(modele, _deplace(couvercle, y=y, z=z), ("Couvercle de l’eau",)) == [], (y, z)
    assert "Caisse de l’eau 1" in _touche(modele, _deplace(couvercle, y=5), ("Couvercle de l’eau",))


def test_chaque_gamelle_de_croquettes_se_retire_seule(modele):
    for i, angle in enumerate(socle.angles_gamelles(P), 1):
        nom = f"Gamelle {i}"
        for recul in range(0, 261, 20):
            x, y = a_l_angle(recul, angle)
            assert _touche(modele, _deplace(modele.piece(nom).forme, x, y, 1), (nom,)) == [], (nom, recul)


def test_la_gamelle_d_eau_se_retire_seule_bidon_pousse(modele):
    """Couvercle fermé : on pousse le bidon vers le pied, le robinet quitte la gamelle."""
    gamelle = _forme(modele, "Gamelle d’eau")
    for avance in (*range(0, int(P.bidon_avance), 8), P.bidon_avance):
        # Le bout du robinet sort de la gamelle par-dessus son bord : voir plus bas.
        assert _touche(modele, socle.bloc_bidon(P, avance=avance), (*BIDON, "Gamelle d’eau")) == [], avance
    pousse = socle.bloc_bidon(P, avance=P.bidon_avance)
    for recul in range(0, 261, 20):
        sortie = _deplace(gamelle, y=recul)
        assert _touche(modele, sortie, (*BIDON, "Gamelle d’eau")) == [], recul
        assert sortie.common(pousse).Volume < 1, recul
    # Sans pousser le bidon, le robinet la retient.
    assert _deplace(gamelle, y=15).common(socle.bloc_bidon(P)).Volume > 1


# --- L’eau coule, puis s’arrête --------------------------------------------------


def test_le_robinet_trempe_dans_la_gamelle_et_le_bidon_se_vide_au_dessus(modele):
    g, niveau = _forme(modele, "Gamelle d’eau").BoundBox, socle.niveau_eau(P)
    # L’eau couvre le fond et reste à 2 cm au moins du bord.
    assert g.ZMin + 30 <= niveau <= g.ZMax - 20
    y, _ = socle.axe_robinet(P)
    bout = cylindre(socle.BOUT, niveau, niveau + 1, 0, y)
    assert bout.cut(cylindre(g.XLength / 2 - 1, niveau, niveau + 1, 0, g.Center.y)).Volume < 1
    assert P.bidon_bas > niveau


def test_le_capteur_et_son_remplacant_touchent_une_paroi_qu_ils_acceptent(modele):
    bidon = _forme(modele, "Bidon d’eau")
    retenu = sources.composant("niveau-eau")
    remplacant = retenu["remplacants"][0]["reference"]
    for reference in (retenu["reference"], remplacant):
        paroi_max, = sources.lire("de # mm au plus", sources.technique(reference, "fixation"))
        assert P.bidon_paroi <= paroi_max, reference
    assert modele.piece("Bidon d’eau 1").materiau == "Plastique alimentaire"  # pas de métal
    for reference in (None, remplacant):
        capteur = socle.capteur_eau(P, reference)
        assert _touche(modele, capteur, ("Capteur du bidon", "Mousse du capteur")) == [], reference
        # À plat : toute sa face touche, aucun vide entre la paroi et lui.
        appui = _deplace(capteur, x=-0.5).common(bidon).Volume
        attendu = capteur.Volume / capteur.BoundBox.XLength * 0.5
        assert appui == pytest.approx(attendu, rel=0.01), reference
        assert capteur.BoundBox.ZMax < P.bidon_bas + 0.4 * bidon.BoundBox.ZLength, reference


# --- Une fuite -------------------------------------------------------------------


def test_une_fuite_ressort_a_l_arriere_sans_monter(modele):
    """Au ras du plancher, l’eau trouve une sortie à l’arrière, et aucune vers le pied."""
    caisse = _forme(modele, "Caisse de l’eau")
    plancher, e, x = P.bidon_bas, P.eau_paroi, P.eau_demi_largeur
    sortie = boite(-x + e, x - e, P.eau_arriere - 18, P.eau_arriere - e, plancher - 5, plancher + 5)
    for piece in modele.pieces:
        if piece.designation not in (*BIDON, "Gamelle d’eau"):  # elle reçoit la fuite
            assert piece.forme.common(sortie).Volume < 1, piece.nom
    dos = boite(-x, x, P.eau_avant, P.eau_avant + e, plancher, P.eau_haut - 40)
    assert dos.cut(caisse).Volume < 1


def test_l_eau_n_atteint_ni_les_croquettes_ni_l_electronique(modele):
    """Elles sont plus haut que le dessus du bidon, sauf dans le bec et les gamelles,
    loin de la caisse. Le seul trou de la caisse débouche sous l’étagère."""
    caisse = _forme(modele, "Caisse de l’eau")
    for angle in socle.angles_gamelles(P):
        assert bec(P, angle).distToShape(caisse)[0] > 100, angle
    for piece in modele.groupe("Gamelles"):
        assert piece.forme.distToShape(caisse)[0] > 50, piece.nom
    haut = _forme(modele, "Bidon d’eau").BoundBox.ZMax
    for piece in modele.pieces:
        if piece.designation in ELECTRONIQUE or (piece.groupe in ("Réservoir", "Bloc de dosage")
                                                  and piece.designation != "Bec"):
            assert piece.forme.BoundBox.ZMin > haut, piece.nom
    trou = socle.passage_capteur_eau(P).BoundBox
    assert trou.ZMax < P.pied_etagere - P.pied_paroi and trou.ZMin > P.bidon_bas + 150
    # La fiche du câble, seule jonction dans le meuble, est en haut elle aussi.
    assert socle.points_cable(P)[-1].z > haut


# --- Le câble --------------------------------------------------------------------


def test_le_cable_permet_2_m_jusqu_a_la_prise():
    assert alimentation(P).portee_m >= DISTANCE_PRISE_M == 2
    couvre, _, _ = sources.cotes_socle("passe-cable", "# × # × # mm")
    accepte, = sources.cotes_socle("passe-cable", "câble de # mm au plus")
    cable, = sources.cotes_socle("rallonge", "câble de # mm")
    assert couvre >= 1000 * DISTANCE_PRISE_M and accepte >= cable


def test_la_chute_de_tension_calculee_a_la_main():
    # 20 W sous 20 V au départ, 1 Ω : I = (20 − √(400 − 80)) ÷ 2 = 1,056 A
    assert courant(20, 20, 1) == pytest.approx(1.056, abs=0.001)
    with pytest.raises(ValueError):
        courant(200, 20, 1)


def test_la_carte_garde_sa_tension_d_entree_minimale():
    a = alimentation(P)
    assert a.section_mm2 == pytest.approx(0.595, abs=0.001)
    assert a.tension_carte_v >= a.entree_min_v
    assert a.courant_a <= a.courant_max_a


def test_la_fiche_passe_jusqu_a_la_carte(modele):
    """Par le trou du socle, puis celui de l’étagère."""
    z = socle.points_cable(P)[2].z
    fiche = cylindre(P.cable_fiche / 2, 0, z, P.cable_x, P.cable_y)
    assert _touche(modele, fiche, ("Câble 18 V",)) == []


def test_aucun_230_v_dans_le_meuble(modele):
    assert "hors du module" in sources.technique(sources.composant("bloc-secteur")["reference"], "cotes")
    for piece in modele.pieces:
        assert "secteur" not in f"{piece.nom} {piece.section}".lower(), piece.nom


# --- Le lest ----------------------------------------------------------------------


@pytest.mark.parametrize("kg", [P.lest_kg, LEST_MAX_KG])
def test_le_lest_se_pose_en_dernier_et_se_cache(modele, kg):
    """Gamelle d’eau et plinthe ôtées, les plaques glissent depuis l’arrière."""
    plaques = socle.places_lest(replace(P, lest_kg=kg))
    assert sum(q.Volume for q in plaques) / 1e6 * 7.85 == pytest.approx(kg)
    plinthe = _forme(modele, "Plinthe").BoundBox
    for plaque in plaques:
        for recul in range(0, 401, 40):
            assert _touche(modele, _deplace(plaque, y=recul), ("Lest", "Plinthe", "Gamelle d’eau")) == [], recul
        b = plaque.BoundBox
        assert b.ZMin >= dessus_socle(P) - 1e-6 and b.ZMax < P.bidon_bas - P.eau_paroi
        # De l’arrière, la plinthe le couvre.
        assert plinthe.XMin <= b.XMin and plinthe.XMax >= b.XMax and plinthe.ZMax >= b.ZMax


def test_sans_lest_aucune_plaque():
    assert socle.places_lest(replace(P, lest_kg=0)) == []
