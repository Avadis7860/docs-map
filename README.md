# docs-map

**Index de doc markdown déterministe et interrogeable par un agent.** Découpe la prose d'un repo
(`docs/**/*.md`) en **sections ancrées** (heading → plage de lignes) et répond « quelle section pour
`<intention>` ? » — pour qu'un worker (IA ou humain) lise **la bonne tranche** au lieu d'ingérer tout
`docs/`. 5ᵉ frère de code-map / front-map ; **cœur stdlib-pur, aucune dépendance**.

## Pourquoi

Un `CLAUDE.md` mince pointe `docs/` — mais si le worker lit ces fichiers **en bloc** pour s'orienter, il
repart en surcharge de contexte. docs-map applique à la prose la doctrine que le vault applique déjà au
code (`code-map`) et à la doc tierce (`catalogs`) : **interroge, ne lis pas tout**.

## Installation

```bash
pip install -e .            # cœur seul (zéro dépendance)
pip install -e '.[dev]'     # + pytest / ruff / mypy
```

## Usage

```bash
docsmap build                            # (re)construit l'index sous .docsmap/ (incrémental par hash)
docsmap where "modèle d'adaptateurs"     # → fichier:lignes de la section la plus pertinente
docsmap sections                         # table des matières (headings + ancres)
docsmap read docs/architecture.md "Frontières"   # imprime la tranche d'une section
docsmap check                            # cohérence + fraîcheur (stale signalé)
```

`--root <repo>` cible un autre repo ; sinon la racine est repérée par `.docsmap.toml` / `.git`.

## Modèle : carte + ancre

docs-map n'indexe **que les headings + la 1re ligne** de chaque section (pas le corps intégral) → index
minuscule, déterministe, offline. `where` fait un ranking lexical borné sur ce vocabulaire. Une requête sur
du contenu profond relève de l'escalade FTS (non implémentée : le corpus visé est curé et petit). Schéma
d'index **figé** — cf. `docs/architecture.md`.

## Configuration

Optionnelle : `.docsmap.toml` à la racine du repo cible (défauts : `docs/**/*.md`). Cf. l'échantillon commenté.

## Licence

Propriétaire — AvAgency (avagency.pro).
