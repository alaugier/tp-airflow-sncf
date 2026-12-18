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

### 9. Qui trie : `ORDER_BY` ou l'API ?

`ORDER_BY = "gare, serviceattente"` n'est qu'une **chaîne de caractères**.
Le tri est fait **par le serveur de l'API SNCF**, quand il reçoit cette
chaîne dans le paramètre `order_by` de l'URL :

```text
…/records?limit=100&offset=100&order_by=gare%2C+serviceattente
```

Le serveur trie **les 252 lignes**, puis découpe la fenêtre demandée
(`offset`, `limit`). Trier côté Python, après coup, ne servirait à rien :
chaque page aurait déjà été tirée d'un ordre non garanti. La constante
sert seulement à écrire ce choix **une fois**, avec sa justification
(docstring), et à pouvoir le tester (`{p["order_by"] for p in params}`).

### 10. La bibliothèque `json`

`json` fait partie de Python (aucune installation). Elle convertit dans
les deux sens entre **objets Python** et **texte JSON**.

| Fonction | Sens | Utilisée |
|---|---|---|
| `json.dumps(objet)` | objet Python → **texte** JSON (*dump string*) | DAG : écrire le fichier brut |
| `json.loads(texte)` | **texte** JSON → objet Python (*load string*) | tests : relire le fichier |
| `json.dump(objet, fichier)` / `json.load(fichier)` | Les mêmes, mais écrivent / lisent directement un fichier ouvert | non |
| `response.json()` | Méthode de **requests** (pas de `json`) : décode le corps de la réponse HTTP, comme `json.loads(response.text)` | DAG : lire chaque page |

Oui : `json.dumps(all_records)` transforme la **liste de dictionnaires**
en **une seule chaîne** de texte. Vérifié :

```python
>>> all_records = [{"serviceattente": "Work & Station", "gare": "Achères Ville", "trigramme": "ACW"}]
>>> json.dumps(all_records)
'[{"serviceattente": "Work & Station", "gare": "Achères Ville", "trigramme": "ACW"}]'
>>> json.dumps(all_records, ensure_ascii=False)
'[{"serviceattente": "Work & Station", "gare": "Achères Ville", "trigramme": "ACW"}]'
>>> json.loads(json.dumps(all_records)) == all_records      # aller-retour sans perte
True
>>> json.dumps({"n": 252, "ok": True, "vide": None, "t": (1, 2)})
'{"n": 252, "ok": true, "vide": null, "t": [1, 2]}'
```

| Python | JSON |
|---|---|
| `list`, `tuple` | tableau `[ … ]` (un tuple revient en liste) |
| `dict` (clés `str`) | objet `{ … }` |
| `str` | chaîne entre guillemets doubles |
| `int`, `float` | nombre |
| `True` / `False` / `None` | `true` / `false` / `null` |

Options utilisées : `ensure_ascii=False` garde les accents tels quels
(sinon `è` pour « è ») ; `indent=2` met un élément par ligne, avec
2 espaces d'indentation, pour lire le fichier à l'œil. L'écriture se fait
ensuite avec `Path.write_text(texte, encoding="utf-8")` : `dumps` produit
le texte, `write_text` l'écrit.

### 11. Où les XCom sont-ils matérialisés ?

**Nulle part dans le code du DAG, et c'est voulu** : avec TaskFlow, un
XCom naît d'un `return` et se consomme en passant un résultat de tâche en
argument d'une autre. Il n'y a ni `xcom_push` ni `xcom_pull` à écrire.

