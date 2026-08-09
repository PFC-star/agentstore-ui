#!/usr/bin/env python3
"""
DevKit Interactive Prototype — Batch A
=======================================

Mac 终端可演示的 Agent 开发台 TUI 原型。
覆盖 J1 主链路：login → new → ?自然语言设计 → /apply → /run "<prompt>" → /artifacts。

设计哲学：终端原生精度
- 近黑底色 + 单色高亮
- 等宽排版
- Vim 风格 PLAN 模式（只读浏览，不再与 AI 模式耦合）
- 状态持久化到 ~/.devkit_prototype_state.json
- 除 /run 内核（waterfall 时序、token、cost、产物文件内容）mock 外，全部命令真实可交互

Run: python devkit_prototype.py
"""

import json
import time
from dataclasses import dataclass, field, asdict
from typing import Optional, List, Dict, Any, Callable
from pathlib import Path

from textual.app import App, ComposeResult
from textual.containers import ScrollableContainer, Horizontal
from textual.widgets import Static, Input, Label
from textual.binding import Binding
from rich.text import Text


# ============================================================================
# DESIGN SYSTEM
# ============================================================================

COLORS = {
    "bg": "#0a1020",
    "panel": "#0f172a",
    "line": "#1e293b",
    "text": "#e5eefc",
    "muted": "#94a3b8",
    "green": "#34d399",
    "blue": "#60a5fa",
    "yellow": "#fbbf24",
    "red": "#f87171",
    "cyan": "#22d3ee",
    "magenta": "#c084fc",
}

STATE_FILE = Path.home() / ".devkit_prototype_state.json"
VERSION = "0.5.1"


# ============================================================================
# STATE MANAGEMENT
# ============================================================================

@dataclass
class AppState:
    """全局应用状态，自动 JSON 持久化"""
    # auth
    logged_in: bool = False
    account: str = ""
    online: bool = True

    # project
    current_project: Optional[str] = None
    project_path: Optional[str] = None
    projects: List[Dict[str, Any]] = field(default_factory=list)

    # session / workspace
    current_session: Optional[str] = None
    current_workspace: Optional[str] = None
    workspace_mode: str = "append"
    sessions: Dict[str, Dict[str, Any]] = field(default_factory=dict)

    # mode (Vim 风格 PLAN：只读浏览；与 AI 无耦合)
    edit_mode: str = "INSERT"        # INSERT / NORMAL
    plan_mode_active: bool = False   # PLAN：全局只读浏览模式

    # assets
    skills: List[Dict[str, Any]] = field(default_factory=list)
    tools: List[Dict[str, Any]] = field(default_factory=list)
    prompts: List[Dict[str, Any]] = field(default_factory=list)
    mcps: List[Dict[str, Any]] = field(default_factory=list)
    env_vars: Dict[str, str] = field(default_factory=dict)

    # versions / submissions
    current_version: str = "0.0.0"
    submissions: List[Dict[str, Any]] = field(default_factory=list)

    # AI proposal pipeline（待 /apply 应用的 AI 提案）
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
                # tolerate forward-compat: drop unknown keys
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
# UI COMPONENTS
# ============================================================================

class Topbar(Static):
    """顶部状态条：项目 / session / workspace / 在线状态 / 账号 / IDE / ctx / cost"""

    def __init__(self, state: AppState):
        super().__init__()
        self.state = state

    def render(self):
        # line 1
        l1 = Text()
        l1.append("TrisMind DevKit", style="bold cyan")
        if self.state.current_project:
            l1.append(f"  ·  {self.state.current_project}", style="cyan")
        else:
            l1.append("  ·  (no project)", style="dim")
        if self.state.current_session:
            l1.append(f"  ·  {self.state.current_session}", style="white")
        else:
            l1.append("  ·  (no session)", style="dim")
        if self.state.current_workspace:
            l1.append(
                f"  ·  {self.state.current_workspace}({self.state.workspace_mode})",
                style="white",
            )
        else:
            l1.append("  ·  (no workspace)", style="dim")
        if self.state.submissions:
            sub = self.state.submissions[-1]
            badge_style = "yellow" if sub["status"] == "pending_review" else "green"
            l1.append(f"  ·  review:{sub['status']}", style=badge_style)

        # line 2
        l2 = Text()
        if self.state.online:
            l2.append("Online", style="green")
        else:
            l2.append("Offline", style="bold red")

        if self.state.account:
            l2.append(f"  ·  {self.state.account}", style="white")
        else:
            l2.append("  ·  (not logged in)", style="dim")

        l2.append("  ·  IDE: not connected", style="dim")

        if self.state.current_session:
            sess = self.state.sessions.get(self.state.current_session, {})
            l2.append(f"  ·  ctx {sess.get('context_pct', 0)}%", style="dim")
            l2.append(f"  ·  ${sess.get('cost', 0):.2f}", style="dim")
        else:
            l2.append("  ·  ctx 0%  ·  $0.00", style="dim")

        out = Text()
        out.append_text(l1)
        out.append("\n")
        out.append_text(l2)
        return out


class StreamMessage(Static):
    """单条消息：序列 (style_name, content)"""

    def __init__(self, lines: List[tuple]):
        super().__init__()
        self.lines = lines

    def render(self):
        text = Text()
        for style_name, content in self.lines:
            if style_name == "green":
                text.append(content, style="bold green")
            elif style_name == "cyan":
                text.append(content, style="bold cyan")
            elif style_name == "yellow":
                text.append(content, style="bold yellow")
            elif style_name == "red":
                text.append(content, style="bold red")
            elif style_name == "blue":
                text.append(content, style="bold blue")
            elif style_name == "magenta":
                text.append(content, style="bold magenta")
            elif style_name == "muted":
                text.append(content, style="dim")
            elif style_name == "":
                text.append(content + "\n", style="white")
            elif style_name == "raw":
                text.append(content, style="white")
            else:
                text.append(content, style="white")
        return text


