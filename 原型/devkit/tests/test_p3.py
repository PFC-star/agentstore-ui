"""Headless 测试：P3 功能（/delete /export /config /theme /page /alias）。

运行：./venv/bin/python -m devkit.tests.test_p3
"""

import sys
import os
import tempfile
import shutil
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import devkit.state as state_mod
state_mod.STATE_FILE = __import__("pathlib").Path(tempfile.gettempdir()) / "devkit_p3_test_state.json"

from devkit.app import DevKitApp
from devkit.style import strip_ansi
from devkit.commands.handlers import Handler
from devkit.ui.completion import ALL_COMMANDS, PARAM_SPECS, CommandRegistry
from devkit.input import line_editor as le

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
    proj = os.path.join(tempfile.gettempdir(), f"p3_proj{suffix}")
    if os.path.exists(proj):
        shutil.rmtree(proj)
    app.dispatch(f"/new p {proj} full")
    return app


def all_text(app):
    return strip_ansi("\n".join(m.text for m in app.stream.messages if m.text))


# ============================================================================
# /delete 命令
# ============================================================================
def test_delete():
    print("\n[TEST] /delete session/project")
    app = fresh("_del")

    # 创建多个 session
    sess2 = app.state.new_session()
    check(len(app.state.sessions) == 2, "创建了 2 个 session")

    # 删除 session
    app.dispatch(f"/delete session {sess2}")
    check(sess2 not in app.state.sessions, "session 已删除")
    check(len(app.state.sessions) == 1, "剩余 1 个 session")

    # 删除 project：项目内默认目标当前项目，先进入二次确认
    proj_name = app.state.current_project
    proj_path = app.state.project_path
    app.dispatch("/delete")
    check("delete.confirm" in all_text(app) and proj_name in all_text(app), "/delete 项目内进入二次确认")
    check(app.state.current_project == proj_name, "确认前仍停留在当前项目")
    app.dispatch(f"/delete confirm {proj_name}")
    check(app.state.get_project(proj_name) is None, "project 已删除")
    check(app.state.current_project is None, "删除当前项目后退出项目层")
    check(os.path.exists(proj_path), "原型删除不实际移除本地文件")

    # 项目外 /delete 像 /open 一样列出可删除项目
    app.state.add_project("delete-candidate", os.path.join(tempfile.gettempdir(), "delete_candidate"), "minimal")
    app.state.save()
    app.dispatch("/delete")
    txt = all_text(app)
    check("Projects available for delete" in txt and "delete-candidate" in txt,
          "/delete 项目外显示项目选择列表")


def test_env_commands():
    print("\n[TEST] /env list/get/remove")
    app = fresh("_env")
    app.dispatch("/env list")
    check("Environment Variables" in all_text(app) and "(none)" in all_text(app), "/env list 空状态可用")
    app.dispatch("/env set BING_API_KEY=abcdef123456")
    app.dispatch("/env list")
    txt = all_text(app)
    check("BING_API_KEY" in txt and "masked" in txt, "/env list 显示脱敏变量")
    app.dispatch("/env get BING_API_KEY")
    check("BING_API_KEY" in all_text(app), "/env get 可用")
    app.dispatch("/env remove BING_API_KEY")
    check("BING_API_KEY" not in app.state.env_vars, "/env remove 删除变量")


def test_open_cloud_mock():
    print("\n[TEST] /open cloud/missing mock")
    if state_mod.STATE_FILE.exists():
        state_mod.STATE_FILE.unlink()
    app = DevKitApp()
    app.dispatch("/open")
    txt = all_text(app)
    check("market-research-agent-demo" in txt, "/open 无项目显示 preset demo")
    check("cloud-demo-agent" in txt and "missing-local-agent" in txt, "/open 无项目显示 cloud/missing")
    target = os.path.join(tempfile.gettempdir(), "p3_cloud_download")
    if os.path.exists(target):
        shutil.rmtree(target)
    app.dispatch(f"/open cloud-demo-agent --download {target}")
    check(app.state.current_project == "cloud-demo-agent", "cloud project 下载后打开")


