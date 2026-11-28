"""Canonical command layer for chapters 4.1-4.5.

This module owns everything outside a Run: scope navigation, parsing, help,
completion, panels and the resource/project commands.  The legacy ``Handler``
is still used for the Run layer (chapter 4.6), which is deliberately out of
scope here.
"""

from __future__ import annotations

import os
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional

from ..core.layout import ProjectLayout, ResourceRecord
from ..core import validate_cache
from ..core.paths import display_path, find_named_files, is_relative_to, resolve
from ..core.result import CommandError, ErrorCode, OperationResult
from ..core.spec import (
    CommandRegistry, CommandSpec, ParsedCommand, Token, parse, prompt_for,
    tokenize, SCOPE_ABILITY, SCOPE_CONFIG, SCOPE_IDE, SCOPE_KNOWLEDGE, SCOPE_MCP,
    SCOPE_NODE, SCOPE_POLICY, SCOPE_PROJECT, SCOPE_INSTRUCTIONS, SCOPE_RUN, SCOPE_SESSION,
    SCOPE_SKILL, SCOPE_TEST, SCOPE_TOOL, SCOPE_WORKSPACE, RESOURCE_SCOPES,
)
from ..core.text import format_table, is_dot_key, is_resource_id
from ..core.validation import ValidationReport, validate_project, validate_scope, validate_target
from ..core.yamlio import dump_yaml, load_yaml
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


VALIDATE_TARGETS = (
    "config", "policy", "instructions", "knowledge", "skill", "tool", "ability", "test",
    "ability.<ability>.node.<node>",
)


def _is_known_target(target: str) -> bool:
    base = target.split(".", 1)[0]
    return base in VALIDATE_TARGETS


def _entry_node(record: Any) -> str:
    """The Node that ``ability.yaml`` marks as the entry point.

    The Ability declares it as an ``entry`` field; a Node's own ``node.yaml``
    may also carry ``entry: true``.  Everything else is not an entry Node.
    """
    data = getattr(record, "data", {}) or {}
    entry = data.get("entry")
    if isinstance(entry, str) and entry.strip():
        return entry.strip()
    return ""


def _declared_nodes(record: Any) -> set[str]:
    """Node names declared in ``ability.yaml`` (list of names or of mappings)."""
    values = getattr(record, "data", {}).get("nodes") or []
    out: set[str] = set()
    if not isinstance(values, list):
        return out
    for item in values:
        if isinstance(item, str):
            out.add(item)
        elif isinstance(item, dict):
            name = item.get("id") or item.get("name")
            if name:
                out.add(str(name))
    return out


def _plain(value: Any) -> str:
    """Render a scalar for list/get output without Python's ``repr`` quoting."""
    if value is None:
        return "-"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (list, tuple)):
        return ", ".join(_plain(item) for item in value) or "-"
    if isinstance(value, dict):
        return ", ".join(f"{key}: {_plain(item)}" for key, item in value.items()) or "-"
    return str(value)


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
class ListPage:
    """Interactive list page shared by every collection command.

    The page shows a search box, the filtered entries and a key hint.  It is
    independent from :class:`Panel` so a rename/delete confirmation can open on
    top of it and return to the filtered list afterwards.
    """

    kind: str
    ability_id: str = ""
    items: list[dict[str, Any]] = field(default_factory=list)
    index: int = 0
    query: str = ""
    # Full-screen page state: list -> detail / rename / confirm.
    mode: str = "list"
    selected: Optional[dict[str, Any]] = None
    detail_lines: list[str] = field(default_factory=list)
    rename_buffer: str = ""
    rename_error: str = ""
    confirm_lines: list[str] = field(default_factory=list)
    confirm_index: int = 0
    confirm_action: Optional[Callable[[], Optional[OperationResult]]] = None
    notice: str = ""
    on_preview: Optional[Callable[[dict[str, Any]], Optional[OperationResult]]] = None
    on_rename: Optional[Callable[[dict[str, Any]], Optional[OperationResult]]] = None
    on_delete: Optional[Callable[[dict[str, Any]], Optional[OperationResult]]] = None
    refresh: Optional[Callable[[], None]] = None

    @property
    def filtered(self) -> list[dict[str, Any]]:
        query = self.query.strip().lower()
        if not query:
            return list(self.items)
        from ..core.text import fuzzy_score

        scored: list[tuple[int, dict[str, Any]]] = []
        for item in self.items:
            name = str(item.get("name") or item.get("value") or "")
            score = fuzzy_score(query, name)
            if score is not None:
                scored.append((score, item))
        scored.sort(key=lambda pair: (-pair[0], str(pair[1].get("name") or "")))
        return [item for _, item in scored]

    @property
    def current(self) -> Optional[dict[str, Any]]:
        items = self.filtered
        if not items:
            return None
        self.index = max(0, min(self.index, len(items) - 1))
        return items[self.index]