class Stream(ScrollableContainer):
    """消息流（自动滚动到底）"""

    def add(self, lines: List[tuple]):
        self.mount(StreamMessage(lines))
        self.scroll_end(animate=False)


class Statusbar(Static):
    """底部状态条：模式 + 即时提示 + Suggested 行"""

    def __init__(self, state: AppState):
        super().__init__()
        self.state = state
        self.hint: str = ""

    def render(self):
        if self.state.plan_mode_active:
            mode = "PLAN"
            color = "yellow"
            hint = "Read-only browsing  ·  Shift+Tab to exit"
        elif self.state.edit_mode == "NORMAL":
            mode = "NORMAL"
            color = "blue"
            hint = "j/k move  ·  Enter expand  ·  i for INSERT"
        else:
            mode = "INSERT"
            color = "green"
            hint = "/cmd  ·  ?ai  ·  @file  ·  !bash  ·  Esc for NORMAL"

        text = Text()
        text.append(f"-- {mode} --", style=f"bold {color}")
        text.append("   " + hint, style="dim")
        if self.hint:
            text.append("\n")
            text.append(self.hint, style="cyan")
        return text

    def set_hint(self, hint: str):
        self.hint = hint
        self.refresh()


# ============================================================================
# COMMAND REGISTRY
# ============================================================================

@dataclass
class Command:
    name: str
    handler: Callable
    summary: str
    requires_login: bool = False
    requires_project: bool = False
    requires_online: bool = False
    requires_workspace: bool = False
    blocked_in_plan: bool = False    # PLAN 只读模式下禁止


# ============================================================================
# AI MOCK PROPOSALS
# ============================================================================

