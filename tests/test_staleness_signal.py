"""signal de péremption — un index périmé ne se sert plus en silence (défaut mesuré le 2026-08-01).

Axe QE de l'étude `framework-concept-retrieval-gap` : `docsmap check` était rouge dans **6 repos sur 6**
— 17 fichiers périmés sur 92, dont **9 jamais indexés** — et les trois verbes de lecture servaient leurs
tranches avec **0 octet sur stderr**. Un faux-positif coûte plus cher qu'une absence : il supprime le doute
qui aurait déclenché la vérification, et il le fait sur le chemin que la règle anti-archéologie prescrit.

Deux défauts distincts, nommés distinctement (`check` les aplatit en un seul `stale`) :
**∅ jamais indexé** — le fichier est absent de la réponse ; **≠ modifié depuis le build** — les lignes
servies pour lui sont fausses ; **– disparu du disque**.

Canal : **stderr** (`_warn_borrow` a posé l'idiome). L'enveloppe JSON est un contrat figé
(`docsmap-index-v1`) : un champ de plus = un bump = un rebuild d'index chez tous les consommateurs.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from docsmap import cli
from docsmap.build import MANIFEST_NAME, build
from docsmap.config import INDEX_DIRNAME, Config
from helpers import fake_worktree, seed_docs

READ_CMDS = [
    ["where", "fraicheur"],
    ["sections"],
    ["read", "architecture.md", "Fraîcheur"],
]
NOMINAL_RC = {"where": 0, "sections": 0, "read": 0}   # rc du succès, inchangé par le signal


def _built(repo: Path) -> Path:
    """Index frais sur le repo jetable — l'état de départ de tous les scénarios de dérive."""
    build(repo, repo / INDEX_DIRNAME, Config())
    return repo


def _touch(repo: Path, rel: str) -> None:
    """Modifie une source DÉJÀ indexée → dérive de contenu (les lignes servies deviennent fausses)."""
    p = repo / rel
    p.write_text(p.read_text(encoding="utf-8") + "\n## Section ajoutée après le build\n\ncorps\n",
                 encoding="utf-8")


def test_drifted_file_is_named(repo: Path, capsys):
    """`≠` — le fichier a changé depuis le build : ses frontières de section servies sont périmées."""
    _built(repo)
    _touch(repo, "docs/architecture.md")

    cli.main(["where", "fraicheur", "--root", str(repo)])
    err = capsys.readouterr().err
    assert "index périmé" in err
    assert "≠" in err and "docs/architecture.md" in err
    assert "docsmap build" in err                      # actionnable : nomme la sortie


def test_unindexed_file_is_named(repo: Path, capsys):
    """`∅` — LE CAS MAJORITAIRE (9 des 17 périmés du 2026-08-01) : un fichier que l'index n'a jamais vu.

    Il ne peut apparaître dans AUCUN hit — c'est exactement pourquoi le signal porte sur l'état de
    l'index et non sur la réponse rendue."""
    _built(repo)
    (repo / "docs" / "nouveau.md").write_text("# Nouveau\n\ncorps\n", encoding="utf-8")

    cli.main(["sections", "--root", str(repo)])
    err = capsys.readouterr().err
    assert "index périmé" in err
    assert "∅" in err and "docs/nouveau.md" in err


def test_removed_file_is_named(repo: Path, capsys):
    """`–` — la source a disparu du disque : l'index sert encore ses sections. `check` le signalait déjà."""
    _built(repo)
    (repo / "docs" / "guide.md").unlink()

    cli.main(["where", "requete", "--root", str(repo)])
    err = capsys.readouterr().err
    assert "–" in err and "docs/guide.md" in err


def test_stale_contract_is_named(repo: Path, capsys):
    """Contrat d'index périmé : les sources n'ont pas bougé, mais le schéma servi n'est plus le nôtre."""
    _built(repo)
    man = repo / INDEX_DIRNAME / MANIFEST_NAME
    data = json.loads(man.read_text(encoding="utf-8"))
    data["contract_version"] = "docsmap-index-v0"
    man.write_text(json.dumps(data), encoding="utf-8")

    cli.main(["sections", "--root", str(repo)])
    assert "contrat" in capsys.readouterr().err


