"""Topbar 渲染（§2.1）— 终端宽度自适应版

改进：
- os.get_terminal_size() 自适应宽度
- 分隔线精确匹配终端宽度
- plan_control 状态颜色与设计文档对齐
- 离线状态红色高亮
"""

import os
from ..style import Style, Color, ctx_color


def _tw() -> int:
    try:
        return os.get_terminal_size().columns
    except Exception:
        return 80


def _dim(s):
    return f"{Style.DIM}{s}{Style.RESET}"


def render_topbar(state, width: int = None) -> str:
    """精简 Topbar（doc 14 I1）：单行身份 + 在线/账号；ctx%/cost/模式挪到底部三行角标区。"""
    w = width or _tw()

    p1 = f"{Color.teal()}{Style.BOLD}TrisMind{Style.RESET} {Color.sky()}{Style.BOLD}DevKit{Style.RESET}"
    if state.current_project:
        p1 += f" {Color.gray()}·{Style.RESET} {Style.BOLD}{state.current_project}{Style.RESET}"
    else:
        p1 += f" {Color.gray()}·{Style.RESET} {_dim('未打开项目')}"
    if state.current_session:
        p1 += f" {Color.gray()}·{Style.RESET} {_dim(state.current_session)}"
    if state.current_workspace:
        p1 += f" {Color.gray()}·{Style.RESET} {_dim(state.current_workspace)}"

    # 右侧：在线状态 + 账号（精简，其余挪底部）
    if state.online:
        online = f"{Color.green()}在线{Style.RESET}"
    else:
        online = f"{Color.red()}{Style.BOLD}离线{Style.RESET}"
    acct = state.account or "未登录"
    right = f"{online}  {Color.gray()}·{Style.RESET}  {_dim(acct)}"

    from ..style import visible_width
    gap = max(1, w - visible_width(p1) - visible_width(right))
    line = f"{p1}{' ' * gap}{right}"
    sep = f"{Color.gray()}{'─' * w}{Style.RESET}"
    return f"{line}\n{sep}"

