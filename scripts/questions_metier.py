"""Répond aux questions métier de la section 25 en SQL, sur la base du DAG.

Cinq questions de l'énoncé, plus le contrôle qui éclaire Q28 (grain des
tables). Chaque requête est affichée avec son résultat, pour que la preuve
d'exécution montre à la fois la question, le SQL et la réponse.

Les classements utilisent ``RANK()`` plutôt qu'un simple ``LIMIT`` : les
égalités sont nombreuses (une gare propose au plus 4 types), et un
``LIMIT 10`` les trancherait en silence (section 19). Le rang est
calculé sur l'agrégat **avant** toute jointure : après une jointure avec
les faits, chaque gare compterait autant de lignes que de types, et les
rangs seraient faussés (erreur commise puis corrigée à la mise au point).

``GROUP_CONCAT(… ORDER BY …)`` demande SQLite 3.44 ou plus (3.45.1 sur le
poste ; le conteneur Airflow n'a que 3.40.1, mais le script tourne sur le
poste).

La base est ouverte en lecture seule (``mode=ro``) : le script ne peut ni
la modifier ni gêner un run du DAG.

Usage, depuis la racine du dépôt::

    .venv/bin/python scripts/questions_metier.py [chemin/de/la/base.db]
"""

from __future__ import annotations

import sqlite3
import sys
from contextlib import closing
from pathlib import Path

BASE = Path(__file__).resolve().parents[1] / "data" / "sncf_services_gare.db"
"""Base par défaut : celle que le DAG écrit dans le volume ``data/``."""

SERVICES_DE_RECHARGE = ("Rechargement portables et tablettes", "Power & Station")
"""Types qui servent à recharger un appareil. « Power & Station » : des vélos
pour recharger son smartphone ou sa tablette (fiche du jeu de données)."""

MARQUES = ", ".join("?" for _ in SERVICES_DE_RECHARGE)
REQUETE_RECHARGE = f"""
    SELECT service_type AS service, COUNT(DISTINCT station_code) AS gares
    FROM fact_services_gare
    WHERE service_type IN ({MARQUES})
    GROUP BY service_type
    UNION ALL
    SELECT 'Au moins l''un des deux', COUNT(DISTINCT station_code)
    FROM fact_services_gare
    WHERE service_type IN ({MARQUES})
    """
"""Question 4 : un total par service, puis l'union des deux. SQLite n'a pas
de ``ROLLUP`` : la dernière ligne vient d'un ``UNION ALL``, et
``COUNT(DISTINCT …)`` y compte une seule fois une gare qui propose les deux.
Les types passent en paramètres ``?`` (une fois par ``IN``)."""

NOMS_COURTS = {
    "Distributeur d'Histoires Courtes": "Histoires",
    "Piano en libre service": "Piano",
    "Rechargement portables et tablettes": "Recharge",
    "Work & Station": "Work",
    "Baby-foot": "Baby-foot",
    "Power & Station": "Power",
}
"""Noms abrégés des types, pour que la liste des types d'une gare tienne sur
une ligne (question 3). Les noms complets restent dans les autres questions."""

NOM_COURT = (
    "CASE f.service_type "
    + " ".join(
        "WHEN '{}' THEN '{}'".format(long.replace("'", "''"), court)
        for long, court in NOMS_COURTS.items()
    )
    + " ELSE f.service_type END"
)
"""Expression SQL qui abrège ``f.service_type`` ; un type inconnu garde son nom.
Les apostrophes des noms sont doublées, comme l'exige SQL."""

