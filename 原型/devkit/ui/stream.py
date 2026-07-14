"""Stream（消息流）模型与渲染 — 升级版

改进：
- Phase 标题使用 render_phase_header（横线分隔，有视觉重量）
- NORMAL 模式光标整行高亮
- 终端宽度自适应
- 错误/警告 OP 有左边框视觉
"""

from typing import List, Optional
from ..models import Message, OP, ExecutionPlan
from ..style import Style, Color
from .waterfall import render_op, render_phase_header


class Stream:
    """消息流容器。"""

    def __init__(self):
        self.messages: List[Message] = []

    # ---- 添加消息 ----
    def add(self, text: str = "", msg_type: str = "normal", navigable: bool = True,
            op: Optional[OP] = None, plan: Optional[ExecutionPlan] = None):
        self.messages.append(Message(
            text=text, msg_type=msg_type, is_navigable=navigable, op=op, plan=plan))

    def add_op(self, op: OP):
        self.messages.append(Message(msg_type="waterfall", op=op, is_navigable=True))

    def add_phase(self, phase_name: str):
        """添加 Phase 标题（三层结构第1层）。"""
        self.messages.append(Message(msg_type="phase", phase_name=phase_name,
                                     text=phase_name, is_navigable=False))

    def add_plan(self, plan: ExecutionPlan):
        self.messages.append(Message(msg_type="plan", plan=plan, is_navigable=True))

    def clear(self):
        self.messages = []

    # ---- 可导航 OP（NORMAL 模式光标用）----
    def navigable_ops(self) -> List[int]:
        """返回可导航消息的索引列表。"""
        return [i for i, m in enumerate(self.messages) if m.is_navigable]

    def error_ops(self) -> List[int]:
        return [i for i, m in enumerate(self.messages)
                if m.op and m.op.is_error]

    def warning_ops(self) -> List[int]:
        return [i for i, m in enumerate(self.messages)
                if m.op and m.op.is_warning]

    # ---- 渲染 ----
    def render(self, max_lines: int = 22, cursor_msg_idx: int = -1,
               normal_mode: bool = False) -> str:
        """渲染最近 max_lines 行的消息。"""
        visible = self.messages[-max_lines:] if len(self.messages) > max_lines else self.messages
        start = len(self.messages) - len(visible)

        out = []
        for i, m in enumerate(visible):
            actual_idx = start + i
            is_cursor = normal_mode and (actual_idx == cursor_msg_idx)
            if m.msg_type == "phase":
                out.append(render_phase_header(m.phase_name))
            elif m.msg_type == "waterfall" and m.op:
                out.append(render_op(m.op, is_cursor=is_cursor))
            elif m.msg_type == "plan" and m.plan:
                out.append(render_plan(m.plan))
            else:
                if is_cursor:
                    # Cursor on a text line: green arrow prefix
                    out.append(f"{Color.green()}{Style.BOLD}▶{Style.RESET} {m.text}")
                else:
                    out.append(m.text)
        return "\n".join(out)


def render_plan(plan: ExecutionPlan) -> str:
    """渲染 Plan 审阅块（§13.2）。"""
    import os
    try:
        w = min(os.get_terminal_size().columns - 4, 72)
    except Exception:
        w = 68

    lines = []
    ctrl = plan.control
    if ctrl == "editable":
        title = "Execution plan (editable" + (", modified ✎" if plan.modified else "") + ")"
        head = f"{Color.yellow()}⏸  Plan ▸    editable plan waiting for user input{Style.RESET}"
    else:
        title = "Execution plan"
        head = f"{Color.yellow()}⏸  Plan ▸    locked plan waiting for Accept and execute or Other information{Style.RESET}"

    lines.append(head)
    lines.append("")

    top = "┌─ " + title + " " + "─" * max(2, w - len(title) - 3) + "┐"
    lines.append(top)
    for st in plan.steps:
        selected = ctrl == "editable" and st.id == plan.selected_step
        mark = f"  {Color.yellow()}← modified{Style.RESET}" if st.modified else ""
        mark_visible_len = 12 if st.modified else 0
        # Build visible-width body
        prefix_plain = "> " if selected else "  "
        body_plain = f"{prefix_plain}{st.id}. {st.type:<9} {st.target}"
        if st.note:
            body_plain += f"  {st.note}"
        # Truncate to fit box width (leave space for borders and mark)
        max_body = w - 2 - mark_visible_len
        if len(body_plain) > max_body:
            body_plain = body_plain[:max_body - 1] + "…"
        pad = max(1, w - 2 - len(body_plain) - mark_visible_len)
        # Colored body
        cursor = f"{Color.green()}{Style.BOLD}>{Style.RESET} " if selected else "  "
        body_colored = f"{cursor}{Color.gray()}{st.id}.{Style.RESET} {Color.cyan()}{st.type:<9}{Style.RESET} {st.target}"
        if st.note:
            body_colored += f"  {Style.DIM}{st.note}{Style.RESET}"
        lines.append(f"│ {body_colored}{' ' * pad}│{mark}")
    lines.append("└" + "─" * w + "┘")

    if ctrl == "editable":
        lines.append("")
        if plan.phase == "approved":
            lines.append(f"  {Color.green()}Plan ▸ s{Style.RESET}                   {Style.DIM}step current{Style.RESET}")
            lines.append(f"  {Color.green()}Plan ▸ c{Style.RESET}                   {Style.DIM}continue from current{Style.RESET}")
            lines.append(f"  {Color.green()}Plan ▸ Exit run{Style.RESET}            {Style.DIM}leave current run{Style.RESET}")
            lines.append(f"  {Style.DIM}NORMAL: j/k move selected step · s step · c continue · Esc keep run paused{Style.RESET}")
        else:
            lines.append(f"  {Color.green()}Plan ▸ Start execution{Style.RESET}     {Style.DIM}confirm current plan{Style.RESET}")
            lines.append(f"  {Color.green()}Plan ▸ Other information{Style.RESET}   {Style.DIM}revise by conversation{Style.RESET}")
            lines.append(f"  {Color.green()}Plan ▸ e{Style.RESET}                   {Style.DIM}open built-in Editor for plan.yaml{Style.RESET}")
            lines.append(f"  {Color.green()}Plan ▸ Exit run{Style.RESET}            {Style.DIM}leave current run{Style.RESET}")
            lines.append(f"  {Style.DIM}NORMAL: j/k move selected step · e Editor · Start execution · Esc keep run paused{Style.RESET}")
    elif ctrl == "locked":
        lines.append("")
        lines.append(f"  {Color.green()}Plan ▸ Accept and execute{Style.RESET}   {Style.DIM}accept this plan and start Waterfall{Style.RESET}")
        lines.append(f"  {Color.green()}Plan ▸ Other information{Style.RESET}   {Style.DIM}revise by conversation{Style.RESET}")
    return "\n".join(lines)
