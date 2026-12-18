# Réponses aux questions du TP Airflow SNCF

Chaque réponse s'appuie sur ce qui a réellement été observé pendant le TP
(sortie de commande, log, extrait de données). Les observations sont citées
en bloc de code sous la question concernée.

<!-- Les sections sont ajoutées au fil du TP, une par section de l'énoncé. -->

## Section 1 — Vérifier les prérequis

### Observations

```
$ docker --version
Docker version 29.5.3, build d1c06ef
$ docker compose version
Docker Compose version v5.1.4          # « compose » avec un espace : plugin v2+
```

Éditeur : VS Code (session WSL). Navigateur : le port 8080 est **déjà
occupé** par `datacore-airflow` (pile DATA CORE), point à trancher avant la
section 6.

Contrôles complémentaires sur le poste :

```
$ free -h
               total   used   free   shared  buff/cache   available
Mem:           7.6Gi   5.5Gi  88Mi   45Mi    2.2Gi        2.1Gi
$ docker stats --no-stream        # pile DATA CORE, 9 conteneurs
datacore-airflow   1.02GiB   …   (les 8 autres : ~0,6 Gio au total)
$ ss -ltn                          # ports utiles au compose officiel
0.0.0.0:8080  (datacore-airflow)   0.0.0.0:5432  (datacore-staging-db)
$ docker run --rm --entrypoint bash apache/airflow:3.3.2 -c 'python --version; airflow version; pip list'
Python 3.13.15
3.3.2
pandas 3.0.5 / pyarrow 25.0.1 / requests 2.34.2   # déjà présents dans l'image
```

### Q1. Pourquoi utilisons-nous Docker plutôt qu'une installation globale de toutes les dépendances Airflow sur le poste ?

1. **Airflow n'est pas un simple paquet, c'est un système de plusieurs
   services** (API/interface, scheduler, dag-processor, triggerer, worker,
   base de métadonnées PostgreSQL, Redis pour l'exécuteur Celery). Docker
   Compose les décrit et les démarre ensemble, de façon reproductible.
   Les installer et les configurer à la main sur le poste serait long et
   source d'erreurs.
2. **Un ensemble de dépendances figé et cohérent** : le fichier de
   contraintes officiel d'Airflow 3.3.2 épingle **689 paquets**. L'image
   les embarque déjà résolus et testés ensemble (par exemple pandas 3.0.5
   et pyarrow 25.0.1). Une installation globale par pip risquerait des
   conflits avec les autres projets Python du poste.
3. **Isolation entre projets, observée ici concrètement** : le poste
   exécute déjà DATA CORE avec **Airflow 3.1.8 sous Python 3.12.13**, alors
   que le TP impose **Airflow 3.3.2 sous Python 3.13.15**. Le Python du
   poste est en 3.12.3 et ne contient pas Airflow (`ModuleNotFoundError`).
   Deux versions d'Airflow et de Python ne peuvent pas cohabiter dans une
   installation globale, alors que deux piles de conteneurs le peuvent.
4. **Environnement identique sur tous les postes** (Windows, macOS,
   Linux) : même image, donc mêmes versions et mêmes chemins
   (`/opt/airflow/...`). C'est l'argument de l'énoncé, et le même que pour
   la CI et la production.
5. **Réversibilité** : `docker compose down` supprime l'environnement
   sans laisser de traces sur le système. Repartir de zéro ne coûte
   qu'un `airflow-init`.

Limite observée : cette isolation n'est pas gratuite en ressources. Il
reste 2,1 Gio de mémoire disponible avec DATA CORE active, alors que la
documentation officielle recommande au moins 4 Go pour le compose
complet. Les conteneurs isolent les dépendances, pas la mémoire ni les
ports (8080 et 5432 déjà pris).

## Section 2 — Créer le projet

Pas de question dans cette section. Le dossier du projet existait déjà
(`tp_airflow_sncf`, dépôt `tp-airflow-sncf`), donc seuls les
sous-dossiers ont été créés :

```
$ mkdir dags logs plugins config data
$ ls -la
drwxr-xr-x  2 alaugier alaugier 4096 Dec 15 10:56 config
drwxr-xr-x  2 alaugier alaugier 4096 Dec 15 10:56 dags
drwxr-xr-x  2 alaugier alaugier 4096 Dec 15 10:56 data
drwxr-xr-x  2 alaugier alaugier 4096 Dec 15 10:56 logs
drwxr-xr-x  2 alaugier alaugier 4096 Dec 15 10:56 plugins
```

Les dossiers appartiennent à l'utilisateur du poste. Avec
`AIRFLOW_UID=$(id -u)` (section 4), les conteneurs écriront sous la même
identité, ce qui évite les erreurs de permission sur `logs/` déjà
rencontrées sur un autre projet. `dags/`, `plugins/`, `config/` et
`data/` contiennent un `.gitkeep` pour exister dans un clone du dépôt ;
`logs/` n'est pas versionné.

## Section 3 — Télécharger le fichier Docker Compose officiel

Pas de question dans cette section.

### Écart avec l'énoncé : compose 3.3.2 plutôt que `stable`

La commande de l'énoncé télécharge le compose de la version **stable**
d'Airflow. Au 15/12/2026, ce n'est plus la 3.3.2 :

```
$ curl -LfO 'https://airflow.apache.org/docs/apache-airflow/stable/docker-compose.yaml'
$ grep -n "apache/airflow:" docker-compose.yaml
52:  image: ${AIRFLOW_IMAGE_NAME:-apache/airflow:3.4.1}
```

Comparaison avec le compose publié pour la 3.3.2
(`.../apache-airflow/3.3.2/docker-compose.yaml`) :

```
$ diff stable.yaml 3.3.2.yaml
52c52  image: ${AIRFLOW_IMAGE_NAME:-apache/airflow:3.4.1}  →  apache/airflow:3.3.2
60,61c60,61
<     AIRFLOW__DATABASE__SQL_ALCHEMY_CONN: postgresql+psycopg://...    (pilote psycopg 3)
>     AIRFLOW__DATABASE__SQL_ALCHEMY_CONN: postgresql+psycopg2://...   (pilote psycopg2)
```

L'image 3.3.2 contient les deux pilotes (`psycopg 3.3.5` et
`psycopg2-binary 2.9.13`), donc le compose `stable` aurait probablement
fonctionné avec `AIRFLOW_IMAGE_NAME=apache/airflow:3.3.2`. Le fichier
retenu est pourtant **celui de la 3.3.2**, téléchargé tel quel avec la
même commande (`curl -LfO`, URL versionnée) :

- c'est le compose que l'équipe Airflow a écrit et testé avec l'image
  imposée ;
- l'URL `stable` change à chaque version : deux personnes qui suivent le
  TP à un mois d'écart n'obtiendraient pas le même fichier ;
- sa valeur par défaut `apache/airflow:3.3.2` reste correcte même si
  `AIRFLOW_IMAGE_NAME` venait à manquer dans le `.env`.

```
$ sha256sum docker-compose.yaml
99da85d87016d1cba0205d3408eac23b9e0098d1f350c3f49356d3f2f147c18a   (337 lignes)
```

### Ce que contient le fichier (observé)

```
$ docker compose config --services       # services démarrés par défaut
postgres redis airflow-init airflow-dag-processor airflow-scheduler
airflow-triggerer airflow-apiserver airflow-worker
# + airflow-cli (profil debug) et flower (profil flower), non démarrés par défaut
```

| Réglage observé | Conséquence pour le TP |
|---|---|
| `AIRFLOW__CORE__EXECUTOR: CeleryExecutor` | Les tâches passent par Redis vers un worker séparé : il y a 8 conteneurs, ce qui pèse sur la mémoire |
| `AUTH_MANAGER: ...FabAuthManager` + `_AIRFLOW_WWW_USER_USERNAME/PASSWORD` par défaut `airflow` | Les identifiants `airflow/airflow` de la section 7 viennent d'ici. Avec FAB, ces variables ont bien un effet, ce qui n'était pas le cas avec le Simple auth manager de DATA CORE. À vérifier par une vraie connexion |
| `DAGS_ARE_PAUSED_AT_CREATION: 'true'` | Un nouveau DAG apparaît **en pause**, et il faudra l'activer |
| `LOAD_EXAMPLES: 'true'` | Les DAG d'exemple sont chargés, ce dont la section 8 a besoin |
| Ports publiés : `8080:8080` (apiserver) et `5555:5555` (flower, profil non actif) | **Seul conflit : le port 8080** de `datacore-airflow`. PostgreSQL n'est pas publié (pas de conflit sur 5432), Redis est seulement `expose` |
| Volumes `./dags ./logs ./config ./plugins` | Ce sont les dossiers créés en section 2. `data` est absent et sera ajouté en section 5 |
| `user: "${AIRFLOW_UID:-50000}:0"` | Sans `.env`, les conteneurs tournent avec l'UID 50000 (avertissement `AIRFLOW_UID is not set` observé). Réglé en section 4 |
| `AIRFLOW__CORE__FERNET_KEY: ${FERNET_KEY}` | Variable vide (avertissement observé) : les mots de passe des connexions Airflow ne seraient pas chiffrés dans la base. C'est sans effet ici, car le TP n'utilise aucune connexion avec secret. À noter pour la production (Q35) |

### Contrôle des ressources par `airflow-init` : une limite observée

`airflow-init` vérifie la mémoire avant d'initialiser :

```bash
mem_available=$(($(getconf _PHYS_PAGES) * $(getconf PAGE_SIZE) / one_meg))
if (( mem_available < 4000 )) ; then  echo "WARNING!!!: Not enough memory ..."
```

Sur le poste :

```
_PHYS_PAGES × PAGE_SIZE = 7767 Mo      ← ce que mesure le contrôle (mémoire physique totale)
MemAvailable:  2426152 kB  (≈ 2,3 Gio) ← ce qui est réellement libre, DATA CORE active
```

Malgré son nom, `mem_available` mesure la mémoire **totale** et non la
mémoire **disponible**. Le contrôle passera donc (7767 > 4000) alors
qu'il ne reste qu'environ 2,3 Gio de libre. Ne pas voir d'avertissement
ne garantit pas que la mémoire suffit : il faudra la mesurer pour de vrai
au démarrage (section 6).

## Section 4 — Préparer le fichier environnement

Pas de question dans cette section.

### Création et prise en compte

```
$ echo -e "AIRFLOW_UID=$(id -u)" > .env     # puis ajout des deux autres lignes
$ cat .env
AIRFLOW_UID=1000
AIRFLOW_IMAGE_NAME=apache/airflow:3.3.2
_PIP_ADDITIONAL_REQUIREMENTS=pandas requests pyarrow
$ git check-ignore -v .env
.gitignore:8:.env	.env                      # non versionné
```

Ce que Docker Compose en déduit (`docker compose config`) :

```
      6     image: apache/airflow:3.3.2
      5     user: "1000:0"        ← services Airflow : UID du poste, groupe root
      1     user: "0:0"           ← airflow-init : root, pour pouvoir faire les chown
```

L'avertissement `The "AIRFLOW_UID" variable is not set` de la section 3
a disparu. `FERNET_KEY` reste vide, comme prévu.

Un modèle versionné, [.env.example](../.env.example), documente les
trois variables sans valeur propre au poste.

### Effet mesuré de `_PIP_ADDITIONAL_REQUIREMENTS`

Mesure sur un conteneur isolé de l'image, avec et sans la variable :

```
_PIP_ADDITIONAL_REQUIREMENTS=''                          → 1,54 s
_PIP_ADDITIONAL_REQUIREMENTS='pandas requests pyarrow'   → 3,13 s
  !!!!!  Installing additional requirements: 'pandas requests pyarrow' !!!!!
  WARNING: This is a development/test feature only. NEVER use it in production!
  Requirement already satisfied: pandas ... (3.0.5)
  Requirement already satisfied: requests ... (2.34.2)
  Requirement already satisfied: pyarrow ... (25.0.1)
versions après installation : pandas 3.0.5, pyarrow 25.0.1, requests 2.34.2 (inchangées)
```

Conclusion : avec cette image, la variable est **redondante**. Elle ne
change aucune version et coûte environ **1,6 s à chaque démarrage** de
chacun des 6 conteneurs Airflow (pip vérifie à chaque fois des paquets
déjà présents). Elle a été gardée comme le demande l'énoncé, mais deux
risques sont à retenir pour un projet durable (Q35) :

- elle installe **sans fichier de contraintes**. Un paquet absent de
  l'image pourrait mettre à jour des dépendances d'Airflow en dehors des
  versions testées ;
- elle dépend du réseau à chaque démarrage : un PyPI injoignable
  empêche les conteneurs de démarrer.

L'image le signale elle-même (`NEVER use it in production`) et renvoie
vers la construction d'une image personnalisée (`FROM
apache/airflow:3.3.2` + `pip install`), ce que l'énoncé recommande pour
un projet durable.

## Section 5 — Monter le dossier de données

Ligne ajoutée à la liste `volumes` de la section commune
`x-airflow-common` du `docker-compose.yaml`. C'est la seule modification
du fichier officiel :

```diff
     - ${AIRFLOW_PROJ_DIR:-.}/plugins:/opt/airflow/plugins
+    - ${AIRFLOW_PROJ_DIR:-.}/data:/opt/airflow/data
```

Grâce à l'ancre YAML, les **8 services Airflow** en héritent. C'est
vérifié avec `docker compose --profile '*' config` :

```
airflow-apiserver / -cli / -dag-processor / -init / -scheduler / -triggerer / -worker / flower
    <racine du projet>/data -> /opt/airflow/data
postgres, redis   -   (non concernés)
```

### Expérience : un fichier dans le volume, un fichier hors volume

Deux conteneurs jetables (`docker compose run --rm`, détruits à la fin
de la commande), sans démarrer la pile :

```
== conteneur 1
uid=1000 gid=0(root)
-rw-r--r-- 1 1000 root 22 /opt/airflow/data/demo_volume.txt   ← dans le volume
-rw-r--r-- 1 1000 root 19 /opt/airflow/hors_volume.txt        ← hors volume
hostname : ccd4347dd464

== sur le poste, conteneur 1 supprimé
-rw-r--r-- 1 alaugier root 22 data/demo_volume.txt  →  "écrit dans le volume"

== conteneur 2 (neuf)
hostname : de04a3fe940a
-rw-r--r-- 1 1000 root 22 /opt/airflow/data/demo_volume.txt
ls: cannot access '/opt/airflow/hors_volume.txt': No such file or directory
```

### Q2. Quel est l'intérêt de monter le dossier data du poste dans les conteneurs Airflow ? Que se passerait-il si les fichiers restaient uniquement dans un conteneur supprimé ?

**Intérêt du montage** :

1. **Persistance** : les fichiers écrits par les tâches (JSON brut,
   Parquet, base SQLite) survivent à l'arrêt, à la suppression ou à la
   recréation des conteneurs. Dans l'expérience, `demo_volume.txt` est
   resté sur le poste après la suppression du conteneur 1, et un
   conteneur neuf le retrouve.
2. **Partage entre conteneurs** : avec le CeleryExecutor, les tâches
   tournent dans `airflow-worker`, mais le même dossier est vu par tous
   les services. Un fichier écrit par une tâche est lisible par la
   tâche suivante, même si elle était exécutée par un autre worker du
   même poste.
3. **Accès direct depuis le poste** : la base
   `data/sncf_services_gare.db` (livrable n°2) s'ouvre avec un outil
   SQLite ou Python sur le poste, sans `docker cp`. Le fichier
   appartient à l'utilisateur du poste (`alaugier`) grâce à
   `AIRFLOW_UID=1000`. Sans ce réglage, il appartiendrait à l'UID 50000.
4. **Versionnement possible** : la base finale peut être ajoutée au
   dépôt Git comme livrable.

**Sans montage** : les fichiers vivraient seulement dans la couche
inscriptible du conteneur. Ils **disparaîtraient à sa suppression**
(`docker compose down`, mise à jour d'image, `--rm`), comme
`hors_volume.txt` dans l'expérience, alors que le conteneur neuf
démarre de l'image vierge. Concrètement :

- la base SQLite livrable serait perdue au premier `down` ;
- chaque conteneur ayant son propre système de fichiers, un fichier
  écrit par une tâche dans le worker ne serait pas visible ailleurs, par
  exemple par une commande lancée dans le scheduler (`docker compose exec
  airflow-scheduler ...`) ;
- on ne pourrait pas examiner les résultats depuis le poste.

À distinguer : le **volume nommé** `postgres-db-volume`, qui contient
les métadonnées d'Airflow, persiste lui aussi, mais il est géré par
Docker et n'est pas visible comme dossier du projet. Il est supprimé par
`docker compose down -v`, alors qu'un dossier monté comme `data/` ne
l'est jamais par Docker.

Observation annexe : le conteneur date le fichier à 11:09, le poste à
12:09. Le conteneur est en **UTC**, le poste en heure de Paris (UTC+1).
C'est à garder en tête pour `snapshot_date` (section 16) et pour la
planification à 7 h, heure de Paris (section 23).

## Section 6 — Initialiser puis démarrer Airflow

### Libération de la mémoire (pile DATA CORE)

Avec l'accord de l'apprenant, les 9 conteneurs DATA CORE ont été
**arrêtés, pas supprimés** (`docker stop`). Leur politique
`restart=unless-stopped` les laisse arrêtés même après un redémarrage de
Docker. Pour les relancer : `docker start <noms>`.

```
                                 used    available
avant l'arrêt de DATA CORE     5309 Mo    2458 Mo     (DATA CORE : 1556 Mio, 9 conteneurs)
après l'arrêt                  3994 Mo    3773 Mo     (+1315 Mo ; port 8080 libéré)
pile Airflow démarrée          5537 Mo    2230 Mo
```

### `docker compose up airflow-init`

Terminé avec le code 0 en 37 s (dont le téléchargement de
`redis:7.2-bookworm`). Extraits des 568 lignes de log, qui montrent les
actions décrites dans [docs/script/docker_compose.md](script/docker_compose.md) :

```
[info] Performing upgrade to the metadata database  url=postgresql+psycopg2://airflow:***@postgres/airflow
[info] Creating Airflow database tables from the ORM
[info] Airflow database tables created
[info] Database migration done!                        ← 1. schéma de la base de métadonnées
[info] Inserted Role: Admin
[info] Added user airflow
User "airflow" created with role "Admin"               ← 2. compte de l'interface
3.3.2                                                  ← airflow version
-rw------- 1 root root 176300 airflow.cfg              ← 4. config générée… par root
Change ownership of files in /opt/airflow to 1000:0
Change ownership of files in shared volumes to 1000:0   ← 3. chown
-rw------- 1 1000 root 176300 airflow.cfg              …puis rendue à l'UID du poste
airflow-init-1 exited with code 0
```

Aucune ligne `WARNING!!!: Not enough memory`, comme prévu en section 3 :
le contrôle mesure la mémoire totale (7767 Mo), pas la mémoire
disponible (3773 Mo à ce moment-là).

### `docker compose up -d` puis `docker compose ps`

Tous les services sont `healthy` en 78 s :

```
SERVICE                 STATUS                    PORTS
airflow-apiserver       Up 59 seconds (healthy)   0.0.0.0:8080->8080/tcp
airflow-dag-processor   Up 59 seconds (healthy)   8080/tcp
airflow-scheduler       Up 59 seconds (healthy)   8080/tcp
airflow-triggerer       Up 59 seconds (healthy)   8080/tcp
airflow-worker          Up 32 seconds (healthy)   8080/tcp
postgres                Up 2 minutes (healthy)    5432/tcp      ← non publié sur le poste
redis                   Up 2 minutes (healthy)    6379/tcp      ← non publié sur le poste
```

Contrôles complémentaires :

```
$ curl -s http://localhost:8080/api/v2/monitor/health
metadatabase, scheduler, triggerer, dag_processor : "status": "healthy"

