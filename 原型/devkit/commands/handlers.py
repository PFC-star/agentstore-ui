"""命令处理器（§7-§20 命令清单）。

所有 cmd_* 方法接收 args:str，向 stream 输出。
错误统一三段式（§21）：✗ 简述 / 根因 / Suggested。
"""

import os
import sys
import time
import subprocess
from pathlib import Path
from typing import List, Tuple, Optional

from ..style import Style, Color
from ..models import ExecutionPlan, PlanStep
from .. import op_builders


class Handler:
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
        (proj / "agent.yaml").write_text(self._agent_stub(name))
        self.msg(f"            {Color.green()}✓{Style.RESET} {Style.DIM}agent.yaml (stub){Style.RESET}")
        (proj / ".trismind" / "config.toml").write_text(
            f'[project]\nname = "{name}"\n\n[run]\nplan_control = "locked"\n')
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
            f"workspace     {self.state.current_workspace} (mode=append, fresh)",
            "DevKit 已切换到该项目。无需手动 cd。"])
        self.msg(f"{Style.DIM}Suggested:{Style.RESET}")
        self.msg(f"  {Color.green()}/edit agent.yaml{Style.RESET}       编辑 Agent 入口")
        self.msg(f"  {Color.green()}/help{Style.RESET}                  查看所有命令")
        self.msg("")
        if self.app.start_file_watcher:
            self.app.start_file_watcher()

    def _agent_stub(self, name: str) -> str:
        return (f"name: {name}\nversion: 0.1.0\n"
                f"description: Agent created with DevKit\n\n"
                f"inputs: {{}}\noutputs: {{}}\n\n"
                f"skills: []\ntools: []\nprompts: {{}}\n")

    def cmd_open(self, args: str):
        """打开项目或文件（§24.3）。

        无参数：显示项目选择器
        有参数且是项目名：打开该项目
        有参数且是文件路径：在 IDE/$EDITOR 预览文件
        """
        if not args:
            # 无参：打开项目选择器（同 §8.2）
            if not self.state.projects:
                self.error("No projects found", "", [("/new", "create one")])
                return
            from .interactive import Selector
            opts = [(p["name"], p["name"],
                     f"{p['path']} · {p.get('last_opened','never')}")
                    for p in self.state.projects]
            sel = Selector(opts, "Recent projects")
            chosen = sel.run()
            if chosen is None:
                self.msg(f"{Style.DIM}Cancelled{Style.RESET}\n")
                return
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

        # Resources
        nsk = len(list((root / "skills").glob("**/*.yaml"))) if (root / "skills").exists() else 0
        nto = len(list((root / "tools").glob("*.yaml"))) if (root / "tools").exists() else 0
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
        if not (root / "agent.yaml").exists():
            (root / "agent.yaml").write_text(self._agent_stub(self.state.current_project))
            created.append("agent.yaml")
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
        if not self.state.ide_name:
            try:
                subprocess.run([os.environ.get("EDITOR", "vim"), full])
            except Exception as e:
                self.error(f"Failed to open editor: {e}")
                return
        self.ok(f"Edited {file_path}")

    def cmd_env(self, args: str):
        if not self.need_project():
            return
        parts = args.split(maxsplit=1)
        if not parts or parts[0] != "set":
            self.error("Usage: /env set KEY=value")
            return
        kv = parts[1] if len(parts) > 1 else ""
        if "=" not in kv:
            self.error("Usage: /env set KEY=value")
            return
        key, value = kv.split("=", 1)
        self.state.env_vars[key.strip()] = value.strip()
        self.state.save()
        masked = value[:2] + "****" + value[-2:] if len(value) > 4 else "****"
        self.ok("env.set", [
            f"key      {key.strip()}",
            "scope    project (.trismind/.env, gitignored)",
            f"value    {masked} (masked)"])

    # ================================================================
    # Run / Plan
    # ================================================================
    def cmd_run(self, args: str):
        if not self.need_project():
            return

        # Parse flags first
        plan_ctrl = self.state.plan_control
        toks = args.split() if args.strip() else []
        prompt_toks = []
        i = 0
        skip_new = False
        force_new = False
        while i < len(toks):
            if toks[i] == "--plan" and i + 1 < len(toks):
                plan_ctrl = toks[i + 1]; i += 2
            elif toks[i] == "--new":
                force_new = True; i += 1
            elif toks[i] == "--end":
                # End current run
                self.state.run_state = "idle"; self.state.save()
                self.ok("Run ended"); return
            elif not toks[i].startswith("--"):
                prompt_toks.append(toks[i]); i += 1
            else:
                i += 1
        prompt = " ".join(prompt_toks).strip().strip('"').strip("'")

        # §12.1 / §24.5: No args + has session → show session/workspace picker
        if not args.strip() and self.state.sessions and sys.stdin.isatty():
            selected = self._run_session_picker(force_new)
            if selected is None:
                self.msg(f"{Style.DIM}Cancelled{Style.RESET}\n")
                return
            # selected = (session_id, workspace_id, mode)
            sess_id, ws_id, ws_mode = selected
            self.state.current_session = sess_id
            self.state.current_workspace = ws_id
            self.state.workspace_mode = ws_mode
            self.state.save()

        self.info("run.start")
        self.msg(f"            session    {Color.cyan()}{self.state.current_session}{Style.RESET}")
        self.msg(f"            workspace  {Color.cyan()}{self.state.current_workspace}{Style.RESET} "
                 f"{Style.DIM}({self.state.workspace_mode}){Style.RESET}")
        if prompt:
            self.msg(f"            input      {Style.DIM}{prompt[:80]}{Style.RESET}")
        self.msg("")

        # plan_control = locked/editable → 先出 plan 块
        if plan_ctrl in ("locked", "editable"):
            plan = self._make_plan(plan_ctrl)
            self.app.pending_plan = plan
            self.stream.add_plan(plan)
            if plan_ctrl == "editable":
                self.state.run_state = "plan_review"
                self.msg("")
                return

        self._execute_run(prompt)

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
            return (chosen_sess, self.state.current_workspace, "append")

        # Workspace picker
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
                f"{sess_ws}   append   (from session)",
                (sess_ws, "append"), ""
            ))
        ws_opts.append(("+ New workspace (append)", ("__new_append__", "append"), ""))
        ws_opts.append(("+ New workspace (write)", ("__new_write__", "write"), ""))

        print()
        selector_w = Selector(ws_opts, "Select workspace  (Tab=切换append/write)")
        chosen_ws_raw = selector_w.run()
        if chosen_ws_raw is None:
            return None

        ws_id, ws_mode = chosen_ws_raw
        if ws_id in ("__new_append__", "__new_write__"):
            n = len(self.state.sessions) + 1
            ws_id = f"ws_{n:03d}"

        print()
        return (chosen_sess, ws_id, ws_mode)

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
        wait_op = op_builders.build_user_interaction(ts="09:42:06.000", waiting=True)
        self.stream.add_op(wait_op)

        # Claude Code style: clear permission request with context
        self.msg("")
        self.msg(f"  {Color.yellow()}{Style.BOLD}DevKit needs permission to continue{Style.RESET}")
        self.msg("")
        self.msg(f"  {Style.BOLD}Tool:{Style.RESET}   {Color.cyan()}mcp.github.create_issue{Style.RESET}")
        self.msg(f"  {Style.BOLD}Effect:{Style.RESET} write to github.com/alice/agent-bench")
        self.msg(f"  {Style.BOLD}Scope:{Style.RESET}  repo.issues.create · repo.read")
        self.msg("")
        self.msg(f"  {Color.green()}y{Style.RESET} = Allow once   "
                 f"{Color.green()}a{Style.RESET} = Always (this session)   "
                 f"{Color.red()}n{Style.RESET} = Deny   "
                 f"{Style.DIM}d{Style.RESET} = Inspect payload")
        self.msg("")

        # 注册待答交互
        self.state.run_state = "waiting"
        self.state.save()
        self.app.pending_interaction = {
            "op": wait_op,
            "options": {"y", "n", "a", "d"},
            "default": "",
            "prompt": prompt,
        }

    def resolve_interaction(self, answer: str):
        """处理 user_interaction 应答（§13.4）。由 app 在 INSERT 模式收到 y/n/a/d 调用。"""
        pi = self.app.pending_interaction
        if not pi:
            return
        answer = answer.strip().lower()
        op = pi["op"]

        if answer == "d":
            # 查看完整 payload — Claude Code style
            self.msg("")
            self.msg(f"  {Color.cyan()}{Style.BOLD}Full payload:{Style.RESET}")
            self.msg(f"    {Style.DIM}repo:    {Style.RESET}alice/agent-bench")
            self.msg(f"    {Style.DIM}title:   {Style.RESET}\"[Bench] AI 编程助手 竞品对照表\"")
            self.msg(f"    {Style.DIM}labels:  {Style.RESET}[bench, auto]")
            self.msg(f"    {Style.DIM}body:    {Style.RESET}(2.1 KB)  from workspace/output/comparison-table.md")
            self.msg("")
            self.msg(f"  {Style.DIM}y=Allow once · a=Always · n=Deny{Style.RESET}")
            self.msg("")
            return  # 仍等待

        if answer not in pi["options"]:
            # 校验失败（§13.4）
            self.msg(f"{Color.red()}✗ invalid input: \"{answer}\"  请输入 y/n/a/d{Style.RESET}")
            self.msg("")
            return

        # 解除等待
        self.app.pending_interaction = None
        op.symbol = "✓"
        op.summary = f"answer={answer}"
        op.inline_hint = []

        if answer == "n":
            self.stream.add_op(op_builders.build_permission_decision(
                ts="09:42:06.200", choice="n", scope="none"))
            self.msg(f"{Color.red()}✗ Denied{Style.RESET}")
            self.msg("")
            self.stream.add_op(op_builders.build_model_output(ts="09:42:06.800", failed=True))
            self.stream.add_op(op_builders.build_run_end(ts="09:42:07.000", failed=True))
            self.state.run_state = "running"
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
            self.stream.add_op(op_builders.build_permission_decision(
                ts="09:42:06.200", choice="a", scope="session"))
            self.msg(f"{Color.green()}✓ approval.granted   scope=session{Style.RESET}")
        else:  # y
            self.stream.add_op(op_builders.build_permission_decision(
                ts="09:42:06.200", choice="y", scope="once"))
            self.msg(f"{Color.green()}✓ approval.granted   scope=once{Style.RESET}")
        self.msg("")
        # 后半段 OP：成功调用 MCP + 写产物 + run_end
        mcp_ok = op_builders.build_mcp_call(ts="09:42:08.000", failed=False)
        mcp_ok.symbol = "✓"
        mcp_ok.inline_hint = []
        self.stream.add_op(mcp_ok)
        self.stream.add_op(op_builders.build_file_write(ts="09:42:09.000", filename="issue-link.txt"))
        self.stream.add_op(op_builders.build_model_output(ts="09:42:09.800"))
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
        self.state.run_state = "running"
        self.state.run_turn += 1
        self.state.save()

        # Artifacts block — clean, like Claude Code's file output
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

        # Keep the model/Agent return visible at the bottom of the Waterfall.
        self.stream.add_phase("Model Response")
        self.stream.add_op(op_builders.build_model_output(ts="09:42:29.900"))

        self.app.flash = f"RUN OK · 18.4s · 3 artifacts"
        self.app.flash_kind = "ok"
        self.app.signal_done()

    def cmd_plan(self, args: str):
        if not self.need_project():
            return
        parts = args.split()
        arg = parts[0] if parts else ""

        # 切档
        if arg in ("none", "locked", "editable"):
            self.state.plan_control = arg
            self.state.save()
            self.ok(f"plan_control = {arg}")
            return

        # 显示当前档位 + 上一份 plan
        if not arg:
            self.msg(f"{Color.cyan()}{Style.BOLD}Plan control{Style.RESET}")
            self.msg(f"  current: {self.state.plan_control}")
            if self.app.pending_plan:
                self.msg(f"  steps:   {len(self.app.pending_plan.steps)}")
            self.msg("")
            return

        # 以下子命令需要存在待审 plan（editable 档）
        plan = self.app.pending_plan
        if arg in ("edit", "add", "del", "move", "reset"):
            if not plan or self.state.run_state != "plan_review":
                self.error("No editable plan in review",
                           "需先 /plan editable 再 /run 才会进入 plan 审阅",
                           [("/plan editable", "切到可编辑档")])
                return

        if arg == "reset":
            plan.reset()
            self._reshow_plan(plan, "plan.reset → 恢复到 Agent 原始提案")
        elif arg == "del":
            self._plan_del(plan, parts[1:])
        elif arg == "add":
            self._plan_add(plan, parts[1:])
        elif arg == "move":
            self._plan_move(plan, parts[1:])
        elif arg == "edit":
            self._plan_edit(plan)
        else:
            self.error(f"Unknown plan arg: {arg}", "",
                       [("/plan none|locked|editable", "切档"),
                        ("/plan add <type> <target>", "末尾追加一步"),
                        ("/plan del <n>", "删除第 n 步"),
                        ("/plan move <n> <m>", "把第 n 步挪到位置 m"),
                        ("/plan reset", "恢复原始提案")])

    def _reshow_plan(self, plan, note: str):
        """编辑后刷新 Stream 中的 plan 块（§13.2 实时反馈）。"""
        plan.renumber()
        self.info("plan.file_changed   plan.yaml")
        self.ok(f"plan.validate       ok ({len(plan.steps)} steps)")
        self.msg(f"{Color.gray()}{self.ts()}{Style.RESET} {Color.blue()}▸{Style.RESET} {note}")
        self.msg("")
        self.stream.add_plan(plan)

    def _plan_del(self, plan, rest):
        if not rest or not rest[0].isdigit():
            self.error("Usage: /plan del <n>")
            return
        n = int(rest[0])
        idx = next((i for i, s in enumerate(plan.steps) if s.id == n), None)
        if idx is None:
            self.error(f"Step {n} not found")
            return
        removed = plan.steps.pop(idx)
        plan.modified = True
        self._reshow_plan(plan, f"plan.del   删除第 {n} 步 ({removed.type} {removed.target})")

    def _plan_add(self, plan, rest):
        if len(rest) < 2:
            self.error("Usage: /plan add <type> <target> [note]",
                       "type ∈ retrieve|tool|skill|write")
            return
        step_type = rest[0]
        target = rest[1]
        note = " ".join(rest[2:]) if len(rest) > 2 else ""
        new_id = max((s.id for s in plan.steps), default=0) + 1
        plan.steps.append(PlanStep(new_id, step_type, target, note, modified=True))
        plan.modified = True
        self._reshow_plan(plan, f"plan.add   追加 {step_type} {target}")

    def _plan_move(self, plan, rest):
        if len(rest) < 2 or not rest[0].isdigit() or not rest[1].isdigit():
            self.error("Usage: /plan move <n> <m>")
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
        self._reshow_plan(plan, f"plan.move  第 {n} 步 → 位置 {m}")

    def _plan_edit(self, plan):
        """/plan edit：打开 $EDITOR 编辑 plan.yaml（这里写真实文件）。"""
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
            self.ok("plan.yaml opened in IDE", ["保存后用 /plan reload 刷新"])

    def _reload_plan_file(self, plan, plan_file):
        """从 plan.yaml 重新加载 steps（/plan edit 保存后）。"""
        try:
            import yaml
            data = yaml.safe_load(plan_file.read_text()) or {}
            raw = data.get("steps", [])
            new_steps = []
            for r in raw:
                new_steps.append(PlanStep(
                    int(r.get("id", 0)), r.get("type", ""),
                    r.get("target", ""), r.get("note", ""), modified=True))
            if not new_steps:
                self.error("plan.validate failed", "plan.yaml 没有有效 steps",
                           [("/plan reset", "恢复原始提案")])
                return
            plan.steps = new_steps
            plan.modified = True
            self._reshow_plan(plan, "plan.yaml 已重新加载")
        except Exception as e:
            self.error("plan.validate failed", str(e),
                       [("/plan edit", "修复 YAML"), ("/plan reset", "恢复")])

    def cmd_approve(self, args: str):
        if self.state.run_state != "plan_review":
            self.error("No plan awaiting approval")
            return
        plan = self.app.pending_plan
        note = " (使用修改后的 plan)" if (plan and plan.modified) else ""
        self.info(f"plan.approved  → executing{note}")
        self.msg("")
        self.state.run_state = "running"
        self.app.pending_plan = None
        self._execute_run("")

    def cmd_reject(self, args: str):
        if self.state.run_state != "plan_review":
            self.error("No plan awaiting approval")
            return
        self.state.run_state = "idle"
        self.app.pending_plan = None
        self.ok("Run cancelled (plan rejected)")

    # ================================================================
    # Test / Build
    # ================================================================
    def cmd_test(self, args: str):
        if not self.need_project():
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
            self.info("test.watch  mode=enabled")
            self.msg(f"  {Style.DIM}文件变更时自动重跑测试（Ctrl+C 停止）{Style.RESET}")
            self.msg("")
            return
        if args.strip().startswith("new"):
            name = args.strip()[3:].strip() or "new-case"
            self.info("test.new")
            self.msg(f"            将最近一次 /run 的输入/输出固化为测试")
            self.msg("")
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
        for sym, color, c, s in [("✓", Color.green(), "tests", "2/2 passed"),
                                 ("✓", Color.green(), "secrets", "no plaintext leaked"),
                                 ("✓", Color.green(), "tdc", "pass")]:
            self.msg(f"  {color}{sym}{Style.RESET} {c:<12} {Style.DIM}{s}{Style.RESET}")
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
        last = self.state.submissions[-1]
        self.info(f"review.status   {last['id']}")
        self.msg(f"            project   {self.state.current_project} v{last['version']}")
        self.msg(f"            status    {self.state.review_status}")
        self.msg("")
        self.msg(f"{Style.DIM}Suggested:{Style.RESET}")
        self.msg(f"  {Color.green()}/review --watch{Style.RESET}    每 30s 自动刷新")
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
        self._resource("skill", args)

    def cmd_tool(self, args):
        self._resource("tool", args)

    def cmd_prompt(self, args):
        self._resource("prompt", args, ext="md")

    # ================================================================
    # MCP
    # ================================================================
    def cmd_mcp(self, args: str):
        if not self.need_project():
            return
        parts = args.split(maxsplit=1)
        if not parts:
            self.error("Usage: /mcp <add|auth|list|status|enable|disable|test|tools|logs> [name]")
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
        elif sub == "test":
            if not self._find_mcp(name):
                self.error(f"MCP '{name}' not installed")
                return
            self.ok("Test passed", ["Connection OK", "Authentication valid"])
        elif sub == "tools":
            self.msg(f"{Color.cyan()}{Style.BOLD}MCP Tools: {name}{Style.RESET}")
            self.msg("  • create_issue\n  • create_pr\n  • search_repos")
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
            self.error("Usage: /mcp add <name>")
            return
        if name not in ("github", "slack", "notion", "jira"):
            self.error(f"MCP '{name}' not found in registry", "",
                       [("/mcp add github", "GitHub MCP")])
            return
        self.info(f"mcp.add  {name}")
        self.msg("")
        if not self._find_mcp(name):
            self.state.mcps.append({"name": name, "version": "1.4.0",
                                    "authenticated": False, "status": "installed",
                                    "project": self.state.current_project})
        self.state.save()
        self.ok(f"mcp.installed   {name}  v1.4.0",
                ["未鉴权。下一步：/mcp auth " + name])

    def _mcp_auth(self, name):
        m = self._find_mcp(name)
        if not m:
            self.error(f"MCP '{name}' not installed", "", [(f"/mcp add {name}", "先安装")])
            return
        if not self.need_online():
            return
        self.info(f"mcp.auth.start  {name}")
        self.msg(f"            打开浏览器：https://github.com/login/oauth/authorize?...")
        self.msg("")
        m["authenticated"] = True
        m["status"] = "ready"
        self.state.save()
        self.ok("mcp.auth.success", [
            "account   alice (github)", "scopes    public_repo, repo",
            "stored    .trismind/mcp/github.token (encrypted)"])

    def _mcp_list(self):
        ms = [m for m in self.state.mcps if m.get("project") == self.state.current_project]
        if not ms:
            self.msg(f"{Style.DIM}No MCP services installed.{Style.RESET}")
            self.msg(f"{Style.DIM}Suggested: /mcp add github{Style.RESET}")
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
        self.info("diff.summary    vs last submit")
        self.msg("")
        for f, d in [("agent.yaml", "+18 / -1"), ("skills/research_planner.*", "+89 / -0"),
                     ("tools/web_search.tool.yaml", "+31 / -0")]:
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
        self.msg("            暂停：  /submit /review /mcp auth")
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
            "plan_control": self.state.plan_control,
            "edit_mode": self.state.edit_mode,
        }
        for k, v in config.items():
            self.msg(f"  {k:<20} {v}")
        self.msg("")

    def _config_get(self, key: str):
        """获取配置项。"""
        if hasattr(self.state, key):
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
        elif key == "plan_control":
            if value in ("none", "locked", "editable"):
                self.state.plan_control = value
                self.state.save()
                self.ok(f"plan_control = {value}")
            else:
                self.error("plan_control must be none/locked/editable")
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
            if m.op and m.op.op_type in ("model_output", "assistant_response"):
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
            self.error("Usage: /delete <session|workspace|project> <id|name>")
            return

        target = parts[0]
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
            self.warn(f"Workspace deletion not implemented (would delete ws_{name})")
        elif target == "project":
            proj = self.state.get_project(name)
            if not proj:
                self.error(f"Project '{name}' not found")
                return
            self.state.projects = [p for p in self.state.projects if p["name"] != name]
            self.state.save()
            self.ok(f"Deleted project: {name}", [f"path: {proj['path']}", "Files not deleted"])
        else:
            self.error(f"Unknown target: {target}", "",
                       [("/delete session <id>", ""), ("/delete project <name>", "")])

    def cmd_help(self, args: str):
        from ..ui.completion import ALL_COMMANDS
        self.msg(f"{Color.cyan()}{Style.BOLD}DevKit 命令清单{Style.RESET}")
        self.msg("")
        groups = [
            ("账号", ["/login", "/register", "/logout", "/usage", "/quota", "/cost"]),
            ("项目", ["/new", "/open", "/doctor", "/init", "/edit", "/build", "/env"]),
            ("运行", ["/run", "/plan", "/approve", "/reject", "/test"]),
            ("资源", ["/skill", "/tool", "/prompt", "/mcp"]),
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
        # 运行层：中断 run，回到项目层
        if run_state in ("running", "waiting", "plan_review", "interrupt_choice"):
            self.app._handle_run_interrupt()
            return
        # 项目层：保存并关闭项目，回到全局层
        if self.state.current_project:
            self.cmd_close("")
            return
        # 全局层：退出整个程序
        raise SystemExit(0)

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
        """跳过当前 user_interaction（§13.4）。"""
        if not self.app.pending_interaction:
            self.error("No interaction to skip")
            return
        op = self.app.pending_interaction["op"]
        op.symbol = "⚠"
        op.summary = "skipped"
        op.inline_hint = []
        self.stream.add_op(op_builders.build_permission_decision(
            ts="09:42:06.200", choice="skip", scope="none"))
        self.app.pending_interaction = None
        self.state.run_state = "running"
        self.state.save()
        self.warn("user_interaction skipped")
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
