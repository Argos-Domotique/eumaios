"""Tout ce qui s’achète a sa ligne, son prix daté et son vendeur (ticket #24)."""

import csv
import datetime
import io
import json
import math
import re
from collections import Counter
from dataclasses import replace
from pathlib import Path

import pytest

from distributeur.chiffrage import (
    BLOC, COMPLET, IMPRESSION, LIVRAISONS, OUTILLAGE, PieceSansAchat, chiffrer, csv_chiffrage, json_chiffrage,
)
from distributeur.dosage import GROUPE
from distributeur.modele import construire
from distributeur.prix import DEVIS, ESTIME, RELEVE, TablePrixInvalide, lire_prix, table_versionnee
from parametres import IMPRESSION_CM3_PAR_HEURE, IMPRESSION_KW, PARAMETRES, REPERE_EUR

DEPOT = Path(__file__).resolve().parents[2]
COMPOSANTS = json.loads((DEPOT / "composants/composants.json").read_text("utf-8"))
ENTETE = "reference;article;vendeur;mesure;conditionnement;unite_achat;prix_eur;prix_max_eur;statut;date;lien;note\n"
LIGNE = "VIS;Vis;Vis Express;u;10;lot de 10;4,44;;relevé;2026-12-17;https://exemple.fr/vis;\n"


@pytest.fixture(scope="module")
def modele():
    return construire(PARAMETRES)


@pytest.fixture(scope="module")
def complet(modele):
    return chiffrer(modele, table_versionnee(), COMPLET)


@pytest.fixture(scope="module")
def bloc(modele):
    return chiffrer(modele, table_versionnee(), BLOC)


def _ligne(chiffrage, reference):
    trouvees = [l for l in chiffrage.lignes if l.reference == reference]
    assert len(trouvees) == 1, reference
    return trouvees[0]


# --- La table de prix --------------------------------------------------------------


@pytest.mark.parametrize("avant, apres, message", [
    ("relevé", "vu", "statut"),
    ("2026-12-17", "17/12/2026", "date"),
    ("4,44", "0", "prix"),
    ("https://exemple.fr/vis", "http://exemple.fr", "lien"),
    ("https://exemple.fr/vis", "", "lien"),
    ("4,44;;", "4,44;3;", "prix haut"),
    (";u;", ";l;", "mesure"),
])
def test_une_ligne_de_prix_invalide_est_refusee(avant, apres, message):
    assert lire_prix(ENTETE + LIGNE)["VIS"].prix == 4.44
    with pytest.raises(TablePrixInvalide, match=message):
        lire_prix(ENTETE + LIGNE.replace(avant, apres))


def test_une_reference_en_double_est_refusee():
    with pytest.raises(TablePrixInvalide, match="double"):
        lire_prix(ENTETE + LIGNE * 2)


# --- Rien n’est oublié --------------------------------------------------------------


def test_chaque_piece_du_modele_a_une_ligne_d_achat(modele, complet, bloc):
    assert {p.designation for p in modele.pieces} == {d for l in complet.lignes for d in l.pieces}
    assert {p.designation for p in modele.groupe(GROUPE)} == {d for l in bloc.lignes for d in l.pieces}


def test_une_piece_oubliee_est_refusee(modele):
    from distributeur import fabrication
    intruse = replace(modele.pieces[0], nom="Équerre 1", designation="Équerre")
    avec = replace(modele, pieces=(*modele.pieces, intruse))
    with pytest.raises((PieceSansAchat, fabrication.PieceInconnue), match="Équerre"):
        chiffrer(avec, table_versionnee(), COMPLET)


def test_une_piece_achetee_sans_regle_est_refusee(modele, monkeypatch):
    from distributeur import chiffrage
    regles = {d: r for d, r in chiffrage.ARTICLES.items() if d != "Verrou du couvercle"}
    monkeypatch.setattr(chiffrage, "ARTICLES", regles)
    with pytest.raises(PieceSansAchat, match="Verrou du couvercle"):
        chiffrer(modele, table_versionnee(), COMPLET)


def test_la_table_de_prix_ne_garde_pas_d_article_inutile(complet, bloc):
    utiles = {l.reference for c in (complet, bloc) for l in c.lignes}
    assert set(table_versionnee()) <= utiles


def test_chaque_ligne_a_son_propre_repere(complet, bloc):
    for c in (complet, bloc):
        repetes = [r for r, n in Counter(l.reference for l in c.lignes).items() if n > 1]
        assert repetes == []


