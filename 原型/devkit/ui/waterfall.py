"""Waterfall 树状渲染（§13.1）。

纯函数：OP -> str。便于 headless 测试断言输出格式。
核心：折叠态一行摘要；展开态用 ├─ │ └─ 渲染多级 section 树。
"""

from typing import List
from ..style import Style, Color, status_symbol_color, visible_width
from ..models import OP, Node


# 树状连接符
TEE = "├─"      # 中间节点
ELBOW = "└─"    # 最后节点
PIPE = "│ "     # 竖线延续
SPACE = "  "    # 空白延续

# OP label 列对齐宽度（折叠态）
LABEL_WIDTH = 18
# 展开态 key 列对齐宽度
KEY_WIDTH = 16


def render_collapsed(op: OP, is_cursor: bool = False) -> str:
    """渲染折叠态 OP（一行摘要 + 可选 inline_hint）。

    格式：[09:42:00.158] ✓ prompt_rendered    scope=agent layers=7   46ms
    """
    lines = []
    indent = "  " * op.depth

    # 时间戳
    ts = f"{Color.gray()}[{op.timestamp}]{Style.RESET}" if op.timestamp else ""

    # 展开/折叠指示符（仅当有 sections 时显示三角）
    if op.sections:
        tri = "▾" if op.expanded else "▸"
        tri_str = f"{Style.DIM}{tri}{Style.RESET} "
    else:
        tri_str = "  "

    # 状态符号
    sym_color = status_symbol_color(op.symbol)
    sym = f"{sym_color}{op.symbol}{Style.RESET}"

    # label（左对齐填充）
    label = op.label
    pad = max(1, LABEL_WIDTH - visible_width(label))
    label_str = f"{label}{' ' * pad}"

    # summary
    summary = f"{Style.DIM}{op.summary}{Style.RESET}" if op.summary else ""

    # duration（右侧）
    dur = f"{Style.DIM}{op.duration}{Style.RESET}" if op.duration else ""

    # 光标指示
    cursor = f"{Color.green()}▸{Style.RESET}" if is_cursor else " "

    parts = [p for p in [ts, sym, label_str, summary] if p]
    line = f"{cursor} {indent}{tri_str}{' '.join(parts)}"
    if dur:
        line += f"   {dur}"

    if is_cursor:
        # 反色高亮整行（去掉已有色彩冲突，简化为加底色标记）
        pass  # 光标已用 ▸ 标记，避免 CJK 对齐问题不再加 BG

    lines.append(line)

    # inline_hint（错误的 fix_hint / 警告的部分结果，折叠态也显示）
    for hint in op.inline_hint:
        lines.append(f"  {indent}               {Style.DIM}└─ {hint}{Style.RESET}")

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
    """渲染展开态 OP：折叠态首行（▾）+ 树状 sections。"""
    # 首行（强制 expanded 三角）
    head = render_collapsed_head(op, is_cursor)

    # 树状 sections
    indent = "  " * op.depth + "  "  # section 整体相对 OP 缩进
    tree_lines = render_tree(op.sections, prefix="")
    tree = "\n".join(f"{indent}{Style.DIM}{ln}{Style.RESET}" for ln in tree_lines)

    if tree:
        return head + "\n" + tree
    return head


def render_collapsed_head(op: OP, is_cursor: bool = False) -> str:
    """只渲染 OP 的首行（不含 inline_hint），用于展开态首行。"""
    indent = "  " * op.depth
    ts = f"{Color.gray()}[{op.timestamp}]{Style.RESET}" if op.timestamp else ""
    tri = "▾" if op.expanded else "▸"
    tri_str = f"{Style.DIM}{tri}{Style.RESET} " if op.sections else "  "
    sym_color = status_symbol_color(op.symbol)
    sym = f"{sym_color}{op.symbol}{Style.RESET}"
    label = op.label
    pad = max(1, LABEL_WIDTH - visible_width(label))
    label_str = f"{label}{' ' * pad}"
    summary = f"{Style.DIM}{op.summary}{Style.RESET}" if op.summary else ""
    dur = f"{Style.DIM}{op.duration}{Style.RESET}" if op.duration else ""
    cursor = f"{Color.green()}▸{Style.RESET}" if is_cursor else " "
    parts = [p for p in [ts, sym, label_str, summary] if p]
    line = f"{cursor} {indent}{tri_str}{' '.join(parts)}"
    if dur:
        line += f"   {dur}"
    return line


def render_op(op: OP, is_cursor: bool = False) -> str:
    """渲染一个 OP（根据 expanded 状态自动选择折叠/展开）。"""
    if op.expanded and op.sections:
        result = render_expanded(op, is_cursor)
        # 展开态也要带 inline_hint
        if op.inline_hint:
            indent = "  " * op.depth
            for hint in op.inline_hint:
                result += f"\n  {indent}               {Style.DIM}└─ {hint}{Style.RESET}"
        return result
    return render_collapsed(op, is_cursor)
