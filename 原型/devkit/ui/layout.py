"""Terminal-size-aware fullscreen frame composition.

The compositor is deliberately independent from DevKitApp.  It receives already
rendered rows, allocates fixed top/bottom regions, and gives every remaining row
to the scrollable content viewport.
"""

from dataclasses import dataclass
import re
from typing import List, Optional, Sequence

from ..style import Style, visible_width


_ANSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07]*(?:\x07|\x1b\\)")


@dataclass(frozen=True)
class ScreenFrame:
    lines: List[str]
    content_lines: List[str]
    content_start: int
    content_end: int
    cursor_row: int
    cursor_col: int
    hide_cursor: bool = False


def fit_line(text: str, width: int) -> str:
    """Clip one ANSI-styled line to a terminal width without splitting escapes."""
    if width <= 0:
        return ""
    text = str(text).replace("\r", "").expandtabs(4)
    out: List[str] = []
    used = 0
    pos = 0
    clipped = False
    for match in _ANSI_RE.finditer(text):
        segment = text[pos:match.start()]
        taken, segment_clipped, segment_width = _take_visible(segment, width - used)
        out.append(taken)
        used += segment_width
        if segment_clipped or used >= width:
            clipped = match.end() < len(text) or segment_clipped
            break
        out.append(match.group(0))
        pos = match.end()
    else:
        segment = text[pos:]
        taken, segment_clipped, segment_width = _take_visible(segment, width - used)
        out.append(taken)
        used += segment_width
        clipped = segment_clipped

    result = "".join(out)
    if clipped and result:
        result += Style.RESET
    return result


def _take_visible(text: str, available: int):
    if available <= 0:
        return "", bool(text), 0
    out: List[str] = []
    used = 0
    for char in text:
        char_width = visible_width(char)
        if used + char_width > available:
            return "".join(out), True, used
        out.append(char)
        used += char_width
    return "".join(out), False, used


def physical_lines(block: str) -> List[str]:
    """Convert a rendered block to physical rows, preserving intentional blanks."""
    if block == "":
        return [""]
    return block.split("\n")


def compose_split(left_lines: Sequence[str], right_lines: Sequence[str],
                  total_width: int, right_width: int) -> List[str]:
    """doc 14 I4：左右分栏合成——瀑布流压左侧，交互面板贴右侧。

    左右两栏逐行并排；分隔用一列竖线。行数以两栏较大者为准。
    """
    from ..style import Style, Color
    left_w = max(10, total_width - right_width - 3)
    n = max(len(left_lines), len(right_lines))
    sep = f"{Color.gray()}│{Style.RESET}"
    out: List[str] = []
    for i in range(n):
        l = fit_line(left_lines[i] if i < len(left_lines) else "", left_w)
        r = fit_line(right_lines[i] if i < len(right_lines) else "", right_width)
        lpad = max(0, left_w - _visible_len(l))
        out.append(f"{l}{' ' * lpad} {sep} {r}")
    return out


def _visible_len(text: str) -> int:
    from ..style import visible_width
    return visible_width(_ANSI_RE.sub("", text))


def compose_footer(run_status_lines: Sequence[str], input_line: str,
                   completion_lines: Sequence[str], in_run: bool,
                   picker_lines: Sequence[str] = (),
                   todo_lines: Sequence[str] = (),
                   context_line: Sequence[str] = (),
                   mode_chip_line: Sequence[str] = ()) -> List[str]:
    """Build bottom chrome; the secondary status block belongs to Run only.

    doc 14 I1：底部三行角标区——
      run_status → todo strip → picker → completion → context_line(第1行) → input(第2行) → mode_chip(第3行)
    context_line 在输入上方（ctx 用量），mode_chip_line 在输入下方（模式/workflow + 切换提示）。
    """
    footer: List[str] = []
    if in_run:
        footer.extend(run_status_lines)
        footer.extend(todo_lines)
    footer.extend(picker_lines)
    footer.extend(completion_lines)
    footer.extend(context_line)
    footer.append(input_line)
    footer.extend(mode_chip_line)
    return footer


