"""Rend les preuves d'exécution (``docs/preuves/*.txt``) en images de terminal.

Chaque fichier texte, écrit par ``scripts/capturer_preuve.sh``, contient la
sortie réelle d'une commande. Ce script le dessine au style du terminal
réellement utilisé : **Windows Terminal** avec le profil **Ubuntu** (WSL),
c'est-à-dire la barre d'onglets de Windows Terminal, l'onglet « Ubuntu »,
les boutons Windows à droite, le fond aubergine du jeu de couleurs Ubuntu,
l'invite ``utilisateur@hôte`` en vert et le chemin en bleu. L'image est
écrite dans ``docs/preuves/img/<nom>.png``, pour l'annexe du rapport LaTeX.

Ce sont des **rendus** fidèles du texte capturé, pas des captures d'écran :
le fichier texte reste la source, lisible et vérifiable.

Usage, depuis la racine du dépôt::

    .venv/bin/python scripts/rendre_preuves.py
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RACINE = Path(__file__).resolve().parents[1]
DOSSIER = RACINE / "docs" / "preuves"
POLICE = Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf")
POLICE_GRASSE = Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf")
POLICE_TITRE = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")

TAILLE = 15
"""Taille de la police, en pixels."""

LARGEUR_MAX = 120
"""Colonnes au-delà desquelles une ligne est repliée."""

LIGNES_MAX = 45
"""Lignes affichées au plus ; le reste est signalé, pas montré."""

Couleur = tuple[int, int, int]
Segment = tuple[str, Couleur, bool]
"""Un morceau de ligne : texte, couleur, gras ou non."""

# Jeu de couleurs « Ubuntu » de Windows Terminal (relevé sur une capture réelle).
FOND = (48, 10, 36)
TEXTE = (238, 238, 236)
VERT = (38, 162, 105)
BLEU = (18, 72, 139)
OCRE = (162, 115, 76)
GRIS = (150, 140, 150)

# Cadre de la fenêtre Windows Terminal (thème sombre).
BARRE = (32, 32, 32)
TEXTE_BARRE = (230, 230, 230)
ORANGE_UBUNTU = (233, 84, 32)


def segments_invite(invite: str) -> list[Segment]:
    """Colore l'invite comme bash sous Ubuntu : ``vert:bleu$ commande``.

    Args:
        invite: Ligne ``utilisateur@hôte:chemin$ commande`` de la capture.

    Returns:
        Les morceaux colorés de la ligne.
    """
    hote, deux_points, reste = invite.partition(":")
    chemin, dollar, commande = reste.partition("$")
    if not (deux_points and dollar):
        return [(invite, TEXTE, False)]
    return [
        (hote, VERT, True),
        (":", TEXTE, False),
        (chemin, BLEU, True),
        ("$" + commande, TEXTE, False),
    ]


def segments_sortie(ligne: str) -> list[Segment]:
    """Colore une ligne de sortie ; seul le préfixe ``WARN`` de Docker est en ocre.

    Args:
        ligne: Ligne de sortie de la commande.

    Returns:
        Les morceaux colorés de la ligne.
    """
    if ligne.startswith("WARN"):
        return [("WARN", OCRE, False), (ligne[4:], TEXTE, False)]
    return [(ligne, TEXTE, False)]


def replier(segments: list[Segment], largeur: int) -> list[list[Segment]]:
    """Coupe une ligne colorée en lignes d'au plus ``largeur`` caractères.

    Args:
        segments: Morceaux colorés d'une ligne logique.
        largeur: Nombre de colonnes du terminal.

    Returns:
        Les lignes affichées, chacune faite de morceaux colorés.
    """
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
    return lignes


def lignes_a_afficher(texte: str) -> list[list[Segment]]:
    """Découpe la capture en lignes affichables et colorées.

    Args:
        texte: Contenu d'un fichier de preuve.

    Returns:
        Les lignes à dessiner, chacune faite de morceaux colorés.
    """
    brutes = texte.rstrip("\n").splitlines()
    entete, invite, sortie = brutes[0], brutes[1], brutes[2:]
    resultat: list[list[Segment]] = [[("# " + entete.lstrip("# "), GRIS, False)]]
    resultat.extend(replier(segments_invite(invite), LARGEUR_MAX))
    repliees: list[list[Segment]] = []
    for ligne in sortie:
        repliees.extend(replier(segments_sortie(ligne.expandtabs()), LARGEUR_MAX))
    if len(repliees) > LIGNES_MAX:
        omises = len(repliees) - LIGNES_MAX
        repliees = repliees[:LIGNES_MAX]
        repliees.append([(f"[… {omises} lignes omises : voir le fichier texte]", GRIS, False)])
    resultat.extend(repliees)
    return resultat


def dessiner_cadre(dessin: ImageDraw.ImageDraw, largeur: int, haut_barre: int) -> None:
    """Dessine la barre de Windows Terminal : onglet Ubuntu et boutons Windows.

    Args:
        dessin: Surface de dessin de l'image.
        largeur: Largeur de l'image, en pixels.
        haut_barre: Hauteur de la barre de titre, en pixels.
    """
    titre = ImageFont.truetype(str(POLICE_TITRE), 13)
    dessin.rectangle((0, 0, largeur, haut_barre), fill=BARRE)
    # Onglet actif, de la couleur du terminal, avec le logo Ubuntu stylisé.
    dessin.rounded_rectangle((8, 6, 220, haut_barre + 6), radius=6, fill=FOND)
    dessin.ellipse((18, 11, 34, 27), fill=ORANGE_UBUNTU)
    dessin.ellipse((22, 15, 30, 23), outline=(255, 255, 255), width=2)
    dessin.text((44, 11), "Ubuntu", fill=TEXTE_BARRE, font=titre)
    dessin.text((200, 10), "×", fill=TEXTE_BARRE, font=titre)
    # Nouvel onglet et liste des profils.
    dessin.text((236, 9), "+", fill=TEXTE_BARRE, font=titre)
    dessin.text((262, 9), "⌄", fill=TEXTE_BARRE, font=titre)
    # Boutons Windows : réduire, agrandir, fermer.
    milieu = haut_barre // 2
    x = largeur - 130
    dessin.line((x, milieu, x + 10, milieu), fill=TEXTE_BARRE, width=1)
    x += 46
    dessin.rectangle((x, milieu - 5, x + 10, milieu + 5), outline=TEXTE_BARRE, width=1)
    x += 46
    dessin.line((x, milieu - 5, x + 10, milieu + 5), fill=TEXTE_BARRE, width=1)
    dessin.line((x, milieu + 5, x + 10, milieu - 5), fill=TEXTE_BARRE, width=1)


def rendre(fichier: Path, destination: Path) -> Path:
    """Dessine une preuve en image PNG.

    Args:
        fichier: Fichier texte de la preuve.
        destination: Dossier des images.

    Returns:
        Le chemin de l'image écrite.
    """
    police = ImageFont.truetype(str(POLICE), TAILLE)
    grasse = ImageFont.truetype(str(POLICE_GRASSE), TAILLE)
    lignes = lignes_a_afficher(fichier.read_text(encoding="utf-8"))
    largeur_car = int(police.getbbox("M")[2])
    hauteur_ligne = int(TAILLE * 1.35)
    marge, haut_barre = 14, 36
    colonnes = max(sum(len(t) for t, _, _ in ligne) for ligne in lignes)
    largeur = max(marge * 2 + largeur_car * colonnes, 520)
    hauteur = haut_barre + marge * 2 + hauteur_ligne * len(lignes)

    image = Image.new("RGB", (largeur, hauteur), FOND)
    dessin = ImageDraw.Draw(image)
    dessiner_cadre(dessin, largeur, haut_barre)
    y = haut_barre + marge
    for ligne in lignes:
        x = marge
        for texte, couleur, gras in ligne:
            dessin.text((x, y), texte, fill=couleur, font=grasse if gras else police)
            x += largeur_car * len(texte)
        y += hauteur_ligne

    destination.mkdir(parents=True, exist_ok=True)
    chemin = destination / f"{fichier.stem}.png"
    image.save(chemin)
    return chemin


def main() -> None:
    """Rend toutes les preuves de ``docs/preuves/``."""
    for fichier in sorted(DOSSIER.glob("*.txt")):
        chemin = rendre(fichier, DOSSIER / "img")
        print(f"{chemin.relative_to(RACINE)}")


if __name__ == "__main__":
    main()
