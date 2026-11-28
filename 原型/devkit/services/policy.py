"""Policy service: inspect, modify and validate ``trismind/policy.yaml``.

The Policy scope is a thin, headless layer over the canonical YAML helpers and
:mod:`devkit.core.validation`.  Every mutating operation validates the complete
candidate document before touching the project file, and the final write goes
through :class:`~devkit.core.txn.FileTransaction` so a failure can never leave a
half-written policy behind.

The service raises :class:`~devkit.core.result.CommandError` for all user-facing
failures; it never prints and never tells the UI what to render.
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
from ..core.validation import validate_policy as _validate_policy_document
from ..core.yamlio import dump_yaml, flatten, get_path, load_yaml, parse_scalar, set_path

POLICY_SOURCE = "trismind/policy.yaml"

# Values the documented policy grammar accepts for a permission decision.
_DECISIONS = frozenset({"allow", "user_confirm", "deny", "auto"})


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _require_key(key: str) -> str:
    if not isinstance(key, str) or not is_dot_key(key):
        raise CommandError(
            ErrorCode.INVALID_VALUE,
            f"invalid policy key: {key!r}",
            remediation=[
                "use dot-separated segments of lowercase letters, digits and underscores; "
                "each segment must start with a letter",
            ],
        )
    return key


def _read_policy(layout: ProjectLayout) -> dict[str, Any]:
    data = load_yaml(layout.policy_path, default={})
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise CommandError(
            ErrorCode.INVALID_VALUE,
            f"{POLICY_SOURCE} must be a mapping",
        )
    return data


def _get_policy_path(data: dict[str, Any], key: str) -> Any:
    if key.startswith("capabilities."):
        capability = key.removeprefix("capabilities.")
        capabilities = data.get("capabilities")
        if isinstance(capabilities, dict) and capability in capabilities:
            return capabilities[capability]
        raise CommandError(ErrorCode.NOT_FOUND, f"key not found: {key}")
    return get_path(data, key)


def _set_policy_path(data: dict[str, Any], key: str, value: Any) -> Any:
    if key.startswith("capabilities."):
        capability = key.removeprefix("capabilities.")
        capabilities = data.get("capabilities")
        if not isinstance(capabilities, dict) or capability not in capabilities:
            raise CommandError(ErrorCode.NOT_FOUND, f"key not found: {key}")
        capabilities[capability] = value
        return value
    _, result = set_path(data, key, value)
    return result


def _candidate_report(layout: ProjectLayout, candidate: dict[str, Any]) -> ValidationReport:
    """Validate an in-memory policy document against the canonical validator.

    ``validation.validate_policy`` reads from a :class:`ProjectLayout`, so the
    candidate is staged in a throw-away file and exposed through a minimal
    duck-typed layout.  The real project file is never written during
    validation.
    """
    fd, tmp_name = tempfile.mkstemp(prefix=".devkit-policy-", suffix=".yaml")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(dump_yaml(candidate))
            handle.flush()

        class _CandidateLayout:
            config_path = tmp_path
            policy_path = tmp_path

        report = _validate_policy_document(_CandidateLayout())  # type: ignore[arg-type]
        # Surface the real path instead of leaking the staging location.
        for issue in report.issues:
            if issue.path == str(tmp_path):
                issue.path = str(layout.policy_path)
        return report
    finally:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass


def _raise_validation_failure(report: ValidationReport) -> None:
    raise CommandError(
        ErrorCode.VALIDATION_FAILED,
        f"policy validation failed for {POLICY_SOURCE}",
        details=[issue.as_line() for issue in report.issues],
        remediation=["fix the reported Policy values and try again"],
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def list_policy(layout: ProjectLayout) -> list[dict[str, Any]]:
    """Return every flattened Policy leaf with its source and category."""
    data = _read_policy(layout)
    rows = [
        {
            "key": key,
            "value": value,
            "source": POLICY_SOURCE,
            "category": key.split(".", 1)[0],
        }
        for key, value in flatten(data)
    ]
    rows.sort(key=lambda row: row["key"])
    return rows


def get_policy(layout: ProjectLayout, key: str) -> dict[str, Any]:
    _require_key(key)
    data = _read_policy(layout)
    return {"key": key, "value": _get_policy_path(data, key)}


def set_policy(layout: ProjectLayout, key: str, value: Any) -> dict[str, Any]:
    """Update one existing scalar Policy item after validating the document."""
    _require_key(key)
    data = _read_policy(layout)
    previous = _get_policy_path(data, key)
    if isinstance(previous, (dict, list)):
        raise CommandError(
            ErrorCode.INVALID_VALUE,
            f"Policy set only supports existing scalar fields: {key}",
            remediation=["edit mappings and lists in the IDE"],
        )
    parsed = parse_scalar(value) if isinstance(value, str) else value
    new_value = _set_policy_path(data, key, parsed)

    report = _candidate_report(layout, data)
    if not report.ok:
        _raise_validation_failure(report)

    tx = FileTransaction(layout.root)
    tx.write_text(layout.policy_path, dump_yaml(data))
    tx.commit()
    return {
        "key": key,
        "previous": previous,
        "value": new_value,
        "validation": "successful",
    }


def validate_policy(layout: ProjectLayout) -> ValidationReport:
    return _validate_policy_document(layout)


def test_policy(layout: ProjectLayout, capability: str) -> dict[str, Any]:
    """Return a deterministic, side-effect-free prototype decision.

    This compatibility helper reads only the documented ``capabilities`` map.
    Unknown capabilities use ``default``. ``auto`` remains unresolved because
    a real platform risk context is required to produce a final decision.
    """
    if not isinstance(capability, str) or not capability.strip():
        raise CommandError(
            ErrorCode.INVALID_INPUT,
            "capability must be a non-empty dotted path",
        )
    capability = capability.strip()
    data = _read_policy(layout)
    capabilities = data.get("capabilities")
    found = isinstance(capabilities, dict) and capability in capabilities
    decision = capabilities.get(capability) if found else data.get("default")
    fallback = not found
    if decision not in _DECISIONS:
        decision = "deny"
    return {
        "capability": capability,
        "decision": decision,
        "allowed": decision == "allow",
        "requires_confirmation": decision == "user_confirm",
        "source": POLICY_SOURCE,
        "fallback": fallback,
        "sandbox": True,
        "prototype": True,
    }
