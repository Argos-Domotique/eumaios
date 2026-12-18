"""La liste d’achat chiffrée : le distributeur complet, ou le bloc de dosage seul.
Principe porté de thyra (modele/porte/chiffrage.py).

D’où vient chaque ligne :

- **composants.json** : moteurs, capteurs, alimentation, socle, achats en plus de la
  carte, livraisons. Relus (sources.py), jamais recopiés dans prix.csv.
- **le devis des cartes**, relevé chez JLCPCB (sources.devis_cartes).
- **prix.csv** : quincaillerie, bois, filament, finitions, outils (prix.py).
- **le modèle** : il donne les quantités. Une pièce achetée est rangée dans COMPOSANTS
  ou ARTICLES, une pièce de bois dans _bois ; une pièce imprimée, à la maison, se compte
  au poids de filament et au courant de l’imprimante.
  Une pièce qu’aucune règle ne range est refusée.

Un prix est une fourchette (bas, haut), les deux égaux quand il est relevé. Une ligne sans
prix (la cuve, sur devis) est signalée, jamais comptée à zéro : le total est partiel.
"""

from __future__ import annotations

import csv
import io
import json
import math
import re
import unicodedata
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from functools import cached_property

from distributeur import assemblage, dosage, sources
from distributeur.fabrication import BOIS, CUVE, Element, elements
from distributeur.modele import Modele
from distributeur.piece import BOULEAU, CINTRABLE, Piece
from distributeur.prix import DEVIS, ESTIME, RELEVE, Article
from parametres import IMPRESSION_CM3_PAR_HEURE, IMPRESSION_KW, REPERE_EUR

COMPLET, BLOC = "distributeur", "bloc"

CAT_COMPOSANTS = "Moteurs, capteurs et alimentation"
CARTE = "Carte et branchements"
SOCLE = "Réservoir, gamelles et eau"
IMPRESSION = "Pièces imprimées"
CAT_BOIS = "Bois et finitions"
QUINCAILLERIE = "Quincaillerie"
LIVRAISONS = "Livraisons"
OUTILLAGE = "Outils"
CATEGORIES = (CAT_COMPOSANTS, CARTE, SOCLE, IMPRESSION, CAT_BOIS, QUINCAILLERIE, LIVRAISONS, OUTILLAGE)

MARGE_ACHAT = 0.15  # acheté en plus : les chutes du bois, les supports d’impression et leur courant
SANS_PRIX = "sans prix"
STATUTS = {"verifie": RELEVE, "estime": ESTIME}


class PieceSansAchat(ValueError):
    """Une pièce du modèle n’a pas de ligne d’achat : la ranger dans une règle."""


@dataclass(frozen=True)
class Regle:
    """Un article de prix.csv, et combien par exemplaire de la pièce."""

    reference: str
    par_exemplaire: int = 1


# Pièce du modèle → son article dans composants.json.
COMPOSANTS = {
    "Moteur du doseur": "moteur-doseur", "Moteur du bec": "moteur-bec", "Moteur de bascule": "moteur-bascule",
    "Contact de bascule": "fin-bascule", "Contact « doseur en place »": "fin-bascule",
    "Capteur de poids": "capteur-poids", "Palettes souples": "palettes", "Capteur de niveau": "niveau-reservoir",
    "Capteur du bidon": "niveau-eau", "Batterie": "batterie", "Bouton": "bouton", "Voyant": "voyant",
    "Gamelle": "gamelle", "Gamelle d’eau": "gamelle", "Bidon d’eau": "bidon", "Robinet du bidon": "bidon",
    "Câble 18 V": "rallonge",
}
AU_LOT = ("Palettes souples", "Robinet du bidon")  # une feuille pour les six ; livré avec le bidon

