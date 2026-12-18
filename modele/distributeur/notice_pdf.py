"""La notice de montage en PDF A4 portrait, à imprimer : la même que la page « Monter le
distributeur ». Une couverture, puis une sous-étape par page : son image, ses consignes, ses
cotes, ses câbles, ses pièces et sa visserie. Porté de thyra (modele/porte/notice_pdf.py).

dessiner_svg retrace les images de distributeur.notice_image en opérateurs PDF, sans outil
externe : les mêmes traits aux mêmes coordonnées. Un élément SVG hors du sous-ensemble connu
est refusé plutôt qu’oublié. La sortie est déterministe octet pour octet.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from distributeur.notice_image import COTE_TRAIT, COULEUR, FINIE, GRIS, VISSERIE
from distributeur.pdf import A4_PORTRAIT, POINT, Document, Page, _chaine, _n, couleur_pdf, largeur_texte

SVG = "{http://www.w3.org/2000/svg}"
KAPPA = 0.5522847498  # les quatre arcs de Bézier d’un cercle

# Chasses (millièmes de corps) des caractères hors ASCII que la notice écrit,
# que distributeur.pdf compte comme une lettre ordinaire.
CHASSES_EN_PLUS = {"—": 1000, "–": 556, "×": 584, "·": 278, "’": 222, "«": 556, "»": 556,
                   "Ø": 778, "°": 400}


def largeur(texte: str, taille: float, gras: bool = False) -> float:
    """La largeur d’un texte en Helvetica (mm pour une taille en mm)."""
    ecart = sum(CHASSES_EN_PLUS[c] - 556 for c in texte if c in CHASSES_EN_PLUS)
    return largeur_texte(texte, taille, gras) + ecart * taille / 1000 * (1.06 if gras else 1.0)


# --- Les images SVG en opérateurs PDF ---------------------------------------------

DEFAUT = {"fill": "#000000", "stroke": "none", "stroke-width": "1", "stroke-linecap": "butt",
          "stroke-linejoin": "miter", "stroke-dasharray": "none", "stroke-opacity": "1",
          "font-size": "16", "font-weight": "400", "text-anchor": "start",
          "dominant-baseline": "auto"}
HERITES = tuple(DEFAUT)
SANS_DESSIN = {"title", "defs", "marker"}
ATTRIBUTS = set(HERITES) | {
    "class", "d", "points", "x", "y", "cx", "cy", "r", "rx", "width", "height", "viewBox",
    "marker-start", "marker-end", "font-family", "data-numero",
    "id", "refX", "refY", "markerWidth", "markerHeight", "orient", "xmlns"}


def rvb(couleur: str, opacite: float = 1.0) -> tuple[float, float, float]:
    """« #d9480f » → (r, v, b) entre 0 et 1, mêlé au blanc selon l’opacité."""
    c = couleur.lstrip("#")
    if len(c) == 3:
        c = "".join(x * 2 for x in c)
    if not re.fullmatch(r"[0-9a-fA-F]{6}", c):
        raise ValueError(f"couleur non prise en charge : {couleur!r}")
    return tuple(round(1 - opacite * (1 - int(c[i:i + 2], 16) / 255), 4) for i in (0, 2, 4))


def _chemins(d: str) -> list[tuple[list[tuple[float, float]], bool]]:
    """Un attribut d en sous-chemins (points, fermé) ; M, L et z seulement."""
    jetons = re.findall(r"[A-Za-z]|-?\d*\.?\d+(?:[eE]-?\d+)?", d)
    chemins: list[tuple[list, bool]] = []
    commande, nombres = None, []
    for j in jetons + ["M"]:
        if j.isalpha():
            if j not in "MLZz":
                raise ValueError(f"commande de chemin non prise en charge : {j!r}")
            if j in "Zz":
                if chemins:
                    chemins[-1] = (chemins[-1][0], True)
                continue
            commande = j
            continue
        nombres.append(float(j))
        if len(nombres) == 2:
            point = (nombres[0], nombres[1])
            nombres = []
            if commande == "M":
                chemins.append(([point], False))
                commande = "L"
            else:
                chemins[-1][0].append(point)
    return chemins


def _trace(chemins) -> str:
    morceaux = []
    for points, ferme in chemins:
        morceaux.append(f"{_n(points[0][0])} {_n(points[0][1])} m")
        morceaux += [f"{_n(x)} {_n(y)} l" for x, y in points[1:]]
        if ferme:
            morceaux.append("h")
    return " ".join(morceaux)


