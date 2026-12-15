# `tests/test_dag_import.py` expliqué bloc par bloc

[← Guide du code](../guide_du_code.md) · Fichier source : [tests/test_dag_import.py](../../tests/test_dag_import.py)

**Rôle** : vérifier, avant chaque fusion, que tous les fichiers du dossier
`dags/` s'importent sans erreur, comme le fait Airflow lui-même.
Les docstrings du fichier disent *ce que fait* chaque élément. Cette page
explique *comment le Python est construit*.

---

## 1. La docstring de module

```python
"""Tests de non-régression : les fichiers de DAG s'importent sans erreur.
...
"""
```

Une chaîne entre triples guillemets **placée en toute première ligne**
d'un fichier est la *docstring du module*. Python la range dans
l'attribut `__doc__` du module, et `help()` ou l'éditeur l'affichent.
Ruff (règle `D100`) exige qu'elle existe.

## 2. Les imports

```python
from pathlib import Path

import pytest
```

- `from pathlib import Path` importe **une seule classe** du module
  `pathlib` de la bibliothèque standard. On écrit ensuite `Path(...)`
  et non `pathlib.Path(...)`.
- `import pytest` importe **le module entier**, ce qui donne
  `pytest.mark...`.
- L'ordre (bibliothèque standard, ligne vide, paquets tiers) suit la
  convention PEP 8. Ruff le vérifie avec la règle `I`.

## 3. Une constante calculée : `DAGS_DIR`

```python
DAGS_DIR = Path(__file__).resolve().parents[1] / "dags"
```

**Assignation** : le nom de gauche reçoit la valeur calculée à droite. Les
MAJUSCULES indiquent, par convention, une *constante* de module, c'est-à-dire
une valeur qui ne doit plus changer. Python ne l'interdit pas, mais tout
lecteur le comprend.

L'expression se lit de gauche à droite, chaque `.` s'appliquant au
résultat précédent (*chaînage de méthodes*). Valeurs réellement obtenues
en l'exécutant sur le poste :

| Étape | Valeur | Explication |
|---|---|---|
| `__file__` | `tests/test_dag_import.py` | Variable spéciale : le chemin du fichier en cours, parfois relatif |
| `Path(__file__)` | objet `Path` | On passe d'une chaîne à un objet qui sait manipuler des chemins |
| `.resolve()` | `<racine>/tests/test_dag_import.py` | Chemin **absolu**, quel que soit le dossier d'où l'on lance pytest |
| `.parents[0]` | `<racine>/tests` | Le dossier parent direct |
| `.parents[1]` | `<racine>` | Le parent du parent : la racine du projet |
| `/ "dags"` | `<racine>/dags` | L'opérateur `/` est **redéfini** par `Path` pour joindre des chemins |

Pourquoi ne pas écrire simplement `Path("dags")` ? Un chemin relatif
dépend du *dossier courant* : lancé depuis `tests/`, il viserait
`tests/dags`, qui n'existe pas. Partir de `__file__` rend le test
indépendant de l'endroit d'où on le lance. C'est le même souci que la
question Q11 du TP (`/opt/airflow/data` plutôt que `./data`).

## 4. Une fonction avec `if` et deux `return`

```python
def _dag_files() -> list[Path]:
    if not DAGS_DIR.is_dir():
        return []
    return sorted(DAGS_DIR.glob("*.py"))
```

- `def nom() -> list[Path]:` définit une fonction. `-> list[Path]` est
  l'**annotation du type de retour** (une liste de chemins). Python ne la
  vérifie pas à l'exécution, c'est mypy qui le fait en CI.
- Le `_` initial signale une fonction **interne** au module, à ne pas
  importer ailleurs (convention, pas une protection).
- **`if` avec sortie anticipée** (*guard clause*) : si le dossier n'existe
  pas, on renvoie tout de suite une liste vide. On évite ainsi un
  `else` et un niveau d'indentation de plus.
- `DAGS_DIR.glob("*.py")` produit les chemins qui correspondent au motif.
  `sorted(...)` les met dans un ordre stable, pour un résultat
  reproductible d'une exécution à l'autre.

## 5. Un décorateur avec condition : `skipif`

```python
@pytest.mark.skipif(not _dag_files(), reason="aucun fichier de DAG pour l'instant")
def test_aucune_erreur_import() -> None:
```

- Un **décorateur** (`@...` au-dessus d'un `def`) enveloppe la fonction
  pour modifier son comportement, sans toucher à son code. On retrouvera
  le même mécanisme avec `@dag` et `@task` d'Airflow.
- `not _dag_files()` : une **liste vide est « fausse »** en Python, donc
  `not []` vaut `True`. Le test est alors *ignoré* (statut `skipped`)
  au lieu d'échouer, ce qui était le cas avant la section 2 du TP.
- La condition est évaluée **une seule fois, au chargement du fichier**,
  pas à l'exécution du test.
- Pytest repère automatiquement les fonctions dont le nom commence par
  `test_`.

## 6. Un import local et des `assert`

```python
    from airflow.dag_processing.dagbag import DagBag

    dagbag = DagBag(dag_folder=str(DAGS_DIR))

    assert dagbag.import_errors == {}, dagbag.import_errors
    assert len(dagbag.dags) >= 1
```

- **Import à l'intérieur de la fonction** : Airflow est lourd à importer.
  Placé ici, il n'est chargé que si le test s'exécute réellement, pas
  quand il est ignoré.
- `DagBag(...)` **instancie une classe** : il crée un objet qui parse
  tous les fichiers du dossier, exactement comme le dag-processor
  d'Airflow. `str(DAGS_DIR)` convertit le `Path` en chaîne.
- `assert condition, message` : si la condition est fausse, une
  `AssertionError` est levée avec le message, et pytest marque le test en
  échec. Ici, le message est le dictionnaire des erreurs : on voit
  directement la trace Python du DAG cassé (observé lors de l'amorçage,
  voir la PR #8).
- `{}` est un dictionnaire vide : « aucune erreur d'import ».

> Piège rencontré : en Airflow 3.3.2, `DagBag` n'accepte plus le
> paramètre `include_examples` (`TypeError` observé). Il est donc absent
> de l'appel.
