"""Génère le rendu du TP : l'énoncé Word complété des réponses courtes, et son PDF.

Lit ``docs/rendu/reponses_courtes.md`` (un titre ``## Qn`` par question),
insère chaque réponse sous la question correspondante d'une copie de
``docs/brief/enonce.docx`` (paragraphes au style « Question TP »), puis
enregistre ``docs/rendu/TP_Airflow_Services_Attente_SNCF_Reponses.docx``.

Un titre ``## Avant Qn`` introduit un complément (paragraphes et tableau
markdown) placé juste **avant** la question n : c'est ainsi que le tableau
des réponses aux questions métier de la section 25 précède Q28.

L'énoncé et le rendu reproduisent le support du formateur : ils ne sont
pas versionnés (``.gitignore``). Seuls les réponses courtes et ce script
le sont.

Sous chaque script à trous de l'énoncé (paragraphes au style « Code TP »)
d'une section déjà traitée, le script insère le **code complété**, extrait
des vrais fichiers de ``dags/`` (sans docstrings ni commentaires), et le
compare ligne à ligne au modèle : en noir les lignes reprises de l'énoncé,
en bleu et gras les lignes ajoutées ou modifiées.

Avec ``--pdf``, le document est converti en PDF par Microsoft Word, piloté
depuis WSL par PowerShell : c'est Word qui met en page, comme à
l'ouverture du fichier par un formateur.

Usage, depuis la racine du dépôt::

    .venv/bin/python scripts/generer_rendu.py --pdf
"""

from __future__ import annotations

import argparse
import ast
import difflib
import io
import re
import shutil
import subprocess
import tempfile
import tokenize
from datetime import date
from pathlib import Path

from docx import Document
from docx.document import Document as DocumentWord
from docx.oxml import OxmlElement
from docx.shared import Cm, Pt, RGBColor
from docx.table import Table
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
MOTIF_SECTION = re.compile(r"^(\d+)\s")

DAG_PRISE_EN_MAIN = RACINE / "dags" / "00_prise_en_main.py"
DAG_SNCF = RACINE / "dags" / "sncf_services_gare.py"

CODE_PAR_SECTION: dict[int, tuple[Path, str]] = {
    10: (DAG_PRISE_EN_MAIN, "fichier"),
    13: (DAG_SNCF, "structure"),
    14: (DAG_SNCF, "check_api"),
    15: (DAG_SNCF, "extract_services"),
    16: (DAG_SNCF, "transform_services"),
    17: (DAG_SNCF, "check_quality"),
    18: (DAG_SNCF, "load_sqlite"),
    19: (DAG_SNCF, "validate_business_result"),
    20: (DAG_SNCF, "dependances"),
}
"""Section de l'énoncé → fichier et morceau de code qui complète son script à trous.

``fichier`` : tout le fichier ; ``structure`` : en-tête du module et
décorateur ``@dag`` ; ``dependances`` : fin du corps du DAG, après la
dernière tâche ; sinon, le nom de la tâche. À compléter au fil des sections.
"""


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


Complement = list[str | list[list[str]]]
"""Contenu d'un bloc ``## Avant Qn`` : des paragraphes (``str``) et des
tableaux (liste de lignes, chaque ligne étant la liste de ses cellules)."""

LARGEUR_UTILE = Cm(17.78)
"""Largeur de la page entre les marges, mesurée dans l'énoncé (6 400 800 EMU)."""

LARGEUR_PREMIERE_COLONNE = Cm(4.5)
"""Colonne « Question » d'un tableau de complément ; les autres se
partagent le reste de la largeur utile."""


