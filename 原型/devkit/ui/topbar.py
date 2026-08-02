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
    w = width or _tw()

    # ── Line 1: identity ──────────────────────────────────────────
    p1 = f"{Color.cyan()}{Style.BOLD}TrisMind DevKit{Style.RESET}"

    if state.current_project:
        p1 += f" {Color.gray()}·{Style.RESET} {Style.BOLD}{state.current_project}{Style.RESET}"
    else:
        p1 += f" {Color.gray()}·{Style.RESET} {_dim('no project')}"

    if state.current_session:
        p1 += f" {Color.gray()}·{Style.RESET} {_dim(state.current_session)}"

    if state.current_workspace:
        p1 += f" {Color.gray()}·{Style.RESET} {_dim(state.current_workspace)}{_dim('(' + state.workspace_mode + ')')}"

    # ── Line 2: status ────────────────────────────────────────────
    parts2 = []

    # Online/Offline
    if state.online:
        parts2.append(f"{Color.green()}Online{Style.RESET}")
    else:
        parts2.append(f"{Color.red()}{Style.BOLD}Offline{Style.RESET}")

    # Account
    if state.account:
        acct = state.account if state.online else f"{state.account} (cached)"
        parts2.append(acct)
    else:
        parts2.append(_dim("not logged in"))

    # IDE
    if getattr(state, 'ide_name', None):
        parts2.append(f"{Color.cyan()}IDE: {state.ide_name} ✓{Style.RESET}")
    else:
        parts2.append(_dim("IDE: —"))

    # ctx%
    ctx = state.session_ctx
    parts2.append(f"{ctx_color(ctx)}ctx {ctx}%{Style.RESET}")

    # cost
    cost = state.session_cost
    parts2.append(f"{_dim('$')}{cost:.2f}")

    # plan_control
    structure = getattr(state, "run_structure", "automatic") or "automatic"
    structure_color = Color.cyan() if structure == "automatic" else Color.magenta()
    parts2.append(f"{structure_color}mode:{'auto' if structure == 'automatic' else 'specialized'}{Style.RESET}")

    plan_colors = {
        "none":     Color.gray(),
        "locked":   Color.blue(),
        "editable": Color.yellow(),
    }
    pc_color = plan_colors.get(state.plan_control, Color.gray())
    parts2.append(f"{pc_color}plan:{state.plan_control}{Style.RESET}")

    approval = getattr(state, "approval_behavior", "confirm")
    approval_colors = {
        "auto": Color.green(),
        "confirm": Color.yellow(),
        "all": Color.magenta(),
    }
    approval_color = approval_colors.get(approval, Color.gray())
    parts2.append(f"{approval_color}approval:{approval}{Style.RESET}")

    capability = getattr(state, "capability_tier", "auto") or "auto"
    capability_colors = {
        "basic": Color.green(),
        "advanced": Color.magenta(),
        "auto": Color.cyan(),
    }
    capability_color = capability_colors.get(capability, Color.gray())
    parts2.append(f"{capability_color}capability:{capability}{Style.RESET}")

    # review badge (if any)
    if getattr(state, 'review_status', None):
        badge_colors = {
            "pending_review": Color.yellow(),
            "pending":        Color.yellow(),
            "in_queue":       Color.yellow(),
            "in_review":      Color.cyan(),
            "changes_requested": Color.red(),
            "approved":       Color.green(),
        }
        bc = badge_colors.get(state.review_status, Color.gray())
        parts2.append(f"{bc}review:{state.review_status}{Style.RESET}")

    p2 = f"  {Color.gray()}·{Style.RESET}  ".join(parts2)

    sep = f"{Color.gray()}{'─' * w}{Style.RESET}"
    return f"{p1}\n{p2}\n{sep}"
