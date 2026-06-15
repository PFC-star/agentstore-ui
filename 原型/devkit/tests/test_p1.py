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

_fails = []


def check(cond, msg):
    if cond:
        print(f"  ✓ {msg}")
    else:
        print(f"  ✗ FAIL: {msg}")
        _fails.append(msg)


def all_text(app):
    return strip_ansi("\n".join(m.text for m in app.stream.messages if m.text))


def fresh_project(suffix=""):
    if state_mod.STATE_FILE.exists():
        state_mod.STATE_FILE.unlink()
    app = DevKitApp()
    app.dispatch("/login alice@test.com")
    proj = os.path.join(tempfile.gettempdir(), f"p1_proj{suffix}")
    if os.path.exists(proj):
        shutil.rmtree(proj)
    app.dispatch(f"/new p {proj} full")
    return app


# ============================================================================
# Plan 编辑（§13.2）
# ============================================================================
def test_plan_edit():
    print("\n[TEST] plan 编辑 (del/add/move/reset)")
    app = fresh_project("_plan")
    app.dispatch('/run --plan editable "test"')
    check(app.state.plan_control == "editable", "切到 editable 档")
    check(app.state.run_state == "plan_review", "editable run 进入 plan_review")
    check(app.state.plan_phase == "requirement", "先进入 requirement phase")
    app.dispatch("/approve requirement")
    check(app.state.plan_phase == "design", "approve requirement 后进入 design phase")
    app.dispatch("/approve design")
    check(app.state.plan_phase == "task", "approve design 后进入 task phase")
    plan = app.pending_plan
    n0 = len(plan.steps)
    check(n0 == 6, f"初始 6 步 (got {n0})")

    app.dispatch("/run plan-del 3")
    check(len(plan.steps) == n0 - 1, "del 删一步")
    check(plan.modified, "plan 标记为 modified")

    app.dispatch("/run plan-add tool github_create 创建issue")
    check(len(plan.steps) == n0, "add 加一步")
    check(plan.steps[-1].target == "github_create", "新步 target 正确")

    app.dispatch("/run plan-move 1 3")
    ids = [s.id for s in plan.steps]
    check(ids == list(range(1, len(ids) + 1)), "move 后 id 重排连续")

    app.dispatch("/run plan-reset")
    check(len(plan.steps) == n0 and not plan.modified, "reset 恢复原始提案")

    app.dispatch("/approve")
    check(app.state.run_state == "waiting_prompt", "approve 后等待下一轮 prompt")
    check(app.pending_plan is None, "approve 后 pending_plan 清空")


def test_plan_reject():
    print("\n[TEST] plan reject")
    app = fresh_project("_reject")
    app.dispatch('/run --plan editable "test"')
    app.dispatch("/approve requirement")
    app.dispatch("/reject")
    check(app.state.run_state == "idle", "reject 后 idle")
    check(app.pending_plan is None, "reject 后 pending_plan 清空")


def test_plan_edit_guard():
    print("\n[TEST] plan 编辑守卫（无审阅时报错）")
    app = fresh_project("_guard")
    app.dispatch('/run --plan locked "test"')
    app.dispatch("/run plan-del 2")  # 没有 plan_review
    check("No editable plan" in all_text(app), "无审阅时 /run plan-del 报错")


def test_plan_file_validation_missing_target():
    print("\n[TEST] plan.yaml 保存后校验缺 target")
    app = fresh_project("_planfile")
    app.dispatch('/run --plan editable "test"')
    app.dispatch("/approve requirement")
    app.dispatch("/approve design")
    plan = app.pending_plan
    run_dir = os.path.join(app.state.project_path, ".trismind", "runs", plan.run_id)
    os.makedirs(run_dir, exist_ok=True)
    plan_file = os.path.join(run_dir, "plan.yaml")
    with open(plan_file, "w") as f:
        f.write("steps:\n")
        f.write("  - id: 1\n")
        f.write("    type: retrieve\n")
        f.write("    target: knowledge:industry-overview\n")
        f.write("  - id: 2\n")
        f.write("    type: skill\n")
    app.handler._reload_plan_file(plan, __import__("pathlib").Path(plan_file))
    txt = all_text(app)
    check("plan.validate failed" in txt and "missing required field \"target\"" in txt,
          "缺 target 输出明确校验错误")
    check("/run plan-reset" in txt and "E" in txt, "校验错误给修复/跳转建议")


