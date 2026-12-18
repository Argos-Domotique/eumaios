import type {ReactNode} from 'react';
import useBaseUrl from '@docusaurus/useBaseUrl';
import fabrication from '@site/static/distributeur/fabrication/fabrication.json';
import styles from './apercusPlans.module.css';
import {nombre} from './formats';

// fabrication.json est écrit par modele/generer.py (modele/distributeur/livrables.py).

type Famille = 'impression' | 'bois' | 'autre' | 'sur-mesure';

const CLES = Object.keys(fabrication.planches);
const deFamille = (famille: Famille) => fabrication.elements.filter((e) => e.famille === famille);

/** Tous les fichiers d’une famille, en un clic. */
export function ToutTelecharger({famille}: {famille: keyof typeof fabrication.archives}): ReactNode {
  const archive = fabrication.archives[famille];
  const href = useBaseUrl(`/distributeur/fabrication/${archive}`);
  return (
    <p>
      <a className="button button--primary" href={href} download>
        Télécharger les {deFamille(famille).length} fichiers
      </a>{' '}
      <code>{archive}</code>
    </p>
  );
}

/** Chaque pièce d’une famille : sa taille, combien en faire, sa planche et son fichier. */
export function TableauFabrication({famille}: {famille: Famille}): ReactNode {
  const base = useBaseUrl('/distributeur/');
  const pieces = deFamille(famille);
  const avecFichier = pieces.some((e) => e.fichier);
  return (
    <div className={styles.fichiers}>
      <table>
        <thead>
          <tr>
            <th>Pièce</th>
            <th>Matière</th>
            <th>Taille (mm)</th>
            <th>Nombre</th>
            <th>Plan</th>
            {avecFichier && <th>Fichier</th>}
          </tr>
        </thead>
        <tbody>
          {pieces.map((e) => (
            <tr key={e.nom}>
              <td>{e.nom}</td>
              <td>{e.materiau}</td>
              <td className={styles.mesure}>{e.cotes_mm.map((c) => nombre(c, 1)).join(' × ')}</td>
              <td>{e.quantite}</td>
              <td>
                <a href={`${base}plan-${e.planche}.pdf`} target="_blank" rel="noopener" aria-label={`Plan de : ${e.nom}`}>
                  {`${CLES.indexOf(e.planche) + 1}/${CLES.length}`}
                </a>
              </td>
              {avecFichier && (
                <td>
                  <a href={`${base}fabrication/${e.fichier}`} download aria-label={`Fichier de : ${e.nom}`}>
                    {e.fichier.split('.').pop()?.toUpperCase()}
                  </a>
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
