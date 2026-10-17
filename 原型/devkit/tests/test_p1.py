"""Headless 测试：P1 功能（plan 编辑 / ex 命令 / approval.required / 模式动画）。

运行：./venv/bin/python -m devkit.tests.test_p1
"""

import sys
import os
import tempfile
import shutil

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import devkit.state as state_mod
state_mod.STATE_FILE = __import__("pathlib").Path(tempfile.gettempdir()) / "devkit_p1_test_state.json"

from devkit.app import DevKitApp
from devkit import op_builders
from devkit.style import strip_ansi
from devkit.ui.statusbar import render_mode_transition
from devkit.ui.stream import render_plan
from devkit.ui.waterfall import render_op

_fails = []


def check(cond, msg):
    if cond:
        print(f"  ✓ {msg}")
    else:
        print(f"  ✗ FAIL: {msg}")
        _fails.append(msg)


def all_text(app):
    lines = []
    for m in app.stream.messages:
        if m.op:
            lines.append(render_op(m.op))
        elif m.plan:
            lines.append(render_plan(m.plan))
        elif m.text:
            lines.append(m.text)
    return strip_ansi("\n".join(lines))


def fresh_project(suffix=""):
    if state_mod.STATE_FILE.exists():
        state_mod.STATE_FILE.unlink()
    app = DevKitApp()
    app.dispatch("/login alice@test.com")
    proj = os.path.join(tempfile.gettempdir(), f"p1_proj{suffix}")
    if os.path.exists(proj):
        shutil.rmtree(proj)
    os.makedirs(proj, exist_ok=True)
    with open(os.path.join(proj, "metadata.yaml"), "w", encoding="utf-8") as f:
        f.write("name: market-research-agent-demo\n")
    app.state.current_project = "market-research-agent-demo"
    app.state.project_path = proj
    app.state.current_scope = "project"
    app.state.current_page = "Project"
    app.state.current_session = None
    app.state.current_workspace = None
    app.state.plan_control = "locked"
    app.state.approval_behavior = "confirm"
    app.state.capability_tier = "auto"
    app.state.run_state = "idle"
    app.pending_plan = None
    app.pending_plan_action = None
    app.pending_wait_block = None
    app.state.save()
    return app


def collect_editable_requirements(app):
    app.dispatch("目标=测试；范围=当前功能；输出=可执行计划；验收=交互与状态正确")


# ============================================================================
# Plan 编辑（§13.2）
# ============================================================================
def test_plan_edit():
    print("\n[TEST] editable plan 对话/Editor/确认后执行")
    app = fresh_project("_plan")
    app.dispatch('run --plan editable "test"')
    collect_editable_requirements(app)
    check(app.state.plan_control == "editable", "切到 editable 档")
    check(app.state.run_state == "plan_review", "editable run 进入 plan_review")
    plan = app.pending_plan
    check(plan is not None and len(plan.steps) >= 4, "生成 editable plan")

    app.dispatch("Other information")
    check(app._prompt_label() == "Input", "Other information 进入 Input")
    app.dispatch("补充企业安全能力")
    check("plan.feedback.received" in all_text(app), "对话补充更新 plan")

    app.dispatch("s")
    check("plan.not_approved" in all_text(app), "确认前 s 被阻断")

    app.dispatch("i")
    app.dispatch("dd")
    app.dispatch("Regenerate plan")
    txt = all_text(app)
    check(txt.count("plan.action.removed") >= 3, "i/dd/Regenerate 都是 removed action")

    app.dispatch("e")
    check(app._prompt_label() == "Editor", "e 进入内置 Editor")
    app.handler.cmd_ex("wq")
    check(app._prompt_label() == "Plan", "Editor :wq 返回 Plan")

    app.dispatch("Start execution")
    check(app.state.plan_phase == "approved", "Start execution 确认计划")
    app.dispatch("s")
    check(app.state.run_state == "plan_paused", "确认后 s 单步暂停")
    app.dispatch("c")
    check(app.state.run_state == "waiting_prompt", "确认后 c 续跑完成并等待下一轮")


def test_plan_edit_guard():
    print("\n[TEST] 旧 plan 命令守卫")
    app = fresh_project("_guard")
    app.dispatch('run --plan locked "test"')
    app.dispatch("/run plan-del 2")
    check("command.blocked" in all_text(app) or "run.command.removed" in all_text(app),
          "Run 中 /run plan-del 不再执行旧删除")


