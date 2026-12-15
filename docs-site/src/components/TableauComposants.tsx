import {Fragment, type ReactNode} from 'react';

import donnees from '../../../composants/composants.json';
import styles from './tableauComposants.module.css';

type Article = {
  reference: string;
  vendeur: string;
  lien: string;
  prixEur: number;
  statut: string;
  date: string;
  note?: string;
};

type Composant = Article & {
  id: string;
  groupe: string;
  fonction: string;
  comprisDans?: string;
  repliSansPiece?: string;
  remplacants: Article[];
};

const composants = donnees.composants as Composant[];
// Pas de [...new Set()] : le build du site le compile en un tableau d’un seul élément.
const groupes = Array.from(new Set(composants.map((c) => c.groupe)));

const euros = (valeur: number) => `${valeur.toFixed(2).replace('.', ',')}\u00a0€`;
const jour = (iso: string) => iso.split('-').reverse().join('/');

function prix(a: Article): string {
  if (a.statut === 'compris') return 'compris';
  return a.statut === 'estime' ? `≈ ${euros(a.prixEur)} (estimé)` : euros(a.prixEur);
}

function Acheter({article}: {article: Article}): ReactNode {
  return (
    <a href={article.lien} target="_blank" rel="noopener noreferrer">
      {article.vendeur}
    </a>
  );
}

function Remplacants({composant: c}: {composant: Composant}): ReactNode {
  if (c.repliSansPiece) return c.repliSansPiece;
  if (!c.remplacants.length) return 'Aucun : pièce courante';
  return c.remplacants.map((r) => (
    <div key={r.reference} className={styles.remplacant}>
      <strong>{r.reference}</strong>, {prix(r)}, <Acheter article={r} />, le {jour(r.date)}
      {r.note && <> : {r.note}</>}
    </div>
  ));
}

/** Les composants retenus (composants/composants.json), leur total et ce qu’il ne compte pas. */
export default function TableauComposants(): ReactNode {
  return (
    <>
      <div className="tableau-large">
        <table>
          <thead>
            <tr>
              <th>Fonction</th>
              <th>Référence</th>
              <th>Vendeur</th>
              <th>Prix TTC</th>
              <th>Relevé le</th>
              <th>Remplaçant</th>
            </tr>
          </thead>
          <tbody>
            {groupes.map((groupe) => (
              <Fragment key={groupe}>
                <tr>
                  <th colSpan={6} scope="rowgroup" className={styles.groupe}>
                    {groupe}
                  </th>
                </tr>
                {composants
                  .filter((c) => c.groupe === groupe)
                  .map((c) => (
                    <tr key={c.id}>
                      <td>{c.fonction}</td>
                      <td>{c.reference}</td>
                      <td>
                        <Acheter article={c} />
                      </td>
                      <td className={styles.prix}>{prix(c)}</td>
                      <td>{jour(c.date)}</td>
                      <td>
                        <Remplacants composant={c} />
                      </td>
                    </tr>
                  ))}
              </Fragment>
            ))}
          </tbody>
          <tfoot>
            <tr>
              <th colSpan={3} scope="row" className={styles.groupe}>
                Total, hors remplaçants
              </th>
              <td className={styles.prix}>
                <strong>{euros(donnees.totalEur)}</strong>
              </td>
              <td colSpan={2} />
            </tr>
          </tfoot>
        </table>
      </div>
      <p>Ce total ne compte pas :</p>
      <ul>
        {donnees.nonCompte.map((ligne) => (
          <li key={ligne}>{ligne}</li>
        ))}
      </ul>
    </>
  );
}
