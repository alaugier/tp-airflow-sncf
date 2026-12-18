# Guide du code — TP Airflow SNCF

Fichier de navigation : il donne pour chaque fichier du dépôt son rôle,
un lien vers la source et, pour le code, un lien vers son explication
pédagogique bloc par bloc dans [docs/script/](script/). Il est complété à
chaque section du TP qui produit du code.

[README](../README.md) · [Plan de développement](plan_de_developpement.md) · [Réponses aux questions](reponses_questions.md) · [Glossaire et topographie des données](glossaire.md) · [Mémento des commandes](commandes.md)

## Sommaire

- [Arborescence](#arborescence)
- [Correspondance avec les compétences du TP](#correspondance-avec-les-compétences-du-tp)
- [Code et configuration](#code-et-configuration)
- [Explications pédagogiques (docs/script/)](#explications-pédagogiques-docsscript)
- [Documentation](#documentation)

## Arborescence

| Chemin | Rôle | Créé en |
|---|---|---|
| [.github/workflows/ci.yml](../.github/workflows/ci.yml) | CI : ruff, mypy, import des DAG | amorçage |
| [pyproject.toml](../pyproject.toml) | Configuration de ruff, mypy et pytest | amorçage |
| [tests/test_dag_import.py](../tests/test_dag_import.py) | Test de non-régression : import des DAG | amorçage |
| [tests/test_sncf_services_gare.py](../tests/test_sncf_services_gare.py) | Tests de non-régression du DAG SNCF : planification, relances, chemins absolus, pas d'import lourd en tête ; `check_api` avec réponses simulées ; `extract_services` avec une fausse API paginée (pagination, plafond, erreur HTTP, insertion entre deux pages) ; `transform_services` sur des données volontairement sales ; `check_quality` (chaque règle, échecs multiples, scénario Q15 de bout en bout) ; `load_sqlite` (grains, rejeu, remplacement) ; `validate_business_result` (top 10, espion de `read_sql_query`) | sections 13 à 19 ; vue d'ensemble en schémas : rapport, section « Les tests du DAG » |
| [tests/test_questions_metier.py](../tests/test_questions_metier.py) | Tests du script des questions métier sur une base de quatre gares : recharge comptée une fois par gare, rang calculé avant la jointure, égalités visibles | section 25 |
| [docker-compose.yaml](../docker-compose.yaml) | Compose **officiel** d'Airflow 3.3.2 : 8 conteneurs. Une seule ligne ajoutée : le volume `data` | sections 3 et 5 |
| [.env.example](../.env.example) | Modèle du `.env` (le vrai `.env` n'est pas versionné) | section 4 |
| [dags/](../dags/) | Fichiers de DAG lus par Airflow (`/opt/airflow/dags` dans les conteneurs) | section 2 |
| [dags/00_prise_en_main.py](../dags/00_prise_en_main.py) | Premier DAG TaskFlow : deux tâches qui écrivent dans les logs | section 10 |
| [dags/sncf_services_gare.py](../dags/sncf_services_gare.py) | DAG du pipeline SNCF (API → SQLite), construit section par section | sections 13 à 23 |
| [notebooks/01_exploration_api_sncf.ipynb](../notebooks/01_exploration_api_sncf.ipynb) | Exploration réelle de l'API SNCF, sorties versionnées (Q8, Q9) et vérification du grain des tables cibles (Q10) | sections 11 et 12 |
| [notebooks/02_requetes_metier_sqlite.ipynb](../notebooks/02_requetes_metier_sqlite.ipynb) | Requêtes métier en SQL sur la base du DAG, en lecture seule, sorties versionnées ([explication](script/02_requetes_metier_sqlite.md)) | après section 18, à la demande de l'apprenant |
| [scripts/generer_rendu.py](../scripts/generer_rendu.py) | Rendu : copie de l'énoncé Word complétée des réponses courtes, PDF exporté par Word | après section 13 |
| [scripts/inspecter_base.py](../scripts/inspecter_base.py) | Schéma, volume et empreinte de chaque table de la base SQLite ([explication](script/inspecter_base.md)) | section 18 |
| [scripts/verifier_modele.py](../scripts/verifier_modele.py) | Éprouve le MPD normalisé sur les données réelles : clés, vues, contraintes ([explication](script/verifier_modele.md)) | section 18 |
| [scripts/resumer_logs.py](../scripts/resumer_logs.py) | Résume les logs d'un run, tâche par tâche : messages du DAG et exceptions, en heure de Paris ([explication](script/resumer_logs.md)) |
| [scripts/comparer_plannings.py](../scripts/comparer_plannings.py) | Prochains runs de `0 7 * * *` selon Airflow 3 (déclencheur) et Airflow 2 (intervalle), l'hiver et l'été ([explication](script/comparer_plannings.md)) |
| [scripts/questions_metier.py](../scripts/questions_metier.py) | Les questions métier de la section 25 en SQL (classements avec `RANK()`, recharge, concentration, grain des tables), base ouverte en lecture seule ([explication](script/questions_metier.md)) |
| [scripts/capturer_preuve.sh](../scripts/capturer_preuve.sh), [scripts/rendre_preuves.py](../scripts/rendre_preuves.py) | Preuves d'exécution : sortie réelle d'une commande enregistrée, puis dessinée en image de terminal | après section 13 |
| [docs/rendu/reponses_courtes.md](rendu/reponses_courtes.md) | Réponses courtes (5 lignes au plus), source du rendu Word | après section 13 |
| [docs/preuves/](preuves/) | Sorties réelles des commandes (`.txt`) et leurs rendus (`img/`), annexe E du rapport | après section 13 |
| [plugins/](../plugins/) | Extensions Airflow (inutilisé dans le TP, attendu par le compose officiel) | section 2 |
| [config/](../config/) | Configuration Airflow montée dans les conteneurs (`airflow.cfg` non versionné) | section 2 |
| [data/](../data/) | Données du pipeline : JSON brut, Parquet, base SQLite (seule la base est versionnée) | section 2 |
| `logs/` | Journaux des tâches Airflow (non versionné) | section 2 |
| `.venv/` | Environnement virtuel local avec les outils de la CI (non versionné, voir le [README](../README.md#qualité)) | section 10 |
| [docs/](.) | Documentation du projet | amorçage |

Les dossiers vides contiennent un fichier `.gitkeep`, car Git ne versionne
pas un dossier vide. Sans lui, un clone du dépôt n'aurait pas `dags/` ni
`data/`, et Docker les créerait au montage avec le propriétaire `root`.

## Correspondance avec les compétences du TP

| Compétence (énoncé) | Où la trouver |
|---|---|
| Installer et démarrer Airflow avec Docker Compose | [docker-compose.yaml](../docker-compose.yaml) ([explication](script/docker_compose.md)) ; [.env.example](../.env.example) ; commandes dans le [README](../README.md#démarrage) ; démarrage observé : [réponses, section 6](reponses_questions.md#section-6--initialiser-puis-démarrer-airflow) |
| Naviguer dans l'interface, interpréter les états | [réponses, section 8](reponses_questions.md#section-8--explorer-les-vues-principales) (Q4, Q5) ; [example_bash_operator expliqué](script/example_bash_operator.md) |
| Définir un DAG avec la TaskFlow API | [dags/00_prise_en_main.py](../dags/00_prise_en_main.py) ([explication](script/00_prise_en_main.md)) ; [réponses, section 10](reponses_questions.md#section-10--créer-un-premier-dag-minimal) (Q6, Q7) ; [dags/sncf_services_gare.py](../dags/sncf_services_gare.py) ([explication](script/sncf_services_gare.md)) ; [réponses, section 13](reponses_questions.md#section-13--préparer-la-structure-du-dag) (Q11, Q12) |
| Contrôler une source avant de la traiter | Tâche `check_api` de [dags/sncf_services_gare.py](../dags/sncf_services_gare.py) ; tests avec réponses simulées dans [tests/test_sncf_services_gare.py](../tests/test_sncf_services_gare.py) ; [réponses, section 14](reponses_questions.md#section-14--tâche-de-contrôle-de-lapi) (Q13) |
| Extraire une source paginée de façon fiable | Tâche `extract_services` de [dags/sncf_services_gare.py](../dags/sncf_services_gare.py) (tri stable, arrêt sur la dernière page, écriture atomique) ; [réponses, section 15](reponses_questions.md#section-15--tâche-dextraction-paginée) (Q14, Q15) |
| Nettoyer et normaliser des données | Tâche `transform_services` de [dags/sncf_services_gare.py](../dags/sncf_services_gare.py) (clé métier, photographie datée, Parquet) ; [réponses, section 16](reponses_questions.md#section-16--tâche-de-transformation) (Q16, Q17) |
| Contrôler la qualité avant de charger | Tâche `check_quality` de [dags/sncf_services_gare.py](../dags/sncf_services_gare.py) ; [réponses, section 17](reponses_questions.md#section-17--tâche-de-contrôle-qualité) (Q18) |
| Charger dans SQLite de façon rejouable | Tâche `load_sqlite` de [dags/sncf_services_gare.py](../dags/sncf_services_gare.py) (fait + deux agrégats, `if_exists="replace"`, `closing`) ; [scripts/inspecter_base.py](../scripts/inspecter_base.py) ([explication](script/inspecter_base.md)) ; [réponses, section 18](reponses_questions.md#section-18--tâche-de-chargement-sqlite) (Q19, Q20) |
| Modéliser les données (MCD, MLD, MPD) | [docs/modelisation_donnees.md](modelisation_donnees.md) ; MPD normalisé [docs/modele/mpd_normalise.sql](modele/mpd_normalise.sql), éprouvé par [scripts/verifier_modele.py](../scripts/verifier_modele.py) ([explication](script/verifier_modele.md)) ; historisation proposée en Q34, essayée sur une copie : [docs/modele/historique_services_demo.sql](modele/historique_services_demo.sql) |
| Valider un résultat métier | Tâche `validate_business_result` de [dags/sncf_services_gare.py](../dags/sncf_services_gare.py) ; [réponses, section 19](reponses_questions.md#section-19--tâche-de-validation-métier) ; requêtes SQL du [notebook 02](../notebooks/02_requetes_metier_sqlite.ipynb) ; questions métier finales par [scripts/questions_metier.py](../scripts/questions_metier.py), [réponses, section 25](reponses_questions.md#section-25--questions-métier-finales) (Q28, Q29) |
| Planifier le DAG chaque jour à 7 h (heure de Paris) | `schedule="0 7 * * *"` dans le `@dag` de [dags/sncf_services_gare.py](../dags/sncf_services_gare.py) ; lecture du cron comparée par [scripts/comparer_plannings.py](../scripts/comparer_plannings.py) |
| Tester un pipeline sans ses dépendances | [tests/test_sncf_services_gare.py](../tests/test_sncf_services_gare.py) ([explication](script/test_sncf_services_gare.md)) ; rapport, section « Les tests du DAG » (carte, séquence, `with`) |
| Dépendances et petites informations via XCom | Fin du corps du DAG dans [dags/sncf_services_gare.py](../dags/sncf_services_gare.py) : dépendances déduites des arguments, une seule déclarée par `>>` ; seuls des chemins et un entier passent par XCom ; [réponses, section 20](reponses_questions.md#section-20--définir-les-dépendances) (Q21) ; `test_dependances_en_chaine` |
| Planification, retries, journaux utiles | `default_args` (`retries: 2`, `retry_delay` de 2 min) et `schedule` du `@dag` de [dags/sncf_services_gare.py](../dags/sncf_services_gare.py) ; journaux résumés par [scripts/resumer_logs.py](../scripts/resumer_logs.py) ; [réponses, section 22](reponses_questions.md#section-22--provoquer-et-diagnostiquer-un-échec) (Q23, Q24), [section 23](reponses_questions.md#section-23--ajouter-une-exécution-quotidienne) (Q25, Q26) et [section 24](reponses_questions.md#section-24--tester-les-retries) (Q27) |
| Tâches relançables sans doublons | Extraction réécrite, déduplication, `if_exists="replace"` : [réponses, section 18](reponses_questions.md#section-18--tâche-de-chargement-sqlite) (Q19, empreintes égales sur deux runs) ; limites (chemins partagés, `max_active_runs`) : [réponses, section 26](reponses_questions.md#section-26--bilan-et-recul) (Q33) |

## Code et configuration

### [.github/workflows/ci.yml](../.github/workflows/ci.yml)

Explication détaillée : [docs/script/ci.md](script/ci.md)

Workflow GitHub Actions exécuté à chaque PR et à chaque push sur `dev` ou
`main`. Un seul job, `qualite` :

1. **Installation** de `apache-airflow==3.3.2` avec le fichier de
   contraintes officiel pour Python 3.13, la version de l'image Docker
   vérifiée en section 1. On obtient les mêmes versions de dépendances
   que dans l'image.
2. **Ruff** : `ruff check` (erreurs, imports, docstrings au format Google)
   et `ruff format --check` (formatage).
3. **Mypy** sur `dags/` : vérifie les annotations de type. L'étape est
   ignorée tant que le dossier ne contient aucun DAG.
4. **Pytest** sur `tests/`, avec `AIRFLOW_HOME` dans un dossier temporaire.

### [docker-compose.yaml](../docker-compose.yaml)

Explication détaillée : [docs/script/docker_compose.md](script/docker_compose.md)

Fichier officiel téléchargé depuis
`https://airflow.apache.org/docs/apache-airflow/3.3.2/docker-compose.yaml`,
la version alignée sur l'image imposée, plutôt que `stable` qui pointe
désormais vers la 3.4.1 (voir les réponses, section 3). Il déclare :

- `postgres` (base de métadonnées) et `redis` (file de messages Celery) ;
- six services Airflow construits sur un modèle commun
  (`x-airflow-common`) : `airflow-apiserver` (interface et API, port
  8080), `airflow-scheduler`, `airflow-dag-processor`, `airflow-worker`,
  `airflow-triggerer` et `airflow-init`, qui s'exécute une fois avant
  les autres ;
- `flower` et `airflow-cli`, en profils optionnels non démarrés.

Il est piloté sans modification par le fichier `.env` (section 4). Seul
ajout : le volume `./data:/opt/airflow/data` dans le bloc commun
(section 5), hérité par les 8 services Airflow.

### [.env.example](../.env.example)

Modèle versionné du fichier `.env`, que Docker Compose lit
automatiquement pour remplacer les `${...}` du `docker-compose.yaml` :

| Variable | Effet dans le compose |
|---|---|
| `AIRFLOW_UID` | `user: "${AIRFLOW_UID:-50000}:0"` : les conteneurs écrivent sous l'identité du poste (`id -u`, ici 1000) |
| `AIRFLOW_IMAGE_NAME` | `image: ${AIRFLOW_IMAGE_NAME:-...}` : image imposée `apache/airflow:3.3.2` |
| `_PIP_ADDITIONAL_REQUIREMENTS` | Paquets installés par pip au démarrage de chaque conteneur. Mesuré : redondant avec l'image (voir les réponses, section 4) |

Le vrai `.env` est créé avec `echo -e "AIRFLOW_UID=$(id -u)" > .env`, puis
on y ajoute les deux autres lignes. Il est exclu du dépôt par le
`.gitignore`, car il est propre au poste et pourrait contenir des secrets.

### [pyproject.toml](../pyproject.toml)

Configuration des outils, sans paquet installable : Python 3.13, lignes
de 100 caractères au plus, règles ruff `E F I D UP B` avec docstrings au
format Google, mypy exigeant des fonctions annotées
(`disallow_untyped_defs`), tests dans `tests/`.

### [dags/00_prise_en_main.py](../dags/00_prise_en_main.py)

Explication détaillée : [docs/script/00_prise_en_main.md](script/00_prise_en_main.md)

DAG minimal de la section 10, sans planification (`schedule=None`). Deux
tâches `@task`, `dire_bonjour` puis `afficher_contexte`, écrivent dans
les logs par un logger. La constante `DATASET_ID` donne le nom du jeu de
données SNCF.

### [dags/sncf_services_gare.py](../dags/sncf_services_gare.py)

Explication détaillée : [docs/script/sncf_services_gare.md](script/sncf_services_gare.md)

DAG du pipeline SNCF. Section 13 : constantes (URL de l'API, chemins
absolus sous `/opt/airflow/data`), décorateur `@dag` (manuel,
`catchup=False`, 2 relances espacées de 2 min), corps encore vide.
`pandas` et `requests` sont importés dans les tâches, pas en tête du
fichier (coût d'analyse mesuré). Section 14 : `check_api` demande une
ligne à l'API, échoue si elle ne renvoie rien et passe `total_count` en
XCom. Section 15 : `extract_services` lit jusqu'à 3 pages de 100 lignes
triées par (gare, service), s'arrête à la dernière page, écrit le JSON
brut de façon atomique et passe son **chemin** en XCom. Section 16 :
`transform_services` reçoit ce chemin en argument, garde et renomme les
trois colonnes, nettoie (`strip`, `upper`), ajoute `snapshot_date`,
dédoublonne sur (`station_code`, `service_type`) et écrit un Parquet.
Section 17 : `check_quality` évalue cinq règles bloquantes, les
journalise et lève une exception si l'une échoue.

### [tests/test_dag_import.py](../tests/test_dag_import.py)

Explication détaillée : [docs/script/test_dag_import.md](script/test_dag_import.md)

Reproduit ce que fait le dag-processor d'Airflow : construit un `DagBag`
sur `dags/` et vérifie que `import_errors` est vide. Un DAG qui lève une
exception à l'import n'apparaît pas dans l'interface. Ce test le signale
avant la fusion, en complément de `airflow dags list-import-errors`
(section 21). Il est ignoré (`skipif`) tant qu'aucun fichier de DAG
n'existe.

## Explications pédagogiques (docs/script/)

Une page par fichier de code. Elle explique les constructions Python, YAML
ou shell (fonctions, classes, `if`/`else`, boucles, `try`/`except`,
assignations, décorateurs…) sans répéter les docstrings.

| Page | Fichier expliqué | Notions abordées |
|---|---|---|
| [ci.md](script/ci.md) | `.github/workflows/ci.yml` | YAML, expressions `${{ }}`, bloc `run: \|`, `if/then/else` shell, variables `AIRFLOW__SECTION__CLÉ` |
| [docker_compose.md](script/docker_compose.md) | `docker-compose.yaml` | ancres `&`/`*` et fusion `<<:`, `${VAR:-défaut}`, volumes, `depends_on` avec conditions, healthcheck, `$$` dans un script bash, profils |
| [01_exploration_api_sncf.md](script/01_exploration_api_sncf.md) | `notebooks/01_exploration_api_sncf.ipynb` | intérêt d'un notebook, expression conditionnelle, boucle `while True` de pagination, `Counter` et expression génératrice, compréhension de dictionnaire, dépendance fonctionnelle avec `groupby` |
| [02_requetes_metier_sqlite.md](script/02_requetes_metier_sqlite.md) | `notebooks/02_requetes_metier_sqlite.ipynb` | connexion en lecture seule, sous-requête, fonction de fenêtre, CTE, `RANK`, auto-jointure, requête paramétrée, `EXCEPT` |
| [inspecter_base.md](script/inspecter_base.md) | `scripts/inspecter_base.py` | `sqlite_master`, empreinte d'une table triée, requête paramétrée et nom de table |
| [verifier_modele.md](script/verifier_modele.md) | `scripts/verifier_modele.py` | base en mémoire, `executescript`, `ATTACH`, `PRAGMA foreign_key_check`, insertions fautives attendues |
| [resumer_logs.md](script/resumer_logs.md) | `scripts/resumer_logs.py` | logs JSON d'Airflow 3, nom préfixé du logger du DAG, `error_detail`, UTC → Paris |
| [comparer_plannings.md](script/comparer_plannings.md) | `scripts/comparer_plannings.py` | timetables du cœur, `TimeRestriction`, `next_dagrun_info`, fuseaux |
| [questions_metier.md](script/questions_metier.md) | `scripts/questions_metier.py` et ses tests | lecture seule `mode=ro`, `RANK()` avant la jointure, `GROUP_CONCAT … ORDER BY`, `COUNT(DISTINCT)`, `UNION ALL` à la place de `ROLLUP`, somme de comparaisons |
| [test_sncf_services_gare.md](script/test_sncf_services_gare.md) | `tests/test_sncf_services_gare.py` | fixture pytest, comparaison de dates avec fuseau, chargement d'un fichier comme module, `ast`, ensembles `\|=` et `&`, `unittest.mock` (`patch` en détail, `MagicMock`, `side_effect`), `python_callable`, `parametrize`, fausse API avec `nonlocal`, `monkeypatch` et `tmp_path`, `caplog`, `with` à deux contextes, fichier brut fabriqué |
| [sncf_services_gare.md](script/sncf_services_gare.md) | `dags/sncf_services_gare.py` | chaînes concaténées sur deux lignes, `Path` et l'opérateur `/`, docstring de constante, paramètres de `@dag`, `timedelta`, imports dans les tâches ; `check_api` : `params`, `timeout`, `raise_for_status`, `.get` avec défaut, `raise`, `return` vers XCom, `limit=1` mesuré ; `extract_services` : `limit`/`offset`, `for … else`, `order_by`, `extend`, annotations, écriture atomique (`replace`), `>>`, `ORDER_BY` envoyé au serveur, bibliothèque `json`, où naissent les XCom ; `transform_services` : méthodes pandas et équivalents SQL, nettoyer avant de dédoublonner, `df.info()` qui renvoie `None`, `XComArg` et `type: ignore` |
| [00_prise_en_main.md](script/00_prise_en_main.md) | `dags/00_prise_en_main.py` | décorateurs `@dag` et `@task`, fonctions imbriquées, constante de module, logger et `%s`, appel qui déclare une tâche sans l'exécuter, `>>` |
| [example_bash_operator.md](script/example_bash_operator.md) | DAG d'exemple d'Airflow (dans l'image, pas dans le dépôt) | `with DAG(...)`, arguments nommés, opérateurs `>>`, boucle `for` qui crée des tâches, f-string et modèle Jinja `{{ }}`, XCom multiples, `dag=dag` hors du bloc `with` |
| [generer_rendu.md](script/generer_rendu.md) | `scripts/generer_rendu.py` | rôle, usage, déroulé ; Word piloté par COM depuis WSL ; fonction imbriquée, opérateur morse `:=`, insertion XML dans un `.docx`, `split` et `%`, dossier temporaire `with`, `argparse` |
| [capturer_preuve.md](script/capturer_preuve.md) | `scripts/capturer_preuve.sh` | rôle, usage, déroulé ; `set -uo pipefail`, `$?`, *here-string*, `${PWD/#$HOME/~}`, chemin relatif au script (`readlink -f "$0"`), pourquoi pas `set -e` |
| [rendre_preuves.md](script/rendre_preuves.md) | `scripts/rendre_preuves.py` | rôle, usage, déroulé ; style Windows Terminal / Ubuntu ; lignes en morceaux colorés, `partition`, alias de types, dessin Pillow |
| [test_dag_import.md](script/test_dag_import.md) | `tests/test_dag_import.py` | imports, constante calculée avec `Path`, fonction annotée, `if` avec sortie anticipée, décorateur, `assert` |

## Documentation

| Fichier | Contenu |
|---|---|
| [glossaire.md](glossaire.md) | Sigles, vocabulaire Airflow, Docker et données, topographie des données |
| [commandes.md](commandes.md) | Mémento des commandes utilisées (shell, Docker, Airflow, qualité, Git, GitHub, LaTeX), dont celles qui ont servi à décider |
| [plan_de_developpement.md](plan_de_developpement.md) | Périmètre, mode de travail, découpage en issues, calendrier |
| [reponses_questions.md](reponses_questions.md) | Réponses Q1 à Q35, appuyées sur des observations réelles |
| [latex/rapport.tex](latex/rapport.tex) | Rapport technique court avec schémas TikZ et glossaire (compilé en PDF à la clôture) |
| [latex/annexe_pandas.tex](latex/annexe_pandas.tex) | Annexe D du rapport : opérations pandas dessinées sur un extrait réel de 7 lignes, avec la requête SQL équivalente (vérifiée sur SQLite) |
| [latex/annexe_docker.tex](latex/annexe_docker.tex) | Annexe F du rapport : Docker et les processus sous Linux (arbre des processus, espaces de noms, cgroups, couches, `/opt`, réseau, cycle de vie), appuyée sur les preuves 44 à 47 |
| [captures/](captures/) | Captures d'écran : [connexion](captures/s07_connexion.png), [accueil](captures/s07_accueil.png), [runs](captures/s08_runs.png), [grille](captures/s08_grille_apercu.png), [graphe](captures/s08_graphe.png), [détails](captures/s08_details.png), [graphe du DAG de prise en main](captures/s10_graphe_termine.png), [Gantt](captures/s10_gantt.png) ; Graph View à venir (section 21) |
| [comptes_rendus/](comptes_rendus/) | Comptes rendus de jalons |
