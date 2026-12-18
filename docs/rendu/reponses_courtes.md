# Réponses courtes aux questions du TP

Version **à rendre** : une réponse de 5 lignes au plus par question,
insérée sous chaque question d'une copie de l'énoncé Word par
[scripts/generer_rendu.py](../../scripts/generer_rendu.py). Le
raisonnement complet, les mesures et les preuves sont dans
[docs/reponses_questions.md](../reponses_questions.md).

Format : un titre `## Qn` par question, suivi du texte de la réponse.
Les lignes d'un paragraphe sont jointes ; une ligne vide commence un
nouveau paragraphe.

Un titre `## Avant Qn` introduit un complément (paragraphes et tableau
markdown) inséré juste **avant** la question n : ici, le tableau des
questions métier de la section 25, avant Q28.

## Q1

Airflow est un système de plusieurs services (interface, scheduler, DAG
processor, worker, PostgreSQL, Redis) que Docker Compose démarre ensemble,
avec 689 dépendances figées par les contraintes officielles. L'image
isole le projet : sur ce poste, DATA CORE tourne avec Airflow 3.1.8 et
Python 3.12, le TP avec Airflow 3.3.2 et Python 3.13, sans conflit.
L'environnement est identique sur tous les postes et se supprime sans trace.

## Q2

Le montage rend les fichiers produits (JSON, Parquet, base SQLite)
persistants, partagés entre les conteneurs et lisibles directement sur le
poste. Sans lui, ils vivraient dans la couche inscriptible du conteneur et
disparaîtraient à sa suppression : vérifié en section 5, un fichier écrit
hors du volume est perdu, celui écrit dans `data/` est retrouvé par un
conteneur neuf.

## Q3

`airflow-init` crée ce que les autres services supposent déjà présent : les
tables de la base de métadonnées, le compte administrateur `airflow` et les
bons droits sur les dossiers montés. Il s'exécute seul, une fois, pour
éviter des migrations concurrentes ; le compose n'autorise le démarrage des
autres services qu'après sa fin réussie (code 0).

## Q4

Le DAG est la définition du workflow (le code) ; un DAG Run est une
exécution de ce DAG. Une Task est une étape déclarée dans le DAG ; une Task
Instance est cette étape dans un DAG Run donné, avec son état, sa durée et
ses logs. Exemple observé : 1 DAG de 9 tâches, 3 runs, donc 27 task
instances.

## Q5

Pour les dépendances, la Graph View : elle dessine les tâches et leurs
flèches. Pour l'historique, la Grid View : une colonne par run et une ligne
par tâche, ce qui permet de comparer les exécutions et de repérer une tâche
qui échoue souvent.

## Q6

Avec `schedule=None`, le DAG ne s'exécute que lorsqu'on le déclenche
(vérifié : aucun run créé à sa réactivation). On choisit le moment de
chaque essai, aucun run ne part sur une version à moitié écrite, et
l'historique ne contient que des runs volontaires.

## Q7

Uniquement lors de l'exécution de la task instance, par le worker. À
l'analyse du fichier, l'appel d'une fonction `@task` ne fait que déclarer
la tâche. Vérifié : le message de la tâche n'apparaît qu'une fois, dans le
log du worker, alors que le fichier a été analysé 3 fois.

## Q8

Trois clés : `serviceattente` (le service), `gare` (le nom de la gare) et
`trigramme` (le code de la gare, trois lettres). Vérifié sur les 252
enregistrements : mêmes clés partout, aucune valeur vide.

## Q9

Le schéma réel peut différer de l'attendu (la clé du service est
`serviceattente`, pas `service`) et un échantillon ne le prouve pas :
l'appel par défaut ne renvoie que 10 lignes sur 252. Observer d'abord
permet de fonder les règles de qualité et le grain sur des faits mesurés
plutôt que sur des suppositions.

## Q10

Le grain dit ce que représente une ligne ; il fixe la clé du `groupby`,
le choix entre `count` et `nunique` et les contrôles possibles. Sans lui,
on mélange des grains sans erreur visible : compter les gares avec
`count` donne 252 au lieu de 202, et additionner un total par gare après
une jointure donne 376 services au lieu de 252.

## Q11

Les tâches s'exécutent dans les conteneurs, où le dossier `data/` du poste
est monté sur `/opt/airflow/data`. Un chemin relatif dépend du dossier
courant du processus : ici `/opt/airflow` (mesuré), donc `./data`
fonctionnerait par chance, mais plus depuis un autre dossier ou une autre
image. Le chemin absolu est le même pour tous les services.

