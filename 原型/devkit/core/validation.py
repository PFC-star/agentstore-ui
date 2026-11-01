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

REQUIRED_CONFIG_KEYS = ("metadata",)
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
    metadata = data.get("metadata")
    if isinstance(metadata, dict):
        report.checks += 1
        name_value = str(metadata.get("name") or "")
        if not name_value.strip():
            report.add("missing_field", path, "metadata.name is required", field_name="metadata.name")
        elif ("/" in name_value or "\\" in name_value
              or ".." in name_value or name_value.startswith(".")):
            report.add("invalid_value", path,
                       "metadata.name must not contain path separators or '..'",
                       field_name="metadata.name")
        version = metadata.get("version")
        report.checks += 1
        if version is None:
            report.add("missing_field", path, "metadata.version is required", field_name="metadata.version")
        elif not isinstance(version, str) or not re.match(r"^\d+\.\d+\.\d+$", version):
            report.add("invalid_value", path, "metadata.version must be x.y.z",
                       field_name="metadata.version")
    elif metadata is not None:
        report.add("invalid_type", path, "metadata must be a mapping", field_name="metadata")
    runtime = data.get("runtime")
    if runtime is not None and not isinstance(runtime, dict):
        report.add("invalid_type", path, "runtime must be a mapping", field_name="runtime")
    variables = data.get("variables")
    if variables is not None and not isinstance(variables, dict):
        report.add("invalid_type", path, "variables must be a mapping", field_name="variables")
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
    permissions = data.get("permissions")
    if permissions is not None:
        report.checks += 1
        if not isinstance(permissions, dict):
            report.add("invalid_type", path, "permissions must be a mapping", field_name="permissions")
        else:
            for key, value in permissions.items():
                if isinstance(value, dict):
                    for child, decision in value.items():
                        prefix = f"permissions.{key}.{child}"
                        report.checks += 1
                        if isinstance(decision, bool) and child == "enabled":
                            continue  # documented boolean switch
                        if isinstance(decision, (list, dict)):
                            report.add("invalid_type", path,
                                       f"{prefix} must be allow|ask|deny, got {type(decision).__name__}",
                                       field_name=prefix)
                        elif not isinstance(decision, str):
                            report.add("invalid_type", path,
                                       f"{prefix} must be allow|ask|deny",
                                       field_name=prefix)
                        elif decision not in ("allow", "ask", "deny"):
                            report.add("invalid_value", path,
                                       f"{prefix} must be allow|ask|deny, got {decision!r}",
                                       field_name=prefix)
                elif isinstance(value, bool):
                    report.checks += 1
                    if key != "enabled":
                        report.add("invalid_type", path,
                                   f"permissions.{key} must be allow|ask|deny",
                                   field_name=f"permissions.{key}")
                elif isinstance(value, (list, dict)):
                    report.checks += 1
                    report.add("invalid_type", path,
                               f"permissions.{key} must be a mapping or allow|ask|deny",
                               field_name=f"permissions.{key}")
                elif isinstance(value, str) and value not in ("allow", "ask", "deny"):
                    report.checks += 1
                    report.add("invalid_value", path,
                               f"permissions.{key} must be allow|ask|deny",
                               field_name=f"permissions.{key}")
    return report


def validate_prompt(layout: ProjectLayout, report: Optional[ValidationReport] = None) -> ValidationReport:
    report = report or ValidationReport("prompt")
    report.checks += 1
    path = layout.prompt_path
    if not path.is_file():
        report.add("missing_file", path, "prompts/system.md is required")
        return report
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        report.add("invalid_value", path, "prompt must be UTF-8 text")
        return report
    except OSError as exc:
        report.add("load_error", path, str(exc))
        return report
    report.checks += 1
    if not text.strip():
        report.add("invalid_value", path, "prompt is empty")
    report.checks += 1
    config = _load_mapping(layout.config_path)
    allowed = set((config.get("variables") or {}).keys()) if isinstance(config.get("variables"), dict) else set()
    for match in TEMPLATE_PATTERN.finditer(text):
        variable = match.group(1)
        report.checks += 1
        if variable not in allowed and not variable.startswith("env."):
            report.add("unresolved_reference", path,
                       f"template variable is not defined in Config variables: {variable}",
                       line=text[: match.start()].count("\n") + 1, field_name=variable)
    if "{{" in text and "}}" not in text:
        report.add("invalid_syntax", path, "unterminated template expression")
    return report


