import type {ReactNode} from 'react';
import useBaseUrl from '@docusaurus/useBaseUrl';
import fabrication from '@site/static/electronique/fabrication/fabrication.json';
import styles from './carteElectronique.module.css';

// fabrication.json est écrit par electronique/generer.py (electronique/fabrication.py).

const nombre = (x: number, chiffres = 1) => x.toLocaleString('fr-FR', {maximumFractionDigits: chiffres});

const jour = (date: string) =>
  new Date(`${date}T12:00:00`).toLocaleDateString('fr-FR', {day: 'numeric', month: 'long', year: 'numeric'});

// Dans l’ordre de fabrication.fichiers : où chacun se dépose sur le site du fabricant.
const USAGES = [
  ['Le circuit', 'couches et perçages (Gerbers)'],
  ['Les composants', 'la liste à poser (BOM)'],
  ['Les positions', 'où et dans quel sens les poser (CPL)'],
];

/** Les trois fichiers à envoyer tels quels. */
export function FichiersCarte(): ReactNode {
  const dossier = useBaseUrl('/electronique/fabrication/');
  return (
    <ol>
      {fabrication.fichiers.map((nom, i) => (
        <li key={nom}>
          <a href={`${dossier}${nom}`} download>
            <strong>{USAGES[i][0]}</strong>
          </a>{' '}
          : {USAGES[i][1]}, <code>{nom}</code>
        </li>
      ))}
    </ol>
  );
}

/** Ce que les plans du module doivent prévoir. */
export function CotesCarte(): ReactNode {
  const f = fabrication;
  const lignes: [string, string][] = [
    ['Taille', `${nombre(f.largeur_mm)} × ${nombre(f.hauteur_mm)} mm, épaisseur ${nombre(f.epaisseur_mm)} mm`],
    [
      'Trous de vis (M3)',
      f.trous_de_vis.map((v) => `(${nombre(v.x)} ; ${nombre(v.y)})`).join(', ') + ' mm, depuis le coin bas gauche',
    ],
    ['Hauteur au-dessus', `${nombre(f.hauteur_au_dessus_mm)} mm, ESP32-S3 enfiché (estimation)`],
    ['Place à laisser dessous', `${nombre(f.degagement_dessous_mm)} mm, pour les pattes soudées`],
    ['Prises USB de l’ESP32-S3', `au bord ${f.esp32.usb.bord}, entre ${f.esp32.usb.y_mm.map((y) => nombre(y)).join(' et ')} mm du bas`],
  ];
  return (
    <table>
      <tbody>
        {lignes.map(([nom, valeur]) => (
          <tr key={nom}>
            <th>{nom}</th>
            <td>{valeur}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** Où sort chaque connecteur. */
export function BordsCarte(): ReactNode {
  const bords = ['gauche', 'haut', 'droite', 'bas'];
  return (
    <ul>
      {bords.map((bord) => (
        <li key={bord}>
          <strong>Bord {bord}</strong> :{' '}
          {fabrication.connecteurs
            .filter((c) => c.bord === bord)
            .map((c) => `${c.reference} (${c.branche.charAt(0).toLowerCase()}${c.branche.slice(1)})`)
            .join(', ')}
        </li>
      ))}
    </ul>
  );
}

/** La chaleur de chaque pièce de puissance, au pire cas. */
export function ChaleurCarte(): ReactNode {
  const d = fabrication.dissipation;
  return (
    <div className={styles.defilement}>
      <table>
        <thead>
          <tr>
            <th>Pièces</th>
            <th>Pire cas</th>
            <th>Chaleur</th>
            <th>Température</th>
            <th>Maximum</th>
          </tr>
        </thead>
        <tbody>
          {d.pieces.map((p) => (
            <tr key={p.references.join()}>
              <td>{p.references.join(', ')}</td>
              <td>{p.cas}</td>
              <td className={styles.nombre}>{nombre(p.puissance_W, 2)} W</td>
              <td className={styles.nombre}>
                {p.temperature_C} °C{p.estimation && ' (estimation)'}
              </td>
              <td className={styles.nombre}>{p.maximum_C} °C</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Chaque article, son stock et ce qui peut le remplacer. */
export function ArticlesCarte(): ReactNode {
  return (
    <>
      <p>
        Stock lu chez {fabrication.catalogue.fabricant} le {jour(fabrication.catalogue.releve_le)}. À relire avant de
        commander.
      </p>
      <div className={styles.defilement}>
        <table>
          <thead>
            <tr>
              <th>Article</th>
              <th>Modèle</th>
              <th>Pièces</th>
              <th>Stock</th>
              <th>Remplaçant de même forme</th>
            </tr>
          </thead>
          <tbody>
            {fabrication.articles.map((a) => (
              <tr key={a.code}>
                <td>
                  <a href={a.page}>{a.code}</a>
                </td>
                <td>{a.modele}</td>
                <td>{a.references.length > 4 ? `${a.references.length} pièces` : a.references.join(', ')}</td>
                <td className={styles.nombre}>{nombre(a.stock, 0)}</td>
                <td>{a.remplacant ?? '–'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
