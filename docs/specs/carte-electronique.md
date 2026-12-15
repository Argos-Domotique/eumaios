# Carte électronique

Nom : carte-electronique

Type : documentation (pas de Release)

## Problem Statement

Le propriétaire connaît les moteurs, les capteurs et la batterie du distributeur, mais rien ne les relie. Il ne veut ni souder ni dessiner un circuit. Il lui faut une carte qu’il puisse commander déjà assemblée, où chaque composant se branche, et qui ne soit pas à recommander si le banc d’essai change un moteur ou un capteur. Sans elle, ni les plans, ni le banc d’essai, ni le programme ne peuvent avancer.

## Solution

Deux pages du site, dans la même forme que thyra. « Schéma électronique » montre le schéma, le chemin de l’énergie, les connecteurs et ce qui se branche sur chacun. « Cartes électroniques » donne les fichiers à envoyer à JLCPCB, le devis daté, la commande pas à pas en images, ce qui s’achète en plus et les contrôles à faire avant de brancher la batterie.

Le dépôt publie les fichiers de fabrication, générés et vérifiés par la CI. Rien n’est acheté dans cette version : la carte n’a jamais été essayée, et le site le dit.

## User Stories

1. En tant que propriétaire, je veux commander la carte déjà assemblée, afin de ne rien souder dessus.
2. En tant que propriétaire, je veux télécharger les fichiers à envoyer tels quels, afin de ne rien préparer moi-même.
3. En tant que propriétaire, je veux être guidé écran par écran chez JLCPCB, afin de commander sans connaître l’électronique ni l’anglais technique.
4. En tant que propriétaire, je veux voir le prix de deux cartes livrées, TVA, douane et port compris, avec sa date, afin de connaître la dépense avant de commencer.
5. En tant que propriétaire, je veux savoir ce que le devis ne connaît pas encore, afin de ne pas avoir de surprise au paiement.
6. En tant que propriétaire, je veux la liste de ce qui s’achète en plus de la carte, afin de tout avoir le jour du montage.
7. En tant que propriétaire, je veux savoir quoi faire si une pièce est en rupture chez JLCPCB, afin de ne pas être arrêté.
8. En tant que propriétaire, je veux contrôler l’aperçu avant de payer, afin de repérer une puce posée à l’envers.
9. En tant que propriétaire, je veux brancher chaque composant avec sa prise d’origine, ou en vissant ses fils nus, afin de ne rien souder ni sertir.
10. En tant que propriétaire, je veux lire sur la carte le nom et le sens de chaque connecteur, afin de ne pas me tromper.
11. En tant que propriétaire, je veux remplacer un composant par son repli sans recommander de carte, afin de ne pas perdre de temps ni d’argent.
12. En tant que propriétaire, je veux que les moteurs s’arrêtent dès que je retire le doseur, afin de le nettoyer sans risquer mes doigts.
13. En tant que propriétaire, je veux que la batterie se recharge seule, afin de ne pas m’en occuper.
14. En tant que propriétaire, je veux pouvoir choisir une batterie au plomb ou LiFePO4, afin de changer plus tard.
15. En tant que propriétaire, je veux que le réglage oublié soit le réglage sans danger, afin de ne pas abîmer une batterie.
16. En tant que propriétaire, je veux que la carte passe seule sur la batterie pendant une coupure, afin qu’aucun repas ne saute.
17. En tant que propriétaire, je veux que la batterie soit protégée de la décharge profonde et d’un court-circuit, afin qu’elle dure et ne chauffe pas.
18. En tant que propriétaire, je veux que l’heure soit gardée sans Wi-Fi ni courant, afin que les repas restent à l’heure.
19. En tant que propriétaire, je veux un voyant et un bouton placés en façade, afin de voir l’état et de servir un repas sans ouvrir le module.
20. En tant que propriétaire, je veux remplacer l’ESP32-S3 sans outil, afin de réparer sans changer toute la carte.
21. En tant que propriétaire, je veux savoir que la carte n’a jamais été essayée, afin de décider en connaissance de cause.
22. En tant que responsable du banc d’essai, je veux des contrôles au multimètre dans un ordre sûr, afin de trouver un défaut avant de brancher la batterie ou un moteur.
23. En tant que responsable du banc d’essai, je veux des sorties et des entrées de réserve, afin d’essayer un moteur ou un capteur de plus.
24. En tant que concepteur des plans, je veux la taille de la carte, ses trous de vis, sa hauteur et la place de chaque connecteur, afin de lui réserver un logement.
25. En tant que développeur du programme, je veux la liste des broches de l’ESP32-S3 et de ce qu’elles commandent, lisible par machine, afin de ne pas la recopier.
26. En tant que contributeur, je veux régénérer le schéma, la carte et les fichiers du fabricant depuis une seule source, afin de les corriger sans les désaccorder.
27. En tant que contributeur, je veux que la CI refuse une carte qui enfreint les règles électriques ou de fabrication, afin de ne pas publier un fichier défectueux.

