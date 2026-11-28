"""命令补全引擎（§5）。

  fuzzy_match  模糊匹配 + score 排序
  levenshtein  拼写纠错（距离 ≤ 2）
  CommandRegistry  命令表 + 上下文可用性
  render_dropdown  下拉框渲染（纯函数）
"""

from typing import List, Tuple, Dict, Optional, Callable
from ..models import Completion
from ..style import Style, Color, visible_width


# ============================================================================
# 模糊匹配（§5.1）
# ============================================================================

def fuzzy_match(query: str, target: str) -> Tuple[bool, int]:
    """模糊匹配，返回 (是否匹配, 分数)。分数越高越好。

    规则（§5.1）：
      连续字符匹配 100 / 前缀 95 / 子串 80 / 首字母 70 / 分散 55
    """
    q = query.lower()
    t = target.lower()
    if not q:
        return True, 0
    if q == t:
        return True, 110
    if t.startswith(q):
        return True, 100
    if q in t:
        return True, 80
    # 单词首字母（按 _ 或空格分词）
    import re
    words = re.split(r"[_\s\-]+", t)
    initials = "".join(w[0] for w in words if w)
    if q in initials:
        return True, 70
    # 分散字符匹配
    qi = 0
    for ch in t:
        if qi < len(q) and ch == q[qi]:
            qi += 1
    if qi == len(q):
        return True, 55
    return False, 0


def levenshtein(a: str, b: str) -> int:
    """编辑距离。"""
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


# ============================================================================
# 命令表
# ============================================================================

# (command, description) —— 完整命令清单见 §20
ALL_COMMANDS: List[Tuple[str, str]] = [
    ("/login", "Login to developer center"),
    ("/logout", "Logout current account"),
    ("/usage", "Show quota and usage"),
    ("/quota", "Show quota & limits"),
    ("/cost", "Show cost summary"),
    ("/doctor", "Legacy diagnostics"),
    ("/version", "Show DevKit and Agent Core versions"),
    ("/upgrade", "Check for updates"),
    ("/ide", "Connect IDE"),
    ("/search", "Search across projects"),
    ("/help", "Show all commands"),
    ("/alias", "Manage command aliases"),
    ("/config", "Configuration"),
    ("/init", "Initialize/repair project files"),
    ("/validate", "Validate project"),
    ("/build", "Build project"),
    ("/run", "Run agent"),
    ("/mode", "Open Run mode picker"),
    ("/test", "Run tests"),
    ("/submit", "Submit for review"),
    ("/skill", "Manage skills"),
    ("/tool", "Manage tools"),
    ("/prompt", "Manage prompts"),
    ("/knowledge", "Manage knowledge sources"),
    ("/policy", "Inspect and validate policy"),
    ("/workspace", "Manage workspaces"),
    ("/session", "List and delete project sessions"),
    ("/rewind", "Rewind changes"),
    ("/compact", "Compact session context"),
    ("/context", "Show context usage"),
    ("/copy", "Copy last message"),
    ("/diff", "Show file diff"),
    ("/export", "Export session as markdown"),
    ("/fork", "Fork new session"),
    ("/artifacts", "List workspace artifacts"),
    ("/error", "Jump to errors"),
    ("/node", "Develop and manage Nodes"),
    ("/workflow", "Develop and run Workflows"),
    ("/exit", "Exit DevKit"),
]

