#!/usr/bin/env bash
# Install the packaged trismind CLI into an isolated demo virtualenv.
#
#   ./deploy/demo/install-demo-package.sh
#
# This is the "upload/install the software package" step for the public demo:
# it never uses the developer's source venv and always installs the wheel from
# dist/.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
STATE="$ROOT/deploy/state"
VENV="$STATE/venv"
VERSION="$(sed -n 's/^version = "\(.*\)"/\1/p' "$ROOT/原型/pyproject.toml" | head -1)"
WHEEL="$(ls "$ROOT/dist"/trismind_devkit-"$VERSION"-*.whl 2>/dev/null | head -1)"

command -v uv >/dev/null 2>&1 || {
    echo "uv is required. Install it from https://docs.astral.sh/uv/" >&2
    exit 1
}
if [ -z "$WHEEL" ] || [ ! -f "$WHEEL" ]; then
    echo "Wheel not found. Run: bash scripts/build-release.sh" >&2
    exit 1
fi

mkdir -p "$STATE"
rm -rf "$VENV"
echo "Creating demo virtualenv: $VENV"
uv venv "$VENV" --python 3.12 >/dev/null
echo "Installing $(basename "$WHEEL")"
uv pip install --python "$VENV/bin/python" "$WHEEL" >/dev/null

"$VENV/bin/trismind" --version
echo "Installed: $VENV/bin/trismind"
