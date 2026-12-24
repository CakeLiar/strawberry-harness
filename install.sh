#!/bin/sh
# Copies the skill to OpenCode and/or Claude Code. Backs up what it replaces.
#   ./install.sh opencode | claude | both
set -eu
here=$(cd "$(dirname "$0")" && pwd)
put() {
  mkdir -p "$1"
  if [ -e "$1/strawberry-matrix" ]; then
    mkdir -p "$2"
    mv "$1/strawberry-matrix" "$2/strawberry-matrix.$(date +%Y%m%d%H%M%S)"
    echo "The old copy is in $2"
  fi
  cp -R "$here/strawberry-matrix" "$1/strawberry-matrix"
  echo "Installed $1/strawberry-matrix"
}
case "${1:-}" in
  opencode) put "$HOME/.config/opencode/skills" "$HOME/.config/opencode/skill-backups" ;;
  claude) put "$HOME/.claude/skills" "$HOME/.claude/skill-backups" ;;
  both) "$0" opencode; "$0" claude ;;
  *) echo "usage: ./install.sh opencode | claude | both"; exit 2 ;;
esac
