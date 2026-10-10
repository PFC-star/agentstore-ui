"""Headless 测试：doc 16 运行态状态机 + tick 确定性推进 + 富流程 + Plan 审批门（P1）。

覆盖：
- OP.run_state/partial_text/full_text 纯附加，旧 op 渲染逐字节不变。
- 运行态符号：queued○ / thinking✻✳✱ / streaming▸· / waiting⏸ / done✓⏺ / error✗ / warn⚠。
- 富流程：真实 auto prompt → Plan 审批门(locked) → Accept → tick 跑 timeline。
- 富 timeline 关键阶段：需求确认/多源检索/计划已批准/并行(3 子代理)/审批/逐个写产物/TDC 验证/完成。
- live Todo strip 随 tick 同步 ○→▸→✓。
- 审批真实暂停(paused + pending_wait_block)；allow 通过 / deny 降级 warn。
- step 模式：idle pump 不推进，显式单步才推进。
- 用户瀑布流隐藏 developer 层；demo log 不含真实用户名/绝对家目录。

运行：./venv/bin/python -m devkit.tests.test_run_state
"""

import io
import os
import sys
import tempfile
import contextlib
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import devkit.state as state_mod
state_mod.STATE_FILE = Path(tempfile.gettempdir()) / "devkit_run_state_test.json"

from devkit.app import DevKitApp
from devkit.models import OP
from devkit.ui.waterfall import render_op, run_state_glyph
from devkit.ui.statusbar import render_todo_strip
from devkit.style import strip_ansi


_fails = []


def check(cond, msg):
    if cond:
        print(f"  ✓ {msg}")
    else:
        print(f"  ✗ FAIL: {msg}")
        _fails.append(msg)


@contextlib.contextmanager
def _hush():
    old = sys.stdout
    sys.stdout = io.StringIO()
    try:
        yield
    finally:
        sys.stdout = old


class _FakeKeys:
    def __init__(self, keys):
        self.keys = list(keys)
    def readkey(self):
        return self.keys.pop(0)


def _feed_keys(app, keys):
    """通过真实 _insert_loop 喂按键（测试 Ctrl+O/Esc 等）。"""
    fk = _FakeKeys(keys)
    with _hush():
        while fk.keys:
            app._insert_loop(fk)


def _feed_normal_keys(app, keys):
    """通过真实 _normal_loop 喂按键（测试 NORMAL 轨迹视图 j/k/Enter）。"""
    fk = _FakeKeys(keys)
    with _hush():
        while fk.keys:
            app._normal_loop(fk)


def fresh_app():
    if state_mod.STATE_FILE.exists():
        state_mod.STATE_FILE.unlink()
    with _hush():
        app = DevKitApp()
        app.state.current_project = "market-research-agent-demo"
        app.state.current_scope = "run"
        app.state.current_page = "Run"
        app.state.new_session()
    return app


def start_rich(app, prompt="帮我调研一下 AI 编程助手"):
    """真实 auto prompt → understand 段自动播 → 停在 Plan 审批门（plan_gate）。"""
    app.handler._run_alive_demo(prompt)
    for _ in range(80):
        if app.handler.tick() == "plan_gate":
            break


def drive_understand_only(app, prompt="帮我调研一下 AI 编程助手"):
    """只起 understand 段，不 tick——用于断言初始理解态。"""
    app.handler._run_alive_demo(prompt)


def accept_plan(app):
    app.handler.resolve_plan_panel_action("accept")


def drive_to_approval(app, limit=300):
    for _ in range(limit):
        if app.handler.tick() == "approval":
            return True
    return False


def tick_until_op(app, kind, limit=200):
    """驱动 tick 直到指定 kind 的 op 被揭示进 stream（reveal 时序）。返回该 op 或 None。"""
    for _ in range(limit):
        found = next((m.op for m in app.stream.messages if m.op and m.op.kind == kind), None)
        if found is not None:
            return found
        r = app.handler.tick()
        if r in ("approval", "final") or app.alive_run is None:
            return next((m.op for m in app.stream.messages if m.op and m.op.kind == kind), None)
    return None


def drive_to_end(app, limit=500):
    for _ in range(limit):
        if app.alive_run is None:
            return True
        app.handler.tick()
    return app.alive_run is None


def user_view(app, frame=0):
    # 内容加厚后阶段更多，窗口放大以覆盖 understand+execution 全部阶段（测试断言用）。
    return strip_ansi(app.stream.render(max_lines=300, developer_mode=False, frame=frame))


def dev_view(app, frame=0):
    return strip_ansi(app.stream.render(max_lines=120, developer_mode=True, frame=frame))


# ---------------------------------------------------------------------------

def test_backward_compat_default_done():
    print("\n[TEST] 旧 op 默认 run_state=done，渲染逐字节不变")
    legacy = OP(op_type="tool_call", symbol="✓", label="tool.web_search",
                duration="4.7s", kind="op")
    check(legacy.run_state == "done", "OP.run_state 默认 done")
    check(legacy.partial_text == "" and legacy.full_text == "", "流式字段默认空")
    check(legacy.lane_total == 0 and legacy.lane_done == 0, "并行字段默认 0")
    out = strip_ansi(render_op(legacy))
    check("tool.web_search" in out and "✓" in out and "4.7s" in out, "legacy 折叠态保持原样")
    check("○" not in out and "⎿" not in out, "legacy op 不串入运行态符号")


