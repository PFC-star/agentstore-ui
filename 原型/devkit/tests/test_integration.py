"""Headless 集成测试：驱动 DevKitApp.dispatch 走完 J1 关键路径。

不进入 readchar 循环，直接调用 dispatch()，断言 stream 内容与状态。
运行：./venv/bin/python -m devkit.tests.test_integration
"""

import sys
import os
import tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

# 用临时 state 文件，避免污染真实状态
import devkit.state as state_mod
state_mod.STATE_FILE = __import__("pathlib").Path(tempfile.gettempdir()) / "devkit_test_state.json"
if state_mod.STATE_FILE.exists():
    state_mod.STATE_FILE.unlink()

from devkit.app import DevKitApp
from devkit.style import strip_ansi

_fails = []


def check(cond, msg):
    if cond:
        print(f"  ✓ {msg}")
    else:
        print(f"  ✗ FAIL: {msg}")
        _fails.append(msg)


def stream_text(app):
    return strip_ansi("\n".join(
        (m.text if m.msg_type not in ("waterfall", "plan") else
         __import__("devkit.ui.stream", fromlist=["render_plan"]).render_plan(m.plan) if m.plan else "")
        for m in app.stream.messages))


def full_render(app):
    """渲染整个 stream（含 waterfall）为纯文本。"""
    from devkit.ui.waterfall import render_op
    from devkit.ui.stream import render_plan
    out = []
    for m in app.stream.messages:
        if m.op:
            out.append(render_op(m.op, is_cursor=False))
        elif m.plan:
            out.append(render_plan(m.plan))
        else:
            out.append(m.text)
    return strip_ansi("\n".join(out))


