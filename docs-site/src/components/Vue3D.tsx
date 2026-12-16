import {useEffect, useRef, useState, type ReactNode} from 'react';
import BrowserOnly from '@docusaurus/BrowserOnly';
import useBaseUrl from '@docusaurus/useBaseUrl';

import {cadrer, chargerGlb, ouvrirScene} from './scene3D';
import styles from './vue3D.module.css';

/** `src` : un glTF binaire sous static/, ex. « /distributeur/distributeur.glb ». */
type Props = {src: string; description: string};

// nom : celui du nœud three.js, unique ; libelle : celui du glTF, avec ses
// espaces (le chargeur les remplace par « _ » dans le nom du nœud).
type Groupe = {nom: string; libelle: string; visible: boolean};

/**
 * Vue 3D du distributeur, à faire tourner (glisser), zoomer (molette, ou deux
 * doigts) et déplacer (clic droit, ou deux doigts). Chaque nœud racine du glTF
 * est un groupe (Socle, Corps, Réservoir…) que l’on affiche ou masque. Portée de
 * thyra, sans le choix du préréglage : il n’y a qu’un modèle.
 */
function Visionneuse({url, description}: {url: string; description: string}): ReactNode {
  const canevas = useRef<HTMLCanvasElement>(null);
  const racines = useRef(new Map<string, {visible: boolean}>());
  const rendre = useRef<() => void>(() => {});
  const [groupes, setGroupes] = useState<Groupe[]>([]);
  const [etat, setEtat] = useState<string | null>('Chargement de la vue 3D…');

  useEffect(() => {
    const element = canevas.current;
    if (!element) return undefined;
    let abandon = false;
    let nettoyer = () => {};
    setEtat('Chargement de la vue 3D…');

    (async () => {
      const vue = await ouvrirScene(element);
      if (abandon) {
        vue.nettoyer();
        return;
      }
      nettoyer = vue.nettoyer;
      const {THREE, scene, dessiner, ajuster} = vue;
      const soleil = new THREE.DirectionalLight(0xfff4e0, 1.6);
      scene.add(soleil, soleil.target);
      rendre.current = dessiner;
      try {
        const gltf = await chargerGlb(url);
        if (abandon) return;
        scene.add(gltf.scene);
        const libelle = (n: {name: string}) => {
          const indice = gltf.parser.associations.get(n as never)?.nodes;
          return (indice !== undefined && gltf.parser.json.nodes?.[indice]?.name) || n.name;
        };
        racines.current = new Map(gltf.scene.children.map((n) => [n.name, n]));
        setGroupes(
          gltf.scene.children.map((n) => ({nom: n.name, libelle: libelle(n), visible: true})),
        );
        // Vue de devant, un peu de haut et de biais.
        const {centre, taille} = cadrer(vue, gltf.scene, [0.7, 0.45, 1]);
        soleil.target.position.copy(centre);
        soleil.position.copy(centre).add(new THREE.Vector3(0.5, 1, 0.7).multiplyScalar(taille));
        setEtat(null);
        ajuster();
      } catch {
        if (!abandon) setEtat('La vue 3D n’a pas pu être chargée.');
      }
    })();

    return () => {
      abandon = true;
      nettoyer();
    };
  }, [url]);

  const basculer = (nom: string) => {
    const groupe = groupes.find((g) => g.nom === nom);
    if (!groupe) return;
    const visible = !groupe.visible;
    const noeud = racines.current.get(nom);
    if (noeud) noeud.visible = visible;
    setGroupes((avant) => avant.map((g) => (g.nom === nom ? {...g, visible} : g)));
    requestAnimationFrame(() => rendre.current());
  };

  return (
    <div className={styles.vue}>
      <div className={styles.cadre}>
        <canvas
          ref={canevas}
          className={styles.canevas}
          aria-label={description}
        />
        {groupes.length > 0 && (
          <fieldset className={styles.groupes}>
            {groupes.map((g) => (
              <label key={g.nom}>
                <input type="checkbox" checked={g.visible} onChange={() => basculer(g.nom)} />
                {g.libelle}
              </label>
            ))}
          </fieldset>
        )}
        {etat && <div className={styles.etat}>{etat}</div>}
      </div>
    </div>
  );
}

export default function Vue3D({src, description}: Props): ReactNode {
  const url = useBaseUrl(src);
  return (
    <BrowserOnly fallback={<div className={styles.cadre} />}>
      {() => <Visionneuse url={url} description={description} />}
    </BrowserOnly>
  );
}