def test_run_state_glyphs():
    print("\n[TEST] 运行态符号系统（thinking 呼吸 / streaming 闪烁）")
    q = OP(op_type="tool_call", symbol="⏺", label="x", kind="action", run_state="queued")
    check(run_state_glyph(q)[0] == "○", "queued → ○")
    th = OP(op_type="tool_call", symbol="⏺", label="x", kind="action", run_state="thinking")
    check((run_state_glyph(th,0)[0], run_state_glyph(th,1)[0], run_state_glyph(th,2)[0]) == ("✻","✳","✱"),
          "thinking → ✻✳✱ 三帧")
    st = OP(op_type="tool_call", symbol="⏺", label="x", kind="action", run_state="streaming")
    check(run_state_glyph(st,0)[0] == "▸" and run_state_glyph(st,1)[0] == "·", "streaming → ▸/· 两帧")
    wa = OP(op_type="tool_call", symbol="⏸", label="x", kind="action", run_state="waiting")
    check(run_state_glyph(wa)[0] == "⏸", "waiting → ⏸")
    er = OP(op_type="tool_call", symbol="✗", label="x", kind="action", run_state="error")
    wn = OP(op_type="tool_call", symbol="⚠", label="x", kind="action", run_state="warn")
    check(run_state_glyph(er)[0] == "✗" and run_state_glyph(wn)[0] == "⚠", "error ✗ / warn ⚠")


def test_understand_phase_then_plan_gate():
    print("\n[TEST] 生成计划前先播 understand 段，理解完才停在 Plan 门")
    app = fresh_app()
    drive_understand_only(app)
    # 理解阶段：executing，尚无 plan 面板
    check(app.state.run_state == "executing", "理解阶段 run_state=executing（非 plan_review）")
    check(app.alive_run is not None and app.alive_run.get("phase") == "understand", "alive_run 处 understand 阶段")
    check(app.pending_plan_panel is None, "理解阶段尚未弹 Plan 面板")
    # 计划阶段隐藏 Todo（Bug 修复：不残留上一轮全 ✓）
    check(not app.state.run_todos, "理解/计划阶段 run_todos 为空（Todo strip 隐藏）")
    # auto tick 应持续推进 understand
    check(app._wants_auto_tick() is True, "理解阶段请求 auto tick 自动播")
    # 驱动到 plan_gate
    reached = None
    for _ in range(80):
        reached = app.handler.tick()
        if reached == "plan_gate":
            break
    check(reached == "plan_gate", "understand 播完抵达 plan_gate")
    txt = user_view(app)
    for frag in ["拆解需求", "bash", "read", "knowledge.search", "归纳研究范围"]:
        check(frag in txt, f"understand 阶段可见：{frag}")


def test_plan_gate_before_execution():
    print("\n[TEST] Plan 门：Accept 后才执行（真·plan mode）")
    app = fresh_app()
    start_rich(app)  # drives understand → plan_gate
    check(app.state.run_state == "plan_review", "抵达 plan_gate → plan_review")
    check(app.pending_plan_is_alive is True, "标记 pending_plan_is_alive")
    check(app.pending_plan is not None and len(app.pending_plan.steps) == 6, "Plan 含 6 步")
    check(app.pending_plan_panel is not None, "交互区出现 Plan 面板")
    check(app._wants_auto_tick() is False, "Plan 门暂停 auto tick（等用户）")
    accept_plan(app)
    check(app.state.run_state == "executing", "Accept 后进入 executing")
    check(app.alive_run is not None, "Accept 后构造执行 timeline")
    check(app.alive_plan_snapshot is not None and app.alive_plan_snapshot.phase == "approved",
          "保存 approved-plan 只读快照")


def test_plan_input_box_confirm():
    print("\n[TEST] Plan 确认走输入框（Claude Code 式），非菜单 picker")
    app = fresh_app()
    start_rich(app)
    panel = strip_ansi("\n".join(app._plan_panel_footer_lines(80)))
    check("我建议按这个计划执行" in panel, "面板顶部 Claude Code 式建议语")
    check("是否按此计划执行" in panel, "面板问是否按此计划执行")
    check("直接回车" in panel or "可以，开始" in panel, "引导：同意就回车/说可以开始")
    check("想改就直接说" in panel, "引导：想改直接说要改哪里")
    # 不再有菜单选项行（●/○ picker）
    check("↑↓ 移动" not in panel, "不再显示菜单 picker 操作提示")
    # 输入框占位=接受词；空 Enter 即接受
    check(app._input_placeholder() == "可以，开始", "输入框占位提示为接受词")
    # Bug2：交互提示不再额外打"计划确认 ▸"重复行
    check(app._interaction_hint() == "", "Plan 面板时 _interaction_hint 不再重复输出")


def test_plan_natural_language_accept():
    print("\n[TEST] 自然语言确认：可以/开始/按这个来… 触发执行；修改词触发 revise")
    for phrase in ["可以，开始", "按这个来", "开始吧", "implement", "同意", "ok go", ""]:
        app = fresh_app(); start_rich(app)
        app.handler.resolve_plan_panel_action(phrase)
        check(app.state.run_state == "executing" and app.alive_run is not None,
              f"确认词 {phrase!r} → 进入执行")
    # 修改词不能被误判为接受
    app = fresh_app(); start_rich(app)
    app.handler.resolve_plan_panel_action("加上 Windsurf")
    check(app.state.run_state == "plan_review" and app.pending_plan.version == 2,
          "修改词 加上 Windsurf → revise（不误接受）")
    app.handler.resolve_plan_panel_action("只看定价")
    check(app.pending_plan.version == 3, "再次 revise → v3")


