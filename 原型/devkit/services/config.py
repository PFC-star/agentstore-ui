"""Config service: inspect, modify and validate ``trismind/config.yaml``.

Sensitive keys (names containing ``secret``, ``token``, ``password``,
``api_key``/``apikey`` or ``credential``) are never accepted as inline
arguments.  They are set through the masked-input path, written as the user
provided them, and always masked in every returned value and error message.

Mutating operations build a complete candidate document, validate it with
:func:`devkit.core.validation.validate_config`, and only then replace the file
through :class:`~devkit.core.txn.FileTransaction`.  A rejected edit therefore
leaves the file byte-for-byte identical.
"""

from __future__ import annotations

import os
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
    is_sensitive_key,
    load_yaml,
    mask_value,
    parse_scalar,
    set_path,
)

CONFIG_SOURCE = "trismind/config.yaml"


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _require_key(key: str) -> str:
    if not isinstance(key, str) or not is_dot_key(key):
        raise CommandError(
            ErrorCode.INVALID_VALUE,
            f"invalid config key: {key!r}",
            remediation=[
                "use dot-separated segments of lowercase letters, digits and underscores; "
                "each segment must start with a letter",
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
    """Return ``(found, value)`` without creating anything.

    Traversal through a scalar or list is rejected with the same rule used by
    :func:`yamlio.set_path`, so the caller fails before validation.
    """
    current: Any = data
    parts = key.split(".")
    for index, part in enumerate(parts):
        if not isinstance(current, dict) or part not in current:
            return False, None
        current = current[part]
        if index < len(parts) - 1 and not isinstance(current, dict):
            raise CommandError(
                ErrorCode.INVALID_VALUE,
                f"cannot traverse scalar or list at {'.'.join(parts[: index + 1])}",
            )
    return True, current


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
    *,
    allowed_sensitive_key: Optional[str] = None,
) -> ValidationReport:
    """Validate an in-memory config document against the canonical validator.

    ``allowed_sensitive_key`` suppresses only the "secret must come from the
    environment" finding for a value the user explicitly supplied through the
    masked-input flow.  Every structural check still runs against the complete
    candidate.
    """
    fd, tmp_name = tempfile.mkstemp(prefix=".devkit-config-", suffix=".yaml")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(dump_yaml(candidate))
            handle.flush()

        class _CandidateLayout:
            config_path = tmp_path
            policy_path = tmp_path

        report = _validate_config_document(_CandidateLayout())  # type: ignore[arg-type]
        for issue in report.issues:
            if issue.path == str(tmp_path):
                issue.path = str(layout.config_path)

        if allowed_sensitive_key:
            report.issues = [
                issue for issue in report.issues
                if not (
                    issue.code == "invalid_value"
                    and issue.field == allowed_sensitive_key
                    and "sensitive value" in issue.message
                )
            ]
        return report
    finally:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass


def _raise_validation_failure(report: ValidationReport) -> None:
    raise CommandError(
        ErrorCode.VALIDATION_FAILED,
        f"config validation failed for {CONFIG_SOURCE}",
        details=[issue.as_line() for issue in report.issues],
        remediation=["fix the reported Config values and try again"],
    )


def _mask(key: str, value: Any) -> Any:
    """Mask a value only when its key is sensitive; never leak the raw value."""
    if value is None:
        return None
    return mask_value(value) if is_sensitive_key(key) else value


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def list_config(layout: ProjectLayout) -> list[dict[str, Any]]:
    """Return flattened Config leaves, masking sensitive values."""
    data = _read_config(layout)
    return [
        {
            "key": key,
            "value": mask_value(value) if is_sensitive_key(key) else value,
        }
        for key, value in flatten(data)
    ]


def get_config(layout: ProjectLayout, key: str) -> dict[str, Any]:
    _require_key(key)
    data = _read_config(layout)
    value = get_path(data, key)
    sensitive = is_sensitive_key(key)
    return {
        "key": key,
        "value": mask_value(value) if sensitive else value,
        "masked": sensitive,
    }


def set_config(
    layout: ProjectLayout,
    key: str,
    value: Any = None,
    masked_input: bool = False,
) -> dict[str, Any]:
    """Create or update one Config item.

    * A sensitive key rejects an inline value; call again without ``value`` and
      supply the value via ``masked_input`` instead.
    * ``value is None`` never writes; it reports that the UI must prompt.
    * Existing fields keep their scalar/container type; new fields are parsed
      with the documented JSON-like rules.
    """
    _require_key(key)
    sensitive = is_sensitive_key(key)

    if value is None:
        return {"needs_input": True, "masked": sensitive}

    if sensitive and not masked_input:
        raise CommandError(
            ErrorCode.INVALID_INPUT,
            f"sensitive key {key!r} does not accept an inline value",
            remediation=[
                "run `set` with only the key and enter the value in the masked input prompt",
            ],
        )

    data = _read_config(layout)
    found, existing = _peek(data, key)
    parsed = _coerce_value(existing, value) if found else (
        parse_scalar(value) if isinstance(value, str) else value
    )
    previous, new_value = set_path(data, key, parsed)

    report = _candidate_report(
        layout,
        data,
        allowed_sensitive_key=key if (sensitive and masked_input) else None,
    )
    if not report.ok:
        _raise_validation_failure(report)

    tx = FileTransaction(layout.root)
    tx.write_text(layout.config_path, dump_yaml(data))
    tx.commit()
    return {
        "key": key,
        "previous": _mask(key, previous),
        "value": _mask(key, new_value),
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