def test_chaque_vendeur_a_sa_livraison(complet, bloc):
    for c in (complet, bloc):
        livres = {l.vendeur for l in c.lignes if l.categorie == LIVRAISONS}
        achats = {l.vendeur for l in c.lignes if l.categorie not in (LIVRAISONS, OUTILLAGE)}
        assert livres <= achats
        # Retiré en magasin ; le courant ne se livre pas ; port compris dans le devis ; sur devis avec la cuve.
        assert achats - livres == {"Brico Dépôt", "Fournisseur d’électricité"} | ({"JLCPCB", "Fût INOX"} if c is complet else set())


# --- Les prix ------------------------------------------------------------------------


def test_chaque_prix_est_date_et_dit_d_ou_il_vient(complet, bloc):
    for l in (*complet.lignes, *bloc.lignes):
        assert datetime.date.fromisoformat(l.date), l.reference
        if l.montant is None:
            assert l.statut == "" and l.montant_max is None
            continue
        # Seul un port offert vaut zéro.
        assert l.montant > 0 or (l.reference == "LIVRAISON-GOTRONIC" and "offerte" in l.note), l.reference
        assert l.statut in (RELEVE, DEVIS, ESTIME), l.reference
        assert l.statut == ESTIME or l.lien.startswith("https://"), l.reference
        assert l.statut == ESTIME or l.montant == l.montant_max, l.reference


def test_la_cuve_sans_prix_rend_le_total_partiel(complet, bloc):
    assert [l.reference for l in complet.sans_prix] == ["RESERVOIR"]
    assert complet.total[0] == pytest.approx(sum(l.montant for l in complet.achats if l.montant is not None), abs=0.01)
    assert bloc.sans_prix == []
    lignes = list(csv.DictReader(io.StringIO(csv_chiffrage(complet)), delimiter=";"))
    cuve = next(l for l in lignes if l["reference"] == "RESERVOIR")
    assert cuve["montant_eur"] == "sans prix"
    assert next(l for l in lignes if l["categorie"] == "Total")["designation"].startswith("Total partiel")


def test_les_outils_sont_a_part(complet):
    outils = [l for l in complet.lignes if l.categorie == OUTILLAGE]
    assert outils and not set(outils) & set(complet.achats)
    assert complet.sous_totaux[OUTILLAGE][0] > 0
    sans = sum(v[0] for c, v in complet.sous_totaux.items() if c != OUTILLAGE)
    assert complet.total[0] == pytest.approx(sans, abs=0.01)


def test_les_vis_s_achetent_par_lots_entiers(complet):
    m3 = _ligne(complet, "VIS-M3x18")
    assert (m3.besoin, m3.quantite_achat, m3.montant) == (6, 1, 4.44)  # 2 du contact, 4 de la carte
    assert _ligne(complet, "PATIN-38x10").quantite_achat == 4  # 13 patins, par 4


# --- Ce qui est relu, jamais recopié ---------------------------------------------------


def test_les_composants_sont_relus_une_seule_fois(complet):
    attendus = {}
    for c in COMPOSANTS["composants"]:
        if c["statut"] != "compris" and "volumeCm3" not in c:
            attendus[c["id"]] = c
    for c in (*COMPOSANTS["socle"], *(a for a in COMPOSANTS["achatsCarte"]["composants"] if not a.get("repli"))):
        attendus[c["id"]] = c
    for id_, c in attendus.items():
        l = _ligne(complet, id_.upper())
        assert (l.vendeur, l.lien, l.date) == (c["vendeur"], c["lien"], c["date"])
        assert l.prix == c["prixEur"]
    for c in COMPOSANTS["composants"]:
        if "volumeCm3" in c or c["statut"] == "compris":
            assert not [l for l in complet.lignes if l.reference == c["id"].upper()]
    for a in COMPOSANTS["achatsCarte"]["composants"]:
        if a.get("repli"):
            assert not [l for l in complet.lignes if l.reference == a["id"].upper()]
    assert not set(table_versionnee()) & {i.upper() for i in attendus}  # ni dans la table tenue à la main


def test_les_quantites_suivent_le_modele(complet):
    assert _ligne(complet, "FIN-BASCULE").quantite_achat == 2  # la bascule, et « doseur en place »
    gamelles = next(a for a in COMPOSANTS["socle"] if a["id"] == "gamelle")
    assert _ligne(complet, "GAMELLE").quantite_achat == gamelles["quantite"] == PARAMETRES.gamelles + 1


