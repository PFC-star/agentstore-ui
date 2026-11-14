"""Ability and Node lifecycle services."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..core.layout import ProjectLayout, ResourceRecord
from ..core.result import CommandError, ErrorCode
from ..core.text import is_resource_id, slugify
from ..core.txn import FileTransaction
from ..core.yamlio import dump_yaml, load_yaml
from .base import ensure_absent, require_id


def _ability_files(ability_id: str, name: str, description: str) -> dict[str, str]:
    ability = {
        "id": ability_id,
        "name": name,
        "description": description,
        "entry": "",
        "nodes": [],
    }
    return {
        f"abilities/{ability_id}/ability.yaml": dump_yaml(ability),
        f"abilities/{ability_id}/ability.md": (
            f"# {name}\n\n{description}\n\n"
            "Describe here how the Manager Agent should select and orchestrate "
            "this Ability's Nodes.\n"
        ),
    }


def list_abilities(layout: ProjectLayout) -> list[ResourceRecord]:
    return layout.abilities()


def get_ability(layout: ProjectLayout, ability_id: str) -> ResourceRecord:
    if ability_id not in layout.ability_ids():
        raise CommandError(ErrorCode.NOT_FOUND, f"Ability not found: {ability_id}")
    record = layout.load_ability(ability_id)
    if record.error:
        raise CommandError(ErrorCode.PARSE_ERROR, record.error)
    return record


def create_ability(layout: ProjectLayout, ability_id: str,
                   name: str = "", description: str = "") -> ResourceRecord:
    require_id(ability_id, kind="Ability")
    directory = layout.ability_dir(ability_id)
    ensure_absent(directory, message=f"Ability already exists: {ability_id}")
    display = name.strip() or ability_id.replace("_", " ").title()
    desc = description.strip() or f"{display} Ability."
    tx = FileTransaction(layout.root)
    for rel, content in _ability_files(ability_id, display, desc).items():
        tx.write_text(layout.root / rel, content)
    # The first Ability becomes the default so the project stays runnable.
    config = load_yaml(layout.config_path, default={}) or {}
    runtime = config.setdefault("runtime", {}) if isinstance(config, dict) else {}
    if isinstance(runtime, dict) and not runtime.get("default_ability"):
        runtime["default_ability"] = ability_id
        tx.write_text(layout.config_path, dump_yaml(config))
    tx.commit()
    return layout.load_ability(ability_id)


def delete_ability(layout: ProjectLayout, ability_id: str) -> dict[str, Any]:
    record = get_ability(layout, ability_id)
    nodes = layout.nodes(ability_id)
    config = load_yaml(layout.config_path, default={}) or {}
    details: list[str] = [
        f"path            {layout.ability_dir(ability_id)}",
        f"nodes           {len(nodes)}",
    ]
    tx = FileTransaction(layout.root)
    runtime = config.get("runtime") if isinstance(config, dict) else None
    if isinstance(runtime, dict) and runtime.get("default_ability") == ability_id:
        remaining = [aid for aid in layout.ability_ids() if aid != ability_id]
        runtime["default_ability"] = remaining[0] if remaining else ""
        tx.write_text(layout.config_path, dump_yaml(config))
        details.append(f"config updated  runtime.default_ability -> {runtime['default_ability'] or '(none)'}")
    tx.delete(layout.ability_dir(ability_id), tree=True)
    tx.commit()
    return {"ability": record.id, "nodes": [n.id for n in nodes], "details": details}


# ---------------------------------------------------------------------------
# Node
# ---------------------------------------------------------------------------

def _node_files(node_id: str, name: str, description: str) -> dict[str, str]:
    node = {
        "id": node_id,
        "name": name,
        "description": description,
        "prompt": "prompt.md",
        "skills": [],
        "tools": [],
        "knowledge": [],
    }
    return {
        "node.yaml": dump_yaml(node),
        "prompt.md": (
            f"# {name}\n\n{description}\n\n"
            "Describe the Node's instruction to the model here.\n"
        ),
        "description.md": f"# {name}\n\n{description}\n",
    }


def list_nodes(layout: ProjectLayout, ability_id: str) -> list[ResourceRecord]:
    get_ability(layout, ability_id)
    return layout.nodes(ability_id)


def get_node(layout: ProjectLayout, ability_id: str, node_id: str) -> ResourceRecord:
    if node_id not in layout.node_ids(ability_id):
        raise CommandError(ErrorCode.NOT_FOUND, f"Node not found: {node_id}")
    record = layout.load_node(ability_id, node_id)
    if record.error:
        raise CommandError(ErrorCode.PARSE_ERROR, record.error)
    return record


def create_node(layout: ProjectLayout, ability_id: str, node_id: str,
                name: str = "", description: str = "") -> ResourceRecord:
    get_ability(layout, ability_id)
    require_id(node_id, kind="Node")
    directory = layout.node_dir(ability_id, node_id)
    ensure_absent(directory, message=f"Node already exists in this Ability: {node_id}")
    display = name.strip() or node_id.replace("_", " ").title()
    desc = description.strip() or f"{display} Node."
    ability_path = layout.ability_yaml(ability_id)
    ability = load_yaml(ability_path, default={}) or {}
    tx = FileTransaction(layout.root)
    for filename, content in _node_files(node_id, display, desc).items():
        tx.write_text(directory / filename, content)
    nodes = ability.setdefault("nodes", []) if isinstance(ability, dict) else []
    if isinstance(nodes, list):
        nodes.append({"id": node_id, "name": display, "description": desc})
    if isinstance(ability, dict) and not ability.get("entry"):
        ability["entry"] = node_id
    tx.write_text(ability_path, dump_yaml(ability))
    tx.commit()
    return layout.load_node(ability_id, node_id)


def delete_node(layout: ProjectLayout, ability_id: str, node_id: str) -> dict[str, Any]:
    get_node(layout, ability_id, node_id)
    ability_path = layout.ability_yaml(ability_id)
    ability = load_yaml(ability_path, default={}) or {}
    details = [f"path            {layout.node_dir(ability_id, node_id)}"]
    tx = FileTransaction(layout.root)
    remaining: list[dict[str, Any]] = []
    for entry in ability.get("nodes") or []:
        entry_id = entry.get("id") if isinstance(entry, dict) else entry
        if entry_id != node_id:
            remaining.append(entry if isinstance(entry, dict) else {"id": entry})
    ability["nodes"] = remaining
    if ability.get("entry") == node_id:
        ability["entry"] = remaining[0]["id"] if remaining else ""
        details.append(f"entry updated   {ability['entry'] or '(none)'}")
    tx.write_text(ability_path, dump_yaml(ability))
    # Remove the Node from the Ability markdown orchestration notes.
    ability_md = layout.ability_md(ability_id)
    if ability_md.is_file():
        import re

        text = ability_md.read_text(encoding="utf-8")
        token = re.compile(r"(?<![A-Za-z0-9_-])" + re.escape(node_id) + r"(?![A-Za-z0-9_-])")
        kept = [
            line for line in text.splitlines()
            if line.lstrip().startswith("#") or not token.search(line)
        ]
        filtered = "\n".join(kept)
        if filtered != text:
            tx.write_text(ability_md, filtered + ("\n" if filtered and not filtered.endswith("\n") else ""))
            details.append(f"ability.md      removed reference to {node_id}")
    tx.delete(layout.node_dir(ability_id, node_id), tree=True)
    tx.commit()
    return {"ability": ability_id, "node": node_id, "details": details}


def rename_ability(layout: ProjectLayout, ability_id: str, new_id: str) -> dict[str, Any]:
    from .base import rename_project_resource
    return rename_project_resource(layout, "ability", ability_id, new_id)


def rename_node(layout: ProjectLayout, ability_id: str, node_id: str,
                new_id: str) -> dict[str, Any]:
    from .base import rename_project_resource
    return rename_project_resource(layout, "node", node_id, new_id, ability_id=ability_id)
