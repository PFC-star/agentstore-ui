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
    app.dispatch(f"/new p --path {proj} --template full")
    app.dispatch(f"/open {proj}")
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
    app.state.new_session()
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


def test_open_local_mock():
    print("\n[TEST] /open local/unavailable mock")
    if state_mod.STATE_FILE.exists():
        state_mod.STATE_FILE.unlink()
    app = DevKitApp()
    app.dispatch("/open")
    txt = all_text(app)
    check("market-research-agent-demo" in txt, "/open 无项目显示 preset demo")
    check("missing-local-agent" in txt and "unavailable" in txt, "/open 无项目显示本地不可用记录")
    target = os.path.join(tempfile.gettempdir(), "p3_local_open")
    if os.path.exists(target):
        shutil.rmtree(target)
    os.makedirs(target, exist_ok=True)
    app.dispatch(f"/open {target}")
    check("project.open.rejected" in all_text(app), "缺 metadata.yaml 的本地路径会被拒绝")


def test_open_market_research_demo_preset():
    print("\n[TEST] /open market-research-agent-demo preset")
    if state_mod.STATE_FILE.exists():
        state_mod.STATE_FILE.unlink()
    app = DevKitApp()
    app.dispatch("/open market-research-agent-demo")
    root = app.state.project_path
    check(app.state.current_project == "market-research-agent-demo", "preset demo 可直接打开")
    check("AgentStore/原型/demo_projects/market-research-agent-demo" in root,
          "preset demo 优先打开仓库内预置目录")
    check(root and (os.path.exists(os.path.join(root, "agent.yaml")) or
                    os.path.exists(os.path.join(root, "metadata.yaml"))),
          "preset demo 包含 Agent 入口配置")
    check(os.path.exists(os.path.join(root, "skills", "research-planner", "SKILL.md")) or
          os.path.exists(os.path.join(root, "skills", "research_planner", "SKILL.md")),
          "preset demo 包含 research_planner SKILL.md")
    check(os.path.exists(os.path.join(root, "tools", "report_quality_checker", "report_quality_checker.py")),
          "preset demo 包含 custom tool 源码")
    check(os.path.exists(os.path.join(root, "docs", "config-field-reference.md")),
          "preset demo 包含字段说明文档")
    config_entry = os.path.join(root, "metadata.yaml") if os.path.exists(os.path.join(root, "metadata.yaml")) else os.path.join(root, "agent.yaml")
    with open(config_entry, encoding="utf-8") as f:
        agent = f.read()
    check("metadata:" in agent or "demo_scenarios:" in agent,
          "preset Agent 入口包含元数据或演示配置")
    txt = all_text(app)
    check("Demo docs: docs/config-field-reference.md" in txt, "open 后提示字段说明文档")


def test_resource_scaffolds_and_tool_remove():
    print("\n[TEST] /skill new /tool new scaffold + /tool remove")
    app = fresh("_resource")
    root = app.state.project_path
    app.dispatch("/tool")
    check("Tool ▸" in all_text(app) and "mcp" in all_text(app), "/tool 默认进入 Tool 控制页")
    app.dispatch("/skill")
    check("Skill ▸" in all_text(app) and "SKILL.md" in all_text(app), "/skill 默认进入 Skill 控制页")
    app.dispatch("/skill new research_planner")
    for rel in [
        "skills/research_planner/SKILL.md",
        "skills/research_planner/scripts",
        "skills/research_planner/templates",
        "skills/research_planner/references",
    ]:
        check(os.path.exists(os.path.join(root, rel)), f"skill scaffold 生成 {rel}")
    app.dispatch("/tool new web_search --kind http")
    for rel in [
        "tools/web_search/tool.py",
        "tools/web_search/README.md",
        "trismind/generated/tools/web_search/tool.yaml",
    ]:
        check(os.path.exists(os.path.join(root, rel)), f"tool scaffold 生成 {rel}")
    app.dispatch("/tool remove web_search")
    check(not os.path.exists(os.path.join(root, "tools", "web_search")), "/tool remove 删除工具目录")
    app.dispatch("/tool import ./examples/tools/csv_writer")
    check("tool.import rejected" in all_text(app), "/tool import 拒绝相对路径")
    app.dispatch("/tool import shared_tools.csv_writer")
    check(os.path.exists(os.path.join(root, "tools", "csv_writer", "tool.py")) and
          os.path.exists(os.path.join(root, "trismind", "generated", "tools", "csv_writer", "tool.yaml")),
          "/tool import project.tool 成功")
    app.dispatch("/policy show")
    app.dispatch("/policy validate")
    txt = all_text(app)
    check("Policy" in txt and "policy.validate" in txt, "/policy show/validate 可用")


