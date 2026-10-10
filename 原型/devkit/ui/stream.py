"""Stream（消息流）模型与渲染 — 升级版

改进：
- Phase 标题使用 render_phase_header（横线分隔，有视觉重量）
- NORMAL 模式光标整行高亮
- 终端宽度自适应
- 错误/警告 OP 有左边框视觉
"""

from typing import Dict, List, Optional, Tuple
from ..models import Message, OP, ExecutionPlan
from ..style import Style, Color
from .waterfall import render_op, render_phase_header


class Stream:
    """消息流容器。"""

    def __init__(self):
        self.messages: List[Message] = []

    # ---- 添加消息 ----
    def add(self, text: str = "", msg_type: str = "normal", navigable: bool = True,
            op: Optional[OP] = None, plan: Optional[ExecutionPlan] = None,
            tier: str = "user"):
        self.messages.append(Message(
            text=text, msg_type=msg_type, is_navigable=navigable, op=op, plan=plan,
            tier=tier))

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

    # ---- 层级折叠：可见性过滤（doc 14）----
    def _op_by_id(self) -> Dict[str, OP]:
        return {m.op.op_id: m.op for m in self.messages
                if m.op and m.op.op_id}

    def is_visible(self, msg_index: int, developer_mode: bool = True) -> bool:
        """某条消息是否可见：其 op 的任一祖先 collapsed 则隐藏。

        非 op 消息（普通文本 / phase / plan）始终可见。
        N8：developer_mode=False（用户瀑布流）时，tier=='developer' 的 op 及其子树隐藏。
        """
        m = self.messages[msg_index]
        if not m.op:
            # 非 op 文本消息：user 模式下隐藏 developer 层文本（plan.accepted / session.started 等噪声）
            if not developer_mode and getattr(m, "tier", "user") == "developer":
                return False
            return True
        by_id = self._op_by_id()
        # 用户瀑布流：developer 层 op 自身隐藏
        if not developer_mode and getattr(m.op, "tier", "user") == "developer":
            return False
        pid = m.op.parent_id
        seen = set()
        while pid and pid in by_id and pid not in seen:
            seen.add(pid)
            parent = by_id[pid]
            if parent.collapsed:
                return False
            # 用户瀑布流：developer 层父节点自身不显，但不牵连隐藏其 user 层子孙
            # （例如 auto 模式隐藏 node 英文名层，node 下的审批/产物/final_response 仍上浮显示）
            pid = parent.parent_id
        return True

    def visible_indices(self, developer_mode: bool = True) -> List[int]:
        return [i for i in range(len(self.messages)) if self.is_visible(i, developer_mode)]

    def set_collapsed_by_depth(self, max_kind_depth: int, start_index: int = 0):
        """按 kind 层级设折叠深度：1=step,2=node,3=op。

        depth 高于阈值的父节点被 collapsed（隐藏其子）。用于数字键 1-6。
        start_index>0 时只作用于该索引及之后的消息（M：只折叠最后一个轮次）。
        """
        rank = {"step": 1, "node": 2, "op": 3}
        for i, m in enumerate(self.messages):
            if i < start_index:
                continue
            if m.op and m.op.kind in rank:
                m.op.collapsed = rank[m.op.kind] >= max_kind_depth
        # op 是叶子，不承担折叠子节点语义
        for i, m in enumerate(self.messages):
            if i < start_index:
                continue
            if m.op and m.op.kind == "op":
                m.op.collapsed = False

    def last_round_start(self) -> int:
        """最后一个轮次的起点索引：最后一条 ╌ 分隔线之后的位置。

        无分隔线时返回 0（整棵树只有一个轮次）。
        """
        last_divider = -1
        for i, m in enumerate(self.messages):
            if not m.op and "╌" in (m.text or ""):
                last_divider = i
        return last_divider + 1 if last_divider >= 0 else 0

    # ---- 可导航 OP（NORMAL 模式光标用）----
    def navigable_ops(self, developer_mode: bool = True,
                      developer_only: bool = False) -> List[int]:
        """返回可导航且当前可见的消息索引列表。

        doc 16：developer_only=True 时只返回 developer 层轨迹 op（ESC 轨迹视图导航用），
        与 render_rows(developer_only=True) 的可见集一致——否则光标落在不显示的 user 层
        op 上，j/k/Enter 全部"点不动"。"""
        if developer_only:
            return [i for i, m in enumerate(self.messages)
                    if m.is_navigable and m.op is not None
                    and getattr(m.op, "tier", "user") == "developer"
                    and self.is_visible(i, developer_mode=True)]
        return [i for i, m in enumerate(self.messages)
                if m.is_navigable and self.is_visible(i, developer_mode)]

    def error_ops(self, developer_mode: bool = True) -> List[int]:
        return [i for i, m in enumerate(self.messages)
                if m.op and m.op.is_error and self.is_visible(i, developer_mode)]

    def warning_ops(self, developer_mode: bool = True) -> List[int]:
        return [i for i, m in enumerate(self.messages)
                if m.op and m.op.is_warning and self.is_visible(i, developer_mode)]

    # ---- 渲染 ----
    def render_rows(self, cursor_msg_idx: int = -1,
                    normal_mode: bool = False,
                    developer_mode: bool = True,
                    frame: int = 0,
                    developer_only: bool = False) -> Tuple[List[str], Dict[int, Tuple[int, int]]]:
        """Render all messages to physical terminal rows.

        The returned ranges map message indices to half-open physical-row ranges,
        allowing the fullscreen viewport to keep the NORMAL cursor visible.
        折叠的子节点不渲染（层级可见性过滤）。
        N8：developer_mode=False 时隐藏 tier=='developer' 的 op（用户瀑布流）。
        doc 16：developer_only=True 时**只**渲染 developer 层轨迹（ESC 结构化轨迹视图），
        隐藏扁平的 user 层 alive op——两套视图彻底分开。
        """
        rows: List[str] = []
        ranges: Dict[int, Tuple[int, int]] = {}
        for i, message in enumerate(self.messages):
            if developer_only:
                op = message.op
                # 只保留 developer 层 op（step/node/op 轨迹）；user 层 alive op + 纯文本跳过。
                if not (op and getattr(op, "tier", "user") == "developer"):
                    ranges[i] = (len(rows), len(rows))
                    continue
            if not self.is_visible(i, developer_mode):
                # 保留 range 映射（指向当前行位置），避免光标跳到隐藏项时越界
                ranges[i] = (len(rows), len(rows))
                continue
            start = len(rows)
            is_cursor = normal_mode and i == cursor_msg_idx
            if message.msg_type == "phase":
                block = render_phase_header(message.phase_name)
            elif message.msg_type == "waterfall" and message.op:
                block = render_op(message.op, is_cursor=is_cursor, frame=frame)
            elif message.msg_type == "plan" and message.plan:
                block = render_plan(message.plan)
            elif is_cursor:
                block = f"{Color.green()}{Style.BOLD}▶{Style.RESET} {message.text}"
            else:
                block = message.text
            block_rows = block.split("\n") if block != "" else [""]
            rows.extend(block_rows)
            ranges[i] = (start, len(rows))
        return rows, ranges

    def render(self, max_lines: int = 22, cursor_msg_idx: int = -1,
               normal_mode: bool = False, developer_mode: bool = True,
               frame: int = 0) -> str:
        """Render the latest physical rows (legacy/test convenience API)."""
        rows, ranges = self.render_rows(cursor_msg_idx, normal_mode, developer_mode, frame)
        if normal_mode and cursor_msg_idx in ranges:
            first, last = ranges[cursor_msg_idx]
            end = max(last, min(len(rows), first + max_lines))
            start = max(0, end - max_lines)
        else:
            start = max(0, len(rows) - max_lines)
            end = len(rows)
        return "\n".join(rows[start:end])


