// L’écriture française des nombres, des prix et des dates, commune aux pages.

export const nombre = (x: number, chiffres = 2) => x.toLocaleString('fr-FR', {maximumFractionDigits: chiffres});

export const euros = (valeur: number) =>
  `${valeur.toLocaleString('fr-FR', {minimumFractionDigits: 2, maximumFractionDigits: 2})}\u00a0€`;

/** 2026-12-16 → 16/12/2026 */
export const jour = (iso: string) => iso.split('-').reverse().join('/');

/** 2026-12-16 → 16 décembre 2026 */
export const jourEnLettres = (iso: string) =>
  new Date(`${iso}T12:00:00`).toLocaleDateString('fr-FR', {day: 'numeric', month: 'long', year: 'numeric'});