def _cercle(cx: float, cy: float, r: float) -> str:
    k = KAPPA * r
    return " ".join([
        f"{_n(cx + r)} {_n(cy)} m",
        f"{_n(cx + r)} {_n(cy + k)} {_n(cx + k)} {_n(cy + r)} {_n(cx)} {_n(cy + r)} c",
        f"{_n(cx - k)} {_n(cy + r)} {_n(cx - r)} {_n(cy + k)} {_n(cx - r)} {_n(cy)} c",
        f"{_n(cx - r)} {_n(cy - k)} {_n(cx - k)} {_n(cy - r)} {_n(cx)} {_n(cy - r)} c",
        f"{_n(cx + k)} {_n(cy - r)} {_n(cx + r)} {_n(cy - k)} {_n(cx + r)} {_n(cy)} c h"])


def _rectangle(x: float, y: float, l: float, h: float, r: float) -> str:
    if r <= 0:
        return f"{_n(x)} {_n(y)} {_n(l)} {_n(h)} re"
    r = min(r, l / 2, h / 2)
    k = (1 - KAPPA) * r
    x1, y1 = x + l, y + h
    return " ".join([
        f"{_n(x + r)} {_n(y)} m", f"{_n(x1 - r)} {_n(y)} l",
        f"{_n(x1 - k)} {_n(y)} {_n(x1)} {_n(y + k)} {_n(x1)} {_n(y + r)} c",
        f"{_n(x1)} {_n(y1 - r)} l",
        f"{_n(x1)} {_n(y1 - k)} {_n(x1 - k)} {_n(y1)} {_n(x1 - r)} {_n(y1)} c",
        f"{_n(x + r)} {_n(y1)} l",
        f"{_n(x + k)} {_n(y1)} {_n(x)} {_n(y1 - k)} {_n(x)} {_n(y1 - r)} c",
        f"{_n(x)} {_n(y + r)} l",
        f"{_n(x)} {_n(y + k)} {_n(x + k)} {_n(y)} {_n(x + r)} {_n(y)} c h"])


def _nom(element) -> str:
    return element.tag.removeprefix(SVG)


