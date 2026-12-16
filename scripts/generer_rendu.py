"""Génère le rendu du TP : l'énoncé Word complété des réponses courtes, et son PDF.

Lit ``docs/rendu/reponses_courtes.md`` (un titre ``## Qn`` par question),
insère chaque réponse sous la question correspondante d'une copie de
``docs/brief/enonce.docx`` (paragraphes au style « Question TP »), puis
enregistre ``docs/rendu/TP_Airflow_Services_Attente_SNCF_Reponses.docx``.

L'énoncé et le rendu reproduisent le support du formateur : ils ne sont
pas versionnés (``.gitignore``). Seuls les réponses courtes et ce script
le sont.

Avec ``--pdf``, le document est converti en PDF par Microsoft Word, piloté
depuis WSL par PowerShell : c'est Word qui met en page, comme à
l'ouverture du fichier par un formateur.

Usage, depuis la racine du dépôt::

    .venv/bin/python scripts/generer_rendu.py --pdf
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import tempfile
from datetime import date
from pathlib import Path

from docx import Document
from docx.oxml import OxmlElement
from docx.shared import Cm, Pt, RGBColor
from docx.text.paragraph import Paragraph

RACINE = Path(__file__).resolve().parents[1]
ENONCE = RACINE / "docs" / "brief" / "enonce.docx"
"""Énoncé du formateur : non versionné (droits du formateur), tout comme le rendu."""
REPONSES = RACINE / "docs" / "rendu" / "reponses_courtes.md"
SORTIE_DOCX = RACINE / "docs" / "rendu" / "TP_Airflow_Services_Attente_SNCF_Reponses.docx"
SORTIE_PDF = SORTIE_DOCX.with_suffix(".pdf")

COULEUR_REPONSE = RGBColor(0x1F, 0x38, 0x64)
"""Bleu foncé : distingue les réponses du texte de l'énoncé."""

COULEUR_A_VENIR = RGBColor(0x80, 0x80, 0x80)
"""Gris : question pas encore traitée."""

MOTIF_QUESTION = re.compile(r"^Q(\d+)\.")


def lire_reponses(chemin: Path) -> dict[int, list[str]]:
    """Lit les réponses courtes du fichier markdown.

    Args:
        chemin: Fichier markdown, une section ``## Qn`` par question.

    Returns:
        Pour chaque numéro de question, la liste de ses paragraphes
        (lignes jointes par une espace).
    """
    reponses: dict[int, list[str]] = {}
    numero: int | None = None
    paragraphe: list[str] = []

    def clore_paragraphe() -> None:
        """Range le paragraphe en cours dans la réponse en cours."""
        if numero is not None and paragraphe:
            reponses.setdefault(numero, []).append(" ".join(paragraphe))
        paragraphe.clear()

    for ligne in chemin.read_text(encoding="utf-8").splitlines():
        titre = re.match(r"^## Q(\d+)\s*$", ligne)
        if titre:
            clore_paragraphe()
            numero = int(titre.group(1))
        elif ligne.startswith("#"):
            clore_paragraphe()
            numero = None
        elif not ligne.strip():
            clore_paragraphe()
        elif numero is not None:
            paragraphe.append(ligne.strip())
    clore_paragraphe()
    return reponses


def inserer_apres(paragraphe: Paragraph) -> Paragraph:
    """Crée un paragraphe vide juste après ``paragraphe``.

    Args:
        paragraphe: Paragraphe du document après lequel insérer.

    Returns:
        Le nouveau paragraphe.
    """
    element = OxmlElement("w:p")
    paragraphe._p.addnext(element)
    return Paragraph(element, paragraphe._parent)


def ecrire_reponse(paragraphe: Paragraph, texte: str, premier: bool) -> None:
    """Remplit un paragraphe de réponse, avec le code en police à chasse fixe.

    Args:
        paragraphe: Paragraphe vide à remplir.
        texte: Texte markdown ; les passages entre accents graves sont du code.
        premier: Vrai pour le premier paragraphe, préfixé de « Réponse. ».
    """
    paragraphe.paragraph_format.left_indent = Cm(0.6)
    paragraphe.paragraph_format.space_after = Pt(6)
    if premier:
        prefixe = paragraphe.add_run("Réponse. ")
        prefixe.bold = True
        prefixe.font.color.rgb = COULEUR_REPONSE
    for i, morceau in enumerate(texte.split("`")):
        if not morceau:
            continue
        run = paragraphe.add_run(morceau)
        run.font.color.rgb = COULEUR_REPONSE
        if i % 2 == 1:  # entre deux accents graves : du code
            run.font.name = "Consolas"


