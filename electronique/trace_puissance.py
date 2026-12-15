"""Relit le tracé enregistré et vérifie que chaque trajet de puissance tient son courant.

Une piste compte si elle a la largeur que demande son courant. Plus étroite,
elle ne compte que contre une pastille du même réseau (``COL_MM``) : ce bout
court est refroidi par le cuivre qui le borde. Un changement de face demande
assez de traversées groupées.
"""

from __future__ import annotations

import math

import courants
import pcb
from courants import Trajet

COL_MM = 2.0        # longueur tolérée d’un resserrement contre une pastille
PLAQUE_MM = 0.6     # largeur des pistes qui soudent un groupe de traversées, sur les deux faces


def _distance(p, a, b) -> float:
    ux, uy = b[0] - a[0], b[1] - a[1]
    l2 = ux * ux + uy * uy
    t = min(1, max(0, ((p[0] - a[0]) * ux + (p[1] - a[1]) * uy) / l2)) if l2 else 0
    return math.dist(p, (a[0] + t * ux, a[1] + t * uy))


def _a_la_pastille(p, q) -> float:
    return math.hypot(max(0, abs(p[0] - q.x) - q.dx), max(0, abs(p[1] - q.y) - q.dy))


def _se_touchent(s, t) -> bool:
    """Deux bouts de piste (faces, a, b, demi-largeur) dont le cuivre se recouvre."""
    if not s[0] & t[0]:
        return False
    axe = min(_distance(s[1], t[1], t[2]), _distance(s[2], t[1], t[2]), _distance(t[1], s[1], s[2]),
              _distance(t[2], s[1], s[2]))
    return axe < max(s[3], t[3])  # l’axe de l’une entre dans l’autre : pas un simple frôlement


def _plaques(trous, pistes) -> list[list]:
    """Les traversées réunies sur les deux faces par une même piste large : elles
    forment une plaque et se partagent le courant."""
    plaques = [[t] for t in trous]
    cernes = {}
    for p in pistes:
        if p.largeur >= PLAQUE_MM:
            membres = tuple(sorted((t.x, t.y) for t in trous if (t.x, t.y) in p.points))
            if len(membres) > 2:
                cernes.setdefault(membres, set()).add(p.couche)
    for membres, faces in cernes.items():
        if len(faces) == 2:
            cx, cy = sum(x for x, _ in membres) / len(membres), sum(y for _, y in membres) / len(membres)
            rayon = math.dist((cx, cy), membres[0])
            plaques.append([t for t in trous if math.dist((cx, cy), (t.x, t.y)) <= rayon + 1e-3])
    return plaques


def atteintes(trajet: Trajet, depart: tuple[str, str], pistes=None, traversees=None) -> set[tuple[str, str]]:
    """Les pastilles que ``depart`` rejoint par du cuivre assez large."""
    if pistes is None:
        pistes, traversees = pcb.pistes_du_routeur()
    largeur = courants.largeur_min(trajet.courant)
    pastilles = [q for q in pcb.pastilles_posees() if q.reseau == trajet.reseau]
    troncons = []
    for p in pistes:
        if p.reseau == trajet.reseau:
            for a, b in zip(p.points, p.points[1:]):
                au_col = any(p.couche in q.faces and max(_a_la_pastille(a, q), _a_la_pastille(b, q)) <= COL_MM
                             for q in pastilles)
                if p.largeur >= largeur - 1e-9 or au_col:
                    troncons.append((frozenset({p.couche}), a, b, p.largeur / 2))
    for plaque in _plaques([t for t in traversees if t.reseau == trajet.reseau], pistes):
        if sum(courants.courant_d_une_traversee(t.percage) for t in plaque) >= trajet.courant:
            x, y = sum(t.x for t in plaque) / len(plaque), sum(t.y for t in plaque) / len(plaque)
            rayon = min(math.dist((x, y), (t.x, t.y)) + t.diametre / 2 for t in plaque)
            troncons.append((frozenset({"F.Cu", "B.Cu"}), (x, y), (x, y), rayon))

    vus_t, vues_p, a_voir = set(), set(), [("p", i) for i, q in enumerate(pastilles) if q.cle == depart]
    while a_voir:
        genre, i = a_voir.pop()
        if genre == "p":
            if i in vues_p:
                continue
            vues_p.add(i)
            q = pastilles[i]
            a_voir += [("t", j) for j, s in enumerate(troncons) if j not in vus_t and q.faces & s[0]
                       and min(_a_la_pastille(s[1], q), _a_la_pastille(s[2], q)) == 0]
            # Deux pattes voisines d’un même transistor sont reliées dans la pièce.
            a_voir += [("p", j) for j, o in enumerate(pastilles) if j not in vues_p and _pattes_voisines(q, o)]
        else:
            if i in vus_t:
                continue
            vus_t.add(i)
            s = troncons[i]
            a_voir += [("t", j) for j, t in enumerate(troncons) if j not in vus_t and _se_touchent(s, t)]
            a_voir += [("p", j) for j, q in enumerate(pastilles) if j not in vues_p and q.faces & s[0]
                       and min(_a_la_pastille(s[1], q), _a_la_pastille(s[2], q)) == 0]
    return {pastilles[i].cle for i in vues_p}


def _pattes_voisines(q, o) -> bool:
    return q.reference == o.reference and q.reference.startswith("Q") and math.dist((q.x, q.y), (o.x, o.y)) < 1.3


def defauts(pistes=None, traversees=None) -> list[str]:
    """Les trajets de puissance que le tracé ne relie pas assez largement."""
    sortie = []
    for t in courants.TRAJETS:
        manquantes = set(t.pastilles) - atteintes(t, t.pastilles[0], pistes, traversees)
        if manquantes:
            sortie.append(f"{t.reseau} ({t.courant:.1f} A) : {t.pastilles[0]} n’atteint pas {sorted(manquantes)}")
    return sortie


def fil_de_mesure_seul(puce: tuple[str, str], resistance: tuple[str, str]) -> bool:
    """Vrai si le fil parti de ``puce`` arrive à la pastille de la résistance sans
    toucher, avant elle, une piste ou une pastille de puissance. Un condensateur de
    filtre sur le chemin ne fausse rien."""
    pistes, _ = pcb.pistes_du_routeur()
    pastilles = {q.cle: q for q in pcb.pastilles_posees()}
    depart, but = pastilles[puce], pastilles[resistance]
    puissance = {cle for trajet in courants.TRAJETS for cle in trajet.pastilles} - {resistance}
    troncons = [(frozenset({p.couche}), a, b, p.largeur / 2) for p in pistes if p.reseau == depart.reseau
                for a, b in zip(p.points, p.points[1:])]

    def touche(s, q):
        return bool(q.faces & s[0]) and min(_a_la_pastille(s[1], q), _a_la_pastille(s[2], q)) == 0
    fil = [s for s in troncons if touche(s, depart)]
    arrive = False
    for s in fil:  # la liste s’allonge pendant le parcours
        if s[3] > 0.2 or any(touche(s, q) for q in pastilles.values()
                             if q.reseau == depart.reseau and q.cle in puissance):
            return False
        if touche(s, but):
            arrive = True
            continue  # au-delà, c’est la pastille de la résistance
        fil += [t for t in troncons if t not in fil and _se_touchent(s, t)]
    return arrive
