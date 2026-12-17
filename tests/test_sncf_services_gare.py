"""Tests de non-régression du DAG ``sncf_services_gare`` (structure et tâches).

Ils fixent les choix des sections 13 et 23 : un changement involontaire de
planification, de rattrapage, de relances ou de chemins fait échouer la CI.
"""

from datetime import timedelta
from pathlib import Path
from typing import Any

import pendulum
import pytest

DAGS_DIR = Path(__file__).resolve().parents[1] / "dags"


@pytest.fixture(scope="module")
def dag() -> Any:
    """Charge le DAG ``sncf_services_gare`` depuis le dossier dags/.

    Returns:
        L'objet DAG construit par Airflow.
    """
    from airflow.dag_processing.dagbag import DagBag

    dagbag = DagBag(dag_folder=str(DAGS_DIR / "sncf_services_gare.py"))
    assert dagbag.import_errors == {}, dagbag.import_errors
    return dagbag.dags["sncf_services_gare"]


def test_planification_quotidienne_sans_rattrapage(dag: Any) -> None:
    """Vérifie le planning quotidien de 7 h (section 23) et l'absence de rattrapage (Q12)."""
    assert dag.schedule == "0 7 * * *"
    assert dag.catchup is False
    # Airflow stocke start_date en UTC (31/12/2025 à 23 h) et garde le fuseau
    # du DAG à part : le calendrier reste celui de Paris.
    assert dag.start_date == pendulum.datetime(2026, 1, 1, tz="Europe/Paris")
    assert dag.start_date.utcoffset() == timedelta(0)
    assert dag.timezone.name == "Europe/Paris"


def test_planning_declenche_a_7h_paris_sans_intervalle(dag: Any) -> None:
    """Vérifie que le cron est un déclencheur à heure fixe, sans intervalle de données (Q26).

    Airflow 3 (``create_cron_data_intervals=False``) transforme la chaîne cron
    en ``CronTriggerTimetable`` : le run part à l'heure dite, et son
    intervalle de données est vide (début = fin = heure de déclenchement).
    """
    tt = dag.timetable
    assert type(tt).__name__ == "CronTriggerTimetable"
    assert tt.expression == "0 7 * * *"
    assert str(tt.timezone) == "Europe/Paris"
    assert tt.interval == timedelta(0)


@pytest.mark.parametrize(
    ("depuis", "heure_utc"),
    [
        (pendulum.datetime(2026, 12, 17, 17, tz="Europe/Paris"), 6),  # hiver, CET
        (pendulum.datetime(2026, 7, 1, 17, tz="Europe/Paris"), 5),  # été, CEST
    ],
)
def test_prochain_run_a_7h_heure_de_paris(dag: Any, depuis: Any, heure_utc: int) -> None:
    """Calcule le prochain run comme le scheduler : 7 h à Paris, été comme hiver.

    Le DAG chargé hors d'Airflow décrit le planning (classe du SDK) ; le
    calcul est fait par la classe du cœur, construite avec les mêmes
    paramètres.
    """
    from airflow.timetables.base import TimeRestriction
    from airflow.timetables.trigger import CronTriggerTimetable

    tt = dag.timetable
    coeur = CronTriggerTimetable(tt.expression, timezone=str(tt.timezone), interval=tt.interval)
    info = coeur.next_dagrun_info(
        last_automated_data_interval=None,
        restriction=TimeRestriction(earliest=depuis, latest=None, catchup=True),
    )
    assert info is not None
    paris = info.run_after.in_tz("Europe/Paris")
    assert (paris.day, paris.hour, paris.minute) == (depuis.day + 1, 7, 0)
    assert info.run_after.in_tz("UTC").hour == heure_utc
    intervalle = info.data_interval
    assert intervalle is not None
    assert intervalle.start == intervalle.end == info.run_after


def test_relances_par_defaut(dag: Any) -> None:
    """Vérifie les 2 relances espacées de 2 minutes héritées par les tâches."""
    assert dag.default_args["retries"] == 2
    assert dag.default_args["retry_delay"] == timedelta(minutes=2)


