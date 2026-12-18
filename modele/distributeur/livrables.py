"""Écrit les livrables du modèle dans un dossier : la vue 3D du meuble, celle du bloc
de dosage seul, leur fiche, les plans A3, et les fichiers à envoyer aux fabricants.

    plan-<clé>.pdf et .svg      une planche, et son aperçu pour le site
    fabrication/<pièce>.stl     une pièce à imprimer
    fabrication/<pièce>.dxf     une pièce à découper
    fabrication/<famille>.zip   tous les fichiers d’une famille, en un clic
    fabrication/fabrication.json  la liste que lit la page « Plans »
    chiffrage.json              la liste d’achat que lit la page « Liste des pièces »
    pieces-<portée>.csv         la même, à télécharger : le distributeur, ou le bloc seul
    catalogue.json et .glb      les fiches de la quincaillerie, et leurs modèles 3D
    notice.json, notice-*.svg   les étapes de montage que lit la page « Monter le distributeur »
    notice-de-montage.pdf       les mêmes, à imprimer en A4
"""

from __future__ import annotations

import json
import zipfile
from io import BytesIO
from pathlib import Path

from distributeur.catalogue import glb_catalogue, json_catalogue
from distributeur.chiffrage import BLOC, COMPLET, chiffrer, csv_chiffrage, json_chiffrage
from distributeur.export import glb
from distributeur.fiche import json_fiche
from distributeur.fabrication import BOIS, IMPRESSION, Element, elements
from distributeur.fichiers import dxf, stl
from distributeur.modele import Modele, bloc_seul, construire
from distributeur.notice import json_notice, nom_image, notice, poser
from distributeur.notice_image import image
from distributeur.notice_pdf import notice_pdf
from distributeur.planches import PLANCHES, dessiner_planches, planche_de
from distributeur.prix import table_versionnee
from parametres import ChienDresse, Parametres

NOM_VUE = "distributeur.glb"
NOM_BLOC = "bloc-de-dosage.glb"
NOM_FICHE = "fiche.json"
FABRICATION = "fabrication"
NOM_LISTE = "fabrication.json"
ARCHIVES = {IMPRESSION: "impression-3d.zip", BOIS: "decoupe-bois.zip"}


class PiecesQuiSeTraversent(ValueError):
    """Deux pièces occupent la même place : rien n’est publié."""


def ecrire_livrables(dossier: Path, parametres: Parametres, chien: ChienDresse) -> list[Path]:
    modele = construire(parametres)
    traversees = modele.traversees()
    if traversees:
        raise PiecesQuiSeTraversent(" ; ".join(f"{a} et {b} ({v:.0f} mm³)" for a, b, v in traversees))
    contenus = _plans(modele) | _fabrication(modele) | _achats(modele) | _notice(modele)  # tout calculer avant de toucher au dossier
    (dossier / FABRICATION).mkdir(parents=True, exist_ok=True)
    for ancien in (*dossier.glob("plan-*"), *dossier.glob("notice-*"), *(dossier / FABRICATION).iterdir()):
        ancien.unlink()  # une pièce retirée ne garde pas son fichier
    vue, bloc, fiche = dossier / NOM_VUE, dossier / NOM_BLOC, dossier / NOM_FICHE
    vue.write_bytes(glb(modele))
    bloc.write_bytes(glb(bloc_seul(modele)))
    fiche.write_text(json_fiche(modele, chien), "utf-8")
    for nom, contenu in contenus.items():
        (dossier / nom).write_bytes(contenu)
    return [vue, bloc, fiche, *(dossier / nom for nom in contenus)]


def _plans(modele: Modele) -> dict[str, bytes]:
    sortie = {}
    for cle, planche in dessiner_planches(modele).items():
        sortie[f"plan-{cle}.pdf"] = planche.octets()
        sortie[f"plan-{cle}.svg"] = planche.svg().encode("utf-8")
    return sortie


def _fabrication(modele: Modele) -> dict[str, bytes]:
    les_elements = elements(modele)
    fichiers = {e.fichier: stl(e.forme) if e.famille == IMPRESSION else dxf(e.profil).encode("ascii")
                for e in les_elements if e.fichier}
    archives = {nom: _zip({e.fichier: fichiers[e.fichier] for e in les_elements if e.famille == famille})
                for famille, nom in ARCHIVES.items()}
    liste = json.dumps({"archives": ARCHIVES, "planches": {c: titre for c, (titre, _) in PLANCHES.items()},
                        "elements": [_ligne(e) for e in les_elements]}, ensure_ascii=False, indent=1) + "\n"
    return {f"{FABRICATION}/{nom}": contenu
            for nom, contenu in (*fichiers.items(), *archives.items(), (NOM_LISTE, liste.encode("utf-8")))}


def _achats(modele: Modele) -> dict[str, bytes]:
    prix = table_versionnee()
    complet, bloc = (chiffrer(modele, prix, portee) for portee in (COMPLET, BLOC))
    return {
        "chiffrage.json": json_chiffrage(complet, bloc).encode("utf-8"),
        "pieces-distributeur.csv": csv_chiffrage(complet).encode("utf-8"),
        "pieces-bloc-de-dosage.csv": csv_chiffrage(bloc).encode("utf-8"),
        "catalogue.json": json_catalogue(complet).encode("utf-8"),
        "catalogue.glb": glb_catalogue(complet),
    }


def _notice(modele: Modele) -> dict[str, bytes]:
    posees = poser(modele)
    contenu = notice(modele, chiffrer(modele, table_versionnee(), COMPLET), posees)
    images = {nom_image(x): image(x) for x in posees}
    return {
        "notice.json": json_notice(contenu).encode("utf-8"),
        **{nom: svg.encode("utf-8") for nom, svg in images.items()},
        "notice-de-montage.pdf": notice_pdf(contenu, images).octets(),
    }


def _ligne(e: Element) -> dict:
    return {"nom": e.nom, "piece": e.piece, "famille": e.famille, "materiau": e.materiau, "quantite": e.quantite,
            "cotes_mm": [round(c, 1) for c in e.cotes], "planche": planche_de(e.piece), "fichier": e.fichier}


def _zip(fichiers: dict[str, bytes]) -> bytes:
    """Toujours les mêmes octets : sans date, dans l’ordre de la liste."""
    tampon = BytesIO()
    with zipfile.ZipFile(tampon, "w") as archive:
        for nom, contenu in fichiers.items():
            archive.writestr(zipfile.ZipInfo(nom), contenu, zipfile.ZIP_DEFLATED)
    return tampon.getvalue()

