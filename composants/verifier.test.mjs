// npm test (dans composants/)
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {test} from 'node:test';

import {erreurs} from './verifier.mjs';

const valeur = (texte = '12 V') => ({valeur: texte, fiches: ['fiche-1']});
const technique = (champs = {}) => ({
  tension: valeur(),
  courantNormal: valeur('0,2 A'),
  courantMax: valeur('5 A'),
  commande: valeur('pont en H'),
  connecteur: valeur('6 contacts'),
  cotes: valeur('37 × 95 mm'),
  masse: valeur('210 g'),
  fixation: valeur('6 vis M3'),
  ...champs,
});
const ecarts = (champs = {}) => ({carte: 'Aucun', plans: 'Plus court de 5 mm', ...champs});
const article = (champs = {}) => ({
  reference: 'R-1',
  vendeur: 'Vendeur',
  lien: 'https://exemple.fr/r-1',
  prixEur: 10.1,
  statut: 'verifie',
  date: '2026-12-15',
  ...champs,
});
const remplacant = (champs = {}) => article({reference: 'R-2', ecarts: ecarts(), ...champs});
const composant = (champs = {}) => ({
  ...article(),
  id: 'moteur',
  groupe: 'Moteurs',
  fonction: 'Faire tourner',
  critique: true,
  remplacants: [remplacant()],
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
  techniques: {'R-1': technique(), 'R-2': technique()},
  fiches: [{id: 'fiche-1', nom: 'Fiche du moteur', lien: 'https://exemple.fr/fiche.pdf'}],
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
    contactAlimentaire: true,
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

const publiee = JSON.parse(readFileSync(new URL('./composants.json', import.meta.url), 'utf8'));

test('la liste publiée ne contient aucune erreur', () => {
  assert.deepEqual(erreurs(publiee), []);
});

test('dans la liste publiée, les pièces sans lesquelles aucun repas ne sort sont critiques', () => {
  const critiques = publiee.composants.filter((c) => c.critique).map((c) => c.id);
  for (const id of [
    'moteur-doseur', 'moteur-bec', 'moteur-bascule', 'capteur-poids', 'convertisseur-poids',
    'batterie', 'bloc-secteur', 'roue', 'carter-roue', 'bac-pesee', 'bec', 'palettes',
  ]) {
    assert.ok(critiques.includes(id), `${id} doit être critique`);
  }
});

test('la demande à Sculpteo cite les volumes des pièces dessinées qui touchent les croquettes', () => {
  const page = readFileSync(new URL('../docs/distributeur/choix-du-doseur.mdx', import.meta.url), 'utf8');
  const cites = page.match(/pièces d'environ ([\d, et]+) cm³/)?.[1].match(/\d+/g)?.map(Number);
  // Les volumes dessinés, tirés du modèle (modele/distributeur/impression.py).
  const fiche = JSON.parse(readFileSync(new URL('../docs-site/static/distributeur/fiche.json', import.meta.url), 'utf8'));
  const volumes = fiche.bloc_de_dosage.impression.pieces.filter((p) => p.alimentaire).map((p) => p.volume_cm3);
  const tries = (liste) => [...(liste ?? [])].sort((a, b) => a - b);
  assert.deepEqual(tries(cites), tries(volumes));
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

test('la puce HX711 est sur la carte, et son repli est un convertisseur externe à brancher', () => {
  const c = publiee.composants.find((x) => x.id === 'convertisseur-poids');
  assert.deepEqual([c.reference, c.statut, c.comprisDans], ['HX711', 'compris', 'carte']);
  assert.match(c.fonction, /sur la carte/);
  assert.equal(c.remplacants.length, 1);
  assert.match(c.remplacants[0].note, /externe/);
  assert.match(publiee.techniques[c.remplacants[0].reference].connecteur.valeur, /rien à souder/);
});

test('une pièce comprise dans la carte ne demande pas de livraison à part', () => {
  const puce = composant({id: 'puce', prixEur: 0, statut: 'compris', comprisDans: 'carte', vendeur: 'Fabricant'});
  assert.deepEqual(erreurs(donnees([composant(), puce], 10.1)), []);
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
  const incomplet = composant({remplacants: [remplacant({lien: undefined})]});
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

const CHAMPS_TECHNIQUES = [
  'tension', 'courantNormal', 'courantMax', 'commande', 'connecteur', 'cotes', 'masse', 'fixation',
];
for (const champ of CHAMPS_TECHNIQUES) {
  test(`un composant ou un remplaçant sans ${champ} est refusé`, () => {
    const incomplet = technique({[champ]: undefined});
    for (const reference of ['R-1', 'R-2']) {
      const techniques = {'R-1': technique(), 'R-2': technique(), [reference]: incomplet};
      refuse(donnees([composant()], 10.1, {techniques}), new RegExp(`${reference} : ${champ}`));
    }
  });
}

test('un composant sans aucune caractéristique est refusé, sauf au contact des croquettes', () => {
  refuse(donnees([composant()], 10.1, {techniques: {'R-2': technique()}}), /R-1 : tension/);
  assert.deepEqual(erreurs(donnees([imprimee()], 50, {totalMaxEur: 150, techniques: {}})), []);
});

test('une valeur non trouvée s’écrit null, jamais par un texte vide', () => {
  const avec = (masse) => donnees([composant()], 10.1, {techniques: {'R-1': technique({masse}), 'R-2': technique()}});
  assert.deepEqual(erreurs(avec({valeur: null})), []);
  refuse(avec({valeur: ''}), /masse/);
  refuse(avec({valeur: ' ', fiches: ['fiche-1']}), /masse/);
  refuse(avec({fiches: ['fiche-1']}), /masse/);
});

test('une valeur trouvée doit renvoyer à une fiche décrite', () => {
  const masse = (fiches) => technique({masse: {valeur: '210 g', fiches}});
  const avec = (fiches) => donnees([composant()], 10.1, {techniques: {'R-1': masse(fiches), 'R-2': technique()}});
  for (const fiches of [undefined, [], ['inconnue'], ['fiche-1', 'inconnue']]) refuse(avec(fiches), /masse.*fiche/);
});

test('une fiche incomplète, en double ou sans https est refusée', () => {
  const fiche = {id: 'fiche-1', nom: 'Fiche', lien: 'https://exemple.fr/f.pdf'};
  const avec = (fiches) => donnees([composant()], 10.1, {fiches});
  refuse(avec([{...fiche, nom: undefined}]), /fiche-1.*nom/);
  refuse(avec([{...fiche, lien: 'exemple.fr'}]), /fiche-1.*lien/);
  refuse(avec([fiche, fiche]), /fiche-1.*deux fois/);
});

test('un remplaçant doit dire ce qu’il change pour la carte et pour les plans', () => {
  for (const champ of ['carte', 'plans']) {
    const muet = remplacant({ecarts: ecarts({[champ]: undefined})});
    refuse(donnees([composant({remplacants: [muet]})], 10.1), new RegExp(`R-2.*${champ}`));
  }
  refuse(donnees([composant({remplacants: [remplacant({ecarts: undefined})]})], 10.1), /R-2.*carte/);
});

// --- Les cuves comparées pour le réservoir ---

const cuve = (champs = {}) => ({
  reference: 'C-1', vendeur: 'Vendeur', lien: 'https://exemple.fr/c-1', date: '2026-12-16', prixEur: 100,
  prixNote: 'TTC', cotes: '40 L', fond: 'entonnoir', sortie: '140 mm', declare: 'rien', avis: 'bien',
  role: 'retenu', diametreMm: 400, epaisseurMm: 1.5, penteDeg: 60, ...champs,
});
const avecCuves = (...reservoirs) => donnees([composant()], 10.1, {reservoirs});

test('plusieurs cuves publiées, plastique et inox, dont une seule est retenue', () => {
  const matiere = (motif) => publiee.reservoirs.filter((r) => motif.test(r.reference)).length;
  assert.ok(matiere(/inox/) >= 2 && matiere(/PEHD|polyéthylène/) >= 2);
  assert.equal(publiee.reservoirs.filter((r) => r.role === 'retenu').length, 1);
});

test('une cuve sur devis a un prix null, jamais 0 ni absent', () => {
  assert.deepEqual(erreurs(avecCuves(cuve({prixEur: null}))), []);
  for (const prixEur of [0, undefined]) refuse(avecCuves(cuve({prixEur})), /C-1.*prixEur/);
});

test('une cuve sans source, date, déclaration ou cote relue par le modèle est refusée', () => {
  for (const champ of ['lien', 'date', 'declare', 'avis', 'cotes', 'diametreMm', 'penteDeg']) {
    refuse(avecCuves(cuve({[champ]: undefined})), new RegExp(`C-1.*${champ}`));
  }
  refuse(avecCuves(cuve(), cuve()), /une seule/);
  refuse(avecCuves(cuve({role: 'ecarte'})), /une seule/);
});

// --- Ce qui s’achète en plus de la carte électronique (achatsCarte) ---

const achat = (champs = {}) =>
  composant({
    id: 'sonde',
    branchement: 'Deux fils vissés',
    remplacants: [article({reference: 'R-2', branchement: 'Deux fils vissés'})],
    ...champs,
  });
const avecAchats = (achats, totalEur, champs = {}) =>
  donnees([composant()], 10.1, {
    achatsCarte: {composants: achats, livraisons: [livraison()], totalEur, nonCompte: ['Le contact'], ...champs},
  });

test('les achats en plus de la carte ont leur propre total, hors du total des composants', () => {
  assert.deepEqual(erreurs(avecAchats([achat()], 10.1)), []);
  refuse(avecAchats([achat()], 10.2), /achatsCarte.*total/);
  refuse(avecAchats([achat()], 10.1, {nonCompte: []}), /achatsCarte.*nonCompte/);
  refuse(avecAchats([], 0), /achatsCarte.*vide/);
});

test('un achat en plus suit les règles des autres articles', () => {
  for (const champ of ['id', 'fonction', 'reference', 'vendeur', 'lien', 'prixEur', 'statut', 'date']) {
    refuse(avecAchats([achat({[champ]: undefined})], 10.1), new RegExp(champ));
  }
  refuse(avecAchats([achat({remplacants: []})], 10.1), /sonde.*remplaçant/);
  refuse(avecAchats([achat({id: 'moteur'})], 10.1), /moteur.*deux fois/);
  refuse(avecAchats([achat()], 10.1, {livraisons: []}), /livraison.*Vendeur/);
});

test('un achat en plus, remplaçant compris, dit comment il se branche, sans souder ni sertir', () => {
  for (const branchement of [undefined, 'Broches à souder', 'Cosse à sertir']) {
    refuse(avecAchats([achat({branchement})], 10.1), /sonde : branchement/);
    const r = article({reference: 'R-2', branchement});
    refuse(avecAchats([achat({remplacants: [r]})], 10.1), /R-2 : branchement/);
  }
  assert.deepEqual(erreurs(avecAchats([achat({branchement: 'Broches déjà soudées'})], 10.1)), []);
});

test('un article utile au repli seulement dit quand, et ne compte ni dans le total ni dans la livraison', () => {
  const repli = achat({id: 'pilote', vendeur: 'Autre', repli: 'Si le bec passe au moteur pas à pas'});
  assert.deepEqual(erreurs(avecAchats([achat(), repli], 10.1)), []);
  refuse(avecAchats([achat(), {...repli, repli: ' '}], 10.1), /pilote : repli/);
});

const achats = publiee.achatsCarte.composants;
const achete = (id) => achats.find((a) => a.id === id);

test('la liste publiée contient tout ce que JLCPCB ne fournit pas', () => {
  const retenus = achats.filter((a) => !a.repli).map((a) => a.id);
  for (const id of [
    'devkit', 'pile-horloge', 'cable-batterie', 'fusible-batterie', 'sonde-batterie', 'voyant', 'bouton',
    'cordon-secteur', 'cordon-qwiic', 'cordon-usb', 'cordons-male-femelle', 'cordons-male-male', 'cavaliers',
  ]) {
    assert.ok(retenus.includes(id), `${id} manque`);
  }
  for (const id of ['devkit', 'cable-batterie', 'fusible-batterie', 'sonde-batterie', 'cordon-secteur']) {
    assert.ok(achete(id).critique, `${id} doit être critique`);
  }
});

test('l’adaptateur du bloc de 19 V et le pilote pas à pas ne servent qu’au repli', () => {
  assert.match(achete('adaptateur-bloc-19v').repli, /19 V/);
  assert.match(achete('pilote-pas-a-pas').repli, /pas à pas/);
});

const carte = JSON.parse(
  readFileSync(new URL('../docs-site/static/electronique/carte.json', import.meta.url), 'utf8'),
);

test('la DevKitC-1 choisie porte chaque broche là où la carte l’attend', () => {
  const {brochage, brochesPrises, reference} = achete('devkit');
  assert.match(reference, /^ESP32-S3-DevKitC-1-N\d+R8$/); // R16V : GPIO47 en 1,8 V
  assert.deepEqual([brochage.J1.length, brochage.J3.length], [22, 22]);
  assert.ok(carte.broches_esp32.length > 0);
  for (const {broche, connecteur, signal} of carte.broches_esp32) {
    const [rangee, rang] = connecteur.split('-');
    assert.equal(brochage[rangee][rang - 1], broche, connecteur);
    if (signal) assert.ok(!brochesPrises.includes(broche), `${broche} est prise par la DevKitC-1`);
  }
});

test('le fusible acheté est celui que la carte attend', () => {
  assert.match(achete('fusible-batterie').reference, new RegExp(`\\b${carte.fusible_A} A\\b`));
});

test('ce qui se pose sur le socle est un article du commerce, daté, avec ses cotes', () => {
  assert.deepEqual(publiee.socle.map((a) => a.id), ['gamelle', 'bidon', 'rallonge', 'passe-cable']);
  const pose = (champs = {}) => ({...publiee.socle[0], ...champs});
  const avec = (...socle) => donnees([composant()], 10.1, {socle});
  assert.deepEqual(erreurs(avec(pose())), []);
  assert.deepEqual(erreurs(avec(pose({masse: null}))), []);
  for (const champ of ['id', 'fonction', 'reference', 'vendeur', 'lien', 'date', 'prixEur', 'quantite', 'cotes', 'masse', 'declare']) {
    refuse(avec(pose({[champ]: undefined})), new RegExp(`socle.*${champ}`));
  }
  refuse(avec(pose(), pose()), /id présent deux fois/);
});