@pytest.mark.parametrize(
    ("tache", "amont"),
    [
        ("check_api", set()),
        ("extract_services", {"check_api"}),
        ("transform_services", {"extract_services"}),
        ("check_quality", {"transform_services"}),
        ("load_sqlite", {"check_quality"}),
        ("validate_business_result", {"load_sqlite"}),
    ],
)
def test_dependances_en_chaine(dag: Any, tache: str, amont: set[str]) -> None:
    """Vérifie la chaîne des six tâches (section 20, Q21).

    ``check_api`` → ``extract_services`` est la seule dépendance déclarée
    par ``>>`` : sans elle, ``extract_services`` n'aurait aucune tâche amont
    et ``check_api`` tournerait en parallèle (mesuré).
    """
    assert dag.get_task(tache).upstream_task_ids == amont


def test_chemins_absolus_dans_le_volume() -> None:
    """Vérifie que les fichiers sont sous /opt/airflow/data, en absolu (Q11)."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("dag_sncf", DAGS_DIR / "sncf_services_gare.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    for chemin in (module.RAW_FILE, module.CLEAN_FILE, module.DB_FILE):
        assert chemin.is_absolute()
        assert chemin.parent == Path("/opt/airflow/data")


def test_pas_d_import_lourd_en_tete() -> None:
    """Vérifie que pandas et requests ne sont pas importés au premier niveau.

    Le code de premier niveau est réexécuté à chaque analyse du fichier
    (décision de la section 13).
    """
    import ast

    arbre = ast.parse((DAGS_DIR / "sncf_services_gare.py").read_text(encoding="utf-8"))
    modules = set()
    for noeud in arbre.body:
        if isinstance(noeud, ast.Import):
            modules |= {alias.name.split(".")[0] for alias in noeud.names}
        elif isinstance(noeud, ast.ImportFrom) and noeud.module:
            modules.add(noeud.module.split(".")[0])
    assert not modules & {"pandas", "requests"}


def _reponse_api(payload: dict[str, Any], statut: int = 200) -> Any:
    """Fabrique une fausse réponse HTTP de l'API SNCF.

    Args:
        payload: Corps JSON renvoyé par ``.json()``.
        statut: Code HTTP ; à partir de 400, ``raise_for_status`` lève une erreur.

    Returns:
        Un objet qui imite ``requests.Response``.
    """
    from unittest.mock import MagicMock

    import requests

    reponse = MagicMock()
    reponse.json.return_value = payload
    if statut >= 400:
        reponse.raise_for_status.side_effect = requests.HTTPError(f"{statut} Client Error")
    return reponse


@pytest.mark.parametrize(
    ("payload", "attendu"),
    [
        ({"total_count": 252, "results": [{"trigramme": "NMS"}]}, 252),
        ({"total_count": 1, "results": [{"trigramme": "ANG"}]}, 1),
    ],
)
def test_check_api_renvoie_le_total(dag: Any, payload: dict[str, Any], attendu: int) -> None:
    """Vérifie que check_api renvoie total_count quand l'API a des résultats."""
    from unittest.mock import patch

    with patch("requests.get", return_value=_reponse_api(payload)):
        assert dag.get_task("check_api").python_callable() == attendu


@pytest.mark.parametrize(
    "payload",
    [
        {"total_count": 0, "results": []},  # réponse réelle d'un filtre sans résultat (HTTP 200)
        {"total_count": 5, "results": []},  # incohérente : un total sans enregistrement
        {},  # clés absentes
    ],
)
def test_check_api_echoue_sans_resultat(dag: Any, payload: dict[str, Any]) -> None:
    """Vérifie que check_api lève une erreur si l'API ne renvoie rien (Q13)."""
    from unittest.mock import patch

    with (
        patch("requests.get", return_value=_reponse_api(payload)),
        pytest.raises(ValueError, match="aucun enregistrement"),
    ):
        dag.get_task("check_api").python_callable()


