"""La table de prix, tenue à la main (modele/prix.csv). Portée de thyra (modele/porte/prix.py).

Elle porte ce que composants/composants.json ne porte pas : la quincaillerie, le bois,
le filament, les finitions, les outils et leurs livraisons. Une ligne par article :

    mesure           comment le besoin se compte : u (à la pièce), m², kg ou kWh
    conditionnement  combien de mesures dans une unité d’achat (10 vis par lot)
    prix_eur         une unité d’achat, TTC ; prix_max_eur : le haut d’une fourchette
    statut           relevé (lu chez le vendeur à cette date), devis, ou estimé
    lien             obligatoire, sauf pour une estimation

On corrige une ligne et sa date, puis on régénère : aucun prix n’est lu tout seul.
"""

from __future__ import annotations

import csv
import datetime
import io
from dataclasses import dataclass
from pathlib import Path

PRIX = Path(__file__).resolve().parents[1] / "prix.csv"
COLONNES = ["reference", "article", "vendeur", "mesure", "conditionnement", "unite_achat", "prix_eur",
            "prix_max_eur", "statut", "date", "lien", "note"]
MESURES = ("u", "m²", "kg", "kWh")
RELEVE, DEVIS, ESTIME = "relevé", "devis", "estimé"


class TablePrixInvalide(ValueError):
    """Une ligne de la table de prix ne peut pas être lue."""


@dataclass(frozen=True)
class Article:
    reference: str
    article: str
    vendeur: str
    mesure: str
    conditionnement: float
    unite_achat: str
    prix: float
    prix_max: float  # égal au prix, hors fourchette
    statut: str
    date: str
    lien: str = ""
    note: str = ""


def _nombre(texte: str) -> float:
    try:
        return float(texte.strip().replace(",", "."))
    except ValueError:
        return 0.0


def _article(n: int, ligne: dict[str, str]) -> Article:
    def exiger(condition: bool, quoi: str) -> None:
        if not condition:
            raise TablePrixInvalide(f"prix.csv, ligne {n} ({ligne['reference']}) : {quoi}")

    exiger(None not in ligne.values() and None not in ligne, "nombre de colonnes")
    prix, conditionnement = _nombre(ligne["prix_eur"]), _nombre(ligne["conditionnement"])
    prix_max = _nombre(ligne["prix_max_eur"]) if ligne["prix_max_eur"] else prix
    exiger(bool(ligne["reference"] and ligne["article"] and ligne["vendeur"] and ligne["unite_achat"]), "champ vide")
    exiger(ligne["mesure"] in MESURES, f"mesure « {ligne['mesure']} » ({', '.join(MESURES)})")
    exiger(conditionnement > 0, "conditionnement")
    exiger(prix > 0, f"prix « {ligne['prix_eur']} »")
    exiger(ligne["statut"] in (RELEVE, DEVIS, ESTIME), f"statut « {ligne['statut']} »")
    exiger(prix_max >= prix and (prix_max == prix or ligne["statut"] == ESTIME), "prix haut")
    try:
        datetime.date.fromisoformat(ligne["date"])
    except ValueError:
        exiger(False, f"date « {ligne['date']} » (AAAA-MM-JJ)")
    lien = ligne["lien"]
    exiger(lien.startswith("https://") if lien else ligne["statut"] == ESTIME, f"lien « {lien} »")
    return Article(ligne["reference"], ligne["article"], ligne["vendeur"], ligne["mesure"], conditionnement,
                   ligne["unite_achat"], prix, prix_max, ligne["statut"], ligne["date"], lien, ligne["note"])


def lire_prix(texte: str) -> dict[str, Article]:
    lecteur = csv.DictReader(io.StringIO(texte), delimiter=";")
    if lecteur.fieldnames != COLONNES:
        raise TablePrixInvalide(f"prix.csv : colonnes attendues {';'.join(COLONNES)}")
    table: dict[str, Article] = {}
    for n, ligne in enumerate(lecteur, start=2):
        article = _article(n, ligne)
        if article.reference in table:
            raise TablePrixInvalide(f"prix.csv, ligne {n} : {article.reference} en double")
        table[article.reference] = article
    return table


def table_versionnee() -> dict[str, Article]:
    return lire_prix(PRIX.read_text("utf-8"))