def test_prompt_render_preview_clarity():
    print("\n[TEST] /prompt render-preview clarity")
    app = fresh("_prompt_preview")
    app.dispatch("/prompt new user")
    check("Only L5 Agent system prompt" in all_text(app), "/prompt new user 被拒绝")
    app.dispatch("/prompt init system")
    app.dispatch("/prompt render-preview system")
    txt = all_text(app)
    check("L5 Agent system" in txt and "L1-L7 composed preview" in txt,
          "render-preview 展示 L1-L7 合成预览")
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
    check("prompt_rendered" in ops and "workspace_snapshot" in ops and "turn.completed" in ops,
          "run Waterfall 包含 prompt_rendered/workspace_snapshot/turn.completed")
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
    check("trismind/config.yaml" in txt, "显示 config.yaml 来源")

    # get
    app.dispatch("/config get run.default_plan_control")
    txt2 = all_text(app)
    check("run.default_plan_control" in txt2, "/config get 返回值")

    # set
    app.dispatch("/config set run.default_plan_control editable")
    check(app.state.plan_control == "editable", "plan_control 已设置")
    with open(os.path.join(app.state.project_path, "trismind", "config.yaml"), encoding="utf-8") as f:
        check("default_plan_control: editable" in f.read(), "config.yaml 已写入 plan_control")
    app.dispatch("/config set run.default_capability_tier advanced")
    check(app.state.capability_tier == "advanced", "capability_tier 已设置")
    app.dispatch("/config set workspace.default_mode readonly")
    check(app.state.workspace_default_mode == "readonly", "workspace.default_mode 已设置")


def test_sync_generated_configs():
    print("\n[TEST] /sync generated configs")
    app = fresh("_sync")
    app.dispatch("/tool new web_search --kind http")
    app.dispatch("/tool mcp add")
    app.dispatch("/sync")
    root = app.state.project_path
    for rel in [
        "trismind/generated/agent.yaml",
        "trismind/generated/mcp/github.yaml",
        "trismind/generated/effective_policy.yaml",
        "trismind/generated/tools/web_search/tool.yaml",
    ]:
        check(os.path.exists(os.path.join(root, rel)), f"/sync 生成 {rel}")
    with open(os.path.join(root, "trismind/generated/agent.yaml"), encoding="utf-8") as f:
        check("DO NOT EDIT BY HAND" in f.read(), "generated agent.yaml 标记不可手改")


def test_workspace_commands():
    print("\n[TEST] /workspace 命令族")
    app = fresh("_workspace")
    app.dispatch("/workspace list")
    txt = all_text(app)
    check("Workspaces" in txt and "ws_001" in txt, "workspace list 显示当前 workspace")
    app.dispatch("/workspace init direct")
    new_ws = app.state.current_workspace
    check(app.state.workspace_mode == "direct", "workspace init direct 切换模式")
    app.dispatch(f"/workspace edit {new_ws} mode=readonly")
    check(app.state.workspace_mode == "readonly", "workspace edit 可改 mode")
    app.dispatch(f"/workspace show {new_ws}")
    txt = all_text(app)
    check("Workspace" in txt and "readonly" in txt, "workspace show 显示详情")
    app.dispatch(f"/workspace snapshot {new_ws}")
    app.dispatch(f"/workspace diff {new_ws}")
    check("workspace.snapshot" in all_text(app) and "workspace.diff" in all_text(app),
          "workspace snapshot/diff 可用")


def test_test_and_diff_commands():
    print("\n[TEST] /test --case 和 /diff IDE")
    app = fresh("_testdiff")
    app.dispatch("/test new smoke")
    check(os.path.exists(os.path.join(app.state.project_path, "test", "smoke.test.yaml")),
          "test new 写入 case 文件")
    app.dispatch("/test --case smoke")
    check("case=smoke" in all_text(app), "/test --case 可用")
    app.dispatch("/ide cursor")
    app.dispatch("/diff --since=submit")
    txt = all_text(app)
    check("diff.open_ide" in txt and "cursor" in txt, "IDE diff 优先")


