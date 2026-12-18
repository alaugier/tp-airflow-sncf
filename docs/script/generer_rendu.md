# `scripts/generer_rendu.py` expliqué

Fichier : [scripts/generer_rendu.py](../../scripts/generer_rendu.py).

## Rôle

Produire le **rendu pour les formateurs** : l'énoncé Word du TP, recopié,
avec la **réponse courte** de chaque question insérée juste sous la
question, puis le même document en PDF.

| Entrée | Sortie |
|---|---|
| `docs/brief/enonce.docx` (énoncé du formateur, non versionné) | `docs/rendu/TP_Airflow_Services_Attente_SNCF_Reponses.docx` |
| `docs/rendu/reponses_courtes.md` (un titre `## Qn` par question, et des blocs `## Avant Qn`, versionné) | `docs/rendu/TP_Airflow_Services_Attente_SNCF_Reponses.pdf` (avec `--pdf`) |

Le document de sortie reproduit le support du formateur : il est ignoré
par Git (`.gitignore`) et se régénère à la demande.

## Usage

```bash
.venv/bin/python scripts/generer_rendu.py          # Word seulement
.venv/bin/python scripts/generer_rendu.py --pdf    # Word, puis PDF exporté par Word (~12 s)
.venv/bin/python scripts/generer_rendu.py --enonce autre.docx
```

Sortie typique :

```text
docs/rendu/TP_Airflow_Services_Attente_SNCF_Reponses.docx : 35 questions, 15 réponses
Sans réponse : Q16, Q17, …
docs/rendu/TP_Airflow_Services_Attente_SNCF_Reponses.pdf : converti par Word
```

Dépendance : `python-docx` (installée dans `.venv`). Le PDF demande
Microsoft Word sous Windows ; aucun outil n'est installé côté Linux.

## Déroulé

| Étape | Fonction | Ce qu'elle fait |
|---|---|---|
| 1 | `main` | Lit les options (`argparse`) : `--pdf`, `--enonce` |
| 2 | `lire_reponses` | Lit le markdown : chaque `## Qn` ouvre une question, les lignes suivantes forment ses paragraphes (une ligne vide sépare deux paragraphes) → `{13: ["…"], 14: ["…"]}` |
| 3 | `generer_docx` | Ouvre l'énoncé, ajoute un sous-titre daté sous le titre, repère les paragraphes de style **« Question TP »** commençant par `Qn.`, insère dessous la réponse (ou « Réponse à venir. » en gris), enregistre le `.docx` |
| 3a | `inserer_apres` | Crée un paragraphe vide juste après un autre (python-docx ne sait qu'ajouter à la fin) |
| 3c | `ecrire_code_complete` | Sous chaque script à trous d'une section traitée, insère le code complété (détail ci-dessous) |
| 3b | `ecrire_reponse` | Écrit le texte en bleu, préfixé de « Réponse. » ; les passages entre accents graves passent en police Consolas |
| 2b | `lire_complements` | Lit les blocs `## Avant Qn` : paragraphes et tableau markdown (lignes en `|`, séparation `|---|` ignorée, première ligne = en-tête) à placer **avant** la question n. Ajouté en section 25 pour le tableau des questions métier, avant Q28 |
| 3d | `inserer_complement` | Insère chaque élément du bloc devant la question (`_p.addprevious`), donc dans l'ordre du markdown ; préfixe « Réponses aux questions métier. » |
| 3e | `inserer_tableau` | Crée le tableau (`add_table`, qui l'ajoute en fin de document), style « Table Grid », colonne « Question » de 4,5 cm, texte en bleu 9 pt, puis le déplace devant la question (`_tbl`). Chaque ligne reçoit `w:cantSplit` (pas de coupure entre deux pages) et l'en-tête `w:tblHeader` (répété en haut de page) |
| 3f | `ecrire_texte` | Variante de `ecrire_reponse` pour les compléments : `code` en Consolas et `**gras**` en gras |
| 4 | `convertir_pdf` | Avec `--pdf` : copie le `.docx` dans le dossier temporaire de Windows, fait ouvrir et exporter le PDF par Word via PowerShell, rapatrie le PDF |
| 4a | `executer_windows` | Lance un programme Windows depuis WSL (dossier courant sur `C:`, décodage tolérant des messages Windows) |

### Compléter les scripts à trous

Sous chaque paragraphe « Code TP » qui contient `...` (un trou), dans
une section listée par `CODE_PAR_SECTION`, le script insère le **code
complété** :

| Étape | Fonction | Ce qu'elle fait |
|---|---|---|
| 1 | `section_de` | Remonte jusqu'au titre « Heading 2 » précédent et lit son numéro (`16 Tâche de transformation` → 16) |
| 2 | `code_complete` | Extrait le code réel : tout le fichier (section 10), l'en-tête et le `@dag` (section 13), ou la fonction d'une tâche, repérée avec `ast` (sections 14 à 17) |
| 2a | `lignes_sans_commentaires` | Retire les docstrings (avec `ast` : toute chaîne seule comme instruction) et les commentaires (avec `tokenize` : jetons `COMMENT`), sans toucher au reste du texte |
| 3 | `marquer_lignes` | Compare au modèle avec `difflib.SequenceMatcher` : une ligne du code présente, dans l'ordre, dans le modèle est **reprise** (noir), les autres sont **ajoutées ou modifiées** (bleu, gras) |
| 4 | `ecrire_code_complete` | Écrit la légende, puis le code dans un paragraphe au même style « Code TP » |

Le code vient **des fichiers de `dags/`**, pas d'une copie : le rendu
montre toujours le code qui tourne. Deux réglages de la comparaison :
les espaces sont ignorés (`" ".join(ligne.split())`), pour qu'une
indentation différente ne compte pas comme une modification ; les lignes
vides sont des *junk* (`isjunk`) : elles ne servent pas d'ancrage, sinon
la comparaison s'accrocherait à n'importe quelle ligne vide.

`tokenize` plutôt qu'une recherche de `#` : un `#` peut figurer **dans
une chaîne** (`"#1"`) sans être un commentaire ; `tokenize` découpe le
code comme Python lui-même et ne s'y trompe pas.

### Piloter Word depuis WSL

```powershell
$w = New-Object -ComObject Word.Application; $w.Visible = $false
$d = $w.Documents.Open('C:\...\rendu.docx', $false, $true)   # sans conversion, lecture seule
$d.SaveAs([ref] 'C:\...\rendu.pdf', [ref] 17)                # 17 = format PDF
$d.Close($false); $w.Quit()
```

**COM** est l'interface par laquelle Windows laisse un programme en
piloter un autre : PowerShell démarre Word sans fenêtre, ouvre le
document, l'enregistre au format 17 (PDF) et quitte. C'est Word qui met
en page, exactement comme à l'ouverture du fichier par un formateur.
Les chemins sont traduits par `wslpath -w` ; Word ouvre mal les chemins
`\\wsl.localhost\…`, d'où la copie dans `%TEMP%`.

## Points de syntaxe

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

### 6. Les options en ligne de commande : `argparse`

```python
analyseur.add_argument("--pdf", action="store_true", help="...")
analyseur.add_argument("--enonce", type=Path, default=ENONCE, help="...")
options = analyseur.parse_args()
```

`action="store_true"` : l'option est un interrupteur, `options.pdf` vaut
`True` si `--pdf` est présent, `False` sinon. `type=Path` convertit le
texte reçu en objet `Path`. `--help` est généré automatiquement à partir
des `help=`.
