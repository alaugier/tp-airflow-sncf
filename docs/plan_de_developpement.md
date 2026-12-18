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
- Une issue par partie de l'énoncé, chacune dans son propre milestone
  (Partie 0 à Partie 5, puis Clôture), échéance au jour prévu par le
  calendrier ; le milestone est fermé à la release de sa partie. Le
  milestone unique « TP Airflow SNCF » du départ a été remplacé le
  15/12/2026 (TP long : segmenter rend l'avancement lisible). Une branche `feat-<n>-<nom>` par issue ; PR vers
  `dev` avec `Closes #n`, fusionnée seulement sur CI verte.
- CI (`.github/workflows/ci.yml`) : ruff (lint + format), mypy sur `dags/`,
  pytest (import des DAG via `DagBag`). Runner GitHub hébergé (dépôt
  public : jamais de runner auto-hébergé).
- Suivi : tableau [GitHub Projects « TP Airflow SNCF »](https://github.com/users/alaugier/projects/6),
  lié au dépôt, aux 6 états de la convention (Backlog, À faire (sprint),
  En cours, En revue (PR), Bloqué, Terminé). Vue « Kanban » en colonnes par
  état, à regrouper par milestone dans l'interface (l'API
  n'expose pas le regroupement des vues). Les PR n'y sont pas des cartes à
  part : elles sont liées à leur issue par `Closes #n` (champ « Linked pull
  requests »). Les workflows automatiques du projet sont désactivés, et les
  changements d'état sont faits à la main à chaque étape.
- Labels : `partie-1` à `partie-5` (partie de l'énoncé), et `infra`, `ci`,
  `dag`, `documentation`, `questions-tp`, `rapport` (nature du travail).
  Ils sont posés sur chaque issue et chaque PR.
- PR d'une partie ouverte en **brouillon** dès sa première section, puis
  complétée section par section. Elle passe en « prête » une fois toutes
  ses sections validées.
- Allègement assumé : pas de registre RGPD, car le TP ne manipule aucune
  donnée personnelle (inventaire d'équipements en gare).

## Documentation du code

- [docs/guide_du_code.md](guide_du_code.md) : fichier de navigation, avec
  des liens vers chaque fichier et la correspondance avec les compétences
  du TP.
- [docs/script/](script/) : une page par fichier de code, qui explique
  pédagogiquement les blocs (fonctions, classes, conditions, boucles,
  `try`/`except`, assignations…) sans répéter les docstrings.
- [docs/glossaire.md](glossaire.md) : sigles, concepts et topographie des
  données, enrichi à chaque section et repris en annexe du rapport LaTeX.
- [docs/commandes.md](commandes.md) : mémento des commandes récurrentes
  ou qui ont servi à décider (mesures), complété à chaque partie.
- Rapport LaTeX : schémas TikZ pour les concepts (architecture des
  conteneurs, flux du pipeline…), complété à chaque partie.
- [README.md](../README.md) : enrichi à chaque partie (avancement,
  livrables, démarrage).

## Décisions prises en cours de TP

| Date | Section | Décision | Justification |
|---|---|---|---|
| 15/12/2026 | 1 | CI en Python 3.13 et non 3.12 | Python de l'image `apache/airflow:3.3.2` vérifié : 3.13.15 |
| 15/12/2026 | 1 | Prompt de démarrage retiré du dépôt public | Notes de travail personnelles (chemins locaux, dépôts privés) |
| 15/12/2026 | 1 | Pas de `Dockerfile` | L'énoncé se contente de l'image officielle et de `_PIP_ADDITIONAL_REQUIREMENTS` ; une image personnalisée serait préférable pour un projet durable (Q35) |
| 15/12/2026 | 1 | `_PIP_ADDITIONAL_REQUIREMENTS` conservée comme le demande l'énoncé, avec son effet mesuré en section 4 | pandas, pyarrow et requests sont déjà dans l'image : la variable est redondante, et c'est l'occasion de la constater |
| 15/12/2026 | 3 | Compose téléchargé depuis l'URL versionnée `.../3.3.2/docker-compose.yaml` et non `stable` | `stable` sert la 3.4.1 (image par défaut 3.4.1, pilote psycopg 3) ; fichier officiel aligné sur l'image imposée et reproductible |
| 15/12/2026 | 4 | `.env.example` versionné, `.env` ignoré | Convention : noms de variables versionnés, valeurs propres au poste hors du dépôt |
| 15/12/2026 | 5 | pip (et non uv) pour les paquets Python | Choix du TP : l'image officielle et `_PIP_ADDITIONAL_REQUIREMENTS` utilisent pip, la CI aussi, avec les contraintes officielles d'Airflow. uv serait plus rapide, mais il n'apporte rien à ce TP et ne fait pas partie des choix de l'énoncé |
| 15/12/2026 | 6 | Pile DATA CORE arrêtée (`docker stop`, pas supprimée), avec l'accord de l'apprenant | Libère 1315 Mo et le port 8080. Relance : `docker start` des 9 conteneurs `datacore-*` |
| 15/12/2026 | fin partie 1 | Release `dev` → `main` à la fin de chaque partie (v0.1.0 = partie 1), v1.0.0 réservée à la clôture du TP | Un état stable et étiqueté par partie. Le prompt de démarrage est déplacé hors du dépôt (`~/projets/data_eng/prompts_demarrage/`), pour alimenter memoire-projets |
| 15/12/2026 | 8 | Clé JWT par défaut du compose (`airflow_jwt_secret`) conservée | Constat : elle permet de forger un jeton admin. TP local non exposé, décision de l'apprenant ; remplacement par `openssl rand -hex 32` documenté dans le rapport (annexe B) |
| 15/12/2026 | 9 | `docker compose restart` après un changement de branche qui recrée un dossier monté | Volumes liés accrochés aux anciens inodes de `dags/`, `data/`, `plugins/` : Airflow ne voyait plus le dossier du poste |
| 15/12/2026 | 9 | Markdown exclu de `ruff format` (`[tool.ruff.format] exclude = ["*.md"]`) | ruff 0.17 formate aussi les blocs Python des `.md` ; les extraits cités dans `docs/script/` (dont du code tiers) doivent rester fidèles à la source. Le lint `ruff check` reste appliqué au code |
| 15/12/2026 | 11 | Exploration de l'API dans un notebook versionné (`notebooks/`), à la demande de l'apprenant | Code, sorties réelles et conclusions réunis et relisibles ; `ipykernel`, `nbconvert` et `nbformat` ajoutés au `.venv` local seulement (la CI ne l'exécute pas, car il dépend du réseau ; ruff le contrôle) |
| 15/12/2026 | — | Un milestone par partie (7 milestones) au lieu du milestone unique, à la demande de l'apprenant | TP long : avancement lisible par jalon dans le Kanban, échéance propre à chaque partie, milestone fermé à chaque release |
| 16/12/2026 | 12 | Annexe D « opérations pandas en images » et section pandas du mémento (issue #14), à la demande de l'apprenant | Visualiser `groupby`, `agg`, `merge`, `duplicated` sur un extrait réel, avec le SQL équivalent vérifié sur SQLite ; corrige au passage une formulation fausse (la jointure fait × agrégat ne multiplie pas les lignes, elle recopie une valeur) |
| 16/12/2026 | 12 | Modèle de données (MCD, MLD, MPD) reporté après la section 18 (tâche ajoutée à l'issue #5) | Le MPD doit être lu dans la base réellement créée par `load_sqlite`, pas supposé |
| 16/12/2026 | 13 | `pandas` et `requests` importés dans les tâches, pas en tête du DAG (écart au squelette de l'énoncé) | Code de premier niveau réexécuté à chaque analyse : 0,05 s → 0,08 à 0,12 s mesurés dans le DAG processor ; cohérent avec l'import de `sqlite3` dans la tâche de l'énoncé |
| 16/12/2026 | 13 | Rendu Word/PDF des réponses courtes (5 lignes au plus) et annexe E des preuves d'exécution (issue #18), à la demande de l'apprenant | Les formateurs attendent des réponses brèves ; `reponses_questions.md` reste la version détaillée. Word et PDF générés en local et non versionnés (ils reproduisent l'énoncé, comme `docs/brief/`). Preuves : sorties réelles rendues en images, plus des captures d'écran de l'apprenant |
| 16/12/2026 | 13 | Annexe « Docker et les processus sous Linux » : idée notée, à arbitrer à la clôture | Proposée par l'apprenant après Q11 ; non prioritaire devant la partie 4 |
| 16/12/2026 | 15 | Tri de l'extraction sur (gare, serviceattente), comme l'énoncé, et non (trigramme, serviceattente) comme le notebook | Les deux paires sont uniques (ordre total) : gare ↔ trigramme est bijectif, 202/202 mesuré |
| 16/12/2026 | 15 | Écriture atomique du JSON brut (`.tmp` puis `replace`) et avertissement si les 3 pages sont pleines (ajouts à l'énoncé) | Une tâche interrompue ne laisse pas de fichier tronqué ; un jeu qui dépasse 300 lignes ne serait plus tronqué en silence |
| 16/12/2026 | 15 | Preuves rendues au style Windows Terminal / Ubuntu ; captures de l'apprenant collées dans la conversation et enregistrées par Claude | Remarque de l'apprenant : le premier rendu imitait un terminal macOS ; passer par la Galerie de Windows pour enregistrer une capture est laborieux |
| 16/12/2026 | 16 | Clé Fernet générée au hasard dans `.env` (nom documenté dans `.env.example`), conteneurs recréés | Sans elle, Airflow stocke en clair mots de passe des connexions et variables ; validé par l'apprenant ; supprime aussi l'avertissement répété par Compose |
| 16/12/2026 | 16 | Clé de déduplication (`station_code`, `service_type`) ; `read_json(dtype=False)` ; `df.info` capturé dans le log | Grain de la table de faits (section 12). Mesuré : sans `dtype=False`, des codes « 001 » deviennent 1 ; `print(df.info())` ajoute « None » |
| 16/12/2026 | 16 | Section « Les tests du DAG » dans le rapport (carte des tests, séquence d'un test, `with` à deux contextes) | Demande de l'apprenant : se représenter l'ensemble d'un fichier de tests est difficile à la seule lecture du script |
| 16/12/2026 | 17 | Rendu Word : sous chaque script à trous, le code réel complété, extrait des DAG sans docstrings ni commentaires, repris de l'énoncé en noir, ajouté ou modifié en bleu | Demande de l'apprenant ; extraction automatique (`ast`, `tokenize`, `difflib`) plutôt qu'une copie, pour que le rendu montre toujours le code qui tourne |
| 16/12/2026 | 17 | `check_quality` garde la `ValueError` de l'énoncé ; `AirflowFailException` (échec sans relance) notée comme option, à observer en section 22 ; contrôle de volume proposé, non ajouté | Correction de Q15 établie par un test : la déduplication efface le doublon, l'oubli n'est vu par aucun contrôle de l'énoncé |
| 17/12/2026 | 18 | `contextlib.closing` autour de la connexion SQLite ; `by_type` compte aussi les gares (`station_count`) | Mesuré : `with sqlite3.connect()` laisse la connexion ouverte. Q20 : `nunique` et non `count`, deux photographies empilées donnent 2 lignes mais 1 type pour Ablon |
| 17/12/2026 | 18 | Modèle de données (MCD, MLD, MPD) établi sur les dépendances fonctionnelles mesurées ; MPD normalisé fourni comme cible (`docs/modele/mpd_normalise.sql`), le DAG garde le modèle de l'énoncé | La table de faits viole la 2FN (`station` dépend de `station_code` seul), choix assumé de lecture analytique ; le MPD normalisé est éprouvé sur les données réelles (`scripts/verifier_modele.py`) sans changer le livrable attendu |
| 17/12/2026 | 19 | `validate_business_result` : limite en constante `TOP_N` passée en paramètre SQL, `logger` au lieu de `print` ; requête de l'énoncé gardée malgré les égalités non départagées | Requête et contrôle ne peuvent plus diverger. 32 gares à égalité à la 10e place, 2 retenues par l'ordre physique : ajout de `station` en dernier critère proposé à l'apprenant |
| 17/12/2026 | 19 | Notebook `02_requetes_metier_sqlite.ipynb`, à la demande de l'apprenant ; chargement atomique par fichier `.tmp` proposé, non appliqué | Mesuré : pandas valide chaque `to_sql`, un rollback n'annule rien et un échec au milieu laisse un agrégat vide ; la correction change le code de l'énoncé, décision de l'apprenant |
| 17/12/2026 | 19 | Corrections validées par l'apprenant : chargement atomique (base `.tmp` puis `Path.replace`) et `station` en dernier critère du top 10 | Les deux tests ajoutés échouent sur l'ancien code (vérifié) ; run réel : nouvel inode, mêmes empreintes |
| 17/12/2026 | 19 | Cohérence de `proposer` contrôlée au-delà des clés étrangères (cardinalité minimale, connexion sans `PRAGMA foreign_keys`) ; client `sqlite3` documenté, non installé (mot de passe `sudo`), testé depuis le paquet extrait | Question de l'apprenant ; deux limites de SQLite démontrées plutôt que supposées |
| 17/12/2026 | 20 | Fin du DAG alignée sur le squelette de l'énoncé (`total_count`, `database_path`), dépendance `total_count >> raw_path` ; test paramétré des tâches amont ; rendu : morceau `dependances` | Mesuré sur une copie : sans `>>`, `extract_services` n'a aucune tâche amont. `total_count` reste inutilisé : le passer à `check_quality` (contrôle de volume, Q15) changerait la signature fixée par l'énoncé |
| 17/12/2026 | 21 | Run vérifié en ligne de commande (`dags state`, `tasks states-for-dag-run`) en plus de l'interface ; script `scripts/resumer_logs.py` pour lire les logs JSON d'un run ; Q22 mesurée avec un DAG cassé temporaire | Une preuve texte du run entier, et une réponse chiffrée (7 s avec `-l` contre 119 s en base) plutôt que supposée. Premier essai invalide (fichier sans le mot « airflow », ignoré par `dag_discovery_safe_mode`) : refait, et noté comme limite |
| 17/12/2026 | 21 (relecture) | Schéma du flux des XComArg dessiné d'après les journaux de l'api-server (API d'exécution), Graph View du rapport recadrée sur deux lignes | Demande de l'utilisateur ; le schéma montre ce qui a été mesuré (5 `POST`, 4 `GET`), pas un fonctionnement supposé |
| 17/12/2026 | 22 | Règle `station_code_format` faussée sans commit (`[A-Z]{4}`), déclenchement après vérification du code chargé en base ; relance depuis l'interface, 3 tâches cochées | Fichier rétabli par `git checkout`. Mesuré : 3 tentatives identiques (4 min 09 s), tâches aval sans log, base intacte ; relance dans le même run, XCom amont relu. `AirflowFailException` reproposée sur cette mesure, non appliquée sans validation |
| 17/12/2026 | 22 (validation) | `ValueError` de l'énoncé conservée ; `AirflowFailException` documentée comme alternative, avec code et test | Décision de l'utilisateur : fidélité à l'énoncé. Alternative mesurée sur une copie temporaire du DAG (1 tentative, 6 s, contre 3 et 4 min 09 s), 2 tests qui passent, 9 tests actuels à adapter |
| 17/12/2026 | 23 | `schedule="0 7 * * *"` ; fuseau laissé au `start_date` (Europe/Paris) ; lecture « déclencheur » d'Airflow 3 conservée ; script `comparer_plannings.py` et deux tests du planning | Mesuré : prochain run le 18/12 à 06:00 UTC = 07:00 Paris, intervalle vide. Correction (section 24, preuve 39) : `catchup=False` a quand même lancé le dernier déclenchement manqué, le run de 07:00 du 17/12, à 16:24. La lecture « intervalle » d'Airflow 2 ne convient pas à une photographie de l'API (Q26) |
| 17/12/2026 | 24 | Hôte de `API_URL` en `.invalid` le temps d'un run, restauré par `git checkout` ; retries laissés à 2 × 2 min ; `resumer_logs.py` tronque les messages longs (200 caractères) | Mesuré : 3 tentatives (16:54, 16:56, 16:58), même `NameResolutionError`, aval en `upstream_failed`, base intacte. Q27 : retry utile contre l'erreur transitoire, inutile contre l'erreur déterministe. `retry_exponential_backoff` vérifié dans le conteneur : multiplicateur `float` en 3.3.2. Le relevé des runs a révélé l'erreur de la section 23 sur le rattrapage, corrigée partout (preuve 39) |
| 17/12/2026 | 25 | Questions en SQL dans `scripts/questions_metier.py` (lecture seule, `RANK()` pour rendre les égalités visibles) et 4 tests ; recharge = « Rechargement portables et tablettes » + « Power & Station » (vélos, d'après la fiche du jeu de données), Work & Station exclu faute de description ; métrique proposée : taux de couverture par type | Mesuré : 8 gares en tête puis 32 ex æquo aux places 9-10, 55 gares avec recharge, Q28 = deux grains raccordés par la somme (252). Erreur de rang après jointure trouvée et corrigée, verrouillée par un test (vérifié en remettant l'ancienne requête). Réponse à la question sur les réglages de planification, valeurs lues dans le conteneur, ajoutée au mémento |
| 17/12/2026 | 25 (relecture) | Tableau des cinq questions métier inséré avant Q28 dans le rendu Word (bloc `## Avant Qn` lu par `generer_rendu.py`, lignes insécables, en-tête répété) ; Work & Station exclu de la recharge, validé : il désigne la possibilité de travailler en gare | Vérifié dans Word par l'utilisateur (capture `s25_tableau_rendu_word.png`) |
| 17/12/2026 | 26 | Réponses Q30 à Q35 rédigées à partir de mesures : taille d'un DataFrame en XCom (15 951 caractères contre 3 à 47), `max_active_runs` à 16 par défaut, chemins partagés entre runs, `on_failure_callback` présent en 3.3.2 ; historisation (Q34) essayée sur une copie de la base (`docs/modele/historique_services_demo.sql`, preuve 42) | Aucune modification du DAG : les corrections de Q33 et Q35 (`max_active_runs=1`, dossier par run, historique) restent des propositions, l'énoncé ne les demande pas |
| 18/12/2026 | clôture | Renvois (Q1) à (Q35) harmonisés dans le rapport ; PDF du rapport versionné à la v1.0.0 ; support Slidev reporté | Demande de l'apprenant (cohérence des numéros de questions) ; décision de l'apprenant pour le PDF ; le format du rendu du TP n'est pas fixé |
| 18/12/2026 | clôture | Annexe F « Docker et les processus sous Linux » écrite pour la v1.0.0, sur des mesures du 18/12 (preuves 44 à 47) | Décision de l'apprenant (idée du 16/12). Mesures faites sans `sudo`, par `docker exec` quand le poste ne peut pas lire `/proc` du conteneur. Elle a corrigé une erreur du bilan de la partie 5 et de memoire-projets : `restart: always` relance aussi un conteneur arrêté à la main (documentation Docker) |
| 18/12/2026 | 23 | Base du 18/12 committée avec la preuve 43 | Machine éteinte à 07:00 : le run `scheduled__2026-12-18T06:00:00+00:00` a été rattrapé au démarrage (08:33), en succès ; aucun service ajouté ni retiré par rapport au 17/12, seule `snapshot_date` change |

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

Trois diagrammes, mis à jour à chaque fin de partie : le prévisionnel
d'origine (conservé tel quel pour la traçabilité), le réalisé et le
reprévu. Échéance : milestone fixé au **17/12/2026**. Les présentations
des apprenants commencent le 18/12 à 10:30.

### Prévisionnel d'origine (15/12, 10:30)

```mermaid
gantt
    title Prévu au démarrage — tout le TP le 15/12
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

### Réalisé

Les heures (Paris) viennent de traces vérifiables, pas d'estimations :
début de la session, horodatages des commits, fusions de PR et
publication des releases sur GitHub.

```mermaid
gantt
    title Réalisé (heures de Paris)
    dateFormat YYYY-MM-DD HH:mm
    axisFormat %H:%M
    section Amorçage
    Cadrage, dépôt, CI (PR 8)             :done, a0, 2026-12-15 10:04, 15m
    section Partie 1
    Sections 1 à 6, release v0.1.0        :done, p1, 2026-12-15 10:19, 211m
    v0.1.0                                :milestone, m1, 2026-12-15 13:50, 0m
    section Partie 2
    Sections 7 à 10, release v0.2.0       :done, p2, 2026-12-15 13:51, 154m
    v0.2.0                                :milestone, m2, 2026-12-15 16:25, 0m
    section Partie 3
    Section 11, milestones                :done, p3a, 2026-12-15 16:25, 45m
    Section 12, annexe pandas, v0.3.0     :done, p3b, 2026-12-16 09:07, 84m
    v0.3.0                                :milestone, m3, 2026-12-16 10:31, 0m
    section Partie 4
    Sections 13 et 14, rendu et preuves   :done, p4a, 2026-12-16 10:31, 123m
    Section 15                            :done, p4b, 2026-12-16 14:12, 30m
    Section 16, clé Fernet, schémas tests :done, p4c, 2026-12-16 15:26, 25m
    Section 17, code complété du rendu    :done, p4d, 2026-12-16 16:27, 15m
    Section 18, modèle de données         :done, p4e, 2026-12-17 09:10, 15m
    Section 19, notebook SQL              :done, p4f, 2026-12-17 09:23, 26m
    Section 19, corrections et questions  :done, p4g, 2026-12-17 11:44, 10m
    Section 20, dépendances (Q21)         :done, p4h, 2026-12-17 12:22, 6m
    Relecture 20, section 21 (Q22)        :done, p4i, 2026-12-17 14:03, 50m
    Relecture 21, section 22 (Q23, Q24)   :done, p4j, 2026-12-17 14:58, 38m
    v0.4.0                                :milestone, m4, 2026-12-17 16:13, 0m
    section Partie 5
    Bilan partie 4                        :done, p5z, 2026-12-17 16:07, 12m
    Section 23, planification (Q25, Q26)  :done, p5a, 2026-12-17 16:20, 10m
    Section 24, retries (Q27)             :done, p5b, 2026-12-17 16:52, 20m
    Section 25, questions métier (Q28, Q29) :done, p5c, 2026-12-17 17:05, 40m
    Tableau métier dans le rendu Word     :done, p5d, 2026-12-17 18:05, 20m
    Section 26, bilan et recul (Q30-Q35)  :done, p5e, 2026-12-17 18:36, 25m
    Run planifié du 18/12 vérifié         :done, p5f, 2026-12-18 08:39, 10m
    v0.5.0                                :milestone, m5, 2026-12-18 09:00, 0m
    section Clôture
    Bilan partie 5                        :done, c1, 2026-12-18 09:00, 15m
    Relecture du rapport (Q1-Q35, marges) :done, c2, 2026-12-18 09:15, 50m
    Capitalisation memoire-projets        :done, c3, 2026-12-18 10:06, 14m
    Bilan final                           :done, c4, 2026-12-18 10:20, 15m
    Annexe F Docker et processus          :done, c5, 2026-12-18 13:12, 40m
    v1.0.0                                :milestone, m6, 2026-12-18 16:33, 0m
```

| Étape | Prévu | Réalisé | Rapport |
|---|---|---|---|
| Amorçage | 45 min | 15 min | × 0,3 |
| Partie 1 (6 sections) | 60 min | 211 min, soit 35 min par section | × 3,5 |
| Partie 2 (4 sections) | 45 min | 154 min, soit 38 min par section | × 3,4 |
| Partie 3 (2 sections) | 30 min | 129 min sur deux jours, dont la préparation de l'annexe pandas (issue #14) en attendant la fusion | × 4,3 |
| Partie 4 (10 sections) | 120 min (reprévu le 15/12 : 375 min) | 338 min, soit 34 min par section, sur deux jours | × 2,8 du prévu, × 0,9 du reprévu |
| Partie 5 (4 sections) | 60 min (reprévu le 17/12 : 140 min) | 115 min, soit 29 min par section | × 1,9 du prévu, × 0,8 du reprévu |

L'écart ne vient pas de blocages techniques. Il vient de livrables
ajoutés en cours de route (glossaire, guide du code, `docs/script/`,
mémento des commandes, annexes JWT et HMAC, schémas TikZ), de
vérifications réelles (secret JWT, montages cassés par Git) et de la
relecture de chaque section.

Fiabilité des heures du réalisé : elles viennent des horodatages des
preuves et des commits. Or l'horloge de WSL recule quand elle se
resynchronise avec Windows : `dmesg` compte 18 reculs le 17/12 (17 à la section
21), aucun le 18/12. Les durées du 17/12 sont donc des **minorants**.

### Reprévu (au 18/12, 09:15, bilan de la partie 5)

La partie 5 a tenu le reprévu (115 min pour 140), mais le travail s'est
arrêté le 17/12 vers 18:45, à la demande de l'apprenant : la clôture
(rapport final, bilan, v1.0.0, environ 1 h 30, plus le support Slidev et
la capitalisation dans `memoire-projets`) se fait le 18/12, selon la
disponibilité de l'apprenant pendant sa formation à distance. Aucune
échéance de présentation : le format du rendu (Simplonline ou
présentation en janvier 2027) n'est pas encore fixé.

### Reprévu (au 17/12, 16:20, bilan de la partie 4)

La partie 4 a tenu le reprévu du 15/12 (338 min pour 375 prévues), mais
elle finit à 16:13 le 17/12, et non le 16/12 au soir : la matinée du
17/12, prévue comme marge, a été consommée par les sections 18 à 22. Au
rythme mesuré de 34 min par section, la partie 5 (4 sections) prend
environ 2 h 20, et la clôture (rapport final, bilan, v1.0.0) 1 h 30.
Fin estimée vers 20:30 le 17/12. Le 18/12 avant 10:30 reste disponible
en marge : les présentations de ce jour-là portent sur DATA CORE et
sont faites par d'autres apprenants. Le rendu de ce TP (Simplonline ou
présentation en janvier 2027) n'est pas encore fixé : prévoir un
support de présentation (Slidev) à la clôture.

```mermaid
gantt
    title Reprévu au 17/12, 16:20
    dateFormat YYYY-MM-DD HH:mm
    axisFormat %d/%m %Hh
    section 17/12
    Bilan partie 4                        :b4, 2026-12-17 16:15, 15m
    Partie 5 (23-26)                      :p5, after b4, 140m
    Clôture rapport, bilan, v1.0.0        :r, after p5, 90m
    Fin de la marge (18/12, 10:30)        :milestone, m, 2026-12-18 10:30, 0m
```

### Reprévu (au 15/12, 16:30)

Base : environ **37 min par section**, la moyenne mesurée sur les parties
1 et 2. Il reste 16 sections : 2 en partie 3, 10 en partie 4, 4 en
partie 5. Cela fait environ 10 h, plus 1 h 30 de clôture (rapport final,
bilan, release v1.0.0).

```mermaid
gantt
    title Reprévu — fin le 17/12 en fin de matinée
    dateFormat YYYY-MM-DD HH:mm
    axisFormat %d/%m %Hh
    section 15/12
    Partie 3 Source SNCF (11-12)          :p3, 2026-12-15 16:30, 75m
    section 16/12
    Partie 4 DAG SNCF (13-17)             :p4a, 2026-12-16 09:00, 210m
    Partie 4 DAG SNCF (18-22)             :p4b, 2026-12-16 13:30, 165m
    Partie 5 (23-24)                      :p5a, after p4b, 75m
    section 17/12
    Partie 5 (25-26)                      :p5b, 2026-12-17 09:00, 75m
    Clôture rapport, bilan, v1.0.0        :r, after p5b, 90m
    Échéance du milestone                 :milestone, m, 2026-12-17 12:00, 0m
```

Finir dès le 16/12, comme l'espère l'apprenant, demanderait de tenir
environ 25 min par section. C'est possible maintenant que l'outillage
documentaire est en place, mais pas acquis : la partie 4 concentre le
code le plus long (extraction paginée, transformation, contrôles,
chargement) et les deux tests d'échec (sections 22 et 24). La matinée
du 17/12 sert de marge.