def validate_ability(layout: ProjectLayout, ability_id: str,
                     report: Optional[ValidationReport] = None) -> ValidationReport:
    report = report or ValidationReport(f"ability.{ability_id}")
    directory = layout.ability_dir(ability_id)
    for filename in ("ability.yaml", "ability.md"):
        report.checks += 1
        if not (directory / filename).is_file():
            report.add("missing_file", directory / filename, f"required file missing: {filename}",
                       resource=ability_id)
    report.checks += 1
    if not layout.nodes_dir(ability_id).is_dir():
        report.add("missing_file", layout.nodes_dir(ability_id), "nodes/ directory is required",
                   resource=ability_id)
    data = _read_mapping(layout.ability_yaml(ability_id), report)
    if data is None:
        return report
    for key in ("id", "name", "description"):
        report.checks += 1
        if not str(data.get(key) or "").strip():
            report.add("missing_field", layout.ability_yaml(ability_id),
                       f"required field missing: {key}", field_name=key, resource=ability_id)
    if data.get("id") and data.get("id") != ability_id:
        report.add("invalid_value", layout.ability_yaml(ability_id),
                   f"id {data.get('id')!r} does not match directory {ability_id!r}",
                   field_name="id", resource=ability_id)
    declared = data.get("nodes")
    declared_ids: list[str] = []
    if declared is None:
        report.add("missing_field", layout.ability_yaml(ability_id),
                   "nodes must declare the Ability's Nodes", field_name="nodes", resource=ability_id)
    elif not isinstance(declared, list):
        report.add("invalid_type", layout.ability_yaml(ability_id),
                   "nodes must be a list", field_name="nodes", resource=ability_id)
    else:
        for entry in declared:
            node_id = entry.get("id") if isinstance(entry, dict) else entry
            if isinstance(node_id, str) and node_id:
                declared_ids.append(node_id)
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
    if entry and entry not in declared_ids and entry not in on_disk:
        report.add("unresolved_reference", layout.ability_yaml(ability_id),
                   f"entry Node does not exist: {entry}", field_name="entry", resource=ability_id)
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
    for filename in ("prompt.md", "description.md"):
        report.checks += 1
        if not (directory / filename).is_file():
            report.add("missing_file", directory / filename, f"required file missing: {filename}",
                       resource=f"{ability_id}/{node_id}")
    data = _read_mapping(directory / "node.yaml", report)
    if data is None:
        return report
    for key in ("id", "name", "description", "prompt"):
        report.checks += 1
        if not str(data.get(key) or "").strip():
            report.add("missing_field", directory / "node.yaml",
                       f"required field missing: {key}", field_name=key,
                       resource=f"{ability_id}/{node_id}")
    if data.get("id") and data.get("id") != node_id:
        report.add("invalid_value", directory / "node.yaml",
                   f"id {data.get('id')!r} does not match directory {node_id!r}", field_name="id")
    prompt = data.get("prompt")
    if isinstance(prompt, str) and prompt:
        candidate = (directory / prompt).resolve()
        if not is_relative_to(candidate, directory.resolve()):
            report.add("invalid_path", directory / "node.yaml",
                       f"prompt path escapes the Node directory: {prompt}", field_name="prompt")
        elif not candidate.is_file():
            report.add("unresolved_reference", directory / "node.yaml",
                       f"prompt file does not exist: {prompt}", field_name="prompt")
    for optional_key in ("requirements", "dod"):
        value = data.get(optional_key)
        if value:
            candidate = (directory / str(value)).resolve()
            report.checks += 1
            if not is_relative_to(candidate, directory.resolve()):
                report.add("invalid_path", directory / "node.yaml",
                           f"{optional_key} path escapes the Node directory: {value}",
                           field_name=optional_key)
            elif not candidate.is_file():
                report.add("unresolved_reference", directory / "node.yaml",
                           f"{optional_key} file does not exist: {value}", field_name=optional_key)
    for section, kind in (("skills", "skill"), ("tools", "tool"), ("knowledge", "knowledge")):
        for ref in node_refs(data, section):
            report.checks += 1
            if not _reference_exists(layout, kind, ref):
                report.add("unresolved_reference", directory / "node.yaml",
                           f"{kind} reference does not exist: {ref}", field_name=section)
    policy = data.get("permissions")
    if policy is not None and not isinstance(policy, dict):
        report.add("invalid_type", directory / "node.yaml",
                   "permissions must be a mapping", field_name="permissions")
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
            for key in ("name", "description"):
                report.checks += 1
                if not str(meta.get(key) or "").strip():
                    report.add("missing_field", path,
                               f"frontmatter field missing: {key}", field_name=key)
            if meta.get("name") and meta.get("name") != name:
                report.add("invalid_value", path,
                           f"frontmatter name {meta.get('name')!r} does not match directory {name!r}",
                           field_name="name")
            for key in ("scripts", "templates", "references", "assets"):
                values = meta.get(key) or []
                if isinstance(values, str):
                    values = [values]
                elif not isinstance(values, list):
                    report.add("invalid_type", path,
                               f"{key} must be a list of relative paths",
                               field_name=key)
                    continue
                for value in values:
                    report.checks += 1
                    target = (directory / str(value)).resolve()
                    if not is_relative_to(target, directory.resolve()):
                        report.add("invalid_path", path,
                                   f"{key} path escapes the Skill directory: {value}", field_name=key)
                    elif not target.exists():
                        report.add("unresolved_reference", path,
                                   f"{key} path does not exist: {value}", field_name=key)
    if not body.strip():
        report.add("invalid_value", path, "SKILL.md body is empty")
    scripts_dir = directory / "scripts"
    if scripts_dir.is_dir():
        for script in scripts_dir.rglob("*.py"):
            report.checks += 1
            try:
                ast.parse(script.read_text(encoding="utf-8"), filename=str(script))
            except SyntaxError as exc:
                report.add("invalid_syntax", script, f"Python syntax error: {exc.msg}", line=exc.lineno or 0)
            except (OSError, UnicodeDecodeError) as exc:
                report.add("load_error", script, str(exc))
    return report


