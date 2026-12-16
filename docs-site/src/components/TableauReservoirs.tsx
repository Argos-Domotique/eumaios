import type {ReactNode} from 'react';

import {reservoirs} from './donneesComposants';
import {euros} from './formats';

const ROLES = {retenu: 'retenue', repli: 'repli', ecarte: 'écartée'};

/** Les cuves comparées pour le réservoir : prix, date, ce que le vendeur déclare. */
export default function TableauReservoirs(): ReactNode {
  return (
    <div className="tableau-large">
      <table>
        <thead>
          <tr>
            <th>Cuve</th>
            <th>Prix</th>
            <th>Forme</th>
            <th>Ce que le vendeur déclare</th>
            <th>Notre avis</th>
          </tr>
        </thead>
        <tbody>
          {reservoirs.map((r) => (
            <tr key={r.reference}>
              <td>
                <a href={r.lien} target="_blank" rel="noopener noreferrer">
                  {r.reference}
                </a>
                , {r.vendeur}
              </td>
              <td>
                {r.prixEur === null ? '' : `${euros(r.prixEur)}, `}
                {r.prixNote} (le {new Date(`${r.date}T00:00:00Z`).toLocaleDateString('fr-FR', {timeZone: 'UTC'})})
              </td>
              <td>
                {r.cotes} ; fond : {r.fond} ; sortie : {r.sortie}
              </td>
              <td>
                {r.declare}
                {r.declaration && (
                  <>
                    {' '}
                    (
                    <a href={r.declaration} target="_blank" rel="noopener noreferrer">
                      document
                    </a>
                    )
                  </>
                )}
              </td>
              <td>
                <strong>{ROLES[r.role]}.</strong> {r.avis}.
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
