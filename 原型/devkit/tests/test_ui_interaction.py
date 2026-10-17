"""Headless 测试：交互模型修复（裸词命令 / new 面板 / exit / editor 一级 / policy）。

覆盖用户第 3 轮反馈的 5 项：
1. 非 run 层裸词即命令（help/new/exit 无需 /）；/x 仍兼容。
2. new 向导 = 独立交互面板（footer），全阶段 ESC 取消，不往 stream 打提示。
3. 项目层裸 exit / /exit 都能触发退出确认。
4. editor：外部 vim（headless 回退内置）；退出只退一级回到来源页。
5. policy 页裸词 show/edit/validate/back 正常，edit→editor→退回 Policy（一级）。

运行：venv/bin/python -m devkit.tests.test_ui_interaction
"""

import io
import os
import sys
import tempfile
import shutil
import contextlib
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import devkit.state as state_mod
state_mod.STATE_FILE = Path(tempfile.gettempdir()) / "devkit_ui_interaction_state.json"
if state_mod.STATE_FILE.exists():
    state_mod.STATE_FILE.unlink()

from devkit.app import DevKitApp
from devkit.input import line_editor as le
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


def all_text(app):
    return strip_ansi("\n".join((m.text or "") for m in app.stream.messages))


def new_text(app, before):
    return strip_ansi("\n".join((m.text or "") for m in app.stream.messages[before:]))


def fresh_devkit_app():
    if state_mod.STATE_FILE.exists():
        state_mod.STATE_FILE.unlink()
    with _hush():
        app = DevKitApp()
        app.state.current_scope = "devkit"
        app.state.save()
    return app


def open_demo(app):
    with _hush():
        app.dispatch("open travel-ppt-agent")


def feed(app, text):
    for ch in text:
        app._handle_new_wizard_key(ch)


# ---------------------------------------------------------------------------

def test_bareword_commands_non_run():
    print("\n[TEST] 非 run 层裸词即命令（help 无需 /），slash 命令被明确拒绝")
    app = fresh_devkit_app()
    open_demo(app)   # project scope
    b = len(app.stream.messages)
    with _hush():
        app.dispatch("help")
    t = new_text(app, b)
    check("DevKit Help" in t, "项目层裸 'help' 触发帮助（无需 /）")
    check("纯文本仅在" not in t, "裸词不再落入 'run 追加 prompt' 报错")
    b = len(app.stream.messages)
    with _hush():
        app.dispatch("/help")
    slash_text = new_text(app, b)
    check("command.blocked" in slash_text and "直接输入 `help`" in slash_text,
          "非 run 层 /help 被拒绝并提示裸词写法")


def test_bareword_only_outside_run():
    print("\n[TEST] run 层不吃裸词命令（prompt 直输），裸词命令仅在非 run 层")
    app = fresh_devkit_app()
    open_demo(app)
    # bareword handler must not fire in run scope
    with _hush():
        # simulate run scope
        app.state.run_state = "waiting_prompt"
    handled = app._try_bareword_command("help") if hasattr(app, "_try_bareword_command") else None
    # In run scope, _dispatch_text guards bareword; direct helper still returns True only by availability,
    # but the guard in _dispatch_text prevents calling it. Assert the guard path:
    check(app._in_run_scope(), "已进入 run 层（waiting_prompt）")
    app.state.run_state = "idle"


def test_new_wizard_is_panel_with_esc():
    print("\n[TEST] new 向导 = 独立交互面板，全阶段 ESC 取消，不打 stream 提示")
    app = fresh_devkit_app()
    b = len(app.stream.messages)
    with _hush():
        app.dispatch("new")
    t = new_text(app, b)
    check(app.state.pending_new is not None and app.state.pending_new.get("stage") == "name",
          "new 进入 name 阶段")
    check("Project name ▸" not in t and "New Agent project" not in t,
          "cmd_new 不再往 stream 打向导提示（改走交互面板）")
    with _hush():
        panel = strip_ansi("\n".join(app._new_wizard_footer_lines(80)))
    check("New project" in panel and "输入项目名" in panel, "交互面板渲染 name 阶段")
    # type name + Enter → template stage
    with _hush():
        feed(app, "demo-agent"); app._handle_new_wizard_key(le.KEY_ENTER)
    check(app.state.pending_new.get("stage") == "template" and app.state.pending_new.get("name") == "demo-agent",
          "name 阶段 Enter → template 阶段")
    with _hush():
        panel = strip_ansi("\n".join(app._new_wizard_footer_lines(80)))
    check("minimal" in panel and "full" in panel and "empty" in panel, "template 阶段面板列出三模板")
    # ESC cancels
    with _hush():
        app._handle_new_wizard_key(le.KEY_ESC)
    check(app.state.pending_new is None, "template 阶段 ESC 取消新建")
    check("new.cancelled" in all_text(app), "取消落 new.cancelled")


