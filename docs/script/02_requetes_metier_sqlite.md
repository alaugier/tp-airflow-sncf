# `notebooks/02_requetes_metier_sqlite.ipynb` expliqué

[← Guide du code](../guide_du_code.md) · Fichier source : [notebooks/02_requetes_metier_sqlite.ipynb](../../notebooks/02_requetes_metier_sqlite.ipynb)

**Rôle** : répondre en SQL à des questions métier sur la base écrite par
le DAG, `data/sncf_services_gare.db`. Demandé par l'apprenant après la
section 18. Les sorties sont versionnées : le notebook se lit comme un
compte rendu.

```bash
.venv/bin/jupyter nbconvert --to notebook --execute --inplace notebooks/02_requetes_metier_sqlite.ipynb
```

Il faut d'abord qu'un run du DAG ait écrit la base.

## Connexion en lecture seule

```python
conn = sqlite3.connect(f"file:{BASE}?mode=ro", uri=True)
```

Avec `uri=True`, le chemin est lu comme une URI ; `mode=ro` (*read
only*) ouvre la base en lecture seule. Une requête d'écriture échoue,
et le notebook ne peut pas abîmer le livrable.

## Les requêtes et le SQL qu'elles montrent

| Section | Question métier | Notion SQL |
|---|---|---|
| 2 | Que contient la base ? | `sqlite_master`, `UNION ALL` (empiler des résultats de mêmes colonnes) |
| 3 | Quels services sont les plus répandus ? | Sous-requête scalaire, `ROUND` |
| 4 | Combien de types une gare propose-t-elle ? | `GROUP BY` sur un agrégat, fonction de fenêtre `SUM(COUNT(*)) OVER ()` |
| 5 | Le top 10 est-il stable ? | CTE (`WITH … AS`), `RANK() OVER (ORDER BY …)` |
| 6 | Quels services vont ensemble ? | Auto-jointure, `a.service_type < b.service_type` |
| 7 | Quel service quand il n'y en a qu'un ? | Jointure fait × agrégat, `WHERE` sur l'agrégat |
| 8 | Rechercher une gare | Requête paramétrée (`?`), `LIKE`, `GROUP_CONCAT` |
| 9 | Les agrégats sont-ils cohérents ? | `EXCEPT` dans les deux sens |

## Résultats (17/12/2026)

- Work & Station : 90 gares (44,6 %) ; piano : 69 (34,2 %).
- 162 gares sur 202 (80,2 %) n'ont qu'un type de service.
- 32 gares sont à égalité à la 10e place du top 10 ; 2 seulement sont
  retenues, par l'ordre physique des lignes.
- Piano et distributeur d'histoires courtes : 19 gares en commun.
- 80 des 90 gares Work & Station n'ont que ce service.
- « %Paris% » trouve une seule grande gare parisienne, plus Cormeilles-en-Parisis.
- Agrégats et fait : aucun écart.
