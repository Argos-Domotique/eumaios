import json
import struct
import zipfile
from io import BytesIO

import pytest

from comparer_livrables import (TOLERANCE_POSITION_M, comparer_dossiers, comparer_fichier, comparer_glb,
                                mesurer_stl)
from distributeur.pdf import Document, Page


def _glb(document: dict, binaire: bytes) -> bytes:
    contenu = json.dumps(document).encode("utf-8")
    contenu += b" " * (-len(contenu) % 4)
    binaire += b"\0" * (-len(binaire) % 4)
    chunks = (struct.pack("<I4s", len(contenu), b"JSON") + contenu
              + struct.pack("<I4s", len(binaire), b"BIN\x00") + binaire)
    return struct.pack("<4sII", b"glTF", 2, 12 + len(chunks)) + chunks


def _document(triangles: int = 12, decalage: float = 0.0, extras=None,
              image: bytes = b"\x89PNG-maille") -> tuple[dict, bytes]:
    """Un .glb d’une seule pièce : la tessellation (nombre de sommets, octets du
    buffer) varie avec `triangles`, la boîte englobante avec `decalage`."""
    sommets = triangles * 3
    positions = b"\1" * (sommets * 12)
    normales = b"\2" * (sommets * 12)
    binaire = positions + normales + image
    document = {
        "asset": {"version": "2.0", "generator": "eumaios/modele"},
        "scene": 0,
        "scenes": [{"name": "Eumaios", "nodes": [0]}],
        "nodes": [{"name": "Montant", "mesh": 0,
                   "extras": extras or {"designation": "Montant", "longueur_mm": 580}}],
        "meshes": [{"name": "Montant", "primitives": [
            {"attributes": {"POSITION": 0, "NORMAL": 1}, "material": 0}]}],
        "materials": [{"name": "Aluminium", "pbrMetallicRoughness": {"baseColorFactor": [0.5, 0.5, 0.5, 1]}}],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": sommets, "type": "VEC3",
             "min": [0.0 + decalage, 0.0, -0.08], "max": [0.08, 0.58, 0.0]},
            {"bufferView": 1, "componentType": 5126, "count": sommets, "type": "VEC3",
             "min": [-1.0, -triangles / 100, -1.0], "max": [1.0, 1.0, 1.0]},
        ],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(positions)},
            {"buffer": 0, "byteOffset": len(positions), "byteLength": len(normales)},
            {"buffer": 0, "byteOffset": len(positions) + len(normales), "byteLength": len(image)},
        ],
        "buffers": [{"byteLength": len(binaire) + (-len(binaire) % 4)}],
        "images": [{"name": "Maille", "mimeType": "image/png", "bufferView": 2}],
    }
    return document, binaire


def _ecarts(a: dict, b: dict) -> list[str]:
    return comparer_glb(_glb(*a), _glb(*b))


def test_une_autre_tessellation_de_la_meme_piece_est_equivalente():
    assert _ecarts(_document(triangles=12), _document(triangles=14, decalage=0.0004)) == []


def test_une_boite_englobante_qui_bouge_au_dela_de_la_tolerance_est_un_ecart():
    ecarts = _ecarts(_document(), _document(decalage=TOLERANCE_POSITION_M * 2))
    assert ecarts and "boîte englobante" in ecarts[0]


def test_une_donnee_de_piece_differente_est_un_ecart():
    ecarts = _ecarts(_document(), _document(extras={"designation": "Montant", "longueur_mm": 600}))
    assert ecarts and "nodes" in ecarts[0]


def test_une_texture_differente_est_un_ecart():
    ecarts = _ecarts(_document(), _document(image=b"\x89PNG-autre!"))
    assert ecarts and "Maille" in ecarts[0]


