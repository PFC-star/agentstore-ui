"""Headless 测试：P2 功能（warning OP / 错误诊断 / run setup / Ctrl+C 中断）。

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
    app.state.sessions = {}
    app.state.workspaces = {}
    app.state.save()
    return app


def all_text(app):
    return strip_ansi("\n".join(m.text for m in app.stream.messages if m.text))


def node_paths(op):
    paths = {}

    def walk(nodes, prefix=""):
        for node in nodes:
            path = f"{prefix}.{node.key}" if prefix else node.key
            paths.setdefault(path, []).append(node.value)
            paths.setdefault(node.key, []).append(node.value)
            walk(node.children, path)

    walk(op.sections)
    return paths


def has_path(op, path):
    return path in node_paths(op)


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
    op = op_builders.build_mcp_tool_call(failed=True)
    op.expanded = True
    exp = strip_ansi(render_op(op))
    check("├─ diagnosis" in exp, "有 diagnosis section")
    check("error_code" in exp and "CONNECTION_REQUIRED" in exp, "有 error_code")
    check("root_cause" in exp, "有 root_cause")
    check("impact" in exp, "有 impact")
    check("context" in exp, "有 context")
    check("├─ auth_event" in exp, "有 auth_event section")
    check("├─ suggested_fix" in exp, "有 suggested_fix section")
    check("immediate" in exp and "/tool mcp auth" in exp, "有立即修复")
    check("alternative" in exp, "有备用方案")
    check("docs" in exp and "http" in exp, "有文档链接")


# ============================================================================
# TDC / effective run config / turn.completed budget（P2-05）
# ============================================================================
def test_tdc_decision_four_dimensions():
    print("\n[TEST] TDC 四维约束")
    op = op_builders.build_tdc_decision()
    op.expanded = True
    exp = strip_ansi(render_op(op))
    check("├─ DoD" in exp, "包含 DoD 维度")
    check("├─ role_constraints" in exp, "包含角色约束维度")
    check("├─ fact_consistency" in exp, "包含事实一致性维度")
    check("├─ semantic_redlines" in exp, "包含红线语义约束维度")
    check("triggered_rules" in exp and "developer_reason" in exp, "包含触发规则和开发者可读原因")
    for path in ("tdc.dod", "tdc.role_constraints", "tdc.fact_consistency", "tdc.semantic_redlines"):
        check(has_path(op, path), f"结构化 TDC 字段 {path}")
    for path in ("audit.actor", "audit.action", "audit.resource", "audit.result"):
        check(has_path(op, path), f"TDC OP 包含审计字段 {path}")


def test_approval_and_snapshot_audit_structure():
    print("\n[TEST] approval / snapshot 结构化审计")
    required = op_builders.build_approval_required()
    resolved = op_builders.build_approval_resolved(choice="y", scope="once")
    snapshot = op_builders.build_workspace_snapshot(workspace="ws_008", version="snap_005")
    for op, label in ((required, "approval.required"), (resolved, "approval.resolved"), (snapshot, "workspace_snapshot")):
        for path in ("audit.actor", "audit.action", "audit.resource", "audit.result"):
            check(has_path(op, path), f"{label} 包含审计字段 {path}")
    check(has_path(snapshot, "workspace.snapshot_id"), "workspace_snapshot 包含 workspace.snapshot_id")


def test_run_start_effective_config():
    print("\n[TEST] run.start effective_run_config 可观测")
    app = fresh("_effective")
    app.state.plan_control = "none"
    app.dispatch('/run "inspect effective config"')
    txt = all_text(app)
    check("effective_run_config.yaml" in txt, "run.start 输出 effective_run_config 路径")
    check("plan_control" in txt and "capability_tier" in txt, "展示计划档位和能力档位")
    check("effective_policy" in txt and "tool_allowlist" in txt, "展示 policy 与工具 allowlist")
    check("budget" in txt and "tdc" in txt, "展示预算和 TDC")
    for field in ("budget.max_turns", "budget.max_tool_calls", "budget.max_cost",
                  "tdc.dod", "tdc.role_constraints", "tdc.fact_consistency", "tdc.semantic_redlines",
                  "audit.actor", "audit.action", "audit.resource", "audit.result"):
        check(field in txt, f"run.start 输出结构化字段 {field}")


def test_turn_completed_budget_and_termination_reason():
    print("\n[TEST] turn.completed budget 和 termination_reason")
    op = op_builders.build_turn_completed()
    op.expanded = True
    exp = strip_ansi(render_op(op))
    check("turn.completed" in exp, "输出 turn.completed")
    check("├─ budget" in exp, "turn.completed 包含 budget")
    check("token" in exp and "cost" in exp and "tool_calls" in exp, "budget 包含 token/cost/tool_calls")
    check("termination_reason" in exp and "completed" in exp, "turn.completed 包含 termination_reason")
    for path in ("budget.max_turns", "budget.max_tool_calls", "budget.max_cost",
                 "workspace.snapshot_id",
                 "audit.actor", "audit.action", "audit.resource", "audit.result"):
        check(has_path(op, path), f"turn.completed 包含结构化字段 {path}")


def test_executing_text_does_not_start_nested_turn():
    print("\n[TEST] executing 状态纯文本不启动嵌套 turn")
    app = fresh("_executing_text")
    app.state.run_state = "executing"
    before = app.state.run_turn
    app.dispatch("follow up while executing")
    txt = all_text(app)
    check(app.state.run_turn == before, "executing 中纯文本不增加 run_turn")
    check("Run in progress" in txt and "turn.completed" in txt, "提示等待 turn.completed")


# ============================================================================
# Run setup session/workspace resume semantics
# ============================================================================
def test_run_session_setup_replaces_resume():
    print("\n[TEST] run setup 接管 session 选择，不提供独立 /resume")
    app = fresh("_resume")
    app.dispatch('/run --plan none "test1"')
    sess2 = app.state.new_session()
    app.state.sessions[sess2]["last_prompt"] = "长prompt测试"
    app.state.sessions[sess2]["status"] = "failed"
    app.state.workspaces["ws_custom"] = {
        "project": app.state.current_project,
        "mode": "versioned",
        "state": "local",
        "path": "workspace/ws_custom",
        "last_used": "2026-07-06 10:00",
        "archived": False,
    }
    app.state.save()

    app.state.run_state = "idle"
    app.state.current_scope = "project"
    app.state.current_page = "Project"
    app.state.save()

    # 独立 /resume 不属于当前命令体系。
    before = len(app.stream.messages)
    app.dispatch("/resume --list")
    delta = strip_ansi("\n".join(m.text or "" for m in app.stream.messages[before:]))
    check("/resume: project scope" in delta or "not available in project scope" in delta,
          "/resume is not available as an independent command")

    # 当前设计通过项目层 /run --session/--workspace 恢复或切换。
    app.dispatch("/run --session sess_001 --workspace ws_001")
    txt = all_text(app)
    check(app.state.current_session == "sess_001", "/run --session restores session")
    check(app.state.current_workspace == "ws_001", "/run --session restores original workspace")
    check("run.setup" in txt and "Session picker" in txt and "Mode picker" in txt,
          "/run without prompt shows setup pickers")

    app.state.run_state = "idle"
    app.state.current_scope = "project"
    app.state.current_page = "Project"
    app.state.save()
    app.dispatch("/run --session sess_002 --workspace ws_custom")
    check(app.state.current_session == "sess_002", "/run --session switches session")
    check(app.state.current_workspace == "ws_custom", "/run --workspace switches workspace")


# ============================================================================
# Ctrl+C 中断流程（§19.4）
# ============================================================================
def test_ctrl_c_interrupt():
    print("\n[TEST] Ctrl+C 中断流程（Keep/Revert/Diff/Continue/Exit）")
    app = fresh("_int")
    app.dispatch('/run --plan none "test"')
    app.state.run_state = "executing"
    check(app.state.run_state == "executing", "run 进行中")

    # Ctrl+C（模拟）
    app._handle_run_interrupt()
    check(app.state.run_state == "interrupt_choice", "Ctrl+C 进入选择")
    txt = all_text(app)
    check("interrupted" in txt, "显示中断提示")
    check("partial writes detected" in txt and "Trace saved" in txt, "显示 partial writes 和 trace")
    check("Keep" in txt and "Revert" in txt and "Show diff" in txt and "Continue from event_07" in txt and "Exit run" in txt,
          "显示 K/R/D/C/E 选项")

    # D (Show diff) stays in interrupt choice.
    app.dispatch("D")
    txt = all_text(app)
    check(app.state.run_state == "interrupt_choice", "D 后仍停留在中断选择")
    check("run.diff" in txt and "partial" in txt and "reports/ai-coding-assistants.md" in txt,
          "D 显示 partial diff")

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
    check(app.state.run_state == "executing", "C 后继续 executing")
    check("resume.from_event" in all_text(app) and "event_07" in all_text(app),
          "C 输出 resume.from_event")

    # 无效选项
    app._handle_run_interrupt()
    app.dispatch("X")
    check(app.state.run_state == "interrupt_choice", "无效输入仍等待")
    check("无效" in all_text(app) or "invalid" in all_text(app).lower(), "无效选项报错")


def main():
    print("=" * 60)
    print("P2 功能测试（warning OP / 错误诊断 / run setup / Ctrl+C）")
    print("=" * 60)

    test_warning_op()
    test_error_diagnosis()
    test_tdc_decision_four_dimensions()
    test_approval_and_snapshot_audit_structure()
    test_run_start_effective_config()
    test_turn_completed_budget_and_termination_reason()
    test_executing_text_does_not_start_nested_turn()
    test_run_session_setup_replaces_resume()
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
