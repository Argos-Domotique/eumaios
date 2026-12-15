"""Régénère le projet KiCad et les données du site depuis ``carte.py``.

    python3 electronique/generer.py

Écrit ``electronique/eumaios.kicad_sch``, son projet et sa bibliothèque, et
``docs-site/static/electronique/carte.json``. Les exports du schéma viennent
ensuite de ``kicad-cli`` (``exporter.py``).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))

import bilan  # noqa: E402
import carte  # noqa: E402
import energie  # noqa: E402
import kicad  # noqa: E402
from catalogue import ARTICLES, DATE_RELEVE  # noqa: E402

DEPOT = ICI.parent
LIVRABLES = DEPOT / "docs-site" / "static" / "electronique"
NOM_DONNEES = "carte.json"


def _plage(p: energie.Plage, chiffres: int = 2) -> dict:
    return {"nominal": round(p.nominal, chiffres), "mini": round(p.mini, chiffres), "maxi": round(p.maxi, chiffres)}


def _puces() -> list[dict]:
    """Une ligne par modèle de puce, avec toutes ses références."""
    modeles: dict[str, list[carte.Composant]] = {}
    for c in carte.COMPOSANTS:
        if c.puce:
            modeles.setdefault(c.article, []).append(c)
    return [{
        "references": [c.reference for c in composants],
        "modele": ARTICLES[cle].modele,
        "roles": [c.role for c in composants],
        "article": ARTICLES[cle].code,
        "page": ARTICLES[cle].page,
        "fiche": ARTICLES[cle].fiche,
        "stock": ARTICLES[cle].stock,
        "remplacant": ARTICLES[cle].remplacant,
    } for cle, composants in modeles.items()]


def _recharge(batterie: str, cavalier: bool) -> dict:
    r = bilan.recharge(batterie, cavalier)
    return {"batterie": bilan.BATTERIES[batterie].nom, "cavalier": cavalier,
            "depart": round(r["depart"], 2), "fin": r["fin"], "duree_h": round(r["duree_h"])}


def donnees() -> dict:
    """Ce que la page affiche et ce que les versions suivantes relisent."""
    fenetre = energie.fenetre_de_temperature()
    return {
        "source": "electronique/carte.py",
        "avertissement": "Carte ni commandée ni essayée. Puissances, autonomies et durées : des estimations, "
                         "à mesurer au banc d’essai.",
        "date_releve": DATE_RELEVE,
        "connecteurs": list(carte.CONNECTEURS),
        "puces": _puces(),
        "composants": [{"reference": c.reference, "valeur": c.valeur, "role": c.role,
                        "article": ARTICLES[c.article].code if c.article else None}
                       for c in carte.COMPOSANTS],
        "broches_esp32": [
            {"broche": nom, "connecteur": numero,
             "signal": carte.AFFECTATION_ESP32[nom][0] if nom in carte.AFFECTATION_ESP32 else None,
             "usage": (carte.AFFECTATION_ESP32[nom][1] if nom in carte.AFFECTATION_ESP32
                       else carte.BROCHES_A_EVITER.get(nom, "libre"))}
            for numero, nom in carte.ESP32_DEVKITC_1 if nom.startswith("GPIO")
        ],
        "entree_V": list(energie.ENTREE_V),
        "charge": {
            "courant_A": _plage(energie.courant_de_charge()),
            "sans_cavalier_V": _plage(energie.tension_de_charge(False)),
            "avec_cavalier_V": _plage(energie.tension_de_charge(True)),
            "froid_C": _plage(fenetre.froid, 1),
            "chaud_C": _plage(fenetre.chaud, 1),
        },
        "coupure_basse": {
            "coupure_V": _plage(energie.seuil_de_coupure()),
            "remise_V": _plage(energie.seuil_de_remise()),
            "courant_apres_coupure_uA": round(energie.courant_apres_coupure_uA()),
            "module_mini_V": round(energie.v_module_sur_batterie_mini(), 1),
        },
        "fusible_A": energie.FUSIBLE_A,
        "mesures": {
            "batterie_au_plus_V": round(energie.tension_mesuree("MESURE_BATTERIE", energie.ENTREE_V[1]).maxi, 2),
            "secteur_au_plus_V": round(energie.tension_mesuree("PRESENCE_SECTEUR", energie.ENTREE_V[1]).maxi, 2),
        },
        "tensions": [
            {"nom": "6 V", "usage": "Servomoteurs du bec et de la pesée", "tension_V": _plage(energie.tension_6v()),
             "courant_A": round(energie.courant_disponible_6v(), 1)},
            {"nom": "5 V", "usage": "ESP32-S3, encodeur du doseur, capteur d’eau",
             "tension_V": _plage(energie.tension_5v()), "courant_A": 3.0},
            {"nom": "3,3 V", "usage": "Autres capteurs", "tension_V": _plage(energie.tension_3v3()),
             "courant_A": 0.6},
        ],
        "bilan": {
            "bloc_W": bilan.PUISSANCE_BLOC_W,
            "sans_cavalier": [bilan.puissance_du_bloc(a) for a in (2, 3)],
            "avec_cavalier": [bilan.puissance_du_bloc(a, cavalier=True) for a in (2, 3)],
            "servomoteurs_bloques_W": round(bilan.puissance_servomoteurs_W(), 1),
        },
        "autonomie": [
            {"batterie": b.nom, "part_utile": b.part_utile,
             "jours": {str(n): round(bilan.autonomie_jours(cle, n), 1) for n in (2, 6)}}
            for cle, b in bilan.BATTERIES.items()
        ],
        "recharge": [_recharge("plomb", False), _recharge("lifepo4", False), _recharge("lifepo4", True)],
    }


def ecrire_tout(dossier_kicad: Path = ICI, dossier_livrables: Path = LIVRABLES) -> list[Path]:
    for dossier in (dossier_kicad, dossier_livrables):
        dossier.mkdir(parents=True, exist_ok=True)
    fichiers = {
        dossier_kicad / "eumaios.kicad_sch": kicad.schema(),
        dossier_kicad / "eumaios.kicad_pro": kicad.projet(),
        dossier_kicad / "eumaios.kicad_sym": kicad.bibliotheque(),
        dossier_kicad / "sym-lib-table": kicad.table_des_bibliotheques(),
        dossier_livrables / NOM_DONNEES: json.dumps(donnees(), ensure_ascii=False, indent=2) + "\n",
    }
    for chemin, texte in fichiers.items():
        chemin.write_text(texte, "utf-8")
    return list(fichiers)


if __name__ == "__main__":
    for chemin in ecrire_tout():
        print(chemin.relative_to(DEPOT))
