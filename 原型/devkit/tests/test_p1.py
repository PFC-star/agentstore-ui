"""Headless 测试：P1 功能（plan 编辑 / ex 命令 / user_interaction / 模式动画）。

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
    app.dispatch("/plan editable")
    check(app.state.plan_control == "editable", "切到 editable 档")
    app.dispatch('/run "test"')
    check(app.state.run_state == "plan_review", "editable run 进入 plan_review")
    plan = app.pending_plan
    n0 = len(plan.steps)
    check(n0 == 6, f"初始 6 步 (got {n0})")

    app.dispatch("/plan del 3")
    check(len(plan.steps) == n0 - 1, "del 删一步")
    check(plan.modified, "plan 标记为 modified")

    app.dispatch("/plan add tool github_create 创建issue")
    check(len(plan.steps) == n0, "add 加一步")
    check(plan.steps[-1].target == "github_create", "新步 target 正确")

    app.dispatch("/plan move 1 3")
    ids = [s.id for s in plan.steps]
    check(ids == list(range(1, len(ids) + 1)), "move 后 id 重排连续")

    app.dispatch("/plan reset")
    check(len(plan.steps) == n0 and not plan.modified, "reset 恢复原始提案")

    app.dispatch("/approve")
    check(app.state.run_state == "running", "approve 后 running")
    check(app.pending_plan is None, "approve 后 pending_plan 清空")


def test_plan_reject():
    print("\n[TEST] plan reject")
    app = fresh_project("_reject")
    app.dispatch("/plan editable")
    app.dispatch('/run "test"')
    app.dispatch("/reject")
    check(app.state.run_state == "idle", "reject 后 idle")
    check(app.pending_plan is None, "reject 后 pending_plan 清空")


def test_plan_edit_guard():
    print("\n[TEST] plan 编辑守卫（无审阅时报错）")
    app = fresh_project("_guard")
    app.dispatch("/plan locked")
    app.dispatch("/plan del 2")  # 没有 plan_review
    check("No editable plan" in all_text(app), "无审阅时 /plan del 报错")


# ============================================================================
# ex 命令（§3.4 / §20.5）
# ============================================================================
def test_ex_commands():
    print("\n[TEST] ex 命令 (:w :diff :q :next-error)")
    app = fresh_project("_ex")
    app.dispatch("/plan none")
    app.dispatch('/run "test"')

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
# user_interaction（§13.4）
# ============================================================================
def test_interaction_yes():
    print("\n[TEST] user_interaction 回答 y")
    app = fresh_project("_uiy")
    app.dispatch("/plan none")
    app.dispatch('/run "把对照表发为 issue 到 github"')
    check(app.state.run_state == "waiting", "approval 拦截 → waiting")
    check(app.pending_interaction is not None, "有待答交互")
    wait_op = next((m.op for m in app.stream.messages if m.op and m.op.symbol == "⏸"), None)
    check(wait_op is not None, "存在 ⏸ OP")

    app.dispatch("y")
    check(app.pending_interaction is None, "y 后清空交互")
    check(app.state.run_state == "running", "y 后 running")
    check(wait_op.symbol == "✓", "⏸ → ✓")
    mcp = [m.op for m in app.stream.messages if m.op and m.op.op_type == "mcp_call"]
    check(mcp and mcp[-1].symbol == "✓", "y 后成功 mcp_call")
    pd = [m.op for m in app.stream.messages if m.op and m.op.op_type == "permission_decision"]
    check(pd and "user_approved" in pd[-1].summary, "y 后记录 permission_decision approved")
    resp = [m.op for m in app.stream.messages if m.op and m.op.op_type == "model_output"]
    check(resp and resp[-1].symbol == "✓", "y 后有 model_output")


def test_interaction_no():
    print("\n[TEST] user_interaction 回答 n")
    app = fresh_project("_uin")
    app.dispatch("/plan none")
    app.dispatch('/run "create github issue"')
    app.dispatch("n")
    pd = [m.op for m in app.stream.messages if m.op and m.op.op_type == "permission_decision"]
    check(pd and pd[-1].symbol == "✗", "n 后 permission_decision 失败")
    resp = [m.op for m in app.stream.messages if m.op and m.op.op_type == "model_output"]
    check(resp and resp[-1].symbol == "✗", "n 后有失败 model_output")
    re = [m.op for m in app.stream.messages if m.op and m.op.op_type == "run_end"]
    check(re and re[-1].symbol == "✗", "n 后 run_end 失败")
    check(app.state.run_state == "running", "n 后 run_state 稳定回 running 等下一轮")


def test_interaction_always():
    print("\n[TEST] user_interaction 回答 a + 后续不拦截")
    app = fresh_project("_uia")
    app.dispatch("/plan none")
    app.dispatch('/run "publish issue"')
    app.dispatch("a")
    check(f"{app.state.current_session}:mcp.github.create_issue" in app.state.auto_approved,
          "a 记录当前 session 自动放行")
    pd = [m.op for m in app.stream.messages if m.op and m.op.op_type == "permission_decision"]
    pd[-1].expanded = True
    check(pd and "session" in strip_ansi(__import__("devkit.ui.waterfall", fromlist=["render_op"]).render_op(pd[-1])), "a 后 scope=session")
    app.dispatch('/run "create another issue"')
    check(app.state.run_state != "waiting", "同工具不再拦截")

    app.state.new_session()
    app.dispatch('/run "create issue in new session"')
    check(app.state.run_state == "waiting", "新 session 仍需重新 approval")


def test_interaction_invalid_and_skip():
    print("\n[TEST] user_interaction 无效输入 + /skip")
    app = fresh_project("_uis")
    app.dispatch("/plan none")
    app.dispatch('/run "github issue"')
    app.dispatch("zzz")
    check(app.pending_interaction is not None, "无效输入仍等待")
    check("invalid input" in all_text(app), "无效输入报错")
    app.dispatch("/skip")
    check(app.pending_interaction is None, "/skip 清空交互")
    check(any(m.op and m.op.op_type == "permission_decision" and m.op.symbol == "⚠"
              for m in app.stream.messages), "/skip 生成 warning permission_decision")


def test_interaction_payload():
    print("\n[TEST] user_interaction d 查看 payload")
    app = fresh_project("_uid")
    app.dispatch("/plan none")
    app.dispatch('/run "github issue"')
    app.dispatch("d")
    check(app.pending_interaction is not None, "d 后仍等待")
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
def test_banner_does_not_auto_open_cwd_agent():
    print("\n[TEST] banner 不自动识别 cwd agent.yaml")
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
        check(app.state.current_project is None, "show_banner 不设置 current_project")
        check(app.state.project_path is None, "show_banner 不设置 project_path")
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


def test_error_warning_trace_navigation():
    print("\n[TEST] NORMAL 错误/警告/trace 导航")
    app = fresh_project("_nav")
    app.stream.add_op(op_builders.build_session_start())
    err = op_builders.build_mcp_call(failed=True)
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
    print("P1 功能测试（plan编辑 / ex命令 / user_interaction / 动画）")
    print("=" * 60)

    test_plan_edit()
    test_plan_reject()
    test_plan_edit_guard()
    test_ex_commands()
    test_interaction_yes()
    test_interaction_no()
    test_interaction_always()
    test_interaction_invalid_and_skip()
    test_interaction_payload()
    test_mode_animation()
    test_banner_does_not_auto_open_cwd_agent()
    test_normal_jk_direction()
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
