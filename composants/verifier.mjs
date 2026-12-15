// Contrôle composants.json : chaque article est achetable et daté, chaque pièce
// critique a un remplaçant, chaque matière au contact des croquettes dit ce que
// son fabricant déclare, et le total est la somme des lignes, livraison comprise.

const STATUTS = ['verifie', 'estime', 'compris'];
const GROUPE_CONTACT = 'Au contact des croquettes';
const centimes = (euros) => Math.round(euros * 100);

function dateValide(date) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date ?? '')) return false;
  const lue = new Date(`${date}T00:00:00Z`);
  return !Number.isNaN(lue.getTime()) && lue.toISOString().startsWith(date);
}

const haut = (ligne) => ligne.prixMaxEur ?? ligne.prixEur ?? 0;
const somme = (lignes, prix) => lignes.reduce((total, ligne) => total + centimes(prix(ligne)), 0);

function manques(objet, champs, nom) {
  return champs.filter((champ) => !objet[champ]).map((champ) => `${nom} : ${champ} manque`);
}

/** Lien, statut, date et fourchette : communs aux articles et aux livraisons. */
function erreursPrix(article, nom) {
  const trouvees = [];
  if (!/^https:\/\/\S+$/.test(article.lien ?? '')) trouvees.push(`${nom} : lien absent ou sans https://`);
  if (!STATUTS.includes(article.statut)) trouvees.push(`${nom} : statut attendu parmi ${STATUTS.join(', ')}`);
  if (!dateValide(article.date)) trouvees.push(`${nom} : date attendue sous la forme AAAA-MM-JJ`);
  if (article.prixMaxEur !== undefined && !(article.statut === 'estime' && article.prixMaxEur > article.prixEur)) {
    trouvees.push(`${nom} : prixMaxEur doit dépasser prixEur, sur un prix estimé`);
  }
  return trouvees;
}

function erreursArticle(article, nom, {matieres, impression, contact}) {
  const trouvees = [...manques(article, ['reference', 'vendeur'], nom), ...erreursPrix(article, nom)];
  const prixJuste =
    Number.isFinite(article.prixEur) && (article.statut === 'compris' ? article.prixEur === 0 : article.prixEur > 0);
  if (!prixJuste) trouvees.push(`${nom} : prixEur absent ou incohérent avec le statut`);
  if ((contact || article.matiere) && !matieres.some((m) => m.id === article.matiere)) {
    trouvees.push(`${nom} : matiere doit nommer une matière décrite`);
  }
  if (article.volumeCm3 !== undefined) {
    const attendu = (tarif) => centimes(article.volumeCm3 * tarif);
    const suivi =
      centimes(article.prixEur) === attendu(impression?.tarifMinEurCm3) &&
      centimes(article.prixMaxEur) === attendu(impression?.tarifMaxEurCm3);
    if (!suivi) trouvees.push(`${nom} : le prix ne vaut pas volumeCm3 × tarif d’impression`);
  }
  return trouvees;
}

/** Les erreurs de la liste, en français ; un tableau vide si tout est juste. */
export function erreurs(liste) {
  const {composants = [], livraisons = [], matieres = [], impression, repereEur, nonCompte = []} = liste;
  const trouvees = [];
  const ids = composants.map((c) => c.id);
  if (!composants.length) trouvees.push('composants : la liste est vide');

  composants.forEach((c, i) => {
    const nom = c.id || `composant n° ${i + 1}`;
    const regles = {matieres, impression, contact: c.groupe === GROUPE_CONTACT};
    trouvees.push(...manques(c, ['id', 'groupe', 'fonction'], nom));
    if (c.id && ids.indexOf(c.id) !== i) trouvees.push(`${nom} : id présent deux fois`);
    trouvees.push(...erreursArticle(c, nom, regles));
    if (c.statut === 'compris' && (c.comprisDans === c.id || !ids.includes(c.comprisDans))) {
      trouvees.push(`${nom} : comprisDans doit nommer un autre composant`);
    }
    if (typeof c.critique !== 'boolean') trouvees.push(`${nom} : critique doit valoir true ou false`);
    const remplacants = c.remplacants ?? [];
    if (c.critique && !remplacants.length) trouvees.push(`${nom} : pièce critique sans remplaçant`);
    for (const r of remplacants) trouvees.push(...erreursArticle(r, `${nom}, remplaçant ${r.reference ?? '?'}`, regles));
  });

  for (const m of matieres) {
    trouvees.push(...manques(m, ['id', 'nom', 'lien', 'declare', 'aConfirmer'], `matière ${m.id ?? '?'}`));
  }

  for (const l of livraisons) {
    const nom = `livraison ${l.vendeur ?? '?'}`;
    trouvees.push(...manques(l, ['vendeur'], nom), ...erreursPrix(l, nom));
    // 0 € est permis : certains vendeurs offrent la livraison.
    if (!(Number.isFinite(l.prixEur) && l.prixEur >= 0)) trouvees.push(`${nom} : prixEur absent ou négatif`);
  }
  for (const vendeur of new Set(composants.map((c) => c.vendeur).filter(Boolean))) {
    const lignes = livraisons.filter((l) => l.vendeur === vendeur).length;
    if (lignes !== 1) trouvees.push(`livraison : une ligne attendue pour ${vendeur}, ${lignes} trouvée(s)`);
  }

  const lignes = [...composants, ...livraisons];
  for (const [nom, affiche, calcule] of [
    ['total', liste.totalEur, somme(lignes, (l) => l.prixEur ?? 0)],
    ['total haut', liste.totalMaxEur, somme(lignes, haut)],
  ]) {
    if (centimes(affiche) !== calcule) trouvees.push(`${nom} : ${affiche} € affichés, ${calcule / 100} € en additionnant`);
  }
  if (!(repereEur > 0)) trouvees.push('repereEur : le repère de budget manque');
  if (!nonCompte.length) trouvees.push('nonCompte : dire ce que le total ne compte pas');
  return trouvees;
}
