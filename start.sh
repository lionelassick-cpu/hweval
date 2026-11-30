#!/usr/bin/env bash
# hweval launcher.
#   ./start.sh            interactive menu (no knowledge of the CLI needed)
#   ./start.sh <command>  pass a command straight to the hweval CLI, e.g. ./start.sh doctor
#
# Everything stays on this machine: the script publishes nothing and installs nothing system-wide.
set -euo pipefail

cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")"
VENV=.venv

case "${HWEVAL_LANG:-${LC_ALL:-${LC_MESSAGES:-${LANG:-en}}}}" in
  de*) GERMAN=1 ;;
  *) GERMAN=0 ;;
esac
say() { if [ "$GERMAN" = 1 ]; then printf '%s\n' "$1"; else printf '%s\n' "$2"; fi; }

if [ ! -x "$VENV/bin/hweval" ]; then
  say "hweval ist noch nicht eingerichtet (keine Python-Umgebung in $VENV/)." \
      "hweval is not set up yet (no Python environment in $VENV/)."
  say "Die Einrichtung legt eine Umgebung im Projektordner an und lädt Python-Pakete per pip (ca. 350 MB). Nichts wird systemweit installiert." \
      "Setup creates an environment inside the project folder and downloads Python packages with pip (about 350 MB). Nothing is installed system-wide."
  if [ "$GERMAN" = 1 ]; then read -r -p "Jetzt einrichten? [j/N] " answer; else read -r -p "Set up now? [y/N] " answer; fi
  case "$answer" in
    j|J|y|Y) ;;
    *) say "Abgebrochen." "Cancelled."; exit 1 ;;
  esac
  if command -v uv >/dev/null 2>&1; then
    uv venv "$VENV"
    uv pip install --python "$VENV/bin/python" -e '.[science,pdf]'
  else
    python3 -m venv "$VENV"
    "$VENV/bin/pip" install -e '.[science,pdf]'
  fi
fi

if [ "$#" -gt 0 ]; then
  exec "$VENV/bin/hweval" "$@"
fi
exec "$VENV/bin/hweval" menu
