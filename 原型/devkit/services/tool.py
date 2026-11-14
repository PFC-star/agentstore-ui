"""Local Tool lifecycle services.

A local Tool is ``tools/local/<name>/`` with a ``tool.py`` and ``README.md``.
``list`` and ``validate`` only read the source with :mod:`ast`; project Python
is never imported.  Every mutation is a single :class:`FileTransaction` so a
failed create or delete leaves both the Tool directory and Node references
untouched.
"""

from __future__ import annotations

import keyword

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
        f'"""Local TrisMind Tool: {name}.\n\n'
        "Deterministic prototype implementation. Replace the sample body with\n"
        "the real behaviour before shipping the Tool.\n"
        '"""\n\n\n'
        f"def {name}(arg: str) -> dict:\n"
        '    """Return a deterministic prototype result for ``arg``."""\n'
        '    return {"arg": arg, "source": "prototype"}\n\n\n'
        'if __name__ == "__main__":\n'
        "    import json\n\n"
        f'    print(json.dumps({name}("example"), ensure_ascii=False))\n'
    )


def _readme_template(name: str) -> str:
    return (
        f"# {name}\n\n"
        "Local TrisMind Tool.\n\n"
        "## Function\n\n"
        f"`{name}(arg: str) -> dict`\n\n"
        "Returns a deterministic prototype result. Replace the sample body with\n"
        "the real implementation before using this Tool in a build.\n"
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


def _describe_tool(tool_py: Path) -> tuple[str, str]:
    """Return ``(function_name, description)`` using AST only."""
    try:
        source = tool_py.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(tool_py))
    except (OSError, UnicodeDecodeError, SyntaxError):
        return "", ""
    functions = [
        node for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]
    decorated = [
        node for node in functions
        if any(_decorator_name(item) in _DECORATED_NAMES for item in node.decorator_list)
    ]
    chosen = decorated or functions
    module_doc = ast.get_docstring(tree) or ""
    if not chosen:
        return "", _clean(module_doc)
    function = chosen[0]
    description = ast.get_docstring(function) or module_doc
    return function.name, _clean(description)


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
        function, description = _describe_tool(entry_path)
        local.append({
            "name": name,
            "entry": _relative(layout, entry_path),
            "function": function,
            "refs": service.refs_to("tools", name),
            "description": description,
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
    if keyword.iskeyword(name):
        raise CommandError(
            ErrorCode.INVALID_VALUE,
            f"Tool name is a Python keyword: {name}",
            remediation=["choose another name"],
        )
    directory = layout.tool_dir(name)
    ensure_absent(directory, message=f"Tool already exists: {name}")
    tx = FileTransaction(layout.root)
    tx.write_text(layout.tool_py(name), _tool_py_template(name))
    tx.write_text(layout.tool_readme(name), _readme_template(name))
    tx.commit()
    function, description = _describe_tool(layout.tool_py(name))
    return {
        "name": name,
        "entry": _relative(layout, layout.tool_py(name)),
        "function": function or name,
        "refs": [],
        "description": description,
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
