"""Path safety helpers.

All path decisions go through this module so symlink, ``..``, case and Unicode
edge cases are handled consistently.  Workspaces may legitimately live outside
the project, but they may never resolve onto the project root, an ancestor of
it, or protected project source.
"""

from __future__ import annotations

import os
import unicodedata
from pathlib import Path
from typing import Iterable, Optional

from .result import CommandError, ErrorCode


def normalize(path: str | os.PathLike[str]) -> str:
    return unicodedata.normalize("NFC", str(path))


def resolve(path: str | os.PathLike[str], *, base: Optional[Path] = None,
            strict: bool = False) -> Path:
    raw = Path(path).expanduser()
    if not raw.is_absolute() and base is not None:
        raw = base / raw
    try:
        return raw.resolve(strict=strict)
    except OSError as exc:
        raise CommandError(ErrorCode.INVALID_PATH, f"cannot resolve path: {path}: {exc}")


def is_relative_to(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


def is_same_or_ancestor(candidate: Path, target: Path) -> bool:
    """True when candidate is target or one of its ancestors."""
    return candidate == target or is_relative_to(target, candidate)


def require_inside(path: Path, root: Path, *, label: str = "path") -> Path:
    resolved_root = resolve(root, strict=False)
    resolved = resolve(path, strict=False)
    if not is_relative_to(resolved, resolved_root):
        raise CommandError(
            ErrorCode.FORBIDDEN_PATH,
            f"{label} escapes the project: {path}",
            remediation=[f"use a path inside {resolved_root}"],
        )
    return resolved


def require_project_relative(path: str | os.PathLike[str], root: Path,
                             *, label: str = "path") -> Path:
    candidate = Path(path)
    if candidate.is_absolute():
        raise CommandError(
            ErrorCode.INVALID_PATH,
            f"{label} must be project-relative: {path}",
        )
    if ".." in candidate.parts:
        raise CommandError(
            ErrorCode.INVALID_PATH,
            f"{label} must not contain '..': {path}",
        )
    return require_inside(candidate, root, label=label)


PROTECTED_PROJECT_DIRS = frozenset({
    ".trismind", "trismind", "abilities", "skills", "tools",
    "knowledge", "prompts", "test",
})


def workspace_path_allowed(path: Path, project_root: Path) -> bool:
    """Workspaces may be outside the project but never its root/ancestor/source.

    ``workspace new abilities`` would otherwise let the "clear and create"
    confirmation wipe the project's Abilities.  Managed source trees are
    therefore off limits even though they are ordinary subdirectories.
    """
    path = resolve(path)
    root = resolve(project_root)
    if is_same_or_ancestor(path, root):
        return False
    if is_relative_to(path, root):
        relative = path.relative_to(root)
        if relative.parts and relative.parts[0] in PROTECTED_PROJECT_DIRS:
            return False
    return True


def display_path(path: Path, project_root: Path) -> str:
    path = resolve(path)
    root = resolve(project_root)
    if is_relative_to(path, root):
        rel = path.relative_to(root)
        return str(rel) if str(rel) else "."
    return str(path)


def find_named_files(root: Path, name: str, *, limit: int = 2000) -> list[Path]:
    """Find project files whose basename equals ``name`` (sorted, bounded)."""
    if "/" in name or "\\" in name:
        return []
    matches: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            d for d in dirnames
            if d not in {".git", "__pycache__", ".venv", "node_modules", ".trismind"}
            and not d.startswith((".devkit-", ".build-", ".trismind-demo-"))
        )
        for filename in sorted(filenames):
            if filename == name:
                matches.append(Path(dirpath) / filename)
                if len(matches) >= limit:
                    return matches
    return matches


def ensure_unique_canonical(paths: Iterable[Path]) -> list[Path]:
    seen: set[str] = set()
    out: list[Path] = []
    for p in paths:
        key = normalize(resolve(p, strict=False))
        if key in seen:
            continue
        seen.add(key)
        out.append(p)
    return out


def safe_rmtree(path: Path, *, allowed_roots: Iterable[Path]) -> None:
    """Delete a tree only when it resolves inside one of the allowed roots."""
    resolved = resolve(path)
    roots = [resolve(r) for r in allowed_roots]
    if not any(is_relative_to(resolved, root) and resolved != root for root in roots):
        raise CommandError(
            ErrorCode.FORBIDDEN_PATH,
            f"refusing to delete outside managed roots: {path}",
        )
    import shutil

    shutil.rmtree(resolved)


def safe_unlink(path: Path, *, allowed_roots: Iterable[Path]) -> None:
    resolved = resolve(path)
    roots = [resolve(r) for r in allowed_roots]
    if not any(is_relative_to(resolved, root) and resolved != root for root in roots):
        raise CommandError(
            ErrorCode.FORBIDDEN_PATH,
            f"refusing to delete outside managed roots: {path}",
        )
    resolved.unlink()