# Pièce du modèle → ses articles dans prix.csv.
ARTICLES = {
    "Patin": (Regle("PATIN-38x10"), Regle("VIS-BOIS-4,5x20")),
    "Bride du câble": (Regle("BRIDE-CABLE"), Regle("VIS-BOIS-3,5x16", 2)),
    "Lest": (Regle("LEST-5KG"),),
    "Ergots de la porte": (Regle("GOUPILLE-5x20"),),
    "Aimants de la porte": (Regle("AIMANT-10x3"),),
    "Loquet de la porte": (Regle("LOQUET-QUART-DE-TOUR"),),
    "Vis des anneaux": (Regle("VIS-BOIS-3,5x25"),),
    "Pions du couvercle": (Regle("PION-6x30"),),
    "Verrou du couvercle": (Regle("DOIGT-INDEXAGE-6"),),
    "Joint du réservoir": (Regle("FEUILLE-CAOUTCHOUC-3"),),
    "Vis du capteur de niveau": (Regle("VIS-M2x12"),),
    "Vis du loquet arrière du doseur": (Regle("VIS-M4x12"),),
    "Vis du loquet gauche du doseur": (Regle("VIS-M4x12"),),
    "Vis du moteur du doseur": (Regle("VIS-M3x8"),),
    "Vis du contact « doseur en place »": (Regle("VIS-M3x25"), Regle("ECROU-M3")),
    "Vis du moteur de bascule": (Regle("VIS-M4x14"), Regle("ECROU-M4")),
    "Vis du contact de bascule": (Regle("VIS-M3x18"), Regle("ECROU-M3")),
    "Vis basse du capteur": (Regle("VIS-FRAISEE-M4x30"),),
    "Vis haute du capteur": (Regle("VIS-M5x20"),),
    "Vis des taquets": (Regle("VIS-M4x16"),),
    "Vis du moteur du bec": (Regle("VIS-BOIS-3,5x20"),),
    "Entretoises de la carte": (Regle("ENTRETOISE-6x12"),),
    "Vis de la carte": (Regle("VIS-M3x18"),),
    "Aimants de la trappe": (Regle("AIMANT-8x3"),),
    "Loquet de la trappe": (Regle("LOQUET-QUART-DE-TOUR"),),
    "Mousse du capteur": (Regle("MOUSSE-6"),),
}
MATIERES = ("LEST-5KG", "FEUILLE-CAOUTCHOUC-3", "MOUSSE-6")  # à côté du bois : pas de la quincaillerie

# Ce que le modèle ne dessine pas, sauf les vis à bois (assemblage.py). Quantités estimées : (article, usage, complet, bloc).
NON_DESSINES = (
    ("COLLE-BOIS", "coller les panneaux de bois", 1, 1),
    ("COLLE-EPOXY", "coller les aimants, les ergots et les pions", 1, 0),
    ("PEINTURE", "peindre le bois", 1, 1),
    ("VERNIS", "vernir le socle et le couvercle", 1, 0),
    ("ABRASIF", "poncer avant la finition", 1, 1),
    ("DECOUPE-BOIS", "couper, percer et creuser les panneaux", 1, 0),
    ("DECOUPE-BOIS-BLOC", "couper, percer et creuser les panneaux", 0, 1),
)
OUTILS = {
    "OUTIL-PERCEUSE": "percer et visser", "OUTIL-FORETS": "percer les trous de chant",
    "OUTIL-SERRE-JOINTS": "tenir les panneaux pendant le collage", "OUTIL-TOURNEVIS": "visser les vis à bois",
    "OUTIL-SIX-PANS": "visser les vis à six pans creux", "OUTIL-CLES": "tenir les écrous",
    "OUTIL-METRE": "mesurer", "OUTIL-NIVEAU": "mettre le distributeur d’aplomb",
    "OUTIL-SANGLES": "serrer la peau du corps pendant le collage",
    "OUTIL-MULTIMETRE": "contrôler les branchements",
    "OUTIL-IMPRIMANTE-3D": "imprimer les pièces en plastique",
}
LIVRAISONS_A_LA_MAIN = ("VIS-EXPRESS", "SUPERMAGNETE", "THOMANN", "A-CHOISIR", "ATELIER", "GREEN-BATI", "ZOOPLUS",
                        "PEARL", "PROFICHEMIE")