## Q12

Avec `catchup=False`, Airflow n'exécute pas les intervalles passés depuis
`start_date`. Une fois le DAG quotidien, `catchup=True` créerait 349 runs
depuis le 01/01/2026, qui téléchargeraient tous le même état actuel de
l'API. Les essais restent ainsi simples à lire et à relancer.

## Q13

Une réponse vide n'est pas une erreur HTTP : mesuré, l'API renvoie 200 et
`total_count: 0`, que `raise_for_status()` laisse passer. Sans échec
explicite, le run serait vert et le chargement remplacerait les tables de
la veille par des tables vides. L'exception arrête le DAG avant
l'extraction, préserve la base et déclenche les relances prévues.

## Q14

Ce qu'une tâche renvoie devient un XCom, stocké dans la base de métadonnées d'Airflow. Mesuré : le chemin occupe 42 octets, le fichier JSON 28 235. Les XCom sont faits pour des métadonnées (un compte, un chemin), pas pour des données métier, qui grossissent et ralentiraient l'ordonnanceur. Le fichier reste aussi consultable et réutilisable après le run. Condition : toutes les tâches voient le même disque, ici le volume `/opt/airflow/data`.

## Q15

La pagination par `offset` repose sur les rangs. Si une ligne est ajoutée entre deux appels, les rangs glissent : une ligne déjà lue est relue (doublon) et une autre n'est jamais lue (oubli), sans aucune erreur HTTP. Sans tri, l'ordre n'est même pas garanti d'un appel à l'autre. Le tri stable (`gare, serviceattente`, paire unique) rend l'effet reproductible, mais ne l'empêche pas ; la déduplication efface le doublon et l'oubli reste invisible. Seule une comparaison au `total_count` annoncé par l'API le révélerait.

## Q16

Clé retenue : (`station_code`, `service_type`), un type de service dans une gare, soit le grain de la table de faits (0 doublon mesuré sur 252 lignes). Le code de gare est préféré au nom, car il est court et normalisé. Limite : le jeu n'a ni identifiant d'équipement ni quantité. Deux pianos dans la même gare donneraient deux lignes identiques, fusionnées en une : on sous-compterait, sans pouvoir distinguer un vrai doublon de deux équipements. La clé mesure la présence d'un type de service, pas un nombre d'équipements.

## Q17

L'API ne date pas l'état qu'elle décrit : ses enregistrements n'ont aucun champ date (mesuré). `snapshot_date` note le jour de la photographie, ce qui permet la traçabilité de chaque ligne, un contrôle de fraîcheur et, si l'on accumule les photographies, le suivi des services qui apparaissent ou disparaissent. C'est une date et non un horodatage : deux runs le même jour donnent la même valeur (idempotence). Limite : c'est la date d'extraction, et le rechargement complet ne garde pas l'historique.

## Q18

Airflow fixe l'état d'une tâche selon sa façon de se terminer, pas selon ce qu'elle affiche. Un simple message laisserait la tâche en succès. `load_sqlite` remplacerait alors les tables par des données invalides, et le run serait vert. L'exception met la tâche en échec et bloque le chargement (`upstream_failed`), si bien que la base garde le dernier bon état. L'échec est visible et peut déclencher une alerte, et le message nomme les contrôles en échec.

## Q19

