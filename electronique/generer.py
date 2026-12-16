"""Régénère le projet KiCad et les données du site depuis ``carte.py``.

    python3 electronique/generer.py

Écrit ``electronique/eumaios.kicad_sch``, ``eumaios.kicad_pcb``, leur projet et
leurs bibliothèques, ``docs-site/static/electronique/carte.json`` et, dans
``fabrication/``, tout ce qui ne demande pas KiCad. Les exports du schéma
(``exporter.py``) et les Gerbers (``fabrication.py``) viennent ensuite de
``kicad-cli``. Les pistes sont relues, jamais recalculées (``router.py``).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))

import bilan  # noqa: E402
import capteurs  # noqa: E402
import carte  # noqa: E402
import controles  # noqa: E402
import energie  # noqa: E402
import fabrication  # noqa: E402
import kicad  # noqa: E402
import moteurs  # noqa: E402
import pcb  # noqa: E402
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


def _connecteurs() -> list[dict]:
    """Chaque connecteur et, pour un moteur ou un capteur, ce que la carte lui fournit."""
    lignes = []
    for c in carte.CONNECTEURS:
        a = moteurs.alimentation(c.reference) or capteurs.alimentation(c.reference)
        lignes.append({
            "reference": c.reference, "branche": c.branche, "pieces": list(c.pieces),
            "moteur": c.moteur, "reserve": c.reserve, "sens": c.sens,
            "broches": [b.nom for b in carte.composant(c.reference).broches],
            "fournit": a and {"texte": a.texte, "mini_V": round(a.mini_V, 2), "maxi_V": round(a.maxi_V, 2),
                              "courant_A": round(a.courant_A, 4)},
        })
    return lignes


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
        "connecteurs": _connecteurs(),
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
        "broches_extenseur": [{"broche": broche, "signal": reseau, "usage": usage}
                              for broche, (reseau, usage) in carte.AFFECTATION_EXTENSION.items()],
        "adresses_i2c": [{"composant": nom, "adresse": f"0x{adresse:02X}"}
                         for nom, adresse in capteurs.ADRESSES_I2C.items()],
        "consommation": {
            "postes": [{"poste": p.nom, "tension": p.rail, "courant_mA": round(p.courant_A * 1000, 1)}
                       for p in capteurs.CONSOMMATIONS],
            "totaux_mA": {rail: round(capteurs.courant_total(rail) * 1000) for rail in ("5 V", "3,3 V")},
        },
        "horloge": {"pile_ans": round(capteurs.duree_de_la_pile_ans(), 1),
                    "derive_s_par_an": round(capteurs.derive_s_par_an())},
        "entree_V": list(energie.ENTREE_V),
        "charge": {
            "courant_A": _plage(energie.courant_de_charge()),
            "sans_cavalier_V": _plage(energie.tension_de_charge(False)),
            "avec_cavalier_V": _plage(energie.tension_de_charge(True)),
            # Sous cette tension à l’entrée, le chargeur réduit son courant.
            "bloc_faible_V": _plage(energie.seuil_bloc_faible()),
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
        "moteurs": {
            "limite_A": _plage(moteurs.limite_de_courant("DOSEUR", consigne=1)),
            "plafond_A": energie.COURANT_DOSEUR_MAX_A,
            "consigne_2A": round(moteurs.consigne_pour("DOSEUR", 2.0), 2),
            "coupure_ms": round(moteurs.duree_de_coupure_s() * 1000),
            "sortie_12V": _plage(moteurs.tension_12v()),
        },
        "tensions": [
            {"nom": "6 V", "usage": "Servomoteurs du bec et de la pesée", "tension_V": _plage(energie.tension_6v()),
             "courant_A": round(energie.courant_disponible_6v(), 1)},
            {"nom": "5 V", "usage": "ESP32-S3, encodeurs, capteur d’eau, voyant",
             "tension_V": _plage(energie.tension_5v()), "courant_A": energie.COURANTS_MAX_A["5 V"]},
            {"nom": "3,3 V", "usage": "Autres capteurs, horloge", "tension_V": _plage(energie.tension_3v3()),
             "courant_A": energie.COURANTS_MAX_A["3,3 V"]},
        ],
        "bilan": {
            "bloc_W": energie.PUISSANCE_BLOC_W,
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
        "controles": controles.description(),
    }


def ecrire_tout(dossier_kicad: Path = ICI, dossier_livrables: Path = LIVRABLES) -> list[Path]:
    dossier_fabrication = dossier_livrables / fabrication.DOSSIER.name
    for dossier in (dossier_kicad, dossier_livrables, dossier_fabrication):
        dossier.mkdir(parents=True, exist_ok=True)
    fichiers = {
        dossier_kicad / "eumaios.kicad_sch": kicad.schema(),
        dossier_kicad / "eumaios.kicad_pro": pcb.projet(),
        dossier_kicad / "eumaios.kicad_pcb": pcb.carte_imprimee(),
        dossier_kicad / "eumaios.kicad_sym": kicad.bibliotheque(),
        dossier_kicad / "sym-lib-table": kicad.table_des_bibliotheques(),
        dossier_kicad / "fp-lib-table": pcb.table_des_empreintes(),
        dossier_livrables / NOM_DONNEES: json.dumps(donnees(), ensure_ascii=False, indent=2) + "\n",
        **{dossier_fabrication / nom: texte for nom, texte in fabrication.fichiers_sans_kicad().items()},
    }
    for chemin, texte in fichiers.items():
        chemin.write_text(texte, "utf-8")
    return list(fichiers)


if __name__ == "__main__":
    for chemin in ecrire_tout():
        print(chemin.relative_to(DEPOT))
