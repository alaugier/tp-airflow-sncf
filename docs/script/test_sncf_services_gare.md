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

Le test complet :

```python
arbre = ast.parse((DAGS_DIR / "sncf_services_gare.py").read_text(encoding="utf-8"))
modules = set()
for noeud in arbre.body:
    if isinstance(noeud, ast.Import):
        modules |= {alias.name.split(".")[0] for alias in noeud.names}
    elif isinstance(noeud, ast.ImportFrom) and noeud.module:
        modules.add(noeud.module.split(".")[0])
assert not modules & {"pandas", "requests"}
```

**L'arbre syntaxique.** `ast.parse` lit le texte du fichier et le
découpe en **nœuds**, un par instruction, sans rien exécuter. `arbre.body`
est la liste des instructions de **premier niveau**. Un `import` écrit
dans une fonction de tâche est rangé à l'intérieur du nœud de la
fonction, donc absent de cette liste : c'est exactement ce que le test
veut distinguer.

**Deux formes d'import, deux types de nœuds.**

| Ligne du DAG | Type de nœud | Où est le nom du module |
|---|---|---|
| `import pendulum` | `ast.Import` | `noeud.names`, une liste d'alias : `[alias(name="pendulum")]` |
| `import os.path, json` | `ast.Import` | deux alias : `os.path` et `json` |
| `from airflow.sdk import dag` | `ast.ImportFrom` | `noeud.module` vaut `"airflow.sdk"` |

`isinstance(noeud, ast.Import)` teste le type du nœud. Les autres
instructions (affectations, `def`, docstrings) ne sont ni l'un ni
l'autre et sont ignorées.

**`.split(".")[0]`** garde le paquet de tête : `"airflow.sdk"` devient
`["airflow", "sdk"]`, puis `"airflow"`. Ainsi `import pandas.io` serait
aussi détecté comme `pandas`.

**`and noeud.module`** : dans `from . import x` (import relatif),
`noeud.module` vaut `None`. Le test l'écarte avant d'appeler `.split`, qui
échouerait sur `None`.

**L'opérateur `|=` sur un ensemble.** `modules` est un **ensemble**
(`set`) : une collection sans doublons ni ordre. Sur les ensembles, `|`
calcule la **réunion** : `{"a"} | {"b", "c"}` donne `{"a", "b", "c"}`.
`modules |= autre` est l'écriture courte de `modules = modules | autre` :
on ajoute à `modules` tous les éléments de `autre`. C'est l'équivalent,
pour plusieurs éléments à la fois, de `modules.add(x)` utilisé dans la
branche `elif`, qui n'ajoute qu'un élément. Le même signe `|=` existe
pour les entiers (« ou » bit à bit) et les dictionnaires (fusion) : son
sens dépend du type à gauche.

**L'ensemble en compréhension.**
`{alias.name.split(".")[0] for alias in noeud.names}` construit un
ensemble en parcourant les alias, comme une liste en compréhension mais
avec des accolades. Pour `import os.path, json`, il vaut `{"os", "json"}`.

**L'assertion finale.** `&` calcule l'**intersection** de deux ensembles,
c'est-à-dire leurs éléments communs. `modules & {"pandas", "requests"}`
est vide si aucun des deux n'est importé en tête. Un ensemble vide est
« faux » en Python, donc `not ...` est vrai et le test passe. Sur le DAG
actuel, `modules` vaut `{"datetime", "pathlib", "pendulum", "airflow"}`.

## 5. Tester une tâche sans réseau : `unittest.mock`

```python
reponse = MagicMock()
reponse.json.return_value = payload
reponse.raise_for_status.side_effect = requests.HTTPError("404 Client Error")

with patch("requests.get", return_value=reponse):
    dag.get_task("check_api").python_callable()
```

- `MagicMock()` crée un objet **factice** qui accepte n'importe quel appel.
  `return_value` fixe ce que renvoie une méthode, `side_effect` fait lever
  une exception quand on l'appelle.
- `patch("requests.get", return_value=reponse)` remplace `requests.get`
  **le temps du bloc `with`** : la tâche reçoit la fausse réponse, sans
  appel réseau. À la sortie du bloc, la vraie fonction est remise.
- `dag.get_task("check_api").python_callable` est la fonction Python
  écrite sous `@task`, appelée directement, hors d'Airflow.
- `pytest.raises(ValueError, match="aucun enregistrement")` fait réussir
  le test **seulement si** l'exception est levée, avec ce texte dans son
  message.
- `@pytest.mark.parametrize` lance le même test avec plusieurs jeux de
  données : 2 réponses valides, 3 réponses vides ou incohérentes.
- Un `with` peut ouvrir plusieurs contextes à la fois, entre
  parenthèses, séparés par des virgules.

