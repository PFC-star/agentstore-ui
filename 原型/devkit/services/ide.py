"""External editor/IDE integration services.

The IDE service is intentionally small: it detects a handful of well-known
editors on ``PATH``, resolves which one to use (project preference, ``VISUAL``,
``EDITOR``, then the first installed supported editor), resolves project files
safely, and launches the editor without going through a shell.

Preferences are local state only.  Nothing here reads or writes project source
files or configuration as part of choosing an IDE.
"""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
from pathlib import Path
from typing import Any

from ..core.layout import ProjectLayout
from ..core.paths import (
    display_path,
    is_relative_to,
    normalize,
    resolve as resolve_path,
)
from ..core.result import CommandError, ErrorCode

# Ordered as the spec lists them; order is also the "first installed" fallback.
SUPPORTED_IDES: tuple[tuple[str, str], ...] = (
    ("code", "Visual Studio Code"),
    ("cursor", "Cursor"),
    ("zed", "Zed"),
    ("subl", "Sublime Text"),
    ("nvim", "Neovim"),
    ("vim", "Vim"),
)

CONNECTION_NOT_CONNECTED = "not_connected"

# Friendly aliases accepted by ``set_preference`` in addition to command/label.
_SUPPORTED_ALIASES = {
    "vscode": "code",
    "vs code": "code",
    "sublime": "subl",
    "sublime text": "subl",
    "neovim": "nvim",
}

# Keep launched processes alive until they exit so Popen does not emit a
# ResourceWarning when an editor is still starting up.
_LAUNCHED: list[subprocess.Popen[Any]] = []


# ---------------------------------------------------------------------------
# Detection and command helpers
# ---------------------------------------------------------------------------

def detect_available() -> list[dict[str, Any]]:
    """Return every supported editor with its PATH availability."""
    return [
        {
            "name": label,
            "command": command,
            "available": shutil.which(command) is not None,
        }
        for command, label in SUPPORTED_IDES
    ]


def _split_command(command: str) -> list[str]:
    try:
        return shlex.split(command)
    except ValueError:
        return []


def _executable(command: str) -> str:
    """Return the executable path for ``command`` or an empty string."""
    parts = _split_command(str(command or "").strip())
    if not parts:
        return ""
    exe = parts[0]
    if "/" in exe or os.sep in exe or exe.startswith("~") or exe.startswith("."):
        path = Path(exe).expanduser()
        if path.is_file() and os.access(path, os.X_OK):
            return str(path)
        return ""
    return shutil.which(exe) or ""


def _match_supported(value: str) -> tuple[str, str] | None:
    """Match a preference value by command or friendly name (case-insensitive)."""
    text = value.strip().lower()
    if text in _SUPPORTED_ALIASES:
        command = _SUPPORTED_ALIASES[text]
        for supported_command, label in SUPPORTED_IDES:
            if supported_command == command:
                return command, label
    for command, label in SUPPORTED_IDES:
        if text in (command.lower(), label.lower()):
            return command, label
    return None


def _project_key(project_path: str | os.PathLike[str] | None,
                 layout: ProjectLayout | None = None) -> tuple[str, Path]:
    if project_path:
        root = resolve_path(project_path, strict=False)
    elif layout is not None:
        root = resolve_path(layout.root, strict=False)
    else:
        root = resolve_path(Path.cwd(), strict=False)
    return normalize(root), root


