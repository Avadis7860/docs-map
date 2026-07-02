"""cli — porte d'entrée unifiée `docsmap` (jumeau doc de `codemap`/`frontmap`).

Une commande, des sous-commandes, un `--root`, un `.docsmap.toml`. `build` écrit l'index ; `where`,
`sections`, `read`, `check` lisent. Sortie JSON stable (chaque verbe renvoie un dict + `engine`) →
consommable par un agent worker.

Sous-commandes :
  build              (re)construit l'index de sections (headings → ancres), incrémental par hash
  where <intention>  « quelle section pour X ? » → fichier:lignes (ranking lexical borné)
  sections           table des matières (headings + ancres) — vue d'ensemble bon marché
  read <file> [ref]  imprime la tranche d'une section (ref = numéro de ligne OU texte de heading)
  check              cohérence + fraîcheur de l'index (stale = signalé, jamais faux-complet)
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from docsmap import __version__
from docsmap.config import INDEX_DIRNAME, Config
from docsmap.core import roots


def _resolve(root_opt: str | None) -> tuple[Path, Path, Config]:
    """Résout (racine, dossier d'index, config) pour toute sous-commande."""
    root = roots.project_root(root_opt)
    return root, root / INDEX_DIRNAME, Config.load(root)


def _emit(data: dict) -> int:
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return 0


def _cmd_build(a: argparse.Namespace) -> int:
    from docsmap import build as build_mod
    root, index_dir, cfg = _resolve(a.root)
    return _emit(build_mod.build(root, index_dir, cfg, force=a.force))


def _cmd_where(a: argparse.Namespace) -> int:
    from docsmap import query
    _, index_dir, _ = _resolve(a.root)
    return _emit(query.where(index_dir, a.intent, top_k=a.top_k))


def _cmd_sections(a: argparse.Namespace) -> int:
    from docsmap import query
    _, index_dir, _ = _resolve(a.root)
    return _emit(query.sections(index_dir))


def _cmd_read(a: argparse.Namespace) -> int:
    from docsmap import query
    root, index_dir, _ = _resolve(a.root)
    res = query.read(index_dir, root, a.file, a.ref)
    _emit(res)
    return 0 if res.get("ok") else 1


def _cmd_check(a: argparse.Namespace) -> int:
    from docsmap import query
    root, index_dir, cfg = _resolve(a.root)
    res = query.check(index_dir, root, cfg)
    _emit(res)
    return 0 if res.get("ok") else 1


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="docsmap", description="index de doc markdown déterministe")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", help="racine du repo (défaut : repère .docsmap.toml/.git depuis le cwd)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("build", parents=[common], help="(re)construit l'index de sections")
    b.add_argument("--force", action="store_true", help="ignore le skip d'idempotence")
    b.set_defaults(func=_cmd_build)

    w = sub.add_parser("where", parents=[common], help="quelle section pour une intention")
    w.add_argument("intent")
    w.add_argument("--top-k", type=int, default=5)
    w.set_defaults(func=_cmd_where)

    s = sub.add_parser("sections", parents=[common], help="table des matières (headings + ancres)")
    s.set_defaults(func=_cmd_sections)

    r = sub.add_parser("read", parents=[common], help="imprime la tranche d'une section")
    r.add_argument("file", help="fichier (chemin relatif ou basename)")
    r.add_argument("ref", nargs="?", help="numéro de ligne dans la section OU texte de heading")
    r.set_defaults(func=_cmd_read)

    c = sub.add_parser("check", parents=[common], help="cohérence + fraîcheur de l'index")
    c.set_defaults(func=_cmd_check)

    return ap


def main(argv: list[str] | None = None) -> int:
    ap = build_parser()
    a = ap.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    raise SystemExit(main())