def compose_frame(top_lines: Sequence[str], content_lines: Sequence[str],
                  bottom_lines: Sequence[str], width: int, height: int,
                  scroll_offset: int = 0,
                  anchor_line: Optional[int] = None,
                  input_cursor_col: Optional[int] = None,
                  input_rows_from_bottom: int = 0,
                  hide_cursor: bool = False) -> ScreenFrame:
    """Allocate a complete fullscreen frame.

    `scroll_offset` counts rows back from the content tail. `anchor_line` takes
    precedence and keeps a selected row visible, which powers NORMAL navigation.
    `input_rows_from_bottom` = 输入行距底部的行数（0=最后一行；I1 三行角标下方还有
    mode chip 时为该 chip 行数）。
    """
    width = max(1, int(width or 1))
    height = max(1, int(height or 1))
    top = [fit_line(line, width) for line in top_lines]
    bottom = [fit_line(line, width) for line in bottom_lines]

    # In extremely short terminals the input has priority, followed by topbar.
    if len(bottom) >= height:
        bottom = bottom[-height:]
        top = []
    else:
        top = top[:height - len(bottom)]

    # doc 16：给内容区保底行数——footer 过高时从顶部裁掉多余 footer 行（保留输入行等尾部），
    # 避免"滚动看不到内容"。内容保底 = min(8, height 的一半)。
    content_floor = min(8, max(1, height // 2))
    avail_for_content = height - len(top) - len(bottom)
    if avail_for_content < content_floor and len(bottom) > 1:
        # 裁掉 footer 顶部（较不重要的 run_status/todo/context），保尾部输入行区。
        drop = min(len(bottom) - 1, content_floor - avail_for_content)
        if drop > 0:
            bottom = bottom[drop:]

    capacity = max(0, height - len(top) - len(bottom))
    content = [fit_line(line, width) for line in content_lines]
    total = len(content)

    if capacity == 0:
        start = end = total
        visible: List[str] = []
    else:
        offset = max(0, int(scroll_offset or 0))
        end = max(0, min(total, total - offset))
        start = max(0, end - capacity)
        if anchor_line is not None and total:
            anchor = max(0, min(int(anchor_line), total - 1))
            if not (start <= anchor < end):
                start = max(0, min(anchor - capacity // 2, total - capacity))
                end = min(total, start + capacity)
        visible = content[start:end]

    # Keep early/short output attached to the top of its viewport.
    visible_padded = visible + [""] * max(0, capacity - len(visible))
    lines = top + visible_padded + bottom
    if len(lines) < height:
        lines += [""] * (height - len(lines))
    elif len(lines) > height:
        lines = lines[:height]

    cursor_row = max(1, height - int(input_rows_from_bottom or 0))
    cursor_col = max(1, min(width, (input_cursor_col or 0) + 1))
    return ScreenFrame(
        lines=lines,
        content_lines=visible,
        content_start=start,
        content_end=end,
        cursor_row=cursor_row,
        cursor_col=cursor_col,
        hide_cursor=hide_cursor,
    )


def frame_to_ansi(frame: ScreenFrame) -> str:
    """Serialize a frame for one atomic-looking terminal redraw."""
    rows = []
    for line in frame.lines:
        rows.append(f"{Style.CLEAR_LINE}{line}")
    # CSI E moves to the next physical row and column one even if the input
    # reader changed terminal newline processing. Bare LF caused staircase
    # rendering when OPOST/ONLCR was disabled.
    body = "\033[E".join(rows)
    if frame.hide_cursor:
        # 面板接管输入时不显示任何输入光标（保持隐藏）。
        return f"{Style.HIDE_CURSOR}\033[H{body}"
    return (
        f"{Style.HIDE_CURSOR}\033[H{body}"
        f"\033[{frame.cursor_row};{frame.cursor_col}H{Style.SHOW_CURSOR}"
    )
