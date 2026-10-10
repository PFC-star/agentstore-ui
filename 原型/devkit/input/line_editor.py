"""逐字符行编辑器（替换 INSERT 模式的 input()）。

设计为纯状态机以便 headless 测试：
  EditorState 持有 buffer / cursor
  process_key(state, key) -> Action   纯函数，不做 IO
真实运行时由 readchar 喂 key，外层根据 Action 决定行为。

这是支撑实时补全、前缀检测、行内高亮的基础。
"""

from dataclasses import dataclass, field
import re
from typing import Optional


# ---- 按键常量（与 readchar.key 对齐，但不依赖它，便于测试）----
KEY_ENTER = "\r"
KEY_TAB = "\t"
KEY_SHIFT_TAB = "SHIFT_TAB"
KEY_SHIFT_ENTER = "SHIFT_ENTER"
KEY_SHIFT_UP = "SHIFT_UP"
KEY_SHIFT_DOWN = "SHIFT_DOWN"
KEY_F5 = "F5"
KEY_F9 = "F9"
KEY_F10 = "F10"
KEY_F11 = "F11"
KEY_F12 = "F12"
KEY_SHIFT_F5 = "SHIFT_F5"
KEY_ALT_ENTER = "ALT_ENTER"       # doc 14 I5：展开光标所在层级（Mac Option+Enter）
KEY_ESC = "\x1b"
KEY_BACKSPACE = "\x7f"
KEY_CTRL_C = "\x03"
KEY_CTRL_D = "\x04"
KEY_CTRL_N = "\x0e"
KEY_CTRL_P = "\x10"
KEY_CTRL_U = "\x15"   # 清空到行首
KEY_CTRL_A = "\x01"   # 行首
KEY_CTRL_E = "\x05"   # 行尾
KEY_CTRL_W = "\x17"   # 删除上一个单词（新增）
KEY_CTRL_L = "\x0c"   # 清屏重绘（新增）
KEY_LEFT = "LEFT"
KEY_RIGHT = "RIGHT"
KEY_UP = "UP"
KEY_DOWN = "DOWN"
KEY_PAGE_UP = "PAGE_UP"
KEY_PAGE_DOWN = "PAGE_DOWN"
KEY_WHEEL_UP = "WHEEL_UP"
KEY_WHEEL_DOWN = "WHEEL_DOWN"
KEY_MOUSE = "MOUSE"

_SGR_MOUSE_RE = re.compile(r"^\x1b\[<(\d+);(\d+);(\d+)[Mm]$")


@dataclass
class EditorState:
    buffer: str = ""
    cursor: int = 0          # 光标在 buffer 中的位置（0..len）
    # Esc 双击检测
    last_esc_time: float = 0.0


@dataclass
class Action:
    """process_key 的返回：告诉外层发生了什么。"""
    kind: str                # see below
    text: str = ""           # submit 时的内容
    # kind 取值：
    #   none          仅更新了 buffer/cursor，重绘即可
    #   submit        用户按 Enter，text=当前 buffer
    #   complete      用户按 Tab，请求补全
    #   nav_up        补全下拉上移 / 历史上翻
    #   nav_down      补全下拉下移
    #   cancel        Esc（单击）：清空输入或关闭补全
    #   to_normal     Esc（输入已空）：切到 NORMAL 模式
    #   recall        Esc Esc：倒回上一条用户消息
    #   interrupt     Ctrl+C
    #   eof           Ctrl+D（buffer 空时）
    #   clear_screen  Ctrl+L：清屏重绘


def process_key(state: EditorState, key: str, now: float = 0.0,
                completion_open: bool = False) -> Action:
    """处理一个按键，原地修改 state，返回 Action。

    completion_open: 补全下拉是否展开（影响 Esc / Tab / 方向键语义）。
    """
    b = state.buffer
    c = state.cursor

    # ---- 提交 ----
    if key in (KEY_ENTER, "\n"):
        return Action(kind="submit", text=b)

    # ---- Tab：补全 ----
    if key == KEY_TAB:
        return Action(kind="complete")

    # ---- Esc ----
    if key == KEY_ESC:
        if completion_open:
            return Action(kind="cancel")  # 关补全
        if b == "":
            # 已空：双击检测
            if now and (now - state.last_esc_time) < 0.4:
                state.last_esc_time = 0.0
                return Action(kind="recall")
            state.last_esc_time = now
            return Action(kind="to_normal")
        # 非空：清空输入
        state.buffer = ""
        state.cursor = 0
        return Action(kind="cancel")

    # ---- Ctrl+C / Ctrl+D / Ctrl+L ----
    if key == KEY_CTRL_C:
        return Action(kind="interrupt")
    if key == KEY_CTRL_D:
        if b == "":
            return Action(kind="eof")
        # 非空：删除光标处字符（Emacs delete-forward）
        if c < len(b):
            state.buffer = b[:c] + b[c + 1:]
        return Action(kind="none")
    if key == KEY_CTRL_L:
        return Action(kind="clear_screen")

    # ---- 补全导航 / 历史 ----
    if key in (KEY_UP, KEY_CTRL_P):
        return Action(kind="nav_up")
    if key in (KEY_DOWN, KEY_CTRL_N):
        return Action(kind="nav_down")
    if key == KEY_PAGE_UP:
        return Action(kind="scroll_up")
    if key == KEY_PAGE_DOWN:
        return Action(kind="scroll_down")
    if key == KEY_WHEEL_UP:
        return Action(kind="wheel_up")
    if key == KEY_WHEEL_DOWN:
        return Action(kind="wheel_down")
    if key == KEY_MOUSE:
        return Action(kind="none")

    # ---- 光标移动 ----
    if key == KEY_LEFT:
        state.cursor = max(0, c - 1)
        return Action(kind="none")
    if key == KEY_RIGHT:
        state.cursor = min(len(b), c + 1)
        return Action(kind="none")
    if key == KEY_CTRL_A:
        state.cursor = 0
        return Action(kind="none")
    if key == KEY_CTRL_E:
        state.cursor = len(b)
        return Action(kind="none")

    # ---- 删除 ----
    if key == KEY_BACKSPACE:
        if c > 0:
            state.buffer = b[:c - 1] + b[c:]
            state.cursor = c - 1
        return Action(kind="none")
    if key == KEY_CTRL_U:
        # 清空到行首
        state.buffer = b[c:]
        state.cursor = 0
        return Action(kind="none")
    if key == KEY_CTRL_W:
        # 删除光标前一个单词（word = 非空白字符序列）
        if c > 0:
            # 先跳过光标前的空白
            i = c - 1
            while i > 0 and b[i] == " ":
                i -= 1
            # 再跳过单词字符
            while i > 0 and b[i - 1] != " ":
                i -= 1
            state.buffer = b[:i] + b[c:]
            state.cursor = i
        return Action(kind="none")

    # ---- 普通可打印字符 ----
    if len(key) == 1 and (key.isprintable() or ord(key) >= 0x20):
        state.buffer = b[:c] + key + b[c:]
        state.cursor = c + 1
        return Action(kind="none")
    # 多字节（中文输入等）
    if len(key) > 1 and key not in (KEY_LEFT, KEY_RIGHT, KEY_UP, KEY_DOWN):
        if all(ch.isprintable() for ch in key):
            state.buffer = b[:c] + key + b[c:]
            state.cursor = c + len(key)
            return Action(kind="none")

    return Action(kind="none")


