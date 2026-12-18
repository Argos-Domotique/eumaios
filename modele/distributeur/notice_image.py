"""L’image d’une sous-étape de la notice, en SVG. Portée de thyra (modele/porte/notice.py),
sans ses murs, ses cartes ni ses loupes.

Une projection orthogonale, lignes cachées retirées par TechDraw : la scène entière est
projetée, puis chaque trait vu est classé selon qu’il appartient à ce qu’on pose (projeté
seul). En gris, ce qui est déjà posé ; en orange, ce qu’on pose ; en bleu, la visserie, hors
de la matière, avec son repère et son nombre ; en violet, les cotes, dont le texte est sous
l’image. Ce qui est monté à part tient dans une vignette. Sortie déterministe, au dixième de
pixel.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import FreeCAD

from distributeur.dessin import Grille, Polyligne, axes, epurer, formes, projeter

if TYPE_CHECKING:
    from distributeur.mesures import Cote
    from distributeur.notice import Posee

LARGEUR, HAUTEUR, MARGE = 1000, 600, 20  # px
COLONNE = 190  # px : la colonne des repères, de chaque côté
GRIS, COULEUR, VISSERIE, FINIE, COTE_TRAIT = "#8a9099", "#d9480f", "#1864ab", "#343a40", "#7048e8"
VIGNETTE = (LARGEUR - COLONNE + 8, HAUTEUR - MARGE - 150, LARGEUR - 8, HAUTEUR - MARGE)
VUE_VIGNETTE = (1, -2, 1.2)
TOLERANCE = 0.2  # mm du modèle : un trait vu est sur un trait de ce qu’on pose
REPERE_TEXTE, INTERLIGNE_REPERES = 13, 24  # px
NUMERO_RAYON = 10  # px
TRAIT_MIN = 7  # px : une ligne de cote plus courte n’est pas dessinée
RECUL_PX = {"vis": 30, "écrou": 18}  # la visserie attend hors de la matière


def genre(reference: str) -> str:
    """Le symbole d’un article, par son repère."""
    for debut, nom in (("VIS", "vis"), ("ECROU", "écrou")):
        if reference.startswith(debut):
            return nom
    raise KeyError(f"aucun symbole pour le repère {reference!r}")


def _n(x: float) -> str:
    return f"{round(x, 1) + 0.0:g}"


def _temoins(trait: Polyligne) -> list[tuple[float, float]]:
    """Ses deux bouts et trois milieux : un seul point prendrait une longue arête qui
    croise une pièce de l’étape."""
    sortie = [trait[0], trait[-1]]
    for i in sorted({0, (len(trait) - 2) // 2, len(trait) - 2}):
        (ax, ay), (bx, by) = trait[i], trait[i + 1]
        sortie.append(((ax + bx) / 2, (ay + by) / 2))
    return sortie


def _classer(en_valeur, grises, vue):
    """Les traits de ce qu’on pose, ceux du reste, et la boîte de la scène."""
    scene = projeter(formes([*grises, *en_valeur]), vue)
    grille = Grille(projeter(formes(en_valeur), vue).traits if en_valeur else (), TOLERANCE)
    valeur, reste = [], []
    for trait in scene.traits:
        (valeur if all(grille.contient(p) for p in _temoins(trait)) else reste).append(trait)
    return epurer(valeur), epurer(reste), scene.boite()


def _cadrage(boite_uv, cadre):
    """Le point de l’écran (mm) → le pixel, la boîte centrée dans le cadre."""
    (u0, v0, u1, v1), (x0, y0, x1, y1) = boite_uv, cadre
    echelle = min((x1 - x0) / max(u1 - u0, 1), (y1 - y0) / max(v1 - v0, 1))
    dx = x0 + ((x1 - x0) - (u1 - u0) * echelle) / 2
    dy = y0 + ((y1 - y0) - (v1 - v0) * echelle) / 2

    def place(u, v):
        return dx + (u - u0) * echelle, dy + (v1 - v) * echelle

    return place, echelle


def _rogner(traits, boite_uv) -> list[Polyligne]:
    """Les traits, coupés au bord de la boîte."""
    u0, v0, u1, v1 = boite_uv
    sortie = []
    for trait in traits:
        courant: list[tuple[float, float]] = []
        for (ax, ay), (bx, by) in zip(trait, trait[1:]):
            t0, t1 = 0.0, 1.0
            for p, q in ((ax - bx, ax - u0), (bx - ax, u1 - ax), (ay - by, ay - v0), (by - ay, v1 - ay)):
                if p < 0:
                    t0 = max(t0, q / p)
                elif p > 0:
                    t1 = min(t1, q / p)
                elif q < 0:
                    t0, t1 = 1.0, 0.0  # parallèle au bord, dehors
            if t0 < t1:
                a, b = ((ax + t * (bx - ax), ay + t * (by - ay)) for t in (t0, t1))
                if not courant or t0 > 0:
                    sortie.append(courant)
                    courant = [a]
                courant.append(b)
        sortie.append(courant)
    return [tuple(t) for t in sortie if len(t) > 1]


def _chemin(classe: str, traits, place, couleur: str, epaisseur: float) -> list[str]:
    if not traits:
        return []
    d = "".join("M" + " L".join(f"{_n(x)} {_n(y)}" for x, y in (place(*p) for p in t)) for t in traits)
    return [f'<path class="{classe}" stroke="{couleur}" stroke-width="{epaisseur}" d="{d}"/>']


# --- La visserie --------------------------------------------------------------------------


def _symbole(type_: str, e, t) -> list[str]:
    """Le symbole d’un article en e (pixels), t : le sens où il entre."""
    (ex, ey), (tx, ty) = e, t
    centre = f'cx="{_n(ex)}" cy="{_n(ey)}"'
    if type_ == "vis":
        return [f'<path d="M{_n(ex)} {_n(ey)} L{_n(ex + 13 * tx)} {_n(ey + 13 * ty)}" stroke-width="2"/>',
                f'<circle {centre} r="4" fill="{VISSERIE}"/>']
    points = " ".join(f"{_n(ex + 5 * math.cos(math.pi / 3 * i))},{_n(ey + 5 * math.sin(math.pi / 3 * i))}"
                      for i in range(6))
    return [f'<polygon points="{points}" fill="#ffffff" stroke-width="1.4"/>',
            f'<circle {centre} r="1.7" fill="none" stroke-width="1"/>']


def _visserie(fixations, pixel, echelle) -> tuple[list[str], dict[str, list]]:
    """Les symboles, hors de la matière, leur axe en tirets ; et leurs places par repère."""
    positions: dict[str, list] = {}
    if not fixations:
        return [], positions
    lignes = [f'<g class="visserie" stroke="{VISSERIE}" fill="none" stroke-linecap="round">']
    for reference, f in fixations:
        p = pixel(f.point)
        dehors = pixel(tuple(c - s for c, s in zip(f.point, f.sens)))
        dx, dy = dehors[0] - p[0], dehors[1] - p[1]
        longueur = math.hypot(dx, dy)
        visible = longueur > 0.25 * echelle  # sinon l’axe file vers l’observateur : dessinée sur place
        nx, ny = (dx / longueur, dy / longueur) if visible else (0.0, -1.0)
        recul = RECUL_PX[genre(reference)] if visible else 0
        e = p[0] + nx * recul, p[1] + ny * recul
        if recul:
            lignes.append(f'<path class="axe" d="M{_n(e[0])} {_n(e[1])} L{_n(p[0])} {_n(p[1])}" '
                          'stroke-width="0.7" stroke-dasharray="2 2"/>')
        lignes += _symbole(genre(reference), e, (-nx, -ny))
        positions.setdefault(reference, []).append(e)
    return [*lignes, "</g>"], positions


def _reperes(positions: dict[str, list], vignette: bool) -> list[str]:
    """« 4 × VIS-M4x14 » dans la colonne de son côté, relié à chacun de ses symboles."""
    if not positions:
        return []
    cotes: dict[str, list] = {"gauche": [], "droite": []}
    for reference, tous in positions.items():
        for cote in cotes:
            points = [p for p in tous if (p[0] < LARGEUR / 2) == (cote == "gauche")]
            if points:
                cotes[cote].append((sum(p[1] for p in points) / len(points), reference, points))
    lignes = [f'<g class="reperes" font-family="sans-serif" font-size="{REPERE_TEXTE}" font-weight="600" '
              f'fill="{VISSERIE}" dominant-baseline="middle">']
    for cote, groupes in cotes.items():
        haut = MARGE + 10
        bas = VIGNETTE[1] - 14 if vignette and cote == "droite" else HAUTEUR - MARGE - 10
        ys: list[float] = []
        for cy, _, _ in sorted(groupes):
            y = max(haut, min(bas, cy))
            ys.append(max(y, ys[-1] + INTERLIGNE_REPERES) if ys else y)
        if ys and ys[-1] > bas:  # remonter la pile
            ys = [max(haut, y - (ys[-1] - bas)) for y in ys]
        for y, (_, reference, points) in zip(ys, sorted(groupes)):
            gauche = cote == "gauche"
            x_texte = COLONNE - 10 if gauche else LARGEUR - COLONNE + 10
            x_renvoi = COLONNE - 6 if gauche else LARGEUR - COLONNE + 6
            renvois = "".join(f"M{_n(x_renvoi)} {_n(y)} L{_n(px)} {_n(py)}" for px, py in points)
            lignes.append(f'<path class="renvoi" d="{renvois}" stroke="{VISSERIE}" stroke-width="0.5" '
                          'stroke-opacity="0.6" fill="none"/>')
            lignes.append(f'<text x="{_n(x_texte)}" y="{_n(y)}" text-anchor="{"end" if gauche else "start"}">'
                          f'{len(points)} × {reference}</text>')
    return [*lignes, "</g>"]


# --- Les cotes ------------------------------------------------------------------------------


class _Places:
    """Les numéros déjà posés : un nouveau s’en écarte."""

    def __init__(self) -> None:
        self.prises: list[tuple[float, float]] = []

    def libre(self, x, y) -> tuple[float, float]:
        ecart = 2 * NUMERO_RAYON + 2
        essais = [(0, 0)] + [(r * math.cos(a * math.pi / 4), r * math.sin(a * math.pi / 4))
                             for r in (ecart, 2 * ecart, 3 * ecart) for a in range(8)]
        bord = MARGE / 2 + NUMERO_RAYON
        for dx, dy in essais:
            p = (min(max(x + dx, bord), LARGEUR - bord), min(max(y + dy, bord), HAUTEUR - bord))
            if all(math.dist(p, q) >= ecart for q in self.prises):
                break
        self.prises.append(p)
        return p


def _cotes(cotes: tuple[Cote, ...], pixel) -> list[str]:
    """Une ligne à deux flèches par cote, et son numéro."""
    if not cotes:
        return []
    places = _Places()
    lignes = [f'<defs><marker id="fleche-cote" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" '
              f'markerHeight="5" orient="auto-start-reverse"><path d="M0 1 L10 5 L0 9 z" fill="{COTE_TRAIT}"/>'
              '</marker></defs>', '<g class="cotes" font-family="sans-serif">']
    for n, cote in enumerate(cotes, 1):
        a, b = pixel(cote.de), pixel(cote.a)
        milieu = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        longueur = math.dist(a, b)
        lignes.append(f'<g class="cote" data-numero="{n}">')
        if longueur >= TRAIT_MIN:
            lignes.append(f'<path d="M{_n(a[0])} {_n(a[1])} L{_n(b[0])} {_n(b[1])}" stroke="{COTE_TRAIT}" '
                          'stroke-width="1.3" fill="none" marker-start="url(#fleche-cote)" '
                          'marker-end="url(#fleche-cote)"/>')
        # Une ligne courte garde son numéro à côté d’elle, pour rester visible.
        vise = milieu if longueur > 3 * NUMERO_RAYON else (milieu[0] + 24, milieu[1] - 24)
        x, y = places.libre(*vise)
        if math.dist((x, y), milieu) > NUMERO_RAYON:
            lignes.append(f'<path d="M{_n(milieu[0])} {_n(milieu[1])} L{_n(x)} {_n(y)}" stroke="{COTE_TRAIT}" '
                          'stroke-width="0.6" fill="none"/>')
        lignes += [f'<circle cx="{_n(x)}" cy="{_n(y)}" r="{NUMERO_RAYON}" fill="#ffffff" stroke="{COTE_TRAIT}" '
                   'stroke-width="1.3"/>',
                   f'<text x="{_n(x)}" y="{_n(y + 0.5)}" text-anchor="middle" dominant-baseline="middle" '
                   f'font-size="13" font-weight="700" fill="{COTE_TRAIT}">{n}</text>', "</g>"]
    return [*lignes, "</g>"]


# --- L’image --------------------------------------------------------------------------------


def _vignette(autres) -> list[str]:
    """Ce qui est déjà monté à part, en petit."""
    if not autres:
        return []
    _, reste, boite_uv = _classer([], list(autres), VUE_VIGNETTE)
    x0, y0, x1, y1 = VIGNETTE
    place, _ = _cadrage(boite_uv, (x0 + 6, y0 + 22, x1 - 6, y1 - 6))
    return ['<g class="vignette">',
            f'<rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" rx="4" fill="#f8f9fa" '
            f'stroke="{GRIS}" stroke-width="0.8"/>',
            f'<text x="{x0 + 8}" y="{y0 + 14}" font-family="sans-serif" font-size="12" fill="#495057">'
            'Déjà monté à part</text>',
            '<g fill="none" stroke-linecap="round" stroke-linejoin="round">',
            *_chemin("a-part", reste, place, GRIS, 0.6), "</g>", "</g>"]


def image(posee: Posee) -> str:
    """Les vis qu’on pose sont en symboles ; posées, elles rejoignent le dessin, en gris."""
    grises = [p for p in posee.deja_posees if p.designation not in posee.sous_etape.masque]
    valeur, reste, boite_uv = _classer(list(posee.en_valeur), grises, posee.vue)
    u, v, _ = axes(posee.vue)

    def ecran(point):
        q = FreeCAD.Vector(*point)
        return q.dot(u), q.dot(v)

    zoom = posee.sous_etape.zoom
    if zoom:
        us, vs = zip(*(p for t in valeur for p in t))
        boite_uv = min(us) - zoom, min(vs) - zoom, max(us) + zoom, max(vs) + zoom
        valeur, reste = _rogner(valeur, boite_uv), _rogner(reste, boite_uv)
    # Une cote peut sortir des pièces : elle reste dans l’image.
    us, vs = zip(boite_uv[:2], boite_uv[2:], *(ecran(q) for c in posee.cotes for q in (c.de, c.a)))
    place, echelle = _cadrage((min(us), min(vs), max(us), max(vs)),
                              (COLONNE, MARGE + 15, LARGEUR - COLONNE, HAUTEUR - MARGE - 15))

    def pixel(point):
        return place(*ecran(point))

    visserie, positions = _visserie(posee.fixations, pixel, echelle)
    classe, couleur = ("finie", FINIE) if posee.apercu else ("etape", COULEUR)
    lignes = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {LARGEUR} {HAUTEUR}" width="{LARGEUR}" '
        f'height="{HAUTEUR}">',
        f"<title>Étape {posee.numero}.{posee.sous} : {posee.sous_etape.titre}</title>",
        f'<rect width="{LARGEUR}" height="{HAUTEUR}" fill="#ffffff"/>',
        '<g fill="none" stroke-linecap="round" stroke-linejoin="round">',
        *_chemin("posee", reste, place, GRIS, 0.8),
        *_chemin(classe, valeur, place, couleur, 1.2 if posee.apercu else 1.7),
        "</g>",
        *visserie, *_cotes(posee.cotes, pixel), *_reperes(positions, bool(posee.autres)), *_vignette(posee.autres),
        "</svg>", "",
    ]
    return "\n".join(lignes)
