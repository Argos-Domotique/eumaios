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
const donnees = (composants, totalEur) => ({composants, totalEur, nonCompte: ['La livraison']});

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
