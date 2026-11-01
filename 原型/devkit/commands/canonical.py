"""Canonical command layer for chapters 4.1-4.5.

This module owns everything outside a Run: scope navigation, parsing, help,
completion, panels and the resource/project commands.  The legacy ``Handler``
is still used for the Run layer (chapter 4.6), which is deliberately out of
scope here.
"""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional

from ..core.layout import ProjectLayout, ResourceRecord
from ..core.paths import display_path, find_named_files, is_relative_to, resolve
from ..core.result import CommandError, ErrorCode, OperationResult
from ..core.spec import (
    CommandRegistry, CommandSpec, ParsedCommand, Token, parse, prompt_for,
    tokenize, SCOPE_ABILITY, SCOPE_CONFIG, SCOPE_IDE, SCOPE_KNOWLEDGE, SCOPE_MCP,
    SCOPE_NODE, SCOPE_POLICY, SCOPE_PROJECT, SCOPE_PROMPT, SCOPE_RUN, SCOPE_SESSION,
    SCOPE_SKILL, SCOPE_TEST, SCOPE_TOOL, SCOPE_WORKSPACE, RESOURCE_SCOPES,
)
from ..core.text import format_table, is_dot_key
from ..core.validation import ValidationReport, validate_project, validate_scope, validate_target
from ..core.yamlio import dump_yaml, is_sensitive_key, load_yaml
from ..services import ability as ability_service
from ..services import build as build_service
from ..services import config as config_service
from ..services import ide as ide_service
from ..services import knowledge as knowledge_service
from ..services import mcp as mcp_service
from ..services import policy as policy_service
from ..services import session as session_service
from ..services import skill as skill_service
from ..services import submit as submit_service
from ..services import testrunner
from ..services import tool as tool_service
from ..services import workspace as workspace_service
from ..services.auth import PrototypeAuth
from ..services.base import ProjectService, belongs_to_project
from ..style import Color, Style, visible_width


# ---------------------------------------------------------------------------
# Scope
# ---------------------------------------------------------------------------

@dataclass
class Scope:
    kind: str
    object_id: str = ""
    ability_id: str = ""

    def to_dict(self) -> dict[str, str]:
        return {"kind": self.kind, "id": self.object_id, "ability": self.ability_id}

    @classmethod
    def from_dict(cls, data: dict[str, str]) -> "Scope":
        return cls(str(data.get("kind", SCOPE_PROJECT)), str(data.get("id", "")),
                   str(data.get("ability", "")))

    @property
    def prompt(self) -> str:
        return prompt_for(self.kind, self.object_id)


@dataclass
class Panel:
    title: str
    stage: str
    kind: str = "select"              # select | input | confirm
    options: list[tuple[str, str, Any]] = field(default_factory=list)
    index: int = 0
    prompt: str = ""
    masked: bool = False
    buffer: str = ""
    impact: list[str] = field(default_factory=list)
    data: dict[str, Any] = field(default_factory=dict)
    on_submit: Optional[Callable[[Any], Optional[OperationResult]]] = None
    on_cancel: Optional[Callable[[], Optional[OperationResult]]] = None

    @property
    def current_value(self) -> Any:
        if not self.options:
            return None
        index = max(0, min(self.index, len(self.options) - 1))
        return self.options[index][2]


# ---------------------------------------------------------------------------
# Command layer
# ---------------------------------------------------------------------------

