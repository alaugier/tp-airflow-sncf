# `scripts/capturer_preuve.sh` expliqué

Fichier : [scripts/capturer_preuve.sh](../../scripts/capturer_preuve.sh).

## Rôle

Enregistrer la **sortie réelle** d'une commande dans un fichier texte,
`docs/preuves/<nom>.txt`, pour l'annexe E du rapport. Le fichier texte
est la **preuve versionnée** : lisible, comparable d'une version à
l'autre, et `scripts/rendre_preuves.py` en fait ensuite une image.

## Usage

Depuis le dossier où la commande doit tourner (la racine du projet pour
`docker compose`) :

```bash
scripts/capturer_preuve.sh 12_xcom_chemin 'wc -c data/services_gare_raw.json'
```

- `12_xcom_chemin` : nom du fichier de preuve (numéro d'ordre, puis sujet) ;
- la commande entre **guillemets simples** : elle forme **un seul
  argument**, et le shell courant n'interprète ni `$`, ni `|`, ni `;` : c'est
  le script qui les fera interpréter, au moment de l'exécution.

Résultat, `docs/preuves/12_xcom_chemin.txt` :

```text
# 16/12/2026 14:17:54 CET | code de sortie : 0 | avertissements FERNET_KEY masqués : 0
alaugier@GIGABYTE:~/projets/data_eng/tp_airflow_sncf$ wc -c data/services_gare_raw.json
28235 data/services_gare_raw.json
```

## Déroulé

| Ligne | Rôle |
|---|---|
| `set -uo pipefail` | Mode strict (tableau ci-dessous) |
| `nom="$1"`, `commande="$2"` | Lit les deux arguments ; `$1` est le premier, `$2` le second |
| `sortie="$(dirname "$(readlink -f "$0")")/../docs/preuves/${nom}.txt"` | Construit le chemin du fichier à partir de l'emplacement **du script** (`$0`), pas du dossier courant : le script marche d'où qu'on le lance |
| `brut="$(bash -c "$commande" 2>&1)"` | Exécute la commande et garde toute sa sortie |
| `code=$?` | Garde son code de sortie |
| `masques=$(grep -c ... <<<"$brut")` | Compte les avertissements `FERNET_KEY` |
| `{ ... } > "$sortie"` | Écrit l'en-tête, l'invite reconstituée et la sortie filtrée dans le fichier |

`readlink -f "$0"` donne le chemin absolu du script (liens suivis),
`dirname` en garde le dossier (`scripts/`), et `/../docs/preuves/`
remonte à la racine du dépôt.

### Pourquoi masquer `FERNET_KEY` ?

`docker compose` répète l'avertissement
`The "FERNET_KEY" variable is not set` une fois par endroit où la
variable est utilisée dans `docker-compose.yaml` (9 fois). Il ne dit rien
de la commande capturée et noierait la preuve ; il est donc retiré, mais
**compté dans l'en-tête** pour que rien ne soit caché. Explication de
l'avertissement : glossaire, « Clé Fernet ». Depuis la génération de la
clé dans `.env` (16/12/2026, preuve 15), le compteur vaut 0.

## Points de syntaxe

```bash
set -uo pipefail
brut="$(bash -c "$commande" 2>&1)"
code=$?
masques=$(grep -c 'FERNET_KEY.* variable is not set' <<<"$brut")
echo "$(whoami)@$(hostname):${PWD/#$HOME/\~}\$ ${commande}"
```

| Élément | Sens |
|---|---|
| `set -u` | Erreur si une variable non définie est utilisée (faute de frappe) |
| `set -o pipefail` | Un enchaînement `a \| b` échoue si **l'une** des commandes échoue, pas seulement la dernière |
| `"$(bash -c "$commande" 2>&1)"` | Lance la commande dans un nouveau shell et récupère sa sortie ; `2>&1` mêle les erreurs à la sortie, dans l'ordre |
| `code=$?` | `$?` est le code de sortie de la dernière commande (0 = succès) |
| `<<<"$brut"` | *Here-string* : passe le contenu d'une variable comme entrée standard de `grep` |
| `grep -c` / `grep -v` | Compte les lignes qui correspondent / garde celles qui ne correspondent pas |
| `${PWD/#$HOME/\~}` | Remplace `$HOME` par `~` au **début** (`#`) du dossier courant, comme le fait l'invite du shell |
| `{ cmd1; cmd2; } > fichier` | Regroupe plusieurs commandes pour rediriger **leur sortie commune** dans un seul fichier |
| `\$` dans `echo "...\$ ..."` | Un `$` littéral : la barre oblique empêche le shell d'y voir une variable |
| `date '+%d/%m/%Y %H:%M:%S %Z'` | Date au format choisi ; `%Z` donne le fuseau (`CET`) |

Pourquoi `set -e` (arrêt à la première erreur) n'est **pas** activé : une
commande capturée peut échouer volontairement (une preuve d'échec, par
exemple la section 22). Le script doit alors **noter** le code de sortie,
pas s'arrêter.
