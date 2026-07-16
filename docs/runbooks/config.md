# config — runbook (la config déclarative du repo cible)

`src/docsmap/config.py` — charge `.docsmap.toml` à la racine du repo indexé. Jumeau de
code-map/front-map. Absent → défauts génériques. `tomllib` stdlib → **zéro dépendance**.
`INDEX_DIRNAME = ".docsmap"` : **seul lieu** où vit le chemin de l'index dérivé (constante, pas une
clé TOML).

## Config — le contrat de config résolu

`src/docsmap/config.py:18` · consommé par `build.source_files`, `query.check`, `cli._resolve`.
Dataclass **frozen** à trois champs, chacun avec son défaut (convention générique) : `docs_root`
(`"docs"`, racine de la prose à indexer), `glob` (`"**/*.md"`, motif récursif markdown seulement),
`extra` (tuple, fichiers markdown **hors** `docs_root` à inclure aussi — ex. le README racine).
Immuable → une config chargée ne dérive pas en cours d'exécution.

## Config.load() — .docsmap.toml → Config (ou défauts)

`src/docsmap/config.py:28` · appelé par `cli._resolve`.
Entrées : `root`. Sortie : `Config`. Si `<root>/.docsmap.toml` absent → `Config()` (défauts). Sinon
parse le TOML (`tomllib`), lit la table `[sources]` et surcharge champ par champ (`docs`, `glob`,
`extra`), en retombant sur le défaut pour toute clé absente. `extra` est normalisé en tuple (cohérent
avec le champ frozen). C'est le point d'entrée unique de la configuration ; les flags CLI (`--root`)
la complètent en amont via `roots.project_root`.

## Zones non détaillées

- Constantes `CONFIG_FILENAME` / `INDEX_DIRNAME` : lisibles en tête de fichier.
- Le **pourquoi** d'une config déclarative (portabilité, jumeau des autres maps) : `docs/
  architecture.md` § Frontières / Injection.
