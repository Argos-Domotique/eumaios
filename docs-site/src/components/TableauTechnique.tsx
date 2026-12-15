import type {ReactNode} from 'react';

import {CHAMPS_CARTE, CHAMPS_PLANS, composants, fiches, techniques, type Champ, type Valeur} from './donneesComposants';
import styles from './tableauComposants.module.css';

// Une ligne par référence : le même servomoteur sert au bec et à la pesée.
const lignesTechniques = Object.keys(techniques).map((reference) => ({
  reference,
  retenuPour: composants.filter((c) => c.reference === reference).map((c) => c.fonction),
  remplace: composants.filter((c) => c.remplacants.some((r) => r.reference === reference)).map((c) => c.reference),
}));

// Une valeur ne se sépare ni de son unité ni de sa ponctuation en fin de ligne.
const insecable = (texte: string) =>
  texte.replace(/ (?=[;:%»×])/g, '\u00a0').replace(/([\d×«±]) (?=\S)/g, '$1\u00a0');

function Mesure({valeur, fiches: citees = []}: Valeur): ReactNode {
  if (valeur === null) return <em>non trouvée</em>;
  return (
    <>
      {insecable(valeur)}
      {citees.map((id) => {
        const rang = fiches.findIndex((f) => f.id === id);
        return (
          <sup key={id} className={styles.source}>
            <a
              href={fiches[rang].lien}
              title={fiches[rang].nom}
              aria-label={`Source : ${fiches[rang].nom}`}
              target="_blank"
              rel="noopener noreferrer">
              {rang + 1}
            </a>
          </sup>
        );
      })}
    </>
  );
}

function TableauTechnique({champs}: {champs: readonly (readonly [Champ, string])[]}): ReactNode {
  return (
    <div className="tableau-large">
      <table>
        <thead>
          <tr>
            <th>Composant</th>
            {champs.map(([champ, titre]) => (
              <th key={champ}>{titre}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {lignesTechniques.map(({reference, retenuPour, remplace}) => (
            <tr key={reference}>
              <td>
                <strong>{reference}</strong>
                <br />
                {retenuPour.length ? retenuPour.join(' ; ') : `Remplaçant : ${remplace.join(' ; ')}`}
              </td>
              {champs.map(([champ]) => (
                <td key={champ}>
                  <Mesure {...techniques[reference][champ]} />
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Ce que la carte doit alimenter, commander et lire. */
export function TableauCarte(): ReactNode {
  return <TableauTechnique champs={CHAMPS_CARTE} />;
}

/** Ce que les plans doivent loger et fixer. */
export function TableauPlans(): ReactNode {
  return <TableauTechnique champs={CHAMPS_PLANS} />;
}

/** Ce qu’un remplaçant changerait dans la carte ou dans les plans. */
export function TableauEcarts(): ReactNode {
  return (
    <div className="tableau-large">
      <table>
        <thead>
          <tr>
            <th>Retenu</th>
            <th>Remplaçant</th>
            <th>Ce qui change pour la carte</th>
            <th>Ce qui change pour les plans</th>
          </tr>
        </thead>
        <tbody>
          {composants.flatMap((c) =>
            c.remplacants
              .filter((r) => r.ecarts)
              .map((r) => (
                <tr key={`${c.id} ${r.reference}`}>
                  <td>{c.reference}</td>
                  <td>{r.reference}</td>
                  <td>{r.ecarts!.carte}</td>
                  <td>{r.ecarts!.plans}</td>
                </tr>
              )),
          )}
        </tbody>
      </table>
    </div>
  );
}

/** Les fiches, dans l’ordre des numéros affichés par les tableaux. */
export function ListeFiches(): ReactNode {
  return (
    <details>
      <summary>Les {fiches.length} fiches techniques, par numéro</summary>
      <ol>
        {fiches.map((f) => (
          <li key={f.id}>
            <a href={f.lien} target="_blank" rel="noopener noreferrer">
              {f.nom}
            </a>
          </li>
        ))}
      </ol>
    </details>
  );
}
