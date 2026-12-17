/**
 * La notice « Monter le distributeur », une sous-étape à la fois. Portée de thyra.
 *
 * Les étapes sont écrites par modele/generer.py (distributeur/notice.py), avec une image SVG
 * par sous-étape et la notice à imprimer (distributeur/notice_pdf.py), sous static/distributeur/.
 */
import {useState, type ReactNode} from 'react';
import Link from '@docusaurus/Link';
import useBaseUrl from '@docusaurus/useBaseUrl';
import chiffrage from '@site/static/distributeur/chiffrage.json';
import notice from '@site/static/distributeur/notice.json';

import VuePiece from './VuePiece';
import styles from './noticeMontage.module.css';

type Etape = (typeof notice)['etapes'][number];
type SousEtape = Etape['sous_etapes'][number];

const BLOC_3D = '/distributeur/bloc-de-dosage.glb';
const MEUBLE_3D = '/distributeur/distributeur.glb';
const CATALOGUE_3D = '/distributeur/catalogue.glb';
const FICHES = '/docs/distributeur/catalogue-de-quincaillerie#fiche-';

const PAGES = notice.etapes.flatMap((etape) => etape.sous_etapes.map((sous) => ({etape, sous})));

// Array.from, pas [...new Set()] : le code envoyé au navigateur le traduit en un tableau d’un seul Set.
const PARTIES = Array.from(new Set(notice.etapes.map((e) => e.partie)));

// La page d’achat de chaque repère : la même que dans la liste des pièces.
const ACHATS = new Map(
  chiffrage.distributeur.categories
    .flatMap((c) => c.lignes)
    .filter((l) => l.lien)
    .map((l) => [l.reference, {lien: l.lien, vendeur: l.vendeur}]),
);

/** Le nom d’une pièce ou d’un article : un lien vers sa page d’achat, s’il y en a une. */
function NomAchat({nom, reference}: {nom: string; reference?: string}): ReactNode {
  const achat = reference ? ACHATS.get(reference) : undefined;
  if (!achat) return <strong>{nom}</strong>;
  return (
    <a className={styles.nom} href={achat.lien} target="_blank" rel="noopener noreferrer" title={`Chez ${achat.vendeur}`}>
      {nom}
    </a>
  );
}

function Pieces({pieces}: {pieces: SousEtape['pieces']}): ReactNode {
  if (!pieces.length) return null;
  return (
    <>
      <h4 className={styles.titreListe}>Pièces</h4>
      <ul className={styles.cartes}>
        {pieces.map((p) => (
          <li key={p.designation} className={styles.carte}>
            <VuePiece src={p.du_bloc ? BLOC_3D : MEUBLE_3D} titre={p.designation} garder={(d) => d.designation === p.designation} />
            <div className={styles.legende}>
              <NomAchat nom={p.designation} reference={p.references[0]} />{' '}
              <span className={styles.quantite}>× {p.quantite}</span>
              <div className={styles.section}>{p.section}</div>
            </div>
          </li>
        ))}
      </ul>
    </>
  );
}

function Visserie({visserie}: {visserie: SousEtape['visserie']}): ReactNode {
  if (!visserie.length) return null;
  return (
    <>
      <h4 className={styles.titreListe}>Visserie</h4>
      <ul className={styles.cartes}>
        {visserie.map((q) => (
          <li key={q.reference} className={styles.carte}>
            <VuePiece src={CATALOGUE_3D} titre={q.article} garder={(d) => d.reference === q.reference} />
            <div className={styles.legende}>
              <NomAchat nom={q.article} reference={q.reference} />{' '}
              <span className={styles.quantite}>× {q.quantite}</span>
              <div>
                Repère{' '}
                <Link to={`${FICHES}${q.reference}`} title="Sa fiche dans le catalogue">
                  <code>{q.reference}</code>
                </Link>
              </div>
            </div>
          </li>
        ))}
      </ul>
    </>
  );
}

/** Le texte des cotes, sous les numéros violets de l’image : lisible sur un téléphone. */
function Cotes({cotes}: {cotes: string[]}): ReactNode {
  if (!cotes.length) return null;
  return (
    <>
      <h4 className={styles.titreListe}>Cotes</h4>
      <ol className={styles.cotes}>
        {cotes.map((c) => {
          const [objet, ...reste] = c.split(' : ');
          return (
            <li key={c}>
              <span>
                <strong>{objet}</strong> : {reste.join(' : ')}
              </span>
            </li>
          );
        })}
      </ol>
    </>
  );
}

function Textes({titre, textes}: {titre: string; textes: string[]}): ReactNode {
  if (!textes.length) return null;
  return (
    <>
      <h4 className={styles.titreListe}>{titre}</h4>
      <ul className={styles.consignes}>
        {textes.map((t) => (
          <li key={t}>{t}</li>
        ))}
      </ul>
    </>
  );
}

