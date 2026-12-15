import type {ReactNode} from 'react';
import carte from '@site/static/electronique/carte.json';
import styles from './carteElectronique.module.css';

// carte.json est écrit par electronique/generer.py depuis electronique/carte.py.

const nombre = (x: number, chiffres = 2) =>
  x.toLocaleString('fr-FR', {maximumFractionDigits: chiffres});

const pourcent = (x: number) => `${nombre(x * 100, 0)} %`;

const duree = (jours: number) => `${nombre(jours, 1)} ${jours < 2 ? 'jour' : 'jours'}`;

const jour = (date: string) =>
  new Date(`${date}T12:00:00`).toLocaleDateString('fr-FR', {day: 'numeric', month: 'long', year: 'numeric'});

type Plage = {nominal: number; mini: number; maxi: number};

const entre = (p: Plage, unite: string, chiffres = 2) =>
  `${nombre(p.mini, chiffres)} à ${nombre(p.maxi, chiffres)} ${unite}`;

function Defilement({children}: {children: ReactNode}): ReactNode {
  return <div className={styles.defilement}>{children}</div>;
}

/** Ce qui se branche sur la carte, et dans quel sens. */
export function Connecteurs(): ReactNode {
  return (
    <Defilement>
      <table>
        <thead>
          <tr>
            <th>Repère</th>
            <th>Ce qui s’y branche</th>
            <th>Pièce</th>
            <th>Ce que la carte fournit</th>
            <th>Sens</th>
          </tr>
        </thead>
        <tbody>
          {carte.connecteurs.map((c) => (
            <tr key={c.reference}>
              <td>{c.reference}</td>
              <td>{c.branche}</td>
              <td>{c.pieces.length ? c.pieces.join(' ou ') : '–'}</td>
              <td>{c.fournit ? c.fournit.texte : '–'}</td>
              <td>{c.sens}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Defilement>
  );
}

/** Les réglages de charge et leurs extrêmes, tolérances comprises. */
export function Charge(): ReactNode {
  const c = carte.charge;
  const lignes: [string, string, string][] = [
    ['Tension sans cavalier', `${nombre(c.sans_cavalier_V.nominal, 1)} V`, entre(c.sans_cavalier_V, 'V')],
    ['Tension avec le cavalier, LiFePO4 seulement', `${nombre(c.avec_cavalier_V.nominal, 1)} V`, entre(c.avec_cavalier_V, 'V')],
    ['Courant', `${nombre(c.courant_A.nominal, 1)} A`, entre(c.courant_A, 'A')],
    ['Pas de charge au-dessous de', `${nombre(c.froid_C.nominal, 0)} °C`, entre(c.froid_C, '°C', 0)],
    ['Pas de charge au-dessus de', `${nombre(c.chaud_C.nominal, 0)} °C`, entre(c.chaud_C, '°C', 0)],
    ['Coupure de la batterie', `${nombre(carte.coupure_basse.coupure_V.nominal, 1)} V`, entre(carte.coupure_basse.coupure_V, 'V')],
    ['Remise en marche', `${nombre(carte.coupure_basse.remise_V.nominal, 1)} V`, entre(carte.coupure_basse.remise_V, 'V')],
  ];
  return (
    <Defilement>
      <table>
        <thead>
          <tr>
            <th>Réglage</th>
            <th>Prévu</th>
            <th>Au pire cas</th>
          </tr>
        </thead>
        <tbody>
          {lignes.map(([nom, prevu, pire]) => (
            <tr key={nom}>
              <td>{nom}</td>
              <td className={styles.nombre}>{prevu}</td>
              <td className={styles.nombre}>{pire}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Defilement>
  );
}

/** Les trois tensions que la carte fabrique. */
export function Tensions(): ReactNode {
  return (
    <Defilement>
      <table>
        <thead>
          <tr>
            <th>Tension</th>
            <th>Pour</th>
            <th>Au pire cas</th>
            <th>Courant disponible</th>
          </tr>
        </thead>
        <tbody>
          {carte.tensions.map((t) => (
            <tr key={t.nom}>
              <td>{t.nom}</td>
              <td>{t.usage}</td>
              <td className={styles.nombre}>{entre(t.tension_V, 'V')}</td>
              <td className={styles.nombre}>{nombre(t.courant_A, 1)} A</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Defilement>
  );
}

/** Ce que le bloc secteur doit fournir, avec 2 A puis 3 A pour le doseur. */
export function BilanPuissance(): ReactNode {
  const [deux, trois] = carte.bilan.sans_cavalier;
  return (
    <Defilement>
      <table>
        <thead>
          <tr>
            <th>Ce qui consomme (estimation)</th>
            <th>Doseur à 2 A</th>
            <th>Doseur à 3 A</th>
          </tr>
        </thead>
        <tbody>
          {deux.postes.map((p, i) => (
            <tr key={p.poste}>
              <td>{p.poste}</td>
              <td className={styles.nombre}>{nombre(p.puissance_W, 1)} W</td>
              <td className={styles.nombre}>{nombre(trois.postes[i].puissance_W, 1)} W</td>
            </tr>
          ))}
          <tr>
            <td>
              <strong>Total</strong>
            </td>
            <td className={styles.nombre}>
              <strong>{nombre(deux.total_W, 1)} W</strong>
            </td>
            <td className={styles.nombre}>
              <strong>{nombre(trois.total_W, 1)} W</strong>
            </td>
          </tr>
          <tr>
            <td>Marge sur les {carte.bilan.bloc_W} W du bloc</td>
            <td className={styles.nombre}>{nombre(deux.marge_W, 1)} W</td>
            <td className={styles.nombre}>{nombre(trois.marge_W, 1)} W</td>
          </tr>
        </tbody>
      </table>
    </Defilement>
  );
}

/** Combien de temps la batterie tient sans courant. */
export function Autonomie(): ReactNode {
  return (
    <Defilement>
      <table>
        <thead>
          <tr>
            <th>Autonomie (estimation)</th>
            <th>2 repas par jour</th>
            <th>6 repas par jour</th>
          </tr>
        </thead>
        <tbody>
          {carte.autonomie.map((a) => (
            <tr key={a.batterie}>
              <td>{a.batterie}</td>
              <td className={styles.nombre}>{duree(a.jours['2'])}</td>
              <td className={styles.nombre}>{duree(a.jours['6'])}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Defilement>
  );
}

/** Le temps de recharge après une longue coupure. */
export function Recharge(): ReactNode {
  return (
    <Defilement>
      <table>
        <thead>
          <tr>
            <th>Recharge (estimation)</th>
            <th>Cavalier</th>
            <th>De</th>
            <th>À</th>
            <th>Durée</th>
          </tr>
        </thead>
        <tbody>
          {carte.recharge.map((r) => (
            <tr key={`${r.batterie}-${r.cavalier}`}>
              <td>{r.batterie}</td>
              <td>{r.cavalier ? 'posé' : 'absent'}</td>
              <td className={styles.nombre}>{pourcent(r.depart)}</td>
              <td className={styles.nombre}>{pourcent(r.fin)}</td>
              <td className={styles.nombre}>≈ {nombre(r.duree_h, 0)} h</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Defilement>
  );
}

/** Les puces retenues, leur stock chez le fabricant et leur remplaçant. */
export function ListePuces(): ReactNode {
  return (
    <>
      <p>
        Stock lu chez JLCPCB le {jour(carte.date_releve)}. « À confirmer » : lu dans une copie non datée de la page, à
        relire avant de commander.
      </p>
      <Defilement>
        <table>
          <thead>
            <tr>
              <th>Réf.</th>
              <th>Puce</th>
              <th>Rôle</th>
              <th>Article</th>
              <th>Stock</th>
              <th>Remplaçant de même forme</th>
            </tr>
          </thead>
          <tbody>
            {carte.puces.map((p) => (
              <tr key={p.modele}>
                <td>{p.references.join(', ')}</td>
                <td>
                  <a href={p.fiche}>{p.modele}</a>
                </td>
                <td>{p.roles.join(' ; ')}</td>
                <td>
                  <a href={p.page}>{p.article}</a>
                </td>
                <td className={styles.nombre}>
                  {nombre(p.stock, 0)}
                  {p.stock_a_confirmer && ' (à confirmer)'}
                </td>
                <td>{p.remplacant}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Defilement>
    </>
  );
}

/** Ce que chaque capteur et chaque puce prend au plus, et ce que la carte peut fournir. */
export function Consommation(): ReactNode {
  const {postes, totaux_mA: totaux} = carte.consommation;
  const disponible = (nom: string) => carte.tensions.find((t) => t.nom === nom)?.courant_A ?? 0;
  return (
    <Defilement>
      <table>
        <thead>
          <tr>
            <th>Ce qui consomme</th>
            <th>Tension</th>
            <th>Courant au plus</th>
          </tr>
        </thead>
        <tbody>
          {postes.map((p) => (
            <tr key={p.poste}>
              <td>{p.poste}</td>
              <td>{p.tension}</td>
              <td className={styles.nombre}>{nombre(p.courant_mA, 0)} mA</td>
            </tr>
          ))}
          <tr>
            <td>
              <strong>Total en 3,3 V</strong>, sur {nombre(disponible('3,3 V') * 1000, 0)} mA disponibles
            </td>
            <td>3,3 V</td>
            <td className={styles.nombre}>
              <strong>{nombre(totaux['3,3 V'], 0)} mA</strong>
            </td>
          </tr>
          <tr>
            <td>
              <strong>Total en 5 V</strong>, 3,3 V compris, sur {nombre(disponible('5 V') * 1000, 0)} mA disponibles
            </td>
            <td>5 V</td>
            <td className={styles.nombre}>
              <strong>{nombre(totaux['5 V'], 0)} mA</strong>
            </td>
          </tr>
        </tbody>
      </table>
    </Defilement>
  );
}

/** Les adresses déjà prises sur le bus I2C. */
export function AdressesI2c(): ReactNode {
  return (
    <ul>
      {carte.adresses_i2c.map((a) => (
        <li key={a.adresse}>
          <code>{a.adresse}</code> : {a.composant}
        </li>
      ))}
    </ul>
  );
}

/** Les commandes lentes, qui passent par l’extenseur I2C. */
export function BrochesExtenseur(): ReactNode {
  return (
    <Defilement>
      <table>
        <thead>
          <tr>
            <th>Broche de U13</th>
            <th>Signal</th>
            <th>Usage</th>
          </tr>
        </thead>
        <tbody>
          {carte.broches_extenseur.map((b) => (
            <tr key={b.broche}>
              <td>{b.broche}</td>
              <td>
                <code>{b.signal}</code>
              </td>
              <td>{b.usage}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Defilement>
  );
}

/** Les broches GPIO de la DevKitC-1 déjà affectées. */
export function BrochesEsp32(): ReactNode {
  return (
    <Defilement>
      <table>
        <thead>
          <tr>
            <th>Broche</th>
            <th>Connecteur</th>
            <th>Signal</th>
            <th>Usage</th>
          </tr>
        </thead>
        <tbody>
          {carte.broches_esp32
            .filter((b) => b.signal)
            .map((b) => (
              <tr key={b.broche}>
                <td>{b.broche}</td>
                <td>{b.connecteur}</td>
                <td>
                  <code>{b.signal}</code>
                </td>
                <td>{b.usage}</td>
              </tr>
            ))}
        </tbody>
      </table>
    </Defilement>
  );
}