Oui : chaque table est recréée à partir des seules données du run, et deux runs donnent des tables identiques (mesuré). En production, ce chargement ne garde pas d'historique et n'est pas atomique : chaque `to_sql` valide sa table aussitôt (mesuré), donc un arrêt entre deux tables laisse la base incohérente (corrigé dans notre DAG : base temporaire substituée d'un bloc). Les tables sont recréées sans clé primaire, contrainte ni index, et un jeu vide effacerait tout. On préfère des tables à schéma fixe, chargées dans une transaction, par ajout daté ou par upsert.

## Q20

La diversité est le nombre de types différents : `nunique` compte les valeurs distinctes, `count` compte les lignes non nulles. Aujourd'hui, les deux coïncident parce que la clé (gare, type) est unique. Mais ils divergent dès que le grain change. Mesuré avec deux photographies empilées : à Ablon, `count` vaut 2 et `nunique` vaut 1. `nunique` mesure la diversité quel que soit le grain.

## Q21

Airflow déduit les dépendances où le retour d'une tâche est passé en argument à la suivante : extract → transform → quality → load → validate (les chemins transmis par XCom). Il faut ajouter explicitement check_api → extract_services, car extract_services ne reçoit pas total_count : `total_count >> raw_path`. Mesuré : sans cette ligne, les deux tâches démarrent en parallèle et l'extraction tourne même si l'API est en panne.

## Q22

L'interface ne montre une erreur d'import qu'une fois le fichier analysé par le DAG processor et l'erreur enregistrée en base : 119 s mesurées, jusqu'à 300 s pour un nouveau fichier. `list-import-errors -l` analyse les fichiers à la demande : l'erreur apparaît en 7 s avec la trace complète. La commande renvoie le code 1 en cas d'erreur, et peut donc bloquer un DAG cassé dans une CI. Attention : un fichier sans les mots « airflow » et « dag » est ignoré sans erreur.

## Q23

`check_quality` est la barrière qui protège la base. Le chargement remplace les tables : des données non conformes effaceraient la dernière bonne version, et les utilisateurs liraient des agrégats faux sans le savoir. La validation métier, qui ne contrôle qu'un classement, pourrait même finir verte. Mesuré : avec la règle faussée, `load_sqlite` reste en `upstream_failed`, sans aucun log, et la base garde son inode et sa date. C'est la règle par défaut d'Airflow (`all_success`).

## Q24

Tout relancer crée un nouveau run : les 6 tâches, un nouvel appel à l'API, de nouveaux fichiers (10,5 s). Relancer à partir de `check_quality` reste dans le même run : 3 tâches seulement, sans appel à l'API, avec les fichiers et l'XCom de `transform_services` déjà produits (3,4 s). `check_quality` passe à l'essai 4, et l'historique garde la trace de l'échec. Limite : les chemins de fichiers étant fixes, un autre run intercalé aurait remplacé les données relues.

## Q25

Cinq champs, de gauche à droite : minute `0`, heure `7`, jour du mois `*` (tous), mois `*` (tous), jour de la semaine `*` (tous). Soit chaque jour à 07:00, dans le fuseau du DAG (Europe/Paris, celui du `start_date`). Mesuré : le scheduler prévoit le prochain run le 18/12 à 06:00 UTC, soit 07:00 à Paris. L'été, ce serait 05:00 UTC : le changement d'heure est géré.

## Q26

L'heure de déclenchement est le moment où le run démarre ; l'intervalle de données est la période qu'il traite. En Airflow 2, un run quotidien part à la fin de son intervalle : celui qui démarre le 19/12 à 7 h traite la période du 18/12 7 h au 19/12 7 h. En Airflow 3, par défaut, un cron est un simple déclencheur, sans intervalle (mesuré : début = fin = 18/12 7 h). Pour notre photographie de l'API, c'est la bonne lecture.

## Q27

Panne réseau temporaire : oui. La coupure peut disparaître d'elle-même, et la tentative suivante, 2 min plus tard, a des chances de réussir sans intervention (délai à allonger si besoin, ou `retry_exponential_backoff=2.0` pour le doubler à chaque tentative). Colonne mal nommée : non. L'erreur est déterministe : même exception à chaque tentative, alerte retardée de 4 min pour rien. Mesuré avec une URL invalide : 3 échecs identiques (`NameResolutionError`) à 16:54, 16:56 et 16:58, puis `failed` et 5 tâches en `upstream_failed`. Contre une erreur de code, il faut un test unitaire, ou `AirflowFailException` pour échouer sans retry.

## Avant Q28

Mesuré en SQL par `scripts/questions_metier.py` sur la base du DAG (photographie du 17/12/2026 : 252 services, 202 gares, 6 types).

| Question | Réponse |
|---|---|
| Les dix gares qui proposent le plus de services | Pas de top 10 strict : Gare de Lyon et Nîmes (4 services), puis 6 gares à 3 (Aéroport CDG 2 TGV, Champagne-Ardenne TGV, Monaco, Montpellier Sud de France, Nantes, Nîmes Pont-du-Gard). Les places 9 et 10 sont partagées par **32 gares** à 2 services. 162 gares (80 %) n'en ont qu'un. |
| Types de services les plus fréquents | Work & Station (90 gares, 44,6 %), piano en libre service (69, 34,2 %), rechargement portables et tablettes (54, 26,7 %), distributeur d'histoires courtes (35, 17,3 %), baby-foot (3, 1,5 %), Power & Station (1, 0,5 %). |
| Gares à la plus grande diversité | Les mêmes : une gare n'a jamais deux fois le même type, donc nombre de services = nombre de types. Les 8 premières ont toutes un piano et une recharge. |
| Gares avec une solution de recharge | **55** : 54 « Rechargement portables et tablettes » et 1 « Power & Station » (vélos qui rechargent le téléphone), aucune n'a les deux. Work & Station n'est pas compté, faute de description (140 gares avec lui). |
| Services concentrés dans peu de gares | Power & Station (Rouen Rive Droite) et baby-foot (Besançon Franche-Comté TGV, Calais-Fréthun, Monaco), présents seulement dans des gares qui ont d'autres services. Les 40 gares multiservices (20 %) portent 36 % des services. |

## Q28

Les deux tables n'ont pas le même grain. `fact_services_gare` a une ligne par couple (gare, type de service) : 252 lignes. `agg_services_par_gare` a une ligne par gare : 202 lignes. Une gare à 3 services a 3 lignes de faits et 1 ligne d'agrégat. Les deux se raccordent par la somme : `SUM(service_count)` vaut 252 (mesuré). L'écart de 50 vient des 40 gares qui ont plusieurs services (90 services à elles seules).

## Q29

Le taux de couverture par type de service : la part des gares équipées (Work & Station 44,6 %, piano 34,2 %, recharge 26,7 %, Baby-foot 1,5 %). Il se lit sans explication, il guide le déploiement et il se suit dans le temps grâce à la photographie quotidienne. Deux précautions : la source ne liste que les 202 gares qui ont au moins un service, ce n'est donc pas un taux national ; et une présence ne dit rien de l'usage, qu'il faudrait mesurer à part.

## Q30

Airflow déclenche le pipeline chaque jour à 7 h, heure de Paris. Il ordonne les six tâches selon leurs dépendances et bloque la suite si une tâche échoue, par exemple le contrôle qualité. Il exécute chaque tâche sur un worker et leur fait passer de petites valeurs par XCom (un entier, des chemins de fichiers). Il relance automatiquement une tâche en échec, et permet de relancer à la main à partir d'une tâche. Il trace les états, tentatives, journaux et durées, sans transformer lui-même aucune donnée.

## Q31

Orchestration : le `@dag` (planning, date de début, rattrapage, retries), les décorateurs `@task`, le câblage des dépendances et le passage des chemins par XCom. Logique métier : l'URL et la pagination de l'API, le nettoyage et la clé métier, les règles de qualité, les agrégats, le chargement SQLite et la requête du top 10. Limite : le métier est écrit dans les fonctions `@task`, donc testable seulement en important Airflow. En production, je le sortirais dans un module Python appelé par des tâches courtes.

## Q32

Un XCom est stocké dans la base de métadonnées d'Airflow, faite pour de petites valeurs de pilotage. Mesuré : Airflow 3 sait sérialiser un DataFrame, mais nos 252 lignes y pèsent 15 951 caractères, contre 3 à 47 pour nos XCom actuels (entier, chemins). Ce volume croît avec les données, se répète à chaque run et transite par l'API d'exécution. Un fichier n'est écrit qu'une fois, reste consultable et permet de relancer une tâche : XCom ne transporte donc que son chemin.

## Q33

Sans risque : `check_api`, `check_quality` et `validate_business_result`, qui ne font que lire. Avec attention : `extract_services` récupère l'état de l'API au moment de la relance, `transform_services` date la photographie du jour de la relance, et `load_sqlite` remplace toute la base (un ancien run écraserait une photographie récente). Surtout, les chemins sont fixes et partagés par tous les runs, et `max_active_runs` vaut 16 par défaut. À corriger : `max_active_runs=1` et un dossier par run.

## Q34

Ajouter chaque photographie au lieu de remplacer la base : une table `historique_services (station_code, service_type, snapshot_date)` à clé primaire sur les trois colonnes, alimentée en effaçant puis réinsérant la date du run (idempotent). Les changements se déduisent par `EXCEPT` entre deux dates : présent le jour J et absent la veille = ajouté, l'inverse = retiré. Essayé sur une copie avec une photographie fabriquée : les deux changements sont retrouvés, et rejouer une journée ne crée pas de doublon.

## Q35

Par priorité : isoler les runs (`max_active_runs=1`, fichiers par run) ; historiser et dater par la date du run ; alerter en cas d'échec (`on_failure_callback`) ; contrôler les volumes (lignes extraites contre `total_count`, plafond de pages qui fait échouer) ; mettre l'URL et les chemins en configuration (Connection, Variable) ; sortir le métier du DAG ; passer à PostgreSQL et à un stockage objet ; sécuriser (HTTPS, comptes nominatifs, secrets) ; purger journaux et anciens runs, sauvegarder.
