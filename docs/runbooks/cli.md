# cli — runbook (la porte d'entrée `docsmap`)

`src/docsmap/cli.py` — une commande, cinq sous-commandes, un `--root`, un `.docsmap.toml`. Jumeau
doc de `codemap`/`frontmap`. `build` écrit ; `where`/`sections`/`read`/`check` lisent. Chaque verbe
émet un dict JSON stable (`+ engine`). Contrat de surface CLI **figé** (on change un moteur, pas une
signature — sinon bump + changelog).

## main() — point d'entrée du binaire, et les deux gardes d'honnêteté

`src/docsmap/cli.py:198` · exposé par `pyproject` `[project.scripts] docsmap = "docsmap.cli:main"`.
Entrées : `argv=None`. Construit le parser (`build_parser`), parse, délègue à `a.func(a)` (le
dispatcher de la sous-commande) et propage son code retour. `src/docsmap/__main__.py` fait
`raise SystemExit(main())` — un consommateur sans `.venv/bin` sur son PATH atteint la CLI par
`sys.executable -m docsmap` (parité code-map/front-map).

`main()` fait **trois** choses avant de déléguer :

1. remet `_borrow_warned` à zéro — l'avertissement d'emprunt est un état **par invocation**, pas par
   processus (`main()` est rappelé en test, dans le même processus) ;
2. applique la **garde d'index-absent** aux verbes marqués `needs_index=True`. Sans elle, `sections`
   rendait `{"sections": [], "count": 0}` et `where` `{"hits": []}` — un vide **trompeur** qu'on ne
   pouvait pas distinguer d'une doc sans section ; `read`, lui, accusait « section introuvable » au
   lieu de « pas d'index ». Désormais `{"ok": false, "reason": "index absent — lance `docsmap build`"}`.
   **Le code de retour, lui, ne bouge pas** : `absent_rc` rejoue celui d'avant, verbe par verbe.
3. émet le **signal de péremption** (`_warn_stale`, cf. plus bas) quand l'index existe mais a dérivé.
   Point d'appel **unique** : les trois verbes de lecture passent tous ici, et l'index y est déjà résolu
   → une seule émission par invocation, sans câbler le signal verbe par verbe. **Sauf si l'index a été
   emprunté** (`_borrow_warned`) : voir `_warn_stale`.

## build_parser() — déclare les verbes et leur contrat

`src/docsmap/cli.py:164` · appelé par `main`.
Construit l'`ArgumentParser` `prog="docsmap"` + `--version`. Un parent commun porte `--root`.
Sous-parsers : `build` (`--force`), `where` (`intent`, `--top-k` déf. 5), `sections`, `read`
(`file`, `ref?`), `check`. Chacun câble son `func` via `set_defaults`. **C'est ici que vit le contrat
de verbes/flags** — toute évolution de surface se lit et se modifie à cet endroit.

Les trois verbes de lecture y portent en plus `needs_index=True` et `absent_rc` (0 pour `where` et
`sections`, **1** pour `read`, qui sortait déjà 1 sur échec). `build` et `check` n'en portent aucun.

## _warn_stale() — l'index périmé ne se sert plus en silence

`src/docsmap/cli.py:62` (+ `_fmt_files`, `:54` ; `_STALE_CAP`, `:51`) · appelé par `main()`, une fois par
invocation, sur le retour de `query.freshness`.

