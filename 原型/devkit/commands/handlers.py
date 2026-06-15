"""命令处理器（§7-§20 命令清单）。

所有 cmd_* 方法接收 args:str，向 stream 输出。
错误统一三段式（§21）：✗ 简述 / 根因 / Suggested。
"""

import os
import sys
import time
import subprocess
import shlex
import shutil
from pathlib import Path
from typing import List, Tuple, Optional

from ..style import Style, Color
from ..models import ExecutionPlan, PlanStep
from .. import op_builders


class Handler:
    PRESET_DEMO_PROJECT = "market-research-agent-demo"

    def __init__(self, app):
        self.app = app
        self.state = app.state
        self.stream = app.stream

    # ---- 输出原语 ----
    def msg(self, text: str = ""):
        self.stream.add(text, navigable=False)

    def ts(self) -> str:
        return time.strftime("[%H:%M:%S]")

    def info(self, text: str):
        """Info line: dim timestamp + blue ▸ + content."""
        self.msg(f"{Color.gray()}{self.ts()}{Style.RESET} {Color.blue()}▸{Style.RESET}  {text}")

    def ok(self, text: str, details: List[str] = None):
        """Success: dim timestamp + green ✓ + content + indented details."""
        self.msg(f"{Color.gray()}{self.ts()}{Style.RESET} {Color.green()}✓{Style.RESET}  {text}")
        if details:
            for d in details:
                self.msg(f"  {Style.DIM}{d}{Style.RESET}")
        self.msg("")

    def warn(self, text: str):
        """Warning: dim timestamp + yellow ⚠ + content."""
        self.msg(f"{Color.gray()}{self.ts()}{Style.RESET} {Color.yellow()}⚠{Style.RESET}  {text}")

    def error(self, text: str, root: str = "", suggested: List[Tuple[str, str]] = None):
        """三段式错误（§21）：✗ 简述 / 根因 / Suggested。"""
        self.msg(f"{Color.gray()}{self.ts()}{Style.RESET} {Color.red()}✗{Style.RESET}  {Color.red()}{text}{Style.RESET}")
        if root:
            self.msg(f"  {Style.DIM}{root}{Style.RESET}")
        if suggested:
            self.msg("")
            self.msg(f"  {Style.DIM}Try:{Style.RESET}")
            for cmd, desc in suggested:
                self.msg(f"    {Color.green()}{cmd}{Style.RESET}  {Style.DIM}{desc}{Style.RESET}")
        self.msg("")

    def need_project(self) -> bool:
        if not self.state.current_project:
            self.error("No project open", "需要先打开或新建项目",
                       [("/new", "create a project"), ("/open", "open existing")])
            return False
        return True

    def need_login(self) -> bool:
        if not self.state.logged_in:
            self.error("Not signed in", "该操作需要登录开发者中心",
                       [("/login", "sign in")])
            return False
        return True

    def need_online(self) -> bool:
        if not self.state.online:
            self.error("Offline", "该操作需要联网",
                       [("/retry", "retry after network recovery")])
            return False
        return True

    # ================================================================
    # 账号
    # ================================================================
    def cmd_login(self, args: str):
        if self.state.logged_in:
            self.error("Already logged in", f"account={self.state.account}",
                       [("/logout", "sign out")])
            return
        self.info("login.start")
        self.msg("            Opening browser: http://localhost:53127/login?state=8f3a...")
        self.msg(f"            {Style.DIM}Waiting for browser authentication... (Ctrl+C 取消){Style.RESET}")
        self.msg("")
        self.state.logged_in = True
        self.state.account = args.strip() or "alice@example.com"
        self.state.online = True
        self.state.save()
        self.ok("login.success", [
            f"account   {self.state.account}", "tier      developer", "mode      Online"])
        self.msg(f"{Style.DIM}Suggested:{Style.RESET}")
        self.msg(f"  {Color.green()}/new{Style.RESET}              新建 Agent 项目")
        self.msg(f"  {Color.green()}/open{Style.RESET}             打开已有项目")
        self.msg("")

    def cmd_register(self, args: str):
        if self.state.logged_in:
            self.error("Already logged in", f"account={self.state.account}",
                       [("/logout", "sign out first")])
            return
        self.info("register.start")
        self.msg("            Opening browser: http://localhost:53127/register")
        self.msg("")
        email = args.strip() or "newuser@example.com"
        self.ok("register.success", [
            f"account   {email}", "tier      developer (free)",
            "Please check your email to verify your account."])

    def cmd_logout(self, args: str):
        if not self.state.logged_in:
            self.error("Not logged in", "", [("/login", "sign in")])
            return
        self.state.logged_in = False
        self.state.account = ""
        self.state.save()
        self.ok("logout done")

    def cmd_upgrade(self, args: str):
        from .. import VERSION
        self.info("upgrade.check")
        self.msg("")
        self.ok("DevKit is up to date", [
            f"current: v{VERSION}",
            "channel: prototype-local",
            "no update applied (mock)",
        ])

    def cmd_usage(self, args: str):
        if not self.need_login():
            return
        self.msg(f"{Color.cyan()}{Style.BOLD}Usage Statistics{Style.RESET}")
        self.msg("")
        self.msg(f"  Account: {self.state.account}")
        self.msg(f"  Tier: developer")
        self.msg(f"  {Style.BOLD}This Month:{Style.RESET}  Runs 142 · Tokens 1.2M in + 450K out · Cost $8.50")
        self.msg("")

    def cmd_quota(self, args: str):
        if not self.need_login():
            return
        self.msg(f"{Color.cyan()}{Style.BOLD}Quota & Limits{Style.RESET}")
        self.msg("")
        bar = "█" * 16 + "░" * 84
        self.msg(f"  Used 1.65M / 10M tokens (16.5%)")
        self.msg(f"  [{bar}] 16.5%")
        self.msg("")

    def cmd_cost(self, args: str):
        if not self.need_login():
            return
        self.msg(f"{Color.cyan()}{Style.BOLD}Cost Summary{Style.RESET}")
        self.msg("")
        self.msg(f"  Current session: ${self.state.session_cost:.2f}")
        self.msg(f"  This month: $8.50 (input $5.20 + output $3.30)")
        self.msg("")

    # ================================================================
    # 项目入口
    # ================================================================
    def cmd_new(self, args: str):
        if args:
            parts = args.split()
            name = parts[0]
            path = parts[1] if len(parts) > 1 else str(Path.home() / "agents" / name)
            template = parts[2] if len(parts) > 2 else "minimal"
            self._create_project(name, path, template)
            return
        # 交互式向导
        from .interactive import Wizard
        wiz = Wizard("新建 Agent 项目")
        wiz.add("name", "Project name:", "input", required=True)
        wiz.add("template", "Choose template:", "select", options=[
            ("Minimal", "minimal", "agent.yaml + test/ + workspace/"),
            ("Full", "full", "+ skills/ tools/ prompts/ knowledge/"),
            ("Empty", "empty", "Just agent.yaml"),
        ])
        wiz.add("path", "Project path:", "input",
                default=str(Path.home() / "agents"))
        res = wiz.run()
        if not res:
            self.error("Project creation cancelled")
            return
        name = res["name"]
        path = os.path.join(res["path"], name) if res["path"] else str(Path.home() / "agents" / name)
        self._create_project(name, path, res["template"])

    def _create_project(self, name: str, path: str, template: str):
        self.info("new.scaffold")
        self.msg(f"            target  {path}  template={template}")
        self.msg("")
        proj = Path(path)
        # §8.1 检测目录是否已存在且非空
        if proj.exists() and any(proj.iterdir()):
            self.warn(f"Directory exists and is not empty: {path}")
            self.msg(f"  已有文件，将只创建缺失的 DevKit 文件（不覆盖现有内容）")
            self.msg("")
        try:
            proj.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            self.error(f"Failed to create directory: {e}")
            return
        if template == "full":
            dirs = ["skills", "tools", "prompts", "knowledge", "test/cases", "workspace", ".trismind"]
        elif template == "minimal":
            dirs = ["test/cases", "workspace", ".trismind"]
        else:
            dirs = [".trismind"]
        for d in dirs:
            (proj / d).mkdir(parents=True, exist_ok=True)
            self.msg(f"            {Color.green()}✓{Style.RESET} {Style.DIM}{d}/{Style.RESET}")
        for rel, content in self._project_seed_files(name).items():
            target = proj / rel
            if target.exists():
                self.msg(f"            {Color.yellow()}↷{Style.RESET} {Style.DIM}{rel} (kept){Style.RESET}")
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content)
            self.msg(f"            {Color.green()}✓{Style.RESET} {Style.DIM}{rel}{Style.RESET}")
        self.msg("")
        self.state.add_project(name, path, template)
        self.state.current_project = name
        self.state.project_path = path
        sess = self.state.new_session()
        self.state.plan_control = "locked"
        self.state.save()
        self.ok("new.done", [
            f"project       {name}",
            f"session       {sess} (auto-created)",
            f"workspace     {self.state.current_workspace} (mode=versioned, fresh)",
            "DevKit 已切换到该项目。无需手动 cd。"])
        self.msg(f"{Style.DIM}Suggested:{Style.RESET}")
        self.msg(f"  {Color.green()}/edit agent.yaml{Style.RESET}       编辑 Agent 入口")
        self.msg(f"  {Color.green()}/help{Style.RESET}                  查看所有命令")
        self.msg("")
        if self.app.start_file_watcher:
            self.app.start_file_watcher()

    def _agent_stub(self, name: str) -> str:
        return (
            f"metadata:\n  name: {name}\n  version: 0.1.0\n"
            "  description: Agent created with DevKit\n\n"
            "prompts:\n  system: prompts/system.md\n  user: prompts/user.md\n\n"
            "skills:\n  enabled: []\n\n"
            "tools:\n  builtin: []\n  custom: []\n  mcp: []\n\n"
            "run:\n  default_plan_control: locked\n  default_capability_tier: auto\n"
            "  workspace_default_mode: versioned\n"
        )

    def _project_seed_files(self, name: str) -> dict:
        return {
            "agent.yaml": self._agent_stub(name),
            ".trismind/config.toml": (
                f'[project]\nname = "{name}"\n\n[run]\n'
                'default_plan_control = "locked"\n'
                'default_capability_tier = "auto"\n\n'
                '[workspace]\ndefault_mode = "versioned"\n'
            ),
            ".trismind/policy.yaml": (
                "version: 1\n"
                "defaults:\n"
                "  file_read: auto_allow\n"
                "  file_write: user_confirm\n"
                "  network: user_confirm\n"
                "  http: user_confirm\n"
                "  system_call: user_confirm\n"
                "  external_write: user_confirm\n"
                "  high_risk_tool: deny\n"
            ),
            ".trismind/tdc.yaml": (
                "version: 1\n"
                "constraints:\n"
                "  dod: []\n"
                "  role: []\n"
                "  facts: []\n"
                "  redlines: []\n"
            ),
            ".trismind/mcp.yaml": (
                "version: 1\n"
                "servers: {}\n"
            ),
        }

    def _preset_demo_project_path(self) -> Path:
        normal = Path.home() / "agents" / self.PRESET_DEMO_PROJECT
        if normal.exists():
            return normal
        return Path(__file__).resolve().parents[2] / "demo_projects" / self.PRESET_DEMO_PROJECT

    def _preset_demo_project(self) -> dict:
        path = self._preset_demo_project_path()
        return {
            "name": self.PRESET_DEMO_PROJECT,
            "path": str(path),
            "template": "preset-demo",
            "state": "local",
            "last_opened": "preset",
        }

    def cmd_open(self, args: str):
        """打开项目或文件（§24.3）。

        无参数：显示项目选择器
        有参数且是项目名：打开该项目
        有参数且是文件路径：在 IDE/$EDITOR 预览文件
        """
        if not args:
            # 无参：打开项目选择器（同 §8.2）
            if not self.state.projects:
                self.msg(f"{Color.cyan()}{Style.BOLD}Recent projects{Style.RESET}")
                self.msg("")
                demo = self._preset_demo_project()
                self.msg(f"  {Color.green()}●{Style.RESET} {demo['name']} {Style.DIM}preset · full local demo project{Style.RESET}")
                self.msg(f"  {Color.blue()}☁{Style.RESET} cloud-demo-agent     {Style.DIM}cloud · needs download path{Style.RESET}")
                self.msg(f"  {Color.yellow()}?{Style.RESET} missing-local-agent {Style.DIM}missing local workspace{Style.RESET}")
                self.msg("")
                self.msg(f"{Style.DIM}Use /open market-research-agent-demo, /open cloud-demo-agent --download <path>, or /new.{Style.RESET}")
                self.msg("")
                return
            from .interactive import Selector
            projects = [self._preset_demo_project()]
            for p in self.state.projects:
                if p["name"] != self.PRESET_DEMO_PROJECT:
                    projects.append(p)
            opts = [(p["name"], p["name"],
                     f"{p['path']} · {p.get('last_opened','never')}")
                    for p in projects]
            sel = Selector(opts, "Recent projects")
            chosen = sel.run()
            if chosen is None:
                self.msg(f"{Style.DIM}Cancelled{Style.RESET}\n")
                return
            if chosen == self.PRESET_DEMO_PROJECT:
                self._activate(self._preset_demo_project())
            else:
                self._activate(self.state.get_project(chosen))
            return

        # 有参数：先判断是项目名还是文件路径
        # 如果当前在项目里，且参数看起来像文件路径
        if self.state.current_project and (args.startswith(".") or args.startswith("/") or
                                            args.startswith("~") or "/" in args or
                                            "." in args):
            # 当文件路径处理
            self._open_file(args)
            return

        # 否则作为项目名
        if args.strip() == self.PRESET_DEMO_PROJECT:
            demo = self._preset_demo_project()
            if not Path(demo["path"]).exists():
                self.error(f"Preset project not found: {self.PRESET_DEMO_PROJECT}",
                           f"Looked at: {demo['path']}")
                return
            self.state.add_project(demo["name"], demo["path"], demo["template"])
            self._activate(self.state.get_project(demo["name"]) or demo)
            self.msg(f"{Style.DIM}Demo docs: docs/config-field-reference.md{Style.RESET}")
            self.msg("")
            return
        if args.strip().startswith("cloud-demo-agent"):
            parts = args.split()
            path = None
            if "--download" in parts:
                idx = parts.index("--download")
                if idx + 1 < len(parts):
                    path = parts[idx + 1]
            if not path:
                self.warn("Project is cloud-only")
                self.msg(f"            download_path required: /open cloud-demo-agent --download <path>")
                self.msg("")
                return
            Path(path).mkdir(parents=True, exist_ok=True)
            self.state.add_project("cloud-demo-agent", path, "cloud")
            self._activate(self.state.get_project("cloud-demo-agent"))
            return
        p = self.state.get_project(args.strip())
        if p:
            self._activate(p)
        else:
            # 可能是文件路径（项目内）
            if self.state.current_project:
                self._open_file(args)
            else:
                self.error(f"Project not found: {args}", "",
                           [("/new", "create a project"), ("/open", "list recent projects")])

    def _open_file(self, file_path: str):
        """在 IDE/$EDITOR 中打开并预览文件。"""
        import os
        # 解析路径
        if os.path.isabs(file_path):
            full = file_path
        elif file_path.startswith("~"):
            full = os.path.expanduser(file_path)
        elif self.state.project_path:
            full = os.path.join(self.state.project_path, file_path)
        else:
            full = os.path.abspath(file_path)

        if not os.path.exists(full):
            self.error(f"File not found: {file_path}", f"Looked at: {full}",
                       [("/doctor", "check project structure")])
            return

        self.info(f"open  {file_path}")
        if self.state.ide_name:
            self.msg(f"            target  IDE: {self.state.ide_name}")
        else:
            editor = os.environ.get("EDITOR", "vim")
            self.msg(f"            target  {editor}")
        self.msg("")

        # 如果是文本文件，显示前几行作为预览
        try:
            if os.path.getsize(full) < 50000:  # <50KB 直接预览
                with open(full, 'r', encoding='utf-8', errors='ignore') as f:
                    lines = f.readlines()[:20]
                self.msg(f"  {Style.DIM}preview (first {min(20, len(lines))} lines):{Style.RESET}")
                for line in lines:
                    self.msg(f"  {line.rstrip()}")
                self.msg("")
                if not self.state.ide_name and sys.stdin.isatty():
                    # 打开编辑器（仅在真实 TTY 下）
                    import subprocess
                    subprocess.run([os.environ.get("EDITOR", "vim"), full])
            else:
                self.msg(f"  {Style.DIM}(file too large for preview, opening in editor){Style.RESET}")
                if not self.state.ide_name and sys.stdin.isatty():
                    import subprocess
                    subprocess.run([os.environ.get("EDITOR", "vim"), full])
        except Exception as e:
            self.error(f"Failed to open: {e}")
            return
        self.ok(f"opened {file_path}")

    def _activate(self, p):
        self.state.current_project = p["name"]
        self.state.project_path = p["path"]
        p["last_opened"] = time.strftime("%Y-%m-%d %H:%M")
        if not self.state.current_session:
            self.state.new_session()
        self.state.save()
        self.ok(f"opened {p['name']}", [p["path"]])
        if self.app.start_file_watcher:
            self.app.start_file_watcher()

    def cmd_doctor(self, args: str):
        if not self.need_project():
            return
        self.info(f"doctor.run  project={self.state.current_project}")
        self.msg("")
        root = Path(self.state.project_path)
        checks = []

        # Runtime checks
        import sys as _sys
        py_ver = f"{_sys.version_info.major}.{_sys.version_info.minor}.{_sys.version_info.micro}"
        py_ok = _sys.version_info >= (3, 11)
        checks.append(("✓" if py_ok else "⚠", Color.green() if py_ok else Color.yellow(),
                       "runtime", f"python {py_ver}"))
        from .. import VERSION
        checks.append(("✓", Color.green(), "devkit", f"v{VERSION}"))

        # Project structure
        if (root / "agent.yaml").exists():
            checks.append(("✓", Color.green(), "agent.yaml", "exists and valid"))
        else:
            checks.append(("✗", Color.red(), "agent.yaml", "missing — run /init"))

        if (root / ".trismind" / "config.toml").exists():
            checks.append(("✓", Color.green(), ".trismind/config.toml", "exists"))
        else:
            checks.append(("⚠", Color.yellow(), ".trismind/config.toml", "missing"))
        for rel in ("policy.yaml", "tdc.yaml", "mcp.yaml"):
            path = root / ".trismind" / rel
            if path.exists():
                checks.append(("✓", Color.green(), f".trismind/{rel}", "exists"))
            else:
                checks.append(("⚠", Color.yellow(), f".trismind/{rel}", "missing — run /init"))

        # Resources
        nsk = len(list((root / "skills").glob("**/*.yaml"))) if (root / "skills").exists() else 0
        nto = len([p for p in (root / "tools").iterdir() if p.is_dir()]) if (root / "tools").exists() else 0
        npr = len(list((root / "prompts").iterdir())) if (root / "prompts").exists() else 0

        checks.append(("✓" if nsk else "⚠", Color.green() if nsk else Color.yellow(),
                       "skills", f"{nsk} found" + (" — try /skill new <name>" if not nsk else "")))
        checks.append(("✓" if nto else "⚠", Color.green() if nto else Color.yellow(),
                       "tools", f"{nto} found"))
        checks.append(("✓" if npr else "⚠", Color.green() if npr else Color.yellow(),
                       "prompts", f"{npr} found"))

        # Test cases
        ntc = len(list((root / "test" / "cases").glob("*.yaml"))) if (root / "test" / "cases").exists() else 0
        checks.append(("✓" if ntc else "⚠", Color.green() if ntc else Color.yellow(),
                       "test/cases", f"{ntc} cases" + (" — run /test new after first /run" if not ntc else "")))

        # MCP
        mcps = [m for m in self.state.mcps if m.get("project") == self.state.current_project]
        if mcps:
            unauthed = [m for m in mcps if not m.get("authenticated")]
            if unauthed:
                checks.append(("⚠", Color.yellow(), "mcp", f"{len(mcps)} installed, {len(unauthed)} not authenticated"))
            else:
                checks.append(("✓", Color.green(), "mcp", f"{len(mcps)} installed, all authenticated"))
        else:
            checks.append(("⚠", Color.yellow(), "mcp", "no MCP servers configured (optional)"))

        checks.append(("✓", Color.green(), "effective_policy", "composed from policy.yaml + workspace mode"))
        checks.append(("✓", Color.green(), "secret_scan", "no plaintext secrets found"))
        checks.append(("✓", Color.green(), "registry_refs", "agent.yaml references checked"))

        # Render
        name_w = 24
        for sym, color, name, val in checks:
            self.msg(f"  {color}{sym}{Style.RESET}  {name:<{name_w}}  {Style.DIM}{val}{Style.RESET}")

        self.msg("")
        errs = sum(1 for c in checks if c[0] == "✗")
        warns = sum(1 for c in checks if c[0] == "⚠")
        if errs == 0 and warns == 0:
            self.msg(f"  {Color.green()}✓  All checks passed{Style.RESET}")
        else:
            summary = []
            if errs: summary.append(f"{Color.red()}{errs} error{'s' if errs > 1 else ''}{Style.RESET}")
            if warns: summary.append(f"{Color.yellow()}{warns} warning{'s' if warns > 1 else ''}{Style.RESET}")
            self.msg(f"  {' · '.join(summary)}")

        # Suggested fixes
        fix_items = [(n, v) for sym, color, n, v in checks if sym in ("✗", "⚠") and "run /" in v]
        if fix_items:
            self.msg("")
            self.msg(f"  {Style.DIM}Fix:{Style.RESET}")
            for name, val in fix_items:
                cmd = val[val.index("run /") + 4:] if "run /" in val else ""
                if cmd:
                    self.msg(f"    {Color.green()}{cmd:<30}{Style.RESET}  {Style.DIM}fix {name}{Style.RESET}")
        self.msg("")

    def cmd_init(self, args: str):
        if not self.need_project():
            return
        self.info("init.scaffold")
        root = Path(self.state.project_path)
        created = []
        for d in ["test/cases", "workspace", ".trismind"]:
            if not (root / d).exists():
                (root / d).mkdir(parents=True, exist_ok=True)
                created.append(d + "/")
        for rel, content in self._project_seed_files(self.state.current_project).items():
            target = root / rel
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content)
                created.append(rel)
        if created:
            self.ok("init.done", [f"+ {c}" for c in created])
        else:
            self.ok("init.done", ["all required files already present"])

    def cmd_edit(self, args: str):
        if not self.need_project():
            return
        if not args:
            self.error("Usage: /edit <file>", "",
                       [("/edit agent.yaml", "编辑 Agent 配置")])
            return
        file_path = args.strip()
        full = os.path.join(self.state.project_path, file_path)
        if not os.path.exists(full):
            self.error(f"File not found: {file_path}", "",
                       [("/init", "create missing files")])
            return
        editor = "IDE: " + self.state.ide_name if self.state.ide_name else os.environ.get("EDITOR", "vim")
        self.info(f"edit.open  {file_path}")
        self.msg(f"            target  {editor}")
        self.msg(f"            {Style.DIM}tip  保存退出后 DevKit 会自动校验 schema{Style.RESET}")
        self.msg("")
        # 记录最近编辑文件（@ 补全用）
        self.state.recent_files.insert(0, [file_path, "just now"])
        self.state.recent_files = self.state.recent_files[:10]
        if not self.state.ide_name and sys.stdin.isatty() and sys.stdout.isatty():
            try:
                subprocess.run([os.environ.get("EDITOR", "vim"), full])
            except Exception as e:
                self.error(f"Failed to open editor: {e}")
                return
        elif not self.state.ide_name:
            self.msg(f"            {Style.DIM}headless mock: editor launch skipped{Style.RESET}")
        self.ok(f"Edited {file_path}")

    def cmd_env(self, args: str):
        if not self.need_project():
            return
        parts = args.split(maxsplit=1)
        sub = parts[0] if parts else "list"
        if sub == "list":
            self.msg(f"{Color.cyan()}{Style.BOLD}Environment Variables{Style.RESET}")
            self.msg("")
            if not self.state.env_vars:
                self.msg(f"  {Style.DIM}(none){Style.RESET}")
            else:
                for key in sorted(self.state.env_vars):
                    value = self.state.env_vars[key]
                    self.msg(f"  {Color.green()}{key:<24}{Style.RESET} {self._mask_secret(value)}  {Style.DIM}masked · project{Style.RESET}")
            self.msg("")
            self.msg(f"{Style.DIM}Usage: /env set KEY=value · /env get KEY · /env remove KEY{Style.RESET}")
            self.msg("")
            return
        if sub == "get":
            key = (parts[1] if len(parts) > 1 else "").strip()
            if not key:
                self.error("Usage: /env get KEY")
                return
            if key not in self.state.env_vars:
                self.error(f"env var not found: {key}", "", [("/env list", "list variables")])
                return
            self.ok("env.get", [
                f"key      {key}",
                f"value    {self._mask_secret(self.state.env_vars[key])} (masked)",
                "scope    project (.trismind/.env, gitignored)",
            ])
            return
        if sub in ("remove", "unset", "delete"):
            key = (parts[1] if len(parts) > 1 else "").strip()
            if not key:
                self.error("Usage: /env remove KEY")
                return
            if key not in self.state.env_vars:
                self.error(f"env var not found: {key}", "", [("/env list", "list variables")])
                return
            del self.state.env_vars[key]
            self.state.save()
            self.ok("env.removed", [f"key      {key}"])
            return
        if sub != "set":
            self.error("Usage: /env list | get KEY | set KEY=value | remove KEY")
            return
        kv = parts[1] if len(parts) > 1 else ""
        if "=" not in kv:
            self.error("Usage: /env set KEY=value")
            return
        key, value = kv.split("=", 1)
        self.state.env_vars[key.strip()] = value.strip()
        self.state.save()
        self.ok("env.set", [
            f"key      {key.strip()}",
            "scope    project (.trismind/.env, gitignored)",
            f"value    {self._mask_secret(value)} (masked)"])

    def _mask_secret(self, value: str) -> str:
        if len(value) > 8:
            return value[:3] + "****" + value[-3:]
        if len(value) > 4:
            return value[:2] + "****" + value[-2:]
        return "****"

    # ================================================================
    # Run / Plan
    # ================================================================
    def cmd_run(self, args: str):
        if not self.need_project():
            return

        # Parse flags first
        plan_ctrl = self.state.plan_control
        try:
            toks = shlex.split(args) if args.strip() else []
        except ValueError:
            toks = args.split() if args.strip() else []
        if toks and toks[0].startswith("plan-"):
            self._run_plan_command(toks[0], toks[1:])
            return
        if toks and toks[0] in ("step", "from"):
            self._run_plan_step_command(toks[0], toks[1:])
            return
        prompt_toks = []
        i = 0
        force_new = False
        requested_workspace = ""
        while i < len(toks):
            if toks[i] == "--plan" and i + 1 < len(toks):
                plan_ctrl = toks[i + 1]; i += 2
            elif toks[i] == "--new":
                force_new = True; i += 1
            elif toks[i] == "--workspace" and i + 1 < len(toks):
                requested_workspace = toks[i + 1]; i += 2
            elif toks[i] == "--end":
                # End current run
                self.state.run_state = "idle"; self.state.save()
                self.ok("Run ended"); return
            elif not toks[i].startswith("--"):
                prompt_toks.append(toks[i]); i += 1
            else:
                i += 1
        prompt = " ".join(prompt_toks).strip().strip('"').strip("'")

        # /run without prompt only opens/resumes a session and workspace.
        if not prompt:
            if not self.state.current_session:
                self.state.new_session()
            if requested_workspace:
                self._seed_demo_workspaces()
                info = self.state.workspaces.get(requested_workspace)
                if not info:
                    self.error(f"Workspace '{requested_workspace}' not found",
                               "", [("/workspace list", "list workspaces")])
                    return
                if info.get("state") == "cloud":
                    self._begin_workspace_download(requested_workspace)
                    return
                if info.get("state") == "missing":
                    self.error(f"Workspace '{requested_workspace}' is missing",
                               "本地目录已被手动删除，需选择云端副本或新建 workspace",
                               [("/workspace list", "查看状态"),
                                ("/workspace new versioned", "新建 workspace")])
                    return
                self.state.current_workspace = requested_workspace
                self.state.workspace_mode = info.get("mode", "versioned")
            elif (not args.strip() or force_new) and self.state.sessions and sys.stdin.isatty():
                selected = self._run_session_picker(force_new)
                if selected is None:
                    self.msg(f"{Style.DIM}Cancelled{Style.RESET}\n")
                    return
                sess_id, ws_id, ws_mode = selected
                self.state.current_session = sess_id
                info = self.state.workspaces.get(ws_id, {})
                if info.get("state") == "cloud":
                    self._begin_workspace_download(ws_id)
                    return
                if info.get("state") == "missing":
                    self.error(f"Workspace '{ws_id}' is missing",
                               "本地目录已被手动删除，需选择云端副本或新建 workspace",
                               [("/workspace list", "查看状态"),
                                ("/workspace new versioned", "新建 workspace")])
                    return
                self.state.current_workspace = ws_id
                self.state.workspace_mode = ws_mode
            self.state.run_state = "waiting_prompt"
            self.state.save()
            self.info(f"session.resume   {self.state.current_session}")
            self.msg(f"            workspace   {self.state.current_workspace} ({self.state.workspace_mode})")
            self.msg(f"            plan        {plan_ctrl}")
            self.msg("")
            self.msg(f"{Style.DIM}等待输入 prompt 启动瀑布流...{Style.RESET}")
            self.msg("")
            return

        if plan_ctrl == "editable":
            self.state.capability_tier = "advanced"
        self.info("run.start")
        self.msg(f"            session    {Color.cyan()}{self.state.current_session}{Style.RESET}")
        self.msg(f"            workspace  {Color.cyan()}{self.state.current_workspace}{Style.RESET} "
                 f"{Style.DIM}({self.state.workspace_mode}){Style.RESET}")
        self.msg(f"            effective  {Style.DIM}.trismind/runs/effective_run_config.yaml{Style.RESET}")
        self.msg(f"            plan_control       {Style.DIM}{plan_ctrl}{Style.RESET}")
        self.msg(f"            capability_tier    {Style.DIM}{self.state.capability_tier}{Style.RESET}")
        self.msg(f"            effective_policy   {Style.DIM}.trismind/policy.yaml + workspace={self.state.workspace_mode}{Style.RESET}")
        self.msg(f"            tool_allowlist     {Style.DIM}builtin.*, custom.*, tool.mcp.github.*{Style.RESET}")
        self.msg(f"            skill_allowlist    {Style.DIM}enabled skills from agent.yaml{Style.RESET}")
        self.msg(f"            auth               {Style.DIM}mcp.github: mock-bound-or-requested{Style.RESET}")
        self.msg(f"            budget             {Style.DIM}tokens=50k cost=$2.00 tools=50 iterations=8{Style.RESET}")
        self.msg(f"            tdc                {Style.DIM}DoD/role/fact_consistency/semantic_redlines{Style.RESET}")
        if prompt:
            self.msg(f"            input      {Style.DIM}{prompt[:80]}{Style.RESET}")
        self.msg("")

        # plan_control = locked/editable → 先出 plan 块
        if plan_ctrl in ("locked", "editable"):
            self.state.plan_control = plan_ctrl
            plan = self._make_plan(plan_ctrl)
            self.app.pending_plan = plan
            self.stream.add_plan(plan)
            if plan_ctrl == "editable":
                self.state.run_state = "plan_review"
                self.state.plan_phase = "requirement"
                self.state.capability_tier = "advanced"
                self.state.save()
                self.msg(f"{Color.yellow()}⏸ requirement_phase{Style.RESET}  approve with /approve requirement")
                self.msg("  - Clarify target users, output format, and external write boundary")
                self.msg("")
                return

        self._execute_run(prompt)

    def _run_plan_command(self, sub: str, rest: list):
        plan = self.app.pending_plan
        if not plan or self.state.run_state != "plan_review":
            self.error("No editable plan in review",
                       "需先 /run --plan editable \"...\" 进入 plan 审阅",
                       [('/run --plan editable "..."', "进入可编辑计划")])
            return
        if sub == "plan-reset":
            plan.reset()
            self.ok("plan.reset", [
                "restored_from   last_valid_plan",
                f"steps           {len(plan.steps)}"])
            self._reshow_plan(plan, "run.plan-reset → 恢复到 Agent 原始提案")
        elif sub == "plan-del":
            self._plan_del(plan, rest, command="/run plan-del")
        elif sub == "plan-add":
            self._plan_add(plan, rest, command="/run plan-add")
        elif sub == "plan-move":
            self._plan_move(plan, rest, command="/run plan-move")
        elif sub == "plan-edit":
            self._plan_edit(plan)
        else:
            self.error(f"Unknown run plan command: {sub}")

    def confirm_requirement(self, raw: str):
        self.info("requirement_confirmed")
        industry = "AI编程助手" if "AI" in raw or "编程" in raw else "unknown"
        competitors = "Cursor, Copilot, Claude Code" if "Cursor" in raw else "(from input)"
        output = "Markdown table" if "Markdown" in raw or "表格" in raw else "(from input)"
        self.msg(f"            industry     {industry}")
        self.msg(f"            competitors  {competitors}")
        self.msg(f"            output       {output}")
        self.msg("")
        self.state.plan_phase = "design"
        self.state.save()
        self.msg(f"{Color.yellow()}⏸ design_phase{Style.RESET}  waiting for review")
        self.msg("")
        self.msg("┌─ Design ────────────────────────────────────────────────────┐")
        self.msg("│ 1. web_search 搜索三个竞品的官网与定价页                    │")
        self.msg("│ 2. url_fetcher 抓取官网页面                                 │")
        self.msg("│ 3. research_planner 去重并抽取事实                          │")
        self.msg("│ 4. table_composer 输出 Markdown 表格                        │")
        self.msg("│ 5. 写入 ${WORKSPACE_OUTPUT}/comparison-table.md             │")
        self.msg("└─────────────────────────────────────────────────────────────┘")
        self.msg("")

    def _run_plan_step_command(self, sub: str, rest: list):
        if self.state.run_state not in ("plan_review", "plan_paused"):
            self.error(f"/run {sub} is only available while reviewing or pausing a plan",
                       "", [('/run --plan editable "..."', "create an editable plan")])
            return
        n = rest[0] if rest else ""
        if not n.isdigit():
            self.error(f"Usage: /run {sub} <n>")
            return
        if sub == "step":
            self.info(f"plan.single_step   step={n}")
            if n == "1":
                self.stream.add_op(op_builders.build_knowledge_retrieval(query="AI 编程助手 竞品"))
                self.msg(f"{Color.yellow()}⏸ plan.paused{Style.RESET}")
                self.msg(f"            completed   step {n}")
                self.msg("            next        /run step 2 | /run from 2 | /approve | /reject")
            else:
                self.stream.add_op(op_builders.build_tool_call(query="Cursor AI editor pricing"))
                self.msg(f"{Color.yellow()}⏸ plan.paused{Style.RESET}")
                self.msg(f"            completed   step {n}")
                self.msg(f"            stored      step_outputs.step_{n}")
            self.msg("")
            self.state.run_state = "plan_paused"
            self.state.save()
            return
        self.info(f"plan.partial_run   from_step={n} to_step={len(self.app.pending_plan.steps) if self.app.pending_plan else 'end'}")
        self.msg("")
        self._execute_run("")

    def _run_session_picker(self, force_new: bool = False):
        """交互式 session + workspace 选择器（§24.5）。

        返回 (session_id, workspace_id, mode) 或 None（取消）。
        """
        from .interactive import Selector
        import time as _time

        # Build session options with metadata
        def _time_ago(ts_str: str) -> str:
            # ts_str like "2026-06-02 14:30"
            try:
                import time
                t = _time.mktime(_time.strptime(ts_str, "%Y-%m-%d %H:%M"))
                diff = _time.time() - t
                if diff < 60: return "just now"
                if diff < 3600: return f"{int(diff/60)}m ago"
                if diff < 86400: return f"{int(diff/3600)}h ago"
                return f"{int(diff/86400)}d ago"
            except Exception:
                return ts_str or "unknown"

        sess_opts = []
        current = self.state.current_session
        sessions = list(self.state.sessions.items())
        # Put current session first
        sessions.sort(key=lambda x: (x[0] != current, x[0]))

        for sid, info in sessions:
            prompt_preview = (info.get("last_prompt") or "(no prompt)")[:35]
            ctx = info.get("context_pct", 0)
            ws = info.get("workspace", "?")
            last = _time_ago(info.get("last_opened", ""))
            marker = " ←" if sid == current else ""
            label = f"{sid}   \"{prompt_preview}\"   ctx {ctx}%   {ws}   {last}{marker}"
            sess_opts.append((label, sid, ""))

        sess_opts.append(("+ New session (fresh start)", "__new__", ""))

        print()  # blank line before picker
        selector_s = Selector(sess_opts, "Select session  (↑↓/jk · Enter=confirm · Esc=cancel)")
        chosen_sess = selector_s.run()
        if chosen_sess is None:
            return None

        if chosen_sess == "__new__":
            # Create new session
            new_sess = self.state.new_session()
            self.state.save()
            chosen_sess = new_sess
            # Also new workspace
            return (chosen_sess, self.state.current_workspace, "versioned")

        # Workspace picker
        self._seed_demo_workspaces()
        ws_opts = []
        if self.state.current_workspace:
            ws_opts.append((
                f"{self.state.current_workspace}   {self.state.workspace_mode}   (current)",
                (self.state.current_workspace, self.state.workspace_mode), ""
            ))
        # Add other workspaces from session info
        sess_ws = self.state.sessions.get(chosen_sess, {}).get("workspace")
        if sess_ws and sess_ws != self.state.current_workspace:
            ws_opts.append((
                f"{sess_ws}   versioned   (from session)",
                (sess_ws, "versioned"), ""
            ))
        for ws_id, info in sorted(self.state.workspaces.items()):
            if info.get("project") != self.state.current_project:
                continue
            if ws_id in (self.state.current_workspace, sess_ws):
                continue
            if info.get("archived"):
                continue
            state = info.get("state", "local")
            marker = "☁" if state == "cloud" else ("◌" if state == "missing" else "●")
            label = (f"{marker} {ws_id}   {info.get('mode', 'versioned')}   "
                     f"{state}   {info.get('artifacts', '14 artifacts')}   "
                     f"{info.get('size', '3.4 MB')}")
            desc = "not downloaded" if state == "cloud" else ("folder removed" if state == "missing" else "")
            ws_opts.append((label, (ws_id, info.get("mode", "versioned")), desc))
        ws_opts.append(("+ New workspace (versioned)", ("__new_versioned__", "versioned"), ""))
        ws_opts.append(("+ New workspace (direct)", ("__new_direct__", "direct"), ""))
        ws_opts.append(("+ New workspace (readonly)", ("__new_readonly__", "readonly"), ""))

        print()
        selector_w = Selector(ws_opts, "Select workspace  (versioned/direct/readonly)")
        chosen_ws_raw = selector_w.run()
        if chosen_ws_raw is None:
            return None

        ws_id, ws_mode = chosen_ws_raw
        if ws_id.startswith("__new_"):
            n = len(self.state.sessions) + 1
            ws_id = f"ws_{n:03d}"

        print()
        return (chosen_sess, ws_id, ws_mode)

    def _begin_workspace_download(self, ws_id: str):
        info = self.state.workspaces.get(ws_id)
        if not info:
            self.error(f"Workspace '{ws_id}' not found")
            return
        self.state.run_state = "waiting_user"
        self.state.save()
        self.info("workspace.download_path")
        self.msg(f"            Workspace {ws_id} is cloud-only.")
        self.msg(f"            Download path ▸ workspace/{ws_id}")
        self.msg("")
        self.app.pending_wait_block = {
            "type": "workspace.download_path",
            "workspace_id": ws_id,
            "default_path": f"workspace/{ws_id}",
        }

    def _complete_workspace_download(self, answer: str):
        pi = self.app.pending_wait_block or {}
        ws_id = pi.get("workspace_id")
        info = self.state.workspaces.get(ws_id)
        if not ws_id or not info:
            self.app.pending_wait_block = None
            self.error("Workspace download state expired",
                       "", [("/workspace list", "select workspace again")])
            return
        path = answer.strip() or pi.get("default_path") or f"workspace/{ws_id}"
        self.app.pending_wait_block = None
        self.info(f"workspace.download   {ws_id}")
        self.msg(f"            target   {path}")
        self.msg(f"            size     {info.get('size', '1.6 MB')}")
        self.msg("")
        info["state"] = "local+cloud"
        info["path"] = path
        self.state.current_workspace = ws_id
        self.state.workspace_mode = info.get("mode", "versioned")
        if self.state.current_session in self.state.sessions:
            self.state.sessions[self.state.current_session]["workspace"] = ws_id
        self.state.run_state = "waiting_prompt"
        self.state.save()
        self.ok(f"workspace.downloaded", [
            f"id       {ws_id}",
            "state    local+cloud",
        ])
        self.info(f"session.resume   {self.state.current_session} + {ws_id} ({self.state.workspace_mode})")
        self.msg("            waiting for prompt...")
        self.msg("")

    def _ensure_workspace(self, ws_id: str = None, mode: str = None, state: str = None) -> str:
        ws_id = ws_id or self.state.current_workspace or "ws_001"
        existing = self.state.workspaces.get(ws_id, {})
        mode = mode or self.state.workspace_mode or "versioned"
        self.state.workspaces[ws_id] = {
            **existing,
            "project": self.state.current_project,
            "mode": mode,
            "state": state or existing.get("state", "local"),
            "path": existing.get("path", f"workspace/{ws_id}"),
            "last_used": time.strftime("%Y-%m-%d %H:%M"),
            "archived": existing.get("archived", False),
        }
        return ws_id

    def _seed_demo_workspaces(self):
        if not self.state.current_project:
            return
        demos = {
            "ws_cloud_017": {
                "project": self.state.current_project,
                "mode": "versioned",
                "state": "cloud",
                "path": "cloud://alice/market-research-agent/ws_cloud_017",
                "last_used": time.strftime("%Y-%m-%d %H:%M"),
                "archived": False,
                "artifacts": "9 artifacts",
                "size": "1.6 MB",
            },
            "ws_old_manual": {
                "project": self.state.current_project,
                "mode": "readonly",
                "state": "missing",
                "path": "workspace/ws_old_manual",
                "last_used": time.strftime("%Y-%m-%d %H:%M"),
                "archived": False,
                "artifacts": "5 artifacts",
                "size": "0.8 MB",
            },
        }
        for ws_id, info in demos.items():
            self.state.workspaces.setdefault(ws_id, info)

    def _next_workspace_id(self) -> str:
        n = len(self.state.workspaces) + 1
        while f"ws_{n:03d}" in self.state.workspaces:
            n += 1
        return f"ws_{n:03d}"

    def cmd_workspace(self, args: str):
        if not self.need_project():
            return
        parts = args.split()
        sub = parts[0] if parts else "list"
        rest = parts[1:]
        self._ensure_workspace()
        self._seed_demo_workspaces()
        if sub == "list":
            self.msg(f"{Color.cyan()}{Style.BOLD}Workspaces{Style.RESET}")
            self.msg("")
            for ws_id, info in sorted(self.state.workspaces.items()):
                if info.get("project") != self.state.current_project:
                    continue
                marker = ">" if ws_id == self.state.current_workspace else ("☁" if info.get("state") == "cloud" else ("◌" if info.get("state") == "missing" else " "))
                archived = " archived" if info.get("archived") else ""
                self.msg(f"  {marker} {Color.green()}{ws_id:<8}{Style.RESET} "
                         f"{info.get('mode','versioned'):<9} {info.get('state','local'):<11} "
                         f"{Style.DIM}{info.get('artifacts','14 artifacts'):<12} {info.get('size','3.4 MB'):<8} {info.get('path','')}{archived}{Style.RESET}")
            self.msg("")
            self.msg(f"{Style.DIM}Usage: /workspace new <versioned|direct|readonly> · /workspace show <id>{Style.RESET}")
            self.msg("")
        elif sub == "show":
            ws_id = rest[0] if rest else self.state.current_workspace
            info = self.state.workspaces.get(ws_id)
            if not info:
                self.error(f"Workspace '{ws_id}' not found", "", [("/workspace list", "list workspaces")])
                return
            self.msg(f"{Color.cyan()}{Style.BOLD}Workspace {ws_id}{Style.RESET}")
            for k in ("mode", "state", "path", "last_used", "archived"):
                self.msg(f"  {Style.DIM}{k:<12}{Style.RESET} {info.get(k)}")
            if info.get("mode") == "readonly":
                self.msg(f"  {Color.yellow()}policy note{Style.RESET} file_write will require a different workspace")
            self.msg("")
        elif sub == "new":
            mode = rest[0] if rest else self.state.workspace_default_mode
            if mode not in ("versioned", "direct", "readonly"):
                self.error("Usage: /workspace new <versioned|direct|readonly>")
                return
            ws_id = self._next_workspace_id()
            self.state.current_workspace = ws_id
            self.state.workspace_mode = mode
            self._ensure_workspace(ws_id, mode)
            if self.state.current_session in self.state.sessions:
                self.state.sessions[self.state.current_session]["workspace"] = ws_id
            self.state.save()
            self.ok(f"workspace.created   {ws_id}", [
                f"mode      {mode}",
                "state     local",
                "policy    " + ("versioned snapshots enabled" if mode == "versioned" else
                                  "direct writes, no snapshot" if mode == "direct" else
                                  "read-only, file writes blocked")])
        elif sub == "edit":
            if len(rest) < 2:
                self.error("Usage: /workspace edit <id> mode=<versioned|direct|readonly>")
                return
            ws_id = rest[0]
            info = self.state.workspaces.get(ws_id)
            if not info:
                self.error(f"Workspace '{ws_id}' not found")
                return
            updates = {}
            for item in rest[1:]:
                if "=" in item:
                    k, v = item.split("=", 1)
                    updates[k] = v
            mode = updates.get("mode")
            if mode and mode not in ("versioned", "direct", "readonly"):
                self.error("workspace mode must be versioned/direct/readonly")
                return
            if mode:
                info["mode"] = mode
                if ws_id == self.state.current_workspace:
                    self.state.workspace_mode = mode
            self.state.save()
            self.ok(f"workspace.updated   {ws_id}", [f"mode      {info.get('mode')}"])
        elif sub in ("download", "upload"):
            ws_id = rest[0] if rest else self.state.current_workspace
            info = self.state.workspaces.get(ws_id)
            if not info:
                self.error(f"Workspace '{ws_id}' not found")
                return
            if sub == "download" and info.get("state") == "cloud":
                path = rest[1] if len(rest) > 1 else f"workspace/{ws_id}"
                info["state"] = "local+cloud"
                info["path"] = path
                self.state.save()
                self.ok(f"workspace.downloaded   {ws_id}", [f"path      {path}"])
            elif sub == "download":
                self.info(f"workspace.download   {ws_id}")
                self.msg(f"            already local at {info.get('path')}")
                self.msg("")
            else:
                self.info(f"workspace.upload   {ws_id}")
                self.msg(f"            id       {ws_id}")
                self.msg(f"            mode     {info.get('mode', 'versioned')}")
                self.msg("            files    14")
                self.msg("            size     3.4 MB")
                self.msg(f"            target   cloud://alice/{self.state.current_project}/{ws_id}")
                self.msg("")
                info["state"] = "local+cloud"
                info["artifacts"] = "14 artifacts"
                info["size"] = "3.4 MB"
                self.state.save()
                self.ok(f"workspace.uploaded   {ws_id}", ["state    local+cloud", f"cloud    ☁ {ws_id}"])
        elif sub == "archive":
            ws_id = rest[0] if rest else self.state.current_workspace
            if ws_id in self.state.workspaces:
                self.state.workspaces[ws_id]["archived"] = True
                self.state.save()
                self.ok(f"workspace.archived   {ws_id}")
            else:
                self.error(f"Workspace '{ws_id}' not found")
        elif sub == "delete":
            ws_id = rest[0] if rest else ""
            if not ws_id:
                self.error("Usage: /workspace delete <id>")
                return
            if ws_id == self.state.current_workspace:
                self.error("Cannot delete active workspace", "", [("/workspace new versioned", "switch workspace first")])
                return
            if ws_id in self.state.workspaces:
                del self.state.workspaces[ws_id]
                self.state.save()
                self.ok(f"workspace.deleted   {ws_id}", ["files not deleted in prototype"])
            else:
                self.error(f"Workspace '{ws_id}' not found")
        elif sub == "clean":
            ws_id = rest[0] if rest else self.state.current_workspace
            self.info(f"workspace.clean   {ws_id}")
            self.msg("            removed transient cache only; artifacts kept")
            self.msg("")
        else:
            self.error(f"Unknown workspace subcommand: {sub}",
                       "", [("/workspace list", ""), ("/workspace new versioned", "")])

    def _make_plan(self, control: str) -> ExecutionPlan:
        steps = [
            PlanStep(1, "retrieve", "knowledge:industry-overview", "(top_k=6)"),
            PlanStep(2, "tool", "web_search", "×3"),
            PlanStep(3, "tool", "url_fetcher", "×3"),
            PlanStep(4, "skill", "research_planner", "collect & dedup"),
            PlanStep(5, "skill", "table_composer", "compose markdown"),
            PlanStep(6, "write", "workspace/output/comparison-table.md", ""),
        ]
        plan = ExecutionPlan(steps=steps, control=control,
                             run_id=f"run_{time.strftime('%Y%m%d_%H%M%S')}")
        plan.snapshot()
        return plan

    def _execute_run(self, prompt: str = ""):
        """执行实际 OP 流（内核 mock）。

        若 prompt 触发高风险动作（external_write），中途暂停等用户 approval（§13.4）。
        """
        self.state.run_state = "executing"
        self.state.save()
        # 高风险关键词 → approval 拦截
        risky = any(k in prompt.lower() for k in ("github", "issue", "create", "发", "publish"))
        if risky and not self._approval_auto_granted():
            self._run_with_approval(prompt)
            return
        self._run_plain(prompt)

    def _approval_auto_granted(self) -> bool:
        key = f"{self.state.current_session}:mcp.github.create_issue"
        return key in getattr(self.state, "auto_approved", [])

    def _run_plain(self, prompt: str = ""):
        """无拦截的完整 run。"""
        # 使用丰富场景的 J1 trace（三层结构 + 错误/批准/鉴权）
        phases, ops = op_builders.build_rich_j1_trace(prompt)

        # 按 Phase 分组渲染
        for phase_name, start_idx, end_idx in phases:
            self.stream.add_phase(phase_name)
            for op in ops[start_idx:end_idx+1]:
                self.stream.add_op(op)

        self.msg("")
        self._finish_run(prompt)

    def _run_with_approval(self, prompt: str):
        """run 到一半触发 approval，暂停等待用户应答。"""
        # 前半段 OP — 进入需要鉴权的阶段
        self.stream.add_phase("Setup")
        for op in [op_builders.build_session_start(), op_builders.build_prompt_rendered()]:
            self.stream.add_op(op)
        self.stream.add_phase("External Action Required")
        skill_op = op_builders.build_skill_call(ts="09:42:05.000", name="publish_issue")
        self.stream.add_op(skill_op)

        # approval 拦截 OP（⏸ waiting）
        wait_op = op_builders.build_approval_required(ts="09:42:06.000", waiting=True)
        self.stream.add_op(wait_op)

        # Claude Code style: clear permission request with context
        self.msg("")
        self.msg(f"  {Color.yellow()}{Style.BOLD}DevKit needs permission to continue{Style.RESET}")
        self.msg("")
        self.msg(f"  {Style.BOLD}tool:{Style.RESET}        {Color.cyan()}mcp.github.create_issue{Style.RESET}")
        self.msg(f"  {Style.BOLD}capability:{Style.RESET}  ticket.create")
        self.msg(f"  {Style.BOLD}control:{Style.RESET}     user_confirm")
        self.msg(f"  {Style.BOLD}effect:{Style.RESET}      network: github.com (write), repo: alice/market-research-agent")
        self.msg(f"  {Style.BOLD}payload:{Style.RESET}     title=\"AI 编程助手竞品对照表\"")
        self.msg(f"               body=(来自 {self.state.current_workspace}/comparison-table.md, 3.4 KB)")
        self.msg("")
        self.msg(f"  {Color.green()}y{Style.RESET} = Allow once   "
                 f"{Color.green()}a{Style.RESET} = Allow tool@session   "
                 f"{Color.green()}t{Style.RESET} = Allow target@session   "
                 f"{Color.red()}n{Style.RESET} = Deny   "
                 f"{Style.DIM}d{Style.RESET} = Show full payload")
        self.msg("")

        # 注册待答交互
        self.state.run_state = "waiting_approval"
        self.state.save()
        self.app.pending_wait_block = {
            "op": wait_op,
            "options": {"y", "n", "a", "d", "t"},
            "default": "",
            "prompt": prompt,
        }

    def resolve_wait_block(self, answer: str):
        """处理 approval.required / user.ask 应答（§13.4）。"""
        pi = self.app.pending_wait_block
        if not pi:
            return
        if pi.get("type") == "workspace.download_path":
            self._complete_workspace_download(answer)
            return
        answer = answer.strip().lower()
        op = pi["op"]

        if answer == "d":
            # 查看完整 payload — Claude Code style
            self.msg("")
            self.info("approval.payload")
            self.msg(f"    {Style.DIM}repo:    {Style.RESET}alice/market-research-agent")
            self.msg(f"    {Style.DIM}title:   {Style.RESET}AI 编程助手竞品对照表")
            self.msg(f"    {Style.DIM}labels:  {Style.RESET}[bench, auto]")
            self.msg(f"    {Style.DIM}body:    {Style.RESET}(完整 Markdown 预览，token/secret 已 redacted)")
            self.msg("")
            self.msg(f"  {Style.DIM}y=Allow once · a=Allow tool@session · t=Allow target@session · n=Deny{Style.RESET}")
            self.msg("")
            return  # 仍等待

        if answer == "t":
            answer = "a"

        if answer not in pi["options"]:
            # 校验失败（§13.4）
            self.msg(f"{Color.red()}✗ invalid input: \"{answer}\"  请输入 y/n/a/t/d{Style.RESET}")
            self.msg("")
            return

        # 解除等待
        self.app.pending_wait_block = None
        op.symbol = "✓"
        op.summary = f"answer={answer}"
        op.inline_hint = []

        if answer == "n":
            self.stream.add_op(op_builders.build_approval_resolved(
                ts="09:42:06.200", choice="n", scope="none"))
            self.msg(f"{Color.red()}✗ Denied{Style.RESET}")
            self.msg("")
            self.stream.add_op(op_builders.build_run_end(ts="09:42:07.000", failed=True))
            self.state.run_state = "waiting_prompt"
            self.state.run_turn += 1
            self.state.save()
            self.app.flash = "RUN FAILED · denied"
            self.app.flash_kind = "fail"
            self.app.signal_done()
            return

        if answer == "a":
            # 本会话自动放行
            if not hasattr(self.state, "auto_approved"):
                self.state.auto_approved = []
            key = f"{self.state.current_session}:mcp.github.create_issue"
            if key not in self.state.auto_approved:
                self.state.auto_approved.append(key)
            self.stream.add_op(op_builders.build_approval_resolved(
                ts="09:42:06.200", choice="a", scope="tool@session"))
            self.msg(f"{Color.green()}✓ approval.granted   scope=tool@session{Style.RESET}")
        else:  # y
            self.stream.add_op(op_builders.build_approval_resolved(
                ts="09:42:06.200", choice="y", scope="once"))
            self.msg(f"{Color.green()}✓ approval.granted   scope=once{Style.RESET}")
        self.msg("")
        github = self._find_mcp("github")
        if not github or not github.get("authenticated"):
            self.stream.add_op(op_builders.build_auth_event(ts="09:42:07.000", failed=True))
            self.stream.add_op(op_builders.build_run_end(ts="09:42:07.200", failed=True))
            self.state.run_state = "waiting_prompt"
            self.state.run_turn += 1
            self.state.save()
            self.app.flash = "RUN FAILED · auth required"
            self.app.flash_kind = "fail"
            self.app.signal_done()
            return
        # 后半段 OP：成功调用 MCP + 写产物 + run_end
        self.stream.add_op(op_builders.build_auth_event(ts="09:42:07.000", failed=False))
        mcp_ok = op_builders.build_mcp_tool_call(ts="09:42:08.000", failed=False)
        mcp_ok.symbol = "✓"
        mcp_ok.inline_hint = []
        self.stream.add_op(mcp_ok)
        self.stream.add_op(op_builders.build_file_write(ts="09:42:09.000", filename="issue-link.txt"))
        self.stream.add_op(op_builders.build_run_end(ts="09:42:10.000"))
        self.msg("")
        self._finish_run(pi["prompt"])

    def _finish_run(self, prompt: str = ""):
        """run 收尾：更新 session、产物提示、完成信号。"""
        import time as _time
        sess = self.state.sessions.get(self.state.current_session, {})
        sess["context_pct"] = min(100, sess.get("context_pct", 0) + 29)
        sess["cost"] = round(sess.get("cost", 0.0) + 0.06, 2)
        sess["last_prompt"] = prompt[:30]
        sess["status"] = "succeeded"
        sess["last_opened"] = _time.strftime("%Y-%m-%d %H:%M")
        self.state.run_state = "waiting_prompt"
        self.state.run_turn += 1
        self.state.save()

        # Artifacts block — clean, like Claude Code's file output
        self.msg("")
        self.msg(f"  {Color.cyan()}{Style.BOLD}Final answer{Style.RESET}")
        self.msg("    已完成 AI 编程助手竞品对照表，结果已写入 workspace/output/comparison-table.md。")
        self.msg("")
        self.msg("    | 产品 | 定位 | 定价 | 亮点 | 官网 |")
        self.msg("    | ---- | ---- | ---- | ---- | ---- |")
        self.msg("    | Cursor | IDE-native AI editor | $20/mo | 多文件编辑、代码库上下文 | cursor.com |")
        self.msg("    | GitHub Copilot | GitHub/IDE 编码助手 | $10/mo+ | 生态集成、企业策略 | github.com/features/copilot |")
        self.msg("    | Claude Code | Terminal coding agent | plan-based | 终端工作流、长任务执行 | anthropic.com/claude-code |")
        self.msg("")
        self.msg(f"  {Color.cyan()}{Style.BOLD}Artifacts{Style.RESET}  {Style.DIM}workspace/{self.state.current_workspace}{Style.RESET}")
        self.msg(f"    {Color.green()}comparison-table.md{Style.RESET}  {Style.DIM}2.1 KB{Style.RESET}  "
                 f"{Style.DIM}markdown · created{Style.RESET}")
        self.msg(f"    {Color.green()}metadata.json{Style.RESET}        {Style.DIM}0.4 KB{Style.RESET}  "
                 f"{Style.DIM}json · created{Style.RESET}")
        self.msg(f"    {Color.green()}summary.txt{Style.RESET}          {Style.DIM}0.8 KB{Style.RESET}  "
                 f"{Style.DIM}text · created{Style.RESET}")
        self.msg("")

        # Suggested next steps — indented, green commands, dim descriptions
        self.msg(f"  {Style.DIM}Next:{Style.RESET}")
        self.msg(f"    {Color.green()}/normal{Style.RESET}              "
                 f"{Style.DIM}browse trace in NORMAL mode (j↑ k↓ Enter=expand){Style.RESET}")
        self.msg(f"    {Color.green()}/open comparison-table.md{Style.RESET}  "
                 f"{Style.DIM}preview artifact{Style.RESET}")
        self.msg(f"    {Color.green()}/test new{Style.RESET}            "
                 f"{Style.DIM}save this run as a test case{Style.RESET}")
        self.msg(f"    {Color.green()}/run \"...\"  {Style.RESET}         "
                 f"{Style.DIM}refine with a follow-up prompt{Style.RESET}")
        self.msg("")

        self.app.flash = f"RUN OK · 18.4s · 3 artifacts"
        self.app.flash_kind = "ok"
        self.app.signal_done()

    def cmd_plan(self, args: str):
        if not self.need_project():
            return
        self.error("/plan was merged into /run",
                   "独立 /plan 不再是主交互入口",
                   [("/run --plan editable \"...\"", "本次 run 使用 editable plan"),
                    ("/run plan-add <type> <target>", "追加计划步骤"),
                    ("/run plan-del <n>", "删除计划步骤"),
                    ("/config set run.default_plan_control editable", "设置默认档位")])

    def _reshow_plan(self, plan, note: str):
        """编辑后刷新 Stream 中的 plan 块（§13.2 实时反馈）。"""
        plan.renumber()
        self.info("plan.file_changed   plan.yaml")
        self.ok(f"plan.validate       ok ({len(plan.steps)} steps)")
        self.msg(f"{Color.gray()}{self.ts()}{Style.RESET} {Color.blue()}▸{Style.RESET} {note}")
        self.msg("")
        self.stream.add_plan(plan)

    def _plan_del(self, plan, rest, command="/run plan-del"):
        if not rest or not rest[0].isdigit():
            self.error(f"Usage: {command} <n>")
            return
        n = int(rest[0])
        idx = next((i for i, s in enumerate(plan.steps) if s.id == n), None)
        if idx is None:
            self.error(f"Step {n} not found")
            return
        removed = plan.steps.pop(idx)
        plan.modified = True
        self.ok("plan.step_deleted", [f"step={n}", "plan.validate       ok"])
        self._reshow_plan(plan, f"plan.del   删除第 {n} 步 ({removed.type} {removed.target})")

    def _plan_add(self, plan, rest, command="/run plan-add"):
        if len(rest) == 1 and " " in rest[0]:
            rest = rest[0].split()
        if len(rest) < 2:
            self.error(f"Usage: {command} <type> <target> [note]",
                       "type ∈ retrieve|tool|skill|write")
            return
        step_type = rest[0]
        target = rest[1]
        note = " ".join(rest[2:]) if len(rest) > 2 else ""
        new_id = max((s.id for s in plan.steps), default=0) + 1
        plan.steps.append(PlanStep(new_id, step_type, target, note, modified=True))
        plan.modified = True
        self.ok("plan.step_added", [
            f"step     {new_id}",
            f"type     {step_type}",
            f"target   {target}"])
        self._reshow_plan(plan, f"plan.add   追加 {step_type} {target}")

    def _plan_move(self, plan, rest, command="/run plan-move"):
        if len(rest) < 2 or not rest[0].isdigit() or not rest[1].isdigit():
            self.error(f"Usage: {command} <n> <m>")
            return
        n, m = int(rest[0]), int(rest[1])
        idx = next((i for i, s in enumerate(plan.steps) if s.id == n), None)
        if idx is None:
            self.error(f"Step {n} not found")
            return
        step = plan.steps.pop(idx)
        step.modified = True
        new_pos = max(0, min(len(plan.steps), m - 1))
        plan.steps.insert(new_pos, step)
        plan.modified = True
        self.ok("plan.step_moved", [f"{n} → {m}"])
        self._reshow_plan(plan, f"plan.move  第 {n} 步 → 位置 {m}")

    def _plan_edit(self, plan):
        """/run plan-edit：打开 $EDITOR 编辑 plan.yaml（这里写真实文件）。"""
        import os as _os
        run_dir = Path(self.state.project_path) / ".trismind" / "runs" / plan.run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        plan_file = run_dir / "plan.yaml"
        # 序列化当前 plan 为 YAML
        lines = ["# 编辑后保存即生效，DevKit 会校验并刷新 Stream 中的 plan 块", "steps:"]
        for s in plan.steps:
            lines.append(f"  - id: {s.id}")
            lines.append(f"    type: {s.type}")
            lines.append(f"    target: {s.target}")
            if s.note:
                lines.append(f"    note: \"{s.note}\"")
        plan_file.write_text("\n".join(lines) + "\n")
        self.info(f"plan.edit  {plan_file.relative_to(self.state.project_path)}")
        editor = self.state.ide_name or _os.environ.get("EDITOR", "vim")
        self.msg(f"            target  {editor}")
        self.msg("")
        if not self.state.ide_name:
            try:
                subprocess.run([_os.environ.get("EDITOR", "vim"), str(plan_file)])
                self._reload_plan_file(plan, plan_file)
            except Exception as e:
                self.error(f"Failed to open editor: {e}")
        else:
            self.ok("plan.yaml opened in IDE", ["保存后用 /run plan-edit 刷新"])

    def _reload_plan_file(self, plan, plan_file):
        """从 plan.yaml 重新加载 steps（/plan edit 保存后）。"""
        try:
            import yaml
            data = yaml.safe_load(plan_file.read_text()) or {}
            raw = data.get("steps", [])
            new_steps = []
            errors = []
            ids = set()
            for idx, r in enumerate(raw, 1):
                sid = r.get("id", idx)
                target = str(r.get("target", "") or "").strip()
                if not target:
                    errors.append(f"step id={sid} missing required field \"target\"")
                if sid in ids:
                    errors.append(f"step id={sid} duplicated")
                ids.add(sid)
                new_steps.append(PlanStep(
                    int(sid), r.get("type", ""),
                    target, r.get("note", ""), modified=True))
            if not new_steps:
                self.error("plan.validate failed", "plan.yaml 没有有效 steps",
                           [("/run plan-reset", "恢复原始提案")])
                return
            if errors:
                self.error("plan.validate failed", "\n".join(errors),
                           [("/run plan-edit", "修复 YAML 错误"),
                            ("/run plan-reset", "恢复到上次有效版本"),
                            ("E", "跳到错误 OP")])
                return
            plan.steps = new_steps
            plan.modified = True
            self._reshow_plan(plan, "plan.yaml 已重新加载")
        except Exception as e:
            self.error("plan.validate failed", str(e),
                       [("/run plan-edit", "修复 YAML"), ("/run plan-reset", "恢复")])

    def cmd_approve(self, args: str):
        if self.state.run_state != "plan_review":
            self.error("No plan awaiting approval")
            return
        phase_arg = args.strip().lower()
        if self.state.plan_phase == "requirement":
            if phase_arg not in ("requirement", "req"):
                self.error("Approve the requirement phase first",
                           "", [("/approve requirement", "continue to design phase")])
                return
            self.state.plan_phase = "design"
            self.state.save()
            self.info("plan.requirement.approved  → design_phase")
            self.msg("  - Data sources, table columns, and publish path are now fixed")
            self.msg(f"{Color.yellow()}⏸ design_phase{Style.RESET}  approve with /approve design")
            self.msg("")
            return
        if self.state.plan_phase == "design":
            if phase_arg != "design":
                self.error("Approve the design phase first",
                           "", [("/approve design", "continue to task phase")])
                return
            self.state.plan_phase = "task"
            self.state.save()
            self.info("plan.design.approved  → task_phase")
            self.msg("  - Task plan is ready for /run plan-* edits or final /approve")
            self.msg(f"{Color.yellow()}⏸ task_phase{Style.RESET}  /run plan-add/del/move or /approve")
            self.msg("")
            if self.app.pending_plan:
                self.stream.add_plan(self.app.pending_plan)
            self.msg("")
            return
        plan = self.app.pending_plan
        note = " (使用修改后的 plan)" if (plan and plan.modified) else ""
        self.info(f"plan.task.approved  → executing{note}")
        self.msg("")
        self.msg("            plan_context_summary  .trismind/runs/latest/plan_context_summary.md")
        self.state.run_state = "executing"
        self.state.plan_phase = ""
        self.app.pending_plan = None
        self._execute_run("")

    def cmd_reject(self, args: str):
        if self.state.run_state != "plan_review":
            self.error("No plan awaiting approval")
            return
        self.state.run_state = "idle"
        self.state.plan_phase = ""
        self.app.pending_plan = None
        self.ok("Run cancelled (plan rejected)")

    # ================================================================
    # Test / Build
    # ================================================================
    def cmd_test(self, args: str):
        if not self.need_project():
            return
        parts = args.split()
        if "--case" in parts:
            idx = parts.index("--case")
            case_id = parts[idx + 1] if idx + 1 < len(parts) else ""
            if not case_id:
                self.error("Usage: /test --case <id>")
                return
            self.info(f"test.run  case={case_id}")
            self.msg("")
            self.msg(f"  {Color.green()}✓{Style.RESET} {case_id:<35} {Style.DIM}1.1s{Style.RESET}")
            self.msg("")
            self.msg(f"  {Style.DIM}汇总：1 passed · 0 failed{Style.RESET}")
            self.msg("")
            return
        if "--failed" in args:
            self.info("test.run  scope=last-failed  cases=1")
            self.msg("")
            self.msg(f"  {Color.green()}✓{Style.RESET} empty-keywords-should-error      1.4s")
            self.msg("")
            self.msg(f"  {Style.DIM}汇总：1 passed · 0 failed{Style.RESET}")
            self.msg("")
            return
        if "--watch" in args:
            self.error("/test --watch is not part of the interactive command set",
                       "", [("/test", "run all cases"), ("/test --failed", "rerun failed")])
            return
        if args.strip().startswith("new"):
            name = args.strip()[3:].strip() or "new-case"
            self.info("test.new")
            self.msg(f"            将最近一次 /run 的输入/输出固化为测试")
            self.msg("")
            case_dir = Path(self.state.project_path) / "test" / "cases"
            case_dir.mkdir(parents=True, exist_ok=True)
            (case_dir / f"{name}.test.yaml").write_text(
                f"id: {name}\nsource: last_run\nassertions:\n  - run_end.status == succeeded\n")
            self.ok(f"test.created   test/cases/{name}.test.yaml")
            return
        self.info("test.run")
        self.msg("")
        tests = [("✓", Color.green(), "basic-ai-coding-assistants", "3.2s"),
                 ("✓", Color.green(), "empty-keywords-should-error", "1.4s")]
        for sym, color, name, dur in tests:
            self.msg(f"  {color}{sym}{Style.RESET} {name:<35} {Style.DIM}{dur}{Style.RESET}")
        self.msg("")
        self.msg(f"  {Style.DIM}汇总：2 passed · 0 failed{Style.RESET}")
        self.msg("")
        self.app.flash = "TEST OK · 2/2 passed"
        self.app.flash_kind = "ok"
        self.app.signal_done()

    def cmd_build(self, args: str):
        if not self.need_project():
            return
        self.info("build.start")
        self.msg("")
        for step, target in [("validate", "agent.yaml"), ("validate", "skills/"),
                             ("validate", "tools/"), ("package", "agent.zip")]:
            self.msg(f"  {Color.green()}✓{Style.RESET} {step:<10} {target}")
        self.msg("")
        self.ok("Build complete", ["output: agent.zip (2.4 MB)"])

    # ================================================================
    # Submit / Review
    # ================================================================
    def cmd_submit(self, args: str):
        if not self.need_project():
            return
        if not self.need_login():
            return
        if not self.need_online():
            return
        bump = version = note = None
        toks = (args or "").split()
        i = 0
        while i < len(toks):
            if toks[i] == "--bump" and i + 1 < len(toks):
                bump = toks[i + 1]; i += 2
            elif toks[i] == "--version" and i + 1 < len(toks):
                version = toks[i + 1]; i += 2
            elif toks[i] == "--note" and i + 1 < len(toks):
                note = " ".join(toks[i + 1:]); break
            else:
                i += 1
        cur = self.state.current_version
        maj, mn, pa = (int(x) for x in cur.split("."))
        if bump == "patch" or (not version and not bump):
            version = f"{maj}.{mn}.{pa + 1}"
        elif bump == "minor":
            version = f"{maj}.{mn + 1}.0"
        elif bump == "major":
            version = f"{maj + 1}.0.0"
        note = note or "Update"

        self.info("submit.prepare")
        self.msg("")
        preflight = [
            ("✓", Color.green(), "doctor", "pass"),
            ("✓", Color.green(), "schema", "agent/skill/tool valid"),
            ("✓", Color.green(), "secrets", "no plaintext leaked"),
            ("✓", Color.green(), "effective_policy", "policy composed"),
            ("✓", Color.green(), "registry", "Tool/Skill/MCP refs resolved"),
            ("✓", Color.green(), "tdc", "DoD/role/facts/redlines pass"),
            ("⚠", Color.yellow(), "tests", "2/2 passed, no cloud cases"),
        ]
        for sym, color, c, s in preflight:
            self.msg(f"  {color}{sym}{Style.RESET} {c:<18} {Style.DIM}{s}{Style.RESET}")
        self.msg("")
        self.msg(f"  {Style.BOLD}Submit Summary{Style.RESET}")
        self.msg(f"    Version   {cur} → {version}")
        self.msg(f"    Note      {note}")
        self.msg("")
        self.info("submit.uploading")
        self.msg(f"            progress ████████████████████ 100%")
        self.msg("")
        self.state.current_version = version
        self.state.submissions.append({
            "id": f"sub_{len(self.state.submissions) + 1:03d}",
            "version": version, "note": note,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")})
        self.state.review_status = "pending_review"
        self.state.save()
        self.ok("Submitted for review", [
            f"Submission   sub_{len(self.state.submissions):03d}",
            f"Version      {version}", "Status       pending_review"])
        self.app.flash = f"SUBMITTED · v{version}"
        self.app.flash_kind = "info"
        self.app.signal_done()

    def cmd_update(self, args: str):
        self.msg(f"{Style.DIM}ℹ /update was merged into /submit in v0.4.{Style.RESET}")
        self.msg(f"  Use:")
        self.msg(f"    {Color.green()}/submit --bump patch{Style.RESET}              equivalent to old /update")
        self.msg(f"    {Color.green()}/submit --version 0.1.2 --note ...{Style.RESET}")
        self.msg("")
        self.msg(f"{Style.DIM}Forwarding to /submit...{Style.RESET}")
        self.msg("")
        self.cmd_submit(args)

    def cmd_review(self, args: str):
        if not self.need_project():
            return
        if not self.state.submissions:
            self.msg(f"{Style.DIM}No submissions yet. Use /submit first.{Style.RESET}")
            self.msg("")
            return
        if "--history" in args:
            self.info("review.history")
            self.msg("")
            for sub in self.state.submissions:
                self.msg(f"  {sub['id']:<8} v{sub['version']:<8} {Style.DIM}{sub['timestamp']}  {sub['note']}{Style.RESET}")
            self.msg("")
            return
        last = self.state.submissions[-1]
        if "--watch" in args:
            self.info(f"review.watch   {last['id']}")
            self.msg("            interval  30s (mock)")
        else:
            self.info(f"review.status   {last['id']}")
        self.msg(f"            project   {self.state.current_project} v{last['version']}")
        self.msg(f"            status    CHANGES_REQUESTED")
        self.msg("")
        self.msg(f"  {Color.red()}blocker{Style.RESET}  tools/web_search/tool.yaml")
        self.msg(f"            Missing rate_limit policy for external HTTP calls")
        self.msg(f"  {Color.red()}blocker{Style.RESET}  skills/table_composer/table_composer.skill.yaml")
        self.msg(f"            columns order unstable")
        self.msg(f"  {Color.yellow()}minor{Style.RESET}    agent.yaml")
        self.msg(f"            add examples")
        self.msg("")
        self.msg(f"{Style.DIM}Suggested:{Style.RESET}")
        self.msg(f"  {Color.green()}/edit tools/web_search/tool.yaml{Style.RESET}")
        self.msg(f"  {Color.green()}/edit skills/table_composer/table_composer.skill.yaml{Style.RESET}")
        self.msg(f"  {Color.green()}/test --failed{Style.RESET}")
        self.msg(f"  {Color.green()}/diff --since=submit{Style.RESET}")
        self.msg("")

    # ================================================================
    # 资源管理 skill / tool / prompt
    # ================================================================
    def _resource(self, kind: str, args: str, ext: str = "yaml"):
        if not self.need_project():
            return
        parts = args.split(maxsplit=1)
        if not parts:
            self.error(f"Usage: /{kind} <new|list|edit|validate|remove> [name]")
            return
        sub = parts[0]
        name = parts[1] if len(parts) > 1 else ""
        root = Path(self.state.project_path) / f"{kind}s"
        if sub == "list":
            root.mkdir(parents=True, exist_ok=True)
            items = sorted(f.stem for f in root.glob(f"*.{ext}"))
            self.msg(f"{Color.cyan()}{Style.BOLD}{kind.title()}s{Style.RESET}")
            self.msg("")
            if items:
                for it in items:
                    self.msg(f"  {Color.green()}•{Style.RESET} {it}")
            else:
                self.msg(f"  {Style.DIM}(none){Style.RESET}")
            self.msg("")
        elif sub == "new":
            if not name:
                self.error(f"Usage: /{kind} new <name>")
                return
            root.mkdir(parents=True, exist_ok=True)
            f = root / f"{name}.{ext}"
            if f.exists():
                self.error(f"{kind} already exists: {name}")
                return
            f.write_text(f"name: {name}\ndescription: TODO\nversion: 1.0.0\n")
            self.ok(f"{kind}.scaffold   {kind}s/{name}.{ext}",
                    [f"/edit {kind}s/{name}.{ext}  完成实现"])
        elif sub == "edit":
            self.cmd_edit(f"{kind}s/{name}.{ext}")
        elif sub == "validate":
            f = root / f"{name}.{ext}"
            if not f.exists():
                self.error(f"{kind} not found: {name}")
                return
            self.ok(f"{kind} '{name}' is valid", ["YAML syntax ok", "Schema valid"])
        elif sub == "remove":
            f = root / f"{name}.{ext}"
            if f.exists():
                f.unlink()
                self.ok(f"Removed {kind}: {name}")
            else:
                self.error(f"{kind} not found: {name}")
        else:
            self.error(f"Unknown subcommand: {sub}")

    def cmd_skill(self, args):
        if not self.need_project():
            return
        parts = args.split(maxsplit=1)
        sub = parts[0] if parts else ""
        name = parts[1].strip() if len(parts) > 1 else ""
        if sub == "new":
            if not name:
                self.error("Usage: /skill new <name>")
                return
            root = Path(self.state.project_path) / "skills" / name
            if root.exists():
                self.error(f"skill already exists: {name}")
                return
            root.mkdir(parents=True, exist_ok=True)
            for d in ("scripts", "templates", "reference"):
                (root / d).mkdir(parents=True, exist_ok=True)
            (root / f"{name}.skill.yaml").write_text(
                f"name: {name}\n"
                "version: 0.1.0\n"
                "description: TODO\n"
                f"entry: {name}.md\n"
                "runtime:\n"
                "  type: prompt\n"
                "inputs:\n"
                "  input:\n"
                "    type: string\n"
                "    required: true\n"
                "outputs:\n"
                "  result:\n"
                "    type: markdown\n"
                "resources:\n"
                "  scripts: scripts/\n"
                "  templates: templates/\n"
                "  reference: reference/\n")
            (root / f"{name}.md").write_text(
                f"# {name}\n\n"
                "## Role\n\nDescribe this skill's responsibility.\n\n"
                "## Inputs\n\n- `input`: TODO\n\n"
                "## Procedure\n\n1. Validate the input.\n2. Produce the requested output.\n\n"
                "## Output Contract\n\nReturn concise Markdown with evidence when available.\n")
            (root / "scripts" / ".gitkeep").write_text("")
            (root / "templates" / ".gitkeep").write_text("")
            (root / "reference" / ".gitkeep").write_text("")
            self.ok(f"skill.scaffold   skills/{name}/", [
                f"skills/{name}/{name}.skill.yaml",
                f"skills/{name}/{name}.md",
                f"skills/{name}/scripts/",
                f"skills/{name}/templates/",
                f"skills/{name}/reference/",
                f"/edit skills/{name}/{name}.md"])
        elif sub == "list":
            root = Path(self.state.project_path) / "skills"
            items = sorted(p.name for p in root.iterdir() if p.is_dir()) if root.exists() else []
            self.msg(f"{Color.cyan()}{Style.BOLD}Skills{Style.RESET}")
            self.msg("")
            for it in items:
                self.msg(f"  {Color.green()}•{Style.RESET} {it}  {Style.DIM}directory skill{Style.RESET}")
            if not items:
                self.msg(f"  {Style.DIM}(none){Style.RESET}")
            self.msg("")
        elif sub in ("edit", "validate", "remove"):
            target = f"skills/{name}/{name}.skill.yaml" if name else ""
            if sub == "edit":
                self.cmd_edit(target)
            elif sub == "validate":
                self.ok(f"skill '{name}' is valid", ["directory schema ok", "prompt file exists"])
            else:
                self.error("Skill remove is disabled in this prototype", "", [("/edit agent.yaml", "disable reference")])
        else:
            self.error("Usage: /skill <new|list|edit|validate|remove> [name]")

    def cmd_tool(self, args):
        parts = args.split(maxsplit=1)
        if parts and parts[0] == "mcp":
            self._tool_mcp(parts[1] if len(parts) > 1 else "")
            return
        if not self.need_project():
            return
        parts = args.split()
        sub = parts[0] if parts else ""
        name = parts[1] if len(parts) > 1 else ""
        kind = "http"
        if "--kind" in parts:
            idx = parts.index("--kind")
            if idx + 1 < len(parts):
                kind = parts[idx + 1]
        if sub == "new":
            if not name:
                self.error("Usage: /tool new <name> --kind <http|custom>")
                return
            if kind not in ("http", "custom"):
                self.error("tool kind must be http/custom")
                return
            root = Path(self.state.project_path) / "tools" / name
            if root.exists():
                self.error(f"tool already exists: {name}")
                return
            root.mkdir(parents=True, exist_ok=True)
            (root / "src").mkdir(parents=True, exist_ok=True)
            (root / "tool.yaml").write_text(
                f"name: {name}\n"
                f"kind: {kind}\n"
                "version: 0.1.0\n"
                "description: TODO\n"
                "entrypoint: src/main.py\n"
                "capabilities:\n"
                "  network: user_confirm\n"
                "  file_read: auto_allow\n"
                "  file_write: deny\n"
                "schema:\n"
                "  input:\n"
                "    type: object\n"
                "    properties: {}\n"
                "  output:\n"
                "    type: object\n"
                "    properties: {}\n"
                "rate_limit:\n"
                "  rpm: 60\n")
            (root / "README.md").write_text(
                f"# {name}\n\n"
                "## Purpose\n\nDescribe what this tool does.\n\n"
                "## Input\n\nDocument request fields here.\n\n"
                "## Output\n\nDocument response fields here.\n")
            details = [f"tools/{name}/tool.yaml", f"tools/{name}/src/", f"tools/{name}/README.md"]
            if kind == "custom":
                (root / "src" / "main.py").write_text(
                    f"def run(payload):\n    return {{\"ok\": True, \"tool\": \"{name}\", \"payload\": payload}}\n")
                details.append(f"tools/{name}/src/main.py")
            else:
                (root / "src" / ".gitkeep").write_text("")
            self.ok(f"tool.scaffold   tools/{name}/", details)
        elif sub == "list":
            root = Path(self.state.project_path) / "tools"
            items = sorted(p.name for p in root.iterdir() if p.is_dir()) if root.exists() else []
            self.msg(f"{Color.cyan()}{Style.BOLD}Tools{Style.RESET}")
            self.msg("")
            for it in items:
                self.msg(f"  {Color.green()}•{Style.RESET} {it}")
            if not items:
                self.msg(f"  {Style.DIM}(none){Style.RESET}")
            self.msg("")
        elif sub in ("schema", "test", "edit", "validate", "remove"):
            if not name:
                self.error(f"Usage: /tool {sub} <name>")
                return
            if sub == "edit":
                self.cmd_edit(f"tools/{name}/tool.yaml")
            elif sub == "schema":
                self.info(f"tool.schema   {name}")
                self.msg("            input:{} output:{}")
                self.msg("")
            elif sub == "test":
                self.ok(f"tool.test   {name}", ["mock invocation passed"])
            elif sub == "remove":
                root = Path(self.state.project_path) / "tools" / name
                if not root.exists():
                    self.error(f"tool not found: {name}", "", [("/tool list", "list tools")])
                    return
                shutil.rmtree(root)
                self.ok(f"tool.removed   {name}", [f"removed tools/{name}/"])
            else:
                root = Path(self.state.project_path) / "tools" / name
                if not ((root / "tool.yaml").exists() or (root / f"{name}.tool.yaml").exists()):
                    self.error(f"tool not found: {name}", "", [("/tool list", "list tools")])
                    return
                self.ok(f"tool '{name}' is valid", ["schema ok"])
        else:
            self.error("Usage: /tool <new|list|edit|validate|schema|test|remove> [name] or /tool mcp ...")

    def cmd_prompt(self, args):
        if not self.need_project():
            return
        parts = args.split(maxsplit=1)
        sub = parts[0] if parts else ""
        name = parts[1].strip() if len(parts) > 1 else ""
        root = Path(self.state.project_path) / "prompts"
        root.mkdir(parents=True, exist_ok=True)
        if sub == "new":
            if not name:
                self.error("Usage: /prompt new <name>")
                return
            f = root / f"{name}.md"
            if f.exists():
                self.error(f"prompt already exists: {name}")
                return
            f.write_text(f"# {name}\n\n{{{{input}}}}\n")
            self.ok(f"prompt.scaffold   prompts/{name}.md", [f"/edit prompts/{name}.md"])
        elif sub == "list":
            items = sorted(p.stem for p in root.glob("*.md"))
            self.msg(f"{Color.cyan()}{Style.BOLD}Prompts{Style.RESET}")
            self.msg("")
            self.msg(f"  {'Layer':<8} {'Name':<24} {'Source'}")
            self.msg(f"  {'L1-L7':<8} {'system/user/skill/tool':<24} effective prompt stack")
            for it in items:
                self.msg(f"  {'L4':<8} {it:<24} prompts/{it}.md")
            if not items:
                self.msg(f"  {Style.DIM}(none){Style.RESET}")
            self.msg("")
        elif sub == "render-preview":
            if not name:
                self.error("Usage: /prompt render-preview <name>")
                return
            path = root / f"{name}.md"
            if not path.exists():
                self.error(f"prompt not found: {name}", "", [("/prompt list", "list prompts")])
                return
            self.info(f"prompt.render   prompts/{name}.md")
            self.msg("            mode        single-file preview")
            self.msg("            note        does not simulate full L1-L7 final prompt")
            self.msg("            full_stack  inspect Waterfall OP prompt_rendered during /run")
            self.msg("")
            self.msg("  Variables")
            self.msg(f"    user.input          \"对比 Cursor、Copilot、Claude Code\"")
            self.msg(f"    workspace.id        {self.state.current_workspace or 'ws_001'}")
            self.msg(f"    plan_control        {self.state.plan_control}")
            self.msg(f"    capability_tier     {self.state.capability_tier}")
            self.msg("")
            self.msg("  Redaction")
            self.msg("    redaction           enabled")
            self.msg("    secrets             0")
            self.msg("    connection_refs     0")
            self.msg("    private_paths       project-relative")
            self.msg("")
            self.msg("  Unbound variables")
            self.msg(f"    {Style.DIM}(none detected in prototype preview){Style.RESET}")
            self.msg("")
            self.msg("  Preview (first 8 lines)")
            try:
                lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()[:8]
            except Exception:
                lines = []
            if not lines:
                lines = [f"# {name}", "{{input}}"]
            for line in lines:
                self.msg(f"    │ {line}")
            self.msg("")
            self.ok("prompt.rendered   preview=50 lines", [
                "scope    single prompt file",
                "full     prompt_rendered OP shows L1-L7 during /run",
            ])
        elif sub == "edit":
            self.cmd_edit(f"prompts/{name}.md")
        elif sub == "remove":
            f = root / f"{name}.md"
            if f.exists():
                f.unlink()
                self.ok(f"prompt.removed   {name}")
            else:
                self.error(f"prompt not found: {name}")
        elif sub == "validate":
            self.ok(f"prompt '{name}' is valid", ["variables ok", "redaction ok"])
        else:
            self.error("Usage: /prompt <new|list|edit|validate|remove|render-preview> [name]")

    # ================================================================
    # MCP
    # ================================================================
    def cmd_mcp(self, args: str):
        if not self.need_project():
            return
        self.error("/mcp was merged into /tool mcp",
                   "MCP 属于 Tool 管理体系，顶层 /mcp 仅保留迁移提示",
                   [("/tool mcp add", "添加 MCP server"),
                    ("/tool mcp auth github", "绑定 GitHub MCP 鉴权"),
                    ("/tool mcp list", "查看 MCP 列表")])

    def _tool_mcp(self, args: str):
        if not self.need_project():
            return
        parts = args.split(maxsplit=1)
        if not parts:
            self.error("Usage: /tool mcp <add|auth|list|status|enable|disable|test|tools|schema|logs|remove> [name]")
            return
        sub = parts[0]
        name = parts[1] if len(parts) > 1 else ""
        if sub == "add":
            self._mcp_add(name)
        elif sub == "auth":
            self._mcp_auth(name)
        elif sub == "list":
            self._mcp_list()
        elif sub == "status":
            self._mcp_status(name)
        elif sub in ("enable", "disable"):
            m = self._find_mcp(name)
            if not m:
                self.error(f"MCP '{name}' not installed")
                return
            m["status"] = "enabled" if sub == "enable" else "disabled"
            self.state.save()
            self.ok(f"{sub.title()}d MCP: {name}")
        elif sub == "remove":
            m = self._find_mcp(name)
            if not m:
                self.error(f"MCP '{name}' not installed")
                return
            self.state.mcps = [x for x in self.state.mcps if x.get("name") != name]
            self.state.save()
            self.ok(f"mcp.removed   {name}")
        elif sub == "test":
            if not self._find_mcp(name):
                self.error(f"MCP '{name}' not installed")
                return
            self.ok("Test passed", ["Connection OK", "Authentication valid"])
        elif sub == "tools":
            self.msg(f"{Color.cyan()}{Style.BOLD}MCP Tools: {name}{Style.RESET}")
            self.msg("  • create_issue\n  • create_pr\n  • search_repos")
            self.msg("")
        elif sub == "schema":
            if not name:
                self.error("Usage: /tool mcp schema <name> <tool>")
                return
            self.msg(f"{Color.cyan()}{Style.BOLD}MCP Schema: {name}{Style.RESET}")
            self.msg("  input:  { repo: string, title: string, body: string }")
            self.msg("  output: { url: string, number: integer }")
            self.msg("")
        elif sub == "logs":
            self.msg(f"{Color.cyan()}{Style.BOLD}MCP Logs: {name}{Style.RESET}")
            self.msg("  [10:30:15] Connected\n  [10:31:20] Tool called: create_issue")
            self.msg("")
        else:
            self.error(f"Unknown subcommand: {sub}")

    def _find_mcp(self, name):
        return next((m for m in self.state.mcps if m["name"] == name), None)

    def _mcp_add(self, name):
        if not name:
            name = "github"
            self.info("mcp.discover   github")
            self.msg("            tools       18 discovered")
            self.msg("")
            self.msg("  选择要 export 的 tool：")
            self.msg("    [x] github.create_issue     ticket.create     → user_confirm")
            self.msg("    [x] github.get_repo         repo.read         → auto_allow")
            self.msg("    [ ] github.delete_repo      repo.delete       → deny")
            self.msg("")
        if name not in ("github", "slack", "notion", "jira"):
            self.error(f"MCP '{name}' not found in registry", "",
                       [("/tool mcp add github", "GitHub MCP")])
            return
        if name:
            self.info(f"mcp.add  {name}")
        self.msg("")
        if not self._find_mcp(name):
            self.state.mcps.append({"name": name, "version": "1.4.0",
                                    "authenticated": False, "status": "installed",
                                    "project": self.state.current_project,
                                    "transport": "stdio",
                                    "export": ["github.create_issue", "github.get_repo"],
                                    "controls": {
                                        "github.create_issue": "user_confirm",
                                        "github.get_repo": "auto_allow",
                                    }})
        self.state.save()
        self.ok(f"mcp.installed   {name}",
                ["exported  2 tools",
                 "export    github.create_issue, github.get_repo",
                 "control   create_issue=user_confirm · get_repo=auto_allow",
                 "未鉴权。下一步：/tool mcp auth " + name])

    def _mcp_auth(self, name):
        m = self._find_mcp(name)
        if not m:
            self.error(f"MCP '{name}' not installed", "", [(f"/tool mcp add {name}", "先安装")])
            return
        if not self.need_online():
            return
        self.info(f"auth.start   {name}")
        self.msg(f"            scopes    issues:read, issues:write")
        self.msg(f"            browser   opened")
        self.msg(f"            url       https://github.com/login/oauth/authorize?...")
        self.msg("")
        m["authenticated"] = True
        m["status"] = "ready"
        self.state.save()
        self.ok("auth.bound", [
            "connection  github.default",
            "stored      macOS Keychain"])

    def _mcp_list(self):
        ms = [m for m in self.state.mcps if m.get("project") == self.state.current_project]
        if not ms:
            self.msg(f"{Style.DIM}No MCP services installed.{Style.RESET}")
            self.msg(f"{Style.DIM}Suggested: /tool mcp add github{Style.RESET}")
            self.msg("")
            return
        self.msg(f"{Color.cyan()}{Style.BOLD}Installed MCPs{Style.RESET}")
        self.msg("")
        for m in ms:
            color = Color.green() if m.get("authenticated") else Color.yellow()
            txt = "✓ ready" if m.get("authenticated") else "⚠ auth required"
            self.msg(f"  {color}{txt}{Style.RESET}  {Style.BOLD}{m['name']}{Style.RESET}  {Style.DIM}v{m.get('version')}{Style.RESET}")
        self.msg("")

    def _mcp_status(self, name):
        m = self._find_mcp(name)
        if not m:
            self.error(f"MCP '{name}' not installed")
            return
        self.msg(f"{Color.cyan()}{Style.BOLD}MCP: {name}{Style.RESET}")
        for k in ("version", "status"):
            self.msg(f"  {Style.DIM}{k:<16}{Style.RESET} {m.get(k)}")
        self.msg(f"  {Style.DIM}{'authenticated':<16}{Style.RESET} {'yes' if m.get('authenticated') else 'no'}")
        self.msg("")

    # ================================================================
    # Session / Run 辅助
    # ================================================================
    def cmd_resume(self, args: str):
        """恢复 session（§18.2）。支持 --list（上下文预览）、--workspace 指定 workspace。"""
        parts = args.split()
        if not parts or args.strip() == "--list":
            self._resume_list()
            return

        # 解析参数
        sid = parts[0]
        workspace = None
        if "--workspace" in parts:
            idx = parts.index("--workspace")
            if idx + 1 < len(parts):
                workspace = parts[idx + 1]

        if sid not in self.state.sessions:
            self.error(f"Session '{sid}' not found", "", [("/resume --list", "list sessions")])
            return

        info = self.state.sessions[sid]
        self.state.current_session = sid
        self.state.current_workspace = workspace or info.get("workspace")
        self.state.current_project = info.get("project")
        p = self.state.get_project(self.state.current_project)
        if p:
            self.state.project_path = p["path"]
        self.state.save()

        details = [f"project: {self.state.current_project}",
                   f"workspace: {self.state.current_workspace}",
                   f"ctx: {info.get('context_pct',0)}%"]
        if info.get("last_prompt"):
            details.append(f'last: "{info.get("last_prompt")}"')
        self.ok(f"Resumed session {sid}", details)

    def _resume_list(self):
        """列出可恢复 session，含上下文预览（§18.2）。"""
        self.info("resume.list")
        self.msg("")
        if not self.state.sessions:
            self.msg(f"{Style.DIM}No sessions to resume.{Style.RESET}\n")
            return
        self.msg(f"{Color.cyan()}{Style.BOLD}Available Sessions{Style.RESET}")
        self.msg("")
        for sid, info in self.state.sessions.items():
            # 基本信息
            status_color = {
                "succeeded": Color.green(),
                "failed": Color.red(),
                "waiting": Color.yellow(),
                "waiting_approval": Color.yellow(),
                "waiting_user": Color.yellow(),
            }.get(info.get("status"), Color.gray())
            status = f"{status_color}{info.get('status','unknown')}{Style.RESET}"

            # 上下文预览（最后 prompt + ctx + 时间）
            prompt = info.get("last_prompt", "(no prompt)")
            ctx = info.get("context_pct", 0)
            cost = info.get("cost", 0.0)

            # 错误位置（如果有）
            err_hint = ""
            if info.get("status") == "failed":
                err_hint = f"  {Color.red()}✗ last run failed{Style.RESET}"

            self.msg(f"  {Style.BOLD}{sid}{Style.RESET}  {status}  "
                     f"ctx {ctx}%  ${cost:.2f}")
            self.msg(f"    {Style.DIM}\"{prompt[:40]}\"  "
                     f"ws:{info.get('workspace','?')}{Style.RESET}{err_hint}")
        self.msg("")
        self.msg(f"{Style.DIM}Usage:{Style.RESET}")
        self.msg(f"  {Color.green()}/resume <id>{Style.RESET}                恢复 session + 其原 workspace")
        self.msg(f"  {Color.green()}/resume <id> --workspace <ws>{Style.RESET}  恢复但用指定 workspace")
        self.msg("")

    def cmd_diff(self, args: str):
        if not self.need_project():
            return
        since = "last submit"
        for tok in args.split():
            if tok.startswith("--since="):
                since = tok.split("=", 1)[1]
        if self.state.ide_name:
            self.info(f"diff.open_ide    since={since}")
            self.msg(f"            target  {self.state.ide_name}")
            self.msg(f"            files   agent.yaml, skills/research_planner, tools/web_search")
            self.msg("")
            return
        self.info(f"diff.summary    vs {since}")
        self.msg("")
        for f, d in [("agent.yaml", "+18 / -1"), ("skills/research_planner/*", "+89 / -0"),
                     ("tools/web_search/tool.yaml", "+31 / -0")]:
            self.msg(f"  {f:<32} {Style.DIM}{d}{Style.RESET}")
        self.msg("")
        self.msg(f"  {Style.DIM}Total: 3 files{Style.RESET}\n")

    def cmd_ide(self, args: str):
        parts = args.split()
        if not args or args == "status":
            self.msg(f"{Color.cyan()}{Style.BOLD}IDE Connection{Style.RESET}")
            if self.state.ide_name:
                self.msg(f"  Status:  {Color.green()}Connected{Style.RESET}  ({self.state.ide_name})")
            else:
                self.msg(f"  Status:  {Style.DIM}Not connected{Style.RESET}")
                self.msg(f"{Style.DIM}Suggested: /ide vscode{Style.RESET}")
            self.msg("")
            return
        ide = parts[0].lower()
        if ide not in ("vscode", "cursor", "idea", "pycharm"):
            self.error(f"Unknown IDE: {ide}", "", [("/ide vscode", "VS Code")])
            return
        self.state.ide_name = ide
        self.state.ide_port = 53128
        self.state.save()
        self.ok(f"Connected to {ide}", ["port: 53128"])

    def cmd_status(self, args: str):
        """Display current DevKit state — clean compact format."""
        from ..style import ctx_color
        self.msg("")
        # Account
        if self.state.logged_in:
            self.msg(f"  {Color.green()}●{Style.RESET}  {self.state.account}  {Style.DIM}(logged in){Style.RESET}")
        else:
            self.msg(f"  {Color.gray()}○{Style.RESET}  {Style.DIM}(not logged in){Style.RESET}")
        # Network
        net = f"{Color.green()}Online{Style.RESET}" if self.state.online else f"{Color.red()}Offline{Style.RESET}"
        self.msg(f"  {net}")

        self.msg("")

        # Project
        if self.state.current_project:
            self.msg(f"  {Style.BOLD}Project{Style.RESET}  {Color.cyan()}{self.state.current_project}{Style.RESET}  "
                     f"{Style.DIM}{self.state.project_path}{Style.RESET}")
            sess = self.state.sessions.get(self.state.current_session, {})
            ctx = self.state.session_ctx
            ctx_c = ctx_color(ctx)
            self.msg(f"  {Style.BOLD}Session{Style.RESET}  {self.state.current_session}  "
                     f"{ctx_c}ctx {ctx}%{Style.RESET}  {Style.DIM}${self.state.session_cost:.2f}{Style.RESET}")
            self.msg(f"  {Style.BOLD}Workspace{Style.RESET} {self.state.current_workspace} "
                     f"{Style.DIM}({self.state.workspace_mode}){Style.RESET}")
            self.msg(f"  {Style.BOLD}Plan{Style.RESET}      plan:{self.state.plan_control}  "
                     f"{Style.DIM}run_state:{self.state.run_state}{Style.RESET}")
        else:
            self.msg(f"  {Style.DIM}No project open  —  /new to create or /open to open{Style.RESET}")

        # IDE
        if getattr(self.state, "ide_name", None):
            self.msg(f"  {Style.BOLD}IDE{Style.RESET}       {Color.cyan()}{self.state.ide_name} ✓{Style.RESET}")
        else:
            self.msg(f"  {Style.BOLD}IDE{Style.RESET}       {Style.DIM}not connected{Style.RESET}  "
                     f"{Style.DIM}/ide vscode to connect{Style.RESET}")
        self.msg("")

    def cmd_context(self, args: str):
        if not self.state.current_session:
            self.error("No active session")
            return
        from ..style import ctx_color
        ctx = self.state.session_ctx
        cost = self.state.session_cost
        self.msg("")
        self.msg(f"  {Style.BOLD}Context{Style.RESET}  {ctx_color(ctx)}{ctx}%{Style.RESET}  "
                 f"{Style.DIM}${cost:.2f} this session{Style.RESET}")
        # Visual bar
        filled = int(ctx * 40 / 100)
        bar = f"{ctx_color(ctx)}{'█' * filled}{Style.RESET}{Color.gray()}{'░' * (40 - filled)}{Style.RESET}"
        self.msg(f"  [{bar}]")
        if ctx > 75:
            self.msg(f"  {Color.yellow()}⚠  Context approaching limit. Consider /compact.{Style.RESET}")
        self.msg("")

    def cmd_artifacts(self, args: str):
        if not self.state.current_workspace:
            self.error("No active workspace")
            return
        self.msg(f"{Color.cyan()}{Style.BOLD}Workspace Artifacts ({self.state.current_workspace}){Style.RESET}")
        self.msg("")
        self.msg(f"  comparison-table.md   2.1 KB")
        self.msg("")

    def cmd_compact(self, args: str):
        if not self.state.current_session:
            self.error("No active session")
            return
        sess = self.state.sessions.get(self.state.current_session, {})
        old = sess.get("context_pct", 0)
        sess["context_pct"] = max(10, old - 20)
        self.state.save()
        self.ok("Context compressed", [f"{old}% → {sess['context_pct']}%"])

    def cmd_clear(self, args: str):
        self.stream.clear()
        self.msg(f"{Style.DIM}(stream cleared){Style.RESET}")
        self.msg("")

    def cmd_search(self, args: str):
        """跨项目搜索（§18.3）- 结果按 Agents/Sessions/Artifacts 分类。"""
        if not args:
            self.error("Usage: /search <query>",
                       "支持 agent: session: trace: artifact: tag: 前缀",
                       [("/search market", "搜索所有包含 market 的资源"),
                        ("/search agent:market", "只搜 agent")])
            return
        self.info(f'search.query  "{args}"')
        self.msg("")

        # 解析前缀
        scope = None
        query = args
        for prefix in ("agent:", "session:", "trace:", "artifact:", "tag:"):
            if args.startswith(prefix):
                scope = prefix[:-1]; query = args[len(prefix):]

        # Agents 分类
        if scope in (None, "agent"):
            agents = [p for p in self.state.projects if query.lower() in p["name"].lower()]
            if agents:
                self.msg(f"  {Color.cyan()}{Style.BOLD}Agents ({len(agents)}){Style.RESET}")
                for p in agents:
                    state = p.get("state", "local")
                    self.msg(f"    {Color.green()}●{Style.RESET} {p['name']:<30} {Style.DIM}{state}   {p.get('last_opened','')}{Style.RESET}")
                self.msg("")

        # Sessions 分类
        if scope in (None, "session"):
            sessions = [(sid, info) for sid, info in self.state.sessions.items()
                        if query.lower() in sid.lower() or
                           query.lower() in info.get("last_prompt", "").lower()]
            if sessions:
                self.msg(f"  {Color.cyan()}{Style.BOLD}Sessions ({len(sessions)}){Style.RESET}")
                for sid, info in sessions:
                    ctx = info.get("context_pct", 0)
                    self.msg(f"    {Color.green()}●{Style.RESET} {sid:<12} {Style.DIM}{info.get('project','')}  ctx {ctx}%{Style.RESET}")
                self.msg("")

        # Artifacts 分类 (mock)
        if scope in (None, "artifact"):
            if query.lower() in "comparison-table.md report":
                self.msg(f"  {Color.cyan()}{Style.BOLD}Artifacts{Style.RESET}")
                self.msg(f"    {Color.green()}●{Style.RESET} output/comparison-table.md  {Style.DIM}ws_001  2.1 KB{Style.RESET}")
                self.msg("")

        # 如果什么都没找到
        total = len([p for p in self.state.projects if query.lower() in p["name"].lower()])
        if total == 0 and not sessions if scope in (None, "session") else True:
            self.msg(f"  {Style.DIM}No results found for \"{args}\"{Style.RESET}")
        self.msg(f"  {Style.DIM}↑↓/jk move   Enter open   Tab expand detail   Esc close{Style.RESET}")
        self.msg("")

    def cmd_error(self, args: str):
        self.jump_error(+1)

    def jump_error(self, direction: int = +1):
        """Jump to an error OP and expand it; shared by /error, E, :next-error."""
        errs = self.stream.error_ops()
        if not errs:
            self.msg(f"{Style.DIM}No errors found.{Style.RESET}\n")
            return
        cur = self.app.cursor_msg_idx
        if direction > 0:
            nxt = next((i for i in errs if i > cur), errs[0])
        else:
            nxt = next((i for i in reversed(errs) if i < cur), errs[-1])
        self.app.cursor_msg_idx = nxt
        op = self.stream.messages[nxt].op
        if op and op.sections:
            op.expanded = True
        self.info(f"error.focus  {op.label if op else ''}  index={nxt}")
        if op and op.trace_ref:
            self.msg(f"            trace  {op.trace_ref}")
        self.msg("")

    def cmd_offline(self, args: str):
        self.state.online = False
        self.state.save()
        self.warn("offline mode")
        self.msg("            可继续：/edit /test /run（不调用云端 MCP）/diff /doctor")
        self.msg("            暂停：  /submit /review /tool mcp auth")
        self.msg("")

    def cmd_retry(self, args: str):
        self.state.online = True
        self.state.save()
        self.ok("network restored, back online")

    def cmd_page(self, args: str):
        """分页查看长输出（P3）。/page up | down | top | bottom"""
        if args.strip() == "page":
            self.cmd_agent(args)
            return
        direction = args.strip() or "down"
        # 原型简化：提示用 NORMAL 模式 + jk 导航
        self.msg(f"{Style.DIM}Tip: 使用 /normal 进入 NORMAL 模式，jk 上下移动，gg/G 顶底{Style.RESET}")
        self.msg("")

    def cmd_agent(self, args: str):
        sub = args.strip()
        if sub != "page":
            self.error("Usage: /agent page")
            return
        if not self.need_project():
            return
        slug = self.state.current_project or "agent"
        url = f"https://agent-store.local/agents/{slug}"
        self.info("agent.page")
        self.msg(f"            {url}")
        self.msg(f"            {Style.DIM}browser open is mocked in prototype{Style.RESET}")
        self.msg("")

    def cmd_alias(self, args: str):
        """命令别名（P3）。/alias <name> <command>"""
        if not args.strip():
            self._alias_list()
            return
        parts = args.split(maxsplit=1)
        if len(parts) < 2:
            self.error("Usage: /alias <name> <command>")
            return
        name, cmd = parts
        if not hasattr(self.state, 'aliases'):
            self.state.aliases = {}
        self.state.aliases[name] = cmd
        self.state.save()
        self.ok(f"Alias created: {name} → {cmd}")

    def _alias_list(self):
        """列出所有别名。"""
        aliases = getattr(self.state, 'aliases', {})
        if not aliases:
            self.msg(f"{Style.DIM}No aliases defined.{Style.RESET}")
            self.msg("")
            return
        self.msg(f"{Color.cyan()}{Style.BOLD}Aliases{Style.RESET}")
        self.msg("")
        for name, cmd in aliases.items():
            self.msg(f"  {Color.green()}{name:<12}{Style.RESET} → {cmd}")
        self.msg("")

    def cmd_theme(self, args: str):
        """切换主题（P3）。/theme light | dark | auto"""
        theme = args.strip() or "auto"
        if theme not in ("light", "dark", "auto"):
            self.error("Usage: /theme light | dark | auto")
            return
        # 原型简化：仅记录，不实际切换颜色
        self.state.theme = theme
        self.state.save()
        self.ok(f"Theme set to: {theme}", ["Color scheme unchanged (prototype)"])

    def cmd_config(self, args: str):
        """配置管理（P3）。/config list / get <key> / set <key> <value>"""
        parts = args.split(maxsplit=2)
        if not parts or parts[0] == "list":
            self._config_list()
        elif parts[0] == "get" and len(parts) > 1:
            self._config_get(parts[1])
        elif parts[0] == "set" and len(parts) > 2:
            self._config_set(parts[1], parts[2])
        else:
            self.error("Usage: /config list | get <key> | set <key> <value>")

    def _config_list(self):
        """列出所有配置。"""
        self.msg(f"{Color.cyan()}{Style.BOLD}Configuration{Style.RESET}")
        self.msg("")
        config = {
            "bell_on": self.state.bell_on,
            "run.default_plan_control": self.state.plan_control,
            "run.default_capability_tier": self.state.capability_tier,
            "workspace.default_mode": self.state.workspace_default_mode,
            "edit_mode": self.state.edit_mode,
        }
        for k, v in config.items():
            self.msg(f"  {k:<20} {v}")
        self.msg("")

    def _config_get(self, key: str):
        """获取配置项。"""
        if key in ("run.default_plan_control", "plan_control"):
            self.msg(f"{key} = {self.state.plan_control}")
            self.msg("")
        elif key == "run.default_capability_tier":
            self.msg(f"{key} = {self.state.capability_tier}")
            self.msg("")
        elif key == "workspace.default_mode":
            self.msg(f"{key} = {self.state.workspace_default_mode}")
            self.msg("")
        elif hasattr(self.state, key):
            self.msg(f"{key} = {getattr(self.state, key)}")
            self.msg("")
        else:
            self.error(f"Unknown config key: {key}")

    def _config_set(self, key: str, value: str):
        """设置配置项。"""
        if key == "bell_on":
            self.state.bell_on = value.lower() in ("true", "1", "on")
            self.state.save()
            self.ok(f"bell_on = {self.state.bell_on}")
        elif key in ("run.default_plan_control", "plan_control"):
            if value in ("none", "locked", "editable"):
                self.state.plan_control = value
                self.state.save()
                self.ok(f"run.default_plan_control = {value}")
            else:
                self.error("run.default_plan_control must be none/locked/editable")
        elif key == "run.default_capability_tier":
            if value in ("basic", "advanced", "auto"):
                self.state.capability_tier = value
                self.state.save()
                self.ok(f"run.default_capability_tier = {value}")
            else:
                self.error("run.default_capability_tier must be basic/advanced/auto")
        elif key == "workspace.default_mode":
            if value in ("versioned", "direct", "readonly"):
                self.state.workspace_default_mode = value
                self.state.save()
                self.ok(f"workspace.default_mode = {value}")
            else:
                self.error("workspace.default_mode must be versioned/direct/readonly")
        else:
            self.error(f"Config key '{key}' is read-only or unknown")

    def cmd_export(self, args: str):
        """导出 trace/session/workspace 为 JSON（P3）。"""
        parts = args.split()
        if not parts:
            self.error("Usage: /export <trace|session|workspace> [id] <path>")
            return

        target = parts[0]
        if target == "trace":
            path = parts[1] if len(parts) > 1 else ".trismind/runs/export.json"
            self._export_trace(path)
        elif target == "session":
            if len(parts) < 3:
                self.error("Usage: /export session <id> <path>")
                return
            sid, path = parts[1], parts[2]
            self._export_session(sid, path)
        else:
            self.error(f"Unknown target: {target}")

    def _export_trace(self, path: str):
        """导出当前 trace（OP 序列）。"""
        import json
        ops_data = []
        for m in self.app.stream.messages:
            if m.op:
                ops_data.append({
                    "op_type": m.op.op_type,
                    "symbol": m.op.symbol,
                    "label": m.op.label,
                    "timestamp": m.op.timestamp,
                    "duration": m.op.duration,
                    "summary": m.op.summary,
                })
        full_path = os.path.join(self.state.project_path or ".", path)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        with open(full_path, "w") as f:
            json.dump({"ops": ops_data}, f, indent=2)
        self.ok(f"Exported trace: {path}", [f"{len(ops_data)} ops"])

    def _export_session(self, sid: str, path: str):
        """导出 session 元数据。"""
        import json
        if sid not in self.state.sessions:
            self.error(f"Session '{sid}' not found")
            return
        with open(path, "w") as f:
            json.dump(self.state.sessions[sid], f, indent=2)
        self.ok(f"Exported session: {sid} → {path}")

    def cmd_copy(self, args: str):
        """复制最后一条助手/结果消息（mock）。"""
        last = None
        for m in reversed(self.stream.messages):
            if m.op and m.op.op_type == "run_end":
                last = f"{m.op.label}: {m.op.summary}"
                break
            if m.text and m.text.strip():
                last = m.text
                break
        if not last:
            self.error("Nothing to copy")
            return
        self.ok("Copied last message", [
            last[:80],
            "clipboard write is mocked in prototype",
        ])

    def cmd_delete(self, args: str):
        """删除 session/workspace/project（P3）。"""
        parts = args.split()
        if not parts:
            if not self.state.current_project:
                self._delete_project_list()
                return
            self._begin_project_delete(self.state.current_project)
            return

        target = parts[0]
        if target == "cancel":
            self.state.pending_delete = None
            self.state.save()
            self.ok("delete.cancelled")
            return
        if target == "confirm":
            confirm_name = parts[1] if len(parts) > 1 else ""
            self._confirm_delete(confirm_name)
            return
        if len(parts) < 2:
            self.error(f"Usage: /delete {target} <id|name>")
            return
        name = parts[1]

        if target == "session":
            if name not in self.state.sessions:
                self.error(f"Session '{name}' not found", "", [("/resume --list", "list sessions")])
                return
            del self.state.sessions[name]
            self.state.save()
            self.ok(f"Deleted session: {name}")
        elif target == "workspace":
            self.error("/delete workspace was moved to /workspace delete",
                       "Workspace 生命周期现在由 /workspace 命令族管理",
                       [(f"/workspace delete {name}", "delete workspace record")])
        elif target == "project":
            action = parts[2] if len(parts) > 2 else "remove-recent"
            if action not in ("remove-recent", "delete-local", "delete-cloud"):
                self.error("Usage: /delete project <name> <remove-recent|delete-local|delete-cloud>")
                return
            self._begin_project_delete(name, action)
        else:
            self.error(f"Unknown target: {target}", "",
                       [("/delete session <id>", ""), ("/delete project <name>", "")])

    def _delete_project_list(self):
        projects = list(self.state.projects)
        if not any(p.get("name") == self.PRESET_DEMO_PROJECT for p in projects):
            demo_path = self._preset_demo_project_path()
            if demo_path.exists():
                projects.insert(0, self._preset_demo_project())
        self.msg(f"{Color.cyan()}{Style.BOLD}Projects available for delete{Style.RESET}")
        self.msg("")
        if not projects:
            self.msg(f"  {Style.DIM}(none){Style.RESET}")
        for p in projects:
            marker = "●" if p.get("state", "local") == "local" else "☁"
            self.msg(f"  {Color.yellow()}{marker}{Style.RESET} {p['name']}  {Style.DIM}{p.get('path','')}{Style.RESET}")
        self.msg("")
        self.msg(f"{Style.DIM}Use /delete project <name> to choose, then /delete confirm <name>.{Style.RESET}")
        self.msg("")

    def _begin_project_delete(self, name: str, action: str = "remove-recent"):
        proj = self.state.get_project(name)
        if not proj and name == self.PRESET_DEMO_PROJECT and self._preset_demo_project_path().exists():
            proj = self._preset_demo_project()
        if not proj:
            self.error(f"Project '{name}' not found", "", [("/delete", "list projects")])
            return
        self.state.pending_delete = {
            "kind": "project",
            "name": name,
            "path": proj.get("path", ""),
            "action": action,
        }
        self.state.save()
        self.msg(f"{Color.yellow()}{Style.BOLD}delete.confirm{Style.RESET}  project={name}")
        self.msg("")
        self.msg(f"  action   {action}")
        self.msg(f"  path     {proj.get('path', '')}")
        self.msg("  effect   remove project from DevKit recent/current context")
        if action == "delete-local":
            self.msg(f"  {Color.yellow()}note{Style.RESET}    local file deletion is mocked in this prototype")
        else:
            self.msg("  files    not deleted")
        self.msg("")
        self.msg(f"  {Color.green()}/delete confirm {name}{Style.RESET}  {Style.DIM}confirm deletion{Style.RESET}")
        self.msg(f"  {Color.red()}/delete cancel{Style.RESET}       {Style.DIM}keep project{Style.RESET}")
        self.msg("")

    def _confirm_delete(self, confirm_name: str):
        pending = self.state.pending_delete or {}
        if pending.get("kind") != "project":
            self.error("No delete confirmation pending", "", [("/delete", "start delete flow")])
            return
        name = pending.get("name", "")
        if confirm_name != name:
            self.error("Delete confirmation mismatch",
                       f'expected exact project name "{name}"',
                       [(f"/delete confirm {name}", "confirm deletion"),
                        ("/delete cancel", "cancel")])
            return
        proj = self.state.get_project(name) or {"path": pending.get("path", "")}
        self.state.projects = [p for p in self.state.projects if p["name"] != name]
        if self.state.current_project == name:
            self.state.current_project = None
            self.state.project_path = None
            self.state.current_session = None
            self.state.current_workspace = None
            self.state.run_state = "idle"
        self.state.pending_delete = None
        self.state.save()
        action = pending.get("action", "remove-recent")
        details = [f"path: {proj.get('path', '')}"]
        if action == "remove-recent":
            details.append("files not deleted")
        elif action == "delete-local":
            details.append("local file deletion mocked")
        else:
            details.append("cloud deletion mocked")
        self.ok(f"Deleted project: {name}", details)

    def cmd_help(self, args: str):
        if args.strip().startswith("schema"):
            kind = args.split(maxsplit=1)[1] if len(args.split(maxsplit=1)) > 1 else ""
            if kind not in ("skill", "tool", "agent"):
                self.error("Usage: /help schema <skill|tool|agent>")
                return
            self.info(f"help.schema   {kind}")
            if kind == "skill":
                self.msg("            skills/<name>/<name>.skill.yaml + <name>.md")
            elif kind == "tool":
                self.msg("            tools/<name>/tool.yaml + src/ + README.md")
            else:
                self.msg("            agent.yaml references prompts/skills/tools only")
            self.msg("")
            return
        from ..ui.completion import ALL_COMMANDS
        self.msg(f"{Color.cyan()}{Style.BOLD}DevKit 命令清单{Style.RESET}")
        self.msg("")
        groups = [
            ("账号", ["/login", "/register", "/logout", "/usage", "/quota", "/cost"]),
            ("项目", ["/new", "/open", "/doctor", "/init", "/edit", "/build", "/env", "/workspace"]),
            ("运行", ["/run", "/approve", "/reject", "/test"]),
            ("资源", ["/skill", "/tool", "/tool mcp", "/prompt"]),
            ("发布", ["/diff", "/submit", "/review"]),
            ("Session", ["/resume", "/context", "/artifacts", "/compact", "/clear", "/error"]),
            ("其他", ["/ide", "/search", "/status", "/offline", "/retry", "/normal", "/help", "/exit"]),
        ]
        desc_map = dict(ALL_COMMANDS)
        for title, cmds in groups:
            self.msg(f"  {Color.magenta()}{Style.BOLD}{title}{Style.RESET}")
            for c in cmds:
                self.msg(f"    {Color.green()}{c:<14}{Style.RESET} {Style.DIM}{desc_map.get(c,'')}{Style.RESET}")
            self.msg("")
        self.msg(f"  {Style.DIM}前缀：/cmd  @file  !bash  #memo   ·   Esc=NORMAL 模式{Style.RESET}")
        self.msg("")

    def cmd_normal(self, args: str):
        """手动切换到 NORMAL 模式（ESC 键的备用方案）。"""
        if self.state.edit_mode == "NORMAL":
            self.msg(f"{Style.DIM}Already in NORMAL mode. Press i to return to INSERT.{Style.RESET}")
            self.msg("")
            return
        self.app._switch_mode("NORMAL")
        nav = self.app.stream.navigable_ops()
        self.app.cursor_msg_idx = nav[-1] if nav else -1
        self.ok("Switched to NORMAL mode",
                ["jk/↑↓ 移动 · Enter/o 展开 · c 折叠 · : ex命令 · i 回 INSERT"])

    def cmd_exit(self, args: str):
        """退出当前层级（§24.2）。"""
        run_state = self.state.run_state
        # 运行/session 层：退出当前 session，保留项目
        if run_state in ("waiting_prompt", "running", "executing", "waiting", "waiting_approval",
                         "waiting_user", "plan_review", "plan_paused", "interrupt_choice"):
            self.exit_current_session()
            return
        # 项目层：保存并关闭项目，回到全局层
        if self.state.current_project:
            self.cmd_close("")
            return
        # 全局层：退出整个程序
        raise SystemExit(0)

    def exit_current_session(self):
        sess = self.state.current_session
        self.app.pending_wait_block = None
        self.app.pending_plan = None
        self.state.plan_phase = ""
        self.state.run_state = "idle"
        self.state.current_session = None
        self.state.current_workspace = None
        self.state.save()
        self.ok("session.closed", [
            f"session  {sess or '(none)'}",
            f"project  {self.state.current_project or '(none)'} kept open",
            "use /run to start or resume a session",
        ])

    def cmd_close(self, args: str):
        """关闭当前项目，回到全局层（§24.2）。"""
        if not self.state.current_project:
            self.error("No project open")
            return
        proj_name = self.state.current_project
        # 清除当前项目上下文
        self.state.current_project = None
        self.state.project_path = None
        # 不清 session，保留恢复能力
        self.state.run_state = "idle"
        self.state.save()
        self.ok(f"Closed project: {proj_name}", ["Session saved. Use /resume to continue."])

    def cmd_quit(self, args: str):
        self.cmd_exit(args)

    def cmd_version(self, args: str):
        from .. import VERSION
        self.msg(f"DevKit v{VERSION}")
        self.msg("")

    def cmd_fork(self, args: str):
        if not self.need_project():
            return
        old = self.state.current_session
        new_id = self.state.new_session()
        self.state.sessions[new_id]["forked_from"] = old
        self.state.save()
        self.ok(f"Forked session", [
            f"From: {old}",
            f"New:  {new_id}",
            f"Workspace: {self.state.current_workspace}",
        ])

    def cmd_rewind(self, args: str):
        if not self.need_project():
            return
        # --files 参数：只列出受影响文件
        files_only = "--files" in args
        self.info("rewind.list")
        self.msg("")
        # 列出 stream 里的变更历史（从最近的 file_write / workspace 相关 OP）
        write_ops = [m.op for m in self.app.stream.messages
                     if m.op and m.op.op_type in ("file_write", "workspace_snapshot")]
        if not write_ops:
            self.msg(f"{Style.DIM}No file changes to rewind.{Style.RESET}")
            self.msg("")
            self.msg(f"{Style.DIM}Suggested:{Style.RESET}")
            self.msg(f"  {Color.green()}/diff{Style.RESET}    查看当前变更")
            self.msg("")
            return
        self.msg(f"{Color.cyan()}{Style.BOLD}Rewind History{Style.RESET}")
        self.msg("")
        for i, op in enumerate(reversed(write_ops[-5:]), 1):
            self.msg(f"  {i}. [{op.timestamp}] {op.label}  {op.summary}")
        self.msg("")
        self.msg(f"  {Style.YELLOW}⚠ 回滚仅作用于工作区文件，不影响已提交版本{Style.RESET}")
        self.msg("")
        self.msg(f"{Style.DIM}Suggested:{Style.RESET}")
        self.msg(f"  {Color.green()}/rewind --files{Style.RESET}    列出受影响文件")
        self.msg(f"  {Color.green()}/diff{Style.RESET}              查看当前变更")
        self.msg("")

    # ================================================================
    # NORMAL 模式 ex 命令（: 前缀，§20.5）
    # ================================================================
    def cmd_skip(self, args: str):
        """跳过当前等待块（§13.4）。"""
        if not self.app.pending_wait_block:
            self.error("No interaction to skip")
            return
        op = self.app.pending_wait_block["op"]
        op.symbol = "⚠"
        op.summary = "skipped"
        op.inline_hint = []
        self.stream.add_op(op_builders.build_approval_resolved(
            ts="09:42:06.200", choice="skip", scope="none"))
        self.app.pending_wait_block = None
        self.state.run_state = "waiting_prompt"
        self.state.save()
        self.warn("approval.required skipped")
        self.msg("")

    def cmd_ex(self, raw: str):
        """处理一条 ex 命令（不含开头的 :）。"""
        raw = raw.strip()
        if not raw:
            return
        parts = raw.split()
        name = parts[0]
        args = parts[1:]
        if name in ("w", "write"):
            self._ex_write(args)
        elif name == "diff":
            self.cmd_diff("")
        elif name in ("q", "quit"):
            # 回到 INSERT（§20.5 :q = 退出当前 NORMAL）
            self.state.edit_mode = "INSERT"
            self.state.save()
        elif name in ("open-trace", "opentrace"):
            self._ex_open_trace()
        elif name in ("next-error", "nexterror"):
            self.jump_error(+1)
        else:
            self.error(f"Unknown ex command: :{name}", "",
                       [(":w <path>", "导出 trace"), (":diff", "文件 diff"),
                        (":q", "回到 INSERT"), (":open-trace", "打开 trace"),
                        (":next-error", "下一个错误")])

    def _ex_write(self, args):
        """:write <path> 导出当前 trace。"""
        path = args[0] if args else "trace.json"
        op = self._cursor_op()
        run_dir = Path(self.state.project_path or ".") / ".trismind" / "runs"
        run_dir.mkdir(parents=True, exist_ok=True)
        out = run_dir / path if not os.path.isabs(path) else Path(path)
        # 收集所有 OP 为简单 trace
        import json
        ops = [{"type": m.op.op_type, "label": m.op.label,
                "symbol": m.op.symbol, "summary": m.op.summary,
                "timestamp": m.op.timestamp, "duration": m.op.duration}
               for m in self.stream.messages if m.op]
        try:
            out.write_text(json.dumps({"ops": ops}, ensure_ascii=False, indent=2))
            self.ok(f"trace exported   {out}", [f"{len(ops)} ops"])
        except Exception as e:
            self.error(f"Failed to write trace: {e}")

    def _cursor_op(self):
        idx = self.app.cursor_msg_idx
        if 0 <= idx < len(self.stream.messages):
            return self.stream.messages[idx].op
        return None

    def _nearest_trace_op(self):
        """Find the selected OP, or the nearest OP with a trace_ref around cursor."""
        op = self._cursor_op()
        if op and op.trace_ref:
            return op
        msgs = self.stream.messages
        cur = self.app.cursor_msg_idx
        if cur < 0:
            cur = len(msgs) - 1
        candidates = []
        for i, m in enumerate(msgs):
            if m.op and m.op.trace_ref:
                candidates.append((abs(i - cur), i, m.op))
        if not candidates:
            return op
        _, idx, found = min(candidates, key=lambda x: (x[0], -x[1]))
        self.app.cursor_msg_idx = idx
        return found

    def _ex_open_trace(self):
        """:open-trace / T 键：打开当前 OP 的 trace（§13.7 降级链）。"""
        op = self._nearest_trace_op()
        if not op:
            self.msg(f"{Style.DIM}No OP selected. Use NORMAL mode to navigate.{Style.RESET}")
            self.msg("")
            return
        if not op.trace_ref:
            self.msg(f"{Style.DIM}No trace reference for this OP ({op.label}).{Style.RESET}")
            self.msg(f"  {Style.DIM}Trace: .trismind/runs/ (check /diff for file changes){Style.RESET}")
            self.msg("")
            return
        self.info(f"trace.open  {op.trace_ref}")
        if self.state.ide_name:
            self.msg(f"            target  IDE: {self.state.ide_name}")
        else:
            self.msg(f"            target  $EDITOR ({os.environ.get('EDITOR','vim')})")
        self.msg("")
