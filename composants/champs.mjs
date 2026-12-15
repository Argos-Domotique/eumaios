// Les caractéristiques techniques d’un composant : la seule liste, relue par
// verifier.mjs (qui les exige) et par les tableaux du site (qui les affichent).

export const CHAMPS_CARTE = /** @type {const} */ ([
  ['tension', 'Tension'],
  ['courantNormal', 'Courant normal'],
  ['courantMax', 'Courant maximal'],
  ['commande', 'Commande ou signal'],
  ['connecteur', 'Connecteur'],
]);

export const CHAMPS_PLANS = /** @type {const} */ ([
  ['cotes', 'Cotes'],
  ['masse', 'Masse'],
  ['fixation', 'Fixation'],
]);
