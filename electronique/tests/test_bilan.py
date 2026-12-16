import pytest

import bilan

BLOC_W = 60


def test_le_bloc_suffit_avec_2_amperes_au_doseur():
    b = bilan.puissance_du_bloc(courant_doseur_A=2)
    assert b["total_W"] == pytest.approx(sum(p["puissance_W"] for p in b["postes"]), abs=0.11)
    assert 40 < b["total_W"] < 50
    assert b["marge_W"] == pytest.approx(BLOC_W - b["total_W"], abs=0.06)


def test_le_bloc_suffit_encore_avec_3_amperes_sans_cavalier():
    b = bilan.puissance_du_bloc(courant_doseur_A=3)
    assert b["total_W"] <= BLOC_W
    assert b["marge_W"] < 5, "la page dit que la marge disparaît presque"


def test_avec_le_cavalier_et_3_amperes_la_protection_du_bloc_ne_se_declenche_pas():
    """Le GST60A coupe à partir de 105 % de sa puissance."""
    assert bilan.puissance_du_bloc(3, cavalier=True)["total_W"] < 1.05 * BLOC_W


def test_les_deux_servomoteurs_bloques_prennent_moins_que_le_doseur():
    assert bilan.puissance_servomoteurs_W() < bilan.puissance_du_bloc(2)["total_W"]


@pytest.mark.parametrize("batterie, repas, jours_mini", [
    ("plomb", 2, 1.0), ("plomb", 6, 1.0), ("lifepo4", 2, 2.0), ("lifepo4", 6, 1.5)])
def test_la_batterie_tient_24_heures_repas_compris(batterie, repas, jours_mini):
    assert bilan.autonomie_jours(batterie, repas) >= jours_mini


def test_plus_de_repas_vident_la_batterie_plus_vite():
    assert bilan.autonomie_jours("plomb", 6) < bilan.autonomie_jours("plomb", 2)


def test_la_recharge_prend_plus_que_le_minimum_physique():
    for batterie in ("plomb", "lifepo4"):
        r = bilan.recharge(batterie)
        assert r["duree_h"] > r["a_rendre_Ah"] / 1.0  # 1 A, sans aucune perte
        assert r["duree_h"] < 24


def test_une_lifepo4_avec_le_cavalier_se_recharge_plus_vite_que_sans():
    assert bilan.recharge("lifepo4", cavalier=True)["duree_h"] < bilan.recharge("lifepo4")["duree_h"]


def test_le_plomb_ne_se_calcule_pas_avec_le_cavalier():
    with pytest.raises(ValueError):
        bilan.recharge("plomb", cavalier=True)
