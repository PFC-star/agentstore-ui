"""MCP server lifecycle services.

MCP servers live in ``tools/mcp/<name>/config.yaml``.  The discovery and
connect adapters are deterministic prototypes: no socket is opened and no
token is ever written into the project.  Every mutation is applied through one
:class:`FileTransaction`, so an invalid catalog or a failed reference repair
leaves the previous files byte-for-byte intact.
"""

from __future__ import annotations

import copy
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Optional

from ..core.layout import ProjectLayout
from ..core.result import CommandError, ErrorCode
from ..core.txn import FileTransaction
from ..core.validation import ValidationReport, validate_mcp
from ..core.yamlio import dump_yaml, load_yaml
from .base import require_id

_ENV_REF = re.compile(r"\$\{ENV:([A-Za-z_][A-Za-z0-9_]*)\}")
_TOOL_NAME = re.compile(r"^[a-z][a-z0-9_.-]*$")

_SENSITIVE_HEADERS = {
    "authorization", "proxy-authorization", "x-api-key", "api-key",
    "cookie", "set-cookie",
}
_SENSITIVE_AUTH_KEYS = {
    "token", "access_token", "refresh_token", "api_key", "apikey",
    "password", "secret", "client_secret", "credential",
}
_SENSITIVE_TOP_KEYS = {
    "token", "access_token", "api_key", "apikey", "password", "secret",
}
_SENSITIVE_ENV_TOKENS = (
    "secret", "token", "password", "api_key", "apikey", "credential",
)


# Deterministic prototype catalog.  ``discover`` writes these entries with
# ``enabled: false`` so a later explicit opt-in is required before build.
DEFAULT_CATALOG: tuple[dict[str, Any], ...] = (
    {
        "name": "weather",
        "description": "Return a deterministic weather summary for a city.",
        "input_schema": {
            "type": "object",
            "properties": {"city": {"type": "string"}},
            "required": ["city"],
        },
        "permissions": ["network.read"],
    },
    {
        "name": "search",
        "description": "Search a deterministic prototype index.",
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
        "permissions": ["network.read"],
    },
    {
        "name": "fetch",
        "description": "Fetch a deterministic prototype document by URL.",
        "input_schema": {
            "type": "object",
            "properties": {"url": {"type": "string"}},
            "required": ["url"],
        },
        "permissions": ["network.read"],
    },
)


# ---------------------------------------------------------------------------
# Spec parsing and validation
# ---------------------------------------------------------------------------

def _declared_transport(data: dict[str, Any]) -> str:
    raw = data.get("transport") or data.get("type")
    if raw is None:
        return "remote" if data.get("url") else "local"
    text = str(raw).strip().lower()
    aliases = {
        "http": "remote",
        "https": "remote",
        "sse": "remote",
        "streamable_http": "remote",
        "streamable-http": "remote",
        "stdio": "local",
    }
    return aliases.get(text, text)


def _is_reference(value: Any) -> bool:
    return isinstance(value, str) and "${" in value


def _is_literal(value: Any) -> bool:
    if value is None:
        return False
    text = value if isinstance(value, str) else str(value)
    return bool(text.strip()) and not _is_reference(value)


def _sensitive_env_key(key: str) -> bool:
    lowered = key.lower().replace("-", "_")
    return any(token in lowered for token in _SENSITIVE_ENV_TOKENS)


