"""dégradation gracieuse — index absent et emprunt en worktree (jumeau de code-map/front-map).

1. **index absent** : les verbes de LECTURE rendaient un vide TROMPEUR — `sections` → `{"sections": [],
   "count": 0}`, `where` → `{"hits": []}`, `read` → « section introuvable ». Impossible de distinguer
   « cette doc n'a pas de section » de « personne n'a bâti l'index ». Ils rendent désormais un message
   actionnable, **sans changer leur code de retour**.
2. **emprunt** : les index dérivés ne sont pas versionnés, `git worktree add` ne les emporte donc pas — un
   verbe de lecture emprunte celui du répertoire de travail principal et l'annonce sur stderr, au lieu de
   renvoyer « index absent » là où tout le travail se fait.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from docsmap import cli
from docsmap.build import MANIFEST_NAME, build
from docsmap.config import INDEX_DIRNAME, Config
from docsmap.core import roots

FIXTURES = Path(__file__).parent / "fixtures"

READ_CMDS = [
    ["where", "fraicheur"],
    ["sections"],
    ["read", "architecture.md", "Fraîcheur"],
]
ABSENT_RC = {"where": 0, "sections": 0, "read": 1}   # rc d'AVANT, à préserver verbe par verbe


@pytest.mark.parametrize("argv", READ_CMDS, ids=[c[0] for c in READ_CMDS])
def test_read_verbs_degrade_when_index_absent(tmp_path: Path, capsys, argv):
    """Le vide trompeur refermé — et le rc d'origine conservé (`read` sortait déjà 1 sur échec)."""
    rc = cli.main([*argv, "--root", str(tmp_path)])       # tmp_path n'a AUCUN .docsmap/
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] is False
    assert "docsmap build" in out["reason"]               # actionnable : nomme la commande de sortie
    assert rc == ABSENT_RC[argv[0]]                       # aucun consommateur shell ne change de branche


def test_check_keeps_its_own_absent_verdict(tmp_path: Path, capsys):
    """`check` n'est PAS guardé : il diagnostique l'absence lui-même, et c'est sa raison d'être."""
    rc = cli.main(["check", "--root", str(tmp_path)])
    out = json.loads(capsys.readouterr().out)
    assert rc == 1 and out["ok"] is False
    assert "docsmap build" in out["reason"]


def test_read_verbs_work_once_index_built(repo: Path, capsys):
    """Contrôle positif : la garde est non intrusive dès que l'index existe."""
    build(repo, repo / INDEX_DIRNAME, Config())
    rc = cli.main(["sections", "--root", str(repo)])
    out = json.loads(capsys.readouterr().out)
    assert rc == 0 and out["count"] == 5
    assert "ok" not in out                                # la sortie nominale n'a PAS bougé


# --- emprunt d'index en worktree liée ---------------------------------------------------------------

def _fake_worktree(tmp_path: Path, name: str = "essai") -> tuple[Path, Path]:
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


def _seed_docs(root: Path) -> None:
    """Copie la mini-arbo `docs/` d'échantillon sous `root` (le repo jetable de `conftest.repo`, mais à un
    emplacement choisi — ici les deux racines d'un couple principal/worktree)."""
    shutil.copytree(FIXTURES / "sample" / "docs", root / "docs")


def test_main_worktree_root_resolves_linked_worktree(tmp_path: Path):
    principal, detachee = _fake_worktree(tmp_path)
    assert roots.main_worktree_root(detachee) == principal.resolve()


@pytest.mark.parametrize("wreck", ["repo-normal", "gitfile-illisible", "commondir-absent"], ids=str)
def test_main_worktree_root_is_none_on_anything_unexpected(tmp_path: Path, wreck: str):
    """Fail-soft : aucune racine DEVINÉE. La moindre déviation rend None (l'appelant garde son
    comportement d'origine), plutôt qu'un chemin plausible mais faux."""
    if wreck == "repo-normal":
        (tmp_path / ".git").mkdir()                       # repo classique : `.git` est un RÉPERTOIRE
    elif wreck == "gitfile-illisible":
        (tmp_path / ".git").write_text("ceci n'est pas un gitfile\n", encoding="utf-8")
    else:
        gitdir = tmp_path / "ailleurs"                    # gitfile valide mais sans `commondir`
        gitdir.mkdir()
        (tmp_path / ".git").write_text(f"gitdir: {gitdir}\n", encoding="utf-8")
    assert roots.main_worktree_root(tmp_path) is None


