"""Tests docs-map — parsing des sections, ranking `where`, idempotence, fraîcheur, read/sections."""
from __future__ import annotations

from pathlib import Path

from docsmap import query
from docsmap.build import build, parse_sections
from docsmap.config import INDEX_DIRNAME, Config

FIXTURES = Path(__file__).parent / "fixtures"


def _build(repo: Path):
    idx = repo / INDEX_DIRNAME
    return idx, build(repo, idx, Config())


def test_build_counts(repo: Path) -> None:
    idx, res = _build(repo)
    assert res["skipped"] is False
    assert res["files"] == 2
    assert res["sections"] == 5  # 3 (architecture) + 2 (guide)


def test_parse_line_ranges() -> None:
    text = (FIXTURES / "sample" / "docs" / "architecture.md").read_text(encoding="utf-8")
    secs = parse_sections("docs/architecture.md", text, "h")
    triples = [(s["heading"], s["level"], s["start_line"]) for s in secs]
    assert ("Architecture", 1, 1) in triples
    assert ("Adaptateurs — deux axes", 2, 5) in triples
    # sections contiguës, sans chevauchement (une section finit avant que la suivante commence)
    for a, b in zip(secs, secs[1:], strict=False):
        assert a["end_line"] < b["start_line"]
    # le lead d'une section = sa 1re ligne de contenu
    adapt = next(s for s in secs if s["heading"].startswith("Adaptateurs"))
    assert adapt["lead"].startswith("Le modèle d'adaptateurs")


def test_where_ranks_expected_section(repo: Path) -> None:
    idx, _ = _build(repo)
    res = query.where(idx, "modèle adaptateurs")
    assert res["hits"], "au moins un hit"
    top = res["hits"][0]
    assert top["heading"] == "Adaptateurs — deux axes"
    assert top["file"] == "docs/architecture.md"
    assert top["lines"] == "5-8"


def test_build_idempotent_skip(repo: Path) -> None:
    idx, _ = _build(repo)
    res2 = build(repo, idx, Config())
    assert res2["skipped"] is True


def test_build_force_rebuilds(repo: Path) -> None:
    idx, _ = _build(repo)
    res2 = build(repo, idx, Config(), force=True)
    assert res2["skipped"] is False


def test_check_fresh_then_stale(repo: Path) -> None:
    idx, _ = _build(repo)
    assert query.check(idx, repo, Config())["ok"] is True
    guide = repo / "docs" / "guide.md"
    guide.write_text(guide.read_text(encoding="utf-8") + "\n## Ajout\n\nNouveau.\n", encoding="utf-8")
    res = query.check(idx, repo, Config())
    assert res["ok"] is False
    assert "docs/guide.md" in res.get("stale", [])


def test_read_slice(repo: Path) -> None:
    idx, _ = _build(repo)
    res = query.read(idx, repo, "architecture.md", "Fraîcheur")
    assert res["ok"] is True
    assert "hash de contenu" in res["text"]


def test_sections_toc(repo: Path) -> None:
    idx, _ = _build(repo)
    res = query.sections(idx)
    assert res["count"] == 5
