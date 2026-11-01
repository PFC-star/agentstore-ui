"""Small text helpers shared by the CLI layer."""

from __future__ import annotations

import re
from typing import Optional


def levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cost = 0 if ca == cb else 1
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost))
        prev = cur
    return prev[-1]


def fuzzy_score(query: str, target: str) -> Optional[int]:
    """Score a completion query against a command name (higher is better)."""
    q = query.lower()
    t = target.lower()
    if not q:
        return 0
    if q == t:
        return 110
    if t.startswith(q):
        return 100
    if q in t:
        return 80
    words = re.split(r"[_\s\-]+", t)
    initials = "".join(w[0] for w in words if w)
    if q in initials:
        return 70
    qi = 0
    for ch in t:
        if qi < len(q) and ch == q[qi]:
            qi += 1
    if qi == len(q):
        return 55
    return None


def slugify(name: str) -> str:
    value = name.strip().lower()
    value = re.sub(r"[^a-z0-9_-]+", "-", value)
    value = re.sub(r"-{2,}", "-", value).strip("-_")
    return value


def is_resource_id(value: str, *, allow_hyphen: bool = False) -> bool:
    pattern = r"^[a-z][a-z0-9_-]*$" if allow_hyphen else r"^[a-z][a-z0-9_]*$"
    return bool(re.match(pattern, value or ""))


def is_skill_name(value: str) -> bool:
    return bool(re.match(r"^[a-z0-9][a-z0-9_-]*$", value or ""))


def is_dot_key(value: str) -> bool:
    if not value or ".." in value or value.startswith(".") or value.endswith("."):
        return False
    return all(re.match(r"^[a-z][a-z0-9_]*$", part) for part in value.split("."))


def truncate(text: str, width: int) -> str:
    return text if len(text) <= width else text[: max(0, width - 1)] + "…"


def visible_width(text: str) -> int:
    import unicodedata

    return sum(2 if unicodedata.east_asian_width(ch) in ("F", "W") else 1
               for ch in str(text))


def truncate_visible(text: str, width: int) -> str:
    text = str(text)
    if width <= 0:
        return ""
    if visible_width(text) <= width:
        return text
    import unicodedata

    out: list[str] = []
    used = 0
    for ch in text:
        w = 2 if unicodedata.east_asian_width(ch) in ("F", "W") else 1
        if used + w > max(0, width - 1):
            break
        out.append(ch)
        used += w
    return "".join(out) + "…"


def pad_visible(text: str, width: int) -> str:
    text = truncate_visible(text, width)
    return text + " " * max(0, width - visible_width(text))


def format_table(headers: list, rows: list, *, indent: str = "  ",
                 max_width: int | None = None, gap: str = "  ") -> list[str]:
    """Render a plain-text table that fits the terminal width."""
    import shutil

    headers = [str(h) for h in headers]
    data = [[("" if cell is None else str(cell)) for cell in row] for row in rows]
    cols = len(headers)
    widths = []
    for index in range(cols):
        widths.append(max(
            visible_width(headers[index]),
            max((visible_width(row[index]) for row in data if index < len(row)), default=0),
        ))
    terminal = max_width or shutil.get_terminal_size(fallback=(100, 30)).columns
    available = max(20, terminal - visible_width(indent))
    def total() -> int:
        return sum(widths) + visible_width(gap) * max(0, cols - 1)
    while total() > available:
        index = max(range(cols), key=lambda i: widths[i])
        if widths[index] <= 6:
            break
        widths[index] -= 1
    def render(row: list) -> str:
        cells = [pad_visible(row[i] if i < len(row) else "", widths[i]) for i in range(cols)]
        return (indent + gap.join(cells)).rstrip()
    lines = [render(headers)]
    lines.append(indent + gap.join("─" * width for width in widths))
    lines.extend(render(row) for row in data)
    return lines
