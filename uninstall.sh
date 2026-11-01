#!/usr/bin/env bash
# Remove the trismind command installed by install.sh.
set -euo pipefail

INSTALL_HOME="${TRISMIND_HOME:-$HOME/.local/share/trismind}"
BIN_DIR="${TRISMIND_BIN_DIR:-$HOME/.local/bin}"

if [ -L "$BIN_DIR/trismind" ] || [ -f "$BIN_DIR/trismind" ]; then
    rm -f "$BIN_DIR/trismind"
    echo "Removed $BIN_DIR/trismind"
fi
if [ -d "$INSTALL_HOME" ]; then
    rm -rf "$INSTALL_HOME"
    echo "Removed $INSTALL_HOME"
fi

echo "卸载完成。项目文件和 ~/.devkit_v04_state.json 未被删除。"
