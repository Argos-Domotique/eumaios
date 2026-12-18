# Eumaios

**Le distributeur de croquettes automatique d’ArgOS.**

Eumaios nourrit les chiens et les chats : on remplit son réservoir à l’avance, on règle les repas de la journée, et il pèse puis sert la part de chaque gamelle. À terme, il rejoindra [ArgOS](https://github.com/Argos-Domotique/ArgOS), la plateforme domotique auto-hébergée.

Le nom vient du grec *Εὔμαιος* : Eumée est le serviteur fidèle d’Ulysse. Au chant XIV de l’*Odyssée*, quatre chiens gardent sa cour, et c’est lui qui les a nourris.

<!-- sync:avancement-feuille-de-route -->
<p align="center">
  <a href="docs/dev/feuille-de-route/feuille-de-route-dev.md"><img src="docs/img/avancement-feuille-de-route.svg" alt="Feuille de route : 30 % (3 versions livrées sur 10, 7 restantes)" width="760" /></a>
</p>
<p align="center">
  <b>Ouvrable maintenant</b><br />
  Découper les pièces soi-même <i>(Prochaine)</i>
</p>
<p align="center">
  <a href="docs/dev/feuille-de-route/feuille-de-route-dev.md"><img src="https://img.shields.io/badge/ouvrables-1-1b6b3a?style=for-the-badge" alt="1 versions ouvrables" /></a>
  <a href="docs/dev/feuille-de-route/feuille-de-route-dev.md"><img src="https://img.shields.io/badge/bloqu%C3%A9es-6-1e3a5f?style=for-the-badge" alt="6 versions bloquées" /></a>
  <a href="docs/dev/feuille-de-route/feuille-de-route-dev.md"><img src="https://img.shields.io/badge/feuille_de_route-%E2%86%92-0f2338?style=for-the-badge" alt="Toute la feuille de route" /></a>
</p>
<!-- /sync:avancement-feuille-de-route -->

## Où en est le projet

Rien n’est encore construit ni essayé. Le doseur et les composants sont choisis sur dossier : une roue à palettes souples, expliquée et chiffrée sur la page [Choix du doseur et des composants](https://argos-domotique.github.io/eumaios/docs/distributeur/choix-du-doseur). La carte électronique est dessinée : son [schéma](https://argos-domotique.github.io/eumaios/docs/distributeur/schema-electronique), ses fichiers, son devis et sa [commande pas à pas](https://argos-domotique.github.io/eumaios/docs/distributeur/cartes-electroniques) sont publiés, mais ne la commandez pas avant le banc d’essai. Le distributeur entier est dessiné : la [vue 3D](https://argos-domotique.github.io/eumaios/docs/distributeur/vue-3d) montre ses pièces, sa place et un calcul de stabilité. Les [plans](https://argos-domotique.github.io/eumaios/docs/distributeur/plans), la [liste des pièces chiffrée](https://argos-domotique.github.io/eumaios/docs/distributeur/liste-des-pieces) et la [notice de montage](https://argos-domotique.github.io/eumaios/docs/distributeur/monter-le-distributeur) sont publiés.

## Le distributeur en bref

| Élément | Choix de départ |
| --- | --- |
| Animaux | Chiens ou chats, jusqu’à 10 par module, un type de croquettes par module |
| Gamelles | Jusqu’à 6, servies l’une après l’autre par un bec pivotant |
| Réservoir | 40 L, environ 14 kg |
| Croquettes | 20 mm au plus |
| Doseur | Une roue à palettes souples, à éprouver au banc d’essai |
| Portions | Pesées, réglées en grammes pour chaque gamelle |
| Repas | 2 par jour par défaut, réglables de 1 à 6 |
| Eau | Dans le même meuble, à part des croquettes : bidon de 10 L rempli à la main |
| Énergie | Prise de courant et batterie de secours |
| Électronique | Une carte à commander assemblée chez JLCPCB |
| Réglages | Depuis un téléphone, sur le Wi-Fi de la maison, sans internet |

Les raisons de ces choix : [`docs/contexte.md`](docs/contexte.md). Le vocabulaire : [`docs/glossaire.md`](docs/glossaire.md).

**Eumaios ne remplace pas une visite.** L’eau se remplit chaque jour quand les animaux sont nombreux, et personne n’est prévenu hors de la maison tant qu’il n’est pas relié à ArgOS.

## Démarrer

La documentation se lit sur [argos-domotique.github.io/eumaios](https://argos-domotique.github.io/eumaios/).

Le dépôt suit le cycle du pack `agents/` (voir [`AGENTS.md`](AGENTS.md)) :

1. **« Augmente la feuille de route de dev »** (`/afr`) pour planifier une version.
2. **« Ouvre la version »** pour la spécifier et créer ses tickets.
3. `/implement` sur chaque ticket, puis **« Finalise la version »**.
