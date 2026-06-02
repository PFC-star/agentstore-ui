"""Statusbar 渲染（§2.1 / 附录 A）。

格式：分隔线 + 模式标记 + 右侧上下文摘要
INSERT 绿底 / NORMAL 蓝底；右侧显示项目/session/ws/ctx/cost 或临时闪烁状态。
"""

from ..style import Style, Color


# 模式切换过渡帧（§2.1：终端不支持真渐变，用 3 帧离散色阶模拟）
def render_mode_transition(target: str, frame: int, width: int = 80) -> str:
    """渲染模式切换的中间过渡帧。

    target: 目标模式 INSERT / NORMAL
    frame: 1=起始色, 2=渐变(显示 A → B), 3=目标色
    """
    sep = Color.gray() + "─" * width + Style.RESET
    if target == "NORMAL":
        # INSERT(绿) → NORMAL(蓝)
        frames = {
            1: f"{Color.green()}{Style.BOLD}-- INSERT --{Style.RESET}",
            2: f"{Color.cyan()}{Style.BOLD}-- INSERT -- → NORMAL{Style.RESET}",
            3: f"{Color.blue()}{Style.BOLD}-- NORMAL --{Style.RESET}",
        }
    else:
        # NORMAL(蓝) → INSERT(绿)
        frames = {
            1: f"{Color.blue()}{Style.BOLD}-- NORMAL --{Style.RESET}",
            2: f"{Color.cyan()}{Style.BOLD}-- NORMAL -- → INSERT{Style.RESET}",
            3: f"{Color.green()}{Style.BOLD}-- INSERT --{Style.RESET}",
        }
    return f"{sep}\n{frames.get(frame, frames[3])}"


def render_statusbar(state, width: int = 80, flash: str = "", flash_kind: str = "") -> str:
    sep = Color.gray() + "─" * width + Style.RESET

    # 临时闪烁（Run/Test/Submit 完成）覆盖整条
    if flash:
        bg = {
            "ok": Style.BG_GREEN,
            "fail": Style.BG_RED,
            "warn": Style.BG_YELLOW,
            "info": Style.BG_CYAN,
        }.get(flash_kind, Style.BG_GREEN)
        return f"{sep}\n{bg}{Style.BOLD}{Style.WHITE} {flash} {Style.RESET}"

    # 模式标记
    if state.edit_mode == "INSERT":
        mode = f"{Color.green()}{Style.BOLD}-- INSERT --{Style.RESET}"
    else:
        mode = f"{Color.blue()}{Style.BOLD}-- NORMAL --{Style.RESET}"

    # 右侧上下文（§附录 A）
    right_parts = []
    if state.current_project:
        right_parts.append(state.current_project)
    if state.current_session:
        right_parts.append(state.current_session)
    if state.current_workspace:
        right_parts.append(f"{state.current_workspace}({state.workspace_mode})")
    # 新增：ctx% 和 cost
    ctx = state.session_ctx
    cost = state.session_cost
    if ctx > 0 or cost > 0:
        right_parts.append(f"ctx {ctx}%")
        right_parts.append(f"${cost:.2f}")
    right = f"{Style.DIM}{'  ·  '.join(right_parts)}{Style.RESET}" if right_parts else ""

    # 键位提示
    if state.edit_mode == "INSERT":
        hint = f"{Style.DIM}/cmd · @file · !bash · #memo · Esc=NORMAL{Style.RESET}"
    else:
        hint = f"{Style.DIM}jk move · Enter expand · E error · / search · i=INSERT · ? help{Style.RESET}"

    if right:
        return f"{sep}\n{mode}   {right}\n{hint}"
    return f"{sep}\n{mode}   {hint}"
