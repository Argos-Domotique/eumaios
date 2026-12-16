"""Les chiffres que la page « Vue 3D » affiche : encombrement, poids, hauteur de
versement et stabilité, tous tirés du modèle."""

from __future__ import annotations

import json

from distributeur.modele import Modele
from distributeur.stabilite import calculer, poussee, volumes_l
from parametres import CROQUETTES_KG_PAR_LITRE, HAUTEUR_DE_VERSEMENT_MAX, MARGE_MASSES, ChienDresse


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
        "versement_mm": {"hauteur": round(p.corps_haut), "repere": HAUTEUR_DE_VERSEMENT_MAX},
        "poids_kg": {
            "vide": round(modele.masse_kg),
            "croquettes": round(croquettes),
            "eau": round(p.bidon_litres),
            "plein": round(modele.masse_kg + croquettes + p.bidon_litres),
        },
        "volumes_l": {"reservoir": round(reservoir, 1), "bidon": round(bidon, 1)},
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
    }


def json_fiche(modele: Modele, chien: ChienDresse) -> str:
    return json.dumps(fiche(modele, chien), ensure_ascii=False, indent=2) + "\n"
