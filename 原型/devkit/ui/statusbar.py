"""Statusbar 渲染（§2.1 / 附录 A）— 升级版。"""

import os
from ..style import Style, Color, ctx_color, visible_width


def _tw() -> int:
    try:
        return os.get_terminal_size().columns
    except Exception:
        return 80


def render_context_line(state, width: int = None, hint: str = "", app=None) -> str:
    """交互区提示行（输入框上方，doc 14 J1）：左=当前状态的命令/交互提示，右=ctx 用量。

    hint 随 run_state 变化（交互时换成该交互的提示，交互完清空恢复默认）。
    """
    w = width or _tw()
    ctx = getattr(state, "session_ctx", 0)
    cost = getattr(state, "session_cost", 0.0)
    right = f"{ctx_color(ctx)}{ctx}% 上下文已用{Style.RESET}  {Color.gray()}·{Style.RESET}  {Style.DIM}${cost:.2f}{Style.RESET}"
    if hint:
        left = hint
    elif getattr(state, "run_state", "") in ("executing", "waiting_approval", "waiting_user"):
        # doc 16：运行中提示展开/折叠快捷键（对齐 Claude Code）。
        left = (f"{Style.DIM}Ctrl+O 展开工具输出 · Ctrl+T 展开任务清单 · "
                f"↑ 滚动瀑布流 · Esc 浏览{Style.RESET}")
    else:
        # 默认：命令 + 浏览 + 切换提示
        left = (f"{Style.DIM}/help 命令 · Esc 浏览瀑布流 · Tab 补全 · "
                f"Shift+Tab 循环切模式 · /switch 选模式{Style.RESET}")
    gap = max(1, w - visible_width(left) - visible_width(right))
    return f"{left}{' ' * gap}{right}"


def render_mode_chip_line(state, width: int = None, preview: str = None) -> str:
    """状态区（输入框下方，doc 14 K4）：模式/workflow 名 + description 概要。

    Shift+Tab / switch 直接跳入，无预览、无问号。专项显示 workflow 的 description。
    """
    structure = getattr(state, "run_structure", "automatic") or "automatic"
    if structure == "specialized" and getattr(state, "selected_workflow", None):
        wf = state.selected_workflow
        desc = getattr(state, "selected_workflow_desc", "") or "专项处理"
        w = width or _tw()
        head = f"{Color.gray()}▸▸{Style.RESET} {Color.magenta()}{wf}{Style.RESET}  {Style.DIM}{desc}{Style.RESET}"
        return head
    plan = getattr(state, "plan_control", "none")
    approval = getattr(state, "approval_behavior", "confirm")
    cap = getattr(state, "capability_tier", "auto") or "auto"
    return (f"{Color.gray()}▸▸{Style.RESET} {Color.cyan()}auto{Style.RESET} {Style.DIM}自动协作"
            f" · plan:{plan} · approval:{approval} · capability:{cap}{Style.RESET}")


def render_mode_transition(target: str, frame: int, width: int = None) -> str:
    """渲染模式切换的中间过渡帧（§2.1：3 帧离散色阶）。"""
    w = width or _tw()
    sep = Color.gray() + "─" * w + Style.RESET
    if target == "NORMAL":
        frames = {
            1: f"{Color.green()}{Style.BOLD}-- INSERT --{Style.RESET}",
            2: f"{Color.cyan()}{Style.BOLD}-- INSERT -- → NORMAL{Style.RESET}",
            3: f"{Color.blue()}{Style.BOLD}-- NORMAL --{Style.RESET}",
        }
    else:
        frames = {
            1: f"{Color.blue()}{Style.BOLD}-- NORMAL --{Style.RESET}",
            2: f"{Color.cyan()}{Style.BOLD}-- NORMAL -- → INSERT{Style.RESET}",
            3: f"{Color.green()}{Style.BOLD}-- INSERT --{Style.RESET}",
        }
    return f"{sep}\n{frames.get(frame, frames[3])}"


