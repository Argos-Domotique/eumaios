import type {ReactNode} from 'react';

import {composants, fourchette} from './donneesComposants';
import fiche from '@site/static/distributeur/fiche.json';

const {encombrement_mm: cotes, versement_mm: versement, poids_kg: poids, volumes_l: volumes, stabilite, bloc_de_dosage: bloc} = fiche;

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
  const marge = Math.round((stabilite.marge_masses - 1) * 100);
  const tient = pire.poussee_max_n >= stabilite.chien.poussee_n;
  return (
    <p>
      <strong>
        Selon ce calcul, l’îlot {tient ? 'reste debout' : 'bascule'} avec {stabilite.lest_kg} kg de lest.
      </strong>{' '}
      Un chien de {stabilite.chien.masse_kg} kg pousse {stabilite.chien.poussee_n} N ; dans le pire cas (réservoir{' '}
      {plein(pire.reservoir_plein)}, bidon {plein(pire.bidon_plein)}), l’îlot en supporte {pire.poussee_max_n}.{' '}
      {stabilite.lest_necessaire_kg > 0
        ? `Il faut au moins ${nombre(stabilite.lest_necessaire_kg, 1)} kg de lest pour garder ${marge} % de marge.`
        : `Sans lest, il garderait tout juste ${marge} % de marge. Nous gardons le lest, car les poids sont estimés.`}
    </p>
  );
}

/** Le réservoir tel que dessiné. */
export function ReservoirDessine(): ReactNode {
  const {reservoir: r} = fiche;
  return (
    <ul>
      <li>
        <strong>Contenance</strong> : {nombre(volumes.reservoir, 1)} L à ras bord.
      </li>
      <li>
        <strong>Cotes</strong> : {r.diametre_mm} mm de diamètre, {r.hauteur_mm} mm de haut.
      </li>
      <li>
        <strong>Sortie</strong> : {r.sortie_mm} mm de diamètre, pour 140 à 180 conseillés.
      </li>
      <li>
        <strong>Pente de l’entonnoir</strong> : {r.pente_deg}°, pour plus de 58° conseillés.
      </li>
    </ul>
  );
}

/** Jusqu’où va le câble 18 V, et la tension qui reste à la carte. */
export function CableDessine(): ReactNode {
  const {cable: c} = fiche;
  return (
    <ul>
      <li>
        <strong>Longueur</strong> : {nombre(c.bloc_m, 1)} m de câble du bloc et {nombre(c.rallonge_m)} m de rallonge. Le
        meuble en prend {nombre(c.dans_le_meuble_m, 2)} m ; il en reste {nombre(c.portee_m, 2)} pour aller jusqu’à la
        prise, à {nombre(c.prise_m)} m au plus.
      </li>
      <li>
        <strong>Tension à la carte</strong> : {nombre(c.tension_carte_v, 2)} V au pire (calculé). La recharge
        de la batterie ralentirait sous {nombre(c.entree_min_v, 2)} V. Le câble en perd {nombre(c.chute_v, 2)}.
      </li>
      <li>
        <strong>Courant</strong> : {nombre(c.courant_a, 2)} A au pire, pour {nombre(c.courant_max_a)} A admis par la
        rallonge.
      </li>
    </ul>
  );
}

/** Ce que voit le capteur de poids, au pire. */
export function ChargePesee(): ReactNode {
  const {pesee_g: g} = bloc;
  return (
    <p>
      Le capteur de poids porte au plus <strong>environ {g.total} g</strong>, pour une limite de {nombre(g.limite)} g :{' '}
      {g.pieces} g pour le bac, son support et son moteur, {g.croquettes} g de croquettes, et {g.choc} g pour le choc de
      leur chute (estimé).
    </p>
  );
}

/** Les pièces imprimées telles que dessinées, à côté de l’estimation faite avant les plans. */
export function TableauPiecesImprimees(): ReactNode {
  const {impression} = bloc;
  const estimes: Record<string, number> = impression.estimations_cm3;
  // Le carter et son couvercle étaient estimés ensemble.
  const lignes = Object.keys(estimes).map((id) => {
    const pieces = impression.pieces.filter((p) => p.estimation === id);
    return {
      id,
      nom: composants.find((c) => c.id === id)?.fonction ?? id,
      cotes: pieces.map((p) => `${p.cotes_mm.join(' × ')} mm`).join(' ; '),
      volume: pieces.reduce((total, p) => total + p.volume_cm3, 0),
      estime: estimes[id],
    };
  });
  const entonnoir = impression.pieces.filter((p) => p.alimentaire && !p.estimation);
  const autres = impression.pieces.filter((p) => !p.alimentaire);
  const somme = (pieces: typeof autres) => pieces.reduce((total, p) => total + p.volume_cm3, 0);
  return (
    <div className="tableau-large">
      <table>
        <thead>
          <tr>
            <th>Pièce</th>
            <th>Encombrement</th>
            <th>Estimé</th>
            <th>Dessiné</th>
          </tr>
        </thead>
        <tbody>
          {lignes.map((l) => (
            <tr key={l.id}>
              <td>{l.nom}</td>
              <td>{l.cotes}</td>
              <td>{l.estime} cm³</td>
              <td>{l.volume} cm³</td>
            </tr>
          ))}
          {entonnoir.map((p) => (
            <tr key={p.designation}>
              <td>{p.designation}</td>
              <td>{p.cotes_mm.join(' × ')} mm</td>
              <td>non prévu</td>
              <td>{p.volume_cm3} cm³</td>
            </tr>
          ))}
          <tr>
            <td>{autres.length} petites pièces, sans contact avec les croquettes</td>
            <td>—</td>
            <td>non prévues</td>
            <td>{somme(autres)} cm³</td>
          </tr>
        </tbody>
        <tfoot>
          <tr>
            <th scope="row" colSpan={2}>
              Total
            </th>
            <td>
              {impression.total_estime_cm3} cm³, {fourchette(impression.prix_estime_eur[0], impression.prix_estime_eur[1])}
            </td>
            <td>
              {impression.total_cm3} cm³, {fourchette(impression.prix_eur[0], impression.prix_eur[1])}
            </td>
          </tr>
        </tfoot>
      </table>
    </div>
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