def test_plan_file_validation_missing_target():
    print("\n[TEST] Plan Editor 保存后校验缺 target")
    app = fresh_project("_planfile")
    app.dispatch('run --plan editable "test"')
    collect_editable_requirements(app)
    plan = app.pending_plan
    app.dispatch("e")
    pending = app.state.pending_editor or {}
    pending["buffer"] = (
        "steps:\n"
        "  - id: 1\n"
        "    type: retrieve\n"
        "    target: knowledge:industry-overview\n"
        "  - id: 2\n"
        "    type: skill\n"
    )
    pending["dirty"] = True
    app.state.pending_editor = pending
    app.state.save()
    app.handler.cmd_ex("wq")
    txt = all_text(app)
    check(app._prompt_label() == "Editor", "校验失败停留在 Editor")
    check("edit.validation_failed" in txt and "missing target" in txt,
          "缺 target 输出明确校验错误")
    check("reopen" in txt and "discard" in txt, "校验错误给 reopen/discard 建议")


# ============================================================================
# ex 命令（§3.4 / §20.5）
# ============================================================================
def test_ex_commands():
    print("\n[TEST] ex 命令 (:w :diff :q :next-error)")
    app = fresh_project("_ex")
    app.dispatch('run --plan none "test"')

    # :q 回 INSERT
    app.state.edit_mode = "NORMAL"
    app.handler.cmd_ex("q")
    check(app.state.edit_mode == "INSERT", ":q 回 INSERT")

    # :write 导出 trace
    app.handler.cmd_ex("write t.json")
    tf = os.path.join(app.state.project_path, ".trismind", "runs", "t.json")
    check(os.path.exists(tf), ":write 导出 trace 文件")
    import json
    check(len(json.loads(open(tf).read())["ops"]) > 0, "trace 含 OP")

    # :diff
    n = len(app.stream.messages)
    app.handler.cmd_ex("diff")
    check(len(app.stream.messages) > n, ":diff 有输出")

    # 未知
    app.handler.cmd_ex("zzz")
    check("Unknown ex command" in all_text(app), "未知 ex 报错")


# ============================================================================
# approval.required（§13.4）
# ============================================================================
def test_interaction_yes():
    print("\n[TEST] approval.required 选择 Allow once")
    app = fresh_project("_uiy")
    app.state.plan_control = "none"
    app.dispatch('run --plan none "create github issue"')
    check(app.state.run_state == "waiting_approval", "approval 拦截 → waiting_approval")
    check(app.pending_wait_block is not None, "有待答交互")
    wait_op = next((m.op for m in app.stream.messages if m.op and m.op.symbol == "⏸"), None)
    check(wait_op is not None, "存在 ⏸ OP")

    app.dispatch("Allow once")
    check(app.pending_wait_block is None, "Allow once 后清空交互")
    check(app.state.run_state == "waiting_prompt", "Allow once 后等待下一轮 prompt")
    check(wait_op.symbol == "✓", "⏸ → ✓")
    pd = [m.op for m in app.stream.messages if m.op and m.op.op_type == "approval.resolved"]
    check(pd and "allow_once" in pd[-1].summary, "Allow once 后记录 approval.resolved approved")
    resp = [m.op for m in app.stream.messages if m.op and m.op.op_type == "turn.completed"]
    check(resp and resp[-1].symbol == "✗", "Allow once 后因未绑定 GitHub auth 失败完成")
    check("CONNECTION_REQUIRED" in all_text(app), "Allow once 后暴露 auth failure")


def test_interaction_no():
    print("\n[TEST] approval.required 选择 Deny")
    app = fresh_project("_uin")
    app.state.plan_control = "none"
    app.dispatch('run "create github issue"')
    app.dispatch("Deny")
    pd = [m.op for m in app.stream.messages if m.op and m.op.op_type == "approval.resolved"]
    check(pd and pd[-1].symbol == "✗", "Deny 后 approval.resolved 失败")
    resp = [m.op for m in app.stream.messages if m.op and m.op.op_type == "turn.completed"]
    check(resp and resp[-1].symbol == "✗", "Deny 后有失败 turn.completed")
    check(app.state.run_state == "waiting_prompt", "Deny 后 run_state 稳定等待下一轮")


def test_interaction_reject_session_scope():
    print("\n[TEST] approval.required 拒绝高风险 session scope")
    app = fresh_project("_uia")
    app.state.plan_control = "none"
    app.dispatch('run "publish issue"')
    app.dispatch("Allow this host for current session")
    check(f"{app.state.current_session}:mcp.github.create_issue" not in app.state.auto_approved,
          "a 不记录当前 session 自动放行")
    check(app.pending_wait_block is not None, "拒绝 session scope 后仍等待选择")
    check("approval.choice.invalid" in all_text(app) or "approval.rejected" in all_text(app),
          "R4 session scope 输出拒绝原因")
    app.dispatch("Allow once")
    check(app.state.run_state == "waiting_prompt", "Allow once 后仍可完成")