## Implementation Decisions

**Une seule façon, une seule carte.** Une carte assemblée par JLCPCB, sans circuit nu à souder ni câblage à la main. Deux exemplaires au minimum : le second sert de secours. Un repère de 150 € pour deux cartes livrées, taxes comprises, sans plafond strict ; la page affiche le devis réel.

**Forme.** 120 × 100 mm au plus, deux couches, composants assemblés d’un seul côté, 4 trous de vis M3. Connecteurs sur les bords ; prise USB accessible une fois la carte vissée. Les cotes, la hauteur et la place de chaque connecteur sont publiées dans une forme lisible par machine.

**ESP32-S3.** Une DevKitC-1 du commerce, enfichée, achetée à part.

**Connecteurs.** La prise d’origine du composant quand elle existe, un bornier à vis pour les fils nus. Rien à souder ni à sertir. Nom et sens imprimés sur la carte.

| Branchement | Ce que la carte fournit |
| --- | --- |
| Doseur | moteur 12 V dans les deux sens, vitesse réglable, mesure du courant ; encodeur en 5 V, signaux abaissés à 3,3 V |
| Bec, basculement de la pesée | deux sorties servomoteur en 6 V, 3 A disponibles, avec entrée de retour de position |
| Capteur de poids | bornier à 4 fils vers une puce HX711 posée sur la carte ; un connecteur pour un convertisseur externe |
| Fin de bascule | entrée de contact |
| Niveau du réservoir | I2C en 3,3 V |
| Niveau d’eau | 5 V ou 3,3 V selon le capteur, signal abaissé à 3,3 V |
| Doseur en place | entrée de contact de sécurité |
| Voyant tricolore et bouton | au bout d’un câble |
| Batterie, température de la batterie, bloc secteur | voir « Énergie » |

**Replis.** Tous les replis de `choix-doseur` se branchent sans recommander de carte. Pour le moteur pas à pas du bec : un support vide où enficher un pilote du commerce, et l’entrée du capteur à effet Hall. Pour le bloc de 19 V : un adaptateur de fiche. Le repli de la puce HX711 devient un convertisseur externe sur son connecteur.

**Réserve.** Une sortie moteur identique à celle du doseur, une sortie servomoteur, une sortie 12 V commandée, deux entrées de contact, une prise I2C.

**Sécurité des mains.** Contact « doseur en place » ouvert : l’alimentation de tous les moteurs est coupée par le circuit, sans passer par le programme. Un cavalier remplace le contact au banc d’essai.

**Moteur du doseur.** Le programme règle la limite de courant, 2 A prévus ; le circuit interdit de dépasser 3 A.

**Énergie.**

- Entrée de 17,46 à 19,76 V, fiche 5,5 × 2,1 mm, positif au centre, protégée contre l’inversion.
- Charge à 1 A : 13,6 V sans cavalier, pour les deux batteries ; 14,4 V avec le cavalier, réservé à la LiFePO4. Jamais plus de 14,6 V avec la LiFePO4.
- Pas de charge si la température de la batterie est hors limites.
- Le courant consommé par le module ne doit pas fausser la fin de charge.
- Passage automatique sur la batterie pendant une coupure, sans redémarrage.
- Coupure avant la décharge profonde du plomb ; le seuil est fixé par le calcul et expliqué sur la page.
- Fusible près de la batterie.
- Mesure de la présence du secteur et de la tension de la batterie.

**Horloge.** Une horloge avec sa pile, lue en I2C.

