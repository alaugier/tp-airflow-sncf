# Glossaire et topographie des données — TP Airflow SNCF

[← Guide du code](guide_du_code.md) · [README](../README.md) · [Réponses aux questions](reponses_questions.md) · [Mémento des commandes](commandes.md)

Sigles, vocabulaire et concepts utilisés dans le TP, et carte des
emplacements où vivent les données. Le document est enrichi à chaque
section. La colonne « Vu en » renvoie à la section de l'énoncé où la
notion apparaît pour la première fois dans le dépôt ; *à venir* signale
une notion annoncée mais pas encore pratiquée.

Les chemins du poste sont cliquables. Les chemins des conteneurs
(`/opt/airflow/...`) ne le sont pas : ils n'existent qu'à l'intérieur des
conteneurs. Les fichiers de données pas encore produits seront liés quand
le DAG les aura créés. [`.env`](../.env), [`logs/`](../logs/) et
[`airflow.cfg`](../config/airflow.cfg) ne sont pas versionnés : leurs liens
ne fonctionnent que dans la copie locale, pas sur GitHub.

## Sommaire

- [Sigles](#sigles)
- [Concepts Airflow](#concepts-airflow)
- [Concepts Docker](#concepts-docker)
- [Concepts données et pipeline](#concepts-données-et-pipeline)
- [Topographie des données](#topographie-des-données)

## Sigles

| Sigle | Signification | Dans ce TP | Vu en |
|---|---|---|---|
| **API** | *Application Programming Interface* : interface d'échange entre programmes, ici par requêtes HTTP renvoyant du JSON | API Explore v2.1 de SNCF Open Data (la source), et API REST d'Airflow servie par `airflow-apiserver` | énoncé |
| **CI** | *Continuous Integration* : vérifications automatiques à chaque modification du code | GitHub Actions ([`ci.yml`](../.github/workflows/ci.yml)) : ruff, mypy, pytest | amorçage |
| **CLI** | *Command Line Interface* : interface en ligne de commande | `airflow dags list`, `docker compose ps`, `gh` | 1 |
| **CPU** | *Central Processing Unit* : processeur | `airflow-init` vérifie qu'il y en a au moins 2 | 3 |
| **CSRF** | *Cross-Site Request Forgery* : attaque où un autre site fait soumettre un formulaire à l'insu de l'utilisateur | Champ caché `csrf_token` du formulaire de connexion d'Airflow | 7 |
| **DAG** | *Directed Acyclic Graph* : graphe orienté sans cycle | Le workflow Airflow, des tâches reliées par des dépendances à sens unique, sans boucle | énoncé |
| **ETL** | *Extract, Transform, Load* : extraire, transformer, charger | Le pipeline : API → JSON → Parquet → SQLite | énoncé |
| **FAB** | *Flask AppBuilder* : bibliothèque d'authentification et de gestion des utilisateurs | Gestionnaire d'authentification du compose officiel (`FabAuthManager`), compte `airflow/airflow` | 3 |
| **GID / UID** | *Group / User IDentifier* : numéros d'utilisateur et de groupe sous Linux | `AIRFLOW_UID=1000` : les conteneurs écrivent sous l'identité de l'utilisateur du poste | 4 |
| **HMAC** | *Hash-based Message Authentication Code* : signature calculée avec une clé secrète et une fonction de hachage. Qui n'a pas la clé ne peut ni signer ni modifier sans être détecté | Signature HS512 (HMAC-SHA512) des JWT d'Airflow | 7 |
| **HTTP** | *HyperText Transfer Protocol* | Protocole des appels à l'API SNCF et à l'interface d'Airflow | *à venir (11)* |
| **JSON** | *JavaScript Object Notation* : format texte de données structurées | Réponses de l'API, fichier brut `services_gare_raw.json` | *à venir (11)* |
| **JWT** | *JSON Web Token* : jeton signé qui prouve l'identité de l'utilisateur à chaque appel d'API | Renvoyé par `POST /auth/token`, transmis dans l'en-tête `Authorization: Bearer`, valable 24 h | 7 |
| **ODbL** | *Open Database License* : licence des données ouvertes de la SNCF ; réutilisation libre avec attribution et partage à l'identique | Licence du jeu `service-d-attente-en-gare-api` | 11 |
| **ORM** | *Object-Relational Mapping* : correspondance entre classes Python et tables SQL | Airflow crée les tables de sa base de métadonnées à partir de son ORM (SQLAlchemy) : `Creating Airflow database tables from the ORM` | 6 |
| **PEP 8** | *Python Enhancement Proposal* n° 8 : guide de style Python | Vérifié par ruff, réglé dans [`pyproject.toml`](../pyproject.toml) | amorçage |
| **PR** | *Pull Request* : demande de fusion d'une branche, relue avant intégration | Une PR par partie du TP, vers `dev` | amorçage |
| **RAM** | *Random Access Memory* : mémoire vive | 7,6 Go dans WSL, contrainte principale du TP | 1 |
| **REST** | *REpresentational State Transfer* : style d'API web où chaque ressource a une URL (`/api/v2/dags`) manipulée par les verbes HTTP (GET, POST…) | API d'Airflow appelée par l'interface | 7 |
| **SDK** | *Software Development Kit* | `airflow.sdk` : le module d'où l'on importe `dag` et `task` en Airflow 3 (paquet `apache-airflow-task-sdk` 1.3.2) | 10 |
| **SemVer** | *Semantic Versioning* : numéro `MAJEUR.MINEUR.CORRECTIF` | Release v0.1.0 à la fin de la partie 1, v1.0.0 à la clôture du TP | fin partie 1 |
| **SQL** | *Structured Query Language* | Requêtes sur la base SQLite (sections 19 et 25) | *à venir* |
| **TLS** | *Transport Layer Security* : chiffrement des échanges, le « S » de HTTPS | Absent ici (HTTP sur `localhost`) : limite connue, acceptable en local seulement | 7 |
| **UI** | *User Interface* : interface graphique | L'interface web d'Airflow sur `http://localhost:8080` | 7 |
| **URL** | *Uniform Resource Locator* : adresse web | `API_URL`, rendue invalide en section 24 pour tester les retries (hôte en `.invalid`) | 24 |
| **UTC** | *Coordinated Universal Time* : temps universel | Fuseau des conteneurs (observé : un fichier daté 11:09 dans le conteneur, 12:09 sur le poste), fuseau du DAG de prise en main ; le DAG SNCF utilise `Europe/Paris` | 5 |
| **WSL** | *Windows Subsystem for Linux* | Le Linux (Ubuntu) dans lequel tournent Docker et le projet | 1 |
| **XCom** | *cross-communication* : petites valeurs échangées entre tâches, stockées dans la base de métadonnées | `describe_dag_folder` pousse `dag_folder` et `file_count`, lus par `show_dag_folder_stats` ; plus tard, les chemins de fichiers du pipeline | 8 |
| **YAML** | *YAML Ain't Markup Language* : format de configuration fondé sur l'indentation | [`docker-compose.yaml`](../docker-compose.yaml), [`ci.yml`](../.github/workflows/ci.yml) | amorçage |

## Concepts Airflow

| Terme | Définition | Vu en |
|---|---|---|
| **DAG** | Définition d'un workflow : des tâches et leurs dépendances. C'est un fichier Python dans [`dags/`](../dags/) | énoncé |
| **DAG Run** | *Une* exécution d'un DAG, identifiée par un `run_id` (`scheduled__…` ou `manual__…`). En Airflow 3, un run manuel lancé en CLI n'a pas de date logique ; lancé depuis l'interface, il reçoit l'heure du déclenchement arrondie à la minute | 8, 10 |
| **Task** (tâche) | Unité de travail déclarée dans le DAG (par exemple `runme_0`, plus tard `extract_services`) | 8 |
| **Task Instance** | Une tâche *dans un DAG Run précis*. C'est elle qui porte un état (`success`, `failed`, `skipped`…), des logs et des tentatives. 3 runs × 9 tâches = 27 task instances en section 8 | 8 |
| **Trigger rule** | Condition de démarrage d'une tâche selon l'état des tâches en amont. Par défaut `all_success` : une tâche en amont sautée suffit à sauter la suivante | 8 |
| **Grid View / Graph View** | Vues de la page d'un DAG : la grille croise les runs (colonnes) et les tâches (lignes) pour l'historique ; le graphe dessine les dépendances | 8 |
| **Operator** | Modèle de tâche prêt à l'emploi (`BashOperator`, opérateurs SQL…) | support de cours |
| **TaskFlow API** | Écriture des DAG avec les décorateurs `@dag` et `@task` : une fonction Python devient une tâche, et ses arguments et valeurs de retour créent les dépendances et les XCom. Appeler une fonction `@task` dans le DAG ne l'exécute pas : cela déclare la tâche et renvoie un `XComArg` | 10 |
| **Décorateur** | Fonction qui en enveloppe une autre, écrite `@nom` au-dessus d'un `def`. `@dag` et `@task` transforment des fonctions Python en DAG et en tâches | 10 |
| **Parsing (analyse)** | Le DAG processor importe chaque fichier de `dags/` pour (re)construire les DAG : environ toutes les 30 s par fichier. Le code de premier niveau est donc réexécuté à chaque fois ; le corps des tâches, jamais | 10 |
| **Scheduler** | Composant qui décide *quand* créer les DAG Runs et soumet les tâches prêtes à l'exécuteur | 3 |
| **DAG processor** | Composant qui lit et parse les fichiers de `dags/`, puis enregistre les DAG dans la base de métadonnées. Si un fichier lève une exception, on obtient une *import error* | 3 |
| **Erreur d'import (*import error*)** | Exception levée en important un fichier de `dags/` : le DAG n'est pas créé. Le DAG processor l'enregistre dans la base ; `airflow dags list-import-errors -l` la montre sans attendre ce passage | 21 |
| **API server** | Sert l'interface web et l'API REST d'Airflow (port 8080). En Airflow 3, il remplace l'ancien *webserver* | 3 |
| **Executor / CeleryExecutor** | Stratégie d'exécution des tâches. Avec Celery, les tâches passent par une file (Redis) et sont exécutées par un ou plusieurs *workers* | 3 |
| **Worker** | Processus qui exécute réellement le code des tâches (`airflow-worker`) | 3 |
| **Triggerer** | Gère les tâches *différées* (asynchrones) sans occuper un worker. Il n'est pas utilisé directement dans le TP | 3 |
| **Base de métadonnées** | Base (ici PostgreSQL) où Airflow stocke les DAG, les DAG Runs, les états, les XCom et les utilisateurs. Ce n'est **pas** la base métier | 3 |
| **airflow-init** | Service lancé avant les autres : il crée ou migre le schéma de la base de métadonnées, crée le compte administrateur et règle les droits des dossiers montés. Il est **idempotent** : relancé à chaque `up -d`, il constate que tout existe déjà (`airflow already exists in the db`) | 3, 6 |
| **Auth manager** | Composant qui gère la connexion et les droits. Le compose officiel utilise `FabAuthManager` (compte `airflow`, rôle Admin) ; le défaut d'Airflow 3, `SimpleAuthManager`, génère le mot de passe au démarrage | 3, 7 |
| **Cookie `_token` (`HttpOnly`)** | Après connexion par le formulaire, le navigateur reçoit son JWT dans un cookie `_token` qu'il renvoie à chaque appel d'API. `HttpOnly` interdit au JavaScript de la page de le lire, ce qui limite le vol de jeton | 7 |
| **Pause** | Un DAG en pause n'est pas planifié. Le réactiver crée immédiatement le run de la dernière échéance (observé en section 8). Dans ce compose, un nouveau DAG est créé en pause (`DAGS_ARE_PAUSED_AT_CREATION`) : les 116 DAG d'exemple l'étaient au démarrage | 3, 6 |
| **schedule** | Fréquence de déclenchement : `None` (manuel uniquement : la réactivation du DAG ne crée aucun run) ou une expression cron | 10, *à venir (23)* |
| **start_date / catchup** | Date de début du calendrier du DAG. Avec `catchup=True`, il rattrape tous les intervalles passés depuis cette date : 349 runs pour un DAG quotidien démarré le 01/01/2026 (calculé avec la *timetable* d'Airflow). Valeur par défaut d'Airflow 3 : `False` (`scheduler.catchup_by_default`) | 13 |
| **default_args** | Paramètres du `@dag` appliqués à chaque tâche : ici `retries=2`, `retry_delay` de 2 min | 13 |
| **raise_for_status** | Méthode de `requests` qui lève une erreur si le code HTTP vaut 400 ou plus. Ne voit pas une réponse 200 vide : mesuré, l'API SNCF renvoie 200 et `total_count: 0` quand rien ne correspond (Q13) | 14 |
| **XCom (taille)** | Ce que renvoie une tâche est stocké dans la base de métadonnées : réservé aux petites valeurs (un compte, un chemin). Mesuré : 42 octets pour le chemin du JSON brut, contre 28 235 pour les données (Q14). Section 26 : Airflow 3.3.2 sait sérialiser un DataFrame, mais les 252 lignes nettoyées y pèsent 15 951 caractères, contre 3 à 47 pour nos XCom (Q32) | 15, 26 |
| **`patch`** (`unittest.mock`) | Remplace un nom (ici `requests.get`) **là où il est cherché à l'appel**, le temps d'un bloc `with`, puis remet l'original, même en cas d'erreur | 14, 15 |
| **Mock** (`unittest.mock`) | Objet factice qui remplace une dépendance pendant un test (ici `requests.get`) : on teste la logique de la tâche sans réseau, y compris des cas rares comme une réponse vide | 14 |
| **Code de premier niveau** | Code d'un fichier de DAG hors des fonctions de tâche (imports, constantes) : réexécuté à chaque analyse. Mesuré : pandas et requests importés en tête font passer l'analyse de 0,05 s à 0,08 à 0,12 s | 13 |
| **Data interval / logical date** | *Data interval* : période de données qu'un run est censé traiter ; *logical date* : date qui identifie le run. Airflow 2 : un run quotidien part à la **fin** de son intervalle (la veille 7 h → le jour 7 h). Airflow 3 par défaut : un cron est un simple déclencheur, l'intervalle est **vide** (début = fin = heure du déclenchement). Mesuré en section 23 | 23 |
| **Opérateur `>>`** | Déclare une dépendance : `a >> b` = b après a. Fonctionne aussi entre deux `XComArg` (`total_count >> raw_path`) ; n'ajoute qu'un ordre, aucune donnée n'est transmise. Seule dépendance explicite du DAG SNCF (Q21) | 8, 20 |
| **BashOperator / EmptyOperator** | Opérateur qui lance une commande shell (le code de sortie 99 fait sauter la tâche) / opérateur qui ne fait rien, utilisé comme point de jonction | 8 |
| **Modèle Jinja `{{ }}`** | Texte rempli par Airflow à l'exécution de chaque task instance (`{{ task_instance_key_str }}`), à ne pas confondre avec une f-string remplie par Python | 8 |
| **Cron** | Notation d'un planning en 5 champs : minute, heure, jour du mois, mois, jour de la semaine. `0 0 * * *` = chaque jour à 00:00 ; `0 7 * * *` = chaque jour à 07:00, dans le fuseau du DAG (Europe/Paris ici : 06:00 UTC l'hiver, 05:00 UTC l'été) | 8, 23 |
| **`CronTriggerTimetable` / `CronDataIntervalTimetable`** | Les deux façons dont Airflow lit une chaîne cron. *Trigger* (défaut d'Airflow 3, `create_cron_data_intervals=False`) : un run à l'heure dite, sans intervalle. *Data interval* (Airflow 2) : un run à la fin de chaque intervalle, qui couvre la période écoulée | 23 |
| **`max_active_runs`** | Nombre maximal de runs simultanés d'un DAG. Non fixé dans notre DAG : vaut 16 par défaut (`[core] max_active_runs_per_dag`, lu dans le conteneur). Avec des chemins de fichiers partagés, `1` serait plus sûr (Q33) | 26 |
| **`on_failure_callback`** | Fonction appelée par Airflow quand une tâche ou un DAG échoue (paramètre présent en 3.3.2, vérifié) : sert à envoyer une alerte. Proposé en Q35 | 26 |
| **Connection / Variable** | Réglages stockés par Airflow (base de métadonnées ou gestionnaire de secrets) : une *Connection* décrit l'accès à un système (URL, identifiants), une *Variable* une valeur de configuration. Proposés en Q35 à la place des constantes du code | 26 |
| **Retry** | Nouvelle tentative automatique d'une tâche en échec (`retries`, `retry_delay`). Mesuré en section 22 : avec `retries: 2`, `check_quality` est tentée 3 fois à 2 min d'intervalle, et le run échoue après 4 min 09 s. Chaque tentative a son log (`attempt=N.log`). Section 24 : même schéma sur `check_api` avec une URL invalide, trois `NameResolutionError` identiques. Utile contre une panne transitoire, inutile contre une erreur déterministe (Q27) | 22, 24 |
| **`up_for_retry`** | État d'une tâche qui a échoué mais à qui il reste une tentative : elle attend `retry_delay` avant de repartir. Après la dernière tentative, elle passe en `failed` | 22, 24 |
| **`retry_exponential_backoff`** | En Airflow 3.3.2, multiplicateur du délai entre deux tentatives (`float`, `0` = délai constant ; `2.0` = délai doublé à chaque fois), plafonné par `max_retry_delay`. Non utilisé ici | 24 |
| **Erreur transitoire / déterministe** | Transitoire : dépend du moment (coupure réseau, 503, délai dépassé) et peut disparaître seule, d'où l'intérêt d'un retry. Déterministe : dépend du code ou des données (colonne mal nommée) et se reproduit à l'identique, d'où l'inutilité du retry | 24 |
| **`.invalid`** | Domaine de premier niveau réservé (RFC 2606) qui ne se résout jamais : sert à fabriquer une URL invalide sans risque de joindre un vrai serveur | 24 |
| **Sensor** | Tâche qui attend un événement (fichier présent, table disponible…) | support de cours |

## Concepts Docker

| Terme | Définition | Vu en |
|---|---|---|
| **Image** | Modèle figé en lecture seule (système, Python, paquets). Exemple : `apache/airflow:3.3.2`, 3,18 Go | 1 |
| **Tag** | Étiquette de version d'une image (`3.3.2`). `latest` ou `stable` désignent une cible mouvante | 1, 3 |
| **Conteneur** | Instance en cours d'exécution d'une image, isolée du poste. Ce qu'il écrit hors d'un volume disparaît avec lui (observé en section 5) | 1, 5 |
| **Docker Compose** | Outil qui décrit plusieurs conteneurs dans un fichier YAML ([`docker-compose.yaml`](../docker-compose.yaml)) et les démarre ensemble (`docker compose up`) | 3 |
| **Service** | Entrée de `docker-compose.yaml` (`postgres`, `airflow-scheduler`…) qui donne un ou plusieurs conteneurs | 3 |
| **Volume lié** (*bind mount*) | Dossier du poste monté dans le conteneur (`./dags:/opt/airflow/dags`). Les deux côtés voient les mêmes fichiers, qui survivent à la suppression du conteneur (expérience de la section 5) | 3, 5 |
| **WORKDIR / dossier courant** | Dossier de départ des processus d'une image (`WORKDIR=/opt/airflow` pour l'image Airflow). Un chemin relatif (`./data`) se résout depuis lui, et non depuis l'emplacement du fichier : d'où les chemins absolus du DAG (Q11) | 13 |
| **Clé Fernet** (`FERNET_KEY`) | Clé de chiffrement symétrique (AES + HMAC) avec laquelle Airflow chiffre les mots de passe des *connections* et les *variables* dans sa base. Le compose lit `${FERNET_KEY}` ; non définie dans `.env`, elle vaut une chaîne vide : Compose l'avertit (une fois par usage dans le YAML, 9 fois) et Airflow stocke ces secrets **en clair**. Clé générée au hasard dans `.env` le 16/12/2026 (44 caractères, jamais affichée) : l'avertissement a disparu | 14, 16 |
| **Environnement virtuel (`.venv`)** | Dossier qui contient un Python et des paquets propres au projet, isolés du système. Ici : outils de la CI pour l'éditeur et les contrôles locaux, pas pour exécuter les DAG | 10 |
| **Volume nommé** | Stockage géré par Docker (`tp_airflow_sncf_postgres-db-volume`). Il survit à `down` et est supprimé par `down -v` | 3, 6 |
| **Inode** | Numéro qui identifie un fichier ou un dossier sur le disque. Un volume lié s'accroche à l'inode au démarrage du conteneur : si le dossier est supprimé puis recréé, le conteneur voit encore l'ancien (constaté en section 9, réparé par `docker compose restart`). Un inode qui change après un run prouve qu'un **nouveau** fichier a remplacé l'ancien (chargement atomique, section 19) | 9, 19 |
| **Espace de noms** (*namespace*) | Vue propre à un groupe de processus sur une ressource du noyau : `pid`, `net`, `mnt`, `uts`, `ipc`, `cgroup`, `user`. Le worker a les siens, sauf `user`, commun avec le poste : l'UID 1000 y est `alaugier` (mesuré le 18/12, preuve 45) | annexe F |
| **cgroup** | *Control group* : groupe de processus dont le noyau compte et peut limiter la consommation. Chaque conteneur est une unité `docker-<id>.scope` ; aucune limite de mémoire dans le compose officiel (`memory.max=max`, preuve 47) | annexe F |
| **OverlayFS / couches** | Système de fichiers qui empile les 20 couches en lecture seule de l'image (partagées par les 5 conteneurs Airflow) et la couche inscriptible de chaque conteneur (41 à 99 Mo), preuve 46 | annexe F |
| **dumb-init (PID 1)** | Premier processus de l'image Airflow : il relaie les signaux d'arrêt à ses enfants et récupère les processus orphelins. PID 1032 sur le poste, 1 dans le conteneur (`NSpid`, preuve 44) | annexe F |
| **Healthcheck** | Commande périodique qui déclare un conteneur `healthy` ou `unhealthy`, état affiché par `docker compose ps`. Les 7 services étaient `healthy` en 78 s | 3, 6 |
| **Profil** | Service démarré seulement à la demande (`flower`, `airflow-cli`) | 3 |
| **[`.env`](../.env)** | Fichier de variables lu automatiquement par Compose pour remplacer les `${...}` du YAML. Il n'est pas versionné ; son modèle [`.env.example`](../.env.example) l'est | 4 |

## Concepts données et pipeline

| Terme | Définition | Vu en |
|---|---|---|
| **Dépendance fonctionnelle** | A → B : une valeur de A détermine une seule valeur de B. Vérifiée sur les données : `trigramme → gare` et `gare → trigramme` | 11 |
| **Notebook** | Fichier `.ipynb` qui alterne texte et code et conserve les sorties ; utilisé pour l'exploration de l'API | 11 |
| **Schéma** | Liste des champs réellement renvoyés et de leurs types : `serviceattente`, `gare`, `trigramme`, tous texte | 11 |
| **Grain** | Ce que représente *une ligne* d'une table (« un service dans une gare », « une gare »…). Il se traduit par une clé unique : (`trigramme`, `serviceattente`) pour la table de faits, 0 doublon mesuré . Deux tables de grains différents n'ont pas le même nombre de lignes : 252 faits, 202 gares, raccordés par `SUM(service_count)` (Q28) | 12, 25 |
| **Table de faits / agrégat** | Table détaillée (`fact_services_gare`, 252 lignes) et tables résumées calculées à partir d'elle (`agg_*` : 202 gares, 6 types). Chaque agrégat redonne le total de la table de faits (252) | 12 |
| **Double compte** (*fan-out*) | Erreur silencieuse quand on joint deux tables de grains différents. Jointure plusieurs-à-un (fait × agrégat par gare) : même nombre de lignes (252), mais le total d'une gare est recopié sur chacun de ses services, et la somme passe à 376. Jointure plusieurs-à-plusieurs (fait × fait sur le trigramme) : ce sont les lignes qui se multiplient (376 lignes) | 12 |
| **DataFrame** / **Series** | Tableau pandas en mémoire (colonnes nommées, lignes repérées par un index) / une seule colonne avec son index. Dessinés dans l'annexe D du rapport | 11, annexe D |
| **Découper, appliquer, rassembler** (*split-apply-combine*) | Les trois étapes d'un `groupby` : un groupe par valeur de la clé, une fonction appliquée à chacun, une ligne par groupe dans le résultat | 12, annexe D |
| **Jointure** (`merge`, `JOIN`) | Rapproche deux tables sur une clé commune. Plusieurs-à-un : même nombre de lignes, valeurs recopiées. Plusieurs-à-plusieurs : lignes multipliées | 12, annexe D |
| **Auto-jointure** | Jointure d'une table avec elle-même, pour former des paires (services installés ensemble dans une gare : 62 paires) | annexe D |
| **Fonction de fenêtre** | Agrégat SQL calculé par groupe mais renvoyé sur chaque ligne, sans regrouper : `COUNT(*) OVER (PARTITION BY trigramme)`. Équivalent pandas : `transform` | annexe D |
| **Clé métier** | Colonnes qui identifient une ligne du point de vue métier, et qui servent à dédoublonner. Retenue : (`station_code`, `service_type`), un type de service dans une gare ; elle ne distingue pas deux équipements identiques (Q16) | 16 |
| **Pagination** | Lecture d'une API par pages successives (`limit`, `offset`). API SNCF : 10 lignes par défaut, 100 au maximum, `offset + limit ≤ 10 000` | 11, *à venir (15)* |
| **Tri stable** (ordre total) | Ordre déterministe (`order_by`) sur des colonnes **uniques ensemble**, sans ex æquo : deux appels rangent les lignes pareil, les pages se raccordent. Exploration : `trigramme, serviceattente` ; DAG, selon l'énoncé : `gare, serviceattente`. Équivalents, car gare ↔ trigramme est bijectif (202/202, mesuré). Ne protège pas d'une insertion entre deux pages (Q15) | 11, 15 |
| **Inférence de type** (`dtype`) | pandas devine le type d'une colonne à la lecture. Mesuré : `read_json` transforme des codes « 001 », « 002 » en entiers 1, 2. `dtype=False` garde tout en texte | 16 |
| **XComArg** | Ce que renvoie l'appel d'une tâche dans le corps du DAG : une référence vers l'XCom futur, pas la valeur. Passée en argument d'une autre tâche, elle crée la dépendance et sera remplacée par la valeur à l'exécution. Une tâche qui ne reçoit aucun `XComArg` n'a aucune tâche amont déduite (mesuré, Q21) | 16, 20 |
| **API d'exécution (*Execution API*)** | Interface de l'api-server (`/execution/…`) par laquelle, dans Airflow 3, les tâches lisent et écrivent états et XCom : le worker n'accède pas directement à la base. Mesuré : un `POST /execution/xcoms/…` par retour, un `GET` par tâche aval | 21 |
| **`upstream_failed`** (« Échec en amont ») | État d'une tâche qui ne s'exécute pas parce qu'une tâche amont a échoué. Elle n'a ni log ni effet : en section 22, `load_sqlite` n'a pas touché la base | 22 |
| **Règle de déclenchement (`trigger_rule`)** | Condition de démarrage d'une tâche selon l'état de ses tâches amont. Par défaut `all_success` : toutes doivent avoir réussi | 22 |
| **Clear (« Réinitialiser »)** | Remet des instances de tâche à zéro pour qu'Airflow les relance **dans le même run**. Options : En amont, En aval, Passé, Futur, uniquement les échouées. Le numéro d'essai continue (essai 4 en section 22) | 22 |
| **`AirflowFailException`** | Exception d'Airflow (`airflow.sdk.exceptions`) qui fait échouer une tâche **sans relance** : adaptée à une erreur qui se reproduira à l'identique, comme un contrôle qualité. Mesuré en section 22 : 1 tentative et 6 s, au lieu de 3 tentatives et 4 min 09 s. N'hérite pas de `ValueError`. Alternative documentée, non appliquée | 17, 22 |
| **`nunique` / `count` / `size`** | Valeurs distinctes / valeurs non nulles / lignes d'un groupe (SQL : `COUNT(DISTINCT c)`, `COUNT(c)`, `COUNT(*)`). La diversité se mesure avec `nunique` (Q20) | 18 |
| **MCD / MLD / MPD** | Modèles conceptuel (entités, associations, cardinalités ; l'attribut **identifiant**), logique (relations, clés primaires et étrangères), physique (le SQL d'un SGBD précis). Voir [modelisation_donnees.md](modelisation_donnees.md) | 18 |
| **Forme normale (1FN, 2FN, 3FN)** | Règles contre la redondance. 2FN : aucun attribut ne dépend d'une partie de la clé ; la table de faits ne la respecte pas (`station` dépend de `station_code` seul), choix de lecture analytique | 18 |
| **Donnée dérivée** | Donnée recalculable depuis d'autres (les agrégats). La stocker crée un risque de divergence ; une **vue** la recalcule à la lecture | 18 |
| **Tâches amont / aval** | Une tâche amont (*upstream*) doit finir avant la tâche considérée ; une tâche aval (*downstream*) l'attend. `task.upstream_task_ids` les liste dans le DAG chargé | 20 |
| **Clé naturelle / clé technique** | Naturelle : identifiant issu des données (trigramme, libellé). Technique (*surrogate*) : numéro attribué par la base (`id_agence`). Avec une clé technique, il faut traduire les clés naturelles (dictionnaire ou jointure) pour remplir une table de jointure | 19 |
| **Atomicité** | Une opération atomique a lieu entièrement ou pas du tout : un lecteur ne voit jamais d'état intermédiaire. Le chargement l'obtient en écrivant une base temporaire puis en la substituant d'un bloc (`Path.replace`) ; un rollback ne suffisait pas, car pandas valide chaque table (mesuré) | 19 |
| **Cardinalité (MCD)** | Nombre minimal et maximal de participations d'une entité à une association (`1,n` : au moins une, plusieurs possibles). Le minimum 1 n'est imposé par aucune contrainte SQLite : il se contrôle par requête | 18, 19 |
| **`*args` / `**kwargs`** | Dans une définition : ramassent les arguments positionnels (tuple) / nommés (dictionnaire) en trop. Dans un appel : déballent une liste / un dictionnaire en arguments. Voir le [mémento](commandes.md#python--args-et-kwargs) | 19 |
| **CTE (`WITH … AS`)** | *Common table expression* : une requête nommée en tête d'une requête SQL, réutilisable ensuite comme une table | 19 |
| **Fonction de fenêtre (`OVER`)** | Calcul sur un ensemble de lignes sans les fusionner : `RANK() OVER (ORDER BY …)` classe en donnant le même rang aux égalités, `SUM(…) OVER ()` totalise tout le résultat | 19 |
| **Auto-jointure** | Jointure d'une table avec elle-même (deux alias), par exemple pour former les paires de services d'une même gare | 19 |
| **Gestionnaire de contexte (`with`)** | Objet qui encadre un bloc de code : il prépare avant et nettoie après, même en cas d'exception. `closing(conn)` ferme la connexion ; `pytest.raises(ValueError)` vérifie qu'une `ValueError` est levée dans le bloc et l'attrape | 14 |
| **Expression régulière** | Motif de recherche dans du texte (`[A-Z]{3}` : trois majuscules). `pytest.raises(..., match=...)` la cherche n'importe où dans le message de l'exception | 17 |
| **Espion (test)** | Doublure qui appelle la vraie fonction et garde une trace de ses appels ou résultats ; sert à observer une tâche qui ne renvoie rien | 19 |
| **Pagination par offset / par clé** | Par offset : « 100 lignes à partir du rang 200 » ; simple, mais les rangs glissent si les données changent entre deux appels (doublon, oubli). Par clé : « 100 lignes après la dernière clé lue » (`where gare > …`), insensible aux insertions | 15 |
| **Écriture atomique** | Écrire dans un fichier temporaire puis le **renommer** (`Path.replace`) : le fichier final est toujours complet, ancien ou nouveau, jamais tronqué par une tâche interrompue | 15 |
| **Snapshot** (photographie) | État des données à une date. `snapshot_date` note le jour de l'extraction, en heure de Paris : une **date**, pas un horodatage, pour que deux runs du même jour donnent la même valeur (Q17) | 16 |
| **Contrôle qualité** | Règles **bloquantes** vérifiées avant chargement : non vide, non nul, format, unicité de la clé. Toutes évaluées, puis exception si au moins une échoue (Q18). Ne voient pas une ligne **manquante** : il faudrait comparer au volume annoncé par l'API | 17 |
| **Full refresh** | Rechargement complet qui remplace la table (`if_exists="replace"`). Idempotent (mesuré : mêmes empreintes sur deux runs), mais sans historique, non atomique et sans contrainte (Q19) | 18 |
| **Idempotence** | Rejouer une tâche ou un DAG avec la même entrée produit le même état final, sans doublons. Mesurée par l'empreinte du contenu des tables (`scripts/inspecter_base.py`) | énoncé, 15, 18 |
| **Historisation** | Garder chaque photographie au lieu de la remplacer : table à clé (gare, type, date), chargement « effacer la date puis insérer » pour rester idempotent, changements déduits par `EXCEPT` entre deux dates (Q34, essayé sur une copie, preuve 42) | 26 |
| **`EXCEPT`** | Opérateur SQL : les lignes de la première requête absentes de la seconde. Présent le jour J et pas la veille = service ajouté | 26 |
| **SCD de type 2** | *Slowly Changing Dimension* : historique par périodes de validité (`date_debut`, `date_fin`) plutôt qu'une copie par jour. Alternative citée en Q34, non mise en œuvre | 26 |
| **Parquet** | Format de fichier en colonnes, compressé et typé, adapté à l'analytique. Mesuré : 7 509 octets pour les 252 lignes nettoyées, contre 28 235 pour le JSON brut | 16 |
| **SQLite** | Base SQL contenue dans un seul fichier, sans serveur. `with sqlite3.connect()` valide ou annule la transaction mais **ne ferme pas** la connexion : `contextlib.closing` (mesuré) | 18 |
| **Taux de couverture** | Part des gares équipées d'un service : `station_count` / nombre de gares. Métrique proposée au responsable des services (Q29) ; dénominateur limité aux 202 gares de la source, qui n'a que des gares avec au moins un service | 25 |
| **Présence / usage** | La source dit qu'un service **existe** dans une gare, pas combien d'équipements ni s'il est utilisé. Limite de toute analyse de la section 25 | 25 |
| **`UNION ALL`** | Met bout à bout les résultats de deux requêtes, sans dédoublonner (`UNION` dédoublonne). Remplace le `ROLLUP` absent de SQLite pour ajouter une ligne de total | 25 |
| **`GROUP_CONCAT(x, ', ' ORDER BY x)`** | Agrégat SQLite qui joint les valeurs d'un groupe en une chaîne. Le `ORDER BY` interne (SQLite ≥ 3.44) fixe l'ordre, sinon non garanti | 25 |

## Topographie des données

Où vivent les données, de la source à la base métier, et sous quel chemin
on les voit depuis le poste ou depuis les conteneurs.

```mermaid
flowchart LR
    API[(API SNCF<br/>Explore v2.1)] -->|extract_services| RAW[data/services_gare_raw.json]
    RAW -->|transform_services| PQ[data/services_gare_clean.parquet]
    PQ -->|check_quality| PQ
    PQ -->|load_sqlite| DB[(data/sncf_services_gare.db)]
    DB -->|validate_business_result| LOG[logs/]
```

### Données métier (le pipeline)

| Donnée | Chemin poste | Chemin conteneur | Produite par | Versionnée | État |
|---|---|---|---|---|---|
| Services d'attente en gare | API `ressources.data.sncf.com` (252 enregistrements, 3 clés, mise à jour quotidienne) | — | SNCF Open Data (Gares & Connexions, ODbL) | — | explorée (11) : [notebook](../notebooks/01_exploration_api_sncf.ipynb) |
| Brut | `data/services_gare_raw.json` | `/opt/airflow/data/services_gare_raw.json` | `extract_services` | non | *à venir* |
| Nettoyé | `data/services_gare_clean.parquet` | `/opt/airflow/data/services_gare_clean.parquet` | `transform_services` | non | *à venir* |
| Base analytique | `data/sncf_services_gare.db` | `/opt/airflow/data/sncf_services_gare.db` | `load_sqlite` | **oui** (livrable) | *à venir* |

Tables de la base analytique (grain défini en section 12) :

| Table | Grain | État |
|---|---|---|
| `fact_services_gare` | un service disponible dans une gare (clé `station_code`, `service_type`) ; 252 lignes attendues | *à venir* |
| `agg_services_par_gare` | une gare (clé `station_code`) ; 202 lignes attendues | *à venir* |
| `agg_services_par_type` | un type de service (clé `service_type`) ; 6 lignes attendues | *à venir* |

### Données techniques d'Airflow

| Donnée | Emplacement | Contenu |
|---|---|---|
| Données métier | [`data/`](../data/) ↔ `/opt/airflow/data` | Volume ajouté en section 5, monté dans les 8 services Airflow. Les fichiers persistent sur le poste et appartiennent à l'UID 1000 |
| Code des DAG | [`dags/`](../dags/) ↔ `/opt/airflow/dags` | Fichiers Python lus par le DAG processor |
| Journaux | [`logs/`](../logs/) ↔ `/opt/airflow/logs` | Un fichier de log par tentative de task instance |
| Configuration | [`config/`](../config/) ↔ `/opt/airflow/config` | [`airflow.cfg`](../config/airflow.cfg) généré par `airflow-init` (non versionné) |
| Base de métadonnées | volume nommé `postgres-db-volume` (PostgreSQL 16) | DAG, DAG Runs, états, **XCom**, utilisateurs |
| File de tâches | conteneur `redis` (non persisté) | Messages Celery entre scheduler et worker |
| Variables d'environnement | [`.env`](../.env) (poste uniquement ; modèle versionné : [`.env.example`](../.env.example)) | UID, image, paquets supplémentaires |
