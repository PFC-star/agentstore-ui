"""Waterfall 树状渲染（§13.1）。

纯函数：OP -> str。便于 headless 测试断言输出格式。
核心：折叠态一行摘要；展开态用 ├─ │ └─ 渲染多级 section 树。
"""

from typing import List
from ..style import Style, Color, status_symbol_color, visible_width
from ..models import OP, Node


# 树状连接符（对齐：├─ 占 3 列宽，延续前缀也必须 3 列）
TEE = "├─"      # 中间节点
ELBOW = "└─"    # 最后节点
PIPE = "│  "    # 竖线延续（│ + 2 空格 = 3 列，对齐 ├─ ）
SPACE = "   "   # 空白延续（3 空格）

# OP label 列对齐宽度（折叠态）
LABEL_WIDTH = 18
# 展开态 key 列对齐宽度
KEY_WIDTH = 16


def _render_head(op: OP, is_cursor: bool = False) -> str:
    """渲染 OP 首行（折叠/展开共用）。

    格式：[cursor] [ts] SYMBOL label<pad> summary   duration
    - 折叠态：SYMBOL = 状态符号（✓/✗/⏸/⚠/▸）
    - 展开态：SYMBOL = ▾（替换状态符号位，§13.1 约定）
    展开指示符就是状态符号位本身，不另起一列。
    """
    indent = "  " * op.depth

    # 时间戳
    ts = f"{Color.gray()}[{op.timestamp}]{Style.RESET}" if op.timestamp else ""

    # 符号：展开时用 ▾，否则用状态符号
    if op.expanded and op.sections:
        sym = f"{Color.blue()}▾{Style.RESET}"
    else:
        sym_color = status_symbol_color(op.symbol)
        sym = f"{sym_color}{op.symbol}{Style.RESET}"

    # label（左对齐填充）
    label = op.label
    pad = max(1, LABEL_WIDTH - visible_width(label))
    label_str = f"{label}{' ' * pad}"

    # summary / duration
    summary = f"{Style.DIM}{op.summary}{Style.RESET}" if op.summary else ""
    dur = f"{Style.DIM}{op.duration}{Style.RESET}" if op.duration else ""

    # 光标 gutter（2 列）
    gutter = f"{Color.green()}▸{Style.RESET} " if is_cursor else "  "

    parts = [p for p in [ts, sym, label_str, summary] if p]
    line = f"{gutter}{indent}{' '.join(parts)}"
    if dur:
        line += f"   {dur}"
    return line


def _render_inline_hints(op: OP) -> List[str]:
    """渲染折叠态也显示的 inline_hint（错误 fix_hint / 警告部分结果）。"""
    indent = "  " * op.depth
    lines = []
    for hint in op.inline_hint:
        lines.append(f"  {indent}               {Style.DIM}└─ {hint}{Style.RESET}")
    return lines


def render_collapsed(op: OP, is_cursor: bool = False) -> str:
    """渲染折叠态 OP（首行 + inline_hint）。"""
    lines = [_render_head(op, is_cursor)]
    lines.extend(_render_inline_hints(op))
    return "\n".join(lines)


def render_tree(nodes: List[Node], prefix: str = "") -> List[str]:
    """递归渲染 section 树，返回行列表。

    用 ├─ │ └─ 连接。叶子节点格式为 "key<pad>value"。
    """
    lines = []
    n = len(nodes)
    for i, node in enumerate(nodes):
        is_last = (i == n - 1)
        connector = ELBOW if is_last else TEE

        # 节点本体
        if node.children:
            # section 标题行（key 可能带 value，如 "sub_ops (6)"）
            head = node.key
            if node.value:
                head = f"{node.key}{node.value}"
            lines.append(f"{prefix}{connector} {head}")
            # 子树前缀
            child_prefix = prefix + (SPACE if is_last else PIPE)
            lines.extend(render_tree(node.children, child_prefix))
        else:
            # 叶子：key 左对齐 + value
            if node.value:
                pad = max(1, KEY_WIDTH - visible_width(node.key))
                body = f"{node.key}{' ' * pad}{node.value}"
            else:
                body = node.key
            lines.append(f"{prefix}{connector} {body}")
    return lines


def render_expanded(op: OP, is_cursor: bool = False) -> str:
    """渲染展开态 OP：首行（▾）+ 树状 sections。"""
    head = _render_head(op, is_cursor)

    # 树状 sections（整体相对 OP 缩进：光标 gutter 2 列 + depth）
    indent = "  " + "  " * op.depth
    tree_lines = render_tree(op.sections, prefix="")
    tree = "\n".join(f"{indent}{Style.DIM}{ln}{Style.RESET}" for ln in tree_lines)

    if tree:
        return head + "\n" + tree
    return head


def render_op(op: OP, is_cursor: bool = False) -> str:
    """渲染一个 OP（根据 expanded 状态自动选择折叠/展开）。"""
    if op.expanded and op.sections:
        result = render_expanded(op, is_cursor)
        hints = _render_inline_hints(op)
        if hints:
            result += "\n" + "\n".join(hints)
        return result
    return render_collapsed(op, is_cursor)
