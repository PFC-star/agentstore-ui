#!/usr/bin/env bash
# Build the DevKit product manual into deploy/dist/docs.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV="$ROOT/deploy/.venv"
BUILD="$ROOT/deploy/.build"
SRC="$BUILD/docs-src"
SITE="$ROOT/deploy/dist/docs"
VERSION="$(sed -n 's/^version = "\(.*\)"/\1/p' "$ROOT/原型/pyproject.toml" | head -1)"
WHEEL="$ROOT/dist/trismind_devkit-$VERSION-py3-none-any.whl"
ARCHIVE="$ROOT/dist/trismind-devkit-$VERSION.tar.gz"

if [ ! -x "$VENV/bin/mkdocs" ]; then
  echo "缺少构建环境。请先执行："
  echo "  uv venv deploy/.venv --python 3.13"
  echo "  uv pip install --python deploy/.venv/bin/python 'mkdocs-material>=9.6'"
  exit 1
fi
if [ ! -f "$WHEEL" ] || [ ! -f "$ARCHIVE" ]; then
  echo "缺少软件包产物。请先执行: bash scripts/build-release.sh" >&2
  exit 1
fi

rm -rf "$SRC" "$SITE"
mkdir -p "$SRC"

# The public manual keeps Chapter 4. Resources stay as hidden reference pages
# so links from the CLI chapter continue to resolve.
cp -R "$ROOT/docs/cli" "$ROOT/docs/resources" "$SRC/"
cp "$ROOT/deploy/docs/home.md" "$SRC/index.md"
cp "$ROOT/deploy/docs/download.md" "$SRC/download.md"
cp -R "$ROOT/deploy/docs/assets" "$SRC/assets"

# Publish the installable package and checksums alongside the docs.
mkdir -p "$SRC/download"
cp "$WHEEL" "$ARCHIVE" "$SRC/download/"
(
  cd "$SRC/download"
  shasum -a 256 "$(basename "$WHEEL")" "$(basename "$ARCHIVE")" > SHA256SUMS
)

"$VENV/bin/mkdocs" build -f "$ROOT/deploy/docs/mkdocs.yml" --clean
echo "built: $SITE"
echo "package: $WHEEL"
