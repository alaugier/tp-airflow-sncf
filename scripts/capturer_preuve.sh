#!/usr/bin/env bash
# Capture la sortie réelle d'une commande dans docs/preuves/<nom>.txt.
#
# Usage, depuis le dossier où la commande doit tourner (la racine du
# projet pour docker compose) :
#     scripts/capturer_preuve.sh <nom> '<commande>'
#
# Le fichier contient : la date et l'heure (Paris), l'invite du shell avec
# la commande, puis sa sortie (sortie standard et erreurs mêlées, dans
# l'ordre). Les avertissements « FERNET_KEY is not set » que docker compose
# répète à chaque appel sont retirés, et leur nombre est indiqué : ils ne
# disent rien de la commande (voir Q35). scripts/rendre_preuves.py
# transforme ensuite ce fichier en image.
set -uo pipefail

nom="$1"
commande="$2"
sortie="$(dirname "$(readlink -f "$0")")/../docs/preuves/${nom}.txt"

brut="$(bash -c "$commande" 2>&1)"
code=$?
masques=$(grep -c 'FERNET_KEY.* variable is not set' <<<"$brut")
{
  echo "# $(date '+%d/%m/%Y %H:%M:%S %Z') | code de sortie : ${code} | avertissements FERNET_KEY masqués : ${masques}"
  echo "$(whoami)@$(hostname):${PWD/#$HOME/\~}\$ ${commande}"
  grep -v 'FERNET_KEY.* variable is not set' <<<"$brut"
} > "$sortie"
echo "preuve écrite : docs/preuves/${nom}.txt (code ${code})"