def lire_complements(chemin: Path) -> dict[int, Complement]:
    """Lit les blocs ``## Avant Qn`` du fichier markdown.

    Dans un bloc, une ligne qui commence par ``|`` appartient à un tableau ;
    la ligne de séparation ``|---|`` est ignorée, et la première ligne du
    tableau est son en-tête. Les autres lignes forment des paragraphes,
    séparés par une ligne vide.

    Args:
        chemin: Fichier markdown des réponses courtes.

    Returns:
        Pour chaque numéro de question, le complément à placer avant elle.
    """
    complements: dict[int, Complement] = {}
    bloc: Complement | None = None
    paragraphe: list[str] = []

    def clore_paragraphe() -> None:
        """Range le paragraphe en cours dans le bloc en cours."""
        if bloc is not None and paragraphe:
            bloc.append(" ".join(paragraphe))
        paragraphe.clear()

    for ligne in chemin.read_text(encoding="utf-8").splitlines():
        texte = ligne.strip()
        if ligne.startswith("#"):
            clore_paragraphe()
            titre = re.match(r"^## Avant Q(\d+)\s*$", ligne)
            bloc = complements.setdefault(int(titre.group(1)), []) if titre else None
        elif bloc is None:
            continue
        elif texte.startswith("|"):
            clore_paragraphe()
            if re.fullmatch(r"\|[\s|:-]+\|", texte):
                continue  # ligne de séparation de l'en-tête
            cellules = [c.strip() for c in texte.strip("|").split("|")]
            if not bloc or not isinstance(bloc[-1], list):
                bloc.append([])
            dernier = bloc[-1]
            assert isinstance(dernier, list)
            dernier.append(cellules)
        elif not texte:
            clore_paragraphe()
        else:
            paragraphe.append(texte)
    clore_paragraphe()
    return complements


def ecrire_texte(paragraphe: Paragraph, texte: str, taille: Pt | None = None) -> None:
    """Écrit un texte markdown simple : ``code`` en Consolas, ``**gras**`` en gras.

    Args:
        paragraphe: Paragraphe à compléter.
        texte: Texte avec accents graves et doubles astérisques.
        taille: Taille de police, ou ``None`` pour garder celle du style.
    """
    for morceau in re.split(r"(`[^`]*`|\*\*[^*]*\*\*)", texte):
        if not morceau:
            continue
        code = morceau.startswith("`")
        gras = morceau.startswith("**")
        run = paragraphe.add_run(morceau.strip("`*") if code or gras else morceau)
        run.font.color.rgb = COULEUR_REPONSE
        if gras:
            run.bold = True
        if code:
            run.font.name = "Consolas"
        if taille is not None:
            run.font.size = taille


def inserer_tableau(document: DocumentWord, avant: Paragraph, lignes: list[list[str]]) -> Table:
    """Crée un tableau à partir de lignes markdown et le place avant un paragraphe.

    Args:
        document: Document dans lequel créer le tableau.
        avant: Paragraphe devant lequel le tableau est placé.
        lignes: Lignes du tableau ; la première est l'en-tête, mise en gras.

    Returns:
        Le tableau inséré.
    """
    colonnes = max(len(ligne) for ligne in lignes)
    tableau = document.add_table(rows=len(lignes), cols=colonnes)
    tableau.style = document.styles["Table Grid"]
    autres = (LARGEUR_UTILE - LARGEUR_PREMIERE_COLONNE) // max(colonnes - 1, 1)
    for r, ligne in enumerate(lignes):
        # Propriétés de ligne Word : une ligne ne se coupe pas entre deux pages
        # (cantSplit), et l'en-tête se répète en haut de chaque page (tblHeader).
        proprietes = tableau.rows[r]._tr.get_or_add_trPr()
        proprietes.append(OxmlElement("w:cantSplit"))
        if r == 0:
            proprietes.append(OxmlElement("w:tblHeader"))
        for c in range(colonnes):
            cellule = tableau.cell(r, c)
            cellule.width = LARGEUR_PREMIERE_COLONNE if c == 0 else autres
            contenu = cellule.paragraphs[0]
            contenu.paragraph_format.space_after = Pt(2)
            texte = ligne[c] if c < len(ligne) else ""
            ecrire_texte(contenu, f"**{texte}**" if r == 0 else texte, Pt(9))
    avant._p.addprevious(tableau._tbl)  # add_table le crée en fin de document
    return tableau


