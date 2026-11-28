"""DevKit 主应用与事件循环。

INSERT 模式：readchar 逐字符 → 行编辑器 → 实时补全下拉 → 提交时按前缀分发
NORMAL 模式：readchar 单键 → 导航 / 展开折叠 / 跳错误
"""

import os
import shutil
import signal
import sys
import time
from pathlib import Path

from .state import AppState
from .style import Style, Color, visible_width
from .ui.stream import Stream
from .ui.topbar import render_topbar
from .ui.statusbar import render_statusbar, render_todo_strip
from .ui.layout import compose_footer, compose_frame, frame_to_ansi, physical_lines
from .ui import completion as comp
from .input import line_editor as le
from .input import prefixes as px
from .input.terminal import TerminalInput
from .commands.handlers import Handler
from .commands.canonical import CanonicalCommands
from . import VERSION


class DevKitApp:
    RUN_STATES = {
        "waiting_prompt", "running", "executing", "waiting", "waiting_approval",
        "waiting_user", "plan_review", "plan_paused", "interrupt_choice",
    }
    RUN_COMMANDS = {"help", "mode", "artifacts", "diff", "exit"}
    NON_RUN_PENDING_FIELDS = (
        "pending_new", "pending_open", "pending_init", "pending_delete",
        "pending_workspace", "pending_test", "pending_mcp",
        "pending_tool_import", "pending_knowledge_add", "pending_resource_action",
        "pending_ide", "pending_object_picker",
    )
    PAGE_COMMANDS = {
        "Node": {"list", "switch", "ide", "validate", "run", "help", "exit"},
        "Workflow": {"list", "switch", "node", "ide", "validate", "run", "help", "exit"},
        "Skill": {"new", "list", "validate", "help", "exit"},
        "Tool": {"new", "list", "validate", "mcp", "help", "exit"},
        "MCP": {"add", "discover", "connect", "list", "schema", "help", "exit"},
        "Prompt": {"list", "help", "exit"},
        "Knowledge": {"list", "add", "validate", "preview", "help", "exit"},
        "Policy": {"validate", "test", "help", "exit"},
        "Config": {"set", "help", "exit"},
        "Test": {"list", "run", "new", "help", "exit"},
        "Session": {"list", "help", "exit"},
        "IDE": {"status", "config", "help", "exit"},
        "Workspace": {"list", "new", "snapshot", "revert", "diff", "help", "exit"},
    }

    def __init__(self):
        self.state = AppState.load()
        self.stream = Stream()
        self.handler = Handler(self)
        self.registry = comp.CommandRegistry(self._cmd_available)
        self.canonical = CanonicalCommands(self)
        self.running = True

        # 行编辑器状态
        self.editor = le.EditorState()
        self.completions = []
        self.comp_index = 0
        self.comp_open = False

        # 命令历史（↑↓ 导航）
        self.command_history = []
        self.history_index = -1  # -1=当前输入，0..N-1=历史

        # 闪烁状态
        self.flash = ""
        self.flash_kind = ""
        self.flash_until = 0.0

        # NORMAL 模式光标
        self.cursor_msg_idx = -1
        self.normal_pending_key = ""
        self.viewport_offset = 0
        self.last_frame = None
        self._rendering = False

        # plan 待批
        self.pending_plan = None
        self.pending_plan_action = None

        # 等待块待答（approval.required / user.ask，§13.4）
        # {op: OP, options: set, default: str, on_answer: callable}
        self.pending_wait_block = None

        # 文件监听（可选，无 watchdog 时降级）
        self.file_observer = None

        # 最近一条用户输入（Esc Esc 倒回）
        self.last_input = ""

        # NORMAL 模式 ex 命令行（: 前缀）
        self.ex_active = False
        self.ex_buffer = ""

        # NORMAL 模式搜索（/pattern）
        self.search_active = False
        self.search_buffer = ""
        self.search_matches: list = []   # 匹配的 msg 索引列表
        self.search_match_idx = 0         # 当前匹配位置

        # 模式切换动画帧（0=无；1/2/3 过渡帧）
        self.mode_anim_frame = 0
        self.mode_anim_target = ""

    # ================================================================
    # 命令可用性（补全下拉标记用）
    # ================================================================
    def _cmd_available(self, cmd: str):
        """Scope-aware command availability for execution, help, and completion."""
        global_cmds = {"help", "login", "logout", "workspace", "session", "ide", "exit"}
        devkit_cmds = global_cmds | {"init", "workspace"}
        project_cmds = {"help", "exit", "login", "logout"} | {
            "init", "validate", "ide", "config", "build",
            "knowledge", "skill", "tool", "prompt", "policy", "workspace",
            "session", "sessions", "test", "run", "submit",
            "node", "workflow",
        }
        page_cmds = project_cmds  # page-scope slash availability is narrowed below per page
        run_cmds = self.RUN_COMMANDS

        # 登录检查
        login_required = {"submit", "usage", "quota", "cost"}
        online_required = {"submit"}

        if self._in_run_scope():
            allowed = run_cmds
            scope_reason = "run in progress"
        elif self.state.current_scope == "page":
            # Developer object/control pages route their own commands as plain text
            # (no slash); at the slash layer only a small set is valid there.
            # The Editor keeps project-level slash availability (it is a modal file
            # editor, not a command page).
            narrowed_pages = {
                "Node", "Workflow", "Skill", "Tool", "Knowledge",
                "Policy", "Prompt", "MCP", "Workspace",
            }
            if self.state.current_page in narrowed_pages:
                allowed = {"help", "login", "logout", "workspace", "session", "ide", "exit"}
            else:
                allowed = page_cmds
            scope_reason = "page scope"
        elif self.state.current_project:
            allowed = project_cmds
            scope_reason = "project scope"
        else:
            allowed = devkit_cmds
            scope_reason = "devkit scope"

        if cmd not in allowed:
            return False, scope_reason
        if cmd in login_required and not self.state.logged_in:
            return False, "needs login"
        if cmd in online_required and not self.state.online:
            return False, "offline"
        if cmd in (project_cmds | page_cmds | run_cmds) and cmd not in devkit_cmds and not self.state.current_project:
            return False, "no project"
        return True, ""

    def _in_run_scope(self) -> bool:
        return self.state.run_state in self.RUN_STATES

    def _prompt_label(self) -> str:
        if not self._in_run_scope() and getattr(self, "canonical", None) is not None:
            return self.canonical.prompt_label()
        if self.state.pending_object_picker:
            picker = self.state.pending_object_picker
            # A switch/list picker opened from an object page keeps that page's prompt
            # (e.g. Agent(create_deck_proposal) ▸), not a transient "Agent list ▸".
            if picker.get("origin") == "object":
                if picker.get("kind") == "agent" and self.state.current_node:
                    return f"Node({self.state.current_node})"
                if picker.get("kind") == "workflow" and self.state.current_workflow:
                    return f"Workflow({self.state.current_workflow})"
            if picker.get("label"):
                return picker["label"]
            return {
                "agent": "Node",
                "workflow": "Workflow",
                "workflow_agent": "Workflow Agent",
            }.get(picker.get("kind", ""), "Select")
        if self.state.pending_node_run:
            invocation = self.state.current_node or self.state.current_invocation or "tmp"
            return f"node-run:{invocation}"
        if self.state.pending_workflow_run:
            pending = self.state.pending_workflow_run
            if pending.get("label"):
                return pending["label"]
            if pending.get("stage") == "execution_mode":
                return "Execution control"
            if pending.get("stage") == "waiting_prompt" and self.state.current_session:
                return self.state.current_session
            if pending.get("stage") == "debug":
                return "Step debug"
            return "Workflow Debug"
        if self.state.pending_new:
            return "Project setup"
        if self.state.pending_init:
            return "Project initialization"
        if self.state.pending_test:
            return "Test"
        if self.state.pending_tool_import:
            return "Tool import"
        if self.state.pending_knowledge_add:
            return "Knowledge add"
        if self.state.pending_mode:
            return "Mode"
        if self.pending_plan_action:
            stage = self.pending_plan_action.get("stage")
            if stage == "editable_requirement":
                return "Requirement"
            if stage in ("locked_feedback", "editable_feedback"):
                return "Input"
        if self.pending_wait_block:
            kind = self.pending_wait_block.get("kind", "")
            if kind in ("approval_required", "market_research_network_approval"):
                return "Approval"
            if kind == "user_ask":
                return "Choice"
            if kind == "user_confirm":
                return "Confirm"
            if kind == "user_input":
                return "Input"
        if self.state.current_scope == "page" and self.state.current_page == "Editor":
            return "Editor"
        if self.state.run_state in ("plan_review", "plan_paused") and self.pending_plan:
            return "Plan"
        if self.state.pending_workspace:
            ws_id = self.state.current_workspace
            info = self.state.workspaces.get(ws_id, {}) if ws_id else {}
            if info.get("mode", self.state.workspace_mode) == "versioned":
                snapshots = info.get("snapshots", [])
                current = info.get("current_snapshot") or (snapshots[-1].get("id") if snapshots else "")
                if current:
                    return "Workspace"
            return "Workspace"
        if self._in_run_scope() and self.state.current_session:
            # 新角标体系：run 层只显示 sess id，mode（auto/specialized）交给 statusbar。
            return self.state.current_session
        if self.state.current_scope == "page" and self.state.current_page and self.state.current_page != "Project":
            owner = self.state.resource_owner or {}
            owner_node = owner.get("agent")
            if owner_node and self.state.current_page in ("Skill", "Tool", "Knowledge"):
                return f"Node {self.state.current_page.lower()}({owner_node})"
            if self.state.current_page == "Node" and self.state.current_node:
                return f"Node({self.state.current_node})"
            if self.state.current_page == "Workflow" and self.state.current_workflow:
                return f"Workflow({self.state.current_workflow})"
            if self.state.current_page == "Workspace":
                ws_id = self.state.current_workspace
                info = self.state.workspaces.get(ws_id, {}) if ws_id else {}
                if info.get("mode", self.state.workspace_mode) == "versioned":
                    snapshots = info.get("snapshots", [])
                    current = info.get("current_snapshot") or (snapshots[-1].get("id") if snapshots else "")
                    if current:
                        return "Workspace"
            # 顶层资源页：目录名小写做角标（tool / prompt / knowledge / skill / mcp / policy / node / workflow / workspace / session）
            return self.state.current_page.lower()
        if self.state.current_scope == "project":
            return "project"
        return "project" if self.state.current_project else "devkit"

    def _pending_panel_field(self):
        """Return the active non-Run panel field, if any.

        A single ownership check is used by rendering, key handling, and text
        dispatch. This prevents a pending picker from falling through to the
        normal editor or command history.
        """
        for field in self.NON_RUN_PENDING_FIELDS:
            if getattr(self.state, field, None):
                return field
        return None

    def _panel_owns_input(self) -> bool:
        if getattr(self, "canonical", None) is not None:
            if self.canonical.panel is not None or self.canonical.list_page is not None:
                return True
        return self._pending_panel_field() is not None

    def _clear_panel_input(self):
        le.set_text(self.editor, "")
        self.comp_open = False
        self.completions = []
        self.history_index = -1

    def _resolve_pending_open(self, raw: str):
        """Handle persisted legacy open state without leaving the footer."""
        pending = self.state.pending_open or {}
        options = pending.get("options") or []
        value = (raw or "").strip().lower()
        if value in ("up", "k"):
            pending["index"] = (int(pending.get("index", 0)) - 1) % max(1, len(options))
            self.state.pending_open = pending
            self.state.save()
            return
        if value in ("down", "j"):
            pending["index"] = (int(pending.get("index", 0)) + 1) % max(1, len(options))
            self.state.pending_open = pending
            self.state.save()
            return
        if value in ("esc", "cancel", "q"):
            self.state.pending_open = None
            self.state.save()
            return
        if value in ("", "enter") and options:
            index = max(0, min(int(pending.get("index", 0)), len(options) - 1))
            self.state.pending_open = None
            self.state.save()
            self.handler.cmd_open(options[index][0])

    def _dispatch_pending_text(self, raw: str) -> bool:
        """Dispatch text to the active non-Run panel without stream echo/history."""
        field = self._pending_panel_field()
        if not field:
            return False
        value = raw.strip()
        if field == "pending_new":
            self.handler.resolve_pending_new(value)
        elif field == "pending_open":
            self._resolve_pending_open(value)
        elif field == "pending_init":
            self.handler.resolve_pending_init(value)
        elif field == "pending_delete":
            self.handler.resolve_delete_answer(value.lower())
        elif field == "pending_workspace":
            self.handler.resolve_pending_workspace(value)
        elif field == "pending_test":
            self.handler.resolve_pending_test(value)
        elif field == "pending_mcp":
            self.handler.resolve_pending_mcp(value)
        elif field == "pending_tool_import":
            self.handler.resolve_pending_tool_import(value)
        elif field == "pending_knowledge_add":
            self.handler.resolve_pending_knowledge_add(value)
        elif field == "pending_resource_action":
            self.handler.resolve_pending_resource_action(value)
        elif field == "pending_ide":
            self.handler.resolve_pending_ide(value)
        elif field == "pending_object_picker":
            self.handler.resolve_pending_object_picker(value)
        else:
            return False
        self._clear_panel_input()
        return True

    def _resolve_pending_developer_input(self, raw: str) -> bool:
        """Route developer-page pickers and isolated/debug run controls."""
        pending_routes = (
            (self.state.pending_object_picker, "resolve_pending_object_picker"),
            (self.state.pending_node_run, "resolve_pending_node_run"),
            (self.state.pending_workflow_run, "resolve_pending_workflow_run"),
        )
        for pending, resolver_name in pending_routes:
            if not pending:
                continue
            label = self._prompt_label()
            self.stream.add(
                f"{Color.green()}{Style.BOLD}{label} ▸{Style.RESET} {raw}",
                msg_type="command",
                navigable=False,
            )
            self.stream.add("", navigable=False)
            resolver = getattr(self.handler, resolver_name)
            resolver(raw)
            nav = self.stream.navigable_ops()
            self.cursor_msg_idx = nav[-1] if nav else -1
            return True
        return False

    def _prompt_echo(self) -> str:
        return f"{Color.green()}{Style.BOLD}{self._prompt_label()} ▸{Style.RESET}"

    def _requirement_footer_lines(self, width: int) -> list:
        """doc 14 问卷式 Requirement 面板：多题 / Tab 切题 / 单多选 / type anything。"""
        req = self.state.pending_requirement
        qs = req.get("questions", [])
        qi = req.get("q_index", 0)
        title = req.get("title", "Additional information")
        box_w = max(40, min(72, width - 2))
        lines = [f"{Color.cyan()}{Style.BOLD}Requirement ▸ {title}{Style.RESET}"
                 f"    {Style.DIM}Tab next question · {qi + 1}/{len(qs)}{Style.RESET}"]
        for idx, q in enumerate(qs):
            active_q = idx == qi
            qmark = f"{Color.yellow()}▸{Style.RESET}" if active_q else " "
            qtype = "Multiple choice" if q.get("multi") else "Single choice"
            lines.append(f" {qmark} Q{idx + 1} {q.get('q', '')}   {Style.DIM}[{qtype}]{Style.RESET}")
            opts = q.get("options", [])
            sel = q.get("selected", set())
            opt_cursor = q.get("opt_index", 0) if active_q else -1
            for oi, opt in enumerate(opts):
                chosen = oi in sel
                if q.get("multi"):
                    box = f"{Color.green()}☑{Style.RESET}" if chosen else "☐"
                else:
                    box = f"{Color.green()}●{Style.RESET}" if chosen else "○"
                cur = f"{Style.BG_GREEN}{Style.BLACK}›{Style.RESET}" if oi == opt_cursor else " "
                lines.append(f"     {cur}{box} {opt}")
            # type anything 行
            ta_active = active_q and opt_cursor == len(opts)
            ta_cur = f"{Style.BG_GREEN}{Style.BLACK}›{Style.RESET}" if ta_active else " "
            typed = q.get("anything", "")
            ta_show = typed if typed else f"{Style.DIM}type anything…{Style.RESET}"
            lines.append(f"     {ta_cur}＋ {ta_show}")
        lines.append(f"  {Style.DIM}Tab next question · ↑↓ select · Space toggle · Enter type · Submit confirm · Esc pause{Style.RESET}")
        return physical_lines("\n".join(lines))

    def _handle_requirement_key(self, key) -> bool:
        """问卷面板键处理。返回 True 表示已消费。"""
        import readchar
        from .input import line_editor as le
        req = self.state.pending_requirement
        if not req:
            return False
        qs = req.get("questions", [])
        qi = req.get("q_index", 0)
        q = qs[qi] if qs else None
        if q is None:
            return False
        n_choices = len(q.get("options", [])) + 1  # +1 = type anything 行
        # Tab 切题
        if key in ("\t", le.KEY_TAB if hasattr(le, "KEY_TAB") else "\t"):
            req["q_index"] = (qi + 1) % len(qs)
            qs[req["q_index"]].setdefault("opt_index", 0)
            self.render(); return True
        if key in (le.KEY_UP, "k"):
            q["opt_index"] = (q.get("opt_index", 0) - 1) % n_choices
            self.render(); return True
        if key in (le.KEY_DOWN, "j"):
            q["opt_index"] = (q.get("opt_index", 0) + 1) % n_choices
            self.render(); return True
        if key == " ":
            oi = q.get("opt_index", 0)
            if oi < len(q.get("options", [])):
                sel = q.setdefault("selected", set())
                if q.get("multi"):
                    sel.symmetric_difference_update({oi})
                else:
                    q["selected"] = {oi}
            self.render(); return True
        if key in (le.KEY_ENTER, "\n"):
            oi = q.get("opt_index", 0)
            if oi == len(q.get("options", [])):
                # type anything：读一行文本
                txt = self._read_inline_text("＋ ")
                if txt:
                    q["anything"] = txt
                    q.setdefault("selected", set())  # 开放输入不占选项 index
            self.render(); return True
        if key == le.KEY_ESC:
            self.handler.msg(f"{Style.DIM}Requirement paused（Esc）{Style.RESET}")
            self.state.pending_requirement = None
            self.render(); return True
        return False

    def _read_inline_text(self, prompt_prefix: str = "") -> str:
        """在问卷内读一行开放输入（简化：用 line editor 收集直到 Enter）。"""
        import readchar
        from .input import line_editor as le
        buf = ""
        while True:
            try:
                raw = readchar.readkey()
            except Exception:
                break
            k = le.normalize_readchar_key(raw)
            if k in (le.KEY_ENTER, "\n"):
                break
            if k == le.KEY_ESC:
                return ""
            if k in (le.KEY_BACKSPACE, "\x7f", "\b"):
                buf = buf[:-1]
            elif len(k) == 1 and k.isprintable():
                buf += k
        return buf.strip()

    def _picker_footer_lines(self, width: int) -> list:
        """Live-updating picker list for the bottom reserved region."""
        if getattr(self, "canonical", None) is not None and (
                self.canonical.panel is not None or self.canonical.list_page is not None):
            return physical_lines("\n".join(self.canonical.panel_lines(width)))
        if self.state.pending_requirement:
            return self._requirement_footer_lines(width)
        if getattr(self.state, "pending_open", None):
            return self._open_picker_footer_lines(width)
        if self.state.pending_new:
            return self._new_wizard_footer_lines(width)
        for field, title in (
            ("pending_init", "Project initialization"),
            ("pending_delete", "Delete confirmation"),
            ("pending_workspace", "Workspace"),
            ("pending_test", "Test"),
            ("pending_mcp", "MCP"),
            ("pending_tool_import", "Tool import"),
            ("pending_knowledge_add", "Knowledge"),
            ("pending_resource_action", "Resource"),
            ("pending_ide", "IDE configuration"),
        ):
            pending = getattr(self.state, field, None)
            if pending:
                return self._generic_pending_footer_lines(title, pending, width)
        picker = self.state.pending_object_picker
        if not picker:
            return []
        kind = picker.get("kind", "")
        stage = picker.get("stage", "")
        # Name-input stage after choosing "New": prompt for an id, not a list.
        if stage == "new_name":
            label = "Node" if kind == "agent" else "Workflow"
            typed = self.editor.buffer if self.editor else ""
            lines = [
                f"{Color.cyan()}{Style.BOLD}New {label}{Style.RESET}",
                f"  {Style.DIM}New {label} name (snake_case): {Style.RESET}{typed}",
                f"  {Style.DIM}Enter create · Esc cancel{Style.RESET}",
            ]
            return physical_lines("\n".join(lines))
        # Conflict stage (id already exists): Open existing / Rename / Cancel.
        if kind == "object_new_conflict":
            object_id = picker.get("object_id", "")
            idx = picker.get("index", 0)
            opts = [("Open existing", f"Open existing {object_id}"),
                    ("Rename", f"Use {picker.get('renamed_id','')}"),
                    ("Cancel", "Keep the current state")]
            lines = [f"{Color.cyan()}{Style.BOLD}{object_id} already exists{Style.RESET}"]
            for pos, (lab, desc) in enumerate(opts):
                marker = "●" if pos == idx else "○"
                color = Color.green() if pos == idx else Style.DIM
                lines.append(f"  {color}{marker} {lab:<16}{Style.RESET} {Style.DIM}{desc}{Style.RESET}")
            lines.append(f"  {Style.DIM}↑↓ select · Enter confirm · Esc cancel{Style.RESET}")
            return physical_lines("\n".join(lines))
        items = list(picker.get("items") or [])
        include_new = picker.get("include_new", kind != "workflow_agent")
        index = picker.get("index", 0)
        labels = picker.get("labels") or {}
        targets = picker.get("targets") or {}
        title = picker.get("footer_title") or picker.get("label") or {
            "agent": "Open Node",
            "workflow": "Open Workflow",
            "workflow_agent": "Workflow Agent",
        }.get(kind, "Select")

        kind_label = {"agent": "Node", "workflow": "Workflow", "workflow_agent": "Node"}.get(kind, kind.title())
        options = ([f"New {kind_label}"] if include_new else []) + items
        lines = [f"{Color.cyan()}{Style.BOLD}{title}{Style.RESET}"]
        for pos, option in enumerate(options):
            marker = "●" if pos == index else "○"
            color = Color.green() if pos == index else Style.DIM
            if kind == "workflow_agent":
                text = f"{labels.get(option, option):<26} {Style.DIM}node_ref={targets.get(option, option)}{Style.RESET}"
            else:
                text = option
            lines.append(f"  {color}{marker} {text}{Style.RESET}")
        typed = self.editor.buffer.strip() if self.editor else ""
        if include_new and kind in ("agent", "workflow"):
            hint = "↑↓ select · Enter open · type a new id to create · Esc cancel"
        else:
            hint = "↑↓ select · Enter open · Esc cancel"
        lines.append(f"  {Style.DIM}{hint}{Style.RESET}")
        return physical_lines("\n".join(lines))

    def _generic_pending_footer_lines(self, title: str, pending: dict, width: int) -> list:
        """Render non-Run pending state without creating a second prompt."""
        stage = pending.get("stage", "")
        typed = self.editor.buffer if self.editor else ""
        options = []
        if stage in ("template", "init_mode", "mode", "transport"):
            options = {
                "template": ["minimal", "full", "empty"],
                "init_mode": ["versioned", "direct", "readonly"],
                "mode": ["versioned", "direct", "readonly"],
                "transport": ["remote", "stdio"],
            }[stage]
        elif stage == "confirm_overwrite":
            options = ["Keep existing", "Overwrite"]
        elif stage == "delete":
            options = ["Cancel", "Delete"]
        elif stage == "init_nonempty":
            options = ["Cancel", "Continue"]
        elif stage == "conflict":
            options = ["Open existing", "Rename", "Replace", "Cancel"]
        elif stage in ("new_case", "failed"):
            candidates = pending.get("candidates") or []
            options = [str(item.get("id", item)) if isinstance(item, dict) else str(item)
                       for item in candidates]
            if stage == "failed":
                options = options or ["Run failed", "Create new"]
        elif stage == "switch":
            options = [str(item[0]) for item in self.handler._workspace_project_candidates()]
        elif stage == "revert":
            info = self.state.workspaces.get(pending.get("id"), {})
            options = [str(item.get("id", "")) for item in reversed(info.get("snapshots", [])[-6:])]
        elif pending.get("action"):
            options = []
        elif pending.get("options"):
            options = [str(option) for option in pending.get("options", [])]
        if title == "Delete confirmation" and not options:
            options = ["Cancel", "Delete"]
        if options:
            index_key = "index"
            if stage == "execution_mode":
                index_key = "execution_index"
            index = max(0, min(int(pending.get(index_key, 0)), len(options) - 1))
            lines = [f"{Color.cyan()}{Style.BOLD}{title}{Style.RESET}"]
            for pos, option in enumerate(options):
                marker = "●" if pos == index else "○"
                color = Color.green() if pos == index else Style.DIM
                lines.append(f"  {color}{marker} {option}{Style.RESET}")
            lines.append(f"  {Style.DIM}↑↓ select · Enter confirm · Esc cancel{Style.RESET}")
            return physical_lines("\n".join(lines))
        prompt = pending.get("prompt") or pending.get("title") or stage or "value"
        lines = [f"{Color.cyan()}{Style.BOLD}{title}{Style.RESET}",
                 f"  {Style.DIM}{prompt}{Style.RESET}  {typed}",
                 f"  {Style.DIM}Enter confirm · Esc cancel{Style.RESET}"]
        return physical_lines("\n".join(lines))

    def _open_picker_footer_lines(self, width: int) -> list:
        """底部 open picker：列出项目候选，方向键选择、Enter 打开、Esc 取消。"""
        picker = self.state.pending_open or {}
        options = picker.get("options") or []
        index = max(0, min(int(picker.get("index", 0)), len(options) - 1)) if options else 0
        lines = [f"{Color.cyan()}{Style.BOLD}Open project{Style.RESET}"]
        for pos, (_id, label, desc) in enumerate(options):
            marker = "●" if pos == index else "○"
            color = Color.green() if pos == index else Style.DIM
            lines.append(f"  {color}{marker} {label:<32}{Style.RESET} {Style.DIM}{desc}{Style.RESET}")
        lines.append(f"  {Style.DIM}↑↓ select · Enter open · Esc cancel{Style.RESET}")
        return physical_lines("\n".join(lines))

    def _new_wizard_footer_lines(self, width: int) -> list:
        """底部 new wizard 面板：根据 stage 显示 name 输入 / template picker / path 输入 / 覆盖确认。"""
        pending = self.state.pending_new or {}
        stage = pending.get("stage", "")
        typed = self.editor.buffer if self.editor else ""
        if stage == "name":
            lines = [
                f"{Color.cyan()}{Style.BOLD}Project name{Style.RESET}",
                f"  {Style.DIM}Project name (snake-case or kebab-case): {Style.RESET}{typed}",
                f"  {Style.DIM}Enter continue · Esc cancel · Type exit to quit{Style.RESET}",
            ]
            return physical_lines("\n".join(lines))
        if stage == "template":
            opts = [
                ("minimal", "config + trismind/ + test/ + workspace/"),
                ("full", "+ skills/ tools/ prompts/ knowledge/"),
                ("empty", "config + trismind/"),
                ("cancel", "Cancel creation and exit"),
            ]
            index = int(pending.get("index", 1))
            index = max(0, min(index, len(opts) - 1))
            lines = [f"{Color.cyan()}{Style.BOLD}Project template{Style.RESET}"]
            for i, (name, desc) in enumerate(opts):
                marker = "●" if i == index else "○"
                color = Color.green() if i == index else Style.DIM
                lines.append(f"  {color}{marker} {name:<10}{Style.RESET} {Style.DIM}{desc}{Style.RESET}")
            lines.append(f"  {Style.DIM}↑↓ select · Enter confirm · Or type minimal/full/empty{Style.RESET}")
            return physical_lines("\n".join(lines))
        if stage == "path":
            default_path = f"$(pwd)/{pending.get('name','<name>')}"
            lines = [
                f"{Color.cyan()}{Style.BOLD}Project path{Style.RESET}",
                f"  {Style.DIM}Project directory (empty = {default_path}): {Style.RESET}{typed}",
                f"  {Style.DIM}Enter continue · Esc cancel · Type exit to quit{Style.RESET}",
            ]
            return physical_lines("\n".join(lines))
        if stage == "overwrite":
            options = ["Cancel", "Overwrite", "Choose another path"]
            index = max(0, min(int(pending.get("index", 0)), len(options) - 1))
            lines = [
                f"{Color.cyan()}{Style.BOLD}Project path is not empty{Style.RESET}",
                f"  {Style.DIM}Target directory is not empty: {pending.get('path','')}{Style.RESET}",
            ]
            for pos, option in enumerate(options):
                marker = "●" if pos == index else "○"
                color = Color.green() if pos == index else Style.DIM
                lines.append(f"  {color}{marker} {option}{Style.RESET}")
            lines.append(f"  {Style.DIM}↑↓ select · Enter confirm · Esc cancel{Style.RESET}")
            return physical_lines("\n".join(lines))
        if stage == "open":
            options = [("Open now", "Open the project"), ("Stay here", "Stay in the project context")]
            index = max(0, min(int(pending.get("index", 0)), len(options) - 1))
            lines = [
                f"{Color.cyan()}{Style.BOLD}Project created{Style.RESET}",
                f"  {Style.DIM}Project created: {pending.get('name','')}{Style.RESET}",
            ]
            for pos, (option, desc) in enumerate(options):
                marker = "●" if pos == index else "○"
                color = Color.green() if pos == index else Style.DIM
                lines.append(f"  {color}{marker} {option:<12}{Style.RESET} {Style.DIM}{desc}{Style.RESET}")
            lines.append(f"  {Style.DIM}↑↓ select · Enter confirm · Esc cancel{Style.RESET}")
            return physical_lines("\n".join(lines))
        # 兜底：任何未识别 stage 至少显示一行提示，避免"敲了 new 屏幕啥都没有"
        lines = [
            f"{Color.cyan()}{Style.BOLD}Project setup{Style.RESET}",
            f"  {Style.DIM}stage={stage!r} · typed={typed!r}{Style.RESET}",
        ]
        return physical_lines("\n".join(lines))


    # ================================================================
    # Banner
    # ================================================================
    def show_banner(self):
        s = self.stream
        # 启动时重置 run/session 状态，避免上次 turn.completed 后的 waiting_prompt 污染输入角标。
        if self._in_run_scope():
            self.state.run_state = "idle"
            self.state.current_session = None
            self.state.pending_node_run = None
            self.state.pending_workflow_run = None
            self.state.pending_mode = None
            self.state.run_kind = ""
            self.state.run_origin = None
            self.state.current_invocation = None
            self.state.run_structure = "automatic"
            self.state.selected_workflow = None
            self.state.save()
        cwd = Path.cwd().resolve()
        config_path = cwd / "trismind" / "config.yaml"
        # The shell entry point has already resolved the current directory
        # (existing project, or an atomically created minimal project).  Never
        # resurrect a different persisted project, and never auto-create a
        # session/workspace here: chapter 4.3 requires explicit creation.
        if self.state.project_path != str(cwd):
            name = self.handler._metadata_project_name(cwd) if config_path.exists() else (cwd.name or "project")
            self.state.add_project(name, str(cwd), "detected" if config_path.exists() else "pending")
            self.state.current_project = name
            self.state.project_path = str(cwd)
            self.state.current_scope = "project"
            self.state.current_page = "Project"
            self.state.current_session = None
            self.state.current_workspace = None
            self.state.save()
        self.canonical.refresh_scope_state()

        # Transient interaction state must never survive a restart; a stale
        # picker would otherwise capture every keystroke before the canonical
        # command layer sees it.
        for field in self.NON_RUN_PENDING_FIELDS:
            if getattr(self.state, field, None):
                setattr(self.state, field, None)
        for field in ("pending_mode", "pending_requirement", "pending_node_run",
                      "pending_workflow_run", "pending_editor"):
            if getattr(self.state, field, None):
                setattr(self.state, field, None)
        self.state.save()

        migration = self.canonical.offer_migration()
        if migration is not None and self.canonical.panel is None:
            self.canonical.emit(migration)

        if not config_path.exists():
            s.add(f"{Color.yellow()}⚠{Style.RESET} The current directory is not a TrisMind project", navigable=False)
            s.add(f"  {Style.DIM}{cwd}{Style.RESET}", navigable=False)
            s.add("", navigable=False)
            s.add("  Run `trismind` in an empty directory to create a project,", navigable=False)
            s.add("  or open an existing directory containing trismind/config.yaml.", navigable=False)
            s.add("", navigable=False)
        else:
            for line in self._welcome_lines(cwd):
                s.add(line, navigable=False)
        if getattr(self.state, "persistence_error", ""):
            s.add(f"{Color.yellow()}⚠ {self.state.persistence_error}{Style.RESET}", navigable=False)
            s.add("", navigable=False)

    def _welcome_lines(self, cwd: Path) -> list[str]:
        """The opening screen: logo, welcome line, project summary, next steps."""
        logo = [
            "   ████████╗",
            "   ╚══██╔══╝",
            "         ██║",
            "         ██║",
            "         ╚═╝",
        ]
        marks = [
            f"{Color.teal()}{Style.BOLD}{logo[0]}{Style.RESET}",
            f"{Color.sky()}{logo[1]}{Style.RESET}   {Style.BOLD}T R I S M I N D{Style.RESET}",
            f"{Color.sky()}{logo[2]}{Style.RESET}   {Style.DIM}devkit · v{VERSION}{Style.RESET}",
            f"{Color.blue()}{logo[3]}{Style.RESET}   {Style.DIM}local agent development{Style.RESET}",
            f"{Color.blue()}{logo[4]}{Style.RESET}",
        ]
        layout = self.canonical.layout()
        project = self.state.current_project or cwd.name
        abilities = layout.ability_ids()
        nodes = sum(len(layout.node_ids(a)) for a in abilities)
        skills = len(layout.skill_names())
        if self.state.logged_in and self.state.account:
            welcome = (f"{Style.BOLD}Welcome back{Style.RESET}  "
                       f"{Style.DIM}{self.state.account}{Style.RESET}")
        else:
            welcome = (f"{Style.BOLD}Welcome to TrisMind{Style.RESET}  "
                       f"{Style.DIM}run `login` to publish your project{Style.RESET}")

        def plural(count: int, word: str) -> str:
            return f"{count} {word}" if count == 1 else f"{count} {word}s"

        stats = "  ·  ".join([
            plural(len(abilities), "ability"),
            plural(nodes, "node"),
            plural(skills, "skill"),
        ])
        rule = f"{Color.gray()}{Style.DIM}{'─' * 58}{Style.RESET}"
        lines = list(marks)
        lines.append("")
        lines.append(rule)
        lines.append("")
        lines.append(f"  {welcome}")
        lines.append(f"  {Style.DIM}{project}{Style.RESET}  {Color.gray()}·{Style.RESET}  "
                     f"{Style.DIM}{stats}{Style.RESET}")
        lines.append("")
        if not abilities:
            lines.append(f"  {Color.yellow()}This project has no Ability yet.{Style.RESET}")
            lines.append(f"  {Style.DIM}Create one with{Style.RESET} "
                         f"{Color.green()}ability{Style.RESET}")
        else:
            quick = [
                ("ability", "select or create an Ability"),
                ("validate", "check project consistency"),
                ("build", "validate and package"),
                ("run", "start an agent run"),
                ("help", "list commands at this prompt"),
            ]
            lines.append(f"  {Style.DIM}Quick start{Style.RESET}")
            for command, description in quick:
                lines.append(f"  {Color.green()}{command:<10}{Style.RESET}"
                             f"  {Style.DIM}{description}{Style.RESET}")
        lines.append("")
        return lines

    # ================================================================
    # 命令分发
    # ================================================================
    def dispatch(self, raw: str):
        self.viewport_offset = 0
        raw = raw.rstrip("\n")
        # doc 14：问卷面板激活时，"Submit" 提交，其它文本忽略（用面板键作答）
        if self.state.pending_requirement:
            if raw.strip().lower() == "submit":
                self.handler.resolve_requirement()
                nav = self.stream.navigable_ops()
                self.cursor_msg_idx = nav[-1] if nav else -1
            return
        # Non-Run panels own the complete input lifecycle.  Handle this before
        # command history and before the normal command echo so a panel answer
        # cannot become a second command-line interaction.
        if self._panel_owns_input():
            if self.canonical.panel is not None or self.canonical.list_page is not None:
                # Keys are handled in _handle_pending_picker_key; a stray text
                # submission must never become a command.
                return
            self._dispatch_pending_text(raw)
            nav = self.stream.navigable_ops()
            self.cursor_msg_idx = nav[-1] if nav else -1
            return
        if not raw.strip() and self.state.pending_mode:
            self.stream.add(f"{Color.green()}{Style.BOLD}Mode ▸{Style.RESET} ",
                            msg_type="command", navigable=False)
            self.stream.add("", navigable=False)
            self.handler.resolve_pending_mode("")
            nav = self.stream.navigable_ops()
            self.cursor_msg_idx = nav[-1] if nav else -1
            return
        if not raw.strip() and self.pending_wait_block:
            label = self._prompt_label()
            self.stream.add(f"{Color.green()}{Style.BOLD}{label} ▸{Style.RESET} ",
                            msg_type="command", navigable=False)
            self.handler.resolve_wait_block("")
            nav = self.stream.navigable_ops()
            self.cursor_msg_idx = nav[-1] if nav else -1
            return
        if not raw.strip() and self._resolve_pending_developer_input(""):
            return
        if not raw.strip():
            return

        # 保存到命令历史（canonical 只记录被识别的非 Run 命令；Run 层保留本地历史）
        if self._in_run_scope() and raw.strip() and (
                not self.command_history or self.command_history[-1] != raw):
            self.command_history.append(raw)
            if len(self.command_history) > 100:
                self.command_history.pop(0)
        self.history_index = -1  # 重置历史指针

        self.last_input = raw

        # interrupt_choice 待选：K/R/D/C/E 直接处理（§19.4）
        if self.state.run_state == "interrupt_choice":
            self.handle_interrupt_choice(raw)
            return

        # 等待块待答：进入专用页面后由 picker/input 文本回答（§13.4 / §23.13）
        # Isolated Agent questions are stricter than a normal Run: the developer
        # may answer the Agent or explicitly cancel, but cannot escape to another
        # developer command while the invocation is still waiting.
        if self.state.pending_node_run:
            self._resolve_pending_developer_input(raw)
            return

        if self.pending_wait_block and not raw.startswith("/"):
            label = self._prompt_label()
            self.stream.add(f"{Color.green()}{Style.BOLD}{label} ▸{Style.RESET} {raw}",
                            msg_type="command", navigable=False)
            self.handler.resolve_wait_block(raw)
            nav = self.stream.navigable_ops()
            self.cursor_msg_idx = nav[-1] if nav else -1
            return

        if self.pending_plan_action and not raw.startswith("/"):
            label = self._prompt_label()
            self.stream.add(f"{Color.green()}{Style.BOLD}{label} ▸{Style.RESET} {raw}",
                            msg_type="command", navigable=False)
            self.handler.resolve_pending_plan_action(raw)
            nav = self.stream.navigable_ops()
            self.cursor_msg_idx = nav[-1] if nav else -1
            return

        if self.state.pending_mode:
            self.stream.add(f"{Color.green()}{Style.BOLD}Mode ▸{Style.RESET} {raw}",
                            msg_type="command", navigable=False)
            self.stream.add("", navigable=False)
            self.handler.resolve_pending_mode(raw)
            nav = self.stream.navigable_ops()
            self.cursor_msg_idx = nav[-1] if nav else -1
            return

        if not raw.startswith("/") and self._resolve_pending_developer_input(raw):
            return

        prefix = px.detect_prefix(raw)

        # 回显
        self.stream.add(f"{self._prompt_echo()} {raw}",
                        msg_type="command", navigable=False)
        self.stream.add("", navigable=False)

        if prefix == "slash":
            self._dispatch_slash(raw)
        elif self._in_run_scope():
            if prefix in ("at", "bang", "hash"):
                enabled = os.environ.get("TRISMIND_ENABLE_SHELL_PREFIX") == "1"
                if enabled and prefix == "at":
                    self._dispatch_at(raw)
                elif enabled and prefix == "bang":
                    self._dispatch_bang(raw)
                else:
                    from .core.result import OperationResult, ErrorCode
                    self.canonical.emit(OperationResult.failure(
                        ErrorCode.INVALID_INPUT,
                        f"'{raw[0]}' prefix is disabled",
                        remediation=["type the prompt directly",
                                     "set TRISMIND_ENABLE_SHELL_PREFIX=1 to enable the prototype extension"],
                    ))
            else:
                self._dispatch_text(raw)
        else:
            # !/@/# are prototype extensions and are disabled by default.  They
            # may only run when explicitly enabled; arbitrary shell execution
            # must not be reachable from ordinary command input.
            if prefix in ("at", "bang", "hash"):
                enabled = os.environ.get("TRISMIND_ENABLE_SHELL_PREFIX") == "1"
                if enabled and prefix in ("at", "bang"):
                    if prefix == "at":
                        self._dispatch_at(raw)
                    else:
                        self._dispatch_bang(raw)
                    return
                from .core.result import OperationResult, ErrorCode
                self.canonical.emit(OperationResult.failure(
                    ErrorCode.INVALID_INPUT,
                    f"'{raw[0]}' prefix is disabled",
                    remediation=["use a documented command",
                                 "set TRISMIND_ENABLE_SHELL_PREFIX=1 to enable the prototype extension"],
                ))
            else:
                recognized, result = self.canonical.dispatch(raw)
                if recognized and (result is None or result.data.get("__executed__")):
                    self.canonical.record_history(raw)
                self.canonical.emit(result)

        # 命令后把光标移到末尾可导航 OP
        nav = self.stream.navigable_ops()
        self.cursor_msg_idx = nav[-1] if nav else -1

    def _dispatch_slash(self, raw: str):
        parts = raw[1:].split(maxsplit=1)
        name = parts[0]
        args = parts[1] if len(parts) > 1 else ""
        # Editor 页 /normal 是唯一的跨层 slash 例外
        if self.state.current_scope == "page" and self.state.current_page == "Editor" and name == "normal":
            self.handler.cmd_normal(args)
            return
        # 新规则：只有 run 层接受 slash；其它层一律拒并提示裸词写法
        if not self._in_run_scope():
            from .style import Style as _S, Color as _C
            ts = self.handler.ts()
            self.stream.add(
                f"{_C.gray()}{ts}{_S.RESET} {_C.red()}✗{_S.RESET} "
                f"command.blocked  此处不带 /，直接输入 `{name}`"
            )
            self.stream.add("", navigable=False)
            return
        if name not in self.RUN_COMMANDS:
            from .style import Style as _S, Color as _C
            ts = self.handler.ts()
            if name == "run":
                reason = "already in Run scope; type the prompt directly"
            else:
                reason = f"/{name} is not a Run command"
            self.stream.add(
                f"{_C.gray()}{ts}{_S.RESET} {_C.red()}✗{_S.RESET} "
                f"command.blocked  scope=run  command=/{name}  "
                f"{_S.DIM}{reason} · Run commands: /help /mode /artifacts /diff /exit{_S.RESET}")
            self.stream.add("", navigable=False)
            return
        if name == "exit":
            self.canonical.open_run_exit()
            return
        method = getattr(self.handler, f"cmd_{name}", None)
        if method:
            # 作用域检查（§24.1 三层作用域）：在分发前拦截不可用命令
            ok, reason = self._cmd_available(name)
            if not ok:
                from .style import Style as _S, Color as _C
                ts = self.handler.ts()
                if reason == "no project":
                    self.stream.add(
                        f"{_C.gray()}{ts}{_S.RESET} {_C.red()}✗{_S.RESET} "
                        f"No project open  {name} requires a project  "
                        f"{_S.DIM}→ new · open{_S.RESET}")
                elif reason == "needs login":
                    self.stream.add(
                        f"{_C.gray()}{ts}{_S.RESET} {_C.red()}✗{_S.RESET} "
                        f"Not signed in  {name} requires login  "
                        f"{_S.DIM}→ login{_S.RESET}")
                elif reason == "offline":
                    self.stream.add(
                        f"{_C.gray()}{ts}{_S.RESET} {_C.red()}✗{_S.RESET} "
                        f"network.error NETWORK_OFFLINE  {name} requires network  "
                        f"{_S.DIM}try again when the network is available{_S.RESET}")
                elif reason == "run in progress":
                    self.stream.add(
                        f"{_C.gray()}{ts}{_S.RESET} {_C.red()}✗{_S.RESET} "
                        f"Run in progress  {name} not available during run  "
                        f"{_S.DIM}→ /exit{_S.RESET}")
                else:
                    self.stream.add(
                        f"{_C.gray()}{ts}{_S.RESET} {_C.red()}✗{_S.RESET} "
                        f"{name}: {reason}")
                self.stream.add("", navigable=False)
                return
            try:
                method(args)
            except Exception as e:
                self.handler.error(f"Command error: {e}")
        else:
            # 拼写纠错
            suggestion = self.registry.did_you_mean(raw.split()[0])
            if suggestion:
                self.handler.error(f"Unknown command: /{name}",
                                   f"Did you mean: {suggestion}?",
                                   [(suggestion, "use this"), ("help", "list all")])
            else:
                self.handler.error(f"Unknown command: /{name}", "",
                                   [("help", "list all commands")])

    def _dispatch_at(self, raw: str):
        # @ 单独引用：提示用法（@ 通常嵌在 /run 里）
        refs = px.extract_at_references(raw)
        self.handler.info("file.reference")
        for r in refs:
            full = os.path.join(self.state.project_path or os.getcwd(), r)
            exists = "✓" if os.path.exists(full) else "✗ not found"
            self.handler.msg(f"            @{r}  {Style.DIM}{exists}{Style.RESET}")
        self.handler.msg("")
        self.handler.msg(f"{Style.DIM}Tip: use @file in /run to reference a file, for example /run @brief.pdf summarize{Style.RESET}")
        self.handler.msg("")

    def _dispatch_bang(self, raw: str):
        cmd = raw[1:].strip()
        if not cmd:
            self.handler.error("Usage: ! <bash command>")
            return
        self.state.bash_history.append(cmd)
        self.state.save()
        self.handler.info(f"bash  $ {cmd}")
        rc, out, err = px.run_bash(cmd, cwd=self.state.project_path)
        for line in (out or "").splitlines()[:30]:
            self.handler.msg(f"  {line}")
        if err:
            for line in err.splitlines()[:10]:
                self.handler.msg(f"  {Color.red()}{line}{Style.RESET}")
        self.handler.msg(f"  {Style.DIM}exit {rc}{Style.RESET}")
        self.handler.msg("")

    def _dispatch_hash(self, raw: str):
        memo = raw[1:].strip()
        if not memo:
            self.handler.error("Usage: # <memo text>")
            return
        self.state.session_memo.append(memo)
        self.state.save()
        self.handler.ok("memo added to session", [f'"{memo}"',
                        f"total {len(self.state.session_memo)} memo(s)"])

    def _dispatch_page_global(self, raw: str) -> bool:
        """Run documented global commands from any resource page.

        Returns True when the command was consumed. Page-specific commands such
        as Node/Workflow `ide` keep their page semantics; all other pages may
        enter the global Workspace, Session and IDE pages without losing their
        current page, so `exit` returns to the page the user came from.
        """
        if self.state.current_scope != "page":
            return False
        parts = raw.strip().split(maxsplit=1)
        if not parts:
            return False
        name = parts[0].lower()
        args = parts[1] if len(parts) > 1 else ""
        page = self.state.current_page
        if page == "Editor":
            return False
        if name in ("login", "logout"):
            getattr(self.handler, f"cmd_{name}")(args)
            return True
        if name in ("workspace", "session"):
            target = "Workspace" if name == "workspace" else "Session"
            if page == target:
                return False
            self.handler._push_page()
            self.handler._set_page(target)
            getattr(self.handler, f"cmd_{name}")(args)
            return True
        if name == "ide" and page not in ("Node", "Workflow"):
            if page == "IDE":
                return False
            if not args:
                self.handler._push_page()
            self.handler.cmd_ide(args)
            return True
        return False

    def _dispatch_text(self, raw: str):
        if self._dispatch_page_global(raw):
            return
        if self.state.current_scope == "page" and self.state.current_page == "Workspace":
            self.handler.cmd_workspace(raw)
            return
        if self.state.current_scope == "page":
            if self.state.current_page == "Editor":
                if raw.strip() == "/normal":
                    self.handler.cmd_normal("")
                    return
                self.handler.editor_input(raw)
                return
            page = self.state.current_page
            sub = raw.strip()
            if sub == "exit":
                self.handler.navigate_back()
                return
            if sub in ("?", "help"):
                sub = "help"
            command_name = sub.split(maxsplit=1)[0] if sub else "help"
            allowed_page_commands = self.PAGE_COMMANDS.get(page)
            if allowed_page_commands and command_name not in allowed_page_commands:
                self.handler.error(
                    f"{page.lower()}.command.unsupported",
                    f"{command_name} is not available on the {page} page.",
                    [("help", "show commands for this page"), ("exit", "return to project")],
                )
                return
            page_routes = {
                "Prompt": self.handler.cmd_prompt,
                "Knowledge": self.handler.cmd_knowledge,
                "Policy": self.handler.cmd_policy,
                "Skill": self.handler.cmd_skill,
                "Tool": self.handler.cmd_tool,
                "MCP": self.handler._tool_mcp,
                "Node": self.handler.cmd_node,
                "Workflow": self.handler.cmd_workflow,
                "Config": self.handler.cmd_config,
                "Test": self.handler.cmd_test,
                "Session": self.handler.cmd_session,
                "IDE": self.handler.cmd_ide,
            }
            route = page_routes.get(page)
            if route:
                route(sub)
                return
        if raw.strip().lower() == "exit" and self._in_run_scope():
            self.canonical.open_run_exit()
            return
        if self.state.run_state in ("plan_review", "plan_paused") and self.pending_plan:
            self.handler.resolve_plan_panel_action(raw)
            return
        # devkit / project scope：裸词命令派发（新体系里 /xxx 已被拒，非 run 层用裸词）
        if not self._in_run_scope():
            parts = raw.strip().split(maxsplit=1)
            if parts:
                name = parts[0]
                args = parts[1] if len(parts) > 1 else ""
                method = getattr(self.handler, f"cmd_{name}", None)
                if method:
                    ok, reason = self._cmd_available(name)
                    if ok:
                        try:
                            method(args)
                        except Exception as e:
                            self.handler.error(f"Command error: {e}")
                        return
                    from .style import Style as _S, Color as _C
                    ts = self.handler.ts()
                    if reason == "no project":
                        self.stream.add(
                            f"{_C.gray()}{ts}{_S.RESET} {_C.red()}✗{_S.RESET} "
                            f"No project open  {name} requires a project  "
                            f"{_S.DIM}→ new · open{_S.RESET}")
                    elif reason == "needs login":
                        self.stream.add(
                            f"{_C.gray()}{ts}{_S.RESET} {_C.red()}✗{_S.RESET} "
                            f"Not signed in  {name} requires login  "
                            f"{_S.DIM}→ login{_S.RESET}")
                    else:
                        self.stream.add(
                            f"{_C.gray()}{ts}{_S.RESET} {_C.red()}✗{_S.RESET} "
                            f"{name}: {reason}")
                    self.stream.add("", navigable=False)
                    return
        # turn.completed 后等待下一轮：追加 prompt（多轮）。真实执行中不启动嵌套 run。
        if self.state.run_state in ("waiting_prompt", "running"):
            self.handler.append_run_prompt(raw)
        elif self.state.run_state == "executing":
            self.handler.error("Run in progress",
                               "The current step is still running; wait for it to finish before sending another request.",
                               [("/diff", "inspect partial changes"),
                                ("/exit", "exit current run")])
        else:
            self.handler.error("Plain text is not valid here",
                               "Plain text is a follow-up request only in Run; use a command elsewhere (Tab shows available commands).",
                               [("help", "Show commands in the current context")])

    # ================================================================
    # 完成信号（§13.6 / §19.3）
    # ================================================================
    def signal_done(self):
        if self.flash:
            self.flash_until = time.time() + (2.0 if self.flash_kind == "fail" else 1.0)
        # 仅在真实 TTY 下发响铃 / 桌面通知，避免污染 headless 输出
        if sys.stdout.isatty():
            if self.state.bell_on:
                sys.stdout.write(Style.BELL)
            if self.state.notify_on:
                sys.stdout.write(Style.OSC9.format(msg="DevKit: done"))

    def start_file_watcher(self):
        # 原型阶段：文件监听为可选增强，缺 watchdog 时静默跳过
        pass

    # ================================================================
    # Ctrl+C 中断处理（§19.4）
    # ================================================================
    def _handle_run_interrupt(self):
        """Run 进行中 Ctrl+C → 弹选项：Keep/Revert/Diff/Continue/Exit。"""
        self.stream.add(f"{Color.yellow()}{Style.BOLD}⚠ Ctrl+C interrupted{Style.RESET}",
                        navigable=False)
        self.stream.add("", navigable=False)
        self.stream.add(f"  {Color.cyan()}Run interrupted at event_07{Style.RESET}", navigable=False)
        self.stream.add(f"  Workspace state: partial writes detected (3 files)", navigable=False)
        self.stream.add(f"  Trace saved: .trismind/runs/latest/trace.jsonl", navigable=False)
        self.stream.add("", navigable=False)
        self.stream.add(f"    {Color.green()}K{Style.RESET} Keep partial outputs", navigable=False)
        self.stream.add(f"    {Color.red()}R{Style.RESET} Revert files touched in this run", navigable=False)
        self.stream.add(f"    {Color.cyan()}D{Style.RESET} Show diff", navigable=False)
        self.stream.add(f"    {Color.blue()}C{Style.RESET} Continue from event_07", navigable=False)
        self.stream.add(f"    {Color.gray()}E{Style.RESET} Exit run", navigable=False)
        self.stream.add("", navigable=False)
        # 进入中断选择等待
        self.state.run_state = "interrupt_choice"
        self.state.save()

    def handle_interrupt_choice(self, choice: str):
        """处理 Ctrl+C 中断后的选择（K/R/D/C/E）。由 dispatch 路由。"""
        def summary_ref(path):
            if self.state.project_path:
                try:
                    return path.relative_to(self.state.project_path)
                except ValueError:
                    pass
            return path

        choice = choice.strip().upper()
        if choice not in ("K", "R", "D", "C", "E"):
            self.handler.msg(f"{Color.red()}Invalid choice; enter K/R/D/C/E{Style.RESET}")
            self.handler.msg("")
            return
        if choice == "K":
            summary = self.handler._write_plan_context_summary("interrupt_keep")
            self.handler.ok("Keep changes", [
                "Run stopped; artifacts were kept",
                "partial_writes       reports/ai-coding-assistants.md data/pricing.csv evidence/sources.jsonl",
                f"plan_context_summary  {summary_ref(summary)}"])
            self.state.run_state = "idle"
        elif choice == "R":
            summary = self.handler._write_plan_context_summary("interrupt_revert")
            self.handler.info("Revert changes")
            self.handler.msg("            Reverting file changes from this run...")
            self.handler.msg("")
            # 这里应该真实回滚（git restore / 删除 workspace 产物）
            # 原型简化：仅标记
            self.handler.ok("Reverted", [
                "Changes from this run were reverted",
                f"plan_context_summary  {summary_ref(summary)}"])
            self.state.run_state = "idle"
        elif choice == "D":
            self.handler.info("run.diff   interrupted turn")
            self.handler.msg("            base       snapshot before event_07")
            self.handler.msg("            state      partial writes detected")
            self.handler.msg("")
            self.handler.msg("  workspace/output/reports/ai-coding-assistants.md   +42 / -0   partial")
            self.handler.msg("  workspace/output/data/pricing.csv                  +12 / -0   partial")
            self.handler.msg("  workspace/output/evidence/sources.jsonl             +3 / -0   partial")
            self.handler.msg("")
            self.handler.msg(f"{Style.DIM}Choose K/R/D/C/E after inspecting diff.{Style.RESET}")
            self.handler.msg("")
            self.state.run_state = "interrupt_choice"
        elif choice == "C":
            self.handler.info("resume.from_event")
            self.handler.msg("            event      event_07")
            self.handler.msg("            trace      .trismind/runs/latest/trace.jsonl")
            self.handler.msg("            next       continue Waterfall")
            self.handler.msg("")
            self.state.run_state = "executing"
        elif choice == "E":
            self.handler.exit_current_session()
            return
        self.state.save()

    # ================================================================
    # 模式切换（固定布局内直接更新，§2.1）
    # ================================================================
    def _switch_mode(self, target: str):
        """Switch input mode without creating a second redraw path."""
        if self.state.edit_mode == target:
            return
        self.state.edit_mode = target
        self.state.save()

    # ================================================================
    # 渲染
    # ================================================================
    def render(self):
        if self._rendering:
            return
        self._rendering = True
        try:
            self._render_frame()
        finally:
            self._rendering = False

    def _render_frame(self):
        size = shutil.get_terminal_size(fallback=(80, 24))
        width = max(1, size.columns)
        height = max(1, size.lines)
        normal = self.state.edit_mode == "NORMAL"
        # 常驻 Topbar：logo + 产品名 + 项目 + 账号/在线状态（宽度不够时自动省略尾部字段）
        top_lines = physical_lines(render_topbar(self.state, width=width))
        content_lines, message_ranges = self.stream.render_rows(
            cursor_msg_idx=self.cursor_msg_idx,
            normal_mode=normal,
        )
        # A list page takes over the whole content area until Esc; the stream
        # underneath is preserved but not shown.
        full_page = getattr(self, "canonical", None) is not None and self.canonical.list_page is not None
        if full_page:
            page_height = max(8, height - max(1, len(top_lines)) - 1)
            content_lines = physical_lines(
                "\n".join(self.canonical.list_page_lines(width, page_height)))
            message_ranges = {}

        flash = ""
        if self.flash and time.time() < self.flash_until:
            flash = self.flash
        else:
            self.flash = ""
        in_run = self._in_run_scope()
        # doc 14：不再常驻 Run Statusbar。仅在 RUN OK/FAILED 一次性 flash 时占一行。
        if in_run and flash:
            run_status = physical_lines(render_statusbar(
                self.state, width=width, flash=flash, flash_kind=self.flash_kind
            ))
        else:
            run_status = []

        completion_lines = []
        if self.comp_open and self.completions:
            if width >= 16 and height >= 8:
                dropdown = comp.render_dropdown(
                    self.completions,
                    self.comp_index,
                    max_width=max(12, min(68, width)),
                    max_rows=max(1, min(6, height // 4)),
                    indent="",
                )
                completion_lines = physical_lines(dropdown)
            else:
                completion_lines = [f"{Style.DIM}{len(self.completions)} completions{Style.RESET}"]

        if full_page:
            input_line, input_cursor_col = "", 0
            bottom_lines, input_index = [], None
        else:
            input_line, input_cursor_col = self._input_line()
            picker_lines = self._picker_footer_lines(width)
            # doc 14：底部 Todo strip（仅 run scope 且有 todos；node 单跑无 todos 自动隐藏）
            todo_lines = physical_lines(render_todo_strip(self.state, width=width)) \
                if (in_run and getattr(self.state, "run_todos", None)) else []
            # 输入区框线：上下两条 gray 分隔线；下线之下（未开项目时不追加）挂一条项目名条。
            sep = f"{Color.gray()}{'─' * width}{Style.RESET}"
            input_frame_top = [sep]
            input_frame_bottom = [sep]
            if self.state.current_project:
                hint = "↑↓ history · Tab complete · Ctrl+D exit"
                input_frame_bottom.append(
                    f"  {Style.DIM}{hint}{Style.RESET}"
                )
            bottom_lines, input_index = compose_footer(
                run_status,
                input_line,
                completion_lines,
                in_run=in_run,
                picker_lines=picker_lines,
                todo_lines=todo_lines,
                input_frame_top=input_frame_top,
                input_frame_bottom=input_frame_bottom,
                show_input=not self._panel_owns_input(),
            )
        input_row_from_bottom = 0 if input_index is None else (len(bottom_lines) - 1) - input_index

        anchor_line = None
        if normal and self.viewport_offset == 0 and self.cursor_msg_idx in message_ranges:
            anchor_line = message_ranges[self.cursor_msg_idx][0]
        frame = compose_frame(
            top_lines,
            content_lines,
            bottom_lines,
            width=width,
            height=height,
            scroll_offset=self.viewport_offset,
            anchor_line=anchor_line,
            input_cursor_col=input_cursor_col,
            input_row_from_bottom=input_row_from_bottom,
            show_cursor=not self._panel_owns_input(),
        )
        self.last_frame = frame
        sys.stdout.write(frame_to_ansi(frame))
        sys.stdout.flush()

    def _handle_terminal_resize(self, _signum=None, _frame=None):
        """Recompose immediately when the terminal sends SIGWINCH."""
        if self.running:
            self.render()

    def _input_line(self):
        """Return the fixed bottom row and the cursor's visible column."""
        if self._panel_owns_input():
            return "", 0
        if self.state.edit_mode == "INSERT":
            prefix = self._input_prefix()
            line = f"{prefix}{self.editor.buffer}"
            return line, visible_width(prefix) + visible_width(self.editor.buffer[:self.editor.cursor])
        elif self.ex_active:
            prefix = f"{Color.blue()}{Style.BOLD}:{Style.RESET}"
            return f"{prefix}{self.ex_buffer}", visible_width(prefix) + visible_width(self.ex_buffer)
        elif self.search_active:
            match_hint = f"  {Style.DIM}({len(self.search_matches)} matches){Style.RESET}" if self.search_matches else ""
            prefix = f"{Color.cyan()}/{Style.RESET}"
            return f"{prefix}{self.search_buffer}{match_hint}", visible_width(prefix) + visible_width(self.search_buffer)
        line = f"{Color.blue()}{Style.BOLD}-- NORMAL --{Style.RESET}  {Style.DIM}j/k scroll · i INSERT · ? help{Style.RESET}"
        return line, 0

    def _input_prefix(self):
        """Build the context-sensitive prompt prefix for the fixed input row."""
        run_state = self.state.run_state
        if run_state in ("waiting", "waiting_approval", "waiting_user") and self.pending_wait_block:
            return f"{Color.yellow()}⏸ {self._prompt_label()} ▸{Style.RESET} "
        elif run_state == "plan_review":
            return f"{Color.yellow()}⏸ {self._prompt_label()} ▸{Style.RESET} "
        elif run_state == "interrupt_choice":
            return f"{Color.red()}⚡ {self._prompt_label()} ▸{Style.RESET} "
        elif run_state == "executing":
            return f"{Color.blue()}▸ {self._prompt_label()} ▸{Style.RESET} "
        return f"{Color.green()}{Style.BOLD}{self._prompt_label()} ▸{Style.RESET} "

    # ================================================================
    # 补全刷新
    # ================================================================
    def _refresh_completions(self):
        text = self.editor.buffer
        prefix = px.detect_prefix(text)
        if not self._in_run_scope():
            if prefix in ("text", "empty") and text.strip():
                try:
                    self.completions = self.canonical.complete(text)
                except Exception:
                    self.completions = []
            else:
                self.completions = []
            self.comp_open = bool(self.completions)
            self.comp_index = 0
            return
        if prefix == "slash":
            if not self._in_run_scope():
                self.completions = []
                self.comp_open = False
                self.comp_index = 0
                return
            # Check if after space (parameter mode) — also handle path args
            if " " in text:
                parts = text.split(maxsplit=1)
                cmd = parts[0][1:] if parts[0].startswith("/") else ""
                arg = parts[1] if len(parts) > 1 else ""
                # Path-completing commands
                path_cmds = {"edit", "open", "export"}
                if cmd in path_cmds and arg and not arg.startswith("--"):
                    # Trigger file path completion on the argument
                    root = self.state.project_path or os.getcwd()
                    self.completions = px.complete_at_file(
                        arg, root,
                        [tuple(rf) for rf in self.state.recent_files])
                    # Adjust completion to be full command prefix + path
                    from devkit.models import Completion  # type: ignore
                    for c in self.completions:
                        c.text = f"/{cmd} {c.text.lstrip('@')}"
                    self.comp_open = bool(self.completions)
                    self.comp_index = 0
                    return
            self.completions = self.registry.suggest(text)
        elif prefix == "at":
            self.completions = px.complete_at_file(
                text[1:], self.state.project_path or os.getcwd(),
                [tuple(rf) for rf in self.state.recent_files])
        elif prefix == "bang":
            self.completions = px.complete_bash_history(text[1:])
        else:
            self.completions = []
        self.comp_open = bool(self.completions)
        self.comp_index = 0

    # ================================================================
    # 主循环
    # ================================================================
    def run(self):
        self.show_banner()
        mouse_on = "\033[?1000h\033[?1006h"
        mouse_off = "\033[?1006l\033[?1000l"
        try:
            previous_sigwinch = None
            if sys.stdout.isatty():
                sys.stdout.write("\033[?1049h\033[2J\033[H" + mouse_on + Style.HIDE_CURSOR)
                sys.stdout.flush()
                if hasattr(signal, "SIGWINCH"):
                    previous_sigwinch = signal.getsignal(signal.SIGWINCH)
                    signal.signal(signal.SIGWINCH, self._handle_terminal_resize)
            with TerminalInput(sys.stdin) as terminal_input:
                while self.running:
                    self.render()
                    if self.state.edit_mode == "INSERT":
                        self._insert_loop(terminal_input)
                    else:
                        self._normal_loop(terminal_input)
        except (KeyboardInterrupt, SystemExit):
            pass
        finally:
            if sys.stdout.isatty() and previous_sigwinch is not None:
                signal.signal(signal.SIGWINCH, previous_sigwinch)
            if sys.stdout.isatty():
                sys.stdout.write(mouse_off + Style.SHOW_CURSOR + "\033[?1049l")
                sys.stdout.flush()
            else:
                print()
            print(f"{Style.DIM}Goodbye!{Style.RESET}")

    def _insert_loop(self, readchar):
        raw = readchar.readkey()
        key = le.normalize_readchar_key(raw)

        # doc 14：问卷面板拦截方向/Tab/Space/Enter/Esc（Submit 走文本提交）
        if self.state.pending_requirement and not self.editor.buffer.strip():
            if self._handle_requirement_key(key):
                return

        if self._handle_pending_picker_key(key):
            return

        # Enter on an open suggestion executes the selected command candidate;
        # Tab only inserts it.  This is the documented interaction contract.
        if self.comp_open and self.completions and key in (le.KEY_ENTER, "\n"):
            chosen = self.completions[self.comp_index]
            self._accept_completion(execute=(chosen.kind == "command"))
            return

        act = le.process_key(self.editor, key, now=time.time(),
                             completion_open=self.comp_open)

        if act.kind == "submit":
            text = act.text
            le.set_text(self.editor, "")
            self.comp_open = False
            self.dispatch(text)
        elif act.kind == "complete":
            if self.comp_open and self.completions:
                self._accept_completion()
            else:
                self._refresh_completions()
        elif act.kind == "nav_down":
            if self.comp_open:
                self.comp_index = (self.comp_index + 1) % len(self.completions)
            else:
                if self._in_run_scope():
                    if self.history_index > 0:
                        self.history_index -= 1
                        le.set_text(self.editor, self.command_history[self.history_index])
                    elif self.history_index == 0:
                        self.history_index = -1
                        le.set_text(self.editor, "")
                else:
                    le.set_text(self.editor, self.canonical.history_next())
        elif act.kind == "nav_up":
            if self.comp_open:
                self.comp_index = (self.comp_index - 1) % len(self.completions)
            else:
                if self._in_run_scope():
                    if self.history_index == -1 and self.command_history:
                        self.history_index = len(self.command_history) - 1
                        le.set_text(self.editor, self.command_history[self.history_index])
                    elif self.history_index > 0:
                        self.history_index -= 1
                        le.set_text(self.editor, self.command_history[self.history_index])
                else:
                    le.set_text(self.editor, self.canonical.history_previous(self.editor.buffer))
        elif act.kind == "scroll_up":
            self._scroll_viewport(+1)
        elif act.kind == "scroll_down":
            self._scroll_viewport(-1)
        elif act.kind == "wheel_up":
            self._scroll_viewport_lines(+3)
        elif act.kind == "wheel_down":
            self._scroll_viewport_lines(-3)
        elif act.kind == "cancel":
            self.comp_open = False
            self.completions = []
        elif act.kind == "to_normal":
            self._switch_mode("NORMAL")
            nav = self.stream.navigable_ops()
            plan_idx = self._latest_editable_plan_index()
            self.cursor_msg_idx = plan_idx if plan_idx is not None else (nav[-1] if nav else -1)
        elif act.kind == "recall":
            le.set_text(self.editor, self.last_input)
        elif act.kind == "interrupt":
            # Ctrl+C 中断处理（§19.4）
            if self.state.run_state == "executing":
                self._handle_run_interrupt()
            else:
                le.set_text(self.editor, "")
                self.comp_open = False
        elif act.kind == "eof":
            self.running = False
        elif act.kind == "clear_screen":
            # Ctrl+L: 清屏重绘
            self.render()
        elif key == " ":
            # Space is literal input, never a completion trigger.
            self.comp_open = False
            self.completions = []
        else:
            # 普通编辑：刷新补全
            self._refresh_completions()

    def _handle_pending_picker_key(self, key: str) -> bool:
        # Canonical panels (select / input / confirm) own input before any
        # legacy pending state or the line editor.
        if self.canonical.panel is not None or self.canonical.list_page is not None:
            result = self.canonical.panel_key(key)
            if result is not None:
                self.canonical.emit(result)
            self.comp_open = False
            self.completions = []
            nav = self.stream.navigable_ops()
            self.cursor_msg_idx = nav[-1] if nav else -1
            return True
        # All non-Run panels consume printable input, backspace, navigation,
        # Enter and Esc here.  The normal line editor must never see these keys.
        panel_field = self._pending_panel_field()
        if panel_field:
            if key == le.KEY_UP:
                self._dispatch_pending_text("up")
                return True
            if key == le.KEY_DOWN:
                self._dispatch_pending_text("down")
                return True
            if key == le.KEY_ESC:
                self._dispatch_pending_text("esc")
                return True
            if key == le.KEY_CTRL_C and self.state.pending_new:
                self._dispatch_pending_text("esc")
                return True
            if key in (le.KEY_ENTER, "\n"):
                value = self.editor.buffer or "enter"
                self._dispatch_pending_text(value)
                return True
            if key in (le.KEY_BACKSPACE, "\x7f", "\b"):
                le.set_text(self.editor, self.editor.buffer[:-1])
                return True
            if isinstance(key, str) and len(key) == 1 and key.isprintable():
                le.set_text(self.editor, self.editor.buffer + key)
                return True
            return True

        picker_stages = {
            "new": {"name", "path", "template"},
            "init": {"template", "confirm_overwrite"},
            "workspace": {"init_mode", "mode", "switch", "revert"},
            "test": {"new_case", "failed"},
            "mcp": {"transport"},
            "tool_import": {"conflict"},
            "knowledge_add": {"conflict"},
            "object": {"picker", "object_new_conflict"},
            "workflow_run": {"execution_mode"},
        }
        pending_kind = ""
        pending_stage = ""
        if self.state.pending_new:
            pending_kind = "new"
            pending_stage = self.state.pending_new.get("stage", "")
        elif self.state.pending_init:
            pending_kind = "init"
            pending_stage = self.state.pending_init.get("stage", "")
        elif self.state.pending_workspace:
            pending_kind = "workspace"
            pending_stage = self.state.pending_workspace.get("stage", "")
        elif self.state.pending_test:
            pending_kind = "test"
            pending_stage = self.state.pending_test.get("stage", "")
        elif self.state.pending_mcp:
            pending_kind = "mcp"
            pending_stage = self.state.pending_mcp.get("stage", "")
        elif self.state.pending_tool_import:
            pending_kind = "tool_import"
            pending_stage = self.state.pending_tool_import.get("stage", "")
        elif self.state.pending_knowledge_add:
            pending_kind = "knowledge_add"
            pending_stage = self.state.pending_knowledge_add.get("stage", "")
        elif self.state.pending_object_picker:
            pending_kind = "object"
            picker_stage = self.state.pending_object_picker.get("stage", "")
            if picker_stage == "new_name":
                # Name-input stage: let normal line editing + submit handle it;
                # only intercept Esc to cancel back to the list.
                if key == le.KEY_ESC:
                    self.handler.resolve_pending_object_picker("esc")
                    return True
                return False
            pending_stage = "object_new_conflict" if self.state.pending_object_picker.get("kind") == "object_new_conflict" else "picker"
        elif self.state.pending_workflow_run:
            pending_kind = "workflow_run"
            pending_stage = self.state.pending_workflow_run.get("stage", "")
        if not pending_kind or pending_stage not in picker_stages.get(pending_kind, set()):
            return False

        typed_text = self.editor.buffer.strip()
        picker_input = None
        if key == le.KEY_UP:
            picker_input = "up"
        elif key == le.KEY_DOWN:
            picker_input = "down"
        elif key in (le.KEY_ENTER, "\n"):
            if typed_text:
                return False
            picker_input = ""
        elif key == le.KEY_ESC:
            picker_input = "esc"

        if picker_input is None:
            return False

        if pending_kind == "new":
            self.handler.resolve_pending_new(picker_input)
        elif pending_kind == "init":
            self.handler.resolve_pending_init(picker_input)
        elif pending_kind == "workspace":
            self.handler.resolve_pending_workspace(picker_input)
        elif pending_kind == "object":
            # Navigation is reflected live in the footer picker; don't spam the
            # stream on every arrow press. Only echo terminal actions.
            if picker_input not in ("up", "down", "j", "k"):
                label = self._prompt_label()
                self.stream.add(f"{Color.green()}{Style.BOLD}{label} ▸{Style.RESET} {picker_input or 'Enter'}",
                                msg_type="command", navigable=False)
                self.stream.add("", navigable=False)
            self.handler.resolve_pending_object_picker(picker_input)
        elif pending_kind == "workflow_run":
            label = self._prompt_label()
            self.stream.add(f"{Color.green()}{Style.BOLD}{label} ▸{Style.RESET} {picker_input or 'Enter'}",
                            msg_type="command", navigable=False)
            self.stream.add("", navigable=False)
            self.handler.resolve_pending_workflow_run(picker_input)
        else:
            if pending_kind == "mcp":
                self.handler.resolve_pending_mcp(picker_input)
                le.set_text(self.editor, "")
                self.comp_open = False
                nav = self.stream.navigable_ops()
                self.cursor_msg_idx = nav[-1] if nav else -1
                return True
            if pending_kind == "tool_import":
                self.handler.resolve_pending_tool_import(picker_input)
                le.set_text(self.editor, "")
                self.comp_open = False
                nav = self.stream.navigable_ops()
                self.cursor_msg_idx = nav[-1] if nav else -1
                return True
            if pending_kind == "knowledge_add":
                self.handler.resolve_pending_knowledge_add(picker_input)
                le.set_text(self.editor, "")
                self.comp_open = False
                nav = self.stream.navigable_ops()
                self.cursor_msg_idx = nav[-1] if nav else -1
                return True
            self.handler.resolve_pending_test(picker_input)

        le.set_text(self.editor, "")
        self.comp_open = False
        self.completions = []
        nav = self.stream.navigable_ops()
        self.cursor_msg_idx = nav[-1] if nav else -1
        return True

    def _accept_completion(self, execute: bool = False):
        chosen = self.completions[self.comp_index]
        text = chosen.text
        if chosen.kind == "command":
            text = chosen.text + " "
        elif chosen.kind == "param":
            # Replace the token being edited and keep exactly one separator.
            parts = self.editor.buffer.split()
            base = " ".join(parts[:-1]) if not self.editor.buffer.endswith(" ") else self.editor.buffer.rstrip()
            # Directory completions must not gain a trailing space, otherwise
            # the next Tab can no longer descend into the directory.
            suffix = "" if chosen.text.endswith("/") else " "
            text = f"{base} {chosen.text}{suffix}"
        elif chosen.kind in ("file", "bash"):
            text = chosen.text
            if chosen.text.endswith("/"):
                text = chosen.text
        le.set_text(self.editor, text)
        self.comp_open = False
        self.completions = []
        if execute and chosen.kind == "command":
            command = text.strip()
            le.set_text(self.editor, "")
            self.dispatch(command)

    def _normal_loop(self, readchar):
        # ex 命令行激活时，先处理 ex 输入
        if self.ex_active:
            self._ex_input(readchar)
            return

        # 搜索模式激活时，先处理搜索输入
        if self.search_active:
            self._search_input(readchar)
            return

        raw = readchar.readkey()
        key = le.normalize_readchar_key(raw)
        nav = self.stream.navigable_ops()

        if self._handle_plan_normal_key(key):
            return

        if key == "i" or key == "a":
            self._switch_mode("INSERT")
        elif key in ("j", le.KEY_DOWN):
            self._move_cursor(nav, +1)
        elif key in ("k", le.KEY_UP):
            self._move_cursor(nav, -1)
        elif key == le.KEY_PAGE_UP:
            self._scroll_viewport(+1)
        elif key == le.KEY_PAGE_DOWN:
            self._scroll_viewport(-1)
        elif key == le.KEY_WHEEL_UP:
            self._scroll_viewport_lines(+3)
        elif key == le.KEY_WHEEL_DOWN:
            self._scroll_viewport_lines(-3)
        elif key == "g":
            # gg：顶部（简化为单 g）
            if nav:
                self.cursor_msg_idx = nav[0]
        elif key == "G":
            if nav:
                self.cursor_msg_idx = nav[-1]
        elif key in (le.KEY_ENTER, "\n", "o"):
            self._toggle_expand()
        elif key == "c":
            self._set_expand(False)
        elif key in ("1", "2", "3", "4", "5", "6"):
            self._fold_depth(int(key))
        elif key == "z":
            # za：递归展/折子树（Vim fold）
            try:
                second = le.normalize_readchar_key(readchar.readkey())
            except Exception:
                second = ""
            if second == "a":
                self._toggle_subtree()
            elif second == "o":
                self._set_expand(True)
            elif second == "c":
                self._set_expand(False)
        elif key == le.KEY_ESC:
            self._set_expand(False)
            self._switch_mode("INSERT")
        elif key == "E":
            self.handler.jump_error(+1)
        elif key == "\x05":
            self.handler.jump_error(-1)
        elif key == "W":
            self._jump(self.stream.warning_ops(), +1)
        elif key == "T":
            self.handler._ex_open_trace()
        elif key == ":":
            # 进入 ex 命令行
            self.ex_active = True
            self.ex_buffer = ""
        elif key == "/":
            # 进入 /pattern 搜索（§3.4）
            self.search_active = True
            self.search_buffer = ""
            self.search_matches = []
        elif key == "n":
            # 下一个匹配
            if self.search_matches:
                self.search_match_idx = (self.search_match_idx + 1) % len(self.search_matches)
                self.cursor_msg_idx = self.search_matches[self.search_match_idx]
        elif key == "N":
            # 上一个匹配
            if self.search_matches:
                self.search_match_idx = (self.search_match_idx - 1) % len(self.search_matches)
                self.cursor_msg_idx = self.search_matches[self.search_match_idx]
        elif key == "?":
            self._show_cheatsheet()
        elif key == "q":
            self.running = False

    def _current_plan_message(self):
        if 0 <= self.cursor_msg_idx < len(self.stream.messages):
            m = self.stream.messages[self.cursor_msg_idx]
            if m.plan and m.plan.control == "editable" and self.state.run_state == "plan_review":
                return m
        return None

    def _latest_editable_plan_index(self):
        if self.state.run_state != "plan_review":
            return None
        for i in range(len(self.stream.messages) - 1, -1, -1):
            m = self.stream.messages[i]
            if m.plan and m.plan.control == "editable":
                return i
        return None

    def _handle_plan_normal_key(self, key: str) -> bool:
        plan_keys = {"j", "k", le.KEY_DOWN, le.KEY_UP, "e", "s", "c",
                     le.KEY_ENTER, "\n", "o", "i", "a", "d", "p"}
        if key in plan_keys and not self._current_plan_message():
            if 0 <= self.cursor_msg_idx < len(self.stream.messages):
                current = self.stream.messages[self.cursor_msg_idx]
                if current.op:
                    return False
            plan_idx = self._latest_editable_plan_index()
            if plan_idx is not None:
                self.cursor_msg_idx = plan_idx
        m = self._current_plan_message()
        if not m:
            self.normal_pending_key = ""
            return False
        plan = m.plan
        if not plan.steps:
            return False

        if key in ("j", le.KEY_DOWN):
            plan.selected_step = min(len(plan.steps), plan.selected_step + 1)
            return True
        if key in ("k", le.KEY_UP):
            plan.selected_step = max(1, plan.selected_step - 1)
            return True
        if key == "e":
            self.handler.resolve_plan_panel_action("e")
            return True
        if key == "s":
            self.handler.resolve_plan_panel_action("s")
            return True
        if key == "c":
            self.handler.resolve_plan_panel_action("c")
            return True
        if key in (le.KEY_ENTER, "\n", "o", "i", "a", "d", "p"):
            self.handler.error("plan.action.removed",
                               "Editable plan review only supports confirmation, Other information, and Editor changes before approval.",
                               [("Other information", "revise by conversation"),
                                ("e", "edit plan in Editor"),
                                ("Start execution", "approve plan")])
            return True
        return False

    def _ex_input(self, readchar):
        """NORMAL 模式 ex 命令行的逐字符输入。"""
        raw = readchar.readkey()
        key = le.normalize_readchar_key(raw)
        if key in (le.KEY_ENTER, "\n"):
            cmd = self.ex_buffer
            self.ex_active = False
            self.ex_buffer = ""
            if cmd.strip():
                # 回显
                self.stream.add(f"{Color.blue()}{Style.BOLD}:{Style.RESET}{cmd}",
                                navigable=False)
                self.handler.cmd_ex(cmd)
            nav = self.stream.navigable_ops()
            self.cursor_msg_idx = nav[-1] if nav else self.cursor_msg_idx
        elif key == le.KEY_ESC:
            self.ex_active = False
            self.ex_buffer = ""
        elif key == le.KEY_BACKSPACE:
            if self.ex_buffer:
                self.ex_buffer = self.ex_buffer[:-1]
            else:
                self.ex_active = False
        elif len(key) == 1 and key.isprintable():
            self.ex_buffer += key

    def _search_input(self, readchar):
        """NORMAL 模式 /pattern 搜索的逐字符输入（§3.4）。"""
        raw = readchar.readkey()
        key = le.normalize_readchar_key(raw)
        if key in (le.KEY_ENTER, "\n"):
            self.search_active = False
            # 执行搜索
            pattern = self.search_buffer.strip()
            if pattern:
                self._do_search(pattern)
        elif key == le.KEY_ESC:
            self.search_active = False
            self.search_buffer = ""
        elif key == le.KEY_BACKSPACE:
            if self.search_buffer:
                self.search_buffer = self.search_buffer[:-1]
                # 实时搜索（每次退格重新搜索）
                if self.search_buffer:
                    self._do_search(self.search_buffer, quiet=True)
            else:
                self.search_active = False
        elif len(key) == 1 and key.isprintable():
            self.search_buffer += key
            # 实时增量搜索
            self._do_search(self.search_buffer, quiet=True)

    def _do_search(self, pattern: str, quiet: bool = False):
        """在 stream 消息中搜索 pattern（§3.4 / §18.2）。"""
        from .style import strip_ansi
        pattern_lower = pattern.lower()
        self.search_matches = []
        for i, m in enumerate(self.stream.messages):
            text = ""
            if m.op:
                text = f"{m.op.label} {m.op.summary} {m.op.op_type}"
            elif m.text:
                text = m.text
            if pattern_lower in strip_ansi(text).lower():
                self.search_matches.append(i)
        if self.search_matches:
            self.search_match_idx = 0
            self.cursor_msg_idx = self.search_matches[0]
            if not quiet:
                self.handler.msg(
                    f"{Style.DIM}/{pattern}  ({len(self.search_matches)} matches)  n/N navigate{Style.RESET}")
        elif not quiet:
            self.handler.msg(f"{Style.DIM}/{pattern}  No matches{Style.RESET}")

    def _move_cursor(self, nav, delta):
        if not nav:
            return
        self.viewport_offset = 0
        if self.cursor_msg_idx not in nav:
            self.cursor_msg_idx = nav[-1]
            return
        pos = nav.index(self.cursor_msg_idx)
        pos = max(0, min(len(nav) - 1, pos + delta))
        self.cursor_msg_idx = nav[pos]

    def _scroll_viewport(self, pages: int):
        """Move the content viewport by roughly one page while keeping chrome fixed."""
        page = 5
        if self.last_frame is not None:
            page = max(1, len(self.last_frame.content_lines) - 1)
        self._scroll_viewport_lines(pages * page)

    def _scroll_viewport_lines(self, delta: int):
        """Scroll Stream rows, clamped like Claude Code's ScrollBox."""
        rows, _ = self.stream.render_rows(
            cursor_msg_idx=self.cursor_msg_idx,
            normal_mode=self.state.edit_mode == "NORMAL",
        )
        viewport = len(self.last_frame.content_lines) if self.last_frame is not None else 1
        max_offset = max(0, len(rows) - max(1, viewport))
        self.viewport_offset = max(0, min(max_offset, self.viewport_offset + delta))
        if delta < 0 and self.viewport_offset == 0:
            nav = self.stream.navigable_ops()
            if nav:
                self.cursor_msg_idx = nav[-1]

    def _toggle_expand(self):
        """Enter/o：step/node 展/折子节点；op 展/折自身 sections（doc 14）。"""
        if 0 <= self.cursor_msg_idx < len(self.stream.messages):
            m = self.stream.messages[self.cursor_msg_idx]
            if not m.op:
                return
            if m.op.kind in ("step", "node"):
                m.op.collapsed = not m.op.collapsed
            elif m.op.sections:
                m.op.expanded = not m.op.expanded
            self.render()

    def _set_expand(self, value):
        """c/Esc：折叠。step/node 收起子节点；op 收起自身 sections。"""
        if 0 <= self.cursor_msg_idx < len(self.stream.messages):
            m = self.stream.messages[self.cursor_msg_idx]
            if not m.op:
                return
            if m.op.kind in ("step", "node"):
                m.op.collapsed = (not value)  # value=False → collapsed=True
            else:
                m.op.expanded = value
            self.render()

    def _fold_depth(self, depth: int):
        """数字键 1-6：把整棵树压/展到指定层级（1=step,2=node,3=op）。"""
        self.stream.set_collapsed_by_depth(depth)
        # 光标收敛到最近可见项，避免落在被折叠隐藏的节点上
        nav = self.stream.navigable_ops()
        if nav and self.cursor_msg_idx not in nav:
            visible_before = [i for i in nav if i <= self.cursor_msg_idx]
            self.cursor_msg_idx = visible_before[-1] if visible_before else nav[0]
        self.render()

    def _toggle_subtree(self):
        """za：递归展/折当前 step/node 的整棵子树。"""
        if not (0 <= self.cursor_msg_idx < len(self.stream.messages)):
            return
        m = self.stream.messages[self.cursor_msg_idx]
        if m.op and m.op.kind in ("step", "node"):
            m.op.collapsed = not m.op.collapsed
            self.render()

    def _jump(self, indices, direction):
        if not indices:
            self.handler.msg(f"{Style.DIM}No matches found{Style.RESET}")
            return
        if direction > 0:
            nxt = next((i for i in indices if i > self.cursor_msg_idx), indices[0])
        else:
            nxt = next((i for i in reversed(indices) if i < self.cursor_msg_idx), indices[-1])
        self.cursor_msg_idx = nxt
        # 自动展开当前错误/警告 OP
        if 0 <= nxt < len(self.stream.messages):
            m = self.stream.messages[nxt]
            if m.op and m.op.sections:
                m.op.expanded = True
                self.render()

    def _show_cheatsheet(self):
        """§3.4 键位 cheat-sheet — 完整版。"""
        tw = 60
        sep = f"{Color.gray()}{'─' * tw}{Style.RESET}"
        items = [
            (f"{Color.cyan()}{Style.BOLD}NORMAL mode keys{Style.RESET}", None),
            ("", None),
            ("Navigation", [
                ("j / ↓", "Next item"),
                ("k / ↑", "Previous item"),
                ("gg / G", "Top / bottom"),
            ]),
            ("Expand and collapse", [
                ("Enter / o", "Expand the current OP"),
                ("c", "Collapse the current OP"),
                ("Esc", "Collapse and return to INSERT"),
            ]),
            ("Editable plan", [
                ("j / k", "Select a plan step"),
                ("e", "Open plan.yaml in the editor"),
                ("Start execution", "Show s/c after plan confirmation"),
                ("s / c", "Step / continue from the current step"),
            ]),
            ("Jump", [
                ("E", "Next error OP"),
                ("W", "Next warning OP"),
                ("T", "Open the current OP trace reference"),
            ]),
            ("Search", [
                ("/pattern", "Incrementally search the stream"),
                ("n / N", "Next / previous match"),
            ]),
            ("Ex commands (: prefix)", [
                (":w <path>", "Export the trace as JSON"),
                (":diff", "Show the file diff"),
                (":q", "Return to INSERT mode"),
                (":next-error", "Same as E"),
                (":open-trace", "Same as T"),
            ]),
            ("Other", [
                ("?", "Show this help"),
                ("i / a", "Return to INSERT mode"),
            ]),
        ]
        self.stream.add(sep, navigable=False)
        for section, keys in items:
            if keys is None:
                self.stream.add(f"  {section}", navigable=False)
                continue
            if section:
                self.stream.add(f"  {Color.cyan()}{section}{Style.RESET}", navigable=False)
            for key, desc in keys:
                k_w = 16
                self.stream.add(
                    f"    {Color.green()}{key:<{k_w}}{Style.RESET}  {Style.DIM}{desc}{Style.RESET}",
                    navigable=False)
        self.stream.add(sep, navigable=False)
        self.stream.add("", navigable=False)


def main():
    app = DevKitApp()
    app.run()


if __name__ == "__main__":
    main()
