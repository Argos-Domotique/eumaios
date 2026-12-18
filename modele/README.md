# Modèle FreeCAD

Le modèle paramétrique du distributeur, en Python, piloté par FreeCAD. Générateurs portés de [thyra](https://github.com/Argos-Domotique/thyra/tree/version/firmware-porte/modele). Rien n’a été construit ni essayé.

| Fichier | Rôle |
| --- | --- |
| `parametres.py` | **Le seul fichier de paramètres** : les cotes de l’îlot, le lest, les choix de construction, et les hypothèses du calcul de stabilité. |
| `generer.py` | Script `freecadcmd` : régénère les livrables. |
| `distributeur/sources.py` | Relit les cotes et les masses des composants dans `composants/composants.json`, la forme de la carte dans `docs-site/static/electronique/fabrication/fabrication.json`, son seuil de tension dans `docs-site/static/electronique/carte.json` et le devis des cartes dans `commanderCartes.json`. Une phrase qui ne donne plus sa cote est refusée. |
| `distributeur/dosage.py` | Le bloc de dosage en détail : pièces, vis, positions du bec et du bac, charge du capteur, places des remplaçants. |
| `distributeur/corps.py` | Le corps, le réservoir, la carte et la batterie : anneaux, porte, trappe, couvercle et son verrou, façade. La cuve est relue dans `composants.json` (`reservoirs`). |
| `distributeur/socle.py` | Le socle, le lest, les gamelles, le bloc d’eau et le câble 18 V. Gamelle, bidon et rallonge sont relus dans `composants.json` (`socle`). |
| `distributeur/alimentation.py` | Le câble 18 V : sa portée et la tension qui reste à la carte, comparée au seuil que publie `carte.json`. |
| `distributeur/impression.py` | Les pièces imprimées : paroi, taille sur le plateau de l’imprimante, volume et prix, comparés à l’estimation de `composants.json`. |
| `distributeur/modele.py` | Construit l’îlot, groupe par groupe, et trouve les pièces qui se traversent (`Modele.traversees`). |
| `distributeur/piece.py` | Une pièce : forme, matière, masse (celle du vendeur, sinon volume × densité estimée). |
| `distributeur/stabilite.py` | La poussée d’un grand chien dressé, celle que l’îlot supporte dans quatre cas, et le lest nécessaire. |
| `distributeur/fiche.py` | Les chiffres que le site affiche. |
| `distributeur/export.py` | La vue 3D glTF binaire, un matériau par matière. |
| `distributeur/fabrication.py` | Ce qui se fabrique, élément par élément : panneaux des pièces collées, peaux déroulées, pièces imprimées. Une pièce nouvelle y est rangée, ou nommée dans `ACHETEES` ; sinon elle est refusée. |
| `distributeur/decoupe.py` | Réduit une pièce plate, ou une peau ronde, à son profil : contours, poches, perçages de chant. Les plans et les DXF partent du même. |
| `distributeur/planches.py` | Les 12 planches A3 cotées. Les vues se rangent seules. |
| `distributeur/dessin.py`, `distributeur/pdf.py` | Les vues en lignes cachées, les cotes, et l’écriture en PDF et en SVG. |
| `distributeur/fichiers.py` | Les fichiers à envoyer : DXF (R12, un calque par usinage) et STL. |
| `prix.csv`, `distributeur/prix.py` | La table de prix tenue à la main : quincaillerie, bois, filament, courant, finitions, outils, leurs livraisons. Chaque prix a sa date, son statut (relevé, devis, estimé) et son lien. Ce que `composants.json` chiffre déjà n’y est jamais. |
| `distributeur/chiffrage.py` | La liste d’achat du distributeur et celle du bloc seul : quantités du modèle, prix relus dans `composants.json`, `prix.csv` et le devis des cartes ; les pièces imprimées, à la maison, au poids de filament et au courant de l’imprimante. Une pièce sans ligne d’achat est refusée ; une ligne sans prix rend le total partiel. |
| `distributeur/catalogue.py` | Une fiche et un modèle 3D par article de quincaillerie. Un article sans fiche est refusé. |
| `distributeur/assemblage.py` | Les vis à bois qui tiennent les panneaux, non dessinées : leur place, leur longueur, leur nombre. La liste d’achat et la notice les lisent ici. |
| `distributeur/notice.py` | La notice de montage du distributeur, du bloc de dosage à la mise en place : étapes et sous-étapes, cotes lues sur le modèle, câbles, pièces, visserie et temps de séchage (`SECHAGES`, avec leur source). Une pièce ou une vis sans étape est refusée. |
| `distributeur/mesures.py` | Les cotes de pose de la notice, lues sur le modèle : une fonction par sous-étape. |
| `distributeur/notice_image.py` | L’image SVG d’une sous-étape : en orange ce qu’on pose, en gris ce qui est déjà posé. |
| `distributeur/notice_pdf.py` | La même notice en PDF A4, à imprimer. |
| `distributeur/livrables.py` | Écrit les vues 3D, `fiche.json`, les plans, `fabrication/` (DXF, STL, ZIP, `fabrication.json`), la liste d’achat (`chiffrage.json`, `pieces-*.csv`) le catalogue (`catalogue.json`, `.glb`) et la notice (`notice.json`, `notice-*.svg`, `notice-de-montage.pdf`) ; refuse si deux pièces se traversent. |
| `comparer_livrables.py` | Compare les livrables commités à une régénération : octet pour octet, sauf ce que FreeCAD ne calcule pas pareil sous macOS et sous Linux : les `.glb` (à 2 mm près), les `.stl` (taille à 0,1 mm, volume à 0,5 %) et les tracés des `.svg` et des `.pdf` (à 0,3 pixel ou point près, textes identiques). |

## Ce qui reste à dessiner

Tout est dessiné, sauf les vis à bois entre les panneaux (`assemblage.py` les place), la colle, les câbles autres que le 18 V et les leviers des microrupteurs.

À savoir pour la suite :

- **Pièces sur les axes** : l’axe du moteur du bec s’arrête 3 mm au-dessus du pignon, et rien n’est dessiné pour les relier. La fixation du palonnier et de l’entraîneur sur leurs axes manque aussi. À choisir avant le banc d’essai.
- **Collages à éprouver** : le cône fixe et la cloison de la carte ne tiennent qu’à la colle. La colle express laisse 10 minutes pour poser une couche de la peau : c’est court, une colle plus lente serait plus sûre.
- **Peinture** : le temps de séchage du pot retenu n’est pas publié. La notice donne celui d’un pot voisin et renvoie au pot.
- **Ergots de la porte** : leurs trous sont dits dans une note de la planche 5, pas dessinés ; ils ne sont pas dans les DXF.
- **Atelier de découpe** : aucun n’est confirmé pour un particulier, et aucun ne chiffre en ligne : le bois reste estimé.
- **Pièces imprimées** : chaque pièce tient sur le plateau de la Sovol SV08, 350 × 350 × 345 mm (`IMPRESSION_MAX_MM`). Le temps et le courant d’impression sont estimés (`IMPRESSION_CM3_PAR_HEURE`, `IMPRESSION_KW`).
- **Cuve** : sortie de 140 mm, hauteur de 438 mm, anses et couvercle percé sont à confirmer par le fabricant, avec le prix et une déclaration écrite.
- **Façade** : la longueur du bouton et du voyant dans le corps est estimée.
- **Cordons** : ceux de `composants.json` sont trop courts jusqu’au bouton (environ 70 cm), au capteur de niveau (environ 1,20 m) et au capteur du bidon (environ 80 cm).
- **Bidon** : le vendeur ne publie ni les cotes du robinet, ni la place de l’ouverture, ni l’épaisseur de la paroi. Elles sont estimées d’après ses photos (constantes de `socle.py`), à mesurer avant de couper la caisse. `bidon_bas` règle la hauteur de l’eau.
- **Passe-câble** : le vendeur ne dit pas si son canal est fendu. Sinon, la fiche n’y passe pas.
- **Gamelles** : rien ne les retient. Plus petites que leur place, elles se posent au bord intérieur (`distance_gamelle`).
- **Lest** : le calcul s’en passe de justesse ; les 10 kg restent, car les masses sont estimées.
- **Réservoir** : rien ne le ferme quand le doseur est retiré. Il faut le vider avant, ou dessiner une tirette.
- **Servomoteurs** : la hauteur de leurs pattes est estimée (`AXE_SERVO`, `PATTES_SERVO`), à mesurer sur la pièce.
- **Grosse vis de repli** : elle n’a pas sa place. Les 7 cm annoncés sur la page : un tube d’environ 110 mm, une goulotte de 70 mm et une trémie de 60 mm, soit 240 mm, contre 167 mm pour le carter actuel et sa trémie.
- **Palettes** : elles dépassent de 15 mm sous le carter et plient sur la tablette quand on sort le doseur.
- **Prises de vis** : les vis M3 de la carte et M4 des loquets et des taquets se vissent dans le contreplaqué, sans écrou ni insert. À éprouver, ou à remplacer.
- **Articles à choisir** : loquets, doigt à ressort, pions, entretoises, brides et lest n’ont pas de vendeur retenu ; leur prix est estimé.

## Régénérer

FreeCAD 26.3, même version que la CI :

```bash
freecadcmd modele/generer.py
```

Sous macOS : `/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd modele/generer.py`.

Les livrables vont dans `docs-site/static/distributeur/` : **commite-les**. Régénère aussi après un changement de `prix.csv`, de `composants/composants.json`, du devis des cartes (`commanderCartes.json`) ou de la carte. La CI (`.github/workflows/modele.yml`) relance le script et les tests, et échoue si un livrable ne correspond plus.

## Tests

Ils tournent avec le Python de FreeCAD. Une fois, créer le venv :

```bash
/Applications/FreeCAD.app/Contents/Resources/bin/python -m venv --system-site-packages modele/.venv
modele/.venv/bin/python -m pip install pytest
```

Puis `/t`, ou `cd modele && .venv/bin/python -m pytest`. `tests/conftest.py` relance la suite sous `freecadcmd`, comme la CI (`EUMAIOS_SANS_FREECADCMD=1` garde le venv).
