# query — runbook (navigation read-only de l'index)

`src/docsmap/query.py` — les verbes de lecture. **Ne parse jamais** la doc (build.py est le seul
writer) : charge `.docsmap/sections.jsonl` et le reprojette. Chaque fonction renvoie un dict JSON
stable terminé par `"engine": "docsmap-v1"` → consommable par un agent worker.

## where() — quelle section pour une intention

`src/docsmap/query.py:28` · appelé par `cli._cmd_where` (verbe `docsmap where "<intention>"`).
Entrées : `index_dir, intent, top_k=5`. Sortie : `{intent, hits, engine}`, `hits` = top-k
localisations `{file, heading, level, lines, lead, score}` triées par score décroissant puis
`file`/`start_line`. Tokenise l'intention (`text.tokenize`) et score chaque section sur
`heading` (pondéré) + `lead` via `text.score` ; ne garde que `score > 0`. **Invariant carte+ancre** :
le **corps** n'est pas indexé — une requête sur du contenu profond relève d'une escalade FTS
(cf. `docs/architecture.md`). C'est le verbe anti-archéologie : « où lire pour X ».

## sections() — table des matières

`src/docsmap/query.py:45` · appelé par `cli._cmd_sections` (verbe `docsmap sections`).
Entrées : `index_dir`. Sortie : `{sections, count, engine}` — **toutes** les sections
(`file, heading, level, lines, lead`) triées par `file`/`start_line`. Vue d'ensemble bon marché :
se repérer sans scorer ni lire aucun corps.

## read() — imprime la tranche d'UNE section

`src/docsmap/query.py:51` · appelé par `cli._cmd_read` (verbe `docsmap read <file> [ref]`).
Entrées : `index_dir, root, file, ref=None`. Résolution de la cible : `ref` numérique → la section
dont `start_line ≤ ref ≤ end_line` ; `ref` texte → meilleur score de heading (`text.score`) ; **sans
`ref`** → réussit seulement si le fichier n'a qu'une section. `file` matche le chemin relatif OU le
basename. Cible trouvée → lit le fichier et renvoie `{ok:true, ...loc, text}` (les lignes
`start_line..end_line`). Sinon `{ok:false, reason, candidates}` (les sections du fichier). C'est
l'étape de **pull** : on tire le corps seulement après avoir localisé via `where`/`sections`.

## freshness() — l'état de péremption brut (source unique du calcul)

`src/docsmap/query.py:78` · appelé par `check()` **et** par `cli.main()` (le signal de péremption).
Entrées : `index_dir, root, cfg`. Re-hache les sources courantes (`source_files` + `sha_text`) et compare
aux `file_hashes` du manifest. Sortie **interne** :
`{ok, files, unindexed, drifted, removed, contract_ok, engine}` — ou le verdict `{ok:false, reason}` d'un
index absent/illisible, reconnaissable à l'**absence de la clé `files`** (c'est le discriminant des deux
appelants). Manifest absent → « index absent — lance `docsmap build` » ; JSON cassé → « manifest illisible ».

Trois catégories **délibérément distinctes**, parce qu'elles ne coûtent pas la même chose au lecteur :

- `unindexed` — sur disque, **jamais** dans l'index : le fichier est **absent** de toute réponse (silence) ;
- `drifted` — indexé mais modifié depuis : les **lignes servies** pour lui sont fausses (faux-positif) ;
- `removed` — indexé, disparu du disque : l'index sert les sections d'un fichier qui n'existe plus.

Le calcul de fraîcheur vit **ici et nulle part ailleurs** : `check` le formate, `cli._warn_stale` le rend.
Coût mesuré : 46 fichiers / 310 Ko re-hachés ≈ **1 ms** — assez bon marché pour tourner à *chaque* verbe de
lecture, ce qui est tout l'objet du signal.

## check() — cohérence + fraîcheur (jamais faux-complet)

`src/docsmap/query.py:109` · appelé par `cli._cmd_check` (verbe `docsmap check`).
Entrées : `index_dir, root, cfg`. **Formateur de `freshness()`** — sortie inchangée depuis la genèse :
`{ok, files, engine}` + `stale` (`unindexed` + `drifted` **aplatis** et triés), `removed`, `reason` si le
`contract_version` a changé. `ok` seulement si aucun `stale`/`removed` et contrat à jour. **Invariant :
jamais de cap silencieux** — un décalage est toujours signalé, pas masqué.

Pourquoi `stale` reste aplati alors que `freshness` distingue : le schéma et les signatures sont un
contrat inter-consommateurs (`docsmap-index-v1`), les séparer ici coûterait un bump et un rebuild d'index
partout pour un gain nul. C'est le **signal stderr** qui porte la distinction, pas l'enveloppe JSON.

## Zones non détaillées

- Helpers privés `_load` (lit `sections.jsonl`) et `_loc` (reprojection du schéma vers la vue
  publique) : triviaux.
- La sémantique du scoring elle-même est documentée dans `core.md` (`text.score`/`tokenize`).
