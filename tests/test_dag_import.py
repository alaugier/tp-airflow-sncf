"""Tests de non-régression : les fichiers de DAG s'importent sans erreur.

Ces tests reproduisent hors Docker ce que fait le dag-processor d'Airflow :
parser le dossier ``dags/`` et collecter les erreurs d'import. Un DAG qui
casse à l'import disparaît de l'interface ; le test le signale avant la
fusion.
"""

from pathlib import Path

import pytest

DAGS_DIR = Path(__file__).resolve().parents[1] / "dags"


def _dag_files() -> list[Path]:
    """Liste les fichiers Python du dossier dags/.

    Returns:
        Les chemins des fichiers ``*.py`` (liste vide si le dossier n'existe pas).
    """
    if not DAGS_DIR.is_dir():
        return []
    return sorted(DAGS_DIR.glob("*.py"))


@pytest.mark.skipif(not _dag_files(), reason="aucun fichier de DAG pour l'instant")
def test_aucune_erreur_import() -> None:
    """Vérifie que le DagBag ne contient aucune erreur d'import."""
    from airflow.dag_processing.dagbag import DagBag

    dagbag = DagBag(dag_folder=str(DAGS_DIR))

    assert dagbag.import_errors == {}, dagbag.import_errors
    assert len(dagbag.dags) >= 1
