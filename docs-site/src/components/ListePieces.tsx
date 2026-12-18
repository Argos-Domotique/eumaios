import {useState, type ReactNode} from 'react';
import Link from '@docusaurus/Link';
import chiffrage from '@site/static/distributeur/chiffrage.json';
import Apercu3D from './Apercu3D';
import stylesApercu from './apercu3D.module.css';
import {fourchette} from './donneesComposants';
import {euros, jour, nombre} from './formats';
import styles from './tableauPieces.module.css';

// Porté de thyra (TableauPieces). chiffrage.json est écrit par modele/generer.py
// (modele/distributeur/chiffrage.py).

type Montant = [number, number] | [null, null];
type Ligne = {
  reference: string;
  designation: string;
  article: string;
  vendeur: string;
  quantite_achat: number;
  mesure: string;
  unite_achat: string;
  prix_eur: Montant;
  montant_eur: Montant;
  statut: string;
  date: string;
  lien: string;
  note: string;
  pieces: string[];
};
type Categorie = {nom: string; hors_total: boolean; montant_eur: [number, number]; lignes: Ligne[]};
type Liste = {total_eur: [number, number]; date: string; sans_prix: string[]; categories: Categorie[]};
type Devis = {
  poste: string;
  fabricant: string;
  date: string;
  lien: string;
  total_eur: number;
  pieces: number;
  frais: {nom: string; prix_eur: number}[];
  ne_couvre_pas: string[];
};

const LISTES = {
  distributeur: chiffrage.distributeur as unknown as Liste,
  bloc: chiffrage.bloc as unknown as Liste,
};
const MODELES = {distributeur: '/distributeur/distributeur.glb', bloc: '/distributeur/bloc-de-dosage.glb'};
type Nom = keyof typeof LISTES;

function montant([bas, haut]: Montant): string {
  if (bas === null) return 'sans prix';
  return bas === haut ? euros(bas) : `${euros(bas).slice(0, -2)} à ${euros(haut)}`;
}

const rond = ([bas, haut]: [number, number]) =>
  Math.round(bas) === Math.round(haut) ? `${Math.round(bas)}\u00a0€` : fourchette(bas, haut);

function ecart(liste: Liste): string {
  const [bas, haut] = liste.total_eur.map((t) => t - chiffrage.repere_eur) as [number, number];
  if (bas > 0) return `${rond([bas, haut])} au-dessus`;
  return haut > 0 ? `de ${Math.round(-bas)}\u00a0€ en dessous à ${Math.round(haut)}\u00a0€ au-dessus` : `${rond([-haut, -bas])} en dessous`;
}

/** Les deux totaux, poste par poste, face au repère. */
export function TotauxPieces(): ReactNode {
  const {distributeur, bloc} = LISTES;
  const postes = distributeur.categories.filter((c) => !c.hors_total);
  const duBloc = (nom: string) => bloc.categories.find((c) => c.nom === nom)?.montant_eur;
  return (
    <div className={`${styles.defilement} ${styles.totaux}`}>
      <table>
        <thead>
          <tr>
            <th>Poste</th>
            <th>Distributeur complet</th>
            <th>Bloc de dosage seul</th>
          </tr>
        </thead>
        <tbody>
          {postes.map((c) => {
            const part = duBloc(c.nom);
            return (
              <tr key={c.nom}>
                <td>
                  {c.nom}
                  {c.lignes.some((l) => l.prix_eur[0] === null) && ', sans la cuve'}
                </td>
                <td className={styles.nombre}>{rond(c.montant_eur)}</td>
                <td className={styles.nombre}>{part ? rond(part) : '—'}</td>
              </tr>
            );
          })}
        </tbody>
        <tfoot>
          <tr>
            <th scope="row">Total</th>
            {[distributeur, bloc].map((liste, i) => (
              <td key={i} className={styles.nombre}>
                <strong>{rond(liste.total_eur)}</strong>
                {liste.sans_prix.length > 0 && ', partiel'}
              </td>
            ))}
          </tr>
          <tr>
            <th scope="row">Face au repère de {nombre(chiffrage.repere_eur)}&nbsp;€</th>
            <td className={styles.nombre}>{ecart(distributeur)}</td>
            <td className={styles.nombre}>{ecart(bloc)}</td>
          </tr>
        </tfoot>
      </table>
    </div>
  );
}

const POSTES: Record<string, string> = {impression: 'Les pièces imprimées', bois: 'Le bois découpé'};

