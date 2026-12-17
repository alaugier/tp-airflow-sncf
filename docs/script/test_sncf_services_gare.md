# `tests/test_sncf_services_gare.py` expliqué

Fichier : [tests/test_sncf_services_gare.py](../../tests/test_sncf_services_gare.py).
Tests de non-régression des choix de la section 13 : si quelqu'un change
la planification, les relances ou les chemins sans le vouloir, la CI
échoue.

## 1. Une *fixture* partagée

```python
@pytest.fixture(scope="module")
def dag() -> Any:
    ...
    return dagbag.dags["sncf_services_gare"]
```

Une **fixture** pytest prépare un objet pour les tests. Un test qui
déclare un paramètre `dag` la reçoit automatiquement : pytest fait le lien
par le nom. `scope="module"` construit le DAG **une seule fois** pour tous
les tests du fichier, au lieu d'une fois par test.

## 2. Comparer un instant, pas une écriture

```python
assert dag.start_date == pendulum.datetime(2026, 1, 1, tz="Europe/Paris")
assert dag.start_date.utcoffset() == timedelta(0)
assert dag.timezone.name == "Europe/Paris"
```

La première version comparait le texte de la date et a échoué. Airflow
stocke `2025-12-31T23:00:00+00:00` (UTC), alors que le DAG écrit minuit à
Paris. Les deux désignent **le même instant** : `==` entre deux dates avec
fuseau compare les instants. Les deux lignes suivantes vérifient où
chaque information est rangée : la date en UTC, le fuseau dans
`dag.timezone`.

## 3. Charger un fichier comme un module

```python
spec = importlib.util.spec_from_file_location("dag_sncf", DAGS_DIR / "sncf_services_gare.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
```

Le dossier `dags/` n'est pas un paquet Python : on ne peut pas écrire
`import sncf_services_gare`. Ces trois lignes chargent le fichier par son
chemin et donnent accès à ses constantes (`module.DB_FILE`).

## 4. Lire le code sans l'exécuter : `ast`

Le test complet :

```python
arbre = ast.parse((DAGS_DIR / "sncf_services_gare.py").read_text(encoding="utf-8"))
modules = set()
for noeud in arbre.body:
    if isinstance(noeud, ast.Import):
        modules |= {alias.name.split(".")[0] for alias in noeud.names}
    elif isinstance(noeud, ast.ImportFrom) and noeud.module:
        modules.add(noeud.module.split(".")[0])
assert not modules & {"pandas", "requests"}
```

**L'arbre syntaxique.** `ast.parse` lit le texte du fichier et le
découpe en **nœuds**, un par instruction, sans rien exécuter. `arbre.body`
est la liste des instructions de **premier niveau**. Un `import` écrit
dans une fonction de tâche est rangé à l'intérieur du nœud de la
fonction, donc absent de cette liste : c'est exactement ce que le test
veut distinguer.

**Deux formes d'import, deux types de nœuds.**

| Ligne du DAG | Type de nœud | Où est le nom du module |
|---|---|---|
| `import pendulum` | `ast.Import` | `noeud.names`, une liste d'alias : `[alias(name="pendulum")]` |
| `import os.path, json` | `ast.Import` | deux alias : `os.path` et `json` |
| `from airflow.sdk import dag` | `ast.ImportFrom` | `noeud.module` vaut `"airflow.sdk"` |

`isinstance(noeud, ast.Import)` teste le type du nœud. Les autres
instructions (affectations, `def`, docstrings) ne sont ni l'un ni
l'autre et sont ignorées.

**`.split(".")[0]`** garde le paquet de tête : `"airflow.sdk"` devient
`["airflow", "sdk"]`, puis `"airflow"`. Ainsi `import pandas.io` serait
aussi détecté comme `pandas`.

**`and noeud.module`** : dans `from . import x` (import relatif),
`noeud.module` vaut `None`. Le test l'écarte avant d'appeler `.split`, qui
échouerait sur `None`.

**L'opérateur `|=` sur un ensemble.** `modules` est un **ensemble**
(`set`) : une collection sans doublons ni ordre. Sur les ensembles, `|`
calcule la **réunion** : `{"a"} | {"b", "c"}` donne `{"a", "b", "c"}`.
`modules |= autre` est l'écriture courte de `modules = modules | autre` :
on ajoute à `modules` tous les éléments de `autre`. C'est l'équivalent,
pour plusieurs éléments à la fois, de `modules.add(x)` utilisé dans la
branche `elif`, qui n'ajoute qu'un élément. Le même signe `|=` existe
pour les entiers (« ou » bit à bit) et les dictionnaires (fusion) : son
sens dépend du type à gauche.

**L'ensemble en compréhension.**
`{alias.name.split(".")[0] for alias in noeud.names}` construit un
ensemble en parcourant les alias, comme une liste en compréhension mais
avec des accolades. Pour `import os.path, json`, il vaut `{"os", "json"}`.

