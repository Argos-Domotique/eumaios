"""Les devis des fabricants (modele/devis.json), tenus à la main comme prix.csv.

Un devis est demandé avec le propriétaire, dans son navigateur, sans commander : on y
dépose les fichiers de docs-site/static/distributeur/fabrication/, puis on recopie ici
ce que le fabricant chiffre, taxes comprises. Un poste par fabricant :

    impression   les pièces imprimées, une par désignation du modèle
    bois         le bois découpé (pas encore de devis : l’estimation de prix.csv reste)

Chaque devis porte sa date, son lien, ses frais (dont la livraison) et ce qu’il ne
couvre pas. Il remplace l’estimation dans la liste chiffrée (chiffrage.py) ; le volume
de chaque pièce est celui que le fabricant a mesuré, pour voir qu’elle a été redessinée.
"""

from __future__ import annotations

import datetime
import json
from dataclasses import dataclass
from pathlib import Path

DEVIS = Path(__file__).resolve().parents[1] / "devis.json"
POSTES = ("impression", "bois")


class DevisInvalide(ValueError):
    """Un devis de devis.json ne peut pas être lu."""


@dataclass(frozen=True)
class PieceChiffree:
    piece: str
    fichier: str
    quantite: int
    matiere: str
    volume_cm3: float  # un exemplaire, mesuré par le fabricant
    prix_eur: float  # toute la quantité, TTC

    @property
    def prix_unitaire(self) -> float:
        return self.prix_eur / self.quantite


@dataclass(frozen=True)
class Frais:
    nom: str
    prix_eur: float


@dataclass(frozen=True)
class Devis:
    poste: str
    fabricant: str
    date: str
    lien: str
    pieces: dict[str, PieceChiffree]
    frais: tuple[Frais, ...]
    ne_couvre_pas: tuple[str, ...]
    note: str = ""

    @property
    def total(self) -> float:
        return round(sum(p.prix_eur for p in self.pieces.values()) + sum(f.prix_eur for f in self.frais), 2)


def _devis(poste: str, d: dict) -> Devis:
    def exiger(condition: bool, quoi: str) -> None:
        if not condition:
            raise DevisInvalide(f"devis.json, {poste} : {quoi}")

    exiger(poste in POSTES, f"poste inconnu ({', '.join(POSTES)})")
    try:
        datetime.date.fromisoformat(d.get("date", ""))
    except ValueError:
        exiger(False, f"date « {d.get('date')} » (AAAA-MM-JJ)")
    exiger(str(d.get("lien", "")).startswith("https://"), f"lien « {d.get('lien')} »")
    exiger(bool(d.get("fabricant")), "fabricant")
    pieces = {}
    for p in d.get("pieces", []):
        chiffree = PieceChiffree(p["piece"], p["fichier"], int(p["quantite"]), p["matiere"], float(p["volume_cm3"]),
                                 float(p["prix_eur"]))
        exiger(chiffree.quantite > 0 and chiffree.prix_eur > 0, f"prix ou quantité de {chiffree.piece}")
        exiger(chiffree.piece not in pieces, f"{chiffree.piece} en double")
        pieces[chiffree.piece] = chiffree
    exiger(bool(pieces), "aucune pièce")
    frais = tuple(Frais(f["nom"], float(f["prix_eur"])) for f in d.get("frais", []))
    exiger(all(f.prix_eur >= 0 for f in frais), "prix des frais")  # une livraison offerte coûte 0
    exiger(any(f.nom.startswith("Livraison") for f in frais), "livraison absente des frais")
    ne_couvre_pas = tuple(d.get("ne_couvre_pas", []))
    exiger(bool(ne_couvre_pas), "dire ce que le devis ne couvre pas")
    return Devis(poste, d["fabricant"], d["date"], d["lien"], pieces, frais, ne_couvre_pas, d.get("note", ""))


def lire_devis(texte: str) -> dict[str, Devis]:
    return {poste: _devis(poste, d) for poste, d in json.loads(texte).items()}


def devis_versionnes() -> dict[str, Devis]:
    return lire_devis(DEVIS.read_text("utf-8"))