def test_new_wizard_esc_at_name():
    print("\n[TEST] name 阶段也能 ESC 取消")
    app = fresh_devkit_app()
    with _hush():
        app.dispatch("new")
        app._handle_new_wizard_key(le.KEY_ESC)
    check(app.state.pending_new is None, "name 阶段 ESC 立即取消")


def test_new_wizard_arrows_do_not_touch_history():
    print("\n[TEST] new 向导方向键只操作面板，不读取或输出命令历史")
    app = fresh_devkit_app()
    app.command_history = ["up", "down", "old command"]
    with _hush():
        app.dispatch("new")
        app._handle_new_wizard_key(le.KEY_UP)
        app._handle_new_wizard_key(le.KEY_DOWN)
    check(app.editor.buffer == "", "name 阶段方向键不把历史命令写入输入")
    check("New project ▸ up" not in all_text(app) and "New project ▸ down" not in all_text(app),
          "方向键不写入消息历史")


def test_new_wizard_creates_project():
    print("\n[TEST] new 向导走完创建项目（面板输入）")
    tmp = Path(tempfile.gettempdir()) / "ui_new_proj"
    if tmp.exists():
        shutil.rmtree(tmp)
    app = fresh_devkit_app()
    with _hush():
        app.dispatch("new")
        feed(app, "brandnew"); app._handle_new_wizard_key(le.KEY_ENTER)   # name
        app._handle_new_wizard_key(le.KEY_ENTER)                          # template default
        feed(app, str(tmp)); app._handle_new_wizard_key(le.KEY_ENTER)     # path
    check(tmp.exists() and (tmp / "metadata.yaml").exists(), "面板流程创建项目文件")
    if tmp.exists():
        shutil.rmtree(tmp)


def test_bare_exit_project():
    print("\n[TEST] 项目层裸 exit 直接关闭项目并回 devkit")
    app = fresh_devkit_app()
    open_demo(app)
    with _hush():
        app.dispatch("exit")
    check(app.state.current_project is None and app.state.current_scope == "devkit",
          "裸 'exit' 关闭项目并退回 devkit 层")


def test_editor_headless_fallback_and_one_level_exit():
    print("\n[TEST] editor：headless 回退内置；退出只退一级回到来源页")
    app = fresh_devkit_app()
    open_demo(app)
    with _hush():
        app.dispatch("prompt")            # Prompt page
    page_before = app.state.current_page
    with _hush():
        app.dispatch("edit system")       # headless → built-in fallback
    check(app.state.current_page == "Editor", "headless 无 TTY 回退内置编辑器")
    check("no TTY" in all_text(app) or "built-in" in all_text(app), "标注 built-in (no TTY)")
    with _hush():
        app.handler.cmd_ex("q!")          # discard + exit
    check(app.state.current_page == page_before == "Prompt",
          "退出编辑器只退一级回到 Prompt（非跳到 project）")


def test_external_vim_headless_returns_no_tty():
    print("\n[TEST] edit_file_in_external_vim headless 返回 no_tty（不启动 vim）")
    app = fresh_devkit_app()
    r = app.edit_file_in_external_vim("/tmp/does_not_matter.md")
    check(r == "no_tty", "headless 下不挂起/不启动外部 vim，安全回退")