def render_plan(plan: ExecutionPlan) -> str:
    """渲染 Plan 审阅块（§13.2）。

    N2：按 plan.style 分两种形态——
    - todo：auto 自动协作模式，文字/TODO 清单型（前面是勾选框）
    - metro：workflow 专项处理模式，地铁路线式纵向节点
    """
    if getattr(plan, "style", "todo") == "metro":
        return _render_plan_metro(plan)
    return _render_plan_todo(plan)


def _render_plan_head(plan: ExecutionPlan) -> str:
    ctrl = plan.control
    approved = getattr(plan, "phase", "") == "approved"
    if approved:
        return f"{Color.mint()}▸  Plan ▸    approved plan — executing{Style.RESET}"
    if ctrl == "editable":
        return f"{Color.yellow()}⏸  Plan ▸    editable plan — editing{Style.RESET}"
    return f"{Color.yellow()}⏸  Plan ▸    locked plan waiting for confirmation{Style.RESET}"


def _render_plan_actions(plan: ExecutionPlan) -> list:
    ctrl = plan.control
    approved = getattr(plan, "phase", "") == "approved"
    if ctrl != "editable":
        return []
    if approved:
        return [f"  {Style.DIM}Plan ▸ s step current · Plan ▸ c continue from current · /exit 退出{Style.RESET}"]
    return [f"  {Style.DIM}Start execution · Other information · e 编辑 · /exit 退出{Style.RESET}"]


