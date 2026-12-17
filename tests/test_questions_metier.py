"""Tests du script ``scripts/questions_metier.py`` (section 25).

Une petite base construite à la main fixe les deux pièges du script :
le classement doit rendre les égalités visibles (``RANK()`` calculé avant
la jointure), et une gare qui propose deux services de recharge ne doit
être comptée qu'une fois.
"""

from __future__ import annotations

import importlib.util
import sqlite3
from contextlib import closing
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "questions_metier.py"


@pytest.fixture(scope="module")
def questions() -> ModuleType:
    """Charge le script comme un module (``scripts/`` n'est pas un paquet)."""
    spec = importlib.util.spec_from_file_location("questions_metier", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def base(tmp_path: Path) -> Path:
    """Base à quatre gares : D a 4 types, A en a 3 (dont les deux recharges), B et C 1.

    Returns:
        Chemin de la base, avec les trois tables du DAG.
    """
    faits = [
        ("Power & Station", "Gare A", "AAA"),
        ("Rechargement portables et tablettes", "Gare A", "AAA"),
        ("Piano en libre service", "Gare A", "AAA"),
        ("Piano en libre service", "Gare B", "BBB"),
        ("Work & Station", "Gare C", "CCC"),
        ("Baby-foot", "Gare D", "DDD"),
        ("Distributeur d'Histoires Courtes", "Gare D", "DDD"),
        ("Piano en libre service", "Gare D", "DDD"),
        ("Work & Station", "Gare D", "DDD"),
    ]
    chemin = tmp_path / "base.db"
    with closing(sqlite3.connect(chemin)) as conn, conn:
        conn.execute(
            "CREATE TABLE fact_services_gare "
            "(service_type TEXT, station TEXT, station_code TEXT, snapshot_date TEXT)"
        )
        conn.executemany("INSERT INTO fact_services_gare VALUES (?, ?, ?, '2026-12-17')", faits)
        conn.execute(
            "CREATE TABLE agg_services_par_gare AS "
            "SELECT station, station_code, COUNT(*) AS service_count, "
            "COUNT(DISTINCT service_type) AS service_type_count "
            "FROM fact_services_gare GROUP BY station, station_code"
        )
        conn.execute(
            "CREATE TABLE agg_services_par_type AS "
            "SELECT service_type, COUNT(*) AS service_count, "
            "COUNT(DISTINCT station_code) AS station_count "
            "FROM fact_services_gare GROUP BY service_type"
        )
    return chemin


def resultat(base: Path, requete: str, params: tuple[str, ...] = ()) -> list[tuple]:
    """Exécute une requête du script sur la base de test.

    Args:
        base: Chemin de la base.
        requete: Requête SQL du script.
        params: Valeurs des paramètres ``?``.
    """
    with closing(sqlite3.connect(base)) as conn:
        return conn.execute(requete, params).fetchall()


def requete(questions: ModuleType, debut: str) -> str:
    """Renvoie la requête du script dont le titre commence par ``debut``."""
    return next(sql for titre, sql in questions.QUESTIONS if titre.startswith(debut))


def test_recharge_compte_une_gare_une_seule_fois(questions: ModuleType, base: Path) -> None:
    """La gare A a les deux services de recharge : 1 gare au total, pas 2."""
    lignes = resultat(base, questions.REQUETE_RECHARGE, questions.SERVICES_DE_RECHARGE * 2)
    assert dict(lignes) == {
        "Power & Station": 1,
        "Rechargement portables et tablettes": 1,
        "Au moins l'un des deux": 1,
    }


def test_diversite_classe_avant_la_jointure(questions: ModuleType, base: Path) -> None:
    """D (4 types) rang 1, A (3 types) rang 2, types abrégés et triés.

    Rangée après la jointure, A serait au rang 5 : les quatre lignes de D
    passeraient devant elle.
    """
    lignes = resultat(base, requete(questions, "3."))
    assert [(rang, code) for rang, _, code, _, _ in lignes] == [(1, "DDD"), (2, "AAA")]
    assert lignes[1][4] == "Piano, Power, Recharge"  # noms abrégés, triés sur le nom complet


def test_classement_et_egalites(questions: ModuleType, base: Path) -> None:
    """Question 1 : D et A passent le seuil de 3 ; 1 bis : B et C à égalité."""
    assert resultat(base, requete(questions, "1.")) == [
        (1, "Gare D", "DDD", 4),
        (2, "Gare A", "AAA", 3),
    ]
    assert resultat(base, requete(questions, "1 bis.")) == [(4, 1), (3, 1), (1, 2)]


def test_main_affiche_chaque_question(
    questions: ModuleType, base: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Le script s'exécute de bout en bout et affiche un bloc par question."""
    questions.main(base)
    sortie = capsys.readouterr().out
    assert "photographie du 2026-12-17" in sortie
    assert sortie.count("\n== ") + sortie.startswith("== ") == len(questions.QUESTIONS)
