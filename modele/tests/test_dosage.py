"""Ce que le bloc de dosage garantit, vérifié sur sa géométrie."""

import math
from dataclasses import replace

import FreeCAD
import pytest

from distributeur import dosage, sources
from distributeur.dosage import bac, bec, interieur_bac, pignon, sortie_bec, taquets
from distributeur.impression import cotes_mm, fiche_impression, part_mince, se_polit, tient_dans_la_machine
from distributeur.corps import rayon_reservoir
from distributeur.modele import bloc_seul, construire
from distributeur.piece import PA12, boite, cylindre
from distributeur.socle import angles_gamelles
from parametres import CAPTEUR_POIDS_MAX_G, CROQUETTES_KG_PAR_LITRE, PARAMETRES, PAROI_MIN_MM

P, D = PARAMETRES, PARAMETRES.dosage


@pytest.fixture(scope="module")
def modele():
    return construire(P)


def _touche(modele, formes, sauf):
    """Les pièces du modèle, hors `sauf`, que l’une des formes traverse."""
    trouvees = set()
    for piece in modele.pieces:
        if piece.designation in sauf or piece.nom in sauf:
            continue
        b = piece.forme.BoundBox
        for forme in formes:
            if b.intersect(forme.BoundBox) and piece.forme.common(forme).Volume > 1:
                trouvees.add(piece.nom)
                break
    return sorted(trouvees)


def _trajet(forme, *etapes, pas=6.0):
    """La forme à chaque pas d’un trajet : une suite de déplacements droits."""
    depart = FreeCAD.Vector(0, 0, 0)
    positions = []
    for etape in etapes:
        fin = depart + FreeCAD.Vector(*etape)
        n = max(1, math.ceil((fin - depart).Length / pas))
        for i in range(n + 1):
            copie = forme.copy()
            copie.translate(depart + (fin - depart) * (i / n))
            positions.append(copie)
        depart = fin
    return positions


def _piece(modele, designation):
    return modele.piece(f"{designation} 1")


# --- Les cotes retenues -----------------------------------------------------------


def test_les_pieces_au_contact_ont_les_cotes_retenues(modele):
    assert dosage.diametre_bec() == 70
    assert dosage.carter_retenu() == (65, 42)
    assert dosage.roue_retenue() == (25, 40, 6)
    roue = _piece(modele, "Palettes souples").forme
    assert len(roue.Solids) == 6 == len(angles_gamelles(P))
    # Une palette frôle le carter sans l’écraser ; une croquette de 22 mm tient entre ses nervures et lui.
    nervure = 25 + 6
    assert 65 - nervure > 22


def test_les_composants_du_bloc_ont_les_cotes_de_leurs_fiches(modele):
    def cotes(designation):
        b = _piece(modele, designation).forme.BoundBox
        return sorted(round(c, 1) for c in (b.XLength, b.YLength, b.ZLength))

    for designation, id_ in (("Moteur du bec", "moteur-bec"), ("Moteur de bascule", "moteur-bascule"),
                             ("Contact de bascule", "fin-bascule"), ("Contact « doseur en place »", "fin-bascule"),
                             ("Capteur de poids", "capteur-poids")):
        assert cotes(designation) == sorted(sources.cotes(id_)), designation


def test_les_vis_du_moteur_n_entrent_pas_de_plus_de_3_mm(modele):
    vis = _piece(modele, "Vis du moteur du doseur").forme.BoundBox
    assert 2 <= vis.XMax - (D.joue_droite + 5) <= 3


# --- Le bec -----------------------------------------------------------------------


def test_le_bec_tourne_sur_toute_sa_course_sans_rien_toucher(modele):
    """Avec son pignon, qui tourne en sens inverse : les dents s’engrènent."""
    demi = int(sources.course_du_bec() / 2)
    assert demi >= max(angles_gamelles(P))
    # Le pignon a pour axe celui du moteur : seul le bec le rencontre.
    sauf = ("Bec", "Pignon du bec")
    for angle in sorted({-demi, demi, *angles_gamelles(P), *range(-demi, demi + 1, 11)}):
        tourne = bec(P, angle)
        assert _touche(modele, [tourne], sauf) == [], angle
        assert tourne.common(pignon(P, angle)).Volume < 1, angle


