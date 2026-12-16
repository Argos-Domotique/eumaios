import json
import re
from dataclasses import replace
from pathlib import Path

import pytest

from comparer_livrables import comparer_dossiers
from distributeur.dosage import SOUS_GROUPES
from distributeur.export import MATERIAUX, glb
from distributeur.fiche import fiche
from distributeur.livrables import PiecesQuiSeTraversent, ecrire_livrables
from distributeur.modele import GROUPES, construire
from lecture_glb import lire
from parametres import CHIEN, PARAMETRES

DEPOT = Path(__file__).resolve().parents[2]
PUBLIES = DEPOT / "docs-site" / "static" / "distributeur"


@pytest.fixture(scope="module")
def modele():
    return construire(PARAMETRES)


@pytest.fixture(scope="module")
def document(modele):
    return lire(glb(modele))[0]


def test_les_livrables_commites_sont_a_jour(tmp_path):
    ecrire_livrables(tmp_path, PARAMETRES, CHIEN)
    assert comparer_dossiers(PUBLIES, tmp_path) == [], "lance « freecadcmd modele/generer.py » et commite"


def test_rien_n_est_publie_si_deux_pieces_se_traversent(tmp_path):
    with pytest.raises(PiecesQuiSeTraversent, match="Gamelle 1 et Gamelle 2"):
        ecrire_livrables(tmp_path / "sortie", replace(PARAMETRES, gamelle_diametre=270), CHIEN)
    assert not (tmp_path / "sortie").exists()


def test_la_vue_a_un_noeud_par_groupe_et_par_piece(modele, document):
    racines = [document["nodes"][i] for i in document["scenes"][0]["nodes"]]
    assert [n["name"] for n in racines] == list(GROUPES)
    for racine in racines:
        assert [document["nodes"][i]["name"] for i in racine["children"]] == [
            p.nom for p in modele.groupe(racine["name"])]


def test_la_vue_est_a_l_echelle_en_metres_debout(modele, document):
    haut = max(document["accessors"][document["meshes"][n["mesh"]]["primitives"][0]["attributes"]["POSITION"]]["max"][1]
               + n["translation"][1] for n in document["nodes"] if "mesh" in n)
    assert haut == pytest.approx(modele.boite_englobante.ZMax / 1000, abs=0.002)


def test_un_materiau_sans_rendu_est_refuse(modele):
    assert {p.materiau for p in modele.pieces} <= set(MATERIAUX)
    autre = replace(modele, pieces=(replace(modele.pieces[0], materiau="Bois flotté"), *modele.pieces[1:]))
    with pytest.raises(KeyError, match="MATERIAUX"):
        glb(autre)


def test_la_fiche_dit_ce_que_mesure_le_modele(modele):
    f, b = fiche(modele, CHIEN), modele.boite_englobante
    assert f["encombrement_mm"] == {"largeur": round(b.XLength), "longueur": round(b.YLength),
                                    "hauteur": round(b.ZLength)}
    assert f["poids_kg"]["vide"] == round(sum(p.masse_kg for p in modele.pieces))
    assert f["versement_mm"]["repere"] == 1300


def test_la_page_lit_la_fiche_et_dit_que_rien_n_est_construit():
    page = (DEPOT / "docs" / "distributeur" / "vue-3d.mdx").read_text("utf-8")
    assert "/distributeur/distributeur.glb" in page
    assert re.search(r"ni construit ni essayé", page)
    groupes = re.findall(r"(?m)^\| \*\*([^*|]+)\*\* \|", page)
    assert groupes == list(GROUPES)
    composant = (DEPOT / "docs-site/src/components/FicheDistributeur.tsx").read_text("utf-8")
    assert "static/distributeur/fiche.json" in composant
    assert json.loads((PUBLIES / "fiche.json").read_text("utf-8"))["stabilite"]["cas"]
    assert "/distributeur/bloc-de-dosage.glb" in page  # le bloc, montré seul
    bloc = lire((PUBLIES / "bloc-de-dosage.glb").read_bytes())[0]
    assert [bloc["nodes"][i]["name"] for i in bloc["scenes"][0]["nodes"]] == list(SOUS_GROUPES)


def test_la_page_du_doseur_suit_les_plans():
    """Plus de gamelles en arc, dos au mur ; la demande à Sculpteo donne la taille de la plus longue pièce
    (ses volumes sont vérifiés dans composants/verifier.test.mjs)."""
    page = (DEPOT / "docs" / "distributeur" / "choix-du-doseur.mdx").read_text("utf-8")
    assert not re.search(r"arc de cercle|dos au mur|demi-tour|36°", page)
    impression = json.loads((PUBLIES / "fiche.json").read_text("utf-8"))["bloc_de_dosage"]["impression"]
    alimentaires = [p for p in impression["pieces"] if p["alimentaire"]]
    plus_grand = max(alimentaires, key=lambda p: max(p["cotes_mm"]))["cotes_mm"]
    assert " x ".join(str(c) for c in sorted(plus_grand)) in page


def test_la_racine_de_tests_est_declaree_et_lancee_par_la_ci():
    roles = (DEPOT / "agents/roles.yml").read_text("utf-8")
    assert re.search(r"test-roots:\n    paths:\n(?:      - .+\n)*      - modele/\n", roles)
    ci = (DEPOT / ".github/workflows/modele.yml").read_text("utf-8")
    for attendu in ("modele/generer.py", "pytest.main", "comparer_livrables.py", "pull_request"):
        assert attendu in ci
