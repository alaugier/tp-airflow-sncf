"""Vérifie le modèle physique normalisé avec les données réelles du pipeline.

Crée en mémoire le schéma de ``docs/modele/mpd_normalise.sql``, y verse la
table de faits de ``data/sncf_services_gare.db`` (répartie entre ``gare``,
``type_service`` et ``proposer``), puis vérifie que :

- toutes les lignes entrent sans violer une contrainte (clés, formats) ;
- les vues d'agrégats donnent exactement les tables chargées par le DAG ;
- les contraintes refusent bien une donnée fautive.

Usage, depuis la racine du dépôt::

    .venv/bin/python scripts/verifier_modele.py
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
SCHEMA = RACINE / "docs" / "modele" / "mpd_normalise.sql"
BASE = RACINE / "data" / "sncf_services_gare.db"


def lignes_triees(conn: sqlite3.Connection, requete: str) -> list[tuple[object, ...]]:
    """Exécute une requête et trie son résultat, pour comparer deux tables.

    Args:
        conn: Connexion ouverte.
        requete: Requête SELECT.

    Returns:
        Les lignes, triées.
    """
    return sorted(conn.execute(requete).fetchall(), key=repr)


def main() -> None:
    """Charge les données réelles dans le modèle normalisé et compare."""
    with closing(sqlite3.connect(":memory:")) as conn:
        conn.executescript(SCHEMA.read_text(encoding="utf-8"))
        conn.execute("ATTACH DATABASE ? AS tp", (str(BASE),))
        conn.execute(
            "INSERT INTO gare SELECT DISTINCT station_code, station FROM tp.fact_services_gare"
        )
        conn.execute(
            "INSERT INTO type_service SELECT DISTINCT service_type FROM tp.fact_services_gare"
        )
        conn.execute(
            "INSERT INTO proposer "
            "SELECT station_code, service_type, snapshot_date FROM tp.fact_services_gare"
        )
        for table in ("gare", "type_service", "proposer"):
            (nombre,) = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()
            print(f"{table} : {nombre} lignes")
        print("clés étrangères orphelines :", conn.execute("PRAGMA foreign_key_check").fetchall())
        for vue in ("agg_services_par_gare", "agg_services_par_type"):
            egal = lignes_triees(conn, f"SELECT * FROM main.{vue}") == lignes_triees(
                conn, f"SELECT * FROM tp.{vue}"
            )
            print(f"vue {vue} identique à la table du DAG : {egal}")
        essais = {
            "code en minuscules": "INSERT INTO gare VALUES ('abc', 'Gare test')",
            "code sur 4 lettres": "INSERT INTO gare VALUES ('ABCD', 'Gare test')",
            "code avec un chiffre": "INSERT INTO gare VALUES ('AB1', 'Gare test')",
            "gare inconnue": "INSERT INTO proposer VALUES ('ZZZ', 'Baby-foot', '2026-12-17')",
            "doublon de clé": "INSERT INTO proposer SELECT * FROM proposer LIMIT 1",
            "date invalide": "INSERT INTO proposer VALUES ('ABL', 'Baby-foot', '17/12/2026')",
        }
        for nom, requete in essais.items():
            try:
                conn.execute(requete)
                print(f"refus attendu, non obtenu : {nom}")
            except sqlite3.IntegrityError as erreur:
                print(f"refusé ({nom}) : {erreur}")


if __name__ == "__main__":
    main()