QUESTIONS: list[tuple[str, str]] = [
    (
        "1. Les gares qui proposent le plus de services (rangs 1 à 8, avant l'égalité)",
        """
        SELECT rang, station, station_code, service_count
        FROM (
            SELECT station, station_code, service_count,
                   RANK() OVER (ORDER BY service_count DESC) AS rang
            FROM agg_services_par_gare
        )
        WHERE service_count >= 3
        ORDER BY rang, station
        """,
    ),
    (
        "1 bis. Gares à égalité au niveau du 10e rang",
        """
        SELECT service_count, COUNT(*) AS gares
        FROM agg_services_par_gare
        GROUP BY service_count
        ORDER BY service_count DESC
        """,
    ),
    (
        "2. Les types de services les plus fréquents",
        """
        SELECT service_type, service_count AS gares_equipees,
               ROUND(100.0 * station_count
                     / (SELECT COUNT(*) FROM agg_services_par_gare), 1)
                   AS part_des_gares_pct
        FROM agg_services_par_type
        ORDER BY service_count DESC
        """,
    ),
    (
        "3. Les gares qui offrent la plus grande diversité de services",
        f"""
        SELECT r.rang, r.station, r.station_code, r.service_type_count,
               GROUP_CONCAT(
                   {NOM_COURT}, ', ' ORDER BY f.service_type
               ) AS types
        FROM (
            SELECT station, station_code, service_type_count,
                   RANK() OVER (ORDER BY service_type_count DESC) AS rang
            FROM agg_services_par_gare
        ) AS r
        JOIN fact_services_gare AS f USING (station_code)
        WHERE r.service_type_count >= 3
        GROUP BY r.station_code
        ORDER BY r.rang, r.station
        """,
    ),
    (
        "3 bis. Les deux classements diffèrent-ils ? (gares où les comptes divergent)",
        """
        SELECT COUNT(*) AS gares_ou_service_count_differe
        FROM agg_services_par_gare
        WHERE service_count <> service_type_count
        """,
    ),
    ("4. Combien de gares proposent une solution de recharge ?", REQUETE_RECHARGE),
    (
        "5. Les services concentrés dans un petit nombre de gares",
        """
        SELECT t.service_type, t.station_count AS gares,
               ROUND(100.0 * t.station_count
                     / (SELECT COUNT(*) FROM agg_services_par_gare), 1) AS part_pct,
               CASE WHEN t.station_count <= 5
                    THEN (SELECT GROUP_CONCAT(station, ', ')
                          FROM fact_services_gare AS f
                          WHERE f.service_type = t.service_type)
               END AS gares_concernees
        FROM agg_services_par_type AS t
        ORDER BY t.station_count
        """,
    ),
    (
        "5 bis. Où se trouve chaque service : seul dans sa gare, ou avec d'autres ?",
        """
        SELECT f.service_type,
               SUM(g.service_type_count = 1) AS seul_dans_sa_gare,
               SUM(g.service_type_count >= 2) AS avec_d_autres,
               ROUND(100.0 * SUM(g.service_type_count >= 2) / COUNT(*), 1)
                   AS pct_avec_d_autres
        FROM fact_services_gare AS f
        JOIN agg_services_par_gare AS g USING (station_code)
        GROUP BY f.service_type
        ORDER BY pct_avec_d_autres DESC
        """,
    ),
    (
        "5 ter. Poids des gares à plusieurs services",
        """
        SELECT SUM(service_type_count >= 2) AS gares_multiservices,
               COUNT(*) AS gares,
               SUM(CASE WHEN service_type_count >= 2 THEN service_count END)
                   AS leurs_services,
               SUM(service_count) AS services
        FROM agg_services_par_gare
        """,
    ),
    (
        "Q28. Grain des tables : une ligne de faits par couple gare × type",
        """
        SELECT
            (SELECT COUNT(*) FROM fact_services_gare) AS lignes_faits,
            (SELECT COUNT(*) FROM agg_services_par_gare) AS lignes_par_gare,
            (SELECT SUM(service_count) FROM agg_services_par_gare)
                AS somme_service_count,
            (SELECT COUNT(*) FROM (SELECT DISTINCT station_code, service_type
                                   FROM fact_services_gare)) AS couples_distincts
        """,
    ),
]
"""Questions (titre, requête SQL), dans l'ordre de l'énoncé."""


def afficher(curseur: sqlite3.Cursor) -> None:
    """Affiche le résultat d'une requête en colonnes alignées.

    Args:
        curseur: Curseur exécuté, dont ``description`` donne les en-têtes.
    """
    entetes = [colonne[0] for colonne in curseur.description]
    lignes = [["" if v is None else str(v) for v in ligne] for ligne in curseur]
    largeurs = [
        max(len(x) for x in [h, *(ligne[i] for ligne in lignes)]) for i, h in enumerate(entetes)
    ]
    print("  " + "  ".join(h.ljust(w) for h, w in zip(entetes, largeurs, strict=True)))
    for ligne in lignes:
        print("  " + "  ".join(v.ljust(w) for v, w in zip(ligne, largeurs, strict=True)))


def main(base: Path = BASE) -> None:
    """Exécute et affiche chaque question métier.

    Args:
        base: Chemin de la base SQLite produite par le DAG.
    """
    with closing(sqlite3.connect(f"file:{base}?mode=ro", uri=True)) as conn:
        (photo,) = conn.execute("SELECT MAX(snapshot_date) FROM fact_services_gare").fetchone()
        print(f"Base {base.name}, photographie du {photo}\n")
        for titre, requete in QUESTIONS:
            print(f"== {titre}")
            params = SERVICES_DE_RECHARGE * 2 if requete is REQUETE_RECHARGE else ()
            curseur = conn.execute(requete, params)
            afficher(curseur)
            print()


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else BASE)
