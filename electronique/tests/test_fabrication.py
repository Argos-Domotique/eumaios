import csv
import io
import json
import zipfile
from dataclasses import replace

import pytest

import carte
import courants
import dissipation
import fabrication
import generer
import implantation
import pcb
import trace_puissance
from catalogue import ARTICLES, DATE_RELEVE
from implantation import HAUTEUR, LARGEUR, PIECES, VIS, piece

PAGE = generer.DEPOT / "docs" / "distributeur" / "cartes-electroniques.mdx"
COMPOSANT_PAGE = generer.DEPOT / "docs-site" / "src" / "components" / "FichiersCarte.tsx"


@pytest.fixture(scope="module")
def donnees():
    return json.loads((fabrication.DOSSIER / fabrication.NOM_JSON).read_text("utf-8"))


@pytest.fixture(scope="module")
def archive():
    with zipfile.ZipFile(fabrication.DOSSIER / fabrication.GERBERS) as z:
        return {nom: z.read(nom).decode("utf-8") for nom in z.namelist()}


def _lire(nom: str) -> list[dict]:
    return list(csv.DictReader(io.StringIO((fabrication.DOSSIER / nom).read_text("utf-8"))))


# --- La carte ---------------------------------------------------------------------------

def test_la_carte_tient_dans_120_par_100_avec_quatre_trous_m3():
    assert LARGEUR <= 120 and HAUTEUR <= 100
    assert len(VIS) == 4
    texte = (generer.ICI / "eumaios.kicad_pcb").read_text("utf-8")
    assert texte.count("(drill 3.2)") == 4


def test_toutes_les_pieces_sont_dessus_et_dans_la_carte():
    texte = (generer.ICI / "eumaios.kicad_pcb").read_text("utf-8")
    empreintes = [e for e in texte.split('\n\t(footprint "')[1:]]
    assert len(empreintes) == len(PIECES) + len(VIS)
    assert all('(layer "F.Cu")' in e[:200] for e in empreintes)
    for p in PIECES:
        x0, x1, y0, y1 = pcb.emprise(p)
        assert 0 <= x0 and y0 >= 0 and y1 <= HAUTEUR, p.reference
        # Le corps de la prise du bloc affleure ; seul son contour de garde dépasse.
        assert x1 <= LARGEUR + (0.3 if p.reference == "J1" else 0), p.reference


def test_aucune_piece_n_en_recouvre_une_autre_ni_un_trou_de_vis():
    emprises = [(p.reference, pcb.emprise(p)) for p in PIECES]
    emprises += [(f"vis {x} {y}", (x - 3, x + 3, y - 3, y + 3)) for x, y in VIS]
    for i, (a, (ax0, ax1, ay0, ay1)) in enumerate(emprises):
        for b, (bx0, bx1, by0, by1) in emprises[i + 1:]:
            assert ax1 <= bx0 + .01 or bx1 <= ax0 + .01 or ay1 <= by0 + .01 or by1 <= ay0 + .01, (a, b)


# --- Les connecteurs --------------------------------------------------------------------

def test_chaque_connecteur_a_brancher_est_sur_un_bord():
    """Restent à l’intérieur : les cavaliers, la pile et le pilote pas à pas, qui n’ont pas de fil."""
    interieurs = {"JP1", "JP2", "BT2", "J10", "J11"}
    assert set(implantation.SUR_UN_BORD) == {c["reference"] for c in carte.CONNECTEURS} - interieurs
    for ref in implantation.SUR_UN_BORD:
        x0, x1, y0, y1 = pcb.emprise(piece(ref))
        assert min(x0, y0, LARGEUR - x1, HAUTEUR - y1) <= 3, ref


def test_le_nom_et_le_sens_de_chaque_connecteur_sont_imprimes_a_cote():
    textes = [t for t in implantation.textes() if t.couche == "F.SilkS"]

    def a_cote(t, x, y, distance):
        return abs(t.x - x) <= distance and abs(t.y - y) <= distance
    for c in carte.CONNECTEURS:
        x0, x1, y0, y1 = pcb.emprise(piece(c["reference"]))
        noms = [t for t in textes if c["reference"] in t.texte.split()]
        assert noms, c["reference"]
        assert any(x0 - 3 <= t.x <= x1 + 3 and y0 - 3 <= t.y <= y1 + 3 for t in noms), c["reference"]
    for ref in implantation.BORNES_IMPRIMEES:
        for b in piece(ref).composant.broches:
            nom = b.nom.replace("−", "-").replace(" V", "V").replace(",", ".")
            x, y = pcb.broche_en(ref, b.numero)
            voisins = [t for t in textes if a_cote(t, x, y, 7) and (abs(t.x - x) < .1 or abs(t.y - y) < .1)]
            assert nom in {t.texte for t in voisins}, (ref, nom)
    # Les autres n’ont pas de sens, un seul sens possible, ou le disent autrement.
    seul_sens = {"J18", "J25"}
    valent = {c["reference"] for c in carte.CONNECTEURS if "se valent" in c["sens"]}
    autrement = {"J1": "+ AU CENTRE", "BT2": "+", "J10": "EN", "JP1": "JP1 LiFePO4", "JP2": "JP2 ESSAI"}
    assert set(autrement.values()) <= {t.texte for t in textes}
    assert ({c["reference"] for c in carte.CONNECTEURS}
            == set(implantation.BORNES_IMPRIMEES) | seul_sens | valent | set(autrement))


