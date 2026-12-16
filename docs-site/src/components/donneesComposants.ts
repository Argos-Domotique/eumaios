// La liste des composants (composants/), typée et mise en forme pour les tableaux du site.

import {CHAMPS_CARTE, CHAMPS_PLANS} from '../../../composants/champs.mjs';
import donnees from '../../../composants/composants.json';
import {euros} from './formats';

export {CHAMPS_CARTE, CHAMPS_PLANS, donnees};

export type Prix = {
  prixEur: number;
  prixMaxEur?: number;
  statut: string;
};

export type Article = Prix & {
  reference: string;
  vendeur: string;
  lien: string;
  date: string;
  note?: string;
  ecarts?: {carte: string; plans: string};
  branchement?: string;
};

/** `valeur: null` : cherchée dans les fiches, non trouvée. */
export type Valeur = {valeur: string | null; fiches?: string[]};

export type Champ = (typeof CHAMPS_CARTE | typeof CHAMPS_PLANS)[number][0];

export type Livraison = Omit<Article, 'reference' | 'ecarts' | 'branchement'> & {dejaComptee?: boolean};

export type Composant = Article & {
  id: string;
  groupe: string;
  fonction: string;
  comprisDans?: string;
  repliSansPiece?: string;
  repli?: string;
  volumeCm3?: number;
  forme?: string;
  remplacants: Article[];
};

export type Matiere = {
  id: string;
  nom: string;
  lien: string;
  declare: string;
  aConfirmer: string;
};

/** Une cuve comparée pour le réservoir ; `prixEur: null` : sur devis. */
export type Reservoir = {
  reference: string;
  vendeur: string;
  lien: string;
  date: string;
  prixEur: number | null;
  prixNote: string;
  cotes: string;
  fond: string;
  sortie: string;
  declare: string;
  declaration?: string;
  avis: string;
  role: 'retenu' | 'repli' | 'ecarte';
};

/** Ce qui se pose sur le socle ; `masse: null` : non trouvée. */
export type ArticleSocle = {
  id: string;
  fonction: string;
  quantite: number;
  reference: string;
  vendeur: string;
  lien: string;
  date: string;
  prixEur: number;
  cotes: string;
  masse: string | null;
  declare: string;
  note: string;
};

export const socle = donnees.socle as ArticleSocle[];
export const reservoirs = donnees.reservoirs as Reservoir[];
export const composants = donnees.composants as Composant[];
export const livraisons = donnees.livraisons as Livraison[];
export const matieres = donnees.matieres as Matiere[];
export const techniques = donnees.techniques as Record<string, Record<Champ, Valeur>>;
export const fiches = donnees.fiches;
export const achatsCarte = donnees.achatsCarte as unknown as {
  composants: Composant[];
  livraisons: Livraison[];
  totalEur: number;
  nonCompte: string[];
};
export const imprimees = composants.filter((c) => c.volumeCm3 !== undefined);
// Pas de [...new Set()] : le build du site le compile en un tableau d’un seul élément.
export const groupesDe = (liste: Composant[]) => Array.from(new Set(liste.map((c) => c.groupe)));

// Une fourchette est arrondie à l’euro : des centimes feraient croire à une précision qu’elle n’a pas.
export const fourchette = (bas: number, haut: number) => `${Math.round(bas)} à ${Math.round(haut)}\u00a0€`;

export function prix(a: Prix): string {
  if (a.statut === 'compris') return 'compris';
  if (a.prixMaxEur !== undefined) return `${fourchette(a.prixEur, a.prixMaxEur)} (estimé)`;
  return a.statut === 'estime' ? `≈ ${euros(a.prixEur)} (estimé)` : euros(a.prixEur);
}
