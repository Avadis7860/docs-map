# Changelog

## [Non publié]

### Corrigé — les verbes de lecture ne mentent plus quand l'index est absent

`sections` rendait `{"sections": [], "count": 0}` et `where` `{"hits": []}` — un **vide trompeur**,
indistinguable d'une doc sans section ; `read` accusait « section introuvable » au lieu de « pas
d'index ». Seul `check` portait la garde. Les trois verbes de lecture rendent désormais
`{"ok": false, "reason": "index absent — lance \`docsmap build\`"}`.

**Aucun changement de contrat** : le schéma `sections.jsonl` et les signatures CLI sont intacts, la
sortie nominale n'a pas bougé d'un champ, et le **code de retour est préservé verbe par verbe**
(`where`/`sections` → 0, `read` → 1, comme avant) — un consommateur shell ne change pas de branche.

### Ajouté — emprunt de l'index du répertoire principal depuis une worktree

L'index est un dérivé gitignoré : `git worktree add` ne l'emporte pas. Or la boucle de travail impose
la worktree — donc, là où tout le travail se fait, `docsmap` répondait « rien » et l'agent lisait
`docs/` en bloc, exactement ce que la règle anti-archéologie interdit.

`roots.main_worktree_root()` résout la racine du répertoire de travail principal en **stdlib pure**
(gitfile `.git` + `commondir`, **aucun sous-processus `git`**, fail-soft intégral : toute déviation rend
`None`, jamais une racine devinée). `cli._resolve(borrow=True)` s'en sert pour les 3 verbes de lecture.

Garde-fous, chacun tenu par un test vérifié **rouge** quand on réintroduit le défaut :

- `build` **n'emprunte jamais** — il écrirait l'index de la feature dans le répertoire principal ;
- `check` **n'emprunte pas non plus** — il diagnostique l'index *local*, emprunter changerait de sujet ;
- la fraîcheur s'annonce sur **stderr** (l'index emprunté ignore la doc de la worktree) ; le JSON de
  stdout n'a pas bougé d'un octet.

### Ajouté — `python -m docsmap`

`src/docsmap/__main__.py`, miroir du console_script : un consommateur sans `.venv/bin` sur son PATH
(service systemd, daemon cockpit) atteint la CLI par `sys.executable -m docsmap`. Parité avec code-map
et front-map, qui l'exposaient déjà.

## 0.1.0 — 2026-07-02

- Genèse. Index de sections markdown (carte + ancre) : `build` / `where` / `sections` / `read` / `check`.
- Cœur stdlib-pur (aucune dépendance) ; fraîcheur par hash de contenu ; schéma `docsmap-index-v1` figé.
