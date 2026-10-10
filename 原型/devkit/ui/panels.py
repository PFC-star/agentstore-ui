"""共享交互面板渲染原语（精修）。

左竖线轻卡片：accent 色竖线 + 标题，下方 body，底部 dim hint。
不封闭盒子，省纵向空间、更现代（对齐 Claude Code 观感）。所有 footer 交互面板
（new 向导 / open·mode picker / exit / 对象向导）统一走 render_card，保证
标题色/游标符/hint 文案/留白节奏一致。
"""

from typing import List, Sequence, Tuple, Optional
from ..style import Style, Color, visible_width


BAR = "▎"  # 左竖线（U+258E，偏细，视觉轻）


def render_card(title: str,
                body_lines: Sequence[str],
                hint: str = "",
                *,
                accent: str = None,
                subtitle: str = "") -> List[str]:
    """渲染一张左竖线轻卡片。

    title    卡片标题（accent 色加粗）
    subtitle 标题同行的次要说明（dim，可空）
    body_lines 卡片正文（已上色的行；本函数只加左竖线缩进）
    hint     底部操作提示（dim）
    accent   竖线/标题强调色（默认 sky）
    返回：物理行列表（含 ANSI）。
    """
    accent = accent or Color.sky()
    bar = f"{accent}{BAR}{Style.RESET}"
    lines: List[str] = []
    head = f"{bar} {accent}{Style.BOLD}{title}{Style.RESET}"
    if subtitle:
        head += f"  {Style.DIM}{subtitle}{Style.RESET}"
    lines.append(head)
    lines.append(f"{bar}")
    for bl in body_lines:
        lines.append(f"{bar}  {bl}")
    if hint:
        lines.append(f"{bar}")
        lines.append(f"{bar}  {Style.DIM}{hint}{Style.RESET}")
    return lines


def option_row(label: str, desc: str = "", *, selected: bool = False,
               accent: str = None, tag: str = "", label_width: int = 12) -> str:
    """统一的单选项行：● 选中 / ○ 未选，选中行加粗 + accent，desc 左对齐。

    label   选项名（按 label_width 右侧补空格，使多行 desc 对齐）
    desc    右侧灰色说明
    selected 是否当前光标项
    tag     选项名后的小标（如"(当前)"）
    """
    accent = accent or Color.green()
    pad = max(1, label_width - visible_width(label) - visible_width(tag) - (1 if tag else 0))
    if selected:
        marker = f"{accent}●{Style.RESET}"
        name = f"{Style.BOLD}{label}{Style.RESET}"
    else:
        marker = f"{Color.gray()}○{Style.RESET}"
        name = f"{Style.DIM}{label}{Style.RESET}"
    tag_col = f" {Style.DIM}{tag}{Style.RESET}" if tag else ""
    desc_col = f"{' ' * pad}{Style.DIM}{desc}{Style.RESET}" if desc else ""
    return f"{marker} {name}{tag_col}{desc_col}"


def field_row(key: str, value: str, *, key_width: int = 10) -> str:
    """已确认信息回显行：dim key + value。"""
    pad = max(1, key_width - visible_width(key))
    return f"{Style.DIM}{key}{Style.RESET}{' ' * pad}{value}"


def input_row(label: str, typed: str, *, accent: str = None) -> str:
    """输入型字段行：accent label ▸ 已输入文字 + 光标块。"""
    accent = accent or Color.green()
    return f"{accent}{label}{Style.RESET} {Color.gray()}▸{Style.RESET} {typed}{Style.BG_GREEN} {Style.RESET}"


# 语义 accent 速记
def accent_info() -> str:
    return Color.sky()

def accent_success() -> str:
    return Color.mint()

def accent_danger() -> str:
    return Color.red()

def accent_warn() -> str:
    return Color.amber()

def accent_special() -> str:
    return Color.lavender()