$ docker stats --no-stream            # ≈ 1,95 Gio pour la pile
airflow-worker 694 Mio · dag-processor 396 · apiserver 271 · scheduler 270
triggerer 255 · postgres 91 · redis 17

$ docker compose logs ... | grep -ciE "PermissionError|Permission denied|Traceback|\[error"
0
$ airflow dags list -o json      → 116 DAG d'exemple, 116 en pause
$ airflow dags list-import-errors → No data found
$ ls -la logs/                    → dag_processor/ appartient à alaugier (UID 1000)
```

Le `_PIP_ADDITIONAL_REQUIREMENTS` s'exécute bien au démarrage de chaque
service (`Installing additional requirements: 'pandas requests pyarrow'`
dans les logs du scheduler), avec l'effet mesuré en section 4.

**Observation : `up -d` relance `airflow-init`.** Le service fait partie
du compose, donc `docker compose up -d` l'exécute une seconde fois avant
les autres services :

```
$ docker compose logs airflow-init | grep -c "Database migration done"
2
airflow already exists in the db                       ← 2e passage : rien à créer
```

Le second passage ne casse rien : la migration constate que le schéma
est à jour, et la création du compte détecte qu'il existe déjà.
`airflow-init` est donc **idempotent**, ce qui est indispensable puisqu'il
s'exécute à chaque `up`.

### Q3. Pourquoi faut-il exécuter airflow-init avant de lancer l'ensemble des services ?

Parce que les autres services supposent que tout ce qu'il prépare
**existe déjà**. Au premier lancement, rien n'existe, et les logs
montrent ce qu'il crée :

1. **Le schéma de la base de métadonnées** (`Creating Airflow database
   tables from the ORM` … `Database migration done!`). Le scheduler,
   l'apiserver et le dag-processor lisent et écrivent dans ces tables
   (DAG, DAG Runs, task instances, XCom) dès leur démarrage. Sans elles,
   ils échoueraient sur des tables absentes.
2. **Le compte `airflow` avec le rôle Admin** (`User "airflow" created
   with role "Admin"`). Sans lui, impossible de se connecter à
   l'interface (section 7).
3. **Les bons propriétaires des dossiers montés** (`Change ownership …
   to 1000:0`). `airflow.cfg` a été créé par root puis rendu à l'UID
   1000. Sans cela, les services, qui tournent sous l'UID 1000 et non
   en root, ne pourraient pas écrire dans `logs/`. C'est précisément la
   panne « aucun DAG dans l'interface » rencontrée sur un autre projet.
4. **La configuration** `config/airflow.cfg`.

Pourquoi un service **séparé et exécuté avant** les autres, plutôt que
de laisser chaque service s'initialiser :

- **Éviter les accès concurrents** : six services qui migreraient la
  même base en même temps se gêneraient. Une seule migration, faite par
  un seul conteneur, est sûre.
- **Garantir l'ordre** : le compose l'impose par
  `depends_on: airflow-init: condition: service_completed_successfully`.
  Les autres services ne démarrent que si l'init s'est terminé avec le
  code 0. Horodatages réels (`docker inspect … .State.StartedAt`) :

  ```
  11:24:15.43  redis, postgres
  11:24:59.56  airflow-init        (démarre quand postgres et redis sont healthy)
  11:25:17.16  airflow-init        FIN, code 0
  11:25:17.35  dag-processor, apiserver, scheduler, triggerer   (0,2 s plus tard)
  11:25:44.07  airflow-worker      (attend en plus que l'apiserver soit healthy)
  ```
- **Séparer les responsabilités** : l'init tourne en root (`user:
  "0:0"`) pour pouvoir faire les `chown`, alors que les services
  tournent avec des droits limités (`1000:0`). Donner les droits root à
  tous les services pour une action ponctuelle serait un risque inutile.

L'énoncé fait lancer `airflow-init` **seul d'abord**
(`docker compose up airflow-init`). On peut ainsi lire ses logs et
vérifier qu'il s'est bien terminé avant de démarrer le reste. C'est
important parce que la migration est appelée avec `|| true` dans
l'entrypoint : le code de sortie ne suffit pas, il faut lire
`Database migration done!`. Comme l'init est idempotent, le relancer à
chaque `up -d` (observé : 2 passages) ne pose pas de problème.

## Section 7 — Se connecter

Pas de question dans cette section. La connexion avec `airflow` /
`airflow`, le compte créé par `airflow-init` en section 6, a été vérifiée
de trois façons.

### 1. Le compte existe, avec le rôle Admin

```
$ docker compose exec airflow-scheduler airflow users list
id | username | email                    | first_name | last_name | roles
===+==========+==========================+============+===========+======
1  | airflow  | airflowadmin@example.com | Airflow    | Admin     | Admin
```

Ce compte vient du gestionnaire d'authentification FAB
(`FabAuthManager`), celui que configure le compose officiel. Le
gestionnaire par défaut d'Airflow 3, `SimpleAuthManager`, fonctionne
autrement : il génère un mot de passe au démarrage (constaté sur DATA
CORE, note `airflow3-simple-auth-manager-identifiants` de
memoire-projets). Les identifiants `airflow`/`airflow` de l'énoncé
supposent donc FAB.

### 2. La page de connexion répond

```
$ curl -s -o /dev/null -w "%{http_code}\n" http://localhost:8080/auth/login/
200
```

Le formulaire contient les champs `username`, `password` et un champ
caché `csrf_token`. Ce jeton anti-CSRF empêche un autre site de
soumettre le formulaire à la place de l'utilisateur.

### 3. Les identifiants sont acceptés, et eux seuls

L'interface d'Airflow 3 est une application web qui appelle l'API REST.
Se connecter revient à obtenir un **jeton d'accès** (JWT) :

```
$ curl -s -X POST http://localhost:8080/auth/token \
    -H 'Content-Type: application/json' \
    -d '{"username":"airflow","password":"airflow"}'
{"access_token":"<jeton tronqué>"}          # HTTP 201
$ ... -d '{"username":"airflow","password":"faux"}'
{"detail":"Invalid credentials"}           # HTTP 401
```

| Appel de `GET /api/v2/dags` | Réponse |
|---|---|
| sans jeton | HTTP 401 (refusé) |
| avec `Authorization: Bearer <jeton>` | `total_entries = 116` : les DAG d'exemple |

Le jeton décodé contient les champs `aud`, `exp`, `iat`, `iss`, `jti`,
`nbf` et `sub`. Il est valable **24 heures** (`exp − iat`). Ensuite il
faut se reconnecter.

**Limite connue :** `airflow`/`airflow` est un identifiant public, écrit
dans la documentation officielle, et l'interface est servie en HTTP sans
TLS. Cela convient à un poste de développement local, jamais à un
serveur exposé. Il faudrait au minimum changer le mot de passe via
`_AIRFLOW_WWW_USER_PASSWORD` dans le `.env`, et passer en HTTPS.

### 4. Dans le navigateur

L'apprenant s'est connecté à http://localhost:8080 avec `airflow` /
`airflow`. La page d'accueil (« Bienvenue ») affiche les 4 composants en
bonne santé et 0 exécution : captures
[s07_connexion.png](captures/s07_connexion.png) et
[s07_accueil.png](captures/s07_accueil.png).

Le navigateur n'a **pas** réutilisé le jeton obtenu plus haut avec
`curl` : ce jeton n'existait que dans une variable du terminal. En
validant le formulaire, le navigateur obtient **son propre** JWT. Cela a
été vérifié en rejouant le formulaire avec `curl` et un fichier de
cookies :

```
POST /auth/login/  (username, password, csrf_token)
→ HTTP 302 Found, location: http://localhost:8080/
→ set-cookie: _token=<JWT>; HttpOnly; Path=/
→ set-cookie: session=<…>; Expires=Thu, 14 Jan 2027 …; HttpOnly; SameSite=Lax
```

| Jeton présenté à `GET /api/v2/dags` | Réponse |
|---|---|
| cookie `_token` seul, comme le navigateur | 200 |
| le même JWT dans `Authorization: Bearer` | 200 |
| ce JWT avec `sub` modifié (1 → 2), signature d'origine | **403** `Invalid JWT token` |
| JWT **forgé** et signé avec le secret par défaut du compose | **200** |

Le JWT du navigateur est signé en **HS512** (HMAC-SHA512). Son `sub`
vaut `1`, l'identifiant du compte `airflow`. Il expire au bout de
24 h (`jwt_expiration_time = 86400`). Il est rangé dans un cookie
`HttpOnly`, que le JavaScript de la page ne peut pas lire. Le mécanisme
est détaillé en annexe du rapport LaTeX.

**Constat de sécurité.** Le compose officiel fixe
`AIRFLOW__API_AUTH__JWT_SECRET: ${AIRFLOW__API_AUTH__JWT_SECRET:-airflow_jwt_secret}`.
Sans variable dans le `.env`, la clé de signature est donc une valeur
**publique**. Les empreintes SHA-256 de la clé, relevées dans
l'apiserver, le scheduler et le worker, sont identiques à celle de
`airflow_jwt_secret` (`f9e070716762…`). Avec cette valeur, un jeton
administrateur a été fabriqué **sans mot de passe** et accepté (200).
C'est acceptable sur un poste local non exposé, jamais ailleurs. Il
faudrait définir dans le `.env` une valeur aléatoire, par exemple
`AIRFLOW__API_AUTH__JWT_SECRET=$(python3 -c "import secrets; print(secrets.token_hex(32))")`.

## Section 8 — Explorer les vues principales

### Mise en situation

Le DAG d'exemple retenu est `example_bash_operator`. Il compte 9 tâches,
dont une volontairement sautée, ce qui donne plusieurs couleurs dans les
vues. Il était **en pause**, comme les 116 DAG d'exemple. Il a été
réactivé, puis déclenché deux fois à la main :

```
$ docker compose exec airflow-scheduler airflow dags unpause example_bash_operator
$ docker compose exec airflow-scheduler airflow dags trigger example_bash_operator   # ×2
$ docker compose exec airflow-scheduler airflow dags list-runs example_bash_operator
run_id                                    | state   | logical_date
scheduled__2026-12-15T00:00:00+00:00      | success | 2026-12-15T00:00:00+00:00
manual__2026-12-15T13:10:05.198126+00:00  | success | (vide)
manual__2026-12-15T13:10:11.877430+00:00  | success | (vide)
```

Trois DAG Runs pour deux déclenchements : la **réactivation** a créé à
elle seule le run `scheduled__…` de la dernière échéance (planning
`0 0 * * *`, `catchup=False` : un seul intervalle rattrapé, pas tous ceux
depuis le `start_date` de 2021). Autre constat propre à Airflow 3 : ces
deux runs manuels, lancés en **ligne de commande**, n'ont **pas de date
logique** (`logical_date` vide). Seul le run planifié en a une. Un run
déclenché depuis l'**interface**, lui, en reçoit une : voir section 10.

### Les vues, et ce qu'elles montrent sur ce DAG

| Élément | Où le trouver | Observé (vérifié par l'API REST) |
|---|---|---|
| Liste des DAGs | Menu **Dags** de la barre latérale | Interrupteur actif/pause sur chaque ligne ; `example_bash_operator` est passé de `is_paused=True` à actif |
| Grid View | Page du DAG, vue grille | 3 colonnes (une par DAG Run) × 9 lignes (une par tâche) : 21 cases vertes `success`, 6 roses `skipped` |
| Graph View | Page du DAG, vue graphe | `runme_0/1/2 → run_after_loop → run_this_last` ; `also_run_this`, `this_will_skip` et `describe_dag_folder → show_dag_folder_stats` convergent aussi vers `run_this_last` |
| Task Instance | Clic sur une case de la grille, onglet des logs | Log de `runme_0` : `Running command: ['/usr/bin/bash', '-c', 'echo "example_bash_operator__runme_0__manual__…"']` |
| Code | Onglet **Code** de la page du DAG | 116 lignes, servies par `GET /api/v2/dagSources/example_bash_operator` : `with DAG(...)`, `schedule="0 0 * * *"`, `catchup=False`, opérateurs `>>` |
| Trigger | Bouton de déclenchement en haut à droite de la page du DAG | Équivalent en ligne de commande : `airflow dags trigger` |

Captures prises par l'apprenant, qui confirment ces observations dans l'interface (libellés français) :
[runs](captures/s08_runs.png), [grille et aperçu](captures/s08_grille_apercu.png),
[graphe](captures/s08_graphe.png), [détails](captures/s08_details.png). Le code du DAG est expliqué
dans [docs/script/example_bash_operator.md](script/example_bash_operator.md).

La couleur rose (`skipped`) s'explique par le code et les logs :

- `this_will_skip` lance `echo "hello world"; exit 99;`. Le `BashOperator`
  interprète le code de sortie 99 comme « sauter la tâche » : le log
  indique `Skipping task.` puis `Task instance was skipped`. La tâche a
  bien été exécutée (`try_number=1`).
- `run_this_last` n'a **jamais été exécutée** (`try_number=0`, aucun
  fichier de log). Sa règle `trigger_rule=all_success` exige que toutes
  les tâches en amont réussissent. Or l'une d'elles est sautée, donc
  elle est sautée à son tour.

Côté disque, les logs suivent l'arborescence
`logs/dag_id=…/run_id=…/task_id=…/attempt=1.log`. On compte **24**
fichiers, soit 27 task instances moins les 3 `run_this_last` jamais
lancées.

### Q4 — DAG, DAG Run, Task, Task Instance

| Notion | Définition | Ici | Nombre |
|---|---|---|---|
| **DAG** | La *définition* du workflow : un fichier Python qui déclare des tâches et leurs dépendances, plus un planning | `example_bash_operator` | 1 |
| **DAG Run** | *Une exécution* du DAG, identifiée par un `run_id`, avec son propre état. Elle est créée par le planning (`scheduled__…`) ou à la main (`manual__…`) | les 3 runs ci-dessus | 3 |
| **Task** | Une *étape* déclarée dans le DAG, sans notion d'exécution | `runme_0`, `this_will_skip`… | 9 |
| **Task Instance** | Une tâche *dans un DAG Run donné* : c'est elle qui a un état, une durée, des tentatives et des logs | `runme_0` du run `manual__…13:10:11` : `success`, 1,24 s | 27 = 3 × 9 |

La relation est celle d'un modèle à ses occurrences. Le DAG et la Task
sont du **code**. Le DAG Run et la Task Instance sont des **lignes de la
base de métadonnées**, créées à chaque exécution. Une Task Instance peut
compter plusieurs tentatives (`try_number`), donc plusieurs fichiers de
log : ce sera visible avec les retries de la section 24.

### Q5 — Quelle vue pour quoi ?

- **Dépendances : la Graph View.** Elle dessine les tâches et les
  flèches. On y lit d'un coup d'œil que `run_this_last` attend six
  branches et que `runme_0/1/2` s'exécutent en parallèle. Dans la grille,
  ces dépendances sont implicites.
- **Historique : la Grid View.** Chaque colonne est un DAG Run et chaque
  ligne une tâche. On compare les exécutions côte à côte, on repère une
  tâche qui échoue régulièrement ou dont l'état change, et on ouvre ses
  logs d'un clic. La Graph View ne montre qu'un run à la fois.

## Section 9 — Vérifier le dossier observé par Airflow

```
$ docker compose exec airflow-scheduler airflow config get-value core dags_folder
/opt/airflow/dags
```

Le résultat attendu est bien obtenu. Le compose monte le même dossier du
poste dans les **6** services Airflow (`docker compose config`) :

```
airflow-apiserver, airflow-dag-processor, airflow-init, airflow-scheduler,
airflow-triggerer, airflow-worker :
  /home/alaugier/projets/data_eng/tp_airflow_sncf/dags -> /opt/airflow/dags
```

### Constat : le montage était cassé, sans aucun message d'erreur

Pourtant, le conteneur ne voyait **pas** le contenu de `dags/` :

```
$ ls -la dags/                                               # poste
.gitkeep
$ docker compose exec airflow-scheduler ls -la /opt/airflow/dags   # conteneur
total 0
$ stat -c %i dags                                            # poste
633404
$ docker compose exec airflow-scheduler stat -c %i /opt/airflow/dags
633403
```

Un numéro d'**inode** identifie un dossier sur le disque. Ici, les deux
numéros diffèrent : le conteneur voyait un autre dossier que le poste.
Même constat pour `data/` et `plugins/`. `logs/` et `config/`, eux,
étaient corrects.

**Cause**, retrouvée dans `git reflog` : à 13:49:06, le passage sur
l'ancienne branche `dev` pour la release a supprimé `dags/`, `data/` et
`plugins/`. Ces dossiers ne contenaient qu'un `.gitkeep`, que cette
branche ne connaissait pas encore. Le `git pull` qui a suivi les a
recréés une seconde plus tard, avec de **nouveaux inodes**. Or un volume
lié est accroché au dossier au **démarrage** du conteneur, pas à son
chemin : les conteneurs sont restés attachés aux anciens dossiers,
supprimés et vides.

Le DAG d'exemple en gardait la trace : la tâche `describe_dag_folder` du
run de 13:10:11 UTC avait compté `file_count = 0` dans
`/opt/airflow/dags`. Ce chiffre était normal à ce moment-là, puisque
`dags/` ne contenait aucun fichier Python. Mais un DAG écrit après 13:49
**n'aurait jamais été vu** par Airflow, et sans aucune erreur d'import
pour le signaler.

**Correction et vérification** :

```
$ echo test > dags/_sonde.txt
$ docker compose exec airflow-scheduler ls /opt/airflow/dags     # rien
$ docker compose restart                                         # 7 services healthy en 33 s
$ docker compose exec airflow-scheduler ls /opt/airflow/dags
_sonde.txt
dags     poste=633404 conteneur=633404
data     poste=633412 conteneur=633412
plugins  poste=633723 conteneur=633723
```

**Leçon :** ne pas changer de branche Git pendant que la pile tourne,
quand ce changement supprime ou recrée un dossier monté. Si c'est arrivé,
`docker compose restart` suffit à rattacher les montages. Le test
`stat -c %i` sur le poste et dans le conteneur permet de le vérifier.

Avec ce montage, un fichier enregistré dans `dags/` sur le poste est vu
immédiatement par tous les services Airflow. Le DAG processor
**re-liste** le dossier toutes les 300 s (`refresh_interval`) pour
découvrir les **nouveaux** fichiers. Il ré-analyse les fichiers déjà
connus au plus toutes les 30 s (`min_file_process_interval`). Un nouveau
DAG peut donc mettre jusqu'à 5 minutes à apparaître : ce délai sera
mesuré en section 10.

## Section 10 — Créer un premier DAG minimal

Fichier : [dags/00_prise_en_main.py](../dags/00_prise_en_main.py),
expliqué dans [docs/script/00_prise_en_main.md](script/00_prise_en_main.md).
Les zones TODO sont complétées ainsi :

| TODO | Choix |
|---|---|
| afficher un message dans les logs | `logger.info("Bonjour depuis Airflow : …")`. Un logger plutôt que `print` : le message porte un niveau (`info`) dans le log structuré |
| afficher le nom du jeu de données | `logger.info("Jeu de données du TP : %s …", DATASET_ID)`, avec la constante `DATASET_ID = "service-d-attente-en-gare-api"` |
| créer les deux tâches et leur ordre | `dire_bonjour() >> afficher_contexte()` |

Avant le push, les vérifications de la CI ont été lancées dans le
`.venv` local : `ruff check` et `ruff format --check` OK, `mypy dags/`
sans erreur, `pytest` : 1 test réussi (le DAG s'importe).

### Apparition dans l'interface

| Étape | Heure (UTC) |
|---|---|
| Fichier enregistré dans `dags/` | 14:22:35 |
| Premier passage du DAG processor (`Filling up the DagBag from /opt/airflow/dags/00_prise_en_main.py`) | 14:23:38 |
| DAG visible dans `airflow dags list` | 14:23:49 |

Le DAG est apparu au bout de **74 s**, sans erreur d'import
(`list-import-errors` : *No data found*). Ce délai dépend du moment où
le DAG processor re-liste le dossier, au plus toutes les 300 s. Le DAG
est arrivé **en pause** (`DAGS_ARE_PAUSED_AT_CREATION`), dans le bundle
`dags-folder`, avec l'étiquette `formation`.

### Exécution

```
$ airflow dags unpause 00_prise_en_main      # 15 s plus tard : 0 run créé
$ airflow dags trigger 00_prise_en_main
$ airflow dags list-runs 00_prise_en_main
manual__2026-12-15T14:24:25.348030+00:00 | success
```

| Tâche | État | Début | Fin | Exécutée sur |
|---|---|---|---|---|
| `dire_bonjour` | success | 14:24:27.892 | 14:24:34.154 | `5dfb3ee1bafd` |
| `afficher_contexte` | success | 14:24:34.252 | 14:24:34.322 | `5dfb3ee1bafd` |

`afficher_contexte` démarre 0,1 s après la fin de `dire_bonjour`,
conformément à la dépendance (`dire_bonjour -> ['afficher_contexte']`
d'après l'API). `5dfb3ee1bafd` est le nom d'hôte du conteneur
`airflow-worker`. Extraits des logs :

```
dire_bonjour      | Bonjour depuis Airflow : premier DAG TaskFlow du TP SNCF.
dire_bonjour      | Done. Returned value was: None
afficher_contexte | Jeu de données du TP : service-d-attente-en-gare-api (SNCF Open Data)
afficher_contexte | Done. Returned value was: None
```

Le logger s'appelle `unusual_prefix_e42c2d…_00_prise_en_main`. Airflow
importe chaque fichier de DAG sous un nom de module unique, préfixé
d'une empreinte : `__name__` vaut donc ce nom, et non
`00_prise_en_main`.

### Déclenchement depuis l'interface

L'apprenant a déclenché le DAG avec le bouton **Déclencher**, puis ouvert
la Graph View et les logs : run `manual__2026-12-15T14:54:02.641793+00:00`,
en succès en 3,7 s. Captures :
[Graph View du DAG terminé](captures/s10_graphe_termine.png),
[task instances](captures/s10_task_instances.png),
[diagramme de Gantt](captures/s10_gantt.png),
[détails du run](captures/s10_details_run.png).

Les deux runs ne sont pas enregistrés de la même façon (API REST) :

| Run | Déclenché par | Utilisateur | Date logique |
|---|---|---|---|
| `manual__…T14:24:25.348030` | `cli` | `default` | aucune |
| `manual__…T14:54:02.641793` | `ui` | `airflow` | `2026-12-15T14:54:00Z` |

L'interface fixe la date logique à l'heure du déclenchement, arrondie à
la minute. L'onglet Détails l'affiche aussi comme début et fin de
l'intervalle de données (15:54:00, heure de Paris). La ligne de
commande, elle, laisse la date logique vide. L'utilisateur `default`
correspond à la CLI, qui ne passe pas par une connexion. Le Gantt montre
aussi la part d'attente (barre grise : mise en file) avant l'exécution
(barre verte).

### Q6 — Pourquoi `schedule=None` est-il pratique pendant les premiers tests ?

Avec `schedule=None`, le DAG ne s'exécute **que si on le déclenche**.
C'est observé ici : la réactivation du DAG n'a créé **aucun** run (0
après 15 s). À l'inverse, réactiver `example_bash_operator`, planifié
avec `0 0 * * *`, avait aussitôt créé un run `scheduled__…` en
section 8. Pendant la mise au point, cela apporte trois avantages :

- **On choisit le moment** de chaque exécution. On peut modifier le
  code, attendre que le DAG processor l'ait relu, puis déclencher.
  Aucun run ne part avec une version à moitié écrite.
- **Pas de rattrapage** à craindre. Un DAG planifié avec un `start_date`
  ancien et `catchup=True` créerait un run par intervalle écoulé. Avec le
  `start_date` du 1er janvier 2026, cela ferait près de 350 runs
  quotidiens.
- **Un historique lisible** : chaque run de la grille correspond à un
  essai volontaire, de type `manual`.

Une fois le DAG au point, on lui donne une planification. Ce sera
`@daily` pour le DAG SNCF, en section 23.

### Q7 — Quand les fonctions décorées avec `@task` sont-elles réellement exécutées ?

Uniquement **à l'exécution de la task instance, par un worker**. Jamais
quand le fichier est lu.

Le fichier de DAG est exécuté comme un module Python à chaque analyse
par le DAG processor : 3 fois entre 14:23:38 et 14:24:39 d'après
`logs/dag_processor/…/00_prise_en_main.py.log`. À chaque fois,
`prise_en_main()` est appelée, et donc aussi `dire_bonjour()` et
`afficher_contexte()`. Mais le décorateur `@task` a remplacé ces
fonctions : les appeler ne lance pas leur corps, cela **déclare** une
tâche et renvoie une référence vers son futur résultat (un `XComArg`).
C'est sur ces références que `>>` construit la dépendance.

Preuves observées :

- le message « Bonjour » apparaît dans le log de la task instance, et
  dans **aucun** fichier de log du DAG processor (`grep -rl Bonjour
  logs/dag_processor` : 0 fichier) ;
- il n'apparaît qu'**une** fois, à 14:24:34, alors que le fichier a été
  analysé 3 fois ;
- la tâche a tourné sur `5dfb3ee1bafd`, le conteneur `airflow-worker`,
  pas sur le DAG processor.

Conséquence pratique pour la suite : tout code placé **hors** des
fonctions `@task` est exécuté à chaque analyse, soit environ toutes les
30 s. On n'y met donc jamais d'appel à l'API SNCF ni de lecture de
fichier volumineux. Ce travail va dans les tâches.

## Section 11 — Tester l'API hors d'Airflow

### Le test de l'énoncé

`dags/test_api.py` a été créé (il est ignoré par Git), puis exécuté
**dans** le conteneur du scheduler. On vérifie ainsi l'accès réseau et
la bibliothèque `requests` de l'image, sans faire intervenir Airflow :

```
$ docker compose exec airflow-scheduler python /opt/airflow/dags/test_api.py
dict_keys(['total_count', 'results'])
Nombre total annoncé : 252
Nombre reçu : 20
Premier enregistrement : {'serviceattente': 'Piano en libre service', 'gare': 'La Baule-Escoublac', 'trigramme': 'LBE'}
```

Le fichier a ensuite été supprimé de `dags/`. Pendant ses 6 minutes de
présence, le DAG processor ne l'a **jamais analysé** : aucun fichier
`logs/dag_processor/…/test_api.py.log` n'a été créé. En mode prudent
(`dag_discovery_safe_mode = True`, valeur par défaut), Airflow ignore
tout fichier qui ne contient pas à la fois les mots `airflow` et `dag`
(0 occurrence ici). Sans cette protection, l'appel à l'API placé au
premier niveau du module aurait été lancé à chaque analyse du fichier
(voir Q7). C'est une raison de plus de ne garder dans `dags/` que de
vrais DAG.

### Exploration complète dans un notebook

Un enregistrement ne suffit pas à connaître le schéma. L'exploration a
été menée sur **tout** le jeu dans
[notebooks/01_exploration_api_sncf.ipynb](../notebooks/01_exploration_api_sncf.ipynb),
exécuté avec le `.venv`. Ses sorties sont versionnées : ce sont les
preuves de cette section. Constats du 15/12/2026, 15:32 UTC :

| Point vérifié | Résultat |
|---|---|
| Champs déclarés par les métadonnées | `serviceattente`, `gare`, `trigramme` (type `text`) |
| Fraîcheur | `modified = 2026-12-14T06:00:43+00:00`, `update_frequency = DAILY` |
| Licence, producteur | ODbL, Gares & Connexions |
| Pagination | 10 enregistrements par défaut, 100 au maximum (`limit=101` → HTTP 400), `offset + limit ≤ 10 000` |
| Extraction paginée triée (`order_by=trigramme, serviceattente`) | 252 reçus = 252 annoncés, en 3 pages |
| Jeux de clés | un seul, `(gare, serviceattente, trigramme)`, dans les 252 enregistrements |
| Valeurs nulles ou vides, espaces superflus | 0 |
| Trigrammes hors du format `^[A-Z]{3}$` | aucun |
| Doublons exacts / sur (`trigramme`, `serviceattente`) | 0 / 0 |
| Gares, trigrammes, services distincts | 202, 202, 6 |
| `trigramme → gare` et `gare → trigramme` | vérifiées dans les deux sens |
| Services par gare | 1 service : 162 gares ; 2 : 32 ; 3 : 6 ; 4 : 2 (Nîmes, Paris Gare de Lyon) |

### Q8 — Quelles sont les clés exactes d'un enregistrement ?

Un enregistrement contient **exactement trois clés**. On les a trouvées
dans 100 % des 252 enregistrements, et ce sont les seuls champs déclarés
par les métadonnées du jeu :

| Clé exacte | Correspond à | Exemple |
|---|---|---|
| `serviceattente` | le **service** d'attente | `Piano en libre service` |
| `gare` | le nom de la **gare** | `La Baule-Escoublac` |
| `trigramme` | le **trigramme** de la gare | `LBE` |

L'enveloppe de la réponse a, elle, deux clés : `total_count` et
`results`.

### Q9 — Pourquoi est-il risqué de coder une transformation avant d'avoir observé le schéma ?

Parce qu'on coderait sur des suppositions, et que plusieurs d'entre
elles auraient été fausses ici :

- **Les noms de clés ne sont pas ceux qu'on devine.** L'énoncé parle de
  « service » ; la clé s'appelle `serviceattente`, en un seul mot. Un
  `df["service"]` échouerait avec une `KeyError`. Pire, un `.get("service")`
  ne lèverait aucune erreur : il renverrait `None` partout, et le
  pipeline chargerait des données vides en paraissant réussir.
- **Le volume n'est pas celui qu'on reçoit.** Sans `limit`, l'API renvoie
  10 lignes sur 252 ; le test de l'énoncé en reçoit 20. Une
  transformation validée sur ces échantillons ignorerait 92 % du jeu sans
  le moindre message. Il faut paginer, en respectant la limite de 100 par
  page.
- **Un échantillon ne prouve pas un schéma.** Un premier enregistrement
  ne dit rien des autres : clés absentes, valeurs nulles, types
  différents. Ici, tout est homogène, mais on ne le sait que parce que
  les 252 enregistrements ont été contrôlés.
- **Les règles de qualité et le grain viennent de l'observation.** Le
  format du trigramme, l'unicité de (`trigramme`, `serviceattente`) et la
  dépendance `trigramme → gare` ont été **mesurés**. Ils fondent les
  contrôles de la section 17 et le grain de la section 12. Des règles
  supposées pourraient bloquer un pipeline correct, ou laisser passer
  des données fausses.
- **Une source ouverte évolue** (mise à jour quotidienne) : l'observation
  initiale sert de référence. Les contrôles qualité la reprendront à
  chaque exécution, pour détecter un changement de schéma au lieu de le
  subir.

## Section 12 — Définir le besoin métier

### Les trois tables et leur grain

Le **grain** d'une table est ce que représente une de ses lignes. Il se
traduit par une **clé** : les colonnes qui identifient une ligne de façon
unique. Les noms de colonnes ci-dessous sont ceux du DAG de l'énoncé
(`gare` → `station`, `trigramme` → `station_code`,
`serviceattente` → `service_type`).

| Table | Grain (une ligne par…) | Clé | Lignes attendues |
|---|---|---|---|
| `fact_services_gare` | service disponible dans une gare | (`station_code`, `service_type`) | 252 |
| `agg_services_par_gare` | gare | `station_code` (`station` en dépend) | 202 |
| `agg_services_par_type` | type de service | `service_type` | 6 |

### Observations réelles

Mesures faites le 16/12/2026 à 9 h 15 sur l'API lue en entier (252
enregistrements). Le jeu n'a pas bougé depuis la veille : il est toujours
daté du 14/12/2026, alors qu'il est annoncé comme quotidien.

- **Le grain de la table de faits est vérifié.** Le couple
  (`station_code`, `service_type`) n'a **aucun doublon**, et
  (`station`, `service_type`) non plus. Une seule colonne ne suffit pas :
  `station_code` seul a 50 doublons (une gare peut offrir plusieurs
  services), `service_type` seul en a 246.
- **Les tables d'agrégats se recoupent.** La somme de `service_count`
  vaut 252 dans les 202 lignes par gare **et** dans les 6 lignes par type.
  Ce sont les 252 lignes de la table de faits : rien n'est perdu ni
  compté deux fois.
- **Services par gare** : 162 gares en ont 1, 32 en ont 2, 6 en ont 3, et
  2 en ont 4 (NMS et PLY).

### Ce qui se passe quand on mélange deux grains

Les deux erreurs ont été mesurées sur les données réelles :

| Calcul | Grain respecté | Grain mélangé | Écart |
|---|---|---|---|
| Nombre de gares | `nunique` sur la fact : **202** | `count` sur la fact : 252 | +25 % |
| Total des services | somme sur `agg_services_par_gare` : **252** | somme après jointure fact × agrégat par gare : 376 | +49 % |
| Moyenne de services par gare | sur l'agrégat : **1,248** | sur la jointure : 1,492 | +20 % |

La jointure ne change **pas le nombre de lignes** : chaque service
trouve une seule ligne dans l'agrégat par gare, donc la jointure a 252
lignes, comme la table de faits (mesuré). Ce qu'elle recopie, c'est une
**valeur** : chaque ligne reçoit le total de sa gare. Une gare qui a *n*
services occupe *n* lignes, et chacune porte la valeur *n*. En
additionnant la colonne, cette gare compte donc *n* × *n* au lieu de *n*.
On retrouve 376 = 162 × 1 + 32 × 4 + 6 × 9 + 2 × 16, alors que le bon
total compte chaque ligne une fois : 252 = 162 × 1 + 32 × 2 + 6 × 3 +
2 × 4. Le résultat paraît plausible, mais il est faux.

L'autre forme du double compte multiplie, elle, les lignes. C'est le cas
quand la clé n'est unique d'aucun côté de la jointure : joindre la table
de faits à elle-même sur le trigramme donne **376 lignes** (mesuré), car
chacune des *n* lignes d'une gare rencontre ses *n* lignes. Dans les deux
cas, le grain non respecté produit le même *n* × *n*.

### Q10 — Pourquoi doit-on préciser le grain avant de construire les agrégations ?

Parce qu'un agrégat ne veut dire quelque chose que si l'on sait **ce que
compte chaque ligne de départ**.

- **Le grain fixe la clé, donc le `groupby`.** « Une ligne par gare »
  impose de regrouper sur la gare, et « une ligne par type » sur le
  service. Sans grain écrit, rien ne guide ce choix.
- **Le grain fixe l'opération : `count` ou `nunique`.** Compter les
  lignes de la table de faits donne des services (252) ; compter des gares
  exige `nunique` (202). Se tromper donne +25 % (tableau ci-dessus).
- **Le grain rend les contrôles possibles.** Si l'on sait qu'une ligne de
  la fact = un couple (gare, service), on peut vérifier que ce couple est
  unique (0 doublon mesuré) : c'est le contrôle `business_key_unique` de
  la section 17. On peut aussi vérifier que chaque agrégat redonne bien
  252 au total. Un grain non écrit ne se contrôle pas.
- **Le grain évite les doubles comptes.** Joindre deux tables de
  grains différents recopie un total sur plusieurs lignes : une somme
  faite ensuite est fausse de +49 % ici, sans aucune erreur levée. Si la
  clé n'est unique d'aucun côté, ce sont même les lignes qui se
  multiplient. Le grain dit quelles tables
  peuvent être combinées, et comment.
- **Le grain dit aux utilisateurs comment lire la table.** « 54 » dans
  `agg_services_par_type` veut dire « 54 gares ont un point de
  rechargement ». Ce n'est vrai que parce qu'un service n'apparaît qu'une
  fois par gare.

## Section 13 — Préparer la structure du DAG

### Ce qui a été fait

[dags/sncf_services_gare.py](../dags/sncf_services_gare.py) reprend la
structure de l'énoncé : constantes (`API_URL`, `DATA_DIR`, `RAW_FILE`,
`CLEAN_FILE`, `DB_FILE`), décorateur `@dag` (`schedule=None`,
`start_date` le 01/01/2026 à Paris, `catchup=False`, 2 relances espacées
de 2 min), corps vide. Docstrings et typage ajoutés (conventions du
projet).

**Un écart volontaire avec l'énoncé** : `pandas` et `requests` ne sont pas
importés en tête de fichier. Ils le seront dans les tâches qui s'en
servent, comme l'énoncé le fait déjà pour `sqlite3`. Raison mesurée : le
code de premier niveau est réexécuté à chaque analyse du fichier, environ
toutes les 30 s.

| Mesure | Sans pandas ni requests en tête | Avec |
|---|---|---|
| `airflow dags report` (processus neuf, 3 essais) | 1,1 à 1,5 ms | 0,38 à 2,7 s |
| Statistiques du DAG processor (3 analyses) | 0,05 s | 0,08 à 0,12 s |

Le DAG processor amortit une partie du coût, mais l'analyse reste environ
deux fois plus longue, pour des bibliothèques qui ne servent qu'à
l'exécution des tâches.

### Observations réelles

- **Vérifications** : `ruff`, `mypy` sans erreur ;
  `airflow dags list-import-errors` → *No data found* ; DAG
  `sncf_services_gare` visible (1 DAG, 0 tâche, analysé en 1,9 ms). Un
  nouveau fichier n'est repéré qu'au prochain balayage du dossier : ici
  environ 3 min (`refresh_interval` de 300 s), contre 74 s en section 10.
- **Le dossier `data/` dans les conteneurs** : monté sur
  `/opt/airflow/data` (ligne 84 du compose). Le worker tourne sous
  l'utilisateur `default` (UID 1000, celui de `AIRFLOW_UID`) et peut y
  écrire (fichier de test créé puis supprimé). `/data` n'existe pas dans
  le conteneur.
- **Dossier courant réel d'une tâche**, mesuré avec un DAG jetable (créé,
  déclenché, puis supprimé avec ses logs) : `os.getcwd()` vaut
  `/opt/airflow`, et `Path("./data").resolve()` donne
  `/opt/airflow/data`, qui existe. Ce dossier courant vient de l'image :
  `WORKDIR=/opt/airflow` (`docker image inspect`). Le DAG processor et
  le worker Celery tournent aussi dans `/opt/airflow`.
- **`start_date` est converti en UTC** : Airflow stocke
  `2025-12-31T23:00:00+00:00`, le même instant que le 01/01/2026 à 0 h à
  Paris, et garde le fuseau du DAG à part (`dag.timezone` vaut
  `Europe/Paris`). Les jours du calendrier restent donc ceux de Paris.
  Ce comportement a été découvert par le test de non-régression
  [tests/test_sncf_services_gare.py](../tests/test_sncf_services_gare.py),
  qui fixe aussi les relances, les chemins absolus et l'absence d'import
  lourd en tête (5 tests passés).

### Q11 — Pourquoi les chemins commencent-ils par `/opt/airflow/data` et non par `./data` ?

Parce que le code s'exécute **dans les conteneurs**, et qu'un chemin
relatif dépend du **dossier courant du processus**, pas de l'emplacement
du fichier du DAG.

- **Le chemin du poste n'existe pas dans le conteneur.** `./data` sur le
  poste désigne `~/projets/data_eng/tp_airflow_sncf/data`. Le conteneur ne
  le voit que là où le compose le monte : `/opt/airflow/data`.
- **`./data` se résout depuis le dossier courant.** Mesuré : ici, une
  tâche tourne dans `/opt/airflow`, donc `./data` tomberait, **par
  chance**, sur le bon dossier. Mais cela dépend du `WORKDIR` de l'image,
  et non du code. Le même fichier lancé depuis un autre dossier écrirait
  ailleurs. C'est le cas d'un test lancé sur le poste, ou d'une autre
  image, ou d'un `cd` dans une tâche. Un chemin absolu désigne le même
  endroit pour tous les processus.
- **Plusieurs conteneurs doivent se mettre d'accord.** Le fichier brut
  écrit par `extract_services` doit être relu par `transform_services`,
  peut-être dans un autre processus. `/opt/airflow/data` est monté de la
  même façon dans tous les services Airflow, donc le chemin est valable
  partout.
- **Le résultat doit être récupérable sur le poste.** Écrire sous
  `/opt/airflow/data` place la base SQLite dans le volume lié, donc dans
  `data/` du projet, où se trouve le livrable. Un chemin hors volume
  (`/tmp`, par exemple) disparaîtrait avec le conteneur.

#### Comment le dossier courant a-t-il été mesuré ?

Un conteneur ne « s'exécute » pas dans un dossier : ce sont ses
**processus** qui ont chacun un dossier courant. Trois mesures concordent :

| Méthode | Commande | Résultat |
|---|---|---|
| Ce que l'image impose | `docker image inspect apache/airflow:3.3.2 -f '{{.Config.WorkingDir}}'` | `/opt/airflow` (instruction `WORKDIR /opt/airflow` du Dockerfile, visible dans `docker image history`) |
| Ce que font les processus en cours | lecture de `/proc/<pid>/cwd` dans le conteneur | `/opt/airflow` pour le worker Celery, ses 16 sous-processus et le DAG processor ; `/` pour le processus n° 1 (`dumb-init`), lancé avant le changement de dossier |
| Ce que voit le code d'une tâche | `os.getcwd()` dans une tâche d'un DAG jetable | `/opt/airflow` |

Sous Linux, `/proc` est un système de fichiers virtuel tenu par le noyau :
chaque processus y a un dossier à son numéro (`/proc/7`), et `cwd` y est
un lien vers son dossier courant. `readlink /proc/7/cwd` le lit sans rien
modifier.

#### Pourquoi `/opt/airflow` ?

C'est un choix de l'image officielle, pas du TP. Le Dockerfile fixe
`AIRFLOW_HOME=/opt/airflow` (dossier de travail d'Airflow : `dags/`,
`logs/`, `config/`, `plugins/`) et en fait le `WORKDIR`. Il suit la
convention Linux du *Filesystem Hierarchy Standard* : `/opt` accueille les
**logiciels ajoutés** au système, chacun dans son sous-dossier, à l'écart
de ce que gère le système (`/usr`, `/etc`). Dans le conteneur, `/opt` ne
contient que `airflow` et `microsoft` (pilotes installés par l'image).

Le TP n'impose donc pas `/opt` : il **suit** l'image. Le compose officiel
monte les dossiers du projet sous `/opt/airflow`, là où Airflow les
attend. C'est pourquoi le DAG utilise `/opt/airflow/data`.

### Q12 — Pourquoi `catchup=False` simplifie-t-il ce premier TP ?

Parce qu'il évite que le DAG rattrape toutes les exécutions passées depuis
`start_date`.

- **Aujourd'hui, `schedule=None`** : il n'y a pas d'intervalles
  planifiés, donc rien à rattraper. `catchup` ne change rien tant que le
  DAG n'est pas planifié.
- **À la section 23**, le DAG deviendra quotidien. Avec
  `start_date` au 01/01/2026 et `catchup=True`, Airflow créerait **349
  runs** de rattrapage, un par jour du 01/01 au 15/12. Ce nombre a été
  calculé avec le calendrier (*timetable*) d'Airflow lui-même, sans créer
  les runs. Avec `catchup=False`, seul le dernier intervalle est exécuté
  (du 15/12 à 0 h au 16/12 à 0 h, heure de Paris).
- **Ces 349 runs n'apporteraient rien** : l'API ne donne que l'état
  actuel du jeu, sans historique. Chaque run téléchargerait les mêmes 252
  lignes et réécrirait la même base. On aurait 349 appels à l'API pour un
  seul résultat utile, et des logs difficiles à lire.
- **Le comportement ne dépend pas de la configuration.** Mesuré : la
  valeur par défaut d'Airflow 3 est déjà `False`
  (`scheduler.catchup_by_default`). L'écrire dans le DAG rend l'intention
  visible et protège d'un changement de configuration.

## Section 14 — Tâche de contrôle de l'API

### Ce qui a été fait

La tâche `check_api` du [DAG](../dags/sncf_services_gare.py) demande une
seule ligne (`limit=1`), vérifie le code HTTP (`raise_for_status`), puis
complète le TODO : elle **lève une `ValueError`** si `total_count` vaut 0
ou si la liste `results` est vide. Elle renvoie `total_count`. Deux
écarts mineurs avec l'énoncé : `requests` est importé dans la tâche
(décision de la section 13), et le message passe par un logger plutôt
que par `print` (comme en section 10).

### Observations réelles

- **Run réel** `manual__2026-12-16T11:30:57` : succès en 1,7 s. Log de la
  tâche : `L'API annonce 252 enregistrements`, puis
  `Done. Returned value was: 252` et `Pushing xcom`. L'API REST d'Airflow
  confirme l'XCom `return_value` de `check_api` : `252`.
- **Ce que renvoie l'API quand il n'y a rien**, provoqué avec un filtre
  sur un trigramme inexistant (`where=trigramme='ZZZ'`) :
  **HTTP 200** et `{'total_count': 0, 'results': []}`.
  `raise_for_status()` ne lève **aucune** exception. Seul un vrai
  problème HTTP le fait : un jeu inexistant renvoie 404.
- **Tests unitaires** ([tests/test_sncf_services_gare.py](../tests/test_sncf_services_gare.py)) :
  la fonction de la tâche est appelée avec de fausses réponses de l'API
  (`unittest.mock`), sans réseau. Résultats : 252 et 1 renvoyés tels
  quels ; `ValueError` pour une réponse vide, incohérente (total de 5
  sans enregistrement) ou sans clés ; `HTTPError` propagée pour un 404.
  11 tests passés au total.

### Q13 — Pourquoi cette tâche doit-elle échouer explicitement lorsque l'API répond sans résultat ?

Parce qu'une réponse vide **n'est pas une erreur pour HTTP** : mesuré,
l'API renvoie 200 et `total_count: 0`, que `raise_for_status()` laisse
passer. Sans contrôle explicite, la tâche réussirait.

- **Le DAG continuerait avec un jeu vide.** L'extraction écrirait un
  fichier vide, et le chargement remplacerait (`if_exists="replace"`) les
  tables de la veille par des tables vides. Le dernier bon état serait
  **effacé**, et le run serait marqué vert.
- **Échouer tôt arrête le DAG au bon endroit.** Les tâches suivantes ne
  s'exécutent pas (`upstream_failed`), la base reste intacte, et l'échec
  est visible dans l'interface avec un message qui dit la cause.
- **Le cas est sans doute passager** (publication en cours, incident de
  la plateforme) : la `ValueError` déclenche les 2 relances prévues par
  `default_args`, espacées de 2 min, avant l'échec définitif. Ce
  comportement des relances sera observé en section 24.
- **C'est un contrôle de la source, pas des données** : il protège tout
  le pipeline pour un coût d'une ligne demandée. Les contrôles de qualité
  détaillés viendront en section 17.

### Complément : que fait exactement `limit=1` ?

`limit` fixe le **nombre d'enregistrements renvoyés dans `results`**. Il
ne change pas `total_count`, qui compte tout ce qui correspond à la
requête côté serveur. Mesuré le 16/12/2026 (preuve 14 de l'annexe E) :

| Requête | `total_count` | Lignes dans `results` | Taille de la réponse |
|---|---|---|---|
| `limit=1` | 252 | 1 | 129 octets |
| `limit=3` | 252 | 3 | — |
| sans `limit` | 252 | 10 (valeur par défaut de l'API) | — |
| `limit=100` | 252 | 100 | 9 481 octets |
| `limit=101` | — | refusée : `InvalidRESTParameterError`, « -1 <= limit <= 100 is expected » | — |

Réponse complète à `limit=1` :

```json
{"total_count": 252,
 "results": [{"serviceattente": "Work & Station", "gare": "Ablon", "trigramme": "ABL"}]}
```

`check_api` n'a besoin que de deux informations : l'API répond-elle, et
annonce-t-elle au moins une ligne ? Une ligne suffit pour les deux, et
`total_count` donne en plus le volume total **sans le télécharger** :
70 fois moins de données qu'une page de 100. C'est l'équivalent d'un
`SELECT COUNT(*)` accompagné d'un `LIMIT 1` en SQL. Le plafond de 100
explique aussi la section 15 : au-delà, il faut **paginer**.

## Section 15 — Tâche d'extraction paginée

### Ce qui a été fait

La tâche `extract_services` du [DAG](../dags/sncf_services_gare.py)
complète les trois TODO de l'énoncé :

- **tri stable** : `order_by="gare, serviceattente"`. Mesuré : la paire
  (gare, serviceattente) est **unique** sur les 252 lignes, donc l'ordre
  est **total** (deux lignes ne sont jamais à égalité). Un tri sur la
  seule gare laisserait des ex æquo (40 gares ont plusieurs services),
  dont l'ordre relatif pourrait changer d'un appel à l'autre. Le notebook
  de la section 11 triait par (trigramme, serviceattente) : le DAG suit la
  formulation de l'énoncé (« la gare et le service »). Les deux tris sont
  des ordres totaux, car gare et trigramme se correspondent un pour un
  (202 gares, 202 trigrammes, mesuré) ;
- **accumulation** : `all_records.extend(records)` ;
- **écriture JSON** dans `RAW_FILE`, avec `ensure_ascii=False` (les
  accents restent lisibles : « Achères Ville » et non `Achères`).

Trois ajouts, justifiés :

- les paramètres sont des **constantes du module** (`PAGE_SIZE = 100`,
  `PAGE_COUNT = 3`, `ORDER_BY`), documentées et vérifiables par les tests ;
- l'écriture est **atomique** : le JSON est écrit dans
  `services_gare_raw.json.tmp`, puis **renommé** (`replace`). Un
  renommage dans un même dossier est instantané : une tâche coupée en
  cours d'écriture laisse l'ancien fichier intact, jamais un JSON tronqué
  que la transformation lirait ;
- un **avertissement** si les 3 pages sont pleines (`for … else`) : la
  boucle n'a pas trouvé la dernière page, des lignes peuvent manquer au
  delà de 300. Aujourd'hui 252 lignes, mais le jeu peut grossir.

`extract_services` est placée après `check_api` (`check_api() >>
extract_services()`) : on n'extrait que si la source a été validée.

### Observations réelles

- **Run réel** `manual__2026-12-16T13:16:20` : les deux tâches réussissent
  (`extract_services` en 0,9 s). Log : `Page 1 : 100 lignes`,
  `Page 2 : 100 lignes`, `Page 3 : 52 lignes` (incomplète : arrêt),
  `Extraction terminée : 252 lignes`. Fichier
  `data/services_gare_raw.json` : 28 235 octets, 252 lignes, **252 paires
  (gare, service) distinctes**, les 3 clés présentes sur chaque ligne,
  propriétaire `alaugier` (grâce à `AIRFLOW_UID`).
- **XCom**, lu dans la base d'Airflow (table `xcom`) : `check_api` →
  `252` (3 octets), `extract_services` →
  `"/opt/airflow/data/services_gare_raw.json"` (**42 octets**), pour un
  fichier de 28 235 octets.
- **Second run** `manual__2026-12-16T13:17:14` : le fichier est réécrit
  (14:17:18) avec la **même empreinte SHA-256** ; aucun `.tmp` ne reste.
  Relancer l'extraction remplace, elle n'accumule pas.
- **Avec ou sans tri, sur 3 pages lues de suite, aucun doublon** :
  252 clés distinctes dans les trois cas testés (sans `order_by`, par
  gare puis service, par trigramme puis service). Le problème de Q15 ne
  se voit donc pas sur un jeu figé : il a été **reproduit dans un test**,
  avec une fausse API qui insère une ligne entre deux pages.
- **Tests** : 17 passés, dont 6 pour l'extraction (3 cas de pagination
  avec 252, 140 et 200 lignes ; plafond atteint ; erreur HTTP en page 2
  sans fichier écrit ; insertion entre deux pages).

### Q14 — Pourquoi la tâche renvoie-t-elle un chemin plutôt que le contenu complet des enregistrements ?

Parce que ce qu'une tâche renvoie devient un **XCom**, stocké dans la
**base de métadonnées** d'Airflow (PostgreSQL ici), et relu par la tâche
suivante.

- **Mesuré** : le chemin occupe 42 octets dans la table `xcom` ; les
  données en font 28 235 aujourd'hui. Sur un jeu plus gros (des millions
  de lignes), la base d'Airflow se remplirait de données métier qui n'ont
  rien à y faire, et chaque lecture d'XCom ralentirait l'ordonnanceur.
- **Les XCom sont faits pour des métadonnées** : un compte, un chemin, un
  identifiant. Les données vont dans un **stockage fait pour elles**
  (fichier, base, stockage objet) ; l'XCom dit seulement *où* elles sont.
- **Le fichier reste après le run** : on peut l'ouvrir, le vérifier, et
  relancer la transformation seule sans rappeler l'API.
- **Limite à connaître** : le chemin n'a de sens que si la tâche suivante
  voit le **même disque**. Ici c'est vrai : tous les workers montent
  `data/` sur `/opt/airflow/data`. Avec des workers sur des machines
  différentes, il faudrait un stockage partagé (S3, MinIO…).

### Q15 — Quel problème apparaîtrait si l'API ajoutait de nouvelles données entre deux pages paginées sans tri stable ?

La pagination par `offset` demande « les 100 lignes à partir du rang
100 ». Si l'ordre ou le contenu change entre deux appels, les **rangs
glissent** et les pages ne se raccordent plus :

- **des doublons** : une ligne déjà lue en page 1 est repoussée en
  page 2 et relue ;
- **des oublis** : une ligne passe d'une page pas encore lue à une page
  déjà lue, et n'est jamais lue ;
- **sans erreur visible** : chaque appel répond 200, le nombre de lignes
  peut même sembler juste.

Sans tri, c'est pire : l'ordre n'est pas garanti **même sans nouvelle
donnée**, et le mélange est imprévisible. Avec un tri stable, le
résultat est reproductible et l'effet d'une insertion devient
**prévisible et détectable**. Le test
`test_insertion_entre_deux_pages_duplique_une_ligne` le montre : une
ligne insérée en tête après la page 1 fait lire 253 lignes, dont
**une en double**, et la nouvelle ligne n'est **jamais lue**.

Le tri seul ne suffit donc pas. **Correction apportée en section 17** :
j'avais d'abord écrit que le contrôle d'unicité de la clé le
détecterait. Le test `test_insertion_entre_pages_passe_les_controles`
montre que non : la déduplication de la transformation (section 16)
**supprime le doublon sans bruit**, et la ligne jamais lue ne laisse
aucune trace. Le jeu final compte 252 clés uniques, **tous les contrôles
passent**, alors que le serveur en comptait 253. Seule une comparaison
au **volume annoncé par l'API** (`total_count`) le révélerait : 252
clés distinctes pour 253 annoncées. Les remèdes complets sont une
pagination par clé (`where gare > dernière gare lue` plutôt qu'un
`offset`) ou un export en un seul appel. Ici le risque est faible : le
jeu change rarement et l'extraction dure moins d'une seconde.

## Section 16 — Tâche de transformation

### Ce qui a été fait

La tâche `transform_services` du [DAG](../dags/sncf_services_gare.py)
complète les constantes et les trois TODO de l'énoncé :

- **colonnes**, avec les noms vérifiés en section 11 (Q8) :
  `SERVICE_COL = "serviceattente"`, `STATION_COL = "gare"`,
  `CODE_COL = "trigramme"`, renommées en `service_type`, `station`,
  `station_code` ;
- **`strip`** sur les trois colonnes texte ;
- **`upper`** sur `station_code` ;
- **déduplication** sur la clé métier `BUSINESS_KEY =
  ["station_code", "service_type"]` (Q16), **après** le nettoyage : « abl »
  et « ABL  » ne deviennent identiques qu'une fois nettoyés.

Elle reçoit le chemin du JSON brut **en argument** : `transform_services(raw_path)`
où `raw_path = extract_services()`. Airflow en déduit la dépendance et lit
l'XCom à l'exécution.

Quatre écarts à l'énoncé, justifiés par une mesure ou un risque :

| Écart | Raison |
|---|---|
| `pd.read_json(raw_path, dtype=False)` | Mesuré : par défaut, pandas devine les types ; une colonne de codes « 001 », « 002 » devient les entiers 1, 2. Avec `dtype=False`, tout reste texte |
| `print(df.info())` remplacé par `df.info(buf=…)` puis un log | `df.info()` **écrit** son résumé et **renvoie `None`** : `print(df.info())` ajoute une ligne « None » au log |
| Écriture du Parquet en `.tmp` puis `replace` | Même raison qu'en section 15 : jamais de fichier tronqué |
| Nombre de doublons supprimés écrit dans le log | Rend visible une déduplication qui, sinon, ferait disparaître des lignes en silence (Q16) |

### Observations réelles

- **Données brutes, mesurées avant de coder** : 0 valeur nulle ou vide,
  0 espace en bord de chaîne, 0 double espace, 252 trigrammes de 3
  lettres tous en majuscules, 0 doublon. Le nettoyage ne change donc
  **rien aujourd'hui** : il protège d'une dégradation future de la
  source. Les tests l'exercent sur des données volontairement sales.
- **Run réel** `manual__2026-12-16T14:31:34` : les trois tâches réussissent.
  Log : `252 lignes lues, 0 doublons de la clé ['station_code',
  'service_type'] supprimés`, puis le schéma : 252 lignes, 4 colonnes,
  toutes de type texte (`str` en pandas 3), aucune valeur nulle.
- **XCom des trois tâches**, lus dans la base : `252`, le chemin du
  JSON, le chemin du Parquet.
- **Fichiers** : JSON brut 28 235 octets, Parquet **7 509 octets** (3,8
  fois plus petit : colonnes compressées, valeurs répétées codées une
  fois). `snapshot_date` vaut `2026-12-16` sur les 252 lignes.
- **Versions identiques** dans le conteneur et dans `.venv` : pandas 3.0.5,
  pyarrow 25.0.1. Les tests locaux exercent donc le même pandas que le
  worker.
- **Tests** : 21 passés, dont 4 pour la transformation (nettoyage,
  renommage et date ; déduplication après nettoyage ; codes gardés en
  texte ; colonne manquante → `KeyError`).

### Q16 — Quelle clé de déduplication choisissez-vous ? Expliquez ses limites si une gare propose deux équipements identiques.

**Clé retenue : (`station_code`, `service_type`)**, soit « un type de
service dans une gare ». C'est le grain de la table de faits (section
12) : 0 doublon sur les 252 lignes, mesuré.

