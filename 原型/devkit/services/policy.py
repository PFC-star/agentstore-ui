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
_DECISIONS = frozenset({"allow", "ask", "deny"})

# The prototype also accepted richer control words.  ``test_policy`` normalises
# them to the canonical tri-state so callers always get a deterministic answer.
_ALLOW_WORDS = frozenset({"allow", "auto_permissions", "auto", "permit", "granted"})
_ASK_WORDS = frozenset({"ask", "user_confirm", "confirm", "confirmation", "require_confirmation"})
_DENY_WORDS = frozenset({"deny", "denied", "block", "blocked", "reject"})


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


def _lookup_permission(data: dict[str, Any], capability: str) -> tuple[bool, Any]:
    """Find a capability decision, preferring the documented ``permissions`` map."""
    for root_name in ("permissions", "capability_permissions"):
        root = data.get(root_name)
        found, value = _lookup_in_mapping(root, capability)
        if found:
            return True, value
    # Some prototype policies put capability keys at the document root.
    found, value = _lookup_in_mapping(data, capability)
    return found, value


def _lookup_in_mapping(root: Any, capability: str) -> tuple[bool, Any]:
    if not isinstance(root, dict):
        return False, None
    # Policies written by the prototype use dotted keys verbatim.
    if capability in root:
        return True, root[capability]
    current: Any = root
    for part in capability.split("."):
        if not isinstance(current, dict) or part not in current:
            return False, None
        current = current[part]
    return True, current


def _normalise_decision(raw: Any) -> Optional[str]:
    if isinstance(raw, dict):
        raw = raw.get("decision", raw.get("control"))
    if not isinstance(raw, str):
        return None
    value = raw.strip().lower()
    if value in _ALLOW_WORDS:
        return "allow"
    if value in _ASK_WORDS:
        return "ask"
    if value in _DENY_WORDS:
        return "deny"
    if value in _DECISIONS:
        return value
    return None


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
    return {"key": key, "value": get_path(data, key)}


def set_policy(layout: ProjectLayout, key: str, value: Any) -> dict[str, Any]:
    """Create or update one Policy item after validating the whole document."""
    _require_key(key)
    data = _read_policy(layout)
    parsed = parse_scalar(value) if isinstance(value, str) else value
    previous, new_value = set_path(data, key, parsed)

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

    The capability path is looked up in ``permissions`` first, then in
    ``capability_permissions``; an unknown capability falls back to ``ask``.
    This is explicitly a sandbox simulation and never executes a capability.
    """
    if not isinstance(capability, str) or not capability.strip():
        raise CommandError(
            ErrorCode.INVALID_INPUT,
            "capability must be a non-empty dotted path",
        )
    capability = capability.strip()
    data = _read_policy(layout)
    found, raw = _lookup_permission(data, capability)
    decision = _normalise_decision(raw) if found else None
    fallback = decision is None
    if fallback:
        decision = "ask"
    return {
        "capability": capability,
        "decision": decision,
        "allowed": decision == "allow",
        "requires_confirmation": decision == "ask",
        "source": POLICY_SOURCE,
        "fallback": fallback,
        "sandbox": True,
        "prototype": True,
    }
