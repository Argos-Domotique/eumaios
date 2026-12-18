"""Ce que le corps garantit : réservoir, couvercle, porte, carte et façade."""

import math

import FreeCAD
import pytest

from distributeur import assemblage, corps, sources
from distributeur.modele import construire
from distributeur.piece import PEINT, boite, cylindre
from distributeur.stabilite import volumes_l
from parametres import HAUTEUR_DE_REMPLISSAGE_MAX, PARAMETRES

P = PARAMETRES
COUVERCLES = ("Couvercle", "Pions du couvercle", "Verrou du couvercle", "Couvercle du réservoir", "Capteur de niveau",
              "Vis du capteur de niveau")
TRAPPE = ("Trappe", "Loquet de la trappe", "Aimants de la trappe")


@pytest.fixture(scope="module")
def modele():
    return construire(P)


def _touche(modele, forme, sauf):
    return sorted(p.nom for p in modele.pieces if p.designation not in sauf
                  and p.forme.BoundBox.intersect(forme.BoundBox) and p.forme.common(forme).Volume > 1)


def _deplace(forme, x=0.0, y=0.0, z=0.0):
    forme = forme.copy()
    forme.translate(FreeCAD.Vector(x, y, z))
    return forme


def _forme(modele, designation):
    return modele.piece(f"{designation} 1").forme


# --- Le réservoir -------------------------------------------------------------


def test_le_reservoir_est_la_cuve_retenue_et_contient_40_l(modele):
    cuve, forme = sources.reservoir(), _forme(modele, "Réservoir")
    corps_cuve = forme.common(boite(-500, 500, -30, 30, 0, 2000)).BoundBox
    assert corps_cuve.XLength == pytest.approx(cuve["diametreMm"] + 44, abs=1)  # avec ses anses
    assert forme.BoundBox.YLength == pytest.approx(cuve["diametreMm"], abs=1)
    assert 40 <= volumes_l(modele)[0] < 41
    # À la sortie, un disque de 140 mm passe, pas plus.
    trou = cylindre(70, P.reservoir_bas, P.reservoir_bas + 1)
    assert forme.common(trou).Volume < 1
    assert forme.common(cylindre(71, P.reservoir_bas, P.reservoir_bas + 1)).Volume > 1


def test_le_reservoir_est_porte_par_son_entonnoir(modele):
    """Il repose sur son joint : il ne descend pas, et ne pèse pas sur le doseur."""
    cuve = _forme(modele, "Réservoir")
    assert cuve.distToShape(_forme(modele, "Joint du réservoir"))[0] < 0.1
    assert "Joint du réservoir 1" in _touche(modele, _deplace(cuve, z=-2), ("Réservoir",))
    assert cuve.distToShape(_forme(modele, "Carter du doseur"))[0] >= 1


def test_le_reservoir_sort_par_le_haut(modele):
    cuve = _forme(modele, "Réservoir")
    for hauteur in range(0, 461, 20):
        assert _touche(modele, _deplace(cuve, z=hauteur), ("Réservoir", *COUVERCLES)) == [], hauteur


def test_on_verse_par_toute_l_ouverture_du_reservoir(modele):
    """Couvercles ôtés, rien ne dépasse au-dessus de la cuve."""
    dessus = cylindre(sources.reservoir()["diametreMm"] / 2, P.reservoir_haut, P.reservoir_haut + 300)
    assert _touche(modele, dessus, COUVERCLES) == []


def test_le_capteur_de_niveau_voit_les_croquettes(modele):
    capteur = _forme(modele, "Capteur de niveau").BoundBox
    assert math.hypot(capteur.Center.x, capteur.Center.y) < 1
    vue = cylindre(5, P.reservoir_bas, capteur.ZMin - 0.1)
    assert _touche(modele, vue, ("Palettes souples", "Roue du doseur")) == []


def test_les_croquettes_ne_touchent_jamais_le_bois(modele):
    dedans = corps.interieur_reservoir(P)
    for piece in modele.pieces:
        if "ontreplaqué" in piece.materiau:
            assert piece.forme.distToShape(dedans)[0] > 1, piece.nom


def test_le_sac_se_verse_sous_1_30_m():
    assert P.reservoir_haut < P.corps_haut <= HAUTEUR_DE_REMPLISSAGE_MAX


# --- Le couvercle ---------------------------------------------------------------


def test_le_couvercle_ferme_ne_se_souleve_pas(modele):
    assert "Anneau du haut 1" in _touche(modele, _deplace(corps.pions(P), z=3), COUVERCLES)


def test_le_verrou_empeche_le_couvercle_de_tourner(modele):
    doigt = corps.verrou(P)
    assert corps.pions(P).common(doigt).Volume < 1
    assert corps.pions(P, 2).common(doigt).Volume > 1
    assert "Anneau du haut 1" in _touche(modele, corps.pions(P, -3), COUVERCLES)  # ni dans l’autre sens
    assert doigt.BoundBox.YMin > 0  # à l’arrière


def test_verrou_tire_le_couvercle_tourne_puis_se_souleve(modele):
    tire = corps.verrou(P, 12)
    for degres in range(0, corps.COURSE_COUVERCLE + 1, 2):
        tourne = corps.pions(P, degres)
        assert _touche(modele, tourne, COUVERCLES) == [] and tourne.common(tire).Volume < 1, degres
    for hauteur in range(0, 41, 4):
        assert _touche(modele, _deplace(corps.pions(P, corps.COURSE_COUVERCLE), z=hauteur), COUVERCLES) == [], hauteur


# --- La porte et la façade ----------------------------------------------------------


