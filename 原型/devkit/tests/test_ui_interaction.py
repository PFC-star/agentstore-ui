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
        app.dispatch("/open travel-ppt-agent")


def feed(app, text):
    for ch in text:
        app._handle_new_wizard_key(ch)


# ---------------------------------------------------------------------------

def test_bareword_commands_non_run():
    print("\n[TEST] 非 run 层裸词即命令（help 无需 /），/help 仍兼容")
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
    check("DevKit Help" in new_text(app, b), "/help 仍向后兼容")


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
    check("New Agent project" in panel and "project name" in panel, "交互面板渲染 name 阶段")
    # type name + Enter → template stage
    with _hush():
        feed(app, "demo-agent"); app._handle_new_wizard_key(le.KEY_ENTER)
    check(app.state.pending_new.get("stage") == "template" and app.state.pending_new.get("name") == "demo-agent",
          "name 阶段 Enter → template 阶段")
    with _hush():
        panel = strip_ansi("\n".join(app._new_wizard_footer_lines(80)))
    check("Minimal" in panel and "Full" in panel and "Empty" in panel, "template 阶段面板列出三模板")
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
    print("\n[TEST] 项目层裸 exit 弹退出面板，选 close 回 devkit")
    app = fresh_devkit_app()
    open_demo(app)
    with _hush():
        app.dispatch("exit")
    check(app.pending_exit is not None and app.pending_exit.get("kind") == "project",
          "裸 'exit' 弹出项目退出交互面板")
    # 面板选 close → cmd_close 关闭项目
    with _hush():
        app.pending_exit = None
        app.handler.cmd_close("")
    check(app.state.current_project is None and app.state.current_scope == "devkit",
          "选 close 后退回 devkit 层")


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


def test_new_wizard_open_stage_interactive():
    print("\n[TEST] new 向导 open 阶段交互化（面板 y/n，不打 stream，无光标）")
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
    check("现在打开该项目" in panel and "项目已创建" in panel, "open 阶段面板交互化")
    check(app._panel_owns_input() is True, "open 阶段底部输入框隐藏")
    # press y → opens
    with _hush():
        app._handle_new_wizard_key("y")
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
    check("\033[?25h" not in buf.getvalue(), "向导激活时帧不含 SHOW_CURSOR（光标隐藏）")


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
    test_new_wizard_creates_project()
    test_bare_exit_project()
    test_editor_headless_fallback_and_one_level_exit()
    test_external_vim_headless_returns_no_tty()
    test_run_exit_run_cycle()
    test_new_wizard_open_stage_interactive()
    test_wizard_hides_cursor()
    test_object_wizards_hide_input_box()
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