def test_revise_loop_versions():
    print("\n[TEST] Request-changes revise 循环：改→新版→再确认，保留历史")
    app = fresh_app()
    start_rich(app)
    v1_steps = len(app.pending_plan.steps)
    check(app.pending_plan.version == 1, "初始 v1")
    app.handler.apply_plan_feedback("只看定价，别的先不管")
    check(app.pending_plan.version == 2, "请求修改后 → v2")
    check(len(app.pending_plan.revisions) == 1, "保留 1 个历史版本")
    check(app.pending_plan.revise_note == "只看定价，别的先不管", "记录反馈原文")
    panel = strip_ansi("\n".join(app._plan_panel_footer_lines(80)))
    check("v2" in panel and "只看定价" in panel, "面板显示 v2 + 反馈")
    check(any("仅定价" in (st.target + st.note) for st in app.pending_plan.steps), "计划按反馈收窄为仅定价")
    app.handler.apply_plan_feedback("加上 Windsurf")
    check(app.pending_plan.version == 3 and len(app.pending_plan.steps) == v1_steps + 1, "再改 → v3 且追加一步")
    accept_plan(app)
    check(app.state.run_state == "executing", "多轮 revise 后 Accept 正常进入执行")


def test_subagent_substeps_visible():
    print("\n[TEST] 并行子代理内部子步可见并随进度点亮（○→▸→✓）")
    app = fresh_app()
    start_rich(app); accept_plan(app)
    saw_mixed_substep = False
    while True:
        r = app.handler.tick()
        subs = [m.op for m in app.stream.messages if m.op and m.op.kind == "subagent"]
        # 子代理挂上了内部子步
        if subs and any(su.sub_steps for su in subs):
            txt = strip_ansi(app.stream.render(max_lines=40, developer_mode=False, frame=0))
            # 子步文本出现（打开 cursor.com/pricing 等）
            if "解析套餐表" in txt and "核对官方来源" in txt:
                # 某一刻应同时存在已完成 ✓ 子步与进行 ▸ 子步
                for su in subs:
                    if su.run_state == "streaming" and 0 < su.sub_step_done < len(su.sub_steps):
                        saw_mixed_substep = True
        if r == "approval":
            break
    check(saw_mixed_substep, "并行推进中子代理内部子步呈现 ✓/▸/○ 混合进度")
    # 完成后每个子代理子步全 ✓
    subs = [m.op for m in app.stream.messages if m.op and m.op.kind == "subagent"]
    check(all(su.sub_step_done == len(su.sub_steps) for su in subs if su.sub_steps),
          "并行完成后各子代理子步全部完成")
    txt = strip_ansi(app.stream.render(max_lines=40, developer_mode=False, frame=0))
    check("解析套餐表" in txt and "对比 Individual/Business/Enterprise" in txt and "查订阅口径" in txt,
          "三个子代理各自不同的内部子步都可见")


def test_dynamic_plan_adjust():
    print("\n[TEST] 执行中动态调整计划（发现假设不成立→插入新步）")
    app = fresh_app()
    start_rich(app); accept_plan(app)
    snap0 = len(app.alive_plan_snapshot.steps)
    saw_adjust = False
    mid = ""
    for _ in range(400):
        r = app.handler.tick()
        if r == "plan_adjust":
            saw_adjust = True
            mid = user_view(app)
        if r == "approval":
            break
    check(saw_adjust, "执行中触发 plan_adjust")
    check("调整计划" in mid, "可见 ⚠ 调整计划 op")
    check(len(app.alive_plan_snapshot.steps) == snap0 + 1, "approved-plan 快照追加一步（6→7）")
    check(any(t.get("key") == "gap" for t in app.state.run_todos), "Todo 动态插入 标注来源缺口")
    app.handler.resolve_wait_block("allow once")
    drive_to_end(app)
    txt = user_view(app)
    check("标注来源缺口" in txt, "新增步骤执行并可见")
    check("完成 · 4 产物" in txt, "完成摘要反映新增产物")


def test_rich_stages_visible():
    print("\n[TEST] 富 timeline 关键阶段全可见")
    app = fresh_app()
    start_rich(app); accept_plan(app)
    drive_to_approval(app)
    app.handler.resolve_wait_block("allow once")
    drive_to_end(app)
    txt = user_view(app)
    for frag in ["拆解需求", "bash", "read", "knowledge.search", "归纳研究范围",
                 "计划已批准", "并行调研 3 家竞品", "Cursor", "Copilot", "Claude Code",
                 "解析套餐表", "核对官方来源",          # 并行子代理差异化子步
                 "skill.build_table", "对照表已构建",   # 新增构建对照表阶段
                 "write", "reports/ai-coding-assistants.md", "data/pricing.csv",
                 "TDC 验证", "完成"]:
        check(frag in txt, f"阶段可见：{frag}")
    check("3/3" in txt, "并行父显示 3/3 计数")
    # 完成摘要加厚：关键结论 + plan-based 口径提示
    check("关键结论" in txt, "完成摘要含关键结论段")
    check("plan-based" in txt, "完成摘要点明 Claude Code plan-based 口径")


