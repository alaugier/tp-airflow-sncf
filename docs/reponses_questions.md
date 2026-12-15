# Réponses aux questions du TP Airflow SNCF

Chaque réponse s'appuie sur ce qui a réellement été observé pendant le TP
(sortie de commande, log, extrait de données). Les observations sont citées
en bloc de code sous la question concernée.

<!-- Les sections sont ajoutées au fil du TP, une par section de l'énoncé. -->

## Section 1 — Vérifier les prérequis

### Observations

```
$ docker --version
Docker version 29.5.3, build d1c06ef
$ docker compose version
Docker Compose version v5.1.4          # « compose » avec un espace : plugin v2+
```

Éditeur : VS Code (session WSL). Navigateur : le port 8080 est **déjà
occupé** par `datacore-airflow` (pile DATA CORE), point à trancher avant la
section 6.

Contrôles complémentaires sur le poste :

```
$ free -h
               total   used   free   shared  buff/cache   available
Mem:           7.6Gi   5.5Gi  88Mi   45Mi    2.2Gi        2.1Gi
$ docker stats --no-stream        # pile DATA CORE, 9 conteneurs
datacore-airflow   1.02GiB   …   (les 8 autres : ~0,6 Gio au total)
$ ss -ltn                          # ports utiles au compose officiel
0.0.0.0:8080  (datacore-airflow)   0.0.0.0:5432  (datacore-staging-db)
$ docker run --rm --entrypoint bash apache/airflow:3.3.2 -c 'python --version; airflow version; pip list'
Python 3.13.15
3.3.2
pandas 3.0.5 / pyarrow 25.0.1 / requests 2.34.2   # déjà présents dans l'image
```

### Q1. Pourquoi utilisons-nous Docker plutôt qu'une installation globale de toutes les dépendances Airflow sur le poste ?

1. **Airflow n'est pas un simple paquet, c'est un système de plusieurs
   services** (API/interface, scheduler, dag-processor, triggerer, worker,
   base de métadonnées PostgreSQL, Redis pour l'exécuteur Celery). Docker
   Compose les décrit et les démarre ensemble, de façon reproductible.
   Les installer et les configurer à la main sur le poste serait long et
   source d'erreurs.
2. **Un ensemble de dépendances figé et cohérent** : le fichier de
   contraintes officiel d'Airflow 3.3.2 épingle **689 paquets**. L'image
   les embarque déjà résolus et testés ensemble (par exemple pandas 3.0.5
   et pyarrow 25.0.1). Une installation globale par pip risquerait des
   conflits avec les autres projets Python du poste.
3. **Isolation entre projets, observée ici concrètement** : le poste
   exécute déjà DATA CORE avec **Airflow 3.1.8 sous Python 3.12.13**, alors
   que le TP impose **Airflow 3.3.2 sous Python 3.13.15**. Le Python du
   poste est en 3.12.3 et ne contient pas Airflow (`ModuleNotFoundError`).
   Deux versions d'Airflow et de Python ne peuvent pas cohabiter dans une
   installation globale, alors que deux piles de conteneurs le peuvent.
4. **Environnement identique sur tous les postes** (Windows, macOS,
   Linux) : même image, donc mêmes versions et mêmes chemins
   (`/opt/airflow/...`). C'est l'argument de l'énoncé, et le même que pour
   la CI et la production.
5. **Réversibilité** : `docker compose down` supprime l'environnement
   sans laisser de traces sur le système. Repartir de zéro ne coûte
   qu'un `airflow-init`.

Limite observée : cette isolation n'est pas gratuite en ressources. Il
reste 2,1 Gio de mémoire disponible avec DATA CORE active, alors que la
documentation officielle recommande au moins 4 Go pour le compose
complet. Les conteneurs isolent les dépendances, pas la mémoire ni les
ports (8080 et 5432 déjà pris).

## Section 2 — Créer le projet

Pas de question dans cette section. Le dossier du projet existait déjà
(`tp_airflow_sncf`, dépôt `tp-airflow-sncf`), donc seuls les
sous-dossiers ont été créés :

```
$ mkdir dags logs plugins config data
$ ls -la
drwxr-xr-x  2 alaugier alaugier 4096 Dec 15 10:56 config
drwxr-xr-x  2 alaugier alaugier 4096 Dec 15 10:56 dags
drwxr-xr-x  2 alaugier alaugier 4096 Dec 15 10:56 data
drwxr-xr-x  2 alaugier alaugier 4096 Dec 15 10:56 logs
drwxr-xr-x  2 alaugier alaugier 4096 Dec 15 10:56 plugins
```

Les dossiers appartiennent à l'utilisateur du poste. Avec
`AIRFLOW_UID=$(id -u)` (section 4), les conteneurs écriront sous la même
identité, ce qui évite les erreurs de permission sur `logs/` déjà
rencontrées sur un autre projet. `dags/`, `plugins/`, `config/` et
`data/` contiennent un `.gitkeep` pour exister dans un clone du dépôt ;
`logs/` n'est pas versionné.
