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
    ("/new", "Create new project"),
    ("/open", "Open existing project"),
    ("/close", "Close current project"),
    ("/delete", "Delete project"),
    ("/init", "Initialize/repair project files"),
    ("/validate", "Validate project"),
    ("/sync", "Regenerate platform-managed configs"),
    ("/edit", "Edit file in DevKit editor"),
    ("/build", "Build project"),
    ("/run", "Run agent"),
    ("/mode", "Open Run mode picker"),
    ("/test", "Run tests"),
    ("/submit", "Submit for review"),
    ("/review", "Review status"),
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
    ("/agent", "Develop and run Subagents"),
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
        ("import <path|registry-coordinate>", "import tool after inspection"),
        ("list", "list local tools"),
        ("edit <name>", "edit tool source"),
        ("validate <name>", "validate local tool"),
        ("test <name> --input <json|@file>", "invoke local tool mock"),
        ("remove <name>", "remove local tool directory"),
        ("mcp add", "add MCP server (HTTP or stdio)"),
        ("mcp list", "list installed MCP"),
        ("mcp status <name>", "MCP status"),
        ("mcp edit <name>", "edit tools/mcp/<name>.yaml"),
        ("mcp auth <name>", "authenticate MCP"),
        ("mcp schema <name> <tool>", "show MCP tool schema"),
        ("mcp logs <name>", "show MCP logs"),
        ("mcp remove <name>", "remove MCP server"),
        ("mcp reload <name>", "reload connection"),
    ],
    "prompt": [
        ("list", "show prompt stack with L5 editable"),
        ("init system", "create prompts/system.md"),
        ("edit system", "edit prompts/system.md"),
        ("render-preview system", "preview L5 Agent system prompt"),
        ("validate system", "validate prompts/system.md"),
        ("remove system", "remove prompts/system.md"),
    ],
    "knowledge": [
        ("list", "list knowledge sources"),
        ("add <path>", "add file or directory source"),
        ("edit <path>", "edit a knowledge file"),
        ("remove <path>", "remove source"),
        ("validate", "validate source readability"),
        ("preview <path>", "preview indexed text"),
        ("reindex", "rebuild generated index"),
    ],
    "sync": [
        ("agent", "regenerate trismind/generated/agent.yaml"),
        ("tool <name>", "regenerate generated tool contract"),
        ("mcp <name>", "regenerate generated MCP config"),
        ("knowledge", "regenerate generated knowledge index"),
        ("policy", "regenerate generated effective policy"),
    ],
    "skill": [
        ("new <name>", "create skills/<name>/SKILL.md"),
        ("import <path>", "import external skill without enabling it"),
        ("list", "list local skills"),
        ("edit <name>", "edit skills/<name>/SKILL.md"),
        ("validate <name>", "validate SKILL.md"),
        ("remove <name>", "remove local skill directory"),
    ],
    "policy": [
        ("show", "summarize policy controls"),
        ("validate", "validate control vocabulary"),
        ("edit", "open policy.yaml in editor"),
        ("test <capability>", "test effective decision"),
    ],
    "workspace": [
        ("list", "list project workspaces"),
        ("show <id>", "show workspace details"),
        ("init", "open mode/path wizard"),
        ("init <mode> --path <path>", "versioned | direct | readonly"),
        ("switch <id>", "switch active workspace"),
        ("mode <id> <mode>", "change workspace mode"),
        ("delete <id>", "remove workspace record"),
        ("prune-missing", "remove missing workspace records"),
        ("snapshot <message>", "capture current workspace state"),
        ("revert <snapshot>", "restore current workspace state"),
        ("diff <id>", "show workspace changes"),
    ],
    "session": [
        ("list", "list sessions for current project"),
        ("show <id>", "show session metadata"),
        ("delete <id>", "delete a session after confirmation"),
    ],
    "config": [
        ("list", "show all config"),
        ("get run.default_plan_control", "show default plan control"),
        ("get env.GITHUB_TOKEN", "show masked env reference"),
        ("set run.default_plan_control <mode>", "none | locked | editable"),
        ("set run.default_capability_tier <tier>", "basic | advanced | auto"),
        ("set run.default_workspace_mode <mode>", "versioned | direct | readonly"),
        ("set env.GITHUB_TOKEN <ref>", "update existing env ref"),
    ],
    "validate": [
        ("--all", "validate all project assets"),
        ("metadata", "validate metadata.yaml"),
        ("config", "validate trismind/config.yaml"),
        ("policy", "validate trismind/policy.yaml"),
        ("prompt", "validate prompts/system.md"),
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
    """渲染补全下拉框。纯函数。终端宽度自适应。

    高亮规则（§5.3）：
      有效命令 绿 / 不可用 黄+删除线+原因 / 参数名 青
    """
    if not completions:
        return ""

    # Terminal-width-aware sizing
    import os
    try:
        tw = os.get_terminal_size().columns
    except Exception:
        tw = 80
    if max_width is None:
        max_width = min(68, tw - len(indent) - 2)

    rows = completions[:max_rows]
    inner = max_width - 2

    lines = [indent + "┌" + "─" * inner + "┐"]
    for i, comp in enumerate(rows):
        is_sel = (i == selected)
        marker = f"{Color.green()}▸{Style.RESET}" if is_sel else " "

        name = comp.text
        desc = comp.description or comp.extra or ""

        # Extra metadata for file completions
        if comp.kind == "file" and comp.extra:
            desc = comp.extra

        if comp.kind == "command":
            if comp.available:
                name_c = Color.green() + name + Style.RESET
            else:
                name_c = Color.yellow() + Style.STRIKE + name + Style.RESET
                if comp.reason:
                    desc = f"({comp.reason})" + (f" {desc}" if desc else "")
        elif comp.kind == "param":
            name_c = Color.cyan() + name + Style.RESET
        elif comp.kind == "file":
            # Files: show name in normal color, extra (size/time) in dim
            name_c = name + Style.RESET
        elif comp.kind == "bash":
            name_c = Color.gray() + name + Style.RESET
        else:
            name_c = name

        # Layout: name (left) + desc (right-aligned if file, else left)
        name_visible = visible_width(name)
        if comp.kind == "file":
            # Align desc to right side
            desc_visible = visible_width(desc)
            gap = max(1, inner - 3 - name_visible - desc_visible)
            colored = f" {marker} {name_c}{' ' * gap}{Style.DIM}{desc}{Style.RESET}"
        else:
            gap = max(2, 26 - name_visible)
            plain_len = 1 + 2 + name_visible + gap + visible_width(desc)
            pad = max(0, inner - plain_len - 1)
            colored = f" {marker} {name_c}{' ' * gap}{Style.DIM}{desc}{Style.RESET}{' ' * pad}"

        if is_sel:
            line = f"{indent}│{Style.BOLD}{colored}{Style.RESET}│"
        else:
            line = f"{indent}│{colored}│"
        lines.append(line)

    if len(completions) > max_rows:
        remaining = len(completions) - max_rows
        lines.append(indent + "│" + f"  {Style.DIM}↓ {remaining} more…{Style.RESET}".ljust(inner + 10) + "│")
    lines.append(indent + "└" + "─" * inner + "┘")
    return "\n".join(lines)
