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
| `ecarts` | sur un remplaçant : ce qu’il change pour la `carte` et pour les `plans`, ou « Aucun » |
| `repliSansPiece` | un repli qui ne s’achète pas |
| `contactAlimentaire` | `true` : la pièce touche les croquettes. Elle doit nommer sa `matiere` et n’a pas de `techniques` |
| `matiere` | l’`id` d’une entrée de `matieres`, obligatoire avec `contactAlimentaire`, remplaçants compris |
| `volumeCm3`, `forme` | pièce imprimée : la forme simple comptée et son volume. Le prix doit valoir ce volume × `impression` |
| `techniques` | par `reference` : `tension`, `courantNormal`, `courantMax`, `commande`, `connecteur`, `cotes`, `masse`, `fixation`. Chacun a une `valeur` et ses `fiches` ; `valeur: null` s’affiche « non trouvée ». Obligatoire pour tout article, remplaçants compris, sauf avec `contactAlimentaire`. La liste des champs est dans [`champs.mjs`](champs.mjs), relue par le site |
| `fiches` | les fiches techniques citées : `id`, `nom`, `lien`. Leur rang est le numéro affiché |
| `matieres` | ce que le fabricant déclare (`declare`) et ce qui reste à confirmer (`aConfirmer`) |
| `reservoirs` | les cuves comparées pour le réservoir : `cotes`, `fond`, `sortie`, ce que le vendeur déclare (`declare`, et `declaration` si le document est publié), notre `avis` et un `role` (`retenu`, `repli` ou `ecarte`). `prixEur: null` : sur devis, expliqué par `prixNote`. La cuve retenue porte `diametreMm`, `epaisseurMm` et `penteDeg`, que le modèle 3D relit |
| `socle` | ce qui se pose sur le socle, que la page [Vue 3D](../docs/distributeur/vue-3d.mdx) affiche et que le modèle relit : `quantite`, `cotes`, `masse` (`null` si elle est introuvable), ce que le vendeur déclare (`declare`). Hors des totaux ci-dessous |
| `impression` | les tarifs bas et haut, en € TTC par cm³ |
| `livraisons` | une ligne par vendeur retenu, 0 € si elle est offerte, ou `dejaComptee` avec une autre commande |
| `repereEur` | le repère de budget, comparé au total sur la page |
| `achatsCarte` | ce qui s’achète en plus de la carte électronique, affiché par la page [Cartes électroniques](../docs/distributeur/cartes-electroniques.mdx) : ses propres `composants`, `livraisons`, `totalEur` et `nonCompte`, hors des totaux ci-dessous |
| `branchement` | dans `achatsCarte`, remplaçants compris, à la place de `techniques` et d’`ecarts` : comment l’article se branche, sans souder ni sertir |
| `repli` | dans `achatsCarte` : quand l’article devient utile. Il reste hors du total |
| `brochage`, `brochesPrises` | sur la DevKitC-1 : ses broches, dans l’ordre du guide d’Espressif, et celles que le module occupe. Le test les compare à celles de la carte |
| `totalEur`, `totalMaxEur`, `nonCompte` | la somme basse et la somme haute, livraison comprise et hors remplaçants, et ce qu’elles ne comptent pas |

`npm test`, dans ce dossier, refuse une liste incomplète ou un total faux ([`verifier.mjs`](verifier.mjs)). La CI le lance sur chaque PR.
