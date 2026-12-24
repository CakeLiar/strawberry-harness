#!/bin/sh
# Installs Strawberry in OpenCode and/or Claude Code. Works from a clone, or piped from curl,
# in which case it makes the clone first. Updates are pulled into that clone.
#
#   ./install.sh                 every app found on this computer
#   ./install.sh opencode        one app (or: claude, both)
#   ./install.sh uninstall       take it out again; your research is not touched
#
# STRAWBERRY_DIR changes where the clone goes (default: ~/.strawberry-harness)
set -eu

main() {
  url=https://github.com/CakeLiar/strawberry-harness.git
  dir=${STRAWBERRY_DIR:-$HOME/.strawberry-harness}
  what=${1:-found}
  case "$what" in
    found|opencode|claude|both|uninstall) ;;
    *) echo "usage: install.sh [opencode | claude | both | uninstall]"; exit 2 ;;
  esac
  command -v git >/dev/null 2>&1 || { echo "Strawberry needs git. Install it, then run this again."; exit 1; }
  python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' 2>/dev/null ||
    { echo "Strawberry needs Python 3.9 or later as python3. Install it, then run this again."; exit 1; }

  here=
  if [ -f "$0" ]; then here=$(cd "$(dirname "$0")" && pwd); fi
  if [ -z "$here" ] || [ ! -f "$here/strawberry-matrix/scripts/update.py" ]; then
    here=$dir
    if [ -d "$here/.git" ]; then
      [ "$what" = uninstall ] || git -C "$here" pull --quiet --ff-only
    elif [ -e "$here" ]; then
      echo "$here exists but is not a clone of Strawberry. Move it, or set STRAWBERRY_DIR."; exit 1
    elif [ "$what" = uninstall ]; then
      echo "Strawberry is not installed here."; exit 0
    else
      echo "Cloning into $here"
      git clone --quiet "$url" "$here"
    fi
  fi

  if [ "$what" = uninstall ]; then
    python3 "$here/strawberry-matrix/scripts/update.py" uninstall
    echo "The clone is still at $here. Delete it if you no longer want it."
    exit 0
  fi
  case "$what" in
    both) set -- opencode claude ;;
    found)
      set --
      if [ -d "$HOME/.config/opencode" ] || command -v opencode >/dev/null 2>&1; then set -- "$@" opencode; fi
      if [ -d "$HOME/.claude" ] || command -v claude >/dev/null 2>&1; then set -- "$@" claude; fi
      if [ $# -eq 0 ]; then
        echo "Found neither OpenCode nor Claude Code. Name one: install.sh opencode | claude | both"; exit 1
      fi ;;
    *) set -- "$what" ;;
  esac
  python3 "$here/strawberry-matrix/scripts/update.py" install "$@"
  echo "Done. Start a new session, then ask your agent to use strawberry-matrix."
}

main "$@"
