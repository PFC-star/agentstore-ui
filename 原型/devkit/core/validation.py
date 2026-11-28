"""Structured project validation.

Every validator returns ``ValidationIssue`` objects instead of printing.  The
same report powers ``validate``, resource creation, ``build``, ``submit`` and
``delete`` reference repair.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Optional

from .layout import ProjectLayout, node_refs
from .paths import is_relative_to
from .result import CommandError
from .yamlio import load_yaml

REQUIRED_CONFIG_KEYS = ("metadata", "model_tiers", "main_agent", "run")
CONFIG_KEYS = set(REQUIRED_CONFIG_KEYS) | {"env"}
RESOURCE_NAME_PATTERN = re.compile(r"^[a-z][a-z0-9_]*$")
ENV_NAME_PATTERN = re.compile(r"^[A-Z][A-Z0-9_]*$")
SECURE_STORE_PATTERN = re.compile(r"^\$\{local_secure_store:([A-Z][A-Z0-9_]*)\}$")
DURATION_PATTERN = re.compile(r"^[1-9]\d*(?:s|m|h)$")
SUPPORTED_KNOWLEDGE_SUFFIXES = {".md", ".markdown", ".yaml", ".yml"}
TEMPLATE_PATTERN = re.compile(r"{{\s*([a-zA-Z_][a-zA-Z0-9_\.]*)\s*}}")


@dataclass
class ValidationIssue:
    code: str
    path: str
    message: str
    line: int = 0
    field: str = ""
    resource: str = ""

    def as_line(self) -> str:
        location = self.path
        if self.line:
            location += f":{self.line}"
        if self.field:
            location += f" ({self.field})"
        return f"{self.code}  {location}  {self.message}"


@dataclass
class ValidationReport:
    scope: str
    issues: list[ValidationIssue] = field(default_factory=list)
    checks: int = 0

    @property
    def ok(self) -> bool:
        return not self.issues

    @property
    def error_count(self) -> int:
        return len(self.issues)

    def add(self, code: str, path: Path | str, message: str, *, line: int = 0,
            field_name: str = "", resource: str = "") -> None:
        self.issues.append(ValidationIssue(
            code=code, path=str(path), message=message, line=line,
            field=field_name, resource=resource,
        ))

    def extend(self, other: "ValidationReport") -> None:
        self.issues.extend(other.issues)
        self.checks += other.checks

    def summary(self) -> str:
        return (f"checks {self.checks}  successful {self.checks - self.error_count}  "
                f"error {self.error_count}  status "
                f"{'successful' if self.ok else 'error'}")

    def merge(self, reports: Iterable["ValidationReport"]) -> None:
        for report in reports:
            self.extend(report)


# ---------------------------------------------------------------------------
# Individual validators
# ---------------------------------------------------------------------------

def validate_config(layout: ProjectLayout, report: Optional[ValidationReport] = None) -> ValidationReport:
    report = report or ValidationReport("config")
    report.checks += 1
    path = layout.config_path
    if not path.is_file():
        report.add("missing_file", path, "trismind/config.yaml is required")
        return report
    try:
        data = load_yaml(path, default={})
    except Exception as exc:
        report.add("invalid_syntax", path, str(exc))
        return report
    if not isinstance(data, dict):
        report.add("invalid_type", path, "config.yaml must be a mapping", field_name="<root>")
        return report
    for key in REQUIRED_CONFIG_KEYS:
        report.checks += 1
        if key not in data:
            report.add("missing_field", path, f"required field missing: {key}", field_name=key)
    for key in data:
        if key not in CONFIG_KEYS:
            report.add("unknown_field", path, f"unknown Config field: {key}", field_name=key)
    metadata = data.get("metadata")
    if isinstance(metadata, dict):
        for field in ("name", "display_name", "description"):
            report.checks += 1
            if not isinstance(metadata.get(field), str) or not metadata[field].strip():
                report.add("missing_field", path, f"metadata.{field} is required",
                           field_name=f"metadata.{field}")
        name_value = str(metadata.get("name") or "")
        if name_value and not RESOURCE_NAME_PATTERN.fullmatch(name_value):
            report.add("invalid_value", path,
                       "metadata.name must start with a lowercase letter and contain only lowercase letters, digits and underscores",
                       field_name="metadata.name")
    elif metadata is not None:
        report.add("invalid_type", path, "metadata must be a mapping", field_name="metadata")

    tiers = data.get("model_tiers")
    if not isinstance(tiers, dict):
        report.add("invalid_type", path, "model_tiers must be a mapping",
                   field_name="model_tiers")
    else:
        for tier in ("fast", "normal", "advanced"):
            value = tiers.get(tier)
            if not isinstance(value, dict):
                report.add("missing_field", path, f"model_tiers.{tier} is required",
                           field_name=f"model_tiers.{tier}")
                continue
            for field in ("provider", "model"):
                if not isinstance(value.get(field), str) or not value[field].strip():
                    report.add("missing_field", path,
                               f"model_tiers.{tier}.{field} is required",
                               field_name=f"model_tiers.{tier}.{field}")
            tokens = value.get("max_output_tokens")
            if not isinstance(tokens, int) or isinstance(tokens, bool) or tokens <= 0:
                report.add("invalid_value", path,
                           f"model_tiers.{tier}.max_output_tokens must be a positive integer",
                           field_name=f"model_tiers.{tier}.max_output_tokens")

    main_agent = data.get("main_agent")
    model = main_agent.get("model") if isinstance(main_agent, dict) else None
    if not isinstance(model, dict):
        report.add("missing_field", path, "main_agent.model is required",
                   field_name="main_agent.model")
    else:
        for field in ("provider", "model"):
            if not isinstance(model.get(field), str) or not model[field].strip():
                report.add("missing_field", path, f"main_agent.model.{field} is required",
                           field_name=f"main_agent.model.{field}")

    run = data.get("run")
    if not isinstance(run, dict):
        report.add("invalid_type", path, "run must be a mapping", field_name="run")
    else:
        ability = run.get("default_ability")
        if not isinstance(ability, str) or not ability:
            report.add("missing_field", path, "run.default_ability is required",
                       field_name="run.default_ability")
        elif hasattr(layout, "ability_ids") and ability not in layout.ability_ids():
            report.add("unresolved_reference", path,
                       f"default Ability does not exist: {ability}",
                       field_name="run.default_ability")
        if run.get("default_plan_control") not in ("none", "locked", "editable"):
            report.add("invalid_value", path,
                       "run.default_plan_control must be none, locked or editable",
                       field_name="run.default_plan_control")
        if run.get("default_workspace_mode") not in ("versioned", "direct", "readonly"):
            report.add("invalid_value", path,
                       "run.default_workspace_mode must be versioned, direct or readonly",
                       field_name="run.default_workspace_mode")
        if run.get("default_capability_tier") not in ("fast", "normal", "advanced"):
            report.add("invalid_value", path,
                       "run.default_capability_tier must be fast, normal or advanced",
                       field_name="run.default_capability_tier")
        limits = run.get("limits")
        if not isinstance(limits, dict):
            report.add("missing_field", path, "run.limits is required",
                       field_name="run.limits")
        else:
            duration = limits.get("max_duration")
            if not isinstance(duration, str) or not DURATION_PATTERN.fullmatch(duration):
                report.add("invalid_value", path,
                           "run.limits.max_duration must be a positive duration such as 30s, 10m or 2h",
                           field_name="run.limits.max_duration")
            calls = limits.get("max_tool_calls")
            if not isinstance(calls, int) or isinstance(calls, bool) or calls < 0:
                report.add("invalid_value", path,
                           "run.limits.max_tool_calls must be a non-negative integer",
                           field_name="run.limits.max_tool_calls")

    env = data.get("env")
    if env is not None:
        if not isinstance(env, dict):
            report.add("invalid_type", path, "env must be a mapping", field_name="env")
        else:
            for key, value in env.items():
                field = f"env.{key}"
                if not isinstance(key, str) or not ENV_NAME_PATTERN.fullmatch(key):
                    report.add("invalid_value", path, f"invalid environment variable name: {key}",
                               field_name=field)
                    continue
                match = SECURE_STORE_PATTERN.fullmatch(value) if isinstance(value, str) else None
                if match is None or match.group(1) != key:
                    report.add("invalid_value", path,
                               f"{field} must be ${{local_secure_store:{key}}}",
                               field_name=field)
    return report


def validate_policy(layout: ProjectLayout, report: Optional[ValidationReport] = None) -> ValidationReport:
    report = report or ValidationReport("policy")
    report.checks += 1
    path = layout.policy_path
    if not path.is_file():
        report.add("missing_file", path, "trismind/policy.yaml is required")
        return report
    try:
        data = load_yaml(path, default={})
    except Exception as exc:
        report.add("invalid_syntax", path, str(exc))
        return report
    if not isinstance(data, dict):
        report.add("invalid_type", path, "policy.yaml must be a mapping", field_name="<root>")
        return report
    decisions = {"allow", "user_confirm", "deny", "auto"}
    capabilities_allowed = {
        "agent.plan", "user.ask", "knowledge.read", "workspace.read",
        "workspace.write", "workspace.delete", "web.read", "ticket.create",
        "sandbox.execute", "external.delete",
    }
    required = {"default", "capabilities", "network"}
    for field in sorted(required - set(data)):
        report.checks += 1
        report.add("missing_field", path, f"required field missing: {field}", field_name=field)
    for field in sorted(set(data) - required):
        report.checks += 1
        report.add("unknown_field", path, f"unknown top-level field: {field}", field_name=field)

    def check_decision(field: str, value: Any) -> None:
        report.checks += 1
        if not isinstance(value, str):
            report.add("invalid_type", path,
                       f"{field} must be allow|user_confirm|deny|auto",
                       field_name=field)
        elif value not in decisions:
            report.add("invalid_value", path,
                       f"{field} must be allow|user_confirm|deny|auto, got {value!r}",
                       field_name=field)

    if "default" in data:
        check_decision("default", data["default"])

    capabilities = data.get("capabilities")
    report.checks += 1
    if not isinstance(capabilities, dict):
        if "capabilities" in data:
            report.add("invalid_type", path, "capabilities must be a mapping",
                       field_name="capabilities")
    else:
        for capability, decision in capabilities.items():
            field = f"capabilities.{capability}"
            report.checks += 1
            if capability not in capabilities_allowed:
                report.add("invalid_value", path,
                           f"unknown capability: {capability}", field_name=field)
            check_decision(field, decision)

    network = data.get("network")
    report.checks += 1
    if not isinstance(network, dict):
        if "network" in data:
            report.add("invalid_type", path, "network must be a mapping", field_name="network")
    else:
        network_fields = {"default", "allow_hosts", "deny_hosts"}
        for field in sorted(network_fields - set(network)):
            report.add("missing_field", path, f"required field missing: network.{field}",
                       field_name=f"network.{field}")
        for field in sorted(set(network) - network_fields):
            report.add("unknown_field", path, f"unknown network field: {field}",
                       field_name=f"network.{field}")
        if "default" in network:
            check_decision("network.default", network["default"])
        host_pattern = re.compile(
            r"^(?:localhost|(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)(?:\.(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?))*|(?:\d{1,3}\.){3}\d{1,3})$"
        )
        for list_name in ("allow_hosts", "deny_hosts"):
            hosts = network.get(list_name)
            field = f"network.{list_name}"
            report.checks += 1
            if not isinstance(hosts, list):
                if list_name in network:
                    report.add("invalid_type", path, f"{field} must be a list of host names",
                               field_name=field)
                continue
            for index, host in enumerate(hosts):
                host_field = f"{field}[{index}]"
                report.checks += 1
                if not isinstance(host, str) or not host_pattern.fullmatch(host):
                    report.add("invalid_value", path,
                               f"{host_field} must contain only a host name",
                               field_name=host_field)
    return report


def validate_instructions(layout: ProjectLayout, report: Optional[ValidationReport] = None) -> ValidationReport:
    report = report or ValidationReport("instructions")
    report.checks += 1
    path = layout.instructions_path
    if not path.is_file():
        report.add("missing_file", path, "instructions/system.md is required")
        return report
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        report.add("invalid_value", path, "instructions must be UTF-8 text")
        return report
    except OSError as exc:
        report.add("load_error", path, str(exc))
        return report
    report.checks += 1
    if not text.strip():
        report.add("invalid_value", path, "instructions are empty")
    return report


def validate_ability(layout: ProjectLayout, ability_id: str,
                     report: Optional[ValidationReport] = None) -> ValidationReport:
    report = report or ValidationReport(f"ability.{ability_id}")
    directory = layout.ability_dir(ability_id)
    report.checks += 1
    if not (directory / "ability.yaml").is_file():
        report.add("missing_file", directory / "ability.yaml", "required file missing: ability.yaml",
                   resource=ability_id)
    report.checks += 1
    if not layout.nodes_dir(ability_id).is_dir():
        report.add("missing_file", layout.nodes_dir(ability_id), "nodes/ directory is required",
                   resource=ability_id)
    data = _read_mapping(layout.ability_yaml(ability_id), report)
    if data is None:
        return report
    allowed_fields = {"name", "description", "entry", "nodes", "instructions"}
    for key in ("name", "description", "nodes", "instructions"):
        report.checks += 1
        value = data.get(key)
        if key in ("nodes",) and value == []:
            continue
        if key == "instructions" and isinstance(value, str):
            continue
        if not value:
            report.add("missing_field", layout.ability_yaml(ability_id),
                       f"required field missing: {key}", field_name=key, resource=ability_id)
    for key in sorted(set(data) - allowed_fields):
        report.add("unknown_field", layout.ability_yaml(ability_id),
                   f"unknown field: {key}", field_name=key, resource=ability_id)
    if data.get("name") and data.get("name") != ability_id:
        report.add("invalid_value", layout.ability_yaml(ability_id),
                   f"name {data.get('name')!r} does not match directory {ability_id!r}",
                   field_name="name", resource=ability_id)
    if not RESOURCE_NAME_PATTERN.fullmatch(ability_id):
        report.add("invalid_value", layout.ability_yaml(ability_id),
                   f"invalid Ability name: {ability_id}", field_name="name", resource=ability_id)
    declared = data.get("nodes")
    declared_ids: list[str] = []
    if declared is None:
        report.add("missing_field", layout.ability_yaml(ability_id),
                   "nodes must declare the Ability's Nodes", field_name="nodes", resource=ability_id)
    elif not isinstance(declared, list):
        report.add("invalid_type", layout.ability_yaml(ability_id),
                   "nodes must be a list", field_name="nodes", resource=ability_id)
    else:
        for index, entry in enumerate(declared):
            if not isinstance(entry, dict):
                report.add("invalid_type", layout.ability_yaml(ability_id),
                           f"nodes[{index}] must be a mapping", field_name=f"nodes[{index}]",
                           resource=ability_id)
                continue
            node_id = entry.get("name")
            description = entry.get("description")
            if isinstance(node_id, str) and node_id:
                declared_ids.append(node_id)
                if not RESOURCE_NAME_PATTERN.fullmatch(node_id):
                    report.add("invalid_value", layout.ability_yaml(ability_id),
                               f"invalid Node name: {node_id}", field_name=f"nodes[{index}].name")
            else:
                report.add("missing_field", layout.ability_yaml(ability_id),
                           f"nodes[{index}].name is required", field_name=f"nodes[{index}].name")
            if not isinstance(description, str) or not description.strip():
                report.add("missing_field", layout.ability_yaml(ability_id),
                           f"nodes[{index}].description is required",
                           field_name=f"nodes[{index}].description")
        duplicates = {nid for nid in declared_ids if declared_ids.count(nid) > 1}
        for node_id in sorted(duplicates):
            report.add("duplicate_id", layout.ability_yaml(ability_id),
                       f"duplicate Node id: {node_id}", field_name="nodes", resource=ability_id)
        for node_id in declared_ids:
            report.checks += 1
            if not layout.node_yaml(ability_id, node_id).is_file():
                report.add("unresolved_reference", layout.ability_yaml(ability_id),
                           f"declared Node does not exist: {node_id}", field_name="nodes",
                           resource=ability_id)
    on_disk = layout.node_ids(ability_id)
    for node_id in on_disk:
        report.extend(validate_node(layout, ability_id, node_id))
    entry = data.get("entry")
    if entry is not None and (not isinstance(entry, str) or not entry.strip()):
        report.add("invalid_value", layout.ability_yaml(ability_id),
                   "entry must be a non-empty Node name when provided", field_name="entry",
                   resource=ability_id)
    elif entry and entry not in declared_ids:
        report.add("unresolved_reference", layout.ability_yaml(ability_id),
                   f"entry must reference a Node declared in nodes: {entry}",
                   field_name="entry", resource=ability_id)
    return report


def validate_node(layout: ProjectLayout, ability_id: str, node_id: str,
                  report: Optional[ValidationReport] = None) -> ValidationReport:
    report = report or ValidationReport(f"ability.{ability_id}.node.{node_id}")
    directory = layout.node_dir(ability_id, node_id)
    report.checks += 1
    if not (directory / "node.yaml").is_file():
        report.add("missing_file", directory / "node.yaml", "required file missing: node.yaml",
                   resource=f"{ability_id}/{node_id}")
        return report
    data = _read_mapping(directory / "node.yaml", report)
    if data is None:
        return report
    allowed_fields = {"name", "description", "instructions", "requirements", "dod",
                      "skills", "tools", "knowledge"}
    for key in ("name", "description", "instructions", "skills", "tools", "knowledge"):
        report.checks += 1
        value = data.get(key)
        if key == "instructions" and isinstance(value, str):
            continue
        if key in ("skills", "tools", "knowledge") and isinstance(value, list):
            continue
        if not value:
            report.add("missing_field", directory / "node.yaml",
                       f"required field missing: {key}", field_name=key,
                       resource=f"{ability_id}/{node_id}")
    for key in sorted(set(data) - allowed_fields):
        report.add("unknown_field", directory / "node.yaml", f"unknown field: {key}",
                   field_name=key, resource=f"{ability_id}/{node_id}")
    if data.get("name") and data.get("name") != node_id:
        report.add("invalid_value", directory / "node.yaml",
                   f"name {data.get('name')!r} does not match directory {node_id!r}",
                   field_name="name")
    if not RESOURCE_NAME_PATTERN.fullmatch(node_id):
        report.add("invalid_value", directory / "node.yaml",
                   f"invalid Node name: {node_id}", field_name="name")
    for optional_key in ("requirements", "dod"):
        value = data.get(optional_key)
        report.checks += 1
        if value is not None and not isinstance(value, str):
            report.add("invalid_type", directory / "node.yaml",
                       f"{optional_key} must be a string", field_name=optional_key)
    for section, kind in (("skills", "skill"), ("tools", "tool"), ("knowledge", "knowledge")):
        value = data.get(section)
        if value is not None and not isinstance(value, list):
            report.add("invalid_type", directory / "node.yaml",
                       f"{section} must be a list", field_name=section)
            continue
        if isinstance(value, list):
            for index, item in enumerate(value):
                if not isinstance(item, str) or not item:
                    report.add(
                        "invalid_type", directory / "node.yaml",
                        f"{section}[{index}] must be a non-empty resource name string",
                        field_name=f"{section}[{index}]",
                    )
        refs = node_refs(data, section)
        if len(refs) != len(set(refs)):
            report.add("duplicate_id", directory / "node.yaml",
                       f"{section} contains duplicate names", field_name=section)
        for ref in refs:
            report.checks += 1
            if not _reference_exists(layout, kind, ref):
                report.add("unresolved_reference", directory / "node.yaml",
                           f"{kind} reference does not exist: {ref}", field_name=section)
    return report


def validate_skill(layout: ProjectLayout, name: str,
                   report: Optional[ValidationReport] = None) -> ValidationReport:
    report = report or ValidationReport(f"skill.{name}")
    directory = layout.skill_dir(name)
    path = layout.skill_md(name)
    report.checks += 1
    if not path.is_file():
        report.add("missing_file", path, "SKILL.md is required", resource=name)
        return report
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        report.add("invalid_value", path, "SKILL.md must be UTF-8")
        return report
    frontmatter, body = _split_frontmatter(text)
    if frontmatter is None:
        report.add("invalid_syntax", path, "SKILL.md must start with YAML frontmatter")
    else:
        try:
            meta = load_yaml_text(frontmatter)
        except Exception as exc:
            report.add("invalid_syntax", path, f"invalid frontmatter: {exc}")
            meta = {}
        if not isinstance(meta, dict):
            report.add("invalid_type", path, "frontmatter must be a mapping", field_name="<frontmatter>")
        else:
            for key in sorted(set(meta) - {"name", "description"}):
                report.add("unknown_field", path, f"unknown frontmatter field: {key}",
                           field_name=key)
            for key in ("name", "description"):
                report.checks += 1
                if not str(meta.get(key) or "").strip():
                    report.add("missing_field", path,
                               f"frontmatter field missing: {key}", field_name=key)
            if meta.get("name") and meta.get("name") != name:
                report.add("invalid_value", path,
                           f"frontmatter name {meta.get('name')!r} does not match directory {name!r}",
                           field_name="name")
            if not RESOURCE_NAME_PATTERN.fullmatch(name):
                report.add("invalid_value", path, f"invalid Skill name: {name}",
                           field_name="name")
    if not body.strip():
        report.add("invalid_value", path, "SKILL.md body is empty")
    return report


def validate_tool(layout: ProjectLayout, name: str,
                  report: Optional[ValidationReport] = None) -> ValidationReport:
    report = report or ValidationReport(f"tool.{name}")
    tool_py = layout.tool_py(name)
    report.checks += 1
    if not tool_py.is_file():
        report.add("missing_file", tool_py, "tool.py is required", resource=name)
        return report
    try:
        source = tool_py.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(tool_py))
    except SyntaxError as exc:
        report.add("invalid_syntax", tool_py, f"Python syntax error: {exc.msg}", line=exc.lineno or 0)
        return report
    except (OSError, UnicodeDecodeError) as exc:
        report.add("load_error", tool_py, str(exc))
        return report
    functions = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    decorated = [n for n in functions
                 if any(_decorator_name(d) == "tool" for d in n.decorator_list)]
    report.checks += 1
    if len(decorated) != 1:
        report.add("invalid_value", tool_py,
                   "tool.py must contain exactly one function decorated with @tool",
                   field_name="function")
        return report
    function = decorated[0]
    decorator = next((item for item in function.decorator_list
                      if isinstance(item, ast.Call) and _decorator_name(item) == "tool"), None)
    metadata: dict[str, Any] = {}
    if decorator is not None:
        for keyword_arg in decorator.keywords:
            if not keyword_arg.arg:
                continue
            try:
                metadata[keyword_arg.arg] = ast.literal_eval(keyword_arg.value)
            except (ValueError, TypeError):
                report.add("invalid_value", tool_py,
                           f"@tool field must be a literal: {keyword_arg.arg}",
                           line=function.lineno, field_name=keyword_arg.arg)
    expected_fields = {"name", "description", "input_schema", "output_schema",
                       "capabilities", "timeout", "max_retries"}
    for field in sorted(expected_fields - set(metadata)):
        report.add("missing_field", tool_py, f"@tool field missing: {field}",
                   line=function.lineno, field_name=field)
    for field in sorted(set(metadata) - expected_fields):
        report.add("unknown_field", tool_py, f"unknown @tool field: {field}",
                   line=function.lineno, field_name=field)
    if metadata.get("name") != name:
        report.add("invalid_value", tool_py,
                   f"tool name {metadata.get('name')!r} does not match directory {name!r}",
                   line=function.lineno, field_name="name")
    if not isinstance(metadata.get("description"), str) or not metadata.get("description", "").strip():
        report.add("invalid_value", tool_py, "description must be a non-empty string",
                   line=function.lineno, field_name="description")

    def validate_schema(schema: Any, field: str) -> tuple[set[str], set[str]]:
        if not isinstance(schema, dict) or schema.get("type") != "object":
            report.add("invalid_value", tool_py, f"{field} must be an object schema",
                       line=function.lineno, field_name=field)
            return set(), set()
        properties = schema.get("properties")
        required = schema.get("required")
        if not isinstance(properties, dict):
            report.add("invalid_type", tool_py, f"{field}.properties must be a mapping",
                       line=function.lineno, field_name=f"{field}.properties")
            properties = {}
        if not isinstance(required, list) or not all(isinstance(item, str) for item in required):
            report.add("invalid_type", tool_py, f"{field}.required must be a list of field names",
                       line=function.lineno, field_name=f"{field}.required")
            required = []
        for prop_name, prop in properties.items():
            prop_field = f"{field}.properties.{prop_name}"
            if not isinstance(prop, dict):
                report.add("invalid_type", tool_py, f"{prop_field} must be a mapping",
                           line=function.lineno, field_name=prop_field)
                continue
            if not isinstance(prop.get("type"), str) or not prop.get("type"):
                report.add("missing_field", tool_py, f"{prop_field}.type is required",
                           line=function.lineno, field_name=f"{prop_field}.type")
            if not isinstance(prop.get("description"), str) or not prop.get("description", "").strip():
                report.add("missing_field", tool_py, f"{prop_field}.description is required",
                           line=function.lineno, field_name=f"{prop_field}.description")
            if prop.get("type") == "array" and not isinstance(prop.get("items"), dict):
                report.add("missing_field", tool_py, f"{prop_field}.items is required for arrays",
                           line=function.lineno, field_name=f"{prop_field}.items")
            if prop.get("type") == "object" and not isinstance(prop.get("properties"), dict):
                report.add("missing_field", tool_py, f"{prop_field}.properties is required for objects",
                           line=function.lineno, field_name=f"{prop_field}.properties")
        unknown_required = set(required) - set(properties)
        if unknown_required:
            report.add("unresolved_reference", tool_py,
                       f"{field}.required names unknown fields: {', '.join(sorted(unknown_required))}",
                       line=function.lineno, field_name=f"{field}.required")
        return set(properties), set(required)

    input_properties, input_required = validate_schema(metadata.get("input_schema"), "input_schema")
    validate_schema(metadata.get("output_schema"), "output_schema")
    args = list(function.args.args) + list(function.args.kwonlyargs)
    missing = [a.arg for a in args if a.annotation is None]
    if missing:
        report.add("missing_field", tool_py,
                   f"parameters missing type annotations: {', '.join(missing)}",
                   line=function.lineno, field_name="parameters")
    if function.returns is None:
        report.add("missing_field", tool_py, "return type annotation is required",
                   line=function.lineno, field_name="return")
    parameter_names = {argument.arg for argument in args}
    if parameter_names != input_properties:
        report.add("invalid_value", tool_py,
                   "function parameters must match input_schema.properties",
                   line=function.lineno, field_name="input_schema.properties")
    positional_required_count = len(function.args.args) - len(function.args.defaults)
    required_parameters = {argument.arg for argument in function.args.args[:positional_required_count]}
    required_parameters.update(argument.arg for argument, default in
                               zip(function.args.kwonlyargs, function.args.kw_defaults)
                               if default is None)
    if required_parameters != input_required:
        report.add("invalid_value", tool_py,
                   "input_schema.required must match parameters without defaults",
                   line=function.lineno, field_name="input_schema.required")
    capabilities = metadata.get("capabilities")
    allowed_capabilities = {"agent.plan", "user.ask", "knowledge.read", "workspace.read",
                            "workspace.write", "workspace.delete", "web.read", "ticket.create",
                            "sandbox.execute", "external.delete"}
    if not isinstance(capabilities, list) or not all(isinstance(item, str) for item in capabilities):
        report.add("invalid_type", tool_py, "capabilities must be a list of strings",
                   line=function.lineno, field_name="capabilities")
    elif any(item not in allowed_capabilities for item in capabilities):
        report.add("invalid_value", tool_py, "capabilities contains an unknown capability",
                   line=function.lineno, field_name="capabilities")
    timeout = metadata.get("timeout")
    if not isinstance(timeout, str) or not DURATION_PATTERN.fullmatch(timeout):
        report.add("invalid_value", tool_py, "timeout must be a positive duration such as 30s",
                   line=function.lineno, field_name="timeout")
    max_retries = metadata.get("max_retries")
    if isinstance(max_retries, bool) or not isinstance(max_retries, int) or max_retries < 0:
        report.add("invalid_value", tool_py, "max_retries must be a non-negative integer",
                   line=function.lineno, field_name="max_retries")
    # Path confinement: reject obvious escapes in string constants.
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            value = node.value
            if value.startswith(("/", "~")) or ".." in Path(value).parts:
                candidate = (tool_py.parent / value).resolve()
                if not is_relative_to(candidate, tool_py.parent.resolve()):
                    report.add("invalid_path", tool_py,
                               f"string path escapes the Tool directory: {value}",
                               line=getattr(node, "lineno", 0))
    return report


def validate_mcp(layout: ProjectLayout, name: str,
                 report: Optional[ValidationReport] = None) -> ValidationReport:
    report = report or ValidationReport(f"mcp.{name}")
    path = layout.mcp_config(name)
    report.checks += 1
    if not path.is_file():
        report.add("missing_file", path, "config.yaml is required", resource=name)
        return report
    data = _read_mapping(path, report)
    if data is None:
        return report
    transport = data.get("transport") or ("remote" if data.get("url") else "local")
    if transport not in ("remote", "local"):
        report.add("invalid_value", path, "transport must be remote or local", field_name="transport")
    if transport == "remote":
        url = data.get("url")
        report.checks += 1
        if not isinstance(url, str) or not url:
            report.add("missing_field", path, "remote server requires url", field_name="url")
        elif not url.startswith("https://"):
            report.add("invalid_value", path, "remote url must use HTTPS", field_name="url")
    else:
        command = data.get("command")
        report.checks += 1
        if not command:
            report.add("missing_field", path, "local server requires command", field_name="command")
        elif isinstance(command, str) and not command.strip():
            report.add("invalid_value", path, "command must not be empty", field_name="command")
    tools = data.get("tools")
    if tools is not None:
        if not isinstance(tools, list):
            report.add("invalid_type", path, "tools must be a list", field_name="tools")
        else:
            seen: set[str] = set()
            for index, tool in enumerate(tools):
                if not isinstance(tool, dict) or not tool.get("name"):
                    report.add("missing_field", path,
                               f"tools[{index}] requires a name", field_name=f"tools[{index}].name")
                    continue
                tool_name = str(tool["name"])
                if tool_name in seen:
                    report.add("duplicate_id", path,
                               f"duplicate MCP tool: {tool_name}", field_name=f"tools[{index}]")
                seen.add(tool_name)
                if tool.get("enabled") and not tool.get("permissions"):
                    report.add("missing_field", path,
                               f"enabled tool has no permission declaration: {tool_name}",
                               field_name=f"tools[{index}].permissions")
    return report


def validate_knowledge(layout: ProjectLayout, name: str,
                       report: Optional[ValidationReport] = None) -> ValidationReport:
    report = report or ValidationReport(f"knowledge.{name}")
    retrieval_path = layout.knowledge_retrieval(name)
    report.checks += 1
    try:
        retrieval = load_yaml(retrieval_path, default={})
    except CommandError as exc:
        report.add("invalid_syntax", retrieval_path, exc.message)
        retrieval = {}
    if not isinstance(retrieval, dict):
        report.add("invalid_type", retrieval_path, "retrieval.yaml must be a mapping",
                   field_name="<root>")
        retrieval = {}
    configured_name = retrieval.get("name")
    if configured_name != name:
        report.add("invalid_value", retrieval_path,
                   f"name {configured_name!r} does not match directory {name!r}",
                   field_name="name")
    sources = retrieval.get("sources")
    if not isinstance(sources, list) or not sources:
        report.add("missing_field", retrieval_path,
                   "sources must contain at least one source", field_name="sources")
        return report
    for index, entry in enumerate(sources):
        prefix = f"sources[{index}]"
        if not isinstance(entry, dict):
            report.add("invalid_type", retrieval_path, f"{prefix} must be a mapping",
                       field_name=prefix)
            continue
        raw_path = entry.get("path")
        source_type = entry.get("type")
        source_format = entry.get("format")
        if not raw_path:
            report.add("missing_field", retrieval_path, f"{prefix}.path is required",
                       field_name=f"{prefix}.path")
            continue
        if source_type not in ("file", "directory"):
            report.add("invalid_value", retrieval_path,
                       f"{prefix}.type must be file or directory",
                       field_name=f"{prefix}.type")
        if source_format not in ("markdown", "yaml"):
            report.add("invalid_value", retrieval_path,
                       f"{prefix}.format must be markdown or yaml",
                       field_name=f"{prefix}.format")
        source = Path(str(raw_path)).expanduser()
        if not source.is_absolute():
            if ".." in source.parts:
                report.add("invalid_path", retrieval_path,
                           f"{prefix}.path must not leave the project with '..'",
                           field_name=f"{prefix}.path")
                continue
            source = layout.root / source
        source = source.resolve()
        if not source.exists():
            report.add("missing_file", source, "Knowledge source does not exist",
                       resource=name)
            continue
        actual_type = "file" if source.is_file() else "directory" if source.is_dir() else ""
        if actual_type != source_type:
            report.add("invalid_value", retrieval_path,
                       f"{prefix}.type is {source_type!r}, source is {actual_type or 'unsupported'}",
                       field_name=f"{prefix}.type")
        files = [source] if source.is_file() else _collect_knowledge_files(source)
        expected = ({".md", ".markdown"} if source_format == "markdown"
                    else {".yaml", ".yml"})
        for file_path in files:
            if file_path.suffix.lower() not in expected:
                continue
            report.checks += 1
            try:
                file_path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                report.add("invalid_value", file_path, "file must be UTF-8")
            except OSError as exc:
                report.add("load_error", file_path, str(exc))

    settings = retrieval.get("retrieval")
    if not isinstance(settings, dict):
        report.add("missing_field", retrieval_path,
                   "retrieval must be a mapping", field_name="retrieval")
        return report
    top_k = settings.get("top_k")
    max_chunks = settings.get("max_chunks")
    threshold = settings.get("score_threshold")
    mode = settings.get("retrieval_mode")
    if not isinstance(top_k, int) or isinstance(top_k, bool) or top_k <= 0:
        report.add("invalid_value", retrieval_path, "top_k must be a positive integer",
                   field_name="retrieval.top_k")
    if not isinstance(max_chunks, int) or isinstance(max_chunks, bool) or max_chunks <= 0:
        report.add("invalid_value", retrieval_path,
                   "max_chunks must be a positive integer",
                   field_name="retrieval.max_chunks")
    elif isinstance(top_k, int) and max_chunks > top_k:
        report.add("invalid_value", retrieval_path,
                   "max_chunks must be less than or equal to top_k",
                   field_name="retrieval.max_chunks")
    if (not isinstance(threshold, (int, float)) or isinstance(threshold, bool)
            or not 0 <= threshold <= 1):
        report.add("invalid_value", retrieval_path,
                   "score_threshold must be between 0 and 1",
                   field_name="retrieval.score_threshold")
    if mode not in ("semantic", "keyword", "hybrid"):
        report.add("invalid_value", retrieval_path,
                   "retrieval_mode must be semantic, keyword or hybrid",
                   field_name="retrieval.retrieval_mode")
    return report


def _collect_knowledge_files(source: Path, *, supported_only: bool = True) -> list[Path]:
    if source.is_file():
        return [source]
    if not source.is_dir():
        return []
    root = source.resolve()
    out = []
    for path in sorted(source.rglob("*")):
        if path.is_symlink() or not path.is_file():
            continue
        try:
            if not is_relative_to(path.resolve(), root):
                continue
            relative = path.relative_to(source)
        except (ValueError, OSError):
            continue
        if relative.parts and any(part.startswith(".") for part in relative.parts):
            continue
        if not supported_only or path.suffix.lower() in SUPPORTED_KNOWLEDGE_SUFFIXES:
            out.append(path)
    return out


def validate_test(layout: ProjectLayout, case_id: str,
                  report: Optional[ValidationReport] = None) -> ValidationReport:
    report = report or ValidationReport(f"test.{case_id}")
    path = layout.test_case_path(case_id)
    report.checks += 1
    if not path.is_file():
        report.add("missing_file", path, "test case is required", resource=case_id)
        return report
    data = _read_mapping(path, report)
    if data is None:
        return report
    allowed_fields = {"id", "name", "input", "expect_contains"}
    for key in sorted(set(data) - allowed_fields):
        report.add("unknown_field", path, f"unknown test field: {key}", field_name=key)
    for key in ("id", "name", "input", "expect_contains"):
        report.checks += 1
        if key not in data:
            report.add("missing_field", path, f"required field missing: {key}", field_name=key)
    if data.get("id") and data.get("id") != case_id:
        report.add("invalid_value", path,
                   f"id {data.get('id')!r} does not match file {case_id!r}", field_name="id")
    if not RESOURCE_NAME_PATTERN.fullmatch(case_id):
        report.add("invalid_value", path, f"invalid test id: {case_id}", field_name="id")
    for key in ("name", "input"):
        if key in data and (not isinstance(data[key], str) or not data[key].strip()):
            report.add("invalid_value", path, f"{key} must be a non-empty string", field_name=key)
    expected = data.get("expect_contains")
    if isinstance(expected, str):
        if not expected:
            report.add("invalid_value", path, "expect_contains must not be empty",
                       field_name="expect_contains")
    elif isinstance(expected, list):
        if not expected or not all(isinstance(item, str) and item for item in expected):
            report.add("invalid_value", path,
                       "expect_contains must contain one or more non-empty strings",
                       field_name="expect_contains")
    elif "expect_contains" in data:
        report.add("invalid_type", path,
                   "expect_contains must be a string or list of strings",
                   field_name="expect_contains")
    return report


# ---------------------------------------------------------------------------
# Aggregate
# ---------------------------------------------------------------------------

def validate_project(layout: ProjectLayout) -> ValidationReport:
    report = ValidationReport("project")
    if not layout.exists:
        report.add("missing_file", layout.config_path, "trismind/config.yaml is required")
        return report
    report.extend(validate_config(layout))
    report.extend(validate_policy(layout))
    report.extend(validate_instructions(layout))
    ability_ids = layout.ability_ids()
    if not ability_ids:
        report.add("missing_file", layout.abilities_dir, "at least one Ability is required")
    for ability_id in ability_ids:
        report.extend(validate_ability(layout, ability_id))
    for name in layout.skill_names():
        report.extend(validate_skill(layout, name))
    for name in layout.tool_names():
        report.extend(validate_tool(layout, name))
    for name in layout.mcp_names():
        report.extend(validate_mcp(layout, name))
    for name in layout.knowledge_names():
        report.extend(validate_knowledge(layout, name))
    for case_id in layout.test_case_ids():
        report.extend(validate_test(layout, case_id))
    # Duplicate ids across the project namespaces that must be unique.
    _check_project_duplicates(report, layout)
    return report


def validate_target(layout: ProjectLayout, target: str) -> ValidationReport:
    if target in ("", "all", "project"):
        return validate_project(layout)
    if target == "config":
        return validate_config(layout)
    if target == "policy":
        return validate_policy(layout)
    if target == "instructions":
        return validate_instructions(layout)
    if target in ("knowledge", "skill", "tool", "test", "mcp"):
        report = ValidationReport(target)
        if target == "knowledge":
            names = layout.knowledge_names()
            if not names:
                report.add("missing_file", layout.knowledge_dir, "no Knowledge bases")
            for name in names:
                report.extend(validate_knowledge(layout, name))
        elif target == "skill":
            for name in layout.skill_names():
                report.extend(validate_skill(layout, name))
        elif target == "tool":
            for name in layout.tool_names():
                report.extend(validate_tool(layout, name))
            for name in layout.mcp_names():
                report.extend(validate_mcp(layout, name))
        elif target == "mcp":
            for name in layout.mcp_names():
                report.extend(validate_mcp(layout, name))
        else:
            for case_id in layout.test_case_ids():
                report.extend(validate_test(layout, case_id))
        return report
    if target.startswith("knowledge."):
        name = target.split(".", 1)[1]
        return _named(layout, "knowledge", name, layout.knowledge_names(), validate_knowledge)
    if target.startswith("skill."):
        name = target.split(".", 1)[1]
        return _named(layout, "skill", name, layout.skill_names(), validate_skill)
    if target.startswith("tool."):
        name = target.split(".", 1)[1]
        if name in layout.mcp_names():
            return validate_mcp(layout, name)
        return _named(layout, "tool", name, layout.tool_names(), validate_tool)
    if target.startswith("ability.") and ".node." in target:
        rest = target.split(".", 1)[1]
        ability_id, _, node_id = rest.partition(".node.")
        report = ValidationReport(target)
        if ability_id not in layout.ability_ids():
            report.add("unresolved_reference", layout.abilities_dir,
                       f"Ability does not exist: {ability_id}")
            return report
        if node_id not in layout.node_ids(ability_id):
            report.add("unresolved_reference", layout.nodes_dir(ability_id),
                       f"Node does not exist: {node_id}")
            return report
        return validate_node(layout, ability_id, node_id)
    if target.startswith("ability."):
        ability_id = target.split(".", 1)[1]
        if ability_id not in layout.ability_ids():
            report = ValidationReport(target)
            report.add("unresolved_reference", layout.abilities_dir,
                       f"Ability does not exist: {ability_id}")
            return report
        return validate_ability(layout, ability_id)
    if target == "ability":
        report = ValidationReport("ability")
        if not layout.ability_ids():
            report.add("missing_file", layout.abilities_dir, "no Abilities")
        for ability_id in layout.ability_ids():
            report.extend(validate_ability(layout, ability_id))
        return report
    if target in ("node", "workflow"):
        report = ValidationReport(target)
        report.add("invalid_value", layout.root,
                   "Node is not a project-level target; enter its Ability first")
        return report
    report = ValidationReport(target)
    report.add("invalid_value", layout.root, f"unknown validation target: {target}")
    return report


def validate_scope(layout: ProjectLayout, scope: str, object_id: str = "",
                   ability_id: str = "") -> ValidationReport:
    if scope == "project":
        return validate_project(layout)
    if scope == "ability":
        return validate_ability(layout, object_id)
    if scope == "node":
        return validate_node(layout, ability_id, object_id)
    if scope == "skill":
        if object_id:
            return validate_skill(layout, object_id)
        report = ValidationReport("skill")
        for name in layout.skill_names():
            report.extend(validate_skill(layout, name))
        return report
    if scope == "tool":
        if object_id:
            return validate_tool(layout, object_id)
        report = ValidationReport("tool")
        for name in layout.tool_names():
            report.extend(validate_tool(layout, name))
        for name in layout.mcp_names():
            report.extend(validate_mcp(layout, name))
        return report
    if scope == "mcp":
        if object_id:
            return validate_mcp(layout, object_id)
        report = ValidationReport("mcp")
        for name in layout.mcp_names():
            report.extend(validate_mcp(layout, name))
        return report
    if scope == "knowledge":
        if object_id:
            return validate_knowledge(layout, object_id)
        report = ValidationReport("knowledge")
        for name in layout.knowledge_names():
            report.extend(validate_knowledge(layout, name))
        return report
    if scope == "instructions":
        return validate_instructions(layout)
    if scope == "policy":
        return validate_policy(layout)
    if scope == "config":
        return validate_config(layout)
    if scope == "test":
        if object_id:
            return validate_test(layout, object_id)
        report = ValidationReport("test")
        for case_id in layout.test_case_ids():
            report.extend(validate_test(layout, case_id))
        return report
    return validate_project(layout)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def load_yaml_text(text: str) -> Any:
    import yaml

    return yaml.safe_load(text)


def _read_mapping(path: Path, report: ValidationReport) -> Optional[dict[str, Any]]:
    try:
        data = load_yaml(path, default={})
    except CommandError as exc:
        report.add("invalid_syntax", path, exc.message)
        return None
    except Exception as exc:
        report.add("invalid_syntax", path, str(exc))
        return None
    if not isinstance(data, dict):
        report.add("invalid_type", path, "document must be a mapping", field_name="<root>")
        return None
    return data


def _load_mapping(path: Path) -> dict[str, Any]:
    try:
        data = load_yaml(path, default={})
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def _split_frontmatter(text: str) -> tuple[Optional[str], str]:
    if not text.startswith("---"):
        return None, text
    lines = text.splitlines()
    if len(lines) < 2 or lines[0].strip() != "---":
        return None, text
    for index in range(1, len(lines)):
        if lines[index].strip() in ("---", "..."):
            return "\n".join(lines[1:index]), "\n".join(lines[index + 1:])
    return None, text


def _decorator_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Call):
        return _decorator_name(node.func)
    if isinstance(node, ast.Attribute):
        return node.attr
    return ""


def _decorator_tool_name(function: ast.AST) -> str:
    for decorator in getattr(function, "decorator_list", []):
        if isinstance(decorator, ast.Call):
            for keyword in decorator.keywords:
                if keyword.arg == "name" and isinstance(keyword.value, ast.Constant):
                    return str(keyword.value.value)
    return ""


def _reference_exists(layout: ProjectLayout, kind: str, ref: str) -> bool:
    if kind == "skill":
        return layout.skill_md(ref).is_file()
    if kind == "tool":
        return layout.tool_py(ref).is_file() or layout.mcp_config(ref).is_file()
    if kind == "knowledge":
        return layout.knowledge_base_dir(ref).is_dir()
    return False


def _named(layout: ProjectLayout, kind: str, name: str, names: Iterable[str], validator) -> ValidationReport:
    report = ValidationReport(f"{kind}.{name}")
    if name not in set(names):
        location = {
            "skill": layout.skills_dir,
            "tool": layout.local_tools_dir,
            "knowledge": layout.knowledge_dir,
        }.get(kind, layout.root)
        report.add("unresolved_reference", location, f"{kind} does not exist: {name}")
        return report
    return validator(layout, name)


def _check_project_duplicates(report: ValidationReport, layout: ProjectLayout) -> None:
    # Tool and MCP namespaces are separate by design.
    skill_names = layout.skill_names()
    if len(skill_names) != len(set(skill_names)):
        report.add("duplicate_id", layout.skills_dir, "duplicate Skill ids")
    tool_names = layout.tool_names()
    if len(tool_names) != len(set(tool_names)):
        report.add("duplicate_id", layout.local_tools_dir, "duplicate Tool ids")
    node_keys: set[tuple[str, str]] = set()
    for ability_id in layout.ability_ids():
        for node_id in layout.node_ids(ability_id):
            key = (ability_id, node_id)
            if key in node_keys:
                report.add("duplicate_id", layout.nodes_dir(ability_id),
                           f"duplicate Node id: {node_id}")
            node_keys.add(key)