- **Le code plutôt que le nom de la gare** : le code (trigramme) est un
  identifiant court et normalisé (3 lettres majuscules). Le nom porte des
  accents, des tirets, des variantes d'écriture possibles. Les deux se
  correspondent un pour un aujourd'hui (202/202), mais c'est le code
  qu'on rend fiable par `strip` et `upper`.
- **`snapshot_date` n'est pas dans la clé** : elle est la même pour
  toutes les lignes d'un run. Elle y entrerait si l'on gardait
  l'historique (Q17).

**Limite : deux équipements identiques dans une gare.** Le jeu ne donne
ni identifiant d'équipement, ni quantité : deux pianos à Ablon
produiraient **deux lignes strictement identiques**. La déduplication en
garderait une seule :

- on **sous-compterait** les équipements (1 piano au lieu de 2) ;
- surtout, on ne peut pas distinguer un **vrai doublon** (erreur de
  l'API, ligne envoyée deux fois) de **deux équipements réels** : la
  donnée ne contient pas l'information.

La clé mesure donc la **présence d'un type de service dans une gare**,
pas un nombre d'équipements. C'est cohérent avec les agrégats du TP
(nombre de *types* de services par gare), mais il faut l'écrire. Pour
compter des équipements, il faudrait remplacer la suppression par un
comptage (`groupby(clé).size()` dans une colonne `nb_equipements`), ou
obtenir un identifiant d'équipement du producteur. Le log du nombre de
lignes supprimées (0 aujourd'hui) signale le cas s'il apparaît.

### Q17 — Pourquoi ajouter `snapshot_date` alors que le jeu de données décrit surtout un état courant ?

Parce que l'API ne dit **pas de quand date l'état** qu'elle décrit :
mesuré en section 11, les enregistrements n'ont que trois champs
(service, gare, trigramme), aucune date. `snapshot_date` note **le jour
où la photographie a été prise**.

- **Traçabilité** : chaque ligne chargée dit de quel jour elle vient.
  Si un chiffre surprend, on sait quelle extraction l'a produit.
- **Suivre les évolutions** : en accumulant les photographies (une par
  jour, clé (`station_code`, `service_type`, `snapshot_date`)), on voit
  un service **apparaître ou disparaître** d'une gare, ce que l'état
  courant seul ne permet jamais.
- **Fraîcheur** : un contrôle peut vérifier que la donnée chargée est
  bien celle du jour (un run bloqué laisserait une date ancienne).
- **Idempotence** : c'est une **date**, pas un horodatage. Deux runs le
  même jour donnent la même valeur : rejouer le pipeline ne crée pas une
  nouvelle « version » à chaque fois. Elle est prise en heure de Paris,
  le fuseau du DAG.

**Limite** : c'est la date de l'**extraction**, pas celle de la mise à
jour de la donnée chez la SNCF. Complément du 17/12/2026 : les
enregistrements ne sont pas datés, mais les **métadonnées du jeu** le
sont (`metas.default.modified` du catalogue : `2026-12-14T06:00:43+00:00`).
Les deux dates répondent à des questions différentes : quand la SNCF a
publié, quand le pipeline a observé. Et avec le rechargement complet prévu
en section 18 (`if_exists="replace"`), l'historique n'est pas conservé :
la colonne prépare cette évolution, elle ne la réalise pas encore.

## Section 17 — Tâche de contrôle qualité

### Ce qui a été fait

La tâche `check_quality` du [DAG](../dags/sncf_services_gare.py) reprend
les quatre contrôles de l'énoncé et complète le TODO :

| Contrôle | Règle | Code |
|---|---|---|
| `dataset_not_empty` | au moins une ligne | `len(df) > 0` |
| `station_not_null` | aucune gare manquante | `df["station"].notna().all()` |
| `service_type_not_null` | aucun type de service manquant | `df["service_type"].notna().all()` |
| `station_code_format` | code de 3 lettres majuscules exactement | `str.fullmatch(r"[A-Z]{3}", na=False).all()` |
| `business_key_unique` (TODO) | clé (`station_code`, `service_type`) unique | `not df.duplicated(subset=BUSINESS_KEY).any()` |

Tous les contrôles sont **évalués**, puis **journalisés** (`OK` ou
`ECHEC`), et seulement ensuite la tâche échoue s'il y en a au moins un en
échec : le message les nomme **tous**. Chaque résultat est converti en
`bool` Python : pandas renvoie des booléens numpy, qui s'affichent
`np.True_` dès qu'on affiche le dictionnaire `checks` (vérifié). La tâche renvoie le même chemin : le
chargement ne reçoit qu'un fichier qui a passé les contrôles.

### Observations réelles

- **Run réel** `manual__2026-12-16T15:34:03` : les quatre tâches
  réussissent ; log de `check_quality` : 5 lignes `OK - …`, puis le
  chemin du Parquet renvoyé.
- **Tests** : 32 passés, dont 11 pour le contrôle qualité. Un cas
  conforme passe et renvoie le chemin ; 8 cas fautifs (jeu vide, gare
  nulle, service nul, codes `AB1`, `abl`, `ABLX`, code nul, clé en
  double) font échouer la tâche **en nommant le bon contrôle** ; une ligne
  qui viole deux règles fait apparaître **les deux** dans le message.
- **Ce que les contrôles ne voient pas (correction de Q15)** : le test
  `test_insertion_entre_pages_passe_les_controles` enchaîne extraction,
  transformation et contrôle sur le scénario de Q15 (une ligne insérée
  entre deux pages). Résultat : 252 clés uniques, **tous les contrôles au
  vert**, alors que le serveur comptait 253 lignes. Le doublon a été
  effacé par la déduplication ; l'oubli n'a laissé aucune trace. Un
  contrôle de **volume** (nombre de clés distinctes = `total_count`
  annoncé par l'API) le détecterait ; il n'est pas dans l'énoncé.
- **Un trou des règles « non nul »** : `notna()` laisse passer une chaîne
  **vide**. Une gare `"   "` devient `""` après `strip`, et passe le
  contrôle. Aucune n'existe aujourd'hui (mesuré en section 16).

### Q18 — Pourquoi faut-il lever une exception plutôt que seulement afficher un message lorsqu'un contrôle essentiel échoue ?

Parce qu'Airflow décide de l'**état d'une tâche** à partir de la façon
dont elle se termine, pas de ce qu'elle écrit. Une tâche qui affiche
`ECHEC` puis se termine normalement est **réussie** (`success`).

- **Sans exception, les données fautives seraient chargées.** La tâche
  suivante, `load_sqlite`, démarre dès que `check_quality` réussit, et
  remplace les tables (`if_exists="replace"`) : le dernier bon état serait
  écrasé par des données invalides, et le run serait vert.
- **Avec l'exception, le pipeline s'arrête au bon endroit.** La tâche
  passe en `failed` après ses relances, `load_sqlite` et la validation
  passent en `upstream_failed` et ne s'exécutent pas : la base garde les
  données de la veille. L'échec est **visible** (case rouge, état du run)
  et peut déclencher une alerte (callback, e-mail) ; personne ne lit les
  logs d'un run vert.
- **Le message dit quoi corriger** : `Contrôles en échec :
  ['station_code_format']`, avec la liste complète, car tous les
  contrôles sont évalués avant d'échouer.
- **Une limite à connaître** : une `ValueError` déclenche les 2 relances
  du DAG. Or un contrôle qualité en échec échouera de la même façon dans
  2 minutes : les relances retardent l'échec sans chance de succès.
  `airflow.sdk.exceptions.AirflowFailException` (vérifiée dans l'image :
  « Raise when the task should be failed without retrying ») ferait
  échouer **sans relance**. À observer au test d'échec forcé de la
  section 22.

## Section 18 — Tâche de chargement SQLite

### Ce qui a été fait

La tâche `load_sqlite` du [DAG](../dags/sncf_services_gare.py) complète
les deux TODO :

- **`by_type`**, au grain « un type de service » (section 12) :
  `df.groupby("service_type", as_index=False).agg(service_count=("station_code", "size"), station_count=("station_code", "nunique"))`,
  sur le modèle de `by_station` : nombre de lignes et nombre de gares
  distinctes équipées ;
- **chargement** de `by_type` dans `agg_services_par_type`, avec
  `if_exists="replace"` comme les deux autres tables.

Un écart à l'énoncé, mesuré avant d'écrire : `with sqlite3.connect(…) as
conn` **ne ferme pas la connexion**. Le bloc `with` d'une connexion
sqlite3 gère la **transaction** (validation ou annulation), pas la
fermeture : après le bloc, `conn.execute("select 1")` répond encore.
La tâche utilise donc `with closing(sqlite3.connect(DB_FILE)) as conn`.

### Observations réelles

- **Run réel** `manual__2026-12-17T08:12:06` : les cinq tâches
  réussissent. Log : `Chargé dans /opt/airflow/data/sncf_services_gare.db :
  252 faits, 202 gares, 6 types de service`.
- **La base** (`scripts/inspecter_base.py`, 40 960 octets) :

| Table | Lignes | Colonnes (type SQLite écrit par pandas) |
|---|---|---|
| `fact_services_gare` | 252 | `service_type`, `station`, `station_code`, `snapshot_date` : TEXT |
| `agg_services_par_gare` | 202 | `station`, `station_code` : TEXT ; `service_count`, `service_type_count` : INTEGER |
| `agg_services_par_type` | 6 | `service_type` : TEXT ; `service_count`, `station_count` : INTEGER |

  Les deux agrégats totalisent **252**, comme le fait. Aucune **clé
  primaire**, aucune contrainte, aucun index : `to_sql` crée des tables
  « nues » (`PRAGMA index_list` vide).
- **Par type** : Work & Station 90 gares, Piano en libre service 69,
  Rechargement portables et tablettes 54, Distributeur d'Histoires
  Courtes 35, Baby-foot 3, Power & Station 1.
- **Diversité par gare** : 162 gares ont 1 type de service, 32 en ont 2,
  6 en ont 3, 2 en ont 4 (les chiffres de la section 12).
- **Idempotence** : second run `manual__2026-12-17T08:13:29`. La base est
  réécrite (09:13:34) et les **empreintes** des trois tables (SHA-256 des
  lignes triées) sont identiques : `a7b8f23dc5c0091b`,
  `184037bcc062390a`, `e5488270dbaf3d37`.
- **Validation de chaque table, mesurée** : pendant le bloc, une **autre
  connexion** voit déjà les lignes écrites par `to_sql`, avant la fin du
  `with`. Chaque `to_sql` valide sa table **aussitôt** : les trois tables
  ne sont pas chargées en une seule transaction.
- **Tests** : 35 passés, dont 3 pour le chargement (grain et totaux,
  rejeu identique, remplacement de l'état précédent).

### Q19 — Le chargement avec `if_exists="replace"` est-il idempotent ? Quels inconvénients présente-t-il pour un pipeline de production ?

**Oui, il est idempotent** : chaque table est supprimée puis recréée à
partir des seules données du run. Rejouer le même run donne la **même
base**, sans doublon : mesuré, deux runs successifs produisent des tables
aux empreintes identiques. Un service disparu de la source disparaît
aussi de la base (test `test_load_sqlite_remplace_l_etat_precedent`).

**Ses inconvénients en production** :

- **Pas d'historique** : l'état de la veille est écrasé. `snapshot_date`
  ne sert à rien si l'on ne garde qu'une photographie (Q17).
- **Pas atomique** : mesuré, chaque `to_sql` valide sa table aussitôt. Un
  arrêt entre deux tables laisse une base **incohérente** (un fait neuf,
  des agrégats de la veille). Pendant le remplacement, un lecteur peut
  trouver une table supprimée ou vide.
- **Schéma redéfini par pandas à chaque run** : types déduits des
  données, **aucune clé primaire, aucune contrainte, aucun index**
  (mesuré). Ceux qu'on aurait ajoutés à la main seraient perdus au run
  suivant, et rien n'empêche un doublon d'entrer.
- **Coût** : tout est rechargé même si une seule ligne a changé. Sans
  importance pour 252 lignes, pas pour des millions.
- **Un jeu vide effacerait tout** : d'où l'importance des contrôles en
  amont (`check_api`, `check_quality`).

En production, on préfère charger dans des **tables à schéma fixe**
(créées par une migration, avec clé primaire), dans **une transaction**
(ou des tables temporaires échangées d'un coup), en **ajoutant** chaque
photographie (clé incluant `snapshot_date`) ou par **upsert** (`INSERT …
ON CONFLICT DO UPDATE`).

#### Complément (17/12, relecture) : et le rollback en cas d'erreur ?

Question de l'apprenant : le bloc `with closing(…)` ne fait pas de
*rollback*, est-ce normal ? Mesuré sur une base jetable, en faisant
échouer le **deuxième** `to_sql` (valeur que SQLite ne sait pas stocker) :

| Variante | `t1` après l'échec | `t2` après l'échec |
|---|---|---|
| `with closing(sqlite3.connect(…))` (le DAG) | nouvelle version | **vide** |
| `with sqlite3.connect(…)` (l'énoncé, rollback à la sortie) | nouvelle version | **vide** |
| écriture dans un fichier `.tmp`, puis `Path.replace` | ancienne version | ancienne version |

- `closing` ne fait ni *commit* ni *rollback*, il ferme. Mais un
  rollback n'aurait rien à annuler : **pandas valide lui-même** chaque
  `to_sql` (sa propre transaction, `commit` à la fin). La version de
  l'énoncé, qui annule à la sortie sur exception, donne le même état.
- Pire que « non atomique » : la table qui échoue a déjà été supprimée
  et recréée (validé), seule l'insertion est annulée. Elle reste **vide**.
  Un échec au milieu laisse donc un fait neuf et un agrégat vide.
- `check_quality` rend cet échec peu probable (données contrôlées), et
  le run suivant répare la base. Mais pendant ce temps, un lecteur voit
  une base incohérente.
- Correction possible, déjà utilisée pour le JSON brut (section 15) :
  écrire les trois tables dans `sncf_services_gare.db.tmp`, puis
  remplacer le fichier en une opération (`Path.replace`, atomique sur un
  même système de fichiers). Un échec laisse l'ancienne base intacte.
  Proposée à l'apprenant, non appliquée.

### Q20 — Pourquoi utiliser `nunique` pour mesurer la diversité des services plutôt que `count` ?

Parce que la **diversité**, c'est le nombre de **types différents**, pas
le nombre de lignes.

- `count` compte les valeurs **non nulles** : il compte des **lignes**.
  `nunique` compte les valeurs **distinctes**.
- **Aujourd'hui, les deux donnent le même résultat** (mesuré : 0 gare où
  ils diffèrent), car la clé (gare, type) est unique après la
  déduplication de la section 16 : une gare a au plus une ligne par type.
- **Ils divergent dès que le grain change.** Mesuré en empilant deux
  photographies (deux `snapshot_date`) : 504 lignes, Ablon a
  `count` = 2 mais `nunique` = 1 ; le maximum passe à 8 avec `count`,
  reste à 4 avec `nunique`. Même chose si l'on gardait deux équipements
  identiques (Q16) ou si un doublon passait la déduplication.
- `nunique` mesure donc ce qu'on veut **quel que soit le grain** ;
  `count` ne le fait que par chance. D'où les deux colonnes de
  `agg_services_par_gare` : `service_count` (volume, `size`) et
  `service_type_count` (diversité, `nunique`).

## Section 19 — Tâche de validation métier

### Ce qui a été fait

La tâche `validate_business_result` du [DAG](../dags/sncf_services_gare.py)
relit `agg_services_par_gare` avec la requête de l'énoncé (top 10 par
diversité, puis par nombre de services) et journalise le résultat. Le
TODO est complété : la tâche lève une `ValueError` si le résultat dépasse
dix lignes. Trois écarts à l'énoncé :

- la limite est une constante `TOP_N = 10`, passée à la requête comme
  **paramètre** (`LIMIT ?`, `params=(TOP_N,)`) : la requête et le contrôle
  ne peuvent pas diverger ;
- `logger.info` au lieu de `print`, comme les autres tâches ;
- `closing` autour de la connexion, comme `load_sqlite` (section 18).

La tâche est branchée au bout de la chaîne :
`database_path = load_sqlite(checked_path)` puis
`validate_business_result(database_path)`. Le chemin de la base passe par
XCom, comme l'énoncé le prévoit pour la section 20.

### Observations réelles

- **Run réel** `manual__2026-12-17T08:44:06` : les **six** tâches
  réussissent (preuve 23). Le log de la tâche :

```text
                         station station_code  service_count  service_type_count
                    Gare de Lyon          PLY              4                   4
                           Nîmes          NMS              4                   4
Aéroport Charles de Gaulle 2 TGV          RYT              3                   3
           Champagne-Ardenne TGV          CGV              3                   3
                          Monaco          MCO              3                   3
       Montpellier Sud de France          MSF              3                   3
                          Nantes          NTS              3                   3
              Nîmes Pont-du-Gard          NIM              3                   3
             Aix-en-Provence TGV          AXV              2                   2
               Angers Saint-Laud          ASL              2                   2
```

- **Le contrôle « dix lignes au plus » ne peut pas échouer** tant que la
  requête garde `LIMIT` : c'est un garde-fou contre une modification
  future de la requête, pas un contrôle des données. Le test qui le fait
  échouer doit donc simuler une requête qui aurait perdu son `LIMIT`.
- **Les égalités sont tranchées au hasard de l'ordre physique.**
  32 gares ont une diversité de 2, mais seules 2 entrent dans le top 10
  (Aix-en-Provence TGV et Angers Saint-Laud, rowid 4 et 7 : les premières
  dans l'ordre alphabétique hérité du `groupby` de `load_sqlite`). Le
  second critère, `service_count`, ne départage rien : il est égal à
  `service_type_count` dans les 202 gares, car la clé gare × type est
  unique. SQL ne garantit aucun ordre entre lignes égales sur les
  critères du `ORDER BY` ; ajouter `station` en dernier critère rendrait
  le résultat stable. **Appliqué** à la demande de l'apprenant (ci-dessous).
- **Tests** : 3 tests ajoutés, 38 au total. Sur 12 gares fabriquées, le
  résultat a 10 lignes, triées par diversité décroissante ; 3 gares
  donnent 3 lignes, sans échec ; un résultat simulé de 11 lignes fait
  échouer la tâche.

### Requêtes métier en SQL (à la demande de l'apprenant)

Le notebook [02_requetes_metier_sqlite.ipynb](../notebooks/02_requetes_metier_sqlite.ipynb)
([explication](script/02_requetes_metier_sqlite.md)) interroge la base
en lecture seule. Ce qu'il établit :

- Work & Station équipe 44,6 % des gares, le piano 34,2 % ;
  Baby-foot (3 gares) et Power & Station (1) sont marginaux.
- 80,2 % des gares n'ont qu'un type de service ; 2 en ont 4.
- Le piano va avec le distributeur d'histoires courtes (19 gares) et la
  recharge de portables (16) ; 80 des 90 gares Work & Station n'ont que
  ce service.
- Une recherche « %Paris% » ne trouve qu'une grande gare parisienne et
  un faux positif (Cormeilles-en-Parisis) : les autres s'appellent
  « Gare de Lyon », « Gare du Nord »…
- Les agrégats recalculés en SQL depuis le fait sont identiques aux
  tables stockées (`EXCEPT` vide dans les deux sens).

### Corrections appliquées après relecture (17/12)

**1. Chargement atomique.** `load_sqlite` écrit les trois tables dans
`sncf_services_gare.db.tmp`, puis `tmp_file.replace(DB_FILE)` substitue
ce fichier à la base. En cas d'exception, le `.tmp` est supprimé et
l'erreur est relancée : l'ancienne base reste en place.

- Nouveau test : le troisième `to_sql` échoue (panne simulée) ; les trois
  tables relues sont identiques à celles d'avant, et aucun `.tmp` ne reste.
- Run réel `manual__2026-12-17T10:48:10` (preuve 24) : les six tâches
  réussissent ; la base a changé d'**inode** (46818 → 88628), signe qu'un
  nouveau fichier a pris la place de l'ancien ; les empreintes du contenu
  sont inchangées.
- `Path.replace` est atomique sur un même système de fichiers : la base
  temporaire est donc créée dans le même dossier que la base livrée.

**2. Top 10 stable.** `ORDER BY service_type_count DESC, service_count
DESC, station`. Le nom de gare est unique (bijection avec le code) : il
n'y a plus d'égalité possible, le résultat est déterminé.

- Nouveau test : 11 gares à égalité, insérées dans l'ordre alphabétique
  **inverse** ; le top 10 garde les 10 premières par ordre alphabétique.
- Les deux nouveaux tests **échouent sur l'ancien code** (vérifié en le
  restaurant le temps d'un passage) : sans critère sur le nom, SQLite
  renvoie `Gare AAK` en premier, dans l'ordre physique.
- Le résultat réel ne change pas (Aix-en-Provence TGV et Angers
  Saint-Laud) : la base écrite par `load_sqlite` range déjà les gares par
  nom, via le `groupby`. Il est désormais garanti, plus seulement constaté.

### Questions de relecture

**Pour l'atomicité, faut-il mettre à jour en même temps les tables et
les vues d'agrégats ?** Dans le DAG, les agrégats ne sont pas des vues
mais des **tables** : ce sont des copies calculées, qu'il faut écrire en
même temps que le fait. C'est ce que garantit la substitution du fichier :
un lecteur voit soit l'ancienne base entière, soit la nouvelle entière,
jamais un mélange. Dans le modèle normalisé (`docs/modele/mpd_normalise.sql`),
les agrégats sont des **vues** : une vue ne stocke rien, elle est
recalculée à chaque lecture à partir des tables. Elle n'a donc pas à être
mise à jour ; elle est cohérente avec les tables par construction.
L'atomicité ne concerne alors que les tables de base (`gare`,
`type_service`, `proposer`). Sans pandas, on les chargerait dans **une**
transaction (`BEGIN`, `executemany`, `COMMIT`), qu'un échec annule en
entier. C'est l'autre avantage des vues : moins de données à garder
synchronisées.

**Lien entre `espion()` et `validate_business_result()`.** Il n'y a pas
d'appel direct : le lien passe par le **module pandas**, partagé.

1. La fixture `valider` remplace l'attribut `read_sql_query` du module
   pandas par `espion` (`monkeypatch.setattr(pd, "read_sql_query", espion)`).
2. Le test appelle la tâche. Elle exécute `import pandas as pd` : Python
   ne recharge pas le module, il renvoie **le même objet** (celui de
   `sys.modules`), déjà modifié.
3. La tâche écrit `pd.read_sql_query(query, conn, params=...)` : Python
   cherche l'attribut à ce moment-là et trouve `espion`.
4. `espion` appelle la vraie fonction (gardée dans `original`), range le
   résultat dans `lus` et le renvoie : la tâche continue normalement.
5. Le test lit `lus` pour vérifier ce que la tâche a obtenu.

Détail dans [docs/script/test_sncf_services_gare.md](script/test_sncf_services_gare.md#11-tester-la-validation-métier-section-19).

**Comment garantir la cohérence de l'association PROPOSER ?** Quatre
cas, tous mesurés avec `scripts/verifier_modele.py` (preuve 22) :

| Cas | Garanti par | Mesure |
|---|---|---|
| Un couple désigne une gare ou un type inexistant (orphelin) | clé étrangère, refus à l'insertion | refusé : `FOREIGN KEY constraint failed` |
| On supprime une gare encore proposée | clé étrangère (`NO ACTION` par défaut) | refusé : `FOREIGN KEY constraint failed` |
| Une gare (ou un type) n'apparaît dans aucun couple : cardinalité minimale 1 du MCD violée | **aucune contrainte SQLite** ; construction (les gares viennent des faits) et requête de contrôle `LEFT JOIN … WHERE p.code_gare IS NULL` | accepté, puis détecté : `['ZZZ']` ; sur les données réelles : `[]` |
| Une connexion n'active pas `PRAGMA foreign_keys` | rien : la vérification est **désactivée par défaut**, connexion par connexion ; `PRAGMA foreign_key_check` retrouve les orphelins après coup | accepté, puis détecté : `('proposer', 253, 'gare', 1)` |

Reste le cas des couples **non observés**. Qu'un couple (gare, type)
soit absent de `proposer` est normal : la gare ne propose pas ce service
(sur 202 × 6 = 1 212 couples possibles, 252 existent). Le modèle suppose
que la source est complète : ce qui n'y figure pas n'existe pas. Il ne
peut donc pas distinguer « service absent » de « ligne perdue à
l'extraction ». Seul un contrôle de **volume** le peut, en comparant le
nombre de lignes chargées au `total_count` annoncé par l'API (Q15).

### Remarque de l'apprenant : table de jointure et dictionnaire de correspondance

Dans le projet du bloc 1, les tables avaient des **identifiants
techniques** (`id_agence`, `id_locale` : numéros attribués par la base).
Pour remplir la table de jointure, il fallait traduire chaque clé
naturelle (nom d'agence, référence de bien) en identifiant technique,
d'où les dictionnaires de correspondance (`dict_id_agence_maison`…).

Ici, pas de traduction : le modèle normalisé utilise les **clés
naturelles** comme clés primaires (trigramme, libellé du service). Une
ligne de la table brute contient déjà les deux clés du couple : elle
*est* une ligne de `proposer`. C'est ce que fait `verifier_modele.py` :
`INSERT INTO proposer SELECT station_code, service_type, snapshot_date
FROM tp.fact_services_gare`. La clé naturelle convient parce qu'elle
est stable et unique (bijection gare ↔ trigramme mesurée). Si l'on
passait à des identifiants techniques, le dictionnaire reviendrait, ou
une jointure SQL (`JOIN gare ON gare.code_gare = f.station_code`) qui
joue le même rôle.

## Section 20 — Définir les dépendances

### Ce qui a été fait

La fin du corps du DAG reprend le squelette de l'énoncé (noms
`total_count` et `database_path`) et complète le TODO par
`total_count >> raw_path`. Un test paramétré fige les tâches amont de
chacune des six tâches.

### Observations réelles

Dépendances lues dans le DAG chargé (`task.upstream_task_ids`) :

| Tâche | Tâches amont, avec `>>` | Sans la ligne `>>` |
|---|---|---|
| `check_api` | — | — |
| `extract_services` | `check_api` | **aucune** |
| `transform_services` | `extract_services` | `extract_services` |
| `check_quality` | `transform_services` | `transform_services` |
| `load_sqlite` | `check_quality` | `check_quality` |
| `validate_business_result` | `load_sqlite` | `load_sqlite` |

La colonne « sans » a été mesurée sur une copie du DAG, dans un dossier
temporaire. Airflow, en analysant le fichier dans le conteneur
(`airflow dags show`), trouve les cinq arêtes attendues (preuve 26).

### Q21 — Quelles dépendances Airflow déduit-il automatiquement grâce aux arguments et valeurs de retour ? Laquelle devez-vous ajouter explicitement ?

**Déduites** : les quatre où le retour d'une tâche est passé en argument
à la suivante.

- `extract_services → transform_services` (via `raw_path`) ;
- `transform_services → check_quality` (via `clean_path`) ;
- `check_quality → load_sqlite` (via `checked_path`) ;
- `load_sqlite → validate_business_result` (via `database_path`).

Dans le corps du DAG, appeler une tâche ne l'exécute pas : l'appel
renvoie une **référence** (`XComArg`) vers son futur retour. Quand cette
référence est passée à une autre tâche, Airflow en déduit deux choses :
la tâche consommatrice attend la productrice, et elle recevra la vraie
valeur, lue dans l'XCom au moment de l'exécution.

Le schéma ci-dessous suit ce chemin. La figure 22 du rapport le
reprend. Les appels ont été relevés dans les journaux de l'api-server,
pour le run du 17/12 à 14:34 (ajout à la relecture de la section 21).

```text
1. ANALYSE (DAG processor, avant tout run : aucune tâche ne s'exécute)
   raw_path = extract_services()             → XComArg « retour de extract_services »
   clean_path = transform_services(raw_path) → arête extract_services → transform_services

2. EXÉCUTION D'UN RUN
 worker               api-server              PostgreSQL       scheduler       worker
 extract_services     (API d'exécution)       table xcom                       transform_services
   │ return chemin       │                       │                 │                 │
   ├─ POST /execution/xcoms/…/extract_services/return_value        │                 │
   │                     ├─ écrit la ligne ─────►│                 │                 │
   ├─ tâche success ────────────────────────────────────────────────►                 │
   │                     │                       │                 ├─ amont OK : ───►│
   │                     │                       │                 │  met en file    │
   │                     ◄── GET /execution/xcoms/…/extract_services/return_value ───┤
   │                     ├─ lit la ligne ───────►│                 │                 │
   │                     ├── "/opt/airflow/data/services_gare_raw.json" ────────────►│
   │                     │                       │                 │   transform_services(raw_path="…")
```

- Le worker **n'écrit pas** lui-même dans PostgreSQL. Il passe par
  l'**API d'exécution** de l'api-server : `AIRFLOW__CORE__EXECUTION_API_SERVER_URL`
  vaut `http://airflow-apiserver:8080/execution/`. Tous les appels
  viennent de 172.20.0.4, l'adresse du conteneur `airflow-worker`.
- Relevé pour le run de 14:34 : 5 `POST`, un par tâche qui renvoie une
  valeur, et 4 `GET`, un par tâche aval. On ne trouve **aucun `GET`**
  sur l'XCom de `check_api`, puisque `total_count` n'est lu par personne.
  On ne trouve pas non plus de `POST` pour `validate_business_result`,
  qui renvoie `None`.
- La table `xcom` contient les 5 lignes, sous la clé `return_value` :
  `252` et quatre chemins de fichier.

**À ajouter** : `check_api → extract_services`. `extract_services` ne
prend pas `total_count` en argument, donc rien ne relie les deux tâches.
Mesuré : sans `total_count >> raw_path`, `extract_services` n'a aucune
tâche amont. Les deux tâches démarrent en parallèle, et l'extraction
s'exécute même si l'API est en échec. `>>` ajoute la dépendance **sans
transmettre de donnée**.

Conséquence : l'XCom `total_count` (252) est écrit, mais aucune tâche
ne le lit. Il pourrait servir au contrôle de volume identifié en Q15
(comparer le nombre de clés chargées au total annoncé), en le passant à
`check_quality`. La dépendance serait alors déduite, et `>>` deviendrait
inutile. Non fait : l'énoncé fixe la signature de `check_quality`.

## Section 21 — Vérifier puis déclencher le DAG

### Ce qui a été fait

- `airflow dags list` et `airflow dags list-import-errors` (preuve 27).
  Par défaut, la liste contient aussi les DAG d'exemple d'Airflow :
  `-B dags-folder` ne garde que nos deux DAG.
- Run manuel `manual__2026-12-17T13:04:38.815784+00:00`, déclenché à
  14:04:38, suivi par `airflow dags state` jusqu'à `success` (preuve 28).
  Le run par l'interface et la capture de la Graph View viennent
  compléter cette preuve.
- Logs des six tâches relus avec un nouveau script,
  `scripts/resumer_logs.py` (preuve 29).
- Essai d'un fichier de DAG cassé pour Q22 (preuve 30), supprimé
  ensuite.

### Observations réelles

| Tâche | Début → fin (Paris) | Message métier du log |
|---|---|---|
| `check_api` | 14:04:40 → 14:04:41 | L'API annonce 252 enregistrements |
| `extract_services` | 14:04:42 → 14:04:43 | Pages de 100, 100 et 52 lignes ; 252 lignes écrites |
| `transform_services` | 14:04:44 → 14:04:45 | 252 lignes lues, 0 doublon ; schéma du Parquet |
| `check_quality` | 14:04:46 → 14:04:47 | Les 5 contrôles `OK` |
| `load_sqlite` | 14:04:47 → 14:04:48 | 252 faits, 202 gares, 6 types |
| `validate_business_result` | 14:04:48 → 14:04:49 | Top 10, Gare de Lyon et Nîmes en tête |

- Le run complet dure **10,5 s**, du déclenchement à la fin de la
  dernière tâche. Chaque tâche ne commence qu'après la fin
  de sa tâche amont : c'est la chaîne de la section 20.
- Les trois fichiers de `data/` ont été réécrits à 14:04, et chacun a un
  **nouvel inode** (par exemple 88628 → 472498 pour la base). On voit
  ainsi l'écriture atomique : un fichier temporaire est écrit, puis
  renommé pour remplacer l'ancien.
- Les trois tables de la base ont les **mêmes empreintes** qu'au run de
  11:48 (`a7b8f23dc5c0091b`, `184037bcc062390a`, `e5488270dbaf3d37`) :
  relancer le DAG le même jour donne la même base.
- Dans les logs, 14 événements sur 109 viennent de notre code. Les
  autres sont produits par Airflow (états, bundles, `print` internes).
  Notre logger y apparaît sous le nom
  `unusual_prefix_<empreinte>_sncf_services_gare`, celui sous lequel
  Airflow importe le fichier du DAG.

### Run déclenché depuis l'interface

Run `manual__2026-12-17T13:34:25.814964+00:00`, déclenché par
l'utilisateur `airflow` avec le bouton **Déclencher**. Il réussit en
6,6 s selon l'interface. Les six tâches sont en succès, la base garde
les trois mêmes empreintes, et les fichiers de `data/` ont de nouveaux
inodes. Le log de `validate_business_result` ouvert dans l'interface
montre le top 10. Captures : `s21_graph_view.png` (**livrable** :
Graph View, six tâches en succès), `s21_run_interface.png` (Grid View et
liste des tâches) et `s21_log_validate.png` (log dans l'interface).

**Anomalie observée : des horodatages qui reculent.** Dans la liste des
tâches, `check_quality` n'a pas de durée. En ligne de commande, la tâche
commence à 13:34:32.16 et finit à 13:34:30.58 (UTC), donc **avant**
d'avoir commencé. Elle aurait aussi fini avant `transform_services`, dont
elle dépend. Son log le confirme : la première ligne est horodatée
13:34:32.17 et la dernière 13:34:30.59. L'horloge a donc reculé
d'environ 1,6 s **à l'intérieur d'un seul processus**.

Ce n'est pas une faute de dépendance. C'est l'horloge de la machine
virtuelle WSL qui est recalée en arrière quand elle se resynchronise
avec Windows. Les conteneurs Docker partagent cette horloge.
`dmesg | grep "Time jumped backwards"` compte 12 reculs depuis le
démarrage du 17/12. L'ordre réel est garanti autrement : `check_quality`
lit le Parquet écrit par `transform_services` (dépendance par XCom), et
`load_sqlite` n'est planifiée qu'après le succès de `check_quality`.

Conséquence : sur ce poste, durées et horodatages ne sont fiables qu'à
quelques secondes près, et une durée peut sortir négative. En
production, un serveur synchronisé en continu par NTP corrige l'horloge
en douceur (*slew*) au lieu de la faire sauter.

### Q22 — Quel avantage apporte `airflow dags list-import-errors` par rapport à l'attente dans l'interface ?

L'interface affiche les erreurs d'import **qu'une fois enregistrées dans
la base de métadonnées**, c'est-à-dire après le passage du DAG
processor. Celui-ci ne cherche les nouveaux fichiers que toutes les
300 s (`refresh_interval`), et ne réanalyse un fichier connu qu'au bout
de 30 s au moins (`min_file_process_interval`). La commande en ligne,
elle, **analyse les fichiers à la demande** avec l'option `-l` (*local*).

Mesuré avec un fichier qui importe un module inexistant (preuve 30) :

| Moyen | Erreur visible après |
|---|---|
| `list-import-errors -l` (analyse sur le moment) | **7 s**, le temps de la commande, avec la trace complète (`ModuleNotFoundError`, ligne 3) |
| `list-import-errors` sans `-l` (base), donc aussi l'interface | **119 s** : « No data found » jusque-là |
| Après suppression du fichier, l'erreur reste en base | **299 s**, environ le `refresh_interval` : l'interface montre une erreur **périmée** pendant ce temps |

Autres avantages :

- **Le diagnostic complet** : la trace d'appels entière (fichier, ligne,
  exception) dans le terminal où l'on vient de modifier le code, sans
  changer de fenêtre ni rafraîchir une page.
- **Utilisable dans un script** : avec une erreur, `-l` renvoie le
  **code de sortie 1** (mesuré). Une CI, ou un contrôle avant
  déploiement, peut donc bloquer un DAG cassé avant qu'il n'atteigne
  l'ordonnanceur. `-o json` donne une sortie lisible par un programme.
- **Une réponse explicite** : « No data found » dit « aucune erreur ».
  Dans l'interface, un DAG absent peut aussi vouloir dire « pas encore
  analysé ».

Une limite constatée : par défaut (`dag_discovery_safe_mode`), Airflow
ignore un fichier qui ne contient pas les mots `airflow` et `dag`. Mon
premier fichier cassé, sans le mot « airflow », n'a été signalé **ni
par la commande ni par l'interface**. L'absence d'erreur ne prouve donc
pas qu'un fichier a été lu : `airflow dags list` doit aussi montrer le
DAG attendu.

## Section 22 — Provoquer et diagnostiquer un échec

### Ce qui a été fait

1. **Règle faussée temporairement** : `station_code_format` exige 4
   lettres (`[A-Z]{4}`) au lieu de 3. Cette version n'a jamais été
   commitée. Avant de déclencher, j'ai attendu que le code fautif soit
   enregistré en base (table `dag_code`).
2. **Run déclenché** : `manual__2026-12-17T14:14:42.643743+00:00`, à
   15:14:42.
3. **Diagnostic** : Graph View (captures `s22_echec_graph_view.png` et
   `s22_echec_log.png`), états des tâches (preuve 31), exception
   retrouvée par `scripts/resumer_logs.py` (preuve 32).
4. **Règle rétablie** : `git checkout`, le fichier est identique à la
   version commitée. Le code corrigé a été rechargé à 15:19:25.
5. **Relance de `check_quality` et de ses tâches aval** depuis
   l'interface (bouton ↻ « Réinitialiser », raccourci Maj + C), avec
   seulement les 3 tâches cochées (captures `s22_clear_*.png`). Résultat
   vérifié en ligne de commande (preuve 33) et dans la Graph View
   (`s22_relance_graph_view.png`).

### Observations réelles

**L'échec.**

| Tâche | État | Tentatives |
|---|---|---|
| `check_api`, `extract_services`, `transform_services` | `success` | 1 |
| `check_quality` | `failed` | **3**, à 15:14:47, 15:16:49 et 15:18:50 |
| `load_sqlite`, `validate_business_result` | `upstream_failed` (« Échec en amont ») | **0** : aucun fichier de log |

- Les trois tentatives s'expliquent par `retries: 2` et
  `retry_delay: 2 min` (section 13). Le run n'échoue qu'au bout de 4 min
  09 s. Les trois tentatives donnent **le même résultat**, car les
  données n'ont pas changé :
  `ValueError: Contrôles en échec : ['station_code_format']`, levée
  ligne 273 (`raise` de `check_quality`). Les contrôles réussis restent
  journalisés (`OK - …`), ainsi que celui en échec (`ECHEC -
  station_code_format`).
- **La base est intacte** : même inode (472142), dernière modification
  à 14:34:31, c'est-à-dire au run précédent.
- **Pas de nouvelle version du DAG** : modifier le corps d'une tâche
  sans toucher au graphe laisse le DAG en v7. Seul le code source
  enregistré pour cette version est remplacé.

**La relance depuis `check_quality`.**

- La fenêtre « Réinitialiser » propose « En amont », « En aval »,
  « Passé », « Futur » et « Réinitialiser uniquement les tâches
  échouées ». « En amont » + « En aval » ajoute les 6 tâches, « En
  amont » seul en ajoute 4. Une case par tâche permet ensuite d'affiner
  la sélection : on a gardé les 3 tâches voulues.
- **Même run**, et les trois tâches amont n'ont pas été relancées :
  mêmes horaires (14:14 UTC), un seul log chacune. Le JSON brut (15:14:44)
  et le Parquet (15:14:46) n'ont pas été réécrits, donc **l'API n'a pas
  été rappelée**.
- `check_quality` passe à l'**essai 4** (`attempt=4.log`), en succès. Les
  deux tâches aval s'exécutent pour la première fois (`attempt=1.log`).
- Premier appel de la relance, d'après les journaux de l'api-server :
  `GET /execution/xcoms/…/transform_services/return_value`. L'XCom écrit
  18 minutes plus tôt par le run en échec est **réutilisé**.
- La base est réécrite (nouvel inode 472670, 15:33:15) avec les **mêmes
  empreintes** qu'avant.
- La relance (3 tâches) dure **3,4 s**, de 14:33:12.8 à 14:33:16.2 UTC.

### Q23 — Pourquoi la tâche de chargement ne doit-elle pas s'exécuter lorsque la qualité échoue ?

Parce que `check_quality` est la **barrière** qui protège la base. Si
`load_sqlite` s'exécutait quand même :

- **la dernière bonne base serait détruite** : le chargement *remplace*
  les tables (`if_exists="replace"`, Q19). Des données non conformes
  (codes de gare invalides, doublons de clé, jeu vide) effaceraient les
  données valides de la veille, sans possibilité de retour ;
- **les utilisateurs liraient des données fausses** sans le savoir. La
  base est le livrable : un tableau de bord ou une analyse s'appuierait
  sur des agrégats faux (par exemple un doublon compté deux fois dans
  `service_count`) ;
- **le run pourrait finir vert** : `validate_business_result` ne vérifie
  qu'un classement, pas la conformité. L'erreur passerait alors
  inaperçue.

Mesuré : `load_sqlite` est restée en `upstream_failed`, sans aucun log,
et la base a gardé son inode et sa date (14:34:31). C'est le
comportement par défaut d'Airflow (`trigger_rule="all_success"`) : une
tâche ne démarre que si **toutes** ses tâches amont ont réussi.
L'exception levée par `check_quality` (Q18) suffit donc à protéger la
base. L'échec reste visible : tâche rouge, exception dans le log, et
l'alerte pourra être branchée ensuite.

### Q24 — Quelle différence observez-vous entre relancer tout le DAG et relancer à partir de la tâche en échec ?

| | Tout le DAG (nouveau run, par exemple 14:04) | À partir de `check_quality` (Clear + aval) |
|---|---|---|
| Run | **nouveau** `run_id` | **le même** run, qui repasse de `failed` à `success` |
| Tâches exécutées | 6 | 3 (`check_quality`, `load_sqlite`, `validate_business_result`) |
| Appel à l'API | oui (3 pages) | **non** |
| Fichiers JSON et Parquet | réécrits | **ceux du run en échec**, relus |
| Entrées des tâches | XCom produits dans ce run | XCom **existants** de `transform_services` (`GET` mesuré) |
| Tentatives | `attempt=1` partout | `check_quality` passe à l'essai **4**, l'historique des échecs reste consultable |
| Données | photographie **actuelle** de l'API | photographie **du moment de l'échec** |
| Durée mesurée | 10,5 s | 3,4 s |
| Code exécuté | code actuel | code actuel aussi (règle corrigée, DAG toujours en v7) |

Relancer à partir de la tâche en échec est **plus rapide et plus
sobre** : on ne refait pas ce qui a réussi, on ne sollicite pas l'API,
et l'historique du run garde la trace de l'incident et de sa correction.
C'est le bon choix quand la cause est dans le code ou la règle, et que
les données d'entrée sont bonnes.

Relancer tout le DAG est préférable quand **les données elles-mêmes**
sont en cause (API incomplète ou en panne au moment du run), ou quand on
veut la photographie du jour.

**Limite constatée** : la relance relit les fichiers par leur chemin,
et ces chemins sont **fixes** (`services_gare_raw.json`,
`services_gare_clean.parquet`). Si un autre run était passé entre
l'échec et la relance, il aurait réécrit le Parquet. `check_quality`
aurait alors contrôlé les données de l'autre run sous l'identité du
premier. L'XCom transmet un **chemin**, pas le contenu. Des noms de
fichier propres à chaque run (par exemple avec la date du run) lèveraient
cette ambiguïté.

### Alternative documentée : `AirflowFailException` (non appliquée)

Décision du 17/12 : le DAG garde la `ValueError` de l'énoncé, et
l'alternative est documentée avec son code et son test.

Mesuré sur une copie temporaire du DAG, supprimée ensuite (preuve 34) :
avec `AirflowFailException`, `check_quality` échoue en **une seule
tentative**, et le run échoue en **6 s** au lieu de 4 min 09 s. Les
tâches aval sont en `upstream_failed` comme avant, avec le même message.
Les relances (`retries: 2`) restent disponibles pour les erreurs
passagères des autres tâches. Les 2 tests de l'alternative passent. En
revanche, 9 tests actuels attendent une `ValueError`, dont
`AirflowFailException` n'hérite pas : il faudrait les adapter. Le
détail est dans [docs/script/sncf_services_gare.md](script/sncf_services_gare.md),
section 22.

## Section 23 — Ajouter une exécution quotidienne

### Ce qui a été fait

`schedule=None` remplacé par `schedule="0 7 * * *"` dans le `@dag`. Le
reste est inchangé : `start_date` en heure de Paris, `catchup=False`. Le
test de planification vérifie désormais le cron. Deux nouveaux tests
vérifient le type de planning, son fuseau et le prochain run, l'hiver
comme l'été (49 tests). Le script `scripts/comparer_plannings.py`
compare les deux lectures possibles du cron par Airflow.

### Observations réelles

- **Ce que retient le scheduler** (table `dag`, preuve 35) : prochain
  run le **18/12/2026 à 06:00 UTC, soit 07:00 CET**. Son intervalle de
  données va de 06:00 à 06:00 : il est **vide**.
- **Fuseau** : le cron est lu dans le fuseau du DAG, Europe/Paris,
  hérité du `start_date`. Le fuseau par défaut d'Airflow (`utc`) ne
  compte pas ici. Calculé pour l'été : 07:00 CEST = **05:00 UTC**. Le
  changement d'heure est donc géré sans rien écrire.
- **Rattrapage limité au dernier déclenchement manqué** (corrigé en
  section 24, preuve 39). J'avais d'abord écrit qu'aucun run n'était
  créé pour 7 h ce matin : c'était faux, faute d'avoir lu toute la
  liste des runs (`head -4`). Mesuré : dès l'activation du planning,
  vers 16:24, le scheduler a créé `scheduled__2026-12-17T06:00:00+00:00`
  (le déclenchement de 07:00 Paris, manqué) et l'a exécuté de 16:24:46
  à 16:24:53, avec succès. `catchup=False` ne supprime donc pas tout
  rattrapage : il évite les runs du 01/01 au 16/12 et ne garde que le
  plus récent. La base a été réécrite (inode 472670 → 321432), avec le
  même contenu que le run de 14:34.
- **Type de planning** : dans cette installation,
  `scheduler.create_cron_data_intervals` vaut `False`, le défaut
  d'Airflow 3. La chaîne cron devient donc un **`CronTriggerTimetable`**
  (déclencheur), et non un `CronDataIntervalTimetable` comme en
  Airflow 2.

### Q25 — À quoi correspond chaque partie de l'expression `0 7 * * *` ?

Une expression cron a 5 champs, lus de gauche à droite :

| Champ | Valeur | Sens |
|---|---|---|
| minute (0-59) | `0` | à la minute 0 |
| heure (0-23) | `7` | à 7 h |
| jour du mois (1-31) | `*` | tous les jours du mois |
| mois (1-12) | `*` | tous les mois |
| jour de la semaine (0-6, 0 = dimanche) | `*` | tous les jours de la semaine |

Soit **chaque jour à 07:00**. L'heure est celle du fuseau du DAG
(Europe/Paris, celui du `start_date`). Mesuré : 06:00 UTC l'hiver et
05:00 UTC l'été, toujours 07:00 à Paris.

### Q26 — Quelle différence existe entre l'heure de déclenchement et l'intervalle de données traité par un DAG planifié ?

- L'**heure de déclenchement** est le moment où le run démarre.
- L'**intervalle de données** est la période de données que ce run est
  censé traiter.

Ce sont deux choses distinctes, et Airflow peut les relier de deux
façons. Calculé par `scripts/comparer_plannings.py` (preuve 36), à
partir du 17/12 à 17:00 :

| | Airflow 3 par défaut (`CronTriggerTimetable`, notre DAG) | Airflow 2 (`CronDataIntervalTimetable`) |
|---|---|---|
| Premier run | 18/12 à 07:00 | **19/12** à 07:00 |
| Intervalle de ce run | 18/12 07:00 → 18/12 07:00 (**vide**) | **18/12 07:00 → 19/12 07:00** (la journée écoulée) |
| Date logique (`logical_date`) | l'heure du déclenchement | le **début** de l'intervalle (18/12), donc la veille du déclenchement |

- **En Airflow 2**, un run quotidien part à la **fin** de la période
  qu'il traite. Le run « du 18/12 » s'exécute le 19/12 à 7 h, une fois
  la journée complète. Source classique de confusion : la date affichée
  du run est la veille de son exécution.
- **En Airflow 3** (par défaut), un cron est un simple **déclencheur** :
  le run part à 7 h et n'a pas d'intervalle. Pour retrouver l'ancien
  comportement, il faut écrire
  `schedule=CronDataIntervalTimetable("0 7 * * *", timezone="Europe/Paris")`,
  ou passer `create_cron_data_intervals` à `True`.

**Pour notre pipeline**, la lecture « déclencheur » est la bonne. L'API
ne fournit pas des événements datés à découper par période, mais l'état
**actuel** des services en gare : chaque run prend une photographie,
datée par `snapshot_date`. Il n'y a pas d'intervalle à traiter.

Une nuance : `snapshot_date` est calculée au moment de la
transformation (`pd.Timestamp.now`), et non à partir du run. Une tâche
relancée un autre jour daterait la photographie du jour de la relance,
alors que les données ont été extraites la veille. Lire la date du run
dans le contexte d'Airflow (`logical_date`) rendrait la date stable.
Non modifié ici : l'énoncé ne le demande pas.

## Section 24 — Tester les retries

**Manipulation** (temporaire, jamais commitée) : l'hôte de `API_URL` a
été remplacé par `ressources.data.sncf.invalid`. Le domaine de premier
niveau `.invalid` est réservé (RFC 2606) : il ne se résout jamais, ce
que confirme `getent hosts` (code 2). Le `git diff` a été relu avant le
déclenchement, et le code chargé vérifié dans `dag_code` après
`airflow dags reserialize`. Le DAG a ensuite été restauré par
`git checkout`, et le rechargement vérifié (plus aucune occurrence de
`sncf.invalid` dans `dag_code`).

**Run observé** : `manual__2026-12-17T15:54:17.166939+00:00`, déclenché
à 16:54:17. États relevés dans `task_instance` (preuve 37) :

| Heure (Paris) | `check_api` | Tâches en aval | Run |
|---|---|---|---|
| 16:54:18 | `queued`, tentative 1 | `none` | `running` |
| 16:54:23 | `up_for_retry`, tentative 1 échouée | `none` | `running` |
| 16:56:18 | `up_for_retry`, tentative 2 échouée | `none` | `running` |
| 16:58:19 | `failed`, tentative 3 échouée | `none` | `running` |
| 16:58:23 | `failed` | les 5 en `upstream_failed` | `running` |
| 16:58:27 | `failed` | `upstream_failed` | **`failed`** |

- **Trois tentatives**, soit la première plus `retries: 2`, espacées de
  `retry_delay` (2 min) : 16:54:18, 16:56:18, 16:58:19. Entre deux, la
  tâche est en **`up_for_retry`** : elle a échoué, mais une tentative
  reste à faire. Elle ne passe en `failed` qu'après la dernière.
- **Chaque tentative échoue en moins d'une seconde** (0,3 s pour la
  troisième) : la résolution DNS échoue tout de suite, le `timeout` de
  la requête n'entre pas en jeu. L'essentiel des 4 min 10 s du run est
  donc de l'attente.
- **La même erreur trois fois** (preuve 38, `scripts/resumer_logs.py`) :
  `ConnectionError` ← `MaxRetryError` ← `NameResolutionError` ←
  `gaierror: [Errno -2] Name or service not known`. Rien ne change d'une
  tentative à l'autre.
- **Aucune tâche aval ne démarre** : les cinq passent en
  `upstream_failed` (règle de déclenchement `all_success`), sans
  journal. La base n'est pas touchée : même inode (321432) avant et
  après.

**Correction de la section 23.** En relevant les runs pour ce test, j'ai
trouvé un run `scheduled__2026-12-17T06:00:00+00:00`, exécuté avec
succès de 16:24:46 à 16:24:53 (preuve 39). C'est le rattrapage du
déclenchement de 07:00 du jour, créé dès l'activation du planning.
L'observation « aucun run n'a été créé pour 7 h ce matin » de la section
23 était donc fausse ; elle est corrigée.

### Q27 — Un retry est-il adapté à une panne réseau temporaire ? Est-il adapté à une colonne mal nommée dans le code ? Justifiez.

**Panne réseau temporaire : oui.** C'est précisément le cas visé. Une
coupure brève, un DNS qui hésite, un serveur qui répond 503 ou un délai
dépassé peuvent disparaître d'eux-mêmes. La tentative suivante, quelques
minutes plus tard, a de bonnes chances de réussir, sans intervention
humaine ni run manqué. Deux conditions :

- **Un délai adapté à la durée de la panne.** Deux minutes suffisent
  pour un incident bref. Pour une panne plus longue, on peut allonger
  `retry_delay` ou espacer les tentatives de plus en plus. En Airflow
  3.3.2, `retry_exponential_backoff` est un **multiplicateur** (`float`,
  `0` par défaut, soit un délai constant) : avec `2.0`, le délai double
  à chaque tentative, dans la limite de `max_retry_delay`. Vérifié dans
  la signature et la docstring de `BaseOperator` du conteneur.
- **Une tâche rejouable sans effet de bord.** C'est le cas ici :
  `check_api` et `extract_services` ne font que lire, et `load_sqlite`
  remplace la base de façon atomique.

Notre test le montre aussi par l'absurde : une URL invalide n'est **pas**
une panne temporaire, c'est une erreur de configuration. Les trois
tentatives ont donné la même erreur, et le retry n'a fait que retarder
l'échec de 4 minutes.

**Colonne mal nommée : non.** C'est une erreur **déterministe** du code
: le même code sur les mêmes données lève la même exception à chaque
tentative. En section 22, une règle de qualité faussée a échoué trois
fois de suite de la même façon, et l'échec n'a été connu qu'au bout de
4 min 09 s. Le retry ne corrige rien, il retarde l'alerte et occupe un
créneau du worker. La bonne réponse est en amont :

- **un test unitaire** qui attrape l'erreur avant le déploiement : ici,
  `test_transform_services_echoue_si_une_colonne_manque` vérifie qu'une
  colonne absente lève un `KeyError` nommant la colonne ;
- **un échec immédiat** si l'erreur survient quand même en production :
  `AirflowFailException` arrête la tâche sans retry (section 22 :
  1 tentative, échec en 6 s au lieu de 4 min 09 s).

**En résumé** : le retry traite les erreurs **transitoires**, qui
dépendent du moment. Il est inutile pour les erreurs **déterministes**,
qui dépendent du code ou des données, et qu'il faut corriger.

## Section 25 — Questions métier finales

Les cinq questions sont traitées en SQL par
`scripts/questions_metier.py` ([explication](script/questions_metier.md)),
qui ouvre la base en lecture seule. Résultats sur la photographie du
17/12/2026 (preuves 40 et 41) : 252 lignes de faits, 202 gares, 6 types de
service.

**Ce que dit la source sur les types.** La fiche du jeu de données
(métadonnées de l'API) décrit « Power & Station » comme des **vélos pour
recharger son smartphone ou sa tablette**. Elle cite aussi un « Playing
Wall » (jukebox digital), **absent** des données, et ne décrit ni
« Work & Station » ni « Rechargement portables et tablettes ». Les
données n'ont que trois champs : type, nom de la gare, trigramme.

### Quelles sont les dix gares qui proposent le plus de services ?

| Rang | Gares | Services |
|---|---|---|
| 1 | Gare de Lyon, Nîmes | 4 |
| 3 | Aéroport Charles de Gaulle 2 TGV, Champagne-Ardenne TGV, Monaco, Montpellier Sud de France, Nantes, Nîmes Pont-du-Gard | 3 |
| 9 | **32 gares** à égalité (Aix-en-Provence TGV, Bordeaux Saint-Jean, Lyon Part Dieu, Toulouse Matabiau…) | 2 |

**Il n'y a pas de « dix premières » au sens strict** : 8 gares se
détachent, puis 32 sont à égalité pour les places 9 et 10. Le classement
utilise `RANK()`, qui donne le même rang aux ex æquo, au lieu d'un
`LIMIT 10` qui en garderait deux au hasard de l'ordre des lignes (déjà
constaté en section 19). Distribution complète : 2 gares à 4 services,
6 à 3, 32 à 2, **162 à 1** (80 %).

### Quels types de services sont les plus fréquents ?

| Type | Gares équipées | Part des 202 gares |
|---|---|---|
| Work & Station | 90 | 44,6 % |
| Piano en libre service | 69 | 34,2 % |
| Rechargement portables et tablettes | 54 | 26,7 % |
| Distributeur d'Histoires Courtes | 35 | 17,3 % |
| Baby-foot | 3 | 1,5 % |
| Power & Station | 1 | 0,5 % |

Quatre services sont répandus, deux sont anecdotiques. Ici, le nombre
de services d'un type et le nombre de gares qui l'offrent sont égaux :
une gare n'a jamais deux fois le même type (clé gare × type unique,
section 16).

### Quelles gares offrent la plus grande diversité de services ?

Les mêmes que pour la première question, dans le même ordre :
`service_count` et `service_type_count` sont égaux dans **toutes** les
gares (0 écart mesuré), pour la même raison d'unicité. Avec les types :

- **Gare de Lyon** et **Nîmes** (4) : Distributeur d'Histoires Courtes,
  Piano, Rechargement, Work & Station ;
- **Monaco** (3) : Baby-foot, Piano, Rechargement ;
- **Montpellier Sud de France** (3) : Piano, Rechargement, Work &
  Station ;
- **Aéroport CDG 2 TGV, Champagne-Ardenne TGV, Nantes, Nîmes
  Pont-du-Gard** (3) : Distributeur, Piano, Rechargement.

Les 8 gares les plus diversifiées ont **toutes** un piano et une
recharge.

Les deux questions ne se distingueraient que si une gare pouvait avoir
plusieurs exemplaires d'un même service (deux pianos, par exemple).
Les données ne le disent pas : elles indiquent la **présence** d'un
service, pas le nombre d'équipements.

Erreur faite puis corrigée à la mise au point : j'avais d'abord calculé
le rang **après** la jointure avec les faits. Chaque gare y compte
autant de lignes que de types, ce qui envoyait les gares à 3 types au
rang 9 au lieu de 3. Le rang est désormais calculé sur l'agrégat, avant
la jointure. Un test reproduit le piège : avec l'ancienne requête, il
échoue (`[(1, 'DDD'), (5, 'AAA')]` au lieu de `[(1, 'DDD'), (2, 'AAA')]`).

### Combien de gares proposent une solution de recharge ?

**55 gares** : 54 ont « Rechargement portables et tablettes », 1 a
« Power & Station » (Rouen Rive Droite), et aucune n'a les deux. La
requête compte les gares distinctes (`COUNT(DISTINCT station_code)`),
pour ne pas compter deux fois une gare qui aurait les deux services.

« Work & Station » n'est **pas compté**. Le nom évoque un espace de
travail, probablement avec des prises, mais ni la fiche ni les données
ne le disent. Avec lui, le total monterait à 140 gares (mesuré : 90 + 55,
moins 5 gares qui ont les deux). Choix validé le
17/12 : Work & Station désigne plutôt la possibilité de **travailler** en
gare (par exemple en salle d'attente), pas une recharge. Source
consultée par l'apprenant, qui va dans ce sens : la page « Travailler »
de SNCF Gares & Connexions
(<https://www.garesetconnexions.sncf/fr/vos-gares-services/gagner-du-temps/travailler>)
; le site refuse les lectures automatisées (HTTP 403), elle n'a donc pas
pu être relue ici.

### Quels services semblent concentrés dans un petit nombre de gares ?

- **En nombre de gares** : Power & Station (1 gare, Rouen Rive Droite)
  et Baby-foot (3 gares : Besançon Franche-Comté TGV, Calais-Fréthun,
  Monaco). Ce sont des services rares, peut-être des expérimentations.
- **En type de gare** : les services rares se trouvent **uniquement**
  dans des gares qui en ont déjà d'autres. Part des implantations situées
  dans une gare à plusieurs services :

| Type | Seul dans sa gare | Avec d'autres | Part avec d'autres |
|---|---|---|---|
| Power & Station | 0 | 1 | 100 % |
| Baby-foot | 0 | 3 | 100 % |
| Distributeur d'Histoires Courtes | 12 | 23 | 65,7 % |
| Piano en libre service | 36 | 33 | 47,8 % |
| Rechargement portables et tablettes | 34 | 20 | 37,0 % |
| Work & Station | 80 | 10 | 11,1 % |

Les 40 gares à plusieurs services (20 % des gares) regroupent 90 des
252 services (36 %). À l'inverse, Work & Station, le plus répandu, est
presque toujours le seul service de sa gare : il sert de premier
équipement.

**Limite** : sans fréquentation ni taille des gares, on ne peut pas dire
si cette concentration suit le trafic. Ce n'est qu'une hypothèse : les
gares les mieux dotées sont des gares TGV ou de grandes villes.

### Q28 — Pourquoi le nombre de lignes de `fact_services_gare` ne correspond-il pas au nombre de lignes de `agg_services_par_gare` ?

Parce que les deux tables n'ont pas le même **grain** :

- `fact_services_gare` a une ligne par couple **(gare, type de
  service)** : 252 lignes, autant que de couples distincts ;
- `agg_services_par_gare` a une ligne par **gare** : 202 lignes. Une gare
  qui propose 3 services a 3 lignes dans les faits et 1 dans
  l'agrégat.

Les deux tables se raccordent par la somme : `SUM(service_count)` de
l'agrégat vaut **252**, le nombre de lignes des faits (mesuré, preuve
41, et vérifié par `scripts/inspecter_base.py` depuis la section 18).
L'écart de 50 lignes correspond aux services « en plus » des 40 gares
multiservices : 90 services pour 40 gares.

Un nombre de lignes égal serait d'ailleurs suspect : il voudrait dire
que chaque gare n'a qu'un service, ou que l'agrégation n'a rien
regroupé.

### Q29 — Quelle métrique présenteriez-vous à un responsable des services en gare ? Expliquez votre choix.

**Le taux de couverture par type de service** : la part des gares
équipées de chaque service (Work & Station 44,6 %, piano 34,2 %,
recharge 26,7 %…).

- **Il se lit sans explication** : « un piano dans une gare sur trois ».
- **Il répond à une décision** : où et quoi déployer. Un service peu
  présent est soit une expérimentation à évaluer (Power & Station,
  1 gare), soit un manque à combler.
- **Il se suit dans le temps** : le DAG produit une photographie par
  jour. En conservant l'historique, le taux montrerait les déploiements
  et les retraits.
- **Il se calcule directement** à partir de `agg_services_par_type`,
  sans retraitement.

En complément, je montrerais la **répartition des gares par nombre de
services** (80 % n'en ont qu'un), qui situe l'offre globale.

Deux précautions à présenter avec la métrique :

- **Le dénominateur n'est pas le réseau entier.** La source ne liste que
  les 202 gares qui ont au moins un service : les gares sans service n'y
  figurent pas. 44,6 % se lit donc « des gares équipées », pas « des
  gares de France ». Un référentiel complet des gares serait nécessaire
  pour un vrai taux national.
- **Une présence n'est pas un usage.** Les données disent qu'un service
  existe, pas s'il est utilisé ni s'il fonctionne. Pour juger de son
  intérêt, il faudrait des données de fréquentation ou d'utilisation.

## Section 26 — Bilan et recul

### Q30 — Décrivez en cinq phrases le rôle d'Airflow dans ce pipeline.

1. Airflow **déclenche** le pipeline chaque jour à 7 h, heure de Paris,
   sans intervention (`schedule="0 7 * * *"`, section 23).
2. Il **ordonne** les six tâches selon leurs dépendances, déduites des
   arguments passés entre tâches, et n'exécute une tâche que si les
   précédentes ont réussi : un contrôle qualité en échec bloque le
   chargement (section 22).
3. Il **exécute** chaque tâche sur un worker Celery et lui transmet, par
   XCom, de petites valeurs : un entier et des chemins de fichiers.
4. Il **relance** automatiquement une tâche en échec (2 nouvelles
   tentatives à 2 min d'intervalle) et permet de relancer à la main à
   partir d'une tâche, dans le même run (sections 22 et 24).
5. Il **trace** tout ce qui se passe : état de chaque tâche, tentatives,
   journaux et durées, consultables dans l'interface et dans sa base de
   métadonnées.

Ce qu'Airflow ne fait **pas** : il ne transforme aucune donnée lui-même.
Le nettoyage, les contrôles et le chargement sont du code Python
ordinaire (pandas, SQLite) qu'il se contente d'appeler.

### Q31 — Quelles parties du code relèvent de la logique métier et quelles parties relèvent de l'orchestration ?

Dans `dags/sncf_services_gare.py` :

| Orchestration (Airflow) | Logique métier (Python ordinaire) |
|---|---|
| Le décorateur `@dag` : `schedule`, `start_date`, `catchup`, `default_args` (retries, délai), tags | Les constantes de la source : `API_URL`, `PAGE_SIZE`, `PAGE_COUNT`, `ORDER_BY` |
| Les décorateurs `@task` | La pagination et l'écriture du brut (`extract_services`) |
| Le câblage en fin de DAG : appels qui créent les dépendances, `total_count >> raw_path` | Le nettoyage, le renommage, la clé métier `BUSINESS_KEY`, `snapshot_date` (`transform_services`) |
| Le passage des chemins par XCom (valeurs de retour) | Les règles de qualité (`check_quality`) |
| Le choix de lever une exception pour faire échouer une tâche | Les agrégats et le chargement SQLite (`load_sqlite`), la requête du top 10 (`validate_business_result`) |

**Ce qui est mélangé** : la logique métier est écrite **dans** les
fonctions décorées par `@task`. Pour la tester, il faut passer par
`dag.get_task("…").python_callable`, donc importer Airflow (section 13).
En production, je la sortirais dans un module Python sans Airflow
(`sncf/transformation.py`, par exemple), appelé par des tâches de
quelques lignes. Le métier se testerait seul, et le DAG ne garderait que
l'orchestration.

### Q32 — Pourquoi les DataFrames ne sont-ils pas échangés directement avec XCom ?

Parce qu'un XCom est rangé dans la **base de métadonnées** d'Airflow
(table `xcom` de PostgreSQL ici), faite pour de petites valeurs de
pilotage, pas pour des données.

**Mesuré.** Ce n'est pas impossible en Airflow 3.3.2 : le sérialiseur
d'Airflow convertit un DataFrame (en Parquet, encodé en hexadécimal), et
l'aller-retour redonne un DataFrame identique. Mais :

| Ce qui passe par XCom | Taille de la valeur stockée |
|---|---|
| Nos XCom actuels (un entier, des chemins) | 3 à 47 caractères |
| Le DataFrame nettoyé de 252 lignes | **15 951 caractères**, soit environ 340 fois plus |

- **Le volume croît avec les données** et se répète à chaque run et à
  chaque tâche qui renvoie le DataFrame. Pour 252 lignes, c'est
  supportable ; pour des millions de lignes, la base de métadonnées
  grossirait vite et ralentirait le scheduler et l'interface.
- **La donnée est copiée** à chaque passage : écrite en base par une
  tâche, relue par la suivante, à travers l'API d'exécution
  (section 20). Un fichier n'est écrit qu'une fois.
- **Un fichier reste consultable** : on peut l'ouvrir, le relire, relancer
  une tâche à partir de lui (section 22) ou le donner à un autre outil.

Le choix du TP est donc le bon : les données vont dans des fichiers
(`data/`, volume partagé), et XCom ne transporte que leur chemin. Au-delà
d'une machine, ce rôle reviendrait à un stockage objet (S3, MinIO), ou à
un *backend* XCom personnalisé qui y range les gros objets.

### Q33 — Quelles tâches peuvent être relancées sans risque ? Lesquelles nécessitent une attention particulière ?

**Sans risque** :

- `check_api` et `validate_business_result` : elles ne font que **lire**
  (l'API, la base).
- `check_quality` : elle lit le Parquet et lève une exception ou non ;
  elle ne modifie rien.

**Avec attention** :

- `extract_services` : la relance est techniquement sûre, car l'écriture
  est atomique (fichier `.tmp` puis renommage). Mais l'API renvoie l'état
  **du moment** : relancée le lendemain, la tâche d'un run de la veille
  récupère les données du jour.
- `transform_services` : `snapshot_date` est calculée au moment de la
  transformation (`pd.Timestamp.now`). Relancée un autre jour, elle
  daterait la photographie du jour de la relance (vu en section 23).
- `load_sqlite` : idempotente (même contenu, empreintes égales, section
  18) et atomique (base temporaire puis renommage), mais elle
  **remplace** la base entière. Rejouer un ancien run écraserait une
  photographie plus récente.

**Le point commun : les chemins sont fixes et partagés par tous les
runs** (`data/services_gare_raw.json`, `…clean.parquet`, `…db`). Un run
ne relit donc pas forcément **ses** fichiers : en section 22, la relance
de `check_quality` a relu le chemin publié 18 min plus tôt, et donc le
Parquet présent à ce chemin au moment de la relance, qu'un autre run
aurait pu remplacer entre-temps. De plus, `max_active_runs` n'est pas
fixé dans le DAG et vaut **16** par défaut (lu dans la configuration) :
rien n'empêche deux runs de tourner en même temps sur les mêmes
fichiers. Je ne l'ai pas provoqué, mais le code le permet. Corrections :
`max_active_runs=1`, et des chemins propres à chaque run (par exemple
`data/<date du run>/…`).

### Q34 — Comment conserver l'historique des services ajoutés ou retirés entre deux photographies quotidiennes ?

Aujourd'hui, `load_sqlite` **remplace** la base : seule la dernière
photographie existe (Q19). Pour garder l'historique :

1. **Ajouter chaque photographie au lieu de la remplacer**, dans une
   table `historique_services (station_code, service_type,
   snapshot_date)`, de clé primaire ces trois colonnes.
2. **Garder l'idempotence** : avant d'insérer une journée, effacer cette
   même date. Rejouer le run du jour donne alors le même résultat, sans
   doublon (la clé primaire refuse d'ailleurs tout doublon).
3. **Déduire les changements** entre deux jours par différence
   d'ensembles : `EXCEPT` donne ce qui est présent un jour et absent
   l'autre. Présent le 18 et pas le 17 : **ajouté** ; l'inverse :
   **retiré**.
4. **Dater par la date du run** (`logical_date`), et non par l'heure de
   la transformation, pour qu'une relance n'invente pas une nouvelle
   journée.

**Essayé** sur une copie de la base (preuve 42,
[docs/modele/historique_services_demo.sql](modele/historique_services_demo.sql)),
avec une photographie du 18/12 **fabriquée** : Rouen Rive Droite perd
Power & Station, Ablon gagne un piano. La requête trouve exactement ces
deux changements, et rejouer le chargement du 17/12 laisse 252 lignes par
jour. Au premier essai, j'avais pris Brest, qui a déjà un piano : la clé
primaire a refusé le doublon.

**Coût** : environ 250 lignes par jour, soit à peu près 92 000 par an,
ce qui reste petit pour SQLite. Si le volume devenait gênant, on ne
garderait que les **changements** (une table d'événements « ajouté /
retiré » datés), ou des périodes de validité par service (`date_debut`,
`date_fin`, approche dite *SCD de type 2*).

### Q35 — Que changeriez-vous avant de déployer ce pipeline en production ?

Par ordre de priorité :

1. **Isoler les runs** : `max_active_runs=1` et des fichiers propres à
   chaque run (Q33). Aujourd'hui, deux runs simultanés partagent les
   mêmes fichiers.
2. **Historiser** au lieu de remplacer (Q34), et dater la photographie
   par la date du run (`logical_date`).
3. **Alerter** en cas d'échec : aujourd'hui, un échec ne se voit que dans
   l'interface. Ajouter un `on_failure_callback` (courriel, messagerie)
   ou un outil de supervision.
4. **Contrôler les volumes** : les règles de qualité ne voient pas une
   ligne manquante. Comparer le nombre de lignes extraites au
   `total_count` annoncé par l'API, et alerter sur une baisse brutale.
   `PAGE_COUNT = 3` plafonne aussi l'extraction à 300 lignes, avec un
   simple avertissement dans le journal si le plafond est atteint : il
   faudrait lire jusqu'à la dernière page, garder une limite de sécurité
   plus haute, et faire échouer la tâche si elle est atteinte.
5. **Configurer plutôt que coder** : l'URL de l'API dans une *Connection*
   Airflow, les chemins dans une *Variable* ou la configuration, au lieu
   de constantes dans le code.
6. **Séparer le métier de l'orchestration** (Q31), pour tester le métier
   sans Airflow.
7. **Changer de stockage** si plusieurs outils lisent la base : SQLite
   tient dans un fichier local au worker, ce qui ne convient pas à
   plusieurs workers sur plusieurs machines. Passer à PostgreSQL, et
   ranger les fichiers intermédiaires dans un stockage objet.
8. **Sécuriser l'installation** : HTTPS devant l'interface, comptes
   nominatifs à la place de `airflow/airflow`, clés (`FERNET_KEY`, clé
   JWT) dans un gestionnaire de secrets, mises à jour de l'image suivies.
9. **Exploiter** : purge des journaux et des anciens runs, sauvegarde de
   la base de métadonnées et des données, retries plus espacés
   (`retry_exponential_backoff`) pour les pannes de l'API.

Ce qui est déjà prêt pour la production : les tests automatiques en CI,
les écritures atomiques, les contrôles qualité bloquants et la
planification avec son fuseau horaire.
