#!/usr/bin/env python3
"""
DevKit Interactive Prototype — Curses Version
==============================================

使用 Python 标准库 curses 实现，最大兼容性。
技术理念对标 Claude Code 的 ratatui + crossterm。

Run: python devkit_prototype_curses.py
"""

import curses
import json
import time
from dataclasses import dataclass, field, asdict
from typing import Optional, List, Dict, Any
from pathlib import Path

# ============================================================================
# STATE MANAGEMENT
# ============================================================================

STATE_FILE = Path.home() / ".devkit_prototype_state.json"
VERSION = "0.5.3-curses"


@dataclass
class AppState:
    """全局应用状态"""
    logged_in: bool = False
    account: str = ""
    online: bool = True
    current_project: Optional[str] = None
    project_path: Optional[str] = None
    projects: List[Dict[str, Any]] = field(default_factory=list)
    current_session: Optional[str] = None
    current_workspace: Optional[str] = None
    workspace_mode: str = "append"
    sessions: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    skills: List[Dict[str, Any]] = field(default_factory=list)
    tools: List[Dict[str, Any]] = field(default_factory=list)
    prompts: List[Dict[str, Any]] = field(default_factory=list)
    mcps: List[Dict[str, Any]] = field(default_factory=list)
    env_vars: Dict[str, str] = field(default_factory=dict)
    current_version: str = "0.0.0"
    submissions: List[Dict[str, Any]] = field(default_factory=list)
    pending_proposal: Optional[Dict[str, Any]] = None

    def save(self):
        try:
            STATE_FILE.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False))
        except Exception:
            pass

    @classmethod
    def load(cls):
        if STATE_FILE.exists():
            try:
                data = json.loads(STATE_FILE.read_text())
                allowed = {f.name for f in cls.__dataclass_fields__.values()}
                data = {k: v for k, v in data.items() if k in allowed}
                return cls(**data)
            except Exception:
                pass
        return cls()

    def get_project(self, name: str) -> Optional[Dict[str, Any]]:
        for p in self.projects:
            if p["name"] == name:
                return p
        return None

    def add_project(self, name: str, path: str, template: str = "minimal"):
        p = self.get_project(name)
        now = time.strftime("%Y-%m-%d %H:%M")
        if p:
            p["path"] = path
            p["last_opened"] = now
            p["template"] = template
        else:
            self.projects.append({
                "name": name,
                "path": path,
                "template": template,
                "state": "local",
                "last_opened": now,
            })


# ============================================================================
# AI MOCK PROPOSALS
# ============================================================================

def build_proposal(prompt: str, state: AppState) -> Dict[str, Any]:
    """根据 prompt 关键词产出 mock 提案"""
    p = prompt.lower()

    if "design" in p or "设计" in p or "agent" in p:
        return {
            "kind": "agent_design",
            "summary": "为当前 project 设计 agent.yaml",
            "files": [
                {"path": "agent.yaml", "added": 18, "removed": 1, "preview": [
                    "+  name: " + (state.current_project or "agent"),
                    "+  version: 0.1.0",
                    "+  description: 输入行业与关键词，产出竞品对照表",
                ]},
            ],
        }

    return {
        "kind": "free_form",
        "summary": f"AI 回应：{prompt[:60]}",
        "files": [],
        "text": [
            f"针对 \"{prompt[:80]}\" 给出文字建议：",
            "  - 拆分输入输出 schema",
            "  - 优先选最小依赖的 tool",
        ],
    }


# ============================================================================
# CURSES UI
# ============================================================================