def test_parallel_subagents_stream():
    print("\n[TEST] 并行 3 子代理各自独立推进（mid-flight 混合态）")
    app = fresh_app()
    start_rich(app); accept_plan(app)
    parent = tick_until_op(app, "parallel")   # reveal 时序：并行父到点才出现
    check(parent is not None and parent.lane_total == 3, "并行父 lane_total=3")
    saw_mixed = False
    for _ in range(300):
        r = app.handler.tick()
        subs = [m.op for m in app.stream.messages if m.op and m.op.kind == "subagent"]
        states = {s.run_state for s in subs}
        if len({"thinking","streaming","done"} & states) >= 2:
            saw_mixed = True
        if r == "approval":
            break
    check(saw_mixed, "并行执行中出现过混合运行态（子代理互不阻塞）")
    check(parent.lane_done == 3 and parent.run_state == "done", "审批前并行父 3/3 done")


def test_live_todo_strip_syncs():
    print("\n[TEST] live Todo strip 随 tick 同步 ○→▸→✓")
    app = fresh_app()
    start_rich(app); accept_plan(app)
    keys = [t["key"] for t in app.state.run_todos]
    check(keys == ["plan","parallel","approval","write","validate"], "执行段 Todo 五项就位（理解阶段的已并入）")
    check(all(t["status"] in ("todo","running") for t in app.state.run_todos), "起始无 done")
    drive_to_approval(app)
    by = {t["key"]: t["status"] for t in app.state.run_todos}
    check(by["plan"] == "done" and by["parallel"] == "done", "抵达审批时 计划就绪/并行 已 done")
    check(by["approval"] == "running", "审批项 running")
    strip = strip_ansi(render_todo_strip(app.state, width=60))
    check("联网审批" in strip and "running" in strip, "Todo strip 渲染出 running 审批项")
    app.handler.resolve_wait_block("allow once")
    drive_to_end(app)
    check(all(t["status"] == "done" for t in app.state.run_todos), "完成后全部 done（含动态插入的 缺口项）")
    check(any(t["key"] == "gap" for t in app.state.run_todos), "动态插入的 gap 项存在且完成")


def test_approval_pause_and_allow():
    print("\n[TEST] 审批真实暂停 + allow 完成 + _finish_run 收尾")
    app = fresh_app()
    start_rich(app); accept_plan(app)
    check(drive_to_approval(app), "tick 抵达 approval")
    check(app.alive_run.get("paused") is True, "alive_run 进入 paused")
    check((app.pending_wait_block or {}).get("kind") == "alive_demo_approval", "注册审批面板")
    check(app.state.run_state == "waiting_approval", "run_state=waiting_approval")
    check(app.handler.tick() == "paused", "暂停期间 tick no-op")
    check(app._wants_auto_tick() is False, "暂停期间不请求 auto tick")
    app.handler.resolve_wait_block("allow once")
    check(drive_to_end(app), "allow 后跑到完成")
    check(app.state.run_state == "waiting_prompt", "_finish_run 收尾回 waiting_prompt")
    txt = user_view(app)
    check("已允许 · web.read cursor.com" in txt, "审批通过 fallback hint")
    check("reports/ai-coding-assistants.md" in txt, "产物路径可见")
    check("panfuchang" not in txt and "/Users/" not in txt, "不含真实用户名/绝对家目录")


def test_approval_deny_degrades():
    print("\n[TEST] deny → 审批降级 ⚠ + fallback，run 继续到完成")
    app = fresh_app()
    start_rich(app); accept_plan(app)
    drive_to_approval(app)
    appr = app.pending_wait_block["op"]
    app.handler.resolve_wait_block("deny")
    check(appr.run_state == "warn" and appr.symbol == "⚠", "deny → 审批 op 降级 warn")
    drive_to_end(app)
    check(app.state.run_state == "waiting_prompt", "deny 后仍跑到完成")
    check("网络访问被拒绝" in user_view(app), "deny fallback hint 可见")


def test_tier_visibility():
    print("\n[TEST] 运行态 op 属 user 层，两视图都可见")
    app = fresh_app()
    start_rich(app); accept_plan(app)
    drive_to_approval(app); app.handler.resolve_wait_block("allow once"); drive_to_end(app)
    check("并行调研 3 家竞品" in user_view(app), "用户视图含运行态行")
    check("并行调研 3 家竞品" in dev_view(app), "开发者视图也含运行态行")


def test_step_mode_gating():
    print("\n[TEST] step 模式：idle pump 不推进，显式单步才推进")
    app = fresh_app()
    app.stream_mode = "step"
    start_rich(app); accept_plan(app)
    i0 = app.alive_run["i"]
    with _hush():
        app._pump_once()
    check(app.alive_run["i"] == i0, "step 模式 pump 不推进 timeline")
    check(app._wants_auto_tick() is False, "step 模式不请求 auto tick")
    i_before = app.alive_run["i"]
    app.step_tick()
    check(app.alive_run["i"] > i_before, "显式 step_tick 推进执行段 timeline")


