"""Headless 测试：§23 开发者旅程关键路径。

运行：./venv/bin/python -m devkit.tests.test_developer_journey
"""

import os
import shutil
import sys
import tempfile

os.environ.setdefault("EDITOR", "true")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import devkit.state as state_mod
state_mod.STATE_FILE = __import__("pathlib").Path(tempfile.gettempdir()) / "devkit_journey_test_state.json"

from devkit.app import DevKitApp
from devkit.style import strip_ansi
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


def fresh_project():
    if state_mod.STATE_FILE.exists():
        state_mod.STATE_FILE.unlink()
    root = os.path.join(tempfile.gettempdir(), "market-research-agent")
    if os.path.exists(root):
        shutil.rmtree(root)
    app = DevKitApp()
    app.dispatch("/login alice@example.com")
    app.dispatch(f"/new market-research-agent {root} full")
    return app, root


def test_j1_create_resources_prompt_doctor():
    print("\n[TEST] J1 创建项目、资源骨架、Prompt 预览、自检")
    app, root = fresh_project()
    check(app.state.current_project == "market-research-agent", "项目名固定为 market-research-agent")
    check(app.state.workspace_mode == "versioned", "默认 workspace mode=versioned")
    for rel in ("metadata.yaml", "trismind/project.yaml", "trismind/policy.yaml", "trismind/config.toml"):
        check(os.path.exists(os.path.join(root, rel)), f"生成 {rel}")

    for cmd in (
        "/skill new research_planner",
        "/skill new table_composer",
        "/tool new web_search --kind http",
        "/tool new url_fetcher --kind http",
        "/prompt init system",
    ):
        app.dispatch(cmd)
    check(os.path.exists(os.path.join(root, "skills", "research_planner", "SKILL.md")),
          "research_planner skill 目录骨架")
    check(os.path.exists(os.path.join(root, "skills", "research_planner", "scripts")),
          "research_planner skill 包含 scripts/templates/reference")
    check(os.path.exists(os.path.join(root, "tools", "web_search", "tool.yaml")),
          "web_search tool 目录骨架")
    check(os.path.exists(os.path.join(root, "tools", "web_search", "src")),
          "web_search tool 包含 src 目录")
    check(os.path.exists(os.path.join(root, "prompts", "system.md")), "system prompt 文件")
    app.dispatch("/prompt new user")
    check("Only L5 Agent system prompt" in all_text(app), "非 L5 prompt 创建被拒绝")

    app.dispatch("/prompt list")
    app.dispatch("/prompt render-preview system")
    txt = all_text(app)
    check("Prompt" in txt and "L1" in txt and "L7" in txt, "prompt list 展示 L1-L7")
    check("prompt.rendered" in txt and "redaction" in txt, "render-preview 展示变量与脱敏")
    app.dispatch("/doctor")
    app.dispatch("/policy show")
    app.dispatch("/policy validate")
    app.dispatch("/sync")
    txt = all_text(app)
    check("doctor.run" in txt and "effective_policy" in txt and "registry_refs" in txt, "doctor 覆盖治理与引用")
    check("Policy" in txt and "policy.validate" in txt, "policy show/validate 覆盖治理入口")
    check(os.path.exists(os.path.join(root, "trismind", "generated", "agent.yaml")), "/sync 生成 generated agent.yaml")


