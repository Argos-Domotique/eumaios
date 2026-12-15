"""Ce que l’alimentation garantit, dans les pires cas des fiches et des tolérances."""
import pytest

import energie
from carte import composant

# Les limites viennent du ticket #9 et des fiches, pas du code testé.
BLOC_MIN_V, BLOC_MAX_V = 17.46, 19.76
ENTREE_ESP32_MAX_V = 3.3


# --- Charge ---------------------------------------------------------------------

def test_la_charge_est_de_1_ampere():
    c = energie.courant_de_charge()
    assert c.nominal == pytest.approx(1.0, abs=0.01)
    assert 0.95 < c.mini < c.maxi < 1.05


def test_sans_cavalier_la_charge_est_de_13_6_volts():
    v = energie.tension_de_charge(cavalier=False)
    assert v.nominal == pytest.approx(13.6, abs=0.05)
    # Maintien permanent de la PS-1270 : 13,5 à 13,8 V.
    assert 13.45 <= v.mini and v.maxi <= 13.8


def test_avec_le_cavalier_la_charge_est_de_14_4_volts_et_ne_depasse_jamais_14_6():
    v = energie.tension_de_charge(cavalier=True)
    assert v.nominal == pytest.approx(14.4, abs=0.05)
    assert v.mini >= 14.2  # fiche de la PowerBrick+ : 14,4 V ± 0,2 V
    assert v.maxi < 14.6


def test_un_cavalier_perdu_ou_mal_enfiche_donne_la_tension_la_plus_basse():
    """Cavalier absent : le transistor qui monte la tension reste bloqué."""
    assert composant("Q3").broche("G").reseau == "MODE_LIFEPO4"
    rappel = composant("R13")
    assert {b.reseau for b in rappel.broches} == {"MODE_LIFEPO4", "GND"}
    assert energie.tension_de_charge(cavalier=False).maxi < energie.tension_de_charge(cavalier=True).mini


def test_sans_cavalier_la_charge_ne_s_arrete_pas_avec_le_cavalier_elle_s_arrete():
    """TERM_EN : sous 0,4 V, maintien permanent ; au-dessus de 1,6 V, arrêt en fin de charge."""
    assert composant("U2").broche("TERM_EN").reseau == "MODE_LIFEPO4"
    assert energie.tension_term_en(cavalier=False) < 0.4
    assert energie.tension_term_en(cavalier=True) > 1.6


def test_le_bloc_le_plus_faible_suffit_a_charger_a_la_tension_la_plus_haute():
    assert energie.ENTREE_V == (BLOC_MIN_V, BLOC_MAX_V)
    assert energie.tension_mini_au_chargeur() > energie.tension_de_charge(cavalier=True).maxi + 0.5
    # Le chargeur ne doit pas se croire sur un bloc trop faible.
    assert energie.seuil_bloc_faible().maxi < BLOC_MIN_V


# --- Température -------------------------------------------------------------------

def test_pas_de_charge_hors_des_limites_des_deux_batteries():
    """Plomb : −20 à 50 °C ; LiFePO4 : 0 à 60 °C. La même fenêtre convient aux deux."""
    f = energie.fenetre_de_temperature()
    assert 0 < f.froid.mini <= f.froid.nominal < 10
    assert 40 < f.chaud.nominal <= f.chaud.maxi < 50


def test_une_sonde_debranchee_ou_en_court_circuit_arrete_la_charge():
    assert not energie.charge_permise(resistance_sonde_kohm=float("inf"))
    assert not energie.charge_permise(resistance_sonde_kohm=0)
    assert energie.charge_permise(resistance_sonde_kohm=10)  # 25 °C


# --- Le module ne fausse pas la charge ------------------------------------------------

def test_le_courant_du_module_ne_passe_pas_par_la_mesure_du_chargeur():
    """Le module prend son énergie avant le chargeur ; la mesure R8 ne voit que la batterie."""
    assert [b.reseau for b in composant("R8").broches] == ["CHG_SRP", "V_BATTERIE"]
    assert "CHG_SRP" not in energie.reseaux_traverses("V_SECTEUR", "V_MODULE")
    assert energie.reseaux_traverses("V_SECTEUR", "V_MODULE") == ["V_SECTEUR", "V_MODULE"]


def test_bloc_branche_la_batterie_n_alimente_pas_le_module():
    """La diode de secours reste bloquée : le bloc le plus faible dépasse la batterie la plus chargée."""
    assert energie.v_module_sur_secteur()[0] > energie.tension_de_charge(cavalier=True).maxi


def test_pendant_une_coupure_le_chargeur_ne_contourne_pas_la_coupure_basse():
    """Le transistor du chargeur laisse remonter la batterie vers son entrée : D3 l’arrête là."""
    d3 = composant("D3")
    assert (d3.broche("A").reseau, d3.broche("K").reseau) == ("V_SECTEUR", "V_CHARGEUR")
    assert composant("Q2").broche("D2").reseau == "V_CHARGEUR"
    assert energie.reseaux_traverses("V_BATTERIE", "V_MODULE") == ["V_BATTERIE", "V_SECOURS", "V_MODULE"]
    assert energie.reseaux_traverses("V_BATTERIE", "V_MODULE", sans=("V_SECOURS",)) == []


# --- Coupure de courant ------------------------------------------------------------------

