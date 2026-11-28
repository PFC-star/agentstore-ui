"""Local Tool lifecycle services.

A local Tool is ``tools/local/<name>/`` with a fixed ``tool.py`` entry.
``list`` and ``validate`` only read the source with :mod:`ast`; project Python
is never imported.  Every mutation is a single :class:`FileTransaction` so a
failed create or delete leaves both the Tool directory and Node references
untouched.
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

from ..core.layout import ProjectLayout, node_refs
from ..core.result import CommandError, ErrorCode
from ..core.txn import FileTransaction
from ..core.validation import ValidationReport, validate_mcp, validate_tool
from ..core.yamlio import dump_yaml
from .base import ProjectService, ensure_absent, require_id
from .mcp import list_servers

_DECORATED_NAMES = ("tool", "mcp_tool")


# ---------------------------------------------------------------------------
# Scaffolding
# ---------------------------------------------------------------------------

def _tool_py_template(name: str) -> str:
    return (
        "from typing import Any\n\nfrom devkit.decorators import tool\n\n\n"
        "@tool(\n"
        f'    name="{name}",\n'
        '    description="Describe what this Tool does.",\n'
        "    input_schema={\n        \"type\": \"object\",\n        \"properties\": {\n"
        "            \"query\": {\n                \"type\": \"string\",\n"
        "                \"description\": \"Describe this parameter.\",\n            },\n"
        "        },\n        \"required\": [\"query\"],\n    },\n"
        "    output_schema={\n        \"type\": \"object\",\n        \"properties\": {\n"
        "            \"ok\": {\n                \"type\": \"boolean\",\n"
        "                \"description\": \"Whether the call completed successfully.\",\n            },\n"
        "        },\n        \"required\": [\"ok\"],\n    },\n"
        "    capabilities=[],\n    timeout=\"30s\",\n    max_retries=0,\n)\n"
        "def run(query: str) -> dict[str, Any]:\n"
        f'    raise NotImplementedError("Implement {name}")\n'
    )


# ---------------------------------------------------------------------------
# Read-only helpers (never import project code)
# ---------------------------------------------------------------------------

def _decorator_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Call):
        return _decorator_name(node.func)
    if isinstance(node, ast.Attribute):
        return node.attr
    return ""


def _clean(text: str) -> str:
    return " ".join(text.split())


def _describe_tool(tool_py: Path) -> tuple[str, dict[str, Any]]:
    try:
        source = tool_py.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(tool_py))
    except (OSError, UnicodeDecodeError, SyntaxError):
        return "", {}
    functions = [
        node for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]
    decorated = [
        node for node in functions
        if any(_decorator_name(item) in _DECORATED_NAMES for item in node.decorator_list)
    ]
    if not decorated:
        return "", {}
    function = decorated[0]
    metadata: dict[str, Any] = {}
    for decorator in function.decorator_list:
        if not isinstance(decorator, ast.Call) or _decorator_name(decorator) != "tool":
            continue
        for keyword_arg in decorator.keywords:
            if keyword_arg.arg:
                try:
                    metadata[keyword_arg.arg] = ast.literal_eval(keyword_arg.value)
                except (ValueError, TypeError):
                    metadata[keyword_arg.arg] = None
    return function.name, metadata


def _relative(layout: ProjectLayout, path: Path) -> str:
    try:
        return path.relative_to(layout.root).as_posix()
    except ValueError:  # pragma: no cover - paths come from the layout
        return str(path)


def _ref_value(item: Any) -> str:
    if isinstance(item, str):
        return item
    if isinstance(item, dict):
        for key in ("ref", "id", "name"):
            value = item.get(key)
            if isinstance(value, str):
                return value
    return ""


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def list_tools(layout: ProjectLayout) -> dict[str, list[dict[str, Any]]]:
    """List local Tools and MCP servers without importing project Python."""
    service = ProjectService(layout.root)
    local: list[dict[str, Any]] = []
    for name in layout.tool_names():
        entry_path = layout.tool_py(name)
        function, metadata = _describe_tool(entry_path)
        local.append({
            "name": name,
            "entry": _relative(layout, entry_path),
            "function": function,
            "refs": service.refs_to("tools", name),
            "description": str(metadata.get("description") or ""),
            "timeout": metadata.get("timeout"),
            "max_retries": metadata.get("max_retries"),
            "capabilities": metadata.get("capabilities") or [],
        })
    mcp = [
        {
            "name": server["name"],
            "type": server.get("type", ""),
            "state": server["state"],
            "auth": server.get("auth", ""),
            "discovered": server["discovered"],
            "enabled": server["enabled"],
            "endpoint": server["endpoint"],
        }
        for server in list_servers(layout)
    ]
    return {"local": local, "mcp": mcp}


def create_tool(layout: ProjectLayout, name: str) -> dict[str, Any]:
    """Atomically create a local Tool scaffold and return its record."""
    require_id(name, kind="Tool")
    directory = layout.tool_dir(name)
    ensure_absent(directory, message=f"Tool already exists: {name}")
    tx = FileTransaction(layout.root)
    tx.write_text(layout.tool_py(name), _tool_py_template(name))
    tx.commit()
    function, metadata = _describe_tool(layout.tool_py(name))
    return {
        "name": name,
        "entry": _relative(layout, layout.tool_py(name)),
        "function": function or "run",
        "refs": [],
        "description": str(metadata.get("description") or ""),
        "timeout": metadata.get("timeout"),
        "max_retries": metadata.get("max_retries"),
        "capabilities": metadata.get("capabilities") or [],
    }


def validate_tools(layout: ProjectLayout, name: str = "") -> ValidationReport:
    """Validate one local Tool, or all local Tools and MCP servers."""
    if name:
        if name not in layout.tool_names():
            report = ValidationReport(f"tool.{name}")
            report.add("unresolved_reference", layout.local_tools_dir,
                       f"Tool does not exist: {name}")
            return report
        return validate_tool(layout, name)
    report = ValidationReport("tool")
    for tool_name in layout.tool_names():
        report.extend(validate_tool(layout, tool_name))
    for server_name in layout.mcp_names():
        report.extend(validate_mcp(layout, server_name))
    return report


def delete_tool(layout: ProjectLayout, name: str) -> dict[str, Any]:
    """Delete a local Tool and repair Node references in one transaction.

    ``tools/mcp/`` is never touched, even when a server shares the name.
    """
    if name not in layout.tool_names():
        raise CommandError(
            ErrorCode.NOT_FOUND,
            f"Tool not found: {name}",
            remediation=["run `tool list` to see available local Tools"],
        )
    service = ProjectService(layout.root)
    owners = service.refs_to("tools", name)
    touched: list[str] = []
    tx = FileTransaction(layout.root)
    for ability in layout.abilities():
        for node in layout.nodes(ability.id):
            if name not in node_refs(node.data, "tools"):
                continue
            raw = node.data.get("tools") or []
            if not isinstance(raw, list):
                continue
            filtered = [item for item in raw if _ref_value(item) != name]
            node.data["tools"] = filtered
            tx.write_text(node.path, dump_yaml(node.data))
            touched.append(_relative(layout, node.path))
    tx.delete(layout.tool_dir(name), tree=True)
    tx.commit()
    return {
        "tool": name,
        "name": name,
        "path": f"tools/local/{name}",
        "owners": owners,
        "touched": touched,
    }


def rename_tool(layout: ProjectLayout, name: str, new_name: str) -> dict[str, Any]:
    from .base import rename_project_resource
    return rename_project_resource(layout, "tool", name, new_name)