def test_la_carte_est_au_prix_du_devis(complet, bloc):
    l = _ligne(complet, "CARTE")
    releve = json.loads((DEPOT / "docs-site/src/components/commanderCartes.json").read_text("utf-8"))["releve"]
    total = min(p["total_usd"] for p in releve["paiements"])
    assert l.statut == DEVIS and l.date == releve["date"]
    assert l.montant == pytest.approx(total / releve["euro_en_dollars"], abs=0.01)
    assert not [l for l in bloc.lignes if l.reference == "CARTE"]


@pytest.mark.parametrize("portee", [COMPLET, BLOC])
def test_les_pieces_imprimees_s_impriment_a_la_maison_au_poids_de_filament(modele, portee):
    c = chiffrer(modele, table_versionnee(), portee)
    lignes = [l for l in c.lignes if l.categorie == IMPRESSION]
    imprimees = [p for p in (modele.pieces if portee == COMPLET else modele.groupe(GROUPE)) if p.imprimee]
    assert {d for l in lignes for d in l.pieces} == {p.designation for p in imprimees}
    filament = _ligne(c, "FILAMENT-PETG-ALIMENTAIRE")
    kg = sum(p.masse_kg for p in imprimees)
    assert filament.besoin == pytest.approx(kg, abs=0.01)
    assert filament.quantite_achat == math.ceil(filament.besoin * 1.15)  # bobines entières, supports compris
    cm3 = sum(p.locale.Volume for p in imprimees) / 1000
    courant = _ligne(c, "ELECTRICITE")
    assert courant.besoin == pytest.approx(cm3 / IMPRESSION_CM3_PAR_HEURE * IMPRESSION_KW, abs=0.01)
    assert not [l for l in c.lignes if "Sculpteo" in l.vendeur]


def test_l_imprimante_est_un_outil(complet):
    imprimante = _ligne(complet, "OUTIL-IMPRIMANTE-3D")
    assert imprimante.categorie == OUTILLAGE and "Sovol SV08" in imprimante.article
    assert imprimante not in complet.achats


def test_la_livraison_offerte_depend_du_panier(complet, bloc):
    assert _ligne(complet, "LIVRAISON-GOTRONIC").montant == 0
    assert _ligne(bloc, "LIVRAISON-GOTRONIC").montant == 7.9  # moins de 180 €


# --- Ce que lit le site ----------------------------------------------------------------


def test_le_json_compare_au_repere_et_chiffre_le_depassement(complet, bloc):
    d = json.loads(json_chiffrage(complet, bloc))
    assert d["repere_eur"] == REPERE_EUR == 1200
    assert d["distributeur"]["total_eur"] == list(complet.total)
    assert d["bloc"]["total_eur"] == list(bloc.total)
    assert d["distributeur"]["sans_prix"] == ["Réservoir et son couvercle, sur mesure"]
    assert 0 < bloc.total[0] < complet.total[0]


def test_les_pages_disent_ce_qu_elles_doivent():
    page = (DEPOT / "docs/distributeur/liste-des-pieces.mdx").read_text("utf-8")
    assert not re.search(r"À venir", page)
    assert re.search(r"ni construit ni essayé", page)
    for attendu in ("<ListePieces", "<TotauxPieces", "pieces-distributeur.csv",
                    "pieces-bloc-de-dosage.csv"):
        assert attendu in page
    catalogue = (DEPOT / "docs/distributeur/catalogue-de-quincaillerie.mdx").read_text("utf-8")
    assert "<CatalogueQuincaillerie" in catalogue and "À venir" not in catalogue


def test_le_csv_se_relit_et_son_total_est_la_somme_de_ses_lignes(complet, bloc):
    for c in (complet, bloc):
        lignes = list(csv.DictReader(io.StringIO(csv_chiffrage(c)), delimiter=";"))
        detail = [l for l in lignes if l["reference"]]
        assert len(detail) == len(c.lignes)
        somme = sum(float(l["montant_eur"].replace(",", ".")) for l in detail
                    if l["montant_eur"] != "sans prix" and l["categorie"] != OUTILLAGE)
        total = next(l for l in lignes if l["categorie"] == "Total")
        assert float(total["montant_eur"].replace(",", ".")) == pytest.approx(somme, abs=0.01)
