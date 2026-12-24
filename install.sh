#!/bin/sh
# Installs the skills in OpenCode and/or Claude Code, and remembers this clone for updates.
#   ./install.sh opencode | claude | both
set -eu
here=$(cd "$(dirname "$0")" && pwd)
case "${1:-}" in
  opencode|claude) set -- "$1" ;;
  both) set -- opencode claude ;;
  *) echo "usage: ./install.sh opencode | claude | both"; exit 2 ;;
esac
exec python3 "$here/strawberry-matrix/scripts/update.py" install "$@"
