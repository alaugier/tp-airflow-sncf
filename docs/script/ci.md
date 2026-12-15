# `.github/workflows/ci.yml` expliqué bloc par bloc

[← Guide du code](../guide_du_code.md) · Fichier source : [.github/workflows/ci.yml](../../.github/workflows/ci.yml)

**Rôle** : à chaque pull request et à chaque push sur `dev` ou `main`,
GitHub Actions démarre une machine virtuelle, installe Airflow et vérifie
le code. La protection de branche bloque la fusion d'une PR tant que ce
job n'a pas réussi. Seul un administrateur peut la contourner
explicitement (`enforce_admins` désactivé, pour permettre le réalignement
de `dev` après une release).

Le fichier est écrit en **YAML** : l'indentation (des espaces, jamais
de tabulations) définit l'imbrication, `clé: valeur` déclare une
propriété et `- élément` un élément de liste.

---

## 1. Déclencheurs : `on`

```yaml
on:
  push:
    branches: [dev, main]
  pull_request:
```

Le workflow s'exécute sur un push vers `dev` ou `main`, et sur toute
pull request. Un simple push sur une branche `feat-*` sans PR ne le
déclenche pas.

## 2. Annulation des exécutions périmées : `concurrency`

```yaml
concurrency:
  group: ci-${{ github.ref }}
  cancel-in-progress: true
```

`${{ ... }}` est une **expression GitHub Actions**, évaluée avant
l'exécution. Ici, `github.ref` désigne la branche. Deux pushes rapprochés
sur la même branche forment le même groupe : le premier run est annulé
au profit du second, qui porte le code le plus récent.

## 3. Variables partagées : `env`

```yaml
env:
  AIRFLOW_VERSION: "3.3.2"
  PYTHON_VERSION: "3.13"
```

Ces valeurs sont définies une seule fois et réutilisées plus bas. Les
guillemets sont indispensables : sans eux, YAML lirait `3.13` comme un
nombre décimal, et une version `3.10` deviendrait `3.1`.

## 4. Le job et sa machine : `jobs` / `runs-on`

```yaml
jobs:
  qualite:
    name: lint, typage, import des DAG
    runs-on: ${{ vars.CI_RUNNER || 'ubuntu-latest' }}
```

- `qualite` est l'identifiant du job. `name` est le libellé affiché, et
  c'est lui que la protection de branche exige comme statut requis.
- `||` signifie « sinon » : on prend la variable de dépôt `CI_RUNNER` si
  elle existe, sinon `ubuntu-latest`. Sur ce dépôt public, elle n'existe
  pas, donc c'est le runner hébergé par GitHub qui est utilisé.

## 5. Les étapes : `steps`

```yaml
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: ${{ env.PYTHON_VERSION }}
          cache: pip
```

Chaque `- ` est une étape, exécutée dans l'ordre. `uses:` appelle une
**action** publiée (récupérer le code, installer Python), paramétrée par
`with:`. `cache: pip` réutilise les paquets téléchargés lors des runs
précédents.

## 6. Commandes shell : `run: |`

```yaml
      - name: Installer Airflow (contraintes officielles) et les outils
        run: |
          python -m pip install --upgrade pip
          pip install "apache-airflow==${AIRFLOW_VERSION}" ... \
            --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-${AIRFLOW_VERSION}/constraints-${PYTHON_VERSION}.txt"
```

- `|` introduit un **bloc littéral** : les lignes suivantes sont
  transmises telles quelles au shell. Ce bloc évite les pièges de YAML
  avec les `:` dans une commande, un obstacle déjà rencontré sur un
  autre projet.
- `\` en fin de ligne poursuit la commande sur la ligne suivante.
- `${AIRFLOW_VERSION}` est cette fois une **variable du shell**, issue de
  `env:`, à ne pas confondre avec `${{ ... }}`, l'expression GitHub.
- `--constraint` impose les versions testées par l'équipe Airflow pour
  chaque dépendance transitive.

## 7. Une condition shell : `if ... then ... else ... fi`

```yaml
        run: |
          if [ -d dags ] && ls dags/*.py >/dev/null 2>&1; then
            mypy dags/
          else
            echo "Aucun DAG pour l'instant : mypy ignoré"
          fi
```

- `[ -d dags ]` teste l'existence du dossier. `&&` n'exécute la seconde
  commande que si la première réussit.
- `ls dags/*.py >/dev/null 2>&1` réussit seulement s'il existe au moins
  un fichier `.py`. Sa sortie est jetée : `>/dev/null` pour la sortie
  standard, `2>&1` pour les erreurs.
- Mypy refuse un dossier vide ou absent. La condition évite donc un échec
  de la CI tant qu'aucun DAG n'a été écrit.

## 8. Variables d'environnement d'une étape

```yaml
      - name: Pytest (import des DAG)
        env:
          AIRFLOW_HOME: ${{ runner.temp }}/airflow
          AIRFLOW__CORE__LOAD_EXAMPLES: "False"
        run: |
          pytest -v
```

- `AIRFLOW_HOME` : Airflow crée sa configuration et sa base dans un
  dossier temporaire du runner, pas dans le dépôt.
- `AIRFLOW__CORE__LOAD_EXAMPLES` illustre la convention d'Airflow :
  `AIRFLOW__<SECTION>__<CLÉ>` (double soulignement) surcharge l'option
  `load_examples` de la section `[core]` de `airflow.cfg`. Le
  `docker-compose.yaml` officiel utilise le même mécanisme.