def test_open_market_research_demo_preset():
    print("\n[TEST] /open market-research-agent-demo preset")
    if state_mod.STATE_FILE.exists():
        state_mod.STATE_FILE.unlink()
    app = DevKitApp()
    app.dispatch("/open market-research-agent-demo")
    root = app.state.project_path
    check(app.state.current_project == "market-research-agent-demo", "preset demo 可直接打开")
    if os.path.exists(os.path.join(os.path.expanduser("~/agents"), "market-research-agent-demo")):
        check(root == os.path.join(os.path.expanduser("~/agents"), "market-research-agent-demo"),
              "preset demo 优先打开 ~/agents 正常目录")
    check(root and os.path.exists(os.path.join(root, "agent.yaml")), "preset demo 包含 agent.yaml")
    check(os.path.exists(os.path.join(root, "skills", "research_planner", "research_planner.skill.yaml")),
          "preset demo 包含 research_planner skill")
    check(os.path.exists(os.path.join(root, "tools", "report_quality_checker", "report_quality_checker.py")),
          "preset demo 包含 custom tool 源码")
    check(os.path.exists(os.path.join(root, "docs", "config-field-reference.md")),
          "preset demo 包含字段说明文档")
    with open(os.path.join(root, "agent.yaml"), encoding="utf-8") as f:
        agent = f.read()
    check("demo_scenarios:" in agent and "field_reference:" in agent and "submission:" in agent,
          "preset agent.yaml 包含演示场景、字段说明引用和提交配置")
    txt = all_text(app)
    check("Demo docs: docs/config-field-reference.md" in txt, "open 后提示字段说明文档")


def test_resource_scaffolds_and_tool_remove():
    print("\n[TEST] /skill new /tool new scaffold + /tool remove")
    app = fresh("_resource")
    root = app.state.project_path
    app.dispatch("/skill new research_planner")
    for rel in [
        "skills/research_planner/research_planner.skill.yaml",
        "skills/research_planner/research_planner.md",
        "skills/research_planner/scripts",
        "skills/research_planner/templates",
        "skills/research_planner/reference",
    ]:
        check(os.path.exists(os.path.join(root, rel)), f"skill scaffold 生成 {rel}")
    app.dispatch("/tool new web_search --kind http")
    for rel in [
        "tools/web_search/tool.yaml",
        "tools/web_search/src",
        "tools/web_search/README.md",
    ]:
        check(os.path.exists(os.path.join(root, rel)), f"tool scaffold 生成 {rel}")
    app.dispatch("/tool remove web_search")
    check(not os.path.exists(os.path.join(root, "tools", "web_search")), "/tool remove 删除工具目录")


def test_prompt_render_preview_clarity():
    print("\n[TEST] /prompt render-preview clarity")
    app = fresh("_prompt_preview")
    app.dispatch("/prompt new system")
    app.dispatch("/prompt render-preview system")
    txt = all_text(app)
    check("single-file preview" in txt and "does not simulate full L1-L7" in txt,
          "render-preview 明确说明不是完整 L1-L7")
    check("Variables" in txt and "Redaction" in txt and "Preview (first 8 lines)" in txt,
          "render-preview 展示变量、脱敏和预览")


def test_completion_enter_submits_full_command():
    print("\n[TEST] completion Enter submits full commands")
    app = fresh("_completion_enter")
    le.set_text(app.editor, "/env list")
    app._refresh_completions()
    check(app.comp_open, "完整子命令输入时补全下拉可打开")
    class FakeReadchar:
        @staticmethod
        def readkey():
            return le.KEY_ENTER
    app._insert_loop(FakeReadchar)
    txt = all_text(app)
    check("Environment Variables" in txt, "Enter 提交 /env list 而不是接受补全")


