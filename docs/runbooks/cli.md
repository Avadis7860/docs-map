# cli — runbook (la porte d'entrée `docsmap`)

`src/docsmap/cli.py` — une commande, cinq sous-commandes, un `--root`, un `.docsmap.toml`. Jumeau
doc de `codemap`/`frontmap`. `build` écrit ; `where`/`sections`/`read`/`check` lisent. Chaque verbe
émet un dict JSON stable (`+ engine`). Contrat de surface CLI **figé** (on change un moteur, pas une
signature — sinon bump + changelog).

## main() — point d'entrée du binaire

`src/docsmap/cli.py:100` · exposé par `pyproject` `[project.scripts] docsmap = "docsmap.cli:main"`.
Entrées : `argv=None`. Construit le parser (`build_parser`), parse, délègue à `a.func(a)` (le
dispatcher de la sous-commande) et propage son code retour. `__main__` fait `raise SystemExit(main())`.

## build_parser() — déclare les verbes et leur contrat

`src/docsmap/cli.py:70` · appelé par `main`.
Construit l'`ArgumentParser` `prog="docsmap"` + `--version`. Un parent commun porte `--root`.
Sous-parsers : `build` (`--force`), `where` (`intent`, `--top-k` déf. 5), `sections`, `read`
(`file`, `ref?`), `check`. Chacun câble son `func` via `set_defaults`. **C'est ici que vit le contrat
de verbes/flags** — toute évolution de surface se lit et se modifie à cet endroit.

## _resolve() — (racine, dossier d'index, config) pour toute sous-commande

`src/docsmap/cli.py:25` · appelé par chaque `_cmd_*`.
Entrées : `root_opt`. Résout la racine (`roots.project_root`), déduit `root/INDEX_DIRNAME`
(`.docsmap/`) et charge `Config.load(root)`. Point unique de résolution du contexte d'exécution —
aucune sous-commande ne recompose ce triplet à la main.

## _cmd_build / _cmd_where / _cmd_sections / _cmd_read / _cmd_check — les dispatchers

`src/docsmap/cli.py:36` (build), `:42` (where), `:48` (sections), `:54` (read), `:62` (check).
Chaque dispatcher : `_resolve` le contexte, importe paresseusement `build`/`query`, appelle la
fonction cœur, émet le dict (`_emit`). **Codes retour** : `build`/`where`/`sections` → 0 ; `read` et
`check` → `0 si res["ok"] else 1` (ils portent un statut exploitable en shell/CI). C'est la
frontière mince entre l'argparse et le cœur : aucune logique métier ici.

## _emit() — sérialisation de sortie

`src/docsmap/cli.py:31` · appelé par tous les `_cmd_*`.
`print(json.dumps(data, ensure_ascii=False, indent=2))` puis `return 0`. Source unique du format de
sortie (JSON indenté, accents préservés).

## Zones non détaillées

- Les imports paresseux (`from docsmap import query` dans chaque `_cmd_*`) : détail de démarrage, pas
  de comportement.
- L'intention/le modèle du CLI (pourquoi JSON stable, pourquoi ces verbes) : `docs/architecture.md`
  (`docsmap where "le CLI"`).