def test_le_pignon_et_la_couronne_s_engrenent():
    """Un pignon qui ne suit pas le bec le bloque : les dents se croisent bien."""
    assert bec(P, 3.75).common(pignon(P, 0)).Volume > 1


def test_seul_le_bout_du_bec_depasse_du_cone_fixe(modele):
    b = _piece(modele, "Bec").forme
    cache = b.common(boite(-400, 400, -400, 400, P.jupe_bas, 600))
    assert sortie_bec(P)[1] > P.jupe_bas - 75
    assert cache.Volume / b.Volume > 0.7
    cone = cylindre(P.jupe_rayon_bas - P.jupe_epaisseur, P.jupe_bas, 600)
    assert cache.cut(cone).Volume < 1


# --- La pesée ---------------------------------------------------------------------


def test_le_bac_contient_un_versement_sans_deborder():
    """250 g, plus une poche tombée en trop, 5 mm sous le bord."""
    haut = D.pesee_axe - dosage.pivot_bac(P) + D.bac_hauteur
    utile = interieur_bac(P).common(boite(-200, 200, -200, 200, 0, haut - 5)).Volume / 1e6
    assert utile * CROQUETTES_KG_PAR_LITRE * 1000 > D.versement_g


def test_le_bac_bascule_sans_rien_toucher(modele):
    """Le palonnier tourne avec lui."""
    for degres in range(0, int(D.bascule) + 1, 5):
        assert _touche(modele, [bac(P, degres)], ("Bac de la pesée", "Palonnier de bascule")) == [], degres
    assert D.bascule < 170  # la course du SER0030, son remplaçant


def test_le_bac_se_vide_dans_l_entonnoir_puis_dans_le_bec():
    assert D.bascule - 90 >= 45  # la pente de sa paroi, une fois basculé
    r, haut = D.bac_largeur / 2, D.bac_hauteur - dosage.pivot_bac(P)

    def levre(y, degres):
        b = math.radians(degres)
        return y * math.cos(b) - haut * math.sin(b), y * math.sin(b) + haut * math.cos(b)

    # La lèvre qui verse reste au-dessus de l’entonnoir pendant toute la bascule.
    for degres in range(0, int(D.bascule) + 1, 5):
        y, _ = levre(-r, degres)
        assert -D.entonnoir_avant < y < D.entonnoir_arriere, degres
    assert levre(-r, D.bascule)[1] < levre(r, D.bascule)[1] < 10
    assert -D.entonnoir_avant < levre(r, D.bascule)[0]
    assert D.bac_longueur / 2 - D.paroi < D.entonnoir_demi_largeur
    # L’entonnoir finit dans le col du bec, sur son axe.
    assert D.entonnoir_sortie + D.paroi < D.bec_col
    assert dosage.entonnoir(P).BoundBox.ZMin < bec(P).BoundBox.ZMax


def test_ce_que_porte_le_capteur_reste_sous_1_kg(modele):
    charge = dosage.charge_pesee(P, modele.pieces)
    assert {p.designation for p in modele.pieces} >= set(dosage.PESES)
    assert charge.pieces_g > 100 and charge.croquettes_g == 250 and charge.choc_g > 0
    assert charge.total_g < CAPTEUR_POIDS_MAX_G


def test_ce_qui_est_pese_ne_touche_rien_d_autre_que_le_capteur(modele):
    """Un frottement fausserait la pesée : 1 mm de vide au moins, partout."""
    for nom in dosage.PESES:
        forme = _piece(modele, nom).forme
        for autre in modele.pieces:
            if autre.designation in (*dosage.PESES, "Capteur de poids"):
                continue
            b = forme.BoundBox
            b.enlarge(1)
            if b.intersect(autre.forme.BoundBox):
                assert forme.distToShape(autre.forme)[0] >= 1, (nom, autre.nom)