def main():
    print("=" * 60)
    print("集成测试：J1 关键路径 + 前缀 + Waterfall")
    print("=" * 60)

    app = DevKitApp()
    proj = os.path.join(tempfile.gettempdir(), "devkit_test_proj")
    import shutil
    if os.path.exists(proj):
        shutil.rmtree(proj)

    print("\n[1] /login")
    app.dispatch("/login alice@example.com")
    check(app.state.logged_in, "登录后 logged_in=True")
    check(app.state.account == "alice@example.com", "账号正确")

    print("\n[2] /new (quick mode)")
    app.dispatch(f"/new market-research-agent {proj} full")
    check(app.state.current_project == "market-research-agent", "当前项目设置正确")
    check(app.state.current_session is not None, "自动创建 session")
    check(os.path.exists(os.path.join(proj, "metadata.yaml")), "metadata.yaml 已创建")
    check(os.path.exists(os.path.join(proj, "trismind", "project.yaml")), "project.yaml 已创建")
    check(os.path.exists(os.path.join(proj, "trismind", "policy.yaml")), "policy.yaml 已创建")
    check(os.path.exists(os.path.join(proj, "trismind", "config.toml")), "config.toml 已创建")
    check(os.path.exists(os.path.join(proj, ".trismind", "tdc.yaml")), "tdc.yaml 已创建")
    check(os.path.exists(os.path.join(proj, "skills")), "full 模板创建 skills/")

    print("\n[3] /skill new")
    app.dispatch("/skill new research_planner")
    check(os.path.exists(os.path.join(proj, "skills", "research_planner", "SKILL.md")),
          "skill 目录骨架已创建")
    app.dispatch("/tool new web_search --kind http")
    check(os.path.exists(os.path.join(proj, "tools", "web_search", "tool.yaml")),
          "http tool 目录骨架已创建")
    app.dispatch("/prompt init system")
    check(os.path.exists(os.path.join(proj, "prompts", "system.md")), "L5 system prompt 文件已创建")

    print("\n[4] /doctor")
    app.dispatch("/doctor")
    txt = full_render(app)
    check("doctor.run" in txt, "doctor 执行")
    check("effective_policy" in txt and "registry_refs" in txt, "doctor 检查治理与引用")
    app.dispatch("/sync")
    check(os.path.exists(os.path.join(proj, "trismind", "generated", "agent.yaml")), "/sync 生成 generated agent.yaml")

    print('\n[5] /run --plan locked "test" (含 Waterfall + plan 块)')
    app.dispatch('/run --plan locked "AI 编程助手 竞品"')
    check(app.state.plan_control == "locked", "plan_control = locked")
    app.dispatch("Accept and execute")
    txt = full_render(app)
    check("Execution plan" in txt, "locked 档显示 plan 块")
    check("session_start" in txt, "Waterfall 含 session_start OP")
    check("skill_call" in txt, "Waterfall 含 skill_call OP")
    check("turn.completed" in txt, "Waterfall 含 turn.completed OP")
    ops = [m.op.op_type for m in app.stream.messages if m.op]
    check("turn.completed" in ops, "Waterfall 含 turn.completed OP")
    check("├─" in txt or "turn.completed" in txt, "Waterfall OP 已渲染")
    # 找到 skill_call OP 并展开验证树
    sk = next((m.op for m in app.stream.messages if m.op and m.op.op_type == "skill_call"), None)
    check(sk is not None, "存在 skill_call OP 对象")
    if sk:
        sk.expanded = True
        from devkit.ui.waterfall import render_op
        exp = strip_ansi(render_op(sk))
        check("├─ inputs" in exp, "skill_call 展开有 inputs 树")
        check("├─ related_ops (6)" in exp, "skill_call 展开有 related_ops 树")
        check("├─ outputs" in exp, "skill_call 展开有 outputs 树")

    print("\n[6] @ 文件引用")
    app.dispatch("@metadata.yaml")
    txt = full_render(app)
    check("file.reference" in txt, "@ 触发 file.reference")
    check("✓" in txt, "@metadata.yaml 存在标记")

    print("\n[7] ! bash")
    app.dispatch("! echo integration_ok")
    txt = full_render(app)
    check("integration_ok" in txt, "! bash 输出捕获")

    print("\n[8] # memo")
    app.dispatch("# 重点修复引用覆盖率")
    check("重点修复引用覆盖率" in app.state.session_memo, "# memo 写入 session")

    print("\n[9] /tool mcp add + auth")
    app.dispatch("/tool mcp add github")
    check(any(m["name"] == "github" for m in app.state.mcps), "github MCP 已安装")
    app.dispatch("/tool mcp auth github")
    gh = next(m for m in app.state.mcps if m["name"] == "github")
    check(gh.get("authenticated"), "github MCP 已鉴权")
    app.dispatch("/tool mcp reload github")
    check("mcp.reloaded" in full_render(app), "github MCP reload 可用")
    app.dispatch("/workspace init readonly")
    check(app.state.workspace_mode == "readonly", "workspace init readonly 生效")
    app.dispatch("/workspace list")
    txt = full_render(app)
    check("Workspaces" in txt and "readonly" in txt, "/workspace list 可用")

    print("\n[10] /submit + /review")
    # run 完成后重置 run_state（模拟用户在 run 完成后再 /submit）
    app.state.run_state = "idle"
    tool_path = os.path.join(proj, "tools", "web_search", "tool.yaml")
    with open(tool_path, encoding="utf-8") as f:
        tool_text = f.read()
    tool_text = tool_text.replace("allowed_hosts: []", "allowed_hosts:\n    - api.bing.microsoft.com")
    tool_text = tool_text.replace("methods: [GET]\n", "methods: [GET]\n  rate_limit:\n    requests_per_minute: 30\n")
    with open(tool_path, "w", encoding="utf-8") as f:
        f.write(tool_text)
    app.dispatch("/submit --bump patch --note test")
    check(app.state.current_version == "0.1.1", "版本 bump 到 0.1.1")
    check(app.state.review_status == "pending_review", "review 状态 pending")
    app.dispatch("/review")
    txt = full_render(app)
    check("review.status" in txt and "blocker" in txt, "review 显示反馈项")
    app.dispatch("/review --history")
    txt = full_render(app)
    check("review.history" in txt, "review history 可用")

    print("\n[11] 拼写纠错")
    app.dispatch("/sumbit")
    txt = full_render(app)
    check("Did you mean" in txt and "/submit" in txt, "拼写纠错提示 /submit")

    print('\n[12] /run --plan editable "test" + Start execution')
    app.dispatch('/run --plan editable "测试 editable"')
    check(app.state.run_state == "plan_review", "editable 档进入 plan_review 等待")
    app.dispatch("s")
    check("plan.not_approved" in full_render(app), "Start execution 前 s 被阻断")
    app.dispatch("Start execution")
    check(app.state.plan_phase == "approved", "Start execution 后计划确认")
    app.dispatch("c")
    check(app.state.run_state == "waiting_prompt", "c 后等待下一轮 prompt")

    print("\n[13] 多轮 prompt（Run 进行中追加文本）")
    before = app.state.run_turn
    app.dispatch("加一栏官网链接")
    check(app.state.run_turn > before, "纯文本作为追加 prompt 触发新 turn")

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
