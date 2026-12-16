import type {ReactNode} from 'react';

import {donnees, fourchette, imprimees, matieres, type Composant} from './donneesComposants';
import {euros} from './formats';
import styles from './tableauComposants.module.css';

/** Les tarifs d’impression au cm³, pour les citer dans le texte de la page. */
export const tarifBas = euros(donnees.impression.tarifMinEurCm3);
export const tarifHaut = euros(donnees.impression.tarifMaxEurCm3);

/** Les matières au contact des croquettes : ce que le fabricant déclare, ce qui reste à confirmer. */
export function TableauMatieres(): ReactNode {
  return (
    <div className="tableau-large">
      <table>
        <thead>
          <tr>
            <th>Matière</th>
            <th>Ce que le fabricant déclare</th>
            <th>Ce qui reste à confirmer</th>
          </tr>
        </thead>
        <tbody>
          {matieres.map((m) => (
            <tr key={m.id}>
              <td>
                <a href={m.lien} target="_blank" rel="noopener noreferrer">
                  {m.nom}
                </a>
              </td>
              <td>{m.declare}</td>
              <td>{m.aConfirmer}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Les pièces imprimées : la forme simple comptée, son volume et la fourchette de prix qui en découle. */
export function TableauImpression(): ReactNode {
  const somme = (valeur: (c: Composant) => number) => imprimees.reduce((total, c) => total + valeur(c), 0);
  return (
    <div className="tableau-large">
      <table>
        <thead>
          <tr>
            <th>Pièce</th>
            <th>Forme comptée</th>
            <th>Matière</th>
            <th>Prix estimé</th>
          </tr>
        </thead>
        <tbody>
          {imprimees.map((c) => (
            <tr key={c.id}>
              <td>{c.fonction}</td>
              <td>{c.forme}</td>
              <td className={styles.prix}>{c.volumeCm3} cm³</td>
              <td className={styles.prix}>{fourchette(c.prixEur, c.prixMaxEur!)}</td>
            </tr>
          ))}
        </tbody>
        <tfoot>
          <tr>
            <th colSpan={2} scope="row" className={styles.groupe}>
              Les {imprimees.length} pièces
            </th>
            <td className={styles.prix}>{somme((c) => c.volumeCm3!)} cm³</td>
            <td className={styles.prix}>{fourchette(somme((c) => c.prixEur), somme((c) => c.prixMaxEur!))}</td>
          </tr>
        </tfoot>
      </table>
    </div>
  );
}