**Source unique.** Les générateurs de thyra sont portés : une description Python des composants, des broches et des réseaux, d’où sortent le schéma et la carte KiCad, les exports, les fichiers du fabricant et les données du site. Aucun fichier KiCad n’est retouché à la main. Le routage est lancé à la main et enregistré ; la CI ne route rien.

**Ruptures de stock.** Pièces au stock large ; stock et date du relevé publiés ; un remplaçant de même forme nommé pour chaque puce importante, ou la mention qu’il n’y en a pas.

**Achats en plus de la carte.** DevKitC-1, pile, câble et fusible de batterie, sonde de température, voyant, bouton, cordons et adaptateurs rejoignent la liste des composants existante, avec vendeur, prix daté et remplaçant pour les pièces critiques. Leur total et celui des cartes restent à part du repère de 350 € et du total de `choix-doseur`.

**Pages.** Les composants de page de thyra sont portés, sans son tableau comparant trois façons. Les captures de thyra servent pour les étapes communes ; celles qui montrent la carte d’Eumaios sont refaites avec le compte JLCPCB du propriétaire, sans donnée personnelle visible.

**Première mise sous tension.** Une liste de contrôles au multimètre, avec la valeur attendue de chacun : sans batterie ni moteur, puis la tension de charge, puis la batterie, puis les moteurs.

## Testing Decisions

Un bon test vérifie ce que la carte garantit ou ce qu’un fichier publié contient, pas la façon dont il est généré. Les points d’essai sont ceux de thyra :

- **Tests de la source** (pytest, nouvelle racine de tests) : chaque composant retenu et chaque repli a un connecteur aux bonnes tensions ; aucune entrée de l’ESP32-S3 ne dépasse 3,3 V ; aucune broche n’est prise deux fois ni interdite ; tensions de charge, seuil de coupure, limite de 3 A, largeur des pistes et bilan de puissance tiennent dans les pires cas.
- **Règles de KiCad** : règles électriques (ERC) et de dessin (DRC), sans violation.
- **Fichiers publiés** : la CI les régénère et échoue s’ils diffèrent.
- **Liste des composants** : son test existant couvre les nouveaux achats.
- **Build du site**, déjà en place.
- Le dépôt des fichiers chez JLCPCB, le sens des puces dans l’aperçu, le devis et la lisibilité du pas à pas relèvent d’une vérification sur le vrai site, jusqu’avant le paiement.

Ces contrôles trouvent une erreur de dessin, pas forcément un mauvais choix de circuit : seul `banc-essai` le prouvera.

## Out of Scope

- L’achat et l’essai de la carte → `banc-essai`.
- Le programme, dont les réglages de courant et la réaction à une batterie faible → `programme-autonome`.
- Le logement de la carte, l’emplacement du contact « doseur en place », du voyant et du bouton, et la liste d’achat complète → `plans-distributeur`.
- Le câblage illustré → `guide-montage`.
- Un circuit nu à souder et un câblage à la main : écartés.

## Changements apportés aux versions antérieures

| Version | Élément | Avant | Après | À annoter |
| --- | --- | --- | --- | --- |
| choix-doseur | Lecture du capteur de poids | Module HX711 livré avec le capteur ; repli : puce ADS1232 posée sur la carte | Puce HX711 posée sur la carte, module livré inutilisé ; repli : un convertisseur externe sur connecteur | #1, #3, #5 |
| choix-doseur | Limite de courant du doseur | 2 A, estimation | 2 A réglés par le programme, 3 A au plus par le circuit | #1, #5 |
| choix-doseur | Tension de charge du plomb | 14,4 à 14,7 V puis maintien, ou 13,5 à 13,8 V en permanence | 13,6 V en permanence | #1, #5 |

## Further Notes

Les cartes toutes faites de thyra n’ont été ni commandées ni essayées : ses générateurs et ses pages sont une base, pas une preuve.

À 13,6 V, une batterie au plomb vide se recharge plus lentement et une LiFePO4 sans cavalier ne se remplit pas tout à fait : c’est le prix d’un réglage par défaut sans danger. La durée de recharge est à calculer et à afficher.

Le bilan de puissance de `choix-doseur` compte 2 A pour le doseur. À 3 A, la marge du bloc de 60 W disparaît presque : le calcul est à refaire avec le circuit réel.
