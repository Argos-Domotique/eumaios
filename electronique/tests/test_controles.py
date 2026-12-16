"""Les contrôles au multimètre : un ordre sûr, des valeurs tirées de la source,
des points accessibles et nommés sur la carte."""

import json
import re

import pytest

import carte
import controles
import energie
import generer
import implantation
import moteurs
import pcb

PAGE = generer.DEPOT / "docs" / "distributeur" / "cartes-electroniques.mdx"
COMPOSANT = generer.DEPOT / "docs-site" / "src" / "components" / "ControlesCarte.tsx"
PUBLIE = json.loads((generer.LIVRABLES / generer.NOM_DONNEES).read_text("utf-8"))["controles"]
PHASES = ("sans-batterie", "charge", "batterie", "moteurs")


def _controles() -> dict[str, controles.Controle]:
    return {c.cle: c for phase in controles.phases() for c in phase.controles}


# --- L’ordre --------------------------------------------------------------------------

def test_l_ordre_est_sur():
    assert tuple(p.cle for p in controles.phases()) == PHASES
    assert [p["cle"] for p in PUBLIE["phases"]] == list(PHASES)
    cles = list(_controles())
    # Un court-circuit se cherche carte éteinte, la coupure basse et la charge avant la batterie,
    # la coupure des moteurs avant de les brancher.
    assert cles[0] == "court-circuit"
    for avant, apres in (("bloc", "5v"), ("sans-cavalier", "branchement"), ("coupure", "branchement"),
                         ("vrai-contact-ouvert", "moteurs-branches"), ("pont", "moteurs-branches")):
        assert cles.index(avant) < cles.index(apres), (avant, apres)


def test_batterie_et_moteurs_ne_se_branchent_qu_a_leur_tour():
    gestes = {p.cle: " ".join(g for c in p.controles for g in c.gestes) for p in controles.phases()}
    for cle in ("sans-batterie", "charge"):
        assert "fusible" not in gestes[cle] and "sur J5" not in gestes[cle], cle
    assert "sur J5" not in gestes["batterie"] and "fusible de 5 A en dernier" in gestes["batterie"]
    assert "Branchez le moteur du doseur sur J5" in gestes["moteurs"]


def test_chaque_controle_dit_ou_mesurer_quoi_attendre_et_quoi_faire():
    for c in _controles().values():
        assert bool(c.rouge and c.noir) != bool(c.hors_carte), c.cle
        assert {*c.rouge, *filter(None, [c.noir])} <= set(controles.POINTS), c.cle
        assert c.attendu.mini is not None or c.attendu.maxi is not None, c.cle
        assert c.attendu.unite in c.attendu.texte and len(c.si_faux) > 30, c.cle
    utilises = {p for c in _controles().values() for p in (*c.rouge, c.noir) if p}
    assert utilises == set(controles.POINTS)


# --- Les valeurs --------------------------------------------------------------------------

@pytest.mark.parametrize("cle, plage", [
    ("5v", energie.tension_5v), ("3v3", energie.tension_3v3), ("6v", energie.tension_6v),
    ("sans-cavalier", lambda: energie.tension_de_charge(False)),
    ("avec-cavalier", lambda: energie.tension_de_charge(True)),
    ("coupure", energie.seuil_de_coupure), ("remise", energie.seuil_de_remise),
])
def test_une_carte_juste_passe_toujours(cle, plage):
    """Les bornes publiées contiennent le pire cas, à un dixième de volt près."""
    a, p = _controles()[cle].attendu, plage()
    assert p.mini - 0.1 < a.mini <= p.mini and p.maxi <= a.maxi < p.maxi + 0.1
    assert a.nominal == pytest.approx(p.nominal, abs=0.05)


@pytest.mark.parametrize("resistance, valeur, cle", [
    ("R10", "220k", "sans-cavalier"), ("R14", "470k", "avec-cavalier"), ("R20", "560k", "coupure"),
    ("R29", "120k", "6v"), ("R31", "120k", "5v"),
])
def test_changer_une_piece_de_la_source_change_la_valeur_attendue(monkeypatch, resistance, valeur, cle):
    avant = _controles()[cle].attendu
    vraie = energie._resistance
    monkeypatch.setattr(energie, "_resistance",
                        lambda r: (energie.ohms(valeur), 0.01) if r == resistance else vraie(r))
    assert _controles()[cle].attendu != avant


def test_le_fichier_publie_est_celui_de_la_source():
    assert PUBLIE == json.loads(json.dumps(controles.description()))


def test_la_page_ne_recopie_aucune_valeur():
    page = PAGE.read_text("utf-8")
    section = page[page.index("## Avant de brancher la batterie"):page.index("## Les articles soudés")]
    for texte in (section, COMPOSANT.read_text("utf-8")):
        assert not re.search(r"\d\s*(V|Ω|A)\b", texte)


