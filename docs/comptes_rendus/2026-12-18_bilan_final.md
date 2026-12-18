# Bilan final — TP « Airflow avec les services en gare SNCF »

Date : 18/12/2026, 10:30. Jalon : milestone « Clôture — rapport et
v1.0.0 », issue #7, PR #23. Bilan de l'ensemble du TP (15 au 18/12/2026) ;
les bilans des parties 4 et 5 détaillent leurs étapes
([partie 4](2026-12-17_bilan_partie_4.md),
[partie 5](2026-12-18_bilan_partie_5.md)).

## 1. Réussites (vérifiées)

| Livrable attendu par l'énoncé | État | Preuve |
|---|---|---|
| DAG TaskFlow `sncf_services_gare` à six tâches | ✅ | Runs réussis en ligne de commande, depuis l'interface et par le planning (preuves 27 à 30, 39, 43) |
| Base `data/sncf_services_gare.db` | ✅ | Photographie du 18/12 : 252 faits, 202 gares, 6 types, issue du run planifié |
| Capture de la Graph View | ✅ | `docs/captures/`, figure 23 du rapport |
| Réponses aux questions Q1 à Q35 | ✅ | `docs/reponses_questions.md` (détaillées) ; rendu Word/PDF des réponses courtes : 35 questions, 35 réponses |

Au-delà de l'énoncé :

| Ajout | Preuve |
|---|---|
| 53 tests (pytest), ruff, mypy en CI | CI verte avant chaque fusion des 13 PR fusionnées |
| 43 preuves d'exécution rendues en images (annexe E) | `docs/preuves/`, chacune horodatée avec son code de sortie |
| Rapport LaTeX de 55 pages, 5 annexes (JWT, HMAC, pandas, preuves) | Compilé sans erreur ; renvois Q1 à Q35 ; relu le 18/12 |
| Modèle de données MERISE, 3NF vérifiée sur les données | `scripts/verifier_modele.py` |
| Scripts d'outillage : rendu, preuves, logs, plannings, questions métier | `scripts/`, documentés dans `docs/script/` |
| Glossaire, mémento des commandes, guide du code | `docs/` |
| 5 releases intermédiaires, une par partie | v0.1.0 à v0.5.0, tags annotés |

## 2. Obstacles rencontrés et résolution

Les obstacles des cinq parties sont capitalisés dans `memoire-projets`
(PR alaugier/memoire-projets#64 : 14 notes, chacune avec son commit
source). Les plus coûteux :

| Obstacle | Coût | Résolution |
|---|---|---|
| Volume monté accroché à l'ancien inode après un `git switch` | Dossier des DAG vide sans erreur | `docker compose restart`, comparaison des inodes |
| `to_sql` non atomique, top 10 instable | Base à moitié remplacée, égalités tranchées au hasard | Base `.tmp` puis `Path.replace` ; critère de tri total |
| DAG cassé ignoré (`dag_discovery_safe_mode`), erreur visible en 119 s | Premier essai de Q22 invalide | `list-import-errors -l` (7 s) |
| Rattrapage du dernier créneau nié à tort (section 23) | Affirmation fausse publiée, puis corrigée | Lire toute la liste des runs ; preuve 39 |
| Horloge WSL qui recule (18 fois le 17/12) | Durées du 17/12 non fiables | Minorants assumés ; `dmesg` vérifié |

Points encore ouverts :

- **Fusion de la PR memoire-projets#64** : décision de l'apprenant.
- **Annexe « Docker et les processus sous Linux »** (idée du 16/12) : non
  écrite ; à arbitrer par l'apprenant.
- **Support Slidev** : reporté, non urgent. Le format du rendu
  (Simplonline ou présentation en janvier 2027) n'est pas fixé.
- **Débordements de marge résiduels** : 7, tous inférieurs à 4 pt,
  dans des schémas et des tableaux ; invisibles à l'impression.

## 3. Pilotage

