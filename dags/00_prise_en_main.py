"""DAG minimal de prise en main (section 10 du TP).

Deux tâches TaskFlow qui écrivent dans les logs, exécutées l'une après
l'autre. Le DAG n'a pas de planification (``schedule=None``) : il ne
tourne que lorsqu'on le déclenche à la main.
"""

import logging

import pendulum
from airflow.sdk import dag, task

DATASET_ID = "service-d-attente-en-gare-api"
"""Identifiant du jeu de données SNCF Open Data étudié dans le TP."""

logger = logging.getLogger(__name__)


@dag(
    dag_id="00_prise_en_main",
    schedule=None,
    start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
    catchup=False,
    tags=["formation"],
)
def prise_en_main() -> None:
    """Déclare les tâches du DAG de prise en main et leur ordre."""

    @task
    def dire_bonjour() -> None:
        """Écrit un message de bienvenue dans les logs de la tâche."""
        logger.info("Bonjour depuis Airflow : premier DAG TaskFlow du TP SNCF.")

    @task
    def afficher_contexte() -> None:
        """Écrit dans les logs le nom du jeu de données étudié dans le TP."""
        logger.info("Jeu de données du TP : %s (SNCF Open Data)", DATASET_ID)

    dire_bonjour() >> afficher_contexte()


prise_en_main()
