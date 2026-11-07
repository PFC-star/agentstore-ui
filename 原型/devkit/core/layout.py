"""Filesystem layout and read-only resource scanners for a TrisMind project."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Optional

from .paths import require_inside
from .result import CommandError, ErrorCode
from .yamlio import load_yaml


@dataclass
class ResourceRecord:
    kind: str
    id: str
    path: Path
    data: dict[str, Any] = field(default_factory=dict)
    ability_id: str = ""
    error: str = ""

    @property
    def name(self) -> str:
        return str(self.data.get("name") or self.id)

    @property
    def description(self) -> str:
        return str(self.data.get("description") or "")


class ProjectLayout:
    def __init__(self, root: Path):
        self.root = Path(root).expanduser().resolve()

    # ---- markers ------------------------------------------------------
    @property
    def config_path(self) -> Path:
        return self.root / "trismind" / "config.yaml"

    @property
    def policy_path(self) -> Path:
        return self.root / "trismind" / "policy.yaml"

    @property
    def prompt_path(self) -> Path:
        return self.root / "prompts" / "system.md"

    @property
    def builds_dir(self) -> Path:
        return self.root / ".trismind" / "builds"

    @property
    def submissions_dir(self) -> Path:
        return self.root / ".trismind" / "submissions"

    # ---- abilities ----------------------------------------------------
    @property
    def abilities_dir(self) -> Path:
        return self.root / "abilities"

    def ability_dir(self, ability_id: str) -> Path:
        path = self.abilities_dir / ability_id
        return require_inside(path, self.abilities_dir, label="Ability directory")

    def ability_yaml(self, ability_id: str) -> Path:
        return self.ability_dir(ability_id) / "ability.yaml"

    def ability_md(self, ability_id: str) -> Path:
        return self.ability_dir(ability_id) / "ability.md"

    def nodes_dir(self, ability_id: str) -> Path:
        return self.ability_dir(ability_id) / "nodes"

    def node_dir(self, ability_id: str, node_id: str) -> Path:
        return require_inside(self.nodes_dir(ability_id) / node_id,
                              self.nodes_dir(ability_id), label="Node directory")

    def node_yaml(self, ability_id: str, node_id: str) -> Path:
        return self.node_dir(ability_id, node_id) / "node.yaml"

    # ---- project resources -------------------------------------------
    @property
    def skills_dir(self) -> Path:
        return self.root / "skills"

    def skill_dir(self, name: str) -> Path:
        return require_inside(self.skills_dir / name, self.skills_dir, label="Skill directory")

    def skill_md(self, name: str) -> Path:
        return self.skill_dir(name) / "SKILL.md"

    @property
    def tools_dir(self) -> Path:
        return self.root / "tools"

    @property
    def local_tools_dir(self) -> Path:
        return self.tools_dir / "local"

    def tool_dir(self, name: str) -> Path:
        return require_inside(self.local_tools_dir / name,
                              self.local_tools_dir, label="Tool directory")

    def tool_py(self, name: str) -> Path:
        return self.tool_dir(name) / "tool.py"

    def tool_readme(self, name: str) -> Path:
        return self.tool_dir(name) / "README.md"

    @property
    def mcp_dir(self) -> Path:
        return self.tools_dir / "mcp"

    def mcp_server_dir(self, name: str) -> Path:
        return require_inside(self.mcp_dir / name, self.mcp_dir, label="MCP directory")

    def mcp_config(self, name: str) -> Path:
        directory_config = self.mcp_server_dir(name) / "config.yaml"
        if directory_config.is_file():
            return directory_config
        legacy = self.mcp_dir / f"{name}.yaml"
        if legacy.is_file():
            return legacy
        return directory_config

    @property
    def knowledge_dir(self) -> Path:
        return self.root / "knowledge"

    def knowledge_base_dir(self, name: str) -> Path:
        return require_inside(self.knowledge_dir / name,
                              self.knowledge_dir, label="Knowledge directory")

    @property
    def retrieval_path(self) -> Path:
        return self.knowledge_dir / "retrieval.yaml"

    @property
    def tests_dir(self) -> Path:
        return self.root / "test"

    @property
    def workspace_dir(self) -> Path:
        return self.root / "workspace"

    def test_case_path(self, case_id: str) -> Path:
        return require_inside(self.tests_dir / f"{case_id}.test.yaml",
                              self.tests_dir, label="Test case")

    # ---- existence ----------------------------------------------------
    @property
    def exists(self) -> bool:
        return self.config_path.is_file()

    def require_exists(self) -> "ProjectLayout":
        if not self.exists:
            raise CommandError(
                ErrorCode.PRECONDITION,
                f"not a TrisMind project: {self.root}",
                remediation=["run `trismind` in an empty directory to create one"],
            )
        return self

    # ---- scanners -----------------------------------------------------
    def ability_ids(self) -> list[str]:
        if not self.abilities_dir.is_dir():
            return []
        return sorted(
            p.name for p in self.abilities_dir.iterdir()
            if p.is_dir() and (p / "ability.yaml").is_file()
        )

    def load_ability(self, ability_id: str) -> ResourceRecord:
        path = self.ability_yaml(ability_id)
        try:
            data = load_yaml(path, default={}) or {}
            if not isinstance(data, dict):
                return ResourceRecord("ability", ability_id, path, {}, error="ability.yaml must be a mapping")
            return ResourceRecord("ability", ability_id, path, data)
        except CommandError as exc:
            return ResourceRecord("ability", ability_id, path, {}, error=exc.message)

    def abilities(self) -> list[ResourceRecord]:
        return [self.load_ability(aid) for aid in self.ability_ids()]

    def node_ids(self, ability_id: str) -> list[str]:
        directory = self.nodes_dir(ability_id)
        if not directory.is_dir():
            return []
        return sorted(
            p.name for p in directory.iterdir()
            if p.is_dir() and (p / "node.yaml").is_file()
        )

    def load_node(self, ability_id: str, node_id: str) -> ResourceRecord:
        path = self.node_yaml(ability_id, node_id)
        try:
            data = load_yaml(path, default={}) or {}
            if not isinstance(data, dict):
                return ResourceRecord("node", node_id, path, {}, ability_id=ability_id,
                                      error="node.yaml must be a mapping")
            return ResourceRecord("node", node_id, path, data, ability_id=ability_id)
        except CommandError as exc:
            return ResourceRecord("node", node_id, path, {}, ability_id=ability_id,
                                  error=exc.message)

    def nodes(self, ability_id: str) -> list[ResourceRecord]:
        return [self.load_node(ability_id, nid) for nid in self.node_ids(ability_id)]

    def skill_names(self) -> list[str]:
        if not self.skills_dir.is_dir():
            return []
        return sorted(
            p.name for p in self.skills_dir.iterdir()
            if p.is_dir() and (p / "SKILL.md").is_file()
        )

    def tool_names(self) -> list[str]:
        if not self.local_tools_dir.is_dir():
            return []
        return sorted(
            p.name for p in self.local_tools_dir.iterdir()
            if p.is_dir() and (p / "tool.py").is_file()
        )

    def mcp_names(self) -> list[str]:
        if not self.mcp_dir.is_dir():
            return []
        names = {
            p.name for p in self.mcp_dir.iterdir()
            if p.is_dir() and (p / "config.yaml").is_file()
        }
        names.update(
            p.stem for p in self.mcp_dir.iterdir()
            if p.is_file() and p.suffix == ".yaml"
        )
        return sorted(names)

    def mcp_configs(self) -> dict[str, dict[str, Any]]:
        result: dict[str, dict[str, Any]] = {}
        for name in self.mcp_names():
            try:
                data = load_yaml(self.mcp_config(name), default={}) or {}
                result[name] = data if isinstance(data, dict) else {}
            except CommandError:
                result[name] = {}
        return result

    def knowledge_names(self) -> list[str]:
        """Knowledge names come from ``retrieval.yaml``; a directory is not required.

        Knowledge is registered in place, so a name normally has no directory
        under ``knowledge/`` at all.  Directories are still accepted so older
        projects keep listing their Knowledge bases.
        """
        names: set[str] = set()
        if self.knowledge_dir.is_dir():
            names.update(
                p.name for p in self.knowledge_dir.iterdir()
                if p.is_dir() and p.name not in {".git"} and not p.name.startswith(".")
            )
        if self.retrieval_path.is_file():
            try:
                data = load_yaml(self.retrieval_path, default={}) or {}
            except Exception:
                data = {}
            if isinstance(data, dict):
                names.update(str(key) for key in data if not str(key).startswith("."))
        return sorted(names)

    def test_case_ids(self) -> list[str]:
        if not self.tests_dir.is_dir():
            return []
        return sorted(
            p.name[: -len(".test.yaml")]
            for p in self.tests_dir.iterdir()
            if p.is_file() and p.name.endswith(".test.yaml")
        )

    def load_test_case(self, case_id: str) -> tuple[dict[str, Any], str]:
        path = self.test_case_path(case_id)
        try:
            data = load_yaml(path, default={}) or {}
            if not isinstance(data, dict):
                return {}, "test case must be a mapping"
            return data, ""
        except CommandError as exc:
            return {}, exc.message

    def test_cases(self) -> list[tuple[str, dict[str, Any], str]]:
        return [(cid, *self.load_test_case(cid)) for cid in self.test_case_ids()]

    # ---- references ---------------------------------------------------
    def iter_resource_refs(self) -> Iterable[tuple[str, str, str, Path]]:
        """Yield (owner_kind, owner_id, section, source_path) for Node references."""
        for ability in self.abilities():
            for node in self.nodes(ability.id):
                for section in ("skills", "tools", "knowledge"):
                    values = node.data.get(section) or []
                    if isinstance(values, list):
                        for value in values:
                            if isinstance(value, str):
                                yield ("node", node.id, section, node.path)
                            elif isinstance(value, dict) and value.get("ref"):
                                yield ("node", node.id, section, node.path)

    def referencing_abilities(self, capability_id: str) -> list[str]:
        return sorted({
            node.ability_id
            for ability in self.abilities()
            for node in self.nodes(ability.id)
            for section in ("skills", "tools", "knowledge")
            if capability_id in _ref_values(node.data.get(section))
        })


def _ref_values(value: Any) -> list[str]:
    if isinstance(value, list):
        out = []
        for item in value:
            if isinstance(item, str):
                out.append(item)
            elif isinstance(item, dict):
                ref = item.get("ref") or item.get("id") or item.get("name")
                if ref:
                    out.append(str(ref))
        return out
    return []


def node_refs(node_data: dict[str, Any], section: str) -> list[str]:
    return _ref_values(node_data.get(section))
