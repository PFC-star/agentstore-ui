"""Fullscreen compositor contract for the DevKit TUI."""

import contextlib
import io
import os
import pty
import termios
from unittest.mock import patch

from devkit.app import DevKitApp
from devkit.input import line_editor as le
from devkit.input.terminal import TerminalInput
from devkit.style import strip_ansi, visible_width
from devkit.ui.layout import compose_frame, compose_footer, frame_to_ansi


def check(condition, label):
    if not condition:
        raise AssertionError(label)
    print(f"  PASS  {label}")


def plain(lines):
    return [strip_ansi(line) for line in lines]


def test_fixed_regions_fill_terminal():
    top = ["identity", "status", "=" * 20]
    content = [f"event {i}" for i in range(20)]
    footer = compose_footer([], "project > ", [], in_run=False)
    frame = compose_frame(top, content, footer, width=20, height=10)

    check(len(frame.lines) == 10, "frame occupies exactly the terminal height")
    check(plain(frame.lines[:3]) == top, "top region remains at the first rows")
    check(plain(frame.lines[-1:]) == ["project > "], "input remains on the final row")
    check(plain(frame.lines[3:9]) == [f"event {i}" for i in range(14, 20)],
          "middle viewport consumes remaining rows and follows the tail")


def test_frame_rows_return_to_column_one_without_onlcr():
    frame = compose_frame(["top"], ["middle"], ["input"], width=20, height=3)
    encoded = frame_to_ansi(frame)
    check("\n" not in encoded and "\r" not in encoded,
          "frame row movement does not depend on terminal newline translation")
    check(encoded.count("\x1b[E") == 2, "frame uses CSI next-line between physical rows")


def test_terminal_input_preserves_output_flags():
    master_fd, slave_fd = pty.openpty()
    stream = os.fdopen(slave_fd, "rb", buffering=0, closefd=False)
    before = termios.tcgetattr(slave_fd)
    try:
        with TerminalInput(stream):
            during = termios.tcgetattr(slave_fd)
            check(during[1] == before[1], "character input preserves terminal output flags")
            check(not (during[3] & termios.ICANON) and not (during[3] & termios.ECHO),
                  "character input disables canonical mode and echo only")
        after = termios.tcgetattr(slave_fd)
        restored_local = termios.ICANON | termios.ECHO | termios.ISIG
        check(after[1] == before[1] and (after[3] & restored_local) == (before[3] & restored_local),
              "terminal input/output behavior is restored on exit")
    finally:
        stream.close()
        os.close(slave_fd)
        os.close(master_fd)


def test_run_only_secondary_statusbar():
    status = ["-" * 30, "-- INSERT -- run:sess_01", "run commands"]
    outside = compose_footer(status, "project > ", [], in_run=False)
    inside = compose_footer(status, "run:sess_01 > ", [], in_run=True)

    check(plain(outside) == ["project > "], "secondary statusbar is absent outside Run")
    check(plain(inside) == status + ["run:sess_01 > "], "secondary statusbar is fixed inside Run")


def test_content_scroll_offset_and_anchor():
    content = [f"row {i}" for i in range(12)]
    top = ["top"]
    footer = ["input"]

    scrolled = compose_frame(top, content, footer, width=16, height=6, scroll_offset=3)
    check(plain(scrolled.lines[1:5]) == ["row 5", "row 6", "row 7", "row 8"],
          "scroll offset moves the middle viewport away from the tail")

    anchored = compose_frame(top, content, footer, width=16, height=6, anchor_line=2)
    visible = plain(anchored.lines[1:5])
    check("row 2" in visible, "selected content is scrolled into view")


def test_resize_reallocates_middle_viewport():
    top = ["top-a", "top-b", "sep"]
    content = [f"row {i}" for i in range(20)]
    footer = ["input"]

    large = compose_frame(top, content, footer, width=40, height=12)
    small = compose_frame(top, content, footer, width=18, height=7)

    check(len(large.lines) == 12 and len(small.lines) == 7, "resize always fills the new height")
    check(plain(large.lines[-1:]) == ["input"] and plain(small.lines[-1:]) == ["input"],
          "input stays fixed after resize")
    check(len(large.content_lines) == 8 and len(small.content_lines) == 3,
          "middle viewport receives the resized remaining height")
    check(all(visible_width(line) <= 18 for line in small.lines),
          "narrow frames never exceed terminal width")


def test_completion_is_reserved_above_input():
    footer = compose_footer([], "project > /op", ["/open", "/open recent"], in_run=False)
    check(plain(footer) == ["/open", "/open recent", "project > /op"],
          "completion rows remain in the bottom region above input")


def test_app_render_uses_run_only_footer():
    app = DevKitApp()
    app.stream.clear()
    for i in range(20):
        app.stream.add(f"event {i}")
    app.state.current_project = "demo"
    app.state.current_scope = "project"
    app.state.run_state = "idle"

    with patch("devkit.app.shutil.get_terminal_size", return_value=os.terminal_size((50, 12))):
        with contextlib.redirect_stdout(io.StringIO()):
            app.render()
    outside = plain(app.last_frame.lines)
    check(len(outside) == 12 and outside[-1].startswith("demo ▸"),
          "application render fixes the project prompt to the final row")
    check(not any("-- INSERT --" in line for line in outside[:-1]),
          "application omits the secondary statusbar outside Run")

    app.state.run_state = "waiting_prompt"
    app.state.current_session = "sess_01"
    app.state.current_scope = "run"
    with patch("devkit.app.shutil.get_terminal_size", return_value=os.terminal_size((50, 12))):
        with contextlib.redirect_stdout(io.StringIO()):
            app.render()
    inside = plain(app.last_frame.lines)
    check(any("-- INSERT --" in line for line in inside[-4:-1]) is False,
          "doc 14：Run 内不再常驻 secondary statusbar")
    # I1：底部三行角标区——输入行在倒数第 2 行，最后一行是 mode chip
    check(any(line.startswith("run:sess_01") for line in inside[-3:]),
          "Run input 出现在底部三行角标区")
    check("Shift+Tab" in inside[-1] or "auto" in inside[-1],
          "最后一行是 mode chip（模式/切换提示）")


