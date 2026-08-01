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
import sys
from pathlib import Path

from docsmap import __version__
from docsmap.config import INDEX_DIRNAME, Config
from docsmap.core import roots

_borrow_warned = False


def _sentinel() -> str:
    """Marqueur « un build a réellement tourné » : le manifest — la même constante que `check` interroge
    déjà, pas une sentinelle neuve. Import **paresseux** et **sans duplication**, donc rien qui dérive."""
    from docsmap.build import MANIFEST_NAME
    return MANIFEST_NAME


def _warn_borrow(main_root: Path) -> None:
    """Annonce l'emprunt d'index sur **stderr** — le JSON de stdout n'est pas touché. Le schéma et les
    signatures du CLI sont un contrat inter-consommateurs (`docsmap-index-v1`, cf. `docs/architecture.md`
    § Schéma figé) : une information d'ergonomie CLI n'a pas à y entrer. Invariant maison respecté : jamais
    de cap silencieux, toute borne se signale.

    Émis **une seule fois par invocation** de `main()` (qui remet le drapeau à zéro) : `main()` re-résout
    pour sa garde `needs_index`, le message sortirait sinon en double."""
    global _borrow_warned
    if _borrow_warned:
        return
    _borrow_warned = True
    print(f"⚠ index emprunté au répertoire principal ({main_root})", file=sys.stderr)
    print("  → ne voit pas la doc de cette worktree ; `docsmap build` pour l'à-jour", file=sys.stderr)


_STALE_CAP = 5      # fichiers nommés par catégorie ; le reste est COMPTÉ, jamais tu (invariant maison)


def _fmt_files(paths: list[str]) -> str:
    """Liste bornée : au plus `_STALE_CAP` chemins, puis le compte du reste. Un cap qui ne s'annonce pas
    est un mensonge par omission — le même invariant que `check`, qui ne rend jamais un vert partiel."""
    rest = len(paths) - _STALE_CAP
    head = ", ".join(paths[:_STALE_CAP])
    return f"{head} … +{rest} autre(s)" if rest > 0 else head


def _warn_stale(fresh: dict) -> None:
    """Annonce la péremption de l'index sur **stderr** — même contrat que `_warn_borrow` : le JSON de
    stdout n'est pas touché (`docsmap-index-v1` est un contrat inter-consommateurs, un champ de plus = un
    bump = un rebuild d'index partout).

    Pourquoi les verbes de LECTURE et pas seulement `check` (défaut mesuré le 2026-08-01, axe QE) : `check`
    savait déjà tout, mais il n'est prescrit nulle part dans la règle anti-archéologie — les agents lisent
    par `where`/`sections`/`read`, qui servaient leurs tranches avec l'autorité d'un index et 0 octet sur
    stderr. Un faux-positif coûte plus cher qu'une absence : il supprime le doute.

    Porte sur l'**état de l'index**, pas sur la réponse rendue : un fichier jamais indexé (9 des 17 périmés
    constatés) n'apparaît dans aucun hit — le restreindre aux fichiers cités serait muet là où le silence
    est le plus dangereux."""
    if "files" not in fresh or fresh.get("ok"):     # index absent (déjà dit ailleurs) ou frais → silence
        return
    cats = (("∅", "jamais indexé(s)", fresh["unindexed"]),
            ("≠", "modifié(s) depuis le build", fresh["drifted"]),
            ("–", "disparu(s) du disque", fresh["removed"]))
    resume = [f"{len(v)} {label}" for _, label, v in cats if v]
    if not fresh["contract_ok"]:
        resume.append("contrat d'index périmé")
    print(f"⚠ index périmé — {', '.join(resume)}", file=sys.stderr)
    for sigil, _, v in cats:
        if v:
            print(f"  {sigil} {_fmt_files(v)}", file=sys.stderr)
    print("  → `docsmap build` pour l'à-jour", file=sys.stderr)


def _resolve(root_opt: str | None, *, borrow: bool = False) -> tuple[Path, Path, Config]:
    """Résout (racine, dossier d'index, config) pour toute sous-commande.

    `borrow=True` (verbes de **lecture** seulement) : dans une worktree liée SANS index propre — les index
    dérivés ne sont pas versionnés, `git worktree add` ne les emporte donc pas — on lit celui du répertoire
    de travail principal plutôt que de laisser l'appelant lire `docs/` en bloc. L'emprunt s'annonce sur
    stderr (fraîcheur : l'index du principal ignore la doc écrite dans la worktree).

    Deux exclusions **délibérées**, toutes deux par le même critère « que fait ce verbe de `index_dir` ? » :

    - `build` **écrit** — emprunter reviendrait à écrire l'index de la feature dans le répertoire principal
      (corruption silencieuse de celui de `dev`). Le critère est l'écriture, jamais le nom du verbe.
    - `check` **diagnostique l'index local** — répondre avec celui du principal transformerait « tu n'as pas
      d'index ici » en verdict vert sur l'index d'un autre. Il porte déjà son `ok:false` honnête.
    """
    root = roots.project_root(root_opt)
    index_dir = root / INDEX_DIRNAME
    if borrow and not (index_dir / _sentinel()).is_file():
        main_root = roots.main_worktree_root(root)
        if main_root is not None and (main_root / INDEX_DIRNAME / _sentinel()).is_file():
            _warn_borrow(main_root)
            index_dir = main_root / INDEX_DIRNAME
    return root, index_dir, Config.load(root)


