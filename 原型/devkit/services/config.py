"""Config service: inspect, modify and validate ``trismind/config.yaml``.

Values are shown and written as they are; the prototype does not special-case
"secret-looking" keys.  Mutating operations build a complete candidate
document, validate it with
:func:`devkit.core.validation.validate_config`, and only then replace the file
through :class:`~devkit.core.txn.FileTransaction`.  A rejected edit therefore
leaves the file byte-for-byte identical.
"""

from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path
from typing import Any, Optional

from ..core.layout import ProjectLayout
from ..core.result import CommandError, ErrorCode
from ..core.text import is_dot_key
from ..core.txn import FileTransaction
from ..core.validation import ValidationReport
from ..core.validation import validate_config as _validate_config_document
from ..core.yamlio import (
    coerce_like,
    dump_yaml,
    flatten,
    get_path,
    load_yaml,
    parse_scalar,
    set_path,
)

CONFIG_SOURCE = "trismind/config.yaml"


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _require_key(key: str) -> str:
    segments = key.split(".") if isinstance(key, str) else []
    lower_segment = lambda segment: bool(re.fullmatch(r"[a-z][a-z0-9_]*", segment))
    valid = bool(segments) and lower_segment(segments[0])
    if valid:
        valid = all(
            bool(re.fullmatch(r"[A-Z][A-Z0-9_]*", segment))
            if segments[0] == "env" and index == 1 else lower_segment(segment)
            for index, segment in enumerate(segments[1:], start=1)
        )
    if not valid:
        raise CommandError(
            ErrorCode.INVALID_VALUE,
            f"invalid config key: {key!r}",
            remediation=[
                "use dot-separated field names; env keys may contain uppercase letters",
            ],
        )
    return key


def _read_config(layout: ProjectLayout) -> dict[str, Any]:
    data = load_yaml(layout.config_path, default={})
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise CommandError(
            ErrorCode.INVALID_VALUE,
            f"{CONFIG_SOURCE} must be a mapping",
        )
    return data


def _peek(data: dict[str, Any], key: str) -> tuple[bool, Any]:
    """Return ``(found, value)`` without creating anything."""
    current: Any = data
    parts = key.split(".")
    for index, part in enumerate(parts):
        if not isinstance(current, dict) or part not in current:
            return False, None
        current = current[part]
        if index < len(parts) - 1 and not isinstance(current, dict):
            return False, None
    return True, current


def _prepare_path(data: dict[str, Any], key: str) -> None:
    """Replace scalar/list intermediates with mappings for ``set``.

    The prototype allows turning an existing scalar into the parent of a new
    key, for example ``set metadata.owner.name Alice`` when ``metadata.owner``
    is still a string.
    """
    current: Any = data
    parts = key.split(".")
    for part in parts[:-1]:
        if not isinstance(current.get(part), dict):
            current[part] = {}
        current = current[part]


def _coerce_value(existing: Any, value: Any) -> Any:
    """Preserve the type of an existing field, parse brand-new values."""
    if existing is None:
        return parse_scalar(value) if isinstance(value, str) else value
    if isinstance(value, str):
        return coerce_like(existing, value)
    # Programmatic (already typed) input: still keep containers honest.
    if isinstance(existing, (list, dict)) and not isinstance(value, type(existing)):
        raise CommandError(
            ErrorCode.INVALID_VALUE,
            f"expected a {'list' if isinstance(existing, list) else 'object'} value",
        )
    return value


def _candidate_report(
    layout: ProjectLayout,
    candidate: dict[str, Any],
) -> ValidationReport:
    """Validate an in-memory config document against the canonical validator."""
    fd, tmp_name = tempfile.mkstemp(prefix=".devkit-config-", suffix=".yaml")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(dump_yaml(candidate))
            handle.flush()

        class _CandidateLayout:
            config_path = tmp_path
            policy_path = tmp_path

            @staticmethod
            def ability_ids() -> list[str]:
                return layout.ability_ids()

        report = _validate_config_document(_CandidateLayout())  # type: ignore[arg-type]
        for issue in report.issues:
            if issue.path == str(tmp_path):
                issue.path = str(layout.config_path)
        return report
    finally:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass


def _raise_validation_failure(report: ValidationReport) -> None:
    error = CommandError(
        ErrorCode.VALIDATION_FAILED,
        f"config validation failed for {CONFIG_SOURCE}",
        details=[issue.as_line() for issue in report.issues],
        remediation=["fix the reported Config values and try again"],
    )
    error.data = {"report": report}  # type: ignore[attr-defined]
    raise error


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def list_config(layout: ProjectLayout) -> list[dict[str, Any]]:
    """Return flattened Config leaves."""
    data = _read_config(layout)
    return [
        {"key": key, "value": value}
        for key, value in sorted(flatten(data), key=lambda item: item[0])
    ]


def get_config(layout: ProjectLayout, key: str) -> dict[str, Any]:
    _require_key(key)
    data = _read_config(layout)
    return {"key": key, "value": get_path(data, key)}


def set_config(
    layout: ProjectLayout,
    key: str,
    value: Any = None,
) -> dict[str, Any]:
    """Update one existing scalar Config item.

    ``value is None`` never writes; it reports that the UI must prompt.
    Missing fields and container values must be edited in the IDE.
    """
    _require_key(key)
    if value is None:
        return {"needs_input": True}

    data = _read_config(layout)
    found, existing = _peek(data, key)
    if not found:
        raise CommandError(
            ErrorCode.NOT_FOUND,
            f"config key not found: {key}",
            remediation=["use `config list` to see existing scalar keys",
                         "use `ide trismind/config.yaml` to add a field"],
        )
    if isinstance(existing, (list, dict)):
        raise CommandError(
            ErrorCode.INVALID_VALUE,
            f"config set only modifies scalar fields: {key}",
            remediation=["use `ide trismind/config.yaml` to edit lists or mappings"],
        )
    parsed = _coerce_value(existing, value)
    previous, new_value = set_path(data, key, parsed)

    report = _candidate_report(layout, data)
    if not report.ok:
        _raise_validation_failure(report)

    tx = FileTransaction(layout.root)
    tx.write_text(layout.config_path, dump_yaml(data))
    tx.commit()
    return {
        "key": key,
        "previous": previous,
        "value": new_value,
        "validation": "successful",
    }


def validate_config(layout: ProjectLayout) -> ValidationReport:
    return _validate_config_document(layout)


def delete_not_supported() -> CommandError:
    """Deletion needs the IDE; Config has no destructive command."""
    return CommandError(
        ErrorCode.UNSUPPORTED,
        "deleting Config fields is not supported; deletion requires the IDE",
        remediation=[
            "open the source file in the IDE: ide trismind/config.yaml",
        ],
    )