def _plan_step_lines(plan: ExecutionPlan) -> list:
    """只渲染 Plan 步骤行（不含 head/actions），供瀑布流块与交互区 footer 复用。"""
    lines = []
    ctrl = plan.control
    metro = getattr(plan, "style", "todo") == "metro"
    for i, st in enumerate(plan.steps):
        selected = ctrl == "editable" and st.id == plan.selected_step
        done = st.id < plan.selected_step
        num = f"{Color.gray()}{st.id}.{Style.RESET}"
        note_col = f"  {Style.DIM}{st.note}{Style.RESET}" if st.note else ""
        mod_mark = f"  {Color.amber()}✎{Style.RESET}" if st.modified else ""
        if metro:
            if selected:
                dot = f"{Color.sky()}{Style.BOLD}◉{Style.RESET}"
            elif done:
                dot = f"{Color.mint()}●{Style.RESET}"
            else:
                dot = f"{Color.gray()}○{Style.RESET}"
            kind_col = f"{Color.teal()}{st.type}{Style.RESET}" if not st.modified else f"{Color.amber()}{st.type}{Style.RESET}"
            target_col = f"{Style.BOLD}{st.target}{Style.RESET}" if selected else st.target
            if i > 0:
                lines.append(f"  {Color.gray()}│{Style.RESET}")
            lines.append(f"  {dot}  {num} {kind_col} {target_col}{note_col}{mod_mark}")
        else:
            box = f"{Color.mint()}☑{Style.RESET}" if done else f"{Color.gray()}☐{Style.RESET}"
            cursor = f"{Style.BG_GREEN}{Style.BLACK}▶{Style.RESET}" if selected else " "
            if st.type and st.type not in ("step", "todo"):
                goal = f"{Color.teal()}{st.type}{Style.RESET} " if not st.modified else f"{Color.amber()}{st.type}{Style.RESET} "
            else:
                goal = ""
            goal += f"{Style.BOLD}{st.target}{Style.RESET}" if selected else st.target
            lines.append(f"  {cursor}{box} {num} {goal}{note_col}{mod_mark}")
    return lines


def render_plan_steps_only(plan: ExecutionPlan) -> str:
    """交互区 footer 用：只显步骤行，head/操作由 footer 自行提供。"""
    return "\n".join(_plan_step_lines(plan))


def _render_plan_todo(plan: ExecutionPlan) -> str:
    """auto 自动协作模式：文字/TODO 清单型 Plan（纯文字步骤，不显 node/type）。"""
    lines = [_render_plan_head(plan), ""]
    lines.extend(_plan_step_lines(plan))
    lines.append("")
    lines.extend(_render_plan_actions(plan))
    return "\n".join(lines)


def _render_plan_metro(plan: ExecutionPlan) -> str:
    """workflow 专项处理模式：地铁路线式纵向节点。"""
    lines = [_render_plan_head(plan), ""]
    lines.extend(_plan_step_lines(plan))
    lines.append("")
    lines.extend(_render_plan_actions(plan))
    return "\n".join(lines)

