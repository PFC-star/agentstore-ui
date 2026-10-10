"""Headless PTY 测试：终端 raw 模式必须把 Ctrl+O(\x0f)/Ctrl+S(\x13) 传给应用。

doc 16 修复：macOS 下 IEXTEN 会把 Ctrl+O(VDISCARD) 当"丢弃输出"截走，
IXON 会把 Ctrl+S/Ctrl+Q 当流控截走——TerminalInput.__enter__ 必须关掉它们，
否则 Ctrl+O 运行详情页在真实终端里永远收不到按键（headless 测试查不出）。

运行：./venv/bin/python -m devkit.tests.test_terminal_ctrl_keys
"""

import os
import pty
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from devkit.input.terminal import TerminalInput

_fails = []


def check(cond, msg):
    if cond:
        print(f"  ✓ {msg}")
    else:
        print(f"  ✗ FAIL: {msg}")
        _fails.append(msg)


def _roundtrip(send_bytes: bytes, n_keys: int) -> bytes:
    """在 PTY 里用 TerminalInput 读 n_keys 个键，返回拼接的原始字节。"""
    master, slave = pty.openpty()
    pid = os.fork()
    if pid == 0:
        os.close(master)
        ti = TerminalInput(os.fdopen(slave, "rb", buffering=0))
        ti.fd = slave
        with ti:
            keys = [ti.readkey() for _ in range(n_keys)]
            os.write(slave, b"R:" + "".join(keys).encode("latin-1"))
        os._exit(0)
    os.close(slave)
    time.sleep(0.2)
    os.write(master, send_bytes)
    time.sleep(0.3)
    out = os.read(master, 200)
    os.waitpid(pid, 0)
    return out


def test_ctrl_o_delivered():
    print("\n[TEST] Ctrl+O (\\x0f) 在 raw 模式下送达应用（IEXTEN 已关）")
    out = _roundtrip(b"\x0f", 1)
    check(b"R:\x0f" in out, "TerminalInput 收到 Ctrl+O（详情页按键不再被 VDISCARD 截走）")


def test_ctrl_s_and_normal_delivered():
    print("\n[TEST] Ctrl+S (\\x13) + 普通键 一并送达（IXON 已关）")
    out = _roundtrip(b"\x13a", 2)
    check(b"R:\x13a" in out, "Ctrl+S 与普通键都送达（不被流控截走）")


def main():
    print("=" * 60)
    print("终端 raw 模式 Ctrl 键送达测试（doc 16）")
    print("=" * 60)
    test_ctrl_o_delivered()
    test_ctrl_s_and_normal_delivered()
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