def test_auto_route_and_flat_coexist():
    print("\n[TEST] 路由：真实 auto prompt 走富流程；扁平市场调研家族仍走 flat")
    h = fresh_app().handler
    check(h._is_flat_market_research_prompt("Compare AI coding assistants positioning and export a market report"),
          "market report 家族判定为 flat")
    check(h._is_flat_market_research_prompt("研究 AI coding assistants 的定价、定位和差异"),
          "研究定价 prompt 判定为 flat")
    check(not h._is_flat_market_research_prompt("帮我调研一下有哪些 AI 编程工具"),
          "普通调研 prompt 不属 flat 家族（走富流程）")


def test_prompt_label_not_plan():
    print("\n[TEST] alive 计划确认角标是普通 prompt（不显 Plan）")
    app = fresh_app()
    start_rich(app)
    check(app.state.run_state == "plan_review", "在 plan_gate")
    check(app._prompt_label().startswith("run:"), "角标 = run:sess（非 Plan）")
    prefix = strip_ansi(app._input_prefix())
    check("⏸" not in prefix and prefix.strip().endswith("▸"), "输入前缀是普通绿色 prompt（无 ⏸ 暂停标）")


def test_tool_ops_collapsible():
    print("\n[TEST] 工具执行行 + 折叠输出（Claude Code 式 +N lines）")
    app = fresh_app()
    drive_understand_only(app)  # 起 understand 段（含 bash/read/knowledge.search 工具）
    for _ in range(120):
        if app.handler.tick() == "plan_gate":
            break
    txt = user_view(app)
    check("bash(ls -R workspace/)" in txt, "bash 工具行显示 tool(args)")
    check("read(prompts/dod.md)" in txt, "read 工具行显示 tool(args)")
    check("(ctrl+o 展开)" in txt, "工具输出折叠为 (ctrl+o 展开)")
    # 折叠态不显示明细全文
    check("metadata:" not in txt, "折叠态不泄露明细全文")


def test_ctrl_o_detail_page():
    print("\n[TEST] Ctrl+O 进入全屏运行详情页（工具输出全文），Esc 返回")
    import shutil, os
    app = fresh_app()
    drive_understand_only(app)
    for _ in range(120):
        if app.handler.tick() == "plan_gate":
            break
    check(app._has_expandable_alive(), "存在可展开工具 op")
    check(app.detail_page is False, "初始不在详情页")
    # Ctrl+O 进入详情页
    _feed_keys(app, ["\x0f"])
    check(app.detail_page is True, "Ctrl+O → 进入详情页")
    check(app._wants_auto_tick() is False, "详情页冻结 auto tick")
    # 详情页渲染工具输出全文
    orig = shutil.get_terminal_size
    shutil.get_terminal_size = lambda fallback=(80, 24): os.terminal_size((120, 30))
    try:
        with _hush():
            app._render_detail_page(120, 30)
    finally:
        shutil.get_terminal_size = orig
    frame_txt = strip_ansi("\n".join(app.last_frame.lines))
    check("运行详情" in frame_txt, "详情页标题 运行详情")
    body = strip_ansi("\n".join(app.last_frame.content_lines))
    check("metadata:" in body or "不得虚构" in body, "详情页展示工具输出全文")
    # Esc 返回
    _feed_keys(app, ["\x1b"])
    check(app.detail_page is False, "Esc → 返回运行视图")


def test_developer_trajectory():
    print("\n[TEST] 开发者轨迹视图（turn→step→node→op 结构化，复刻网页；用户视图隐藏）")
    app = fresh_app()
    start_rich(app); accept_plan(app)
    drive_to_approval(app); app.handler.resolve_wait_block("allow once"); drive_to_end(app)
    # 用户视图（developer_mode=False）隐藏 developer 层轨迹
    uv = strip_ansi(app.stream.render(max_lines=300, developer_mode=False, frame=0))
    check("research_cursor" not in uv, "用户视图隐藏 developer 层 node")
    check("prompt_rendered" not in uv, "用户视图隐藏 developer 层 op")
    # 开发者轨迹（developer_only）= 纯结构化 turn→step→node→op
    rows, _ = app.stream.render_rows(cursor_msg_idx=-1, normal_mode=True, developer_only=True)
    dv = strip_ansi("\n".join(rows))
    check("Turn 1" in dv, "轨迹顶层 Turn 分组")
    for step in ["understand", "plan", "research (parallel", "approval", "synthesize", "validate"]:
        check(step in dv, f"轨迹含 step：{step}")
    check("research_cursor" in dv and "research_copilot" in dv and "research_claude" in dv,
          "research step 下有 3 个 subagent 泳道")
    check("tool.web_fetch" in dv and "tdc_decision" in dv and "final_response" in dv,
          "subagent 下有完整 op 子树")
    check("tool.bash" in dv and "tool.read" in dv and "tool.write" in dv,
          "轨迹含 bash/read/write 工具调用")
    # developer_only 不混入扁平 user 层 alive op
    check("并行调研 3 家竞品" not in dv, "developer_only 视图不混入 user 层扁平 op")


