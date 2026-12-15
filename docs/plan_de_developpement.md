# Plan de développement — TP Airflow SNCF

Consignes propres à ce projet. Elles précisent ou allègent les conventions
générales (`~/.claude/CLAUDE.md`) pour un TP guidé d'une journée. À relire
en début de session.

## Périmètre

TP Simplon (Data Engineer) « Airflow avec les services en gare SNCF ».
Énoncé : `docs/brief/enonce.md` (non versionné, support du formateur).

Pipeline Airflow quotidien (TaskFlow API) sur l'API Explore v2.1 de SNCF
Open Data, jeu `service-d-attente-en-gare-api` :

```
check_api → extract_services → transform_services → check_quality → load_sqlite → validate_business_result
```

Base SQLite `data/sncf_services_gare.db` : `fact_services_gare`,
`agg_services_par_gare`, `agg_services_par_type`.

### Livrables

| # | Livrable | Emplacement |
|---|---|---|
| 1 | DAG du pipeline | `dags/sncf_services_gare.py` |
| 2 | Base SQLite | `data/sncf_services_gare.db` |
| 3 | Capture de la Graph View après exécution réussie | `docs/captures/` |
| 4 | Réponses Q1 à Q35 | `docs/reponses_questions.md` |

Documentation d'accompagnement : `docs/guide_du_code.md` (navigation dans
le code, explication de chaque script, correspondance avec les compétences),
rapport court `docs/latex/rapport.tex` compilé en PDF.

## Mode de travail (non négociable)

1. **Section par section** (sections 1 à 26 de l'énoncé). Pour chaque
   section : code et commandes, réponses aux questions dans
   `docs/reponses_questions.md` appuyées sur des observations réelles
   (sortie de commande, log, extrait de données), mise à jour de
   `docs/guide_du_code.md` si du code a été produit, puis **arrêt** et
   résumé. La section suivante ne commence qu'après validation explicite
   de l'apprenant, corrections intégrées.
2. **Vérification empirique** : clés de l'API relevées en l'interrogeant
   réellement (Q8) ; `airflow dags list-import-errors` vide ; exécution
   réussie ; comptes de lignes cohérents ; échec de `check_quality`
   (section 22) et retries (section 24) réellement observés ; chaque DAG
   déclenché **deux fois** de suite (idempotence).
3. **Ressources du poste** : 7,6 Go de RAM dans WSL, pile DATA CORE active
   (`datacore-airflow` sur le port 8080). Mesurer mémoire et ports avant
   `docker compose up`, et demander s'il faut arrêter DATA CORE ou changer
   de port.
4. Bonus seulement après tous les livrables, sur demande.

## Choix techniques

- Image imposée `apache/airflow:3.3.2` ; `docker-compose.yaml` officiel
  téléchargé, non réécrit (seul ajout : le volume `data`, section 5).
- `AIRFLOW_UID=$(id -u)` : évite les erreurs de permission sur `logs/`
  (obstacle healthai-coach, `memoire-projets`).
- Python 3.13 (celui de l'image, vérifié : `python --version` → 3.13.15),
  Airflow 3.3.2 installé en CI avec les contraintes officielles pour 3.13.
- Leçons Airflow tirées de `memoire-projets/transverse/airflow.md` :
  idempotence testée par double déclenchement, pas de volume sur un dossier
  contenant du code de l'image, DAG en pause à la création, identifiants à
  vérifier par une vraie connexion, logs du scheduler quand l'interface et
  la CLI divergent.

## Versionnement

- Dépôt public `alaugier/tp-airflow-sncf`, branche par défaut `dev`,
  release sur `main` (merge commit, tag `vX.Y.Z`).
- Une issue par partie de l'énoncé, toutes dans le milestone
  « TP Airflow SNCF » ; une branche `feat-<n>-<nom>` par issue ; PR vers
  `dev` avec `Closes #n`, fusionnée seulement sur CI verte.
- CI (`.github/workflows/ci.yml`) : ruff (lint + format), mypy sur `dags/`,
  pytest (import des DAG via `DagBag`). Runner GitHub hébergé (dépôt
  public : jamais de runner auto-hébergé).
- Allègements assumés pour un TP d'une journée : pas de tableau Kanban
  GitHub Projects (le milestone suffit), pas de registre RGPD (aucune
  donnée personnelle : inventaire d'équipements en gare).

## Découpage

| Issue | Partie de l'énoncé | Sections | Branche |
|---|---|---|---|
| #1 | Amorçage du dépôt | — | `feat-1-amorcage` |
| #2 | Partie 1 — Installation et démarrage d'Airflow | 1 à 6 | `feat-2-installation-airflow` |
| #3 | Partie 2 — Prise en main de l'interface | 7 à 10 | `feat-3-prise-en-main` |
| #4 | Partie 3 — Découverte de la source SNCF | 11 et 12 | `feat-4-source-sncf` |
| #5 | Partie 4 — Construction du DAG SNCF | 13 à 22 | `feat-5-dag-sncf` |
| #6 | Partie 5 — Planification, retries, analyse et bilan | 23 à 26 | `feat-6-planification-bilan` |
| #7 | Rapport LaTeX, guide du code, release | — | `feat-7-rapport-release` |

## Calendrier

```mermaid
gantt
    title TP Airflow SNCF — 15/12/2026
    dateFormat YYYY-MM-DD HH:mm
    axisFormat %H:%M
    section Amorçage
    Dépôt, CI, plan                :a0, 2026-12-15 10:30, 45m
    section TP
    Partie 1 Installation          :p1, after a0, 60m
    Partie 2 Interface             :p2, after p1, 45m
    Partie 3 Source SNCF           :p3, after p2, 30m
    Partie 4 DAG SNCF              :p4, after p3, 120m
    Partie 5 Planification, bilan  :p5, after p4, 60m
    section Clôture
    Rapport, release v1.0.0        :r, after p5, 45m
```

Les validations section par section peuvent étaler le TP sur plusieurs
sessions ; le calendrier est indicatif.