Défaut mesuré le **2026-08-01** (axe QE de l'étude `framework-concept-retrieval-gap`) : `docsmap check`
était rouge dans **6 repos sur 6** — 17 fichiers périmés sur 92 — et les trois verbes de lecture servaient
leurs tranches avec **0 octet sur stderr**. `check` savait tout, mais il n'est prescrit nulle part dans la
règle anti-archéologie : les agents lisent par `where`/`sections`/`read`. Un faux-positif coûte plus cher
qu'une absence, parce qu'il supprime le doute qui aurait déclenché la vérification.

Trois décisions **porteuses** :

- **Sur l'état de l'index, pas sur la réponse rendue.** Restreindre l'avertissement aux fichiers cités
  dans les hits serait muet sur les fichiers **jamais indexés** — 9 des 17 constatés — c'est-à-dire là où
  le silence est le plus dangereux : un tel fichier n'apparaît dans aucun hit, par construction.
- **Cap explicite** (`_STALE_CAP = 5` par catégorie, `_fmt_files`) : au-delà, le reste est **compté**
  (`… +N autre(s)`), jamais tu. Même invariant que `check`, qui ne rend jamais un vert partiel.
- **Silence quand l'index est EMPRUNTÉ.** Hacher la doc de la worktree contre le manifest du répertoire
  principal rendrait tout le diff de la feature « périmé » — du bruit par-dessus un avertissement qui dit
  déjà exactement cela. Gardé par `_borrow_warned` dans `main()`.

Canal **stderr**, comme `_warn_borrow` : le JSON de stdout ne bouge pas d'un champ.

## _resolve() — (racine, dossier d'index, config) + emprunt en worktree

`src/docsmap/cli.py:90` · appelé par chaque `_cmd_*`.
Entrées : `root_opt`, `borrow` (kw-only). Résout la racine (`roots.project_root`), déduit
`root/INDEX_DIRNAME` (`.docsmap/`) et charge `Config.load(root)`. Point unique de résolution du
contexte d'exécution — aucune sous-commande ne recompose ce triplet à la main.

`borrow=True` (les 3 verbes de **lecture** + la garde de `main()`) : dans une **worktree liée sans index
propre**, on lit celui du répertoire de travail principal. Motif : l'index est un dérivé gitignoré, donc
`git worktree add` ne l'emporte pas — et la worktree est justement l'endroit où tout le travail se fait.
Trois garde-fous **porteurs** :

- **Les verbes qui écrivent n'empruntent jamais.** `build` écrirait l'index de la feature dans le
  répertoire principal (corruption silencieuse de celui de `dev`). Le critère est « ce verbe écrit-il
  dans `index_dir` ? », **jamais son nom** — dans code-map, `map` est le piège (il appelle `symbols.build`).
- **`check` n'emprunte pas non plus.** Il diagnostique l'index **local** ; répondre avec celui du principal
  transformerait « tu n'as pas d'index ici » en verdict vert sur l'index d'un autre.
- **Fraîcheur annoncée sur stderr, jamais dans le JSON** (`_warn_borrow`, `:35`) : le schéma et les
  signatures sont un contrat inter-consommateurs (`docsmap-index-v1`), une information d'ergonomie CLI
  n'y entre pas.

Cas particulier de `read` : il emprunte l'**index** mais lit le corps sous `root`, c'est-à-dire le fichier
**local**. C'est cohérent (l'index localise, la tranche vient du fichier réel) et c'est précisément le
décalage que l'avertissement stderr annonce si la worktree a déplacé la doc.

Rien à emprunter (le principal n'a pas d'index non plus) ⇒ la garde d'index-absent reprend la main : un
silence honnête, jamais un mensonge. Résolution du répertoire principal : `roots.main_worktree_root`
(voir `docs/runbooks/core.md`).

## _cmd_build / _cmd_where / _cmd_sections / _cmd_read / _cmd_check — les dispatchers

`src/docsmap/cli.py:120` (build), `:129` (where), `:135` (sections), `:141` (read), `:152` (check).
Chaque dispatcher : `_resolve` le contexte, importe paresseusement `build`/`query`, appelle la
fonction cœur, émet le dict (`_emit`). **Codes retour** : `build`/`where`/`sections` → 0 ; `read` et
`check` → `0 si res["ok"] else 1` (ils portent un statut exploitable en shell/CI). Frontière mince entre
l'argparse et le cœur : aucune logique **métier** ici — une seule décision y vit, et elle est
load-bearing. `_cmd_build` **n'emprunte jamais** l'index du répertoire principal, parce que `build`
ÉCRIT dans `index_dir` : emprunter y écrirait l'index de cette worktree par-dessus celui du principal —
la corruption silencieuse exacte que la garde d'emprunt vise. Les dispatchers de LECTURE, eux, peuvent
emprunter. Le critère est « ce verbe écrit-il ? », jamais son nom.

## _emit() / _sentinel() — sérialisation et marqueur de build

`src/docsmap/cli.py:115` · appelé par tous les `_cmd_*`.
`print(json.dumps(data, ensure_ascii=False, indent=2))` puis `return 0`. Source unique du format de
sortie (JSON indenté, accents préservés).

`_sentinel()` (`:28`) rend `build.MANIFEST_NAME` — le marqueur « un build a réellement tourné », celui-là
même que `check` interroge. Import **paresseux** et **sans constante dupliquée**, donc rien qui dérive.

## Zones non détaillées

- Les imports paresseux (`from docsmap import query` dans chaque `_cmd_*`) : détail de démarrage, pas
  de comportement.
- L'intention/le modèle du CLI (pourquoi JSON stable, pourquoi ces verbes) : `docs/architecture.md`
  (`docsmap where "le CLI"`).