def test_la_carte_dit_elle_meme_qu_elle_n_a_jamais_ete_essayee():
    assert any(implantation.AVERTISSEMENT_IMPRIME in t.texte for t in implantation.textes())


def test_la_devkitc_1_s_enfiche_sur_ses_deux_barrettes():
    """Deux rangées de 22 broches au pas de 2,54 mm, à 22,86 mm l’une de l’autre, chacune à son réseau."""
    module = carte.composant("U1")
    for barrette, rangee in (("P1", "J1"), ("P2", "J3")):
        points = [pcb.broche_en(barrette, str(n)) for n in range(1, 23)]
        assert {round(a[0] - b[0], 3) for a, b in zip(points, points[1:])} == {2.54}
        for n in range(1, 23):
            attendu = next(b.reseau for b in module.broches if b.numero == f"{rangee}-{n}")
            assert piece(barrette).composant.broches[n - 1].reseau == attendu, (barrette, n)
    haut, bas = pcb.broche_en("P1", "1"), pcb.broche_en("P2", "1")
    assert haut[0] == bas[0] and haut[1] - bas[1] == pytest.approx(22.86)


def test_les_prises_usb_restent_accessibles_carte_vissee(donnees):
    esp32 = donnees["esp32"]
    x0 = esp32["emprise_mm"][0]
    assert esp32["usb"]["bord"] == "gauche" and 0 <= x0 <= 3
    # Rien de plus haut que le dessous du module entre les prises et le bord, vis comprises.
    bas, haut = esp32["usb"]["y_mm"]
    assert all(not bas < y < haut for x, y in VIS if x < LARGEUR / 2)
    for p in PIECES:
        ex0, _, ey0, ey1 = pcb.emprise(p)
        if ex0 < 8 and ey1 > bas and ey0 < haut and p.reference not in ("P1", "P2"):
            assert p.boitier.hauteur < esp32["usb"]["z_mm"][0], p.reference


def test_rien_de_haut_sous_la_devkitc_1(donnees):
    x0, x1, y0, y1 = donnees["esp32"]["emprise_mm"]
    for p in PIECES:
        a0, a1, b0, b1 = pcb.emprise(p)
        if p.reference not in ("P1", "P2") and a1 > x0 and a0 < x1 and b1 > y0 and b0 < y1:
            assert p.boitier.hauteur <= 8, p.reference


# --- Le cuivre --------------------------------------------------------------------------

def test_la_largeur_suit_la_regle_ipc_2221():
    assert courants.largeur_min(5) == pytest.approx(1.82, abs=.02)
    assert courants.largeur_min(3) == pytest.approx(0.90, abs=.02)


def test_les_pistes_portent_les_courants_au_pire_cas():
    assert trace_puissance.defauts() == []


def test_une_piste_trop_etroite_serait_vue():
    pistes, traversees = pcb.pistes_du_routeur()
    fines = [replace(p, largeur=.25) for p in pistes]
    vus = {d.split()[0] for d in trace_puissance.defauts(fines, traversees)}
    assert {"V_SECTEUR", "V_BATTERIE", "BORNE_BATTERIE", "V_MODULE", "V_MOTEURS", "DOSEUR_M1", "DOSEUR_M2",
            "+6V"} <= vus


@pytest.mark.parametrize("puce, resistance", courants.MESURES)
def test_les_fils_de_mesure_du_courant_partent_de_la_resistance(puce, resistance):
    """Pris sur la piste de puissance, ils ajouteraient sa chute au courant lu."""
    assert trace_puissance.fil_de_mesure_seul(puce, resistance)


# --- La chaleur -------------------------------------------------------------------------

@pytest.mark.parametrize("e", dissipation.echauffements(), ids=lambda e: "-".join(e.references) + " " + e.cas)
def test_aucune_piece_ne_depasse_sa_temperature(e):
    assert e.temperature_C <= e.maximum_C - dissipation.MARGE_C


def test_chaque_puce_de_puissance_a_son_calcul():
    calculees = {r for e in dissipation.echauffements() for r in e.references}
    puissance = {"BQ24650", "LMR33630", "TPS62933", "AP2112K-3.3", "DRV8701P", "AO4407A", "AO4882", "SK56B"}
    for p in PIECES:
        if p.article in puissance:
            # Ces diodes ne conduisent qu’un instant : inversion, coupure d’un moteur.
            assert p.reference in calculees or p.reference in {"D1", "D5", "D7", "D8"}, p.reference


# --- Les fichiers du fabricant ----------------------------------------------------------

