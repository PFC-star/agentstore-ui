"""DevKit 数据模型。

核心是 OP / Section / Field 三级结构，支撑 Waterfall 树状渲染（§13.1）。
旧实现用扁平 dict（extra_info），无法表达 inputs/related_ops/outputs 这种多级嵌套。
"""

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any, Union


# ============================================================================
# Waterfall OP 模型（§13.1）
# ============================================================================

OP_TYPES = [
    "session_start", "prompt_rendered", "knowledge_retrieval",
    "skill_call", "tool_call", "auth_event", "approval.required",
    "approval.resolved", "user.ask", "tdc_decision", "file_write",
    "workspace_snapshot", "plan_context_compacted", "turn.started", "turn.completed", "run_end",
    "workflow.invocation", "workflow.step", "workflow.attempt",
    "agent.invocation", "agent.final_response", "hook", "user.answer",
    "workflow.completed", "workflow.failed", "workflow.cancelled",
]


@dataclass
class Field_:
    """展开树中的一个叶子字段：key + value。"""
    key: str
    value: str = ""

    # 若该字段本身是一个嵌套子树（如 related_ops 里的每个 op），用 children
    children: List["Node"] = field(default_factory=list)


@dataclass
class Node:
    """展开树的通用节点，可以是 section（有 children）或叶子（有 value）。

    渲染时用 ├─ │ └─ 连接。这是树状结构的核心载体。
    """
    key: str
    value: str = ""
    children: List["Node"] = field(default_factory=list)

    def leaf(self, key: str, value: str = "") -> "Node":
        """链式添加叶子节点。"""
        n = Node(key=key, value=value)
        self.children.append(n)
        return self

    def section(self, key: str, value: str = "") -> "Node":
        """添加 section 节点并返回它（用于继续添加子节点）。"""
        n = Node(key=key, value=value)
        self.children.append(n)
        return n


@dataclass
class OP:
    """一个 Waterfall 操作记录。

    折叠态：[timestamp] symbol  op_label   summary   duration
    展开态：上面 + 树状 sections（每个是一个 Node）
    """
    op_type: str                      # session_start / skill_call / ...
    symbol: str                       # ✓ ✗ ⏸ ▸ ⚠ ...
    label: str                        # 显示名，如 "skill_call" 或 "tool.web_search"
    summary: str = ""                 # 折叠态摘要，如 'research_planner' / 'q="Cursor AI"'
    duration: str = ""                # 右侧耗时，如 "1.8s" / "189ms"
    timestamp: str = ""               # "09:42:02.450"
    sections: List[Node] = field(default_factory=list)  # 展开态的树（参数/请求/响应）
    # 折叠态下也要显示的附加行（错误的 fix_hint / 警告的部分结果），不展开也可见
    inline_hint: List[str] = field(default_factory=list)
    depth: int = 0                    # 嵌套深度（sub_op 缩进用）
    expanded: bool = False            # 当前是否展开自身 sections（看参数）
    op_id: str = ""                   # event_NN，用于 resume / trace 定位
    trace_ref: str = ""               # trace 文件引用

    # ---- doc 14：层级折叠树（step → node → op）字段 ----
    kind: str = "op"                  # step | node | op —— 树层级角色
    parent_id: str = ""               # 父节点 op_id（空=顶层），用于层级可见性过滤
    collapsed: bool = False           # 折叠"子节点"（区别于 expanded=展开自身 sections）
    bare: bool = False                # 主 Agent 裸 op（前缀点 ·，缩进浅一级）
    name_zh: str = ""                 # 中文名（step / todo）；专项 step 与 name_en 组合
    name_en: str = ""                 # 英文名（node / agent_ref）
    superseded: bool = False          # auto 失败恢复中被替代的历史步（置灰划线）
    wait_panel: str = ""              # 等待行去向的面板名（Approval/Requirement/Confirm...）
    # N8：瀑布流分层可见性。user=用户瀑布流(运行中,面向用户,Claude Code 风格)+开发者瀑布流都显示；
    # developer=仅 ESC 开发者瀑布流显示（prompt_rendered / skill 内部 / hooks / tdc / tool 细节等）
    tier: str = "user"

    # ---- doc 16：运行态 run_state + 流式文本 + 并行子代理 ----
    # 默认 done：旧 op 直接终态，渲染/测试与升级前逐字节一致（以下字段纯附加）。
    run_state: str = "done"           # queued/thinking/streaming/waiting/done/error/warn
    partial_text: str = ""            # 已流出前缀（thinking/streaming 每 tick 追加）
    full_text: str = ""               # 完整目标文本（partial 追到等长即流完）
    lane_total: int = 0               # 并行父：子代理总数
    lane_done: int = 0                # 并行父：已到终态子代理数
    sub_steps: List[str] = field(default_factory=list)   # 子代理内部子步（打开→解析→提取）
    sub_step_done: int = 0            # 已完成子步数（○ 未做 / ▸ 进行 / ✓ 已做）
    tool: str = ""                    # 工具名（web_search / bash / read / write…），运行态工具行用
    tool_args: str = ""               # 工具参数摘要（放在 label 后括号里）
    detail_lines: List[str] = field(default_factory=list)  # 折叠的工具输出（ctrl+o 展开全部）
    collapse_summary: str = ""        # 折叠态摘要（如 "exit 0 · +23 lines"）；空则自动 "+N lines"
    _pending_reveal: bool = False     # doc 16：True=尚未进 stream，等 tick 激活时才揭示

    def add_section(self, key: str, value: str = "") -> Node:
        n = Node(key=key, value=value)
        self.sections.append(n)
        return n

    @property
    def is_error(self) -> bool:
        return self.symbol == "✗"

    @property
    def is_warning(self) -> bool:
        return self.symbol == "⚠"

    @property
    def is_waiting(self) -> bool:
        return self.symbol == "⏸"