class DevKitApp:
    """Curses-based DevKit App"""

    def __init__(self, stdscr):
        self.stdscr = stdscr
        self.state = AppState.load()
        self.messages: List[str] = []
        self.input_buffer = ""
        self.running = True
        self.scroll_offset = 0

        # 初始化颜色
        curses.start_color()
        curses.use_default_colors()
        curses.init_pair(1, curses.COLOR_CYAN, -1)      # cyan
        curses.init_pair(2, curses.COLOR_GREEN, -1)     # green
        curses.init_pair(3, curses.COLOR_YELLOW, -1)    # yellow
        curses.init_pair(4, curses.COLOR_RED, -1)       # red
        curses.init_pair(5, curses.COLOR_BLUE, -1)      # blue
        curses.init_pair(6, curses.COLOR_MAGENTA, -1)   # magenta
        curses.init_pair(7, curses.COLOR_WHITE, -1)     # white (dim)

        self.COLOR_CYAN = curses.color_pair(1)
        self.COLOR_GREEN = curses.color_pair(2)
        self.COLOR_YELLOW = curses.color_pair(3)
        self.COLOR_RED = curses.color_pair(4)
        self.COLOR_BLUE = curses.color_pair(5)
        self.COLOR_MAGENTA = curses.color_pair(6)
        self.COLOR_DIM = curses.color_pair(7) | curses.A_DIM

        # 设置
        curses.curs_set(1)  # 显示光标
        self.stdscr.keypad(True)
        self.stdscr.timeout(100)  # 100ms 超时

    def add_message(self, text: str, color=None):
        """添加消息"""
        self.messages.append((text, color or 0))

    def show_banner(self):
        """显示欢迎信息"""
        if not self.state.logged_in:
            self.add_message(f"TrisMind DevKit v{VERSION}", self.COLOR_CYAN | curses.A_BOLD)
            self.add_message("")
            self.add_message("DevKit 是 TrisMind Agent Store 的本地开发台。", self.COLOR_DIM)
            self.add_message("")
            self.add_message("  Agent      一个可被调用的智能体", self.COLOR_CYAN)
            self.add_message("  Session    一次连续对话的上下文", self.COLOR_CYAN)
            self.add_message("  Workspace  一次运行的产物目录", self.COLOR_CYAN)
            self.add_message("")
            self.add_message("下一步：", self.COLOR_DIM)
            self.add_message("  /login     连接到开发者中心", self.COLOR_GREEN)
            self.add_message("  /new <name> 新建 Agent 项目", self.COLOR_GREEN)
            self.add_message("  /help      查看完整命令", self.COLOR_GREEN)
            self.add_message("")

    def render(self):
        """渲染整个界面"""
        self.stdscr.clear()
        height, width = self.stdscr.getmaxyx()

        # 顶部状态栏 (2 行)
        self.render_topbar(0, width)

        # 消息区域 (中间)
        msg_start = 3
        msg_height = height - 6  # 留出顶部3行 + 底部3行
        self.render_messages(msg_start, msg_height, width)

        # 底部状态栏 (2 行)
        status_y = height - 3
        self.render_statusbar(status_y, width)

        # 输入栏 (1 行)
        input_y = height - 1
        self.render_input(input_y, width)

        self.stdscr.refresh()

    def render_topbar(self, y: int, width: int):
        """渲染顶部状态栏"""
        # 第一行
        line1 = "TrisMind DevKit"
        if self.state.current_project:
            line1 += f"  ·  {self.state.current_project}"
        else:
            line1 += "  ·  (no project)"

        if self.state.current_session:
            line1 += f"  ·  {self.state.current_session}"
        else:
            line1 += "  ·  (no session)"

        if self.state.current_workspace:
            line1 += f"  ·  {self.state.current_workspace}"

        self.stdscr.addstr(y, 0, line1[:width-1], self.COLOR_CYAN | curses.A_BOLD)

        # 第二行
        line2 = "Online" if self.state.online else "Offline"
        if self.state.account:
            line2 += f"  ·  {self.state.account}"
        line2 += "  ·  IDE: not connected"

        if self.state.current_session:
            sess = self.state.sessions.get(self.state.current_session, {})
            line2 += f"  ·  ctx {sess.get('context_pct', 0)}%"
            line2 += f"  ·  ${sess.get('cost', 0):.2f}"

        color = self.COLOR_GREEN if self.state.online else self.COLOR_RED
        self.stdscr.addstr(y + 1, 0, line2[:width-1], color)

        # 分隔线
        self.stdscr.addstr(y + 2, 0, "─" * (width - 1), self.COLOR_DIM)

    def render_messages(self, start_y: int, height: int, width: int):
        """渲染消息区域"""
        # 计算可见消息范围
        total_msgs = len(self.messages)
        visible_start = max(0, total_msgs - height + self.scroll_offset)
        visible_end = min(total_msgs, visible_start + height)

        for i, idx in enumerate(range(visible_start, visible_end)):
            if idx < len(self.messages):
                text, color = self.messages[idx]
                y = start_y + i
                try:
                    self.stdscr.addstr(y, 2, text[:width-3], color)
                except curses.error:
                    pass  # 忽略超出屏幕的错误

    def render_statusbar(self, y: int, width: int):
        """渲染底部状态栏"""
        self.stdscr.addstr(y, 0, "─" * (width - 1), self.COLOR_DIM)
        status = "-- INSERT --   /cmd  ·  ?ai  ·  @file  ·  !bash  ·  Ctrl+C to exit"
        self.stdscr.addstr(y + 1, 0, status[:width-1], self.COLOR_GREEN | curses.A_BOLD)

    def render_input(self, y: int, width: int):
        """渲染输入栏"""
        prompt = "devkit ▸ "
        self.stdscr.addstr(y, 0, prompt, self.COLOR_GREEN | curses.A_BOLD)

        # 显示输入缓冲区
        display_text = self.input_buffer
        max_input_len = width - len(prompt) - 1
        if len(display_text) > max_input_len:
            display_text = display_text[-max_input_len:]

        self.stdscr.addstr(y, len(prompt), display_text, curses.A_NORMAL)

        # 设置光标位置
        cursor_x = len(prompt) + len(display_text)
        if cursor_x < width - 1:
            self.stdscr.move(y, cursor_x)

    def handle_input(self, ch):
        """处理键盘输入"""
        if ch == -1:  # 超时，无输入
            return
        elif ch == 3:  # Ctrl+C
            self.running = False
        elif ch == 10 or ch == curses.KEY_ENTER:  # Enter
            if self.input_buffer.strip():
                self.dispatch_command(self.input_buffer.strip())
                self.input_buffer = ""
        elif ch == 127 or ch == curses.KEY_BACKSPACE:  # Backspace
            if self.input_buffer:
                self.input_buffer = self.input_buffer[:-1]
        elif ch == curses.KEY_UP:  # 向上滚动
            if self.scroll_offset < len(self.messages) - 10:
                self.scroll_offset += 1
        elif ch == curses.KEY_DOWN:  # 向下滚动
            if self.scroll_offset > 0:
                self.scroll_offset -= 1
        elif 32 <= ch <= 126:  # 可打印字符
            self.input_buffer += chr(ch)

    def dispatch_command(self, cmd: str):
        """分发命令"""
        self.add_message(f"devkit ▸ {cmd}", self.COLOR_CYAN | curses.A_BOLD)
        self.add_message("")

        if cmd.startswith("/"):
            parts = cmd[1:].split(maxsplit=1)
            if not parts:
                return
            name = parts[0]
            args = parts[1] if len(parts) > 1 else ""

            handler = getattr(self, f"cmd_{name}", None)
            if handler:
                handler(args)
            else:
                self.add_message(f"✗ Unknown command: /{name}", self.COLOR_RED | curses.A_BOLD)
                self.add_message("")
        elif cmd.startswith("?"):
            self.cmd_ai(cmd[1:].strip())
        else:
            self.cmd_ai(cmd)

        # 自动滚动到底部
        self.scroll_offset = 0

    # ------------------------------------------------------------------ 命令处理

    def cmd_login(self, args: str):
        """登录"""
        if self.state.logged_in:
            self.add_message("✗ Already logged in", self.COLOR_RED | curses.A_BOLD)
            self.add_message("")
            return

        self.add_message("▸ Opening browser: http://localhost:53127/login", self.COLOR_BLUE | curses.A_BOLD)
        self.add_message("  Waiting for authentication...", self.COLOR_DIM)
        self.add_message("")

        self.state.logged_in = True
        self.state.account = args.strip() or "alice@example.com"
        self.state.online = True
        self.state.save()

        self.add_message("✓ login.success", self.COLOR_GREEN | curses.A_BOLD)
        self.add_message(f"  account   {self.state.account}", self.COLOR_DIM)
        self.add_message("  tier      developer", self.COLOR_DIM)
        self.add_message("")

    def cmd_logout(self, args: str):
        """登出"""
        if not self.state.logged_in:
            self.add_message("✗ Not logged in", self.COLOR_RED | curses.A_BOLD)
            self.add_message("")
            return

        self.state.logged_in = False
        self.state.account = ""
        self.state.save()

        self.add_message("✓ logout done", self.COLOR_GREEN | curses.A_BOLD)
        self.add_message("")

    def cmd_new(self, args: str):
        """新建项目"""
        if not args:
            self.add_message("✗ Usage: /new <name> [path] [template]", self.COLOR_RED | curses.A_BOLD)
            self.add_message("")
            return

        parts = args.split()
        name = parts[0]
        path = parts[1] if len(parts) > 1 else str(Path.home() / "agents" / name)
        template = parts[2] if len(parts) > 2 else "minimal"

        self.add_message(f"▸ new.scaffold target={path}  template={template}", self.COLOR_BLUE | curses.A_BOLD)
        files = ["agent.yaml", "test/cases/", "workspace/", ".trismind/"]
        for f in files:
            self.add_message(f"  ✓ {f}", self.COLOR_GREEN)
        self.add_message("")

        self.state.add_project(name, path, template)
        self.state.current_project = name
        self.state.project_path = path

        sess_id = f"sess_{len(self.state.sessions) + 1:03d}"
        ws_id = f"ws_{len(self.state.sessions) + 1:03d}"
        self.state.current_session = sess_id
        self.state.current_workspace = ws_id
        self.state.sessions[sess_id] = {
            "project": name, "workspace": ws_id, "context_pct": 2, "cost": 0.0,
        }
        self.state.save()

        self.add_message("✓ new.done", self.COLOR_GREEN | curses.A_BOLD)
        self.add_message(f"  project   {name}", self.COLOR_DIM)
        self.add_message(f"  session   {sess_id}", self.COLOR_DIM)
        self.add_message("")

    def cmd_open(self, args: str):
        """打开项目"""
        if not self.state.projects:
            self.add_message("✗ No projects found", self.COLOR_RED | curses.A_BOLD)
            self.add_message("")
            return

        if args:
            p = self.state.get_project(args)
            if not p:
                self.add_message(f"✗ Project not found: {args}", self.COLOR_RED | curses.A_BOLD)
                self.add_message("")
                return
            self._activate_project(p)
        else:
            self.add_message("Recent projects:", self.COLOR_CYAN | curses.A_BOLD)
            self.add_message("")
            for p in self.state.projects[:5]:
                self.add_message(f"  ● {p['name']}  {p['path']}", self.COLOR_GREEN)
            self.add_message("")

    def _activate_project(self, p: Dict[str, Any]):
        """激活项目"""
        self.state.current_project = p["name"]
        self.state.project_path = p["path"]
        p["last_opened"] = time.strftime("%Y-%m-%d %H:%M")
        self.state.save()

        self.add_message(f"✓ opened {p['name']}", self.COLOR_GREEN | curses.A_BOLD)
        self.add_message(f"  {p['path']}", self.COLOR_DIM)
        self.add_message("")

    def cmd_ai(self, prompt: str):
        """AI 提案"""
        if not self.state.current_project:
            self.add_message("✗ No project open", self.COLOR_RED | curses.A_BOLD)
            self.add_message("")
            return

        if not prompt:
            self.add_message("✗ Please provide a prompt", self.COLOR_RED | curses.A_BOLD)
            self.add_message("")
            return

        self.add_message("▸ ai.reasoning  正在分析需求...", self.COLOR_BLUE | curses.A_BOLD)
        self.add_message(f"  prompt: {prompt[:60]}", self.COLOR_DIM)
        self.add_message("")

        proposal = build_proposal(prompt, self.state)
        self.state.pending_proposal = proposal
        self.state.save()

        self.add_message("✎ ai.proposal", self.COLOR_MAGENTA | curses.A_BOLD)
        self.add_message("")

        if proposal.get("text"):
            for line in proposal["text"]:
                self.add_message(f"  {line}", self.COLOR_DIM)
            self.add_message("")

        for f in proposal.get("files", []):
            self.add_message(f"  + {f['path']}  +{f['added']} -{f.get('removed', 0)}", self.COLOR_GREEN)
            for prev in f.get("preview", [])[:5]:
                color = self.COLOR_GREEN if prev.startswith("+") else self.COLOR_DIM
                self.add_message(f"    {prev}", color)

        self.add_message("")
        self.add_message("  /apply     应用全部", self.COLOR_DIM)
        self.add_message("  /discard   放弃提案", self.COLOR_DIM)
        self.add_message("")

    def cmd_apply(self, args: str):
        """应用提案"""
        if not self.state.pending_proposal:
            self.add_message("✗ No pending proposal", self.COLOR_RED | curses.A_BOLD)
            self.add_message("")
            return

        prop = self.state.pending_proposal
        files = prop.get("files", [])

        for f in files:
            self.add_message(f"  ✓ {f['path']}", self.COLOR_GREEN)

        self.add_message("")
        self.add_message(f"✓ apply.done  {len(files)} file(s) written", self.COLOR_GREEN | curses.A_BOLD)
        self.add_message("")

        self.state.pending_proposal = None
        self.state.save()

    def cmd_discard(self, args: str):
        """放弃提案"""
        if not self.state.pending_proposal:
            self.add_message("✗ No pending proposal", self.COLOR_RED | curses.A_BOLD)
            self.add_message("")
            return

        self.state.pending_proposal = None
        self.state.save()

        self.add_message("⚠ 提案已放弃", self.COLOR_YELLOW | curses.A_BOLD)
        self.add_message("")

    def cmd_run(self, args: str):
        """运行"""
        if not self.state.current_project:
            self.add_message("✗ No project open", self.COLOR_RED | curses.A_BOLD)
            self.add_message("")
            return

        prompt = args.strip().strip('"').strip("'")
        self.add_message("▸ run.start", self.COLOR_BLUE | curses.A_BOLD)
        self.add_message(f"  session    {self.state.current_session}", self.COLOR_DIM)
        self.add_message(f"  workspace  {self.state.current_workspace}", self.COLOR_DIM)
        if prompt:
            self.add_message(f"  prompt     {prompt[:60]}", self.COLOR_DIM)
        self.add_message("")

        # 模拟 trace
        trace = [
            ("[00:00.112]", "▸", self.COLOR_BLUE, "session_start", "7ms"),
            ("[00:00.158]", "✓", self.COLOR_GREEN, "prompt_rendered", "tokens=1.2k"),
            ("[00:01.500]", "✓", self.COLOR_GREEN, "tool.web_search", "hits=8"),
            ("[00:02.800]", "✓", self.COLOR_GREEN, "skill.research_report", "1.4s"),
            ("[00:03.000]", "✓", self.COLOR_GREEN, "artifact.write", "report.md 18.4KB"),
            ("[00:03.500]", "✓", self.COLOR_GREEN, "run.done", "3.5s $0.03"),
        ]

        for ts, icon, color, op, detail in trace:
            self.add_message(f"{ts} {icon} {op}   {detail}", color)

        self.add_message("")
        self.add_message("✓ Run completed", self.COLOR_GREEN | curses.A_BOLD)
        self.add_message("  Artifacts: 1", self.COLOR_DIM)
        self.add_message("  workspace/output/report.md (18.4 KB)", self.COLOR_DIM)
        self.add_message("")

    def cmd_help(self, args: str):
        """帮助"""
        self.add_message("DevKit 命令清单", self.COLOR_CYAN | curses.A_BOLD)
        self.add_message("")

        groups = [
            ("账号", [
                ("/login [account]", "登录"),
                ("/logout", "登出"),
            ]),
            ("项目", [
                ("/new <name> [path]", "新建项目"),
                ("/open [name]", "打开项目"),
            ]),
            ("AI", [
                ("/ai \"<prompt>\"", "生成提案"),
                ("?<text>", "等同 /ai"),
                ("/apply", "应用提案"),
                ("/discard", "放弃提案"),
            ]),
            ("Run", [
                ("/run [\"<prompt>\"]", "运行"),
            ]),
            ("其他", [
                ("/status", "状态"),
                ("/clear", "清空"),
                ("/help", "帮助"),
                ("/exit", "退出"),
            ]),
        ]

        for title, items in groups:
            self.add_message(f"  {title}", self.COLOR_MAGENTA | curses.A_BOLD)
            for cmd, desc in items:
                self.add_message(f"    {cmd:<24} {desc}", self.COLOR_GREEN)
            self.add_message("")

    def cmd_status(self, args: str):
        """状态"""
        self.add_message("DevKit Status", self.COLOR_CYAN | curses.A_BOLD)
        self.add_message("")
        self.add_message(f"  logged_in      {self.state.logged_in}", self.COLOR_DIM)
        self.add_message(f"  account        {self.state.account or '(none)'}", self.COLOR_DIM)
        self.add_message(f"  project        {self.state.current_project or '(none)'}", self.COLOR_DIM)
        self.add_message(f"  session        {self.state.current_session or '(none)'}", self.COLOR_DIM)
        self.add_message("")

    def cmd_clear(self, args: str):
        """清空"""
        self.messages = []
        self.add_message("(stream cleared)", self.COLOR_DIM)
        self.add_message("")

    def cmd_exit(self, args: str):
        """退出"""
        self.running = False

    def cmd_quit(self, args: str):
        """退出"""
        self.running = False

    # ------------------------------------------------------------------ 主循环

    def run(self):
        """主循环"""
        self.show_banner()

        while self.running:
            self.render()
            ch = self.stdscr.getch()
            self.handle_input(ch)


def main(stdscr):
    """主入口"""
    app = DevKitApp(stdscr)
    app.run()


if __name__ == "__main__":
    try:
        curses.wrapper(main)
    except KeyboardInterrupt:
        print("\nGoodbye!")
