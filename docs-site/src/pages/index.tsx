import type {ReactNode} from 'react';
import Link from '@docusaurus/Link';
import useBaseUrl from '@docusaurus/useBaseUrl';
import Layout from '@theme/Layout';
import Heading from '@theme/Heading';

import styles from './accueil.module.css';

export default function Home(): ReactNode {
  return (
    <Layout
      title="Accueil"
      description="Eumaios, un distributeur de croquettes automatique pour chiens et chats, à construire soi-même.">
      <main className={`container margin-vert--lg ${styles.page}`}>
        <img src={useBaseUrl('/img/eumaios.svg')} alt="" width={160} height={160} />
        <div className={styles.titre}>
          <Heading as="h1">Eumaios</Heading>
          <p className={styles.chapeau}>
            Un distributeur de croquettes automatique pour chiens et chats, à construire soi-même :
            on remplit son réservoir, il sert les repas de chaque jour.
          </p>
        </div>
        <p>
          <Link to="/docs/distributeur/presentation">La présentation du distributeur</Link>
        </p>
      </main>
    </Layout>
  );
}