# --- Sortir ce qui se lave, sans outil ------------------------------------------------


SANS_PORTE = ("Porte arrière", "Ergots de la porte", "Aimants de la porte", "Loquet de la porte", *dosage.LOQUETS, *(f"Vis du {n[0].lower()}{n[1:]}" for n in dosage.LOQUETS[:2]))


def test_le_doseur_sort_par_la_porte_et_quitte_son_moteur(modele):
    sauf = (*SANS_PORTE, *dosage.DOSEUR_AMOVIBLE)
    for nom in dosage.DOSEUR_AMOVIBLE:
        trajet = _trajet(_piece(modele, nom).forme, (-D.doseur_glisse, 0, 0), (0, 340, 0))
        # Les palettes dépassent sous le carter : souples, elles plient en passant sur la tablette.
        souple = ("Tablette du doseur",) if nom == "Palettes souples" else ()
        assert _touche(modele, trajet, (*sauf, *souple)) == [], nom
    palettes, tablette = _piece(modele, "Palettes souples").forme, _piece(modele, "Tablette du doseur").forme
    assert tablette.BoundBox.ZMax - palettes.BoundBox.ZMin < D.palette[1] / 3


def test_sans_glisser_d_abord_le_doseur_reste_pris_par_son_moteur(modele):
    trajet = _trajet(_piece(modele, "Roue du doseur").forme, (0, 20, 0))
    assert "Entraîneur du doseur 1" in _touche(modele, trajet, dosage.DOSEUR_AMOVIBLE)


def test_les_loquets_retiennent_le_doseur(modele):
    carter = _piece(modele, "Carter du doseur").forme
    assert "Loquet gauche du doseur 1" in _touche(modele, _trajet(carter, (-5, 0, 0)), dosage.DOSEUR_AMOVIBLE)
    assert "Loquet arrière du doseur 1" in _touche(modele, _trajet(carter, (0, 5, 0)), dosage.DOSEUR_AMOVIBLE)


def test_le_contact_doseur_en_place_suit_le_doseur(modele):
    """Le levier du microrupteur, non dessiné, comble environ 10 mm."""
    contact = _piece(modele, "Contact « doseur en place »").forme
    carter = _piece(modele, "Carter du doseur").forme
    en_place = contact.distToShape(carter)[0]
    assert 8 < en_place < 13
    retire = carter.copy()
    retire.translate(FreeCAD.Vector(-D.doseur_glisse, 0, 0))
    assert contact.distToShape(retire)[0] > en_place + 10


def test_le_bac_puis_l_entonnoir_sortent_par_la_porte(modele):
    sauf = (*SANS_PORTE, "Bac de la pesée")
    trajet = _trajet(_piece(modele, "Bac de la pesée").forme, (0, 0, D.bac_levee), (0, 340, 0))
    assert _touche(modele, trajet, sauf) == []
    trajet = _trajet(_piece(modele, "Entonnoir du bec").forme, (0, 0, 45), (0, 340, 0))
    assert _touche(modele, trajet, (*sauf, "Entonnoir du bec")) == []


def test_le_bec_descend_quand_on_tourne_ses_taquets(modele):
    """Une gamelle retirée, le bec tourné au-dessus de sa place."""
    angle = angles_gamelles(P)[3]
    a = math.radians(angle)
    sortie = (500 * math.sin(a), -500 * math.cos(a), 0)
    sauf = ("Bec", "Gamelle 4", "Taquet du bec", "Pignon du bec")
    trajet = _trajet(bec(P, angle), (0, 0, -190), sortie, pas=25)
    assert _touche(modele, trajet, sauf) == []
    assert all(f.common(taquets(P, ouverts=True)).Volume < 1 for f in trajet)
    assert all(f.common(pignon(P, angle)).Volume < 1 for f in _trajet(bec(P, angle), (0, 0, -8), pas=4))  # les dents glissent
    # Fermés, ils le retiennent.
    assert _trajet(bec(P, angle), (0, 0, -3))[-1].common(taquets(P)).Volume > 1


