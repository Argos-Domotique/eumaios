import {useState, type ReactNode} from 'react';
import Link from '@docusaurus/Link';
import useBaseUrl from '@docusaurus/useBaseUrl';
import tutoriel from './commanderCartes.json';
import notice from './noticeMontage.module.css';
import styles from './commanderPasAPas.module.css';

// Porté de thyra. Le texte, les réglages et les montants relevés sont dans commanderCartes.json ;
// les captures du site du fabricant, sous static/img/commande/.

type Ecran = {
  titre: string;
  sur_le_site: boolean;
  verifie: boolean;
  image?: string;
  capture_du?: string;
  alt?: string;
  texte?: string;
  bloc?: string;
  gestes?: string[];
  notes?: string[];
  reglages?: string[][];
  mots?: string[][];
};
type Etape = {titre: string; ecrans: Ecran[]};

const ETAPES = tutoriel.etapes as Etape[];
const PAGES = ETAPES.flatMap((e, i) => e.ecrans.map((ecran, j) => ({etape: e, numero: i + 1, ecran, rang: j + 1})));

const date = (iso: string) => iso.split('-').reverse().join('/');
const euros = (x: number) =>
  `${x.toLocaleString('fr-FR', {minimumFractionDigits: 2, maximumFractionDigits: 2})} €`;

/** Le texte du JSON : **gras**, `fichier` et [lien](adresse). */
function Texte({children}: {children: string}): ReactNode {
  return children.split(/(\*\*.+?\*\*|`.+?`|\[.+?\]\(.+?\))/).map((bout, i) => {
    if (bout.startsWith('**')) return <strong key={i}>{bout.slice(2, -2)}</strong>;
    if (bout.startsWith('`')) return <code key={i}>{bout.slice(1, -1)}</code>;
    const lien = /^\[(.+)\]\((.+)\)$/.exec(bout);
    return lien ? (
      <Link key={i} to={lien[2]}>
        {lien[1]}
      </Link>
    ) : (
      bout
    );
  });
}

const {releve} = tutoriel;
const enEuros = (usd: number) => usd / releve.euro_en_dollars;
const dollars = (usd: number) => `${usd.toLocaleString('fr-FR', {minimumFractionDigits: 2})} $`;
/** Le moins cher des envois relevés : celui que le guide fait choisir. */
const retenu = releve.paiements.reduce((a, b) => (b.total_usd < a.total_usd ? b : a));
const ecart = enEuros(retenu.total_usd) - releve.repere_eur;

/** Le prix à attendre, avant de commencer. */
function Budget(): ReactNode {
  return (
    <p>
      Budget : environ <strong>{euros(enEuros(retenu.total_usd))}</strong> pour {releve.cartes} cartes livrées, port et
      TVA compris, le {date(releve.date)}.
    </p>
  );
}

