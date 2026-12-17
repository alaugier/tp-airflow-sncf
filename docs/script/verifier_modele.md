# `scripts/verifier_modele.py` expliqué

Fichier : [scripts/verifier_modele.py](../../scripts/verifier_modele.py).
Schéma vérifié : [docs/modele/mpd_normalise.sql](../modele/mpd_normalise.sql).

## Rôle

Démontrer, avec les **données réelles**, que le modèle physique
normalisé ([modélisation](../modelisation_donnees.md)) les accepte, qu'il
reproduit les agrégats du DAG, et que ses contraintes refusent les
données fautives.

```bash
.venv/bin/python scripts/verifier_modele.py
```

## Déroulé

1. `sqlite3.connect(":memory:")` : une base **en mémoire**, qui disparaît
   à la fermeture ; rien n'est écrit sur le disque.
2. `conn.executescript(…)` exécute tout le fichier SQL (plusieurs
   instructions séparées par `;`), dont `PRAGMA foreign_keys = ON`
   (SQLite ne vérifie les clés étrangères que si on le demande).
3. `ATTACH DATABASE ? AS tp` : ouvre **en plus** la base du DAG sous le
   préfixe `tp.` ; une même requête lit l'une et écrit dans l'autre.
4. `INSERT INTO gare SELECT DISTINCT station_code, station FROM
   tp.fact_services_gare` : répartit le fait dénormalisé entre les
   tables normalisées, **dans l'ordre des clés étrangères** (gares et
   types d'abord, associations ensuite).
5. `PRAGMA foreign_key_check` : liste les lignes dont la clé étrangère
   ne pointe sur rien (liste vide = aucune).
6. Compare chaque **vue** (`main.agg_…`) à la **table** du DAG
   (`tp.agg_…`), lignes triées.
7. Tente des opérations fautives (6 insertions, plus la suppression
   d'une gare encore proposée) : chacune doit lever
   `sqlite3.IntegrityError`.
8. Montre les deux limites des clés étrangères (ajout du 17/12) :
   - une gare sans aucun service est **acceptée** (aucune contrainte
     SQLite n'impose la cardinalité minimale 1), puis retrouvée par la
     requête `LEFT JOIN proposer … WHERE p.code_gare IS NULL` : une
     jointure externe garde les gares sans correspondance, avec des
     colonnes `NULL` côté `proposer` ;
   - après `PRAGMA foreign_keys = OFF`, un couple orphelin est
     **accepté**, puis retrouvé par `PRAGMA foreign_key_check`.
   Chaque démonstration est annulée (`conn.rollback()`). Le `commit()`
   qui la précède est nécessaire : `PRAGMA foreign_keys` n'a aucun effet
   au milieu d'une transaction.

## Résultat (17/12/2026, preuve 22)

202 gares, 6 types, 252 associations ; aucune clé orpheline ; les deux
vues identiques aux tables du DAG ; aucune gare ni aucun type sans couple ; 7 opérations fautives refusées ; les deux limites démontrées.
