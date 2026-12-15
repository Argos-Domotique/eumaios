"""Ce que la carte garantit aux moteurs, au pire cas, et leur coupure par le circuit."""
import json

import pytest

import energie
import moteurs
from carte import AFFECTATION_ESP32, AFFECTATION_EXTENSION, COMPOSANTS, CONNECTEURS, composant, reseaux
from generer import DEPOT

ENTREE_ESP32_MAX_V = 3.3
PLAFOND_A = 3.0  # ticket #10
SORTIES_MOTEUR = ("DOSEUR", "RESERVE")

# Ce que chaque moteur demande, d’après les fiches citées par composants.json :
# tension admise et courant au plus. Le courant des moteurs à courant continu
# est celui que la carte laisse passer, pas leur courant bloqué.
BESOINS = {
    "Pololu 4756": (10, 12, 2),
    "37Y3530-131": (10, 12, 2),
    "DSS-M15S-FB": (4.8, 7.2, 1.8),
    "SER0030": (5, 7.4, 3),
    "17HM15-0904S": (8.2, 35, 0.9),  # entrée du pilote enfiché, A4988 ou DRV8825 ; courant par phase
    "KY003HMS (A3141)": (4.5, 5.5, 0.01),
}


@pytest.fixture(scope="module")
def achats():
    return json.loads((DEPOT / "composants/composants.json").read_text("utf-8"))["composants"]


# --- Limite de courant -------------------------------------------------------------

@pytest.mark.parametrize("sortie", SORTIES_MOTEUR)
def test_le_circuit_empeche_le_moteur_de_depasser_3_amperes(sortie):
    """Programme bloqué à fond : même toutes les tolérances dans le mauvais sens."""
    assert moteurs.limite_de_courant(sortie, consigne=1).maxi < PLAFOND_A
    assert moteurs.limite_de_courant(sortie, consigne=1).maxi <= energie.COURANT_DOSEUR_MAX_A


@pytest.mark.parametrize("sortie", SORTIES_MOTEUR)
def test_le_programme_regle_la_limite_a_2_amperes(sortie):
    assert moteurs.limite_de_courant(sortie, consigne=1).nominal > 2.2
    consigne = moteurs.consigne_pour(sortie, 2.0)
    assert 0.5 < consigne < 1
    assert moteurs.limite_de_courant(sortie, consigne).nominal == pytest.approx(2.0)
    reglage = next(g for g, (r, _) in AFFECTATION_ESP32.items() if r == f"{sortie}_LIMITE")
    assert composant("U1").broche(reglage).reseau == f"{sortie}_LIMITE"


@pytest.mark.parametrize("sortie", SORTIES_MOTEUR)
def test_sans_programme_le_moteur_freine_et_la_limite_tombe(sortie):
    """ESP32-S3 éteint ou qui redémarre : ses broches flottent, les rappels décident."""
    rappels = {frozenset(b.reseau for b in c.broches) for c in COMPOSANTS if c.forme == "R"}
    for commande in ("MARCHE", "LIMITE", "AVANT", "ARRIERE"):
        assert frozenset({f"{sortie}_{commande}", "GND"}) in rappels
    assert moteurs.commande_du_pont(marche=0, avant=1, arriere=0) == (1, 1)  # frein
    assert moteurs.limite_de_courant(sortie, consigne=0).maxi < 0.1


def test_le_pont_tourne_dans_les_deux_sens():
    assert moteurs.commande_du_pont(marche=1, avant=1, arriere=0) == (1, 0)
    assert moteurs.commande_du_pont(marche=1, avant=0, arriere=1) == (0, 1)


@pytest.mark.parametrize("sortie, pilote, portes", [("DOSEUR", "U7", "U8"), ("RESERVE", "U10", "U11")])
def test_la_commande_du_pont_est_cablee_comme_elle_est_calculee(sortie, pilote, portes):
    p = composant(portes)
    assert (p.broche("1A").reseau, p.broche("1B").reseau) == (f"{sortie}_MARCHE", f"{sortie}_ARRIERE")
    assert (p.broche("2A").reseau, p.broche("2B").reseau) == (f"{sortie}_MARCHE", f"{sortie}_AVANT")
    assert p.broche("1Y").reseau == composant(pilote).broche("IN1").reseau
    assert p.broche("2Y").reseau == composant(pilote).broche("IN2").reseau
    # Deux inversions : la limite suit la consigne, au niveau du 3,3 V de la carte.
    assert p.broche("3Y").reseau == p.broche("4A").reseau == p.broche("4B").reseau


def test_la_sortie_de_reserve_est_identique_a_celle_du_doseur():
    def description(sortie):
        bloc = {"DOSEUR": "Moteur du doseur", "RESERVE": "Moteur de réserve"}[sortie]
        return [(c.valeur, c.article, [(b.nom, (b.reseau or "").replace(f"{sortie}_", "X_")
                                        if b.reseau != "DOSEUR_EN_PLACE" else b.reseau) for b in c.broches])
                for c in COMPOSANTS if c.bloc == bloc]
    assert description("DOSEUR") == description("RESERVE")


# --- Ce que lit l’ESP32-S3 -------------------------------------------------------------

