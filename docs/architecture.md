# Architecture de docs-map

docs-map est un **index de doc déterministe** : il transforme la prose markdown d'un repo en une carte de
sections ancrées, interrogeable par un agent. Jumeau doc de code-map (qui indexe le code) et de front-map
(qui indexe le design-system).

## Intention

Réduire le **budget d'orientation** d'un worker : au lieu de lire tout `docs/` pour se situer, il interroge
`docsmap where "<intention>"` et lit uniquement la section retournée (`fichier:lignes`). Même doctrine que
`code-map` pour le code et `catalogs` pour la doc tierce : interroge, ne lis pas tout.

## Modèle : carte + ancre

Une **section** = un heading markdown (`#`..`######`) et son contenu jusqu'au heading suivant. L'index
stocke, par section : `file`, `heading`, `level`, `start_line`, `end_line`, `lead` (1re ligne de contenu),
`hash` (du fichier). Le **corps n'est pas stocké** — la carte navigue, elle ne duplique pas la doc. C'est
le choix de sobriété : corpus curé et petit, pas une lib tierce de milliers de pages.

## Le CLI

- `build` — **seul writer**. Écrit `.docsmap/sections.jsonl` + `docsmap.manifest.json`. Incrémental :
  **skip idempotent** si les hachages de contenu sont inchangés.
- `where <intention>` — ranking lexical borné [0,1] sur `heading` + `lead` → top-k localisations.
- `sections` — table des matières (vue d'ensemble bon marché).
- `read <file> [ref]` — imprime la tranche d'une section (ref = numéro de ligne ou texte de heading).
- `check` — cohérence + fraîcheur : re-hache les sources, signale les fichiers `stale` / `removed`.

Les trois verbes de lecture **annoncent la péremption sur stderr** (jamais dans le JSON, cf. Schéma figé) :
fichiers jamais indexés `∅`, modifiés depuis le build `≠`, disparus `–`. `check` n'est prescrit nulle part
dans la règle anti-archéologie — la fraîcheur doit donc arriver à qui ne l'a pas demandée.

## Schéma figé (contrat)

`sections.jsonl` et les signatures du CLI sont un **contrat inter-consommateurs** (`docsmap-index-v1`). On
change un *moteur* de ranking, jamais le *schéma*, sans bump de version + entrée de changelog.

## Frontières

- **Cœur stdlib-pur** (`re`, `pathlib`, `tomllib`, `hashlib`, `json`) — aucune dépendance, offline.
- **Fraîcheur par hash de contenu**, jamais mtime (déterminisme multi-OS, `eol=lf`).
- **Markdown seulement** (headings ATX). RST / autres formats = adaptateur ajouté sur besoin réel prouvé.
- **Pas de FTS ni d'embeddings** : escalade possible sans changer la signature `docsmap where`.

## Injection (cockpit)

docs-map est fait pour être **injecté dans tout projet géré** : `.docsmap.toml` déclare la racine de la
prose, le worker interroge le CLI. Le cockpit sème l'outil + la config à la création d'un projet (seam de
provisioning). Générique, offline, coût d'injection quasi nul (aucune dépendance à installer).
