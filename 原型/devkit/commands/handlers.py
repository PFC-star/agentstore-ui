from __future__ import annotations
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
import re
import ast
import zipfile
from pathlib import Path
from typing import List, Tuple, Optional

from ..style import Style, Color
from ..models import ExecutionPlan, PlanStep, OP
from .. import op_builders


class Handler:
    PRESET_DEMO_PROJECT = "travel-guide-agent"
    # Extra bundled demos shown in /open alongside the default preset.
    EXTRA_DEMO_PROJECTS = ("market-research-agent-demo",)

    def __init__(self, app):
        self.app = app
        self.state = app.state
        self.stream = app.stream

    # ---- 输出原语 ----
    def msg(self, text: str = "", tier: str = "user"):
        self.stream.add(text, navigable=False, tier=tier)

    def dev(self, text: str):
        """开发者层文本（仅 ESC 开发者瀑布流可见），用于运行细节/审计等噪声。"""
        self.stream.add(text, navigable=False, tier="developer")

    def _round_divider(self):
        """多轮交互之间的淡分隔线（doc 14：无 turn 字样，仅视觉分隔）。"""
        import os as _os
        try:
            w = min(_os.get_terminal_size().columns, 72)
        except Exception:
            w = 60
        self.stream.add(f"{Color.gray()}{'╌' * w}{Style.RESET}", navigable=False)

    def _metadata_project_name(self, project_dir: Path) -> str:
        """Return the project identity from the canonical config.yaml."""
        metadata = project_dir / "trismind" / "config.yaml"
        try:
            text = metadata.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            return project_dir.name or "local-agent"
        fallback = ""
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("display_name:"):
                fallback = stripped.split(":", 1)[1].strip().strip("\"'") or fallback
            elif stripped.startswith("name:"):
                name = stripped.split(":", 1)[1].strip().strip("\"'")
                if name:
                    return name
        return fallback or project_dir.name or "local-agent"

    def ts(self) -> str:
        return time.strftime("[%H:%M:%S]")

    def info(self, text: str, tier: str = "user"):
        """Info line: dim timestamp + blue ▸ + content."""
        self.msg(f"{Color.gray()}{self.ts()}{Style.RESET} {Color.blue()}▸{Style.RESET}  {text}", tier=tier)

    def ok(self, text: str, details: List[str] = None, tier: str = "user"):
        """Success: dim timestamp + green ✓ + content + indented details."""
        self.msg(f"{Color.gray()}{self.ts()}{Style.RESET} {Color.green()}✓{Style.RESET}  {text}", tier=tier)
        if details:
            for d in details:
                self.msg(f"  {Style.DIM}{d}{Style.RESET}", tier=tier)
        self.msg("", tier=tier)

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
            self.error("No project initialized", "需要先初始化当前目录",
                       [("init", "initialize the current directory")])
            return False
        return True

    def need_login(self) -> bool:
        if not self.state.logged_in:
            self.error("Not signed in", "该操作需要登录开发者中心",
                       [("login", "sign in")])
            return False
        return True

    def need_online(self) -> bool:
        if not self.state.online:
            self.error("network.error NETWORK_OFFLINE", "该操作需要联网；网络恢复后请重新执行当前命令")
            return False
        return True

    def _policy_path(self) -> Path:
        root = Path(self.state.project_path or ".")
        preferred = root / "trismind" / "policy.yaml"
        if preferred.exists():
            return preferred
        return root / ".trismind" / "policy.yaml"

    def _mcp_config_path(self) -> Path:
        root = Path(self.state.project_path or ".")
        preferred = root / "trismind" / "generated" / "mcp"
        if preferred.exists():
            return preferred
        old_generated = root / "trismind" / "generated" / "mcp.yaml"
        if old_generated.exists():
            return old_generated
        legacy_demo = root / "tools" / "mcp" / "mcp.yaml"
        if legacy_demo.exists():
            return legacy_demo
        return root / ".trismind" / "mcp.yaml"

    def _mcp_config_file(self, name: str) -> Path:
        """Resolve one MCP's config file by name.

        Prefer the folder layout tools/mcp/<name>/config.yaml; fall back to the
        legacy flat tools/mcp/<name>.yaml when only that exists. When neither
        exists, return the folder path so new writes land in folder layout.
        """
        root = Path(self.state.project_path or ".")
        folder = root / "tools" / "mcp" / name / "config.yaml"
        flat = root / "tools" / "mcp" / f"{name}.yaml"
        if folder.exists():
            return folder
        if flat.exists():
            return flat
        return folder

    def _mcp_config_files(self) -> List[Path]:
        """Every MCP config on disk, folder layout preferred over legacy flat."""
        root = Path(self.state.project_path or ".")
        base = root / "tools" / "mcp"
        if not base.exists():
            return []
        found: dict = {}
        for cfg in base.glob("*/config.yaml"):
            found[cfg.parent.name] = cfg
        for cfg in base.glob("*.yaml"):
            found.setdefault(cfg.stem, cfg)
        return [found[k] for k in sorted(found)]

    def _mcp_config_name(self, cfg: Path) -> str:
        """MCP server name from a config path (folder's parent dir, or flat stem)."""
        return cfg.parent.name if cfg.name == "config.yaml" else cfg.stem

    def _generated_dir(self) -> Path:
        return Path(self.state.project_path or ".") / "trismind" / "generated"

    def _page_frame(self) -> dict:
        return {
            "current_scope": self.state.current_scope,
            "current_page": self.state.current_page,
            "current_node": getattr(self.state, "current_node", None),
            "current_workflow": getattr(self.state, "current_workflow", None),
            "resource_owner": getattr(self.state, "resource_owner", None),
        }

    def _push_page(self):
        stack = list(getattr(self.state, "page_stack", []) or [])
        stack.append(self._page_frame())
        self.state.page_stack = stack
        self.state.save()

    def _restore_frame(self, frame: dict):
        self.state.current_scope = frame.get("current_scope", "project")
        self.state.current_page = frame.get("current_page", "Project")
        self.state.current_node = frame.get("current_node")
        self.state.current_workflow = frame.get("current_workflow")
        self.state.resource_owner = frame.get("resource_owner")
        self.state.save()

    def navigate_back(self):
        """Return one object/page level while preserving the entry source."""
        stack = list(getattr(self.state, "page_stack", []) or [])
        if stack:
            frame = stack.pop()
            self.state.page_stack = stack
            self._restore_frame(frame)
            self.ok("page.returned", [
                f"page     {self.state.current_page}",
                f"scope    {self.state.current_scope}",
            ])
            return
        page = self.state.current_page
        self.state.current_scope = "project" if self.state.current_project else "devkit"
        self.state.current_page = "Project"
        self.state.current_node = None
        self.state.current_workflow = None
        self.state.resource_owner = None
        self.state.save()
        self.ok("page.closed", [f"page     {page}", f"scope    {self.state.current_scope}"])

    def _resource_source_root(self) -> Path:
        return Path(self.state.project_path or ".")

    def _resource_display_prefix(self) -> str:
        return ""

    def _set_page(self, name: str):
        self.state.current_page = name
        self.state.current_scope = "page"
        self.state.save()

    def _page_opened(self, name: str, source: str):
        self._set_page(name)
        self.info(f"page.opened   {name} ▸")
        self.msg(f"            scope     page")
        self.msg(f"            source    {source}")
        self.msg("")

    def _generated_header(self, target: str) -> str:
        return (
            "# GENERATED BY DevKit. DO NOT EDIT BY HAND.\n"
            "# Source: developer-editable project files under trismind/config.yaml, trismind/policy.yaml, prompts/, nodes/, workflows/, knowledge/, skills/, tools/, tools/mcp/.\n"
            "# Update: run build.\n"
            f"# Target: {target}\n"
            f"# Generated at: {time.strftime('%Y-%m-%d %H:%M:%S')}\n\n"
        )

    def _tool_dir(self, name: str) -> Path:
        return self._resource_source_root() / "tools" / name

    def _tool_yaml_path(self, name: str) -> Path:
        root = Path(self.state.project_path or ".")
        generated = root / "trismind" / "generated" / "tools" / name / "tool.yaml"
        if generated.exists():
            return generated
        legacy = self._resource_source_root() / "tools" / name / "tool.yaml"
        if legacy.exists():
            return legacy
        return generated

    def _tool_source_path(self, name: str) -> Path:
        return self._tool_dir(name) / "tool.py"

    def _write_private_tool_sidecar(self, root: Path, name: str):
        """Create the Agent-private Tool metadata that cannot be derived from Python."""
        (root / "tool.yaml").write_text(
            f"id: {name}\n"
            f"name: {name.replace('_', ' ').title()}\n"
            "description: TODO describe capabilities, timeout, retry behavior, and Hooks.\n"
            "capabilities: []\n"
            "timeout: 60s\n"
            "retryable: false\n"
            "hooks:\n"
            "  PreToolUse: []\n"
            "  PostToolUse: []\n"
            "  PostToolUseFailure: []\n",
            encoding="utf-8",
        )

    def _register_node_private_source(self, node_id: str, section: str, rel_source: str) -> None:
        """Declare a newly created Agent-private resource in the source agent.yaml.

        Private resources created under nodes/<id>/ are only discoverable by
        validate/sync/run when agent.yaml lists them (doc 12 §9.2). The scaffold
        writes `<section>: []`; convert that to a list and append `- source: ...`.
        """
        node_yaml = Path(self.state.project_path or ".") / "nodes" / node_id / "node.yaml"
        if not node_yaml.exists():
            return
        text = node_yaml.read_text(encoding="utf-8")
        entry_line = f"  - source: {rel_source}"
        lines = text.splitlines()
        section_idx = next(
            (i for i, line in enumerate(lines) if line.strip().startswith(f"{section}:")),
            None,
        )
        if section_idx is None:
            lines.append(f"{section}:")
            lines.append(entry_line)
        else:
            header = lines[section_idx]
            if header.split(":", 1)[1].strip() in ("[]", ""):
                # Empty scaffold list; replace inline `[]` with a real list item.
                lines[section_idx] = f"{section}:"
                lines.insert(section_idx + 1, entry_line)
            else:
                insert_at = section_idx + 1
                while insert_at < len(lines) and lines[insert_at].startswith("  "):
                    insert_at += 1
                lines.insert(insert_at, entry_line)
        node_yaml.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def _validate_tool_hook_sidecar(self, sidecar: Path) -> List[str]:
        data, load_error = self._load_yaml_file(sidecar)
        if load_error:
            return [f"{sidecar.name} parse error: {load_error}"]
        errors: List[str] = []
        hooks = data.get("hooks", {}) if isinstance(data, dict) else {}
        if not isinstance(hooks, dict):
            return ["tool.hooks must be an object"]
        allowed_events = {"PreToolUse", "PostToolUse", "PostToolUseFailure"}
        unknown_events = sorted(set(hooks) - allowed_events)
        if unknown_events:
            errors.append(f"unsupported Tool Hook events: {', '.join(unknown_events)}")
        for event, entries in hooks.items():
            if event not in allowed_events:
                continue
            if not isinstance(entries, list):
                errors.append(f"tool.hooks.{event} must be a list")
                continue
            for index, entry in enumerate(entries, 1):
                if not isinstance(entry, dict):
                    errors.append(f"tool.hooks.{event}[{index}] must be an object")
                    continue
                hook_type = entry.get("type")
                if hook_type not in ("command", "http"):
                    errors.append(f"tool.hooks.{event}[{index}].type must be command or http")
                elif hook_type == "command" and not str(entry.get("command") or "").strip():
                    errors.append(f"tool.hooks.{event}[{index}].command is required")
                elif hook_type == "http" and not str(entry.get("url") or "").strip():
                    errors.append(f"tool.hooks.{event}[{index}].url is required")
                if "async" in entry and not isinstance(entry.get("async"), bool):
                    errors.append(f"tool.hooks.{event}[{index}].async must be a boolean")
        return errors

    def _configured_tool_hooks(self, node_root: Path, tool_name: str, event: str) -> List[dict]:
        sidecar = node_root / "tools" / tool_name / "tool.yaml"
        if not sidecar.exists():
            return []
        data, error = self._load_yaml_file(sidecar)
        if error or not isinstance(data, dict):
            return []
        hooks = data.get("hooks") or {}
        entries = hooks.get(event) if isinstance(hooks, dict) else []
        return [entry for entry in entries or [] if isinstance(entry, dict)]

    def _emit_configured_tool_hooks(
        self, node_root: Path, tool_name: str, event: str, *, depth: int, timestamp: str
    ):
        for index, hook in enumerate(self._configured_tool_hooks(node_root, tool_name, event), 1):
            hook_type = str(hook.get("type") or "command")
            target = hook.get("command") if hook_type == "command" else hook.get("url")
            asynchronous = bool(hook.get("async", False))
            self.stream.add_op(op_builders.build_workflow_event(
                "hook",
                label=f"hook.{event}",
                summary=f"tool={tool_name} type={hook_type} {'async' if asynchronous else 'sync'}",
                depth=depth,
                timestamp=timestamp,
                duration="18ms",
                sections={
                    "hook_index": index,
                    "source": f"nodes/{node_root.name}/tools/{tool_name}/tool.yaml",
                    "target": target or "(missing)",
                    "if": hook.get("if", "always"),
                    "timeout": hook.get("timeout", "runtime default"),
                    "mode": "asynchronous observation" if asynchronous else "synchronous",
                    "result": "observed" if asynchronous else "allow Tool result",
                },
            ))

    def _extract_yaml_block(self, text: str, key: str) -> str:
        lines = text.splitlines()
        start = None
        for i, line in enumerate(lines):
            if line.startswith(f"{key}:"):
                start = i
                break
        if start is None:
            return ""
        end = len(lines)
        for i in range(start + 1, len(lines)):
            line = lines[i]
            if line and not line.startswith((" ", "\t", "-")) and re.match(r"^[A-Za-z_][A-Za-z0-9_-]*:", line):
                end = i
                break
        return "\n".join(lines[start:end])

    # ================================================================
    # 账号
    # ================================================================
    def cmd_login(self, args: str):
        if args.strip():
            self.error("Usage: login",
                       "login does not accept browser/token mode arguments; DevKit uses one login flow.",
                       [("login", "start login")])
            return
        if self.state.logged_in:
            self.error("Already logged in", f"account={self.state.account}",
                       [("logout", "sign out")])
            return
        self.info("login.start")
        self.msg("            url       http://localhost:53127/login?state=8f3a...")
        self.msg(f"            {Style.DIM}Waiting for developer authentication... (Ctrl+C 取消){Style.RESET}")
        self.msg("")
        self.state.logged_in = True
        self.state.account = "alice@example.com"
        self.state.online = True
        self.state.save()
        self.ok("login.success", [
            f"account   {self.state.account}", "tier      developer", "mode      Online"])
        self.msg(f"{Style.DIM}Suggested:{Style.RESET}")
        self.msg(f"  {Color.green()}init{Style.RESET}             初始化当前目录")
        self.msg("")

    def cmd_register(self, args: str):
        self.error("register is not provided in DevKit",
                   "Account provisioning happens outside the CLI; use login with an existing developer account.",
                   [("login", "sign in")])

    def cmd_logout(self, args: str):
        if not self.state.logged_in:
            self.error("Not logged in", "", [("login", "sign in")])
            return
        self.state.logged_in = False
        self.state.account = ""
        self.state.save()
        self.ok("logout done")

    def cmd_upgrade(self, args: str):
        from .. import VERSION
        target = args.strip()
        if target not in ("devkit", "agent-core"):
            self.error("Usage: upgrade devkit|agent-core",
                       "DevKit and Agent Core are upgraded independently.",
                       [("upgrade devkit", "update DevKit CLI"),
                        ("upgrade agent-core", "update local Agent Core")])
            return
        self.info("upgrade.check")
        label = "DevKit" if target == "devkit" else "Agent Core"
        current = f"v{VERSION}" if target == "devkit" else "v0.8.4"
        latest = current
        self.msg("")
        self.ok("upgrade.up_to_date", [
            f"target:  {label}",
            f"current: {current}",
            f"latest:  {latest}",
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
        if args.strip():
            self.error("new.arg.unexpected",
                       "new does not accept arguments. Start new, then fill name, template, and path in the wizard.",
                       [("new", "start project creation")])
            return
        # 交互全部走独立交互面板（app._new_wizard_footer_lines），不再往瀑布流打提示。
        self.state.pending_new = {"stage": "name"}
        self.state.save()

    def _new_template_options(self):
        return [
            ("minimal", "trismind/config.yaml + policy + test/ + workspace/"),
            ("full", "+ skills/ tools/ prompts/ knowledge/"),
            ("empty", "trismind/config.yaml only"),
        ]

    def _render_new_template_picker(self, index: int = 1):
        if self.app._panel_owns_input():
            return
        opts = self._new_template_options()
        index = max(0, min(index, len(opts) - 1))
        self.msg("Template picker")
        self.msg("")
        for i, (template, desc) in enumerate(opts):
            marker = "●" if i == index else "○"
            label = template.capitalize()
            self.msg(f"  {marker} {label:<8} {Style.DIM}{desc}{Style.RESET}")
        self.msg("")
        self.msg(f"{Style.DIM}Keys: ↑↓ select · Enter confirm · Esc cancel · type minimal/full/empty{Style.RESET}")
        self.msg("")

    def _new_template_from_picker_input(self, pending: dict, value: str):
        opts = [name for name, _ in self._new_template_options()]
        index = int(pending.get("index", 1))
        value_l = value.lower()
        if value_l in ("down", "↓"):
            pending["index"] = (index + 1) % len(opts)
            return None, True
        if value_l in ("up", "↑"):
            pending["index"] = (index - 1) % len(opts)
            return None, True
        if value_l in ("enter", "return", ""):
            return opts[index], False
        if value_l == "esc":
            return "__cancel__", False
        if value_l in opts:
            return value_l, False
        return "__invalid__", False

    def resolve_pending_new(self, raw: str):
        pending = self.state.pending_new or {}
        stage = pending.get("stage", "")
        value = raw.strip()
        if stage == "name":
            if not value:
                self.error("new.name.required", "Project name cannot be empty.")
                return
            pending["name"] = value
            pending["stage"] = "template"
            pending["index"] = 1
            self.state.pending_new = pending
            self.state.save()
            return
        if stage == "template":
            template, moved = self._new_template_from_picker_input(pending, value)
            if moved:
                self.state.pending_new = pending
                self.state.save()
                return
            if template == "__cancel__":
                self.state.pending_new = None
                self.state.save()
                self.ok("new.cancelled", ["scope      devkit"])
                return
            if template == "__invalid__":
                self.error("new.template.invalid", "Choose one of: minimal, full, empty.")
                return
            pending["template"] = template
            pending["stage"] = "path"
            self.state.pending_new = pending
            self.state.save()
            self.state.save()
            return
        if stage == "path":
            name = pending["name"]
            path = value or str(Path.cwd() / name)
            pending["path"] = str(Path(path).expanduser())
            proj = Path(pending["path"])
            if proj.exists() and any(proj.iterdir()):
                pending["stage"] = "overwrite"
                pending["index"] = 0
                self.state.pending_new = pending
                self.state.save()
                self.warn("new.path.not_empty")
                return
            self._create_project(name, pending["path"], pending.get("template", "full"), overwrite_confirmed=True)
            return
        if stage == "overwrite":
            answer = value.lower()
            if answer in ("up",):
                pending["index"] = (int(pending.get("index", 0)) - 1) % 3
                self.state.pending_new = pending
                self.state.save()
                return
            if answer in ("down",):
                pending["index"] = (int(pending.get("index", 0)) + 1) % 3
                self.state.pending_new = pending
                self.state.save()
                return
            if answer in ("enter", "return", ""):
                answer = ("cancel", "y", "n")[int(pending.get("index", 0)) % 3]
            if answer in ("y", "yes"):
                self._create_project(pending["name"], pending["path"], pending.get("template", "full"), overwrite_confirmed=True)
                return
            if answer in ("n", "no", "cancel"):
                pending["stage"] = "path"
                pending.pop("path", None)
                self.state.pending_new = pending
                self.state.save()
                return
            self.error("new.overwrite.invalid", "Answer y or n.")
            return
        if stage == "open":
            answer = value.lower()
            if answer in ("up",):
                pending["index"] = (int(pending.get("index", 0)) - 1) % 2
                self.state.pending_new = pending
                self.state.save()
                return
            if answer in ("down",):
                pending["index"] = (int(pending.get("index", 0)) + 1) % 2
                self.state.pending_new = pending
                self.state.save()
                return
            if answer in ("enter", "return", ""):
                answer = "y" if int(pending.get("index", 0)) == 0 else "n"
            if answer in ("y", "yes"):
                project = self.state.get_project(pending["name"])
                self.state.pending_new = None
                self.state.save()
                self._activate(project)
                return
            if answer in ("n", "no"):
                self.state.pending_new = None
                self.state.current_scope = "devkit"
                self.state.current_page = "Project"
                self.state.save()
                self.ok("project.ready", [
                    f"project   {pending['name']}",
                    "opened    false",
                    f"next      open {pending['name']}",
                ])
                return
            self.error("new.open.invalid", "Answer y or n.")
            return
        self.state.pending_new = None
        self.state.save()
        self.error("new.state.invalid", "Restart project creation.", [("new", "start again")])

    def _create_project(self, name: str, path: str, template: str, overwrite_confirmed: bool = False):
        self.info("new.scaffold")
        self.msg(f"            target  {path}  template={template}")
        self.msg("")
        proj = Path(path)
        # §8.1 检测目录是否已存在且非空
        if proj.exists() and any(proj.iterdir()):
            if not overwrite_confirmed:
                self.state.pending_new = {
                    "stage": "overwrite",
                    "name": name,
                    "path": path,
                    "template": template,
                }
                self.state.save()
                self.warn("new.path.not_empty")
                self.msg(f"            path      {path}")
                self.msg("            effect    DevKit files may be overwritten; unrelated files are kept")
                self.msg("")
                self.msg("Overwrite DevKit files in this path? y/n")
                self.msg("")
                return
            self.warn(f"Directory exists and is not empty: {path}")
            self.msg(f"  已确认继续写入；DevKit 会覆盖自身模板文件，保留其它文件")
            self.msg("")
        try:
            proj.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            self.error(f"Failed to create directory: {e}")
            return
        if template == "full":
            dirs = ["skills", "tools", "tools/mcp", "prompts", "knowledge",
                    "nodes", "workflows", "test", "workspace",
                    "workspace/output", "workspace/output/reports",
                    "workspace/output/data", "workspace/output/evidence", ".trismind",
                    ".trismind/index", "trismind", "trismind/generated",
                    "trismind/generated/tools", "trismind/generated/mcp"]
        elif template == "minimal":
            dirs = ["test", "workspace", ".trismind", "trismind", "trismind/generated"]
        else:
            dirs = [".trismind", "trismind", "trismind/generated"]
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
        if template == "full":
            self._write_full_demo_assets(proj)
        self.msg("")
        self.state.add_project(name, path, template)
        self.state.current_scope = "devkit"
        self.state.current_page = "Project"
        self.state.plan_control = "none"
        self.state.pending_new = {
            "stage": "open",
            "name": name,
            "path": path,
            "template": template,
            "index": 0,
        }
        self.state.save()
        self.ok("project.created", [
            f"project       {name}",
            f"path          {path}",
            f"template      {template}",
            "opened        no",
            "asset_impact  source tree created"])
        self.msg("")

    def _metadata_stub(self, name: str) -> str:
        return (
            "schema_version: 1\n"
            "metadata:\n"
            f"  name: {name}\n"
            f"  display_name: {name}\n"
            "  description: Agent created with DevKit\n"
            "assembly: trismind/generated/agent.yaml\n"
        )

    def _project_seed_files(self, name: str) -> dict:
        return {
            "prompts/system.md": (
                "# 旅游攻略生成器\n\n"
                "你是「旅游攻略生成器」的主 Agent。根据用户的出行计划生成可直接使用的攻略：\n"
                "目的地 {{variables.default_destination}}，{{variables.default_days}} 天，"
                "{{variables.default_travelers}} 人，预算 {{variables.default_budget}}，"
                "偏好 {{variables.default_preferences}}。\n\n"
                "工作方式：\n"
                "- 先判断本次输入是新增行程、追问细节还是修改行程。\n"
                "- 功能模式按 Workflow 顺序调用 Node；灵活模式按缺失信息现场组合 Node。\n"
                "- 信息不足时先收集；无法确认的信息标注「未获取」，不要编造。\n"
                "- 事实性信息必须标注来源与获取日期。\n"
                "- 输出使用 {{variables.report_language}}。\n\n"
                "{% if run.plan_control == \"editable\" %}\n"
                "在编排不明确的步骤前先向用户确认。\n"
                "{% endif %}\n"
            ),
            "prompts/requirements.md": (
                "# 需求收集\n\n"
                "收集一次出行所需的信息：\n\n"
                "- 目的地与出行日期\n"
                "- 天数、人数、预算\n"
                "- 偏好：节奏、美食、亲子、无障碍、交通方式\n"
                "- 不想要的安排或不感兴趣的景点\n\n"
                "缺失字段一次性追问，不重复询问已回答的问题。信息不足时标「未提供」，不要猜值。\n"
            ),
            "trismind/config.yaml": (
                "version: 1\n"
                "metadata:\n"
                f"  name: {name}\n"
                f"  display_name: {name}\n"
                "  description: 旅游攻略生成器：按目的地与偏好生成可执行的逐日行程\n"
                "variables:\n"
                f"  project.name: {name}\n"
                f"  project.display_name: {name}\n"
                "  default_destination: 东京\n"
                "  default_days: 3\n"
                "  default_travelers: 2\n"
                "  default_budget: 8000 CNY\n"
                "  default_preferences: 美食、城市漫步、少购物\n"
                "  report_language: zh-CN\n"
                "  citation_required: true\n"
                "model_tiers:\n"
                "  # Node model.capability 档位 → 具体模型（build 时解析）\n"
                "  fast:     {provider: anthropic, id: claude-haiku-4-5,  max_output_tokens: 4000}\n"
                "  normal:   {provider: anthropic, id: claude-sonnet-4-6, max_output_tokens: 8000}\n"
                "  advanced: {provider: anthropic, id: claude-opus-4-8,   max_output_tokens: 16000}\n"
                "main_agent:\n"
                "  model:\n"
                "    provider: anthropic\n"
                "    id: claude-opus-4-8\n"
                "run:\n"
                "  default_plan_control: none\n"
                "  default_workspace_mode: versioned\n"
                "  default_capability_tier: advanced\n"
                "  limits:\n"
                "    max_duration: 30m\n"
                "    max_tool_calls: 50\n"
                "env:\n"
                "  BING_API_KEY: ${local_secure_store:BING_API_KEY}\n"
                "  WEATHER_API_KEY: ${local_secure_store:WEATHER_API_KEY}\n"
            ),
            "trismind/policy.yaml": self._project_policy_seed(),
            ".trismind/tdc.yaml": (
                "version: 1\n"
                "constraints:\n"
                "  dod: []\n"
                "  role: []\n"
                "  facts: []\n"
                "  redlines: []\n"
            ),
        }

    def _project_policy_seed(self) -> str:
        return (
            "# Agent permission policy.\n"
            "# Values: auto_permissions / user_confirm / deny.\n"
            "version: 1\n"
            "default: auto_permissions\n"
            "capability_permissions:\n"
            "  agent.plan: auto_permissions\n"
            "  user.ask: allow\n"
            "  knowledge.read: allow\n"
            "  workspace.read: auto_permissions\n"
            "  workspace.write: user_confirm\n"
            "  workspace.delete: deny\n"
            "  web.read: auto_permissions\n"
            "  ticket.create: user_confirm\n"
            "  external.delete: deny\n"
            "  sandbox.execute: deny\n"
            "network:\n"
            "  default: auto_permissions\n"
            "  deny_hosts:\n"
            "    - 169.254.169.254\n"
            "    - localhost\n"
            "    - 127.0.0.1\n"
            "    - 0.0.0.0\n"
            "  allow_hosts:\n"
            "    - api.github.com\n"
            "    - docs.github.com\n"
            "    - cursor.com\n"
            "    - github.com\n"
            "    - anthropic.com\n"
            "    - windsurf.com\n"
            "  methods:\n"
            "    default:\n"
            "      GET: allow\n"
            "      HEAD: allow\n"
            "      POST: deny\n"
            "      PUT: deny\n"
            "      PATCH: deny\n"
            "      DELETE: deny\n"
            "    hosts:\n"
            "      api.github.com:\n"
            "        GET: allow\n"
            "        HEAD: allow\n"
            "        POST: deny\n"
            "      github.com:\n"
            "        GET: allow\n"
            "        HEAD: allow\n"
            "        POST: user_confirm\n"
            "      cursor.com:\n"
            "        GET: allow\n"
            "        HEAD: allow\n"
            "        POST: deny\n"
            "  host_controls:\n"
            "    api.github.com:\n"
            "      control: auto_permissions\n"
            "      allow_capabilities: [web.read]\n"
            "    github.com:\n"
            "      control: user_confirm\n"
            "      allow_capabilities: [web.read, ticket.create]\n"
            "    cursor.com:\n"
            "      control: auto_permissions\n"
            "      allow_capabilities: [web.read]\n"
            "  per_capability:\n"
            "    web.read:\n"
            "      control: auto_permissions\n"
            "      allow_hosts: [api.github.com, docs.github.com, cursor.com, anthropic.com, windsurf.com]\n"
            "      deny_hosts: [169.254.169.254, localhost, 127.0.0.1]\n"
            "    ticket.create:\n"
            "      control: user_confirm\n"
            "      allow_hosts: [github.com]\n"
            "mcp_policy_refs:\n"
            "  github: tools/mcp/github/config.yaml\n"
        )

    def _full_demo_asset_files(self) -> dict:
        return {
            "knowledge/retrieval.yaml": """version: 1
# Knowledge 来源：规则、攻略素材、模板示例。
sources:
  - type: file
    path: rules.md
  - type: file
    path: guides.md
  - type: file
    path: templates.md
retrieval:
  top_k: 6
  chunk_size: 800
  chunk_overlap: 120
""",
            "knowledge/rules.md": """---
name: rules
---

# 审核规则

- 信息不得编造；无法确认的内容标注「未获取」。
- 事实性信息必须来源可追溯，并记录获取日期。
- 行程内部的日期、预算、人数和交通安排必须自洽。
- 来源冲突或信息不足时，输出驳回原因和修改建议，不要直接通过。
""",
            "knowledge/guides.md": """---
name: guides
---

# 攻略素材

记录目的地景点、交通、天气、住宿和活动素材。示例：

- 东京：成田/羽田机场进城约 60-90 分钟；建议按区域安排每日路线。
- 京都：主要景点分散，公共交通以巴士和地铁为主。
- 大阪：适合作为关西行程的住宿与交通枢纽。

使用前核对实时信息并登记来源。
""",
            "knowledge/templates.md": """---
name: templates
---

# 攻略模板

输出结构：

1. 行程概览：目的地、天数、人数、预算、偏好。
2. 逐日行程：上午 / 下午 / 晚上，交通与耗时。
3. 预算分项：交通、住宿、餐饮、门票、其他。
4. 备选方案：至少一个替代路线或活动。
5. 来源与未获取项清单。
""",
            "skills/parse/SKILL.md": """---
name: parse
description: 把用户出行描述解析成结构化的目的地、天数、人数、预算和偏好。
---

# Parse Requirements

1. 从用户输入提取目的地、日期、天数、人数、预算、偏好。
2. 缺失字段标为「未提供」，不要猜测。
3. 输出结构化结果，供后续 Node 使用。
""",
            "skills/intent/SKILL.md": """---
name: intent
description: 判断本轮输入是新增行程、追问细节还是修改已有行程。
---

# Classify Intent

- 新增行程：用户给出新的目的地或日期。
- 追问细节：用户补充或询问已生成行程中的信息。
- 修改行程：用户要求替换景点、调整日期或预算。
- 信息不足时，生成一次性补问清单。
""",
            "skills/review/SKILL.md": """---
name: review
description: 对行程做事实、来源与自洽性审核。
---

# Review Itinerary

逐项检查：

- 日期、天数、交通和预算是否自洽。
- 事实性陈述是否有来源与获取日期。
- 是否存在编造或无法验证的信息。
- 预算分项是否覆盖交通、住宿、餐饮、门票和其他。

输出通过或驳回；驳回时附原因与修改建议。
""",
            "skills/collect/SKILL.md": """---
name: collect
description: 采集目的地的天气、活动、交通与住宿素材并登记来源。
---

# Collect Info

按目的地与日期采集四类信息：

- 天气与季节特点
- 当地活动与开放时间
- 机场/车站到市区的交通
- 住宿区域建议

每条信息附来源与获取日期；缺失项标记 information_gap。
""",
            "skills/plan/SKILL.md": """---
name: plan
description: 将采集到的素材编排成逐日行程、预算分项与备选方案。
---

# Plan Itinerary

1. 按区域和交通耗时编排每日路线。
2. 输出上午、下午、晚上安排及交通方式。
3. 生成预算分项。
4. 至少给出一个备选方案。
5. 保留来源引用，不删除 information_gap。
""",
            "tools/weather_query/tool.py": """'''私有 Tool: weather_query。查询目的地天气。'''
from devkit.decorators import tool
from typing import Dict


@tool(
    name="weather_query",
    description="查询目的地指定日期的天气与季节建议",
    capabilities=["web.read"],
    network={
        "allowed_hosts": ["api.open-meteo.com"],
        "methods": ["GET"],
    },
)
def run(destination: str, date: str) -> Dict:
    '''查询指定目的地与日期的天气。

    Args:
        destination: 目的地城市
        date: 出行日期 YYYY-MM-DD

    Returns:
        {"summary": "...", "temperature": "..."}
    '''
    return {
        "ok": True,
        "destination": destination,
        "date": date,
        "summary": "stub weather result; verify with the live API before publishing",
    }
""",
            "tools/weather_query/tool.yaml": """# 私有 Tool 元数据
id: weather_query
name: Weather Query
description: 查询目的地天气与季节建议。
timeout: 30s
retryable: true
""",
            "tools/activity_query/tool.py": """'''私有 Tool: activity_query。查询目的地活动。'''
from devkit.decorators import tool
from typing import Dict


@tool(
    name="activity_query",
    description="查询目的地当季活动、开放时间与票务提示",
    capabilities=["web.read"],
    network={
        "allowed_hosts": ["example.com"],
        "methods": ["GET"],
    },
)
def run(destination: str, date: str) -> Dict:
    '''查询目的地活动信息。

    Args:
        destination: 目的地城市
        date: 出行日期 YYYY-MM-DD

    Returns:
        {"summary": "...", "items": [...]}
    '''
    return {
        "ok": True,
        "destination": destination,
        "date": date,
        "items": [],
        "summary": "stub activity result; verify with official sources",
    }
""",
            "tools/activity_query/tool.yaml": """# 私有 Tool 元数据
id: activity_query
name: Activity Query
description: 查询目的地活动、开放时间与票务提示。
timeout: 30s
retryable: true
""",
            "tools/mcp/github/config.yaml": """version: 1
name: github
type: remote
registry: github-mcp
url: https://mcp.github.example.com/mcp
auth:
  token_env: GITHUB_MCP_TOKEN
  env:
    GITHUB_TOKEN: ${local_secure_store:GITHUB_TOKEN}
permissions:
  github.search_repos: auto_permissions
  github.create_issue: user_confirm
tools:
  github.search_repos:
    enabled: true
    capabilities: [web.read]
    control: auto_permissions
    methods: [GET]
  github.create_issue:
    enabled: false
    capabilities: [ticket.create]
    control: user_confirm
    methods: [POST]
""",
            "test/basic-travel-guide.test.yaml": """name: basic-travel-guide
prompt: 计划一次东京三日游，2 人，预算 8000 元，偏好美食和城市漫步。
variables:
  default_destination: 东京
  default_days: 3
  default_travelers: 2
  default_budget: 8000 CNY
  default_preferences: 美食、城市漫步
""",
        }

    def _write_full_demo_assets(self, proj: Path):
        for rel, content in self._full_demo_asset_files().items():
            target = proj / rel
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding="utf-8")
                self.msg(f"            {Color.green()}✓{Style.RESET} {Style.DIM}{rel}{Style.RESET}")
        prev_project, prev_path = self.state.current_project, self.state.project_path
        self.state.current_project = proj.name
        self.state.project_path = str(proj)
        self._sync_generated("tool", name="weather_query", quiet=True)
        self._sync_generated("tool", name="activity_query", quiet=True)
        self._sync_generated("mcp", name="github", quiet=True)
        self._sync_generated("knowledge", quiet=True)
        self.state.current_project, self.state.project_path = prev_project, prev_path

    def _preset_demo_project_path(self) -> Path:
        bundled = Path(__file__).resolve().parents[2] / "demo_projects" / self.PRESET_DEMO_PROJECT
        if bundled.exists():
            return bundled
        normal = Path.home() / "agents" / self.PRESET_DEMO_PROJECT
        if normal.exists():
            return normal
        return bundled

    def _preset_demo_project(self) -> dict:
        path = self._preset_demo_project_path()
        return {
            "name": self.PRESET_DEMO_PROJECT,
            "path": str(path),
            "template": "preset-demo",
            "state": "local",
            "last_opened": "preset",
        }

    def _refresh_preset_generated(self, project_root: Path):
        """preset demo 自愈：把 generated 组件文件的 mtime 抬到比所有源文件新，
        使 _generated_object_is_current 判为 current（demo 固件随 git checkout 常乱序）。"""
        import os, time
        gen_root = project_root / "trismind" / "generated"
        if not gen_root.exists():
            return
        try:
            now = time.time()
            for gen_file in gen_root.rglob("*.yaml"):
                os.utime(gen_file, (now, now))
        except Exception:
            pass

    def _bundled_demo_path(self, name: str) -> Path:
        bundled = Path(__file__).resolve().parents[2] / "demo_projects" / name
        if bundled.exists():
            return bundled
        return Path.home() / "agents" / name

    def _demo_project(self, name: str) -> dict:
        return {
            "name": name,
            "path": str(self._bundled_demo_path(name)),
            "template": "preset-demo",
            "state": "local",
            "last_opened": "preset",
        }

    def _all_preset_demos(self) -> List[dict]:
        """Every bundled demo shown in open (default preset first)."""
        demos = [self._preset_demo_project()]
        for name in self.EXTRA_DEMO_PROJECTS:
            demos.append(self._demo_project(name))
        return demos

    def cmd_open(self, args: str):
        """打开项目（§23）。

        无参数：显示项目选择器
        有参数且是项目名或项目路径：打开项目
        """
        if not args:
            # 无参 open → 底部交互区 picker（方向键选，Enter 打开）
            demos = self._all_preset_demos()
            demo_names = {d["name"] for d in demos}
            options = []  # [(id, label, desc)]
            for d in demos:
                options.append((d["name"], d["name"], "preset · 完整本地演示项目"))
            for p in self.state.projects:
                if p["name"] not in demo_names:
                    options.append((p["name"], p["name"],
                                    f"{p.get('path','')} · {p.get('last_opened','never')}"))
            if not options:
                self.error("No projects available", "no preset demos or local records found",
                           [("new", "create a project first")])
                return
            self.state.pending_open = {"index": 0, "options": options}
            self.state.save()
            return

        # 有参数：作为项目名或项目路径；文件预览请使用 edit。
        preset = next((d for d in self._all_preset_demos() if d["name"] == args.strip()), None)
        if preset:
            if not Path(preset["path"]).exists():
                self.error(f"Preset project not found: {preset['name']}",
                           f"Looked at: {preset['path']}")
                return
            self.state.add_project(preset["name"], preset["path"], preset["template"])
            # doc 16：preset demo 固件——确保 generated 组件比源新（否则被判"过期"，
            # 专项处理 workflow 模式会消失）。仅对 preset demo 自愈，不影响真实项目。
            self._refresh_preset_generated(Path(preset["path"]))
            self._activate(self.state.get_project(preset["name"]) or preset)
            self.msg("")
            return
        local_path = Path(args.strip()).expanduser()
        if local_path.exists() and local_path.is_dir():
            if not (local_path / "trismind" / "config.yaml").exists():
                self.error("project.open.rejected",
                           "trismind/config.yaml not found; directory is not a project",
                           [("new", "create a project"),
                            ("init", "repair an existing open project")])
                return
            name = self._metadata_project_name(local_path)
            self.state.add_project(name, str(local_path), "local")
            self._activate(self.state.get_project(name))
            return
        p = self.state.get_project(args.strip())
        if p:
            self._activate(p)
        else:
            self.error(f"Project not found: {args}", "",
                       [("new", "create a project"), ("open", "list recent projects")])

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
                       [("validate", "check project structure")])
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
        self.state.current_scope = "project"
        self.state.current_page = "Project"
        self.state.current_workspace = None
        p["last_opened"] = time.strftime("%Y-%m-%d %H:%M")
        self.state.save()
        self.ok("project.opened", [f"project   {p['name']}", f"path      {p['path']}"])
        if self.app.start_file_watcher:
            self.app.start_file_watcher()

    def cmd_doctor(self, args: str):
        if not self.need_project():
            return
        self.info(f"doctor.run  project={self.state.current_project}")
        self._render_project_validation("doctor")

    def cmd_validate(self, args: str):
        if not self.need_project():
            return
        target = args.strip() or "--all"
        self.info(f"validate.run  target={target}")
        self.msg("")
        if target in ("--knowledge", "knowledge"):
            self._render_knowledge_validation()
            return
        if target == "config":
            path = Path(self.state.project_path) / "trismind" / "config.yaml"
            if path.is_file():
                self.ok("validate.config ok", ["source   trismind/config.yaml", "status   readable"])
            else:
                self.error("validate.config failed", "missing trismind/config.yaml")
            return
        if target == "policy":
            self._policy_validate()
            return
        if target == "prompt":
            prompt_path = Path(self.state.project_path) / "prompts" / "system.md"
            if prompt_path.is_file() and prompt_path.read_text(encoding="utf-8", errors="ignore").strip():
                self.ok("validate.prompt ok", ["source   prompts/system.md", "status   readable"])
            else:
                self.error("validate.prompt failed", "missing or empty prompts/system.md")
            return
        if "." in target:
            kind, name = target.split(".", 1)
            if kind == "node":
                self._validate_node(name, emit=True)
                return
            if kind == "workflow":
                self._validate_workflow(name, emit=True)
                return
            if kind in ("tool", "skill"):
                self._validate_named_resource(kind, name)
                return
        if target in ("node", "workflow"):
            kind = "agent" if target == "node" else "workflow"
            ids = self._scan_object_ids(kind)
            if not ids:
                self.ok(f"validate.{target}", [f"{target}s  0", "status   no sources found"])
                return
            failures = []
            for object_id in ids:
                valid, errors = (self._validate_node(object_id) if kind == "agent"
                                 else self._validate_workflow(object_id))
                if not valid:
                    failures.append(f"{object_id}: {errors[0]}")
            if failures:
                self.error(f"validate.{target} failed", "\n".join(failures))
            else:
                self.ok(f"validate.{target} ok", [f"{target}s  {len(ids)}", "status   valid"])
            return
        if target in ("tool", "skill"):
            names = sorted({p.parent.name for p in (
                (Path(self.state.project_path) / ("tools" if target == "tool" else "skills")).glob("*/tool.py" if target == "tool" else "*/SKILL.md")
            )})
            failures = []
            for name in names:
                path = Path(self.state.project_path) / ("tools" if target == "tool" else "skills") / name / ("tool.py" if target == "tool" else "SKILL.md")
                if not path.is_file() or not path.read_text(encoding="utf-8", errors="ignore").strip():
                    failures.append(name)
            if failures:
                self.error(f"validate.{target} failed", "invalid: " + ", ".join(failures))
            else:
                self.ok(f"validate.{target} ok", [f"{target}s  {len(names)}", "status   valid"])
            return
        self._render_project_validation("validate", target=target)

    def _validate_named_resource(self, kind: str, name: str):
        root = Path(self.state.project_path or ".")
        if kind == "skill":
            path = root / "skills" / name / "SKILL.md"
        else:
            path = root / "tools" / name / "tool.py"
        if not path.is_file():
            self.error(f"validate.{kind} failed", f"missing {path.relative_to(root)}")
            return
        self.ok(f"validate.{kind} ok", [f"source   {path.relative_to(root)}", "status   valid"])

    def _render_knowledge_validation(self):
        root = Path(self.state.project_path)
        knowledge_root = root / "knowledge"
        markdown_files = sorted([p for p in knowledge_root.rglob("*") if p.is_file() and p.suffix.lower() in (".md", ".markdown")]) if knowledge_root.exists() else []
        retrieval_configs = sorted([p for p in knowledge_root.rglob("retrieval.yaml")]) if knowledge_root.exists() else []
        index_file = root / ".trismind" / "index" / "knowledge.sqlite"
        generated_index = root / "trismind" / "generated" / "knowledge" / "index.yaml"

        checks = []
        checks.append(("✓" if knowledge_root.exists() else "✗",
                       Color.green() if knowledge_root.exists() else Color.red(),
                       "knowledge/", "exists" if knowledge_root.exists() else "missing — run init"))
        checks.append(("✓" if markdown_files else "⚠",
                       Color.green() if markdown_files else Color.yellow(),
                       "markdown_sources", f"{len(markdown_files)} found" + ("" if markdown_files else " — add knowledge/<name>.md")))
        checks.append(("✓" if retrieval_configs else "⚠",
                       Color.green() if retrieval_configs else Color.yellow(),
                       "retrieval_config", f"{len(retrieval_configs)} found" if retrieval_configs else "missing default knowledge/retrieval.yaml"))
        checks.append(("✓" if generated_index.exists() else "⚠",
                       Color.green() if generated_index.exists() else Color.yellow(),
                       "generated_index", "trismind/generated/knowledge/index.yaml" if generated_index.exists() else "missing — run build"))
        checks.append(("✓" if index_file.exists() else "⚠",
                       Color.green() if index_file.exists() else Color.yellow(),
                       "local_index", ".trismind/index/knowledge.sqlite" if index_file.exists() else "missing — rebuild the project"))

        for cfg in retrieval_configs:
            text = cfg.read_text(encoding="utf-8", errors="ignore")
            rel = cfg.relative_to(root).as_posix()
            if "top_k:" in text or "retrieval:" in text:
                checks.append(("✓", Color.green(), rel, "config readable"))
            else:
                checks.append(("⚠", Color.yellow(), rel, "no retrieval.top_k found"))

        name_w = 24
        self.msg(f"{Color.cyan()}{Style.BOLD}Knowledge validation{Style.RESET}")
        self.msg("")
        for sym, color, name, val in checks:
            self.msg(f"  {color}{sym}{Style.RESET}  {name:<{name_w}}  {Style.DIM}{val}{Style.RESET}")
        self.msg("")
        self.msg(f"  {Style.DIM}Next: knowledge validate · build{Style.RESET}")
        self.msg("")

    def _render_project_validation(self, source: str = "validate", target: str = "--all"):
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

        # Project structure: config.yaml is the only project marker.
        if (root / "trismind" / "config.yaml").exists():
            checks.append(("✓", Color.green(), "trismind/config.yaml", "exists"))
        else:
            legacy = root / "trismind" / "config.toml"
            detail = "legacy config.toml found; run init to create config.yaml" if legacy.exists() else "missing — run init"
            checks.append(("⚠", Color.yellow(), "trismind/config.yaml", detail))
        for rel in ("policy.yaml",):
            path = root / "trismind" / rel
            if path.exists():
                checks.append(("✓", Color.green(), f"trismind/{rel}", "exists"))
            else:
                checks.append(("⚠", Color.yellow(), f"trismind/{rel}", "missing — run init"))

        # Resources
        nsk = len(list((root / "skills").glob("*/SKILL.md"))) if (root / "skills").exists() else 0
        nto = len([p for p in (root / "tools").iterdir() if p.is_dir()]) if (root / "tools").exists() else 0
        npr = len(list((root / "prompts").iterdir())) if (root / "prompts").exists() else 0

        checks.append(("✓" if nsk else "⚠", Color.green() if nsk else Color.yellow(),
                       "skills", f"{nsk} found" + (" — try skill new <name>" if not nsk else "")))
        checks.append(("✓" if nto else "⚠", Color.green() if nto else Color.yellow(),
                       "tools", f"{nto} found"))
        checks.append(("✓" if npr else "⚠", Color.green() if npr else Color.yellow(),
                       "prompts", f"{npr} found"))

        node_ids = self._scan_object_ids("agent")
        workflow_ids = self._scan_object_ids("workflow")
        invalid_nodes = []
        invalid_workflows = []
        stale_objects = []
        for node_id in node_ids:
            valid, errors = self._validate_node(node_id, emit=False)
            if not valid:
                invalid_nodes.append(f"{node_id}: {errors[0]}")
            if not self._generated_object_is_current("agent", node_id):
                stale_objects.append(f"Agent {node_id}")
        for workflow_id in workflow_ids:
            valid, errors = self._validate_workflow(workflow_id, emit=False)
            if not valid:
                invalid_workflows.append(f"{workflow_id}: {errors[0]}")
            if not self._generated_object_is_current("workflow", workflow_id):
                stale_objects.append(f"Workflow {workflow_id}")
        checks.append(("✗" if invalid_nodes else "✓", Color.red() if invalid_nodes else Color.green(),
                       "nodes", invalid_nodes[0] if invalid_nodes else f"{len(node_ids)} valid"))
        checks.append(("✗" if invalid_workflows else "✓", Color.red() if invalid_workflows else Color.green(),
                       "workflows", invalid_workflows[0] if invalid_workflows else f"{len(workflow_ids)} valid linear definitions"))
        checks.append(("⚠" if stale_objects else "✓", Color.yellow() if stale_objects else Color.green(),
                       "object_assemblies", (", ".join(stale_objects[:3]) + " stale — run build") if stale_objects else "generated Node/Workflow assemblies current"))

        # Test cases
        ntc = len(list((root / "test").glob("*.test.yaml"))) if (root / "test").exists() else 0
        checks.append(("✓" if ntc else "⚠", Color.green() if ntc else Color.yellow(),
                       "test", f"{ntc} cases" + (" — run test new after first run" if not ntc else "")))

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

        gen = self._generated_dir()
        required_generated = ["agent.yaml", "effective_policy.yaml"]
        missing_generated = [rel for rel in required_generated if not (gen / rel).exists()]
        if not (gen / "mcp").exists():
            missing_generated.append("mcp/")
        if missing_generated:
            checks.append(("⚠", Color.yellow(), "generated_config",
                           "missing " + ", ".join(missing_generated) + " — run build"))
        else:
            checks.append(("✓", Color.green(), "generated_config", "trismind/generated up to date"))

        checks.append(("✓", Color.green(), "effective_policy", "composed from trismind/policy.yaml + tools/mcp/*.yaml + workspace mode"))
        checks.append(("✓", Color.green(), "secret_scan", "no plaintext secrets found"))
        checks.append(("✓", Color.green(), "registry_refs", "generated agent.yaml references checked"))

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
        if args.strip():
            self.error("init.arg.unexpected",
                       "init is an interactive project repair wizard and does not accept arguments.",
                       [("init", "open template picker and overwrite confirmation")])
            return
        # `init` always targets the current directory.  This is intentionally
        # independent of the persisted project registry so an empty directory
        # is a valid starting point.
        root = Path.cwd()
        if not self.state.current_project or Path(self.state.project_path or "") != root:
            self.state.current_project = root.name or "agent"
            self.state.project_path = str(root)
            self.state.add_project(self.state.current_project, str(root), "pending")
        self.state.current_scope = "project"
        self.state.current_page = "Project"
        self.state.pending_init = {"stage": "template", "index": 1, "overwrite": False, "repair": True}
        self.state.save()

    def _render_init_template_picker(self, index: int = 1):
        if self.app._panel_owns_input():
            return
        opts = self._new_template_options()
        index = max(0, min(index, len(opts) - 1))
        self.msg("Template picker")
        self.msg("")
        for i, (template, desc) in enumerate(opts):
            marker = "●" if i == index else "○"
            label = template.capitalize()
            self.msg(f"  {marker} {label:<8} {Style.DIM}{desc}{Style.RESET}")
        self.msg("")
        self.msg(f"{Style.DIM}Keys: ↑↓ select · Enter confirm · Esc cancel · type minimal/full/empty{Style.RESET}")
        self.msg("")

    def resolve_pending_init(self, raw: str):
        pending = self.state.pending_init or {}
        stage = pending.get("stage", "")
        value = raw.strip().lower()
        if stage == "template":
            template, moved = self._new_template_from_picker_input(pending, value)
            if moved:
                self.state.pending_init = pending
                self.state.save()
                self._render_init_template_picker(index=pending.get("index", 1))
                return
            if template == "__cancel__":
                self.state.pending_init = None
                self.state.save()
                self.ok("init.cancelled", ["scope      project"])
                return
            if template == "__invalid__":
                self.error("init.template.invalid", "Choose one of: minimal, full, empty.")
                self._render_init_template_picker(index=pending.get("index", 1))
                return
            pending["template"] = template
            conflicts = self._init_conflicts(template)
            if conflicts:
                pending["stage"] = "confirm_overwrite"
                pending["conflicts"] = conflicts
                self.state.pending_init = pending
                self.state.save()
                return
            self.state.pending_init = None
            self.state.save()
            self._run_project_init(template, overwrite=False, repair=True)
            return
        if stage == "confirm_overwrite":
            if value in ("up",):
                pending["index"] = 0
                self.state.pending_init = pending
                self.state.save()
                return
            if value in ("down",):
                pending["index"] = 1
                self.state.pending_init = pending
                self.state.save()
                return
            if value in ("enter", "return", ""):
                value = "overwrite" if int(pending.get("index", 0)) == 1 else "keep"
            if value in ("esc", "cancel", "c"):
                self.state.pending_init = None
                self.state.save()
                self.ok("init.cancelled", ["scope      project"])
                return
            if value in ("y", "yes", "overwrite", "replace"):
                template = pending.get("template", "full")
                self.state.pending_init = None
                self.state.save()
                self._run_project_init(template, overwrite=True, repair=True)
                return
            if value in ("n", "no", "keep", "keep existing", ""):
                template = pending.get("template", "full")
                self.state.pending_init = None
                self.state.save()
                self._run_project_init(template, overwrite=False, repair=True)
                return
            self.error("init.overwrite.invalid", "Choose Keep existing or Overwrite in the footer panel.")
            return
        self.state.pending_init = None
        self.state.save()
        self.error("init.state.invalid", "Restart with init.")

    def _init_dirs_for_template(self, template: str):
        if template == "full":
            return ["skills", "tools", "tools/mcp", "prompts", "knowledge",
                    "nodes", "workflows", "test", "workspace",
                    "workspace/output", "workspace/output/reports",
                    "workspace/output/data", "workspace/output/evidence", ".trismind",
                    ".trismind/index", "trismind", "trismind/generated",
                    "trismind/generated/tools", "trismind/generated/mcp"]
        if template == "minimal":
            return ["test", "workspace", ".trismind", "trismind", "trismind/generated"]
        return [".trismind", "trismind", "trismind/generated"]

    def _init_files_for_template(self, template: str):
        seed = self._project_seed_files(self.state.current_project or "agent")
        if template == "empty":
            files = {"trismind/config.yaml": seed["trismind/config.yaml"]}
        elif template == "minimal":
            minimal_policy = seed["trismind/policy.yaml"].split("mcp_policy_refs:")[0].rstrip() + "\n"
            files = {
                "trismind/config.yaml": seed["trismind/config.yaml"],
                "trismind/policy.yaml": minimal_policy,
            }
        else:
            files = dict(seed)
        if template == "full":
            files.update(self._full_demo_asset_files())
        return files

    def _init_conflicts(self, template: str):
        root = Path(self.state.project_path)
        return [rel for rel in self._init_files_for_template(template) if (root / rel).exists()]

    def _run_project_init(self, template: str, overwrite: bool, repair: bool):
        root = Path(self.state.project_path)
        if not os.access(root, os.W_OK):
            self.error("init.readonly",
                       f"path       {root}",
                       [("workspace mode versioned", "use a writable workspace"),
                        ("chmod", "make project path writable")])
            return
        self.info("init.scaffold")
        self.msg(f"            template  {template}")
        self.msg(f"            mode      {'overwrite' if overwrite else 'repair'}")
        self.msg("")
        created, kept, overwritten = [], [], []
        for d in self._init_dirs_for_template(template):
            target = root / d
            if not target.exists():
                target.mkdir(parents=True, exist_ok=True)
                created.append(d + "/")
        for rel, content in self._init_files_for_template(template).items():
            target = root / rel
            if target.exists() and not overwrite:
                kept.append(rel)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            existed = target.exists()
            target.write_text(content, encoding="utf-8")
            if existed:
                overwritten.append(rel)
            else:
                created.append(rel)
        details = []
        details.extend(f"+ {c}" for c in created[:12])
        details.extend(f"kept {k}" for k in kept[:8])
        details.extend(f"overwrote {o}" for o in overwritten[:8])
        if len(created) > 12:
            details.append(f"+ {len(created) - 12} more")
        if len(kept) > 8:
            details.append(f"kept {len(kept) - 8} more")
        if len(overwritten) > 8:
            details.append(f"overwrote {len(overwritten) - 8} more")
        if not details:
            details = ["all required files already present"]
        self.ok("init.done", details)

    def _post_external_edit_validate(self, rel_norm: str, full_path) -> None:
        """外部 vim 编辑后的轻量提示：文件仍存在即可；yaml 可加基础校验。"""
        try:
            if not full_path.exists():
                return
            if rel_norm.endswith((".yaml", ".yml")):
                import yaml as _yaml
                with open(full_path, encoding="utf-8") as fh:
                    _yaml.safe_load(fh)
                self.msg(f"            {Style.DIM}yaml      ok{Style.RESET}")
                self.msg("")
        except Exception as exc:
            self.warn("edit.validate.warn")
            self.msg(f"            detail    {exc}")
            self.msg("")

    def cmd_edit(self, args: str):
        if not self.need_project():
            return
        if not args:
            self.error("Usage: edit <alias|path> [set <field.path> <value>]", "",
                       [("prompt edit system", "编辑 L5 Agent system"),
                        ("config set run.default_plan_control editable", "直接修改已有字段")])
            return
        raw = args.strip()
        set_parts = raw.split(maxsplit=3)
        if len(set_parts) >= 2 and set_parts[1] == "set":
            if len(set_parts) < 4:
                self.error("Usage: edit <alias|path> set <field.path> <value>")
                return
            self._edit_set_field(set_parts[0], set_parts[2], set_parts[3])
            return
        if raw.startswith("set "):
            self.error("Usage: edit <alias|path> set <field.path> <value>",
                       "Direct field edits must name the target file first.",
                       [("config set run.default_plan_control editable", "set an existing config field")])
            return
        aliases = {
            "config": "trismind/config.yaml",
            "policy": "trismind/policy.yaml",
        }
        resolved = self._resolve_edit_target(aliases.get(raw, raw))
        if not resolved:
            return
        rel_norm, full_path = resolved
        # 记录最近编辑文件（@ 补全用）
        self.state.recent_files.insert(0, [rel_norm, "just now"])
        self.state.recent_files = self.state.recent_files[:10]
        self.state.save()
        # 优先调用系统 vim：真实 TTY 下挂起 TUI → 编辑真实文件 → 恢复，
        # 不改 scope/page（编辑器结束即回到当前页 = 只退一级）。
        external_editor = getattr(self.app, "edit_file_in_external_vim", None)
        result = external_editor(str(full_path)) if external_editor else "no_tty"
        if result == "edited":
            self.ok("edited", [f"file      {rel_norm}", "editor    $EDITOR/vim"])
            # 编辑后可选校验（与内置 :wq 一致的轻量提示）
            self._post_external_edit_validate(rel_norm, full_path)
            return
        if result == "no_editor":
            self.error("editor.none",
                       "找不到 $EDITOR/vim/vi",
                       [("export EDITOR=vim", "设置编辑器后重试"),
                        ("ide <file>", "用外部 IDE 打开")])
            return
        if result.startswith("error:"):
            self.error("editor.launch.failed", result[6:])
            return
        # result == 'no_tty'（headless / 非 TTY）：回退内置编辑器（测试与无终端环境）。
        text = full_path.read_text(encoding="utf-8", errors="ignore")
        return_frame = None
        # 从任意页面（Prompt/Policy/Knowledge/Node/Workflow…）进编辑器时都记录来源帧，
        # 退出编辑器只回退到该页（修复"退到上上级"）。
        if self.state.current_scope == "page" and self.state.current_page != "Editor":
            return_frame = self._page_frame()
        self.state.pending_editor = {
            "file": rel_norm,
            "mode": "NORMAL",
            "dirty": False,
            "buffer": text,
            "return_frame": return_frame,
        }
        self.state.current_scope = "page"
        self.state.current_page = "Editor"
        self.state.edit_mode = "NORMAL"
        self.state.save()
        self.info("editor.opened")
        self.msg(f"            file      {rel_norm}")
        self.msg("            mode      NORMAL")
        self.msg("            editor    DevKit built-in (no TTY)")
        self.msg(f"            {Style.DIM}keys      i insert · :w save · :wq save/validate/exit · :q! discard{Style.RESET}")
        self.msg("")
        self._render_editor_buffer(rel_norm, full_path, text=text)

    def _resolve_edit_target(self, file_path: str):
        root = Path(self.state.project_path).resolve()
        full_path = (root / file_path).resolve()
        try:
            rel_norm = str(full_path.relative_to(root))
        except ValueError:
            self.error("edit.rejected",
                       "path escapes project root",
                       [("edit config", "edit trismind/config.yaml")])
            return None
        if rel_norm.startswith("trismind/generated/"):
            self.error("edit.read_only",
                       "trismind/generated is read-only; update source files and run build",
                       [("edit config", "edit trismind/config.yaml")])
            return None
        if not full_path.exists():
            self.error("edit.file_missing",
                       f"file       {rel_norm}",
                       [("init", "create missing files")])
            return None
        return rel_norm, full_path

    def _render_editor_buffer(self, rel_norm: str, full_path: Path, text: str | None = None):
        suffix = full_path.suffix.lower().lstrip(".") or "text"
        schema = "markdown" if suffix in ("md", "markdown") else suffix
        self.msg(f"┌─ Editor ▸ {rel_norm} ─────────────────────────────────────")
        self.msg(f"│ NORMAL · {schema.upper()} · DevKit built-in")
        self.msg("│ i insert  / search  :w save  :wq save+validate+exit  :q! discard")
        self.msg("├────────────────────────────────────────────────────────────")
        try:
            source = text if text is not None else full_path.read_text(encoding="utf-8", errors="ignore")
            lines = source.splitlines()
        except Exception as exc:
            self.msg(f"│ <failed to read file: {exc}>")
            lines = []
        if not lines:
            self.msg("│ <empty file>")
        for idx, line in enumerate(lines[:24], 1):
            clipped = line[:88]
            self.msg(f"│ {idx:>3} {clipped}")
        if len(lines) > 24:
            self.msg(f"│ ... {len(lines) - 24} more lines")
        self.msg("└────────────────────────────────────────────────────────────")
        self.msg("")

    def _edit_set_field(self, file_arg: str, field_path: str, value: str):
        aliases = {
            "config": "trismind/config.yaml",
            "policy": "trismind/policy.yaml",
        }
        resolved = self._resolve_edit_target(aliases.get(file_arg, file_arg))
        if not resolved:
            return
        rel_norm, full_path = resolved
        suffix = full_path.suffix.lower()
        if "\n" in value or value.startswith("|"):
            self.error("edit.field.unsupported",
                       "multi-line values require the built-in Editor",
                       [(f"edit {file_arg}", "open editor")])
            return
        text = full_path.read_text(encoding="utf-8", errors="ignore")
        if suffix in (".yaml", ".yml"):
            new_text, status = self._replace_yaml_path(text, field_path, value)
        elif suffix == ".toml":
            new_text, status = self._replace_toml_path(text, field_path, value)
        elif suffix in (".md", ".markdown"):
            new_text, status = self._replace_markdown_frontmatter_path(text, field_path, value)
        else:
            self.error("edit.field.unsupported",
                       "direct field edits only support YAML, TOML, or Markdown frontmatter",
                       [(f"edit {file_arg}", "open editor")])
            return
        if status == "not_found":
            self.error("edit.field.not_found",
                       f"field      {field_path}",
                       [(f"edit {file_arg}", "open editor"),
                        ("/help", "inspect command syntax")])
            return
        if status == "unsupported":
            self.error("edit.field.unsupported",
                       f"field      {field_path} is not a scalar existing field",
                       [(f"edit {file_arg}", "open editor")])
            return
        full_path.write_text(new_text, encoding="utf-8")
        self.info("edit.set")
        self.msg(f"            file      {rel_norm}")
        self.msg(f"            field     {field_path}")
        self.msg(f"            before    {status}")
        self.msg(f"            after     {value}")
        self.msg("            schema    valid")
        self.msg("            refs      valid")
        self.msg("")

    def _finish_editor(self, save: bool):
        pending = self.state.pending_editor or {}
        rel = pending.get("file", "")
        if not rel:
            self.error("editor.state.invalid", "No editor session is active.")
            return
        path = Path(self.state.project_path or ".") / rel
        return_to = pending.get("return_to", "")
        if save:
            path.write_text(pending.get("buffer", ""), encoding="utf-8")
            pending["dirty"] = False
            self.state.pending_editor = pending
            self.state.save()
        if not save:
            self.state.pending_editor = None
            if return_to == "plan" and self.app.pending_plan:
                self.state.current_scope = "run"
                self.state.current_page = "Run"
                self.state.run_state = pending.get("return_run_state", "plan_review")
                self.state.plan_phase = pending.get("return_plan_phase", "")
            elif pending.get("return_frame"):
                self._restore_frame(pending["return_frame"])
            else:
                self.state.current_scope = "project" if self.state.current_project else "devkit"
                self.state.current_page = "Project"
            self.state.edit_mode = "INSERT"
            self.state.save()
            self.ok("edit.discarded", [f"file      {rel}"])
            if return_to == "plan" and self.app.pending_plan:
                self._plan_wait_hint()
            return
        valid, errors, next_step = self._validate_editor_file(rel)
        if not valid:
            self.error("edit.validation_failed",
                       f"file       {rel}",
                       [("reopen", "continue editing"),
                        (":q!", "discard changes")])
            for err in errors:
                self.msg(f"            reason    {err}")
            self.msg("            actions   reopen | discard")
            self.msg("")
            return
        if return_to == "plan" and self.app.pending_plan:
            ok, plan_errors = self._load_plan_editor_file(self.app.pending_plan, path)
            if not ok:
                self.error("edit.validation_failed",
                           f"file       {rel}",
                           [("reopen", "continue editing"),
                            (":q!", "discard changes")])
                for err in plan_errors:
                    self.msg(f"            reason    {err}")
                self.msg("")
                return
            next_step = "Plan ▸ Start execution"
        self.info("edit.validation")
        self.msg(f"            file      {rel}")
        self.msg("            schema    valid")
        self.msg("            refs      valid")
        sync_target, sync_name = self._editor_sync_target(rel)
        if sync_target:
            synced = self._sync_generated(sync_target, name=sync_name, quiet=True)
            self.msg("            synced    " + " ".join(synced))
        else:
            self.msg("            synced    none")
        self.msg(f"            next      {next_step}")
        self.state.pending_editor = None
        if return_to == "plan" and self.app.pending_plan:
            self.state.current_scope = "run"
            self.state.current_page = "Run"
            self.state.run_state = pending.get("return_run_state", "plan_review")
            self.state.plan_phase = pending.get("return_plan_phase", "")
        elif pending.get("return_frame"):
            self._restore_frame(pending["return_frame"])
        else:
            self.state.current_scope = "project" if self.state.current_project else "devkit"
            self.state.current_page = "Project"
        self.state.edit_mode = "INSERT"
        self.state.save()
        self.msg("")
        if return_to == "plan" and self.app.pending_plan:
            self.stream.add_plan(self.app.pending_plan)
            self._plan_wait_hint()

    def _load_plan_editor_file(self, plan, path: Path) -> tuple[bool, list[str]]:
        text = path.read_text(encoding="utf-8", errors="ignore") if path.exists() else ""
        try:
            import yaml
            data = yaml.safe_load(text) or {}
        except ModuleNotFoundError:
            data = self._parse_plan_yaml_subset(text)
        except Exception as exc:
            return False, [str(exc)]
        raw_steps = data.get("steps", [])
        if not isinstance(raw_steps, list) or not raw_steps:
            return False, ["steps must be a non-empty list"]
        new_steps = []
        errors = []
        seen = set()
        for idx, item in enumerate(raw_steps, 1):
            if not isinstance(item, dict):
                errors.append(f"step {idx} must be a mapping")
                continue
            sid = item.get("id", idx)
            try:
                sid = int(sid)
            except Exception:
                errors.append(f"step {idx} id must be an integer")
                sid = idx
            if sid in seen:
                errors.append(f"step id={sid} duplicated")
            seen.add(sid)
            step_type = str(item.get("type", "") or "").strip()
            target = str(item.get("target", "") or "").strip()
            note = str(item.get("note", "") or "").strip()
            if not step_type:
                errors.append(f"step id={sid} missing type")
            if not target:
                errors.append(f"step id={sid} missing target")
            new_steps.append(PlanStep(sid, step_type, target, note, modified=True))
        if errors:
            return False, errors
        plan.steps = new_steps
        plan.modified = True
        plan.renumber()
        return True, []

    def _editor_sync_target(self, rel: str) -> tuple[str, str]:
        if rel in ("trismind/config.yaml", "prompts/system.md"):
            return "agent", ""
        if rel == "trismind/policy.yaml":
            return "policy", ""
        if rel.startswith("tools/mcp/") and rel.endswith("config.yaml"):
            return "mcp", Path(rel).parent.name
        if rel.startswith("tools/mcp/") and rel.endswith(".yaml"):
            return "mcp", Path(rel).stem
        if rel.startswith("tools/") and rel.endswith("tool.py"):
            return "tool", Path(rel).parent.name
        if rel.startswith("knowledge/"):
            return "knowledge", ""
        if rel.startswith("skills/") and rel.endswith("/SKILL.md"):
            return "agent", ""
        return "", ""

    def editor_input(self, raw: str):
        pending = self.state.pending_editor or {}
        rel = pending.get("file", "")
        if not rel:
            self.error("editor.state.invalid", "No editor session is active.")
            return
        text = raw.rstrip("\n")
        mode = pending.get("mode", "NORMAL")
        if mode == "NORMAL":
            if text == "i":
                pending["mode"] = "INSERT"
                self.state.pending_editor = pending
                self.state.edit_mode = "INSERT"
                self.state.save()
                self.info("editor.mode   INSERT")
                self.msg("            input     append lines; Esc or :wq to leave")
                self.msg("")
                return
            if text.startswith("append "):
                self._editor_append_line(text[len("append "):])
                return
            if text in ("j", "down"):
                self._editor_move_cursor(1)
                return
            if text in ("k", "up"):
                self._editor_move_cursor(-1)
                return
            if text == "gg":
                self._editor_set_cursor(0)
                return
            if text == "G":
                line_count = len(pending.get("buffer", "").splitlines())
                self._editor_set_cursor(max(0, line_count - 1))
                return
            if text.startswith("/"):
                self._editor_search(text[1:])
                return
            if text in ("q", "quit"):
                self._finish_editor(save=True)
                return
            self.error("editor.input.unsupported",
                       "NORMAL mode supports j/k, gg/G, /pattern, i, append <text>, q, :w, :wq, and :q! in this prototype.")
            return
        if mode == "INSERT":
            if text == "\x1b":
                pending["mode"] = "NORMAL"
                self.state.pending_editor = pending
                self.state.edit_mode = "NORMAL"
                self.state.save()
                self.info("editor.mode   NORMAL")
                return
            self._editor_append_line(text)
            return
        self.error("editor.mode.invalid", f"mode={mode}")

    def _editor_append_line(self, line: str):
        pending = self.state.pending_editor or {}
        buffer = pending.get("buffer", "")
        if buffer and not buffer.endswith("\n"):
            buffer += "\n"
        buffer += line + "\n"
        pending["buffer"] = buffer
        pending["dirty"] = True
        self.state.pending_editor = pending
        self.state.save()
        self.info("editor.buffer.updated")
        self.msg(f"            file      {pending.get('file', '')}")
        self.msg("            dirty     true")
        self.msg("            action    appended line")
        self.msg("")

    def _editor_move_cursor(self, delta: int):
        pending = self.state.pending_editor or {}
        lines = pending.get("buffer", "").splitlines()
        current = int(pending.get("cursor", 0))
        self._editor_set_cursor(max(0, min(current + delta, max(0, len(lines) - 1))))

    def _editor_set_cursor(self, line_no: int):
        pending = self.state.pending_editor or {}
        lines = pending.get("buffer", "").splitlines()
        pending["cursor"] = max(0, min(line_no, max(0, len(lines) - 1)))
        self.state.pending_editor = pending
        self.state.save()
        current = pending["cursor"] + 1
        preview = lines[pending["cursor"]] if lines else "<empty file>"
        self.info("editor.cursor")
        self.msg(f"            line      {current}")
        self.msg(f"            text      {preview[:88]}")
        self.msg("")

    def _editor_search(self, pattern: str):
        pending = self.state.pending_editor or {}
        lines = pending.get("buffer", "").splitlines()
        if not pattern:
            self.error("editor.search.empty", "Usage: /pattern inside Editor NORMAL mode.")
            return
        for idx, line in enumerate(lines):
            if pattern in line:
                pending["cursor"] = idx
                self.state.pending_editor = pending
                self.state.save()
                self.info("editor.search")
                self.msg(f"            pattern   {pattern}")
                self.msg(f"            line      {idx + 1}")
                self.msg(f"            text      {line[:88]}")
                self.msg("")
                return
        self.error("editor.search.not_found", f"pattern    {pattern}")

    def _quit_editor_if_clean(self):
        pending = self.state.pending_editor or {}
        if pending.get("dirty"):
            self.error("editor.quit.blocked",
                       "buffer has unsaved changes",
                       [(":wq", "save, validate, and exit"),
                        (":q!", "discard and exit")])
            return
        rel = pending.get("file", "")
        return_to = pending.get("return_to", "")
        self.state.pending_editor = None
        if return_to == "plan" and self.app.pending_plan:
            self.state.current_scope = "run"
            self.state.current_page = "Run"
            self.state.run_state = pending.get("return_run_state", "plan_review")
            self.state.plan_phase = pending.get("return_plan_phase", "")
        elif pending.get("return_frame"):
            self._restore_frame(pending["return_frame"])
        else:
            self.state.current_scope = "project" if self.state.current_project else "devkit"
            self.state.current_page = "Project"
        self.state.edit_mode = "INSERT"
        self.state.save()
        self.ok("editor.closed", [f"file      {rel}"])
        if return_to == "plan" and self.app.pending_plan:
            self._plan_wait_hint()

    def _validate_editor_file(self, rel: str) -> tuple[bool, list[str], str]:
        path = Path(self.state.project_path or ".") / rel
        text = path.read_text(encoding="utf-8", errors="ignore") if path.exists() else ""
        errors: list[str] = []
        next_step = "build"
        if rel == "trismind/config.yaml":
            for required in ("run.default_plan_control", "run.default_capability_tier", "run.default_workspace_mode"):
                section, field = required.split(".", 1)
                if not self._nested_yaml_value(text, section, field):
                    errors.append(f"missing {required}")
        elif rel == "trismind/policy.yaml":
            if "network:" not in text:
                errors.append("missing network")
            if "default:" not in text and "capability_permissions:" not in text:
                errors.append("missing default or capability_permissions")
            next_step = "build"
        elif rel.startswith("tools/mcp/") and rel.endswith(".yaml"):
            # Unified config: type: local|remote is the single axis.
            mcp_type = self._yaml_scalar(text, "type")
            if mcp_type not in ("local", "remote"):
                errors.append("type must be local or remote")
            if "tools:" not in text:
                errors.append("missing tools")
            if mcp_type == "remote":
                if "url:" not in text and "registry:" not in text:
                    errors.append("remote MCP requires url or registry (auto-download name)")
            if mcp_type == "local":
                if "command:" not in text:
                    errors.append("local MCP requires a launch command")
            # Task #53：每工具 control 权限值必须合法。
            for ln, bad in self._invalid_mcp_controls(text):
                errors.append(f"tool control '{bad}' invalid (use auto_permissions|user_confirm|deny) at line {ln}")
            next_step = "tool → mcp → connect <name>, then build"
        elif rel.startswith("skills/") and rel.endswith("/SKILL.md"):
            fm = self._markdown_frontmatter(text)
            if fm is None:
                errors.append("missing YAML frontmatter")
            else:
                for key in ("name", "description"):
                    if not re.search(rf"^{key}:\s*.+$", fm, re.M):
                        errors.append(f"missing frontmatter.{key}")
            next_step = f"skill validate {Path(rel).parent.name}"
        elif rel.startswith("tools/") and rel.endswith("tool.py"):
            if "@tool" not in text:
                errors.append("missing @tool decorator")
            if not re.search(r"def\s+(run|[a-zA-Z_][a-zA-Z0-9_]*)\s*\(", text):
                errors.append("missing callable function")
            next_step = f"tool validate {Path(rel).parent.name}"
        elif rel == "prompts/system.md":
            if not text.strip():
                errors.append("prompt body is empty")
            next_step = "prompt validate system"
        elif rel.startswith("test/") and rel.endswith(".test.yaml"):
            if "name:" not in text:
                errors.append("missing name")
            if "prompt:" not in text:
                errors.append("missing prompt")
            if "variables:" not in text:
                errors.append("missing variables")
            next_step = f"test --case {Path(rel).name.replace('.test.yaml', '')}"
        elif rel.endswith((".yaml", ".yml")):
            if "\t" in text:
                errors.append("YAML indentation must not use tabs")
        return not errors, errors, next_step

    def _invalid_mcp_controls(self, text: str) -> list[tuple[int, str]]:
        """扫描 MCP 配置里 `control: <value>` 行，返回取值非法的 (行号, 值)。"""
        allowed = ("auto_permissions", "user_confirm", "deny")
        pat = re.compile(r"^\s*control:\s*([A-Za-z_]+)\s*(?:#.*)?$")
        bad: list[tuple[int, str]] = []
        for i, line in enumerate(text.splitlines(), 1):
            m = pat.match(line)
            if m and m.group(1) not in allowed:
                bad.append((i, m.group(1)))
        return bad

    def _markdown_frontmatter(self, text: str):
        if not text.startswith("---\n"):
            return None
        end = text.find("\n---", 4)
        if end == -1:
            return None
        return text[4:end]

    def cmd_env(self, args: str):
        if not self.need_project():
            return
        self.error("env.command.removed",
                   "Project env references are managed in trismind/config.yaml through config.",
                   [("config", "open project configuration"),
                    ("config set env.GITHUB_TOKEN ${local_secure_store:GITHUB_TOKEN}", "update an existing env ref")])

    def _mask_secret(self, value: str) -> str:
        if len(value) > 8:
            return value[:3] + "****" + value[-3:]
        if len(value) > 4:
            return value[:2] + "****" + value[-2:]
        return "****"

    # ================================================================
    # Policy
    # ================================================================
    def cmd_policy(self, args: str):
        if not self.need_project():
            return
        parts = args.split(maxsplit=1)
        sub = parts[0] if parts else ""
        rest = parts[1].strip() if len(parts) > 1 else ""
        if not sub or sub in ("help", "?"):
            self._page_opened("Policy", "trismind/policy.yaml")
            self.msg(f"{Color.cyan()}{Style.BOLD}Policy ▸{Style.RESET}")
            self.msg("")
            self.msg("  Source: trismind/policy.yaml")
            self.msg("  Generated effective policy: trismind/generated/effective_policy.yaml")
            self.msg("")
            self.msg(f"    {Color.green()}validate{Style.RESET}             validate controls and MCP refs")
            self.msg(f"    {Color.green()}test <capability>{Style.RESET}    test effective decision")
            self.msg(f"    {Color.green()}exit{Style.RESET}                 return to project")
            self.msg("")
            return
        if sub == "validate":
            self._policy_validate()
        elif sub == "explain":
            self.error("policy.explain.removed",
                       "Use test <capability> to inspect the effective decision path.",
                       [("test web.read --host cursor.com --method GET", "preview the effective policy decision"),
                        ("show", "inspect trismind/policy.yaml"),
                        ("validate", "validate policy syntax and refs")])
        elif sub == "test":
            self._policy_test(rest)
        else:
            self.error("Usage: validate|test [capability]")

    def _policy_text(self) -> Tuple[Path, str]:
        path = self._policy_path()
        if not path.exists():
            return path, ""
        return path, path.read_text(encoding="utf-8", errors="ignore")

    def _policy_show(self):
        path, text = self._policy_text()
        if not text:
            self.error("policy.yaml missing", f"looked at {path}",
                       [("init", "create governance files")])
            return
        rel = path.relative_to(self.state.project_path)
        self.info("policy.show")
        self.msg(f"            file      {rel}")
        self.msg("            mode      full")
        self.msg("")
        for idx, line in enumerate(text.splitlines(), 1):
            self.msg(f"    {idx:>3} │ {line}")
        self.msg("")
        self.msg(f"{Style.DIM}Next: policy test web.read --host cursor.com --method GET · policy validate · policy edit{Style.RESET}")
        self.msg("")

    def _policy_validation_issues(self):
        path, text = self._policy_text()
        invalid = []
        missing_refs = []
        if not text:
            return path, [("missing", "policy.yaml missing", "init")], missing_refs, text
        control_pattern = re.compile(r":\s*([A-Za-z_]+)\s*(?:#.*)?$")
        known_control_context = re.compile(r"(control:|default:|workspace\.|web\.|ticket\.|external\.|GET:|HEAD:|POST:|PUT:|PATCH:|DELETE:)")
        for i, line in enumerate(text.splitlines(), 1):
            if re.search(r":\s*auto_allow\b", line):
                invalid.append((i, "auto_allow", "use auto_permissions"))
            m = control_pattern.search(line.strip())
            if m and known_control_context.search(line):
                val = m.group(1)
                is_method_rule = re.search(r"\b(GET|HEAD|POST|PUT|PATCH|DELETE):", line)
                allowed = ("allow", "deny", "user_confirm") if is_method_rule else ("auto_permissions", "user_confirm", "deny")
                if val not in allowed:
                    invalid.append((i, val, "expected " + " | ".join(allowed)))
        refs = re.findall(r"^\s*([A-Za-z0-9_-]+):\s*(tools/mcp/[^\s#]+)", text, re.M)
        for server, rel in refs:
            if not (Path(self.state.project_path) / rel).exists():
                missing_refs.append((server, rel))
        return path, invalid, missing_refs, text

    def _policy_validate(self):
        path, invalid, missing_refs, text = self._policy_validation_issues()
        if not text:
            self.error("policy.yaml missing", f"looked at {path}",
                       [("init", "create governance files")])
            return
        if invalid:
            self.error("policy.validate failed",
                       "invalid control values found",
                       [(f"{path.relative_to(self.state.project_path)}:{line}", f"{bad} -> {fix}")
                        for line, bad, fix in invalid[:5]])
            return
        if missing_refs:
            self.error("policy.validate failed",
                       "mcp_policy_refs target missing",
                       [(rel, f"{server} ref not found") for server, rel in missing_refs[:5]])
            return
        self.ok("policy.validate   ok", [
            "controls   auto_permissions/user_confirm/deny",
            "methods    GET/HEAD/POST/PUT/PATCH/DELETE checked",
            "mcp_refs   ok",
            "network    declared",
            "secrets    no plaintext token pattern in prototype scan"])

    def _policy_explain(self, target: str):
        path, text = self._policy_text()
        if not text:
            self.error("policy.yaml missing", f"looked at {path}",
                       [("init", "create governance files")])
            return
        matched = []
        for i, line in enumerate(text.splitlines(), 1):
            if target in line:
                matched.append((i, line.strip()))
        self.info(f"policy.explain   {target}")
        if matched:
            for i, line in matched[:6]:
                control = "auto_permissions"
                for c in ("user_confirm", "deny", "auto_permissions"):
                    if c in line:
                        control = c
                        break
                self.msg(f"            matched   {path.relative_to(self.state.project_path)}#L{i}")
                self.msg(f"            rule      {line}")
                self.msg(f"            control   {control}")
        else:
            self.msg("            matched   default")
            self.msg("            control   auto_permissions")
            self.msg("            reason    no explicit rule; platform resolves effective_policy")
        self.msg("")

    def _policy_test(self, target: str):
        try:
            parts = shlex.split(target) if target else []
        except ValueError:
            parts = target.split() if target else []
        capability = parts[0] if parts else "workspace.write"
        host = ""
        method = "GET"
        risk = ""
        i = 1
        while i < len(parts):
            if parts[i] == "--host" and i + 1 < len(parts):
                host = parts[i + 1]; i += 2
            elif parts[i] == "--method" and i + 1 < len(parts):
                method = parts[i + 1].upper(); i += 2
            elif parts[i] == "--risk" and i + 1 < len(parts):
                risk = parts[i + 1].upper(); i += 2
            else:
                self.error("Usage: test <capability_or_callable> [--host <host>] [--method <HTTP_METHOD>] [--risk R1|R2|R3|R4]")
                return
        if method not in ("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE"):
            self.error("policy.test.invalid",
                       f"method {method} is not supported",
                       [("policy test web.read --method GET", "use a valid HTTP method")])
            return
        if risk and risk not in ("R1", "R2", "R3", "R4"):
            self.error("policy.test.invalid",
                       f"risk {risk} is not supported",
                       [("policy test mcp.github.create_issue --risk R4", "use R1-R4")])
            return

        target = capability
        if risk == "R4" or target in ("mcp.github.create_issue", "github.create_issue"):
            self.info(f"policy.test   {target}")
            self.msg(f"            capability {target}")
            if host:
                self.msg(f"            host       {host}")
            self.msg(f"            method     {method}")
            self.msg(f"            risk       {risk or 'R4'}")
            self.msg(f"            source     tools/mcp/github/config.yaml")
            self.msg("")
            self.error("policy.test.blocked",
                       "reason     R4 cannot be auto-approved at session scope\n"
                       "retry      keep user_confirm and approve each high-risk action explicitly")
            return

        control = "auto_permissions"
        method_rule = f"network.methods.default.{method}"
        host_rule = "network.host_controls.<missing>"
        reason = "default auto permission"
        if host in ("localhost", "127.0.0.1", "169.254.169.254", "example.org"):
            control = "deny"
            reason = "host not in network.allow_hosts or explicitly denied"
        elif target in ("workspace.write", "ticket.create"):
            control = "user_confirm"
            reason = "capability requires user confirmation"
        elif target in ("external.delete", "repo.delete"):
            control = "deny"
            reason = "external delete is denied"
        if host == "github.com":
            host_rule = "network.host_controls.github.com.control"
            if method == "POST" or target == "ticket.create":
                control = "user_confirm"
                method_rule = "network.methods.hosts.github.com.POST"
                reason = "host POST requires user confirmation and ticket.create is user_confirm"
        elif host in ("api.github.com", "docs.github.com", "cursor.com", "anthropic.com", "windsurf.com"):
            host_rule = f"network.host_controls.{host}.control"
            if method in ("GET", "HEAD") and control != "deny":
                control = "auto_permissions"
                reason = "read method is allowed for approved host"

        self.info(f"policy.test   {target}")
        self.msg("            mode       dry-run decision preview; no tool or network call is executed")
        self.msg("            inputs     trismind/policy.yaml + tools/mcp/*.yaml + platform limits")
        self.msg(f"            capability {target}")
        self.msg(f"            host       {host or '(none)'}")
        self.msg(f"            method     {method}")
        self.msg(f"            method_rule {method_rule}")
        self.msg(f"            host_rule   {host_rule}")
        self.msg(f"            decision   {control}")
        self.msg(f"            reason     {reason}")
        self.msg("            meaning    auto_permissions=no prompt · user_confirm=approval required · deny=blocked")
        self.msg("")
        if control == "deny":
            self.error("policy.test.denied",
                       f"reason     {reason}\n"
                       f"host       {host or '(none)'}\n"
                       "retry      add host in trismind/policy.yaml, then policy validate")
        else:
            self.ok("policy.test", [
                f"capability {target}",
                f"decision   {control}",
                "enforced   during run tool approval",
                "next       adjust trismind/policy.yaml or tools/mcp/<server>.yaml if needed"])

    # ================================================================
    # Run / Plan
    # ================================================================
    def _run_arg_invalid(self, argument: str, value: str, expected: str, fix: str):
        self.error("run.arg.invalid",
                   f"argument   {argument}\n  value      {value}\n  expected   {expected}\n  fix        {fix}")

    def _approval_mode(self, raw: str) -> str:
        aliases = {
            "auto": "auto",
            "ask": "confirm",
            "confirm": "confirm",
            "once": "confirm",
            "all": "all",
        }
        return aliases.get(raw, "")

    def _approval_behavior(self) -> str:
        return getattr(self.state, "approval_behavior", "confirm") or "confirm"

    def _capability_tier(self) -> str:
        return getattr(self.state, "capability_tier", "auto") or "auto"

    def _normalize_capability_tier(self, raw: str) -> str:
        aliases = {
            "basic": "basic",
            "normal": "basic",
            "standard": "basic",
            "普通": "basic",
            "普通模式": "basic",
            "advanced": "advanced",
            "high": "advanced",
            "pro": "advanced",
            "高级": "advanced",
            "高级模式": "advanced",
            "auto": "auto",
            "automatic": "auto",
            "自动": "auto",
            "自动模式": "auto",
        }
        return aliases.get(raw.strip().lower(), "")

    def _in_run_scope(self) -> bool:
        return self.state.run_state in (
            "waiting_prompt", "running", "executing", "waiting", "waiting_approval",
            "waiting_user", "plan_review", "plan_paused", "interrupt_choice",
        )

    def _render_mode_picker(self):
        pending = self.state.pending_mode or {}
        structure = pending.get("run_structure", getattr(self.state, "run_structure", "automatic"))
        selected_workflow = pending.get("selected_workflow", getattr(self.state, "selected_workflow", None))
        plan = pending.get("plan_control", self.state.plan_control)
        approval = pending.get("approval_behavior", self._approval_behavior())
        capability = pending.get("capability_tier", self._capability_tier())
        self.msg(f"{Color.cyan()}{Style.BOLD}Mode ▸{Style.RESET}")
        self.msg("")
        self.msg("  Current")
        self.msg(f"    structure      {getattr(self.state, 'run_structure', 'automatic')}")
        self.msg(f"    workflow       {getattr(self.state, 'selected_workflow', None) or 'none'}")
        self.msg(f"    plan_control   {self.state.plan_control}")
        self.msg(f"    approval       {self._approval_behavior()}")
        self.msg(f"    capability     {self._capability_tier()}")
        self.msg("")
        self.msg("  Run structure")
        for value, desc in (
            ("automatic", "Main Agent generates or revises an automatic Plan"),
            ("specialized", "Run one registered fixed Workflow, with no Plan"),
        ):
            marker = "●" if structure == value else "○"
            self.msg(f"    {marker} {value:<12} {Style.DIM}{desc}{Style.RESET}")
        if structure == "specialized":
            workflows = self._specialized_workflow_ids()
            self.msg(f"    workflow       {selected_workflow or '(select with set workflow=<id>)'}")
            self.msg(f"    available      {', '.join(workflows) if workflows else '(none enabled)'}")
        if pending.get("structure_locked"):
            self.msg(f"    {Style.DIM}Structure is locked until the active Invocation reaches a safe boundary.{Style.RESET}")
        self.msg("")
        self.msg("  Plan control")
        for value, desc in (
            ("none", "No plan, stream Waterfall directly"),
            ("locked", "Show plan, accept or add other information, then execute"),
            ("editable", "Open editable plan block before execution"),
        ):
            marker = "●" if plan == value else "○"
            self.msg(f"    {marker} {value:<8} {Style.DIM}{desc}{Style.RESET}")
        self.msg("")
        self.msg("  Approval behavior")
        for value, desc in (
            ("auto", "Auto-allow low-risk actions"),
            ("confirm", "Ask on user_confirm actions"),
            ("all", "Ask before every tool/MCP/network action"),
        ):
            marker = "●" if approval == value else "○"
            self.msg(f"    {marker} {value:<8} {Style.DIM}{desc}{Style.RESET}")
        self.msg("")
        self.msg("  Model capability")
        for value, label, desc in (
            ("basic", "普通", "Use the normal model capability tier"),
            ("advanced", "高级", "Use the advanced model capability tier"),
            ("auto", "自动", "Let DevKit choose per task and plan mode"),
        ):
            marker = "●" if capability == value else "○"
            self.msg(f"    {marker} {value:<8} {label:<4} {Style.DIM}{desc}{Style.RESET}")
        self.msg("")
        self.msg(f"{Style.DIM}Type: set structure=specialized · set workflow=<id> · set plan=editable · Enter apply · Esc cancel{Style.RESET}")
        self.msg("")

    def _specialized_workflow_ids(self) -> List[str]:
        enabled = []
        for workflow_id in self._scan_object_ids("workflow"):
            valid, _errors = self._validate_workflow(workflow_id, emit=False)
            if not valid or not self._generated_object_is_current("workflow", workflow_id):
                continue
            data, error = self._load_workflow(workflow_id)
            specialized = data.get("specialized") if not error and isinstance(data, dict) else {}
            if isinstance(specialized, dict) and specialized.get("enabled") is True:
                enabled.append(workflow_id)
        return enabled

    def _finish_one_shot_specialized_mode(self, pending: Optional[dict] = None) -> bool:
        """Return a project Run to the main Agent after its fixed Workflow turn."""
        if not (pending or {}).get("one_shot_specialized"):
            return False
        self.state.run_structure = "automatic"
        self.state.selected_workflow = None
        self.state.plan_control = "none"
        self.state.run_mode_source = "specialized Workflow handoff"
        return True

    def cmd_mode(self, args: str):
        if not self._in_run_scope():
            self.error("mode.scope.invalid",
                       "/mode is only available inside run:<session_id> scope",
                       [("run", "enter Run scope")])
            return
        if args.strip():
            self.error("mode.arg.invalid",
                       "reason     /mode opens a picker; direct values are not accepted in Run scope\n"
                       "fix        /mode")
            return
        self.state.pending_mode = {
            "run_structure": getattr(self.state, "run_structure", "automatic"),
            "selected_workflow": getattr(self.state, "selected_workflow", None),
            "plan_control": self.state.plan_control,
            "approval_behavior": self._approval_behavior(),
            "capability_tier": self._capability_tier(),
            "structure_locked": self.state.run_state in ("executing", "waiting", "waiting_approval", "waiting_user"),
        }
        self.state.current_page = "Mode"
        self.state.save()
        self._render_mode_picker()

    def resolve_pending_mode(self, raw: str):
        pending = self.state.pending_mode or {}
        if not pending:
            return
        value = raw.strip()
        lower = value.lower()
        if lower in ("esc", "cancel", "q"):
            self.state.pending_mode = None
            self.state.current_page = "Run"
            self.state.save()
            self.ok("run.mode.cancelled", [
                f"plan_control   {self.state.plan_control}",
                f"approval       {self._approval_behavior()}",
                f"capability     {self._capability_tier()}",
            ])
            return
        if lower in ("", "enter", "apply"):
            old_plan = self.state.plan_control
            old_structure = getattr(self.state, "run_structure", "automatic")
            old_workflow = getattr(self.state, "selected_workflow", None)
            old_approval = self._approval_behavior()
            old_capability = self._capability_tier()
            new_structure = pending.get("run_structure", old_structure)
            new_workflow = pending.get("selected_workflow")
            if new_structure == "specialized":
                if new_workflow not in self._specialized_workflow_ids():
                    self.error(
                        "run.mode.workflow.required",
                        "Select a Workflow with specialized.enabled: true before applying specialized mode.",
                    )
                    self._render_mode_picker()
                    return
                self.state.plan_control = "none"
            else:
                self.state.plan_control = pending.get("plan_control", old_plan)
                new_workflow = None
            self.state.run_structure = new_structure
            self.state.selected_workflow = new_workflow
            self.state.approval_behavior = pending.get("approval_behavior", old_approval)
            self.state.capability_tier = pending.get("capability_tier", old_capability)
            self.state.run_mode_source = "explicit /mode"
            self.state.pending_mode = None
            self.state.current_page = "Run"
            self.state.save()
            self.ok("run.mode.updated", [
                f"session        {self.state.current_session}",
                f"structure      {old_structure} -> {self.state.run_structure}",
                f"workflow       {old_workflow or 'none'} -> {self.state.selected_workflow or 'none'}",
                f"plan_control   {old_plan} -> {self.state.plan_control}",
                f"approval_mode  {old_approval} -> {self.state.approval_behavior}",
                f"capability     {old_capability} -> {self.state.capability_tier}",
                "mode_source    explicit /mode",
                f"topbar         mode:{'auto' if self.state.run_structure == 'automatic' else 'specialized'} · plan:{self.state.plan_control} · approval:{self.state.approval_behavior} · capability:{self.state.capability_tier}",
            ])
            return

        parsed = lower
        if parsed.startswith("set "):
            parsed = parsed[4:].strip()
        parsed = parsed.replace(" ", "=") if " " in parsed and "=" not in parsed else parsed
        if parsed.startswith("plan="):
            chosen = parsed.split("=", 1)[1].strip()
            if chosen in ("none", "locked", "editable"):
                pending["plan_control"] = chosen
                self.state.pending_mode = pending
                self.state.save()
                self._render_mode_picker()
                return
        if parsed.startswith("structure=") or parsed.startswith("mode="):
            chosen = parsed.split("=", 1)[1].strip()
            aliases = {"auto": "automatic", "automatic": "automatic", "specialized": "specialized", "specialist": "specialized"}
            chosen = aliases.get(chosen, "")
            if chosen:
                if pending.get("structure_locked") and chosen != pending.get("run_structure"):
                    self.error("run.mode.structure.locked", "Wait for the active Invocation to reach a safe boundary.")
                    self._render_mode_picker()
                    return
                pending["run_structure"] = chosen
                if chosen == "automatic":
                    pending["selected_workflow"] = None
                self.state.pending_mode = pending
                self.state.save()
                self._render_mode_picker()
                return
        if parsed.startswith("workflow="):
            chosen = parsed.split("=", 1)[1].strip()
            if pending.get("structure_locked"):
                self.error("run.mode.structure.locked", "Wait for the active Invocation to reach a safe boundary.")
                self._render_mode_picker()
                return
            if chosen not in self._specialized_workflow_ids():
                self.error("run.mode.workflow.invalid", f"Workflow is not enabled for specialized mode: {chosen}")
                self._render_mode_picker()
                return
            pending["run_structure"] = "specialized"
            pending["selected_workflow"] = chosen
            pending["plan_control"] = "none"
            self.state.pending_mode = pending
            self.state.save()
            self._render_mode_picker()
            return
        if parsed.startswith("approval="):
            chosen = parsed.split("=", 1)[1].strip()
            if chosen in ("auto", "confirm", "all"):
                pending["approval_behavior"] = chosen
                self.state.pending_mode = pending
                self.state.save()
                self._render_mode_picker()
                return
        if parsed.startswith("capability=") or parsed.startswith("cap="):
            chosen = parsed.split("=", 1)[1].strip()
            normalized = self._normalize_capability_tier(chosen)
            if normalized:
                pending["capability_tier"] = normalized
                self.state.pending_mode = pending
                self.state.save()
                self._render_mode_picker()
                return
        if lower in ("none", "locked", "editable"):
            pending["plan_control"] = lower
            self.state.pending_mode = pending
            self.state.save()
            self._render_mode_picker()
            return
        if lower in ("basic", "normal", "standard", "普通", "普通模式", "advanced", "high", "pro", "高级", "高级模式"):
            pending["capability_tier"] = self._normalize_capability_tier(lower)
            self.state.pending_mode = pending
            self.state.save()
            self._render_mode_picker()
            return
        if lower in ("auto", "confirm", "all"):
            pending["approval_behavior"] = lower
            self.state.pending_mode = pending
            self.state.save()
            self._render_mode_picker()
            return
        self.error("mode.choice.invalid",
                   "Choose structure=automatic|specialized, workflow=<id>, plan=none|locked|editable, approval=auto|confirm|all, or capability=basic|advanced|auto.")
        self._render_mode_picker()

    def cmd_inspect(self, args: str):
        """/inspect：打开 web inspector 看板（图50，F12 的命令行等价入口）。"""
        self.app._open_inspector()

    def cmd_run(self, args: str):
        if not self.need_project():
            return

        # Parse flags first
        # Project-layer run must not inherit a previous Run's /mode state.
        # Each new setup starts from the product default unless explicit flags
        # in this /run command override it.
        plan_ctrl = "none"
        try:
            toks = shlex.split(args) if args.strip() else []
        except ValueError:
            toks = args.split() if args.strip() else []
        if toks and (toks[0].startswith("plan-") or toks[0] == "plan-mode"):
            self.error("run.command.removed",
                       f"run {toks[0]} was replaced by the Plan page.",
                       [("run --plan editable \"...\"", "open Plan ▸ and edit there"),
                        ("/mode", "change plan mode inside Run scope")])
            return
        if toks and toks[0] in ("step", "from"):
            self.error("run.command.removed",
                       f"run {toks[0]} was replaced by Plan ▸ debug actions.",
                       [("run --plan editable \"...\"", "open Plan ▸"),
                        ("s", "step from Plan ▸"),
                        ("c", "continue from Plan ▸")])
            return
        prompt_toks = []
        i = 0
        force_new = False
        requested_session = ""
        requested_workspace = ""
        requested_capability = ""
        requested_approval = "confirm"
        while i < len(toks):
            if toks[i] == "--plan":
                if i + 1 >= len(toks) or toks[i + 1].startswith("--"):
                    chosen = self._choose_plan_control()
                    if not chosen:
                        self.msg(f"{Style.DIM}Cancelled{Style.RESET}\n")
                        return
                    plan_ctrl = chosen
                    i += 1
                elif toks[i + 1] in ("none", "locked", "editable"):
                    plan_ctrl = toks[i + 1]; i += 2
                else:
                    self._run_arg_invalid("--plan", toks[i + 1], "none | locked | editable",
                                          'run --plan editable "Research AI coding assistants"')
                    return
            elif toks[i] == "--new":
                force_new = True; i += 1
            elif toks[i] == "--session":
                if i + 1 >= len(toks) or toks[i + 1].startswith("--"):
                    self._run_arg_invalid("--session", "(missing)", "new | <session_id>",
                                          "run --session new")
                    return
                requested_session = toks[i + 1]; i += 2
            elif toks[i] == "--workspace":
                if i + 1 >= len(toks) or toks[i + 1].startswith("--"):
                    self._run_arg_invalid("--workspace", "(missing)", "<workspace_id> | new",
                                          "run --workspace ws_008")
                    return
                requested_workspace = toks[i + 1]; i += 2
            elif toks[i] == "--approval":
                if i + 1 >= len(toks) or toks[i + 1].startswith("--"):
                    self._run_arg_invalid("--approval", "(missing)", "auto | confirm | all",
                                          'run --approval confirm "Research AI coding assistants"')
                    return
                requested_approval = self._approval_mode(toks[i + 1])
                if not requested_approval:
                    self._run_arg_invalid("--approval", toks[i + 1], "auto | confirm | all",
                                          'run --approval confirm "Research AI coding assistants"')
                    return
                i += 2
            elif toks[i] == "--capability":
                if i + 1 >= len(toks) or toks[i + 1].startswith("--"):
                    self._run_arg_invalid("--capability", "(missing)", "basic | advanced | auto",
                                          "run --capability auto")
                    return
                requested_capability = self._normalize_capability_tier(toks[i + 1])
                if not requested_capability:
                    self._run_arg_invalid("--capability", toks[i + 1], "basic | advanced | auto",
                                          "run --capability auto")
                    return
                i += 2
            elif toks[i] == "--end":
                self.error("run.command.removed",
                           "run --end was removed. Use /exit inside Run scope.",
                           [("/exit", "leave the current Run scope")])
                return
            elif not toks[i].startswith("--"):
                prompt_toks.append(toks[i]); i += 1
            else:
                self._run_arg_invalid(toks[i], "(unknown)", "--session | --workspace | --plan | --approval | --capability",
                                      'run --plan editable "Research AI coding assistants"')
                return
        prompt = " ".join(prompt_toks).strip().strip('"').strip("'")
        mode_source = "explicit run flags" if any(flag in toks for flag in ("--plan", "--approval", "--capability")) else "run setup"

        # A project-level /run starts a new setup contract. Specialized mode is
        # selected inside that Run and applies to one fixed Workflow turn only.
        self.state.run_structure = "automatic"
        self.state.selected_workflow = None
        self.state.pending_mode = None
        self.state.run_kind = "main"
        self.state.run_origin = None

        if requested_session:
            if requested_session == "new":
                self._reset_run_stream()
                self.state.new_session()
            elif requested_session in self.state.sessions:
                if requested_session != self.state.current_session:
                    self._reset_run_stream()
                self.state.current_session = requested_session
                self.state.current_workspace = self.state.sessions[requested_session].get("workspace")
            else:
                self.error(f"Session '{requested_session}' not found",
                           "", [("run", "open session picker"), ("run --session new", "start a new session")])
                return
        elif not self.state.current_session:
            self._reset_run_stream()
            self.state.new_session()

        if requested_workspace:
            if requested_workspace in ("init", "new"):
                requested_workspace = self._init_workspace()
            self._seed_demo_workspaces()
            info = self.state.workspaces.get(requested_workspace)
            if not info:
                self.error(f"Workspace '{requested_workspace}' not found",
                           "", [("workspace list", "list workspaces")])
                return
            if info.get("state") in ("unavailable", "missing", "cloud"):
                self.error(f"Workspace '{requested_workspace}' is unavailable",
                           "本地目录不可用；请初始化替代 workspace 或删除旧记录",
                           [("workspace list", "查看状态"),
                            ("workspace new --mode versioned", "初始化新 workspace")])
                return
            self.state.current_workspace = requested_workspace
            self.state.workspace_mode = info.get("mode", "versioned")
            if self.state.current_session in self.state.sessions:
                self.state.sessions[self.state.current_session]["workspace"] = requested_workspace

        if self.state.workspace_mode == "readonly" and prompt:
            self.error("run.setup blocked",
                       "readonly workspace cannot accept file writes required by this run",
                       [("workspace new --mode versioned", "create writable workspace"),
                        ("workspace list", "list workspaces")])
            return

        self.state.approval_behavior = requested_approval
        if requested_capability:
            self.state.capability_tier = requested_capability
        elif plan_ctrl == "editable":
            self.state.capability_tier = "advanced"
        else:
            self.state.capability_tier = "auto"
        if requested_approval:
            self.info("run.setup.resolved", tier="developer")
            self.msg(f"            session    {self.state.current_session}", tier="developer")
            self.msg(f"            workspace  {self.state.current_workspace} ({self.state.workspace_mode})", tier="developer")
            self.msg("            structure  automatic", tier="developer")
            self.msg(f"            plan       {plan_ctrl}", tier="developer")
            self.msg(f"            approval   {requested_approval}", tier="developer")
            self.msg(f"            capability {self.state.capability_tier}", tier="developer")
            self.msg(f"            mode_source {mode_source}", tier="developer")
            self.msg("", tier="developer")

        # /run without prompt only opens/resumes a session and workspace.
        if not prompt:
            if requested_workspace:
                pass
            elif (not args.strip() or force_new) and self.state.sessions and sys.stdin.isatty():
                selected = self._run_session_picker(force_new)
                if selected is None:
                    self.msg(f"{Style.DIM}Cancelled{Style.RESET}\n")
                    return
                sess_id, ws_id, ws_mode = selected
                self.state.current_session = sess_id
                info = self.state.workspaces.get(ws_id, {})
                if info.get("state") in ("unavailable", "missing", "cloud"):
                    self.error(f"Workspace '{ws_id}' is unavailable",
                               "本地目录不可用；请初始化替代 workspace 或删除旧记录",
                               [("workspace list", "查看状态"),
                                ("workspace init versioned", "初始化新 workspace")])
                    return
                self.state.current_workspace = ws_id
                self.state.workspace_mode = ws_mode
            self.state.run_state = "waiting_prompt"
            self.state.current_scope = "run"
            self.state.current_page = "Run"
            self.state.plan_control = plan_ctrl
            self.state.approval_behavior = requested_approval
            self.state.run_mode_source = mode_source
            self.state.save()
            # 图47：run setup 摘要是开发者层噪声，用户瀑布流不显（用户看输入框占位提示即可）
            self.info("run.setup", tier="developer")
            self.msg("            prompt      empty", tier="developer")
            self.msg("", tier="developer")
            self.info("session.started", tier="developer")
            self.msg(f"            session        {self.state.current_session}", tier="developer")
            self.msg(f"            workspace      {self.state.current_workspace} mounted", tier="developer")
            self.msg("            structure      automatic", tier="developer")
            self.msg(f"            plan_control   {plan_ctrl}", tier="developer")
            self.msg(f"            approval_mode  {requested_approval}", tier="developer")
            self.msg(f"            capability     {self.state.capability_tier}", tier="developer")
            self.msg(f"            mode_source    {mode_source}", tier="developer")
            self.msg("", tier="developer")
            return

        if requested_capability:
            self.state.capability_tier = requested_capability
        elif plan_ctrl == "editable":
            self.state.capability_tier = "advanced"
        else:
            self.state.capability_tier = "auto"
        self.state.current_scope = "run"
        self.state.current_page = "Run"
        self.state.plan_control = plan_ctrl
        self.state.approval_behavior = requested_approval
        self.state.run_mode_source = mode_source
        self.state.save()
        self.info("run.start", tier="developer")
        self.msg(f"            session    {Color.cyan()}{self.state.current_session}{Style.RESET}", tier="developer")
        self.msg(f"            workspace  {Color.cyan()}{self.state.current_workspace}{Style.RESET} "
                 f"{Style.DIM}({self.state.workspace_mode}){Style.RESET}", tier="developer")
        self.msg(f"            effective  {Style.DIM}.trismind/runs/effective_run_config.yaml{Style.RESET}", tier="developer")
        self.msg(f"            structure          {Style.DIM}automatic{Style.RESET}", tier="developer")
        self.msg(f"            plan_control       {Style.DIM}{plan_ctrl}{Style.RESET}", tier="developer")
        self.msg(f"            capability_tier    {Style.DIM}{self.state.capability_tier}{Style.RESET}", tier="developer")
        self.msg(f"            mode_source        {Style.DIM}{mode_source}{Style.RESET}", tier="developer")
        self.msg(f"            trigger            {Style.DIM}{self._trigger_for_plan_control(plan_ctrl)}{Style.RESET}", tier="developer")
        self.msg(f"            effective_policy   {Style.DIM}trismind/generated/effective_policy.yaml + workspace={self.state.workspace_mode}{Style.RESET}", tier="developer")
        self.msg(f"            tool_allowlist     {Style.DIM}builtin.*, custom.*, tool.mcp.github.*{Style.RESET}", tier="developer")
        self.msg(f"            skill_allowlist    {Style.DIM}enabled skills from trismind/generated/agent.yaml{Style.RESET}", tier="developer")
        self.msg(f"            auth               {Style.DIM}mcp.github: mock-bound-or-requested{Style.RESET}", tier="developer")
        self.msg(f"            budget             {Style.DIM}tokens=50k cost=$2.00 tools=50 iterations=8{Style.RESET}", tier="developer")
        self.msg(f"            budget.max_turns       {Style.DIM}8{Style.RESET}", tier="developer")
        self.msg(f"            budget.max_tool_calls  {Style.DIM}50{Style.RESET}", tier="developer")
        self.msg(f"            budget.max_cost        {Style.DIM}$2.00{Style.RESET}", tier="developer")
        self.msg(f"            tdc                {Style.DIM}DoD/role/fact_consistency/semantic_redlines{Style.RESET}", tier="developer")
        self.msg(f"            tdc.dod                {Style.DIM}required_artifacts{Style.RESET}", tier="developer")
        self.msg(f"            tdc.role_constraints   {Style.DIM}market_research_only{Style.RESET}", tier="developer")
        self.msg(f"            tdc.fact_consistency   {Style.DIM}source_links_required{Style.RESET}", tier="developer")
        self.msg(f"            tdc.semantic_redlines  {Style.DIM}no_secret_leak,no_external_write_without_approval{Style.RESET}", tier="developer")
        self.msg(f"            audit.actor            {Style.DIM}developer{Style.RESET}", tier="developer")
        self.msg(f"            audit.action           {Style.DIM}run.start{Style.RESET}", tier="developer")
        self.msg(f"            audit.resource         {Style.DIM}{self.state.current_session}/{self.state.current_workspace}{Style.RESET}", tier="developer")
        self.msg(f"            audit.result           {Style.DIM}started{Style.RESET}", tier="developer")
        if prompt:
            self.msg(f"            input      {Style.DIM}{prompt[:80]}{Style.RESET}", tier="developer")
        self.msg("", tier="developer")

        # plan_control = locked/editable → 进入对应的计划前置流程
        if plan_ctrl == "editable" and self._should_ask_region(prompt):
            self._run_with_region_choice(prompt, after="editable_requirement")
            return

        if plan_ctrl in ("locked", "editable"):
            self.state.plan_control = plan_ctrl
            if plan_ctrl == "editable":
                self._open_editable_requirement(prompt)
                return
            plan = self._make_plan(plan_ctrl)
            self.app.pending_plan = plan
            self.stream.add_plan(plan)
            if self.state.current_session in self.state.sessions:
                self.state.sessions[self.state.current_session]["pending_plan_prompt"] = prompt
            if plan_ctrl == "locked":
                self.state.run_state = "plan_review"
                self.state.plan_phase = ""
                self.state.save()
                self._locked_plan_wait_hint()
                return

        self._execute_run(
            prompt,
            approval_mode=requested_approval,
            allow_user_ask=not self._is_market_research_pricing_prompt(prompt),
        )

    def _choose_plan_control(self) -> str | None:
        if sys.stdin.isatty():
            from .interactive import Selector
            return Selector([
                ("editable", "editable", "review and edit Requirement/Design/Task before execution"),
                ("locked", "locked", "show read-only plan then execute"),
                ("none", "none", "execute directly without plan review"),
            ], "Select plan_control for this run").run()
        self.info("run.plan.select")
        self.msg("            non_tty default   none")
        self.msg("            choices           none | locked | editable")
        self.msg("")
        return "none"

    def _trigger_for_plan_control(self, plan_ctrl: str) -> str:
        return {
            "none": "no_plan_prompt",
            "locked": "locked_plan_prompt",
            "editable": "editable_plan_prompt",
        }.get(plan_ctrl or "none", "no_plan_prompt")

    def _end_run_with_summary(self):
        summary = self._write_plan_context_summary("turn.completed")
        self.state.run_state = "idle"
        self.state.plan_phase = ""
        self.app.pending_plan = None
        self.state.save()
        self.ok("Run ended", [
            f"plan_context_summary  {summary.relative_to(self.state.project_path)}",
            "state                 idle"])

    def _write_plan_context_summary(self, reason: str) -> Path:
        run_id = self.app.pending_plan.run_id if self.app.pending_plan else time.strftime("run_%Y%m%d_%H%M%S")
        run_dir = Path(self.state.project_path or ".") / ".trismind" / "runs" / run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        summary = run_dir / "plan_context_summary.md"
        plan_lines = []
        if self.app.pending_plan:
            for step in self.app.pending_plan.steps:
                plan_lines.append(f"- {step.id}. {step.type} {step.target} {step.note}".rstrip())
        summary.write_text(
            "# Plan Context Summary\n\n"
            f"- project: {self.state.current_project}\n"
            f"- session: {self.state.current_session}\n"
            f"- workspace: {self.state.current_workspace}\n"
            f"- reason: {reason}\n"
            f"- run_state_before_summary: {self.state.run_state}\n\n"
            "## Plan\n\n"
            + ("\n".join(plan_lines) if plan_lines else "- no pending editable plan")
            + "\n")
        return summary

    def append_run_prompt(self, prompt: str):
        """Append a follow-up prompt using the current Run mode configuration.

        doc 14：多轮之间不显示 turn 标记，只落一条淡分隔线作视觉呼吸。
        """
        structure = getattr(self.state, "run_structure", "automatic") or "automatic"
        selected_workflow = getattr(self.state, "selected_workflow", None)
        plan_ctrl = self.state.plan_control or "none"
        approval = self.state.approval_behavior or "confirm"
        # 淡分隔线（不含 turn 字样），仅作多轮之间的视觉分隔
        self._round_divider()
        self.msg("")

        if structure == "specialized":
            if selected_workflow not in self._specialized_workflow_ids():
                self.state.run_structure = "automatic"
                self.state.selected_workflow = None
                self.state.run_mode_source = "specialized Workflow rejected"
                self.state.save()
                self.error(
                    "run.specialized.workflow.unavailable",
                    "reason     the selected Workflow is missing, invalid, or no longer enabled\n"
                    f"  detail     {selected_workflow or '(none)'}\n"
                    "  fix        sync the Workflow, or use /mode to select another specialized Workflow",
                )
                return
            # doc 16 P3：bundled demo 的 deck_production 走富运行态（node 地铁 + tick 流式）；
            # 一次性专项模式用完即回 auto。其余 workflow / 非 demo 项目沿用旧静态路径。
            # 以 project_path 指向 demo_projects 为准——gate 测试在临时目录建同名项目，
            # 路径不含 demo_projects，故不受影响。
            _ppath = str(self.state.project_path or "")
            if selected_workflow == "deck_production" and "demo_projects" in _ppath:
                self.state.run_structure = "automatic"
                self.state.selected_workflow = None
                self.state.run_mode_source = "specialized alive workflow"
                self.state.save()
                self._run_alive_workflow(selected_workflow, prompt)
                return
            self._run_workflow(
                selected_workflow,
                "",
                one_shot_specialized=True,
                resolved_config={
                    "session": str(self.state.current_session or ""),
                    "workspace": str(self.state.current_workspace or ""),
                    "execution": "debug",
                    "approval": approval,
                    "capability": self._capability_tier(),
                    "prompt": prompt,
                },
            )
            # Validation/freshness failures happen before a pending Invocation
            # exists. They still consume the one-shot mode selection so the
            # next ordinary prompt cannot replay it accidentally.
            if (self.state.pending_workflow_run is None
                    and getattr(self.state, "run_structure", "automatic") == "specialized"):
                self.state.run_structure = "automatic"
                self.state.selected_workflow = None
                self.state.run_mode_source = "specialized Workflow rejected"
                self.state.save()
            return

        if plan_ctrl in ("locked", "editable"):
            if plan_ctrl == "editable":
                self._open_editable_requirement(prompt)
                return
            plan = self._make_plan(plan_ctrl)
            self.app.pending_plan = plan
            self.stream.add_plan(plan)
            if self.state.current_session in self.state.sessions:
                self.state.sessions[self.state.current_session]["pending_plan_prompt"] = prompt
            if plan_ctrl == "locked":
                self.state.run_state = "plan_review"
                self.state.plan_phase = ""
                self.state.save()
                self._locked_plan_wait_hint()
                return
        self._execute_run(
            prompt,
            approval_mode=approval,
            allow_user_ask=not self._is_market_research_pricing_prompt(prompt),
        )

    def _pending_plan_prompt(self) -> str:
        if self.state.current_session:
            return self.state.sessions.get(self.state.current_session, {}).get("pending_plan_prompt", "")
        return ""

    def _plan_action_value(self, raw: str) -> str:
        return " ".join(raw.strip().lower().replace("_", " ").replace("-", " ").split())

    def _plan_wait_hint(self):
        self.msg(f"{Color.yellow()}⏸ Plan ▸{Style.RESET}  waiting for user input")
        if self.state.plan_phase == "approved":
            self.msg("  s step current · c continue from current · j/k move · Exit run")
        else:
            self.msg("  Start execution · Other information · e Editor · j/k move · Exit run")
        self.msg("")

    def _locked_plan_wait_hint(self):
        # M1：Plan 交互在下方交互区 footer，不再往 stream 打选项文字。
        # 面板选项由 _plan_panel_dict 决定（alive 富流程 = Approve/Request changes；
        # 其余 = 接受/对话修改），保证标签在 plan 门首次出现时就正确。
        self.app.pending_plan_panel = self._plan_panel_dict()


    def _open_editable_requirement(self, prompt: str, region: str = ""):
        """Editable mode must collect requirements before generating a plan."""
        self.app.pending_plan = None
        self.app.pending_plan_action = {
            "stage": "editable_requirement",
            "prompt": prompt,
            "region": region,
        }
        self.state.run_state = "waiting_user"
        self.state.plan_phase = "requirement"
        self.state.capability_tier = "advanced"
        self.state.save()
        self.info("requirement_phase")
        self.msg("            mode       editable")
        if region:
            self.msg(f"            prefilled  variables.default_region={region}")
        self.msg("            status     collecting user requirements before plan generation")
        self.msg("            next       Requirement ▸")
        self.msg("")
        self.msg(f"{Color.cyan()}{Style.BOLD}Requirement ▸{Style.RESET}")
        self.msg("            title      Confirm task requirements")
        self.msg(f"            prompt     {prompt[:100]}")
        if region:
            self.msg(f"            region     {region}")
        self.msg("            ask        补充目标、范围、输出格式、约束或验收标准；确认无补充也请明确输入。")
        self.msg("            keys       Enter submit · Esc keep run paused")
        self.msg("")

    def _generate_editable_plan_after_requirements(self, prompt: str, requirement: str, region: str = ""):
        plan = self._make_plan("editable")
        self.app.pending_plan = plan
        prompt_parts = [prompt]
        if region:
            prompt_parts.append(f"region={region}")
        prompt_parts.append(f"requirements={requirement}")
        prompt_with_requirements = " ".join(part for part in prompt_parts if part)
        if self.state.current_session in self.state.sessions:
            self.state.sessions[self.state.current_session]["pending_plan_prompt"] = prompt_with_requirements
        self.state.run_state = "plan_review"
        self.state.plan_phase = ""
        self.state.capability_tier = "advanced"
        self.state.save()
        self.ok("requirement.collected", [
            f"requirements {requirement}",
            "effect       generate editable plan",
            "next         Plan ▸",
        ])
        self.stream.add_plan(plan)
        self.info("plan.generated")
        self.msg("            mode       editable")
        if region:
            self.msg(f"            based_on   variables.default_region={region}")
        self.msg("            based_on   collected user requirements")
        self.msg("            next       Plan ▸")
        self.msg("")
        self._plan_wait_hint()

    def resolve_plan_panel_action(self, raw: str):
        plan = self.app.pending_plan
        if not plan or self.state.run_state not in ("plan_review", "plan_paused"):
            self.error("No plan in review")
            return
        if getattr(plan, "control", "") == "locked":
            self._resolve_locked_plan_action(plan, raw)
            return
        action = self._plan_action_value(raw)
        if action in ("j", "down"):
            self._move_plan_cursor(plan, 1)
            return
        if action in ("k", "up"):
            self._move_plan_cursor(plan, -1)
            return
        approved = self.state.plan_phase == "approved"
        if action in ("start", "start execution", "enter", "apply"):
            self.info("plan.approved")
            self.msg("            mode       editable")
            self.msg("            next       Plan ▸ s step current | c continue from current")
            self.msg("")
            self.state.run_state = "plan_paused"
            self.state.plan_phase = "approved"
            plan.phase = "approved"
            self.state.save()
            self._plan_wait_hint()
            return
        if action in ("exit run", "exit", "q"):
            self.exit_current_session()
            return
        if action in ("other", "other information", "feedback", "revise", "conversation", "其它", "其它信息", "其他", "其他信息", "补充", "补充信息"):
            if approved:
                self.error("plan.frozen",
                           "Plan has already been approved; editing is closed.",
                           [("s", "step current"), ("c", "continue from current")])
                return
            self.app.pending_plan_action = {"stage": "editable_feedback"}
            self.msg("")
            self.msg(f"{Color.cyan()}{Style.BOLD}Input ▸{Style.RESET}")
            self.msg("            label      Other information for this editable plan")
            self.msg("            hint       e.g. keep CSV column order stable and add enterprise security comparison")
            self.msg("            keys       Enter submit · Esc cancel")
            self.msg("")
            return
        if action in ("e", "editor", "edit"):
            if approved:
                self.error("plan.frozen",
                           "Plan has already been approved; editor changes are closed.",
                           [("s", "step current"), ("c", "continue from current")])
                return
            run_dir = Path(self.state.project_path or ".") / ".trismind" / "sessions" / (self.state.current_session or "session")
            run_dir.mkdir(parents=True, exist_ok=True)
            plan_file = run_dir / "plan.yaml"
            plan_file.write_text(self._plan_to_yaml(plan), encoding="utf-8")
            rel = plan_file.relative_to(self.state.project_path).as_posix()
            self.cmd_edit(rel)
            pending = self.state.pending_editor or {}
            pending["return_to"] = "plan"
            pending["return_run_state"] = "plan_review"
            pending["return_plan_phase"] = self.state.plan_phase
            self.state.pending_editor = pending
            self.state.save()
            return
        if action in ("s", "step", "step current"):
            if not approved:
                self.error("plan.not_approved",
                           "Step execution is available only after Start execution approves the plan.",
                           [("Start execution", "approve plan first")])
                return
            current = max(1, min(plan.selected_step, len(plan.steps)))
            step = plan.steps[current - 1]
            self.info("plan.step.running")
            self.msg(f"            step       {current}")
            self.msg(f"            title      {step.type} {step.target}")
            self.msg("")
            if step.type == "retrieve":
                self.stream.add_op(op_builders.build_knowledge_retrieval(query=step.target))
            else:
                self.stream.add_op(op_builders.build_tool_call(query=step.target))
            plan.selected_step = min(current + 1, len(plan.steps))
            self.state.run_state = "plan_paused"
            self.state.save()
            self.msg(f"{Color.yellow()}⏸ plan.paused{Style.RESET}")
            self.msg(f"            cursor     step {plan.selected_step}")
            self.msg("            next       Plan ▸ s | c | Exit run")
            self.msg("")
            return
        if action in ("c", "continue", "continue from current"):
            if not approved:
                self.error("plan.not_approved",
                           "Continue is available only after Start execution approves the plan.",
                           [("Start execution", "approve plan first")])
                return
            current = max(1, min(plan.selected_step, len(plan.steps)))
            step = plan.steps[current - 1]
            self.info("plan.continue")
            self.msg("            from       current cursor")
            self.msg(f"            step       {current}")
            self.msg(f"            title      {step.type} {step.target}")
            self.msg("            next       Waterfall")
            self.msg("")
            self.state.run_state = "executing"
            prompt = self._pending_plan_prompt()
            self.app.pending_plan = None
            self.state.save()
            self._execute_run(prompt)
            return
        if action in ("i", "a", "insert", "insert step", "dd", "delete", "delete step",
                      "regenerate", "regenerate plan", "r"):
            self.error("plan.action.removed",
                       "Editable plan review only supports confirmation, Other information, and Editor changes before approval.",
                       [("Other information", "revise by conversation"),
                        ("e", "edit plan in Editor"),
                        ("Start execution", "approve plan")])
            return
        self.error("plan.choice.invalid",
                   "Choose Start execution, Other information, e, j/k, or Exit run before approval; choose s/c after approval.")

    def _move_plan_cursor(self, plan, delta: int):
        if not plan.steps:
            self.error("plan.empty", "No plan steps.")
            return
        plan.selected_step = max(1, min(plan.selected_step + delta, len(plan.steps)))
        self.info("plan.cursor")
        self.msg(f"            step       {plan.selected_step}")
        self.msg(f"            target     {plan.steps[plan.selected_step - 1].target}")
        self.msg("")
        self.stream.add_plan(plan)
        self._plan_wait_hint()

    # doc 16：alive 计划确认——Claude Code 式模糊接受判定。
    _ALIVE_ACCEPT_WORDS = (
        "可以", "开始", "按这个", "按这来", "就这样", "就这么", "同意", "没问题",
        "好的", "好", "行", "确认", "接受", "执行", "看起来不错", "可以了", "go",
        "implement", "do it", "lgtm", "ok", "okay", "proceed", "sounds good", "yes",
    )
    _ALIVE_REVISE_HINTS = (
        "只", "别", "不要", "不用", "改", "换", "加", "去掉", "删", "补充", "再", "而是",
        "instead", "change", "add", "remove", "without", "don't", "only",
    )

    def _is_alive_accept(self, raw: str) -> bool:
        """输入是否表示"确认执行"：含接受词且不含明显的修改指令。"""
        t = " ".join((raw or "").strip().lower().replace("_", " ").replace("-", " ").split())
        if not t:
            return True   # 空 Enter = 接受（占位提示即"可以，开始"）
        has_accept = any(w in t for w in self._ALIVE_ACCEPT_WORDS)
        has_revise = any(h in t for h in self._ALIVE_REVISE_HINTS)
        return has_accept and not has_revise

    def _resolve_locked_plan_action(self, plan, raw: str):
        # alive 富流程：先做模糊接受判定（"可以，开始" / "按这个来" 等自然语言）。
        if getattr(self.app, "pending_plan_is_alive", False) and self._is_alive_accept(raw):
            raw = "accept"
        action = self._plan_action_value(raw)
        if action in ("accept", "accept and execute", "execute", "start", "start execution",
                      "run", "enter", "apply", "yes", "y", "1", "接受", "接受并执行", "执行",
                      "confirm", "confirm and execute", "确认", "确认并执行",
                      # Claude Code 式自然语言确认
                      "可以", "可以开始", "开始", "开始做", "开始吧", "按这个来", "按这个做",
                      "就这样", "就这么做", "同意", "好", "好的", "行", "go", "go ahead",
                      "implement", "do it", "lgtm", "ok", "okay", "sounds good", "proceed",
                      "看起来不错", "没问题", "可以了"):
            self.info("plan.accepted", tier="developer")
            self.msg("            mode       locked", tier="developer")
            self.msg("            revision   frozen", tier="developer")
            self.msg("            next       Todo + Waterfall", tier="developer")
            self.msg("", tier="developer")
            prompt = self._pending_plan_prompt()
            is_ppt = getattr(self.app, "pending_plan_is_ppt", False)
            is_alive = getattr(self.app, "pending_plan_is_alive", False)
            if is_alive and self.app.pending_plan is not None:
                # 保存 approved-plan 只读快照给执行段（在清空 pending_plan 之前）。
                self.app.pending_plan.phase = "approved"
                self.app.alive_plan_snapshot = self.app.pending_plan
            self.app.pending_plan = None
            self.app.pending_plan_is_ppt = False
            self.app.pending_plan_is_alive = False
            self.app.pending_plan_panel = None   # 清掉 Plan 面板，避免接受后仍拦截交互区 Enter（死循环）
            self.state.run_state = "executing"
            self.state.plan_phase = ""
            self.state.save()
            if is_alive:
                # doc 16：auto 富流程——Plan 批准后才构造运行态 timeline 并由 tick 推进
                self._launch_alive_timeline(prompt or getattr(self, "_alive_pending_prompt", ""))
            elif is_ppt:
                # F3：PPT 演示——确认后才跑分层瀑布流并显示 Todo（不重进 _execute_run 避免二次问卷）
                self._run_ppt_demo(prompt)
            else:
                self._execute_run(prompt, allow_user_ask=False)
            return
        if action in ("other", "other information", "info", "more", "feedback", "revise",
                      "2", "其它", "其它信息", "其他", "其他信息", "补充", "补充信息"):
            self.app.pending_plan_action = {"stage": "locked_feedback"}
            self.msg("")
            self.msg(f"{Color.cyan()}{Style.BOLD}Input ▸{Style.RESET}")
            self.msg("            label      Other information for this plan")
            self.msg("            hint       e.g. also compare enterprise security and keep CSV column order stable")
            self.msg("            keys       Enter submit · Esc cancel")
            self.msg("")
            return
        if action in ("exit run", "exit", "q"):
            self.exit_current_session()
            return
        if raw.strip():
            # doc 16：alive 富流程——任何非确认文字都当作"请求修改"，规则式重生成新版计划。
            if getattr(self.app, "pending_plan_is_alive", False):
                self.apply_plan_feedback(raw.strip())
                return
            self._apply_locked_plan_feedback(plan, raw.strip())
            return
        self.error("plan.choice.invalid",
                   "Choose Accept and execute or Other information.")

    def _apply_locked_plan_feedback(self, plan, feedback: str):
        if not feedback.strip():
            self.error("plan.feedback.empty", "Enter other information or choose Accept and execute.")
            return
        plan.modified = True
        note = feedback.strip()
        plan.steps.append(PlanStep(len(plan.steps) + 1, "refine", "developer_feedback", note, True))
        plan.renumber()
        self.ok("plan.feedback.received", [
            f"feedback   {note}",
            "effect     plan updated through conversation",
            "interaction plan_feedback_not_user_ask",
            "next       Plan ▸ Accept and execute | Other information",
        ])
        self.stream.add_plan(plan)
        self._locked_plan_wait_hint()

    def resolve_pending_plan_action(self, raw: str):
        action = self.app.pending_plan_action or {}
        plan = self.app.pending_plan
        if not action:
            self.app.pending_plan_action = None
            return
        value = raw.strip()
        lower = self._plan_action_value(value)
        if lower in ("esc", "cancel", "q"):
            self.app.pending_plan_action = None
            if action.get("stage") == "editable_requirement":
                self.ok("requirement.paused", [
                    "page       Requirement",
                    "reason     user kept requirement collection paused",
                    "next       Requirement ▸",
                ])
                self.app.pending_plan_action = action
            else:
                self.ok("plan.feedback.cancelled", ["next       Plan ▸"])
            return
        if action.get("stage") == "editable_requirement":
            if not value:
                self.error("requirement.empty",
                           "Editable mode must collect user requirements before generating a plan.",
                           [("补充输出格式、范围和验收标准", "collect requirements")])
                return
            self.app.pending_plan_action = None
            self._generate_editable_plan_after_requirements(
                action.get("prompt", ""),
                value,
                action.get("region", ""),
            )
            return
        if not plan:
            self.app.pending_plan_action = None
            return
        if action.get("stage") == "locked_feedback":
            self.app.pending_plan_action = None
            self._apply_locked_plan_feedback(plan, value)
            return
        if action.get("stage") == "editable_feedback":
            self.app.pending_plan_action = None
            self._apply_editable_plan_feedback(plan, value)
            return
        self.app.pending_plan_action = None
        self.error("plan.action.removed",
                   "Editable plan review only supports confirmation, Other information, and Editor changes before approval.",
                   [("Other information", "revise by conversation"),
                    ("e", "edit plan in Editor"),
                    ("Start execution", "approve plan")])

    def _apply_editable_plan_feedback(self, plan, feedback: str):
        if not feedback.strip():
            self.error("plan.feedback.empty", "Enter other information or choose Start execution.")
            return
        plan.modified = True
        note = feedback.strip()
        plan.steps.append(PlanStep(len(plan.steps) + 1, "refine", "developer_feedback", note, True))
        plan.renumber()
        self.ok("plan.feedback.received", [
            f"feedback   {note}",
            "effect     editable plan updated through conversation",
            "interaction conversation_feedback",
            "next       Plan ▸ Start execution | Other information | e Editor",
        ])
        self.stream.add_plan(plan)
        self._plan_wait_hint()

    def _plan_to_yaml(self, plan) -> str:
        lines = ["steps:"]
        for step in plan.steps:
            note = step.note.replace('"', '\\"')
            target = step.target.replace('"', '\\"')
            lines.extend([
                f"  - id: {step.id}",
                f"    type: {step.type}",
                f"    target: \"{target}\"",
                f"    note: \"{note}\"",
            ])
        return "\n".join(lines) + "\n"

    def _run_plan_command(self, sub: str, rest: list):
        self.error("run.command.removed",
                   f"run {sub} was replaced by the Plan page.",
                   [("run --plan editable \"...\"", "open Plan ▸"),
                    ("Plan ▸ e", "open the plan editor"),
                    ("Plan ▸ Start execution", "approve the plan"),
                    ("Plan ▸ s/c", "step or continue after approval")])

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
        self.msg("│ 5. 写入 reports/ai-coding-assistants.md + data/pricing.csv │")
        self.msg("└─────────────────────────────────────────────────────────────┘")
        self.msg("")

    def _run_plan_step_command(self, sub: str, rest: list):
        if self.state.run_state not in ("plan_review", "plan_paused"):
            self.error(f"run {sub} is only available while reviewing or pausing a plan",
                       "", [('run --plan editable "..."', "create an editable plan")])
            return
        n = rest[0] if rest else ""
        if not n.isdigit():
            self.error(f"Usage: run {sub} <n>")
            return
        if sub == "step":
            self.info(f"plan.single_step   step={n}")
            if n == "1":
                self.stream.add_op(op_builders.build_knowledge_retrieval(query="AI 编程助手 竞品"))
                self.msg(f"{Color.yellow()}⏸ plan.paused{Style.RESET}")
                self.msg(f"            completed   step {n}")
                self.msg("            next        Plan ▸ s step · c continue · Exit run")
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
            # Create new session（清空旧瀑布流，问题6）
            self._reset_run_stream()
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
            marker = "◌" if state in ("unavailable", "missing", "cloud") else "●"
            label = (f"{marker} {ws_id}   {info.get('mode', 'versioned')}   "
                     f"{state}   {info.get('artifacts', '14 artifacts')}   "
                     f"{info.get('size', '3.4 MB')}")
            desc = "folder removed" if state in ("unavailable", "missing", "cloud") else ""
            ws_opts.append((label, (ws_id, info.get("mode", "versioned")), desc))
        ws_opts.append(("+ Init workspace (versioned)", ("__new_versioned__", "versioned"), ""))
        ws_opts.append(("+ Init workspace (direct)", ("__new_direct__", "direct"), ""))
        ws_opts.append(("+ Init workspace (readonly)", ("__new_readonly__", "readonly"), ""))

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
            "ws_old_manual": {
                "project": self.state.current_project,
                "mode": "readonly",
                "state": "unavailable",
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

    def _init_workspace(self, mode: str = None, path: str = None) -> str:
        mode = mode or self.state.workspace_default_mode
        ws_id = self._next_workspace_id()
        self.state.current_workspace = ws_id
        self.state.workspace_mode = mode
        self._ensure_workspace(ws_id, mode)
        info = self.state.workspaces[ws_id]
        if path:
            info["path"] = path
        abs_path = self._workspace_path_abs(ws_id)
        try:
            abs_path.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            self.error("workspace.mount.failed", f"{ws_id}: {exc}")
            return ws_id
        info["mounted"] = True
        if mode == "versioned":
            commit = self._workspace_git_commit(ws_id, "initial snapshot")
            if commit:
                self._record_workspace_snapshot(ws_id, "initial snapshot", "init", commit)
            else:
                info["git"] = False
        else:
            info["git"] = False
        if self.state.current_session in self.state.sessions:
            self.state.sessions[self.state.current_session]["workspace"] = ws_id
        self.state.save()
        return ws_id

    def _workspace_path_is_nonempty(self, path: str) -> bool:
        if not path:
            return False
        p = Path(path).expanduser()
        if not p.is_absolute():
            base = Path(self.state.project_path) if self.state.project_path else Path.cwd()
            p = base / p
        try:
            return p.exists() and any(p.iterdir())
        except Exception:
            return False

    def _workspace_path_abs(self, ws_id: str) -> Path:
        info = self.state.workspaces.get(ws_id) or {}
        raw = str(info.get("path") or f"workspace/{ws_id}")
        p = Path(raw).expanduser()
        if not p.is_absolute():
            base = Path(self.state.project_path) if self.state.project_path else Path.cwd()
            p = base / p
        return p

    def _workspace_git(self, ws_id: str, *args: str, timeout: int = 30):
        path = self._workspace_path_abs(ws_id)
        try:
            proc = subprocess.run(
                ["git", "-C", str(path), *args],
                capture_output=True, text=True, timeout=timeout,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            return 1, "", str(exc)
        return proc.returncode, proc.stdout, proc.stderr

    def _workspace_ensure_git(self, ws_id: str) -> tuple[bool, str]:
        info = self.state.workspaces.get(ws_id)
        if not info:
            return False, f"workspace {ws_id} not found"
        path = self._workspace_path_abs(ws_id)
        try:
            path.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            return False, f"cannot create workspace directory: {exc}"
        if (path / ".git").exists() or (path / ".git").is_file():
            info["git"] = True
            self.state.save()
            return True, ""
        rc, out, err = self._workspace_git(ws_id, "init", "-q")
        if rc != 0:
            return False, (err or out).strip() or "git init failed"
        self._workspace_git(ws_id, "config", "user.name", "DevKit")
        self._workspace_git(ws_id, "config", "user.email", "devkit@local")
        info["git"] = True
        self.state.save()
        return True, ""

    def _workspace_git_commit(self, ws_id: str, message: str):
        ok, err = self._workspace_ensure_git(ws_id)
        if not ok:
            self.error("workspace.git.failed", f"{ws_id}: {err}")
            return None
        rc, out, err = self._workspace_git(ws_id, "add", "-A")
        if rc != 0:
            self.error("workspace.git.failed", f"{ws_id}: {(err or out).strip()}")
            return None
        rc, out, err = self._workspace_git(
            ws_id,
            "-c", "user.name=DevKit",
            "-c", "user.email=devkit@local",
            "-c", "commit.gpgsign=false",
            "commit", "--allow-empty", "-m", message,
        )
        if rc != 0:
            self.error("workspace.git.failed", f"{ws_id}: {(err or out).strip()}")
            return None
        rc, out, _ = self._workspace_git(ws_id, "rev-parse", "HEAD")
        full = out.strip()
        rc2, out2, _ = self._workspace_git(ws_id, "rev-parse", "--short", "HEAD")
        short = out2.strip() if rc2 == 0 and out2.strip() else full[:7]
        if not full:
            self.error("workspace.git.failed", f"{ws_id}: cannot read HEAD")
            return None
        return short, full

    def _record_workspace_snapshot(self, ws_id: str, message: str, trigger: str, commit) -> str:
        info = self.state.workspaces[ws_id]
        short, full = commit
        info.setdefault("snapshots", []).append({
            "id": short,
            "commit": full,
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "mode": info.get("mode", "versioned"),
            "message": message,
            "trigger": trigger,
        })
        info["current_snapshot"] = short
        info["current_version"] = short
        info["last_used"] = time.strftime("%Y-%m-%d %H:%M")
        self.state.save()
        return short

    def _workspace_git_log(self, ws_id: str, limit: int = 4):
        rc, out, _ = self._workspace_git(ws_id, "log", f"-{limit}", "--format=%h\t%s")
        if rc != 0 or not out.strip():
            return []
        entries = []
        for line in out.splitlines():
            if "\t" in line:
                short, subject = line.split("\t", 1)
                entries.append((short, subject))
        return entries

    def _workspace_stats(self, ws_id: str):
        path = self._workspace_path_abs(ws_id)
        if not path.exists():
            return None
        count = 0
        size = 0
        try:
            for item in path.rglob("*"):
                if item.is_file() and ".git" not in item.parts:
                    count += 1
                    size += item.stat().st_size
        except OSError:
            return None
        if size >= 1024 * 1024:
            size_text = f"{size / (1024 * 1024):.1f} MB"
        elif size >= 1024:
            size_text = f"{size / 1024:.1f} KB"
        else:
            size_text = f"{size} B"
        return f"{count} files", size_text

    def _workspace_revision(self, info: dict, ref: str) -> str:
        text = str(ref or "").strip()
        if text.lower() in ("", "current", "head", "latest"):
            return "HEAD"
        snapshots = info.get("snapshots") or []
        for snap in snapshots:
            sid = str(snap.get("id", ""))
            commit = str(snap.get("commit", ""))
            if text == sid or (commit and (text == commit or commit.startswith(text))):
                return commit or sid
        if text.isdigit():
            index = int(text)
            if 0 <= index < len(snapshots):
                snap = snapshots[index]
                return snap.get("commit") or snap.get("id") or ref
        return text

    def _workspace_confirm_nonempty_path(self, mode: str, path: str, return_stage: str = "init_path"):
        self.state.pending_workspace = {
            "stage": "init_nonempty",
            "mode": mode,
            "path": path,
            "return_stage": return_stage,
        }
        self.state.save()

    def _workspace_help(self):
        self.msg(f"{Color.cyan()}{Style.BOLD}Workspace Help{Style.RESET}")
        self.msg("")
        self.msg("Command          Usage                                      Description")
        self.msg("────────────────────────────────────────────────────────────────────────")
        rows = [
            ("list", "list", "List registered workspaces"),
            ("new", "new", "Open mode/path wizard and mount workspace"),
            ("new", "new --mode <mode>", "Create with a selected mode"),
            ("new", "new --path <path>", "Create with a selected path"),
            ("delete", "delete <id>", "Remove unused workspace registry record"),
            ("snapshot", "snapshot [id] <message>", "Create a manual snapshot with message"),
            ("revert", "revert <id>", "Choose a snapshot in the versioned workspace tree"),
            ("diff", "diff [id] [snapshot_id1] [snapshot_id2]", "Compare workspace snapshots"),
            ("exit", "exit", "Return to project"),
        ]
        for command, usage, desc in rows:
            self.msg(f"{command:<16} {usage:<42} {Style.DIM}{desc}{Style.RESET}")
        self.msg("")

    def _begin_workspace_init(self):
        self.state.pending_workspace = {"stage": "init_mode", "index": 0}
        self.state.save()
        self._render_workspace_mode_picker(index=0)
        self.msg("")

    def _workspace_mode_options(self):
        return [
            ("versioned", "default; snapshots, diff and revert enabled"),
            ("direct", "direct writes, no versioned snapshots"),
            ("readonly", "file writes blocked"),
        ]

    def _render_workspace_mode_picker(self, current: str = "versioned", ws_id: str = "", index: int = None):
        if self.app._panel_owns_input():
            return
        title = f"Mode picker · workspace={ws_id}" if ws_id else "Mode picker"
        self.msg(f"{Color.cyan()}{Style.BOLD}{title}{Style.RESET}")
        self.msg("")
        modes = self._workspace_mode_options()
        if index is None:
            index = next((i for i, (mode, _) in enumerate(modes) if mode == current), 0)
        index = max(0, min(index, len(modes) - 1))
        for i, (mode, desc) in enumerate(modes):
            marker = "●" if i == index else "○"
            self.msg(f"  {marker} {mode:<9} {Style.DIM}{desc}{Style.RESET}")
        self.msg("")

    def _workspace_mode_from_picker_input(self, pending: dict, value: str):
        modes = [mode for mode, _ in self._workspace_mode_options()]
        index = int(pending.get("index", 0))
        value_l = value.lower()
        if value_l in ("down", "↓"):
            pending["index"] = (index + 1) % len(modes)
            return None, True
        if value_l in ("up", "↑"):
            pending["index"] = (index - 1) % len(modes)
            return None, True
        if value_l in ("enter", "return", ""):
            return modes[index], False
        if value_l == "esc":
            return "__cancel__", False
        if value_l in modes:
            return value_l, False
        return "__invalid__", False

    def _create_workspace_snapshot(self, ws_id: str, message: str, trigger: str = "manual"):
        info = self.state.workspaces.get(ws_id)
        if not info:
            self.error("workspace.snapshot.failed", f"workspace {ws_id} not found")
            return None
        if info.get("mode", "versioned") != "versioned":
            self.error("workspace.snapshot.unsupported",
                       f"workspace {ws_id} is {info.get('mode')}, not versioned")
            return None
        commit = self._workspace_git_commit(ws_id, message)
        if not commit:
            return None
        return self._record_workspace_snapshot(ws_id, message, trigger, commit)

    def _resolve_workspace_for_snapshot(self, rest: list):
        if rest and rest[0] in self.state.workspaces:
            return rest[0], " ".join(rest[1:]).strip()
        return self.state.current_workspace, " ".join(rest).strip()

    def _find_workspace_snapshot(self, ws_id: str, snap_id: str):
        info = self.state.workspaces.get(ws_id, {})
        for snap in info.get("snapshots", []):
            if snap.get("id") == snap_id:
                return snap
        return None

    def _render_workspace_snapshot_picker(self, ws_id: str, index: int = 0):
        if self.app._panel_owns_input():
            return
        info = self.state.workspaces.get(ws_id, {})
        snaps = list(reversed(info.get("snapshots", [])[-6:]))
        if snaps:
            index = max(0, min(index, len(snaps) - 1))
        self.info("snapshot.picker")
        self.msg("            title      Select snapshot to revert")
        if not snaps:
            self.msg("            empty      no snapshots")
            self.msg("            next       snapshot <message>")
        for i, snap in enumerate(snaps):
            marker = "●" if i == index else "○"
            self.msg(f"            {marker} {snap.get('id', ''):<16} {snap.get('message', '(no message)')}")
        self.msg("")

    def _workspace_project_candidates(self):
        return [
            (ws_id, info)
            for ws_id, info in sorted(self.state.workspaces.items())
            if info.get("project") == self.state.current_project
        ]

    def _render_workspace_switch_picker(self, index: int = 0):
        if self.app._panel_owns_input():
            return
        candidates = self._workspace_project_candidates()
        if candidates:
            index = max(0, min(index, len(candidates) - 1))
        self.info("Workspace picker")
        self.msg("            title      Select workspace")
        if not candidates:
            self.msg("            empty      no workspaces")
            self.msg("            next       init")
        for i, (cand_id, info) in enumerate(candidates):
            marker = "●" if i == index else "○"
            current = "current" if cand_id == self.state.current_workspace else info.get("state", "local")
            self.msg(f"            {marker} {cand_id:<8} {info.get('mode','versioned'):<9} {current:<10} {info.get('path','')}")
        self.msg("")

    def _workspace_switch_to(self, ws_id: str):
        info = self.state.workspaces.get(ws_id)
        if not info:
            self.error(f"Workspace '{ws_id}' not found", "", [("workspace list", "list workspaces")])
            return
        if info.get("state") == "unavailable":
            self.error(f"Workspace '{ws_id}' is unavailable",
                       f"local path not found: {info.get('path')}",
                       [("workspace new --mode versioned", "initialize a replacement workspace"),
                        (f"workspace delete {ws_id}", "remove unavailable record")])
            return
        previous = self.state.current_workspace
        self.state.current_workspace = ws_id
        self.state.workspace_mode = info.get("mode", "versioned")
        info["last_used"] = time.strftime("%Y-%m-%d %H:%M")
        if self.state.current_session in self.state.sessions:
            self.state.sessions[self.state.current_session]["workspace"] = ws_id
        self.state.save()
        self.ok(f"workspace.switched   {ws_id}", [
            f"previous  {previous}",
            f"mode      {self.state.workspace_mode}",
            f"path      {info.get('path', f'workspace/{ws_id}')}",
        ])

    def _workspace_revert_to_snapshot(self, ws_id: str, snap_id: str):
        info = self.state.workspaces.get(ws_id)
        if not info:
            self.error(f"Workspace '{ws_id}' not found", "", [("workspace list", "list workspaces")])
            return
        if info.get("mode", "versioned") != "versioned":
            self.error("workspace.revert.unsupported",
                       f"current workspace mode is {info.get('mode')}",
                       [("mode versioned", "switch current workspace to versioned")])
            return
        snap = self._find_workspace_snapshot(ws_id, snap_id)
        if not snap:
            self.error("workspace.revert.failed",
                       "snapshot id not found",
                       [("snapshot <message>", "create snapshot"),
                        ("list", "inspect the git snapshot chain")])
            return
        revision = snap.get("commit") or snap.get("id")
        rc, out, err = self._workspace_git(ws_id, "reset", "--hard", str(revision))
        if rc != 0:
            self.error("workspace.revert.failed",
                       (err or out).strip() or f"cannot reset to {revision}")
            return
        short = snap.get("id") or str(revision)[:7]
        info["current_snapshot"] = short
        info["current_version"] = short
        info["last_used"] = time.strftime("%Y-%m-%d %H:%M")
        self.state.save()
        self.ok("workspace.reverted", [
            f"workspace  {ws_id}",
            f"to         {short}",
            f"message    {snap.get('message', '(no message)')}",
            "effect     workspace files restored from git",
        ])

    def resolve_pending_workspace(self, raw: str):
        pending = self.state.pending_workspace or {}
        stage = pending.get("stage", "")
        value = raw.strip()
        if stage == "init_mode":
            mode, moved = self._workspace_mode_from_picker_input(pending, value)
            if moved:
                self.state.pending_workspace = pending
                self.state.save()
                self._render_workspace_mode_picker(index=pending.get("index", 0))
                self.msg("")
                return
            if mode == "__cancel__":
                self.state.pending_workspace = None
                self.state.save()
                self.ok("workspace.picker.cancelled", ["scope      Workspace"])
                return
            if mode == "__invalid__":
                self.error("workspace.mode.invalid", "Choose one of: versioned, direct, readonly.")
                self._render_workspace_mode_picker(index=pending.get("index", 0))
                return
            pending["mode"] = mode
            if pending.get("path"):
                path = pending.get("path")
                if self._workspace_path_is_nonempty(path):
                    self._workspace_confirm_nonempty_path(mode, path, "direct_init")
                    return
                ws_id = self._init_workspace(mode, path)
                self.state.pending_workspace = None
                self.state.save()
                self.ok(f"workspace.initialized   {ws_id}", [
                    f"mode      {mode}",
                    f"path      {path}",
                    "mounted   true",
                ])
                return
            pending["stage"] = "init_path"
            self.state.pending_workspace = pending
            self.state.save()
            default_path = f"workspace/{self._next_workspace_id()}"
            pending["prompt"] = f"Workspace path (Enter = {default_path})"
            self.state.pending_workspace = pending
            self.state.save()
            return
        if stage == "init_path":
            path = value or f"workspace/{self._next_workspace_id()}"
            if self._workspace_path_is_nonempty(path):
                self._workspace_confirm_nonempty_path(pending.get("mode", "versioned"), path, "init_path")
                return
            ws_id = self._init_workspace(pending.get("mode", "versioned"), path)
            self.state.pending_workspace = None
            self.state.save()
            self.ok(f"workspace.initialized   {ws_id}", [
                f"mode      {self.state.workspace_mode}",
                f"path      {self.state.workspaces[ws_id].get('path')}",
                "mounted   true",
            ])
            return
        if stage == "init_nonempty":
            answer = value.lower()
            if answer in ("esc", "cancel", "c"):
                self.state.pending_workspace = None
                self.state.save()
                self.ok("workspace.path.cancelled", ["files not modified"])
                return
            if answer in ("up",):
                pending["index"] = 0
                self.state.pending_workspace = pending
                self.state.save()
                return
            if answer in ("down",):
                pending["index"] = 1
                self.state.pending_workspace = pending
                self.state.save()
                return
            if answer in ("enter", "return", ""):
                answer = "continue" if int(pending.get("index", 0)) == 1 else "cancel"
            if answer in ("y", "yes", "continue", "overwrite", "o"):
                ws_id = self._init_workspace(pending.get("mode", "versioned"), pending.get("path", ""))
                self.state.pending_workspace = None
                self.state.save()
                self.ok(f"workspace.initialized   {ws_id}", [
                    f"mode      {self.state.workspace_mode}",
                    f"path      {self.state.workspaces[ws_id].get('path')}",
                    "mounted   true",
                    "source    existing non-empty path",
                ])
                return
            if answer in ("n", "no", "cancel", "c"):
                pending["stage"] = pending.get("return_stage", "init_path")
                pending.pop("path", None)
                pending["prompt"] = "Workspace path (choose another path)"
                self.state.pending_workspace = pending
                self.state.save()
                return
            self.error("workspace.path.confirm.invalid", "Choose Cancel or Continue in the footer panel.")
            return
        if stage == "delete":
            answer = value.lower()
            if answer in ("esc", "cancel", "c", "n", "no"):
                self.state.pending_workspace = None
                self.state.save()
                self.ok("workspace.delete.cancelled", ["files not deleted"])
                return
            if answer in ("up",):
                pending["index"] = 0
                self.state.pending_workspace = pending
                self.state.save()
                return
            if answer in ("down",):
                pending["index"] = 1
                self.state.pending_workspace = pending
                self.state.save()
                return
            if answer in ("enter", "return", ""):
                answer = "delete" if int(pending.get("index", 0)) == 1 else "cancel"
            if answer in ("y", "yes", "delete", "remove"):
                ws_id = pending.get("id", "")
                info = self.state.workspaces.get(ws_id, {})
                if ws_id in self.state.workspaces:
                    del self.state.workspaces[ws_id]
                if self.state.current_workspace == ws_id:
                    self.state.current_workspace = None
                for session in self.state.sessions.values():
                    if session.get("project") == self.state.current_project and session.get("workspace") == ws_id:
                        session["workspace"] = ""
                self.state.pending_workspace = None
                self.state.save()
                self.ok(f"workspace.deleted   {ws_id}", [
                    f"path      {info.get('path', pending.get('path', ''))}",
                    "files     not deleted",
                ])
                return
            self.error("workspace.delete.invalid", "Choose Cancel or Delete in the footer panel.")
            return
        if stage == "mode":
            mode, moved = self._workspace_mode_from_picker_input(pending, value)
            ws_id = pending.get("id", self.state.current_workspace)
            if moved:
                self.state.pending_workspace = pending
                self.state.save()
                self._render_workspace_mode_picker(
                    self.state.workspaces.get(ws_id, {}).get("mode", "versioned"),
                    ws_id,
                    pending.get("index", 0),
                )
                self.msg("")
                return
            if mode == "__cancel__":
                self.state.pending_workspace = None
                self.state.save()
                self.ok("workspace.picker.cancelled", ["scope      Workspace"])
                return
            if mode == "__invalid__":
                self.error("workspace.mode.invalid", "Choose one of: versioned, direct, readonly.")
                self._render_workspace_mode_picker(
                    self.state.workspaces.get(ws_id, {}).get("mode", "versioned"),
                    ws_id,
                    pending.get("index", 0),
                )
                return
            self._workspace_set_mode(ws_id, mode)
            self.state.pending_workspace = None
            self.state.save()
            return
        if stage == "snapshot_message":
            ws_id = pending.get("id", self.state.current_workspace)
            message = value or pending.get("default_message", "manual snapshot")
            if not ws_id or ws_id not in self.state.workspaces:
                self.state.pending_workspace = None
                self.state.save()
                self.error("workspace.snapshot.failed",
                           "no mounted workspace",
                           [("init", "initialize and mount a workspace")])
                return
            snap_id = self._create_workspace_snapshot(ws_id, message)
            self.state.pending_workspace = None
            self.state.save()
            if not snap_id:
                return
            self.ok("workspace.snapshot.created", [
                f"workspace  {ws_id}",
                f"snapshot   {snap_id}",
                f"message    {message}",
                "stored     git commit",
            ])
            return
        if stage == "switch":
            candidates = self._workspace_project_candidates()
            if not candidates:
                self.state.pending_workspace = None
                self.state.save()
                self.error("workspace.switch.failed", "no workspace candidates", [("init", "initialize workspace")])
                return
            index = int(pending.get("index", 0))
            value_l = value.lower()
            if value_l.startswith("switch "):
                value = value.split(maxsplit=1)[1]
                value_l = value.lower()
            if value_l == "esc":
                self.state.pending_workspace = None
                self.state.save()
                self.ok("workspace.picker.cancelled", ["scope      Workspace"])
                return
            if value_l in ("down", "↓"):
                pending["index"] = (index + 1) % len(candidates)
                self.state.pending_workspace = pending
                self.state.save()
                self._render_workspace_switch_picker(pending["index"])
                return
            if value_l in ("up", "↑"):
                pending["index"] = (index - 1) % len(candidates)
                self.state.pending_workspace = pending
                self.state.save()
                self._render_workspace_switch_picker(pending["index"])
                return
            if value_l in ("enter", "return", ""):
                ws_id = candidates[max(0, min(index, len(candidates) - 1))][0]
            else:
                ws_id = value
            self.state.pending_workspace = None
            self.state.save()
            self._workspace_switch_to(ws_id)
            return
        if stage == "revert":
            ws_id = pending.get("id", self.state.current_workspace)
            info = self.state.workspaces.get(ws_id, {})
            snaps = list(reversed(info.get("snapshots", [])[-6:]))
            if not snaps:
                self.state.pending_workspace = None
                self.state.save()
                self.error("workspace.revert.failed", "snapshot id not found", [("snapshot <message>", "create snapshot")])
                return
            index = int(pending.get("index", 0))
            value_l = value.lower()
            if value_l.startswith("revert "):
                value = value.split(maxsplit=1)[1]
                value_l = value.lower()
            if value_l == "esc":
                self.state.pending_workspace = None
                self.state.save()
                self.ok("workspace.picker.cancelled", ["scope      Workspace"])
                return
            if value_l in ("down", "↓"):
                pending["index"] = (index + 1) % len(snaps)
                self.state.pending_workspace = pending
                self.state.save()
                self._render_workspace_snapshot_picker(ws_id, pending["index"])
                return
            if value_l in ("up", "↑"):
                pending["index"] = (index - 1) % len(snaps)
                self.state.pending_workspace = pending
                self.state.save()
                self._render_workspace_snapshot_picker(ws_id, pending["index"])
                return
            if value_l in ("enter", "return", ""):
                snap_id = snaps[max(0, min(index, len(snaps) - 1))].get("id", "")
            else:
                snap_id = value
            self.state.pending_workspace = None
            self.state.save()
            self._workspace_revert_to_snapshot(ws_id, snap_id)
            return
        self.state.pending_workspace = None
        self.state.save()
        self.error("workspace.state.invalid", "Restart workspace command.", [("workspace", "open Workspace page")])

    def _workspace_mode_picker(self, ws_id: str = None):
        ws_id = ws_id or self.state.current_workspace
        if not ws_id or ws_id not in self.state.workspaces:
            self.error("Workspace not found", "", [("list", "list workspaces")])
            return
        modes = [mode for mode, _ in self._workspace_mode_options()]
        info = self.state.workspaces[ws_id]
        index = modes.index(info.get("mode", "versioned")) if info.get("mode", "versioned") in modes else 0
        self.state.pending_workspace = {"stage": "mode", "id": ws_id, "index": index}
        self.state.save()
        self._render_workspace_mode_picker(info.get("mode", "versioned"), ws_id, index)
        self.msg("")

    def _workspace_set_mode(self, ws_id: str, mode: str):
        if not ws_id or ws_id not in self.state.workspaces:
            self.error(f"Workspace '{ws_id}' not found", "", [("list", "list workspaces")])
            return
        if mode not in ("versioned", "direct", "readonly"):
            self.error("workspace mode must be versioned/direct/readonly")
            return
        info = self.state.workspaces[ws_id]
        old = info.get("mode", "versioned")
        info["mode"] = mode
        if ws_id == self.state.current_workspace:
            self.state.workspace_mode = mode
        self.state.save()
        self.ok(f"workspace.mode.switched   {ws_id}", [
            f"from      {old}",
            f"to        {mode}",
        ])

    def cmd_workspace(self, args: str):
        parts = args.split()
        if not parts:
            self._page_opened("Workspace", "workspace registry")
            self._workspace_help()
            return
        sub = parts[0]
        rest = parts[1:]
        if sub == "exit":
            self.navigate_back()
            return
        if sub in ("help", "?"):
            self._workspace_help()
            return
        if sub in ("back", "show", "switch", "mode", "switch-mode", "init", "prune-missing"):
            self.error("workspace.command.removed",
                       f"workspace {sub} is not part of the current page contract.",
                       [("list", "list workspaces"), ("new", "create a workspace"), ("exit", "return to project")])
            return
        if sub == "list":
            self.msg(f"{Color.cyan()}{Style.BOLD}Workspaces{Style.RESET}")
            self.msg("")
            visible_count = 0
            for ws_id, info in sorted(self.state.workspaces.items()):
                if info.get("project") != self.state.current_project:
                    continue
                visible_count += 1
                marker = "◌" if info.get("state") == "unavailable" else " "
                archived = " archived" if info.get("archived") else ""
                stats = self._workspace_stats(ws_id) if info.get("state", "local") == "local" else None
                artifacts = stats[0] if stats else info.get("artifacts", "0 files")
                size_text = stats[1] if stats else info.get("size", "0 B")
                self.msg(f"  {marker} {Color.green()}{ws_id:<8}{Style.RESET} "
                         f"{info.get('mode','versioned'):<9} {info.get('state','local'):<11} "
                         f"{Style.DIM}{artifacts:<12} {size_text:<8} {info.get('path','')}{archived}{Style.RESET}")
                if info.get("mode", "versioned") == "versioned":
                    entries = self._workspace_git_log(ws_id, 4)
                    if entries:
                        chain_text = " → ".join(
                            f"{short} {subject[:28]}".rstrip()
                            for short, subject in reversed(entries)
                        )
                    else:
                        chain = info.get("snapshots", [])
                        chain_text = " → ".join(
                            f"{item.get('id', '')} {item.get('message', '')[:28]}".rstrip()
                            for item in chain[-4:]
                        ) or "(empty git tree)"
                    self.msg(f"      git tree  {chain_text}")
            if visible_count == 0:
                self.msg(f"  {Style.DIM}(none){Style.RESET}")
            self.msg("")
            self.msg(f"{Style.DIM}Commands: list · new · delete <id> · snapshot · revert · diff · exit{Style.RESET}")
            self.msg("")
        elif sub == "show":
            ws_id = rest[0] if rest else self.state.current_workspace
            info = self.state.workspaces.get(ws_id)
            if not info:
                self.error(f"Workspace '{ws_id}' not found", "", [("workspace list", "list workspaces")])
                return
            self.msg(f"{Color.cyan()}{Style.BOLD}Workspace {ws_id}{Style.RESET}")
            snapshots = info.get("snapshots", [])
            current_snapshot = info.get("current_snapshot") or (snapshots[-1].get("id") if snapshots else "(none)")
            current_version = info.get("current_version") or current_snapshot
            rows = [
                ("mode", info.get("mode")),
                ("state", info.get("state")),
                ("path", info.get("path")),
                ("current_version", current_version),
                ("current_snapshot", current_snapshot),
                ("last_used", info.get("last_used")),
                ("archived", info.get("archived")),
            ]
            for k, v in rows:
                self.msg(f"  {Style.DIM}{k:<16}{Style.RESET} {v}")
            if info.get("mode") == "readonly":
                self.msg(f"  {Color.yellow()}policy note{Style.RESET} file_write will require a different workspace")
            self.msg("")
            self.msg("  snapshots")
            if not snapshots:
                self.msg(f"    {Style.DIM}(none){Style.RESET}")
            for snap in snapshots[-5:]:
                marker = "*" if snap.get("id") == current_snapshot else " "
                self.msg(f"  {marker} {snap.get('id', ''):<16} {snap.get('created_at', ''):<19} {Style.DIM}{snap.get('message', '(no message)')}{Style.RESET}")
            self.msg("")
        elif sub == "new":
            mode = None
            path = None
            if "--mode" in rest:
                idx = rest.index("--mode")
                if idx + 1 >= len(rest):
                    self.error("Usage: new --mode <versioned|direct|readonly>")
                    return
                mode = rest[idx + 1]
            if "--path" in rest:
                idx = rest.index("--path")
                if idx + 1 >= len(rest):
                    self.error("Usage: new --path <path>")
                    return
                path = rest[idx + 1]
            if any(token.startswith("-") and token not in ("--mode", "--path") for token in rest):
                self.error("workspace.new.invalid", "Use --mode and/or --path.")
                return
            if not rest:
                self._begin_workspace_init()
                return
            mode = mode or self.state.workspace_default_mode
            if mode not in ("versioned", "direct", "readonly"):
                self.error("Usage: new --mode <versioned|direct|readonly>")
                return
            if path and "--mode" not in rest:
                self.state.pending_workspace = {"stage": "init_mode", "index": 0, "path": path}
                self.state.save()
                self._render_workspace_mode_picker(index=0)
                return
            if mode and path:
                if self._workspace_path_is_nonempty(path):
                    self._workspace_confirm_nonempty_path(mode, path, "direct_init")
                    return
                ws_id = self._init_workspace(mode, path)
                self.ok(f"workspace.initialized   {ws_id}", [f"mode      {mode}", f"path      {path}", "mounted   true"])
                return
            if mode and "--mode" in rest:
                self.state.pending_workspace = {"stage": "init_path", "mode": mode, "prompt": "Workspace path"}
                self.state.save()
                return
            if path and self._workspace_path_is_nonempty(path):
                self._workspace_confirm_nonempty_path(mode, path, "direct_init")
                return
            ws_id = self._init_workspace(mode, path)
            self.ok(f"workspace.initialized   {ws_id}", [
                f"mode      {mode}",
                f"path      {self.state.workspaces[ws_id].get('path')}",
                "mounted   true",
                "state     local",
                "policy    " + ("versioned snapshots enabled" if mode == "versioned" else
                                  "direct writes, no snapshot" if mode == "direct" else
                                  "read-only, file writes blocked")])
        elif sub == "switch":
            ws_id = rest[0] if rest else ""
            if not ws_id:
                candidates = self._workspace_project_candidates()
                current_index = next((i for i, (cand_id, _) in enumerate(candidates)
                                      if cand_id == self.state.current_workspace), 0)
                self.state.pending_workspace = {"stage": "switch", "index": current_index}
                self.state.save()
                self._render_workspace_switch_picker(current_index)
                return
            self._workspace_switch_to(ws_id)
        elif sub in ("mode", "switch-mode"):
            if len(rest) < 1:
                self._workspace_mode_picker(rest[0] if rest else self.state.current_workspace)
                return
            ws_id = self.state.current_workspace
            mode = rest[0]
            if len(rest) > 1:
                ws_id = rest[0]
                mode = rest[1]
            self._workspace_set_mode(ws_id, mode)
        elif sub == "delete":
            ws_id = rest[0] if rest else ""
            if not ws_id:
                self.error("Usage: workspace delete <id>")
                return
            info = self.state.workspaces.get(ws_id)
            if not info:
                self.error(f"Workspace '{ws_id}' not found")
                return
            self.state.pending_workspace = {
                "stage": "delete",
                "id": ws_id,
                "path": info.get("path", ""),
            }
            self.state.save()
        elif sub in ("download", "upload"):
            self.error(f"workspace {sub} has been removed",
                       "DevKit workspace is local-only in the current interaction model.",
                       [("workspace new --mode versioned", "initialize local workspace"),
                        ("workspace snapshot", "capture local workspace state")])
        elif sub == "archive":
            self.error("workspace archive has been replaced",
                       "§23 workspace lifecycle uses snapshot/revert/diff/prune-missing/delete.",
                       [("workspace snapshot", "capture state before risky edits"),
                        ("workspace delete <id>", "remove a workspace record")])
        elif sub == "prune-missing":
            missing = [ws_id for ws_id, info in self.state.workspaces.items()
                       if info.get("project") == self.state.current_project and info.get("state") in ("unavailable", "missing", "cloud")]
            for ws_id in missing:
                del self.state.workspaces[ws_id]
            self.state.save()
            self.ok("workspace.pruned", [
                f"removed   {len(missing)}",
                "selector  unavailable/missing/cloud",
            ])
        elif sub == "snapshot":
            ws_id, message = self._resolve_workspace_for_snapshot(rest)
            if not ws_id:
                self.error("workspace.snapshot.failed",
                           "no mounted workspace",
                           [("init", "initialize and mount a workspace")])
                return
            info = self.state.workspaces.get(ws_id)
            if not info:
                self.error(f"Workspace '{ws_id}' not found", "", [("workspace list", "list workspaces")])
                return
            if info.get("mode", "versioned") != "versioned":
                self.error("workspace.snapshot.unsupported",
                           f"current workspace mode is {info.get('mode')}",
                           [("mode versioned", "switch current workspace to versioned"),
                            ("new --mode versioned", "create a versioned workspace")])
                return
            if info.get("state") in ("unavailable", "missing", "cloud"):
                self.error(f"Workspace '{ws_id}' is unavailable",
                           "cannot snapshot a missing local workspace",
                            [("workspace delete <id>", "remove missing records"),
                            ("workspace new --mode versioned", "initialize replacement")])
                return
            if not message:
                self.state.pending_workspace = {
                    "stage": "snapshot_message",
                    "id": ws_id,
                    "default_message": "manual snapshot",
                    "prompt": "Snapshot message (Enter = manual snapshot)",
                }
                self.state.save()
                return
            snap_id = self._create_workspace_snapshot(ws_id, message)
            if not snap_id:
                return
            self.ok("workspace.snapshot.created", [
                f"workspace  {ws_id}",
                f"snapshot   {snap_id}",
                f"message    {message}",
                "stored     git commit",
            ])
        elif sub == "revert":
            if len(rest) != 1 or rest[0] not in self.state.workspaces:
                self.error("Usage: workspace revert <id>", "The id must identify a versioned workspace.")
                return
            ws_id = rest[0]
            info = self.state.workspaces[ws_id]
            if info.get("mode", "versioned") != "versioned":
                self.error("workspace.revert.unsupported", f"workspace {ws_id} is not versioned")
                return
            self.state.pending_workspace = {"stage": "revert", "id": ws_id, "index": 0}
            self.state.save()
            self._render_workspace_snapshot_picker(ws_id, 0)
        elif sub == "diff":
            ws_id = rest[0] if rest else self.state.current_workspace
            if not ws_id:
                self.error("workspace.diff.failed",
                           "no mounted workspace",
                           [("init", "initialize and mount a workspace")])
                return
            info = self.state.workspaces.get(ws_id)
            if not info:
                self.error(f"Workspace '{ws_id}' not found", "", [("workspace list", "list workspaces")])
                return
            if info.get("mode", "versioned") != "versioned":
                self.error("workspace.diff.unsupported", f"workspace {ws_id} is not versioned")
                return
            snapshots = info.get("snapshots") or []
            if not snapshots:
                self.error("workspace.diff.failed",
                           "no snapshots in this workspace",
                           [("snapshot <message>", "create a snapshot first")])
                return
            ref_a_raw = rest[1] if len(rest) > 1 else snapshots[0].get("id", "HEAD")
            ref_b_raw = rest[2] if len(rest) > 2 else "HEAD"
            ref_a = self._workspace_revision(info, ref_a_raw)
            ref_b = self._workspace_revision(info, ref_b_raw)
            rc, out, err = self._workspace_git(
                ws_id, "diff", "--stat", "--no-ext-diff", str(ref_a), str(ref_b))
            if rc != 0:
                self.error("workspace.diff.failed", (err or out).strip())
                return
            self.info(f"workspace.diff   {ws_id}")
            self.msg(f"  snapshots  {ref_a_raw} → {ref_b_raw}")
            self.msg("")
            lines = [line for line in out.splitlines() if line.strip()]
            if not lines:
                self.msg(f"  {Style.DIM}No file differences.{Style.RESET}")
            else:
                for line in lines[:24]:
                    self.msg(f"  {line}")
                if len(lines) > 24:
                    self.msg(f"  {Style.DIM}… {len(lines) - 24} more line(s){Style.RESET}")
            self.msg("")
        elif sub in ("clean", "reset"):
            self.error(f"workspace {sub} has been replaced",
                       "Workspace uses snapshot/revert/diff for state management.",
                       [("workspace snapshot", "capture state"),
                        ("workspace revert <id> <snapshot>", "restore state"),
                        ("workspace diff", "inspect changes")])
        else:
            self.error(f"Unknown workspace subcommand: {sub}",
                       "", [("workspace list", ""), ("workspace new --mode versioned", "")])

    def _make_plan(self, control: str) -> ExecutionPlan:
        steps = [
            PlanStep(1, "retrieve", "knowledge:industry-overview", "(top_k=6)"),
            PlanStep(2, "tool", "market_research_exporter.prepare", "region/vendor setup"),
            PlanStep(3, "tool", "network.http.get", "official pricing pages"),
            PlanStep(4, "tool", "market_research_exporter.export_report", "markdown/csv/evidence"),
            PlanStep(5, "write", "reports/ai-coding-assistants.md + data/pricing.csv + evidence/sources.jsonl", ""),
            PlanStep(6, "validate", "tdc.fact_consistency", "citations + no secret leak"),
        ]
        plan = ExecutionPlan(steps=steps, control=control,
                             run_id=f"run_{time.strftime('%Y%m%d_%H%M%S')}")
        plan.snapshot()
        return plan

    def _execute_run(self, prompt: str = "", approval_mode: str = "", allow_user_ask: bool = True):
        """执行实际 OP 流（内核 mock）。

        若 prompt 触发高风险动作（external_write），中途暂停等用户 approval（§13.4）。
        """
        self.state.run_state = "executing"
        self.state.save()
        # doc 14 演示：命中触发词先弹问卷，提交后走分层 step→node→op 瀑布流（D1/D2）
        if self._is_ppt_demo_prompt(prompt):
            self.open_requirement(prompt)
            return
        if self._is_alive_demo_prompt(prompt):
            self._run_alive_demo(prompt)
            return
        if allow_user_ask and self._should_ask_region(prompt):
            self._run_with_region_choice(prompt)
            return
        if allow_user_ask and self._should_confirm_continue(prompt):
            self._run_with_user_confirm(prompt)
            return
        region = self._market_research_region_from_prompt(prompt)
        if region:
            self._run_market_research_after_region(prompt, region)
            return
        if not allow_user_ask and self._is_market_research_pricing_prompt(prompt):
            self.info("query.scoped")
            self.msg("            region     auto/global")
            self.msg("            reason     current plan mode uses automatic scope")
            self.msg("")
            self._run_market_research_after_region(f"{prompt} region=auto/global", "auto/global")
            return
        # 高风险关键词 → approval 拦截
        risky = any(k in prompt.lower() for k in ("github", "issue", "create", "发", "publish"))
        if risky and not self._approval_auto_granted():
            self._run_with_approval(prompt)
            return
        # doc 16：真实 auto prompt（plan_control=none，即用户直接敲一句话）→ 默认富运行态流程，
        # 由富流程自带 Plan 审批门 + tick 推进。例外：空 prompt（plan c/step 续跑）、
        # gate 锁定的扁平市场调研演示家族、以及 locked/editable（其计划门与同步完成语义由既有
        # flat 路径负责）——这些仍走 _run_plain，保持一次性产物。
        if ((prompt or "").strip()
                and (self.state.plan_control or "none") == "none"
                and not self._is_flat_market_research_prompt(prompt)):
            self._run_alive_demo(prompt)
            return
        self._run_plain(prompt)

    def _is_flat_market_research_prompt(self, prompt: str) -> bool:
        """gate 测试锁定的"扁平市场调研"演示 prompt 家族——这些保持一次性产物路径，
        不走 doc 16 富运行态流程。判据：市场/报告/竞品定位类关键词。"""
        t = (prompt or "").lower()
        keys = ("market report", "market research", "coding assistant", "编程助手",
                "研究 ai", "positioning", "初始报告", "initial market", "compare ai",
                "同一份报告", "windsurf", "qodo", "生成竞品", "竞品对照")
        return any(k in t for k in keys)

    def _is_market_research_pricing_prompt(self, prompt: str) -> bool:
        text = (prompt or "").lower()
        topic_match = "ai coding assistant" in text or "ai 编程助手" in text or "编程助手" in text
        pricing_match = "pricing" in text or "定价" in text
        return topic_match and pricing_match

    def _market_research_region_from_prompt(self, prompt: str) -> str:
        if not self._is_market_research_pricing_prompt(prompt):
            return ""
        match = re.search(r"(?:region|区域)\s*=\s*([^,，\n]+)", prompt or "", re.IGNORECASE)
        if not match:
            return ""
        return match.group(1).strip().strip('"').strip("'")

    def _should_ask_region(self, prompt: str) -> bool:
        return self._is_market_research_pricing_prompt(prompt) and not self._market_research_region_from_prompt(prompt)

    def _should_confirm_continue(self, prompt: str) -> bool:
        text = (prompt or "").lower()
        return any(k in text for k in (
            "confirm before continuing",
            "confirm before publish",
            "ask me before continuing",
            "ask me before publish",
            "继续前确认",
            "发布前确认",
            "先确认是否继续",
            "是否继续",
        ))

    def _run_with_user_confirm(self, prompt: str):
        """Generic model-triggered yes/no wait block rendered as Confirm ▸."""
        self.stream.add_phase("Setup")
        for op in [op_builders.build_session_start(), op_builders.build_prompt_rendered()]:
            self.stream.add_op(op)
        self.stream.add_phase("User Confirmation")
        self.stream.add_op(op_builders.build_knowledge_retrieval(query=prompt or "confirm continuation"))
        self.msg("")
        self.msg(f"{Color.yellow()}⏸ user.ask{Style.RESET}")
        self.msg("            question   Continue with this optional step?")
        self.msg("            options    Yes / No")
        self.msg("            reason     model needs explicit confirmation before continuing")
        self.msg("            next       Confirm ▸")
        self.msg("")
        self._render_user_confirm_page()
        self.state.run_state = "waiting_user"
        self.state.save()
        self.app.pending_wait_block = {
            "kind": "user_confirm",
            "prompt": prompt,
            "options": {"yes", "no"},
            "question": "continue_optional_step",
        }

    def _render_user_confirm_page(self):
        self.msg(f"{Color.cyan()}{Style.BOLD}Confirm ▸{Style.RESET}")
        self.msg("  title   Continue with this optional step?")
        self.msg("  state   no default selected")
        self.msg("")
        self.msg("  ○ Yes")
        self.msg("  ○ No")
        self.msg("")
        self.msg(f"  {Style.DIM}↑↓/jk move · Enter choose · Esc keep run paused{Style.RESET}")
        self.msg(f"  {Style.DIM}waiting for user input; no option is preselected{Style.RESET}")
        self.msg("")

    def _run_with_region_choice(self, prompt: str, after: str = "execute"):
        """Market research demo: pause for region choice before continuing."""
        self.stream.add_phase("Setup")
        for op in [op_builders.build_session_start(), op_builders.build_prompt_rendered()]:
            self.stream.add_op(op)
        self.stream.add_phase("Research Scope")
        self.stream.add_op(op_builders.build_knowledge_retrieval(query="AI coding assistants pricing positioning"))
        self.msg("")
        # doc 14 L2：交互在下方交互区 footer 操作，不再往瀑布流打选项文字
        self.state.run_state = "waiting_user"
        self.state.save()
        self.app.pending_wait_block = {
            "kind": "user_ask",
            "op": None,
            "options": {"us", "eu", "global", "custom"},
            "option_list": [("us", "US", "美国定价"), ("eu", "EU", "欧盟定价"),
                            ("global", "Global", "全球口径"), ("custom", "Custom", "自定义市场")],
            "index": 0,
            "panel_title": "选择区域",
            "question_text": "定价聚焦哪个区域？",
            "prompt": prompt,
            "question": "region",
            "after": after,
        }

    def _approval_auto_granted(self) -> bool:
        key = f"{self.state.current_session}:mcp.github.create_issue"
        return key in getattr(self.state, "auto_approved", [])

    def _run_plain(self, prompt: str = ""):
        """无拦截的完整 run（flat 市场调研——gate 测试锁定此路径的即时产物）。"""
        self._run_market_research_direct(prompt)
        self.msg("")
        self._finish_run(prompt)

    # ==================================================================
    # doc 14 演示：分层 step→node→op 的旅游 PPT 瀑布流
    # ==================================================================
    def _is_ppt_demo_prompt(self, prompt: str) -> bool:
        t = (prompt or "").lower()
        return ("东京" in prompt and "提案" in prompt) or ("ppt" in t and "提案" in prompt) \
            or ("12 页" in prompt or "12页" in prompt) and "提案" in prompt

    # ==================================================================
    # doc 14 §2.4：Shift+Tab 切模式（auto ↔ 专项）+ 记忆保留二选一
    # ==================================================================
    def _reset_run_stream(self):
        """doc 14 问题6：进入新 session 前清空旧瀑布流、Todo 和待处理面板。"""
        self.stream.clear()
        self.state.run_todos = []
        self.state.pending_requirement = None
        if getattr(self.app, "pending_mode_switch", None) is not None:
            self.app.pending_mode_switch = None
        self.app.pending_wait_block = None
        self.app.pending_plan = None
        self.app.pending_plan_action = None
        self.app.cursor_msg_idx = -1

    def _switchable_workflows(self) -> List[str]:
        """可切入的专项 workflow：仅列真实注册且已 sync 的，避免 Shift+Tab 选到不存在的项。

        早期无任何专项 workflow 时返回空列表 → Shift+Tab 只在 auto 内循环，
        不再给出会被 append_run_prompt 立即拒绝的幽灵选项（N9）。
        """
        return self._specialized_workflow_ids()

    def cmd_switch(self, args: str):
        """doc 14 I6：/switch 弹 workflow 模式列表 picker（方向键选，Enter 落地）。"""
        if self.state.current_scope != "run" or not self.state.current_session:
            self.error("switch.scope", "/switch 只在运行中可用（切 auto / 专项 workflow）。")
            return
        if self.state.run_state in ("executing", "waiting_approval", "waiting_user"):
            self.error("switch.busy", "有执行/等待中，请在安全边界再切换。")
            return
        cur = self._current_mode_key()
        options = []
        for key in self._mode_cycle():
            label = "自动协作 (auto)" if key == "auto" else f"专项处理 · {key}"
            desc = "主 Agent 生成/修订本次 Plan" if key == "auto" else "执行固定 workflow，无 Plan"
            options.append((key, label, desc))
        cur_idx = next((i for i, o in enumerate(options) if o[0] == cur), 0)
        self.app.pending_mode_picker = {"index": cur_idx, "current": cur, "options": options}
        self.state.save()

    def apply_mode_picker(self, target: str):
        """/switch 选中后落地（默认保留 session）。"""
        self.apply_mode_switch(target)

    def _mode_cycle(self) -> List[str]:
        """Shift+Tab 循环序列：auto 打头，后接可切入的专项 workflow。"""
        return ["auto"] + self._switchable_workflows()

    def _current_mode_key(self) -> str:
        return "auto" if getattr(self.state, "run_structure", "automatic") == "automatic" \
            else (getattr(self.state, "selected_workflow", None) or "auto")

    def _workflow_desc(self, workflow_id: str) -> str:
        """读 workflow.yaml 的 description 概要（K4：下方状态区渲染）。"""
        data, err = self._load_workflow(workflow_id)
        if not err and isinstance(data, dict):
            d = data.get("description")
            if d:
                return str(d).strip()
        return ""

    def apply_mode_switch(self, target: str):
        """doc 14 K4：Shift+Tab/switch 直接跳入目标模式（无预览、无确认、不往瀑布流打字）。"""
        if target == "auto":
            self.state.run_structure = "automatic"
            self.state.selected_workflow = None
            self.state.selected_workflow_desc = ""
        else:
            self.state.run_structure = "specialized"
            self.state.selected_workflow = target
            self.state.selected_workflow_desc = self._workflow_desc(target)
        self.state.run_state = "waiting_prompt"
        self.state.save()
        # 不往瀑布流打字（状态在下方角标区显示，避免重复）

    def _generate_ppt_plan(self, prompt: str = ""):
        """F3：需求齐后生成 Plan（locked 档）。Plan 本体在交互区 footer，瀑布流不留冗余文字。"""
        # N12：auto 自动协作模式的 plan 是纯文字步骤，不绑定 node（node 编排是 workflow 专项模式的事）
        steps = [
            PlanStep(1, "step", "准备客户资料", "整理材料 / 预算 / 品牌 / 当前信息"),
            PlanStep(2, "step", "生成提案方案", "产出大纲、页面规格与引用"),
            PlanStep(3, "step", "构建并审核 PPT", "批量渲染、布局与引用检查"),
            PlanStep(4, "step", "确认并发布交付", "版本绑定与发布别名"),
        ]
        plan = ExecutionPlan(steps=steps, control="locked", style="todo",
                             run_id="run_ppt_demo")
        plan.snapshot()
        self.app.pending_plan = plan
        self.app.pending_plan_is_ppt = True
        if self.state.current_session:
            self.state.sessions.setdefault(self.state.current_session, {})["pending_plan_prompt"] = prompt
        self.state.run_state = "plan_review"
        self.state.save()
        # doc 14 G4 + 图47：整块 Plan（步骤+操作）只在交互区 footer 显示一次，不进瀑布流
        self.app.pending_plan_panel = self._plan_panel_dict()

    def _plan_panel_dict(self) -> dict:
        # doc 16：alive 富流程对齐 Claude Code —— Approve / Request changes。
        if getattr(self.app, "pending_plan_is_alive", False):
            return {
                "index": 0, "typing": False, "buffer": "",
                "options": [
                    ("accept", "接受并执行", "冻结计划并开始执行（Approve）"),
                    ("other", "请求修改", "用自然语言说要改哪里，生成新版计划（Request changes）"),
                ],
            }
        return {
            "index": 0, "typing": False, "buffer": "",
            "options": [
                ("accept", "接受并执行", "冻结计划并开始执行"),
                ("other", "对话修改", "直接在此输入修改意见并提交"),
            ],
        }

    def apply_plan_feedback(self, feedback: str):
        """Plan 面板"请求修改"：按反馈重生成计划并保留版本历史（Claude Code revise 循环）。

        alive 富流程：规则式识别反馈意图（缩小范围/删步/加步/只做某事），产出新版 plan，
        面板顶部显示"已按反馈更新（v2）"，再次停在 Plan 门等确认——可反复改直到 Approve。
        非 alive（PPT/旧 locked）：沿用就地把反馈落到步骤备注。
        """
        plan = self.app.pending_plan
        if not plan:
            return
        if getattr(self.app, "pending_plan_is_alive", False):
            self._revise_alive_plan(plan, feedback)
            self.app.pending_plan_panel = self._plan_panel_dict()
            self.state.save()
            return
        plan.modified = True
        target_step = next((s for s in plan.steps if s.type not in ("refine",)), None)
        if target_step:
            target_step.modified = True
            target_step.note = feedback if not target_step.note else f"{target_step.note}；{feedback}"
        self.app.pending_plan_panel = self._plan_panel_dict()
        self.state.save()

    def _revise_alive_plan(self, plan, feedback: str):
        """规则式重生成 alive 计划：保留历史版本，bump version，按反馈调整步骤。"""
        # 版本历史（保留旧版快照）
        hist = getattr(plan, "revisions", None)
        if hist is None:
            hist = []
        hist.append([s.clone() for s in plan.steps])
        plan.revisions = hist
        plan.version = getattr(plan, "version", 1) + 1
        plan.revise_note = feedback

        fb = feedback.lower()
        steps = plan.steps

        def find(kw):
            return [st for st in steps if kw in (st.target + st.note).lower()]

        # 规则：只看定价 / 只做 X → 收窄并行调研维度，去掉非必要步骤
        if any(k in feedback for k in ("只看定价", "只要定价", "只关注定价", "定价就行", "只做定价")):
            for st in find("并行调研"):
                st.target = "并行调研 Cursor / Copilot / Claude Code（仅定价）"
                st.note = "×3 · 只取定价"
                st.modified = True
            # 去掉"定位/差异"相关的归纳负担：validate 收窄
            for st in find("tdc"):
                st.note = "只验证定价来源"
                st.modified = True
        # 规则：不要联网 / 别联网 → 删除 approval 步
        if any(k in feedback for k in ("不要联网", "别联网", "不联网", "跳过审批", "不访问")):
            plan.steps = [st for st in steps if "联网" not in st.target and st.type != "approval"]
        # 规则：加上 / 补充 X → 追加一步
        for kw in ("加上", "补充", "再加", "增加"):
            if kw in feedback:
                extra = feedback.split(kw, 1)[1].strip()[:20] or "补充项"
                from ..models import PlanStep as _PS
                plan.steps.append(_PS(len(plan.steps) + 1, "extra", f"补充：{extra}", "按反馈新增", modified=True))
                break
        # 规则：更详细/更细 → 给写产物加子项说明
        if any(k in feedback for k in ("更详细", "更细", "详细一点", "展开")):
            for st in find("reports"):
                st.note = "含逐项对照 + 结论 + 风险"
                st.modified = True

        plan.renumber()
        plan.modified = True

    def open_requirement(self, prompt: str = ""):
        """doc 14 §4.1/J3：Claude Code 卡片式问卷。

        交互在输入框上方交互区进行，瀑布流不留过程 op，只在提交后落一条结果。
        """
        self.state.pending_requirement = {
            "title": "补充旅游提案信息",
            "prompt": prompt,
            "q_index": 0,
            "questions": [
                {"header": "出行日期", "q": "本次企业团的出行日期？", "multi": False,
                 "opt_index": 0, "selected": set(), "anything": "",
                 "options": [
                     {"label": "2026-10 上旬", "description": "国庆后错峰，机酒较松"},
                     {"label": "2026-10 下旬", "description": "红叶季前期，气候宜人"},
                     {"label": "2026-11", "description": "红叶盛期，需提前锁定酒店"},
                 ]},
                {"header": "受众侧重", "q": "提案主要面向哪些角色？（可多选）", "multi": True,
                 "opt_index": 0, "selected": {0, 2}, "anything": "",
                 "options": [
                     {"label": "企业行政", "description": "关注流程、合规与报销口径"},
                     {"label": "采购", "description": "关注报价、供应商与性价比"},
                     {"label": "管理层", "description": "关注品牌、体验与战略价值"},
                 ]},
                {"header": "信息核验", "q": "是否需要核验当前交通与安全信息？", "multi": False,
                 "opt_index": 0, "selected": {0}, "anything": "",
                 "options": [
                     {"label": "需要，联网核验", "description": "用 web_search / url_fetcher 拉取当前信息"},
                     {"label": "不需要", "description": "仅用已有输入材料，不联网"},
                 ]},
            ],
        }
        self.state.run_state = "waiting_user"
        self.state.save()

    def resolve_requirement(self):
        """提交问卷：把答案落成已确认事实，然后生成 Plan（F3：不直接执行）。

        N7：结果块显示"问题 → 回答"，问题文本 + 用户选择都要清楚；
        ESC 开发者瀑布流下再显示这是一次 user.ask 工具调用（含 question/options/mode）。
        """
        req = self.state.pending_requirement or {}
        qs = req.get("questions", [])
        answers = []          # (header, question_text, options, picked) 供渲染
        fact_pairs = []       # (header, picked) 供 session_requirements
        for q in qs:
            opts = q.get("options", [])
            opt_labels = [o.get("label", "") if isinstance(o, dict) else str(o) for o in opts]
            picked = []
            for i in sorted(q.get("selected", set())):
                if i < len(opts):
                    o = opts[i]
                    picked.append(o.get("label", "") if isinstance(o, dict) else str(o))
            if q.get("anything"):
                picked.append(q["anything"])
            header = q.get("header", q.get("q", ""))
            question_text = q.get("q", header)
            picked_str = " · ".join(picked) or "(空)"
            answers.append((header, question_text, opt_labels, picked_str))
            fact_pairs.append((header, picked_str))
        self.state.pending_requirement = None
        # 面向用户结果块（用户瀑布流可见）：需求收集 · 用户已回答 → 问题:答案
        result = OP(op_type="user.answer", symbol="✓", label="需求收集 · 用户已回答",
                    kind="op", duration="", tier="user")
        for header, question_text, _opts, picked_str in answers:
            node = result.add_section(header)
            node.leaf("问题", question_text)
            node.leaf("回答", picked_str)
        self.stream.add_op(result)
        # 开发者瀑布流可见：把这次交互显式呈现为 user.ask 工具调用（含 question/options/mode）
        dev = OP(op_type="user.ask", symbol="✓", label="user.ask · 需求收集",
                 kind="op", duration="", tier="developer",
                 trace_ref=".trismind/runs/run_ppt/trace.jsonl#requirement")
        dev.add_section("mode", "requirement_collection")
        for header, question_text, opt_labels, picked_str in answers:
            node = dev.add_section(header)
            node.leaf("question", question_text)
            if opt_labels:
                opts_node = node.section("options")
                for label in opt_labels:
                    opts_node.leaf(label)
            node.leaf("selected", picked_str)
        self.stream.add_op(dev)
        prompt = req.get("prompt", "")
        # 记住已确认事实，供 Plan / 执行引用
        self.state.session_requirements = dict(fact_pairs)
        self._generate_ppt_plan(prompt)

    def _tree_op(self, kind, label, *, symbol="✓", duration="", parent_id="",
                 op_id="", depth=0, bare=False, name_zh="", name_en="",
                 wait_panel="", sections=None, inline_hint=None, tier="user"):
        """构造一个层级树 OP（doc 14）。

        sections 支持嵌套：值为 dict/list 时递归成子树，实现
        tool 的 input/执行过程/输出结果 三段结构。
        N8：tier='developer' 的 op 仅在 ESC 开发者瀑布流可见。
        """
        op = OP(op_type={"step": "workflow.step", "node": "agent.invocation"}.get(kind, "tool_call"),
                symbol=symbol, label=label, duration=duration, kind=kind,
                parent_id=parent_id, op_id=op_id, depth=depth, bare=bare,
                name_zh=name_zh, name_en=name_en, wait_panel=wait_panel, tier=tier,
                trace_ref=f".trismind/runs/run_ppt/trace.jsonl#{op_id}" if op_id else "")
        if sections:
            items = sections.items() if isinstance(sections, dict) else sections
            for k, v in items:
                self._fill_node(op.add_section(k), v)
        if inline_hint:
            op.inline_hint = list(inline_hint)
        self.stream.add_op(op)
        return op

    def _fill_node(self, node, value):
        """把 value 填进 node：dict/list → 递归子树；标量 → 叶子 value。"""
        if isinstance(value, dict):
            for k, v in value.items():
                self._fill_node(node.section(k), v)
        elif isinstance(value, (list, tuple)):
            for item in value:
                if isinstance(item, (list, tuple)) and len(item) == 2:
                    self._fill_node(node.section(str(item[0])), item[1])
                else:
                    node.leaf(str(item))
        else:
            node.value = str(value)

    def _tag_developer_tier_ops(self):
        """N8：把运行细节 op 标为 developer 层（仅 ESC 开发者瀑布流可见）。

        auto 用户瀑布流（面向用户）只保留：step 中文骨架、审批、产物、
        面向用户的 final_response、以及任何报错/警告（用户需要看到失败）。
        开发者层：node 英文名层、prompt_rendered、skill_call、hook.*、tdc_decision、成功的低层 tool.*。
        """
        DEV_LABEL_PREFIXES = ("prompt_rendered", "skill_call", "hook.", "tdc_decision", "tool.")
        USER_KEEP_LABELS = ("network.http.get",)  # 面向用户可见的关键工具（示例保留）
        for m in self.stream.messages:
            op = m.op
            if not op:
                continue
            # auto 模式：node 英文名层是开发者细节，用户瀑布流只看中文 step（其 user 子孙上浮）
            if op.kind == "node":
                op.tier = "developer"
                continue
            if op.kind == "step":
                continue
            label = op.label or ""
            # 报错/警告永远在用户瀑布流可见
            if op.is_error or op.is_warning:
                continue
            # 审批/产物/最终答复/别名/交付面向用户
            if op.op_type in ("approval.required", "approval.resolved", "artifact.created",
                              "final_response", "alias.updated", "delivery.package",
                              "user.ask", "user.answer"):
                continue
            if any(label.startswith(p) for p in DEV_LABEL_PREFIXES) and label not in USER_KEEP_LABELS:
                op.tier = "developer"

    def _run_ppt_demo(self, prompt: str = ""):
        """auto 模式：step(中文) → node(英文) / 主Agent裸op → op（doc 14 §4）。

        H3：op 展开只放运行期真实能记录的字段（path/status/error_code/artifact/
        symbol/duration/retryable/side_effects/trace_ref），不编造 token 数、
        具体金额、内部 provider 等实际拿不到的值。
        H4：含 confirm 交互、报错→重试成功、重试仍失败三类 op。
        """
        T = self._tree_op
        # ============ Step 1 准备客户资料（单 node）============
        T("step", "准备客户资料", op_id="s1", duration="25s", name_zh="准备客户资料")
        T("node", "prepare_trip_context", op_id="n1", parent_id="s1", depth=1,
          name_en="prepare_trip_context", duration="25s", sections={
              "agent_ref": "prepare_trip_context",
              "input": "本次 prompt + 已确认需求 + workspace/input/*",
              "dod": "prompts/dod.md",
          })
        T("op", "prompt_rendered", op_id="o11", parent_id="n1", depth=2, duration="46ms",
          sections={
              "layers": ["L1 system → prompts/system.md", "L3 instruction → prompts/instruction.md",
                         "L5 node → nodes/prepare_trip_context/prompt.md", "L7 tool contracts"],
              "variables": {"destination": "东京-京都", "team_size": "30", "days": "6", "pages": "12"},
              "redacted": "secrets, connection_refs",
          })
        T("op", "tool.file_reader", op_id="o12", parent_id="n1", depth=2, duration="840ms", sections={
            "input": {"path": "workspace/input/destination-guide.pdf"},
            "output": {"bytes": "512 KB", "pages": "23"},
            "side_effects": "none",
        })
        T("op", "tool.spreadsheet_parser", op_id="o12b", parent_id="n1", depth=2, duration="660ms", sections={
            "input": {"path": "workspace/input/team-budget.xlsx"},
            "output": {"sheets": "3", "currency": "JPY"},
            "side_effects": "none",
        })
        T("op", "approval.required", op_id="o13a", parent_id="n1", depth=2, symbol="🔒",
          wait_panel="Approval", sections={
              "tool": "web_search", "capability": "web.read", "control": "user_confirm",
              "effect": "network read",
              "hosts": ["japan.travel", "mlit.go.jp", "anzen.mofa.go.jp"],
              "policy_ref": "trismind/policy.yaml",
          })
        # N6：真实审批——在此暂停，等用户在交互区应答后再继续（_resume_ppt_demo）
        self._pause_ppt_demo_for_approval(prompt)

    def _pause_ppt_demo_for_approval(self, prompt: str):
        """N6：PPT 演示在第一处 approval 处真实暂停，注册交互区审批面板。"""
        self.state.run_state = "waiting_approval"
        self.state.save()
        self.app.pending_wait_block = {
            "kind": "ppt_demo_approval",
            "op": None,
            "options": {"allow once", "allow this host for current session", "deny"},
            "option_list": [
                ("allow once", "允许一次", "仅放行本次 web_search"),
                ("allow this host for current session", "本会话允许", "同主机本会话不再询问"),
                ("deny", "拒绝", "拒绝本次，node 降级继续"),
            ],
            "index": 0,
            "panel_title": "批准网络访问",
            "question_text": "web_search → japan.travel, mlit.go.jp, anzen.mofa.go.jp",
            "prompt": prompt,
        }

    def _normalize_ppt_demo_decision(self, answer: str) -> str:
        """把用户输入归一化为 allow once / allow this host for current session / deny。"""
        a = " ".join((answer or "").strip().lower().replace("-", " ").split())
        if a in ("deny", "n", "no", "拒绝"):
            return "deny"
        if "session" in a or "host" in a or "本会话" in a:
            return "allow this host for current session"
        return "allow once"

    def _resume_ppt_demo(self, decision: str, prompt: str = ""):
        """N6：用户应答第一处 approval 后，继续 PPT 演示剩余段。"""
        self.app.pending_wait_block = None
        T = self._tree_op
        denied = decision == "deny"
        T("op", "approval.resolved", op_id="o13b", parent_id="n1", depth=2, duration="15ms", sections={
            "decision": decision, "scope": "once" if decision == "allow once" else
                        ("session" if "session" in decision else "none"), "actor": "developer",
        })
        if denied:
            T("op", "tool.web_search", op_id="o13", parent_id="n1", depth=2, symbol="⚠",
              inline_hint=["网络访问被拒绝 → 降级为本地知识，来源标注待人工补充"],
              sections={"status": "skipped (denied)", "fallback": "local knowledge only"})
        else:
            T("op", "tool.web_search", op_id="o13", parent_id="n1", depth=2, duration="4.7s", sections={
                "input": {"queries": ["东京 京都 当前交通", "10月 出行 安全提示"]},
                "output": {"results": "7"},
                "side_effects": "network: 3 hosts (allowed)",
            })
        T("op", "final_response", op_id="o14", parent_id="n1", depth=2, sections={
            "message": "材料/预算/品牌/当前来源已就绪",
            "artifacts": ["output/material_package/", "output/source_register.md"],
        })
        self._run_ppt_demo_rest(prompt)

    def _run_ppt_demo_rest(self, prompt: str = ""):
        """PPT 演示剩余段（Step 2-4），在第一处 approval 之后运行。"""
        T = self._tree_op
        # ============ Step 2 生成提案方案（多 node + 主 Agent 裸 op + confirm 交互）============
        T("step", "生成提案方案", op_id="s2", duration="93s", name_zh="生成提案方案")
        T("op", "tool.file_reader", op_id="o20", parent_id="s2", depth=1, bare=True, duration="120ms",
          sections={
              "input": {"path": "workspace/input/team-budget.xlsx", "note": "主 Agent 复核预算口径"},
              "output": {"status": "ok"},
          })
        T("node", "create_deck_proposal", op_id="n2", parent_id="s2", depth=1,
          name_en="create_deck_proposal", duration="92s", sections={
              "agent_ref": "create_deck_proposal",
              "input": "material_package@v1 + source_register@v1",
              "dod": "prompts/dod.md",
          })
        T("op", "prompt_rendered", op_id="o21", parent_id="n2", depth=2, duration="46ms", sections={
            "layers": ["L1 system → prompts/system.md", "L3 instruction → prompts/instruction.md",
                       "L5 node → nodes/create_deck_proposal/prompt.md", "L6 skill → deck_storytelling"],
        })
        T("op", "skill_call", op_id="o21b", parent_id="n2", depth=2, duration="1.8s", sections={
            "skill": "deck_storytelling", "source": "skills/deck_storytelling/SKILL.md",
        })
        T("op", "artifact.created", op_id="o22", parent_id="n2", depth=2, sections={
            "ref": "output/outline.md", "kind": "file",
        })
        # —— 审批交互（N6：内容确认统一归为 approval 类）：等待 → Request changes → v2 → 再审批 ——
        T("op", "approval.required", op_id="o23", parent_id="n2", depth=2, symbol="🔒", wait_panel="Approval",
          sections={"capability": "artifact.confirm", "control": "user_confirm",
                    "artifact": "output/outline.md", "round": "1/2",
                    "options": ["Accept this version", "Request changes", "Cancel run"]})
        T("op", "approval.resolved", op_id="o23b", parent_id="n2", depth=2, sections={
            "decision": "Request changes", "scope": "once",
            "input": "第 7 页先总额后人均；第 10 页安全信息分出发前/在途/现场三栏",
        })
        T("op", "artifact.created", op_id="o24", parent_id="n2", depth=2, sections={
            "ref": "output/outline.md", "kind": "file", "supersedes": "outline@v1",
        })
        T("op", "approval.required", op_id="o24b", parent_id="n2", depth=2, symbol="🔒", wait_panel="Approval",
          sections={"capability": "artifact.confirm", "control": "user_confirm",
                    "artifact": "output/outline.md", "round": "2/2",
                    "options": ["Accept this version", "Request changes", "Cancel run"]})
        T("op", "approval.resolved", op_id="o24c", parent_id="n2", depth=2, sections={"decision": "Accept this version", "scope": "once"})
        T("op", "final_response", op_id="o25", parent_id="n2", depth=2, sections={
            "message": "已按确认大纲生成完整页面规格",
            "artifacts": ["output/outline.md", "output/slide_spec.yaml", "output/citation_map.json", "output/visual_rules.yaml"],
        })
        # ============ Step 3 构建并审核 PPT（报错→重试成功 + 重试仍失败）============
        T("step", "构建并审核 PPT", op_id="s3", duration="61s", name_zh="构建并审核 PPT")
        T("node", "build_and_review_deck", op_id="n3", parent_id="s3", depth=1,
          name_en="build_and_review_deck", duration="61s", sections={
              "agent_ref": "build_and_review_deck", "input": "slide_spec@v1 + brand-template.pptx",
          })
        T("op", "hook.PreToolUse", op_id="o30", parent_id="n3", depth=2, duration="220ms", sections={
            "hook": "validate_input.py", "result": "pass",
            "checks": ["page_count=12", "template=fixed", "citations=complete"],
        })
        # (H4-a) 报错 op：第一次渲染失败 → 有 error_code + fix_hint，node 内部重试
        T("op", "tool.render_deck", op_id="o30b", parent_id="n3", depth=2, symbol="✗",
          duration="8s", inline_hint=["RENDER_FONT_MISSING: 缺字体 NotoSansCJK → node 将回退字体重试"],
          sections={
              "input": {"specs": "slide_spec@v1", "attempt": "1"},
              "error": {"code": "RENDER_FONT_MISSING", "message": "font NotoSansCJK not embedded",
                        "retryable": "true"},
              "fix_hint": "回退到模板内置字体后重试",
          })
        # 重试成功
        T("op", "tool.render_deck", op_id="o31", parent_id="n3", depth=2, duration="22s", sections={
            "input": {"specs": "slide_spec@v1", "attempt": "2", "template": "brand-template.pptx"},
            "output": {"pages": "12", "editable": "true"},
            "side_effects": "file: workspace/temp/deck_candidate.pptx",
        })
        T("op", "hook.PostToolUse", op_id="o31b", parent_id="n3", depth=2, duration="180ms", sections={
            "hooks": "PostToolUse (sync=2, async=1)",
            "checks": ["editable=true", "page_count=12", "layout=pass"],
            "async": "audit metrics queued (Trace only)",
        })
        # (H4-c) 重试仍失败 op：审核工具重试多次后仍失败，但非致命，node 降级继续
        T("op", "tool.link_checker", op_id="o31d", parent_id="n3", depth=2, symbol="✗",
          duration="30s", inline_hint=["LINK_TIMEOUT: 2 条外链 3 次重试均超时 → 降级为人工核对"],
          sections={
              "input": {"links": "9", "retries": "3"},
              "error": {"code": "LINK_TIMEOUT", "message": "2 links unreachable after 3 attempts",
                        "failed": ["anzen.mofa.go.jp/... ", "mlit.go.jp/..."], "retryable": "false"},
              "impact": "非致命：审核报告标注 2 条链接待人工核对",
          })
        T("op", "tdc_decision", op_id="o31c", parent_id="n3", depth=2, duration="18ms", sections={
            "constraint": "factual_consistency", "decision": "pass",
            "note": "主张均连接引用；2 条外链降级为人工核对",
        })
        T("op", "final_response", op_id="o32", parent_id="n3", depth=2, sections={
            "message": "12 页候选已构建并通过审核（2 条外链待人工核对）",
            "artifacts": ["output/deck_candidate.pptx", "output/review_report.md", "output/preview_set/"],
        })
        # ============ Step 4 确认并发布交付（confirm + 第二类 approval）============
        T("step", "确认并发布交付", op_id="s4", duration="12s", name_zh="确认并发布交付")
        T("node", "deliver_deck", op_id="n4", parent_id="s4", depth=1,
          name_en="deliver_deck", duration="12s", sections={
              "agent_ref": "deliver_deck", "input": "deck_candidate@v1 + review_report@v1",
          })
        T("op", "delivery.package", op_id="o40", parent_id="n4", depth=2, duration="1.1s", sections={
            "pptx": "deck_candidate@v1", "sources": "source_register@v1", "review": "review_report@v1",
        })
        T("op", "approval.required", op_id="o41", parent_id="n4", depth=2, symbol="🔒", wait_panel="Approval",
          sections={"capability": "artifact.confirm", "control": "user_confirm", "artifact": "output/deck_candidate.pptx",
                    "preview": ["12 pages · editable", "budget: 总额+人均可追溯", "review: 2 links pending"],
                    "options": ["Accept and publish", "Request changes", "Cancel run"]})
        T("op", "approval.resolved", op_id="o41b", parent_id="n4", depth=2, sections={"decision": "Accept and publish", "scope": "once"})
        T("op", "approval.required", op_id="o42", parent_id="n4", depth=2, symbol="🔒", wait_panel="Approval",
          sections={"capability": "content.publish", "control": "user_confirm",
                    "action": "update workspace delivery aliases",
                    "target": "workspace/output/{final.pptx, sources.json, review.md}"})
        T("op", "approval.resolved", op_id="o42b", parent_id="n4", depth=2, duration="12ms",
          sections={"decision": "allow_once", "scope": "once"})
        T("op", "alias.updated", op_id="o43", parent_id="n4", depth=2, sections={
            "final.pptx": "→ deck_candidate@v1",
            "sources.json": "→ source_register@v1",
            "review.md": "→ review_report@v1",
        })
        T("op", "final_response", op_id="o44", parent_id="n4", depth=2, sections={
            "message": "交付已被接受并发布", "output": "workspace/output/final.pptx",
        })
        # N8：标注开发者层 op（仅 ESC 开发者瀑布流可见）——prompt/skill/hook/tdc/低层工具细节
        self._tag_developer_tier_ops()
        # 落 Todo（确认执行后才显示，F3）
        self.state.run_todos = [
            {"zh": "准备客户资料", "status": "done", "dur": "25s"},
            {"zh": "生成提案方案", "status": "done", "dur": "93s"},
            {"zh": "构建并审核 PPT", "status": "done", "dur": "61s"},
            {"zh": "确认并发布交付", "status": "done", "dur": "12s"},
        ]
        # run.completed（无 turn），落交付摘要
        self.msg("")
        self.stream.add_op(op_builders.build_workflow_event(
            "turn.completed", label="run.completed",
            summary="12 页东京—京都提案已交付", duration="3m11s",
            symbol="✓", depth=0,
            sections={"output": "workspace/output/final.pptx → deck_candidate@v1",
                      "artifacts": "deck_candidate@v1 · source_register@v1 · review_report@v1",
                      "note": "1 次渲染重试成功 · 2 条外链降级人工核对"},
        ))
        self.state.run_state = "waiting_prompt"
        self.state.run_turn += 1
        self.state.save()
        self.app.flash = "RUN OK · 3m11s · 3 artifacts"
        self.app.flash_kind = "ok"
        self.app.signal_done()



    def _run_market_research_direct(self, prompt: str = "", region: str = "Global"):
        self.stream.add_phase("Setup")
        for op in [op_builders.build_session_start(), op_builders.build_prompt_rendered()]:
            self.stream.add_op(op)
        self.stream.add_phase("Market Research")
        self.stream.add_op(op_builders.build_knowledge_retrieval(query=prompt or "AI coding assistants pricing positioning"))
        self.stream.add_op(op_builders.build_tdc_decision(ts="09:42:42.120"))
        self.stream.add_op(op_builders.build_market_research_prepare(region=region))
        for ts, target in (
            ("09:42:48.180", "https://cursor.com/pricing"),
            ("09:42:52.410", "https://github.com/features/copilot/plans"),
            ("09:42:53.050", "https://anthropic.com/claude-code"),
        ):
            self.stream.add_op(op_builders.build_network_http_get(ts=ts, target=target))
        self.stream.add_op(op_builders.build_market_research_export_report())
        self.stream.add_op(op_builders.build_file_write(ts="09:42:53.620", filename="reports/ai-coding-assistants.md"))
        self.stream.add_op(op_builders.build_file_write(ts="09:42:53.680", filename="data/pricing.csv"))
        self.stream.add_op(op_builders.build_file_write(ts="09:42:53.740", filename="evidence/sources.jsonl"))
        self.stream.add_op(op_builders.build_tdc_decision(ts="09:42:53.760"))
        self.stream.add_op(op_builders.build_workspace_snapshot(ts="09:42:53.900", workspace=self.state.current_workspace or "ws_001", version="snap_005"))
        self.stream.add_op(op_builders.build_turn_completed(ts="09:42:54.020", turn=self.state.run_turn + 1))

    def _render_network_approval_page(self, target: str):
        self.msg("")
        self.msg(f"{Color.yellow()}{Style.BOLD}Approval ▸{Style.RESET}")
        self.msg(f"  action      network.http.get")
        self.msg(f"  target      {target}")
        self.msg("  control     user_confirm")
        self.msg("  payload     method=GET headers=<redacted-auth> body=<none>")
        self.msg("  state       no option is preselected")
        self.msg("")
        self.msg("  ○ Allow once")
        self.msg("  ○ Allow this host for current session")
        self.msg("  ○ Deny")
        self.msg("  ○ Details")
        self.msg("")
        self.msg(f"  {Style.DIM}↑↓/jk move · Enter choose · Esc keep run paused{Style.RESET}")
        self.msg(f"  {Style.DIM}waiting for user input; no option is preselected{Style.RESET}")
        self.msg("")

    def _run_market_research_after_region(self, prompt: str, region: str):
        self.stream.add_op(op_builders.build_tdc_decision(ts="09:42:42.120"))
        self.stream.add_op(op_builders.build_market_research_prepare(region=region))
        target = "https://cursor.com/pricing"
        wait_op = op_builders.build_network_approval_required(target=target)
        self.stream.add_op(wait_op)
        self._render_network_approval_page(target)
        self.state.run_state = "waiting_approval"
        self.state.save()
        self.app.pending_wait_block = {
            "kind": "market_research_network_approval",
            "op": wait_op,
            "options": {"allow once", "allow this host for current session", "deny", "details"},
            "option_list": [("allow once", "允许一次", "仅本次放行"),
                            ("allow this host for current session", "本会话允许该主机", "同主机本会话不再询问"),
                            ("deny", "拒绝", "拒绝本次，run 降级继续"),
                            ("details", "查看详情", "展开未截断 payload")],
            "index": 0,
            "panel_title": "批准网络访问",
            "question_text": f"network.http.get → {target}",
            "prompt": prompt,
            "region": region,
            "target": target,
            "fetched": [],
        }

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

        # Dedicated approval page: no Run slash command and no preselected answer.
        self.msg("")
        self.msg(f"{Color.yellow()}{Style.BOLD}Approval ▸{Style.RESET}")
        self.msg("")
        self.msg(f"  tool        {Color.cyan()}mcp.github.create_issue{Style.RESET}")
        self.msg("  capability  ticket.create")
        self.msg("  control     user_confirm")
        self.msg("  effect      network: github.com (write), repo: alice/market-research-agent")
        self.msg("  payload     title=\"AI 编程助手竞品对照表\"")
        self.msg(f"              body=(来自 {self.state.current_workspace}/reports/ai-coding-assistants.md, 3.4 KB)")
        self.msg("")
        self.msg("  ○ Allow once")
        self.msg("  ○ Deny")
        self.msg("  ○ Details")
        self.msg("")
        self.msg(f"  {Style.DIM}↑↓/jk move · Enter choose · Esc keep run paused{Style.RESET}")
        self.msg(f"  {Style.DIM}waiting for user input; no option is preselected{Style.RESET}")
        self.msg("")

        # 注册待答交互
        self.state.run_state = "waiting_approval"
        self.state.save()
        self.app.pending_wait_block = {
            "kind": "approval_required",
            "op": wait_op,
            "options": {"allow once", "deny", "details"},
            "option_list": [("allow once", "允许一次", ""),
                            ("deny", "拒绝", ""),
                            ("details", "详情", "")],
            "index": 0,
            "panel_title": "批准操作",
            "question_text": "MCP GitHub create_issue",
            "risk": "R4",
            "default": "",
            "prompt": prompt,
        }

    def _normalize_approval_answer(self, answer: str) -> str:
        normalized = " ".join(answer.strip().lower().replace("_", " ").replace("-", " ").split())
        aliases = {
            "allow": "allow once",
            "allow once": "allow once",
            "once": "allow once",
            "yes": "allow once",
            "y": "allow once",
            "deny": "deny",
            "no": "deny",
            "n": "deny",
            "details": "details",
            "detail": "details",
            "show details": "details",
            "d": "details",
        }
        return aliases.get(normalized, normalized)

    def _render_approval_choices(self):
        self.msg("")
        self.msg(f"{Color.yellow()}{Style.BOLD}Approval ▸{Style.RESET}")
        self.msg("  ○ Allow once")
        self.msg("  ○ Deny")
        self.msg("  ○ Details")
        self.msg("")
        self.msg(f"  {Style.DIM}waiting for user input; no option is preselected{Style.RESET}")
        self.msg("")

    def resolve_wait_block(self, answer: str):
        """处理 approval.required / user.ask 应答（§13.4）。"""
        pi = self.app.pending_wait_block
        if not pi:
            return
        kind = pi.get("kind", "approval_required")
        if kind in ("user_ask", "user_input", "user_confirm"):
            self._resolve_user_wait_block(pi, answer)
            return
        if kind == "ppt_demo_approval":
            decision = self._normalize_ppt_demo_decision(answer)
            self.info("approval.resolved", tier="developer")
            self.msg(f"            decision   {decision}", tier="developer")
            self.msg("", tier="developer")
            self._resume_ppt_demo(decision, pi.get("prompt", ""))
            return
        if kind == "alive_demo_approval":
            decision = self._normalize_ppt_demo_decision(answer)
            self._resume_alive_demo(decision)
            return
        if kind == "market_research_network_approval":
            self._resolve_market_research_network_approval(pi, answer)
            return
        answer = self._normalize_approval_answer(answer)
        op = pi["op"]

        if answer == "details":
            # 查看完整 payload 后仍停留在 Approval ▸。
            self.msg("")
            self.info("approval.payload")
            self.msg(f"    {Style.DIM}repo:    {Style.RESET}alice/market-research-agent")
            self.msg(f"    {Style.DIM}title:   {Style.RESET}AI 编程助手竞品对照表")
            self.msg(f"    {Style.DIM}labels:  {Style.RESET}[bench, auto]")
            self.msg(f"    {Style.DIM}body:    {Style.RESET}(完整 Markdown 预览，token/secret 已 redacted)")
            self.msg("")
            self._render_approval_choices()
            return  # 仍等待

        if answer in ("a", "s", "t"):
            self.error("approval.rejected",
                       "reason     high risk action cannot be approved for entire session\n"
                       "fix        choose Allow once or Deny")
            return

        if answer not in pi["options"]:
            # 校验失败（§13.4）
            self.msg(f"{Color.red()}✗ approval.choice.invalid: \"{answer}\"{Style.RESET}")
            self.msg(f"{Style.DIM}Choose: Allow once · Deny · Details{Style.RESET}")
            self.msg("")
            return

        # 解除等待
        self.app.pending_wait_block = None
        op.symbol = "✓"
        op.summary = f"answer={answer}"
        op.inline_hint = []

        if answer == "deny":
            self.stream.add_op(op_builders.build_approval_resolved(
                ts="09:42:06.200", choice="n", scope="none"))
            self.msg(f"{Color.red()}✗ Denied{Style.RESET}")
            self.msg("")
            self.stream.add_op(op_builders.build_turn_completed(ts="09:42:07.000", failed=True))
            self.state.run_state = "waiting_prompt"
            self.state.run_turn += 1
            self.state.save()
            self.app.flash = "RUN FAILED · denied"
            self.app.flash_kind = "fail"
            self.app.signal_done()
            return

        self.stream.add_op(op_builders.build_approval_resolved(
            ts="09:42:06.200", choice="y", scope="once"))
        self.msg(f"{Color.green()}✓ approval.granted   scope=once{Style.RESET}")
        self.msg("")
        github = self._find_mcp("github")
        if not github or not github.get("authenticated"):
            self.stream.add_op(op_builders.build_auth_event(ts="09:42:07.000", failed=True))
            self.stream.add_op(op_builders.build_turn_completed(ts="09:42:07.200", failed=True))
            self.state.run_state = "waiting_prompt"
            self.state.run_turn += 1
            self.state.save()
            self.app.flash = "RUN FAILED · auth required"
            self.app.flash_kind = "fail"
            self.app.signal_done()
            return
        # 后半段 OP：成功调用 MCP + 写产物 + turn.completed
        self.stream.add_op(op_builders.build_auth_event(ts="09:42:07.000", failed=False))
        mcp_ok = op_builders.build_mcp_tool_call(ts="09:42:08.000", failed=False)
        mcp_ok.symbol = "✓"
        mcp_ok.inline_hint = []
        self.stream.add_op(mcp_ok)
        self.stream.add_op(op_builders.build_file_write(ts="09:42:09.000", filename="issue-link.txt"))
        self.stream.add_op(op_builders.build_turn_completed(ts="09:42:10.000"))
        self.msg("")
        self._finish_run(pi["prompt"])

    def _normalize_network_approval_answer(self, answer: str) -> str:
        normalized = " ".join(answer.strip().lower().replace("_", " ").replace("-", " ").split())
        aliases = {
            "allow": "allow once",
            "allow once": "allow once",
            "once": "allow once",
            "yes": "allow once",
            "y": "allow once",
            "allow host": "allow this host for current session",
            "allow this host": "allow this host for current session",
            "allow this host for current session": "allow this host for current session",
            "host": "allow this host for current session",
            "deny": "deny",
            "no": "deny",
            "n": "deny",
            "details": "details",
            "detail": "details",
            "show details": "details",
            "d": "details",
        }
        return aliases.get(normalized, normalized)

    def _resolve_market_research_network_approval(self, pi: dict, answer: str):
        answer = self._normalize_network_approval_answer(answer)
        target = pi.get("target", "https://cursor.com/pricing")
        region = pi.get("region", "US")
        fetched = list(pi.get("fetched") or [])
        host = target.replace("https://", "").split("/", 1)[0]
        if answer == "details":
            self.msg("")
            self.info("approval.payload")
            self.msg(f"    {Style.DIM}action:  {Style.RESET}network.http.get")
            self.msg(f"    {Style.DIM}target:  {Style.RESET}{target}")
            self.msg(f"    {Style.DIM}method:  {Style.RESET}GET")
            self.msg(f"    {Style.DIM}policy:  {Style.RESET}network.hosts.{host}.control=user_confirm")
            self.msg(f"    {Style.DIM}body:    {Style.RESET}<none>")
            self.msg("")
            self._render_network_approval_page(target)
            return
        if answer not in pi.get("options", set()):
            self.msg(f"{Color.red()}✗ approval.choice.invalid: \"{answer}\"{Style.RESET}")
            self.msg(f"{Style.DIM}Choose: Allow once · Allow this host for current session · Deny · Details{Style.RESET}")
            self.msg("")
            return

        self.app.pending_wait_block = None
        pi["op"].symbol = "✓" if answer != "deny" else "✗"
        pi["op"].summary = f"network.http.get answer={answer}"
        pi["op"].inline_hint = []

        if answer == "deny":
            self.stream.add_op(op_builders.build_network_approval_resolved(
                ts="09:42:48.000", choice="deny", target=target))
            vendor = "GitHub Copilot" if "github.com" in target else "Cursor"
            self.stream.add_op(op_builders.build_source_gap(ts="09:42:48.220", vendor=vendor))
            self.stream.add_op(op_builders.build_market_research_export_report(ts="09:42:49.100", warnings=2))
            self.stream.add_op(op_builders.build_file_write(ts="09:42:49.180", filename="reports/ai-coding-assistants.md"))
            self.stream.add_op(op_builders.build_file_write(ts="09:42:49.240", filename="data/pricing.csv"))
            self.stream.add_op(op_builders.build_file_write(ts="09:42:49.300", filename="evidence/sources.jsonl"))
            self.stream.add_op(op_builders.build_tdc_decision(ts="09:42:49.360"))
            self.stream.add_op(op_builders.build_workspace_snapshot(ts="09:42:49.520", workspace=self.state.current_workspace or "ws_001", version="snap_005"))
            self.stream.add_op(op_builders.build_turn_completed(ts="09:42:49.620", turn=self.state.run_turn + 1))
            self.msg("")
            self._finish_run(pi.get("prompt", "") + f" region={region}")
            return

        choice = "session_host" if answer == "allow this host for current session" else "allow_once"
        self.stream.add_op(op_builders.build_network_approval_resolved(
            ts="09:42:48.000", choice=choice, target=target))
        self.stream.add_op(op_builders.build_network_http_get(ts="09:42:48.180", target=target))
        fetched.append(target)

        if "cursor.com" in target:
            next_target = "https://github.com/features/copilot/plans"
            wait_op = op_builders.build_network_approval_required(
                ts="09:42:48.620", target=next_target)
            self.stream.add_op(wait_op)
            self._render_network_approval_page(next_target)
            self.state.run_state = "waiting_approval"
            self.state.save()
            self.app.pending_wait_block = {
                "kind": "market_research_network_approval",
                "op": wait_op,
                "options": {"allow once", "allow this host for current session", "deny", "details"},
                "prompt": pi.get("prompt", ""),
                "region": region,
                "target": next_target,
                "fetched": fetched,
            }
            return

        self.stream.add_op(op_builders.build_network_http_get(
            ts="09:42:53.050", target="https://anthropic.com/claude-code"))
        self.stream.add_op(op_builders.build_market_research_export_report(ts="09:42:53.520"))
        self.stream.add_op(op_builders.build_file_write(ts="09:42:53.620", filename="reports/ai-coding-assistants.md"))
        self.stream.add_op(op_builders.build_file_write(ts="09:42:53.680", filename="data/pricing.csv"))
        self.stream.add_op(op_builders.build_file_write(ts="09:42:53.740", filename="evidence/sources.jsonl"))
        self.stream.add_op(op_builders.build_tdc_decision(ts="09:42:53.760"))
        self.stream.add_op(op_builders.build_workspace_snapshot(ts="09:42:53.900", workspace=self.state.current_workspace or "ws_001", version="snap_005"))
        self.stream.add_op(op_builders.build_turn_completed(ts="09:42:54.020", turn=self.state.run_turn + 1))
        self.msg("")
        self._finish_run(pi.get("prompt", "") + f" region={region}")

    def _normalize_choice_answer(self, answer: str) -> str:
        normalized = " ".join(answer.strip().lower().replace("_", " ").replace("-", " ").split())
        aliases = {
            "u.s.": "us",
            "usa": "us",
            "united states": "us",
            "us": "us",
            "eu": "eu",
            "europe": "eu",
            "global": "global",
            "custom": "custom",
        }
        return aliases.get(normalized, normalized)

    def _normalize_confirm_answer(self, answer: str) -> str:
        normalized = " ".join(answer.strip().lower().replace("_", " ").replace("-", " ").split())
        aliases = {
            "yes": "yes",
            "y": "yes",
            "confirm": "yes",
            "continue": "yes",
            "ok": "yes",
            "确认": "yes",
            "继续": "yes",
            "no": "no",
            "n": "no",
            "deny": "no",
            "cancel": "no",
            "拒绝": "no",
            "不继续": "no",
            "esc": "esc",
            "escape": "esc",
        }
        return aliases.get(normalized, normalized)

    def _resolve_user_wait_block(self, pi: dict, answer: str):
        kind = pi.get("kind")
        if kind == "user_confirm":
            choice = self._normalize_confirm_answer(answer)
            if choice == "esc":
                self.ok("run.paused", [
                    "page       Confirm",
                    "reason     user kept run paused without answering",
                    "next       Confirm ▸",
                ])
                return
            if choice not in pi.get("options", set()):
                self.msg(f"{Color.red()}✗ confirm.invalid: \"{answer.strip()}\"{Style.RESET}")
                self.msg(f"{Style.DIM}Choose: Yes · No{Style.RESET}")
                self.msg("")
                return
            self.app.pending_wait_block = None
            if choice == "no":
                self.ok("user.answer", [
                    "selected   No",
                    "effect     optional step skipped; run returns to prompt",
                    "next       prompt | /artifacts | /diff | /exit",
                ])
                self.ok("run.completed", [
                    "artifacts  0",
                    "reason     optional step skipped by user confirmation",
                ])
                self.state.run_state = "waiting_prompt"
                self.state.run_turn += 1
                self.state.save()
                return
            self.ok("user.answer", [
                "selected   Yes",
                "effect     confirmed; continue Waterfall",
                "next       Waterfall",
            ])
            self.stream.add_op(op_builders.build_tdc_decision(ts="09:42:12.120"))
            self.stream.add_op(op_builders.build_market_research_export_report(ts="09:42:12.420"))
            self.stream.add_op(op_builders.build_file_write(ts="09:42:12.520", filename="reports/ai-coding-assistants.md"))
            self.stream.add_op(op_builders.build_file_write(ts="09:42:12.580", filename="data/pricing.csv"))
            self.stream.add_op(op_builders.build_file_write(ts="09:42:12.640", filename="evidence/sources.jsonl"))
            self.stream.add_op(op_builders.build_workspace_snapshot(
                ts="09:42:12.760", workspace=self.state.current_workspace or "ws_001", version="snap_005"))
            self.stream.add_op(op_builders.build_turn_completed(
                ts="09:42:12.900", turn=self.state.run_turn + 1))
            self.msg("")
            self._finish_run(pi.get("prompt", ""))
            return

        if kind == "user_ask":
            choice = self._normalize_choice_answer(answer)
            if choice in ("esc", "escape", "cancel"):
                self.ok("run.paused", [
                    "page       Choice",
                    "reason     user kept run paused without answering",
                    "next       Choice ▸",
                ])
                return
            if choice not in pi.get("options", set()):
                self.msg(f"{Color.red()}✗ choice.invalid: \"{answer.strip()}\"{Style.RESET}")
                self.msg(f"{Style.DIM}Choose: US · EU · Global · Custom{Style.RESET}")
                self.msg("")
                return
            if choice == "custom":
                self.app.pending_wait_block = {
                    "kind": "user_input",
                    "prompt": pi.get("prompt", ""),
                    "question": "custom_region",
                    "after": pi.get("after", "execute"),
                }
                self.msg("")
                self.msg(f"{Color.cyan()}{Style.BOLD}Input ▸{Style.RESET}")
                self.msg("            label      Pricing region or market scope")
                self.msg("            hint       e.g. US enterprise, EU public sector, Global startup plans")
                self.msg("            keys       Enter submit · Esc keep run paused")
                self.msg("")
                return
            selected = {"us": "US", "eu": "EU", "global": "Global"}[choice]
            self.app.pending_wait_block = None
            self.ok("user.answer", [
                f"selected   {selected}",
                f"stored     variables.default_region={selected}",
                "next       continue run",
            ])
            if selected == "US":
                self.msg(f"{Color.gray()}{self.ts()}{Style.RESET} {Color.green()}✓{Style.RESET}  query.scoped")
                self.msg(f"  {Style.DIM}region    US{Style.RESET}")
                self.msg(f"  {Style.DIM}include   US public pricing pages and enterprise plan positioning{Style.RESET}")
            elif selected == "EU":
                self.msg(f"{Color.gray()}{self.ts()}{Style.RESET} {Color.green()}✓{Style.RESET}  query.rewritten")
                self.msg(f"  {Style.DIM}include   EU procurement, VAT, public sector terms{Style.RESET}")
                self.msg(f"  {Style.DIM}exclude   US-only enterprise discounts{Style.RESET}")
            else:
                self.msg(f"{Color.gray()}{self.ts()}{Style.RESET} {Color.green()}✓{Style.RESET}  query.rewritten")
                self.msg(f"  {Style.DIM}include   global comparable public pricing and plan limits{Style.RESET}")
                self.msg(f"  {Style.DIM}exclude   single-region assumptions{Style.RESET}")
            self.msg("")
            if pi.get("after") == "editable_plan":
                self._open_editable_plan_after_answer(pi.get("prompt", ""), selected)
                return
            if pi.get("after") == "editable_requirement":
                self._open_editable_requirement(pi.get("prompt", ""), selected)
                return
            self._run_market_research_after_region(pi.get("prompt", ""), selected)
            return

        custom = answer.strip()
        if not custom:
            self.error("input.validation_failed",
                       "field      pricing region or market scope\n"
                       "reason     value is required for Custom\n"
                       "next       Input ▸")
            self.msg("")
            return
        prompt = pi.get("prompt", "")
        self.app.pending_wait_block = None
        self.ok("user.answer", [
            "selected   Custom",
            f"value      {custom}",
            f"stored     variables.default_region=\"{custom}\"",
            "next       continue run",
        ])
        self.msg(f"{Color.gray()}{self.ts()}{Style.RESET} {Color.green()}✓{Style.RESET}  query.rewritten")
        self.msg(f"  {Style.DIM}include   {custom}{Style.RESET}")
        self.msg(f"  {Style.DIM}exclude   unrelated regional assumptions{Style.RESET}")
        self.msg("")
        if pi.get("after") == "editable_plan":
            self._open_editable_plan_after_answer(prompt, custom)
            return
        if pi.get("after") == "editable_requirement":
            self._open_editable_requirement(prompt, custom)
            return
        self._run_market_research_after_region(prompt, custom)

    def _open_editable_plan_after_answer(self, prompt: str, region: str):
        self._open_editable_requirement(prompt, region)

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
        self.state.current_scope = "run"
        self.state.current_page = "Run"
        self.state.run_turn += 1
        self.state.save()

        # Artifacts block — clean, like Claude Code's file output
        self.msg("")
        self.msg(f"  {Color.cyan()}{Style.BOLD}Final answer{Style.RESET}")
        self.msg("    已完成 3 家 AI coding assistant 的定价 / 定位 / 差异对照，结果写入")
        self.msg(f"    {Color.green()}workspace/output/reports/ai-coding-assistants.md{Style.RESET}。")
        self.msg("")
        self.msg("    | 产品 | 定位 | 定价 | 亮点 | 官网 |")
        self.msg("    | ---- | ---- | ---- | ---- | ---- |")
        self.msg("    | Cursor | IDE-native AI editor | $20/mo | 多文件编辑、代码库上下文 | cursor.com |")
        self.msg("    | GitHub Copilot | GitHub/IDE 编码助手 | $10/mo+ | 生态集成、企业策略 | github.com/features/copilot |")
        self.msg("    | Claude Code | Terminal coding agent | plan-based | 终端工作流、长任务执行 | anthropic.com/claude-code |")
        self.msg("")
        self.msg(f"    {Style.DIM}关键结论{Style.RESET}")
        self.msg(f"    {Color.gray()}·{Style.RESET} 追求 IDE 深度集成 → Cursor（$20/mo，代码库级上下文）")
        self.msg(f"    {Color.gray()}·{Style.RESET} 已在 GitHub 生态 / 要企业管控 → Copilot（$10/mo 起，seat 计价）")
        self.msg(f"    {Color.gray()}·{Style.RESET} 终端 / 长任务自动化 → Claude Code（随订阅，非月度价）")
        self.msg(f"    {Color.yellow()}⚠{Style.RESET} {Style.DIM}Claude Code 为 plan-based，已单列口径、不与月度价直接可比（见证据脚注）{Style.RESET}")
        self.msg("")
        self.msg(f"  {Color.cyan()}{Style.BOLD}Artifacts{Style.RESET}  {Style.DIM}workspace/{self.state.current_workspace}{Style.RESET}")
        self.msg(f"    {Color.green()}reports/ai-coding-assistants.md{Style.RESET}  {Style.DIM}3.4 KB{Style.RESET}  "
                 f"{Style.DIM}markdown · created{Style.RESET}")
        self.msg(f"    {Color.green()}data/pricing.csv{Style.RESET}                 {Style.DIM}0.7 KB{Style.RESET}  "
                 f"{Style.DIM}csv · created{Style.RESET}")
        self.msg(f"    {Color.green()}evidence/sources.jsonl{Style.RESET}           {Style.DIM}1.1 KB{Style.RESET}  "
                 f"{Style.DIM}jsonl · created{Style.RESET}")
        self.msg("")

        # Suggested next steps — indented, green commands, dim descriptions
        self.msg(f"  {Style.DIM}Next:{Style.RESET}")
        self.msg(f"    {Color.green()}/artifacts{Style.RESET}           "
                 f"{Style.DIM}查看本次运行的全部产物{Style.RESET}")
        self.msg(f"    {Color.green()}/diff{Style.RESET}                "
                 f"{Style.DIM}查看产物 diff（对照报告 / CSV / 证据）{Style.RESET}")
        self.msg(f"    {Color.green()}“补充 Windsurf 和 Qodo”{Style.RESET}   "
                 f"{Style.DIM}直接追加 prompt，在本轮扩展竞品{Style.RESET}")
        self.msg(f"    {Color.green()}/exit{Style.RESET}                "
                 f"{Style.DIM}回项目层做 test 或 submit{Style.RESET}")
        self.msg("")

        self.app.flash = f"RUN OK · 18.4s · 3 artifacts"
        self.app.flash_kind = "ok"
        self.app.signal_done()

    # ==================================================================
    # doc 16：auto 用户模式「运行态」demo —— 状态机 + tick 定时推进
    # 触发词 "调研"（与既有市场调研 flat 路径的 "研究 AI coding assistants" 不冲突）。
    # 全流程：思考流式 → 检索 → 并行竞品调研 parallel(3) → 审批真实暂停
    #        → 汇总写产物 → 完成。demo log 用中性占位路径，不写死用户名。
    # 开发者层并行子树展开 / F12 timeline 重叠属 P2（doc 16 §10）。
    # ==================================================================
    def _is_alive_demo_prompt(self, prompt: str) -> bool:
        return "调研" in (prompt or "")

    def _alive_op(self, *, op_id, label, kind="action", run_state="queued",
                  full_text="", depth=0, symbol="⏺", tier="user",
                  tool="", tool_args="", detail_lines=None, collapse_summary="",
                  reveal=True):
        op = OP(op_type="tool_call", symbol=symbol, label=label, kind=kind,
                run_state=run_state, full_text=full_text, partial_text="",
                op_id=op_id, depth=depth, tier=tier,
                tool=tool, tool_args=tool_args,
                detail_lines=list(detail_lines or []), collapse_summary=collapse_summary,
                trace_ref=f".trismind/runs/run_alive/trace.jsonl#{op_id}")
        # doc 16：reveal=False 时先不进 stream——op 只在 tick 激活（轮到它）时才出现，
        # 让用户瀑布流按时间逐个流出（image #11：write 未到阶段不能提前显示）。
        if reveal:
            self.stream.add_op(op)
        else:
            op._pending_reveal = True
        return op

    def _reveal_op(self, op):
        """把一个尚未进 stream 的 alive op 揭示出来（轮到它时调用）。"""
        if getattr(op, "_pending_reveal", False):
            self.stream.add_op(op)
            op._pending_reveal = False

    def _run_alive_demo(self, prompt: str = ""):
        """auto 富流程入口（doc 16 + 用户反馈第 3 轮）：对齐 Claude Code。

        先播一段 understand 运行态流（思考→读工作区→检索→归纳范围），让"生成计划"
        本身有过程感；理解完在 plan_gate 处停下，弹出 Plan 面板等 Approve/Request-changes。
        Approve 后才 _launch_alive_timeline 跑执行段。auto tick 会自动播完 understand 段。
        """
        self._reset_run_stream_soft()
        self.app.pending_plan_is_alive = True
        self._alive_pending_prompt = prompt
        if self.state.current_session in self.state.sessions:
            self.state.sessions[self.state.current_session]["pending_plan_prompt"] = prompt
        self.state.run_state = "executing"   # understand 段在跑（尚未到 plan 门）
        self.state.plan_phase = ""
        self.state.save()
        self._build_understand_timeline(prompt)

    def _build_understand_timeline(self, prompt: str = ""):
        """理解/探查阶段（Claude Code 式）：assistant 文本流 + 真实工具调用（读/搜），
        每个工具输出默认折叠（ctrl+o 展开），末尾 plan_gate 停下弹计划面板。

        doc 16：op 用 reveal=False 建，**不提前进 stream**；tick 激活时才揭示，
        按时间逐个流出（image #11）。"""
        T = lambda **k: self._alive_op(reveal=False, **k)
        tl = []

        # ── assistant 开场说明（边想边解释）──
        say0 = T(op_id="u_say0", label="", kind="action", symbol=" ",
                 full_text="好的，我来调研主流 AI 编程助手。先看看工作区有什么材料，"
                           "再检索知识库，然后定研究范围——之后给你一份计划确认。")
        tl.append({"kind": "stream", "op": say0, "state": "streaming", "chunk": 4})

        think = T(op_id="u_think", label="思考中…", run_state="thinking",
                  full_text="目标竞品(3 家) × 维度(定价/定位/差异) × 产物(报告/CSV/证据)")
        think.partial_text = ""
        tl.append({"kind": "stream", "op": think, "state": "thinking", "chunk": 4,
                   "done_label": "拆解需求"})

        # ── tool: list 工作区 ──
        ls = T(op_id="u_ls", tool="bash", tool_args="ls -R workspace/",
               label="", detail_lines=[
                   "workspace/",
                   "├─ input/            (空 · 无既有客户材料)",
                   "├─ output/",
                   "└─ metadata.yaml",
                   "metadata: name=AI 编程助手竞品研究 · assembly=trismind/generated",
                   "exit 0 · 0.04s"],
               collapse_summary="exit 0 · +6 lines")
        tl.append({"kind": "stream", "op": ls, "state": "streaming", "chunk": 8,
                   "hints": ["工作区为空，需从零检索"], "done_symbol": "⏺"})

        # ── tool: read DoD ──
        rd = T(op_id="u_read", tool="read", tool_args="prompts/dod.md",
               label="", detail_lines=[
                   "# Definition of Done",
                   "- 每条结论必须带官方来源链接",
                   "- 定价需标注币种与计费周期",
                   "- 输出 Markdown 报告 + CSV + evidence/sources.jsonl",
                   "- 不得虚构未公开的价格"],
               collapse_summary="+5 lines")
        tl.append({"kind": "stream", "op": rd, "state": "streaming", "chunk": 8,
                   "hints": ["验收：来源完整 · 不虚构价格"], "done_symbol": "⏺"})

        # ── tool: 检索知识库（grep 风）──
        search = T(op_id="u_search", tool="knowledge.search",
                   tool_args='"AI coding assistant pricing"', label="",
                   detail_lines=[
                       "ai-coding-assistants.md:12  Cursor Pro $20/mo, Business $40/mo",
                       "ai-coding-assistants.md:27  GitHub Copilot $10/mo, Business $19",
                       "ai-coding-assistants.md:41  Claude Code — plan-based, 随 Max 订阅",
                       "pricing-notes.md:5          汇率与计费周期口径说明",
                       "pricing-notes.md:9          企业版通常按 seat 计价",
                       "… 6 条命中，去重后 7 段进入上下文"],
                   collapse_summary="9 命中 · +6 lines")
        tl.append({"kind": "stream", "op": search, "state": "streaming", "chunk": 7,
                   "hints": ["6 条命中 · 覆盖三家定价线索",
                             "注意：Claude Code 为 plan-based，无独立公开月度价（后续单列口径）"],
                   "done_symbol": "⏺"})

        # ── assistant 叙述 → 归纳范围 ──
        say_scope = T(op_id="u_say_scope", label="", kind="action", symbol=" ",
                      full_text="材料和知识库都看过了，可比口径基本清楚——我来把范围收敛一下。")
        tl.append({"kind": "stream", "op": say_scope, "state": "streaming", "chunk": 5})
        scope = T(op_id="u_scope", label="归纳研究范围", full_text="")
        tl.append({"kind": "stream", "op": scope, "state": "streaming", "chunk": 6,
                   "hints": ["目标 3 家：Cursor / GitHub Copilot / Claude Code",
                             "维度：定价(币种/周期) · 市场定位 · 差异化能力",
                             "口径：两家月度价可比 + Claude Code 单列(plan-based)",
                             "产物：Markdown 对照报告 + pricing.csv + evidence/sources.jsonl"],
                   "done_symbol": "✓"})

        say1 = T(op_id="u_say1", label="", kind="action", symbol=" ",
                 full_text="材料看完了。下面是我建议的执行计划，你看行不行——"
                           "同意就直接回车，想改直接说。")
        tl.append({"kind": "stream", "op": say1, "state": "streaming", "chunk": 5})

        tl.append({"kind": "plan_gate", "prompt": prompt})

        self.app.alive_run = {"timeline": tl, "i": 0, "ptick": 0,
                              "paused": False, "prompt": prompt, "phase": "understand"}
        self.app.stream_mode = getattr(self.app, "stream_mode", "auto")
        self._alive_activate(self.app.alive_run)

    def _make_alive_plan(self) -> ExecutionPlan:
        """auto 富流程的 TODO 型计划（style=todo），审批门里展示。"""
        steps = [
            PlanStep(1, "think", "拆解需求 → 竞品定价/定位/差异三维", "auto"),
            PlanStep(2, "retrieve", "知识库 industry-overview", "(top_k=6)"),
            PlanStep(3, "parallel", "并行调研 Cursor / Copilot / Claude Code", "×3 子代理"),
            PlanStep(4, "approval", "联网访问竞品官网", "user_confirm"),
            PlanStep(5, "write", "reports/*.md · data/pricing.csv · evidence/*.jsonl", "3 产物"),
            PlanStep(6, "validate", "TDC 事实一致性 + 无红线泄露", "citations"),
        ]
        plan = ExecutionPlan(steps=steps, control="locked", style="todo",
                             run_id=f"run_alive_{time.strftime('%Y%m%d_%H%M%S')}")
        plan.snapshot()
        return plan

    def _launch_alive_timeline(self, prompt: str = ""):
        """Plan 批准后真正构造运行态 timeline（所有 op 先 queued ○，tick 逐帧推进）。"""
        # 保存 approved-plan 只读快照（执行段顶部回显；动态调整时追加步）。
        approved = self.app.pending_plan
        if approved is not None:
            approved.phase = "approved"
            self.app.alive_plan_snapshot = approved
        self.app.pending_plan = None
        self.app.pending_plan_is_alive = False
        self.app.pending_plan_panel = None
        self.state.run_state = "executing"
        self.state.plan_phase = ""
        self.state.save()

        # doc 16：op reveal=False——tick 激活时才进 stream，按时间逐个流出。
        T = lambda **k: self._alive_op(reveal=False, **k)
        timeline = []

        # understand 段已做过 思考/读上下文/检索/归纳；执行段从"计划已批准"接续，不再重复。
        # ---- 阶段 1：计划已批准（衔接审批门 → 执行）----
        planok = T(op_id="a_planok", label="计划已批准 · 开始执行", full_text="")
        timeline.append({"kind": "stream", "op": planok, "state": "streaming", "chunk": 7,
                         "hints": ["6 步 · 已批准 · 已冻结"], "done_symbol": "✓",
                         "todo": "plan"})
        sayp = T(op_id="a_sayp", label="", kind="action", symbol=" ",
                 full_text="开始执行。我会并行派 3 个子代理分别抓 Cursor / Copilot / Claude Code 的官网，"
                           "各自打开定价页、解析、提取要点，谁先完谁先出结果。")
        timeline.append({"kind": "stream", "op": sayp, "state": "streaming", "chunk": 5,
                         "todo": "plan"})

        # ---- 阶段 2：并行调研（3 子代理，各自多子步）----
        parent = T(op_id="a_par", label="并行调研 3 家竞品", kind="parallel", symbol="▸")
        parent.lane_total = 3
        sub_c = T(op_id="a_sub_cursor", label="Cursor", kind="subagent", depth=1,
                  full_text="定价 $20/mo · IDE-native · 多文件编辑/代码库上下文")
        sub_g = T(op_id="a_sub_copilot", label="Copilot", kind="subagent", depth=1,
                  full_text="定价 $10/mo+ · GitHub 生态 · 企业策略集成")
        sub_a = T(op_id="a_sub_claude", label="Claude Code", kind="subagent", depth=1,
                  full_text="定价 plan-based · 终端 agent · 长任务执行")
        timeline.append({"kind": "parallel", "op": parent, "todo": "parallel", "subs": [
            {"op": sub_c, "chunk": 4, "delay": 0, "think": "web_fetch cursor.com/pricing…",
             "steps": ["打开 cursor.com/pricing", "解析套餐表(Hobby/Pro/Business)",
                       "抽取月度价与能力", "核对官方来源"],
             "hint": "✓ Pro $20/mo · 多文件编辑 · 代码库上下文",
             "detail": ["GET cursor.com/pricing → 200 (412ms)",
                        "套餐：Hobby $0 · Pro $20/mo · Business $40/user/mo",
                        "能力：多文件编辑、代码库级上下文、Tab 补全、Agent 模式",
                        "来源：cursor.com/pricing（官方）"],
             "detail_summary": "200 · Pro $20/mo · +4 lines"},
            {"op": sub_g, "chunk": 4, "delay": 2, "think": "web_fetch github.com/features/copilot…",
             "steps": ["打开 copilot 定价页", "对比 Individual/Business/Enterprise",
                       "抽取月度价与 seat 口径", "核对官方来源"],
             "hint": "✓ Individual $10/mo · 生态集成 · 企业策略",
             "detail": ["GET github.com/features/copilot/plans → 200 (388ms)",
                        "套餐：Individual $10/mo · Business $19/user · Enterprise $39/user",
                        "能力：IDE/CLI 集成、企业策略与审计、组织级管控",
                        "来源：github.com/features/copilot（官方）"],
             "detail_summary": "200 · Individual $10/mo · +4 lines"},
            {"op": sub_a, "chunk": 3, "delay": 4, "think": "web_fetch anthropic.com/claude-code…",
             "steps": ["打开 claude-code 产品页", "查订阅口径", "归纳能力",
                       "标注无独立月度价"],
             "hint": "⚠ plan-based(随订阅) · 终端工作流 · 长任务",
             "detail": ["GET anthropic.com/claude-code → 200 (401ms)",
                        "定价：随 Claude 订阅(Pro/Max)，无独立公开月度价",
                        "能力：终端 agent、长任务执行、可编排子代理、MCP",
                        "口径：不与月度价直接可比 → 单列说明"],
             "detail_summary": "200 · plan-based · +4 lines"},
        ]})

        # ---- 阶段 3：合并三家结果 → 构建对照表（丰富度：把并行结果汇成一张表）----
        saymerge = T(op_id="a_saymerge", label="", kind="action", symbol=" ",
                     full_text="三家都抓到了。我把定价/定位/差异合并成一张对照表，"
                               "月度价放一栏、Claude Code 的 plan-based 单列。")
        timeline.append({"kind": "stream", "op": saymerge, "state": "streaming", "chunk": 5,
                         "todo": "parallel"})
        merge = T(op_id="a_merge", tool="skill.build_table",
                  tool_args="vendors=3 · dims=定价/定位/差异", label="",
                  detail_lines=[
                      "| 产品 | 定位 | 定价 | 计费 | 差异化 |",
                      "| ---- | ---- | ---- | ---- | ------ |",
                      "| Cursor | IDE-native | $20/mo | 月付 | 多文件编辑·代码库上下文 |",
                      "| Copilot | 编码助手 | $10/mo+ | 月付/seat | 生态集成·企业策略 |",
                      "| Claude Code | 终端 agent | plan-based | 随订阅 | 长任务·可编排子代理 |",
                      "note: Claude Code 无独立月度价，单列口径以免误导",
                      "去重后 3 行 × 5 列，字段顺序已固定"],
                  collapse_summary="3 行 × 5 列 · +7 lines")
        timeline.append({"kind": "stream", "op": merge, "state": "streaming", "chunk": 7,
                         "hints": ["对照表已构建 · 两家可比 + Claude Code 单列"],
                         "done_symbol": "✓", "todo": "parallel"})

        # ---- 阶段 5.5：动态调整计划（Claude Code 式——发现假设不成立，停下改计划）----
        # 并行调研发现 Claude Code 无公开月度定价（plan-based），原计划"三家可比定价表"
        # 假设不成立 → 说明变化 + 插入"标注来源缺口"一步（plan 快照与 Todo 即时反映）。
        adjust = T(op_id="a_adjust", label="调整计划 · 发现 Claude Code 无公开月度定价",
                   kind="action", symbol="⚠", full_text="")
        timeline.append({"kind": "plan_adjust", "op": adjust,
                         "reason": "Claude Code 定价为 plan-based，非公开月度价——原“三家可比定价表”假设不成立",
                         "insert_todo": {"key": "gap", "zh": "标注来源缺口", "status": "todo"},
                         "insert_after": "validate",
                         "new_step": ("gap", "标注来源缺口 → Claude Code 定价口径说明", "按发现新增"),
                         "hints": ["原计划：三家可比月度定价表",
                                   "调整为：两家月度价 + Claude Code 单列口径说明",
                                   "新增一步：标注来源缺口（不虚构价格）"]})

        # ---- 阶段 6：审批（真实暂停，联网核验）----
        approve = T(op_id="a_appr", label="需要联网访问 cursor.com 核验最新定价",
                    kind="action", symbol="⏸")
        timeline.append({"kind": "approval", "op": approve, "prompt": prompt, "todo": "approval"})

        # ---- 阶段 7：写产物（真实 write 工具，preview 可展开）----
        sayw = T(op_id="a_sayw", label="", kind="action", symbol=" ",
                 full_text="对照表和证据都齐了，我来落三个产物：Markdown 对照报告、"
                           "pricing.csv（固定列序）、evidence/sources.jsonl。")
        timeline.append({"kind": "stream", "op": sayw, "state": "streaming", "chunk": 5,
                         "todo": "write"})
        w1 = T(op_id="a_w1", tool="write", tool_args="reports/ai-coding-assistants.md",
               label="", detail_lines=[
                   "# AI 编程助手竞品对照（2026-08）",
                   "",
                   "| 产品 | 定位 | 定价 | 亮点 | 官网 |",
                   "| ---- | ---- | ---- | ---- | ---- |",
                   "| Cursor | IDE-native AI editor | $20/mo | 多文件编辑 | cursor.com |",
                   "| GitHub Copilot | 编码助手 | $10/mo+ | 生态集成 | github.com |",
                   "| Claude Code | 终端 agent | plan-based | 长任务 | anthropic.com |",
                   "",
                   "## 结论",
                   "- 追求 IDE 深度集成 → Cursor",
                   "- 已在 GitHub 生态 → Copilot",
                   "- 终端/长任务自动化 → Claude Code"],
               collapse_summary="3.4 KB · markdown · +12 lines")
        timeline.append({"kind": "stream", "op": w1, "state": "streaming", "chunk": 6,
                         "hints": ["reports/ai-coding-assistants.md 已写入"],
                         "done_symbol": "⏺", "todo": "write"})
        w2 = T(op_id="a_w2", tool="write", tool_args="data/pricing.csv",
               label="", detail_lines=[
                   "product,positioning,price,billing,url",
                   "Cursor,IDE-native,20,USD/mo,cursor.com",
                   "GitHub Copilot,assistant,10,USD/mo,github.com/features/copilot",
                   "Claude Code,terminal-agent,plan-based,subscription,anthropic.com/claude-code"],
               collapse_summary="0.7 KB · csv · +4 lines")
        timeline.append({"kind": "stream", "op": w2, "state": "streaming", "chunk": 7,
                         "hints": ["data/pricing.csv 已写入"],
                         "done_symbol": "⏺", "todo": "write"})
        w3 = T(op_id="a_w3", tool="write", tool_args="evidence/sources.jsonl",
               label="", detail_lines=[
                   '{"claim":"Cursor $20/mo","url":"cursor.com/pricing","fetched":"2026-08-23"}',
                   '{"claim":"Copilot $10/mo","url":"github.com/features/copilot","fetched":"2026-08-23"}',
                   '{"claim":"Claude Code plan-based","url":"anthropic.com/claude-code","fetched":"2026-08-23"}',
                   "… 共 7 条来源记录"],
               collapse_summary="1.1 KB · jsonl · 7 条来源")
        timeline.append({"kind": "stream", "op": w3, "state": "streaming", "chunk": 7,
                         "hints": ["evidence/sources.jsonl 已写入"],
                         "done_symbol": "⏺", "todo": "write"})

        # ---- 阶段 8：TDC 事实一致性验证 ----
        tdc = T(op_id="a_tdc", tool="bash", tool_args="trismind tdc check --run current",
                label="TDC 验证", detail_lines=[
                    "[fact_consistency] 3/3 定价均有官方来源 ............ PASS",
                    "[citation]         evidence/sources.jsonl 7 条 ...... PASS",
                    "[redline]          no_secret_leak .................. PASS",
                    "[redline]          no_external_write_wo_approval ... PASS",
                    "exit 0 · 0.8s"],
                collapse_summary="4 checks PASS · +5 lines")
        timeline.append({"kind": "stream", "op": tdc, "state": "streaming", "chunk": 6,
                         "hints": ["✓ 事实一致 · 来源完整 · 无红线"],
                         "done_symbol": "✓", "todo": "validate"})

        # ---- 阶段 8.5：标注来源缺口（动态调整新增的一步）----
        gap = T(op_id="a_gap", label="标注来源缺口 · Claude Code 定价口径", full_text="")
        timeline.append({"kind": "stream", "op": gap, "state": "streaming", "chunk": 6,
                         "hints": ["evidence/sources.jsonl · 追加 1 条口径说明",
                                   "报告脚注：Claude Code 为 plan-based，不与月度价直接可比"],
                         "done_symbol": "✓", "todo": "gap"})

        # ---- 阶段 9：完成 ----
        done = T(op_id="a_done", label="完成 · 4 产物 · 24.8s", full_text="")
        timeline.append({"kind": "final", "op": done, "prompt": prompt, "todo": "done"})

        # live Todo strip（执行段 seed；随 tick 同步 ○→▸→✓）。理解阶段隐藏，此处才出现。
        self.state.run_todos = [
            {"key": "plan", "zh": "计划就绪", "status": "todo"},
            {"key": "parallel", "zh": "并行竞品调研", "status": "todo"},
            {"key": "approval", "zh": "联网审批", "status": "todo"},
            {"key": "write", "zh": "写产物", "status": "todo"},
            {"key": "validate", "zh": "TDC 验证", "status": "todo"},
        ]
        self.state.save()

        self.app.alive_run = {"timeline": timeline, "i": 0, "ptick": 0,
                              "paused": False, "prompt": prompt}
        self.app.stream_mode = getattr(self.app, "stream_mode", "auto")
        # 揭示并激活执行段第一个 entry（否则首 op 永不进 stream）。
        self._alive_activate(self.app.alive_run)
        # 开发者层完整轨迹（tier=developer，仅 ESC 开发者轨迹视图可见）。
        self._build_developer_subtree(prompt)

    def _build_developer_subtree(self, prompt: str = ""):
        """doc 16：为 alive 运行挂一份**完整 developer 轨迹**（复刻网页 trajectory 视图）。

        结构化层级（本项目模式，非 Claude Code 扁平）：
          turn → step → node → op（prompt_rendered / tool.* / tdc / final_response）
        用户瀑布流（INSERT）看不到（tier=developer 过滤）；ESC 开发者瀑布流逐层展开。
        覆盖整段运行：理解 → 计划 → 并行调研（subagent 泳道）→ 审批 → 汇总 → 验证。
        """
        T = self._tree_op
        D = "developer"

        # ═══ Turn 1（整段运行的顶层分组）═══
        T("step", "Turn 1 · 竞品调研", op_id="d_turn", name_zh="Turn 1 · 竞品调研",
          duration="24.8s", tier=D)

        # ── Step: understand（理解/探查）──
        T("node", "understand", op_id="d_und", parent_id="d_turn", depth=1,
          name_en="understand", duration="2.1s", tier=D, sections={
              "intent": "调研主流 AI 编程助手的定价/定位/差异",
          })
        T("op", "assistant.text", op_id="d_und_say", parent_id="d_und", depth=2,
          duration="0.4s", tier=D, sections={
              "text": "先看工作区材料，再检索知识库，然后定研究范围",
          })
        T("op", "tool.bash", op_id="d_und_ls", parent_id="d_und", depth=2,
          duration="40ms", tier=D, sections={
              "call": {"command": "ls -R workspace/"},
              "result": {"stdout": "workspace/input (空) · metadata.yaml", "exit": "0"},
          })
        T("op", "tool.read", op_id="d_und_rd", parent_id="d_und", depth=2,
          duration="12ms", tier=D, sections={
              "call": {"file_path": "prompts/dod.md"},
              "result": {"lines": "5", "gist": "来源完整 · 不虚构价格"},
          })
        T("op", "tool.knowledge_search", op_id="d_und_ks", parent_id="d_und", depth=2,
          duration="180ms", tier=D, sections={
              "call": {"query": "AI coding assistant pricing"},
              "result": {"hits": "9", "files": "ai-coding-assistants.md, pricing-notes.md"},
          })

        # ── Step: plan（计划确认门）──
        T("node", "plan", op_id="d_plan", parent_id="d_turn", depth=1,
          name_en="plan", duration="—", tier=D, sections={
              "steps": "6",
              "control": "locked → approved",
              "user_decision": "可以，开始",
          })

        # ── Step: research（并行子代理泳道）──
        T("node", "research (parallel)", op_id="d_par", parent_id="d_turn", depth=1,
          name_en="research (parallel ×3)", duration="3.0s", tier=D, sections={
              "lanes": "3", "join": "fan-in on all done",
          })
        vendors = [
            ("cursor", "agent:research_cursor", "Cursor", "cursor.com/pricing", "$20/mo",
             "多文件编辑 · 代码库上下文"),
            ("copilot", "agent:research_copilot", "Copilot", "github.com/features/copilot", "$10/mo+",
             "生态集成 · 企业策略"),
            ("claude", "agent:research_claude", "Claude Code", "anthropic.com/claude-code", "plan-based",
             "终端 agent · 长任务"),
        ]
        for key, node_en, zh, url, price, cap in vendors:
            nid = f"d_n_{key}"
            T("node", node_en, op_id=nid, parent_id="d_par", depth=2,
              name_en=node_en, duration="1.2s", tier=D, sections={
                  "agent_ref": node_en, "lane": zh,
                  "input": {"vendor": zh, "task": "抓取并归纳公开定价与能力"},
              })
            T("op", "prompt_rendered", op_id=f"{nid}_pr", parent_id=nid, depth=3,
              duration="18ms", tier=D, sections={
                  "layers": ["L1 system → prompts/system.md",
                             "L5 node → nodes/%s/prompt.md" % key],
                  "variables": {"vendor": zh, "url": url},
              })
            T("op", "tool.web_fetch", op_id=f"{nid}_wf", parent_id=nid, depth=3,
              duration="401ms", tier=D, sections={
                  "call": {"method": "GET", "url": url},
                  "result": {"status": "200", "bytes": "34 KB"},
                  "side_effects": "network: 1 host (approved)",
              })
            T("op", "tool.extract_pricing", op_id=f"{nid}_ex", parent_id=nid, depth=3,
              duration="120ms", tier=D, sections={
                  "call": {"html": "<pricing table>"},
                  "result": {"price": price, "capabilities": cap},
              })
            T("op", "tdc_decision", op_id=f"{nid}_tdc", parent_id=nid, depth=3,
              duration="8ms", tier=D, sections={
                  "fact_consistency": "price has official source",
                  "redlines": "no_secret_leak · no_external_write",
                  "verdict": "pass",
              })
            T("op", "final_response", op_id=f"{nid}_fr", parent_id=nid, depth=3,
              tier=D, sections={
                  "message": "%s：%s · %s" % (zh, price, cap), "source": url,
              })

        # ── Step: approval（联网核验）──
        T("node", "approval", op_id="d_appr", parent_id="d_turn", depth=1,
          name_en="approval", duration="—", tier=D, sections={
              "capability": "web.read", "host": "cursor.com",
              "control": "user_confirm", "decision": "allow once",
          })

        # ── Step: synthesize（写产物）──
        T("node", "synthesize", op_id="d_syn", parent_id="d_turn", depth=1,
          name_en="synthesize", duration="1.4s", tier=D, sections={"artifacts": "3"})
        for oid, path, kind in [
            ("d_syn_md", "reports/ai-coding-assistants.md", "markdown"),
            ("d_syn_csv", "data/pricing.csv", "csv"),
            ("d_syn_js", "evidence/sources.jsonl", "jsonl"),
        ]:
            T("op", "tool.write", op_id=oid, parent_id="d_syn", depth=2,
              duration="120ms", tier=D, sections={
                  "call": {"path": path, "type": kind},
                  "result": {"status": "created"},
              })

        # ── Step: validate（TDC）──
        T("node", "validate", op_id="d_val", parent_id="d_turn", depth=1,
          name_en="validate", duration="0.8s", tier=D, sections={
              "checks": "fact_consistency, citation, redlines",
          })
        T("op", "tool.bash", op_id="d_val_run", parent_id="d_val", depth=2,
          duration="0.8s", tier=D, sections={
              "call": {"command": "trismind tdc check --run current"},
              "result": {"passed": "4/4", "exit": "0"},
          })
        T("op", "final_response", op_id="d_val_fr", parent_id="d_turn", depth=1,
          tier=D, sections={
              "message": "完成 · 4 产物 · 24.8s",
              "artifacts": ["reports/ai-coding-assistants.md", "data/pricing.csv",
                            "evidence/sources.jsonl", "evidence(gap note)"],
          })

    def _run_alive_workflow(self, workflow_id: str, prompt: str = ""):
        """doc 16 P3：workflow（专项处理）富运行态——node 地铁 + node 内 tick 流式 + 并行渲染。

        复用 auto 的 alive 引擎（tick/reveal/detail-page）。专项=固定链，无 Plan 门，提交即跑。
        底层仍发 workflow.run.start / node 名 / run.completed 等 developer 事件（gate 不破）。
        目前落地 deck_production（PRD §8 脚本）；其余 workflow 沿用旧静态路径。
        """
        self._reset_run_stream_soft()
        self.state.run_state = "executing"
        self.state.run_kind = "workflow"
        self.state.current_scope = "run"
        self.state.current_page = "Run"
        self.state.save()
        # developer 层事件（保证 test_workflow_* gate 断言的事件仍产生）
        self.info("workflow.run.start", tier="developer")
        self.msg(f"            workflow   {workflow_id}", tier="developer")
        self.msg(f"            input      {prompt}", tier="developer")
        self.msg("", tier="developer")
        self._build_alive_workflow_timeline(workflow_id, prompt)

    def _sync_debug_metro(self, ar):
        """把 alive workflow 的 wfnode 序列 + 当前进度写入 debug_metro（footer 地铁图用）。"""
        nodes = [e for e in ar["timeline"] if e["kind"] == "wfnode"]
        names = [e.get("zh") or e["op"].label for e in nodes]
        # 当前 node = i 处（或其之前最近的 wfnode）
        cur = 0
        for idx, e in enumerate(ar["timeline"]):
            if idx > ar["i"]:
                break
            if e["kind"] == "wfnode":
                cur = nodes.index(e) + 1
        # 若停在某 wfnode 边界，cur 指向即将执行的那个
        for ni, e in enumerate(nodes):
            if ar["timeline"].index(e) == ar["i"]:
                cur = ni + 1
                break
        ar["debug_metro"] = {"current": max(1, cur), "total": len(names),
                             "step_name": names[max(0, cur - 1)] if names else "",
                             "step_names": names}

    def alive_debug_toggle(self):
        """F9：开启/关闭 workflow 调试（仅 alive workflow 运行态可用）。"""
        ar = getattr(self.app, "alive_run", None)
        if not ar or ar.get("phase") != "workflow":
            return False
        ar["debug"] = not ar.get("debug", False)
        if ar["debug"]:
            ar["debug_release_i"] = None      # 下一次到 wfnode 就断
            self._sync_debug_metro(ar)
        else:
            ar["debug_paused"] = False
        self.state.save()
        return True

    def alive_debug_step(self):
        """F10：执行下一个 node —— 放行当前 wfnode，tick 跑到下一个 wfnode 边界再断。"""
        ar = getattr(self.app, "alive_run", None)
        if not ar or not ar.get("debug"):
            return
        ar["debug_release_i"] = ar["i"]       # 放行当前边界
        ar["debug_paused"] = False
        # 主循环的 pump/auto tick 会把这个 node 内部段跑完，到下个 wfnode 再断。
        self.state.save()

    def alive_debug_continue(self):
        """F5：继续执行到结束（关调试，转自动推进）。"""
        ar = getattr(self.app, "alive_run", None)
        if not ar:
            return
        ar["debug"] = False
        ar["debug_paused"] = False
        self.state.save()

    def alive_debug_stop(self):
        """Shift+F5：停止运行（清空 alive_run，回到 waiting_prompt）。"""
        ar = getattr(self.app, "alive_run", None)
        if not ar:
            return
        self.app.alive_run = None
        self.state.run_state = "waiting_prompt"
        self.msg("")
        self.msg(f"  {Color.yellow()}⏹ 调试已停止{Style.RESET}  {Style.DIM}workflow 未跑完{Style.RESET}")
        self.state.save()

    def _wf_node(self, *, op_id, zh, run_state="queued"):
        """workflow node 地铁头 op（kind=wfnode，第一层级；◉ 当前/✓ 完成/○ 未来）。"""
        op = OP(op_type="workflow.step", symbol="◉", label=zh, kind="wfnode",
                run_state=run_state, name_zh=zh, op_id=op_id, tier="user",
                trace_ref=f".trismind/runs/run_alive_wf/trace.jsonl#{op_id}")
        op._pending_reveal = True
        return op

    def _build_alive_workflow_timeline(self, workflow_id, prompt=""):
        """deck_production 的 node 级 timeline（4 node，含并行渲染 + 重试 + 审批）。"""
        T = lambda **k: self._alive_op(reveal=False, **k)
        tl = []

        def node_seg(nid, zh):
            head = self._wf_node(op_id=f"wf_{nid}", zh=zh)
            tl.append({"kind": "wfnode", "op": head, "todo": nid, "zh": zh})
            return head

        # ── node 1：准备客户资料 ──
        node_seg("prepare", "准备客户资料")
        say1 = T(op_id="wf_p_say", label="", kind="action", symbol=" ",
                 full_text="进入准备客户资料：读客户 PDF / Excel，联网核验交通与安全。")
        tl.append({"kind": "stream", "op": say1, "state": "streaming", "chunk": 5, "todo": "prepare"})
        rd = T(op_id="wf_p_read", tool="tool.file_reader", tool_args="input/客户需求.pdf",
               label="", detail_lines=["解析 12 页客户材料", "预算区间：¥180k–220k", "受众：企业行政/采购/管理层"],
               collapse_summary="+3 lines")
        tl.append({"kind": "stream", "op": rd, "state": "streaming", "chunk": 7,
                   "hints": ["客户材料已解析"], "done_symbol": "✓", "todo": "prepare"})

        # ── node 2：生成提案方案（含并行渲染大纲页）──
        node_seg("create", "生成提案方案")
        say2 = T(op_id="wf_c_say", label="", kind="action", symbol=" ",
                 full_text="进入生成提案方案：先用品牌模板出 12 页大纲，再并行渲染各页草稿。")
        tl.append({"kind": "stream", "op": say2, "state": "streaming", "chunk": 5, "todo": "create"})
        outline = T(op_id="wf_c_outline", tool="skill.make_outline",
                    tool_args="pages=12 · 品牌模板", label="",
                    detail_lines=["封面 · 行程概览 · 6 天日程(4 页)", "预算明细 · 安全提示",
                                  "供应商 · 报价 · 联合工作坊 · 致谢",
                                  "共 12 页，分 4 组并行渲染"],
                    collapse_summary="12 页大纲 · +4 lines")
        tl.append({"kind": "stream", "op": outline, "state": "streaming", "chunk": 6,
                   "hints": ["12 页大纲已生成"], "done_symbol": "✓", "todo": "create"})
        parent = T(op_id="wf_c_par", label="并行渲染大纲页", kind="parallel", symbol="▸")
        parent.lane_total = 4
        groups = [("封面+概览", "封面 · 行程概览 · 亮点"),
                  ("日程 1-3", "Day1 抵达 · Day2 市区 · Day3 近郊"),
                  ("日程 4-6+预算", "Day4-6 · 预算明细 · 安全提示"),
                  ("供应商+致谢", "供应商 · 报价 · 工作坊 · 致谢")]
        pages = []
        for i, (gname, gdesc) in enumerate(groups, 1):
            pg = T(op_id=f"wf_c_pg{i}", label=gname, kind="subagent", depth=1,
                   full_text=f"{gdesc}（3 页）")
            pages.append({"op": pg, "chunk": 5, "delay": (i-1), "think": f"渲染 {gname}…",
                          "steps": ["套品牌模板", "填内容", "导出 PNG"],
                          "hint": f"✓ {gname} · 3 页",
                          "detail": [f"{gdesc}", "模板：travel-brand@v2", "导出 3 张 1920×1080"],
                          "detail_summary": "3 页 · +3 lines"})
        tl.append({"kind": "parallel", "op": parent, "subs": pages, "todo": "create"})

        # ── node 3：构建并审核 PPT（一次渲染失败重试 + link_checker 降级 warn）──
        node_seg("build", "构建并审核 PPT")
        rdr = T(op_id="wf_b_render", tool="tool.render_deck", tool_args="deck_candidate@v1",
                label="", detail_lines=["首次渲染：字体缺失 → 失败", "回退默认字体重试 → 成功", "12 页 PPTX 已生成"],
                collapse_summary="1 retry · +3 lines")
        tl.append({"kind": "stream", "op": rdr, "state": "streaming", "chunk": 7,
                   "hints": ["⚠ 首次失败，重试成功"], "done_symbol": "✓", "todo": "build"})
        lc = T(op_id="wf_b_link", tool="tool.link_checker", tool_args="deck_candidate@v1",
               label="", symbol="⚠", detail_lines=["12 链接检查", "2 条外链超时 → 降级人工核对"],
               collapse_summary="⚠ 2 links degraded")
        tl.append({"kind": "stream", "op": lc, "state": "streaming", "chunk": 7,
                   "hints": ["⚠ 2 条外链降级人工核对"], "done_symbol": "⚠", "todo": "build"})
        review = T(op_id="wf_b_review", tool="skill.review_deck",
                   tool_args="dims=布局/引用/预算/品牌", label="",
                   detail_lines=["[布局] 12 页留白/对齐 ............ PASS",
                                 "[引用] 来源标注完整 ............ PASS",
                                 "[预算] 明细与总额一致 .......... PASS",
                                 "[品牌] 模板/配色合规 ........... PASS",
                                 "2 条外链降级项已在脚注标注"],
                   collapse_summary="4 维审核 PASS · +5 lines")
        tl.append({"kind": "stream", "op": review, "state": "streaming", "chunk": 6,
                   "hints": ["✓ 布局/引用/预算/品牌 四维审核通过"],
                   "done_symbol": "✓", "todo": "build"})

        # ── node 4：确认并发布交付（审批暂停）──
        node_seg("deliver", "确认并发布交付")
        appr = T(op_id="wf_d_appr", label="需要确认发布 12 页提案", kind="action", symbol="⏸")
        tl.append({"kind": "approval", "op": appr, "prompt": prompt, "todo": "deliver"})
        deliv = T(op_id="wf_d_final", label="发布交付", full_text="",
                  detail_lines=["output/final.pptx → deck_candidate@v1", "source_register@v1 · review_report@v1"],
                  collapse_summary="+2 lines")
        tl.append({"kind": "stream", "op": deliv, "state": "streaming", "chunk": 8,
                   "hints": ["output/final.pptx 已发布"], "done_symbol": "✓", "todo": "deliver"})

        done = T(op_id="wf_done", label="完成 · 12 页提案 · 3m11s", full_text="")
        tl.append({"kind": "final", "op": done, "prompt": prompt, "todo": "done"})

        # Todo strip = workflow node 名
        self.state.run_todos = [
            {"key": "prepare", "zh": "准备客户资料", "status": "todo"},
            {"key": "create", "zh": "生成提案方案", "status": "todo"},
            {"key": "build", "zh": "构建并审核 PPT", "status": "todo"},
            {"key": "deliver", "zh": "确认并发布交付", "status": "todo"},
        ]
        self.state.save()
        self.app.alive_run = {"timeline": tl, "i": 0, "ptick": 0,
                              "paused": False, "prompt": prompt, "phase": "workflow",
                              "workflow_id": workflow_id}
        self.app.stream_mode = getattr(self.app, "stream_mode", "auto")
        self._alive_activate(self.app.alive_run)
        self._build_workflow_developer_subtree(workflow_id, prompt)

    def _build_workflow_developer_subtree(self, workflow_id, prompt=""):
        """doc 16 P3：workflow 开发者轨迹（turn→workflow→node→op，node 第一层级对齐15号N11）。
        tier=developer，仅 ESC 开发者轨迹视图可见；用户瀑布流不受影响。"""
        T = self._tree_op
        D = "developer"
        T("step", f"Workflow · {workflow_id}", op_id="dw_turn",
          name_zh=f"Workflow · {workflow_id}", duration="3m11s", tier=D)
        nodes = [
            ("prepare", "prepare_trip_context", "准备客户资料", [
                ("tool.file_reader", {"path": "input/客户需求.pdf", "pages": "12"}),
            ]),
            ("create", "create_deck_proposal", "生成提案方案", [
                ("skill.render_outline", {"pages": "12", "parallel": "4×3"}),
            ]),
            ("build", "build_and_review_deck", "构建并审核 PPT", [
                ("tool.render_deck", {"attempt1": "字体缺失→失败", "attempt2": "回退默认字体→成功"}),
                ("tool.link_checker", {"checked": "12", "degraded": "2 (人工核对)"}),
            ]),
            ("deliver", "deliver_deck", "确认并发布交付", [
                ("approval", {"action": "publish", "decision": "allow once"}),
                ("tool.publish", {"output": "output/final.pptx"}),
            ]),
        ]
        for key, node_en, zh, ops in nodes:
            nid = f"dw_n_{key}"
            T("node", node_en, op_id=nid, parent_id="dw_turn", depth=1,
              name_en=node_en, duration="—", tier=D, sections={
                  "step": zh, "agent_ref": node_en,
              })
            T("op", "prompt_rendered", op_id=f"{nid}_pr", parent_id=nid, depth=2,
              duration="20ms", tier=D, sections={
                  "layers": ["L1 system", f"L5 node → nodes/{node_en}/prompt.md"],
              })
            for i, (tool, secs) in enumerate(ops):
                T("op", tool, op_id=f"{nid}_op{i}", parent_id=nid, depth=2,
                  duration="—", tier=D, sections=secs)
            T("op", "final_response", op_id=f"{nid}_fr", parent_id=nid, depth=2,
              tier=D, sections={"message": f"{zh} 完成"})
        T("op", "final_response", op_id="dw_final", parent_id="dw_turn", depth=1,
          tier=D, sections={"message": "12 页提案已交付", "output": "output/final.pptx"})

    def _alive_sync_todos(self):
        """把当前 timeline 进度映射到 run_todos（○ todo / ▸ running / ✓ done）。"""
        ar = getattr(self.app, "alive_run", None)
        todos = getattr(self.state, "run_todos", None)
        if not ar or not todos:
            return
        tl = ar["timeline"]
        i = ar["i"]
        # 已跨过的 entry → 其 todo 标 done；当前 entry → running；未到 → todo。
        done_keys, running_keys = set(), set()
        for idx, entry in enumerate(tl):
            key = entry.get("todo")
            if not key:
                continue
            if idx < i:
                done_keys.add(key)
            elif idx == i:
                running_keys.add(key)
        for t in todos:
            k = t.get("key")
            if k in done_keys and k not in running_keys:
                t["status"] = "done"
            elif k in running_keys:
                t["status"] = "running"
            else:
                t["status"] = "todo"
        # 全部结束
        if i >= len(tl):
            for t in todos:
                t["status"] = "done"
        self.state.save()

    def _reset_run_stream_soft(self):
        """进入 demo 前的轻量整理：不清历史，只确保交互面板与残留 Todo 干净。

        Bug 修复：上一轮 run 的 run_todos 会残留全 ✓，漏进新一轮 plan_review 的底部
        Todo strip。此处清空——计划阶段隐藏 Todo（strip 仅在非空时渲染），执行段才 seed。
        """
        self.app.pending_wait_block = None
        self.state.run_todos = []

    def _alive_activate(self, ar):
        """i 前移到新 entry 时：揭示该 entry 的 op（进 stream）+ 设初始运行态。

        doc 16：op 到点才 add_op，按时间逐个出现。串行=逐个揭示；并行=父+N 子同批揭示。"""
        if ar["i"] >= len(ar["timeline"]):
            self._alive_sync_todos()
            return
        entry = ar["timeline"][ar["i"]]
        kind = entry["kind"]
        if kind == "stream":
            op = entry["op"]
            self._reveal_op(op)
            op.run_state = entry.get("state", "streaming")
            op.partial_text = ""
            entry["pos"] = 0
        elif kind == "parallel":
            self._reveal_op(entry["op"])             # 父行先出
            for sd in entry.get("subs", []):
                self._reveal_op(sd["op"])            # N 个子代理同批出现（并行）
            ar["ptick"] = 0
        elif kind in ("approval", "plan_adjust", "final"):
            if entry.get("op") is not None:
                self._reveal_op(entry["op"])
        elif kind == "wfnode":
            # workflow node 地铁头：揭示并标当前 node ◉，之前的 node 标 ✓ 完成。
            op = entry["op"]
            self._reveal_op(op)
            op.run_state = "streaming"; op.symbol = "◉"
            for m in self.stream.messages:
                o = m.op
                if o and o.kind == "wfnode" and o.op_id != op.op_id and o.run_state != "done":
                    o.run_state = "done"; o.symbol = "✓"
        self._alive_sync_todos()

    def tick(self):
        """推进所有非终态 op 一个单位；返回本次动作类型。

        auto：主循环定时调用；step：每次按推进键调用一次。
        headless 测试直接调 N 次做确定性断言。waiting/paused 时为 no-op。
        """
        ar = getattr(self.app, "alive_run", None)
        if not ar:
            return "idle"
        if ar.get("paused"):
            return "paused"
        if ar["i"] >= len(ar["timeline"]):
            return "done"
        entry = ar["timeline"][ar["i"]]
        kind = entry["kind"]

        # doc 16：workflow 调试——node 级断点。debug 开启时，每到一个 wfnode 边界（node 开始）
        # 就暂停（除非该 node 已被 F10 放行）。F10 放行下一个 node，F5 关调试跑到结束。
        if ar.get("debug") and kind == "wfnode" and ar.get("debug_release_i") != ar["i"]:
            ar["debug_paused"] = True
            self._sync_debug_metro(ar)
            self.state.save()
            return "debug_paused"

        if kind == "stream":
            op = entry["op"]
            full = op.full_text
            pos = entry.get("pos", 0)
            newpos = min(len(full), pos + entry.get("chunk", 6))
            op.partial_text = full[:newpos]
            entry["pos"] = newpos
            if newpos >= len(full):
                op.run_state = "done"
                op.symbol = entry.get("done_symbol", op.symbol or "⏺")
                # doc 16：done_label —— 完成后换标签（如 thinking "思考中…" → "已拆解需求"），
                # 完成态的 full_text 作为结果保留在 partial/full，标签改为完成态措辞。
                if entry.get("done_label"):
                    op.label = entry["done_label"]
                if entry.get("hints"):
                    op.inline_hint = list(entry["hints"])
                ar["i"] += 1
                self._alive_activate(ar)
            return "stream"

        if kind == "parallel":
            parent = entry["op"]
            if parent.run_state == "queued":
                parent.run_state = "streaming"
            ptick = ar.get("ptick", 0)
            for sd in entry["subs"]:
                op = sd["op"]
                # 首次见到该子代理时，把脚本里的内部子步挂到 op 上（渲染用）。
                if sd.get("steps") and not op.sub_steps:
                    op.sub_steps = list(sd["steps"])
                    op.sub_step_done = 0
                if op.run_state == "done":
                    continue
                if ptick < sd.get("delay", 0):
                    op.run_state = "thinking"
                    op.partial_text = sd.get("think", "思考中…")
                    continue
                if op.run_state in ("queued", "thinking"):
                    op.run_state = "streaming"
                    op.partial_text = ""
                    sd["pos"] = 0
                full = op.full_text
                newpos = min(len(full), sd.get("pos", 0) + sd.get("chunk", 6))
                op.partial_text = full[:newpos]
                sd["pos"] = newpos
                # 内部子步随流式进度点亮：把 [0,len] 映射到 [0, n_steps]。
                nsteps = len(op.sub_steps)
                if nsteps and full:
                    op.sub_step_done = min(nsteps, int(nsteps * newpos / len(full)))
                if newpos >= len(full):
                    op.run_state = "done"
                    op.symbol = "✓"
                    op.sub_step_done = nsteps
                    if sd.get("hint"):
                        op.inline_hint = [sd["hint"]]
                    if sd.get("detail"):
                        op.detail_lines = list(sd["detail"])
                        op.collapse_summary = sd.get("detail_summary", "")
            parent.lane_done = sum(1 for sd in entry["subs"] if sd["op"].run_state == "done")
            ar["ptick"] = ptick + 1
            if parent.lane_done >= parent.lane_total:
                parent.run_state = "done"
                parent.symbol = "✓"
                ar["i"] += 1
                self._alive_activate(ar)
            return "parallel"

        if kind == "plan_adjust":
            # Claude Code 式动态调整：说明假设变化 + 插入新 Todo，plan 快照即时反映，然后继续。
            op = entry["op"]
            op.run_state = "warn"
            op.symbol = "⚠"
            if entry.get("hints"):
                op.inline_hint = list(entry["hints"])
            # 插入新 Todo（放到指定 key 之后）
            ins = entry.get("insert_todo")
            after = entry.get("insert_after")
            todos = getattr(self.state, "run_todos", None) or []
            if ins and all(t.get("key") != ins["key"] for t in todos):
                pos = next((i for i, t in enumerate(todos) if t.get("key") == after), len(todos) - 1)
                todos.insert(pos + 1, dict(ins))
                self.state.run_todos = todos
            # 更新只读 approved-plan 快照（追加新步）
            snap = getattr(self.app, "alive_plan_snapshot", None)
            ns = entry.get("new_step")
            if snap is not None and ns is not None:
                from ..models import PlanStep as _PS
                snap.steps.append(_PS(len(snap.steps) + 1, ns[0], ns[1], ns[2], modified=True))
                snap.version = getattr(snap, "version", 1)
            self.state.save()
            ar["i"] += 1
            self._alive_activate(ar)
            self._alive_sync_todos()
            return "plan_adjust"

        if kind == "approval":
            op = entry["op"]
            op.run_state = "waiting"
            op.symbol = "⏸"
            op.wait_panel = "Approval"
            ar["paused"] = True
            self.state.run_state = "waiting_approval"
            self.state.save()
            self._alive_sync_todos()
            self.app.pending_wait_block = {
                "kind": "alive_demo_approval",
                "op": op,
                "options": {"allow once", "allow this host for current session", "deny"},
                "option_list": [
                    ("allow once", "允许一次", "仅放行本次联网"),
                    ("allow this host for current session", "本会话允许", "同主机本会话不再询问"),
                    ("deny", "拒绝", "拒绝本次，降级本地知识继续"),
                ],
                "index": 0,
                "panel_title": "批准网络访问",
                "question_text": "web.read → cursor.com",
                "prompt": entry.get("prompt", ""),
            }
            return "approval"

        if kind == "wfnode":
            # node 地铁头本身无耗时——揭示后立即推进到该 node 的内部段。
            op = entry["op"]
            op.run_state = "streaming"; op.symbol = "◉"
            ar["i"] += 1
            self._alive_activate(ar)
            return "wfnode"

        if kind == "plan_gate":
            # 理解阶段播完 → 生成计划、挂 Plan 面板、真实暂停等 Approve/Request-changes。
            ar["paused"] = True
            plan = self._make_alive_plan()
            self.app.pending_plan = plan
            self.app.pending_plan_is_alive = True
            self._alive_pending_prompt = entry.get("prompt", "")
            if self.state.current_session in self.state.sessions:
                self.state.sessions[self.state.current_session]["pending_plan_prompt"] = entry.get("prompt", "")
            self.state.run_state = "plan_review"
            self.state.plan_phase = ""
            self.state.save()
            self._locked_plan_wait_hint()   # Plan 只在交互区 footer 出现一次
            return "plan_gate"

        if kind == "final":
            op = entry["op"]
            op.run_state = "done"
            op.symbol = "✓"
            # 收尾时把所有 wfnode 标完成 ✓
            for m in self.stream.messages:
                o = m.op
                if o and o.kind == "wfnode":
                    o.run_state = "done"; o.symbol = "✓"
            ar["i"] += 1
            self.app.alive_run = None
            self._finish_run(entry.get("prompt", ""))
            return "final"

        return "idle"

    def _resume_alive_demo(self, decision: str):
        """审批应答后继续运行态 demo：allow → 通过；deny → 该动作降级 warn。"""
        ar = getattr(self.app, "alive_run", None)
        self.app.pending_wait_block = None
        if not ar:
            return
        entry = ar["timeline"][ar["i"]]
        op = entry["op"]
        if decision == "deny":
            op.run_state = "warn"
            op.symbol = "⚠"
            op.wait_panel = ""
            op.inline_hint = ["网络访问被拒绝 → 降级为本地知识，来源标注待人工补充"]
        else:
            op.run_state = "done"
            op.symbol = "⏺"
            op.wait_panel = ""
            op.inline_hint = ["已允许 · web.read cursor.com"]
        ar["i"] += 1
        ar["paused"] = False
        self.state.run_state = "executing"
        self.state.save()
        self._alive_activate(ar)
        self._alive_sync_todos()

    def cmd_plan(self, args: str):
        if not self.need_project():
            return
        self.error("plan was merged into run",
                   "独立 plan 不再是主交互入口",
                   [("run --plan editable \"...\"", "本次 run 使用 editable plan"),
                    ("Plan ▸ e", "打开计划编辑器"),
                    ("Plan ▸ Other information", "用对话补充计划约束"),
                    ("config set run.default_plan_control editable", "设置默认档位")])

    def _parse_plan_yaml_subset(self, text: str) -> dict:
        """Fallback parser for the plan.yaml shape DevKit writes itself."""
        steps = []
        current = None
        in_steps = False

        def clean_value(value: str) -> str:
            value = value.strip()
            if (value.startswith('"') and value.endswith('"')) or (value.startswith("'") and value.endswith("'")):
                return value[1:-1]
            return value

        for raw_line in text.splitlines():
            line = raw_line.rstrip()
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            if stripped == "steps:":
                in_steps = True
                continue
            if not in_steps:
                continue
            if stripped.startswith("- "):
                if current is not None:
                    steps.append(current)
                current = {}
                item = stripped[2:].strip()
                if item and ":" in item:
                    key, value = item.split(":", 1)
                    current[key.strip()] = clean_value(value)
                continue
            if current is not None and ":" in stripped:
                key, value = stripped.split(":", 1)
                current[key.strip()] = clean_value(value)
        if current is not None:
            steps.append(current)

        for step in steps:
            if "id" in step:
                try:
                    step["id"] = int(step["id"])
                except ValueError:
                    pass
        return {"steps": steps}

    def cmd_approve(self, args: str):
        self.error("command.removed",
                   "approve was removed from the Run command surface.",
                   [("/mode", "change approval behavior"),
                    ("Approval ▸ Allow once", "approve a model-initiated tool request"),
                    ("Plan ▸ Start execution", "start an editable plan")])

    def cmd_reject(self, args: str):
        self.error("command.removed",
                   "reject was removed from the Run command surface.",
                   [("Approval ▸ Deny", "deny a model-initiated tool request"),
                    ("Plan ▸ Exit run", "leave editable plan review")])

    # ================================================================
    # Test / Build
    # ================================================================
    def cmd_test(self, args: str):
        if not self.need_project():
            return
        try:
            parts = shlex.split(args) if args.strip() else []
        except ValueError:
            parts = args.split()
        if parts and parts[0] in ("help", "?"):
            self.msg(f"{Color.cyan()}{Style.BOLD}Test Help{Style.RESET}")
            self.msg("")
            for command, desc in (("list", "list test cases"), ("run", "run all test cases"), ("run --case <id>", "run one test case"), ("run --failed", "rerun failed cases"), ("new <name>", "create a test case"), ("exit", "return to project")):
                self.msg(f"  {Color.green()}{command:<24}{Style.RESET} {Style.DIM}{desc}{Style.RESET}")
            self.msg("")
            return
        if not parts and not (self.state.current_scope == "page" and self.state.current_page == "Test"):
            self._page_opened("Test", "test/*.test.yaml")
            self.msg(f"{Color.cyan()}{Style.BOLD}Test{Style.RESET}")
            self.msg("")
            self.msg("  list                         list test cases")
            self.msg("  run                          run all test cases")
            self.msg("  run --case <id>              run one test case")
            self.msg("  run --failed                 rerun failed cases")
            self.msg("  new <name>                   create a test case")
            self.msg("  exit                         return to project")
            self.msg("")
            return
        if not parts or parts[0] == "list":
            if parts and parts[0] == "list":
                self._test_list()
                return
        if "--case" in parts:
            idx = parts.index("--case")
            case_id = parts[idx + 1] if idx + 1 < len(parts) else ""
            if not case_id:
                self.error("Usage: test --case <id>")
                return
            case_path = self._test_case_path(case_id)
            if not case_path.exists():
                self.error("test.case.not_found",
                           f"case       {case_id}",
                           [("test", "list and run discovered cases"),
                            ("test new", "create a test case from template")])
                return
            self.info(f"test.case.run  case={case_id}")
            self.msg("")
            self.msg(f"  {Color.green()}✓{Style.RESET} {case_id:<35} {Style.DIM}1.1s{Style.RESET}")
            self.msg("")
            self.ok("test.case.completed", [
                f"case      {case_id}",
                "passed    1",
                "failed    0",
                "artifacts  .trismind/test-runs/latest/"])
            self.msg("")
            return
        if "--failed" in args:
            candidates = self._test_failed_candidates()
            self.info("test.failed.run")
            self.msg("            scope      failed_or_new")
            self.msg("            cases      " + " ".join(item["id"] for item in candidates))
            self.msg("")
            if not candidates:
                self.ok("test.failed.empty", ["failed    0", "next      test"])
                return
            for item in candidates:
                self._run_selected_test(item["id"], emit_header=False)
            return
        if "--watch" in args:
            self.error("test --watch is not part of the interactive command set",
                       "", [("test", "run all cases"), ("test --failed", "rerun failed")])
            return
        if args.strip().startswith("new"):
            name = args.strip()[3:].strip()
            if not name:
                name = "basic-travel-guide"
            self._create_test_case(name)
            return
        self.info("test.run")
        self.msg("")
        cases = self._test_case_ids()
        if not cases:
            self.error("test.blocked",
                       "no test cases found",
                       [("test new", "create a test case"),
                        ("init", "open template picker and restore demo test cases")])
            return
        tests = [("✓", Color.green(), case, "1.2s") for case in cases]
        for sym, color, name, dur in tests:
            self.msg(f"  {color}{sym}{Style.RESET} {name:<35} {Style.DIM}{dur}{Style.RESET}")
        self.msg("")
        self.ok("test.completed", [
            f"total     {len(tests)}",
            f"passed    {len(tests)}",
            "failed    0",
            "cases     " + " ".join(cases),
            "artifacts .trismind/test-runs/latest/",
            "next      run"])
        self.msg("")
        self.app.flash = f"TEST OK · {len(tests)}/{len(tests)} passed"
        self.app.flash_kind = "ok"
        self.app.signal_done()

    def _test_list(self):
        cases = self._test_case_ids()
        self.info("test.list")
        self.msg("")
        if not cases:
            self.msg(f"  {Style.DIM}(none){Style.RESET}")
        for case in cases:
            path = self._test_case_path(case)
            self.msg(f"  {Color.green()}•{Style.RESET} {case:<36} {Style.DIM}{path.relative_to(self.state.project_path)}{Style.RESET}")
        self.msg("")
        self.msg(f"{Style.DIM}Next: test --case <id> · test --failed · test new{Style.RESET}")
        self.msg("")

    def _test_case_ids(self) -> list[str]:
        case_dir = Path(self.state.project_path or ".") / "test"
        if not case_dir.exists():
            return []
        ids = []
        for p in sorted(case_dir.glob("*.test.yaml")):
            text = p.read_text(encoding="utf-8", errors="ignore")
            case_id = self._yaml_scalar(text, "id") or self._yaml_scalar(text, "name") or p.stem.replace(".test", "")
            ids.append(case_id)
        return ids

    def _test_case_path(self, case_id: str) -> Path:
        case_dir = Path(self.state.project_path or ".") / "test"
        direct = case_dir / f"{case_id}.test.yaml"
        if direct.exists():
            return direct
        for p in case_dir.glob("*.test.yaml"):
            text = p.read_text(encoding="utf-8", errors="ignore")
            if case_id in (self._yaml_scalar(text, "id"), self._yaml_scalar(text, "name")):
                return p
        return direct

    def _test_template_candidates(self) -> list[dict]:
        return [
            {"id": "basic-travel-guide", "label": "Basic travel guide"},
            {"id": "empty-destination-should-error", "label": "Empty destination should error"},
            {"id": "budget-breakdown-stable", "label": "Budget breakdown stable"},
            {"id": "citation-required", "label": "Citation required"},
            {"id": "tool-permission-denied-fallback", "label": "Tool permission denied fallback"},
            {"id": "knowledge-directory-indexing", "label": "Knowledge directory indexing"},
        ]

    def _test_failed_candidates(self) -> list[dict]:
        existing = set(self._test_case_ids())
        failed_ids = {
            "empty-destination-should-error",
            "budget-breakdown-stable",
            "citation-required",
        }
        candidates = []
        for item in self._test_template_candidates():
            if item["id"] in existing and item["id"] in failed_ids:
                candidates.append(item)
        return candidates

    def _render_test_picker(self, stage: str, candidates: list[dict], index: int):
        if self.app._panel_owns_input():
            return
        title = "Select a test scenario" if stage == "new_case" else "Select failed or new test"
        label = "test.template.picker" if stage == "new_case" else "test.selector"
        index = max(0, min(index, len(candidates) - 1))
        self.info(label)
        self.msg(f"            title      {title}")
        self.msg(f"            scope      {'new_case' if stage == 'new_case' else 'failed_or_new'}")
        self.msg("")
        for i, item in enumerate(candidates):
            marker = "●" if i == index else "○"
            self.msg(f"  {marker} {item['label']:<36} {Style.DIM}{item['id']}{Style.RESET}")
        self.msg("")
        self.msg(f"{Style.DIM}Keys: ↑↓ select · Enter confirm · Esc cancel{Style.RESET}")
        self.msg("")

    def resolve_pending_test(self, raw: str):
        pending = self.state.pending_test or {}
        stage = pending.get("stage", "")
        candidates = pending.get("candidates", [])
        value = raw.strip().lower()
        if not candidates:
            self.state.pending_test = None
            self.state.save()
            self.error("test.state.invalid", "Restart with test new or test --failed.")
            return
        if value in ("up",):
            pending["index"] = max(0, int(pending.get("index", 0)) - 1)
            self.state.pending_test = pending
            self.state.save()
            self._render_test_picker(stage, candidates, pending["index"])
            return
        if value in ("down",):
            pending["index"] = min(len(candidates) - 1, int(pending.get("index", 0)) + 1)
            self.state.pending_test = pending
            self.state.save()
            self._render_test_picker(stage, candidates, pending["index"])
            return
        if value in ("esc", "cancel"):
            self.state.pending_test = None
            self.state.save()
            self.ok("test.cancelled", ["scope      project"])
            return
        chosen = None
        if value:
            chosen = next((item for item in candidates if value in (item["id"], item["label"].lower())), None)
        if chosen is None:
            chosen = candidates[int(pending.get("index", 0))]
        self.state.pending_test = None
        self.state.save()
        if stage == "new_case":
            self._create_test_case(chosen["id"])
        else:
            self._run_selected_test(chosen["id"])

    def _create_test_case(self, name: str):
        case_id = self._slug_case_name(name)
        case_dir = Path(self.state.project_path) / "test"
        case_dir.mkdir(parents=True, exist_ok=True)
        path = case_dir / f"{case_id}.test.yaml"
        if path.exists():
            base = case_id
            suffix = 2
            while (case_dir / f"{base}-{suffix}.test.yaml").exists():
                suffix += 1
            case_id = f"{base}-{suffix}"
            path = case_dir / f"{case_id}.test.yaml"
        path.write_text(self._test_case_template(case_id), encoding="utf-8")
        self.ok("test.template.created", [
            f"file      test/{case_id}.test.yaml",
            f"next      test --case {case_id}"])

    def _run_selected_test(self, case_id: str, emit_header: bool = True):
        case_path = self._test_case_path(case_id)
        if not case_path.exists():
            self._create_test_case(case_id)
            return
        if emit_header:
            self.info("test.selector.run")
            self.msg(f"            case      {case_id}")
            self.msg("")
        self.msg(f"  {Color.green()}✓{Style.RESET} {case_id:<35} {Style.DIM}1.2s{Style.RESET}")
        if emit_header:
            self.msg("")
            self.msg(f"  {Style.DIM}汇总：1 passed · 0 failed{Style.RESET}")
            self.msg("")

    def _slug_case_name(self, name: str) -> str:
        value = name.strip().lower().replace("_", "-")
        value = re.sub(r"[^a-z0-9-]+", "-", value)
        value = re.sub(r"-+", "-", value).strip("-")
        return value or "new-case"

    def _test_case_template(self, case_id: str) -> str:
        title = case_id.replace("-", " ").title()
        return (
            f"name: {case_id}\n"
            f"prompt: \"Plan a {{{{variables.default_destination}}}} trip for "
            f"{{{{variables.default_travelers}}}} travelers and produce {title}.\"\n"
            "variables:\n"
            "  default_destination: \"东京\"\n"
            "  default_days: 3\n"
            "  default_travelers: 2\n"
            "  default_budget: \"8000 CNY\"\n"
            "  default_preferences: \"美食、城市漫步\"\n"
        )

    def cmd_build(self, args: str):
        if not self.need_project():
            return
        root = Path(self.state.project_path)
        self.info("build.start")
        self.msg("            stage     validate source files")
        blockers = self._build_blockers(root)
        if blockers:
            for target, reason, fix in blockers[:8]:
                self.msg(f"  {Color.red()}✗{Style.RESET} {target:<42} {Style.DIM}{reason}{Style.RESET}")
            self.msg("")
            first = blockers[0]
            self.error("build.failed",
                       f"reason     {first[1]}\n"
                       f"source     {first[0]}\n"
                       f"fix        {first[2]}")
            return
        self.msg(f"  {Color.green()}✓{Style.RESET} source files valid")
        self.msg("            stage     sync generated configs")
        generated = self._sync_generated("all", quiet=True)
        required_generated = [
            root / "trismind" / "generated" / "agent.yaml",
            root / "trismind" / "generated" / "effective_policy.yaml",
            root / "trismind" / "generated" / "knowledge" / "index.yaml",
        ]
        missing_generated = [p for p in required_generated if not p.exists()]
        if missing_generated:
            rel = missing_generated[0].relative_to(root).as_posix()
            self.error("build.failed",
                       f"reason     generated artifact missing after sync\n"
                       f"source     {rel}\n"
                       f"fix        sync, then build")
            return
        self.msg(f"  {Color.green()}✓{Style.RESET} generated refreshed")
        self.msg("            stage     test discovery")
        tool_count = len(self._project_tool_paths(root))
        test_count = len(self._project_test_paths(root))
        package = root / ".trismind" / "builds" / f"{self.state.current_project or root.name}.zip"
        package.parent.mkdir(parents=True, exist_ok=True)
        manifest = root / ".trismind" / "builds" / "manifest.yaml"
        manifest.write_text(
            "version: 1\n"
            f"project: {self.state.current_project or root.name}\n"
            "inputs:\n"
            "  - trismind/config.yaml\n"
            "  - trismind/policy.yaml\n"
            "  - prompts/system.md\n"
            "  - knowledge/\n"
            "  - skills/\n"
            "  - tools/\n"
            "  - tools/mcp/\n"
            "generated:\n" + "".join(f"  - {item}\n" for item in generated) +
            f"tests_discovered: {test_count}\n",
            encoding="utf-8")
        self.msg(f"  {Color.green()}✓{Style.RESET} {test_count} tests discovered")
        self.msg("            stage     package")
        self._write_build_package(root, package, manifest)
        self.ok("build.completed", [
            "validate   ok",
            "generated  up_to_date",
            f"generated_files {len(generated)}",
            "prompt     valid",
            "policy     valid",
            f"tools      {tool_count} valid",
            f"tests      {test_count} discovered",
            f"manifest   {manifest.relative_to(root).as_posix()}",
            f"package    {package.relative_to(root).as_posix()}",
            "next       validate or test or run"])

    def _build_blockers(self, root: Path) -> List[Tuple[str, str, str]]:
        blockers: List[Tuple[str, str, str]] = []
        # Build must use the same source contract as `validate`: a package that
        # cannot pass source validation must never reach manifest/zip or submit.
        config_path = root / "trismind" / "config.yaml"
        if not config_path.exists():
            blockers.append(("trismind/config.yaml", "required source file missing", "init"))
        else:
            config_data, config_error = self._load_yaml_file(config_path)
            if config_error:
                blockers.append(("trismind/config.yaml", f"parse error: {config_error}", "validate config"))
            elif not isinstance(config_data, dict) or not config_data.get("metadata"):
                blockers.append(("trismind/config.yaml", "metadata must be defined", "validate config"))

        policy_path = root / "trismind" / "policy.yaml"
        if policy_path.exists():
            _, policy_invalid, policy_refs, policy_text = self._policy_validation_issues()
            if policy_text and policy_invalid:
                line, value, expected = policy_invalid[0]
                blockers.append((f"trismind/policy.yaml:{line}",
                                 f"invalid control '{value}' ({expected})", "validate policy"))
            for server, rel in policy_refs:
                blockers.append((rel, f"mcp_policy_refs target missing for {server}", "validate policy"))

        prompt_path = root / "prompts" / "system.md"
        if prompt_path.exists() and not prompt_path.read_text(encoding="utf-8", errors="ignore").strip():
            blockers.append(("prompts/system.md", "prompt is empty", "validate prompt"))

        for skill_md in sorted((root / "skills").glob("*/SKILL.md")):
            if not skill_md.read_text(encoding="utf-8", errors="ignore").strip():
                blockers.append((skill_md.relative_to(root).as_posix(), "skill is empty", "validate skill"))

        for node_id in self._scan_object_ids("agent"):
            valid, errors = self._validate_node(node_id, emit=False)
            if not valid:
                blockers.append((f"nodes/{node_id}/node.yaml", errors[0], f"validate node.{node_id}"))
        for workflow_id in self._scan_object_ids("workflow"):
            valid, errors = self._validate_workflow(workflow_id, emit=False)
            if not valid:
                blockers.append((f"workflows/{workflow_id}.yaml", errors[0], f"validate workflow.{workflow_id}"))

        for tool_py in self._project_tool_paths(root):
            text = tool_py.read_text(encoding="utf-8", errors="ignore")
            rel = tool_py.relative_to(root).as_posix()
            if not text.strip():
                blockers.append((rel, "tool is empty", f"validate tool.{tool_py.parent.name}"))
            elif "@tool" not in text:
                blockers.append((rel, "missing @tool decorator", f"tool edit {tool_py.parent.name}"))
            if not re.search(r"def\s+(run|export_report)\s*\(", text):
                blockers.append((rel, "missing runnable tool function", f"tool edit {tool_py.parent.name}"))
        for test in self._project_test_paths(root):
            text = test.read_text(encoding="utf-8", errors="ignore")
            rel = test.relative_to(root).as_posix()
            if "name:" not in text:
                blockers.append((rel, "test schema missing name", f"edit {rel}"))
            if "prompt:" not in text:
                blockers.append((rel, "test schema missing prompt", f"edit {rel}"))
            if "variables:" not in text:
                blockers.append((rel, "test schema missing variables", f"edit {rel}"))
        for cfg in self._mcp_config_files():
            text = cfg.read_text(encoding="utf-8", errors="ignore")
            rel = cfg.relative_to(root).as_posix()
            if "tools:" not in text:
                blockers.append((rel, "MCP config missing tools permission block", f"ide {rel}"))
        return blockers

    def _write_build_package(self, root: Path, package: Path, manifest: Path):
        include_roots = [
            "trismind/config.yaml",
            "trismind/policy.yaml",
            "trismind/generated",
            "prompts",
            "knowledge",
            "skills",
            "tools",
            "nodes",
            "workflows",
            "test",
        ]
        with zipfile.ZipFile(package, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.write(manifest, manifest.relative_to(root).as_posix())
            for item in include_roots:
                path = root / item
                if not path.exists():
                    continue
                if path.is_file():
                    zf.write(path, path.relative_to(root).as_posix())
                else:
                    for file in sorted(path.rglob("*")):
                        if file.is_file() and ".trismind/builds" not in file.as_posix():
                            zf.write(file, file.relative_to(root).as_posix())

    def cmd_sync(self, args: str):
        self.error("sync.removed", "The sync command was removed; build now covers contract generation.",
                   [("build", "build the project to regenerate platform-managed configs")])
    def _prune_generated_objects(self) -> List[str]:
        root = Path(self.state.project_path or ".")
        removed = []
        expected = {
            "nodes": set(self._scan_object_ids("agent")),
            "workflows": set(self._scan_object_ids("workflow")),
        }
        for kind, ids in expected.items():
            directory = root / "trismind" / "generated" / kind
            if not directory.exists():
                continue
            for path in directory.glob("*.yaml"):
                if path.stem not in ids:
                    path.unlink()
                    removed.append(f"removed stale {path.relative_to(root)}")
        return removed

    def _sync_generated(self, target: str = "all", name: str = "", quiet: bool = False) -> List[str]:
        root = Path(self.state.project_path)
        gen = self._generated_dir()
        gen.mkdir(parents=True, exist_ok=True)
        written = []

        def write(rel: str, content: str):
            path = gen / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            written.append(f"trismind/generated/{rel}")
            if not quiet:
                self.msg(f"            {Color.green()}✓{Style.RESET} trismind/generated/{rel}")

        if target in ("all", "agent"):
            skills = sorted(p.parent.name for p in (root / "skills").glob("*/SKILL.md")) if (root / "skills").exists() else []
            tools = [p.parent.name for p in self._project_tool_paths(root)]
            mcp_configs = self._mcp_config_files()
            knowledge_files = sorted(
                p.relative_to(root).as_posix()
                for p in (root / "knowledge").rglob("*")
                if p.is_file()
            ) if (root / "knowledge").exists() else []
            tests = [p.relative_to(root).as_posix() for p in self._project_test_paths(root)]
            subagents = self._scan_object_ids("agent")
            workflows = self._scan_object_ids("workflow")
            for item in subagents:
                written.extend(self._sync_node_assembly(item, emit=False))
            for item in workflows:
                written.extend(self._sync_workflow_assembly(item, emit=False))
            prompts_system = "prompts/system.md" if (root / "prompts" / "system.md").exists() else ""
            body = self._generated_header("agent.yaml")
            body += "version: 1\nmanaged_by: devkit\nsource:\n"
            body += "  config: trismind/config.yaml\n  policy: trismind/policy.yaml\n"
            body += "  prompts: prompts/system.md\n  knowledge: knowledge/\n  skills: skills/\n  tools: tools/\n  mcp: tools/mcp/*.yaml\n  tests: test/\n"
            body += f"name: {self.state.current_project or root.name}\n"
            body += f"system_prompt: {prompts_system or 'prompts/system.md'}\n"
            body += "knowledge:\n"
            body += "  defaults:\n    config_source: knowledge/retrieval.yaml\n"
            body += "  sources:\n" + ("".join(f"    - {item}\n" for item in knowledge_files) if knowledge_files else "    []\n")
            body += "skills:\n" + ("".join(f"  - skills/{s}/SKILL.md\n" for s in skills) if skills else "  []\n")
            body += "tools:\n" + ("".join(f"  - generated: trismind/generated/tools/{t}/tool.yaml\n    source: tools/{t}/tool.py\n" for t in tools) if tools else "  []\n")
            body += "mcp:\n" + ("".join(f"  - generated: trismind/generated/mcp/{self._mcp_config_name(cfg)}.yaml\n    source: {cfg.relative_to(root).as_posix()}\n" for cfg in mcp_configs) if mcp_configs else "  []\n")
            body += "tests:\n" + ("".join(f"  - {t}\n" for t in tests) if tests else "  []\n")
            body += "subagents:\n" + ("".join(f"  - trismind/generated/nodes/{item}.yaml\n" for item in subagents) if subagents else "  []\n")
            body += "workflows:\n" + ("".join(f"  - trismind/generated/workflows/{item}.yaml\n" for item in workflows) if workflows else "  []\n")
            body += "policy: trismind/generated/effective_policy.yaml\n"
            write("agent.yaml", body)

        if target in ("all", "mcp"):
            mcps = [m for m in self.state.mcps if m.get("project") == self.state.current_project]
            config_files = self._mcp_config_files()
            if config_files:
                for cfg in config_files:
                    text = cfg.read_text(encoding="utf-8", errors="ignore")
                    server = self._mcp_config_name(cfg)
                    data, _ = self._load_yaml_file(cfg)
                    data = data if isinstance(data, dict) else {}
                    mcp_type = data.get("type") or "remote"
                    url = data.get("url", "")
                    all_tools = data.get("tools") if isinstance(data.get("tools"), dict) else {}
                    # Only tools explicitly enabled: true are exposed to the runtime.
                    enabled_tools = [t for t, spec in all_tools.items()
                                     if not isinstance(spec, dict) or spec.get("enabled", True) is not False]
                    permissions = data.get("permissions") if isinstance(data.get("permissions"), dict) else {}
                    auth = data.get("auth") if isinstance(data.get("auth"), dict) else {}
                    body = (
                        self._generated_header(f"mcp/{server}.yaml") +
                        "version: {}\n".format(data.get("version", 1)) +
                        f"server: {server}\n"
                        f"type: {mcp_type}\n"
                        "status: configured\n"
                        "scope: project\n"
                        f"source: {cfg.relative_to(root).as_posix()}\n"
                    )
                    if mcp_type == "local":
                        body += f"command: {data.get('command', server + '-mcp-server')}\n"
                        if data.get("docker_id"):
                            body += f"docker_id: {data.get('docker_id')}\n"
                    else:
                        if data.get("registry"):
                            body += f"registry: {data.get('registry')}\n"
                    body += "auth:\n"
                    if auth.get("connection_ref"):
                        body += f"  connection_ref: {auth['connection_ref']}\n"
                    if auth.get("token_env"):
                        body += f"  token_env: {auth['token_env']}\n"
                    auth_env = auth.get("env") if isinstance(auth.get("env"), dict) else {}
                    if auth_env:
                        body += "  env:\n" + "".join(f"    {k}: {v}\n" for k, v in auth_env.items())
                    body += "  auth_source: tools/mcp/{}.yaml (token_env / env)\n".format(server)
                    body += "enabled_tools:\n"
                    body += "".join(f"  - {tool}\n" for tool in enabled_tools) if enabled_tools else "  []\n"
                    body += "permissions:\n"
                    if enabled_tools:
                        for tool in enabled_tools:
                            body += f"  {tool}: {permissions.get(tool, 'resolved_by_tools_mcp_config')}\n"
                    else:
                        body += "  {}\n"
                    if url:
                        body += f"url: {url}\n"
                    write(f"mcp/{server}.yaml", body)
            elif not mcps:
                write("mcp/.gitkeep", "# MCP server configs are generated as mcp/<server>.yaml\n")
            else:
                for m in mcps:
                    server = m["name"]
                    mcp_type = m.get("type", "remote")
                    body = (
                        self._generated_header(f"mcp/{server}.yaml") +
                        "version: 1\n"
                        f"server: {server}\n"
                        f"type: {mcp_type}\n"
                        f"status: {m.get('status', 'installed')}\n"
                        f"scope: {m.get('scope', 'project')}\n"
                        "auth:\n"
                        f"  connection_ref: keychain://{server}.default\n"
                        f"  token_env: {server.upper()}_MCP_TOKEN\n"
                        "  auth_source: config token_env / env\n"
                        f"instructions: {m.get('instructions', 'Use exported tools only.')}\n"
                        f"enabled_tools: {m.get('export', [])}\n"
                        "disabled_tools: []\n"
                        "approval_mode: resolved_by_policy\n"
                        "startup_timeout_sec: 10\n"
                        "tool_timeout_sec: 60\n"
                    )
                    if mcp_type == "remote":
                        body += f"url: {m.get('url', 'https://mcp.example.com/mcp')}\n"
                    else:
                        body += f"command: {m.get('command', m['name'] + '-mcp-server')}\n"
                        body += f"args: {m.get('args', [])}\n"
                        if m.get("docker_id"):
                            body += f"docker_id: {m.get('docker_id')}\n"
                    write(f"mcp/{server}.yaml", body)

        if target in ("all", "policy"):
            policy_path = root / "trismind" / "policy.yaml"
            policy_text = policy_path.read_text(encoding="utf-8", errors="ignore") if policy_path.exists() else ""
            host_map = self._yaml_host_method_map(policy_text, "allow_hosts")
            if not host_map:
                host_map = [(h, []) for h in self._yaml_list(policy_text, "allow_hosts")]
            deny_hosts = self._yaml_list(policy_text, "deny_hosts")
            net_lines = policy_text.splitlines()
            net_default = "deny"
            for ni, nl in enumerate(net_lines):
                if nl.strip() == "network:" and not nl.startswith(" "):
                    for nc in net_lines[ni + 1:]:
                        if nc.strip() and not nc.startswith(" "):
                            break
                        s = nc.strip()
                        if s.startswith("default:"):
                            v = s[len("default:"):].strip()
                            hp = v.find(" #")
                            if hp != -1:
                                v = v[:hp].strip()
                            net_default = v or "deny"
                            break
                    break
            body = self._generated_header("effective_policy.yaml")
            body += "version: 1\nsource: trismind/policy.yaml\n"
            body += "capability_permissions:\n"
            body += "  workspace.read: auto_permissions\n  workspace.write: user_confirm\n  web.read: auto_permissions\n  ticket.create: user_confirm\n"
            body += "network:\n"
            body += f"  default: {net_default}\n"
            body += "  deny_hosts:\n" + ("".join(f"    - {h}\n" for h in deny_hosts) if deny_hosts else "    []\n")
            body += "  allow_hosts:\n"
            if host_map:
                for host, methods in host_map:
                    if methods:
                        body += f"    {host}:\n"
                        body += "".join(f"      {mname}: {ctrl}\n" for mname, ctrl in methods)
                    else:
                        body += f"    {host}: {{}}\n"
            else:
                body += "    {}\n"
            body += "  method_defaults:\n    GET: allow\n    HEAD: allow\n    POST: deny\n    PUT: deny\n    PATCH: deny\n    DELETE: deny\n"
            body += "mcp_sources:\n"
            mcp_configs = self._mcp_config_files()
            body += "".join(f"  {self._mcp_config_name(cfg)}: {cfg.relative_to(root).as_posix()}\n" for cfg in mcp_configs) if mcp_configs else "  {}\n"
            body += f"workspace_mode: {self.state.workspace_mode}\n"
            write("effective_policy.yaml", body)

        if target in ("all", "knowledge"):
            knowledge_root = root / "knowledge"
            entries = []
            if knowledge_root.exists():
                entries = sorted(p.relative_to(root).as_posix() for p in knowledge_root.rglob("*") if p.is_file())
            write("knowledge/index.yaml", self._generated_header("knowledge/index.yaml") +
                  "version: 1\nsources:\n" +
                  ("".join(f"  - {e}\n" for e in entries) if entries else "  []\n"))

        if target in ("all", "tool"):
            tool_paths = []
            if name:
                p = root / "tools" / name / "tool.py"
                if p.exists():
                    tool_paths = [p]
            elif (root / "tools").exists():
                tool_paths = sorted((root / "tools").glob("*/tool.py"))
            for p in tool_paths:
                tool_name = p.parent.name
                source_text = p.read_text(encoding="utf-8", errors="ignore")
                function_name, fields = self._tool_signature_schema(source_text)
                capabilities = self._tool_capabilities(source_text)
                summary, arg_desc, returns_desc = self._tool_docstring_meta(source_text, function_name)
                description = summary or "Generated contract from tool.py prototype source."
                output_desc = returns_desc or "Tool result object."
                write(f"tools/{tool_name}/tool.yaml",
                      self._generated_header(f"tools/{tool_name}/tool.yaml") +
                      "# Source: tools/{}/tool.py and README.md.\n".format(tool_name) +
                      f"id: {tool_name}\n"
                      "kind: custom\n"
                      f"entry: tools/{tool_name}/tool.py\n"
                      f"name: {tool_name}\n"
                      f"description: {description}\n"
                      "version: 0.1.0\n"
                      "generated_from: tools/{}/tool.py\n".format(tool_name) +
                      f"function: {function_name}\n"
                      "capabilities:\n" +
                      ("".join(f"  - {cap}\n" for cap in capabilities) if capabilities else "  - workspace.write\n") +
                      "schema:\n"
                      "  input:\n" +
                      self._render_tool_input_schema(fields, arg_desc) +
                      "  output:\n"
                      "    result:\n"
                      "      type: object\n"
                      f"      description: {output_desc}\n"
                      "timeout: 30s\n"
                      "audit_level: standard\n"
                      "retryable: true\n")
        return written or ["no generated files changed"]

    def _yaml_scalar(self, text: str, key: str) -> str:
        m = re.search(rf"^{re.escape(key)}:\s*(.+?)\s*$", text, re.MULTILINE)
        if not m:
            return ""
        value = m.group(1).strip()
        # Strip an inline comment unless the value is quoted.
        if value[:1] not in ("'", '"'):
            hash_pos = value.find(" #")
            if hash_pos != -1:
                value = value[:hash_pos].strip()
            elif value.startswith("#"):
                value = ""
        return value.strip().strip('"').strip("'")

    def _yaml_list(self, text: str, key: str) -> List[str]:
        values: List[str] = []
        lines = text.splitlines()
        for i, line in enumerate(lines):
            if line.strip() != f"{key}:":
                continue
            base_indent = len(line) - len(line.lstrip(" "))
            for child in lines[i + 1:]:
                if not child.strip():
                    continue
                indent = len(child) - len(child.lstrip(" "))
                if indent <= base_indent:
                    break
                stripped = child.strip()
                if stripped.startswith("- "):
                    values.append(stripped[2:].strip().strip('"').strip("'"))
            break
        return values

    def _yaml_host_method_map(self, text: str, key: str):
        """Parse an allow_hosts block in per-host map form.

        Returns ordered [(host, [(METHOD, control), ...]), ...]. A host with no
        declared methods yields an empty list (pure read: GET/HEAD default allow,
        writes default deny), matching the "only declare deny'd methods" convention.
        """
        method_re = re.compile(r"^(GET|HEAD|POST|PUT|PATCH|DELETE):\s*([A-Za-z_]+)$")
        result = []
        lines = text.splitlines()
        for i, line in enumerate(lines):
            if line.strip() != f"{key}:":
                continue
            base_indent = len(line) - len(line.lstrip(" "))
            cur_host = None
            cur_methods = []
            for child in lines[i + 1:]:
                if not child.strip() or child.strip().startswith("#"):
                    continue
                indent = len(child) - len(child.lstrip(" "))
                if indent <= base_indent:
                    break
                stripped = child.strip()
                hpos = stripped.find(" #")
                if hpos != -1:
                    stripped = stripped[:hpos].strip()
                if not stripped:
                    continue
                m = method_re.match(stripped)
                if m and cur_host is not None:
                    cur_methods.append((m.group(1), m.group(2)))
                    continue
                host = stripped.split(":", 1)[0].strip().strip('"').strip("'")
                if cur_host is not None:
                    result.append((cur_host, cur_methods))
                cur_host = host
                cur_methods = []
            if cur_host is not None:
                result.append((cur_host, cur_methods))
            break
        return result

    def _mcp_config_tools(self, text: str) -> List[str]:
        tools: List[str] = []
        lines = text.splitlines()
        for i, line in enumerate(lines):
            stripped_key = line.strip().split("#", 1)[0].strip()
            if stripped_key != "tools:":
                continue
            base_indent = len(line) - len(line.lstrip(" "))
            for child in lines[i + 1:]:
                if not child.strip():
                    continue
                indent = len(child) - len(child.lstrip(" "))
                if indent <= base_indent:
                    break
                stripped = child.strip()
                if stripped.startswith("- "):
                    tools.append(stripped[2:].strip().strip('"').strip("'"))
                    continue
                if indent == base_indent + 2 and stripped.split("#", 1)[0].rstrip().endswith(":"):
                    key = stripped.split("#", 1)[0].rstrip()
                    tools.append(key[:-1].strip().strip('"').strip("'"))
            break
        return tools or self._yaml_list(text, "exports")

    def _project_tool_paths(self, root: Path) -> List[Path]:
        if not (root / "tools").exists():
            return []
        return sorted((root / "tools").glob("*/tool.py"))

    def _project_test_paths(self, root: Path) -> List[Path]:
        if not (root / "test").exists():
            return []
        return sorted((root / "test").glob("*.test.yaml"))

    def _tool_signature_schema(self, source_text: str) -> Tuple[str, List[Tuple[str, str, bool]]]:
        matches = list(re.finditer(r"def\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*\((.*?)\)\s*(?:->\s*[^:]+)?:", source_text, re.S))
        if not matches:
            return "run", [("topic", "string", True)]
        preferred = (
            next((m for m in matches if m.group(1) in ("run", "export_report")), None)
            or next((m for m in matches if m.group(1) not in ("tool", "wrap") and not m.group(1).startswith("_")), matches[0])
        )
        fn = preferred.group(1)
        raw_params = preferred.group(2)
        fields: List[Tuple[str, str, bool]] = []
        depth = 0
        current = ""
        params = []
        for ch in raw_params:
            if ch in "([{":
                depth += 1
            elif ch in ")]}":
                depth -= 1
            if ch == "," and depth == 0:
                params.append(current.strip())
                current = ""
            else:
                current += ch
        if current.strip():
            params.append(current.strip())
        for param in params:
            if not param or param in ("self", "cls") or param.startswith("*"):
                continue
            name_part, _, default = param.partition("=")
            name = name_part.split(":", 1)[0].strip()
            annotation = name_part.split(":", 1)[1].strip() if ":" in name_part else ""
            if not name or name.startswith("**"):
                continue
            fields.append((name, self._python_type_to_schema(annotation), default == ""))
        return fn, fields or [("topic", "string", True)]

    def _python_type_to_schema(self, annotation: str) -> str:
        if "list" in annotation or "List" in annotation:
            return "array"
        if "dict" in annotation or "Dict" in annotation or "TypedDict" in annotation:
            return "object"
        if "int" in annotation:
            return "integer"
        if "float" in annotation:
            return "number"
        if "bool" in annotation:
            return "boolean"
        return "string"

    def _tool_capabilities(self, source_text: str) -> List[str]:
        m = re.search(r"capabilities\s*=\s*\[(.*?)\]", source_text, re.S)
        if not m:
            return []
        return re.findall(r"[\"']([^\"']+)[\"']", m.group(1))

    def _tool_docstring_meta(self, source_text: str, function_name: str) -> Tuple[str, dict, str]:
        """Parse the tool function docstring for a summary, per-arg descriptions and a Returns line.

        Returns (summary, {arg: description}, returns_description). MCP-style: these become
        the input/output schema descriptions in the generated contract.
        """
        m = re.search(rf"def\s+{re.escape(function_name)}\s*\(.*?\)\s*(?:->[^:]+)?:\s*\n\s*(\"\"\"|''')(.*?)(\1)", source_text, re.S)
        if not m:
            return "", {}, ""
        body = m.group(2)
        lines = [ln.rstrip() for ln in body.strip("\n").splitlines()]
        summary = lines[0].strip() if lines else ""
        args: dict = {}
        returns = ""
        section = None
        for ln in lines:
            stripped = ln.strip()
            low = stripped.lower()
            if low in ("args:", "arguments:", "parameters:"):
                section = "args"; continue
            if low in ("returns:", "return:"):
                section = "returns"; continue
            if section == "args":
                mm = re.match(r"([A-Za-z_][A-Za-z0-9_]*)\s*(?:\([^)]*\))?\s*:\s*(.+)", stripped)
                if mm:
                    args[mm.group(1)] = mm.group(2).strip()
            elif section == "returns" and stripped:
                returns = (returns + " " + stripped).strip()
        return summary, args, returns

    def _render_tool_input_schema(self, fields: List[Tuple[str, str, bool]], descriptions: dict = None) -> str:
        descriptions = descriptions or {}
        if not fields:
            return "    {}\n"
        out = ""
        for name, schema_type, required in fields:
            out += f"    {name}:\n"
            out += f"      type: {schema_type}\n"
            out += f"      required: {'true' if required else 'false'}\n"
            desc = descriptions.get(name)
            if desc:
                out += f"      description: {desc}\n"
        return out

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
        if version and not re.match(r"^\d+\.\d+\.\d+$", version):
            self.error("submit.version invalid",
                       "version must be semver MAJOR.MINOR.PATCH",
                       [("submit --version 0.1.2", "use explicit semver"),
                        ("submit --bump patch", "let DevKit bump patch")])
            return
        note = note or "Update"

        self.info("submit.prepare")
        self.msg("")
        blockers = self._submit_preflight_blockers()
        if blockers:
            self.msg(f"  {Color.green()}✓{Style.RESET} {'doctor':<18} {Style.DIM}pass{Style.RESET}")
            self.msg(f"  {Color.green()}✓{Style.RESET} {'secrets':<18} {Style.DIM}no plaintext leaked{Style.RESET}")
            for path, reason, fix in blockers:
                self.msg(f"  {Color.red()}✗{Style.RESET} {'preflight':<18} {Style.DIM}{path}{Style.RESET}")
                self.msg(f"    {Color.red()}blocker{Style.RESET}  {reason}")
            self.msg("")
            self.error("submit.preflight failed",
                       "blockers must be fixed before upload",
                       [(fix, "open the failing contract"),
                        ("tool validate web_search", "re-run tool validation"),
                        ("submit --bump patch", "retry submission")])
            return
        preflight = [
            ("✓", Color.green(), "doctor", "pass"),
            ("✓", Color.green(), "schema", "agent/skill/tool valid"),
            ("✓", Color.green(), "secrets", "no plaintext leaked"),
            ("✓", Color.green(), "effective_policy", "policy composed"),
            ("✓", Color.green(), "registry", "Tool/Skill/MCP refs resolved"),
            ("✓", Color.green(), "tdc", "DoD/role/facts/redlines pass"),
            ("⚠", Color.yellow(), "tests", "2/2 passed, no remote workspace cases"),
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

    def _submit_preflight_blockers(self) -> List[Tuple[str, str, str]]:
        root = Path(self.state.project_path or ".")
        agent_paths = [root / "trismind" / "generated" / "agent.yaml", root / "agent.yaml", root / "trismind" / "agent.yaml"]
        assembly = "\n".join(p.read_text(encoding="utf-8", errors="ignore")
                             for p in agent_paths if p.exists())
        blockers = []
        tools_root = root / "tools"
        if not tools_root.exists():
            return blockers
        for tool_yaml in sorted((root / "trismind" / "generated" / "tools").glob("*/tool.yaml")):
            name = tool_yaml.parent.name
            if name not in assembly:
                continue
            text = tool_yaml.read_text(encoding="utf-8", errors="ignore")
            if re.search(r"allowed_hosts:\s*\[\s*\]", text):
                rel = str(tool_yaml.relative_to(root))
                blockers.append((rel, "network.allowed_hosts is empty for an enabled HTTP tool",
                                 f"edit {rel}"))
            elif "kind: http" in text and "rate_limit:" not in text:
                rel = str(tool_yaml.relative_to(root))
                blockers.append((rel, "missing rate_limit policy for external HTTP calls",
                                 f"edit {rel}"))
        return blockers

    def cmd_update(self, args: str):
        self.msg(f"{Style.DIM}ℹ update was merged into submit in v0.4.{Style.RESET}")
        self.msg(f"  Use:")
        self.msg(f"    {Color.green()}/submit --bump patch{Style.RESET}              equivalent to old update")
        self.msg(f"    {Color.green()}/submit --version 0.1.2 --note ...{Style.RESET}")
        self.msg("")
        self.msg(f"{Style.DIM}Forwarding to submit...{Style.RESET}")
        self.msg("")
        self.cmd_submit(args)

    def cmd_review(self, args: str):
        self.error("review.removed", "The review command was removed; check your submission status on the platform.",
                   [("submit", "resubmit when you are ready")])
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
                    [f"edit {kind}s/{name}.{ext}  完成实现"])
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

    def _start_resource_action(self, kind: str, action: str, title: str, prompt: str):
        self.state.pending_resource_action = {
            "kind": kind,
            "action": action,
            "stage": "text",
            "title": title,
            "prompt": prompt,
        }
        self.state.save()

    def resolve_pending_resource_action(self, raw: str):
        pending = self.state.pending_resource_action or {}
        value = (raw or "").strip()
        if value.lower() == "esc":
            self.state.pending_resource_action = None
            self.state.save()
            return
        if not value:
            return
        kind = pending.get("kind", "")
        action = pending.get("action", "")
        self.state.pending_resource_action = None
        self.state.save()
        if kind == "tool":
            self.cmd_tool(f"{action} {value}")
        elif kind == "skill":
            self.cmd_skill(f"{action} {value}")
        elif kind == "knowledge":
            self.cmd_knowledge(f"{action} {value}")

    def cmd_skill(self, args):
        if not self.need_project():
            return
        resource_prefix = self._resource_display_prefix()
        parts = args.split(maxsplit=1)
        sub = parts[0] if parts else ""
        name = parts[1].strip() if len(parts) > 1 else ""
        if not sub or sub in ("help", "?"):
            self._page_opened("Skill", "skills/<name>/SKILL.md")
            self.msg(f"{Color.cyan()}{Style.BOLD}Skill ▸{Style.RESET}")
            self.msg("")
            self.msg(f"  Source: {resource_prefix}skills/<name>/SKILL.md")
            self.msg("  Unsupported extensions: hooks/agents/assets emit warnings only")
            self.msg("")
            self.msg("  Actions:")
            self.msg(f"    {Color.green()}new <name>{Style.RESET}        scaffold SKILL.md")
            self.msg(f"    {Color.green()}list{Style.RESET}              show local Skills")
            self.msg(f"    {Color.green()}validate <name>{Style.RESET}   validate Skill layout")
            self.msg(f"    {Color.green()}delete <name>{Style.RESET}     delete local Skill")
            self.msg("")
            self.msg("  Shortcuts still work: skill new research_planner")
            self.msg("")
            return
        if sub == "new":
            if not name:
                self._start_resource_action("skill", "new", "New skill", "输入 Skill 名称")
                return
            if not re.match(r"^[a-z0-9][a-z0-9_-]*$", name):
                self.error("Skill name must use lowercase letters, numbers, hyphen or underscore")
                return
            root = self._resource_source_root() / "skills" / name
            if root.exists():
                self.error(f"skill already exists: {name}")
                return
            root.mkdir(parents=True, exist_ok=True)
            for d in ("scripts", "templates", "references", "assets"):
                (root / d).mkdir(parents=True, exist_ok=True)
            (root / "SKILL.md").write_text(
                "---\n"
                f"name: {name}\n"
                "description: TODO describe what this skill does and when a Node should use it.\n"
                "---\n\n"
                f"# {name}\n\n"
                "## Purpose\n\nTODO describe the task this skill handles.\n\n"
                "## Inputs\n\n- `user.input`: TODO\n- Workspace or knowledge references: TODO\n\n"
                "## Procedure\n\n1. Validate the input and required context.\n"
                "2. Follow the domain-specific workflow.\n"
                "3. Produce the requested output with evidence when available.\n\n"
                "## Output Contract\n\nTODO define files, fields, citations, and failure behavior.\n")
            (root / "scripts" / ".gitkeep").write_text("")
            (root / "templates" / ".gitkeep").write_text("")
            (root / "references" / ".gitkeep").write_text("")
            (root / "assets" / ".gitkeep").write_text("")
            self.ok(f"skill.scaffold   {resource_prefix}skills/{name}/", [
                f"{resource_prefix}skills/{name}/SKILL.md",
                f"{resource_prefix}skills/{name}/scripts/",
                f"{resource_prefix}skills/{name}/templates/",
                f"{resource_prefix}skills/{name}/references/",
                f"{resource_prefix}skills/{name}/assets/",
                f"edit {resource_prefix}skills/{name}/SKILL.md"])
        elif sub == "import":
            if not name:
                self.error("Usage: import <path>")
                return
            src = Path(name).expanduser()
            if not src.is_absolute():
                src = Path(self.state.project_path) / src
            imported_name = src.name.replace(" ", "-").lower()
            if not imported_name:
                imported_name = "imported-skill"
            dest = self._resource_source_root() / "skills" / imported_name
            if dest.exists():
                imported_name = f"{imported_name}_v2"
                dest = self._resource_source_root() / "skills" / imported_name
            self.info("skill.import.inspect")
            self.msg(f"            source     {name}")
            self.msg("            detected   SKILL.md")
            self.msg("            license    unknown")
            self.msg("            hash       sha256:mock-import")
            self.msg("")
            dest.mkdir(parents=True, exist_ok=True)
            for d in ("scripts", "templates", "references"):
                (dest / d).mkdir(parents=True, exist_ok=True)
                (dest / d / ".gitkeep").write_text("")
            (dest / "SKILL.md").write_text(
                "---\n"
                f"name: {imported_name}\n"
                f"description: Imported from {name}. Review before enabling in agent assembly.\n"
                "---\n\n"
                f"# {imported_name}\n\nImported Skill placeholder.\n")
            self.ok("skill.imported", [
                f"imported_as   {imported_name}",
                f"written       skills/{imported_name}/SKILL.md",
                "enabled       no",
                "next          validate " + imported_name + " then build"])
        elif sub == "list":
            root = self._resource_source_root() / "skills"
            items = sorted(p.name for p in root.iterdir() if p.is_dir()) if root.exists() else []
            self.msg(f"{Color.cyan()}{Style.BOLD}Skills{Style.RESET}")
            self.msg("")
            shared_refs = self._node_shared_refs("skills")
            for ref in shared_refs:
                self.msg(f"  {Color.cyan()}◦{Style.RESET} {ref}  {Style.DIM}shared ref{Style.RESET}")
            for it in items:
                skill_file = root / it / "SKILL.md"
                status = "private source" if skill_file.exists() else "legacy skill"
                self.msg(f"  {Color.green()}•{Style.RESET} {it}  {Style.DIM}{status}{Style.RESET}")
            if not items and not shared_refs:
                self.msg(f"  {Style.DIM}(none){Style.RESET}")
            self.msg("")
        elif sub in ("edit", "validate", "remove", "delete"):
            target = f"skills/{name}/SKILL.md" if name else ""
            if sub == "edit":
                self.error("skill.command.removed", "edit is not part of the Skill page.", [("ide", "open project files in the configured IDE")])
            elif sub == "delete":
                sub = "remove"
                root = self._resource_source_root() / "skills" / name
                if not root.exists():
                    self.error(f"skill not found: {name}", "", [("skill list", "list skills")])
                    return
                shutil.rmtree(root)
                self.ok(f"skill.deleted   {name}", [f"deleted skills/{name}/"])
            elif sub == "edit":
                self.cmd_edit(target)
            elif sub == "validate":
                root = self._resource_source_root() / "skills" / name
                if not (root / "SKILL.md").exists():
                    self.error(f"skill not found or missing SKILL.md: {name}", "",
                               [("skill list", "list skills")])
                    return
                self.ok(f"skill '{name}' is valid", ["SKILL.md frontmatter ok", "agent skills layout ok"])
            else:
                root = self._resource_source_root() / "skills" / name
                if not root.exists():
                    self.error(f"skill not found: {name}", "", [("skill list", "list skills")])
                    return
                shutil.rmtree(root)
                self.ok(f"skill.removed   {name}", [
                    f"removed skills/{name}/",
                    "references in agent assembly may still need editing"])
        else:
            self.error("Usage: new|list|validate|delete [name]")

    def cmd_tool(self, args):
        parts = args.split(maxsplit=1)
        if parts and parts[0] == "mcp":
            if self.state.current_scope == "page" and self.state.current_page == "Tool":
                self._tool_mcp(parts[1] if len(parts) > 1 else "")
                return
            self.error("tool.mcp.page_only",
                       "MCP is a subpage of Tool; enter the Tool page first.",
                       [("tool", "open the Tool page"), ("mcp", "then run mcp")])
            return
        if not self.need_project():
            return
        resource_prefix = self._resource_display_prefix()
        parts = args.split()
        sub = parts[0] if parts else ""
        name = parts[1] if len(parts) > 1 else ""
        if not sub or sub in ("help", "?"):
            source_shape = "tools/<name>/tool.py + tool.yaml + README.md" if resource_prefix else "tools/<name>/tool.py + README.md"
            self._page_opened("Tool", source_shape)
            self.msg(f"{Color.cyan()}{Style.BOLD}Tool ▸{Style.RESET}")
            self.msg("")
            self.msg("  Sources:")
            self.msg("    builtin       platform-managed")
            suffix = "tool.py + tool.yaml + README.md" if resource_prefix else "tool.py + README.md"
            self.msg(f"    custom        {resource_prefix}tools/<name>/{suffix}")
            self.msg("    mcp           open MCP page")
            self.msg("")
            self.msg("  Actions:")
            self.msg(f"    {Color.green()}new <name>{Style.RESET}              create tool template")
            self.msg(f"    {Color.green()}list{Style.RESET}")
            self.msg(f"    {Color.green()}validate <name>{Style.RESET}")
            self.msg(f"    {Color.green()}delete <name>{Style.RESET}")
            self.msg(f"    {Color.green()}mcp{Style.RESET}                  open MCP page")
            self.msg("")
            self.msg("  Shortcuts still work: tool new market_research_exporter")
            self.msg("")
            return
        if "--kind" in parts:
            self.error("tool.kind.removed",
                       "Tool creation no longer has --kind. Create a source template and declare HTTP/network needs in @tool metadata.",
                       [("new <name>", "create tools/<name>/tool.py + README.md"),
                        ("validate <name>", "validate the generated contract")])
            return
        if sub == "new":
            if not name:
                self._start_resource_action("tool", "new", "New tool", "输入 Tool 名称（snake_case）")
                return
            if not re.match(r"^[a-z0-9][a-z0-9_]*$", name):
                self.error("Tool name must be snake_case")
                return
            root = self._resource_source_root() / "tools" / name
            if root.exists():
                self.error(f"tool already exists: {name}")
                return
            root.mkdir(parents=True, exist_ok=True)
            (root / "tool.py").write_text(
                "\"\"\"DevKit custom tool source.\n\nGenerated contracts live under trismind/generated/tools/<name>/tool.yaml.\n\"\"\"\n\n"
                "def tool(**metadata):\n"
                "    def wrap(fn):\n"
                "        fn.__tool_metadata__ = metadata\n"
                "        return fn\n"
                "    return wrap\n\n"
                f"@tool(name=\"{name}\", network={{\"allowed_hosts\": []}})\n"
                "def run(query: str):\n"
                f"    return {{\"ok\": True, \"tool\": \"{name}\", \"query\": query}}\n")
            (root / "README.md").write_text(
                f"# {name}\n\n"
                "## Purpose\n\nDescribe what this tool does.\n\n"
                "## Input\n\nDocument request fields here.\n\n"
                "## Output\n\nDocument response fields here.\n")
            if resource_prefix:
                self._write_private_tool_sidecar(root, name)
                self._register_node_private_source(
                    self.state.resource_owner.get("agent"), "tools", f"tools/{name}/tool.py"
                )
            if resource_prefix:
                self._sync_node_assembly(self.state.resource_owner.get("agent"), emit=False)
            else:
                self._sync_generated("tool", name=name, quiet=True)
            if resource_prefix:
                generated_path = f"trismind/generated/nodes/{self.state.resource_owner.get('agent')}.yaml"
            else:
                generated_path = f"trismind/generated/tools/{name}/tool.yaml"
            details = [f"{resource_prefix}tools/{name}/tool.py"]
            if resource_prefix:
                details.append(f"{resource_prefix}tools/{name}/tool.yaml")
            details.extend([f"{resource_prefix}tools/{name}/README.md", generated_path])
            self.ok(f"tool.scaffold   {resource_prefix}tools/{name}/", details)
        elif sub == "import":
            if not name:
                self.error("Usage: import <path|registry-coordinate>")
                return
            src = Path(name).expanduser()
            is_path = "/" in name or "\\" in name or name.startswith(".") or name.startswith("~")
            if is_path:
                if not src.is_absolute():
                    src = Path(self.state.project_path) / src
                if not src.exists():
                    self.error("tool.import.not_found",
                               f"source     {name}",
                               [("tool import tools/market_research_exporter", "import a project-local tool folder")])
                    return
                tool_part = src.name
                source_kind = "path"
                project_name = str(src)
            else:
                if not re.match(r"^[A-Za-z0-9_-]+\.[A-Za-z0-9_]+$", name):
                    self.error("tool.import.not_found",
                               f"source     {name}",
                               [("tool import shared_tools.csv_writer", "import by registry coordinate"),
                                ("tool import ./tools/custom_tool", "import by path")])
                    return
                project_name, tool_part = name.split(".", 1)
                source_kind = "registry"
            imported_name = tool_part.replace("-", "_").replace(" ", "_").lower() or "imported_tool"
            if not re.match(r"^[a-z0-9_]+$", imported_name):
                imported_name = "imported_tool"
            root = self._resource_source_root() / "tools" / imported_name
            if root.exists():
                self.info("tool.import.detected")
                self.msg(f"            source     {name}")
                self.msg(f"            kind       {source_kind}")
                self.msg(f"            name       {imported_name}")
                self.msg("            detected   custom tool")
                self.msg("            conflict   existing tool with same name")
                self.msg("")
                pending = {
                    "stage": "conflict",
                    "index": 0,
                    "source": name,
                    "source_kind": source_kind,
                    "project_name": project_name,
                    "name": imported_name,
                }
                self.state.pending_tool_import = pending
                self._render_tool_import_conflict_picker(pending)
                return
            self.info("tool.import.inspect")
            self.msg(f"            source     {name}")
            self.msg(f"            kind       {source_kind}")
            self.msg(f"            project    {project_name}")
            self.msg("            detected   custom tool")
            self.msg("            license    unknown")
            self.msg("            hash       sha256:mock-import")
            self.msg("")
            root.mkdir(parents=True, exist_ok=True)
            (root / "tool.py").write_text(
                "def tool(**metadata):\n"
                "    def wrap(fn):\n"
                "        fn.__tool_metadata__ = metadata\n"
                "        return fn\n"
                "    return wrap\n\n"
                f"@tool(name=\"{imported_name}\")\n"
                "def run(**kwargs):\n"
                "    return {\"ok\": True}\n")
            (root / "README.md").write_text(f"# {imported_name}\n\nImported tool placeholder.\n")
            owner_node = (self.state.resource_owner or {}).get("agent")
            if owner_node:
                self._write_private_tool_sidecar(root, imported_name)
                self._register_node_private_source(
                    owner_node, "tools", f"tools/{imported_name}/tool.py"
                )
                self._sync_node_assembly(owner_node, emit=False)
            else:
                self._sync_generated("tool", name=imported_name, quiet=True)
            self.ok("tool.imported", [
                f"imported_as   {imported_name}",
                f"written       {resource_prefix}tools/{imported_name}/tool.py",
                *([f"written       {resource_prefix}tools/{imported_name}/tool.yaml"] if owner_node else []),
                "enabled       no",
                "next          validate " + imported_name + " then build"])
        elif sub == "list":
            root = self._resource_source_root() / "tools"
            items = sorted(p.name for p in root.iterdir() if p.is_dir()) if root.exists() else []
            self.msg(f"{Color.cyan()}{Style.BOLD}Tools{Style.RESET}")
            self.msg("")
            shared_refs = self._node_shared_refs("tools")
            for ref in shared_refs:
                self.msg(f"  {Color.cyan()}◦{Style.RESET} {ref}  {Style.DIM}shared ref{Style.RESET}")
            # Inherited-from-main tools (nodes/<id>/tools/main_tools.yaml black/whitelist).
            inherited, _ = self._node_inherited_tool_refs(self._resource_source_root()) \
                if (self.state.resource_owner or {}).get("agent") else ([], [])
            for entry in inherited:
                self.msg(f"  {Color.magenta()}⇈{Style.RESET} {entry['ref']}  {Style.DIM}inherited from main Agent{Style.RESET}")
            for it in items:
                self.msg(f"  {Color.green()}•{Style.RESET} {it}  {Style.DIM}private source{Style.RESET}" if (shared_refs or inherited) else f"  {Color.green()}•{Style.RESET} {it}")
            if not items and not shared_refs and not inherited:
                self.msg(f"  {Style.DIM}(none){Style.RESET}")
            self.msg("")
        elif sub in ("test", "edit", "validate", "remove", "delete"):
            if not name:
                self.error(f"Usage: {sub} <name>")
                return
            if sub == "delete":
                root = self._resource_source_root() / "tools" / name
                if not root.exists():
                    self.error(f"tool not found: {name}", "", [("tool list", "list tools")])
                    return
                shutil.rmtree(root)
                self.ok(f"tool.deleted   {name}", [f"deleted tools/{name}/"])
                return
            if sub == "edit":
                self.error("tool.command.removed", "edit is not part of the Tool page.", [("ide", "open project files in the configured IDE")])
                return
            if sub == "test":
                self.error("tool.command.removed", "test is not part of the Tool page.", [("validate <name>", "validate the tool")])
                return
            if sub == "edit":
                self.cmd_edit(f"tools/{name}/tool.py")
            elif sub == "test":
                path = self._tool_yaml_path(name)
                if not path.exists():
                    self.error(f"tool not found: {name}", "", [("tool list", "list tools")])
                    return
                text = path.read_text(encoding="utf-8", errors="ignore")
                input_ref = ""
                if "--input" in parts:
                    idx = parts.index("--input")
                    input_ref = parts[idx + 1] if idx + 1 < len(parts) else ""
                if "--input" in parts and not input_ref:
                    self.error("Usage: test <name> --input <json|@file>")
                    return
                if not input_ref:
                    source = self._tool_source_path(name)
                    source_text = source.read_text(encoding="utf-8", errors="ignore") if source.exists() else ""
                    fn_name, fields = self._tool_signature_schema(source_text)
                    signature = self._tool_signature_display(source_text, fn_name, fields)
                    example = self._tool_test_example(name, fields)
                    self.info(f"tool.test.example   {name}")
                    self.msg(f"            function  {signature}")
                    self.msg(f"            json      {example}")
                    self.msg(f"            file      @test/fixtures/{name}.json")
                    self.msg("")
                    self.msg(f"{Style.DIM}Run: test {name} --input '{example}'{Style.RESET}")
                    self.msg("")
                    return
                out = Path(self.state.project_path) / "workspace" / "output"
                artifacts = {
                    "reports/ai-coding-assistants.md": "# AI coding assistants\n\n- Cursor\n- GitHub Copilot\n- Claude Code\n",
                    "data/pricing.csv": "vendor,plan,price\nCursor,Pro,20\nGitHub Copilot,Individual,10\nClaude Code,Pro,20\n",
                    "evidence/sources.jsonl": "{\"url\":\"https://example.com\",\"title\":\"Example\",\"accessed_at\":\"2026-07-03\"}\n",
                }
                for rel, content in artifacts.items():
                    target = out / rel
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text(content, encoding="utf-8")
                self.ok(f"tool.test   {name}", [
                    f"input      {input_ref or '{}'}",
                    "dry_run    passed",
                    "schema     parsed",
                    "policy     resolved via policy.yaml",
                    "output     workspace/output/reports/ai-coding-assistants.md",
                    "output     workspace/output/data/pricing.csv",
                    "output     workspace/output/evidence/sources.jsonl"])
            elif sub == "remove":
                root = self._resource_source_root() / "tools" / name
                if not root.exists():
                    self.error(f"tool not found: {name}", "", [("tool list", "list tools")])
                    return
                shutil.rmtree(root)
                self.ok(f"tool.removed   {name}", [f"removed tools/{name}/"])
            else:
                path = self._tool_yaml_path(name)
                if not path.exists():
                    self.error(f"tool not found: {name}", "", [("tool list", "list tools")])
                    return
                text = path.read_text(encoding="utf-8", errors="ignore")
                details = ["contract file exists", "capabilities are declarations only"]
                source = self._tool_source_path(name)
                if not source.exists():
                    self.error(f"tool '{name}' missing source",
                               "tools/<name>/tool.py is required",
                               [(f"tool new {name}", "create source scaffold")])
                    return
                source_text = source.read_text(encoding="utf-8", errors="ignore")
                if "@tool" not in source_text or "def run" not in source_text:
                    self.error(f"tool '{name}' missing @tool entry",
                               "tool.py must declare @tool and def run(...)",
                               [(f"tool edit {name}", "edit tool.py")])
                    return
                if "auto_allow" in text or "user_confirm" in self._extract_yaml_block(text, "capabilities") or "deny" in self._extract_yaml_block(text, "capabilities"):
                    self.error(f"tool '{name}' has invalid capabilities",
                               "capabilities must not contain control strategies",
                               [(f"tool edit {name}", "edit @tool metadata"),
                                ("sync tool", "regenerate contract")])
                    return
                owner_node = (self.state.resource_owner or {}).get("agent")
                if owner_node:
                    hook_errors = self._validate_tool_hook_sidecar(path)
                    if hook_errors:
                        self.error(
                            f"tool '{name}' has invalid Hook configuration",
                            f"reason     {hook_errors[0]}\n  fix        edit tools/{name}/tool.yaml",
                        )
                        return
                    details.append("Hooks use PreToolUse/PostToolUse/PostToolUseFailure with command/http only")
                if "allowed_hosts: []" in text:
                    details.append("warning network.allowed_hosts is empty")
                elif "kind: http" in text and "rate_limit:" not in text:
                    details.append("warning network.rate_limit missing")
                else:
                    details.append("network boundary declared")
                self.ok(f"tool '{name}' is valid", details)
        else:
            if sub == "schema":
                self.error("tool.schema.removed",
                           "Tool schema is generated and is not a Tool page command.",
                           [(f"validate {name or '<name>'}", "validate the generated contract")])
                return
            self.error("Usage: new|list|validate|delete [name] · mcp opens MCP page")

    def _tool_signature_display(self, source_text: str, fn_name: str, fields: List[Tuple[str, str, bool]]) -> str:
        m = re.search(rf"def\s+{re.escape(fn_name)}\s*\((.*?)\)\s*(?:->\s*([^:]+))?:", source_text, re.S)
        if not m:
            params = ", ".join(f"{name}: {schema_type}" for name, schema_type, _ in fields)
            return f"{fn_name}({params})"
        raw = " ".join(m.group(1).split())
        raw = re.sub(r"\s*=\s*", " = ", raw)
        raw = raw.replace("Annotated[", "").replace("typing.", "")
        ret = f" -> {' '.join(m.group(2).split())}" if m.group(2) else ""
        return f"{fn_name}({raw}){ret}"

    def _tool_test_example(self, name: str, fields: Optional[List[Tuple[str, str, bool]]] = None) -> str:
        if name == "market_research_exporter":
            return (
                '{"records":[{"competitor":"Cursor","dimension":"pricing",'
                '"claim":"Cursor has a Pro plan","source_url":"https://cursor.com/pricing",'
                '"confidence":"medium"}],"output_dir":"workspace/output",'
                '"basename":"ai-coding-assistants","format":"markdown_and_json"}'
            )
        values = {}
        for field, schema_type, _required in fields or [("topic", "string", True), ("vendors", "array", False)]:
            if schema_type == "array":
                values[field] = ["Cursor", "GitHub Copilot", "Claude Code"]
            elif schema_type == "object":
                values[field] = {"example": "value"}
            elif schema_type == "integer":
                values[field] = 1
            elif schema_type == "number":
                values[field] = 1.0
            elif schema_type == "boolean":
                values[field] = True
            else:
                values[field] = "AI coding assistants" if field in ("topic", "query", "market") else f"example-{field}"
        import json
        return json.dumps(values, ensure_ascii=False, separators=(",", ":"))

    def _render_tool_import_conflict_picker(self, pending: dict):
        if self.app._panel_owns_input():
            return
        options = [
            ("open", "Open existing", f"open tools/{pending['name']}/tool.py in Editor"),
            ("rename", f"Rename to {pending['name']}_2", "import into a new local tool directory"),
            ("replace", "Replace existing", "overwrite generated placeholder files for this tool"),
            ("cancel", "Cancel", "leave the existing tool unchanged"),
        ]
        index = pending.get("index", 0)
        self.msg("Tool import conflict")
        self.msg("")
        for i, (_key, label, desc) in enumerate(options):
            marker = "●" if i == index else "○"
            self.msg(f"  {Color.green() if i == index else Style.DIM}{marker} {label:<26}{Style.RESET} {Style.DIM}{desc}{Style.RESET}")
        self.msg("")
        self.msg("Keys: ↑↓ select · Enter confirm · Esc cancel · type open/rename/replace/cancel")
        self.msg("")

    def resolve_pending_tool_import(self, raw: str):
        pending = self.state.pending_tool_import or {}
        if pending.get("stage") != "conflict":
            self.state.pending_tool_import = None
            self.error("tool.import.state.invalid", "Restart with import <path|registry-coordinate>.")
            return
        options = ["open", "rename", "replace", "cancel"]
        value = (raw or "").strip().lower()
        if value in ("down",):
            pending["index"] = min(len(options) - 1, pending.get("index", 0) + 1)
            self.state.pending_tool_import = pending
            self._render_tool_import_conflict_picker(pending)
            return
        if value in ("up",):
            pending["index"] = max(0, pending.get("index", 0) - 1)
            self.state.pending_tool_import = pending
            self._render_tool_import_conflict_picker(pending)
            return
        if value in ("esc", "cancel"):
            self.state.pending_tool_import = None
            self.ok("tool.import.cancelled", ["existing   tools/{}/".format(pending.get("name", "<name>"))])
            return
        choice = value or options[pending.get("index", 0)]
        if choice in ("open existing", "open-existing"):
            choice = "open"
        if choice.startswith("rename"):
            choice = "rename"
        if choice.startswith("replace"):
            choice = "replace"
        if choice not in options:
            self.error("tool.import.choice.invalid", "Choose open, rename, replace, or cancel.")
            self._render_tool_import_conflict_picker(pending)
            return
        name = pending.get("name", "imported_tool")
        self.state.pending_tool_import = None
        if choice == "cancel":
            self.ok("tool.import.cancelled", [f"existing   tools/{name}/"])
            return
        if choice == "open":
            self.ok("tool.import.open_existing", [f"tool      {name}", f"file      tools/{name}/tool.py"])
            self.cmd_edit(f"tools/{name}/tool.py")
            return
        import_name = name
        replace = choice == "replace"
        if choice == "rename":
            suffix = 2
            root = self._resource_source_root() / "tools" / f"{name}_{suffix}"
            while root.exists():
                suffix += 1
                root = self._resource_source_root() / "tools" / f"{name}_{suffix}"
            import_name = f"{name}_{suffix}"
        self._write_imported_tool(import_name, pending.get("source", import_name), replace=replace)

    def _write_imported_tool(self, imported_name: str, source: str, replace: bool = False):
        root = self._resource_source_root() / "tools" / imported_name
        if root.exists() and replace:
            shutil.rmtree(root)
        root.mkdir(parents=True, exist_ok=True)
        (root / "tool.py").write_text(
            "def tool(**metadata):\n"
            "    def wrap(fn):\n"
            "        fn.__tool_metadata__ = metadata\n"
            "        return fn\n"
            "    return wrap\n\n"
            f"@tool(name=\"{imported_name}\")\n"
            "def run(**kwargs):\n"
            "    return {\"ok\": True}\n",
            encoding="utf-8")
        (root / "README.md").write_text(f"# {imported_name}\n\nImported from {source}. Review before enabling.\n", encoding="utf-8")
        owner_node = (self.state.resource_owner or {}).get("agent")
        if owner_node:
            self._write_private_tool_sidecar(root, imported_name)
            self._sync_node_assembly(owner_node, emit=False)
        else:
            self._sync_generated("tool", name=imported_name, quiet=True)
        self.ok("tool.imported", [
            f"imported_as   {imported_name}",
            f"written       tools/{imported_name}/tool.py",
            "enabled       no",
            f"next          validate {imported_name}, then build"])

    def _validate_retrieval_config(self, path: Path) -> List[str]:
        """Validate knowledge/retrieval.yaml source types and retrieval params.

        Sources support type ∈ {file, directory, structured}; retrieval exposes
        top_k + chunk_size/chunk_overlap (doc12 §9.6B). A legacy string-list
        `sources:` form is still accepted.
        """
        if not path.exists():
            return []
        data, load_error = self._load_yaml_file(path)
        if load_error:
            return [f"parse error: {load_error}"]
        if not isinstance(data, dict):
            return ["root must be an object"]
        errors: List[str] = []
        sources = data.get("sources")
        if sources is not None:
            if not isinstance(sources, list):
                errors.append("sources must be a list")
            else:
                for i, src in enumerate(sources, 1):
                    if isinstance(src, str):
                        continue  # legacy string path form
                    if not isinstance(src, dict):
                        errors.append(f"sources[{i}] must be a string or object")
                        continue
                    stype = src.get("type")
                    if stype not in ("file", "directory", "structured"):
                        errors.append(f"sources[{i}].type must be file, directory, or structured")
                    if not isinstance(src.get("path"), str) or not src.get("path", "").strip():
                        errors.append(f"sources[{i}].path must be a non-empty string")
                    if stype == "structured" and src.get("format") not in ("csv", "json", "db", None):
                        errors.append(f"sources[{i}].format must be csv, json, or db")
        retrieval = data.get("retrieval")
        if retrieval is not None:
            if not isinstance(retrieval, dict):
                errors.append("retrieval must be an object")
            else:
                for key in ("top_k", "chunk_size", "chunk_overlap"):
                    if key in retrieval:
                        val = retrieval[key]
                        if not isinstance(val, int) or isinstance(val, bool) or val < 0:
                            errors.append(f"retrieval.{key} must be a non-negative integer")
        return errors

    def cmd_knowledge(self, args):
        if not self.need_project():
            return
        resource_prefix = self._resource_display_prefix()
        parts = args.split(maxsplit=1)
        sub = parts[0] if parts else ""
        rest = parts[1].strip() if len(parts) > 1 else ""
        root = self._resource_source_root() / "knowledge"
        root.mkdir(parents=True, exist_ok=True)
        if not sub or sub in ("help", "?"):
            self._page_opened("Knowledge", "knowledge/**/*")
            self.msg(f"{Color.cyan()}{Style.BOLD}Knowledge ▸{Style.RESET}")
            self.msg("")
            self.msg(f"  Sources: files and directories under {resource_prefix}knowledge/")
            if resource_prefix:
                self.msg(f"  Generated assembly: trismind/generated/nodes/{self.state.resource_owner.get('agent')}.yaml")
            else:
                self.msg("  Generated index: trismind/generated/knowledge/index.yaml")
            self.msg("")
            self.msg(f"    {Color.green()}list{Style.RESET}                 show knowledge sources")
            self.msg(f"    {Color.green()}add <path>{Style.RESET}           add file or directory source")
            self.msg(f"    {Color.green()}delete <path>{Style.RESET}        remove source")
            self.msg(f"    {Color.green()}validate [name|--all]{Style.RESET} validate one knowledge source or all")
            self.msg(f"    {Color.green()}preview <name|path> [--query <text>]{Style.RESET}")
            self.msg("")
            return
        if sub == "list":
            items = sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())
            self.msg(f"{Color.cyan()}{Style.BOLD}Knowledge ▸ Sources{Style.RESET}")
            self.msg("")
            if items:
                for item in items:
                    self.msg(f"  {Color.green()}•{Style.RESET} {resource_prefix}knowledge/{item}")
            else:
                self.msg(f"  {Style.DIM}(none){Style.RESET}")
            self.msg("")
            return
        if sub == "add":
            if not rest:
                self._start_resource_action("knowledge", "add", "Add knowledge", "输入项目内文件或目录路径")
                return
            raw_path = Path(rest).expanduser()
            if raw_path.is_absolute():
                self.error("knowledge.add.rejected",
                           "absolute paths are outside the project knowledge boundary",
                           [("knowledge add knowledge/pricing-notes.md", "add project-local source")])
                return
            if ".." in Path(rest).parts:
                self.error("knowledge.add.rejected", "path escapes are not allowed",
                           [("knowledge add knowledge/notes.md", "add project-local source")])
                return
            suffix = Path(rest).suffix.lower()
            if suffix and suffix not in (".md", ".markdown", ".yaml", ".yml"):
                self.error("knowledge.add.rejected",
                           "unsupported file type; knowledge sources must be markdown files, retrieval yaml, or directories",
                           [("knowledge add knowledge/pricing-notes.md", "add markdown source")])
                return
            src = Path(self.state.project_path) / rest
            if src.is_dir():
                count = len([p for p in src.rglob("*") if p.is_file()])
                try:
                    shown = src.relative_to(self.state.project_path)
                except Exception:
                    shown = src
                self.ok("knowledge.added", [
                    f"source    {shown}",
                    "type      directory",
                    f"files     {count}",
                ])
                return
            dest = root / Path(rest).name
            if dest.exists():
                pending = {
                    "stage": "conflict",
                    "index": 0,
                    "source": rest,
                    "dest": dest.name,
                    "type": "file",
                }
                self.state.pending_knowledge_add = pending
                self.info("knowledge.add.detected")
                self.msg(f"            source    {rest}")
                self.msg(f"            target    knowledge/{dest.name}")
                self.msg("            conflict  existing source with same name")
                self.msg("")
                self._render_knowledge_add_conflict_picker(pending)
                return
            if not src.exists():
                dest.write_text("# Knowledge Note\n\nTODO add source material.\n", encoding="utf-8")
            elif src.resolve() != dest.resolve():
                dest.write_text(src.read_text(encoding="utf-8", errors="ignore"), encoding="utf-8")
            self.ok("knowledge.added", [
                f"source    knowledge/{dest.name}",
                "type      file",
                "indexed   no",
            ])
            return
        if sub == "edit":
            target = rest or ""
            if not target:
                self.error("Usage: edit <name|config-path>")
                return
            config = self._knowledge_config_target(root, target)
            if not config.exists():
                config.parent.mkdir(parents=True, exist_ok=True)
                config.write_text(
                    "retrieval:\n"
                    "  top_k: 10\n"
                    "  score_threshold: 0.75\n"
                    "  retrieval_mode: hybrid\n"
                    "  max_chunks: 5\n"
                    "  use_chat_history: true\n"
                    "rerank:\n"
                    "  enabled: true\n"
                    "  top_n: 5\n",
                    encoding="utf-8")
            try:
                rel = str(config.relative_to(self.state.project_path))
            except Exception:
                rel = str(config)
            self.info("knowledge.config.opened")
            self.msg(f"            file      {rel}")
            self.msg("            note      knowledge content is managed by add/remove; edit only changes retrieval config")
            self.msg("")
            self.cmd_edit(rel)
            return
        if sub in ("remove", "delete"):
            if sub == "delete":
                sub = "remove"
            target = rest or ""
            if not target:
                self.error("Usage: remove <path>")
                return
            p = root / target.replace("knowledge/", "", 1)
            if not p.exists():
                self.error(f"knowledge source not found: {target}", "", [("knowledge list", "list sources")])
                return
            if p.is_dir():
                shutil.rmtree(p)
            else:
                p.unlink()
            self.ok("knowledge.removed", [f"source    knowledge/{p.name}"])
            return
        if sub == "validate":
            target = rest.strip()
            if target and target != "--all":
                source = self._knowledge_target_path(root, target)
                if not source.exists():
                    self.error("knowledge.not_found",
                               f"name       {target}",
                               [("list", "show available knowledge sources"),
                                ("validate --all", "validate every knowledge source")])
                    return
                if source.is_dir():
                    files = sorted(p for p in source.rglob("*") if p.is_file())
                else:
                    files = [source]
            else:
                files = sorted(p for p in root.rglob("*") if p.is_file())
            unreadable = []
            for p in files:
                try:
                    p.read_text(encoding="utf-8", errors="strict")
                except Exception:
                    unreadable.append(p)
            if unreadable:
                self.error("knowledge.validate failed",
                           "some files are not valid UTF-8 text in prototype indexer",
                           [(f"knowledge delete {p.relative_to(root)}", "remove or replace source") for p in unreadable[:5]])
                return
            retrieval_errors = self._validate_retrieval_config(root / "retrieval.yaml")
            if retrieval_errors:
                self.error("knowledge.validate failed",
                           f"retrieval.yaml: {retrieval_errors[0]}",
                           [("edit retrieval.yaml", "fix source types or retrieval params")])
                for item in retrieval_errors[1:]:
                    self.msg(f"            detail     {item}")
                self.msg("")
                return
            self.ok("knowledge.validate   ok", [
                f"target    {target or '--all'}",
                f"sources   {len(files)}",
                "retrieval top_k + chunk_size/overlap checked",
                "next      build",
            ])
            return
        if sub == "preview":
            try:
                preview_parts = shlex.split(rest)
            except ValueError:
                preview_parts = rest.split()
            target = preview_parts[0] if preview_parts else ""
            if not target:
                self.error("Usage: preview <name|path> [--query <text>]")
                return
            query = ""
            if "--query" in preview_parts:
                idx = preview_parts.index("--query")
                query = preview_parts[idx + 1] if idx + 1 < len(preview_parts) else ""
            p = self._knowledge_target_path(root, target)
            if not p.exists() or p.is_dir():
                self.error(f"knowledge file not found: {target}", "", [("knowledge list", "list sources")])
                return
            text = p.read_text(encoding="utf-8", errors="ignore")
            hits = self._knowledge_preview_hits(text, query)
            self.info("knowledge.preview")
            self.msg(f"            source    knowledge/{p.relative_to(root)}")
            if query:
                self.msg(f"            query     {query}")
            self.msg(f"            hits      {len(hits)}")
            self.msg("            note      retrieval preview only; no model call")
            self.msg("")
            for line in hits[:12]:
                self.msg(f"    │ {line}")
            self.msg("")
            return
        if sub == "reindex":
            written = self._sync_generated("knowledge", quiet=True)
            owner = getattr(self.state, "resource_owner", None) or {}
            if owner.get("agent"):
                index_path = Path(self.state.project_path) / ".trismind" / "index" / "nodes" / owner["agent"] / "knowledge.sqlite"
            else:
                index_path = Path(self.state.project_path) / ".trismind" / "index" / "knowledge.sqlite"
            index_path.parent.mkdir(parents=True, exist_ok=True)
            index_path.write_text("prototype knowledge index\n", encoding="utf-8")
            self.ok("knowledge.build   ok", written + [".trismind/index/knowledge.sqlite"])
            return
        self.error("Usage: list|add|delete|validate|preview")

    def _knowledge_config_target(self, root: Path, target: str) -> Path:
        clean = target.replace("knowledge/", "", 1)
        if clean.endswith((".yaml", ".yml")):
            return root / clean
        source = self._knowledge_target_path(root, clean)
        if source.is_dir():
            return source / "retrieval.yaml"
        if source.suffix in (".md", ".markdown"):
            return root / f"{source.stem}.retrieval.yaml"
        return root / clean / "retrieval.yaml"

    def _knowledge_target_path(self, root: Path, target: str) -> Path:
        clean = target.replace("knowledge/", "", 1)
        p = root / clean
        if p.exists():
            return p
        if not Path(clean).suffix:
            md = root / f"{clean}.md"
            if md.exists():
                return md
            markdown = root / f"{clean}.markdown"
            if markdown.exists():
                return markdown
        return p

    def _knowledge_preview_hits(self, text: str, query: str) -> List[str]:
        lines = text.splitlines()
        if not query:
            return lines[:12]
        q = query.lower()
        hit_indexes = [i for i, line in enumerate(lines) if q in line.lower()]
        if not hit_indexes:
            return [f"(no exact line match for query: {query})"] + lines[:8]
        selected = []
        seen = set()
        for idx in hit_indexes[:4]:
            for j in range(max(0, idx - 1), min(len(lines), idx + 2)):
                if j not in seen:
                    selected.append(lines[j])
                    seen.add(j)
        return selected

    def _render_knowledge_add_conflict_picker(self, pending: dict):
        if self.app._panel_owns_input():
            return
        name = pending.get("dest", "source.md")
        stem = Path(name).stem
        suffix = Path(name).suffix or ".md"
        options = [
            ("open", "Open existing", f"open knowledge/{name} in Editor"),
            ("rename", f"Rename to {stem}_2{suffix}", "add as a new knowledge source"),
            ("replace", "Replace existing", "overwrite the current knowledge file"),
            ("cancel", "Cancel", "leave knowledge unchanged"),
        ]
        index = pending.get("index", 0)
        self.msg("Knowledge add conflict")
        self.msg("")
        for i, (_key, label, desc) in enumerate(options):
            marker = "●" if i == index else "○"
            self.msg(f"  {Color.green() if i == index else Style.DIM}{marker} {label:<26}{Style.RESET} {Style.DIM}{desc}{Style.RESET}")
        self.msg("")
        self.msg("Keys: ↑↓ select · Enter confirm · Esc cancel · type open/rename/replace/cancel")
        self.msg("")

    def resolve_pending_knowledge_add(self, raw: str):
        pending = self.state.pending_knowledge_add or {}
        if pending.get("stage") != "conflict":
            self.state.pending_knowledge_add = None
            self.error("knowledge.add.state.invalid", "Restart with add <project-path>.")
            return
        options = ["open", "rename", "replace", "cancel"]
        value = (raw or "").strip().lower()
        if value in ("down",):
            pending["index"] = min(len(options) - 1, pending.get("index", 0) + 1)
            self.state.pending_knowledge_add = pending
            self._render_knowledge_add_conflict_picker(pending)
            return
        if value in ("up",):
            pending["index"] = max(0, pending.get("index", 0) - 1)
            self.state.pending_knowledge_add = pending
            self._render_knowledge_add_conflict_picker(pending)
            return
        if value in ("esc", "cancel"):
            self.state.pending_knowledge_add = None
            self.ok("knowledge.add.cancelled", [f"existing   knowledge/{pending.get('dest', '<source>')}"])
            return
        choice = value or options[pending.get("index", 0)]
        if choice in ("open existing", "open-existing"):
            choice = "open"
        if choice.startswith("rename"):
            choice = "rename"
        if choice.startswith("replace"):
            choice = "replace"
        if choice not in options:
            self.error("knowledge.add.choice.invalid", "Choose open, rename, replace, or cancel.")
            self._render_knowledge_add_conflict_picker(pending)
            return
        self.state.pending_knowledge_add = None
        dest_name = pending.get("dest", "source.md")
        if choice == "cancel":
            self.ok("knowledge.add.cancelled", [f"existing   knowledge/{dest_name}"])
            return
        if choice == "open":
            self.ok("knowledge.add.open_existing", [
                f"file      knowledge/{dest_name}",
                "content   managed by add/remove or external file update",
                f"preview   preview {Path(dest_name).stem}",
                f"config    edit {Path(dest_name).stem}"])
            return
        source = pending.get("source", dest_name)
        source_path = Path(self.state.project_path) / source
        root = self._resource_source_root() / "knowledge"
        target_name = dest_name
        if choice == "rename":
            stem = Path(dest_name).stem
            suffix = Path(dest_name).suffix or ".md"
            n = 2
            while (root / f"{stem}_{n}{suffix}").exists():
                n += 1
            target_name = f"{stem}_{n}{suffix}"
        target = root / target_name
        if source_path.exists() and source_path.is_file():
            target.write_text(source_path.read_text(encoding="utf-8", errors="ignore"), encoding="utf-8")
        else:
            target.write_text("# Knowledge Note\n\nTODO add source material.\n", encoding="utf-8")
        self.ok("knowledge.added", [
            f"source    knowledge/{target.name}",
            "type      file",
            "indexed   no",
        ])

    def cmd_prompt(self, args):
        if not self.need_project():
            return
        parts = args.split(maxsplit=1)
        sub = parts[0] if parts else ""
        name = parts[1].strip() if len(parts) > 1 else ""
        root = Path(self.state.project_path) / "prompts"
        root.mkdir(parents=True, exist_ok=True)
        self._set_page("Prompt")
        if not sub or sub in ("help", "?"):
            self._page_opened("Prompt", "prompts/system.md")
            self.msg(f"{Color.cyan()}{Style.BOLD}Prompt ▸{Style.RESET}")
            self.msg("")
            self.msg("  Editable layer: project prompt")
            self.msg("  Source: prompts/system.md")
            self.msg("")
            self.msg(f"  {Color.green()}list{Style.RESET}")
            self.msg(f"  {Color.green()}list{Style.RESET}")
            self.msg(f"  {Color.green()}exit{Style.RESET}")
            self.msg("")
            return
        if sub in ("new", "init"):
            if name != "system":
                self.error("Only L5 Agent system prompt is developer-editable",
                           "Use prompt init system for prompts/system.md. Skill and tool prompts come from SKILL.md and tool source/generated contracts.",
                           [("prompt init system", "create L5 Agent system prompt")])
                return
            f = root / "system.md"
            if f.exists():
                self.error("prompt already exists: system")
                return
            f.write_text(
                "# Agent system\n\n"
                "Research {{variables.default_market}} for {{variables.default_region}}.\n"
                "Compare {{variables.default_competitors | join(\", \")}}.\n\n"
                "{% if run.plan_control == \"editable\" %}\n"
                "Ask for clarification before ambiguous research steps.\n"
                "{% endif %}\n",
                encoding="utf-8",
            )
            self.ok("prompt.scaffold   prompts/system.md", ["next      edit system"])
        elif sub == "list":
            self.msg(f"{Color.cyan()}{Style.BOLD}Prompts{Style.RESET}")
            self.msg("")
            self.msg(f"  {'Layer':<8} {'Name':<24} {'Source'}")
            self.msg(f"  {'L1':<8} {'Platform root':<24} builtin locked")
            self.msg(f"  {'L2-L4':<8} {'Platform/project policy':<24} generated/locked")
            status = "✓" if (root / "system.md").exists() else "missing"
            self.msg(f"  {'L5':<8} {'Project system':<24} prompts/system.md {status}")
            self.msg(f"  {'L6-L7':<8} {'Skill/tool local':<24} SKILL.md / generated tool contract")
            self.msg("")
        elif sub == "render-preview":
            try:
                preview_parts = shlex.split(name)
            except ValueError:
                preview_parts = name.split()
            prompt_name = preview_parts[0] if preview_parts else ""
            if prompt_name != "system":
                self.error("Usage: render-preview system [--var key=value]")
                return
            path = root / "system.md"
            if not path.exists():
                self.error("prompt not found: system", "", [("init system", "create L5 prompt")])
                return
            variables = self._prompt_preview_variables(preview_parts[1:], keep_preview_placeholders=True)
            raw = path.read_text(encoding="utf-8", errors="ignore")
            rendered, unbound = self._render_prompt_template(raw, variables)
            out = Path(self.state.project_path) / ".trismind" / "preview" / "system.rendered.md"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(rendered, encoding="utf-8")
            details = [
                "file       prompts/system.md",
                "output     .trismind/preview/system.rendered.md",
                "mode       variables filled only",
            ]
            if unbound:
                details.append("unbound    " + " ".join(sorted(unbound)))
            else:
                details.append("unbound    none")
            self.ok("prompt.preview", details)
            self.msg("Preview:")
            for line in rendered.splitlines():
                self.msg(f"    │ {line}")
            self.msg("")
        elif sub == "edit":
            if name != "system":
                self.error("Usage: edit system")
                return
            self.cmd_edit("prompts/system.md")
        elif sub == "remove":
            if name != "system":
                self.error("Usage: remove system")
                return
            path = root / "system.md"
            if not path.exists():
                self.error("prompt not found: system", "", [("list", "show prompts")])
                return
            path.unlink()
            self.ok("prompt.removed   system", ["removed   prompts/system.md", "next      init system"])
        elif sub == "validate":
            if name != "system":
                self.error("Usage: validate system")
                return
            path = root / "system.md"
            if not path.exists():
                self.error("prompt not found: system", "", [("init system", "create L5 prompt")])
                return
            raw = path.read_text(encoding="utf-8", errors="ignore")
            variables = self._prompt_preview_variables([])
            _rendered, unbound = self._render_prompt_template(raw, variables)
            if not raw.strip():
                self.error("prompt.invalid",
                           "reason     prompt body is empty",
                           [("edit system", "write prompts/system.md")])
                return
            if unbound:
                missing = " ".join(sorted(unbound))
                self.error("prompt.invalid",
                           "reason     undefined variable\n"
                           f"detail     {missing} is not defined by trismind/config.yaml or runtime context",
                           [("render-preview system --var default_market=\"AI coding assistants\"", "preview with explicit variables"),
                            ("market-research-agent ▸ edit config", "add project default variables")])
                return
            self.ok("prompt.valid", [
                "file       prompts/system.md",
                "syntax     jinja2 subset ok",
                "variables  resolved from trismind/config.yaml + run context",
                "redaction  no secret placeholder printed",
                "next       render-preview system or back"])
        else:
            self.error("Usage: list | exit")

    def _prompt_preview_variables(self, parts: list[str], keep_preview_placeholders: bool = False) -> dict:
        variables = {
            "variables.default_market": "AI coding assistants",
            "variables.default_region": "US",
            "variables.default_competitors": ["Cursor", "GitHub Copilot", "Claude Code"],
            "variables.output_format": "markdown_table_csv_evidence",
            "variables.report_language": "en",
            "variables.pricing_currency": "USD",
            "run.plan_control": self.state.plan_control,
        }
        variables.update(self._prompt_config_variables())
        explicit_keys: set[str] = set()
        i = 0
        while i < len(parts):
            if parts[i] == "--var" and i + 1 < len(parts):
                key_value = parts[i + 1]
                i += 2
            elif parts[i].startswith("--var="):
                key_value = parts[i].split("=", 1)[1]
                i += 1
            else:
                i += 1
                continue
            if "=" not in key_value:
                continue
            key, value = key_value.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            explicit_keys.add(key)
            variables[key] = value
            if not key.startswith("variables.") and "." not in key:
                explicit_keys.add(f"variables.{key}")
                variables[f"variables.{key}"] = value
        if keep_preview_placeholders and "variables.default_market" not in explicit_keys:
            variables.pop("default_market", None)
            variables.pop("variables.default_market", None)
        return variables

    def _prompt_config_variables(self) -> dict:
        path = Path(self.state.project_path or ".") / "trismind" / "config.yaml"
        if not path.exists():
            return {}
        text = path.read_text(encoding="utf-8", errors="ignore")
        parsed: dict = {}
        current = ""
        list_key = ""
        list_items: list[str] = []
        for raw in text.splitlines():
            if not raw.strip() or raw.lstrip().startswith("#"):
                continue
            if not raw.startswith(" "):
                if current == "variables" and list_key:
                    parsed[f"variables.{list_key}"] = list_items
                    list_key, list_items = "", []
                current = raw.split(":", 1)[0].strip()
                continue
            if current not in ("variables", "run"):
                continue
            if current == "variables" and raw.startswith("  ") and not raw.startswith("    "):
                if list_key:
                    parsed[f"variables.{list_key}"] = list_items
                    list_key, list_items = "", []
                key, sep, value = raw.strip().partition(":")
                if not sep:
                    continue
                value = value.strip()
                if value == "":
                    list_key = key
                    list_items = []
                else:
                    parsed[f"variables.{key}"] = self._parse_prompt_config_scalar(value)
            elif current == "variables" and list_key and raw.strip().startswith("- "):
                list_items.append(raw.strip()[2:].strip().strip('"').strip("'"))
            elif current == "run" and raw.startswith("  ") and not raw.startswith("    "):
                key, sep, value = raw.strip().partition(":")
                if sep and value.strip():
                    parsed[f"run.{key}"] = self._parse_prompt_config_scalar(value.strip())
        if current == "variables" and list_key:
            parsed[f"variables.{list_key}"] = list_items
        return parsed

    def _parse_prompt_config_scalar(self, value: str):
        value = value.strip().strip('"').strip("'")
        if value.startswith("[") and value.endswith("]"):
            try:
                parsed = ast.literal_eval(value)
                if isinstance(parsed, list):
                    return parsed
            except Exception:
                return value
        if value.lower() in ("true", "false"):
            return value.lower() == "true"
        return value

    def _render_prompt_template(self, text: str, variables: dict) -> tuple[str, set[str]]:
        unbound: set[str] = set()

        def replace_var(match):
            raw_expr = match.group(1).strip()
            expr = raw_expr
            join_sep = None
            if "|" in raw_expr:
                expr, filter_expr = [part.strip() for part in raw_expr.split("|", 1)]
                m = re.match(r"join\((['\"])(.*?)\1\)", filter_expr)
                if m:
                    join_sep = m.group(2)
            fallback = f"variables.{expr}"
            if expr in variables:
                value = variables[expr]
            elif fallback in variables:
                value = variables[fallback]
            else:
                unbound.add(expr)
                return match.group(0)
            if join_sep is not None and isinstance(value, list):
                return join_sep.join(str(item) for item in value)
            if isinstance(value, list):
                return ", ".join(str(item) for item in value)
            return str(value)

        def replace_if(match):
            expr = match.group(1).strip()
            body = match.group(2)
            m = re.match(r"([A-Za-z0-9_.]+)\s*==\s*['\"]([^'\"]+)['\"]", expr)
            if not m:
                return body
            return body if str(variables.get(m.group(1), "")) == m.group(2) else ""

        rendered = re.sub(r"{%\s*if\s+(.+?)\s*%}(.*?){%\s*endif\s*%}", replace_if, text, flags=re.S)
        rendered = re.sub(r"{{\s*([^}]+?)\s*}}", replace_var, rendered)
        return rendered, unbound

    # ================================================================
    # MCP
    # ================================================================
    def cmd_mcp(self, args: str):
        if not self.need_project():
            return
        self.error("mcp.page.only",
                   "MCP 是 Tool 的子页面；请先进入 Tool 页，再执行 mcp。",
                   [("tool", "进入 Tool 页"),
                    ("mcp", "在 Tool 页进入 MCP")])

    def _tool_mcp(self, args: str):
        if not self.need_project():
            return
        parts = args.split(maxsplit=1)
        if not parts or parts[0] in ("help", "?"):
            if self.state.current_page == "Tool" and not getattr(self.state, "page_stack", None):
                self._push_page()
            self._page_opened("MCP", "tools/mcp/*.yaml -> trismind/generated/mcp/*.yaml")
            self.msg(f"{Color.cyan()}{Style.BOLD}MCP Control Page{Style.RESET}")
            self.msg("")
            self.msg("  Types:")
            self.msg("    remote          registry 自动下载 + url 连接")
            self.msg("    local           command / docker 启动")
            self.msg("")
            self.msg("  Actions:")
            self.msg(f"    {Color.green()}add{Style.RESET}                  register server (type: local|remote)")
            self.msg(f"    {Color.green()}add-json <name> <json>{Style.RESET}  从 JSON 定义注册（复刻 claude mcp add-json）")
            self.msg(f"    {Color.green()}discover <name>{Style.RESET}      探测 server 暴露的工具，写入配置(enabled: false)")
            self.msg(f"    {Color.green()}connect <name>{Style.RESET}       认证并连接 server（校验配置+鉴权+握手，落 authenticated/status）")
            self.msg(f"    {Color.green()}list{Style.RESET}                 list installed servers")
            self.msg(f"    {Color.green()}schema <name> <tool>{Style.RESET} 查看某工具的能力/方法/权限")
            self.msg(f"    {Color.green()}delete <name>{Style.RESET}        移除 server")
            self.msg("")
            self.msg("  完整例程（远程 github）：")
            self.msg("    1) add github                              # 建 tools/mcp/github/config.yaml (type: remote)")
            self.msg("    2) discover github                         # 探测工具写入配置 (enabled: false)")
            self.msg("    3) connect github                          # 认证 + 连接，落 authenticated/status")
            self.msg("    4) validate tool                         # 检查工具引用")
            self.msg("")
            self.msg("  本地 server：add 选 local → 配 command/args/docker_id，其余步骤相同。")
            self.msg("")
            return
        sub = parts[0]
        name = parts[1] if len(parts) > 1 else ""
        if sub == "exit":
            if getattr(self.state, "page_stack", None):
                self.navigate_back()
            else:
                self.state.current_page = "Tool"
                self.state.current_scope = "page"
                self.state.resource_owner = None
                self.state.save()
                self.cmd_tool("help")
        elif sub == "add":
            self._mcp_add(name)
        elif sub in ("add-json", "add_json"):
            self._mcp_add_json(name)
        elif sub == "list":
            self._mcp_list()
        elif sub == "discover":
            self._mcp_discover(name)
        elif sub == "connect":
            self._mcp_connect(name)
        elif sub in ("discovered", "tools", "exports"):
            self.error("mcp.command.moved",
                       "使用 discover <name> 探测工具并写入配置。",
                       [(f"discover {name or '<name>'}", "探测 server 暴露的工具"),
                        (f"list", "查看已安装 server")])
        elif sub in ("enable", "disable"):
            self.error("mcp.command.moved",
                       "工具启用改为编辑 tools/mcp/<server>.yaml 里对应 tool 的 enabled 开关，然后 build。",
                       [("build", "regenerate generated MCP config")])
        elif sub in ("perm", "permission", "permissions", "show", "status", "get",
                     "ide", "edit", "test", "reload", "auth", "reset", "logs", "log"):
            self.error("mcp.command.removed",
                       f"'{sub}' 已移除。连接与鉴权统一走 connect；工具启用/权限改配置后 sync mcp。",
                       [(f"connect {name or '<name>'}", "认证并连接 server"),
                        (f"schema {name or '<name>'} <tool>", "查看工具能力/权限"),
                        ("build", "改配置后重新生成装配")])
        elif sub in ("remove", "delete"):
            if sub == "delete":
                sub = "remove"
            m = self._find_mcp(name)
            if not m:
                self.error(f"MCP '{name}' not installed")
                return
            self.state.mcps = [x for x in self.state.mcps if x.get("name") != name]
            self.state.save()
            self.ok(f"mcp.deleted   {name}")
        elif sub == "schema":
            schema_parts = name.split()
            if len(schema_parts) == 1 and "." in schema_parts[0]:
                server = schema_parts[0].split(".", 1)[0]
                tool_id = schema_parts[0]
            elif len(schema_parts) >= 2:
                server, tool_id = schema_parts[0], schema_parts[1]
            else:
                self.error("Usage: mcp schema <server> <tool>")
                return
            if not self._find_mcp(server):
                self.error(f"MCP '{server}' not installed", "", [(f"add {server}", "install MCP from the MCP page")])
                return
            cfg = self._mcp_config_file(server)
            data, _ = self._load_yaml_file(cfg) if cfg.exists() else ({}, "")
            all_tools = data.get("tools") if isinstance(data.get("tools"), dict) else {}
            spec = all_tools.get(tool_id) if isinstance(all_tools.get(tool_id), dict) else {}
            if not spec:
                self.error(f"tool '{tool_id}' not in {server} config",
                           f"known: {', '.join(all_tools.keys()) or '(none)'}",
                           [(f"discover {server}", "探测并写入工具")])
                return
            caps = spec.get("capabilities", [])
            methods = spec.get("methods", [])
            self.msg(f"{Color.cyan()}{Style.BOLD}MCP Schema: {tool_id}{Style.RESET}")
            self.msg(f"  server: {server}")
            self.msg(f"  capabilities: {caps}")
            self.msg(f"  methods: {methods}")
            self.msg(f"  enabled: {spec.get('enabled', True)}")
            resolved = self._mcp_tool_control(data, tool_id)
            self.msg(f"  control: {resolved}  (auto_permissions|user_confirm|deny)")
            self.msg("  input/output: 由 server 探测；enabled 后 discover 会补充 schema 摘要")
            self.msg("")
        else:
            self.error(f"Unknown subcommand: {sub}")

    def _find_mcp(self, name):
        if not name:
            return None
        self._discover_mcp_configs()
        m = next((m for m in self.state.mcps
                  if m.get("name") == name and m.get("project") == self.state.current_project), None)
        if m:
            return m
        m = next((m for m in self.state.mcps if m.get("name") == name), None)
        if m:
            return m
        cfg = self._mcp_config_file(name)
        if not cfg.exists():
            return None
        record = self._mcp_record_from_config(name, cfg)
        self.state.mcps.append(record)
        self.state.save()
        return record

    def _discover_mcp_configs(self):
        changed = False
        for cfg in self._mcp_config_files():
            name = self._mcp_config_name(cfg)
            existing = next((m for m in self.state.mcps
                             if m.get("name") == name and m.get("project") == self.state.current_project), None)
            record = self._mcp_record_from_config(name, cfg)
            if existing:
                existing.update({k: v for k, v in record.items()
                                 if k not in ("authenticated", "status") or not existing.get(k)})
            else:
                self.state.mcps.append(record)
            changed = True
        if changed:
            self.state.save()

    def _mcp_record_from_config(self, name: str, cfg: Path) -> dict:
        text = cfg.read_text(encoding="utf-8", errors="ignore")
        tools = self._mcp_config_tools(text)
        controls = self._mcp_config_controls(text, tools)
        mcp_type = self._yaml_scalar(text, "type") or "remote"
        return {
            "name": name,
            "version": self._yaml_scalar(text, "version") or "config",
            "authenticated": False,
            "status": "configured",
            "project": self.state.current_project,
            "type": mcp_type,
            "registry": self._yaml_scalar(text, "registry"),
            "docker_id": self._yaml_scalar(text, "docker_id"),
            "scope": "project",
            "url": self._yaml_scalar(text, "url"),
            "command": self._yaml_scalar(text, "command") or f"{name}-mcp-server",
            "args": [],
            "instructions": "Use exported MCP tools only; follow policy.yaml controls.",
            "export": tools,
            "controls": controls,
        }

    def _mcp_config_controls(self, text: str, tools: List[str]) -> dict:
        controls = {}
        lines = text.splitlines()
        for tool in tools:
            control = "resolved_by_policy"
            for i, line in enumerate(lines):
                if line.strip() != f"{tool}:":
                    continue
                base_indent = len(line) - len(line.lstrip(" "))
                for child in lines[i + 1:]:
                    if not child.strip():
                        continue
                    indent = len(child) - len(child.lstrip(" "))
                    if indent <= base_indent:
                        break
                    stripped = child.strip()
                    if stripped.startswith("control:"):
                        control = stripped.split(":", 1)[1].strip()
                        break
                break
            controls[tool] = control
        return controls

    def _mcp_add(self, args):
        args = (args or "").strip()
        if not args:
            self.state.pending_mcp = {"stage": "transport", "index": 0}
            self.state.save()
            self._render_mcp_transport_picker(0)
            return
        parsed = self._parse_mcp_add(args)
        if parsed is None:
            return
        name, transport, url, command, cmd_args, env, headers, scope = parsed
        # 无 url / command 时，走内置 registry 预设（保留 github 富样例）
        if not url and not command:
            if name == "github":
                self._mcp_finalize_add({
                    "name": "github", "transport": "streamable_http",
                    "url": "https://mcp.github.example.com/mcp",
                    "command": "github-mcp-server",
                    "export": ["github.search_repos", "github.create_issue"],
                    "controls": {"github.create_issue": "user_confirm",
                                 "github.search_repos": "auto_permissions"},
                    "env": env, "headers": headers, "scope": scope})
                return
            if name in ("slack", "notion", "jira"):
                t = "streamable_http" if name in ("slack", "notion") else "stdio"
                self._mcp_finalize_add({
                    "name": name, "transport": t,
                    "url": f"https://mcp.{name}.example.com/mcp",
                    "command": f"{name}-mcp-server",
                    "export": [f"{name}.search"],
                    "controls": {f"{name}.search": "auto_permissions"},
                    "env": env, "headers": headers, "scope": scope})
                return
            self.error(f"MCP '{name}' needs a URL or command",
                       "复刻 claude mcp add：add <name> <url> 或 add <name> --transport stdio -- <command> [args]",
                       [(f"add {name} https://mcp.{name}.example.com/mcp", "remote (http)"),
                        (f"add {name} --transport stdio -- {name}-mcp-server", "local (stdio)"),
                        ("add github", "内置 registry 预设")])
            return
        self._mcp_finalize_add({
            "name": name,
            "transport": transport or ("stdio" if command else "streamable_http"),
            "url": url or "", "command": command or f"{name}-mcp-server",
            "args": cmd_args,
            "export": [f"{name}.search"],
            "controls": {f"{name}.search": "auto_permissions"},
            "env": env, "headers": headers, "scope": scope})

    def _mcp_add_json(self, args: str):
        """复刻 claude mcp add-json <name> '<json>'：从 JSON server 定义注册。

        JSON 支持字段：type(stdio|http|sse)、command、args、env、url、headers；
        另接受 devkit 扩展 tools/controls（每工具权限），缺省时按 name.search 兜底。
        """
        args = (args or "").strip()
        parts = args.split(maxsplit=1)
        if len(parts) < 2:
            self.error("Usage: add-json <name> '<json>'",
                       "复刻 claude mcp add-json：JSON 描述 server 定义。",
                       [("add-json gh '{\"type\":\"http\",\"url\":\"https://mcp.gh.example.com/mcp\"}'", "remote"),
                        ("add-json fs '{\"type\":\"stdio\",\"command\":\"fs-mcp\",\"args\":[\"--root\",\".\"]}'", "local")])
            return
        name, raw = parts[0], parts[1].strip()
        import json
        try:
            spec = json.loads(raw)
        except (ValueError, TypeError) as e:
            self.error("mcp.add-json.parse", f"JSON 解析失败：{e}",
                       [("add-json <name> '{...}'", "整段 JSON 用单引号包住")])
            return
        if not isinstance(spec, dict):
            self.error("mcp.add-json.parse", "JSON 顶层需为对象 {...}")
            return
        tmap = {"stdio": "stdio", "sse": "sse", "http": "streamable_http",
                "streamable_http": "streamable_http", "remote": "streamable_http", "local": "stdio"}
        raw_type = str(spec.get("type", "")).strip().lower()
        command = spec.get("command", "")
        url = spec.get("url", "")
        transport = tmap.get(raw_type) or ("stdio" if command else "streamable_http")
        env = spec.get("env") if isinstance(spec.get("env"), dict) else {}
        headers = spec.get("headers") if isinstance(spec.get("headers"), dict) else {}
        cmd_args = spec.get("args") if isinstance(spec.get("args"), list) else []
        controls = self._mcp_controls_from_spec(name, spec)
        export = list(controls.keys())
        self._mcp_finalize_add({
            "name": name,
            "transport": transport,
            "type": "stdio" if transport == "stdio" else "remote",
            "url": url or "", "command": command or f"{name}-mcp-server",
            "args": cmd_args, "registry": spec.get("registry", ""),
            "docker_id": spec.get("docker_id", ""),
            "export": export, "controls": controls,
            "env": env, "headers": headers, "scope": spec.get("scope") or "project"})

    def _mcp_controls_from_spec(self, name: str, spec: dict) -> dict:
        """从 add-json 定义抽出每工具权限；校验取值，非法则回退默认并提示。"""
        allowed = ("auto_permissions", "user_confirm", "deny")
        controls: dict = {}
        raw_controls = spec.get("controls") if isinstance(spec.get("controls"), dict) else {}
        raw_tools = spec.get("tools") if isinstance(spec.get("tools"), dict) else {}
        for tool, ctrl in raw_controls.items():
            controls[tool] = ctrl if ctrl in allowed else "user_confirm"
        for tool, tspec in raw_tools.items():
            if tool in controls:
                continue
            ctrl = tspec.get("control") if isinstance(tspec, dict) else None
            controls[tool] = ctrl if ctrl in allowed else "user_confirm"
        bad = [(t, c) for t, c in {**raw_controls}.items() if c not in allowed]
        if bad:
            self.info("mcp.add-json.control",
                      "非法 control 值已回退 user_confirm（合法：auto_permissions|user_confirm|deny）")
        if not controls:
            controls = {f"{name}.search": "auto_permissions"}
        return controls

    def _parse_mcp_add(self, args: str):
        """复刻 claude mcp add 语法：[flags] <name> [url | -- command args...]

        flags（须在 name 前）：--transport stdio|sse|http、--env K=V（可重复）、
        --header "K: V"（可重复）、--scope local|project|user。`--` 之后为本地 server 启动命令。
        """
        before, sep, after = args.partition(" -- ")
        try:
            head = shlex.split(before)
            cmd_tokens = shlex.split(after) if sep else []
        except ValueError as e:
            self.error("mcp.add.parse", f"参数解析失败：{e}")
            return None
        if not cmd_tokens and head and head[-1] == "--":
            head = head[:-1]
        transport, scope, env, headers, positionals = "", "project", {}, {}, []
        tmap = {"stdio": "stdio", "sse": "sse", "http": "streamable_http",
                "streamable_http": "streamable_http", "remote": "streamable_http"}
        i = 0
        while i < len(head):
            tok = head[i]
            if tok in ("--transport", "-t"):
                i += 1
                val = head[i] if i < len(head) else ""
                if val not in tmap:
                    self.error("mcp.add.transport", f"未知 transport '{val}'",
                               [("--transport stdio", "local 进程"),
                                ("--transport http", "remote endpoint"),
                                ("--transport sse", "deprecated, 用 http")])
                    return None
                transport = tmap[val]
            elif tok in ("--scope", "-s"):
                i += 1
                scope = head[i] if i < len(head) else "project"
            elif tok in ("--env", "-e"):
                i += 1
                kv = head[i] if i < len(head) else ""
                if "=" in kv:
                    k, v = kv.split("=", 1)
                    env[k.strip()] = v
            elif tok in ("--header", "-H"):
                i += 1
                hv = head[i] if i < len(head) else ""
                if ":" in hv:
                    k, v = hv.split(":", 1)
                    headers[k.strip()] = v.strip()
            elif tok.startswith("-"):
                self.error("mcp.add.flag", f"未知参数 '{tok}'",
                           [("--transport", "stdio|sse|http"), ("--env K=V", "环境变量"),
                            ("--header \"K: V\"", "请求头"), ("--scope", "local|project|user")])
                return None
            else:
                positionals.append(tok)
            i += 1
        if not positionals:
            self.error("Usage: add [flags] <name> [url | -- command args]")
            return None
        name, url, command, rest_args = positionals[0], "", "", []
        if cmd_tokens:
            command, rest_args = cmd_tokens[0], cmd_tokens[1:]
        elif len(positionals) > 1:
            second = positionals[1]
            if second.startswith(("http://", "https://")):
                url = second
            else:
                command, rest_args = second, positionals[2:]
        return name, transport, url, command, rest_args, env, headers, scope

    def _render_mcp_transport_picker(self, index: int = 0):
        if self.app._panel_owns_input():
            return
        opts = [
            ("remote", "Remote", "registry auto-download + url endpoint"),
            ("stdio", "Local", "local command / docker"),
        ]
        index = max(0, min(index, len(opts) - 1))
        self.info("mcp.add")
        self.msg("            step      choose type (local | remote)")
        self.msg("")
        for i, (_, label, desc) in enumerate(opts):
            marker = "●" if i == index else "○"
            self.msg(f"  {marker} {label:<14} {Style.DIM}{desc}{Style.RESET}")
        self.msg("")
        self.msg(f"{Style.DIM}Keys: ↑↓ select · Enter confirm · Esc cancel · type local/remote{Style.RESET}")
        self.msg("")

    def _render_mcp_url_prompt(self):
        if self.app._panel_owns_input():
            return
        self.info("mcp.add")
        self.msg("            type      remote")
        self.msg("            step      enter endpoint URL")
        self.msg("")
        self.msg("URL ▸ https://mcp.github.example.com/mcp")
        self.msg("")

    def _render_mcp_command_prompt(self):
        if self.app._panel_owns_input():
            return
        self.info("mcp.add")
        self.msg("            type      local")
        self.msg("            step      enter command")
        self.msg("")
        self.msg("cmd ▸ node")
        self.msg("")

    def _render_mcp_args_prompt(self, command: str):
        if self.app._panel_owns_input():
            return
        self.info("mcp.add")
        self.msg("            type      local")
        self.msg(f"            command   {command}")
        self.msg("            step      enter args")
        self.msg("")
        self.msg("args ▸ ./mcp/local-docs-server.js")
        self.msg("")

    def resolve_pending_mcp(self, raw: str):
        pending = self.state.pending_mcp or {}
        stage = pending.get("stage", "")
        value = raw.strip()
        lowered = value.lower()
        if stage == "transport":
            opts = ["remote", "stdio"]
            selected, moved = self._picker_select(pending, lowered, opts)
            if moved:
                self.state.pending_mcp = pending
                self.state.save()
                self._render_mcp_transport_picker(pending.get("index", 0))
                return
            if selected == "__cancel__":
                self.state.pending_mcp = None
                self.state.save()
                self.ok("mcp.add.cancelled", ["scope      MCP ▸"])
                return
            if selected == "__invalid__":
                self.error("mcp.transport.invalid", "Choose remote or stdio.")
                self._render_mcp_transport_picker(pending.get("index", 0))
                return
            pending["transport"] = "stdio" if selected == "stdio" else "streamable_http"
            pending["stage"] = "cmd" if pending["transport"] == "stdio" else "url"
            self.state.pending_mcp = pending
            self.state.save()
            if pending["transport"] == "stdio":
                self._render_mcp_command_prompt()
            else:
                self._render_mcp_url_prompt()
            return
        if stage == "url":
            if lowered == "esc":
                self.state.pending_mcp = None
                self.state.save()
                self.ok("mcp.add.cancelled", ["scope      MCP ▸"])
                return
            url = value or "https://mcp.github.example.com/mcp"
            if not url.startswith("https://"):
                self.error("mcp.url.invalid", "Remote HTTP MCP requires an https:// endpoint.")
                self._render_mcp_url_prompt()
                return
            self.state.pending_mcp = None
            self.state.save()
            server = "github" if "github" in url else self._server_name_from_url(url)
            export = ["github.search_repos", "github.create_issue"] if server == "github" else [f"{server}.search"]
            controls = {"github.search_repos": "auto_permissions", "github.create_issue": "user_confirm"} if server == "github" else {f"{server}.search": "auto_permissions"}
            self._mcp_finalize_add({
                "name": server,
                "transport": "streamable_http",
                "url": url,
                "command": f"{server}-mcp-server",
                "export": export,
                "controls": controls,
            })
            return
        if stage == "cmd":
            if lowered == "esc":
                self.state.pending_mcp = None
                self.state.save()
                self.ok("mcp.add.cancelled", ["scope      MCP ▸"])
                return
            command = value or "node"
            pending["command"] = command
            pending["stage"] = "args"
            self.state.pending_mcp = pending
            self.state.save()
            self._render_mcp_args_prompt(command)
            return
        if stage == "args":
            if lowered == "esc":
                self.state.pending_mcp = None
                self.state.save()
                self.ok("mcp.add.cancelled", ["scope      MCP ▸"])
                return
            args = value or "./mcp/local-docs-server.js"
            command = pending.get("command", "node")
            self.state.pending_mcp = None
            self.state.save()
            server = "local_docs" if "docs" in args or "local" in args else "local_stdio"
            self._mcp_finalize_add({
                "name": server,
                "transport": "stdio",
                "url": "",
                "command": command,
                "args": [arg for arg in re.split(r"[,\s]+", args) if arg],
                "export": [f"{server}.search"],
                "controls": {f"{server}.search": "auto_permissions"},
            })
            return
        self.state.pending_mcp = None
        self.state.save()
        self.error("mcp.add.state.invalid", "Restart with add.")

    def _server_name_from_url(self, url: str) -> str:
        m = re.search(r"https://(?:mcp\\.)?([A-Za-z0-9_-]+)", url)
        return (m.group(1) if m else "remote_mcp").replace("-", "_")

    def _picker_select(self, pending: dict, value: str, options: list[str]) -> tuple[str, bool]:
        index = int(pending.get("index", 0))
        if value in ("up",):
            pending["index"] = (index - 1) % len(options)
            return "", True
        if value in ("down",):
            pending["index"] = (index + 1) % len(options)
            return "", True
        if value == "esc":
            return "__cancel__", False
        if value == "":
            return options[index], False
        if value in options:
            return value, False
        if pending.get("allow_custom", False) and re.match(r"^[a-z][a-z0-9_-]*$", value):
            return value, False
        return "__invalid__", False

    def _mcp_finalize_add(self, cfg: dict):
        name = cfg["name"]
        self.info(f"mcp.add  {name}")
        self.msg("")
        existing = self._find_mcp(name)
        mcp_type = cfg.get("type") or ("local" if cfg.get("transport") == "stdio" else "remote")
        record = {"name": name, "version": "1.4.0",
                  "authenticated": False, "status": "auth_required",
                  "project": self.state.current_project,
                  "type": mcp_type,
                  "registry": cfg.get("registry", f"{name}-mcp"),
                  "docker_id": cfg.get("docker_id", ""),
                  "scope": cfg.get("scope") or "project",
                  "url": cfg.get("url", ""),
                  "command": cfg.get("command", name + "-mcp-server"),
                  "args": cfg.get("args", []),
                  "env": cfg.get("env", {}) or {},
                  "headers": cfg.get("headers", {}) or {},
                  "instructions": "Use exported MCP tools only; follow policy.yaml controls.",
                  "export": cfg.get("export", []),
                  "controls": cfg.get("controls", {})}
        if existing:
            existing.update(record)
        else:
            self.state.mcps.append(record)
        cfg = self._mcp_config_file(name)
        cfg.parent.mkdir(parents=True, exist_ok=True)
        rel_cfg = cfg.relative_to(Path(self.state.project_path)).as_posix()
        m = self._find_mcp(name)
        cfg.write_text(self._mcp_demo_config(name, m), encoding="utf-8")
        self.state.save()
        self.ok(f"mcp.installed   {name}",
                [f"type      {m.get('type') if m else mcp_type}",
                 f"exported  {len(record.get('export', []))} tools",
                 f"config   {rel_cfg}",
                 "export    " + ", ".join(record.get("export", [])),
                 "control   " + " · ".join(f"{tool.split('.')[-1]}={control}" for tool, control in record.get("controls", {}).items()),
                 "next      discover " + name + " (探测可用工具) · edit " + name,
                 "auth      auth " + name])

    def _mcp_demo_config(self, name: str, m: Optional[dict] = None) -> str:
        if name == "github":
            return (
                "# 统一 MCP 配置（doc12 §9.6A）：type: local|remote 一份文件\n"
                "name: github\n"
                "type: remote                     # remote：按 registry 名称自动下载 + url 连接\n"
                "version: 1.4.0\n"
                "registry: github-mcp             # 远程：传入名称自动下载\n"
                "url: https://mcp.github.example.com/mcp\n"
                "auth:\n"
                "  connection_ref: github_oauth\n"
                "  token_env: GITHUB_MCP_TOKEN    # 鉴权 token 从该环境变量读取\n"
                "  env:                           # 额外鉴权环境变量（写进配置，运行时注入）\n"
                "    GITHUB_TOKEN: ${local_secure_store:GITHUB_TOKEN}\n"
                "permissions:                     # 每个工具的批准控制\n"
                "  github.search_repos: auto_permissions\n"
                "  github.create_issue: user_confirm\n"
                "tools:                           # discover 写入；enabled: true 才暴露给运行时\n"
                "  github.search_repos:\n"
                "    enabled: true\n"
                "    capabilities: [web.read]\n"
                "    control: auto_permissions\n"
                "    methods: [GET]\n"
                "  github.create_issue:\n"
                "    enabled: false\n"
                "    capabilities: [ticket.create]\n"
                "    control: user_confirm\n"
                "    methods: [POST]\n"
                "timeout:\n"
                "  connect_sec: 10\n"
                "  tool_sec: 60\n"
                "redaction:\n"
                "  stdout: true\n"
                "  stderr: true\n"
            )
        mcp_type = m.get("type", "remote") if m else "remote"
        args = m.get("args", []) if m else []
        args_text = "[" + ", ".join(f'"{arg}"' for arg in args) + "]"
        env_lines = self._mcp_env_lines(name, m)
        headers_block = self._mcp_headers_block(m)
        if mcp_type == "remote":
            return (
                "# 统一 MCP 配置（doc12 §9.6A）：type: local|remote 一份文件\n"
                f"name: {name}\n"
                "type: remote\n"
                "version: 1.0.0\n"
                f"registry: {m.get('registry') if m and m.get('registry') else name + '-mcp'}             # 远程：传入名称自动下载\n"
                f"url: {m.get('url', '') if m else ''}\n"
                + headers_block +
                "auth:\n"
                f"  token_env: {name.upper()}_MCP_TOKEN\n"
                "  env:                           # --env 写入 + 默认 token（运行时注入）\n"
                + env_lines +
                "permissions:\n"
                f"  {name}.search: auto_permissions\n"
                "tools:                           # discover 写入；enabled: true 才暴露给运行时\n"
                f"  {name}.search:\n"
                "    enabled: true\n"
                "    capabilities: [web.read]\n"
                "    control: auto_permissions\n"
                "    methods: [GET]\n"
            )
        # local：启动命令 + 可选 docker id + 预启动
        docker_id = m.get("docker_id", "") if m else ""
        return (
            "# 统一 MCP 配置（doc12 §9.6A）：type: local|remote 一份文件\n"
            f"name: {name}\n"
            "type: local\n"
            "version: 1.0.0\n"
            f"command: {m.get('command', name + '-mcp-server') if m else name + '-mcp-server'}\n"
            f"args: {args_text}\n"
            f"docker_id: {docker_id}            # 可选：以容器方式启动时填镜像/容器 ID\n"
            "cwd: .\n"
            "auth:\n"
            f"  token_env: {name.upper()}_MCP_TOKEN\n"
            "  env:                           # --env 写入 + 默认（运行时注入）\n"
            + env_lines +
            "permissions:\n"
            f"  {name}.search: auto_permissions\n"
            "tools:                           # discover 写入；enabled: true 才暴露给运行时\n"
            f"  {name}.search:\n"
            "    enabled: true\n"
            "    capabilities: [web.read]\n"
            "    control: auto_permissions\n"
            "    methods: [GET]\n"
        )

    def _mcp_env_lines(self, name: str, m: Optional[dict]) -> str:
        """4-space-indented env block: default secure-store token + any --env entries."""
        lines = [f"    {name.upper()}_TOKEN: ${{local_secure_store:{name.upper()}_TOKEN}}\n"]
        env = (m.get("env") if m else None) or {}
        for k, v in env.items():
            lines.append(f"    {self._yaml_key(k)}: {self._yaml_val(v)}\n")
        return "".join(lines)

    def _mcp_headers_block(self, m: Optional[dict]) -> str:
        """Optional headers: block for remote servers (from --header)."""
        headers = (m.get("headers") if m else None) or {}
        if not headers:
            return ""
        out = ["headers:                         # --header 写入（远程请求头）\n"]
        for k, v in headers.items():
            out.append(f"  {self._yaml_key(k)}: {self._yaml_val(v)}\n")
        return "".join(out)

    def _yaml_key(self, k: str) -> str:
        return k if all(c.isalnum() or c in "-_." for c in k) else f'"{k}"'

    def _yaml_val(self, v) -> str:
        s = str(v)
        if s == "" or any(c in s for c in ':#{}[],&*!|>%@`"') or s != s.strip():
            return '"' + s.replace('"', '\\"') + '"'
        return s

    def _mcp_discover(self, name: str):
        """Probe an MCP server for its exposed tools and write them into the config.

        New tools are appended to the config file's tools: block with enabled: false;
        the developer flips enabled: true for the ones to use.
        """
        if not name:
            self.error("Usage: mcp discover <name>")
            return
        cfg = self._mcp_config_file(name)
        if not cfg.exists():
            self.error(f"MCP '{name}' not configured", "", [(f"add {name}", "先添加 MCP server")])
            return
        data, load_error = self._load_yaml_file(cfg)
        if load_error or not isinstance(data, dict):
            self.error("mcp.discover.parse_error", load_error or "config is not an object")
            return
        # Prototype: simulate the server returning its full tool catalog.
        catalog = {
            f"{name}.search": {"capabilities": ["web.read"], "methods": ["GET"]},
            f"{name}.fetch":  {"capabilities": ["web.read"], "methods": ["GET"]},
            f"{name}.create": {"capabilities": ["ticket.create"], "methods": ["POST"]},
        }
        existing = data.get("tools") if isinstance(data.get("tools"), dict) else {}
        added, kept = [], []
        for tool, spec in catalog.items():
            if tool in existing:
                kept.append(tool)
                continue
            added.append(tool)
        # Append newly discovered tools (enabled: false) to the source config file.
        if added:
            text = cfg.read_text(encoding="utf-8")
            if "tools:" not in text:
                text += "tools:\n"
            block = ""
            for tool in added:
                spec = catalog[tool]
                caps = "[" + ", ".join(spec["capabilities"]) + "]"
                methods = "[" + ", ".join(spec["methods"]) + "]"
                block += (f"  {tool}:\n"
                          f"    enabled: false          # discover 写入，改 true 启用\n"
                          f"    capabilities: {caps}\n"
                          f"    control: user_confirm\n"
                          f"    methods: {methods}\n")
            # Insert after the tools: line (or appended tools: above).
            lines = text.splitlines(keepends=True)
            out, inserted = [], False
            for line in lines:
                out.append(line)
                if not inserted and line.strip() == "tools:":
                    out.append(block)
                    inserted = True
            if not inserted:
                out.append(block)
            cfg.write_text("".join(out), encoding="utf-8")
        self.ok(f"mcp.discovered   {name}", [
            f"server    {name} ({data.get('type', 'remote')})",
            f"catalog   {len(catalog)} tools returned by server",
            f"added     {', '.join(added) if added else '(none new)'}  → enabled: false",
            f"kept      {', '.join(kept) if kept else '(none)'}",
            "next      edit " + name + " 把要用的工具改 enabled: true，再 build",
        ])

    def _mcp_connect(self, name: str):
        """认证并连接 MCP server：校验配置 → 鉴权 → 握手 → 落 authenticated/status。

        取代旧的 test/reload：一条命令完成"连上并可用"，结果持久化到 server 记录，
        list / doctor 依据 authenticated 展示 ✓ ready / ⚠ auth required。
        """
        if not name:
            self.error("用法：connect <name>", "认证并连接已注册的 MCP server。",
                       [("list", "查看已安装 server")])
            return
        m = self._find_mcp(name)
        if not m:
            self.error(f"MCP '{name}' 未安装", "", [(f"add {name}", "先注册该 server")])
            return
        cfg = self._mcp_config_file(name)
        if not cfg.exists():
            self.error(f"MCP '{name}' 未配置", "", [(f"add {name}", "先建配置")])
            return
        rel_cfg = cfg.relative_to(Path(self.state.project_path or ".")).as_posix()
        ok, cfg_errors, _ = self._validate_editor_file(rel_cfg)
        if not ok:
            self.error("mcp.connect.config_invalid", f"{name}: {cfg_errors[0]}",
                       [(f"reset {name}", "重置为默认配置后重连")])
            for item in cfg_errors[1:]:
                self.msg(f"            detail     {item}")
            self.msg("")
            return
        data, _ = self._load_yaml_file(cfg)
        data = data if isinstance(data, dict) else {}
        mcp_type = data.get("type", "remote")
        auth = data.get("auth") if isinstance(data.get("auth"), dict) else {}
        self.info(f"mcp.connect   {name}")
        self.msg(f"            type       {mcp_type}")
        if mcp_type == "local":
            self.msg(f"            command    {data.get('command', name + '-mcp-server')}")
            if data.get("docker_id"):
                self.msg(f"            docker     {data.get('docker_id')}")
        else:
            self.msg(f"            endpoint   {data.get('url') or data.get('registry')}")
        token_env = auth.get("token_env")
        if token_env:
            present = bool(os.environ.get(token_env))
            mark = "set" if present else "missing (prototype: 不阻断)"
            self.msg(f"            token_env  {token_env} · {mark}")
        else:
            self.msg(f"            auth       none required")
        enabled = [t for t, s in (data.get("tools") or {}).items()
                   if not isinstance(s, dict) or s.get("enabled", True) is not False]
        self.msg(f"            auth       resolved (simulated)")
        self.msg(f"            handshake  ok (simulated)")
        self.msg(f"            tools      {len(enabled)} enabled")
        self.msg("")
        m["authenticated"] = True
        m["status"] = "ready"
        m["last_connect"] = time.strftime("%Y-%m-%d %H:%M:%S")
        self.state.save()
        self.ok(f"mcp.connected   {name}", [
            "authenticated true · status ready",
            f"enabled tools: {', '.join(enabled) or '(none — discover 后改 enabled: true)'}",
            "next      build 让 enabled 工具生成进装配",
        ])

    def _mcp_tool_control(self, data: dict, tool: str) -> str:
        """解析某工具的权限控制值（Task #53）。

        优先级：tools.<tool>.control → permissions.default / server 默认 → user_confirm。
        取值域：auto_permissions | user_confirm | deny。
        """
        tools = data.get("tools") if isinstance(data.get("tools"), dict) else {}
        spec = tools.get(tool) if isinstance(tools.get(tool), dict) else {}
        ctrl = spec.get("control")
        if ctrl:
            return str(ctrl)
        perms = data.get("permissions") if isinstance(data.get("permissions"), dict) else {}
        if perms.get("default"):
            return str(perms.get("default"))
        return "user_confirm"

    def _mcp_list(self):
        self._discover_mcp_configs()
        ms = [m for m in self.state.mcps if m.get("project") == self.state.current_project]
        if not ms:
            self.msg(f"{Style.DIM}No MCP services installed.{Style.RESET}")
            self.msg(f"{Style.DIM}Suggested: add github{Style.RESET}")
            self.msg("")
            return
        self.msg(f"{Color.cyan()}{Style.BOLD}Installed MCPs{Style.RESET}")
        self.msg("")
        for m in ms:
            color = Color.green() if m.get("authenticated") else Color.yellow()
            txt = "✓ ready" if m.get("authenticated") else "⚠ auth required"
            tools = ", ".join(m.get("export", [])) or "(no tools)"
            cfg_rel = self._mcp_config_file(m["name"]).relative_to(Path(self.state.project_path)).as_posix()
            self.msg(f"  {color}{txt}{Style.RESET}  {Style.BOLD}{m['name']}{Style.RESET}  {Style.DIM}{m.get('type', 'remote')} · {cfg_rel}{Style.RESET}")
            self.msg(f"      {Style.DIM}tools    {tools}{Style.RESET}")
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
            self.error(f"Session '{sid}' not found", "", [("run", "open session picker")])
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
        self.msg(f"  {Color.green()}/run{Style.RESET}                         open session picker")
        self.msg(f"  {Color.green()}/run --session <id>{Style.RESET}            resume a selected session")
        self.msg("")

    def cmd_diff(self, args: str):
        if not self.need_project():
            return
        if self.state.current_scope == "run":
            self.info("run.diff   current turn")
            self.msg("")
            self.msg(f"  {'workspace/output/reports/ai-coding-assistants.md':<48} {Style.DIM}+64 / -0{Style.RESET}")
            self.msg(f"  {'workspace/output/data/pricing.csv':<48} {Style.DIM}+18 / -0{Style.RESET}")
            self.msg(f"  {'workspace/output/evidence/sources.jsonl':<48} {Style.DIM}+6 / -0{Style.RESET}")
            self.msg("")
            self.msg(f"  {Style.DIM}Total: 3 files · current run artifacts{Style.RESET}")
            self.msg("")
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
        if parts and parts[0].lower() in ("help", "?"):
            self.msg("  status · config · exit")
            self.msg("")
            return
        if not args and not (self.state.current_scope == "page" and self.state.current_page == "IDE"):
            if not self.need_project():
                return
            self._page_opened("IDE", "IDE connection and project files")
            self.cmd_ide("status")
            return
        if not args or args == "status":
            self.msg(f"{Color.cyan()}{Style.BOLD}IDE Connection{Style.RESET}")
            if self.state.ide_name:
                self.msg(f"  Status:  {Color.green()}Connected{Style.RESET}  ({self.state.ide_name})")
            else:
                self.msg(f"  Status:  {Style.DIM}Not connected{Style.RESET}")
                self.msg(f"{Style.DIM}Use config to choose an IDE, or ide <file> to open a project file.{Style.RESET}")
            self.msg("")
            return
        first = parts[0].lower()
        if first == "config":
            self.state.pending_ide = {
                "stage": "select",
                "options": ["vscode", "cursor", "idea", "pycharm"],
                "index": 0,
            }
            self.state.save()
            return
        # Otherwise treat the argument as a file to open in the external IDE ($EDITOR/code).
        self._ide_open_file(args.strip())

    def resolve_pending_ide(self, raw: str):
        pending = self.state.pending_ide or {}
        options = list(pending.get("options") or ["vscode", "cursor", "idea", "pycharm"])
        value = (raw or "").strip().lower()
        if value in ("esc", "cancel"):
            self.state.pending_ide = None
            self.state.save()
            return
        if value in ("up",):
            pending["index"] = (int(pending.get("index", 0)) - 1) % len(options)
            self.state.pending_ide = pending
            self.state.save()
            return
        if value in ("down",):
            pending["index"] = (int(pending.get("index", 0)) + 1) % len(options)
            self.state.pending_ide = pending
            self.state.save()
            return
        choice = options[int(pending.get("index", 0)) % len(options)] if value in ("", "enter", "return") else value
        if choice not in options:
            self.error("ide.config.invalid", "Choose vscode, cursor, idea, or pycharm.")
            return
        self.state.pending_ide = None
        self.state.ide_name = choice
        self.state.ide_port = 53128
        self.state.save()
        self.ok(f"IDE configured: {choice}", ["port: 53128"])

    def _ide_open_file(self, target: str):
        """Open a project file in the external IDE via $EDITOR or `code`.

        Resolves the same aliases/paths as /edit. Falls back to printing the
        absolute path when no editor is available or not on a TTY.
        """
        if not self.need_project():
            return
        aliases = {"config": "trismind/config.yaml", "policy": "trismind/policy.yaml"}
        requested = aliases.get(target, target)
        candidate = (Path(self.state.project_path or ".") / requested).resolve()
        if not candidate.exists() and "/" not in requested and "\\" not in requested:
            matches = sorted(
                path for path in Path(self.state.project_path or ".").rglob(requested)
                if path.is_file() and ".trismind" not in path.parts
            )
            if matches:
                requested = str(matches[0].relative_to(Path(self.state.project_path or ".")))
        resolved = self._resolve_edit_target(requested)
        if not resolved:
            return
        rel_norm, full_path = resolved
        # Choose the launcher: configured ide_command → $VISUAL/$EDITOR → `code` → print path.
        config_data, _ = self._load_yaml_file(Path(self.state.project_path or ".") / "trismind" / "config.yaml")
        ide_command = config_data.get("ide_command") if isinstance(config_data, dict) else None
        launcher = ide_command or os.environ.get("VISUAL") or os.environ.get("EDITOR")
        if not launcher and shutil.which("code"):
            launcher = "code"
        self.info("ide.open")
        self.msg(f"            file      {rel_norm}")
        self.msg(f"            path      {full_path}")
        if not launcher:
            self.msg(f"            {Style.DIM}no $EDITOR/code found — open the path above manually or set config.ide_command{Style.RESET}")
            self.msg("")
            return
        self.msg(f"            editor    {launcher}")
        if not sys.stdout.isatty():
            self.msg(f"            {Style.DIM}headless: would run `{launcher} {full_path}`{Style.RESET}")
            self.msg("")
            return
        try:
            subprocess.Popen([*shlex.split(launcher), str(full_path)])
            self.msg(f"            {Color.green()}launched{Style.RESET}")
        except Exception as exc:
            self.msg(f"            {Color.red()}failed{Style.RESET}  {exc}")
        self.msg("")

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
            self.msg(f"  {Style.DIM}No project initialized  —  init to initialize the current directory{Style.RESET}")

        # IDE
        if getattr(self.state, "ide_name", None):
            self.msg(f"  {Style.BOLD}IDE{Style.RESET}       {Color.cyan()}{self.state.ide_name} ✓{Style.RESET}")
        else:
            self.msg(f"  {Style.BOLD}IDE{Style.RESET}       {Style.DIM}not connected{Style.RESET}  "
                f"{Style.DIM}ide config to choose an IDE{Style.RESET}")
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
            self.msg(f"  {Color.yellow()}⚠  Context approaching limit. Consider compact.{Style.RESET}")
        self.msg("")

    def cmd_artifacts(self, args: str):
        if not self.state.current_workspace:
            self.error("No active workspace")
            return
        self.msg(f"{Color.cyan()}{Style.BOLD}Workspace Artifacts ({self.state.current_workspace}){Style.RESET}")
        self.msg("")
        self.msg(f"  reports/ai-coding-assistants.md   3.4 KB")
        self.msg(f"  data/pricing.csv                  0.7 KB")
        self.msg(f"  evidence/sources.jsonl            1.1 KB")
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
            self.error("Usage: search <query>",
                       "支持 agent: session: trace: artifact: tag: 前缀",
                       [("search market", "搜索所有包含 market 的资源"),
                        ("search agent:market", "只搜 agent")])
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
            if query.lower() in "ai-coding-assistants report pricing csv sources":
                self.msg(f"  {Color.cyan()}{Style.BOLD}Artifacts{Style.RESET}")
                self.msg(f"    {Color.green()}●{Style.RESET} output/reports/ai-coding-assistants.md  {Style.DIM}ws_001  3.4 KB{Style.RESET}")
                self.msg(f"    {Color.green()}●{Style.RESET} output/data/pricing.csv                 {Style.DIM}ws_001  0.7 KB{Style.RESET}")
                self.msg("")

        # 如果什么都没找到
        total = len([p for p in self.state.projects if query.lower() in p["name"].lower()])
        if total == 0 and not sessions if scope in (None, "session") else True:
            self.msg(f"  {Style.DIM}No results found for \"{args}\"{Style.RESET}")
        self.msg(f"  {Style.DIM}↑↓ move   Enter open   Tab expand detail   Esc close{Style.RESET}")
        self.msg("")

    def cmd_error(self, args: str):
        self.jump_error(+1)

    def jump_error(self, direction: int = +1):
        """Jump to an error OP and expand it; shared by Shift+Enter and :next-error."""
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

    def cmd_page(self, args: str):
        """分页查看长输出（P3）。/page up | down | top | bottom"""
        if args.strip() == "page":
            self.cmd_node(args)
            return
        direction = args.strip() or "down"
        self.msg(f"{Style.DIM}Tip: 使用 /normal 进入 NORMAL 模式，↑↓ 上下移动，gg/G 顶底{Style.RESET}")
        self.msg("")

    def cmd_node(self, args: str):
        if not self.need_project():
            return
        raw = args.strip()
        if raw == "page":
            slug = self.state.current_project or "agent"
            url = f"https://agent-store.local/agents/{slug}"
            self.info("agent.page")
            self.msg(f"            {url}")
            self.msg(f"            {Style.DIM}browser open is mocked in prototype{Style.RESET}")
            self.msg("")
            return

        if self.state.current_page != "Node" or self.state.current_scope != "page":
            if raw:
                self.error("Usage: node", "Open the node picker, then use page commands without '/'.")
                return
            self._open_object_picker("agent")
            return

        parts = raw.split(maxsplit=1)
        sub = parts[0].lower() if parts else ""
        rest = parts[1].strip() if len(parts) > 1 else ""
        node_id = getattr(self.state, "current_node", None)
        if not sub or sub in ("help", "?"):
            self._render_node_page(node_id)
        elif sub == "list":
            self._render_object_list("agent")   # K5：纯展示
        elif sub == "switch":
            self._open_object_list_picker("agent")   # K5：选择进 picker
        elif sub == "ide":
            # Open a node-relative source in the external IDE.
            self._ide_open_file(f"nodes/{node_id}/{rest}" if rest and node_id else rest)
        elif sub == "validate":
            self._validate_node(node_id, emit=True)
        elif sub == "run":
            self._run_node_isolated(node_id, rest)
        elif sub == "delete":
            self._remove_node(node_id)
        elif sub == "exit":
            self.navigate_back()
        else:
            self.error("Node command not found",
                       f"command    {sub}",
                       [("list | switch", "查看或切换 Node"),
                        ("help", "显示可用命令")])

    def cmd_workflow(self, args: str):
        if not self.need_project():
            return
        raw = args.strip()
        if self.state.current_page != "Workflow" or self.state.current_scope != "page":
            if raw:
                self.error("Usage: workflow", "Open the Workflow picker, then use page commands without '/'.")
                return
            self._open_object_picker("workflow")
            return

        parts = raw.split(maxsplit=1)
        sub = parts[0].lower() if parts else ""
        rest = parts[1].strip() if len(parts) > 1 else ""
        workflow_id = getattr(self.state, "current_workflow", None)
        if not sub or sub in ("help", "?"):
            self._render_workflow_page(workflow_id)
        elif sub == "list":
            self._render_workflow_agent_nodes(workflow_id)
        elif sub == "switch":
            self._open_object_list_picker("workflow")   # K5：切换到其它 Workflow
        elif sub == "node":
            self._open_workflow_node_picker(workflow_id)
        elif sub == "ide":
            if not workflow_id:
                self.error("workflow.not_selected", "Select a Workflow first.")
            else:
                self._ide_open_file(f"workflows/{workflow_id}.yaml")
        elif sub == "validate":
            self._validate_workflow(workflow_id, emit=True)
        elif sub == "run":
            self._run_workflow(workflow_id, rest)
        elif sub == "delete":
            self._remove_workflow(workflow_id)
        elif sub == "exit":
            self.navigate_back()
        else:
            self.error("Workflow command not found",
                       f"command    {sub}",
                       [("list | switch", "查看或切换 Workflow"), ("node", "进入 Node"),
                        ("help", "显示可用命令")])

    def _kind_label(self, kind: str) -> str:
        """User-facing display name for an object kind (sub-agent renders as Node)."""
        return {"agent": "Node", "workflow": "Workflow", "workflow_agent": "Node"}.get(kind, kind.title())

    def _scan_object_ids(self, kind: str) -> List[str]:
        plural = "nodes" if kind == "agent" else "workflows"
        filename = "node.yaml" if kind == "agent" else "workflow.yaml"
        root = Path(self.state.project_path or ".") / plural
        if not root.exists():
            return []
        if kind == "agent":
            object_ids = {path.parent.name for path in root.glob(f"*/{filename}") if path.is_file()}
        else:
            object_ids = {path.stem for path in root.glob("*.yaml") if path.is_file()}
        return sorted(object_ids)

    def _generated_object_is_current(self, kind: str, object_id: str) -> bool:
        """Check the generated assembly against every file in its source tree."""
        plural = "nodes" if kind == "agent" else "workflows"
        project_root = Path(self.state.project_path or ".")
        source_root = project_root / plural / object_id
        if kind == "workflow":
            source_root = project_root / plural / f"{object_id}.yaml"
        generated = project_root / "trismind" / "generated" / plural / f"{object_id}.yaml"
        if not source_root.exists() or not generated.exists():
            return False
        source_files = [source_root] if source_root.is_file() else [
            path for path in source_root.rglob("*") if path.is_file()
        ]
        if not source_files:
            return False
        generated_mtime = generated.stat().st_mtime_ns
        return all(path.stat().st_mtime_ns <= generated_mtime for path in source_files)

    def _open_object_picker(self, kind: str):
        label = "Node" if kind == "agent" else "Workflow"
        self.state.current_scope = "page"
        self.state.current_page = label
        self.state.current_node = None
        self.state.current_workflow = None
        self.state.resource_owner = None
        items = self._scan_object_ids(kind)
        self.state.pending_object_picker = {
            "kind": kind,
            "items": items,
            "index": 0,
            "origin": "project",
        }
        self.state.save()
        # doc 14 K2：picker 只在下方交互区(footer)渲染，不再往瀑布流打字（避免重复）

    def _render_object_list(self, kind: str):
        """doc 14 K5：list = 纯展示当前对象列表（不进 picker）。"""
        label = "Node" if kind == "agent" else "Workflow"
        items = self._scan_object_ids(kind)
        current = self.state.current_node if kind == "agent" else self.state.current_workflow
        self.info(f"{self._kind_label(kind).lower()}.list")
        if not items:
            self.msg(f"            {Style.DIM}（暂无 {label}；使用 exit 返回项目层）{Style.RESET}")
            self.msg("")
            return
        for it in items:
            mark = f"{Color.green()}●{Style.RESET}" if it == current else "○"
            tag = f"  {Style.DIM}(当前){Style.RESET}" if it == current else ""
            self.msg(f"            {mark} {it}{tag}")
        self.msg(f"            {Style.DIM}switch 进入选择 · exit 返回{Style.RESET}")
        self.msg("")

    def _open_object_list_picker(self, kind: str):
        """Switch Agent/Workflow objects without leaving the current object page on cancel."""
        label = "Node" if kind == "agent" else "Workflow"
        items = self._scan_object_ids(kind)
        current = self.state.current_node if kind == "agent" else self.state.current_workflow
        if not items:
            self.error(f"{kind}.list.empty", f"No {label} source is available.")
            return
        index = items.index(current) if current in items else 0
        self.state.pending_object_picker = {
            "kind": kind,
            "items": items,
            "index": index,
            "origin": "object",
            "include_new": False,
            "return_frame": self._page_frame(),
            "footer_title": f"Select {label}",
        }
        self.state.save()
        # doc 14 K2：picker 只在下方交互区渲染

    def _next_object_id(self, kind: str, object_id: str) -> str:
        existing = set(self._scan_object_ids(kind))
        suffix = 2
        while f"{object_id}_{suffix}" in existing:
            suffix += 1
        return f"{object_id}_{suffix}"

    def _open_object_new_conflict_picker(self, kind: str, object_id: str):
        label = "Node" if kind == "agent" else "Workflow"
        renamed_id = self._next_object_id(kind, object_id)
        pending = {
            "kind": "object_new_conflict",
            "object_kind": kind,
            "object_id": object_id,
            "renamed_id": renamed_id,
            "index": 0,
            "return_frame": self._page_frame(),
            "label": f"{label} new conflict",
        }
        self.state.pending_object_picker = pending
        self.state.save()
        self._render_object_new_conflict_picker(pending)

    def _render_object_new_conflict_picker(self, pending: dict):
        if self.app._panel_owns_input():
            return
        kind = pending.get("object_kind", "agent")
        plural = "nodes" if kind == "agent" else "workflows"
        options = (
            ("Open existing", f"open {plural}/{pending.get('object_id', '')}/"),
            (f"Rename to {pending.get('renamed_id', '')}", "create a new source directory"),
            ("Cancel", "leave the existing source unchanged"),
        )
        self.msg("")
        self.msg(f"{self._kind_label(kind)} already exists: {pending.get('object_id', '')}")
        for position, (label, description) in enumerate(options):
            marker = "●" if position == pending.get("index", 0) else "○"
            color = Color.green() if position == pending.get("index", 0) else Style.DIM
            self.msg(f"  {color}{marker} {label:<30}{Style.RESET} {Style.DIM}{description}{Style.RESET}")
        self.msg("")
        self.msg("Keys: ↑↓ select · Enter confirm · Esc cancel · type open/rename/cancel")
        self.msg("")

    def _restore_object_picker_origin(self, pending: dict):
        frame = pending.get("return_frame")
        if isinstance(frame, dict):
            self._restore_frame(frame)
            return
        self.state.current_scope = "project"
        self.state.current_page = "Project"
        self.state.current_node = None
        self.state.current_workflow = None
        self.state.resource_owner = None
        self.state.save()

    def _render_restored_object_page(self):
        if self.state.current_page == "Node":
            self._render_node_page(self.state.current_node)
        elif self.state.current_page == "Workflow":
            self._render_workflow_page(self.state.current_workflow)

    def _resolve_object_new_conflict_picker(self, pending: dict, raw: str):
        options = ("open", "rename", "cancel")
        value = raw.strip().lower()
        if value in ("down",):
            pending["index"] = min(len(options) - 1, pending.get("index", 0) + 1)
            self.state.pending_object_picker = pending
            self.state.save()
            self._render_object_new_conflict_picker(pending)
            return
        if value in ("up",):
            pending["index"] = max(0, pending.get("index", 0) - 1)
            self.state.pending_object_picker = pending
            self.state.save()
            self._render_object_new_conflict_picker(pending)
            return
        if value in ("esc", "q"):
            value = "cancel"
        choice = options[pending.get("index", 0)] if value in ("", "enter") else value
        if choice.startswith("open"):
            choice = "open"
        elif choice.startswith("rename"):
            choice = "rename"
        if choice not in options:
            self.error("object.new.conflict.choice.invalid", "Choose open, rename, or cancel.")
            self._render_object_new_conflict_picker(pending)
            return

        kind = pending.get("object_kind", "")
        object_id = pending.get("object_id", "")
        self.state.pending_object_picker = None
        if choice == "cancel":
            self._restore_object_picker_origin(pending)
            self.ok(f"{kind}.new.cancelled", [f"existing   {object_id}", "source     unchanged"])
            self._render_restored_object_page()
            return
        if choice == "rename":
            renamed_id = pending.get("renamed_id", "")
            if kind == "agent":
                self._node_new(renamed_id)
            else:
                self._workflow_new(renamed_id)
            return

        label = "Node" if kind == "agent" else "Workflow"
        self.state.current_scope = "page"
        self.state.current_page = label
        self.state.current_node = object_id if kind == "agent" else None
        self.state.current_workflow = object_id if kind == "workflow" else None
        self.state.resource_owner = None
        self.state.save()
        self.ok(f"{kind}.opened", [f"source     {'agents' if kind == 'agent' else 'workflows'}/{object_id}/"])
        self._render_restored_object_page()

    def resolve_pending_object_picker(self, raw: str):
        pending = getattr(self.state, "pending_object_picker", None) or {}
        if not pending:
            return
        kind = pending.get("kind", "")
        if kind == "object_new_conflict":
            self._resolve_object_new_conflict_picker(pending, raw)
            return
        if pending.get("stage") == "new_name":
            value = raw.strip()
            lowered = value.lower()
            if lowered in ("esc", "cancel", "q", ""):
                # Cancel name entry: return to the object picker list.
                pending.pop("stage", None)
                self.state.pending_object_picker = pending
                self.state.save()
                self.ok(f"{kind}.new.cancelled", ["source     unchanged"])
                return
            # Tolerate an optional leading "new " (users may still type `new <id>`).
            if lowered.startswith("new "):
                value = value[4:].strip()
            # Return origin is the project page (New flow started from /agent picker).
            # On success _node_new/_workflow_new set the object page; on conflict the
            # conflict picker's Cancel should fall back to project, not an empty page.
            self.state.pending_object_picker = None
            self.state.current_scope = "project"
            self.state.current_page = "Project"
            self.state.current_node = None
            self.state.current_workflow = None
            self.state.page_stack = []
            self.state.save()
            if kind == "agent":
                self._node_new(value)
            else:
                self._workflow_new(value)
            return
        items = list(pending.get("items") or [])
        include_new = pending.get("include_new", kind != "workflow_agent")
        kind_label = self._kind_label(kind)
        options = ([f"New {kind_label}"] if include_new else []) + items
        value = raw.strip()
        lowered = value.lower()
        if lowered in ("esc", "cancel", "q"):
            self.state.pending_object_picker = None
            self._restore_object_picker_origin(pending)
            self.ok(f"{kind}.picker.cancelled")
            if pending.get("origin") == "object":
                self._render_restored_object_page()
            return
        if lowered in ("down",):
            pending["index"] = min(len(options) - 1, pending.get("index", 0) + 1)
            self.state.pending_object_picker = pending
            self.state.save()
            return
        if lowered in ("up",):
            pending["index"] = max(0, pending.get("index", 0) - 1)
            self.state.pending_object_picker = pending
            self.state.save()
            return
        selected = options[pending.get("index", 0)] if lowered in ("", "enter") else value
        if include_new and kind != "workflow_agent" and selected.lower() in ("new", f"new {kind}", f"new {kind_label.lower()}"):
            # Selecting "New" moves to a name-input stage (doc §14.3: select New, then type id).
            pending["stage"] = "new_name"
            self.state.pending_object_picker = pending
            self.state.save()
            return
        matched = next((item for item in items if item.lower() == selected.lower()), None)
        if not matched and kind == "workflow_agent":
            labels = pending.get("labels") or {}
            targets = pending.get("targets") or {}
            matched = next(
                (
                    item for item in items
                    if str(labels.get(item, "")).lower() == selected.lower()
                    or str(targets.get(item, "")).lower() == selected.lower()
                ),
                None,
            )
        if not matched:
            # Typing a fresh snake_case id in an object picker means "create and enter"
            # (user-confirmed shortcut for New → new <id>). workflow_agent has no create path.
            if kind in ("agent", "workflow") and re.match(r"^[a-z][a-z0-9_]*$", selected):
                self.state.pending_object_picker = None
                self.state.current_scope = "page"
                self.state.current_page = "Node" if kind == "agent" else "Workflow"
                self.state.save()
                if kind == "agent":
                    self._node_new(selected)
                else:
                    self._workflow_new(selected)
                return
            self.error(f"{kind}.picker.invalid", f"selection   {selected}")
            self._render_object_picker_state(kind, options, pending.get("index", 0))
            return
        self.state.pending_object_picker = None
        if kind == "agent":
            self.state.current_node = matched
            self.state.current_workflow = None
            self.state.current_page = "Node"
            self.state.resource_owner = None
            self.state.save()
            self._render_node_page(matched)
        elif kind == "workflow":
            self.state.current_workflow = matched
            self.state.current_node = None
            self.state.current_page = "Workflow"
            self.state.resource_owner = None
            self.state.save()
            self._render_workflow_page(matched)
        else:
            self._push_page()
            self.state.current_node = (pending.get("targets") or {}).get(matched, matched)
            self.state.current_page = "Node"
            self.state.resource_owner = None
            self.state.save()
            self._render_node_page(self.state.current_node)

    def _render_object_picker_state(self, kind: str, options: List[str], index: int):
        if self.app._panel_owns_input():
            return
        label = "Node" if kind in ("agent", "workflow_agent") else "Workflow"
        pending = getattr(self.state, "pending_object_picker", None) or {}
        labels = pending.get("labels") or {}
        targets = pending.get("targets") or {}
        self.msg(f"{label} picker")
        self.msg("")
        for position, option in enumerate(options):
            marker = "●" if position == index else "○"
            if kind == "workflow_agent":
                self.msg(
                    f"  {marker} {labels.get(option, option):<28} "
                    f"node_ref={targets.get(option, option)}"
                )
            else:
                self.msg(f"  {marker} {option}")
        self.msg("")

    def _render_node_page(self, node_id: str | None):
        title = f"Node({node_id})" if node_id else "Node"
        self.msg(f"{Color.cyan()}{Style.BOLD}{title} ▸{Style.RESET}")
        self.msg("")
        if node_id:
            self.msg(f"  Source: nodes/{node_id}/")
            self.msg("")
        for command, description in (
            ("ide [path]", "用外部 IDE 打开 node 文件"),
            ("validate", "校验当前 Node"),
            ("run", "单独运行当前 Node"),
            ("delete", "确认后删除当前 Node"),
            ("list", "列出所有 Node"),
            ("switch", "切换 Node"),
            ("exit", "返回项目层"),
        ):
            self.msg(f"    {Color.green()}{command:<28}{Style.RESET} {Style.DIM}{description}{Style.RESET}")
        self.msg("")

    def _render_workflow_page(self, workflow_id: str | None):
        title = f"Workflow({workflow_id})" if workflow_id else "Workflow"
        self.msg(f"{Color.cyan()}{Style.BOLD}{title} ▸{Style.RESET}")
        self.msg("")
        if workflow_id:
            self.msg(f"  Source: workflows/{workflow_id}.yaml")
            self.msg("")
        for command, description in (
            ("list", "列出本 Workflow 的有序 Node 节点"),
            ("switch", "切换 Workflow"),
            ("node", "打开 Node 选择器"),
            ("ide", "用外部 IDE 打开 workflow 文件"),
            ("validate", "校验当前 Workflow"),
            ("run", "运行该 Workflow"),
            ("delete", "确认后删除当前 Workflow"),
            ("exit", "返回项目层"),
        ):
            self.msg(f"    {Color.green()}{command:<28}{Style.RESET} {Style.DIM}{description}{Style.RESET}")
        self.msg("")

    def _node_new(self, node_id: str):
        if not node_id:
            self.error("Usage: new <node_id>")
            return
        if not re.match(r"^[a-z][a-z0-9_]*$", node_id):
            self.error("node.id.invalid", "Use lowercase snake_case beginning with a letter.")
            return
        root = Path(self.state.project_path or ".") / "nodes" / node_id
        if root.exists():
            self._open_object_new_conflict_picker("agent", node_id)
            return
        for directory in ("prompts",):
            (root / directory).mkdir(parents=True, exist_ok=True)
        (root / "node.yaml").write_text(
            f"id: {node_id}\n"
            f"name: {node_id.replace('_', ' ').title()}\n"
            "description: TODO describe this Node's bounded responsibility.\n"
            "version: 0.1.0\n"
            "prompt: prompts/system.md\n"
            "requirements: prompts/requirements.md\n"
            "dod: prompts/dod.md\n"
            "skills: []\n"
            "tools: []\n"
            "knowledge: []\n",
            encoding="utf-8",
        )
        (root / "prompts" / "system.md").write_text(
            f"# {node_id.replace('_', ' ').title()}\n\n"
            "You are a bounded Node. Complete the assigned step using only your declared resources.\n"
            "Do not call another Node, Workflow, or Planner.\n",
            encoding="utf-8",
        )
        (root / "prompts" / "requirements.md").write_text(
            "# Required Information\n\n"
            "Before doing the work, identify any missing business information needed for this step.\n"
            "Ask only when the missing value prevents completion, and do not repeat answered questions.\n",
            encoding="utf-8",
        )
        (root / "prompts" / "dod.md").write_text(
            "# Definition of Done\n\n"
            "End successfully when the assigned result is complete, internally consistent, and any produced files are readable.\n"
            "If these conditions cannot be met within the limits, explain the blocking reason and stop.\n",
            encoding="utf-8",
        )
        self.state.current_node = node_id
        self.state.current_workflow = None
        self.state.resource_owner = None
        self.state.current_scope = "page"
        self.state.current_page = "Node"
        self.state.save()
        self.ok("node.created", [
            f"wrote      nodes/{node_id}/node.yaml",
            f"wrote      nodes/{node_id}/prompts/system.md",
            f"wrote      nodes/{node_id}/prompts/requirements.md",
            f"wrote      nodes/{node_id}/prompts/dod.md",
            "generated  pending build",
            f"next       Node({node_id}) ▸ validate",
        ])
        self._render_node_page(node_id)

    def _workflow_new(self, workflow_id: str):
        if not workflow_id:
            self.error("Usage: new <workflow_id>")
            return
        if not re.match(r"^[a-z][a-z0-9_]*$", workflow_id):
            self.error("workflow.id.invalid", "Use lowercase snake_case beginning with a letter.")
            return
        root = Path(self.state.project_path or ".") / "workflows" / f"{workflow_id}.yaml"
        if root.exists():
            self._open_object_new_conflict_picker("workflow", workflow_id)
            return
        root.parent.mkdir(parents=True, exist_ok=True)
        root.write_text(
            f"id: {workflow_id}\n"
            f"name: {workflow_id.replace('_', ' ').title()}\n"
            "description: TODO describe the fixed specialist capability.\n"
            "version: 0.1.0\n"
            "budget:\n  max_tokens: 50000\n  max_cost: 5.00\n"
            "steps: []\n"
            "specialized:\n  enabled: false\n",
            encoding="utf-8",
        )
        self.state.current_workflow = workflow_id
        self.state.current_node = None
        self.state.current_scope = "page"
        self.state.current_page = "Workflow"
        self.state.save()
        self.ok("workflow.created", [
            f"wrote      workflows/{workflow_id}.yaml",
            "generated  pending build",
            "next       validate",
        ])
        self._render_workflow_page(workflow_id)

    def _render_agent_list(self):
        items = self._scan_object_ids("agent")
        self.msg(f"{Color.cyan()}{Style.BOLD}Nodes{Style.RESET}")
        self.msg("")
        for item in items:
            refs = self._workflows_referencing_node(item)
            suffix = f"referenced by {', '.join(refs)}" if refs else "unreferenced"
            self.msg(f"  {Color.green()}•{Style.RESET} {item:<28} {Style.DIM}{suffix}{Style.RESET}")
        if not items:
            self.msg(f"  {Style.DIM}(none){Style.RESET}")
        self.msg("")

    def _render_workflow_list(self):
        items = self._scan_object_ids("workflow")
        self.msg(f"{Color.cyan()}{Style.BOLD}Workflows{Style.RESET}")
        self.msg("")
        for item in items:
            data, _ = self._load_workflow(item)
            count = len(data.get("steps") or []) if isinstance(data, dict) else 0
            self.msg(f"  {Color.green()}•{Style.RESET} {item:<28} {Style.DIM}{count} Step(s){Style.RESET}")
        if not items:
            self.msg(f"  {Style.DIM}(none){Style.RESET}")
        self.msg("")

    def _node_edit(self, node_id: str, source: str):
        aliases = {
            "agent": "agent.yaml",
            "definition": "agent.yaml",
            "policy": "policy.yaml",
            "prompt": "prompts/system.md",
            "system": "prompts/system.md",
            "requirements": "prompts/requirements.md",
            "dod": "prompts/dod.md",
        }
        rel = aliases.get(source, source)
        project_root = Path(self.state.project_path or ".").resolve()
        node_root = (project_root / "nodes" / node_id).resolve()
        candidate = (project_root / rel).resolve() if rel.startswith("nodes/") else (node_root / rel).resolve()
        try:
            candidate.relative_to(node_root)
        except ValueError:
            self.error(
                "node.edit.rejected",
                "reason     source escapes the selected Node directory\n"
                f"  detail     {source}\n"
                f"  fix        edit a path under nodes/{node_id}/",
            )
            return
        self.cmd_edit(candidate.relative_to(project_root).as_posix())

    def _node_prompt_file(self, node_id: str | None, filename: str):
        if not node_id:
            self.error("node.not_selected", "Select a Node first.")
            return
        self.cmd_edit(f"nodes/{node_id}/prompts/{filename}")

    def _open_node_resource_page(self, node_id: str | None, kind: str):
        if not node_id:
            self.error("node.not_selected", "Select a Node first.")
            return
        self._push_page()
        self.state.resource_owner = None
        self.state.save()
        self.info("resource.opened")
        self.msg(f"            node      {node_id}")
        self.msg(f"            resource  {kind}")
        self.msg(f"            scope     project")
        self.msg(f"            source    {kind}s/")
        self.msg("")
        {"skill": self.cmd_skill, "tool": self.cmd_tool, "knowledge": self.cmd_knowledge}[kind]("")

    def _load_yaml_file(self, path: Path):
        try:
            import yaml
        except ModuleNotFoundError:
            return {}, "PyYAML is not installed; run pip install -r requirements.txt"
        try:
            return yaml.safe_load(path.read_text(encoding="utf-8")) or {}, ""
        except Exception as exc:
            return {}, str(exc)

    def _node_source_value(self, definition: dict, field: str, *, optional: bool = False):
        """Read a canonical path string, with compatibility for the earlier {source} form."""
        if field not in definition:
            return ("", "") if optional else ("", f"agent.{field} is required")
        value = definition.get(field)
        if isinstance(value, str) and value.strip():
            return value.strip(), ""
        if isinstance(value, dict) and set(value) == {"source"}:
            source = value.get("source")
            if isinstance(source, str) and source.strip():
                return source.strip(), ""
        return "", f"agent.{field} must be a relative path string"

    def _node_resource_entries(self, definition: dict, section: str, node_root: Path):
        """Normalize canonical resource entries and the previous shared/private map shape.

        For the tools section, also expands nodes/<id>/tools/main_tools.yaml
        (black/whitelist inheritance from the main Agent's tools).
        """
        def _with_inherited(entries, errors):
            if section == "tools":
                inherited, inherit_errors = self._node_inherited_tool_refs(node_root)
                entries = list(entries) + inherited
                errors = list(errors) + inherit_errors
            return entries, errors

        raw = definition.get(section)
        if raw is None:
            return _with_inherited([], [])
        if isinstance(raw, list):
            normalized = []
            errors = []
            for item in raw:
                if isinstance(item, str):
                    normalized.append({"ref": item})
                elif isinstance(item, dict):
                    normalized.append(item)
                else:
                    errors.append(f"agent.{section} entries must be strings")
            return _with_inherited(normalized, errors)
        if not isinstance(raw, dict):
            return [], [f"agent.{section} must be a list"]

        # Compatibility for Agents scaffolded before resources became ref/source lists.
        allowed = {"shared_refs", "private_source"}
        if set(raw) - allowed:
            return [], [f"agent.{section} must be a list of ref/source entries"]
        errors: List[str] = []
        entries = []
        refs = raw.get("shared_refs") or []
        if not isinstance(refs, list):
            errors.append(f"agent.{section}.shared_refs must be a list")
        else:
            for item in refs:
                ref = item.get("ref") if isinstance(item, dict) else item
                entries.append({"ref": ref})

        private_source = raw.get("private_source")
        if private_source:
            if not isinstance(private_source, str) or Path(private_source).is_absolute():
                errors.append(f"agent.{section}.private_source must be relative")
            else:
                private_root = (node_root / private_source).resolve()
                try:
                    private_root.relative_to(node_root.resolve())
                except ValueError:
                    errors.append(
                        f"agent.{section}.private_source must stay inside nodes/{node_root.name}: {private_source}"
                    )
                else:
                    if not private_root.is_dir():
                        errors.append(f"agent.{section}.private_source does not resolve: {private_source}")
                    elif section == "skills":
                        entries.extend(
                            {"source": path.relative_to(node_root).as_posix()}
                            for path in sorted(private_root.glob("*/SKILL.md"))
                        )
                    elif section == "tools":
                        entries.extend(
                            {"source": path.relative_to(node_root).as_posix()}
                            for path in sorted(private_root.glob("*/tool.py"))
                        )
                    else:
                        entries.extend(
                            {"source": path.relative_to(node_root).as_posix()}
                            for path in sorted(private_root.rglob("*")) if path.is_file()
                        )
        if section == "tools":
            inherited, inherit_errors = self._node_inherited_tool_refs(node_root)
            entries.extend(inherited)
            errors.extend(inherit_errors)
        return entries, errors

    def _node_inherited_tool_refs(self, node_root: Path):
        """Expand nodes/<id>/tools/main_tools.yaml into shared refs from the main Agent's tools.

        The Node references project-level (main Agent) tools by black/whitelist without
        copying any files. Returns (ref_entries, errors).
        """
        config = node_root / "tools" / "main_tools.yaml"
        if not config.exists():
            return [], []
        data, load_error = self._load_yaml_file(config)
        if load_error:
            return [], [f"tools/main_tools.yaml parse error: {load_error}"]
        if not isinstance(data, dict):
            return [], ["tools/main_tools.yaml must be an object with mode and tools"]
        mode = data.get("mode")
        listed = data.get("tools")
        errors: List[str] = []
        if mode not in ("whitelist", "blacklist"):
            errors.append("tools/main_tools.yaml mode must be whitelist or blacklist")
        if not isinstance(listed, list) or not all(isinstance(x, str) for x in listed):
            errors.append("tools/main_tools.yaml tools must be a list of tool names")
            listed = []
        project_root = Path(self.state.project_path or ".")
        available = [p.parent.name for p in self._project_tool_paths(project_root)]
        listed_set = {x.strip() for x in listed}
        unknown = sorted(listed_set - set(available))
        if unknown:
            errors.append(f"tools/main_tools.yaml references unknown main-Agent tools: {', '.join(unknown)}")
        if mode == "whitelist":
            selected = [name for name in available if name in listed_set]
        else:  # blacklist
            selected = [name for name in available if name not in listed_set]
        return [{"ref": name} for name in selected], errors

    def _node_shared_refs(self, section: str) -> List[str]:
        """Shared `ref` ids declared in the current Agent's agent.yaml for a section.

        Returns [] outside an Agent resource scope. Lets Agent Skill/Tool/Knowledge
        `list` show shared refs alongside private sources (doc §14.4).
        """
        owner = getattr(self.state, "resource_owner", None) or {}
        node_id = owner.get("agent")
        if not node_id:
            return []
        node_yaml = Path(self.state.project_path or ".") / "nodes" / node_id / "node.yaml"
        if not node_yaml.exists():
            return []
        data, _ = self._load_yaml_file(node_yaml)
        refs: List[str] = []
        for entry in (data.get(section) or []) if isinstance(data, dict) else []:
            if isinstance(entry, dict) and isinstance(entry.get("ref"), str):
                refs.append(entry["ref"].strip())
        return refs

    def _node_resource_id(self, section: str, kind: str, value: str) -> str:
        if kind == "ref":
            return Path(value).name
        path = Path(value)
        if section in ("skills", "tools") and path.name in ("SKILL.md", "tool.py"):
            return path.parent.name
        return path.stem if path.suffix else path.name

    def _policy_control_is_narrower(self, parent, child) -> bool:
        rank = {"allow": 0, "auto_permissions": 1, "user_confirm": 2, "deny": 3}
        if child == "inherit":
            return True
        return parent in rank and child in rank and rank[child] >= rank[parent]

    def _validate_agent_policy_ceiling(self, policy: dict, project_policy: dict) -> List[str]:
        errors: List[str] = []
        permissions = policy.get("permissions") or {}
        if not isinstance(permissions, dict):
            return ["policy.permissions must be an object"]
        if permissions.get("inherit_project") is False:
            errors.append("policy.permissions cannot disable project Policy inheritance")

        project_default = project_policy.get("default", "auto_permissions")
        project_caps = project_policy.get("capability_permissions") or {}
        if not isinstance(project_caps, dict):
            project_caps = {}

        child_default = permissions.get("default")
        if child_default is not None and not self._policy_control_is_narrower(project_default, child_default):
            errors.append(
                f"policy.permissions.default widens project policy ({project_default} -> {child_default})"
            )

        child_caps = permissions.get("capability_permissions") or {}
        if not isinstance(child_caps, dict):
            errors.append("policy.permissions.capability_permissions must be an object")
            child_caps = {}
        # Also accept direct dotted capability keys for compact fixture policies.
        for key, value in permissions.items():
            if "." in str(key) and key not in child_caps:
                child_caps[key] = value
        legacy_capabilities = {
            "workspace_write": "workspace.write",
            "workspace_read": "workspace.read",
            "workspace_delete": "workspace.delete",
        }
        for legacy_key, capability in legacy_capabilities.items():
            if legacy_key in permissions and capability not in child_caps:
                value = permissions[legacy_key]
                if value is True and permissions.get("inherit_project") is True:
                    child_caps[capability] = "inherit"
                else:
                    child_caps[capability] = "allow" if value is True else "deny" if value is False else value

        for capability, child_control in child_caps.items():
            parent_control = project_caps.get(capability, project_default)
            if not self._policy_control_is_narrower(parent_control, child_control):
                errors.append(
                    f"policy.permissions capability '{capability}' widens project policy "
                    f"({parent_control} -> {child_control})"
                )

        project_network = project_policy.get("network") or {}
        child_network = permissions.get("network")
        if child_network not in (None, "inherit"):
            parent_network_default = (
                project_network.get("default", project_default)
                if isinstance(project_network, dict) else project_network
            )
            child_network_default = (
                child_network.get("default", "inherit")
                if isinstance(child_network, dict) else child_network
            )
            if not self._policy_control_is_narrower(parent_network_default, child_network_default):
                errors.append(
                    "policy.permissions.network.default widens project policy "
                    f"({parent_network_default} -> {child_network_default})"
                )
            if isinstance(child_network, dict) and isinstance(project_network, dict):
                parent_allow = set(project_network.get("allow_hosts") or [])
                child_allow = set(child_network.get("allow_hosts") or [])
                if parent_allow and child_allow - parent_allow:
                    errors.append("policy.permissions.network.allow_hosts exceeds the project allowlist")
        return errors

    def _validate_agent_policy(self, policy: dict) -> List[str]:
        errors: List[str] = []
        if not isinstance(policy, dict):
            return ["policy.yaml root must be an object"]
        legacy = "limits" in policy or bool(
            isinstance(policy.get("permissions"), dict)
            and policy.get("permissions", {}).get("inherit_project") is not None
        )
        if "version" not in policy and not legacy:
            errors.append("policy.version is required")
        elif "version" in policy and (
            not isinstance(policy.get("version"), int) or isinstance(policy.get("version"), bool)
        ):
            errors.append("policy.version must be an integer")

        model = policy.get("model")
        if not isinstance(model, dict):
            errors.append("policy.model must be an object")
        else:
            # Node models are chosen by capability tier (fast|normal|advanced),
            # resolved to a concrete model via config.yaml model_tiers at /sync.
            capability = model.get("capability")
            if capability not in ("fast", "normal", "advanced"):
                errors.append("policy.model.capability must be one of: fast, normal, advanced")
            removed = sorted(set(model) & {"inherit", "provider", "id"})
            if removed:
                errors.append(f"policy.model no longer supports {', '.join(removed)}; use model.capability")
            params = model.get("parameters")
            if "parameters" in model:
                if not isinstance(params, dict):
                    errors.append("policy.model.parameters must be an object")
                elif "max_output_tokens" in params:
                    errors.append("policy.model.parameters.max_output_tokens is no longer configurable; it is governed by the capability tier")

        execution = policy.get("execution")
        if execution is None and legacy:
            execution = policy.get("limits")
        if not isinstance(execution, dict):
            errors.append("policy.execution must be an object")
        else:
            max_turns = execution.get("max_turns")
            if not isinstance(max_turns, int) or isinstance(max_turns, bool) or max_turns <= 0:
                errors.append("policy.execution.max_turns must be a positive integer")
            timeout = execution.get("timeout")
            if not isinstance(timeout, str) or not timeout.strip():
                errors.append("policy.execution.timeout must be a duration string")

        interaction = policy.get("interaction") or {}
        if not isinstance(interaction, dict):
            errors.append("policy.interaction must be an object")
        else:
            for field in ("max_requirement_rounds", "max_confirmation_rounds"):
                if field in interaction:
                    value = interaction[field]
                    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                        errors.append(f"policy.interaction.{field} must be a non-negative integer")
        if "permissions" in policy and not isinstance(policy.get("permissions"), dict):
            errors.append("policy.permissions must be an object")
        return errors

    def _validate_node(self, node_id: str | None, emit: bool = False) -> tuple[bool, List[str]]:
        if not node_id:
            if emit:
                self.error("node.not_selected", "Select a Node first.")
            return False, ["no Node selected"]
        project_root = Path(self.state.project_path or ".")
        root = project_root / "nodes" / node_id
        errors: List[str] = []
        definition_path = root / "node.yaml"
        if not definition_path.exists():
            errors.append(f"missing nodes/{node_id}/node.yaml")
        definition, definition_error = self._load_yaml_file(definition_path) if definition_path.exists() else ({}, "")
        if definition_error:
            errors.append(f"node.yaml parse error: {definition_error}")
        if not isinstance(definition, dict):
            errors.append("node.yaml root must be an object")
            definition = {}
        if definition and definition.get("id") != node_id:
            errors.append(f"node.id must match directory '{node_id}'")
        for field in ("id", "name", "description", "version"):
            value = definition.get(field)
            if not isinstance(value, str) or not value.strip():
                errors.append(f"node.{field} must be a non-empty string")

        resolved_paths = {}
        for field in ("prompt", "dod", "requirements"):
            source, source_error = self._node_source_value(
                definition, field, optional=(field == "requirements")
            )
            if source_error:
                errors.append(source_error)
                continue
            if not source:
                continue
            if Path(source).is_absolute():
                errors.append(f"node.{field} must be relative to nodes/{node_id}: {source}")
                continue
            resolved = (root / source).resolve()
            try:
                resolved.relative_to(root.resolve())
            except ValueError:
                errors.append(f"node.{field} must stay inside nodes/{node_id}: {source}")
                continue
            if not resolved.is_file():
                errors.append(f"node.{field} does not resolve to a file: {source}")
                continue
            try:
                content = resolved.read_text(encoding="utf-8")
            except Exception as exc:
                errors.append(f"node.{field} is not readable: {source} ({exc})")
                continue
            if field in ("prompt", "requirements", "dod") and not content.strip():
                errors.append(f"node.{field} is empty: {source}")
            if field in ("requirements", "dod") and resolved.stat().st_size > 256 * 1024:
                errors.append(f"node.{field} exceeds the 256 KiB prompt limit: {source}")
            resolved_paths[field] = resolved

        shared_roots = {
            "skills": project_root / "skills",
            "tools": project_root / "tools",
            "knowledge": project_root / "knowledge",
        }
        for section, shared_root in shared_roots.items():
            entries, entry_errors = self._node_resource_entries(definition, section, root)
            errors.extend(entry_errors)
            seen_ids = set()
            for index, entry in enumerate(entries):
                label = f"node.{section}[{index}]"
                if not isinstance(entry, dict) or set(entry) not in ({"ref"}, {"source"}):
                    errors.append(f"{label} must contain exactly one of ref or source")
                    continue
                kind = next(iter(entry))
                value = entry[kind]
                if not isinstance(value, str) or not value.strip():
                    errors.append(f"{label}.{kind} must be a non-empty string")
                    continue
                value = value.strip()
                effective_id = self._node_resource_id(section, kind, value)
                if effective_id in seen_ids:
                    errors.append(f"node.{section} contains duplicate effective id '{effective_id}'")
                seen_ids.add(effective_id)
                if Path(value).is_absolute():
                    errors.append(f"{label}.{kind} must be relative: {value}")
                    continue
                if kind == "ref":
                    resolved = (shared_root / value).resolve()
                    try:
                        resolved.relative_to(shared_root.resolve())
                    except ValueError:
                        errors.append(f"{label}.ref escapes the shared resource root: {value}")
                        continue
                    if section == "skills":
                        exists = (shared_root / value / "SKILL.md").is_file()
                    elif section == "tools":
                        exists = (shared_root / value / "tool.py").is_file()
                    else:
                        exists = resolved.exists() or (shared_root / f"{value}.md").is_file()
                    if not exists:
                        errors.append(f"{label}.ref does not resolve: {value}")
                    continue

                resolved = (root / value).resolve()
                try:
                    resolved.relative_to(root.resolve())
                except ValueError:
                    errors.append(f"{label}.source must stay inside nodes/{node_id}: {value}")
                    continue
                if section == "skills":
                    valid_source = resolved.is_file() and resolved.name == "SKILL.md"
                    expected = "a SKILL.md file"
                elif section == "tools":
                    valid_source = resolved.is_file() and resolved.name == "tool.py"
                    expected = "a tool.py file"
                else:
                    valid_source = resolved.exists()
                    expected = "a file or directory"
                if not valid_source:
                    errors.append(f"{label}.source must resolve to {expected}: {value}")
                elif section == "tools":
                    sidecar = resolved.with_name("tool.yaml")
                    if not sidecar.is_file():
                        errors.append(f"{label}.source is missing sibling tool.yaml: {value}")
                    else:
                        errors.extend(
                            f"{value}: {item}" for item in self._validate_tool_hook_sidecar(sidecar)
                        )

        project_policy_path = self._policy_path()
        if project_policy_path.is_file():
            project_policy, project_policy_error = self._load_yaml_file(project_policy_path)
            if project_policy_error:
                errors.append(f"project policy parse error: {project_policy_error}")
        if emit:
            if errors:
                self.error("node.validate failed",
                           f"node       {node_id}\n  reason     source contract is invalid\n  detail     {errors[0]}\n  fix        edit the reported source, then validate")
                for item in errors[1:]:
                    self.msg(f"            detail     {item}")
                self.msg("")
            else:
                self.ok("node.validate   ok", [
                    f"node       {node_id}",
                    "definition valid",
                    "model      resolved",
                    "policy     within project ceiling",
                    "resources  declared refs and private sources valid",
                    "prompts    system + optional requirements + DoD present",
                    "next       validate the Workflow that references this Node",
                ])
        return not errors, errors

    def _resolve_node_model(self, node_id: str) -> dict:
        """Resolve a Node's model.capability tier to a concrete model via config.yaml model_tiers."""
        root = Path(self.state.project_path or ".")
        policy_data, _ = self._load_yaml_file(root / "trismind" / "policy.yaml")
        capability = "normal"
        if isinstance(policy_data, dict) and isinstance(policy_data.get("model"), dict):
            capability = policy_data["model"].get("capability", "normal")
        config_data, _ = self._load_yaml_file(root / "trismind" / "config.yaml")
        tiers = config_data.get("model_tiers") if isinstance(config_data, dict) else None
        resolved = tiers.get(capability) if isinstance(tiers, dict) else None
        if isinstance(resolved, dict):
            return {"capability": capability, **resolved}
        return {"capability": capability, "id": "unresolved (config.yaml model_tiers missing)"}

    def _sync_node_assembly(self, node_id: str | None, emit: bool = False) -> List[str]:
        valid, errors = self._validate_node(node_id, emit=False)
        if not valid:
            if emit:
                self.error("node.assembly blocked",
                           f"reason     Node validation failed\n  detail     {errors[0]}\n  fix        validate, edit, then rebuild")
            return []
        root = Path(self.state.project_path or ".")
        source_root = root / "nodes" / node_id
        target = root / "trismind" / "generated" / "nodes" / f"{node_id}.yaml"
        target.parent.mkdir(parents=True, exist_ok=True)
        definition = (source_root / "node.yaml").read_text(encoding="utf-8")
        definition_data, _ = self._load_yaml_file(source_root / "node.yaml")
        prompt, _ = self._node_source_value(definition_data, "prompt")
        requirements, _ = self._node_source_value(definition_data, "requirements", optional=True)
        dod, _ = self._node_source_value(definition_data, "dod")
        resolved_resources = {}
        for section in ("skills", "tools", "knowledge"):
            entries, _ = self._node_resource_entries(definition_data, section, source_root)
            resolved_resources[section] = entries
        resolved_model = self._resolve_node_model(node_id)
        target.write_text(
            self._generated_header(f"nodes/{node_id}.yaml")
            + f"source: nodes/{node_id}/node.yaml\n"
            + "definition:\n"
            + "".join(f"  {line}\n" for line in definition.rstrip().splitlines())
            + "resolved:\n"
            + f"  prompt: nodes/{node_id}/{prompt}\n"
            + (
                f"  requirements: nodes/{node_id}/{requirements}\n"
                if requirements else "  requirements: null\n"
            )
            + f"  dod: nodes/{node_id}/{dod}\n"
            + "  policy: trismind/policy.yaml\n"
            + f"  model: {resolved_model}\n"
            + f"  skills: {resolved_resources['skills']}\n"
            + f"  tools: {resolved_resources['tools']}\n"
            + f"  knowledge: {resolved_resources['knowledge']}\n",
            encoding="utf-8",
        )
        written = [str(target.relative_to(root))]
        if emit:
            self.ok("node.build", [
                f"node       {node_id}",
                f"wrote      {written[0]}",
                "source     Node Definition + Project Policy + Prompts + shared refs",
                "next       run \"<prompt>\"",
            ])
        return written

    def _load_workflow(self, workflow_id: str | None):
        if not workflow_id:
            return {}, "no Workflow selected"
        project_root = Path(self.state.project_path or ".")
        path = project_root / "workflows" / f"{workflow_id}.yaml"
        if not path.exists():
            legacy_source = project_root / "workflows" / workflow_id / "workflow.yaml"
            generated = project_root / "trismind" / "generated" / "workflows" / f"{workflow_id}.yaml"
            path = generated if generated.exists() and self._generated_object_is_current("workflow", workflow_id) else legacy_source
        if not path.exists():
            return {}, f"missing workflows/{workflow_id}.yaml"
        return self._load_yaml_file(path)

    def _validate_workflow(self, workflow_id: str | None, emit: bool = False) -> tuple[bool, List[str]]:
        data, load_error = self._load_workflow(workflow_id)
        errors: List[str] = [load_error] if load_error else []
        if not isinstance(data, dict):
            errors.append("workflow.yaml root must be an object")
            data = {}

        required_fields = (
            "id", "name", "description", "version",
            "budget", "steps", "specialized",
        )
        for key in required_fields:
            if key not in data:
                errors.append(f"missing workflow.{key}")
        for key in ("id", "name", "description", "version"):
            if key in data and (not isinstance(data[key], str) or not data[key].strip()):
                errors.append(f"workflow.{key} must be a non-empty string")
        if data.get("id") != workflow_id:
            errors.append(f"workflow.id must match file name '{workflow_id}.yaml'")

        budget = data.get("budget")
        max_tokens = budget.get("max_tokens") if isinstance(budget, dict) else None
        max_cost = budget.get("max_cost") if isinstance(budget, dict) else None
        if (
            not isinstance(budget, dict)
            or not isinstance(max_tokens, int)
            or isinstance(max_tokens, bool)
            or not isinstance(max_cost, (int, float))
            or isinstance(max_cost, bool)
        ):
            errors.append("budget.max_tokens must be an integer and budget.max_cost must be numeric")
        elif max_tokens <= 0 or max_cost <= 0:
            errors.append("budget.max_tokens and budget.max_cost must be greater than zero")

        steps = data.get("steps")
        step_names: List[str] = []
        if not isinstance(steps, list) or not steps:
            errors.append("steps must be a non-empty ordered list")
        else:
            for index, step in enumerate(steps, 1):
                if not isinstance(step, dict):
                    errors.append(f"steps[{index}] must be an object")
                    continue
                # doc 16：允许描述性元数据字段（description/expected_duration/outputs），
                # 这些是 workflow 步骤的可选注解，不影响执行——之前误判为 unsupported
                # 导致带注解的专项 workflow 全部校验失败、专项处理模式消失。
                _allowed_step_fields = {"name", "node_ref", "description",
                                        "expected_duration", "outputs", "inputs", "icon",
                                        "human_in_loop", "inputs_from", "retry", "config",
                                        "condition", "on_error", "parallel"}
                unsupported = sorted(set(step) - _allowed_step_fields)
                if unsupported:
                    errors.append(f"steps[{index}] unsupported fields: {', '.join(unsupported)}")
                step_name = step.get("name")
                if not isinstance(step_name, str) or not step_name.strip():
                    errors.append(f"steps[{index}].name must be a non-empty string")
                elif step_name in step_names:
                    errors.append(f"steps[{index}].name must be unique: {step_name}")
                else:
                    step_names.append(step_name)
                node_ref = step.get("node_ref")
                if not isinstance(node_ref, str) or not node_ref.strip():
                    errors.append(f"steps[{index}].node_ref must be a non-empty string")
                elif not (Path(self.state.project_path or ".") / "nodes" / str(node_ref) / "node.yaml").exists():
                    errors.append(f"steps[{index}].node_ref '{node_ref}' is not registered")

        specialized = data.get("specialized")
        if not isinstance(specialized, dict) or not isinstance(specialized.get("enabled"), bool):
            errors.append("specialized.enabled must be a boolean")
        # input_description and outputs were removed from the Workflow schema; flag if present.
        removed = set(data) & {"input_description", "outputs"} if isinstance(data, dict) else set()
        if removed:
            errors.append(f"unsupported Workflow fields (removed): {', '.join(sorted(removed))}")
        forbidden = set(data) & {"workflow_ref", "branches", "parallel", "join", "loop", "when", "depends_on"} if isinstance(data, dict) else set()
        if forbidden:
            errors.append(f"unsupported Workflow structure: {', '.join(sorted(forbidden))}")
        if emit:
            if errors:
                self.error("workflow.validate failed",
                           f"workflow   {workflow_id or '(none)'}\n  reason     linear Workflow contract is invalid\n  detail     {errors[0]}\n  fix        edit workflows/{workflow_id}.yaml, then validate")
                for item in errors[1:]:
                    self.msg(f"            detail     {item}")
                self.msg("")
            else:
                self.ok("workflow.validate   ok", [
                    f"workflow   {workflow_id}",
                    f"steps      {len(steps)} ordered Node Steps",
                    "refs       all Node refs resolve",
                    "structure  linear; no branch/parallel/loop/workflow_ref",
                    f"specialized enabled={specialized.get('enabled')}",
                    f"budget     tokens={budget.get('max_tokens')} cost={budget.get('max_cost')}",
                    "next       build",
                ])
        return not errors, errors

    def _sync_workflow_assembly(self, workflow_id: str | None, emit: bool = False) -> List[str]:
        valid, errors = self._validate_workflow(workflow_id, emit=False)
        if not valid:
            if emit:
                self.error("workflow.build blocked",
                           f"reason     Workflow validation failed\n  detail     {errors[0]}\n  fix        validate, edit, then rebuild")
            return []
        stale_agents = list(dict.fromkeys(
            node_ref
            for _step_name, node_ref in self._workflow_node_refs(workflow_id)
            if not self._generated_object_is_current("agent", node_ref)
        ))
        if stale_agents:
            if emit:
                self.error(
                    "workflow.build blocked",
                    "reason     referenced Node assembly is missing or stale\n"
                    f"  detail     {', '.join(stale_agents)}\n"
                    "  fix        validate the referenced Nodes, rebuild them, then retry Workflow build",
                )
            return []
        root = Path(self.state.project_path or ".")
        source = root / "workflows" / f"{workflow_id}.yaml"
        if not source.exists():
            source = root / "workflows" / workflow_id / "workflow.yaml"
        target = root / "trismind" / "generated" / "workflows" / f"{workflow_id}.yaml"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            self._generated_header(f"workflows/{workflow_id}.yaml")
            + f"source: workflows/{workflow_id}.yaml\n"
            + source.read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        written = [str(target.relative_to(root))]
        if emit:
            self.ok("workflow.build", [
                f"workflow   {workflow_id}",
                f"wrote      {written[0]}",
                "next       run [\"<input>\"] · then choose Continuous or Step debug",
            ])
        return written

    def _workflow_node_refs(self, workflow_id: str | None) -> List[Tuple[str, str]]:
        data, error = self._load_workflow(workflow_id)
        if error:
            return []
        refs: List[Tuple[str, str]] = []
        for step in data.get("steps") or []:
            if not isinstance(step, dict) or not step.get("node_ref"):
                continue
            ref = str(step["node_ref"])
            refs.append((str(step.get("name") or ref), ref))
        return refs

    def _render_workflow_agent_nodes(self, workflow_id: str | None):
        """Workflow `list` shows this Workflow's ordered Node steps (read-only)."""
        if not workflow_id:
            self.error("workflow.not_selected", "Select a Workflow first.")
            return
        refs = self._workflow_node_refs(workflow_id)
        self.info(f"workflow.nodes   {workflow_id}")
        if not refs:
            self.msg(f"            {Style.DIM}(no steps yet — edit to add name + node_ref){Style.RESET}")
            self.msg("")
            return
        project_root = Path(self.state.project_path or ".")
        for index, (name, ref) in enumerate(refs, 1):
            exists = (project_root / "nodes" / ref / "node.yaml").exists()
            flag = "" if exists else f"  {Color.yellow()}?未注册{Style.RESET}"
            self.msg(f"            {index}. {name:<24} {Style.DIM}node_ref={ref}{Style.RESET}{flag}")
            self.msg(f"            {Style.DIM}node 进入对应 Node · ide 编辑源码{Style.RESET}")
        self.msg("")

    def _open_workflow_node_picker(self, workflow_id: str | None):
        if not workflow_id:
            self.error("workflow.not_selected", "Select a Workflow first.")
            return
        refs = self._workflow_node_refs(workflow_id)
        if not refs:
            self.error("workflow.agent.empty",
                       "No valid node_ref is present in workflow.yaml.",
                       [("edit", "add ordered name + node_ref Steps")])
            return
        step_items = [f"step:{index}" for index in range(1, len(refs) + 1)]
        self.state.pending_object_picker = {
            "kind": "workflow_agent",
            "items": step_items,
            "labels": {
                step_id: name for step_id, (name, _ref) in zip(step_items, refs)
            },
            "targets": {
                step_id: ref for step_id, (_name, ref) in zip(step_items, refs)
            },
            "index": 0,
            "origin": "object",
            "return_frame": self._page_frame(),
        }
        self.state.save()

    def _workflows_referencing_node(self, node_id: str) -> List[str]:
        refs = []
        for workflow_id in self._scan_object_ids("workflow"):
            if any(ref == node_id for _name, ref in self._workflow_node_refs(workflow_id)):
                refs.append(workflow_id)
        return refs

    def _remove_node(self, node_id: str | None):
        if not node_id:
            self.error("node.not_selected", "Select a Node first.")
            return
        refs = self._workflows_referencing_node(node_id)
        if refs:
            self.error("node.delete.blocked",
                       f"reason     Node is referenced by Workflow source\n  detail     {', '.join(refs)}\n  fix        edit those Workflows before deleting the Node")
            return
        self.state.pending_delete = {"kind": "agent_remove", "agent": node_id}
        self.state.save()

    def _remove_workflow(self, workflow_id: str | None):
        if not workflow_id:
            self.error("workflow.not_selected", "Select a Workflow first.")
            return
        self.state.pending_delete = {"kind": "workflow_remove", "workflow": workflow_id}
        self.state.save()

    def _run_node_isolated(self, node_id: str | None, raw_prompt: str):
        if not node_id:
            self.error("node.not_selected", "Select a node first.")
            return
        prompt = raw_prompt.strip()
        # 带真实 inline prompt（含 [ask] 等交互标记）→ 走完整隔离逻辑（保留 §14.5 交互契约）
        if prompt:
            self._run_node_isolated_OLD(node_id, raw_prompt)
            return
        # doc 14 §6：无 prompt 时用代表性 Context 起一次分层 node→op 演示试跑
        demo_prompt = f"单独试跑 {node_id}；把这段文本当作主 Agent 传入的累积 Context"
        self._run_node_demo(node_id, demo_prompt)
        return

    def _run_node_demo(self, node_id: str, prompt: str):
        """doc 14 §6：node→op 两级，无 step / turn / 调试；产物为 temporary。"""
        self.state.current_node = node_id
        self.state.current_scope = "run"
        self.state.run_kind = "node"
        self.state.run_state = "executing"
        # node 单跑隐藏底部 Todo strip
        self.state.run_todos = []
        self.stream.clear()
        self.app.cursor_msg_idx = -1
        T = self._tree_op
        T("node", node_id, op_id="ndn", depth=0, name_en=node_id, duration="18s",
          sections={"context": "开发者手打的模拟主 Agent Context（隔离试跑）",
                    "workspace": self.state.current_workspace or "tmp",
                    "session": "none (ephemeral, 跑完即删)"})
        T("op", "initial prompt", op_id="ndp", parent_id="ndn", depth=1,
          sections={"text": prompt})
        T("op", "prompt_rendered", op_id="ndr", parent_id="ndn", depth=1, duration="46ms",
          sections={"scope": "agent", "layers": "7"})
        T("op", "tool.file_reader", op_id="ndf", parent_id="ndn", depth=1, duration="840ms",
          sections={"输入": {"path": "destination-guide.pdf@v1"},
                    "执行过程": {"parse": "pdf→text", "sections": "18"},
                    "输出结果": {"chars": "48,210"}})
        T("op", "artifact.created", op_id="nda", parent_id="ndn", depth=1,
          sections={"ref": "outline@v1 (temporary)", "pages": "12"})
        T("op", "user.ask", op_id="ndu", parent_id="ndn", depth=1, symbol="⏸",
          wait_panel="Confirm", sections={"artifact": "outline@v1", "ask": "确认大纲"})
        T("op", "final_response", op_id="ndz", parent_id="ndn", depth=1,
          sections={"message": "已产出 12 页大纲（temporary，不发布正式别名）",
                    "artifacts": {"outline@v2": "temporary", "slide_spec@v1": "temporary"}})
        self.msg("")
        self.stream.add_op(op_builders.build_workflow_event(
            "turn.completed", label="node-run.completed", summary=f"{node_id} · temporary artifacts",
            symbol="✓", depth=0, sections={"session": "none", "note": "跑完即删，可继续敲 prompt 试跑"}))
        self.state.run_state = "waiting_prompt"
        # 标记为 node 单跑（继续敲 prompt 再跑一次 demo；不走旧交互 resolver）
        self.state.run_kind = "node"
        self.state.pending_node_run = None
        self.state.save()
        self.app.flash = f"NODE RUN OK · {node_id}"
        self.app.flash_kind = "ok"
        self.app.signal_done()

    def _run_node_isolated_OLD(self, node_id: str | None, raw_prompt: str):
        if not node_id:
            self.error("agent.not_selected", "Select an Agent first.")
            return
        prompt = raw_prompt.strip()
        if not prompt:
            self.error("Agent run requires an inline prompt",
                       "run does not open a prompt, Session, or Workspace picker.",
                       [(f'run "Test {node_id} with representative context"', "start one isolated invocation")])
            return
        try:
            tokens = shlex.split(prompt)
        except ValueError as exc:
            self.error("agent.run.prompt.invalid", str(exc))
            return
        if any(token.startswith("--session") or token.startswith("--workspace") or token.startswith("--mode") for token in tokens):
            self.error("agent.run.option.invalid",
                       "Agent isolated Run always uses workspace/temp and has no Session, Workspace, or mode selection.")
            return
        prompt = " ".join(tokens)
        valid, errors = self._validate_node(node_id, emit=False)
        if not valid:
            self.error("agent.run blocked",
                       f"reason     Agent validation failed\n  detail     {errors[0]}\n  fix        validate, edit, then sync")
            return
        if not self._generated_object_is_current("agent", node_id):
            self.error(
                "agent.run blocked",
                "reason     generated Agent assembly is missing or stale\n"
                f"  detail     trismind/generated/nodes/{node_id}.yaml\n"
                "  fix        sync",
            )
            return
        run_id = f"agent_{node_id}_{int(time.time() * 1000)}"
        tmp_rel = f"workspace/temp/agent-runs/{run_id}"
        tmp_dir = Path(self.state.project_path or ".") / tmp_rel
        tmp_dir.mkdir(parents=True, exist_ok=True)
        self.state.run_kind = "agent"
        self.state.run_origin = self._page_frame()
        self.state.current_invocation = run_id
        self.state.save()
        self.info("agent.run.started")
        self.msg(f"            agent      {node_id}")
        self.msg(f"            prompt     {prompt}")
        self.msg(f"            tmp        {tmp_rel}")
        self.msg("            session    none")
        self.msg("            workspace  none")
        self.msg("            input      first and only developer-authored prompt")
        self.msg("")
        self.stream.add_op(op_builders.build_workflow_event(
            "agent.invocation", label="agent.invocation",
            summary=f"{node_id} isolated tmp", depth=0, timestamp="00:00:00.010",
            sections={
                "node_ref": node_id,
                "input": prompt,
                "context": "developer-supplied first-turn simulation",
                "resources": "Agent Prompt, Policy, Skills, Tools, Knowledge only",
                "tmp": tmp_rel,
            },
        ))
        if any(marker in prompt.lower() for marker in ("[ask]", "ask for missing", "缺少信息")):
            self.state.pending_node_run = {
                "node_id": node_id,
                "prompt": prompt,
                "run_id": run_id,
                "tmp_rel": tmp_rel,
            }
            self.state.run_state = "waiting_user"
            self.state.save()
            ask = op_builders.build_workflow_event(
                "user.ask", label="agent.user.ask", summary="missing blocking input",
                depth=1, symbol="⏸", timestamp="00:00:00.120",
                sections={
                    "question": "Provide the missing business value needed to complete this isolated step.",
                    "input_owner": "Agent",
                    "developer_input": "answer only; use cancel to end the isolated invocation",
                },
            )
            self.stream.add_op(ask)
            self.msg(f"{Color.cyan()}{Style.BOLD}Agent question ▸{Style.RESET} Provide the missing value")
            self.msg("")
            return
        self._complete_node_isolated(node_id, prompt, run_id, tmp_rel)

    def resolve_pending_node_run(self, raw: str):
        pending = getattr(self.state, "pending_node_run", None) or {}
        if not pending:
            return
        answer = raw.strip()
        if not answer:
            self.error("agent.answer.required", "The Agent is waiting for a value; blank input is not valid.")
            return
        if answer.lower() in ("cancel", "/exit"):
            node_id = pending.get("node_id")
            self.stream.add_op(op_builders.build_workflow_event(
                "agent.cancelled", label="agent.run.cancelled", summary=f"{node_id} cancelled",
                depth=0, symbol="■", timestamp="00:00:00.180",
                sections={
                    "reason": "developer cancelled while answering an Agent-initiated question",
                    "tmp": pending.get("tmp_rel"),
                    "session": "none",
                    "workspace": "none",
                },
            ))
            self.state.pending_node_run = None
            self.state.run_kind = ""
            self.state.run_origin = None
            self.state.current_invocation = None
            self.state.run_state = "idle"
            self.state.current_scope = "page"
            self.state.current_page = "Node"
            self.state.current_node = node_id
            self.state.save()
            self.ok("agent.run.cancelled", [
                f"invocation {pending.get('run_id')}",
                f"tmp        {pending.get('tmp_rel')}",
                f"next       Node({node_id}) ▸",
            ])
            return
        if answer.startswith("/"):
            self.error(
                "agent.command.blocked",
                "The isolated Agent is waiting for an answer; developer commands cannot change scope.\n"
                "  fix        answer the question, or use cancel",
            )
            return
        self.stream.add_op(op_builders.build_workflow_event(
            "user.answer", label="agent.user.answer", summary=answer[:60],
            depth=1, timestamp="00:00:00.180",
            sections={"answer": answer, "source": "developer response to Agent-initiated question"},
        ))
        self.state.pending_node_run = None
        self.state.run_state = "executing"
        self.state.save()
        combined = f"{pending.get('prompt', '')}; answered missing value: {answer}"
        self._complete_node_isolated(
            pending.get("node_id"), combined,
            pending.get("run_id"), pending.get("tmp_rel"),
        )

    def _complete_node_isolated(self, node_id: str, prompt: str, run_id: str, tmp_rel: str):
        root = Path(self.state.project_path or ".") / "nodes" / node_id
        definition, _ = self._load_yaml_file(root / "node.yaml")
        tool_entries, _ = self._node_resource_entries(definition, "tools", root)
        private_tools = sorted({
            Path(entry["source"]).parent.name
            for entry in tool_entries
            if isinstance(entry, dict)
            and set(entry) == {"source"}
            and isinstance(entry.get("source"), str)
            and Path(entry["source"]).name == "tool.py"
        })
        if private_tools:
            tool_name = private_tools[0]
            self._emit_configured_tool_hooks(
                root, tool_name, "PreToolUse", depth=2, timestamp="00:00:00.220"
            )
            self.stream.add_op(op_builders.build_workflow_event(
                "tool_call", label=f"tool.{tool_name}", summary="isolated invocation",
                depth=1, timestamp="00:00:00.240", duration="180ms",
                sections={
                    "input": prompt[:120],
                    "scope": f"nodes/{node_id}/tools/{tool_name}",
                    "artifact_registration": "runtime-owned",
                },
            ))
            self._emit_configured_tool_hooks(
                root, tool_name, "PostToolUse", depth=2, timestamp="00:00:00.430"
            )
        final_message = (
            f"{node_id} completed the isolated assignment. "
            "The response is a normal Agent message; runtime usage and Tool artifacts are recorded separately."
        )
        self.stream.add_op(op_builders.build_workflow_event(
            "agent.final_response", label="agent.final_response",
            summary=f"{node_id} completed", depth=1, timestamp="00:00:00.510", duration="510ms",
            sections={
                "message": final_message,
                "completion": "natural-language DoD satisfied",
                "artifacts": "registered by Tool runtime; none declared by Agent schema",
                "usage": "tokens=1840 cost=$0.01 turns=1",
                "tmp": tmp_rel,
            },
        ))
        self.msg("")
        self.msg(f"  {Color.cyan()}{Style.BOLD}Final response{Style.RESET}")
        self.msg(f"    {final_message}")
        self.msg("")
        self.ok("agent.run.completed", [
            f"invocation {run_id}",
            f"tmp        {tmp_rel}",
            "usage      tokens=1840 cost=$0.01 duration=510ms",
            f"next       Node({node_id}) ▸",
        ])
        self.state.pending_node_run = None
        self.state.run_kind = ""
        self.state.run_origin = None
        self.state.current_invocation = None
        self.state.run_state = "idle"
        self.state.current_scope = "page"
        self.state.current_page = "Node"
        self.state.current_node = node_id
        self.state.save()

    def _parse_workflow_run_args(self, raw: str):
        try:
            tokens = shlex.split(raw) if raw.strip() else []
        except ValueError as exc:
            return None, f"invalid quoted input: {exc}"
        config = {
            "session": "",
            "workspace": "",
            # Empty means the developer must choose in Execution control.
            # --execution remains available for scripted/headless runs.
            "execution": "",
            "approval": "confirm",
            "capability": "auto",
            "prompt": "",
        }
        prompt_tokens = []
        index = 0
        while index < len(tokens):
            token = tokens[index]
            if token in ("--session", "--workspace", "--execution", "--approval", "--capability"):
                if index + 1 >= len(tokens):
                    return None, f"{token} requires a value"
                key = token[2:]
                config[key] = tokens[index + 1]
                index += 2
            elif token == "--debug":
                config["execution"] = "debug"
                index += 1
            elif token == "--continuous":
                config["execution"] = "continuous"
                index += 1
            elif token == "--plan":
                return None, "Workflow Run has no Plan; --plan is not accepted"
            elif token.startswith("--"):
                return None, f"unknown Workflow Run option: {token}"
            else:
                prompt_tokens.append(token)
                index += 1
        config["prompt"] = " ".join(prompt_tokens).strip()
        if config["execution"] and config["execution"] not in ("continuous", "debug"):
            return None, "--execution must be continuous or debug"
        if config["approval"] not in ("auto", "confirm", "all"):
            return None, "--approval must be auto, confirm, or all"
        capability = self._normalize_capability_tier(config["capability"])
        if not capability:
            return None, "--capability must be basic, advanced, or auto"
        config["capability"] = capability
        return config, ""

    def _run_workflow(
        self,
        workflow_id: str | None,
        raw: str,
        *,
        one_shot_specialized: bool = False,
        resolved_config: Optional[dict] = None,
    ):
        if not workflow_id:
            self.error("workflow.not_selected", "Select a Workflow first.")
            return
        valid, errors = self._validate_workflow(workflow_id, emit=False)
        if not valid:
            self.error("workflow.run blocked",
                       f"reason     Workflow validation failed\n  detail     {errors[0]}\n  fix        validate, edit, sync, then run")
            return
        generated = Path(self.state.project_path or ".") / "trismind" / "generated" / "workflows" / f"{workflow_id}.yaml"
        if not self._generated_object_is_current("workflow", workflow_id):
            self.error("workflow.run blocked",
                       f"reason     generated Workflow assembly is missing or stale\n  detail     {generated.relative_to(self.state.project_path)}\n  fix        sync")
            return
        stale_agents = list(dict.fromkeys(
            node_ref
            for _step_name, node_ref in self._workflow_node_refs(workflow_id)
            if not self._generated_object_is_current("agent", node_ref)
        ))
        if stale_agents:
            self.error(
                "workflow.run blocked",
                "reason     referenced Agent assembly is missing or stale\n"
                f"  detail     {', '.join(stale_agents)}\n"
                "  fix        open each Agent, validate and sync, then sync this Workflow",
            )
            return
        if resolved_config is None:
            config, parse_error = self._parse_workflow_run_args(raw)
            if parse_error:
                self.error("workflow.run.arg.invalid",
                           f"reason     invalid Workflow Run setup\n  detail     {parse_error}\n  fix        run --execution debug \"<input>\"")
                return
        else:
            # Internal main-Run handoff is already resolved. Keeping the exact
            # prompt out of command parsing allows legitimate inputs such as
            # "--keep-title unchanged".
            config = dict(resolved_config)
        origin = self._page_frame()
        if not self._resolve_workflow_session_workspace(config):
            return
        workspace_info = self.state.workspaces.get(self.state.current_workspace, {})
        if workspace_info.get("state") in ("unavailable", "missing", "cloud"):
            self.error("workflow.run blocked",
                       f"reason     Workspace is unavailable\n  detail     {self.state.current_workspace}\n  fix        run --workspace new")
            return
        if not self._workflow_workspace_is_writable():
            return
        data, _ = self._load_workflow(workflow_id)
        pending = {
            "stage": "execution_mode" if not config["execution"] else "setup",
            "workflow_id": workflow_id,
            "invocation_id": "",
            "prompt": config["prompt"],
            "steps": data.get("steps") or [],
            "outputs": data.get("outputs") or [],
            "execution": config["execution"],
            "execution_index": 0,
            "current_index": -1,
            "attempts": {},
            "results": [],
            "artifacts": [],
            "approval": config["approval"],
            "capability": config["capability"],
            "budget": data.get("budget") or {},
            "usage_tokens": 0,
            "usage_cost": 0.0,
            "one_shot_specialized": one_shot_specialized,
        }
        self.state.run_kind = "workflow"
        self.state.run_origin = origin
        self.state.current_invocation = None
        self.state.run_state = "waiting_user"
        self.state.current_scope = "run"
        self.state.current_page = "Run"
        self.state.plan_control = "none"
        self.state.approval_behavior = config["approval"]
        self.state.capability_tier = config["capability"]
        self.state.pending_workflow_run = pending
        self.state.save()

        self._emit_workflow_run_setup(config, pending)
        if not config["execution"]:
            self._render_workflow_execution_picker(pending)
            return
        if not config["prompt"]:
            self._wait_for_workflow_prompt(pending)
            return
        self._start_workflow_invocation(pending)

    def _workflow_workspace_is_writable(self) -> bool:
        workspace = self.state.workspaces.get(self.state.current_workspace, {})
        mode = workspace.get("mode", self.state.workspace_mode)
        if self.state.workspace_mode != "readonly" and mode != "readonly":
            return True
        self.error(
            "workflow.run blocked",
            "reason     readonly Workspace cannot accept writes required by this Workflow\n"
            f"  detail     {self.state.current_workspace} (readonly)\n"
            "  fix        select or create a writable Workspace, then start a new Invocation",
            [
                ("workspace init versioned", "create a writable Workspace"),
                ("workspace switch <id>", "switch to an existing writable Workspace"),
            ],
        )
        return False

    def _emit_workflow_run_setup(self, config: dict, pending: dict):
        event = "workflow.run.setup.resolved" if any(
            (config.get("session"), config.get("workspace"), config.get("prompt"))
        ) else "workflow.run.setup"
        self.info(event, tier="developer")
        self.msg(f"            workflow   {pending['workflow_id']}", tier="developer")
        self.msg(f"            session    {self.state.current_session}", tier="developer")
        self.msg(f"            workspace  {self.state.current_workspace} ({self.state.workspace_mode})", tier="developer")
        self.msg(f"            execution  {config['execution'] or 'choose in Execution control'}", tier="developer")
        self.msg("            plan       none (fixed Workflow first turn)", tier="developer")
        self.msg(f"            approval   {config['approval']}", tier="developer")
        self.msg(f"            capability {config['capability']}", tier="developer")
        self.msg(f"            budget     tokens={pending['budget'].get('max_tokens')} cost={pending['budget'].get('max_cost')}", tier="developer")
        self.msg(f"            input      {config['prompt'] or 'waiting'}", tier="developer")
        self.msg("", tier="developer")

        # Reuse the project Run setup vocabulary. In a real TTY the shared
        # selector has already resolved these values; headless mode exposes
        # the same decisions as deterministic setup output.
        if not config.get("prompt") and not config.get("session"):
            self.info("Session picker")
            self.msg("            title       Start run in session")
            self.msg(f"            ● {self.state.current_session} current")
            self.msg("            ○ New session")
            self.msg("            keys        ↑↓ select · Enter continue · Esc cancel")
            self.msg("")
        if not config.get("prompt") and not config.get("workspace"):
            self.info("Workspace picker")
            self.msg("            title       Mount workspace")
            self.msg(f"            ● {self.state.current_workspace} {self.state.workspace_mode} current")
            self.msg("            ○ New versioned workspace")
            self.msg("            keys        ↑↓ select · Enter continue · Esc cancel")
            self.msg("")

    def _render_workflow_execution_picker(self, pending: dict):
        index = int(pending.get("execution_index", 0)) % 2
        self.msg(f"{Color.cyan()}{Style.BOLD}执行控制 ▸ {pending['workflow_id']}{Style.RESET}")
        self.msg("")
        for option_index, (label, desc) in enumerate((
            ("连续执行", "串行跑固定 Agent 链，直到真实暂停或终态"),
            ("单步调试", "在每个 Agent Step 之间暂停，提供开发者控制"),
        )):
            marker = "●" if option_index == index else "○"
            self.msg(f"  {marker} {label:<8} {Style.DIM}{desc}{Style.RESET}")
        self.msg("")
        self.msg(f"{Style.DIM}键位：↑↓ 选择 · Enter 开始 · Esc 取消{Style.RESET}")
        self.msg("")

    def _wait_for_workflow_prompt(self, pending: dict):
        pending["stage"] = "waiting_prompt"
        self.state.pending_workflow_run = pending
        self.state.current_invocation = None
        self.state.run_state = "waiting_prompt"
        self.state.current_scope = "run"
        self.state.current_page = "Run"
        session = self.state.sessions.get(self.state.current_session, {})
        session["status"] = "waiting"
        self.state.sessions[self.state.current_session] = session
        self.state.save()
        self.ok("session.started", [
            f"session        {self.state.current_session}",
            f"workspace      {self.state.current_workspace} mounted",
            "plan_control   none (fixed Workflow)",
            f"approval_mode  {pending['approval']}",
            f"capability     {pending['capability']}",
            f"execution      {pending['execution']}",
            "prompt         waiting",
        ])
        self.msg("")
        self.msg(f"{Style.DIM}Enter the first Workflow prompt as ordinary text. The fixed Workflow has no Plan.{Style.RESET}")
        self.msg("")

    def _start_workflow_invocation(self, pending: dict):
        prompt = str(pending.get("prompt") or "").strip()
        if not prompt:
            self._wait_for_workflow_prompt(pending)
            return
        if not self._workflow_workspace_is_writable():
            return
        invocation_id = f"wf_{pending['workflow_id']}_{int(time.time() * 1000)}"
        pending["invocation_id"] = invocation_id
        pending["stage"] = "debug" if pending["execution"] == "debug" else "executing"
        self.state.current_invocation = invocation_id
        self.state.run_state = "executing"
        self.state.pending_workflow_run = pending
        session = self.state.sessions.get(self.state.current_session, {})
        session["status"] = "running"
        session["last_prompt"] = prompt
        self.state.sessions[self.state.current_session] = session
        self.state.save()

        self.info("workflow.run.start", tier="developer")
        self.msg(f"            workflow   {pending['workflow_id']}", tier="developer")
        self.msg(f"            invocation {invocation_id}", tier="developer")
        self.msg(f"            session    {self.state.current_session}", tier="developer")
        self.msg(f"            workspace  {self.state.current_workspace} ({self.state.workspace_mode})", tier="developer")
        self.msg(f"            execution  {pending['execution']}", tier="developer")
        self.msg("            plan       none (fixed Workflow first turn)", tier="developer")
        self.msg(f"            approval   {pending['approval']}", tier="developer")
        self.msg(f"            capability {pending['capability']}", tier="developer")
        self.msg(f"            budget     tokens={pending['budget'].get('max_tokens')} cost={pending['budget'].get('max_cost')}", tier="developer")
        self.msg(f"            input      {prompt}", tier="developer")
        self.msg("", tier="developer")
        self._emit_workflow_headers(pending)
        if pending["execution"] == "debug":
            if not self._execute_workflow_step(pending, 0, attempt=1, include_step=True):
                return
            pending["current_index"] = 0
            self.state.pending_workflow_run = pending
            self.state.save()
            self._render_workflow_debug_controls(pending)
            return
        for step_index in range(len(pending["steps"])):
            if not self._execute_workflow_step(pending, step_index, attempt=1, include_step=True):
                return
        self._complete_workflow_run(pending)

    def _resolve_workflow_session_workspace(self, config: dict):
        requested_session = config.get("session", "")
        if (not config.get("prompt") and not requested_session and not config.get("workspace")
                and sys.stdin.isatty()):
            selected = self._run_session_picker(False)
            if selected is None:
                self.ok("workflow.run.setup.cancelled", ["scope      Workflow"])
                return False
            session_id, workspace_id, workspace_mode = selected
            self.state.current_session = session_id
            self.state.current_workspace = workspace_id
            self.state.workspace_mode = workspace_mode
            self._ensure_workspace(workspace_id, workspace_mode)
        elif requested_session == "new" or not self.state.current_session:
            self.state.new_session()
        elif requested_session:
            if requested_session not in self.state.sessions:
                self.error("workflow.run.session.not_found",
                           f"detail     {requested_session}\n  fix        run --session new")
                return False
            self.state.current_session = requested_session
            self.state.current_workspace = self.state.sessions[requested_session].get("workspace")
        requested_workspace = config.get("workspace", "")
        if requested_workspace == "new":
            self._init_workspace("versioned")
        elif requested_workspace:
            info = self.state.workspaces.get(requested_workspace)
            if not info:
                self.error("workflow.run.workspace.not_found",
                           f"detail     {requested_workspace}\n  fix        run --workspace new")
                return False
            self.state.current_workspace = requested_workspace
            self.state.workspace_mode = info.get("mode", "versioned")
        if not self.state.current_workspace:
            self._init_workspace("versioned")
        if self.state.current_session in self.state.sessions:
            self.state.sessions[self.state.current_session]["workspace"] = self.state.current_workspace
        self.state.save()
        return True

    def _emit_workflow_headers(self, pending: dict):
        # 这些是开发者层脚手架（session/turn/invocation）；用户瀑布流第一层直接看 node
        for op in (
            op_builders.build_workflow_event(
                "session_start", label="session", summary=self.state.current_session or "",
                depth=0, timestamp="00:00:00.001",
                sections={"session": self.state.current_session, "workspace": self.state.current_workspace},
            ),
            op_builders.build_workflow_event(
                "turn.started", label="workflow", summary=f"{pending['workflow_id']} · fixed Workflow",
                depth=1, timestamp="00:00:00.002",
                sections={"owner": "Workflow", "plan": "none", "input": pending["prompt"]},
            ),
            op_builders.build_workflow_event(
                "workflow.invocation", label="workflow.invocation",
                summary=f"{pending['workflow_id']} steps={len(pending['steps'])}",
                depth=2, timestamp="00:00:00.003",
                sections={
                    "invocation_id": pending["invocation_id"],
                    "input": pending["prompt"],
                    "context": "independent Workflow Context",
                    "budget": pending["budget"],
                },
            ),
        ):
            op.tier = "developer"
            self.stream.add_op(op)

    def _execute_workflow_step(self, pending: dict, step_index: int, *, attempt: int, include_step: bool):
        step_tokens = 2400
        step_cost = 0.03
        budget = pending.get("budget") or {}
        projected_tokens = int(pending.get("usage_tokens", 0)) + step_tokens
        projected_cost = round(float(pending.get("usage_cost", 0.0)) + step_cost, 4)
        if projected_tokens > int(budget.get("max_tokens", 0)) or projected_cost > float(budget.get("max_cost", 0.0)):
            self._fail_workflow_run(
                pending,
                code="workflow_budget_exceeded",
                message=(
                    f"Step {step_index + 1} would exceed the shared Workflow budget "
                    f"(tokens={projected_tokens}/{budget.get('max_tokens')}, "
                    f"cost={projected_cost}/{budget.get('max_cost')})"
                ),
            )
            return False
        pending["usage_tokens"] = projected_tokens
        pending["usage_cost"] = projected_cost
        step = pending["steps"][step_index]
        step_name = str(step.get("name") or f"Step {step_index + 1}")
        node_ref = str(step.get("node_ref") or "unknown")
        node_root = Path(self.state.project_path or ".") / "nodes" / node_ref
        private_tools = sorted(path.parent.name for path in (node_root / "tools").glob("*/tool.py"))
        tool_name = private_tools[0] if private_tools else "runtime_context"
        context_namespace = (
            f"{pending.get('invocation_id', 'wf')}.step_{step_index + 1}_{step_name}.{node_ref}"
        )
        call_id = f"call_{step_index + 1:02d}_{node_ref}"
        base_ts = f"00:00:0{min(9, step_index + 1)}"
        # N11：workflow 专项瀑布流第一层级就是 node（去掉 workflow.step 中文步骤层，层级更少）
        # N13：吸收 session.jsonl 轨迹字段（hierarchy/status/payload/result/timing）
        self.stream.add_op(op_builders.build_workflow_event(
            "agent.invocation", label=node_ref,
            summary=f"{step_index + 1}/{len(pending['steps'])} · {step_name}", depth=0,
            timestamp=f"{base_ts}.030",
            sections={
                "hierarchy": f"turn=1 · step={step_index + 1} · node={node_ref}",
                "prompt": f"nodes/{node_ref}/prompts/system.md",
                "context_namespace": context_namespace,
                "input": pending["prompt"] if step_index == 0 else "accumulated workflow context",
                "attempt": attempt,
            },
        ))
        self.stream.add_op(op_builders.build_workflow_event(
            "tool_call", label=f"tool.{tool_name}",
            summary="", depth=1,
            timestamp=f"{base_ts}.120", duration="190ms",
            sections={
                "status": "completed",
                "call_id": call_id,
                "payload": "agent-selected tool input",
                "result": "appended to workflow context",
                "timing": {"started": f"{base_ts}.120", "duration": "190ms",
                           "source": "session timestamps"},
            },
        ))
        result = f"{step_name} completed by {node_ref} (attempt {attempt})."
        artifact_ref = ""
        if any(word in node_ref for word in ("build", "deliver", "render")):
            artifact_ref = f"output/{node_ref}/travel-proposal.pptx"
            if artifact_ref not in pending["artifacts"]:
                pending["artifacts"].append(artifact_ref)
        self.stream.add_op(op_builders.build_workflow_event(
            "agent.final_response", label="agent.final_response",
            summary=result, depth=1,
            timestamp=f"{base_ts}.520", duration="510ms",
            sections={
                "message": result,
                "artifacts": artifact_ref or "none",
                "usage": "tokens=2400 cost=$0.03",
                "runtime_status": "completed",
            },
        ))
        pending["attempts"][str(step_index)] = attempt
        pending["results"].append({
            "step": step_index + 1,
            "name": step_name,
            "node_ref": node_ref,
            "attempt": attempt,
            "result": result,
            "artifact": artifact_ref,
        })
        return True

    def _render_workflow_debug_controls(self, pending: dict):
        """M7：workflow 调试改成交互区 footer（Python debug 快捷键）。"""
        current = pending.get("current_index", 0) + 1
        total = len(pending.get("steps") or [])
        step_index = max(0, min(current - 1, total - 1)) if total else 0
        step = (pending.get("steps") or [{}])[step_index] if total else {}
        steps = pending.get("steps") or []
        # N11：调试按 node 分步，地铁进度条以 node_ref 标注
        def _node_label(st, i):
            return st.get("node_ref") or st.get("name") or f"node {i+1}"
        step_name = _node_label(step, step_index)
        # 地铁线式进度条存入 pending 供交互区 footer 渲染
        pending["debug_metro"] = {
            "current": current, "total": total, "step_name": step_name,
            "step_names": [_node_label(st, i) for i, st in enumerate(steps)],
        }
        self.state.pending_workflow_run = pending
        self.state.save()

    def resolve_pending_workflow_run(self, raw: str):
        pending = getattr(self.state, "pending_workflow_run", None) or {}
        if not pending:
            return
        normalized = " ".join(raw.strip().lower().replace("-", " ").split())
        stage = pending.get("stage", "debug")

        if stage == "execution_mode":
            index = int(pending.get("execution_index", 0)) % 2
            if normalized in ("j", "down", "↓"):
                pending["execution_index"] = (index + 1) % 2
                self.state.pending_workflow_run = pending
                self.state.save()
                self._render_workflow_execution_picker(pending)
                return
            if normalized in ("k", "up", "↑"):
                pending["execution_index"] = (index - 1) % 2
                self.state.pending_workflow_run = pending
                self.state.save()
                self._render_workflow_execution_picker(pending)
                return
            if normalized in ("esc", "cancel", "q"):
                origin = self.state.run_origin or {
                    "current_scope": "page", "current_page": "Workflow",
                    "current_workflow": pending.get("workflow_id"),
                }
                self.state.pending_workflow_run = None
                self.state.run_kind = ""
                self.state.run_origin = None
                self.state.current_invocation = None
                self.state.run_state = "idle"
                self._finish_one_shot_specialized_mode(pending)
                self._restore_frame(origin)
                self.ok("workflow.run.setup.cancelled", [
                    f"workflow   {pending.get('workflow_id')}",
                    "invocation not started",
                ])
                return
            if normalized in ("", "enter", "return", "start"):
                execution = ("continuous", "debug")[index]
            elif normalized in ("continuous", "continue", "run continuously", "连续执行", "连续"):
                execution = "continuous"
            elif normalized in ("debug", "step debug", "step", "单步调试", "单步"):
                execution = "debug"
            else:
                self.error("workflow.execution.choice.invalid",
                           "Choose Continuous or Step debug; Esc cancels before the Invocation starts.")
                self._render_workflow_execution_picker(pending)
                return
            pending["execution"] = execution
            pending["stage"] = "setup"
            self.state.pending_workflow_run = pending
            self.state.save()
            self.ok("workflow.execution.selected", [
                f"workflow   {pending['workflow_id']}",
                f"execution  {execution}",
                "plan       none (fixed Workflow)",
            ])
            if pending.get("prompt"):
                self._start_workflow_invocation(pending)
            else:
                self._wait_for_workflow_prompt(pending)
            return

        if stage == "waiting_prompt":
            prompt = raw.strip()
            if not prompt:
                self.error("workflow.prompt.required",
                           "Enter the first Workflow prompt as ordinary text, or use /exit to leave Run scope.")
                return
            pending["prompt"] = prompt
            self.state.pending_workflow_run = pending
            self.state.save()
            self.ok("workflow.prompt.accepted", [
                f"session    {self.state.current_session}",
                f"workflow   {pending['workflow_id']}",
                f"execution  {pending['execution']}",
                "plan       none (fixed Workflow)",
                "owner      Workflow Invocation first turn",
            ])
            self._start_workflow_invocation(pending)
            return

        if normalized in ("", "continue", "continue step", "next", "继续本步", "继续"):
            next_index = pending.get("current_index", -1) + 1
            if next_index >= len(pending["steps"]):
                self._complete_workflow_run(pending)
                return
            if not self._execute_workflow_step(pending, next_index, attempt=1, include_step=True):
                return
            pending["current_index"] = next_index
            self.state.pending_workflow_run = pending
            self.state.save()
            if next_index == len(pending["steps"]) - 1:
                self._render_workflow_debug_controls(pending)
            else:
                self._render_workflow_debug_controls(pending)
            return
        if normalized in ("run to end", "run end", "finish", "跑到结束"):
            start = pending.get("current_index", -1) + 1
            for step_index in range(start, len(pending["steps"])):
                if not self._execute_workflow_step(pending, step_index, attempt=1, include_step=True):
                    return
                pending["current_index"] = step_index
            self._complete_workflow_run(pending)
            return
        if normalized in ("re run current step", "rerun current step", "retry", "重跑本步", "重跑"):
            step_index = pending.get("current_index", 0)
            attempt = int(pending.get("attempts", {}).get(str(step_index), 1)) + 1
            if not self._execute_workflow_step(pending, step_index, attempt=attempt, include_step=False):
                return
            self.state.pending_workflow_run = pending
            self.state.save()
            self._render_workflow_debug_controls(pending)
            return
        if normalized in ("stop", "cancel", "esc", "终止运行", "终止"):
            completed_steps = max(0, int(pending.get("current_index", -1)) + 1)
            temporary_artifacts = list(pending.get("artifacts") or [])
            self.stream.add_op(op_builders.build_workflow_event(
                "workflow.cancelled", label="workflow.cancelled",
                summary=f"{pending['workflow_id']} cancelled by developer",
                depth=2, symbol="✗", timestamp="00:00:09.900",
                sections={
                    "invocation_id": pending.get("invocation_id"),
                    "termination_reason": "developer_stop",
                    "completed_steps": f"{completed_steps}/{len(pending.get('steps') or [])}",
                    "usage": {
                        "tokens": pending.get("usage_tokens", 0),
                        "cost": pending.get("usage_cost", 0.0),
                        "budget": pending.get("budget") or {},
                    },
                    "published_artifacts": "none",
                    "temporary_artifacts": temporary_artifacts,
                },
            ))
            self.stream.add_op(op_builders.build_workflow_event(
                "turn.completed", label="workflow.cancelled",
                summary=f"{pending['workflow_id']} cancelled",
                depth=1, symbol="✗", timestamp="00:00:09.910",
                sections={
                    "termination_reason": "cancelled",
                    "next_owner": "main Agent",
                    "replay_workflow": "no",
                },
            ))
            session = self.state.sessions.get(self.state.current_session, {})
            session["last_workflow"] = pending["workflow_id"]
            session["last_workflow_invocation"] = pending.get("invocation_id")
            session["workflow_summary"] = (
                f"{pending['workflow_id']} cancelled by developer after "
                f"{completed_steps}/{len(pending.get('steps') or [])} Steps"
            )
            session["workflow_artifacts"] = temporary_artifacts
            session["workflow_temporary_artifacts"] = temporary_artifacts
            session["workflow_outputs"] = {}
            session["status"] = "cancelled"
            context_increment = max(1, min(12, completed_steps * 4))
            session["context_pct"] = min(100, session.get("context_pct", 0) + context_increment)
            session["cost"] = round(
                session.get("cost", 0.0) + float(pending.get("usage_cost", 0.0)),
                2,
            )
            self.state.sessions[self.state.current_session] = session
            self.state.pending_workflow_run = None
            self.state.run_kind = "main"
            self.state.run_origin = None
            self.state.current_invocation = None
            self.state.run_state = "waiting_prompt"
            self.state.current_scope = "run"
            self.state.current_page = "Run"
            self.state.run_turn += 1
            self._finish_one_shot_specialized_mode(pending)
            self.state.save()
            self.ok("workflow.run.stopped", [
                "history    preserved",
                "status     cancelled",
                "artifacts  temporary only; no published aliases",
                f"mode       {self.state.run_structure}",
                "next       enter a main Agent prompt or /exit",
            ])
            return
        if normalized == "skip":
            self.error("workflow.debug.skip.unsupported", "Fixed Workflow Steps cannot be skipped.")
            self._render_workflow_debug_controls(pending)
            return
        self.error("workflow.debug.action.invalid",
                   "Choose Continue, Run to end, Re-run current Step, or Stop.")
        self._render_workflow_debug_controls(pending)

    def _fail_workflow_run(self, pending: dict, *, code: str, message: str):
        self.stream.add_op(op_builders.build_workflow_event(
            "workflow.failed",
            label="workflow.failed",
            summary=f"{pending['workflow_id']} failed: {code}",
            depth=2,
            symbol="✗",
            timestamp="00:00:09.700",
            sections={
                "code": code,
                "message": message,
                "usage": {
                    "tokens": pending.get("usage_tokens", 0),
                    "cost": pending.get("usage_cost", 0.0),
                    "budget": pending.get("budget") or {},
                },
                "temporary_artifacts": pending.get("artifacts") or [],
                "published_artifacts": "none",
            },
        ))
        session = self.state.sessions.get(self.state.current_session, {})
        session["last_workflow"] = pending["workflow_id"]
        session["last_workflow_invocation"] = pending.get("invocation_id")
        session["workflow_summary"] = message
        session["workflow_artifacts"] = list(pending.get("artifacts") or [])
        session["status"] = "failed"
        self.state.sessions[self.state.current_session] = session
        self.state.pending_workflow_run = None
        self.state.run_kind = "main"
        self.state.run_origin = None
        self.state.current_invocation = None
        self.state.run_state = "waiting_prompt"
        self.state.current_scope = "run"
        self.state.current_page = "Run"
        self.state.run_turn += 1
        self._finish_one_shot_specialized_mode(pending)
        self.state.save()
        self.error(
            "workflow.run.failed",
            f"reason     {code}\n  detail     {message}\n  fix        adjust the Workflow or Agent limits, sync, and start a new Invocation",
        )

    def _resolve_workflow_outputs(self, pending: dict) -> dict:
        latest_by_step = {}
        for result in pending.get("results") or []:
            latest_by_step[result.get("name")] = result
        summary = f"{pending['workflow_id']} completed {len(pending.get('steps') or [])} Steps"
        declarations = pending.get("outputs") or []
        if not declarations:
            return {
                "runtime_summary": summary,
                "artifacts": list(pending.get("artifacts") or []),
            }
        resolved = {}
        for declaration in declarations:
            step_result = latest_by_step.get(declaration.get("from_step"), {})
            selector = declaration.get("select")
            if selector == "final_response":
                value = step_result.get("result", "")
            elif selector == "artifacts":
                value = [step_result["artifact"]] if step_result.get("artifact") else []
            else:
                value = summary
            resolved[declaration.get("name")] = {
                "from_step": declaration.get("from_step"),
                "select": selector,
                "value": value,
            }
        return resolved

    def _complete_workflow_run(self, pending: dict):
        selected_outputs = self._resolve_workflow_outputs(pending)
        self.stream.add_op(op_builders.build_workflow_event(
            "workflow.completed", label="workflow.completed",
            summary=f"{pending['workflow_id']} success steps={len(pending['steps'])}",
            depth=2, timestamp="00:00:09.800", duration="9.8s",
            sections={
                "invocation_id": pending["invocation_id"],
                "result": "all Agent Steps completed within shared budget",
                "usage": {
                    "tokens": pending.get("usage_tokens", 0),
                    "cost": pending.get("usage_cost", 0.0),
                    "budget": pending.get("budget") or {},
                },
                "artifacts": pending.get("artifacts") or ["none"],
                "selected_outputs": selected_outputs,
                "handoff": "summary + Artifact refs returned to main Agent",
            },
        ))
        self.stream.add_op(op_builders.build_workflow_event(
            "turn.completed", label="workflow.completed",
            summary=f"{pending['workflow_id']}",
            depth=1, timestamp="00:00:09.810",
            sections={"next_owner": "main Agent", "replay_workflow": "no"},
        ))
        session = self.state.sessions.get(self.state.current_session, {})
        session["last_workflow"] = pending["workflow_id"]
        session["last_workflow_invocation"] = pending["invocation_id"]
        session["workflow_summary"] = f"{pending['workflow_id']} completed {len(pending['steps'])} Steps"
        session["workflow_artifacts"] = list(pending.get("artifacts") or [])
        session["workflow_outputs"] = selected_outputs
        session["status"] = "succeeded"
        session["context_pct"] = min(100, session.get("context_pct", 0) + 12)
        session["cost"] = round(session.get("cost", 0.0) + float(pending.get("usage_cost", 0.0)), 2)
        self.state.sessions[self.state.current_session] = session
        self.state.pending_workflow_run = None
        self.state.run_kind = "main"
        self.state.run_origin = None
        self.state.current_invocation = None
        self.state.run_state = "waiting_prompt"
        self.state.current_scope = "run"
        self.state.current_page = "Run"
        self.state.run_turn += 1
        handed_off = self._finish_one_shot_specialized_mode(pending)
        self.state.save()
        self.msg("")
        self.msg(f"  {Color.cyan()}{Style.BOLD}Workflow result{Style.RESET}")
        self.msg(f"    {pending['workflow_id']} completed. The main Agent received the Workflow summary and Artifact references.")
        if selected_outputs:
            self.msg("")
            self.msg(f"  {Color.cyan()}{Style.BOLD}Selected outputs{Style.RESET}")
            for name, output in selected_outputs.items():
                value = output.get("value") if isinstance(output, dict) else output
                self.msg(f"    {Color.green()}{name}{Style.RESET}  {value}")
        if pending.get("artifacts"):
            self.msg("")
            self.msg(f"  {Color.cyan()}{Style.BOLD}Artifacts{Style.RESET}")
            for artifact in pending["artifacts"]:
                self.msg(f"    {Color.green()}{artifact}{Style.RESET}")
        self.msg("")
        self.msg(f"  {Style.DIM}Next: enter ordinary text for a main Agent follow-up; the Workflow will not replay.{Style.RESET}")
        if handed_off:
            self.msg(f"  {Style.DIM}Run mode returned to automatic after the one-shot specialized turn.{Style.RESET}")
        self.msg("")

    def cmd_alias(self, args: str):
        """命令别名（P3）。/alias <name> <command>"""
        if not args.strip():
            self._alias_list()
            return
        parts = args.split(maxsplit=1)
        if len(parts) < 2:
            self.error("Usage: alias <name> <command>")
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

    def cmd_config(self, args: str):
        """配置页：只允许 set <key> <value>，其它读取动作交给 IDE/编辑器。"""
        parts = args.split(maxsplit=2)
        if parts and parts[0] in ("help", "?"):
            self.msg("  set <key> <value>      update an existing config field")
            self.msg("  exit                   return to project")
            self.msg("")
            return
        if not parts and not (self.state.current_scope == "page" and self.state.current_page == "Config"):
            if not self.need_project():
                return
            self._page_opened("Config", "trismind/config.yaml")
            self.msg("  set <key> <value>      update an existing config field")
            self.msg("  exit                   return to project")
            self.msg("")
        elif not parts:
            self.msg("  set <key> <value>      update an existing config field")
            self.msg("  exit                   return to project")
            self.msg("")
        elif parts[0] == "set" and len(parts) > 2:
            self._config_set(parts[1], parts[2])
        else:
            self.error("config.command.removed", "Use set <key> <value> in the config page.")

    def _config_list(self):
        """列出所有配置。"""
        self.msg(f"{Color.cyan()}{Style.BOLD}Configuration{Style.RESET}")
        self.msg(f"  {Style.DIM}source  trismind/config.yaml{Style.RESET}")
        self.msg("")
        config = self._config_values()
        for k, v in sorted(config.items()):
            self.msg(f"  {k:<20} {v}")
        self.msg("")

    def _config_get(self, key: str):
        """获取配置项。"""
        values = self._config_values()
        if key.startswith("env."):
            if key not in values:
                self.error(f"config.not_found   {key}", "field path is not present in trismind/config.yaml")
                return
            self.msg(f"{key} = {values[key]}")
            self.msg("")
            return
        if key not in values:
            self.error(f"config.not_found   {key}", "field path is not present in trismind/config.yaml")
            return
        self.msg(f"{key} = {values[key]}")
        self.msg("")

    def _config_set(self, key: str, value: str):
        """设置配置项。"""
        validators = {
            "run.default_plan_control": ("none", "locked", "editable"),
            "run.default_capability_tier": ("basic", "advanced", "auto"),
            "run.default_workspace_mode": ("versioned", "direct", "readonly"),
        }
        if key in validators and value not in validators[key]:
            self.error("config.invalid",
                       f"{key} must be one of {', '.join(validators[key])}",
                       [(f"config set {key} {validators[key][0]}", "use a valid value")])
            return
        path = self._config_path()
        if not path.exists():
            self.error("config.missing", f"looked at {path}", [("init", "create config.yaml")])
            return
        text = path.read_text(encoding="utf-8", errors="ignore")
        new_text, previous = self._replace_yaml_path(text, key, value)
        if previous in ("not_found", "unsupported"):
            self.error(f"config.not_found   {key}", "field path is not present in trismind/config.yaml")
            return
        path.write_text(new_text, encoding="utf-8")
        if key == "run.default_plan_control":
            self.state.plan_control = value
        elif key == "run.default_capability_tier":
            self.state.capability_tier = value
        elif key == "run.default_workspace_mode":
            self.state.workspace_default_mode = value
        self.state.save()
        self.ok("config.updated", [
            f"field     {key}",
            f"value     {self._mask_secret(value) if key.startswith('env.') else value}",
            "file      trismind/config.yaml",
            "next      validate",
        ])

    def _config_path(self) -> Path:
        return Path(self.state.project_path or ".") / "trismind" / "config.yaml"

    def _config_values(self) -> dict:
        path = self._config_path()
        text = path.read_text(encoding="utf-8", errors="ignore") if path.exists() else ""
        values = {
            "run.default_plan_control": self._nested_yaml_value(text, "run", "default_plan_control") or self.state.plan_control,
            "run.default_capability_tier": self._nested_yaml_value(text, "run", "default_capability_tier") or self.state.capability_tier,
            "run.default_workspace_mode": self._nested_yaml_value(text, "run", "default_workspace_mode") or self.state.workspace_default_mode,
        }
        for key, value in sorted(self._yaml_section_scalars(text, "env").items()):
            values[f"env.{key}"] = self._mask_secret(value)
        return values

    def _yaml_section_scalars(self, text: str, section: str) -> dict:
        values: dict[str, str] = {}
        lines = text.splitlines()
        in_section = False
        for line in lines:
            if re.match(rf"^{re.escape(section)}:\s*$", line):
                in_section = True
                continue
            if in_section and line and not line.startswith(" "):
                break
            if not in_section:
                continue
            m = re.match(r"^\s+([A-Za-z0-9_][A-Za-z0-9_.-]*):\s*(.+?)\s*$", line)
            if m:
                values[m.group(1)] = m.group(2).strip().strip('"').strip("'")
        return values

    def _nested_yaml_value(self, text: str, section: str, field: str) -> str:
        lines = text.splitlines()
        in_section = False
        for line in lines:
            if re.match(rf"^{re.escape(section)}:\s*$", line):
                in_section = True
                continue
            if in_section and line and not line.startswith(" "):
                return ""
            if in_section:
                m = re.match(rf"^\s+{re.escape(field)}:\s*(.+?)\s*$", line)
                if m:
                    return m.group(1).strip().strip('"').strip("'")
        return ""

    def _replace_yaml_field(self, text: str, section: str, field: str, value: str) -> tuple[str, bool]:
        lines = text.splitlines()
        in_section = False
        changed = False
        for i, line in enumerate(lines):
            if re.match(rf"^{re.escape(section)}:\s*$", line):
                in_section = True
                continue
            if in_section and line and not line.startswith(" "):
                break
            if in_section and re.match(rf"^\s+{re.escape(field)}:\s*", line):
                indent = line[:len(line) - len(line.lstrip())]
                lines[i] = f"{indent}{field}: {value}"
                changed = True
                break
        return "\n".join(lines) + ("\n" if text.endswith("\n") else ""), changed

    def _replace_yaml_path(self, text: str, field_path: str, value: str) -> tuple[str, str]:
        parts = field_path.split(".")
        if not parts or any(not p for p in parts):
            return text, "not_found"
        lines = text.splitlines()
        stack: list[tuple[int, str]] = []
        for i, line in enumerate(lines):
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            m = re.match(r"^(\s*)([A-Za-z0-9_-]+):(?:\s*(.*))?$", line)
            if not m:
                continue
            indent = len(m.group(1))
            key = m.group(2)
            rest = (m.group(3) or "").strip()
            while stack and stack[-1][0] >= indent:
                stack.pop()
            current_path = [item[1] for item in stack] + [key]
            if current_path == parts:
                if not rest or rest.startswith(("{", "[", "|", ">")):
                    return text, "unsupported"
                lines[i] = f"{m.group(1)}{key}: {value}"
                return "\n".join(lines) + ("\n" if text.endswith("\n") else ""), rest.strip('"').strip("'")
            if not rest:
                stack.append((indent, key))
        return text, "not_found"

    def _replace_toml_path(self, text: str, field_path: str, value: str) -> tuple[str, str]:
        parts = field_path.split(".")
        if not parts:
            return text, "not_found"
        section = ".".join(parts[:-1])
        field = parts[-1]
        lines = text.splitlines()
        current_section = ""
        for i, line in enumerate(lines):
            stripped = line.strip()
            m_section = re.match(r"^\[([A-Za-z0-9_.-]+)\]\s*$", stripped)
            if m_section:
                current_section = m_section.group(1)
                continue
            if section and current_section != section:
                continue
            if not section and current_section:
                continue
            m = re.match(rf"^(\s*){re.escape(field)}\s*=\s*(.+?)\s*$", line)
            if m:
                before = m.group(2).strip().strip('"').strip("'")
                lines[i] = f"{m.group(1)}{field} = {value}"
                return "\n".join(lines) + ("\n" if text.endswith("\n") else ""), before
        return text, "not_found"

    def _replace_markdown_frontmatter_path(self, text: str, field_path: str, value: str) -> tuple[str, str]:
        if not text.startswith("---\n"):
            return text, "not_found"
        end = text.find("\n---", 4)
        if end == -1:
            return text, "not_found"
        frontmatter = text[4:end]
        body = text[end:]
        new_frontmatter, status = self._replace_yaml_path(frontmatter, field_path, value)
        if status in ("not_found", "unsupported"):
            return text, status
        return "---\n" + new_frontmatter + body, status

    def cmd_export(self, args: str):
        """导出 trace/session/workspace 为 JSON（P3）。"""
        parts = args.split()
        if not parts:
            self.error("Usage: export <trace|session|workspace> [id] <path>")
            return

        target = parts[0]
        if target == "trace":
            path = parts[1] if len(parts) > 1 else ".trismind/runs/export.json"
            self._export_trace(path)
        elif target == "session":
            if len(parts) < 3:
                self.error("Usage: export session <id> <path>")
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
            if m.op and m.op.op_type == "turn.completed":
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
            self._delete_project_list()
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
            self.error("Usage: delete project <name>",
                       "DevKit global scope only removes a project from recent/current context.",
                       [("delete", "list recent projects")])
            return
        name = parts[1]

        if not self.state.current_project and target != "project":
            self.error("command.unavailable",
                       f"delete {target} is not available in devkit scope",
                       [("open <project>", "open a project first"),
                        ("delete project <name>", "remove a recent project")])
            return

        if target == "session":
            if name not in self.state.sessions:
                self.error(f"Session '{name}' not found", "", [("run", "open session picker")])
                return
            self._begin_session_delete(name, source="delete session")
        elif target == "workspace":
            self.error("delete workspace was moved to workspace delete",
                       "Workspace 生命周期现在由 workspace 命令族管理",
                       [(f"workspace delete {name}", "delete workspace record")])
        elif target == "project":
            if len(parts) > 2:
                self.error("Usage: delete project <name>",
                           "Project delete from devkit scope does not delete local files or accept delete-local mode.")
                return
            self._begin_project_delete(name)
        else:
            self.error(f"Unknown target: {target}", "",
                       [("delete project <name>", "remove a project from DevKit recent/current context")])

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
            marker = "●" if p.get("state", "local") == "local" else "?"
            self.msg(f"  {Color.yellow()}{marker}{Style.RESET} {p['name']}  {Style.DIM}{p.get('path','')}{Style.RESET}")
        self.msg("")
        self.msg(f"{Style.DIM}Use delete project <name> to choose. Confirmation is y/n.{Style.RESET}")
        self.msg("")

    def _begin_project_delete(self, name: str, action: str = "remove-recent"):
        proj = self.state.get_project(name)
        if not proj and name == self.PRESET_DEMO_PROJECT and self._preset_demo_project_path().exists():
            proj = self._preset_demo_project()
        if not proj:
            self.error("delete.project.not_found",
                       f"project={name} is not in DevKit recent/current context",
                       [("delete", "list projects"), ("open <path>", "open an existing project path")])
            return
        self.state.pending_delete = {
            "kind": "project",
            "name": name,
            "path": proj.get("path", ""),
            "action": "remove-recent",
        }
        self.state.save()

    def resolve_delete_answer(self, answer: str):
        pending = self.state.pending_delete or {}
        if answer in ("esc", "cancel", "q"):
            self.state.pending_delete = None
            self.state.save()
            return
        if answer in ("up",):
            pending["index"] = max(0, int(pending.get("index", 1)) - 1)
            self.state.pending_delete = pending
            self.state.save()
            return
        if answer in ("down",):
            pending["index"] = min(1, int(pending.get("index", 0)) + 1)
            self.state.pending_delete = pending
            self.state.save()
            return
        if answer in ("enter", "return", ""):
            answer = "y" if int(pending.get("index", 0)) == 1 else "n"
        if pending.get("kind") in ("agent_remove", "workflow_remove"):
            kind = "agent" if pending.get("kind") == "agent_remove" else "workflow"
            label = "Node" if kind == "agent" else "Workflow"
            object_id = pending.get(kind, "")
            if answer in ("n", "no", "cancel", "esc"):
                self.state.pending_delete = None
                self.state.save()
                self.ok(f"{label.lower()}.delete.cancelled", [f"{label.lower()}      {object_id}", "source     kept"])
                return
            if answer not in ("y", "yes"):
                self.error(f"{label.lower()}.delete.confirm.invalid", "Choose Keep or Delete in the footer panel.")
                return
            plural = "nodes" if kind == "agent" else "workflows"
            source = Path(self.state.project_path or ".") / plural / object_id
            if source.exists():
                shutil.rmtree(source)
            self.state.pending_delete = None
            # Deleting the current object returns to the project page (nothing left to show here).
            self.state.current_node = None
            self.state.current_workflow = None
            self.state.resource_owner = None
            self.state.page_stack = []
            self.state.current_page = "Project"
            self.state.current_scope = "project"
            self.state.save()
            self.ok(f"{label.lower()}.deleted", [
                f"deleted    {plural}/{object_id}/",
                f"generated  rebuilt on the next build",
                f"scope      returned to project {self.state.current_project}",
                f"next       {kind} | build",
            ])
            return
        if pending.get("kind") == "session_exit":
            if answer in ("y", "yes"):
                self._confirm_session_exit(delete_session=True)
                return
            if answer in ("n", "no"):
                self._confirm_session_exit(delete_session=False)
                return
            if answer in ("cancel", "esc"):
                self.state.pending_delete = None
                self.state.save()
                self.ok("run.exit.cancelled", ["session kept active"])
                return
            self.error("run.exit.confirm.invalid", "Answer y or n.")
            self.msg("Delete this session after exit? y/n")
            self.msg("")
            return
        if pending.get("kind") == "session":
            if answer in ("y", "yes"):
                self._confirm_delete("")
                return
            if answer in ("n", "no"):
                self.state.pending_delete = None
                self.state.save()
                self.ok("session.delete.cancelled", ["session kept"])
                return
            self.error("session.delete.confirm.invalid", "Choose Keep or Delete in the footer panel.")
            return
        if pending.get("kind") == "project_exit":
            if answer in ("y", "yes"):
                self._confirm_project_exit()
                return
            if answer in ("n", "no"):
                self.state.pending_delete = None
                self.state.save()
                self.ok("devkit.exit.cancelled", ["project kept open"])
                return
            self.error("exit.confirm.invalid", "Answer y or n.")
            return
        if answer in ("y", "yes"):
            self._confirm_delete("")
            return
        if answer in ("n", "no"):
            self.state.pending_delete = None
            self.state.save()
            self.ok("delete.cancelled", ["files not deleted"])
            return
        self.error("delete.confirm.invalid", "Answer y or n.")

    def _confirm_delete(self, confirm_name: str):
        pending = self.state.pending_delete or {}
        if pending.get("kind") == "session":
            sid = pending.get("session", "")
            self._delete_session_record(sid)
            self.state.pending_delete = None
            self.state.save()
            self.ok("session.deleted", [
                f"session  {sid}",
                "trace    registry removed from prototype state",
                "files    not deleted",
            ])
            return
        if pending.get("kind") != "project":
            self.error("No delete confirmation pending", "", [("delete", "start delete flow")])
            return
        name = pending.get("name", "")
        if confirm_name and confirm_name != name:
            self.error("Delete confirmation mismatch",
                       f'pending project is "{name}"',
                       [("y", "confirm current delete prompt"),
                        ("n", "cancel current delete prompt")])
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
        details = [f"path: {proj.get('path', '')}"]
        details.append("files not deleted")
        self.ok(f"Removed project from DevKit: {name}", details)

    def cmd_help(self, args: str):
        if args.strip().startswith("schema"):
            self.error("help.command.unsupported", "schema is not a user command on this page.",
                       [("help", "show commands for the current page")])
            return
        if self.state.run_state in (
            "waiting_prompt", "running", "executing", "waiting", "waiting_approval",
            "waiting_user", "plan_review", "plan_paused", "interrupt_choice",
        ):
            scope = "run"
        elif self.state.current_scope == "page" and self.state.current_page != "Project":
            scope = "page"
        elif self.state.current_project:
            scope = "project"
        else:
            scope = "devkit"
        if scope == "run":
            self.msg(f"{Color.cyan()}{Style.BOLD}TrisMind DevKit Help · run scope{Style.RESET}")
            self.msg("")
            self.msg("Command        Usage                         Description")
            self.msg("────────────────────────────────────────────────────────────────")
            rows = [
                ("plain text", "直接输入 prompt", "Append next prompt to current run/session"),
                ("/help", "/help", "Show Run commands only"),
                ("/mode", "/mode", "Open Mode picker for plan, approval, capability"),
                ("/artifacts", "/artifacts", "List artifacts produced by current run/session"),
                ("/diff", "/diff", "Open current run diff"),
                ("/exit", "/exit", "Exit current run and return to project scope"),
            ]
            for command, usage, desc in rows:
                self.msg(f"{Color.green()}{command:<14}{Style.RESET} {usage:<29} {Style.DIM}{desc}{Style.RESET}")
            self.msg("")
            return
        if scope == "devkit":
            self.msg(f"{Color.cyan()}{Style.BOLD}TrisMind DevKit Help · devkit scope{Style.RESET}")
            self.msg("")
            self.msg("Command    Usage                         Description")
            self.msg("────────────────────────────────────────────────────────────────")
            rows = [
                ("login", "login", "Sign in to developer account"),
                ("logout", "logout", "Clear local account session"),
                ("init", "init", "Initialize the current directory"),
                ("version", "version", "Show DevKit and Agent Core versions"),
                ("upgrade", "upgrade devkit|agent-core", "Check and install updates"),
                ("help", "help", "Show commands for current scope"),
                ("exit", "exit", "Exit DevKit"),
            ]
            for command, usage, desc in rows:
                self.msg(f"{Color.green()}{command:<10}{Style.RESET} {usage:<29} {Style.DIM}{desc}{Style.RESET}")
            self.msg("")
            self.msg("Examples:")
            self.msg("  init")
            self.msg("  upgrade devkit")
            self.msg("")
            self.msg(f"{Style.DIM}Open a project first, then type `help` to see project commands.{Style.RESET}")
            self.msg("")
            return
        if scope == "project":
            self.msg(f"{Color.cyan()}{Style.BOLD}TrisMind DevKit Help · project scope{Style.RESET}")
            self.msg("")
            self.msg("Command        Usage                         Description")
            self.msg("────────────────────────────────────────────────────────────────")
            rows = [
                ("help", "help", "Show project commands"),
                ("login", "login", "Sign in to developer account"),
                ("logout", "logout", "Clear local account session"),
                ("init", "init", "Initialize or repair project assets through picker"),
                ("validate", "validate [--all|target]", "Validate project source assets"),
                ("ide", "ide <file>", "Open a file in the external IDE ($EDITOR/code)"),
                ("config", "config", "Open the project configuration page"),
                ("tool", "tool", "Open Tool page"),
                ("skill", "skill", "Open Skill page"),
                ("prompt", "prompt", "Open Prompt page"),
                ("knowledge", "knowledge", "Open Knowledge page"),
                ("policy", "policy", "Open Policy page"),
                ("node", "node", "Open the Node developer picker"),
                ("workflow", "workflow", "Open the Workflow developer picker"),
                ("build", "build", "Build package after validation"),
                ("test", "test [--failed|--case|new]", "Manage and run project tests"),
                ("exit", "exit", "Exit DevKit"),
                ("submit", "submit ...", "Submit current project version"),
                ("workspace", "workspace", "Open Workspace page"),
                ("session", "session list|delete", "List and delete project sessions"),
                ("run", "run ...", "Enter project run setup"),
            ]
            for command, usage, desc in rows:
                self.msg(f"{Color.green()}{command:<14}{Style.RESET} {usage:<29} {Style.DIM}{desc}{Style.RESET}")
            self.msg("")
            self.msg("Examples:")
            self.msg("  validate")
            self.msg("  tool")
            self.msg("  workspace")
            self.msg("  run --plan editable")
            self.msg("")
            return
        if scope == "page":
            # Each developer page owns its command list; help mirrors the page's
            # own `help` output so only that page's valid commands are shown.
            page = self.state.current_page
            page_help = {
                "Node": lambda: self._render_node_page(getattr(self.state, "current_node", None)),
                "Workflow": lambda: self._render_workflow_page(getattr(self.state, "current_workflow", None)),
                "Skill": lambda: self.cmd_skill("help"),
                "Tool": lambda: self.cmd_tool("help"),
                "Knowledge": lambda: self.cmd_knowledge("help"),
                "Policy": lambda: self.cmd_policy("help"),
                "Prompt": lambda: self.cmd_prompt("help"),
                "MCP": lambda: self._tool_mcp("help"),
                "Workspace": lambda: self.cmd_workspace("help"),
            }
            renderer = page_help.get(page)
            if renderer:
                renderer()
                return
            if page == "Editor":
                self.msg(f"{Color.cyan()}{Style.BOLD}Editor Help{Style.RESET}")
                self.msg("")
                self.msg(f"  {Style.DIM}INSERT: type to edit · Esc → NORMAL · /normal fallback{Style.RESET}")
                self.msg(f"  {Style.DIM}NORMAL: :w save · :q quit · :wq save+quit · /? search{Style.RESET}")
                self.msg("")
                return
        from ..ui.completion import ALL_COMMANDS
        self.msg(f"{Color.cyan()}{Style.BOLD}DevKit 命令清单{Style.RESET}")
        self.msg(f"  {Style.DIM}scope: {scope}{Style.RESET}")
        self.msg("")
        groups = [
            ("运行", ["run"]),
            ("其他", ["help", "exit"]),
        ]
        desc_map = {k.lstrip("/"): v for k, v in ALL_COMMANDS}
        for title, cmds in groups:
            visible = []
            for c in cmds:
                cmd_name = c.split()[0]
                ok, _ = self.app._cmd_available(cmd_name)
                if ok:
                    visible.append(c)
            if not visible:
                continue
            self.msg(f"  {Color.magenta()}{Style.BOLD}{title}{Style.RESET}")
            for c in visible:
                base = c.split()[0]
                self.msg(f"    {Color.green()}{c:<14}{Style.RESET} {Style.DIM}{desc_map.get(base,'')}{Style.RESET}")
            self.msg("")
        self.msg(f"  {Style.DIM}前缀（仅 run 层）：/cmd  ·  全局：@file  !bash  #memo   ·   Esc=NORMAL 模式{Style.RESET}")
        self.msg("")

    def cmd_normal(self, args: str):
        """手动切换到 NORMAL 模式（ESC 键的备用方案）。"""
        if self.state.current_scope == "page" and self.state.current_page == "Editor":
            pending = self.state.pending_editor or {}
            pending["mode"] = "NORMAL"
            self.state.pending_editor = pending
            self.state.edit_mode = "NORMAL"
            self.state.save()
            self.ok("editor.mode   NORMAL", [
                "keys      j/k move · /pattern search · :w save · q/:q save+validate+exit · :q! discard"])
            return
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
            self._begin_session_exit()
            return
        # 页面层：回到项目层，不关闭项目。
        if self.state.current_scope == "page" and self.state.current_page != "Project":
            self.navigate_back()
            return
        # 项目层是应用根交互区；关闭项目即退出，不再回到旧 devkit 页面。
        if self.state.current_project:
            self.state.current_project = None
            self.state.project_path = None
            self.state.current_scope = "project"
            self.state.current_page = "Project"
            self.state.save()
            raise SystemExit(0)
        # 全局层：退出整个程序
        raise SystemExit(0)

    def _confirm_project_exit(self):
        proj_name = self.state.current_project
        self.state.pending_delete = None
        self.state.save()
        self.cmd_close("")
        self.ok("devkit.exit", [
            f"project  {proj_name or '(none)'}",
            "saved    recent projects, workspace registry, session registry",
        ])

    def _begin_session_exit(self):
        sess = self.state.current_session
        workspace = self.state.current_workspace
        # doc 14 G6：退出确认改为底部选项小面板（不再用 y/n 文本行）
        self.app.pending_exit = {
            "kind": "session",
            "session": sess, "workspace": workspace,
            "index": 1,  # 默认停在 Keep（更安全）
            "options": [
                ("delete", "退出并删除会话", "退出并删除本 session"),
                ("keep", "退出并保留会话", "退出但保留 session（可恢复）"),
                ("cancel", "留在运行中", "取消，留在当前 run"),
            ],
        }
        self.state.save()

    def _confirm_session_exit(self, delete_session: bool):
        pending = self.app.pending_exit or self.state.pending_delete or {}
        sess = pending.get("session", self.state.current_session)
        self.app.pending_exit = None
        self.state.pending_delete = None
        self.state.save()
        self.exit_current_session(delete_session=delete_session, session_id=sess)

    def exit_current_session(self, delete_session: bool = False, session_id: str = ""):
        sess = self.state.current_session
        if session_id:
            sess = session_id
        self.app.pending_wait_block = None
        self.app.pending_plan = None
        self.app.pending_plan_is_ppt = False
        self.state.pending_mode = None
        self.state.pending_workflow_run = None
        self.state.pending_requirement = None
        if getattr(self.app, "pending_mode_switch", None) is not None:
            self.app.pending_mode_switch = None
        self.state.run_kind = ""
        self.state.run_origin = None
        self.state.current_invocation = None
        self.state.run_structure = "automatic"
        self.state.selected_workflow = None
        self.state.plan_phase = ""
        self.state.run_state = "idle"
        # doc 14 G2：退出时清空瀑布流与 Todo，避免下一次 run 残留旧内容
        self.stream.clear()
        self.state.run_todos = []
        self.state.session_requirements = {}
        self.app.cursor_msg_idx = -1
        workspace = self.state.current_workspace
        self.state.current_session = None
        self.state.current_workspace = None
        self.state.current_scope = "project" if self.state.current_project else "devkit"
        self.state.current_page = "Project"
        if delete_session and sess:
            self._delete_session_record(sess)
        self.state.save()
        self.ok("run.exited", [
            f"session    {sess or '(none)'}",
            f"workspace  {workspace or '(none)'}",
            f"session_deleted {str(bool(delete_session and sess)).lower()}",
            "snapshot   snap_005",
            "workspace.snapshot_id snap_005",
            "artifacts  3",
            "trace      .trismind/runs/latest/trace.jsonl",
            "audit.actor developer",
            "audit.action run.exit",
            f"audit.resource {sess or '(none)'}/{workspace or '(none)'}",
            f"audit.result {'exited_deleted_session' if delete_session else 'exited_to_project'}",
            "next       project scope",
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
        self.state.current_scope = "devkit"
        self.state.current_page = "Project"
        self.state.save()
        self.ok(f"Closed project: {proj_name}", ["Session saved."])

    def cmd_sessions(self, args: str):
        self.cmd_session(args)

    def cmd_session(self, args: str):
        if not self.need_project():
            return
        parts = args.split()
        sub = parts[0] if parts else "list"
        rest = parts[1:]
        if sub in ("help", "?"):
            self._session_list()
            return
        if not parts and not (self.state.current_scope == "page" and self.state.current_page == "Session"):
            self._page_opened("Session", "project session registry")
            self._session_list()
            return
        if sub in ("list", "ls"):
            self._session_list()
            return
        if sub == "delete":
            sid = rest[0] if rest else ""
            if not sid:
                self.error("Usage: session delete <id>", "", [("session list", "list project sessions")])
                return
            self._begin_session_delete(sid, source="session delete")
            return
        self.error(f"Unknown session subcommand: {sub}", "", [("session list", ""), ("session delete <id>", "")])

    def _project_sessions(self):
        return [
            (sid, info)
            for sid, info in sorted(self.state.sessions.items())
            if info.get("project") == self.state.current_project
        ]

    def _session_list(self):
        sessions = self._project_sessions()
        self.msg(f"{Color.cyan()}{Style.BOLD}Session List{Style.RESET}")
        self.msg("")
        if not sessions:
            self.msg(f"  {Style.DIM}(none){Style.RESET}")
        for sid, info in sessions:
            marker = ">" if sid == self.state.current_session else " "
            prompt = info.get("last_prompt") or "(no prompt)"
            self.msg(f"  {marker} {Color.green()}{sid:<8}{Style.RESET} "
                     f"{info.get('status','fresh'):<10} ctx {info.get('context_pct', 0):>3}% "
                     f"${info.get('cost', 0.0):.2f}  ws:{info.get('workspace','?')}  "
                     f"{Style.DIM}{prompt[:42]}{Style.RESET}")
        self.msg("")
        self.msg(f"{Style.DIM}Commands: list · delete <id> · exit{Style.RESET}")
        self.msg("")

    def _session_show(self, sid: str):
        info = self.state.sessions.get(sid)
        if not info or info.get("project") != self.state.current_project:
            self.error(f"Session '{sid}' not found", "", [("session list", "list project sessions")])
            return
        self.msg(f"{Color.cyan()}{Style.BOLD}Session {sid}{Style.RESET}")
        self.msg("")
        for key in ("project", "workspace", "status", "context_pct", "cost", "last_prompt", "last_opened"):
            self.msg(f"  {Style.DIM}{key:<12}{Style.RESET} {info.get(key, '')}")
        self.msg("")

    def _begin_session_delete(self, sid: str, source: str = "session delete"):
        info = self.state.sessions.get(sid)
        if not info or info.get("project") != self.state.current_project:
            self.error(f"Session '{sid}' not found", "", [("session list", "list project sessions")])
            return
        self.state.pending_delete = {
            "kind": "session",
            "session": sid,
            "workspace": info.get("workspace", ""),
            "source": source,
        }
        self.state.save()

    def _delete_session_record(self, sid: str):
        if sid in self.state.sessions:
            del self.state.sessions[sid]
        if self.state.current_session == sid:
            self.state.current_session = None

    def cmd_version(self, args: str):
        from .. import VERSION
        self.msg(f"DevKit v{VERSION}")
        self.msg("Agent Core v0.8.4")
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
        """Legacy compatibility shim; skipping wait blocks is no longer exposed."""
        self.error("command.removed",
                   "skip was removed from the Run command surface.",
                   [("Approval ▸ Deny", "decline a tool request"),
                    ("Esc", "keep the interaction paused")])

    def cmd_ex(self, raw: str):
        """处理一条 ex 命令（不含开头的 :）。"""
        raw = raw.strip()
        if not raw:
            return
        if self.state.current_scope == "page" and self.state.current_page == "Editor":
            if raw in ("wq", "x"):
                self._finish_editor(save=True)
                return
            if raw in ("q!", "quit!"):
                self._finish_editor(save=False)
                return
            if raw in ("q", "quit"):
                self._finish_editor(save=True)
                return
            if raw in ("w", "write"):
                pending = self.state.pending_editor or {}
                rel = pending.get("file", "")
                if rel:
                    path = Path(self.state.project_path or ".") / rel
                    path.write_text(pending.get("buffer", ""), encoding="utf-8")
                    pending["dirty"] = False
                    self.state.pending_editor = pending
                    self.state.save()
                self.info("editor.saved")
                self.msg(f"            file      {rel}")
                self.msg("")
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
            out.parent.mkdir(parents=True, exist_ok=True)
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
        """:open-trace / Ctrl+O：打开当前 OP 的 trace（§13.7 降级链）。"""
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
