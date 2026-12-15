# Choisir le doseur et les composants

Nom : choix-doseur

Type : documentation (pas de Release)

## Problem Statement

Le propriétaire veut un distributeur qui pèse et sert la part de chaque gamelle, pour des chats comme pour de grands chiens. Il ne sait pas encore quel mécanisme fera descendre les croquettes sans se bloquer, ni quels moteurs, capteurs, batterie et matières acheter, ni combien cela coûtera. Sans ces choix, ni la carte ni les plans ne peuvent commencer.

## Solution

Une page du site, « Choix du doseur et des composants », compare les solutions, annonce le choix retenu et son repli, et donne pour chaque composant une référence, un vendeur, un prix daté et un remplaçant. Les sources détaillées sont dans les notes de recherche et la raison du choix du doseur dans un ADR.

Le choix se fait sur dossier : aucune source trouvée ne prouve qu’un doseur fonctionne avec des croquettes de 20 mm. La page le dit, et liste ce que `banc-essai` devra prouver.

## User Stories

1. En tant que propriétaire, je veux voir les types de doseurs comparés sur les mêmes critères, afin de comprendre pourquoi l’un est retenu.
2. En tant que propriétaire, je veux connaître l’ordre des priorités du choix, afin de juger si le compromis me convient.
3. En tant que propriétaire, je veux savoir quelle taille de croquette est acceptée, afin de vérifier les miennes avant de construire.
4. En tant que propriétaire de chats, je veux savoir que de petites croquettes conviennent aussi, afin d’utiliser le même modèle.
5. En tant que propriétaire d’un très grand chien, je veux qu’une grosse portion soit servie en plusieurs versements, afin qu’il reçoive toute sa part.
6. En tant que propriétaire, je veux connaître la précision visée et ses limites, afin de ne pas attendre mieux que ± 5 g.
7. En tant que propriétaire, je veux savoir ce que devient un écart de pesée, afin d’être sûr que le total du jour reste juste.
8. En tant que propriétaire, je veux une référence précise pour chaque composant, afin de commander le bon.
9. En tant que propriétaire, je veux un remplaçant pour chaque pièce critique, afin de ne pas être arrêté par une rupture de stock.
10. En tant que propriétaire, je veux le prix, le vendeur et la date de vérification de chaque article, afin de savoir si le chiffre est encore bon.
11. En tant que propriétaire, je veux le total réel des composants choisis et la liste de ce qu’il ne compte pas, afin de ne pas sous-estimer la dépense.
12. En tant que propriétaire, je veux distinguer un prix vérifié d’une estimation, afin de ne pas prendre l’une pour l’autre.
13. En tant que propriétaire, je veux que le distributeur tienne au moins 24 heures sans courant, repas compris, afin qu’aucun repas ne saute.
14. En tant que propriétaire, je veux que la batterie se recharge seule et se remplace sans soudure, afin de ne pas m’en occuper.
15. En tant que propriétaire, je veux qu’aucun 230 V n’entre dans le module, afin de le nettoyer sans danger.
16. En tant que propriétaire, je veux retirer sans outil le doseur, la pesée et le bec, afin de les laver à l’eau tiède.
17. En tant que propriétaire, je veux savoir quelles matières touchent les croquettes et ce que leur fabricant déclare, afin de choisir en confiance.
18. En tant que propriétaire, je veux trouver des palettes de rechange à un prix raisonnable, afin de remplacer cette pièce d’usure.
19. En tant que propriétaire, je veux connaître ce qui n’est pas encore prouvé, afin de ne rien commander trop tôt.
20. En tant que concepteur de la carte, je veux la tension, le courant et le type de commande de chaque moteur et capteur, afin de dessiner les connecteurs et l’alimentation.
21. En tant que concepteur des plans, je veux les cotes et les contraintes de chaque composant retenu, afin de leur donner une place.
22. En tant que responsable du banc d’essai, je veux la liste des points à prouver et le repli de chacun, afin de savoir quoi mesurer et quoi changer.
23. En tant que contributeur, je veux les sources de chaque fait, afin de le vérifier ou de le corriger.

## Implementation Decisions

**Priorités, dans l’ordre :** ne pas se bloquer ; ne jamais servir trop ; se nettoyer facilement ; être précis ; coûter peu ; être silencieux.

**Croquettes.** Conception pour 20 mm, essai à 22 mm au banc. Aucune cote officielle n’a été trouvée chez les grandes marques : la page le signale.

**Doseur.** Une roue à palettes souples, entraînée par un motoréducteur réversible avec encodeur. Repli : une grosse vis réversible avec une lèvre souple à l’entrée, sur la même fixation et le même moteur si possible.

**Fin de pesée.** La roue ralentit près de la cible et s’arrête un peu avant. S’il manque plus de 5 g, elle avance d’un petit cran. Pas de second doseur.

