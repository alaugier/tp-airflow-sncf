# Prompt de démarrage — Claude Code (TP Airflow SNCF)

Préparé le 15/12/2026 depuis `memoire-projets`, sans conversation de
supervision : TP guidé d'une journée, code en grande partie fourni.
À coller comme premier message d'une session Claude Code ouverte dans
`~/projets/data_eng/tp_airflow_sncf`.

---

Nouveau projet de formation (Simplon, Data Engineer) : TP « Airflow avec
les services en gare SNCF ». Tu es chargé du développement dans ce
dossier ; les conventions sont celles de `~/.claude/CLAUDE.md`, appliquées
de façon proportionnée à un TP d'une journée.

**Énoncé** : `docs/brief/enonce.md` (converti depuis `enonce.docx`,
titres, tableaux et blocs de code conservés) et support de cours
`docs/brief/introduction_airflow.txt`. Le dossier
`docs/brief/` n'est pas versionné (supports du formateur). Lis l'énoncé en
entier avant toute action.

**Objectif** : pipeline Airflow quotidien (TaskFlow API) — `check_api` →
`extract_services` (paginée, tri stable) → `transform_services` →
`check_quality` → `load_sqlite` → `validate_business_result` — sur l'API
Explore v2.1 de SNCF Open Data, base SQLite `data/sncf_services_gare.db`
avec `fact_services_gare`, `agg_services_par_gare`, `agg_services_par_type`.

**Livrables** : `dags/sncf_services_gare.py`, la base SQLite, une capture
de la Graph View après exécution réussie, les réponses aux questions
Q1 à Q35 (`docs/reponses_questions.md`).

**Contraintes et points d'attention**

1. Avant de commencer, consulte `~/projets/memoire_projets/transverse/airflow.md`
   et les notes Airflow qu'il référence (DAG non idempotent, volume qui
   masque les DAG, DAG en pause…).
2. Image imposée : `apache/airflow:3.3.2` (tag vérifié sur Docker Hub le
   15/12/2026), `docker-compose.yaml` officiel téléchargé, pas réécrit.
3. Le poste a 7,6 Go de RAM dans WSL et la pile DATA CORE tourne déjà
   (`datacore-airflow` occupe le port 8080, environ 1,8 Go au total).
   Avant de démarrer Airflow, mesure la mémoire et les ports, puis
   **demande-moi** s'il faut arrêter la pile DATA CORE ou changer de port.
4. Q8 et la transformation : **interroge réellement l'API** et relève les
   clés exactes avant d'écrire les constantes ; ne les suppose jamais.
5. **Travail section par section, jamais tout d'un coup.** Pour chaque
   section numérotée de l'énoncé (1 à 26) : tu réalises le code et les
   commandes de la section, tu réponds à ses questions dans
   `docs/reponses_questions.md` (markdown, un titre par section, chaque
   réponse appuyée sur ce que tu as réellement observé : sortie de
   commande, log, extrait de données), puis tu **t'arrêtes** et me
   résumes ce qui a été fait et vérifié. Je relis tes réponses et le
   code ; tu ne passes à la section suivante qu'après ma validation
   explicite, en intégrant mes corrections.
6. Vérifie chaque étape pour de vrai : DAG sans erreur d'import
   (`airflow dags list-import-errors`), exécution réussie, comptes de
   lignes cohérents, échec provoqué de `check_quality` (partie 22) et
   retries (partie 24) réellement observés.
7. Bonus éventuels seulement après tous les livrables, sur ma demande.

**Amorçage du dépôt (directive n°0)** : `git init`, dépôt GitHub
`tp-airflow-sncf` (demande-moi public ou privé avant de le créer),
branche par défaut `dev`, une issue par partie du TP dans un milestone,
`docs/plan_de_developpement.md` (consignes propres au projet), CI légère
(ruff, mypy sur `dags/`, test d'import du DAG avec pytest), rapport LaTeX
court dans `docs/latex/`. Propose-moi ce plan avant de créer quoi que ce
soit sur GitHub.

Commence par résumer l'énoncé en dix lignes et lister ce que tu vas
vérifier sur le poste, puis attends ma validation. Ensuite, directive
n°0 (après mon accord), puis section 1 seulement.
