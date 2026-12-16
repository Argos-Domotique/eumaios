"""Ce que la carte fournit aux capteurs, à l’horloge et à la façade, et ce qu’elle en lit."""
import json

import pytest

import capteurs
import courants
import energie
import moteurs
import pcb
from carte import AFFECTATION_ESP32, AFFECTATION_EXTENSION, COMPOSANTS, CONNECTEURS, composant, reseaux
from generer import DEPOT

ENTREE_ESP32_MAX_V = 3.3
EXTENSEUR_MAX_V = 5.5      # TCA9535, entrées
EXTENSEUR_ETAT_HAUT = 0.7  # part de son alimentation

# Ce que chaque capteur demande, d’après les fiches citées par composants.json :
# tension admise et courant au plus (A).
BESOINS = {
    "MS12R": (0, 250, 0),  # contact sec ; courant minimal non publié
    "SEN-HX711-01, 1 kg": (2.6, 5.25, 0.004),  # ce que lui donnait son module ; pont supposé de 1 kΩ
    "CZL635, 5 kg": (2.6, 5, 0.0044),  # 5 V selon sa fiche ; un pont de jauges accepte moins
    "Grove HX711 (101020712)": (2.6, 5.5, 0.0015 + 0.0044),
    "VL53L4CD (ADA5396)": (3.2, 5, 0.040),
    "SEN0204": (4.75, 24, 0.005),  # 5 V selon sa fiche, essayé par DFRobot sur le 5 V d’un Arduino
    "SEN0715": (3.2, 5, 0.007),  # 3,3 V selon sa fiche
}


def rappels():
    return {frozenset(b.reseau for b in c.broches) for c in COMPOSANTS if c.forme == "R"}


# --- Connecteurs ---------------------------------------------------------------------

def test_chaque_capteur_et_chaque_repli_a_un_connecteur_a_la_bonne_tension_et_au_bon_courant():
    achats = json.loads((DEPOT / "composants/composants.json").read_text("utf-8"))["composants"]
    pieces = {p["reference"] for a in achats if a["groupe"] == "Capteurs" for p in [a, *a["remplacants"]]}
    assert pieces - {"HX711"} == set(BESOINS)  # la puce HX711 est posée sur la carte
    for piece, (mini, maxi, courant) in BESOINS.items():
        branchements = [c for c in CONNECTEURS if piece in c.pieces]
        assert branchements, piece
        for c in branchements:
            a = capteurs.alimentation(c.reference)
            assert mini <= a.mini_V and a.maxi_V <= maxi, (piece, c.reference)
            assert a.courant_A >= courant, (piece, c.reference)


@pytest.mark.parametrize("reference, broches", [
    ("J15", {"E+": "POIDS_ALIM", "E−": "GND", "A+": "POIDS_PLUS", "A−": "POIDS_MOINS"}),
    ("J16", {"0 V": "GND", "3,3 V": "+3V3", "DT": "POIDS_EXTERNE_BRUT", "SCK": "POIDS_SCK_EXTERNE"}),
    ("J18", {"0 V": "GND", "3,3 V": "+3V3", "SDA": "SDA", "SCL": "SCL"}),
    ("J19", {"SIGNAL": "NIVEAU_EAU_BRUT", "5 V": "+5V", "0 V": "GND"}),
    ("J20", {"SIGNAL": "NIVEAU_EAU_BRUT", "3,3 V": "+3V3", "0 V": "GND"}),
])
def test_les_broches_de_chaque_connecteur_de_capteur(reference, broches):
    assert {b.nom: b.reseau for b in composant(reference).broches} == broches


def test_la_reserve_a_deux_contacts_et_une_prise_i2c():
    references = {c.reference for c in CONNECTEURS if c.reserve}
    assert {"J23", "J24", "J25"} <= references
    assert [(b.nom, b.reseau) for b in composant("J25").broches] == [
        (b.nom, b.reseau) for b in composant("J18").broches]


# --- Poids ------------------------------------------------------------------------------

