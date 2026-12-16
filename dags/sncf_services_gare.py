"""DAG SNCF : services d'attente en gare, de l'API Open Data à SQLite.

Pipeline quotidien du TP (parties 4 et 5), écrit avec l'API TaskFlow :
``check_api`` → ``extract_services`` → ``transform_services`` →
``check_quality`` → ``load_sqlite`` → ``validate_business_result``.

Section 13 : structure du DAG, constantes et chemins. Les tâches sont
ajoutées aux sections 14 à 20.

Tous les chemins sont ceux **vus depuis les conteneurs** : le dossier
``data/`` du projet y est monté sur ``/opt/airflow/data``
(``docker-compose.yaml``).
"""

import logging
from datetime import timedelta
from pathlib import Path

import pendulum
from airflow.sdk import dag, task

API_URL = (
    "https://ressources.data.sncf.com/api/explore/v2.1/catalog/datasets/"
    "service-d-attente-en-gare-api/records"
)
"""Point d'accès des enregistrements du jeu SNCF (API Explore v2.1)."""

DATA_DIR = Path("/opt/airflow/data")
"""Dossier de données, chemin absolu dans les conteneurs (volume lié à ``data/``)."""

RAW_FILE = DATA_DIR / "services_gare_raw.json"
"""Données brutes extraites de l'API (section 15)."""

CLEAN_FILE = DATA_DIR / "services_gare_clean.parquet"
"""Données nettoyées et typées (section 16)."""

DB_FILE = DATA_DIR / "sncf_services_gare.db"
"""Base SQLite analytique, livrable du TP (section 18)."""

TIMEOUT = 30
"""Délai maximal d'attente d'une réponse de l'API, en secondes."""

logger = logging.getLogger(__name__)


@dag(
    dag_id="sncf_services_gare",
    schedule=None,
    start_date=pendulum.datetime(2026, 1, 1, tz="Europe/Paris"),
    catchup=False,
    default_args={
        "retries": 2,
        "retry_delay": timedelta(minutes=2),
    },
    tags=["sncf", "open-data", "formation"],
)
def sncf_services_gare() -> None:
    """Déclare les tâches du pipeline SNCF et leurs dépendances."""

    @task
    def check_api() -> int:
        """Vérifie que l'API répond et annonce au moins un enregistrement.

        Une seule ligne est demandée (``limit=1``) : le but est de tester la
        source, pas de la lire. ``total_count`` donne pourtant le nombre
        total d'enregistrements disponibles.

        Returns:
            Le nombre d'enregistrements annoncé par l'API.

        Raises:
            requests.HTTPError: Si l'API répond par une erreur HTTP (4xx, 5xx).
            ValueError: Si l'API répond sans aucun enregistrement (Q13).
        """
        import requests

        response = requests.get(API_URL, params={"limit": 1}, timeout=TIMEOUT)
        response.raise_for_status()
        payload = response.json()

        total_count = int(payload.get("total_count", 0))
        if total_count == 0 or not payload.get("results"):
            raise ValueError(
                f"L'API ne renvoie aucun enregistrement (total_count={total_count}) : "
                "rien à extraire, le pipeline s'arrête."
            )

        logger.info("L'API annonce %s enregistrements", total_count)
        return total_count

    check_api()


sncf_services_gare()
