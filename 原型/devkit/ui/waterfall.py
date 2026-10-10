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
from ..style import Style, Color, status_symbol_color, visible_width, strip_ansi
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
    line = f"{Color.lavender()}{left_dashes}{Color.sky()}{Style.BOLD}{label}{Style.RESET}{Color.gray()}{right_dashes}{Style.RESET}"
    return f"\n{line}"


def _left_border(op: OP) -> str:
    """错误/警告 OP 的左边框字符，增加视觉辨识度。"""
    if op.symbol == "✗":
        return f"{Color.red()}│{Style.RESET}"
    if op.symbol == "⚠":
        return f"{Color.yellow()}│{Style.RESET}"
    return " "


def _role_badge(op: "OP") -> str:
    """开发者轨迹：op 级角色徽章（对齐网页 viewer 的 badge：TOOL/CTX/RESP/APRV/TDC）。
    只给 developer 层 op 加；step/node 用自身配色不加徽章。"""
    if op.kind in ("step", "node") or getattr(op, "tier", "user") != "developer":
        return ""
    lab = (op.label or "").lower()
    if lab.startswith("tool.") or lab.startswith("skill"):
        tag, col = "TOOL", Color.amber()
    elif lab.startswith("tdc"):
        tag, col = "TDC", Color.lavender()
    elif lab.startswith("prompt_rendered") or lab.startswith("artifact"):
        tag, col = "CTX", Color.gray()
    elif lab.startswith("final_response"):
        tag, col = "RESP", Color.mint()
    elif lab.startswith("approval") or lab.startswith("assistant"):
        tag, col = ("APRV" if lab.startswith("approval") else "TEXT"), Color.pink()
    else:
        return ""
    return f"{col}{tag}{Style.RESET} "


def _render_head(op: OP, is_cursor: bool = False) -> str:
    """渲染 OP 首行（doc 14 J5）。

    格式：[cursor▶] [indent] [·bare] [展开箭头] [name] [→panel] ……右对齐…… [状态符号] [dur]
    - 行首统一只放展开箭头：▸ 可展开 / ▾ 已展开 / 叶子不可展 → 留占位空格
    - 状态符号(✓✗⏸🔒⚠)与执行时间统一放到行末右侧
    """
    indent = "  " * op.depth

    # 是否可展开：step/node 恒可展；op 有 sections 才可展
    is_container = op.kind in ("step", "node")
    can_expand = is_container or bool(op.sections)
    expanded = (not op.collapsed) if is_container else op.expanded

    if not can_expand:
        arrow = "  "  # 叶子不可展开，占位对齐
    elif expanded:
        arrow = f"{Color.blue()}▾{Style.RESET} "
    else:
        arrow = f"{Color.blue()}▸{Style.RESET} "

    # name：step 用中文；node 用英文；op 用 label。superseded 划线。
    # 配色分层（参考 Claude Code / Codex CLI）：step=天蓝加粗，node=青绿，op=常规
    if op.kind == "step":
        raw_label = op.name_zh or op.label
        if not op.superseded:
            raw_label = f"{Color.sky()}{Style.BOLD}{raw_label}{Style.RESET}"
    elif op.kind == "node":
        raw_label = op.name_en or op.label
        if not op.superseded:
            raw_label = f"{Color.teal()}{raw_label}{Style.RESET}"
    else:
        raw_label = f"{_role_badge(op)}{op.label}"
    if op.superseded:
        raw_label = f"{Style.STRIKE}{Color.gray()}{raw_label}{Style.RESET}"

    # 等待行的 → 面板去向（仍放名字后，指示交互去向）
    tail = f"  {Color.yellow()}→ {op.wait_panel}{Style.RESET}" if op.wait_panel else ""

    # 裸 op 前缀点（主 Agent 亲自跑）
    bare_dot = f"{Color.gray()}·{Style.RESET}" if op.bare else " "
    border = _left_border(op)

    # 行末右侧：状态符号 + 执行时间（container 不显状态符号，只显 dur）
    dur_plain = op.duration or ""
    if is_container:
        status_plain = ""
        status_col = ""
    else:
        status_plain = op.symbol
        status_col = f"{status_symbol_color(op.symbol)}{op.symbol}{Style.RESET}"
    right_plain = (status_plain + ("  " + dur_plain if dur_plain else "")).strip()
    right_col_parts = []
    if status_col:
        right_col_parts.append(status_col)
    if dur_plain:
        right_col_parts.append(f"{Color.gray()}{dur_plain}{Style.RESET}")
    right_col = "  ".join(right_col_parts)

    if is_cursor:
        gutter = f"{Style.BG_GREEN}{Style.BLACK}▶{Style.RESET} "
    else:
        gutter = "  "
    left = f"{border}{gutter}{indent}{bare_dot}{arrow}{raw_label}{tail}"

    if right_plain:
        tw = _terminal_width()
        pad = max(2, tw - visible_width(left) - visible_width(right_plain) - 1)
        return f"{left}{' ' * pad}{right_col}"
    return left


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