1. **Écriture.** La tâche se termine par `return str(RAW_FILE)`. Le
   décorateur `@task` récupère cette valeur, et le processus de la tâche,
   dans le worker, l'envoie à l'**API d'exécution** d'Airflow
   (`airflow-apiserver`, `/execution/`), qui l'enregistre dans la **table
   `xcom` de la base de métadonnées** PostgreSQL, sous la clé
   `return_value`, sérialisée en JSON. Log de la tâche :
   `Done. Returned value was: /opt/airflow/data/services_gare_raw.json`,
   puis `Pushing xcom`. Lu dans la base (preuve 12 de l'annexe E) :
   `extract_services | "/opt/airflow/data/services_gare_raw.json" | 42 octets`.
2. **Lecture.** Dans le corps du DAG, `extract_services()` ne renvoie pas
   le chemin mais une **référence** au futur XCom (un `XComArg`). Écrire
   `transform_services(raw_path)` (section 16) avec cette référence fait
   deux choses : Airflow ajoute la dépendance
   `extract_services >> transform_services`, et, **à l'exécution**, il
   lit l'XCom dans la base et passe sa valeur (le chemin) en argument.
3. **Sans données échangées**, comme entre `check_api` et
   `extract_services`, on écrit la dépendance avec `>>` : l'XCom de
   `check_api` (252) est stocké, mais personne ne le lit.

Pour les voir :

- **dans l'interface**, l'onglet **XCom** est sur la page d'une **task
  instance** (une tâche dans *un* run), pas sur la page de la tâche :
  - la page `…/dags/sncf_services_gare/tasks/check_api` (clic sur le
    **nom** de la tâche, à gauche de la grille) regroupe **tous les
    runs** : onglets Aperçu, Task Instances, Journal d'audit, sans XCom ;
  - un clic sur une **case** de la grille (croisement d'un run et d'une
    tâche) ouvre `…/dags/sncf_services_gare/runs/<run_id>/tasks/check_api`,
    dont l'onglet **Stockage** contient le sous-onglet **XCom** (à côté de
    « Stockage d'état de tâche ») : clé `return_value`, horodatage,
    valeur (`252` pour `check_api`). Repéré par l'apprenant, capture dans
    l'annexe E ;
  - le menu **Parcourir → XComs** liste les XCom de tous les DAG ;
- par l'**API REST** (mémento, « Lire un XCom ») ;
- par une **requête SQL** sur la table `xcom` (mémento, « Lire les XCom
  dans la base d'Airflow »).

## Section 16 — Tâche `transform_services`

```python
BUSINESS_KEY = ["station_code", "service_type"]

@task
def transform_services(raw_path: str) -> str:
    import io

    import pandas as pd

    df = pd.read_json(raw_path, dtype=False)
    SERVICE_COL = "serviceattente"
    STATION_COL = "gare"
    CODE_COL = "trigramme"
    selected = [SERVICE_COL, STATION_COL, CODE_COL]
    df = df[selected].copy()
    df = df.rename(columns={SERVICE_COL: "service_type", STATION_COL: "station", CODE_COL: "station_code"})
    for colonne in ("service_type", "station", "station_code"):
        df[colonne] = df[colonne].str.strip()
    df["station_code"] = df["station_code"].str.upper()
    df["snapshot_date"] = pd.Timestamp.now(tz="Europe/Paris").date().isoformat()
    avant = len(df)
    df = df.drop_duplicates(subset=BUSINESS_KEY, keep="first").reset_index(drop=True)
    ...
    temporaire = CLEAN_FILE.with_suffix(".parquet.tmp")
    df.to_parquet(temporaire, index=False)
    temporaire.replace(CLEAN_FILE)
    resume = io.StringIO()
    df.info(buf=resume)
    logger.info("Schéma écrit dans %s :\n%s", CLEAN_FILE, resume.getvalue())
    return str(CLEAN_FILE)

raw_path = extract_services()
check_api() >> raw_path
transform_services(raw_path)  # type: ignore[arg-type]
```

### 1. Ligne à ligne

| Instruction | Effet | Équivalent SQL |
|---|---|---|
| `pd.read_json(raw_path, dtype=False)` | Lit le fichier JSON (liste d'objets) en tableau : une ligne par objet, une colonne par clé. `dtype=False` : aucun type deviné, tout reste texte | — |
| `df[selected]` | Garde les colonnes listées, **dans cet ordre** ; une colonne absente lève `KeyError` | `SELECT serviceattente, gare, trigramme` |
| `.copy()` | Fait une vraie copie : les modifications suivantes ne touchent pas un « morceau » du tableau d'origine (évite l'avertissement `SettingWithCopyWarning`) | — |
| `df.rename(columns={ancien: nouveau})` | Renomme des colonnes ; renvoie un **nouveau** tableau | `AS service_type` |
| `df[c].str.strip()` | `.str` applique une méthode de chaîne à **chaque** valeur de la colonne ; `strip` retire espaces, tabulations et retours à la ligne aux deux bords | `TRIM(c)` |
| `.str.upper()` | Met chaque valeur en majuscules | `UPPER(c)` |
| `df["snapshot_date"] = valeur` | Crée une colonne ; une valeur unique est **recopiée** sur toutes les lignes | `'2026-12-16' AS snapshot_date` |
| `pd.Timestamp.now(tz="Europe/Paris")` | Instant présent, à l'heure de Paris | `NOW()` |
| `.date().isoformat()` | Garde le jour, écrit `AAAA-MM-JJ` : `"2026-12-16"` | `CAST(… AS DATE)` |
| `drop_duplicates(subset=BUSINESS_KEY, keep="first")` | Supprime les lignes dont la **clé** a déjà été vue ; garde la première | `ROW_NUMBER() OVER (PARTITION BY clé) = 1` |
| `.reset_index(drop=True)` | Renumérote les lignes 0, 1, 2… ; `drop=True` jette l'ancienne numérotation au lieu d'en faire une colonne | — |
| `df.to_parquet(chemin, index=False)` | Écrit au format Parquet (moteur `pyarrow`) ; `index=False` n'écrit pas la numérotation des lignes | — |

### 2. Pourquoi nettoyer **avant** de dédoublonner

`drop_duplicates` compare les valeurs **exactes**. « abl » et « ABL  »
sont différentes tant qu'elles n'ont pas été nettoyées : dédoublonner
d'abord laisserait passer le doublon. Le test
`test_transform_services_supprime_les_doublons_de_la_cle` le vérifie.

### 3. Les constantes en majuscules **dans** la fonction

`SERVICE_COL`, `STATION_COL`, `CODE_COL` sont écrites comme le squelette
de l'énoncé : en majuscules (convention des constantes), mais locales à
la tâche, car elles ne servent qu'à elle. `BUSINESS_KEY`, elle, est au
niveau du module : la section 17 (contrôle d'unicité) en aura besoin.

### 4. `df.info()` ne renvoie rien

```python
>>> print(df.info())
<class 'pandas.DataFrame'>
RangeIndex: 252 entries, 0 to 251
...
None
```

`info` **écrit** son résumé (par défaut à l'écran) et **renvoie
`None`** : `print(df.info())` affiche donc le résumé, **puis** « None ».
`io.StringIO()` crée un **fichier en mémoire** ; `df.info(buf=resume)`
écrit dedans, et `resume.getvalue()` rend le texte, envoyé au logger
comme les autres messages.

### 5. Le chemin arrive par argument : l'XCom consommé

`transform_services(raw_path: str)` attend un chemin. Dans le corps du
DAG, `raw_path = extract_services()` est une **référence** à l'XCom
futur ; `transform_services(raw_path)` crée la dépendance
`extract_services >> transform_services`, et Airflow lit l'XCom dans la
base au moment d'exécuter la tâche (voir section 15, point 11).
`check_api() >> raw_path` garde l'ordre avec la première tâche, qui ne
transmet rien.

`# type: ignore[arg-type]` : mypy ne voit que le type déclaré, `str`, et
reçoit un `XComArg`. La différence n'existe qu'à la déclaration ;
l'exception est limitée à ce code d'erreur et à cette ligne.

## Section 17 — Tâche `check_quality`

```python
@task
def check_quality(clean_path: str) -> str:
    import pandas as pd

    df = pd.read_parquet(clean_path)
    checks = {
        "dataset_not_empty": bool(len(df) > 0),
        "station_not_null": bool(df["station"].notna().all()),
        "service_type_not_null": bool(df["service_type"].notna().all()),
        "station_code_format": bool(df["station_code"].str.fullmatch(r"[A-Z]{3}", na=False).all()),
        "business_key_unique": bool(not df.duplicated(subset=BUSINESS_KEY).any()),
    }
    failed = [name for name, result in checks.items() if not result]
    for name, result in checks.items():
        logger.info("%s - %s", "OK" if result else "ECHEC", name)
    if failed:
        raise ValueError(f"Contrôles en échec : {failed}")
    return clean_path
```

### 1. Un dictionnaire de contrôles

Chaque entrée associe un **nom** à un **booléen** : le contrôle est
calculé **au moment où le dictionnaire est construit**. On obtient d'un
coup le résultat de tous les contrôles, qu'on parcourt ensuite avec
`checks.items()` (paires nom, résultat).

### 2. Les expressions pandas

| Expression | Sens | Équivalent SQL |
|---|---|---|
| `df["station"].notna()` | Une colonne de booléens : vrai là où la valeur n'est pas manquante | `station IS NOT NULL` |
| `.all()` | Vrai si **toutes** les valeurs sont vraies (vrai aussi pour une colonne vide) | `NOT EXISTS (… WHERE NOT …)` |
| `.str.fullmatch(r"[A-Z]{3}", na=False)` | Vrai si la valeur **entière** correspond au motif : 3 lettres de A à Z. `match` vérifierait seulement le début (`ABLX` passerait). `na=False` : une valeur manquante compte comme non conforme | `station_code ~ '^[A-Z]{3}$'` |
| `df.duplicated(subset=BUSINESS_KEY)` | Vrai pour chaque ligne dont la clé a **déjà** été vue plus haut | `COUNT(*) OVER (PARTITION BY clé) > 1` |
| `.any()` | Vrai si **au moins une** valeur est vraie ; `not … .any()` : aucun doublon | `NOT EXISTS (… GROUP BY clé HAVING COUNT(*) > 1)` |
| `bool(...)` | Convertit le booléen numpy (`np.True_`) en `True` Python | — |

`r"[A-Z]{3}"` : le `r` (*raw string*) laisse les `\` éventuels tels quels
pour l'expression régulière ; `[A-Z]` est une lettre majuscule, `{3}` la
répète exactement trois fois.

### 3. Une compréhension de liste filtrante

```python
failed = [name for name, result in checks.items() if not result]
```

« Les noms des contrôles dont le résultat est faux ». `for name, result
in …` dépaquette chaque paire ; `if not result` garde les échecs. Une
liste vide est « fausse » : `if failed:` n'échoue que s'il y a au moins
un nom.

### 4. Évaluer tout, puis échouer

L'ordre est voulu : **calculer** tous les contrôles, les **journaliser**,
puis **lever** l'exception. Un `raise` au premier échec cacherait les
suivants : on corrigerait un problème, relancerait, et découvrirait le
deuxième. Le test `test_check_quality_liste_tous_les_controles_en_echec`
le vérifie.

### 5. Renvoyer le chemin reçu

`return clean_path` : le contrôle ne modifie pas les données, il
**laisse passer** le fichier. Le chargement reçoit ce chemin par XCom ;
il ne peut donc pas démarrer sur un fichier non contrôlé.

## Section 18 — Tâche `load_sqlite`

```python
@task
def load_sqlite(clean_path: str) -> str:
    import sqlite3
    from contextlib import closing

    import pandas as pd

    df = pd.read_parquet(clean_path)
    by_station = df.groupby(["station", "station_code"], as_index=False).agg(
        service_count=("service_type", "size"),
        service_type_count=("service_type", "nunique"),
    )
    by_type = df.groupby("service_type", as_index=False).agg(
        service_count=("station_code", "size"),
        station_count=("station_code", "nunique"),
    )
    tmp_file = DB_FILE.with_name(DB_FILE.name + ".tmp")
    tmp_file.unlink(missing_ok=True)
    try:
        with closing(sqlite3.connect(tmp_file)) as conn:
            df.to_sql("fact_services_gare", conn, if_exists="replace", index=False)
            by_station.to_sql("agg_services_par_gare", conn, if_exists="replace", index=False)
            by_type.to_sql("agg_services_par_type", conn, if_exists="replace", index=False)
        tmp_file.replace(DB_FILE)
    except Exception:
        tmp_file.unlink(missing_ok=True)
        raise
    return str(DB_FILE)
```

### 1. `groupby` + `agg` avec des agrégations nommées

```python
df.groupby(["station", "station_code"], as_index=False).agg(
    service_count=("service_type", "size"),
    service_type_count=("service_type", "nunique"),
)
```

| Élément | Sens | SQL |
|---|---|---|
| `groupby([...])` | Un groupe par couple (gare, code) | `GROUP BY station, station_code` |
| `as_index=False` | Les colonnes du regroupement restent des colonnes (sinon elles deviennent l'index) | — |
| `nom=("colonne", "fonction")` | *Agrégation nommée* : crée la colonne `nom` en appliquant `fonction` à `colonne` dans chaque groupe | `fonction(colonne) AS nom` |
| `"size"` | Nombre de lignes du groupe, valeurs manquantes comprises | `COUNT(*)` |
| `"nunique"` | Nombre de valeurs **distinctes** (Q20) | `COUNT(DISTINCT colonne)` |
| `"count"` (non utilisé) | Nombre de valeurs **non nulles** | `COUNT(colonne)` |

Grouper sur (`station`, `station_code`) plutôt que sur le code seul garde
le nom de la gare dans l'agrégat ; c'est sans risque, car code et nom se
correspondent un pour un (vérifié, [modélisation](../modelisation_donnees.md)).

### 2. `to_sql`

| Argument | Sens |
|---|---|
| `"fact_services_gare"` | Nom de la table |
| `conn` | Connexion `sqlite3` (pandas accepte une connexion sqlite3 directe, sans SQLAlchemy) |
| `if_exists="replace"` | Si la table existe : la **supprimer** puis la recréer. Autres valeurs : `"fail"` (erreur, par défaut), `"append"` (ajouter les lignes) |
| `index=False` | Ne pas écrire la numérotation des lignes comme une colonne |

pandas **déduit le schéma** : `str` → `TEXT`, entiers → `INTEGER`, sans
clé primaire ni contrainte (mesuré, voir Q19). Chaque appel **valide**
sa table aussitôt : une autre connexion voit les lignes avant la fin du
bloc (mesuré).

### 3. `with sqlite3.connect()` ne ferme pas la connexion

```python
>>> with sqlite3.connect("t.db") as conn:
...     ...
>>> conn.execute("select 1").fetchone()     # après le bloc
(1,)
```

Le gestionnaire de contexte d'une connexion sqlite3 **valide** la
transaction à la sortie (ou l'**annule** en cas d'exception), mais ne
ferme pas la connexion. `contextlib.closing(objet)` est un gestionnaire
qui appelle `objet.close()` à la sortie : `with closing(sqlite3.connect(…)) as
conn:` garantit la fermeture, même en cas d'erreur.

### 4. Un chargement atomique : base temporaire, puis substitution

Ajouté après relecture (17/12). pandas **valide** chaque `to_sql` dès
qu'il se termine : un rollback n'a donc plus rien à annuler. Mesuré, en
faisant échouer le deuxième `to_sql` : le fait est déjà remplacé, et la
table en échec reste **vide** (supprimée et recréée, seule l'insertion
est annulée).

| Ligne | Rôle |
|---|---|
| `DB_FILE.with_name(DB_FILE.name + ".tmp")` | Même dossier, nom `sncf_services_gare.db.tmp` |
| `tmp_file.unlink(missing_ok=True)` | Supprime un `.tmp` laissé par un arrêt brutal ; `missing_ok=True` : pas d'erreur s'il n'existe pas |
| `sqlite3.connect(tmp_file)` | Les trois tables sont écrites dans la base **temporaire** ; la base livrée n'est pas touchée |
| `tmp_file.replace(DB_FILE)` | Renomme le `.tmp` en `sncf_services_gare.db`, en écrasant l'ancienne base, **en une seule opération** du système de fichiers. Un lecteur voit l'ancienne base ou la nouvelle, jamais un mélange |
| `except Exception: … raise` | En cas d'échec : supprime le `.tmp`, puis relance la **même** exception (`raise` seul), pour que la tâche échoue et soit relancée |

Le renommage n'est atomique qu'au sein d'un même système de fichiers,
d'où le `.tmp` dans le même dossier. Preuve 24 : après un run, la base a
un nouvel inode (46818 → 88628), c'est bien un autre fichier.

## Section 19 — Tâche `validate_business_result`

```python
@task
def validate_business_result(database_path: str) -> None:
    import sqlite3
    from contextlib import closing

    import pandas as pd

    query = """
    SELECT station, station_code, service_count, service_type_count
    FROM agg_services_par_gare
    ORDER BY service_type_count DESC, service_count DESC, station
    LIMIT ?
    """
    with closing(sqlite3.connect(database_path)) as conn:
        result = pd.read_sql_query(query, conn, params=(TOP_N,))

    logger.info("Top 10 des gares par diversité de services\n%s", result.to_string(index=False))

    if len(result) > TOP_N:
        raise ValueError(f"{len(result)} lignes au lieu de {TOP_N} au plus")
```

| Élément | Sens |
|---|---|
| `-> None` | La tâche ne renvoie rien : aucun XCom `return_value` n'est écrit (le log de fin affiche `Returned value was: None`) |
| `ORDER BY a DESC, b DESC, station` | Trie sur `a` décroissant ; `b` départage les égalités sur `a`, puis `station` (croissant) celles qui restent. Entre lignes égales sur **tous** les critères, SQL ne garantit aucun ordre : le nom, unique, supprime toute égalité (ajouté après relecture : 32 gares étaient à égalité au 10e rang) |
| `LIMIT ?` + `params=(TOP_N,)` | Le `?` est remplacé par la valeur de `TOP_N` par SQLite. La limite de la requête et celle du contrôle viennent de la même constante |
| `pd.read_sql_query(requête, conn)` | Exécute la requête et renvoie le résultat en DataFrame, colonnes nommées comme dans le `SELECT` |
| `result.to_string(index=False)` | Le tableau en texte aligné, sans la colonne de numéros de ligne ; `\n` le place sous le titre dans le log |

Le contrôle `len(result) > TOP_N` ne peut échouer que si la requête perd
son `LIMIT` : c'est un garde-fou contre une modification, pas un contrôle
des données.

### Fin du corps du DAG

```python
database_path = load_sqlite(checked_path)  # type: ignore[arg-type]
validate_business_result(database_path)  # type: ignore[arg-type]
```

`load_sqlite` renvoie le chemin de la base ; le passer en argument crée
la dépendance `load_sqlite >> validate_business_result` et transmet le
chemin par XCom (Q21, section 20).

## Section 20 — Les dépendances

```python
total_count = check_api()
raw_path = extract_services()
clean_path = transform_services(raw_path)
checked_path = check_quality(clean_path)
database_path = load_sqlite(checked_path)
validate_business_result(database_path)

total_count >> raw_path
```

Ces lignes ne lancent rien : elles **décrivent** le graphe, une fois, au
moment où Airflow analyse le fichier.

| Ligne | Ce qu'Airflow en déduit |
|---|---|
| `total_count = check_api()` | Déclare la tâche `check_api` ; `total_count` est un `XComArg`, la référence vers son futur retour (252) |
| `raw_path = extract_services()` | Déclare `extract_services`. Aucun argument : **aucune** tâche amont déduite |
| `transform_services(raw_path)` | `raw_path` vient de `extract_services` : dépendance `extract_services >> transform_services`, et le chemin sera lu dans l'XCom à l'exécution |
| `check_quality(clean_path)`, `load_sqlite(checked_path)`, `validate_business_result(database_path)` | Même mécanisme, une dépendance par argument |
| `total_count >> raw_path` | Dépendance **explicite** `check_api >> extract_services`. `>>` accepte les `XComArg` : il remonte à la tâche qui les produit. Aucune donnée n'est transmise |

Sans la dernière ligne, `check_api` et `extract_services` démarreraient
**en même temps** (mesuré sur une copie du DAG) : l'extraction
tournerait même si le contrôle de l'API échoue.

`# type: ignore[arg-type]` : pour mypy, `raw_path` est le retour déclaré
de `extract_services`, un `str`… mais à l'analyse c'est un `XComArg`.
Le commentaire fait taire cette seule erreur, sur cette seule ligne.

## Section 22 — Alternative à la `ValueError` : `AirflowFailException`

Le DAG garde la `ValueError` de l'énoncé, par fidélité au sujet. Cette
section documente l'alternative : elle a été mesurée, mais n'est pas
appliquée.

### Le constat

Avec `retries: 2`, un contrôle qualité en échec est tenté **3 fois**, à
2 minutes d'intervalle. Le run n'échoue qu'au bout de 4 min 09 s
(section 22, preuve 31). Les trois tentatives donnent le même résultat,
car elles portent sur les mêmes données : les relances retardent
l'échec, et donc l'alerte, sans aucune chance de succès.

### Le changement proposé

Une seule ligne de `check_quality` change :

```python
        if failed:
            from airflow.sdk.exceptions import AirflowFailException

            raise AirflowFailException(f"Contrôles en échec : {failed}")
```

`AirflowFailException` signale à Airflow que la tâche doit échouer **sans
relance**. `retries: 2` reste valable pour toutes les autres erreurs :
une coupure réseau ou une API momentanément indisponible dans
`check_api` ou `extract_services` méritent, elles, une nouvelle
tentative.

### Mesuré (17/12)

Une copie temporaire du DAG (`zz_essai_fail_exception`) a été exécutée
dans Airflow. Elle avait son propre dossier de données, la règle faussée
et `AirflowFailException`. Copie, DAG, données et logs ont été
supprimés ensuite. La vraie base n'a pas été touchée (même inode).

| | `ValueError` (énoncé) | `AirflowFailException` |
|---|---|---|
| Tentatives de `check_quality` | 3 | **1** (`attempt=1.log`) |
| Temps avant l'échec du run | 4 min 09 s | **6 s** |
| Tâches aval | `upstream_failed` | `upstream_failed` |
| Message | `Contrôles en échec : ['station_code_format']` | identique |

Preuve 34 : états des tâches, une seule tentative,
`AirflowFailException : Contrôles en échec : ['station_code_format']`.

### Le test qui l'accompagnerait

```python
def test_check_quality_echoue_sans_relance(dag: Any, tmp_path: Path) -> None:
    """Un contrôle en échec lève AirflowFailException : Airflow ne relance pas la tâche."""
    from airflow.sdk.exceptions import AirflowFailException

    chemin = _ecrire_propre(tmp_path, [_ligne(code="AB1")])
    with pytest.raises(AirflowFailException, match="station_code_format"):
        dag.get_task("check_quality").python_callable(chemin)


def test_check_quality_garde_les_relances_pour_le_reste(dag: Any) -> None:
    """Les relances restent configurées pour les erreurs passagères (API, réseau)."""
    assert dag.get_task("check_quality").retries == 2
```

Exécutés sur une copie du DAG où seule l'exception change : **2 passed**.

### Ce que l'alternative coûterait

`AirflowFailException` n'hérite **pas** de `ValueError`. Sa lignée,
vérifiée, est `AirflowFailException → AirflowException → Exception`.
Lancée sur la version modifiée, la suite de tests actuelle donne
**9 échecs** : les 8 cas de `test_check_quality_echoue_et_nomme_le_controle`
et `test_check_quality_liste_tous_les_controles_en_echec`, qui attendent
`pytest.raises(ValueError)`. Il faudrait les adapter.

Le test unitaire vérifie l'exception levée, pas l'absence de relance :
celle-ci est un comportement de l'ordonnanceur, que seul le run réel
mesure.

### Conclusion

Pour un pipeline en production, l'alternative est préférable : l'échec
est signalé 4 minutes plus tôt, sans consommer de créneau du worker pour
rien. Dans ce TP, la `ValueError` de l'énoncé est conservée, et
l'alternative reste une remarque argumentée.

## Section 23 — Exécution quotidienne

```python
@dag(
    dag_id="sncf_services_gare",
    schedule="0 7 * * *",
    start_date=pendulum.datetime(2026, 1, 1, tz="Europe/Paris"),
    catchup=False,
    ...
)
```

| Paramètre | Effet mesuré |
|---|---|
| `schedule="0 7 * * *"` | Un run chaque jour à 07:00. Airflow 3 en fait un `CronTriggerTimetable` : déclenchement à l'heure dite, sans intervalle de données (Q26) |
| `start_date=…, tz="Europe/Paris"` | Donne son **fuseau** au planning : 07:00 à Paris, soit 06:00 UTC l'hiver et 05:00 UTC l'été. Sans ce fuseau, le cron serait lu en UTC (fuseau par défaut d'Airflow), et le run partirait à 8 h l'hiver et 9 h l'été, heure de Paris |
| `catchup=False` | Pas de rattrapage des jours passés, sauf le **dernier déclenchement manqué** : activé vers 16:24, le planning a aussitôt lancé le run de 07:00 du jour (`scheduled__2026-12-17T06:00:00+00:00`, preuve 39). Le suivant part le 18/12 à 07:00 |
