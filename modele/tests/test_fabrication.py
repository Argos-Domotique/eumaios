"""Chaque pièce à fabriquer a sa planche et son fichier, aux cotes du modèle."""

import json
import re
from dataclasses import replace
from pathlib import Path

import pytest

import lecture_dxf
import lecture_pdf
from comparer_livrables import mesurer_stl
from distributeur import fabrication
from distributeur.decoupe import PiecePasPlate, profil
from distributeur.dessin import mm
from distributeur.fabrication import ACHETEES, AUTRE, BOIS, CUVE, IMPRESSION, DebitFaux, PieceInconnue, elements
from distributeur.fichiers import dxf, stl
from distributeur.livrables import _fabrication
from distributeur.modele import construire
from distributeur.pdf import A3_PAYSAGE
from distributeur.piece import boite
from distributeur.planches import PLANCHES, Contexte, PlancheManquante, dessiner_planches, planche_de
from parametres import PARAMETRES

DEPOT = Path(__file__).resolve().parents[2]
EPAISSEURS_VENDUES = {3, 4, 5, 6, 8, 10, 12, 15, 18, 22, 30}
DESSUS, DESSOUS = (0, 0, 1), (0, 0, -1)


@pytest.fixture(scope="module")
def modele():
    return construire(PARAMETRES)


@pytest.fixture(scope="module")
def pieces(modele):
    return elements(modele)


@pytest.fixture(scope="module")
def plates(pieces):
    return [e for e in pieces if e.profil]


@pytest.fixture(scope="module")
def fichiers(modele):
    return _fabrication(modele)


@pytest.fixture(scope="module")
def textes(modele):
    """Les textes de chaque planche, lus dans son PDF."""
    sortie = {}
    for cle, planche in dessiner_planches(modele).items():
        octets = planche.octets()
        lecture_pdf.verifier_structure(octets)
        assert [tuple(map(round, f)) for f in lecture_pdf.formats(octets)] == [tuple(map(round, A3_PAYSAGE))], cle
        sortie[cle] = lecture_pdf.textes(octets)
    return sortie


def _dxf(e, fichiers):
    return lecture_dxf.lire(fichiers[f"fabrication/{e.fichier}"].decode("ascii"))


# --- L’inventaire -------------------------------------------------------------------


def test_chaque_piece_du_modele_est_fabriquee_ou_achetee(modele, pieces):
    fabriquees = {e.piece for e in pieces}
    assert {p.designation for p in modele.pieces} == fabriquees | ACHETEES
    assert not fabriquees & ACHETEES


def test_une_piece_nouvelle_est_refusee_tant_qu_elle_n_est_pas_rangee(modele):
    inconnue = replace(modele.pieces[0], nom="Équerre", designation="Équerre")
    with pytest.raises(PieceInconnue, match="Équerre"):
        elements(replace(modele, pieces=(*modele.pieces, inconnue)))


def test_une_piece_fabriquee_sans_planche_est_refusee(modele, monkeypatch):
    titre, rangees = PLANCHES["2-socle"]
    monkeypatch.setitem(PLANCHES, "2-socle", (titre, rangees[1:]))
    with pytest.raises(PlancheManquante, match="Plateau du socle"):
        Contexte(modele)


def test_des_panneaux_qui_ne_refont_pas_la_piece_sont_refuses(modele, monkeypatch):
    entiers = fabrication.COLLEES["Pied"]
    monkeypatch.setitem(fabrication.COLLEES, "Pied", lambda p, forme: entiers(p, forme)[1:])
    with pytest.raises(DebitFaux, match="Pied"):
        elements(modele)


def test_le_bois_a_des_epaisseurs_vendues(pieces):
    epaisseurs = {e.profil.epaisseur for e in pieces if e.famille == BOIS and e.piece != "Montant de la porte"}
    assert epaisseurs <= EPAISSEURS_VENDUES


# --- Les fichiers ---------------------------------------------------------------------


def test_chaque_piece_imprimee_ou_decoupee_a_son_fichier(pieces, fichiers):
    noms = [e.fichier for e in pieces if e.fichier]
    assert len(set(noms)) == len(noms)
    for e in pieces:
        assert bool(e.fichier) == (e.piece not in CUVE), e.nom
        if e.fichier:
            assert e.fichier.endswith(".stl" if e.famille == IMPRESSION else ".dxf")
            assert f"fabrication/{e.fichier}" in fichiers


def test_les_dxf_ont_les_cotes_des_pieces(plates, fichiers):
    for e in plates:
        entites = _dxf(e, fichiers)
        assert lecture_dxf.etendue(entites[:1]) == pytest.approx(e.cotes[:2], abs=0.05), e.nom
        assert lecture_dxf.etendue(entites) == pytest.approx(e.cotes[:2], abs=0.05), e.nom


