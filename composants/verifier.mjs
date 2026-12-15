// Contrôle composants.json : chaque article est achetable et daté, chaque pièce
// critique a un remplaçant, et le total est la somme des lignes.

const STATUTS = ['verifie', 'estime', 'compris'];
const centimes = (euros) => Math.round(euros * 100);

function dateValide(date) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date ?? '')) return false;
  const lue = new Date(`${date}T00:00:00Z`);
  return !Number.isNaN(lue.getTime()) && lue.toISOString().startsWith(date);
}

function erreursArticle(article, nom) {
  const trouvees = ['reference', 'vendeur']
    .filter((champ) => !article[champ])
    .map((champ) => `${nom} : ${champ} manque`);
  if (!/^https:\/\/\S+$/.test(article.lien ?? '')) trouvees.push(`${nom} : lien absent ou sans https://`);
  if (!STATUTS.includes(article.statut)) trouvees.push(`${nom} : statut attendu parmi ${STATUTS.join(', ')}`);
  if (!dateValide(article.date)) trouvees.push(`${nom} : date attendue sous la forme AAAA-MM-JJ`);
  const prixJuste =
    Number.isFinite(article.prixEur) && (article.statut === 'compris' ? article.prixEur === 0 : article.prixEur > 0);
  if (!prixJuste) trouvees.push(`${nom} : prixEur absent ou incohérent avec le statut`);
  return trouvees;
}

/** Les erreurs de la liste, en français ; un tableau vide si tout est juste. */
export function erreurs({composants = [], totalEur, nonCompte = []}) {
  const trouvees = [];
  const ids = composants.map((c) => c.id);
  if (!composants.length) trouvees.push('composants : la liste est vide');

  composants.forEach((c, i) => {
    const nom = c.id || `composant n° ${i + 1}`;
    for (const champ of ['id', 'groupe', 'fonction']) if (!c[champ]) trouvees.push(`${nom} : ${champ} manque`);
    if (c.id && ids.indexOf(c.id) !== i) trouvees.push(`${nom} : id présent deux fois`);
    trouvees.push(...erreursArticle(c, nom));
    if (c.statut === 'compris' && (c.comprisDans === c.id || !ids.includes(c.comprisDans))) {
      trouvees.push(`${nom} : comprisDans doit nommer un autre composant`);
    }
    if (typeof c.critique !== 'boolean') trouvees.push(`${nom} : critique doit valoir true ou false`);
    const remplacants = c.remplacants ?? [];
    if (c.critique && !remplacants.length) trouvees.push(`${nom} : pièce critique sans remplaçant`);
    for (const r of remplacants) trouvees.push(...erreursArticle(r, `${nom}, remplaçant ${r.reference ?? '?'}`));
  });

  const somme = composants.reduce((total, c) => total + centimes(c.prixEur ?? 0), 0);
  if (centimes(totalEur) !== somme) trouvees.push(`total : ${totalEur} € affichés, ${somme / 100} € en additionnant`);
  if (!nonCompte.length) trouvees.push('nonCompte : dire ce que le total ne compte pas');
  return trouvees;
}
