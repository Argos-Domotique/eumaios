// npm test (dans composants/)
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {test} from 'node:test';

import {erreurs} from './verifier.mjs';

const article = (champs = {}) => ({
  reference: 'R-1',
  vendeur: 'Vendeur',
  lien: 'https://exemple.fr/r-1',
  prixEur: 10.1,
  statut: 'verifie',
  date: '2026-12-15',
  ...champs,
});
const composant = (champs = {}) => ({
  ...article(),
  id: 'moteur',
  groupe: 'Moteurs',
  fonction: 'Faire tourner',
  critique: true,
  remplacants: [article({reference: 'R-2'})],
  ...champs,
});
const livraison = (champs = {}) => ({
  vendeur: 'Vendeur',
  lien: 'https://exemple.fr/livraison',
  prixEur: 0,
  statut: 'verifie',
  date: '2026-12-15',
  ...champs,
});
const matiere = (champs = {}) => ({
  id: 'pa12',
  nom: 'PA12',
  lien: 'https://exemple.fr/pa12.pdf',
  declare: 'Conforme au règlement 1935/2004',
  aConfirmer: 'La durée du contact',
  ...champs,
});
const donnees = (composants, totalEur, champs = {}) => ({
  composants,
  livraisons: [livraison()],
  matieres: [matiere()],
  impression: {tarifMinEurCm3: 0.5, tarifMaxEurCm3: 1.5},
  repereEur: 350,
  totalEur,
  totalMaxEur: totalEur,
  nonCompte: ['Le réservoir'],
  ...champs,
});
const imprimee = (champs = {}) =>
  composant({
    groupe: 'Au contact des croquettes',
    matiere: 'pa12',
    volumeCm3: 100,
    prixEur: 50,
    prixMaxEur: 150,
    statut: 'estime',
    remplacants: [article({reference: 'R-2', matiere: 'pa12'})],
    ...champs,
  });
const refuse = (liste, motif) => {
  const trouvees = erreurs(liste);
  assert.ok(trouvees.some((e) => motif.test(e)), `attendu ${motif}, trouvé :\n${trouvees.join('\n')}`);
};

test('la liste publiée ne contient aucune erreur', () => {
  const publiee = JSON.parse(readFileSync(new URL('./composants.json', import.meta.url), 'utf8'));
  assert.deepEqual(erreurs(publiee), []);
});

test('une liste complète est acceptée, centimes compris', () => {
  // 10,10 + 20,20 ne fait pas exactement 30,30 en virgule flottante.
  assert.deepEqual(erreurs(donnees([composant(), composant({id: 'b', prixEur: 20.2})], 30.3)), []);
});

for (const champ of ['id', 'groupe', 'fonction', 'reference', 'vendeur', 'lien', 'prixEur', 'statut', 'date']) {
  test(`un composant sans ${champ} est refusé`, () => {
    const trouvees = erreurs(donnees([composant({[champ]: undefined})], 10.1));
    assert.ok(trouvees.some((e) => e.includes(champ)), trouvees.join('\n'));
  });
}

test('un lien, un statut, une date ou un prix mal formés sont refusés', () => {
  for (const [champ, valeur] of [
    ['lien', 'exemple.fr'],
    ['statut', 'peut-être'],
    ['date', '15/12/2026'],
    ['date', '2026-02-30'],
    ['prixEur', '10,10'],
    ['prixEur', 0],
    ['prixEur', -1],
  ]) {
    const trouvees = erreurs(donnees([composant({[champ]: valeur})], 10.1));
    assert.ok(trouvees.some((e) => e.includes(champ)), `${champ} = ${valeur}`);
  }
});