@dataclass(frozen=True)
class Ligne:
    categorie: str
    reference: str
    designation: str  # la pièce, ou l’usage
    article: str
    vendeur: str
    besoin: float
    mesure: str
    quantite_achat: float
    unite_achat: str
    prix: float | None  # une unité d’achat, TTC ; None : sans prix
    prix_max: float | None
    statut: str  # vide : sans prix
    date: str
    lien: str = ""
    note: str = ""
    pieces: tuple[str, ...] = ()  # les désignations du modèle que la ligne achète

    @property
    def montant(self) -> float | None:
        return None if self.prix is None else round(self.quantite_achat * self.prix, 2)

    @property
    def montant_max(self) -> float | None:
        return None if self.prix_max is None else round(self.quantite_achat * self.prix_max, 2)


def _somme(lignes: Iterable[Ligne]) -> tuple[float, float]:
    chiffrees = [l for l in lignes if l.montant is not None]
    return round(sum(l.montant for l in chiffrees), 2), round(sum(l.montant_max for l in chiffrees), 2)


@dataclass(frozen=True)
class Chiffrage:
    portee: str
    lignes: tuple[Ligne, ...]

    @property
    def achats(self) -> list[Ligne]:
        """Sans les outils."""
        return [l for l in self.lignes if l.categorie != OUTILLAGE]

    @property
    def sans_prix(self) -> list[Ligne]:
        return [l for l in self.achats if l.montant is None]

    @property
    def total(self) -> tuple[float, float]:
        return _somme(self.achats)

    @property
    def sous_totaux(self) -> dict[str, tuple[float, float]]:
        return {c: _somme(l for l in self.lignes if l.categorie == c)
                for c in CATEGORIES if any(l.categorie == c for l in self.lignes)}

    @property
    def date(self) -> str:
        """Celle du prix le plus ancien."""
        return min(l.date for l in self.achats)


def _cle(texte: str) -> str:
    ascii_ = unicodedata.normalize("NFD", texte.replace("’", "-")).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Z0-9]+", "-", ascii_.upper()).strip("-")


def _au_centieme(x: float) -> float:
    """Au-dessus : une petite cale ne s’achète pas à zéro."""
    return math.ceil(round(x * 100, 4)) / 100


def nombre_de(piece: Piece) -> int:
    """Une pièce du modèle peut réunir plusieurs vis : « 4 × M3 × 8 mm »."""
    trouve = re.match(r"(\d+) × (?:M|Ø )", piece.section)
    return int(trouve[1]) if trouve else 1


@dataclass
class _Besoin:
    quantite: float = 0
    usages: list[str] = field(default_factory=list)
    pieces: list[str] = field(default_factory=list)

    def ajouter(self, quantite: float, usage: str, piece: str | None = None) -> None:
        self.quantite += quantite
        for liste, valeur in ((self.usages, usage), (self.pieces, piece)):
            if valeur and valeur not in liste:
                liste.append(valeur)


