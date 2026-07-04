# docs-map — la carte de la doc, par section

## Ce que c'est

Un CLI **autonome, cœur stdlib-pur** (5ᵉ frère de code-map / front-map) qui découpe la prose d'un repo
(`docs/**/*.md`) en **sections ancrées** (heading → plage de lignes) et répond « **quelle section pour
`<intention>`** ? ». Il n'indexe que les headings + la 1ʳᵉ ligne de chaque section (pas le corps intégral) →
index léger, réponse = `fichier:lignes`.

## Pourquoi l'utiliser avec Claude

Un `CLAUDE.md` mince pointe `docs/` — mais si l'agent lit ces fichiers **en bloc** pour s'orienter, il repart
en **surcharge de contexte**. docs-map applique à la prose la doctrine « **interroge, ne lis pas tout** » (celle
que code-map applique au code, que les catalogs appliquent à la doc tierce) : l'agent lit **la bonne tranche**
au lieu d'ingérer tout `docs/`. Moins de contexte gaspillé, plus de place pour le travail réel.

## En bref

- `docsmap build` — index sous `.docsmap/` (incrémental par hash).
- `docsmap where "<intention>"` — `fichier:lignes` de la section pertinente.
- `docsmap sections` — table des matières · `docsmap read <fichier> "<section>"` — imprime une tranche.