# 参数提示（§5.1）
PARAM_SPECS: Dict[str, List[Tuple[str, str]]] = {
    "submit": [
        ("--bump <level>", "patch | minor | major"),
        ("--version <v>", "explicit version (e.g. 0.2.0)"),
        ("--note <text>", "release note (or press 'e')"),
    ],
    "run": [
        ("--session <id>", "use specific session"),
        ("--workspace <id>", "use specific workspace"),
        ("--plan <mode>", "none | locked | editable"),
        ("--approval <mode>", "auto | confirm | all"),
        ("--capability <tier>", "basic | advanced | auto"),
    ],
    "test": [
        ("--case <id>", "run specific case"),
        ("--failed", "rerun failed only"),
        ("new <name>", "create case from last run"),
    ],
    "tool": [
        ("new <name>", "create tool source scaffold"),
        ("list", "list local tools"),
        ("validate <name>", "validate local tool"),
        ("delete <name>", "delete local tool directory"),
        ("mcp add", "add MCP server (HTTP or stdio)"),
        ("mcp list", "list installed MCP"),
        ("mcp discover <name>", "probe tools into config"),
        ("mcp connect <name>", "authenticate and connect MCP"),
        ("mcp schema <name> <tool>", "show MCP tool schema"),
        ("mcp delete <name>", "delete MCP server"),
    ],
    "instructions": [
        ("list", "show project Instructions"),
        ("exit", "return to project"),
    ],
    "knowledge": [
        ("list", "list knowledge sources"),
        ("add <path>", "add file or directory source"),
        ("delete <path>", "delete source"),
        ("validate", "validate source readability"),
        ("preview <path>", "preview indexed text"),
    ],
    "skill": [
        ("new <name>", "create skills/<name>/SKILL.md"),
        ("list", "list local skills"),
        ("validate <name>", "validate SKILL.md"),
        ("delete <name>", "delete local skill directory"),
    ],
    "policy": [
        ("validate", "validate control vocabulary"),
        ("test <capability>", "test effective decision"),
    ],
    "workspace": [
        ("list", "list project workspaces"),
        ("new --mode <mode>", "create workspace with mode"),
        ("new --path <path>", "create workspace at path"),
        ("delete <id>", "remove workspace record"),
        ("snapshot <note>", "capture current workspace state"),
        ("revert <snapshot>", "restore current workspace state"),
        ("diff <id>", "show workspace changes"),
    ],
    "session": [
        ("list", "list sessions for current project"),
        ("delete <id>", "delete a session after confirmation"),
    ],
    "config": [
        ("set <key> <value>", "update a nested config value"),
    ],
    "validate": [
        ("--all", "validate all project assets"),
        ("config", "validate trismind/config.yaml"),
        ("policy", "validate trismind/policy.yaml"),
        ("instructions", "validate instructions/system.md"),
        ("knowledge", "validate knowledge sources"),
        ("skill", "validate skills"),
        ("tool", "validate tools"),
        ("mcp", "validate MCP configs"),
        ("workspace", "validate workspace registry"),
        ("generated", "validate generated freshness"),
        ("test", "validate test cases"),
    ],
}


class CommandRegistry:
    """命令补全引擎，含上下文可用性判断。"""

    def __init__(self, availability_fn: Optional[Callable[[str], Tuple[bool, str]]] = None):
        # availability_fn(cmd_name) -> (available, reason)
        self.availability_fn = availability_fn or (lambda c: (True, ""))

    def suggest(self, input_text: str) -> List[Completion]:
        """根据输入返回补全候选。"""
        if not input_text.startswith("/"):
            return []

        # 参数提示：有空格且命令完整
        if " " in input_text:
            return self._param_suggest(input_text)

        query = input_text[1:]
        priority = {
            "help": 0,
            "version": 1,
            "workspace": 2,
            "new": 3,
            "open": 4,
            "delete": 5,
            "login": 6,
            "logout": 7,
            "upgrade": 8,
            "exit": 9,
        }
        results: List[Completion] = []
        for cmd, desc in ALL_COMMANDS:
            matched, score = fuzzy_match(query, cmd[1:])
            if matched:
                avail, reason = self.availability_fn(cmd[1:])
                if not avail:
                    continue
                results.append(Completion(
                    text=cmd, description=desc, score=score,
                    available=avail, reason=reason, kind="command"))
        results.sort(key=lambda c: (-c.score, priority.get(c.text[1:], 50), c.text))
        return results[:8]

    def _param_suggest(self, input_text: str) -> List[Completion]:
        parts = input_text[1:].split()
        cmd = parts[0] if parts else ""
        avail, _ = self.availability_fn(cmd)
        if not avail:
            return []
        specs = PARAM_SPECS.get(cmd, [])
        if not specs:
            return []
        last = "" if input_text.endswith(" ") else parts[-1]
        results = []
        for name, desc in specs:
            if not last or name.startswith(last) or last in name:
                results.append(Completion(
                    text=name, description=desc, kind="param", score=80))
        return results

    def did_you_mean(self, input_text: str) -> Optional[str]:
        """拼写纠错（§5.2）：Levenshtein 距离 ≤ 2。"""
        if not input_text.startswith("/") or " " in input_text:
            return None
        query = input_text[1:]
        best = None
        best_dist = 3
        for cmd, _ in ALL_COMMANDS:
            avail, _ = self.availability_fn(cmd[1:])
            if not avail:
                continue
            d = levenshtein(query, cmd[1:])
            if d < best_dist:
                best_dist = d
                best = cmd
        return best