@dataclass
class Panel:
    title: str
    stage: str
    kind: str = "select"              # select | input | confirm
    options: list[tuple[str, str, Any]] = field(default_factory=list)
    index: int = 0
    prompt: str = ""
    masked: bool = False
    required: bool = False
    buffer: str = ""
    cursor: int = 0
    error: str = ""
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
        self.list_page: Optional[ListPage] = None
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
            # Names are the user-facing identifier; ``ws_`` codes stay internal.
            for ws_key, record in sorted(self.state.workspaces.items()):
                values.append((record.get("name") or ws_key, record.get("path", "")))
        elif name == "session":
            for sess_key, record in sorted(self.state.sessions.items()):
                if belongs_to_project(record, layout):
                    values.append((record.get("name") or sess_key,
                                   record.get("last_input", "")))
        elif name == "snapshot":
            workspace_value = tokens[1].value if len(tokens) > 1 else ""
            record = {}
            try:
                key = workspace_service.resolve_key(self.state.workspaces, workspace_value)
                record = self.state.workspaces.get(key, {})
            except CommandError:
                record = {}
            for snap in record.get("snapshots", []):
                values.append((snap.get("id", ""), snap.get("note", snap.get("message", ""))))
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
        elif name == "ide_target":
            values = ide_service.resource_targets(layout)
        elif name == "project_path":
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
                "config", "policy", "instructions", "knowledge", "skill", "tool", "ability", "test",
            )]
            for ability_id in layout.ability_ids():
                for node_id in layout.node_ids(ability_id):
                    values.append((f"ability.{ability_id}.node.{node_id}", ""))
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
        # The panel renders its own title; don't echo it into the transcript.
        return OperationResult.info("")

    def close_panel(self) -> None:
        self.panel = None

    # ---- list page ----------------------------------------------------
    LIST_CTRL_V = "\x16"
    LIST_CTRL_R = "\x12"
    LIST_CTRL_D = "\x04"

    def _open_list_page(self, kind: str, items: list[dict[str, Any]]) -> OperationResult:
        self.panel = None
        self.list_page = ListPage(
            kind=kind,
            ability_id=self.scope.ability_id if kind == SCOPE_NODE else "",
            items=items,
            on_preview=lambda item: self._page_open_detail(item),
            on_rename=lambda item: self._page_open_rename(item),
            on_delete=lambda item: self._page_open_delete(item),
            refresh=lambda: self._reload_list_page(kind),
        )
        return OperationResult.info("")

    def _reload_list_page(self, kind: str) -> None:
        if self.list_page is None:
            return
        try:
            self.list_page.items = self._list_items(
                kind,
                ability_id=self.list_page.ability_id,
            )
        except CommandError:
            pass
        self.list_page.index = min(self.list_page.index, max(0, len(self.list_page.filtered) - 1))

    @staticmethod
    def _relative_time(value: str) -> str:
        if not value:
            return "-"
        import time as _time
        try:
            stamp = _time.mktime(_time.strptime(value, "%Y-%m-%d %H:%M"))
        except (ValueError, OverflowError):
            return value
        delta = max(0, int(_time.time() - stamp))
        if delta < 60:
            return "just now"
        if delta < 3600:
            return f"{delta // 60} min ago"
        if delta < 86400:
            return f"{delta // 3600} hours ago"
        return f"{delta // 86400} days ago"

    def _list_items(self, kind: str, *, ability_id: str = "") -> list[dict[str, Any]]:
        layout = self._validate_layout()
        if kind == SCOPE_WORKSPACE:
            rows = workspace_service.list_workspaces(
                layout, self.state.workspaces, self.state.sessions)
            return [{
                "name": row.get("name") or row["id"],
                "value": row["id"],
                "subtitle": " · ".join([
                    self._relative_time(row.get("modified") or ""),
                    self._count(int(row.get("file_count") or 0), "file"),
                    self._human_size(int(row.get("size_bytes") or 0)),
                ]),
            } for row in rows]
        if kind == SCOPE_SESSION:
            rows = session_service.list_sessions(self.state.sessions, layout)
            return [{
                "name": row.get("name") or row["id"],
                "value": row["id"],
                "subtitle": " · ".join([
                    self._relative_time(row.get("modified") or ""),
                    self._workspace_label(row.get("workspace")),
                ]),
            } for row in rows]
        if kind == SCOPE_ABILITY:
            return [{
                "name": record.id,
                "value": record.id,
                "subtitle": " · ".join([
                    record.description or "no description",
                    self._node_summary(layout.node_ids(record.id)),
                ]),
            } for record in ability_service.list_abilities(layout)]
        if kind == SCOPE_NODE:
            ability_id = ability_id or self.scope.ability_id
            entry_node = _entry_node(layout.load_ability(ability_id))
            items = []
            for record in ability_service.list_nodes(layout, ability_id):
                flags = ["entry" if (record.id == entry_node or record.data.get("entry") is True) else "normal"]
                if str(record.data.get("requirements") or "").strip():
                    flags.append("requirements")
                if str(record.data.get("dod") or "").strip():
                    flags.append("dod")
                items.append({
                    "name": record.id,
                    "value": record.id,
                    "subtitle": " · ".join(flags),
                })
            return items
        if kind == SCOPE_SKILL:
            items = []
            for row in skill_service.list_skills(layout):
                counts = row.get("counts", {})
                total = sum(int(value) for value in counts.values())
                items.append({
                    "name": row["name"],
                    "value": row["name"],
                    "subtitle": f"{self._count(total, 'file')} · {row['path']}",
                })
            return items
        if kind == SCOPE_TOOL:
            return [{
                "name": row["name"],
                "value": row["name"],
                "subtitle": f"{row.get('entry', '')}",
            } for row in tool_service.list_tools(layout).get("local", [])]
        if kind == SCOPE_MCP:
            return [{
                "name": row["name"],
                "value": row["name"],
                "subtitle": f"{row.get('type') or '-'} · "
                            f"{self._count(int(row.get('discovered') or 0), 'tool')}",
            } for row in mcp_service.list_servers(layout)]
        if kind == SCOPE_KNOWLEDGE:
            return [{
                "name": row["name"],
                "value": row["name"],
                "subtitle": f"{self._count(int(row.get('file_count') or 0), 'file')} · "
                            f"{row.get('format')}",
            } for row in knowledge_service.list_knowledge(layout)]
        if kind == SCOPE_TEST:
            items = []
            for row in testrunner.list_cases(layout):
                runs = testrunner.history(layout, row["id"])
                items.append({
                    "name": row["id"],
                    "value": row["id"],
                    "subtitle": f"{self._count(len(runs), 'run')} · {row['path']}",
                })
            return items
        return []

    def list_page_lines(self, width: int, height: int = 24) -> list[str]:
        """Public hook used by the full-screen frame renderer."""
        return self._list_page_lines(width, height)

    def _list_page_lines(self, width: int, height: int = 24) -> list[str]:
        page = self.list_page
        if page is None:
            return []
        inner = max(20, min(width - 6, 74))
        if page.mode == "detail":
            rows = [f"{Color.cyan()}{Style.BOLD}{page.selected.get('name', '') if page.selected else ''}{Style.RESET}", ""]
            rows.extend(page.detail_lines or ["(no details)"])
            rows.extend(["", f"{Style.DIM}Ctrl+R rename · Ctrl+D delete · Esc back{Style.RESET}"])
            return [f"  {line}" for line in rows]
        if page.mode == "rename":
            name = page.selected.get("name", "") if page.selected else ""
            rows = [f"{Color.cyan()}{Style.BOLD}Rename {name}{Style.RESET}", "",
                    f"  New name: {page.rename_buffer}{self.CURSOR_BLOCK}"]
            if page.rename_error:
                rows.append(f"  {Color.red()}{page.rename_error}{Style.RESET}")
            rows.extend(["", f"{Style.DIM}Enter confirm · Esc cancel{Style.RESET}"])
            return [f"  {line}" for line in rows]
        if page.mode == "confirm":
            rows = list(page.confirm_lines) + [""]
            for position, label in enumerate(("Cancel", "Delete")):
                marker = "●" if position == page.confirm_index else "○"
                color = Color.green() if position == page.confirm_index else ""
                rows.append(f"{color}{marker} {label}{Style.RESET}")
            rows.extend(["", "↑↓ select · Enter confirm · Esc cancel"])
            return [f"  {line}" for line in rows]
        # ---- list mode -------------------------------------------------
        query = page.query or "Search…"
        top = f"{Color.gray()}╭{'─' * inner}╮{Style.RESET}"
        search = f"{Color.gray()}│{Style.RESET} {self._fit_width('⌕ ' + query, inner - 2)}"
        pad = " " * max(0, inner - visible_width('⌕ ' + query) - 1)
        rows = [top, f"{search}{pad}{Color.gray()}│{Style.RESET}",
                f"{Color.gray()}╰{'─' * inner}╯{Style.RESET}", ""]
        if page.notice:
            rows.append(f"  {Style.DIM}{self._fit_width(page.notice, inner)}{Style.RESET}")
            rows.append("")
        items = page.filtered
        if not items:
            rows.append(f"{Style.DIM}  (none){Style.RESET}")
        else:
            footer_height = 3 + (2 if page.notice else 0)
            visible = max(1, (max(6, height) - footer_height - 4) // 3)
            start = max(0, min(page.index - visible // 2, max(0, len(items) - visible)))
            for position in range(start, min(len(items), start + visible)):
                item = items[position]
                marker = "❯" if position == page.index else " "
                color = Color.green() if position == page.index else ""
                reset = Style.RESET if position == page.index else ""
                rows.append(f"{color}{marker} {self._fit_width(item.get('name', ''), inner)}{reset}")
                rows.append(f"{Style.DIM}  {self._fit_width(item.get('subtitle', ''), inner)}{Style.RESET}")
                rows.append("")
        rows.append(f"{Style.DIM}↑↓ select · Enter details · Type to search · Esc close{Style.RESET}")
        return [f"  {line}" for line in rows]

    def _list_page_key(self, key: str) -> Optional[OperationResult]:
        from ..input import line_editor as le

        page = self.list_page
        if page is None:
            return None

        if page.mode == "detail":
            if key == le.KEY_ESC:
                page.mode = "list"
                page.detail_lines = []
            elif key == self.LIST_CTRL_R and page.selected is not None:
                self._page_open_rename(page.selected)
            elif key == self.LIST_CTRL_D and page.selected is not None:
                self._page_open_delete(page.selected)
            return None

        if page.mode == "rename":
            if key == le.KEY_ESC:
                page.mode = "list"
                page.rename_error = ""
                return None
            if key in (le.KEY_BACKSPACE, "\x7f", "\b"):
                page.rename_buffer = page.rename_buffer[:-1]
                page.rename_error = ""
                return None
            if key in (le.KEY_ENTER, "\n"):
                self._page_submit_rename()
                return None
            if isinstance(key, str) and len(key) == 1 and key.isprintable():
                page.rename_buffer += key
                page.rename_error = ""
            return None

        if page.mode == "confirm":
            if key == le.KEY_ESC:
                page.mode = "list"
                return None
            if key in (le.KEY_UP, le.KEY_DOWN, "k", "j", le.KEY_LEFT, le.KEY_RIGHT):
                page.confirm_index = 1 - max(0, min(1, page.confirm_index))
                return None
            if key in (le.KEY_ENTER, "\n"):
                if page.confirm_index == 0:
                    page.mode = "list"
                else:
                    self._page_run_confirm()
            return None

        # ---- list mode -------------------------------------------------
        if key == le.KEY_ESC:
            self.list_page = None
            return None
        if key in (le.KEY_UP, "k"):
            page.index = max(0, page.index - 1)
            return None
        if key in (le.KEY_DOWN, "j"):
            page.index = min(max(0, len(page.filtered) - 1), page.index + 1)
            return None
        if key == le.KEY_ENTER:
            item = page.current
            if item is not None:
                self._page_open_detail(item)
            return None
        if key in (le.KEY_BACKSPACE, "\x7f", "\b"):
            # Backspace edits the search box. Mutations are available in details.
            page.query = page.query[:-1]
            page.index = 0
            return None
        if isinstance(key, str) and len(key) == 1 and key.isprintable():
            page.query += key
            page.index = 0
            return None
        return None

    # ---- full-screen page actions ------------------------------------
    def _page_open_detail(self, item: dict[str, Any]) -> None:
        page = self.list_page
        if page is None:
            return
        page.selected = item
        page.mode = "detail"
        result = self._preview_item(page.kind, item)
        if result is None:
            page.detail_lines = ["(no details)"]
        else:
            page.detail_lines = ([result.message] if result.message else []) + result.details

    def _page_open_rename(self, item: dict[str, Any]) -> None:
        page = self.list_page
        if page is None:
            return
        page.selected = item
        page.mode = "rename"
        page.rename_buffer = str(item.get("name") or "")
        page.rename_error = ""

    def _page_submit_rename(self) -> None:
        page = self.list_page
        if page is None or page.selected is None:
            return
        value = str(page.selected.get("value") or page.selected.get("name") or "")
        result = self._rename_resource(page.kind, value, page.rename_buffer.strip())
        if result is None or result.ok:
            page.notice = f"renamed to {result.data.get('name') if result else page.rename_buffer}"
            page.mode = "list"
            if page.refresh:
                page.refresh()
        else:
            page.rename_error = result.message

    def _page_open_delete(self, item: dict[str, Any]) -> None:
        page = self.list_page
        if page is None:
            return
        page.selected = item
        page.mode = "confirm"
        page.confirm_index = 0
        value = str(item.get("value") or item.get("name") or "")
        page.confirm_lines = self._delete_impact_lines(page.kind, value)
        page.confirm_action = lambda: self._perform_delete(page.kind, value)

    def _page_run_confirm(self) -> None:
        page = self.list_page
        if page is None or page.confirm_action is None:
            return
        result = page.confirm_action()
        page.mode = "list"
        if result is not None and result.ok:
            page.notice = result.message
        elif result is not None:
            page.notice = f"error: {result.message}"
        page.selected = None
        if page.refresh:
            page.refresh()

    def _delete_impact_lines(self, kind: str, value: str) -> list[str]:
        layout = self._validate_layout()
        if kind == SCOPE_WORKSPACE:
            key = self._workspace_key(value)
            record = self.state.workspaces.get(key) or {}
            name = record.get("name") or value
            bound = [sid for sid, sess in self.state.sessions.items()
                     if sess.get("workspace") == key]
            lines = [f"{name} · {self._abs_display(record.get('path'))}", "",
                     "Will delete", "  • Workspace record and snapshots"]
            for sid in bound:
                sess = self.state.sessions.get(sid) or {}
                lines.append(f"  • {sess.get('name') or sid}")
            lines.extend(["", "Will keep", "  • Files in the workspace directory shown above"])
            return lines
        if kind == SCOPE_SESSION:
            record = self.state.sessions.get(value) or {}
            return [str(record.get("name") or value),
                    f"workspace · {self._workspace_label(record.get('workspace'))}",
                    "", "Delete only the session record. Keep the workspace and its files."]
        if kind == SCOPE_ABILITY:
            return [value, f"path   abilities/{value}/",
                    f"nodes  {len(layout.node_ids(value))}",
                    "", "Will update", "  • trismind/config.yaml"]
        if kind == SCOPE_NODE:
            ability_id = self.scope.ability_id
            return [value, f"ability  {ability_id}",
                    f"path     abilities/{ability_id}/nodes/{value}/",
                    "", "Will update",
                    f"  • abilities/{ability_id}/ability.yaml"]
        if kind == SCOPE_KNOWLEDGE:
            row = next((item for item in knowledge_service.list_knowledge(layout)
                        if item["name"] == value), {})
            references = row.get("used_by") or []
            lines = [value,
                     f"source      {row.get('path') or '-'}",
                     f"config      knowledge/{value}/retrieval.yaml"]
            if references:
                lines.extend(["", "Will update"])
                lines.extend(f"  • {reference}" for reference in references)
            lines.extend(["", "Will keep",
                          f"  • {row.get('path') or 'sources[].path'}"])
            return lines
        path = {
            SCOPE_SKILL: f"skills/{value}/",
            SCOPE_TOOL: f"tools/local/{value}/",
            SCOPE_MCP: f"tools/mcp/{value}/",
            SCOPE_KNOWLEDGE: f"knowledge/{value}/",
            SCOPE_TEST: f"test/{value}.test.yaml",
        }.get(kind, value)
        return [f"path  {path}"]

    def _perform_delete(self, kind: str, value: str) -> Optional[OperationResult]:
        try:
            layout = self._validate_layout()
            if kind == SCOPE_WORKSPACE:
                key = self._workspace_key(value)
                record = self.state.workspaces.get(key) or {}
                workspace_service.delete_workspace(
                    layout, self.state.workspaces, self.state.sessions,
                    self.state.save, key)
                return OperationResult.success(f"deleted {record.get('name') or value}")
            if kind == SCOPE_SESSION:
                record = self.state.sessions.get(value) or {}
                running = self.state.current_session if self.app._in_run_scope() else ""
                session_service.delete_session(
                    self.state.sessions, self.state.save, value,
                    running_session=running, layout=layout)
                return OperationResult.success(f"deleted {record.get('name') or value}")
            if kind == SCOPE_ABILITY:
                result = ability_service.delete_ability(layout, value)
                if self.scope.kind == SCOPE_ABILITY and self.scope.object_id == value:
                    self._pop()
                return OperationResult.success(f"deleted ability {value}",
                                               details=result.get("details", []))
            if kind == SCOPE_NODE:
                ability_id = self.scope.ability_id
                result = ability_service.delete_node(layout, ability_id, value)
                if self.scope.kind == SCOPE_NODE and self.scope.object_id == value:
                    self._pop()
                return OperationResult.success(f"deleted node {value}",
                                               details=result.get("details", []))
            if kind == SCOPE_SKILL:
                result = skill_service.delete_skill(layout, value)
            elif kind == SCOPE_TOOL:
                result = tool_service.delete_tool(layout, value)
            elif kind == SCOPE_MCP:
                result = mcp_service.delete_server(layout, value)
            elif kind == SCOPE_KNOWLEDGE:
                result = knowledge_service.delete_knowledge(layout, value)
            elif kind == SCOPE_TEST:
                result = testrunner.delete_case(layout, value)
            else:
                return OperationResult.failure(ErrorCode.UNSUPPORTED, f"cannot delete {kind}")
            return OperationResult.success(f"deleted {value}",
                                           details=result.get("details", []))
        except CommandError as exc:
            return exc.as_result()

    def _preview_item(self, kind: str, item: dict[str, Any]) -> Optional[OperationResult]:
        name = str(item.get("value") or item.get("name") or "")
        layout = self._validate_layout()
        if kind == SCOPE_WORKSPACE:
            rows = workspace_service.list_workspaces(
                layout, self.state.workspaces, self.state.sessions)
            row = next((value for value in rows if value["id"] == name), None)
            if row is None:
                return OperationResult.failure(ErrorCode.NOT_FOUND, f"workspace not found: {name}")
            return OperationResult.info("", details=self._workspace_block(row))
        if kind == SCOPE_SESSION:
            rows = session_service.list_sessions(self.state.sessions, layout)
            row = next((value for value in rows if value["id"] == name), None)
            if row is None:
                return OperationResult.failure(ErrorCode.NOT_FOUND, f"session not found: {name}")
            return OperationResult.info("", details=[
                f"  workspace   {self._workspace_label(row.get('workspace'))}",
                f"  modified    {row.get('modified') or '-'}",
                f"  last        {row.get('last_input') or '-'}",
            ])
        if kind == SCOPE_ABILITY:
            record = layout.load_ability(name)
            node_ids = layout.node_ids(record.id)
            details = [f"  description  {record.description or '-'}"]
            if node_ids:
                details.append(f"  nodes        {len(node_ids)}")
                details.extend(f"    {node_id}" for node_id in node_ids)
            else:
                details.append("  nodes        none")
            details.append(f"  path         {display_path(record.path.parent, layout.root)}/")
            return OperationResult.info("", details=details)
        if kind == SCOPE_NODE:
            ability_id = self.scope.ability_id
            record = layout.load_node(ability_id, name)
            directory = record.path.parent
            entry = _entry_node(layout.load_ability(ability_id))
            return OperationResult.info("", details=[
                f"  entry         {'yes' if record.id == entry or record.data.get('entry') is True else 'no'}",
                f"  requirements  {'present' if str(record.data.get('requirements') or '').strip() else 'absent'}",
                f"  dod           {'present' if str(record.data.get('dod') or '').strip() else 'absent'}",
                f"  path          {display_path(directory, layout.root)}/",
            ])
        if kind == SCOPE_SKILL:
            row = next((r for r in skill_service.list_skills(layout) if r["name"] == name), None)
            if row is None:
                return OperationResult.failure(ErrorCode.NOT_FOUND, f"skill not found: {name}")
            counts = row.get("counts", {})
            return OperationResult.info("", details=[
                f"  scripts      {self._file_count(counts.get('scripts', 0))}",
                f"  templates    {self._file_count(counts.get('templates', 0))}",
                f"  references   {self._file_count(counts.get('references', 0))}",
                f"  assets       {self._file_count(counts.get('assets', 0))}",
                f"  path         {row['path']}/",
            ])
        if kind == SCOPE_TOOL:
            row = next((r for r in tool_service.list_tools(layout).get("local", [])
                        if r["name"] == name), None)
            if row is None:
                return OperationResult.failure(ErrorCode.NOT_FOUND, f"tool not found: {name}")
            return OperationResult.info("", details=[
                f"  entry         {row.get('entry', '')}",
                f"  function      {row.get('function', '')}",
                f"  timeout       {row.get('timeout') or '-'}",
                f"  max_retries   {row.get('max_retries') if row.get('max_retries') is not None else '-'}",
                f"  capabilities  {', '.join(row.get('capabilities') or []) or 'none'}",
            ])
        if kind == SCOPE_MCP:
            row = next((r for r in mcp_service.list_servers(layout)
                        if r["name"] == name), None)
            if row is None:
                return OperationResult.failure(ErrorCode.NOT_FOUND, f"MCP server not found: {name}")
            return OperationResult.info("", details=[
                f"  type      {row.get('type') or '-'}",
                f"  endpoint  {row.get('endpoint') or '-'}",
                f"  state     {row.get('state', '')}",
                f"  auth      {row.get('auth') or 'none'}",
                f"  tools     {self._count(int(row.get('discovered') or 0), 'tool')}",
                f"  enabled   {self._count(int(row.get('enabled') or 0), 'tool')}",
            ])
        if kind == SCOPE_KNOWLEDGE:
            row = next((r for r in knowledge_service.list_knowledge(layout)
                        if r["name"] == name), None)
            if row is None:
                return OperationResult.failure(ErrorCode.NOT_FOUND, f"Knowledge not found: {name}")
            return OperationResult.info("", details=[
                f"  files      {self._count(int(row.get('file_count') or 0), 'file')} · "
                f"{self._human_size(row.get('size_bytes') or 0)}",
                f"  format     {row['format']}",
                f"  mode       {row.get('mode') or '-'}",
                f"  top_k      {row.get('top_k') or '-'}",
                f"  modified   {row.get('modified') or '-'}",
                f"  path       {row.get('path', '')}",
                f"  config     {row.get('config', '')}",
            ])
        if kind == SCOPE_TEST:
            rows = testrunner.history(layout, name)
            details: list[str] = []
            if rows:
                details.append("  time                 result      duration")
                for row in rows:
                    details.append(
                        f"  {row.get('time') or '-':<20} {row.get('result') or '-':<11} "
                        f"{int(row.get('duration_ms') or 0) / 1000:.1f}s")
            else:
                details.append("no runs yet")
            return OperationResult.info("", details=details)
        return None

    def _rename_item(self, kind: str, item: dict[str, Any]) -> Optional[OperationResult]:
        value = str(item.get("value") or item.get("name") or "")

        def submit(raw: str) -> Optional[OperationResult]:
            return self._rename_resource(kind, value, raw)

        return self._input(f"Rename {item.get('name') or value}", "New name:", submit,
                           required=True)

    def _rename_resource(self, kind: str, value: str, new_name: str) -> Optional[OperationResult]:
        try:
            layout = self._validate_layout()
            if kind == SCOPE_WORKSPACE:
                result = workspace_service.rename_workspace(
                    layout, self.state.workspaces, self.state.save, value, new_name.strip())
            elif kind == SCOPE_SESSION:
                result = session_service.rename_session(
                    self.state.sessions, self.state.save, value, new_name.strip())
            elif kind in (SCOPE_ABILITY, SCOPE_NODE, SCOPE_SKILL, SCOPE_TOOL,
                          SCOPE_MCP, SCOPE_KNOWLEDGE, SCOPE_TEST):
                result = self._rename_project_resource(kind, value, new_name.strip())
            else:
                return OperationResult.failure(ErrorCode.UNSUPPORTED, f"cannot rename {kind}")
        except CommandError as exc:
            return exc.as_result()
        if self.list_page is not None:
            # The old query may no longer match the new name.
            self.list_page.query = ""
            if self.list_page.refresh:
                self.list_page.refresh()
        return OperationResult.success(
            f"renamed to {result.get('name')}",
            details=[],
            data={"name": result.get("name") or new_name.strip()},
        )

    def _delete_item(self, kind: str, item: dict[str, Any]) -> Optional[OperationResult]:
        value = str(item.get("value") or item.get("name") or "")
        if kind == SCOPE_WORKSPACE:
            return self._workspace_delete_confirm(value)
        if kind == SCOPE_SESSION:
            return self._session_delete_confirm(value)
        return self._delete_project_resource(kind, value)

    def _rename_project_resource(self, kind: str, value: str,
                                 new_name: str) -> dict[str, Any]:
        layout = self._validate_layout()
        if kind == SCOPE_ABILITY:
            result = ability_service.rename_ability(layout, value, new_name)
        elif kind == SCOPE_NODE:
            ability_id = self.scope.ability_id
            result = ability_service.rename_node(layout, ability_id, value, new_name)
        elif kind == SCOPE_SKILL:
            result = skill_service.rename_skill(layout, value, new_name)
        elif kind == SCOPE_TOOL:
            result = tool_service.rename_tool(layout, value, new_name)
        elif kind == SCOPE_MCP:
            result = mcp_service.rename_server(layout, value, new_name)
        elif kind == SCOPE_KNOWLEDGE:
            result = knowledge_service.rename_knowledge(layout, value, new_name)
        elif kind == SCOPE_TEST:
            result = testrunner.rename_case(layout, value, new_name)
        else:
            raise CommandError(ErrorCode.UNSUPPORTED, f"cannot rename {kind}")
        # Keep an open scope pointing at the renamed object.
        if self.scope.kind == kind and self.scope.object_id == value:
            self._replace(Scope(kind, new_name,
                                self.scope.ability_id if kind == SCOPE_NODE else ""))
        return result

    def _delete_project_resource(self, kind: str, value: str) -> Optional[OperationResult]:
        layout = self._validate_layout()

        def after_delete(result: dict[str, Any]) -> OperationResult:
            if self.list_page is not None and self.list_page.refresh:
                self.list_page.refresh()
            return OperationResult.success(
                f"deleted {kind} {value}",
                details=result.get("details", []),
            )

        if kind == SCOPE_ABILITY:
            if value not in layout.ability_ids():
                return OperationResult.failure(ErrorCode.NOT_FOUND, f"Ability not found: {value}")
            nodes = layout.node_ids(value)
            lines = [f"path   abilities/{value}/", f"nodes  {len(nodes)}"]

            def confirmed_ability() -> Optional[OperationResult]:
                try:
                    result = ability_service.delete_ability(layout, value)
                except CommandError as exc:
                    return exc.as_result()
                if self.scope.kind == SCOPE_ABILITY and self.scope.object_id == value:
                    self._pop()
                return after_delete(result)

            return self._confirm(f"Delete ability {value}", lines, "Delete", confirmed_ability)

        if kind == SCOPE_NODE:
            ability_id = self.scope.ability_id
            if value not in layout.node_ids(ability_id):
                return OperationResult.failure(ErrorCode.NOT_FOUND, f"Node not found: {value}")
            lines = [f"ability  {ability_id}",
                     f"path     abilities/{ability_id}/nodes/{value}/"]

            def confirmed_node() -> Optional[OperationResult]:
                try:
                    result = ability_service.delete_node(layout, ability_id, value)
                except CommandError as exc:
                    return exc.as_result()
                if self.scope.kind == SCOPE_NODE and self.scope.object_id == value:
                    self._pop()
                return after_delete(result)

            return self._confirm(f"Delete node {value}", lines, "Delete", confirmed_node)

        services = {
            SCOPE_SKILL: (skill_service.delete_skill, layout.skill_names(),
                          f"skills/{value}/"),
            SCOPE_TOOL: (tool_service.delete_tool, layout.tool_names(),
                         f"tools/local/{value}/"),
            SCOPE_MCP: (mcp_service.delete_server, layout.mcp_names(),
                        f"tools/mcp/{value}/"),
            SCOPE_KNOWLEDGE: (knowledge_service.delete_knowledge,
                              layout.knowledge_names(), f"knowledge/{value}/"),
            SCOPE_TEST: (testrunner.delete_case, layout.test_case_ids(),
                         f"test/{value}.test.yaml"),
        }
        entry = services.get(kind)
        if entry is None:
            return OperationResult.failure(ErrorCode.UNSUPPORTED, f"cannot delete {kind}")
        delete_fn, names, path = entry
        if value not in names:
            return OperationResult.failure(ErrorCode.NOT_FOUND, f"{kind} not found: {value}")
        lines = [f"path  {path}"]

        def confirmed() -> Optional[OperationResult]:
            try:
                result = delete_fn(layout, value)
            except CommandError as exc:
                return exc.as_result()
            return after_delete(result)

        return self._confirm(f"Delete {kind} {value}", lines, "Delete", confirmed)

    @staticmethod
    def _fit(text: str, width: int) -> str:
        text = str(text)
        if width <= 0:
            return ""
        return text if len(text) <= width else text[: max(1, width - 1)] + "…"

    @staticmethod
    def _fit_width(text: str, width: int) -> str:
        """Truncate by *display* width so CJK text never breaks a box border."""
        text = str(text)
        if width <= 0:
            return ""
        if visible_width(text) <= width:
            return text
        out = ""
        for char in text:
            if visible_width(out + char) > width - 1:
                break
            out += char
        return out + "…"

    CURSOR_BLOCK = "\033[7m \033[0m"

    def _input_row(self, panel: Panel, inner: int) -> str:
        """The panel's own input line, with a visible block cursor at the caret."""
        text = "*" * len(panel.buffer) if panel.masked else panel.buffer
        budget = max(4, inner - 4)
        if visible_width(text) > budget:
            # Keep the end of the text visible, like a scrolling text field.
            while text and visible_width(text) > budget - 1:
                text = text[1:]
            text = "…" + text
            caret = len(text)
        else:
            caret = max(0, min(panel.cursor, len(text)))
        before, after = text[:caret], text[caret:]
        return f"  {Color.blue()}{Style.BOLD}▏{Style.RESET}{before}{self.CURSOR_BLOCK}{after}"

    def panel_lines(self, width: int) -> list[str]:
        panel = self.panel
        if panel is None:
            # The full-screen list page draws in the content area, not the
            # footer, so the footer stays empty while it is open.
            return []
        inner = max(12, min(width - 6, 74))
        rows: list[str] = []
        for line in panel.impact[:8]:
            rows.append(self._fit_width(line, inner))
        if panel.impact:
            rows.append("")
        if panel.kind == "confirm":
            labels = [option[0] for option in panel.options] or ["Cancel", "Delete"]
            cancel = labels[0]
            action = labels[1] if len(labels) > 1 else ""
            gap = max(2, inner - visible_width(cancel) - visible_width(action) - 2)
            selected = max(0, min(panel.index, 1))
            left = (f"{Color.green()}{Style.BOLD}{cancel}{Style.RESET}"
                    if selected == 0 else cancel)
            right = (f"{Color.green()}{Style.BOLD}{action}{Style.RESET}"
                     if selected == 1 else action)
            rows.append("  " + left + " " * gap + right)
            hint = "Enter confirm · Esc cancel"
        elif panel.kind == "select":
            total = len(panel.options)
            limit = 6
            index = max(0, min(panel.index, max(0, total - 1)))
            if total <= limit:
                start = 0
            else:
                start = max(0, min(index - limit // 2, total - limit))
            end = min(total, start + limit)
            if start > 0:
                rows.append(f"{Style.DIM}↑ {start} more…{Style.RESET}")
            for pos in range(start, end):
                label, description, _value = panel.options[pos]
                if label.startswith("+"):
                    # A plus-prefixed option is an "add new" action, not a
                    # selectable existing item; the doc renders it as `+ Name`.
                    marker = "+"
                    label = label[1:].lstrip()
                else:
                    marker = "●" if pos == index else "○"
                color = Color.green() if pos == index else Style.DIM
                label = self._fit_width(label, max(8, inner // 2))
                desc_budget = max(4, inner - visible_width(label) - 3)
                plain = f"{marker} {label}"
                if description:
                    plain += f"  {self._fit_width(description, desc_budget)}"
                rows.append(f"{color}{self._fit_width(plain, inner)}{Style.RESET}")
            if end < total:
                rows.append(f"{Style.DIM}↓ {total - end} more…{Style.RESET}")
            hint = "↑↓ select · Enter confirm · Esc cancel"
        else:
            rows.append(f"{Style.DIM}{self._fit_width(panel.prompt, inner)}{Style.RESET}")
            rows.append(self._input_row(panel, inner))
            if panel.error:
                rows.append(f"{Color.red()}{self._fit_width(panel.error, inner)}{Style.RESET}")
            hint = "Enter confirm · Esc cancel"
        rows.append(f"{Color.gray()}{'─' * inner}{Style.RESET}")
        hint_style = "" if panel.kind == "confirm" else Style.DIM
        rows.append(f"{hint_style}{self._fit_width(hint, inner)}{Style.RESET}")

        lead = "  "
        title = self._fit_width(panel.title, max(8, inner - 8))
        label = f" {Color.cyan()}{Style.BOLD}{title}{Style.RESET} " if title else ""
        prefix = f"{Color.gray()}┌─{Style.RESET}{label}"
        dashes = max(0, inner + 3 - visible_width(prefix))
        top = f"{prefix}{Color.gray()}{'─' * dashes}┐{Style.RESET}"
        bottom = f"{Color.gray()}└" + "─" * (inner + 2) + f"┘{Style.RESET}"
        out = [f"{lead}{top}"]
        for row in rows:
            pad = " " * max(0, inner - visible_width(row))
            out.append(f"{lead}{Color.gray()}│{Style.RESET} {row}{pad} {Color.gray()}│{Style.RESET}")
        out.append(f"{lead}{bottom}")
        return out

    def panel_key(self, key: str) -> Optional[OperationResult]:
        panel = self.panel
        if panel is None:
            if self.list_page is not None:
                return self._list_page_key(key)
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
            panel.cursor = len(panel.buffer)
            panel.error = ""
            return None
        if key in (le.KEY_ENTER, "\n"):
            value = panel.buffer
            if panel.required and not value.strip():
                panel.error = "This field is required."
                return None
            self.panel = None
            if panel.on_submit:
                return panel.on_submit(value)
            return None
        if isinstance(key, str) and len(key) == 1 and key.isprintable():
            panel.buffer += key
            panel.cursor = len(panel.buffer)
        return None

    def _input(self, title: str, prompt: str, on_submit: Callable[[str], Optional[OperationResult]],
               *, masked: bool = False, required: bool = False,
               data: Optional[dict[str, Any]] = None, initial: str = "",
               error: str = "") -> OperationResult:
        return self._open_panel(Panel(
            title=title, stage="input", kind="input", prompt=prompt,
            masked=masked, required=required, data=dict(data or {}), on_submit=on_submit,
            buffer=initial, cursor=len(initial), error=error,
        ))

    def _name_input(self, title: str, label: str, value: str,
                    create: Callable[[str], Optional[OperationResult]]) -> Optional[OperationResult]:
        if not value:
            return self._input(title, label, create, required=True)
        result = create(value)
        if result is not None and not result.ok and result.code in (
                ErrorCode.INVALID_INPUT, ErrorCode.INVALID_VALUE):
            return self._input(title, label, create, required=True,
                               initial=value, error=result.message)
        return result

    def _choose(self, title: str, options: list[tuple[str, str, Any]],
                on_submit: Callable[[Any], Optional[OperationResult]],
                *, impact: Optional[list[str]] = None,
                data: Optional[dict[str, Any]] = None) -> OperationResult:
        return self._open_panel(Panel(
            title=title, stage="select", kind="select", options=options,
            impact=list(impact or []), data=dict(data or {}), on_submit=on_submit,
        ))

    def _confirm(self, title: str, lines: list[str], confirm_label: str,
                 on_confirm: Callable[[], Optional[OperationResult]],
                 *, hint: str = "this cannot be undone") -> OperationResult:
        def submit(value: Any) -> Optional[OperationResult]:
            if value == "confirm":
                return on_confirm()
            return OperationResult.cancelled()

        return self._open_panel(Panel(
            title=title, stage="confirm", kind="confirm",
            options=[("Cancel", "leave everything unchanged", "cancel"),
                     (confirm_label, hint, "confirm")],
            impact=lines, on_submit=submit, on_cancel=lambda: OperationResult.cancelled(),
        ))

    # ------------------------------------------------------------------
    # Output helpers
    # ------------------------------------------------------------------
    def _emit_line(self, text: str) -> None:
        self.app.handler.msg(text)
        if sys.stdout.isatty():
            self.app._render_frame()

    def _emit_detail(self, detail: str, indent: str = "    ") -> None:
        stripped = detail.lstrip()
        if stripped.startswith("✓"):
            self._emit_line(f"{indent}{Color.green()}{detail}{Style.RESET}")
        elif stripped.startswith("×"):
            self._emit_line(f"{indent}{Color.red()}{detail}{Style.RESET}")
        else:
            self._emit_line(f"{indent}{detail}")

    def emit(self, result: Optional[OperationResult]) -> None:
        if result is None:
            return
        # Cancelling a panel is a normal outcome, not an error: print nothing.
        if not result.ok and result.code == ErrorCode.CANCELLED:
            return
        handler = self.app.handler
        if result.severity == "error" or not result.ok:
            suggested = []
            for item in result.remediation:
                suggested.append((item, ""))
            handler.error(result.message, "", suggested or None)
            for detail in result.details:
                self._emit_detail(detail, "  ")
            handler.msg("")
            return
        if result.severity == "success":
            if result.message:
                self._emit_line(result.message)
                for detail in result.details:
                    self._emit_detail(detail, "  ")
                self._emit_line("")
            else:
                for detail in result.details:
                    self._emit_detail(detail)
                if result.details:
                    self._emit_line("")
                return
        elif result.severity == "warning":
            handler.warn(result.message)
            for detail in result.details:
                handler.msg(f"  {Style.DIM}{detail}{Style.RESET}")
            handler.msg("")
        else:
            if result.message:
                handler.info(result.message)
            for detail in result.details:
                self._emit_detail(detail)
            if result.message or result.details:
                handler.msg("")
    @staticmethod
    def _report_result(report: ValidationReport, title: str = "",
                       layout: Optional[ProjectLayout] = None,
                       scope: str = "") -> OperationResult:
        lines: list[str] = []
        if title:
            lines.append(title)
        if report.ok:
            if layout is not None:
                lines.extend(CanonicalCommands._success_tree(layout, scope or report.scope))
        else:
            lines.extend(CanonicalCommands._issue_tree(report, layout))
        lines.append("")
        lines.extend(CanonicalCommands._summary_block(report))
        if report.ok:
            return OperationResult.success("", details=lines)
        return OperationResult.failure(
            ErrorCode.VALIDATION_FAILED, "validation error", details=lines,
        )

    @staticmethod
    def _summary_block(report: ValidationReport) -> list[str]:
        return [
            "summary",
            f"  checked      {report.checks}",
            f"  successful   {report.checks - report.error_count}",
            f"  error        {report.error_count}",
            f"  status       {'successful' if report.ok else 'error'}",
        ]

    FIX_HINTS = {
        "missing_file": "create the file at the expected path",
        "missing_field": "add the field and give it a value",
        "invalid_type": "use the type the field expects",
        "invalid_value": "pick one of the allowed values",
        "invalid_syntax": "fix the syntax at the reported line",
        "invalid_path": "point the path inside the project",
        "duplicate_name": "rename one of the two conflicting items",
        "unresolved_reference": "create the missing object, or remove the reference",
        "load_error": "fix the import or configuration error, then validate again",
    }

    @staticmethod
    def _issue_tree(report: ValidationReport,
                    layout: Optional[ProjectLayout] = None) -> list[str]:
        """Group issues by scope, then file, with a fixed locator block."""
        groups: dict[str, dict[str, list[ValidationIssue]]] = {}
        for issue in report.issues:
            path = issue.path
            if layout is not None:
                try:
                    path = display_path(Path(issue.path), layout.root)
                except (OSError, ValueError):
                    path = issue.path
            group = CanonicalCommands._issue_group(path)
            groups.setdefault(group, {}).setdefault(path, []).append(issue)
        lines: list[str] = []
        for group, files in groups.items():
            if lines:
                lines.append("")
            lines.append(group)
            for path, issues in files.items():
                for issue in issues:
                    lines.append(f"  × {issue.message or issue.code}")
                    lines.append(f"     error     {issue.code}")
                    lines.append(f"     note      {issue.message or '-'}")
                    if issue.code == "missing_file":
                        lines.append(f"     expected  {path}")
                    else:
                        lines.append(f"     file      {path}")
                    if issue.field:
                        lines.append(f"     field     {issue.field}")
                    if issue.line:
                        lines.append(f"     line      {issue.line}")
                    fix = CanonicalCommands.FIX_HINTS.get(issue.code)
                    if fix:
                        lines.append(f"     fix       {fix}")
        return lines

    @staticmethod
    def _issue_group(path: str) -> str:
        parts = Path(path).as_posix().split("/")
        if "abilities" in parts:
            index = parts.index("abilities")
            ability = parts[index + 1] if len(parts) > index + 1 else "?"
            if "nodes" in parts[index:]:
                node_index = parts.index("nodes", index)
                node = parts[node_index + 1] if len(parts) > node_index + 1 else "?"
                return f"ability · {ability} / node · {node}"
            return f"ability · {ability}"
        if parts and parts[0] == "skills":
            return f"skill · {parts[1]}" if len(parts) > 1 else "skill"
        if parts[:2] == ["tools", "local"]:
            return f"tool · {parts[2]}" if len(parts) > 2 else "tool"
        if parts[:2] == ["tools", "mcp"]:
            return f"mcp · {parts[2]}" if len(parts) > 2 else "mcp"
        if parts and parts[0] == "knowledge":
            return f"knowledge · {parts[1]}" if len(parts) > 1 else "knowledge"
        if parts and parts[0] == "test":
            return f"test · {parts[1].replace('.test.yaml', '')}" if len(parts) > 1 else "test"
        if parts and parts[0] == "trismind":
            return "project" if Path(path).name == "config.yaml" else "policy"
        if parts and parts[0] == "instructions":
            return "instructions"
        return "project"

    @staticmethod
    def _collection_tree(layout: ProjectLayout, scope: str) -> list[str]:
        """The success tree for a whole resource type."""
        if scope == "ability":
            out: list[str] = []
            for ability_id in layout.ability_ids():
                if out:
                    out.append("")
                out.append(f"ability · {ability_id}")
                out.append(f"  ✓ abilities/{ability_id}/ability.yaml")
                for node_id in layout.node_ids(ability_id):
                    out.append(f"  node · {node_id}")
                    out.append("    ✓ node.yaml")
            return out or ["(none)"]
        if scope == "skill":
            return CanonicalCommands._tree_entries(
                "skill", layout.skill_names(), lambda n: f"skills/{n}/SKILL.md")
        if scope == "tool":
            out = CanonicalCommands._tree_entries(
                "tool", layout.tool_names(), lambda n: f"tools/local/{n}/tool.py")
            mcp = CanonicalCommands._tree_entries(
                "mcp", layout.mcp_names(), lambda n: f"tools/mcp/{n}/config.yaml")
            if out and mcp:
                out.append("")
            return out + mcp or ["(none)"]
        if scope == "mcp":
            return CanonicalCommands._tree_entries(
                "mcp", layout.mcp_names(), lambda n: f"tools/mcp/{n}/config.yaml") or ["(none)"]
        if scope == "knowledge":
            return CanonicalCommands._tree_entries(
                "knowledge", layout.knowledge_names(), lambda n: f"knowledge/{n}/") or ["(none)"]
        if scope == "test":
            return CanonicalCommands._tree_entries(
                "test", layout.test_case_ids(), lambda n: f"test/{n}.test.yaml") or ["(none)"]
        return [f"✓ {scope}"]

    @staticmethod
    def _tree_entries(label: str, names: list[str], path_of) -> list[str]:
        out: list[str] = []
        for name in names:
            if out:
                out.append("")
            out.append(f"{label} · {name}")
            out.append(f"  ✓ {path_of(name)}")
        return out

    @staticmethod
    def _success_tree(layout: ProjectLayout, scope: str) -> list[str]:
        """A compact, grouped tree for a successful validation run."""
        def file_line(path: str) -> str:
            return f"  ✓ {path}"

        def ability_block(ability_id: str, *, include_nodes: bool = True,
                          only_node: str = "") -> list[str]:
            block = [f"ability · {ability_id}",
                     file_line(f"abilities/{ability_id}/ability.yaml")]
            names = [only_node] if only_node else layout.node_ids(ability_id)
            for node_id in names:
                block.append(f"  node · {node_id}")
                block.append("    ✓ node.yaml")
            return block

        if scope in ("project", ""):
            lines = ["project", file_line("trismind/config.yaml"),
                     file_line("trismind/policy.yaml"), file_line("instructions/system.md")]
            for ability_id in layout.ability_ids():
                lines.extend(ability_block(ability_id))
            groups = [
                ("skill", "skills", layout.skill_names(), "SKILL.md"),
                ("tool", "tools/local", layout.tool_names(), "tool.py"),
                ("mcp", "tools/mcp", layout.mcp_names(), "config.yaml"),
                ("knowledge", "knowledge", layout.knowledge_names(), ""),
                ("test", "test", layout.test_case_ids(), ""),
            ]
            for label, base, names, leaf in groups:
                for name in names:
                    lines.append(f"{label} · {name}")
                    if leaf:
                        lines.append(file_line(f"{base}/{name}/{leaf}"))
                    elif label == "test":
                        lines.append(file_line(f"test/{name}.test.yaml"))
                    else:
                        lines.append(file_line(f"{base}/{name}/"))
            return lines
        if scope in ("ability", "skill", "tool", "mcp", "knowledge", "test"):
            return CanonicalCommands._collection_tree(layout, scope)
        if scope.startswith("ability.") and ".node." in scope:
            _, ability_id, _, node_id = scope.split(".", 3)
            return ability_block(ability_id, only_node=node_id)
        if scope.startswith("ability."):
            ability_id = scope.split(".", 1)[1]
            return ability_block(ability_id)
        if scope.startswith("skill."):
            return [f"skill · {scope.split('.', 1)[1]}",
                    file_line(f"skills/{scope.split('.', 1)[1]}/SKILL.md")]
        if scope.startswith("tool."):
            name = scope.split(".", 1)[1]
            return [f"tool · {name}", file_line(f"tools/local/{name}/tool.py")]
        if scope.startswith("mcp."):
            name = scope.split(".", 1)[1]
            return [f"mcp · {name}", file_line(f"tools/mcp/{name}/config.yaml")]
        if scope.startswith("knowledge."):
            name = scope.split(".", 1)[1]
            return [f"knowledge · {name}", file_line(f"knowledge/{name}/")]
        if scope.startswith("test."):
            name = scope.split(".", 1)[1]
            return [f"test · {name}", file_line(f"test/{name}.test.yaml")]
        if scope == "policy":
            return ["project", file_line("trismind/policy.yaml")]
        if scope == "config":
            return ["config", file_line("trismind/config.yaml")]
        if scope == "instructions":
            return ["instructions", file_line("instructions/system.md")]
        return [f"✓ {scope}"]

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
        try:
            session = self.auth.wait(challenge)
        except CommandError as exc:
            return exc.as_result()
        self.state.logged_in = True
        self.state.account = session.account
        self.state.save()
        if challenge.opened:
            details = [f"opening   {challenge.url}", "waiting for browser..."]
        else:
            details = [f"open this link in a browser: {challenge.url}",
                       "waiting for browser..."]
        return OperationResult.success(
            f"successfully logged in as {session.account}", details=details,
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
        elif self._pop() is None:
            self.app.running = False
        return OperationResult.info("")

    # ==================================================================
    # Navigation
    # ==================================================================
    def _ensure_page_scope(self, kind: str) -> OperationResult:
        if self.scope.kind == kind:
            return OperationResult.info("")
        self._push(Scope(kind))
        return OperationResult.info("")

    def enter_ability(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        layout = self._validate_layout()
        abilities = layout.ability_ids()
        options = []
        for ability_id in abilities:
            record = layout.load_ability(ability_id)
            nodes = layout.node_ids(ability_id)
            suffix = f"{len(nodes)} node" if len(nodes) == 1 else f"{len(nodes)} nodes"
            options.append((ability_id, f"{record.description or '-'}  {suffix}", ability_id))
        options.append(("+ New Ability", "create a new Ability", "new"))

        def selected(value: Any) -> Optional[OperationResult]:
            if value == "new":
                return self._input("New Ability", "Ability name (lowercase letters, digits, underscores):", self._create_ability,
                                   required=True)
            self._push(Scope(SCOPE_ABILITY, str(value)))
            return OperationResult.info("")

        if not abilities:
            return self._choose(
                "Select ability",
                [("New Ability", "create the first Ability", "new")],
                selected,
            )
        return self._choose("Select ability", options, selected)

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
            f"created ability {record.id}",
            details=[f"path   {display_path(record.path.parent, layout.root)}/",
                     "file   ability.yaml"],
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

    def enter_instructions(self, parsed: ParsedCommand) -> OperationResult:
        self._ensure_page_scope(SCOPE_INSTRUCTIONS)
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
        return OperationResult.info("")

    # ==================================================================
    # Project commands
    # ==================================================================
    def validate(self, parsed: ParsedCommand) -> OperationResult:
        try:
            layout = self._validate_layout()
            target = str(parsed.get("target") or "")
            if target:
                # A target works at every prompt, including resource pages.
                # On a collection page a bare name means that resource.
                if (not _is_known_target(target) and "." not in target
                        and self.scope.kind in (SCOPE_SKILL, SCOPE_TOOL, SCOPE_KNOWLEDGE)):
                    target = f"{self.scope.kind}.{target}"
                if not _is_known_target(target):
                    return OperationResult.failure(
                        ErrorCode.INVALID_VALUE,
                        f"unknown validation target: {target}",
                        details=[f"available: {', '.join(VALIDATE_TARGETS)}"],
                    )
                report = validate_target(layout, target)
                return self._report_result(report, layout=layout, scope=report.scope)
            if self.scope.kind == SCOPE_PROJECT:
                return self._validate_project_cached(layout)
            report = validate_scope(
                layout, self.scope.kind, self.scope.object_id, self.scope.ability_id
            )
            return self._report_result(report, layout=layout, scope=report.scope)
        except CommandError as exc:
            return exc.as_result()

    def _validate_project_cached(self, layout: ProjectLayout) -> OperationResult:
        """Validate the whole project, reusing the last run when nothing changed."""
        current = validate_cache.fingerprint(layout)
        previous = validate_cache.load(layout)
        changed, reused = validate_cache.compare(previous, current)
        summary = (previous or {}).get("summary") if previous else None
        if reused and not changed and isinstance(summary, dict):
            ok = str(summary.get("status")) == "successful"
            lines: list[str] = ["no changes since last validate"]
            if ok:
                lines.append("")
                lines.extend(self._success_tree(layout, "project"))
            lines.append("")
            lines.extend(self._summary_block_values(summary))
            return OperationResult(
                ok=ok,
                severity="success" if ok else "error",
                message="" if ok else "validation error",
                details=lines,
            )
        header = [f"changed since last validate   {self._count(changed, 'file')}",
                  f"reused without re-checking   {self._count(reused, 'file')}",
                  ""]
        report = validate_project(layout)
        result = self._report_result(report, layout=layout, scope="project")
        if header:
            result.details[0:0] = header
        validate_cache.store(layout, current, {
            "checked": report.checks,
            "successful": report.checks - report.error_count,
            "error": report.error_count,
            "status": "successful" if report.ok else "error",
        })
        return result

    @staticmethod
    def _summary_block_values(summary: dict[str, Any]) -> list[str]:
        return [
            "summary",
            f"  checked      {summary.get('checked', 0)}",
            f"  successful   {summary.get('successful', 0)}",
            f"  error        {summary.get('error', 0)}",
            f"  status       {summary.get('status', 'successful')}",
        ]

    def build(self, parsed: ParsedCommand) -> OperationResult:
        try:
            layout = self._validate_layout()
            validation = self._validate_for_build(layout)
            if not validation.ok:
                return OperationResult.failure(
                    ErrorCode.VALIDATION_FAILED,
                    "build stopped · validation failed",
                    details=validation.details + [
                        "",
                        "fix the errors above, then run `build` again",
                    ],
                )
            result = build_service.build(layout)
        except CommandError as exc:
            return exc.as_result()
        counts = result.get("counts", {})
        tools = int(counts.get("tools", 0))
        mcp = int(counts.get("mcp", 0))
        details = list(validation.details)
        details.extend([
            "",
            "build",
            f"  version    {result['version']}",
            f"  abilities  {counts.get('abilities', 0)}",
            f"  nodes      {counts.get('nodes', 0)}",
            f"  skills     {counts.get('skills', 0)}",
            f"  tools      {tools} local · {mcp} MCP",
            f"  knowledge  {counts.get('knowledge', 0)}",
            f"  instructions  {counts.get('instructions', counts.get('prompts', 0))}",
            f"  tests      {counts.get('tests', 0)}",
            "",
            "output",
            f"  package    {result['package']}",
            f"  size       {self._human_size(result.get('package_size') or 0)}",
            "",
            "status      successful",
        ])
        return OperationResult.success("", details=details, data=result)

    def _validate_for_build(self, layout: ProjectLayout) -> OperationResult:
        """The ``validate`` section printed at the top of ``build``."""
        current = validate_cache.fingerprint(layout)
        previous = validate_cache.load(layout)
        changed, reused = validate_cache.compare(previous, current)
        summary = (previous or {}).get("summary") if previous else None
        if reused and not changed and isinstance(summary, dict) and summary.get("status") == "successful":
            lines = ["validate", "  no changes since last successful validate",
                     f"  status  {summary.get('status', 'successful')}"]
            return OperationResult.success("validate successful", details=lines)
        report = validate_project(layout)
        validate_cache.store(layout, current, {
            "checked": report.checks,
            "successful": report.checks - report.error_count,
            "error": report.error_count,
            "status": "successful" if report.ok else "error",
        })
        if not report.ok:
            lines = ["validate", f"  status  error", ""]
            lines.extend(self._issue_tree(report, layout))
            lines.append("")
            lines.extend(self._summary_block(report))
            return OperationResult.failure(ErrorCode.VALIDATION_FAILED,
                                           "validate failed", details=lines)
        lines = ["validate", "  status  successful", ""]
        lines.extend(self._summary_block(report))
        return OperationResult.success("validate successful", details=lines)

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
            current = build_service.project_version(layout)
            new_version = version or submit_service.bump_version(
                current, bump or "patch"
            )
            try:
                submit_service.version_tuple(new_version)
            except CommandError as exc:
                return exc.as_result()

            stages: list[str] = ["preflight"]
            login_ok = bool(self.state.logged_in) and bool(self.state.online)
            stages.append(f"  {'✓' if login_ok else '×'} login and network")
            if not login_ok:
                stages.append("     note  not logged in or offline; run `login` and retry")
                return OperationResult.failure(
                    ErrorCode.PRECONDITION,
                    "submit stopped · nothing was uploaded",
                    details=stages,
                )
            version_ok = submit_service.version_tuple(new_version) > submit_service.version_tuple(current)
            stages.append(f"  {'✓' if version_ok else '×'} version {new_version}")
            if not version_ok:
                stages.append(f"     note  version {new_version} is not greater than current version {current}")
                return OperationResult.failure(
                    ErrorCode.PRECONDITION,
                    "submit stopped · nothing was uploaded",
                    details=stages,
                )

            validation = self._validate_for_build(layout)
            stages.extend([""] + validation.details)
            if not validation.ok:
                return OperationResult.failure(
                    ErrorCode.VALIDATION_FAILED,
                    "submit stopped · nothing was uploaded",
                    details=stages + ["", "fix the errors above, then run `submit` again"],
                )

            artifacts = build_service.prepare_build(layout)
            stages.extend([
                "",
                "build",
                f"  version  {new_version}",
                f"  package  {layout.builds_dir / (artifacts.slug + '-' + new_version + '.zip')}",
            ])
            checks, blockers = self._preflight_rows(
                layout, new_version, artifacts.package_bytes
            )
            if blockers:
                stages.extend(["", "preflight", f"  × package consistency", f"     note  {blockers[0]}"])
                return OperationResult.failure(
                    ErrorCode.PRECONDITION,
                    "submit stopped · nothing was uploaded",
                    details=stages,
                )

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
        stages.extend(["", "upload", "  ✓ package sent", ""])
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
        stages.extend([
            "submit successful",
            f"  project     {result['project']}",
            f"  version     {result['version']}",
            f"  submission  {result['submission']}",
            f"  review      {result['review_url']}",
        ])
        return OperationResult.success("submit successful", details=stages, data=result)

    def _preflight_rows(self, layout: ProjectLayout, new_version: str,
                        package_bytes: bytes) -> tuple[list[tuple[str, bool]], list[str]]:
        """Return the preflight rows plus blocking messages."""
        blockers = build_service.preflight(layout, package_bytes, new_version)
        joined = "\n".join(blockers)
        version_ok = "version" not in joined and "newer" not in joined
        login_ok = bool(self.state.logged_in) and bool(self.state.online)
        rows = [
            ("login and network", login_ok),
            (f"version {new_version}", version_ok),
        ]
        messages: list[str] = []
        if not login_ok:
            messages.append("not logged in or offline; run `login` and retry")
        elif blockers:
            messages.extend(blockers)
        return rows, messages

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
        return self._name_input(
            "New Ability", "Ability name (lowercase letters, digits, underscores):",
            value, self._create_ability,
        )

    def ability_list(self, parsed: ParsedCommand) -> OperationResult:
        self._validate_layout()
        self._open_list_page(SCOPE_ABILITY, self._list_items(SCOPE_ABILITY))
        return OperationResult.info("")

    def _node_summary(self, node_ids: list[str]) -> str:
        if not node_ids:
            return "none"
        noun = "node" if len(node_ids) == 1 else "nodes"
        return f"{len(node_ids)} {noun} · {', '.join(node_ids)}"

    def ability_switch(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        layout = self._validate_layout()
        options = []
        for aid in layout.ability_ids():
            nodes = layout.node_ids(aid)
            suffix = f"{len(nodes)} node" if len(nodes) == 1 else f"{len(nodes)} nodes"
            options.append((aid, f"{layout.load_ability(aid).name}  {suffix}", aid))
        if not options:
            return OperationResult.failure(ErrorCode.NOT_FOUND, "no Abilities")
        value = str(parsed.get("id") or "")
        if value:
            if value not in layout.ability_ids():
                return OperationResult.failure(ErrorCode.NOT_FOUND, f"Ability not found: {value}")
            self._replace(Scope(SCOPE_ABILITY, value))
            return OperationResult.info("")

        def selected(choice: Any) -> Optional[OperationResult]:
            self._replace(Scope(SCOPE_ABILITY, str(choice)))
            return OperationResult.info("")

        return self._choose("Select ability", options, selected)

    def ability_node(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        layout = self._validate_layout()
        ability_id = self.scope.object_id
        node_ids = layout.node_ids(ability_id)
        entry_node = _entry_node(layout.load_ability(ability_id))
        options = []
        for nid in node_ids:
            record = layout.load_node(ability_id, nid)
            tag = "  entry" if nid == entry_node else ""
            options.append((nid, f"{record.description or '-'}{tag}", nid))
        options.append(("+ New Node", "create a Node in this Ability", "new"))

        def selected(value: Any) -> Optional[OperationResult]:
            if value == "new":
                return self._input("New Node", "Node name (lowercase letters, digits, underscores):", self._create_node,
                                   required=True)
            self._push(Scope(SCOPE_NODE, str(value), ability_id))
            return OperationResult.info("")

        return self._choose("Select node", options, selected)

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
            f"created node {record.id}",
            details=[f"ability  {ability_id}",
                     f"path     {display_path(record.path.parent, layout.root)}/"],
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
                f"deleted ability {ability_id}",
                details=result["details"],
            )

        return self._confirm(f"Delete Ability({ability_id})?", lines, "Delete Ability", confirmed)

    # ==================================================================
    # Node
    # ==================================================================
    def node_new(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        value = str(parsed.get("id") or "")
        return self._name_input(
            "New Node", "Node name (lowercase letters, digits, underscores):",
            value, self._create_node,
        )

    def node_list(self, parsed: ParsedCommand) -> OperationResult:
        self._validate_layout()
        self._open_list_page(SCOPE_NODE, self._list_items(SCOPE_NODE))
        return OperationResult.info("")

    def node_switch(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        layout = self._validate_layout()
        ability_id = self.scope.ability_id
        node_ids = layout.node_ids(ability_id)
        entry_node = _entry_node(layout.load_ability(ability_id))
        options = []
        for nid in node_ids:
            record = layout.load_node(ability_id, nid)
            tag = "  entry" if nid == entry_node else ""
            options.append((nid, f"{record.name}{tag}", nid))
        if not options:
            return OperationResult.failure(ErrorCode.NOT_FOUND, "no Nodes in this Ability")
        value = str(parsed.get("id") or "")
        if value:
            if value not in node_ids:
                return OperationResult.failure(ErrorCode.NOT_FOUND, f"Node not found: {value}")
            self._replace(Scope(SCOPE_NODE, value, ability_id))
            return OperationResult.info("")

        def selected(choice: Any) -> Optional[OperationResult]:
            self._replace(Scope(SCOPE_NODE, str(choice), ability_id))
            return OperationResult.info("")

        return self._choose("Select node", options, selected)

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
            "references      will be removed from ability.yaml",
        ]

        def confirmed() -> Optional[OperationResult]:
            try:
                result = ability_service.delete_node(layout, ability_id, node_id)
            except CommandError as exc:
                return exc.as_result()
            self._pop()
            return OperationResult.success(f"deleted node {node_id}", details=result["details"])

        return self._confirm(f"Delete Node({node_id})?", lines, "Delete Node", confirmed)

    # ==================================================================
    # Skill
    # ==================================================================
    def skill_new(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        name = str(parsed.get("name") or "")
        return self._name_input("New Skill", "Skill name:", name, self._create_skill)

    def _create_skill(self, name: str) -> Optional[OperationResult]:
        try:
            layout = self._validate_layout()
            record = skill_service.create_skill(layout, name.strip())
        except CommandError as exc:
            return exc.as_result()
        return OperationResult.success(
            f"created skill {record['name']}",
            details=[f"path  {record['path']}/"],
        )

    def skill_list(self, parsed: ParsedCommand) -> OperationResult:
        self._validate_layout()
        self._open_list_page(SCOPE_SKILL, self._list_items(SCOPE_SKILL))
        return OperationResult.info("")

    @staticmethod
    def _file_count(value: int) -> str:
        if not value:
            return "none"
        return f"{value} file" if value == 1 else f"{value} files"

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
                f"deleted skill {name}",
                details=[f"references updated: {', '.join(result.get('touched_files', [])) or '(none)'}"],
            )

        return self._confirm(f"Delete Skill {name}?", lines, "Delete Skill", confirmed)

    # ==================================================================
    # Tool / MCP
    # ==================================================================
    def tool_new(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        name = str(parsed.get("name") or "")
        return self._name_input("New Tool", "Tool name:", name, self._create_tool)

    def _create_tool(self, name: str) -> Optional[OperationResult]:
        try:
            layout = self._validate_layout()
            record = tool_service.create_tool(layout, name.strip())
        except CommandError as exc:
            return exc.as_result()
        return OperationResult.success(
            f"created tool {record['name']}",
            details=[f"entry  {record.get('entry','')}"],
        )

    def tool_list(self, parsed: ParsedCommand) -> OperationResult:
        self._validate_layout()
        self._open_list_page(SCOPE_TOOL, self._list_items(SCOPE_TOOL))
        return OperationResult.info("")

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
                f"deleted tool {name}",
                details=[f"references updated: {', '.join(result.get('touched_files', [])) or '(none)'}"],
            )

        return self._confirm(f"Delete Tool {name}?", lines, "Delete Tool", confirmed)

    def mcp_add(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        name = str(parsed.get("name") or "")
        if not name:
            return self._input("Add MCP server", "Server name:", self._mcp_ask_transport)
        if not is_resource_id(name):
            return self._input(
                "Add MCP server", "Server name:", self._mcp_ask_transport,
                required=True, initial=name,
                error="name must start with a lowercase letter and use only lowercase letters, digits, and underscores",
            )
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
            details=[f"type    {record.get('type','')}",
                     f"config  {record.get('config','')}",
                     "state   not_connected",
                     f"next    run `connect {name}`"],
        )

    def mcp_discover(self, parsed: ParsedCommand) -> OperationResult:
        try:
            layout = self._validate_layout()
            result = mcp_service.discover(layout, str(parsed.get("name") or ""))
        except CommandError as exc:
            return exc.as_result()
        return OperationResult.success(
            f"discovered {result.get('server') or ''}".strip(),
            details=[f"found     {self._count(int(result['found']), 'tool')}",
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
            f"connected {result.get('name','')}",
            details=["status  connected"],
        )

    def mcp_list(self, parsed: ParsedCommand) -> OperationResult:
        self._validate_layout()
        self._open_list_page(SCOPE_MCP, self._list_items(SCOPE_MCP))
        return OperationResult.info("")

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
        if not is_resource_id(name):
            return self._input(
                "Add Knowledge", "Knowledge name:", self._knowledge_ask_path,
                required=True, initial=name,
                error="name must start with a lowercase letter and use only lowercase letters, digits, and underscores",
            )
        if not path:
            return self._knowledge_ask_path(name)
        return self._create_knowledge(name, path)

    def _knowledge_ask_path(self, name: str) -> Optional[OperationResult]:
        return self._input(
            f"Add Knowledge {name}", "Source path (project-relative or absolute):",
            lambda value: self._create_knowledge(name, value),
        )

    def _create_knowledge(self, name: str, path: str) -> Optional[OperationResult]:
        try:
            layout = self._validate_layout()
            result = knowledge_service.add_knowledge(layout, name.strip(), path.strip())
        except CommandError as exc:
            return exc.as_result()
        file_count = int(result.get("files") or 0)
        size = self._human_size(int(result.get("size_bytes") or 0))
        return OperationResult.success(
            f"added Knowledge {result['name']}",
            details=[f"source      {result['destination']}",
                     f"files       {self._count(file_count, 'file')} · {size}",
                     f"format      {', '.join(result.get('formats', [])) or '-'}",
                     f"config      {result['retrieval']}"],
            data=result,
        )

    def knowledge_list(self, parsed: ParsedCommand) -> OperationResult:
        self._validate_layout()
        self._open_list_page(SCOPE_KNOWLEDGE, self._list_items(SCOPE_KNOWLEDGE))
        return OperationResult.info("")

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
        source = next((row.get("path") for row in rows if row["name"] == name), "")
        lines = [
            f"source          {source or '-'}",
            f"config          knowledge/{name}/retrieval.yaml",
            f"references      {', '.join(used_by) if used_by else '(none)'}",
        ]

        def confirmed() -> Optional[OperationResult]:
            try:
                result = knowledge_service.delete_knowledge(layout, name)
            except CommandError as exc:
                return exc.as_result()
            return OperationResult.success(
                f"deleted knowledge {name}",
                details=[f"references updated: {', '.join(result.get('touched_files', [])) or '(none)'}"],
            )

        return self._confirm(f"Delete Knowledge {name}?", lines, "Delete Knowledge", confirmed)

    # ==================================================================
    # Instructions
    # ==================================================================
    def instructions_list(self, parsed: ParsedCommand) -> OperationResult:
        layout = self._validate_layout()
        path = layout.instructions_path
        present = path.is_file()
        size = path.stat().st_size if present else 0
        return OperationResult.info("", details=[
            "system",
            "  path  instructions/system.md",
            f"  size  {self._human_size(size)}",
        ])

    def instructions_validate(self, parsed: ParsedCommand) -> OperationResult:
        try:
            layout = self._validate_layout()
            return self._report_result(validate_target(layout, "instructions"), layout=layout, scope="instructions")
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
            ["key", "value"],
            [[row["key"], _plain(row["value"])] for row in rows],
        ))

    def policy_get(self, parsed: ParsedCommand) -> OperationResult:
        try:
            layout = self._validate_layout()
            result = policy_service.get_policy(layout, str(parsed.get("key") or ""))
        except CommandError as exc:
            return exc.as_result()
        return OperationResult.info(f"{result['key']}  {_plain(result['value'])}")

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
            details=[f"before      {_plain(result['previous'])}",
                     f"after       {_plain(result['value'])}",
                     "validation  successful"],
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
            [[row["key"], _plain(row["value"])] for row in rows],
        ))

    def config_get(self, parsed: ParsedCommand) -> OperationResult:
        try:
            layout = self._validate_layout()
            result = config_service.get_config(layout, str(parsed.get("key") or ""))
        except CommandError as exc:
            return exc.as_result()
        return OperationResult.info(f"{result['key']}  {_plain(result['value'])}")

    def config_set(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        layout = self._validate_layout()
        key = str(parsed.get("key") or "")
        value = parsed.get("value")
        if value is None:
            try:
                config_service.get_config(layout, key)
            except CommandError as exc:
                return exc.as_result()
            return self._input(
                f"Config {key}", "value:",
                lambda raw: self._apply_config(layout, key, raw),
            )
        return self._apply_config(layout, key, str(value))

    def _apply_config(self, layout: ProjectLayout, key: str, value: str) -> Optional[OperationResult]:
        try:
            result = config_service.set_config(layout, key, value)
        except CommandError as exc:
            report = (getattr(exc, "data", {}) or {}).get("report")
            if exc.code == ErrorCode.VALIDATION_FAILED and report is not None:
                lines = self._issue_tree(report, layout) + ["", *self._summary_block(report)]
                return OperationResult.failure(
                    ErrorCode.VALIDATION_FAILED, "validation error", details=lines)
            return exc.as_result()
        if result.get("needs_input"):
            return self._input(
                f"Config {key}", "value:",
                lambda raw: self._apply_config(layout, key, raw),
            )
        previous = result.get("previous")
        details = []
        if previous is not None:
            details.append(f"before      {_plain(previous)}")
        details.extend([f"after       {_plain(result['value'])}",
                        "validation  successful"])
        return OperationResult.success(f"updated {result['key']}", details=details)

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
        self._open_list_page(SCOPE_TEST, self._list_items(SCOPE_TEST))
        return OperationResult.info("")

    def test_records(self, case_id: str) -> Optional[OperationResult]:
        """Run records for one case, newest first (Enter on a case in ``list``)."""
        layout = self._validate_layout()
        if case_id not in layout.test_case_ids():
            return OperationResult.failure(
                ErrorCode.NOT_FOUND, f"test case not found: {case_id}")
        rows = testrunner.history(layout, case_id)
        if not rows:
            return OperationResult.info(
                "", details=[case_id, "", "no runs yet", "",
                             "↑↓ select · Enter view detail · Esc back"])
        details = [case_id, "", "  time                 result      duration"]
        for row in rows:
            duration = int(row.get("duration_ms") or 0) / 1000
            details.append(
                f"  {row.get('time') or '-':<20} {row.get('result') or '-':<11} {duration:.1f}s"
            )
        details.extend(["", "↑↓ select · Enter view detail · Esc back"])
        return OperationResult.info("", details=details)

    def test_new(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        name = str(parsed.get("name") or "")
        return self._name_input("New test case", "Case name:", name, self._create_test)

    def _create_test(self, name: str) -> Optional[OperationResult]:
        try:
            layout = self._validate_layout()
            result = testrunner.create_case(layout, name.strip())
        except CommandError as exc:
            return exc.as_result()
        return OperationResult.success(
            f"created test case {result['id']}",
            details=[f"file  {result['path']}"],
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
                f"{case['id']:<28} {case['status']:<12} "
                f"{case['duration_ms'] / 1000:.1f}s"
            )
            for line in case.get("diff", []):
                details.append(f"  {line}")
        summary = result["summary"]
        details.extend([
            "",
            "summary",
            f"  total       {summary['cases']}",
            f"  successful  {summary['successful']}",
            f"  error       {summary['error']}",
            f"  status      {summary['status']}",
        ])
        if summary["status"] == "successful":
            return OperationResult.success("", details=details)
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

        return self._confirm(
            "Delete test case",
            [case_id, f"file · {Path(path).relative_to(layout.root).as_posix()}"],
            "Delete", confirmed,
        )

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
        self._open_list_page(SCOPE_WORKSPACE, self._list_items(SCOPE_WORKSPACE))
        return OperationResult.info("")

    @staticmethod
    def _human_size(value: int) -> str:
        size = float(value or 0)
        for unit in ("B", "KB", "MB", "GB"):
            if size < 1024 or unit == "GB":
                return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} GB"

    def workspace_new(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        def ask_name(path: str) -> Optional[OperationResult]:
            return self._input(
                "New workspace",
                "Workspace name (leave empty for the system code):",
                lambda value: self._create_workspace(path, name=value.strip()),
            )

        return self._input(
            "New workspace",
            "Workspace path (relative to project root, or absolute):",
            ask_name,
            required=True,
        )

    def _create_workspace(self, path: str, confirm: bool = False,
                          name: str = "") -> Optional[OperationResult]:
        try:
            layout = self._validate_layout()
            result = workspace_service.create_workspace(
                layout, self.state.workspaces, self.state.save, path.strip() or None,
                confirm=confirm, name=name,
            )
        except CommandError as exc:
            if exc.code == ErrorCode.DUPLICATE_NAME:
                self._input("New workspace", "Workspace name:",
                            lambda value: self._create_workspace(path, name=value))
                if self.panel is not None:
                    self.panel.error = exc.message
                return OperationResult.info("")
            if exc.code == ErrorCode.CONFIRM_REQUIRED:
                data = getattr(exc, "data", {}) or {}
                file_count = int(data.get("file_count") or 0)
                size_bytes = int(data.get("size_bytes") or 0)
                raw = Path(str(data.get("path") or path)).expanduser()
                absolute = raw if raw.is_absolute() else (layout.root / raw)
                lines = [
                    str(absolute.resolve()),
                    f"{self._count(file_count, 'file')} · {self._human_size(size_bytes)}",
                    "",
                    "Continuing keeps these files and uses the directory as a workspace.",
                    "The Agent runtime may modify files in it.",
                ]
                return self._confirm(
                    "Create workspace", lines, "Continue",
                    lambda: self._create_workspace(path, confirm=True, name=name),
                    hint="existing files are kept",
                )
            return exc.as_result()
        rows = workspace_service.list_workspaces(
            layout, self.state.workspaces, self.state.sessions
        )
        row = next((item for item in rows if item["id"] == result["id"]), None)
        title = str((row or {}).get("name") or result.get("name") or result["id"])
        suffix = " (system code)" if result.get("name_defaulted") else ""
        return OperationResult.success(
            f"created {title}{suffix}",
            details=["", title, *self._workspace_block(row)],
        )

    @staticmethod
    def _count(value: int, noun: str) -> str:
        return f"{value} {noun}" if value == 1 else f"{value} {noun}s"

    def _workspace_block(self, row: Optional[dict[str, Any]]) -> list[str]:
        """Render one workspace the same way ``Workspace ▸ list`` does."""
        if row is None:
            return []
        file_count = int(row.get("file_count") or 0)
        lines = [
            f"path       {self._abs_display(row.get('path'))}",
            f"created    {row.get('created') or '-'}",
            f"modified   {row.get('modified') or '-'}",
            f"files      {self._count(file_count, 'file')} · "
            f"{self._human_size(row.get('size_bytes') or 0)}",
        ]
        if row.get("unavailable"):
            lines.append("state      unavailable")
        lines.extend(self._snapshot_rows(row.get("snapshots") or []))
        lines.extend(self._session_rows(row.get("sessions") or []))
        # Keep the name as the block header and indent its fields one level.
        return [f"  {line}" for line in lines]

    def _snapshot_rows(self, snapshots: list[dict[str, Any]]) -> list[str]:
        if not snapshots:
            return ["snapshots  (none)"]
        lines = ["snapshots", "  id        created            note"]
        for snap in snapshots:
            lines.append(
                f"  {snap.get('id', ''):<9} {(snap.get('created') or '-'):<18} "
                f"{snap.get('note', snap.get('message')) or '-'}"
            )
        return lines

    def _session_rows(self, sessions: list[dict[str, Any]]) -> list[str]:
        if not sessions:
            return ["sessions   (none)"]
        lines = ["sessions", "  project                  name"]
        for session in sessions:
            lines.append(
                f"  {(session.get('project') or '-'):<24} {session.get('name') or '-'}"
            )
        return lines

    @staticmethod
    def _abs_display(path: Optional[str]) -> str:
        """Return an absolute path for display, falling back to the raw string."""
        if not path:
            return "-"
        return str(Path(path).expanduser().resolve())

    def workspace_snapshot(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        layout = self._validate_layout()
        workspace_id = str(parsed.get("workspace") or "")
        note = str(parsed.get("note") or "")
        if not workspace_id:
            return self._choose_workspace("Snapshot which workspace?",
                                          lambda ws: self._snapshot_ask(ws, note))
        if not self._workspace_exists(workspace_id):
            return OperationResult.failure(ErrorCode.NOT_FOUND, f"workspace not found: {workspace_id}")
        if not note:
            return self._input("Snapshot note", "Snapshot note:",
                               lambda value: self._snapshot(workspace_id, value),
                               required=True)
        return self._snapshot(workspace_id, note)

    def _snapshot_ask(self, workspace_id: str, note: str) -> Optional[OperationResult]:
        if note:
            return self._snapshot(workspace_id, note)
        return self._input("Snapshot note", "Snapshot note:",
                           lambda value: self._snapshot(workspace_id, value),
                           required=True)

    def _snapshot(self, workspace_id: str, note: str) -> Optional[OperationResult]:
        try:
            layout = self._validate_layout()
            result = workspace_service.snapshot(
                layout, self.state.workspaces, self.state.save, workspace_id, note
            )
        except CommandError as exc:
            return exc.as_result()
        return OperationResult.success(
            f"successfully created {result['id']}",
            details=[f"workspace {result.get('workspace_name') or workspace_id}",
                     f"note      {result.get('note','')}"],
        )

    def workspace_diff(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        layout = self._validate_layout()
        workspace_id = str(parsed.get("workspace") or "")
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
        workspace_id = self._workspace_key(workspace_id)
        record = self.state.workspaces.get(workspace_id, {})
        snapshots = record.get("snapshots", [])
        if not snapshots:
            return OperationResult.failure(
                ErrorCode.PRECONDITION, "workspace has no snapshots",
                remediation=[f"snapshot {workspace_id} \"<note>\""],
            )
        if len(snapshots) < 2 and not (a and b):
            return OperationResult.failure(
                ErrorCode.PRECONDITION,
                "at least two snapshots are required for a two-version diff",
                remediation=[f"snapshot {workspace_id} \"<note>\""],
            )
        if a and b:
            return self._diff(workspace_id, a, b)
        if a:
            # one id -> compare against current content
            return self._diff(workspace_id, a, "")
        options = [(s.get("id", ""), s.get("note", s.get("message", "")), s.get("id", "")) for s in snapshots]

        def first(value: Any) -> Optional[OperationResult]:
            return self._diff_select_second(workspace_id, str(value), b)

        return self._choose("Select first version", options, first)

    def _diff_select_second(self, workspace_id: str, a: str, b: str) -> Optional[OperationResult]:
        if b:
            return self._diff(workspace_id, a, b)
        record = self.state.workspaces.get(workspace_id, {})
        options = [(s.get("id", ""), s.get("note", s.get("message", "")), s.get("id", ""))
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
        record = self.state.workspaces.get(workspace_id) or {}
        messages = {str(s.get("id")): str(s.get("note", s.get("message")) or "")
                    for s in record.get("snapshots", [])}
        name = record.get("name") or workspace_id
        details = [f"workspace  {name} · {self._abs_display(record.get('path'))}"]
        details.append(self._diff_label("from", result.get("base"), messages))
        details.append(self._diff_label("to", result.get("target"), messages))
        details.append("")
        if files:
            verbs = {"A": "added", "M": "modified", "D": "deleted"}
            for row in files:
                verb = verbs.get(str(row["status"]).upper(), "modified")
                details.append(f"{verb:<10} {row['path']}")
            details.append("")
            details.append(self._count(len(files), "file") + " changed")
        else:
            details.append("(no differences)")
        return OperationResult.info("", details=details)

    @staticmethod
    def _diff_label(label: str, value: Any, messages: dict[str, str]) -> str:
        text = str(value or "") or "current"
        if text == "current":
            return f"{label:<9} current"
        message = messages.get(text) or ""
        return f"{label:<9} {text} · {message}" if message else f"{label:<9} {text}"

    def workspace_revert(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        layout = self._validate_layout()
        workspace_id = str(parsed.get("workspace") or "")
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
        workspace_id = self._workspace_key(workspace_id)
        record = self.state.workspaces.get(workspace_id, {})
        snapshots = record.get("snapshots", [])
        if not snapshots:
            return OperationResult.failure(ErrorCode.PRECONDITION, "workspace has no snapshots")
        if not snapshot_id:
            options = [(s.get("id", ""), s.get("note", s.get("message", "")), s.get("id", "")) for s in snapshots]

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
        path = self._abs_display(impact.get("path"))
        later = impact.get("later_snapshots") or []
        record = self.state.workspaces.get(workspace_id) or {}
        messages = {str(s.get("id")): str(s.get("note", s.get("message")) or "")
                    for s in record.get("snapshots", [])}
        lines = [
            f"{record.get('name') or workspace_id} · {path}",
            f"Revert to {snapshot_id} · {impact.get('note', impact.get('message', '')) or '-'}",
            "",
            "Will delete",
        ]
        if later:
            for snap_id in later:
                message = messages.get(str(snap_id)) or ""
                lines.append(f"  • {snap_id} · {message}" if message else f"  • {snap_id}")
        else:
            lines.append("  • (none)")

        def confirmed() -> Optional[OperationResult]:
            try:
                result = workspace_service.revert(
                    layout, self.state.workspaces, self.state.save, workspace_id, snapshot_id
                )
            except CommandError as exc:
                return exc.as_result()
            return OperationResult.success(
                f"reverted {workspace_id} to {snapshot_id}",
                details=[f"deleted   {', '.join(result.get('removed_snapshots', [])) or '(none)'}"],
            )

        return self._confirm("Revert workspace", lines, "Revert", confirmed)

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
        workspace_id = self._workspace_key(workspace_id)
        record = self.state.workspaces.get(workspace_id, {})
        bound = [sid for sid, sess in self.state.sessions.items()
                 if sess.get("workspace") == workspace_id]
        lines = [
            f"{record.get('name') or workspace_id} · {self._abs_display(record.get('path'))}",
            "",
            "Will delete",
            "  • Workspace record and snapshots",
        ]
        for sid in bound:
            sess = self.state.sessions.get(sid) or {}
            project = str(sess.get("project") or "-")
            name = str(sess.get("name") or "-")
            lines.append(f"  • {sid} · {project} · {name}")
        lines.extend([
            "",
            "Will keep",
            "  • Files in the workspace directory shown above",
        ])

        def confirmed() -> Optional[OperationResult]:
            try:
                result = workspace_service.delete_workspace(
                    self._validate_layout(),
                    self.state.workspaces, self.state.sessions, self.state.save, workspace_id,
                )
            except CommandError as exc:
                return exc.as_result()
            if self.list_page is not None and self.list_page.refresh:
                self.list_page.refresh()
            return OperationResult.success(
                f"deleted {record.get('name') or workspace_id}",
                details=[f"sessions removed: {', '.join(result.get('sessions', [])) or '(none)'}",
                         "workspace files preserved"],
            )

        return self._confirm("Delete workspace", lines, "Delete", confirmed)

    def _workspace_key(self, value: Any) -> str:
        try:
            return workspace_service.resolve_key(self.state.workspaces, str(value or ""))
        except CommandError:
            return str(value or "")

    def _choose_workspace(self, title: str, on_select) -> Any:
        # Workspaces are not bound to a project: every registered workspace is
        # selectable, including ones created from another project.  Names are
        # the user-facing identifiers.
        options = [
            (str(record.get("name") or ws_key),
             f"{self._abs_display(record.get('path'))}", ws_key)
            for ws_key, record in sorted(self.state.workspaces.items())
        ]
        if not options:
            return OperationResult.failure(ErrorCode.NOT_FOUND, "no workspaces",
                                           remediation=["workspace → new <name> [path]"])
        return self._choose(title, options, lambda value: on_select(str(value)))

    def _workspace_exists(self, workspace_id: str) -> bool:
        try:
            workspace_service.resolve_key(self.state.workspaces, workspace_id)
            return True
        except CommandError:
            return False

    # ==================================================================
    # Session
    # ==================================================================
    def session_list(self, parsed: ParsedCommand) -> OperationResult:
        self._validate_layout()
        self._open_list_page(SCOPE_SESSION, self._list_items(SCOPE_SESSION))
        return OperationResult.info("")

    def _workspace_label(self, workspace_id: Any) -> str:
        """Render ``guide · /absolute/path``; fall back to the bare value."""
        value = str(workspace_id or "")
        if not value:
            return "-"
        key = self._workspace_key(value)
        record = self.state.workspaces.get(key) or {}
        path = self._abs_display(record.get("path"))
        name = str(record.get("name") or value)
        parts = [name] + ([path] if path != "-" else [])
        return " · ".join(parts)

    def session_new(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        if not self.state.workspaces:
            return OperationResult.failure(
                ErrorCode.PRECONDITION,
                "no workspaces available",
                remediation=["workspace → new"],
            )
        return self._input(
            "New session",
            "Name (lowercase letters, digits, underscores; leave empty for the system code):",
            self._session_ask_workspace,
        )

    def _session_ask_workspace(self, name: str) -> Optional[OperationResult]:
        options = [
            (str(record.get("name") or ws_key), self._abs_display(record.get("path")), ws_key)
            for ws_key, record in sorted(self.state.workspaces.items(), reverse=True)
        ]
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
                name.strip(), workspace=workspace_id,
            )
        except CommandError as exc:
            if exc.code == ErrorCode.DUPLICATE_NAME:
                self._input("New session", "Name:",
                            lambda value: self._create_session(value, workspace_id))
                if self.panel is not None:
                    self.panel.error = exc.message
                return OperationResult.info("")
            return exc.as_result()
        suffix = " (system code)" if result.get("name_defaulted") else ""
        return OperationResult.success(
            f"created {result['name']}{suffix}",
            details=[f"workspace   {self._workspace_label(result['workspace'])}"],
        )

    def session_delete(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        session_id = str(parsed.get("session") or "")
        if not session_id:
            options = [(rec.get("name") or sid, rec.get("workspace_name", ""), sid)
                       for sid, rec in sorted(self.state.sessions.items())]
            if not options:
                return OperationResult.failure(ErrorCode.NOT_FOUND, "no sessions")
            return self._choose("Delete which session?", options,
                                lambda value: self._session_delete_confirm(str(value)))
        return self._session_delete_confirm(session_id)

    def _session_delete_confirm(self, session_id: str) -> Optional[OperationResult]:
        try:
            session_id = session_service.resolve_key(self.state.sessions, session_id)
        except CommandError:
            return OperationResult.failure(ErrorCode.NOT_FOUND, f"session not found: {session_id}")
        record = self.state.sessions.get(session_id)
        if not record or not belongs_to_project(record, self._validate_layout()):
            return OperationResult.failure(ErrorCode.NOT_FOUND, f"session not found: {session_id}")
        running = self.state.current_session if self.app._in_run_scope() else ""
        lines = [
            "Will delete",
            "  • Session record",
            "",
            "Will keep",
            "  • Bound workspace and its files",
        ]

        def confirmed() -> Optional[OperationResult]:
            try:
                result = session_service.delete_session(
                    self.state.sessions, self.state.save, session_id,
                    running_session=running, layout=self._validate_layout(),
                )
            except CommandError as exc:
                return exc.as_result()
            if self.list_page is not None and self.list_page.refresh:
                self.list_page.refresh()
            return OperationResult.success(f"deleted session {record.get('name') or session_id}")

        label = str(record.get("name") or session_id)
        workspace = self._workspace_label(record.get("workspace"))
        return self._confirm("Delete session", [label, f"workspace · {workspace}", ""] + lines,
                             "Delete", confirmed)

    # ==================================================================
    # IDE
    # ==================================================================
    def ide(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        target = str(parsed.get("target") or "")
        if not target:
            self._ensure_page_scope(SCOPE_IDE)
            return OperationResult.info("")
        return self._ide_open(target)

    def _ide_open(self, target: str) -> OperationResult:
        try:
            layout = self._validate_layout()
            result = ide_service.resolve_target(layout, target)
        except CommandError as exc:
            return exc.as_result()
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
        detected = [item["name"] for item in status.get("candidates", []) if item["available"]]
        details = [f"editor      {status.get('current') or '(none)'}",
                   "detected"]
        if detected:
            details.extend(f"  {name}" for name in detected)
        else:
            details.append("  (none)")
        return OperationResult.info("", details=details)

    def ide_config(self, parsed: ParsedCommand) -> Optional[OperationResult]:
        try:
            layout = self._validate_layout()
            status = ide_service.status(layout, self.state.ide_preferences, layout.root)
        except CommandError as exc:
            return exc.as_result()
        options = [
            (item["name"], "", item["name"])
            for item in status.get("candidates", []) if item["available"]
        ]
        if not options:
            return OperationResult.failure(ErrorCode.NOT_FOUND, "no supported IDE found")

        def selected(value: Any) -> Optional[OperationResult]:
            ide_service.set_preference(self.state.ide_preferences, self.scope_project_path(), str(value))
            self.state.save()
            return OperationResult.success(f"selected IDE {value} for this project")

        return self._choose("Select editor", options, selected)

    def scope_project_path(self) -> str:
        return str(self.layout().root)
