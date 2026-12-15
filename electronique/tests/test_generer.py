import json
import re

import pytest

import carte
import energie
import generer
import kicad
from exporter import normaliser_pdf, normaliser_svg

DISTRIBUTEUR = generer.DEPOT / "docs" / "distributeur"


@pytest.fixture(scope="module")
def schema():
    return kicad.schema()


@pytest.fixture(scope="module")
def donnees():
    return json.loads((generer.LIVRABLES / generer.NOM_DONNEES).read_text("utf-8"))


def test_les_fichiers_commites_sont_a_jour(tmp_path):
    for chemin in generer.ecrire_tout(tmp_path / "kicad", tmp_path / "livrables"):
        racine = generer.ICI if chemin.is_relative_to(tmp_path / "kicad") else generer.LIVRABLES
        commite = racine / chemin.relative_to(tmp_path / ("kicad" if racine == generer.ICI else "livrables"))
        assert commite.read_text("utf-8") == chemin.read_text("utf-8"), (
            f"{commite.name} n’est plus à jour : lance « python3 electronique/generer.py »")


def test_le_schema_contient_chaque_composant(schema):
    for c in carte.COMPOSANTS:
        assert f'(property "Reference" "{c.reference}"' in schema
        assert f'(property "Value" "{c.valeur}"' in schema


def test_chaque_broche_porte_son_reseau_ou_une_croix(schema):
    broches = [b for c in carte.COMPOSANTS for b in c.broches]
    assert schema.count('(label "') == sum(b.reseau is not None for b in broches)
    assert schema.count("(no_connect\n") == sum(b.reseau is None for b in broches)


def test_les_composants_tiennent_dans_le_feuillet_sans_se_chevaucher():
    places = kicad.placer()
    assert len(places) == len(carte.COMPOSANTS)
    for p in places:
        assert 10 < p.x - p.gabarit.demi_largeur
        assert p.x + p.gabarit.demi_largeur < kicad.LARGEUR_PAPIER - 10, p.composant.reference
        assert p.y + p.gabarit.demi_hauteur + 5 < kicad.NOTES[1], p.composant.reference
    for i, p in enumerate(places):
        for q in places[i + 1:]:
            assert (abs(p.x - q.x) >= p.gabarit.demi_largeur + q.gabarit.demi_largeur
                    or abs(p.y - q.y) >= p.gabarit.demi_hauteur + q.gabarit.demi_hauteur), (
                p.composant.reference, q.composant.reference)


def test_la_normalisation_retire_les_dates_des_exports():
    pdf = b"<< /Producer (KiCad PDF)\n/CreationDate (D:2026:12:10:23:44:21)\n>>"
    propre = normaliser_pdf(pdf)
    assert len(propre) == len(pdf) and b"2026" not in propre
    svg = "<title>SVG Image created as eumaios.svg date 2026-12-10T23:44:22 </title>"
    assert normaliser_svg(svg) == "<title>SVG Image created as eumaios.svg</title>"


def test_la_page_montre_le_schema_et_le_chemin_de_l_energie():
    texte = (DISTRIBUTEUR / "schema-electronique.mdx").read_text("utf-8")
    for attendu in ("(/electronique/schema-electronique.svg)", "(pathname:///electronique/schema-electronique.pdf)",
                    "(pathname:///electronique/schema-electronique.svg)", "## Comment l’énergie circule", "<details>"):
        assert attendu in texte
    for extension in ("pdf", "svg"):
        assert (generer.LIVRABLES / f"schema-electronique.{extension}").is_file()


def test_la_page_dit_que_les_durees_sont_des_estimations(donnees):
    assert "estimation" in donnees["avertissement"]
    page = (DISTRIBUTEUR / "schema-electronique.mdx").read_text("utf-8")
    composants = (generer.DEPOT / "docs-site/src/components/CarteElectronique.tsx").read_text("utf-8")
    for tableau in ("Autonomie", "Recharge"):
        assert f"<{tableau} />" in page
        assert "(estimation)" in composants.split(f"export function {tableau}(")[1].split("export function")[0]


def _nombre(x: float) -> str:
    return f"{x:.1f}".replace(".", ",")


def test_la_page_du_choix_ne_contredit_pas_la_carte(donnees):
    """Les nombres écrits à la main dans « Choix du doseur et des composants »."""
    texte = (DISTRIBUTEUR / "choix-du-doseur.mdx").read_text("utf-8")
    for cle in ("sans_cavalier_V", "avec_cavalier_V"):
        assert f"{_nombre(donnees['charge'][cle]['nominal'])} V" in texte
    for b in donnees["bilan"]["sans_cavalier"]:
        assert f"{_nombre(b['total_W'])} W" in texte
    for a in donnees["autonomie"]:
        ligne = next(li for li in texte.splitlines() if li.startswith(f"| {a['batterie']}"))
        assert [f"{_nombre(a['jours'][n])} jour" in ligne for n in ("2", "6")] == [True, True]
    # L’ancien choix : charger le plomb à plus de 14 V.
    assert not re.search(r"14,7 V × 1 A", texte)


