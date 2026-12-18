"""Les plans A3 cotés : l’îlot, puis chaque pièce à fabriquer ou à percer. Une planche
par PDF, et la même page en SVG pour le site. Porté de thyra (modele/porte/planches.py).

Chaque élément de fabrication.elements est sur une planche, et une seule (un élément
oublié est refusé). Une pièce plate est dessinée d’après son Profil, celui de son
fichier DXF ; une pièce imprimée, d’après sa forme, celle de son fichier STL.

Sur une pièce plate : ses cotes hors tout, ses décrochements, et un numéro par perçage,
poche ou arrondi, repris dans le tableau. x et y : son milieu, depuis le coin bas gauche
de la pièce. Les vues se rangent seules, à la plus grande échelle où tout tient.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import cached_property

from distributeur import dosage, sources
from distributeur.decoupe import DECOUPE, DESSOUS, DESSUS, Contour, Profil
from distributeur.dessin import ECHELLES, Case, Planche, Repere, Vue, couper_lignes, mm, projeter
from distributeur.fabrication import CUVE, IMPRESSION, Element, elements, enroulement
from distributeur.modele import Modele
from distributeur.socle import points_patins
from parametres import Parametres

FACE, COTE, PLAN = (0, -1, 0), (1, 0, 0), (0, 0, 1)
VUES = {FACE: "de face", COTE: "de droite", PLAN: "de dessus"}

# Clé → (titre, pièces). La clé nomme le PDF : plan-2-socle.pdf.
PLANCHES: dict[str, tuple[str, tuple[str, ...]]] = {
    "1-ensemble": ("Ensemble", ()),
    "2-socle": ("Socle", ("Plateau du socle", "Lest", "Bride du câble")),
    "3-pied": ("Pied et compartiment de la carte",
               ("Pied", "Cloison de la carte", "Trappe", "Tasseau de la trappe")),
    "4-anneaux": ("Fond, anneaux et couvercle",
                  ("Fond du corps", "Anneau du bas", "Anneau de la porte", "Anneau porteur", "Anneau du haut",
                   "Couvercle")),
    "5-peau": ("Peau, porte et cône, déroulés à plat",
               ("Peau du corps", "Porte arrière", "Cône fixe", "Montant de la porte")),
    "6-reservoir": ("Réservoir", ("Réservoir", "Couvercle du réservoir", "Joint du réservoir")),
    "7-eau": ("Bloc d’eau", ("Caisse de l’eau", "Couvercle de l’eau", "Plinthe", "Cale du bidon", "Mousse du capteur")),
    "8-chassis": ("Châssis du bloc de dosage",
                  ("Platine", "Tablette du doseur", "Butée du doseur")),
    "9-joues": ("Joues et cales du bloc de dosage",
                ("Joue gauche", "Joue droite", "Cale basse du capteur", "Cale haute du capteur",
                 "Cales du moteur du bec")),
    "10-pesee": ("Support de la pesée et palettes", ("Support de la pesée", "Palettes souples")),
    "11-doseur": ("Doseur : pièces imprimées",
                  ("Carter du doseur", "Couvercle du carter", "Roue du doseur", "Entraîneur du doseur",
                   "Loquet arrière du doseur", "Loquet gauche du doseur")),
    "12-bec": ("Pesée et bec : pièces imprimées",
               ("Bac de la pesée", "Palonnier de bascule", "Entonnoir du bec", "Bec", "Pignon du bec",
                "Taquet du bec")),
}

# D’où regarder une pièce qui n’est pas plate. Deux vues donnent ses trois cotes.
VUES_PIECES = {
    "Carter du doseur": (FACE, COTE), "Couvercle du carter": (FACE, COTE), "Roue du doseur": (FACE, COTE),
    "Entraîneur du doseur": (FACE, COTE), "Bac de la pesée": (FACE, COTE), "Palonnier de bascule": (FACE, COTE),
    "Bec": (COTE, PLAN), "Entonnoir du bec": (FACE, PLAN), "Réservoir": (FACE, PLAN),
}
VUES_DEFAUT = (PLAN, FACE)

MARGES = (13.0, 17.0, 5.0, 4.0)  # mm de papier, à gauche, en bas, à droite, en haut d’une vue
LARGEUR_TABLEAU = 112.0
COLONNES = ("Pièce", "n°", "Quoi", "x", "y", "Taille", "Prof.")
LARGEURS = (36, 6, 24, 11, 11, 15, 9)
TAILLE = 1.6  # mm : le texte du tableau


class PlancheManquante(ValueError):
    """Une pièce à fabriquer n’est sur aucune planche, ou est sur deux."""


class PlanchePleine(ValueError):
    """Les vues ne tiennent pas, même à la plus petite échelle."""


@dataclass(frozen=True)
class VuePlacee:
    """Une vue à ranger : son étendue (mm du modèle) et de quoi la dessiner."""

    element: Element
    direction: tuple[int, int, int] | None = None  # None : un profil plat

    @cached_property
    def vue(self) -> Vue:
        if self.direction:
            return projeter([self.element.forme], self.direction)
        profil = self.element.profil
        return Vue((((0.0, 0.0), (profil.largeur, profil.hauteur)),))

    @property
    def taille(self) -> tuple[float, float]:
        u0, v0, u1, v1 = self.vue.boite()
        return u1 - u0, v1 - v0


class Contexte:
    """Le modèle, ses éléments à fabriquer et ce que les planches répètent."""

    def __init__(self, modele: Modele):
        self.modele, self.p = modele, modele.parametres
        self.elements = elements(modele)
        rangees = [piece for _, pieces in PLANCHES.values() for piece in pieces]
        for piece in dict.fromkeys(e.piece for e in self.elements):
            if rangees.count(piece) != 1:
                raise PlancheManquante(f"{piece} : sur {rangees.count(piece)} planche, la ranger dans PLANCHES")

    def de(self, cle: str) -> list[Element]:
        pieces = PLANCHES[cle][1]
        return sorted((e for e in self.elements if e.piece in pieces), key=lambda e: pieces.index(e.piece))

    def planche(self, cle: str) -> Planche:
        b = self.modele.boite_englobante
        numero = cle.split("-")[0]
        return Planche(PLANCHES[cle][0], f"{numero}/{len(PLANCHES)}", [
            f"Îlot de {mm(round(b.XLength))} × {mm(round(b.YLength))} × {mm(round(b.ZLength))} mm, posé au sol",
            "Cotes en mm ; échelle sous chaque vue",
            "Gauche et droite vues de devant, face au bouton",
            "Généré par modele/generer.py depuis modele/parametres.py",
            "Ni construit ni essayé : à revoir au banc d’essai",
        ])


# --- Les perçages, poches et arrondis d’une pièce plate -----------------------------------


@dataclass(frozen=True)
class Usinage:
    """Une ligne du tableau, et où mettre son numéro sur la vue."""

    quoi: str
    x: float
    y: float
    taille: str
    profondeur: str = ""
    demi: float = 0.0  # la moitié de sa largeur : son numéro se met à côté


def _forme(contour: Contour) -> str:
    """« Ø 16 » ou « 36 × 31 »."""
    if contour.cercle:
        return f"Ø {mm(2 * contour.cercle[2])}"
    x0, y0, x1, y1 = contour.boite()
    return f"{mm(x1 - x0)} × {mm(y1 - y0)}"


def reperes(profil: Profil) -> list[Usinage]:
    """Tout ce qui se perce, se creuse ou s’arrondit, dans l’ordre du fichier."""
    sortie = []
    for contour in profil.contours:
        x0, y0, x1, y1 = contour.boite()
        x, y, demi = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2
        if contour.dehors:
            if contour.cercle:
                sortie.append(Usinage("Tour", x, y, _forme(contour)))
        elif contour.face == DECOUPE:
            sortie.append(Usinage("Trou" if contour.cercle else "Ouverture", x, y, _forme(contour), demi=demi))
        else:
            cote = ("Trou borgne" if contour.cercle else "Poche") + {DESSUS: "", DESSOUS: ", au dos"}[contour.face]
            sortie.append(Usinage(cote, x, y, _forme(contour), mm(contour.profondeur), demi))
        # Dans une petite ouverture, les grands rayons suivent l’anneau : ils n’apprennent rien.
        grande = contour.dehors or max(x1 - x0, y1 - y0) > 60
        sortie += [Usinage("Arrondi, centre", cx, cy, f"R {mm(r)}") for cx, cy, r in contour.arcs() if grande or r < 60]
    for c in profil.chants:
        sortie.append(Usinage(f"Chant, à {mm(c.hauteur)} du dos", c.x, c.y, f"Ø {mm(c.diametre)}", mm(c.profondeur)))
    return sortie


def decrochements(profil: Profil) -> tuple[list[float], list[float]]:
    """Les x et les y des bords droits du tour, quand il n’est pas un simple rectangle."""
    tour = profil.contours[0]
    xs, ys = {0.0, round(profil.largeur, 1)}, {0.0, round(profil.hauteur, 1)}
    for (x0, y0, b), (x1, y1, _) in zip(tour.sommets, tour.sommets[1:] + tour.sommets[:1]):
        if b or math.hypot(x1 - x0, y1 - y0) < 2:
            continue
        if abs(x0 - x1) < 0.01:
            xs.add(round(x0, 1))
        elif abs(y0 - y1) < 0.01:
            ys.add(round(y0, 1))
    return sorted(xs), sorted(ys)


def _dessiner_profil(r: Repere, profil: Profil) -> None:
    for contour in profil.contours:
        points = [r.p(*q) for q in contour.points()]
        if contour.face == DECOUPE:
            r.page.trait(points, epaisseur=0.35)
        else:
            x0, _, x1, _ = contour.boite()
            petit = (x1 - x0) / r.echelle < 4
            tirets = ((0.5, 0.4) if petit else (1.2, 0.8)) if contour.face == DESSOUS else None
            r.page.trait(points, epaisseur=0.18, tirets=tirets)
    for c in profil.chants:
        x, y = r.p(c.x, c.y)
        r.page.trait([(x - 0.8, y), (x + 0.8, y)], epaisseur=0.3)
        r.page.trait([(x, y - 0.8), (x, y + 0.8)], epaisseur=0.3)


def _coter_profil(r: Repere, profil: Profil) -> None:
    xs, ys = decrochements(profil)
    loin_x = loin_y = -4.5
    if len(xs) > 2:
        r.chaine(xs, 0, -3.5)
        loin_x = -8
    if len(ys) > 2:
        r.chaine(ys, 0, -3.5, verticale=True)
        loin_y = -8.5
    r.cote((0, 0), (profil.largeur, 0), loin_x)
    r.cote((0, 0), (0, profil.hauteur), loin_y)


def numeros(lignes: list[Usinage]) -> list[str]:
    """Le numéro de chaque ligne. Le tour et les arrondis n’en ont pas : leur centre est
    souvent dans le vide, le tableau suffit."""
    sortie, n = [], 0
    for ligne in lignes:
        muet = ligne.quoi == "Tour" or ligne.quoi.startswith("Arrondi")
        n += not muet
        sortie.append("" if muet else str(n))
    return sortie


def _semis(points: list[tuple[float, float]]):
    """Un point tous les 0,4 mm au plus, le long d’un contour."""
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        n = max(1, math.ceil(math.hypot(x1 - x0, y1 - y0) / 0.4))
        yield from ((x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n) for i in range(n))


def _numeroter(r: Repere, profil: Profil) -> None:
    """Un numéro à côté de chaque usinage ; ceux de même centre ensemble (« 2, 4 »)."""
    lignes = reperes(profil)
    centres: dict[tuple[float, float], list[tuple[str, float]]] = {}
    for numero, ligne in zip(numeros(lignes), lignes):
        if numero:
            centres.setdefault((round(ligne.x, 1), round(ligne.y, 1)), []).append((numero, ligne.demi))
    # Ce qu’un numéro ne doit pas couvrir : les petits trous, les croix, les autres numéros.
    pris = []
    for u, v in centres:
        x, y = r.p(u, v)
        demi = max((d for _, d in centres[u, v]), default=0) / r.echelle
        if demi < 8:
            demi = max(demi, 0.8)
            pris.append((x - demi, y - demi, x + demi, y + demi))
    traits = [q for contour in profil.contours for q in _semis([r.p(*q) for q in contour.points()])]
    for (u, v), groupe in centres.items():
        x, y = r.p(u, v)
        texte = ", ".join(numero for numero, _ in groupe)
        large, haut = 0.95 * len(texte), 1.2
        demi = max(max((d for _, d in groupe if d < 60), default=0) / r.echelle, 0.8) + 0.5
        bas = y - haut / 2
        places = [(x + demi, bas), (x - demi - large, bas), (x - large / 2, y + demi), (x - large / 2, y - demi - haut),
                  (x + demi, bas + 1.6), (x - demi - large, bas + 1.6), (x + demi, bas - 1.6), (x - demi - large, bas - 1.6)]

        def libre(place) -> bool:
            a, b = place
            return (r.gauche + 0.4 < a and a + large < r.droite - 0.4 and r.bas + 0.4 < b and b + haut < r.haut - 0.4
                    and not any(a < x1 and x0 < a + large and b < y1 and y0 < b + haut for x0, y0, x1, y1 in pris))

        def degagee(place) -> bool:
            a, b = place
            return libre(place) and not any(a - 0.2 < x < a + large + 0.2 and b - 0.2 < y < b + haut + 0.2 for x, y in traits)

        a, b = next(filter(degagee, places), None) or next(filter(libre, places), places[0])
        pris.append((a, b, a + large, b + haut))
        r.page.texte(a, b, texte, taille=1.6, gras=True)


# --- Ranger les vues ------------------------------------------------------------------------


def _echelle(taille: tuple[float, float], maxi: float) -> int:
    """La plus grande échelle normalisée où la vue tient dans un carré de `maxi` mm."""
    return next((n for n in ECHELLES if max(taille) / n <= maxi), ECHELLES[-1])


def _epaisseur(profil: Profil) -> str:
    quoi = "long." if profil.epaisseur > max(profil.largeur, profil.hauteur) else "ép."
    return f"{quoi} {mm(profil.epaisseur)}"


def _sous_titre(v: VuePlacee, n: int) -> str:
    e = v.element
    morceaux = [f"vue {VUES[v.direction]}" if v.direction else _epaisseur(e.profil), f"1:{n}"]
    if e.quantite > 1:
        morceaux.append(f"× {e.quantite}")
    return ", ".join(morceaux)


def _etages(vues: list[VuePlacee], zone: Case, echelles: list[int]):
    """Les vues de gauche à droite, étage par étage ; None si elles débordent."""
    g, b, d, h = MARGES
    etages, courant, x = [], [], 0.0
    for v, n in zip(vues, echelles):
        largeur = max(v.taille[0] / n + g + d, 27)  # 27 : la place du nom
        if courant and x + largeur > zone.largeur:
            etages.append(courant)
            courant, x = [], 0.0
        if largeur > zone.largeur:
            return None
        courant.append((v, n, largeur, v.taille[1] / n + b + h))
        x += largeur
    etages.append(courant)
    return etages if sum(max(c[3] for c in etage) for etage in etages) <= zone.hauteur else None


def _details(v: VuePlacee) -> int:
    """Combien de choses à lire sur cette vue."""
    return 5 if v.direction else len(reperes(v.element.profil)) + sum(map(len, decrochements(v.element.profil)))


def _ranger(vues: list[VuePlacee], zone: Case) -> list[tuple[VuePlacee, int, Case]]:
    for maxi in range(80, 8, -4):
        echelles = [_echelle(v.taille, maxi) for v in vues]
        if _etages(vues, zone, echelles):
            break
    else:
        raise PlanchePleine(f"{len(vues)} vues")
    # La place qui reste va d’abord aux pièces les plus usinées.
    for i in sorted(range(len(vues)), key=lambda i: -_details(vues[i])):
        while echelles[i] > 1:
            essai = [*echelles]
            essai[i] = ECHELLES[ECHELLES.index(echelles[i]) - 1]
            if not _etages(vues, zone, essai):
                break
            echelles = essai
    etages = _etages(vues, zone, echelles)
    sortie, y = [], zone.y1
    reste_y = (zone.hauteur - sum(max(c[3] for c in etage) for etage in etages)) / len(etages)
    for etage in etages:
        hauteur = max(c[3] for c in etage) + reste_y
        reste = (zone.largeur - sum(c[2] for c in etage)) / len(etage)
        x = zone.x0
        for v, n, largeur, _ in etage:
            sortie.append((v, n, Case(x, y - hauteur, x + largeur + reste, y)))
            x += largeur + reste
        y -= hauteur
    return sortie


def _nom(page, x: float, y: float, nom: str, largeur: float, sous_titre: str) -> None:
    for ligne in couper_lignes(nom, largeur, 2.1):
        page.texte(x, y, ligne, taille=2.1, ancre="centre", gras=True)
        y -= 2.6
    page.texte(x, y, sous_titre, taille=1.7, ancre="centre")


def _poser(planche: Planche, v: VuePlacee, n: int, case: Case) -> None:
    g, b, d, h = MARGES
    u0, v0, u1, v1 = v.vue.boite()
    x0 = case.x0 + g + (case.largeur - g - d - (u1 - u0) / n) / 2
    y0 = case.y0 + b + (case.hauteur - b - h - (v1 - v0) / n) / 2
    r = Repere(planche.page, v.vue, n, x0, y0)
    if v.direction:
        r.dessiner()
        # Les cotes de la pièce, celles de son fichier : la vue, elle, est arrondie.
        x, y, z = v.element.cotes
        largeur, hauteur = {FACE: (x, z), COTE: (y, z), PLAN: (x, y)}[v.direction]
        r.cote((u0, v0), (u1, v0), -4.5, mm(largeur))
        r.cote((u0, v0), (u0, v1), -4.5, mm(hauteur))
    else:
        _dessiner_profil(r, v.element.profil)
        _coter_profil(r, v.element.profil)
        _numeroter(r, v.element.profil)
    _nom(planche.page, (r.gauche + r.droite) / 2, r.bas - 11, v.element.nom, case.largeur - 2, _sous_titre(v, n))


# --- Les tableaux ---------------------------------------------------------------------------


def _lignes_profils(les_elements: list[Element]) -> list[tuple[str, ...]]:
    lignes = []
    for e in les_elements:
        usinages = reperes(e.profil) if e.profil else []
        for i, (numero, r) in enumerate(zip(numeros(usinages), usinages)):
            lignes.append((e.nom if i == 0 else "", numero, r.quoi, mm(r.x), mm(r.y), r.taille, r.profondeur))
    return lignes


def _tableau_profils(planche: Planche, lignes, case: Case) -> None:
    """À droite des vues, au-dessus du cartouche."""
    if not lignes:
        return
    hauteur = (len(lignes) + 1) * TAILLE * 1.7
    if hauteur > case.hauteur - 5:
        raise PlanchePleine(f"{len(lignes)} lignes de tableau")
    planche.page.texte(case.x0, case.y1 - 3, "Perçages, poches et arrondis", taille=2.6, gras=True)
    planche.tableau(case.x0, case.y1 - 5, COLONNES, _abreger(lignes), LARGEURS, taille=TAILLE)


def _abreger(lignes):
    """Un nom trop long pour sa colonne passe sur la ligne suivante, vide par construction."""
    sortie = [list(ligne) for ligne in lignes]
    for i, ligne in enumerate(sortie):
        morceaux = couper_lignes(ligne[0], LARGEURS[0] - 2, TAILLE)
        if len(morceaux) > 1:
            ligne[0] = morceaux[0]
            if i + 1 < len(sortie) and not sortie[i + 1][0]:
                sortie[i + 1][0] = " ".join(morceaux[1:])
            else:
                ligne[0] = " ".join(morceaux)
    return sortie


NOTE_TABLEAU = ("x et y : le milieu, depuis le coin bas gauche de la pièce. Poche et trou borgne : creusés depuis la face dessinée, "
                "ou depuis l’autre (« au dos », en tirets). « Chant » (+) : percé dans l’épaisseur, après la découpe.")


def _cotes_cles(p: Parametres) -> dict[str, list[tuple[str, str]]]:
    """Ce qui compte sur une pièce imprimée, en plus de ses cotes hors tout."""
    d = p.dosage
    rayon, demi = dosage.carter_retenu()
    moyeu, demi_roue, nombre = dosage.roue_retenue()
    return {
        "Carter du doseur": [("Intérieur", f"Ø {mm(2 * rayon)} × {mm(2 * demi)}"), ("Paroi", mm(d.carter_paroi)),
                             ("Sortie, en bas", f"{mm(2 * demi)} × {mm(2 * d.carter_sortie)}"),
                             ("Trémie, en haut", f"Ø {mm(2 * d.tremie_rayon)}, hauteur {mm(d.tremie_hauteur)}")],
        "Couvercle du carter": [("Disque", f"Ø {mm(2 * (rayon + d.carter_paroi))}, paroi {mm(d.paroi)}"),
                                ("Palier", f"Ø {mm(2 * (moyeu + d.jeu_impression))}")],
        "Roue du doseur": [("Moyeu", f"Ø {mm(2 * moyeu)} × {mm(2 * demi_roue)}, paroi {mm(d.roue_paroi)}"),
                           ("Fentes", f"{nombre}, largeur {mm(d.palette_epaisseur + 0.4)}"),
                           ("Six pans", "11 sur plats")],
        "Entraîneur du doseur": [("Six pans", "10,5 sur plats"),
                                 ("Axe du moteur", f"Ø {mm(sources.cotes('moteur-doseur', 'axe de Ø # mm')[0])}")],
        "Bac de la pesée": [("Cuve", f"{mm(d.bac_longueur)} × {mm(d.bac_largeur)} × {mm(d.bac_hauteur)}"),
                            ("Paroi", mm(d.paroi)), ("Tourillons", f"Ø {mm(2 * d.tourillon)}"),
                            ("Axe de bascule", f"{mm(dosage.pivot_bac(p))} du dessous")],
        "Palonnier de bascule": [("Languette", "2,8 × 15")],
        "Entonnoir du bec": [("Sortie", f"Ø {mm(2 * d.entonnoir_sortie)}"), ("Pente", f"{mm(d.entonnoir_pente)}°"),
                             ("Paroi", mm(d.paroi))],
        "Bec": [("Tube", f"Ø {mm(dosage.diametre_bec())} intérieur, pente {mm(d.bec_pente)}°"),
                ("Col", f"Ø {mm(2 * d.bec_col)} intérieur"), ("Paroi", mm(d.paroi)),
                ("Axe au centre de la sortie", mm(d.bec_portee)),
                ("Couronne", f"{d.denture_dents} dents, module {mm(d.denture_module)}")],
        "Pignon du bec": [("Denture", f"{d.denture_dents} dents, module {mm(d.denture_module)}"),
                          ("Épaisseur", mm(d.denture_epaisseur))],
        "Taquet du bec": [("Trou de vis", "Ø 4")],
        "Loquet arrière du doseur": [("Trou de vis", "Ø 4")], "Loquet gauche du doseur": [("Trou de vis", "Ø 4")],
    }


# --- Les planches -----------------------------------------------------------------------------


def _vues(les_elements: list[Element]) -> list[VuePlacee]:
    sortie = []
    for e in les_elements:
        if e.profil:
            sortie.append(VuePlacee(e))
        else:
            sortie += [VuePlacee(e, d) for d in VUES_PIECES.get(e.piece, VUES_DEFAUT)]
    return sortie


def _ensemble(c: Contexte) -> Planche:
    planche = c.planche("1-ensemble")
    m, p, b = c.modele, c.p, c.modele.boite_englobante
    # Ce qui se voit du dehors : le reste ne ferait que ralentir le calcul des lignes cachées.
    dedans = ("Réservoir", dosage.GROUPE, "Carte et batterie")
    visibles = [x for x in m.pieces if (x.groupe not in dedans or x.designation in ("Bec", "Trappe"))
                and not x.designation.startswith(("Vis", "Pions", "Aimants", "Ergots", "Anneau", "Montant", "Lest",
                                                  "Mousse", "Capteur", "Cale", "Bidon", "Bride"))]
    formes = [x.forme for x in visibles]
    zone = planche.zone()
    cases = zone.grille(1, 3, poids=[110, 157, 110])[0]
    n = 10
    for direction, case in zip((FACE, COTE, PLAN), cases):
        r = planche.placer(projeter(formes, direction), case, marges=(14, 24, 6, 8), echelle=n)
        r.cote((r.u0, r.v0), (r.u1, r.v0), -7, mm(round(r.u1 - r.u0)))
        r.cote((r.u0, r.v0), (r.u0, r.v1), -12 if direction != PLAN else -6, mm(round(r.v1 - r.v0)))
        if direction == FACE:
            dessus = p.patin_hauteur + p.socle_epaisseur
            r.chaine([0, dessus, p.cone_bas, p.corps_bas, p.facade_hauteur, p.corps_haut, r.v1], r.u0, -5, verticale=True)
        r.titre(f"Vue {VUES[direction]}", f"1:{mm(n)}" + (" ; l’avant est à gauche" if direction == COTE else
                                                      " ; l’avant est en bas" if direction == PLAN else ""), ecart=15)
    planche.notes(planche.bandeau(), [
        f"Encombrement : {mm(round(b.XLength))} mm de large, {mm(round(b.YLength))} mm de long, {mm(round(b.ZLength))} mm "
        f"de haut. Le sac se verse à {mm(p.corps_haut)} mm. Corps : Ø {mm(2 * p.corps_rayon)} mm. Six places de gamelle de "
        f"{mm(p.gamelle_diametre)} mm au plus, tous les {mm(p.gamelle_pas)}°.",
        "Planches : " + " ; ".join(f"{cle.split('-')[0]} {titre}" for cle, (titre, _) in list(PLANCHES.items())[1:]) + ".",
    ], titre="Îlot", taille=2.1)
    return planche


def _notes(c: Contexte, cle: str) -> list[str]:
    p, d = c.p, c.p.dosage
    e = enroulement(p, "Cône fixe")
    return {
        "2-socle": [
            "Plateau vu de dessous : la rainure du câble et les patins sont de ce côté. Patins (milieu, depuis le coin bas "
            "gauche de cette vue) : " + " ; ".join(f"{mm(x + p.socle_rayon)}, {mm(p.socle_arriere - y)}"
                                                    for x, y in points_patins(p)) + ".",
            "Lest : deux tôles d’acier ; à défaut de cette épaisseur, toute plaque du même poids (5 kg) convient."],
        "3-pied": ["Panneaux collés et vissés à plat joint : leurs vis ne sont pas encore dessinées. Le dos ferme le bas du "
                   "pied ; le haut reste ouvert, derrière la trappe."],
        "4-anneaux": ["Fond et anneaux vus de dessus, l’avant en bas. Couvercle vu de dessous, l’avant en haut : la place du "
                      "capteur et les trous des pions sont de ce côté. Trous de vis de l’anneau : à percer à travers la peau."],
        "5-peau": [
            "Peau, porte et cône vus du dehors, cotés au milieu de leur épaisseur. La jointure de la peau est à l’arrière. Le "
            "contreplaqué cintrable se plie le long de la grande longueur. À présenter à blanc avant de coller.",
            f"Cône : un éventail de rayons {mm(e.r_bas / e.sinus)} et {mm(e.r_haut / e.sinus)} mm, ouvert à l’arrière pour le "
            f"pied. Ergots de la porte : deux trous Ø 5 de 10 mm dans le chant du bas, à 30° de part et d’autre du milieu, "
            "face à deux trous Ø 6 dans la peau.",
            "Montants : leur section, à tailler dans un tasseau de 30 × 50 mm ; la face du bas, sur le dessin, est celle du dehors."],
        "6-reservoir": [
            f"Cuve en inox, {mm(p.reservoir_litres)} L. Tout le dedans touche les croquettes : inox alimentaire, soudures "
            "lisses. Ce plan accompagne la demande de devis ; le fabricant confirme ce qu’il peut faire."],
        "7-eau": ["Panneaux collés et vissés à plat joint : leurs vis ne sont pas encore dessinées. Mesurer le robinet du "
                  "bidon avant de couper : ses cotes sont estimées."],
        "8-chassis": [f"Platine vue de dessous : les logements des deux roues dentées ({mm(d.logement)} mm) sont de ce côté, "
                      "l’avant en haut."],
        "9-joues": ["Joues vues du dehors."],
        "10-pesee": ["Support : la traverse porte les deux berceaux et la plaque, collés debout sur elle. Contreplaqué de "
                    "bouleau conseillé : ces pièces sont minces. Palettes du doseur : découpées au cutter dans une plaque de "
                     "silicone alimentaire."],
        "11-doseur": ["Toutes en PETG approuvé contact alimentaire, de la même bobine. Le fichier STL fait foi ; ces "
                      "cotes servent à vérifier la pièce imprimée."],
        "12-bec": ["Toutes en PETG approuvé contact alimentaire, de la même bobine. Le fichier STL fait foi ; ces cotes "
                   "servent à vérifier la pièce imprimée."],
    }[cle]


def _pieces(c: Contexte, cle: str) -> Planche:
    planche = c.planche(cle)
    les_elements = c.de(cle)
    lignes = _lignes_profils(les_elements)
    cles = [(e.nom if i == 0 else "", quoi, valeur) for e in les_elements if e.famille == IMPRESSION
            for i, (quoi, valeur) in enumerate(_cotes_cles(c.p)[e.piece])]
    if cle == "6-reservoir":
        cles = _cotes_cuve(c.p)
    zone = planche.zone()
    cote = Case(zone.x1 - LARGEUR_TABLEAU, zone.y0, zone.x1, zone.y1)
    dessin = Case(zone.x0, zone.y0, cote.x0 - 2, zone.y1) if lignes or cles else zone
    for v, n, case in _ranger(_vues(les_elements), dessin):
        _poser(planche, v, n, case)
    if cles:
        planche.page.texte(cote.x0, cote.y1 - 3, "Cotes utiles", taille=2.6, gras=True)
        bas = planche.tableau(cote.x0, cote.y1 - 5, ("Pièce", "Quoi", "Cote"), cles, (36, 34, 42), taille=1.8)
        cote = Case(cote.x0, cote.y0, cote.x1, bas - 4)
    _tableau_profils(planche, lignes, cote)
    planche.notes(planche.bandeau(), _notes(c, cle) + ([NOTE_TABLEAU] if lignes else []), titre="Notes", taille=2.0)
    return planche


def _cotes_cuve(p: Parametres) -> list[tuple[str, str, str]]:
    cuve = sources.reservoir()
    return [
        (CUVE[0], "Contenance", f"{mm(p.reservoir_litres)} L"),
        ("", "Diamètre", f"Ø {mm(cuve['diametreMm'])}"),
        ("", "Hauteur", mm(p.reservoir_haut - p.reservoir_bas)),
        ("", "Sortie", f"Ø {mm(p.reservoir_sortie)} intérieur"),
        ("", "Pente de l’entonnoir", f"{mm(cuve['penteDeg'])}°"),
        ("", "Épaisseur", mm(cuve["epaisseurMm"])),
        ("", "Anses", "2, sous le bord, 76 × 22"),
        (CUVE[1], "Trou du capteur", f"Ø {mm(2 * p.vue_capteur)}, au milieu"),
        ("", "Bord tombé", "6 mm"),
        ("", "Épaisseur", mm(cuve["epaisseurMm"])),
    ]


def dessiner_planches(modele: Modele) -> dict[str, Planche]:
    c = Contexte(modele)
    return {cle: _ensemble(c) if cle == "1-ensemble" else _pieces(c, cle) for cle in PLANCHES}


def planche_de(piece: str) -> str:
    """La clé de la planche où est une pièce."""
    return next(cle for cle, (_, pieces) in PLANCHES.items() if piece in pieces)


def numero_planche(piece: str) -> str:
    """Le numéro de cette planche, tel que les pages et la notice le citent."""
    return planche_de(piece).split("-")[0]
