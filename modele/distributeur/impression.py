"""Les pièces imprimées : leur paroi, leur taille, leur volume et leur prix estimé,
comparés à l’estimation de choix-doseur (composants/composants.json)."""

from __future__ import annotations

import math

import Part

from distributeur import sources
from distributeur.dosage import ESTIMEES
from distributeur.modele import Modele
from distributeur.piece import PA12, Piece
from parametres import IMPRESSION_MAX_MM, LISSAGE_MAX_MM


def cotes_mm(piece: Piece) -> tuple[float, float, float]:
    """Mesurées sur ses points : BoundBox déborde sur une forme coupée en biais."""
    points, _ = piece.locale.tessellate(0.1)
    return tuple(max(axe) - min(axe) for axe in zip(*((q.x, q.y, q.z) for q in points)))


def _tient(piece: Piece, maxi_mm: tuple[float, float, float]) -> bool:
    return all(cote <= maxi for cote, maxi in zip(sorted(cotes_mm(piece)), sorted(maxi_mm)))


def tient_dans_la_machine(piece: Piece) -> bool:
    return _tient(piece, IMPRESSION_MAX_MM)


def se_polit(piece: Piece) -> bool:
    """Une pièce au contact des croquettes doit pouvoir être polie."""
    return _tient(piece, LISSAGE_MAX_MM)


POINTS_PAR_FACE = 10


def part_mince(piece: Piece, paroi: float) -> float:
    """La part de la surface sous laquelle il y a moins de matière que `paroi`.

    Au milieu de quelques triangles de chaque face, on s’enfonce tout droit de
    `paroi`. Un bord coupé en biais compte comme mince : il en reste toujours un peu."""
    mince = total = 0.0
    for solide in piece.locale.Solids:
        for face in solide.Faces:
            points, triangles = face.tessellate(0.5)
            essais = minces = 0
            for i, j, k in triangles[::max(1, len(triangles) // POINTS_PAR_FACE)]:
                a, b, c = points[i], points[j], points[k]
                croix = (b - a).cross(c - a)
                if croix.Length < 0.02:
                    continue
                centre, normale = (a + b + c) / 3, croix / croix.Length
                # Au milieu d’un triangle, une face courbe est un peu décalée : on part d’elle.
                centre = face.distToShape(Part.Vertex(centre))[1][0][0]
                dedans = normale if solide.isInside(centre + normale * 0.1, 1e-6, False) else -normale
                essais += 1
                minces += not all(solide.isInside(centre + dedans * h, 1e-6, False)
                                  for h in (0.1, paroi / 2, paroi - 0.05))
            if essais:
                total += face.Area
                mince += face.Area * minces / essais
    return mince / total


def fiche_impression(modele: Modele) -> dict:
    """Le volume de chaque pièce imprimée, à côté de ce que choix-doseur comptait."""
    bas, haut = sources.tarif_impression()
    estimes = {id_: sources.composant(id_)["volumeCm3"] for id_ in ESTIMEES.values()}
    pieces = []
    for piece in modele.pieces:
        if not piece.imprimee:
            continue
        pieces.append({
            "designation": piece.designation,
            "alimentaire": piece.materiau == PA12,
            # Au millimètre supérieur, sauf un dixième : le même résultat sous macOS et Linux.
            "cotes_mm": [math.ceil(c - 0.1) for c in cotes_mm(piece)],
            "volume_cm3": round(piece.locale.Volume / 1000),
            "estimation": ESTIMEES.get(piece.designation),
        })
    total = sum(p["volume_cm3"] for p in pieces)
    return {
        "pieces": pieces,
        "estimations_cm3": estimes,
        "dessine_des_estimees_cm3": sum(p["volume_cm3"] for p in pieces if p["estimation"]),
        "total_cm3": total,
        "total_estime_cm3": sum(estimes.values()),
        "prix_eur": [round(total * bas), round(total * haut)],
        "prix_estime_eur": [round(sum(estimes.values()) * bas), round(sum(estimes.values()) * haut)],
    }