def test_le_bloc_entre_par_le_haut_du_corps(modele):
    """Sans le réservoir, ni le bec qui se pose ensuite par-dessous."""
    passage = rayon_reservoir(P, P.anneau_porteur_bas + P.anneau_epaisseur)
    for piece in modele.groupe(dosage.GROUPE):
        if piece.designation == "Bec":
            continue
        points, _ = piece.forme.tessellate(0.5)
        assert max(math.hypot(q.x, q.y) for q in points) < passage, piece.nom
        bas = [math.hypot(q.x, q.y) for q in points if q.z < dosage.dessus_fond(P) - 0.01]
        assert max(bas, default=0) < P.fond_passage, piece.nom


def test_la_tremie_prend_toute_la_sortie_du_reservoir():
    jeu = P.reservoir_bas - dosage.haut_tremie(P)
    assert 1 <= jeu <= 5  # moins que la plus petite croquette (6,8 mm)
    assert D.tremie_rayon >= P.reservoir_sortie / 2
    pente = math.degrees(math.atan(D.tremie_hauteur / (D.tremie_rayon - dosage.carter_retenu()[1])))
    assert pente > 58


# --- Les replis ---------------------------------------------------------------------


def test_chaque_remplacant_a_sa_place(modele):
    places = dosage.places_de_repli(P)
    attendus = {r["reference"] for id_ in ("moteur-doseur", "moteur-bec", "moteur-bascule", "capteur-poids",
                                           "convertisseur-poids") for r in sources.composant(id_)["remplacants"]}
    assert set(places) == attendus
    for reference, (forme, remplacees) in places.items():
        assert _touche(modele, [forme], remplacees) == [], reference


# --- L’impression ---------------------------------------------------------------------


def test_chaque_piece_imprimee_respecte_la_paroi_et_la_taille_du_fabricant(modele):
    imprimees = [p for p in modele.pieces if p.imprimee]
    assert {"Roue du doseur", "Carter du doseur", "Bac de la pesée", "Bec"} <= {p.designation for p in imprimees}
    for piece in imprimees:
        assert tient_dans_la_machine(piece), piece.nom
        assert part_mince(piece, PAROI_MIN_MM) < 0.03, piece.nom


def test_chaque_piece_au_contact_des_croquettes_se_polit(modele):
    # Le bec, refusé au polissage par Sculpteo le 18 décembre 2026 : 251 mm de haut pour 250.
    alimentaires = [p for p in modele.pieces if p.imprimee and p.materiau == PA12]
    assert "Bec" in {p.designation for p in alimentaires}
    for piece in alimentaires:
        assert se_polit(piece), (piece.nom, [round(c, 1) for c in cotes_mm(piece)])


def test_une_paroi_trop_mince_est_trouvee(modele):
    fin = construire(replace(P, dosage=replace(D, paroi=1.0)))
    assert part_mince(_piece(fin, "Bac de la pesée"), PAROI_MIN_MM) > 0.5


def test_les_pieces_estimees_sont_plus_legeres_que_prevu(modele):
    f = fiche_impression(modele)
    assert f["total_estime_cm3"] == 64 + 159 + 109 + 113
    assert f["dessine_des_estimees_cm3"] < f["total_estime_cm3"]
    assert {p["designation"] for p in f["pieces"]} == {p.designation for p in modele.pieces if p.imprimee}


# --- La vue du bloc seul ------------------------------------------------------------


def test_le_bloc_seul_range_toutes_ses_pieces_par_fonction(modele):
    seul = bloc_seul(modele)
    assert seul.groupes() == list(dosage.SOUS_GROUPES)
    assert sorted(p.nom for g in seul.groupes() for p in seul.groupe(g)) == sorted(
        p.nom for p in modele.groupe(dosage.GROUPE))