class _Rendu:
    """Parcourt une image de la notice et écrit ses éléments en opérateurs PDF,
    dans le repère de l’image (pixels, y vers le bas : la matrice posée par
    dessiner_svg retourne l’axe)."""

    def __init__(self, racine):
        self.ids = {e.get("id"): e for e in racine.iter() if e.get("id")}
        self.sortie: list[str] = []

    def element(self, e, style: dict) -> None:
        nom = _nom(e)
        inconnus = set(e.attrib) - ATTRIBUTS
        if inconnus:
            raise ValueError(f"attributs SVG non pris en charge sur <{nom}> : {sorted(inconnus)}")
        if nom in SANS_DESSIN:
            return
        style = {**style, **{k: v for k, v in e.attrib.items() if k in HERITES}}
        if nom in ("svg", "g"):
            for enfant in e:
                self.element(enfant, style)
        elif nom == "path":
            chemins = _chemins(e.get("d"))
            self._peindre(_trace(chemins), style)
            self._marqueurs(e, chemins, style)
        elif nom == "circle":
            self._peindre(self._forme_cercle(e), style)
        elif nom == "rect":
            self._peindre(_rectangle(float(e.get("x", 0)), float(e.get("y", 0)),
                                     float(e.get("width")), float(e.get("height")),
                                     float(e.get("rx", 0))), style)
        elif nom == "polygon":
            nombres = [float(v) for v in re.split(r"[\s,]+", e.get("points").strip())]
            points = list(zip(nombres[::2], nombres[1::2]))
            self._peindre(_trace([(points, True)]), style)
        elif nom == "text":
            self._texte(e, style)
        else:
            raise ValueError(f"élément SVG non pris en charge : <{nom}>")

    @staticmethod
    def _forme_cercle(e) -> str:
        return _cercle(float(e.get("cx", 0)), float(e.get("cy", 0)), float(e.get("r")))

    def _etat_trait(self, style: dict) -> list[str]:
        opacite = float(style["stroke-opacity"])
        etat = [couleur_pdf(rvb(style["stroke"], opacite), "RG"),
                f"{_n(float(style['stroke-width']))} w",
                f"{ {'butt': 0, 'round': 1, 'square': 2}[style['stroke-linecap']] } J",
                f"{ {'miter': 0, 'round': 1, 'bevel': 2}[style['stroke-linejoin']] } j"]
        tirets = style["stroke-dasharray"]
        if tirets != "none":
            etat.append("[" + " ".join(_n(float(t)) for t in re.split(r"[\s,]+", tirets)) + "] 0 d")
        return etat

    def _peindre(self, trace: str, style: dict) -> None:
        remplir = style["fill"] != "none"
        tracer = style["stroke"] != "none"
        if not (remplir or tracer):
            return
        etat = []
        if remplir:
            etat.append(couleur_pdf(rvb(style["fill"]), "rg"))
        if tracer:
            etat += self._etat_trait(style)
        operateur = "B" if remplir and tracer else ("f" if remplir else "S")
        self.sortie.append("q " + " ".join(etat) + f" {trace} {operateur} Q")

    def _marqueurs(self, e, chemins, style: dict) -> None:
        for attribut, debut in (("marker-start", True), ("marker-end", False)):
            reference = e.get(attribut)
            if not reference:
                continue
            marqueur = self.ids[reference.removeprefix("url(#").removesuffix(")")]
            if debut:
                points = chemins[0][0]
                ici, voisin = points[0], points[1]
                dx, dy = voisin[0] - ici[0], voisin[1] - ici[1]
                if marqueur.get("orient") == "auto-start-reverse":
                    dx, dy = -dx, -dy
            else:
                points = chemins[-1][0]
                ici, voisin = points[-1], points[-2]
                dx, dy = ici[0] - voisin[0], ici[1] - voisin[1]
            longueur = (dx * dx + dy * dy) ** 0.5
            if longueur == 0:
                continue
            c, s = dx / longueur, dy / longueur
            vue = [float(v) for v in marqueur.get("viewBox").split()]
            k = float(marqueur.get("markerWidth")) / vue[2] * float(style["stroke-width"])
            rx, ry = float(marqueur.get("refX")), float(marqueur.get("refY"))
            for forme in marqueur:
                sous = []
                for pts, ferme in _chemins(forme.get("d")):
                    places = []
                    for mx, my in pts:
                        u, v = (mx - rx) * k, (my - ry) * k
                        places.append((ici[0] + u * c - v * s, ici[1] + u * s + v * c))
                    sous.append((places, ferme))
                self._peindre(_trace(sous), {**DEFAUT, "fill": forme.get("fill", "#000000")})

    def _texte(self, e, style: dict) -> None:
        morceaux = []  # (texte, style)
        if e.text:
            morceaux.append((e.text, style))
        for enfant in e:
            if _nom(enfant) != "tspan":
                raise ValueError(f"élément SVG non pris en charge dans un texte : <{_nom(enfant)}>")
            if set(enfant.attrib) - ATTRIBUTS:
                raise ValueError(f"attributs de tspan non pris en charge : {sorted(enfant.attrib)}")
            sous = {**style, **{k: v for k, v in enfant.attrib.items() if k in HERITES}}
            if enfant.text:
                morceaux.append((enfant.text, sous))
            if enfant.tail:
                morceaux.append((enfant.tail, style))
        if not morceaux:
            return
        taille = float(style["font-size"])

        def gras(st):
            return st["font-weight"] in ("bold", "600", "700", "800", "900")

        etendue = sum(largeur(t, float(st["font-size"]), gras(st)) for t, st in morceaux)
        x = float(e.get("x", 0)) - etendue * {"start": 0, "middle": 0.5, "end": 1}[style["text-anchor"]]
        y = float(e.get("y", 0))
        if style["dominant-baseline"] == "middle":
            y += 0.3 * taille
        for texte, st in morceaux:
            t = float(st["font-size"])
            etat = []
            if st["fill"] != "none":
                etat.append(couleur_pdf(rvb(st["fill"]), "rg"))
            mode = 0
            if st["stroke"] != "none":
                etat += self._etat_trait(st)
                mode = 2 if st["fill"] != "none" else 1
            police = "F2" if gras(st) else "F1"
            self.sortie.append(
                f"q {' '.join(etat)} BT {mode} Tr /{police} {_n(t)} Tf 1 0 0 -1 {_n(x)} {_n(y)} Tm "
                + _chaine(texte).decode("latin-1") + " Tj ET Q")
            x += largeur(texte, t, gras(st))