def render_todo_strip(state, width: int = None, collapsed: bool = False) -> str:
    """doc 14：沉底的紧凑纵向 Todo strip。node 单跑时隐藏（无 run_todos）。

    每步一行：状态符号 + 中文名 + 右侧耗时；superseded 步置灰划线。
    doc 16：collapsed=True 时折叠为一行摘要（▸ done/total + 当前项 · Ctrl+T 展开），
    运行中默认折叠，把纵向空间让给瀑布流内容。
    """
    todos = getattr(state, "run_todos", None) or []
    if not todos:
        return ""
    if collapsed:
        w = width or _tw()
        sep = Color.gray() + "─" * w + Style.RESET
        done = sum(1 for t in todos if t.get("status") == "done")
        total = len(todos)
        running = next((t for t in todos if t.get("status") == "running"), None)
        cur = running.get("zh") if running else (todos[done].get("zh") if done < total else "完成")
        bar = (f" {Color.blue()}▸{Style.RESET} {Color.mint()}{done}/{total}{Style.RESET} "
               f"{Style.DIM}计划{Style.RESET} · {Color.sky()}{cur}{Style.RESET}"
               f"    {Style.DIM}Ctrl+T 展开{Style.RESET}")
        return f"{sep}\n{bar}"
    w = width or _tw()
    sep = Color.gray() + "─" * w + Style.RESET
    sym_map = {
        "done": f"{Color.green()}✓{Style.RESET}",
        "running": f"{Color.blue()}▸{Style.RESET}",
        "todo": f"{Color.gray()}○{Style.RESET}",
        "failed": f"{Color.red()}✗{Style.RESET}",
    }
    lines = [sep]
    for t in todos:
        status = t.get("status", "todo")
        sym = sym_map.get(status, f"{Color.gray()}○{Style.RESET}")
        zh = t.get("zh", "")
        dur = t.get("dur", "")
        if t.get("superseded"):
            zh = f"{Style.STRIKE}{Color.gray()}{zh}{Style.RESET}"
            dur = f"{Color.gray()}superseded{Style.RESET}"
        elif status == "running":
            dur = f"{Color.blue()}running{Style.RESET}" if not dur else dur
        else:
            dur = f"{Style.DIM}{dur}{Style.RESET}" if dur else ""
        lines.append(f" {sym} {zh}    {dur}")
    return "\n".join(lines)


