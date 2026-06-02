"""Topbar 渲染（§2.1）。两行 + 分隔线。

行1：项目 · session · workspace(mode)
行2：在线状态 · 账号 · IDE · ctx% · $cost · plan:档位 [· review:状态]
"""

from ..style import Style, Color, ctx_color, visible_width


def _dim(s):
    return f"{Style.DIM}{s}{Style.RESET}"


def render_topbar(state, width: int = 80) -> str:
    # ---- 行1 ----
    p1 = f"{Color.cyan()}{Style.BOLD}TrisMind DevKit{Style.RESET}"
    if state.current_project:
        p1 += f" · {state.current_project}"
    else:
        p1 += f" · {_dim('(no project)')}"
    if state.current_session:
        p1 += f" · {state.current_session}"
    else:
        p1 += f" · {_dim('(no session)')}"
    if state.current_workspace:
        p1 += f" · {state.current_workspace}({state.workspace_mode})"
    else:
        p1 += f" · {_dim('(no workspace)')}"

    # ---- 行2 ----
    if state.online:
        p2 = f"{Color.green()}Online{Style.RESET}"
    else:
        p2 = f"{Color.red()}Offline{Style.RESET}"

    if state.account:
        acct = state.account if state.online else f"{state.account} (cached)"
        p2 += f" · {acct}"
    else:
        p2 += f" · {_dim('(not logged in)')}"

    # IDE
    if state.ide_name:
        p2 += f" · {Color.cyan()}IDE: {state.ide_name} ✓{Style.RESET}"
    else:
        p2 += f" · {_dim('IDE: not connected')}"

    # ctx%
    ctx = state.session_ctx
    p2 += f" · {ctx_color(ctx)}ctx {ctx}%{Style.RESET}"

    # cost
    p2 += f" · ${state.session_cost:.2f}"

    # plan_control
    plan_colors = {
        "none": Color.gray(),
        "locked": Color.blue(),
        "editable": Color.yellow(),
    }
    pc = plan_colors.get(state.plan_control, Color.gray())
    p2 += f" · {pc}plan:{state.plan_control}{Style.RESET}"

    # review badge
    if state.review_status:
        rc = {
            "pending_review": Color.yellow(),
            "pending": Color.yellow(),
            "in_queue": Color.yellow(),
            "in_review": Color.cyan(),
            "changes_requested": Color.red(),
            "approved": Color.green(),
        }.get(state.review_status, Color.gray())
        p2 += f" · {rc}review:{state.review_status}{Style.RESET}"

    sep = Color.gray() + "─" * width + Style.RESET
    return f"{p1}\n{p2}\n{sep}"
