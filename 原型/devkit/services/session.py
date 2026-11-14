"""Session registry services.

A session records a name, the workspace it is bound to, the last user input and
the last time it was touched.  Binding is immutable: to move work to another
workspace a new session is created.  Deleting a session never touches the
workspace or its files.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Callable

from ..core.layout import ProjectLayout
from ..core.paths import resolve
from ..core.result import CommandError, ErrorCode
from ..core.text import is_resource_id
from .base import belongs_to_project

Store = dict[str, dict[str, Any]]
Save = Callable[[], None]

_TIME_FORMAT = "%Y-%m-%d %H:%M"


def _replace_store(store: Store, updated: Store) -> None:
    store.clear()
    store.update(updated)


def _now() -> str:
    return time.strftime(_TIME_FORMAT)


def resolve_key(sessions: Store, value: str) -> str:
    """Resolve a session name, integer id or ``sess_`` code."""
    text = str(value or "").strip()
    if not text:
        raise CommandError(ErrorCode.NOT_FOUND, "Session not found: (empty)")
    if text in sessions:
        return text
    by_name = [key for key, record in sessions.items()
               if str(record.get("name") or "") == text]
    if len(by_name) == 1:
        return by_name[0]
    by_id = [key for key, record in sessions.items()
             if str(record.get("id") or "") == text]
    if len(by_id) == 1:
        return by_id[0]
    raise CommandError(ErrorCode.NOT_FOUND, f"Session not found: {value}")


def _next_session_number(sessions: Store) -> int:
    """Next 1-based number used to build the ``sess_`` system code."""
    numbers: list[int] = []
    for key, record in sessions.items():
        suffix = str(key).rsplit("_", 1)[-1]
        if suffix.isdigit():
            numbers.append(int(suffix))
            continue
        value = record.get("id") if isinstance(record, dict) else None
        if isinstance(value, int) and not isinstance(value, bool):
            numbers.append(value + 1)
    return max(numbers or [0]) + 1


def _next_session_id(sessions: Store) -> str:
    return f"sess_{_next_session_number(sessions):03d}"


def _workspace_record(workspaces: Store, value: str) -> tuple[str, dict[str, Any]]:
    """Resolve a workspace name/id/code to its store key and record."""
    from .workspace import resolve_key as resolve_workspace_key

    key = resolve_workspace_key(workspaces, value)
    return key, workspaces[key]


def _workspace_path(layout: ProjectLayout, record: dict[str, Any]) -> Path | None:
    raw = str(record.get("path") or "")
    if not raw:
        return None
    path = Path(raw).expanduser()
    if not path.is_absolute():
        base = Path(str(record.get("project_path") or layout.root)).expanduser()
        path = base / path
    return resolve(path, strict=False)


def _validate_session_name(name: str) -> str:
    """Session names follow the same rule as workspace names."""
    text = str(name or "").strip()
    if not is_resource_id(text):
        raise CommandError(
            ErrorCode.INVALID_VALUE,
            f"invalid session name: {name}",
            remediation=[
                "start with a lowercase letter and use only lowercase letters, "
                "digits and underscores",
            ],
        )
    return text


def _latest_workspace(workspaces: Store) -> str:
    """Pick the most recently created workspace (the picker's default)."""
    if not workspaces:
        return ""
    # ``created`` is a sortable "YYYY-MM-DD HH:MM" string; fall back to ids.
    return max(workspaces, key=lambda ws_id: (str(workspaces[ws_id].get("created") or ""), ws_id))


def _project_workspaces(layout: ProjectLayout, workspaces: Store) -> Store:
    """Every registered workspace, whichever project created it.

    Workspaces are machine-wide: a session in this project may bind a
    workspace that another project created.
    """
    return dict(workspaces)


def _binding_error(ws_id: str, path: Path | None) -> CommandError:
    where = str(path) if path is not None else "(no path)"
    return CommandError(
        ErrorCode.PRECONDITION,
        f"workspace {ws_id} is not available: {where}",
        remediation=["workspace → new"],
    )


# ---------------------------------------------------------------------------
# Listing
# ---------------------------------------------------------------------------

def list_sessions(sessions: Store, layout: ProjectLayout | None = None) -> list[dict[str, Any]]:
    """Return session summaries sorted by id, scoped to one project."""
    out: list[dict[str, Any]] = []
    for sid in sorted(sessions):
        record = sessions[sid]
        if layout is not None and not belongs_to_project(record, layout):
            continue
        out.append({
            "id": sid,
            "number": record.get("id"),
            "name": str(record.get("name") or sid),
            "workspace": str(record.get("workspace") or ""),
            "workspace_name": str(record.get("workspace_name") or ""),
            "last_input": str(record.get("last_input") or ""),
            "modified": str(record.get("modified") or ""),
            "status": str(record.get("status") or "idle"),
        })
    return out


# ---------------------------------------------------------------------------
# Creation
# ---------------------------------------------------------------------------

def create_session(layout: ProjectLayout, sessions: Store, workspaces: Store,
                   save: Save, name: str = "",
                   workspace: str = "") -> dict[str, Any]:
    """Create a session bound to an existing workspace.

    ``workspace`` accepts a workspace name, integer id or ``ws_`` code.  When
    omitted the most recently created workspace is used, matching the picker's
    default.  Session names are unique: a duplicate reports
    ``duplicate_name`` so the interactive layer can ask again.
    """
    project_workspaces = _project_workspaces(layout, workspaces)
    if not project_workspaces:
        raise CommandError(
            ErrorCode.PRECONDITION,
            "no workspace is available for a new session",
            remediation=["workspace → new"],
        )

    requested = str(workspace or "").strip()
    if requested:
        try:
            requested, record = _workspace_record(project_workspaces, requested)
        except CommandError:
            raise CommandError(
                ErrorCode.PRECONDITION,
                f"Workspace not found: {workspace}",
                remediation=["workspace → new"],
            )
    else:
        requested = _latest_workspace(project_workspaces)
        record = project_workspaces[requested]

    path = _workspace_path(layout, record)
    if path is None or not path.is_dir():
        raise _binding_error(requested, path)

    number = _next_session_number(sessions)
    sess_id = f"sess_{number:03d}"
    # A missing name falls back to the system code, exactly like workspaces.
    display = _validate_session_name(name) if name and name.strip() else sess_id
    for other in sessions.values():
        if str(other.get("name") or "") == display:
            raise CommandError(
                ErrorCode.DUPLICATE_NAME,
                f"session name already exists: {display}",
            )
    now = _now()
    record_out = {
        "id": number - 1,
        "project": layout.root.name,
        "project_path": str(layout.root),
        "name": display,
        "workspace": requested,
        "workspace_name": str(record.get("name") or requested),
        "last_input": "",
        "modified": now,
        "status": "idle",
    }

    updated = dict(sessions)
    updated[sess_id] = record_out
    _replace_store(sessions, updated)
    save()
    return {**record_out, "id": sess_id, "number": number - 1,
            "name_defaulted": not str(name or "").strip()}


# ---------------------------------------------------------------------------
# Mutation
# ---------------------------------------------------------------------------

def delete_session(sessions: Store, save: Save, session_id: str,
                   running_session: str = "",
                   layout: ProjectLayout | None = None) -> dict[str, Any]:
    """Delete a session record unless it is currently running."""
    session_id = resolve_key(sessions, session_id)
    record = sessions.get(session_id)
    if record is None:
        raise CommandError(ErrorCode.NOT_FOUND, f"Session not found: {session_id}")
    if layout is not None and not belongs_to_project(record, layout):
        raise CommandError(ErrorCode.NOT_FOUND, f"Session not found: {session_id}")
    if session_id == running_session or str(record.get("status") or "").lower() == "running":
        raise CommandError(
            ErrorCode.RUNNING,
            f"session {session_id} is still running",
            remediation=["stop the run before deleting this session"],
        )

    updated = {key: value for key, value in sessions.items() if key != session_id}
    _replace_store(sessions, updated)
    save()
    return {
        "session": session_id,
        "workspace": str(record.get("workspace") or ""),
        "deleted": True,
    }


def rename_session(sessions: Store, save: Save, session_id: str,
                   new_name: str) -> dict[str, Any]:
    """Rename a session record (names are unique)."""
    session_id = resolve_key(sessions, session_id)
    name = str(new_name or "").strip()
    if not name:
        raise CommandError(ErrorCode.INVALID_VALUE, "session name is required")
    _validate_session_name(name)
    for key, record in sessions.items():
        if key != session_id and str(record.get("name") or "") == name:
            raise CommandError(
                ErrorCode.DUPLICATE_NAME,
                f"session name already exists: {name}",
            )
    record = dict(sessions[session_id])
    previous = str(record.get("name") or "")
    record["name"] = name
    updated = dict(sessions)
    updated[session_id] = record
    _replace_store(sessions, updated)
    save()
    return {"id": session_id, "previous": previous, "name": name}


def touch_session(sessions: Store, save: Save, session_id: str,
                  last_input: str) -> dict[str, Any]:
    """Record the latest user input and refresh the modified timestamp."""
    session_id = resolve_key(sessions, session_id)
    record = sessions.get(session_id)
    if record is None:
        raise CommandError(ErrorCode.NOT_FOUND, f"Session not found: {session_id}")

    updated_record = dict(record)
    updated_record["last_input"] = str(last_input)
    updated_record["modified"] = _now()
    updated = dict(sessions)
    updated[session_id] = updated_record
    _replace_store(sessions, updated)
    save()
    return {"id": session_id, **updated_record}


__all__ = [
    "create_session",
    "delete_session",
    "list_sessions",
    "rename_session",
    "resolve_key",
    "touch_session",
]