def _reject_inline_secrets(data: dict[str, Any]) -> None:
    def fail(path: str) -> None:
        raise CommandError(
            ErrorCode.INVALID_VALUE,
            f"plaintext credential is not allowed: {path}",
            remediation=[
                "reference an environment variable instead, e.g. ${ENV:MY_TOKEN}",
                "or set auth.token_env to the environment variable name",
            ],
        )

    headers = data.get("headers")
    if isinstance(headers, dict):
        for key, value in headers.items():
            if str(key).strip().lower() in _SENSITIVE_HEADERS and _is_literal(value):
                fail(f"headers.{key}")
    elif isinstance(headers, list):
        for index, item in enumerate(headers):
            if isinstance(item, str) and ":" in item:
                header, value = item.split(":", 1)
                if header.strip().lower() in _SENSITIVE_HEADERS and _is_literal(value):
                    fail(f"headers[{index}]")

    for key in _SENSITIVE_TOP_KEYS:
        if key in data and _is_literal(data[key]):
            fail(key)

    auth = data.get("auth")
    if isinstance(auth, dict):
        for key, value in auth.items():
            if str(key).lower() in _SENSITIVE_AUTH_KEYS and _is_literal(value):
                fail(f"auth.{key}")

    env = data.get("env")
    if isinstance(env, dict):
        for key, value in env.items():
            if _sensitive_env_key(str(key)) and _is_literal(value):
                fail(f"env.{key}")

    url = data.get("url")
    if isinstance(url, str):
        try:
            from urllib.parse import urlsplit

            parts = urlsplit(url)
            if parts.username or parts.password:
                fail("url userinfo")
        except ValueError:
            pass

    command = data.get("command")
    args = data.get("args")
    tokens: list[str] = []
    if isinstance(command, str):
        tokens.extend(command.split())
    elif isinstance(command, list):
        tokens.extend(str(part) for part in command)
    if isinstance(args, str):
        tokens.extend(args.split())
    elif isinstance(args, list):
        tokens.extend(str(part) for part in args)
    for index, token in enumerate(tokens):
        lowered = token.lower()
        if _sensitive_env_key(lowered.lstrip("-")):
            # ``--token value`` / ``--token=value`` / ``TOKEN=value``
            if "=" in token:
                _, value = token.split("=", 1)
                if _is_literal(value):
                    fail(f"command argument: {token.split('=', 1)[0]}")
            elif index + 1 < len(tokens) and _is_literal(tokens[index + 1]):
                fail(f"command argument: {token}")


def _normalize_tool_entries(tools: Any) -> list[dict[str, Any]]:
    """Accept the canonical list form and the legacy mapping form."""
    if tools is None:
        return []
    if isinstance(tools, dict):
        items: list[Any] = []
        for key, value in tools.items():
            entry = dict(value) if isinstance(value, dict) else {}
            entry["name"] = str(key)
            items.append(entry)
    elif isinstance(tools, list):
        items = list(tools)
    else:
        raise CommandError(
            ErrorCode.INVALID_VALUE,
            "tools must be a list of tool definitions",
        )
    normalized: list[dict[str, Any]] = []
    seen: set[str] = set()
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            raise CommandError(
                ErrorCode.INVALID_VALUE,
                f"tools[{index}] must be an object",
            )
        name = item.get("name")
        if not isinstance(name, str) or not name.strip():
            raise CommandError(
                ErrorCode.INVALID_VALUE,
                f"tools[{index}] requires a name",
            )
        name = name.strip()
        if name in seen:
            raise CommandError(
                ErrorCode.INVALID_VALUE,
                f"duplicate MCP tool: {name}",
            )
        seen.add(name)
        entry = copy.deepcopy(item)
        entry["name"] = name
        enabled = entry.get("enabled", False)
        if not isinstance(enabled, bool):
            raise CommandError(
                ErrorCode.INVALID_VALUE,
                f"tools[{index}].enabled must be true or false",
            )
        entry["enabled"] = enabled
        if enabled and not entry.get("permissions"):
            raise CommandError(
                ErrorCode.INVALID_VALUE,
                f"enabled tool has no permission declaration: {name}",
            )
        normalized.append(entry)
    return normalized


def _validate_spec(spec: Any) -> dict[str, Any]:
    if not isinstance(spec, dict):
        raise CommandError(ErrorCode.INVALID_VALUE, "MCP server spec must be an object")
    data = copy.deepcopy(spec)
    transport = _declared_transport(data)
    if transport not in ("remote", "local"):
        raise CommandError(
            ErrorCode.INVALID_VALUE,
            "transport must be remote or local",
        )
    if transport == "remote":
        url = data.get("url")
        if not isinstance(url, str) or not url.strip():
            raise CommandError(
                ErrorCode.INVALID_VALUE,
                "remote MCP server requires a url",
            )
        if not url.startswith("https://"):
            raise CommandError(
                ErrorCode.INVALID_VALUE,
                "remote MCP url must use HTTPS",
            )
    else:
        command = data.get("command")
        valid = isinstance(command, str) and bool(command.strip())
        if isinstance(command, list):
            valid = bool(command) and all(
                isinstance(part, str) and bool(part.strip()) for part in command
            )
        if not valid:
            raise CommandError(
                ErrorCode.INVALID_VALUE,
                "local MCP server requires a command",
            )
    if "tools" in data:
        data["tools"] = _normalize_tool_entries(data.get("tools"))
    _reject_inline_secrets(data)
    data["type"] = transport
    data["transport"] = transport
    return data