# ============================================================================
# ex 命令（§3.4 / §20.5）
# ============================================================================
def test_ex_commands():
    print("\n[TEST] ex 命令 (:w :diff :q :next-error)")
    app = fresh_project("_ex")
    app.dispatch('/run --plan none "test"')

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
    print("\n[TEST] approval.required 回答 y")
    app = fresh_project("_uiy")
    app.state.plan_control = "none"
    app.dispatch("/tool mcp add")
    app.dispatch("/tool mcp auth github")
    app.dispatch('/run "把对照表发为 issue 到 github"')
    check(app.state.run_state == "waiting_approval", "approval 拦截 → waiting_approval")
    check(app.pending_wait_block is not None, "有待答交互")
    wait_op = next((m.op for m in app.stream.messages if m.op and m.op.symbol == "⏸"), None)
    check(wait_op is not None, "存在 ⏸ OP")

    app.dispatch("y")
    check(app.pending_wait_block is None, "y 后清空交互")
    check(app.state.run_state == "waiting_prompt", "y 后等待下一轮 prompt")
    check(wait_op.symbol == "✓", "⏸ → ✓")
    mcp = [m.op for m in app.stream.messages if m.op and m.op.op_type == "tool_call"]
    check(mcp and mcp[-1].symbol == "✓", "y 后成功 tool_call")
    pd = [m.op for m in app.stream.messages if m.op and m.op.op_type == "approval.resolved"]
    check(pd and "allow_once" in pd[-1].summary, "y 后记录 approval.resolved approved")
    resp = [m.op for m in app.stream.messages if m.op and m.op.op_type == "run_end"]
    check(resp and resp[-1].symbol == "✓", "y 后有 run_end")


def test_interaction_no():
    print("\n[TEST] approval.required 回答 n")
    app = fresh_project("_uin")
    app.state.plan_control = "none"
    app.dispatch('/run "create github issue"')
    app.dispatch("n")
    pd = [m.op for m in app.stream.messages if m.op and m.op.op_type == "approval.resolved"]
    check(pd and pd[-1].symbol == "✗", "n 后 approval.resolved 失败")
    resp = [m.op for m in app.stream.messages if m.op and m.op.op_type == "run_end"]
    check(resp and resp[-1].symbol == "✗", "n 后有失败 run_end")
    re = [m.op for m in app.stream.messages if m.op and m.op.op_type == "run_end"]
    check(re and re[-1].symbol == "✗", "n 后 run_end 失败")
    check(app.state.run_state == "waiting_prompt", "n 后 run_state 稳定等待下一轮")


def test_interaction_always():
    print("\n[TEST] approval.required 回答 a + 后续不拦截")
    app = fresh_project("_uia")
    app.state.plan_control = "none"
    app.dispatch('/run "publish issue"')
    app.dispatch("a")
    check(f"{app.state.current_session}:mcp.github.create_issue" in app.state.auto_approved,
          "a 记录当前 session 自动放行")
    pd = [m.op for m in app.stream.messages if m.op and m.op.op_type == "approval.resolved"]
    pd[-1].expanded = True
    check(pd and "session" in strip_ansi(__import__("devkit.ui.waterfall", fromlist=["render_op"]).render_op(pd[-1])), "a 后 scope=session")
    app.dispatch('/run "create another issue"')
    check(app.state.run_state != "waiting_approval", "同工具不再拦截")

    app.state.new_session()
    app.dispatch('/run "create issue in new session"')
    check(app.state.run_state == "waiting_approval", "新 session 仍需重新 approval")


