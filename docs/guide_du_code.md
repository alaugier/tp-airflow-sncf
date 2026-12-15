# Guide du code — TP Airflow SNCF

Fichier de navigation : il donne pour chaque fichier du dépôt son rôle,
un lien vers la source et, pour le code, un lien vers son explication
pédagogique bloc par bloc dans [docs/script/](script/). Il est complété à
chaque section du TP qui produit du code.

[README](../README.md) · [Plan de développement](plan_de_developpement.md) · [Réponses aux questions](reponses_questions.md)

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
| [docker-compose.yaml](../docker-compose.yaml) | Compose **officiel** d'Airflow 3.3.2 : 8 conteneurs (non réécrit) | section 3 |
| [dags/](../dags/) | Fichiers de DAG lus par Airflow (`/opt/airflow/dags` dans les conteneurs) | section 2 |
| [plugins/](../plugins/) | Extensions Airflow (inutilisé dans le TP, attendu par le compose officiel) | section 2 |
| [config/](../config/) | Configuration Airflow montée dans les conteneurs (`airflow.cfg` non versionné) | section 2 |
| [data/](../data/) | Données du pipeline : JSON brut, Parquet, base SQLite (seule la base est versionnée) | section 2 |
| `logs/` | Journaux des tâches Airflow (non versionné) | section 2 |
| [docs/](.) | Documentation du projet | amorçage |

Les dossiers vides contiennent un fichier `.gitkeep`, car Git ne versionne
pas un dossier vide. Sans lui, un clone du dépôt n'aurait pas `dags/` ni
`data/`, et Docker les créerait au montage avec le propriétaire `root`.

## Correspondance avec les compétences du TP

| Compétence (énoncé) | Où la trouver |
|---|---|
| Installer et démarrer Airflow avec Docker Compose | [docker-compose.yaml](../docker-compose.yaml) ([explication](script/docker_compose.md)) ; `.env` *à venir (section 4)* |
| Naviguer dans l'interface, interpréter les états | *à venir (partie 2)* |
| Définir un DAG avec la TaskFlow API | *à venir (parties 2 et 4)* |
| Dépendances et petites informations via XCom | *à venir (partie 4)* |
| Planification, retries, journaux utiles | *à venir (parties 4 et 5)* |
| Tâches relançables sans doublons | *à venir (partie 4)* |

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
ajout prévu : le volume `data` (section 5).

### [pyproject.toml](../pyproject.toml)

Configuration des outils, sans paquet installable : Python 3.13, lignes
de 100 caractères au plus, règles ruff `E F I D UP B` avec docstrings au
format Google, mypy exigeant des fonctions annotées
(`disallow_untyped_defs`), tests dans `tests/`.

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
| [test_dag_import.md](script/test_dag_import.md) | `tests/test_dag_import.py` | imports, constante calculée avec `Path`, fonction annotée, `if` avec sortie anticipée, décorateur, `assert` |

## Documentation

| Fichier | Contenu |
|---|---|
| [plan_de_developpement.md](plan_de_developpement.md) | Périmètre, mode de travail, découpage en issues, calendrier |
| [reponses_questions.md](reponses_questions.md) | Réponses Q1 à Q35, appuyées sur des observations réelles |
| [latex/rapport.tex](latex/rapport.tex) | Rapport technique court (compilé en PDF à la clôture) |
| [captures/](captures/) | Captures d'écran (Graph View…) |
| [comptes_rendus/](comptes_rendus/) | Comptes rendus de jalons |
