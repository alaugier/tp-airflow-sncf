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


### Le paramètre `limit=1`, en détail

`requests` transforme `params={"limit": 1}` en
`https://ressources.data.sncf.com/.../records?limit=1`. L'API renvoie
alors **une seule ligne** dans `results`, mais `total_count` compte
toujours **toutes** les lignes disponibles. Mesuré le 16/12/2026 :

```bash
$ curl -s -G "$U" --data-urlencode 'limit=1'
{"total_count": 252,
 "results": [{"serviceattente": "Work & Station", "gare": "Ablon", "trigramme": "ABL"}]}

$ curl -s -G "$U" --data-urlencode 'limit=3'     # total_count : 252, 3 lignes
$ curl -s -G "$U"                                # total_count : 252, 10 lignes (défaut)
$ curl -s -G "$U" --data-urlencode 'limit=101'
{"error_code": "InvalidRESTParameterError",
 "message": "Invalid value for limit API parameter: 101 was found but -1 <= limit <= 100 is expected."}
```

La réponse à `limit=1` pèse 129 octets ; celle à `limit=100`, 9 481.
`check_api` veut seulement savoir si l'API répond et si elle a des
données : une ligne suffit, et `total_count` donne le volume sans le
télécharger. Équivalent SQL : `SELECT COUNT(*)` plus `LIMIT 1`. Le
maximum de 100 lignes par appel impose la **pagination** de la section 15.

## Section 15 — Tâche `extract_services`

```python
PAGE_SIZE = 100
PAGE_COUNT = 3
ORDER_BY = "gare, serviceattente"

@task
def extract_services() -> str:
    import json

    import requests

    all_records: list[dict[str, str]] = []
    for page in range(PAGE_COUNT):
        params: dict[str, str | int] = {
            "limit": PAGE_SIZE,
            "offset": page * PAGE_SIZE,
            "order_by": ORDER_BY,
        }
        response = requests.get(API_URL, params=params, timeout=TIMEOUT)
        response.raise_for_status()
        records = response.json().get("results", [])
        all_records.extend(records)
        logger.info("Page %s : %s lignes", page + 1, len(records))

        if len(records) < PAGE_SIZE:
            break
    else:
        logger.warning("Plafond de %s pages atteint : ...", PAGE_COUNT)

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    temporaire = RAW_FILE.with_suffix(".json.tmp")
    temporaire.write_text(json.dumps(all_records, ensure_ascii=False, indent=2), encoding="utf-8")
    temporaire.replace(RAW_FILE)
    return str(RAW_FILE)

check_api() >> extract_services()
```

### 1. La pagination par `limit` et `offset`

`range(PAGE_COUNT)` donne `0, 1, 2`. Chaque tour demande une **fenêtre**
de la liste triée :

| `page` | `offset` = `page * 100` | Lignes demandées | Lignes reçues (réel) |
|---|---|---|---|
| 0 | 0 | rangs 0 à 99 | 100 |
| 1 | 100 | rangs 100 à 199 | 100 |
| 2 | 200 | rangs 200 à 299 | 52 → arrêt |

Une page **incomplète** (`len(records) < PAGE_SIZE`) est forcément la
dernière : `break` sort de la boucle. Si le total tombe juste (200
lignes), la page 3 revient vide (0 < 100) et l'arrêt se fait aussi.

### 2. `for … else`

Le bloc `else` d'une boucle `for` s'exécute **seulement si la boucle n'a
pas été interrompue par `break`**. Ici : les 3 pages étaient pleines, on
n'a jamais vu la dernière page, des lignes peuvent rester au-delà de 300.
On le signale par un avertissement plutôt que de le taire.

### 3. Le tri stable `order_by`

`order_by="gare, serviceattente"` trie d'abord par gare, puis par service
pour une même gare. Sans tri, l'API ne garantit **aucun ordre** entre
deux appels, et les fenêtres d'`offset` pourraient se recouvrir. La paire
est unique (252 paires pour 252 lignes, mesuré) : l'ordre est **total**,
aucune égalité à départager. Voir Q15.

### 4. `extend` et non `append`

| Appel | Résultat |
|---|---|
| `all_records.extend(records)` | ajoute **chaque** enregistrement : une liste plate de 252 dictionnaires |
| `all_records.append(records)` | ajouterait **la liste** entière comme un seul élément : 3 listes imbriquées |

### 5. Annotations des variables

`all_records: list[dict[str, str]] = []` annonce une liste de
dictionnaires dont clés et valeurs sont des chaînes. `str | int` (le `|`
veut dire « ou ») : les valeurs de `params` sont des chaînes ou des
entiers. mypy vérifie ensuite que le code les respecte.

### 6. Écrire le JSON de façon atomique

| Instruction | Rôle |
|---|---|
| `DATA_DIR.mkdir(parents=True, exist_ok=True)` | Crée le dossier (et ses parents) s'il manque ; pas d'erreur s'il existe |
| `RAW_FILE.with_suffix(".json.tmp")` | Même chemin, extension remplacée : `services_gare_raw.json.tmp` |
| `json.dumps(..., ensure_ascii=False, indent=2)` | Convertit la liste en texte JSON ; garde les accents tels quels (« Achères » et non `Achères`) ; indente de 2 espaces pour la lecture |
| `write_text(..., encoding="utf-8")` | Écrit le texte dans le fichier temporaire |
| `temporaire.replace(RAW_FILE)` | **Renomme** le temporaire en fichier final, en écrasant l'ancien |

Un renommage dans un même dossier est **atomique** : à tout instant, le
fichier final est soit l'ancien complet, soit le nouveau complet. Si la
tâche est coupée pendant l'écriture, seul le `.tmp` est abîmé. La
relance réécrit tout : le second run réel a produit un fichier à
l'empreinte SHA-256 identique.

### 7. Renvoyer un chemin

`return str(RAW_FILE)` : l'XCom contient le **chemin** (42 octets
mesurés dans la base d'Airflow), pas les 28 235 octets de données (Q14).
`str()` convertit le `Path` en texte, que l'XCom sait stocker.

### 8. `check_api() >> extract_services()`

Chaque appel **déclare** une tâche et renvoie un objet qui la
représente ; `>>` fixe l'ordre : `extract_services` ne démarre que si
`check_api` a réussi. Aucune donnée ne passe entre elles : c'est une
dépendance d'**ordre**. À la section 16, la transformation recevra le
chemin en argument, ce qui créera la dépendance toute seule.
