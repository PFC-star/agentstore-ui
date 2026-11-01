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
    show_cursor: bool = True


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


def compose_footer(run_status_lines: Sequence[str], input_line: str,
                   completion_lines: Sequence[str], in_run: bool,
                   picker_lines: Sequence[str] = (),
                   todo_lines: Sequence[str] = (),
                   input_frame_top: Sequence[str] = (),
                   input_frame_bottom: Sequence[str] = (),
                   show_input: bool = True):
    """Build bottom chrome; the secondary status block belongs to Run only.

    doc 14：todo_lines 是沉底的 Todo strip（仅 auto/专项 run 有；node 单跑隐藏）。
    顺序：run_status → todo strip → picker → completion → input_frame_top →
          input → input_frame_bottom（含项目名条）。

    Returns (footer_lines, input_index) —— input_index 是输入行在 footer 里的下标，
    caller 用它算 cursor_row（因为输入行不再一定是最后一行）。
    """
    footer: List[str] = []
    if in_run:
        footer.extend(run_status_lines)
        footer.extend(todo_lines)
    footer.extend(picker_lines)
    footer.extend(completion_lines)
    if not show_input:
        return footer, None
    footer.extend(input_frame_top)
    input_index = len(footer)
    footer.append(input_line)
    footer.extend(input_frame_bottom)
    return footer, input_index


def compose_frame(top_lines: Sequence[str], content_lines: Sequence[str],
                  bottom_lines: Sequence[str], width: int, height: int,
                  scroll_offset: int = 0,
                  anchor_line: Optional[int] = None,
                  input_cursor_col: Optional[int] = None,
                  input_row_from_bottom: int = 0,
                  show_cursor: bool = True) -> ScreenFrame:
    """Allocate a complete fullscreen frame.

    `scroll_offset` counts rows back from the content tail. `anchor_line` takes
    precedence and keeps a selected row visible, which powers NORMAL navigation.
    `input_row_from_bottom` is how many rows above the last footer row the
    caret should sit (0 = last row; 1 = one row above the last, e.g. when a
    project-name strip is pinned below the input).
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

    cursor_row = max(1, height - max(0, int(input_row_from_bottom or 0)))
    cursor_col = max(1, min(width, (input_cursor_col or 0) + 1))
    return ScreenFrame(
        lines=lines,
        content_lines=visible,
        content_start=start,
        content_end=end,
        cursor_row=cursor_row,
        cursor_col=cursor_col,
        show_cursor=show_cursor,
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
    cursor = (
        f"\033[{frame.cursor_row};{frame.cursor_col}H{Style.SHOW_CURSOR}"
        if frame.show_cursor else Style.HIDE_CURSOR
    )
    return f"{Style.HIDE_CURSOR}\033[H{body}{cursor}"