def test_un_fichier_qui_n_est_pas_un_glb_se_compare_octet_pour_octet(tmp_path):
    commites, regeneres = tmp_path / "commites", tmp_path / "regeneres"
    for dossier in (commites, regeneres):
        dossier.mkdir()
        (dossier / "distributeur.glb").write_bytes(_glb(*_document()))
    (commites / "distributeur.glb").write_bytes(_glb(*_document(triangles=20)))
    (commites / "liste.csv").write_text("groupe;nom\nCadre;Montant\n", "utf-8")
    (regeneres / "liste.csv").write_text("groupe;nom\nCadre;Montant\n", "utf-8")
    assert comparer_dossiers(commites, regeneres) == []

    (regeneres / "liste.csv").write_text("groupe;nom\nCadre;Traverse\n", "utf-8")
    assert comparer_dossiers(commites, regeneres) == ["liste.csv : contenu différent"]


@pytest.mark.parametrize("manque", ["commites", "regeneres"])
def test_un_fichier_present_d_un_seul_cote_est_un_ecart(tmp_path, manque):
    commites, regeneres = tmp_path / "commites", tmp_path / "regeneres"
    commites.mkdir()
    regeneres.mkdir()
    (tmp_path / ("regeneres" if manque == "commites" else "commites") / "ensemble.pdf").write_bytes(b"%PDF")
    assert len(comparer_dossiers(commites, regeneres)) == 1


def test_deux_pieces_qui_partagent_ou_non_un_mesh_sont_equivalentes():
    """L’export partage un mesh entre pièces aux sommets identiques à l’octet
    près : selon la triangulation, deux montants partagent un mesh ou en ont un
    chacun."""
    partage, binaire = _document()
    partage["nodes"].append({**partage["nodes"][0], "name": "Montant 2"})
    partage["scenes"][0]["nodes"] = [0, 1]
    separe = json.loads(json.dumps(partage))
    separe["meshes"].append(json.loads(json.dumps(separe["meshes"][0])))
    separe["nodes"][1]["mesh"] = 1
    assert comparer_glb(_glb(partage, binaire), _glb(separe, binaire)) == []

    separe["meshes"][1]["primitives"][0]["material"] = 1
    separe["materials"].append({"name": "PEHD"})
    partage["materials"].append({"name": "PEHD"})
    ecarts = comparer_glb(_glb(partage, binaire), _glb(separe, binaire))
    assert ecarts and "nodes" in ecarts[0]


def _stl(cote: float, tranches: int = 1) -> bytes:
    """Un pavé de `cote` × 10 × 10 mm ; plus de tranches : même forme, plus de triangles."""
    quads = []
    for k in range(tranches):
        a, b = cote * k / tranches, cote * (k + 1) / tranches
        quads += [[(a, 0, 0), (b, 0, 0), (b, 0, 10), (a, 0, 10)], [(a, 10, 0), (a, 10, 10), (b, 10, 10), (b, 10, 0)],
                  [(a, 0, 0), (a, 10, 0), (b, 10, 0), (b, 0, 0)], [(a, 0, 10), (b, 0, 10), (b, 10, 10), (a, 10, 10)]]
    quads += [[(0, 0, 0), (0, 0, 10), (0, 10, 10), (0, 10, 0)],
              [(cote, 0, 0), (cote, 10, 0), (cote, 10, 10), (cote, 0, 10)]]
    triangles = [t for q in quads for t in ((q[0], q[1], q[2]), (q[0], q[2], q[3]))]
    return b" " * 80 + struct.pack("<I", len(triangles)) + b"".join(
        struct.pack("<12fH", 0, 0, 0, *a, *b, *c, 0) for a, b, c in triangles)


def _zip(contenus: dict[str, bytes]) -> bytes:
    tampon = BytesIO()
    with zipfile.ZipFile(tampon, "w") as archive:
        for nom, contenu in contenus.items():
            archive.writestr(nom, contenu)
    return tampon.getvalue()


