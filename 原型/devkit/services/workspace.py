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
import tempfile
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
from .base import belongs_to_project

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


def _require_workspace(workspaces: Store, ws_id: str) -> dict[str, Any]:
    record = workspaces.get(ws_id)
    if record is None:
        raise CommandError(ErrorCode.NOT_FOUND, f"Workspace not found: {ws_id}")
    return record


def _next_workspace_id(workspaces: Store) -> str:
    used = set(workspaces)
    n = 1
    while f"ws_{n:03d}" in used:
        n += 1
    return f"ws_{n:03d}"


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
    """Return a read-only description of every registered workspace."""
    out: list[dict[str, Any]] = []
    for ws_id in sorted(workspaces):
        record = workspaces[ws_id]
        if not belongs_to_project(record, layout):
            continue
        path = _workspace_abs(layout, record)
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
                "time": str(snap.get("time") or snap.get("created_at") or ""),
                "message": str(snap.get("message") or ""),
            }
            for snap in _snapshots(record)
        ]
        bound = [
            {"id": sid, "name": str(info.get("name") or sid)}
            for sid, info in sorted(sessions.items())
            if str(info.get("workspace") or "") == ws_id
        ]
        out.append({
            "id": ws_id,
            "path": _display(layout, path),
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

def create_workspace(layout: ProjectLayout, workspaces: Store, save: Save,
                     path: str | os.PathLike[str] | None = None,
                     clear: bool = False) -> dict[str, Any]:
    """Create (and register) a workspace directory.

    ``path`` is resolved from the project root when relative.  Existing
    non-empty directories need an explicit ``clear=True``; without it a
    ``CONFIRM_REQUIRED`` error carries the file count and size so the caller can
    render a confirmation panel.
    """
    ws_id = _next_workspace_id(workspaces)

    if path is None or str(path).strip() == "":
        target = resolve(layout.root / "workspace" / ws_id, strict=False)
    else:
        raw = Path(str(path)).expanduser()
        target = resolve(raw if raw.is_absolute() else layout.root / raw, strict=False)

    # The project root and every ancestor of it are off limits.
    if not workspace_path_allowed(target, layout.root):
        raise CommandError(
            ErrorCode.FORBIDDEN_PATH,
            f"workspace path must not be the project root or its ancestor: {target}",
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
    if nonempty and not clear:
        file_count, size_bytes, _ = _dir_stats(target)
        error = CommandError(
            ErrorCode.CONFIRM_REQUIRED,
            f"{_display(layout, target)} is not empty ({file_count} files, {size_bytes} bytes)",
            details=["continuing will permanently delete the existing files"],
            remediation=["clear the directory", "cancel"],
        )
        # CommandError has no data field; attach the panel payload explicitly.
        error.data = {  # type: ignore[attr-defined]
            "path": _display(layout, target),
            "file_count": file_count,
            "size_bytes": size_bytes,
        }
        raise error

    backup: Path | None = None
    created_target = False
    preexisting_empty = existed and not nonempty
    try:
        if nonempty:
            # Move the whole directory aside; it is restored if anything fails.
            backup = Path(tempfile.mkdtemp(
                prefix=f".{target.name}.devkit-backup-",
                dir=str(target.parent),
            ))
            backup.rmdir()
            os.replace(target, backup)
        if not target.exists():
            target.mkdir(parents=True, exist_ok=True)
            created_target = True
        _init_git(target)
    except BaseException:
        try:
            if backup is not None:
                if target.exists():
                    shutil.rmtree(target, ignore_errors=True)
                os.replace(backup, target)
            elif created_target and target.exists():
                shutil.rmtree(target, ignore_errors=True)
            elif preexisting_empty and target.exists():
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
    else:
        if backup is not None:
            shutil.rmtree(backup, ignore_errors=True)

    now = time.strftime(_TIME_FORMAT)
    record = {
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

    return {"id": ws_id, **record}


# ---------------------------------------------------------------------------
# Snapshots
# ---------------------------------------------------------------------------

def snapshot(layout: ProjectLayout, workspaces: Store, save: Save,
             ws_id: str, message: str) -> dict[str, Any]:
    """Commit the workspace's current contents and record a stable snapshot id."""
    record = _require_workspace(workspaces, ws_id)
    path = _workspace_abs(layout, record)
    if not path.is_dir():
        raise CommandError(
            ErrorCode.PRECONDITION,
            f"workspace directory is missing: {path}",
            remediation=["recreate the directory or delete the workspace record"],
        )

    snap_id = _next_snapshot_id(record)
    commit = _git_commit(path, message or snap_id)
    snap = {
        "id": snap_id,
        "time": time.strftime(_TIME_FORMAT),
        "message": message or "",
        "commit": commit,
    }

    updated_record = dict(record)
    updated_record["snapshots"] = _snapshots(record) + [snap]
    updated_record["last_used"] = snap["time"]
    updated = dict(workspaces)
    updated[ws_id] = updated_record
    _replace_store(workspaces, updated)
    save()

    return {"id": snap_id, "workspace": ws_id, "message": message or ""}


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
    record = _require_workspace(workspaces, ws_id)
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
    record = _require_workspace(workspaces, ws_id)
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
            "message": str(snap.get("message") or ""),
        },
        "message": str(snap.get("message") or ""),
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
                "message": str(item.get("message") or ""),
            }
            for item in later
        ],
    }


def revert(layout: ProjectLayout, workspaces: Store, save: Save,
           ws_id: str, snap_id: str) -> dict[str, Any]:
    """Restore the workspace to ``snap_id`` and drop later snapshots."""
    record = _require_workspace(workspaces, ws_id)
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
    record = _require_workspace(workspaces, ws_id)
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
    "revert",
    "snapshot",
]