class _ListeAchat:
    def __init__(self, modele: Modele, prix: dict[str, Article], portee: str):
        self.prix, self.complet = prix, portee == COMPLET
        self.pieces = list(modele.pieces) if self.complet else modele.groupe(dosage.GROUPE)
        self.noms = list(dict.fromkeys(p.designation for p in self.pieces))
        self.modele = modele

    @cached_property
    def elements(self) -> list[Element]:
        return [e for e in elements(self.modele) if e.piece in self.noms]

    def combien(self, designation: str) -> int:
        return sum(nombre_de(p) for p in self.pieces if p.designation == designation)

    # --- Relu dans composants.json ---

    def _relue(self, categorie: str, c: dict, quantite: int, pieces: tuple[str, ...]) -> Ligne:
        return Ligne(categorie, _cle(c["id"]), c["fonction"], c["reference"], c["vendeur"], quantite, "u", quantite,
                     "pièce", c["prixEur"], c.get("prixMaxEur", c["prixEur"]), STATUTS[c.get("statut", "verifie")],
                     c["date"], c["lien"], c.get("note", ""), pieces)

    def composants(self) -> list[Ligne]:
        par_id: dict[str, list[str]] = {}
        for nom in self.noms:
            if nom in COMPOSANTS:
                par_id.setdefault(COMPOSANTS[nom], []).append(nom)
        lignes = []
        for categorie, liste in ((CAT_COMPOSANTS, sources.composants_achetes()), (CARTE, sources.achats_carte()),
                                 (SOCLE, sources.achats_socle())):
            for c in liste:
                noms = par_id.pop(c["id"], [])
                if noms or self.complet:  # le bloc secteur, les cordons… : utiles, non dessinés
                    quantite = sum(self.combien(n) for n in noms if n not in AU_LOT) or 1
                    lignes.append(self._relue(categorie, c, quantite, tuple(noms)))
        if par_id:
            raise PieceSansAchat(f"absents de composants.json : {', '.join(par_id)}")
        return lignes

    def carte(self) -> list[Ligne]:
        if "Carte" not in self.noms:
            return []
        d = sources.devis_cartes()
        return [Ligne(CARTE, "CARTE", "La carte électronique, assemblée",
                      f"{d['cartes']} cartes, le minimum, port et taxes compris", "JLCPCB", 1, "u", 1,
                      f"lot de {d['cartes']}", d["total_eur"], d["total_eur"], DEVIS, d["date"], "https://jlcpcb.com/",
                      "devis lu avant paiement ; la seconde carte sert de rechange", ("Carte",))]

    def cuve(self) -> list[Ligne]:
        if not set(CUVE) & set(self.noms):
            return []
        c = sources.reservoir()
        return [Ligne(SOCLE, "RESERVOIR", "Réservoir et son couvercle, sur mesure", c["reference"], c["vendeur"], 1, "u",
                      1, "pièce", c["prixEur"], c["prixEur"], "" if c["prixEur"] is None else RELEVE, c["date"], c["lien"],
                      c["prixNote"], CUVE)]

    def imprimees(self) -> list[Ligne]:
        """Imprimées à la maison : une bobine de filament pour toutes, et le courant de l’imprimante."""
        imprimees = [p for p in self.pieces if p.imprimee]
        if not imprimees:
            return []
        noms = tuple(dict.fromkeys(p.designation for p in imprimees))
        kg = sum(p.masse_kg for p in imprimees)
        kwh = sum(p.locale.Volume for p in imprimees) / 1000 / IMPRESSION_CM3_PAR_HEURE * IMPRESSION_KW
        return [self._au_prix(IMPRESSION, "FILAMENT-PETG-ALIMENTAIRE", "Toutes les pièces imprimées", kg, noms),
                self._au_prix(IMPRESSION, "ELECTRICITE", "Imprimer les pièces", kwh)]

    # --- Au prix de prix.csv ---

    def _au_prix(self, categorie: str, reference: str, designation: str, besoin: float,
                 pieces: tuple[str, ...] = ()) -> Ligne:
        if reference not in self.prix:
            raise PieceSansAchat(f"{reference} : absent de prix.csv ({designation})")
        a = self.prix[reference]
        if a.mesure == "u":
            achat = math.ceil(besoin / a.conditionnement)
        else:
            besoin = _au_centieme(besoin)
            achat = besoin * (1 + MARGE_ACHAT) / a.conditionnement
            achat = _au_centieme(achat) if a.unite_achat == a.mesure else math.ceil(achat)
        return Ligne(categorie, reference, designation, a.article, a.vendeur, besoin, a.mesure, achat, a.unite_achat,
                     a.prix, a.prix_max, a.statut, a.date, a.lien, a.note, pieces)

    def _bois(self, besoins: dict[str, _Besoin]) -> None:
        """Les panneaux, à la surface de leur rectangle ; les montants, dans un tasseau."""
        for e in self.elements:
            if e.famille != BOIS:
                continue
            largeur, hauteur, epaisseur = e.cotes
            surface, e_mm = largeur * hauteur * e.quantite / 1e6, round(epaisseur)
            if e.piece == "Montant de la porte":
                reference, quantite = "TASSEAU-50x27", e.quantite / 2  # deux par barre
            elif e.materiau == CINTRABLE:
                reference, quantite = "CINTRABLE-5", surface * e_mm / 5  # en couches de 5 mm
            else:
                reference, quantite = f"{'BOULEAU' if e.materiau == BOULEAU else 'CONTREPLAQUE'}-{e_mm}", surface
            besoins.setdefault(reference, _Besoin()).ajouter(quantite, e.piece, e.piece)

    def a_la_main(self) -> list[Ligne]:
        besoins: dict[str, _Besoin] = {}
        self._bois(besoins)
        for nom in self.noms:
            for regle in ARTICLES.get(nom, ()):
                besoins.setdefault(regle.reference, _Besoin()).ajouter(
                    regle.par_exemplaire * self.combien(nom), nom, nom)
        for reference, usage, complet, bloc in NON_DESSINES:
            if quantite := complet if self.complet else bloc:
                besoins.setdefault(reference, _Besoin()).ajouter(quantite, usage)
        for reference, nombre in assemblage.nombres(self.modele.parametres, bloc=not self.complet).items():
            besoins.setdefault(reference, _Besoin()).ajouter(nombre, "assembler les panneaux de bois")
        visserie = set(assemblage.LONGUEURS) | {r.reference for regles in ARTICLES.values() for r in regles} - set(MATIERES)
        lignes = []
        for reference, b in besoins.items():
            usages = ", ".join(b.usages)
            lignes.append(self._au_prix(QUINCAILLERIE if reference in visserie else CAT_BOIS, reference,
                                        usages[:1].upper() + usages[1:], b.quantite, tuple(b.pieces)))
        return sorted(lignes, key=lambda l: (CATEGORIES.index(l.categorie), l.categorie == QUINCAILLERIE and l.reference))

    def livraisons(self, achats: list[Ligne]) -> list[Ligne]:
        vendeurs = Counter()
        for l in achats:
            vendeurs[l.vendeur] += l.montant or 0
        lignes = []
        for c in sources.livraisons():
            if c["vendeur"] not in vendeurs:
                continue
            prix = (sources.livraison_gotronic(vendeurs["GoTronic"]) if c["vendeur"] == "GoTronic" else c["prixEur"])
            lignes.append(Ligne(LIVRAISONS, f"LIVRAISON-{_cle(c['vendeur'])}", c["vendeur"], "Livraison", c["vendeur"], 1,
                                "u", 1, "envoi", prix, c.get("prixMaxEur", prix), STATUTS[c["statut"]], c["date"],
                                c["lien"], c.get("note", "")))
        for cle in LIVRAISONS_A_LA_MAIN:
            vendeur = self.prix[f"LIVRAISON-{cle}"].vendeur
            if vendeur in vendeurs:
                lignes.append(self._au_prix(LIVRAISONS, f"LIVRAISON-{cle}", vendeur, 1))
        return lignes

    def outils(self) -> list[Ligne]:
        return [self._au_prix(OUTILLAGE, reference, usage[:1].upper() + usage[1:], 1) for reference, usage in OUTILS.items()]


