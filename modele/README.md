# Modèle FreeCAD

Le modèle paramétrique du distributeur, en Python, piloté par FreeCAD. Générateurs portés de [thyra](https://github.com/Argos-Domotique/thyra/tree/version/firmware-porte/modele). Rien n’a été construit ni essayé.

| Fichier | Rôle |
| --- | --- |
| `parametres.py` | **Le seul fichier de paramètres** : les cotes de l’îlot, le lest, et les hypothèses du calcul de stabilité. |
| `generer.py` | Script `freecadcmd` : régénère les livrables. |
| `distributeur/sources.py` | Relit les cotes et les masses des composants dans `composants/composants.json`, et la forme de la carte dans `docs-site/static/electronique/fabrication/fabrication.json`. Une phrase qui ne donne plus sa cote est refusée. |
| `distributeur/modele.py` | Construit l’îlot, groupe par groupe, et trouve les pièces qui se traversent (`Modele.traversees`). |
| `distributeur/piece.py` | Une pièce : forme, matière, masse (celle du vendeur, sinon volume × densité estimée). |
| `distributeur/stabilite.py` | La poussée d’un grand chien dressé, celle que l’îlot supporte dans quatre cas, et le lest nécessaire. |
| `distributeur/fiche.py` | Les chiffres que la page affiche. |
| `distributeur/export.py` | La vue 3D glTF binaire, un matériau par matière. |
| `distributeur/livrables.py` | Écrit `distributeur.glb` et `fiche.json` ; refuse si deux pièces se traversent. |
| `comparer_livrables.py` | Compare les livrables commités à une régénération (le `.glb` par ce qu’il dit du modèle, à 2 mm près). |

## Ce qui reste à dessiner

Ce premier modèle place les grands volumes. Les assemblages, les logements, l’entraînement du bec et l’axe de la bascule viennent avec les tickets suivants. Un point à régler avec le bloc de dosage : la sortie ronde du réservoir (150 mm) est plus large que l’entrée du carter (84 mm).

## Régénérer

FreeCAD 26.3, même version que la CI :

```bash
freecadcmd modele/generer.py
```

Sous macOS : `/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd modele/generer.py`.

Les livrables vont dans `docs-site/static/distributeur/` : **commite-les**. Régénère aussi après un changement de `composants/composants.json` ou de la carte. La CI (`.github/workflows/modele.yml`) relance le script et les tests, et échoue si un livrable ne correspond plus.

## Tests

Ils tournent avec le Python de FreeCAD. Une fois, créer le venv :

```bash
/Applications/FreeCAD.app/Contents/Resources/bin/python -m venv --system-site-packages modele/.venv
modele/.venv/bin/python -m pip install pytest
```

Puis `/t`, ou `cd modele && .venv/bin/python -m pytest`. `tests/conftest.py` relance la suite sous `freecadcmd`, comme la CI (`EUMAIOS_SANS_FREECADCMD=1` garde le venv).