test('un prix de 0 € est accepté seulement si l’article est compris dans un autre', () => {
  const compris = (comprisDans) => composant({id: 'puce', prixEur: 0, statut: 'compris', comprisDans});
  assert.deepEqual(erreurs(donnees([composant(), compris('moteur')], 10.1)), []);
  assert.equal(erreurs(donnees([composant(), compris('inconnu')], 10.1)).length, 1);
  assert.equal(erreurs(donnees([composant(), compris(undefined)], 10.1)).length, 1);
});

test('une pièce critique sans remplaçant est refusée, une autre non', () => {
  assert.match(erreurs(donnees([composant({remplacants: []})], 10.1))[0], /remplaçant/);
  assert.deepEqual(erreurs(donnees([composant({critique: false, remplacants: []})], 10.1)), []);
});

test('dire si la pièce est critique est obligatoire', () => {
  assert.match(erreurs(donnees([composant({critique: undefined})], 10.1))[0], /critique/);
});

test('un remplaçant incomplet est refusé', () => {
  const incomplet = composant({remplacants: [article({reference: 'R-2', lien: undefined})]});
  assert.match(erreurs(donnees([incomplet], 10.1))[0], /R-2.*lien/);
});

test('deux composants de même id sont refusés', () => {
  assert.match(erreurs(donnees([composant(), composant()], 20.2))[0], /moteur.*deux fois/);
});

test('un total faux est refusé', () => {
  assert.match(erreurs(donnees([composant()], 10.11))[0], /total/);
});

test('une liste vide, ou qui ne dit pas ce que le total ne compte pas, est refusée', () => {
  assert.ok(erreurs(donnees([], 0)).length > 0);
  assert.match(erreurs({...donnees([composant()], 10.1), nonCompte: []})[0], /nonCompte/);
});

test('une fourchette est acceptée sur une estimation, et le total garde ses deux bornes', () => {
  assert.deepEqual(erreurs(donnees([composant(), imprimee({id: 'bec'})], 60.1, {totalMaxEur: 160.1})), []);
  refuse(donnees([composant(), imprimee({id: 'bec'})], 60.1, {totalMaxEur: 160}), /total haut/);
});

test('une fourchette à l’envers, ou sur un prix vérifié, est refusée', () => {
  refuse(donnees([composant({statut: 'estime', prixMaxEur: 9})], 10.1), /prixMaxEur/);
  refuse(donnees([composant({prixMaxEur: 20})], 10.1), /prixMaxEur/);
});

test('le prix d’une pièce imprimée doit suivre son volume et le tarif', () => {
  refuse(donnees([imprimee({prixEur: 40})], 40, {totalMaxEur: 150}), /volumeCm3/);
  refuse(donnees([imprimee({prixMaxEur: 140})], 50, {totalMaxEur: 140}), /volumeCm3/);
});

test('un article au contact des croquettes, remplaçant compris, doit nommer une matière décrite', () => {
  const total = {totalMaxEur: 150};
  refuse(donnees([imprimee({matiere: undefined})], 50, total), /matiere/);
  refuse(donnees([imprimee({matiere: 'inconnue'})], 50, total), /matiere/);
  refuse(donnees([imprimee({remplacants: [article({reference: 'R-2'})]})], 50, total), /R-2.*matiere/);
});

for (const champ of ['nom', 'lien', 'declare', 'aConfirmer']) {
  test(`une matière sans ${champ} est refusée`, () => {
    refuse(donnees([composant()], 10.1, {matieres: [matiere({[champ]: undefined})]}), new RegExp(`pa12.*${champ}`));
  });
}

test('la livraison de chaque vendeur entre dans le total', () => {
  const payante = {livraisons: [livraison({prixEur: 9.9})]};
  assert.deepEqual(erreurs(donnees([composant()], 20, payante)), []);
  refuse(donnees([composant()], 10.1, payante), /total/);
  refuse(donnees([composant()], 10.1, {livraisons: []}), /livraison.*Vendeur/);
});

test('un repère de budget absent est refusé', () => {
  refuse(donnees([composant()], 10.1, {repereEur: undefined}), /repereEur/);
});
