#!/usr/bin/env python3
"""
DevKit Interactive Prototype — Simple ANSI Version
===================================================

LEGACY / NOT CURRENT:
当前 DevKit 主实现是 `原型/devkit/`。本文件只作为早期简单 ANSI 原型留档，
不再作为命令矩阵、MCP 流程或开发者旅程的实现依据。

使用 ANSI 转义序列 + 标准输入输出，最大兼容性。
无需任何第三方库，纯 Python 标准库实现。

Run: python devkit_prototype_simple.py
"""

import json
import sys
import time
from dataclasses import dataclass, field, asdict
from typing import Optional, List, Dict, Any
from pathlib import Path

# ============================================================================
# ANSI 颜色代码
# ============================================================================

class Colors:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"

    BLACK = "\033[30m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    MAGENTA = "\033[35m"
    CYAN = "\033[36m"
    WHITE = "\033[37m"

    BG_BLACK = "\033[40m"
    BG_BLUE = "\033[44m"

    CLEAR_SCREEN = "\033[2J\033[H"
    CLEAR_LINE = "\033[2K"


# ============================================================================
# STATE MANAGEMENT
# ============================================================================

STATE_FILE = Path.home() / ".devkit_prototype_state.json"
VERSION = "0.5.4-simple"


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
                    "+  inputs:",
                    "+    industry: { type: string, required: true }",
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
# UI HELPERS
# ============================================================================

def print_colored(text: str, color: str = "", bold: bool = False, dim: bool = False):
    """打印带颜色的文本"""
    prefix = ""
    if bold:
        prefix += Colors.BOLD
    if dim:
        prefix += Colors.DIM
    prefix += color

    print(f"{prefix}{text}{Colors.RESET}")


def print_topbar(state: AppState):
    """打印顶部状态栏"""
    # 第一行
    line1_parts = [
        (Colors.CYAN + Colors.BOLD, "TrisMind DevKit"),
        (Colors.CYAN, f"  ·  {state.current_project or '(no project)'}"),
        (Colors.WHITE, f"  ·  {state.current_session or '(no session)'}"),
    ]

    if state.current_workspace:
        line1_parts.append((Colors.WHITE, f"  ·  {state.current_workspace}"))

    line1 = "".join(color + text for color, text in line1_parts) + Colors.RESET
    print(line1)

    # 第二行
    status_color = Colors.GREEN if state.online else Colors.RED
    line2_parts = [
        (status_color, "Online" if state.online else "Offline"),
        (Colors.WHITE, f"  ·  {state.account or '(not logged in)'}"),
        (Colors.DIM, "  ·  IDE: not connected"),
    ]

    if state.current_session:
        sess = state.sessions.get(state.current_session, {})
        line2_parts.append((Colors.DIM, f"  ·  ctx {sess.get('context_pct', 0)}%"))
        line2_parts.append((Colors.DIM, f"  ·  ${sess.get('cost', 0):.2f}"))

    line2 = "".join(color + text for color, text in line2_parts) + Colors.RESET
    print(line2)

    # 分隔线
    print(Colors.DIM + "─" * 80 + Colors.RESET)
    print()


def print_statusbar():
    """打印底部状态栏"""
    print()
    print(Colors.DIM + "─" * 80 + Colors.RESET)
    print(Colors.GREEN + Colors.BOLD + "-- INSERT --" + Colors.RESET +
          Colors.DIM + "   /cmd  ·  ?ai  ·  @file  ·  !bash  ·  Ctrl+C to exit" + Colors.RESET)


# ============================================================================
# COMMAND HANDLERS
# ============================================================================

class Handlers:
    """命令处理器"""

    def __init__(self, state: AppState):
        self.state = state

    def msg(self, text: str, color: str = "", bold: bool = False, dim: bool = False):
        """打印消息"""
        print_colored(text, color, bold, dim)

    def blank(self):
        """空行"""
        print()

    def info(self, text: str):
        """信息"""
        self.msg(f"▸ {text}", Colors.BLUE, bold=True)

    def success(self, text: str, details: List[str] = None):
        """成功"""
        self.msg(f"✓ {text}", Colors.GREEN, bold=True)
        if details:
            for d in details:
                self.msg(f"    {d}", dim=True)
        self.blank()

    def error(self, text: str, root: str = "", suggested: List[tuple] = None):
        """错误"""
        self.msg(f"✗ {text}", Colors.RED, bold=True)
        if root:
            self.msg(f"  {root}", dim=True)
        if suggested:
            self.blank()
            self.msg("Suggested:", dim=True)
            for cmd, desc in suggested:
                self.msg(f"  {cmd}", Colors.GREEN, bold=True)
                self.msg(f"    {desc}", dim=True)
        self.blank()

    def echo_command(self, cmd: str):
        """回显命令"""
        self.msg(f"devkit ▸ {cmd}", Colors.CYAN, bold=True)
        self.blank()

    # ------------------------------------------------------------------ 命令

    def cmd_login(self, args: str):
        """登录"""
        if self.state.logged_in:
            self.error("Already logged in", f"account={self.state.account}",
                       [("/logout", "sign out")])
            return

        self.info("Opening browser: http://localhost:53127/login?state=8f3a...")
        self.msg("  Waiting for browser authentication...", dim=True)
        self.blank()

        self.state.logged_in = True
        self.state.account = args.strip() or "alice@example.com"
        self.state.online = True
        self.state.save()

        self.success("login.success", [
            f"account   {self.state.account}",
            "tier      developer",
            "mode      Online",
        ])

    def cmd_logout(self, args: str):
        """登出"""
        if not self.state.logged_in:
            self.error("Not logged in", "", [("/login", "sign in")])
            return

        self.state.logged_in = False
        self.state.account = ""
        self.state.save()
        self.success("logout done")

    def cmd_new(self, args: str):
        """新建项目"""
        if not args:
            self.error("Usage: /new <name> [path] [template]", "",
                       [("/new my-agent", "create with default settings")])
            return

        parts = args.split()
        name = parts[0]
        path = parts[1] if len(parts) > 1 else str(Path.home() / "agents" / name)
        template = parts[2] if len(parts) > 2 else "minimal"

        self.info(f"new.scaffold target={path}  template={template}")
        files = ["agent.yaml", "test/cases/", "workspace/", ".trismind/"]
        for f in files:
            self.msg(f"  ✓ {f}", Colors.GREEN)
        self.blank()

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

        self.success("new.done", [
            f"project   {name}",
            f"session   {sess_id} (auto-created)",
            f"workspace {ws_id} (mode=append, fresh)",
        ])

    def cmd_open(self, args: str):
        """打开项目"""
        if not self.state.projects:
            self.error("No projects found", "", [("/new", "create one")])
            return

        if args:
            p = self.state.get_project(args)
            if not p:
                self.error(f"Project not found: {args}")
                return
            self._activate_project(p)
        else:
            self.msg("Recent projects:", Colors.CYAN, bold=True)
            self.blank()
            for p in self.state.projects[:5]:
                self.msg(f"  ● {p['name']}  {p['path']}", Colors.GREEN)
            self.blank()

    def _activate_project(self, p: Dict[str, Any]):
        """激活项目"""
        self.state.current_project = p["name"]
        self.state.project_path = p["path"]
        p["last_opened"] = time.strftime("%Y-%m-%d %H:%M")

        if not self.state.current_session:
            sess_id = f"sess_{len(self.state.sessions) + 1:03d}"
            ws_id = f"ws_{len(self.state.sessions) + 1:03d}"
            self.state.current_session = sess_id
            self.state.current_workspace = ws_id
            self.state.sessions[sess_id] = {
                "project": p["name"], "workspace": ws_id,
                "context_pct": 1, "cost": 0.0,
            }

        self.state.save()
        self.success(f"opened {p['name']}", [p["path"]])

    def cmd_doctor(self, args: str):
        """环境检查"""
        if not self.state.current_project:
            self.error("No project open")
            return

        self.info(f"doctor.run  project={self.state.current_project}")

        checks = [
            ("✓", Colors.GREEN, "runtime", "python 3.11+  ok"),
            ("✓", Colors.GREEN, "devkit", f"v{VERSION}  ok"),
            ("✓", Colors.GREEN, "agent.yaml", "schema ok"),
        ]

        for sym, color, name, val in checks:
            self.msg(f"  {sym} {name:<22} {val}", color)

        self.blank()

    def cmd_ai(self, prompt: str):
        """AI 提案"""
        if not self.state.current_project:
            self.error("No project open", "AI 需要项目上下文",
                       [("/new <name>", "新建项目"), ("/open", "打开项目")])
            return

        if not prompt:
            self.error("Please provide a prompt")
            return

        self.info("ai.reasoning  正在分析需求...")
        self.msg(f"  prompt: {prompt[:60]}", dim=True)
        self.blank()

        proposal = build_proposal(prompt, self.state)
        self.state.pending_proposal = proposal
        self.state.save()

        self.msg("✎ ai.proposal", Colors.MAGENTA, bold=True)
        self.blank()

        if proposal.get("text"):
            for line in proposal["text"]:
                self.msg(f"  {line}", dim=True)
            self.blank()

        for f in proposal.get("files", []):
            self.msg(f"  + {f['path']}  +{f['added']} -{f.get('removed', 0)}", Colors.GREEN)
            for prev in f.get("preview", [])[:5]:
                color = Colors.GREEN if prev.startswith("+") else Colors.DIM
                self.msg(f"    {prev}", color)

        self.blank()
        self.msg("  /apply     应用全部", dim=True)
        self.msg("  /discard   放弃提案", dim=True)
        self.blank()

    def cmd_apply(self, args: str):
        """应用提案"""
        if not self.state.pending_proposal:
            self.error("No pending proposal")
            return

        prop = self.state.pending_proposal
        files = prop.get("files", [])

        for f in files:
            self.msg(f"  ✓ {f['path']}", Colors.GREEN)

        self.blank()
        self.success(f"apply.done  {len(files)} file(s) written")

        self.state.pending_proposal = None
        self.state.save()

    def cmd_discard(self, args: str):
        """放弃提案"""
        if not self.state.pending_proposal:
            self.error("No pending proposal")
            return

        self.state.pending_proposal = None
        self.state.save()
        self.msg("⚠ 提案已放弃", Colors.YELLOW, bold=True)
        self.blank()

    def cmd_run(self, args: str):
        """运行"""
        if not self.state.current_project:
            self.error("No project open")
            return

        prompt = args.strip().strip('"').strip("'")
        self.info("run.start")
        self.msg(f"  session    {self.state.current_session}", dim=True)
        self.msg(f"  workspace  {self.state.current_workspace}", dim=True)
        if prompt:
            self.msg(f"  prompt     {prompt[:60]}", dim=True)
        self.blank()

        # 模拟 trace
        trace = [
            ("[00:00.112]", "▸", Colors.BLUE, "session_start", "7ms"),
            ("[00:00.158]", "✓", Colors.GREEN, "prompt_rendered", "tokens=1.2k"),
            ("[00:01.500]", "✓", Colors.GREEN, "tool.web_search", "hits=8"),
            ("[00:02.800]", "✓", Colors.GREEN, "skill.research_report", "1.4s"),
            ("[00:03.000]", "✓", Colors.GREEN, "artifact.write", "report.md 18.4KB"),
            ("[00:03.500]", "✓", Colors.GREEN, "run.done", "3.5s $0.03"),
        ]

        for ts, icon, color, op, detail in trace:
            self.msg(f"{ts} {icon} {op}   {detail}", color)

        self.blank()
        self.success("Run completed", [
            "Artifacts: 1",
            "  workspace/output/report.md (18.4 KB)",
        ])

    def cmd_artifacts(self, args: str):
        """查看产物"""
        if not self.state.current_workspace:
            self.error("No workspace")
            return

        self.msg(f"Workspace: {self.state.current_workspace}", Colors.CYAN, bold=True)
        self.blank()
        self.msg("  ● report.md  18.4 KB   3s ago", Colors.GREEN)
        self.blank()

    def cmd_help(self, args: str):
        """帮助"""
        self.msg("DevKit 命令清单", Colors.CYAN, bold=True)
        self.blank()

        groups = [
            ("账号", [
                ("/login [account]", "登录开发者中心"),
                ("/logout", "登出"),
            ]),
            ("项目", [
                ("/new <name> [path]", "新建项目"),
                ("/open [name]", "打开项目"),
                ("/doctor", "环境自检"),
            ]),
            ("AI 提案", [
                ("/ai \"<prompt>\"", "生成 AI 提案"),
                ("?<text>", "等同 /ai"),
                ("/apply", "应用提案"),
                ("/discard", "放弃提案"),
            ]),
            ("Run", [
                ("/run [\"<prompt>\"]", "运行"),
                ("/artifacts", "查看产物"),
            ]),
            ("其他", [
                ("/status", "状态摘要"),
                ("/clear", "清空屏幕"),
                ("/help", "本帮助"),
                ("/exit", "退出"),
            ]),
        ]

        for title, items in groups:
            self.msg(f"  {title}", Colors.MAGENTA, bold=True)
            for cmd, desc in items:
                self.msg(f"    {cmd:<28} {desc}", Colors.GREEN)
            self.blank()

    def cmd_status(self, args: str):
        """状态"""
        self.msg("DevKit Status", Colors.CYAN, bold=True)
        self.blank()

        rows = [
            ("logged_in", str(self.state.logged_in)),
            ("account", self.state.account or "(none)"),
            ("project", self.state.current_project or "(none)"),
            ("session", self.state.current_session or "(none)"),
            ("workspace", f"{self.state.current_workspace} ({self.state.workspace_mode})"
                         if self.state.current_workspace else "(none)"),
        ]

        for k, v in rows:
            self.msg(f"  {k:<18} {v}", dim=True)

        self.blank()

    def cmd_clear(self, args: str):
        """清空屏幕"""
        print(Colors.CLEAR_SCREEN, end='')
        self.msg("(screen cleared)", dim=True)
        self.blank()

    def cmd_exit(self, args: str):
        """退出"""
        raise SystemExit(0)

    def cmd_quit(self, args: str):
        """退出"""
        raise SystemExit(0)


# ============================================================================
# MAIN APP
# ============================================================================

class DevKitApp:
    """DevKit Simple ANSI App"""

    def __init__(self):
        self.state = AppState.load()
        self.handlers = Handlers(self.state)
        self.running = True

    def show_banner(self):
        """显示欢迎信息"""
        if not self.state.logged_in:
            print_colored(f"TrisMind DevKit v{VERSION}", Colors.CYAN, bold=True)
            print()
            print_colored("DevKit 是 TrisMind Agent Store 的本地开发台。", dim=True)
            print()
            print_colored("  Agent      一个可被调用的智能体", Colors.CYAN)
            print_colored("  Session    一次连续对话的上下文", Colors.CYAN)
            print_colored("  Workspace  一次运行的产物目录", Colors.CYAN)
            print()
            print_colored("下一步：", dim=True)
            print_colored("  /login     连接到开发者中心", Colors.GREEN)
            print_colored("  /new <name> 新建 Agent 项目", Colors.GREEN)
            print_colored("  /help      查看完整命令", Colors.GREEN)
            print()

    def dispatch(self, cmd: str):
        """分发命令"""
        cmd = cmd.strip()
        if not cmd:
            return

        self.handlers.echo_command(cmd)

        if cmd.startswith("/"):
            parts = cmd[1:].split(maxsplit=1)
            if not parts:
                return
            name = parts[0]
            args = parts[1] if len(parts) > 1 else ""

            handler = getattr(self.handlers, f"cmd_{name}", None)
            if handler:
                handler(args)
            else:
                self.handlers.error(f"Unknown command: /{name}", "",
                                   [("/help", "查看全部命令")])
        elif cmd.startswith("?"):
            self.handlers.cmd_ai(cmd[1:].strip())
        else:
            self.handlers.cmd_ai(cmd)

    def run(self):
        """主循环"""
        print_topbar(self.state)
        self.show_banner()
        print_statusbar()

        try:
            while self.running:
                print()
                prompt = Colors.GREEN + Colors.BOLD + "devkit ▸ " + Colors.RESET
                try:
                    cmd = input(prompt)
                    print()
                    self.dispatch(cmd)
                    print_statusbar()
                except EOFError:
                    break
        except KeyboardInterrupt:
            print()
            print_colored("\nGoodbye!", dim=True)
        except SystemExit:
            print()
            print_colored("Goodbye!", dim=True)


if __name__ == "__main__":
    app = DevKitApp()
    app.run()
