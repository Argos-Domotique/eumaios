import {useEffect, useRef, type ReactNode} from 'react';
import clsx from 'clsx';

import styles from './fenetre.module.css';

type Props = {
  titre: string;
  onFermer: () => void;
  /** La taille de la fenêtre. */
  className?: string;
  /** À gauche de la croix : des boutons, un lien. */
  outils?: ReactNode;
  children: ReactNode;
};

/** Une fenêtre par-dessus la page. Échap, la croix ou un clic hors d’elle la ferment. */
export default function Fenetre({titre, onFermer, className, outils, children}: Props): ReactNode {
  const fenetre = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialogue = fenetre.current;
    if (dialogue && !dialogue.open) dialogue.showModal();
  }, []);
  return (
    <dialog
      ref={fenetre}
      className={clsx(styles.fenetre, className)}
      aria-label={titre}
      onClose={onFermer}
      onClick={(e) => e.target === e.currentTarget && onFermer()}>
      <header className={styles.entete}>
        <h3 className={styles.titre}>{titre}</h3>
        <div className={styles.outils}>
          {outils}
          <button type="button" className={styles.fermer} aria-label="Fermer" onClick={onFermer}>
            ×
          </button>
        </div>
      </header>
      {children}
    </dialog>
  );
}