def test_un_stl_se_compare_par_sa_taille_et_son_volume():
    taille, volume = mesurer_stl(_stl(40))
    assert taille == [40, 10, 10] and volume == pytest.approx(4000)
    assert comparer_fichier("a.stl", _stl(40), _stl(40, tranches=3)) == []
    assert comparer_fichier("a.stl", _stl(40), _stl(40.5)) == [
        "a.stl : taille différente de 0.50 mm", "a.stl : volume différent (4000 et 4050 mm³)"]


def test_un_zip_se_compare_par_ses_fichiers():
    reference = _zip({"b.stl": _stl(40)})
    assert comparer_fichier("a.zip", reference, _zip({"b.stl": _stl(40, tranches=3)})) == []
    assert comparer_fichier("a.zip", reference, _zip({"b.stl": _stl(42)}))[0].startswith("a.zip : b.stl : taille")
    assert comparer_fichier("a.zip", reference, _zip({"c.stl": _stl(40)})) == ["a.zip : pas les mêmes fichiers dedans"]


def _svg(*lignes: str, titre: str = "Bec") -> bytes:
    return f'<svg><title>{titre}</title><path class="etape" d="{"".join(lignes)}"/></svg>'.encode()


def _pdf(points, texte: str = "Bec") -> bytes:
    page = Page()
    page.trait(points)
    page.texte(10, 10, texte)
    document = Document()
    document.pages.append(page)
    return document.octets()


def test_une_courbe_aux_points_differents_est_le_meme_trace():
    """Ce que les lignes cachées d’OCC changent entre macOS et Linux."""
    courbe = _svg("M0 0 L10 0.1 L20 0", "M30 0 L30 9")
    assert comparer_fichier("a.svg", courbe, _svg("M30 0 L30 9", "M0 0 L20 0")) == []
    assert comparer_fichier("a.pdf", _pdf([(0, 0), (10, 0.05), (20, 0)]), _pdf([(0, 0), (20, 0)])) == []


@pytest.mark.parametrize("autre", [
    _svg("M0 0 L20 0"),  # un trait manque
    _svg("M0 0 L20 0", "M30 0 L30 9", "M0 9 L9 9"),  # un trait en trop
    _svg("M0 0 L20 0", "M31 0 L31 9"),  # un trait décalé
    _svg("M0 0 L9 0M11 0 L20 0", "M30 0 L30 9"),  # un trou au milieu d’un trait
])
def test_un_trait_qui_change_est_un_ecart(autre):
    reference = _svg("M0 0 L20 0", "M30 0 L30 9")
    for a, b in ((reference, autre), (autre, reference)):
        assert "tracé décalé" in comparer_fichier("a.svg", a, b)[0]


def test_un_trait_de_pdf_qui_bouge_est_un_ecart():
    assert "tracé décalé" in comparer_fichier("a.pdf", _pdf([(0, 0), (20, 0)]), _pdf([(0, 0), (20, 1)]))[0]


def test_un_texte_de_dessin_different_est_un_ecart():
    assert comparer_fichier("a.svg", _svg("M0 0 L9 0"), _svg("M0 0 L9 0", titre="Pignon")) == [
        "a.svg : contenu différent"]
    points = [(0, 0), (9, 0)]
    assert comparer_fichier("a.pdf", _pdf(points, "350 mm"), _pdf(points, "351 mm")) == ["a.pdf : contenu différent"]


def test_les_sous_dossiers_sont_compares(tmp_path):
    for nom, contenu in (("a", b"1"), ("b", b"2")):
        (tmp_path / nom / "fabrication").mkdir(parents=True)
        (tmp_path / nom / "fabrication" / "x.dxf").write_bytes(contenu)
    (tmp_path / "a" / "fabrication" / "vieux.dxf").write_bytes(b"")
    assert comparer_dossiers(tmp_path / "a", tmp_path / "b") == [
        "fabrication/vieux.dxf : absent des livrables régénérés", "fabrication/x.dxf : contenu différent"]
