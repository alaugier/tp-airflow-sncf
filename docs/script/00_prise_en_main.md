# `dags/00_prise_en_main.py` expliqué bloc par bloc

[← Guide du code](../guide_du_code.md) · Fichier source : [dags/00_prise_en_main.py](../../dags/00_prise_en_main.py)

**Rôle** : premier DAG du TP, écrit avec l'API TaskFlow. Il contient
deux tâches qui écrivent dans les logs, l'une après l'autre, et ne
tourne que sur déclenchement manuel. Les docstrings disent *ce que fait*
chaque élément. Cette page explique *comment le Python est construit* et
ce qu'Airflow en fait. Pour comparer avec l'écriture classique
(`with DAG(...)` et opérateurs), voir
[example_bash_operator.md](example_bash_operator.md).

---

## 1. Imports, constante et logger

```python
import logging

import pendulum
from airflow.sdk import dag, task

DATASET_ID = "service-d-attente-en-gare-api"
"""Identifiant du jeu de données SNCF Open Data étudié dans le TP."""

logger = logging.getLogger(__name__)
```

- `from airflow.sdk import dag, task` importe deux **décorateurs** depuis
  le SDK d'Airflow 3.
- `DATASET_ID` est une **constante de module**. Par convention Python
  (PEP 8), une constante s'écrit en MAJUSCULES : rien n'empêche de la
  modifier, mais le nom signale qu'on ne doit pas le faire. La chaîne
  placée juste en dessous lui sert de documentation.
- `logging.getLogger(__name__)` crée un **logger** au nom du module. Ses
  messages arrivent dans le log de la tâche avec un niveau (`info`), une
  heure et un nom de logger. Observé : Airflow importe le fichier sous un
  nom unique, donc `__name__` vaut
  `unusual_prefix_e42c2d…_00_prise_en_main`.

## 2. Le décorateur `@dag`

```python
@dag(
    dag_id="00_prise_en_main",
    schedule=None,
    start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
    catchup=False,
    tags=["formation"],
)
def prise_en_main() -> None:
    """Déclare les tâches du DAG de prise en main et leur ordre."""
```

Un **décorateur** est une fonction qui en enveloppe une autre. La
syntaxe `@dag(...)` placée au-dessus de `def prise_en_main()` équivaut
à :

```python
prise_en_main = dag(dag_id="00_prise_en_main", ...)(prise_en_main)
```

La fonction n'est donc plus une simple fonction : l'appeler **construit
un DAG**. Les arguments sont ceux de `DAG(...)` dans l'écriture
classique.

| Argument | Effet |
|---|---|
| `schedule=None` | Aucune planification : le DAG ne tourne que sur déclenchement (Q6) |
| `start_date` | Date de début logique, avec fuseau explicite (`tz="UTC"`) pour éviter toute ambiguïté |
| `catchup=False` | Pas de rattrapage des intervalles passés |
| `tags` | Étiquette visible et filtrable dans la liste des DAG |

`-> None` annonce que la fonction ne renvoie rien : mypy le vérifie (la
CI l'exige avec `disallow_untyped_defs`).

## 3. Des fonctions définies dans une fonction

```python
    @task
    def dire_bonjour() -> None:
        """Écrit un message de bienvenue dans les logs de la tâche."""
        logger.info("Bonjour depuis Airflow : premier DAG TaskFlow du TP SNCF.")

    @task
    def afficher_contexte() -> None:
        """Écrit dans les logs le nom du jeu de données étudié dans le TP."""
        logger.info("Jeu de données du TP : %s (SNCF Open Data)", DATASET_ID)
```

- Les deux fonctions sont **imbriquées** dans `prise_en_main` : elles
  n'existent qu'à l'intérieur de cette fonction, comme ses variables
  locales.
- `@task` (sans parenthèses ici) transforme chaque fonction en
  **modèle de tâche**. Le `task_id` est tiré du nom de la fonction :
  `dire_bonjour`, `afficher_contexte`.
- `logger.info("… %s …", DATASET_ID)` : le `%s` est remplacé par
  `DATASET_ID` **par le module `logging`**, seulement si le message est
  effectivement écrit. C'est la forme recommandée pour les logs, plutôt
  qu'une f-string (règle `G004` de ruff, non activée dans ce projet).

## 4. Appeler une tâche ne l'exécute pas

```python
    dire_bonjour() >> afficher_contexte()
```

C'est la ligne clé du TaskFlow, et l'objet de Q7.

1. `dire_bonjour()` **n'exécute pas** le corps de la fonction. Le
   décorateur `@task` intercepte l'appel : il crée la tâche dans le DAG
   en cours de construction et renvoie un `XComArg`, une référence vers
   son futur résultat.
2. Même chose pour `afficher_contexte()`.
3. `>>` entre ces deux références déclare la dépendance : 
   `afficher_contexte` après `dire_bonjour`.

Le corps (`logger.info(...)`) ne s'exécute que plus tard, dans le
worker, quand la task instance est lancée. Observé : 3 analyses du
fichier par le DAG processor, mais un seul « Bonjour », dans le log de
la tâche. Ici les tâches ne s'échangent rien. Dans le DAG SNCF, on
écrira `transform(extract())` : la valeur renvoyée par une tâche sera
passée à la suivante par XCom, et la dépendance sera créée
automatiquement.

## 5. L'appel final

```python
prise_en_main()
```

Sans cette ligne, le fichier définirait une fonction mais **aucun DAG**,
et Airflow n'afficherait rien. L'appel, au niveau du module, construit
le DAG au moment où le DAG processor importe le fichier. Comme tout le
code de premier niveau, il est réexécuté à chaque analyse (au plus
toutes les 30 s). C'est pourquoi on n'y met aucun traitement lourd.