def _emit(data: dict) -> int:
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return 0


def _cmd_build(a: argparse.Namespace) -> int:
    from docsmap import build as build_mod

    # PAS d'emprunt : `build` ÉCRIT dans `index_dir`. Emprunter y écrirait l'index de cette worktree dans
    # le répertoire principal — la corruption exacte que la garde vise.
    root, index_dir, cfg = _resolve(a.root)
    return _emit(build_mod.build(root, index_dir, cfg, force=a.force))


def _cmd_where(a: argparse.Namespace) -> int:
    from docsmap import query
    _, index_dir, _ = _resolve(a.root, borrow=True)
    return _emit(query.where(index_dir, a.intent, top_k=a.top_k))


def _cmd_sections(a: argparse.Namespace) -> int:
    from docsmap import query
    _, index_dir, _ = _resolve(a.root, borrow=True)
    return _emit(query.sections(index_dir))


def _cmd_read(a: argparse.Namespace) -> int:
    from docsmap import query
    # `read` emprunte l'INDEX, mais lit le corps sous `root` — celui de la worktree. Cohérent : l'index
    # localise (fichier + lignes), la tranche vient toujours du fichier local. Décalage possible si la
    # worktree a bougé la doc ; c'est exactement ce que l'avertissement stderr annonce.
    root, index_dir, _ = _resolve(a.root, borrow=True)
    res = query.read(index_dir, root, a.file, a.ref)
    _emit(res)
    return 0 if res.get("ok") else 1


def _cmd_check(a: argparse.Namespace) -> int:
    from docsmap import query

    # PAS d'emprunt (ni de garde `needs_index`) : `check` est le diagnostic de l'index LOCAL. Répondre avec
    # celui du principal changerait de sujet — « tu n'as pas d'index ici » deviendrait un verdict vert sur
    # l'index d'un autre. Il porte déjà son `ok:false` « index absent » honnête.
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

    # `needs_index=True` marque les verbes de LECTURE : ils exigent un index déjà bâti. `main()` les garde
    # (message actionnable si l'index manque) — vs `build`, qui le bâtit, et `check`, qui diagnostique
    # l'absence lui-même. `absent_rc` **préserve le code de retour d'aujourd'hui** verbe par verbe : la
    # garde corrige le MESSAGE, jamais le rc (un consommateur shell `docsmap read x || …` ne bouge pas).
    w = sub.add_parser("where", parents=[common], help="quelle section pour une intention")
    w.add_argument("intent")
    w.add_argument("--top-k", type=int, default=5)
    w.set_defaults(func=_cmd_where, needs_index=True, absent_rc=0)

    s = sub.add_parser("sections", parents=[common], help="table des matières (headings + ancres)")
    s.set_defaults(func=_cmd_sections, needs_index=True, absent_rc=0)

    r = sub.add_parser("read", parents=[common], help="imprime la tranche d'une section")
    r.add_argument("file", help="fichier (chemin relatif ou basename)")
    r.add_argument("ref", nargs="?", help="numéro de ligne dans la section OU texte de heading")
    r.set_defaults(func=_cmd_read, needs_index=True, absent_rc=1)   # `read` sortait déjà 1 quand il échoue

    c = sub.add_parser("check", parents=[common], help="cohérence + fraîcheur de l'index")
    c.set_defaults(func=_cmd_check)

    return ap


def main(argv: list[str] | None = None) -> int:
    global _borrow_warned
    _borrow_warned = False  # état par INVOCATION (et non par processus) : `main()` rappelé en test/in-process
    ap = build_parser()
    a = ap.parse_args(argv)
    # Garde index-absent pour les verbes de lecture : sans elle, `sections` renvoyait `{"sections": [],
    # "count": 0}` et `where` `{"hits": []}` — un vide TROMPEUR (`read_jsonl` rend `[]` sur fichier absent)
    # impossible à distinguer d'une doc sans section. `read`, lui, accusait « section introuvable » au lieu
    # de « pas d'index ». On dégrade proprement : même forme que `check`, rc préservé (`absent_rc`).
    if getattr(a, "needs_index", False):
        root, index_dir, cfg = _resolve(a.root, borrow=True)
        if not (index_dir / _sentinel()).is_file():
            from docsmap.query import ENGINE
            _emit({"ok": False, "reason": "index absent — lance `docsmap build`", "engine": ENGINE})
            return int(getattr(a, "absent_rc", 0))
        # Fraîcheur : un index périmé se servait en SILENCE (2026-08-01, axe QE — 17 fichiers sur 92 dans
        # 6 repos). Point d'appel unique, ici : l'index est déjà résolu, et les 3 verbes de lecture y
        # passent tous → une seule émission par invocation, sans la câbler verbe par verbe.
        # Index EMPRUNTÉ ⇒ on se tait : hacher la doc de cette worktree contre le manifest du répertoire
        # principal rendrait tout le diff de la feature « périmé », par-dessus un avertissement qui dit
        # déjà exactement cela.
        if not _borrow_warned:
            from docsmap import query
            _warn_stale(query.freshness(index_dir, root, cfg))
    return a.func(a)


if __name__ == "__main__":
    raise SystemExit(main())
