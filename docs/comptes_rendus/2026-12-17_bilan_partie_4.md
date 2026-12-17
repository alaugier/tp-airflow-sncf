# Bilan d'étape — Partie 4 : construction du DAG SNCF

Date : 17/12/2026, 16:20. Jalon : milestone « Partie 4 — DAG SNCF
(§13-22) », issue #5, PR #17, release
[v0.4.0](https://github.com/alaugier/tp-airflow-sncf/releases/tag/v0.4.0).

## 1. Réussites (vérifiées)

| Livré | Preuve |
|---|---|
| DAG `sncf_services_gare` à six tâches, dépendances par XComArg + `total_count >> raw_path` | Runs réussis du 17/12 à 14:04 (ligne de commande) et 14:34 (interface, Graph View) ; preuves 23, 26, 28 |
| Base `data/sncf_services_gare.db` : 252 faits, 202 gares, 6 types | Empreintes identiques sur 4 runs du 17/12 (`a7b8f23dc5c0091b`, `184037bcc062390a`, `e5488270dbaf3d37`) |
| Chargement atomique (base temporaire substituée) | Test d'échec au milieu du chargement ; nouvel inode à chaque run, ancienne base intacte en cas d'échec (preuve 24) |
| Échec provoqué et relance de la tâche en échec | 3 tentatives, aval en `upstream_failed`, base intacte ; relance dans le même run, XCom amont relu (preuves 31 à 33) |
| Alternative `AirflowFailException` mesurée, non appliquée | 1 tentative, 6 s au lieu de 4 min 09 s (preuve 34) |
| Modèle de données MERISE, 3NF vérifiée sur les données | `scripts/verifier_modele.py` : 7 opérations fautives refusées |
| 46 tests, ruff, mypy | CI verte avant la fusion de #16, #17, #19 et #20 (`gh pr view`) |
| Réponses Q11 à Q24, rendu Word/PDF, rapport LaTeX et annexes | Rendu : 24 réponses ; rapport compilé sans erreur |

## 2. Obstacles rencontrés et résolution

| Obstacle | Résolution |
|---|---|
| pandas valide chaque `to_sql` séparément : un échec au 2e laisse la base à moitié remplacée (mesuré) | Écrire les trois tables dans une base `.tmp`, puis `Path.replace` (atomique sur un même système de fichiers) |
| Égalités dans le top 10 : SQL ne garantit pas l'ordre des lignes égales | Nom de gare en dernier critère de tri ; test sur 11 gares insérées en ordre inverse |
| `DagBag.get_dag` exige la base de métadonnées hors du conteneur | `DagBag(...).dags["…"]` |
| Fichier de DAG cassé ignoré sans erreur (premier essai de Q22) | `dag_discovery_safe_mode` : le fichier doit contenir « airflow » et « dag ». Noté comme limite |
| Nouveau fichier de DAG pris en compte après 119 s à 300 s | `list-import-errors -l` (analyse immédiate), `airflow dags reserialize` |
| Horodatages Airflow incohérents (tâche finie avant d'avoir commencé) | Horloge WSL recalée en arrière (`dmesg` : « Time jumped backwards ») ; durées fiables à quelques secondes près sur ce poste |
| Logs Airflow 3 en JSON, 109 événements pour 14 utiles | `scripts/resumer_logs.py` |
| `>>` rendu « » » en LaTeX ; `\path` interdit dans une légende | `>{}>` ; `\texttt` |
| Bouton « Clear » sans libellé dans l'interface en français | Icône ↻ « Réinitialiser » (Maj + C) ; sélection des tâches par cases à cocher |

Points encore ouverts :

- plusieurs débordements de marge anciens dans le rapport LaTeX (jusqu'à
  51 pt), à traiter à la relecture finale ;
- capitalisation des obstacles ci-dessus dans `memoire-projets`, à faire
  à la clôture (voir § 4).

## 3. Pilotage

- Partie 4 : 338 min réalisées pour 120 prévues (× 2,8), mais sous le
  reprévu du 15/12 (375 min, × 0,9). Rythme de 34 min par section.
- La marge de la matinée du 17/12 a été consommée. Reprévu mis à jour
  dans le plan : partie 5 vers 18:50, clôture vers 20:30 le 17/12.
- Kanban mis à jour : #5 et #14 en « Terminé », #6 en « En cours ».
  Milestone de la partie 4 fermé.

## 4. Conformité aux conventions (vérifiée)

| Point | État |
|---|---|
| Branches `feat-<n>-<nom>`, conservées après fusion | ✅ (`git branch -r`) |
| CI verte avant chaque fusion | ✅ #16, #17, #19, #20 |
| Release : merge commit, tag annoté, avance rapide de `dev` | ✅ v0.4.0 (`git cat-file -t v0.4.0` = `tag`) |
| Pas de secret en clair, `.env` non versionné | ✅ (`git grep`, `git ls-files`) |
| Docstrings et typage | ✅ imposés en CI (ruff `D`, mypy `disallow_untyped_defs`) |
| MCD : « identifiant », pas « PK » | ✅ |
| RGPD | ✅ section 7 de `modelisation_donnees.md` (aucune donnée personnelle) |
| Décisions dans le dépôt | ✅ journal du plan (décisions 13 à 22) |
| Compte rendu par jalon dans `docs/comptes_rendus/` | ⚠️ **écart** : aucun compte rendu pour les parties 1 à 3. Corrigé à partir de ce bilan ; les notes des releases v0.1.0 à v0.3.0 tiennent lieu de comptes rendus pour ces parties |
| Capitalisation dans `memoire-projets` au bilan | ⚠️ **reportée à la clôture**, faute de temps avant les présentations du 18/12 |

## 5. Veille technique (transposable)

- **Remplacement atomique d'une base SQLite** (fichier temporaire, puis
  `Path.replace`) : tout chargement « replace » multi-tables.
- **`airflow dags list-import-errors -l`** en CI : bloque un DAG cassé
  (code de sortie 1), sans attendre le DAG processor.
- **Tracer les XCom** dans les journaux de l'api-server (`/execution/xcoms`) :
  Airflow 3 passe par l'API d'exécution, pas par la base.
- **`AirflowFailException`** pour les contrôles déterministes, en gardant
  `retries` pour les erreurs passagères.
- **Horloge WSL** : vérifier `dmesg` avant d'interpréter des durées
  incohérentes.

## 6. Recadrage

La vérification empirique a été appliquée. Elle a même corrigé deux de
mes affirmations avant publication : la répartition des égalités dans
le top 10 et la durée du run (10,5 s, et non 11 s). Deux erreurs de
méthode, rattrapées avant d'avoir des conséquences :

- un remplacement `sed` a placé un commentaire au milieu d'une
  expression, ce qui aurait faussé l'échec provoqué ;
- le premier fichier cassé de Q22 n'a pas été analysé du tout (règle
  `dag_discovery_safe_mode`, pourtant déjà notée dans le mémento).

Correction : relire le `diff` de toute modification temporaire avant de
déclencher, et consulter le mémento avant un essai.