def test_app_page_scroll_changes_only_viewport():
    app = DevKitApp()
    app.stream.clear()
    for i in range(30):
        app.stream.add(f"event {i}")
    app.state.current_project = "demo"
    app.state.current_scope = "project"
    app.state.run_state = "idle"
    with patch("devkit.app.shutil.get_terminal_size", return_value=os.terminal_size((40, 10))):
        with contextlib.redirect_stdout(io.StringIO()):
            app.render()
        tail = plain(app.last_frame.content_lines)
        app._scroll_viewport(+1)
        with contextlib.redirect_stdout(io.StringIO()):
            app.render()
        older = plain(app.last_frame.content_lines)
    check(tail != older and older[0] < tail[0], "PageUp reveals older middle content")
    check(plain(app.last_frame.lines[:3])[0].startswith("TrisMind DevKit"),
          "scrolling leaves top chrome fixed")
    check(plain(app.last_frame.lines[-1:])[0].startswith("demo ▸"),
          "scrolling leaves bottom chrome fixed")


def test_resize_signal_recomposes_immediately():
    app = DevKitApp()
    app.stream.clear()
    app.stream.add("one")
    sizes = [os.terminal_size((80, 20)), os.terminal_size((32, 8))]
    with patch("devkit.app.shutil.get_terminal_size", side_effect=sizes):
        with contextlib.redirect_stdout(io.StringIO()):
            app.render()
            check(len(app.last_frame.lines) == 20, "initial render uses current terminal height")
            app._handle_terminal_resize()
    check(len(app.last_frame.lines) == 8, "SIGWINCH immediately recomposes at the new height")
    check(all(visible_width(line) <= 32 for line in app.last_frame.lines),
          "SIGWINCH immediately applies the new width")


def test_terminal_wheel_sequences_are_real_scroll_actions():
    sgr_up = "\x1b[<64;12;7M"
    sgr_down = "\x1b[<65;12;7M"
    sgr_click = "\x1b[<0;12;7M"
    x10_up = "\x1b[M" + chr(32 + 64) + chr(32 + 12) + chr(32 + 7)
    x10_down = "\x1b[M" + chr(32 + 65) + chr(32 + 12) + chr(32 + 7)

    check(le.normalize_readchar_key(sgr_up) == le.KEY_WHEEL_UP, "SGR wheel-up is parsed")
    check(le.normalize_readchar_key(sgr_down) == le.KEY_WHEEL_DOWN, "SGR wheel-down is parsed")
    check(le.normalize_readchar_key(x10_up) == le.KEY_WHEEL_UP, "X10 wheel-up is parsed")
    check(le.normalize_readchar_key(x10_down) == le.KEY_WHEEL_DOWN, "X10 wheel-down is parsed")
    check(le.normalize_readchar_key(sgr_click) == le.KEY_MOUSE, "non-wheel mouse input is swallowed")
    state = le.EditorState()
    check(le.process_key(state, le.KEY_WHEEL_UP).kind == "wheel_up", "wheel-up becomes a scroll action")
    check(le.process_key(state, le.KEY_WHEEL_DOWN).kind == "wheel_down", "wheel-down becomes a scroll action")
    check(state.buffer == "", "mouse sequences never leak into the input buffer")


def test_raw_terminal_reader_consumes_complete_mouse_sequence():
    read_fd, write_fd = os.pipe()
    read_stream = os.fdopen(read_fd, "rb", buffering=0)
    try:
        os.write(write_fd, b"\x1b[<64;12;7M")
        reader = TerminalInput(read_stream)
        check(reader.readkey() == "\x1b[<64;12;7M", "raw reader returns one complete SGR event")
    finally:
        read_stream.close()
        os.close(write_fd)


def test_app_wheel_scrolls_middle_rows():
    app = DevKitApp()
    app.stream.clear()
    for i in range(40):
        app.stream.add(f"event {i}")
    app.state.current_project = "demo"
    app.state.run_state = "idle"
    with patch("devkit.app.shutil.get_terminal_size", return_value=os.terminal_size((40, 10))):
        with contextlib.redirect_stdout(io.StringIO()):
            app.render()
        app._scroll_viewport_lines(+3)
        with contextlib.redirect_stdout(io.StringIO()):
            app.render()
        check(app.viewport_offset == 3, "wheel-up moves the Stream three rows")
        check("event 31" in plain(app.last_frame.content_lines), "wheel-up reveals older content")
        app._scroll_viewport_lines(-3)
        check(app.viewport_offset == 0, "wheel-down returns to sticky tail")


def main():
    print("\nFullscreen layout tests")
    test_fixed_regions_fill_terminal()
    test_frame_rows_return_to_column_one_without_onlcr()
    test_terminal_input_preserves_output_flags()
    test_run_only_secondary_statusbar()
    test_content_scroll_offset_and_anchor()
    test_resize_reallocates_middle_viewport()
    test_completion_is_reserved_above_input()
    test_app_render_uses_run_only_footer()
    test_app_page_scroll_changes_only_viewport()
    test_resize_signal_recomposes_immediately()
    test_terminal_wheel_sequences_are_real_scroll_actions()
    test_raw_terminal_reader_consumes_complete_mouse_sequence()
    test_app_wheel_scrolls_middle_rows()
    print("\nAll fullscreen layout tests passed.")


if __name__ == "__main__":
    main()
