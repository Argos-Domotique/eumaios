"""La notice de montage du bloc de dosage : chaque pièce et chaque vis posée une fois, une
image par sous-étape où ce qu’on pose se distingue, les câbles situés, le montage
possible dans cet ordre, et la même notice en PDF A4."""

import json
import re
from collections import Counter
from dataclasses import replace
from pathlib import Path

import FreeCAD
import Part
import pytest

from distributeur import dosage
from distributeur.chiffrage import BLOC, BOIS_, COMPOSANTS, QUINCAILLERIE, chiffrer
from distributeur.modele import construire
from distributeur.notice import ETAPES, PieceOubliee, emplacements, nom_image, notice, poser, vis_du_chassis
from distributeur.notice_image import COULEUR, GRIS, image
from distributeur.notice_pdf import dessiner_svg, notice_pdf
from distributeur.pdf import A4_PORTRAIT
from distributeur.prix import table_versionnee
from lecture_pdf import formats, textes, verifier_structure
from parametres import PARAMETRES

DEPOT = Path(__file__).resolve().parents[2]
PUBLIES = DEPOT / "docs-site" / "static" / "distributeur"
D = PARAMETRES.dosage


@pytest.fixture(scope="module")
def modele():
    return construire(PARAMETRES)


@pytest.fixture(scope="module")
def chiffrage(modele):
    return chiffrer(modele, table_versionnee(), BLOC)


@pytest.fixture(scope="module")
def posees(modele):
    return poser(modele)


@pytest.fixture(scope="module")
def contenu(modele, chiffrage, posees):
    return notice(modele, chiffrage, posees)


@pytest.fixture(scope="module")
def images(posees):
    return {nom_image(x): image(x) for x in posees}


def _sous_etapes(contenu):
    return [s for e in contenu["etapes"] for s in e["sous_etapes"]]


# --- Rien n’est oublié ------------------------------------------------------------


def test_chaque_piece_du_bloc_est_posee_une_seule_fois(modele, posees):
    assert sorted(p.nom for x in posees for p in x.nouvelles) == sorted(
        p.nom for p in modele.groupe(dosage.GROUPE))


def test_une_piece_ou_une_vis_oubliee_est_refusee(modele):
    for oubliee in ("Palonnier de bascule", "Vis des taquets"):
        etapes = [replace(e, sous_etapes=tuple(
            replace(s, pieces=tuple(p for p in s.pieces if p != oubliee)) for s in e.sous_etapes)) for e in ETAPES]
        with pytest.raises(PieceOubliee, match=oubliee):
            poser(modele, etapes)


def test_une_piece_posee_deux_fois_ou_inconnue_est_refusee(modele):
    double = [*ETAPES, replace(ETAPES[-1], sous_etapes=(replace(ETAPES[-1].sous_etapes[0], pieces=("Bec",)),))]
    with pytest.raises(ValueError, match="Bec"):
        poser(modele, double)


def test_toute_la_visserie_achetee_pour_le_bloc_sert(chiffrage, contenu):
    """Vis, écrous, et les vis du bois que le modèle ne dessine pas."""
    utilisee = Counter()
    for s in _sous_etapes(contenu):
        for q in s["visserie"]:
            utilisee[q["reference"]] += q["quantite"]
    assert utilisee == {l.reference: l.besoin for l in chiffrage.lignes if l.categorie == QUINCAILLERIE}


def test_la_colle_la_peinture_et_l_abrasif_servent(chiffrage, contenu):
    fournitures = {f["reference"] for s in _sous_etapes(contenu) for f in s["fournitures"]}
    assert fournitures == {l.reference for l in chiffrage.lignes
                           if l.categorie == BOIS_ and not l.pieces and not l.reference.startswith("DECOUPE")}


def test_chaque_piece_posee_renvoie_a_sa_ligne_d_achat(chiffrage, contenu):
    references = {l.reference for l in chiffrage.lignes}
    for s in _sous_etapes(contenu):
        for p in s["pieces"]:
            assert p["references"] and set(p["references"]) <= references, p


# --- Le montage est possible ---------------------------------------------------------


def _volume_commun(a, b):
    return a.common(b).Volume if a.BoundBox.intersect(b.BoundBox) else 0


