# Modélisation des données (méthode Merise)

Modèle des données du pipeline SNCF, établi **après** la section 18 :
le modèle physique peut ainsi être lu dans la base réellement écrite par
`load_sqlite`, et les dépendances fonctionnelles **testées** sur les
données chargées, pas supposées. Mesures du 17/12/2026 (252 lignes).

## 1. Dépendances fonctionnelles, vérifiées sur les données

Une dépendance fonctionnelle A → B signifie : une valeur de A détermine
une seule valeur de B. Vérifiée en comptant, pour chaque valeur de A, le
nombre de valeurs distinctes de B (`groupby(A)[B].nunique()`) : elle est
vraie si ce nombre ne dépasse jamais 1.

| Dépendance | Résultat | Mesure |
|---|---|---|
| `station_code` → `station` | **vraie** | 0 violation sur 202 codes |
| `station` → `station_code` | **vraie** | 0 violation sur 202 noms : correspondance un pour un |
| `station_code` → `service_type` | fausse | 40 gares ont plusieurs types |
| `service_type` → `station_code` | fausse | 5 types sur 6 sont dans plusieurs gares |
| (`station_code`, `service_type`) → toute la ligne | **vraie** | 0 doublon : c'est la clé |
| `snapshot_date` | constante dans un run | une seule valeur par chargement |
| `agg_services_par_gare`, `agg_services_par_type` | **dérivées** du fait | recalculées depuis `fact_services_gare` : identiques |

## 2. Formes normales de la table de faits du TP

`fact_services_gare(service_type, station, station_code, snapshot_date)`,
clé (`station_code`, `service_type`) :

| Forme normale | Respectée ? | Pourquoi |
|---|---|---|
| 1FN : valeurs atomiques, une clé | oui | une valeur par case, clé unique mesurée |
| 2FN : aucun attribut ne dépend d'une **partie** de la clé | **non** | `station` dépend de `station_code` seul : le nom d'une gare est **répété** sur chacune de ses lignes (« Gare de Lyon », code PLY, 4 fois, une par type) |
| 3FN : aucune dépendance entre attributs non clés | (sans objet tant que la 2FN n'est pas atteinte) | |

Les deux tables d'agrégats sont des **données dérivées** : elles
répètent une information calculable depuis le fait. Elles peuvent
diverger de lui si l'un est rechargé sans l'autre (Q19 : chargement non
atomique).

**Ce n'est pas une erreur du TP** : la table de faits est **dénormalisée
pour la lecture**, comme dans un entrepôt analytique. Un analyste lit le
nom de la gare sans jointure. Le modèle normalisé ci-dessous est la
**référence** : il dit ce que les données sont, et ce qu'un chargement
de production devrait garantir.

## 3. Modèle conceptuel (MCD)

```text
┌─────────────────────┐                              ┌──────────────────────────┐
│ GARE                │ 1,n     ╭──────────────╮  1,n │ TYPE_SERVICE             │
│ code_gare (identif.)├─────────┤   PROPOSER   ├──────┤ libelle_service (identif.)│
│ nom_gare            │         │ date_photo-  │      │                          │
└─────────────────────┘         │ graphie      │      └──────────────────────────┘
                                ╰──────────────╯
```

- **GARE** : identifiant `code_gare` (le trigramme), attribut `nom_gare`.
- **TYPE_SERVICE** : identifiant `libelle_service` (« Piano en libre
  service »…). Le jeu ne fournit pas de code : le libellé sert
  d'identifiant.
- **PROPOSER** : une gare propose un type de service. Attribut porté
  par l'association : `date_photographie` (le jour où la présence a été
  observée).

**Cardinalités, lues dans les données** :

| Côté | Cardinalité | Mesure |
|---|---|---|
| GARE → PROPOSER | **1,n** | chaque gare du jeu a de 1 à 4 types ; le jeu ne liste que des gares **équipées** (une gare sans service n'y figure pas, d'où le minimum 1) |
| TYPE_SERVICE → PROPOSER | **1,n** | chaque type est présent dans 1 à 90 gares |

**Évolution avec historique** (Q17, Q19) : si l'on garde une
photographie par jour, la date devient une **entité** PHOTOGRAPHIE
(identifiant `date_photographie`), et PROPOSER une association
**ternaire** GARE, TYPE_SERVICE, PHOTOGRAPHIE ; la clé de la table
d'association inclut alors la date.

## 4. Modèle logique (MLD)

Notation : clé primaire soulignée (ici entre `_`), clé étrangère
précédée de `#`.

```text
GARE (_code_gare_, nom_gare)
TYPE_SERVICE (_libelle_service_)
PROPOSER (_#code_gare_, _#libelle_service_, date_photographie)
```

L'association n,n devient une table dont la clé primaire est composée
des deux clés étrangères. Les trois relations sont en **3FN** : dans
GARE, `nom_gare` dépend de toute la clé ; dans PROPOSER, la date dépend
du couple (gare, type) ; aucun attribut non clé ne dépend d'un autre.

## 5. Modèles physiques (MPD)