def test_interaction_invalid_and_skip():
    print("\n[TEST] approval.required 无效输入 + /skip")
    app = fresh_project("_uis")
    app.state.plan_control = "none"
    app.dispatch('/run "github issue"')
    app.dispatch("zzz")
    check(app.pending_wait_block is not None, "无效输入仍等待")
    check("invalid input" in all_text(app), "无效输入报错")
    app.dispatch("/skip")
    check(app.pending_wait_block is None, "/skip 清空交互")
    check(any(m.op and m.op.op_type == "approval.resolved" and m.op.symbol == "⚠"
              for m in app.stream.messages), "/skip 生成 warning approval.resolved")


def test_interaction_payload():
    print("\n[TEST] approval.required d 查看 payload")
    app = fresh_project("_uid")
    app.state.plan_control = "none"
    app.dispatch('/run "github issue"')
    app.dispatch("d")
    check(app.pending_wait_block is not None, "d 后仍等待")
    check("Full payload" in all_text(app) or "完整" in all_text(app) or "payload" in all_text(app).lower(), "d 显示 payload")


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
    print("\n[TEST] NORMAL editable plan 快捷键")
    app = fresh_project("_plan_keys")
    app.dispatch('/run --plan editable "test"')
    app.dispatch("/approve requirement")
    app.dispatch("/approve design")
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
    check("plan.step_edit" in txt and "plan.step_updated" in txt, "Enter 打开编辑面板并保存 mock 更新")

    n0 = len(plan.steps)
    app._normal_loop(FakeReadchar("a"))
    check(len(plan.steps) == n0 + 1, "a 插入一步")
    check("plan.step_inserted" in all_text(app), "a 输出插入反馈")

    app._normal_loop(FakeReadchar("d"))
    app._normal_loop(FakeReadchar("d"))
    check(len(plan.steps) == n0, "dd 删除一步")
    check(app.plan_clipboard_step is not None, "dd 复制到 plan clipboard")
    check("plan.step_deleted" in all_text(app), "dd 输出删除反馈")

    app._normal_loop(FakeReadchar("p"))
    check(len(plan.steps) == n0 + 1, "p 粘贴恢复一步")
    check("plan.step_pasted" in all_text(app), "p 输出粘贴反馈")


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

    app._normal_loop(FakeReadchar("E"))
    check(app.stream.messages[app.cursor_msg_idx].op is err, "E 跳到错误 OP")
    check(err.expanded, "E 自动展开错误 OP")
    app._normal_loop(FakeReadchar("W"))
    check(app.stream.messages[app.cursor_msg_idx].op is warn, "W 跳到警告 OP")
    app._normal_loop(FakeReadchar("\x05"))
    check(app.stream.messages[app.cursor_msg_idx].op is err, "Shift+E/Ctrl+E 跳上一个错误")

    before = len(app.stream.messages)
    app._normal_loop(FakeReadchar("T"))
    txt = all_text(app)
    check(len(app.stream.messages) > before and "trace.open" in txt, "T 打开当前 OP trace")
    app.handler.cmd_ex("next-error")
    check(app.stream.messages[app.cursor_msg_idx].op is err, ":next-error 复用错误跳转")

    no_trace = op_builders.build_warning_op()
    no_trace.trace_ref = ""
    app.stream.add_op(no_trace)
    app.cursor_msg_idx = len(app.stream.messages) - 1
    before = len(app.stream.messages)
    app._normal_loop(FakeReadchar("T"))
    txt = all_text(app)
    check(len(app.stream.messages) > before and "trace.open" in txt, "T 在当前 OP 无 trace 时打开最近 trace")


def test_submit_accepts_none_args():
    print("\n[TEST] submit args=None 防护")
    app = fresh_project("_submit_none")
    app.handler.cmd_submit(None)
    check(app.state.current_version == "0.1.1", "None args 默认 patch bump")
    check(app.state.review_status == "pending_review", "None args 提交进入 review")


def main():
    print("=" * 60)
    print("P1 功能测试（plan编辑 / ex命令 / approval.required / 动画）")
    print("=" * 60)

    test_plan_edit()
    test_plan_reject()
    test_plan_edit_guard()
    test_plan_file_validation_missing_target()
    test_ex_commands()
    test_interaction_yes()
    test_interaction_no()
    test_interaction_always()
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