@pytest.mark.parametrize("argv", READ_CMDS, ids=[c[0] for c in READ_CMDS])
def test_fresh_index_stays_silent(repo: Path, capsys, argv):
    """Non-intrusif : un avertissement qui sort quand tout va bien finit ignoré, donc il ne sort pas."""
    _built(repo)
    rc = cli.main([*argv, "--root", str(repo)])
    assert capsys.readouterr().err == ""
    assert rc == NOMINAL_RC[argv[0]]


@pytest.mark.parametrize("argv", READ_CMDS, ids=[c[0] for c in READ_CMDS])
def test_stdout_and_rc_untouched_when_stale(repo: Path, capsys, argv):
    """LE VERROU DE CONTRAT : l'avertissement vit sur stderr, la sortie consommée n'a pas bougé d'un champ
    et le code de retour reste celui du succès (aucun consommateur shell ne change de branche)."""
    _built(repo)
    _touch(repo, "docs/architecture.md")

    rc = cli.main([*argv, "--root", str(repo)])
    cap = capsys.readouterr()
    out = json.loads(cap.out)
    assert cap.err != ""                               # le signal est bien sorti…
    assert "périmé" not in cap.out                     # …et PAS dans le JSON
    assert "ok" not in out or out["ok"] is True        # la forme nominale est intacte
    assert rc == NOMINAL_RC[argv[0]]


def test_warning_is_emitted_once(repo: Path, capsys):
    """`main()` résout l'index deux fois (garde `needs_index`, puis le handler) : une seule émission."""
    _built(repo)
    _touch(repo, "docs/architecture.md")

    cli.main(["sections", "--root", str(repo)])
    assert capsys.readouterr().err.count("index périmé") == 1


def test_cap_names_its_overflow(repo: Path, capsys):
    """Jamais de cap SILENCIEUX (invariant maison) : au-delà de 5 fichiers, le reste est compté, pas tu."""
    _built(repo)
    for i in range(7):
        (repo / "docs" / f"n{i}.md").write_text(f"# Neuf {i}\n\ncorps\n", encoding="utf-8")

    cli.main(["sections", "--root", str(repo)])
    err = capsys.readouterr().err
    assert "docs/n4.md" in err and "docs/n5.md" not in err     # 5 nommés, pas 6
    assert "+2" in err                                          # et les 2 restants annoncés


def test_borrowed_index_warns_only_once_about_the_borrow(tmp_path: Path, capsys):
    """Exclusion délibérée : quand l'index est EMPRUNTÉ au répertoire principal, hacher la doc de la
    worktree contre son manifest rendrait tout le diff de la feature « périmé » — du bruit par-dessus un
    avertissement qui dit déjà exactement cela (« ne voit pas la doc de cette worktree »)."""
    principal, detachee = fake_worktree(tmp_path)
    seed_docs(principal)
    build(principal, principal / INDEX_DIRNAME, Config())
    seed_docs(detachee)
    (detachee / "docs" / "feature.md").write_text("# Doc de la feature\n\ncorps\n", encoding="utf-8")

    cli.main(["sections", "--root", str(detachee)])
    err = capsys.readouterr().err
    assert "emprunté" in err
    assert "index périmé" not in err


def test_check_output_is_unchanged_by_the_refactor(repo: Path, capsys):
    """Non-régression de la surface figée : `check` continue d'aplatir ∅ et ≠ en un seul `stale` trié,
    avec exactement les mêmes clés qu'avant l'extraction de `freshness()`."""
    _built(repo)
    _touch(repo, "docs/architecture.md")                        # ≠
    (repo / "docs" / "nouveau.md").write_text("# Neuf\n\nc\n", encoding="utf-8")   # ∅
    (repo / "docs" / "guide.md").unlink()                       # –

    rc = cli.main(["check", "--root", str(repo)])
    out = json.loads(capsys.readouterr().out)
    assert rc == 1
    assert list(out) == ["ok", "files", "engine", "stale", "removed"]
    assert out["ok"] is False and out["files"] == 2
    assert out["stale"] == ["docs/architecture.md", "docs/nouveau.md"]
    assert out["removed"] == ["docs/guide.md"]
