"""Résume les logs d'un run du DAG ``sncf_services_gare``, tâche par tâche.

Airflow 3 écrit un fichier par tentative de tâche, au format JSON (un
événement par ligne), dans ``logs/dag_id=…/run_id=…/task_id=…/attempt=N.log``.
Ce script n'en garde que l'utile : les messages du module du DAG, et
tout événement de niveau ``warning`` ou plus grave (une exception, par
exemple), avec sa trace d'appels résumée. Les heures, en UTC dans les
logs, sont affichées en heure de Paris.

Usage, depuis la racine du projet ::

    .venv/bin/python scripts/resumer_logs.py <run_id>
    .venv/bin/python scripts/resumer_logs.py            # dernier run
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

DOSSIER_LOGS = Path(__file__).resolve().parent.parent / "logs" / "dag_id=sncf_services_gare"
ORDRE_TACHES = [
    "check_api",
    "extract_services",
    "transform_services",
    "check_quality",
    "load_sqlite",
    "validate_business_result",
]
NIVEAUX_GRAVES = {"warning", "error", "critical"}
PARIS = ZoneInfo("Europe/Paris")
LONGUEUR_MAX = 200
"""Longueur maximale d'un message d'exception affiché (les chaînes d'urllib3 dépassent 300)."""


def dernier_run() -> str:
    """Renvoie l'identifiant du run dont le dossier de logs a changé en dernier.

    Raises:
        SystemExit: Aucun run n'a encore de logs.
    """
    dossiers = sorted(DOSSIER_LOGS.glob("run_id=*"), key=lambda d: d.stat().st_mtime)
    if not dossiers:
        raise SystemExit(f"aucun log dans {DOSSIER_LOGS}")
    return dossiers[-1].name.removeprefix("run_id=")


def est_utile(evenement: dict[str, Any]) -> bool:
    """Dit si un événement mérite d'être affiché.

    Le module du DAG est chargé par Airflow sous un nom préfixé
    (``unusual_prefix_<empreinte>_sncf_services_gare``) : on le reconnaît à
    sa fin.
    """
    logger = str(evenement.get("logger", ""))
    return logger.endswith("_sncf_services_gare") or evenement.get("level") in NIVEAUX_GRAVES


def resumer_erreur(evenement: dict[str, Any]) -> list[str]:
    """Renvoie l'exception d'un événement (type, message, dernière ligne de code).

    Airflow range l'exception dans la clé ``error_detail`` : une liste
    d'exceptions enchaînées, chacune avec ses ``frames``.
    Les messages plus longs que ``LONGUEUR_MAX`` sont tronqués.
    """
    lignes = []
    for exception in evenement.get("error_detail") or []:
        message = str(exception.get("exc_value"))
        if len(message) > LONGUEUR_MAX:
            message = message[: LONGUEUR_MAX - 1] + "…"
        lignes.append(f"      {exception.get('exc_type')}: {message}")
        frames = exception.get("frames") or []
        if frames:
            f = frames[-1]
            ou = f"{f.get('filename')}:{f.get('lineno')}"
            lignes.append(f"      levée dans {ou} ({f.get('name')})")
    return lignes


def resumer(run_id: str) -> None:
    """Affiche, pour chaque tentative de chaque tâche du run, ses événements utiles.

    Args:
        run_id: Identifiant du run, par exemple ``manual__2026-12-17T13:04:38…``.
    """
    dossier = DOSSIER_LOGS / f"run_id={run_id}"
    if not dossier.is_dir():
        raise SystemExit(f"pas de logs pour le run {run_id}")
    print(f"run {run_id}")
    taches = sorted(
        dossier.glob("task_id=*"),
        key=lambda d: ORDRE_TACHES.index(d.name[8:]) if d.name[8:] in ORDRE_TACHES else 99,
    )
    for dossier_tache in taches:
        for fichier in sorted(dossier_tache.glob("attempt=*.log")):
            print(f"\n== {dossier_tache.name[8:]} ({fichier.stem})")
            for ligne in fichier.read_text(encoding="utf-8").splitlines():
                if not ligne.strip():
                    continue
                evenement = json.loads(ligne)
                if not est_utile(evenement):
                    continue
                horodatage = str(evenement.get("timestamp", "")).replace("Z", "+00:00")
                heure = datetime.fromisoformat(horodatage).astimezone(PARIS).strftime("%H:%M:%S")
                niveau = str(evenement.get("level", "")).upper()
                print(f"  {heure} {niveau:7} {evenement.get('event')}")
                for detail in resumer_erreur(evenement):
                    print(detail)


if __name__ == "__main__":
    resumer(sys.argv[1] if len(sys.argv) > 1 else dernier_run())
