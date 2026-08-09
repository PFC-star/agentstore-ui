#!/usr/bin/env python3
"""
DevKit Interactive Prototype — Rich Version
============================================

使用 Rich + Prompt Toolkit 重写，兼容性更好。
技术栈参考 Claude Code 的理念：稳定的终端渲染 + 成熟的输入处理。

Run: python devkit_prototype_rich.py
"""

import json
import time
from dataclasses import dataclass, field, asdict
from typing import Optional, List, Dict, Any
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.live import Live
from rich.layout import Layout
from prompt_toolkit import PromptSession
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.keys import Keys

# ============================================================================
# STATE MANAGEMENT
# ============================================================================

STATE_FILE = Path.home() / ".devkit_prototype_state.json"
VERSION = "0.5.2-rich"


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
# UI RENDERING
# ============================================================================

class DevKitUI:
    """Rich-based UI renderer"""

    def __init__(self, state: AppState):
        self.state = state
        self.console = Console()
        self.messages: List[Text] = []

    def render_topbar(self) -> Panel:
        """渲染顶部状态栏"""
        line1 = Text()
        line1.append("TrisMind DevKit", style="bold cyan")

        if self.state.current_project:
            line1.append(f"  ·  {self.state.current_project}", style="cyan")
        else:
            line1.append("  ·  (no project)", style="dim")

        if self.state.current_session:
            line1.append(f"  ·  {self.state.current_session}", style="white")
        else:
            line1.append("  ·  (no session)", style="dim")

        if self.state.current_workspace:
            line1.append(f"  ·  {self.state.current_workspace}({self.state.workspace_mode})", style="white")
        else:
            line1.append("  ·  (no workspace)", style="dim")

        line2 = Text()
        if self.state.online:
            line2.append("Online", style="green")
        else:
            line2.append("Offline", style="bold red")

        if self.state.account:
            line2.append(f"  ·  {self.state.account}", style="white")
        else:
            line2.append("  ·  (not logged in)", style="dim")

        line2.append("  ·  IDE: not connected", style="dim")

        if self.state.current_session:
            sess = self.state.sessions.get(self.state.current_session, {})
            line2.append(f"  ·  ctx {sess.get('context_pct', 0)}%", style="dim")
            line2.append(f"  ·  ${sess.get('cost', 0):.2f}", style="dim")
        else:
            line2.append("  ·  ctx 0%  ·  $0.00", style="dim")

        content = Text()
        content.append_text(line1)
        content.append("\n")
        content.append_text(line2)

        return Panel(content, style="on #0f172a", border_style="#1e293b")

    def render_statusbar(self, hint: str = "") -> Panel:
        """渲染底部状态栏"""
        text = Text()
        text.append("-- INSERT --", style="bold green")
        text.append("   /cmd  ·  ?ai  ·  @file  ·  !bash  ·  Ctrl+C to exit", style="dim")
        if hint:
            text.append("\n")
            text.append(hint, style="cyan")
        return Panel(text, style="on #0f172a", border_style="#1e293b")

    def add_message(self, *parts):
        """添加消息到历史"""
        text = Text()
        for style, content in parts:
            if style:
                text.append(content, style=style)
            else:
                text.append(content)
        self.messages.append(text)

    def render_messages(self) -> Panel:
        """渲染消息历史"""
        content = Text()
        # 只显示最后 50 条消息
        for msg in self.messages[-50:]:
            content.append_text(msg)
            content.append("\n")
        return Panel(content, style="on #0a1020", border_style="#1e293b", title="Stream")

    def clear_messages(self):
        """清空消息历史"""
        self.messages = []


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
                    "+    keywords: { type: array, items: string, required: true }",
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
            "  - 用 /skill new <name> 启动骨架",
        ],
    }


# ============================================================================
# COMMAND HANDLERS
# ============================================================================

