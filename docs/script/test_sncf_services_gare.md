# `tests/test_sncf_services_gare.py` expliqué

Fichier : [tests/test_sncf_services_gare.py](../../tests/test_sncf_services_gare.py).
Tests de non-régression des choix de la section 13 : si quelqu'un change
la planification, les relances ou les chemins sans le vouloir, la CI
échoue.

## 1. Une *fixture* partagée

```python
@pytest.fixture(scope="module")
def dag() -> Any:
    ...
    return dagbag.dags["sncf_services_gare"]
```

Une **fixture** pytest prépare un objet pour les tests. Un test qui
déclare un paramètre `dag` la reçoit automatiquement : pytest fait le lien
par le nom. `scope="module"` construit le DAG **une seule fois** pour tous
les tests du fichier, au lieu d'une fois par test.

## 2. Comparer un instant, pas une écriture

```python
assert dag.start_date == pendulum.datetime(2026, 1, 1, tz="Europe/Paris")
assert dag.start_date.utcoffset() == timedelta(0)
assert dag.timezone.name == "Europe/Paris"
```

La première version comparait le texte de la date et a échoué. Airflow
stocke `2025-12-31T23:00:00+00:00` (UTC), alors que le DAG écrit minuit à
Paris. Les deux désignent **le même instant** : `==` entre deux dates avec
fuseau compare les instants. Les deux lignes suivantes vérifient où
chaque information est rangée : la date en UTC, le fuseau dans
`dag.timezone`.

## 3. Charger un fichier comme un module

```python
spec = importlib.util.spec_from_file_location("dag_sncf", DAGS_DIR / "sncf_services_gare.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
```

Le dossier `dags/` n'est pas un paquet Python : on ne peut pas écrire
`import sncf_services_gare`. Ces trois lignes chargent le fichier par son
chemin et donnent accès à ses constantes (`module.DB_FILE`).

## 4. Lire le code sans l'exécuter : `ast`

```python
arbre = ast.parse(texte)
for noeud in arbre.body:
    if isinstance(noeud, ast.Import): ...
```

`ast.parse` transforme le code source en **arbre syntaxique**. `arbre.body`
ne contient que les instructions de **premier niveau** : un `import`
placé dans une fonction de tâche n'y apparaît pas. Le test vérifie ainsi
que `pandas` et `requests` ne sont pas importés en tête du fichier, sans
avoir à exécuter le DAG.
