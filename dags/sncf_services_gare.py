"""DAG SNCF : services d'attente en gare, de l'API Open Data à SQLite.

Pipeline quotidien du TP (parties 4 et 5), écrit avec l'API TaskFlow :
``check_api`` → ``extract_services`` → ``transform_services`` →
``check_quality`` → ``load_sqlite`` → ``validate_business_result``.

Section 13 : structure du DAG, constantes et chemins. Les tâches sont
ajoutées aux sections 14 à 20 (faites : ``check_api``, ``extract_services``,
``transform_services``, ``check_quality``, ``load_sqlite``).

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

PAGE_SIZE = 100
"""Lignes demandées par appel ; l'API refuse ``limit`` au-delà de 100."""

PAGE_COUNT = 3
"""Pages lues au plus : 300 lignes, pour 252 disponibles au 16/12/2026."""

ORDER_BY = "gare, serviceattente"
"""Tri stable : la paire (gare, service) est unique, l'ordre est donc total (Q15)."""

BUSINESS_KEY = ["station_code", "service_type"]
"""Clé métier de la table de faits : un type de service dans une gare (Q16)."""

TOP_N = 10
"""Nombre maximal de gares dans le résultat de la validation métier."""

logger = logging.getLogger(__name__)


@dag(
    dag_id="sncf_services_gare",
    schedule="0 7 * * *",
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

    @task
    def extract_services() -> str:
        """Lit l'API page par page et écrit les enregistrements bruts en JSON.

        Au plus ``PAGE_COUNT`` pages de ``PAGE_SIZE`` lignes, triées par
        ``ORDER_BY`` pour que les pages se suivent sans recouvrement (Q15).
        La lecture s'arrête dès qu'une page est incomplète : c'était la
        dernière. Le fichier est écrit sous un nom temporaire puis renommé,
        pour qu'une extraction interrompue ne laisse jamais un JSON tronqué.

        Returns:
            Le chemin du fichier JSON écrit, transmis par XCom (Q14).

        Raises:
            requests.HTTPError: Si l'une des pages répond par une erreur HTTP.
        """
        import json

        import requests

        all_records: list[dict[str, str]] = []
        for page in range(PAGE_COUNT):
            params: dict[str, str | int] = {
                "limit": PAGE_SIZE,
                "offset": page * PAGE_SIZE,
                "order_by": ORDER_BY,
            }
            response = requests.get(API_URL, params=params, timeout=TIMEOUT)
            response.raise_for_status()
            records = response.json().get("results", [])
            all_records.extend(records)
            logger.info("Page %s : %s lignes", page + 1, len(records))

            if len(records) < PAGE_SIZE:
                break
        else:
            # La boucle est allée au bout sans « break » : la dernière page
            # était pleine, il reste peut-être des lignes au-delà du plafond.
            logger.warning(
                "Plafond de %s pages atteint : des enregistrements peuvent manquer",
                PAGE_COUNT,
            )

        DATA_DIR.mkdir(parents=True, exist_ok=True)
        temporaire = RAW_FILE.with_suffix(".json.tmp")
        temporaire.write_text(
            json.dumps(all_records, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        temporaire.replace(RAW_FILE)

        logger.info("Extraction terminée : %s lignes dans %s", len(all_records), RAW_FILE)
        return str(RAW_FILE)

    @task
    def transform_services(raw_path: str) -> str:
        """Nettoie les enregistrements bruts et les écrit en Parquet.

        Garde les trois colonnes utiles sous des noms stables, retire les
        espaces en bord de chaîne, met le code de gare en majuscules, date
        la photographie (Q17) et supprime les doublons de la clé métier
        (Q16). Mesuré le 16/12/2026 : les données brutes sont déjà propres
        (0 espace en bord, 0 code en minuscules, 0 doublon) ; ces étapes
        protègent contre une dégradation future de la source.

        Args:
            raw_path: Chemin du JSON brut, reçu par XCom de ``extract_services``.

        Returns:
            Le chemin du fichier Parquet écrit, transmis par XCom.

        Raises:
            KeyError: Si une colonne attendue manque dans les données brutes.
        """
        import io

        import pandas as pd

        # dtype=False : pas de conversion de type devinée par pandas, tout
        # reste texte. Mesuré : sans lui, une colonne de codes « 001 », « 002 »
        # devient les entiers 1, 2 (zéros perdus).
        df = pd.read_json(raw_path, dtype=False)

        # Noms vérifiés sur l'API (section 11, Q8), pas supposés.
        SERVICE_COL = "serviceattente"
        STATION_COL = "gare"
        CODE_COL = "trigramme"

        selected = [SERVICE_COL, STATION_COL, CODE_COL]
        df = df[selected].copy()

        df = df.rename(
            columns={
                SERVICE_COL: "service_type",
                STATION_COL: "station",
                CODE_COL: "station_code",
            }
        )

        for colonne in ("service_type", "station", "station_code"):
            df[colonne] = df[colonne].str.strip()

        df["station_code"] = df["station_code"].str.upper()

        # Une photographie quotidienne permet de suivre les évolutions.
        df["snapshot_date"] = pd.Timestamp.now(tz="Europe/Paris").date().isoformat()

        avant = len(df)
        df = df.drop_duplicates(subset=BUSINESS_KEY, keep="first").reset_index(drop=True)
        logger.info(
            "Transformation : %s lignes lues, %s doublons de la clé %s supprimés",
            avant,
            avant - len(df),
            BUSINESS_KEY,
        )

        temporaire = CLEAN_FILE.with_suffix(".parquet.tmp")
        df.to_parquet(temporaire, index=False)
        temporaire.replace(CLEAN_FILE)

        # df.info() écrit son résumé et renvoie None : print(df.info())
        # afficherait « None » en plus. On le capture dans un tampon texte.
        resume = io.StringIO()
        df.info(buf=resume)
        logger.info("Schéma écrit dans %s :\n%s", CLEAN_FILE, resume.getvalue())
        return str(CLEAN_FILE)

    @task
    def check_quality(clean_path: str) -> str:
        """Vérifie les règles bloquantes avant chargement ; échoue si l'une est fausse.

        Les cinq contrôles de l'énoncé : jeu non vide, gare et type de service
        renseignés, code de gare sur 3 lettres majuscules, clé métier unique
        (le TODO). Tous sont évalués et journalisés avant de conclure, pour
        voir d'un coup **tous** les contrôles en échec (Q18).

        Args:
            clean_path: Chemin du Parquet nettoyé, reçu par XCom.

        Returns:
            Le même chemin, transmis au chargement si tout est conforme.

        Raises:
            ValueError: Si au moins un contrôle échoue ; le message les nomme.
        """
        import pandas as pd

        df = pd.read_parquet(clean_path)

        # bool(...) : pandas renvoie des booléens numpy ; on les ramène au
        # type Python pour un journal et un message lisibles.
        checks = {
            "dataset_not_empty": bool(len(df) > 0),
            "station_not_null": bool(df["station"].notna().all()),
            "service_type_not_null": bool(df["service_type"].notna().all()),
            "station_code_format": bool(
                df["station_code"].str.fullmatch(r"[A-Z]{3}", na=False).all()
            ),
            "business_key_unique": bool(not df.duplicated(subset=BUSINESS_KEY).any()),
        }

        failed = [name for name, result in checks.items() if not result]

        for name, result in checks.items():
            logger.info("%s - %s", "OK" if result else "ECHEC", name)

        if failed:
            raise ValueError(f"Contrôles en échec : {failed}")

        return clean_path

    @task
    def load_sqlite(clean_path: str) -> str:
        """Charge la table de faits et les deux agrégats dans la base SQLite.

        Trois tables, chacune à son grain (section 12) : le fait (un type de
        service dans une gare), l'agrégat par gare et l'agrégat par type de
        service. Chaque table est **remplacée** (``if_exists="replace"``),
        comme le demande l'énoncé (Q19).

        Les trois tables sont écrites dans une base temporaire, qui remplace
        ensuite la base livrée en une seule opération : un échec en cours de
        chargement laisse l'ancienne base intacte. pandas valide chaque
        ``to_sql`` séparément, un rollback n'annulerait donc rien (mesuré).

        Args:
            clean_path: Chemin du Parquet contrôlé, reçu par XCom.

        Returns:
            Le chemin de la base SQLite, transmis à la validation métier.
        """
        import sqlite3
        from contextlib import closing

        import pandas as pd

        df = pd.read_parquet(clean_path)

        by_station = df.groupby(["station", "station_code"], as_index=False).agg(
            service_count=("service_type", "size"),
            service_type_count=("service_type", "nunique"),
        )

        by_type = df.groupby("service_type", as_index=False).agg(
            service_count=("station_code", "size"),
            station_count=("station_code", "nunique"),
        )

        # Base temporaire dans le même dossier : Path.replace n'est atomique
        # qu'au sein d'un même système de fichiers.
        tmp_file = DB_FILE.with_name(DB_FILE.name + ".tmp")
        tmp_file.unlink(missing_ok=True)
        try:
            # closing() ferme la connexion à la sortie : « with sqlite3.connect() »
            # seul gère la transaction mais laisse la connexion ouverte (mesuré).
            with closing(sqlite3.connect(tmp_file)) as conn:
                df.to_sql("fact_services_gare", conn, if_exists="replace", index=False)
                by_station.to_sql("agg_services_par_gare", conn, if_exists="replace", index=False)
                by_type.to_sql("agg_services_par_type", conn, if_exists="replace", index=False)
            tmp_file.replace(DB_FILE)
        except Exception:
            tmp_file.unlink(missing_ok=True)
            raise

        logger.info(
            "Chargé dans %s : %s faits, %s gares, %s types de service",
            DB_FILE,
            len(df),
            len(by_station),
            len(by_type),
        )
        return str(DB_FILE)

    @task
    def validate_business_result(database_path: str) -> None:
        """Affiche le top 10 des gares par diversité de services.

        Lit l'agrégat par gare écrit par ``load_sqlite`` et journalise les dix
        gares qui proposent le plus de types de service différents, puis le
        plus de services. Le nom de la gare, unique, départage les égalités :
        sans lui, l'ordre physique des lignes choisirait parmi les 32 gares à
        égalité au 10e rang (mesuré). Échoue si le résultat dépasse dix lignes.

        Args:
            database_path: Chemin de la base SQLite, reçu par XCom.

        Raises:
            ValueError: Si la requête renvoie plus de dix lignes.
        """
        import sqlite3
        from contextlib import closing

        import pandas as pd

        query = """
        SELECT
            station,
            station_code,
            service_count,
            service_type_count
        FROM agg_services_par_gare
        ORDER BY service_type_count DESC, service_count DESC, station
        LIMIT ?
        """

        with closing(sqlite3.connect(database_path)) as conn:
            result = pd.read_sql_query(query, conn, params=(TOP_N,))

        logger.info(
            "Top 10 des gares par diversité de services\n%s",
            result.to_string(index=False),
        )

        if len(result) > TOP_N:
            raise ValueError(f"{len(result)} lignes au lieu de {TOP_N} au plus")

    # Dans le corps du DAG, raw_path n'est pas encore le chemin : c'est une
    # référence (XComArg) vers l'XCom que extract_services écrira. Airflow la
    # remplace par la vraie chaîne à l'exécution ; mypy ne voit que le type
    # déclaré de la fonction, d'où l'exception ciblée.
    #
    # Passer le retour d'une tâche en argument d'une autre crée la dépendance
    # (Q21) : extract → transform → quality → load → validate.
    total_count = check_api()
    raw_path = extract_services()
    clean_path = transform_services(raw_path)  # type: ignore[arg-type]
    checked_path = check_quality(clean_path)  # type: ignore[arg-type]
    database_path = load_sqlite(checked_path)  # type: ignore[arg-type]
    validate_business_result(database_path)  # type: ignore[arg-type]

    # extract_services ne reçoit pas total_count : aucune dépendance n'est
    # déduite, et sans cette ligne check_api tournerait en parallèle de
    # l'extraction, sans pouvoir l'empêcher (mesuré). On l'impose donc.
    total_count >> raw_path


sncf_services_gare()
