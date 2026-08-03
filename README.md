# docs-map

> A **deterministic, agent-queryable index of markdown prose.** It splits a repository's documentation
> (`docs/**/*.md`) into **anchored sections** (heading → line range) and answers "which section covers
> `<intent>`?" — so a reader, human or AI, opens **the right slice** instead of ingesting all of `docs/`.

**Stdlib-pure core, zero dependencies.**

## Why

A thin `CLAUDE.md` (or `CONTRIBUTING.md`, or any entry-point doc) points at `docs/`. But if the reader
loads those files **wholesale** just to get oriented, it starts out already drowning in context. docs-map
applies to prose the discipline that indexing tools already apply to code: **query it, don't read all of
it.**

## What this is *not*

- **Not a full-text search engine.** It indexes headings and the first line of each section — not the
  bodies. Deep-content search is a different problem and deliberately out of scope.
- **Not a documentation generator.** It never writes your prose, never reformats it, never moves it.
- **Not a prose linter.** It has no opinion on your writing. It only tells you where things are.
- **Not a service.** No server, no port, no network, no telemetry. It writes files and exits.
- **Not a code index.** For symbols and call graphs see [`code-map`](https://github.com/Avadis7860/code-map);
  for design-system truth see [`front-map`](https://github.com/Avadis7860/front-map).

## Install

```bash
pip install -e .            # core only (zero dependencies)
pip install -e '.[dev]'     # + pytest / ruff / mypy
```

## Usage

```bash
docsmap build                            # (re)build the index under .docsmap/ (incremental by hash)
docsmap where "adapter model"            # → file:lines of the most relevant section
docsmap sections                         # table of contents (headings + anchors)
docsmap read docs/architecture.md "Boundaries"   # print one section's slice
docsmap check                            # consistency + freshness (stale entries reported)
```

`--root <repo>` targets another repository; otherwise the root is found via `.docsmap.toml` or `.git`.

## The model: map plus anchor

docs-map indexes **only headings and the first line** of each section, never the full body. The result is
a tiny, deterministic, offline index. `where` runs a bounded lexical ranking over that vocabulary. Querying
deep content would require full-text escalation, which is not implemented — the corpus this targets is
curated and small. The index schema is **frozen**; see `docs/architecture.md`.

## A stale index is never served silently

Every read verb emits a staleness signal on **stderr** (`∅` never indexed · `≠` modified since the build ·
`–` gone from disk) without touching the JSON on stdout, which is a contract for downstream consumers.
`docsmap check` answers on demand; the signal goes out **by itself** — because nobody runs `check` before
asking a question, and a wrong address costs more than a missing one: it removes the doubt that would have
triggered a verification.

## Configuration

Optional: a `.docsmap.toml` at the root of the target repo (defaults to `docs/**/*.md`). See the commented
sample. The `extra` key pulls in prose **outside `docs/`** — think of the root README: left out of the
index it becomes invisible to `where`, so it is never re-read, so it is free to drift.

Changes: [`CHANGELOG`](./CHANGELOG.md).

## Licence

**Apache-2.0** — see [`LICENSE`](./LICENSE) and [`NOTICE`](./NOTICE).

Installation, use, modification and redistribution are granted, including for commercial use. Section 6
grants no rights over the **name**; the patent clause (section 3) grants the patents needed to use the
work and terminates automatically for anyone who sues the project for patent infringement.
