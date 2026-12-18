# Contexte du projet

**À lire en premier par tout agent qui travaille dans ce dépôt.** Pourquoi le projet existe, ce qui est décidé et pourquoi, ce qui reste ouvert.

**Tenir ce fichier à jour.** Une décision qui change un choix ci-dessous met ce fichier à jour dans le même commit. Une décision remplacée reste citée avec ce qui l’a remplacée.

**Dépôt public.** Ne jamais écrire ici une donnée qui localise la maison ou identifie son propriétaire.

## Pourquoi ce projet

Nourrir des chiens et des chats demande une présence à chaque repas. Eumaios garde une réserve de croquettes remplie à l’avance et sert les repas prévus chaque jour.

## Décidé le 15 décembre 2026 (grilling)

- **Le nom Eumaios** : Eumée, le serviteur d’Ulysse, a nourri les quatre chiens qui gardent sa cour (*Odyssée*, chant XIV).
- **Un modèle unique pour chiens et chats**, jusqu’à 10 animaux par module. Le propriétaire choisit combien de modules il construit ; le développement n’en dépend pas.
- **Un type de croquettes par module.** Les chats ont besoin d’un aliment pour chat, riche en taurine : le site le dit.
- **Jusqu’à 6 gamelles, une seule pesée et un bec pivotant** ([ADR 0001](adr/0001-une-seule-pesee-et-un-bec-pivotant.md)). Précision visée : environ 5 g, à vérifier.
- **Pas de gamelle réservée à un animal** : la lecture de puce est dans « Plus tard ».
- **À l’intérieur, au sec.**
- **Réservoir de 40 L**, environ 14 kg. Objectif : au moins 7 jours pour 6 chats et 4 chiens ; moins pour 10 grands chiens (tableau plus bas). À ne pas remplir pour plus de 2 à 3 semaines, pour garder les croquettes fraîches.
- **Deux repas par jour par défaut, réglables de 1 à 6**, en grammes par gamelle et par repas, avec un maximum par gamelle et par jour, réglable.
- **L’eau** ~~dans un bloc séparé~~ dans un compartiment séparé du même meuble depuis `plans-distributeur` (ci-dessous), pour garder croquettes et électronique au sec : bidon amovible de 10 L, remplissage par gravité sans moteur ni courant, capteur de niveau bas.
- **Prise de courant et batterie de secours** : une coupure ne fait sauter aucun repas.
- **Blocage** : le doseur recule, réessaie 3 fois, s’arrête, allume un voyant et le signale sur la page. **Repas manqué** : servi s’il a moins de 2 heures de retard, sinon sauté. Jamais de double portion.
- **Wi-Fi de la maison** : le module rejoint un réseau existant et n’en crée jamais. Le nom et le mot de passe du réseau se donnent par USB, depuis une page du site, comme l’installation du programme de thyra. Les repas continuent sans Wi-Fi.
- **Page de réglages sans code par défaut** ; un code facultatif limite les changements. Un bouton sur l’appareil sert un repas à la main.
- **Pièces** : ~~le doseur imprimé en 3D par un service ; le reste du commerce~~, remplacé par `choix-doseur` (ci-dessous) : le bac de la pesée et le bec sont imprimés aussi, dans une matière adaptée au contact alimentaire. ~~Toujours par un service. Le propriétaire n’a pas à imprimer lui-même~~ : imprimées à la maison depuis `plans-distributeur`, le devis du service étant trop cher (ci-dessous).
- **Électronique** : un ESP32-S3, sur une **carte commandée assemblée chez JLCPCB, prévue dès le départ**. Le banc d’essai se fait donc avec la vraie carte. Pour éviter d’en recommander une si l’essai change un moteur ou un capteur : tout sur connecteurs, des sorties de réserve et de la marge de puissance. ~~Modules du commerce câblés à la main d’abord~~ : écarté par le propriétaire.
- **Même structure que [thyra](https://github.com/Argos-Domotique/thyra) pour tout** : le site, le montage, la commande des cartes JLCPCB et le rangement du dépôt (ci-dessous).

## Décidé le 15 décembre 2026 (grilling de `choix-doseur`)

Spec : [`docs/specs/choix-doseur.md`](specs/choix-doseur.md). Sources : `docs/dev/recherches/`.

- **Priorités** : ne pas se bloquer, ne jamais servir trop, se nettoyer, être précis, coûter peu, être silencieux.
- **Doseur : une roue à palettes souples**, la grosse vis en repli ([ADR 0002](adr/0002-une-roue-a-palettes-souples.md)). Choisi sur dossier, à éprouver au `banc-essai`.
- **Croquettes jusqu’à 20 mm.**
- **Pesée basculante, 250 g au plus par versement** ; ± 5 g par portion, l’écart étant reporté sur le repas suivant. Cela précise l’[ADR 0001](adr/0001-une-seule-pesee-et-un-bec-pivotant.md) : une portion de plus de 250 g demande plusieurs versements avant de passer à la gamelle suivante.
- ~~**Gamelles en arc de cercle devant le module**, dos au mur~~, remplacé par l’îlot de `plans-distributeur` (ci-dessous). Le bec reste mû par un servomoteur.
- **Bloc secteur hors du module**, 18 V et 60 W (calcul sur la page « Choix du doseur et des composants ») : jamais de 230 V à l’intérieur. **Batterie au plomb 12 V 7 Ah** rechargée par la carte, pour au moins 24 heures. ~~Piles à changer~~ : écartées, la recharge doit être automatique.
- **Matières au contact des croquettes** : ~~PA12 alimentaire de Sculpteo (repli Oceanz)~~ PETG Premium de Fillamentum (repli Nanovia), imprimé à la maison sur une Sovol SV08, pour la roue, son carter, le bac de la pesée et le bec, depuis `plans-distributeur` : le devis de Sculpteo (1 524,05 € TTC, 18 décembre 2026) était trop cher. Silicone de Persicaner pour les palettes. Aucune impression ni commande avant d’avoir reçu leurs déclarations.
- **Budget** : un repère de 350 € pour le doseur, la pesée, le bec, les moteurs, les capteurs et la batterie. Ce n’est pas le coût du distributeur entier. ~~Le total estimé le dépasse : 478 à 971 €, surtout à cause des pièces imprimées~~ : avec les pièces imprimées à la maison, il tient dessous, 282 à 305 € (`composants.json`, 18 décembre 2026).

## Décidé le 15 décembre 2026 (grilling de `carte-electronique`)

Spec : [`docs/specs/carte-electronique.md`](specs/carte-electronique.md).

- **Une seule carte, commandée assemblée** ([ADR 0003](adr/0003-une-seule-carte-assemblee.md)) : ni circuit nu ni câblage à la main, contrairement à thyra. 120 × 100 mm au plus, avec un ESP32-S3 DevKitC-1 enfiché. Repère de 150 € pour deux cartes livrées ; le devis du 16 décembre 2026 le dépasse : 273,50 €, dont 98 € hors taxes pour charger les composants peu courants.
- **Rien à souder ni à sertir** : prise d’origine de chaque composant, ou bornier à vis. Tous les replis de `choix-doseur` se branchent, et des sorties de réserve restent libres.
- **La puce HX711 est sur la carte** ; le module livré avec le capteur de poids ne sert pas. Repli : un convertisseur externe sur son connecteur (Grove HX711), à la place de la puce ADS1232.
- **Horloge** : un DS3231 et sa pile CR2032 ; environ une minute d’écart par an. **Voyant** à anode commune.
- **Contact « doseur en place »** : ouvert, il coupe tous les moteurs par le circuit, sans passer par le programme.
- **Batterie** : charge à 13,6 V par défaut ; un cavalier passe à 14,4 V, pour la LiFePO4 seulement. Coupée à 11,3 V, rebranchée vers 12,9 V au retour du secteur.
- **Secteur ou batterie : deux diodes**, sans commande. Le module prend son énergie avant le chargeur (BQ24650), qui ne mesure donc que la batterie. Calculs et tests : [`electronique/`](../electronique/README.md).
- **Moteur du doseur** : 2 A réglés par le programme, 3 A au plus par le circuit (DRV8701P ; le DRV8874, plus simple, n’avait que 498 pièces en stock). Au freinage, le courant tourne dans le pont sans passer par la résistance de mesure : ni mesuré ni limité, donc le programme devra ralentir avant de freiner.
- **Commandes lentes sur un extenseur I2C** (TCA9535) : l’ESP32-S3 n’a pas assez de broches. ~~Il en reste 4 libres et 7 sur l’extenseur, pour les capteurs~~ : les capteurs les ont toutes prises. La prise I2C de réserve accepte un second extenseur.
- **Circuit dessiné** : 120 × 100 mm, deux couches, composants d’un seul côté, connecteurs sur les bords, USB à gauche. Pistes tracées par `electronique/router.py`, lancé à la main. La diode D6 interdit de laisser le moteur à 3 A sur une batterie presque vide : le programme garde 2 A et devra couper un moteur bloqué (`dissipation.py`).
- **Achats en plus de la carte** : DevKitC-1, câbles, sonde, voyant et bouton, avec un total à part (`achatsCarte` dans `composants/composants.json`). DevKitC-1 en version « R8 », jamais « R16V » : GPIO47, dont la carte se sert, y passe à 1,8 V.
- **Chez JLCPCB** : assemblage « Economic » et finition « HASL(with lead) », sans laquelle le site impose l’assemblage « Standard », plus cher. Un article réservé à « Standard » est donc à éviter. Fichiers déposés et aperçu contrôlé le 16 décembre 2026, sans commander.
- **Première mise sous tension** : des contrôles au multimètre (`electronique/controles.py`), sur des bornes déjà nommées, donc sans toucher au circuit contrôlé chez JLCPCB. Sans batterie, la sortie du chargeur saute sans cesse : une résistance la remplace. Une alimentation réglable sert à vérifier la coupure basse.
- **Rien n’est acheté dans cette version** : la carte est achetée et essayée au `banc-essai`.

## Décidé le 16 décembre 2026 (grilling de `plans-distributeur`)

Spec : [`docs/specs/plans-distributeur.md`](specs/plans-distributeur.md). Les cotes viennent d’esquisses ; le modèle les fixera.

- **Un îlot posé au sol, sans fixation** ([ADR 0004](adr/0004-un-ilot-pose-au-sol.md)) : environ 90 cm de large, 1,37 m de long, 1,32 m de haut. Un lest caché de 10 à 15 kg si le calcul de stabilité le demande.
- **Six places identiques**, au sol, pour des gamelles de 24 cm au plus, autour du bec sur environ 260°. ~~Gamelles surélevées pour les grands chiens~~ : écartées, les études se contredisent et le sol est jugé plus prudent.
- **Corps rond blanc cassé, socle et couvercle en bois clair** : contreplaqué cintrable sur des anneaux découpés sur commande. Le propriétaire colle, visse, ponce et peint.
- **Réservoir rempli par le haut, retiré vide**, sans fenêtre. ~~Plastique alimentaire~~ : aucune cuve en plastique n’a à la fois l’entonnoir et une déclaration européenne. **Inox** retenu : trémie ITRMG 50 de Fût INOX, Ø 400 mm, à faire adapter (sortie de 140 mm, 40 L). Repli : la cuve de 50 L de Polsinelli, recoupée.
- **Bec caché par un cône fixe**, sauf le bout. **Porte arrière** pour sortir doseur, pesée et bec sans outil ; carte et batterie dans un compartiment fermé.
- **Eau dans le meuble**, à l’arrière du socle, dans son propre compartiment.
- **Câble 18 V** au ras du sol, à l’arrière, avec rallonge et passe-câble : jusqu’à 2 m de la prise. Position conseillée : l’arrière à environ 80 cm d’un mur.
- **Bloc de dosage** monté et essayé seul au `banc-essai`, avant d’acheter le reste.
- **Modèle** ([`modele/`](../modele/README.md)) : 0,90 × 1,37 × 1,32 m, sac versé à 1,29 m, environ 65 kg à vide. **Lest de 10 kg** sous le bidon d’eau, gardé car les poids sont estimés : sans lui, un chien de 40 kg dressé contre l’îlot vide ne le renverserait pas, avec tout juste 20 % de marge. Poussée supposée, aucune mesure publiée trouvée ; au-delà d’environ 59 kg de chien, l’îlot vide peut basculer.
- **Bloc de dosage dessiné** (`modele/distributeur/dosage.py`) : la trémie du carter, sous une sortie de réservoir de 140 mm, ajoute 35 mm à la hauteur. Un bac en U, plus petit que la boîte estimée (90 × 95 mm), bascule vers l’avant. Le bec tourne par deux engrenages égaux, car le moteur ne peut pas être sur l’axe où tombent les croquettes. **La grosse vis de repli n’y tient pas**, contrairement à ce qu’espérait l’[ADR 0002](adr/0002-une-roue-a-palettes-souples.md) : nouveau carter et environ 7 cm de plus. Une poche pleine pèse environ 53 g, plus que les 20 à 30 g supposés : finir une portion à 5 g près est à éprouver au `banc-essai`.
- **Corps dessiné** (`modele/distributeur/corps.py`) : quatre anneaux, vissés par l’arrière seulement. Couvercle à pions tournants, bloqué par un verrou à ressort à l’arrière. Porte et trappe à loquet. Les cordons listés sont trop courts jusqu’au bouton et au capteur de niveau.
- **Socle, eau et câble dessinés** (`modele/distributeur/socle.py`). **Bidon couché** de Profichemie, 10 L : un jerrican de camping, debout, aurait bouché la trappe de la carte. Son robinet à deux conduits trempe dans la gamelle et s’arrête seul ; c’est à éprouver au `banc-essai`, et ses cotes sont estimées sur photos. On pousse le bidon de 3 cm pour libérer la gamelle d’eau. Une fuite ressort à l’arrière. Les gamelles de 21 cm se posent au bord intérieur de leur place, sinon le bec verse à côté.
- **Rallonge 18 V de 2 m, 0,6 mm²** : 16,98 V au pire à la carte, pour 16,73 V, le seuil où le chargeur réduit son courant. Une rallonge de 3 m en 0,43 mm² passait dessous. Calcul : `modele/distributeur/alimentation.py`.
- **Contact « doseur en place »** : un second microrupteur MS12R, compté dans la liste chiffrée.
- **Repère de 1 200 € pour le distributeur complet**, cartes comprises, sans plafond strict. Devis faits avec le propriétaire, sans commander.

## La structure, reprise de thyra

Porter les composants de thyra (branche de développement la plus récente) au lieu de les réinterpréter, et comparer les deux pages en captures avant de dire que c’est fait.

| Page du site | Comme dans thyra | Remplie par |
| --- | --- | --- |
| Vue 3D, Plans, Liste des pièces chiffrée, Catalogue de quincaillerie | `Vue3D`, `ApercusPlans`, `TableauPieces`, `CatalogueQuincaillerie` | `plans-distributeur` |
| Schéma électronique | modules, bornier, consommation | `carte-electronique` |
| Cartes électroniques | fichiers à envoyer, devis, commande JLCPCB pas à pas en images (`CommanderPasAPas`) | `carte-electronique` |
| Monter le distributeur | étapes et sous-étapes, une image chacune, cotes numérotées, cartes Pièces et Visserie, notice PDF (`NoticeMontage`) | `plans-distributeur`, puis `guide-montage` |
| Installer et régler le programme | installation et réglages par USB depuis le site (`InstallerProgramme`) | `programme-autonome` |
| Utiliser le distributeur | mise en route, bouton, voyant, défauts | `programme-autonome`, puis `page-reglages` |
| Contrat d’API | contrat unique dont les tableaux sont générés | `page-reglages` |

Dossiers du dépôt, créés par la première version qui en a besoin : `modele/` (FreeCAD piloté par Python, un seul fichier de paramètres), `electronique/` (KiCad et fichiers de fabrication), `programme/`, `api/`. `composants/` existe déjà : la liste des composants achetés, décrite une seule fois et relue par la carte et les plans. Les livrables générés vont sous `docs-site/static/` et la CI les vérifie.

## Les quantités, en chiffres

Repères : 60 g par jour pour un chat de 4 kg, 250 à 340 g pour un chien de 20 à 30 kg, environ 350 g de croquettes par litre (à mesurer), 50 à 70 ml d’eau par kg et par jour.

| Animaux | Croquettes par jour | 7 jours | Autonomie avec 40 L |
| --- | --- | --- | --- |
| 6 chats | 0,4 kg | 7 L | 39 jours : ne pas remplir en entier |
| 4 chiens de 20 à 30 kg | 1 à 1,4 kg | 20 à 27 L | 10 à 14 jours |
| Les 10 ensemble | 1,4 à 1,7 kg | 27 à 34 L | 8 à 10 jours |
| 10 chiens de 30 kg | 3,4 kg | 68 L | 4 jours |

Ces 10 animaux ensemble boivent environ 6 à 8 L par jour : le bidon de 10 L se remplit chaque jour.

## Ouvert à ce jour

- **La preuve du doseur** : aucune source ne montre une roue à palettes souples avec des croquettes de 20 mm (`banc-essai`).
- **Des croquettes de tailles différentes**, du chat au grand chien, dans un même doseur (`banc-essai`).
- **Le contact de plusieurs jours avec le PETG imprimé** : la déclaration d’un filament ne couvre pas la pièce imprimée, dont les stries entre couches retiennent la graisse. À demander à Fillamentum avant d’imprimer ; la demande est prête sur la page « Choix du doseur et des composants ».
- **La stabilité de l’îlot sans fixation** : calculée sur les pièces dessinées, mais avec des poids estimés : à éprouver au `banc-essai`. Glissement non étudié.
- **Le réservoir** : le prix de la cuve en inox, son adaptation et sa déclaration écrite sont à demander au fabricant (`plans-distributeur`).
- **La preuve de la carte** : jamais commandée ni essayée, comme celles de thyra (`banc-essai`).
- **Le poids réel des chiens et la densité des croquettes** : ils changent l’autonomie, pas la conception.

## L’écosystème ArgOS

Organisation GitHub **Argos-Domotique**, un dépôt par appareil : [ArgOS](https://github.com/Argos-Domotique/ArgOS) (la plateforme), [alektor](https://github.com/Argos-Domotique/alektor) (le poulailler), [thyra](https://github.com/Argos-Domotique/thyra) (la porte), [automedon](https://github.com/Argos-Domotique/automedon) (la mangeoire à foin). Un appareil est **autonome** ; ArgOS le supervise et modifie ses réglages.

Méthode : le pack `agents/`. Pas de SonarQube ni de suivi d’avancement HTML ; documentation Docusaurus sur GitHub Pages.