def dessiner_svg(svg: str, x_mm: float, y_haut_mm: float, largeur_mm: float) -> tuple[bytes, float]:
    """Les opérateurs PDF qui dessinent le SVG, son coin haut gauche en (x_mm, y_haut_mm) du
    papier (origine en bas), large de largeur_mm ; et sa hauteur, en mm."""
    racine = ET.fromstring(svg)
    _, _, l_px, h_px = (float(v) for v in racine.get("viewBox").split())
    s = largeur_mm / l_px * POINT  # points par pixel
    rendu = _Rendu(racine)
    rendu.element(racine, dict(DEFAUT))
    entete = (f"{_n(s)} 0 0 {_n(-s)} {_n(x_mm * POINT)} {_n(y_haut_mm * POINT)} cm "
              f"0 0 {_n(l_px)} {_n(h_px)} re W n")
    return "\n".join([entete, *rendu.sortie]).encode("latin-1"), h_px * largeur_mm / l_px


# --- La mise en page -------------------------------------------------------------

LARGEUR_PAGE, HAUTEUR_PAGE = 210.0, 297.0  # mm, A4 portrait
MARGE = 12.0  # mm
UTILE = LARGEUR_PAGE - 2 * MARGE  # 186 mm
HAUT = HAUTEUR_PAGE - MARGE
BAS = MARGE + 8  # le pied de page en dessous
CORPS = 3.5  # mm de corps (≈ 10 pt)
INTERLIGNE = 4.8  # mm
NOIR = (0.0, 0.0, 0.0)
TEXTE_GRIS = rvb("#495057")
VIOLET = rvb(COTE_TRAIT)
AVERTISSEMENT = ("Ce montage n’a pas été essayé. Les pièces et les cotes peuvent changer après le banc d’essai : "
                 "ne commandez rien encore.")
REPERES = ("Gauche et droite se lisent toujours vues de devant, le côté du moteur du bec, même quand l’image montre "
           "l’arrière ou le dessous.")
LEGENDE = (
    (GRIS, "gris : ce qui est déjà posé"),
    (COULEUR, "orange : ce qu’on pose"),
    (VISSERIE, "bleu : la visserie, avec son repère et son nombre"),
    (COTE_TRAIT, "violet : les cotes, numérotées ; leur texte est sous l’image"),
    (FINIE, "noir : l’ensemble fini"),
)


def _mots(runs):
    """[(texte, gras)] → [(mot, gras, espace avant)]."""
    sortie = []
    for texte, gras in runs:
        for i, mot in enumerate(texte.split(" ")):
            if mot:
                sortie.append((mot, gras, i > 0 or (sortie and texte.startswith(" "))))
    return sortie


def couper(runs, limite: float, taille: float = CORPS) -> list[list[tuple[str, bool]]]:
    """Des morceaux de texte (texte, gras) en lignes d’au plus `limite` mm."""
    lignes: list[list[tuple[str, bool]]] = [[]]
    courante = 0.0
    espace = largeur(" ", taille)
    for mot, gras, _ in _mots(runs):
        l = largeur(mot, taille, gras)
        if lignes[-1] and courante + espace + l > limite:
            lignes.append([])
            courante = 0.0
        if lignes[-1]:
            lignes[-1].append((" ", False))
            courante += espace
        lignes[-1].append((mot, gras))
        courante += l
    return lignes