def test_done_glyph_unified():
    print("\n[TEST] 完成态符号统一为 ✓（去掉 ⏺ 实心圆歧义）")
    from devkit.ui.waterfall import run_state_glyph
    from devkit.models import OP
    done = OP(op_type="tool_call", symbol="⏺", label="x", kind="action", run_state="done")
    check(run_state_glyph(done)[0] == "✓", "done 动作 → ✓（非 ⏺）")
    warn = OP(op_type="tool_call", symbol="⚠", label="x", kind="action", run_state="warn")
    check(run_state_glyph(warn)[0] == "⚠", "warn 仍 ⚠")
    err = OP(op_type="tool_call", symbol="✗", label="x", kind="action", run_state="error")
    check(run_state_glyph(err)[0] == "✗", "error 仍 ✗")


def test_scroll_no_content_loss():
    print("\n[TEST] 向上滚动不丢内容（developer_mode 一致，over-scroll 正确 clamp）")
    import shutil, os
    app = fresh_app()
    drive_understand_only(app)
    for _ in range(120):
        if app.handler.tick() == "plan_gate":
            break
    orig = shutil.get_terminal_size
    shutil.get_terminal_size = lambda fallback=(80, 24): os.terminal_size((120, 30))
    try:
        with _hush():
            app._render_frame()
        rows, _ = app.stream.render_rows(cursor_msg_idx=app.cursor_msg_idx,
                                         normal_mode=False, developer_mode=False, frame=0)
        viewport = len(app.last_frame.content_lines)
        expected_max = max(0, len(rows) - viewport)
        # 大幅 over-scroll 应 clamp 到 expected_max，不越界
        with _hush():
            app._scroll_viewport_lines(+100)
        check(app.viewport_offset == expected_max,
              f"over-scroll clamp 到 {expected_max}（用户视图行数，非 developer 53 行）")
        with _hush():
            app._render_frame()
        nonblank = [l for l in app.last_frame.content_lines if strip_ansi(l).strip()]
        check(len(nonblank) >= min(viewport, len(rows)) - 1,
              "over-scroll 后内容区仍充满（不空白丢内容）")
    finally:
        shutil.get_terminal_size = orig


def test_assistant_text_segments():
    print("\n[TEST] assistant 文本段（无 ⏺ 圆点的说明段落）")
    app = fresh_app()
    drive_understand_only(app)
    for _ in range(120):
        if app.handler.tick() == "plan_gate":
            break
    txt = user_view(app)
    check("好的，我来调研主流 AI 编程助手" in txt, "开场 assistant 说明可见")
    check("下面是我建议的执行计划" in txt, "转入计划前 assistant 说明可见")


def test_todo_collapse_and_scroll_floor():
    print("\n[TEST] 运行中 Todo 折叠一行 + 滚动视口保底")
    import shutil, os
    from devkit.ui.statusbar import render_todo_strip
    app = fresh_app()
    start_rich(app); accept_plan(app)
    # 折叠态渲染为一行摘要
    collapsed = strip_ansi(render_todo_strip(app.state, width=60, collapsed=True))
    check("Ctrl+T 展开" in collapsed, "折叠 Todo 显示 Ctrl+T 展开提示")
    check(collapsed.count("\n") <= 2, "折叠 Todo ≤ 2 行（分隔线 + 摘要）")
    # 展开态是多行
    expanded = strip_ansi(render_todo_strip(app.state, width=60, collapsed=False))
    check(expanded.count("\n") >= 4, "展开 Todo 是多行")
    # 滚动视口保底：小终端下内容区 ≥ 8 行
    orig = shutil.get_terminal_size
    shutil.get_terminal_size = lambda fallback=(80, 24): os.terminal_size((110, 20))
    try:
        for _ in range(20):
            with _hush():
                app._render_frame()
            app.handler.tick()
        with _hush():
            app._render_frame()
        check(len(app.last_frame.content_lines) >= 8, "执行中内容区 ≥ 8 行（滚动可见，不塌成 2 行）")
    finally:
        shutil.get_terminal_size = orig


def test_time_ordered_reveal():
    print("\n[TEST] 用户瀑布流按时间逐个出现（op 到点才进 stream，image #11）")
    app = fresh_app()
    drive_understand_only(app)
    def nops():
        return len([m for m in app.stream.messages if m.op])
    counts = [nops()]
    for _ in range(40):
        r = app.handler.tick()
        counts.append(nops())
        if r == "plan_gate":
            break
    check(counts[0] <= 2, "建流时 stream 里只有极少 op（非全部提前）")
    check(counts == sorted(counts), "op 数随 tick 单调增加（逐个揭示）")
    check(counts[-1] > counts[0], "理解阶段结束时揭示了更多 op")


def test_write_not_premature():
    print("\n[TEST] write 未到阶段不提前显示（image #11 的核心 bug）")
    app = fresh_app()
    start_rich(app); accept_plan(app)
    def has_write():
        return any(m.op and getattr(m.op, "tool", "") == "write" for m in app.stream.messages)
    check(not has_write(), "刚进执行段：write 未出现")
    # 驱动到审批（write 在审批之后）
    drive_to_approval(app)
    check(not has_write(), "审批阶段：write 仍未出现（它在审批之后）")
    app.handler.resolve_wait_block("allow once")
    # 继续，write 到点才出现
    appeared = False
    for _ in range(80):
        app.handler.tick()
        if has_write():
            appeared = True
            break
    check(appeared, "审批通过后进入写产物阶段，write 才出现")


