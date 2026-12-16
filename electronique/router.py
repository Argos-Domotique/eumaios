"""Trace toutes les pistes de la carte. Se lance à la main, sur un poste.

    electronique/.venv/bin/python -m pip install numpy numba   # une fois
    electronique/.venv/bin/python electronique/router.py

À relancer quand une pièce ou une connexion change. Le résultat va dans
``eumaios.pistes.json``, qui est versionné : la CI ne route rien, elle vérifie
avec le DRC de KiCad, seul juge du résultat.

La méthode, celle de thyra : une grille sur les deux faces, le plus court chemin
(A*) pour chaque liaison. Deux réseaux peuvent d’abord se disputer un passage ;
chaque tour le rend plus cher, jusqu’à ce que l’un des deux en prenne un autre
(« negotiated congestion », l’algorithme de PathFinder).

Trois sortes de liaisons :

- les trajets de puissance (``courants.TRAJETS``), à la largeur que demande leur
  courant ; la piste ne se resserre qu’à moins de ``COL_MM`` d’une pastille ;
- les fils de mesure (``courants.MESURES``), qui partent des pastilles d’une résistance et
  non de la piste de puissance, dont la chute fausserait le courant lu ;
- le reste, en piste fine. Chaque pastille de masse rejoint le plan du dessous
  par sa propre traversée.
"""

from __future__ import annotations

import heapq
import json
import math
import random
from dataclasses import dataclass, field
from typing import NamedTuple

import numba
import numpy as np

import courants
import pcb
from implantation import HAUTEUR, LARGEUR, PLANS, SANS_CUIVRE, VIS
from trace_puissance import COL_MM

G = 0.125                # pas de la grille (mm)
COUCHES = ("F.Cu", "B.Cu")
TOURS = 300
TETE_DE_VIS = 3.0        # rayon sans piste autour d’un trou de fixation
MARGE = 0.01
COUT_TRAVERSEE = 24.0    # en pas de grille
COUT_DESSOUS = 1.35      # le dessous est d’abord un plan de masse
PAS_COUTURE = 3.0        # mm au moins entre deux traversées de masse ajoutées
RAYON_COUTURE = 0.6      # place libre autour de chacune, pour que les deux plans l’atteignent
INTERDIT = 1e6           # pression qui vaut une interdiction
VOISINAGE = 2.5          # mm
COUT_RESSERRE = 12.0     # pas parcouru plus étroit que voulu

# Largeurs que le routeur sait poser ; une piste prend la plus proche au-dessus du besoin.
LARGEURS = (0.25, 0.4, 0.6, 1.0, 1.2, 1.9)
DEMIS = tuple(l / 2 for l in LARGEURS)
LARGEURS_FINES = {"+3V3": 0.4, "+5V": 0.4}

# Groupes de traversées pour les forts courants : rayon occupé, position de chacune.
_A = 0.43
_B = 0.8
GROUPES = {
    1: (0.3, ((0.0, 0.0),)),
    4: (0.91, ((_A, _A), (-_A, _A), (-_A, -_A), (_A, -_A))),
    7: (1.1, ((0.0, 0.0), *((round(_B * math.cos(a * math.pi / 3), 4), round(_B * math.sin(a * math.pi / 3), 4))
                           for a in range(6)))),
}
RAYONS_VIA = {n: g[0] for n, g in GROUPES.items()}
RAYONS = tuple(sorted({*DEMIS, *RAYONS_VIA.values()}))


class Cuivre(NamedTuple):
    """Un élément d’un tracé : un bout de piste, ou un groupe de traversées."""
    faces: tuple[int, ...]          # une seule pour une piste
    rayon: float
    a: tuple[float, float]
    b: tuple[float, float]          # la même place que ``a`` pour des traversées
    traversees: int = 0             # combien, dans GROUPES ; 0 : une piste


@dataclass
class Travail:
    cle: str                        # commence par son genre : mesure, trajet, reste ou masse
    reseau: str
    rang: int                       # largeur voulue, dans LARGEURS
    groupes: list                   # pastilles à relier : listes d’indices
    vias: int = 1
    vers_la_masse: bool = False
    trace: list[Cuivre] = field(default_factory=list)

    @property
    def genre(self) -> str:
        return self.cle.split()[0]


@numba.njit(cache=True)
def _disque(masque, x0, y0, x1, y1, d, valeur, g):
    """Ajoute ``valeur`` aux nœuds à moins de ``d`` du segment."""
    ny, nx = masque.shape
    i0, i1 = max(0, int(math.floor((min(x0, x1) - d) / g))), min(nx - 1, int(math.ceil((max(x0, x1) + d) / g)))
    j0, j1 = max(0, int(math.floor((min(y0, y1) - d) / g))), min(ny - 1, int(math.ceil((max(y0, y1) + d) / g)))
    ux, uy = x1 - x0, y1 - y0
    l2 = ux * ux + uy * uy
    for j in range(j0, j1 + 1):
        for i in range(i0, i1 + 1):
            px, py = i * g - x0, j * g - y0
            t = 0.0
            if l2 > 0:
                t = min(1.0, max(0.0, (px * ux + py * uy) / l2))
            ex, ey = px - t * ux, py - t * uy
            if ex * ex + ey * ey < (d - 1e-9) ** 2:
                masque[j, i] += valeur