def chiffrer(modele: Modele, prix: dict[str, Article], portee: str = COMPLET) -> Chiffrage:
    d = _ListeAchat(modele, prix, portee)
    achats = d.composants() + d.carte() + d.cuve() + d.imprimees() + d.a_la_main()
    oubliees = [n for n in d.noms if n not in {p for l in achats for p in l.pieces}]
    if oubliees:
        raise PieceSansAchat(f"sans ligne d’achat : {', '.join(oubliees)} (chiffrage.COMPOSANTS ou ARTICLES)")
    lignes = achats + d.livraisons(achats) + d.outils()
    return Chiffrage(portee, tuple(sorted(lignes, key=lambda l: CATEGORIES.index(l.categorie))))


# --- Ce qui se publie ---------------------------------------------------------------------

COLONNES = ["categorie", "reference", "designation", "article", "vendeur", "besoin", "mesure", "quantite_achat",
            "unite_achat", "prix_eur", "prix_max_eur", "montant_eur", "montant_max_eur", "statut", "date", "lien", "note"]


def _virgule(x: float | None, decimales: int | None = None) -> str:
    if x is None:
        return SANS_PRIX
    return (f"{x:g}" if decimales is None else f"{x:.{decimales}f}").replace(".", ",")


def csv_chiffrage(c: Chiffrage) -> str:
    tampon = io.StringIO()
    sortie = csv.DictWriter(tampon, COLONNES, delimiter=";", lineterminator="\n", restval="")
    sortie.writeheader()
    for l in c.lignes:
        sortie.writerow({
            "categorie": l.categorie, "reference": l.reference, "designation": l.designation, "article": l.article,
            "vendeur": l.vendeur, "besoin": _virgule(l.besoin), "mesure": l.mesure,
            "quantite_achat": _virgule(l.quantite_achat), "unite_achat": l.unite_achat,
            "prix_eur": _virgule(l.prix, 2), "prix_max_eur": _virgule(l.prix_max, 2),
            "montant_eur": _virgule(l.montant, 2), "montant_max_eur": _virgule(l.montant_max, 2),
            "statut": l.statut, "date": l.date, "lien": l.lien, "note": l.note})

    def somme(categorie: str, designation: str, montants: tuple[float, float]) -> None:
        sortie.writerow({"categorie": categorie, "designation": designation, "montant_eur": _virgule(montants[0], 2),
                         "montant_max_eur": _virgule(montants[1], 2)})

    for categorie, montants in c.sous_totaux.items():
        somme("Sous-total", categorie + (" (hors total)" if categorie == OUTILLAGE else ""), montants)
    manque = f"Total partiel, sans : {', '.join(l.designation for l in c.sans_prix)}" if c.sans_prix else "Total"
    somme("Total", manque, c.total)
    return tampon.getvalue()


def _donnees(c: Chiffrage) -> dict:
    return {
        "total_eur": c.total, "date": c.date, "sans_prix": [l.designation for l in c.sans_prix],
        "categories": [{"nom": nom, "hors_total": nom == OUTILLAGE, "montant_eur": montants, "lignes": [{
            "reference": l.reference, "designation": l.designation, "article": l.article, "vendeur": l.vendeur,
            "besoin": l.besoin, "mesure": l.mesure, "quantite_achat": l.quantite_achat, "unite_achat": l.unite_achat,
            "prix_eur": [l.prix, l.prix_max], "montant_eur": [l.montant, l.montant_max], "statut": l.statut,
            "date": l.date, "lien": l.lien, "note": l.note, "pieces": l.pieces,
        } for l in c.lignes if l.categorie == nom]} for nom, montants in c.sous_totaux.items()],
    }


def json_chiffrage(complet: Chiffrage, bloc: Chiffrage) -> str:
    """Ce que lit la page « Liste des pièces chiffrée »."""
    return json.dumps({"repere_eur": REPERE_EUR, "distributeur": _donnees(complet), "bloc": _donnees(bloc)},
                      ensure_ascii=False, indent=1) + "\n"