/** Chaque devis de fabricant (modele/devis.json) : son montant, sa date et ce qu’il ne couvre pas. */
export function DevisFabricants(): ReactNode {
  return (
    <>
      {(chiffrage.devis as Devis[]).map((d) => (
        <section key={d.poste}>
          <p>
            <strong>{POSTES[d.poste] ?? d.poste}</strong> :{' '}
            <a href={d.lien} target="_blank" rel="noopener noreferrer">
              {d.fabricant}
            </a>
            , {d.pieces} fichiers, {euros(d.total_eur)} TTC le {jour(d.date)}, dont{' '}
            {d.frais.map((f) => (f.prix_eur ? `${f.nom.toLowerCase()} ${euros(f.prix_eur)}` : f.nom.toLowerCase())).join(', ')}.
          </p>
          <p>Ce devis ne couvre pas :</p>
          <ul>
            {d.ne_couvre_pas.map((t) => (
              <li key={t}>{t}</li>
            ))}
          </ul>
        </section>
      ))}
    </>
  );
}

function Repere({l, categorie}: {l: Ligne; categorie: string}): ReactNode {
  const repere = <code>{l.reference}</code>;
  return categorie === 'Quincaillerie' ? (
    <Link to={`/docs/distributeur/catalogue-de-quincaillerie#fiche-${l.reference}`} title="Sa fiche dans le catalogue">
      {repere}
    </Link>
  ) : (
    repere
  );
}

function Tableau({c, onVoir}: {c: Categorie; onVoir: (l: Ligne) => void}): ReactNode {
  const vues = c.lignes.some((l) => l.pieces.length);
  return (
    <div className={styles.defilement}>
      <table>
        <thead>
          <tr>
            <th>À quoi ça sert</th>
            <th>Article</th>
            <th>Achat</th>
            <th>Montant TTC</th>
            <th>D’où vient le prix</th>
            <th>Vendeur</th>
            {vues && <th>3D</th>}
          </tr>
        </thead>
        <tbody>
          {c.lignes.map((l) => (
            <tr key={l.reference} className={l.statut ? undefined : styles.sansPrix}>
              <td>
                {l.designation}
                <div>
                  <Repere l={l} categorie={c.nom} />
                </div>
              </td>
              <td>
                {l.article}
                {l.note && <div className={styles.note}>{l.note}</div>}
              </td>
              <td className={styles.nombre}>
                {nombre(l.quantite_achat)}
                {l.unite_achat === l.mesure ? ' ' : ' × '}
                {l.unite_achat}
              </td>
              <td className={styles.nombre}>{montant(l.montant_eur)}</td>
              <td>
                {l.statut || 'sur devis, à demander'}
                <div className={`${styles.note} ${styles.nombre}`}>{jour(l.date)}</div>
              </td>
              <td>
                {l.lien ? (
                  <a href={l.lien} target="_blank" rel="noopener noreferrer">
                    {l.vendeur}
                  </a>
                ) : (
                  l.vendeur
                )}
              </td>
              {vues && (
                <td>
                  {l.pieces.length > 0 && (
                    <button
                      type="button"
                      className={stylesApercu.bouton}
                      aria-label={`Voir en 3D : ${l.pieces[0]}`}
                      onClick={() => onVoir(l)}>
                      Voir
                    </button>
                  )}
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Une liste d’achat, une partie repliée par poste ; « Voir » montre la première pièce de la ligne. */
export default function ListePieces({liste}: {liste: Nom}): ReactNode {
  const {total_eur, sans_prix, categories, date} = LISTES[liste];
  const [choix, setChoix] = useState<Ligne | null>(null);
  return (
    <>
      <p className={styles.total}>
        {sans_prix.length > 0 ? 'Total partiel' : 'Total'} : {rond(total_eur)} TTC, livraisons comprises. Prix le plus
        ancien : {jour(date)}.{sans_prix.length > 0 && <> À ajouter, sans prix connu : {sans_prix.join(', ')}.</>}
      </p>
      {categories.map((c) => (
        <details key={c.nom}>
          <summary>
            {c.nom}
            {c.hors_total && ', hors du total'} : {c.lignes.length} lignes, {rond(c.montant_eur)}
            {c.lignes.some((l) => !l.statut) && ', dont une sans prix'}
          </summary>
          <Tableau c={c} onVoir={setChoix} />
        </details>
      ))}
      {choix && (
        <Apercu3D
          src={MODELES[liste]}
          titre={choix.pieces[0]}
          garder={(d) => d.designation === choix.pieces[0]}
          onFermer={() => setChoix(null)}>
          <dl className={stylesApercu.fiche}>
            <dt>Article</dt>
            <dd>{choix.article}</dd>
            <dt>Montant</dt>
            <dd>{montant(choix.montant_eur)}</dd>
            {choix.pieces.length > 1 && (
              <>
                <dt>Sert aussi à</dt>
                <dd>{choix.pieces.slice(1).join(', ')}</dd>
              </>
            )}
          </dl>
        </Apercu3D>
      )}
    </>
  );
}
