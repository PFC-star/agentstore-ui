#!/usr/bin/env bash
# TrisMind DevKit installer (macOS / Linux / WSL).
#
# Install from a local checkout:
#   cd /path/to/agentstore-ui
#   bash install.sh
#
# Install from a hosted repository:
#   TRISMIND_REPO_URL=https://github.com/your-org/agentstore-ui.git \
#     bash install.sh
#
# Optional environment variables:
#   TRISMIND_HOME        install directory (default: ~/.local/share/trismind)
#   TRISMIND_BIN_DIR     command symlink directory (default: ~/.local/bin)
#   TRISMIND_SOURCE      local project directory or wheel path
#   TRISMIND_REPO_URL    git URL used when no local source is available
#   TRISMIND_PYTHON      Python version for uv (default: 3.12)
#   TRISMIND_FORCE=1     recreate the virtual environment
set -euo pipefail

INSTALL_HOME="${TRISMIND_HOME:-$HOME/.local/share/trismind}"
BIN_DIR="${TRISMIND_BIN_DIR:-$HOME/.local/bin}"
VENV="$INSTALL_HOME/venv"
TRISMIND_SOURCE="${TRISMIND_SOURCE:-}"
TRISMIND_REPO_URL="${TRISMIND_REPO_URL:-}"
TRISMIND_PYTHON="${TRISMIND_PYTHON:-3.12}"

log() { printf '  %s\n' "$*"; }
fail() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
need_cmd() { command -v "$1" >/dev/null 2>&1; }

TMP_DIR=""
cleanup() {
    if [ -n "$TMP_DIR" ] && [ -d "$TMP_DIR" ]; then
        rm -rf "$TMP_DIR"
    fi
}
trap cleanup EXIT

SOURCE="$TRISMIND_SOURCE"
if [ -z "$SOURCE" ]; then
    SCRIPT_PATH="${BASH_SOURCE[0]:-}"
    if [ -n "$SCRIPT_PATH" ] && [ -f "$SCRIPT_PATH" ]; then
        SCRIPT_DIR="$(cd "$(dirname "$SCRIPT_PATH")" && pwd)"
    else
        SCRIPT_DIR="$(pwd)"
    fi
    if [ -f "$SCRIPT_DIR/原型/pyproject.toml" ]; then
        SOURCE="$SCRIPT_DIR/原型"
    elif [ -f "$SCRIPT_DIR/pyproject.toml" ] && [ -d "$SCRIPT_DIR/devkit" ]; then
        SOURCE="$SCRIPT_DIR"
    elif [ -n "$TRISMIND_REPO_URL" ]; then
        need_cmd git || fail "git is required to install from TRISMIND_REPO_URL."
        TMP_DIR="$(mktemp -d)"
        log "Cloning repository..."
        git clone --depth 1 "$TRISMIND_REPO_URL" "$TMP_DIR/repo"
        SOURCE="$TMP_DIR/repo/原型"
    else
        fail "找不到源码。请在仓库根目录执行 bash install.sh，或设置 TRISMIND_SOURCE / TRISMIND_REPO_URL。"
    fi
fi

[ -e "$SOURCE" ] || fail "Source not found: $SOURCE"
if [ -d "$SOURCE" ] && [ -f "$SOURCE/原型/pyproject.toml" ]; then
    SOURCE="$SOURCE/原型"
fi
if [ -d "$SOURCE" ]; then
    SOURCE="$(cd "$SOURCE" && pwd)"
fi

echo "TrisMind DevKit installer"
log "source:  $SOURCE"
log "home:    $INSTALL_HOME"
log "command: $BIN_DIR/trismind"

mkdir -p "$INSTALL_HOME" "$BIN_DIR"

if [ "${TRISMIND_FORCE:-0}" = "1" ] || [ ! -x "$VENV/bin/python" ]; then
    rm -rf "$VENV"
    if need_cmd uv; then
        log "Creating virtualenv with uv..."
        uv venv "$VENV" --python "$TRISMIND_PYTHON"
    else
        need_cmd python3 || fail "python3 or uv is required."
        log "Creating virtualenv with python3..."
        python3 -m venv "$VENV"
    fi
else
    log "Reusing existing virtualenv."
fi

if need_cmd uv; then
    log "Installing trismind-devkit (uv)..."
    uv pip install --python "$VENV/bin/python" --upgrade "$SOURCE"
else
    log "Installing trismind-devkit (pip)..."
    "$VENV/bin/python" -m pip install --upgrade pip >/dev/null
    "$VENV/bin/python" -m pip install --upgrade "$SOURCE"
fi

[ -x "$VENV/bin/trismind" ] || fail "安装完成但未生成 trismind 命令，请检查构建日志。"
ln -sf "$VENV/bin/trismind" "$BIN_DIR/trismind"

VERSION_OUTPUT="$("$VENV/bin/trismind" --version 2>&1 || true)"
echo
echo "安装完成：$VERSION_OUTPUT"
echo
echo "命令位置：$BIN_DIR/trismind"
case ":$PATH:" in
    *":$BIN_DIR:"*) ;;
    *)
        echo "当前 PATH 中没有 ${BIN_DIR}，请把下面一行加入 ~/.zshrc 或 ~/.bashrc："
        echo "  export PATH=\"$BIN_DIR:\$PATH\""
        ;;
esac
echo
echo "开始使用："
echo "  mkdir -p ~/agents/travel-demo && cd ~/agents/travel-demo"
echo "  trismind demo                       # 在当前空目录生成旅游攻略 Demo"
echo "  mkdir -p ~/agents/my-agent && cd ~/agents/my-agent"
echo "  trismind                            # 空目录会自动生成最小项目"
echo
echo "升级：trismind upgrade（或重新执行 install.sh）"
echo "卸载：bash uninstall.sh"