def test_check_api_propage_une_erreur_http(dag: Any) -> None:
    """Vérifie qu'une erreur HTTP de l'API fait échouer check_api."""
    from unittest.mock import patch

    import requests

    with (
        patch("requests.get", return_value=_reponse_api({}, statut=404)),
        pytest.raises(requests.HTTPError),
    ):
        dag.get_task("check_api").python_callable()


def _fausse_api(donnees: list[dict[str, str]], apres_page_1: Any = None) -> Any:
    """Fabrique un faux ``requests.get`` qui découpe ``donnees`` comme l'API.

    Chaque appel renvoie ``donnees[offset : offset + limit]``, comme l'API
    Explore avec ``limit`` et ``offset``.

    Args:
        donnees: Enregistrements « côté serveur », déjà dans l'ordre du tri.
        apres_page_1: Fonction appelée après le premier appel, pour modifier
            les données entre deux pages (Q15).

    Returns:
        Une fonction à passer en ``side_effect`` de ``patch``.
    """
    appels = 0

    def get(url: str, params: dict[str, Any], timeout: int) -> Any:
        nonlocal appels
        debut = params["offset"]
        page = donnees[debut : debut + params["limit"]]
        appels += 1
        if appels == 1 and apres_page_1 is not None:
            apres_page_1(donnees)
        return _reponse_api({"total_count": len(donnees), "results": page})

    return get