@numba.njit(cache=True)
def _rectangle(masque, x, y, dx, dy, d, valeur, g):
    """Les nœuds à moins de ``d`` d’un rectangle (coins arrondis)."""
    ny, nx = masque.shape
    i0, i1 = max(0, int(math.floor((x - dx - d) / g))), min(nx - 1, int(math.ceil((x + dx + d) / g)))
    j0, j1 = max(0, int(math.floor((y - dy - d) / g))), min(ny - 1, int(math.ceil((y + dy + d) / g)))
    for j in range(j0, j1 + 1):
        for i in range(i0, i1 + 1):
            ex, ey = max(0.0, abs(i * g - x) - dx), max(0.0, abs(j * g - y) - dy)
            if d <= 0:
                dedans = abs(i * g - x) < dx + d and abs(j * g - y) < dy + d
            else:
                dedans = ex * ex + ey * ey < (d - 1e-9) ** 2
            if dedans:
                masque[j, i] += valeur


@numba.njit(cache=True)
def _chemin(cout, cout_via, depart, arrivee, au_via):
    """A* ; ``cout`` (2, ny, nx) et ``cout_via`` (ny, nx) valent l’infini où c’est
    interdit. ``au_via`` : s’arrête au premier endroit où percer vers la masse."""
    nc, ny, nx = cout.shape
    n = ny * nx
    c, cv = cout.ravel(), cout_via.ravel()
    but = arrivee.ravel()
    i0, i1, j0, j1 = nx, -1, ny, -1
    for v in range(2 * n):
        if but[v]:
            j, i = (v % n) // nx, (v % n) % nx
            i0, i1, j0, j1 = min(i0, i), max(i1, i), min(j0, j), max(j1, j)
    vu = np.full(2 * n, np.inf, np.float32)
    d_ou = np.full(2 * n, -1, np.int32)
    ferme = np.zeros(2 * n, np.bool_)
    tas = [(0.0, 0)]
    tas.pop()

    def reste(v):
        if au_via:
            return 0.0
        j, i = (v % n) // nx, (v % n) % nx
        a, b = max(i0 - i, 0, i - i1), max(j0 - j, 0, j - j1)
        return a + b - 0.5857864 * min(a, b)

    s = depart.ravel()
    for v in range(2 * n):
        if s[v] and c[v] < np.inf:
            vu[v] = 0.0
            heapq.heappush(tas, (reste(v), v))
    pas = ((1, 1.0), (-1, 1.0), (nx, 1.0), (-nx, 1.0), (nx + 1, 1.4142), (nx - 1, 1.4142), (-nx + 1, 1.4142),
           (-nx - 1, 1.4142))
    fin = -1
    while len(tas):
        _, v = heapq.heappop(tas)
        if ferme[v]:
            continue
        ferme[v] = True
        if au_via:
            if v >= 2 * n:
                break
            if but[v]:
                fin = v
                break
        elif but[v]:
            fin = v
            break
        ici = vu[v]
        p = v % n
        i = p % nx
        for saut, long in pas:
            q = p + saut
            if q < 0 or q >= n or abs(q % nx - i) > 1:
                continue
            w = v + saut
            if ferme[w] or c[w] == np.inf:
                continue
            total = ici + long * c[w]
            if total < vu[w]:
                vu[w] = total
                d_ou[w] = v
                heapq.heappush(tas, (total + reste(w), w))
        if cv[p] < np.inf:
            w = v + n if v < n else v - n
            if not ferme[w] and c[w] < np.inf:
                total = ici + cv[p]
                if total < vu[w]:
                    vu[w] = total
                    d_ou[w] = v
                    heapq.heappush(tas, (total + reste(w), w))
    route = []
    v = fin
    while v >= 0:
        route.append(v)
        v = d_ou[v]
    return route[::-1]


@numba.njit(cache=True)
def _regions(plein):
    """Numérote les morceaux d’un seul tenant de chaque face ; -1 hors du cuivre."""
    nc, ny, nx = plein.shape
    numero = np.full(plein.shape, -1, np.int32)
    n = 0
    pile = [(0, 0, 0)]
    for f in range(nc):
        for j0 in range(ny):
            for i0 in range(nx):
                if not plein[f, j0, i0] or numero[f, j0, i0] >= 0:
                    continue
                numero[f, j0, i0] = n
                pile.append((f, j0, i0))
                while len(pile) > 1:
                    _, j, i = pile.pop()
                    for dj, di in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                        a, b = j + dj, i + di
                        if 0 <= a < ny and 0 <= b < nx and plein[f, a, b] and numero[f, a, b] < 0:
                            numero[f, a, b] = n
                            pile.append((f, a, b))
                n += 1
    return numero


