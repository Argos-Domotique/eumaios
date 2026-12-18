"""Chaque article de quincaillerie a sa fiche et son image (ticket #24). Porté de thyra."""

import json
import re

import pytest

from distributeur import catalogue
from distributeur.chiffrage import BLOC, COMPLET, QUINCAILLERIE, chiffrer
from distributeur.modele import construire
from distributeur.prix import table_versionnee
from lecture_glb import lire
from parametres import PARAMETRES


@pytest.fixture(scope="module")
def listes():
    modele = construire(PARAMETRES)
    return [chiffrer(modele, table_versionnee(), portee) for portee in (COMPLET, BLOC)]


@pytest.fixture(scope="module")
def references(listes):
    return {l.reference for c in listes for l in c.lignes if l.categorie == QUINCAILLERIE}


@pytest.fixture(scope="module")
def fiches(listes):
    return json.loads(catalogue.json_catalogue(listes[0]))


def test_chaque_article_de_quincaillerie_a_sa_fiche(references, fiches):
    assert set(catalogue.CATALOGUE) == references == {f["reference"] for f in fiches}
    for f in fiches:
        assert f["designation"] and f["matiere"] and f["norme"] and f["recherche"] and f["article"] and f["pieces"]
        assert f["cotes"] and all(c["cote"] and c["valeur"] for c in f["cotes"])


def test_un_article_sans_fiche_est_refuse(listes, monkeypatch):
    monkeypatch.delitem(catalogue.CATALOGUE, "VIS-M3x8")
    with pytest.raises(catalogue.QuincaillerieSansFiche, match="VIS-M3x8"):
        catalogue.json_catalogue(listes[0])


def test_l_image_de_chaque_article_est_a_ses_cotes(listes, fiches):
    octets = catalogue.glb_catalogue(listes[0])
    document = lire(octets)[0]
    assert [n["name"] for n in document["nodes"]] == [f["reference"] for f in fiches]
    for noeud in document["nodes"]:
        a = document["accessors"][document["meshes"][noeud["mesh"]]["primitives"][0]["attributes"]["POSITION"]]
        x, y, z = catalogue.CATALOGUE[noeud["name"]].encombrement_mm  # glTF : y vers le haut
        etendue = [(a["max"][i] - a["min"][i]) * 1000 for i in range(3)]
        assert etendue == pytest.approx([x, z, y], abs=0.5), noeud["name"]
        assert noeud["extras"]["reference"] == noeud["name"]
    assert catalogue.glb_catalogue(listes[0]) == octets


def test_une_vis_a_les_cotes_de_sa_reference():
    for reference, fiche in catalogue.CATALOGUE.items():
        trouve = re.fullmatch(r"VIS-(?:BOIS-|FRAISEE-)?M?([\d,]+)x(\d+)", reference)
        if trouve:
            cotes = dict(fiche.cotes)
            assert trouve[1] in cotes["Diamètre"] and cotes["Longueur"].startswith(f"{trouve[2]} mm"), reference


def test_chaque_vis_dessinee_est_achetee_a_sa_longueur():
    """Une vis du modèle et l’article qui la remplace ont le même diamètre et la même longueur."""
    from distributeur.chiffrage import ARTICLES
    vis = [p for p in construire(PARAMETRES).pieces if p.designation.startswith("Vis ")]
    assert len(vis) > 10
    for piece in vis:
        d, longueur = re.search(r"× (?:M|Ø )([\d,]+) × (\d+) mm", piece.section).groups()
        assert any(r.reference.endswith((f"M{d}x{longueur}", f"-{d}x{longueur}"))
                   for r in ARTICLES[piece.designation]), (piece.designation, piece.section)
