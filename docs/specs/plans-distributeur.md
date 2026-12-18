# Plans du distributeur

Nom : plans-distributeur

Type : documentation (pas de Release)

## Problem Statement

Le propriétaire connaît le doseur, les composants et la carte, mais il n’arrive pas à se représenter le distributeur. Il ne sait ni quelle place il prendra, ni à quoi il ressemblera, ni ce qu’il coûtera en entier, ni comment il se construira. Il veut un meuble fini et élégant, pas un assemblage vissé au mur. Sans pièces dessinées, le banc d’essai ne peut pas commencer.

## Solution

Le distributeur est un îlot posé au sol : un corps rond blanc cassé sur un socle en bois clair, six gamelles autour d’un bec qui tourne, l’eau dans son propre compartiment à l’arrière.

Le site le montre avant sa construction, dans la même forme que thyra : une vue 3D à tourner, des plans cotés, la liste des pièces chiffrée, le catalogue de quincaillerie et une première notice de montage, une image par étape, avec son PDF. Tout sort d’un seul modèle. Rien n’est acheté dans cette version : le distributeur n’a été ni construit ni essayé, et le site le dit.

## User Stories

1. En tant que propriétaire, je veux tourner le distributeur en 3D, afin de comprendre sa forme avant de le construire.
2. En tant que propriétaire, je veux masquer le corps, le réservoir ou un autre groupe, afin de voir ce qu’il y a dedans.
3. En tant que propriétaire, je veux connaître la largeur, la longueur, la hauteur et le poids du meuble, afin de savoir où le poser.
4. En tant que propriétaire, je veux un meuble fini, sans vis visible devant, afin de le garder dans une pièce à vivre.
5. En tant que propriétaire, je veux le poser sans le fixer au mur, afin de choisir librement sa place.
6. En tant que propriétaire, je veux savoir quelle poussée le meuble supporte, réservoir plein ou vide, afin de ne pas craindre qu’un chien le renverse.
7. En tant que propriétaire, je veux un lest caché si le calcul le demande, afin que le meuble reste stable sans fixation.
8. En tant que propriétaire, je veux six places identiques pour des gamelles de 24 cm au plus, afin de mélanger petites et grandes gamelles.
9. En tant que propriétaire, je veux les gamelles posées au sol, sur le socle, afin de ne pas surélever le repas des grands chiens.
10. En tant que propriétaire, je veux que chaque gamelle se retire seule, afin de la laver.
11. En tant que propriétaire, je veux verser le sac par le haut, afin de ne pas soulever un réservoir plein.
12. En tant que propriétaire, je veux retirer le réservoir vide, afin de le laver en entier.
13. En tant que propriétaire, je veux un couvercle qu’un animal n’ouvre pas, afin qu’il ne se serve pas seul.
14. En tant que propriétaire, je veux un réservoir dont la garantie alimentaire est écrite, afin de ne pas me fier au mot « alimentaire ».
15. En tant que propriétaire, je veux ouvrir une porte à l’arrière et sortir le doseur, la pesée et le bec sans outil, afin de les laver chaque mois.
16. En tant que propriétaire, je veux que seul le bout du bec dépasse, afin qu’un chien ne le morde pas et ne le torde pas.
17. En tant que propriétaire, je veux remplacer le bec seul, afin de réparer sans tout démonter.
18. En tant que propriétaire, je veux l’eau dans le même meuble, afin d’avoir un ensemble fini.
19. En tant que propriétaire, je veux retirer le bidon d’eau sans ouvrir le reste, afin de le remplir chaque jour.
20. En tant que propriétaire, je veux qu’une fuite d’eau n’atteigne ni les croquettes ni l’électronique, afin de ne rien abîmer.
21. En tant que propriétaire, je veux garder le 230 V près de la prise, afin qu’aucun animal ne l’atteigne au meuble.
22. En tant que propriétaire, je veux poser le meuble jusqu’à 2 m de la prise, avec un câble protégé au sol, afin qu’on ne trébuche pas et qu’un animal ne le morde pas.
23. En tant que propriétaire, je veux une carte et une batterie dans un compartiment fermé, que j’atteins par l’arrière, afin de les remplacer.
24. En tant que propriétaire, je veux le voyant et le bouton en façade, afin de voir l’état et de servir un repas sans ouvrir le meuble.
25. En tant que propriétaire, je veux faire découper le bois à partir de fichiers prêts, afin de n’avoir qu’à coller, visser, poncer et peindre.
26. En tant que propriétaire, je veux des plans cotés à imprimer, afin de vérifier et percer chaque pièce.
27. En tant que propriétaire, je veux la liste complète de ce qui s’achète, avec vendeur, prix et date, afin de connaître la dépense avant de commencer.
28. En tant que propriétaire, je veux distinguer un prix relevé, un devis et une estimation, afin de savoir à quoi me fier.
29. En tant que propriétaire, je veux voir le total à côté du repère de 1 200 €, afin de décider en connaissance de cause.
30. En tant que propriétaire, je veux les outils nécessaires à part, afin de ne pas payer ceux que j’ai déjà.
31. En tant que propriétaire, je veux une fiche par vis, écrou ou aimant, avec ses cotes et son image, afin de ne pas me tromper en l’achetant.
32. En tant que propriétaire, je veux une image par étape de montage, avec les pièces et la visserie utiles, afin de construire sans deviner.
33. En tant que propriétaire, je veux imprimer la notice, afin de la suivre dans l’atelier.
34. En tant que propriétaire, je veux lire les pages sur mon téléphone, afin de les consulter en magasin.
35. En tant que propriétaire, je veux savoir que rien n’a été construit ni essayé, afin de ne pas acheter trop tôt.
36. En tant que responsable du banc d’essai, je veux monter le doseur, la pesée et le bec seuls, afin de les essayer avant d’acheter le reste.
37. En tant que responsable du banc d’essai, je veux la liste et le prix de ce bloc seul, afin de n’acheter que lui.
38. En tant que responsable du banc d’essai, je veux que la grosse vis de repli et les composants de remplacement trouvent leur place, afin de ne pas refaire le meuble si un essai échoue.
39. En tant que contributeur, je veux changer une cote à un seul endroit et tout régénérer, afin que la vue 3D, les plans, la liste et la notice restent d’accord.
40. En tant que contributeur, je veux que la CI refuse deux pièces qui se traversent ou un livrable périmé, afin de ne pas publier un plan faux.