/** Le panier relevé sur le site, poste par poste, et l’écart avec le repère. */
export function DevisCarte(): ReactNode {
  const {paiements} = releve;
  const commun = (usd: number) => paiements.map(() => usd);
  const lignes: [string, number[]][] = [
    ...releve.postes.map((p): [string, number[]] => [p.nom, commun(p.usd)]),
    ['Port (Shipping Estimate)', paiements.map((p) => p.port_usd)],
    ['TVA (Value-Added Tax)', paiements.map((p) => p.tva_usd)],
    ['Douane : frais européens (Union Handling Fee)', paiements.map((p) => p.frais_europeens_usd)],
    ['Avance des taxes par le transporteur (Disbursement Fee)', paiements.map((p) => p.avance_usd)],
  ];
  return (
    <>
      <p>
        <strong>
          {euros(enEuros(retenu.total_usd))} pour {releve.cartes} cartes livrées
        </strong>
        , soit {euros(Math.abs(ecart))} {ecart > 0 ? 'de plus' : 'de moins'} que le repère de {releve.repere_eur} €. Lu
        chez JLCPCB le {date(releve.date)}, juste avant de payer, pour une livraison en France et sans bon d’achat.
      </p>
      <div className={styles.defilement}>
        <table>
          <thead>
            <tr>
              <th>Pour {releve.cartes} cartes</th>
              {paiements.map((p) => (
                <th key={p.transporteur}>{p.transporteur}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {lignes.map(([nom, montants]) => (
              <tr key={nom}>
                <td>{nom}</td>
                {montants.map((usd, i) => (
                  <td key={paiements[i].transporteur} className={styles.nombre}>
                    {euros(enEuros(usd))}
                  </td>
                ))}
              </tr>
            ))}
            <tr>
              <th>Total à payer (Grand Total)</th>
              {paiements.map((p) => (
                <td key={p.transporteur} className={styles.nombre}>
                  <strong>{euros(enEuros(p.total_usd))}</strong> ({dollars(p.total_usd)})
                </td>
              ))}
            </tr>
          </tbody>
        </table>
      </div>
      <p>
        1 € = {releve.euro_en_dollars.toLocaleString('fr-FR', {maximumFractionDigits: 4})} $, cours de la Banque
        centrale européenne du {date(releve.euro_du)}.
      </p>
      <p>Ce que ce devis ne sait pas :</p>
      <ul>
        {releve.inconnus.map((i) => (
          <li key={i}>{i}</li>
        ))}
      </ul>
    </>
  );
}

const BLOCS: Record<string, () => ReactNode> = {budget: Budget};

function Capture({image, alt, du}: {image: string; alt: string; du: string}): ReactNode {
  const src = useBaseUrl(`/img/commande/${image}.webp`);
  return (
    <figure className={styles.capture}>
      <a href={src} target="_blank" rel="noopener" title="Agrandir la capture">
        <img className={notice.image} src={src} alt={alt} />
      </a>
      <figcaption>
        Capture du site de JLCPCB, le {date(du)}. Cliquer pour agrandir.
      </figcaption>
    </figure>
  );
}

function VueEcran({ecran}: {ecran: Ecran}): ReactNode {
  const Bloc = ecran.bloc ? BLOCS[ecran.bloc] : undefined;
  return (
    <>
      {!ecran.verifie && (
        <p className={styles.nonVerifie}>
          <strong>Non vérifié</strong> : nous n’avons rien payé, donc pas vu cette partie se dérouler.
        </p>
      )}
      {ecran.texte && (
        <p>
          <Texte>{ecran.texte}</Texte>
        </p>
      )}
      {ecran.image && (
        <Capture image={ecran.image} alt={ecran.alt ?? ''} du={ecran.capture_du ?? tutoriel.captures_du} />
      )}
      {ecran.gestes && (
        <ol className={notice.consignes}>
          {ecran.gestes.map((g) => (
            <li key={g}>
              <Texte>{g}</Texte>
            </li>
          ))}
        </ol>
      )}
      {ecran.notes && (
        <ul className={notice.consignes}>
          {ecran.notes.map((n) => (
            <li key={n}>
              <Texte>{n}</Texte>
            </li>
          ))}
        </ul>
      )}
      {Bloc && <Bloc />}
      {ecran.reglages && (
        <>
          <h4>Chaque réglage de cet écran</h4>
          <div className={styles.defilement}>
            <table>
              <thead>
                <tr>
                  <th>Réglage</th>
                  <th>Que mettre</th>
                  <th>Ce que c’est</th>
                </tr>
              </thead>
              <tbody>
                {ecran.reglages.map(([nom, valeur, sens]) => (
                  <tr key={nom}>
                    <td>{nom}</td>
                    <td>{valeur.startsWith('Ne pas toucher') ? valeur : <strong>{valeur}</strong>}</td>
                    <td>{sens}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
      {ecran.mots && (
        <details>
          <summary>Les mots de cet écran, expliqués</summary>
          <dl className={styles.mots}>
            {ecran.mots.map(([mot, sens]) => (
              <div key={mot}>
                <dt>{mot}</dt>
                <dd>{sens}</dd>
              </div>
            ))}
          </dl>
        </details>
      )}
    </>
  );
}

/**
 * Commander la carte, un écran à la fois, comme la notice
 * de montage de thyra : la barre est au-dessus, les boutons ne bougent pas d’un écran à
 * l’autre. La liste déroulante mène droit à une étape, pour s’y remettre.
 */
export default function CommanderPasAPas(): ReactNode {
  const [indice, setIndice] = useState(0);
  const {etape, numero, ecran, rang} = PAGES[indice];
  const derniere = PAGES.length - 1;
  const aller = (pas: number) => setIndice((i) => Math.min(derniere, Math.max(0, i + pas)));
  return (
    <div>
      <nav className={notice.navigation} aria-label="Étapes de la commande">
        <button
          type="button"
          className="button button--secondary"
          aria-label="Écran précédent"
          disabled={indice <= 0}
          onClick={() => aller(-1)}>
          ‹ Précédent
        </button>
        <span className={notice.position} aria-live="polite">
          Étape {numero} sur {ETAPES.length} · {rang}/{etape.ecrans.length}
        </span>
        <button
          type="button"
          className="button button--primary"
          aria-label="Écran suivant"
          disabled={indice >= derniere}
          onClick={() => aller(1)}>
          Suivant ›
        </button>
      </nav>
      <label className={styles.choix}>
        Aller à l’étape{' '}
        <select
          value={numero}
          onChange={(e) => setIndice(PAGES.findIndex((p) => p.numero === Number(e.target.value)))}>
          {ETAPES.map((e, i) => (
            <option key={e.titre} value={i + 1}>
              {i + 1}. {e.titre}
            </option>
          ))}
        </select>
      </label>
      <section className={notice.etape}>
        <h3 className={notice.titre}>
          <span className={notice.numero}>{numero}</span> {etape.titre}
        </h3>
        <p className={notice.sousTitre}>{ecran.titre}</p>
        {/* La clé referme « Les mots de cet écran » en changeant d’écran. */}
        <VueEcran key={indice} ecran={ecran} />
      </section>
    </div>
  );
}