def test_la_puce_hx711_est_sur_la_carte_et_lit_le_bornier():
    u = composant("U15")
    assert u.article == "HX711"
    assert len(u.broches) == 16
    # Sans son régulateur interne (fiche) : VSUP sur la plus haute tension, VFB à la masse, BASE libre.
    assert (u.broche("VSUP").reseau, u.broche("VFB").reseau, u.broche("BASE").reseau) == ("+3V3", "GND", None)
    assert u.broche("AVDD").reseau == composant("J15").broche("E+").reseau
    assert (u.broche("XI").reseau, u.broche("RATE").reseau) == ("GND", "GND")  # horloge interne, 10 mesures/s
    assert frozenset({"POIDS_PLUS", u.broche("INA+").reseau}) in rappels()
    assert frozenset({"POIDS_MOINS", u.broche("INA−").reseau}) in rappels()


def test_le_signal_du_capteur_de_poids_reste_dans_la_plage_de_la_puce():
    v = capteurs.excitation()
    assert v.mini >= 2.6
    for tension in (v.mini, v.maxi):
        assert 1.2 < tension / 2 < tension - 1.3


@pytest.mark.parametrize("capacite_g", [1000, 5000])
def test_le_bruit_de_la_puce_est_negligeable_devant_5_grammes(capacite_g):
    assert capteurs.bruit_de_pesee_g(capacite_g) < 0.5


def test_les_deux_convertisseurs_ont_chacun_leur_entree():
    """L’horloge est commune ; sans convertisseur externe, son entrée dit « pas de mesure prête »."""
    assert composant("U15").broche("DOUT").reseau == "POIDS_DT"
    assert {"POIDS_DT", "POIDS_EXTERNE", "POIDS_SCK"} <= {r for r, _ in AFFECTATION_ESP32.values()}
    assert frozenset({"+3V3", "POIDS_EXTERNE"}) in rappels()
    assert frozenset({"GND", "POIDS_SCK"}) in rappels()


# --- Ce que lisent l’ESP32-S3 et l’extenseur ------------------------------------------------

def test_aucune_entree_de_l_esp32_ne_depasse_3_3_volts():
    """Chaque broche affectée est une sortie, ou une entrée dont la tension est calculée."""
    v33 = energie.tension_3v3().maxi
    entrees = {**moteurs.signaux_lus(), **capteurs.signaux_lus_par_l_esp32(),
               **{m: energie.tension_mesuree(m, energie.ENTREE_V[1]).maxi
                  for m in ("MESURE_BATTERIE", "PRESENCE_SECTEUR")}}
    sorties = {f"{s}_{n}" for s in ("DOSEUR", "RESERVE") for n in ("MARCHE", "LIMITE")} | {
        "BEC", "BASCULE", "SERVO_RESERVE", "POIDS_SCK"}
    assert set(entrees) | sorties == {r for r, _ in AFFECTATION_ESP32.values()}
    assert not set(entrees) & sorties
    numeriques = {f"{s}_ENCODEUR_{v}" for s in ("DOSEUR", "RESERVE") for v in "AB"} | set(
        capteurs.signaux_lus_par_l_esp32())
    for reseau, maxi in entrees.items():
        # Le 3,3 V de la carte porte sa tolérance de 1,5 %, comme celui de l’ESP32-S3.
        assert maxi <= (v33 if reseau in numeriques else ENTREE_ESP32_MAX_V), reseau


def test_aucune_broche_de_l_esp32_ne_touche_une_tension_de_plus_de_3_3_volts():
    """Ni directement, ni par une seule résistance."""
    hautes = {"+5V", "+6V", "V_MOTEURS", "+12V_RESERVE", "NIVEAU_EAU_BRUT", "NIVEAU_EAU"}
    voisins = {r for paire in rappels() if paire & {"+5V", "+6V", "+12V_RESERVE"} for r in paire}
    assert not {r for r, _ in AFFECTATION_ESP32.values()} & (hautes | voisins)


def test_l_extenseur_supporte_le_capteur_d_eau_en_5_volts_et_lit_celui_en_3_3_volts():
    v5, v33 = energie.tension_5v(), energie.tension_3v3()
    assert capteurs.niveau_eau_lu(v5.maxi).maxi <= EXTENSEUR_MAX_V
    assert capteurs.niveau_eau_lu(v33.mini).mini >= EXTENSEUR_ETAT_HAUT * v33.mini


def test_un_capteur_d_eau_debranche_se_lit_comme_un_bidon_vide():
    assert frozenset({"NIVEAU_EAU", "GND"}) in rappels()


