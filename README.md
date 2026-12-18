# TP Airflow — services d'attente en gare SNCF

[![ci](https://github.com/alaugier/tp-airflow-sncf/actions/workflows/ci.yml/badge.svg?branch=dev)](https://github.com/alaugier/tp-airflow-sncf/actions/workflows/ci.yml)
![Airflow](https://img.shields.io/badge/Airflow-3.3.2-017CEE?logo=apacheairflow&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![Docker Compose](https://img.shields.io/badge/Docker%20Compose-v2-2496ED?logo=docker&logoColor=white)

TP de formation Simplon (Data Engineer). Il s'agit de construire un
pipeline **Apache Airflow 3** quotidien, écrit avec la **TaskFlow API**.
Le pipeline récupère les services d'attente proposés en gare (pianos,
baby-foot, recharge de téléphones…) depuis l'API Explore v2.1 de
[SNCF Open Data](https://ressources.data.sncf.com/), les transforme,
contrôle leur qualité et alimente une base **SQLite** destinée aux
analystes.

```mermaid
flowchart LR
    A[check_api] --> B[extract_services]
    B --> C[transform_services]
    C --> D[check_quality]
    D --> E[load_sqlite]
    E --> F[validate_business_result]
```

## Avancement

| Partie | Sections | État |
|---|---|---|
| Amorçage du dépôt (CI, plan, documentation) | — | ✅ terminé ([#1](https://github.com/alaugier/tp-airflow-sncf/issues/1)) |
| 1. Installation et démarrage d'Airflow | 1 à 6 | ✅ terminé, release [v0.1.0](https://github.com/alaugier/tp-airflow-sncf/releases/tag/v0.1.0) ([#2](https://github.com/alaugier/tp-airflow-sncf/issues/2)) |
| 2. Prise en main de l'interface | 7 à 10 | ✅ terminé, release [v0.2.0](https://github.com/alaugier/tp-airflow-sncf/releases/tag/v0.2.0) ([#3](https://github.com/alaugier/tp-airflow-sncf/issues/3)) |
| 3. Découverte de la source SNCF | 11 et 12 | ✅ v0.3.0 ([#4](https://github.com/alaugier/tp-airflow-sncf/issues/4)) |
| 4. Construction du DAG SNCF | 13 à 22 | ✅ terminé, release [v0.4.0](https://github.com/alaugier/tp-airflow-sncf/releases/tag/v0.4.0) ([#5](https://github.com/alaugier/tp-airflow-sncf/issues/5)), [bilan d'étape](docs/comptes_rendus/2026-12-17_bilan_partie_4.md) |
| 5. Planification, retries, analyse et bilan | 23 à 26 | ✅ terminé, release [v0.5.0](https://github.com/alaugier/tp-airflow-sncf/releases/tag/v0.5.0) ([#6](https://github.com/alaugier/tp-airflow-sncf/issues/6)), [bilan d'étape](docs/comptes_rendus/2026-12-18_bilan_partie_5.md) |
| Rapport LaTeX et release | — | ✅ terminé, release [v1.0.0](https://github.com/alaugier/tp-airflow-sncf/releases/tag/v1.0.0) ([#7](https://github.com/alaugier/tp-airflow-sncf/issues/7)), [rapport PDF](docs/latex/rapport.pdf), [bilan final](docs/comptes_rendus/2026-12-18_bilan_final.md) |

Suivi détaillé : [tableau Kanban](https://github.com/users/alaugier/projects/6) ·
[milestones (un par partie)](https://github.com/alaugier/tp-airflow-sncf/milestones?state=all)

## Livrables

| Livrable | Emplacement | État |
|---|---|---|
| DAG du pipeline | `dags/sncf_services_gare.py` | ✅ six tâches (`check_api`, `extract_services`, `transform_services`, `check_quality`, `load_sqlite`, `validate_business_result`) et leurs dépendances ; exécution, échec provoqué et relance vérifiés (sections 13 à 22) |
| Base SQLite | `data/sncf_services_gare.db` | ✅ 3 tables : 252 faits, 202 gares, 6 types (run planifié du 18/12) ; modèle de données : [docs/modelisation_donnees.md](docs/modelisation_donnees.md) |
| Capture de la Graph View après exécution réussie | `docs/captures/` | ✅ DAG SNCF : [s21_graph_view.png](docs/captures/s21_graph_view.png) (run du 17/12, 14:34) ; DAG de prise en main : [s10_graphe_termine.png](docs/captures/s10_graphe_termine.png) |
| Réponses aux questions Q1 à Q35 | [docs/reponses_questions.md](docs/reponses_questions.md) | ✅ Q1 à Q35 |

**Rendu pour les formateurs** : des réponses courtes (5 lignes au plus),
dans [docs/rendu/reponses_courtes.md](docs/rendu/reponses_courtes.md),
insérées sous chaque question d'une copie de l'énoncé Word, avec, sous
chaque script à trous, le code réel complété (repris de l'énoncé en noir,
ajouté ou modifié en bleu), et exportées en
PDF par `scripts/generer_rendu.py --pdf`. Le Word et le PDF reproduisent
l'énoncé du formateur : ils sont générés en local et non versionnés.
Les preuves d'exécution (sorties réelles des commandes) sont dans
[docs/preuves/](docs/preuves/) et l'annexe E du rapport.

## Structure du dépôt

```
tp_airflow_sncf/
├── .github/workflows/ci.yml   CI : ruff, mypy, import des DAG
├── docker-compose.yaml        compose officiel Airflow 3.3.2 (8 conteneurs) + volume data
├── dags/                      DAG Airflow (monté dans /opt/airflow/dags)
├── data/                      données du pipeline (monté dans /opt/airflow/data)
├── config/  plugins/          dossiers attendus par le compose officiel
├── notebooks/                 exploration de l'API SNCF, requêtes métier SQL (sorties versionnées)
├── tests/                     tests pytest
└── docs/                      plan, guide du code, réponses, rapport LaTeX
```

## Documentation

- [Guide du code](docs/guide_du_code.md) : navigation dans le dépôt, rôle de chaque fichier, avec ses [explications pédagogiques](docs/script/)
- [Glossaire et topographie des données](docs/glossaire.md) : sigles, concepts Airflow, Docker et données, emplacement des données
- [Mémento des commandes](docs/commandes.md) : commandes récurrentes et commandes de mesure qui ont guidé les décisions
- [Plan de développement](docs/plan_de_developpement.md) : périmètre, mode de travail, découpage, calendrier
- [Réponses aux questions du TP](docs/reponses_questions.md)

## Démarrage

Prérequis : Docker et Docker Compose v2 (`docker compose`, avec un espace),
environ **2 Go de mémoire libre** (mesuré : 1,95 Gio pour les 7 services),
et le port **8080** libre.

```bash
# 1. Fichier d'environnement (modèle : .env.example)
echo -e "AIRFLOW_UID=$(id -u)" > .env
echo "AIRFLOW_IMAGE_NAME=apache/airflow:3.3.2" >> .env
echo "_PIP_ADDITIONAL_REQUIREMENTS=pandas requests pyarrow" >> .env

# 2. Initialisation (base de métadonnées, compte airflow/airflow, droits)
docker compose up airflow-init          # doit finir par « exited with code 0 »

# 3. Démarrage de la pile, puis vérification (tous les services « healthy »)
docker compose up -d
docker compose ps
curl -s http://localhost:8080/api/v2/monitor/health
```

Interface : <http://localhost:8080> (identifiants vérifiés en partie 2).
Arrêt sans perte de données : `docker compose down`. Ajouter `-v`
supprime aussi la base de métadonnées.

## Qualité

Un environnement virtuel local (`.venv`, non versionné) reprend les
outils de la CI. Il sert à l'éditeur (autocomplétion des imports
`airflow.sdk`) et aux vérifications avant chaque push. Les DAG, eux,
s'exécutent dans les conteneurs.

```bash
# Création, une seule fois (Python 3.12 du poste, contraintes officielles d'Airflow)
python3 -m venv .venv
.venv/bin/pip install "apache-airflow==3.3.2" pandas requests pyarrow pytest \
  --constraint https://raw.githubusercontent.com/apache/airflow/constraints-3.3.2/constraints-3.12.txt
.venv/bin/pip install ruff mypy pandas-stubs types-requests
.venv/bin/pip install python-docx pillow   # rendu Word et preuves en images (outils locaux)

# Vérifications, comme en CI
source .venv/bin/activate
ruff check . && ruff format --check .
mypy dags/
AIRFLOW_HOME=$PWD/.venv/airflow_home AIRFLOW__CORE__LOAD_EXAMPLES=False pytest -v
deactivate
```

Dans VS Code : palette de commandes (`Ctrl+Shift+P`), puis **Python:
Select Interpreter**, et choisir `./.venv/bin/python`.

Ces vérifications tournent en CI à chaque pull request. La protection de
branche exige qu'elles réussissent avant toute fusion dans `dev` ou
`main`.
