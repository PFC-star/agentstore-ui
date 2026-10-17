"""Headless 测试：行编辑器 + 前缀 + 补全（§3.3 / §5）。

运行：./venv/bin/python -m devkit.tests.test_input
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from devkit.input import line_editor as le
from devkit.input import prefixes as px
from devkit.ui import completion as comp
from devkit.style import strip_ansi

_fails = []


def check(cond, msg):
    if cond:
        print(f"  ✓ {msg}")
    else:
        print(f"  ✗ FAIL: {msg}")
        _fails.append(msg)


def feed(text):
    """把字符串逐字符喂给编辑器，返回最终 state。"""
    st = le.EditorState()
    for ch in text:
        le.process_key(st, ch)
    return st


def test_line_editor_typing():
    print("\n[TEST] 行编辑器：逐字符输入")
    st = feed("/submit")
    check(st.buffer == "/submit", f"输入累积正确: {st.buffer!r}")
    check(st.cursor == 7, "光标在末尾")


def test_line_editor_backspace():
    print("\n[TEST] 行编辑器：退格")
    st = feed("/submitX")
    le.process_key(st, le.KEY_BACKSPACE)
    check(st.buffer == "/submit", f"退格删除末字符: {st.buffer!r}")


def test_line_editor_cursor_insert():
    print("\n[TEST] 行编辑器：光标中插")
    st = feed("/submt")
    le.process_key(st, le.KEY_LEFT)  # 光标到 t 前
    le.process_key(st, "i")          # 插入 i
    check(st.buffer == "/submit", f"中插正确: {st.buffer!r}")


def test_line_editor_enter():
    print("\n[TEST] 行编辑器：Enter 提交")
    st = feed("/run")
    act = le.process_key(st, le.KEY_ENTER)
    check(act.kind == "submit", "Enter 返回 submit")
    check(act.text == "/run", "submit 带 buffer 内容")


def test_line_editor_esc_to_normal():
    print("\n[TEST] 行编辑器：Esc 空输入切 NORMAL")
    st = le.EditorState()
    act = le.process_key(st, le.KEY_ESC)
    check(act.kind == "to_normal", "空输入 Esc → to_normal")


def test_line_editor_esc_clear():
    print("\n[TEST] 行编辑器：Esc 非空清输入")
    st = feed("hello")
    act = le.process_key(st, le.KEY_ESC)
    check(act.kind == "cancel", "非空 Esc → cancel")
    check(st.buffer == "", "buffer 已清空")


def test_line_editor_esc_esc_recall():
    print("\n[TEST] 行编辑器：Esc Esc 倒回")
    st = le.EditorState()
    le.process_key(st, le.KEY_ESC, now=1.0)        # 第一次
    act = le.process_key(st, le.KEY_ESC, now=1.2)  # 0.4s 内第二次
    check(act.kind == "recall", "Esc Esc → recall")


def test_line_editor_ctrl():
    print("\n[TEST] 行编辑器：Ctrl+C / Ctrl+D")
    st = feed("abc")
    check(le.process_key(st, le.KEY_CTRL_C).kind == "interrupt", "Ctrl+C → interrupt")
    st2 = le.EditorState()
    check(le.process_key(st2, le.KEY_CTRL_D).kind == "eof", "空 Ctrl+D → eof")


def test_prefix_detect():
    print("\n[TEST] 前缀识别")
    check(px.detect_prefix("/run") == "slash", "/ → slash")
    check(px.detect_prefix("@file") == "at", "@ → at")
    check(px.detect_prefix("! ls") == "bang", "! → bang")
    check(px.detect_prefix("# memo") == "hash", "# → hash")
    check(px.detect_prefix("加一栏") == "text", "中文 → text")
    check(px.detect_prefix("") == "empty", "空 → empty")


def test_at_references():
    print("\n[TEST] @ 引用提取")
    refs = px.extract_at_references("/run @workspace/input/brief.pdf 帮我整理 @metadata.yaml")
    check("workspace/input/brief.pdf" in refs, "提取第一个 @ 引用")
    check("metadata.yaml" in refs, "提取第二个 @ 引用")


def test_at_completion():
    print("\n[TEST] @ 文件补全")
    # 用 devkit 包目录做基准
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    comps = px.complete_at_file("", root)
    names = [c.text for c in comps]
    check(any("models.py" in n for n in names), f"补全包含 models.py: {names[:3]}")
    check(any(c.kind == "file" for c in comps), "补全项 kind=file")


def test_bash_run():
    print("\n[TEST] ! bash 执行")
    rc, out, err = px.run_bash("echo devkit_test")
    check(rc == 0, "echo 返回 0")
    check("devkit_test" in out, "捕获 stdout")


def test_fuzzy_match():
    print("\n[TEST] 模糊匹配")
    m, s = comp.fuzzy_match("su", "submit")
    check(m and s >= 100, f"su→submit 前缀高分: {s}")
    m2, s2 = comp.fuzzy_match("sb", "submit")
    check(m2, "sb→submit 分散匹配命中")
    m3, _ = comp.fuzzy_match("xyz", "submit")
    check(not m3, "xyz→submit 不匹配")


def test_levenshtein_correction():
    print("\n[TEST] 拼写纠错")
    reg = comp.CommandRegistry()
    suggestion = reg.did_you_mean("/sumbit")
    check(suggestion == "/submit", f"/sumbit → /submit (got {suggestion})")


def test_command_suggest():
    print("\n[TEST] 命令补全排序")
    reg = comp.CommandRegistry()
    sugg = reg.suggest("/su")
    texts = [c.text for c in sugg]
    check("/submit" in texts, f"/su 补全含 /submit: {texts}")
    check(sugg[0].score >= 80, "首项高分")


def test_unavailable_marking():
    print("\n[TEST] 上下文不可用命令不出现在补全")
    def avail(cmd):
        if cmd == "submit":
            return False, "offline"
        return True, ""
    reg = comp.CommandRegistry(avail)
    sugg = reg.suggest("/su")
    texts = [c.text for c in sugg]
    check("/submit" not in texts, f"/submit 不出现在不可用补全: {texts}")
    check(reg.suggest("/submit --") == [], "不可用命令不显示参数候选")


def test_workspace_params_are_scope_current():
    print("\n[TEST] workspace 参数补全符合 §23")
    reg = comp.CommandRegistry()
    texts = [c.text for c in reg.suggest("/workspace ")]
    check("snapshot <message>" in texts and "prune-missing" in texts, "包含 snapshot/prune-missing")
    check("archive <id>" not in texts and "clean <id>" not in texts and "reset <id>" not in texts,
          "不再补全 archive/clean/reset")


def test_dropdown_render():
    print("\n[TEST] 下拉框渲染")
    reg = comp.CommandRegistry()
    sugg = reg.suggest("/su")
    out = comp.render_dropdown(sugg, 0)
    plain = strip_ansi(out)
    print(plain)
    check("┌" in plain and "└" in plain, "有边框")
    check("▸" in plain, "选中项有 ▸ 标记")


def main():
    print("=" * 60)
    print("行编辑器 + 前缀 + 补全测试（§3.3 / §5）")
    print("=" * 60)

    test_line_editor_typing()
    test_line_editor_backspace()
    test_line_editor_cursor_insert()
    test_line_editor_enter()
    test_line_editor_esc_to_normal()
    test_line_editor_esc_clear()
    test_line_editor_esc_esc_recall()
    test_line_editor_ctrl()
    test_prefix_detect()
    test_at_references()
    test_at_completion()
    test_bash_run()
    test_fuzzy_match()
    test_levenshtein_correction()
    test_command_suggest()
    test_unavailable_marking()
    test_workspace_params_are_scope_current()
    test_dropdown_render()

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
