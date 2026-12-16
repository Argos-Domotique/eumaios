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
| `controles.py` | Les contrôles au multimètre de la première mise sous tension : points de mesure, valeurs attendues (calculées par `energie.py` et `moteurs.py`) et quoi faire si elles sont fausses. Lus par la page [Cartes électroniques](../docs/distributeur/cartes-electroniques.mdx#avant-de-brancher-la-batterie). |
| `implantation.py` | La place de chaque pièce, ses hauteurs, les trous de vis, les plans de cuivre et les textes imprimés. |
| `courants.py` | Le courant de chaque piste de puissance et la largeur qu’il demande (IPC-2221, 20 °C). |
| `dissipation.py` | La température de chaque pièce de puissance, au pire cas. |
| `router.py` | Trace les pistes. **Se lance à la main**, jamais en CI. |
| `eumaios.pistes.json` | Les pistes tracées par `router.py`. |
| `trace_puissance.py` | Relit ces pistes : chaque courant a-t-il une piste assez large ? |
| `pcb.py` | Écrit le circuit imprimé depuis l’implantation et les pistes. |
| `fabrication.py` | Écrit les fichiers du fabricant. `--verifier` lance le DRC et compare aux fichiers commités. |
| `empreintes.pretty/` | Les empreintes : celles de KiCad 10.0.8, et quatre dessinées d’après le catalogue du fabricant (`L_FXL0630`, `L_PSPMAA1040H`, `Support_CR2032_XDCR-2032-603`, `Prise_DC-005-5A-2.0`). |
| `kicad.py` | Écrit le schéma (A0, une étiquette de réseau par broche) et sa bibliothèque. Deux générations donnent le même fichier. |
| `generer.py` | Écrit le projet KiCad (schéma et circuit), `docs-site/static/electronique/carte.json`, que lit la page [Schéma électronique](../docs/distributeur/schema-electronique.mdx), et les listes de `fabrication/`, que lit la page [Cartes électroniques](../docs/distributeur/cartes-electroniques.mdx). |
| `exporter.py` | Exporte le schéma en PDF et en SVG. `--verifier` lance l’ERC et compare aux exports commités. |

## Régénérer

```bash
python3 electronique/generer.py
python3 electronique/exporter.py
python3 electronique/fabrication.py
```

`exporter.py` et `fabrication.py` prennent `kicad-cli` s’il est installé, sinon l’image Docker `kicad/kicad` (`IMAGE_KICAD`, même version que la CI) ; `--docker` force l’image. Commite tout ce qu’ils écrivent. La CI (`.github/workflows/electronique.yml`) relance les tests et les trois scripts, et échoue si un fichier diffère ; elle garde alors les exports régénérés dans l’artefact `electronique-regeneree`.

## Quand une liste du fabricant change

La page du site dit que JLCPCB reconnaît chaque pièce et la pose dans le bon sens. C’est vrai des deux listes contrôlées sur son site, dont l’empreinte est dans `docs-site/src/components/commanderCartes.json` (`listes_controlees`). Si `test_commande.py` signale une liste différente :

1. dépose les fichiers sur [la page du devis](https://cart.jlcpcb.com/quote), en suivant le guide de la page « Cartes électroniques » ;
2. vérifie que **toutes les cases « Select » sont cochées** : le compteur « confirmed » ne suffit pas ;
3. contrôle le sens des pièces dans l’aperçu ;
4. mets à jour l’empreinte, le devis (`releve`) et les captures qui montrent la carte, sans numéro de commande ni adresse.

Il faut un compte JLCPCB connecté. Ne paie rien.

## Refaire les pistes

Quand une pièce ou une connexion change, ou si un test dit qu’une piste est trop étroite. Compte une dizaine de minutes.

```bash
electronique/.venv/bin/python -m pip install numpy numba   # une fois
electronique/.venv/bin/python electronique/router.py
```

Puis régénère comme ci-dessus. Si le routeur finit par « conflits restants », écarte les pièces concernées dans `implantation.py`.

## Tests

Python 3.11 ou plus. Une fois :

```bash
python3 -m venv electronique/.venv
electronique/.venv/bin/python -m pip install pytest
```

Puis `/t`, ou `cd electronique && .venv/bin/python -m pytest`.
