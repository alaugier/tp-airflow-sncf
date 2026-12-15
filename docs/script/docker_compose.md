# `docker-compose.yaml` expliqué bloc par bloc

[← Guide du code](../guide_du_code.md) · Fichier source : [docker-compose.yaml](../../docker-compose.yaml)

**Rôle** : décrire les 8 conteneurs d'Airflow et les démarrer ensemble.
Ce fichier n'est **pas écrit par nous**. C'est le fichier officiel
d'Airflow 3.3.2 (`https://airflow.apache.org/docs/apache-airflow/3.3.2/docker-compose.yaml`),
téléchargé tel quel. La seule modification est l'ajout du volume
`data` (section 5). Cette page explique comment il est construit, pour
savoir le lire.

---

## 1. Un bloc commun réutilisé : ancre `&` et alias `*`

```yaml
x-airflow-common:
  &airflow-common
  image: ${AIRFLOW_IMAGE_NAME:-apache/airflow:3.3.2}
  environment:
    &airflow-common-env
    AIRFLOW__CORE__EXECUTOR: CeleryExecutor
    ...
```

- Les clés qui commencent par **`x-`** sont des *extensions* : Docker
  Compose les ignore comme services. Elles servent de modèles.
- **`&airflow-common`** pose une **ancre** YAML, c'est-à-dire un nom sur ce
  bloc, et **`*airflow-common`** y fait référence plus bas. C'est
  l'équivalent YAML d'une variable : on écrit la configuration commune
  (image, variables, volumes, utilisateur) une seule fois pour les six
  services Airflow.

## 2. Valeur par défaut : `${VARIABLE:-défaut}`

```yaml
  image: ${AIRFLOW_IMAGE_NAME:-apache/airflow:3.3.2}
  user: "${AIRFLOW_UID:-50000}:0"
```

Compose remplace `${...}` par la valeur trouvée dans l'environnement ou
dans le fichier `.env`. **`:-`** signifie « sinon, prendre la valeur qui
suit ». C'est par ce mécanisme que le `.env` de la section 4 pilote le
compose sans le modifier.

`user: "UID:0"` fait tourner le processus sous l'UID donné, avec le
groupe 0 (root). Si l'UID est celui du poste, les fichiers écrits dans
`logs/` ou `data/` appartiennent à l'utilisateur du poste.

## 3. Fusion d'un modèle : `<<:`

```yaml
  airflow-scheduler:
    <<: *airflow-common
    command: scheduler
```

**`<<:`** est la *clé de fusion* YAML : on recopie toutes les clés du
bloc ancré, puis on ajoute ou remplace celles qui sont propres au
service. Les six services Airflow partagent ainsi la même image et ne
diffèrent que par leur `command` : `api-server`, `scheduler`,
`dag-processor`, `celery worker`, `triggerer`.

Le même procédé sert aux variables : le worker fait
`environment: <<: *airflow-common-env` et y ajoute une variable propre.

## 4. Variables `AIRFLOW__SECTION__CLÉ`

```yaml
    AIRFLOW__CORE__DAGS_ARE_PAUSED_AT_CREATION: 'true'
    AIRFLOW__CORE__LOAD_EXAMPLES: 'true'
```

Chaque variable surcharge une option de `airflow.cfg` : section `[core]`,
clé `dags_are_paused_at_creation`. Les guillemets autour de `'true'`
forcent une chaîne de caractères, ce qu'attendent les variables
d'environnement.

## 5. Volumes : relier un dossier du poste à un dossier du conteneur

```yaml
  volumes:
    - ${AIRFLOW_PROJ_DIR:-.}/dags:/opt/airflow/dags
```

**Seule modification du fichier officiel** (section 5) : une ligne
ajoutée à cette liste commune.

```yaml
    - ${AIRFLOW_PROJ_DIR:-.}/data:/opt/airflow/data
```

Comme elle se trouve dans le bloc ancré `x-airflow-common`, les 8
services Airflow en héritent d'un coup.

La syntaxe est `chemin_poste:chemin_conteneur`. Un fichier écrit dans
`./dags` sur le poste est vu immédiatement par Airflow dans
`/opt/airflow/dags`, sans reconstruire d'image. L'inverse est vrai pour
`logs/`.

```yaml
volumes:
  postgres-db-volume:
```

À l'inverse, `postgres-db-volume` est un **volume nommé**, géré par
Docker et non lié à un dossier du projet. La base de métadonnées
d'Airflow survit à `docker compose down`, mais pas à
`docker compose down -v`.

## 6. Ordre de démarrage : `depends_on` avec conditions

```yaml
  depends_on:
    &airflow-common-depends-on
    redis:
      condition: service_healthy
    postgres:
      condition: service_healthy
  ...
  airflow-scheduler:
    depends_on:
      <<: *airflow-common-depends-on
      airflow-init:
        condition: service_completed_successfully
```

- `service_healthy` : attendre que le *healthcheck* du service réussisse,
  pas seulement que le conteneur soit lancé. PostgreSQL doit
  répondre à `pg_isready`.
- `service_completed_successfully` : attendre qu'`airflow-init` se
  **termine avec le code 0**. Le scheduler ne démarre donc jamais sur une
  base non initialisée (lien avec la question Q3).