# ============================================================================
# /export 命令
# ============================================================================
def test_export():
    print("\n[TEST] /export trace/session")
    app = fresh("_export")
    app.dispatch('/run --plan none "test"')
    ops = [m.op.op_type for m in app.stream.messages if m.op]
    labels = [m.op.label for m in app.stream.messages if m.op]
    check("prompt_rendered" in ops and "workspace_snapshot" in ops and "run_end" in ops,
          "run Waterfall 包含 prompt_rendered/workspace_snapshot/run_end")
    check("plan_context_compacted" in labels, "run Waterfall 包含 plan_context_compacted")
    txt = all_text(app)
    check("Final answer" in txt and "Artifacts" in txt, "run 收尾包含最终可见结果和产物块")

    # 导出 trace
    trace_path = os.path.join(tempfile.gettempdir(), "test_trace.json")
    app.dispatch(f"/export trace {trace_path}")
    check(os.path.exists(trace_path), "trace 文件已创建")
    with open(trace_path) as f:
        data = json.load(f)
    check("ops" in data and len(data["ops"]) > 0, "trace 包含 OP 数据")

    # 导出 session
    sess_path = os.path.join(tempfile.gettempdir(), "test_sess.json")
    app.dispatch(f"/export session sess_001 {sess_path}")
    check(os.path.exists(sess_path), "session 文件已创建")


# ============================================================================
# /config 命令
# ============================================================================
def test_config():
    print("\n[TEST] /config list/get/set")
    app = fresh("_config")

    # list
    app.dispatch("/config list")
    txt = all_text(app)
    check("Configuration" in txt, "/config list 显示配置")
    check("bell_on" in txt, "包含 bell_on")

    # get
    app.dispatch("/config get run.default_plan_control")
    txt2 = all_text(app)
    check("run.default_plan_control" in txt2, "/config get 返回值")

    # set
    app.dispatch("/config set bell_on false")
    check(app.state.bell_on == False, "bell_on 已设置为 False")

    app.dispatch("/config set run.default_plan_control editable")
    check(app.state.plan_control == "editable", "plan_control 已设置")
    app.dispatch("/config set run.default_capability_tier advanced")
    check(app.state.capability_tier == "advanced", "capability_tier 已设置")
    app.dispatch("/config set workspace.default_mode readonly")
    check(app.state.workspace_default_mode == "readonly", "workspace.default_mode 已设置")


def test_workspace_commands():
    print("\n[TEST] /workspace 命令族")
    app = fresh("_workspace")
    app.dispatch("/workspace list")
    txt = all_text(app)
    check("Workspaces" in txt and "ws_001" in txt, "workspace list 显示当前 workspace")
    app.dispatch("/workspace new direct")
    new_ws = app.state.current_workspace
    check(app.state.workspace_mode == "direct", "workspace new direct 切换模式")
    app.dispatch(f"/workspace edit {new_ws} mode=readonly")
    check(app.state.workspace_mode == "readonly", "workspace edit 可改 mode")
    app.dispatch(f"/workspace show {new_ws}")
    txt = all_text(app)
    check("Workspace" in txt and "readonly" in txt, "workspace show 显示详情")
    app.dispatch(f"/workspace clean {new_ws}")
    check("workspace.clean" in all_text(app), "workspace clean 可用")


def test_test_and_diff_commands():
    print("\n[TEST] /test --case 和 /diff IDE")
    app = fresh("_testdiff")
    app.dispatch("/test new smoke")
    check(os.path.exists(os.path.join(app.state.project_path, "test", "cases", "smoke.test.yaml")),
          "test new 写入 case 文件")
    app.dispatch("/test --case smoke")
    check("case=smoke" in all_text(app), "/test --case 可用")
    app.dispatch("/ide cursor")
    app.dispatch("/diff --since=submit")
    txt = all_text(app)
    check("diff.open_ide" in txt and "cursor" in txt, "IDE diff 优先")


