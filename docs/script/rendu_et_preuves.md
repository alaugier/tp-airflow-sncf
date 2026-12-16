# Scripts du rendu et des preuves expliqués

Fichiers : [scripts/generer_rendu.py](../../scripts/generer_rendu.py),
[scripts/capturer_preuve.sh](../../scripts/capturer_preuve.sh),
[scripts/rendre_preuves.py](../../scripts/rendre_preuves.py).

## `generer_rendu.py`

### 1. Une fonction imbriquée qui modifie l'état de sa voisine

```python
paragraphe: list[str] = []

def clore_paragraphe() -> None:
    if numero is not None and paragraphe:
        reponses.setdefault(numero, []).append(" ".join(paragraphe))
    paragraphe.clear()
```

`clore_paragraphe` est définie **dans** `lire_reponses` : elle voit ses
variables (`numero`, `paragraphe`, `reponses`). Elle ne réaffecte aucune
d'elles : elle **modifie** les listes et le dictionnaire existants
(`.append`, `.clear`), ce qu'une fonction imbriquée peut faire sans
déclaration particulière. `setdefault(numero, [])` renvoie la liste de
`numero`, en la créant vide si elle n'existe pas encore.

### 2. L'opérateur morse `:=` dans une compréhension

```python
questions = [
    (int(m.group(1)), p)
    for p in document.paragraphs
    if p.style is not None
    and p.style.name == "Question TP"
    and (m := MOTIF_QUESTION.match(p.text))
]
```

`m := ...` **affecte et renvoie** en même temps : le résultat de
`match` est rangé dans `m` et sert de condition (une correspondance
trouvée est « vraie », `None` est « faux »). Sans lui, il faudrait
appeler `match` deux fois : une fois pour filtrer, une fois pour lire le
numéro. Les conditions `and` sont évaluées de gauche à droite et
s'arrêtent à la première fausse : `p.style.name` n'est lu que si
`p.style` existe.

### 3. Insérer un paragraphe au milieu d'un document Word

```python
element = OxmlElement("w:p")
paragraphe._p.addnext(element)
return Paragraph(element, paragraphe._parent)
```

python-docx sait ajouter un paragraphe à la fin, pas au milieu. Un
`.docx` est une archive de fichiers XML : `w:p` est l'élément XML d'un
paragraphe. On crée cet élément, on le place juste après celui de la
question (`addnext`), puis on l'enveloppe dans un objet `Paragraph` pour
y écrire avec l'interface habituelle. Le `_` de `_p` signale un attribut
interne de la bibliothèque, utilisé ici faute d'interface publique.

### 4. Alterner texte et code avec `split` et `%`

```python
for i, morceau in enumerate(texte.split("`")):
    ...
    if i % 2 == 1:
        run.font.name = "Consolas"
```

Couper `"la clé est `gare` ici"` sur l'accent grave donne
`["la clé est ", "gare", " ici"]`. Les morceaux d'indice impair (`i % 2
== 1` : reste de la division par 2) sont ceux qui étaient entre deux
accents graves, donc du code.

### 5. Un dossier temporaire qui se supprime seul

```python
with tempfile.TemporaryDirectory(dir=temp_wsl) as dossier:
    ...
```

Le bloc `with` crée le dossier, le donne à la variable `dossier`, et le
**supprime à la sortie du bloc**, même en cas d'erreur. Il est créé dans
le dossier temporaire de Windows, car Word ouvre mal les chemins WSL.

## `capturer_preuve.sh`

```bash
set -uo pipefail
brut="$(bash -c "$commande" 2>&1)"
code=$?
masques=$(grep -c 'FERNET_KEY.* variable is not set' <<<"$brut")
echo "$(whoami)@$(hostname):${PWD/#$HOME/\~}\$ ${commande}"
```

| Élément | Sens |
|---|---|
| `set -u` | Erreur si une variable non définie est utilisée (faute de frappe) |
| `set -o pipefail` | Un enchaînement `a \| b` échoue si **l'une** des commandes échoue, pas seulement la dernière |
| `"$(bash -c "$commande" 2>&1)"` | Lance la commande dans un nouveau shell et récupère sa sortie ; `2>&1` mêle les erreurs à la sortie, dans l'ordre |
| `code=$?` | `$?` est le code de sortie de la dernière commande (0 = succès) |
| `<<<"$brut"` | *Here-string* : passe le contenu d'une variable comme entrée standard de `grep` |
| `grep -c` / `grep -v` | Compte les lignes qui correspondent / garde celles qui ne correspondent pas |
| `${PWD/#$HOME/\~}` | Remplace `$HOME` par `~` au **début** (`#`) du dossier courant, comme le fait l'invite du shell |

## `rendre_preuves.py`

```python
for morceau in textwrap.wrap(invite, LARGEUR_MAX, drop_whitespace=False) or [""]:
```

`textwrap.wrap` coupe une ligne trop longue en morceaux de
`LARGEUR_MAX` caractères. Pour une ligne vide, il renvoie une liste vide ;
`or [""]` la remplace alors par une ligne vide, pour que la ligne compte
quand même dans l'image. Le reste du script dessine avec Pillow : un
rectangle de fond, trois pastilles de couleur, puis chaque ligne à la
hauteur `y`, augmentée à chaque tour de boucle.