# ============================================================================
# 下拉框渲染（§5.1 / §5.3）
# ============================================================================

def render_dropdown(completions: List[Completion], selected: int,
                    max_width: int = None, max_rows: int = 8,
                    indent: str = "        ") -> str:
    """Render a scrolling completion dropdown (pure function).

    The window follows ``selected`` so Up/Down never moves the highlight into
    an invisible "folded" row when there are more candidates than rows.
    """
    if not completions:
        return ""

    import os
    try:
        tw = os.get_terminal_size().columns
    except Exception:
        tw = 80
    if max_width is None:
        max_width = min(68, max(24, tw - len(indent) - 2))
    inner = max(12, max_width - 2)

    total = len(completions)
    selected = max(0, min(selected, total - 1))
    visible_rows = max(1, max_rows)
    if total <= visible_rows:
        start = 0
    else:
        start = selected - visible_rows // 2
        start = max(0, min(start, total - visible_rows))
    end = min(total, start + visible_rows)

    def plain(text: str, limit: int) -> str:
        if limit <= 0:
            return ""
        if visible_width(text) <= limit:
            return text
        out = []
        used = 0
        for ch in text:
            w = visible_width(ch)
            if used + w > max(0, limit - 1):
                break
            out.append(ch)
            used += w
        return "".join(out) + "…"

    lines = [indent + "┌" + "─" * inner + "┐"]

    def boxed(content: str, pad_to: int = inner) -> str:
        used = visible_width(content)
        return indent + "│" + content + " " * max(0, pad_to - used) + "│"

    if start > 0:
        lines.append(boxed(f"  {Style.DIM}↑ {start} more…{Style.RESET}"))
    for index in range(start, end):
        comp = completions[index]
        is_sel = index == selected
        marker = f"{Color.green()}▸{Style.RESET}" if is_sel else " "
        name = comp.text
        desc = comp.description or comp.extra or ""
        if comp.kind == "command" and not comp.available:
            desc = (f"({comp.reason}) {desc}").strip()
        name_budget = min(max(10, inner // 2), max(10, inner - 14))
        name = plain(name, name_budget)
        name_w = visible_width(name)
        gap = max(2, min(26, inner // 3) - name_w)
        desc_budget = max(0, inner - (1 + 1 + 1 + name_w + gap))
        desc = plain(desc, desc_budget)
        if comp.kind == "command" and comp.available:
            name_c = Color.green() + name + Style.RESET
        elif comp.kind == "command":
            name_c = Color.yellow() + Style.STRIKE + name + Style.RESET
        elif comp.kind == "param":
            name_c = Color.cyan() + name + Style.RESET
        elif comp.kind == "file":
            name_c = name + Style.RESET
        elif comp.kind == "bash":
            name_c = Color.gray() + name + Style.RESET
        else:
            name_c = name
        content = f" {marker} {name_c}{' ' * gap}{Style.DIM}{desc}{Style.RESET}"
        if is_sel:
            content = f"{Style.BOLD}{content}{Style.RESET}"
        lines.append(boxed(content))
    if end < total:
        lines.append(boxed(f"  {Style.DIM}↓ {total - end} more…{Style.RESET}"))
    lines.append(indent + "└" + "─" * inner + "┘")
    return "\n".join(lines)
