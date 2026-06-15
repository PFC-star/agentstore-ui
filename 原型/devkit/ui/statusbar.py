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
        elif run_state == "plan_review":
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

    # Hint line — context sensitive
    if state.edit_mode == "INSERT":
        if run_state == "executing":
            hint = f"{Style.DIM}/diff 查看变更 · /run --end 结束 · Ctrl+C 中断{Style.RESET}"
        elif run_state == "waiting_prompt":
            hint = f"{Style.DIM}纯文本=下一轮 prompt · /test · /diff · /submit · Esc=NORMAL{Style.RESET}"
        elif run_state in ("waiting", "waiting_approval"):
            hint = f"{Color.yellow()}输入 y/n/a/t/d 回答 · /skip 跳过{Style.RESET}"
        elif run_state == "waiting_user":
            hint = f"{Color.yellow()}输入自然语言回答 · /skip 跳过{Style.RESET}"
        elif run_state == "plan_review":
            hint = f"{Color.yellow()}/approve 批准 · /run plan-edit/del/add 修改 · /reject 放弃{Style.RESET}"
        elif run_state == "interrupt_choice":
            hint = f"{Color.red()}K=Keep · R=Revert · C=Continue{Style.RESET}"
        else:
            hint = f"{Style.DIM}Tab=补全 · ↑↓=历史 · @file · !bash · #memo · Esc=NORMAL · ?=帮助{Style.RESET}"
    else:
        hint = f"{Style.DIM}j↑ k↓ · Enter=展开 · c=折叠 · E=✗错误 · W=⚠警告 · T=trace · /=搜索 · :=ex · i=INSERT{Style.RESET}"

    if right:
        return f"{sep}\n{mode}   {right}\n{hint}"
    return f"{sep}\n{mode}   {hint}"