class Mise:
    """Les pages de la notice, remplies de haut en bas."""

    def __init__(self) -> None:
        self.pages: list[Page] = []
        self.page: Page | None = None
        self.y = HAUT
        self.suite = ""

    def nouvelle_page(self, suite: str = "") -> None:
        self.page = Page(A4_PORTRAIT)
        self.pages.append(self.page)
        self.y = HAUT
        self.suite = suite

    def place(self, hauteur: float) -> None:
        """Passe à la page suivante si `hauteur` mm ne tiennent plus."""
        if self.y - hauteur < BAS:
            self.nouvelle_page(self.suite)
            if self.suite:
                self.page.texte(MARGE, self.y - 4, f"{self.suite} (suite)", taille=3.6, gras=True,
                                couleur=TEXTE_GRIS)
                self.y -= 8

    def ligne(self, morceaux, x: float = MARGE, taille: float = CORPS,
              couleur=NOIR) -> None:
        self.place(INTERLIGNE)
        self.y -= INTERLIGNE
        fusion: list[tuple[str, bool]] = []
        for texte, gras in morceaux:  # un seul texte par suite de même graisse
            if fusion and (fusion[-1][1] == gras or texte == " "):
                fusion[-1] = (fusion[-1][0] + texte, fusion[-1][1])
            else:
                fusion.append((texte, gras))
        # Un seul objet texte : le lecteur avance d’une graisse à l’autre par
        # les vraies chasses de ses polices, sans blanc ni chevauchement.
        corps = " ".join(f"/{'F2' if gras else 'F1'} {_n(taille * POINT)} Tf "
                         + _chaine(texte).decode("latin-1") + " Tj" for texte, gras in fusion)
        self.page.brut((f"{couleur_pdf(couleur, 'rg')} BT 1 0 0 1 {_n(x * POINT)} "
                        f"{_n((self.y + 1.1) * POINT)} Tm {corps} ET").encode("latin-1"))

    def paragraphe(self, runs, x: float = MARGE, limite: float = UTILE, taille: float = CORPS,
                   couleur=NOIR, puce: str | None = None, couleur_puce=None) -> None:
        lignes = couper(runs, limite - (x - MARGE), taille)
        for i, morceaux in enumerate(lignes):
            if i == 0 and puce:  # avant la ligne : le texte du PDF se lit dans l’ordre
                self.place(INTERLIGNE)
                self.page.texte(x - 1.5, self.y - INTERLIGNE + 1.1, puce, taille=taille,
                                ancre="droite", gras=True, couleur=couleur_puce or couleur)
            self.ligne(morceaux, x, taille, couleur)

    def image(self, svg: str) -> None:
        operations, hauteur = dessiner_svg(svg, MARGE, self.y - 1, UTILE)
        self.page.brut(operations)
        self.page.trait([(MARGE, self.y - 1), (MARGE + UTILE, self.y - 1),
                         (MARGE + UTILE, self.y - 1 - hauteur), (MARGE, self.y - 1 - hauteur)],
                        epaisseur=0.2, ferme=True, gris=0.75)
        self.y -= hauteur + 3

    def numero(self, x: float, n: int, y: float) -> None:
        """Un numéro de cote cerclé de violet, comme sur l’image, sur la ligne
        dont le bas est en y."""
        centre = y + 1.1 + CORPS * 0.33
        self.page.brut(f"{couleur_pdf(VIOLET, 'RG')} 0.6 w "
                       f"{_cercle(x * POINT, centre * POINT, 1.95 * POINT)} S".encode("ascii"))
        self.page.texte(x, centre - 0.95, str(n), taille=2.6, ancre="centre", gras=True,
                        couleur=VIOLET)

    def pied(self, titre: str) -> None:
        for i, page in enumerate(self.pages, 1):
            page.trait([(MARGE, MARGE + 4), (LARGEUR_PAGE - MARGE, MARGE + 4)], epaisseur=0.2, gris=0.75)
            page.texte(MARGE, MARGE, f"Eumaios · {titre} · montage non essayé", taille=2.6, couleur=TEXTE_GRIS)
            page.texte(LARGEUR_PAGE - MARGE, MARGE, f"page {i} / {len(self.pages)}", taille=2.6,
                       ancre="droite", couleur=TEXTE_GRIS)


def _liste(mise: Mise, titre: str, lignes: list[tuple[str, str]]) -> None:
    """Un titre, puis des lignes (quantité, texte)."""
    if not lignes:
        return
    mise.y -= 2
    mise.place(INTERLIGNE * 3)
    mise.paragraphe([(titre, True)])
    for quantite, texte in lignes:
        mise.paragraphe([(texte, False)], x=MARGE + 12, puce=quantite)


def _cotes(mise: Mise, cotes: list[str]) -> None:
    if not cotes:
        return
    mise.y -= 2
    mise.place(INTERLIGNE * 3)
    mise.paragraphe([("Cotes", True)])
    for n, ligne in enumerate(cotes, 1):
        objet, _, reste = ligne.partition(" : ")
        for k, morceaux in enumerate(couper([(f"{objet} :", True), (f" {reste}", False)], UTILE - 7)):
            mise.place(INTERLIGNE)
            if k == 0:
                mise.numero(MARGE + 2.5, n, mise.y - INTERLIGNE)
            mise.ligne(morceaux, MARGE + 7)


