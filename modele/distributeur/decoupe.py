"""Une pièce plate, ou une peau déroulée à plat, réduite à ce qu’il faut pour la
découper : ses contours, ses poches et leur profondeur, ses perçages de chant.

Les plans (planches.py) et les fichiers de découpe (fichiers.py) partent du même
Profil : ils ne peuvent pas se contredire.

Un Profil est vu de son « dessus », la face tournée vers l’observateur ; x et y en
mm depuis le coin bas gauche de la pièce.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import FreeCAD
import Part

from distributeur.dessin import _vers_ecran
from distributeur.piece import boite

V = FreeCAD.Vector
Z = V(0, 0, 1)
DECOUPE = "découpe"
DESSUS, DESSOUS = "dessus", "dessous"
PETIT_TROU = 60  # mm : plus petite, une ouverture garde sa forme quand on déroule une peau
CHANT_MAX = 12  # mm : plus grand, un cylindre couché n’est pas un perçage de chant


class PiecePasPlate(ValueError):
    """Cette forme ne se découpe pas dans un panneau, depuis ses deux faces."""


@dataclass(frozen=True)
class Contour:
    """Un contour fermé. `sommets` : (x, y, bombement) comme dans un DXF : le
    bombement courbe le segment qui suit, tan(angle / 4), 0 pour un trait droit."""

    sommets: tuple[tuple[float, float, float], ...] = ()
    cercle: tuple[float, float, float] | None = None  # x, y, rayon
    face: str = DECOUPE  # ou la face d’où part une poche
    profondeur: float = 0.0
    dehors: bool = False  # le tour de la pièce

    def points(self) -> list[tuple[float, float]]:
        """Le contour en ligne brisée, fermée."""
        if self.cercle:
            x, y, r = self.cercle
            return [(x + r * math.cos(a), y + r * math.sin(a)) for a in (math.tau * i / 96 for i in range(97))]
        sortie = []
        for (x0, y0, b), (x1, y1, _) in zip(self.sommets, self.sommets[1:] + self.sommets[:1]):
            sortie.append((x0, y0))
            if b:
                cx, cy, r, a0, angle = arc(x0, y0, x1, y1, b)
                n = max(8, math.ceil(abs(angle) / math.radians(4)))
                sortie += [(cx + r * math.cos(a0 + angle * i / n), cy + r * math.sin(a0 + angle * i / n))
                           for i in range(1, n)]
        return [*sortie, sortie[0]]

    def boite(self) -> tuple[float, float, float, float]:
        if self.cercle:
            x, y, r = self.cercle
            return x - r, y - r, x + r, y + r
        points = [(x, y) for x, y, _ in self.sommets]
        for (x0, y0, b), (x1, y1, _) in zip(self.sommets, self.sommets[1:] + self.sommets[:1]):
            if b:  # un arc dépasse ses deux bouts là où il passe par un quart de tour
                cx, cy, r, a0, angle = arc(x0, y0, x1, y1, b)
                for quart in range(4):
                    a = quart * math.pi / 2
                    if (a - a0 if angle > 0 else a0 - a) % math.tau < abs(angle):
                        points.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        xs, ys = zip(*points)
        return min(xs), min(ys), max(xs), max(ys)

    def arcs(self) -> list[tuple[float, float, float]]:
        """Centre et rayon de chaque arrondi, sans répétition."""
        trouves = []
        for (x0, y0, b), (x1, y1, _) in zip(self.sommets, self.sommets[1:] + self.sommets[:1]):
            if b:
                c = tuple(round(v, 1) + 0.0 for v in arc(x0, y0, x1, y1, b)[:3])
                if c not in trouves:
                    trouves.append(c)
        return trouves


@dataclass(frozen=True)
class Chant:
    """Un perçage dans l’épaisseur : son entrée, sa hauteur depuis le dessous."""

    x: float
    y: float
    hauteur: float
    diametre: float
    profondeur: float


@dataclass(frozen=True)
class Profil:
    largeur: float
    hauteur: float
    epaisseur: float
    contours: tuple[Contour, ...]
    chants: tuple[Chant, ...] = ()


def arc(x0, y0, x1, y1, bombement) -> tuple[float, float, float, float, float]:
    """Centre, rayon, angle de départ et angle parcouru d’un segment bombé."""
    angle = 4 * math.atan(bombement)
    corde = math.hypot(x1 - x0, y1 - y0)
    r = corde / (2 * math.sin(abs(angle) / 2))
    recul = (corde / 2) / math.tan(angle / 2)
    cx = (x0 + x1) / 2 - (y1 - y0) / corde * recul
    cy = (y0 + y1) / 2 + (x1 - x0) / corde * recul
    return cx, cy, r, math.atan2(y0 - cy, x0 - cx), angle


# --- Des arêtes aux contours ------------------------------------------------------


def _net(v: float) -> float:
    return round(v, 2) + 0.0


def _ranger(sommets: list[tuple[float, float, float]]) -> tuple[tuple[float, float, float], ...]:
    """Toujours le même départ et le même sens : le fichier ne dépend pas du calcul."""
    def aire(s):
        return sum(x0 * y1 - x1 * y0 for (x0, y0, _), (x1, y1, _) in zip(s, s[1:] + s[:1]))

    if aire(sommets) < 0:
        inverse = sommets[::-1]
        sommets = [(x, y, -inverse[(i + 1) % len(inverse)][2]) for i, (x, y, _) in enumerate(inverse)]
    sommets = [(_net(x), _net(y), round(b, 5) + 0.0) for x, y, b in sommets]
    debut = min(range(len(sommets)), key=lambda i: sommets[i][:2])
    return tuple(sommets[debut:] + sommets[:debut])


def _sans_points_alignes(sommets):
    garde = True
    while garde and len(sommets) > 3:
        garde = False
        for i, (x, y, b) in enumerate(sommets):
            xa, ya, ba = sommets[i - 1]
            xc, yc, _ = sommets[(i + 1) % len(sommets)]
            corde = math.hypot(xc - xa, yc - ya)
            if not b and not ba and corde and abs((xc - xa) * (y - ya) - (yc - ya) * (x - xa)) / corde < 0.004:
                sommets = sommets[:i] + sommets[i + 1:]
                garde = True
                break
    return sommets


def _contour(fil: Part.Wire, **details) -> Contour:
    """Un fil plat (z constant) en contour : droites et arcs exacts, le reste en
    lignes brisées."""
    aretes = fil.OrderedEdges
    courbes = [a.Curve for a in aretes]
    if all(isinstance(c, Part.Circle) for c in courbes):
        c = courbes[0]
        if all((k.Location - c.Location).Length < 1e-3 and abs(k.Radius - c.Radius) < 1e-3 for k in courbes) and (
                abs(sum(a.Length for a in aretes) - math.tau * c.Radius) < 1e-2):
            return Contour(cercle=(_net(c.Location.x), _net(c.Location.y), _net(c.Radius)), **details)
    sommets = []
    for a in aretes:
        depart, fin = a.firstVertex(True).Point, a.lastVertex(True).Point
        if isinstance(a.Curve, Part.Line):
            sommets.append((depart.x, depart.y, 0.0))
        elif isinstance(a.Curve, Part.Circle):
            milieu = a.valueAt((a.FirstParameter + a.LastParameter) / 2)
            corde = fin - depart
            # La flèche, signée : le bombement est le rapport de la flèche à la demi-corde.
            ecart = milieu - (depart + fin) / 2
            signe = -1 if corde.x * ecart.y - corde.y * ecart.x > 0 else 1
            sommets.append((depart.x, depart.y, signe * ecart.Length / (corde.Length / 2)))
        else:
            points = a.discretize(Deflection=0.05)
            if (points[0] - depart).Length > (points[-1] - depart).Length:
                points.reverse()
            sommets += [(q.x, q.y, 0.0) for q in points[:-1]]
    return Contour(sommets=_ranger(_sans_points_alignes(sommets)), **details)


# --- Une pièce plate ----------------------------------------------------------------


def _section(forme: Part.Shape, z: float) -> Part.Shape:
    fils = forme.slice(Z, z)
    face = Part.makeFace(fils, "Part::FaceMakerBullseye")
    face.translate(V(0, 0, -z))
    return face


def _recouvre(face, autre) -> bool:
    """`autre` contient `face`, à peu près."""
    return abs(face.common(autre).Area - face.Area) < max(0.3, 0.002 * face.Area)


def _poches(plein: Part.Shape, sections: list[Part.Shape], niveaux: list[float]) -> list[Contour]:
    """Ce qui manque à une section sans manquer à toutes : une poche, de l’une des faces."""
    vides = [plein.cut(s) for s in sections]
    n, contours = len(sections), []
    for i, vide in enumerate(vides):
        for face in vide.removeSplitter().Faces:
            if face.Area < 0.5:
                continue
            if all(_recouvre(face, vides[j]) for j in range(i)):
                cote, profondeur, suivant = DESSOUS, niveaux[i + 1] - niveaux[0], i + 1
            elif all(_recouvre(face, vides[j]) for j in range(i + 1, n)):
                cote, profondeur, suivant = DESSUS, niveaux[-1] - niveaux[i], i - 1
            else:
                raise PiecePasPlate("une poche fermée des deux côtés ne se fraise pas")
            if 0 <= suivant < n and _recouvre(face, vides[suivant]):
                continue  # la même poche, plus profonde
            contours.append(_contour(face.OuterWire, face=cote, profondeur=round(profondeur, 2)))
    return contours


def _chants(forme: Part.Shape) -> list[Chant]:
    # Par axe : un trou qui traverse une ouverture est coupé en deux, c’est le même.
    axes: dict[tuple, list] = {}
    for face in forme.Faces:
        s = face.Surface
        if not isinstance(s, Part.Cylinder) or abs(s.Axis.z) > 1e-6 or s.Radius > CHANT_MAX:
            continue
        sens = s.Axis if (round(s.Axis.x, 6), round(s.Axis.y, 6)) > (0, 0) else s.Axis * -1
        le_long = [v.Point.dot(sens) for v in face.Vertexes]
        pied = s.Center - sens * s.Center.dot(sens)
        a, b = min(le_long), max(le_long)
        if forme.isInside(pied + sens * ((a + b) / 2), 1e-4, False):
            continue  # un arrondi, pas un trou
        cle = tuple(round(v, 2) + 0.0 for v in (*pied, *sens, s.Radius))
        axes.setdefault(cle, [pied, sens, s.Radius, []])[3].extend((a, b))
    chants = []
    for pied, sens, rayon, bouts in axes.values():
        a, b = (pied + sens * k for k in (min(bouts), max(bouts)))
        dehors = [q for q, cote in ((a, -1), (b, 1)) if not forme.isInside(q + sens * (cote * 0.3), 1e-4, False)]
        entree = min(dehors or [a, b], key=lambda p: (round(p.x, 1), round(p.y, 1)))
        chants.append(Chant(*(round(v, 1) + 0.0 for v in (entree.x, entree.y, entree.z, 2 * rayon, (b - a).Length))))
    return sorted(chants, key=lambda c: (c.x, c.y, c.hauteur, c.diametre))


def profil(forme: Part.Shape, direction) -> Profil:
    """Le profil d’une pièce plate dont le dessus regarde dans `direction`."""
    forme = forme.transformed(_vers_ecran(direction), False, True)
    b = forme.BoundBox
    forme.translate(V(-b.XMin, -b.YMin, -b.ZMin))
    niveaux = sorted({round(f.Vertexes[0].Point.z, 3) for f in forme.Faces
                      if isinstance(f.Surface, Part.Plane) and abs(abs(f.normalAt(0, 0).z) - 1) < 1e-6})
    # Près du bas de chaque tranche, pas au milieu : les perçages de chant y passent.
    sections = [_section(forme, a + (c - a) / 10) for a, c in zip(niveaux, niveaux[1:])]
    plein = sections[0].fuse(sections[1:]) if len(sections) > 1 else sections[0]
    plein = plein.removeSplitter()
    if len(plein.Faces) != 1:
        raise PiecePasPlate(f"{len(plein.Faces)} morceaux")
    face = plein.Faces[0]
    trous = [_contour(f) for f in face.Wires if not f.isSame(face.OuterWire)]
    contours = [_contour(face.OuterWire, dehors=True), *_trier(trous), *_trier(_poches(plein, sections, niveaux))]
    _, _, largeur, hauteur = contours[0].boite()
    return Profil(round(largeur, 2), round(hauteur, 2), round(b.ZLength, 2), tuple(contours),
                  tuple(_chants(forme)))


def _trier(contours: list[Contour]) -> list[Contour]:
    """De gauche à droite, puis de bas en haut."""
    def cle(c):
        x0, y0, x1, y1 = c.boite()
        return round((x0 + x1) / 2), round((y0 + y1) / 2), round(x1 - x0, 1), c.profondeur
    return sorted(contours, key=cle)


# --- Une peau déroulée ----------------------------------------------------------------


@dataclass(frozen=True)
class Enroulement:
    """Comment une peau ronde se met à plat : son rayon au milieu de l’épaisseur, en
    bas et en haut (différents pour un cône), entre deux hauteurs."""

    r_bas: float
    r_haut: float
    z_bas: float
    z_haut: float
    epaisseur: float

    @property
    def sinus(self) -> float:
        """Celui du demi-angle du cône ; 0 pour un cylindre."""
        return (self.r_haut - self.r_bas) / math.hypot(self.r_haut - self.r_bas, self.z_haut - self.z_bas)

    def surface(self, retrait: float) -> Part.Shape:
        """La surface à `retrait` mm du milieu, vers le dehors ; jointe à l’arrière."""
        h, axe = self.z_haut - self.z_bas, (V(0, 0, self.z_bas), Z)
        if self.sinus:
            forme = Part.makeCone(self.r_bas + retrait, self.r_haut + retrait, h, *axe)
        else:
            forme = Part.makeCylinder(self.r_bas + retrait, h, *axe)
        face = next(f for f in forme.Faces if not isinstance(f.Surface, Part.Plane))
        face.rotate(V(0, 0, 0), Z, 90)
        # Un trait de scie d’un centième, à l’arrière : chaque point a un seul angle.
        return face.cut(boite(-0.005, 0.005, 0, 2 * self.r_haut, self.z_bas - 1, self.z_haut + 1))

    def a_plat(self, angle: float, z: float) -> tuple[float, float]:
        """`angle` en radians depuis l’avant, positif vers la droite. Vu du dehors."""
        if not self.sinus:
            return angle * self.r_bas, z - self.z_bas
        rayon = (self.r_bas + (z - self.z_bas) * (self.r_haut - self.r_bas) / (self.z_haut - self.z_bas)) / self.sinus
        a = angle * self.sinus
        return rayon * math.sin(a), -rayon * math.cos(a)


def _angle(q) -> float:
    return math.atan2(q.x, -q.y)


def _fils_deroules(forme, e: Enroulement, retrait: float) -> list[list[tuple[float, float]]]:
    sortie = []
    for face in e.surface(retrait).common(forme).Faces:
        for fil in face.Wires:
            points = []
            for a in fil.OrderedEdges:
                depart = a.firstVertex(True).Point
                droite = isinstance(a.Curve, Part.Line) or (
                    isinstance(a.Curve, Part.Circle) and abs(abs(a.Curve.Axis.z) - 1) < 1e-6 and not e.sinus)
                morceau = [depart, a.lastVertex(True).Point] if droite else a.discretize(Deflection=0.03)
                if (morceau[0] - depart).Length > (morceau[-1] - depart).Length:
                    morceau.reverse()
                points += morceau[:-1]
            angles = [_angle(q) for q in points]
            milieu = (min(angles) + max(angles)) / 2
            r = e.r_bas + retrait
            if not e.sinus and (max(angles) - min(angles)) * r < PETIT_TROU:
                # Une petite ouverture garde sa taille ; seul son milieu suit la peau.
                angles = [milieu + (a - milieu) * r / e.r_bas for a in angles]
            sortie.append([e.a_plat(a, q.z) for a, q in zip(angles, points)])
    return sortie


def _en_contour(points, dx: float, dy: float, **details) -> Contour:
    points = [(x - dx, y - dy) for x, y in points]
    xs, ys = zip(*points)
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    rayons = [math.hypot(x - cx, y - cy) for x, y in points]
    if len(points) > 8 and max(rayons) - min(rayons) < 0.06:
        return Contour(cercle=(_net(cx), _net(cy), round(20 * max(rayons)) / 20), **details)
    return Contour(sommets=_ranger(_sans_points_alignes([(x, y, 0.0) for x, y in points])), **details)


def derouler(forme: Part.Shape, e: Enroulement) -> Profil:
    """La peau à plat, vue du dehors, aux cotes du milieu de son épaisseur. Une
    ouverture qui n’atteint pas le dehors est une poche, creusée du dedans."""
    marge = min(1.0, e.epaisseur / 5)
    dedans = _fils_deroules(forme, e, -e.epaisseur / 2 + marge)
    dehors = _fils_deroules(forme, e, e.epaisseur / 2 - marge)

    def etendue(fil):
        xs, ys = zip(*fil)
        return min(xs), min(ys), max(xs), max(ys)

    def milieu(fil):
        x0, y0, x1, y1 = etendue(fil)
        return (x0 + x1) / 2, (y0 + y1) / 2

    dedans.sort(key=lambda f: -(etendue(f)[2] - etendue(f)[0]))
    x0, y0, x1, y1 = etendue(dedans[0])
    contours = []
    for fil in dedans[1:]:
        perce = any(math.dist(milieu(fil), milieu(autre)) < 1 for autre in dehors)
        contours.append(_en_contour(fil, x0, y0) if perce else
                        _en_contour(fil, x0, y0, face=DESSOUS, profondeur=_profondeur(forme, e, milieu(fil))))
    return Profil(round(x1 - x0, 2), round(y1 - y0, 2), e.epaisseur,
                  (_en_contour(dedans[0], x0, y0, dehors=True), *_trier(contours)))


def _profondeur(forme, e: Enroulement, milieu) -> float:
    """Depuis le dedans d’une peau ronde, jusqu’à la matière."""
    x, h = milieu
    a, z = x / e.r_bas, h + e.z_bas
    r0 = e.r_bas - e.epaisseur / 2
    for i in range(1, round(e.epaisseur * 10)):
        r = r0 + i / 10
        if forme.isInside(V(r * math.sin(a), -r * math.cos(a), z), 1e-4, False):
            return round(i / 10 - 0.1, 1) + 0.0
    raise PiecePasPlate("une poche sans fond")
