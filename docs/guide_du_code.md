# Guide du code — TP Airflow SNCF

Document de navigation : pour chaque fichier du dépôt, son rôle, sa
structure et les points à comprendre. Il est complété à chaque section du
TP qui produit du code.

## Vue d'ensemble

```
tp_airflow_sncf/
├── .github/workflows/ci.yml   # CI : ruff, mypy, import des DAG
├── pyproject.toml             # configuration ruff, mypy, pytest
├── tests/test_dag_import.py   # test de non-régression : import des DAG
└── docs/                      # plan, réponses, guide, rapport LaTeX
```

## Correspondance avec les compétences du TP

| Compétence (énoncé) | Où la trouver |
|---|---|
| Installer et démarrer Airflow avec Docker Compose | *à venir (partie 1)* |
| Naviguer dans l'interface, interpréter les états | *à venir (partie 2)* |
| Définir un DAG avec la TaskFlow API | *à venir (parties 2 et 4)* |
| Dépendances et petites informations via XCom | *à venir (partie 4)* |
| Planification, retries, journaux utiles | *à venir (parties 4 et 5)* |
| Tâches relançables sans doublons | *à venir (partie 4)* |

## Fichiers

### `.github/workflows/ci.yml`

Workflow GitHub Actions exécuté à chaque PR et à chaque push sur `dev` ou
`main`. Un seul job, `qualite` :

1. **Installation** : `apache-airflow==3.3.2` avec le fichier de contraintes
   officiel d'Airflow pour Python 3.13, la version de l'image. Ce fichier
   fixe la version de chaque dépendance transitive (pandas, pyarrow, requests…) : on obtient le même
   environnement que dans l'image Docker, au lieu de versions résolues au
   hasard par pip.
2. **Ruff** : `ruff check` (erreurs, imports, docstrings au format Google)
   et `ruff format --check` (formatage).
3. **Mypy** sur `dags/` : vérifie les annotations de type. L'étape est
   ignorée tant que le dossier ne contient aucun DAG.
4. **Pytest** : lance `tests/`. `AIRFLOW_HOME` pointe vers un dossier
   temporaire pour qu'Airflow n'écrive rien dans le dépôt.

`runs-on: ${{ vars.CI_RUNNER || 'ubuntu-latest' }}` : convention commune aux
projets. Sur ce dépôt public, la variable n'est pas définie, donc le
runner hébergé par GitHub est utilisé.

### `pyproject.toml`

Configuration des outils (pas de paquet installable) : longueur de ligne
100, règles ruff `E F I D UP B` avec docstrings au format Google, mypy
exigeant des fonctions annotées (`disallow_untyped_defs`), tests dans
`tests/`.

### `tests/test_dag_import.py`

Reproduit ce que fait le dag-processor d'Airflow : il construit un
`DagBag` sur `dags/` et vérifie que `import_errors` est vide. Un DAG qui
lève une exception à l'import n'apparaît pas dans l'interface. Le test
signale ce cas avant la fusion, ce qui complète `airflow dags
list-import-errors` (section 21). Le test est ignoré (`skipif`) tant
qu'aucun fichier de DAG n'existe.
