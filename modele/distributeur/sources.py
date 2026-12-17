"""Ce que le modèle relit ailleurs, sans le recopier : les cotes et les masses
des composants achetés et de la cuve (composants/composants.json), la forme de la carte
(docs-site/static/electronique/fabrication/fabrication.json), ce qu’elle demande
à son alimentation (docs-site/static/electronique/carte.json), le devis relevé chez
JLCPCB (docs-site/src/components/commanderCartes.json).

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
DEVIS_CARTES = DEPOT / "docs-site" / "src" / "components" / "commanderCartes.json"
DONNEES_CARTE = DEPOT / "docs-site" / "static" / "electronique" / "carte.json"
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


def socle(id_: str) -> dict:
    """Ce qui se pose sur le socle : gamelle, bidon, rallonge, passe-câble."""
    return next(a for a in _composants()["socle"] if a["id"] == id_)


def composants_achetes() -> list[dict]:
    """Moteurs, capteurs, alimentation et palettes. Ni ce qui est déjà compris dans
    la carte, ni les pièces imprimées : leur volume vient du modèle."""
    return [c for c in _composants()["composants"] if c["statut"] != "compris" and "volumeCm3" not in c]


def achats_socle() -> list[dict]:
    return _composants()["socle"]


def achats_carte() -> list[dict]:
    """Ce qui s’achète en plus de la carte, sans les articles du seul repli."""
    return [c for c in _composants()["achatsCarte"]["composants"] if not c.get("repli")]


def livraisons() -> list[dict]:
    """Une par vendeur : celles de la carte ne recomptent pas celles des composants."""
    return _composants()["livraisons"] + [l for l in _composants()["achatsCarte"]["livraisons"]
                                          if not l.get("dejaComptee")]


def livraison_gotronic(panier_eur: float) -> float:
    """Offerte au-delà d’un montant, que donne sa note."""
    seuil, sinon = lire("dès # € d’achat, sinon # €", next(
        l for l in livraisons() if l["vendeur"] == "GoTronic")["note"])
    return 0.0 if panier_eur >= seuil else sinon


@cache
def devis_cartes() -> dict:
    """Le devis relevé avant paiement : date, nombre de cartes, total TTC port compris."""
    releve = json.loads(DEVIS_CARTES.read_text("utf-8"))["releve"]
    total = min(p["total_usd"] for p in releve["paiements"])
    return {"date": releve["date"], "cartes": releve["cartes"],
            "total_eur": round(total / releve["euro_en_dollars"], 2)}


def cotes_socle(id_: str, motif: str) -> tuple[float, ...]:
    return lire(motif, socle(id_)["cotes"])


def technique(reference: str, champ: str) -> str | None:
    """Une caractéristique d’un article, par sa référence."""
    return _composants()["techniques"][reference][champ]["valeur"]


def _technique(id_: str, champ: str) -> str | None:
    return technique(composant(id_)["reference"], champ)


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
    return _grammes(id_, _technique(id_, "masse"))


def masse_socle_g(id_: str) -> float | None:
    return _grammes(id_, socle(id_)["masse"])


def _grammes(id_: str, texte: str | None) -> float | None:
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


@cache
def alimentation_carte() -> dict:
    """Les tensions et les puissances que la carte publie."""
    return json.loads(DONNEES_CARTE.read_text("utf-8"))
