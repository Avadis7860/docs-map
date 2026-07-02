# CLAUDE.md — docs-map (index de doc markdown déterministe, carte + ancre)

> Lu au début de **chaque** session dans ce repo. Persona `tool-builder`.
> Ce fichier = **règles + index + outils**, PAS la spec. Le détail (intention, modèle, schéma figé,
> frontières) vit dans `docs/` — **interroge-le** (`docsmap where`), ne le recopie pas ici.

## Règles (non négociables)

- **Boucle de travail** : tout changement passe par le skill **`work-loop`** — worktree `feature/<sujet>`
  créée **depuis `dev`**, gate vert, puis `dev` en ff-only. **`main` ne se travaille jamais** : il n'avance
  que promu depuis un `dev` vert. Jamais de commit direct sur `main`/`dev`.
- **Gate avant merge** : `ruff` + `mypy` + `pytest` + **idempotence** (2ᵉ `docsmap build` sur sources
  inchangées → skip) **verts** (skill `quality-gate`). Un acte irréversible (merge/destroy) = **feu vert
  humain, fail-closed**.
- **Anti-boucle** : pas de signature d'API inventée (`re`, `tomllib`, `pathlib`) — lis la stdlib / le code.
  MCP `vault-catalogs` best-effort s'il est branché.
- **Cœur stdlib-pur** : **aucune dépendance** (ni obligatoire ni optionnelle). Un besoin de lib tierce se
  discute (`docs/architecture.md` § Frontières), il ne s'ajoute pas au cœur en douce.
- **Invariants de l'index** (détail dans `docs/architecture.md`) : schéma `sections.jsonl` + signatures CLI
  = **contrat figé** (`docsmap-index-v1` ; on change un moteur, pas une signature → sinon bump + changelog) ·
  **fraîcheur par hash de contenu**, jamais mtime · **carte + ancre** (headings + lead, pas le corps) ·
  **markdown seulement** · **jamais de cap silencieux** (`check` signale `stale`/`removed`).
- Fixtures = mini-arbo `docs/` d'échantillon, noms fictifs (**jamais** un vrai fichier d'un projet réel).

## Index (interroge, ne lis pas en bloc)

La spec vit dans `docs/`. **Ne la lis JAMAIS en entier** — c'est docs-map lui-même qui répond :

```
docsmap where "<intention>"     # → docs/…:lignes de la section pertinente, lis CETTE tranche
docsmap sections                # table des matières
```

- `docs/architecture.md` — intention, le modèle carte+ancre, le CLI, le schéma figé, les frontières.

## Outils à disposition (embarqués dans ce repo)

- **Skills** (`.claude/skills/`) : `work-loop` (boucle de travail sûre, lightweight, sans cockpit) ·
  `quality-gate` (ruff + mypy + pytest + idempotence).
- **Auto-carte** : `docsmap where/sections/read/check` sur la doc de CE repo (docs-map **se dogfoode**).
- **Hook** (`.claude/hooks/post-edit-check.py`) : `py_compile` + `ruff` sur le `.py` touché à chaque édition.
- **Persona** (`.claude/output-styles/tool-builder.md`) : posture outilleur déterministe.
- **Doc tierce** : MCP `vault-catalogs` (`query_catalog` scopé, `read_doc`) s'il est branché.

## Rapport au cockpit (auto-travaillable seul)

Ce repo est **auto-travaillable en autonomie légère** : un clone GitHub suffit pour qu'un worker — IA
`claude` **ou** humain — le fasse évoluer en sûreté via `work-loop`, **sans aucun centre de contrôle**. Le
**cockpit** (forge) **automatise** cette boucle par-dessus ; il est **optionnel**. docs-map est de plus
l'**outil injecté** dans tout projet que le cockpit crée (carte de doc générique). Invariants **identiques**
des deux côtés : worktree `feature` depuis `dev`, gate vert avant merge, `main` protégé, **GO humain sur
l'irréversible**.