class Handlers:
    """命令处理器"""

    def __init__(self, app: "DevKitApp"):
        self.app = app
        self.state = app.state
        self.ui = app.ui

    def msg(self, *parts):
        self.ui.add_message(*parts)

    def blank(self):
        self.ui.add_message(("", ""))

    def info(self, text: str):
        self.msg(("bold blue", "▸ "), ("", text))

    def success(self, text: str, details: List[str] = None):
        self.msg(("bold green", "✓ "), ("", text))
        if details:
            for d in details:
                self.msg(("dim", "    " + d))
        self.blank()

    def error(self, text: str, root: str = "", suggested: List[tuple] = None):
        self.msg(("bold red", "✗ "), ("", text))
        if root:
            self.msg(("dim", "  " + root))
        if suggested:
            self.blank()
            self.msg(("dim", "Suggested:"))
            for cmd, desc in suggested:
                self.msg(("bold green", f"  {cmd}"), ("dim", "  " + desc))
        self.blank()

    def echo_command(self, cmd: str):
        self.msg(("bold cyan", "devkit ▸ "), ("", cmd))
        self.blank()

    # ------------------------------------------------------------------ auth

    def login(self, args: str = ""):
        if self.state.logged_in:
            self.error("Already logged in", f"account={self.state.account}",
                       [("/logout", "sign out")])
            return
        self.info("Opening browser: http://localhost:53127/login?state=8f3a...")
        self.msg(("dim", "  Waiting for browser authentication..."))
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

    def logout(self, args: str = ""):
        if not self.state.logged_in:
            self.error("Not logged in", "", [("/login", "sign in")])
            return
        self.state.logged_in = False
        self.state.account = ""
        self.state.save()
        self.success("logout done")

    # ------------------------------------------------------------------ projects

    def new(self, args: str = ""):
        """新建项目（简化版：直接从 args 解析）"""
        if not args:
            self.error("Usage: /new <name> [path] [template]", "",
                       [("/new my-agent", "create with default settings")])
            return

        parts = args.split()
        name = parts[0]
        path = parts[1] if len(parts) > 1 else str(Path.home() / "agents" / name)
        template = parts[2] if len(parts) > 2 else "minimal"

        self.info(f"new.scaffold target={path}  template={template}")
        files = [
            "agent.yaml          (stub)",
            "test/cases/         (empty)",
            "workspace/          (empty)",
            ".trismind/          (config + index)",
        ]
        for f in files:
            self.msg(("bold green", "  ✓ "), ("dim", f))
        self.blank()

        self.state.add_project(name, path, template)
        self.state.current_project = name
        self.state.project_path = path

        sess_id = f"sess_{len(self.state.sessions) + 1:03d}"
        ws_id = f"ws_{len(self.state.sessions) + 1:03d}"
        self.state.current_session = sess_id
        self.state.current_workspace = ws_id
        self.state.workspace_mode = "append"
        self.state.sessions[sess_id] = {
            "project": name, "workspace": ws_id, "context_pct": 2, "cost": 0.0,
        }
        self.state.save()

        self.success("new.done", [
            f"project       {name}",
            f"session       {sess_id} (auto-created)",
            f"workspace     {ws_id} (mode=append, fresh)",
        ])

    def open(self, args: str = ""):
        if not self.state.projects:
            self.error("No projects found", "", [("/new", "create one")])
            return
        target = args.strip()
        if target:
            p = self.state.get_project(target)
            if not p:
                self.error(f"未找到项目 {target}")
                return
            self._activate_project(p)
            return

        self.msg(("bold cyan", "Recent projects:"))
        self.blank()
        for i, p in enumerate(self.state.projects[:8]):
            marker = "●" if i == 0 else "○"
            color = "bold green" if i == 0 else "dim"
            self.msg(
                (color, f"  {marker} "),
                ("", p["name"]),
                ("dim", f"   {p['state']}   {p['path']}"),
            )
        self.blank()

    def _activate_project(self, p: Dict[str, Any]):
        self.state.current_project = p["name"]
        self.state.project_path = p["path"]
        p["last_opened"] = time.strftime("%Y-%m-%d %H:%M")
        if not self.state.current_session:
            sess_id = f"sess_{len(self.state.sessions) + 1:03d}"
            ws_id = f"ws_{len(self.state.sessions) + 1:03d}"
            self.state.current_session = sess_id
            self.state.current_workspace = ws_id
            self.state.workspace_mode = "append"
            self.state.sessions[sess_id] = {
                "project": p["name"], "workspace": ws_id,
                "context_pct": 1, "cost": 0.0,
            }
        self.state.save()
        self.success(f"opened {p['name']}", [p["path"]])

    def doctor(self, args: str = ""):
        if not self.state.current_project:
            self.error("No project open")
            return
        self.info(f"doctor.run  project={self.state.current_project}")
        rows = [
            ("✓", "bold green", "runtime", "python 3.11.8  ok"),
            ("✓", "bold green", "devkit", f"v{VERSION}  ok"),
            ("✓", "bold green", "agent.yaml", "schema ok"),
            ("✓" if self.state.skills else "⚠", "bold green" if self.state.skills else "bold yellow",
             "skills", f"{len(self.state.skills)} found"),
        ]
        for sym, color, name, val in rows:
            self.msg((color, f"  {sym} "), ("", f"{name:<22}"), ("dim", val))
        self.blank()

    # ------------------------------------------------------------------ AI

    def ai(self, prompt: str = ""):
        if not self.state.current_project:
            self.error("No project open", "AI 需要项目上下文",
                       [("/new", "新建项目"), ("/open", "打开项目")])
            return
        prompt = prompt.strip()
        if not prompt:
            self.error("请提供 prompt")
            return

        self.info("ai.reasoning  正在分析需求...")
        self.msg(("dim", f"  prompt: {prompt[:80]}"))
        self.blank()

        proposal = build_proposal(prompt, self.state)
        self.state.pending_proposal = proposal
        self.state.save()

        self.msg(("bold magenta", "✎ "), ("", "ai.proposal"),
                 ("dim", f"  files={len(proposal.get('files', []))}"))
        self.blank()

        if proposal.get("text"):
            for line in proposal["text"]:
                self.msg(("dim", "  " + line))
            self.blank()

        for f in proposal.get("files", []):
            self.msg(
                ("bold green", "  + "),
                ("", f["path"]),
                ("dim", f"   +{f['added']} -{f.get('removed', 0)}"),
            )
            for prev in f.get("preview", [])[:8]:
                color = "bold green" if prev.startswith("+") else "bold red" if prev.startswith("-") else "dim"
                self.msg((color, "    " + prev))
        self.blank()
        self.msg(("dim", "  /apply              应用全部"))
        self.msg(("dim", "  /discard            放弃本次提案"))
        self.blank()

    def apply(self, args: str = ""):
        prop = self.state.pending_proposal
        if not prop:
            self.error("No pending proposal")
            return

        files = prop.get("files", [])
        for f in files:
            self.msg(
                ("dim", "  "), ("", f["path"]),
                ("dim", f"   +{f['added']} -{f.get('removed', 0)}"),
                ("bold green", "    [applied]"),
            )
        self.blank()

        self.state.pending_proposal = None
        self.state.save()
        self.success(f"apply.done  {len(files)} file{'s' if len(files) != 1 else ''} written")

    def discard(self, args: str = ""):
        if not self.state.pending_proposal:
            self.error("No pending proposal")
            return
        self.state.pending_proposal = None
        self.state.save()
        self.msg(("bold yellow", "⚠ "), ("", "提案已放弃"))
        self.blank()

    # ------------------------------------------------------------------ run

    def run(self, args: str = ""):
        if not self.state.current_project:
            self.error("No project open")
            return

        prompt = args.strip().strip('"').strip("'")
        self.info("run.start")
        self.msg(("dim", "  session    "), ("", self.state.current_session or "(none)"))
        self.msg(("dim", "  workspace  "), ("", f"{self.state.current_workspace} ({self.state.workspace_mode})"))
        if prompt:
            self.msg(("dim", "  prompt     "), ("", prompt[:80]))
        self.blank()

        # 模拟 trace
        trace = [
            ("00:00.112", "▸", "bold blue", "session_start", "7ms"),
            ("00:00.158", "✓", "bold green", "prompt_rendered", "layers=4 tokens=1.2k"),
            ("00:01.500", "✓", "bold green", "tool.web_search", "hits=8"),
            ("00:02.800", "✓", "bold green", "skill.research_report", "1.4s"),
            ("00:03.000", "✓", "bold green", "artifact.write", "workspace/output/report.md  18.4 KB"),
            ("00:03.500", "✓", "bold green", "run.done", "duration=3.5s  tokens=2,820  cost=$0.03"),
        ]

        for ts, icon, color, op, detail in trace:
            self.msg(("dim", f"[{ts}] "), (color, f"{icon} "), ("", op), ("dim", f"   {detail}"))
        self.blank()

        self.success("Run completed", [
            "Artifacts: 1",
            "  workspace/output/report.md  (18.4 KB)",
        ])

    def artifacts(self, args: str = ""):
        if not self.state.current_workspace:
            self.error("No workspace")
            return
        self.msg(("bold cyan", f"Workspace: {self.state.current_workspace}"))
        self.blank()
        self.msg(("bold green", "  ● "), ("", "report.md"), ("dim", "  18.4 KB   3s ago"))
        self.blank()

    # ------------------------------------------------------------------ misc

    def help(self, args: str = ""):
        self.msg(("bold cyan", "DevKit 命令清单"))
        self.blank()
        groups = [
            ("账号", [
                ("/login [account]", "登录开发者中心"),
                ("/logout", "登出"),
            ]),
            ("项目", [
                ("/new <name> [path] [template]", "新建项目"),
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
                ("/clear", "清空 stream"),
                ("/help", "本帮助"),
                ("/exit", "退出"),
            ]),
        ]
        for title, items in groups:
            self.msg(("bold magenta", f"  {title}"))
            for cmd, desc in items:
                self.msg(("bold green", f"    {cmd:<32}"), ("dim", desc))
            self.blank()

    def status(self, args: str = ""):
        s = self.state
        rows = [
            ("logged_in", str(s.logged_in)),
            ("account", s.account or "(none)"),
            ("project", s.current_project or "(none)"),
            ("session", s.current_session or "(none)"),
            ("workspace", f"{s.current_workspace} ({s.workspace_mode})" if s.current_workspace else "(none)"),
        ]
        self.msg(("bold cyan", "DevKit Status"))
        self.blank()
        for k, v in rows:
            self.msg(("dim", f"  {k:<18}"), ("", v))
        self.blank()

    def clear(self, args: str = ""):
        self.ui.clear_messages()
        self.msg(("dim", "(stream cleared)"))
        self.blank()

    def exit_(self, args: str = ""):
        self.app.running = False


