import {Fragment, type ReactNode} from 'react';

import donnees from '../../../composants/composants.json';
import styles from './tableauComposants.module.css';

type Prix = {
  prixEur: number;
  prixMaxEur?: number;
  statut: string;
};

type Article = Prix & {
  reference: string;
  vendeur: string;
  lien: string;
  date: string;
  note?: string;
};

type Livraison = Omit<Article, 'reference'>;

type Composant = Article & {
  id: string;
  groupe: string;
  fonction: string;
  comprisDans?: string;
  repliSansPiece?: string;
  volumeCm3?: number;
  forme?: string;
  remplacants: Article[];
};

type Matiere = {
  id: string;
  nom: string;
  lien: string;
  declare: string;
  aConfirmer: string;
};

const composants = donnees.composants as Composant[];
const livraisons = donnees.livraisons as Livraison[];
const matieres = donnees.matieres as Matiere[];
const imprimees = composants.filter((c) => c.volumeCm3 !== undefined);
// Pas de [...new Set()] : le build du site le compile en un tableau d’un seul élément.
const groupes = Array.from(new Set(composants.map((c) => c.groupe)));

const euros = (valeur: number) => `${valeur.toFixed(2).replace('.', ',')}\u00a0€`;
const jour = (iso: string) => iso.split('-').reverse().join('/');

// Une fourchette est arrondie à l’euro : des centimes feraient croire à une précision qu’elle n’a pas.
const fourchette = (bas: number, haut: number) => `${Math.round(bas)} à ${Math.round(haut)}\u00a0€`;

function prix(a: Prix): string {
  if (a.statut === 'compris') return 'compris';
  if (a.prixMaxEur !== undefined) return `${fourchette(a.prixEur, a.prixMaxEur)} (estimé)`;
  return a.statut === 'estime' ? `≈ ${euros(a.prixEur)} (estimé)` : euros(a.prixEur);
}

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
