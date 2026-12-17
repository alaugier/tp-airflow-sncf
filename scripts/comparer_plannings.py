"""Compare les deux lectures d'un cron par Airflow : déclencheur ou intervalle (Q26).

Le DAG ``sncf_services_gare`` est planifié par ``schedule="0 7 * * *"``.
Airflow 3 (``create_cron_data_intervals=False``, le défaut) en fait un
``CronTriggerTimetable`` : le run part à l'heure dite, sans intervalle de
données. Airflow 2 en faisait un ``CronDataIntervalTimetable`` : le run
part à la **fin** de l'intervalle qu'il traite.

Le script calcule les deux prochains runs selon chaque lecture, l'hiver
et l'été, avec les classes du cœur d'Airflow (celles du scheduler).

Usage, depuis la racine du projet ::

    .venv/bin/python scripts/comparer_plannings.py
"""

from __future__ import annotations

from datetime import timedelta

import pendulum
from airflow.timetables.base import DataInterval, TimeRestriction, Timetable
from airflow.timetables.interval import CronDataIntervalTimetable
from airflow.timetables.trigger import CronTriggerTimetable

CRON = "0 7 * * *"
PARIS = "Europe/Paris"


def heure(instant: pendulum.DateTime) -> str:
    """Formate un instant en heure de Paris, avec son équivalent UTC."""
    paris = instant.in_tz(PARIS).strftime("%d/%m %H:%M %Z")
    return f"{paris} ({instant.in_tz('UTC').strftime('%H:%M')} UTC)"


def afficher_runs(timetable: Timetable, depuis: pendulum.DateTime, nombre: int = 2) -> None:
    """Affiche les ``nombre`` prochains runs d'un planning à partir d'un instant.

    Args:
        timetable: Planning du cœur d'Airflow, qui sait calculer les runs.
        depuis: Instant à partir duquel chercher (comme ``start_date``).
        nombre: Nombre de runs successifs à calculer.
    """
    restriction = TimeRestriction(earliest=depuis, latest=None, catchup=True)
    dernier: DataInterval | None = None
    for _ in range(nombre):
        info = timetable.next_dagrun_info(
            last_automated_data_interval=dernier, restriction=restriction
        )
        if info is None or info.data_interval is None:
            return
        intervalle = info.data_interval
        print(f"  déclenché le {heure(info.run_after)}")
        print(f"    intervalle : {heure(intervalle.start)} → {heure(intervalle.end)}")
        dernier = intervalle


def main() -> None:
    """Compare les deux lectures du cron, l'hiver puis l'été."""
    declencheur = CronTriggerTimetable(CRON, timezone=PARIS, interval=timedelta(0))
    intervalle = CronDataIntervalTimetable(CRON, timezone=PARIS)
    for saison, depuis in [
        ("hiver", pendulum.datetime(2026, 12, 17, 17, tz=PARIS)),
        ("été", pendulum.datetime(2026, 7, 1, 17, tz=PARIS)),
    ]:
        print(f"\n=== {saison}, à partir du {heure(depuis)}")
        print("Airflow 3, CronTriggerTimetable (ce DAG) :")
        afficher_runs(declencheur, depuis)
        print("Airflow 2, CronDataIntervalTimetable :")
        afficher_runs(intervalle, depuis)


if __name__ == "__main__":
    main()