def test_interaction_invalid_and_skip():
    print("\n[TEST] approval.required 无效输入 + /skip 阻断")
    app = fresh_project("_uis")
    app.state.plan_control = "none"
    app.dispatch('run "github issue"')
    app.dispatch("zzz")
    check(app.pending_wait_block is not None, "无效输入仍等待")
    check("approval.choice.invalid" in all_text(app), "无效输入报错")
    app.dispatch("/skip")
    check(app.pending_wait_block is not None, "/skip 不清空交互")
    check("command.blocked" in all_text(app) and "scope=run" in all_text(app),
          "/skip 在 Run scope 被阻断")


def test_interaction_payload():
    print("\n[TEST] approval.required Details 查看 payload")
    app = fresh_project("_uid")
    app.state.plan_control = "none"
    app.dispatch('run "github issue"')
    app.dispatch("Details")
    check(app.pending_wait_block is not None, "Details 后仍等待")
    check("payload" in all_text(app).lower(), "Details 显示 payload")


# ============================================================================
# 模式切换动画（§2.1）
# ============================================================================
def test_mode_animation():
    print("\n[TEST] 模式切换动画三帧")
    f1 = strip_ansi(render_mode_transition("NORMAL", 1))
    f2 = strip_ansi(render_mode_transition("NORMAL", 2))
    f3 = strip_ansi(render_mode_transition("NORMAL", 3))
    check("-- INSERT --" in f1, "NORMAL 帧1 = INSERT")
    check("→ NORMAL" in f2, "NORMAL 帧2 = 渐变")
    check("-- NORMAL --" in f3, "NORMAL 帧3 = NORMAL")
    g2 = strip_ansi(render_mode_transition("INSERT", 2))
    check("→ INSERT" in g2, "INSERT 帧2 = 渐变")


# ============================================================================
# P0 回归（Topbar 项目切换规则 / NORMAL jk）
# ============================================================================
def test_banner_auto_opens_cwd_agent():
    print("\n[TEST] banner 自动识别 cwd agent.yaml")
    if state_mod.STATE_FILE.exists():
        state_mod.STATE_FILE.unlink()
    old_cwd = os.getcwd()
    tmp = tempfile.mkdtemp(prefix="p1_cwd_agent_")
    try:
        with open(os.path.join(tmp, "agent.yaml"), "w") as f:
            f.write("name: cwd-agent\n")
        os.chdir(tmp)
        app = DevKitApp()
        app.show_banner()
        check(app.state.current_project == os.path.basename(tmp), "show_banner 设置 current_project")
        check(os.path.realpath(app.state.project_path) == os.path.realpath(tmp), "show_banner 设置 project_path")
    finally:
        os.chdir(old_cwd)
        shutil.rmtree(tmp)


def test_normal_jk_direction():
    print("\n[TEST] NORMAL j/k 方向")
    app = fresh_project("_jk")
    for i in range(3):
        app.stream.add_op(op_builders.build_session_start(ts=f"09:42:0{i}.000"))
    nav = app.stream.navigable_ops()
    app.cursor_msg_idx = nav[0]

    class FakeReadchar:
        class key:
            DOWN = "DOWN"
            UP = "UP"
            ENTER = "\r"
            ESC = "\x1b"

        def __init__(self, key):
            self._key = key

        def readkey(self):
            return self._key

    app._normal_loop(FakeReadchar("j"))
    check(app.cursor_msg_idx == nav[1], "j 向下移动到下一项")
    app._normal_loop(FakeReadchar("UP"))
    check(app.cursor_msg_idx == nav[0], "k 向上移动到上一项")


