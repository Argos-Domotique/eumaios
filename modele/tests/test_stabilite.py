from dataclasses import replace

import pytest

from distributeur.modele import construire
from distributeur.stabilite import calculer, distances_aux_bords, enveloppe, poussee
from parametres import CHIEN, LEST_MAX_KG, MARGE_MASSES, PARAMETRES, ChienDresse


@pytest.fixture(scope="module")
def cas():
    return calculer(construire(PARAMETRES), CHIEN)


def test_la_poussee_d_un_chien_calculee_a_la_main():
    # 40 kg × 9,81 × 300 ÷ 1 100 = 107 N, majorés de moitié
    chien = ChienDresse(masse_kg=40, hauteur_pattes=1100, recul_centre=300, elan=1.5)
    assert poussee(chien) == pytest.approx(160.5, abs=0.1)


def test_la_distance_au_bord_le_plus_proche():
    carre = enveloppe([(0, 0), (100, 0), (100, 100), (0, 100), (50, 50), (50, 0)])
    assert len(carre) == 4
    assert min(distances_aux_bords((20, 50), carre)) == pytest.approx(20)
    assert min(distances_aux_bords((-5, 50), carre)) == pytest.approx(-5)


def test_les_quatre_cas_sont_calcules(cas):
    assert {(c.reservoir_plein, c.bidon_plein) for c in cas} == {(True, True), (True, False), (False, True), (False, False)}


def test_l_ilot_leste_tient_dans_les_quatre_cas_marge_comprise(cas):
    for c in cas:
        assert c.poussee_max_n >= poussee(CHIEN) * MARGE_MASSES, c


def test_le_lest_couvre_le_besoin_sans_depasser_15_kg(cas):
    assert max(c.lest_necessaire_kg for c in cas) <= PARAMETRES.lest_kg <= LEST_MAX_KG


def test_le_lest_necessaire_suffit_tout_juste():
    """Avec un chien plus lourd que le cas publié, qui se passe presque de lest."""
    chien = replace(CHIEN, masse_kg=50)
    sans = calculer(construire(replace(PARAMETRES, lest_kg=0)), chien)
    besoin = max(c.lest_necessaire_kg for c in sans)
    assert besoin > 0
    juste = calculer(construire(replace(PARAMETRES, lest_kg=besoin)), chien)
    assert min(c.poussee_max_n for c in juste) == pytest.approx(poussee(chien) * MARGE_MASSES, rel=1e-6)
