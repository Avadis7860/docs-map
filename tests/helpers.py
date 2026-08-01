"""Helpers de test partagés — layout de worktree liée et semis de la mini-arbo `docs/` d'échantillon.

Extraits de `test_graceful_degradation.py` le 2026-08-01, quand un second module de test (le signal de
péremption) a eu besoin du même couple principal/worktree : un helper de test se partage, il ne se
recopie pas.
"""
from __future__ import annotations

import shutil
from pathlib import Path

FIXTURES = Path(__file__).parent / "fixtures"


def fake_worktree(tmp_path: Path, name: str = "essai") -> tuple[Path, Path]:
    """Fabrique le layout d'une worktree LIÉE **à la main**, sans aucun binaire git :

        principal/.git/worktrees/<name>/commondir   contient `../..`  → principal/.git
        detachee/.git                               contient `gitdir: <abs>/principal/.git/worktrees/<name>`

    C'est exactement ce qu'écrit `git worktree add` — le tester ainsi garde le cœur stdlib-pur (les tests
    ne dépendent ni de la présence de git, ni de sa version)."""
    principal = tmp_path / "principal"
    detachee = tmp_path / "detachee"
    gitdir = principal / ".git" / "worktrees" / name
    gitdir.mkdir(parents=True)
    (gitdir / "commondir").write_text("../..\n", encoding="utf-8")
    detachee.mkdir()
    (detachee / ".git").write_text(f"gitdir: {gitdir}\n", encoding="utf-8")
    return principal, detachee


def seed_docs(root: Path) -> None:
    """Copie la mini-arbo `docs/` d'échantillon sous `root` (le repo jetable de `conftest.repo`, mais à un
    emplacement choisi — ici les deux racines d'un couple principal/worktree)."""
    shutil.copytree(FIXTURES / "sample" / "docs", root / "docs")