def build_proposal(prompt: str, state: AppState) -> Dict[str, Any]:
    """根据 prompt 关键词产出 mock 提案。返回 dict 供 /apply 消费。"""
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
                    "+  outputs:",
                    "+    table: { type: file, path: comparison-table.md }",
                    "+  skills:",
                    "+    - research_planner",
                    "+    - table_composer",
                    "+  tools:",
                    "+    - web_search",
                    "+    - url_fetcher",
                    "+  prompts:",
                    "+    system: prompts/system.md",
                    "+    user:   prompts/user.md",
                    "-  (旧 stub 已替换)",
                ]},
            ],
        }
    if "generate all" in p or "批量" in p or "全部" in p or "整套" in p:
        return {
            "kind": "scaffold_all",
            "summary": "批量生成 skill / tool / prompt 骨架",
            "files": [
                {"path": "skills/research_planner.skill.yaml", "added": 28, "removed": 0},
                {"path": "skills/research_planner.md", "added": 54, "removed": 0},
                {"path": "skills/table_composer.skill.yaml", "added": 22, "removed": 0},
                {"path": "skills/table_composer.md", "added": 38, "removed": 0},
                {"path": "tools/web_search.tool.yaml", "added": 31, "removed": 0,
                 "note": "需要 BING_API_KEY，请稍后 /env set 配置"},
                {"path": "tools/url_fetcher.tool.yaml", "added": 24, "removed": 0},
                {"path": "prompts/system.md", "added": 41, "removed": 0},
                {"path": "prompts/user.md", "added": 16, "removed": 0},
            ],
            "side_effects": {
                "skills": ["research_planner", "table_composer"],
                "tools": ["web_search", "url_fetcher"],
                "prompts": ["system", "user"],
            },
        }
    if "skill" in p:
        return {
            "kind": "scaffold_skill",
            "summary": "生成 research_report skill",
            "files": [
                {"path": "skills/research_report.py", "added": 64, "removed": 0},
                {"path": "skills/research_report/prompt.md", "added": 18, "removed": 0},
            ],
            "side_effects": {"skills": ["research_report"]},
        }
    if "fix" in p or "修复" in p:
        return {
            "kind": "fix",
            "summary": "AI 提议修复方案",
            "files": [
                {"path": "skills/research_planner.skill.yaml", "added": 12, "removed": 2,
                 "preview": [
                     "+  inputs:",
                     "+    keywords:",
                     "+      type: array",
                     "+      minItems: 1",
                     "+  preconditions:",
                     "+    - when: keywords | length == 0",
                     "+      raise: INPUT_INVALID  \"keywords cannot be empty\"",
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
    """所有命令的处理器集合。所有方法都依赖 self.app 把消息打到 stream / 状态条。"""

    def __init__(self, app: "DevKitApp"):
        self.app = app
        self.state = app.state

    # ------------------------------------------------------------------ utils

    def msg(self, lines: List[tuple]):
        self.app.stream.add(lines)

    def blank(self):
        self.app.stream.add([("", "")])

    def info(self, text: str):
        self.msg([("blue", "▸ "), ("", text)])

    def success(self, text: str, details: List[str] = None):
        self.msg([("green", "✓ "), ("", text)])
        if details:
            for d in details:
                self.msg([("muted", "    " + d)])
        self.blank()

    def warning(self, text: str, details: List[str] = None):
        self.msg([("yellow", "⚠ "), ("", text)])
        if details:
            for d in details:
                self.msg([("muted", "    " + d)])
        self.blank()

    def error(self, text: str, root: str = "", suggested: List[tuple] = None):
        """三段式错误：[简述] [根因] [Suggested]"""
        self.msg([("red", "✗ "), ("", text)])
        if root:
            self.msg([("muted", "  " + root)])
        if suggested:
            self.blank()
            self.msg([("muted", "Suggested:")])
            for cmd, desc in suggested:
                self.msg([("green", f"  {cmd}"), ("muted", "  " + desc)])
        self.blank()

    def echo_command(self, cmd: str):
        self.msg([("cyan", "devkit ▸ "), ("", cmd)])
        self.blank()

    # ------------------------------------------------------------------ auth

    def login(self, args: str = ""):
        if self.state.logged_in:
            self.error("Already logged in", f"account={self.state.account}",
                       [("/logout", "sign out")])
            return
        self.info("Opening browser: http://localhost:53127/login?state=8f3a...")
        self.msg([("muted", "  Waiting for browser authentication...")])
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
        self.app.topbar.refresh()
        self.app.statusbar.set_hint("下一步：/new 新建 Agent 项目")

    def logout(self, args: str = ""):
        if not self.state.logged_in:
            self.error("Not logged in", "", [("/login", "sign in")])
            return
        self.state.logged_in = False
        self.state.account = ""
        self.state.save()
        self.success("logout done")
        self.app.topbar.refresh()

    def register(self, args: str = ""):
        self.info("打开浏览器：http://localhost:53127/register")
        self.msg([("muted", "  注册流程在浏览器中完成。")])
        self.blank()
        self.success("注册完成。请使用 /login 登入。")

    # ------------------------------------------------------------------ projects

    def new(self, args: str = ""):
        # multi-step 交互式向导
        self.app.start_wizard("new_project", [
            ("name", "项目名称"),
            ("path", "项目路径（默认：~/agents/<name>）"),
            ("template", "初始化方式 [minimal/full/template]"),
        ])

    def new_finish(self, fields: Dict[str, str]):
        name = fields["name"].strip()
        if not name:
            self.error("项目名不能为空", "", [("/new", "重新发起")])
            return
        path = fields["path"].strip() or str(Path.home() / "agents" / name)
        template = (fields["template"].strip() or "minimal").lower()
        if template not in ("minimal", "full", "template"):
            template = "minimal"

        self.info(f"new.scaffold target={path}  template={template}")
        files = [
            "agent.yaml          (stub)",
            "test/cases/         (empty)",
            "workspace/          (empty)",
            ".trismind/          (config + index)",
        ]
        if template == "full":
            files = [
                "agent.yaml          (stub)",
                "skills/             (empty)",
                "tools/              (empty)",
                "prompts/            (empty)",
                "knowledge/          (empty)",
                "test/cases/         (empty)",
                "workspace/          (empty)",
                ".trismind/          (config + index)",
            ]
        for f in files:
            self.msg([("green", "  ✓ "), ("muted", f)])
        self.blank()

        self.state.add_project(name, path, template)
        self.state.current_project = name
        self.state.project_path = path
        # 自动建 session/workspace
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
            "DevKit 已切换到该项目。无需手动 cd。",
        ])
        self.app.topbar.refresh()
        self.app.statusbar.set_hint("Suggested: /edit agent.yaml  ·  ?设计这个 agent  ·  /help")

    def open(self, args: str = ""):
        if not self.state.projects:
            self.error("No projects found", "", [("/new", "create one")])
            return
        target = args.strip()
        if target:
            p = self.state.get_project(target)
            if not p:
                self.error(f"未找到项目 {target}", "",
                           [("/open", "show recent list")])
                return
            self._activate_project(p)
            return
        self.msg([("cyan", "Recent projects:")])
        self.blank()
        for i, p in enumerate(self.state.projects[:8]):
            marker = "●" if i == 0 else "○"
            color = "green" if i == 0 else "muted"
            self.msg([
                (color, f"  {marker} "),
                ("", p["name"]),
                ("muted", f"   {p['state']}   {p['path']}"),
            ])
        self.blank()
        self.msg([("muted", "  /open <name> 选择具体项目；默认打开第一个")])
        self.blank()
        self._activate_project(self.state.projects[0])

    def _activate_project(self, p: Dict[str, Any]):
        self.state.current_project = p["name"]
        self.state.project_path = p["path"]
        p["last_opened"] = time.strftime("%Y-%m-%d %H:%M")
        # 创建/复用 session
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
        self.app.topbar.refresh()
        self.app.statusbar.set_hint("Suggested: /run \"<prompt>\"  ·  /doctor  ·  /diff")

    def delete(self, args: str = ""):
        target = args.strip() or self.state.current_project
        if not target:
            self.error("No project to delete", "",
                       [("/open", "select one"), ("/delete <name>", "by name")])
            return
        p = self.state.get_project(target)
        if not p:
            self.error(f"项目不存在：{target}")
            return
        self.warning(f"已从 recent 列表移除：{p['name']}", [
            "本地文件未被删除（demo 安全策略）",
            f"如需彻底删除请手动 rm -rf {p['path']}",
        ])
        self.state.projects = [x for x in self.state.projects if x["name"] != target]
        if self.state.current_project == target:
            self.state.current_project = None
            self.state.project_path = None
        self.state.save()
        self.app.topbar.refresh()

    def init(self, args: str = ""):
        if not self.state.current_project:
            self.error("No project open", "", [("/new", "create"), ("/open", "open existing")])
            return
        self.success("init.done — created missing files", [
            "agent.yaml",
            ".trismind/config.toml",
            "test/cases/",
            "workspace/",
        ])

    def doctor(self, args: str = ""):
        if not self.state.current_project:
            self.error("No project open")
            return
        self.info(f"doctor.run  project={self.state.current_project}")
        rows = [
            ("✓", "green", "runtime", "python 3.11.8  ok"),
            ("✓", "green", "devkit", f"v{VERSION}  ok"),
            ("✓", "green", "agent.yaml", "schema ok"),
            ("✓" if self.state.skills else "⚠", "green" if self.state.skills else "yellow",
             "skills", f"{len(self.state.skills)} found"),
            ("✓" if self.state.tools else "⚠", "green" if self.state.tools else "yellow",
             "tools", f"{len(self.state.tools)} found"),
        ]
        # web_search 缺密钥的演示
        if any(t.get("name") == "web_search" for t in self.state.tools):
            if "BING_API_KEY" not in self.state.env_vars:
                rows.append(("✗", "red", "tools.web_search", "BING_API_KEY missing"))
        rows.append(("⚠" if not self.state.mcps else "✓",
                     "yellow" if not self.state.mcps else "green",
                     "mcp", f"{len(self.state.mcps)} configured"))
        for sym, color, name, val in rows:
            self.msg([(color, f"  {sym} "), ("", f"{name:<22}"), ("muted", val)])
        self.blank()
        self.msg([("muted", "Suggested:")])
        self.msg([("green", "  /env set BING_API_KEY=..."), ("muted", "  解决密钥缺失")])
        self.msg([("green", "  /test new"), ("muted", "  添加首个测试")])
        self.blank()

    # ------------------------------------------------------------------ AI proposals

    def ai(self, prompt: str = ""):
        """AI 入口。生成 pending_proposal，等待 /apply。"""
        if not self.state.current_project:
            self.error("No project open", "AI 需要项目上下文",
                       [("/new", "新建项目"), ("/open", "打开项目")])
            return
        prompt = prompt.strip()
        if not prompt:
            self.error("请提供 prompt", "", [("/ai \"<prompt>\"", "或直接键入自然语言")])
            return

        self.info("ai.reasoning  正在分析需求...")
        self.msg([("muted", f"  prompt: {prompt[:80]}")])
        self.blank()

        proposal = build_proposal(prompt, self.state)
        self.state.pending_proposal = proposal
        self.state.save()

        # 渲染提案预览
        self.msg([("magenta", "✎ "), ("", "ai.proposal"),
                  ("muted", f"  files={len(proposal.get('files', []))}")])
        self.blank()
        if proposal.get("text"):
            for line in proposal["text"]:
                self.msg([("muted", "  " + line)])
            self.blank()
        for f in proposal.get("files", []):
            line = [
                ("green", "  + "),
                ("", f["path"]),
                ("muted", f"   +{f['added']} -{f.get('removed', 0)}"),
            ]
            if f.get("note"):
                line.append(("yellow", "   ⚠ " + f["note"]))
            self.msg(line)
            for prev in f.get("preview", [])[:8]:
                color = "green" if prev.startswith("+") else "red" if prev.startswith("-") else "muted"
                self.msg([(color, "    " + prev)])
        self.blank()
        self.msg([("muted", "  /apply              应用全部")])
        self.msg([("muted", "  /apply --review     逐 hunk 确认")])
        self.msg([("muted", "  Esc 或 /discard     放弃本次提案")])
        self.blank()
        # 更新 session ctx/cost
        self._charge_session(ctx_inc=4, cost_inc=0.02)
        self.app.topbar.refresh()
        self.app.statusbar.set_hint("Pending: /apply 应用，或 /discard 放弃")

    def apply(self, args: str = ""):
        prop = self.state.pending_proposal
        if not prop:
            self.error("No pending proposal", "",
                       [("/ai \"<prompt>\"", "先发起一个 AI 提案"),
                        ("?<text>", "或 ? 前缀直接进入 AI")])
            return

        review_mode = "--review" in args
        files = prop.get("files", [])

        if review_mode and files:
            self.info("apply.review  逐 hunk 确认（演示：自动 y all）")
            for f in files:
                self.msg([
                    ("muted", "  "), ("", f["path"]),
                    ("muted", f"   +{f['added']} -{f.get('removed', 0)}"),
                    ("green", "    [y]"),
                ])
            self.blank()

        self._materialize_proposal(prop)
        self.state.pending_proposal = None
        self.state.save()
        self.app.topbar.refresh()
        self.app.statusbar.set_hint("Suggested: /run \"<prompt>\"  ·  /diff  ·  /test")

    def discard(self, args: str = ""):
        if not self.state.pending_proposal:
            self.error("No pending proposal")
            return
        self.state.pending_proposal = None
        self.state.save()
        self.warning("提案已放弃")

    def _materialize_proposal(self, prop: Dict[str, Any]):
        side = prop.get("side_effects", {})
        for s in side.get("skills", []):
            if not any(x.get("name") == s for x in self.state.skills):
                self.state.skills.append({"name": s, "valid": True})
        for t in side.get("tools", []):
            if not any(x.get("name") == t for x in self.state.tools):
                self.state.tools.append({"name": t, "valid": True})
        for p in side.get("prompts", []):
            if not any(x.get("name") == p for x in self.state.prompts):
                self.state.prompts.append({"name": p})
        n = len(prop.get("files", []))
        self.success(f"apply.done  {n} file{'s' if n != 1 else ''} written",
                     [f["path"] for f in prop.get("files", [])])
        self._charge_session(ctx_inc=3, cost_inc=0.01)

    # ------------------------------------------------------------------ /run

    def run(self, args: str = ""):
        if not self.state.current_project:
            self.error("No project open", "", [("/new", "new"), ("/open", "open")])
            return
        prompt = args.strip().strip('"').strip("'")
        # 切前置 approval（演示：第一次 /run 跳过）
        # 创建 session/workspace 若无
        if not self.state.current_session:
            sess_id = f"sess_{len(self.state.sessions) + 1:03d}"
            ws_id = f"ws_{len(self.state.sessions) + 1:03d}"
            self.state.current_session = sess_id
            self.state.current_workspace = ws_id
            self.state.sessions[sess_id] = {
                "project": self.state.current_project, "workspace": ws_id,
                "context_pct": 2, "cost": 0.0,
            }
        self.info("run.start")
        self.msg([
            ("muted", "  session    "), ("", self.state.current_session),
        ])
        self.msg([
            ("muted", "  workspace  "),
            ("", f"{self.state.current_workspace} ({self.state.workspace_mode})"),
        ])
        if prompt:
            self.msg([("muted", "  prompt     "), ("", prompt[:80])])
        self.blank()
        # 启动动态 waterfall
        trace = self._compose_run_trace(prompt)
        self.app.start_run_trace(trace, on_done=self._run_done)

    def _compose_run_trace(self, prompt: str) -> List[Dict[str, Any]]:
        trace = [
            {"ts": "00:00.112", "icon": "▸", "color": "blue", "op": "session_start",
             "detail": "7ms"},
            {"ts": "00:00.158", "icon": "✓", "color": "green", "op": "prompt_rendered",
             "detail": "layers=4 tokens=1.2k"},
            {"ts": "00:00.347", "icon": "✓", "color": "green", "op": "knowledge_retrieval",
             "detail": "top_k=8 hits=6"},
        ]
        if "research" in prompt.lower() or "竞品" in prompt or "industry" in prompt.lower():
            trace += [
                {"ts": "00:01.200", "icon": "▸", "color": "blue",
                 "op": "tool.web_search", "detail": "q=\"Cursor AI editor\"  hits=10"},
                {"ts": "00:02.300", "icon": "▸", "color": "blue",
                 "op": "tool.web_search", "detail": "q=\"GitHub Copilot\"  hits=10"},
                {"ts": "00:03.100", "icon": "▸", "color": "blue",
                 "op": "tool.web_search", "detail": "q=\"Claude Code CLI\"  hits=10"},
                {"ts": "00:04.500", "icon": "▸", "color": "blue",
                 "op": "tool.url_fetcher", "detail": "url=cursor.com  ok 1.4s"},
                {"ts": "00:05.900", "icon": "▸", "color": "blue",
                 "op": "tool.url_fetcher", "detail": "url=github.com/copilot  ok 0.9s"},
                {"ts": "00:07.000", "icon": "✓", "color": "green",
                 "op": "skill.research_planner", "detail": "3 items collected"},
                {"ts": "00:09.400", "icon": "✓", "color": "green",
                 "op": "skill.table_composer", "detail": "rows=3 cols=5"},
                {"ts": "00:09.650", "icon": "✓", "color": "green",
                 "op": "artifact.write",
                 "detail": "comparison-table.md  2.1 KB"},
            ]
        else:
            trace += [
                {"ts": "00:01.500", "icon": "✓", "color": "green",
                 "op": "tool.web_search", "detail": "hits=8"},
                {"ts": "00:02.800", "icon": "✓", "color": "green",
                 "op": "skill.research_report", "detail": "1.4s"},
                {"ts": "00:03.000", "icon": "✓", "color": "green",
                 "op": "artifact.write",
                 "detail": "workspace/output/report.md  18.4 KB"},
            ]
        trace += [
            {"ts": "00:13.500", "icon": "✓", "color": "green", "op": "run.done",
             "detail": f"duration=13.5s  tokens=4,820  cost=$0.06"},
        ]
        return trace

    def _run_done(self):
        self._charge_session(ctx_inc=10, cost_inc=0.06)
        self.success("Run completed", [
            "Artifacts: 1",
            "  workspace/output/comparison-table.md  (2.1 KB)",
        ])
        self.msg([("muted", "Suggested:")])
        self.msg([("green", "  /artifacts"), ("muted", "  查看产物")])
        self.msg([("green", "  /test new"), ("muted", "  固化测试用例")])
        self.msg([("green", "  /diff"), ("muted", "  审查改动")])
        self.blank()
        self.app.topbar.refresh()
        self.app.statusbar.set_hint("Suggested: /artifacts  ·  /test new  ·  /diff")

    def _charge_session(self, ctx_inc: int, cost_inc: float):
        if not self.state.current_session:
            return
        s = self.state.sessions.get(self.state.current_session)
        if not s:
            return
        s["context_pct"] = min(100, s.get("context_pct", 0) + ctx_inc)
        s["cost"] = round(s.get("cost", 0.0) + cost_inc, 2)
        self.state.save()

    def artifacts(self, args: str = ""):
        if not self.state.current_workspace:
            self.error("No workspace", "", [("/run", "先跑一次")])
            return
        self.msg([("cyan", f"Workspace: {self.state.current_workspace}")])
        self.blank()
        self.msg([("green", "  ● "), ("", "comparison-table.md"),
                  ("muted", "  2.1 KB   13s ago")])
        self.msg([("muted", "  ○ "), ("", "trace.jsonl"),
                  ("muted", "  18.4 KB  13s ago")])
        self.blank()
        self.msg([("muted", "  /open ws_xxx/<file>  打开预览")])
        self.blank()

    # ------------------------------------------------------------------ test / submit / review

    def test(self, args: str = ""):
        if not self.state.current_project:
            self.error("No project open")
            return
        self.info("test.run  cases=3")
        self.msg([("green", "  ✓ "), ("", "basic_research"),
                  ("muted", "          2.1s")])
        self.msg([("green", "  ✓ "), ("", "multi_dimension"),
                  ("muted", "        3.4s")])
        self.msg([("red",   "  ✗ "), ("", "citation_coverage"),
                  ("muted", "      2.8s")])
        self.msg([("muted", "    └─ output/report.md has 2 claims without citation")])
        self.blank()
        self.msg([("", "Summary  2 passed   1 failed   8.3s")])
        self.blank()
        self.msg([("muted", "Suggested:")])
        self.msg([("green", "  /test --failed"), ("muted", "  仅跑失败用例")])
        self.msg([("green", "  ?fix 引文覆盖问题"), ("muted", "  AI 修复")])
        self.blank()

    def submit(self, args: str = ""):
        if not self.state.current_project:
            self.error("No project open")
            return
        self.msg([("cyan", "Submit Summary")])
        self.blank()
        next_ver = "0.1.0" if self.state.current_version == "0.0.0" else self.state.current_version
        self.msg([("", f"  Project        {self.state.current_project}")])
        self.msg([("", f"  Version        {self.state.current_version}  →  {next_ver}")])
        self.msg([("", "  Mode           Online")])
        self.msg([("", "  Tests          ⚠ 2 passed, 1 failed")])
        self.blank()

        sub_id = f"sub_{len(self.state.submissions) + 1:03d}"
        self.state.submissions.append({
            "id": sub_id, "version": next_ver, "status": "pending_review",
            "submitted_at": time.strftime("%Y-%m-%d %H:%M"),
        })
        self.state.current_version = next_ver
        self.state.save()
        self.success("submit.done", [
            f"submission   {sub_id}",
            f"version      {next_ver}",
            "queue        std (预计 4-8h)",
        ])
        self.app.topbar.refresh()

    def review(self, args: str = ""):
        if not self.state.submissions:
            self.error("No submissions", "", [("/submit", "先提交一次")])
            return
        sub = self.state.submissions[-1]
        self.msg([("cyan", f"Review: {sub['id']}")])
        self.blank()
        self.msg([("", f"  project    {self.state.current_project}")])
        self.msg([("", f"  version    {sub['version']}")])
        self.msg([("", f"  status     {sub['status']}")])
        self.msg([("", f"  submitted  {sub.get('submitted_at', '-')}")])
        self.blank()
        self.msg([("muted", "Suggested:")])
        self.msg([("green", "  /review --watch"), ("muted", "  自动刷新")])
        self.blank()

    # ------------------------------------------------------------------ misc

    def help(self, args: str = ""):
        self.msg([("cyan", "DevKit 命令清单（核心批次 A）")])
        self.blank()
        groups = [
            ("账号", [
                ("/login [account]", "登录开发者中心"),
                ("/logout", "登出"),
                ("/register", "注册（mock）"),
            ]),
            ("项目", [
                ("/new", "新建项目（向导：name → path → template）"),
                ("/open [name]", "打开项目；不带参数列出最近"),
                ("/delete [name]", "从 recent 列表移除"),
                ("/init", "补齐 DevKit 必要文件"),
                ("/doctor", "环境与配置自检"),
            ]),
            ("AI 提案 / 应用", [
                ("/ai \"<prompt>\"", "生成 AI 提案"),
                ("?<text>", "等同 /ai；INSERT 模式裸文本也送给 AI"),
                ("/apply", "应用 pending 提案"),
                ("/apply --review", "逐 hunk 确认"),
                ("/discard", "放弃 pending 提案"),
            ]),
            ("Run / 产物", [
                ("/run", "运行；支持 /run \"<prompt>\""),
                ("/artifacts", "查看 workspace 产物"),
            ]),
            ("Test / Submit / Review", [
                ("/test", "运行测试用例"),
                ("/submit", "提交审核"),
                ("/review", "查看审核状态"),
            ]),
            ("会话与上下文", [
                ("/status", "当前状态摘要"),
                ("/context", "session ctx/cost"),
                ("/clear", "清空 stream"),
                ("/version", "DevKit 版本"),
                ("/help  或  ?", "本帮助"),
                ("/exit", "退出"),
            ]),
            ("模式", [
                ("Esc", "INSERT ↔ NORMAL"),
                ("Shift+Tab", "PLAN（只读）切换"),
                ("Ctrl+C", "退出"),
            ]),
        ]
        for title, items in groups:
            self.msg([("magenta", f"  {title}")])
            for cmd, desc in items:
                self.msg([("green", f"    {cmd:<24}"), ("muted", desc)])
            self.blank()

    def status(self, args: str = ""):
        s = self.state
        rows = [
            ("logged_in", str(s.logged_in)),
            ("account", s.account or "(none)"),
            ("online", str(s.online)),
            ("project", s.current_project or "(none)"),
            ("project_path", s.project_path or "(none)"),
            ("session", s.current_session or "(none)"),
            ("workspace", f"{s.current_workspace} ({s.workspace_mode})" if s.current_workspace else "(none)"),
            ("skills", str(len(s.skills))),
            ("tools", str(len(s.tools))),
            ("prompts", str(len(s.prompts))),
            ("mcps", str(len(s.mcps))),
            ("submissions", str(len(s.submissions))),
            ("pending_proposal", "yes" if s.pending_proposal else "no"),
        ]
        self.msg([("cyan", "DevKit Status")])
        self.blank()
        for k, v in rows:
            self.msg([("muted", f"  {k:<18}"), ("", v)])
        self.blank()

    def context(self, args: str = ""):
        if not self.state.current_session:
            self.error("No active session")
            return
        s = self.state.sessions.get(self.state.current_session, {})
        self.msg([("cyan", f"Session: {self.state.current_session}")])
        self.blank()
        self.msg([("muted", f"  ctx     {s.get('context_pct', 0)}%")])
        self.msg([("muted", f"  cost    ${s.get('cost', 0):.2f}")])
        self.msg([("muted", f"  ws      {s.get('workspace', '-')}")])
        self.blank()

    def clear(self, args: str = ""):
        # 卸载 stream 中的所有消息
        self.app.stream.remove_children()
        self.msg([("muted", "(stream cleared)")])
        self.blank()

    def version(self, args: str = ""):
        self.msg([("", f"TrisMind DevKit  v{VERSION}")])
        self.blank()

    def exit_(self, args: str = ""):
        self.app.exit()


# ============================================================================
# MAIN APP
# ============================================================================

class DevKitApp(App):
    """DevKit Interactive Prototype — Batch A"""

    CSS = f"""
    Screen {{
        background: {COLORS['bg']};
        layout: vertical;
    }}

    Topbar {{
        dock: top;
        height: 3;
        background: {COLORS['panel']};
        border-bottom: solid {COLORS['line']};
        padding: 0 1;
    }}

    Stream {{
        height: 1fr;
        padding: 1 2;
    }}

    #bottom-container {{
        dock: bottom;
        height: auto;
        layout: vertical;
    }}

    Statusbar {{
        height: 3;
        background: {COLORS['panel']};
        border-top: solid {COLORS['line']};
        padding: 0 1;
    }}

    #inputbar {{
        height: 1;
        background: #1e293b;
        border-top: solid {COLORS['line']};
        padding: 0 1;
    }}

    Input {{
        width: 1fr;
        height: 1;
        background: #1e293b;
        color: #ffffff;
    }}

    Input > .input--content {{
        color: #ffffff;
        background: #1e293b;
    }}

    Input > .input--cursor {{
        color: #000000;
        background: #22d3ee;
    }}

    Input > .input--placeholder {{
        color: #64748b;
    }}

    #prompt {{
        color: {COLORS['green']};
        width: auto;
        margin-right: 1;
    }}
    """

    BINDINGS = [
        Binding("escape", "toggle_mode", "Toggle Mode", show=False),
        Binding("shift+tab", "toggle_plan", "Toggle PLAN", show=False),
        Binding("ctrl+c", "quit", "Quit", show=False),
    ]

    def __init__(self):
        super().__init__()
        self.state = AppState.load()
        self.handlers: Optional[Handlers] = None
        # wizard state
        self._wizard_kind: Optional[str] = None
        self._wizard_fields: List[tuple] = []
        self._wizard_collected: Dict[str, str] = {}
        self._wizard_index: int = 0
        # run trace queue
        self._trace_queue: List[Dict[str, Any]] = []
        self._trace_done_cb: Optional[Callable] = None
        # command registry (avoid name collision with Textual App._registry)
        self._command_registry: Dict[str, Command] = {}

    # ------------------------------------------------------------------ compose

    def compose(self) -> ComposeResult:
        from textual.containers import Container, Vertical
        self.topbar = Topbar(self.state)
        self.stream = Stream(id="stream")
        self.statusbar = Statusbar(self.state)
        yield self.topbar
        yield self.stream
        # 把 statusbar 和 inputbar 放在一个容器里，避免 dock 冲突
        with Vertical(id="bottom-container"):
            yield self.statusbar
            with Horizontal(id="inputbar"):
                yield Label("devkit ▸", id="prompt")
                # 创建 Input 时设置样式
                input_widget = Input(id="input", placeholder="输入命令...")
                input_widget.styles.color = "white"
                input_widget.styles.background = "#1e293b"
                yield input_widget

    def on_mount(self):
        self.handlers = Handlers(self)
        self.input_widget = self.query_one("#input", Input)
        # 强制设置焦点
        self.input_widget.can_focus = True
        self.set_focus(self.input_widget)
        self._build_registry()
        self._show_banner()
        # 延迟再次设置焦点，确保其他组件加载完成后焦点还在输入框
        self.call_after_refresh(self._ensure_input_focus)

    def _ensure_input_focus(self):
        """确保输入框获得焦点"""
        self.input_widget.focus()

    # ------------------------------------------------------------------ banner

    def _show_banner(self):
        h = self.handlers
        if not self.state.logged_in:
            self.stream.add([("", f"TrisMind DevKit v{VERSION}")])
            self.stream.add([("", "")])
            self.stream.add([("muted", "DevKit 是 TrisMind Agent Store 的本地开发台。三个核心概念：")])
            self.stream.add([("", "")])
            self.stream.add([("cyan", "  Agent     "),
                             ("muted", "一个可被调用的智能体，定义于 agent.yaml")])
            self.stream.add([("cyan", "  Session   "),
                             ("muted", "一次连续对话的上下文（可恢复）")])
            self.stream.add([("cyan", "  Workspace "),
                             ("muted", "一次运行的产物目录（可追加或重写）")])
            self.stream.add([("", "")])
            self.stream.add([("muted", "下一步：")])
            self.stream.add([("green", "  /login    "), ("muted", "连接到开发者中心")])
            self.stream.add([("green", "  /new      "), ("muted", "新建 Agent 项目")])
            self.stream.add([("green", "  /help     "), ("muted", "查看完整命令")])
            self.stream.add([("", "")])
            self.statusbar.set_hint("Try: /login")
        else:
            self.stream.add([("",
                f"TrisMind DevKit v{VERSION}   {self.state.account} · "
                f"{'Online' if self.state.online else 'Offline'}")])
            self.stream.add([("", "")])
            if self.state.current_project:
                self.stream.add([("green", "✓ "),
                                 ("", f"detected project: {self.state.current_project}")])
                self.stream.add([("muted", f"  path: {self.state.project_path}")])
                self.stream.add([("", "")])
                self.statusbar.set_hint("Suggested: /run \"<prompt>\"  ·  ?fix  ·  /diff")
            else:
                self.statusbar.set_hint("Suggested: /new  ·  /open  ·  /help")

    # ------------------------------------------------------------------ registry

    def _build_registry(self):
        h = self.handlers
        cmds = [
            Command("login", h.login, "登录"),
            Command("logout", h.logout, "登出"),
            Command("register", h.register, "注册（mock）"),
            Command("new", h.new, "新建项目（向导）", requires_login=True),
            Command("open", h.open, "打开项目", requires_login=True),
            Command("delete", h.delete, "删除项目（仅从 recent 移除）",
                    requires_login=True),
            Command("init", h.init, "补齐项目骨架", requires_project=True),
            Command("doctor", h.doctor, "环境自检", requires_project=True),
            Command("ai", h.ai, "AI 提案", requires_project=True, blocked_in_plan=False),
            Command("apply", h.apply, "应用 pending 提案",
                    requires_project=True, blocked_in_plan=True),
            Command("discard", h.discard, "放弃 pending 提案", requires_project=True),
            Command("run", h.run, "运行（支持 /run \"<prompt>\"）",
                    requires_project=True, blocked_in_plan=True),
            Command("artifacts", h.artifacts, "查看产物"),
            Command("test", h.test, "运行测试用例", requires_project=True),
            Command("submit", h.submit, "提交审核",
                    requires_project=True, requires_online=True, blocked_in_plan=True),
            Command("review", h.review, "查看审核状态", requires_online=True),
            Command("status", h.status, "状态摘要"),
            Command("context", h.context, "session ctx/cost"),
            Command("clear", h.clear, "清空 stream"),
            Command("version", h.version, "DevKit 版本"),
            Command("help", h.help, "命令清单"),
            Command("exit", h.exit_, "退出"),
            Command("quit", h.exit_, "退出"),
        ]
        for c in cmds:
            self._command_registry[c.name] = c

    # ------------------------------------------------------------------ wizard

    def start_wizard(self, kind: str, fields: List[tuple]):
        self._wizard_kind = kind
        self._wizard_fields = fields
        self._wizard_collected = {}
        self._wizard_index = 0
        self._wizard_prompt_next()

    def _wizard_prompt_next(self):
        if self._wizard_index >= len(self._wizard_fields):
            self._wizard_finish()
            return
        key, label = self._wizard_fields[self._wizard_index]
        self.stream.add([("cyan", f"  {label} ▸ "),
                         ("muted", "（Enter 接受默认 / Esc 取消）")])

    def _wizard_handle_input(self, value: str) -> bool:
        if self._wizard_kind is None:
            return False
        key, label = self._wizard_fields[self._wizard_index]
        self._wizard_collected[key] = value
        self.stream.add([("muted", f"    → {value or '(default)'}")])
        self._wizard_index += 1
        if self._wizard_index >= len(self._wizard_fields):
            self._wizard_finish()
        else:
            self._wizard_prompt_next()
        return True

    def _wizard_finish(self):
        kind = self._wizard_kind
        collected = self._wizard_collected
        self._wizard_kind = None
        self._wizard_fields = []
        self._wizard_collected = {}
        self._wizard_index = 0
        self.stream.add([("", "")])
        if kind == "new_project":
            self.handlers.new_finish(collected)

    def _wizard_cancel(self):
        if self._wizard_kind is None:
            return False
        self._wizard_kind = None
        self._wizard_fields = []
        self._wizard_collected = {}
        self._wizard_index = 0
        self.stream.add([("yellow", "⚠ "), ("", "wizard cancelled")])
        self.stream.add([("", "")])
        return True

    # ------------------------------------------------------------------ run trace

    def start_run_trace(self, trace: List[Dict[str, Any]], on_done: Callable):
        # 简化版：直接一次性输出所有 trace，不使用定时器
        for ev in trace:
            self.stream.add([
                ("muted", f"[{ev['ts']}] "),
                (ev["color"], f"{ev['icon']} "),
                ("", ev["op"]),
                ("muted", f"   {ev['detail']}"),
            ])
        self.stream.add([("", "")])
        # 立即调用完成回调
        if on_done:
            on_done()

    # ------------------------------------------------------------------ input

    def on_input_submitted(self, event: Input.Submitted):
        cmd = event.value
        self.input_widget.value = ""

        # 调试：显示收到的命令
        self.stream.add([("yellow", "DEBUG: "), ("", f"收到命令: '{cmd}'")])

        # wizard 优先
        if self._wizard_kind is not None:
            self._wizard_handle_input(cmd)
            return

        cmd = cmd.strip()
        if not cmd:
            self.stream.add([("yellow", "DEBUG: "), ("", "命令为空，忽略")])
            return

        self.handlers.echo_command(cmd)

        # 分发：/cmd, ?ai, !bash 占位, @file 占位, 裸文本 → ai
        if cmd.startswith("/"):
            self._dispatch_slash(cmd)
        elif cmd.startswith("?"):
            self.handlers.ai(cmd[1:].strip())
        elif cmd.startswith("!"):
            self.handlers.error("!bash 暂未实现", "批次 E 将启用",
                                 [("/help", "查看可用命令")])
        elif cmd.startswith("@"):
            self.handlers.error("@file 暂未实现", "批次 E 将启用",
                                 [("/help", "查看可用命令")])
        else:
            # INSERT 模式裸文本：等同于 /ai
            self.handlers.ai(cmd)

    def _dispatch_slash(self, raw: str):
        parts = raw[1:].split(maxsplit=1)
        if not parts:
            return
        name = parts[0]
        args = parts[1] if len(parts) > 1 else ""
        cmd = self._command_registry.get(name)
        if not cmd:
            self.handlers.error(f"Unknown command: /{name}",
                                 "命令不存在或拼写错误",
                                 [("/help", "查看全部命令"), ("?<text>", "或直接问 AI")])
            return
        # 前置条件
        if cmd.requires_login and not self.state.logged_in:
            self.handlers.error("需要登录", "此命令仅在 Online + 已登录时可用",
                                 [("/login", "sign in")])
            return
        if cmd.requires_online and not self.state.online:
            self.handlers.error("需要联网", "当前是 Offline",
                                 [("/login", "重连")])
            return
        if cmd.requires_project and not self.state.current_project:
            self.handlers.error("需要在项目内", "未选择当前项目",
                                 [("/new", "新建"), ("/open", "打开")])
            return
        if cmd.blocked_in_plan and self.state.plan_mode_active:
            self.handlers.error("PLAN 模式只读", "当前处于 PLAN 浏览模式",
                                 [("Shift+Tab", "退出 PLAN 模式")])
            return
        cmd.handler(args)

    # ------------------------------------------------------------------ actions

    def action_toggle_mode(self):
        # 如有 wizard，Esc 取消 wizard
        if self._wizard_cancel():
            return
        # 如有 pending proposal，Esc 放弃
        if self.state.pending_proposal:
            self.state.pending_proposal = None
            self.state.save()
            self.stream.add([("yellow", "⚠ "), ("", "提案已放弃 (Esc)")])
            self.stream.add([("", "")])
            self.statusbar.refresh()
            return
        # INSERT <-> NORMAL 切换（暂时禁用 NORMAL 模式，因为没有实现导航）
        # 直接忽略 Esc，保持在 INSERT 模式
        return

    def action_toggle_plan(self):
        self.state.plan_mode_active = not self.state.plan_mode_active
        self.state.save()
        self.statusbar.refresh()
        self.topbar.refresh()


if __name__ == "__main__":
    DevKitApp().run()

