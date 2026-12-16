import type {ReactNode} from 'react';
import useBaseUrl from '@docusaurus/useBaseUrl';
import carte from '@site/static/electronique/carte.json';
import fabrication from '@site/static/electronique/fabrication/fabrication.json';
import styles from './controlesCarte.module.css';

// Les contrôles, leurs valeurs et la place des points viennent de electronique/controles.py, par carte.json.

const {materiel, points, a_manipuler: aManipuler, phases} = carte.controles;
const {largeur_mm: largeur, hauteur_mm: hauteur} = fabrication;
const point = (lettre: string) => points.find((p) => p.lettre === lettre)!;

/** Les outils à réunir avant de commencer. */
export function MaterielControles(): ReactNode {
  return (
    <ul>
      {materiel.map((m) => (
        <li key={m}>{m}</li>
      ))}
    </ul>
  );
}

/** La carte vue de dessus, chaque point de mesure marqué d’une lettre. */
export function PointsDeMesure(): ReactNode {
  const dessin = useBaseUrl('/electronique/fabrication/carte-dessus.svg');
  return (
    <>
      <svg
        className={styles.image}
        viewBox={`0 0 ${largeur} ${hauteur}`}
        role="img"
        aria-label={`La carte vue de dessus, avec les points de mesure ${points.map((p) => p.lettre).join(', ')}`}>
        <image href={dessin} width={largeur} height={hauteur} opacity={0.55} />
        {aManipuler.map(({reference, emprise_mm: [x0, x1, y0, y1]}) => (
          <rect key={reference} className={styles.cadre} x={x0} y={hauteur - y1} width={x1 - x0} height={y1 - y0} />
        ))}
        {points.map(({lettre, x, y, etiquette: [ex, ey]}) => (
          <g key={lettre}>
            <line className={styles.trait} x1={x} y1={hauteur - y} x2={ex} y2={hauteur - ey} />
            <circle className={styles.cible} cx={x} cy={hauteur - y} r={1.1} />
            <circle className={styles.pastille} cx={ex} cy={hauteur - ey} r={3} />
            <text className={styles.lettre} x={ex} y={hauteur - ey}>
              {lettre}
            </text>
          </g>
        ))}
      </svg>
      <table>
        <thead>
          <tr>
            <th>Point</th>
            <th>Connecteur</th>
            <th>Nom imprimé à côté</th>
          </tr>
        </thead>
        <tbody>
          {points.map((p) => (
            <tr key={p.lettre}>
              <td>
                <strong>{p.lettre}</strong>
              </td>
              <td>{p.connecteur}</td>
              <td>{p.imprime}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p>
        Encadrés en bleu, ce que vous brancherez ou retirerez :{' '}
        {aManipuler.map((m) => `${m.reference} (${m.quoi})`).join(', ')}.
      </p>
    </>
  );
}

function Pointes({rouge, noir}: {rouge: string[]; noir: string}): ReactNode {
  const nom = (lettre: string) => `${lettre} (${point(lettre).connecteur}, ${point(lettre).imprime})`;
  return (
    <>
      rouge en {rouge.length > 1 ? `${rouge.join(', ')}, l’un après l’autre` : nom(rouge[0])} ; noire en {nom(noir)}
    </>
  );
}

/** Les contrôles d’une phase, dans l’ordre. */
export function ControlesCarte({cle}: {cle: string}): ReactNode {
  const rang = phases.findIndex((p) => p.cle === cle);
  const phase = phases[rang];
  return (
    <>
      <p>{phase.avant}</p>
      {phase.controles.map((c, i) => (
        <section key={c.cle} className={styles.controle}>
          <h4>
            {rang + 1}.{i + 1} {c.titre}
          </h4>
          {c.gestes.length > 0 && (
            <ol>
              {c.gestes.map((g) => (
                <li key={g}>{g}</li>
              ))}
            </ol>
          )}
          <dl className={styles.mesure}>
            <dt>Pointes</dt>
            <dd>{c.hors_carte ?? <Pointes rouge={c.rouge} noir={c.noir!} />}</dd>
            <dt>Attendu</dt>
            <dd>
              <strong>{c.attendu.texte}</strong>
            </dd>
            <dt>Sinon</dt>
            <dd>{c.si_faux}</dd>
          </dl>
        </section>
      ))}
    </>
  );
}
