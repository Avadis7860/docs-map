"""Fixtures de test — un repo jetable copié depuis tests/fixtures/sample (noms fictifs only)."""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """Copie la mini-arbo docs/ d'échantillon dans un tmp → racine de repo jetable."""
    dst = tmp_path / "repo"
    shutil.copytree(FIXTURES / "sample", dst)
    return dst
