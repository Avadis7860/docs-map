# Changelog

## [Non publié]

### Corrigé — un index PÉRIMÉ ne se sert plus en silence

Symétrique du correctif ci-dessous : l'index existait, mais il avait dérivé — et les verbes de lecture
servaient quand même leurs tranches, avec l'autorité d'un index et **0 octet sur stderr**. Mesuré le
2026-08-01 sur les 6 repos de la famille : `docsmap check` rouge **6/6**, **17 fichiers périmés sur 92**.
`check` détenait la réponse, mais il n'est prescrit nulle part dans la règle anti-archéologie — les agents
lisent par `where`/`sections`/`read`. Un faux-positif coûte plus cher qu'une absence : il supprime le doute
qui aurait déclenché la vérification.

Les trois verbes de lecture annoncent désormais la péremption **sur stderr**, en nommant les fichiers et en
distinguant trois choses que `check` aplatit en un seul `stale` :

```
⚠ index périmé — 3 jamais indexé(s), 3 modifié(s) depuis le build
  ∅ docs/site-vitrine-woaw-language.md, docs/specs/project-content-upload.md, …
  ≠ docs/README.md, docs/schema-contract.md, docs/specs/tier0-native-toolchain-gate.md
  → `docsmap build` pour l'à-jour
```

`∅` jamais indexé — le fichier est **absent** de la réponse ; `≠` modifié depuis le build — les **lignes
servies** pour lui sont fausses ; `–` disparu du disque. Le signal porte sur l'**état de l'index**, pas sur
la réponse rendue : **9 des 17** fichiers périmés n'avaient jamais été indexés, et un tel fichier ne peut
apparaître dans aucun hit — le restreindre aux fichiers cités serait muet là où le silence est le plus
dangereux. Cap à 5 fichiers par catégorie, le reste **compté** (`… +N autre(s)`), jamais tu.

**Aucun changement de contrat** : `query.check()` devient le formateur d'une fonction pure neuve,
`query.freshness()` — source **unique** du calcul de fraîcheur — et sa sortie JSON est inchangée, vérifiée
identique octet pour octet sur les 6 repos réels. Les codes de retour ne bougent pas non plus.

**Silence délibéré dans deux cas** : index frais (un avertissement qui sort quand tout va bien finit
ignoré) et index **emprunté** au répertoire principal (hacher la doc de la worktree contre son manifest
rendrait tout le diff de la feature « périmé », par-dessus un avertissement qui dit déjà exactement cela).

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
