import type {ReactNode} from 'react';

import {achatsCarte} from './donneesComposants';
import {euros} from './formats';
import {NonCompte, TableauArticles} from './TableauComposants';

const retenus = achatsCarte.composants.filter((c) => !c.repli);
const replis = achatsCarte.composants.filter((c) => c.repli);

/** Ce que JLCPCB ne fournit pas (composants/composants.json, achatsCarte), et son total à part. */
export default function TableauAchatsCarte(): ReactNode {
  return (
    <>
      <TableauArticles
        composants={retenus}
        livraisons={achatsCarte.livraisons}
        total={euros(achatsCarte.totalEur)}
      />
      <NonCompte lignes={achatsCarte.nonCompte} />
    </>
  );
}

/** Les articles à n’acheter que si un repli est choisi. */
export function TableauReplisCarte(): ReactNode {
  return <TableauArticles composants={replis} />;
}
