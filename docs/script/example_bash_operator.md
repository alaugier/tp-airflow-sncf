# `example_bash_operator.py` expliqué bloc par bloc

[← Guide du code](../guide_du_code.md) · Fichier source : dans l'image Docker, pas dans le dépôt (voir ci-dessous)

**Rôle** : DAG d'exemple fourni avec Airflow. Il a servi en section 8 à
observer les vues de l'interface : 9 tâches, des dépendances en
éventail et une tâche volontairement sautée.

## Où est ce fichier ?

Il n'est **pas** dans le projet. Il est livré avec le paquet
`apache-airflow-providers-standard`, installé dans l'image
`apache/airflow:3.3.2` :

```
/home/airflow/.local/lib/python3.13/site-packages/airflow/providers/standard/example_dags/example_bash_operator.py
```

Airflow le charge parce que le compose active
`AIRFLOW__CORE__LOAD_EXAMPLES: 'true'`. Le DAG processor lit alors, en plus
de `dags/`, les dossiers d'exemples des paquets installés. L'onglet
**Détails** de l'interface l'indique : « Nom du bundle :
apache-airflow-providers-standard-example-dags ». Pour le lire depuis le
poste :

```bash
docker compose exec airflow-scheduler cat \
  /home/airflow/.local/lib/python3.13/site-packages/airflow/providers/standard/example_dags/example_bash_operator.py
```

Il ne faut **pas** le copier dans `dags/` : Airflow verrait deux DAG avec
le même `dag_id`. Le code ci-dessous est cité sous licence Apache 2.0,
comme l'indique l'en-tête du fichier. Cet en-tête n'est pas reproduit
ici.

---

## 1. Docstring et imports

```python
"""Example DAG demonstrating the usage of the BashOperator."""

from __future__ import annotations

import datetime
import json

import pendulum

from airflow.providers.standard.operators.bash import BashOperator
from airflow.providers.standard.operators.empty import EmptyOperator
from airflow.sdk import DAG
```

- Les imports sont rangés en trois groupes séparés par une ligne vide :
  la bibliothèque standard (`datetime`, `json`), les paquets tiers
  (`pendulum`), puis Airflow. C'est l'ordre que vérifie ruff (règle `I`).
- `from __future__ import annotations` retarde l'évaluation des
  annotations de type. Ce n'est plus utile en Python 3.13, mais le fichier
  reste compatible avec des versions plus anciennes.
- `pendulum` est une bibliothèque de dates qui gère les fuseaux horaires
  mieux que `datetime`. Airflow l'utilise pour toutes ses dates.
- `from airflow.sdk import DAG` : en Airflow 3, ce qui sert à écrire un
  DAG vient de `airflow.sdk`, et non plus de `airflow.models` comme en
  Airflow 2.

## 2. Le bloc `with DAG(...) as dag:`

```python
with DAG(
    dag_id="example_bash_operator",
    schedule="0 0 * * *",
    start_date=pendulum.datetime(2021, 1, 1, tz="UTC"),
    catchup=False,
    dagrun_timeout=datetime.timedelta(minutes=60),
    tags=["example", "example2"],
    params={"example_key": "example_value"},
) as dag:
```

`with ... as dag:` est un **gestionnaire de contexte**. Toute tâche créée
dans le bloc indenté est rattachée automatiquement à ce DAG, sans avoir à
écrire `dag=dag`.

| Argument | Valeur | Effet observé |
|---|---|---|
| `dag_id` | `"example_bash_operator"` | Nom unique du DAG dans Airflow |
| `schedule` | `"0 0 * * *"` | Expression cron : minute 0, heure 0, tous les jours. L'interface affiche la prochaine exécution à 01:00 heure de Paris (00:00 UTC) |
| `start_date` | 1er janvier 2021, UTC | Première date logique possible |
| `catchup` | `False` | Ne rattrape pas les jours écoulés depuis 2021 : à la réactivation, **un seul** run planifié a été créé |
| `dagrun_timeout` | 60 minutes | Un run plus long est marqué en échec. L'interface affiche `PT1H`, la notation ISO 8601 d'une durée d'une heure |
| `tags` | deux étiquettes | Filtres de la liste des DAG |
| `params` | un paramètre | Valeur modifiable au déclenchement manuel ; visible dans l'onglet Détails |

Les arguments sont **nommés** (`clé=valeur`). On peut donc les écrire
dans n'importe quel ordre, et la lecture reste claire.

## 3. Une documentation affichée dans l'interface

```python
    dag.doc_md = """
    ### Example BashOperator DAG
    ...
    """
```

C'est une **assignation d'attribut** sur l'objet `dag`. La chaîne entre
triples guillemets peut tenir sur plusieurs lignes. Elle contient du
markdown, qu'Airflow affiche sur la page du DAG.

## 4. Créer des tâches : instancier un opérateur

```python
    run_this_last = EmptyOperator(
        task_id="run_this_last",
    )

    run_this = BashOperator(
        task_id="run_after_loop",
        bash_command="echo https://airflow.apache.org/",
    )
```

- Chaque tâche est un **objet** créé à partir d'une **classe**
  d'opérateur : `BashOperator` exécute une commande shell,
  `EmptyOperator` ne fait rien et sert de point de jonction.
- Le nom de la **variable Python** (`run_this`) et l'**identifiant de la
  tâche** (`task_id="run_after_loop"`) sont deux choses différentes.
  L'interface n'affiche que le `task_id`. La variable sert seulement à
  écrire les dépendances dans le fichier.