def test_une_coupure_ne_redemarre_pas_la_carte():
    """Deux diodes, sans commande : la batterie prend le relais dès que l’entrée baisse,
    et sa tension la plus basse suffit aux convertisseurs."""
    for diode, source in (("D2", "V_SECTEUR"), ("D6", "V_SECOURS")):
        d = composant(diode)
        assert (d.broche("A").reseau, d.broche("K").reseau) == (source, "V_MODULE")
    plancher = energie.v_module_sur_batterie_mini()
    assert plancher > energie.ENTREE_MINI_6V_V
    assert plancher > energie.ENTREE_MINI_5V_V
    assert energie.ENTREE_MINI_6V_V > 6 and energie.ENTREE_MINI_5V_V > 5


def test_l_interrupteur_de_la_batterie_est_deja_ferme_quand_le_secteur_tombe():
    assert energie.seuil_de_remise().maxi < energie.tension_de_charge(cavalier=False).mini


# --- Décharge profonde --------------------------------------------------------------------

def test_la_batterie_est_coupee_avant_la_decharge_profonde():
    """La PS-1270 est vide à 10,5 V ; on garde au moins 0,5 V d’avance."""
    s = energie.seuil_de_coupure()
    assert s.nominal == pytest.approx(11.3, abs=0.05)
    assert s.mini >= 11.0
    # Au-dessus, le moteur ferait couper une batterie encore à moitié pleine.
    assert s.maxi <= 11.6


def test_la_coupure_ne_bat_pas_quand_la_batterie_remonte_au_repos():
    assert energie.seuil_de_remise().mini - energie.seuil_de_coupure().maxi > 1.0


def test_une_fois_coupee_la_batterie_tient_des_mois():
    assert energie.courant_apres_coupure_uA() < 200
    assert energie.jours_apres_coupure(reserve_Ah=0.35) > 60  # 5 % de 7 Ah


def test_la_coupure_protege_aussi_avant_la_coupure_interne_de_la_lifepo4():
    assert energie.seuil_de_coupure().mini > 10.0


# --- Mesures ----------------------------------------------------------------------------------

@pytest.mark.parametrize("mesure, plein, vide", [
    # Même si le chargeur tombait en panne et passait toute la tension du bloc.
    ("MESURE_BATTERIE", BLOC_MAX_V, 11.0),
    ("PRESENCE_SECTEUR", BLOC_MAX_V, BLOC_MIN_V),
])
def test_les_mesures_ne_depassent_pas_3_3_volts_et_restent_lisibles(mesure, plein, vide):
    assert energie.tension_mesuree(mesure, plein).maxi < ENTREE_ESP32_MAX_V
    assert energie.tension_mesuree(mesure, vide).mini > 1.0


# --- Rails ---------------------------------------------------------------------------------------

def test_le_6_volts_convient_aux_servomoteurs_et_fournit_3_amperes():
    v = energie.tension_6v()
    assert v.nominal == pytest.approx(6.0, abs=0.01)
    assert 5.0 <= v.mini and v.maxi <= 7.2  # DSS-M15S et SER0030 : au plus étroit
    assert energie.courant_disponible_6v() >= 3.0
    assert energie.SATURATION_BOBINE_6V_A > energie.LIMITE_CRETE_6V_A


def test_le_5_volts_et_le_3_3_volts():
    v5, v33 = energie.tension_5v(), energie.tension_3v3()
    assert 4.75 <= v5.mini and v5.maxi <= 5.25
    assert 3.2 <= v33.mini and v33.maxi <= 3.4


# --- Protections -------------------------------------------------------------------------------------

def test_un_bloc_branche_a_l_envers_ne_traverse_pas():
    """Q1 : drain côté prise, source côté carte ; grille au 0 V, sa diode interne pointe vers la carte."""
    q1 = composant("Q1")
    assert {q1.broche(f"D{i}").reseau for i in range(1, 5)} == {"PRISE_PLUS"}
    assert {q1.broche(f"S{i}").reseau for i in range(1, 4)} == {"V_SECTEUR"}
    assert energie.tension_grille("Q1", BLOC_MAX_V) < 25  # limite de la fiche
    assert energie.tension_grille("Q1", BLOC_MIN_V) > 6   # complètement passant
    # À l’envers, il supporte la tension du bloc.
    assert BLOC_MAX_V < energie.TENSION_MAX_AO4407A_V


def test_la_prise_est_positive_au_centre():
    j1 = composant("J1")
    assert "5,5 × 2,1" in j1.valeur
    assert j1.broche("CENTRE").reseau == "PRISE_PLUS"
    assert j1.broche("CORPS").reseau == "GND"


def test_l_ecreteur_laisse_passer_le_bloc_et_protege_le_chargeur():
    assert energie.ECRETEUR_REPOS_V > BLOC_MAX_V
    assert energie.ECRETEUR_MAX_V < energie.TENSION_MAX_CHARGEUR_V


def test_le_fusible_est_le_premier_composant_apres_la_batterie():
    f1 = composant("F1")
    assert [b.reseau for b in f1.broches] == ["BATTERIE_PLUS", "BORNE_BATTERIE"]
    assert [b.reseau for b in composant("BT1").broches] == ["BATTERIE_PLUS", "GND"]
    # Il laisse passer le pire cas sans fondre, et fond bien avant ce que donne la batterie (70 A).
    assert energie.courant_batterie_max_A() <= 0.75 * energie.FUSIBLE_A
    assert energie.FUSIBLE_A <= 7
