# `scripts/comparer_plannings.py` expliqué

Fichier : [scripts/comparer_plannings.py](../../scripts/comparer_plannings.py).

## À quoi il sert

Il répond à Q26 par le calcul. Pour `schedule="0 7 * * *"`, il affiche
les deux prochains runs selon les deux façons dont Airflow lit un cron,
l'hiver puis l'été :

- **`CronTriggerTimetable`**, le défaut d'Airflow 3 et celui de notre
  DAG : un run à l'heure dite, avec un intervalle vide ;
- **`CronDataIntervalTimetable`**, le comportement d'Airflow 2 : un run
  à la **fin** de chaque intervalle, qui couvre la période écoulée.

```bash
.venv/bin/python scripts/comparer_plannings.py
```

Sortie réelle : preuve 36.

## Les points à connaître

| Élément | Rôle |
|---|---|
| `from airflow.timetables.trigger import CronTriggerTimetable` | Classe du **cœur** d'Airflow, celle qu'utilise le scheduler. Le DAG chargé par `DagBag` ne fournit que la version « SDK », qui décrit le planning (`expression`, `timezone`, `interval`) sans savoir calculer les runs |
| `TimeRestriction(earliest=…, latest=None, catchup=True)` | Les bornes du calcul : à partir de quand chercher. `catchup=True` ici pour obtenir le premier run après `earliest`, comme si le DAG démarrait à cet instant |
| `next_dagrun_info(last_automated_data_interval=…, restriction=…)` | Calcule le run suivant le dernier intervalle connu (`None` = premier run). Renvoie l'heure de déclenchement (`run_after`) et l'intervalle de données (`data_interval`) |
| `dernier = intervalle` | Enchaîne les calculs : chaque run part de l'intervalle du précédent |
| `in_tz("Europe/Paris")`, `in_tz("UTC")` | Affiche le même instant dans les deux fuseaux : 07:00 CET = 06:00 UTC, 07:00 CEST = 05:00 UTC |

## Ce qu'il montre

À partir du 17/12 à 17:00, Airflow 3 déclenche le 18/12 à 07:00 un run
sans intervalle. Airflow 2 attendrait le 19/12 à 07:00 pour traiter la
période du 18/12 7 h au 19/12 7 h. Le même calcul est figé par le test
`test_prochain_run_a_7h_heure_de_paris`.
