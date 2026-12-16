"""Écrit les livrables du modèle dans un dossier : la vue 3D du meuble, celle du
bloc de dosage seul, et leur fiche."""

from __future__ import annotations

from pathlib import Path

from distributeur.export import glb
from distributeur.fiche import json_fiche
from distributeur.modele import bloc_seul, construire
from parametres import ChienDresse, Parametres

NOM_VUE = "distributeur.glb"
NOM_BLOC = "bloc-de-dosage.glb"
NOM_FICHE = "fiche.json"


class PiecesQuiSeTraversent(ValueError):
    """Deux pièces occupent la même place : rien n’est publié."""


def ecrire_livrables(dossier: Path, parametres: Parametres, chien: ChienDresse) -> list[Path]:
    modele = construire(parametres)
    traversees = modele.traversees()
    if traversees:
        raise PiecesQuiSeTraversent(" ; ".join(f"{a} et {b} ({v:.0f} mm³)" for a, b, v in traversees))
    dossier.mkdir(parents=True, exist_ok=True)
    vue, bloc, fiche = dossier / NOM_VUE, dossier / NOM_BLOC, dossier / NOM_FICHE
    vue.write_bytes(glb(modele))
    bloc.write_bytes(glb(bloc_seul(modele)))
    fiche.write_text(json_fiche(modele, chien), "utf-8")
    return [vue, bloc, fiche]
