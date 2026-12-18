"""Ce que l’îlot garantit, vérifié sur sa géométrie."""

import itertools
from dataclasses import replace

import pytest

from distributeur import sources
from distributeur.corps import a_l_angle
from distributeur.dosage import bec, sortie_bec
from distributeur.modele import construire
from distributeur.piece import cylindre
from distributeur.socle import angles_gamelles, cotes_gamelle, distance_gamelle
from distributeur.stabilite import volumes_l
from parametres import HAUTEUR_DE_REMPLISSAGE_MAX, PARAMETRES


@pytest.fixture(scope="module")
def modele():
    return construire(PARAMETRES)


def test_aucune_piece_n_en_traverse_une_autre(modele):
    assert modele.traversees() == []


def test_deux_pieces_qui_se_traversent_sont_trouvees():
    serre = construire(replace(PARAMETRES, gamelle_distance=230))
    assert ("Gamelle 1", "Gamelle 2") in [(a, b) for a, b, _ in serre.traversees()]


def test_chaque_piece_est_une_forme_valide_et_pese(modele):
    for p in modele.pieces:
        assert p.locale.isValid() and p.masse_kg > 0, p.nom


def test_six_places_pour_des_gamelles_de_24_cm_au_plus(modele):
    assert len([p for p in modele.pieces if p.designation == "Gamelle"]) == 6
    z = PARAMETRES.patin_hauteur + PARAMETRES.socle_epaisseur
    places = [cylindre(120, z, z + PARAMETRES.gamelle_hauteur, *a_l_angle(PARAMETRES.gamelle_distance, angle))
              for angle in angles_gamelles(PARAMETRES)]
    for a, b in itertools.combinations(places, 2):
        assert a.distToShape(b)[0] > 10
    for place in places:
        for p in modele.pieces:
            if p.designation != "Gamelle":
                assert p.forme.common(place).Volume < 1, p.nom


def test_les_gamelles_sont_dans_la_course_du_servomoteur():
    angles = angles_gamelles(PARAMETRES)
    assert sources.course_du_bec() == 270
    assert max(angles) - min(angles) <= sources.course_du_bec()
    assert max(angles) == -min(angles)


def test_le_bec_verse_dans_chaque_gamelle(modele):
    """Toute la sortie du bec est au-dessus de l’intérieur de la gamelle."""
    for i, angle in enumerate(angles_gamelles(PARAMETRES), 1):
        x, y = a_l_angle(distance_gamelle(PARAMETRES), angle)
        ouverture = cylindre(cotes_gamelle()[0] / 2, 0, 1000, x, y)
        bas = sortie_bec(PARAMETRES)[1]
        bout = bec(PARAMETRES, angle).common(cylindre(1000, bas, bas + 1))
        assert bout.cut(ouverture).Volume / bout.Volume < 0.02, i
        assert modele.piece(f"Gamelle {i}").forme.BoundBox.ZMax < bas


def test_le_reservoir_et_le_bidon_contiennent_ce_qu_ils_annoncent(modele):
    reservoir, bidon = volumes_l(modele)
    assert 40 <= reservoir < 45
    assert 10 <= bidon <= 11.2  # 11 L à ras bord selon le vendeur


def test_la_sortie_et_la_pente_du_reservoir_suivent_la_recherche():
    assert 140 <= PARAMETRES.reservoir_sortie <= 180
    assert sources.reservoir()["penteDeg"] > 58


def test_le_sac_se_verse_sous_1_30_m(modele):
    assert modele.piece("Réservoir 1").forme.BoundBox.ZMax <= PARAMETRES.corps_haut <= HAUTEUR_DE_REMPLISSAGE_MAX


def test_la_carte_et_les_composants_ont_les_cotes_de_leurs_sources(modele):
    def cotes(nom):
        b = modele.piece(nom).forme.BoundBox
        return sorted(round(c, 1) for c in (b.XLength, b.YLength, b.ZLength))

    assert cotes("Batterie 1") == [65, 98, 151]
    assert cotes("Capteur de poids 1") == [14.2, 15, 80]
    assert modele.piece("Batterie 1").masse_kg == 2.17
    f = sources.carte()
    carte = modele.piece("Carte 1").forme.BoundBox
    assert carte.ZLength == pytest.approx(f["hauteur_mm"], abs=1)
    assert carte.YLength == pytest.approx(f["largeur_mm"], abs=1)
    # Ses prises USB, au bord gauche de la carte, s’ouvrent vers l’arrière.
    assert PARAMETRES.pied_arriere - carte.YMax < 20


def test_l_eau_est_sous_la_carte_et_la_batterie(modele):
    haut = max(p.forme.BoundBox.ZMax for p in modele.groupe("Bloc d’eau"))
    assert haut < min(p.forme.BoundBox.ZMin for p in modele.groupe("Carte et batterie") if p.designation != "Câble 18 V")
