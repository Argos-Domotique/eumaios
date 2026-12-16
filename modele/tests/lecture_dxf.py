"""Lecture minimale des DXF de distributeur.fichiers, pour les tests : écrite à part,
elle ne reprend rien du code qui les écrit."""

from __future__ import annotations

import math


def lire(texte: str) -> list[tuple[str, dict]]:
    """Les entités : (calque, {cercle: (x, y, r)}) ou (calque, {sommets: [(x, y, bombement)]})."""
    lignes = texte.split("\r\n")
    paires = [(int(c), v) for c, v in zip(lignes[0:-1:2], lignes[1::2])]
    assert paires[-1] == (0, "EOF")
    entites, blocs = [], []
    for code, valeur in paires[paires.index((2, "ENTITIES")) + 1:]:
        if code == 0:
            blocs.append((valeur, {}))
        else:
            blocs[-1][1][code] = valeur
    for genre, champs in blocs:
        if genre == "CIRCLE":
            entites.append((champs[8], {"cercle": tuple(float(champs[c]) for c in (10, 20, 40))}))
        elif genre == "POLYLINE":
            assert int(champs[70]) & 1, "contour ouvert"
            entites.append((champs[8], {"sommets": []}))
        elif genre == "VERTEX":
            entites[-1][1]["sommets"].append((float(champs[10]), float(champs[20]), float(champs.get(42, 0))))
    return entites


def points(entite: dict, pas: int = 200) -> list[tuple[float, float]]:
    if "cercle" in entite:
        x, y, r = entite["cercle"]
        return [(x + r * math.cos(math.tau * i / pas), y + r * math.sin(math.tau * i / pas)) for i in range(pas)]
    sommets, sortie = entite["sommets"], []
    for (x0, y0, b), (x1, y1, _) in zip(sommets, sommets[1:] + sommets[:1]):
        sortie.append((x0, y0))
        if b:  # l’arc tourne autour de son centre, en nombres complexes
            angle = 4 * math.atan(b)
            a, c, tour = complex(x0, y0), complex(x1, y1), complex(math.cos(angle), math.sin(angle))
            centre = (c - a * tour) / (1 - tour)
            for i in range(1, pas):
                q = centre + (a - centre) * complex(math.cos(angle * i / pas), math.sin(angle * i / pas))
                sortie.append((q.real, q.imag))
    return sortie


def aire(entite: dict) -> float:
    if "cercle" in entite:
        return math.pi * entite["cercle"][2] ** 2
    s = points(entite)
    return abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(s, s[1:] + s[:1]))) / 2


def etendue(entites) -> tuple[float, float]:
    xs, ys = zip(*(q for _, e in entites for q in points(e)))
    return max(xs) - min(xs), max(ys) - min(ys)


def contient(grand: dict, petit: dict) -> bool:
    """Le milieu de `petit` est dans `grand`, plus large que lui."""
    if aire(petit) >= aire(grand):
        return False
    xs, ys = zip(*points(petit))
    x, y = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    tour, dedans = points(grand), False
    for (x0, y0), (x1, y1) in zip(tour, tour[1:] + tour[:1]):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            dedans = not dedans
    return dedans
