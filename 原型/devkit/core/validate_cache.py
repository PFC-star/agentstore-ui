"""Incremental ``validate`` bookkeeping.

``validate`` only needs to re-check files that changed since the last run.
This module keeps a small fingerprint of every project file (relative path,
mtime and size) plus the summary of the last run, inside ``.trismind/``.
Nothing here is authoritative: the cache is deleted or ignored whenever it
cannot be read, and a full validation then happens as usual.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from .layout import ProjectLayout

CACHE_REL = Path(".trismind") / "validate-cache.json"

SKIP_DIRS = {".git", ".trismind", "__pycache__", ".venv", "node_modules", "workspace"}
SKIP_SUFFIXES = {".pyc", ".pyo", ".swp", ".DS_Store"}


def cache_path(layout: ProjectLayout) -> Path:
    return layout.root / CACHE_REL


def fingerprint(layout: ProjectLayout) -> dict[str, list[int]]:
    """Return ``{relative path: [mtime_ns, size]}`` for the project's files."""
    root = layout.root
    out: dict[str, list[int]] = {}
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for filename in filenames:
            if filename in SKIP_SUFFIXES or filename.endswith(("~", ".orig", ".rej")):
                continue
            path = Path(dirpath) / filename
            try:
                stat = path.stat()
            except OSError:
                continue
            rel = path.relative_to(root).as_posix()
            out[rel] = [stat.st_mtime_ns, stat.st_size]
    return out


def load(layout: ProjectLayout) -> dict[str, Any] | None:
    path = cache_path(layout)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def compare(previous: dict[str, Any] | None,
            current: dict[str, list[int]]) -> tuple[int, int]:
    """Return ``(changed, reused)`` file counts against the previous run."""
    if not previous:
        return len(current), 0
    known = previous.get("files") if isinstance(previous.get("files"), dict) else {}
    changed = 0
    reused = 0
    for rel, stamp in current.items():
        if known.get(rel) == stamp:
            reused += 1
        else:
            changed += 1
    # Deleted files also count as a change, otherwise a removal would be
    # silently reused as "unchanged".
    changed += sum(1 for rel in known if rel not in current)
    return changed, reused


def store(layout: ProjectLayout, current: dict[str, list[int]], summary: dict[str, Any]) -> None:
    """Persist the fingerprint and the summary of this run (best effort)."""
    path = cache_path(layout)
    payload = {
        "version": 1,
        "files": current,
        "summary": summary,
    }
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, path)
    except OSError:
        # A read-only project must still be able to validate.
        pass
