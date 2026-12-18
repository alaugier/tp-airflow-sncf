# `scripts/resumer_logs.py` expliqué

Fichier : [scripts/resumer_logs.py](../../scripts/resumer_logs.py).

## À quoi il sert

Airflow 3 écrit un log par **tentative** de tâche, dans le dossier
`logs/` monté depuis le conteneur :

```text
logs/dag_id=sncf_services_gare/run_id=<run>/task_id=<tâche>/attempt=1.log
```

Chaque ligne est un **événement JSON**, et la plupart viennent d'Airflow
lui-même. Sur le run du 17/12 à 14:04, on compte 109 événements pour les
six tâches, dont 14 seulement viennent de notre code. Les autres sont les
changements d'état, les `print` d'Airflow (`task.stdout`), le chargement
des bundles, etc. Le script ne garde que l'utile :

- les messages de **notre** logger ;
- tout événement de niveau `warning`, `error` ou `critical`, avec
  l'exception résumée (type, message, ligne qui l'a levée).

```bash
.venv/bin/python scripts/resumer_logs.py                 # dernier run
.venv/bin/python scripts/resumer_logs.py '<run_id>'      # un run précis
```

## Les points à connaître

| Ligne | Ce qu'elle fait |
|---|---|
| `json.loads(ligne)` | Une ligne de log = un dictionnaire : `timestamp`, `level`, `event` (le message), `logger`… |
| `logger.endswith("_sncf_services_gare")` | Airflow importe le fichier du DAG sous un nom préfixé, `unusual_prefix_<empreinte>_sncf_services_gare` (mesuré). Notre `logging.getLogger(__name__)` porte donc ce nom : on le reconnaît à sa fin |
| `evenement.get("error_detail")` | Clé où Airflow range l'exception : une liste (exceptions enchaînées), chacune avec ses `frames` (la trace d'appels). La dernière `frame` est la ligne qui a levé l'exception |
| `datetime.fromisoformat(…).astimezone(PARIS)` | Les horodatages des logs sont en UTC (`Z`) : on les affiche en heure de Paris, comme les preuves |
| `dernier_run()` | Sans argument, prend le dossier de run modifié le plus récemment (`st_mtime`) |
| `sorted(…, key=ORDRE_TACHES.index …)` | Affiche les tâches dans l'ordre du DAG, pas dans l'ordre alphabétique des dossiers |
| `LONGUEUR_MAX = 200` | Ajouté en section 24 : les messages d'urllib3 répètent l'URL complète et dépassent 300 caractères. Au-delà de 200, le message est coupé et finit par « … ». Le type de l'exception et la ligne qui l'a levée restent entiers |

## Pourquoi un script plutôt que l'interface

L'interface montre le log d'**une** tâche à la fois. Le script montre
le run entier sur un écran, ce qui donne une preuve texte (preuve 29). En
cas d'échec (section 22), il fait ressortir l'exception sans avoir à
parcourir les événements d'Airflow. En section 24, il montre d'un coup les trois tentatives de `check_api`
et leur chaîne d'exceptions identique (preuve 38).