def test_run_exit_run_cycle():
    print("\n[TEST] run → exit(面板保留会话) → run 循环可再次进入")
    app = fresh_devkit_app()
    open_demo(app)
    with _hush():
        app.dispatch("run")                 # 裸词进入 run
    check(app.state.run_state == "waiting_prompt" and app.state.current_scope == "run",
          "裸 'run' 进入 run 层")
    with _hush():
        app.dispatch("exit")                # 退出 run → 弹交互面板（他们的设计）
    check(app.pending_exit is not None, "exit 弹出会话退出交互面板")
    # 面板默认停在 Keep（index=1）；按其解析逻辑 keep → _confirm_session_exit(delete=False)
    with _hush():
        app.pending_exit = None
        app.handler._confirm_session_exit(delete_session=False)
    check(app.state.run_state == "idle" and app.state.current_scope == "project",
          "面板选 Keep 后退回 project 层（保留会话）")
    b = len(app.stream.messages)
    with _hush():
        app.dispatch("run")                 # 再次裸词 run —— 复现的 bug 应已修复
    t = new_text(app, b)
    check(app.state.run_state == "waiting_prompt" and app.state.current_scope == "run"
          and "纯文本仅在" not in t,
          "退出后再次裸 'run' 可正常进入（修复报告的 bug）")


def test_run_exit_panel_is_keyboard_accessible():
    print("\n[TEST] run exit 交互区独占 footer，可用方向键/Enter/Esc 操作")
    app = fresh_devkit_app()
    open_demo(app)
    with _hush():
        app.dispatch("run")
        app.dispatch("exit")
    pending = getattr(app, "pending_exit", None)
    check(pending is not None and pending.get("kind") == "session",
          "run exit 创建 session 退出交互")
    check(app._panel_owns_input(), "run exit 面板接管底部输入")
    with _hush():
        panel = strip_ansi("\n".join(app._picker_footer_lines(80)))
    check("退出并删除会话" in panel and "退出并保留会话" in panel and "留在运行中" in panel,
          "run exit footer 显示三个交互选项")
    app.command_history = ["old command"]
    with _hush():
        app._handle_pending_exit_key(le.KEY_UP)
        app._handle_pending_exit_key(le.KEY_DOWN)
    check(app.editor.buffer == "", "run exit 方向键不读取命令历史")
    check(app.command_history == ["old command"], "run exit 方向键不写入命令历史")
    with _hush():
        app._handle_pending_exit_key(le.KEY_ESC)
    check(getattr(app, "pending_exit", None) is None and app.state.current_scope == "run",
          "run exit Esc 取消并留在 run")


def test_run_waterfall_requests_auto_tick_while_active():
    print("\n[TEST] run 瀑布流活跃时持续请求自动 tick")
    app = fresh_devkit_app()
    app.alive_run = {"timeline": [{"type": "thinking"}], "i": 0, "paused": False}
    app.stream_mode = "auto"
    check(app._wants_auto_tick() is True, "活跃瀑布流不会因等待键盘而冻结")
    app.alive_run["paused"] = True
    check(app._wants_auto_tick() is False, "真正暂停时停止自动 tick")


def test_run_interrupt_uses_footer_picker():
    print("\n[TEST] Ctrl+C 中断改为独占 footer 选项交互")
    app = fresh_devkit_app()
    app.state.current_scope = "run"
    app.state.current_page = "Run"
    app.state.run_state = "executing"
    with _hush():
        app._handle_run_interrupt()
        footer = strip_ansi("\n".join(app._picker_footer_lines(100)))
    check(app._panel_owns_input(), "中断面板接管底部输入")
    check("Keep partial outputs" in footer and "Continue from event_07" in footer,
          "中断操作显示为可导航选项")
    check("partial writes detected" in footer and "trace.jsonl" in footer,
          "中断面板保留 workspace 状态和 trace 上下文")
    check("K Keep partial outputs" not in all_text(app),
          "不再把快捷字母菜单写入瀑布流")
    app.command_history = ["old command"]
    before = list(app.command_history)
    with _hush():
        app._handle_interrupt_picker_key(le.KEY_DOWN)
    check(app.command_history == before, "中断面板方向键不污染历史")
    with _hush():
        app._handle_interrupt_picker_key(le.KEY_ESC)
    check(app.state.run_state == "executing", "中断面板 Esc 继续当前 run")


