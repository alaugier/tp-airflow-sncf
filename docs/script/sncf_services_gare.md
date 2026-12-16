# `dags/sncf_services_gare.py` expliqué

Fichier : [dags/sncf_services_gare.py](../../dags/sncf_services_gare.py).
Il est complété section par section (13 à 20) ; cette page suit le même
rythme.

## Section 13 — Structure du DAG

### 1. Une chaîne écrite sur deux lignes

```python
API_URL = (
    "https://ressources.data.sncf.com/api/explore/v2.1/catalog/datasets/"
    "service-d-attente-en-gare-api/records"
)
```

Deux chaînes écrites l'une après l'autre, sans opérateur entre elles, sont
**concaténées** par Python au moment de la lecture du fichier : `API_URL`
est une seule chaîne. Les parenthèses permettent seulement d'aller à la
ligne. C'est une concaténation de textes (mise bout à bout), pas une
addition de nombres.

### 2. Des chemins construits avec `Path` et `/`

```python
DATA_DIR = Path("/opt/airflow/data")
RAW_FILE = DATA_DIR / "services_gare_raw.json"
```

`Path` (module `pathlib`) représente un chemin de fichier. L'opérateur `/`
y est **redéfini** : entre un `Path` et une chaîne, il ajoute un élément
au chemin (`/opt/airflow/data/services_gare_raw.json`), avec le bon
séparateur. Ce n'est pas une division.

Le chemin commence par `/` : il est **absolu**, donc indépendant du dossier
courant du processus (Q11).

### 3. Une docstring sous une constante

```python
DB_FILE = DATA_DIR / "sncf_services_gare.db"
"""Base SQLite analytique, livrable du TP (section 18)."""
```

Une chaîne seule sous une affectation n'a aucun effet à l'exécution. Les
éditeurs et les générateurs de documentation la lisent comme la
description de la constante.

### 4. Le décorateur `@dag` et ses paramètres

```python
@dag(
    dag_id="sncf_services_gare",
    schedule=None,
    start_date=pendulum.datetime(2026, 1, 1, tz="Europe/Paris"),
    catchup=False,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=2)},
    tags=["sncf", "open-data", "formation"],
)
def sncf_services_gare() -> None:
```

`@dag(...)` transforme la fonction en **fabrique de DAG** : l'appeler crée
le DAG avec ces paramètres.

| Paramètre | Rôle |
|---|---|
| `dag_id` | Nom affiché dans l'interface et utilisé par la CLI |
| `schedule=None` | Pas de planification : déclenchement manuel seulement (jusqu'à la section 23) |
| `start_date` | Début du calendrier. `pendulum.datetime(..., tz="Europe/Paris")` crée une date **avec fuseau horaire** : minuit à Paris, soit 23 h UTC la veille. Airflow la stocke en UTC et garde le fuseau dans `dag.timezone` (mesuré par le test) |
| `catchup=False` | Ne pas rattraper les intervalles passés depuis `start_date` (Q12) |
| `default_args` | Dictionnaire appliqué à **chaque tâche** du DAG : ici 2 relances après un échec, espacées de 2 minutes |
| `tags` | Étiquettes pour filtrer la liste des DAG dans l'interface |

`timedelta(minutes=2)` (module `datetime`) représente une **durée**, et
non une date.

### 5. Un corps de fonction réduit à sa docstring

```python
def sncf_services_gare() -> None:
    """Déclare les tâches du pipeline SNCF et leurs dépendances.

    Les tâches seront ajoutées aux sections 14 à 20.
    """
```

Une fonction doit contenir au moins une instruction. La docstring en est
une : la fonction est valide sans `pass` ni `...`. Les tâches y seront
déclarées dans les sections suivantes.

### 6. Les imports placés dans les tâches

`pandas` et `requests` ne sont pas importés en tête du fichier. Tout ce
qui est au premier niveau du fichier est réexécuté à chaque analyse par
le DAG processor, environ toutes les 30 s. Avec ces deux imports en tête,
l'analyse mesurée passe de 0,05 s à 0,08 à 0,12 s. Ils seront importés à
l'intérieur des tâches, qui ne s'exécutent que dans le worker.

## Section 14 — Tâche `check_api`

```python
@task
def check_api() -> int:
    import requests

    response = requests.get(API_URL, params={"limit": 1}, timeout=TIMEOUT)
    response.raise_for_status()
    payload = response.json()

    total_count = int(payload.get("total_count", 0))
    if total_count == 0 or not payload.get("results"):
        raise ValueError(...)

    logger.info("L'API annonce %s enregistrements", total_count)
    return total_count

check_api()
```

| Élément | Sens |
|---|---|
| `params={"limit": 1}` | Le dictionnaire est ajouté à l'URL en paramètres de requête : `...?limit=1` |
| `timeout=TIMEOUT` | Abandonne au bout de 30 s sans réponse, au lieu d'attendre indéfiniment |
| `raise_for_status()` | Lève `requests.HTTPError` si le code HTTP est 400 ou plus ; **ne fait rien** pour un 200, même vide |
| `payload.get("total_count", 0)` | Lit la clé, ou renvoie `0` si elle est absente, sans erreur (contrairement à `payload["total_count"]`) |
| `int(...)` | Garantit un entier, conforme au type annoncé `-> int` |
| `not payload.get("results")` | Une liste vide, comme `None`, est « fausse » : `not` la rend vraie |
| `A or B` | Vrai si l'une des deux conditions l'est : total nul **ou** aucun enregistrement renvoyé |
| `raise ValueError(...)` | Interrompt la tâche avec une erreur : Airflow la marque en échec (après les relances) et n'exécute pas la suite |
| `return total_count` | La valeur renvoyée est stockée par Airflow en **XCom** (`return_value`), lisible par les tâches suivantes |
| `check_api()` | Déclare la tâche dans le DAG, sans l'exécuter (section 10) |

Les deux chaînes du message d'erreur, écrites l'une après l'autre entre
les parenthèses, sont concaténées (même mécanisme que `API_URL`) ; la
première est une f-string, qui insère la valeur de `total_count`.