def test_les_dxf_enlevent_la_matiere_que_le_modele_enleve(plates, fichiers):
    """Surface découpée × épaisseur, moins les poches : le volume de la pièce."""
    for e in plates:
        (_, tour), *reste = _dxf(e, fichiers)
        poches = [(entite, float(re.search(r"_([\d-]+)MM$", calque).group(1).replace("-", ".")))
                  for calque, entite in reste if calque != "DECOUPE"]
        volume = lecture_dxf.aire(tour) * e.profil.epaisseur
        volume -= sum(lecture_dxf.aire(entite) * profondeur for entite, profondeur in poches)
        for calque, trou in reste:
            if calque == "DECOUPE":  # au fond d’une poche, il ne reste que le dessous à percer
                deja = sum(profondeur for poche, profondeur in poches if lecture_dxf.contient(poche, trou))
                volume -= lecture_dxf.aire(trou) * (e.profil.epaisseur - deja)
        # 1,5 % : les perçages de chant n’y sont pas, et le modèle mesure l’épaisseur du cône à
        # l’horizontale, soit 1,1 % de plus que celle de sa paroi penchée.
        assert volume == pytest.approx(e.forme.Volume, rel=0.015), e.nom


def test_les_stl_ont_les_cotes_et_le_volume_des_pieces(pieces, fichiers):
    imprimees = [e for e in pieces if e.famille == IMPRESSION]
    assert imprimees
    for e in imprimees:
        taille, volume = mesurer_stl(fichiers[f"fabrication/{e.fichier}"])
        assert taille == pytest.approx(e.cotes, abs=0.15), e.nom
        assert volume == pytest.approx(e.forme.Volume, rel=0.01), e.nom


def test_un_dxf_est_au_format_r12_et_separe_les_usinages():
    forme = boite(0, 100, 0, 60, 0, 10).cut(boite(20, 40, 20, 40, 6, 10)).cut(boite(60, 80, 20, 40, -1, 11))
    texte = dxf(profil(forme, DESSUS))
    assert "AC1009" in texte
    entites = lecture_dxf.lire(texte)
    assert [calque for calque, _ in entites] == ["DECOUPE", "DECOUPE", "POCHE_DESSUS_4MM"]
    assert lecture_dxf.etendue(entites) == (100, 60)


def test_vue_de_l_autre_face_une_poche_passe_au_dos():
    forme = boite(0, 100, 0, 60, 0, 10).cut(boite(20, 40, 20, 40, 6, 10))
    assert lecture_dxf.lire(dxf(profil(forme, DESSOUS)))[1][0] == "POCHE_DESSOUS_4MM"


def test_une_piece_creuse_ne_se_decoupe_pas_a_plat():
    creuse = boite(0, 50, 0, 50, 0, 30).cut(boite(10, 40, 10, 40, 10, 20))
    with pytest.raises(PiecePasPlate):
        profil(creuse, DESSUS)


def test_un_stl_ouvert_est_refuse():
    with pytest.raises(ValueError, match="ouvert"):
        stl(boite(0, 10, 0, 10, 0, 10).Faces[0])


# --- Les planches -----------------------------------------------------------------------


def test_la_planche_d_ensemble_donne_l_encombrement(modele, textes):
    assert list(textes) == list(PLANCHES)
    b = modele.boite_englobante
    assert {mm(round(c)) for c in (b.XLength, b.YLength, b.ZLength)} <= set(textes["1-ensemble"])


def test_chaque_piece_est_sur_sa_planche_avec_les_cotes_de_son_fichier(pieces, textes):
    for e in pieces:
        lus = textes[planche_de(e.piece)]
        assert e.nom in " ".join(lus), e.nom  # un nom long passe à la ligne
        largeur, hauteur, epaisseur = map(mm, e.cotes)
        if e.profil:
            assert {largeur, hauteur} <= set(lus), e.nom
            assert any(re.match(rf"(ép\.|long\.) {re.escape(epaisseur)},", t) for t in lus), e.nom
        else:
            assert {largeur, hauteur, epaisseur} <= set(lus), e.nom


def test_chaque_percage_est_dans_le_tableau_de_sa_planche(plates, textes):
    for e in plates:
        lus = textes[planche_de(e.piece)]
        for diametre in [2 * c.cercle[2] for c in e.profil.contours if c.cercle] + [c.diametre for c in e.profil.chants]:
            assert f"Ø {mm(diametre)}" in lus, e.nom


# --- Le site ------------------------------------------------------------------------------


def test_la_liste_du_site_dit_ce_que_dit_le_modele(pieces, fichiers):
    liste = json.loads(fichiers["fabrication/fabrication.json"])
    assert list(liste["planches"]) == list(PLANCHES)
    assert [e["nom"] for e in liste["elements"]] == [e.nom for e in pieces]
    assert set(liste["archives"].values()) <= {nom.split("/")[1] for nom in fichiers}


def test_la_page_montre_les_plans_et_les_fichiers():
    page = (DEPOT / "docs/distributeur/plans.mdx").read_text("utf-8")
    assert "<ApercusPlans />" in page and "À venir" not in page
    assert re.findall(r"(?m)^\| (\d+/\d+ [^|]+) \|", page) == [
        f"{i}/{len(PLANCHES)} {titre}" for i, (titre, _) in enumerate(PLANCHES.values(), 1)]
    for famille in (IMPRESSION, BOIS):
        assert f'<ToutTelecharger famille="{famille}" />' in page
    for famille in (IMPRESSION, BOIS, AUTRE):
        assert f'<TableauFabrication famille="{famille}" />' in page
    assert "été construit ni essayé" in page
    assert f"planche {list(PLANCHES).index(planche_de(CUVE[0])) + 1} accompagne" in page
