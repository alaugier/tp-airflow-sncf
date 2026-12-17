"""Inspecte la base SQLite du pipeline : schéma, volumes, totaux et empreintes.

Pour chaque table : son ordre ``CREATE TABLE`` (tel que pandas l'a écrit),
son nombre de lignes et une **empreinte** de son contenu (SHA-256 des lignes
triées, 16 premiers caractères). Deux bases dont les empreintes sont égales
ont le même contenu, quel que soit l'ordre physique des lignes : c'est ce qui
permet de vérifier qu'un nouveau run n'a rien changé (idempotence, Q19).

Vérifie aussi que les deux agrégats totalisent bien la table de faits.

Usage, depuis la racine du dépôt::

    .venv/bin/python scripts/inspecter_base.py [chemin/de/la/base.db]
"""

from __future__ import annotations

import hashlib
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

BASE = Path(__file__).resolve().parents[1] / "data" / "sncf_services_gare.db"
"""Base par défaut : celle que le DAG écrit dans le volume ``data/``."""

TABLES = ("fact_services_gare", "agg_services_par_gare", "agg_services_par_type")


def empreinte(conn: sqlite3.Connection, table: str) -> tuple[int, str]:
    """Calcule le nombre de lignes et l'empreinte du contenu d'une table.

    Args:
        conn: Connexion ouverte sur la base.
        table: Nom de la table (une des ``TABLES``, jamais une saisie libre).

    Returns:
        Le nombre de lignes et les 16 premiers caractères du SHA-256 des
        lignes triées.
    """
    lignes = sorted(repr(ligne) for ligne in conn.execute(f'SELECT * FROM "{table}"'))
    return len(lignes), hashlib.sha256("\n".join(lignes).encode()).hexdigest()[:16]


def main() -> None:
    """Affiche schéma, volumes, empreintes et totaux de la base."""
    chemin = Path(sys.argv[1]) if len(sys.argv) > 1 else BASE
    with closing(sqlite3.connect(chemin)) as conn:
        for table in TABLES:
            (schema,) = conn.execute(
                "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)
            ).fetchone()
            nombre, signature = empreinte(conn, table)
            print(f"{table} : {nombre} lignes, empreinte {signature}")
            print(" ".join(schema.split()))
        requetes = {
            "faits": "SELECT COUNT(*) FROM fact_services_gare",
            "par_gare": "SELECT SUM(service_count) FROM agg_services_par_gare",
            "par_type": "SELECT SUM(service_count) FROM agg_services_par_type",
        }
        faits, par_gare, par_type = (conn.execute(q).fetchone()[0] for q in requetes.values())
        print(f"Totaux : faits {faits}, somme par gare {par_gare}, somme par type {par_type}")


if __name__ == "__main__":
    main()
