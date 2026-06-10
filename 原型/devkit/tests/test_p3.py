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
from devkit.ui.completion import ALL_COMMANDS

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

    # 删除 project
    proj_name = app.state.current_project
    app.dispatch(f"/delete project {proj_name}")
    check(app.state.get_project(proj_name) is None, "project 已删除")


# ============================================================================
# /export 命令
# ============================================================================
def test_export():
    print("\n[TEST] /export trace/session")
    app = fresh("_export")
    app.dispatch("/plan none")
    app.dispatch('/run "test"')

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
    app.dispatch("/config get plan_control")
    txt2 = all_text(app)
    check("plan_control" in txt2, "/config get 返回值")

    # set
    app.dispatch("/config set bell_on false")
    check(app.state.bell_on == False, "bell_on 已设置为 False")

    app.dispatch("/config set plan_control editable")
    check(app.state.plan_control == "editable", "plan_control 已设置")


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


def main():
    print("=" * 60)
    print("P3 功能测试（/delete /export /config /theme /alias）")
    print("=" * 60)

    test_delete()
    test_export()
    test_config()
    test_theme()
    test_alias()
    test_command_matrix_and_common_handlers()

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
