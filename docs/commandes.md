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
- [pandas : explorer, agréger et joindre un tableau](#pandas--explorer-agréger-et-joindre-un-tableau)
- [Python : `*args` et `**kwargs`](#python--args-et-kwargs)
- [SQLite en ligne de commande](#sqlite-en-ligne-de-commande)
- [Git : versionner en local](#git--versionner-en-local)
- [GitHub CLI : issues, PR, CI, release](#github-cli--issues-pr-ci-release)
- [Publier une release](#publier-une-release)
- [curl en détail](#curl-en-détail)
- [Interroger l'API d'Airflow](#interroger-lapi-dairflow)
- [Secrets aléatoires](#secrets-aléatoires)
- [Rapport LaTeX](#rapport-latex)
- [Rendu Word et preuves d'exécution](#rendu-word-et-preuves-dexécution)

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
| `.venv/bin/python -I mesure.py` | Lance un script de mesure avec le Python du `.venv` (pandas, requests), sans l'activer. `-I` (mode isolé) ignore le dossier courant et les variables `PYTHON*` : un fichier local nommé comme un module (`json.py`…) ne peut pas être importé à sa place | Unicité du grain et doubles comptes mesurés sur l'API réelle (section 12) |
| `s=$(date +%s.%N); <commande>; e=$(date +%s.%N); echo "$e - $s" \| bc` | Durée d'une commande, en secondes | Coût de `_PIP_ADDITIONAL_REQUIREMENTS` : 1,54 s → 3,13 s (section 4) |

## Fichiers

| Commande | Rôle |
|---|---|
| `ls -la dossier/` | Liste les fichiers, y compris cachés (`-a`), avec droits, propriétaire, taille et date (`-l`) |
| `mkdir -p dags logs plugins config data` | Crée les dossiers, sans erreur s'ils existent déjà (`-p`) |
| `cat fichier` / `sed -n 10,20p fichier` | Affiche un fichier entier / seulement les lignes 10 à 20 |
| `grep -n "motif" fichier` | Cherche un motif et affiche les numéros de ligne (`-n`). `-i` ignore la casse, `-c` compte, `-v` inverse, `-E` active les expressions régulières étendues (`a\|b`) |
| `wc -l fichier` | Compte les lignes (337 lignes pour le compose officiel) |
| `find logs -name 'attempt=*.log' \| wc -l` | Cherche récursivement les fichiers dont le nom correspond au motif, puis les compte (24 logs en section 8) |
| `convert image.png -crop LxH+X+Y +repage sortie.png` | ImageMagick : découpe un rectangle de L×H pixels à partir du point (X, Y) ; `+repage` oublie l'ancien cadre. Utilisé pour recadrer les captures |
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
| `stat -c %i dags` / `docker compose exec airflow-worker stat -c %i /opt/airflow/dags` | Numéro d'inode du dossier sur le poste / dans le conteneur. S'ils diffèrent, le volume est accroché à un ancien dossier (section 9) |
| `docker compose ps --format '{{.Service}}\t{{.Status}}'` | État de chaque service sur une ligne. `--format` reçoit un modèle Go : `{{.Champ}}` insère un champ, `\t` une tabulation |
| `docker inspect -f '{{.Name}} {{.HostConfig.RestartPolicy.Name}} {{.State.StartedAt}}' $(docker compose ps -aq)` | Pour chaque conteneur du projet (`ps -aq` : identifiants seuls, `-a` : y compris arrêtés), sa politique de redémarrage et son heure de démarrage (UTC). Explique pourquoi la pile repart seule au démarrage de WSL : politique `always` |
| `docker image inspect apache/airflow:3.3.2 -f '{{.Config.WorkingDir}}'` | Dossier courant par défaut des processus de l'image (`/opt/airflow`) : explique où se résout un chemin relatif (Q11) |
| `docker compose logs --since 3m airflow-dag-processor \| grep sncf_services_gare.py` | Statistiques d'analyse du DAG processor sur les 3 dernières minutes (`--since`) : durée de la dernière analyse et heure (UTC) |
| `uptime -s` | Heure de démarrage de la machine (ici WSL), à comparer avec `StartedAt` |
| `docker compose restart` | Redémarre les services sans les recréer ; rattache les volumes liés aux dossiers actuels |
| `docker volume ls` | Liste les volumes nommés (`tp_airflow_sncf_postgres-db-volume`) |

### Observer un conteneur depuis Linux (annexe F)

Sans `sudo` : les processus Airflow appartiennent à l'utilisateur 1000.
Lire `/proc/<PID>/ns` ou `/proc/<PID>/cwd` d'un processus du conteneur
**depuis le poste** est pourtant refusé (ils ont le groupe 0) : passer par
`docker exec`.

| Commande | Rôle |
|---|---|
| `docker inspect -f '{{.State.Pid}}' tp_airflow_sncf-airflow-worker-1` | PID, sur le poste, du processus n° 1 du conteneur (1032 le 18/12) |
| `ps -o pid,ppid,user,args -p 1,856,1032` | Les processus listés (`-p`, séparés par des virgules), avec leur parent (`ppid`) : `systemd` → `containerd-shim-runc-v2` → `dumb-init` |
| `pstree -pT <PID>` | Arbre des enfants d'un processus, avec leur PID (`-p`), sans les *threads* (`-T`) |
| `grep NSpid /proc/<PID>/status` | Numéro du processus sur le poste puis dans son conteneur (`1032 1`) |
| `readlink /proc/self/ns/pid` / `docker exec <c> readlink /proc/1/ns/pid` | Numéro d'un espace de noms côté poste / côté conteneur : différents = isolé |
| `docker exec <c> sh -c 'ls /proc \| grep -c "^[0-9]"'` | Nombre de processus visibles (dossiers numériques de `/proc`) : 23 dans le worker, 149 sur le poste |
| `docker exec <c> cat /sys/fs/cgroup/memory.current` | Mémoire consommée par le conteneur ; `memory.max` donne sa limite (`max` : aucune) |
| `docker ps -s` | Taille de la couche inscriptible de chaque conteneur, et taille « virtuelle » avec l'image |
| `docker exec <c> grep " / " /proc/mounts` | Montage `overlay` de la racine du conteneur |
| `docker exec <c> getent hosts postgres` | Adresse IP donnée par le serveur de noms interne de Docker |
| `systemctl is-enabled docker` | `enabled` : Docker démarre avec WSL, puis relance les conteneurs `restart: always` |

### Arrêter

| Commande | Effet | Données conservées ? |
|---|---|---|
| `docker compose stop` | Arrête les conteneurs sans les supprimer. Avec `restart: always` (compose officiel), ils **repartent** au prochain démarrage de Docker, donc de WSL | Oui, tout |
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
| `airflow dags report` | Durée d'analyse de chaque fichier de DAG, nombre de DAG et de tâches. Lance une analyse dans un processus neuf : la durée inclut tous les imports du fichier |
| `airflow dags list-import-errors` | Fichiers de `dags/` qui ne s'importent pas (*No data found* = aucun) : **à lancer après chaque modification d'un DAG** |
| `airflow dags list-import-errors -l` | Analyse **sur le moment** les fichiers de `dags/`, sans lire la base : l'erreur apparaît en quelques secondes, avec sa trace complète. Code de sortie 1 s'il y a une erreur (mesuré), donc utilisable dans un script ou une CI |
| `airflow dags list -B dags-folder` | Seulement les DAG de notre dossier : écarte les DAG d'exemple (`-B example_dags`) |
| `airflow dags show sncf_services_gare \| grep -- '->'` | Analyse le fichier et décrit le graphe au format DOT (Graphviz) ; `grep -- '->'` ne garde que les arêtes, une par dépendance. `--` indique à `grep` que `'->'` est un motif, pas une option |
| `airflow dags trigger <dag_id>` | Déclenche un DAG Run manuel (`manual__…`) |
| `airflow tasks clear <dag_id> -t '^check_quality$' -d -y` | Réinitialise une tâche et ses tâches aval (`-d`), sans confirmation (`-y`). Sélectionne les runs par **dates** (`-s`, `-e`), pas par `run_id` : pour relancer un run précis, l'interface (bouton ↻, Maj + C) est plus sûre |
| `airflow dags reserialize -B dags-folder` | Analyse les fichiers et enregistre les DAG en base **tout de suite**, sans attendre le passage du DAG processor (300 s pour un nouveau fichier) |
| `airflow dags delete <dag_id> -y` | Supprime un DAG et son historique de la base (ici la copie d'essai : « Removed 14 record(s) »). Ne supprime pas le fichier |
| `airflow config get-value scheduler create_cron_data_intervals` | `False` (défaut d'Airflow 3) : une chaîne cron devient un déclencheur sans intervalle de données (`CronTriggerTimetable`) |
| `airflow dags state <dag_id> '<run_id>'` | État d'un run : `queued`, `running`, `success`, `failed`. Dans une boucle, permet d'attendre la fin du run |
| `airflow tasks states-for-dag-run <dag_id> '<run_id>' -o plain` | État, début et fin de chaque tâche d'un run |
| `airflow tasks test <dag_id> <task_id>` | Exécute une seule tâche sans l'enregistrer en base, pour la mise au point *(à venir)* |
| `airflow config get-value core executor` | Lit une valeur de configuration effective (`CeleryExecutor`) |
| `airflow users list` | Comptes de l'interface et leurs rôles (`airflow`, Admin) |
| `airflow dags details <dag_id> -o json` | Fiche d'un DAG : pause, planning, fichier source (`fileloc`) |
| `airflow tasks list <dag_id>` | Tâches d'un DAG |
| `airflow dags unpause <dag_id>` / `pause` | Active ou met en pause un DAG. Réactiver crée le run de la dernière échéance |
| `docker compose exec airflow-scheduler python /opt/airflow/dags/test_api.py` | Lance un script Python dans le conteneur, avec son réseau et ses bibliothèques, sans passer par Airflow (section 11) |
| `airflow config get-value core dag_discovery_safe_mode` | `True` : le DAG processor ignore les fichiers qui ne contiennent pas les mots `airflow` et `dag` |
| `airflow config get-value core dags_folder` | Dossier où Airflow cherche les DAG (`/opt/airflow/dags`) |
| `airflow dags list-runs <dag_id>` | DAG Runs du DAG : `run_id`, état, date logique, début, fin |

### Logs des tâches

| Commande | Rôle |
|---|---|
| `docker compose logs airflow-apiserver --since <début> --until <fin> \| grep xcoms` | Appels des tâches à l'API d'exécution pour les XCom : `POST` = écriture d'un retour, `GET` = lecture par la tâche aval |
| `docker compose exec postgres psql -U airflow -d airflow -c "select task_id, key, value from xcom where run_id='<run>'"` | Les XCom d'un run, lus directement dans la base de métadonnées |
| `docker compose exec postgres psql -U airflow -d airflow -At -c "select version_number, created_at from dag_version where dag_id='<dag>' order by 1 desc"` | Versions du DAG enregistrées. Modifier le corps d'une tâche sans changer le graphe ne crée pas de version (mesuré en section 22) |
| `docker compose exec postgres psql -U airflow -d airflow -x -c "select timetable_summary, next_dagrun, next_dagrun_data_interval_start, next_dagrun_data_interval_end from dag where dag_id='<dag>'"` | Prochain run calculé par le scheduler et son intervalle (UTC). `-x` affiche une ligne par champ |
| `TZ=Europe/Paris date -d '2026-12-18 06:00 UTC'` | Convertit une heure UTC en heure de Paris |
| `.venv/bin/python scripts/questions_metier.py` | Les questions métier de la section 25 en SQL, sur la base du DAG, ouverte en lecture seule. Voir [la page du script](script/questions_metier.md) |
| `.venv/bin/python scripts/comparer_plannings.py` | Prochains runs de `0 7 * * *` selon Airflow 3 (déclencheur) et Airflow 2 (intervalle), l'hiver et l'été |
| `dmesg \| grep "Time jumped backwards"` | Reculs de l'horloge de WSL (resynchronisation avec Windows). Explique des horodatages Airflow incohérents, par exemple une tâche qui finit avant d'avoir commencé |
| `ls logs/dag_id=sncf_services_gare/run_id=<run>/task_id=*/` | Un fichier `attempt=N.log` par tentative de tâche, monté depuis le conteneur. Format JSON, un événement par ligne |
| `.venv/bin/python scripts/resumer_logs.py [run_id]` | Messages de notre code et erreurs de chaque tâche du run (dernier run par défaut), en heure de Paris. Voir [la page du script](script/resumer_logs.md) |
| `docker compose exec postgres psql -U airflow -d airflow -At -c "select task_id, state, try_number from task_instance where run_id='<run>' order by task_id"` | État et numéro de tentative de chaque tâche d'un run, à l'instant. Relancée toutes les quelques secondes dans une boucle `while`, elle montre le passage `queued` → `up_for_retry` → `failed` (section 24, preuve 37). `-At` : sortie brute, champs séparés par `\|` |
| `docker compose exec postgres psql -U airflow -d airflow -c "select run_id, run_type, start_date, state from dag_run where dag_id='<dag>' order by start_date desc"` | **Tous** les runs d'un DAG, avec leur type (`manual`, `scheduled`). À lire en entier : tronquée par `head`, cette liste m'a caché en section 23 le run de rattrapage `scheduled__…` |
| `d=$(mktemp -d); cp data/sncf_services_gare.db "$d/"; sqlite3 "$d/sncf_services_gare.db" < fichier.sql; rm -r "$d"` | Essaie un script SQL sur une **copie** de la base, dans un dossier temporaire créé par `mktemp -d`, puis supprime la copie : la base du DAG reste intacte (preuve 42). `<` envoie le fichier SQL à `sqlite3` comme si on le tapait |
| `getent hosts <nom>` | Résout un nom de machine comme le ferait un programme (DNS, `/etc/hosts`). Code de sortie 2 : nom introuvable. Vérifié sur `ressources.data.sncf.invalid` avant le test des retries |
| `docker compose exec airflow-scheduler python -c "import inspect; from airflow.sdk import BaseOperator; print(inspect.signature(BaseOperator.__init__))"` | Paramètres acceptés par un opérateur et leurs valeurs par défaut, dans la version installée. `inspect.getsource` en donne le code et la docstring. Sert à vérifier un paramètre (ici `retry_exponential_backoff`) au lieu de se fier à une doc d'une autre version |

### Régler la planification

Deux niveaux : la **configuration** d'Airflow (`airflow.cfg` ou variables
d'environnement `AIRFLOW__<SECTION>__<CLÉ>`), qui fixe des valeurs par
défaut pour tous les DAG, et les **paramètres du `@dag`**, qui priment
pour un DAG. Valeurs lues dans notre conteneur le 17/12 avec
`airflow config get-value <section> <clé>` :

| Réglage de configuration | Valeur ici | Rôle |
|---|---|---|
| `[scheduler] create_cron_data_intervals` | `False` | Une chaîne cron devient un `CronTriggerTimetable` (déclencheur, sans intervalle). `True` : `CronDataIntervalTimetable`, comportement d'Airflow 2 |
| `[scheduler] create_delta_data_intervals` | `False` | Même choix pour un planning donné en durée (`schedule=timedelta(hours=6)`) : `DeltaTriggerTimetable` ou `DeltaDataIntervalTimetable` |
| `[scheduler] catchup_by_default` | `False` | Valeur de `catchup` quand le DAG ne la précise pas. Même à `False`, le dernier déclenchement manqué est lancé (mesuré en section 23) |
| `[core] default_timezone` | `utc` | Fuseau d'un `start_date` sans fuseau. Notre `start_date` en a un (Europe/Paris) : c'est lui qui compte |
| `[core] dags_are_paused_at_creation` | `true` | Un nouveau DAG arrive en pause (d'où `unpause` en section 21) |
| `[core] max_active_runs_per_dag` | `16` | Runs simultanés d'un même DAG, par défaut |
| `[core] max_active_tasks_per_dag` | `16` | Tâches simultanées d'un même DAG, par défaut |
| `[scheduler] max_dagruns_to_create_per_loop` | `10` | Runs créés au plus par tour du scheduler (limite le rattrapage massif) |

| Paramètre du `@dag` (Airflow 3.3.2) | Rôle |
|---|---|
| `schedule` | Chaîne cron, `timedelta`, préréglage (`"@daily"`), objet *timetable*, ou liste d'*assets* (déclenchement par la donnée). `None` : manuel seulement |
| `start_date`, `end_date` | Bornes de la planification. Le fuseau du `start_date` est celui du cron |
| `catchup` | Rattraper ou non les intervalles passés depuis `start_date` |
| `max_active_runs`, `max_active_tasks` | Plafonds propres au DAG |
| `max_consecutive_failed_dag_runs` | Met le DAG en pause après N runs en échec d'affilée |
| `dagrun_timeout` | Durée maximale d'un run, au-delà il échoue |
| `is_paused_upon_creation` | Remplace `dags_are_paused_at_creation` pour ce DAG |

Objets *timetable* exportés par `airflow.sdk` (liste lue dans
`airflow.sdk.__all__`) : `CronTriggerTimetable` (accepte aussi
`interval=` et `run_immediately=`), `CronDataIntervalTimetable`,
`MultipleCronTriggerTimetable` (plusieurs crons pour un DAG),
`DeltaTriggerTimetable`, `DeltaDataIntervalTimetable`, `EventsTimetable`
(liste de dates précises), `AssetOrTimeSchedule` (horaire **ou** arrivée
d'une donnée), `CronPartitionTimetable`, `PartitionedAssetTimetable`.
Seul `CronTriggerTimetable` a été essayé dans ce TP.

| Commande | Rôle |
|---|---|
| `docker compose exec airflow-scheduler airflow config get-value scheduler create_cron_data_intervals` | Valeur effective d'un réglage (fichier, variable d'environnement ou défaut) |
| `docker compose exec airflow-scheduler airflow config list --section scheduler` | Les réglages d'une section |
| `docker compose exec airflow-scheduler python -c "import airflow.sdk as s; print([n for n in s.__all__ if 'Timetable' in n])"` | Les classes de planning disponibles dans la version installée |

### Lire une expression cron

```text
0 7 * * *
│ │ │ │ └─ jour de la semaine (0-6, 0 = dimanche) : * = tous
│ │ │ └─── mois (1-12) : * = tous
│ │ └───── jour du mois (1-31) : * = tous
│ └─────── heure (0-23) : 7
└───────── minute (0-59) : 0
```

| Exemple | Signification |
|---|---|
| `0 7 * * *` | chaque jour à 07:00 |
| `0 7 * * 1-5` | du lundi au vendredi à 07:00 |
| `*/15 * * * *` | toutes les 15 minutes |
| `0 7 1 * *` | le 1er de chaque mois à 07:00 |

L'heure est celle du **fuseau du DAG** : celui du `start_date`
(`pendulum.datetime(..., tz="Europe/Paris")`), et non le fuseau par
défaut d'Airflow (UTC). Le changement d'heure est géré automatiquement.

## Qualité du code : lint, typage, tests

Les mêmes vérifications que la CI ([ci.yml](../.github/workflows/ci.yml)),
à lancer **avant** chaque commit.

| Commande | Rôle |
|---|---|
| `ruff check .` | Lint : erreurs, imports inutilisés, docstrings manquantes. `--fix` corrige ce qui peut l'être |
| `ruff format .` | Reformate le code. `--check` se contente de signaler, comme en CI |
| `mypy dags/` | Vérifie les annotations de type des DAG |
| `pytest -q` | Lance les tests de [tests/](../tests/), dont l'import des DAG |
| `python3 -m venv .venv && .venv/bin/pip install ...` | Crée un environnement virtuel isolé, puis y installe les paquets avec pip (fait en section 10 : 59 s, 663 Mo) |
| `source .venv/bin/activate` / `deactivate` | Active l'environnement : `python`, `ruff`, `mypy`, `pytest` sont alors ceux du `.venv`. Sans activation, on peut écrire `.venv/bin/ruff` |
| `pytest -q tests/test_sncf_services_gare.py` / `pytest -q tests/fichier.py::test_nom` | Lance un seul fichier de tests, ou un seul test (`::` sépare le fichier du nom du test) |
| `AIRFLOW_HOME=$PWD/.venv/airflow_home AIRFLOW__CORE__LOAD_EXAMPLES=False pytest -v` | Lance les tests avec une configuration Airflow jetable, placée dans le `.venv`. `VAR=valeur commande` ne définit la variable que pour cette commande |
| `.venv/bin/jupyter nbconvert --to notebook --execute --inplace <notebook>.ipynb` | Exécute un notebook de haut en bas, sans interface, et enregistre les sorties dans le fichier (`--inplace`) |
| `ruff check .` / `ruff format notebooks/` | ruff contrôle et formate aussi les cellules de code des `.ipynb` |
| `pip install "apache-airflow==3.3.2" --constraint <url constraints-3.13.txt>` | Installe Airflow avec les versions de dépendances testées par l'équipe Airflow |

## pandas : explorer, agréger et joindre un tableau

pandas manipule des tableaux en mémoire (`DataFrame`) depuis Python, dans
le notebook comme dans le DAG. Ce ne sont pas des commandes du shell :
elles s'écrivent dans une cellule du notebook ou dans le code de la tâche.
L'[annexe D du rapport](latex/annexe_pandas.tex) dessine chacune de ces
opérations sur un extrait réel de 7 lignes, avec la requête SQL
équivalente. Chaque équivalence a été vérifiée sur SQLite.

### Lire la syntaxe

| Syntaxe | Ce qu'elle veut dire |
|---|---|
| `df["gare"]` | Une colonne : une `Series` (valeurs + index) |
| `df[["gare", "trigramme"]]` | Plusieurs colonnes : la liste intérieure est **la liste des noms**, le résultat reste un `DataFrame` |
| `df[df["trigramme"] == "NMS"]` | Filtre : `df["trigramme"] == "NMS"` donne une Series de booléens, et `df[...]` garde les lignes à `True` |
| `df.loc[[7, 11]]` | Lignes choisies par leur **étiquette** d'index (et non leur position) |
| `nom=("colonne", "fonction")` | *Agrégation nommée* dans `agg` : crée la colonne `nom` en appliquant `fonction` à `colonne` dans chaque groupe |
| `(df.groupby(...)` ↵ `.agg(...))` | Chaînage de méthodes : chaque `.methode()` s'applique au résultat de la précédente. Les parenthèses extérieures permettent d'aller à la ligne |

### Méthodes utilisées

| Méthode | Rôle | Équivalent SQL | Vu en |
|---|---|---|---|
| `pd.DataFrame(records)` | Construit un tableau à partir d'une liste de dictionnaires (un dictionnaire = une ligne) | `CREATE TABLE` + `INSERT` | 11 |
| `df.shape`, `len(df)` | Dimensions `(lignes, colonnes)` ; nombre de lignes | `SELECT COUNT(*)` | 11, annexe D |
| `df.isna().sum()` | Nombre de valeurs vides par colonne | `COUNT(*) - COUNT(col)` | 11 |
| `df.rename(columns={"gare": "station"})` | Renomme des colonnes (dictionnaire ancien → nouveau) | `SELECT gare AS station` | 11, 16 |
| `df["col"].value_counts()` | Nombre de lignes par valeur, du plus fréquent au moins fréquent | `GROUP BY col` + `COUNT(*)` + `ORDER BY` | 11 |
| `df["col"].unique()` / `.nunique()` | Valeurs distinctes / leur nombre | `SELECT DISTINCT` / `COUNT(DISTINCT col)` | 11 |
| `df.groupby(cles, as_index=False).agg(...)` | Découpe en groupes (un par valeur de `cles`), applique les agrégations, rassemble une ligne par groupe. `as_index=False` garde les clés en colonnes | `GROUP BY cles` | 11, 12, 18 |
| `size` / `count` / `nunique` | Dans `agg` : toutes les lignes / les valeurs non vides / les valeurs distinctes | `COUNT(*)` / `COUNT(col)` / `COUNT(DISTINCT col)` | 12, 18 |
| `df.duplicated(cles).sum()` | Nombre de lignes dont la combinaison `cles` est déjà apparue plus haut (`keep="first"`) | `SUM(c - 1)` sur `GROUP BY cles` | 12, 17 |
| `df.merge(autre, on=cles)` | Jointure : ajoute à chaque ligne les colonnes de la ligne de `autre` qui a la même clé. `how="inner"` par défaut ; `validate="many_to_one"` lève une erreur si la clé n'est pas unique à droite | `JOIN autre ON ...` | 12 |
| `df.groupby(cle)["col"].transform("size")` | Calcule une valeur par groupe et la renvoie **sur chaque ligne** du groupe : même nombre de lignes, une colonne en plus. Remplace la jointure fait × agrégat | `COUNT(*) OVER (PARTITION BY cle)` (fonction de fenêtre) | annexe D |
| `df.merge(df, on="trigramme")` puis filtre `a < b` | Jointure d'une table avec elle-même : forme les paires de services d'une même gare (62 paires) | `JOIN df AS b ON ... AND a.s < b.s` | annexe D |
| `df.sort_values(["a", "b"])` | Trie les lignes | `ORDER BY a, b` | 11 |
| `df["col"].str.fullmatch(r"[A-Z]{3}")` | Teste chaque valeur contre une expression régulière, sur toute la chaîne | `GLOB '[A-Z][A-Z][A-Z]'` (SQLite) | 11, 17 |
| `df.to_sql("table", conn, if_exists="replace", index=False)` | Écrit le tableau dans une base SQL, en remplaçant la table | `DROP TABLE` + `CREATE TABLE` + `INSERT` | 18 |
| `pd.read_sql("SELECT ...", conn)` | Exécute une requête et renvoie le résultat en `DataFrame` | — | 19, annexe D |

### Pièges mesurés

- `count` compte des **lignes non vides**, pas des valeurs distinctes : sur
  la table de faits, `df["trigramme"].count()` donne 252, alors qu'il y a
  202 gares (`nunique`).
- Un `merge` entre deux grains différents **recopie** les valeurs : la
  jointure garde 252 lignes, mais la somme de `nb_services` passe de 252 à
  376. Aucune erreur n'est levée. La colonne recopiée sert à filtrer ou
  à calculer ligne par ligne, pas à être additionnée.
- Si la clé n'est unique d'aucun côté, ce sont les **lignes** qui se
  multiplient (fait × fait sur le trigramme : 376 lignes).
  `validate="many_to_one"` arrête ce cas par une `MergeError`.
- `value_counts` ne départage pas les ex æquo : pour un ordre stable,
  trier ensuite avec `sort_values`.

## Python : `*args` et `**kwargs`

Dans la définition d'une fonction, `*` et `**` **ramassent** les
arguments en trop ; dans un appel, ils **déballent** une collection en
arguments. Les noms `args` et `kwargs` sont une convention : seules les
étoiles comptent.

| Syntaxe | Dans une définition | Dans un appel |
|---|---|---|
| `*args` | Ramasse les arguments **positionnels** en trop dans un **tuple** | `f(*liste)` déballe une liste ou un tuple : chaque élément devient un argument positionnel |
| `**kwargs` | Ramasse les arguments **nommés** (`nom=valeur`) en trop dans un **dictionnaire** | `f(**dico)` déballe un dictionnaire : chaque clé devient un nom d'argument |

Exemple exécuté (17/12/2026) :

```python
def montrer(*args, **kwargs):
    print("args   =", args)
    print("kwargs =", kwargs)

montrer("base.db", 10, mode="ro", timeout=5)
# args   = ('base.db', 10)
# kwargs = {'mode': 'ro', 'timeout': 5}

def additionner(a, b, c):
    return a + b + c

additionner(*[1, 2, 3])                 # 6 : comme additionner(1, 2, 3)
additionner(**{"a": 1, "b": 2, "c": 3}) # 6 : comme additionner(a=1, b=2, c=3)
```

Usage dans le TP : **transmettre sans connaître**. Une fonction qui en
remplace une autre (espion, panne simulée) reçoit tout ce qu'on lui passe
et le transmet tel quel à la vraie :

```python
def espion(*args, **kwargs):          # ramasse : (requête, conn) et {"params": (10,)}
    resultat = original(*args, **kwargs)  # déballe : même appel que la tâche
    lus.append(resultat)
    return resultat
```

Appelée par `pd.read_sql_query(query, conn, params=(TOP_N,))`, elle
reçoit 2 arguments positionnels et `['params']` en nommé (mesuré).

Ordre imposé dans une définition : `def f(a, b, *args, c=0, **kwargs)`.
Un paramètre placé **après** `*args` (ici `c`) ne peut être passé que
par son nom.

## SQLite en ligne de commande

### Installer le client (WSL Ubuntu)

```bash
sudo apt install sqlite3      # paquet Ubuntu 24.04 : SQLite 3.45.1
sqlite3 --version
```

Installé par l'apprenant le 17/12/2026 (paquet `3.45.1-1ubuntu2.12`).
Les commandes ci-dessous ont d'abord été testées sur la vraie base avec
ce même paquet extrait sans installation (`apt-get download sqlite3`,
puis `dpkg -x`), puis avec le client installé (preuve 25).

Sans installer : `python3 -m sqlite3 base.db` (Python 3.12 et plus)
ouvre un shell qui accepte le SQL, mais aucune commande à point sauf
`.help`, `.quit` et `.version`.

### Ouvrir la base

| Commande | Rôle |
|---|---|
| `sqlite3 data/sncf_services_gare.db` | Ouvre le shell sur la base, en lecture-écriture (`.databases` affiche `r/w`). **Attention** : si le fichier n'existe pas, SQLite le crée vide (une faute de frappe donne une base vide, sans erreur) |
| `sqlite3 -readonly data/sncf_services_gare.db` | Ouvre en lecture seule : une écriture échoue (`attempt to write a readonly database`, mesuré). Conseillé sur un livrable |
| `.open --readonly data/sncf_services_gare.db` | Depuis le shell : change de base |
| `.databases` | Affiche la base ouverte et son mode (`r/o` en lecture seule) |
| `sqlite3 -readonly -header -column base.db "SELECT …"` | Exécute une requête et rend la main, sans entrer dans le shell |
| `.quit` (ou Ctrl-D) | Quitte |

### Commandes à point (propres au shell sqlite3)

Elles commencent par un point, **sans** point-virgule final ; les
requêtes SQL, elles, se terminent par `;`.

| Commande | Rôle |
|---|---|
| `.tables` | Liste les tables |
| `.schema agg_services_par_type` | Affiche le `CREATE TABLE` d'une table (toutes sans argument) |
| `.headers on` | Affiche le nom des colonnes |
| `.mode column` | Aligne le résultat en colonnes (autres : `box`, `csv`, `markdown`) |
| `.help` | Liste toutes les commandes à point |

### Requêtes utiles sur la base du TP

```sql
-- Les champs d'une table : nom, type, NOT NULL, valeur par défaut, clé primaire
PRAGMA table_info(fact_services_gare);

-- Les types de service, du plus répandu au plus rare
SELECT * FROM agg_services_par_type ORDER BY station_count DESC;

-- Les gares les plus diverses
SELECT station, station_code, service_type_count
FROM agg_services_par_gare
WHERE service_type_count >= 3
ORDER BY service_type_count DESC, station;

-- Les services d'une gare
SELECT service_type FROM fact_services_gare WHERE station_code = 'PLY';
```

Résultat réel de `PRAGMA table_info(fact_services_gare)` : 4 colonnes
`TEXT`, `notnull` à 0 et `pk` à 0 partout (pandas ne crée ni contrainte ni
clé). La troisième requête renvoie 8 gares : Gare de Lyon et Nîmes (4),
puis six gares à 3 types.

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
| `git reflog --date=iso` | Journal local de **tous** les déplacements de `HEAD` (commits, changements de branche, pull), avec l'heure. A permis de dater la suppression de `dags/` en section 9 |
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

## curl en détail

`curl` envoie une requête HTTP et affiche la réponse. Sa forme générale :

```
curl [options] URL
```

Sans option, il fait un `GET` et écrit le **corps** de la réponse dans le
terminal. Les options changent la requête envoyée ou ce qui est affiché.

### Les options utilisées dans le TP

| Option | Forme longue | Effet |
|---|---|---|
| `-s` | `--silent` | Masque la barre de progression et les messages d'erreur. Indispensable quand la sortie part dans un tube (`\|`) |
| `-S` | `--show-error` | Avec `-s`, réaffiche quand même les erreurs |
| `-f` | `--fail` | Code de sortie non nul (22) si le serveur répond 400 ou plus, sans afficher la page d'erreur. Rend `&&` fiable |
| `-L` | `--location` | Suit les redirections (`301`, `302`) jusqu'à la page finale |
| `-O` | `--remote-name` | Enregistre la réponse dans un fichier qui porte le nom de la fin de l'URL |
| `-o fichier` | `--output` | Enregistre la réponse dans le fichier indiqué. `-o /dev/null` la jette |
| `-I` | `--head` | Requête `HEAD` : en-têtes seulement, sans corps |
| `-D fichier` | `--dump-header` | Enregistre les en-têtes de la réponse (statut, `set-cookie`, `location`) |
| `-i` | `--include` | Affiche les en-têtes avant le corps |
| `-v` | `--verbose` | Affiche tout l'échange, requête comprise : utile pour déboguer |
| `-X MÉTHODE` | `--request` | Force la méthode HTTP (`POST`, `PUT`, `DELETE`) |
| `-H 'Nom: valeur'` | `--header` | Ajoute un en-tête à la requête. Peut être répété |
| `-d 'données'` | `--data` | Envoie un corps de requête. Implique `POST` |
| `--data-urlencode 'clé=valeur'` | — | Comme `-d`, mais encode les caractères spéciaux à la manière d'un formulaire web |
| `-c fichier` | `--cookie-jar` | Enregistre les cookies reçus dans un fichier |
| `-b fichier` | `--cookie` | Renvoie les cookies de ce fichier, comme un navigateur |
| `-w 'format'` | `--write-out` | Affiche une information après la réponse : `%{http_code}` (statut), `%{redirect_url}`, `%{time_total}` |

Les options courtes se combinent : `-sfI` vaut `-s -f -I`, et `-LfO` vaut
`-L -f -O`.

### Les commandes du TP, décomposées

**Télécharger le compose officiel** (section 3) :

```bash
curl -LfO 'https://airflow.apache.org/docs/apache-airflow/3.3.2/docker-compose.yaml'
```

`-L` suit une éventuelle redirection du site, `-f` fait échouer la
commande au lieu d'enregistrer une page d'erreur 404 sous le nom
`docker-compose.yaml`, et `-O` garde le nom `docker-compose.yaml`. Les
apostrophes protègent l'URL des interprétations du shell.

**Tester qu'une URL existe sans la télécharger** (section 1) :

```bash
curl -sfI https://raw.githubusercontent.com/apache/airflow/constraints-3.3.2/constraints-3.13.txt | head -1
# HTTP/2 200
```

`-I` ne demande que les en-têtes. `head -1` garde la ligne de statut.

**Santé d'Airflow** (section 6) :

```bash
curl -s http://localhost:8080/api/v2/monitor/health
```

C'est un simple `GET` sur un point d'entrée public, sans jeton. La
réponse JSON donne l'état de chaque composant.

**Seulement le code de statut** (section 7) :

```bash
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:8080/auth/login/
# 200
```

`-o /dev/null` jette le corps (la page HTML) et `-w` affiche le statut.
`\n` ajoute un retour à la ligne après le statut.

**Rejouer la connexion d'un navigateur** (section 7, annexe JWT) :

```bash
# 1. Charger la page de connexion, garder ses cookies, extraire le jeton anti-CSRF
csrf=$(curl -s -c jar.txt http://localhost:8080/auth/login/ \
       | grep -oP 'name="csrf_token"[^>]*value="\K[^"]+')
# 2. Soumettre le formulaire avec ces cookies, enregistrer les nouveaux
curl -s -b jar.txt -c jar.txt -o /dev/null -D headers.txt \
     --data-urlencode "csrf_token=$csrf" \
     --data-urlencode "username=airflow" --data-urlencode "password=airflow" \
     "http://localhost:8080/auth/login/?next=%2F"
grep -iE "^HTTP|^location|^set-cookie" headers.txt   # 302, cookie _token = JWT
# 3. Appeler l'API avec les seuls cookies, comme le fait la page web
curl -s -o /dev/null -w '%{http_code}' -b jar.txt 'http://localhost:8080/api/v2/dags?limit=1'
```

- `grep -oP '…\K[^"]+'` : `-o` n'affiche que la partie trouvée, `-P`
  active la syntaxe Perl, et `\K` « oublie » ce qui précède. On ne garde
  donc que la valeur de l'attribut.
- `-c jar.txt` puis `-b jar.txt` : le serveur associe le jeton CSRF au
  cookie de session reçu à l'étape 1. Sans ce cookie, il refuserait le
  formulaire.
- `?next=%2F` : page où aller après la connexion. `%2F` est `/` encodé.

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

### Lire un XCom

```bash
T=$(curl -s -X POST localhost:8080/auth/token -H 'Content-Type: application/json' \
      -d '{"username":"airflow","password":"airflow"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')
curl -s -H "Authorization: Bearer $T" \
  "localhost:8080/api/v2/dags/sncf_services_gare/dagRuns/<run_id>/taskInstances/check_api/xcomEntries/return_value"
```

| Élément | Sens |
|---|---|
| `T=$(...)` | Range dans `T` le jeton obtenu (section 7) |
| `python3 -c '...'` | Petit programme Python en ligne : lit le JSON reçu et n'affiche que `access_token` |
| `.../xcomEntries/return_value` | L'XCom créé par le `return` de la tâche |
| `<run_id>` | Le `+` du fuseau (`+00:00`) s'écrit `%2B` dans une URL, sinon il est lu comme une espace |

### Interroger l'API SNCF avec un filtre

| Commande | Rôle |
|---|---|
| `curl -s -G "<url>/records" --data-urlencode "where=trigramme='ZZZ'" --data-urlencode "limit=1"` | `-G` met les paramètres dans l'URL ; `--data-urlencode` encode espaces et guillemets. Un filtre sans résultat renvoie HTTP 200 et `total_count: 0` (Q13) |

### Paginer l'API SNCF

| Commande | Rôle |
|---|---|
| `curl -s -G "<url>/records" --data-urlencode 'limit=100' --data-urlencode 'offset=100' --data-urlencode 'order_by=gare, serviceattente'` | Page 2 : 100 lignes à partir du rang 100, dans un ordre stable. `limit` va de 1 à 100 (101 : refusé, `InvalidRESTParameterError`) ; sans `limit`, 10 lignes |
| `… \| python3 -m json.tool --compact --no-ensure-ascii` | Remet le JSON sur une ligne, accents lisibles (`Achères` et non `Ach\u00e8res`) |

### Lire les XCom dans la base d'Airflow

```bash
docker compose exec -T postgres psql -U airflow -d airflow -c \
  "select x.task_id, x.value::text, octet_length(x.value::text) as octets
   from xcom x join dag_run r on r.id = x.dag_run_id
   where r.run_id = '<run_id>' order by 1;"
```

| Élément | Sens |
|---|---|
| `docker compose exec -T postgres psql -U airflow -d airflow` | Lance le client PostgreSQL dans le conteneur de la base de métadonnées (utilisateur et base `airflow`) ; `-T` sans terminal interactif |
| `-c "…"` | Exécute une requête et quitte |
| `x.value::text` | `::` convertit la valeur (stockée en JSON) en texte |
| `octet_length(…)` | Taille en octets : 42 pour le chemin du JSON brut (Q14) |
| `join dag_run r on r.id = x.dag_run_id` | La table `xcom` référence le run par un numéro ; la jointure permet de filtrer par `run_id` lisible |

À réserver à la lecture : on n'écrit jamais à la main dans la base
d'Airflow.

### Lire le Parquet produit par la transformation

```bash
docker compose exec -T airflow-worker python -c "import pandas as pd; df = pd.read_parquet('/opt/airflow/data/services_gare_clean.parquet'); df.info(); print(df.head(3).to_string())"
```

| Élément | Sens |
|---|---|
| `docker compose exec -T airflow-worker python -c "…"` | Lance un court programme Python **dans le worker** : même pandas que la tâche (3.0.5), et chemin vu du conteneur |
| `pd.read_parquet(chemin)` | Relit le fichier Parquet en tableau, types compris |
| `df.info()` | Résumé : nombre de lignes, colonnes, valeurs non nulles, types |
| `df.head(3).to_string()` | Les 3 premières lignes, en texte complet (sans coupure `…`) |

### Lire un Parquet depuis VS Code (poste)

Un `.parquet` est un fichier **binaire** : l'éditeur de VS Code ne
l'affiche pas tel quel. Trois façons, sans rien installer de plus que
l'option 3 :

| Façon | Comment |
|---|---|
| 1. Terminal | `.venv/bin/python -c "import pandas as pd; df = pd.read_parquet('data/services_gare_clean.parquet'); df.info(); print(df.head(10).to_string())"` (le `.venv` a pandas 3.0.5 et pyarrow, comme le worker) |
| 2. Notebook | Le `.parquet` **ne s'ouvre pas** comme un notebook : on le lit **depuis** un notebook. Ouvrir un `.ipynb` (par exemple `notebooks/01_exploration_api_sncf.ipynb`), noyau `.venv`, puis une cellule `import pandas as pd` et `pd.read_parquet("../data/services_gare_clean.parquet")` en dernière ligne : le tableau s'affiche sous la cellule |
| 3. Extension **Data Wrangler** (Microsoft) | `code --install-extension ms-toolsai.datawrangler`, puis clic droit sur le fichier → *Open in Data Wrangler* : tableau navigable, filtres, statistiques par colonne. Elle s'appuie sur l'interpréteur Python choisi (prendre `.venv`) |

### Voir les XCom dans l'interface d'Airflow

| Page | Contenu |
|---|---|
| `localhost:8080/dags/<dag_id>/tasks/<task_id>` (clic sur le **nom** d'une tâche) | La tâche **tous runs confondus** : Aperçu, Task Instances, Journal d'audit. **Pas d'onglet XCom** |
| `localhost:8080/dags/<dag_id>/runs/<run_id>/tasks/<task_id>` (clic sur une **case** de la grille) | Une **task instance** : onglets Journaux, Modèles rendus, **Stockage**, Événements d'actifs, Journal d'audit, Code, Détails. Les XCom sont dans **Stockage → XCom** (clé `return_value`, horodatage, valeur ; boutons pour modifier ou supprimer) |
| Menu **Parcourir → XComs** | Tous les XCom, filtrables par DAG, run, tâche |

### Inspecter la base SQLite et le modèle

| Commande | Rôle |
|---|---|
| `.venv/bin/python scripts/inspecter_base.py` | Schéma, nombre de lignes et **empreinte** du contenu de chaque table, totaux des agrégats. Deux runs aux empreintes égales = base identique (idempotence) |
| `.venv/bin/jupyter nbconvert --to notebook --execute --inplace notebooks/02_requetes_metier_sqlite.ipynb` | Rejoue les requêtes métier SQL du notebook sur la base et enregistre les sorties |
| `.venv/bin/python scripts/verifier_modele.py` | Verse les données réelles dans le modèle normalisé (`docs/modele/mpd_normalise.sql`), compare les vues aux tables du DAG, teste les contraintes et la cohérence de `proposer` (orphelins, gares sans service) |
| `.venv/bin/python -c "import sqlite3; c = sqlite3.connect('data/sncf_services_gare.db'); print(c.execute('select * from agg_services_par_type').fetchall())"` | Une requête ponctuelle, sans client `sqlite3` installé |

Requêtes SQLite utiles :

| Requête | Rôle |
|---|---|
| `SELECT name, sql FROM sqlite_master WHERE type = 'table'` | Liste les tables et leur `CREATE TABLE` |
| `PRAGMA table_info('fact_services_gare')` | Colonnes d'une table : nom, type, `NOT NULL`, clé primaire |
| `PRAGMA index_list('fact_services_gare')` | Index d'une table (vide ici : `to_sql` n'en crée pas) |
| `PRAGMA foreign_keys = ON` / `PRAGMA foreign_key_check` | Active la vérification des clés étrangères / liste les lignes orphelines |
| `ATTACH DATABASE 'autre.db' AS tp` | Ouvre une deuxième base dans la même connexion, tables préfixées `tp.` |
| `python -c "…dag.get_task('load_sqlite').upstream_task_ids"` | Tâches amont d'une tâche, lues dans le DAG chargé par `DagBag` (c'est ce que vérifie `test_dependances_en_chaine`) |
| `sqlite3.connect(":memory:")` | Base SQLite **en mémoire**, vide, sans fichier ; disparaît à la fermeture. Pratique dans un test |
| `conn.executemany("INSERT INTO t VALUES (?, ?)", lignes)` | Exécute l'`INSERT` une fois par tuple de `lignes` ; chaque `?` reçoit une valeur |
| `sqlite3.connect("file:data/sncf_services_gare.db?mode=ro", uri=True)` | Ouvre la base en **lecture seule** depuis Python : toute écriture échoue |
| `ls -li data/` | `-i` affiche l'**inode** : un numéro qui change après un run prouve que la base a été remplacée par un nouveau fichier (chargement atomique, preuve 24) |
| `SELECT … ORDER BY critère DESC, station LIMIT 10` | Un dernier critère unique (ici le nom) rend l'ordre des égalités stable |

### Remettre des colonnes en ordre : `awk`

| Commande | Rôle |
|---|---|
| `… -o plain \| awk 'NR==1 {print $3, $4; next} {print $2, $3}'` | `awk` traite le texte **ligne par ligne**, découpé en champs (`$1`, `$2`…) sur les espaces. `NR==1` : la première ligne (l'en-tête), dont on affiche les champs 3 et 4 ; `next` passe à la ligne suivante. Les autres lignes ont une colonne vide de moins (la date logique d'un run manuel), d'où les champs 2 et 3 |

### Vérifier qu'un fichier est identique d'un run à l'autre

| Commande | Rôle |
|---|---|
| `sha256sum data/services_gare_raw.json` | Calcule l'empreinte SHA-256 du fichier : identique avant et après un nouveau run = contenu identique, à l'octet près |
| `ls -l --time-style=+%T data/` | Liste avec l'heure de modification (`%T` = `HH:MM:SS`) : prouve que le fichier a bien été **réécrit** |
| `wc -c fichier` | Nombre d'octets du fichier |

## Secrets aléatoires

| Commande | Rôle |
|---|---|
| `openssl rand -hex 32` | Tire 32 octets au hasard et les affiche en 64 caractères hexadécimaux : une clé de 256 bits |
| `echo "AIRFLOW__API_AUTH__JWT_SECRET=$(openssl rand -hex 32)" >> .env` | Ajoute la clé au `.env` sans jamais l'afficher. Option présentée dans le rapport, **non appliquée** dans ce TP local |
| `python3 -c "import secrets; print(secrets.token_hex(32))"` | Même résultat avec la bibliothèque standard de Python |
| `python3 -c "import base64,os;print('FERNET_KEY='+base64.urlsafe_b64encode(os.urandom(32)).decode())" >> .env` | Génère une **clé Fernet** (appliqué le 16/12/2026) : `os.urandom(32)` tire 32 octets au hasard, `urlsafe_b64encode` les écrit en base64 « sûr pour les URL » (44 caractères, `-` et `_` au lieu de `+` et `/`), format exigé par Fernet. `>>` ajoute la ligne au `.env` sans l'afficher |
| `grep -c '^FERNET_KEY=' .env` | Vérifie la présence de la variable **sans afficher sa valeur** (`-c` compte les lignes ; `^` = début de ligne) |
| `docker compose up -d` | Recrée seulement les conteneurs dont la configuration a changé (ici, une variable d'environnement), puis vérifier `docker compose ps` : plus d'avertissement `FERNET_KEY` |

## Rapport LaTeX

| Commande | Rôle |
|---|---|
| `latexmk -pdf -interaction=nonstopmode -outdir=<dossier> rapport.tex` | Compile le rapport autant de fois que nécessaire (sommaire, références) sans s'arrêter sur une erreur |
| `grep -E "^! \|Overfull" <dossier>/rapport.log` | Repère les erreurs (`!`) et les débordements de texte |
| `pdftoppm -r 70 -png rapport.pdf page` | Convertit chaque page en image pour vérifier visuellement les schémas TikZ |
| `xpdf rapport.pdf &` | Ouvre le PDF (avec XLaunch démarré côté Windows) |
| `xpdf rapport.pdf 2>/dev/null &` | Même chose, sans les messages d'erreur. xpdf recharge le PDF quand il change : s'il le relit **pendant** une recompilation, il écrit dans le terminal qui l'a lancé « Syntax Error: Couldn't find trailer dictionary », « Embedded font file is not a stream »… Constaté le 17/12 : sans gravité, le PDF final est correct. Touche `r` pour recharger une fois la compilation finie |

## Rendu Word et preuves d'exécution

| Commande | Rôle |
|---|---|
| `.venv/bin/python scripts/generer_rendu.py` | Copie l'énoncé Word et insère sous chaque question sa réponse courte (`docs/rendu/reponses_courtes.md`). Affiche les questions encore sans réponse |
| `.venv/bin/python scripts/generer_rendu.py --pdf` | Idem, puis fait exporter le PDF par Word sous Windows (environ 12 s) |
| `scripts/capturer_preuve.sh <nom> '<commande>'` | Lance la commande et enregistre sa sortie réelle dans `docs/preuves/<nom>.txt`, avec la date et le code de sortie. Les guillemets simples passent la commande entière comme **un seul argument** |
| `.venv/bin/python scripts/rendre_preuves.py` | Dessine chaque preuve en image de terminal dans `docs/preuves/img/` |
| `wslpath -w <chemin>` / `wslpath -u 'C:\...'` | Traduit un chemin WSL en chemin Windows (`-w`), ou l'inverse (`-u`) |
| `explorer.exe "$(wslpath -w docs/rendu/TP_Airflow_Services_Attente_SNCF_Reponses.docx)"` | Ouvre un fichier WSL avec son application Windows par défaut (ici Word). `$( … )` exécute `wslpath` d'abord et met son résultat à la place ; les guillemets autour gardent le chemin en **un seul argument** même s'il contient des espaces. Forme générale : `explorer.exe "$(wslpath -w /chemin/linux/dossier/fichier.ext)"` |
| `explorer.exe .` | Ouvre le dossier courant dans l'explorateur Windows (`.` = dossier courant ; un chemin relatif simple est accepté sans `wslpath`) |
| `powershell.exe -NoProfile -Command "..."` | Lance PowerShell de Windows depuis WSL. `-NoProfile` ignore le profil de l'utilisateur : démarrage plus rapide et reproductible |
| `cd /mnt/c && tasklist.exe /FI "IMAGENAME eq WINWORD.EXE"` | Liste les processus Word ouverts sous Windows (`/FI` : filtre). Vérifie qu'aucun Word lancé par le script n'est resté ouvert |

### Faire une capture d'écran (terminal ou interface)

1. Lancer la commande dans le terminal WSL (fenêtre assez large pour
   éviter les retours à la ligne), ou afficher la page d'Airflow.
2. `Win + Maj + S` (Outil Capture d'écran de Windows), mode
   **rectangle** : l'image part dans le presse-papiers.
3. La **coller dans la conversation** avec Claude (`Ctrl + V`) : Claude
   l'enregistre dans `docs/captures/` sous le nom attendu par l'annexe E,
   la réduit si besoin et l'insère dans le rapport. Pas besoin de passer
   par la Galerie ni de renommer le fichier.

Pour l'enregistrer soi-même, le dossier du projet vu depuis Windows est
`\\wsl.localhost\Ubuntu\home\alaugier\projets\data_eng\tp_airflow_sncf\docs\captures`.
