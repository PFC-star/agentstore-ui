"""Headless 测试：Waterfall 树状渲染（§13.1）。

不需要 TTY，直接调用纯函数渲染，strip ANSI 后断言树结构。
运行：./venv/bin/python -m devkit.tests.test_waterfall
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from devkit.style import strip_ansi
from devkit.ui.waterfall import render_op
from devkit import op_builders


_fails = []


def check(cond, msg):
    if cond:
        print(f"  ✓ {msg}")
    else:
        print(f"  ✗ FAIL: {msg}")
        _fails.append(msg)


def show(title, text):
    print(f"\n--- {title} ---")
    print(strip_ansi(text))


def test_skill_call_expanded():
    print("\n[TEST] skill_call 展开态树状结构")
    op = op_builders.build_skill_call()
    op.expanded = True
    out = strip_ansi(render_op(op))
    show("skill_call expanded", render_op(op))

    check("▾ skill_call" in out, "首行显示 ▾ 展开三角")
    check("├─ inputs" in out, "有 ├─ inputs section")
    check("│  ├─ industry" in out, "inputs 下有 │  ├─ industry 嵌套")
    check("├─ related_ops (6)" in out, "有 related_ops (6) section")
    check("tool.web_search" in out and "tool.url_fetcher" in out, "related_ops 含工具调用摘要")
    check("├─ outputs" in out, "有 outputs section")
    check("└─ trace_ref" in out, "最后一项用 └─ 收尾")


def test_skill_call_collapsed():
    print("\n[TEST] skill_call 折叠态")
    op = op_builders.build_skill_call()
    out = strip_ansi(render_op(op))
    show("skill_call collapsed", render_op(op))

    check("✓ skill_call" in out, "折叠态符号位显示状态符号 ✓")
    check("research_planner" in out, "显示 summary research_planner")
    check("1.8s" in out, "显示 duration 1.8s")
    check("├─" not in out, "折叠态不显示树状内容")


def test_tool_call_expanded():
    print("\n[TEST] tool_call 展开态")
    op = op_builders.build_tool_call()
    op.expanded = True
    out = strip_ansi(render_op(op))
    show("tool_call expanded", render_op(op))

    check("├─ request" in out, "有 request section")
    check("│  ├─ endpoint" in out, "request 下有 endpoint")
    check("├─ response" in out, "有 response section")
    check("├─ side_effects" in out, "有 side_effects section")
    check("network" in out and "cost" in out, "side_effects 含 network/cost")
    check("bing.microsoft.com" in out, "包含 endpoint 内容")


def test_mcp_tool_call_error():
    print("\n[TEST] MCP tool_call 错误态（折叠也显示 fix_hint）")
    op = op_builders.build_mcp_tool_call(failed=True)
    out = strip_ansi(render_op(op))
    show("mcp tool_call error collapsed", render_op(op))

    check("✗ tool.mcp.github.create_issue" in out, "显示 ✗ 失败符号")
    check("CONNECTION_REQUIRED" in out, "折叠态显示 fix_hint 根因")
    check("/tool mcp auth github" in out, "折叠态显示修复建议")


def test_prompt_rendered_expanded():
    print("\n[TEST] prompt_rendered 展开态")
    op = op_builders.build_prompt_rendered()
    op.expanded = True
    out = strip_ansi(render_op(op))
    show("prompt_rendered expanded", render_op(op))

    check("├─ layers" in out, "有 layers section")
    check("│  ├─ L1 system" in out, "layers 下有 L1 system")
    check("├─ total_tokens" in out, "有 total_tokens")
    check("└─ trace_ref" in out, "└─ trace_ref 收尾")


def test_file_write_expanded():
    print("\n[TEST] file_write 展开态（含 preview）")
    op = op_builders.build_file_write()
    op.expanded = True
    out = strip_ansi(render_op(op))
    show("file_write expanded", render_op(op))

    check("├─ path" in out, "有 path")
    check("├─ preview (first 5 lines)" in out, "有 preview section")
    check("竞品对照表" in out, "preview 包含文件内容")


def test_approval_required():
    print("\n[TEST] approval.required 等待态")
    op = op_builders.build_approval_required()
    out = strip_ansi(render_op(op))
    show("approval.required collapsed", render_op(op))
    check("⏸ approval.required" in out, "显示 ⏸ 等待符号")
    check("[y] Allow once" in out, "折叠态显示选项提示")

    op.expanded = True
    out2 = strip_ansi(render_op(op))
    check("├─ options" in out2, "展开有 options section")
    check("│  ├─ y" in out2, "options 下有 y/n/a/t/d")


def test_approval_resolved_variants():
    print("\n[TEST] approval.resolved 多分支")
    allow = op_builders.build_approval_resolved(choice="y", scope="once")
    allow.expanded = True
    out = strip_ansi(render_op(allow))
    show("permission allow once", render_op(allow))
    check("approval.resolved" in out, "有 approval.resolved")
    check("allow_once" in out, "y 分支记录 allow_once")
    check("once" in out, "y 分支 scope=once")

    deny = op_builders.build_approval_resolved(choice="n", scope="none")
    deny.expanded = True
    out2 = strip_ansi(render_op(deny))
    check(deny.symbol == "✗" and "approval.resolved" in out2, "n 分支为失败 OP")
    check("denied" in out2 and "deny" in out2, "n 分支记录拒绝")


def test_result_run_end():
    print("\n[TEST] result run_end 展开态")
    resp = op_builders.build_result_run_end()
    resp.expanded = True
    out = strip_ansi(render_op(resp))
    show("result run_end expanded", render_op(resp))
    check("run_end" in out, "结果由 run_end 承载")
    check("final answer:" in out, "折叠/展开含最终返回摘要")
    check("├─ message" in out, "有 message")
    check("├─ artifacts (3)" in out, "有 artifacts")
    check("└─ trace_ref" in out, "有 trace_ref")

    end = op_builders.build_run_end()
    end.expanded = True
    out2 = strip_ansi(render_op(end))
    check("├─ session_state" in out2, "run_end 有 session_state")
    check("├─ budget" in out2, "run_end 有 budget")
    check("termination_reason" in out2, "run_end 有 termination_reason")
    check("├─ artifacts (3)" in out2, "run_end 有 artifacts")
    check("├─ suggested" in out2, "run_end 有 suggested")

    fail = op_builders.build_run_end(failed=True)
    fail.expanded = True
    out3 = strip_ansi(render_op(fail))
    check(fail.symbol == "✗" and "run_end" in out3, "失败 run_end 为 ✗")
    check("errors (2)" in out3 and "USER_DENIED" in out3, "失败 run_end 有错误列表")


def main():
    print("=" * 60)
    print("Waterfall 树状渲染测试（§13.1）")
    print("=" * 60)

    test_skill_call_collapsed()
    test_skill_call_expanded()
    test_tool_call_expanded()
    test_mcp_tool_call_error()
    test_prompt_rendered_expanded()
    test_file_write_expanded()
    test_approval_required()
    test_approval_resolved_variants()
    test_result_run_end()

    print("\n" + "=" * 60)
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
