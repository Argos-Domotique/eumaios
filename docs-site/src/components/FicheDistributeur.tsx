import type {ReactNode} from 'react';

import fiche from '@site/static/distributeur/fiche.json';

const {encombrement_mm: cotes, versement_mm: versement, poids_kg: poids, volumes_l: volumes, stabilite} = fiche;

const nombre = (valeur: number, decimales = 0) =>
  valeur.toLocaleString('fr-FR', {minimumFractionDigits: decimales, maximumFractionDigits: decimales});
const metres = (mm: number) => `${nombre(mm / 1000, 2)} m`;
const plein = (oui: boolean) => (oui ? 'plein' : 'vide');

/** La place que prend le distributeur et son poids, lus dans le modèle. */
export function TableauEncombrement(): ReactNode {
  // Entre les hauteurs telles qu’elles s’affichent, au centimètre.
  const ecart = Math.round(versement.repere / 10) - Math.round(versement.hauteur / 10);
  return (
    <table>
      <tbody>
        <tr>
          <th scope="row">Largeur</th>
          <td>{metres(cotes.largeur)}</td>
        </tr>
        <tr>
          <th scope="row">Longueur</th>
          <td>{metres(cotes.longueur)}</td>
        </tr>
        <tr>
          <th scope="row">Hauteur, couvercle posé</th>
          <td>{metres(cotes.hauteur)}</td>
        </tr>
        <tr>
          <th scope="row">Hauteur où verser le sac</th>
          <td>
            {metres(versement.hauteur)}, soit {Math.abs(ecart)} cm {ecart >= 0 ? 'sous' : 'au-dessus de'} la limite
            de {metres(versement.repere)} que nous nous fixons
          </td>
        </tr>
        <tr>
          <th scope="row">Poids à vide, estimé</th>
          <td>
            environ {poids.vide} kg, dont {stabilite.lest_kg} kg de lest
          </td>
        </tr>
        <tr>
          <th scope="row">Poids rempli, estimé</th>
          <td>
            environ {poids.plein} kg, avec {poids.croquettes} kg de croquettes et {poids.eau} kg d’eau
          </td>
        </tr>
        <tr>
          <th scope="row">Contenance dessinée, à ras bord</th>
          <td>
            réservoir {nombre(volumes.reservoir, 1)} L ; bidon d’eau {nombre(volumes.bidon, 1)} L
          </td>
        </tr>
      </tbody>
    </table>
  );
}

/** Le résultat en une phrase : la poussée du chien, le pire cas, le lest. */
export function ResultatStabilite(): ReactNode {
  const pire = stabilite.cas.reduce((a, b) => (b.poussee_max_n < a.poussee_max_n ? b : a));
  const tient = pire.poussee_max_n >= stabilite.chien.poussee_n;
  return (
    <p>
      <strong>
        Selon ce calcul, l’îlot {tient ? 'reste debout' : 'bascule'} avec {stabilite.lest_kg} kg de lest.
      </strong>{' '}
      Un chien de {stabilite.chien.masse_kg} kg pousse {stabilite.chien.poussee_n} N ; dans le pire cas (réservoir{' '}
      {plein(pire.reservoir_plein)}, bidon {plein(pire.bidon_plein)}), l’îlot en supporte {pire.poussee_max_n}. Il faut
      au moins {stabilite.lest_necessaire_kg.toLocaleString('fr-FR')} kg de lest pour garder{' '}
      {Math.round((stabilite.marge_masses - 1) * 100)} % de marge.
    </p>
  );
}

/** Les quatre cas, réservoir et bidon pleins ou vides. */
export function TableauStabilite(): ReactNode {
  return (
    <div className="tableau-large">
      <table>
        <thead>
          <tr>
            <th>Réservoir</th>
            <th>Bidon</th>
            <th>Sans lest</th>
            <th>Avec lest</th>
            <th>Chien</th>
          </tr>
        </thead>
        <tbody>
          {stabilite.cas.map((c) => (
            <tr key={`${c.reservoir_plein} ${c.bidon_plein}`}>
              <td>{plein(c.reservoir_plein)}</td>
              <td>{plein(c.bidon_plein)}</td>
              <td>{c.poussee_max_sans_lest_n} N</td>
              <td>{c.poussee_max_n} N</td>
              <td>{c.chien_max_kg} kg</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Ce que le calcul suppose du chien. */
export function HypothesesStabilite(): ReactNode {
  const {chien} = stabilite;
  return (
    <ul>
      <li>
        <strong>Le chien</strong> pèse {chien.masse_kg} kg. Debout, il pose ses pattes avant à{' '}
        {metres(chien.hauteur_pattes_mm)} de haut, contre le corps.
      </li>
      <li>
        <strong>Sa poussée</strong> : son poids, pris à {chien.recul_centre_mm / 10} cm de ses pattes arrière, divisé
        par la hauteur de ses pattes avant, puis majoré de {Math.round((chien.elan - 1) * 100)} % pour son élan.
      </li>
      <li>
        <strong>La direction</strong> : la plus défavorable, tout autour de l’îlot.
      </li>
      <li>
        <strong>Ce qui retient l’îlot</strong> : son poids seul, sans les gamelles.
      </li>
    </ul>
  );
}
