"""Rend les preuves d'exécution (``docs/preuves/*.txt``) en images de terminal.

Chaque fichier texte, écrit par ``scripts/capturer_preuve.sh``, contient la
sortie réelle d'une commande. Ce script le dessine au style d'un terminal
(fond sombre, police à chasse fixe, invite en vert) dans
``docs/preuves/img/<nom>.png``, pour l'annexe du rapport LaTeX.

Ce sont des **rendus** fidèles du texte capturé, pas des captures d'écran :
le fichier texte reste la source, lisible et vérifiable.

Usage, depuis la racine du dépôt::

    .venv/bin/python scripts/rendre_preuves.py
"""

from __future__ import annotations

import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RACINE = Path(__file__).resolve().parents[1]
DOSSIER = RACINE / "docs" / "preuves"
POLICE = Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf")
POLICE_GRASSE = Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf")

TAILLE = 15
"""Taille de la police, en pixels."""

LARGEUR_MAX = 120
"""Colonnes au-delà desquelles une ligne est repliée."""

LIGNES_MAX = 45
"""Lignes affichées au plus ; le reste est signalé, pas montré."""

FOND = (30, 30, 30)
TEXTE = (220, 220, 220)
INVITE = (120, 200, 90)
ENTETE = (140, 140, 140)
BARRE = (60, 60, 60)


def lignes_a_afficher(texte: str) -> list[tuple[str, tuple[int, int, int], bool]]:
    """Découpe la capture en lignes affichables, avec leur couleur.

    Args:
        texte: Contenu d'un fichier de preuve.

    Returns:
        Pour chaque ligne : son texte, sa couleur, et si elle est en gras.
    """
    brutes = texte.rstrip("\n").splitlines()
    entete, invite, sortie = brutes[0], brutes[1], brutes[2:]
    resultat = [(entete.lstrip("# "), ENTETE, False)]
    for morceau in textwrap.wrap(invite, LARGEUR_MAX, drop_whitespace=False) or [""]:
        resultat.append((morceau, INVITE, True))
    repliees: list[str] = []
    for ligne in sortie:
        repliees.extend(textwrap.wrap(ligne.expandtabs(), LARGEUR_MAX) or [""])
    if len(repliees) > LIGNES_MAX:
        omises = len(repliees) - LIGNES_MAX
        repliees = repliees[:LIGNES_MAX] + [f"[… {omises} lignes omises : voir le fichier texte]"]
    resultat.extend((ligne, TEXTE, False) for ligne in repliees)
    return resultat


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
    largeur_car = police.getbbox("M")[2]
    hauteur_ligne = int(TAILLE * 1.35)
    marge, haut_barre = 14, 26
    largeur = marge * 2 + largeur_car * max(len(t) for t, _, _ in lignes)
    hauteur = haut_barre + marge * 2 + hauteur_ligne * len(lignes)

    image = Image.new("RGB", (max(largeur, 500), hauteur), FOND)
    dessin = ImageDraw.Draw(image)
    dessin.rectangle((0, 0, image.width, haut_barre), fill=BARRE)
    for i, couleur in enumerate(((237, 106, 94), (245, 191, 79), (98, 197, 84))):
        dessin.ellipse((10 + i * 20, 7, 22 + i * 20, 19), fill=couleur)
    dessin.text((80, 5), "Terminal WSL Ubuntu", fill=ENTETE, font=police)
    y = haut_barre + marge
    for texte, couleur, gras in lignes:
        dessin.text((marge, y), texte, fill=couleur, font=grasse if gras else police)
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
