// La liste des composants (composants/), typée et mise en forme pour les tableaux du site.

import {CHAMPS_CARTE, CHAMPS_PLANS} from '../../../composants/champs.mjs';
import donnees from '../../../composants/composants.json';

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
};

/** `valeur: null` : cherchée dans les fiches, non trouvée. */
export type Valeur = {valeur: string | null; fiches?: string[]};

export type Champ = (typeof CHAMPS_CARTE | typeof CHAMPS_PLANS)[number][0];

export type Livraison = Omit<Article, 'reference' | 'ecarts'>;

export type Composant = Article & {
  id: string;
  groupe: string;
  fonction: string;
  comprisDans?: string;
  repliSansPiece?: string;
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

export const composants = donnees.composants as Composant[];
export const livraisons = donnees.livraisons as Livraison[];
export const matieres = donnees.matieres as Matiere[];
export const techniques = donnees.techniques as Record<string, Record<Champ, Valeur>>;
export const fiches = donnees.fiches;
export const imprimees = composants.filter((c) => c.volumeCm3 !== undefined);
// Pas de [...new Set()] : le build du site le compile en un tableau d’un seul élément.
export const groupes = Array.from(new Set(composants.map((c) => c.groupe)));

export const euros = (valeur: number) => `${valeur.toFixed(2).replace('.', ',')}\u00a0€`;
export const jour = (iso: string) => iso.split('-').reverse().join('/');

// Une fourchette est arrondie à l’euro : des centimes feraient croire à une précision qu’elle n’a pas.
export const fourchette = (bas: number, haut: number) => `${Math.round(bas)} à ${Math.round(haut)}\u00a0€`;

export function prix(a: Prix): string {
  if (a.statut === 'compris') return 'compris';
  if (a.prixMaxEur !== undefined) return `${fourchette(a.prixEur, a.prixMaxEur)} (estimé)`;
  return a.statut === 'estime' ? `≈ ${euros(a.prixEur)} (estimé)` : euros(a.prixEur);
}