def test_ctrl_o_always_enters_page():
    print("\n[TEST] Ctrl+O 在 run scope 总能进详情页（即使早期暂无工具输出）")
    app = fresh_app()
    drive_understand_only(app)   # 刚起，几乎没有工具 op
    check(app.detail_page is False, "初始不在详情页")
    _feed_keys(app, ["\x0f"])
    check(app.detail_page is True, "Ctrl+O 早期也进详情页（不再静默无反应）")
    check(app._wants_auto_tick() is False, "详情页冻结推进（不会被 pump 覆盖）")
    _feed_keys(app, ["\x1b"])
    check(app.detail_page is False, "Esc 返回")
    # 驱动到有工具输出后再进，页面显示全文
    for _ in range(120):
        if app.handler.tick() == "plan_gate":
            break
    _feed_keys(app, ["\x0f"])
    import shutil, os
    orig = shutil.get_terminal_size
    shutil.get_terminal_size = lambda fallback=(80, 24): os.terminal_size((120, 34))
    try:
        with _hush():
            app._render_detail_page(120, 34)
    finally:
        shutil.get_terminal_size = orig
    body = strip_ansi("\n".join(app.last_frame.content_lines))
    check("metadata:" in body or "workspace/input" in body, "详情页展示工具输出全文")


def test_workflow_alive_runtime():
    print("\n[TEST] workflow 专项处理富运行态（node 地铁 + 并行渲染 + 审批 + Ctrl+O）")
    import io, contextlib
    from devkit.app import DevKitApp
    if state_mod.STATE_FILE.exists():
        state_mod.STATE_FILE.unlink()
    with contextlib.redirect_stdout(io.StringIO()):
        app = DevKitApp()
        app.dispatch("/open travel-ppt-agent")
        app.dispatch("/run")
        app._shift_tab_switch_mode()   # → deck_production
        mode = app.handler._current_mode_key()
        app.dispatch("做一份东京提案")
    check(mode == "deck_production", "Shift+Tab 切到 deck_production 专项")
    check(app.alive_run is not None and app.alive_run.get("phase") == "workflow",
          "专项提交后进入 workflow 富运行态（非旧静态）")
    # 驱动到审批：应见 node 地铁 + 并行渲染
    reached = None
    for _ in range(300):
        reached = app.handler.tick()
        if reached == "approval":
            break
    check(reached == "approval", "workflow tick 抵达审批暂停")
    uv = strip_ansi(app.stream.render(max_lines=60, developer_mode=False, frame=0))
    for frag in ["准备客户资料", "生成提案方案", "并行渲染大纲页", "构建并审核 PPT", "确认并发布交付"]:
        check(frag in uv, f"workflow node 可见：{frag}")
    check("4/4" in uv or "▸" in uv, "并行渲染显示 n/N 计数")
    check("首次失败，重试成功" in uv, "渲染失败重试可见")
    check("skill.make_outline" in uv and "12 页大纲" in uv, "workflow 生成大纲阶段可见")
    check("skill.review_deck" in uv and "四维审核" in uv, "workflow 四维审核阶段可见")
    check("封面+概览" in uv and "日程 1-3" in uv, "并行渲染的页组差异化可见")
    # Ctrl+O 详情页在 workflow 下可用
    _feed_keys(app, ["\x0f"])
    check(app.detail_page is True, "workflow 下 Ctrl+O 进详情页")
    _feed_keys(app, ["\x1b"])
    # 完成
    app.handler.resolve_wait_block("allow once")
    for _ in range(200):
        if app.alive_run is None:
            break
        app.handler.tick()
    check(app.state.run_state == "waiting_prompt", "workflow 富流程跑到完成")
    # 开发者轨迹有 workflow node 层级
    rows, _ = app.stream.render_rows(cursor_msg_idx=-1, normal_mode=True, developer_only=True)
    dv = strip_ansi("\n".join(rows))
    check("Workflow · deck_production" in dv, "开发者轨迹有 workflow 分组")
    check("prepare_trip_context" in dv and "deliver_deck" in dv, "开发者轨迹有 workflow node 层级")


def test_dev_trajectory_navigation():
    print("\n[TEST] 开发者轨迹按键可用（j/k 移动 · Enter 折叠 · 角色徽章 · 时间线泳道）")
    app = fresh_app()
    start_rich(app); accept_plan(app)
    drive_to_approval(app); app.handler.resolve_wait_block("allow once"); drive_to_end(app)
    # 进 NORMAL 轨迹视图
    _feed_keys(app, ["\x1b"])   # Esc
    check(app.state.edit_mode == "NORMAL", "Esc 进 NORMAL 轨迹视图")
    check(app._in_dev_trajectory() is True, "识别为开发者轨迹视图")
    dev_nav = app.stream.navigable_ops(developer_only=True)
    check(len(dev_nav) > 0, "developer 层 nav 集非空")
    check(app.cursor_msg_idx in dev_nav, "光标落在 developer 层 op（不是隐藏的 user 层）")
    # 角色徽章 + 时间线泳道（在任何折叠操作之前，全展开态下检查）
    dv0 = strip_ansi("\n".join(app.stream.render_rows(cursor_msg_idx=-1, normal_mode=True, developer_only=True)[0]))
    check("TOOL" in dv0 and "RESP" in dv0, "op 行带角色徽章 TOOL/RESP（对齐网页 viewer）")
    lane = strip_ansi(app._trajectory_timeline_lane(120))
    check("tools" in lane and "model" in lane, "顶部时间线泳道 tools/model")
    # j 向下移动，光标应停在 developer op 上
    idx0 = app.cursor_msg_idx
    _feed_normal_keys(app, ["j"])
    check(app.cursor_msg_idx != idx0 and app.cursor_msg_idx in dev_nav, "j 移动到下一个 developer op")
    _feed_normal_keys(app, ["k"])
    check(app.cursor_msg_idx == idx0, "k 回到上一个")
    # Enter 折叠光标所在 step/node（导航到一个 step/node）
    for _ in range(20):
        cur = app.stream.messages[app.cursor_msg_idx].op
        if cur and cur.kind in ("step", "node"):
            break
        _feed_normal_keys(app, ["j"])
    cur = app.stream.messages[app.cursor_msg_idx].op
    if cur and cur.kind in ("step", "node"):
        was = cur.collapsed
        _feed_normal_keys(app, ["\r"])
        check(cur.collapsed != was, "Enter 折叠/展开当前 step/node")