**L'assertion finale.** `&` calcule l'**intersection** de deux ensembles,
c'est-à-dire leurs éléments communs. `modules & {"pandas", "requests"}`
est vide si aucun des deux n'est importé en tête. Un ensemble vide est
« faux » en Python, donc `not ...` est vrai et le test passe. Sur le DAG
actuel, `modules` vaut `{"datetime", "pathlib", "pendulum", "airflow"}`.

## 5. Tester une tâche sans réseau : `unittest.mock`

```python
reponse = MagicMock()
reponse.json.return_value = payload
reponse.raise_for_status.side_effect = requests.HTTPError("404 Client Error")

with patch("requests.get", return_value=reponse):
    dag.get_task("check_api").python_callable()
```

### 5.1 La fausse réponse : `MagicMock`

`MagicMock()` crée un objet **factice** qui accepte n'importe quel
attribut et n'importe quel appel. On ne règle que ce dont la tâche a
besoin :

- `reponse.json.return_value = payload` : `reponse.json()` renverra
  `payload` ;
- `reponse.raise_for_status.side_effect = requests.HTTPError(...)` :
  `reponse.raise_for_status()` **lèvera** cette exception. Sans réglage,
  la méthode ne fait rien, comme pour un vrai 200.

### 5.2 Remplacer une fonction le temps d'un bloc : `patch`

`patch("requests.get", return_value=reponse)` fait trois choses :

1. **à l'entrée du `with`**, il garde de côté la vraie fonction
   `requests.get`, puis la remplace, **dans le module `requests`**, par
   un `MagicMock` qui renvoie `reponse` à chaque appel ;
2. **pendant le bloc**, tout code qui appelle `requests.get(...)`, y
   compris la tâche, reçoit la fausse réponse : aucun appel réseau ;
3. **à la sortie du bloc**, même si une exception a été levée, il remet
   la vraie fonction.

Vérifié dans un interpréteur :

```python
>>> orig = requests.get
>>> with patch("requests.get", return_value="FAUX") as m:
...     print(requests.get is m, requests.get("https://x", params={"limit": 1}))
...     print(m.call_count, m.call_args_list)
True FAUX
1 [call('https://x', params={'limit': 1})]
>>> requests.get is orig
True
```

C'est l'équivalent, en plus sûr, de :

```python
vraie = requests.get
requests.get = MagicMock(return_value=reponse)
try:
    ...                    # le test
finally:
    requests.get = vraie   # toujours remis, même en cas d'erreur
```

**Pourquoi la cible est `"requests.get"`** : `patch` remplace un nom
**là où il est cherché au moment de l'appel**. La tâche fait
`import requests` puis `requests.get(...)` : elle va chercher l'attribut
`get` **dans l'objet module `requests`**, au moment de l'appel. Ce module
est unique dans le processus (`sys.modules`), c'est donc lui qu'on
modifie. Si le DAG avait écrit `from requests import get` en tête de
fichier, le nom `get` serait copié dans le module du DAG, et il faudrait
patcher ce nom-là.

Les trois façons de régler le faux utilisées dans le fichier :

| Argument | Effet à chaque appel | Utilisé pour |
|---|---|---|
| `return_value=reponse` | renvoie toujours `reponse` | `check_api` (un seul appel) |
| `side_effect=[r1, r2]` (liste) | renvoie `r1`, puis `r2`, puis erreur | page 1 correcte, page 2 en erreur 503 |
| `side_effect=fonction` | appelle `fonction` avec les mêmes arguments et renvoie son résultat | la fausse API paginée (section 6) |