def _resolved(command: str, source: str, *, name: str = "",
              candidates: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    return {
        "command": command,
        "source": source,
        "available": bool(_executable(command)) if command else False,
        "connection": CONNECTION_NOT_CONNECTED,
        "candidates": candidates if candidates is not None else detect_available(),
    }


# ---------------------------------------------------------------------------
# Preferences
# ---------------------------------------------------------------------------

def set_preference(preferences: dict[str, str], project_path: str | os.PathLike[str],
                   name: str) -> dict[str, Any]:
    """Remember an IDE for one project in local preferences only."""
    key, _ = _project_key(project_path)
    value = str(name or "").strip()
    if not value:
        raise CommandError(ErrorCode.INVALID_VALUE, "IDE name is required")
    if _match_supported(value) is None and not _executable(value):
        supported = ", ".join(command for command, _ in SUPPORTED_IDES)
        raise CommandError(
            ErrorCode.INVALID_VALUE,
            f"unsupported IDE: {name}",
            remediation=[f"choose one of: {supported}"],
        )

    updated = dict(preferences)
    updated[key] = value
    preferences.clear()
    preferences.update(updated)
    return {"project": key, "ide": value}


# ---------------------------------------------------------------------------
# Resolution
# ---------------------------------------------------------------------------

def resolve(layout: ProjectLayout, preferences: dict[str, str],
            project_path: str | os.PathLike[str]) -> dict[str, Any]:
    """Choose the IDE for ``project_path`` following the documented precedence."""
    candidates = detect_available()
    key, _ = _project_key(project_path, layout)

    preference = str(preferences.get(key) or "").strip()
    if preference:
        matched = _match_supported(preference)
        if matched is not None:
            command, name = matched
            return _resolved(command, "project", name=name, candidates=candidates)
        # A manually configured command still wins; availability is reported.
        return _resolved(preference, "project", candidates=candidates)

    for variable in ("VISUAL", "EDITOR"):
        raw = str(os.environ.get(variable) or "").strip()
        if raw and _executable(raw):
            return _resolved(raw, variable, candidates=candidates)

    # Step 4 is "currently running supported IDE".  There is no portable way to
    # detect that from a CLI, so this step deliberately resolves to nothing.

    for candidate in candidates:
        if candidate["available"]:
            return _resolved(candidate["command"], "installed", name=candidate["name"],
                             candidates=candidates)

    return _resolved("", "none", candidates=candidates)


def status(layout: ProjectLayout, preferences: dict[str, str],
           project_path: str | os.PathLike[str]) -> dict[str, Any]:
    """Return the current IDE, its source, connection state and alternatives."""
    result = resolve(layout, preferences, project_path)
    key, _ = _project_key(project_path, layout)
    result["project"] = key
    command = result["command"]
    current = command
    if command:
        executable_name = Path(_split_command(command)[0]).name if _split_command(command) else ""
        for candidate in result["candidates"]:
            if candidate["command"] in (command, executable_name):
                current = candidate["name"]
                break
    result["current"] = current
    result["others"] = [
        candidate for candidate in result["candidates"]
        if candidate["available"] and candidate["command"] != result["command"]
    ]
    return result


# ---------------------------------------------------------------------------
# File resolution
# ---------------------------------------------------------------------------

def resource_targets(layout: ProjectLayout) -> list[tuple[str, str]]:
    targets: list[tuple[str, str]] = [
        ("config", "Open trismind/config.yaml"),
        ("policy", "Open trismind/policy.yaml"),
        ("instructions", "Open instructions/system.md"),
    ]
    for ability in layout.ability_ids():
        targets.append((f"ability.{ability}", "Open this Ability's ability.yaml"))
        for node in layout.node_ids(ability):
            targets.append((f"ability.{ability}.node.{node}", "Open this Node's node.yaml"))
    targets.extend((f"skill.{name}", "Open this Skill's SKILL.md") for name in layout.skill_names())
    targets.extend((f"tool.{name}", "Open this Tool's tool.py") for name in layout.tool_names())
    targets.extend((f"mcp.{name}", "Open this MCP server's config.yaml") for name in layout.mcp_names())
    targets.extend((f"knowledge.{name}", "Open this Knowledge's retrieval.yaml") for name in layout.knowledge_names())
    targets.extend((f"test.{name}", "Open this test case") for name in layout.test_case_ids())
    return targets


def resolve_target(layout: ProjectLayout, target: str) -> dict[str, Any]:
    value = str(target or "").strip()
    fixed = {
        "config": layout.config_path,
        "policy": layout.policy_path,
        "instructions": layout.instructions_path,
    }
    path = fixed.get(value)
    if path is None and value.startswith("ability.") and ".node." in value:
        ability, node = value[len("ability."):].split(".node.", 1)
        path = layout.node_yaml(ability, node)
    elif path is None and value.startswith("ability."):
        path = layout.ability_yaml(value[len("ability."):])
    elif path is None and value.startswith("skill."):
        path = layout.skill_md(value[len("skill."):])
    elif path is None and value.startswith("tool."):
        path = layout.tool_py(value[len("tool."):])
    elif path is None and value.startswith("mcp."):
        path = layout.mcp_config(value[len("mcp."):])
    elif path is None and value.startswith("knowledge."):
        path = layout.knowledge_retrieval(value[len("knowledge."):])
    elif path is None and value.startswith("test."):
        path = layout.test_case_path(value[len("test."):])
    if path is None or not path.is_file():
        available = ", ".join(item[0] for item in resource_targets(layout))
        raise CommandError(
            ErrorCode.NOT_FOUND,
            f"unknown IDE target: {value or '(empty)'}",
            remediation=[f"available: {available}"],
        )
    return {"target": value, "path": display_path(path, layout.root), "absolute": str(path)}

def _inside(path: Path, root: Path) -> bool:
    return is_relative_to(path, root)


def fuzzy_search_files(root: Path, query: str, *, limit: int = 50) -> list[Path]:
    """Fuzzy-match project files by relative path or basename."""
    import os

    from ..core.text import fuzzy_score

    root = resolve_path(root, strict=False)
    scored: list[tuple[int, str, Path]] = []
    skipped = {".git", "__pycache__", ".venv", "venv", "node_modules", ".trismind"}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            d for d in dirnames
            if d not in skipped and not d.startswith((".devkit-", ".build-"))
        )
        for filename in sorted(filenames):
            if filename.startswith("."):
                continue
            path = Path(dirpath) / filename
            relative = path.relative_to(root).as_posix()
            scores = [fuzzy_score(query, relative), fuzzy_score(query, filename)]
            best = max((score for score in scores if score is not None), default=None)
            if best is None:
                continue
            scored.append((best, relative, path))
            if len(scored) >= limit * 4:
                break
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [path for _, _, path in scored[:limit]]


