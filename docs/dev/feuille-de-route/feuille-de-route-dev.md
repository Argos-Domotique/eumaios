# Feuille de route de dev

Eumaios, le distributeur de croquettes automatique d’ArgOS. Il ne nourrit aucun animal sans surveillance avant la fin de `mise-en-service`. Contexte, décisions et structure reprise de thyra : [`docs/contexte.md`](../../contexte.md).

## Déjà livré

- **choix-doseur** — Choisir le doseur et les composants ([#1](https://github.com/Argos-Domotique/eumaios/issues/1), [spec](../../specs/choix-doseur.md)) : une page du site compare les doseurs et retient une roue à palettes souples, avec une grosse vis en repli, pour des croquettes jusqu’à 20 mm. Moteurs, capteurs, batterie et matières y sont choisis et chiffrés, de 478 à 971 €, avec ce que la carte et les plans doivent savoir. Choisi sur dossier : `banc-essai` doit encore le prouver. Sans Release.
- **carte-electronique** — Carte électronique ([#8](https://github.com/Argos-Domotique/eumaios/issues/8), [spec](../../specs/carte-electronique.md)) : deux pages du site montrent le schéma de la carte, ses connecteurs, les fichiers à envoyer à JLCPCB, la commande pas à pas en images, ce qui s’achète en plus et les contrôles à faire avant de brancher la batterie. Tout s’y branche sans souder ni sertir, replis compris, et retirer le doseur coupe les moteurs. Devis du 16 décembre 2026 : 273,50 € pour deux cartes livrées. Ni commandée ni essayée : `banc-essai` doit encore la prouver. Sans Release.

## Prochaine : Plans du distributeur

**État.** Ouvrable.

**Nom.** `plans-distributeur`

**Type.** documentation

**N° prévu.** Aucun (pas de Release).

**Objectif.** Le propriétaire voit son distributeur avant de le construire : la vue 3D, les plans cotés, la liste des pièces chiffrée, le catalogue de quincaillerie et une première notice de montage, une image par étape, sont publiés dans la même forme que thyra. Le réservoir de 40 L, les 6 gamelles, la carte, la batterie et le bloc d’eau y ont leur place.

**Bloquée par.**

- **choix-doseur** — le doseur, la pesée et le bec à dessiner ne sont pas encore choisis.
- **carte-electronique** — la taille de la carte et la place de ses connecteurs ne sont pas encore fixées.

**À trancher au grilling.** La place des 6 gamelles autour du bec, et leur hauteur pour des chats ou de grands chiens.

**Hors périmètre.**

- La notice définitive → `guide-montage`.
- Découper les pièces soi-même → `decoupe-maison`.
- L’eau raccordée au robinet → Plus tard.

## Ensuite : Découper les pièces soi-même

**État.** Bloquée : il reste **plans-distributeur**.

**Nom.** `decoupe-maison`

**Type.** documentation

**N° prévu.** Aucun (pas de Release).

**Objectif.** Le propriétaire fabrique lui-même toutes les pièces à découper du distributeur, à partir de panneaux et de feuilles du commerce : quoi acheter, comment placer les pièces sur chaque panneau, puis comment tracer, couper, creuser et percer, une image par étape. La notice part de ces matières brutes, et non plus de pièces déjà découpées. Le coût de la structure est affiné : panneaux entiers et chutes, quincaillerie et outils, comparés au prix d’un atelier.

**Bloquée par.**

- **plans-distributeur** — les pièces à découper et leurs cotes ne sont pas encore publiées.

**À trancher au grilling.** Les outils déjà disponibles et ceux à acheter ou à louer ; les pièces trop difficiles à couper à la maison, comme les anneaux et les creux de faible profondeur.

**Hors périmètre.**

- Les pièces imprimées en 3D, déjà prévues à la maison.
- La cuve en inox, qui reste sur devis.
- Les corrections demandées par l’essai → `guide-montage`.

## Ensuite : Banc d’essai

**État.** Bloquée : il reste **plans-distributeur** et **decoupe-maison** (2 sur 3).

**Nom.** `banc-essai`

**Type.** analyse

**N° prévu.** Aucun (pas de Release).

**Objectif.** Avant de construire le distributeur entier, le doseur, la pesée et le bec, commandés par la vraie carte, prouvent que de vraies croquettes tombent au bon poids dans la bonne gamelle, sans blocage. Les plans et la carte sont corrigés si l’essai le demande.

**Bloquée par.**

- **carte-electronique** — l’essai se fait avec la vraie carte.
- **plans-distributeur** — les pièces à essayer ne sont pas encore dessinées.
- **decoupe-maison** — le bois du bloc à essayer se coupe avec ce guide.

**À trancher au grilling.** La précision acceptable et le nombre de portions à réussir d’affilée.

**Hors périmètre.**

- Le programme complet → `programme-autonome`.

## Ensuite : Guide de montage

**État.** Bloquée : il reste **banc-essai**.

**Nom.** `guide-montage`

**Type.** documentation

**N° prévu.** Aucun (pas de Release).

**Objectif.** Le propriétaire construit le distributeur entier pas à pas, sur le site ou en PDF : la première notice est corrigée après l’essai et complétée du câblage, de la batterie et du bloc d’eau, avec une image à chaque étape, comme dans thyra.

**Bloquée par.**

- **banc-essai** — les plans et la carte peuvent encore changer après l’essai.

**Hors périmètre.**

- L’utilisation au quotidien → `programme-autonome`.

## Ensuite : Programme autonome

**État.** Bloquée : il reste **banc-essai** (1 sur 2).

**Nom.** `programme-autonome`

**Type.** mineure

**N° prévu.** **0.1.0**

**Objectif.** Le distributeur sert les repas à l’heure, même sans Wi-Fi ni courant : il pèse la portion de chaque gamelle, réessaie en cas de blocage, rattrape un repas manqué sans jamais le doubler, et un voyant signale un problème. Le programme s’installe et se règle par USB depuis le site.

**Bloquée par.**

- **carte-electronique** — la carte à programmer n’existe pas encore.
- **banc-essai** — le programme s’éprouve sur le banc d’essai.

**Hors périmètre.**

- Les réglages depuis le téléphone → `page-reglages`.
- Le pilotage par ArgOS → `connexion-argos`.

## Ensuite : Page de réglages

**État.** Bloquée : il reste **programme-autonome**.

**Nom.** `page-reglages`

**Type.** mineure

**N° prévu.** **0.2.0**

**Objectif.** Depuis son téléphone, sur le Wi-Fi de la maison et sans internet, le propriétaire règle les heures, les grammes et le maximum par jour, sert un repas et voit l’état du distributeur et de l’eau. Un code facultatif protège les changements. Le contrat d’API est publié.

**Bloquée par.**

- **programme-autonome** — il n’y a pas encore de repas à régler ni d’état à lire.

**Hors périmètre.**

- Les alertes hors de la maison → `connexion-argos`.

## Ensuite : Mise en service

**État.** Bloquée : il reste **guide-montage** et **page-reglages**.

**Nom.** `mise-en-service`

**Type.** majeure

**N° prévu.** **1.0.0**

**Objectif.** Le distributeur construit nourrit les animaux de la maison : il tourne d’abord deux semaines sous surveillance, le temps de vérifier les portions, les blocages et que chacun mange, puis il remplace la distribution à la main.

**Bloquée par.**

- **guide-montage** — le distributeur se construit avec le guide.
- **page-reglages** — les repas se règlent depuis la page.

**Hors périmètre.**

- L’alerte à distance → `connexion-argos`.

## Ensuite : Connexion à ArgOS

**État.** Bloquée : il reste **mise-en-service**.

**Nom.** `connexion-argos`

**Type.** mineure

**N° prévu.** **1.1.0**

**Objectif.** Depuis ArgOS, le propriétaire voit les repas servis et le niveau des réserves, change les réglages et reçoit une alerte en cas de blocage, de réservoir vide ou de manque d’eau. Sans ArgOS, le distributeur continue seul.

**Bloquée par.**

- **mise-en-service** — le distributeur doit d’abord faire ses preuves seul.

**À trancher au grilling.** Ce qu’ArgOS propose alors pour parler à un appareil.

**Hors périmètre.**

- Les caméras → ArgOS.

## Plus tard (pas encore planifié)

### Gamelle réservée à un animal

Lire la puce de l’animal pour que chacun ne mange que sa part.

### Eau raccordée au robinet

Ne plus remplir le bidon chaque jour, avec une protection contre les fuites.

### Usage en extérieur

Protéger le distributeur de la pluie, de l’humidité, des fourmis et des rongeurs.

### Caméra sur les gamelles

Voir les animaux manger depuis ArgOS.
