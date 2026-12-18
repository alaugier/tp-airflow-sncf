-- Démonstration de Q34 (section 26) : historiser les photographies quotidiennes
-- et en déduire les services ajoutés ou retirés d'un jour à l'autre.
--
-- À exécuter sur une COPIE de la base (la table historique_services n'existe
-- pas dans la base du DAG) :
--   d=$(mktemp -d); cp data/sncf_services_gare.db "$d/"
--   sqlite3 "$d/sncf_services_gare.db" < docs/modele/historique_services_demo.sql
--
-- La photographie du 18/12 est FABRIQUÉE à partir de celle du 17/12 : Rouen Rive
-- Droite (RRD) perd Power & Station, Ablon (ABL) gagne un piano.

-- Une ligne par service, par gare et par jour : la clé interdit les doublons.
CREATE TABLE historique_services (
    station_code  TEXT NOT NULL,
    service_type  TEXT NOT NULL,
    snapshot_date TEXT NOT NULL,
    PRIMARY KEY (station_code, service_type, snapshot_date)
);

-- Chargement idempotent d'une journée : effacer la date, puis l'insérer.
DELETE FROM historique_services WHERE snapshot_date = '2026-12-17';
INSERT INTO historique_services
SELECT station_code, service_type, snapshot_date FROM fact_services_gare;

-- Photographie fabriquée du 18/12.
INSERT INTO historique_services
SELECT station_code, service_type, '2026-12-18' FROM fact_services_gare
WHERE NOT (station_code = 'RRD' AND service_type = 'Power & Station');
INSERT INTO historique_services VALUES ('ABL', 'Piano en libre service', '2026-12-18');

.headers on
.mode column

-- Différences entre deux jours : EXCEPT garde ce qui est dans l'un et pas dans l'autre.
SELECT 'ajouté' AS evenement, station_code, service_type FROM (
    SELECT station_code, service_type FROM historique_services WHERE snapshot_date = '2026-12-18'
    EXCEPT
    SELECT station_code, service_type FROM historique_services WHERE snapshot_date = '2026-12-17'
)
UNION ALL
SELECT 'retiré', station_code, service_type FROM (
    SELECT station_code, service_type FROM historique_services WHERE snapshot_date = '2026-12-17'
    EXCEPT
    SELECT station_code, service_type FROM historique_services WHERE snapshot_date = '2026-12-18'
);

SELECT snapshot_date, COUNT(*) AS services FROM historique_services GROUP BY snapshot_date;

-- Rejeu du chargement du 17/12 : les volumes ne bougent pas (idempotence).
DELETE FROM historique_services WHERE snapshot_date = '2026-12-17';
INSERT INTO historique_services
SELECT station_code, service_type, snapshot_date FROM fact_services_gare;
SELECT snapshot_date, COUNT(*) AS services FROM historique_services GROUP BY snapshot_date;