# ============================================================================
# MAIN APP
# ============================================================================

class DevKitApp:
    """DevKit Rich-based App"""

    def __init__(self):
        self.state = AppState.load()
        self.ui = DevKitUI(self.state)
        self.handlers = Handlers(self)
        self.running = True
        self.hint = ""

    def show_banner(self):
        if not self.state.logged_in:
            self.ui.add_message(("", f"TrisMind DevKit v{VERSION}"))
            self.ui.add_message(("", ""))
            self.ui.add_message(("dim", "DevKit 是 TrisMind Agent Store 的本地开发台。"))
            self.ui.add_message(("", ""))
            self.ui.add_message(("bold cyan", "  Agent     "), ("dim", "一个可被调用的智能体"))
            self.ui.add_message(("bold cyan", "  Session   "), ("dim", "一次连续对话的上下文"))
            self.ui.add_message(("bold cyan", "  Workspace "), ("dim", "一次运行的产物目录"))
            self.ui.add_message(("", ""))
            self.ui.add_message(("dim", "下一步："))
            self.ui.add_message(("bold green", "  /login    "), ("dim", "连接到开发者中心"))
            self.ui.add_message(("bold green", "  /new <name>"), ("dim", "新建 Agent 项目"))
            self.ui.add_message(("bold green", "  /help     "), ("dim", "查看完整命令"))
            self.ui.add_message(("", ""))
            self.hint = "Try: /login"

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

            handler = getattr(self.handlers, name, None)
            if handler and callable(handler):
                handler(args)
            else:
                self.handlers.error(f"Unknown command: /{name}", "",
                                   [("/help", "查看全部命令")])
        elif cmd.startswith("?"):
            self.handlers.ai(cmd[1:].strip())
        else:
            self.handlers.ai(cmd)

    def run(self):
        """主循环"""
        console = self.ui.console

        # 显示 banner
        self.show_banner()

        # 创建 prompt session
        session = PromptSession()

        try:
            while self.running:
                # 渲染界面
                console.clear()
                console.print(self.ui.render_topbar())
                console.print(self.ui.render_messages())
                console.print(self.ui.render_statusbar(self.hint))

                # 获取输入
                try:
                    cmd = session.prompt("devkit ▸ ", style="bold green")
                    self.dispatch(cmd)
                except KeyboardInterrupt:
                    self.running = False
                except EOFError:
                    self.running = False

        finally:
            console.print("\n[dim]Goodbye![/dim]\n")


if __name__ == "__main__":
    app = DevKitApp()
    app.run()
