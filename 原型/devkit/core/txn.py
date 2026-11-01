"""Atomic filesystem transactions.

The prototype used to write resource directories one file at a time.  A failed
third write left a half-created resource behind and every scanner saw it.  This
module provides a small, backend-agnostic transaction:

* every affected path is backed up before mutation;
* all writes are applied under a temporary name and moved into place;
* any exception restores every affected path, including deletions;
* ``commit()`` is idempotent and cleans its staging area.

It is not a database transaction, but it is enough for multi-file resource
creation, reference repair, build replacement and project generation.
"""

from __future__ import annotations

import os
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Union

from .paths import resolve


TextOrBytes = Union[str, bytes]


def atomic_write(path: Path, data: TextOrBytes, *, encoding: str = "utf-8") -> None:
    """Write one file via temp-file + ``os.replace``."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = "wb" if isinstance(data, bytes) else "w"
    kwargs = {} if isinstance(data, bytes) else {"encoding": encoding}
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, mode, **kwargs) as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        raise


class FileTransaction:
    """Backup-and-apply transaction scoped to one project root."""

    def __init__(self, root: Path, *, staging_parent: Path | None = None):
        self.root = resolve(root, strict=False)
        self._ops: list[tuple[str, Path, TextOrBytes | None, bool]] = []
        self._backup_dir: Path | None = None
        self._staging_dir: Path | None = None
        self._backups: dict[Path, Path | None] = {}
        self._created: list[Path] = []
        self._created_dirs: list[Path] = []
        self._committed = False
        self._staging_parent = Path(staging_parent) if staging_parent else self.root

    # ------------------------------------------------------------------ ops
    def write_text(self, path: Path, text: str, *, encoding: str = "utf-8") -> None:
        self._ops.append(("write", resolve(path), (text, encoding), False))

    def write_bytes(self, path: Path, data: bytes) -> None:
        self._ops.append(("write", resolve(path), data, False))

    def mkdir(self, path: Path) -> None:
        self._ops.append(("mkdir", resolve(path), None, False))

    def delete(self, path: Path, *, tree: bool = False) -> None:
        self._ops.append(("delete", resolve(path), None, tree))

    def copy_tree(self, source: Path, target: Path) -> None:
        self._ops.append(("copy_tree", resolve(target), resolve(source), False))

    # -------------------------------------------------------------- helpers
    def _ensure_dirs(self) -> None:
        if self._backup_dir is None:
            self._staging_parent.mkdir(parents=True, exist_ok=True)
            self._backup_dir = Path(tempfile.mkdtemp(prefix=".devkit-tx-backup-", dir=str(self._staging_parent)))
        if self._staging_dir is None:
            self._staging_dir = Path(tempfile.mkdtemp(prefix=".devkit-tx-stage-", dir=str(self._staging_parent)))

    def _backup(self, path: Path) -> None:
        if path in self._backups:
            return
        self._ensure_dirs()
        assert self._backup_dir is not None
        if path.exists() or path.is_symlink():
            rel = path.name
            target = self._backup_dir / f"{len(self._backups):04d}-{rel}"
            if path.is_dir() and not path.is_symlink():
                shutil.copytree(path, target, symlinks=True)
            else:
                shutil.copy2(path, target, follow_symlinks=False)
            self._backups[path] = target
        else:
            self._backups[path] = None

    def _apply_write(self, path: Path, payload: TextOrBytes) -> None:
        self._backup(path)
        self._ensure_dirs()
        assert self._staging_dir is not None
        tmp = self._staging_dir / f"{len(self._ops)}-{path.name}"
        if isinstance(payload, tuple) and len(payload) == 2 and isinstance(payload[1], str):
            text, encoding = payload
            tmp.write_text(text, encoding=encoding)
        elif isinstance(payload, bytes):
            tmp.write_bytes(payload)
        else:
            tmp.write_text(str(payload), encoding="utf-8")
        self._ensure_parents(path)
        os.replace(tmp, path)

    def _ensure_parents(self, path: Path) -> None:
        missing: list[Path] = []
        parent = path.parent
        while parent and not parent.exists():
            missing.append(parent)
            parent = parent.parent
        for directory in reversed(missing):
            directory.mkdir()
            self._created_dirs.append(directory)

    def _apply(self) -> None:
        for kind, path, payload, tree in self._ops:
            if kind == "write":
                self._apply_write(path, payload)  # type: ignore[arg-type]
            elif kind == "mkdir":
                self._backup(path)
                path.mkdir(parents=True, exist_ok=True)
            elif kind == "delete":
                if not path.exists() and not path.is_symlink():
                    continue
                if tree and path.is_dir() and not path.is_symlink():
                    self._backup(path)
                    shutil.rmtree(path)
                else:
                    self._backup(path)
                    path.unlink()
            elif kind == "copy_tree":
                source = Path(payload)  # type: ignore[arg-type]
                self._backup(path)
                self._ensure_parents(path)
                shutil.copytree(source, path, dirs_exist_ok=True)
            else:  # pragma: no cover - defensive
                raise RuntimeError(f"unknown transaction op: {kind}")

    def _rollback(self) -> None:
        for path, backup in reversed(list(self._backups.items())):
            try:
                if backup is None:
                    if path.is_dir() and not path.is_symlink():
                        shutil.rmtree(path, ignore_errors=True)
                    elif path.exists() or path.is_symlink():
                        path.unlink(missing_ok=True)
                else:
                    if path.exists() or path.is_symlink():
                        if path.is_dir() and not path.is_symlink():
                            shutil.rmtree(path, ignore_errors=True)
                        else:
                            path.unlink(missing_ok=True)
                    if backup.is_dir():
                        shutil.copytree(backup, path, symlinks=True)
                    else:
                        path.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(backup, path, follow_symlinks=False)
            except OSError:
                # Best effort: keep restoring the remaining paths.
                continue
        # Remove directories created solely by this transaction (reverse order,
        # only when empty), otherwise a failed create blocks a retry.
        for directory in reversed(self._created_dirs):
            try:
                directory.rmdir()
            except OSError:
                pass

    def _cleanup(self) -> None:
        for directory in (self._backup_dir, self._staging_dir):
            if directory is not None:
                shutil.rmtree(directory, ignore_errors=True)

    # ---------------------------------------------------------- public API
    def commit(self) -> None:
        if self._committed:
            return
        try:
            self._apply()
            self._committed = True
        except BaseException:
            self._rollback()
            raise
        finally:
            self._cleanup()

    def rollback(self) -> None:
        if not self._committed:
            self._rollback()
        self._cleanup()

    def __enter__(self) -> "FileTransaction":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if exc_type is None:
            self.commit()
        else:
            self.rollback()


def remove_tree(path: Path) -> None:
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    elif path.exists() or path.is_symlink():
        path.unlink()


def replace_directory_atomically(staged: Path, target: Path) -> None:
    """Swap a prepared directory into place, keeping the old one until success."""
    target = Path(target)
    backup: Path | None = None
    if target.exists() or target.is_symlink():
        backup = target.with_name(target.name + ".old")
        if backup.exists():
            remove_tree(backup)
        os.replace(target, backup)
    try:
        os.replace(staged, target)
    except BaseException:
        if backup is not None and not target.exists():
            os.replace(backup, target)
        raise
    if backup is not None:
        remove_tree(backup)


def write_many(root: Path, files: dict[str, TextOrBytes]) -> None:
    """Atomically write a mapping of relative path -> content."""
    tx = FileTransaction(root)
    for rel, content in files.items():
        path = resolve(rel, base=root)
        if isinstance(content, bytes):
            tx.write_bytes(path, content)
        else:
            tx.write_text(path, content)
    tx.commit()