def inserer_complement(document: DocumentWord, question: Paragraph, complement: Complement) -> None:
    """Place un complément (paragraphes et tableaux) juste avant une question.

    Chaque élément est inséré devant la question, donc après le précédent :
    l'ordre du markdown est conservé.

    Args:
        document: Document à compléter.
        question: Paragraphe « Question TP » devant lequel insérer.
        complement: Contenu lu par :func:`lire_complements`.
    """
    for i, element in enumerate(complement):
        if isinstance(element, list):
            inserer_tableau(document, question, element)
            question._p.addprevious(OxmlElement("w:p"))  # espace avant la question
            continue
        noeud = OxmlElement("w:p")
        question._p.addprevious(noeud)
        paragraphe = Paragraph(noeud, question._parent)
        paragraphe.paragraph_format.space_after = Pt(6)
        if i == 0:
            prefixe = paragraphe.add_run("Réponses aux questions métier. ")
            prefixe.bold = True
            prefixe.font.color.rgb = COULEUR_REPONSE
        ecrire_texte(paragraphe, element)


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


def lignes_sans_commentaires(source: str) -> list[str | None]:
    """Retire docstrings et commentaires d'un code source, ligne par ligne.

    Args:
        source: Code Python complet d'un fichier.

    Returns:
        Une entrée par ligne du fichier (indice 0 = ligne 1) : le texte
        nettoyé, ou ``None`` si la ligne est entièrement retirée.
    """
    lignes: list[str | None] = list(source.splitlines())
    arbre = ast.parse(source)
    for noeud in ast.walk(arbre):
        if (
            isinstance(noeud, ast.Expr)
            and isinstance(noeud.value, ast.Constant)
            and isinstance(noeud.value.value, str)
            and noeud.end_lineno is not None
        ):
            for numero in range(noeud.lineno, noeud.end_lineno + 1):
                lignes[numero - 1] = None
    for jeton in tokenize.generate_tokens(io.StringIO(source).readline):
        if jeton.type != tokenize.COMMENT:
            continue
        numero, colonne = jeton.start
        ligne = lignes[numero - 1]
        if ligne is None:
            continue
        avant = ligne[:colonne].rstrip()
        lignes[numero - 1] = avant if avant else None
    return lignes


def code_complete(chemin: Path, morceau: str) -> list[str]:
    """Extrait le code qui complète un script à trous, sans docstrings ni commentaires.

    Args:
        chemin: Fichier de DAG.
        morceau: ``fichier``, ``structure``, ``dependances`` ou le nom d'une tâche du DAG.

    Returns:
        Les lignes de code, sans lignes vides en double ni en bord.
    """
    source = chemin.read_text(encoding="utf-8")
    nettoyees = lignes_sans_commentaires(source)
    arbre = ast.parse(source)
    fonction_dag = next(n for n in arbre.body if isinstance(n, ast.FunctionDef))
    suite: list[str] = []
    if morceau == "fichier":
        debut, fin = 1, len(nettoyees)
    elif morceau == "structure":
        debut, fin = 1, fonction_dag.lineno
        suite = ["    ...", "", "", f"{fonction_dag.name}()"]
    elif morceau == "dependances":
        taches = [n for n in fonction_dag.body if isinstance(n, ast.FunctionDef)]
        debut = (taches[-1].end_lineno or taches[-1].lineno) + 1
        fin = fonction_dag.end_lineno or fonction_dag.lineno
    else:
        tache = next(
            n for n in fonction_dag.body if isinstance(n, ast.FunctionDef) and n.name == morceau
        )
        debut = min([tache.lineno] + [d.lineno for d in tache.decorator_list])
        fin = tache.end_lineno or tache.lineno
    resultat: list[str] = []
    for ligne in nettoyees[debut - 1 : fin] + suite:
        if ligne is None:
            continue
        if not ligne.strip() and resultat[-2:] == ["", ""]:
            continue
        resultat.append(ligne.rstrip())
    while resultat and not resultat[0].strip():
        resultat.pop(0)
    while resultat and not resultat[-1].strip():
        resultat.pop()
    return resultat