def test_init_governance_files():
    print("\n[TEST] /init 补齐治理文件且不覆盖开发者源文件")
    app = fresh("_init")
    metadata_path = os.path.join(app.state.project_path, "metadata.yaml")
    with open(metadata_path, "w") as f:
        f.write("metadata:\n  name: custom\n")
    for rel in ["trismind/policy.yaml", "trismind/project.yaml", "trismind/config.yaml"]:
        full = os.path.join(app.state.project_path, rel)
        if os.path.exists(full):
            os.unlink(full)
    app.dispatch("/init")
    with open(metadata_path) as f:
        check("name: custom" in f.read(), "/init 不覆盖已有 metadata.yaml")
    for rel in ["trismind/policy.yaml", "trismind/project.yaml", "trismind/config.yaml", "trismind/generated"]:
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
    check("/plan" not in cmds and "/mcp" not in cmds and "/register" not in cmds, "顶层命令不含 /plan /mcp /register")
    check("/workspace" in cmds, "顶层命令包含 /workspace")
    check("/sync" in cmds and "sync" in PARAM_SPECS, "/sync 命令与参数提示存在")
    check("tool" in PARAM_SPECS and any("mcp reload" in x[0] for x in PARAM_SPECS["tool"]), "/tool mcp reload 参数提示存在")
    check(any(x[0] == "mcp add" for x in PARAM_SPECS["tool"]), "/tool mcp 作为参数候选可发现")
    check("workspace" in PARAM_SPECS, "/workspace 参数提示存在")
    check("/policy" in cmds and "policy" in PARAM_SPECS, "/policy 命令与参数提示存在")
    reg = CommandRegistry()
    suggestions = [c.text for c in reg.suggest("/wor")]
    check("/workspace" in suggestions, "/workspace 可补全")
    app = fresh("_help")
    app.dispatch("/help schema tool")
    check("help.schema" in all_text(app) and "tool.yaml" in all_text(app), "/help schema tool 可用")


def test_mcp_reload_and_run_prompt_label():
    print("\n[TEST] MCP reload + run prompt label")
    app = fresh("_mcp_reload")
    check(app._prompt_label() == "p", "项目层角标使用项目名")
    app.dispatch("/tool mcp")
    check("MCP Control Page" in all_text(app) and "remote HTTP" in all_text(app) and "local stdio" in all_text(app),
          "/tool mcp 页面展示 HTTP/stdio 来源")
    app.dispatch("/exit")
    check(app._prompt_label() == "p", "退出页面后角标恢复项目名")
    app.dispatch("/tool mcp add")
    app.dispatch("/tool mcp reload github")
    txt = all_text(app)
    check("mcp.reloaded" in txt and "schema refreshed" in txt and "server package unchanged" in txt,
          "/tool mcp reload 刷新 schema 且不升级 server 包")
    app.dispatch("/run")
    check(app._prompt_label().startswith("run:sess_"), "进入 Run 后角标使用 run:<session>")
    app.dispatch("追加一轮 prompt")
    check("run:sess_" in all_text(app), "Run 层回显使用 run:<session> ▸")
    app.handler.exit_current_session()
    check(app._prompt_label() == "p", "退出 Run 后角标恢复项目名")
    app.dispatch("/close")
    check(app._prompt_label() == "devkit", "无项目时角标使用 devkit")


def main():
    print("=" * 60)
    print("P3 功能测试（/delete /export /config /theme /alias）")
    print("=" * 60)

    test_delete()
    test_env_commands()
    test_open_local_mock()
    test_open_market_research_demo_preset()
    test_resource_scaffolds_and_tool_remove()
    test_prompt_render_preview_clarity()
    test_completion_enter_submits_full_command()
    test_export()
    test_config()
    test_sync_generated_configs()
    test_workspace_commands()
    test_test_and_diff_commands()
    test_init_governance_files()
    test_theme()
    test_alias()
    test_command_matrix_and_common_handlers()
    test_completion_and_help_spec()
    test_mcp_reload_and_run_prompt_label()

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