def test_normal_plan_tui_keys():
    print("\n[TEST] NORMAL editable plan 当前键位")
    app = fresh_project("_plan_keys")
    app.dispatch('run --plan editable "test"')
    collect_editable_requirements(app)
    plan = app.pending_plan
    plan_idx = next(i for i, m in enumerate(app.stream.messages) if m.plan is plan)
    app.cursor_msg_idx = plan_idx
    app.state.edit_mode = "NORMAL"

    class FakeReadchar:
        class key:
            DOWN = "DOWN"
            UP = "UP"
            ENTER = "\r"
            ESC = "\x1b"

        def __init__(self, key):
            self._key = key

        def readkey(self):
            return self._key

    app._normal_loop(FakeReadchar("j"))
    check(plan.selected_step == 2, "j 在 plan 内选择下一步")
    app._normal_loop(FakeReadchar("\r"))
    txt = all_text(app)
    check("plan.action.removed" in txt, "Enter 不再打开 inline step editor")
    n0 = len(plan.steps)
    app._normal_loop(FakeReadchar("a"))
    check(len(plan.steps) == n0, "a 不再插入步骤")
    check("plan.action.removed" in all_text(app), "a 输出 removed action")

    app._normal_loop(FakeReadchar("d"))
    app._normal_loop(FakeReadchar("d"))
    check(len(plan.steps) == n0, "dd 不再删除步骤")
    check("plan.action.removed" in all_text(app), "dd 输出 removed action")

    app._normal_loop(FakeReadchar("s"))
    check("plan.not_approved" in all_text(app), "Start execution 前 s 被阻断")

    app._normal_loop(FakeReadchar("e"))
    check(app._prompt_label() == "Editor", "e 打开内置 Editor")
    app.handler.cmd_ex("q!")
    app.state.edit_mode = "NORMAL"
    app.cursor_msg_idx = plan_idx
    app.dispatch("Start execution")
    app.state.edit_mode = "NORMAL"
    app.cursor_msg_idx = plan_idx
    app._normal_loop(FakeReadchar("s"))
    check(app.state.run_state == "plan_paused", "Start execution 后 s 可单步")


def test_error_warning_trace_navigation():
    print("\n[TEST] NORMAL 错误/警告/trace 导航")
    app = fresh_project("_nav")
    app.stream.add_op(op_builders.build_session_start())
    err = op_builders.build_mcp_tool_call(failed=True)
    warn = op_builders.build_warning_op()
    app.stream.add_op(err)
    app.stream.add_op(warn)
    app.cursor_msg_idx = 0

    class FakeReadchar:
        class key:
            DOWN = "DOWN"
            UP = "UP"
            ENTER = "\r"
            ESC = "\x1b"

        def __init__(self, key):
            self._key = key

        def readkey(self):
            return self._key

    app._normal_loop(FakeReadchar("\x1b[13;2u"))
    check(app.stream.messages[app.cursor_msg_idx].op is err, "Shift+Enter 跳到错误 OP")
    check(err.expanded, "Shift+Enter 自动展开错误 OP")
    app._normal_loop(FakeReadchar("W"))
    check(app.stream.messages[app.cursor_msg_idx].op is warn, "W 跳到警告 OP")
    app._normal_loop(FakeReadchar("\x05"))
    check(app.stream.messages[app.cursor_msg_idx].op is err, "Shift+E/Ctrl+E 跳上一个错误")

    before = len(app.stream.messages)
    app._normal_loop(FakeReadchar("\x0f"))
    txt = all_text(app)
    check(len(app.stream.messages) > before and "trace.open" in txt, "Ctrl+O 打开当前 OP trace")
    app.handler.cmd_ex("next-error")
    check(app.stream.messages[app.cursor_msg_idx].op is err, ":next-error 复用错误跳转")

    no_trace = op_builders.build_warning_op()
    no_trace.trace_ref = ""
    app.stream.add_op(no_trace)
    app.cursor_msg_idx = len(app.stream.messages) - 1
    before = len(app.stream.messages)
    app._normal_loop(FakeReadchar("\x0f"))
    txt = all_text(app)
    check(len(app.stream.messages) > before and "trace.open" in txt, "Ctrl+O 在当前 OP 无 trace 时打开最近 trace")


def test_submit_accepts_none_args():
    print("\n[TEST] submit args=None 防护")
    app = fresh_project("_submit_none")
    app.handler.cmd_submit(None)
    txt = all_text(app)
    check("Not signed in" in txt, "None args 不崩溃并执行登录前置检查")
    check(app.state.current_version in ("0.1.0", "0.1.1"), "None args 保持版本状态有效")


def main():
    print("=" * 60)
    print("P1 功能测试（plan编辑 / ex命令 / approval.required / 动画）")
    print("=" * 60)

    test_plan_edit()
    test_plan_edit_guard()
    test_plan_file_validation_missing_target()
    test_ex_commands()
    test_interaction_yes()
    test_interaction_no()
    test_interaction_reject_session_scope()
    test_interaction_invalid_and_skip()
    test_interaction_payload()
    test_mode_animation()
    test_banner_auto_opens_cwd_agent()
    test_normal_jk_direction()
    test_normal_plan_tui_keys()
    test_error_warning_trace_navigation()
    test_submit_accepts_none_args()

    print("\n" + "=" * 60)
    if _fails:
        print(f"✗ {len(_fails)} 个断言失败")
        for f in _fails:
            print(f"    - {f}")
        sys.exit(1)
    print("✓ 全部通过")
    sys.exit(0)


if __name__ == "__main__":
    main()