## 5. Déclarer une dépendance : l'opérateur `>>`

```python
    run_this >> run_this_last
```

`a >> b` signifie « b s'exécute après a ». Python permet à une classe de
redéfinir le sens d'un opérateur : ici `>>` n'est pas un décalage de
bits, mais un appel de méthode qui enregistre la dépendance. On peut
enchaîner plusieurs tâches (`a >> b >> c`). `<<` déclare le sens inverse.

## 6. Créer des tâches dans une boucle `for`

```python
    for i in range(3):
        task = BashOperator(
            task_id=f"runme_{i}",
            bash_command='echo "{{ task_instance_key_str }}" && sleep 1',
        )
        task >> run_this
```

- `range(3)` produit 0, 1 et 2. La boucle crée donc **trois tâches** :
  `runme_0`, `runme_1` et `runme_2`.
- `f"runme_{i}"` est une **f-string** : `{i}` est remplacé par la valeur
  de `i` *au moment où Python exécute la ligne*.
- La variable `task` est réécrite à chaque tour. Ce n'est pas un problème,
  car chaque tâche a déjà été enregistrée dans le DAG à sa création, et
  sa dépendance déclarée dans le même tour (`task >> run_this`).
- Résultat dans la Graph View : trois tâches en parallèle qui convergent
  vers `run_after_loop`.

## 7. Deux sortes d'accolades : f-string et modèle Jinja

```python
            bash_command='echo "{{ task_instance_key_str }}" && sleep 1',
```

`{{ ... }}` n'est **pas** une f-string : la chaîne n'a pas de préfixe `f`.
C'est un **modèle Jinja**, qu'Airflow remplit au moment d'exécuter la
tâche, avec des valeurs propres à la task instance. Dans le log de
`runme_0` :

```
Running command: ['/usr/bin/bash', '-c', 'echo "example_bash_operator__runme_0__manual__…"']
```

| Syntaxe | Remplacée par | Quand |
|---|---|---|
| `f"runme_{i}"` | Python | à la lecture du fichier par le DAG processor |
| `"{{ task_instance_key_str }}"` | Airflow (Jinja) | à l'exécution de chaque task instance |

## 8. Une tâche qui renvoie plusieurs XCom

```python
    describe_dag_folder = BashOperator(
        task_id="describe_dag_folder",
        bash_command="""
            set -e
            dag_folder="$AIRFLOW_HOME/dags"
            file_count=$(find "$dag_folder" -type f -name '*.py' 2>/dev/null | wc -l)
            printf '{"dag_folder": "%s", "file_count": %s}\\n' "$dag_folder" "$file_count"
        """,
        multiple_outputs=True,
        output_processor=json.loads,
    )
```

- Le script bash compte les fichiers `.py` du dossier des DAG et écrit
  sur sa **dernière ligne** un dictionnaire JSON. `set -e` arrête le script
  à la première erreur.
- `output_processor=json.loads` : Airflow passe la dernière ligne écrite
  à la fonction `json.loads`, qui la transforme en dictionnaire Python. La
  fonction est passée **sans parenthèses** : on donne la fonction
  elle-même, qu'Airflow appellera plus tard.
- `multiple_outputs=True` : chaque clé du dictionnaire devient un XCom
  séparé.

Valeurs réellement stockées pour le run du 15/12 à 13:10:11 UTC :

```
dag_folder   = /opt/airflow/dags
file_count   = 0
return_value = {'dag_folder': '/opt/airflow/dags', 'file_count': 0}
```

## 9. Lire un XCom dans une autre tâche

```python
    show_dag_folder_stats = BashOperator(
        task_id="show_dag_folder_stats",
        bash_command=(
            "echo \"found {{ ti.xcom_pull(task_ids='describe_dag_folder', key='file_count') }}"
            " Dag file(s) under {{ ti.xcom_pull(task_ids='describe_dag_folder', key='dag_folder') }}\""
        ),
    )
    describe_dag_folder >> show_dag_folder_stats >> run_this_last
```

- Entre parenthèses, deux chaînes écrites côte à côte sont **concaténées**
  par Python. Cela permet de couper une longue chaîne sans `+`.
- `\"` est un guillemet **échappé** : il fait partie du texte au lieu de
  fermer la chaîne.
- `ti.xcom_pull(...)` lit, au moment de l'exécution, un XCom poussé par
  une autre tâche. Log obtenu : `found 0 Dag file(s) under /opt/airflow/dags`.
- La dépendance `describe_dag_folder >> show_dag_folder_stats` est
  indispensable : sans elle, rien ne garantirait que le XCom existe déjà
  au moment de la lecture.

## 10. Une tâche déclarée hors du bloc `with`

```python
this_will_skip = BashOperator(
    task_id="this_will_skip",
    bash_command='echo "hello world"; exit 99;',
    dag=dag,
)
this_will_skip >> run_this_last
```

- La tâche est déclarée **après** le bloc `with` : l'indentation est
  revenue au niveau zéro. Il faut donc la rattacher au DAG explicitement
  avec `dag=dag`. L'exemple montre ainsi les deux façons de faire.
- `exit 99` : par défaut, le `BashOperator` traite le code de sortie 99
  comme « sauter la tâche » (`skip_on_exit_code=99`). La tâche s'exécute,
  puis passe à l'état `skipped` (rose dans la grille).
- Conséquence : `run_this_last` a la règle par défaut `all_success`. Une
  de ses tâches en amont est sautée, donc elle est sautée à son tour sans
  avoir été exécutée (0 essai, aucun log).