def test_j2_editable_plan_and_partial_run():
    print("\n[TEST] J2 editable 三阶段、计划命令、单步/续跑")
    app, _ = fresh_project()
    app.dispatch('/run --plan editable "做一份 AI 编程助手竞品分析"')
    check(app.state.run_state == "plan_review" and app.state.plan_phase == "requirement",
          "editable run 进入 requirement_phase")
    app.dispatch("行业=AI编程助手 竞品=Cursor,Copilot,Claude Code 输出=Markdown表格 维度=定位,功能,定价,亮点,官网链接")
    check(app.state.plan_phase == "design", "普通文本补充需求后进入 design_phase")
    app.dispatch("/approve design")
    check(app.state.plan_phase == "task", "/approve design 进入 task_phase")
    txt = all_text(app)
    check("Execution plan" in txt or "plan_control = editable" in txt, "显示可编辑执行计划")
    plan = app.pending_plan
    app.state.edit_mode = "NORMAL"
    app.cursor_msg_idx = len(app.stream.messages) - 1
    app._handle_plan_normal_key("j")
    check(plan.selected_step == 2, "NORMAL j 可自动聚焦 editable plan 并下移")
    app._handle_plan_normal_key("\r")
    txt = all_text(app)
    check("plan.step_updated" in txt and "Edit step" in txt, "NORMAL Enter 可编辑当前 plan step")
    app.stream.add_op(__import__("devkit.op_builders", fromlist=["build_prompt_rendered"]).build_prompt_rendered())
    op_idx = len(app.stream.messages) - 1
    app.cursor_msg_idx = op_idx
    handled = app._handle_plan_normal_key("\r")
    check(not handled and app.cursor_msg_idx == op_idx, "光标在 OP 上时 plan 快捷键不拦截瀑布流展开")

    app.dispatch("/run plan-add 'tdc citation_check min_sources=3'")
    check(any(s.type == "tdc" and "citation_check" in s.target for s in app.pending_plan.steps),
          "带引号 plan-add 能添加 tdc citation_check")
    app.dispatch("/run plan-move 7 2")
    app.dispatch("/run plan-del 2")
    txt = all_text(app)
    check("plan.step_moved" in txt and "plan.step_deleted" in txt, "plan-move/plan-del 输出旅程文案")

    app.dispatch("/run step 1")
    check(app.state.run_state == "plan_paused", "/run step 后进入 plan_paused")
    txt = all_text(app)
    check("plan.single_step" in txt and "knowledge_retrieval" in txt, "step 1 输出检索 OP")
    app.dispatch("/run from 2")
    check(app.state.run_state == "waiting_prompt", "/run from 后完整续跑并等待下一轮")
    txt = all_text(app)
    check("plan.partial_run" in txt and "workspace_snapshot" in txt and "run_end" in txt,
          "from 输出 partial_run、workspace_snapshot 和 run_end")


def test_session_exit_scope():
    print("\n[TEST] Run/session 内 exit 只退出当前 session")
    app, _ = fresh_project()
    app.dispatch("/run")
    check(app.state.run_state == "waiting_prompt", "/run 无 prompt 进入 session 等待态")
    app.dispatch("exit")
    check(app.state.current_project == "market-research-agent", "plain exit 不关闭项目")
    check(app.state.run_state == "idle" and app.state.current_session is None, "plain exit 只退出当前 session")


def test_j3_mcp_approval_auth():
    print("\n[TEST] J3 MCP 添加、approval、auth、重试")
    app, _ = fresh_project()
    app.dispatch("/tool mcp add")
    txt = all_text(app)
    check("mcp.discover" in txt and "mcp.installed" in txt and "remote HTTP" in txt and "local stdio" in txt,
          "/tool mcp add 展示 HTTP/stdio 来源")
    app.dispatch("/tool mcp reload github")
    check("mcp.reloaded" in all_text(app), "/tool mcp reload 可用")

    app.dispatch('/run --plan none "生成竞品对照表"')
    app.dispatch("需要发布到 GitHub issue")
    check(app.state.run_state == "waiting_approval", "发布触发 approval.required")
    txt = all_text(app)
    check("mcp.github.create_issue" in txt and "ticket.create" in txt and "user_confirm" in txt,
          "approval 展示 MCP/user_confirm 关键信息")
    app.dispatch("d")
    check("approval.payload" in all_text(app), "d 查看 payload")
    app.dispatch("y")
    txt = all_text(app)
    check("CONNECTION_REQUIRED" in txt and "/tool mcp auth github" in txt, "未鉴权时给 auth 修复路径")
    check(app.state.run_state == "waiting_prompt", "未鉴权失败后等待下一轮")

    app.dispatch("/tool mcp auth github")
    app.dispatch("需要发布到 GitHub issue")
    app.dispatch("y")
    txt = all_text(app)
    check("approval.resolved" in txt and "tool.mcp.github.create_issue" in txt, "鉴权后批准并调用 MCP")


