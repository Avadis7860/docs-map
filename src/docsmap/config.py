"""config — chargement de `.docsmap.toml` (configuration du repo cible).

Jumeau de code-map/front-map : une config **déclarative** à la racine du repo indexé pointe la racine
de la prose markdown (`docs/`) et son motif. Absente → défauts génériques (`docs/**/*.md`). Les flags
CLI surchargent la config. `tomllib` stdlib → zéro dépendance. `INDEX_DIRNAME` est le **seul** lieu où
vit le chemin de l'index dérivé (constante, pas une clé TOML).
"""
from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

CONFIG_FILENAME = ".docsmap.toml"
INDEX_DIRNAME = ".docsmap"  # index dérivé sous <root>/.docsmap/ (jumeau de .frontmap/ / .codemap/)


@dataclass(frozen=True)
class Config:
    """Config résolue d'un repo cible (défauts = convention générique : prose sous `docs/`).

    `extra` = fichiers prose HORS `docs_root` à inclure aussi (ex. le `README.md` racine)."""

    docs_root: str = "docs"          # racine de la prose markdown à indexer
    glob: str = "**/*.md"            # motif des fichiers sous docs_root (récursif)
    extra: tuple[str, ...] = ()      # fichiers markdown supplémentaires hors docs_root

    @staticmethod
    def load(root: Path) -> Config:
        """Charge `<root>/.docsmap.toml` s'il existe, sinon renvoie les défauts."""
        p = Path(root) / CONFIG_FILENAME
        if not p.is_file():
            return Config()
        data = tomllib.loads(p.read_text(encoding="utf-8"))
        src = data.get("sources", {})
        d = Config()
        return Config(
            docs_root=src.get("docs", d.docs_root),
            glob=src.get("glob", d.glob),
            extra=tuple(src.get("extra", list(d.extra))),
        )