def test_read_verb_borrows_main_index_from_worktree(tmp_path: Path, capsys):
    """LE TROU REFERMÉ : dans une worktree sans index (cas par défaut, les index sont gitignorés), un verbe
    de lecture répond en empruntant l'index du principal — et l'annonce sur stderr."""
    principal, detachee = _fake_worktree(tmp_path)
    _seed_docs(principal)
    build(principal, principal / INDEX_DIRNAME, Config())
    assert not (detachee / INDEX_DIRNAME).exists()        # la worktree n'a hérité de rien : c'est le défaut

    rc = cli.main(["where", "fraicheur", "--root", str(detachee)])
    cap = capsys.readouterr()
    assert rc == 0
    assert json.loads(cap.out)["hits"]                    # avant : `hits: []` → lecture de docs/ en bloc
    assert "emprunté" in cap.err and str(principal) in cap.err   # fraîcheur annoncée, jamais prétendue
    assert "emprunté" not in cap.out                      # le JSON (contrat `docsmap-index-v1`) n'a PAS bougé


def test_borrow_warning_is_emitted_once(tmp_path: Path, capsys):
    """`main()` résout deux fois (garde `needs_index`, puis le handler) : sans la garde de premier appel,
    l'avertissement sortirait en double."""
    principal, detachee = _fake_worktree(tmp_path)
    _seed_docs(principal)
    build(principal, principal / INDEX_DIRNAME, Config())

    cli.main(["sections", "--root", str(detachee)])
    assert capsys.readouterr().err.count("emprunté") == 1


def test_build_never_borrows_in_worktree(tmp_path: Path, capsys):
    """L'anti-régression qui compte : un verbe qui ÉCRIT n'emprunte jamais — il écrirait l'index de la
    feature dans le répertoire principal (corruption silencieuse de celui de `dev`). Le critère est
    « le verbe écrit-il dans `index_dir` ? », jamais son nom."""
    principal, detachee = _fake_worktree(tmp_path)
    _seed_docs(principal)
    build(principal, principal / INDEX_DIRNAME, Config())
    avant = (principal / INDEX_DIRNAME / MANIFEST_NAME).read_bytes()
    _seed_docs(detachee)                                  # la worktree a bien une doc à indexer

    rc = cli.main(["build", "--root", str(detachee)])
    capsys.readouterr()
    assert rc == 0
    assert (detachee / INDEX_DIRNAME / MANIFEST_NAME).is_file()                  # écrit CHEZ ELLE
    assert (principal / INDEX_DIRNAME / MANIFEST_NAME).read_bytes() == avant     # le principal intact


def test_check_never_borrows_in_worktree(tmp_path: Path, capsys):
    """`check` n'emprunte pas non plus : il répondrait vert sur l'index d'un AUTRE répertoire. Sur une
    worktree sans index, le verdict honnête reste « index absent »."""
    principal, detachee = _fake_worktree(tmp_path)
    _seed_docs(principal)
    build(principal, principal / INDEX_DIRNAME, Config())

    rc = cli.main(["check", "--root", str(detachee)])
    cap = capsys.readouterr()
    assert rc == 1 and json.loads(cap.out)["ok"] is False
    assert cap.err == ""                                  # aucun emprunt, donc aucun avertissement


def test_no_borrow_when_main_has_no_index_either(tmp_path: Path, capsys):
    """Rien à emprunter ⇒ le message honnête, mot pour mot. On ne remplace pas un silence par un mensonge."""
    _, detachee = _fake_worktree(tmp_path)
    rc = cli.main(["sections", "--root", str(detachee)])
    cap = capsys.readouterr()
    assert rc == 0
    assert json.loads(cap.out)["ok"] is False
    assert "docsmap build" in json.loads(cap.out)["reason"]
    assert cap.err == ""                                  # aucun avertissement : rien n'a été emprunté