def test_l_archive_contient_les_couches_et_les_percages(archive):
    noms = " ".join(archive)
    for couche in ("F_Cu", "B_Cu", "F_Mask", "B_Mask", "F_Paste", "F_Silkscreen", "B_Silkscreen", "Edge_Cuts"):
        assert couche in noms, couche
    assert sum(n.endswith(".drl") for n in archive) == 2
    non_metallises = next(t for n, t in archive.items() if "NPTH" in n)
    assert "T1C3.200" in non_metallises


def test_l_archive_est_celle_de_ce_trace(archive):
    """Sans KiCad : le nombre de trous. La CI compare l’archive entière."""
    metallises = next(t for n, t in archive.items() if "NPTH" not in n and n.endswith(".drl"))
    trous = sum(ligne.startswith("X") for ligne in metallises.splitlines())
    _, traversees = pcb.pistes_du_routeur()
    assert trous >= len(traversees) + sum(c.article is not None for c in carte.COMPOSANTS if c.reference[0] == "J")
    assert not any("2026-12" in t for t in archive.values()), "une date rendrait l’archive différente à chaque export"


def test_les_deux_listes_decrivent_les_memes_pieces():
    composants, positions = _lire(fabrication.COMPOSANTS), _lire(fabrication.POSITIONS)
    refs = [r for ligne in composants for r in ligne["Designator"].split(",")]
    assert sorted(refs) == sorted(ligne["Designator"] for ligne in positions)
    assert set(refs) == {c.reference for c in carte.COMPOSANTS if c.article}
    assert len(refs) == len(set(refs))
    assert {ligne["Layer"] for ligne in positions} == {"Top"}
    codes = {a.code for a in ARTICLES.values()}
    assert all(ligne["LCSC Part #"] in codes for ligne in composants)


def test_le_site_du_fabricant_coche_chaque_article():
    """Les deux lignes qu’il a laissées décochées le 16 décembre 2026, dans l’assemblage économique."""
    lignes = {ligne["LCSC Part #"]: ligne for ligne in _lire(fabrication.COMPOSANTS)}
    assert "C72478" not in lignes, "condensateur réservé à l’assemblage « Standard », plus cher"
    assert lignes["C80500"]["Footprint"] == "TSSOP-6", "sous un autre nom de boîtier, le site n’en compte aucun"


def test_chaque_position_est_dans_la_carte():
    for ligne in _lire(fabrication.POSITIONS):
        assert 0 < float(ligne["Mid X"].removesuffix("mm")) < LARGEUR
        assert 0 < float(ligne["Mid Y"].removesuffix("mm")) < HAUTEUR
        assert int(ligne["Rotation"]) in (0, 90, 180, 270)


# --- Ce que lisent les plans ------------------------------------------------------------

def test_les_plans_trouvent_les_cotes_les_vis_la_hauteur_et_les_connecteurs(donnees):
    assert (donnees["largeur_mm"], donnees["hauteur_mm"], donnees["epaisseur_mm"]) == (LARGEUR, HAUTEUR, 1.6)
    assert [(v["x"], v["y"], v["vis"]) for v in donnees["trous_de_vis"]] == [(x, y, "M3") for x, y in VIS]
    plus_haut = max(c["hauteur_mm"] for c in donnees["composants"])
    assert donnees["hauteur_au_dessus_mm"] >= plus_haut
    assert donnees["degagement_dessous_mm"] > 0
    for c in donnees["connecteurs"]:
        assert (c["bord"] is not None) == (c["reference"] in implantation.SUR_UN_BORD)
        assert len(c["emprise_mm"]) == 4 and c["hauteur_mm"] > 0 and c["bornes"], c["reference"]
    assert {c["reference"] for c in donnees["connecteurs"]} == {c["reference"] for c in carte.CONNECTEURS}


def test_chaque_article_a_son_stock_sa_date_et_chaque_puce_son_remplacant(donnees):
    assert donnees["catalogue"]["releve_le"] == DATE_RELEVE
    puces = {c.reference for c in carte.COMPOSANTS if c.puce}
    for a in donnees["articles"]:
        assert a["stock"] >= 1000 and not a["stock_a_confirmer"], a["code"]
        if puces & set(a["references"]):
            assert a["remplacant"], a["code"]


# --- La page ----------------------------------------------------------------------------

def test_l_avertissement_est_visible_avant_les_fichiers(donnees):
    page, composant = PAGE.read_text("utf-8"), COMPOSANT_PAGE.read_text("utf-8")
    avertissement = page.index(":::danger")
    assert "jamais" in page[avertissement:page.index(":::", avertissement + 3)]
    assert avertissement < page.index("<FichiersCarte />")
    assert "pathname:///electronique/fabrication/" not in page[:avertissement]
    assert "fabrication.fichiers" in composant
    assert "jamais" in donnees["avertissement"]
    for nom in donnees["fichiers"]:
        assert (fabrication.DOSSIER / nom).is_file()


def test_la_page_donne_les_cotes_et_les_articles():
    page = PAGE.read_text("utf-8")
    for attendu in ("<CotesCarte />", "<ArticlesCarte />", "<ChaleurCarte />",
                    "(pathname:///electronique/fabrication/fabrication.json)"):
        assert attendu in page, attendu
