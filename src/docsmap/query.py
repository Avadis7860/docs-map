"""query — navigation read-only de l'index de sections.

Ne parse **jamais** la doc (build.py est le seul writer) : lit `.docsmap/sections.jsonl`. Verbes :
`where` (quelle section pour une intention), `sections` (table des matières), `read` (imprime la
tranche d'une section), `check` (cohérence + fraîcheur). Sortie JSON stable → consommable par un agent.
"""
from __future__ import annotations

import json
from pathlib import Path

from docsmap.build import CONTRACT_VERSION, MANIFEST_NAME, SECTIONS_NAME, source_files
from docsmap.config import Config
from docsmap.core import hashing, jsonl, roots, text

ENGINE = "docsmap-v1"


def _load(index_dir: Path) -> list[dict]:
    return jsonl.read_jsonl(Path(index_dir) / SECTIONS_NAME)


def _loc(s: dict) -> dict:
    return {"file": s["file"], "heading": s["heading"], "level": s["level"],
            "lines": f"{s['start_line']}-{s['end_line']}", "lead": s.get("lead", "")}


def where(index_dir: Path, intent: str, top_k: int = 5) -> dict:
    """« Quelle section pour <intention> ? » → top-k localisations (fichier:lignes) par score borné.

    Ranking sur `heading` (pondéré via le bonus-nom) + `lead` — le corps n'est PAS indexé (carte+ancre) ;
    une requête sur du contenu profond relève de l'escalade FTS (cf. docs/architecture.md).
    """
    toks = text.tokenize(intent)
    ranked: list[tuple[float, dict]] = []
    for s in _load(index_dir):
        sc = text.score(toks, s["heading"], f"{s['heading']} {s.get('lead', '')}")
        if sc > 0:
            ranked.append((sc, s))
    ranked.sort(key=lambda r: (-r[0], r[1]["file"], r[1]["start_line"]))
    hits = [{**_loc(s), "score": sc} for sc, s in ranked[:top_k]]
    return {"intent": intent, "hits": hits, "engine": ENGINE}


def sections(index_dir: Path) -> dict:
    """Table des matières : toutes les sections (fichier, heading, niveau, lignes) — vue d'ensemble."""
    rows = sorted(_load(index_dir), key=lambda s: (s["file"], s["start_line"]))
    return {"sections": [_loc(s) for s in rows], "count": len(rows), "engine": ENGINE}


def read(index_dir: Path, root: Path, file: str, ref: str | None = None) -> dict:
    """Imprime la tranche d'UNE section. `ref` = numéro de ligne (dans la section) OU texte de heading.

    Sans `ref`, ne réussit que si le fichier n'a qu'une section (sinon renvoie les candidats)."""
    rows = _load(index_dir)
    matches = [s for s in rows if s["file"] == file or Path(s["file"]).name == file]
    target: dict | None = None
    if ref is not None and ref.isdigit():
        ln = int(ref)
        target = next((s for s in matches if s["start_line"] <= ln <= s["end_line"]), None)
    elif ref is not None:
        rt = text.tokenize(ref)
        scored = [(text.score(rt, s["heading"], s["heading"]), s) for s in matches]
        scored.sort(key=lambda r: -r[0])
        if scored and scored[0][0] > 0:
            target = scored[0][1]
    elif len(matches) == 1:
        target = matches[0]
    if target is None:
        return {"ok": False, "reason": "section introuvable",
                "candidates": [_loc(s) for s in matches], "engine": ENGINE}
    p = Path(root) / target["file"]
    lines = p.read_text(encoding="utf-8").split("\n")
    body = "\n".join(lines[target["start_line"] - 1:target["end_line"]])
    return {"ok": True, **_loc(target), "text": body, "engine": ENGINE}


def freshness(index_dir: Path, root: Path, cfg: Config) -> dict:
    """État de fraîcheur BRUT : re-hache les sources et compare au manifest. Sortie **interne**.

    Sépare ce que `check` aplatit en un seul `stale`, parce que les deux ne coûtent pas la même chose au
    lecteur : `unindexed` = le fichier est **absent** de toute réponse (silence), `drifted` = les lignes
    servies pour lui sont **fausses** (faux-positif). `removed` = l'index sert des sections d'un fichier
    disparu. Rend `{ok, files, unindexed, drifted, removed, contract_ok, engine}`, ou le verdict
    `{ok:false, reason}` d'un index absent/illisible (sans clé `files` — le discriminant des appelants).

    Coût mesuré : re-hacher 46 fichiers / 310 Ko = ~1 ms. Assez bon marché pour tourner à CHAQUE verbe de
    lecture, ce qui est tout l'objet du signal de péremption (cf. `cli._warn_stale`).
    """
    manifest_path = Path(index_dir) / MANIFEST_NAME
    if not manifest_path.is_file():
        return {"ok": False, "reason": "index absent — lance `docsmap build`", "engine": ENGINE}
    try:
        prev = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"ok": False, "reason": "manifest illisible — rebuild", "engine": ENGINE}
    files = source_files(root, cfg)
    cur = {roots.rel(root, p): hashing.sha_text(p.read_text(encoding="utf-8")) for p in files}
    old = prev.get("file_hashes", {})
    unindexed = sorted(k for k in cur if k not in old)
    drifted = sorted(k for k in cur if k in old and old[k] != cur[k])
    removed = sorted(k for k in old if k not in cur)
    contract_ok = prev.get("contract_version") == CONTRACT_VERSION
    return {"ok": not (unindexed or drifted or removed) and contract_ok, "files": len(files),
            "unindexed": unindexed, "drifted": drifted, "removed": removed,
            "contract_ok": contract_ok, "engine": ENGINE}


def check(index_dir: Path, root: Path, cfg: Config) -> dict:
    """Cohérence + fraîcheur : re-hache les sources et compare au manifest. Signale stale/added/removed.

    Formateur de `freshness()` — **sortie inchangée** (schéma et signatures du CLI = contrat figé) : `∅`
    jamais indexé et `≠` dérivé restent aplatis dans un seul `stale` trié. Les distinguer ici coûterait un
    bump de contrat et un rebuild chez tous les consommateurs ; c'est le signal stderr qui les sépare."""
    fresh = freshness(index_dir, root, cfg)
    if "files" not in fresh:                       # index absent / manifest illisible : verdict tel quel
        return fresh
    res: dict = {"ok": fresh["ok"], "files": fresh["files"], "engine": ENGINE}
    stale = sorted(fresh["unindexed"] + fresh["drifted"])
    if stale:
        res["stale"] = stale
    if fresh["removed"]:
        res["removed"] = fresh["removed"]
    if not fresh["contract_ok"]:
        res["reason"] = "contrat d'index périmé — rebuild"
    return res