def render_statusbar(state, width: int = None, flash: str = "", flash_kind: str = "") -> str:
    w = width or _tw()
    sep = Color.gray() + "─" * w + Style.RESET

    # Flash override (Run/Test/Submit 完成)
    if flash:
        bg = {
            "ok":   Style.BG_GREEN,
            "fail": Style.BG_RED,
            "warn": Style.BG_YELLOW,
            "info": Style.BG_CYAN,
        }.get(flash_kind, Style.BG_GREEN)
        return f"{sep}\n{bg}{Style.BOLD}{Style.WHITE}  {flash}  {Style.RESET}"

    run_state = getattr(state, "run_state", "idle")

    # Mode indicator — run-state aware
    if state.edit_mode == "INSERT":
        if run_state in ("waiting", "waiting_approval"):
            mode = f"{Color.yellow()}{Style.BOLD}⏸  APPROVAL{Style.RESET}"
        elif run_state == "waiting_user":
            mode = f"{Color.yellow()}{Style.BOLD}⏸  USER ASK{Style.RESET}"
        elif run_state in ("plan_review", "plan_paused"):
            mode = f"{Color.yellow()}{Style.BOLD}⏸  PLAN REVIEW{Style.RESET}"
        elif run_state == "interrupt_choice":
            mode = f"{Color.red()}{Style.BOLD}⚡ INTERRUPTED{Style.RESET}"
        elif run_state == "executing":
            mode = f"{Color.blue()}{Style.BOLD}▸  INSERT{Style.RESET}  {Style.DIM}run in progress{Style.RESET}"
        elif run_state == "waiting_prompt":
            mode = f"{Color.green()}{Style.BOLD}-- INSERT --{Style.RESET}  {Style.DIM}waiting for next prompt{Style.RESET}"
        else:
            mode = f"{Color.green()}{Style.BOLD}-- INSERT --{Style.RESET}"
    else:
        mode = f"{Color.blue()}{Style.BOLD}-- NORMAL --{Style.RESET}"

    # Right context (§附录 A)
    right_parts = []
    if state.current_project:
        right_parts.append(f"{Style.BOLD}{state.current_project}{Style.RESET}")
    if state.current_session:
        right_parts.append(f"{Style.DIM}{state.current_session}{Style.RESET}")
    if state.current_workspace:
        right_parts.append(f"{Style.DIM}{state.current_workspace}({state.workspace_mode}){Style.RESET}")
    ctx = state.session_ctx
    cost = state.session_cost
    if ctx > 0 or cost > 0:
        from ..style import ctx_color
        right_parts.append(f"{ctx_color(ctx)}ctx {ctx}%{Style.RESET}")
        right_parts.append(f"{Style.DIM}${cost:.2f}{Style.RESET}")
    right = f"  {Style.DIM}·{Style.RESET}  ".join(right_parts) if right_parts else ""

    # Hint line — context sensitive. Pending pickers own the input even if the
    # previous page left NORMAL mode active.
    if getattr(state, "pending_new", None):
        stage = state.pending_new.get("stage", "wizard")
        if stage == "template":
            hint = f"{Color.cyan()}New project picker: ↑↓/j/k select · Enter confirm · Esc cancel{Style.RESET}"
        else:
            hint = f"{Color.cyan()}New project wizard: type value · Enter continue · y/n confirm{Style.RESET}"
    elif getattr(state, "pending_init", None):
        stage = state.pending_init.get("stage", "wizard")
        if stage == "template":
            hint = f"{Color.cyan()}Init project picker: ↑↓/j/k select · Enter confirm · Esc cancel{Style.RESET}"
        elif stage == "confirm_overwrite":
            hint = f"{Color.cyan()}Init overwrite: y overwrite · n keep existing · Esc cancel{Style.RESET}"
        else:
            hint = f"{Color.cyan()}Init project wizard: type value · Enter continue{Style.RESET}"
    elif getattr(state, "pending_test", None):
        hint = f"{Color.cyan()}Test picker: ↑↓/j/k select · Enter confirm · Esc cancel{Style.RESET}"
    elif getattr(state, "pending_mcp", None):
        stage = state.pending_mcp.get("stage", "wizard")
        if stage in ("transport", "preset"):
            hint = f"{Color.cyan()}MCP add picker: ↑↓/j/k select · Enter confirm · Esc cancel{Style.RESET}"
        else:
            hint = f"{Color.cyan()}MCP add wizard: type value · Enter continue · Esc cancel{Style.RESET}"
    elif getattr(state, "pending_tool_import", None):
        hint = f"{Color.cyan()}Tool import picker: ↑↓/j/k select · Enter confirm · Esc cancel{Style.RESET}"
    elif getattr(state, "pending_knowledge_add", None):
        hint = f"{Color.cyan()}Knowledge add picker: ↑↓/j/k select · Enter confirm · Esc cancel{Style.RESET}"
    elif getattr(state, "pending_mode", None):
        hint = f"{Color.cyan()}Mode picker: set structure=automatic|specialized · set workflow=<id> · set plan=editable · Enter apply · Esc cancel{Style.RESET}"
    elif getattr(state, "pending_workspace", None):
        stage = state.pending_workspace.get("stage", "wizard")
        if stage in ("init_mode", "mode", "switch", "revert"):
            hint = f"{Color.cyan()}Workspace picker: ↑↓/j/k select · Enter confirm · Esc cancel{Style.RESET}"
        else:
            hint = f"{Color.cyan()}Workspace wizard: type value · Enter continue · y/n confirm{Style.RESET}"
    elif state.edit_mode == "INSERT":
        if run_state == "executing":
            hint = f"{Style.DIM}/diff 查看变更 · /exit 退出 run · Ctrl+C 中断{Style.RESET}"
        elif run_state == "waiting_prompt":
            hint = f"{Style.DIM}纯文本=下一轮 prompt · /help · /mode · /artifacts · /diff · /exit · Esc=NORMAL{Style.RESET}"
        elif run_state in ("waiting", "waiting_approval"):
            hint = f"{Color.yellow()}Approval ▸ 选择 Allow once / Deny / Details；Run slash 命令不可回答审批{Style.RESET}"
        elif run_state == "waiting_user":
            hint = f"{Color.yellow()}Choice/Input ▸ 在等待页面选择或输入；Esc 保持 run paused{Style.RESET}"
        # M2：Plan交互在上方交互区，底部不再提示
        elif run_state == "interrupt_choice":
            hint = f"{Color.red()}K=Keep · R=Revert · D=Diff · C=Continue · E=Exit{Style.RESET}"
        else:
            hint = f"{Style.DIM}Tab=补全 · ↑↓=历史 · @file · !bash · #memo · Esc=NORMAL · ?=帮助{Style.RESET}"
    else:
        hint = f"{Style.DIM}j↑ k↓ · Enter=展开 · c=折叠 · E=✗错误 · W=⚠警告 · T=trace · /=搜索 · :=ex · i=INSERT{Style.RESET}"

    if right:
        return f"{sep}\n{mode}   {right}\n{hint}"
    return f"{sep}\n{mode}   {hint}"