`with patch(...) as faux_get` donne accès au faux, qui **enregistre ses
appels** : `faux_get.call_count` (nombre d'appels),
`faux_get.call_args_list` (arguments de chacun ; `appel.kwargs["params"]`
lit les arguments nommés).

### 5.3 Appeler la tâche hors d'Airflow : `dag.get_task("check_api").python_callable()`

L'expression se lit de gauche à droite, chaque étape renvoie un objet :

| Morceau | Ce qu'il renvoie (vérifié) |
|---|---|
| `dag` | l'objet `DAG` chargé par la *fixture* (`airflow.sdk.definitions.dag.DAG`) |
| `.get_task("check_api")` | la **tâche** de ce `task_id` : un opérateur `_PythonDecoratedOperator`, créé par `@task` |
| `.python_callable` | la **fonction Python** d'origine, écrite sous `@task` : `sncf_services_gare.<locals>.check_api` |
| `()` | l'appelle, comme n'importe quelle fonction |

`@task` enveloppe la fonction dans un opérateur, mais garde la fonction
d'origine dans l'attribut `python_callable`. L'appeler directement teste
**la logique de la tâche** dans le processus de pytest : pas
d'ordonnanceur, pas de worker, pas d'XCom, pas de relance. C'est
voulu : un test unitaire vérifie le code de la tâche ; le comportement
d'Airflow autour (XCom, relances) est vérifié par les vrais runs.

À l'inverse, appeler `check_api()` dans le DAG **ne l'exécute pas** : cela
déclare la tâche (section 10). D'où le détour par `python_callable`.

### 5.4 `pytest.raises` et `parametrize`

- `pytest.raises(ValueError, match="aucun enregistrement")` fait réussir
  le test **seulement si** l'exception est levée, avec ce texte dans son
  message.
- `@pytest.mark.parametrize` lance le même test avec plusieurs jeux de
  données : 2 réponses valides, 3 réponses vides ou incohérentes (détail
  ci-dessous).
- Un `with` peut ouvrir **plusieurs gestionnaires de contexte** à la
  fois (détaillé ci-dessous).

#### `parametrize` en détail

```python
@pytest.mark.parametrize(
    ("payload", "attendu"),
    [
        ({"total_count": 252, "results": [{"trigramme": "NMS"}]}, 252),
        ({"total_count": 1, "results": [{"trigramme": "ANG"}]}, 1),
    ],
)
def test_check_api_renvoie_le_total(dag, payload, attendu): ...
```

Oui : le couple de noms `("payload", "attendu")` **parcourt** la liste
des tuples. pytest lance le test **une fois par tuple**, en affectant le
1ᵉʳ élément à `payload` et le 2ᵉ à `attendu`, comme un dépaquetage
`payload, attendu = tuple` :

| Lancement | `payload` | `attendu` |
|---|---|---|
| 1 | `{"total_count": 252, "results": [{"trigramme": "NMS"}]}` | `252` |
| 2 | `{"total_count": 1, "results": [{"trigramme": "ANG"}]}` | `1` |

Les noms doivent être ceux des **paramètres de la fonction de test** :
c'est ainsi que pytest sait où mettre chaque valeur. Les autres
paramètres (`dag`) restent fournis par les *fixtures*. Chaque lancement
est un test à part entière, avec son identifiant entre crochets
(`payload0` : premier `payload` ; `252` : la valeur d'`attendu`) ; c'est
pourquoi pytest compte 21 tests pour 16 fonctions de test :

```text
$ pytest -v -k renvoie_le_total
tests/test_sncf_services_gare.py::test_check_api_renvoie_le_total[payload0-252] PASSED [ 50%]
tests/test_sncf_services_gare.py::test_check_api_renvoie_le_total[payload1-1] PASSED [100%]
```

Avec **un seul** paramètre (`"payload"`, sans tuple de noms), la liste
contient directement les valeurs, comme dans
`test_check_api_echoue_sans_resultat`.

### 5.5 Un `with` à plusieurs contextes

```python
with (
    patch("requests.get", return_value=_reponse_api({}, statut=404)),
    pytest.raises(requests.HTTPError),
):
    dag.get_task("check_api").python_callable()
```

Les parenthèses ne contiennent pas des « commandes à lancer » : elles
contiennent une **liste de gestionnaires de contexte**, séparés par des
virgules (écriture permise depuis Python 3.10, la virgule finale est
autorisée). Un gestionnaire de contexte est un objet qui sait **préparer
quelque chose à l'entrée** du bloc et **le défaire à la sortie** :

| Gestionnaire | À l'entrée | À la sortie |
|---|---|---|
| `patch(...)` | remplace `requests.get` par le faux | remet la vraie fonction |
| `pytest.raises(HTTPError)` | rien | vérifie qu'une `HTTPError` a été levée dans le bloc : l'attrape (test réussi) ; sinon, fait échouer le test |

Le **corps** du `with` (ici l'appel de la tâche) s'exécute quand **les
deux** sont actifs. Ils sont ouverts dans l'ordre écrit, et refermés dans
l'ordre **inverse**. C'est exactement l'équivalent de deux `with`
imbriqués :

```python
with patch("requests.get", return_value=_reponse_api({}, statut=404)):
    with pytest.raises(requests.HTTPError):
        dag.get_task("check_api").python_callable()
```

Déroulé : `patch` installe le faux → `pytest.raises` commence à
surveiller → la tâche appelle le faux `requests.get`, puis
`raise_for_status()` lève `HTTPError` → `pytest.raises` l'attrape et
valide → `patch` remet la vraie fonction. L'ordre compte : le faux doit
être installé **avant** l'appel, et l'exception doit être attrapée
**dans** le bloc.

Les parenthèses servent aussi à **couper la ligne** proprement : sans
elles, deux gestionnaires longs tiendraient sur une ligne trop longue
pour ruff.

## 6. Tester l'extraction paginée (section 15)

### 6.1 Une fausse API qui découpe comme la vraie

```python
def _fausse_api(donnees, apres_page_1=None):
    appels = 0

    def get(url, params, timeout):
        nonlocal appels
        debut = params["offset"]
        page = donnees[debut : debut + params["limit"]]
        appels += 1
        if appels == 1 and apres_page_1 is not None:
            apres_page_1(donnees)
        return _reponse_api({"total_count": len(donnees), "results": page})

    return get
```

- `_fausse_api` **fabrique** une fonction `get` et la renvoie ; elle est
  passée en `side_effect` : chaque `requests.get(...)` de la tâche
  appelle ce `get` avec les mêmes arguments.
- `donnees[debut : debut + limit]` : une **tranche** de liste, exactement
  ce que fait l'API avec `offset` et `limit`. Une tranche au-delà de la
  fin donne une liste vide, comme l'API.
- `nonlocal appels` : `get` **réaffecte** `appels` (`appels += 1`), une
  variable de la fonction englobante. Sans `nonlocal`, Python créerait
  une nouvelle variable locale et lèverait une erreur. (Modifier une
  liste, comme `donnees.insert`, ne demande pas `nonlocal` : on ne
  réaffecte pas le nom.)
- `apres_page_1` : une fonction appelée après le premier appel, pour
  **modifier les données côté serveur** entre deux pages (Q15).

### 6.2 Écrire ailleurs que dans `/opt/airflow` : `monkeypatch` et `tmp_path`

```python
@pytest.fixture
def extraire(dag, tmp_path, monkeypatch):
    fonction = dag.get_task("extract_services").python_callable
    monkeypatch.setitem(fonction.__globals__, "DATA_DIR", tmp_path)
    monkeypatch.setitem(fonction.__globals__, "RAW_FILE", tmp_path / "brut.json")
    return fonction
```

- `tmp_path` : *fixture* de pytest, un dossier temporaire **neuf pour
  chaque test**.
- La tâche lit `RAW_FILE` et `DATA_DIR` dans les **globales de son
  module** : `fonction.__globals__` est ce dictionnaire. On y remplace les
  deux constantes, sinon le test écrirait dans `/opt/airflow/data`, qui
  n'existe pas hors du conteneur.
- `monkeypatch.setitem` remet les anciennes valeurs **à la fin du test**,
  comme `patch` à la sortie du `with`.
- Une *fixture* peut dépendre d'autres *fixtures* (`dag`, `tmp_path`,
  `monkeypatch`) : pytest les fournit par leur nom.

### 6.3 Ce que vérifient les tests

| Test | Données de la fausse API | Attendu |
|---|---|---|
| `test_extract_services_lit_toutes_les_pages` | 252, 140, 200 lignes | 3, 2, 3 appels ; offsets 0, 100, 200 ; tri `gare, serviceattente` ; fichier identique aux données ; pas de `.tmp` restant |
| `test_extract_services_signale_le_plafond` | 350 lignes | message « Plafond de 3 pages atteint » dans les logs (`caplog`, *fixture* qui capture les logs) |
| `test_extract_services_n_ecrit_rien_si_une_page_echoue` | page 1 correcte, page 2 en 503 | `HTTPError`, dossier vide |
| `test_insertion_entre_deux_pages_duplique_une_ligne` | une ligne insérée en tête après la page 1 | 253 lignes lues, 252 clés distinctes, la nouvelle absente (Q15) ; suite du scénario jusqu'au contrôle qualité à la section 8 |

`[0, 100, 200][:appels_attendus]` coupe la liste attendue au nombre
d'appels du cas : `[0, 100]` pour 2 appels.

## 7. Tester la transformation (section 16)

Même principe que pour l'extraction, sans aucun faux : la tâche ne fait
pas d'appel réseau, elle lit un fichier. Le test **fabrique ce fichier**.

```python
def _ecrire_brut(dossier, enregistrements):
    chemin = dossier / "brut.json"
    chemin.write_text(json.dumps(enregistrements, ensure_ascii=False), encoding="utf-8")
    return str(chemin)

def test_transform_services_supprime_les_doublons_de_la_cle(transformer, tmp_path):
    brut = _ecrire_brut(tmp_path, [
        {"serviceattente": "Piano", "gare": "Ablon", "trigramme": "abl"},
        {"serviceattente": "Piano ", "gare": "Ablon", "trigramme": "ABL  "},
        {"serviceattente": "Baby-foot", "gare": "Ablon", "trigramme": "ABL"},
    ])
    df = pd.read_parquet(transformer(brut))
    assert len(df) == 2
```

- `_ecrire_brut` joue le rôle d'`extract_services` : il écrit un JSON au
  même format et renvoie son chemin, **comme l'XCom le transmettrait**.
- `transformer` est une *fixture* sur le modèle d'`extraire` : la
  fonction de la tâche, avec `CLEAN_FILE` redirigé vers `tmp_path`.
- `transformer(brut)` : on passe le chemin **à la main**, là où Airflow
  le lirait dans l'XCom.
- Les données sont **volontairement sales** (espaces, minuscules,
  doublon caché, colonne en trop) : les vraies données étant propres
  (mesuré), seul un jeu fabriqué exerce le nettoyage.

| Test | Données fabriquées | Attendu |
|---|---|---|
| `…_nettoie_renomme_et_date` | espaces, minuscules, une colonne `autre` en trop | 4 colonnes dans l'ordre, valeurs nettoyées, `ABL`, date du jour à Paris, pas de `.tmp` |
| `…_supprime_les_doublons_de_la_cle` | « abl » et « ABL  » pour le même service, plus un autre service | 2 lignes : le doublon caché est retiré, l'autre service gardé |
| `…_garde_les_codes_en_texte` | codes « 001 », « 002 » | `["001", "002"]`, zéros conservés (`dtype=False`) |
| `…_echoue_si_une_colonne_manque` | champ `service` au lieu de `serviceattente` | `KeyError` qui nomme `serviceattente` |

## 8. Tester le contrôle qualité (section 17)

```python
def _ligne(service="Piano", gare="Ablon", code="ABL"):
    return {"service_type": service, "station": gare, "station_code": code, "snapshot_date": "2026-12-16"}

@pytest.mark.parametrize(
    ("lignes", "controle"),
    [
        ([], "dataset_not_empty"),
        ([_ligne(gare=None)], "station_not_null"),
        ([_ligne(code="AB1")], "station_code_format"),
        ([_ligne(), _ligne(gare="Ablon bis")], "business_key_unique"),
        ...
    ],
)
def test_check_quality_echoue_et_nomme_le_controle(dag, tmp_path, lignes, controle):
    chemin = _ecrire_propre(tmp_path, lignes)
    with pytest.raises(ValueError, match=controle):
        dag.get_task("check_quality").python_callable(chemin)
```

- `_ligne` fabrique une ligne **conforme par défaut** ; chaque cas ne
  change **qu'un** argument (`gare=None`, `code="AB1"`) : le test montre
  exactement quelle donnée fait échouer quel contrôle.
- `_ecrire_propre` écrit un Parquet aux colonnes de la table nettoyée,
  comme le ferait `transform_services`. Avec `lignes=[]`, le fichier a
  les colonnes mais aucune ligne : le cas du jeu vide.
- `match=controle` : le test vérifie que **le bon** contrôle est nommé,
  pas seulement qu'une erreur est levée.
- Pas de *fixture* de redirection ici : la tâche n'écrit rien, elle lit
  le chemin qu'on lui donne.

| Test | Attendu |
|---|---|
| `…_laisse_passer_des_donnees_conformes` | renvoie le chemin reçu |
| `…_echoue_et_nomme_le_controle` (8 cas) | `ValueError` qui nomme le contrôle fautif ; les codes `AB1` (chiffre), `abl` (minuscules), `ABLX` (4 lettres) et nul échouent tous au format |
| `…_liste_tous_les_controles_en_echec` | une ligne qui viole deux règles : les **deux** noms dans le message. `pytest.raises(...) as erreur` garde l'exception ; `erreur.value` est l'objet exception |
| `test_insertion_entre_pages_passe_les_controles` | enchaîne **trois tâches** (`transformer(extraire())`) sur le scénario de Q15 : 252 lignes, contrôles au vert, la ligne insérée absente : la limite des contrôles |

`_trigramme(rang)` fabrique des codes de 3 lettres (`AAA`, `AAB`…) :
`rang // 26**k % 26` donne le chiffre de rang `k` en base 26, et
`chr(65 + …)` la lettre correspondante (`chr(65)` = `A`). Les premiers
faux codes (`G00`, `G01`…) contenaient des chiffres : le contrôle de
format les a refusés, à juste titre, quand le scénario complet a été
testé.

## 9. Deux détails des fabriques

### Pourquoi `lambda d: d.insert(0, nouvelle)` ?

```python
side_effect=_fausse_api(donnees, apres_page_1=lambda d: d.insert(0, nouvelle))
```

- `lambda d: …` est une **fonction sans nom**, écrite sur une ligne :
  elle reçoit `d` et exécute `d.insert(0, nouvelle)`. C'est l'équivalent
  de `def apres(d): d.insert(0, nouvelle)`. La fausse API l'appelle
  **une fois**, juste après avoir servi la page 1, avec sa liste
  `donnees` : `apres_page_1(donnees)`.
- `liste.insert(i, x)` place `x` **avant** l'élément d'indice `i` ;
  `insert(0, …)` le met **en tête**. La liste est modifiée **sur place**
  (c'est le même objet que la fausse API découpe ensuite) : les pages 2
  et 3 voient la ligne ajoutée.
- **Pourquoi la tête** : `donnees` représente la liste **triée** côté
  serveur. La nouvelle ligne, « Abbeville », se range avant « Gare 000 »
  dans l'ordre `gare, serviceattente` : rang 0 est sa vraie place. Et
  c'est le cas qui montre le problème. Simulation exécutée, insertion
  après la page 1 à différents rangs :

| Rang d'insertion | Lignes lues | Distinctes | Nouvelle lue ? |
|---|---|---|---|
| 0, 50 ou 99 (zone **déjà lue**) | 253 | 252 | non : un doublon **et** un oubli |
| 100, 150 ou 251 (zone pas encore lue) | 253 | 253 | oui : aucun dégât |

Le problème n'apparaît que si la ligne arrive **dans une page déjà
lue** : tout ce qui suit glisse d'un rang, la dernière ligne de la page 1
est relue. Le rang 0 est le cas le plus simple de cette zone.

### Pourquoi `for k in (2, 1, 0)` dans `_trigramme` ?

```python
return "".join(chr(65 + rang // 26**k % 26) for k in (2, 1, 0))
```

On écrit `rang` **en base 26 sur 3 chiffres**, chaque chiffre devenant
une lettre (0 → A … 25 → Z), comme on écrit un nombre en base 10 avec
centaines, dizaines, unités.

| `k` | `26**k` | Chiffre obtenu par `rang // 26**k % 26` |
|---|---|---|
| 2 | 676 | le « chiffre des 676 » (le plus à gauche) |
| 1 | 26 | le « chiffre des 26 » |
| 0 | 1 | le « chiffre des unités » (le plus à droite) |

`//` est la division entière, `% 26` garde le reste : il isole un
chiffre. L'ordre `(2, 1, 0)` écrit les lettres **du poids fort au poids
faible**, de gauche à droite, comme un nombre ordinaire. Vérifié :

| `rang` | `(2, 1, 0)` | `(0, 1, 2)` (ordre inverse) |
|---|---|---|
| 0 | AAA | AAA |
| 1 | AAB | BAA |
| 27 | ABB | BBA |
| 351 | ANN | NNA |
| 17 575 | ZZZ | ZZZ |

Avec l'ordre inverse, les codes resteraient distincts, mais ne
suivraient plus l'ordre des rangs : `(2, 1, 0)` garde les codes dans
l'ordre alphabétique, comme les gares fabriquées (`Gare 000`,
`Gare 001`…). 26³ = 17 576 codes possibles ; les tests en fabriquent au
plus 350, et `ZZZ` (rang 17 575) reste libre pour la ligne insérée.

## 10. Tester le chargement (section 18)

- *Fixture* `charger` : la fonction de `load_sqlite`, avec `DB_FILE`
  redirigé vers `tmp_path / "base.db"` ; chaque test a sa propre base.
- `_lire_tables` relit les trois tables avec `pd.read_sql_query` et les
  **trie** (`sort_values` sur toutes les colonnes) : SQLite ne garantit
  aucun ordre sans `ORDER BY`, il faut un ordre fixe pour comparer.
- `table.equals(autre)` : vrai si deux tableaux ont les mêmes valeurs,
  colonnes et types.

| Test | Données | Attendu |
|---|---|---|
| `…_charge_trois_tables_a_leur_grain` | Ablon : Piano et Baby-foot ; Nantes : Piano | 3 faits ; Ablon 2 services, Nantes 1 ; Piano dans 2 gares ; les deux agrégats totalisent 3 |
| `…_rejoue_sans_doublon` | le même fichier chargé deux fois | tables identiques, 2 faits et non 4 (Q19) |
| `…_remplace_l_etat_precedent` | Ablon et Nantes, puis Ablon seule | Nantes a disparu des deux tables : le remplacement suit la source |
| `…_echec_en_cours_laisse_l_ancienne_base` | un premier chargement réussi, puis un second où `DataFrame.to_sql` échoue sur la 3e table | les trois tables sont celles d'avant, aucun `.tmp` ne reste. Échoue sur l'ancien code (vérifié) |

`to_sql_en_panne(self, name, *args, **kwargs)` remplace la **méthode**
`DataFrame.to_sql` : comme c'est une méthode, le premier argument
`self` est le DataFrame ; `name` est le nom de la table. Elle lève une
erreur pour `agg_services_par_type` et appelle la vraie méthode pour les
autres.

`par_gare.loc["ABL", "service_count"]` : après `set_index("station_code")`,
`.loc[ligne, colonne]` lit une case par son étiquette.

## 11. Tester la validation métier (section 19)

La tâche ne renvoie rien et n'écrit rien : comment vérifier ce qu'elle a
lu ? La *fixture* `valider` **espionne** `pandas.read_sql_query` : elle la
remplace par une fonction `espion` qui appelle la vraie, garde le
résultat dans la liste `lus`, puis le renvoie. La tâche fonctionne comme
d'habitude, et le test relit `lus` ensuite.

```python
original = pd.read_sql_query

def espion(*args, **kwargs):
    resultat = original(*args, **kwargs)   # la vraie fonction
    lus.append(resultat)                    # on garde une trace
    return resultat

monkeypatch.setattr(pd, "read_sql_query", espion)
```

- `*args, **kwargs` : reçoit tous les arguments, quels qu'ils soient, et
  les transmet tels quels à la vraie fonction.
- `monkeypatch.setattr(pd, "read_sql_query", espion)` : remplace
  l'attribut du module pandas le temps du test. La tâche fait
  `import pandas as pd` à l'intérieur, elle récupère donc le module
  modifié. Le remplacement est annulé à la fin du test.
- `(resultat,) = lus` : vérifie au passage qu'il y a eu **exactement**
  une requête.

### Le lien entre `espion` et `validate_business_result`

Le test n'appelle jamais `espion` lui-même, et la tâche ne connaît pas
`espion`. Le lien passe par le **module pandas**, un objet unique partagé
par tout le programme :

```text
test                         module pandas (sys.modules)        tâche
 │ monkeypatch.setattr ───────► read_sql_query = espion
 │ fonction(chemin) ──────────────────────────────────────────► import pandas as pd
 │                                                               (même objet, déjà modifié)
 │                              espion ◄──────────────────────── pd.read_sql_query(…)
 │                              │ original(…) : vraie requête
 │                              │ lus.append(résultat)
 │                              └─ renvoie le résultat ────────► result = …
 │ lus[0] ◄── lecture du résultat gardé
```

1. `import pandas as pd` ne recharge pas pandas : Python renvoie le
   module déjà chargé (rangé dans `sys.modules`), celui que la fixture a
   modifié.
2. `pd.read_sql_query` est cherché **au moment de l'appel** : la tâche
   trouve `espion`.
3. `espion` reçoit les arguments de la tâche (`*args, **kwargs`) et les
   transmet tels quels à la vraie fonction, gardée dans `original`.

Démonstration exécutée (17/12) : `espion` reçoit `2 positionnels,
['params']` (la requête et la connexion, puis `params=` par mot-clé).

`_base_de_gares(charger, dossier, nombre)` construit une vraie base avec
`load_sqlite` : la gare de rang `i` propose `1 + i // 3` types de service
(4 au plus). Sur 12 gares, les diversités sont 1, 1, 1, 2, 2, 2, 3, 3, 3,
4, 4, 4.

| Test | Données | Attendu |
|---|---|---|
| `…_garde_les_dix_gares_les_plus_diverses` | 12 gares | 10 lignes, diversités décroissantes, les trois premières à 4 |
| `…_accepte_moins_de_dix_gares` | 3 gares | 3 lignes, pas d'échec : 10 est un maximum |
| `…_echoue_au_dela_de_dix_lignes` | `read_sql_query` remplacée par une fonction qui renvoie 11 lignes | `ValueError` « 11 lignes » |
| `…_departage_les_egalites_par_le_nom` | 11 gares de même diversité, insérées dans l'ordre alphabétique **inverse** (`reversed`) | les 10 premières par ordre alphabétique. Sans `station` dans le `ORDER BY`, SQLite renverrait l'ordre physique : le test échoue sur l'ancien code (vérifié) |

### Le test des égalités, ligne par ligne

Le test fabrique une situation où plusieurs gares sont à égalité pour la
dernière place. Le tri par diversité ne suffit plus, et seul le nom
permet de choisir.

1. **Pas de `charger`** : on crée la table `agg_services_par_gare` à la
   main avec `sqlite3`. Les valeurs sont ainsi fixées exactement, sans
   passer par la transformation.
2. `noms = [f"Gare {_trigramme(rang)}" for rang in range(11)]` donne
   `Gare AAA`, `Gare AAB`, …, `Gare AAK` : 11 noms, déjà dans l'ordre
   alphabétique.
3. `executemany("INSERT … VALUES (?, ?, 2, 2)", …)` exécute l'`INSERT`
   une fois par tuple de la liste. Les deux `?` reçoivent le nom et son
   code (`nom[-3:]`, les 3 derniers caractères). Les deux colonnes
   numériques valent 2 partout : **les 11 gares sont à égalité** sur les
   deux critères de tri.
4. `reversed(noms)` insère `Gare AAK` en premier et `Gare AAA` en
   dernier. Sans autre consigne, SQLite rend les lignes à égalité dans
   l'ordre où il les a rangées. Commencer par `AAK` garantit que cet
   ordre-là ne coïncide pas par hasard avec l'ordre alphabétique.
5. `conn.commit()` enregistre les lignes, puis `closing` ferme la
   connexion. La tâche ouvre ensuite sa propre connexion et doit voir
   les données.
6. `fonction(str(base))` appelle la tâche. L'espion range le tableau lu
   dans `lus`.
7. `assert lus[0]["station"].tolist() == noms[:10]` vérifie qu'on a gardé
   `AAA` à `AAJ`, dans cet ordre, et écarté `AAK`.

Rejoué sur la même table (17/12), avec et sans le nom dans le tri :

```text
sans station : AAK, AAJ, AAI, AAH, AAG, AAF, AAE, AAD, AAC, AAB   ← AAA perdue
avec station : AAA, AAB, AAC, AAD, AAE, AAF, AAG, AAH, AAI, AAJ   ← attendu
```

Sur les vraies données, la même situation existe (mesuré le 17/12) :
2 gares ont 4 types et 6 en ont 3, ce qui remplit les places 1 à 8.
Ensuite, 32 gares à 2 types se disputent les places 9 et 10. Sans le nom, la liste dépendrait de
l'ordre d'insertion, donc de l'ordre des pages de l'API.

### `with pytest.raises(ValueError, match="11 lignes"):`

```python
with pytest.raises(ValueError, match="11 lignes"):
    fonction(":memory:")
```

`pytest.raises` est un **gestionnaire de contexte** : le `with` surveille
le code de son bloc. Il vérifie qu'une exception est levée dans ce bloc,
et que c'est la bonne.

| Ce qui se passe dans le bloc | Résultat (mesuré le 17/12) |
|---|---|
| `ValueError` dont le message contient « 11 lignes » | l'exception est **attrapée**, le test continue et réussit |
| `ValueError` avec un autre message (« 12 lignes… ») | échec : `Regex pattern did not match` |
| aucune exception | échec : `DID NOT RAISE ValueError` |
| une autre exception (`KeyError`…) | elle n'est pas attrapée et fait échouer le test |

- `ValueError` est le type attendu. Ses sous-classes sont acceptées
  aussi.
- `match=` est une **expression régulière** cherchée n'importe où dans
  le message (`re.search`) : « 11 lignes » trouve « 11 lignes au lieu de
  10 au plus ». Les caractères spéciaux (`.`, `(`, `[`…) doivent être
  échappés.
- `as erreur` (non utilisé ici) garde l'exception pour d'autres
  vérifications (`erreur.value`, voir section 8).

Pourquoi `":memory:"` ? La tâche commence par ouvrir la base. On lui
donne une base SQLite **en mémoire** : elle s'ouvre sans erreur et ne
crée aucun fichier. Comme `read_sql_query` est remplacée par
`lambda *args, **kwargs: onze`, rien n'est vraiment lu : la fausse
fonction ignore ses arguments et renvoie toujours le tableau de 11
lignes. Le test vérifie ainsi la ligne de garde
`if len(result) > TOP_N: raise ValueError(...)`, qu'une vraie requête
avec `LIMIT 10` ne pourrait jamais déclencher.

## 12. Tester les dépendances (section 20)

```python
@pytest.mark.parametrize(
    ("tache", "amont"),
    [("check_api", set()), ("extract_services", {"check_api"}), ...],
)
def test_dependances_en_chaine(dag, tache, amont):
    assert dag.get_task(tache).upstream_task_ids == amont
```

- Six cas, un par tâche : pytest appelle la fonction une fois par tuple,
  avec `tache` et `amont` pris dans le tuple.
- `upstream_task_ids` est l'ensemble (`set`) des identifiants des tâches
  amont. Comparer à un ensemble ignore l'ordre ; `set()` est l'ensemble
  vide (`{}` serait un dictionnaire vide).
- Supprimer `total_count >> raw_path` fait échouer le cas
  `extract_services` : la seule dépendance déclarée à la main est
  protégée contre un oubli.

## 13. Tester le planning (section 23)

| Test | Ce qu'il vérifie |
|---|---|
| `test_planification_quotidienne_sans_rattrapage` | `schedule == "0 7 * * *"`, `catchup` à `False`, `start_date` en heure de Paris |
| `test_planning_declenche_a_7h_paris_sans_intervalle` | Airflow en fait un `CronTriggerTimetable`, en fuseau Europe/Paris, avec un intervalle nul |
| `test_prochain_run_a_7h_heure_de_paris` (paramétré : hiver, été) | Calcule le prochain run comme le scheduler : le lendemain à 07:00 à Paris, soit 06:00 UTC l'hiver et 05:00 UTC l'été, et un intervalle vide |

Le DAG chargé par `DagBag` fournit le planning « SDK », qui le décrit
sans le calculer. Le test construit donc la classe du cœur avec les
mêmes paramètres :

```python
tt = dag.timetable
coeur = CronTriggerTimetable(tt.expression, timezone=str(tt.timezone), interval=tt.interval)
info = coeur.next_dagrun_info(last_automated_data_interval=None, restriction=...)
```

`info` peut valoir `None` (aucun run à venir), et `info.data_interval`
aussi : les deux `assert ... is not None` le vérifient. mypy l'exige,
car sans eux, `info.data_interval.start` serait une erreur de typage.