class CanonicalCommands:
    def __init__(self, app):
        self.app = app
        self.state = app.state
        self.registry = CommandRegistry()
        self.panel: Optional[Panel] = None
        self.auth = PrototypeAuth()
        self.scopes: list[Scope] = [Scope(SCOPE_PROJECT)]
        self._load_scope()
        self._restore_auth()
        self._restore_history()

    # ------------------------------------------------------------------
    # Scope persistence
    # ------------------------------------------------------------------
    def _load_scope(self) -> None:
        data = getattr(self.state, "canonical_scope", None)
        if isinstance(data, dict):
            stored_project = str(data.get("project") or "")
            if stored_project and stored_project != self._cwd_key():
                return
            stack = data.get("stack")
            if isinstance(stack, list) and stack:
                scopes = [Scope.from_dict(item) for item in stack if isinstance(item, dict)]
                if scopes and scopes[0].kind == SCOPE_PROJECT:
                    self.scopes = scopes
            elif data.get("kind"):
                self.scopes = [Scope.from_dict(data)]

    @staticmethod
    def _cwd_key() -> str:
        try:
            return str(Path.cwd().resolve())
        except OSError:
            return str(Path.cwd())

    def _save_scope(self) -> None:
        self.state.canonical_scope = {
            "project": self._cwd_key(),
            "stack": [scope.to_dict() for scope in self.scopes],
        }
        self.state.save()

    @property
    def scope(self) -> Scope:
        return self.scopes[-1]

    def _push(self, scope: Scope) -> None:
        self.scopes.append(scope)
        self._save_scope()

    def _replace(self, scope: Scope) -> None:
        self.scopes[-1] = scope
        self._save_scope()

    def _pop(self) -> Optional[Scope]:
        if len(self.scopes) <= 1:
            return None
        self.scopes.pop()
        self._save_scope()
        return self.scope

    def _reset_to_project(self) -> None:
        self.scopes = [Scope(SCOPE_PROJECT)]
        self._save_scope()

    def prompt_label(self) -> str:
        return self.scope.prompt

    def refresh_scope_state(self) -> None:
        """Drop persisted scopes whose objects disappeared since last launch."""
        self._reload_history_if_needed()
        stored = self.state.canonical_scope if isinstance(self.state.canonical_scope, dict) else {}
        if stored.get("project") and stored.get("project") != self._cwd_key():
            self._reset_to_project()
        layout = self.layout()
        if not layout.exists:
            if len(self.scopes) != 1 or self.scope.kind != SCOPE_PROJECT:
                self._reset_to_project()
            return
        valid: list[Scope] = [self.scopes[0]]
        for scope in self.scopes[1:]:
            if scope.kind == SCOPE_ABILITY:
                if scope.object_id not in layout.ability_ids():
                    break
            elif scope.kind == SCOPE_NODE:
                if (scope.ability_id not in layout.ability_ids()
                        or scope.object_id not in layout.node_ids(scope.ability_id)):
                    break
            valid.append(scope)
        if len(valid) != len(self.scopes):
            self.scopes = valid or [Scope(SCOPE_PROJECT)]
            self._save_scope()

    # ------------------------------------------------------------------
    # Infrastructure
    # ------------------------------------------------------------------
    def layout(self) -> ProjectLayout:
        root = Path(self.state.project_path or os.getcwd())
        return ProjectLayout(root)

    def _validate_layout(self) -> ProjectLayout:
        layout = self.layout()
        if not layout.exists:
            raise CommandError(
                ErrorCode.PRECONDITION,
                "no TrisMind project in the current directory",
                remediation=["run `trismind` in an empty directory to create one"],
            )
        return layout

    def _restore_auth(self) -> None:
        if self.state.logged_in and self.state.account:
            self.auth.restore(self.state.account)

    def _restore_history(self) -> None:
        self._history_key = self._project_key()
        self.history = list(self.state.command_history.get(self._history_key, [])[-200:])
        self.history_index = -1

    def _reload_history_if_needed(self) -> None:
        key = self._project_key()
        if key != getattr(self, "_history_key", None):
            self._history_key = key
            self.history = list(self.state.command_history.get(key, [])[-200:])
            self.history_index = -1

    def _project_key(self) -> str:
        try:
            return str(Path(self.state.project_path or os.getcwd()).resolve())
        except OSError:
            return str(self.state.project_path or os.getcwd())

    def record_history(self, raw: str) -> None:
        value = raw.strip()
        if not value:
            return
        if self.history and self.history[-1] == value:
            return
        self.history.append(value)
        self.history = self.history[-200:]
        key = self._project_key()
        self.state.command_history[key] = list(self.history)
        self.state.save()

    def history_previous(self, current: str) -> str:
        if not self.history:
            return current
        if self.history_index == -1:
            self.history_index = len(self.history) - 1
        elif self.history_index > 0:
            self.history_index -= 1
        return self.history[self.history_index]

    def history_next(self) -> str:
        if not self.history:
            return ""
        if self.history_index == -1:
            return ""
        if self.history_index < len(self.history) - 1:
            self.history_index += 1
            return self.history[self.history_index]
        self.history_index = -1
        return ""

    # ------------------------------------------------------------------
    # Dispatch
    # ------------------------------------------------------------------
    def dispatch(self, raw: str) -> tuple[bool, Optional[OperationResult]]:
        """Return (recognized, result). Recognized commands enter history."""
        line = raw.strip()
        if not line:
            return False, None
        try:
            tokens = tokenize(line)
        except CommandError as exc:
            return True, exc.as_result()
        if not tokens:
            return False, None
        name = tokens[0].value
        spec = self.registry.find(name, self.scope.kind)
        if spec is None:
            suggestion = self.registry.did_you_mean(name, self.scope.kind)
            details = []
            if suggestion:
                details.append(f"did you mean: {suggestion}")
            details.append(f"available: {', '.join(sorted(self.registry.names_for(self.scope.kind)))}")
            return True, OperationResult.failure(
                ErrorCode.INVALID_INPUT,
                f"unknown command at {self.scope.prompt} ▸: {name}",
                details=details,
                remediation=["type `help` to list commands"],
            )
        try:
            parsed = parse(spec, tokens[1:])
            # Preserve the exact argument text (quotes, spacing) for delegated
            # Run-layer commands.
            parsed.raw = line[len(name):].lstrip()
            handler = getattr(self, spec.handler, None)
            if handler is None:
                raise CommandError(ErrorCode.NOT_IMPLEMENTED, f"command not wired: {spec.name}")
            result = handler(parsed)
            if result is not None:
                result.data.setdefault("__executed__", True)
            return True, result
        except CommandError as exc:
            return True, exc.as_result()
        except Exception as exc:  # defensive: never crash the TUI
            return True, OperationResult.failure(
                ErrorCode.IO_ERROR, f"{name}: {exc}",
                remediation=["see `help`", "retry the command"],
            )

    # ------------------------------------------------------------------
    # Completion
    # ------------------------------------------------------------------
    def complete(self, text: str) -> list[Any]:
        from ..models import Completion

        tokens = []
        try:
            tokens = tokenize(text)
        except CommandError:
            return []
        command_name = tokens[0].value if tokens else ""
        spec = self.registry.find(command_name, self.scope.kind) if command_name else None
        if spec is None or len(tokens) == 1 and not text.endswith(" "):
            prefix = command_name if not text.endswith(" ") else ""
            return [
                Completion(text=s.name, description=s.summary, kind="command")
                for s in self.registry.suggest(prefix, self.scope.kind)
            ]
        arg_index = (len(tokens) - 1) if text.endswith(" ") else (len(tokens) - 2)
        # Flag values: --bump <Tab>, --workspace <Tab>, ...
        flag_spec = None
        flag_prefix = ""
        if text.endswith(" ") and tokens and tokens[-1].value.startswith("--"):
            flag_spec = spec.arg(tokens[-1].value[2:].replace("-", "_"))
        elif len(tokens) >= 2 and tokens[-2].value.startswith("--"):
            flag_spec = spec.arg(tokens[-2].value[2:].replace("-", "_"))
            flag_prefix = tokens[-1].value
        if flag_spec is not None and flag_spec.kind == "flag":
            if flag_spec.choices:
                return [
                    Completion(text=choice, description=flag_spec.description, kind="param")
                    for choice in flag_spec.choices
                    if choice.startswith(flag_prefix)
                ]
            if flag_spec.completer:
                return [
                    Completion(text=value, description=description, kind="param")
                    for value, description in self._provider(
                        flag_spec.completer, flag_prefix, spec, arg_index, tokens
                    )
                ]
        positional = spec.positional_specs()
        if arg_index < 0:
            arg_index = 0
        if arg_index < len(positional):
            arg = positional[arg_index]
            current = "" if text.endswith(" ") else tokens[-1].value
            values = self._provider(arg.completer, current, spec, arg_index, tokens)
            return [
                Completion(text=value, description=description, kind="param")
                for value, description in values
            ]
        if not text.endswith(" "):
            current = tokens[-1].value
            if current.startswith("-"):
                return [
                    Completion(text=f"--{flag.name.replace('_', '-')}", description=flag.description,
                               kind="param")
                    for flag in spec.flag_specs()
                ]
        return []

    def _provider(self, name: str, prefix: str, spec: CommandSpec,
                  arg_index: int, tokens: list[Token]) -> list[tuple[str, str]]:
        layout = self.layout()
        values: list[tuple[str, str]] = []
        if name == "workspace":
            for ws_id, record in sorted(self.state.workspaces.items()):
                if belongs_to_project(record, layout):
                    values.append((ws_id, record.get("path", "")))
        elif name == "session":
            for sess_id, record in sorted(self.state.sessions.items()):
                if belongs_to_project(record, layout):
                    values.append((sess_id, record.get("name", "")))
        elif name == "snapshot":
            workspace_id = tokens[1].value if len(tokens) > 1 else ""
            record = self.state.workspaces.get(workspace_id, {})
            for snap in record.get("snapshots", []):
                values.append((snap.get("id", ""), snap.get("message", "")))
        elif name in ("skill", "tool", "mcp", "knowledge", "ability", "node"):
            if name == "skill":
                values = [(n, "Skill") for n in layout.skill_names()]
            elif name == "tool":
                values = [(n, "Tool") for n in layout.tool_names()]
            elif name == "mcp":
                values = [(n, "MCP server") for n in layout.mcp_names()]
            elif name == "knowledge":
                values = [(n, "Knowledge") for n in layout.knowledge_names()]
            elif name == "ability":
                values = [(a, "Ability") for a in layout.ability_ids()]
            elif name == "node":
                ability_id = self.scope.ability_id or (self.scope.object_id if self.scope.kind == SCOPE_ABILITY else "")
                values = [(n, "Node") for n in layout.node_ids(ability_id)] if ability_id else []
        elif name in ("project_file", "project_path"):
            root = layout.root
            if prefix.startswith(("/", "\\", "~")):
                return []
            base, fragment = (prefix.rsplit("/", 1) + [""])[:2] if "/" in prefix else ("", prefix)
            if ".." in Path(base).parts:
                return []
            directory = (root / base) if base else root
            try:
                if not is_relative_to(directory.resolve(), root.resolve()):
                    return []
                entries = sorted(directory.iterdir()) if directory.is_dir() else []
            except OSError:
                entries = []
            for entry in entries:
                if entry.name.startswith("."):
                    continue
                try:
                    rel = str(entry.relative_to(root))
                except ValueError:
                    continue
                if not entry.name.startswith(fragment):
                    continue
                values.append((rel + ("/" if entry.is_dir() else ""), ""))
        elif name == "test_case":
            values = [(cid, layout.root.joinpath("test").as_posix()) for cid in layout.test_case_ids()]
        elif name == "mcp_tool":
            server = tokens[1].value if len(tokens) > 1 else ""
            config = layout.mcp_configs().get(server, {})
            for entry in config.get("tools") or []:
                if isinstance(entry, dict) and entry.get("name"):
                    values.append((str(entry["name"]), str(entry.get("description") or "")))
        elif name == "policy_key":
            try:
                data = load_yaml(layout.policy_path, default={}) or {}
                from ..core.yamlio import flatten
                values = [(k, "") for k, _ in flatten(data)]
            except Exception:
                values = []
        elif name == "config_key":
            try:
                data = load_yaml(layout.config_path, default={}) or {}
                from ..core.yamlio import flatten
                values = [(k, "") for k, _ in flatten(data)]
            except Exception:
                values = []
        elif name == "validate_target":
            values = [(t, "") for t in (
                "config", "policy", "prompt", "knowledge", "skill", "tool", "ability", "test",
            )]
        elif name == "new_id":
            return []
        if prefix:
            values = [(v, d) for v, d in values if v.startswith(prefix)]
        return values[:20]

    # ------------------------------------------------------------------
    # Panels
    # ------------------------------------------------------------------
    def _open_panel(self, panel: Panel) -> OperationResult:
        self.panel = panel
        return OperationResult.info(panel.title)

    def close_panel(self) -> None:
        self.panel = None

    @staticmethod
    def _fit(text: str, width: int) -> str:
        text = str(text)
        if width <= 0:
            return ""
        return text if len(text) <= width else text[: max(1, width - 1)] + "…"

    def panel_lines(self, width: int) -> list[str]:
        panel = self.panel
        if panel is None:
            return []
        budget = max(12, width - 4)
        lines = [f"{Color.cyan()}{Style.BOLD}{self._fit(panel.title, budget)}{Style.RESET}"]
        for line in panel.impact[:5]:
            lines.append(f"  {Style.DIM}{self._fit(line, budget)}{Style.RESET}")
        if panel.kind in ("select", "confirm"):
            total = len(panel.options)
            rows = 6
            index = max(0, min(panel.index, max(0, total - 1)))
            if total <= rows:
                start = 0
            else:
                start = max(0, min(index - rows // 2, total - rows))
            end = min(total, start + rows)
            if start > 0:
                lines.append(f"  {Style.DIM}↑ {start} more…{Style.RESET}")
            for pos in range(start, end):
                label, description, _value = panel.options[pos]
                marker = "●" if pos == index else "○"
                color = Color.green() if pos == index else Style.DIM
                label = self._fit(label, max(8, budget // 2))
                desc_budget = max(4, budget - len(label) - 3)
                plain = f"{marker} {label}"
                if description:
                    plain += f"  {self._fit(description, desc_budget)}"
                lines.append(f"  {color}{self._fit(plain, budget)}{Style.RESET}")
            if end < total:
                lines.append(f"  {Style.DIM}↓ {total - end} more…{Style.RESET}")
            hint = "↑↓ select · Enter confirm · Esc cancel"
        else:
            shown = "*" * min(len(panel.buffer), 40) if panel.masked else self._fit(panel.buffer, budget)
            lines.append(f"  {Style.DIM}{self._fit(panel.prompt, budget)}{Style.RESET}  {shown}")
            hint = "Enter confirm · Esc cancel"
        lines.append(f"  {Style.DIM}{hint}{Style.RESET}")
        return lines

    def panel_key(self, key: str) -> Optional[OperationResult]:
        panel = self.panel
        if panel is None:
            return None
        from ..input import line_editor as le

        if key == le.KEY_ESC:
            self.panel = None
            if panel.on_cancel:
                return panel.on_cancel()
            return OperationResult.cancelled()
        if panel.kind in ("select", "confirm"):
            if key in (le.KEY_UP, "k"):
                panel.index = (panel.index - 1) % max(1, len(panel.options))
                return None
            if key in (le.KEY_DOWN, "j"):
                panel.index = (panel.index + 1) % max(1, len(panel.options))
                return None
            if key in (le.KEY_ENTER, "\n"):
                value = panel.current_value
                self.panel = None
                if panel.on_submit:
                    return panel.on_submit(value)
                return None
            return None
        # input panel
        if key in (le.KEY_BACKSPACE, "\x7f", "\b"):
            panel.buffer = panel.buffer[:-1]
            return None
        if key in (le.KEY_ENTER, "\n"):
            value = panel.buffer
            self.panel = None
            if panel.on_submit:
                return panel.on_submit(value)
            return None
        if isinstance(key, str) and len(key) == 1 and key.isprintable():
            panel.buffer += key
        return None

    def _input(self, title: str, prompt: str, on_submit: Callable[[str], Optional[OperationResult]],
               *, masked: bool = False, data: Optional[dict[str, Any]] = None) -> OperationResult:
        return self._open_panel(Panel(
            title=title, stage="input", kind="input", prompt=prompt,
            masked=masked, data=dict(data or {}), on_submit=on_submit,
        ))

    def _choose(self, title: str, options: list[tuple[str, str, Any]],
                on_submit: Callable[[Any], Optional[OperationResult]],
                *, impact: Optional[list[str]] = None,
                data: Optional[dict[str, Any]] = None) -> OperationResult:
        return self._open_panel(Panel(
            title=title, stage="select", kind="select", options=options,
            impact=list(impact or []), data=dict(data or {}), on_submit=on_submit,
        ))

    def _confirm(self, title: str, lines: list[str], confirm_label: str,
                 on_confirm: Callable[[], Optional[OperationResult]]) -> OperationResult:
        def submit(value: Any) -> Optional[OperationResult]:
            if value == "confirm":
                return on_confirm()
            return OperationResult.cancelled()

        return self._open_panel(Panel(
            title=title, stage="confirm", kind="confirm",
            options=[("Cancel", "leave everything unchanged", "cancel"),
                     (confirm_label, "this cannot be undone", "confirm")],
            impact=lines, on_submit=submit, on_cancel=lambda: OperationResult.cancelled(),
        ))

    # ------------------------------------------------------------------
    # Output helpers
    # ------------------------------------------------------------------
    def emit(self, result: Optional[OperationResult]) -> None:
        if result is None:
            return
        handler = self.app.handler
        if result.severity == "error" or not result.ok:
            suggested = []
            for item in result.remediation:
                suggested.append((item, ""))
            handler.error(result.message, "", suggested or None)
            for detail in result.details:
                handler.msg(f"  {Style.DIM}{detail}{Style.RESET}")
            handler.msg("")
            return
        if result.severity == "success":
            handler.ok(result.message, result.details)
        elif result.severity == "warning":
            handler.warn(result.message)
            for detail in result.details:
                handler.msg(f"  {Style.DIM}{detail}{Style.RESET}")
            handler.msg("")
        else:
            if result.message:
                handler.info(result.message)
            for detail in result.details:
                handler.msg(f"    {detail}")
            if result.message or result.details:
                handler.msg("")
    @staticmethod
    def _report_result(report: ValidationReport, title: str = "",
                       layout: Optional[ProjectLayout] = None,
                       scope: str = "") -> OperationResult:
        lines = []
        for issue in report.issues:
            lines.append(f"❎ {issue.as_line()}")
        if title:
            lines.insert(0, title)
        summary = report.summary()
        if report.ok:
            if layout is not None:
                lines.extend(CanonicalCommands._success_tree(layout, scope or report.scope))
            return OperationResult.success(
                f"validation successful · {summary}",
                details=lines,
            )
        return OperationResult.failure(
            ErrorCode.VALIDATION_FAILED,
            f"validation error · {summary}",
            details=lines,
        )

    @staticmethod
    def _success_tree(layout: ProjectLayout, scope: str) -> list[str]:
        """A compact ✅ tree for a successful validation run."""
        if scope in ("project", ""):
            lines = [
                "✅ trismind/config.yaml",
                "✅ trismind/policy.yaml",
                "✅ prompts/system.md",
            ]
            for ability_id in layout.ability_ids():
                record = layout.load_ability(ability_id)
                nodes = layout.node_ids(ability_id)
                lines.append(f"✅ Ability({ability_id})  {record.name}  nodes={len(nodes)}")
                for node_id in nodes:
                    lines.append(f"    ✅ Node({node_id})")
            groups = [
                ("skills", layout.skill_names()),
                ("tools/local", layout.tool_names()),
                ("tools/mcp", layout.mcp_names()),
                ("knowledge", layout.knowledge_names()),
                ("test", layout.test_case_ids()),
            ]
            for label, names in groups:
                for name in names:
                    lines.append(f"✅ {label}/{name}")
            return lines
        if scope.startswith("ability.") and ".node." in scope:
            return [f"✅ {scope}"]
        if scope.startswith("ability."):
            ability_id = scope.split(".", 1)[1]
            lines = [f"✅ abilities/{ability_id}/ability.yaml",
                     f"✅ abilities/{ability_id}/ability.md"]
            for node_id in layout.node_ids(ability_id):
                lines.append(f"✅ abilities/{ability_id}/nodes/{node_id}")
            return lines
        if scope.startswith("skill."):
            return [f"✅ skills/{scope.split('.', 1)[1]}/SKILL.md"]
        if scope.startswith("tool."):
            name = scope.split(".", 1)[1]
            return [f"✅ tools/local/{name}/tool.py", f"✅ tools/local/{name}/README.md"]
        if scope.startswith("mcp."):
            return [f"✅ tools/mcp/{scope.split('.', 1)[1]}/config.yaml"]
        if scope.startswith("knowledge."):
            return [f"✅ knowledge/{scope.split('.', 1)[1]}/"]
        if scope.startswith("test."):
            return [f"✅ test/{scope.split('.', 1)[1]}.test.yaml"]
        if scope == "policy":
            return ["✅ trismind/policy.yaml"]
        if scope == "config":
            return ["✅ trismind/config.yaml"]
        if scope == "prompt":
            return ["✅ prompts/system.md"]
        return [f"✅ {scope}"]

    # ==================================================================
    # Global commands
    # ==================================================================
    def help(self, parsed: ParsedCommand) -> OperationResult:
        lines = self.registry.render_help(self.scope.kind, self.scope.prompt)
        return OperationResult.info("", details=lines)

    def login(self, parsed: ParsedCommand) -> OperationResult:
        if self.state.logged_in and self.state.account:
            return OperationResult.info(f"already logged in as {self.state.account}")
        challenge = self.auth.begin()
        opened = "opening" if challenge.opened else "open this link manually"
        try:
            session = self.auth.wait(challenge)
        except CommandError as exc:
            return exc.as_result()
        self.state.logged_in = True
        self.state.account = session.account
        self.state.save()
        return OperationResult.success(
            f"successfully logged in as {session.account}",
            details=[f"url {challenge.url}", f"{opened}", "waiting for browser...",
                     "auth adapter: prototype sandbox"],
        )

    def logout(self, parsed: ParsedCommand) -> OperationResult:
        if not self.state.logged_in:
            return OperationResult.info("not logged in")
        account = self.state.account
        self.auth.logout()
        self.state.logged_in = False
        self.state.account = ""
        self.state.save()
        return OperationResult.success(f"successfully logged out {account}")

    def exit(self, parsed: ParsedCommand) -> OperationResult:
        if self.scope.kind == SCOPE_PROJECT:
            self.app.running = False
            return OperationResult.info("exiting TrisMind")
        previous = self._pop()
        if previous is None:
            self.app.running = False
            return OperationResult.info("exiting TrisMind")
        return OperationResult.info(f"returned to {previous.prompt} ▸")

    # ==================================================================
    # Navigation
    # ==================================================================
    def _ensure_page_scope(self, kind: str) -> OperationResult:
        if self.scope.kind == kind:
            return OperationResult.info(f"already at {prompt_for(kind)} ▸")
        self._push(Scope(kind))
        return OperationResult.info(f"entered {prompt_for(kind)} ▸")

    def enter_ability(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        layout = self._validate_layout()
        abilities = layout.ability_ids()
        options = []
        for ability_id in abilities:
            record = layout.load_ability(ability_id)
            options.append((ability_id, record.name, ability_id))
        options.append(("New Ability", "create a new Ability", "new"))

        def selected(value: Any) -> Optional[OperationResult]:
            if value == "new":
                return self._input("New Ability", "Ability id:", self._create_ability)
            self._push(Scope(SCOPE_ABILITY, str(value)))
            return OperationResult.success(f"entered Ability({value}) ▸")

        if not abilities:
            return self._choose(
                "Select Ability",
                [("New Ability", "create the first Ability", "new")],
                selected,
            )
        return self._choose("Select Ability", options, selected)

    def _create_ability(self, ability_id: str) -> Optional[OperationResult]:
        try:
            layout = self._validate_layout()
            record = ability_service.create_ability(layout, ability_id.strip())
        except CommandError as exc:
            return exc.as_result()
        if self.scope.kind == SCOPE_ABILITY:
            self._replace(Scope(SCOPE_ABILITY, record.id))
        else:
            self._push(Scope(SCOPE_ABILITY, record.id))
        return OperationResult.success(
            f"created Ability({record.id})",
            details=[f"path {display_path(record.path.parent, layout.root)}",
                     "files ability.yaml, ability.md, nodes/"],
        )

    def enter_skill(self, parsed: ParsedCommand) -> OperationResult:
        self._ensure_page_scope(SCOPE_SKILL)
        return OperationResult.info("")

    def enter_tool(self, parsed: ParsedCommand) -> OperationResult:
        self._ensure_page_scope(SCOPE_TOOL)
        return OperationResult.info("")

    def enter_knowledge(self, parsed: ParsedCommand) -> OperationResult:
        self._ensure_page_scope(SCOPE_KNOWLEDGE)
        return OperationResult.info("")

    def enter_prompt(self, parsed: ParsedCommand) -> OperationResult:
        self._ensure_page_scope(SCOPE_PROMPT)
        return OperationResult.info("")

    def enter_policy(self, parsed: ParsedCommand) -> OperationResult:
        self._ensure_page_scope(SCOPE_POLICY)
        return OperationResult.info("")

    def enter_config(self, parsed: ParsedCommand) -> OperationResult:
        self._ensure_page_scope(SCOPE_CONFIG)
        return OperationResult.info("")

    def enter_test(self, parsed: ParsedCommand) -> OperationResult:
        self._ensure_page_scope(SCOPE_TEST)
        return OperationResult.info("")

    def enter_workspace(self, parsed: ParsedCommand) -> OperationResult:
        self._ensure_page_scope(SCOPE_WORKSPACE)
        return OperationResult.info("")

    def enter_session(self, parsed: ParsedCommand) -> OperationResult:
        self._ensure_page_scope(SCOPE_SESSION)
        return OperationResult.info("")

    def enter_mcp(self, parsed: ParsedCommand) -> OperationResult:
        if self.scope.kind != SCOPE_TOOL:
            return OperationResult.failure(ErrorCode.PRECONDITION, "MCP is entered from Tool ▸")
        self._push(Scope(SCOPE_MCP))
        return OperationResult.info("entered MCP ▸")

    # ==================================================================
    # Project commands
    # ==================================================================
    def validate(self, parsed: ParsedCommand) -> OperationResult:
        try:
            layout = self._validate_layout()
            target = str(parsed.get("target") or "") if self.scope.kind == SCOPE_PROJECT else ""
            if self.scope.kind != SCOPE_PROJECT:
                target = str(parsed.get("target") or "")
                if target and self.scope.kind in (
                    SCOPE_ABILITY, SCOPE_NODE, SCOPE_PROMPT, SCOPE_POLICY, SCOPE_CONFIG,
                ):
                    return OperationResult.failure(
                        ErrorCode.INVALID_INPUT,
                        "validate takes no target on this page; the current object is fixed",
                    )
                object_id = target or self.scope.object_id
                report = validate_scope(
                    layout, self.scope.kind, object_id, self.scope.ability_id
                )
            elif target:
                if target.startswith(("node", "workflow", "mcp")):
                    return OperationResult.failure(
                        ErrorCode.INVALID_VALUE,
                        f"{target} is not a project-level validation target",
                        remediation=["ability.<id>", "tool.<name>", "skill.<name>"],
                    )
                report = validate_target(layout, target)
            else:
                report = validate_project(layout)
            return self._report_result(report, layout=layout, scope=report.scope)
        except CommandError as exc:
            return exc.as_result()

    def build(self, parsed: ParsedCommand) -> OperationResult:
        try:
            layout = self._validate_layout()
            self.app.handler.info("building · validating then packaging")
            result = build_service.build(layout)
        except CommandError as exc:
            return exc.as_result()
        counts = result.get("counts", {})
        return OperationResult.success(
            "build successful",
            details=[
                f"validation   {result.get('validation')}",
                "resources    " + " · ".join(f"{k} {v}" for k, v in counts.items()),
                f"manifest     {result['manifest']}",
                f"package      {result['package']}",
                f"version      {result['version']}",
            ],
            data=result,
        )

    def submit(self, parsed: ParsedCommand) -> OperationResult:
        try:
            layout = self._validate_layout()
            bump = str(parsed.flags.get("bump", ""))
            version = str(parsed.flags.get("version", ""))
            note = str(parsed.flags.get("note", ""))
            if bump and version:
                return OperationResult.failure(
                    ErrorCode.INVALID_INPUT,
                    "--bump and --version are mutually exclusive",
                )
            self.app.handler.info("submitting · validating, packaging, preflight, upload")
            result = submit_service.submit(
                layout,
                bump="" if version else (bump or "patch"),
                version=version,
                note=note,
                logged_in=bool(self.state.logged_in),
                online=bool(self.state.online),
            )
        except CommandError as exc:
            return exc.as_result()
        self.state.current_version = result["version"]
        self.state.review_status = result["status"]
        self.state.submissions.append({
            "id": result["submission"],
            "version": result["version"],
            "note": result["note"],
            "status": result["status"],
            "review_url": result["review_url"],
        })
        self.state.save()
        return OperationResult.success(
            "submitted for review",
            details=[
                f"project      {result['project']}",
                f"version      {result['version']}",
                f"submission   {result['submission']}",
                f"status       {result['status']}",
                f"manifest     {result['manifest']}",
                f"package      {result['package']}",
                f"review       {result['review_url']}",
                f"note         {result['note']}",
            ],
            data=result,
        )

    def run(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        self._sync_legacy_project()
        self.app.handler.cmd_run(parsed.raw)
        return None

    def open_run_exit(self) -> Optional[OperationResult]:
        """Run-layer exit confirmation (chapter 4.6 delegates here)."""
        session = self.state.current_session or "(none)"
        options = [
            ("Keep outputs", "exit and keep workspace artifacts", "keep"),
            ("Revert files", "exit and discard this run's partial writes", "revert"),
            ("Cancel", "stay in the run", "cancel"),
        ]

        def submit(value: Any) -> Optional[OperationResult]:
            if value == "cancel":
                return OperationResult.cancelled()
            note = "kept workspace artifacts"
            if value == "revert":
                note = "revert is a prototype marker; inspect the workspace before cleanup"
            self.app.handler.exit_current_session()
            self._sync_canonical_after_run()
            return OperationResult.success(f"exited run {session}", details=[note])

        return self._choose("Exit run?", options, submit)

    def _sync_canonical_after_run(self) -> None:
        self.state.current_scope = "project"
        self.state.current_page = "Project"
        if self.scopes and self.scopes[0].kind == SCOPE_PROJECT:
            self.scopes = [self.scopes[0]]
            self._save_scope()
        self.state.save()

    def offer_migration(self) -> Optional[OperationResult]:
        """Offer a one-click migration of the legacy Node/Workflow layout."""
        from ..core.migrate import detect, migrate

        layout = self.layout()
        if not layout.exists:
            return None
        plan = detect(layout)
        if not plan.needed:
            return None
        if plan.conflicts:
            return OperationResult.warning(
                "legacy Node layout detected",
                details=plan.summary() + ["resolve the conflicts before migrating"],
            )
        options = [
            ("Migrate now", "move legacy nodes into an Ability and local tools to tools/local", "migrate"),
            ("Later", "keep the current files unchanged", "cancel"),
        ]

        def submit(value: Any) -> Optional[OperationResult]:
            if value != "migrate":
                return OperationResult.cancelled()
            try:
                result = migrate(layout, plan)
            except CommandError as exc:
                return exc.as_result()
            self.refresh_scope_state()
            return OperationResult.success(
                "migration successful",
                details=result.get("details", []),
            )

        return self._choose("Legacy project layout detected", options, submit)

    def _sync_legacy_project(self) -> None:
        """The Run layer (chapter 4.6) still reads legacy project fields."""
        layout = self.layout()
        if not layout.exists:
            return
        config = load_yaml(layout.config_path, default={}) or {}
        metadata = config.get("metadata") if isinstance(config, dict) else {}
        name = str((metadata or {}).get("name") or layout.root.name)
        if (self.state.current_project != name
                or self.state.project_path != str(layout.root)):
            self.state.add_project(name, str(layout.root), "detected")
            self.state.current_project = name
            self.state.project_path = str(layout.root)
            self.state.current_scope = "project"
            self.state.current_page = "Project"
            self.state.save()

    # ==================================================================
    # Ability
    # ==================================================================
    def ability_new(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        value = str(parsed.get("id") or "")
        if value:
            return self._create_ability(value)
        return self._input("New Ability", "Ability id:", self._create_ability)

    def ability_list(self, parsed: ParsedCommand) -> OperationResult:
        layout = self._validate_layout()
        rows = ability_service.list_abilities(layout)
        if not rows:
            return OperationResult.info("(none)")
        return OperationResult.info("", details=format_table(
            ["id", "name", "nodes", "description"],
            [[record.id, record.name, len(layout.node_ids(record.id)), record.description]
             for record in rows],
        ))

    def ability_switch(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        layout = self._validate_layout()
        options = [(aid, layout.load_ability(aid).name, aid) for aid in layout.ability_ids()]
        if not options:
            return OperationResult.failure(ErrorCode.NOT_FOUND, "no Abilities")
        value = str(parsed.get("id") or "")
        if value:
            if value not in layout.ability_ids():
                return OperationResult.failure(ErrorCode.NOT_FOUND, f"Ability not found: {value}")
            self._replace(Scope(SCOPE_ABILITY, value))
            return OperationResult.success(f"switched to Ability({value}) ▸")

        def selected(choice: Any) -> Optional[OperationResult]:
            self._replace(Scope(SCOPE_ABILITY, str(choice)))
            return OperationResult.success(f"switched to Ability({choice}) ▸")

        return self._choose("Switch Ability", options, selected)

    def ability_node(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        layout = self._validate_layout()
        ability_id = self.scope.object_id
        node_ids = layout.node_ids(ability_id)
        options = [(nid, layout.load_node(ability_id, nid).name, nid) for nid in node_ids]
        options.append(("New Node", "create a Node in this Ability", "new"))

        def selected(value: Any) -> Optional[OperationResult]:
            if value == "new":
                return self._input("New Node", "Node id:", self._create_node)
            self._push(Scope(SCOPE_NODE, str(value), ability_id))
            return OperationResult.success(f"entered Node({value}) ▸")

        return self._choose("Select Node", options, selected)

    def _create_node(self, node_id: str) -> Optional[OperationResult]:
        try:
            layout = self._validate_layout()
            ability_id = self.scope.ability_id or self.scope.object_id
            record = ability_service.create_node(layout, ability_id, node_id.strip())
        except CommandError as exc:
            return exc.as_result()
        if self.scope.kind == SCOPE_NODE:
            self._replace(Scope(SCOPE_NODE, record.id, ability_id))
        else:
            self._push(Scope(SCOPE_NODE, record.id, ability_id))
        return OperationResult.success(
            f"created Node({record.id}) in Ability({ability_id})",
            details=[f"path {display_path(record.path.parent, layout.root)}",
                     "files node.yaml, prompt.md, description.md"],
        )

    def ability_validate(self, parsed: ParsedCommand) -> OperationResult:
        try:
            layout = self._validate_layout()
            return self._report_result(
                validate_scope(layout, SCOPE_ABILITY, self.scope.object_id),
                layout=layout, scope=f"ability.{self.scope.object_id}",
            )
        except CommandError as exc:
            return exc.as_result()

    def ability_delete(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        layout = self._validate_layout()
        ability_id = self.scope.object_id
        record = layout.load_ability(ability_id)
        nodes = layout.node_ids(ability_id)
        lines = [
            f"directory       {display_path(record.path.parent, layout.root)}",
            f"nodes           {len(nodes)}" + (f" ({', '.join(nodes)})" if nodes else ""),
            "references      will be removed from trismind/config.yaml",
        ]

        def confirmed() -> Optional[OperationResult]:
            try:
                result = ability_service.delete_ability(layout, ability_id)
            except CommandError as exc:
                return exc.as_result()
            self._pop()
            return OperationResult.success(
                f"deleted Ability({ability_id})",
                details=result["details"],
            )

        return self._confirm(f"Delete Ability({ability_id})?", lines, "Delete Ability", confirmed)

    # ==================================================================
    # Node
    # ==================================================================
    def node_new(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        value = str(parsed.get("id") or "")
        if value:
            return self._create_node(value)
        return self._input("New Node", "Node id:", self._create_node)

    def node_list(self, parsed: ParsedCommand) -> OperationResult:
        layout = self._validate_layout()
        ability_id = self.scope.ability_id
        rows = ability_service.list_nodes(layout, ability_id)
        if not rows:
            return OperationResult.info("(none)")
        rows_out = []
        for record in rows:
            directory = record.path.parent
            rows_out.append([
                record.id,
                record.name,
                "yes" if (directory / "requirements.md").is_file() else "no",
                "yes" if (directory / "dod.md").is_file() else "no",
                display_path(directory, layout.root),
            ])
        return OperationResult.info("", details=format_table(
            ["id", "name", "requirements", "dod", "path"], rows_out,
        ))

    def node_switch(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        layout = self._validate_layout()
        ability_id = self.scope.ability_id
        node_ids = layout.node_ids(ability_id)
        options = [(nid, layout.load_node(ability_id, nid).name, nid) for nid in node_ids]
        if not options:
            return OperationResult.failure(ErrorCode.NOT_FOUND, "no Nodes in this Ability")
        value = str(parsed.get("id") or "")
        if value:
            if value not in node_ids:
                return OperationResult.failure(ErrorCode.NOT_FOUND, f"Node not found: {value}")
            self._replace(Scope(SCOPE_NODE, value, ability_id))
            return OperationResult.success(f"switched to Node({value}) ▸")

        def selected(choice: Any) -> Optional[OperationResult]:
            self._replace(Scope(SCOPE_NODE, str(choice), ability_id))
            return OperationResult.success(f"switched to Node({choice}) ▸")

        return self._choose("Switch Node", options, selected)

    def node_validate(self, parsed: ParsedCommand) -> OperationResult:
        try:
            layout = self._validate_layout()
            return self._report_result(
                validate_scope(layout, SCOPE_NODE, self.scope.object_id, self.scope.ability_id),
                layout=layout,
                scope=f"ability.{self.scope.ability_id}.node.{self.scope.object_id}",
            )
        except CommandError as exc:
            return exc.as_result()

    def node_delete(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        layout = self._validate_layout()
        ability_id = self.scope.ability_id
        node_id = self.scope.object_id
        record = layout.load_node(ability_id, node_id)
        lines = [
            f"directory       {display_path(record.path.parent, layout.root)}",
            "references      will be removed from ability.yaml and ability.md",
        ]

        def confirmed() -> Optional[OperationResult]:
            try:
                result = ability_service.delete_node(layout, ability_id, node_id)
            except CommandError as exc:
                return exc.as_result()
            self._pop()
            return OperationResult.success(f"deleted Node({node_id})", details=result["details"])

        return self._confirm(f"Delete Node({node_id})?", lines, "Delete Node", confirmed)

    # ==================================================================
    # Skill
    # ==================================================================
    def skill_new(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        name = str(parsed.get("name") or "")
        if name:
            return self._create_skill(name)
        return self._input("New Skill", "Skill name:", self._create_skill)

    def _create_skill(self, name: str) -> Optional[OperationResult]:
        try:
            layout = self._validate_layout()
            record = skill_service.create_skill(layout, name.strip())
        except CommandError as exc:
            return exc.as_result()
        return OperationResult.success(
            f"created Skill {record['name']}",
            details=[f"path {record['path']}",
                     "directories scripts/ templates/ references/ assets/"],
        )

    def skill_list(self, parsed: ParsedCommand) -> OperationResult:
        layout = self._validate_layout()
        rows = skill_service.list_skills(layout)
        if not rows:
            return OperationResult.info("(none)")
        data = []
        for row in rows:
            counts = row.get("counts", {})
            data.append([
                row["name"], counts.get("scripts", 0), counts.get("templates", 0),
                counts.get("references", 0), counts.get("assets", 0),
                row["path"], ", ".join(row.get("used_by", [])) or "-",
            ])
        return OperationResult.info("", details=format_table(
            ["name", "scripts", "templates", "references", "assets", "path", "used_by"], data,
        ))

    def skill_validate(self, parsed: ParsedCommand) -> OperationResult:
        layout = self._validate_layout()
        name = str(parsed.get("name") or "")
        if name and name not in layout.skill_names():
            return OperationResult.failure(
                ErrorCode.NOT_FOUND, f"Skill not found: {name}",
                details=[f"available: {', '.join(layout.skill_names()) or '(none)'}"],
            )
        return self._report_result(
            skill_service.validate_skills(layout, name), layout=layout,
            scope=f"skill.{name}" if name else "skill",
        )

    def skill_delete(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        layout = self._validate_layout()
        name = str(parsed.get("name") or "")
        if name not in layout.skill_names():
            return OperationResult.failure(ErrorCode.NOT_FOUND, f"Skill not found: {name}")
        used_by = ProjectService(layout.root).refs_to("skills", name)
        lines = [
            f"directory       skills/{name}",
            f"references      {', '.join(used_by) if used_by else '(none)'}",
            "action          delete directory and remove references atomically",
        ]

        def confirmed() -> Optional[OperationResult]:
            try:
                result = skill_service.delete_skill(layout, name)
            except CommandError as exc:
                return exc.as_result()
            return OperationResult.success(
                f"deleted Skill {name}",
                details=[f"references updated: {', '.join(result.get('touched_files', [])) or '(none)'}"],
            )

        return self._confirm(f"Delete Skill {name}?", lines, "Delete Skill", confirmed)

    # ==================================================================
    # Tool / MCP
    # ==================================================================
    def tool_new(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        name = str(parsed.get("name") or "")
        if name:
            return self._create_tool(name)
        return self._input("New Tool", "Tool name:", self._create_tool)

    def _create_tool(self, name: str) -> Optional[OperationResult]:
        try:
            layout = self._validate_layout()
            record = tool_service.create_tool(layout, name.strip())
        except CommandError as exc:
            return exc.as_result()
        return OperationResult.success(
            f"created Tool {record['name']}",
            details=[f"entry {record.get('entry','')}"],
        )

    def tool_list(self, parsed: ParsedCommand) -> OperationResult:
        layout = self._validate_layout()
        rows = tool_service.list_tools(layout)
        details = ["Local tools"]
        if rows.get("local"):
            details.extend(format_table(
                ["name", "entry", "function", "refs"],
                [[row["name"], row.get("entry", ""), row.get("function", ""),
                  ", ".join(row.get("refs", [])) or "-"] for row in rows["local"]],
            ))
        else:
            details.append("  (none)")
        details.extend(["", "MCP servers"])
        if rows.get("mcp"):
            details.extend(format_table(
                ["name", "type", "state", "tools", "enabled"],
                [[row["name"], row.get("type", ""), row.get("state", ""),
                  row.get("discovered", 0), row.get("enabled", 0)] for row in rows["mcp"]],
            ))
        else:
            details.append("  (none)")
        return OperationResult.info("", details=details)

    def tool_validate(self, parsed: ParsedCommand) -> OperationResult:
        layout = self._validate_layout()
        name = str(parsed.get("name") or "")
        if name and name not in layout.tool_names():
            return OperationResult.failure(
                ErrorCode.NOT_FOUND, f"local Tool not found: {name}",
                details=[f"available: {', '.join(layout.tool_names()) or '(none)'}"],
            )
        return self._report_result(
            tool_service.validate_tools(layout, name), layout=layout,
            scope=f"tool.{name}" if name else "tool",
        )

    def tool_delete(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        layout = self._validate_layout()
        name = str(parsed.get("name") or "")
        if name not in layout.tool_names():
            return OperationResult.failure(ErrorCode.NOT_FOUND, f"local Tool not found: {name}")
        used_by = ProjectService(layout.root).refs_to("tools", name)
        lines = [
            f"directory       tools/local/{name}",
            f"references      {', '.join(used_by) if used_by else '(none)'}",
            "action          delete local Tool only; tools/mcp is untouched",
        ]

        def confirmed() -> Optional[OperationResult]:
            try:
                result = tool_service.delete_tool(layout, name)
            except CommandError as exc:
                return exc.as_result()
            return OperationResult.success(
                f"deleted Tool {name}",
                details=[f"references updated: {', '.join(result.get('touched_files', [])) or '(none)'}"],
            )

        return self._confirm(f"Delete Tool {name}?", lines, "Delete Tool", confirmed)

    def mcp_add(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        name = str(parsed.get("name") or "")
        if not name:
            return self._input("Add MCP server", "Server name:", self._mcp_ask_transport)
        return self._mcp_ask_transport(name)

    def _mcp_ask_transport(self, name: str) -> Optional[OperationResult]:
        name = name.strip()
        if not name:
            return OperationResult.failure(ErrorCode.INVALID_INPUT, "server name is required")
        options = [
            ("Remote", "HTTPS endpoint", "remote"),
            ("Local", "spawn a local command", "local"),
        ]

        def selected(value: Any) -> Optional[OperationResult]:
            if value == "remote":
                return self._input(
                    f"Add MCP {name} · HTTPS URL", "URL:",
                    lambda raw: self._mcp_finish(name, {"transport": "remote", "url": raw.strip()}),
                )
            return self._input(
                f"Add MCP {name} · command", "Command:",
                lambda raw: self._mcp_finish(name, {"transport": "local", "command": raw.strip()}),
            )

        return self._choose(f"Add MCP {name}", options, selected)

    def _mcp_finish(self, name: str, spec: dict[str, Any]) -> Optional[OperationResult]:
        try:
            layout = self._validate_layout()
            record = mcp_service.add_server(layout, name, spec)
        except CommandError as exc:
            return exc.as_result()
        return OperationResult.success(
            f"added MCP server {name}",
            details=[f"type {record.get('type','')}",
                     f"config {record.get('config','')}",
                     "state not_connected",
                     f"next `connect {name}`"],
        )

    def mcp_add_json(self, parsed: ParsedCommand) -> OperationResult:
        try:
            layout = self._validate_layout()
            name = str(parsed.get("name") or "")
            raw = parsed.remainder or " ".join(parsed.rest)
            if not raw:
                raw = str(parsed.get("json") or "")
            spec = mcp_service.parse_add_json(raw)
            record = mcp_service.add_server(layout, name, spec)
        except CommandError as exc:
            return exc.as_result()
        return OperationResult.success(
            f"added MCP server {name}",
            details=[f"config {record.get('config','')}", "state not_connected"],
        )

    def mcp_discover(self, parsed: ParsedCommand) -> OperationResult:
        try:
            layout = self._validate_layout()
            result = mcp_service.discover(layout, str(parsed.get("name") or ""))
        except CommandError as exc:
            return exc.as_result()
        return OperationResult.success(
            "discovery successful (prototype adapter)",
            details=[f"found     {result['found']}",
                     f"added     {result['added']}",
                     f"updated   {result['updated']}",
                     f"disabled  {result['disabled']}"],
            data=result,
        )

    def mcp_connect(self, parsed: ParsedCommand) -> OperationResult:
        try:
            layout = self._validate_layout()
            result = mcp_service.connect(layout, str(parsed.get("name") or ""))
        except CommandError as exc:
            return exc.as_result()
        return OperationResult.success(
            "status connected",
            details=[f"server  {result.get('name','')}",
                     f"address {result.get('endpoint','')}",
                     "adapter prototype sandbox"],
        )

    def mcp_list(self, parsed: ParsedCommand) -> OperationResult:
        layout = self._validate_layout()
        rows = mcp_service.list_servers(layout)
        if not rows:
            return OperationResult.info("(none)")
        return OperationResult.info("", details=format_table(
            ["name", "type", "endpoint", "state", "auth", "tools", "enabled"],
            [[row["name"], row.get("type", ""), row.get("endpoint", ""),
              row.get("state", ""), row.get("auth", ""),
              row.get("discovered", 0), row.get("enabled", 0)] for row in rows],
        ))

    def mcp_schema(self, parsed: ParsedCommand) -> OperationResult:
        try:
            layout = self._validate_layout()
            data = mcp_service.schema(layout, str(parsed.get("name") or ""),
                                      str(parsed.get("tool") or ""))
        except CommandError as exc:
            return exc.as_result()
        details = [
            f"server       {data.get('server', '')}",
            f"tool         {data.get('tool', '')}",
            f"description  {data.get('description', '') or '-'}",
        ]
        schema = data.get("input_schema") if isinstance(data.get("input_schema"), dict) else {}
        properties = schema.get("properties") if isinstance(schema.get("properties"), dict) else {}
        required = data.get("required") or schema.get("required") or []
        if properties:
            details.append("input fields")
            details.extend(format_table(
                ["field", "type", "required", "description"],
                [[name, prop.get("type", "") if isinstance(prop, dict) else "",
                  "yes" if name in required else "no",
                  prop.get("description", "") if isinstance(prop, dict) else ""]
                 for name, prop in properties.items()],
                indent="  ",
            ))
        else:
            details.append("input fields  (none)")
        details.append(f"returns      {data.get('returns') or '-'}")
        details.append(f"permissions  {', '.join(data.get('permissions') or []) or '-'}")
        return OperationResult.info("", details=details)

    def mcp_validate(self, parsed: ParsedCommand) -> OperationResult:
        layout = self._validate_layout()
        name = str(parsed.get("name") or "")
        return self._report_result(
            mcp_service.validate_servers(layout, name), layout=layout,
            scope=f"mcp.{name}" if name else "mcp",
        )

    def mcp_delete(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        layout = self._validate_layout()
        name = str(parsed.get("name") or "")
        if name not in layout.mcp_names():
            return OperationResult.failure(ErrorCode.NOT_FOUND, f"MCP server not found: {name}")
        used_by = ProjectService(layout.root).refs_to("tools", name)
        lines = [
            f"directory       tools/mcp/{name}",
            f"references      {', '.join(used_by) if used_by else '(none)'}",
            "action          delete config and remove Ability/Node/Policy references",
        ]

        def confirmed() -> Optional[OperationResult]:
            try:
                result = mcp_service.delete_server(layout, name)
            except CommandError as exc:
                return exc.as_result()
            return OperationResult.success(
                f"deleted MCP server {name}",
                details=[f"references updated: {', '.join(result.get('touched_files', [])) or '(none)'}"],
            )

        return self._confirm(f"Delete MCP server {name}?", lines, "Delete server", confirmed)

    # ==================================================================
    # Knowledge
    # ==================================================================
    def knowledge_add(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        name = str(parsed.get("name") or "")
        path = str(parsed.get("path") or "")
        if not name:
            return self._input("Add Knowledge", "Knowledge name:", self._knowledge_ask_path)
        if not path:
            return self._knowledge_ask_path(name)
        return self._create_knowledge(name, path)

    def _knowledge_ask_path(self, name: str) -> Optional[OperationResult]:
        return self._input(
            f"Add Knowledge {name}", "Source path (inside the project):",
            lambda value: self._create_knowledge(name, value),
        )

    def _create_knowledge(self, name: str, path: str) -> Optional[OperationResult]:
        try:
            layout = self._validate_layout()
            result = knowledge_service.add_knowledge(layout, name.strip(), path.strip())
        except CommandError as exc:
            return exc.as_result()
        mode = "registered in place (not copied)" if result.get("external") else f"copied {result['copied']} file(s)"
        return OperationResult.success(
            f"added Knowledge {result['name']}",
            details=[f"source      {result['destination']}",
                     f"files       {result.get('files', result['copied'])}",
                     f"mode        {mode}",
                     f"config      {result['retrieval']}"],
            data=result,
        )

    def knowledge_list(self, parsed: ParsedCommand) -> OperationResult:
        layout = self._validate_layout()
        rows = knowledge_service.list_knowledge(layout)
        if not rows:
            return OperationResult.info("(none)")
        return OperationResult.info("", details=format_table(
            ["name", "files", "format", "external", "modified", "path"],
            [[row["name"], row["file_count"], row["format"],
              "yes" if row.get("external") else "no",
              row.get("modified") or "-", row.get("path", "")] for row in rows],
        ))

    def knowledge_validate(self, parsed: ParsedCommand) -> OperationResult:
        layout = self._validate_layout()
        name = str(parsed.get("name") or "")
        return self._report_result(
            knowledge_service.validate_knowledge_bases(layout, name), layout=layout,
            scope=f"knowledge.{name}" if name else "knowledge",
        )

    def knowledge_preview(self, parsed: ParsedCommand) -> OperationResult:
        try:
            layout = self._validate_layout()
            rows = knowledge_service.preview_knowledge(
                layout, str(parsed.get("name") or ""), str(parsed.get("query") or "")
            )
        except CommandError as exc:
            return exc.as_result()
        if not rows:
            return OperationResult.info("(no matching excerpts)")
        details = []
        for row in rows:
            details.append(
                f"{row['file']}:{row['start_line']}-{row['end_line']}  score={row['score']}"
            )
            details.append(f"  {row['excerpt']}")
        return OperationResult.info("", details=details)

    def knowledge_delete(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        layout = self._validate_layout()
        name = str(parsed.get("name") or "")
        if name not in layout.knowledge_names():
            return OperationResult.failure(ErrorCode.NOT_FOUND, f"Knowledge not found: {name}")
        rows = knowledge_service.list_knowledge(layout)
        used_by = next((row.get("used_by", []) for row in rows if row["name"] == name), [])
        lines = [
            f"directory       knowledge/{name}",
            f"config          knowledge/retrieval.yaml",
            f"references      {', '.join(used_by) if used_by else '(none)'}",
        ]

        def confirmed() -> Optional[OperationResult]:
            try:
                result = knowledge_service.delete_knowledge(layout, name)
            except CommandError as exc:
                return exc.as_result()
            return OperationResult.success(
                f"deleted Knowledge {name}",
                details=[f"references updated: {', '.join(result.get('touched_files', [])) or '(none)'}"],
            )

        return self._confirm(f"Delete Knowledge {name}?", lines, "Delete Knowledge", confirmed)

    # ==================================================================
    # Prompt
    # ==================================================================
    def prompt_list(self, parsed: ParsedCommand) -> OperationResult:
        layout = self._validate_layout()
        path = layout.prompt_path
        size = path.stat().st_size if path.is_file() else 0
        return OperationResult.info("", details=format_table(
            ["name", "path", "purpose", "status", "size"],
            [["system", "prompts/system.md", "outer Manager Agent prompt",
              "present" if path.is_file() else "missing", f"{size} B"]],
        ))

    def prompt_validate(self, parsed: ParsedCommand) -> OperationResult:
        try:
            layout = self._validate_layout()
            return self._report_result(validate_target(layout, "prompt"), layout=layout, scope="prompt")
        except CommandError as exc:
            return exc.as_result()

    # ==================================================================
    # Policy / Config
    # ==================================================================
    def policy_list(self, parsed: ParsedCommand) -> OperationResult:
        try:
            layout = self._validate_layout()
            rows = policy_service.list_policy(layout)
        except CommandError as exc:
            return exc.as_result()
        if not rows:
            return OperationResult.info("(empty)")
        return OperationResult.info("", details=format_table(
            ["key", "value", "source"],
            [[row["key"], repr(row["value"]), row["source"]] for row in rows],
        ))

    def policy_get(self, parsed: ParsedCommand) -> OperationResult:
        try:
            layout = self._validate_layout()
            result = policy_service.get_policy(layout, str(parsed.get("key") or ""))
        except CommandError as exc:
            return exc.as_result()
        return OperationResult.info(f"{result['key']} = {result['value']!r}")

    def policy_set(self, parsed: ParsedCommand) -> OperationResult:
        try:
            layout = self._validate_layout()
            key = str(parsed.get("key") or "")
            value = str(parsed.get("value") or "")
            if not is_dot_key(key):
                return OperationResult.failure(ErrorCode.INVALID_INPUT, f"invalid Policy key: {key}")
            result = policy_service.set_policy(layout, key, value)
        except CommandError as exc:
            return exc.as_result()
        return OperationResult.success(
            f"updated {result['key']}",
            details=[f"previous {result['previous']!r}", f"value    {result['value']!r}",
                     "validation successful"],
        )

    def policy_validate(self, parsed: ParsedCommand) -> OperationResult:
        try:
            layout = self._validate_layout()
            return self._report_result(policy_service.validate_policy(layout), layout=layout, scope="policy")
        except CommandError as exc:
            return exc.as_result()

    def config_list(self, parsed: ParsedCommand) -> OperationResult:
        try:
            layout = self._validate_layout()
            rows = config_service.list_config(layout)
        except CommandError as exc:
            return exc.as_result()
        return OperationResult.info("", details=format_table(
            ["key", "value"],
            [[row["key"], repr(row["value"])] for row in rows],
        ))

    def config_get(self, parsed: ParsedCommand) -> OperationResult:
        try:
            layout = self._validate_layout()
            result = config_service.get_config(layout, str(parsed.get("key") or ""))
        except CommandError as exc:
            return exc.as_result()
        return OperationResult.info(f"{result['key']} = {result['value']!r}")

    def config_set(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        layout = self._validate_layout()
        key = str(parsed.get("key") or "")
        value = parsed.get("value")
        if not is_dot_key(key):
            return OperationResult.failure(ErrorCode.INVALID_INPUT, f"invalid Config key: {key}")
        if value is None:
            sensitive = is_sensitive_key(key)
            return self._input(
                f"Config {key}", "value (masked):" if sensitive else "value:",
                lambda raw: self._apply_config(layout, key, raw, masked=sensitive),
                masked=sensitive,
            )
        return self._apply_config(layout, key, str(value))

    def _apply_config(self, layout: ProjectLayout, key: str, value: str,
                      masked: bool = False) -> Optional[OperationResult]:
        try:
            result = config_service.set_config(layout, key, value, masked_input=masked)
        except CommandError as exc:
            return exc.as_result()
        if result.get("needs_input"):
            return self._input(
                f"Config {key}", "value (masked):" if result.get("masked") else "value:",
                lambda raw: self._apply_config(layout, key, raw, masked=bool(result.get("masked"))),
                masked=bool(result.get("masked")),
            )
        return OperationResult.success(
            f"updated {result['key']}",
            details=[f"value      {result['value']!r}", "validation successful"],
        )

    def config_validate(self, parsed: ParsedCommand) -> OperationResult:
        try:
            layout = self._validate_layout()
            return self._report_result(config_service.validate_config(layout), layout=layout, scope="config")
        except CommandError as exc:
            return exc.as_result()

    # ==================================================================
    # Test
    # ==================================================================
    def test_list(self, parsed: ParsedCommand) -> OperationResult:
        try:
            layout = self._validate_layout()
            rows = testrunner.list_cases(layout)
        except CommandError as exc:
            return exc.as_result()
        if not rows:
            return OperationResult.info("(none)")
        return OperationResult.info("", details=format_table(
            ["id", "name", "last result", "path"],
            [[row["id"], row["name"], row["last_result"], row["path"]] for row in rows],
        ))

    def test_new(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        name = str(parsed.get("name") or "")
        if name:
            return self._create_test(name)
        return self._input("New test case", "Case name:", self._create_test)

    def _create_test(self, name: str) -> Optional[OperationResult]:
        try:
            layout = self._validate_layout()
            result = testrunner.create_case(layout, name.strip())
        except CommandError as exc:
            return exc.as_result()
        return OperationResult.success(
            f"created test case {result['id']}",
            details=[f"path {result['path']}"],
        )

    def test_run(self, parsed: ParsedCommand) -> OperationResult:
        try:
            layout = self._validate_layout()
            case_id = str(parsed.get("case") or "")
            result = testrunner.run_cases(layout, case_id)
        except CommandError as exc:
            return exc.as_result()
        details = []
        for case in result["cases"]:
            details.append(
                f"{case['id']:<28} {case['status']:<12} {case['duration_ms']}ms"
            )
            for line in case.get("diff", []):
                details.append(f"  {line}")
        summary = result["summary"]
        details.append(
            f"cases {summary['cases']}  successful {summary['successful']}  "
            f"error {summary['error']}  status {summary['status']}"
        )
        details.append("runtime prototype (deterministic adapter)")
        if summary["status"] == "successful":
            return OperationResult.success("test run successful", details=details)
        return OperationResult.failure(ErrorCode.VALIDATION_FAILED, "test run failed", details=details)

    def test_delete(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        layout = self._validate_layout()
        case_id = str(parsed.get("id") or "")
        path = layout.test_case_path(case_id)
        if not path.is_file():
            return OperationResult.failure(ErrorCode.NOT_FOUND, f"test case not found: {case_id}")

        def confirmed() -> Optional[OperationResult]:
            try:
                result = testrunner.delete_case(layout, case_id)
            except CommandError as exc:
                return exc.as_result()
            return OperationResult.success(f"deleted test case {case_id}",
                                           details=[f"path {result['path']}"])

        return self._confirm(f"Delete test case {case_id}?", [f"file {path}"],
                             "Delete case", confirmed)

    def test_validate(self, parsed: ParsedCommand) -> OperationResult:
        try:
            layout = self._validate_layout()
            return self._report_result(validate_scope(layout, SCOPE_TEST), layout=layout, scope="test")
        except CommandError as exc:
            return exc.as_result()

    # ==================================================================
    # Workspace
    # ==================================================================
    def workspace_list(self, parsed: ParsedCommand) -> OperationResult:
        try:
            layout = self._validate_layout()
            rows = workspace_service.list_workspaces(
                layout, self.state.workspaces, self.state.sessions
            )
        except CommandError as exc:
            return exc.as_result()
        if not rows:
            return OperationResult.info("(none)")
        details: list[str] = []
        for index, row in enumerate(rows):
            if index:
                details.append("")
            details.append(f"{row['id']}  {row['path']}")
            details.extend(format_table(
                ["field", "value"],
                [
                    ["created", row.get("created") or "-"],
                    ["modified", row.get("modified") or "-"],
                    ["files", f"{row.get('file_count', 0)} ({self._human_size(row.get('size_bytes', 0))})"],
                ],
                indent="    ",
            ))
            snapshots = row.get("snapshots") or []
            if snapshots:
                details.append("    snapshots")
                details.extend(format_table(
                    ["id", "time", "message"],
                    [[s.get("id", ""), s.get("time") or "-", s.get("message") or "-"]
                     for s in snapshots],
                    indent="      ",
                ))
            else:
                details.append("    snapshots")
                details.append("      (none)")
            sessions = row.get("sessions") or []
            if sessions:
                details.append("    sessions")
                details.extend(format_table(
                    ["id", "name"],
                    [[s.get("id", ""), s.get("name") or "-"] for s in sessions],
                    indent="      ",
                ))
            else:
                details.append("    sessions")
                details.append("      (none)")
        return OperationResult.info("", details=details)

    @staticmethod
    def _human_size(value: int) -> str:
        size = float(value or 0)
        for unit in ("B", "KB", "MB", "GB"):
            if size < 1024 or unit == "GB":
                return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} GB"

    def workspace_new(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        path = str(parsed.get("path") or "")
        if not path:
            return self._input("New workspace", "Directory (relative to project root):",
                               lambda value: self._create_workspace(value))
        return self._create_workspace(path)

    def _create_workspace(self, path: str, clear: bool = False) -> Optional[OperationResult]:
        try:
            layout = self._validate_layout()
            result = workspace_service.create_workspace(
                layout, self.state.workspaces, self.state.save, path.strip() or None, clear=clear
            )
        except CommandError as exc:
            if exc.code == ErrorCode.CONFIRM_REQUIRED:
                lines = [f"directory       {path}",
                         "contents        will be permanently deleted"] + exc.details
                return self._confirm(
                    "Directory is not empty", lines, "Clear and create",
                    lambda: self._create_workspace(path, clear=True),
                )
            return exc.as_result()
        return OperationResult.success(
            f"created {result['id']}",
            details=[f"path {result['path']}", "snapshots (none)"],
        )

    def workspace_snapshot(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        layout = self._validate_layout()
        workspace_id = str(parsed.get("workspace_id") or "")
        message = str(parsed.get("message") or "")
        if not workspace_id:
            return self._choose_workspace("Snapshot which workspace?",
                                          lambda ws: self._snapshot_ask(ws, message))
        if not self._workspace_exists(workspace_id):
            return OperationResult.failure(ErrorCode.NOT_FOUND, f"workspace not found: {workspace_id}")
        if not message:
            return self._input("Snapshot message", "Message:",
                               lambda value: self._snapshot(workspace_id, value))
        return self._snapshot(workspace_id, message)

    def _snapshot_ask(self, workspace_id: str, message: str) -> Optional[OperationResult]:
        if message:
            return self._snapshot(workspace_id, message)
        return self._input("Snapshot message", "Message:",
                           lambda value: self._snapshot(workspace_id, value))

    def _snapshot(self, workspace_id: str, message: str) -> Optional[OperationResult]:
        try:
            layout = self._validate_layout()
            result = workspace_service.snapshot(
                layout, self.state.workspaces, self.state.save, workspace_id, message
            )
        except CommandError as exc:
            return exc.as_result()
        return OperationResult.success(
            f"successfully created {result['id']}",
            details=[f"workspace {workspace_id}", f"message {result.get('message','')}"],
        )

    def workspace_diff(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        layout = self._validate_layout()
        workspace_id = str(parsed.get("workspace_id") or "")
        a = str(parsed.get("snapshot_a") or "")
        b = str(parsed.get("snapshot_b") or "")
        if not workspace_id:
            return self._choose_workspace(
                "Compare which workspace?",
                lambda ws: self._diff_select_first(ws, a, b),
            )
        return self._diff_select_first(workspace_id, a, b)

    def _diff_select_first(self, workspace_id: str, a: str, b: str) -> Optional[OperationResult]:
        if not self._workspace_exists(workspace_id):
            return OperationResult.failure(ErrorCode.NOT_FOUND, f"workspace not found: {workspace_id}")
        record = self.state.workspaces.get(workspace_id, {})
        snapshots = record.get("snapshots", [])
        if not snapshots:
            return OperationResult.failure(
                ErrorCode.PRECONDITION, "workspace has no snapshots",
                remediation=[f"snapshot {workspace_id} \"<message>\""],
            )
        if len(snapshots) < 2 and not (a and b):
            return OperationResult.failure(
                ErrorCode.PRECONDITION,
                "at least two snapshots are required for a two-version diff",
                remediation=[f"snapshot {workspace_id} \"<message>\""],
            )
        if a and b:
            return self._diff(workspace_id, a, b)
        if a:
            # one id -> compare against current content
            return self._diff(workspace_id, a, "")
        options = [(s.get("id", ""), s.get("message", ""), s.get("id", "")) for s in snapshots]

        def first(value: Any) -> Optional[OperationResult]:
            return self._diff_select_second(workspace_id, str(value), b)

        return self._choose("Select first version", options, first)

    def _diff_select_second(self, workspace_id: str, a: str, b: str) -> Optional[OperationResult]:
        if b:
            return self._diff(workspace_id, a, b)
        record = self.state.workspaces.get(workspace_id, {})
        options = [(s.get("id", ""), s.get("message", ""), s.get("id", ""))
                   for s in record.get("snapshots", []) if s.get("id") != a]

        def second(value: Any) -> Optional[OperationResult]:
            return self._diff(workspace_id, a, str(value))

        return self._choose("Select second version", options, second)

    def _diff(self, workspace_id: str, a: str, b: str) -> Optional[OperationResult]:
        try:
            layout = self._validate_layout()
            result = workspace_service.diff(layout, self.state.workspaces, workspace_id, a, b)
        except CommandError as exc:
            return exc.as_result()
        files = result.get("files", [])
        if files:
            details = format_table(
                ["status", "path", "added", "deleted"],
                [[row["status"], row["path"], f"+{row.get('added_lines', 0)}",
                  f"-{row.get('deleted_lines', 0)}"] for row in files],
            )
        else:
            details = ["(no differences)"]
        details.append(f"base    {result.get('base','') or '(current)'}")
        details.append(f"target  {result.get('target','') or '(current)'}")
        return OperationResult.info("", details=details)

    def workspace_revert(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        layout = self._validate_layout()
        workspace_id = str(parsed.get("workspace_id") or "")
        snapshot_id = str(parsed.get("snapshot_id") or "")
        if not workspace_id:
            return self._choose_workspace(
                "Revert which workspace?",
                lambda ws: self._revert_select(ws, snapshot_id),
            )
        return self._revert_select(workspace_id, snapshot_id)

    def _revert_select(self, workspace_id: str, snapshot_id: str) -> Optional[OperationResult]:
        if not self._workspace_exists(workspace_id):
            return OperationResult.failure(ErrorCode.NOT_FOUND, f"workspace not found: {workspace_id}")
        record = self.state.workspaces.get(workspace_id, {})
        snapshots = record.get("snapshots", [])
        if not snapshots:
            return OperationResult.failure(ErrorCode.PRECONDITION, "workspace has no snapshots")
        if not snapshot_id:
            options = [(s.get("id", ""), s.get("message", ""), s.get("id", "")) for s in snapshots]

            def selected(value: Any) -> Optional[OperationResult]:
                return self._revert_confirm(workspace_id, str(value))

            return self._choose("Select snapshot to restore", options, selected)
        return self._revert_confirm(workspace_id, snapshot_id)

    def _revert_confirm(self, workspace_id: str, snapshot_id: str) -> Optional[OperationResult]:
        try:
            layout = self._validate_layout()
            impact = workspace_service.impact_revert(layout, self.state.workspaces, workspace_id, snapshot_id)
        except CommandError as exc:
            return exc.as_result()
        lines = [
            f"workspace       {impact.get('path','')}",
            f"target          {snapshot_id} · {impact.get('message','')}",
            f"unsaved changes {impact.get('dirty_files',0)} file(s) will be deleted",
            f"later snapshots {', '.join(impact.get('later_snapshots', [])) or '(none)'} will be deleted",
        ]

        def confirmed() -> Optional[OperationResult]:
            try:
                result = workspace_service.revert(
                    layout, self.state.workspaces, self.state.save, workspace_id, snapshot_id
                )
            except CommandError as exc:
                return exc.as_result()
            return OperationResult.success(
                f"reverted {workspace_id} to {snapshot_id}",
                details=[f"deleted snapshots: {', '.join(result.get('removed_snapshots', [])) or '(none)'}"],
            )

        return self._confirm(f"Revert {workspace_id}?", lines, "Revert workspace", confirmed)

    def workspace_delete(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        layout = self._validate_layout()
        workspace_id = str(parsed.get("workspace_id") or "")
        if not workspace_id:
            return self._choose_workspace(
                "Delete which workspace?",
                lambda ws: self._workspace_delete_confirm(ws),
            )
        return self._workspace_delete_confirm(workspace_id)

    def _workspace_delete_confirm(self, workspace_id: str) -> Optional[OperationResult]:
        if not self._workspace_exists(workspace_id):
            return OperationResult.failure(ErrorCode.NOT_FOUND, f"workspace not found: {workspace_id}")
        record = self.state.workspaces.get(workspace_id, {})
        bound = [sid for sid, sess in self.state.sessions.items()
                 if sess.get("workspace") == workspace_id]
        lines = [
            f"path            {record.get('path','')}",
            f"sessions        {', '.join(bound) if bound else '(none)'} will be deleted",
            "files           the workspace directory and its files are KEPT",
        ]

        def confirmed() -> Optional[OperationResult]:
            try:
                result = workspace_service.delete_workspace(
                    self._validate_layout(),
                    self.state.workspaces, self.state.sessions, self.state.save, workspace_id,
                )
            except CommandError as exc:
                return exc.as_result()
            return OperationResult.success(
                f"deleted workspace record {workspace_id}",
                details=[f"sessions removed: {', '.join(result.get('sessions', [])) or '(none)'}",
                         "workspace files preserved"],
            )

        return self._confirm(f"Delete workspace {workspace_id}?", lines, "Delete record", confirmed)

    def _choose_workspace(self, title: str, on_select) -> Any:
        options = []
        layout = self._validate_layout()
        for ws_id, record in sorted(self.state.workspaces.items()):
            if belongs_to_project(record, layout):
                options.append((ws_id, record.get("path", ""), ws_id))
        if not options:
            return OperationResult.failure(ErrorCode.NOT_FOUND, "no workspaces",
                                           remediation=["workspace → new <path>"])
        return self._choose(title, options, lambda value: on_select(str(value)))

    def _workspace_exists(self, workspace_id: str) -> bool:
        record = self.state.workspaces.get(workspace_id)
        return bool(record and belongs_to_project(record, self._validate_layout()))

    # ==================================================================
    # Session
    # ==================================================================
    def session_list(self, parsed: ParsedCommand) -> OperationResult:
        rows = session_service.list_sessions(self.state.sessions, self._validate_layout())
        if not rows:
            return OperationResult.info("(none)")
        return OperationResult.info("", details=format_table(
            ["id", "name", "workspace", "modified", "last input"],
            [[row["id"], row["name"], row.get("workspace", "") or "-",
              row.get("modified", "") or "-", row.get("last_input", "") or "-"] for row in rows],
        ))

    def session_new(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        layout = self._validate_layout()
        if not any(belongs_to_project(record, layout) for record in self.state.workspaces.values()):
            return OperationResult.failure(
                ErrorCode.PRECONDITION,
                "no workspaces available",
                remediation=["workspace → new"],
            )
        name = str(parsed.get("name") or "")
        workspace_id = str(parsed.get("workspace") or "")
        if not name:
            return self._input("New session", "Name:",
                               lambda value: self._session_ask_workspace(value, workspace_id))
        if not workspace_id:
            return self._session_ask_workspace(name, "")
        return self._create_session(name, workspace_id)

    def _session_ask_workspace(self, name: str, workspace_id: str) -> Optional[OperationResult]:
        if workspace_id:
            return self._create_session(name, workspace_id)
        options = []
        layout = self._validate_layout()
        for ws_id, record in sorted(self.state.workspaces.items(), reverse=True):
            if belongs_to_project(record, layout):
                options.append((ws_id, record.get("path", ""), ws_id))
        if not options:
            return OperationResult.failure(ErrorCode.PRECONDITION, "no workspaces available")

        def selected(value: Any) -> Optional[OperationResult]:
            return self._create_session(name, str(value))

        return self._choose("Select workspace", options, selected)

    def _create_session(self, name: str, workspace_id: str) -> Optional[OperationResult]:
        try:
            layout = self._validate_layout()
            result = session_service.create_session(
                layout, self.state.sessions, self.state.workspaces, self.state.save,
                name.strip(), workspace_id,
            )
        except CommandError as exc:
            return exc.as_result()
        return OperationResult.success(
            f"created session {result['id']}",
            details=[f"name      {result['name']}", f"workspace {result['workspace']}"],
        )

    def session_delete(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        session_id = str(parsed.get("session_id") or "")
        if not session_id:
            options = [(sid, rec.get("name", ""), sid)
                       for sid, rec in sorted(self.state.sessions.items())]
            if not options:
                return OperationResult.failure(ErrorCode.NOT_FOUND, "no sessions")
            return self._choose("Delete which session?", options,
                                lambda value: self._session_delete_confirm(str(value)))
        return self._session_delete_confirm(session_id)

    def _session_delete_confirm(self, session_id: str) -> Optional[OperationResult]:
        record = self.state.sessions.get(session_id)
        if not record or not belongs_to_project(record, self._validate_layout()):
            return OperationResult.failure(ErrorCode.NOT_FOUND, f"session not found: {session_id}")
        running = self.state.current_session if self.app._in_run_scope() else ""
        lines = [
            f"name            {record.get('name','')}",
            f"workspace       {record.get('workspace','')}",
            "scope           deletes only the session record; workspace and files are kept",
        ]

        def confirmed() -> Optional[OperationResult]:
            try:
                result = session_service.delete_session(
                    self.state.sessions, self.state.save, session_id,
                    running_session=running, layout=self._validate_layout(),
                )
            except CommandError as exc:
                return exc.as_result()
            return OperationResult.success(f"deleted session {session_id}")

        return self._confirm(f"Delete session {session_id}?", lines, "Delete session", confirmed)

    # ==================================================================
    # IDE
    # ==================================================================
    def ide(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        target = str(parsed.get("file") or "")
        if not target:
            self._ensure_page_scope(SCOPE_IDE)
            return OperationResult.info("")
        return self._ide_open(target)

    def _ide_open(self, target: str) -> OperationResult:
        try:
            layout = self._validate_layout()
            result = ide_service.resolve_file(layout, target)
        except CommandError as exc:
            return exc.as_result()
        if result.get("multiple"):
            paths = result["multiple"]

            def selected(value: Any) -> Optional[OperationResult]:
                return self._launch_ide(str(value))

            return self._choose("Multiple files match", [(p, "", p) for p in paths], selected)
        return self._launch_ide(result.get("absolute") or result["path"])

    def _launch_ide(self, path: str) -> Optional[OperationResult]:
        try:
            layout = self._validate_layout()
            resolved = ide_service.resolve(layout, self.state.ide_preferences, layout.root)
            if not resolved.get("command"):
                absolute = str((layout.root / path).resolve())
                return OperationResult.warning(
                    "no usable IDE was found",
                    details=[f"file {absolute}", "open this path manually or configure one with `ide config`"],
                )
            launch = ide_service.open_file(resolved.get("command", ""), path)
        except CommandError as exc:
            return exc.as_result()
        return OperationResult.success(
            f"opened {path}",
            details=[f"command {launch.get('command','')}", f"source {resolved.get('source','')}"],
        )

    def ide_status(self, parsed: ParsedCommand) -> OperationResult:
        try:
            layout = self._validate_layout()
            status = ide_service.status(layout, self.state.ide_preferences, layout.root)
        except CommandError as exc:
            return exc.as_result()
        return OperationResult.info("", details=[
            f"current     {status.get('current') or '(none)'}",
            f"source      {status.get('source','')}",
            f"connection  {status.get('connection','not_connected')}",
            "available   " + ", ".join(
                f"{item['name']}{'✓' if item['available'] else '✗'}"
                for item in status.get("candidates", [])
            ),
        ])

    def ide_config(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        try:
            layout = self._validate_layout()
            status = ide_service.status(layout, self.state.ide_preferences, layout.root)
        except CommandError as exc:
            return exc.as_result()
        options = [
            (item["name"], "installed" if item["available"] else "not found", item["name"])
            for item in status.get("candidates", [])
        ]
        if not options:
            return OperationResult.failure(ErrorCode.NOT_FOUND, "no supported IDE found")

        def selected(value: Any) -> Optional[OperationResult]:
            ide_service.set_preference(self.state.ide_preferences, self.scope_project_path(), str(value))
            self.state.save()
            return OperationResult.success(f"selected IDE {value} for this project")

        return self._choose("Select IDE", options, selected)

    def scope_project_path(self) -> str:
        return str(self.layout().root)
