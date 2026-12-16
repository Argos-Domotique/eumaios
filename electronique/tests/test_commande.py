"""Le devis relevé et le guide de commande, portés de thyra : une capture datée
par écran, tous les réglages, chaque mot anglais expliqué, aucune donnée
personnelle."""

import csv
import hashlib
import json
import re

import pytest

import fabrication
import generer

COMPOSANTS = generer.DEPOT / "docs-site" / "src" / "components"
DONNEES = COMPOSANTS / "commanderCartes.json"
COMPOSANT = COMPOSANTS / "CommanderPasAPas.tsx"
CAPTURES = generer.DEPOT / "docs-site" / "static" / "img" / "commande"
PAGE = generer.DEPOT / "docs" / "distributeur" / "cartes-electroniques.mdx"
GUIDE = json.loads(DONNEES.read_text("utf-8"))
RELEVE = GUIDE["releve"]
ETAPES = GUIDE["etapes"]
ECRANS = [s for e in ETAPES for s in e["ecrans"]]
NE_PAS_TOUCHER = "Ne pas toucher"
DATE = r"2026-\d\d-\d\d"

SUJETS = ("Avant de commencer", "compte", "Le circuit", "L’assemblage", "aperçu", "Panier et paiement", "problème",
          "Après la commande")

REGLAGES_CIRCUIT = (
    "Base Material", "Layers", "Dimensions", "PCB Qty", "Product Type", "Different Design",
    "Delivery Format", "PCB Thickness", "PCB Color", "Silkscreen", "Material Type", "Surface Finish",
    "Outer Copper Weight", "Via Covering", "Via Plating Method", "Min via hole size/diameter",
    "Board Outline Tolerance", "Confirm Production file", "Mark on PCB", "Electrical Test",
    "Gold Fingers", "Castellated Holes", "Edge Plating", "Blind Slots", "UL Marking",
    "Humidity Indicator Card", "4-Wire Kelvin Test", "Paper between PCBs", "Appearance Quality",
    "Silkscreen Technology", "Package Box", "Inspection Report", "PCB Remark")
REGLAGES_ASSEMBLAGE = (
    "PCBA Type", "Assembly Side", "PCBA Qty", "Tooling holes", "Confirm Parts Placement",
    "Stencil Storage", "Fixture Storage", "Parts Selection", "Bake Components", "Photo Confirmation",
    "Board Cleaning", "Conformal Coating", "Packaging", "Special stencil",
    "Depanel boards & edge rail before delivery", "Solder Paste", "Flying Probe Test",
    "Nitrogen reflow soldering", "Function test", "Assembly remark")


def _reglages(etape: int) -> dict[str, str]:
    return {r[0]: r[1] for s in ETAPES[etape - 1]["ecrans"] for r in s.get("reglages", [])}


def _textes(ecran: dict) -> list[str]:
    return [ecran.get("texte", ""), *ecran.get("gestes", []), *ecran.get("notes", [])]


# --- Ce qui a été contrôlé sur le site ----------------------------------------------------

def test_les_listes_publiees_sont_celles_controlees_chez_le_fabricant():
    """La page dit que les pièces sont reconnues et bien tournées : c’est vrai de ces listes-là.

    Une liste change ? La redéposer, recontrôler l’aperçu, puis mettre à jour le relevé."""
    for nom in (fabrication.COMPOSANTS, fabrication.POSITIONS):
        octets = (fabrication.DOSSIER / nom).read_bytes()
        assert hashlib.sha256(octets).hexdigest() == RELEVE["listes_controlees"][nom], nom


def test_toutes_les_pieces_ont_ete_reconnues():
    with (fabrication.DOSSIER / fabrication.COMPOSANTS).open(encoding="utf-8") as f:
        articles = len(list(csv.DictReader(f)))
    assert f"{articles} parts detected" in DONNEES.read_text("utf-8")


# --- Le devis -----------------------------------------------------------------------------

def test_le_devis_est_date_et_ses_postes_font_le_total():
    assert re.fullmatch(DATE, RELEVE["date"]) and re.fullmatch(DATE, RELEVE["euro_du"])
    noms = " ".join(p["nom"] for p in RELEVE["postes"]).lower()
    for attendu in ("fabrication", "assemblage", "composants"):
        assert attendu in noms
    marchandise = round(sum(p["usd"] for p in RELEVE["postes"]), 2)
    for p in RELEVE["paiements"]:
        assert p["marchandise_usd"] == marchandise
        lignes = [p[c] for c in ("marchandise_usd", "port_usd", "tva_usd", "frais_europeens_usd", "avance_usd")]
        assert round(sum(lignes), 2) == p["total_usd"], p["transporteur"]
        taxe = p["marchandise_usd"] + p["port_usd"] + p["frais_europeens_usd"]
        assert p["tva_usd"] == pytest.approx(0.2 * taxe, abs=0.01)


