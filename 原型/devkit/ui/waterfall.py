"""Waterfall 树状渲染（§13.1）— 升级版

核心改进：
- 终端宽度自适应
- NORMAL 光标：整行反色高亮
- 错误 OP：红色左边框 │
- 警告 OP：黄色左边框 │
- 时间戳/符号/label 固定列宽对齐
- Phase 标题：─── 分隔线包围，有视觉重量
"""

import os
from typing import List
from ..style import Style, Color, status_symbol_color, visible_width
from ..models import OP, Node


# 树状连接符
TEE = "├─"
ELBOW = "└─"
PIPE = "│  "
SPACE = "   "

# 固定列宽（列对齐，让所有 OP 行视觉整齐）
TS_WIDTH = 14          # "[HH:MM:SS.mmm]" = 14 chars
SYM_WIDTH = 2          # symbol + space
LABEL_WIDTH = 20       # OP label left-aligned
KEY_WIDTH = 16         # section key left-aligned


def _terminal_width() -> int:
    try:
        return os.get_terminal_size().columns
    except Exception:
        return 100


def render_phase_header(name: str) -> str:
    """Phase 标题 — 有视觉重量的分隔线（§24 补充）。

    格式：
      ╌╌╌ Phase: Research & Data Collection ╌╌╌╌╌╌╌╌╌╌╌
    """
    w = _terminal_width()
    label = f" Phase: {name} "
    label_w = visible_width(label)
    left_dashes = "─" * 2
    right_dashes = "─" * max(2, w - len(left_dashes) - label_w - 2)
    line = f"{left_dashes}{Color.cyan()}{Style.BOLD}{label}{Style.RESET}{Color.gray()}{right_dashes}{Style.RESET}"
    return f"\n{line}"


def _left_border(op: OP) -> str:
    """错误/警告 OP 的左边框字符，增加视觉辨识度。"""
    if op.symbol == "✗":
        return f"{Color.red()}│{Style.RESET}"
    if op.symbol == "⚠":
        return f"{Color.yellow()}│{Style.RESET}"
    return " "


def _render_head(op: OP, is_cursor: bool = False) -> str:
    """渲染 OP 首行（doc 14：折叠态只有 SYM|NAME|DUR，不显参数）。

    格式（列对齐）：
      [border] [cursor▶] [indent] [·bare] [sym] [name] [→panel]   [dur]
    """
    indent = "  " * op.depth

    # 展开/折叠符号语义（doc 14）：
    #   - step/node 有子节点：collapsed→▸（可展子）, 否则→▾（已展子）
    #   - op 自身有 sections 且 expanded：▾（看参数），否则用状态符号
    if op.kind in ("step", "node"):
        sym_char = "▸" if op.collapsed else "▾"
        sym = f"{Color.blue()}{sym_char}{Style.RESET} "
    elif op.expanded and op.sections:
        sym = f"{Color.blue()}▾{Style.RESET} "
    else:
        sym_color = status_symbol_color(op.symbol)
        sym = f"{sym_color}{op.symbol}{Style.RESET} "

    # name：step 用中文；node 用英文；op 用 label。superseded 划线。
    if op.kind == "step":
        raw_label = op.name_zh or op.label
    elif op.kind == "node":
        raw_label = op.name_en or op.label
    else:
        raw_label = op.label
    if op.superseded:
        raw_label = f"{Style.STRIKE}{Color.gray()}{raw_label}{Style.RESET}"

    pad = max(1, LABEL_WIDTH - visible_width(op.name_zh or op.name_en or op.label))
    label_str = f"{raw_label}{' ' * pad}"

    # 折叠态：不显示 summary 参数；仅等待行显示 → 面板去向
    if op.wait_panel:
        tail = f"{Color.yellow()}→ {op.wait_panel}{Style.RESET}"
    else:
        tail = ""

    dur = f"   {Color.gray()}{op.duration}{Style.RESET}" if op.duration else ""

    # 裸 op 前缀点（主 Agent 亲自跑）
    bare_dot = f"{Color.gray()}·{Style.RESET}" if op.bare else " "

    border = _left_border(op)

    if is_cursor:
        gutter = f"{Style.BG_GREEN}{Style.BLACK}▶{Style.RESET} "
        inner = f"{sym}{label_str}{tail}{dur}"
        return f"{border}{gutter}{indent}{bare_dot}{inner}"
    else:
        gutter = "  "
        return f"{border}{gutter}{indent}{bare_dot}{sym}{label_str}{tail}{dur}"


def _render_inline_hints(op: OP) -> List[str]:
    """折叠态也显示的 inline_hint。错误用红色，警告用黄色。"""
    indent = "  " * op.depth
    border = _left_border(op)
    lines = []
    for hint in op.inline_hint:
        if op.symbol == "✗":
            hint_colored = f"{Color.red()}{hint}{Style.RESET}"
        elif op.symbol == "⚠":
            hint_colored = f"{Color.yellow()}{hint}{Style.RESET}"
        else:
            hint_colored = f"{Style.DIM}{hint}{Style.RESET}"
        lines.append(f"{border}    {indent}             └─ {hint_colored}")
    return lines


def render_collapsed(op: OP, is_cursor: bool = False) -> str:
    """渲染折叠态 OP（首行 + inline_hint）。"""
    lines = [_render_head(op, is_cursor)]
    lines.extend(_render_inline_hints(op))
    return "\n".join(lines)


def render_tree(nodes: List[Node], prefix: str = "") -> List[str]:
    """递归渲染 section 树。"""
    lines = []
    n = len(nodes)
    for i, node in enumerate(nodes):
        is_last = (i == n - 1)
        connector = ELBOW if is_last else TEE

        if node.children:
            head = node.key + (node.value if node.value else "")
            lines.append(f"{prefix}{connector} {Color.cyan()}{head}{Style.RESET}")
            child_prefix = prefix + (SPACE if is_last else PIPE)
            lines.extend(render_tree(node.children, child_prefix))
        else:
            if node.value:
                pad = max(1, KEY_WIDTH - visible_width(node.key))
                body = f"{Color.gray()}{node.key}{Style.RESET}{' ' * pad}{node.value}"
            else:
                body = f"{Color.gray()}{node.key}{Style.RESET}"
            lines.append(f"{prefix}{connector} {body}")
    return lines


def render_expanded(op: OP, is_cursor: bool = False) -> str:
    """渲染展开态 OP：首行（▾）+ 树状 sections。"""
    head = _render_head(op, is_cursor)
    border = _left_border(op)

    indent = "  " + "  " * op.depth
    tree_lines = render_tree(op.sections, prefix="")
    # Apply border + indent to each tree line
    tree = "\n".join(f"{border}  {indent}{Style.DIM}{ln}{Style.RESET}" for ln in tree_lines)

    if tree:
        return head + "\n" + tree
    return head


def render_op(op: OP, is_cursor: bool = False) -> str:
    """渲染一个 OP（根据 expanded 状态自动选择）。"""
    if op.expanded and op.sections:
        result = render_expanded(op, is_cursor)
        hints = _render_inline_hints(op)
        if hints:
            result += "\n" + "\n".join(hints)
        return result
    return render_collapsed(op, is_cursor)