**Pesée.** Un bac qui bascule pour se vider, 250 g au plus par versement ; une portion plus grosse demande plusieurs versements dans la même gamelle. Après chaque vidage, le poids doit revenir à zéro, sinon le bac bascule de nouveau.

**Précision.** ± 5 g par portion visés, non garantis. L’écart mesuré est reporté sur le repas suivant de la même gamelle, dans la limite du maximum par jour. Le report ne concerne que l’écart de pesée, jamais un repas sauté.

**Durée.** 5 minutes au plus pour 6 portions ordinaires.

**Bec.** Un servomoteur avec retour de position ; 6 positions en arc de cercle devant le module, dos au mur.

**Blocage.** Trois signes, sans capteur en plus : le courant du moteur monte, l’encodeur ne tourne plus, le poids ne monte plus. Le courant du moteur est limité par la carte.

**Énergie.** Un bloc secteur du commerce hors du module, d’environ 15 à 19 V, pour pouvoir charger la batterie. Batterie au plomb étanche 12 V 7 Ah, maintenue en charge par un circuit placé sur la carte. Ce circuit doit aussi accepter la LiFePO4 de repli.

**Composants retenus :**

| Fonction | Choix | Repli |
| --- | --- | --- |
| Moteur du doseur | Pololu 4756 | 37Y3530-131 |
| Bec pivotant | DSS-M15S, 270°, avec retour de position | 17HM15-0904S et capteur à effet Hall |
| Basculement de la pesée | DSS-M15S et microrupteur | SER0030 |
| Capteur de poids | 1 kg | CZL635 5 kg |
| Convertisseur du capteur de poids | HX711 | ADS1232 |
| Niveau du réservoir | VL53L4CD, sous le couvercle | Calcul d’après les grammes servis |
| Niveau d’eau | SEN0204, à l’extérieur du bidon | Capteur capacitif compact |
| Batterie | Plomb étanche 12 V 7 Ah | LiFePO4 12,8 V 7,5 Ah |

**Matières.** Roue, carter de la roue, bac et bec : PA12 alimentaire poli de Sculpteo, déclaration de conformité demandée avant toute commande ; repli Oceanz, à revérifier. Palettes : silicone alimentaire découpé, pièce d’usure. Réservoir : un bac du commerce vendu pour le contact alimentaire, dont `plans-distributeur` choisit le modèle.

**Nettoyage.** Doseur, pesée et bec se retirent sans outil et se lavent à l’eau tiède ; moteurs et capteur de poids restent en place.

**Achats.** Vendeurs livrant en France, européens de préférence ; AliExpress seulement s’il existe une seconde source.

**Budget.** Un repère de 350 € pour ces seuls composants, pièces imprimées et livraison comprises, sans plafond strict. La page affiche le total réel. Le prix des pièces imprimées est une fourchette tirée de volumes simples, présentée comme une estimation.

**Données.** Les composants sont décrits une seule fois, dans un fichier de données que la page affiche. `carte-electronique` et `plans-distributeur` pourront le relire.

**Reste à chercher dans cette version :** un silicone alimentaire abordable, le bloc secteur, la fourchette de prix des pièces imprimées, et la vérification des prix incertains.

## Testing Decisions

Un bon test vérifie ce que le lecteur voit ou ce que la version suivante relit, pas la façon dont la page est écrite.

- **Le build du site**, déjà vérifié par la CI sur chaque PR : la page se construit et ses liens internes existent.
- **Un test des données de composants**, dans la forme des tests Node déjà présents pour les scripts de la feuille de route : chaque composant a une fonction, une référence, un vendeur, un lien, un prix marqué vérifié ou estimé et une date ; chaque pièce critique a un remplaçant ; le total affiché est la somme des lignes.
- La lisibilité de la page et l’adéquation aux vraies croquettes relèvent des tests humains.

## Out of Scope

- Le schéma, la carte et le circuit de charge → `carte-electronique`.
- Le dessin des pièces, le modèle du réservoir, la place des gamelles et le coût du distributeur entier → `plans-distributeur`.
- Les essais avec de vraies croquettes → `banc-essai`.
- Le programme, dont le report des écarts et la détection des blocages → `programme-autonome`.
- L’achat de pièces : rien n’est commandé dans cette version.

## Changements apportés aux versions antérieures

Aucun.

## Further Notes

À prouver au `banc-essai` : le taux de blocage à 7, 18, 20 et 22 mm ; les grammes qui tombent après l’arrêt du moteur ; l’effort demandé au moteur ; la voûte dans le réservoir ; l’usure des palettes et l’effet de la graisse ; la poussière devant le capteur de distance.

L’autonomie de la batterie (environ 1,2 à 1,5 jour) est une estimation, pour 1 W au repos et 2 Wh par repas.
