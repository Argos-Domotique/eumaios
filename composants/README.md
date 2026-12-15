# Composants

`composants.json` décrit une seule fois les composants achetés : la page [Choix du doseur et des composants](../docs/distributeur/choix-du-doseur.mdx) l’affiche, et les versions suivantes le relisent.

| Champ | Contenu |
| --- | --- |
| `id`, `groupe`, `fonction` | le composant et son rôle |
| `critique` | `true` : sans lui, aucun repas ne sort. Un remplaçant est alors obligatoire |
| `reference`, `vendeur`, `lien`, `prixEur`, `date` | l’article, son prix TTC et le jour où il a été relevé (AAAA-MM-JJ) |
| `prixMaxEur` | le haut d’une fourchette, sur un prix `estime` seulement ; `prixEur` en est le bas |
| `statut` | `verifie` : prix lu sur la page du vendeur ; `estime` ; `compris` : livré avec `comprisDans`, à 0 € |
| `remplacants` | les mêmes champs d’article, et une `note` sur ce qui change |
| `repliSansPiece` | un repli qui ne s’achète pas |
| `matiere` | l’`id` d’une entrée de `matieres`, obligatoire dans le groupe « Au contact des croquettes », remplaçants compris |
| `volumeCm3`, `forme` | pièce imprimée : la forme simple comptée et son volume. Le prix doit valoir ce volume × `impression` |
| `matieres` | ce que le fabricant déclare (`declare`) et ce qui reste à confirmer (`aConfirmer`) |
| `impression` | les tarifs bas et haut, en € TTC par cm³ |
| `livraisons` | une ligne par vendeur retenu, 0 € si elle est offerte |
| `repereEur` | le repère de budget, comparé au total sur la page |
| `totalEur`, `totalMaxEur`, `nonCompte` | la somme basse et la somme haute, livraison comprise et hors remplaçants, et ce qu’elles ne comptent pas |

`npm test`, dans ce dossier, refuse une liste incomplète ou un total faux ([`verifier.mjs`](verifier.mjs)). La CI le lance sur chaque PR.
