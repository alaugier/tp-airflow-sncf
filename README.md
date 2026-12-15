# TP Airflow — services d'attente en gare SNCF

TP de formation Simplon (Data Engineer) : pipeline Apache Airflow 3
quotidien (TaskFlow API) qui extrait les services d'attente en gare depuis
l'API Explore v2.1 de [SNCF Open Data](https://ressources.data.sncf.com/),
les transforme, contrôle leur qualité et alimente une base SQLite.

```
check_api → extract_services → transform_services → check_quality → load_sqlite → validate_business_result
```

## Documentation

- [Plan de développement](docs/plan_de_developpement.md) : périmètre, mode de travail, découpage
- [Guide du code](docs/guide_du_code.md) : navigation dans le code, explication de chaque fichier
- [Réponses aux questions du TP](docs/reponses_questions.md)

## Démarrage

Les instructions de démarrage (Docker Compose, image `apache/airflow:3.3.2`)
sont ajoutées à la fin de la partie 1 du TP.
