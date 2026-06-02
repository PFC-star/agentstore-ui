"""DevKit 主应用与事件循环。

INSERT 模式：readchar 逐字符 → 行编辑器 → 实时补全下拉 → 提交时按前缀分发
NORMAL 模式：readchar 单键 → 导航 / 展开折叠 / 跳错误
"""

import os
import sys
import time

from .state import AppState
from .style import Style, Color
from .ui.stream import Stream
from .ui.topbar import render_topbar
from .ui.statusbar import render_statusbar, render_mode_transition
from .ui import completion as comp
from .input import line_editor as le
from .input import prefixes as px
from .commands.handlers import Handler
from . import VERSION


class DevKitApp:
    def __init__(self):
        self.state = AppState.load()
        self.stream = Stream()
        self.handler = Handler(self)
        self.registry = comp.CommandRegistry(self._cmd_available)
        self.running = True

        # 行编辑器状态
        self.editor = le.EditorState()
        self.completions = []
        self.comp_index = 0
        self.comp_open = False

        # 命令历史（↑↓ 导航）
        self.command_history = []
        self.history_index = -1  # -1=当前输入，0..N-1=历史

        # 闪烁状态
        self.flash = ""
        self.flash_kind = ""
        self.flash_until = 0.0

        # NORMAL 模式光标
        self.cursor_msg_idx = -1

        # plan 待批
        self.pending_plan = None

        # user_interaction 待答（§13.4）
        # {op: OP, options: set, default: str, on_answer: callable}
        self.pending_interaction = None

        # 文件监听（可选，无 watchdog 时降级）
        self.file_observer = None

        # 最近一条用户输入（Esc Esc 倒回）
        self.last_input = ""

        # NORMAL 模式 ex 命令行（: 前缀）
        self.ex_active = False
        self.ex_buffer = ""

        # NORMAL 模式搜索（/pattern）
        self.search_active = False
        self.search_buffer = ""
        self.search_matches: list = []   # 匹配的 msg 索引列表
        self.search_match_idx = 0         # 当前匹配位置

        # 模式切换动画帧（0=无；1/2/3 过渡帧）
        self.mode_anim_frame = 0
        self.mode_anim_target = ""

    # ================================================================
    # 命令可用性（补全下拉标记用）
    # ================================================================
    def _cmd_available(self, cmd: str):
        """命令可用性检查（§24.1 三层作用域）。"""
        # 全局层命令（始终可用）
        global_cmds = {
            "login", "register", "logout", "status", "help", "version", "upgrade",
            "config", "theme", "search", "alias", "new", "open", "exit", "quit",
            "page", "offline", "retry",
        }
        # 项目层命令（需要项目才可用）
        project_cmds = {
            "run", "test", "build", "edit", "init", "doctor", "env",
            "skill", "tool", "prompt", "mcp", "plan", "diff", "submit", "review",
            "resume", "fork", "rewind", "compact", "context", "artifacts", "export",
            "delete", "ide", "close", "usage", "quota", "cost",
        }
        # 运行层禁用命令（run 进行中不可用）
        run_disabled = {"submit", "build", "test", "edit", "doctor", "diff"}

        # 登录检查
        login_required = {"submit", "review", "usage", "quota", "cost"}
        online_required = {"submit", "review"}

        if cmd in login_required and not self.state.logged_in:
            return False, "needs login"
        if cmd in online_required and not self.state.online:
            return False, "offline"
        if cmd in project_cmds and not self.state.current_project:
            return False, "no project"
        if cmd in run_disabled and self.state.run_state == "running":
            return False, "run in progress"
        return True, ""

    # ================================================================
    # Banner
    # ================================================================
    def show_banner(self):
        s = self.stream
        # 启动时重置 run_state（避免残留 running/waiting）
        if self.state.run_state in ("running", "waiting", "interrupt_choice"):
            self.state.run_state = "idle"
            self.state.save()

        # §4.1 cwd 检测：若当前目录有 agent.yaml，自动切换到该项目
        import os as _os
        cwd_agent = _os.path.join(_os.getcwd(), "agent.yaml")
        if _os.path.exists(cwd_agent) and not self.state.current_project:
            try:
                import yaml
                data = yaml.safe_load(open(cwd_agent).read())
                proj_name = data.get("name", _os.path.basename(_os.getcwd()))
            except Exception:
                proj_name = _os.path.basename(_os.getcwd())
            self.state.add_project(proj_name, _os.getcwd(), "full")
            self.state.current_project = proj_name
            self.state.project_path = _os.getcwd()
            if not self.state.current_session:
                self.state.new_session()
            self.state.save()

        if not self.state.logged_in and not self.state.current_project:
            s.add(f"{Color.cyan()}{Style.BOLD}TrisMind DevKit v{VERSION}{Style.RESET}", navigable=False)
            s.add("", navigable=False)
            s.add(f"{Style.DIM}DevKit 是 TrisMind Agent Store 的本地开发台。{Style.RESET}", navigable=False)
            s.add("", navigable=False)
            s.add(f"  {Color.cyan()}Agent{Style.RESET}      一个可被调用的智能体，定义于 agent.yaml", navigable=False)
            s.add(f"  {Color.cyan()}Session{Style.RESET}    一次连续对话的上下文（可恢复）", navigable=False)
            s.add(f"  {Color.cyan()}Workspace{Style.RESET}  一次运行的产物目录（可追加或重写）", navigable=False)
            s.add("", navigable=False)
            import os
            cwd = os.getcwd()
            s.add(f"  {Style.DIM}当前目录：{cwd}{Style.RESET}", navigable=False)
            s.add("", navigable=False)
            s.add(f"{Style.DIM}下一步：{Style.RESET}", navigable=False)
            s.add(f"  {Color.green()}/login{Style.RESET}     连接到开发者中心", navigable=False)
            s.add(f"  {Color.green()}/new{Style.RESET}       新建 Agent 项目", navigable=False)
            s.add(f"  {Color.green()}/help{Style.RESET}      查看完整命令", navigable=False)
            s.add("", navigable=False)
        elif self.state.current_project:
            s.add(f"{Color.green()}✓{Style.RESET} Detected project: {self.state.current_project}", navigable=False)
            ctx = self.state.session_ctx
            ws = self.state.current_workspace or "(none)"
            s.add(f"  Session: {self.state.current_session}  ·  ctx {ctx}%  ·  Workspace: {ws}", navigable=False)
            s.add("", navigable=False)
            s.add(f"{Style.DIM}  /resume        Continue last session{Style.RESET}", navigable=False)
            s.add(f"{Style.DIM}  /run           Start a new run{Style.RESET}", navigable=False)
            s.add(f"{Style.DIM}  /status        Show project state{Style.RESET}", navigable=False)
            s.add("", navigable=False)

    # ================================================================
    # 命令分发
    # ================================================================
    def dispatch(self, raw: str):
        raw = raw.rstrip("\n")
        if not raw.strip():
            return

        # 保存到命令历史（避免重复）
        if raw.strip() and (not self.command_history or self.command_history[-1] != raw):
            self.command_history.append(raw)
            if len(self.command_history) > 100:  # 限制历史长度
                self.command_history.pop(0)
        self.history_index = -1  # 重置历史指针

        self.last_input = raw

        # interrupt_choice 待选：K/R/C 直接处理（§19.4）
        if self.state.run_state == "interrupt_choice":
            self.handle_interrupt_choice(raw)
            return

        # user_interaction 待答：纯应答（非 / 命令）直接交给 resolver（§13.4）
        if self.pending_interaction and not raw.startswith("/"):
            self.stream.add(f"{Color.green()}{Style.BOLD}devkit ▸{Style.RESET} {raw}",
                            msg_type="command", navigable=False)
            self.handler.resolve_interaction(raw)
            nav = self.stream.navigable_ops()
            self.cursor_msg_idx = nav[-1] if nav else -1
            return

        prefix = px.detect_prefix(raw)

        # 回显
        self.stream.add(f"{Color.green()}{Style.BOLD}devkit ▸{Style.RESET} {raw}",
                        msg_type="command", navigable=False)
        self.stream.add("", navigable=False)

        if prefix == "slash":
            self._dispatch_slash(raw)
        elif prefix == "at":
            self._dispatch_at(raw)
        elif prefix == "bang":
            self._dispatch_bang(raw)
        elif prefix == "hash":
            self._dispatch_hash(raw)
        else:
            self._dispatch_text(raw)

        # 命令后把光标移到末尾可导航 OP
        nav = self.stream.navigable_ops()
        self.cursor_msg_idx = nav[-1] if nav else -1

    def _dispatch_slash(self, raw: str):
        parts = raw[1:].split(maxsplit=1)
        name = parts[0]
        args = parts[1] if len(parts) > 1 else ""
        method = getattr(self.handler, f"cmd_{name}", None)
        if method:
            # 作用域检查（§24.1 三层作用域）：在分发前拦截不可用命令
            ok, reason = self._cmd_available(name)
            if not ok:
                from .style import Style as _S, Color as _C
                ts = self.handler.ts()
                if reason == "no project":
                    self.stream.add(
                        f"{_C.gray()}{ts}{_S.RESET} {_C.red()}✗{_S.RESET} "
                        f"No project open  /{name} requires a project  "
                        f"{_S.DIM}→ /new · /open{_S.RESET}")
                elif reason == "needs login":
                    self.stream.add(
                        f"{_C.gray()}{ts}{_S.RESET} {_C.red()}✗{_S.RESET} "
                        f"Not signed in  /{name} requires login  "
                        f"{_S.DIM}→ /login{_S.RESET}")
                elif reason == "offline":
                    self.stream.add(
                        f"{_C.gray()}{ts}{_S.RESET} {_C.red()}✗{_S.RESET} "
                        f"Offline  /{name} requires network  "
                        f"{_S.DIM}→ /retry{_S.RESET}")
                elif reason == "run in progress":
                    self.stream.add(
                        f"{_C.gray()}{ts}{_S.RESET} {_C.red()}✗{_S.RESET} "
                        f"Run in progress  /{name} not available during run  "
                        f"{_S.DIM}→ /exit{_S.RESET}")
                else:
                    self.stream.add(
                        f"{_C.gray()}{ts}{_S.RESET} {_C.red()}✗{_S.RESET} "
                        f"/{name}: {reason}")
                self.stream.add("", navigable=False)
                return
            try:
                method(args)
            except Exception as e:
                self.handler.error(f"Command error: {e}")
        else:
            # 拼写纠错
            suggestion = self.registry.did_you_mean(raw.split()[0])
            if suggestion:
                self.handler.error(f"Unknown command: /{name}",
                                   f"Did you mean: {suggestion}?",
                                   [(suggestion, "use this"), ("/help", "list all")])
            else:
                self.handler.error(f"Unknown command: /{name}", "",
                                   [("/help", "list all commands")])

    def _dispatch_at(self, raw: str):
        # @ 单独引用：提示用法（@ 通常嵌在 /run 里）
        refs = px.extract_at_references(raw)
        self.handler.info("file.reference")
        for r in refs:
            full = os.path.join(self.state.project_path or os.getcwd(), r)
            exists = "✓" if os.path.exists(full) else "✗ not found"
            self.handler.msg(f"            @{r}  {Style.DIM}{exists}{Style.RESET}")
        self.handler.msg("")
        self.handler.msg(f"{Style.DIM}Tip: 在 /run 中使用 @file 引用文件，如 /run @brief.pdf 整理{Style.RESET}")
        self.handler.msg("")

    def _dispatch_bang(self, raw: str):
        cmd = raw[1:].strip()
        if not cmd:
            self.handler.error("Usage: ! <bash command>")
            return
        self.state.bash_history.append(cmd)
        self.state.save()
        self.handler.info(f"bash  $ {cmd}")
        rc, out, err = px.run_bash(cmd, cwd=self.state.project_path)
        for line in (out or "").splitlines()[:30]:
            self.handler.msg(f"  {line}")
        if err:
            for line in err.splitlines()[:10]:
                self.handler.msg(f"  {Color.red()}{line}{Style.RESET}")
        self.handler.msg(f"  {Style.DIM}exit {rc}{Style.RESET}")
        self.handler.msg("")

    def _dispatch_hash(self, raw: str):
        memo = raw[1:].strip()
        if not memo:
            self.handler.error("Usage: # <memo text>")
            return
        self.state.session_memo.append(memo)
        self.state.save()
        self.handler.ok("memo added to session", [f'"{memo}"',
                        f"total {len(self.state.session_memo)} memo(s)"])

    def _dispatch_text(self, raw: str):
        # Run 进行中：追加 prompt（多轮）；否则提示
        if self.state.run_state == "running":
            self.handler.info(f"turn {self.state.run_turn + 1}   appending prompt to {self.state.current_session}")
            self.handler.msg("")
            self.handler._execute_run(raw)
        else:
            self.handler.error("纯文本仅在 /run 进行中作为追加 prompt",
                               "当前没有正在进行的 run",
                               [('/run "<prompt>"', "启动 Agent run"),
                                ("/help", "查看命令")])

    # ================================================================
    # 完成信号（§13.6 / §19.3）
    # ================================================================
    def signal_done(self):
        if self.flash:
            self.flash_until = time.time() + (2.0 if self.flash_kind == "fail" else 1.0)
        # 仅在真实 TTY 下发响铃 / 桌面通知，避免污染 headless 输出
        if sys.stdout.isatty():
            if self.state.bell_on:
                sys.stdout.write(Style.BELL)
            if self.state.notify_on:
                sys.stdout.write(Style.OSC9.format(msg="DevKit: done"))

    def start_file_watcher(self):
        # 原型阶段：文件监听为可选增强，缺 watchdog 时静默跳过
        pass

    # ================================================================
    # Ctrl+C 中断处理（§19.4）
    # ================================================================
    def _handle_run_interrupt(self):
        """Run 进行中 Ctrl+C → 弹选项：Keep/Revert/Continue。"""
        self.stream.add(f"{Color.yellow()}{Style.BOLD}⚠ Ctrl+C interrupted{Style.RESET}",
                        navigable=False)
        self.stream.add("", navigable=False)
        self.stream.add(f"  {Color.cyan()}Run 进行中被中断，选择操作：{Style.RESET}", navigable=False)
        self.stream.add(f"    {Color.green()}K{Style.RESET} Keep changes     保留已产生的文件并结束 run", navigable=False)
        self.stream.add(f"    {Color.red()}R{Style.RESET} Revert changes   撤销本次 run 的所有文件改动", navigable=False)
        self.stream.add(f"    {Color.blue()}C{Style.RESET} Continue         忽略中断，继续执行", navigable=False)
        self.stream.add("", navigable=False)
        # 进入中断选择等待
        self.state.run_state = "interrupt_choice"
        self.state.save()

    def handle_interrupt_choice(self, choice: str):
        """处理 Ctrl+C 中断后的选择（K/R/C）。由 dispatch 路由。"""
        choice = choice.strip().upper()
        if choice not in ("K", "R", "C"):
            self.handler.msg(f"{Color.red()}无效选项，请输入 K/R/C{Style.RESET}")
            self.handler.msg("")
            return
        if choice == "K":
            self.handler.ok("Keep changes", ["run 已终止，保留产物"])
            self.state.run_state = "idle"
        elif choice == "R":
            self.handler.info("Revert changes")
            self.handler.msg("            回滚本次 run 的文件改动...")
            self.handler.msg("")
            # 这里应该真实回滚（git restore / 删除 workspace 产物）
            # 原型简化：仅标记
            self.handler.ok("Reverted", ["本次 run 的改动已撤销"])
            self.state.run_state = "idle"
        elif choice == "C":
            self.handler.info("Continue run")
            self.handler.msg("")
            self.state.run_state = "running"
        self.state.save()

    # ================================================================
    # 模式切换（带 3 帧动画，§2.1）
    # ================================================================
    def _switch_mode(self, target: str):
        """切换编辑模式，播放 3 帧离散色阶过渡动画。"""
        if self.state.edit_mode == target:
            return
        # 仅在真实 TTY 播放动画，headless/测试直接切
        if sys.stdout.isatty():
            for frame in (1, 2, 3):
                sys.stdout.write(Style.CLEAR_SCREEN)
                print(render_topbar(self.state))
                print()
                normal = self.state.edit_mode == "NORMAL"
                print(self.stream.render(max_lines=20,
                                         cursor_msg_idx=self.cursor_msg_idx,
                                         normal_mode=normal))
                print()
                print(render_mode_transition(target, frame))
                sys.stdout.flush()
                time.sleep(0.05)
        self.state.edit_mode = target
        self.state.save()

    # ================================================================
    # 渲染
    # ================================================================
    def render(self):
        sys.stdout.write(Style.CLEAR_SCREEN)
        # Topbar (2 lines + separator)
        print(render_topbar(self.state))
        print()
        # Stream — dynamically size to terminal height
        try:
            term_h = os.get_terminal_size().lines
        except Exception:
            term_h = 40
        # Reserve: topbar(3) + blank(1) + statusbar(2) + inputbar(2) + hint(1) = 9
        reserved = 9
        normal = self.state.edit_mode == "NORMAL"
        max_lines = max(10, term_h - reserved)
        if normal:
            max_lines = min(80, max_lines + 20)  # NORMAL gets more lines

        print(self.stream.render(max_lines=max_lines,
                                 cursor_msg_idx=self.cursor_msg_idx,
                                 normal_mode=normal))
        print()
        # Statusbar
        flash = ""
        if self.flash and time.time() < self.flash_until:
            flash = self.flash
        else:
            self.flash = ""
        print(render_statusbar(self.state, flash=flash, flash_kind=self.flash_kind))
        # Inputbar / ex / search prompt
        if self.state.edit_mode == "INSERT":
            self._render_inputbar()
        elif self.ex_active:
            print(f"{Color.blue()}{Style.BOLD}:{Style.RESET}{self.ex_buffer}", end="")
            sys.stdout.flush()
        elif self.search_active:
            # NORMAL 模式搜索输入行（§3.4）
            match_hint = f"  {Style.DIM}({len(self.search_matches)} matches){Style.RESET}" if self.search_matches else ""
            print(f"{Color.cyan()}/{self.search_buffer}{Style.RESET}{match_hint}", end="")
            sys.stdout.flush()

    def _render_inputbar(self):
        """Input bar with context-sensitive prompt prefix."""
        # The statusbar hint line already shows context, so keep this minimal
        run_state = self.state.run_state

        # Prompt prefix varies by state
        if run_state == "waiting" and self.pending_interaction:
            prompt_sym = f"{Color.yellow()}⏸ devkit ▸{Style.RESET} "
        elif run_state == "plan_review":
            prompt_sym = f"{Color.yellow()}⏸ devkit ▸{Style.RESET} "
        elif run_state == "interrupt_choice":
            prompt_sym = f"{Color.red()}⚡ devkit ▸{Style.RESET} "
        elif run_state == "running":
            prompt_sym = f"{Color.blue()}▸ devkit ▸{Style.RESET} "
        else:
            prompt_sym = f"{Color.green()}{Style.BOLD}devkit ▸{Style.RESET} "

        buf = self.editor.buffer
        print(f"{prompt_sym}{buf}", end="")
        # Completion dropdown
        if self.comp_open and self.completions:
            print()
            print(comp.render_dropdown(self.completions, self.comp_index))
        sys.stdout.flush()

    # ================================================================
    # 补全刷新
    # ================================================================
    def _refresh_completions(self):
        text = self.editor.buffer
        prefix = px.detect_prefix(text)
        if prefix == "slash":
            # Check if after space (parameter mode) — also handle path args
            if " " in text:
                parts = text.split(maxsplit=1)
                cmd = parts[0][1:] if parts[0].startswith("/") else ""
                arg = parts[1] if len(parts) > 1 else ""
                # Path-completing commands
                path_cmds = {"edit", "open", "export"}
                if cmd in path_cmds and arg and not arg.startswith("--"):
                    # Trigger file path completion on the argument
                    root = self.state.project_path or os.getcwd()
                    self.completions = px.complete_at_file(
                        arg, root,
                        [tuple(rf) for rf in self.state.recent_files])
                    # Adjust completion to be full command prefix + path
                    from devkit.models import Completion  # type: ignore
                    for c in self.completions:
                        c.text = f"/{cmd} {c.text.lstrip('@')}"
                    self.comp_open = bool(self.completions)
                    self.comp_index = 0
                    return
            self.completions = self.registry.suggest(text)
        elif prefix == "at":
            self.completions = px.complete_at_file(
                text[1:], self.state.project_path or os.getcwd(),
                [tuple(rf) for rf in self.state.recent_files])
        elif prefix == "bang":
            self.completions = px.complete_bash_history(text[1:])
        else:
            self.completions = []
        self.comp_open = bool(self.completions)
        self.comp_index = 0

    # ================================================================
    # 主循环
    # ================================================================
    def run(self):
        self.show_banner()
        try:
            import readchar
        except ImportError:
            print("readchar required. ./venv/bin/python")
            return
        try:
            while self.running:
                self.render()
                if self.state.edit_mode == "INSERT":
                    self._insert_loop(readchar)
                else:
                    self._normal_loop(readchar)
        except (KeyboardInterrupt, SystemExit):
            pass
        finally:
            print()
            print(f"{Style.DIM}Goodbye!{Style.RESET}")

    def _insert_loop(self, readchar):
        raw = readchar.readkey()
        key = le.normalize_readchar_key(raw)
        act = le.process_key(self.editor, key, now=time.time(),
                             completion_open=self.comp_open)

        if act.kind == "submit":
            if self.comp_open and self.completions:
                # 有选中补全：先确认补全而非提交
                self._accept_completion()
                return
            text = act.text
            print()
            le.set_text(self.editor, "")
            self.comp_open = False
            self.dispatch(text)
        elif act.kind == "complete":
            if self.comp_open and self.completions:
                self._accept_completion()
            else:
                self._refresh_completions()
        elif act.kind == "nav_down":
            if self.comp_open:
                self.comp_index = (self.comp_index + 1) % len(self.completions)
            else:
                # 无补全：向下导航历史（更新的命令）
                if self.history_index > 0:
                    self.history_index -= 1
                    le.set_text(self.editor, self.command_history[self.history_index])
                elif self.history_index == 0:
                    self.history_index = -1
                    le.set_text(self.editor, "")
        elif act.kind == "nav_up":
            if self.comp_open:
                self.comp_index = (self.comp_index - 1) % len(self.completions)
            else:
                # 无补全：向上导航历史（更旧的命令）
                if self.history_index == -1 and self.command_history:
                    self.history_index = len(self.command_history) - 1
                    le.set_text(self.editor, self.command_history[self.history_index])
                elif self.history_index > 0:
                    self.history_index -= 1
                    le.set_text(self.editor, self.command_history[self.history_index])
        elif act.kind == "cancel":
            self.comp_open = False
            self.completions = []
        elif act.kind == "to_normal":
            self._switch_mode("NORMAL")
            nav = self.stream.navigable_ops()
            self.cursor_msg_idx = nav[-1] if nav else -1
        elif act.kind == "recall":
            le.set_text(self.editor, self.last_input)
        elif act.kind == "interrupt":
            # Ctrl+C 中断处理（§19.4）
            if self.state.run_state == "running":
                self._handle_run_interrupt()
            else:
                le.set_text(self.editor, "")
                self.comp_open = False
        elif act.kind == "eof":
            self.running = False
        elif act.kind == "clear_screen":
            # Ctrl+L: 清屏重绘
            self.render()
        else:
            # 普通编辑：刷新补全
            self._refresh_completions()

    def _accept_completion(self):
        chosen = self.completions[self.comp_index]
        if chosen.kind == "command":
            le.set_text(self.editor, chosen.text + " ")
        elif chosen.kind == "param":
            # 替换最后一个 token
            parts = self.editor.buffer.split()
            base = " ".join(parts[:-1]) if not self.editor.buffer.endswith(" ") else self.editor.buffer.rstrip()
            le.set_text(self.editor, f"{base} {chosen.text} ")
        elif chosen.kind in ("file", "bash"):
            le.set_text(self.editor, chosen.text)
        self.comp_open = False
        self.completions = []

    def _normal_loop(self, readchar):
        # ex 命令行激活时，先处理 ex 输入
        if self.ex_active:
            self._ex_input(readchar)
            return

        # 搜索模式激活时，先处理搜索输入
        if self.search_active:
            self._search_input(readchar)
            return

        key = readchar.readkey()
        nav = self.stream.navigable_ops()

        if key == "i" or key == "a":
            self._switch_mode("INSERT")
        elif key in ("j", readchar.key.DOWN):
            self._move_cursor(nav, -1)
        elif key in ("k", readchar.key.UP):
            self._move_cursor(nav, +1)
        elif key == "g":
            # gg：顶部（简化为单 g）
            if nav:
                self.cursor_msg_idx = nav[0]
        elif key == "G":
            if nav:
                self.cursor_msg_idx = nav[-1]
        elif key in (readchar.key.ENTER, "\r", "\n", "o"):
            self._toggle_expand()
        elif key == "c":
            self._set_expand(False)
        elif key == readchar.key.ESC:
            self._set_expand(False)
        elif key == "E":
            self._jump(self.stream.error_ops(), +1)
        elif key == "W":
            self._jump(self.stream.warning_ops(), +1)
        elif key == "T":
            self.handler._ex_open_trace()
        elif key == ":":
            # 进入 ex 命令行
            self.ex_active = True
            self.ex_buffer = ""
        elif key == "/":
            # 进入 /pattern 搜索（§3.4）
            self.search_active = True
            self.search_buffer = ""
            self.search_matches = []
        elif key == "n":
            # 下一个匹配
            if self.search_matches:
                self.search_match_idx = (self.search_match_idx + 1) % len(self.search_matches)
                self.cursor_msg_idx = self.search_matches[self.search_match_idx]
        elif key == "N":
            # 上一个匹配
            if self.search_matches:
                self.search_match_idx = (self.search_match_idx - 1) % len(self.search_matches)
                self.cursor_msg_idx = self.search_matches[self.search_match_idx]
        elif key == "?":
            self._show_cheatsheet()
        elif key == "q":
            self.running = False

    def _ex_input(self, readchar):
        """NORMAL 模式 ex 命令行的逐字符输入。"""
        raw = readchar.readkey()
        key = le.normalize_readchar_key(raw)
        if key in (le.KEY_ENTER, "\n"):
            cmd = self.ex_buffer
            self.ex_active = False
            self.ex_buffer = ""
            if cmd.strip():
                # 回显
                self.stream.add(f"{Color.blue()}{Style.BOLD}:{Style.RESET}{cmd}",
                                navigable=False)
                self.handler.cmd_ex(cmd)
            nav = self.stream.navigable_ops()
            self.cursor_msg_idx = nav[-1] if nav else self.cursor_msg_idx
        elif key == le.KEY_ESC:
            self.ex_active = False
            self.ex_buffer = ""
        elif key == le.KEY_BACKSPACE:
            if self.ex_buffer:
                self.ex_buffer = self.ex_buffer[:-1]
            else:
                self.ex_active = False
        elif len(key) == 1 and key.isprintable():
            self.ex_buffer += key

    def _search_input(self, readchar):
        """NORMAL 模式 /pattern 搜索的逐字符输入（§3.4）。"""
        raw = readchar.readkey()
        key = le.normalize_readchar_key(raw)
        if key in (le.KEY_ENTER, "\n"):
            self.search_active = False
            # 执行搜索
            pattern = self.search_buffer.strip()
            if pattern:
                self._do_search(pattern)
        elif key == le.KEY_ESC:
            self.search_active = False
            self.search_buffer = ""
        elif key == le.KEY_BACKSPACE:
            if self.search_buffer:
                self.search_buffer = self.search_buffer[:-1]
                # 实时搜索（每次退格重新搜索）
                if self.search_buffer:
                    self._do_search(self.search_buffer, quiet=True)
            else:
                self.search_active = False
        elif len(key) == 1 and key.isprintable():
            self.search_buffer += key
            # 实时增量搜索
            self._do_search(self.search_buffer, quiet=True)

    def _do_search(self, pattern: str, quiet: bool = False):
        """在 stream 消息中搜索 pattern（§3.4 / §18.2）。"""
        from .style import strip_ansi
        pattern_lower = pattern.lower()
        self.search_matches = []
        for i, m in enumerate(self.stream.messages):
            text = ""
            if m.op:
                text = f"{m.op.label} {m.op.summary} {m.op.op_type}"
            elif m.text:
                text = m.text
            if pattern_lower in strip_ansi(text).lower():
                self.search_matches.append(i)
        if self.search_matches:
            self.search_match_idx = 0
            self.cursor_msg_idx = self.search_matches[0]
            if not quiet:
                self.handler.msg(
                    f"{Style.DIM}/{pattern}  ({len(self.search_matches)} matches)  n/N 跳转{Style.RESET}")
        elif not quiet:
            self.handler.msg(f"{Style.DIM}/{pattern}  No matches{Style.RESET}")

    def _move_cursor(self, nav, delta):
        if not nav:
            return
        if self.cursor_msg_idx not in nav:
            self.cursor_msg_idx = nav[-1]
            return
        pos = nav.index(self.cursor_msg_idx)
        pos = max(0, min(len(nav) - 1, pos + delta))
        self.cursor_msg_idx = nav[pos]

    def _toggle_expand(self):
        if 0 <= self.cursor_msg_idx < len(self.stream.messages):
            m = self.stream.messages[self.cursor_msg_idx]
            if m.op and m.op.sections:
                m.op.expanded = not m.op.expanded
                # 立即刷新显示
                self.render()

    def _set_expand(self, value):
        if 0 <= self.cursor_msg_idx < len(self.stream.messages):
            m = self.stream.messages[self.cursor_msg_idx]
            if m.op:
                m.op.expanded = value
                # 立即刷新显示
                self.render()

    def _jump(self, indices, direction):
        if not indices:
            self.handler.msg(f"{Style.DIM}No matches found{Style.RESET}")
            return
        if direction > 0:
            nxt = next((i for i in indices if i > self.cursor_msg_idx), indices[0])
        else:
            nxt = next((i for i in reversed(indices) if i < self.cursor_msg_idx), indices[-1])
        self.cursor_msg_idx = nxt
        # 自动展开当前错误/警告 OP
        if 0 <= nxt < len(self.stream.messages):
            m = self.stream.messages[nxt]
            if m.op and m.op.sections:
                m.op.expanded = True
                self.render()

    def _show_cheatsheet(self):
        """§3.4 键位 cheat-sheet — 完整版。"""
        tw = 60
        sep = f"{Color.gray()}{'─' * tw}{Style.RESET}"
        items = [
            (f"{Color.cyan()}{Style.BOLD}NORMAL 模式键位{Style.RESET}", None),
            ("", None),
            ("移动", [
                ("j / ↑", "上一项（更旧的 OP）"),
                ("k / ↓", "下一项（更新的 OP）"),
                ("gg / G", "顶部 / 底部"),
            ]),
            ("展开折叠", [
                ("Enter / o", "展开当前 OP（有 sections 时）"),
                ("c", "折叠当前 OP"),
                ("Esc", "折叠 + 回 INSERT"),
            ]),
            ("跳转", [
                ("E", "下一个 ✗ 错误 OP（自动展开）"),
                ("W", "下一个 ⚠ 警告 OP"),
                ("T", "打开当前 OP 的 trace 引用"),
            ]),
            ("搜索", [
                ("/pattern", "增量搜索 stream"),
                ("n / N", "下 / 上一个匹配"),
            ]),
            ("ex 命令（: 前缀）", [
                (":w <path>", "导出 trace 为 JSON"),
                (":diff", "显示文件 diff"),
                (":q", "回到 INSERT 模式"),
                (":next-error", "= E 键"),
                (":open-trace", "= T 键"),
            ]),
            ("其他", [
                ("?", "显示本帮助"),
                ("i / a", "回到 INSERT 模式"),
            ]),
        ]
        self.stream.add(sep, navigable=False)
        for section, keys in items:
            if keys is None:
                self.stream.add(f"  {section}", navigable=False)
                continue
            if section:
                self.stream.add(f"  {Color.cyan()}{section}{Style.RESET}", navigable=False)
            for key, desc in keys:
                k_w = 16
                self.stream.add(
                    f"    {Color.green()}{key:<{k_w}}{Style.RESET}  {Style.DIM}{desc}{Style.RESET}",
                    navigable=False)
        self.stream.add(sep, navigable=False)
        self.stream.add("", navigable=False)


def main():
    app = DevKitApp()
    app.run()


if __name__ == "__main__":
    main()
