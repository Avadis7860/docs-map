"""docsmap — index de doc markdown déterministe et interrogeable (carte + ancre).

Découpe la prose d'un repo (`docs/**/*.md`) en **sections ancrées** (heading → plage de lignes) et
répond « quelle section pour <intention> ? » (`docsmap where`) → le worker lit **cette tranche** au lieu
d'ingérer tout `docs/`. Cœur stdlib-pur : **aucune dépendance**. Jumeau doc de code-map/front-map.
Schéma d'index figé — cf. `docs/architecture.md`.
"""
from __future__ import annotations

__version__ = "0.1.0"
