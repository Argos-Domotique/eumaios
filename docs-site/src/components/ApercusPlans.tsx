import {useEffect, useRef, useState, type ReactNode} from 'react';
import useBaseUrl from '@docusaurus/useBaseUrl';
import fabrication from '@site/static/distributeur/fabrication/fabrication.json';
import styles from './apercusPlans.module.css';

// Les aperçus sont écrits par modele/generer.py (modele/distributeur/planches.py) à
// côté de chaque PDF : la même page A3, en SVG. Les titres viennent du modèle, dans
// fabrication.json : une planche ajoutée apparaît ici sans rien changer. Porté de thyra.
const PLANCHES = Object.entries(fabrication.planches);

const ZOOMS = [1, 2, 3];

type Plan = {titre: string; apercu: string; pdf: string};

function Agrandi({plan, onFermer}: {plan: Plan; onFermer: () => void}): ReactNode {
  const fenetre = useRef<HTMLDialogElement>(null);
  const [zoom, setZoom] = useState(1);
  useEffect(() => {
    const dialogue = fenetre.current;
    if (dialogue && !dialogue.open) dialogue.showModal();
  }, []);
  return (
    <dialog
      ref={fenetre}
      className={styles.fenetre}
      aria-label={plan.titre}
      onClose={onFermer}
      onClick={(e) => e.target === e.currentTarget && onFermer()}>
      <header className={styles.entete}>
        <h3 className={styles.titre}>{plan.titre}</h3>
        <div className={styles.outils}>
          {ZOOMS.map((z) => (
            <button
              key={z}
              type="button"
              className={styles.bouton}
              aria-pressed={zoom === z}
              onClick={() => setZoom(z)}>
              {`× ${z}`}
            </button>
          ))}
          <a className={styles.bouton} href={plan.pdf} target="_blank" rel="noopener">
            PDF
          </a>
          <button type="button" className={styles.fermer} aria-label="Fermer" onClick={onFermer}>
            ×
          </button>
        </div>
      </header>
      <div className={styles.defilement}>
        <img src={plan.apercu} alt={plan.titre} style={{width: `${zoom * 100}%`}} className={styles.agrandi} />
      </div>
    </dialog>
  );
}

function Apercu({plan}: {plan: Plan}): ReactNode {
  const [ouvert, setOuvert] = useState(false);
  return (
    <figure className={styles.plan}>
      <button
        type="button"
        className={styles.vignette}
        title="Agrandir le plan"
        onClick={() => setOuvert(true)}>
        <img src={plan.apercu} alt={plan.titre} loading="lazy" />
      </button>
      <figcaption className={styles.legende}>
        <strong>{plan.titre}</strong>
        <span className={styles.liens}>
          <button type="button" className={styles.bouton} onClick={() => setOuvert(true)}>
            Agrandir
          </button>
          <a className={styles.bouton} href={plan.pdf} target="_blank" rel="noopener">
            Ouvrir le PDF
          </a>
        </span>
      </figcaption>
      {ouvert && <Agrandi plan={plan} onFermer={() => setOuvert(false)} />}
    </figure>
  );
}

/**
 * Chaque plan A3 en aperçu dans la page : un clic l’agrandit (à la largeur de
 * l’écran, × 2, × 3), le lien ouvre son PDF.
 */
export default function ApercusPlans(): ReactNode {
  const base = useBaseUrl('/distributeur/');
  return (
    <div className={styles.plans}>
      {PLANCHES.map(([cle, titre], i) => (
        <Apercu
          key={cle}
          plan={{
            titre: `${i + 1}/${PLANCHES.length} ${titre}`,
            apercu: `${base}plan-${cle}.svg`,
            pdf: `${base}plan-${cle}.pdf`,
          }}
        />
      ))}
    </div>
  );
}
