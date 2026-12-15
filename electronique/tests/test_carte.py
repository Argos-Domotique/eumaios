from collections import Counter

import pytest

from carte import AFFECTATION_ESP32, BROCHES_A_EVITER, COMPOSANTS, ESP32_DEVKITC_1, composant, reseaux
from catalogue import ARTICLES


def test_les_references_sont_uniques():
    assert [r for r, n in Counter(c.reference for c in COMPOSANTS).items() if n > 1] == []


def test_chaque_reseau_relie_au_moins_deux_broches():
    assert {nom: b for nom, b in reseaux().items() if len(b) < 2} == {}


def test_les_broches_de_l_esp32_sont_affectees_une_fois_chacune():
    esp32 = composant("U1")
    for gpio, (reseau, _usage) in AFFECTATION_ESP32.items():
        assert esp32.broche(gpio).reseau == reseau
    signaux = [r for r, _ in AFFECTATION_ESP32.values()]
    assert len(signaux) == len(set(signaux))


def test_aucune_broche_a_eviter_n_est_affectee():
    assert set(AFFECTATION_ESP32) & set(BROCHES_A_EVITER) == set()


def test_les_mesures_analogiques_sont_sur_l_adc1():
    """L’ADC2 ne se lit pas pendant que le Wi-Fi marche."""
    for reseau in ("MESURE_BATTERIE", "PRESENCE_SECTEUR"):
        gpio = next(g for g, (r, _) in AFFECTATION_ESP32.items() if r == reseau)
        assert 1 <= int(gpio.removeprefix("GPIO")) <= 10


def test_le_brochage_est_celui_des_deux_connecteurs_de_la_devkitc_1():
    assert len(ESP32_DEVKITC_1) == 44
    assert ESP32_DEVKITC_1[0] == ("J1-1", "3V3")
    assert ESP32_DEVKITC_1[20] == ("J1-21", "5V")
    assert ESP32_DEVKITC_1[22] == ("J3-1", "GND")


def test_le_3_3_volts_de_la_carte_ne_rejoint_pas_celui_de_la_devkitc():
    """Deux régulateurs reliés en sortie se combattraient."""
    assert {b.reseau for b in composant("U1").broches if b.nom == "3V3"} == {None}


@pytest.mark.parametrize("c", [c for c in COMPOSANTS if c.article], ids=lambda c: c.reference)
def test_chaque_piece_posee_a_son_article_en_stock(c):
    a = ARTICLES[c.article]
    assert a.code.startswith("C") and a.stock >= 1000, c.reference


def test_chaque_piece_posee_par_le_fabricant_a_un_article():
    hors_carte = {"U1", "BT1", "F1", "RT1", "PS1"}
    assert {c.reference for c in COMPOSANTS if not c.article} == hors_carte


def test_chaque_puce_nomme_son_remplacant_ou_dit_qu_il_n_y_en_a_pas():
    for c in COMPOSANTS:
        if c.puce:
            assert ARTICLES[c.article].remplacant, c.reference