def resolve_file(layout: ProjectLayout, target: str) -> dict[str, Any]:
    """Resolve a project-relative path, an absolute path or a fuzzy query.

    Queries without a path separator are fuzzy-matched against every project
    file's relative path.  One hit returns ``{"path", "absolute"}``; several
    hits return ``{"multiple": [...]}`` for the caller's selector.  Paths that
    escape the project are rejected.
    """
    raw = str(target or "").strip()
    if not raw:
        raise CommandError(ErrorCode.INVALID_INPUT, "file path is required")

    root = resolve_path(layout.root, strict=False)
    requested = Path(raw).expanduser()
    is_bare = not requested.is_absolute() and "/" not in raw and "\\" not in raw

    if is_bare:
        matches = fuzzy_search_files(root, raw)
        if not matches:
            raise CommandError(
                ErrorCode.NOT_FOUND,
                f"file not found in project: {raw}",
            )
        if len(matches) > 1:
            return {"multiple": [str(path) for path in matches]}
        found = resolve_path(matches[0], strict=False)
        if not _inside(found, root):
            raise CommandError(
                ErrorCode.FORBIDDEN_PATH,
                f"file escapes the project: {raw}",
            )
        return {"path": display_path(found, root), "absolute": str(found)}

    candidate = requested if requested.is_absolute() else root / requested
    found = resolve_path(candidate, strict=False)
    if not _inside(found, root):
        raise CommandError(
            ErrorCode.FORBIDDEN_PATH,
            f"file escapes the project: {raw}",
            remediation=[f"use a path inside {root}"],
        )
    if not found.exists() or not found.is_file():
        raise CommandError(ErrorCode.NOT_FOUND, f"file not found: {display_path(found, root)}")
    return {"path": display_path(found, root), "absolute": str(found)}


# ---------------------------------------------------------------------------
# Launch
# ---------------------------------------------------------------------------

def open_file(command: str, path: str | os.PathLike[str]) -> dict[str, Any]:
    """Launch ``command`` for ``path`` without a shell."""
    parts = _split_command(str(command or "").strip())
    if not parts:
        raise CommandError(ErrorCode.NOT_FOUND, "no editor command is available")

    executable = _executable(command)
    if not executable:
        raise CommandError(
            ErrorCode.NOT_FOUND,
            f"editor not found: {parts[0]}",
            remediation=["install the editor or choose another one"],
        )

    argv = [*parts, str(path)]
    try:
        proc = subprocess.Popen(argv, shell=False)
    except OSError as exc:
        raise CommandError(
            ErrorCode.NOT_FOUND,
            f"cannot launch {parts[0]}: {exc}",
        )
    _LAUNCHED[:] = [item for item in _LAUNCHED if item.poll() is None]
    _LAUNCHED.append(proc)
    return {
        "command": command,
        "launched": argv,
        "path": str(path),
        "pid": proc.pid,
    }


__all__ = [
    "SUPPORTED_IDES",
    "detect_available",
    "fuzzy_search_files",
    "open_file",
    "resolve",
    "resolve_file",
    "set_preference",
    "status",
]