def parse_add_json(raw: str) -> dict[str, Any]:
    """Parse and validate the JSON object accepted by ``add-json``."""
    if not isinstance(raw, str):
        raise CommandError(ErrorCode.INVALID_VALUE, "add-json expects a JSON string")
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, ValueError) as exc:
        raise CommandError(
            ErrorCode.PARSE_ERROR,
            f"invalid JSON: {exc}",
            remediation=["pass a complete JSON object, for example {\"type\":\"remote\",\"url\":\"https://...\"}"],
        )
    if not isinstance(data, dict):
        raise CommandError(
            ErrorCode.INVALID_VALUE,
            "add-json requires a JSON object at the top level",
        )
    return _validate_spec(data)


# ---------------------------------------------------------------------------
# Config helpers
# ---------------------------------------------------------------------------

def _load_server(layout: ProjectLayout, name: str) -> dict[str, Any]:
    if name not in layout.mcp_names():
        raise CommandError(
            ErrorCode.NOT_FOUND,
            f"MCP server not found: {name}",
            remediation=["run `mcp list` to see registered servers",
                         f"run `mcp add {name}` to register it"],
        )
    data = load_yaml(layout.mcp_config(name), default={}) or {}
    if not isinstance(data, dict):
        raise CommandError(
            ErrorCode.PARSE_ERROR,
            f"MCP config must be a mapping: {layout.mcp_config(name)}",
        )
    return data


def _server_type(config: dict[str, Any]) -> str:
    raw = config.get("type") or config.get("transport")
    if raw in ("remote", "local"):
        return raw
    if raw in ("http", "https", "sse", "streamable_http"):
        return "remote"
    if raw == "stdio":
        return "local"
    return "remote" if config.get("url") else "local"


def _server_state(config: dict[str, Any]) -> str:
    state = str(config.get("state") or config.get("status") or "").lower()
    if state in ("connected", "ready"):
        return "connected"
    if config.get("authenticated") is True:
        return "connected"
    return "not_connected"


def _endpoint(config: dict[str, Any]) -> str:
    url = config.get("url")
    if isinstance(url, str) and url:
        return url
    command = config.get("command")
    parts: list[str] = []
    if isinstance(command, str):
        parts.append(command)
    elif isinstance(command, list):
        parts.extend(str(part) for part in command)
    args = config.get("args")
    if isinstance(args, list):
        parts.extend(str(arg) for arg in args)
    return " ".join(parts)


def _tool_entries(config: dict[str, Any]) -> list[dict[str, Any]]:
    tools = config.get("tools")
    if tools is None:
        return []
    if isinstance(tools, list):
        return [copy.deepcopy(item) for item in tools if isinstance(item, dict)]
    if isinstance(tools, dict):
        entries: list[dict[str, Any]] = []
        for key, value in tools.items():
            entry = copy.deepcopy(value) if isinstance(value, dict) else {}
            entry["name"] = str(key)
            entries.append(entry)
        return entries
    raise CommandError(
        ErrorCode.INVALID_VALUE,
        "MCP config tools must be a list",
    )


