"""Workspace lifecycle services.

Workspaces are directories an Agent may read and write.  They can live inside
the project or anywhere else on disk, but never on the project root (or one of
its ancestors).  Version history is plain Git: snapshots are commits in a
repository owned by the workspace itself.

The service layer deliberately takes plain ``dict`` stores and a ``save``
callable instead of :class:`devkit.state.AppState`.  That keeps it usable from
the command layer, tests and any future UI without coupling it to the terminal
application.

Nothing in this module deletes a workspace directory.  ``delete_workspace``
only removes registry records; the files on disk always stay where they are.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Callable

from ..core.layout import ProjectLayout
from ..core.paths import (
    display_path,
    normalize,
    resolve,
    workspace_path_allowed,
)
from ..core.result import CommandError, ErrorCode
from ..core.text import is_resource_id

Store = dict[str, dict[str, Any]]
Save = Callable[[], None]

_TIME_FORMAT = "%Y-%m-%d %H:%M"


# ---------------------------------------------------------------------------
# Store and path helpers
# ---------------------------------------------------------------------------

def _replace_store(store: Store, updated: Store) -> None:
    """Swap a store's contents in one step (caller still owns ``store``)."""
    store.clear()
    store.update(updated)


def _workspace_abs(layout: ProjectLayout, record: dict[str, Any] | str | Path) -> Path:
    raw = record.get("path", "") if isinstance(record, dict) else record
    if not raw:
        raise CommandError(ErrorCode.INVALID_PATH, "workspace has no path")
    path = Path(str(raw)).expanduser()
    if not path.is_absolute():
        base = layout.root
        if isinstance(record, dict) and record.get("project_path"):
            base = Path(str(record["project_path"])).expanduser()
        path = base / path
    return resolve(path, strict=False)


def _display(layout: ProjectLayout, path: Path) -> str:
    return display_path(path, layout.root)


def resolve_key(workspaces: Store, value: str) -> str:
    """Resolve a user-supplied workspace name, integer id or ``ws_`` code."""
    text = str(value or "").strip()
    if not text:
        raise CommandError(ErrorCode.NOT_FOUND, "Workspace not found: (empty)")
    if text in workspaces:
        return text
    by_name = [key for key, record in workspaces.items()
               if str(record.get("name") or "") == text]
    if len(by_name) == 1:
        return by_name[0]
    by_id = [key for key, record in workspaces.items()
             if str(record.get("id") or "") == text]
    if len(by_id) == 1:
        return by_id[0]
    raise CommandError(ErrorCode.NOT_FOUND, f"Workspace not found: {value}")


def _require_workspace(workspaces: Store, ws_id: str) -> dict[str, Any]:
    return workspaces[resolve_key(workspaces, ws_id)]


def _next_workspace_number(workspaces: Store) -> int:
    """Next 1-based number used to build the ``ws_`` system code."""
    numbers: list[int] = []
    for key, record in workspaces.items():
        suffix = str(key).rsplit("_", 1)[-1]
        if suffix.isdigit():
            numbers.append(int(suffix))
            continue
        value = record.get("id") if isinstance(record, dict) else None
        if isinstance(value, int) and not isinstance(value, bool):
            # ``id`` is 0-based; the ws code is 1-based.
            numbers.append(value + 1)
    return max(numbers or [0]) + 1


def _next_workspace_id(workspaces: Store) -> str:
    return f"ws_{_next_workspace_number(workspaces):03d}"


def _dir_stats(path: Path) -> tuple[int, int, float]:
    """Return ``(file_count, size_bytes, newest_mtime)`` for a directory.

    The workspace's own ``.git`` database is an implementation detail and is
    excluded so reported numbers describe the user's files.  Symbolic links are
    counted as files but never followed while walking.
    """
    count = 0
    size = 0
    newest = 0.0
    if not path.is_dir():
        return count, size, newest
    for dirpath, dirnames, filenames in os.walk(path, followlinks=False):
        dirnames[:] = sorted(d for d in dirnames if d != ".git")
        for filename in filenames:
            item = Path(dirpath) / filename
            try:
                st = item.stat()
            except OSError:
                continue
            count += 1
            size += st.st_size
            newest = max(newest, st.st_mtime)
    return count, size, newest


def _format_mtime(value: float) -> str:
    if not value:
        return ""
    return time.strftime(_TIME_FORMAT, time.localtime(value))


