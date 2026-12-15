# Écarts avec le pack

Modifications faites dans ce dépôt sur des fichiers qui viennent de `workflow-agents-pack` (skills, hooks, scripts, `agents/docs/`, modèles docs-site). Un `/up` (`update-from-pack.sh`) **écrase** ces fichiers : tant qu’une ligne est **à reporter**, le hook `bloque-up-ecarts-pack` refuse `/up`. Reporter d’abord dans le pack (skill **`remonter-au-pack`**, `/rap`), puis passer le statut à **reporté** (ou **abandonné** si la modification ne doit pas survivre).

Ce qui est propre au projet (skill ou hook absent du pack, valeurs de `agents/roles.yml`, `AGENTS.md`) n’a pas sa place ici : `/up` ne l’écrase pas.

| Date | Sujet | Fichiers du dépôt | Où dans le pack | Statut |
| --- | --- | --- | --- | --- |
| 2026-12-15 | Bandeau d’avancement : le nom du projet est lu dans le titre `# <Nom>` du README au lieu de « BBASS AGENTS IA » ; bloqueur d’un autre dépôt. Repris d’alektor | `scripts/avancement-feuille-de-route.mjs`, `scripts/deblocages-feuille-de-route.mjs` et son test, `docs/dev/feuille-de-route/README.md`, copies sous `agents/skills/process/initialise-le-repo/references/` (et `.claude/`, `.cursor/`) | `skills/process/initialise-le-repo/references/` | reporté (branche `remontee-alektor-2026-12-11` du pack, pas encore fusionnée) |
| 2026-12-15 | Couleurs du thème du site : `--bbass-*` renommées `--eumaios-*` | `docs-site/src/components/*.module.css` (listés dans `docs-site/PACK_OWNED.txt`) | modèles `docs-site/src/components/*.module.css` | à reporter |