def test_init_governance_files():
    print("\n[TEST] /init 补齐治理文件且不覆盖 agent.yaml")
    app = fresh("_init")
    agent_path = os.path.join(app.state.project_path, "agent.yaml")
    with open(agent_path, "w") as f:
        f.write("name: custom\n")
    for rel in [".trismind/policy.yaml", ".trismind/tdc.yaml", ".trismind/mcp.yaml"]:
        full = os.path.join(app.state.project_path, rel)
        if os.path.exists(full):
            os.unlink(full)
    app.dispatch("/init")
    with open(agent_path) as f:
        check("name: custom" in f.read(), "/init 不覆盖已有 agent.yaml")
    for rel in [".trismind/policy.yaml", ".trismind/tdc.yaml", ".trismind/mcp.yaml"]:
        check(os.path.exists(os.path.join(app.state.project_path, rel)), f"/init 补齐 {rel}")


# ============================================================================
# /theme 命令
# ============================================================================
def test_theme():
    print("\n[TEST] /theme light/dark/auto")
    app = fresh("_theme")

    app.dispatch("/theme dark")
    check(app.state.theme == "dark", "theme 设置为 dark")

    app.dispatch("/theme light")
    check(app.state.theme == "light", "theme 设置为 light")

    app.dispatch("/theme auto")
    check(app.state.theme == "auto", "theme 设置为 auto")


# ============================================================================
# /alias 命令
# ============================================================================
def test_alias():
    print("\n[TEST] /alias 别名")
    app = fresh("_alias")

    # 创建别名
    app.dispatch("/alias r /run")
    check("r" in app.state.aliases, "别名 r 已创建")
    check(app.state.aliases["r"] == "/run", "别名指向正确")

    # 列出别名
    app.dispatch("/alias")
    txt = all_text(app)
    check("Aliases" in txt and "r" in txt, "列出别名")


# ============================================================================
# §20 命令矩阵
# ============================================================================
def test_command_matrix_and_common_handlers():
    print("\n[TEST] §20 命令矩阵 + 常用 handler")
    app = fresh("_cmds")
    missing = []
    for cmd, _ in ALL_COMMANDS:
        name = cmd[1:].replace("-", "_")
        if not hasattr(Handler, f"cmd_{name}"):
            missing.append(cmd)
    check(not missing, f"ALL_COMMANDS 都有 handler: {missing}")

    app.dispatch("/upgrade")
    app.dispatch("/copy")
    app.dispatch("/update --bump patch")
    app.dispatch("/agent page")
    txt = all_text(app)
    check("upgrade.check" in txt and "up to date" in txt, "/upgrade 可用")
    check("Copied last message" in txt, "/copy 可用")
    check("/update was merged into /submit" in txt, "/update 迁移提示可用")
    check("agent.page" in txt and "agent-store.local" in txt, "/agent page 可用")


def test_completion_and_help_spec():
    print("\n[TEST] completion/help v0.4.2 命令清单")
    cmds = [c for c, _ in ALL_COMMANDS]
    check("/plan" not in cmds and "/mcp" not in cmds, "顶层命令不含 /plan /mcp")
    check("/workspace" in cmds, "顶层命令包含 /workspace")
    check("tool" in PARAM_SPECS and any("mcp auth" in x[0] for x in PARAM_SPECS["tool"]), "/tool mcp 参数提示存在")
    check("workspace" in PARAM_SPECS, "/workspace 参数提示存在")
    reg = CommandRegistry()
    suggestions = [c.text for c in reg.suggest("/wor")]
    check("/workspace" in suggestions, "/workspace 可补全")
    app = fresh("_help")
    app.dispatch("/help schema tool")
    check("help.schema" in all_text(app) and "tool.yaml" in all_text(app), "/help schema tool 可用")


def main():
    print("=" * 60)
    print("P3 功能测试（/delete /export /config /theme /alias）")
    print("=" * 60)

    test_delete()
    test_env_commands()
    test_open_cloud_mock()
    test_open_market_research_demo_preset()
    test_resource_scaffolds_and_tool_remove()
    test_prompt_render_preview_clarity()
    test_completion_enter_submits_full_command()
    test_export()
    test_config()
    test_workspace_commands()
    test_test_and_diff_commands()
    test_init_governance_files()
    test_theme()
    test_alias()
    test_command_matrix_and_common_handlers()
    test_completion_and_help_spec()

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
