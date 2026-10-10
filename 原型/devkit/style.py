"""ANSI 颜色与样式 + 色彩规范（§附录 C）。

终端 256/truecolor，回退 16 色。设计文档色值：
  绿 #34d399  成功 / valid command / INSERT mode
  蓝 #60a5fa  信息 / 当前焦点 / NORMAL mode
  黄 #fbbf24  警告 / unavailable / plan:editable
  橙 #fb923c  ctx 75-90%
  红 #f87171  错误 / offline / 不存在命令
  青 #22d3ee  section 标题
  灰 #94a3b8  meta / 弱化文字
"""

import os
import sys


def _supports_truecolor() -> bool:
    """检测终端是否支持 truecolor。"""
    ct = os.environ.get("COLORTERM", "")
    return "truecolor" in ct or "24bit" in ct


class Style:
    """ANSI 转义序列。"""
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    ITALIC = "\033[3m"
    UNDERLINE = "\033[4m"
    STRIKE = "\033[9m"  # 删除线（不可用命令）

    # 16 色前景
    BLACK = "\033[30m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    MAGENTA = "\033[35m"
    CYAN = "\033[36m"
    WHITE = "\033[37m"
    BRIGHT_BLACK = "\033[90m"  # 灰

    # 背景色
    BG_BLACK = "\033[40m"
    BG_RED = "\033[41m"
    BG_GREEN = "\033[42m"
    BG_YELLOW = "\033[43m"
    BG_BLUE = "\033[44m"
    BG_CYAN = "\033[46m"

    # 控制
    CLEAR_SCREEN = "\033[2J\033[H"
    CLEAR_LINE = "\033[2K"
    CLEAR_TO_END = "\033[0J"
    SAVE_CURSOR = "\033[s"
    RESTORE_CURSOR = "\033[u"
    HIDE_CURSOR = "\033[?25l"
    SHOW_CURSOR = "\033[?25h"
    MOVE_UP = "\033[1A"

    # 完成信号
    BELL = "\a"
    OSC9 = "\033]9;{msg}\007"  # 桌面通知（iTerm/Terminal）


def _truecolor(r: int, g: int, b: int) -> str:
    if _supports_truecolor():
        return f"\033[38;2;{r};{g};{b}m"
    return ""


class Color:
    """设计文档语义色（§附录 C），带 16 色回退。"""

    @staticmethod
    def green() -> str:
        return _truecolor(0x34, 0xd3, 0x99) or Style.GREEN

    @staticmethod
    def blue() -> str:
        return _truecolor(0x60, 0xa5, 0xfa) or Style.BLUE

    @staticmethod
    def yellow() -> str:
        return _truecolor(0xfb, 0xbf, 0x24) or Style.YELLOW

    @staticmethod
    def orange() -> str:
        return _truecolor(0xfb, 0x92, 0x3c) or Style.YELLOW

    @staticmethod
    def red() -> str:
        return _truecolor(0xf8, 0x71, 0x71) or Style.RED

    @staticmethod
    def cyan() -> str:
        return _truecolor(0x22, 0xd3, 0xee) or Style.CYAN

    @staticmethod
    def gray() -> str:
        return _truecolor(0x94, 0xa3, 0xb8) or Style.BRIGHT_BLACK

    @staticmethod
    def magenta() -> str:
        return _truecolor(0xc0, 0x84, 0xfc) or Style.MAGENTA

    # ---- 更丰富的点缀色（参考 Claude Code / Codex CLI 调色板）----
    @staticmethod
    def teal() -> str:          # 青绿：node / 次要强调
        return _truecolor(0x2d, 0xd4, 0xbf) or Style.CYAN

    @staticmethod
    def pink() -> str:          # 粉：交互面板标题
        return _truecolor(0xf4, 0x72, 0xb6) or Style.MAGENTA

    @staticmethod
    def lavender() -> str:      # 淡紫：workflow / 专项
        return _truecolor(0xa7, 0x8b, 0xfa) or Style.MAGENTA

    @staticmethod
    def amber() -> str:         # 琥珀：进行中 / 高亮
        return _truecolor(0xf5, 0x9e, 0x0b) or Style.YELLOW

    @staticmethod
    def sky() -> str:           # 天蓝：step 标题
        return _truecolor(0x38, 0xbd, 0xf8) or Style.BLUE

    @staticmethod
    def mint() -> str:          # 薄荷：成功强调
        return _truecolor(0x6e, 0xe7, 0xb7) or Style.GREEN


def ctx_color(pct: int) -> str:
    """ctx% 色彩阈值（§2.1 精确定义）。"""
    if pct <= 50:
        return Color.green()
    if pct <= 75:
        return Color.yellow()
    if pct <= 90:
        return Color.orange()
    return Color.red()


# 状态符号系统（§2.2）—— 仅这 8 个
SYM_OK = "✓"        # 成功
SYM_FAIL = "✗"      # 失败
SYM_WAIT = "⏸"      # 等待用户输入
SYM_RUNNING = "▸"   # 进行中 / 可展开
SYM_EXPANDED = "▾"  # 已展开
SYM_WARN = "⚠"      # 警告
SYM_BLOCKED = "⏳"   # 长时阻塞 >2s
SYM_LOCK = "🔒"     # 权限拦截


def status_symbol_color(symbol: str) -> str:
    """状态符号对应的色彩。"""
    return {
        SYM_OK: Color.green(),
        SYM_FAIL: Color.red(),
        SYM_WAIT: Color.yellow(),
        SYM_RUNNING: Color.blue(),
        SYM_EXPANDED: Color.blue(),
        SYM_WARN: Color.yellow(),
        SYM_BLOCKED: Color.orange(),
        SYM_LOCK: Color.yellow(),
    }.get(symbol, "")


def strip_ansi(text: str) -> str:
    """去除 ANSI 转义序列（用于计算可见宽度 / 测试断言）。"""
    import re
    return re.sub(r"\033\[[0-9;]*[a-zA-Z]|\033\][0-9];[^\007]*\007", "", text)


def visible_width(text: str) -> int:
    """计算字符串的终端可见宽度（CJK 宽字符算 2）。"""
    import unicodedata
    text = strip_ansi(text)
    width = 0
    for ch in text:
        if unicodedata.east_asian_width(ch) in ("F", "W"):
            width += 2
        else:
            width += 1
    return width
