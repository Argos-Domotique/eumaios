import {useState, type ReactNode} from 'react';
import useBrokenLinks from '@docusaurus/useBrokenLinks';
import fiches from '@site/static/distributeur/catalogue.json';
import Apercu3D from './Apercu3D';
import stylesApercu from './apercu3D.module.css';
import styles from './catalogueQuincaillerie.module.css';
import VuePiece from './VuePiece';

// Porté de thyra. Les fiches sont écrites par modele/generer.py (modele/distributeur/catalogue.py) ;
// le modèle 3D de chacune est un nœud de catalogue.glb.
type Fiche = (typeof fiches)[number];
const MODELES = '/distributeur/catalogue.glb';

function Article({f, onVoir}: {f: Fiche; onVoir: () => void}): ReactNode {
  return (
    <section id={`fiche-${f.reference}`} className={styles.fiche}>
      <header className={styles.entete}>
        <h3 className={styles.titre}>{f.designation}</h3>
        <code>{f.reference}</code>
        <button
          type="button"
          className={stylesApercu.bouton}
          aria-label={`Voir en grand : ${f.designation}`}
          onClick={onVoir}>
          Voir en grand
        </button>
      </header>
      <div className={styles.corps}>
        <VuePiece src={MODELES} titre={f.designation} garder={(d) => d.reference === f.reference} />
        <dl className={styles.champs}>
          <dt>Cotes</dt>
          <dd>
            <ul className={styles.cotes}>
              {f.cotes.map((c) => (
                <li key={c.cote}>
                  {c.cote} : {c.valeur}
                </li>
              ))}
            </ul>
          </dd>
          <dt>Il en faut</dt>
          <dd>
            {f.besoin} : {f.pieces}
          </dd>
          <dt>Matière</dt>
          <dd>{f.matiere}</dd>
          <dt>Norme</dt>
          <dd>{f.norme}</dd>
          <dt>Mots à chercher</dt>
          <dd>
            <code>{f.recherche}</code>
          </dd>
          <dt>Article cité</dt>
          <dd>
            {f.lien ? (
              <>
                <a href={f.lien} target="_blank" rel="noopener noreferrer">
                  {f.article}
                </a>
                , {f.vendeur}, par {f.conditionnement}
              </>
            ) : (
              'Aucun vendeur retenu : prix estimé'
            )}
          </dd>
        </dl>
      </div>
    </section>
  );
}

/** Une fiche par article, à l’ancre « #fiche-<repère> » que donne la liste des pièces. */
export default function CatalogueQuincaillerie(): ReactNode {
  const [choix, setChoix] = useState<Fiche | null>(null);
  const liens = useBrokenLinks();
  fiches.forEach((f) => liens.collectAnchor(`fiche-${f.reference}`));
  return (
    <>
      {fiches.map((f) => (
        <Article key={f.reference} f={f} onVoir={() => setChoix(f)} />
      ))}
      {choix && (
        <Apercu3D
          src={MODELES}
          titre={choix.designation}
          garder={(d) => d.reference === choix.reference}
          onFermer={() => setChoix(null)}>
          <dl className={stylesApercu.fiche}>
            {choix.cotes.map((c) => (
              <div key={c.cote}>
                <dt>{c.cote}</dt>
                <dd>{c.valeur}</dd>
              </div>
            ))}
            <dt>Matière</dt>
            <dd>{choix.matiere}</dd>
            <dt>Norme</dt>
            <dd>{choix.norme}</dd>
          </dl>
        </Apercu3D>
      )}
    </>
  );
}
