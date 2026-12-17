# `scripts/inspecter_base.py` expliqué

Fichier : [scripts/inspecter_base.py](../../scripts/inspecter_base.py).

## Rôle

Afficher l'état de la base SQLite écrite par le DAG : pour chaque table,
son schéma (`CREATE TABLE` lu dans `sqlite_master`), son nombre de lignes
et une **empreinte** de son contenu ; puis les totaux des agrégats
comparés au fait. Le client `sqlite3` n'étant pas installé sur le poste,
c'est Python qui lit la base.

```bash
.venv/bin/python scripts/inspecter_base.py            # data/sncf_services_gare.db
.venv/bin/python scripts/inspecter_base.py autre.db
```

## L'empreinte d'une table

```python
lignes = sorted(repr(ligne) for ligne in conn.execute(f'SELECT * FROM "{table}"'))
hashlib.sha256("\n".join(lignes).encode()).hexdigest()[:16]
```

Chaque ligne devient un texte (`repr`), la liste est **triée** (l'ordre
physique des lignes ne compte pas), puis hachée en SHA-256. Deux tables
de même contenu ont la même empreinte. Comparer l'empreinte **du
fichier** (`sha256sum`) ne marcherait pas : SQLite peut ranger
différemment les mêmes données sur le disque.

## Points de syntaxe

| Élément | Sens |
|---|---|
| `sqlite_master` | Table système de SQLite : une ligne par objet (table, index, vue), avec son `CREATE` dans la colonne `sql` |
| `"… WHERE name = ?", (table,)` | Requête **paramétrée** : SQLite insère la valeur lui-même, sans risque d'injection |
| `f'SELECT * FROM "{table}"'` | Un **nom** de table ne peut pas être paramétré : il est inséré par f-string, mais ne vient que de la constante `TABLES`, jamais d'une saisie |
| `(schema,) = ….fetchone()` | `fetchone()` renvoie un tuple d'une valeur ; `(schema,) =` le dépaquette, et échoue s'il n'y en a pas exactement une |
| `" ".join(schema.split())` | Remet le `CREATE TABLE` sur une ligne (espaces et retours à la ligne fusionnés) |
| `sys.argv[1]` | Premier argument de la ligne de commande |