def test_workflow_debug_stepping():
    print("\n[TEST] workflow node 级调试（F9 开关 / F10 下一步 / F5 执行完 / 地铁图）")
    import io, contextlib
    from devkit.app import DevKitApp
    from devkit.input import line_editor as le
    if state_mod.STATE_FILE.exists():
        state_mod.STATE_FILE.unlink()
    with contextlib.redirect_stdout(io.StringIO()):
        app = DevKitApp()
        app.dispatch("/open travel-ppt-agent")
        app.dispatch("/run")
        app._shift_tab_switch_mode()   # → deck_production
        app.dispatch("做一份东京提案")
    h = app.handler
    check(app.alive_run is not None and app.alive_run.get("phase") == "workflow",
          "workflow 富运行态就绪")
    # F9 开调试
    ok = h.alive_debug_toggle()
    check(ok and app.alive_run.get("debug") is True, "F9 开启调试")
    check(app._interaction_hint().find("DEBUG") >= 0, "输入框上方显 DEBUG 标识")
    # tick 应停在第一个 node 边界
    reached = None
    for _ in range(20):
        reached = h.tick()
        if reached == "debug_paused":
            break
    check(reached == "debug_paused", "调试开启后 tick 停在 node 断点")
    check(app._wants_auto_tick() is False, "断点处冻结自动推进（等 F10/F5）")
    m = app.alive_run.get("debug_metro", {})
    check(m.get("current") == 1 and m.get("total") == 4, "地铁图定位 node 1/4")
    check(m.get("step_names") == ["准备客户资料", "生成提案方案", "构建并审核 PPT", "确认并发布交付"],
          "地铁图列出 4 个 workflow node")
    footer = strip_ansi("\n".join(app._alive_debug_footer_lines(110)))
    check("◉" in footer and "当前" in footer, "地铁图 footer 高亮当前 node ◉")
    check("F10" in footer and "F5" in footer, "footer 显示 F10/F5 控制")
    # F10 逐 node 单步
    def step():
        h.alive_debug_step()
        for _ in range(200):
            r = h.tick()
            if r in ("debug_paused", "approval", "final") or app.alive_run is None:
                return r
        return None
    r = step()
    check(app.alive_run.get("debug_metro", {}).get("current") == 2, "F10 → node 2")
    r = step()
    check(app.alive_run.get("debug_metro", {}).get("current") == 3, "F10 → node 3")
    # F5 continue：关调试跑到结束（node4 有审批，放行后完成）
    h.alive_debug_continue()
    check(app.alive_run.get("debug") is False, "F5 关调试转自动")
    for _ in range(300):
        r = h.tick()
        if r == "approval":
            h.resolve_wait_block("allow once")
        if app.alive_run is None:
            break
    check(app.state.run_state == "waiting_prompt", "continue 后 workflow 跑到完成")


def main():
    print("=" * 66)
    print("doc 16 运行态 + 富流程 + Plan 审批门 测试（P1）")
    print("=" * 66)
    test_backward_compat_default_done()
    test_run_state_glyphs()
    test_understand_phase_then_plan_gate()
    test_plan_gate_before_execution()
    test_plan_input_box_confirm()
    test_plan_natural_language_accept()
    test_revise_loop_versions()
    test_rich_stages_visible()
    test_parallel_subagents_stream()
    test_subagent_substeps_visible()
    test_prompt_label_not_plan()
    test_tool_ops_collapsible()
    test_ctrl_o_detail_page()
    test_ctrl_o_always_enters_page()
    test_time_ordered_reveal()
    test_write_not_premature()
    test_developer_trajectory()
    test_workflow_alive_runtime()
    test_workflow_debug_stepping()
    test_dev_trajectory_navigation()
    test_done_glyph_unified()
    test_scroll_no_content_loss()
    test_assistant_text_segments()
    test_todo_collapse_and_scroll_floor()
    test_dynamic_plan_adjust()
    test_live_todo_strip_syncs()
    test_approval_pause_and_allow()
    test_approval_deny_degrades()
    test_tier_visibility()
    test_step_mode_gating()
    test_auto_route_and_flat_coexist()
    print("\n" + "=" * 66)
    if _fails:
        print(f"✗ {len(_fails)} 个断言失败")
        for f in _fails:
            print(f"    - {f}")
        sys.exit(1)
    else:
        print("✓ 全部通过")
        sys.exit(0)


if __name__ == "__main__":
    main()
