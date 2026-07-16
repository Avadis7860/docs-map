# build — runbook (le seul writer de l'index)

`src/docsmap/build.py` — construit la carte de sections d'un repo de doc markdown. **Seul module qui
écrit** `.docsmap/` ; `query.py` ne fait que lire. Contrat de sortie figé : `CONTRACT_VERSION =
"docsmap-index-v1"`, fichiers `sections.jsonl` + `docsmap.manifest.json`.

## build() — (re)construit l'index, skip idempotent par hash

`src/docsmap/build.py:77` · appelé par `cli._cmd_build` (verbe `docsmap build`).
Entrées : `root, index_dir, cfg, *, force=False`. Sortie : dict `{skipped, files, sections, engine}`
(+ `reason` si skip). Déroulé : liste les sources (`source_files`), lit chaque fichier en
newline-universel, calcule le `sha_text` de chacun → `hashes`. **Skip idempotent** : si le manifest
existant a le même `contract_version` ET les mêmes `file_hashes`, retourne `skipped:true` sans
rien réécrire (fraîcheur par **contenu**, jamais mtime). Sinon re-parse tout (`parse_sections`),
écrit `sections.jsonl` (`jsonl.write_jsonl`) puis le manifest (`json.dumps(..., sort_keys=True)` →
déterministe). `force=True` court-circuite le skip. Invariant : writer unique ; toute écriture de
l'index passe ici.

## parse_sections() — découpe un fichier en sections (schéma figé)

`src/docsmap/build.py:58` · appelé par `build`.
Entrées : `rel, text, file_hash`. Sortie : `list[dict]`, une entrée par heading. Une **section** =
un heading ATX (`^#{1,6} titre`, regex `_HEADING`) et son contenu jusqu'à la ligne précédant le
heading suivant (dernière section → EOF). Chaque dict porte le schéma gelé : `file, heading, level,
start_line, end_line` (tous **1-indexés**, bornes incluses), `lead`, `hash`. Pas de setext
(`===`/`---`). C'est ce schéma que `query._loc` reprojette et que les consommateurs lisent.

## source_files() — liste stable des markdown consommés

`src/docsmap/build.py:28` · appelé par `build` et `query.check`.
Entrées : `root, cfg`. Sortie : `list[Path]` **triée, dédupliquée** (par `resolve()`). Prend
`root/cfg.docs_root` filtré par `cfg.glob` (récursif, markdown seulement), puis ajoute les
`cfg.extra` (fichiers hors `docs/`, ex. un README racine). L'ordre stable + la dédup garantissent un
index déterministe et un `check` fiable.

## _lead() — l'ancre textuelle d'une section

`src/docsmap/build.py:49` · appelé par `parse_sections`.
Première ligne de **contenu** (non vide, non-heading) sous le titre, bornée à 200 caractères. C'est
l'« ancre » du modèle carte+ancre : ce qui s'affiche dans `where`/`sections` sans lire le corps.

## Zones non détaillées

- Constantes de contrat (`CONTRACT_VERSION`, `SECTIONS_NAME`, `MANIFEST_NAME`) et regex `_HEADING` :
  triviales, lisibles en tête de fichier.
- Le **pourquoi** du modèle carte+ancre et le schéma figé vivent dans `docs/architecture.md`
  (`docsmap where "modèle carte et ancre"`), pas ici — ce runbook documente le *comment* du code.
