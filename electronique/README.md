# Électronique

Le projet KiCad de la carte d’Eumaios, **généré** depuis Python. Outils portés de [thyra](https://github.com/Argos-Domotique/thyra/tree/version/firmware-porte/electronique). La carte n’a été ni commandée ni essayée.

Ne retouche pas un fichier KiCad à la main : change la source et régénère (la CI refuse un projet qui ne correspond plus à sa source).

| Fichier | Rôle |
| --- | --- |
| `carte.py` | **La seule source** : chaque composant, chaque broche et son réseau ; les broches de l’ESP32-S3 (`AFFECTATION_ESP32`), celles de l’extenseur (`AFFECTATION_EXTENSION`) et celles à éviter ; les connecteurs. |
| `catalogue.py` | L’article JLCPCB de chaque pièce, son stock daté, sa précision, sa fiche et le remplaçant de chaque puce. |
| `energie.py` | Ce que l’alimentation garantit au pire cas : tensions et courant de charge, température, coupure basse, passage sur batterie, mesures, 6 V, 5 V et 3,3 V. Calculé depuis les valeurs de `carte.py`. |
| `moteurs.py` | Ce que la carte garantit aux moteurs : limite de courant, coupure quand le doseur est retiré, signaux sous 3,3 V, tension et courant de chaque connecteur. |
| `capteurs.py` | Ce que la carte garantit aux capteurs, à l’horloge, au voyant et au bouton : tensions, signaux lus, durée de la pile, consommation en 5 V et 3,3 V. |
| `bilan.py` | Les estimations : puissance prise au bloc, autonomie, recharge. |
| `kicad.py` | Écrit le schéma (A0, une étiquette de réseau par broche) et sa bibliothèque. Deux générations donnent le même fichier. |
| `generer.py` | Écrit le projet KiCad et `docs-site/static/electronique/carte.json`, que lit la page [Schéma électronique](../docs/distributeur/schema-electronique.mdx). |
| `exporter.py` | Exporte le schéma en PDF et en SVG. `--verifier` lance l’ERC et compare aux exports commités. |

## Régénérer

```bash
python3 electronique/generer.py
python3 electronique/exporter.py
```

`exporter.py` prend `kicad-cli` s’il est installé, sinon l’image Docker `kicad/kicad` (`IMAGE_KICAD`, même version que la CI) ; `--docker` force l’image. Commite tout ce qu’ils écrivent. La CI (`.github/workflows/electronique.yml`) relance les tests et les deux scripts, et échoue si un fichier diffère ; elle garde alors les exports régénérés dans l’artefact `electronique-regeneree`.

## Tests

Python 3.11 ou plus. Une fois :

```bash
python3 -m venv electronique/.venv
electronique/.venv/bin/python -m pip install pytest
```

Puis `/t`, ou `cd electronique && .venv/bin/python -m pytest`.