def test_chaque_vis_est_sur_les_pieces_qu_elle_tient(modele):
    for piece in modele.groupe(dosage.GROUPE):
        if not piece.designation.startswith("Vis "):
            assert not piece.fixations
            continue
        for reference, f in emplacements(piece):
            point = FreeCAD.Vector(*f.point)
            assert any(v.isInside(point, 0.01, True) for v in piece.forme.Solids), (piece.nom, reference)
            assert abs(sum(c * c for c in f.sens) - 1) < 1e-9


def test_les_vis_du_chassis_prennent_dans_les_deux_pieces_et_rien_d_autre(modele):
    """Elles ne sont pas dans le modèle : les panneaux se percent au montage."""
    pieces = modele.groupe(dosage.GROUPE)
    for noms, places in vis_du_chassis(PARAMETRES).items():
        for f in places:
            tige = Part.makeCylinder(1.75, f.longueur, FreeCAD.Vector(*f.point), FreeCAD.Vector(*f.sens))
            touchees = {p.designation for p in pieces if _volume_commun(p.forme, tige) > 1}
            assert touchees == set(noms), f
            assert sum(_volume_commun(p.forme, tige) for p in pieces) == pytest.approx(tige.Volume, rel=0.01), f


def _glisse(pieces, obstacles, deplacements):
    """Les obstacles rencontrés en venant de chaque déplacement jusqu’à la place."""
    touches = set()
    for dx, dy, dz in deplacements:
        for p in pieces:
            forme = p.forme.copy()
            forme.translate(FreeCAD.Vector(dx, dy, dz))
            touches |= {(p.nom, o.nom) for o in obstacles if _volume_commun(forme, o.forme) > 1}
    return touches


def _scene_avant(posees, designation):
    """Ce qui est déjà monté sur le châssis quand on pose cette pièce."""
    x = next(x for x in posees if any(p.designation == designation for p in x.nouvelles + x.reunies))
    return x, x.deja_posees


def test_la_pesee_entre_par_la_fenetre_de_la_joue_droite(posees):
    x = next(y for y in posees if any(p.designation == "Support de la pesée" for p in y.reunies))
    assert _glisse(x.reunies, x.deja_posees, [(d, 0, 0) for d in range(0, 240, 6)]) == set()


def test_l_entonnoir_puis_le_bac_entrent_par_l_arriere(posees):
    for designation, levee in (("Entonnoir du bec", 45), ("Bac de la pesée", D.bac_levee)):
        x, deja = _scene_avant(posees, designation)
        trajet = [(0, 0, levee * i / 4) for i in range(5)] + [(0, y, levee) for y in range(0, 260, 8)]
        assert _glisse(x.nouvelles, deja, trajet) == set(), designation


def test_le_doseur_entre_par_l_arriere_puis_glisse_sur_son_moteur(posees):
    x = next(x for x in posees if any(p.designation == "Carter du doseur" for p in x.reunies))
    trajet = [(-D.doseur_glisse * i / 4, 0, 0) for i in range(5)] + [(-D.doseur_glisse, y, 0) for y in range(0, 260, 8)]
    # Les loquets sont ouverts, et les palettes souples plient sur la tablette.
    obstacles = [p for p in x.deja_posees if p.designation not in dosage.LOQUETS
                 and not p.designation.startswith("Vis du loquet")]
    assert {a for a, b in _glisse(x.reunies, obstacles, trajet)} <= {"Palettes souples 1"}


def test_le_bec_se_monte_en_dernier_par_dessous(posees):
    """Le bloc entre dans le corps sans lui : il se pose ensuite."""
    derniere = [x for x in posees if x.nouvelles][-1]
    assert [p.designation for p in derniere.nouvelles] == ["Bec", "Taquet du bec", "Vis des taquets"]


# --- Les images ------------------------------------------------------------------------


def test_chaque_sous_etape_a_son_image_qui_distingue_ce_qu_on_pose(posees, images, contenu):
    assert [s["image"] for s in _sous_etapes(contenu)] == list(images)
    for x in posees:
        svg = images[nom_image(x)]
        if x.apercu:
            assert 'class="finie"' in svg
            continue
        assert re.search(rf'class="etape" stroke="{COULEUR}"', svg), nom_image(x)
        if x.deja_posees:
            assert re.search(rf'class="posee" stroke="{GRIS}"', svg), nom_image(x)
    assert COULEUR != GRIS


