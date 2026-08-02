"""DevKit 主应用与事件循环。

INSERT 模式：readchar 逐字符 → 行编辑器 → 实时补全下拉 → 提交时按前缀分发
NORMAL 模式：readchar 单键 → 导航 / 展开折叠 / 跳错误
"""

import os
import shutil
import signal
import sys
import time

from .state import AppState
from .style import Style, Color, visible_width
from .ui.stream import Stream
from .ui.topbar import render_topbar
from .ui.statusbar import render_statusbar
from .ui.layout import compose_footer, compose_frame, frame_to_ansi, physical_lines
from .ui import completion as comp
from .input import line_editor as le
from .input import prefixes as px
from .input.terminal import TerminalInput
from .commands.handlers import Handler
from . import VERSION


class DevKitApp:
    RUN_STATES = {
        "waiting_prompt", "running", "executing", "waiting", "waiting_approval",
        "waiting_user", "plan_review", "plan_paused", "interrupt_choice",
    }
    RUN_COMMANDS = {"help", "mode", "artifacts", "diff", "exit"}

    def __init__(self):
        self.state = AppState.load()
        # Prototype sessions should start online by default. Offline behavior is
        # still available when tests or manual flows explicitly set state.online.
        self.state.online = True
        self.state.save()
        self.stream = Stream()
        self.handler = Handler(self)
        self.registry = comp.CommandRegistry(self._cmd_available)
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
        global_cmds = {"help", "version", "upgrade", "login", "logout", "exit"}
        devkit_cmds = global_cmds | {"new", "open", "delete", "workspace"}
        project_cmds = {"help", "exit"} | {
            "init", "validate", "edit", "config", "sync", "build",
            "knowledge", "skill", "tool", "prompt", "policy", "workspace",
            "session", "sessions", "test", "run", "submit", "review",
            "agent", "workflow",
        }
        page_cmds = project_cmds
        run_cmds = self.RUN_COMMANDS

        # 登录检查
        login_required = {"submit", "review", "usage", "quota", "cost"}
        online_required = {"submit", "review"}

        if self._in_run_scope():
            allowed = run_cmds
            scope_reason = "run in progress"
        elif self.state.current_scope == "page":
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
        if self.state.pending_object_picker:
            picker = self.state.pending_object_picker
            if picker.get("label"):
                return picker["label"]
            return {
                "agent": "Agent",
                "workflow": "Workflow",
                "workflow_agent": "Workflow Agent",
            }.get(picker.get("kind", ""), "Select")
        if self.state.pending_agent_run:
            invocation = self.state.current_invocation or self.state.current_agent or "tmp"
            return f"agent-run:{invocation}"
        if self.state.pending_workflow_run:
            pending = self.state.pending_workflow_run
            if pending.get("label"):
                return pending["label"]
            if pending.get("stage") == "execution_mode":
                return "Execution control"
            if pending.get("stage") == "waiting_prompt" and self.state.current_session:
                return f"run:{self.state.current_session}"
            if pending.get("stage") == "debug":
                return "Step debug"
            return "Workflow Debug"
        if self.state.pending_new:
            return "New project"
        if self.state.pending_init:
            return "Init project"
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
                    return f"Workspace({current})"
            return "Workspace"
        if self._in_run_scope() and self.state.current_session:
            return f"run:{self.state.current_session}"
        if self.state.current_scope == "page" and self.state.current_page and self.state.current_page != "Project":
            owner = self.state.resource_owner or {}
            owner_agent = owner.get("agent")
            if owner_agent and self.state.current_page in ("Skill", "Tool", "Knowledge"):
                return f"Agent {self.state.current_page}({owner_agent})"
            if self.state.current_page == "Agent" and self.state.current_agent:
                return f"Agent({self.state.current_agent})"
            if self.state.current_page == "Workflow" and self.state.current_workflow:
                return f"Workflow({self.state.current_workflow})"
            if self.state.current_page == "Workspace":
                ws_id = self.state.current_workspace
                info = self.state.workspaces.get(ws_id, {}) if ws_id else {}
                if info.get("mode", self.state.workspace_mode) == "versioned":
                    snapshots = info.get("snapshots", [])
                    current = info.get("current_snapshot") or (snapshots[-1].get("id") if snapshots else "")
                    if current:
                        return f"Workspace({current})"
            return self.state.current_page
        return self.state.current_project or "devkit"

    def _resolve_pending_developer_input(self, raw: str) -> bool:
        """Route developer-page pickers and isolated/debug run controls."""
        pending_routes = (
            (self.state.pending_object_picker, "resolve_pending_object_picker"),
            (self.state.pending_agent_run, "resolve_pending_agent_run"),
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

    # ================================================================
    # Banner
    # ================================================================
    def show_banner(self):
        s = self.stream
        # 启动时重置 run/session 状态，避免上次 turn.completed 后的 waiting_prompt 污染输入角标。
        if self._in_run_scope():
            self.state.run_state = "idle"
            self.state.current_session = None
            self.state.pending_agent_run = None
            self.state.pending_workflow_run = None
            self.state.pending_mode = None
            self.state.run_kind = ""
            self.state.run_origin = None
            self.state.current_invocation = None
            self.state.run_structure = "automatic"
            self.state.selected_workflow = None
            self.state.save()
        if not self.state.current_project and os.path.exists(os.path.join(os.getcwd(), "agent.yaml")):
            name = os.path.basename(os.getcwd()) or "agent"
            self.state.add_project(name, os.getcwd(), "detected")
            self.state.current_project = name
            self.state.project_path = os.getcwd()
            if not self.state.current_session:
                self.state.new_session()
            self.state.save()

        if not self.state.logged_in and not self.state.current_project:
            s.add(f"{Color.cyan()}{Style.BOLD}TrisMind DevKit v{VERSION}{Style.RESET}", navigable=False)
            s.add("", navigable=False)
            s.add(f"{Style.DIM}DevKit 是 TrisMind Agent Store 的本地开发台。{Style.RESET}", navigable=False)
            s.add("", navigable=False)
            s.add(f"  {Color.cyan()}Agent{Style.RESET}      一个可被调用的智能体，定义于 agent.yaml", navigable=False)
            s.add(f"  {Color.cyan()}Session{Style.RESET}    一次连续对话的上下文（可恢复）", navigable=False)
            s.add(f"  {Color.cyan()}Workspace{Style.RESET}  一次运行的产物目录（可追加或重写）", navigable=False)
            s.add("", navigable=False)
            cwd = os.getcwd()
            s.add(f"  {Style.DIM}当前目录：{cwd}{Style.RESET}", navigable=False)
            s.add("", navigable=False)
            s.add(f"{Style.DIM}下一步：{Style.RESET}", navigable=False)
            s.add(f"  {Color.green()}/login{Style.RESET}     连接到开发者中心", navigable=False)
            s.add(f"  {Color.green()}/new{Style.RESET}       新建 Agent 项目", navigable=False)
            s.add(f"  {Color.green()}/help{Style.RESET}      查看完整命令", navigable=False)
            s.add("", navigable=False)
        elif self.state.current_project:
            s.add(f"{Color.green()}✓{Style.RESET} Detected project: {self.state.current_project}", navigable=False)
            ctx = self.state.session_ctx
            ws = self.state.current_workspace or "(none)"
            s.add(f"  Session: {self.state.current_session}  ·  ctx {ctx}%  ·  Workspace: {ws}", navigable=False)
            s.add("", navigable=False)
            s.add(f"{Style.DIM}  /run           Start or continue a run{Style.RESET}", navigable=False)
            s.add(f"{Style.DIM}  /validate      Check project state{Style.RESET}", navigable=False)
            s.add(f"{Style.DIM}  /test          Run project tests{Style.RESET}", navigable=False)
            s.add("", navigable=False)

    # ================================================================
    # 命令分发
    # ================================================================
    def dispatch(self, raw: str):
        self.viewport_offset = 0
        raw = raw.rstrip("\n")
        if not raw.strip() and self.state.pending_new:
            self.stream.add(f"{Color.green()}{Style.BOLD}New project ▸{Style.RESET} ",
                            msg_type="command", navigable=False)
            self.stream.add("", navigable=False)
            self.handler.resolve_pending_new("")
            nav = self.stream.navigable_ops()
            self.cursor_msg_idx = nav[-1] if nav else -1
            return
        if not raw.strip() and self.state.pending_init:
            self.stream.add(f"{Color.green()}{Style.BOLD}Init project ▸{Style.RESET} ",
                            msg_type="command", navigable=False)
            self.stream.add("", navigable=False)
            self.handler.resolve_pending_init("")
            nav = self.stream.navigable_ops()
            self.cursor_msg_idx = nav[-1] if nav else -1
            return
        if not raw.strip() and self.state.pending_workspace:
            self.stream.add(f"{Color.green()}{Style.BOLD}Workspace ▸{Style.RESET} ",
                            msg_type="command", navigable=False)
            self.stream.add("", navigable=False)
            self.handler.resolve_pending_workspace("")
            nav = self.stream.navigable_ops()
            self.cursor_msg_idx = nav[-1] if nav else -1
            return
        if not raw.strip() and self.state.pending_test:
            self.stream.add(f"{Color.green()}{Style.BOLD}Test ▸{Style.RESET} ",
                            msg_type="command", navigable=False)
            self.stream.add("", navigable=False)
            self.handler.resolve_pending_test("")
            nav = self.stream.navigable_ops()
            self.cursor_msg_idx = nav[-1] if nav else -1
            return
        if not raw.strip() and self.state.pending_mcp:
            self.stream.add(f"{Color.green()}{Style.BOLD}MCP add ▸{Style.RESET} ",
                            msg_type="command", navigable=False)
            self.stream.add("", navigable=False)
            self.handler.resolve_pending_mcp("")
            nav = self.stream.navigable_ops()
            self.cursor_msg_idx = nav[-1] if nav else -1
            return
        if not raw.strip() and self.state.pending_tool_import:
            self.stream.add(f"{Color.green()}{Style.BOLD}Tool import ▸{Style.RESET} ",
                            msg_type="command", navigable=False)
            self.stream.add("", navigable=False)
            self.handler.resolve_pending_tool_import("")
            nav = self.stream.navigable_ops()
            self.cursor_msg_idx = nav[-1] if nav else -1
            return
        if not raw.strip() and self.state.pending_knowledge_add:
            self.stream.add(f"{Color.green()}{Style.BOLD}Knowledge add ▸{Style.RESET} ",
                            msg_type="command", navigable=False)
            self.stream.add("", navigable=False)
            self.handler.resolve_pending_knowledge_add("")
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

        # 保存到命令历史（避免重复）
        if raw.strip() and (not self.command_history or self.command_history[-1] != raw):
            self.command_history.append(raw)
            if len(self.command_history) > 100:  # 限制历史长度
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
        if self.state.pending_agent_run:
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

        if self.state.pending_new:
            self.stream.add(f"{Color.green()}{Style.BOLD}New project ▸{Style.RESET} {raw}",
                            msg_type="command", navigable=False)
            self.stream.add("", navigable=False)
            self.handler.resolve_pending_new(raw)
            nav = self.stream.navigable_ops()
            self.cursor_msg_idx = nav[-1] if nav else -1
            return

        if self.state.pending_init:
            self.stream.add(f"{Color.green()}{Style.BOLD}Init project ▸{Style.RESET} {raw}",
                            msg_type="command", navigable=False)
            self.stream.add("", navigable=False)
            self.handler.resolve_pending_init(raw)
            nav = self.stream.navigable_ops()
            self.cursor_msg_idx = nav[-1] if nav else -1
            return

        if self.state.pending_delete and not raw.startswith("/"):
            self.stream.add(f"{Color.green()}{Style.BOLD}delete.confirm ▸{Style.RESET} {raw}",
                            msg_type="command", navigable=False)
            self.stream.add("", navigable=False)
            self.handler.resolve_delete_answer(raw.strip().lower())
            nav = self.stream.navigable_ops()
            self.cursor_msg_idx = nav[-1] if nav else -1
            return

        if self.state.pending_workspace:
            self.stream.add(f"{Color.green()}{Style.BOLD}Workspace ▸{Style.RESET} {raw}",
                            msg_type="command", navigable=False)
            self.stream.add("", navigable=False)
            self.handler.resolve_pending_workspace(raw)
            nav = self.stream.navigable_ops()
            self.cursor_msg_idx = nav[-1] if nav else -1
            return

        if self.state.pending_test:
            self.stream.add(f"{Color.green()}{Style.BOLD}Test ▸{Style.RESET} {raw}",
                            msg_type="command", navigable=False)
            self.stream.add("", navigable=False)
            self.handler.resolve_pending_test(raw)
            nav = self.stream.navigable_ops()
            self.cursor_msg_idx = nav[-1] if nav else -1
            return

        if self.state.pending_mcp:
            self.stream.add(f"{Color.green()}{Style.BOLD}MCP add ▸{Style.RESET} {raw}",
                            msg_type="command", navigable=False)
            self.stream.add("", navigable=False)
            self.handler.resolve_pending_mcp(raw)
            nav = self.stream.navigable_ops()
            self.cursor_msg_idx = nav[-1] if nav else -1
            return

        if self.state.pending_tool_import:
            self.stream.add(f"{Color.green()}{Style.BOLD}Tool import ▸{Style.RESET} {raw}",
                            msg_type="command", navigable=False)
            self.stream.add("", navigable=False)
            self.handler.resolve_pending_tool_import(raw)
            nav = self.stream.navigable_ops()
            self.cursor_msg_idx = nav[-1] if nav else -1
            return

        if self.state.pending_knowledge_add:
            self.stream.add(f"{Color.green()}{Style.BOLD}Knowledge add ▸{Style.RESET} {raw}",
                            msg_type="command", navigable=False)
            self.stream.add("", navigable=False)
            self.handler.resolve_pending_knowledge_add(raw)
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
        elif prefix == "at":
            self._dispatch_at(raw)
        elif prefix == "bang":
            self._dispatch_bang(raw)
        elif prefix == "hash":
            self._dispatch_hash(raw)
        else:
            self._dispatch_text(raw)

        # 命令后把光标移到末尾可导航 OP
        nav = self.stream.navigable_ops()
        self.cursor_msg_idx = nav[-1] if nav else -1

    def _dispatch_slash(self, raw: str):
        parts = raw[1:].split(maxsplit=1)
        name = parts[0]
        args = parts[1] if len(parts) > 1 else ""
        if self._in_run_scope() and name not in self.RUN_COMMANDS:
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
        if self.state.current_scope == "page" and self.state.current_page == "Editor" and name == "normal":
            self.handler.cmd_normal(args)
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
                        f"No project open  /{name} requires a project  "
                        f"{_S.DIM}→ /new · /open{_S.RESET}")
                elif reason == "needs login":
                    self.stream.add(
                        f"{_C.gray()}{ts}{_S.RESET} {_C.red()}✗{_S.RESET} "
                        f"Not signed in  /{name} requires login  "
                        f"{_S.DIM}→ /login{_S.RESET}")
                elif reason == "offline":
                    self.stream.add(
                        f"{_C.gray()}{ts}{_S.RESET} {_C.red()}✗{_S.RESET} "
                        f"network.error NETWORK_OFFLINE  /{name} requires network  "
                        f"{_S.DIM}try again when the network is available{_S.RESET}")
                elif reason == "run in progress":
                    self.stream.add(
                        f"{_C.gray()}{ts}{_S.RESET} {_C.red()}✗{_S.RESET} "
                        f"Run in progress  /{name} not available during run  "
                        f"{_S.DIM}→ /exit{_S.RESET}")
                else:
                    self.stream.add(
                        f"{_C.gray()}{ts}{_S.RESET} {_C.red()}✗{_S.RESET} "
                        f"/{name}: {reason}")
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
                                   [(suggestion, "use this"), ("/help", "list all")])
            else:
                self.handler.error(f"Unknown command: /{name}", "",
                                   [("/help", "list all commands")])

    def _dispatch_at(self, raw: str):
        # @ 单独引用：提示用法（@ 通常嵌在 /run 里）
        refs = px.extract_at_references(raw)
        self.handler.info("file.reference")
        for r in refs:
            full = os.path.join(self.state.project_path or os.getcwd(), r)
            exists = "✓" if os.path.exists(full) else "✗ not found"
            self.handler.msg(f"            @{r}  {Style.DIM}{exists}{Style.RESET}")
        self.handler.msg("")
        self.handler.msg(f"{Style.DIM}Tip: 在 /run 中使用 @file 引用文件，如 /run @brief.pdf 整理{Style.RESET}")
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

    def _dispatch_text(self, raw: str):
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
            if sub in ("back", "exit"):
                self.handler.navigate_back()
                return
            if sub in ("?", "help"):
                sub = "help"
            page_routes = {
                "Prompt": self.handler.cmd_prompt,
                "Knowledge": self.handler.cmd_knowledge,
                "Policy": self.handler.cmd_policy,
                "Skill": self.handler.cmd_skill,
                "Tool": self.handler.cmd_tool,
                "MCP": self.handler._tool_mcp,
                "Agent": self.handler.cmd_agent,
                "Workflow": self.handler.cmd_workflow,
            }
            route = page_routes.get(page)
            if route:
                route(sub)
                return
        if raw.strip().lower() == "exit" and self._in_run_scope():
            self.handler.cmd_exit("")
            return
        if self.state.run_state in ("plan_review", "plan_paused") and self.pending_plan:
            self.handler.resolve_plan_panel_action(raw)
            return
        # turn.completed 后等待下一轮：追加 prompt（多轮）。真实执行中不启动嵌套 run。
        if self.state.run_state in ("waiting_prompt", "running"):
            self.handler.append_run_prompt(raw)
        elif self.state.run_state == "executing":
            self.handler.error("Run in progress",
                               "当前 turn 仍在执行中；请等待 turn.completed 后再输入下一轮 prompt",
                               [("/diff", "inspect partial changes"),
                                ("/exit", "exit current run")])
        else:
            self.handler.error("纯文本仅在 /run 进行中作为追加 prompt",
                               "当前没有正在进行的 run",
                               [('/run "<prompt>"', "启动 Agent run"),
                                ("/help", "查看命令")])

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
            self.handler.msg(f"{Color.red()}无效选项，请输入 K/R/D/C/E{Style.RESET}")
            self.handler.msg("")
            return
        if choice == "K":
            summary = self.handler._write_plan_context_summary("interrupt_keep")
            self.handler.ok("Keep changes", [
                "run 已终止，保留产物",
                "partial_writes       reports/ai-coding-assistants.md data/pricing.csv evidence/sources.jsonl",
                f"plan_context_summary  {summary_ref(summary)}"])
            self.state.run_state = "idle"
        elif choice == "R":
            summary = self.handler._write_plan_context_summary("interrupt_revert")
            self.handler.info("Revert changes")
            self.handler.msg("            回滚本次 run 的文件改动...")
            self.handler.msg("")
            # 这里应该真实回滚（git restore / 删除 workspace 产物）
            # 原型简化：仅标记
            self.handler.ok("Reverted", [
                "本次 run 的改动已撤销",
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
        top_lines = physical_lines(render_topbar(self.state, width=width))
        content_lines, message_ranges = self.stream.render_rows(
            cursor_msg_idx=self.cursor_msg_idx,
            normal_mode=normal,
        )

        flash = ""
        if self.flash and time.time() < self.flash_until:
            flash = self.flash
        else:
            self.flash = ""
        in_run = self._in_run_scope()
        run_status = physical_lines(render_statusbar(
            self.state, width=width, flash=flash, flash_kind=self.flash_kind
        )) if in_run else []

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

        input_line, input_cursor_col = self._input_line()
        bottom_lines = compose_footer(
            run_status,
            input_line,
            completion_lines,
            in_run=in_run,
        )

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
        if prefix == "slash":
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

        if self._handle_pending_picker_key(key):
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
                # 无补全：向下导航历史（更新的命令）
                if self.history_index > 0:
                    self.history_index -= 1
                    le.set_text(self.editor, self.command_history[self.history_index])
                elif self.history_index == 0:
                    self.history_index = -1
                    le.set_text(self.editor, "")
        elif act.kind == "nav_up":
            if self.comp_open:
                self.comp_index = (self.comp_index - 1) % len(self.completions)
            else:
                # 无补全：向上导航历史（更旧的命令）
                if self.history_index == -1 and self.command_history:
                    self.history_index = len(self.command_history) - 1
                    le.set_text(self.editor, self.command_history[self.history_index])
                elif self.history_index > 0:
                    self.history_index -= 1
                    le.set_text(self.editor, self.command_history[self.history_index])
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
        else:
            # 普通编辑：刷新补全
            self._refresh_completions()

    def _handle_pending_picker_key(self, key: str) -> bool:
        picker_stages = {
            "new": {"template"},
            "init": {"template", "confirm_overwrite"},
            "workspace": {"init_mode", "mode", "switch", "revert"},
            "test": {"new_case", "failed"},
            "mcp": {"transport"},
            "tool_import": {"conflict"},
            "knowledge_add": {"conflict"},
            "object": {"picker"},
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
            pending_stage = "picker"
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
        elif key in ("j", "k") and not typed_text:
            picker_input = key
        elif key in (le.KEY_ENTER, "\n"):
            if typed_text:
                return False
            picker_input = ""
        elif key == le.KEY_ESC:
            picker_input = "esc"

        if picker_input is None:
            return False

        if pending_kind == "new":
            self.stream.add(f"{Color.green()}{Style.BOLD}New project ▸{Style.RESET} {picker_input or 'Enter'}",
                            msg_type="command", navigable=False)
            self.stream.add("", navigable=False)
            self.handler.resolve_pending_new(picker_input)
        elif pending_kind == "init":
            self.stream.add(f"{Color.green()}{Style.BOLD}Init project ▸{Style.RESET} {picker_input or 'Enter'}",
                            msg_type="command", navigable=False)
            self.stream.add("", navigable=False)
            self.handler.resolve_pending_init(picker_input)
        elif pending_kind == "workspace":
            self.stream.add(f"{Color.green()}{Style.BOLD}Workspace ▸{Style.RESET} {picker_input or 'Enter'}",
                            msg_type="command", navigable=False)
            self.stream.add("", navigable=False)
            self.handler.resolve_pending_workspace(picker_input)
        elif pending_kind == "object":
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
                self.stream.add(f"{Color.green()}{Style.BOLD}MCP add ▸{Style.RESET} {picker_input or 'Enter'}",
                                msg_type="command", navigable=False)
                self.stream.add("", navigable=False)
                self.handler.resolve_pending_mcp(picker_input)
                le.set_text(self.editor, "")
                self.comp_open = False
                nav = self.stream.navigable_ops()
                self.cursor_msg_idx = nav[-1] if nav else -1
                return True
            if pending_kind == "tool_import":
                self.stream.add(f"{Color.green()}{Style.BOLD}Tool import ▸{Style.RESET} {picker_input or 'Enter'}",
                                msg_type="command", navigable=False)
                self.stream.add("", navigable=False)
                self.handler.resolve_pending_tool_import(picker_input)
                le.set_text(self.editor, "")
                self.comp_open = False
                nav = self.stream.navigable_ops()
                self.cursor_msg_idx = nav[-1] if nav else -1
                return True
            if pending_kind == "knowledge_add":
                self.stream.add(f"{Color.green()}{Style.BOLD}Knowledge add ▸{Style.RESET} {picker_input or 'Enter'}",
                                msg_type="command", navigable=False)
                self.stream.add("", navigable=False)
                self.handler.resolve_pending_knowledge_add(picker_input)
                le.set_text(self.editor, "")
                self.comp_open = False
                nav = self.stream.navigable_ops()
                self.cursor_msg_idx = nav[-1] if nav else -1
                return True
            self.stream.add(f"{Color.green()}{Style.BOLD}Test ▸{Style.RESET} {picker_input or 'Enter'}",
                            msg_type="command", navigable=False)
            self.stream.add("", navigable=False)
            self.handler.resolve_pending_test(picker_input)

        le.set_text(self.editor, "")
        self.comp_open = False
        self.completions = []
        nav = self.stream.navigable_ops()
        self.cursor_msg_idx = nav[-1] if nav else -1
        return True

    def _accept_completion(self):
        chosen = self.completions[self.comp_index]
        if chosen.kind == "command":
            le.set_text(self.editor, chosen.text + " ")
        elif chosen.kind == "param":
            # 替换最后一个 token
            parts = self.editor.buffer.split()
            base = " ".join(parts[:-1]) if not self.editor.buffer.endswith(" ") else self.editor.buffer.rstrip()
            le.set_text(self.editor, f"{base} {chosen.text} ")
        elif chosen.kind in ("file", "bash"):
            le.set_text(self.editor, chosen.text)
        self.comp_open = False
        self.completions = []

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
                    f"{Style.DIM}/{pattern}  ({len(self.search_matches)} matches)  n/N 跳转{Style.RESET}")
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
        if 0 <= self.cursor_msg_idx < len(self.stream.messages):
            m = self.stream.messages[self.cursor_msg_idx]
            if m.op and m.op.sections:
                m.op.expanded = not m.op.expanded
                # 立即刷新显示
                self.render()

    def _set_expand(self, value):
        if 0 <= self.cursor_msg_idx < len(self.stream.messages):
            m = self.stream.messages[self.cursor_msg_idx]
            if m.op:
                m.op.expanded = value
                # 立即刷新显示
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
            (f"{Color.cyan()}{Style.BOLD}NORMAL 模式键位{Style.RESET}", None),
            ("", None),
            ("移动", [
                ("j / ↓", "下一项（更新的 OP / plan 下一步）"),
                ("k / ↑", "上一项（更旧的 OP / plan 上一步）"),
                ("gg / G", "顶部 / 底部"),
            ]),
            ("展开折叠", [
                ("Enter / o", "展开当前 OP（有 sections 时）"),
                ("c", "折叠当前 OP"),
                ("Esc", "折叠 + 回 INSERT"),
            ]),
            ("Editable plan", [
                ("j / k", "选择计划步骤"),
                ("e", "打开 Editor 修改 plan.yaml"),
                ("Start execution", "确认计划后显示 s/c"),
                ("s / c", "确认后单步执行 / 从当前步骤继续"),
            ]),
            ("跳转", [
                ("E", "下一个 ✗ 错误 OP（自动展开）"),
                ("W", "下一个 ⚠ 警告 OP"),
                ("T", "打开当前 OP 的 trace 引用"),
            ]),
            ("搜索", [
                ("/pattern", "增量搜索 stream"),
                ("n / N", "下 / 上一个匹配"),
            ]),
            ("ex 命令（: 前缀）", [
                (":w <path>", "导出 trace 为 JSON"),
                (":diff", "显示文件 diff"),
                (":q", "回到 INSERT 模式"),
                (":next-error", "= E 键"),
                (":open-trace", "= T 键"),
            ]),
            ("其他", [
                ("?", "显示本帮助"),
                ("i / a", "回到 INSERT 模式"),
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
