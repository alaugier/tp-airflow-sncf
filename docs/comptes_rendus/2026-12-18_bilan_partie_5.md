# Bilan d'étape — Partie 5 : planification, retries, analyse et bilan

Date : 18/12/2026, 09:10. Jalon : milestone « Partie 5 — Planification,
retries, bilan (§23-26) », issue #6, PR #21, release
[v0.5.0](https://github.com/alaugier/tp-airflow-sncf/releases/tag/v0.5.0).

## 1. Réussites (vérifiées)

| Livré | Preuve |
|---|---|
| Exécution quotidienne à 7 h, heure de Paris (`CronTriggerTimetable`, `catchup=False`), comparée à un planning par intervalle | `scripts/comparer_plannings.py`, preuves 35 et 36 |
| Rattrapage du dernier créneau manqué, observé deux fois | Run du 17/12 exécuté à 16:24, dès l'activation (preuve 39) ; run du 18/12 exécuté à 08:33, au démarrage de la machine éteinte à 7 h, six tâches réussies à la première tentative (preuve 43) |
| Retries testés avec une URL invalide | `check_api` : deux passages par `up_for_retry`, puis `failed` ; aval en `upstream_failed` ; base intacte ; DAG restauré (`git diff` vide) (preuves 37, 38) |
| Questions métier en SQL, base ouverte en lecture seule | `scripts/questions_metier.py`, 4 tests dont un qui échoue si le classement est recalculé après la jointure (vérifié par mutation) ; même sortie chez l'apprenant (preuves 40, 41) |
| Tableau des réponses métier dans le rendu Word, avant Q28 | Capture `docs/captures/s25_tableau_rendu_word.png` ; rendu : 35 questions, 35 réponses |
| Bilan et recul (Q30 à Q35) appuyé sur des mesures | DataFrame en XCom : 15 951 caractères contre 3 à 47 ; `max_active_runs` à 16 par défaut ; historisation essayée sur une copie de la base (preuve 42) |
| Base du 18/12 livrée | 252 faits, 202 gares, 6 types ; aucun service ajouté ni retiré par rapport au 17/12 (`EXCEPT` dans les deux sens : 0 ligne) |
| 53 tests, ruff, mypy ; rapport LaTeX complété (exploitation, résultats et limites) | CI verte sur chaque commit de #21 et sur #22 ; rapport compilé sans erreur |

## 2. Obstacles rencontrés et résolution

| Obstacle | Résolution |
|---|---|
| Affirmation fausse en section 23 : « aucun run de rattrapage » | La liste des runs avait été tronquée par `head -4`. Corrigé partout (réponses, rapport, figure, plan) et signalé à l'apprenant ; preuve 39 ajoutée |
| Question 3 : des gares à 3 types classées au rang 9 | `RANK()` calculé après la jointure avec les faits, donc sur des lignes dupliquées. Classement calculé d'abord dans une sous-requête ; un test le verrouille |
| SQLite : pas d'alias de colonnes sur `VALUES`, pas de `ROLLUP` | Expression `CASE` construite en Python ; `UNION ALL` pour la ligne de total |
| `GROUP_CONCAT(... ORDER BY ...)` exige SQLite 3.44 | 3.45.1 sur l'hôte, 3.40.1 dans les conteneurs : le script tourne sur l'hôte. Noté au mémento |
| Preuve 40 illisible (lignes de 185 caractères) | Noms de types abrégés, preuve coupée en deux (40 et 41) |
| Démonstration d'historique : clé primaire violée | Brest avait déjà un piano ; exemple déplacé à Ablon (et non « Abbeville », trigramme mal lu puis corrigé) |
| `retry_exponential_backoff` décrit comme un interrupteur | C'est un multiplicateur (flottant) : vérifié par `inspect.signature` et la docstring de `BaseOperator`, puis corrigé |
| `gh pr checks` juste après un push affiche le run précédent | `gh run list`, puis `gh run watch <id> --exit-status` |
| Page « Travailler » de SNCF Gares & Connexions : HTTP 403 pour les outils automatisés | Source citée comme consultée par l'apprenant, sans prétendre l'avoir relue |
| Machine éteinte à 7 h le 18/12 (oubli) | Aucune perte : conteneurs en `restart: always`, Docker lancé par systemd, rattrapage du créneau manqué au démarrage. La pile n'avait volontairement pas été arrêtée la veille |

Points encore ouverts :

- débordements de marge anciens dans le rapport LaTeX (13 avertissements
  « Overfull », jusqu'à 51 pt), et section « Pilotage » du rapport qui
  parle encore de présentations le 18/12 : relecture finale ;
- versionnement du PDF du rapport (annoncé par `.gitignore`, jamais
  fait) : à décider à la clôture ;
- capitalisation dans `memoire-projets` des obstacles des parties 4 et 5,
  à faire à la clôture.

## 3. Pilotage

- Partie 5 : 115 min réalisées pour 60 prévues (× 1,9), sous le reprévu
  du 17/12 (140 min, × 0,8). Rythme de 29 min par section, le meilleur
  du TP : l'outillage documentaire (preuves, rendu, mémento) était en
  place.
- Le reprévu annonçait la clôture le 17/12 vers 20:30. Le travail s'est
  arrêté vers 18:45 le 17/12, à la demande de l'apprenant ; la clôture se
  fait le 18/12, sans échéance de présentation (rendu Simplonline ou
  présentation en janvier 2027, pas encore fixé).
- Horloge : `dmesg` comptait 18 reculs le 17/12. Aucun depuis le
  démarrage du 18/12 à 08:33.
- Kanban : #6 en « Terminé », #7 en « En cours ». Milestone de la
  partie 5 fermé.

## 4. Conformité aux conventions (vérifiée)

| Point | État |
|---|---|
| Branche `feat-6-planification-bilan`, conservée après fusion | ✅ (`git branch -r`) |
| CI verte avant chaque fusion | ✅ #21 : CI de `728ebae` verte à 07:42 UTC, fusion à 07:57 ; #22 : CI verte à 07:59:12, fusion à 07:59:24 |
| Release : merge commit, tag annoté, avance rapide de `dev` | ✅ v0.5.0 (`git cat-file -t v0.5.0` = `tag`), `dev` = `main` = `d924db5` |
| Aucune attribution IA dans les commits et la PR | ✅ 0 occurrence sur `v0.4.0..v0.5.0` et dans le corps de #21 |
| Pas de secret en clair, `.env` non versionné | ✅ (`git ls-files`, `git grep`) ; la clé Fernet n'est jamais affichée |
| Docstrings et typage | ✅ imposés en CI (ruff `D`, mypy `disallow_untyped_defs`) sur `questions_metier.py` et son test |
| Modifications temporaires du DAG jamais committées | ✅ section 24 : URL invalide restaurée par `git checkout`, `git diff` vide avant commit |
| MCD : « identifiant », pas « PK » | ✅ schéma inchangé ; la table d'historique (Q34) n'est qu'une démonstration SQL |
| RGPD | ✅ aucune donnée personnelle nouvelle |
| Décisions dans le dépôt | ✅ journal du plan (décisions 23 à 26, et rattrapage du 18/12) |
| Compte rendu par jalon | ✅ ce fichier |
| Capitalisation dans `memoire-projets` | ⚠️ **reportée à la clôture**, comme convenu avec l'apprenant |

## 5. Veille technique (transposable)

- **`catchup=False` ne veut pas dire « aucun rattrapage »** : Airflow
  exécute quand même le dernier créneau manqué, à l'activation ou au
  redémarrage. Utile à savoir pour tout DAG quotidien sur un poste qui
  s'éteint.
- **`restart: always` et `docker compose stop`** : même arrêtée à la
  main, la pile repart au prochain démarrage de Docker (donc de WSL) ;
  seul `unless-stopped` la laisserait arrêtée (documentation Docker,
  corrigé le 18/12 lors de l'annexe Docker).
- **SQLite selon la version** : `GROUP_CONCAT(... ORDER BY ...)` à partir
  de 3.44, pas de `ROLLUP`, pas d'alias sur `VALUES`. Vérifier la version
  de chaque environnement (hôte et conteneurs).
- **Classer avant de joindre** : une fonction de fenêtre calculée après
  une jointure 1-n se calcule sur les lignes dupliquées.
- **Comparer deux photographies par `EXCEPT`** dans les deux sens, et
  rendre le chargement idempotent (supprimer la date avant d'insérer).
- **CI après un push** : `gh run watch <id>` plutôt que `gh pr checks`,
  qui peut encore montrer le run précédent.

## 6. Recadrage

La vérification empirique a été appliquée, mais pas toujours avant
d'affirmer. Quatre erreurs sont passées par un premier jet :

- le rattrapage nié en section 23, à cause d'une sortie tronquée ;
- le rang calculé après la jointure (question 3) ;
- 133 gares annoncées au lieu de 140 (mesurées) ;
- `retry_exponential_backoff` décrit comme un interrupteur.

Toutes ont été corrigées avant la fusion, et la première a été signalée
explicitement à l'apprenant. Correction de méthode : ne jamais tronquer
(`head`) une sortie dont on tire une conclusion d'absence, et vérifier
chaque nombre cité par une requête relancée au moment de l'écrire.