def test_l_image_nomme_et_compte_chaque_vis(contenu, images):
    for s in _sous_etapes(contenu):
        svg = images[s["image"]]
        dessinees = Counter()
        for nombre, reference in re.findall(r">(\d+) × ([A-Z][^<]+)</text>", svg):
            dessinees[reference] += int(nombre)
        assert dessinees == {q["reference"]: q["quantite"] for q in s["visserie"]}, s["image"]


def test_chaque_sous_etape_qui_pose_une_piece_donne_ses_cotes(contenu, images):
    for s in _sous_etapes(contenu):
        if s["pieces"] or s["visserie"]:
            assert s["cotes"], s["image"]
        for n, ligne in enumerate(s["cotes"], 1):
            assert re.search(r"\d", ligne), ligne
            assert f'class="cote" data-numero="{n}"' in images[s["image"]], (s["image"], n)


def test_une_cote_suit_le_modele(modele):
    """La même notice sur un modèle changé : la cote change avec lui."""
    autre = construire(replace(PARAMETRES, dosage=replace(D, platine_rayon=170)))

    def platine(m):
        return next(c.ligne for x in poser(m) for c in x.cotes if c.objet == "Platine")

    assert "330 mm" in platine(modele) and "340 mm" in platine(autre)


def test_une_image_est_toujours_la_meme(posees, images):
    x = next(x for x in posees if x.fixations)
    assert image(x) == images[nom_image(x)]


# --- Les câbles --------------------------------------------------------------------------


def test_chaque_moteur_et_chaque_capteur_dit_ou_va_son_cable(contenu):
    a_fil = {n for n, id_ in COMPOSANTS.items() if id_.startswith(("moteur", "fin-bascule", "capteur"))}
    vus = set()
    for s in _sous_etapes(contenu):
        ici = {p["designation"] for p in s["pieces"]} & a_fil
        vus |= ici
        if ici:
            assert s["cables"], s["image"]
    assert vus == a_fil


def test_les_cables_finissent_derriere_la_platine_sans_detailler_leur_branchement(contenu):
    cables = " ".join(c for s in _sous_etapes(contenu) for c in s["cables"])
    assert "arrière" in cables and "carte" in cables
    # Ni connecteur, ni borne, ni couleur de fil : ce sera guide-montage.
    assert not re.search(r"\bJ\d+\b|\bborne|\bfil (rouge|noir|vert|blanc|jaune)", cables)


# --- Le PDF --------------------------------------------------------------------------------


def test_le_pdf_a4_a_les_memes_etapes_que_la_page():
    contenu = json.loads((PUBLIES / "notice.json").read_text("utf-8"))
    images = {s["image"]: (PUBLIES / s["image"]).read_text("utf-8") for s in _sous_etapes(contenu)}
    octets = (PUBLIES / "notice-de-montage.pdf").read_bytes()
    assert octets == notice_pdf(contenu, images).octets()
    verifier_structure(octets)
    pages = formats(octets)
    assert pages == [pytest.approx(A4_PORTRAIT, abs=0.01)] * len(pages)
    assert len(re.findall(rb" cm 0 0 [\d.]+ [\d.]+ re W n", octets)) == len(images)
    texte = re.sub(r"\s+", " ", " ".join(textes(octets)))
    assert "n’a pas été essayé" in texte
    for e in contenu["etapes"]:
        assert e["titre"] in texte
        for s in e["sous_etapes"]:
            assert f"{e['numero']}.{s['numero']} — {s['titre']}" in texte
            for ligne in (*s["consignes"], *s["cables"]):
                assert ligne in texte, ligne
            for ligne in s["cotes"]:
                objet, _, reste = ligne.partition(" : ")
                assert objet in texte and reste in texte, ligne
            for p in s["pieces"]:
                assert f"{p['designation']} ({p['section']})" in texte
            for q in s["visserie"]:
                assert q["article"] in texte and q["reference"] in texte


def test_la_page_publie_la_notice_et_dit_que_rien_n_est_essaye():
    page = (DEPOT / "docs/distributeur/monter-le-distributeur.mdx").read_text("utf-8")
    assert "NoticeMontage" in page and "n’a pas été essayé" in page
    composant = (DEPOT / "docs-site/src/components/NoticeMontage.tsx").read_text("utf-8")
    assert "static/distributeur/notice.json" in composant and "notice-de-montage.pdf" in composant


def test_un_element_svg_inconnu_est_refuse_plutot_qu_oublie():
    svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><ellipse cx="5" cy="5"/></svg>'
    with pytest.raises(ValueError):
        dessiner_svg(svg, 0, 0, 10)
