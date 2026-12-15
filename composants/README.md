# Composants

`composants.json` décrit une seule fois les composants achetés : la page [Choix du doseur et des composants](../docs/distributeur/choix-du-doseur.mdx) l’affiche, et les versions suivantes le relisent.

| Champ | Contenu |
| --- | --- |
| `id`, `groupe`, `fonction` | le composant et son rôle |
| `critique` | `true` : sans lui, aucun repas ne sort. Un remplaçant est alors obligatoire |
| `reference`, `vendeur`, `lien`, `prixEur`, `date` | l’article, son prix TTC hors livraison et le jour où il a été relevé (AAAA-MM-JJ) |
| `statut` | `verifie` : prix lu sur la page du vendeur ; `estime` ; `compris` : livré avec `comprisDans`, à 0 € |
| `remplacants` | les mêmes champs d’article, et une `note` sur ce qui change |
| `repliSansPiece` | un repli qui ne s’achète pas |
| `totalEur`, `nonCompte` | la somme des composants, hors remplaçants, et ce qu’elle ne compte pas |

`npm test`, dans ce dossier, refuse une liste incomplète ou un total faux ([`verifier.mjs`](verifier.mjs)). La CI le lance sur chaque PR.
