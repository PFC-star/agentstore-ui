"""Persistent raw terminal input with variable-length escape support."""

import os
import select
import sys
import termios
from typing import Optional


class TerminalInput:
    """Read complete keyboard and mouse sequences from a TTY.

    `readchar` handles common fixed-length keys well, but SGR mouse sequences
    are variable length. Keeping one raw-mode session also avoids toggling
    termios for every byte while the fullscreen application owns the terminal.
    """

    def __init__(self, stream=None, escape_timeout: float = 0.025):
        self.stream = stream or sys.stdin
        self.fd = self.stream.fileno()
        self.escape_timeout = escape_timeout
        self._saved: Optional[list] = None

    def __enter__(self):
        if os.isatty(self.fd):
            self._saved = termios.tcgetattr(self.fd)
            mode = list(self._saved)
            mode[6] = list(self._saved[6])
            # lflag：关 ICANON/ECHO/ISIG，并关 IEXTEN——否则 macOS 把 Ctrl+O(\x0f=VDISCARD)
            # 当作"丢弃输出"截走，应用永远收不到（Ctrl+O 详情页因此失灵）。
            mode[3] &= ~(termios.ICANON | termios.ECHO | termios.ISIG | termios.IEXTEN)
            # iflag：关 IXON/IXOFF——否则 Ctrl+S/Ctrl+Q 被当流控截走。
            mode[0] &= ~(termios.IXON | termios.IXOFF)
            mode[6][termios.VMIN] = 1
            mode[6][termios.VTIME] = 0
            termios.tcsetattr(self.fd, termios.TCSANOW, mode)
        return self

    def __exit__(self, _exc_type, _exc, _tb):
        if self._saved is not None:
            termios.tcsetattr(self.fd, termios.TCSADRAIN, self._saved)
            self._saved = None

    def readkey(self) -> str:
        first = os.read(self.fd, 1)
        if not first:
            return "\x04"
        data = bytearray(first)
        if first == b"\x1b":
            self._read_escape_tail(data)
        else:
            self._read_utf8_tail(data)
        if data.startswith(b"\x1b[M"):
            return bytes(data).decode("latin-1")
        return bytes(data).decode("utf-8", errors="replace")

    def _read_escape_tail(self, data: bytearray):
        while len(data) < 64:
            if _escape_complete(data):
                return
            readable, _, _ = select.select([self.fd], [], [], self.escape_timeout)
            if not readable:
                return
            chunk = os.read(self.fd, 1)
            if not chunk:
                return
            data.extend(chunk)

    def _read_utf8_tail(self, data: bytearray):
        expected = _utf8_length(data[0])
        while len(data) < expected:
            chunk = os.read(self.fd, expected - len(data))
            if not chunk:
                return
            data.extend(chunk)


def _utf8_length(first: int) -> int:
    if first & 0x80 == 0:
        return 1
    if first & 0xE0 == 0xC0:
        return 2
    if first & 0xF0 == 0xE0:
        return 3
    if first & 0xF8 == 0xF0:
        return 4
    return 1


def _escape_complete(data: bytearray) -> bool:
    raw = bytes(data)
    if raw.startswith(b"\x1b[<"):
        return raw.endswith((b"M", b"m"))
    if raw.startswith(b"\x1b[M"):
        return len(raw) >= 6
    if len(raw) < 3:
        return False
    if raw.startswith((b"\x1b[", b"\x1bO")):
        return 0x40 <= raw[-1] <= 0x7E
    return len(raw) >= 2
