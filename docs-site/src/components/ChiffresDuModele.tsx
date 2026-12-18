import type {ReactNode} from 'react';

import chiffrage from '@site/static/distributeur/chiffrage.json';
import fabrication from '@site/static/distributeur/fabrication/fabrication.json';
import fiche from '@site/static/distributeur/fiche.json';
import {fourchette} from './donneesComposants';
import {nombre} from './formats';

// Les chiffres cités au fil du texte, lus dans les fichiers que modele/generer.py écrit.

/** Lève si le modèle ne publie plus ce que la page cite : le build échoue. */
function exiger<T>(valeur: T | undefined, quoi: string): T {
  if (valeur === undefined) throw new Error(`${quoi} : introuvable dans les livrables du modèle`);
  return valeur;
}

const lignes = chiffrage.distributeur.categories.flatMap((c) => c.lignes);
const filament = exiger(lignes.find((l) => l.reference === 'FILAMENT-PETG-ALIMENTAIRE'), 'le filament');

/** La plus longue cote du bec, la pièce imprimée la plus longue. */
export function LongueurDuBec(): ReactNode {
  const bec = exiger(fiche.bloc_de_dosage.impression.pieces.find((p) => p.designation === 'Bec'), 'le bec');
  return <>{Math.max(...bec.cotes_mm)} mm</>;
}

/** Le poids de toutes les pièces imprimées, à dix grammes près. */
export function PoidsImprime(): ReactNode {
  return <>{Math.round(filament.besoin * 100) * 10} g</>;
}

/** Le filament, le courant et la livraison du filament. */
export function CoutImpression(): ReactNode {
  const impression = exiger(
    chiffrage.distributeur.categories.find((c) => c.nom === 'Pièces imprimées'),
    'les pièces imprimées',
  );
  const port = exiger(
    lignes.find((l) => l.reference.startsWith('LIVRAISON-') && l.vendeur === filament.vendeur),
    'la livraison du filament',
  );
  const [bas, haut] = [0, 1].map((i) => (impression.montant_eur[i] ?? 0) + (port.montant_eur[i] ?? 0));
  return <>{fourchette(bas, haut)}</>;
}

/** Ce que l’atelier facture pour le bloc de dosage commandé à part : découpe et transport. */
export function CoutSecondeDecoupe(): ReactNode {
  const duBloc = chiffrage.bloc.categories.flatMap((c) => c.lignes);
  const postes = ['DECOUPE-BOIS-BLOC', 'LIVRAISON-ATELIER'].map((reference) =>
    exiger(duBloc.find((l) => l.reference === reference), reference),
  );
  const [bas, haut] = [0, 1].map((i) => postes.reduce((total, l) => total + (l.montant_eur[i] ?? 0), 0));
  return <>{fourchette(bas, haut)}</>;
}

/** L’épaisseur d’une plaque de lest. */
export function EpaisseurDuLest(): ReactNode {
  const lest = exiger(fabrication.elements.find((e) => e.nom === 'Lest'), 'le lest');
  return <>{nombre(Math.min(...lest.cotes_mm), 1)} mm</>;
}
