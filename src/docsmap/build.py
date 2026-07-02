"""build — construit l'index de sections (carte + ancre) d'un repo de doc markdown.

**Seul writer** (query.py ne fait que lire). Parse les headings markdown (`^#{1,6} `) : une **section**
par heading, de la ligne du heading à la ligne précédant le heading suivant (dernière section → EOF).
Écrit `.docsmap/sections.jsonl` + `docsmap.manifest.json`.

Fraîcheur **par hash de CONTENU** (jamais mtime) : deux builds sur sources inchangées → **skip
idempotent**. Déterministe : fichiers triés, JSON `sort_keys`. Schéma de sortie **figé** — cf.
`docs/architecture.md`.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from docsmap.config import Config
from docsmap.core import hashing, jsonl, roots

CONTRACT_VERSION = "docsmap-index-v1"
SECTIONS_NAME = "sections.jsonl"
MANIFEST_NAME = "docsmap.manifest.json"

# Un heading ATX : 1-6 `#`, au moins un espace, un titre non vide. (Pas de setext `===`/`---`.)
_HEADING = re.compile(r"^(#{1,6})[ \t]+(.*\S)[ \t]*$")


def source_files(root: Path, cfg: Config) -> list[Path]:
    """Liste triée, stable, dédupliquée des fichiers markdown consommés (docs_root/glob + extra)."""
    root = Path(root)
    out: list[Path] = []
    seen: set[Path] = set()
    base = root / cfg.docs_root
    if base.is_dir():
        for p in sorted(base.glob(cfg.glob)):
            rp = p.resolve()
            if p.is_file() and rp not in seen:
                seen.add(rp)
                out.append(p)
    for extra in cfg.extra:
        p = root / extra
        rp = p.resolve()
        if p.is_file() and rp not in seen:
            seen.add(rp)
            out.append(p)
    return out


def _lead(lines: list[str], start_idx: int, end_idx: int) -> str:
    """Première ligne de contenu (non vide, non-heading) dans (start_idx, end_idx], bornée à 200 car."""
    for i in range(start_idx + 1, end_idx + 1):
        s = lines[i].strip()
        if s and not _HEADING.match(lines[i]):
            return s[:200]
    return ""


def parse_sections(rel: str, text: str, file_hash: str) -> list[dict]:
    """Découpe un fichier markdown en sections délimitées par ses headings (schéma figé)."""
    lines = text.split("\n")
    heads = [(i, m) for i, ln in enumerate(lines) if (m := _HEADING.match(ln))]
    out: list[dict] = []
    for k, (idx, m) in enumerate(heads):
        end = (heads[k + 1][0] - 1) if k + 1 < len(heads) else (len(lines) - 1)
        out.append({
            "file": rel,
            "heading": m.group(2).strip(),
            "level": len(m.group(1)),
            "start_line": idx + 1,          # 1-indexé, la ligne du heading
            "end_line": end + 1,            # 1-indexé, dernière ligne de la section (incluse)
            "lead": _lead(lines, idx, end),
            "hash": file_hash,
        })
    return out


def build(root: Path, index_dir: Path, cfg: Config, *, force: bool = False) -> dict:
    """(Re)construit l'index. Skip idempotent si le manifest atteste des mêmes hachages de contenu."""
    root = Path(root)
    index_dir = Path(index_dir)
    files = source_files(root, cfg)
    texts = {roots.rel(root, p): p.read_text(encoding="utf-8") for p in files}
    hashes = {rel: hashing.sha_text(t) for rel, t in texts.items()}

    manifest_path = index_dir / MANIFEST_NAME
    if not force and manifest_path.is_file():
        try:
            prev = json.loads(manifest_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            prev = {}
        if prev.get("contract_version") == CONTRACT_VERSION and prev.get("file_hashes") == hashes:
            return {"skipped": True, "reason": "sources inchangées",
                    "files": len(files), "sections": prev.get("counts", {}).get("sections", 0),
                    "engine": CONTRACT_VERSION}

    sections: list[dict] = []
    for rel, t in texts.items():
        sections.extend(parse_sections(rel, t, hashes[rel]))
    n = jsonl.write_jsonl(index_dir / SECTIONS_NAME, sections)

    index_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "contract_version": CONTRACT_VERSION,
        "counts": {"files": len(files), "sections": n},
        "file_hashes": hashes,
    }
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return {"skipped": False, "files": len(files), "sections": n, "engine": CONTRACT_VERSION}
