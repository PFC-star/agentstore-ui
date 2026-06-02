"""Headless 测试：P2 功能（warning OP / 错误诊断 / resume 增强 / Ctrl+C 中断）。

运行：./venv/bin/python -m devkit.tests.test_p2
"""

import sys
import os
import tempfile
import shutil

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import devkit.state as state_mod
state_mod.STATE_FILE = __import__("pathlib").Path(tempfile.gettempdir()) / "devkit_p2_test_state.json"

from devkit.app import DevKitApp
from devkit.style import strip_ansi
from devkit import op_builders
from devkit.ui.waterfall import render_op

_fails = []


def check(cond, msg):
    if cond:
        print(f"  ✓ {msg}")
    else:
        print(f"  ✗ FAIL: {msg}")
        _fails.append(msg)


def fresh(suffix=""):
    if state_mod.STATE_FILE.exists():
        state_mod.STATE_FILE.unlink()
    app = DevKitApp()
    app.dispatch("/login alice@test.com")
    proj = os.path.join(tempfile.gettempdir(), f"p2_proj{suffix}")
    if os.path.exists(proj):
        shutil.rmtree(proj)
    app.dispatch(f"/new p {proj} full")
    return app


def all_text(app):
    return strip_ansi("\n".join(m.text for m in app.stream.messages if m.text))


# ============================================================================
# warning OP（§13.1）
# ============================================================================
def test_warning_op():
    print("\n[TEST] warning OP 格式（⚠ 部分成功）")
    op = op_builders.build_warning_op()
    collapsed = strip_ansi(render_op(op))
    check("⚠" in collapsed, "折叠态有 ⚠ 符号")
    check("partial success" in collapsed, "折叠态有 summary")
    check("timed out" in collapsed, "折叠态显示 inline_hint")

    op.expanded = True
    expanded = strip_ansi(render_op(op))
    check("├─ status" in expanded, "展开有 status section")
    check("├─ results (2/3)" in expanded, "展开有 results 部分成功")
    check("├─ warnings (1)" in expanded, "展开有 warnings section")
    check("recovered" in expanded, "展开显示恢复信息")


# ============================================================================
# 错误 OP 完整诊断（§13.5）
# ============================================================================
def test_error_diagnosis():
    print("\n[TEST] 错误 OP 完整诊断（diagnosis + auth_event + suggested_fix）")
    op = op_builders.build_mcp_call(failed=True)
    op.expanded = True
    exp = strip_ansi(render_op(op))
    check("├─ diagnosis" in exp, "有 diagnosis section")
    check("error_code" in exp and "CONNECTION_REQUIRED" in exp, "有 error_code")
    check("root_cause" in exp, "有 root_cause")
    check("impact" in exp, "有 impact")
    check("context" in exp, "有 context")
    check("├─ auth_event" in exp, "有 auth_event section")
    check("├─ suggested_fix" in exp, "有 suggested_fix section")
    check("immediate" in exp and "/mcp auth" in exp, "有立即修复")
    check("alternative" in exp, "有备用方案")
    check("docs" in exp and "http" in exp, "有文档链接")


# ============================================================================
# resume 增强（§18.2）
# ============================================================================
def test_resume_enhanced():
    print("\n[TEST] resume 增强（上下文预览 + --workspace）")
    app = fresh("_resume")
    app.dispatch("/plan none")
    app.dispatch('/run "test1"')
    sess2 = app.state.new_session()
    app.state.sessions[sess2]["last_prompt"] = "长prompt测试"
    app.state.sessions[sess2]["status"] = "failed"
    app.state.save()

    # /resume --list 上下文预览
    app.dispatch("/resume --list")
    txt = all_text(app)
    check("sess_001" in txt and "sess_002" in txt, "--list 列出所有 session")
    check("succeeded" in txt or "failed" in txt, "--list 显示状态")
    check("ctx" in txt and "%" in txt, "--list 显示 ctx%")
    check("$" in txt, "--list 显示 cost")
    check("ws:" in txt, "--list 显示 workspace")
    check("last run failed" in txt, "--list 显示失败提示")

    # /resume <id>
    app.dispatch("/resume sess_001")
    check(app.state.current_session == "sess_001", "resume 恢复 session")
    check(app.state.current_workspace == "ws_001", "resume 恢复原 workspace")

    # /resume <id> --workspace <ws>
    app.dispatch("/resume sess_002 --workspace ws_custom")
    check(app.state.current_session == "sess_002", "resume 切换 session")
    check(app.state.current_workspace == "ws_custom", "--workspace 指定 workspace")


# ============================================================================
# Ctrl+C 中断流程（§19.4）
# ============================================================================
def test_ctrl_c_interrupt():
    print("\n[TEST] Ctrl+C 中断流程（Keep/Revert/Continue）")
    app = fresh("_int")
    app.dispatch("/plan none")
    app.dispatch('/run "test"')
    check(app.state.run_state == "running", "run 进行中")

    # Ctrl+C（模拟）
    app._handle_run_interrupt()
    check(app.state.run_state == "interrupt_choice", "Ctrl+C 进入选择")
    txt = all_text(app)
    check("interrupted" in txt, "显示中断提示")
    check("Keep" in txt and "Revert" in txt and "Continue" in txt, "显示 K/R/C 选项")

    # K (Keep)
    app.dispatch("K")
    check(app.state.run_state == "idle", "K 后 idle")

    # run + R (Revert)
    app.dispatch('/run "test2"')
    app._handle_run_interrupt()
    app.dispatch("R")
    check(app.state.run_state == "idle", "R 后 idle")
    check("Revert" in all_text(app), "R 显示撤销确认")

    # run + C (Continue)
    app.dispatch('/run "test3"')
    app._handle_run_interrupt()
    app.dispatch("C")
    check(app.state.run_state == "running", "C 后继续 running")

    # 无效选项
    app._handle_run_interrupt()
    app.dispatch("X")
    check(app.state.run_state == "interrupt_choice", "无效输入仍等待")
    check("无效" in all_text(app) or "invalid" in all_text(app).lower(), "无效选项报错")


def main():
    print("=" * 60)
    print("P2 功能测试（warning OP / 错误诊断 / resume / Ctrl+C）")
    print("=" * 60)

    test_warning_op()
    test_error_diagnosis()
    test_resume_enhanced()
    test_ctrl_c_interrupt()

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