def test_moteurs_coupes_il_ne_reste_que_la_fuite_de_l_interrupteur():
    fuite_A = 5e-6  # AO4407A, au plus, à 55 °C
    assert fuite_A * energie._resistance("R38")[0] < controles.MOTEURS_COUPES_MAX_V / 2
    assert controles.attente_s() >= moteurs.duree_de_coupure_s()


def test_sans_programme_le_pont_freine():
    assert moteurs.commande_du_pont(0, 0, 0) == (1, 1)


def test_aucune_resistance_ne_ressemble_a_un_court_circuit():
    mesures = {controles.POINTS[p].reseau for p in _controles()["court-circuit"].rouge}
    for c in carte.COMPOSANTS:
        reseaux = {b.reseau for b in c.broches}
        if c.forme == "R" and c.article and "GND" in reseaux and reseaux & mesures:
            assert energie.ohms(c.valeur) > 10 * controles.COURT_CIRCUIT_OHM, c.reference


def test_la_resistance_remplace_bien_la_batterie():
    une, deux = controles.RESISTANCE_OHM, controles.RESISTANCE_OHM / 2
    assert controles.resistance_prise_pour_une_batterie(une)
    assert not controles.resistance_prise_pour_une_batterie(1000), "trop peu de courant : « pas de batterie »"
    assert not controles.resistance_prise_pour_une_batterie(deux), "la charge lente n’y suffirait pas"
    assert controles.charge_maintenue_avec_cavalier(deux) and not controles.charge_maintenue_avec_cavalier(une)
    puissance = energie.tension_de_charge(True).maxi ** 2 / (une * (1 - controles.RESISTANCE_ECART))
    assert puissance < controles.RESISTANCE_W / 2


# --- Ce que les contrôles couvrent ----------------------------------------------------------

def test_le_cavalier_la_coupure_basse_et_le_contact_sont_controles():
    c = _controles()
    assert c["sans-cavalier"].attendu.maxi < c["avec-cavalier"].attendu.mini
    assert "JP1" in " ".join(c["sans-cavalier"].gestes) and "JP1" in " ".join(c["avec-cavalier"].gestes)
    assert "LiFePO4" in c["avec-cavalier"].titre
    assert {c[k].rouge for k in ("coupure", "remise")} == {("F",)}
    for ferme, ouvert in (("contact-ferme", "contact-rouvert"), ("vrai-contact", "vrai-contact-ouvert")):
        assert c[ferme].rouge == c[ouvert].rouge == ("E",)
        assert c[ouvert].attendu.maxi < 1 < c[ferme].attendu.mini


# --- Les points -------------------------------------------------------------------------------

def test_chaque_point_est_sur_le_reseau_voulu():
    assert {lettre: p.reseau for lettre, p in controles.POINTS.items()} == {
        "A": "GND", "B": "+5V", "C": "+3V3", "D": "+6V", "E": "V_MOTEURS", "F": "BORNE_BATTERIE", "G": "GND",
        "H": "DOSEUR_M1", "I": "DOSEUR_M2"}


def test_chaque_point_est_nomme_sur_la_carte():
    textes = [t for t in implantation.textes() if t.couche == "F.SilkS"]
    for lettre, p in controles.POINTS.items():
        x, y = p.place
        assert any(t.texte == p.imprime and abs(t.x - x) <= 7 and abs(t.y - y) <= 7 for t in textes), lettre
        assert any(p.reference in t.texte.split() for t in textes), lettre


def test_chaque_point_est_accessible():
    """Une borne ou une broche traversante, jamais sous l’ESP32-S3 ni sous une autre pièce."""
    x0, x1, y0, y1 = implantation.DEVKITC_1["emprise_mm"]
    for lettre, p in controles.POINTS.items():
        x, y = p.place
        assert p.reference[0] == "J", lettre
        assert not (x0 <= x <= x1 and y0 <= y <= y1), lettre
        for autre in implantation.PIECES:
            ax0, ax1, ay0, ay1 = pcb.emprise(autre)
            assert autre.reference == p.reference or not (ax0 < x < ax1 and ay0 < y < ay1), (lettre, autre.reference)


# --- La page ------------------------------------------------------------------------------------

def test_la_page_montre_l_image_puis_les_phases_dans_l_ordre():
    page = PAGE.read_text("utf-8")
    section = page[page.index("## Avant de brancher la batterie"):page.index("## Les articles soudés")]
    assert "jamais été essayée" in section
    places = [section.index(balise) for balise in ("<PointsDeMesure />", *(f'cle="{p}"' for p in PHASES))]
    assert places == sorted(places)
    composant = COMPOSANT.read_text("utf-8")
    for champ in ("carte-dessus.svg", "attendu.texte", "si_faux", "hors_carte", "materiel"):
        assert champ in composant, champ