def test_les_donnees_viennent_des_calculs(donnees):
    assert donnees["charge"]["avec_cavalier_V"]["maxi"] == round(energie.tension_de_charge(True).maxi, 2)
    assert {b["broche"]: b["signal"] for b in donnees["broches_esp32"] if b["signal"]} == {
        g: r for g, (r, _) in carte.AFFECTATION_ESP32.items()}


def test_la_page_liste_chaque_connecteur_avec_sa_piece_et_son_sens(donnees):
    page = (DISTRIBUTEUR / "schema-electronique.mdx").read_text("utf-8")
    composants = (generer.DEPOT / "docs-site/src/components/CarteElectronique.tsx").read_text("utf-8")
    tableau = composants.split("export function Connecteurs(")[1].split("export function")[0]
    assert "<Connecteurs />" in page
    for champ in ("c.branche", "c.pieces", "c.fournit", "c.sens"):
        assert champ in tableau
    assert {c["reference"] for c in donnees["connecteurs"]} == {c["reference"] for c in carte.CONNECTEURS}
    # L’énergie, la sécurité, les cavaliers et la pile ont leurs propres sections.
    sans_fourniture = {"J1", "J2", "J3", "J4", "JP1", "JP2", "BT2"}
    assert {c["reference"] for c in donnees["connecteurs"] if c["fournit"] is None} == sans_fourniture
    # Aucun connecteur posé n’est oublié ; J11 est la deuxième rangée du support J10.
    poses = {c.reference for c in carte.COMPOSANTS if c.reference.startswith("J")}
    assert poses - {c["reference"] for c in donnees["connecteurs"]} == {"J11"}


def test_la_page_montre_les_capteurs_les_broches_et_la_consommation(donnees):
    page = (DISTRIBUTEUR / "schema-electronique.mdx").read_text("utf-8")
    for attendu in ("## Lire les capteurs", "## Garder l’heure", "## Le voyant et le bouton", "<Consommation />",
                    "<BrochesEsp32 />", "<BrochesExtenseur />", "(pathname:///electronique/carte.json)"):
        assert attendu in page, attendu
    consommation = donnees["consommation"]
    en_3v3 = sum(p["courant_mA"] for p in consommation["postes"] if p["tension"] == "3,3 V")
    assert consommation["totaux_mA"]["3,3 V"] == pytest.approx(en_3v3, abs=1)
    assert {a["adresse"] for a in donnees["adresses_i2c"]} == {"0x20", "0x29", "0x68"}
    # Le programme relit les broches : toutes celles de l’ESP32-S3 et de l’extenseur y sont.
    assert len(donnees["broches_extenseur"]) == 16
    assert donnees["horloge"]["pile_ans"] >= 5 and "au moins 5 ans" in page
    assert donnees["horloge"]["derive_s_par_an"] < 120


def test_la_page_du_choix_dit_que_le_hx711_est_sur_la_carte():
    texte = (DISTRIBUTEUR / "choix-du-doseur.mdx").read_text("utf-8")
    assert "**La puce HX711 est sur [la carte](./schema-electronique.mdx)**" in texte
    assert "convertisseur externe" in texte


def test_tous_les_stocks_sont_lus_au_catalogue_du_fabricant(donnees):
    composants = (generer.DEPOT / "docs-site/src/components/CarteElectronique.tsx").read_text("utf-8")
    assert "stock_a_confirmer" in composants
    assert [p["modele"] for p in donnees["puces"] if p["stock_a_confirmer"]] == []


def test_les_pages_citent_le_plafond_de_3_amperes(donnees):
    assert donnees["moteurs"]["limite_A"]["maxi"] < donnees["moteurs"]["plafond_A"] == 3
    for nom in ("choix-du-doseur.mdx", "schema-electronique.mdx"):
        assert "3 A" in (DISTRIBUTEUR / nom).read_text("utf-8")
    assert "le circuit](./schema-electronique.mdx) empêche le moteur de dépasser **3 A**" in (
        DISTRIBUTEUR / "choix-du-doseur.mdx").read_text("utf-8")
    page = (DISTRIBUTEUR / "schema-electronique.mdx").read_text("utf-8")
    limite = donnees["moteurs"]["limite_A"]
    assert f"{_nombre(limite['nominal'])} A en valeur prévue" in page
    assert f"de {_nombre(limite['mini'])} à {_nombre(limite['maxi'])} A au pire cas" in page
