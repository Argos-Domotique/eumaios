// Contrôle composants.json : chaque article est achetable et daté, chaque pièce
// critique a un remplaçant, chaque matière au contact des croquettes dit ce que
// son fabricant déclare, chaque autre composant a ses caractéristiques pour la
// carte et les plans, et le total est la somme des lignes, livraison comprise.
// Les achats en plus de la carte (achatsCarte) suivent les mêmes règles, avec un
// total à part : ils disent comment ils se branchent au lieu d’une fiche technique.

import {CHAMPS_CARTE, CHAMPS_PLANS} from './champs.mjs';

// Un article « compris » l’est dans un autre de la liste, ou dans la carte électronique.
const CARTE = 'carte';
const STATUTS = ['verifie', 'estime', 'compris'];
const CHAMPS_TECHNIQUES = [...CHAMPS_CARTE, ...CHAMPS_PLANS].map(([champ]) => champ);
const centimes = (euros) => Math.round(euros * 100);

function dateValide(date) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date ?? '')) return false;
  const lue = new Date(`${date}T00:00:00Z`);
  return !Number.isNaN(lue.getTime()) && lue.toISOString().startsWith(date);
}

const lienValide = (lien) => /^https:\/\/\S+$/.test(lien ?? '');
const haut = (ligne) => ligne.prixMaxEur ?? ligne.prixEur ?? 0;
const somme = (lignes, prix) => lignes.reduce((total, ligne) => total + centimes(prix(ligne)), 0);

function manques(objet, champs, nom) {
  return champs.filter((champ) => !objet[champ]).map((champ) => `${nom} : ${champ} manque`);
}

