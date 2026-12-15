# Mémento des commandes — TP Airflow SNCF

[README](../README.md) · [Guide du code](guide_du_code.md) · [Glossaire](glossaire.md) · [Réponses aux questions](reponses_questions.md)

Ce mémento rassemble les commandes réellement utilisées dans le TP. Il ne
retient que celles qui reviennent souvent ou qui ont servi à **prendre une
décision**. Chaque commande se lance depuis la racine du projet
(`~/projets/data_eng/tp_airflow_sncf`), dans un terminal WSL. Le document
est complété à chaque partie.

## Sommaire

- [Lire les signes de la ligne de commande](#lire-les-signes-de-la-ligne-de-commande)
- [Mesurer avant de décider](#mesurer-avant-de-décider)
- [Fichiers](#fichiers)
- [Docker Compose : démarrer, surveiller, arrêter](#docker-compose--démarrer-surveiller-arrêter)
- [Airflow en ligne de commande](#airflow-en-ligne-de-commande)
- [Qualité du code : lint, typage, tests](#qualité-du-code--lint-typage-tests)
- [Git : versionner en local](#git--versionner-en-local)
- [GitHub CLI : issues, PR, CI, release](#github-cli--issues-pr-ci-release)
- [Publier une release](#publier-une-release)
- [Interroger l'API d'Airflow](#interroger-lapi-dairflow)
- [Rapport LaTeX](#rapport-latex)

## Lire les signes de la ligne de commande

Ces signes reviennent dans la plupart des commandes de ce mémento.

| Signe | Rôle | Exemple |
|---|---|---|
| `\|` (tube) | Envoie la sortie d'une commande à l'entrée de la suivante | `docker compose logs \| grep -i error` |
| `&&` | Lance la commande suivante **seulement si** la précédente réussit (code de sortie 0) | `git switch dev && git pull` |
| `;` | Lance la commande suivante dans tous les cas | `free -m; nproc` |
| `>` / `>>` | Écrit la sortie dans un fichier, en l'écrasant / en ajoutant à la fin | `docker compose up airflow-init > init.log 2>&1` |
| `2>&1` | Envoie aussi les erreurs (sortie 2) là où va la sortie normale (sortie 1) | idem |
| `$(...)` | Remplace l'expression par la sortie de la commande | `AIRFLOW_UID=$(id -u)` → `AIRFLOW_UID=1000` |
| `$?` | Code de sortie de la dernière commande : 0 = succès | `echo $?` |
| `<<'EOF' ... EOF` | *Heredoc* : envoie plusieurs lignes de texte à une commande, sans interpréter les `$` grâce aux apostrophes | `cat >> fichier.md <<'EOF'` |

## Mesurer avant de décider

Ces commandes ont servi à **trancher** un choix, plutôt qu'à le supposer.

| Commande | Ce qu'elle mesure | Décision qu'elle a éclairée |
|---|---|---|
| `free -m` | Mémoire totale, utilisée et **disponible** (colonne `available`) en Mo | Arrêter DATA CORE : 2458 → 3773 Mo disponibles (section 6) |
| `nproc` | Nombre de processeurs vus par WSL | Prérequis de 2 CPU d'`airflow-init` (section 3) |
| `docker stats --no-stream` | Mémoire et CPU consommés par chaque conteneur, à un instant donné | DATA CORE occupait 1556 Mio ; Airflow ≈ 1,95 Gio |
| `ss -ltn \| grep ':8080 '` | Quel processus écoute déjà sur le port 8080 | Conflit de port avec DATA CORE (section 1) |
| `docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'` | Conteneurs actifs, état et ports, en tableau lisible | Repérer les conteneurs des autres projets |
| `docker inspect <conteneur> --format '{{.State.StartedAt}}'` | Heure exacte de démarrage d'un conteneur | Ordre réel de démarrage pour Q3, au lieu de l'ordre trompeur des logs |
| `diff fichier_a fichier_b` | Lignes qui diffèrent entre deux fichiers | Compose `stable` (3.4.1) contre compose 3.3.2 (section 3) |
| `sha256sum fichier` | Empreinte du fichier : deux empreintes égales = fichiers identiques | Le compose téléchargé est bien le fichier officiel, non modifié |
| `curl -sfI <url> \| head -1` | Code HTTP d'une URL, sans télécharger le contenu | Le fichier de contraintes 3.13 existe-t-il ? (`HTTP/2 200`) |
| `docker run --rm --entrypoint bash apache/airflow:3.3.2 -c 'python --version; pip list'` | Ce que contient **vraiment** l'image (Python, paquets) dans un conteneur jetable | Python 3.13 et non 3.12 ; pandas déjà présent dans l'image |
| `s=$(date +%s.%N); <commande>; e=$(date +%s.%N); echo "$e - $s" \| bc` | Durée d'une commande, en secondes | Coût de `_PIP_ADDITIONAL_REQUIREMENTS` : 1,54 s → 3,13 s (section 4) |

## Fichiers

| Commande | Rôle |
|---|---|
| `ls -la dossier/` | Liste les fichiers, y compris cachés (`-a`), avec droits, propriétaire, taille et date (`-l`) |
| `mkdir -p dags logs plugins config data` | Crée les dossiers, sans erreur s'ils existent déjà (`-p`) |
| `cat fichier` / `sed -n 10,20p fichier` | Affiche un fichier entier / seulement les lignes 10 à 20 |
| `grep -n "motif" fichier` | Cherche un motif et affiche les numéros de ligne (`-n`). `-i` ignore la casse, `-c` compte, `-v` inverse, `-E` active les expressions régulières étendues (`a\|b`) |
| `wc -l fichier` | Compte les lignes (337 lignes pour le compose officiel) |
| `curl -LfO <url>` | Télécharge un fichier sous son nom d'origine (`-O`), suit les redirections (`-L`) et échoue proprement sur une erreur HTTP (`-f`) |
| `echo -e "AIRFLOW_UID=$(id -u)" > .env` | Crée le `.env` avec l'UID de l'utilisateur (`id -u` → 1000) |
| `git check-ignore -v .env` | Vérifie qu'un fichier est bien ignoré par Git, et par quelle règle du `.gitignore` |

## Docker Compose : démarrer, surveiller, arrêter

Toutes ces commandes lisent [docker-compose.yaml](../docker-compose.yaml)
et [.env](../.env) dans le dossier courant.

### Démarrer

| Commande | Rôle | Quand |
|---|---|---|
| `docker compose config` | Affiche le compose **après** remplacement des variables du `.env`, et signale les erreurs | Avant de démarrer : vérifier ce que Compose a compris |
| `docker compose config --services` | Liste les services démarrés par défaut | Vérifier les profils (`--profile '*'` les ajoute tous) |
| `docker compose up airflow-init` | Lance l'initialisation au premier plan : migration de la base, compte `airflow`, droits | Une fois, avant le premier `up -d` (section 6) |
| `docker compose up -d` | Démarre tous les services en arrière-plan (`-d` : *detached*) | À chaque reprise du TP |
| `docker compose ps` | État et santé (`healthy`) de chaque service | Après `up -d`, jusqu'à 7 services `healthy` |
| `docker compose ps -a` | Inclut les conteneurs terminés, comme `airflow-init` (`exited (0)`) | Vérifier le code de sortie de l'init |
| `curl -s http://localhost:8080/api/v2/monitor/health` | Santé de la base, du scheduler, du triggerer et du DAG processor | Contrôle rapide sans ouvrir le navigateur |

### Surveiller et diagnostiquer

| Commande | Rôle |
|---|---|
| `docker compose logs airflow-scheduler` | Journaux d'un service. `-f` suit en direct, `--tail 50` limite aux 50 dernières lignes |
| `docker compose logs \| grep -ciE "Traceback\|Permission denied"` | Compte les erreurs dans tous les journaux (0 attendu) |
| `docker compose exec airflow-scheduler bash` | Ouvre un terminal **dans** un conteneur en cours d'exécution |
| `docker compose run --rm --no-deps <service> <commande>` | Lance un conteneur jetable (`--rm`) sans démarrer ses dépendances (`--no-deps`). Utilisé pour l'expérience du volume en section 5 |
| `docker volume ls` | Liste les volumes nommés (`tp_airflow_sncf_postgres-db-volume`) |

### Arrêter

| Commande | Effet | Données conservées ? |
|---|---|---|
| `docker compose stop` | Arrête les conteneurs sans les supprimer | Oui, tout |
| `docker compose down` | Arrête **et supprime** les conteneurs et le réseau | Oui : la base PostgreSQL (volume nommé), `dags/`, `data/`, `logs/` |
| `docker compose down -v` | Supprime aussi les volumes nommés | **Non** pour la base Airflow : historique des runs et compte `airflow` perdus. `airflow-init` est à relancer |
| `docker stop $(cat liste.txt)` | Arrête des conteneurs précis, ceux d'un autre projet par exemple | Oui. Utilisé pour DATA CORE ; `docker start $(cat liste.txt)` les relance |

## Airflow en ligne de commande

On passe par `docker compose exec airflow-scheduler`, car Airflow n'est
installé que dans les conteneurs.

| Commande (après `docker compose exec airflow-scheduler`) | Rôle |
|---|---|
| `airflow version` | Version d'Airflow (3.3.2) |
| `airflow dags list` | DAG connus. `-o json` donne une sortie exploitable par un script |
| `airflow dags list-import-errors` | Fichiers de `dags/` qui ne s'importent pas (*No data found* = aucun) : **à lancer après chaque modification d'un DAG** |
| `airflow dags trigger <dag_id>` | Déclenche un DAG Run manuel *(à venir : partie 2)* |
| `airflow tasks test <dag_id> <task_id>` | Exécute une seule tâche sans l'enregistrer en base, pour la mise au point *(à venir)* |
| `airflow config get-value core executor` | Lit une valeur de configuration effective (`CeleryExecutor`) |
| `airflow users list` | Comptes de l'interface et leurs rôles (`airflow`, Admin) |

## Qualité du code : lint, typage, tests

Les mêmes vérifications que la CI ([ci.yml](../.github/workflows/ci.yml)),
à lancer **avant** chaque commit.

| Commande | Rôle |
|---|---|
| `ruff check .` | Lint : erreurs, imports inutilisés, docstrings manquantes. `--fix` corrige ce qui peut l'être |
| `ruff format .` | Reformate le code. `--check` se contente de signaler, comme en CI |
| `mypy dags/` | Vérifie les annotations de type des DAG |
| `pytest -q` | Lance les tests de [tests/](../tests/), dont l'import des DAG |
| `python3 -m venv .venv && .venv/bin/pip install ...` | Crée un environnement virtuel isolé, puis y installe les paquets avec pip |
| `pip install "apache-airflow==3.3.2" --constraint <url constraints-3.13.txt>` | Installe Airflow avec les versions de dépendances testées par l'équipe Airflow |

## Git : versionner en local

| Commande | Rôle |
|---|---|
| `git status -sb` | Branche courante, avance ou retard sur GitHub, fichiers modifiés (forme courte) |
| `git switch dev` | Change de branche. Le contenu du dossier devient celui de la branche |
| `git switch -c feat-3-prise-en-main` | Crée une branche et s'y place (`-c` : *create*) |
| `git pull` | Récupère et intègre les commits de GitHub pour la branche courante |
| `git fetch` | Récupère les commits de GitHub sans toucher au dossier de travail |
| `git add <fichiers>` / `git add -A` | Prépare des fichiers pour le prochain commit / tous les fichiers modifiés |
| `git diff` / `git diff --staged` | Modifications non préparées / préparées |
| `git commit -m "feat: ..."` | Enregistre un commit. Préfixes : `feat`, `fix`, `docs`, `chore` |
| `git push -u origin <branche>` | Envoie la branche sur GitHub (`-u` mémorise le lien la première fois) |
| `git log --oneline --graph -10` | Historique compact des 10 derniers commits, avec les fusions |
| `git rm --cached <fichier>` | Retire un fichier du suivi de Git **sans le supprimer du disque** |
| `git show <commit>:<chemin>` | Affiche un fichier tel qu'il était dans un commit |
| `git tag -a v0.1.0 -m "..."` | Crée un tag annoté pour marquer une release |

## GitHub CLI : issues, PR, CI, release

`gh` pilote GitHub depuis le terminal.

| Commande | Rôle |
|---|---|
| `gh issue create --title ... --milestone ... --label ... --assignee @me` | Crée une issue rattachée à un milestone |
| `gh issue list` / `gh issue view 2` | Liste les issues / détaille une issue |
| `gh pr create --draft --base dev --title ... --body ...` | Ouvre une PR en brouillon vers `dev`. `Closes #2` dans le corps lie l'issue |
| `gh pr ready 9` | Passe une PR brouillon en « prête pour relecture » |
| `gh pr checks 9 --watch` | Suit la CI de la PR jusqu'à la fin : **à vérifier avant toute fusion** |
| `gh pr view 9 --json isDraft,mergeStateStatus,closingIssuesReferences` | État précis d'une PR : brouillon, fusionnable, issues qu'elle fermera |
| `gh pr merge 9 --merge` | Fusionne avec un *merge commit* (ni squash ni rebase) |
| `gh run view <id> --log` | Journal complet d'une exécution de la CI |
| `gh release create v0.1.0 --title ... --notes ...` | Publie une release GitHub à partir d'un tag |
| `gh project item-edit ...` | Change le statut d'une carte du Kanban |
| `gh api ...` | Appelle directement l'API GitHub : protection de branche, milestones, GraphQL pour le projet |

## Publier une release

Séquence suivie pour v0.1.0 à la fin de la partie 1. Chaque étape
dépend de la précédente.

```bash
git switch dev && git pull                       # 1. dev local à jour
gh pr create --base main --head dev --title "Release v0.1.0 : ..."   # 2. PR dev → main
gh pr checks 10 --watch                          # 3. CI verte avant de fusionner
gh pr merge 10 --merge                           # 4. merge commit
git fetch                                        # 5. récupère le nouveau main
git tag -a v0.1.0 origin/main -m "v0.1.0 : ..."  # 6. tag annoté sur le commit de main
git push origin v0.1.0                           # 7. un tag ne part pas avec un simple push
gh release create v0.1.0 --verify-tag --title "..." --notes-file notes.md
git merge-base --is-ancestor origin/dev origin/main && echo "avance rapide possible"
git push origin origin/main:dev                  # 8. réaligne dev sur main
```

| Élément de syntaxe | Signification |
|---|---|
| `--base main --head dev` | La PR fusionnera `dev` (source) **dans** `main` (cible) |
| `git tag -a` | Tag *annoté* : il porte un auteur, une date et un message, contrairement au tag léger (sans `-a`) |
| `origin/main` | Copie locale de la branche `main` de GitHub, mise à jour par `git fetch` |
| `--verify-tag` | Refuse de créer la release si le tag n'existe pas déjà sur GitHub, au lieu d'en créer un nouveau |
| `git merge-base --is-ancestor A B` | Code de sortie 0 si A est un ancêtre de B, c'est-à-dire si B contient tous les commits de A |
| `git push origin <source>:<cible>` | Pousse le commit `<source>` sur la branche distante `<cible>`. Git refuse si ce n'est pas une avance rapide : aucun commit n'est écrasé, contrairement à `--force` |

## Interroger l'API d'Airflow

Vérification de la connexion en section 7. L'interface d'Airflow 3
appelle elle-même cette API.

```bash
# Obtenir un jeton d'accès (JWT) avec les identifiants
T=$(curl -s -X POST http://localhost:8080/auth/token \
      -H 'Content-Type: application/json' \
      -d '{"username":"airflow","password":"airflow"}' \
    | python3 -c "import json,sys; print(json.load(sys.stdin)['access_token'])")
# L'utiliser pour appeler l'API
curl -s -H "Authorization: Bearer $T" 'http://localhost:8080/api/v2/dags?limit=1'
```

| Élément de syntaxe | Signification |
|---|---|
| `-X POST` | Méthode HTTP : `POST` envoie des données (GET par défaut) |
| `-H 'Nom: valeur'` | Ajoute un en-tête HTTP : type du contenu envoyé, ou jeton d'autorisation |
| `-d '{...}'` | Corps de la requête, ici du JSON |
| `\` en fin de ligne | Continue la commande sur la ligne suivante |
| `python3 -c "..."` | Exécute un court programme Python : ici, extrait `access_token` du JSON reçu |
| `T=$(...)` | Garde le jeton dans une variable du shell sans l'afficher |
| `-w "%{http_code}"` / `-o /dev/null` | Affiche le code HTTP / jette le contenu de la réponse |
| `?limit=1` | Paramètre de requête : un seul DAG renvoyé (mais `total_entries` donne le total) |

## Rapport LaTeX

| Commande | Rôle |
|---|---|
| `latexmk -pdf -interaction=nonstopmode -outdir=<dossier> rapport.tex` | Compile le rapport autant de fois que nécessaire (sommaire, références) sans s'arrêter sur une erreur |
| `grep -E "^! \|Overfull" <dossier>/rapport.log` | Repère les erreurs (`!`) et les débordements de texte |
| `pdftoppm -r 70 -png rapport.pdf page` | Convertit chaque page en image pour vérifier visuellement les schémas TikZ |
| `xpdf rapport.pdf &` | Ouvre le PDF (avec XLaunch démarré côté Windows) |