### 5.1 Le MPD réellement produit par le DAG

Écrit par `to_sql` (pandas), lu dans `sqlite_master`
(`scripts/inspecter_base.py`, preuve 20) :

```sql
CREATE TABLE "fact_services_gare" ("service_type" TEXT, "station" TEXT, "station_code" TEXT, "snapshot_date" TEXT);
CREATE TABLE "agg_services_par_gare" ("station" TEXT, "station_code" TEXT, "service_count" INTEGER, "service_type_count" INTEGER);
CREATE TABLE "agg_services_par_type" ("service_type" TEXT, "service_count" INTEGER, "station_count" INTEGER);
```

Trois tables **sans clé primaire, sans clé étrangère, sans contrainte,
sans index**. La qualité repose entièrement sur `check_quality`.

### 5.2 Le MPD normalisé proposé

[docs/modele/mpd_normalise.sql](modele/mpd_normalise.sql) : tables
`gare`, `type_service`, `proposer` avec clés primaires, clés étrangères
et contraintes `CHECK` ; les agrégats deviennent des **vues**, qui ne
peuvent pas diverger du fait.

| Contrainte | Règle de gestion | Équivalent dans le pipeline |
|---|---|---|
| `PRIMARY KEY (code_gare, libelle_service)` | un type au plus une fois par gare | `business_key_unique` |
| `code_gare GLOB '[A-Z][A-Z][A-Z]'` | code de 3 lettres majuscules | `station_code_format` |
| `nom_gare NOT NULL`, `length(trim(…)) > 0` | une gare a un nom, non vide | `station_not_null` (qui, lui, laisse passer une chaîne vide) |
| `REFERENCES gare`, `REFERENCES type_service` | pas de service dans une gare inconnue | aucun |
| `date(date_photographie) IS date_photographie` | date au format `AAAA-MM-JJ` | aucun |

**Vérifié avec les données réelles** (`scripts/verifier_modele.py`,
preuve 22) : les 252 lignes entrent (202 gares, 6 types, 252
associations), aucune clé étrangère orpheline, les deux vues donnent
**exactement** les tables du DAG, et chaque contrainte refuse sa donnée
fautive (code en minuscules, sur 4 lettres, avec un chiffre ; gare
inconnue ; doublon de clé ; date invalide).

Deux pièges SQLite rencontrés en écrivant ce schéma, et corrigés :

- `CHECK (date(x) = x)` **accepte** une date invalide : `date('17/12/2026')`
  renvoie `NULL`, la comparaison vaut `NULL`, et SQLite accepte un
  `CHECK` dont le résultat est `NULL`. `IS` compare en traitant `NULL`
  comme une valeur : `NULL IS '17/12/2026'` est faux.
- `code = upper(code)` laisse passer `AB1` (un chiffre n'a pas de
  majuscule). `GLOB '[A-Z][A-Z][A-Z]'` impose trois lettres, en
  respectant la casse.

### 5.3 Pourquoi le DAG garde le modèle de l'énoncé

Le TP demande trois tables remplacées à chaque run : c'est ce que fait
`load_sqlite`. Passer au modèle normalisé changerait le chargement
(création du schéma par une migration, insertion dans l'ordre des clés
étrangères, transaction) et sort du périmètre de l'énoncé. Il est
proposé ici comme cible de production (Q19, Q35), et sa compatibilité
avec les données et les agrégats actuels est démontrée.

## 6. Cohérence de l'association PROPOSER

Mesurée par [scripts/verifier_modele.py](../scripts/verifier_modele.py)
(preuve 22) :

| Risque | Garantie | Résultat |
|---|---|---|
| Couple orphelin (gare ou type inexistant) | clé étrangère | refusé à l'insertion ; `PRAGMA foreign_key_check` sur les données réelles : `[]` |
| Suppression d'une gare encore proposée | clé étrangère (`NO ACTION`) | refusée |
| Gare ou type sans aucun couple (cardinalité minimale 1) | aucune contrainte possible en SQLite ; requête `LEFT JOIN … IS NULL` | accepté puis détecté ; données réelles : aucun |
| Connexion sans `PRAGMA foreign_keys = ON` | aucune : désactivé par défaut, à activer à **chaque** connexion | orphelin accepté, puis détecté par `PRAGMA foreign_key_check` |

Les couples absents (960 sur 202 × 6 = 1 212 possibles) signifient
« service non proposé » : le modèle suppose la source complète. Une ligne
perdue à l'extraction ne s'en distingue que par un contrôle de volume
contre le `total_count` de l'API (Q15).

## 7. Données personnelles (RGPD)

Aucune : des gares (noms et codes publics) et des types d'équipement,
issus d'un jeu ouvert, publié par Gares & Connexions sous licence
**ODbL** (Open Database License, lue dans les métadonnées du catalogue
le 17/12/2026 : attribution et partage à l'identique des bases
dérivées). Aucun traitement de
données personnelles, donc aucune entrée au registre des traitements.
Les seules données personnelles du projet sont techniques et hors du
pipeline (compte `airflow` de l'interface, dans la base de métadonnées).