/** Lien, statut, date et fourchette : communs aux articles et aux livraisons. */
function erreursPrix(article, nom) {
  const trouvees = [];
  if (!lienValide(article.lien)) trouvees.push(`${nom} : lien absent ou sans https://`);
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

/** Chaque champ technique a une valeur et sa fiche, ou `valeur: null` : cherchée, non trouvée. */
function erreursTechnique(technique = {}, reference, fiches) {
  const trouvees = [];
  for (const champ of CHAMPS_TECHNIQUES) {
    const {valeur, fiches: citees = []} = technique[champ] ?? {};
    if (valeur === null) continue;
    if (typeof valeur !== 'string' || !valeur.trim()) {
      trouvees.push(`${reference} : ${champ} manque (valeur: null si elle est introuvable)`);
    } else if (!citees.length || !citees.every((id) => fiches.some((f) => f.id === id))) {
      trouvees.push(`${reference} : ${champ} doit renvoyer à une fiche décrite`);
    }
  }
  return trouvees;
}

function erreursComposants(composants, {ids, regles, erreursPropres}) {
  const trouvees = [];
  composants.forEach((c, i) => {
    const nom = c.id || `composant n° ${i + 1}`;
    const contact = c.contactAlimentaire === true;
    trouvees.push(...manques(c, ['id', 'groupe', 'fonction'], nom));
    if (c.id && ids.filter((id) => id === c.id).length > 1) trouvees.push(`${nom} : id présent deux fois`);
    trouvees.push(...erreursArticle(c, nom, {...regles, contact}));
    if (c.statut === 'compris' && (c.comprisDans === c.id || ![...ids, CARTE].includes(c.comprisDans))) {
      trouvees.push(`${nom} : comprisDans doit nommer un autre composant, ou la carte`);
    }
    if (typeof c.critique !== 'boolean') trouvees.push(`${nom} : critique doit valoir true ou false`);
    const remplacants = c.remplacants ?? [];
    if (c.critique && !remplacants.length) trouvees.push(`${nom} : pièce critique sans remplaçant`);
    trouvees.push(...erreursPropres(c, nom, {contact, remplacant: false}));
    for (const r of remplacants) {
      const nomRemplacant = `${nom}, remplaçant ${r.reference ?? '?'}`;
      trouvees.push(...erreursArticle(r, nomRemplacant, {...regles, contact}));
      trouvees.push(...erreursPropres(r, nomRemplacant, {contact, remplacant: true}));
    }
  });
  return trouvees;
}

/** Les cuves comparées pour le réservoir : une seule retenue, avec les cotes que le modèle relit. */
function erreursReservoirs(reservoirs) {
  const trouvees = [];
  reservoirs.forEach((r, i) => {
    const nom = `réservoir ${r.reference ?? `n° ${i + 1}`}`;
    trouvees.push(...manques(r, ['reference', 'vendeur', 'prixNote', 'cotes', 'fond', 'sortie', 'declare', 'avis'], nom));
    if (!lienValide(r.lien)) trouvees.push(`${nom} : lien absent ou sans https://`);
    if (r.declaration !== undefined && !lienValide(r.declaration)) trouvees.push(`${nom} : declaration sans https://`);
    if (!dateValide(r.date)) trouvees.push(`${nom} : date attendue sous la forme AAAA-MM-JJ`);
    // Sans prix publié : null, jamais 0.
    if (r.prixEur !== null && !(r.prixEur > 0)) trouvees.push(`${nom} : prixEur absent (null s’il est sur devis)`);
    if (!['retenu', 'repli', 'ecarte'].includes(r.role)) trouvees.push(`${nom} : role attendu`);
    if (r.role === 'retenu') {
      for (const champ of ['diametreMm', 'epaisseurMm', 'penteDeg']) {
        if (!(r[champ] > 0)) trouvees.push(`${nom} : ${champ} manque`);
      }
    }
  });
  if (reservoirs.filter((r) => r.role === 'retenu').length !== 1) trouvees.push('réservoirs : une seule cuve retenue');
  return trouvees;
}

/** Ce qui se pose sur le socle : des articles du commerce, avec les cotes que le modèle relit. */
function erreursSocle(socle) {
  const trouvees = [];
  socle.forEach((a, i) => {
    const nom = `socle, ${a.id ?? `n° ${i + 1}`}`;
    trouvees.push(...manques(a, ['id', 'fonction', 'reference', 'vendeur', 'cotes', 'declare'], nom));
    if (!lienValide(a.lien)) trouvees.push(`${nom} : lien absent ou sans https://`);
    if (!dateValide(a.date)) trouvees.push(`${nom} : date attendue sous la forme AAAA-MM-JJ`);
    if (!(a.prixEur > 0)) trouvees.push(`${nom} : prixEur absent`);
    if (!(Number.isInteger(a.quantite) && a.quantite > 0)) trouvees.push(`${nom} : quantite attendue`);
    // Cherchée, non trouvée : null, jamais absente.
    if (a.masse === undefined) trouvees.push(`${nom} : masse manque (null si elle est introuvable)`);
    if (socle.findIndex((autre) => autre.id === a.id) !== i) trouvees.push(`${nom} : id présent deux fois`);
  });
  return trouvees;
}

/** Une ligne de livraison par vendeur retenu. */
function erreursLivraisons(livraisons, composants) {
  const trouvees = [];
  for (const l of livraisons) {
    const nom = `livraison ${l.vendeur ?? '?'}`;
    trouvees.push(...manques(l, ['vendeur'], nom), ...erreursPrix(l, nom));
    // 0 € est permis : certains vendeurs offrent la livraison.
    if (!(Number.isFinite(l.prixEur) && l.prixEur >= 0)) trouvees.push(`${nom} : prixEur absent ou négatif`);
  }
  for (const vendeur of new Set(composants.filter((c) => c.comprisDans !== CARTE).map((c) => c.vendeur).filter(Boolean))) {
    const lignes = livraisons.filter((l) => l.vendeur === vendeur).length;
    if (lignes !== 1) trouvees.push(`livraison : une ligne attendue pour ${vendeur}, ${lignes} trouvée(s)`);
  }
  return trouvees;
}

function erreurTotal(nom, affiche, calcule) {
  return centimes(affiche) === calcule
    ? []
    : [`${nom} : ${affiche} € affichés, ${calcule / 100} € en additionnant`];
}

/** Rien à souder ni à sertir : chaque achat en plus dit comment il se branche. */
function erreursBranchement(article, nom) {
  return !article.branchement?.trim() || /\b(souder|sertir)\b/i.test(article.branchement)
    ? [`${nom} : branchement attendu, sans rien à souder ni à sertir`]
    : [];
}

/** Ce qui s’achète en plus de la carte électronique. Un article de `repli` reste hors du total. */
function erreursAchatsCarte({composants = [], livraisons = [], totalEur, nonCompte = []}, {ids, regles}) {
  const retenus = composants.filter((c) => c.repli === undefined);
  const trouvees = [
    ...erreursComposants(composants, {ids, regles, erreursPropres: erreursBranchement}),
    ...composants
      .filter((c) => c.repli !== undefined && !c.repli?.trim())
      .map((c) => `${c.id} : repli doit dire quand l’article devient utile`),
    ...erreursLivraisons(livraisons, retenus),
    ...erreurTotal('total', totalEur, somme([...retenus, ...livraisons], (l) => l.prixEur ?? 0)),
  ];
  for (const ligne of [...composants, ...livraisons]) {
    // Un seul total : une fourchette y serait perdue.
    if (ligne.prixMaxEur !== undefined) trouvees.push(`${ligne.id ?? ligne.vendeur} : prixMaxEur n’est pas prévu ici`);
  }
  if (!composants.length) trouvees.push('la liste est vide');
  if (!nonCompte.length) trouvees.push('nonCompte : dire ce que le total ne compte pas');
  return trouvees.map((e) => `achatsCarte, ${e}`);
}

/** Les erreurs de la liste, en français ; un tableau vide si tout est juste. */
export function erreurs(liste) {
  const {composants = [], livraisons = [], matieres = [], impression, repereEur, nonCompte = []} = liste;
  const {techniques = {}, fiches = [], achatsCarte, reservoirs, socle} = liste;
  const trouvees = [];
  const ids = [...composants, ...(achatsCarte?.composants ?? [])].map((c) => c.id);
  const regles = {matieres, impression};
  if (!composants.length) trouvees.push('composants : la liste est vide');

  const erreursPropres = (article, nom, {contact, remplacant}) =>
    remplacant && !contact ? manques(article.ecarts ?? {}, ['carte', 'plans'], `${nom}, ecarts`) : [];
  trouvees.push(...erreursComposants(composants, {ids, regles, erreursPropres}));
  if (achatsCarte) trouvees.push(...erreursAchatsCarte(achatsCarte, {ids, regles}));

  // Les pièces au contact des croquettes seront dessinées ou découpées : pas de fiche à relire.
  const achetes = composants.filter((c) => !c.contactAlimentaire).flatMap((c) => [c, ...(c.remplacants ?? [])]);
  for (const reference of new Set(achetes.map((a) => a.reference).filter(Boolean))) {
    trouvees.push(...erreursTechnique(techniques[reference], reference, fiches));
  }
  fiches.forEach((f, i) => {
    const nom = `fiche ${f.id ?? '?'}`;
    trouvees.push(...manques(f, ['id', 'nom'], nom));
    if (!lienValide(f.lien)) trouvees.push(`${nom} : lien absent ou sans https://`);
    if (fiches.findIndex((autre) => autre.id === f.id) !== i) trouvees.push(`${nom} : id présent deux fois`);
  });

  for (const m of matieres) {
    trouvees.push(...manques(m, ['id', 'nom', 'lien', 'declare', 'aConfirmer'], `matière ${m.id ?? '?'}`));
  }

  if (reservoirs) trouvees.push(...erreursReservoirs(reservoirs));
  if (socle) trouvees.push(...erreursSocle(socle));

  trouvees.push(...erreursLivraisons(livraisons, composants));

  const lignes = [...composants, ...livraisons];
  trouvees.push(...erreurTotal('total', liste.totalEur, somme(lignes, (l) => l.prixEur ?? 0)));
  trouvees.push(...erreurTotal('total haut', liste.totalMaxEur, somme(lignes, haut)));
  if (!(repereEur > 0)) trouvees.push('repereEur : le repère de budget manque');
  if (!nonCompte.length) trouvees.push('nonCompte : dire ce que le total ne compte pas');
  return trouvees;
}
