"""DevKit 主应用与事件循环。

INSERT 模式：readchar 逐字符 → 行编辑器 → 实时补全下拉 → 提交时按前缀分发
NORMAL 模式：readchar 单键 → 导航 / 展开折叠 / 跳错误
"""

import os
import select
import shutil
import signal
import sys
import time

from .state import AppState
from .style import Style, Color, visible_width
from .ui.stream import Stream
from .ui.topbar import render_topbar
from .ui.statusbar import render_statusbar, render_todo_strip, render_context_line, render_mode_chip_line
from .ui.layout import compose_footer, compose_frame, frame_to_ansi, physical_lines
from .ui import completion as comp
from .ui import panels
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
    RUN_COMMANDS = {"help", "mode", "artifacts", "diff", "exit", "switch", "inspect"}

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
        self.pending_plan_is_ppt = False   # F3：当前 plan 是否 PPT 演示链
        self.pending_plan_is_alive = False  # doc 16：当前 plan 是否 auto 富运行态流
        self.alive_plan_snapshot = None     # doc 16：执行段顶部只读 approved-plan 快照
        self.todo_collapsed = True          # doc 16：运行中底部 Todo 默认折叠一行（Ctrl+T 展开）
        self.detail_page = False            # doc 16：Ctrl+O 全屏运行详情页（工具输出全文）
        self.detail_offset = 0              # 详情页滚动偏移

        # 等待块待答（approval.required / user.ask，§13.4）
        # {op: OP, options: set, default: str, on_answer: callable}
        self.pending_wait_block = None

        # Shift+Tab 模式切换面板（doc 14 §2.4）：{from, to, keep}
        self.pending_mode_switch = None

        # Shift+Tab 循环预览的目标模式（doc 14 H1）：None=无预览；否则 'auto'/<workflow_id>
        self.mode_preview = None

        # 退出确认小面板（doc 14 G6）：{session, workspace, index, options}
        self.pending_exit = None

        # Plan 操作小面板（doc 14 G4）：{index, typing, buffer, options}
        self.pending_plan_panel = None

        # /switch 模式列表 picker（doc 14 I6）：{index, options:[(key,label,desc)]}
        self.pending_mode_picker = None

        # open 项目选择 picker（doc 14 L1）：{index, options:[(id,label,desc)]}
        self.pending_open_picker = None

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

        # doc 16：运行态 tick 推进
        self.alive_run = None          # {timeline, i, ptick, paused, prompt}；None=无运行态流
        self.stream_mode = "auto"      # auto=定时 tick 自动推进 / step=按推进键单步
        self.animation_frame = 0       # 渲染循环轮换的动画帧（thinking 呼吸 / streaming 闪烁）
        self._last_tick = 0.0          # 上次 auto tick 的时间戳
        self.tick_interval = 0.20      # auto tick 周期（~200ms，放慢让流式/并行看得清）

    # ================================================================
    # 命令可用性（补全下拉标记用）
    # ================================================================
    def _cmd_available(self, cmd: str):
        """Scope-aware command availability for execution, help, and completion."""
        global_cmds = {"help", "version", "upgrade", "login", "logout", "exit"}
        devkit_cmds = global_cmds | {"new", "open", "delete", "workspace"}
        project_cmds = {"help", "exit"} | {
            "init", "validate", "edit", "ide", "config", "sync", "build",
            "knowledge", "skill", "tool", "prompt", "policy", "workspace",
            "session", "sessions", "test", "run", "submit", "review",
            "node", "workflow",
        }
        page_cmds = project_cmds  # page-scope slash availability is narrowed below per page
        run_cmds = self.RUN_COMMANDS

        # 登录检查
        login_required = {"submit", "review", "usage", "quota", "cost"}
        online_required = {"submit", "review"}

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
                allowed = {"help", "exit", "ide"}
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
            # doc 16：alive 富流程——计划确认走普通 prompt 输入框，角标不显 "Plan"。
            if getattr(self, "pending_plan_is_alive", False) and self.state.current_session:
                return f"run:{self.state.current_session}"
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
            # doc 14 J1：角标不再带 workflow 名（模式/workflow 已在输入框下方状态区显示）。
            return f"run:{self.state.current_session}"
        if self.state.current_scope == "page" and self.state.current_page and self.state.current_page != "Project":
            owner = self.state.resource_owner or {}
            owner_node = owner.get("agent")
            if owner_node and self.state.current_page in ("Skill", "Tool", "Knowledge"):
                return f"Node {self.state.current_page}({owner_node})"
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
                        return f"Workspace({current})"
            return self.state.current_page
        return self.state.current_project or "devkit"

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

    def _mode_switch_footer_lines(self, width: int) -> list:
        """doc 14 §2.4：Shift+Tab 切模式面板（记忆保留二选一）。"""
        pend = self.pending_mode_switch
        keep = pend.get("keep", True)
        frm = pend["from"]; to = pend["to"]
        k = f"{Style.BG_GREEN}{Style.BLACK}●{Style.RESET}" if keep else "○"
        d = f"{Style.BG_GREEN}{Style.BLACK}●{Style.RESET}" if not keep else "○"
        lines = [
            f"{Color.cyan()}{Style.BOLD}Switch mode ▸{Style.RESET}  {frm} {Color.gray()}→{Style.RESET} {Color.magenta()}{to}{Style.RESET}",
            f"  {Style.DIM}当前执行已停在安全边界；切换保留 session，只换模式段{Style.RESET}",
            f"  Keep current memory?",
            f"    {k} Keep     {Style.DIM}把当前累积记忆交给目标模式的主体{Style.RESET}",
            f"    {d} Discard  {Style.DIM}不保留记忆，空手进入目标模式{Style.RESET}",
            f"  {Style.DIM}↑↓/Space 切换 · Enter 确认 · Esc 取消（留在 {frm}）{Style.RESET}",
        ]
        return physical_lines("\n".join(lines))

    def _plan_panel_footer_lines(self, width: int) -> list:
        """doc 14 G4：Plan 交互面板——整块 Plan（步骤 + 操作）都在交互区，只出现一次，不进瀑布流。"""
        pend = self.pending_plan_panel
        idx = pend.get("index", 0)
        lines = []
        # 渲染 Plan 步骤本体（若面板携带 plan 引用）
        plan = self.pending_plan
        is_alive = getattr(self, "pending_plan_is_alive", False)
        if plan is not None:
            # doc 16：alive 富流程——顶部标题呼应 Claude Code"这是我建议的计划"，改版后显版本。
            ver = getattr(plan, "version", 1)
            if is_alive:
                if ver > 1:
                    note = getattr(plan, "revise_note", "")
                    head = f"{Color.sky()}{Style.BOLD}我按你的反馈更新了计划（v{ver}）{Style.RESET}"
                    if note:
                        head += f"  {Style.DIM}← {note}{Style.RESET}"
                else:
                    head = f"{Color.sky()}{Style.BOLD}我建议按这个计划执行：{Style.RESET}"
                lines.append(head)
                lines.append("")
            from devkit.ui.stream import render_plan_steps_only
            lines.extend(render_plan_steps_only(plan).split("\n"))
            lines.append("")
        if is_alive:
            # doc 16：Claude Code 式——不给菜单，直接在下方输入框对话。
            lines.append(f"{Color.yellow()}{Style.BOLD}是否按此计划执行？{Style.RESET}")
            lines.append(f"  {Color.green()}▸{Style.RESET} 同意就直接回车，或说\"可以，开始\" / \"按这个来\"")
            lines.append(f"  {Color.cyan()}▸{Style.RESET} 想改就直接说要改哪里，比如\"只看定价\" / \"加上 Windsurf\" → 生成新版")
        else:
            lines.append(f"{Color.yellow()}{Style.BOLD}Plan ▸{Style.RESET}  确认执行或对话修改")
            for i, (_key, label, desc) in enumerate(pend.get("options", [])):
                cur = f"{Style.BG_GREEN}{Style.BLACK}›{Style.RESET}" if i == idx else " "
                mark = f"{Color.green()}●{Style.RESET}" if i == idx else "○"
                lines.append(f"   {cur}{mark} {label}   {Style.DIM}{desc}{Style.RESET}")
            if pend.get("typing"):
                buf = pend.get("buffer", "")
                lines.append(f"   {Color.cyan()}对话修改 ▸{Style.RESET} {buf}{Style.BG_GREEN} {Style.RESET}")
                lines.append(f"  {Style.DIM}输入修改意见 · Enter 提交生成新版本 · Esc 返回选项{Style.RESET}")
            else:
                lines.append(f"  {Style.DIM}↑↓ 移动 · Enter 选择（Other 可直接输入）· Esc 保持等待{Style.RESET}")
        return physical_lines("\n".join(lines))

    def _alive_debug_footer_lines(self, width: int) -> list:
        """doc 16：alive workflow node 级调试 footer —— 竖向地铁图 + F10/F5 控制。"""
        ar = self.alive_run or {}
        metro = ar.get("debug_metro") or {}
        current = metro.get("current", 1)
        total = metro.get("total", 1)
        step_name = metro.get("step_name", "")
        names = metro.get("step_names", [])
        lines = [f"{Color.magenta()}{Style.BOLD}⏸ 调试暂停{Style.RESET}  "
                 f"{Style.DIM}node {current}/{total} · {step_name}{Style.RESET}"]
        for i, name in enumerate(names):
            if i < current - 1:
                dot = f"{Color.mint()}✓{Style.RESET}"
                lab = f"{Style.DIM}{name}{Style.RESET}"
            elif i == current - 1:
                dot = f"{Color.sky()}{Style.BOLD}◉{Style.RESET}"
                lab = f"{Color.sky()}{Style.BOLD}{name}{Style.RESET}  {Color.amber()}← 当前{Style.RESET}"
            else:
                dot = f"{Color.gray()}○{Style.RESET}"
                lab = f"{Style.DIM}{name}{Style.RESET}"
            lines.append(f"  {dot}  {lab}")
            if i < len(names) - 1:
                lines.append(f"  {Color.gray()}│{Style.RESET}")
        lines.append("")
        lines.append(f"  {Color.amber()}F10{Style.RESET} {Style.DIM}下一步(next node){Style.RESET}   "
                     f"{Color.amber()}F5{Style.RESET} {Style.DIM}执行完(continue){Style.RESET}   "
                     f"{Color.amber()}Shift+F5{Style.RESET} {Style.DIM}停止{Style.RESET}   "
                     f"{Color.amber()}F9{Style.RESET} {Style.DIM}关调试{Style.RESET}")
        return physical_lines("\n".join(lines))

    def _workflow_debug_footer_lines(self, width: int) -> list:
        """M7：workflow 调试模式交互区 footer — Python debug 快捷键 + 地铁进度条。"""
        pending = self.state.pending_workflow_run
        if not pending:
            return []
        metro = pending.get("debug_metro") or {}
        current = metro.get("current", 1)
        total = metro.get("total", 1)
        step_name = metro.get("step_name", f"Step {current}")
        step_names = metro.get("step_names", [])
        lines = []
        # 竖向地铁进度条
        for i, name in enumerate(step_names):
            if i < current - 1:
                dot = f"{Color.mint()}✓{Style.RESET}"
            elif i == current - 1:
                dot = f"{Color.sky()}{Style.BOLD}◉{Style.RESET}"
            else:
                dot = f"{Color.gray()}○{Style.RESET}"
            label = f"{Color.sky()}{Style.BOLD}{name}{Style.RESET}" if i == current - 1 else f"{Style.DIM}{name}{Style.RESET}"
            lines.append(f"  {dot}  {label}")
            if i < len(step_names) - 1:
                lines.append(f"  {Color.gray()}│{Style.RESET}")
        lines.append("")
        lines.append(f"{Color.sky()}{Style.BOLD}调试暂停{Style.RESET}  {Style.DIM}{current}/{total} {step_name}{Style.RESET}")
        lines.append(f"  {Color.amber()}F5{Style.RESET} {Style.DIM}继续执行{Style.RESET}   "
                     f"{Color.amber()}F10{Style.RESET} {Style.DIM}单步（下一 node）{Style.RESET}   "
                     f"{Color.amber()}Shift+F5{Style.RESET} {Style.DIM}停止运行{Style.RESET}")
        return physical_lines("\n".join(lines))

    def _wait_block_footer_lines(self, width: int) -> list:
        """doc 14 L2：Confirm/Choice/Approval 等待块 → 交互区 footer（方向键可操作）。"""
        wb = self.pending_wait_block
        opts = wb.get("option_list", [])   # [(answer, label, desc)]
        idx = wb.get("index", 0)
        title = wb.get("panel_title", "请选择")
        body = []
        for i, item in enumerate(opts):
            label = item[1]
            desc = item[2] if len(item) > 2 else ""
            body.append(panels.option_row(label, desc, selected=(i == idx), label_width=20))
        q = wb.get("question_text") or ""
        card = panels.render_card(title, body,
                                  "↑↓ 移动 · Enter 确认 · Esc 保持暂停",
                                  accent=panels.accent_warn(),
                                  subtitle=q)
        return physical_lines("\n".join(card))

    def _open_picker_footer_lines(self, width: int) -> list:
        """doc 14 L1：open 项目选择——卡片化。"""
        from .ui.layout import physical_lines
        pend = self.pending_open_picker
        idx = pend.get("index", 0)
        opts = pend.get("options", [])
        body = [panels.option_row(label, desc, selected=(i == idx))
                for i, (_id, label, desc) in enumerate(opts)]
        card = panels.render_card("打开项目", body,
                                  "↑↓ 移动 · Enter 打开 · Esc 取消 · 或直接输入项目名/路径",
                                  accent=panels.accent_info())
        return physical_lines("\n".join(card))

    def _mode_picker_footer_lines(self, width: int) -> list:
        """doc 14 I6：/switch workflow 模式列表——卡片化。"""
        from .ui.layout import physical_lines
        pend = self.pending_mode_picker
        idx = pend.get("index", 0)
        cur = pend.get("current")
        body = []
        for i, (key, label, desc) in enumerate(pend.get("options", [])):
            tag = "(当前)" if key == cur else ""
            body.append(panels.option_row(label, desc, selected=(i == idx), tag=tag))
        card = panels.render_card("切换模式", body,
                                  "↑↓ 移动 · Enter 切换（保留会话）· Esc 取消",
                                  accent=panels.accent_special(),
                                  subtitle=f"当前 {cur}")
        return physical_lines("\n".join(card))

    def _exit_footer_lines(self, width: int) -> list:
        """doc 14 G6：退出确认小面板——卡片化。"""
        from .ui.layout import physical_lines
        pend = self.pending_exit
        idx = pend.get("index", 1)
        body = [panels.option_row(label, desc, selected=(i == idx))
                for i, (_key, label, desc) in enumerate(pend.get("options", []))]
        sess = pend.get("session") or "(无)"
        card = panels.render_card("退出运行", body,
                                  "↑↓ 移动 · Enter 确认 · Esc 取消",
                                  accent=panels.accent_warn(),
                                  subtitle=f"会话 {sess} · 离开前会保存本次运行摘要")
        return physical_lines("\n".join(card))

    def _requirement_footer_lines(self, width: int) -> list:
        """doc 14 §4.1：Claude Code 卡片式问卷。

        顶部 chip 行（每题一个 chip + Submit，Tab/←→ 切换），下方展示当前题卡片：
        问题正文 + 编号选项(label+description) + Type something + Chat about this。
        """
        req = self.state.pending_requirement
        qs = req.get("questions", [])
        qi = req.get("q_index", 0)
        n = len(qs)
        # ---- 顶部 chip 行 ----
        chips = []
        for idx, q in enumerate(qs):
            done = bool(q.get("selected")) or bool(q.get("anything"))
            box = "☑" if done else "□"
            label = q.get("header", f"Q{idx + 1}")
            if idx == qi:
                chips.append(f"{Style.BG_GREEN}{Style.BLACK} {box} {label} {Style.RESET}")
            else:
                chips.append(f"{Style.DIM}{box} {label}{Style.RESET}")
        submit_active = qi == n  # 光标停在提交位
        submit_chip = (f"{Style.BG_GREEN}{Style.BLACK} ✔ 提交 {Style.RESET}"
                       if submit_active else f"{Color.green()}✔ 提交{Style.RESET}")
        chips.append(submit_chip)
        lines = [f"{Color.gray()}←{Style.RESET} " + f"  {Color.gray()}·{Style.RESET}  ".join(chips) + f"  {Color.gray()}→{Style.RESET}"]
        lines.append("")
        # ---- 当前题卡片 ----
        if submit_active:
            lines.append(f"  {Color.green()}{Style.BOLD}提交全部作答{Style.RESET}")
            lines.append(f"  {Style.DIM}已作答 {sum(1 for q in qs if q.get('selected') or q.get('anything'))}/{n} 题 · Enter 提交{Style.RESET}")
            lines.append(f"  {Style.DIM}←/Shift+Tab 返回题目 · Esc 暂停{Style.RESET}")
            return physical_lines("\n".join(lines))
        q = qs[qi]
        opts = q.get("options", [])
        sel = q.get("selected", set())
        cur = q.get("opt_index", 0)
        multi = q.get("multi", False)
        # 问题正文（muted，像截图的淡色标题）
        lines.append(f"{Style.DIM}{q.get('q', '')}{Style.RESET}"
                     + (f"   {Style.DIM}[多选]{Style.RESET}" if multi else ""))
        lines.append("")
        for oi, opt in enumerate(opts):
            active = oi == cur
            arrow = f"{Color.blue()}›{Style.RESET}" if active else " "
            label = opt.get("label", "") if isinstance(opt, dict) else str(opt)
            desc = opt.get("description", "") if isinstance(opt, dict) else ""
            chosen = oi in sel
            # I2：单选用圆 ○/●，多选用方框 ☐/☑
            if multi:
                box = f"{Color.green()}☑{Style.RESET}" if chosen else "☐"
            else:
                box = f"{Color.green()}●{Style.RESET}" if chosen else "○"
            label_col = f"{Color.blue()}{label}{Style.RESET}" if active else f"{Style.BOLD}{label}{Style.RESET}"
            lines.append(f" {arrow} {box} {label_col}")
            if desc:
                lines.append(f"      {Style.DIM}{desc}{Style.RESET}")
        # 其它（type something）——光标在此可直接输入；显示行内光标
        ta_i = len(opts)
        ta_active = cur == ta_i
        ta_arrow = f"{Color.blue()}›{Style.RESET}" if ta_active else " "
        typed = q.get("anything", "")
        ta_box = "☑" if (multi and typed) else ("☐" if multi else ("●" if typed else "○"))
        if ta_active:
            ta_body = f"{typed}{Style.BG_GREEN} {Style.RESET}"   # 行内输入光标
        else:
            ta_body = typed if typed else f"{Style.DIM}其它（可直接输入）…{Style.RESET}"
        lines.append(f" {ta_arrow} {ta_box} {ta_body}")
        # Next（切下一题）
        next_i = len(opts) + 1
        next_active = cur == next_i
        next_arrow = f"{Color.blue()}›{Style.RESET}" if next_active else " "
        next_label = f"{Color.green()}下一题 ▸{Style.RESET}" if next_active else f"{Style.DIM}下一题 ▸{Style.RESET}"
        lines.append(f" {next_arrow}   {next_label}")
        lines.append("")
        if ta_active:
            lines.append(f"  {Style.DIM}直接输入 · Enter 完成到「下一题」· Tab 切题 · Esc 取消{Style.RESET}")
        else:
            lines.append(f"  {Style.DIM}↑↓ 移动 · Enter 选择{'（多选处到「下一题」切题）' if multi else '（单选选中即下一题）'} · Space 勾选 · Tab 切题 · Esc 取消{Style.RESET}")
        return physical_lines("\n".join(lines))

    def _handle_requirement_key(self, key) -> bool:
        """问卷卡片键处理（完全照 Claude Code，doc 14 J3）。返回 True 表示已消费。

        q_index ∈ [0, n]，n=题数；q_index==n = Submit chip。
        每题选项列表末尾两项：type-something（可直接输入）、Next（切下一题）。
        - 单选：选中即跳下一题
        - 多选：Space/Enter 勾选；到 Next 处 Enter 切下一题
        - type-something 行：直接打字编辑；此时切题只能用 Tab（←→ 当作文本处理）
        """
        from .input import line_editor as le
        req = self.state.pending_requirement
        if not req:
            return False
        qs = req.get("questions", [])
        n = len(qs)
        qi = req.get("q_index", 0)

        # Tab 永远切到下一个 chip（题目→…→Submit→回题1）
        if key in (le.KEY_TAB, "\t"):
            req["q_index"] = (qi + 1) % (n + 1)
            self.render(); return True
        if key == le.KEY_SHIFT_TAB:
            req["q_index"] = (qi - 1) % (n + 1)
            self.render(); return True

        # Submit chip
        if qi == n:
            if key in (le.KEY_ENTER, "\n"):
                self.handler.resolve_requirement()
                nav = self.stream.navigable_ops()
                self.cursor_msg_idx = nav[-1] if nav else -1
                self.render()
                return True
            if key in (le.KEY_LEFT,):
                req["q_index"] = (qi - 1) % (n + 1); self.render(); return True
            if key == le.KEY_ESC:
                self.state.pending_requirement = None; self.render(); return True
            return True

        q = qs[qi]
        opts = q.get("options", [])
        ta_i = len(opts)          # type-something 行索引
        next_i = len(opts) + 1    # Next 行索引
        n_rows = len(opts) + 2
        cur = q.get("opt_index", 0)
        on_type = (cur == ta_i)

        # 在 type-something 行：直接打字编辑；←→ 当文本，切题只能 Tab（上面已处理）
        if on_type:
            if key in (le.KEY_ENTER, "\n"):
                # 输入完成 → 跳到 Next（或直接下一题）
                q["opt_index"] = next_i
                self.render(); return True
            if key in (le.KEY_UP, le.KEY_DOWN):
                q["opt_index"] = (cur + (1 if key == le.KEY_DOWN else -1)) % n_rows
                self.render(); return True
            if key in (le.KEY_BACKSPACE, "\x7f", "\b"):
                q["anything"] = q.get("anything", "")[:-1]; self.render(); return True
            if key == le.KEY_ESC:
                self.state.pending_requirement = None; self.render(); return True
            if len(key) == 1 and key.isprintable():
                q["anything"] = q.get("anything", "") + key
                if not q.get("multi"):
                    q.setdefault("selected", set())  # 有开放输入即视为已答
                self.render(); return True
            return True

        # 非 type-something 行
        if key == le.KEY_ESC:
            self.state.pending_requirement = None; self.render(); return True
        if key in (le.KEY_UP, "k"):
            q["opt_index"] = (cur - 1) % n_rows; self.render(); return True
        if key in (le.KEY_DOWN, "j"):
            q["opt_index"] = (cur + 1) % n_rows; self.render(); return True
        if key in (le.KEY_LEFT,):
            req["q_index"] = (qi - 1) % (n + 1); self.render(); return True
        if key in (le.KEY_RIGHT,):
            req["q_index"] = (qi + 1) % (n + 1); self.render(); return True
        # Next 行：Enter → 下一题
        if cur == next_i:
            if key in (le.KEY_ENTER, "\n", " "):
                req["q_index"] = min(qi + 1, n); self.render(); return True
            return True
        # 选项行
        if key == " ":
            sel = q.setdefault("selected", set())
            if q.get("multi"):
                sel.symmetric_difference_update({cur})
            else:
                q["selected"] = {cur}
            self.render(); return True
        if key in (le.KEY_ENTER, "\n"):
            sel = q.setdefault("selected", set())
            if q.get("multi"):
                sel.symmetric_difference_update({cur})   # 多选：勾选，不跳题
            else:
                q["selected"] = {cur}
                req["q_index"] = min(qi + 1, n)           # 单选：选中即跳下一题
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

    def _new_wizard_footer_lines(self, width: int) -> list:
        """New 项目向导——独立交互卡片（panels.render_card 左竖线轻卡片）。"""
        from .ui.layout import physical_lines
        pend = self.state.pending_new or {}
        stage = pend.get("stage", "name")
        typed = self.editor.buffer if self.editor else ""
        body = []
        if pend.get("name") and stage != "name":
            body.append(panels.field_row("name", pend["name"]))
        if pend.get("template") and stage in ("path", "overwrite"):
            body.append(panels.field_row("template", pend["template"]))
        if body:
            body.append("")
        accent = panels.accent_info()
        if stage == "name":
            body.append(panels.input_row("project name", typed))
            hint = "示例 market-research-agent-demo · Enter 确认 · Esc 取消"
        elif stage == "template":
            idx = int(pend.get("index", 1))
            for i, (tpl, desc) in enumerate(self._handler_new_template_options()):
                body.append(panels.option_row(tpl.capitalize(), desc, selected=(i == idx)))
            hint = "↑↓/jk 选择 · Enter 确认 · Esc 取消"
        elif stage == "path":
            import os as _os
            default_path = str(_os.path.join(_os.getcwd(), pend.get("name", "")))
            body.append(panels.input_row("project path", typed))
            hint = f"留空回车用默认 {default_path} · Esc 取消"
        elif stage == "overwrite":
            accent = panels.accent_warn()
            body.append(f"{Color.amber()}路径非空，覆盖 DevKit 文件？{Style.RESET}  {Style.DIM}(无关文件保留){Style.RESET}")
            body.append(panels.field_row("path", pend.get("path", "")))
            hint = "y 覆盖 · n 换路径 · Esc 取消"
        elif stage == "open":
            accent = panels.accent_success()
            body.append(f"{Color.mint()}✓ 项目已创建{Style.RESET}  {Style.DIM}{pend.get('name','')}{Style.RESET}")
            body.append("")
            body.append(f"{Color.mint()}{Style.BOLD}现在打开该项目？{Style.RESET}")
            hint = f"y 打开 · n 留在 devkit（稍后 open {pend.get('name','')}）· Esc 取消"
        else:
            hint = "Esc 取消"
        card = panels.render_card("New Agent project", body, hint, accent=accent)
        return physical_lines("\n".join(card))

    def _handler_new_template_options(self):
        return self.handler._new_template_options()

    def _panel_owns_input(self) -> bool:
        """交互面板是否全权接管输入（此时隐藏底部输入框，成为独立交互页）。

        覆盖：new 项目向导 / 对象向导(node·workflow·skill·tool 的 picker+new_name) /
        问卷 requirement / 退出面板 / 模式 picker / open picker / workflow 运行控制。
        例外：alive 计划确认(pending_plan_is_alive) 刻意走输入框，返回 False。
        """
        if getattr(self, "pending_plan_is_alive", False) and self.pending_plan_panel:
            return False
        return bool(
            self.state.pending_new
            or self.state.pending_object_picker
            or self.state.pending_requirement
            or self.pending_exit
            or self.pending_mode_picker
            or self.pending_open_picker
            or self.state.pending_workflow_run
            or (self.pending_wait_block and self.pending_wait_block.get("option_list"))
            or (self.pending_plan_panel and not getattr(self, "pending_plan_is_alive", False))
        )

    def _picker_footer_lines(self, width: int) -> list:
        """Live-updating picker list for the bottom reserved region.

        Arrow/j/k selection is handled in _handle_pending_picker_key; this draws
        the persistent highlighted list so the cursor movement is actually visible
        (the stream echo alone left users thinking arrows did nothing).
        """
        # doc 16：alive workflow 调试暂停 → 地铁图 + F10/F5 控制（Python debug 式）。
        ar = self.alive_run
        if ar and ar.get("phase") == "workflow" and ar.get("debug") and ar.get("debug_paused"):
            return self._alive_debug_footer_lines(width)
        if self.state.pending_requirement:
            return self._requirement_footer_lines(width)
        pw = self.state.pending_workflow_run
        if pw and pw.get("stage") == "debug" and pw.get("debug_metro"):
            return self._workflow_debug_footer_lines(width)
        if self.pending_wait_block and self.pending_wait_block.get("option_list"):
            return self._wait_block_footer_lines(width)
        if self.pending_open_picker:
            return self._open_picker_footer_lines(width)
        if self.pending_exit:
            return self._exit_footer_lines(width)
        if self.pending_mode_picker:
            return self._mode_picker_footer_lines(width)
        if self.pending_plan_panel:
            return self._plan_panel_footer_lines(width)
        if self.state.pending_new:
            return self._new_wizard_footer_lines(width)
        picker = self.state.pending_object_picker
        if not picker:
            return []
        kind = picker.get("kind", "")
        stage = picker.get("stage", "")
        # Name-input stage after choosing "New": prompt for an id, not a list.
        if stage == "new_name":
            label = "Node" if kind == "agent" else "Workflow"
            typed = self.editor.buffer if self.editor else ""
            card = panels.render_card(
                f"New {label}",
                [panels.input_row(f"{label} id", typed)],
                "snake_case · Enter 创建 · Esc 取消",
                accent=panels.accent_info())
            return physical_lines("\n".join(card))
        # Conflict stage (id already exists): Open existing / Rename / Cancel.
        if kind == "object_new_conflict":
            object_id = picker.get("object_id", "")
            idx = picker.get("index", 0)
            opts = [("Open existing", f"打开已存在的 {object_id}"),
                    ("Rename", f"改用 {picker.get('renamed_id','')}"),
                    ("Cancel", "保留现状")]
            body = [panels.option_row(lab, desc, selected=(pos == idx), label_width=16)
                    for pos, (lab, desc) in enumerate(opts)]
            card = panels.render_card(f"{object_id} 已存在", body,
                                      "↑↓/jk 选择 · Enter 确认 · Esc 取消",
                                      accent=panels.accent_warn())
            return physical_lines("\n".join(card))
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
        body = []
        for pos, option in enumerate(options):
            if kind == "workflow_agent":
                desc = f"node_ref={targets.get(option, option)}"
                body.append(panels.option_row(labels.get(option, option), desc,
                                              selected=(pos == index), label_width=26))
            else:
                body.append(panels.option_row(option, "", selected=(pos == index)))
        if include_new and kind in ("agent", "workflow"):
            hint = "↑↓/jk 选择 · Enter 打开 · 输入新 id 创建 · Esc 取消"
        else:
            hint = "↑↓/jk 选择 · Enter 打开 · Esc 取消"
        card = panels.render_card(title, body, hint, accent=panels.accent_info())
        return physical_lines("\n".join(card))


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
        if not self.state.current_project and os.path.exists(os.path.join(os.getcwd(), "agent.yaml")):
            name = os.path.basename(os.getcwd()) or "agent"
            self.state.add_project(name, os.getcwd(), "detected")
            self.state.current_project = name
            self.state.project_path = os.getcwd()
            if not self.state.current_session:
                self.state.new_session()
            self.state.save()

        if not self.state.logged_in and not self.state.current_project:
            s.add(f"{Color.cyan()}{Style.BOLD}✳ 欢迎使用 TrisMind DevKit v{VERSION}{Style.RESET}", navigable=False)
            s.add("", navigable=False)
            s.add(f"{Style.DIM}DevKit 是 TrisMind Agent Store 的本地开发台——在这里定义、运行、测试、提交你的 Agent。{Style.RESET}", navigable=False)
            s.add("", navigable=False)
            s.add(f"{Color.cyan()}核心概念{Style.RESET}", navigable=False)
            s.add(f"  {Color.cyan()}Agent{Style.RESET}      一个可被调用的智能体（agent.yaml）", navigable=False)
            s.add(f"  {Color.cyan()}Node{Style.RESET}       职责隔离的执行单元；主 Agent 自由组合它们", navigable=False)
            s.add(f"  {Color.cyan()}Workflow{Style.RESET}   固定的 node 串联顺序（专项处理）", navigable=False)
            s.add(f"  {Color.cyan()}Session{Style.RESET}    一次连续对话的上下文（可恢复）", navigable=False)
            s.add(f"  {Color.cyan()}Workspace{Style.RESET}  一次运行的产物目录", navigable=False)
            s.add("", navigable=False)
            s.add(f"{Color.cyan()}运行心智{Style.RESET}  {Style.DIM}三个入口都用 run 进入；两种模式：{Style.RESET}", navigable=False)
            s.add(f"  {Style.DIM}· 自动协作 auto  —— 主 Agent 生成 Plan，需求收集 → 计划 → 确认 → 执行{Style.RESET}", navigable=False)
            s.add(f"  {Style.DIM}· 专项处理 workflow —— 执行固定链，可 Shift+Tab / /switch 切换{Style.RESET}", navigable=False)
            s.add("", navigable=False)
            s.add(f"{Style.DIM}下一步：{Style.RESET}", navigable=False)
            s.add(f"  {Color.green()}login{Style.RESET}      连接到开发者中心", navigable=False)
            s.add(f"  {Color.green()}open{Style.RESET}       打开已有项目（试试 open travel-ppt-agent）", navigable=False)
            s.add(f"  {Color.green()}new{Style.RESET}        新建 Agent 项目", navigable=False)
            s.add(f"  {Color.green()}help{Style.RESET}       查看完整命令", navigable=False)
            s.add("", navigable=False)
        elif not self.state.current_project:
            # 已登录、未开项目：给使用指南
            s.add(f"{Color.cyan()}{Style.BOLD}✳ 已登录 · {self.state.account}{Style.RESET}", navigable=False)
            s.add("", navigable=False)
            s.add(f"{Style.DIM}打开一个项目开始开发：{Style.RESET}", navigable=False)
            s.add(f"  {Color.green()}open travel-ppt-agent{Style.RESET}    {Style.DIM}打开旅游 PPT 示例（含完整 run 演示）{Style.RESET}", navigable=False)
            s.add(f"  {Color.green()}open <项目名|路径>{Style.RESET}       {Style.DIM}打开其它项目{Style.RESET}", navigable=False)
            s.add(f"  {Color.green()}new{Style.RESET}                       {Style.DIM}新建 Agent 项目{Style.RESET}", navigable=False)
            s.add(f"  {Color.green()}help{Style.RESET}                      {Style.DIM}查看完整命令{Style.RESET}", navigable=False)
            s.add("", navigable=False)
        elif self.state.current_project:
            s.add(f"{Color.green()}✓{Style.RESET} Detected project: {self.state.current_project}", navigable=False)
            ctx = self.state.session_ctx
            ws = self.state.current_workspace or "(none)"
            s.add(f"  Session: {self.state.current_session}  ·  ctx {ctx}%  ·  Workspace: {ws}", navigable=False)
            s.add("", navigable=False)
            s.add(f"{Style.DIM}  run            开始或继续一次运行{Style.RESET}", navigable=False)
            s.add(f"{Style.DIM}  validate       检查项目状态{Style.RESET}", navigable=False)
            s.add(f"{Style.DIM}  test           运行项目测试{Style.RESET}", navigable=False)
            s.add("", navigable=False)

    # ================================================================
    # 命令分发
    # ================================================================
    def dispatch(self, raw: str):
        self.viewport_offset = 0
        raw = raw.rstrip("\n")
        # doc 14：问卷面板激活时，"Submit" 提交，其它文本忽略（用面板键作答）
        if self.state.pending_requirement:
            if raw.strip().lower() in ("submit", "提交"):
                self.handler.resolve_requirement()
                nav = self.stream.navigable_ops()
                self.cursor_msg_idx = nav[-1] if nav else -1
            return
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

        # J6：退出面板也接受文本 y/n/delete/keep/cancel（面板键 + 文本双通道）
        if self.pending_exit and not raw.startswith("/"):
            ans = raw.strip().lower()
            kind = self.pending_exit.get("kind", "session")
            self.pending_exit = None
            if ans in ("cancel", "c", "取消"):
                return
            if kind == "project":
                if ans in ("y", "yes", "close", "确认", "是"):
                    self.handler.cmd_close("")
                nav = self.stream.navigable_ops()
                self.cursor_msg_idx = nav[-1] if nav else -1
                return
            # session 退出：y=删除，n=保留
            self.handler._confirm_session_exit(delete_session=ans in ("y", "yes", "delete", "删除"))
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

    def _emit_cmd_unavailable(self, name: str, reason: str):
        """命令作用域不可用时的统一提示（K1：run 外裸命令与 /command 共用）。"""
        from .style import Style as _S, Color as _C
        ts = self.handler.ts()
        pfx = f"{_C.gray()}{ts}{_S.RESET} {_C.red()}✗{_S.RESET} "
        if reason == "no project":
            self.stream.add(pfx + f"未打开项目  {name} 需要先打开项目  {_S.DIM}→ new · open{_S.RESET}")
        elif reason == "needs login":
            self.stream.add(pfx + f"未登录  {name} 需要先登录  {_S.DIM}→ login{_S.RESET}")
        elif reason == "offline":
            self.stream.add(pfx + f"network.error NETWORK_OFFLINE  {name} 需要网络")
        elif reason == "run in progress":
            self.stream.add(pfx + f"运行进行中  {name} 运行期间不可用  {_S.DIM}→ exit{_S.RESET}")
        elif reason == "project scope" and name in ("new", "open", "delete"):
            self.stream.add(pfx + f"{name} 属 devkit 层  当前在项目内  {_S.DIM}→ 先 exit 回到 devkit，再 {name}{_S.RESET}")
        elif reason == "devkit scope":
            self.stream.add(pfx + f"{name} 需要先进入项目  {_S.DIM}→ open <项目> 或 new{_S.RESET}")
        else:
            self.stream.add(pfx + f"{name} 在当前层不可用  {_S.DIM}({reason}) · help 查看可用命令{_S.RESET}")
        self.stream.add("", navigable=False)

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
                self._emit_cmd_unavailable(name, reason)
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

    def _try_bareword_command(self, raw: str) -> bool:
        """项目/devkit 层：裸词若匹配可用 cmd_*，直接分发（无需 /）。返回是否已处理。

        复用 _dispatch_slash 的可用性检查与执行分支，等价于用户敲了 /<cmd>。
        run 层与页面层不走此路径（各有自己的路由）。
        """
        text = raw.strip()
        if not text:
            return False
        parts = text.split(maxsplit=1)
        name = parts[0].lower()
        # 归一化同义词：quit→exit
        if name in ("quit", "q"):
            name = "exit"
        args = parts[1] if len(parts) > 1 else ""
        method = getattr(self.handler, f"cmd_{name}", None)
        if not method:
            return False
        ok, _reason = self._cmd_available(name)
        if not ok:
            return False
        self._dispatch_slash(f"/{name}" + (f" {args}" if args else ""))
        return True

    def _dispatch_text(self, raw: str):
        # doc: 只有 run 层部分命令需要 /；其它层（devkit/project）裸词即命令。
        # 页面层命令由下方 page_routes 处理；这里只拦项目/devkit 层的裸词命令。
        if (not self._in_run_scope()
                and self.state.current_scope != "page"
                and self._try_bareword_command(raw)):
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
                "Node": self.handler.cmd_node,
                "Workflow": self.handler.cmd_workflow,
            }
            route = page_routes.get(page)
            if route:
                route(sub)
                return
        if raw.strip().lower() == "exit" and self._in_run_scope():
            self.handler.cmd_exit("")
            return
        # doc 14 K1：run 外命令不加 /——devkit层/项目层裸词直接路由到 cmd_*。
        # （对象页已在上面 page_routes 处理；run 内仍走 /command。）
        if not self._in_run_scope() and self.state.current_scope in ("devkit", "project"):
            parts = raw.strip().split(maxsplit=1)
            name = parts[0].lower() if parts else ""
            cmd_args = parts[1] if len(parts) > 1 else ""
            method = getattr(self.handler, f"cmd_{name}", None)
            if method:
                ok, reason = self._cmd_available(name)
                if not ok:
                    self._emit_cmd_unavailable(name, reason)
                    return
                method(cmd_args)
                return
        if self.state.run_state in ("plan_review", "plan_paused") and self.pending_plan:
            self.handler.resolve_plan_panel_action(raw)
            return
        # turn.completed 后等待下一轮：追加 prompt（多轮）。真实执行中不启动嵌套 run。
        if self.state.run_state in ("waiting_prompt", "running"):
            # doc 14 §6：node 单跑继续敲 prompt = 再跑一次该 node（不走多轮 append）
            if getattr(self.state, "run_kind", "") == "node" and self.state.current_node:
                self.handler._run_node_demo(self.state.current_node, raw)
            else:
                self.handler.append_run_prompt(raw)
        elif self.state.run_state == "executing":
            self.handler.error("Run in progress",
                               "当前步骤仍在执行中；请等待本轮完成后再输入下一轮 prompt",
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

    def _shift_tab_switch_mode(self):
        """doc 14 K4：Shift+Tab 直接跳入下一个模式（无预览、无确认）。

        auto → wf1 → wf2 → … → auto 循环，每按一次立即切换并更新下方状态区。
        """
        if not self._in_run_scope():
            return
        if self.state.run_state in ("executing", "waiting_approval", "waiting_user"):
            self.handler.msg(f"{Style.DIM}Shift+Tab 需在安全边界切换（当前有执行/等待中）{Style.RESET}")
            return
        if self.state.pending_requirement or self.pending_wait_block or self.state.pending_mode \
                or self.pending_plan_panel or self.pending_exit or self.pending_mode_picker:
            return
        cycle = self.handler._mode_cycle()
        cur = self.handler._current_mode_key()
        try:
            nxt = cycle[(cycle.index(cur) + 1) % len(cycle)]
        except ValueError:
            nxt = cycle[0]
        self.handler.apply_mode_switch(nxt)   # 直接切换
        self.render()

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

    def _render_detail_page(self, width: int, height: int):
        """doc 16：Ctrl+O 全屏运行详情页——展示所有工具输出全文（对齐 Claude Code
        "Showing detailed transcript"）。强制展开所有带 detail_lines 的 alive op，
        上下滚动查看，Ctrl+O / Esc 返回。"""
        sess = self.state.current_session or ""
        title = (f"{Color.sky()}{Style.BOLD}运行详情{Style.RESET}  "
                 f"{Style.DIM}run:{sess} · 工具输出全文{Style.RESET}")
        sep = f"{Color.gray()}{'─' * width}{Style.RESET}"
        top_lines = [title, sep]
        hint = (f"{Style.DIM}Showing detailed transcript · "
                f"{Color.blue()}Ctrl+O/Esc 返回{Style.RESET}{Style.DIM} · ↑↓ 滚动 · "
                f"Ctrl+O toggle{Style.RESET}")
        bottom_lines = [sep, hint]

        # 强制展开所有 detail op，渲染后还原（不改真实折叠态）。
        detail_ops = [m.op for m in self.stream.messages
                      if m.op and getattr(m.op, "detail_lines", None)]
        saved = [(op, op.expanded) for op in detail_ops]
        for op in detail_ops:
            op.expanded = True
        try:
            content_lines, _ = self.stream.render_rows(
                cursor_msg_idx=-1, normal_mode=False,
                developer_mode=False, frame=self.animation_frame)
        finally:
            for op, was in saved:
                op.expanded = was

        if not any(l.strip() for l in content_lines):
            content_lines = [f"  {Color.gray()}（暂无工具输出）{Style.RESET}"]

        capacity = max(1, height - len(top_lines) - len(bottom_lines))
        max_off = max(0, len(content_lines) - capacity)
        self.detail_offset = max(0, min(max_off, self.detail_offset))
        frame = compose_frame(
            top_lines, content_lines, bottom_lines,
            width=width, height=height,
            scroll_offset=self.detail_offset,
            input_cursor_col=0,
            input_rows_from_bottom=len(bottom_lines),
        )
        self.last_frame = frame
        sys.stdout.write(frame_to_ansi(frame))
        sys.stdout.flush()

    def _trajectory_timeline_lane(self, width: int) -> str:
        """网页 viewer 顶部 timeline 泳道的 TUI 版：input/model/tools 三泳道点条 + 计数。"""
        tools = model = user_in = 0
        for m in self.stream.messages:
            op = m.op
            if not op or getattr(op, "tier", "user") != "developer":
                continue
            lab = (op.label or "").lower()
            if lab.startswith(("tool.", "skill")):
                tools += 1
            elif op.kind in ("step", "node") or lab.startswith(("assistant", "final_response", "tdc", "prompt_rendered")):
                model += 1
            elif lab.startswith(("user.", "approval")):
                user_in += 1
        def lane(name, n, col):
            dots = (col + "•" * min(n, 24) + Style.RESET) if n else f"{Style.DIM}·{Style.RESET}"
            return f"{col}{name}{Style.RESET} {dots} {Style.DIM}{n}{Style.RESET}"
        if not (tools or model or user_in):
            return ""
        left = ("  " + lane("tools", tools, Color.amber()) + "   "
                + lane("model", model, Color.sky()) + "   "
                + lane("input", user_in, Color.pink()))
        return left

    def _in_dev_trajectory(self) -> bool:
        """当前是否在 ESC 开发者轨迹视图（NORMAL + run scope + 非详情页 + 存在 developer 层轨迹）。

        无 developer 层 op 时（旧 flat 路径）退回普通 nav，避免 j/k 点不动。"""
        if not (self.state.edit_mode == "NORMAL"
                and self._in_run_scope()
                and not getattr(self, "detail_page", False)):
            return False
        return any(m.op is not None and getattr(m.op, "tier", "user") == "developer"
                   for m in self.stream.messages)

    def _render_normal_fullscreen(self, width: int, height: int):
        """doc 14 K3：NORMAL 全屏瀑布流浏览页——只显瀑布流，就地展开，i/Esc 退回输入。"""
        sess = self.state.current_session or ""
        title = (f"{Color.blue()}{Style.BOLD}开发者轨迹{Style.RESET}  "
                 f"{Style.DIM}run:{sess} · turn→step→node→op 结构化{Style.RESET}")
        sep = f"{Color.gray()}{'─' * width}{Style.RESET}"
        lane = self._trajectory_timeline_lane(width)
        top_lines = [title, lane, sep] if lane.strip() else [title, sep]
        hint = (f"{Color.sky()}{Style.BOLD}-- 轨迹 --{Style.RESET}  "
                f"{Style.DIM}j/k 移动 · Enter 展开/折叠 · 1-3 折叠深度 · Shift+↑↓ 跳轮次 · "
                f"Shift+Enter 跳错误 · Ctrl+O 开 trace · F12 网页看板 · / 搜索 · i/Esc 回输入{Style.RESET}")
        bottom_lines = [sep, hint]
        # doc 16：ESC 开发者视图 = 纯结构化轨迹（只 developer 层，不混扁平 user 流）。
        content_lines, message_ranges = self.stream.render_rows(
            cursor_msg_idx=self.cursor_msg_idx, normal_mode=True, developer_only=True)
        if not any(l.strip() for l in content_lines):
            content_lines = [
                "",
                f"  {Color.gray()}（开发者轨迹暂无内容）{Style.RESET}",
                f"  {Style.DIM}先输入 prompt 起一次运行，再按 Esc 进来查看细致轨迹；F12 打开网页看板。{Style.RESET}",
            ]
        anchor_line = None
        if self.viewport_offset == 0 and self.cursor_msg_idx in message_ranges:
            anchor_line = message_ranges[self.cursor_msg_idx][0]
        frame = compose_frame(
            top_lines, content_lines, bottom_lines,
            width=width, height=height,
            scroll_offset=self.viewport_offset,
            anchor_line=anchor_line,
            input_cursor_col=0,
            input_rows_from_bottom=len(bottom_lines),
        )
        self.last_frame = frame
        sys.stdout.write(frame_to_ansi(frame))
        sys.stdout.flush()

    def _empty_state_lines(self) -> list:
        """空内容区淡色占位提示（按 scope 变化）。"""
        from .style import Color as C, Style as S
        if self._in_run_scope():
            tips = [
                (C.sky(), "输入 prompt 开始一次运行", "主 Agent 会先收集需求 → 生成计划 → 执行"),
                (C.gray(), "Esc", "浏览完整瀑布流 · Ctrl+O 展开工具输出"),
            ]
        elif self.state.current_project:
            tips = [
                (C.sky(), "输入 prompt 进入 run", "或用命令管理 skill / tool / prompt / knowledge"),
                (C.gray(), "help", "查看全部命令 · edit <文件> 编辑资产"),
            ]
        else:
            tips = [
                (C.sky(), "open <项目>", "打开已有项目（试试 open travel-ppt-agent）"),
                (C.mint(), "new", "新建 Agent 项目 · login 连接开发者中心"),
            ]
        lines = [""]
        for col, head, desc in tips:
            lines.append(f"  {col}{head}{S.RESET}   {S.DIM}{desc}{S.RESET}")
        return lines

    def _render_frame(self):
        size = shutil.get_terminal_size(fallback=(80, 24))
        width = max(1, size.columns)
        height = max(1, size.lines)
        normal = self.state.edit_mode == "NORMAL"
        # doc 16：Ctrl+O 运行详情页优先（工具输出全文，独立全屏）。
        if getattr(self, "detail_page", False):
            self._render_detail_page(width, height)
            return
        # doc 14 K3：NORMAL 浏览瀑布流 = 全屏专门页（覆盖整体），只显瀑布流，就地展开。
        if normal and self._in_run_scope():
            self._render_normal_fullscreen(width, height)
            return
        top_lines = physical_lines(render_topbar(self.state, width=width))
        # N8：INSERT（运行中）= 用户瀑布流，隐藏 developer 层 op；NORMAL 全屏才是开发者瀑布流
        content_lines, message_ranges = self.stream.render_rows(
            cursor_msg_idx=self.cursor_msg_idx,
            normal_mode=normal,
            developer_mode=False,
            frame=self.animation_frame,
        )
        # 空内容区淡色占位（避免黑屏），按 scope 给不同引导。不进 stream、不可导航。
        if not any(l.strip() for l in content_lines) and not self.state.pending_new:
            content_lines = self._empty_state_lines()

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

        input_line, input_cursor_col = self._input_line()
        picker_lines = self._picker_footer_lines(width)
        # 交互面板为独立交互页时，隐藏底部输入框（不出现两个输入框）。
        # 例外：alive 计划确认走输入框（Claude Code 风格），保留输入框。
        if picker_lines and self._panel_owns_input():
            input_line, input_cursor_col = "", 0
        # doc 14：底部 Todo strip（仅 run scope 且有 todos；node 单跑无 todos 自动隐藏）
        # doc 16：运行中默认折叠 Todo 为一行（Ctrl+T 展开），把纵向空间让给瀑布流。
        _todo_collapsed = getattr(self, "todo_collapsed", True) and self.state.run_state in (
            "executing", "waiting_approval", "waiting_user", "waiting")
        todo_lines = physical_lines(render_todo_strip(self.state, width=width, collapsed=_todo_collapsed)) \
            if (in_run and getattr(self.state, "run_todos", None)) else []

        # doc 14 J1：三区职责——
        #   交互区(输入框上方) = picker 面板 + 命令/交互提示行
        #   状态区(输入框下方) = mode chip（workflow·plan·approval，含 Shift+Tab 预览）
        context_line = []
        mode_chip_line = []
        if in_run and not flash:
            hint = self._interaction_hint()
            context_line = physical_lines(render_context_line(self.state, width=width, hint=hint))
            if self.state.current_session:
                mode_chip_line = physical_lines(
                    render_mode_chip_line(self.state, width=width))

        # doc 14 J4：右侧面板只用于 NORMAL 浏览瀑布流——展示光标所在 op 的展开详情，
        # 左侧信息流保持折叠不动。交互面板(picker)一律留在交互区(输入框上方)，不进右侧。
        split_right = None
        if normal and in_run and width >= 100 and not picker_lines:
            detail = self._cursor_op_detail_lines(width)
            if detail:
                split_right = detail

        bottom_lines = compose_footer(
            run_status,
            input_line,
            completion_lines,
            in_run=in_run,
            picker_lines=picker_lines,   # 交互面板：输入框上方
            todo_lines=todo_lines,
            context_line=context_line,
            mode_chip_line=mode_chip_line,
        )

        anchor_line = None
        if normal and self.viewport_offset == 0 and self.cursor_msg_idx in message_ranges:
            anchor_line = message_ranges[self.cursor_msg_idx][0]

        # 右侧详情面板：把 content viewport 与右侧详情逐行并排（左侧不动）
        if split_right is not None:
            from .ui.layout import compose_split
            right_w = min(50, max(32, width // 3))
            capacity = max(1, height - len(top_lines) - len(bottom_lines))
            # 用与非分栏一致的锚点裁剪，保证光标行可见、左侧不跳
            if anchor_line is not None and len(content_lines) > capacity:
                start = max(0, min(anchor_line - capacity // 2, len(content_lines) - capacity))
                visible = content_lines[start:start + capacity]
            else:
                visible = content_lines[-capacity:] if len(content_lines) > capacity else list(content_lines)
            visible = list(visible) + [""] * max(0, capacity - len(visible))
            merged = compose_split(visible, split_right, total_width=width, right_width=right_w)
            frame = compose_frame(
                top_lines, merged, bottom_lines,
                width=width, height=height, scroll_offset=0,
                input_cursor_col=input_cursor_col,
                input_rows_from_bottom=len(mode_chip_line),
                hide_cursor=self._panel_owns_input(),
            )
        else:
            frame = compose_frame(
                top_lines,
                content_lines,
                bottom_lines,
                width=width,
                height=height,
                scroll_offset=self.viewport_offset,
                anchor_line=anchor_line,
                input_cursor_col=input_cursor_col,
                input_rows_from_bottom=len(mode_chip_line),
                hide_cursor=self._panel_owns_input(),
            )
        self.last_frame = frame
        sys.stdout.write(frame_to_ansi(frame))
        sys.stdout.flush()

    def _handle_terminal_resize(self, _signum=None, _frame=None):
        """Recompose immediately when the terminal sends SIGWINCH."""
        if self.running:
            self.render()

    def _interaction_hint(self) -> str:
        """交互区提示（输入框上方，随当前交互状态变；无交互时返回空=默认提示）。"""
        if self.state.pending_requirement:
            return f"{Color.cyan()}需求收集 ▸ ↑↓ 选项 · Enter 选择/下一题 · Tab 切题 · 到 提交 处 Enter 提交 · Esc 暂停{Style.RESET}"
        if self.pending_mode_picker:
            return f"{Color.cyan()}切换模式 ▸ ↑↓ 选择 · Enter 切换（保留会话）· Esc 取消{Style.RESET}"
        if self.pending_exit:
            return f"{Color.yellow()}退出运行 ▸ ↑↓ 选择 · Enter 确认 · Esc 取消{Style.RESET}"
        if self.pending_plan_panel:
            # 面板自身已渲染 "Plan ▸ …" 头 + 操作提示；此处不再重复一行"计划确认 ▸"。
            return ""
        if self.pending_wait_block:
            return f"{Color.yellow()}等待应答 ▸ 在下方面板选择或输入 · Esc 保持暂停{Style.RESET}"
        # doc 16：alive workflow 运行中——提示 F9 可开调试；已开则显 DEBUG 标识。
        ar = self.alive_run
        if ar and ar.get("phase") == "workflow":
            if ar.get("debug"):
                return (f"{Style.BG_YELLOW}{Style.BLACK} DEBUG {Style.RESET} "
                        f"{Color.magenta()}node 级调试中{Style.RESET} "
                        f"{Style.DIM}· F10 下一步 · F5 执行完 · F9 关{Style.RESET}")
            if self._alive_active():
                return (f"{Color.magenta()}专项运行中{Style.RESET} "
                        f"{Style.DIM}· {Color.amber()}F9{Style.RESET}{Style.DIM} 开 node 调试(单步执行){Style.RESET}")
        return ""

    def _cursor_op_detail_lines(self, width: int) -> list:
        """doc 14 J4：NORMAL 浏览时，光标所在 op 的展开详情（右侧面板用）。"""
        idx = self.cursor_msg_idx
        if not (0 <= idx < len(self.stream.messages)):
            return []
        m = self.stream.messages[idx]
        if not m.op:
            return []
        op = m.op
        right_w = min(50, max(32, width // 3))
        from .ui.waterfall import render_tree
        header_name = op.name_zh or op.name_en or op.label
        lines = [f"{Color.cyan()}{Style.BOLD}{header_name}{Style.RESET}"]
        meta = []
        if op.duration:
            meta.append(f"耗时 {op.duration}")
        if not op.kind or op.kind == "op":
            meta.append(f"状态 {op.symbol}")
        if op.wait_panel:
            meta.append(f"→ {op.wait_panel}")
        if meta:
            lines.append(f"{Style.DIM}{' · '.join(meta)}{Style.RESET}")
        lines.append("")
        if op.sections:
            for ln in render_tree(op.sections, prefix=""):
                lines.append(f"{Style.DIM}{ln}{Style.RESET}")
        elif op.inline_hint:
            for h in op.inline_hint:
                lines.append(f"{Style.DIM}{h}{Style.RESET}")
        else:
            lines.append(f"{Style.DIM}（该项无更多细节）{Style.RESET}")
        lines.append("")
        lines.append(f"{Style.DIM}j/k 移动光标 · T 打开 trace · i 回到输入{Style.RESET}")
        return lines

    def _open_inspector(self):
        """图50：新增 web inspector 模式——把当前 run 轨迹渲染成看板网页并用浏览器打开。

        不覆盖 ESC 全屏浏览；F12 或 /inspect 触发。起本地 http 服务（后台线程），
        webbrowser 打开。数据吸收 session.jsonl 字段（Summary/Payload/Result/Schema/Timing）。
        """
        if not self._in_run_scope():
            self.handler.error("inspector.scope",
                               "Web Inspector 只在 run scope 可用（先 /run 起运行）。")
            return
        try:
            from . import inspector as _insp
            import webbrowser
            traj = _insp.build_trajectory(self)
            server = _insp.InspectorServer.ensure(traj)
            opened = False
            if sys.stdout.isatty():
                try:
                    opened = webbrowser.open(server.url)
                except Exception:
                    opened = False
            self.handler.ok("inspector.opened", [
                f"url        {server.url}",
                f"events     {len(traj['events'])}",
                ("browser    opened" if opened else "browser    open manually（见 url）"),
                "note       看板式开发者轨迹（Summary/Payload/Result/Schema/Timing）",
            ], tier="developer")
            self.flash = f"INSPECTOR · {server.url}"
            self.flash_kind = "ok"
            self.flash_until = time.time() + 3.0
        except Exception as exc:
            self.handler.error("inspector.failed", f"detail     {exc}")

    def _input_line(self):
        """Return the fixed bottom row and the cursor's visible column."""
        if self.state.edit_mode == "INSERT":
            prefix = self._input_prefix()
            # 图47：输入框为空时显示占位提示（Enter 即采用），有输入则显示输入
            if not self.editor.buffer:
                ph = self._input_placeholder()
                if ph:
                    line = f"{prefix}{Style.DIM}{ph}{Style.RESET}"
                    return line, visible_width(prefix)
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
            # doc 16：alive 计划确认 = 普通 prompt 输入框（绿色，无 ⏸ 暂停标）。
            if getattr(self, "pending_plan_is_alive", False):
                return f"{Color.green()}{Style.BOLD}{self._prompt_label()} ▸{Style.RESET} "
            return f"{Color.yellow()}⏸ {self._prompt_label()} ▸{Style.RESET} "
        elif run_state == "interrupt_choice":
            return f"{Color.red()}⚡ {self._prompt_label()} ▸{Style.RESET} "
        elif run_state == "executing":
            return f"{Color.blue()}▸ {self._prompt_label()} ▸{Style.RESET} "
        return f"{Color.green()}{Style.BOLD}{self._prompt_label()} ▸{Style.RESET} "

    def _input_placeholder(self) -> str:
        """图47/48：输入框为空时的建议 prompt（Enter 即采用）。按上下文给不同示例。"""
        # doc 16：alive 计划确认——空 Enter 即"接受"，占位提示引导 Claude Code 式交互。
        if (self.state.run_state in ("plan_review", "plan_paused")
                and getattr(self, "pending_plan_is_alive", False)):
            return "可以，开始"
        # workflow 专项等待首个 prompt：给专项相关示例
        pw = self.state.pending_workflow_run
        if pw and pw.get("stage") == "waiting_prompt":
            return "第 9 页改成客户联合工作坊"
        # 主 Run 等待 prompt（auto 自动协作）：始终给一个可直接 Enter 的建议 prompt
        if (self.state.run_state == "waiting_prompt"
                and self._in_run_scope()
                and getattr(self.state, "run_kind", "") not in ("node",)
                and not self.pending_wait_block
                and not self.pending_plan_panel):
            return "做一份 12 页东京—京都企业客户提案"
        return ""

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
    # ================================================================
    # 外部编辑器挂起/恢复（调用系统 vim）
    # ================================================================
    def suspend_tui(self):
        """挂起 TUI：退出 alt-screen、关鼠标、显示光标、恢复 cooked termios。

        供 edit 调外部 vim 前调用；返回是否成功挂起（仅真实 TTY）。
        """
        if not sys.stdout.isatty() or not getattr(self, "_tui_active", False):
            return False
        ti = getattr(self, "_terminal_input", None)
        if ti is not None:
            ti.__exit__(None, None, None)   # 恢复 cooked 模式
        sys.stdout.write("\033[?1006l\033[?1000l" + Style.SHOW_CURSOR + "\033[?1049l")
        sys.stdout.flush()
        self._tui_active = False
        return True

    def resume_tui(self):
        """从外部编辑器返回后恢复 TUI：重进 alt-screen、raw 模式、全量重绘。"""
        if not sys.stdout.isatty():
            return
        sys.stdout.write("\033[?1049h\033[2J\033[H\033[?1000h\033[?1006h" + Style.HIDE_CURSOR)
        sys.stdout.flush()
        ti = getattr(self, "_terminal_input", None)
        if ti is not None:
            ti.__enter__()                  # 重新进入 raw 模式
        self._tui_active = True
        self.last_frame = None              # 强制全量重绘
        self.render()

    def edit_file_in_external_vim(self, full_path: str) -> str:
        """挂起 TUI → 运行 $EDITOR/vim 编辑真实文件 → 恢复 TUI。

        返回：'edited'（成功打开并返回）/ 'no_tty'（非 TTY，调用方回退预览）/
              'no_editor'（找不到编辑器）/ 'error:<msg>'。
        """
        import shutil as _shutil, subprocess as _sub, os as _os
        launcher = _os.environ.get("VISUAL") or _os.environ.get("EDITOR")
        if not launcher:
            launcher = "vim" if _shutil.which("vim") else (_shutil.which("vi") or "")
        if not launcher:
            return "no_editor"
        if not sys.stdout.isatty():
            return "no_tty"
        suspended = self.suspend_tui()
        try:
            import shlex as _shlex
            _sub.run([*_shlex.split(launcher), full_path])
            return "edited"
        except Exception as exc:
            return f"error:{exc}"
        finally:
            if suspended:
                self.resume_tui()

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
            with TerminalInput(sys.stdin) as base_input:
                terminal_input = _TickingInput(self, base_input)
                # base_input 是真正持有 termios raw 的对象；suspend_tui 需用它恢复 cooked。
                self._terminal_input = base_input
                self._tui_active = True
                while self.running:
                    self.render()
                    try:
                        if self.state.edit_mode == "INSERT":
                            self._insert_loop(terminal_input)
                        else:
                            self._normal_loop(terminal_input)
                    except (KeyboardInterrupt, SystemExit):
                        raise
                    except Exception as exc:
                        # 单次按键处理异常不应冻结输入循环——落一条可见错误后继续
                        try:
                            self.handler.error("input.key.error", f"detail     {exc}")
                        except Exception:
                            pass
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

        # doc 14 H1：Shift+Tab 循环预览切换（角标显示下一个目标，不立即执行）
        if key == le.KEY_SHIFT_TAB:
            self._shift_tab_switch_mode()
            return

        # 图50：F12 打开 web inspector 看板（新增模式，不影响 ESC 全屏）
        if key == le.KEY_F12:
            self._open_inspector()
            self.render(); return

        # doc 16：step 模式下 F5 单步推进运行态（演示/截图逐步）。
        # 仅当有活跃 alive_run 时拦截，不影响 workflow 调试的 F5。
        if key == le.KEY_F5 and self.stream_mode == "step" and self._alive_active():
            self.step_tick()
            self.render(); return

        # doc 16：alive workflow node 级调试（Python debug 式）。
        ar = self.alive_run
        if ar and ar.get("phase") == "workflow":
            if key == le.KEY_F9:                       # F9：开/关调试
                self.handler.alive_debug_toggle()
                self.render(); return
            if ar.get("debug"):
                if key == le.KEY_F10:                  # F10：执行下一个 node
                    self.handler.alive_debug_step()
                    self.render(); return
                if key == le.KEY_F5:                   # F5：继续执行到结束
                    self.handler.alive_debug_continue()
                    self.render(); return
                if key == le.KEY_SHIFT_F5:             # Shift+F5：停止运行
                    self.handler.alive_debug_stop()
                    self.render(); return

        # doc 16：详情页激活时，Ctrl+O / Esc 返回；↑↓/PgUp/PgDn 滚动全文。
        if getattr(self, "detail_page", False):
            if key in ("\x0f", le.KEY_ESC):
                self.detail_page = False; self.detail_offset = 0
                self.render(); return
            if key in (le.KEY_UP, le.KEY_WHEEL_UP, "k"):
                self.detail_offset += 2; self.render(); return
            if key in (le.KEY_DOWN, le.KEY_WHEEL_DOWN, "j"):
                self.detail_offset = max(0, self.detail_offset - 2); self.render(); return
            if key == le.KEY_PAGE_UP:
                self.detail_offset += 12; self.render(); return
            if key == le.KEY_PAGE_DOWN:
                self.detail_offset = max(0, self.detail_offset - 12); self.render(); return
            return  # 详情页吞掉其它键
        # doc 16：Ctrl+O 进入全屏运行详情页（工具输出全文，对齐 Claude Code transcript）。
        # 只要在 run scope 就进页面——即使暂无工具输出也进（页面显示占位），
        # 避免"按了没反应/只暂停"的困惑（reveal 时序下早期可能还没工具 op）。
        if key == "\x0f" and self._in_run_scope():
            self.detail_page = True; self.detail_offset = 0
            self.render(); return
        # doc 16：Ctrl+T 折叠/展开底部 Todo 清单（run in progress 时默认折叠为一行）。
        if key == "\x14" and self._in_run_scope():
            self.todo_collapsed = not getattr(self, "todo_collapsed", True)
            self.render(); return

        # M7：workflow 调试模式 — Python debugger 快捷键（node 级分步）
        pw = self.state.pending_workflow_run
        if pw and pw.get("stage") == "debug" and pw.get("debug_metro"):
            if key == le.KEY_F5:            # 继续执行（跑到结束）
                self.handler.resolve_pending_workflow_run("跑到结束")
                nav = self.stream.navigable_ops()
                self.cursor_msg_idx = nav[-1] if nav else -1
                self.render(); return
            if key == le.KEY_F10:           # 单步：执行下一个 node
                self.handler.resolve_pending_workflow_run("继续")
                nav = self.stream.navigable_ops()
                self.cursor_msg_idx = nav[-1] if nav else -1
                self.render(); return
            if key == le.KEY_F11:           # 进入当前 node（node 内不可再分步，等同重跑本步查看细节）
                self.handler.resolve_pending_workflow_run("重跑本步")
                nav = self.stream.navigable_ops()
                self.cursor_msg_idx = nav[-1] if nav else -1
                self.render(); return
            if key == le.KEY_SHIFT_F5:      # 停止运行
                self.handler.resolve_pending_workflow_run("终止")
                nav = self.stream.navigable_ops()
                self.cursor_msg_idx = nav[-1] if nav else -1
                self.render(); return

        # /switch 模式列表 picker（doc 14 I6）
        if self.pending_mode_picker:
            opts = self.pending_mode_picker.get("options", [])
            if key in (le.KEY_UP, "k"):
                self.pending_mode_picker["index"] = (self.pending_mode_picker["index"] - 1) % len(opts)
                self.render(); return
            if key in (le.KEY_DOWN, "j"):
                self.pending_mode_picker["index"] = (self.pending_mode_picker["index"] + 1) % len(opts)
                self.render(); return
            if key in (le.KEY_ENTER, "\n"):
                target = opts[self.pending_mode_picker["index"]][0]
                self.pending_mode_picker = None
                self.handler.apply_mode_picker(target)
                nav = self.stream.navigable_ops()
                self.cursor_msg_idx = nav[-1] if nav else -1
                self.render(); return
            if key == le.KEY_ESC:
                self.pending_mode_picker = None
                self.render(); return
            return

        # Confirm/Choice/Approval 等待块 footer（doc 14 L2）
        if self.pending_wait_block and self.pending_wait_block.get("option_list"):
            wb = self.pending_wait_block
            opts = wb.get("option_list", [])
            if key in (le.KEY_UP, "k"):
                wb["index"] = (wb.get("index", 0) - 1) % len(opts)
                self.render(); return
            if key in (le.KEY_DOWN, "j"):
                wb["index"] = (wb.get("index", 0) + 1) % len(opts)
                self.render(); return
            if key in (le.KEY_ENTER, "\n"):
                answer = opts[wb.get("index", 0)][0]
                self.handler.resolve_wait_block(answer)
                nav = self.stream.navigable_ops()
                self.cursor_msg_idx = nav[-1] if nav else -1
                self.render(); return
            if key == le.KEY_ESC:
                self.render(); return   # 保持暂停
            return

        # open 项目选择 picker（doc 14 L1）
        if self.pending_open_picker:
            opts = self.pending_open_picker.get("options", [])
            if not opts:
                self.pending_open_picker = None; return
            if key in (le.KEY_UP, "k"):
                self.pending_open_picker["index"] = (self.pending_open_picker["index"] - 1) % len(opts)
                self.render(); return
            if key in (le.KEY_DOWN, "j"):
                self.pending_open_picker["index"] = (self.pending_open_picker["index"] + 1) % len(opts)
                self.render(); return
            if key in (le.KEY_ENTER, "\n"):
                proj = opts[self.pending_open_picker["index"]][0]
                self.pending_open_picker = None
                self.handler.cmd_open(proj)
                nav = self.stream.navigable_ops()
                self.cursor_msg_idx = nav[-1] if nav else -1
                self.render(); return
            if key == le.KEY_ESC:
                self.pending_open_picker = None
                self.render(); return
            # 其它可打印字符：退出 picker、把字符交给正常输入（直接打项目名/路径）
            if len(key) == 1 and key.isprintable():
                self.pending_open_picker = None
                # 不 return，继续走行编辑

        # 退出确认小面板（doc 14 G6）
        if self.pending_exit:
            opts = self.pending_exit.get("options", [])
            if key in (le.KEY_UP, "k"):
                self.pending_exit["index"] = (self.pending_exit["index"] - 1) % len(opts)
                self.render(); return
            if key in (le.KEY_DOWN, "j"):
                self.pending_exit["index"] = (self.pending_exit["index"] + 1) % len(opts)
                self.render(); return
            if key in (le.KEY_ENTER, "\n"):
                choice = opts[self.pending_exit["index"]][0]
                kind = self.pending_exit.get("kind", "session")
                self.pending_exit = None
                if choice == "cancel":
                    self.render(); return
                if choice == "close":
                    self.handler.cmd_close("")   # 项目层退出
                elif kind == "session":
                    self.handler._confirm_session_exit(delete_session=(choice == "delete"))
                nav = self.stream.navigable_ops()
                self.cursor_msg_idx = nav[-1] if nav else -1
                self.render(); return
            if key == le.KEY_ESC:
                self.pending_exit = None
                self.render(); return
            return

        # Plan 操作小面板（doc 14 G4 + M1）
        # doc 16：alive 富流程对齐 Claude Code —— 计划确认走输入框，不再用菜单 picker 拦截按键。
        # 直接打字 → 行编辑器 → 提交 → resolve_plan_panel_action(raw)。这里不拦截。
        if self.pending_plan_panel and not getattr(self, "pending_plan_is_alive", False):
            pp = self.pending_plan_panel
            opts = pp.get("options", [])
            idx = pp.get("index", 0)
            # M1：光标在"对话修改"行时，可打印字符直接进入输入（不用先按Enter）
            if idx == 1 and len(key) == 1 and key.isprintable() and not pp.get("typing"):
                pp["typing"] = True
                pp["buffer"] = key  # 首字符直接入缓冲区
                self.render(); return
            if pp.get("typing"):
                if key in (le.KEY_ENTER, "\n"):
                    text = pp.get("buffer", "").strip()
                    self.pending_plan_panel = None
                    if text:
                        self.handler.apply_plan_feedback(text)
                    else:
                        # 空输入返回选项
                        self.pending_plan_panel = {"index": 1, "typing": False, "buffer": "",
                                                   "options": pp["options"]}
                    self.render(); return
                if key == le.KEY_ESC:
                    pp["typing"] = False; pp["buffer"] = ""
                    self.render(); return
                if key in (le.KEY_BACKSPACE, "\x7f", "\b"):
                    pp["buffer"] = pp.get("buffer", "")[:-1]
                    self.render(); return
                if len(key) == 1 and key.isprintable():
                    pp["buffer"] = pp.get("buffer", "") + key
                    self.render(); return
                return
            if key in (le.KEY_UP, "k"):
                pp["index"] = (pp["index"] - 1) % len(opts)
                self.render(); return
            if key in (le.KEY_DOWN, "j"):
                pp["index"] = (pp["index"] + 1) % len(opts)
                self.render(); return
            if key in (le.KEY_ENTER, "\n"):
                choice = opts[pp["index"]][0]
                if choice == "other":
                    pp["typing"] = True; pp["buffer"] = ""
                    self.render(); return
                # accept
                self.pending_plan_panel = None
                self.handler.resolve_plan_panel_action("Accept and execute")
                nav = self.stream.navigable_ops()
                self.cursor_msg_idx = nav[-1] if nav else -1
                self.render(); return
            if key == le.KEY_ESC:
                self.render(); return  # 保持等待
            return
        # New 项目向导：独立交互面板，全权接管按键（输入框不参与）。
        if self.state.pending_new:
            if self._handle_new_wizard_key(key):
                return

        # doc 14：问卷面板拦截方向/Tab/Space/Enter/Esc（Submit 走文本提交）
        if self.state.pending_requirement and not self.editor.buffer.strip():
            if self._handle_requirement_key(key):
                return

        if self._handle_pending_picker_key(key):
            return

        act = le.process_key(self.editor, key, now=time.time(),
                             completion_open=self.comp_open)

        if act.kind == "submit":
            text = act.text
            # 图47：输入框为空时 Enter 采用占位提示的建议 prompt
            if not text.strip():
                ph = self._input_placeholder()
                if ph:
                    text = ph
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
            # doc 16：进开发者轨迹视图，光标落在 developer 层第一个 op（顶层 Turn/Workflow），
            # 否则光标在不显示的 user 层，j/k/Enter 点不动。
            self.viewport_offset = 0
            plan_idx = self._latest_editable_plan_index()
            if plan_idx is not None:
                self.cursor_msg_idx = plan_idx
            else:
                dev_nav = self.stream.navigable_ops(developer_only=self._in_dev_trajectory())
                self.cursor_msg_idx = dev_nav[0] if dev_nav else -1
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

    def _handle_new_wizard_key(self, key: str) -> bool:
        """New 向导全阶段按键：name/path 打字、template 方向选、overwrite y/n、Esc 任意阶段取消。

        全部在交互区面板作答；不写 stream、不用输入框提交，聚焦干净。
        """
        pend = self.state.pending_new or {}
        stage = pend.get("stage", "name")

        # Esc 任意阶段取消新建
        if key == le.KEY_ESC:
            le.set_text(self.editor, "")
            self.comp_open = False
            self.state.pending_new = None
            self.state.save()
            self.handler.ok("new.cancelled", ["scope     devkit"])
            self.render(); return True

        if stage in ("name", "path"):
            if key in (le.KEY_ENTER, "\n"):
                value = self.editor.buffer.strip()
                le.set_text(self.editor, "")
                self.comp_open = False
                self.handler.resolve_pending_new(value)
                self.render(); return True
            if key in (le.KEY_BACKSPACE, "\x7f", "\b"):
                le.set_text(self.editor, self.editor.buffer[:-1])
                self.render(); return True
            if len(key) == 1 and key.isprintable():
                le.set_text(self.editor, self.editor.buffer + key)
                self.render(); return True
            return True  # 吞掉其它键，保持面板聚焦

        if stage == "template":
            opts = self.handler._new_template_options()
            idx = int(pend.get("index", 1))
            if key in (le.KEY_UP, "k"):
                pend["index"] = (idx - 1) % len(opts); self.state.save()
                self.render(); return True
            if key in (le.KEY_DOWN, "j"):
                pend["index"] = (idx + 1) % len(opts); self.state.save()
                self.render(); return True
            if key in (le.KEY_ENTER, "\n"):
                self.handler.resolve_pending_new("")   # 空=采用当前 index
                self.render(); return True
            # 直接打模板名
            if len(key) == 1 and key.isprintable():
                names = [n for n, _ in opts]
                # 支持首字母快选
                for n in names:
                    if n.startswith(key.lower()):
                        pend["index"] = names.index(n); self.state.save()
                        break
                self.render(); return True
            return True

        if stage in ("overwrite", "open"):
            if key in ("y", "Y"):
                self.handler.resolve_pending_new("y"); self.render(); return True
            if key in ("n", "N"):
                self.handler.resolve_pending_new("n"); self.render(); return True
            return True

        return True

    def _handle_pending_picker_key(self, key: str) -> bool:
        picker_stages = {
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
                    self.stream.add(f"{Color.green()}{Style.BOLD}New ▸{Style.RESET} esc",
                                    msg_type="command", navigable=False)
                    self.stream.add("", navigable=False)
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

        # doc 14 K6：Editor 页用 vim 心智——i 插入 · : ex(:w/:wq/:q!) · / 搜索 · j/k 滚动。
        # Esc 只从 INSERT 回 Editor-NORMAL，不触发瀑布流浏览、不 _set_expand。
        if self.state.current_scope == "page" and self.state.current_page == "Editor":
            raw = readchar.readkey()
            key = le.normalize_readchar_key(raw)
            if key in ("i", "a"):
                self._switch_mode("INSERT"); return
            if key == ":":
                self.ex_active = True; self.ex_buffer = ""; return
            if key == "/":
                self.search_active = True; self.search_buffer = ""; self.search_matches = []; return
            if key in ("j", le.KEY_DOWN):
                self._scroll_viewport(-1); return
            if key in ("k", le.KEY_UP):
                self._scroll_viewport(+1); return
            if key == le.KEY_ESC:
                # 已在 Editor-NORMAL：提示用 :wq/:q! 退出（vim 心智）
                self.handler.msg(f"{Style.DIM}Editor：:w 保存 · :wq 保存并退出 · :q! 放弃退出{Style.RESET}")
                return
            return

        raw = readchar.readkey()
        key = le.normalize_readchar_key(raw)
        # doc 16：ESC 开发者轨迹视图（developer_only）导航必须用 developer 层 nav 集，
        # 否则光标落在不显示的 user 层 op 上，j/k/Enter 全部"点不动"。
        dev_only = self._in_dev_trajectory()
        nav = self.stream.navigable_ops(developer_only=dev_only)

        # 图50：F12 打开 web inspector 看板（NORMAL 开发者瀑布流里也可触发）
        if key == le.KEY_F12:
            self._open_inspector()
            return

        if self._handle_plan_normal_key(key):
            return

        if key == "i" or key == "a":
            self._switch_mode("INSERT")
        elif key in ("j", le.KEY_DOWN):
            self._move_cursor(nav, +1)
        elif key in ("k", le.KEY_UP):
            self._move_cursor(nav, -1)
        elif key == le.KEY_SHIFT_UP:
            # M3：Shift+↑ 跳到上一个轮次的开头（╌ 分隔线前）
            self._jump_turn(-1)
        elif key == le.KEY_SHIFT_DOWN:
            # M3：Shift+↓ 跳到下一个轮次的开头
            self._jump_turn(+1)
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
            # M3：Enter 展开/折叠当前 op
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
            # K3：全屏浏览页 Esc/i/a 干净退回 INSERT 输入（不折叠光标 op）
            self._switch_mode("INSERT")
        elif key == le.KEY_SHIFT_ENTER:
            # M3：Shift+Enter 跳到下一个错误并展开（多次=下一个）；无错误则展开当前
            self._jump_error_and_expand()
        elif key == le.KEY_ALT_ENTER:
            self._toggle_expand()
        elif key == "\x0f":
            # M3：Ctrl+O 打开光标所在 op 的 trace（替代旧 T 键）
            self.handler._ex_open_trace()
        elif key == "W":
            self._jump(self.stream.warning_ops(), +1)
        elif key == ":":
            # 进入 ex 命令行
            self.ex_active = True
            self.ex_buffer = ""
        elif key == "/":
            # M4：进入 /pattern 搜索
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
            # 无可导航 op（例如只运行了 setup、还没有瀑布流内容）：j/k 退化为翻页滚动，
            # 避免开发者瀑布流"所有键无反应"的错觉。
            self._scroll_viewport_lines(-delta * 3)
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
        """Scroll Stream rows, clamped like Claude Code's ScrollBox。

        doc 16 修复：render_rows 必须用与当前渲染路径**一致**的 developer_mode——
        INSERT 运行态是用户视图（developer_mode=False），NORMAL 全屏是开发者视图
        （developer_mode=True）。否则行数不一致（16 vs 53）→ max_offset 算错 → over-scroll
        把内容推出屏幕、下方空白（"向上滚动内容消失"）。
        """
        is_normal = self.state.edit_mode == "NORMAL"
        rows, _ = self.stream.render_rows(
            cursor_msg_idx=self.cursor_msg_idx,
            normal_mode=is_normal,
            developer_mode=is_normal,   # 与 _render_frame 的用户/开发者视图一致
            frame=self.animation_frame,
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
        """数字键 1-3：把最后一个轮次压/展到指定层级（1=step,2=node,3=op）。

        默认只作用最后一次对话轮次；更早轮次需用光标跳转 + Enter 单独展开/折叠。
        """
        start = self.stream.last_round_start()
        self.stream.set_collapsed_by_depth(depth, start_index=start)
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

    def _jump_turn(self, direction: int):
        """M3：Shift+↑↓ 按对话轮次跳转——定位到前/后一个 ╌ 分隔线之后的第一个可导航 op。"""
        messages = self.stream.messages
        nav = self.stream.navigable_ops()
        if not nav:
            return
        cur = self.cursor_msg_idx
        # 找所有轮次分界点（╌ 分隔线后的第一个 navigable op）
        turn_starts = []
        for i in range(len(messages)):
            m = messages[i]
            if '╌' in (m.text or '') and not m.op:
                # 找该分隔线之后第一个 navigable op
                nxt = next((ni for ni in nav if ni > i), None)
                if nxt is not None and nxt not in turn_starts:
                    turn_starts.append(nxt)
        if not turn_starts:
            # 无分隔线：直接跳到首/末可导航 op
            self.cursor_msg_idx = nav[0] if direction < 0 else nav[-1]
            self.render()
            return
        if direction < 0:
            nxt = next((t for t in reversed(turn_starts) if t < cur), turn_starts[-1])
        else:
            nxt = next((t for t in turn_starts if t > cur), turn_starts[0])
        self.cursor_msg_idx = nxt
        self.render()

    def _jump_error_and_expand(self):
        """M3：Shift+Enter 跳到下一个错误 op 并展开（多次=下一个）；无错误则展开当前。"""
        errs = self.stream.error_ops()
        if not errs:
            self._toggle_expand()
            return
        nxt = next((i for i in errs if i > self.cursor_msg_idx), errs[0])
        self.cursor_msg_idx = nxt
        m = self.stream.messages[nxt]
        if m.op and m.op.sections:
            m.op.expanded = True   # 已展开则保持展开，折叠则展开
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
                ("Shift+Enter", "下一个 ✗ 错误 OP（定位并展开）"),
                ("W", "下一个 ⚠ 警告 OP"),
                ("Ctrl+O", "打开当前 OP 所在 trace"),
                ("Shift+↑ / ↓", "按对话轮次跳转"),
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


    # ================================================================
    # doc 16：运行态 tick 泵 —— 主循环 idle 等键时定时推进 alive_run
    # ================================================================
    def _alive_active(self) -> bool:
        """存在未结束、未暂停的运行态流（需要 auto tick 持续推进）。"""
        ar = self.alive_run
        return bool(ar and not ar.get("paused") and ar.get("i", 0) < len(ar.get("timeline", [])))

    def _has_expandable_alive(self) -> bool:
        """瀑布流里是否有带工具输出（detail_lines）的 alive op，可供 Ctrl+O 展开。"""
        for m in self.stream.messages:
            op = m.op
            if op and getattr(op, "detail_lines", None):
                return True
        return False


    def _pump_once(self):
        """推进一帧：auto 模式 tick 一步 + 轮换动画帧 + 重绘。"""
        if self.stream_mode == "auto" and self._alive_active():
            try:
                self.handler.tick()
            except Exception as exc:
                try:
                    self.handler.error("tick.error", f"detail     {exc}")
                except Exception:
                    pass
        self.animation_frame += 1
        self.render()

    def _wants_auto_tick(self) -> bool:
        """auto 模式且有活跃运行态流时，主循环应以定时方式醒来 pump。

        详情页打开、或 workflow 调试在 node 断点暂停时，冻结推进（等 F10/F5）。"""
        if getattr(self, "detail_page", False):
            return False
        ar = self.alive_run
        if ar and ar.get("debug") and ar.get("debug_paused"):
            return False
        return self.stream_mode == "auto" and self._alive_active()

    def step_tick(self):
        """step 模式：把推进权交给按键（演示/截图逐步）。"""
        self.handler.tick()
        self.animation_frame += 1


class _TickingInput:
    """包装 TerminalInput：readkey() 在等键期间按 tick_interval 定时 pump 运行态。

    对上层（_insert_loop/_normal_loop）透明——仍是"阻塞拿到一个键"，
    只是在 auto 模式有活跃 alive_run 时，等键的空档用来推进 tick+动画帧。
    审批真实暂停（paused）或无运行态流时退化为纯阻塞读，零 CPU 轮询。
    """

    def __init__(self, app, base):
        self.app = app
        self.base = base
        self.fd = base.fd

    def readkey(self) -> str:
        while True:
            if not self.app._wants_auto_tick():
                return self.base.readkey()
            ready, _, _ = select.select([self.fd], [], [], self.app.tick_interval)
            if ready:
                return self.base.readkey()
            # 定时器到点、无按键：推进一帧后继续等
            self.app._pump_once()


def main():
    app = DevKitApp()
    app.run()


if __name__ == "__main__":
    main()