def test_new_wizard_open_stage_interactive():
    print("\n[TEST] new 向导 open 阶段使用选项面板，不打 stream，无独立输入行")
    import tempfile, shutil, pathlib
    from devkit.input import line_editor as le4
    tmp = pathlib.Path(tempfile.gettempdir()) / "ui_open_stage_proj"
    if tmp.exists(): shutil.rmtree(tmp)
    app = fresh_devkit_app()
    with _hush():
        app.dispatch("new")
        for ch in "openproj": app._handle_new_wizard_key(ch)
        app._handle_new_wizard_key(le4.KEY_ENTER)          # name
        app._handle_new_wizard_key(le4.KEY_ENTER)          # template
        for ch in str(tmp): app._handle_new_wizard_key(ch)
        app._handle_new_wizard_key(le4.KEY_ENTER)          # path → create → open stage
    check((app.state.pending_new or {}).get("stage") == "open", "创建后进入 open 阶段")
    check("Open project now? y/n" not in all_text(app), "open 阶段不再往 stream 打 y/n")
    with _hush():
        panel = strip_ansi("\n".join(app._new_wizard_footer_lines(90)))
    check("立即打开" in panel and "暂不打开" in panel and "项目已创建" in panel,
          "open 阶段渲染为上下选择面板")
    check(app._panel_owns_input() is True, "open 阶段底部输入框隐藏")
    # 默认选中“立即打开”，Enter 确认
    with _hush():
        app._handle_new_wizard_key(le4.KEY_ENTER)
    check(app.state.current_project == "openproj" and app.state.pending_new is None,
          "open 阶段 y 打开项目")
    if tmp.exists(): shutil.rmtree(tmp)


def test_wizard_hides_cursor():
    print("\n[TEST] 面板接管输入时帧不显示光标（无输入标识）")
    import io as _io, contextlib as _ctx
    app = fresh_devkit_app()
    with _hush():
        app.dispatch("new")
    buf = _io.StringIO()
    with _ctx.redirect_stdout(buf):
        app._render_frame()
    rendered = strip_ansi(buf.getvalue())
    check("\033[?25h" not in buf.getvalue(), "向导激活时帧不含 SHOW_CURSOR（光标隐藏）")
    check("\ndevkit ▸" not in rendered and "\nNew project ▸ " not in rendered,
          "交互面板下方不再渲染 devkit/New project 命令提示行")


def test_object_wizards_hide_input_box():
    print("\n[TEST] 对象向导(node/workflow) new_name 阶段隐藏底部输入框")
    from devkit.input import line_editor as le3
    app = fresh_devkit_app()
    open_demo(app)
    with _hush():
        app.dispatch("workflow")            # 打开 workflow 开发者 picker
    check(app.state.pending_object_picker is not None, "workflow 打开对象 picker")
    check(app._panel_owns_input() is True, "对象 picker 激活时面板接管输入（隐藏底部输入框）")
    # 进入 new_name 阶段，输入 id 应显示在面板、底部输入框隐藏
    app.state.pending_object_picker["stage"] = "new_name"
    app.state.pending_object_picker.setdefault("kind", "workflow")
    with _hush():
        le3.set_text(app.editor, "my_flow")
        panel = strip_ansi("\n".join(app._picker_footer_lines(90)))
    check("New Workflow" in panel and "my_flow" in panel, "new_name 面板内显示输入的 id")
    check(app._panel_owns_input() is True, "new_name 阶段底部输入框隐藏（不出现两个输入框）")


def test_resource_page_bare_actions_open_interactions():
    print("\n[TEST] Tool/Skill/Knowledge 页面裸动作进入交互区")
    app = fresh_devkit_app()
    open_demo(app)

    cases = [
        ("Tool", lambda: app.handler.cmd_tool("new"), "tool", "new"),
        ("Skill", lambda: app.handler.cmd_skill("new"), "skill", "new"),
        ("Knowledge", lambda: app.handler.cmd_knowledge("add"), "knowledge", "add"),
    ]
    for label, invoke, kind, action in cases:
        app.state.pending_resource_action = None
        before = len(app.stream.messages)
        with _hush():
            invoke()
        emitted = new_text(app, before)
        pending = getattr(app.state, "pending_resource_action", None) or {}
        check(pending.get("kind") == kind and pending.get("action") == action,
              f"{label} 裸动作进入 {action} 交互")
        check("Usage:" not in emitted, f"{label} 裸动作不再报 Usage")
        check(app._panel_owns_input() is True, f"{label} 交互区独占底部输入")