def _check_writable(target: Path, *, existing: bool) -> None:
    """Raise when ``target`` (or the nearest place it would be created) is read-only."""
    if existing:
        if not target.is_dir():
            raise CommandError(
                ErrorCode.INVALID_PATH,
                f"workspace path is not a directory: {target}",
            )
        if not os.access(target, os.W_OK | os.X_OK):
            raise CommandError(
                ErrorCode.IO_ERROR,
                f"workspace directory is not writable: {target}",
                remediation=["choose a writable directory"],
            )
        return
    probe = target
    while not probe.exists():
        parent = probe.parent
        if parent == probe:
            break
        probe = parent
    if not probe.is_dir() or not os.access(probe, os.W_OK | os.X_OK):
        raise CommandError(
            ErrorCode.IO_ERROR,
            f"cannot create workspace under a read-only location: {target}",
            remediation=["choose a writable directory"],
        )


def _canonical(path: Path) -> str:
    return normalize(resolve(path, strict=False))


def _nonempty(path: Path) -> bool:
    try:
        next(path.iterdir())
        return True
    except StopIteration:
        return False
    except OSError:
        return False


# ---------------------------------------------------------------------------
# Git helpers
# ---------------------------------------------------------------------------

def _git(path: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    try:
        proc = subprocess.run(
            ["git", "-C", str(path), *args],
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise CommandError(
            ErrorCode.PRECONDITION,
            f"git is required for workspace history: {exc}",
            remediation=["install git and try again"],
        )
    if check and proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip() or f"exit {proc.returncode}"
        raise CommandError(
            ErrorCode.IO_ERROR,
            f"git {' '.join(args)} failed: {detail}",
        )
    return proc


def _init_git(path: Path) -> None:
    """Initialise a workspace repository.  Deliberately creates no commit."""
    path.mkdir(parents=True, exist_ok=True)
    if not (path / ".git").exists():
        _git(path, "init", "-q")
    _git(path, "config", "user.name", "DevKit")
    _git(path, "config", "user.email", "devkit@local")
    _git(path, "config", "commit.gpgsign", "false")


def _ensure_git(path: Path) -> None:
    if not (path / ".git").exists():
        _init_git(path)


def _git_commit(path: Path, message: str) -> str:
    _ensure_git(path)
    _git(path, "add", "-A")
    _git(
        path,
        "-c", "user.name=DevKit",
        "-c", "user.email=devkit@local",
        "-c", "commit.gpgsign=false",
        "commit", "--allow-empty", "-m", message,
    )
    return _git(path, "rev-parse", "HEAD").stdout.strip()


def _snapshots(record: dict[str, Any]) -> list[dict[str, Any]]:
    value = record.get("snapshots") or []
    return [dict(item) for item in value if isinstance(item, dict)]


def _next_snapshot_id(record: dict[str, Any]) -> str:
    existing = {str(snap.get("id", "")) for snap in _snapshots(record)}
    n = 1
    while f"snap_{n:03d}" in existing:
        n += 1
    return f"snap_{n:03d}"


def _find_snapshot(record: dict[str, Any], snap_id: str) -> tuple[int, dict[str, Any]]:
    for index, snap in enumerate(_snapshots(record)):
        if str(snap.get("id", "")) == snap_id:
            return index, snap
    raise CommandError(ErrorCode.NOT_FOUND, f"Snapshot not found: {snap_id}")


def _snapshot_commit(snap: dict[str, Any]) -> str:
    commit = str(snap.get("commit") or snap.get("id") or "").strip()
    if not commit:
        raise CommandError(ErrorCode.INVALID_VALUE, "snapshot has no commit")
    return commit


# ---------------------------------------------------------------------------
# Listing
# ---------------------------------------------------------------------------

def list_workspaces(layout: ProjectLayout, workspaces: Store,
                    sessions: Store) -> list[dict[str, Any]]:
    """Return a read-only description of every registered workspace.

    Workspaces are not bound to a project: every registered workspace is
    listed, including ones created from other projects.  Paths are absolute so
    the output is unambiguous outside the current project.
    """
    out: list[dict[str, Any]] = []
    ordered = sorted(
        workspaces.items(),
        key=lambda item: (
            item[1].get("id") if isinstance(item[1].get("id"), int) else 0,
            item[0],
        ),
    )
    for ws_id, record in ordered:
        try:
            path = _workspace_abs(layout, record)
        except CommandError:
            path = Path(str(record.get("path") or ""))
            record = {**record, "unavailable": True}
        created = str(record.get("created") or "")
        file_count, size_bytes, newest = _dir_stats(path)
        if newest:
            modified = _format_mtime(newest)
        elif path.is_dir():
            try:
                modified = _format_mtime(path.stat().st_mtime)
            except OSError:
                modified = created
        else:
            modified = created
        snapshots = [
            {
                "id": str(snap.get("id", "")),
                "created": str(snap.get("time") or snap.get("created_at") or ""),
                "note": str(snap.get("note", snap.get("message")) or ""),
            }
            for snap in _snapshots(record)
        ]
        bound = [
            {
                "id": sid,
                "project": str(info.get("project") or ""),
                "name": str(info.get("name") or sid),
                "workspace": ws_id,
            }
            for sid, info in sorted(sessions.items())
            if str(info.get("workspace") or "") == ws_id
        ]
        out.append({
            "id": ws_id,
            "number": record.get("id"),
            "name": str(record.get("name") or path.name),
            "unavailable": bool(record.get("unavailable")) or not path.exists(),
            "path": str(path),
            "created": created,
            "modified": modified,
            "file_count": file_count,
            "size_bytes": size_bytes,
            "snapshots": snapshots,
            "sessions": bound,
        })
    return out


# ---------------------------------------------------------------------------
# Creation
# ---------------------------------------------------------------------------

def _validate_workspace_name(name: str) -> str:
    text = str(name or "").strip()
    if not is_resource_id(text):
        raise CommandError(
            ErrorCode.INVALID_VALUE,
            f"invalid workspace name: {name}",
            remediation=[
                "start with a lowercase letter and use only lowercase letters, "
                "digits and underscores",
            ],
        )
    return text


def _ensure_unique_name(workspaces: Store, name: str, *, skip: str = "") -> None:
    for key, record in workspaces.items():
        if key == skip:
            continue
        if str(record.get("name") or "") == name:
            raise CommandError(
                ErrorCode.DUPLICATE_NAME,
                f"workspace name already exists: {name}",
            )


def create_workspace(layout: ProjectLayout, workspaces: Store, save: Save,
                     path: str | os.PathLike[str] | None = None,
                     confirm: bool = False, name: str = "") -> dict[str, Any]:
    """Create (and register) a workspace directory.

    ``path`` is resolved from the project root when relative.  ``name`` is the
    user-facing identifier; when omitted it is the directory's basename.  Names
    are unique machine-wide.  An existing non-empty directory is used as-is and
    never modified or cleared; without ``confirm=True`` a
    ``CONFIRM_REQUIRED`` error carries the file count and size so the caller
    can render a confirmation panel.
    """
    number = _next_workspace_number(workspaces)
    ws_id = f"ws_{number:03d}"

    if path is None or str(path).strip() == "":
        leaf = name.strip() or ws_id
        target = resolve(layout.root / "workspace" / leaf, strict=False)
    else:
        raw = Path(str(path)).expanduser()
        target = resolve(raw if raw.is_absolute() else layout.root / raw, strict=False)

    # A missing name falls back to the system code (``ws_001``), never to the
    # directory basename.  ``id`` is a separate 0-based system number.
    resolved_name = _validate_workspace_name(name.strip() or ws_id)

    # The project root, every ancestor of it, and the project's source trees
    # are off limits.
    if not workspace_path_allowed(target, layout.root):
        raise CommandError(
            ErrorCode.FORBIDDEN_PATH,
            "workspace path must not be the project root, an ancestor, or project source: "
            f"{target}",
            remediation=["choose a subdirectory of the project or a directory outside it"],
        )

    # Two records may never point at the same canonical directory.
    canonical = _canonical(target)
    for other_id, other in workspaces.items():
        if _canonical(_workspace_abs(layout, other)) == canonical:
            raise CommandError(
                ErrorCode.ALREADY_EXISTS,
                f"workspace path is already registered as {other_id}: {target}",
                remediation=["choose another directory"],
            )

    # Names are unique machine-wide; a different directory with the same name
    # is rejected so user commands stay unambiguous.
    _ensure_unique_name(workspaces, resolved_name)

    existed = target.exists()
    if existed:
        if not target.is_dir():
            raise CommandError(
                ErrorCode.INVALID_PATH,
                f"workspace path is not a directory: {target}",
            )
        _check_writable(target, existing=True)
    else:
        _check_writable(target, existing=False)

    nonempty = existed and _nonempty(target)
    if nonempty and not confirm:
        file_count, size_bytes, _ = _dir_stats(target)
        error = CommandError(
            ErrorCode.CONFIRM_REQUIRED,
            f"{_display(layout, target)} is not empty ({file_count} files, {size_bytes} bytes)",
            details=["continuing will leave the existing files in place"],
            remediation=["continue", "cancel"],
        )
        # CommandError has no data field; attach the panel payload explicitly.
        error.data = {  # type: ignore[attr-defined]
            "path": _display(layout, target),
            "file_count": file_count,
            "size_bytes": size_bytes,
        }
        raise error

    created_target = False
    try:
        if not target.exists():
            target.mkdir(parents=True, exist_ok=True)
            created_target = True
        _init_git(target)
    except BaseException:
        try:
            if created_target and target.exists():
                shutil.rmtree(target, ignore_errors=True)
            elif existed and not nonempty and target.exists():
                # The directory was empty before; anything inside now came from
                # git init, so restore the empty pre-call state.
                for child in target.iterdir():
                    if child.is_dir():
                        shutil.rmtree(child, ignore_errors=True)
                    else:
                        child.unlink(missing_ok=True)
        except OSError:
            pass
        raise

    now = time.strftime(_TIME_FORMAT)
    record = {
        # ``id`` is the 0-based internal number; the name shown to users is
        # either their choice or the ``ws_`` system code.
        "id": number - 1,
        "name": resolved_name,
        "project": layout.root.name,
        "project_path": str(layout.root),
        "mode": "versioned",
        "state": "local",
        "path": _display(layout, target),
        "created": now,
        "last_used": now,
        "archived": False,
        "git": True,
        "snapshots": [],
    }
    updated = dict(workspaces)
    updated[ws_id] = record
    _replace_store(workspaces, updated)
    save()

    return {**record, "id": ws_id, "number": number - 1,
            "name_defaulted": not str(name or "").strip()}


def rename_workspace(layout: ProjectLayout, workspaces: Store, save: Save,
                     value: str, new_name: str) -> dict[str, Any]:
    """Rename a workspace record.  The directory on disk is never moved."""
    key = resolve_key(workspaces, value)
    name = _validate_workspace_name(new_name)
    _ensure_unique_name(workspaces, name, skip=key)
    record = dict(workspaces[key])
    previous = str(record.get("name") or "")
    record["name"] = name
    updated = dict(workspaces)
    updated[key] = record
    _replace_store(workspaces, updated)
    save()
    return {"id": key, "number": record.get("id"), "previous": previous, "name": name}


# ---------------------------------------------------------------------------
# Snapshots
# ---------------------------------------------------------------------------

def snapshot(layout: ProjectLayout, workspaces: Store, save: Save,
             ws_id: str, note: str) -> dict[str, Any]:
    """Commit the workspace's current contents and record a stable snapshot id."""
    ws_id = resolve_key(workspaces, ws_id)
    record = workspaces[ws_id]
    path = _workspace_abs(layout, record)
    if not path.is_dir():
        raise CommandError(
            ErrorCode.PRECONDITION,
            f"workspace directory is missing: {path}",
            remediation=["recreate the directory or delete the workspace record"],
        )

    snap_id = _next_snapshot_id(record)
    commit = _git_commit(path, note or snap_id)
    snap = {
        "id": snap_id,
        "time": time.strftime(_TIME_FORMAT),
        "note": note or "",
        "commit": commit,
    }

    updated_record = dict(record)
    updated_record["snapshots"] = _snapshots(record) + [snap]
    updated_record["last_used"] = snap["time"]
    updated = dict(workspaces)
    updated[ws_id] = updated_record
    _replace_store(workspaces, updated)
    save()

    return {
        "id": snap_id,
        "workspace": ws_id,
        "workspace_name": str(record.get("name") or ws_id),
        "note": note or "",
    }


# ---------------------------------------------------------------------------
# Diff
# ---------------------------------------------------------------------------

def _resolve_diff_ref(record: dict[str, Any], value: str) -> dict[str, Any]:
    """Accept a snapshot id (or its commit hash) and return the snapshot."""
    text = value.strip()
    for snap in _snapshots(record):
        snap_id = str(snap.get("id", ""))
        commit = str(snap.get("commit", ""))
        if text == snap_id or (commit and text in (commit, commit[:7])):
            return snap
    raise CommandError(ErrorCode.NOT_FOUND, f"Snapshot not found: {value}")


def _parse_diff(name_status: str, numstat: str) -> list[dict[str, Any]]:
    stats: dict[str, tuple[int, int]] = {}
    for line in numstat.splitlines():
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        added, deleted, path = parts[0], parts[1], parts[2]
        try:
            added_n = int(added)
        except ValueError:
            added_n = 0
        try:
            deleted_n = int(deleted)
        except ValueError:
            deleted_n = 0
        stats[path] = (added_n, deleted_n)

    files: list[dict[str, Any]] = []
    for line in name_status.splitlines():
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        status = parts[0][:1].upper()
        path = parts[-1]
        if status not in {"A", "M", "D"}:
            # ``--no-renames`` is used, so this is only defensive.
            status = "M"
        added, deleted = stats.get(path, (0, 0))
        files.append({
            "path": path,
            "status": status,
            "added_lines": added,
            "deleted_lines": deleted,
        })
    files.sort(key=lambda item: item["path"])
    return files


def diff(layout: ProjectLayout, workspaces: Store, ws_id: str,
         a: str = "", b: str = "") -> dict[str, Any]:
    """Compare snapshots, or a snapshot against the working tree.

    * no ids -> ``{"needs": "two snapshots"}`` (the caller opens a picker);
    * one id -> snapshot vs. current working tree;
    * two ids -> first snapshot vs. second snapshot.

    This function never changes the repository or the store.
    """
    ws_id = resolve_key(workspaces, ws_id)
    record = workspaces[ws_id]
    path = _workspace_abs(layout, record)

    refs = [ref for ref in (a, b) if str(ref).strip()]
    if not refs:
        return {"needs": "two snapshots"}

    if len(refs) == 1:
        snap = _resolve_diff_ref(record, refs[0])
        base_label = str(snap.get("id") or refs[0])
        base = _snapshot_commit(snap)
        target_label = "current"
        args = [base]
    else:
        first = _resolve_diff_ref(record, refs[0])
        second = _resolve_diff_ref(record, refs[1])
        base_label = str(first.get("id") or refs[0])
        target_label = str(second.get("id") or refs[1])
        base = _snapshot_commit(first)
        args = [base, _snapshot_commit(second)]

    name_status = _git(path, "diff", "--no-renames", "--name-status", *args, "--").stdout
    numstat = _git(path, "diff", "--no-renames", "--numstat", *args, "--").stdout
    files = _parse_diff(name_status, numstat)
    if len(refs) == 1:
        # "Current content" is the files on disk, including untracked files.
        # ``git diff <commit>`` alone would omit them.
        files.extend(_untracked_files(path, set(item["path"] for item in files)))
        files.sort(key=lambda item: item["path"])
    return {
        "files": files,
        "base": base_label,
        "target": target_label,
    }


def _untracked_files(path: Path, known: set[str]) -> list[dict[str, Any]]:
    try:
        output = _git(path, "ls-files", "--others", "--exclude-standard",
                      check=False).stdout
    except Exception:
        return []
    rows: list[dict[str, Any]] = []
    for name in output.splitlines():
        name = name.strip()
        if not name or name in known:
            continue
        file_path = path / name
        try:
            line_count = len(file_path.read_text(encoding="utf-8").splitlines())
        except (OSError, UnicodeDecodeError):
            line_count = 0
        rows.append({
            "path": name,
            "status": "A",
            "added_lines": line_count,
            "deleted_lines": 0,
        })
    return rows


# ---------------------------------------------------------------------------
# Revert
# ---------------------------------------------------------------------------

def _dirty_file_count(path: Path) -> int:
    if not path.is_dir():
        return 0
    proc = _git(path, "status", "--porcelain", check=False)
    if proc.returncode != 0:
        return 0
    return len([line for line in proc.stdout.splitlines() if line.strip()])


def impact_revert(layout: ProjectLayout, workspaces: Store,
                  ws_id: str, snap_id: str) -> dict[str, Any]:
    """Describe what ``revert`` would discard, for a confirmation panel."""
    ws_id = resolve_key(workspaces, ws_id)
    record = workspaces[ws_id]
    index, snap = _find_snapshot(record, snap_id)
    path = _workspace_abs(layout, record)
    later = _snapshots(record)[index + 1:]
    later_ids = [str(item.get("id", "")) for item in later]
    return {
        "workspace": ws_id,
        "path": _display(layout, path),
        "snapshot": {
            "id": str(snap.get("id", "")),
            "time": str(snap.get("time") or ""),
            "note": str(snap.get("note", snap.get("message")) or ""),
        },
        "note": str(snap.get("note", snap.get("message")) or ""),
        "dirty_files": _dirty_file_count(path),
        # ``removed_snapshots`` is a list of ids so confirmation text can join
        # it directly; the richer objects live alongside it.
        "removed_snapshots": later_ids,
        "later_snapshots": later_ids,
        "removed_snapshot_ids": later_ids,
        "removed_snapshot_details": [
            {
                "id": str(item.get("id", "")),
                "time": str(item.get("time") or ""),
                "note": str(item.get("note", item.get("message")) or ""),
            }
            for item in later
        ],
    }


def revert(layout: ProjectLayout, workspaces: Store, save: Save,
           ws_id: str, snap_id: str) -> dict[str, Any]:
    """Restore the workspace to ``snap_id`` and drop later snapshots."""
    ws_id = resolve_key(workspaces, ws_id)
    record = workspaces[ws_id]
    index, snap = _find_snapshot(record, snap_id)
    path = _workspace_abs(layout, record)
    if not path.is_dir():
        raise CommandError(ErrorCode.PRECONDITION, f"workspace directory is missing: {path}")

    impact = impact_revert(layout, workspaces, ws_id, snap_id)
    commit = _snapshot_commit(snap)

    _git(path, "reset", "--hard", commit)
    _git(path, "clean", "-fd")

    updated_record = dict(record)
    updated_record["snapshots"] = _snapshots(record)[: index + 1]
    updated_record["last_used"] = time.strftime(_TIME_FORMAT)
    updated = dict(workspaces)
    updated[ws_id] = updated_record
    _replace_store(workspaces, updated)
    save()
    return impact


# ---------------------------------------------------------------------------
# Delete
# ---------------------------------------------------------------------------

def impact_delete(layout: ProjectLayout, workspaces: Store, sessions: Store,
                  ws_id: str) -> dict[str, Any]:
    """Describe what ``delete_workspace`` would remove.

    The directory itself is never part of the deletion; only records are.
    """
    ws_id = resolve_key(workspaces, ws_id)
    record = workspaces[ws_id]
    path = _workspace_abs(layout, record)
    bound_ids = [
        sid for sid, info in sorted(sessions.items())
        if str(info.get("workspace") or "") == ws_id
    ]
    return {
        "workspace": ws_id,
        "path": _display(layout, path),
        # A plain id list is convenient for confirmation text; details carry
        # the display names shown in the panel.
        "sessions": bound_ids,
        "session_ids": bound_ids,
        "session_details": [
            {"id": sid, "name": str(sessions[sid].get("name") or sid)}
            for sid in bound_ids
        ],
        "files_kept": True,
    }


def delete_workspace(layout: ProjectLayout, workspaces: Store, sessions: Store,
                     save: Save, ws_id: str) -> dict[str, Any]:
    """Remove a workspace record and its bound sessions, keeping every file."""
    ws_id = resolve_key(workspaces, ws_id)
    impact = impact_delete(layout, workspaces, sessions, ws_id)

    updated_workspaces = {key: value for key, value in workspaces.items() if key != ws_id}
    updated_sessions = {
        key: value for key, value in sessions.items()
        if str(value.get("workspace") or "") != ws_id
    }

    _replace_store(workspaces, updated_workspaces)
    _replace_store(sessions, updated_sessions)
    save()
    return impact


__all__ = [
    "create_workspace",
    "delete_workspace",
    "diff",
    "impact_delete",
    "impact_revert",
    "list_workspaces",
    "rename_workspace",
    "resolve_key",
    "revert",
    "snapshot",
]
