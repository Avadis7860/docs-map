# core — runbook (le socle stdlib-pur partagé)

`src/docsmap/core/` — les primitives sans dépendance, vendorisées de `code-map` (docs-map n'en dépend
PAS à l'exécution, il en copie le socle). Quatre modules : résolution de racine, hash de fraîcheur,
scoring lexical, I/O JSONL. Chacun a une **source unique** pour éviter les copies divergentes.

## roots.project_root() — résoudre la racine du repo cible

`src/docsmap/core/roots.py:25` · appelé par `cli._resolve`.
Entrées : `explicit=None, start=None`. Sortie : `Path` de la racine, dans l'ordre de priorité :
1. `--root` explicite ; 2. `$DOCSMAP_ROOT` (posé par un déploiement / le cockpit) ; 3. remontée
depuis le cwd jusqu'au premier répertoire contenant `.docsmap.toml` OU `.git/` (`_MARKERS`) ;
4. sinon le cwd tel quel. **Invariant : ne code jamais un `parents[N]` fixe** → portable quel que
soit le point d'invocation.

## roots.main_worktree_root() — la racine du répertoire de travail principal

`src/docsmap/core/roots.py:39` · appelé par `cli._resolve` (emprunt d'index).
Rend la racine du répertoire de travail **principal** si l'argument est une worktree git **liée**, sinon
`None`. Pourquoi ici : l'index est un dérivé gitignoré, donc `git worktree add` ne l'emporte pas — un
consommateur en worktree doit pouvoir emprunter celui du principal (cf. `runbooks/cli.md`, `_resolve`).

Mécanique, **stdlib pure, aucun sous-processus `git`** : une worktree liée porte un `.git` **fichier**
(`gitdir: <chemin>`) ; le répertoire pointé contient `commondir`, qui désigne le `.git` **partagé** ; sa
racine en est le parent. Ce choix tient l'invariant « cœur sans aucune dépendance » (l'outil répond là où
git n'est pas installé) et rend les tests fabricables sans dépôt réel.

**Fail-soft intégral** : toute déviation rend `None`, **jamais une racine devinée** — `.git` répertoire
(repo normal) ou absent · gitfile illisible ou sans préfixe `gitdir:` · `commondir` absent · `.git` commun
qui ne s'appelle pas `.git` (dépôt nu, `--separate-git-dir`). L'appelant retombe alors sur son
comportement d'origine.

## roots.rel() — chemin relatif POSIX stable

`src/docsmap/core/roots.py:77` · appelé par `build.build` et `query.check`.
Entrées : `root, p`. Sortie : `p` relatif à `root` en POSIX (`as_posix`), ou `p` tel quel si hors de
`root`. C'est la clé d'identité d'un fichier dans l'index et le manifest → même clé à l'écriture et
à la relecture (fraîcheur fiable).

## hashing.sha_text() — le hash de fraîcheur (source unique)

`src/docsmap/core/hashing.py:17` · appelé par `build.build` et `query.check`.
Entrées : `text`. Sortie : sha256 hexdigest (`encode("utf-8", "replace")` → total sur tout contenu).
**UN seul hash juge le dérivé** (écriture ET relecture) → pas de divergence. Correctif multi-OS : les
appelants lisent en newline-universel (`Path.read_text` traduit CRLF→LF), donc le même fichier produit
le même hash sur WSL/Debian/macOS quel que soit `core.autocrlf`. C'est ce qui rend le skip idempotent
de `build` fiable cross-OS.

## text.tokenize() — tokens lexicaux normalisés

`src/docsmap/core/text.py:30` · appelé par `query.where`/`read` et `text.score`.
Entrées : `text`. Sortie : `list[str]` dédupliquée. Replie les accents (`_fold`, NFKD), éclate le
camelCase, minusculise, découpe sur non-alphanum (`_SPLIT`), retire les mots-outils FR+EN
(`STOPWORDS`, **hygiène lexicale, pas de l'IDF**). Base commune de tout matching de `where`.

## text.score() — ranking lexical borné [0,1]

`src/docsmap/core/text.py:43` · appelé par `query.where` et `query.read`.
Entrées : `intent_tokens, name, haystack`. Sortie : `float ∈ [0,1]` arrondi à 3 décimales.
`0.7 × couverture + 0.3 × (hits sur le nom)` — couverture = part des termes de l'intention présents
dans le `haystack` (heading + lead), bonus = part présente dans le `name` (heading seul). Signature
**générique** (name + haystack, pas un `Symbol`) → réutilisable. Pas d'IDF : hygiène lexicale seule.
C'est le cœur du classement de `where`.

## jsonl.read_jsonl() / write_jsonl() — I/O JSONL Unicode-safe

`src/docsmap/core/jsonl.py:16` (read), `:25` (write) · read appelé par `query._load`, write par
`build.build`.
`read_jsonl` : fichier → `list[dict]`, découpe sur `\n` **uniquement** (jamais `splitlines()` qui
casse sur U+2028/2029/0085 légitimes dans une valeur JSON), `[]` si absent, lève sur ligne malformée.
`write_jsonl` : `rows` → une ligne/objet, UTF-8 `ensure_ascii=False`, `newline="\n"` (LF forcé,
cross-OS), crée les parents, renvoie le compte. Un seul point d'I/O pour l'index → format stable.

## Zones non détaillées

- Helper `_fold` (repli d'accents) et constantes `_SPLIT`/`STOPWORDS` : détails lisibles inline.
- `core/__init__.py` : ré-exports, pas de logique.