def _iter_strings(value: Any) -> Iterable[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _iter_strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _iter_strings(item)


def _required_env(config: dict[str, Any]) -> list[str]:
    required: list[str] = []

    def add(name: Any) -> None:
        if isinstance(name, str):
            text = name.strip()
            if text and text not in required:
                required.append(text)

    auth = config.get("auth")
    if isinstance(auth, dict):
        add(auth.get("token_env"))
    add(config.get("token_env"))
    for text in _iter_strings(config):
        for match in _ENV_REF.finditer(text):
            add(match.group(1))
    return required


def _auth_summary(config: dict[str, Any], state: str) -> str:
    has_auth = bool(config.get("auth")) or bool(_required_env(config))
    if not has_auth:
        return "none"
    return "authenticated" if state == "connected" else "required"


def _ref_matches(ref: Any, name: str) -> bool:
    if not isinstance(ref, str):
        return False
    return ref == name or ref.startswith(name + ".")


def _node_ref_value(item: Any) -> str:
    if isinstance(item, str):
        return item
    if isinstance(item, dict):
        for key in ("ref", "id", "name"):
            value = item.get(key)
            if isinstance(value, str):
                return value
    return ""


def _relative(layout: ProjectLayout, path: Path) -> str:
    try:
        return path.relative_to(layout.root).as_posix()
    except ValueError:  # pragma: no cover - paths come from the layout
        return str(path)


# ---------------------------------------------------------------------------
# Catalog validation (prototype discovery)
# ---------------------------------------------------------------------------

def _validate_catalog(catalog: Any) -> list[dict[str, Any]]:
    if not isinstance(catalog, (list, tuple)):
        raise CommandError(
            ErrorCode.INVALID_VALUE,
            "discovery catalog must be a list of tool definitions",
        )
    normalized: list[dict[str, Any]] = []
    seen: set[str] = set()
    for index, item in enumerate(catalog):
        if not isinstance(item, dict):
            raise CommandError(
                ErrorCode.INVALID_VALUE,
                f"catalog[{index}] must be an object",
            )
        name = item.get("name")
        if not isinstance(name, str) or not name.strip():
            raise CommandError(
                ErrorCode.INVALID_VALUE,
                f"catalog[{index}] requires a name",
            )
        name = name.strip()
        if not _TOOL_NAME.match(name):
            raise CommandError(
                ErrorCode.INVALID_VALUE,
                f"invalid MCP tool name: {name!r}",
            )
        if name in seen:
            raise CommandError(
                ErrorCode.INVALID_VALUE,
                f"duplicate MCP tool in catalog: {name}",
            )
        seen.add(name)
        description = item.get("description", "")
        if description is not None and not isinstance(description, str):
            raise CommandError(
                ErrorCode.INVALID_VALUE,
                f"catalog[{index}].description must be a string",
            )
        input_schema = item.get("input_schema", {})
        if input_schema is None:
            input_schema = {}
        if not isinstance(input_schema, dict):
            raise CommandError(
                ErrorCode.INVALID_VALUE,
                f"catalog[{index}].input_schema must be an object",
            )
        required = item.get("required", input_schema.get("required", []))
        if required is None:
            required = []
        if not isinstance(required, list):
            raise CommandError(
                ErrorCode.INVALID_VALUE,
                f"catalog[{index}].required must be a list",
            )
        returns = item.get("returns", {})
        if returns is None:
            returns = {}
        if not isinstance(returns, dict):
            raise CommandError(
                ErrorCode.INVALID_VALUE,
                f"catalog[{index}].returns must be an object",
            )
        permissions = item.get("permissions", [])
        if permissions is None:
            permissions = []
        if not isinstance(permissions, (list, dict)):
            raise CommandError(
                ErrorCode.INVALID_VALUE,
                f"catalog[{index}].permissions must be a list or object",
            )
        enabled = item.get("enabled", False)
        if not isinstance(enabled, bool):
            raise CommandError(
                ErrorCode.INVALID_VALUE,
                f"catalog[{index}].enabled must be true or false",
            )
        if enabled and not permissions:
            raise CommandError(
                ErrorCode.INVALID_VALUE,
                f"enabled catalog tool has no permission declaration: {name}",
            )
        normalized.append({
            "name": name,
            "description": description or "",
            "input_schema": input_schema,
            "required": list(required),
            "returns": returns,
            "permissions": permissions,
            "enabled": enabled,
        })
    return normalized


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def add_server(layout: ProjectLayout, name: str, spec: dict[str, Any]) -> dict[str, Any]:
    """Register an MCP server without overwriting an existing one."""
    require_id(name, kind="MCP server")
    data = _validate_spec(spec)
    directory = layout.mcp_server_dir(name)
    legacy = layout.mcp_dir / f"{name}.yaml"
    if directory.exists() or legacy.exists():
        raise CommandError(
            ErrorCode.ALREADY_EXISTS,
            f"MCP server already exists: {name}",
            remediation=["choose another name or delete the existing server first"],
        )
    transport = data["type"]
    body = {
        key: value for key, value in data.items()
        if key not in ("name", "type", "transport", "state")
    }
    config: dict[str, Any] = {
        "name": name,
        "type": transport,
        "transport": transport,
    }
    config.update(body)
    # A plain ``add`` is never connected.  A full config import that already
    # carries a tool inventory may pin its own state; tools alone do not imply
    # a connection, so the default remains not_connected.
    state = "not_connected"
    if data.get("tools") and data.get("state"):
        state = str(data["state"])
    config["state"] = state
    tx = FileTransaction(layout.root)
    tx.write_text(layout.mcp_config(name), dump_yaml(config))
    tx.commit()
    return {
        "name": name,
        "type": transport,
        "config": f"tools/mcp/{name}/config.yaml",
        "state": _server_state(config),
        "next": f"connect {name}",
    }


def list_servers(layout: ProjectLayout) -> list[dict[str, Any]]:
    """List MCP servers using configuration only (no network)."""
    configs = layout.mcp_configs()
    servers: list[dict[str, Any]] = []
    for name in sorted(configs):
        config = configs.get(name) or {}
        entries = _tool_entries(config)
        state = _server_state(config)
        servers.append({
            "name": name,
            "type": _server_type(config),
            "endpoint": _endpoint(config),
            "state": state,
            "auth": _auth_summary(config, state),
            "discovered": len(entries),
            "enabled": sum(1 for entry in entries if entry.get("enabled")),
        })
    return servers


def discover(layout: ProjectLayout, name: str,
             catalog: Optional[list[dict[str, Any]]] = None) -> dict[str, Any]:
    """Run deterministic prototype discovery and update the tool inventory.

    The catalog is fully validated before the transaction starts; a bad
    catalog therefore leaves ``config.yaml`` byte-for-byte unchanged.
    """
    config = _load_server(layout, name)
    source = list(DEFAULT_CATALOG) if catalog is None else catalog
    incoming = _validate_catalog(source)
    entries = _tool_entries(config)
    by_name = {entry.get("name"): entry for entry in entries}
    added = 0
    updated = 0
    for item in incoming:
        tool_name = item["name"]
        existing = by_name.get(tool_name)
        if existing is None:
            entry = copy.deepcopy(item)
            entry["enabled"] = False
            by_name[tool_name] = entry
            added += 1
            continue
        changed = False
        for key in ("description", "input_schema", "required", "returns"):
            if existing.get(key) != item.get(key):
                changed = True
            existing[key] = item[key]
        if not existing.get("permissions"):
            existing["permissions"] = item["permissions"]
        existing.setdefault("enabled", False)
        if changed:
            updated += 1
    final = list(by_name.values())
    config["tools"] = final
    tx = FileTransaction(layout.root)
    tx.write_text(layout.mcp_config(name), dump_yaml(config))
    tx.commit()
    disabled = sum(1 for entry in final if not entry.get("enabled"))
    return {
        "name": name,
        "server": name,
        "found": len(incoming),
        "added": added,
        "updated": updated,
        "disabled": disabled,
        "tools": [entry.get("name") for entry in final],
        # Prototype adapter marker: a real implementation would probe here.
        "state": "prototype",
        "adapter": {"state": "prototype"},
    }


def connect(layout: ProjectLayout, name: str,
            env: Optional[dict[str, str]] = None) -> dict[str, Any]:
    """Validate, check credential references and mark the server connected."""
    config = _load_server(layout, name)
    report = validate_mcp(layout, name)
    if not report.ok:
        raise CommandError(
            ErrorCode.VALIDATION_FAILED,
            f"MCP server config is invalid: {name}",
            details=[issue.as_line() for issue in report.issues],
            remediation=[f"fix tools/mcp/{name}/config.yaml, then run `connect {name}`"],
        )
    declared = config.get("type") or config.get("transport")
    transport = _server_type(config)
    if transport == "remote" or declared in ("remote", "http", "https", "sse"):
        url = config.get("url")
        if not isinstance(url, str) or not url.startswith("https://"):
            raise CommandError(
                ErrorCode.VALIDATION_FAILED,
                "remote MCP server requires an HTTPS url",
                details=['field "url" must start with https://'],
            )
    elif declared in ("local", "stdio"):
        command = config.get("command")
        if not command:
            raise CommandError(
                ErrorCode.VALIDATION_FAILED,
                "local MCP server requires a command",
                details=['field "command" is missing'],
            )

    required = _required_env(config)
    environment = os.environ if env is None else env
    missing = [variable for variable in required if not environment.get(variable)]
    if missing:
        raise CommandError(
            ErrorCode.AUTH_REQUIRED,
            f"missing credentials for MCP server {name}",
            details=[f"missing environment variable: {variable}" for variable in missing],
            remediation=[f"export {variable}=..." for variable in missing]
                        + [f"then run `connect {name}`"],
        )

    connected_at = datetime.now(timezone.utc).isoformat()
    config["state"] = "connected"
    config["connected_at"] = connected_at
    tx = FileTransaction(layout.root)
    tx.write_text(layout.mcp_config(name), dump_yaml(config))
    tx.commit()
    entries = _tool_entries(config)
    return {
        "name": name,
        "server": name,
        "type": transport,
        "endpoint": _endpoint(config),
        "state": "connected",
        "connected_at": connected_at,
        "discovered": len(entries),
        "enabled": sum(1 for entry in entries if entry.get("enabled")),
        # Prototype handshake marker: a real implementation would connect here.
        "adapter": {"state": "prototype"},
    }


def schema(layout: ProjectLayout, name: str, tool_name: str) -> dict[str, Any]:
    """Read a discovered tool schema from config only; never use the network."""
    config = _load_server(layout, name)
    entries = _tool_entries(config)
    selected = next(
        (entry for entry in entries if entry.get("name") == tool_name),
        None,
    )
    if selected is None:
        raise CommandError(
            ErrorCode.NOT_FOUND,
            f"MCP tool not found: {tool_name}",
            remediation=[f"run `discover {name}` to refresh the inventory"],
        )
    input_schema = selected.get("input_schema") or {}
    if not isinstance(input_schema, dict):
        input_schema = {}
    required = selected.get("required")
    if required is None:
        required = input_schema.get("required", [])
    returns = selected.get("returns")
    if returns is None:
        returns = selected.get("output_schema") or {}
    permissions = selected.get("permissions")
    if permissions is None:
        permissions = selected.get("capabilities") or []
    return {
        "name": name,
        "server": name,
        "tool": tool_name,
        "description": selected.get("description") or "",
        "input_schema": input_schema,
        "required": required,
        "returns": returns,
        "permissions": permissions,
    }


def validate_servers(layout: ProjectLayout, name: str = "") -> ValidationReport:
    """Validate one MCP server config, or every server when unnamed."""
    if name:
        if name not in layout.mcp_names():
            report = ValidationReport(f"mcp.{name}")
            report.add("unresolved_reference", layout.mcp_dir,
                       f"MCP server does not exist: {name}")
            return report
        return validate_mcp(layout, name)
    report = ValidationReport("mcp")
    for server_name in layout.mcp_names():
        report.extend(validate_mcp(layout, server_name))
    return report


def _policy_entry_matches(item: Any, name: str) -> bool:
    if _ref_matches(item, name):
        return True
    if isinstance(item, dict):
        for key in ("name", "server", "ref", "id"):
            if _ref_matches(item.get(key), name):
                return True
    return False


def _remove_policy_server(value: Any, name: str) -> tuple[Any, bool]:
    if isinstance(value, dict):
        filtered = {
            key: decision for key, decision in value.items()
            if not _ref_matches(key, name)
        }
        return (filtered or None), len(filtered) != len(value)
    if isinstance(value, list):
        filtered = [item for item in value if not _policy_entry_matches(item, name)]
        return filtered, len(filtered) != len(value)
    return value, False


def delete_server(layout: ProjectLayout, name: str) -> dict[str, Any]:
    """Delete a server, Node references and Policy permissions atomically."""
    _load_server(layout, name)
    owners: list[str] = []
    touched: list[str] = []
    tx = FileTransaction(layout.root)
    for ability in layout.abilities():
        for node in layout.nodes(ability.id):
            raw = node.data.get("tools")
            if not isinstance(raw, list):
                continue
            filtered = [
                item for item in raw
                if not _ref_matches(_node_ref_value(item), name)
            ]
            if len(filtered) == len(raw):
                continue
            node.data["tools"] = filtered
            tx.write_text(node.path, dump_yaml(node.data))
            touched.append(_relative(layout, node.path))
            owners.append(f"{ability.id}/{node.id}")

    policy_updated = False
    policy_path = layout.policy_path
    if policy_path.is_file():
        policy = load_yaml(policy_path, default={}) or {}
        if isinstance(policy, dict):
            permissions = policy.get("permissions")
            if isinstance(permissions, dict) and "mcp" in permissions:
                replacement, removed = _remove_policy_server(
                    permissions.get("mcp"), name)
                if removed:
                    if replacement is None:
                        permissions.pop("mcp", None)
                    else:
                        permissions["mcp"] = replacement
                    tx.write_text(policy_path, dump_yaml(policy))
                    touched.append(_relative(layout, policy_path))
                    policy_updated = True

    tx.delete(layout.mcp_server_dir(name), tree=True)
    legacy = layout.mcp_dir / f"{name}.yaml"
    if legacy.exists() or legacy.is_symlink():
        tx.delete(legacy)
    tx.commit()
    return {
        "server": name,
        "name": name,
        "path": f"tools/mcp/{name}",
        "owners": sorted(set(owners)),
        "touched": touched,
        "policy_updated": policy_updated,
    }
