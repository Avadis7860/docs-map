# docs-map

**Index de doc markdown déterministe et interrogeable par un agent.** Découpe la prose d'un repo
(`docs/**/*.md`) en **sections ancrées** (heading → plage de lignes) et répond « quelle section pour
`<intention>` ? » — pour qu'un worker (IA ou humain) lise **la bonne tranche** au lieu d'ingérer tout
`docs/`. 5ᵉ frère de code-map / front-map ; **cœur stdlib-pur, aucune dépendance**.

## Pourquoi

Un `CLAUDE.md` mince pointe `docs/` — mais si le worker lit ces fichiers **en bloc** pour s'orienter, il
repart en surcharge de contexte. docs-map applique à la prose la doctrine que le vault applique déjà au
code (`code-map`) et à la doc tierce (`catalogs`) : **interroge, ne lis pas tout**.

## Installation

```bash
pip install -e .            # cœur seul (zéro dépendance)
pip install -e '.[dev]'     # + pytest / ruff / mypy
```

## Usage

```bash
docsmap build                            # (re)construit l'index sous .docsmap/ (incrémental par hash)
docsmap where "modèle d'adaptateurs"     # → fichier:lignes de la section la plus pertinente
docsmap sections                         # table des matières (headings + ancres)
docsmap read docs/architecture.md "Frontières"   # imprime la tranche d'une section
docsmap check                            # cohérence + fraîcheur (stale signalé)
```

`--root <repo>` cible un autre repo ; sinon la racine est repérée par `.docsmap.toml` / `.git`.

## Modèle : carte + ancre

docs-map n'indexe **que les headings + la 1re ligne** de chaque section (pas le corps intégral) → index
minuscule, déterministe, offline. `where` fait un ranking lexical borné sur ce vocabulaire. Une requête sur
du contenu profond relève de l'escalade FTS (non implémentée : le corpus visé est curé et petit). Schéma
d'index **figé** — cf. `docs/architecture.md`.

## Un index périmé ne se sert pas en silence

Chaque verbe de lecture émet sur **stderr** un signal de péremption (`∅` jamais indexé · `≠` modifié depuis
le build · `–` disparu du disque) sans toucher au JSON de stdout, qui est un contrat inter-consommateurs.
`docsmap check` répond à la demande ; le signal, lui, part **tout seul** — parce que personne ne tape
`check` avant de poser une question, et qu'une adresse fausse coûte plus cher qu'une absence : elle
supprime le doute qui aurait déclenché la vérification.

## Configuration

Optionnelle : `.docsmap.toml` à la racine du repo cible (défauts : `docs/**/*.md`). Cf. l'échantillon
commenté. `extra` inclut la prose **hors `docs/`** — pense au **README racine** : hors index, il devient
invisible à `where`, donc jamais relu, donc libre de dériver.

Évolutions : [`CHANGELOG`](./CHANGELOG.md).

## Licence

**Apache-2.0** — voir [`LICENSE`](./LICENSE) et [`NOTICE`](./NOTICE).

Installation, exécution, modification et redistribution sont accordées, y compris pour un usage
commercial. La §6 ne concède aucun droit sur le **nom** ; la clause de brevets (§3) accorde les brevets
nécessaires et se retire de plein droit contre qui attaque le projet en contrefaçon.