def generer_docx(reponses: dict[int, list[str]], enonce: Path) -> tuple[int, list[int]]:
    """Insère les réponses dans une copie de l'énoncé et l'enregistre.

    Args:
        reponses: Paragraphes de réponse par numéro de question.
        enonce: Document Word de l'énoncé, recopié et complété.

    Returns:
        Le nombre de questions trouvées dans l'énoncé, et la liste des
        numéros encore sans réponse.
    """
    document = Document(str(enonce))
    titre = document.paragraphs[0]
    sous_titre = inserer_apres(titre)
    run = sous_titre.add_run(
        f"Réponses de l'apprenant (version du {date.today():%d/%m/%Y}). "
        "Réponses détaillées, mesures et preuves : docs/reponses_questions.md du dépôt."
    )
    run.italic = True
    run.font.color.rgb = COULEUR_REPONSE

    questions = [
        (int(m.group(1)), p)
        for p in document.paragraphs
        if p.style is not None
        and p.style.name == "Question TP"
        and (m := MOTIF_QUESTION.match(p.text))
    ]
    sans_reponse = []
    for numero, question in questions:
        paragraphes = reponses.get(numero)
        if not paragraphes:
            sans_reponse.append(numero)
            vide = inserer_apres(question)
            vide.paragraph_format.left_indent = Cm(0.6)
            run = vide.add_run("Réponse à venir.")
            run.italic = True
            run.font.color.rgb = COULEUR_A_VENIR
            continue
        precedent = question
        for i, texte in enumerate(paragraphes):
            nouveau = inserer_apres(precedent)
            ecrire_reponse(nouveau, texte, premier=(i == 0))
            precedent = nouveau

    SORTIE_DOCX.parent.mkdir(parents=True, exist_ok=True)
    document.save(str(SORTIE_DOCX))
    return len(questions), sans_reponse


def executer_windows(commande: list[str]) -> str:
    """Lance un programme Windows depuis WSL et renvoie sa sortie.

    Le dossier courant est placé sur ``C:`` : lancé depuis un dossier WSL,
    un programme Windows avertit que ce chemin n'est pas pris en charge.
    Les messages Windows ne sont pas en UTF-8 : les octets illisibles sont
    remplacés au lieu de faire échouer le décodage.

    Args:
        commande: Programme Windows et ses arguments.

    Returns:
        La sortie standard, sans espaces autour.

    Raises:
        RuntimeError: Si le programme se termine en erreur.
    """
    resultat = subprocess.run(
        commande, capture_output=True, text=True, errors="replace", cwd="/mnt/c"
    )
    if resultat.returncode != 0:
        raise RuntimeError(f"{commande[0]} en erreur : {resultat.stderr.strip()}")
    return resultat.stdout.strip()


def convertir_pdf() -> None:
    """Fait convertir le document en PDF par Microsoft Word (Windows).

    Le fichier est copié dans le dossier temporaire de Windows, car Word
    ouvre mal les chemins du système de fichiers WSL, puis le PDF est
    rapatrié à côté du document.

    Raises:
        RuntimeError: Si PowerShell ou Word échouent.
    """
    temp_windows = executer_windows(["powershell.exe", "-NoProfile", "-Command", "$env:TEMP"])
    temp_wsl = Path(
        subprocess.run(
            ["wslpath", "-u", temp_windows], capture_output=True, text=True, check=True
        ).stdout.strip()
    )
    with tempfile.TemporaryDirectory(dir=temp_wsl) as dossier:
        docx_tmp = Path(dossier) / SORTIE_DOCX.name
        pdf_tmp = docx_tmp.with_suffix(".pdf")
        shutil.copy(SORTIE_DOCX, docx_tmp)
        docx_win, pdf_win = (
            subprocess.run(
                ["wslpath", "-w", str(p)], capture_output=True, text=True, check=True
            ).stdout.strip()
            for p in (docx_tmp, pdf_tmp)
        )
        script = (
            "$w = New-Object -ComObject Word.Application; $w.Visible = $false; "
            f"$d = $w.Documents.Open('{docx_win}', $false, $true); "
            f"$d.SaveAs([ref] '{pdf_win}', [ref] 17); "  # 17 : format PDF
            "$d.Close($false); $w.Quit()"
        )
        executer_windows(["powershell.exe", "-NoProfile", "-Command", script])
        if not pdf_tmp.exists():
            raise RuntimeError("Conversion PDF par Word : aucun fichier produit")
        shutil.copy(pdf_tmp, SORTIE_PDF)


def main() -> None:
    """Point d'entrée : génère le document Word, et le PDF si demandé."""
    analyseur = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    analyseur.add_argument("--pdf", action="store_true", help="convertir aussi en PDF avec Word")
    analyseur.add_argument(
        "--enonce", type=Path, default=ENONCE, help="énoncé Word (défaut : docs/brief/enonce.docx)"
    )
    options = analyseur.parse_args()

    reponses = lire_reponses(REPONSES)
    nb_questions, sans_reponse = generer_docx(reponses, options.enonce)
    print(
        f"{SORTIE_DOCX.relative_to(RACINE)} : {nb_questions} questions, "
        f"{nb_questions - len(sans_reponse)} réponses"
    )
    if sans_reponse:
        print("Sans réponse :", ", ".join(f"Q{n}" for n in sans_reponse))
    if options.pdf:
        convertir_pdf()
        print(f"{SORTIE_PDF.relative_to(RACINE)} : converti par Word")


if __name__ == "__main__":
    main()