def test_aucun_signal_des_moteurs_ne_depasse_3_3_volts_a_l_esp32():
    mesures = moteurs.signaux_lus()
    attendus = {f"{s}_{n}" for s in SORTIES_MOTEUR for n in ("COURANT", "ENCODEUR_A", "ENCODEUR_B")}
    assert set(mesures) == attendus | {"RETOUR_BEC", "RETOUR_BASCULE"}
    for reseau, maxi in mesures.items():
        # Une puce alimentée par le 3,3 V de la carte en suit la tolérance, comme l’ESP32-S3.
        limite = energie.tension_3v3().maxi if "ENCODEUR" in reseau else ENTREE_ESP32_MAX_V
        assert maxi <= limite, reseau


def test_les_signaux_en_5_volts_n_arrivent_jamais_a_l_esp32():
    """Encodeurs : une puce entre les deux. Contact et capteur à effet Hall : l’extenseur, qui admet 5,5 V."""
    sur_5v = {b.reseau for c in COMPOSANTS if c.forme == "R" and "+5V" in {b.reseau for b in c.broches}
              for b in c.broches} - {"+5V"}
    assert {"DOSEUR_ENCODEUR_A_5V", "RESERVE_ENCODEUR_B_5V", "EFFET_HALL", "CONTACT_ALIM"} <= sur_5v
    esp32 = {b.reseau for b in composant("U1").broches}
    assert not esp32 & (sur_5v | {"DOSEUR_EN_PLACE"})


def test_les_mesures_analogiques_des_moteurs_sont_sur_l_adc1():
    for reseau in ("DOSEUR_COURANT", "RESERVE_COURANT", "RETOUR_BEC", "RETOUR_BASCULE"):
        gpio = next(g for g, (r, _) in AFFECTATION_ESP32.items() if r == reseau)
        assert 1 <= int(gpio.removeprefix("GPIO")) <= 10


def test_les_broches_de_l_extenseur_sont_affectees_une_fois_chacune():
    u = composant("U13")
    for broche, (reseau, _) in AFFECTATION_EXTENSION.items():
        assert u.broche(broche).reseau == reseau
    signaux = [r for r, _ in [*AFFECTATION_EXTENSION.values(), *AFFECTATION_ESP32.values()]]
    assert len(signaux) == len(set(signaux))


# --- Doseur retiré ------------------------------------------------------------------------

ALIMENTATIONS_DES_MOTEURS = ("DOSEUR_M1", "DOSEUR_M2", "RESERVE_M1", "RESERVE_M2", "+6V", "+12V_RESERVE", "V_MOTEURS")


@pytest.mark.parametrize("alimentation", ALIMENTATIONS_DES_MOTEURS)
@pytest.mark.parametrize("source", ["V_SECTEUR", "V_BATTERIE"])
def test_tous_les_moteurs_passent_par_le_meme_interrupteur(source, alimentation):
    """Q8 est le seul chemin vers les moteurs, réserve et pas à pas compris."""
    chemin = energie.reseaux_traverses(source, alimentation)
    assert "V_MOTEURS" in chemin
    if alimentation != "V_MOTEURS":
        assert energie.reseaux_traverses(source, alimentation, sans=("V_MOTEURS",)) == []
    entrees = [c.reference for c in COMPOSANTS if c.valeur == "AO4407A"
               and "V_MOTEURS" in {b.reseau for b in c.broches}]
    assert entrees == ["Q8"]


def test_chaque_connecteur_de_moteur_est_dans_la_liste_des_alimentations_coupees():
    for c in CONNECTEURS:
        if c.get("moteur"):
            reseaux_du_connecteur = {b.reseau for b in composant(c["alimente_par"]).broches}
            assert reseaux_du_connecteur & set(ALIMENTATIONS_DES_MOTEURS), c["reference"]


def test_contact_ouvert_ou_debranche_l_alimentation_des_moteurs_est_coupee():
    for tension in (10.0, 19.76):
        assert moteurs.grille_de_l_interrupteur(tension, contact_ferme=False) == 0
        ferme = moteurs.grille_de_l_interrupteur(tension, contact_ferme=True)
        assert 6 < ferme < 25  # AO4407A : passant dès 6 V, 25 V au plus
    # Le fil du contact qui touche la masse coupe aussi.
    assert moteurs.tension_du_contact(contact_ferme=False) == 0
    assert "GND" not in {b.reseau for b in composant("J4").broches}


def test_la_coupure_ne_passe_pas_par_le_programme():
    voisins = reseaux()
    commande = {b.reseau for r in ("Q7", "Q8") for b in composant(r).broches}
    for reseau in commande - {"GND", "V_MODULE", "V_MOTEURS"}:
        assert "U1" not in {r for r, _ in voisins[reseau]}, reseau
    # Le pilote du doseur s’endort aussi, sans attendre que l’alimentation tombe.
    for pilote in ("U7", "U10"):
        assert composant(pilote).broche("nSLEEP").reseau == "DOSEUR_EN_PLACE"