# ============================================================================
# doc 16：运行态（alive）渲染 —— 用户模式 Claude Code 风格单行流
# ============================================================================

# thinking 呼吸三帧 ✻✳✱；streaming 光标 ▸ 明暗两帧。
_THINK_FRAMES = ["✻", "✳", "✱"]
_RESULT_TEE = "⎿"  # ⎿ 结果/子行前缀


def run_state_glyph(op: "OP", frame: int = 0):
    """按 run_state 返回 (符号, 颜色)。终态回落到 op.symbol（默认 ⏺/✓/✗/⚠）。"""
    rs = op.run_state
    if rs == "queued":
        return "○", Color.gray()                     # ○
    if rs == "thinking":
        return _THINK_FRAMES[frame % len(_THINK_FRAMES)], Color.magenta()
    if rs == "streaming":
        return ("▸" if frame % 2 == 0 else "·"), Color.blue()  # ▸ / ·
    if rs == "waiting":
        return "⏸", Color.yellow()                   # ⏸
    if rs == "error":
        return "✗", Color.red()                      # ✗
    if rs == "warn":
        return "⚠", Color.yellow()                   # ⚠
    # done：统一 ✓（绿）。去掉 ⏺ 实心圆歧义——完成一律 ✓，与 error ✗ / warn ⚠ 成对。
    # 例外：脚本预置的非 done 符号（⏸ 等待、⚠ 警告）由上面分支处理，这里只管 done。
    if op.symbol in ("⚠", "✗", "⏸"):
        return op.symbol, status_symbol_color(op.symbol) or Color.green()
    return "✓", Color.green()


def _alive_text(op: "OP") -> str:
    """thinking/streaming 显示 partial_text；终态显示 full_text。

    queued/waiting 不泄露尚未发生的 full_text（○ 行只有名字，结果随流出现）。
    """
    if op.run_state in ("thinking", "streaming"):
        return op.partial_text
    if op.run_state in ("done", "error", "warn"):
        return op.full_text or op.partial_text or ""
    return ""


