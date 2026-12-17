-- Modèle physique normalisé (SQLite), proposé à partir du MCD et du MLD
-- de docs/modelisation_donnees.md. Ce n'est PAS le schéma écrit par le DAG
-- (load_sqlite, trois tables créées par pandas, sans contrainte) : c'est la
-- cible qu'un chargement de production viserait (Q19).
-- Vérifié le 17/12/2026 avec les 252 lignes réelles (preuve 22).

-- Désactivé par défaut et propre à chaque connexion : un client qui
-- l'omet peut écrire un orphelin (mesuré) ; PRAGMA foreign_key_check le
-- retrouve après coup.
PRAGMA foreign_keys = ON;

-- Une gare, identifiée par son trigramme (dépendance code_gare -> nom_gare
-- vérifiée dans les deux sens : 202 codes, 202 noms).
CREATE TABLE gare (
    -- GLOB respecte la casse : exactement 3 lettres majuscules, comme le
    -- contrôle station_code_format (un upper() laisserait passer « AB1 »).
    code_gare TEXT PRIMARY KEY CHECK (code_gare GLOB '[A-Z][A-Z][A-Z]'),
    nom_gare  TEXT NOT NULL UNIQUE CHECK (length(trim(nom_gare)) > 0)
);

-- Un type de service d'attente (6 libellés au 17/12/2026).
CREATE TABLE type_service (
    libelle_service TEXT PRIMARY KEY CHECK (length(trim(libelle_service)) > 0)
);

-- Association PROPOSER : un type de service présent dans une gare, à la
-- date de la photographie. Clé = (gare, type) : un seul état gardé.
CREATE TABLE proposer (
    code_gare         TEXT NOT NULL REFERENCES gare (code_gare),
    libelle_service   TEXT NOT NULL REFERENCES type_service (libelle_service),
    -- « IS » et non « = » : date() renvoie NULL pour une date invalide, et
    -- un CHECK dont le résultat est NULL est accepté par SQLite (mesuré).
    date_photographie TEXT NOT NULL CHECK (date(date_photographie) IS date_photographie),
    PRIMARY KEY (code_gare, libelle_service)
);

-- Les agrégats sont des données dérivées : des vues, recalculées à la
-- lecture, ne peuvent pas diverger de la table de faits.
CREATE VIEW agg_services_par_gare AS
SELECT g.nom_gare        AS station,
       g.code_gare       AS station_code,
       COUNT(*)          AS service_count,
       COUNT(DISTINCT p.libelle_service) AS service_type_count
FROM proposer AS p
JOIN gare AS g ON g.code_gare = p.code_gare
GROUP BY g.nom_gare, g.code_gare;

CREATE VIEW agg_services_par_type AS
SELECT libelle_service             AS service_type,
       COUNT(*)                    AS service_count,
       COUNT(DISTINCT code_gare)   AS station_count
FROM proposer
GROUP BY libelle_service;
