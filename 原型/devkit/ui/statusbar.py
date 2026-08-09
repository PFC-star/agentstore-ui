"""Statusbar 渲染（§2.1 / 附录 A）— 升级版。"""

import os
from ..style import Style, Color


def _tw() -> int:
    try:
        return os.get_terminal_size().columns
    except Exception:
        return 80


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


def render_todo_strip(state, width: int = None) -> str:
    """doc 14：沉底的紧凑纵向 Todo strip。node 单跑时隐藏（无 run_todos）。

    每步一行：状态符号 + 中文名 + 右侧耗时；superseded 步置灰划线。
    """
    todos = getattr(state, "run_todos", None) or []
    if not todos:
        return ""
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
        elif run_state in ("plan_review", "plan_paused"):
            if getattr(state, "plan_control", "") == "locked":
                hint = f"{Color.yellow()}Plan ▸ 接受并执行 / 其它信息；locked 用对话补充，不进入 user.ask{Style.RESET}"
            elif run_state == "plan_paused" or getattr(state, "plan_phase", "") == "approved":
                hint = f"{Color.yellow()}Plan ▸ s step current · c continue from current · Exit run{Style.RESET}"
            else:
                hint = f"{Color.yellow()}Plan ▸ j/k · Start execution · Other information · e Editor · Exit run{Style.RESET}"
        elif run_state == "interrupt_choice":
            hint = f"{Color.red()}K=Keep · R=Revert · D=Diff · C=Continue · E=Exit{Style.RESET}"
        else:
            hint = f"{Style.DIM}Tab=补全 · ↑↓=历史 · @file · !bash · #memo · Esc=NORMAL · ?=帮助{Style.RESET}"
    else:
        hint = f"{Style.DIM}j↑ k↓ · Enter=展开 · c=折叠 · E=✗错误 · W=⚠警告 · T=trace · /=搜索 · :=ex · i=INSERT{Style.RESET}"

    if right:
        return f"{sep}\n{mode}   {right}\n{hint}"
    return f"{sep}\n{mode}   {hint}"
