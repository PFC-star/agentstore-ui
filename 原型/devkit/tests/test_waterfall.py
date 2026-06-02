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
    check("├─ sub_ops (6)" in out, "有 sub_ops (6) section")
    check("├─ outputs" in out, "有 outputs section")
    check("└─ trace_ref" in out, "最后一项用 └─ 收尾")
    check("tool.web_search" in out, "sub_ops 包含 tool.web_search")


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
    check("bing.microsoft.com" in out, "包含 endpoint 内容")


def test_mcp_call_error():
    print("\n[TEST] mcp_call 错误态（折叠也显示 fix_hint）")
    op = op_builders.build_mcp_call(failed=True)
    out = strip_ansi(render_op(op))
    show("mcp_call error collapsed", render_op(op))

    check("✗ mcp_call" in out, "显示 ✗ 失败符号")
    check("CONNECTION_REQUIRED" in out, "折叠态显示 fix_hint 根因")
    check("/mcp auth github" in out, "折叠态显示修复建议")


def test_prompt_rendered_expanded():
    print("\n[TEST] prompt_rendered 展开态")
    op = op_builders.build_prompt_rendered()
    op.expanded = True
    out = strip_ansi(render_op(op))
    show("prompt_rendered expanded", render_op(op))

    check("├─ layers" in out, "有 layers section")
    check("│  ├─ system" in out, "layers 下有 system")
    check("├─ total_tokens" in out, "有 total_tokens")
    check("└─ render_time" in out, "└─ render_time 收尾")


def test_file_write_expanded():
    print("\n[TEST] file_write 展开态（含 preview）")
    op = op_builders.build_file_write()
    op.expanded = True
    out = strip_ansi(render_op(op))
    show("file_write expanded", render_op(op))

    check("├─ path" in out, "有 path")
    check("├─ preview (first 5 lines)" in out, "有 preview section")
    check("竞品对照表" in out, "preview 包含文件内容")


def test_user_interaction():
    print("\n[TEST] user_interaction 等待态")
    op = op_builders.build_user_interaction()
    out = strip_ansi(render_op(op))
    show("user_interaction collapsed", render_op(op))
    check("⏸ user_interaction" in out, "显示 ⏸ 等待符号")
    check("[y] Allow once" in out, "折叠态显示选项提示")

    op.expanded = True
    out2 = strip_ansi(render_op(op))
    check("├─ options" in out2, "展开有 options section")
    check("│  ├─ y" in out2, "options 下有 y/n/a/d")


def main():
    print("=" * 60)
    print("Waterfall 树状渲染测试（§13.1）")
    print("=" * 60)

    test_skill_call_collapsed()
    test_skill_call_expanded()
    test_tool_call_expanded()
    test_mcp_call_error()
    test_prompt_rendered_expanded()
    test_file_write_expanded()
    test_user_interaction()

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
