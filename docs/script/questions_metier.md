# `scripts/questions_metier.py` expliqué

Fichier : [scripts/questions_metier.py](../../scripts/questions_metier.py).
Tests : [tests/test_questions_metier.py](../../tests/test_questions_metier.py).

## Rôle

Répondre en SQL aux cinq questions métier de la section 25, plus le
contrôle qui éclaire Q28. Pour chaque question, le script affiche le
titre et le résultat en colonnes : la sortie sert de preuve (preuves 40 et 41, coupées en deux par `sed` pour rester lisibles).
Les réponses rédigées sont dans
[reponses_questions.md, section 25](../reponses_questions.md#section-25--questions-métier-finales).

```bash
.venv/bin/python scripts/questions_metier.py            # data/sncf_services_gare.db
.venv/bin/python scripts/questions_metier.py autre.db
```

## Organisation

| Élément | Rôle |
|---|---|
| `QUESTIONS` | Liste de couples (titre, requête SQL), dans l'ordre de l'énoncé. Ajouter une question = ajouter un couple |
| `SERVICES_DE_RECHARGE` | Les deux types comptés comme recharge. « Power & Station » = vélos pour recharger son téléphone (fiche du jeu de données). « Work & Station » n'en fait pas partie, faute de description |
| `REQUETE_RECHARGE` | Question 4, la seule qui prend des paramètres `?` : les types de recharge, passés deux fois (deux `IN`) |
| `afficher(curseur)` | Aligne les colonnes : largeur = la plus longue valeur de chaque colonne, en-tête compris. Les en-têtes viennent de `curseur.description` |
| `main(base)` | Ouvre la base en lecture seule, affiche la date de photographie, puis chaque question |

## Les points à connaître

| Ligne | Ce qu'elle fait |
|---|---|
| `sqlite3.connect(f"file:{base}?mode=ro", uri=True)` | Connexion **en lecture seule** : le script ne peut rien modifier, même par erreur. `uri=True` fait lire le chemin comme une URI, ce qui permet le `?mode=ro` |
| `RANK() OVER (ORDER BY service_count DESC)` | Classe les gares en donnant le **même rang aux égalités** : les rangs passent de 3 à 9, car 6 gares partagent le rang 3. Un `LIMIT 10` couperait au milieu de 32 gares à égalité sans le dire |
| Rang dans une sous-requête, **avant** le `JOIN` | La question 3 joint l'agrégat aux faits pour lister les types de chaque gare. Après la jointure, une gare compte autant de lignes que de types : un `RANK()` calculé à ce stade place les gares à 3 types au rang 9 au lieu de 3. C'est l'erreur commise au premier essai |
| `NOMS_COURTS`, `NOM_COURT` | Abrège les types (« Piano », « Recharge »…) dans la question 3, pour que la liste des types d'une gare tienne sur une ligne de la preuve. `NOM_COURT` est une expression `CASE … WHEN … THEN … END` construite en Python depuis le dictionnaire ; les apostrophes sont doublées (`d''Histoires`), comme l'exige SQL. SQLite n'accepte pas `(VALUES …) AS c(long, court)`, d'où le `CASE` (essayé : erreur de syntaxe) |
| `GROUP_CONCAT({NOM_COURT}, ', ' ORDER BY f.service_type)` | Joint les types d'une gare en une chaîne, triée sur le nom complet. Le `ORDER BY` dans l'agrégat demande SQLite 3.44 ou plus : 3.45.1 sur le poste (le conteneur Airflow n'a que 3.40.1) |
| `COUNT(DISTINCT station_code)` | Compte les **gares**, pas les lignes : une gare qui aurait les deux services de recharge ne compte qu'une fois |
| `UNION ALL` | Ajoute la ligne « Au moins l'un des deux » sous les lignes par type. SQLite n'a pas de `ROLLUP`, qui ferait ce total d'un coup |
| `SUM(g.service_type_count = 1)` | En SQLite, une comparaison vaut 1 ou 0 : la somme compte les lignes qui la vérifient (question 5 bis) |
| `CASE WHEN t.station_count <= 5 THEN (SELECT GROUP_CONCAT(…)) END` | Liste les gares seulement pour les services rares. Au-delà de 5, la liste serait illisible et la colonne reste vide (`NULL`) |

## Les tests

Une base de quatre gares est construite à la main dans un dossier
temporaire : D a 4 types, A en a 3 (dont les deux services de
recharge), B et C en ont 1.

| Test | Ce qu'il fixe |
|---|---|
| `test_recharge_compte_une_gare_une_seule_fois` | A a les deux recharges : 1 gare au total, pas 2 |
| `test_diversite_classe_avant_la_jointure` | D au rang 1, A au rang 2. Vérifié en remettant l'ancienne requête : le test échoue avec `[(1, 'DDD'), (5, 'AAA')]` |
| `test_classement_et_egalites` | Question 1 : D et A passent le seuil ; question 1 bis : B et C à égalité à 1 service |
| `test_main_affiche_chaque_question` | Le script tourne de bout en bout et affiche un bloc par question |

`scripts/` n'est pas un paquet Python : la fixture charge le fichier
avec `importlib.util.spec_from_file_location`, comme on importerait un
module.