def set_text(state: EditorState, text: str):
    """设置 buffer 内容（补全确认 / 历史回填用）。"""
    state.buffer = text
    state.cursor = len(text)


# ---- readchar 适配层（真实运行时用）----
def normalize_readchar_key(key: str) -> str:
    """把 readchar.readkey() 的返回归一化为本模块的按键常量。"""
    match = _SGR_MOUSE_RE.match(key)
    if match:
        button = int(match.group(1))
        masked = button & 0x43
        if masked == 0x40:
            return KEY_WHEEL_UP
        if masked == 0x41:
            return KEY_WHEEL_DOWN
        return KEY_MOUSE
    if len(key) == 6 and key.startswith("\x1b[M"):
        button = ord(key[3]) - 32
        masked = button & 0x43
        if masked == 0x40:
            return KEY_WHEEL_UP
        if masked == 0x41:
            return KEY_WHEEL_DOWN
        return KEY_MOUSE
    # doc 14 I5：Shift+Enter / Option(Alt)+Enter（终端相关的转义序列）
    # CSI-u 形式（现代终端）：Shift+Enter = ESC[13;2u，Alt+Enter = ESC[13;3u
    if key in ("\x1b[13;2u", "\x1b[27;2;13~"):
        return KEY_SHIFT_ENTER
    if key in ("\x1b[13;3u", "\x1b\r", "\x1b\n"):
        return KEY_ALT_ENTER
    # Shift+Up / Shift+Down（按轮次跳转）— CSI-u 和 xterm 两种格式
    if key in ("\x1b[1;2A", "\x1b[A;2", "\x1b[27;2;65~"):
        return KEY_SHIFT_UP
    if key in ("\x1b[1;2B", "\x1b[B;2", "\x1b[27;2;66~"):
        return KEY_SHIFT_DOWN
    # F-keys — M7 workflow debug
    if key == "\x1b[15~": return KEY_F5
    if key == "\x1b[20~": return KEY_F9
    if key == "\x1b[21~": return KEY_F10
    if key == "\x1b[23~": return KEY_F11
    if key in ("\x1b[24~", "\x1b[24;2~"): return KEY_F12
    if key in ("\x1b[15;2~", "\x1b[28~"): return KEY_SHIFT_F5
    # 多种 ESC 变体检测（不同终端返回不同）
    if key == "\x1b" or (len(key) == 1 and ord(key) == 27):
        return KEY_ESC
    # Ctrl+W / Ctrl+L — raw bytes, pass through directly (already correct)
    if key == "\x17":
        return KEY_CTRL_W
    if key == "\x0c":
        return KEY_CTRL_L
    try:
        import readchar
        rk = readchar.key
        mapping = {
            rk.UP: KEY_UP, rk.DOWN: KEY_DOWN,
            rk.LEFT: KEY_LEFT, rk.RIGHT: KEY_RIGHT,
            rk.ENTER: KEY_ENTER, rk.BACKSPACE: KEY_BACKSPACE,
            rk.ESC: KEY_ESC, rk.TAB: KEY_TAB,
            rk.CTRL_C: KEY_CTRL_C, rk.CTRL_D: KEY_CTRL_D,
        }
        shift_tab = getattr(rk, "SHIFT_TAB", None)
        if shift_tab:
            mapping[shift_tab] = KEY_SHIFT_TAB
        page_up = getattr(rk, "PAGE_UP", None)
        page_down = getattr(rk, "PAGE_DOWN", None)
        if page_up:
            mapping[page_up] = KEY_PAGE_UP
        if page_down:
            mapping[page_down] = KEY_PAGE_DOWN
        if key in mapping:
            return mapping[key]
    except Exception:
        pass
    return key