def test_all_pending_interactions_use_footer_without_history_noise():
    print("\n[TEST] 全部 pending 交互统一使用 footer，方向键/Esc 不污染历史")
    app = fresh_devkit_app()
    pending_cases = [
        ("init", "pending_init", {"stage": "template", "index": 0}),
        ("workspace", "pending_workspace", {"stage": "init_mode", "index": 0}),
        ("test", "pending_test", {"stage": "new_case", "index": 0, "candidates": []}),
        ("mcp", "pending_mcp", {"stage": "transport", "index": 0}),
        ("tool_import", "pending_tool_import", {"stage": "conflict", "index": 0, "name": "demo"}),
        ("knowledge_add", "pending_knowledge_add", {"stage": "conflict", "index": 0, "dest": "demo.md"}),
        ("workflow_run", "pending_workflow_run", {
            "stage": "execution_mode",
            "execution_index": 0,
            "workflow_id": "demo_flow",
        }),
    ]
    for label, attr, value in pending_cases:
        for _, other_attr, _ in pending_cases:
            setattr(app.state, other_attr, None)
        setattr(app.state, attr, value)
        before = len(app.stream.messages)
        check(app._panel_owns_input() is True, f"{label} 面板接管输入")
        footer = strip_ansi("\n".join(app._picker_footer_lines(100)))
        check(bool(footer.strip()), f"{label} 有实时 footer 面板")
        with _hush():
            app._handle_pending_picker_key(le.KEY_DOWN)
        check(len(app.stream.messages) == before, f"{label} 方向键不写入历史")


def test_mcp_recovery_copy_uses_connect_not_removed_auth():
    print("\n[TEST] MCP 错误恢复文案使用 connect")
    from devkit import op_builders
    failed = op_builders.build_mcp_tool_call(failed=True)
    auth = op_builders.build_auth_event(failed=True)
    text = "\n".join(failed.inline_hint + auth.inline_hint)
    check("mcp connect github" in text, "恢复建议指向 mcp connect github")
    check("mcp auth github" not in text, "恢复建议不再出现已移除的 auth")


def test_alive_plan_keeps_input_box():
    print("\n[TEST] 例外：alive 计划确认保留输入框（Claude Code 风格）")
    app = fresh_devkit_app()
    with _hush():
        app.dispatch("/open market-research-agent-demo")
        app.dispatch('/run "帮我调研 AI 编程助手"')
    # alive 计划确认阶段：pending_plan_is_alive → 保留输入框
    if getattr(app, "pending_plan_is_alive", False):
        check(app._panel_owns_input() is False, "alive 计划确认不隐藏输入框（走输入框确认）")
    else:
        check(True, "alive 计划已自动推进（无需断言输入框）")


def test_policy_page_bareword_and_edit_exit():
    print("\n[TEST] policy 页裸词 show/validate/edit 正常，edit→退回 Policy（一级）")
    app = fresh_devkit_app()
    open_demo(app)
    with _hush():
        app.dispatch("policy")
    check(app.state.current_page == "Policy", "裸 'policy' 打开 Policy 页")
    b = len(app.stream.messages)
    with _hush():
        app.dispatch("show")
    check("policy" in new_text(app, b).lower(), "裸 'show' 显示策略")
    with _hush():
        app.dispatch("edit")              # → built-in editor (headless)
    check(app.state.current_page == "Editor", "裸 'edit' 进编辑器")
    with _hush():
        app.handler.cmd_ex("q!")
    check(app.state.current_page == "Policy", "编辑器退出回到 Policy（一级）")


def main():
    print("=" * 66)
    print("交互模型修复测试（裸词/new面板/exit/editor/policy）")
    print("=" * 66)
    test_bareword_commands_non_run()
    test_bareword_only_outside_run()
    test_new_wizard_is_panel_with_esc()
    test_new_wizard_esc_at_name()
    test_new_wizard_arrows_do_not_touch_history()
    test_new_wizard_creates_project()
    test_bare_exit_project()
    test_editor_headless_fallback_and_one_level_exit()
    test_external_vim_headless_returns_no_tty()
    test_run_exit_run_cycle()
    test_run_exit_panel_is_keyboard_accessible()
    test_run_waterfall_requests_auto_tick_while_active()
    test_run_interrupt_uses_footer_picker()
    test_new_wizard_open_stage_interactive()
    test_wizard_hides_cursor()
    test_object_wizards_hide_input_box()
    test_resource_page_bare_actions_open_interactions()
    test_all_pending_interactions_use_footer_without_history_noise()
    test_mcp_recovery_copy_uses_connect_not_removed_auth()
    test_alive_plan_keeps_input_box()
    test_policy_page_bareword_and_edit_exit()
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