## Implementation Decisions

**Forme.** Un îlot posé au sol, sans fixation ([ADR 0004](https://github.com/Argos-Domotique/eumaios/blob/version/plans-distributeur/docs/adr/0004-un-ilot-pose-au-sol.md)). Environ 90 cm de large, 1,32 m de long et 1,27 m de haut : des cotes d’esquisse, que le modèle fixera. Un seul modèle, sans variante.

**Gamelles.** Six places identiques sur le socle, pour des gamelles du commerce de 24 cm de diamètre au plus, réparties autour de l’axe du bec sur environ 260°. Le servomoteur choisi en permet 270 ; l’esquisse place les gamelles tous les 52°, à environ 30 cm de l’axe. Le secteur libre, à l’arrière, reçoit le pied.

**Corps et style.** Un cylindre en contreplaqué cintrable collé et vissé sur des anneaux, peint en blanc cassé lessivable ; socle et couvercle en bois clair verni ; aucune vis visible devant. Anneaux et socle découpés sur commande à partir de nos fichiers. Le propriétaire colle, visse, ponce et peint. Les croquettes ne touchent jamais le bois.

**Bec.** Un cône fixe le cache presque en entier ; seul le bout dépasse. Il se retire sans outil et se remplace seul.

**Réservoir.** 40 L, rond, finissant en entonnoir, sans fenêtre ; rempli par le haut, retiré vide par le haut. La sortie et la pente suivent la recherche de `choix-doseur` (140 à 180 mm ; plus de 58°). Plastique alimentaire du commerce si sa déclaration de conformité et sa forme conviennent, inox sinon ; les deux sont comparés, prix à l’appui, avant de dessiner. Le capteur de niveau y garde sa place.

**Accès.** Une porte arrière tenue par des aimants et un loquet. Le doseur, la pesée et le bec sortent sans outil ; le contact « doseur en place » est dessiné. Carte et batterie ont un compartiment fermé, loin des croquettes et de l’eau. La prise USB de la carte reste accessible porte ouverte. Voyant et bouton en façade, en hauteur.

**Eau.** Un bidon amovible de 10 L et une gamelle du commerce, dans un compartiment séparé à l’arrière du socle, remplissage par gravité, capteur de niveau contre la paroi. Une paroi et la hauteur protègent l’électronique et les croquettes d’une fuite.

**Alimentation.** Le câble 18 V sort au ras du sol, à l’arrière. Position conseillée : l’arrière vers un mur, à environ 80 cm, pour laisser boire. Jusqu’à 2 m de la prise : une rallonge 18 V et un passe-câble plat rejoignent la liste. Le bloc et le 230 V restent près de la prise. La chute de tension de la rallonge est vérifiée contre l’entrée minimale de la carte.

**Stabilité.** Calculée réservoir plein et vide, bidon plein et vide, pour un grand chien dressé contre le meuble. Le cas retenu et le résultat sont publiés. Un lest caché de 10 à 15 kg au plus, posé en dernier, comble l’écart si nécessaire ; si cela ne suffit pas, la forme est revue avec le propriétaire.

**Bloc de dosage.** Le doseur, la pesée et le bec, avec leurs moteurs et capteurs, forment un bloc qui se monte et s’essaie seul, puis entre tel quel dans le corps. Sa liste d’achat a son propre total. La grosse vis de repli et les remplaçants de `choix-doseur` y trouvent leur place, ou la page dit ce qui change. Les pièces imprimées sont allégées au dessin : ce sont elles qui pèsent le plus dans le prix.

**Source unique.** Les générateurs FreeCAD de thyra sont portés : un seul fichier de paramètres, d’où sortent la vue 3D, les plans, la liste chiffrée, le catalogue, la notice et les fichiers à envoyer aux fabricants. Les composants achetés et la forme de la carte sont relus depuis leurs sources existantes, jamais recopiés.

**Pages.** Les composants de page de thyra sont portés, puis comparés en captures : Vue 3D, Plans, Liste des pièces chiffrée, Catalogue de quincaillerie, Monter le distributeur. Aucun choix de préréglage : il n’y a qu’un modèle.

**Prix.** Chaque prix est daté et marqué relevé, devis ou estimé ; une ligne sans prix est signalée, jamais comptée à zéro. Repère de 1 200 € pour le distributeur complet, cartes comprises, sans plafond strict. Les devis des pièces imprimées et du bois découpé se font avec le propriétaire, dans son navigateur, sans commander.

**Notice.** Elle commence par le bloc de dosage, puis le socle, le corps, le réservoir et le compartiment d’eau. Elle dit où iront la carte, la batterie et les câbles, sans détailler leur branchement.

## Testing Decisions

Un bon test vérifie ce que le distributeur garantit ou ce qu’un fichier publié contient, pas la façon dont il est construit. Les points d’essai sont ceux de thyra et des versions précédentes :

- **Tests du modèle** (pytest sous FreeCAD, nouvelle racine de tests) : aucune pièce n’en traverse une autre ; le bec atteint les six gamelles dans la course du servomoteur et ne touche rien ; le bloc de dosage, le réservoir et le bidon sortent par leur ouverture ; le réservoir contient 40 L ; la sortie et la pente respectent la recherche ; la carte, la batterie et les remplaçants tiennent ; la stabilité respecte le cas retenu ; les pièces imprimées tiennent dans la machine du fabricant.
- **Cohérence** : chaque pièce du modèle a une ligne d’achat et une étape de notice ; chaque vis a une fiche.
- **Fichiers publiés** : la CI les régénère et échoue s’ils diffèrent.
- **Liste des composants** et **carte** : leurs tests existants continuent de passer.
- **Build du site**, déjà en place.
- L’élégance, la lisibilité des images et des pages sur téléphone, et les devis relèvent d’une vérification humaine.

Ces contrôles trouvent une erreur de dessin. Seul `banc-essai` prouvera que les croquettes descendent.

## Out of Scope

- L’achat, la construction et l’essai du bloc de dosage → `banc-essai`.
- Le branchement détaillé de la carte, de la batterie et de l’eau, et la notice définitive → `guide-montage`.
- Le programme → `programme-autonome`.
- L’eau raccordée au robinet, la gamelle réservée à un animal et l’usage en extérieur → Plus tard.
- Une version contre un mur, des gamelles surélevées et une fenêtre de niveau : écartées.

## Changements apportés aux versions antérieures

| Version | Élément | Avant | Après | À annoter |
| --- | --- | --- | --- | --- |
| choix-doseur | Place des gamelles | Arc de cercle devant le module, dos au mur, 36° au plus entre deux gamelles, dans un demi-tour | Autour du bec, sur environ 260°, module en îlot | #1, #5 |
| choix-doseur | Alimentation | Câble de 1,50 m du bloc secteur, seul | Rallonge 18 V et passe-câble en plus, jusqu’à 2 m de la prise | #1, #3 |
| choix-doseur | Matière des pièces imprimées | PA12 alimentaire poli de Sculpteo, repli Oceanz | PETG approuvé contact alimentaire de Fillamentum, repli Nanovia, imprimé à la maison sur une Sovol SV08 | #1, #4 |

L’eau « dans un bloc séparé » venait du premier grilling, avant toute version : elle passe dans le meuble, dans son propre compartiment.

## Further Notes

**Décidé le 18 décembre 2026, après le devis.** Sculpteo demandait 1 524,05 € pour les douze pièces imprimées : le propriétaire les imprime à la maison, en PETG approuvé contact alimentaire, sur une Sovol SV08. Plus haut, « la machine du fabricant » désigne donc cette imprimante ; le bois découpé et la cuve attendent encore leur devis. L’ordre de la notice a changé aussi : le pied, le corps et la caisse de l’eau se montent et se peignent avant d’être posés sur le socle.

La forme a été choisie sur des esquisses 3D à l’échelle, non conservées dans le dépôt. Leurs cotes sont estimées.

Les études se contredisent sur les gamelles surélevées et la torsion de l’estomac des grands chiens ; une [revue vétérinaire](https://knowledge.rcvs.org.uk/document-library/are-dogs-that-are-fed-from-a-raised-bowl-at-an-increased-risk) juge le sol plus prudent pour les chiens à risque.

La hauteur est le point le plus serré : réservoir, doseur, pesée et bec s’empilent. Si le modèle dépasse nettement 1,30 m, verser un sac devient difficile, et la forme du réservoir est à revoir avec le propriétaire.
