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
        "name": ability_id,
        "description": description,
        "nodes": [],
        "instructions": "",
    }
    return {
        f"abilities/{ability_id}/ability.yaml": dump_yaml(ability),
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
    display = name.strip() or ability_id
    desc = description.strip() or ability_id
    tx = FileTransaction(layout.root)
    for rel, content in _ability_files(ability_id, display, desc).items():
        tx.write_text(layout.root / rel, content)
    # The first Ability becomes the default so the project stays runnable.
    config = load_yaml(layout.config_path, default={}) or {}
    run = config.setdefault("run", {}) if isinstance(config, dict) else {}
    if isinstance(run, dict) and not run.get("default_ability"):
        run["default_ability"] = ability_id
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
    run = config.get("run") if isinstance(config, dict) else None
    if isinstance(run, dict) and run.get("default_ability") == ability_id:
        remaining = [aid for aid in layout.ability_ids() if aid != ability_id]
        run["default_ability"] = remaining[0] if remaining else ""
        tx.write_text(layout.config_path, dump_yaml(config))
        details.append(f"config updated  run.default_ability -> {run['default_ability'] or '(none)'}")
    tx.delete(layout.ability_dir(ability_id), tree=True)
    tx.commit()
    return {"ability": record.id, "nodes": [n.id for n in nodes], "details": details}


# ---------------------------------------------------------------------------
# Node
# ---------------------------------------------------------------------------

def _node_files(node_id: str, name: str, description: str) -> dict[str, str]:
    node = {
        "name": node_id,
        "description": description,
        "instructions": "",
        "requirements": "",
        "dod": "",
        "skills": [],
        "tools": [],
        "knowledge": [],
    }
    return {"node.yaml": dump_yaml(node)}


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
    display = name.strip() or node_id
    desc = description.strip() or node_id
    ability_path = layout.ability_yaml(ability_id)
    ability = load_yaml(ability_path, default={}) or {}
    tx = FileTransaction(layout.root)
    for filename, content in _node_files(node_id, display, desc).items():
        tx.write_text(directory / filename, content)
    nodes = ability.setdefault("nodes", []) if isinstance(ability, dict) else []
    if isinstance(nodes, list):
        nodes.append({"name": node_id, "description": desc})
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
        entry_id = entry.get("name") if isinstance(entry, dict) else entry
        if entry_id != node_id:
            remaining.append(entry if isinstance(entry, dict) else {"name": entry, "description": entry})
    ability["nodes"] = remaining
    if ability.get("entry") == node_id:
        ability["entry"] = remaining[0]["name"] if remaining else ""
        details.append(f"entry updated   {ability['entry'] or '(none)'}")
    tx.write_text(ability_path, dump_yaml(ability))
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