## 7. Vérifier qu'un service est vivant : `healthcheck`

```yaml
    healthcheck:
      test: ["CMD", "curl", "--fail", "http://localhost:8080/api/v2/monitor/health"]
      interval: 30s
      retries: 5
      start_period: 30s
```

Docker exécute la commande à intervalle régulier. Un code de sortie 0
rend le conteneur `healthy`, et c'est l'état que montrera
`docker compose ps` en section 6. `start_period` laisse un délai de
démarrage pendant lequel les échecs ne comptent pas.

## 8. Le script d'`airflow-init` : un bloc bash dans du YAML

```yaml
  airflow-init:
    entrypoint: /bin/bash
    command:
      - -c
      - |
        if [[ -z "${AIRFLOW_UID}" ]]; then
          echo "WARNING!!!: AIRFLOW_UID not set!"
        ...
        mem_available=$$(($$(getconf _PHYS_PAGES) * $$(getconf PAGE_SIZE) / one_meg))
        if (( mem_available < 4000 )) ; then
```

- `entrypoint` + `command: [-c, |...]` exécute `bash -c "<script>"`. Le
  `|` garde le script tel quel, sur plusieurs lignes.
- **`$$`** : Compose interprète `$` lui-même (`${...}`). Pour transmettre
  un `$` littéral à bash, on le double. `$$(...)` devient donc `$(...)`
  dans le conteneur, c'est-à-dire une *substitution de commande* bash.
- `[[ -z "..." ]]` est vrai si la chaîne est vide. `(( a < b ))` fait une
  comparaison arithmétique.
### À quoi sert `airflow-init`, concrètement ?

Les six services Airflow ont besoin, **avant de démarrer**, de choses
qui n'existent pas encore au premier lancement. `airflow-init` les
prépare une fois pour toutes, puis s'arrête (code de sortie 0). Les
autres services attendent cette fin
(`condition: service_completed_successfully`).

| # | Action | Comment | Sans elle |
|---|---|---|---|
| 1 | **Créer le schéma de la base de métadonnées** dans PostgreSQL (tables `dag`, `dag_run`, `task_instance`, `xcom`, utilisateurs…) ou le migrer vers la version 3.3.2 | variable `_AIRFLOW_DB_MIGRATE: 'true'`, traitée par l'entrypoint de l'image (`airflow db migrate`) | Le scheduler et l'apiserver démarrent sur une base vide et plantent faute de tables |
| 2 | **Créer le compte administrateur** `airflow/airflow` | `_AIRFLOW_WWW_USER_CREATE: 'true'` + `_AIRFLOW_WWW_USER_USERNAME/PASSWORD` | Impossible de se connecter à l'interface (section 7) |
| 3 | **Corriger les propriétaires** de `logs/ dags/ plugins/ config/` | `chown -R "${AIRFLOW_UID}:0"`. Le service tourne en root (`user: "0:0"`, observé avec `docker compose config`), seul utilisateur autorisé à changer un propriétaire | Erreurs `Permission denied` sur `logs/` : le DAG processor ne peut plus écrire, et les DAG n'apparaissent pas dans l'interface |
| 4 | **Générer `config/airflow.cfg`** s'il manque | `airflow config list` | Pas de fichier de configuration à consulter ou à modifier |
| 5 | **Avertir** si `AIRFLOW_UID` est absent ou si les ressources semblent insuffisantes | tests `[[ -z ... ]]` et `(( ... < 4000 ))` | Échecs difficiles à diagnostiquer plus tard |

Les actions 1 et 2 ne figurent pas en clair dans le script du compose.
Elles sont déclenchées par la ligne `/entrypoint airflow version` : le
script d'entrée de l'image (`/entrypoint`, vérifié dans l'image 3.3.2)
lit `_AIRFLOW_DB_MIGRATE` et `_AIRFLOW_WWW_USER_CREATE` et appelle ses
fonctions `migrate_db` (`airflow db migrate || true`) et
`create_www_user` (`airflow users create ...`) avant d'exécuter la
commande demandée. Le `|| true` signifie qu'un échec de migration
n'arrête pas le script : il faudra donc lire les logs de l'init, et pas
seulement constater qu'il s'est terminé.

Pourquoi un service séparé plutôt que de le faire dans chaque conteneur ?
Si les six services migraient la base en même temps au démarrage, ils
se gêneraient (migrations concurrentes). Un service unique, exécuté avant
les autres, garantit un ordre clair : *initialiser, puis démarrer*. C'est
l'objet de la question Q3 (section 6), où ces actions seront observées
dans les logs réels de `docker compose up airflow-init`.

> Limite observée (voir les réponses, section 3) : `mem_available`
> mesure la mémoire **physique totale** (7767 Mo sur le poste), pas la
> mémoire **libre** (environ 2,3 Gio). L'absence d'avertissement ne
> prouve donc pas que la mémoire suffit.

## 9. Services optionnels : `profiles`

```yaml
  flower:
    profiles:
      - flower
```

Un service doté d'un `profiles` ne démarre qu'à la demande
(`docker compose --profile flower up`). Ici, `flower` (supervision de
Celery) et `airflow-cli` (profil `debug`) restent arrêtés, ce qui
économise de la mémoire.