| Étape | Prévu (15/12) | Réalisé |
|---|---|---|
| Amorçage | 45 min | 15 min |
| Partie 1 (6 sections) | 60 min | 211 min |
| Partie 2 (4 sections) | 45 min | 154 min |
| Partie 3 (2 sections) | 30 min | 129 min |
| Partie 4 (10 sections) | 120 min | 338 min |
| Partie 5 (4 sections) | 60 min | 115 min |
| Clôture | 45 min | environ 110 min (bilan partie 5, relecture du rapport, capitalisation, bilan final, release) |
| **Total** | **405 min (une journée)** | **environ 1070 min, × 2,6, sur quatre jours** |

- Le prévisionnel initial tenait tout le TP dans la journée du 15/12. Il
  était irréaliste : il ne comptait ni les livrables ajoutés à la demande
  de l'apprenant (rendu Word, annexes, notebooks, glossaire), ni la
  vérification réelle de chaque réponse, ni la relecture de chaque
  section avant validation.
- Le reprévu du 15/12 (37 min par section) a été tenu par les parties 4
  et 5. Le rythme s'est amélioré à mesure que l'outillage s'installait :
  35 à 38 min par section en parties 1 et 2, 34 en partie 4, 29 en
  partie 5.
- La fin a glissé du 17/12 midi au 18/12 matin, sans conséquence : aucune
  présentation n'était prévue le 18/12.

## 4. Conformité aux conventions (vérifiée sur tout le TP)

| Point | État |
|---|---|
| Une issue et une branche `feat-<n>-<nom>` par partie, PR vers `dev` | ✅ issues #1 à #7, #14, #18 ; branches conservées |
| CI verte vérifiée avant chaque fusion | ✅ 13 PR fusionnées |
| Release par partie : merge commit, tag annoté après `git fetch`, avance rapide de `dev` | ✅ v0.1.0 à v0.5.0 |
| Aucune attribution IA dans les commits, PR et issues | ✅ |
| Aucun secret versionné ; clé Fernet jamais affichée ; `.env` ignoré | ✅ |
| `docs/brief/` et rendus Word/PDF jamais versionnés | ✅ (`git ls-files`) |
| Docstrings et typage | ✅ imposés en CI (ruff `D`, mypy `disallow_untyped_defs`) |
| MCD : « identifiant », pas « PK » | ✅ |
| RGPD | ✅ aucune donnée personnelle (services et gares) |
| Décisions dans le dépôt | ✅ journal du plan (44 décisions datées) |
| Compte rendu par jalon | ⚠️ seulement à partir de la partie 4 ; les notes des releases v0.1.0 à v0.3.0 en tiennent lieu (écart relevé au bilan de la partie 4) |
| Capitalisation dans `memoire-projets` | ✅ PR #64 ouverte, CI verte |
| Rapport PDF versionné | ⏳ committé en dernier, juste avant la v1.0.0 |

## 5. Veille technique (transposable)

- **Atelier de preuves** : `capturer_preuve.sh` (sortie réelle horodatée)
  puis `rendre_preuves.py` (image), puis annexe LaTeX. Réutilisable pour
  tout projet soumis à évaluation.
- **Rendu Word généré** depuis un markdown de réponses courtes, avec le
  code réel des DAG extrait par `ast` : la copie rendue ne peut pas
  diverger du code qui tourne.
- **`resumer_logs.py`** : lire les journaux JSON d'Airflow 3 par run.
- Les leçons techniques (Airflow, SQLite et pandas, mesure) sont dans les
  thèmes transverses de `memoire-projets`.

## 6. Recadrage

La méthode « coder, observer pour de vrai, répondre, puis s'arrêter pour
validation » a fonctionné : chaque réponse s'appuie sur une mesure, et
plusieurs erreurs ont été rattrapées avant fusion. Deux faiblesses
récurrentes, à corriger sur le prochain projet :

- **des affirmations écrites avant d'être mesurées** (rattrapage nié,
  133 gares au lieu de 140, `retry_exponential_backoff` mal décrit) :
  relancer la requête au moment d'écrire le chiffre ;
- **un prévisionnel sans marge pour la documentation** : estimer d'après
  un rythme mesuré dès la première partie, pas d'après la seule taille du
  code.