CONTACTS = {"J17": "FIN_BASCULE", "J22": "BOUTON", "J23": "CONTACT_RESERVE_1", "J24": "CONTACT_RESERVE_2"}


@pytest.mark.parametrize("reference, signal", CONTACTS.items())
def test_un_contact_ferme_se_lit_zero_et_un_fil_coupe_se_lit_ouvert(reference, signal):
    fil, masse = (b.reseau for b in composant(reference).broches)
    assert masse == "GND"
    assert frozenset({"+3V3", fil}) in rappels()
    assert frozenset({fil, signal}) in rappels()
    affectes = [r for r, _ in [*AFFECTATION_ESP32.values(), *AFFECTATION_EXTENSION.values()]]
    assert signal in affectes


# --- Horloge --------------------------------------------------------------------------------

def test_l_horloge_garde_l_heure_par_sa_pile_seule():
    u, pile = composant("U16"), composant("BT2")
    assert u.broche("VBAT").reseau == pile.broche("+").reseau
    assert pile.broche("−").reseau == "GND"
    # Rien d’autre ne vide la pile, ni ne la recharge : elle n’est pas rechargeable.
    assert {r for r, _ in reseaux()[pile.broche("+").reseau]} == {"U16", "BT2", "C131"}
    assert capteurs.duree_de_la_pile_ans() > 5


def test_l_horloge_derive_de_moins_de_deux_minutes_par_an():
    assert capteurs.derive_s_par_an() < 120


def test_l_horloge_se_lit_en_i2c_sans_conflit_d_adresse():
    u = composant("U16")
    assert (u.broche("SDA").reseau, u.broche("SCL").reseau) == ("SDA", "SCL")
    adresses = list(capteurs.ADRESSES_I2C.values())
    assert len(adresses) == len(set(adresses)) == 3


# --- Voyant et bouton ----------------------------------------------------------------------------

def test_le_voyant_est_eteint_sans_programme_et_a_une_couleur_par_fil():
    j = composant("J21")
    assert [b.nom for b in j.broches] == ["5 V", "ROUGE", "VERT", "BLEU"]
    assert j.broche("5 V").reseau == "+5V"
    for couleur in ("ROUGE", "VERT", "BLEU"):
        commande = f"VOYANT_{couleur}"
        assert commande in {r for r, _ in AFFECTATION_EXTENSION.values()}
        assert frozenset({commande, "GND"}) in rappels()
        assert j.broche(couleur).reseau == f"{commande}_FIL"


def test_chaque_couleur_se_voit_sans_depasser_ce_qu_une_led_supporte():
    for tension_led in (1.8, 3.4):  # rouge au plus bas, bleu au plus haut
        assert 0.002 < capteurs.courant_du_voyant(tension_led).mini
        assert capteurs.courant_du_voyant(tension_led).maxi < 0.010


# --- Consommation ------------------------------------------------------------------------------------

def test_chaque_tension_suffit_quand_tout_consomme_en_meme_temps():
    for rail, disponible in energie.COURANTS_MAX_A.items():
        assert 0 < capteurs.courant_total(rail) < disponible


def test_la_consommation_tient_dans_la_pointe_comptee_par_le_bilan():
    assert capteurs.courant_total("5 V") * energie.tension_5v().nominal <= energie.PUISSANCE_CARTE_POINTE_W


def test_le_regulateur_3_3_volts_ne_surchauffe_pas():
    assert capteurs.temperature_regulateur_3v3(40, energie.COURANTS_MAX_A["3,3 V"]) < 125


def test_les_pistes_les_plus_fines_portent_le_courant_annonce_en_5_volts():
    pistes, traversees = pcb.pistes_du_routeur()
    courant = energie.COURANTS_MAX_A["5 V"]
    for reseau in ("5V_SW", "+5V"):
        assert min(p.largeur for p in pistes if p.reseau == reseau) >= courants.largeur_min(courant)
    assert min(courants.courant_d_une_traversee(t.percage) for t in traversees if t.reseau == "+5V") >= courant


def test_chaque_connecteur_de_capteur_est_dans_la_consommation():
    references = {r for p in capteurs.CONSOMMATIONS for r in p.connecteurs}
    assert {f"J{n}" for n in range(15, 26)} - references == set()
