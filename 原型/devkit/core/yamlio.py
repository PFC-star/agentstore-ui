"""YAML and dotted-key helpers used by Config, Policy and resources."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Iterable, Optional

import yaml

from .result import CommandError, ErrorCode

SENSITIVE_TOKENS = ("secret", "token", "password", "api_key", "apikey", "credential")


def load_yaml(path: Path, *, default: Any = None) -> Any:
    if not path.exists():
        return default
    try:
        with path.open("r", encoding="utf-8") as handle:
            data = yaml.safe_load(handle)
    except yaml.YAMLError as exc:
        raise CommandError(
            ErrorCode.PARSE_ERROR,
            f"invalid YAML in {path}: {exc}",
            remediation=[f"fix {path}"],
        )
    except OSError as exc:
        raise CommandError(ErrorCode.IO_ERROR, f"cannot read {path}: {exc}")
    return default if data is None else data


def dump_yaml(data: Any) -> str:
    class IndentedSafeDumper(yaml.SafeDumper):
        def increase_indent(self, flow: bool = False, indentless: bool = False) -> int:
            return super().increase_indent(flow, False)

    return yaml.dump(
        data,
        Dumper=IndentedSafeDumper,
        sort_keys=False,
        allow_unicode=True,
        default_flow_style=False,
        indent=2,
    )


def flatten(data: Any, prefix: str = "") -> list[tuple[str, Any]]:
    rows: list[tuple[str, Any]] = []
    if isinstance(data, dict):
        for key, value in data.items():
            child = f"{prefix}.{key}" if prefix else str(key)
            if isinstance(value, dict) and value:
                rows.extend(flatten(value, child))
            else:
                rows.append((child, value))
    elif prefix:
        rows.append((prefix, data))
    return rows


def get_path(data: Any, key: str) -> Any:
    current = data
    parts = key.split(".")
    for index, part in enumerate(parts):
        if not isinstance(current, dict) or part not in current:
            raise CommandError(
                ErrorCode.NOT_FOUND,
                f"key not found: {key}",
                remediation=[f"available keys: {', '.join(k for k, _ in flatten(data))}"],
            )
        current = current[part]
        if index < len(parts) - 1 and not isinstance(current, dict):
            raise CommandError(
                ErrorCode.INVALID_VALUE,
                f"cannot traverse scalar value at {'.'.join(parts[: index + 1])}",
            )
    return current


def set_path(data: dict, key: str, value: Any) -> tuple[Any, Any]:
    """Set a dotted key, creating missing mappings.

    Returns (previous_value, new_value).  Replacing an existing scalar/list
    with a mapping is rejected, mirroring the documented Config/Policy rule.
    """
    parts = key.split(".")
    current: Any = data
    for index, part in enumerate(parts[:-1]):
        if part not in current:
            current[part] = {}
        elif not isinstance(current[part], dict):
            raise CommandError(
                ErrorCode.INVALID_VALUE,
                f"cannot replace scalar or list at {'.'.join(parts[: index + 1])} with a mapping",
            )
        current = current[part]
    leaf = parts[-1]
    previous = current.get(leaf)
    current[leaf] = value
    return previous, value


def parse_scalar(raw: str) -> Any:
    """Parse a new Config value using the documented JSON-like rules."""
    text = raw.strip()
    if text.lower() in ("true", "false"):
        return text.lower() == "true"
    if re.fullmatch(r"-?\d+", text):
        return int(text)
    if re.fullmatch(r"-?\d+\.\d+", text):
        return float(text)
    if text.startswith("[") or text.startswith("{"):
        try:
            parsed = yaml.safe_load(text)
        except yaml.YAMLError:
            return raw
        if isinstance(parsed, (list, dict)):
            return parsed
    return raw


def coerce_like(existing: Any, raw: str) -> Any:
    """Preserve the type of an existing field when setting a value."""
    if isinstance(existing, bool):
        if raw.strip().lower() in ("true", "yes", "1"):
            return True
        if raw.strip().lower() in ("false", "no", "0"):
            return False
        raise CommandError(ErrorCode.INVALID_VALUE, "expected true or false")
    if isinstance(existing, int) and not isinstance(existing, bool):
        try:
            return int(raw)
        except ValueError:
            raise CommandError(ErrorCode.INVALID_VALUE, "expected an integer")
    if isinstance(existing, float):
        try:
            return float(raw)
        except ValueError:
            raise CommandError(ErrorCode.INVALID_VALUE, "expected a number")
    if isinstance(existing, (list, dict)):
        parsed = parse_scalar(raw)
        if not isinstance(parsed, type(existing)):
            raise CommandError(
                ErrorCode.INVALID_VALUE,
                f"expected a {'list' if isinstance(existing, list) else 'object'} value",
            )
        return parsed
    return raw


def is_sensitive_key(key: str) -> bool:
    lowered = key.lower()
    return any(token in lowered for token in SENSITIVE_TOKENS)


def mask_value(value: Any) -> str:
    text = str(value)
    if not text:
        return ""
    if len(text) <= 4:
        return "****"
    return text[:2] + "*" * max(4, len(text) - 4) + text[-2:]


def redact(data: Any) -> Any:
    if isinstance(data, dict):
        return {
            key: mask_value(value) if is_sensitive_key(str(key)) else redact(value)
            for key, value in data.items()
        }
    if isinstance(data, list):
        return [redact(item) for item in data]
    return data


def find_secret_paths(data: Any, prefix: str = "") -> list[str]:
    found: list[str] = []
    if isinstance(data, dict):
        for key, value in data.items():
            path = f"{prefix}.{key}" if prefix else str(key)
            if is_sensitive_key(str(key)) and value not in (None, ""):
                found.append(path)
            found.extend(find_secret_paths(value, path))
    elif isinstance(data, list):
        for index, item in enumerate(data):
            found.extend(find_secret_paths(item, f"{prefix}[{index}]"))
    return found
