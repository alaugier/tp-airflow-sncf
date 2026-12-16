# `notebooks/01_exploration_api_sncf.ipynb` expliqué

[← Guide du code](../guide_du_code.md) · Fichier source : [notebooks/01_exploration_api_sncf.ipynb](../../notebooks/01_exploration_api_sncf.ipynb)

**Rôle** : explorer réellement l'API SNCF avant d'écrire la transformation
(section 11, Q8 et Q9). Le notebook est exécuté avec le `.venv`, et ses
sorties sont versionnées comme preuves.

## Pourquoi un notebook ?

Un notebook alterne des cellules de texte (markdown) et des cellules de
code. Chaque cellule de code garde sa **sortie** dans le fichier
`.ipynb`. L'exploration se lit donc comme un compte rendu : la question,
le code, le résultat observé, la conclusion. Un script, lui, n'afficherait
ses résultats qu'au moment où on le lance.

Pour l'exécuter, de haut en bas et en enregistrant les sorties :

```bash
.venv/bin/jupyter nbconvert --to notebook --execute --inplace notebooks/01_exploration_api_sncf.ipynb
```

Dans VS Code, il suffit d'ouvrir le fichier et de choisir le noyau
`.venv` en haut à droite.

---

## 1. Constantes construites par f-string

```python
DATASET_ID = "service-d-attente-en-gare-api"
BASE_URL = f"https://ressources.data.sncf.com/api/explore/v2.1/catalog/datasets/{DATASET_ID}"
RECORDS_URL = f"{BASE_URL}/records"
```

Chaque URL est construite à partir de la précédente. Changer de jeu de
données ne demande de modifier qu'une seule ligne.

## 2. Une expression conditionnelle sur une ligne

```python
detail = (
    r.json().get("message", "") if r.status_code != 200 else f"{len(r.json()['results'])} reçus"
)
```

`A if condition else B` vaut `A` quand la condition est vraie, sinon `B`.
C'est l'équivalent compact d'un bloc `if`/`else` qui affecte une
variable. `.get("message", "")` renvoie `""` si la clé n'existe pas, au
lieu de lever une `KeyError`.

## 3. La boucle de pagination `while True`

```python
def extraire_tout(order_by: str | None, taille: int = 100) -> list[dict]:
    """Lit toutes les pages de l'API et renvoie la liste des enregistrements."""
    enregistrements: list[dict] = []
    offset = 0
    while True:
        params: dict[str, str | int] = {"limit": taille, "offset": offset}
        if order_by:
            params["order_by"] = order_by
        r = requests.get(RECORDS_URL, params=params, timeout=TIMEOUT)
        r.raise_for_status()
        page = r.json()["results"]
        enregistrements += page
        if len(page) < taille:
            return enregistrements
        offset += taille
```

- `while True:` répète la boucle **sans condition d'arrêt dans l'en-tête**.
  On en sort par le `return`, quand une page contient moins de
  `taille` lignes : c'est la dernière.
- `offset += taille` décale la fenêtre de lecture de 100 lignes à chaque
  tour : 0, 100, 200.
- `str | None` : le paramètre accepte une chaîne **ou** `None`. Le
  paramètre `taille: int = 100` a une valeur par défaut.
- `raise_for_status()` lève une exception si l'API répond par une erreur
  (4xx ou 5xx). Sans cet appel, la boucle continuerait sur une réponse
  d'erreur.
- `enregistrements += page` ajoute les éléments de `page` à la fin de la
  liste.

Ce sera la base de la tâche `extract_services` de la section 15.

## 4. Compter avec `collections.Counter`

```python
jeux_de_cles = collections.Counter(tuple(sorted(r)) for r in records)
```

- `sorted(r)` trie les **clés** du dictionnaire `r` ; `tuple(...)` les
  fige, car une liste ne peut pas servir de clé de comptage.
- `(… for r in records)` est une **expression génératrice** : elle
  produit les valeurs une par une, sans construire de liste
  intermédiaire.
- `Counter` compte les occurrences de chaque valeur. Un seul jeu de clés
  avec 252 occurrences prouve que tous les enregistrements ont la même
  forme.

## 5. Un tableau de diagnostic par compréhension de dictionnaire

```python
"nuls ou vides": {c: int((df[c].isna() | (df[c] == "")).sum()) for c in df},
```

`{clé: valeur for c in df}` construit un dictionnaire, ici une entrée par
colonne. `df[c].isna() | (df[c] == "")` est un masque de booléens (`|` =
« ou » élément par élément), et `.sum()` compte les `True`.

## 6. Tester une dépendance fonctionnelle

```python
gares_par_trigramme = df.groupby("trigramme")["gare"].nunique()
print("trigramme -> gare vérifiée :", bool((gares_par_trigramme == 1).all()))
```

`groupby("trigramme")["gare"].nunique()` compte, pour chaque trigramme,
le nombre de gares différentes. Si ce nombre vaut 1 partout (`.all()`),
le trigramme **détermine** la gare : c'est une dépendance fonctionnelle,
vérifiée sur les données au lieu d'être supposée.

## 7. Vérifier un grain et mesurer un double compte

```python
for cles in (["trigramme", "serviceattente"], ["gare", "serviceattente"], ["trigramme"], ["serviceattente"]):
    print(f"Doublons sur {cles} : {df.duplicated(cles).sum()}")
```

La boucle `for` parcourt un tuple de listes de colonnes : chaque liste est
une **clé candidate**. `df.duplicated(cles)` renvoie une série de booléens,
vraie pour chaque ligne dont la combinaison de valeurs a déjà été vue plus
haut. `.sum()` compte les `True` (un booléen vaut 0 ou 1). Zéro doublon :
la clé identifie bien chaque ligne, c'est le grain de la table.

```python
jointure = df.merge(par_gare, on=["gare", "trigramme"])
```

`merge` joint deux tables sur des colonnes communes, comme un `JOIN` SQL.
Ici, la ligne d'une gare dans `par_gare` est recopiée sur **chacun** de ses
services dans `df`. Le total `nb_services` est donc répété : additionné,
il donne 376 au lieu de 252. C'est le double compte qui menace quand on
mélange deux grains (Q10).