# ============================================================================
# Stream 消息模型
# ============================================================================

@dataclass
class Message:
    """Stream 中的一条消息。

    msg_type:
      normal     普通文本行（命令输出、提示等）
      command    用户输入的命令回显
      waterfall  一个 OP（用 op 字段承载）
      plan       Plan 审阅块（用 plan 字段承载）
      preview    artifact 预览块
      phase      Phase 标题（三层结构第1层）
    """
    text: str = ""
    msg_type: str = "normal"
    op: Optional[OP] = None
    plan: Optional["ExecutionPlan"] = None
    is_navigable: bool = True   # NORMAL 模式下光标是否可选中
    phase_name: str = ""        # Phase 名称（如 "Knowledge Retrieval"）
    phase_collapsed: bool = False  # Phase 是否折叠
    tier: str = "user"          # N8：user=用户瀑布流可见 / developer=仅 ESC 开发者瀑布流


# ============================================================================
# Plan 审阅模型（§13.2）
# ============================================================================

@dataclass
class PlanStep:
    id: int
    type: str          # retrieve / tool / skill / write
    target: str
    note: str = ""     # 显示用补充说明，如 "(top_k=6)" / "×3"
    modified: bool = False  # editable 档下是否被改过

    def clone(self) -> "PlanStep":
        return PlanStep(self.id, self.type, self.target, self.note, self.modified)


@dataclass
class ExecutionPlan:
    steps: List[PlanStep] = field(default_factory=list)
    control: str = "locked"   # none / locked / editable
    modified: bool = False    # 整体是否被编辑过
    run_id: str = ""
    selected_step: int = 1     # NORMAL 模式下 plan 内部光标
    phase: str = ""            # draft / approved; controls visible Plan actions
    style: str = "todo"        # todo（auto 自动协作，文字/TODO 型）/ metro（workflow 专项，地铁节点型）
    # 原始提案快照（/run plan-reset 恢复用）
    original: List[PlanStep] = field(default_factory=list)
    # doc 16：alive 富流程 Plan 版本（Request-changes revise 循环）
    version: int = 1
    revisions: List[List["PlanStep"]] = field(default_factory=list)  # 历史版本快照
    revise_note: str = ""     # 最近一次"请求修改"的反馈原文

    def snapshot(self):
        """记录当前 steps 为原始提案（首次产出时调用）。"""
        self.original = [s.clone() for s in self.steps]

    def reset(self):
        """恢复到原始提案。"""
        self.steps = [s.clone() for s in self.original]
        for s in self.steps:
            s.modified = False
        self.modified = False

    def renumber(self):
        """重排 step id 为连续 1..N。"""
        for i, s in enumerate(self.steps, 1):
            s.id = i
        if self.steps:
            self.selected_step = max(1, min(self.selected_step, len(self.steps)))
        else:
            self.selected_step = 1


# ============================================================================
# 补全模型（§5）
# ============================================================================

@dataclass
class Completion:
    """一个补全候选项。"""
    text: str               # 实际要插入/补全的文本，如 "/submit"
    description: str = ""    # 右侧描述
    available: bool = True   # 上下文是否可用
    reason: str = ""         # 不可用原因，如 "offline" / "no project"
    score: int = 0           # 模糊匹配分数
    extra: str = ""          # 额外信息，如文件大小 "2.1 MB" / 时间 "(5 min ago)"
    kind: str = "command"    # command / param / file / bash / suggest