def test_j4_workspace_states():
    print("\n[TEST] J4 workspace local/unavailable/archive/delete")
    app, _ = fresh_project()
    app.dispatch("/workspace init direct")
    tmp_ws = app.state.current_workspace
    app.dispatch("/workspace switch ws_001")
    app.dispatch("/workspace list")
    txt = all_text(app)
    check("ws_001" in txt and "local" in txt, "list 显示本地 workspace")
    check("ws_old_manual" in txt and "unavailable" in txt, "list 显示 unavailable workspace")
    app.dispatch("/run --workspace ws_old_manual")
    txt = all_text(app)
    check("workspace" in txt and "unavailable" in txt, "/run 选择 unavailable workspace 后拒绝")
    app.dispatch("/workspace archive ws_old_manual")
    check(app.state.workspaces["ws_old_manual"]["archived"] is True, "workspace archive 标记 archived")
    app.dispatch(f"/workspace delete {tmp_ws}")
    check(tmp_ws not in app.state.workspaces, "DevKit 删除 workspace 后从 registry 移除")


def test_j5_review_diff_resubmit():
    print("\n[TEST] J5 submit/review/fix/diff/resubmit")
    app, _ = fresh_project()
    app.dispatch("/tool new web_search --kind http")
    app.dispatch("/sync")
    agent_path = os.path.join(app.state.project_path, "trismind", "generated", "agent.yaml")
    with open(agent_path, "a", encoding="utf-8") as f:
        f.write("\n# enabled for submit preflight demo\n")
        f.write("web_search\n")
    app.dispatch("/submit --bump patch")
    txt = all_text(app)
    check("submit.preflight failed" in txt and "network.allowed_hosts is empty" in txt,
          "submit 预检能阻止缺少 allowed_hosts 的启用工具")
    tool_path = os.path.join(app.state.project_path, "tools", "web_search", "tool.yaml")
    with open(tool_path, encoding="utf-8") as f:
        tool_text = f.read()
    tool_text = tool_text.replace("allowed_hosts: []", "allowed_hosts:\n    - api.bing.microsoft.com")
    tool_text = tool_text.replace("methods: [GET]\n", "methods: [GET]\n  rate_limit:\n    requests_per_minute: 30\n")
    with open(tool_path, "w", encoding="utf-8") as f:
        f.write(tool_text)
    app.dispatch("/submit --bump patch")
    app.dispatch("/review --watch")
    app.dispatch("/review")
    txt = all_text(app)
    check("CHANGES_REQUESTED" in txt or "changes requested" in txt.lower(), "review watch 展示变更请求")
    check("tools/web_search/tool.yaml" in txt and "skills/table_composer" in txt, "review 反馈有文件定位")
    app.dispatch("/edit tools/web_search/tool.yaml")
    app.dispatch("/edit skills/table_composer/SKILL.md")
    app.dispatch("/edit trismind/project.yaml")
    app.dispatch("/test --failed")
    app.dispatch("/diff --since=submit")
    app.dispatch("/submit --bump patch")
    txt = all_text(app)
    check("test.run" in txt and "diff.summary" in txt, "修复后 test 和 diff 可用")
    check(app.state.current_version == "0.1.2", "二次提交 bump 到 0.1.2")


def main():
    print("=" * 60)
    print("§23 开发者旅程测试")
    print("=" * 60)
    test_j1_create_resources_prompt_doctor()
    test_j2_editable_plan_and_partial_run()
    test_session_exit_scope()
    test_j3_mcp_approval_auth()
    test_j4_workspace_states()
    test_j5_review_diff_resubmit()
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
