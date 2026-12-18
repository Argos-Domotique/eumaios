"""Les chiffres que le site affiche, tous tirés du modèle : encombrement, poids,
hauteur où verser le sac, câble 18 V, stabilité, charge de la pesée et pièces imprimées."""

from __future__ import annotations

import json

from distributeur import sources
from distributeur.alimentation import alimentation
from distributeur.dosage import GROUPE, charge_pesee, poche_g
from distributeur.impression import fiche_impression
from distributeur.modele import Modele
from distributeur.stabilite import calculer, poussee, volumes_l
from parametres import (
    CAPTEUR_POIDS_MAX_G, CROQUETTES_KG_PAR_LITRE, DISTANCE_PRISE_M, HAUTEUR_DE_REMPLISSAGE_MAX, MARGE_MASSES, ChienDresse,
)


def fiche(modele: Modele, chien: ChienDresse) -> dict:
    p, b = modele.parametres, modele.boite_englobante
    reservoir, bidon = volumes_l(modele)
    croquettes = p.reservoir_litres * CROQUETTES_KG_PAR_LITRE
    cas = calculer(modele, chien)
    return {
        "source": "modele/parametres.py",
        "avertissement": "Distributeur ni construit ni essayé. Poids et stabilité : des estimations.",
        "encombrement_mm": {"largeur": round(b.XLength), "longueur": round(b.YLength), "hauteur": round(b.ZLength)},
        # On verse par le haut du réservoir, couvercle retiré.
        "remplissage_mm": {"hauteur": round(p.corps_haut), "repere": HAUTEUR_DE_REMPLISSAGE_MAX},
        "poids_kg": {
            "vide": round(modele.masse_kg),
            "croquettes": round(croquettes),
            "eau": round(p.bidon_litres),
            "plein": round(modele.masse_kg + croquettes + p.bidon_litres),
        },
        "volumes_l": {"reservoir": round(reservoir, 1), "bidon": round(bidon, 1)},
        "reservoir": {
            "diametre_mm": sources.reservoir()["diametreMm"],
            "hauteur_mm": round(p.reservoir_haut - p.reservoir_bas),
            "sortie_mm": p.reservoir_sortie,
            "pente_deg": sources.reservoir()["penteDeg"],
        },
        "cable": fiche_cable(modele),
        "stabilite": {
            "chien": {
                "masse_kg": chien.masse_kg,
                "hauteur_pattes_mm": chien.hauteur_pattes,
                "recul_centre_mm": chien.recul_centre,
                "elan": chien.elan,
                "poussee_n": round(poussee(chien)),
            },
            "marge_masses": MARGE_MASSES,
            "lest_kg": p.lest_kg,
            "lest_necessaire_kg": round(max(c.lest_necessaire_kg for c in cas), 1),
            "cas": [{
                "reservoir_plein": c.reservoir_plein,
                "bidon_plein": c.bidon_plein,
                "masse_kg": round(c.masse_kg),
                "poussee_max_sans_lest_n": round(c.poussee_max_sans_lest_n),
                "poussee_max_n": round(c.poussee_max_n),
                "chien_max_kg": round(c.chien_max_kg),
            } for c in cas],
        },
        "bloc_de_dosage": fiche_bloc(modele),
    }


def fiche_cable(modele: Modele) -> dict:
    """Jusqu’où va le câble, et ce que la carte reçoit au pire."""
    a = alimentation(modele.parametres)
    return {
        "bloc_m": a.cable_bloc_m,
        "rallonge_m": a.rallonge_m,
        "dans_le_meuble_m": round(a.dans_le_meuble_m, 2),
        "portee_m": round(a.portee_m, 2),
        "prise_m": DISTANCE_PRISE_M,
        "puissance_w": a.puissance_w,
        "courant_a": round(a.courant_a, 2),
        "courant_max_a": a.courant_max_a,
        "tension_bloc_v": a.tension_bloc_v,
        "chute_v": round(a.chute_v, 2),
        "tension_carte_v": round(a.tension_carte_v, 2),
        "entree_min_v": a.entree_min_v,
    }


def fiche_bloc(modele: Modele) -> dict:
    """Le bloc de dosage : sa masse, ce que porte le capteur, l’impression."""
    charge = charge_pesee(modele.parametres, modele.pieces)
    return {
        "masse_kg": round(sum(p.masse_kg for p in modele.groupe(GROUPE)), 1),
        "poche_g": round(poche_g(modele.parametres)),
        "pesee_g": {
            "pieces": round(charge.pieces_g),
            "croquettes": round(charge.croquettes_g),
            "choc": round(charge.choc_g),
            "total": round(charge.total_g),
            "limite": CAPTEUR_POIDS_MAX_G,
        },
        "impression": fiche_impression(modele),
    }


def json_fiche(modele: Modele, chien: ChienDresse) -> str:
    return json.dumps(fiche(modele, chien), ensure_ascii=False, indent=2) + "\n"
