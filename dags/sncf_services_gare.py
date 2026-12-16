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

from datetime import timedelta
from pathlib import Path

import pendulum
from airflow.sdk import dag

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
    """Déclare les tâches du pipeline SNCF et leurs dépendances.

    Les tâches seront ajoutées aux sections 14 à 20.
    """


sncf_services_gare()