def test_la_page_montre_l_ecart_avec_le_repere_et_ce_qui_reste_inconnu():
    assert RELEVE["repere_eur"] == 150 and RELEVE["cartes"] == 2
    assert len(RELEVE["inconnus"]) >= 3
    composant = COMPOSANT.read_text("utf-8")
    for champ in ("repere_eur", "inconnus", "euro_en_dollars", "euro_du", "postes"):
        assert champ in composant, champ
    assert "<DevisCarte />" in PAGE.read_text("utf-8")


# --- Le guide -----------------------------------------------------------------------------

def test_le_guide_a_ses_etapes_dans_l_ordre():
    assert len(ETAPES) == len(SUJETS)
    for etape, sujet in zip(ETAPES, SUJETS):
        assert sujet in etape["titre"]


def test_la_page_montre_le_guide_apres_l_avertissement():
    texte = PAGE.read_text("utf-8")
    assert 0 < texte.index(":::danger") < texte.index("<CommanderPasAPas />")
    composant = COMPOSANT.read_text("utf-8")
    for signe in ("‹ Précédent", "Suivant ›", 'aria-live="polite"', "Non vérifié", "captures_du"):
        assert signe in composant


@pytest.mark.parametrize("ecran", ECRANS, ids=[s["titre"] for s in ECRANS])
def test_chaque_ecran_du_site_a_sa_capture_decrite_et_ses_mots_expliques(ecran):
    if not ecran["sur_le_site"]:
        return
    assert ecran.get("mots") or ecran.get("reglages"), "les termes anglais à l’écran sont expliqués"
    assert (CAPTURES / f"{ecran['image']}.webp").is_file()
    assert ecran["alt"]


def test_les_captures_sont_datees_et_toutes_utilisees():
    assert re.fullmatch(DATE, GUIDE["captures_du"])
    assert all(re.fullmatch(DATE, s["capture_du"]) for s in ECRANS if "capture_du" in s)
    assert {f.stem for f in CAPTURES.iterdir()} == {s["image"] for s in ECRANS if "image" in s}
    assert sum(f.stat().st_size for f in CAPTURES.iterdir()) < 2_500_000


def test_ce_qui_vient_apres_un_paiement_est_dit_non_verifie():
    assert all(s["verifie"] is False for s in ETAPES[-1]["ecrans"])


def test_chaque_terme_en_gras_est_explique_dans_son_etape():
    for etape in ETAPES:
        connus = " ".join(m[0] for s in etape["ecrans"] for m in s.get("mots", []))
        connus += " ".join(f"{r[0]} {r[1]}" for s in etape["ecrans"] for r in s.get("reglages", []))
        for ecran in etape["ecrans"]:
            for texte in _textes(ecran):
                for terme in re.findall(r"\*\*(.+?)\*\*", texte):
                    assert terme in connus, f"{etape['titre']} : « {terme} » n’est pas expliqué"


def test_chaque_reglage_a_sa_valeur_ou_ne_pas_toucher():
    circuit, assemblage = _reglages(3), _reglages(4)
    assert not [nom for nom in REGLAGES_CIRCUIT if nom not in circuit]
    assert not [nom for nom in REGLAGES_ASSEMBLAGE if nom not in assemblage]
    assert circuit["Surface Finish"] == "HASL(with lead)"
    assert [assemblage[c] for c in ("PCBA Type", "Assembly Side", "PCBA Qty")] == ["Economic", "Top Side", "2"]
    assert all([*circuit.values(), *assemblage.values()])
    assert sum(v.startswith(NE_PAS_TOUCHER) for v in circuit.values()) > 20


def test_le_guide_cite_les_vrais_fichiers():
    texte = " ".join(t for s in ECRANS for t in _textes(s))
    cites = set(re.findall(r"`(eumaios-[\w.-]+)`", texte))
    assert cites == {fabrication.GERBERS, fabrication.COMPOSANTS, fabrication.POSITIONS}


def test_le_guide_dit_quoi_faire_d_une_rupture_et_d_une_puce_mal_posee():
    textes = " ".join(t for s in ETAPES[6]["ecrans"] for t in _textes(s))
    assert "**Pièce en rupture**" in textes and "**Puce mal posée**" in textes


def test_rien_du_guide_ne_porte_de_donnee_personnelle():
    textes = DONNEES.read_text("utf-8") + COMPOSANT.read_text("utf-8")
    assert not re.search(r"[\w.+-]+@[\w-]+\.\w{2,}", textes)  # e-mail
    # Les numéros de projet et de commande du fabricant portent celui du client.
    assert not re.search(r"\b[WY]\d*-\d{6,}|SMT0\d{8,}", textes)
    for capture in CAPTURES.iterdir():
        octets = capture.read_bytes()
        assert octets[:4] == b"RIFF" and b"EXIF" not in octets and b"XMP " not in octets
