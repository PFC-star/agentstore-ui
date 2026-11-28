"""Shared service helpers: project access, atomic scaffolds and reference repair."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable

from ..core.layout import ProjectLayout, node_refs
from ..core.paths import require_inside
from ..core.result import CommandError, ErrorCode
from ..core.text import is_resource_id, is_skill_name
from ..core.txn import FileTransaction
from ..core.yamlio import dump_yaml, load_yaml


def project_identity(layout: ProjectLayout) -> str:
    config = load_yaml(layout.config_path, default={}) or {}
    metadata = config.get("metadata") if isinstance(config, dict) else {}
    return str((metadata or {}).get("name") or layout.root.name)


def belongs_to_project(record: dict[str, Any], layout: ProjectLayout) -> bool:
    """True when a workspace/session record belongs to ``layout.root``.

    New records persist ``project_path`` (absolute).  Legacy records only have
    a display name; those match the config name or the directory name.
    """
    stored = record.get("project_path")
    if stored:
        try:
            return Path(stored).expanduser().resolve() == layout.root.resolve()
        except OSError:
            return False
    legacy = record.get("project")
    if legacy:
        return str(legacy) in (project_identity(layout), layout.root.name)
    return True


class ProjectService:
    def __init__(self, root: Path):
        self.root = Path(root).expanduser().resolve()
        self.layout = ProjectLayout(self.root)

    def require(self) -> "ProjectService":
        self.layout.require_exists()
        return self

    # ------------------------------------------------------------------
    def scaffold(self, files: dict[str, str], deletes: Iterable[Path] = ()) -> None:
        tx = FileTransaction(self.root)
        for rel, content in files.items():
            path = require_inside(self.root / rel, self.root, label="resource path")
            tx.write_text(path, content)
        for path in deletes:
            tx.delete(require_inside(path, self.root, label="resource path"), tree=True)
        tx.commit()

    def read_yaml(self, path: Path) -> dict[str, Any]:
        data = load_yaml(path, default={})
        if not isinstance(data, dict):
            raise CommandError(ErrorCode.INVALID_VALUE, f"{path} must be a mapping")
        return data

    # ------------------------------------------------------------------
    def remove_refs(self, kind: str, name: str) -> list[str]:
        """Remove a resource reference from every Node and return touched files."""
        touched: list[str] = []
        tx = FileTransaction(self.root)
        for ability in self.layout.abilities():
            for node in self.layout.nodes(ability.id):
                values = node_refs(node.data, kind)
                if name not in values:
                    continue
                raw = node.data.get(kind) or []
                filtered = []
                for item in raw:
                    ref = item if isinstance(item, str) else (
                        item.get("ref") if isinstance(item, dict) else None
                    )
                    if ref != name:
                        filtered.append(item)
                node.data[kind] = filtered
                tx.write_text(node.path, dump_yaml(node.data))
                touched.append(str(node.path.relative_to(self.root)))
        if touched:
            tx.commit()
        else:
            tx.rollback()
        return touched

    def refs_to(self, kind: str, name: str) -> list[str]:
        owners: list[str] = []
        for ability in self.layout.abilities():
            for node in self.layout.nodes(ability.id):
                if name in node_refs(node.data, kind):
                    owners.append(f"{ability.id}/{node.id}")
        return sorted(owners)

    # ------------------------------------------------------------------
    def write_ability_nodes(self, ability_id: str, node_ids: list[str]) -> None:
        path = self.layout.ability_yaml(ability_id)
        data = self.read_yaml(path)
        existing = {
            (entry.get("name") if isinstance(entry, dict) else entry): entry
            for entry in (data.get("nodes") or [])
        }
        data["nodes"] = [existing.get(nid, {"name": nid, "description": nid}) for nid in node_ids]
        if data.get("entry") not in node_ids:
            data["entry"] = node_ids[0] if node_ids else ""
        tx = FileTransaction(self.root)
        tx.write_text(path, dump_yaml(data))
        tx.commit()


def _copy_tree(tx: FileTransaction, source: Path, target: Path) -> None:
    for path in sorted(source.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(source)
        tx.write_bytes(target / relative, path.read_bytes())
    tx.delete(source, tree=True)


def _rename_node_refs(layout: ProjectLayout, section: str, old: str, new: str,
                      tx: FileTransaction) -> list[str]:
    touched: list[str] = []
    for ability in layout.abilities():
        for node in layout.nodes(ability.id):
            raw = node.data.get(section)
            if not isinstance(raw, list):
                continue
            changed = False
            values = []
            for item in raw:
                if isinstance(item, str) and item == old:
                    values.append(new)
                    changed = True
                elif isinstance(item, dict) and item.get("ref") == old:
                    values.append({**item, "ref": new})
                    changed = True
                else:
                    values.append(item)
            if changed:
                node.data[section] = values
                tx.write_text(node.path, dump_yaml(node.data))
                touched.append(str(node.path.relative_to(layout.root)))
    return touched


def rename_project_resource(layout: ProjectLayout, kind: str, old: str, new: str,
                            *, ability_id: str = "") -> dict[str, Any]:
    """Rename a project resource and keep cross-references consistent.

    The row is written as one transaction: a failure restores every file.
    """
    require_id(new, kind=kind.capitalize())
    if old == new:
        return {"name": new, "previous": old, "details": []}
    tx = FileTransaction(layout.root)
    details: list[str] = []
    if kind == "skill":
        source = layout.skill_dir(old)
        target = layout.skills_dir / new
    elif kind == "tool":
        source = layout.tool_dir(old)
        target = layout.local_tools_dir / new
    elif kind == "mcp":
        source = layout.mcp_server_dir(old)
        target = layout.mcp_dir / new
    elif kind == "ability":
        source = layout.ability_dir(old)
        target = layout.abilities_dir / new
    elif kind == "node":
        if not ability_id:
            raise CommandError(ErrorCode.PRECONDITION, "Node rename requires its Ability")
        source = layout.node_dir(ability_id, old)
        target = layout.nodes_dir(ability_id) / new
    else:
        raise CommandError(ErrorCode.UNSUPPORTED, f"cannot rename {kind}")
    if not source.exists():
        raise CommandError(ErrorCode.NOT_FOUND, f"{kind} not found: {old}")
    ensure_absent(target, message=f"{kind} already exists: {new}")

    _copy_tree(tx, source, target)
    details.append(str(target.relative_to(layout.root)))

    if kind == "ability":
        ability_yaml = target / "ability.yaml"
        ability_data = load_yaml(source / "ability.yaml", default={}) or {}
        if isinstance(ability_data, dict):
            ability_data["name"] = new
            tx.write_text(ability_yaml, dump_yaml(ability_data))
        config_path = layout.config_path
        if config_path.is_file():
            data = load_yaml(config_path, default={}) or {}
            changed = _replace_values(data, old, new)
            if changed:
                tx.write_text(config_path, dump_yaml(data))
                details.append(str(config_path.relative_to(layout.root)))
    elif kind == "node":
        node_yaml = target / "node.yaml"
        node_data = load_yaml(source / "node.yaml", default={}) or {}
        if isinstance(node_data, dict):
            node_data["name"] = new
            tx.write_text(node_yaml, dump_yaml(node_data))
        ability_yaml = layout.ability_yaml(ability_id)
        data = load_yaml(ability_yaml, default={}) or {}
        entries = []
        for entry in data.get("nodes") or []:
            name = entry.get("name") if isinstance(entry, dict) else entry
            if name == old:
                entries.append({**entry, "name": new} if isinstance(entry, dict) else new)
            else:
                entries.append(entry)
        data["nodes"] = entries
        if data.get("entry") == old:
            data["entry"] = new
        tx.write_text(ability_yaml, dump_yaml(data))
        details.append(str(ability_yaml.relative_to(layout.root)))
    elif kind in ("skill", "tool", "mcp"):
        section = "skills" if kind == "skill" else "tools"
        details.extend(_rename_node_refs(layout, section, old, new, tx))
    tx.commit()
    return {"name": new, "previous": old, "details": details}


def _replace_values(data: Any, old: str, new: str) -> bool:
    """Recursively replace exact scalar matches; return True when changed."""
    changed = False
    if isinstance(data, dict):
        for key, value in list(data.items()):
            if value == old:
                data[key] = new
                changed = True
            elif isinstance(value, (dict, list)):
                changed = _replace_values(value, old, new) or changed
    elif isinstance(data, list):
        for index, value in enumerate(list(data)):
            if value == old:
                data[index] = new
                changed = True
            elif isinstance(value, (dict, list)):
                changed = _replace_values(value, old, new) or changed
    return changed


def require_id(value: str, *, kind: str, allow_hyphen: bool = False) -> str:
    if not is_resource_id(value, allow_hyphen=allow_hyphen):
        raise CommandError(
            ErrorCode.INVALID_VALUE,
            f"invalid {kind} id: {value!r}",
            remediation=["use lowercase letters, digits and underscores; start with a letter"],
        )
    return value


def require_skill_name(value: str) -> str:
    if not is_resource_id(value):
        raise CommandError(
            ErrorCode.INVALID_VALUE,
            f"invalid Skill name: {value!r}",
            remediation=["use lowercase letters, digits and underscores; start with a letter"],
        )
    return value


def ensure_absent(path: Path, *, message: str) -> None:
    if path.exists():
        raise CommandError(
            ErrorCode.ALREADY_EXISTS,
            message,
            remediation=["choose another name or open the existing resource"],
        )
