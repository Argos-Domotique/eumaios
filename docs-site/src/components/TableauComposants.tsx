import {Fragment, type ReactNode} from 'react';

import {
  composants,
  donnees,
  euros,
  fourchette,
  groupes,
  jour,
  livraisons,
  prix,
  type Composant,
  type Livraison,
} from './donneesComposants';
import styles from './tableauComposants.module.css';

function Acheter({article}: {article: Livraison}): ReactNode {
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

function Budget(): ReactNode {
  const {repereEur, totalEur, totalMaxEur} = donnees;
  const ecart =
    totalEur > repereEur
      ? `dépasse ce repère de ${fourchette(totalEur - repereEur, totalMaxEur - repereEur)}`
      : totalMaxEur > repereEur
        ? `peut dépasser ce repère, de ${euros(totalMaxEur - repereEur)} au plus`
        : 'reste sous ce repère';
  return (
    <p>
      Le repère de budget est de <strong>{repereEur} €</strong>, pièces imprimées et livraison comprises. Le total
      complet, <strong>{fourchette(totalEur, totalMaxEur)}</strong>, {ecart}.
    </p>
  );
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
            <tr>
              <th colSpan={6} scope="rowgroup" className={styles.groupe}>
                Livraison en France
              </th>
            </tr>
            {livraisons.map((l) => (
              <tr key={l.vendeur}>
                <td colSpan={2}>Livraison</td>
                <td>
                  <Acheter article={l} />
                </td>
                <td className={styles.prix}>{l.prixEur === 0 ? 'offerte' : prix(l)}</td>
                <td>{jour(l.date)}</td>
                <td>{l.note}</td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr>
              <th colSpan={3} scope="row" className={styles.groupe}>
                Total, livraison comprise, hors remplaçants
              </th>
              <td className={styles.prix}>
                <strong>{fourchette(donnees.totalEur, donnees.totalMaxEur)}</strong>
              </td>
              <td colSpan={2} />
            </tr>
          </tfoot>
        </table>
      </div>
      <Budget />
      <p>Ce total ne compte pas :</p>
      <ul>
        {donnees.nonCompte.map((ligne) => (
          <li key={ligne}>{ligne}</li>
        ))}
      </ul>
    </>
  );
}