def test_l_extenseur_lit_le_contact_sans_pouvoir_le_fausser():
    """Une sortie de l’extenseur réglée par erreur à 1 ne doit pas refermer la coupure."""
    assert composant("U13").broche(
        next(b for b, (r, _) in AFFECTATION_EXTENSION.items() if r == "LECTURE_CONTACT")).reseau == "LECTURE_CONTACT"
    assert moteurs.contact_force_par_l_extenseur() < moteurs.SEUIL_MINI_2N7002_V
    assert moteurs.contact_lu(ferme=True) > 0.7 * energie.tension_3v3().maxi


def test_contact_ferme_le_signal_suffit_et_reste_admis():
    v = moteurs.tension_du_contact(contact_ferme=True)
    assert 3.5 < v < 5.5


def test_les_moteurs_sont_coupes_en_moins_d_un_dixieme_de_seconde():
    assert moteurs.duree_de_coupure_s() < 0.1


def test_refermer_le_contact_ne_fait_pas_tomber_la_carte():
    assert moteurs.appel_a_la_fermeture_A() < 4


def test_un_cavalier_remplace_le_contact():
    def paire(reference):
        return {b.reseau for b in composant(reference).broches}
    assert paire("JP2") == paire("J4") == {"CONTACT_ALIM", "DOSEUR_EN_PLACE"}


def test_un_moteur_freine_n_abime_pas_ce_qui_partage_son_alimentation():
    """Freiné, un moteur renvoie du courant : D7 l’écrête sous la limite de la puce la plus fragile."""
    assert composant("D7").broche("K").reseau == "V_MOTEURS"
    assert moteurs.pointe_au_freinage_V() < 30


# --- Connecteurs -----------------------------------------------------------------------------

def test_chaque_moteur_et_chaque_repli_a_un_connecteur_a_la_bonne_tension_et_au_bon_courant(achats):
    pieces = {p["reference"] for a in achats if a["groupe"] == "Moteurs" for p in [a, *a["remplacants"]]}
    assert pieces == set(BESOINS)
    for piece, (mini, maxi, courant) in BESOINS.items():
        branchements = [c for c in CONNECTEURS if piece in c.get("pieces", ())]
        assert branchements, piece
        for c in branchements:
            a = moteurs.alimentation(c["reference"])
            assert mini <= a.mini_V and a.maxi_V <= maxi, (piece, c["reference"])
            assert a.courant_A >= courant, (piece, c["reference"])


def test_le_bec_et_la_bascule_ont_chacun_leur_connecteur(achats):
    """Le même servomoteur sert aux deux : il faut deux sorties."""
    assert [c["reference"] for c in CONNECTEURS if "DSS-M15S-FB" in c.get("pieces", ())] == ["J7", "J8"]
    for reference, retour in (("J7", "RETOUR_BEC"), ("J8", "RETOUR_BASCULE")):
        assert [b.nom for b in composant(reference).broches] == ["0 V", "6 V", "SIGNAL", "RETOUR"]
        assert composant(reference).broche("RETOUR").reseau == f"{retour}_BRUT"


def test_la_reserve_a_ses_trois_sorties():
    references = {c["reference"] for c in CONNECTEURS if c.get("reserve") and c.get("moteur")}
    assert references == {"J6", "J9", "J14"}
    assert composant("J14").broche("12 V").reseau == "+12V_RESERVE"


def test_la_sortie_12_volts_est_eteinte_sans_programme():
    v = moteurs.tension_12v()
    assert 11.4 <= v.mini and v.maxi <= 12.6
    commande = composant("U14").broche("EN").reseau
    assert commande == AFFECTATION_EXTENSION["P04"][0]
    rappel = next(c for c in COMPOSANTS if {b.reseau for b in c.broches} == {commande, "GND"})
    # Son courant interne de 1,4 µA ne doit pas la réveiller (seuil au plus bas : 1,1 V).
    assert energie.ohms(rappel.valeur) * 5e-6 < 1.0


def test_le_support_du_pas_a_pas_suit_le_brochage_des_pilotes_du_commerce():
    """A4988 et DRV8825, vus de dessus : deux rangées de 8."""
    assert [b.nom for b in composant("J10").broches] == ["EN", "MS1", "MS2", "MS3", "RESET", "SLEEP", "STEP", "DIR"]
    assert [b.nom for b in composant("J11").broches] == ["VMOT", "GND", "2B", "2A", "1A", "1B", "VDD", "GND bis"]
    assert composant("J11").broche("VMOT").reseau == "V_MOTEURS"
    # Coupé tant que le programme ne le demande pas : EN est actif à 0.
    assert {"PAS_ARRET", "+3V3"} in [{b.reseau for b in c.broches} for c in COMPOSANTS if c.forme == "R"]
    # Chaque bobine du moteur va à un même pont du pilote.
    j12 = composant("J12")
    assert [j12.broche(n).reseau for n in ("A+", "A−", "B+", "B−")] == ["PAS_1A", "PAS_1B", "PAS_2A", "PAS_2B"]


def test_les_connecteurs_se_branchent_sans_soudure():
    for c in CONNECTEURS:
        assert composant(c["reference"]).article, c["reference"]
        assert c["sens"] and c["branche"], c["reference"]
