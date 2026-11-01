#!/usr/bin/env bash
# Build a shareable source release and wheel containing install.sh and trismind.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VERSION="$(sed -n 's/^version = "\(.*\)"/\1/p' "$ROOT/原型/pyproject.toml" | head -1)"
[ -n "$VERSION" ] || { echo "Cannot read version from 原型/pyproject.toml" >&2; exit 1; }

NAME="trismind-devkit-$VERSION"
RELEASE="$ROOT/dist/$NAME"
ARCHIVE="$ROOT/dist/$NAME.tar.gz"

command -v uv >/dev/null 2>&1 || {
    echo "uv is required to build the wheel. Install it from https://docs.astral.sh/uv/" >&2
    exit 1
}

echo "Building wheel $VERSION ..."
(cd "$ROOT/原型" && uv build --wheel --out-dir "$ROOT/dist")
WHEEL="$(ls "$ROOT/dist"/trismind_devkit-"$VERSION"-*.whl 2>/dev/null | head -1)"
[ -n "$WHEEL" ] && [ -f "$WHEEL" ] || { echo "Wheel was not produced." >&2; exit 1; }

rm -rf "$RELEASE" "$ARCHIVE"
mkdir -p "$RELEASE/docs" "$RELEASE/原型"

cp "$ROOT/install.sh" "$ROOT/uninstall.sh" "$RELEASE/"
cp -R "$ROOT/docs/." "$RELEASE/docs/"
cp "$ROOT/原型/pyproject.toml" "$ROOT/原型/requirements.txt" "$ROOT/原型/devkit_v04.py" "$ROOT/原型/README.md" "$RELEASE/原型/"
cp -R "$ROOT/原型/devkit" "$ROOT/原型/demo_projects" "$RELEASE/原型/"
cp "$WHEEL" "$RELEASE/"

# Keep the distribution source-only and small.
rm -rf "$RELEASE/原型/devkit/tests"
find "$RELEASE" -type d -name '__pycache__' -prune -exec rm -rf {} +
find "$RELEASE" -type d -name '.trismind' -prune -exec rm -rf {} +
find "$RELEASE" -type f -name '*.pyc' -delete

chmod +x "$RELEASE/install.sh" "$RELEASE/uninstall.sh"
tar -czf "$ARCHIVE" -C "$ROOT/dist" "$NAME"

echo "Built:"
echo "  $WHEEL"
echo "  $RELEASE"
echo "  $ARCHIVE"
