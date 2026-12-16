"""Ce que le modèle relit ailleurs, sans le recopier : les cotes et les masses
des composants achetés et de la cuve (composants/composants.json), la forme de la carte
(docs-site/static/electronique/fabrication/fabrication.json).

Une cote y est une phrase (« Ø 36,8 × 72,6 mm, plus 22 mm d’axe… »). On n’en lit
que ce dont on a besoin ; une phrase qui ne se lit plus est refusée.
"""

from __future__ import annotations

import json
import re
from functools import cache
from pathlib import Path

DEPOT = Path(__file__).resolve().parents[2]
COMPOSANTS = DEPOT / "composants" / "composants.json"
CARTE = DEPOT / "docs-site" / "static" / "electronique" / "fabrication" / "fabrication.json"
NOMBRE = r"(\d+(?:,\d+)?)"


class SourceIllisible(ValueError):
    """Une phrase de composants.json ne donne plus la cote attendue."""


def _nombre(texte: str) -> float:
    return float(texte.replace(",", "."))


def lire(motif: str, texte: str) -> tuple[float, ...]:
    """Les nombres (« # » dans le motif) de la première phrase qui convient."""
    trouve = re.search(motif.replace("#", NOMBRE), texte)
    if trouve is None:
        raise SourceIllisible(f"« {motif} » introuvable dans « {texte} »")
    return tuple(_nombre(g) for g in trouve.groups())


@cache
def _composants() -> dict:
    return json.loads(COMPOSANTS.read_text("utf-8"))


def composant(id_: str) -> dict:
    return next(c for c in _composants()["composants"] if c["id"] == id_)


def achat_carte(id_: str) -> dict:
    """Un article acheté en plus de la carte : le bouton, le voyant."""
    return next(c for c in _composants()["achatsCarte"]["composants"] if c["id"] == id_)


def reservoir() -> dict:
    """La cuve retenue : son diamètre, son épaisseur, la pente de son entonnoir."""
    return next(r for r in _composants()["reservoirs"] if r["role"] == "retenu")


def _technique(id_: str, champ: str) -> str | None:
    return _composants()["techniques"][composant(id_)["reference"]][champ]["valeur"]


def cotes(id_: str, motif: str = "# × # × # mm") -> tuple[float, ...]:
    return cotes_de(composant(id_)["reference"], motif)


def cotes_de(reference: str, motif: str = "# × # × # mm") -> tuple[float, ...]:
    """Les cotes d’un article par sa référence : un remplaçant, par exemple."""
    return lire(motif, _composants()["techniques"][reference]["cotes"]["valeur"] or "")


def fixation(id_: str) -> str:
    return _technique(id_, "fixation") or ""


def tarif_impression() -> tuple[float, float]:
    """Le prix bas et haut d’une pièce imprimée, en € par cm³."""
    tarif = _composants()["impression"]
    return tarif["tarifMinEurCm3"], tarif["tarifMaxEurCm3"]


def forme(id_: str, motif: str) -> tuple[float, ...]:
    """Les cotes d’une pièce imprimée, dans sa forme comptée."""
    return lire(motif, composant(id_)["forme"])


def masse_g(id_: str) -> float | None:
    """La masse annoncée, la plus haute d’une fourchette ; None si non trouvée."""
    texte = _technique(id_, "masse")
    if texte is None:
        return None
    trouve = re.fullmatch(rf"(?:{NOMBRE} à )?{NOMBRE} (g|kg)", texte)
    if trouve is None:
        raise SourceIllisible(f"masse de {id_} : « {texte} »")
    return _nombre(trouve[2]) * (1000 if trouve[3] == "kg" else 1)


def course_du_bec() -> float:
    """La course du servomoteur du bec, en degrés."""
    return lire("sur #°", _technique("moteur-bec", "commande") or "")[0]


@cache
def carte() -> dict:
    return json.loads(CARTE.read_text("utf-8"))
