"""Topbar rendering (§2.1).

One always-visible line above the content viewport:

    ◆ trismind  ›  travel-guide-agent  ›  ws_001          ● alice@example.com

The left side is a breadcrumb (brand → project → session → workspace); the
right side is the account with a state dot.  Segments are dropped from the
right of the breadcrumb when the terminal is narrow, so the brand and the
account always stay visible.
"""

from __future__ import annotations

import os

from ..style import Color, Style, visible_width

PAD_LEFT = " "
PAD_RIGHT = " "


def _tw() -> int:
    try:
        return os.get_terminal_size().columns
    except OSError:
        return 80


def _sep() -> str:
    return f"{Color.gray()}{Style.DIM}  ›  {Style.RESET}"


def render_topbar(state, width: int | None = None) -> str:
    w = width or _tw()
    inner = max(10, w - len(PAD_LEFT) - len(PAD_RIGHT))

    brand = (f"{Color.teal()}{Style.BOLD}◆{Style.RESET} "
             f"{Style.BOLD}trismind{Style.RESET}")
    crumbs: list[str] = [brand]
    if state.current_project:
        crumbs.append(f"{Style.BOLD}{state.current_project}{Style.RESET}")
    else:
        crumbs.append(f"{Style.DIM}未打开项目{Style.RESET}")
    if state.current_session:
        crumbs.append(f"{Color.gray()}{state.current_session}{Style.RESET}")
    if state.current_workspace:
        crumbs.append(f"{Color.gray()}{state.current_workspace}{Style.RESET}")

    if state.logged_in and state.account:
        dot = Color.green() if state.online else Color.red()
        tail = f"{dot}●{Style.RESET} {Style.DIM}{state.account}{Style.RESET}"
        if not state.online:
            tail = f"{Color.red()}{Style.BOLD}离线{Style.RESET} {tail}"
    else:
        dot = Color.yellow() if state.online else Color.red()
        tail = f"{dot}●{Style.RESET} {Style.DIM}未登录{Style.RESET}"

    sep = _sep()
    # Drop trailing breadcrumb segments, never the brand.
    while len(crumbs) > 1 and visible_width(sep.join(crumbs)) + 2 + visible_width(tail) > inner:
        crumbs.pop()
    line = sep.join(crumbs)
    gap = max(1, inner - visible_width(line) - visible_width(tail))
    rule = f"{Color.gray()}{Style.DIM}{'─' * w}{Style.RESET}"
    return f"{PAD_LEFT}{line}{' ' * gap}{tail}{PAD_RIGHT}\n{rule}"


def topbar_lines(state, width: int | None = None) -> list[str]:
    return render_topbar(state, width).split("\n")