def ecrire_code_complete(paragraphe: Paragraph, modele: str, code: list[str]) -> None:
    """Insère sous un script à trous sa version complétée, différences en couleur.

    Args:
        paragraphe: Paragraphe « Code TP » de l'énoncé (le script à trous).
        modele: Texte du script à trous.
        code: Lignes du code complété.
    """
    legende = inserer_apres(paragraphe)
    legende.paragraph_format.left_indent = Cm(0.6)
    run = legende.add_run("Code complété. ")
    run.bold = True
    run.font.color.rgb = COULEUR_REPONSE
    run = legende.add_run(
        "En noir : repris de l'énoncé ; en bleu et gras : ajouté ou modifié. "
        "Code réel du DAG, sans docstrings ni commentaires ; les écarts au "
        "modèle sont justifiés dans docs/reponses_questions.md."
    )
    run.italic = True
    run.font.color.rgb = COULEUR_REPONSE

    bloc = inserer_apres(legende)
    bloc.style = paragraphe.style
    for i, (fourni, ligne) in enumerate(marquer_lignes(modele, code)):
        run = bloc.add_run(ligne + ("\n" if i < len(code) - 1 else ""))
        if not fourni:
            run.font.color.rgb = COULEUR_REPONSE
            run.bold = True


def marquer_lignes(modele: str, code: list[str]) -> list[tuple[bool, str]]:
    """Indique, pour chaque ligne du code complété, si elle vient du modèle.

    La comparaison ignore les espaces (indentation, alignement) et ne
    s'accroche pas aux lignes vides, qui ne disent rien de l'origine d'une
    ligne.

    Args:
        modele: Texte du script à trous de l'énoncé.
        code: Lignes du code complété.

    Returns:
        Pour chaque ligne du code : vrai si elle est reprise du modèle, et son texte.
    """

    def normaliser(ligne: str) -> str:
        return " ".join(ligne.split())

    a = [normaliser(ligne) for ligne in modele.splitlines()]
    b = [normaliser(ligne) for ligne in code]
    fournies = [False] * len(code)
    comparaison = difflib.SequenceMatcher(isjunk=lambda x: not x, a=a, b=b, autojunk=False)
    for bloc in comparaison.get_matching_blocks():
        for k in range(bloc.b, bloc.b + bloc.size):
            fournies[k] = True
    return [(fournies[k] or not b[k], ligne) for k, ligne in enumerate(code)]


def section_de(paragraphes: list[Paragraph], indice: int) -> int | None:
    """Renvoie le numéro de la section (titre « Heading 2 ») qui contient un paragraphe.

    Args:
        paragraphes: Paragraphes du document.
        indice: Position du paragraphe.

    Returns:
        Le numéro de section, ou ``None`` avant la première section numérotée.
    """
    for precedent in reversed(paragraphes[:indice]):
        if precedent.style is not None and precedent.style.name == "Heading 2":
            trouve = MOTIF_SECTION.match(precedent.text)
            return int(trouve.group(1)) if trouve else None
    return None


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


def generer_docx(
    reponses: dict[int, list[str]],
    enonce: Path,
    complements: dict[int, Complement] | None = None,
) -> tuple[int, list[int]]:
    """Insère les réponses dans une copie de l'énoncé et l'enregistre.

    Args:
        reponses: Paragraphes de réponse par numéro de question.
        enonce: Document Word de l'énoncé, recopié et complété.
        complements: Blocs à placer avant certaines questions (``## Avant Qn``).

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
        if complements and numero in complements:
            inserer_complement(document, question, complements[numero])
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

    tous = list(document.paragraphs)
    for i, p in enumerate(tous):
        if p.style is None or p.style.name != "Code TP" or "..." not in p.text:
            continue
        section = section_de(tous, i)
        if section in CODE_PAR_SECTION:
            chemin, morceau = CODE_PAR_SECTION[section]
            ecrire_code_complete(p, p.text, code_complete(chemin, morceau))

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
    nb_questions, sans_reponse = generer_docx(reponses, options.enonce, lire_complements(REPONSES))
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