def validate_tool(layout: ProjectLayout, name: str,
                  report: Optional[ValidationReport] = None) -> ValidationReport:
    report = report or ValidationReport(f"tool.{name}")
    tool_py = layout.tool_py(name)
    readme = layout.tool_readme(name)
    report.checks += 1
    if not tool_py.is_file():
        report.add("missing_file", tool_py, "tool.py is required", resource=name)
        return report
    report.checks += 1
    if not readme.is_file():
        report.add("missing_file", readme, "README.md is required", resource=name)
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
    decorated = [
        n for n in functions
        if any(_decorator_name(d) in ("tool", "mcp_tool") for d in n.decorator_list)
    ]
    callable_nodes = decorated or functions
    report.checks += 1
    if not callable_nodes:
        report.add("missing_field", tool_py, "no callable function found", field_name="function")
        return report
    function = callable_nodes[0]
    declared = _decorator_tool_name(function) or function.name
    if declared != name:
        report.add("invalid_value", tool_py,
                   f"tool id {declared!r} does not match directory {name!r}",
                   line=function.lineno, field_name="id")
    args = list(function.args.args)
    missing = [a.arg for a in args if a.annotation is None]
    if missing:
        report.add("missing_field", tool_py,
                   f"parameters missing type annotations: {', '.join(missing)}",
                   line=function.lineno, field_name="parameters")
    if function.returns is None:
        report.add("missing_field", tool_py, "return type annotation is required",
                   line=function.lineno, field_name="return")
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
    directory = layout.knowledge_base_dir(name)
    report.checks += 1
    if not directory.is_dir():
        report.add("missing_file", directory, "Knowledge directory is required", resource=name)
        return report
    retrieval_path = layout.retrieval_path
    try:
        retrieval = load_yaml(retrieval_path, default={})
    except CommandError as exc:
        report.add("invalid_syntax", retrieval_path, exc.message)
        retrieval = {}
    if not isinstance(retrieval, dict):
        report.add("invalid_type", retrieval_path, "retrieval.yaml must be a mapping",
                   field_name="<root>")
        retrieval = {}
    entry = retrieval.get(name)
    if not isinstance(entry, dict):
        report.add("unresolved_reference", retrieval_path,
                   f"retrieval.yaml has no entry for {name}", field_name=name)
        return report

    external = bool(entry.get("external"))
    raw_path = entry.get("path")
    if external:
        if not raw_path:
            report.add("missing_field", retrieval_path,
                       "external Knowledge requires a path", field_name=name)
            return report
        source = Path(str(raw_path)).expanduser()
        if not source.is_absolute():
            report.add("invalid_value", retrieval_path,
                       "external Knowledge path must be absolute", field_name=name)
            return report
        source = source.resolve()
        if not source.exists():
            report.add("missing_file", source, "external Knowledge source does not exist",
                       resource=name)
            return report
        files = _collect_knowledge_files(source, supported_only=True)
        if not files:
            report.add("missing_file", source, "external Knowledge source has no supported files",
                       resource=name)
            return report
        for file_path in files:
            report.checks += 1
            if file_path.suffix.lower() not in SUPPORTED_KNOWLEDGE_SUFFIXES:
                report.add("invalid_value", file_path,
                           f"unsupported knowledge format: {file_path.suffix}")
                continue
            try:
                file_path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                report.add("invalid_value", file_path, "file must be UTF-8")
            except OSError as exc:
                report.add("load_error", file_path, str(exc))
        return report

    if raw_path:
        report.checks += 1
        configured = (layout.root / str(raw_path)).resolve()
        if not is_relative_to(configured, layout.root):
            report.add("invalid_path", retrieval_path,
                       f"retrieval path escapes the project: {raw_path}", field_name=name)
        elif configured != directory.resolve():
            report.add("invalid_value", retrieval_path,
                       f"retrieval path does not match knowledge/{name}", field_name=name)
    files = _collect_knowledge_files(directory, supported_only=False)
    if not files:
        report.add("missing_file", directory, "Knowledge base is empty", resource=name)
    for file_path in files:
        report.checks += 1
        if file_path.suffix.lower() not in SUPPORTED_KNOWLEDGE_SUFFIXES:
            report.add("invalid_value", file_path,
                       f"unsupported knowledge format: {file_path.suffix}")
            continue
        try:
            file_path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            report.add("invalid_value", file_path, "file must be UTF-8")
        except OSError as exc:
            report.add("load_error", file_path, str(exc))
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
    for key in ("id", "name", "input"):
        report.checks += 1
        if key not in data:
            report.add("missing_field", path, f"required field missing: {key}", field_name=key)
    if data.get("id") and data.get("id") != case_id:
        report.add("invalid_value", path,
                   f"id {data.get('id')!r} does not match file {case_id!r}", field_name="id")
    if "expect_contains" not in data and "expect" not in data and "assert" not in data:
        report.add("missing_field", path, "test case needs expect_contains, expect or assert",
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
    report.extend(validate_prompt(layout))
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
    if target == "prompt":
        return validate_prompt(layout)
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
    if scope == "prompt":
        return validate_prompt(layout)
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