/** La colle, la peinture… et leurs temps de séchage, avec la page où on les a lus. */
function Fournitures({fournitures}: {fournitures: SousEtape['fournitures']}): ReactNode {
  if (!fournitures.length) return null;
  return (
    <>
      <h4 className={styles.titreListe}>Fournitures</h4>
      <ul className={styles.consignes}>
        {fournitures.map((f) => (
          <li key={f.reference}>
            <NomAchat nom={f.article} reference={f.reference} />, {f.usage}
            {f.sechage && (
              <div className={styles.section}>
                Séchage : {f.sechage}.{' '}
                <a href={f.lien_sechage} target="_blank" rel="noopener noreferrer">
                  Source
                </a>
              </div>
            )}
          </li>
        ))}
      </ul>
    </>
  );
}

/** Une sous-étape : son image, ses consignes, ses cotes, ses câbles, ses pièces et sa visserie. */
function EtapeNotice({etape, sous}: {etape: Etape; sous: SousEtape}): ReactNode {
  const src = useBaseUrl(`/distributeur/${sous.image}`);
  return (
    <section className={styles.etape}>
      <h3 className={styles.titre}>
        <span className={styles.numero}>{etape.numero}</span> {etape.titre}
      </h3>
      <p className={styles.sousTitre}>
        {etape.numero}.{sous.numero} — {sous.titre}
      </p>
      <a href={src} target="_blank" rel="noopener" title="Ouvrir l’image en grand">
        <img
          className={styles.image}
          src={src}
          width={1000}
          height={600}
          alt={`Étape ${etape.numero}.${sous.numero} : ${sous.titre}`}
        />
      </a>
      {etape.reprend.length > 0 && sous.numero === 1 && (
        <p>
          Reprend ce qui a été monté à part {etape.reprend.length > 1 ? 'aux étapes' : 'à l’étape'}{' '}
          {etape.reprend.join(', ')}.
        </p>
      )}
      <ol className={styles.consignes}>
        {sous.consignes.map((c) => (
          <li key={c}>{c}</li>
        ))}
      </ol>
      <Cotes cotes={sous.cotes} />
      <Textes titre="Câbles" textes={sous.cables} />
      <Pieces pieces={sous.pieces} />
      <Visserie visserie={sous.visserie} />
      <Fournitures fournitures={sous.fournitures} />
    </section>
  );
}

/**
 * Les étapes, une sous-étape à la fois. Les boutons sont au-dessus de l’image : ils restent à
 * la même place d’une sous-étape à l’autre.
 */
export function Etapes(): ReactNode {
  const [indice, setIndice] = useState(0);
  const derniere = PAGES.length - 1;
  const {etape, sous} = PAGES[indice];
  const aller = (i: number) => setIndice(Math.min(derniere, Math.max(0, i)));
  return (
    <div>
      <label className={styles.choix}>
        Aller à l’étape{' '}
        <select
          value={etape.numero}
          onChange={(e) => aller(PAGES.findIndex((p) => p.etape.numero === Number(e.target.value)))}>
          {PARTIES.map((partie) => (
            <optgroup key={partie} label={partie}>
              {notice.etapes
                .filter((e) => e.partie === partie)
                .map((e) => (
                  <option key={e.numero} value={e.numero}>
                    {e.numero}. {e.titre}
                  </option>
                ))}
            </optgroup>
          ))}
        </select>
      </label>
      <nav className={styles.navigation} aria-label="Étapes de montage">
        <button
          type="button"
          className="button button--secondary"
          aria-label="Étape précédente"
          disabled={indice <= 0}
          onClick={() => aller(indice - 1)}>
          ‹ Précédent
        </button>
        <span className={styles.position} aria-live="polite">
          Étape {etape.numero} sur {notice.etapes.length} · {sous.numero}/{etape.sous_etapes.length}
        </span>
        <button
          type="button"
          className="button button--primary"
          aria-label="Étape suivante"
          disabled={indice >= derniere}
          onClick={() => aller(indice + 1)}>
          Suivant ›
        </button>
      </nav>
      <EtapeNotice etape={etape} sous={sous} />
    </div>
  );
}

/** Le lien vers la même notice, à imprimer. */
export function TelechargerNotice(): ReactNode {
  return (
    <p>
      <a href={useBaseUrl('/distributeur/notice-de-montage.pdf')} target="_blank" rel="noopener">
        Notice de montage du distributeur (PDF, A4)
      </a>{' '}
      : {notice.etapes.length} étapes, {PAGES.length} sous-étapes.
    </p>
  );
}
