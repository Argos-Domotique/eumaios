"""La notice de montage du distributeur : chaque pièce et chaque vis posée une fois, une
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

from distributeur import assemblage, dosage
from distributeur.chiffrage import CAT_BOIS, COMPLET, COMPOSANTS, MATIERES, QUINCAILLERIE, chiffrer
from distributeur.fabrication import elements
from distributeur.modele import construire
from distributeur.notice import ETAPES, SECHAGES, PieceOubliee, VisOubliee, emplacements, nom_image, notice, poser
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
    return chiffrer(modele, table_versionnee(), COMPLET)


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


def test_chaque_piece_est_posee_une_seule_fois(modele, posees):
    assert sorted(p.nom for x in posees for p in x.nouvelles) == sorted(p.nom for p in modele.pieces)


def test_a_la_fin_tout_est_reuni_dans_le_meuble(modele, posees):
    """Rien ne reste sur l’établi."""
    derniere = posees[-1]
    assert not derniere.autres
    assert {p.nom for p in (*derniere.deja_posees, *derniere.en_valeur, *derniere.nouvelles)} == {p.nom for p in modele.pieces}


def test_une_piece_ou_une_vis_oubliee_est_refusee(modele):
    for oubliee in ("Palonnier de bascule", "Vis des taquets", "Vis de la carte", "Plinthe", "Patin"):
        etapes = [replace(e, sous_etapes=tuple(
            replace(s, pieces=tuple(p for p in s.pieces if p != oubliee)) for s in e.sous_etapes)) for e in ETAPES]
        with pytest.raises(PieceOubliee, match=oubliee):
            poser(modele, etapes)


def test_une_piece_posee_deux_fois_ou_inconnue_est_refusee(modele):
    double = [*ETAPES, replace(ETAPES[-1], sous_etapes=(replace(ETAPES[-1].sous_etapes[0], pieces=("Bec",)),))]
    with pytest.raises(ValueError, match="Bec"):
        poser(modele, double)


def test_une_vis_a_bois_oubliee_est_refusee(modele):
    for oublie in (assemblage.PLATINE, assemblage.PIED, assemblage.CAISSE_SOCLE):
        etapes = [replace(e, sous_etapes=tuple(
            replace(s, joint="" if s.joint == oublie else s.joint) for s in e.sous_etapes)) for e in ETAPES]
        with pytest.raises(VisOubliee, match=oublie):
            poser(modele, etapes)


def test_toute_la_quincaillerie_achetee_sert(chiffrage, contenu):
    """Vis, écrous, vis du bois que le modèle ne dessine pas, aimants, loquets, patins…"""
    utilisee = Counter()
    for s in _sous_etapes(contenu):
        for q in s["visserie"]:
            utilisee[q["reference"]] += q["quantite"]
        for p in s["pieces"]:
            for r in p["references"]:
                if not r.startswith(("VIS", "ECROU")):
                    utilisee[r] += p["quantite"]
    achetee = {l.reference: l.besoin for l in chiffrage.lignes if l.categorie == QUINCAILLERIE}
    assert {r: n for r, n in utilisee.items() if r in achetee} == achetee
    assert len(achetee) > 20 and not set(MATIERES) & set(achetee)


def test_la_colle_la_peinture_et_l_abrasif_servent(chiffrage, contenu):
    fournitures = {f["reference"] for s in _sous_etapes(contenu) for f in s["fournitures"]}
    assert fournitures == {l.reference for l in chiffrage.lignes
                           if l.categorie == CAT_BOIS and not l.pieces and not l.reference.startswith("DECOUPE")} | {"PASSE-CABLE"}


def test_chaque_finition_a_son_etape_et_son_temps_de_sechage_source(contenu):
    for titre in ("Poncer", "Peindre", "Vernir"):
        assert any(s["titre"].startswith(titre) for s in _sous_etapes(contenu)), titre
    assert any(s["titre"].startswith("Coller") for s in _sous_etapes(contenu))
    assert set(SECHAGES) == {"COLLE-BOIS", "PEINTURE", "VERNIS"}
    for sechage in SECHAGES.values():
        assert re.search(r"\d+ h", sechage.texte) and sechage.lien.startswith("https://")
    for s in _sous_etapes(contenu):
        for f in s["fournitures"]:
            assert (f["sechage"] != "") == (f["reference"] in SECHAGES), f
    # Aucun temps n’est publié pour ce pot de peinture : la notice le dit.
    assert "pas publié" in SECHAGES["PEINTURE"].texte


def test_chaque_piece_posee_renvoie_a_sa_ligne_d_achat(chiffrage, contenu):
    references = {l.reference for l in chiffrage.lignes}
    for s in _sous_etapes(contenu):
        for p in s["pieces"]:
            assert p["references"] and set(p["references"]) <= references, p


# --- Le montage est possible ---------------------------------------------------------


def _volume_commun(a, b):
    return a.common(b).Volume if a.BoundBox.intersect(b.BoundBox) else 0


def test_chaque_vis_est_sur_les_pieces_qu_elle_tient(modele):
    for piece in modele.pieces:
        assert bool(piece.fixations) == (piece.designation.startswith("Vis ")
                                         or piece.designation in ("Patin", "Bride du câble")), piece.nom
        for reference, f in emplacements(piece):
            point = FreeCAD.Vector(*f.point)
            assert any(v.isInside(point, 0.01, True) for v in piece.forme.Solids), (piece.nom, reference)
            assert abs(sum(c * c for c in f.sens) - 1) < 1e-9


def _tige(reference, f):
    rayon = float(re.search(r"([\d,]+)x", reference)[1].replace(",", ".")) / 2
    return Part.makeCylinder(rayon, f.longueur, FreeCAD.Vector(*f.point), FreeCAD.Vector(*f.sens))


def test_les_vis_a_bois_prennent_dans_les_deux_panneaux_et_rien_d_autre(modele):
    """Elles ne sont pas dans le modèle : les panneaux se percent au montage."""
    panneaux = {e.nom: e.forme for e in elements(modele)}
    fabriquees = {e.piece for e in elements(modele)}
    # Panneau par panneau ; les pièces du commerce, telles quelles. Les patins et les brides se posent après.
    obstacles = [*panneaux.items(), *((p.nom, p.forme) for p in modele.pieces if p.designation not in fabriquees)]
    for j in assemblage.joints(PARAMETRES):
        assert set(j.pieces) <= set(panneaux), j.pieces
        for f in j.places:
            tige = _tige(j.reference, f)
            communs = {nom: v for nom, forme in obstacles if (v := _volume_commun(forme, tige)) > 1}
            assert set(communs) == set(j.pieces), (j.assemblage, f, communs)
            assert sum(communs.values()) == pytest.approx(tige.Volume, rel=0.01), (j.assemblage, f)


def test_deux_vis_ne_se_rencontrent_pas(modele):
    tiges = [(j.assemblage, f, _tige(j.reference, f)) for j in assemblage.joints(PARAMETRES) for f in j.places]
    tiges += [(p.nom, f, _tige(r, f)) for p in modele.pieces for r, f in emplacements(p) if r.startswith("VIS-BOIS")]
    for i, (a, fa, ta) in enumerate(tiges):
        for b, fb, tb in tiges[i + 1:]:
            if ta.BoundBox.intersect(tb.BoundBox):
                assert ta.distToShape(tb)[0] > 1, (a, fa, b, fb)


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


def test_le_bec_se_monte_en_dernier_sur_le_bloc(posees):
    """Le bloc entre dans le corps sans lui : il se pose ensuite."""
    derniere = [x for x in posees if any(p.groupe == dosage.GROUPE for p in x.nouvelles)][-1]
    assert [p.designation for p in derniere.nouvelles] == ["Bec", "Taquet du bec", "Vis des taquets"]


def _apporte(posees, designation):
    return next(x for x in posees if any(p.designation == designation for p in x.reunies))


def test_le_bloc_entre_dans_le_corps_tel_qu_il_a_ete_monte(modele, posees):
    """Entier, d’un seul coup, par le haut ; seul le bec s’ôte, puis revient par-dessous."""
    x = _apporte(list(reversed(posees)), "Platine")
    assert {p.nom for p in x.reunies} == {p.nom for p in modele.groupe(dosage.GROUPE)} and not x.nouvelles
    sans_bec = [p for p in x.reunies if p.designation != "Bec"]
    assert _glisse(sans_bec, x.deja_posees, [(0, 0, z) for z in range(0, 841, 40)]) == set()
    autres = [p for p in (*x.deja_posees, *sans_bec) if p.designation not in ("Taquet du bec", "Vis des taquets")]
    bec = [p for p in x.reunies if p.designation == "Bec"]
    trajet = [(0, 0, -z) for z in range(0, 191, 10)] + [(0, -y, -190) for y in range(0, 501, 25)]
    assert _glisse(bec, autres, trajet) == set()


def _pose(posees, designation):
    return next(x for x in posees if any(p.designation == designation for p in x.nouvelles))


def test_chaque_piece_du_meuble_arrive_a_sa_place(posees):
    """Avec ce qui est déjà monté à ce moment-là."""
    haut = [(0, 0, z) for z in range(0, 481, 20)]
    arriere = [(0, y, 0) for y in range(0, 401, 10)]
    for designation, trajet in (
            ("Réservoir", haut), ("Joint du réservoir", haut), ("Batterie", arriere), ("Carte", arriere),
            ("Lest", arriere), ("Plinthe", [(0, 0, 0), (0, 40, 0)] + [(0, y, 0) for y in range(50, 301, 25)]),
            ("Bidon d’eau", haut), ("Trappe", arriere)):
        x = _pose(posees, designation)
        mobiles = [p for p in x.nouvelles  # les vis se vissent une fois la pièce en place
                   if p.designation not in ("Aimants de la trappe", "Loquet de la trappe") and not p.designation.startswith("Vis ")]
        assert _glisse(mobiles, x.deja_posees, trajet) == set(), designation
    for designation, trajet in (("Caisse de l’eau", haut),
                                 ("Couvercle de l’eau", [(0, 0, 0), (0, 0, 14)] + [(0, y, 14) for y in range(20, 401, 20)])):
        x = _apporte(posees, designation)
        assert _glisse(x.reunies, x.deja_posees, trajet) == set(), designation


def test_le_corps_se_ferme_apres_ce_qu_il_cache(posees):
    rang = {p.designation: i for i, x in enumerate(posees) for p in (*x.nouvelles, *x.reunies)}
    assert rang["Peau du corps"] < rang["Platine"] < rang["Réservoir"] < rang["Couvercle"]
    assert rang["Bouton"] < rang["Réservoir"]  # son écrou se serre de l’intérieur
    assert rang["Câble 18 V"] < rang["Carte"]
    assert max(rang["Lest"], rang["Plinthe"]) < rang["Gamelle d’eau"]


# --- La mise en place --------------------------------------------------------------------


def test_la_mise_en_place_dit_ou_tourner_l_arriere_et_comment_proteger_le_cable(contenu):
    etape = contenu["etapes"][-1]
    assert etape["titre"] == "Mettre en place"
    texte = " ".join(t for s in etape["sous_etapes"] for t in (*s["consignes"], *s["cables"]))
    assert re.search(r"arrière vers un mur", texte) and "80 cm" in texte and "boire" in texte
    assert "passe-câble" in texte and "2 m" in texte
    assert "PASSE-CABLE" in {f["reference"] for s in etape["sous_etapes"] for f in s["fournitures"]}
    assert "lest" in texte.lower()


# --- Les images ------------------------------------------------------------------------


def test_chaque_sous_etape_a_son_image_qui_distingue_ce_qu_on_pose(posees, images, contenu):
    assert [s["image"] for s in _sous_etapes(contenu)] == list(images)
    for x in posees:
        svg = images[nom_image(x)]
        if x.sous_etape.masque:  # ce qui manque à l’image est dit
            assert "dessinée sans" in " ".join(x.sous_etape.consignes), nom_image(x)
            assert {d for d in x.sous_etape.masque} <= {p.designation for p in x.deja_posees}, nom_image(x)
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
    a_fil = {n for n, id_ in COMPOSANTS.items() if id_.startswith((
        "moteur", "fin-bascule", "capteur", "niveau", "batterie", "bouton", "voyant", "rallonge"))}
    vus = set()
    for s in _sous_etapes(contenu):
        ici = {p["designation"] for p in s["pieces"]} & a_fil
        vus |= ici
        if ici:
            assert s["cables"], s["image"]
    assert vus == a_fil


def test_la_carte_dit_ou_elle_va_sans_etre_branchee(contenu):
    s = next(s for s in _sous_etapes(contenu) if "Carte" in {p["designation"] for p in s["pieces"]})
    assert s["cables"]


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
            for f in s["fournitures"]:
                assert f["sechage"] in texte


def test_la_page_publie_la_notice_et_dit_que_rien_n_est_essaye():
    page = (DEPOT / "docs/distributeur/monter-le-distributeur.mdx").read_text("utf-8")
    assert "NoticeMontage" in page and "n’a pas été essayé" in page
    composant = (DEPOT / "docs-site/src/components/NoticeMontage.tsx").read_text("utf-8")
    assert "guide-montage" in page and "branchement" in page  # ce que la notice définitive ajoutera
    assert "static/distributeur/notice.json" in composant and "notice-de-montage.pdf" in composant


def test_un_element_svg_inconnu_est_refuse_plutot_qu_oublie():
    svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><ellipse cx="5" cy="5"/></svg>'
    with pytest.raises(ValueError):
        dessiner_svg(svg, 0, 0, 10)
