"""Conservative migration from the legacy Node/Workflow layout.

Older prototypes stored Nodes at ``nodes/<id>/`` and Workflows at
``workflows/<id>.yaml``.  Chapters 4.5 require Ability-owned Nodes at
``abilities/<ability>/nodes/<id>/``.  This module detects the old layout and
moves the structural resources atomically; Workflows are reported but never
deleted because they are not part of the current resource model.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .layout import ProjectLayout
from .paths import require_inside
from .result import CommandError, ErrorCode
from .txn import FileTransaction
from .yamlio import dump_yaml, load_yaml


@dataclass
class MigrationPlan:
    root: Path
    legacy_nodes: list[str] = field(default_factory=list)
    legacy_workflows: list[str] = field(default_factory=list)
    legacy_tools: list[str] = field(default_factory=list)
    knowledge_root_files: list[str] = field(default_factory=list)
    ability_id: str = "main"
    conflicts: list[str] = field(default_factory=list)

    @property
    def needed(self) -> bool:
        return bool(self.legacy_nodes or self.legacy_tools)

    def summary(self) -> list[str]:
        lines = []
        if self.legacy_nodes:
            lines.append(f"nodes          {len(self.legacy_nodes)} legacy Node(s) -> Ability({self.ability_id})")
        if self.legacy_tools:
            lines.append(f"tools          {len(self.legacy_tools)} moved to tools/local/")
        if self.legacy_workflows:
            lines.append(f"workflows      {len(self.legacy_workflows)} left in place (not a 4.5 resource)")
        if self.knowledge_root_files:
            lines.append(f"knowledge      {len(self.knowledge_root_files)} root file(s) left in place")
        if self.conflicts:
            lines.append("conflicts      " + ", ".join(self.conflicts))
        return lines


def detect(layout: ProjectLayout) -> MigrationPlan:
    plan = MigrationPlan(root=layout.root)
    nodes_dir = layout.root / "nodes"
    if nodes_dir.is_dir():
        plan.legacy_nodes = sorted(
            p.name for p in nodes_dir.iterdir()
            if p.is_dir() and (p / "node.yaml").is_file()
        )
    workflows_dir = layout.root / "workflows"
    if workflows_dir.is_dir():
        plan.legacy_workflows = sorted(p.stem for p in workflows_dir.glob("*.yaml"))
    tools_dir = layout.root / "tools"
    if tools_dir.is_dir():
        plan.legacy_tools = sorted(
            p.name for p in tools_dir.iterdir()
            if p.is_dir() and p.name not in ("local", "mcp") and (p / "tool.py").is_file()
        )
    knowledge_dir = layout.root / "knowledge"
    if knowledge_dir.is_dir():
        plan.knowledge_root_files = sorted(
            p.name for p in knowledge_dir.iterdir()
            if p.is_file() and p.suffix.lower() in (".md", ".markdown", ".yaml", ".yml")
            and p.name != "retrieval.yaml"
        )
    if plan.needed:
        plan.ability_id = _choose_ability_id(layout)
        target_root = layout.abilities_dir / plan.ability_id / "nodes"
        for node_id in plan.legacy_nodes:
            if (target_root / node_id).exists():
                plan.conflicts.append(node_id)
    return plan


def _choose_ability_id(layout: ProjectLayout) -> str:
    existing = layout.ability_ids()
    if not existing:
        return "main"
    for candidate in ("main", "migrated", "general"):
        if candidate not in existing:
            return candidate
    return "migrated"


def migrate(layout: ProjectLayout, plan: MigrationPlan | None = None) -> dict[str, Any]:
    plan = plan or detect(layout)
    if not plan.needed:
        return {"migrated": False, "plan": plan, "details": ["nothing to migrate"]}
    if plan.conflicts:
        raise CommandError(
            ErrorCode.CONFLICT,
            "migration conflicts with existing Ability Nodes",
            details=plan.conflicts,
            remediation=["rename or remove the conflicting Nodes first"],
        )

    ability_id = plan.ability_id
    ability_dir = layout.ability_dir(ability_id)
    ability_yaml = layout.ability_yaml(ability_id)
    node_entries: list[dict[str, Any]] = []
    tx = FileTransaction(layout.root)

    for node_id in plan.legacy_nodes:
        source = require_inside(layout.root / "nodes" / node_id, layout.root,
                                label="legacy Node")
        target = layout.node_dir(ability_id, node_id)
        tx.copy_tree(source, target)
        data = load_yaml(source / "node.yaml", default={}) or {}
        if not isinstance(data, dict):
            data = {}
        _rewrite_node(tx, target, data, node_id)
        tx.delete(source, tree=True)
        node_entries.append({
            "id": node_id,
            "name": str(data.get("name") or node_id),
            "description": str(data.get("description") or ""),
        })

    if plan.legacy_nodes:
        ability = {
            "id": ability_id,
            "name": ability_id.replace("_", " ").title(),
            "description": "Migrated from the legacy nodes/ layout.",
            "entry": node_entries[0]["id"] if node_entries else "",
            "nodes": node_entries,
        }
        if ability_yaml.is_file():
            existing = load_yaml(ability_yaml, default={}) or {}
            if isinstance(existing, dict):
                ids = {entry["id"] for entry in existing.get("nodes") or [] if isinstance(entry, dict)}
                merged = [entry for entry in existing.get("nodes") or [] if isinstance(entry, dict)]
                merged.extend(entry for entry in node_entries if entry["id"] not in ids)
                existing["nodes"] = merged
                existing.setdefault("entry", node_entries[0]["id"] if node_entries else "")
                ability = existing
        tx.write_text(ability_yaml, dump_yaml(ability))
        ability_md = layout.ability_md(ability_id)
        if not ability_md.exists():
            tx.write_text(ability_md, (
                f"# {ability.get('name', ability_id)}\n\n"
                "Migrated from the legacy Node layout. Review the orchestration "
                "notes below before running.\n\n"
                + "\n".join(f"- {entry['id']}: {entry.get('description', '')}" for entry in node_entries)
                + "\n"
            ))
        config = load_yaml(layout.config_path, default={}) or {}
        if isinstance(config, dict):
            runtime = config.setdefault("runtime", {})
            if isinstance(runtime, dict) and not runtime.get("default_ability"):
                runtime["default_ability"] = ability_id
                tx.write_text(layout.config_path, dump_yaml(config))

    for name in plan.legacy_tools:
        source = require_inside(layout.root / "tools" / name, layout.root, label="legacy Tool")
        target = layout.tool_dir(name)
        if target.exists():
            continue
        tx.copy_tree(source, target)
        readme = target / "README.md"
        if not readme.exists():
            tx.write_text(readme, f"# {name}\n\nMigrated local Tool.\n")
        tx.delete(source, tree=True)

    tx.commit()

    nodes_dir = layout.root / "nodes"
    if nodes_dir.is_dir() and not any(nodes_dir.iterdir()):
        nodes_dir.rmdir()

    return {
        "migrated": True,
        "ability": ability_id if plan.legacy_nodes else "",
        "nodes": plan.legacy_nodes,
        "tools": plan.legacy_tools,
        "details": plan.summary(),
    }


def _rewrite_node(tx: FileTransaction, target: Path, data: dict[str, Any], node_id: str) -> None:
    node_yaml = target / "node.yaml"
    prompt = target / "prompt.md"
    description = target / "description.md"
    legacy_prompt = target / "prompts" / "system.md"
    if not prompt.exists() and legacy_prompt.exists():
        tx.write_text(prompt, legacy_prompt.read_text(encoding="utf-8"))
    if not prompt.exists():
        tx.write_text(prompt, f"# {data.get('name', node_id)}\n\n{data.get('description', '')}\n")
    if not description.exists():
        tx.write_text(description, f"# {data.get('name', node_id)}\n\n{data.get('description', '')}\n")
    for key, filename in (("requirements", "requirements.md"), ("dod", "dod.md")):
        legacy = target / "prompts" / filename
        current = target / filename
        if not current.exists() and legacy.exists():
            tx.write_text(current, legacy.read_text(encoding="utf-8"))
        if current.exists():
            data[key] = filename
        else:
            data.pop(key, None)
    data["id"] = str(data.get("id") or node_id)
    data["prompt"] = "prompt.md"
    data.pop("policy", None)
    tx.write_text(node_yaml, dump_yaml(data))
