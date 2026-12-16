# `scripts/rendre_preuves.py` expliqué

Fichier : [scripts/rendre_preuves.py](../../scripts/rendre_preuves.py).

## Rôle

Dessiner chaque preuve texte (`docs/preuves/*.txt`, écrite par
[capturer_preuve.sh](capturer_preuve.md)) en **image de terminal**
(`docs/preuves/img/<nom>.png`), pour l'annexe E du rapport LaTeX.

L'image imite le terminal réellement utilisé : **Windows Terminal avec
le profil Ubuntu** (WSL). Barre d'onglets sombre, onglet « Ubuntu » au
logo orange, boutons Windows (réduire, agrandir, fermer) à droite ; fond
aubergine, invite `utilisateur@hôte` en vert, chemin en bleu, préfixe
`WARN` de Docker en ocre. Les couleurs ont été relevées sur une capture
réelle de l'apprenant.

Ce sont des **rendus**, pas des captures d'écran : le texte de l'image
est exactement celui du fichier, qui reste la source vérifiable.

## Usage

```bash
.venv/bin/python scripts/rendre_preuves.py
```

Rend **toutes** les preuves (quelques dixièmes de seconde) et affiche les
chemins écrits. Dépendance : `pillow` (installée dans `.venv`), police
DejaVu Sans Mono du système.

## Déroulé

| Étape | Fonction | Ce qu'elle fait |
|---|---|---|
| 1 | `main` | Parcourt `docs/preuves/*.txt` dans l'ordre des noms |
| 2 | `lignes_a_afficher` | Sépare l'en-tête (ligne 1), l'invite (ligne 2) et la sortie ; colore chaque partie ; replie les lignes trop longues ; coupe au-delà de 45 lignes avec un message « lignes omises » |
| 2a | `segments_invite` | Découpe `alaugier@GIGABYTE:~/projets/…$ commande` en morceaux : vert, `:`, bleu, `$ commande` |
| 2b | `segments_sortie` | Colore seulement le préfixe `WARN` |
| 2c | `replier` | Coupe une ligne colorée tous les 120 caractères, **sans perdre les couleurs** au point de coupure |
| 3 | `rendre` | Calcule la taille de l'image, dessine le cadre, puis chaque ligne, morceau par morceau |
| 3a | `dessiner_cadre` | Barre de Windows Terminal : onglet Ubuntu, `+`, `⌄`, boutons de fenêtre |

### Une ligne = une liste de morceaux colorés

```python
Segment = tuple[str, Couleur, bool]   # (texte, couleur, gras)

[("alaugier@GIGABYTE", VERT, True), (":", TEXTE, False),
 ("~/projets/data_eng/tp_airflow_sncf", BLEU, True), ("$ wc -c …", TEXTE, False)]
```

Pour dessiner, chaque morceau est écrit à la position `x`, puis `x`
avance de `largeur d'un caractère × longueur du morceau` : c'est possible
parce que la police est **à chasse fixe** (tous les caractères ont la
même largeur), comme dans un terminal.

## Points de syntaxe

### 1. `str.partition`

```python
hote, deux_points, reste = invite.partition(":")
```

Coupe au **premier** `:` et renvoie toujours **trois** éléments : avant,
le séparateur, après. Si `:` est absent, le séparateur est une chaîne
vide : `if not (deux_points and dollar)` repère une invite inattendue,
qui est alors laissée sans couleur.

### 2. Couper une ligne sans perdre ses couleurs

```python
lignes: list[list[Segment]] = [[]]
place = largeur
for texte, couleur, gras in segments:
    while texte:
        if place == 0:
            lignes.append([])
            place = largeur
        morceau, texte = texte[:place], texte[place:]
        lignes[-1].append((morceau, couleur, gras))
        place -= len(morceau)
```

`place` compte les colonnes libres sur la ligne en cours. Chaque morceau
est coupé à la place restante (`texte[:place]`), le reste repart au tour
suivant de `while`. `lignes[-1]` est la dernière ligne de la liste.
L'affectation multiple `morceau, texte = …, …` calcule les deux valeurs
**avant** d'affecter : `texte[place:]` utilise bien l'ancien `texte`.

### 3. Alias de types

```python
Couleur = tuple[int, int, int]
Segment = tuple[str, Couleur, bool]
```

Un nom donné à un type composé : les annotations (`list[list[Segment]]`)
restent lisibles, et mypy les vérifie.

### 4. Dessiner avec Pillow

| Appel | Rôle |
|---|---|
| `Image.new("RGB", (largeur, hauteur), FOND)` | Image vide, couleur de fond |
| `ImageDraw.Draw(image)` | Surface de dessin |
| `dessin.rectangle((x1, y1, x2, y2), fill=…)` | Barre d'onglets ; avec `outline=`, le bouton « agrandir » |
| `dessin.rounded_rectangle(…, radius=6)` | Onglet aux coins arrondis |
| `dessin.ellipse(…)` | Logo Ubuntu stylisé (disque orange, anneau blanc) |
| `dessin.line(…)` | Boutons « réduire » et « fermer » (×) |
| `dessin.text((x, y), texte, fill=…, font=…)` | Écrit un texte |
| `ImageFont.truetype(chemin, taille)` | Charge une police |
| `police.getbbox("M")[2]` | Largeur d'un caractère, en pixels |