def _trigramme(rang: int) -> str:
    """Fabrique un code de 3 lettres majuscules distinct par rang (AAA, AAB…).

    Args:
        rang: Numéro de l'enregistrement, de 0 à 17 575.

    Returns:
        Le code, conforme au contrôle ``station_code_format``.
    """
    return "".join(chr(65 + rang // 26**k % 26) for k in (2, 1, 0))


def _enregistrements(nombre: int) -> list[dict[str, str]]:
    """Fabrique ``nombre`` enregistrements distincts, triés par gare puis service.

    Args:
        nombre: Nombre d'enregistrements voulus.

    Returns:
        Des enregistrements aux trois clés du jeu SNCF.
    """
    return [
        {"gare": f"Gare {i:03d}", "trigramme": _trigramme(i), "serviceattente": "Piano"}
        for i in range(nombre)
    ]


@pytest.fixture
def extraire(dag: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    """Renvoie la fonction de ``extract_services``, qui écrit dans ``tmp_path``.

    Les constantes du DAG sont lues dans les globales du module du DAG :
    on les remplace le temps du test, pour ne pas écrire dans /opt/airflow.

    Returns:
        La fonction Python de la tâche ``extract_services``.
    """
    fonction = dag.get_task("extract_services").python_callable
    monkeypatch.setitem(fonction.__globals__, "DATA_DIR", tmp_path)
    monkeypatch.setitem(fonction.__globals__, "RAW_FILE", tmp_path / "brut.json")
    return fonction


@pytest.mark.parametrize(
    ("nombre", "appels_attendus"),
    [
        (252, 3),  # le jeu réel : 100 + 100 + 52, la page 3 incomplète arrête
        (140, 2),  # 100 + 40 : s'arrête dès la page 2
        (200, 3),  # 100 + 100 + 0 : une page vide confirme la fin
    ],
)
def test_extract_services_lit_toutes_les_pages(
    extraire: Any, tmp_path: Path, nombre: int, appels_attendus: int
) -> None:
    """Vérifie la pagination, l'arrêt sur la dernière page et le fichier écrit."""
    import json
    from unittest.mock import patch

    donnees = _enregistrements(nombre)
    with patch("requests.get", side_effect=_fausse_api(donnees)) as faux_get:
        chemin = extraire()

    assert chemin == str(tmp_path / "brut.json")
    assert json.loads(Path(chemin).read_text(encoding="utf-8")) == donnees
    assert faux_get.call_count == appels_attendus
    params = [appel.kwargs["params"] for appel in faux_get.call_args_list]
    assert [p["offset"] for p in params] == [0, 100, 200][:appels_attendus]
    assert {p["order_by"] for p in params} == {"gare, serviceattente"}
    assert not (tmp_path / "brut.json.tmp").exists()


def test_extract_services_signale_le_plafond(
    extraire: Any, caplog: pytest.LogCaptureFixture
) -> None:
    """Vérifie l'avertissement quand les 3 pages sont pleines (lignes au-delà)."""
    from unittest.mock import patch

    with patch("requests.get", side_effect=_fausse_api(_enregistrements(350))):
        extraire()
    assert "Plafond de 3 pages atteint" in caplog.text


def test_extract_services_n_ecrit_rien_si_une_page_echoue(extraire: Any, tmp_path: Path) -> None:
    """Vérifie qu'une erreur HTTP en page 2 fait échouer la tâche sans fichier."""
    from unittest.mock import patch

    import requests

    reponses = [
        _reponse_api({"results": _enregistrements(100)}),
        _reponse_api({}, statut=503),
    ]
    with patch("requests.get", side_effect=reponses), pytest.raises(requests.HTTPError):
        extraire()
    assert list(tmp_path.iterdir()) == []


def test_insertion_entre_deux_pages_duplique_une_ligne(extraire: Any) -> None:
    """Montre la limite de la pagination par offset (Q15), même avec un tri stable.

    Une ligne qui se range en tête est ajoutée après la lecture de la page 1 :
    tout glisse d'un rang, la dernière ligne de la page 1 revient en tête de
    la page 2. Le tri rend l'effet reproductible, il ne l'empêche pas. Suite
    du scénario : ``test_insertion_entre_pages_passe_les_controles``.
    """
    import json
    from unittest.mock import patch

    donnees = _enregistrements(252)
    nouvelle = {"gare": "Abbeville", "trigramme": "ZZZ", "serviceattente": "Piano"}
    with patch(
        "requests.get",
        side_effect=_fausse_api(donnees, apres_page_1=lambda d: d.insert(0, nouvelle)),
    ):
        chemin = extraire()

    lus = json.loads(Path(chemin).read_text(encoding="utf-8"))
    cles = [(r["gare"], r["serviceattente"]) for r in lus]
    assert len(lus) == 253  # 100 + 100 + 53 : autant que le serveur en compte…
    assert len(set(cles)) == 252  # … mais une ligne est lue deux fois
    assert nouvelle not in lus  # et la nouvelle n'est jamais lue


@pytest.fixture
def transformer(dag: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    """Renvoie la fonction de ``transform_services``, qui écrit dans ``tmp_path``.

    Returns:
        La fonction Python de la tâche ``transform_services``.
    """
    fonction = dag.get_task("transform_services").python_callable
    monkeypatch.setitem(fonction.__globals__, "CLEAN_FILE", tmp_path / "propre.parquet")
    return fonction


def _ecrire_brut(dossier: Path, enregistrements: list[dict[str, str]]) -> str:
    """Écrit un faux fichier brut, comme ``extract_services``.

    Args:
        dossier: Dossier où écrire le fichier.
        enregistrements: Enregistrements au format de l'API.

    Returns:
        Le chemin du fichier, tel que l'XCom le transmettrait.
    """
    import json

    chemin = dossier / "brut.json"
    chemin.write_text(json.dumps(enregistrements, ensure_ascii=False), encoding="utf-8")
    return str(chemin)


def test_transform_services_nettoie_renomme_et_date(transformer: Any, tmp_path: Path) -> None:
    """Vérifie colonnes, nettoyage des chaînes, majuscules et date de photographie."""
    import pandas as pd

    brut = _ecrire_brut(
        tmp_path,
        [
            {"serviceattente": " Piano en libre service ", "gare": " Ablon", "trigramme": "abl "},
            {"serviceattente": "Baby-foot", "gare": "Nantes", "trigramme": "NTS", "autre": "x"},
        ],
    )
    chemin = transformer(brut)

    df = pd.read_parquet(chemin)
    assert list(df.columns) == ["service_type", "station", "station_code", "snapshot_date"]
    assert df.loc[0, "service_type"] == "Piano en libre service"
    assert df.loc[0, "station"] == "Ablon"
    assert df.loc[0, "station_code"] == "ABL"
    aujourd_hui = pd.Timestamp.now(tz="Europe/Paris").date().isoformat()
    assert set(df["snapshot_date"]) == {aujourd_hui}
    assert not (tmp_path / "propre.parquet.tmp").exists()


def test_transform_services_supprime_les_doublons_de_la_cle(
    transformer: Any, tmp_path: Path
) -> None:
    """Vérifie la déduplication sur (station_code, service_type), après nettoyage (Q16).

    « abl » et « ABL  » ne deviennent identiques qu'après strip et upper :
    la déduplication doit venir après le nettoyage. Deux services différents
    dans la même gare, eux, sont gardés.
    """
    import pandas as pd

    brut = _ecrire_brut(
        tmp_path,
        [
            {"serviceattente": "Piano", "gare": "Ablon", "trigramme": "abl"},
            {"serviceattente": "Piano ", "gare": "Ablon", "trigramme": "ABL  "},
            {"serviceattente": "Baby-foot", "gare": "Ablon", "trigramme": "ABL"},
        ],
    )
    df = pd.read_parquet(transformer(brut))
    assert len(df) == 2
    assert not df.duplicated(["station_code", "service_type"]).any()


def test_transform_services_garde_les_codes_en_texte(transformer: Any, tmp_path: Path) -> None:
    """Vérifie qu'un code numérique garde ses zéros (``dtype=False``)."""
    import pandas as pd

    brut = _ecrire_brut(
        tmp_path,
        [
            {"serviceattente": "Piano", "gare": "Gare 1", "trigramme": "001"},
            {"serviceattente": "Piano", "gare": "Gare 2", "trigramme": "002"},
        ],
    )
    df = pd.read_parquet(transformer(brut))
    assert df["station_code"].tolist() == ["001", "002"]


def test_transform_services_echoue_si_une_colonne_manque(transformer: Any, tmp_path: Path) -> None:
    """Vérifie qu'un changement de nom de champ dans l'API arrête la tâche."""
    brut = _ecrire_brut(tmp_path, [{"service": "Piano", "gare": "Ablon", "trigramme": "ABL"}])
    with pytest.raises(KeyError, match="serviceattente"):
        transformer(brut)


def _ecrire_propre(dossier: Path, lignes: list[dict[str, Any]]) -> str:
    """Écrit un faux Parquet nettoyé, comme ``transform_services``.

    Args:
        dossier: Dossier où écrire le fichier.
        lignes: Lignes aux colonnes de la table nettoyée.

    Returns:
        Le chemin du fichier, tel que l'XCom le transmettrait.
    """
    import pandas as pd

    colonnes = ["service_type", "station", "station_code", "snapshot_date"]
    chemin = dossier / "propre.parquet"
    pd.DataFrame(lignes, columns=colonnes).to_parquet(chemin, index=False)
    return str(chemin)


def _ligne(service: Any = "Piano", gare: Any = "Ablon", code: Any = "ABL") -> dict[str, Any]:
    """Fabrique une ligne nettoyée, conforme par défaut.

    Returns:
        Une ligne de la table nettoyée.
    """
    return {
        "service_type": service,
        "station": gare,
        "station_code": code,
        "snapshot_date": "2026-12-16",
    }


def test_check_quality_laisse_passer_des_donnees_conformes(dag: Any, tmp_path: Path) -> None:
    """Vérifie que des données conformes passent et que le chemin est transmis."""
    chemin = _ecrire_propre(tmp_path, [_ligne(), _ligne(service="Baby-foot")])
    assert dag.get_task("check_quality").python_callable(chemin) == chemin


@pytest.mark.parametrize(
    ("lignes", "controle"),
    [
        ([], "dataset_not_empty"),
        ([_ligne(gare=None)], "station_not_null"),
        ([_ligne(service=None)], "service_type_not_null"),
        ([_ligne(code="AB1")], "station_code_format"),
        ([_ligne(code="abl")], "station_code_format"),
        ([_ligne(code="ABLX")], "station_code_format"),
        ([_ligne(code=None)], "station_code_format"),
        ([_ligne(), _ligne(gare="Ablon bis")], "business_key_unique"),
    ],
)
def test_check_quality_echoue_et_nomme_le_controle(
    dag: Any, tmp_path: Path, lignes: list[dict[str, Any]], controle: str
) -> None:
    """Vérifie chaque contrôle : une donnée fautive fait échouer la tâche (Q18)."""
    chemin = _ecrire_propre(tmp_path, lignes)
    with pytest.raises(ValueError, match=controle):
        dag.get_task("check_quality").python_callable(chemin)


def test_check_quality_liste_tous_les_controles_en_echec(dag: Any, tmp_path: Path) -> None:
    """Vérifie que tous les contrôles sont évalués avant d'échouer, pas seulement le premier."""
    chemin = _ecrire_propre(tmp_path, [_ligne(gare=None, code="ab")])
    with pytest.raises(ValueError) as erreur:
        dag.get_task("check_quality").python_callable(chemin)
    assert "station_not_null" in str(erreur.value)
    assert "station_code_format" in str(erreur.value)


def test_insertion_entre_pages_passe_les_controles(
    dag: Any, extraire: Any, transformer: Any
) -> None:
    """Montre ce que les contrôles ne voient pas dans le scénario de Q15.

    Le doublon lu deux fois est supprimé par la déduplication de la
    transformation ; la ligne jamais lue ne laisse aucune trace. Le jeu final
    est cohérent (252 clés uniques, contrôles au vert) mais incomplet : le
    serveur en comptait 253.
    """
    from unittest.mock import patch

    import pandas as pd

    donnees = _enregistrements(252)
    nouvelle = {"gare": "Abbeville", "trigramme": "ZZZ", "serviceattente": "Piano"}
    with patch(
        "requests.get",
        side_effect=_fausse_api(donnees, apres_page_1=lambda d: d.insert(0, nouvelle)),
    ):
        propre = transformer(extraire())

    assert dag.get_task("check_quality").python_callable(propre) == propre
    df = pd.read_parquet(propre)
    assert len(df) == 252 and len(donnees) == 253
    assert "ZZZ" not in set(df["station_code"])


@pytest.fixture
def charger(dag: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    """Renvoie la fonction de ``load_sqlite``, qui écrit la base dans ``tmp_path``.

    Returns:
        La fonction Python de la tâche ``load_sqlite``.
    """
    fonction = dag.get_task("load_sqlite").python_callable
    monkeypatch.setitem(fonction.__globals__, "DB_FILE", tmp_path / "base.db")
    return fonction


def _lire_tables(chemin: str) -> dict[str, Any]:
    """Relit les trois tables de la base, triées pour être comparables.

    Args:
        chemin: Chemin de la base SQLite.

    Returns:
        Les trois tables, par nom.
    """
    import sqlite3
    from contextlib import closing

    import pandas as pd

    tables = {}
    with closing(sqlite3.connect(chemin)) as conn:
        for nom in ("fact_services_gare", "agg_services_par_gare", "agg_services_par_type"):
            table = pd.read_sql_query(f"SELECT * FROM {nom}", conn)
            tables[nom] = table.sort_values(list(table.columns)).reset_index(drop=True)
    return tables


def test_load_sqlite_charge_trois_tables_a_leur_grain(charger: Any, tmp_path: Path) -> None:
    """Vérifie le grain de chaque table et que les agrégats totalisent le fait."""
    propre = _ecrire_propre(
        tmp_path,
        [_ligne(), _ligne(service="Baby-foot"), _ligne(gare="Nantes", code="NTS")],
    )
    tables = _lire_tables(charger(propre))

    fait = tables["fact_services_gare"]
    par_gare = tables["agg_services_par_gare"].set_index("station_code")
    par_type = tables["agg_services_par_type"].set_index("service_type")
    assert len(fait) == 3
    assert list(par_gare.columns) == ["station", "service_count", "service_type_count"]
    assert par_gare.loc["ABL", "service_count"] == 2
    assert par_gare.loc["NTS", "service_count"] == 1
    assert list(par_type.columns) == ["service_count", "station_count"]
    assert par_type.loc["Piano", "station_count"] == 2
    assert par_gare["service_count"].sum() == par_type["service_count"].sum() == len(fait)


def test_load_sqlite_rejoue_sans_doublon(charger: Any, tmp_path: Path) -> None:
    """Vérifie l'idempotence : deux chargements identiques donnent la même base (Q19)."""
    propre = _ecrire_propre(tmp_path, [_ligne(), _ligne(service="Baby-foot")])
    premier = _lire_tables(charger(propre))
    second = _lire_tables(charger(propre))
    for nom, table in premier.items():
        assert table.equals(second[nom]), nom
    assert len(second["fact_services_gare"]) == 2


def test_load_sqlite_remplace_l_etat_precedent(charger: Any, tmp_path: Path) -> None:
    """Vérifie qu'un service disparu de la source disparaît aussi de la base."""
    charger(_ecrire_propre(tmp_path, [_ligne(), _ligne(gare="Nantes", code="NTS")]))
    tables = _lire_tables(charger(_ecrire_propre(tmp_path, [_ligne()])))
    assert tables["fact_services_gare"]["station_code"].tolist() == ["ABL"]
    assert tables["agg_services_par_gare"]["station_code"].tolist() == ["ABL"]


def test_load_sqlite_echec_en_cours_laisse_l_ancienne_base(
    charger: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Vérifie l'atomicité : si la troisième table échoue, la base précédente reste intacte.

    Sans base temporaire, le fait serait déjà remplacé et l'agrégat en
    échec resterait vide (mesuré : pandas valide chaque ``to_sql``).
    """
    import pandas as pd

    avant = _lire_tables(charger(_ecrire_propre(tmp_path, [_ligne()])))
    original = pd.DataFrame.to_sql

    def to_sql_en_panne(self: Any, name: str, *args: Any, **kwargs: Any) -> Any:
        if name == "agg_services_par_type":
            raise RuntimeError("panne simulée")
        return original(self, name, *args, **kwargs)

    monkeypatch.setattr(pd.DataFrame, "to_sql", to_sql_en_panne)
    nouveau = _ecrire_propre(tmp_path, [_ligne(), _ligne(gare="Nantes", code="NTS")])
    with pytest.raises(RuntimeError, match="panne simulée"):
        charger(nouveau)

    apres = _lire_tables(str(tmp_path / "base.db"))
    for nom, table in avant.items():
        assert table.equals(apres[nom]), nom
    assert list(tmp_path.glob("*.tmp")) == []


# --- Section 19 : validate_business_result -----------------------------------

SERVICES = ["Piano", "Baby-foot", "Work & Station", "Rechargement"]


def _base_de_gares(charger: Any, dossier: Path, nombre: int) -> str:
    """Charge une base où la gare de rang ``i`` propose ``1 + i // 3`` types (4 au plus).

    Args:
        charger: Fonction de ``load_sqlite`` (fixture ``charger``).
        dossier: Dossier temporaire du test.
        nombre: Nombre de gares.

    Returns:
        Le chemin de la base, tel que l'XCom de ``load_sqlite`` le transmettrait.
    """
    lignes = [
        _ligne(service=service, gare=f"Gare {_trigramme(rang)}", code=_trigramme(rang))
        for rang in range(nombre)
        for service in SERVICES[: min(4, 1 + rang // 3)]
    ]
    return str(charger(_ecrire_propre(dossier, lignes)))


@pytest.fixture
def valider(dag: Any, monkeypatch: pytest.MonkeyPatch) -> tuple[Any, list[Any]]:
    """Renvoie la fonction de ``validate_business_result`` et les résultats qu'elle a lus.

    La tâche ne renvoie rien : on espionne ``pandas.read_sql_query`` pour
    récupérer le tableau qu'elle obtient, sans changer son comportement.

    Returns:
        La fonction de la tâche et la liste (remplie à l'appel) des résultats lus.
    """
    import pandas as pd

    lus: list[Any] = []
    original = pd.read_sql_query

    def espion(*args: Any, **kwargs: Any) -> Any:
        resultat = original(*args, **kwargs)
        lus.append(resultat)
        return resultat

    monkeypatch.setattr(pd, "read_sql_query", espion)
    return dag.get_task("validate_business_result").python_callable, lus


def test_validate_business_result_garde_les_dix_gares_les_plus_diverses(
    charger: Any, valider: tuple[Any, list[Any]], tmp_path: Path
) -> None:
    """Vérifie le top 10 sur 12 gares : les plus diverses d'abord, 10 lignes."""
    fonction, lus = valider
    fonction(_base_de_gares(charger, tmp_path, 12))
    (resultat,) = lus
    assert len(resultat) == 10
    diversite = resultat["service_type_count"].tolist()
    assert diversite[:3] == [4, 4, 4]
    assert diversite == sorted(diversite, reverse=True)


def test_validate_business_result_accepte_moins_de_dix_gares(
    charger: Any, valider: tuple[Any, list[Any]], tmp_path: Path
) -> None:
    """Vérifie que trois gares donnent trois lignes, sans échec : 10 est un maximum."""
    fonction, lus = valider
    fonction(_base_de_gares(charger, tmp_path, 3))
    assert len(lus[0]) == 3


def test_validate_business_result_echoue_au_dela_de_dix_lignes(
    dag: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Vérifie le garde-fou : un résultat de 11 lignes fait échouer la tâche.

    La requête ne peut pas en renvoyer plus (``LIMIT``) : on simule une
    requête modifiée qui l'aurait perdu.
    """
    import pandas as pd

    onze = pd.DataFrame(
        {
            "station": ["X"] * 11,
            "station_code": ["XXX"] * 11,
            "service_count": 1,
            "service_type_count": 1,
        }
    )
    monkeypatch.setattr(pd, "read_sql_query", lambda *args, **kwargs: onze)
    fonction = dag.get_task("validate_business_result").python_callable
    with pytest.raises(ValueError, match="11 lignes"):
        fonction(":memory:")


def test_validate_business_result_departage_les_egalites_par_le_nom(
    valider: tuple[Any, list[Any]], tmp_path: Path
) -> None:
    """Vérifie qu'entre gares à égalité, le top 10 garde les premières par ordre alphabétique.

    Les 11 gares sont insérées dans l'ordre alphabétique **inverse** : sans
    critère sur le nom, l'ordre physique retiendrait les 10 dernières.
    """
    import sqlite3
    from contextlib import closing

    base = tmp_path / "egalites.db"
    noms = [f"Gare {_trigramme(rang)}" for rang in range(11)]
    with closing(sqlite3.connect(base)) as conn:
        conn.execute(
            "CREATE TABLE agg_services_par_gare "
            "(station TEXT, station_code TEXT, service_count INTEGER, service_type_count INTEGER)"
        )
        conn.executemany(
            "INSERT INTO agg_services_par_gare VALUES (?, ?, 2, 2)",
            [(nom, nom[-3:]) for nom in reversed(noms)],
        )
        conn.commit()

    fonction, lus = valider
    fonction(str(base))
    assert lus[0]["station"].tolist() == noms[:10]
