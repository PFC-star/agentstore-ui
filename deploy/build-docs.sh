#!/usr/bin/env bash
# Build the public DevKit site: install page + Chapter 4 (4.1-4.5) only.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV="$ROOT/deploy/.venv"
BUILD="$ROOT/deploy/.build"
SRC="$BUILD/docs-src"
SITE="$ROOT/deploy/dist/docs"
VERSION="$(sed -n 's/^version = "\(.*\)"/\1/p' "$ROOT/原型/pyproject.toml" | head -1)"
WHEEL="$ROOT/dist/trismind_devkit-$VERSION-py3-none-any.whl"

if [ ! -x "$VENV/bin/mkdocs" ]; then
  echo "缺少构建环境。请先执行："
  echo "  uv venv deploy/.venv --python 3.13"
  echo "  uv pip install --python deploy/.venv/bin/python 'mkdocs-material>=9.6'"
  exit 1
fi
if [ ! -f "$WHEEL" ]; then
  echo "缺少 wheel。请先执行: bash scripts/build-release.sh" >&2
  exit 1
fi

rm -rf "$SRC" "$SITE"
mkdir -p "$SRC"

# Only Chapter 4 (4.1-4.5) is published.
cp -R "$ROOT/docs/cli" "$SRC/cli"
rm -f "$SRC/cli/4-6-run.md" "$SRC/cli/4-7-troubleshooting.md" "$SRC/cli/install.md"

# The removed pages and resource reference pages must not leave 404 links in 4.1-4.5.
python3 - "$SRC/cli" <<'PY'
import pathlib
import re
import sys

cli = pathlib.Path(sys.argv[1])
removed = ("4-6-run.md", "4-7-troubleshooting.md", "../resources/")
link = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")

for page in sorted(cli.glob("4-[1-5]-*.md")):
    text = page.read_text(encoding="utf-8")

    def keep_label(match):
        label, target = match.group(1), match.group(2)
        return label if any(token in target for token in removed) else match.group(0)

    page.write_text(link.sub(keep_label, text), encoding="utf-8")
PY

# The install page is also the site home.
cp "$ROOT/deploy/docs/install.md" "$SRC/index.md"
cp -R "$ROOT/deploy/docs/assets" "$SRC/assets"

# Host only the wheel used by the install page.
mkdir -p "$SRC/download"
cp "$WHEEL" "$SRC/download/"
(
  cd "$SRC/download"
  shasum -a 256 "$(basename "$WHEEL")" > SHA256SUMS
)

"$VENV/bin/mkdocs" build -f "$ROOT/deploy/docs/mkdocs.yml" --clean
echo "built: $SITE"
echo "package: $WHEEL"