def _sous_etape(mise: Mise, etape: dict, sous: dict, images: dict[str, str]) -> None:
    nom = f"{etape['numero']}.{sous['numero']} — {sous['titre']}"
    mise.nouvelle_page(nom)
    mise.y -= 4
    mise.page.texte(MARGE, mise.y, f"Étape {etape['numero']} : {etape['titre']}", taille=3.4, couleur=TEXTE_GRIS)
    mise.y -= 7
    mise.page.texte(MARGE, mise.y, nom, taille=5.2, gras=True, couleur=rvb(COULEUR))
    mise.y -= 3
    mise.image(images[sous["image"]])
    if etape["reprend"] and sous["numero"] == 1:
        quelles = ", ".join(str(n) for n in etape["reprend"])
        mise.paragraphe([(f"Reprend ce qui a été monté à part : étape {quelles}.", False)], couleur=TEXTE_GRIS)
    for i, consigne in enumerate(sous["consignes"], 1):
        mise.paragraphe([(consigne, False)], x=MARGE + 7, puce=f"{i}.")
    _cotes(mise, sous["cotes"])
    _liste(mise, "Câbles", [("-", c) for c in sous["cables"]])
    _liste(mise, "Pièces", [(f"{p['quantite']} ×", f"{p['designation']} ({p['section']})") for p in sous["pieces"]])
    _liste(mise, "Visserie", [(f"{q['quantite']} ×", f"{q['article']} · repère {q['reference']}")
                              for q in sous["visserie"]])
    _liste(mise, "Fournitures", [("-", f"{f['article']}, {f['usage']}" + (f". Séchage : {f['sechage']}." if f["sechage"] else ""))
                                       for f in sous["fournitures"]])


def _couverture(page: Page, contenu: dict, sommaire: list[tuple[int, str, int, str]]) -> None:
    y = HAUT - 14
    page.texte(MARGE, y, contenu["titre"], taille=10, gras=True)
    y -= 9
    page.texte(MARGE, y, "Première notice : du bloc de dosage à la mise en place", taille=5)
    y -= 11
    for texte, gras in ((AVERTISSEMENT, True), (REPERES, False)):
        for morceaux in couper([(texte, gras)], UTILE, 3.8):
            page.texte(MARGE, y, "".join(t for t, _ in morceaux), taille=3.8, gras=gras)
            y -= 5.4
        y -= 2
    y -= 4
    page.texte(MARGE, y, "Couleurs des images", taille=4, gras=True)
    y -= 6.5
    for couleur, texte in LEGENDE:
        page.brut(f"{couleur_pdf(rvb(couleur), 'RG')} 1.6 w 1 J {_n(MARGE * POINT)} "
                  f"{_n((y + 1.1) * POINT)} m {_n((MARGE + 9) * POINT)} {_n((y + 1.1) * POINT)} l S"
                  .encode("ascii"))
        page.texte(MARGE + 12, y, texte, taille=3.4)
        y -= 5.2
    y -= 5
    page.texte(MARGE, y, "Sommaire", taille=4, gras=True)
    y -= 6.5
    for numero, titre, n_page, partie in sommaire:
        if partie:
            page.texte(MARGE, y - 1, partie, taille=3.6, gras=True, couleur=rvb(COULEUR))
            y -= 6.5
        page.texte(MARGE, y, f"{numero}", taille=3.4, gras=True)
        page.texte(MARGE + 8, y, titre, taille=3.4)
        page.texte(LARGEUR_PAGE - MARGE, y, f"page {n_page}", taille=3.4, ancre="droite")
        y -= 5


def notice_pdf(contenu: dict, images: dict[str, str]) -> Document:
    """La notice (le dict de notice.notice) et ses images (nom de fichier → SVG)."""
    mise, sommaire = Mise(), []
    partie = ""
    for etape in contenu["etapes"]:
        nouvelle = etape["partie"] if etape["partie"] != partie else ""
        partie = etape["partie"]
        sommaire.append((etape["numero"], etape["titre"], len(mise.pages) + 2, nouvelle))
        for sous in etape["sous_etapes"]:
            _sous_etape(mise, etape, sous, images)
    couverture = Page(A4_PORTRAIT)
    _couverture(couverture, contenu, sommaire)
    mise.pages.insert(0, couverture)
    mise.pied(contenu["titre"])
    document = Document()
    document.pages = mise.pages
    return document