def test_la_porte_fermee_est_retenue_par_son_loquet(modele):
    ferme, ouvert = corps.loquet_porte(P), corps.loquet_porte(P, ouvert=True)
    assert "Anneau de la porte 1" in _touche(modele, _deplace(ferme, y=5), ("Loquet de la porte", "Porte arrière"))
    for recul in range(0, 61, 5):
        assert _touche(modele, _deplace(ouvert, y=recul), ("Loquet de la porte", "Porte arrière")) == [], recul


def test_la_porte_penche_quitte_ses_ergots_puis_se_retire(modele):
    """Le haut vient vers soi et passe devant la peau ; on la soulève, puis on la tire."""
    porte = _forme(modele, "Porte arrière")
    ergots = _forme(modele, "Ergots de la porte")
    sauf = ("Porte arrière", "Ergots de la porte", "Aimants de la porte", "Loquet de la porte")
    assert _touche(modele, porte, sauf) == []
    # Debout, elle est prise : ses ergots la retiennent en bas.
    assert "Peau du corps 1" in _touche(modele, _deplace(ergots, y=5), sauf)
    pivot = FreeCAD.Vector(0, ergots.BoundBox.Center.y, P.porte_bas)
    for forme in (porte, ergots):
        for degres in (1, 2, 2.7):
            penchee = forme.copy()
            penchee.rotate(pivot, FreeCAD.Vector(1, 0, 0), -degres)
            assert _touche(modele, penchee, sauf) == [], degres
        for y, z in ((0, 4), (0, 8), (0, 12), (20, 12), (80, 12)):
            assert _touche(modele, _deplace(penchee, y=y, z=z), sauf) == [], (y, z)
    # Fermée, elle s’appuie sur ses montants.
    assert "Montant de la porte 1" in _touche(modele, _deplace(porte, y=-3), sauf)


def test_aucune_vis_n_est_visible_devant(modele):
    """Vu de devant, rien en acier n’affleure sur le corps."""
    for piece in modele.groupe("Corps"):
        if piece.materiau != "Acier":
            continue
        points, _ = piece.forme.tessellate(0.5)
        dehors = [q for q in points if math.hypot(q.x, q.y) > P.corps_rayon - 1]
        assert all(q.y > 0 for q in dehors), piece.nom


def test_aucune_vis_a_bois_n_est_visible_devant(modele):
    """Vue de devant, une tête tournée vers l’avant est derrière une pièce, ou sous la peinture."""
    visibles = []
    for joint in assemblage.joints(P):
        for f in joint.places:
            if f.sens[1] <= 0:  # la tête ne regarde pas l’avant
                continue
            x, y, z = f.point
            devant = boite(x - 4, x + 4, -1000, y - 0.5, z - 4, z + 4)
            panneau = modele.piece(f"{joint.pieces[0].split(',')[0]} 1")
            if panneau.materiau != PEINT and not _touche(modele, devant, ()):
                visibles.append((joint.pieces, f.point))
    assert visibles == []


def test_le_voyant_et_le_bouton_sont_en_facade(modele):
    for nom in ("Bouton", "Voyant"):
        b = _forme(modele, nom).BoundBox
        assert b.YMin < -P.corps_rayon and abs(b.Center.x) < 1, nom
        assert 800 < b.Center.z < P.corps_haut, nom


# --- La carte et la batterie ----------------------------------------------------------


def test_le_compartiment_est_ferme(modele):
    """Depuis l’arrière, la trappe couvre toute l’ouverture ; seul le passage des câbles reste."""
    x, e = P.pied_demi_largeur, P.pied_paroi
    ouverture = boite(-x + e, x - e, P.pied_arriere + 4, P.pied_arriere + 5, P.pied_etagere, P.corps_bas - e)
    couverte = sum(ouverture.common(_forme(modele, n)).Volume for n in ("Trappe", "Loquet de la trappe"))
    assert couverte / ouverture.Volume > 0.99
    assert "Tasseau de la trappe 1" in _touche(modele, _deplace(corps.loquet_trappe(P), y=5), TRAPPE)


def test_trappe_ouverte_la_batterie_et_son_remplacant_sortent(modele):
    remplacant = sources.composant("batterie")["remplacants"][0]["reference"]
    for forme in (corps.place_batterie(P), corps.place_batterie(P, remplacant)):
        for recul in range(0, 201, 10):
            assert _touche(modele, _deplace(forme, y=recul), ("Batterie", *TRAPPE)) == [], recul
    ouvert = corps.loquet_trappe(P, ouvert=True)
    for recul in range(0, 41, 5):
        assert _touche(modele, _deplace(ouvert, y=recul), TRAPPE) == [], recul


def test_trappe_ouverte_la_prise_usb_et_les_vis_de_la_carte_sont_accessibles(modele):
    esp = sources.carte()["esp32"]
    carte = _forme(modele, "Carte").BoundBox
    y0, y1 = esp["usb"]["y_mm"]
    z0, z1 = esp["usb"]["z_mm"]
    x = carte.XMin + sources.carte()["epaisseur_mm"]
    fiche = boite(x + z0, x + z1, carte.YMax, carte.YMax + 120, carte.ZMin + y0, carte.ZMin + y1)
    assert _touche(modele, fiche, TRAPPE) == []
    # Un tournevis court passe à côté des composants, face aux vis.
    assert P.pied_demi_largeur - P.pied_paroi - carte.XMax > 30


def test_les_cables_montent_dans_le_corps(modele):
    assert _touche(modele, cylindre(8, P.corps_bas - 20, P.corps_bas + 30, 0, 185), ()) == []