def render_alive_op(op: "OP", is_cursor: bool = False, frame: int = 0) -> str:
    """用户模式运行态：单行动作 + ⎿ 结果行 / 并行父行 + 子行。"""
    indent = "  " * op.depth
    gutter = f"{Style.BG_GREEN}{Style.BLACK}▶{Style.RESET} " if is_cursor else "  "
    sym, col = run_state_glyph(op, frame)
    head = f"{col}{sym}{Style.RESET}"

    if op.kind == "wfnode":
        # workflow node 地铁行：◉ 当前(青加粗) / ✓ 完成 / ○ 未来。node 为第一层级。
        name = op.name_zh or op.label
        rs = op.run_state
        if rs == "done":
            dot, col = "✓", Color.mint()
            label = f"{Color.gray()}{name}{Style.RESET}"
        elif rs in ("streaming", "thinking"):
            dot, col = "◉", Color.sky()
            label = f"{Color.sky()}{Style.BOLD}{name}{Style.RESET}"
        else:
            dot, col = "○", Color.gray()
            label = f"{Color.gray()}{name}{Style.RESET}"
        return f"{gutter}{col}{dot}{Style.RESET} {label}"

    if op.kind == "subagent":
        # 子代理行：⎿ 名称  符号 partial/结果 + 内部子步（○/▸/✓）
        name = op.name_zh or op.name_en or op.label
        body = _alive_text(op)
        tail = f"  {Style.DIM}{body}{Style.RESET}" if body else ""
        first = f"{gutter}{indent}{Color.gray()}{_RESULT_TEE}{Style.RESET} {Color.teal()}{name}{Style.RESET}  {head}{tail}"
        lines = [first]
        # 内部子步：让并行的每个子代理"在做什么"可见（Claude Code 式）
        if op.sub_steps and op.run_state not in ("queued",):
            done_n = op.sub_step_done
            for si, stext in enumerate(op.sub_steps):
                clean = stext.lstrip("○▸✓ ").strip()
                if si < done_n:
                    ssym, scol, sdim = "✓", Color.green(), Style.DIM
                elif si == done_n and op.run_state in ("thinking", "streaming"):
                    ssym, scol, sdim = "▸", Color.blue(), ""
                else:
                    ssym, scol, sdim = "○", Color.gray(), Style.DIM
                lines.append(f"{gutter}{indent}     {scol}{ssym}{Style.RESET} {sdim}{clean}{Style.RESET}")
        # 子代理工具输出（web_fetch 结果）：折叠 +N lines / 展开全部
        if op.detail_lines and op.run_state == "done":
            if op.expanded:
                for i, dl in enumerate(op.detail_lines):
                    conn = _RESULT_TEE if i == 0 else "  "
                    lines.append(f"{gutter}{indent}     {Color.gray()}{conn}{Style.RESET} {Style.DIM}{dl}{Style.RESET}")
            else:
                summ = op.collapse_summary or f"+{len(op.detail_lines)} lines"
                lines.append(f"{gutter}{indent}     {Color.gray()}{_RESULT_TEE}{Style.RESET} "
                             f"{Style.DIM}{summ} {Color.blue()}(ctrl+o){Style.RESET}")
        return "\n".join(lines)

    # assistant 文本段（无工具、无 label、symbol 为空）——像 Claude Code 的说明段落，
    # 不带 ⏺ 圆点，只流式吐字（浅色正文）。
    if op.kind == "action" and not op.tool and not op.label and op.symbol == " ":
        body = _alive_text(op)
        return f"{gutter}{indent}{body}" if body else f"{gutter}{indent}"

    # action / parallel 主行：符号 + label（工具行加 tool(args)）+ 流式文本
    if op.tool:
        # Claude Code 式工具行：⏺ tool(args)
        label = f"{Color.cyan()}{op.tool}{Style.RESET}"
        if op.tool_args:
            label += f"{Style.DIM}({op.tool_args}){Style.RESET}"
        if op.label and op.label != op.tool:
            label += f"  {Style.DIM}{op.label}{Style.RESET}"
    else:
        label = op.label
    txt = _alive_text(op)
    line = f"{gutter}{indent}{head} {label}"
    if txt:
        line += f" {Style.DIM}{txt}{Style.RESET}"

    # 并行父：右侧 ▸ done/total 计数
    if op.kind == "parallel" and op.lane_total:
        done_all = op.lane_done >= op.lane_total
        cnt_col = Color.green() if done_all else Color.blue()
        arrow = "✓" if done_all else "▸"
        counter = f"{cnt_col}{arrow} {op.lane_done}/{op.lane_total}{Style.RESET}"
        tw = _terminal_width()
        left_plain = strip_ansi(line)
        cnt_plain = strip_ansi(counter)
        pad = max(2, tw - visible_width(left_plain) - visible_width(cnt_plain) - 1)
        line = f"{line}{' ' * pad}{counter}"

    lines = [line]
    # ⎿ 结果行（inline_hint）——终态可见的产物/命中，始终显示
    for hint in op.inline_hint:
        lines.append(f"{gutter}{indent}   {Color.gray()}{_RESULT_TEE}{Style.RESET} {Style.DIM}{hint}{Style.RESET}")
    # 工具输出：折叠显 "⎿ summary (ctrl+o 展开)"；展开显全部 detail_lines
    if op.detail_lines and op.run_state not in ("queued",):
        if op.expanded:
            for i, dl in enumerate(op.detail_lines):
                connector = _RESULT_TEE if i == 0 else "  "
                lines.append(f"{gutter}{indent}   {Color.gray()}{connector}{Style.RESET} {Style.DIM}{dl}{Style.RESET}")
        else:
            n = len(op.detail_lines)
            summ = op.collapse_summary or f"+{n} lines"
            lines.append(f"{gutter}{indent}   {Color.gray()}{_RESULT_TEE}{Style.RESET} "
                         f"{Style.DIM}{summ} {Color.blue()}(ctrl+o 展开){Style.RESET}")
    return "\n".join(lines)


def render_op(op: OP, is_cursor: bool = False, frame: int = 0) -> str:
    """渲染一个 OP（根据 expanded 状态自动选择）。

    doc 16：kind ∈ {action, parallel, subagent} 走运行态单行渲染；
    其余（step/node/op）保持既有分层树渲染，逐字节兼容。
    """
    if op.kind in ("action", "parallel", "subagent", "wfnode"):
        return render_alive_op(op, is_cursor=is_cursor, frame=frame)
    if op.expanded and op.sections:
        result = render_expanded(op, is_cursor)
        hints = _render_inline_hints(op)
        if hints:
            result += "\n" + "\n".join(hints)
        return result
    return render_collapsed(op, is_cursor)
