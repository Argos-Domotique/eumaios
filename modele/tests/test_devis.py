"""Les devis des fabricants remplacent les estimations (ticket #27)."""

import json

import pytest

from distributeur.chiffrage import BLOC, COMPLET, IMPRESSION, LIVRAISONS, chiffrer
from distributeur.fabrication import elements
from distributeur.devis import DevisInvalide, devis_versionnes, lire_devis
from distributeur.modele import construire
from distributeur.prix import DEVIS, table_versionnee
from parametres import PARAMETRES

UN_DEVIS = {
    "impression": {
        "fabricant": "Sculpteo",
        "date": "2026-12-18",
        "lien": "https://www.sculpteo.com/fr/",
        "pieces": [
            {"piece": "Bec", "fichier": "bec.stl", "quantite": 1, "matiere": "PA12 alimentaire bleu, poli",
             "volume_cm3": 125.9, "prix_eur": 300.0},
            {"piece": "Taquet du bec", "fichier": "taquet-du-bec.stl", "quantite": 3, "matiere": "PA12 brut",
             "volume_cm3": 1.3, "prix_eur": 19.8},
        ],
        "frais": [{"nom": "Frais de gestion de commande", "prix_eur": 2.75},
                  {"nom": "Livraison", "prix_eur": 10.0}],
        "ne_couvre_pas": ["La déclaration de conformité alimentaire."],
    },
}


def _lire(**changements):
    devis = json.loads(json.dumps(UN_DEVIS))
    devis["impression"].update(changements)
    return lire_devis(json.dumps(devis))


@pytest.fixture(scope="module")
def modele():
    return construire(PARAMETRES)


# --- Le fichier des devis --------------------------------------------------------------


def test_un_devis_se_lit_taxes_et_livraison_comprises():
    d = lire_devis(json.dumps(UN_DEVIS))["impression"]
    assert d.fabricant == "Sculpteo" and d.date == "2026-12-18"
    assert d.pieces["Taquet du bec"].prix_unitaire == pytest.approx(6.6)
    assert d.total == pytest.approx(300 + 19.8 + 2.75 + 10)


@pytest.mark.parametrize("changement, message", [
    ({"date": "18/12/2026"}, "date"),
    ({"lien": "http://sculpteo.com"}, "lien"),
    ({"ne_couvre_pas": []}, "ne couvre pas"),
    ({"pieces": []}, "pièce"),
    ({"frais": []}, "livraison"),
    ({"frais": [{"nom": "Livraison", "prix_eur": -1}]}, "prix"),
])
def test_un_devis_incomplet_est_refuse(changement, message):
    with pytest.raises(DevisInvalide, match=message):
        _lire(**changement)


def test_un_poste_inconnu_est_refuse():
    with pytest.raises(DevisInvalide, match="poste"):
        lire_devis(json.dumps({"peinture": UN_DEVIS["impression"]}))


# --- Les devis versionnés, face au modèle ------------------------------------------------


def test_le_devis_d_impression_couvre_chaque_piece_imprimee_telle_que_dessinee(modele):
    d = devis_versionnes()["impression"]
    envoyees = {e.piece: e for e in elements(modele) if e.fichier.endswith(".stl")}
    assert set(d.pieces) == set(envoyees)
    for nom, chiffree in d.pieces.items():
        e = envoyees[nom]
        assert (chiffree.fichier, chiffree.quantite) == (e.fichier, e.quantite), nom
        # Une pièce redessinée se chiffre à nouveau : le volume du devis est celui du dessin.
        volume = sum(p.locale.Volume for p in modele.pieces if p.designation == nom) / 1000 / e.quantite
        assert chiffree.volume_cm3 == pytest.approx(volume, rel=0.02, abs=0.3), nom


# --- La liste chiffrée ----------------------------------------------------------------------


@pytest.mark.parametrize("portee", [COMPLET, BLOC])
def test_le_devis_remplace_l_estimation_des_pieces_imprimees(modele, portee):
    d = devis_versionnes()["impression"]
    c = chiffrer(modele, table_versionnee(), portee)
    lignes = [l for l in c.lignes if l.categorie == IMPRESSION]
    assert lignes and all(l.statut == DEVIS and l.date == d.date and l.vendeur == d.fabricant for l in lignes)
    assert sum(l.montant for l in lignes) == pytest.approx(sum(p.prix_eur for p in d.pieces.values()))
    frais = [l for l in c.lignes if l.categorie == LIVRAISONS and l.vendeur == d.fabricant]
    assert len(frais) == 1 and frais[0].statut == DEVIS
    assert frais[0].montant == pytest.approx(sum(f.prix_eur for f in d.frais))


# --- Ce que lit le site ---------------------------------------------------------------------


def test_la_page_lit_chaque_devis_et_ce_qu_il_ne_couvre_pas(modele):
    from distributeur.chiffrage import json_chiffrage
    prix = table_versionnee()
    d = json.loads(json_chiffrage(chiffrer(modele, prix, COMPLET), chiffrer(modele, prix, BLOC)))
    devis = devis_versionnes()["impression"]
    publie = next(x for x in d["devis"] if x["poste"] == "impression")
    assert (publie["fabricant"], publie["date"], publie["total_eur"]) == (devis.fabricant, devis.date, devis.total)
    assert any("déclaration de conformité alimentaire" in t for t in publie["ne_couvre_pas"])
    assert publie["frais"] == [{"nom": f.nom, "prix_eur": f.prix_eur} for f in devis.frais]