class Routeur:
    def __init__(self):
        self.nx, self.ny = round(LARGEUR / G) + 1, round(HAUTEUR / G) + 1
        self.n = self.nx * self.ny
        self.pastilles = list(pcb.pastilles_posees())
        self.par_reseau: dict[str | None, list[int]] = {}
        for i, q in enumerate(self.pastilles):
            self.par_reseau.setdefault(q.reseau, []).append(i)
        self.libres = self.par_reseau.pop(None, [])
        forme = (2, self.ny, self.nx)
        self.fixe = {r: np.zeros(forme, np.int16) for r in RAYONS}      # bords, vis, zones sans cuivre
        self.murs = {r: np.zeros(forme, np.int16) for r in RAYONS}      # toutes les pastilles
        self.percees = np.zeros((self.ny, self.nx), np.int16)           # pas de trou dans une pastille
        self.occupe = {r: np.zeros(forme, np.int16) for r in RAYONS}
        self.histoire = np.zeros(forme, np.float32)
        self.sans_issue: set[tuple[int, int, int]] = set()
        x, y = np.arange(self.nx) * G, np.arange(self.ny) * G
        for r in RAYONS:
            bord = pcb.BORD + r + MARGE
            hors = ((x < bord) | (x > LARGEUR - bord))[None, :] | ((y < bord) | (y > HAUTEUR - bord))[:, None]
            self.fixe[r] += hors
            for face in (0, 1):
                for vx, vy in VIS:
                    _disque(self.fixe[r][face], vx, vy, vx, vy, TETE_DE_VIS + r, 1, G)
                for x0, y0, x1, y1 in SANS_CUIVRE:
                    _rectangle(self.fixe[r][face], (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2, r + .02,
                               1, G)
            self._pastilles(self.murs[r], range(len(self.pastilles)), r + pcb.ISOLEMENT + MARGE)
        self.masse_traversante = self._cuivre(i for i, q in enumerate(self.pastilles)
                                              if q.reseau == "GND" and len(q.faces) == 2)[0]
        for q in self.pastilles:
            _rectangle(self.percees, q.x, q.y, q.dx, q.dy, 0.3 + 0.05, 1, G)

    def _pastilles(self, masque, indices, d, valeur=1):
        for i in indices:
            q = self.pastilles[i]
            for face in (0, 1):
                if COUCHES[face] in q.faces:
                    _rectangle(masque[face], q.x, q.y, q.dx, q.dy, d, valeur, G)

    def _cuivre(self, indices):
        """Les nœuds au cœur de ces pastilles."""
        m = np.zeros((2, self.ny, self.nx), np.int16)
        for i in indices:
            q = self.pastilles[i]
            for face in (0, 1):
                if COUCHES[face] in q.faces:
                    avant = m[face].sum()
                    _rectangle(m[face], q.x, q.y, q.dx, q.dy, -0.02, 1, G)
                    if m[face].sum() == avant:
                        m[face, round(q.y / G), round(q.x / G)] = 1
        return m > 0

    # --- Les liaisons à faire -------------------------------------------------------

    def travaux(self) -> list[Travail]:
        sortie = []
        numero = {}
        for i, q in enumerate(self.pastilles):
            numero.setdefault(q.cle, []).append(i)
        mesures = {m[0]: m[1] for m in courants.MESURES}
        for puce, but in mesures.items():
            reseau = self.pastilles[numero[puce][0]].reseau
            sortie.append(Travail(f"mesure {puce[0]}-{puce[1]}", reseau, 0, [numero[puce], numero[but]]))
        for k, t in enumerate(courants.TRAJETS):
            voulu = courants.largeur_min(t.courant)
            rang = next(i for i, l in enumerate(LARGEURS) if l >= max(voulu, 0.6))
            vias = next(n for n in sorted(GROUPES) if n * courants.courant_d_une_traversee(0.3) >= t.courant)
            sortie.append(Travail(f"trajet {k}", t.reseau, rang, [numero[p] for p in t.pastilles], vias))
        for reseau, indices in self.par_reseau.items():
            if reseau == "GND":
                vus = {}
                for i in indices:
                    vus.setdefault(self.pastilles[i].cle, []).append(i)
                for cle, liste in vus.items():
                    if all(len(self.pastilles[i].faces) == 1 and "F.Cu" in self.pastilles[i].faces for i in liste):
                        sortie.append(Travail(f"masse {cle[0]}-{cle[1]}", reseau, 1, [liste], vers_la_masse=True))
                continue
            groupes = {}
            for i in indices:
                if self.pastilles[i].cle not in mesures:
                    groupes.setdefault(self.pastilles[i].cle, []).append(i)
            if len(groupes) > 1:
                rang = LARGEURS.index(LARGEURS_FINES.get(reseau, 0.25))
                sortie.append(Travail(f"reste {reseau}", reseau, rang, list(groupes.values())))

        def ordre(t):
            genre = ("mesure", "trajet", "reste", "masse").index(t.genre)
            points = [self.pastilles[i] for g in t.groupes for i in g]
            return (genre, max(q.x for q in points) - min(q.x for q in points)
                    + max(q.y for q in points) - min(q.y for q in points))
        return sorted(sortie, key=ordre)

    # --- Tracer ----------------------------------------------------------------------

    def _noeud(self, v):
        j, i = divmod(v % self.n, self.nx)
        return v // self.n, round(i * G, 4), round(j * G, 4)

    def _marquer(self, trace, valeur):
        for e in trace:
            for demi, m in self.occupe.items():
                d = e.rayon + demi + pcb.ISOLEMENT + MARGE
                for f in e.faces:
                    _disque(m[f], *e.a, *e.b, d, valeur, G)

    def _peindre(self, masque, trace):
        for e in trace:
            for f in e.faces:
                _disque(masque[f], *e.a, *e.b, max(G * 0.6, e.rayon - 0.08), 1, G)

    def tracer(self, t: Travail, meme_reseau: list[Travail], pression: float):
        """Le cuivre déjà tracé du même réseau ne gêne pas : on le retire des occupés."""
        for u in meme_reseau:
            self._marquer(u.trace, -1)
        try:
            t.trace = self._tracer(t, meme_reseau, pression)
        finally:
            for u in meme_reseau:
                self._marquer(u.trace, 1)

    def _tracer(self, t: Travail, meme_reseau: list[Travail], pression: float) -> list:
        propres = self.par_reseau[t.reseau]
        rangs = range(t.rang + 1)
        base = (1 + self.histoire) * np.array([1.0, COUT_DESSOUS], np.float32)[:, None, None]
        durs = {}
        for k in rangs:
            r = DEMIS[k]
            siens = np.zeros_like(self.murs[r])
            self._pastilles(siens, propres, r + pcb.ISOLEMENT + MARGE)
            durs[k] = (self.murs[r] - siens + self.fixe[r]) > 0
        # À chaque nœud, la plus grande largeur qui passe.
        rang_ici = np.full(base.shape, -1, np.int8)
        for k in rangs:
            rang_ici[~durs[k]] = k
        resserre = COUT_RESSERRE if t.genre == "trajet" else 2.0
        cout = np.full(base.shape, np.inf, np.float32)
        for k in rangs:
            ici = (base + pression * self.occupe[DEMIS[k]]) * (resserre if k < t.rang else 1.0)
            # Un trajet de puissance ne se resserre pas pour laisser passer un voisin.
            mieux = (rang_ici == k) if t.genre == "trajet" else (~durs[k] & (ici <= cout))
            cout[mieux] = ici[mieux]
            rang_ici[mieux] = k
        if t.genre == "trajet":  # la règle que les tests relisent
            col = np.zeros(base.shape, np.int16)
            self._pastilles(col, propres, COL_MM - G)
            cout[(rang_ici < t.rang) & (col == 0)] = np.inf
        cout[rang_ici < 0] = np.inf
        rv = RAYONS_VIA[t.vias]
        siens = np.zeros_like(self.murs[rv])
        self._pastilles(siens, propres, rv + pcb.ISOLEMENT + MARGE)
        bloque = ((self.murs[rv] - siens + self.fixe[rv]) > 0).any(axis=0) | (self.percees > 0)
        if t.vias > 1:
            for i in propres:
                q = self.pastilles[i]
                _rectangle(siens[0], q.x, q.y, q.dx, q.dy, rv + 0.05, 0, G)
            dans = np.zeros((self.ny, self.nx), np.int16)
            for i in propres:
                q = self.pastilles[i]
                _rectangle(dans, q.x, q.y, q.dx, q.dy, rv + 0.05, 1, G)
            bloque |= dans > 0
        # Une traversée ne se perce pas contre une autre du même réseau.
        for u in (*meme_reseau, t):
            for e in u.trace:
                if e.traversees:
                    m = np.zeros((self.ny, self.nx), np.int16)
                    _disque(m, *e.a, *e.a, rv + e.rayon + 0.06, 1, G)
                    bloque |= m > 0
        cout_via = (COUT_TRAVERSEE * t.vias ** 0.5 + pression * self.occupe[rv].sum(axis=0)
                    + self.histoire.sum(axis=0)).astype(np.float32)
        cout_via[bloque] = np.inf

        trace = []
        if t.vers_la_masse:
            depart = self._cuivre(t.groupes[0])
            route = self._vers_la_masse(cout, cout_via, depart)
            if not route:
                raise SystemExit(f"{t.cle} : pas de place pour une traversée")
            self._ajouter(trace, route, rang_ici, t, propres, masse=True)
        else:
            groupes = [self._cuivre(g) for g in t.groupes]
            if t.genre == "reste":
                for u in meme_reseau:
                    if u.genre != "mesure":
                        self._fondre(groupes, u.trace)
            while len(groupes) > 1:
                groupes.sort(key=lambda m: int(m.sum()))
                a = groupes.pop(0)
                autres = np.logical_or.reduce(groupes)
                route = _chemin(cout, cout_via, a, autres, False)
                if not route:
                    _, j, i = (int(v[0]) for v in np.nonzero(a))
                    raise SystemExit(f"{t.cle}, {t.reseau} : enfermé près de ({i * G}, {j * G})")
                neuf = []
                self._ajouter(neuf, route, rang_ici, t, propres)
                trace += neuf
                groupes.append(a)
                self._fondre(groupes, neuf)
        return trace

    def _vers_la_masse(self, cout, cout_via, depart):
        """Le chemin du dessus au meilleur endroit où percer : le coût du trou est
        porté par un nœud du dessous, seul but."""
        dessus = cout.copy()
        dessus[1] = np.where(np.isinf(cout_via), np.inf, 0.01)
        but = np.zeros(cout.shape, np.bool_)
        but[1] = ~np.isinf(cout_via)
        but[0] = self.masse_traversante  # ou une pastille déjà reliée au plan, comme la semelle d’une puce
        return _chemin(dessus, cout_via, depart, but, True)

    def _fondre(self, groupes, trace):
        """Réunit les groupes que ce tracé relie."""
        # Un tracé peut être en plusieurs morceaux : chacun ne réunit que ce qu’il touche.
        for morceau in self._morceaux(trace):
            m = np.zeros((2, self.ny, self.nx), np.int16)
            self._peindre(m, morceau)
            m = m > 0
            touche = [g for g in groupes if (g & m).any()]
            if touche:
                restants = [g for g in groupes if not any(g is h for h in touche)]
                groupes[:] = [*restants, np.logical_or.reduce([m, *touche])]

    @staticmethod
    def _morceaux(trace):
        """Les éléments d’un tracé, par morceaux reliés bout à bout."""
        points: dict = {}

        def racine(p):
            while points[p] != p:
                p = points[p]
            return p
        for e in trace:
            cles = [(e.faces[0], *e.a), (e.faces[-1], *e.b)]
            for c in cles:
                points.setdefault(c, c)
            points[racine(cles[0])] = racine(cles[1])
        sortie: dict = {}
        for e in trace:
            sortie.setdefault(racine((e.faces[0], *e.a)), []).append(e)
        return list(sortie.values())

    def _ajouter(self, trace, route, rang_ici, t, propres, masse=False):
        plat = rang_ici.ravel()
        pts = [(*self._noeud(v), int(plat[v])) for v in route]
        masse = masse and pts[-1][0] == 1
        if masse:
            pts[-1] = (1, pts[-1][1], pts[-1][2], 0)

        def vers_l_axe(p):
            """KiCad ne compte une liaison que si elle entre dans la pastille : on la mène à son axe."""
            for i in propres:
                q = self.pastilles[i]
                if COUCHES[p[0]] in q.faces and abs(q.x - p[1]) <= q.dx and abs(q.y - p[2]) <= q.dy:
                    if q.dx > q.dy:
                        return round(min(max(p[1], q.x - q.dx + q.dy), q.x + q.dx - q.dy), 4), q.y
                    return q.x, round(min(max(p[2], q.y - q.dy + q.dx), q.y + q.dy - q.dx), 4)
            return None
        for p in (pts[0], *(() if masse else (pts[-1],))):
            axe = vers_l_axe(p)
            if axe and axe != p[1:3]:
                trace.append(Cuivre((p[0],), DEMIS[0], p[1:3], axe))
        debut = 0
        for k in range(1, len(pts)):
            p, q = pts[k - 1], pts[k]
            if p[0] != q[0]:
                if k - 1 > debut:
                    self._segment(trace, pts[debut], p)
                trace.append(Cuivre((0, 1), RAYONS_VIA[t.vias], q[1:3], q[1:3], t.vias))
                debut = k
                continue
            if k - 1 == debut:
                continue
            o = pts[k - 2]
            tout_droit = (p[1] - o[1], p[2] - o[2]) == (q[1] - p[1], q[2] - p[2]) or math.isclose(
                (p[1] - o[1]) * (q[2] - p[2]), (p[2] - o[2]) * (q[1] - p[1]), abs_tol=1e-9)
            if not tout_droit or min(p[3], q[3]) != min(o[3], p[3]):
                self._segment(trace, pts[debut], p, min(o[3], p[3]))
                debut = k - 1
        if len(pts) - 1 > debut:
            self._segment(trace, pts[debut], pts[-1], min(pts[-2][3], pts[-1][3]))

    @staticmethod
    def _segment(trace, a, b, rang=None):
        rang = min(a[3], b[3]) if rang is None else rang
        if a[1:3] != b[1:3]:
            trace.append(Cuivre((a[0],), DEMIS[rang], a[1:3], b[1:3]))

    # --- Tout, tour après tour --------------------------------------------------------

    def router(self):
        travaux = self.travaux()
        a_faire, pression = list(travaux), 0.8
        record, stagne, essais, meilleur, hasard = len(travaux) + 1, 0, 0, [], random.Random(1)
        print(f"{len(travaux)} liaisons à tracer", flush=True)
        for tour in range(TOURS):
            for t in a_faire:
                self._marquer(t.trace, -1)
                t.trace = []
                self.tracer(t, [u for u in travaux if u.reseau == t.reseau and u is not t], pression)
                self._marquer(t.trace, 1)
            conflits = self._en_conflit(travaux)
            print(f"tour {tour + 1} : {len(conflits)} liaisons en conflit "
                  + " ".join(t.cle + ":" + t.reseau for t in conflits[:6]), flush=True)
            if not conflits:
                self._lisser(travaux)
                travaux.append(self._coudre(travaux))
                travaux.append(self._ponts(travaux))
                return travaux
            if len(conflits) < record:
                record, stagne = len(conflits), 0
                meilleur = [(t, t.trace) for t in travaux]
            else:
                stagne += 1
            if stagne >= 8:  # bloqué : du meilleur état, on refait un voisinage des conflits, dans un autre ordre
                essais, stagne, pression = essais + 1, 0, 1.0
                rayon = VOISINAGE * (1 + essais % 4)
                print(f"bloqué à {record} : on refait à {rayon} mm des conflits", flush=True)
                for t, trace in meilleur:
                    self._marquer(t.trace, -1)
                    t.trace = trace
                    self._marquer(trace, 1)
                self.histoire *= 0.3
                conflits = self._en_conflit(travaux)
                refaits = {id(t) for t in travaux if any(
                    abs(p[0] - x) < rayon and abs(p[1] - y) < rayon
                    for e in t.trace for p in (e.a, e.b) for x, y in self.points_de_conflit)}
                hasard.shuffle(travaux)
            else:
                refaits = {id(t) for t in conflits}
            # « reste » s’appuie sur les trajets de son réseau : il se refait avec eux, après eux.
            touches = {t.reseau for t in travaux if id(t) in refaits and t.genre == "trajet"}
            travaux.sort(key=lambda t: t.genre not in ("mesure", "trajet"))
            a_faire = [t for t in travaux if id(t) in refaits
                       or (t.genre == "reste" and t.reseau in touches)]
            pression = min(pression * 1.25, 200)
        self.ecrire(travaux)
        raise SystemExit("conflits restants")

    def _lisser(self, travaux):
        """Refait chaque liaison une fois, sans mémoire des conflits : les détours
        devenus inutiles disparaissent. Ce qui créerait un conflit est défait."""
        self.histoire[:] = 0
        for t in travaux:
            reseau = [u for u in travaux if u.reseau == t.reseau]
            avant = [(u, u.trace) for u in reseau]
            # Le reste du réseau s’appuie sur ses trajets de puissance.
            refaits = [t, *(u for u in reseau if t.genre == "trajet" and u.genre == "reste")]
            for u in refaits:
                self._marquer(u.trace, -1)
                u.trace = []
            try:
                for u in refaits:
                    self.tracer(u, [v for v in reseau if v is not u], INTERDIT)
                    self._marquer(u.trace, 1)
                garder = not self._en_conflit(reseau)
            except SystemExit:
                garder = False
            if not garder:
                for u, trace in avant:
                    if u.trace is not trace:
                        self._marquer(u.trace, -1)
                        u.trace = trace
                        self._marquer(trace, 1)
        self.histoire[:] = 0
        if restants := self._en_conflit(travaux):
            raise SystemExit(f"conflits après lissage : {[t.cle for t in restants]}")

    def _coudre(self, travaux) -> Travail:
        """Relie les deux plans de masse par une traversée partout où il y a la
        place : moins de résistance, et la chaleur passe dessous."""
        couture = Travail("masse couture", "GND", 0, [], vers_la_masse=True)
        r = RAYON_COUTURE
        for t in travaux:
            if t.reseau == "GND":
                self._marquer(t.trace, -1)
        propres = np.zeros_like(self.murs[r])
        self._pastilles(propres, self.par_reseau["GND"], r + pcb.ISOLEMENT + MARGE)
        pris = ((self.occupe[r] + self.murs[r] - propres + self.fixe[r]) > 0).any(axis=0) | (self.percees > 0)
        for t in travaux:
            if t.reseau == "GND":
                self._marquer(t.trace, 1)
        deja = [e.a for t in travaux if t.reseau == "GND" for e in t.trace if e.traversees]
        pas = round(1 / G)
        for j in range(pas, self.ny - pas, pas // 2):
            for i in range(pas, self.nx - pas, pas // 2):
                p = (i * G, j * G)
                if not pris[j, i] and all(math.dist(p, q) >= PAS_COUTURE for q in deja):
                    deja.append(p)
                    couture.trace.append(Cuivre((0, 1), RAYONS_VIA[1], p, p, 1))
        return couture

    def _masse(self, travaux):
        """Les morceaux du plan de masse tels que KiCad les remplira, et ceux que
        relient pastilles et traversées. Rend (numéros, morceau → groupe)."""
        masse = [t for t in travaux if t.reseau == "GND"]
        for t in masse:
            self._marquer(t.trace, -1)
        r = DEMIS[1]  # 0,2 + l’isolement : un peu plus que ce que KiCad demande
        siens = np.zeros_like(self.murs[r])
        self._pastilles(siens, self.par_reseau["GND"], r + pcb.ISOLEMENT + MARGE)
        plein = (self.occupe[r] + self.murs[r] - siens + self.fixe[r]) == 0
        for t in masse:
            self._marquer(t.trace, 1)
        for plan in PLANS:
            if plan.priorite:
                (x0, y0), _, (x1, y1), _ = plan.contour
                m = np.zeros((self.ny, self.nx), np.int16)
                _rectangle(m, (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2, 0.4, 1, G)
                plein[COUCHES.index(plan.couche)][m > 0] = False
        numero = _regions(plein)
        parent = list(range(int(numero.max()) + 1))

        def racine(a):
            while parent[a] != a:
                a = parent[a]
            return a
        masques = []
        for e in (e for t in masse for e in t.trace):
            m = np.zeros(numero.shape, np.int16)
            for f in e.faces:
                _disque(m[f], *e.a, *e.b, G * 1.1, 1, G)
            masques.append(m > 0)
        autour = np.zeros((self.ny, self.nx), np.int16)
        for i in self.par_reseau["GND"]:
            q = self.pastilles[i]
            autour[:] = 0
            _rectangle(autour, q.x, q.y, q.dx, q.dy, 0.5, 1, G)  # ses rayons thermiques
            masques.append(np.stack([(autour > 0) & (c in q.faces) for c in COUCHES]))
        for m in masques:
            touches = sorted({racine(int(a)) for a in np.unique(numero[m]) if a >= 0})
            for a in touches[1:]:
                parent[racine(a)] = racine(touches[0])
        return numero, [racine(a) for a in range(len(parent))], masques

    @staticmethod
    def _coeur(zone):
        """La zone moins son bord, s’il en reste : un pont doit y entrer franchement."""
        dedans = zone.copy()
        for _ in range(2):
            z = np.pad(dedans, ((0, 0), (1, 1), (1, 1)))
            dedans = dedans & z[:, :-2, 1:-1] & z[:, 2:, 1:-1] & z[:, 1:-1, :-2] & z[:, 1:-1, 2:]
        return dedans if dedans.any() else zone

    def _poser_un_pont(self, zones, pont, travaux) -> bool:
        """Une piste de l’îlot au plan principal ; les pistes fines qu’elle croise
        sont refaites. Sans solution, tout est remis en place."""
        masse = [t for t in travaux if t.reseau == "GND"]
        ailleurs = [t for t in travaux if t.reseau != "GND"]
        avant = [(t, t.trace) for t in ailleurs]
        cuivre, self._cuivre = self._cuivre, lambda zone: zone.copy()
        t = Travail("masse pont", "GND", 0, zones)
        try:
            for pression in (INTERDIT, *(30.0, 8.0, 3.0, 1.0) * 6):  # les échecs renchérissent leur passage
                self._cuivre = lambda zone: zone.copy()
                t.trace = []
                self.tracer(t, [*masse, pont], pression)
                self._cuivre = cuivre
                self._marquer(t.trace, 1)
                genes = [u for u in self._en_conflit([t, *ailleurs]) if u is not t]
                trous = [e.a for e in t.trace if e.traversees]
                serres = any(math.dist(a, b) < 0.62 for k, a in enumerate(trous) for b in trous[:k])
                if not serres and (pression < INTERDIT or not genes) and all(u.genre == "reste" for u in genes):
                    try:
                        for u in genes:
                            self._marquer(u.trace, -1)
                            u.trace = []
                        for u in genes:
                            self.tracer(u, [v for v in ailleurs if v.reseau == u.reseau and v is not u], INTERDIT)
                            self._marquer(u.trace, 1)
                        if not self._en_conflit([t, *ailleurs]):
                            pont.trace = [*pont.trace, *t.trace]
                            return True
                    except SystemExit:
                        pass
                for u, trace in avant:
                    if u.trace is not trace:
                        self._marquer(u.trace, -1)
                        u.trace = trace
                        self._marquer(trace, 1)
                self._marquer(t.trace, -1)
        except SystemExit:
            pass
        finally:
            self._cuivre = cuivre
            self.histoire[:] = 0
        return False

    def _ponts(self, travaux) -> Travail:
        """Relie au plan principal chaque îlot de masse qui porte une pastille."""
        pont = Travail("masse ponts", "GND", 0, [], vers_la_masse=True)
        autres = [t for t in travaux if t.reseau == "GND"]
        for _ in range(60):
            numero, groupe, _masques = self._masse([*travaux, pont])
            groupes = np.where(numero >= 0, np.array([*groupe, 0])[numero], -1)
            tailles = np.bincount(groupes[groupes >= 0])
            principal = int(tailles.argmax())
            pastilles = self._cuivre(self.par_reseau["GND"])
            for u in (*autres, pont):
                m = np.zeros(groupes.shape, np.int16)
                if u.cle != "masse couture":
                    self._peindre(m, u.trace)
                pastilles |= m > 0
            perdus = {groupes[n] for n in self.sans_issue}
            isoles = [g for g in np.unique(groupes[pastilles]) if g >= 0 and g != principal and g not in perdus]
            if not isoles:
                break
            zones = [self._coeur(groupes == isoles[0]), self._coeur(groupes == principal)]
            j, i = (int(v[0]) for v in np.nonzero(zones[0].any(axis=0)))
            taille = int(tailles[isoles[0]])
            if self._poser_un_pont(zones, pont, travaux):
                print(f"îlot de masse relié près de ({i * G}, {j * G}), {taille} nœuds", flush=True)
            else:
                print(f"îlot de masse sans issue près de ({i * G}, {j * G}), {taille} nœuds", flush=True)
                self.sans_issue |= {(f, j, i) for f in (0, 1) if zones[0][f, j, i]}
        # Une traversée de couture posée sur un îlot sans pastille ne relie rien.
        couture = next(t for t in travaux if t.cle == "masse couture")
        numero, groupe, _masques = self._masse([*travaux, pont])
        groupes = np.where(numero >= 0, np.array([*groupe, 0])[numero], -1)
        tailles = np.bincount(groupes[groupes >= 0])
        utiles = []
        for e in couture.trace:
            m = np.zeros(groupes.shape, np.int16)
            self._peindre(m, [e])
            sous = [set(np.unique(groupes[f][m[f] > 0])) - {-1} for f in (0, 1)]
            if all(int(tailles.argmax()) in s for s in sous):
                utiles.append(e)
        self._marquer(couture.trace, -1)
        couture.trace = utiles
        self._marquer(utiles, 1)
        return pont

    def _en_conflit(self, travaux):
        """Les liaisons trop proches d’un autre réseau ; leurs passages renchérissent."""
        self.points_de_conflit = set()
        reseaux = {}
        for t in travaux:
            reseaux.setdefault(t.reseau, []).append(t)
        sortie = []
        for liste in reseaux.values():
            for t in liste:
                self._marquer(t.trace, -1)
            for t in liste:
                conflit = False
                for e in t.trace:
                    a, b = e.a, e.b
                    n = max(1, math.ceil(max(abs(a[0] - b[0]), abs(a[1] - b[1])) / G))
                    for s in range(n + 1):
                        i, j = round((a[0] + (b[0] - a[0]) * s / n) / G), round((a[1] + (b[1] - a[1]) * s / n) / G)
                        for f in e.faces:
                            if self.occupe[e.rayon][f, j, i] > 0:
                                conflit = True
                                self.points_de_conflit.add((i * G, j * G))
                                self.histoire[f, max(0, j - 1):j + 2, max(0, i - 1):i + 2] += 0.35
                if conflit:
                    sortie.append(t)
            for t in liste:
                self._marquer(t.trace, 1)
        return [t for t in travaux if any(t is u for u in sortie)]

    def ecrire(self, travaux):
        pistes, trous = [], []
        for t in sorted(travaux, key=lambda t: t.cle):
            for e in t.trace:
                a = e.a
                if e.traversees:
                    places = GROUPES[e.traversees][1]
                    for dx, dy in places:
                        trous.append({"reseau": t.reseau, "x": round(a[0] + dx, 4), "y": round(a[1] + dy, 4),
                                      "diametre": pcb.TRAVERSEE[0], "percage": pcb.TRAVERSEE[1]})
                    if len(places) > 1:  # les relie entre elles, sur les deux faces
                        tour = [p for p in places if p != (0.0, 0.0)]
                        for c in COUCHES:
                            pistes.append({"reseau": t.reseau, "couche": c, "largeur": 0.6, "points": [
                                [round(a[0] + dx, 4), round(a[1] + dy, 4)] for dx, dy in (*tour, tour[0])]})
                            pistes.append({"reseau": t.reseau, "couche": c, "largeur": 0.6, "points": [
                                [round(a[0] + dx, 4), round(a[1] + dy, 4)] for dx, dy in
                                (tour[0], tour[len(tour) // 2])]})
                    continue
                couche = COUCHES[e.faces[0]]
                avant = pistes[-1] if pistes else None
                if avant and (avant["reseau"], avant["couche"], avant["largeur"], avant["points"][-1]) == (
                        t.reseau, couche, 2 * e.rayon, list(a)):
                    avant["points"].append(list(e.b))
                else:
                    pistes.append({"reseau": t.reseau, "couche": couche, "largeur": 2 * e.rayon,
                                   "points": [list(a), list(e.b)]})
        blocs = [",\n".join(json.dumps(e, ensure_ascii=False) for e in liste) for liste in (pistes, trous)]
        pcb.PISTES.write_text(f'{{"pistes": [\n{blocs[0]}\n],\n"traversees": [\n{blocs[1]}\n]}}\n', "utf-8")
        print(f"{len(pistes)} pistes, {len(trous)} traversées")


if __name__ == "__main__":
    routeur = Routeur()
    routeur.ecrire(routeur.router())
