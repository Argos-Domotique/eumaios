import type {ReactNode} from 'react';

import {socle} from './donneesComposants';
import {euros} from './formats';

/** Gamelles, bidon, rallonge et passe-câble : prix, date, cotes, ce que le vendeur déclare. */
export default function TableauSocle(): ReactNode {
  return (
    <div className="tableau-large">
      <table>
        <thead>
          <tr>
            <th>Article</th>
            <th>Prix, hors livraison</th>
            <th>Cotes</th>
            <th>Ce que le vendeur déclare</th>
            <th>À savoir</th>
          </tr>
        </thead>
        <tbody>
          {socle.map((a) => (
            <tr key={a.id}>
              <td>
                {a.quantite > 1 && `${a.quantite} × `}
                <a href={a.lien} target="_blank" rel="noopener noreferrer">
                  {a.reference}
                </a>
                , {a.vendeur}
              </td>
              <td>
                {euros(a.prixEur)}
                {a.quantite > 1 && ' pièce'} (le{' '}
                {new Date(`${a.date}T00:00:00Z`).toLocaleDateString('fr-FR', {timeZone: 'UTC'})})
              </td>
              <td>
                {a.cotes} ; {a.masse ?? 'masse non trouvée'}
              </td>
              <td>{a.declare}</td>
              <td>{a.note}.</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
