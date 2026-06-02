"""Stream（消息流）模型与渲染。

Stream 持有 Message 列表（普通文本 / command 回显 / waterfall OP / plan 块）。
渲染时普通消息直接输出，OP 走 waterfall 渲染器。
"""

from typing import List, Optional
from ..models import Message, OP, ExecutionPlan
from ..style import Style, Color
from .waterfall import render_op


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
                # Phase 标题（三层结构第1层，不可导航）
                out.append(f"{Color.cyan()}{Style.BOLD}▸ Phase: {m.phase_name}{Style.RESET}")
            elif m.msg_type == "waterfall" and m.op:
                out.append(render_op(m.op, is_cursor=is_cursor))
            elif m.msg_type == "plan" and m.plan:
                out.append(render_plan(m.plan))
            else:
                prefix = f"{Color.green()}▸{Style.RESET} " if is_cursor else ""
                out.append(prefix + m.text)
        return "\n".join(out)


def render_plan(plan: ExecutionPlan) -> str:
    """渲染 Plan 审阅块（§13.2）。"""
    lines = []
    ctrl = plan.control
    if ctrl == "editable":
        title = "Execution plan (editable" + (", modified" if plan.modified else "") + ")"
        head = f"{Color.yellow()}⏸ plan_control = editable    waiting for review{Style.RESET}"
    else:
        title = "Execution plan"
        head = f"{Color.blue()}▸ plan_control = locked{Style.RESET}"
    lines.append(head)
    lines.append("")

    width = 64
    lines.append("┌─ " + title + " " + "─" * (width - len(title) - 4) + "┐")
    for st in plan.steps:
        mark = " ← 改了" if st.modified else ""
        body = f"{st.id}. {st.type:<9} {st.target}"
        if st.note:
            body += f"  {st.note}"
        body += mark
        pad = max(1, width - 2 - len(body))
        lines.append(f"│ {body}{' ' * pad}│")
    lines.append("└" + "─" * width + "┘")

    if ctrl == "locked":
        lines.append(f"{Style.DIM}plan_control = locked  →  自动开始执行（不可改）{Style.RESET}")
    elif ctrl == "editable":
        lines.append("")
        lines.append(f"  {Color.green()}/approve{Style.RESET}              批准并执行")
        lines.append(f"  {Color.green()}/plan edit{Style.RESET}            打开 $EDITOR 编辑该 plan")
        lines.append(f"  {Color.green()}/plan add <step>{Style.RESET}      末尾追加一步")
        lines.append(f"  {Color.green()}/plan del <n>{Style.RESET}         删除第 n 步")
        lines.append(f"  {Color.green()}/reject{Style.RESET}               放弃本次 run")
    return "\n".join(lines)
