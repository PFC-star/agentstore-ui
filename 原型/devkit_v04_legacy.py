#!/usr/bin/env python3
"""
DevKit Interactive Prototype v0.4
==================================

LEGACY / NOT CURRENT:
当前 DevKit 主实现是 `原型/devkit/`。本文件保留早期 v0.4 单文件原型，
不再作为命令矩阵、MCP 流程或开发者旅程的实现依据。

按照 devkit产品交互设计.md v0.4 规范实现。

核心特性：
- 三区布局：Topbar + Stream + Statusbar + Inputbar
- 双模式：INSERT / NORMAL
- 完全取消 AI 辅助：仅提供工程化工具
- 命令系统：/login /new /open /doctor /run /test /submit 等
- 状态持久化：session/workspace/project

Run: python devkit_v04.py
"""

import json
import time
import sys
import os
import shutil
import readchar
import yaml
from dataclasses import dataclass, field, asdict
from typing import Optional, List, Dict, Any, Callable
from pathlib import Path
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from pydantic import BaseModel, Field, ValidationError, field_validator

# ============================================================================
# ANSI 颜色与样式
# ============================================================================

class Style:
    """ANSI 转义序列"""
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"

    # 前景色
    BLACK = "\033[30m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    MAGENTA = "\033[35m"
    CYAN = "\033[36m"
    WHITE = "\033[37m"

    # 背景色
    BG_BLACK = "\033[40m"
    BG_RED = "\033[41m"
    BG_GREEN = "\033[42m"
    BG_BLUE = "\033[44m"

    # 控制
    CLEAR_SCREEN = "\033[2J\033[H"
    CLEAR_LINE = "\033[2K"
    SAVE_CURSOR = "\033[s"
    RESTORE_CURSOR = "\033[u"
    HIDE_CURSOR = "\033[?25l"
    SHOW_CURSOR = "\033[?25h"
    MOVE_UP = "\033[1A"


# ============================================================================
# Schema 模型（Pydantic）
# ============================================================================

class SkillConfig(BaseModel):
    """Skill YAML 配置模型"""
    name: str = Field(..., description="Skill 名称")
    description: str = Field(..., description="Skill 描述")
    version: str = Field(default="1.0.0", description="版本号")
    author: Optional[str] = Field(default=None, description="作者")
    parameters: Optional[Dict[str, Any]] = Field(default_factory=dict, description="参数定义")
    implementation: Optional[str] = Field(default=None, description="实现代码路径")

    @field_validator('name')
    @classmethod
    def validate_name(cls, v):
        if not v or not v.strip():
            raise ValueError("name 不能为空")
        return v.strip()


class ToolConfig(BaseModel):
    """Tool YAML 配置模型"""
    name: str = Field(..., description="Tool 名称")
    description: str = Field(..., description="Tool 描述")
    version: str = Field(default="1.0.0", description="版本号")
    author: Optional[str] = Field(default=None, description="作者")
    input_schema: Optional[Dict[str, Any]] = Field(default_factory=dict, description="输入 Schema")
    output_schema: Optional[Dict[str, Any]] = Field(default_factory=dict, description="输出 Schema")
    implementation: Optional[str] = Field(default=None, description="实现代码路径")

    @field_validator('name')
    @classmethod
    def validate_name(cls, v):
        if not v or not v.strip():
            raise ValueError("name 不能为空")
        return v.strip()


class PromptConfig(BaseModel):
    """Prompt YAML 配置模型"""
    name: str = Field(..., description="Prompt 名称")
    description: str = Field(..., description="Prompt 描述")
    version: str = Field(default="1.0.0", description="版本号")
    author: Optional[str] = Field(default=None, description="作者")
    template: str = Field(..., description="Prompt 模板")
    variables: Optional[List[str]] = Field(default_factory=list, description="变量列表")

    @field_validator('name')
    @classmethod
    def validate_name(cls, v):
        if not v or not v.strip():
            raise ValueError("name 不能为空")
        return v.strip()

    @field_validator('template')
    @classmethod
    def validate_template(cls, v):
        if not v or not v.strip():
            raise ValueError("template 不能为空")
        return v


class AgentConfig(BaseModel):
    """Agent YAML 配置模型"""
    name: str = Field(..., description="Agent 名称")
    description: str = Field(..., description="Agent 描述")
    version: str = Field(default="1.0.0", description="版本号")
    author: Optional[str] = Field(default=None, description="作者")
    model: Optional[str] = Field(default="claude-opus-4", description="使用的模型")
    skills: Optional[List[str]] = Field(default_factory=list, description="启用的 Skills")
    tools: Optional[List[str]] = Field(default_factory=list, description="启用的 Tools")
    prompts: Optional[List[str]] = Field(default_factory=list, description="启用的 Prompts")

    @field_validator('name')
    @classmethod
    def validate_name(cls, v):
        if not v or not v.strip():
            raise ValueError("name 不能为空")
        return v.strip()


# ============================================================================
# 状态管理
# ============================================================================

STATE_FILE = Path.home() / ".devkit_prototype_state.json"
VERSION = "0.4.0"


@dataclass
class AppState:
    """全局应用状态"""
    # 账号
    logged_in: bool = False
    account: str = ""
    online: bool = True

    # 项目
    current_project: Optional[str] = None
    project_path: Optional[str] = None
    projects: List[Dict[str, Any]] = field(default_factory=list)

    # Session / Workspace
    current_session: Optional[str] = None
    current_workspace: Optional[str] = None
    workspace_mode: str = "append"
    sessions: Dict[str, Dict[str, Any]] = field(default_factory=dict)

    # 资源
    skills: List[Dict[str, Any]] = field(default_factory=list)
    tools: List[Dict[str, Any]] = field(default_factory=list)
    prompts: List[Dict[str, Any]] = field(default_factory=list)
    mcps: List[Dict[str, Any]] = field(default_factory=list)
    env_vars: Dict[str, str] = field(default_factory=dict)

    # 版本与提交
    current_version: str = "0.0.0"
    submissions: List[Dict[str, Any]] = field(default_factory=list)

    # 模式
    edit_mode: str = "INSERT"  # INSERT / NORMAL
    plan_control: str = "locked"  # none / locked / editable

    # NORMAL 模式导航
    cursor_line: int = 0  # 当前光标所在行（相对于可见消息）
    expanded_nodes: Dict[int, bool] = field(default_factory=dict)  # 节点展开状态 {msg_index: expanded}

    # 文件监听
    file_watch_enabled: bool = True  # 是否启用文件监听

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
# 文件监听
# ============================================================================

class ProjectFileWatcher(FileSystemEventHandler):
    """监听项目文件变化"""

    def __init__(self, project_path: str, callback: Callable[[str, str], None]):
        """
        Args:
            project_path: 项目根目录
            callback: 回调函数 (event_type, file_path) -> None
        """
        super().__init__()
        self.project_path = Path(project_path)
        self.callback = callback
        self.watched_patterns = [
            "agent.yaml",
            "skills/*.yaml",
            "tools/*.yaml",
            "prompts/*.yaml",
            "knowledge/*",
            ".env"
        ]

    def _should_notify(self, path: str) -> bool:
        """判断是否应该通知此文件变化"""
        rel_path = Path(path).relative_to(self.project_path)
        path_str = str(rel_path)

        # 忽略隐藏文件和临时文件
        if any(part.startswith('.') for part in rel_path.parts):
            if not path_str.startswith('.env'):
                return False
        if path_str.endswith('~') or path_str.endswith('.swp'):
            return False

        # 检查是否匹配监听模式
        for pattern in self.watched_patterns:
            if '*' in pattern:
                prefix = pattern.split('*')[0]
                if path_str.startswith(prefix):
                    return True
            else:
                if path_str == pattern:
                    return True
        return False

    def on_modified(self, event):
        if not event.is_directory and self._should_notify(event.src_path):
            self.callback("modified", event.src_path)

    def on_created(self, event):
        if not event.is_directory and self._should_notify(event.src_path):
            self.callback("created", event.src_path)

    def on_deleted(self, event):
        if not event.is_directory and self._should_notify(event.src_path):
            self.callback("deleted", event.src_path)


# ============================================================================
# UI 渲染
# ============================================================================

@dataclass
class Message:
    """消息对象"""
    text: str
    msg_type: str = "normal"  # normal / waterfall / command
    waterfall_data: Optional[Dict[str, Any]] = None
    is_navigable: bool = True  # 是否可以被光标选中


class CommandCompleter:
    """命令补全器"""

    def __init__(self, app):
        self.app = app
        self.selected_index = 0

    def fuzzy_match(self, query: str, target: str) -> tuple[bool, int]:
        """
        模糊匹配算法
        返回 (是否匹配, 匹配分数)
        分数越高越好
        """
        query = query.lower()
        target = target.lower()

        if not query:
            return True, 0

        # 完全匹配
        if query == target:
            return True, 1000

        # 前缀匹配
        if target.startswith(query):
            return True, 900

        # 连续子串匹配
        if query in target:
            return True, 800

        # 单词首字母匹配
        words = target.split('_')
        initials = ''.join([w[0] for w in words if w])
        if query in initials:
            return True, 700

        # 字符分散匹配
        query_idx = 0
        target_idx = 0
        while query_idx < len(query) and target_idx < len(target):
            if query[query_idx] == target[target_idx]:
                query_idx += 1
            target_idx += 1

        if query_idx == len(query):
            return True, 600

        return False, 0

    def get_command_suggestions(self, input_text: str) -> list[dict]:
        """获取命令建议"""
        if not input_text.startswith('/'):
            return []

        query = input_text[1:]  # 去掉 /
        suggestions = []

        # 所有可用命令
        all_commands = {
            'login': 'Login to developer center',
            'register': 'Register new account',
            'logout': 'Logout current account',
            'new': 'Create new project',
            'open': 'Open existing project',
            'edit': 'Edit file',
            'skill': 'Manage skills',
            'tool': 'Manage tools',
            'prompt': 'Manage prompts',
            'run': 'Run agent',
            'test': 'Run tests',
            'build': 'Build project',
            'submit': 'Submit for review',
            'status': 'Show status',
            'help': 'Show help',
            'usage': 'Show quota and usage',
            'mcp': 'Manage MCP servers',
            'resume': 'Resume interrupted session',
        }

        for cmd, desc in all_commands.items():
            matched, score = self.fuzzy_match(query, cmd)
            if matched:
                # 检查命令是否可用
                available, reason = self._check_command_available(cmd)
                suggestions.append({
                    'command': f'/{cmd}',
                    'description': desc,
                    'score': score,
                    'available': available,
                    'reason': reason
                })

        # 按分数排序
        suggestions.sort(key=lambda x: x['score'], reverse=True)
        return suggestions[:10]  # 最多显示 10 个

    def _check_command_available(self, cmd: str) -> tuple[bool, str]:
        """检查命令是否可用"""
        # 需要登录的命令
        login_required = ['submit', 'usage', 'register']
        if cmd in login_required and not self.app.state.logged_in:
            return False, 'requires login'

        # 需要项目的命令
        project_required = ['edit', 'skill', 'tool', 'prompt', 'run', 'test', 'build', 'submit']
        if cmd in project_required and not self.app.state.current_project:
            return False, 'no project open'

        return True, ''

    def get_parameter_suggestions(self, input_text: str) -> list[dict]:
        """获取参数建议"""
        parts = input_text.split()
        if len(parts) < 1:
            return []

        cmd = parts[0][1:] if parts[0].startswith('/') else ''

        # 定义各命令的参数
        param_specs = {
            'submit': [
                {'name': '--bump', 'desc': 'patch | minor | major', 'type': 'option'},
                {'name': '--version', 'desc': 'explicit version (e.g. 0.2.0)', 'type': 'option'},
                {'name': '--note', 'desc': 'release note (or press \'e\')', 'type': 'option'},
            ],
            'run': [
                {'name': '@', 'desc': 'file path', 'type': 'file'},
                {'name': '--verbose', 'desc': 'verbose output', 'type': 'flag'},
            ],
            'new': [
                {'name': '<name>', 'desc': 'project name', 'type': 'arg'},
            ],
            'open': [
                {'name': '<name>', 'desc': 'project name', 'type': 'arg'},
            ],
        }

        if cmd not in param_specs:
            return []

        # 如果输入以空格结尾，显示所有参数
        if input_text.endswith(' '):
            return param_specs[cmd]

        # 否则过滤匹配的参数
        last_part = parts[-1] if len(parts) > 1 else ''
        suggestions = []
        for param in param_specs[cmd]:
            if param['name'].startswith(last_part):
                suggestions.append(param)

        return suggestions

    def render_completion_ui(self, input_text: str, cursor_pos: int) -> str:
        """渲染补全 UI"""
        lines = []

        # 获取建议
        if ' ' in input_text and input_text.startswith('/'):
            suggestions = self.get_parameter_suggestions(input_text)
            if suggestions:
                lines.append('┌' + '─' * 60 + '┐')
                for i, sugg in enumerate(suggestions):
                    marker = '▸' if i == self.selected_index else ' '
                    if sugg['type'] == 'option':
                        line = f"│ {marker} {sugg['name']:<20} {sugg['desc']:<35} │"
                    else:
                        line = f"│ {marker} {sugg['name']:<20} {sugg['desc']:<35} │"
                    lines.append(line)
                lines.append('└' + '─' * 60 + '┘')
        else:
            suggestions = self.get_command_suggestions(input_text)
            if suggestions:
                lines.append('┌' + '─' * 60 + '┐')
                for i, sugg in enumerate(suggestions[:8]):  # 最多显示 8 个
                    marker = '▸' if i == self.selected_index else ' '
                    cmd = sugg['command']
                    desc = sugg['description']

                    if sugg['available']:
                        line = f"│ {marker} {cmd:<20} {desc:<35} │"
                    else:
                        reason = f"({sugg['reason']})"
                        line = f"│ {marker} {cmd:<20} {desc:<25} {reason:<10} │"

                    lines.append(line)
                lines.append('└' + '─' * 60 + '┘')

        return '\n'.join(lines)

    def move_selection(self, direction: int, max_items: int):
        """移动选择"""
        self.selected_index = (self.selected_index + direction) % max_items

    def get_selected_completion(self, input_text: str) -> str:
        """获取选中的补全项"""
        if ' ' in input_text and input_text.startswith('/'):
            suggestions = self.get_parameter_suggestions(input_text)
        else:
            suggestions = self.get_command_suggestions(input_text)

        if suggestions and 0 <= self.selected_index < len(suggestions):
            if ' ' in input_text:
                # 参数补全
                return suggestions[self.selected_index]['name']
            else:
                # 命令补全
                return suggestions[self.selected_index]['command']
        return ''


class UI:
    """UI 渲染器"""

    def __init__(self, state: AppState):
        self.state = state
        self.messages: List[Message] = []

    def render_topbar(self) -> str:
        """渲染顶部状态栏（2行）"""
        # 第一行
        line1 = f"{Style.CYAN}{Style.BOLD}TrisMind DevKit{Style.RESET}"

        if self.state.current_project:
            line1 += f" · {Style.CYAN}{self.state.current_project}{Style.RESET}"
        else:
            line1 += f" · {Style.DIM}(no project){Style.RESET}"

        if self.state.current_session:
            line1 += f" · {self.state.current_session}"
        else:
            line1 += f" · {Style.DIM}(no session){Style.RESET}"

        if self.state.current_workspace:
            line1 += f" · {self.state.current_workspace}({self.state.workspace_mode})"
        else:
            line1 += f" · {Style.DIM}(no workspace){Style.RESET}"

        # 第二行
        if self.state.online:
            line2 = f"{Style.GREEN}Online{Style.RESET}"
        else:
            line2 = f"{Style.RED}Offline{Style.RESET}"

        if self.state.account:
            line2 += f" · {self.state.account}"
        else:
            line2 += f" · {Style.DIM}(not logged in){Style.RESET}"

        line2 += f" · {Style.DIM}IDE: not connected{Style.RESET}"

        if self.state.current_session:
            sess = self.state.sessions.get(self.state.current_session, {})
            ctx = sess.get('context_pct', 0)
            cost = sess.get('cost', 0)

            # ctx 颜色
            if ctx <= 50:
                ctx_color = Style.GREEN
            elif ctx <= 75:
                ctx_color = Style.YELLOW
            else:
                ctx_color = Style.RED

            line2 += f" · {ctx_color}ctx {ctx}%{Style.RESET}"
            line2 += f" · ${cost:.2f}"
        else:
            line2 += f" · {Style.DIM}ctx 0% · $0.00{Style.RESET}"

        # 分隔线
        separator = Style.DIM + "─" * 80 + Style.RESET

        return f"{line1}\n{line2}\n{separator}"

    def render_statusbar(self) -> str:
        """渲染底部状态栏"""
        separator = Style.DIM + "─" * 80 + Style.RESET

        if self.state.edit_mode == "INSERT":
            mode = f"{Style.GREEN}{Style.BOLD}-- INSERT --{Style.RESET}"
            hint = f"{Style.DIM}   /cmd  ·  @file  ·  !bash  ·  Esc for NORMAL{Style.RESET}"
        else:
            mode = f"{Style.BLUE}{Style.BOLD}-- NORMAL --{Style.RESET}"
            hint = f"{Style.DIM}   j/k move  ·  Enter expand  ·  i for INSERT{Style.RESET}"

        return f"{separator}\n{mode}{hint}"

    def add_message(self, text: str, msg_type: str = "normal", waterfall_data: Optional[Dict[str, Any]] = None, is_navigable: bool = True):
        """添加消息到流"""
        msg = Message(text=text, msg_type=msg_type, waterfall_data=waterfall_data, is_navigable=is_navigable)
        self.messages.append(msg)

    def render_messages(self, max_lines: int = 20) -> str:
        """渲染消息流（最后 N 条）"""
        visible = self.messages[-max_lines:] if len(self.messages) > max_lines else self.messages

        # 计算起始索引
        start_idx = len(self.messages) - len(visible)

        # 获取可导航消息的索引映射
        navigable_indices = [i for i, msg in enumerate(visible) if msg.is_navigable]

        # 确保光标在有效范围内
        if self.state.edit_mode == "NORMAL" and navigable_indices:
            self.state.cursor_line = max(0, min(self.state.cursor_line, len(navigable_indices) - 1))

        lines = []
        for i, msg in enumerate(visible):
            actual_idx = start_idx + i

            # 判断是否是当前光标行（基于可导航消息的相对位置）
            is_cursor = False
            if self.state.edit_mode == "NORMAL" and msg.is_navigable:
                navigable_position = navigable_indices.index(i) if i in navigable_indices else -1
                is_cursor = (navigable_position == self.state.cursor_line)

            # 渲染消息
            if msg.msg_type == "waterfall" and msg.waterfall_data:
                rendered = self._render_waterfall_message(msg, actual_idx, is_cursor)
            else:
                rendered = self._render_normal_message(msg, is_cursor)

            lines.append(rendered)

        return "\n".join(lines)

    def _render_normal_message(self, msg: Message, is_cursor: bool) -> str:
        """渲染普通消息"""
        if is_cursor:
            # 使用箭头指示器 + 反色高亮
            return f"{Style.GREEN}▸ {Style.RESET}{Style.BG_BLUE}{Style.WHITE}{msg.text}{Style.RESET}"
        else:
            return f"  {msg.text}"

    def _render_waterfall_message(self, msg: Message, msg_idx: int, is_cursor: bool) -> str:
        """渲染 Waterfall 消息"""
        data = msg.waterfall_data
        expanded = self.state.expanded_nodes.get(msg_idx, False)

        # 展开/折叠图标
        icon = "▼" if expanded else "▶"

        # 基础行（不包含时间戳，因为已经在 data 中）
        base_line = f"{data['timestamp']} {data['icon']} {data['operation']}   {Style.DIM}{data['detail']}{Style.RESET}"

        if is_cursor:
            # 光标指示器 + 展开图标
            cursor_marker = f"{Style.GREEN}▸ {Style.DIM}{icon}{Style.RESET}"
            # 高亮整行
            base_line = f"{cursor_marker} {Style.BG_BLUE}{Style.WHITE}{base_line}{Style.RESET}"
        else:
            # 只显示展开图标
            cursor_marker = f"  {Style.DIM}{icon}{Style.RESET}"
            base_line = f"{cursor_marker} {base_line}"

        # 如果展开，显示详细信息
        if expanded and data.get('extra_info'):
            extra_lines = []
            for key, value in data['extra_info'].items():
                extra_lines.append(f"      {Style.DIM}{key}: {value}{Style.RESET}")
            return base_line + "\n" + "\n".join(extra_lines)

        return base_line

    def clear_screen(self):
        """清屏"""
        print(Style.CLEAR_SCREEN, end='')


# ============================================================================
# 交互式组件
# ============================================================================

class Selector:
    """交互式选择器（支持键盘导航）"""

    def __init__(self, options: List[tuple], title: str = ""):
        """
        options: [(label, value, description), ...]
        """
        self.options = options
        self.title = title
        self.selected = 0

    def render(self):
        """渲染选项列表"""
        if self.title:
            print(f"\n{Style.CYAN}{Style.BOLD}{self.title}{Style.RESET}\n")

        for i, (label, value, desc) in enumerate(self.options):
            if i == self.selected:
                marker = f"{Style.GREEN}▸{Style.RESET}"
                label_style = f"{Style.GREEN}{Style.BOLD}"
            else:
                marker = " "
                label_style = Style.DIM

            print(f"  {marker} {label_style}{label}{Style.RESET}")
            if desc:
                print(f"      {Style.DIM}{desc}{Style.RESET}")

        print(f"\n{Style.DIM}↑/k up  ↓/j down  Enter select  Esc cancel{Style.RESET}")

    def run(self) -> Optional[Any]:
        """运行选择器，返回选中的 value 或 None"""
        print(Style.HIDE_CURSOR, end='')

        try:
            while True:
                # 清屏并渲染
                print(Style.CLEAR_SCREEN, end='')
                self.render()

                # 读取按键
                key = readchar.readkey()

                if key == readchar.key.UP or key == 'k':
                    self.selected = (self.selected - 1) % len(self.options)
                elif key == readchar.key.DOWN or key == 'j':
                    self.selected = (self.selected + 1) % len(self.options)
                elif key == readchar.key.ENTER or key == '\r' or key == '\n':
                    return self.options[self.selected][1]
                elif key == readchar.key.ESC or key == '\x1b':
                    return None
        finally:
            print(Style.SHOW_CURSOR, end='')


class PathSelector:
    """交互式路径选择器"""

    def __init__(self, title: str = "Select Path", initial_path: str = ""):
        self.title = title
        self.current_path = Path(initial_path).expanduser() if initial_path else Path.home()
        if not self.current_path.exists():
            self.current_path = Path.home()
        self.selected = 0
        self.input_mode = False  # 是否在输入模式
        self.input_buffer = ""  # 输入缓冲区

    def get_items(self):
        """获取当前目录的项目列表"""
        items = []

        # 添加父目录选项（如果不是根目录）
        if self.current_path != self.current_path.parent:
            items.append(("📁 ..", self.current_path.parent, True))

        # 添加当前目录（用于选择当前路径）
        items.append(("📍 . (current directory)", self.current_path, False))

        try:
            # 列出目录内容
            entries = sorted(self.current_path.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower()))
            for entry in entries:
                # 跳过隐藏文件（可选）
                if entry.name.startswith('.') and entry.name not in ['.']:
                    continue

                if entry.is_dir():
                    items.append((f"📁 {entry.name}/", entry, True))
                # 不显示文件，只显示目录
        except PermissionError:
            pass

        return items

    def render(self):
        """渲染路径选择器"""
        print(Style.CLEAR_SCREEN, end='')

        if self.title:
            print(f"\n{Style.CYAN}{Style.BOLD}{self.title}{Style.RESET}\n")

        # 显示当前路径
        print(f"{Style.DIM}Current path:{Style.RESET} {Style.BOLD}{self.current_path}{Style.RESET}\n")

        if self.input_mode:
            # 输入模式：显示文本输入
            print(f"{Style.YELLOW}Enter path manually:{Style.RESET}")
            print(f"{Style.GREEN}▸{Style.RESET} {self.input_buffer}")
            print(f"\n{Style.DIM}Enter to confirm  ·  Esc to cancel{Style.RESET}")
        else:
            # 浏览模式：显示目录列表
            items = self.get_items()

            for i, (label, path, is_dir) in enumerate(items):
                if i == self.selected:
                    marker = f"{Style.GREEN}▸{Style.RESET}"
                    label_style = f"{Style.GREEN}{Style.BOLD}"
                else:
                    marker = " "
                    label_style = ""

                print(f"  {marker} {label_style}{label}{Style.RESET}")

            print(f"\n{Style.DIM}↑/k up  ·  ↓/j down  ·  Enter select/enter  ·  / manual input  ·  Esc cancel{Style.RESET}")

    def run(self) -> Optional[str]:
        """运行路径选择器，返回选中的路径或 None"""
        print(Style.HIDE_CURSOR, end='')

        try:
            while True:
                self.render()

                if self.input_mode:
                    # 输入模式
                    key = readchar.readkey()

                    if key == readchar.key.ENTER or key == '\r' or key == '\n':
                        # 确认输入
                        path_str = self.input_buffer.strip()
                        if path_str:
                            expanded_path = Path(path_str).expanduser()
                            if expanded_path.is_absolute():
                                return str(expanded_path)
                            else:
                                return str(self.current_path / expanded_path)
                        return str(self.current_path)
                    elif key == readchar.key.ESC or key == '\x1b':
                        # 返回浏览模式
                        self.input_mode = False
                        self.input_buffer = ""
                    elif key == readchar.key.BACKSPACE or key == '\x7f':
                        # 删除字符
                        if self.input_buffer:
                            self.input_buffer = self.input_buffer[:-1]
                    elif len(key) == 1 and key.isprintable():
                        # 添加字符
                        self.input_buffer += key
                else:
                    # 浏览模式
                    key = readchar.readkey()
                    items = self.get_items()

                    if key == readchar.key.UP or key == 'k':
                        self.selected = (self.selected - 1) % len(items)
                    elif key == readchar.key.DOWN or key == 'j':
                        self.selected = (self.selected + 1) % len(items)
                    elif key == readchar.key.ENTER or key == '\r' or key == '\n':
                        if items:
                            label, selected_path, is_dir = items[self.selected]
                            if is_dir and selected_path != self.current_path:
                                # 进入目录
                                self.current_path = selected_path
                                self.selected = 0
                            else:
                                # 选择当前路径
                                return str(selected_path)
                    elif key == '/':
                        # 切换到手动输入模式
                        self.input_mode = True
                        self.input_buffer = str(self.current_path) + "/"
                    elif key == readchar.key.ESC or key == '\x1b':
                        return None
        finally:
            print(Style.SHOW_CURSOR, end='')


class Wizard:
    """多步向导基类"""

    def __init__(self, title: str):
        self.title = title
        self.steps: List[Dict[str, Any]] = []
        self.results: Dict[str, Any] = {}

    def add_step(self, name: str, prompt: str, step_type: str, **kwargs):
        """添加步骤"""
        self.steps.append({
            "name": name,
            "prompt": prompt,
            "type": step_type,
            **kwargs
        })

    def run(self) -> Optional[Dict[str, Any]]:
        """运行向导，返回结果字典或 None（取消）"""
        print(Style.CLEAR_SCREEN, end='')
        print(f"{Style.CYAN}{Style.BOLD}{self.title}{Style.RESET}\n")

        for i, step in enumerate(self.steps):
            print(f"{Style.DIM}Step {i+1}/{len(self.steps)}{Style.RESET}")
            print(f"{Style.BOLD}{step['prompt']}{Style.RESET}\n")

            if step["type"] == "select":
                # 选择器
                selector = Selector(step["options"], "")
                result = selector.run()
                if result is None:
                    return None
                self.results[step["name"]] = result

            elif step["type"] == "path":
                # 路径选择器
                initial = step.get("default", "")
                path_selector = PathSelector(step['prompt'], initial)
                result = path_selector.run()
                if result is None:
                    return None
                self.results[step["name"]] = result

            elif step["type"] == "input":
                # 文本输入
                default = step.get("default", "")
                hint = f" [{default}]" if default else ""

                print(f"{Style.GREEN}▸{Style.RESET} {hint}")
                value = input().strip()

                if not value and default:
                    value = default

                if not value and step.get("required", True):
                    print(f"{Style.RED}✗ Required field{Style.RESET}")
                    return None

                self.results[step["name"]] = value

            elif step["type"] == "confirm":
                # 确认
                print(f"{Style.YELLOW}Confirm? (y/n){Style.RESET} ", end='')
                answer = input().strip().lower()

                if answer not in ['y', 'yes']:
                    return None

                self.results[step["name"]] = True

            print()

        return self.results


# ============================================================================
# 命令处理器
# ============================================================================

class CommandHandler:
    """命令处理器"""

    def __init__(self, state: AppState, ui: UI, app=None):
        self.state = state
        self.ui = ui
        self.app = app  # 引用主应用，用于调用文件监听等功能

    def msg(self, text: str, color: str = ""):
        """输出消息"""
        self.ui.add_message(f"{color}{text}{Style.RESET}", msg_type="normal")

    def timestamp(self) -> str:
        """当前时间戳"""
        return time.strftime("[%H:%M:%S]")

    def success(self, text: str, details: List[str] = None):
        """成功消息"""
        self.msg(f"{self.timestamp()} {Style.GREEN}{Style.BOLD}✓{Style.RESET} {text}")
        if details:
            for d in details:
                self.msg(f"            {Style.DIM}{d}{Style.RESET}")
        self.msg("")

    def error(self, text: str, root: str = "", suggested: List[tuple] = None):
        """错误消息"""
        self.msg(f"{self.timestamp()} {Style.RED}{Style.BOLD}✗{Style.RESET} {text}")
        if root:
            self.msg(f"  {Style.DIM}{root}{Style.RESET}")
        if suggested:
            self.msg("")
            self.msg(f"{Style.DIM}Suggested:{Style.RESET}")
            for cmd, desc in suggested:
                self.msg(f"  {Style.GREEN}{cmd}{Style.RESET}")
                self.msg(f"    {Style.DIM}{desc}{Style.RESET}")
        self.msg("")

    def info(self, text: str):
        """信息消息"""
        self.msg(f"{self.timestamp()} {Style.BLUE}{Style.BOLD}▸{Style.RESET} {text}")

    # ------------------------------------------------------------------ 命令

    def cmd_login(self, args: str):
        """登录"""
        if self.state.logged_in:
            self.error("Already logged in", f"account={self.state.account}",
                       [("/logout", "sign out")])
            return

        self.info("login.start")
        self.msg(f"            Opening browser: http://localhost:53127/login?state=8f3a...")
        self.msg(f"            {Style.DIM}Waiting for browser authentication...{Style.RESET}")
        self.msg("")

        # 模拟登录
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

    def cmd_usage(self, args: str):
        """查看用量统计"""
        if not self.state.logged_in:
            self.error("Not logged in", "", [("/login", "sign in to view usage")])
            return

        self.msg(f"{Style.CYAN}{Style.BOLD}Usage Statistics{Style.RESET}")
        self.msg("")
        self.msg(f"  Account: {self.state.account}")
        self.msg(f"  Tier: developer")
        self.msg("")
        self.msg(f"  {Style.BOLD}This Month:{Style.RESET}")
        self.msg(f"    Runs: 142")
        self.msg(f"    Tokens: 1.2M (input) + 450K (output)")
        self.msg(f"    Cost: $8.50")
        self.msg("")

    def cmd_quota(self, args: str):
        """查看配额"""
        if not self.state.logged_in:
            self.error("Not logged in", "", [("/login", "sign in to view quota")])
            return

        self.msg(f"{Style.CYAN}{Style.BOLD}Quota & Limits{Style.RESET}")
        self.msg("")
        self.msg(f"  Tier: developer")
        self.msg(f"  Monthly Limit: 10M tokens")
        self.msg(f"  Used: 1.65M tokens (16.5%)")
        self.msg(f"  Remaining: 8.35M tokens")
        self.msg("")
        bar = "█" * 16 + "░" * 84
        self.msg(f"  [{bar}] 16.5%")
        self.msg("")

    def cmd_cost(self, args: str):
        """查看费用"""
        if not self.state.logged_in:
            self.error("Not logged in", "", [("/login", "sign in to view cost")])
            return

        self.msg(f"{Style.CYAN}{Style.BOLD}Cost Summary{Style.RESET}")
        self.msg("")
        self.msg(f"  {Style.BOLD}Current Session:{Style.RESET}")
        sess = self.state.sessions.get(self.state.current_session, {})
        self.msg(f"    Cost: ${sess.get('cost', 0.0):.2f}")
        self.msg("")
        self.msg(f"  {Style.BOLD}This Month:{Style.RESET}")
        self.msg(f"    Total: $8.50")
        self.msg(f"    Breakdown:")
        self.msg(f"      Input tokens:  $5.20")
        self.msg(f"      Output tokens: $3.30")
        self.msg("")

    def cmd_config(self, args: str):
        """配置设置"""
        if not args:
            # 显示当前配置
            self.msg(f"{Style.CYAN}{Style.BOLD}Configuration{Style.RESET}")
            self.msg("")
            self.msg(f"  theme: default")
            self.msg(f"  bell: on")
            self.msg(f"  notify: on")
            self.msg(f"  editor: {os.environ.get('EDITOR', 'vim')}")
            self.msg("")
            self.msg(f"{Style.DIM}Use /config <key> <value> to change settings{Style.RESET}")
            self.msg("")
            return

        # 修改配置
        parts = args.split(maxsplit=1)
        if len(parts) < 2:
            self.error("Usage: /config <key> <value>")
            return

        key, value = parts
        self.msg(f"{Style.GREEN}✓{Style.RESET} {key} = {value}")
        self.msg("")

    def cmd_theme(self, args: str):
        """主题设置"""
        themes = ["default", "dark", "light", "claude"]

        if not args:
            self.msg(f"{Style.CYAN}{Style.BOLD}Available Themes{Style.RESET}")
            self.msg("")
            for theme in themes:
                marker = "●" if theme == "default" else "○"
                self.msg(f"  {marker} {theme}")
            self.msg("")
            self.msg(f"{Style.DIM}Use /theme <name> to switch{Style.RESET}")
            self.msg("")
            return

        if args not in themes:
            self.error(f"Unknown theme: {args}", f"Available: {', '.join(themes)}")
            return

        self.success(f"Theme switched to: {args}")

    def cmd_upgrade(self, args: str):
        """检查更新"""
        self.info("upgrade.check")
        self.msg(f"            checking for updates...")
        self.msg("")
        self.msg(f"  Current version: v0.5.1")
        self.msg(f"  Latest version: v0.5.1")
        self.msg("")
        self.msg(f"  {Style.GREEN}✓{Style.RESET} You are using the latest version")
        self.msg("")

    def cmd_search(self, args: str):
        """跨项目搜索"""
        if not args:
            self.error("Usage: /search <query>")
            return

        self.info(f"search.query  \"{args}\"")
        self.msg("")
        self.msg(f"  {Style.DIM}Searching across all projects...{Style.RESET}")
        self.msg("")
        self.msg(f"  {Style.CYAN}Results (2):{Style.RESET}")
        self.msg(f"    market-research-agent/agent.yaml:12")
        self.msg(f"    test-agent/skills/web_search.yaml:8")
        self.msg("")

    def cmd_new(self, args: str):
        """新建项目（交互式向导）"""
        # 如果提供了参数，使用快速模式
        if args:
            parts = args.split()
            name = parts[0]
            path = parts[1] if len(parts) > 1 else str(Path.home() / "agents" / name)
            template = parts[2] if len(parts) > 2 else "minimal"
            self._create_project(name, path, template)
            return

        # 交互式向导
        wizard = Wizard("Create New Agent Project")

        # Step 1: 项目名称
        wizard.add_step(
            "name",
            "Enter project name:",
            "input",
            required=True
        )

        # Step 2: 选择模板
        wizard.add_step(
            "template",
            "Choose a template:",
            "select",
            options=[
                ("Minimal", "minimal", "Basic structure (agent.yaml + test + workspace)"),
                ("Full", "full", "Complete structure (skills, tools, prompts, knowledge)"),
                ("Empty", "empty", "Just agent.yaml"),
            ]
        )

        # Step 3: 项目路径（使用路径选择器）
        wizard.add_step(
            "path",
            "Choose project path:",
            "path",
            default=str(Path.home() / "agents")
        )

        # 运行向导
        result = wizard.run()

        if result is None:
            self.error("Project creation cancelled")
            return

        # 处理路径
        name = result["name"]
        template = result["template"]
        path = result["path"] or str(Path.home() / "agents" / name)

        self._create_project(name, path, template)

    def _create_project(self, name: str, path: str, template: str):
        """创建项目（内部方法）"""
        self.info("new.scaffold")
        self.msg(f"            target  {path}  template={template}")
        self.msg("")

        # 创建项目根目录
        project_path = Path(path)
        try:
            project_path.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            self.error(f"Failed to create directory: {e}")
            return

        # 根据模板创建文件和目录
        dirs_to_create = []
        files_to_create = []

        if template == "minimal":
            dirs_to_create = ["test/cases", "workspace", ".trismind"]
            files_to_create = [("agent.yaml", self._get_agent_yaml_stub(name))]
        elif template == "full":
            dirs_to_create = ["skills", "tools", "prompts", "knowledge", "test/cases", "workspace", ".trismind"]
            files_to_create = [("agent.yaml", self._get_agent_yaml_stub(name))]
        elif template == "empty":
            dirs_to_create = []
            files_to_create = [("agent.yaml", self._get_agent_yaml_stub(name))]

        # 创建目录
        for dir_name in dirs_to_create:
            dir_path = project_path / dir_name
            try:
                dir_path.mkdir(parents=True, exist_ok=True)
                self.msg(f"            {Style.GREEN}✓{Style.RESET} {Style.DIM}{dir_name}/             (created){Style.RESET}")
            except Exception as e:
                self.msg(f"            {Style.RED}✗{Style.RESET} {Style.DIM}{dir_name}/             (failed: {e}){Style.RESET}")

        # 创建文件
        for file_name, content in files_to_create:
            file_path = project_path / file_name
            try:
                file_path.write_text(content)
                self.msg(f"            {Style.GREEN}✓{Style.RESET} {Style.DIM}{file_name}          (created){Style.RESET}")
            except Exception as e:
                self.msg(f"            {Style.RED}✗{Style.RESET} {Style.DIM}{file_name}          (failed: {e}){Style.RESET}")

        # 创建 .trismind 配置文件
        if ".trismind" in dirs_to_create:
            trismind_config = project_path / ".trismind" / "config.json"
            try:
                trismind_config.write_text(json.dumps({
                    "version": "1.0",
                    "project": name,
                    "created": time.strftime("%Y-%m-%d %H:%M:%S")
                }, indent=2))
                self.msg(f"            {Style.GREEN}✓{Style.RESET} {Style.DIM}.trismind/config.json (created){Style.RESET}")
            except Exception as e:
                self.msg(f"            {Style.RED}✗{Style.RESET} {Style.DIM}.trismind/config.json (failed: {e}){Style.RESET}")

        self.msg("")

        self.state.add_project(name, path, template)
        self.state.current_project = name
        self.state.project_path = path

        # 自动创建 session/workspace
        sess_id = f"sess_{len(self.state.sessions) + 1:03d}"
        ws_id = f"ws_{len(self.state.sessions) + 1:03d}"
        self.state.current_session = sess_id
        self.state.current_workspace = ws_id
        self.state.workspace_mode = "append"
        self.state.sessions[sess_id] = {
            "project": name,
            "workspace": ws_id,
            "context_pct": 2,
            "cost": 0.0,
        }
        self.state.save()

        self.success("new.done", [
            f"project       {name}",
            f"session       {sess_id} (auto-created)",
            f"workspace     {ws_id} (mode=append, fresh)",
            "DevKit 已切换到该项目。无需手动 cd。",
        ])

        self.msg(f"{Style.DIM}Suggested:{Style.RESET}")
        self.msg(f"  {Style.GREEN}/edit agent.yaml{Style.RESET}       {Style.DIM}编辑 Agent 入口{Style.RESET}")
        self.msg(f"  {Style.GREEN}/help{Style.RESET}                  {Style.DIM}查看所有命令{Style.RESET}")
        self.msg("")

        # 启动文件监听
        if self.app:
            self.app.start_file_watcher()

    def _get_agent_yaml_stub(self, name: str) -> str:
        """生成 agent.yaml 骨架内容"""
        return f"""# Agent Configuration
name: {name}
version: 1.0.0
description: Agent created with DevKit

# Runtime settings
runtime:
  model: claude-opus-4
  temperature: 0.7
  max_tokens: 4096

# Skills (optional)
skills: []

# Tools (optional)
tools: []

# Prompts (optional)
prompts: []

# Knowledge base (optional)
knowledge: []
"""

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
            # 交互式选择项目
            options = [
                (p['name'], p['name'], f"{p['path']} · {p.get('last_opened', 'never')}")
                for p in self.state.projects
            ]

            selector = Selector(options, title="Recent Projects")
            selected = selector.run()

            if selected is None:
                self.msg(f"{Style.DIM}Cancelled{Style.RESET}\n")
                return

            p = self.state.get_project(selected)
            if p:
                self._activate_project(p)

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
                "project": p["name"],
                "workspace": ws_id,
                "context_pct": 1,
                "cost": 0.0,
            }

        self.state.save()
        self.success(f"opened {p['name']}", [p["path"]])

        # 启动文件监听
        if self.app:
            self.app.start_file_watcher()

    def cmd_doctor(self, args: str):
        """环境检查"""
        if not self.state.current_project:
            self.error("No project open")
            return

        self.info(f"doctor.run  project={self.state.current_project}")
        self.msg("")

        checks = [
            ("✓", Style.GREEN, "runtime", "python 3.11+  ok"),
            ("✓", Style.GREEN, "devkit", f"v{VERSION}  ok"),
            ("✓", Style.GREEN, "agent.yaml", "schema ok"),
            ("✓" if self.state.skills else "⚠",
             Style.GREEN if self.state.skills else Style.YELLOW,
             "skills", f"{len(self.state.skills)} found"),
            ("✓" if self.state.tools else "⚠",
             Style.GREEN if self.state.tools else Style.YELLOW,
             "tools", f"{len(self.state.tools)} found"),
        ]

        for sym, color, name, val in checks:
            self.msg(f"  {color}{sym}{Style.RESET} {name:<22} {Style.DIM}{val}{Style.RESET}")

        self.msg("")

    def cmd_run(self, args: str):
        """运行 Agent"""
        if not self.state.current_project:
            self.error("No project open")
            return

        prompt = args.strip().strip('"').strip("'")

        self.info("run.start")
        self.msg(f"            session    {self.state.current_session}")
        self.msg(f"            workspace  {self.state.current_workspace} ({self.state.workspace_mode})")
        if prompt:
            self.msg(f"            {Style.DIM}prompt     {prompt[:60]}{Style.RESET}")
        self.msg("")

        # 模拟 Waterfall trace
        trace = [
            ("00:00.112", "▸", Style.BLUE, "session_start", "7ms", {"model": "claude-opus-4", "temperature": "0.7"}),
            ("00:00.158", "✓", Style.GREEN, "prompt_rendered", "tokens=1.2k", {"input_tokens": "1200", "cached": "0"}),
            ("00:01.500", "✓", Style.GREEN, "tool.web_search", "hits=8", {"query": prompt[:30] if prompt else "test", "sources": "8"}),
            ("00:02.800", "✓", Style.GREEN, "skill.research_report", "1.4s", {"duration": "1.4s", "output_size": "18.4KB"}),
        ]

        for ts, icon, color, op, detail, extra_info in trace:
            base_text = f"{Style.DIM}[{ts}]{Style.RESET} {color}{icon}{Style.RESET} {op}   {Style.DIM}{detail}{Style.RESET}"
            waterfall_data = {
                "timestamp": f"{Style.DIM}[{ts}]{Style.RESET}",
                "icon": f"{color}{icon}{Style.RESET}",
                "operation": op,
                "detail": detail,
                "extra_info": extra_info
            }
            self.ui.add_message(base_text, msg_type="waterfall", waterfall_data=waterfall_data)

        # 模拟 Approval 拦截（如果 prompt 包含 "github" 或 "create"）
        if prompt and ("github" in prompt.lower() or "create" in prompt.lower()):
            self.msg("")
            approval_granted = self._request_approval(
                tool="mcp.github.create_issue",
                effect="network: github.com (write)",
                payload='title: "Test Issue"'
            )

            if not approval_granted:
                self.error("Run cancelled by user")
                return

        # 继续执行
        final_trace = [
            ("00:03.000", "✓", Style.GREEN, "artifact.write", "report.md 18.4KB", {"file": "report.md", "size": "18.4KB"}),
            ("00:03.500", "✓", Style.GREEN, "run.done", "3.5s $0.03", {"total_time": "3.5s", "cost": "$0.03"}),
        ]

        for ts, icon, color, op, detail, extra_info in final_trace:
            base_text = f"{Style.DIM}[{ts}]{Style.RESET} {color}{icon}{Style.RESET} {op}   {Style.DIM}{detail}{Style.RESET}"
            waterfall_data = {
                "timestamp": f"{Style.DIM}[{ts}]{Style.RESET}",
                "icon": f"{color}{icon}{Style.RESET}",
                "operation": op,
                "detail": detail,
                "extra_info": extra_info
            }
            self.ui.add_message(base_text, msg_type="waterfall", waterfall_data=waterfall_data)

        self.msg("")
        self.success("Run completed", [
            "Artifacts: 1",
            "  workspace/output/report.md (18.4 KB)",
        ])

        # 更新 session
        if self.state.current_session:
            sess = self.state.sessions.get(self.state.current_session, {})
            sess["context_pct"] = min(100, sess.get("context_pct", 0) + 10)
            sess["cost"] = round(sess.get("cost", 0.0) + 0.03, 2)
            self.state.save()

    def _request_approval(self, tool: str, effect: str, payload: str) -> bool:
        """请求用户批准高风险操作"""
        self.msg(f"{Style.DIM}[00:02.900]{Style.RESET} {Style.YELLOW}⏸{Style.RESET} approval.required   tool={tool}")
        self.msg("")
        self.msg(f"  {Style.YELLOW}─ 高风险动作待确认 ─────────────────────────────────────{Style.RESET}")
        self.msg(f"  tool       {tool}")
        self.msg(f"  effect     {effect}")
        self.msg(f"  payload    {payload}")
        self.msg(f"  {Style.YELLOW}────────────────────────────────────────────────────────{Style.RESET}")
        self.msg("")
        self.msg(f"  动作：")
        self.msg(f"    {Style.GREEN}[y]{Style.RESET}  允许本次")
        self.msg(f"    {Style.GREEN}[a]{Style.RESET}  允许本次 + 该工具本会话内自动放行")
        self.msg(f"    {Style.RED}[n]{Style.RESET}  拒绝")
        self.msg(f"    {Style.CYAN}[d]{Style.RESET}  查看完整 payload")
        self.msg("")

        while True:
            print(f"{Style.YELLOW}您的选择 (y/a/n/d):{Style.RESET} ", end='', flush=True)
            choice = input().strip().lower()

            if choice == 'y':
                self.msg("")
                self.msg(f"{Style.GREEN}✓ Approved (this time only){Style.RESET}")
                self.msg("")
                return True
            elif choice == 'a':
                self.msg("")
                self.msg(f"{Style.GREEN}✓ Approved (auto-allow for this session){Style.RESET}")
                self.msg("")
                # TODO: 记录到 session 权限列表
                return True
            elif choice == 'n':
                self.msg("")
                self.msg(f"{Style.RED}✗ Denied{Style.RESET}")
                self.msg("")
                return False
            elif choice == 'd':
                self.msg("")
                self.msg(f"{Style.CYAN}完整 Payload:{Style.RESET}")
                self.msg(f"  {payload}")
                self.msg("")
            else:
                print(f"{Style.RED}Invalid choice. Please enter y/a/n/d{Style.RESET}")


    def validate_yaml_file(self, file_path: str, full_path: str) -> bool:
        """验证 YAML 文件的格式和 Schema"""
        try:
            # 读取 YAML 文件
            with open(full_path, 'r', encoding='utf-8') as f:
                data = yaml.safe_load(f)

            # 根据文件类型选择 Schema
            if file_path == "agent.yaml":
                schema = AgentConfig
            elif file_path.startswith("skills/") and file_path.endswith(".yaml"):
                schema = SkillConfig
            elif file_path.startswith("tools/") and file_path.endswith(".yaml"):
                schema = ToolConfig
            elif file_path.startswith("prompts/") and file_path.endswith(".yaml"):
                schema = PromptConfig
            else:
                # 不需要验证的文件类型
                return True

            # 验证 Schema
            schema(**data)
            return True

        except yaml.YAMLError as e:
            self.error(f"YAML syntax error in {file_path}:")
            self.msg(f"  {str(e)}")
            self.msg("")
            return False
        except ValidationError as e:
            self.error(f"Schema validation failed for {file_path}:")
            for err in e.errors():
                field = " -> ".join(str(x) for x in err['loc'])
                self.msg(f"  {field}: {err['msg']}")
            self.msg("")
            return False
        except Exception as e:
            self.error(f"Validation error: {e}")
            return False

    def cmd_edit(self, args: str):
        """编辑文件"""
        if not self.state.current_project:
            self.error("No project open")
            return

        if not args:
            self.error("Usage: /edit <file>", "", [
                ("agent.yaml", "编辑 Agent 配置"),
                ("skills/<name>.yaml", "编辑 Skill"),
            ])
            return

        file_path = args.strip()
        full_path = os.path.join(self.state.project_path, file_path)

        if not os.path.exists(full_path):
            self.error(f"File not found: {file_path}")
            return

        # 获取编辑器
        editor = os.environ.get("EDITOR", "vim")

        self.info(f"edit.open  {file_path}")
        self.msg(f"            editor  {editor}")
        self.msg("")

        try:
            # 打开编辑器
            import subprocess
            result = subprocess.run([editor, full_path])

            if result.returncode == 0:
                self.success(f"Edited {file_path}")

                # 验证 YAML 文件
                if file_path.endswith('.yaml'):
                    self.msg(f"{Style.DIM}Validating {file_path}...{Style.RESET}")
                    if self.validate_yaml_file(file_path, full_path):
                        self.msg(f"{Style.GREEN}✓{Style.RESET} Schema validation passed")
                        self.msg("")
                    else:
                        self.msg(f"{Style.YELLOW}⚠{Style.RESET} Please fix the errors above")
                        self.msg("")

                # 如果是 agent.yaml，重新加载配置
                if file_path == "agent.yaml":
                    self.msg(f"{Style.DIM}Reloading agent configuration...{Style.RESET}")
                    self.msg("")
            else:
                self.error(f"Editor exited with code {result.returncode}")
        except Exception as e:
            self.error(f"Failed to open editor: {e}")

    def cmd_skill(self, args: str):
        """Skill 管理"""
        if not self.state.current_project:
            self.error("No project open")
            return

        parts = args.split(maxsplit=1)
        if not parts:
            self.error("Usage: /skill <new|list|edit|validate|import|remove> [name]")
            return

        subcmd = parts[0]
        name = parts[1] if len(parts) > 1 else ""

        if subcmd == "new":
            self._create_skill(name)
        elif subcmd == "list":
            self._list_skills()
        elif subcmd == "edit":
            if not name:
                self.error("Usage: /skill edit <name>")
                return
            self.cmd_edit(f"skills/{name}.yaml")
        elif subcmd == "validate":
            self._validate_skill(name)
        elif subcmd == "import":
            self._import_skill(name)
        elif subcmd == "remove":
            self._remove_skill(name)
        else:
            self.error(f"Unknown subcommand: {subcmd}", "", [
                ("/skill new <name>", "创建新 Skill"),
                ("/skill list", "列出所有 Skill"),
                ("/skill edit <name>", "编辑 Skill"),
                ("/skill validate <name>", "校验 Skill"),
                ("/skill import <name>", "导入 Skill"),
                ("/skill remove <name>", "删除 Skill"),
            ])

    def _validate_skill(self, name: str):
        """校验 Skill"""
        if not name:
            self.error("Usage: /skill validate <name>")
            return

        skill_file = os.path.join(self.state.project_path, "skills", f"{name}.yaml")
        if not os.path.exists(skill_file):
            self.error(f"Skill not found: {name}")
            return

        self.info(f"skill.validate  {name}")
        self.msg("")

        # 读取并校验
        try:
            with open(skill_file, 'r') as f:
                data = yaml.safe_load(f)

            config = SkillConfig(**data)

            self.msg(f"  {Style.GREEN}✓{Style.RESET} YAML syntax ok")
            self.msg(f"  {Style.GREEN}✓{Style.RESET} Schema valid")
            self.msg(f"  {Style.GREEN}✓{Style.RESET} Name: {config.name}")
            self.msg(f"  {Style.GREEN}✓{Style.RESET} Version: {config.version}")
            self.msg("")
            self.success(f"Skill '{name}' is valid")
        except Exception as e:
            self.error(f"Validation failed: {e}")

    def _import_skill(self, name: str):
        """导入 Skill"""
        if not name:
            self.error("Usage: /skill import <name>")
            return

        self.info(f"skill.import  {name}")
        self.msg(f"            searching registry...")
        self.msg("")

        # Mock import
        self.msg(f"  {Style.GREEN}✓{Style.RESET} Found {name} in registry")
        self.msg(f"    version: 1.0.0")
        self.msg(f"    author: community")
        self.msg("")
        self.msg(f"  {Style.DIM}(Mock: import not fully implemented){Style.RESET}")
        self.msg("")

    def _remove_skill(self, name: str):
        """删除 Skill"""
        if not name:
            self.error("Usage: /skill remove <name>")
            return

        skill_file = os.path.join(self.state.project_path, "skills", f"{name}.yaml")
        if not os.path.exists(skill_file):
            self.error(f"Skill not found: {name}")
            return

        # 确认删除
        print(f"{Style.YELLOW}Delete skill '{name}'? (y/n):{Style.RESET} ", end='')
        confirm = input().strip().lower()

        if confirm != 'y':
            self.msg(f"{Style.DIM}Cancelled{Style.RESET}")
            self.msg("")
            return

        try:
            os.remove(skill_file)
            if name in self.state.skills:
                self.state.skills.remove(name)
            self.state.save()
            self.success(f"Removed skill: {name}")
        except Exception as e:
            self.error(f"Failed to remove: {e}")
            self.error("Usage: /skill <new|list|edit> [name]")
            return

        subcmd = parts[0]
        name = parts[1] if len(parts) > 1 else ""

        if subcmd == "new":
            self._create_skill(name)
        elif subcmd == "list":
            self._list_skills()
        elif subcmd == "edit":
            if not name:
                self.error("Usage: /skill edit <name>")
                return
            self.cmd_edit(f"skills/{name}.yaml")
        else:
            self.error(f"Unknown subcommand: {subcmd}", "", [
                ("/skill new <name>", "创建新 Skill"),
                ("/skill list", "列出所有 Skill"),
                ("/skill edit <name>", "编辑 Skill"),
            ])

    def _create_skill(self, name: str):
        """创建新 Skill"""
        if not name:
            # 交互式向导
            wizard = Wizard("Create New Skill")
            wizard.add_step("name", "Skill name (e.g., web_search):", "input")
            wizard.add_step("description", "Description:", "input")
            wizard.add_step("type", "Skill type:", "select",
                          options=[
                              ("function", "function", "Python function"),
                              ("prompt", "prompt", "Prompt template"),
                              ("composite", "composite", "Composite skill"),
                          ])

            result = wizard.run()
            if not result:
                self.msg(f"{Style.DIM}Cancelled{Style.RESET}\n")
                return

            name = result["name"]
            description = result["description"]
            skill_type = result["type"]
        else:
            description = "A new skill"
            skill_type = "function"

        skills_dir = os.path.join(self.state.project_path, "skills")
        skill_file = os.path.join(skills_dir, f"{name}.yaml")

        if os.path.exists(skill_file):
            self.error(f"Skill already exists: {name}")
            return

        # 生成 Skill 模板
        skill_content = f"""name: {name}
description: {description}
type: {skill_type}

# Parameters
parameters:
  - name: input
    type: string
    description: Input parameter
    required: true

# Implementation
implementation:
  # For function type: Python code
  # For prompt type: Prompt template
  # For composite type: Sub-skills to call
  code: |
    def execute(input: str) -> str:
        # TODO: Implement skill logic
        return f"Processed: {{input}}"

# Examples
examples:
  - input: "test"
    output: "Processed: test"
"""

        os.makedirs(skills_dir, exist_ok=True)
        with open(skill_file, "w") as f:
            f.write(skill_content)

        self.state.skills.append(name)
        self.state.save()

        self.success(f"Created skill: {name}", [
            f"skills/{name}.yaml",
            "",
            "Next steps:",
            f"  /edit skills/{name}.yaml  - Edit implementation",
            f"  /test skill {name}        - Test the skill",
        ])

    def _list_skills(self):
        """列出所有 Skills"""
        skills_dir = os.path.join(self.state.project_path, "skills")

        if not os.path.exists(skills_dir):
            self.msg(f"{Style.DIM}No skills found{Style.RESET}")
            self.msg("")
            return

        skills = [f[:-5] for f in os.listdir(skills_dir) if f.endswith(".yaml")]

        if not skills:
            self.msg(f"{Style.DIM}No skills found{Style.RESET}")
            self.msg("")
            return

        self.msg(f"{Style.CYAN}{Style.BOLD}Skills{Style.RESET}")
        self.msg("")

        for skill in sorted(skills):
            self.msg(f"  {Style.GREEN}•{Style.RESET} {skill}")

        self.msg("")

    def cmd_tool(self, args: str):
        """Tool 管理"""
        if not self.state.current_project:
            self.error("No project open")
            return

        parts = args.split(maxsplit=1)
        if not parts:
            self.error("Usage: /tool <new|list|edit|validate|remove> [name]")
            return

        subcmd = parts[0]
        name = parts[1] if len(parts) > 1 else ""

        if subcmd == "new":
            self._create_tool(name)
        elif subcmd == "list":
            self._list_tools()
        elif subcmd == "edit":
            if not name:
                self.error("Usage: /tool edit <name>")
                return
            self.cmd_edit(f"tools/{name}.yaml")
        elif subcmd == "validate":
            self._validate_tool(name)
        elif subcmd == "remove":
            self._remove_tool(name)
        else:
            self.error(f"Unknown subcommand: {subcmd}", "", [
                ("/tool new <name>", "创建新 Tool"),
                ("/tool list", "列出所有 Tool"),
                ("/tool validate <name>", "校验 Tool"),
                ("/tool remove <name>", "删除 Tool"),
            ])

    def _validate_tool(self, name: str):
        """校验 Tool"""
        if not name:
            self.error("Usage: /tool validate <name>")
            return

        tool_file = os.path.join(self.state.project_path, "tools", f"{name}.yaml")
        if not os.path.exists(tool_file):
            self.error(f"Tool not found: {name}")
            return

        self.info(f"tool.validate  {name}")
        self.msg("")

        try:
            with open(tool_file, 'r') as f:
                data = yaml.safe_load(f)
            config = ToolConfig(**data)
            self.msg(f"  {Style.GREEN}✓{Style.RESET} Schema valid")
            self.msg("")
            self.success(f"Tool '{name}' is valid")
        except Exception as e:
            self.error(f"Validation failed: {e}")

    def _remove_tool(self, name: str):
        """删除 Tool"""
        if not name:
            self.error("Usage: /tool remove <name>")
            return

        tool_file = os.path.join(self.state.project_path, "tools", f"{name}.yaml")
        if not os.path.exists(tool_file):
            self.error(f"Tool not found: {name}")
            return

        print(f"{Style.YELLOW}Delete tool '{name}'? (y/n):{Style.RESET} ", end='')
        confirm = input().strip().lower()

        if confirm != 'y':
            self.msg(f"{Style.DIM}Cancelled{Style.RESET}\n")
            return

        try:
            os.remove(tool_file)
            self.success(f"Removed tool: {name}")
        except Exception as e:
            self.error(f"Failed to remove: {e}")

    def _create_tool(self, name: str):
        """创建新 Tool"""
        if not name:
            # 交互式向导
            wizard = Wizard("Create New Tool")
            wizard.add_step("name", "Tool name (e.g., calculator):", "input")
            wizard.add_step("description", "Description:", "input")
            wizard.add_step("type", "Tool type:", "select",
                          options=[
                              ("api", "api", "REST API call"),
                              ("cli", "cli", "Command-line tool"),
                              ("python", "python", "Python function"),
                          ])

            result = wizard.run()
            if not result:
                self.msg(f"{Style.DIM}Cancelled{Style.RESET}\n")
                return

            name = result["name"]
            description = result["description"]
            tool_type = result["type"]
        else:
            description = "A new tool"
            tool_type = "python"

        tools_dir = os.path.join(self.state.project_path, "tools")
        tool_file = os.path.join(tools_dir, f"{name}.yaml")

        if os.path.exists(tool_file):
            self.error(f"Tool already exists: {name}")
            return

        # 生成 Tool 模板
        tool_content = f"""name: {name}
description: {description}
type: {tool_type}

# Input schema
input_schema:
  type: object
  properties:
    input:
      type: string
      description: Input parameter
  required:
    - input

# Implementation
implementation:
  # For api type: endpoint, method, headers
  # For cli type: command template
  # For python type: Python code
  code: |
    def execute(input: str) -> dict:
        # TODO: Implement tool logic
        return {{"result": f"Processed: {{input}}"}}

# Examples
examples:
  - input:
      input: "test"
    output:
      result: "Processed: test"
"""

        os.makedirs(tools_dir, exist_ok=True)
        with open(tool_file, "w") as f:
            f.write(tool_content)

        self.state.tools.append(name)
        self.state.save()

        self.success(f"Created tool: {name}", [
            f"tools/{name}.yaml",
            "",
            "Next steps:",
            f"  /edit tools/{name}.yaml  - Edit implementation",
            f"  /test tool {name}        - Test the tool",
        ])

    def _list_tools(self):
        """列出所有 Tools"""
        tools_dir = os.path.join(self.state.project_path, "tools")

        if not os.path.exists(tools_dir):
            self.msg(f"{Style.DIM}No tools found{Style.RESET}")
            self.msg("")
            return

        tools = [f[:-5] for f in os.listdir(tools_dir) if f.endswith(".yaml")]

        if not tools:
            self.msg(f"{Style.DIM}No tools found{Style.RESET}")
            self.msg("")
            return

        self.msg(f"{Style.CYAN}{Style.BOLD}Tools{Style.RESET}")
        self.msg("")

        for tool in sorted(tools):
            self.msg(f"  {Style.GREEN}•{Style.RESET} {tool}")

        self.msg("")

    def cmd_prompt(self, args: str):
        """Prompt 管理"""
        if not self.state.current_project:
            self.error("No project open")
            return

        parts = args.split(maxsplit=1)
        if not parts:
            self.error("Usage: /prompt <new|list|edit|validate> [name]")
            return

        subcmd = parts[0]
        name = parts[1] if len(parts) > 1 else ""

        if subcmd == "new":
            self._create_prompt(name)
        elif subcmd == "list":
            self._list_prompts()
        elif subcmd == "edit":
            if not name:
                self.error("Usage: /prompt edit <name>")
                return
            self.cmd_edit(f"prompts/{name}.yaml")
        elif subcmd == "validate":
            self._validate_prompt(name)
        else:
            self.error(f"Unknown subcommand: {subcmd}", "", [
                ("/prompt new <name>", "创建新 Prompt"),
                ("/prompt list", "列出所有 Prompt"),
                ("/prompt validate <name>", "校验 Prompt"),
            ])

    def _validate_prompt(self, name: str):
        """校验 Prompt"""
        if not name:
            self.error("Usage: /prompt validate <name>")
            return

        prompt_file = os.path.join(self.state.project_path, "prompts", f"{name}.yaml")
        if not os.path.exists(prompt_file):
            self.error(f"Prompt not found: {name}")
            return

        self.info(f"prompt.validate  {name}")
        self.msg("")

        try:
            with open(prompt_file, 'r') as f:
                data = yaml.safe_load(f)
            config = PromptConfig(**data)
            self.msg(f"  {Style.GREEN}✓{Style.RESET} Schema valid")
            self.msg("")
            self.success(f"Prompt '{name}' is valid")
        except Exception as e:
            self.error(f"Validation failed: {e}")

    def _create_prompt(self, name: str):
        """创建新 Prompt"""
        if not name:
            # 交互式向导
            wizard = Wizard("Create New Prompt")
            wizard.add_step("name", "Prompt name (e.g., summarize):", "input")
            wizard.add_step("description", "Description:", "input")

            result = wizard.run()
            if not result:
                self.msg(f"{Style.DIM}Cancelled{Style.RESET}\n")
                return

            name = result["name"]
            description = result["description"]
        else:
            description = "A new prompt"

        prompts_dir = os.path.join(self.state.project_path, "prompts")
        prompt_file = os.path.join(prompts_dir, f"{name}.yaml")

        if os.path.exists(prompt_file):
            self.error(f"Prompt already exists: {name}")
            return

        # 生成 Prompt 模板
        prompt_content = f"""name: {name}
description: {description}

# Variables
variables:
  - name: input
    type: string
    description: Input text
    required: true

# Template
template: |
  You are a helpful assistant.

  Task: {description}

  Input: {{{{input}}}}

  Please provide a clear and concise response.

# Examples
examples:
  - variables:
      input: "Hello world"
    expected_output: "A response to 'Hello world'"
"""

        os.makedirs(prompts_dir, exist_ok=True)
        with open(prompt_file, "w") as f:
            f.write(prompt_content)

        self.state.prompts.append(name)
        self.state.save()

        self.success(f"Created prompt: {name}", [
            f"prompts/{name}.yaml",
            "",
            "Next steps:",
            f"  /edit prompts/{name}.yaml  - Edit template",
            f"  /test prompt {name}        - Test the prompt",
        ])

    def _list_prompts(self):
        """列出所有 Prompts"""
        prompts_dir = os.path.join(self.state.project_path, "prompts")

        if not os.path.exists(prompts_dir):
            self.msg(f"{Style.DIM}No prompts found{Style.RESET}")
            self.msg("")
            return

        prompts = [f[:-5] for f in os.listdir(prompts_dir) if f.endswith(".yaml")]

        if not prompts:
            self.msg(f"{Style.DIM}No prompts found{Style.RESET}")
            self.msg("")
            return

        self.msg(f"{Style.CYAN}{Style.BOLD}Prompts{Style.RESET}")
        self.msg("")

        for prompt in sorted(prompts):
            self.msg(f"  {Style.GREEN}•{Style.RESET} {prompt}")

        self.msg("")

    def cmd_test(self, args: str):
        """运行测试"""
        if not self.state.current_project:
            self.error("No project open")
            return

        self.info("test.run")
        self.msg("")

        # 模拟测试运行
        tests = [
            ("✓", Style.GREEN, "test_skill_web_search", "0.12s"),
            ("✓", Style.GREEN, "test_tool_calculator", "0.08s"),
            ("✓", Style.GREEN, "test_prompt_summarize", "0.15s"),
            ("✓", Style.GREEN, "test_agent_basic", "1.23s"),
        ]

        for sym, color, name, duration in tests:
            self.msg(f"  {color}{sym}{Style.RESET} {name:<30} {Style.DIM}{duration}{Style.RESET}")

        self.msg("")
        self.success("All tests passed", ["4 passed in 1.58s"])

    def cmd_build(self, args: str):
        """构建项目"""
        if not self.state.current_project:
            self.error("No project open")
            return

        self.info("build.start")
        self.msg("")

        # 模拟构建过程
        steps = [
            ("✓", Style.GREEN, "validate_schema", "agent.yaml ok"),
            ("✓", Style.GREEN, "check_dependencies", "all satisfied"),
            ("✓", Style.GREEN, "compile_skills", "3 skills compiled"),
            ("✓", Style.GREEN, "compile_tools", "2 tools compiled"),
            ("✓", Style.GREEN, "package", "agent.zip created (2.4 MB)"),
        ]

        for sym, color, step, detail in steps:
            self.msg(f"  {color}{sym}{Style.RESET} {step:<22} {Style.DIM}{detail}{Style.RESET}")

        self.msg("")
        self.success("Build completed", [
            "Output: dist/agent.zip (2.4 MB)",
            "",
            "Next steps:",
            "  /test           - Run tests",
            "  /submit         - Submit for review",
        ])

    def cmd_mcp(self, args: str):
        """MCP 管理"""
        if not self.state.current_project:
            self.error("No project open")
            return

        parts = args.split(maxsplit=1)
        if not parts:
            self.error("Usage: /mcp <add|auth|list|status> [name]", "", [
                ("/mcp add <name>", "添加 MCP 服务"),
                ("/mcp auth <name>", "鉴权 MCP 服务"),
                ("/mcp list", "列出已安装 MCP"),
                ("/mcp status <name>", "查看 MCP 状态"),
            ])
            return

        subcmd = parts[0]
        name = parts[1] if len(parts) > 1 else ""

        if subcmd == "add":
            self._mcp_add(name)
        elif subcmd == "auth":
            self._mcp_auth(name)
        elif subcmd == "list":
            self._mcp_list()
        elif subcmd == "status":
            self._mcp_status(name)
        elif subcmd == "enable":
            self._mcp_enable(name)
        elif subcmd == "disable":
            self._mcp_disable(name)
        elif subcmd == "test":
            self._mcp_test(name)
        elif subcmd == "remove":
            self._mcp_remove(name)
        elif subcmd == "tools":
            self._mcp_tools(name)
        elif subcmd == "schema":
            self._mcp_schema(name)
        elif subcmd == "logs":
            self._mcp_logs(name)
        else:
            self.error(f"Unknown subcommand: {subcmd}")

    def _mcp_enable(self, name: str):
        """启用 MCP"""
        if not name:
            self.error("Usage: /mcp enable <name>")
            return

        mcp = next((m for m in self.state.mcps if m["name"] == name), None)
        if not mcp:
            self.error(f"MCP '{name}' not installed")
            return

        mcp["status"] = "enabled"
        self.state.save()
        self.success(f"Enabled MCP: {name}")

    def _mcp_disable(self, name: str):
        """禁用 MCP"""
        if not name:
            self.error("Usage: /mcp disable <name>")
            return

        mcp = next((m for m in self.state.mcps if m["name"] == name), None)
        if not mcp:
            self.error(f"MCP '{name}' not installed")
            return

        mcp["status"] = "disabled"
        self.state.save()
        self.success(f"Disabled MCP: {name}")

    def _mcp_test(self, name: str):
        """测试 MCP 连接"""
        if not name:
            self.error("Usage: /mcp test <name>")
            return

        mcp = next((m for m in self.state.mcps if m["name"] == name), None)
        if not mcp:
            self.error(f"MCP '{name}' not installed")
            return

        self.info(f"mcp.test  {name}")
        self.msg("")
        self.msg(f"  {Style.GREEN}✓{Style.RESET} Connection OK")
        self.msg(f"  {Style.GREEN}✓{Style.RESET} Authentication valid")
        self.msg(f"  {Style.GREEN}✓{Style.RESET} API responding")
        self.msg("")
        self.success("Test passed")

    def _mcp_remove(self, name: str):
        """删除 MCP"""
        if not name:
            self.error("Usage: /mcp remove <name>")
            return

        mcp = next((m for m in self.state.mcps if m["name"] == name), None)
        if not mcp:
            self.error(f"MCP '{name}' not installed")
            return

        self.state.mcps = [m for m in self.state.mcps if m["name"] != name]
        self.state.save()
        self.success(f"Removed MCP: {name}")

    def _mcp_tools(self, name: str):
        """列出 MCP 提供的工具"""
        if not name:
            self.error("Usage: /mcp tools <name>")
            return

        self.msg(f"{Style.CYAN}{Style.BOLD}MCP Tools: {name}{Style.RESET}")
        self.msg("")
        self.msg(f"  • create_issue")
        self.msg(f"  • create_pr")
        self.msg(f"  • search_repos")
        self.msg("")

    def _mcp_schema(self, name: str):
        """查看 MCP Schema"""
        if not name:
            self.error("Usage: /mcp schema <name>")
            return

        self.msg(f"{Style.CYAN}{Style.BOLD}MCP Schema: {name}{Style.RESET}")
        self.msg("")
        self.msg(f"  {Style.DIM}(Schema output would be displayed here){Style.RESET}")
        self.msg("")

    def _mcp_logs(self, name: str):
        """查看 MCP 日志"""
        if not name:
            self.error("Usage: /mcp logs <name>")
            return

        self.msg(f"{Style.CYAN}{Style.BOLD}MCP Logs: {name}{Style.RESET}")
        self.msg("")
        self.msg(f"  [10:30:15] Connected")
        self.msg(f"  [10:30:16] Authenticated")
        self.msg(f"  [10:31:20] Tool called: create_issue")
        self.msg("")

    def _mcp_add(self, name: str):
        """添加 MCP 服务"""
        if not name:
            self.error("Usage: /mcp add <name>")
            return

        self.info(f"mcp.add  {name}")
        self.msg(f"            searching registry...")
        self.msg("")

        # Mock: 模拟查找 MCP
        if name not in ["github", "slack", "notion", "jira"]:
            self.error(f"MCP '{name}' not found in registry", "", [
                ("/mcp add github", "GitHub MCP"),
                ("/mcp add slack", "Slack MCP"),
            ])
            return

        self.msg(f"  {Style.GREEN}✓{Style.RESET} Found {name} MCP")
        self.msg(f"    {Style.DIM}version: 1.2.0{Style.RESET}")
        self.msg(f"    {Style.DIM}author: TrisMind Official{Style.RESET}")
        self.msg("")

        self.info("mcp.install")
        self.msg(f"            downloading...")
        self.msg(f"            installing...")
        self.msg("")

        # 添加到 state.mcps (全局 MCP 列表)
        existing = next((m for m in self.state.mcps if m["name"] == name), None)

        if existing:
            existing["version"] = "1.2.0"
            existing["status"] = "installed"
        else:
            self.state.mcps.append({
                "name": name,
                "version": "1.2.0",
                "authenticated": False,
                "status": "installed",
                "project": self.state.current_project
            })

        self.state.save()

        self.success(f"MCP '{name}' installed", [
            "Next step: authenticate with /mcp auth " + name
        ])

    def _mcp_auth(self, name: str):
        """鉴权 MCP 服务"""
        if not name:
            self.error("Usage: /mcp auth <name>")
            return

        # 检查是否已安装
        mcp = next((m for m in self.state.mcps if m["name"] == name and m["project"] == self.state.current_project), None)

        if not mcp:
            self.error(f"MCP '{name}' not installed", "", [
                (f"/mcp add {name}", "先安装 MCP")
            ])
            return

        self.info(f"mcp.auth  {name}")
        self.msg(f"            method  OAuth 2.0")
        self.msg("")

        # Mock OAuth 流程
        self.msg(f"  {Style.CYAN}▸{Style.RESET} Opening browser...")
        self.msg(f"    {Style.DIM}http://localhost:53127/oauth/{name}?state=abc123{Style.RESET}")
        self.msg("")
        self.msg(f"  {Style.DIM}Waiting for authorization...{Style.RESET}")
        self.msg("")

        # 模拟成功
        mcp["authenticated"] = True
        mcp["status"] = "ready"
        self.state.save()

        self.success(f"MCP '{name}' authenticated", [
            f"account: user@example.com",
            "scope: read, write",
            "expires: 2026-07-02",
        ])

    def _mcp_list(self):
        """列出已安装 MCP"""
        project_mcps = [m for m in self.state.mcps if m.get("project") == self.state.current_project]

        if not project_mcps:
            self.msg(f"{Style.DIM}No MCP services installed.{Style.RESET}")
            self.msg("")
            self.msg(f"{Style.DIM}Suggested:{Style.RESET}")
            self.msg(f"  {Style.GREEN}/mcp add github{Style.RESET}  {Style.DIM}GitHub integration{Style.RESET}")
            self.msg(f"  {Style.GREEN}/mcp add slack{Style.RESET}   {Style.DIM}Slack integration{Style.RESET}")
            self.msg("")
            return

        self.msg(f"{Style.CYAN}{Style.BOLD}Installed MCPs{Style.RESET}")
        self.msg("")

        for mcp in project_mcps:
            name = mcp.get("name", "unknown")
            status_color = Style.GREEN if mcp.get("authenticated") else Style.YELLOW
            status_text = "✓ ready" if mcp.get("authenticated") else "⚠ auth required"

            self.msg(f"  {status_color}{status_text}{Style.RESET}  {Style.BOLD}{name}{Style.RESET}")
            self.msg(f"          {Style.DIM}version: {mcp.get('version', 'unknown')}{Style.RESET}")

        self.msg("")

    def _mcp_status(self, name: str):
        """查看 MCP 状态"""
        if not name:
            self.error("Usage: /mcp status <name>")
            return

        mcp = next((m for m in self.state.mcps if m["name"] == name and m["project"] == self.state.current_project), None)

        if not mcp:
            self.error(f"MCP '{name}' not installed")
            return

        self.msg(f"{Style.CYAN}{Style.BOLD}MCP: {name}{Style.RESET}")
        self.msg("")

        rows = [
            ("version", mcp.get("version", "unknown")),
            ("status", mcp.get("status", "unknown")),
            ("authenticated", "yes" if mcp.get("authenticated") else "no"),
        ]

        for k, v in rows:
            self.msg(f"  {Style.DIM}{k:<20}{Style.RESET} {v}")

        self.msg("")

    def cmd_diff(self, args: str):
        """查看变更"""
        if not self.state.current_project:
            self.error("No project open")
            return

        self.info("diff.scan")
        self.msg(f"            comparing with last submission...")
        self.msg("")

        # Mock: 模拟文件变更
        changes = [
            ("M", "agent.yaml", "+12 -3"),
            ("M", "skills/web_search.yaml", "+45 -12"),
            ("A", "tools/github_create_issue.yaml", "+68"),
            ("D", "prompts/old_template.md", "-24"),
        ]

        self.msg(f"{Style.CYAN}{Style.BOLD}Changes since last submit{Style.RESET}")
        self.msg("")

        for status, file, delta in changes:
            if status == "M":
                color = Style.YELLOW
                symbol = "M"
            elif status == "A":
                color = Style.GREEN
                symbol = "A"
            elif status == "D":
                color = Style.RED
                symbol = "D"
            else:
                color = Style.DIM
                symbol = status

            self.msg(f"  {color}{symbol}{Style.RESET}  {file:<40} {Style.DIM}{delta}{Style.RESET}")

        self.msg("")
        self.msg(f"{Style.DIM}Summary: 2 modified, 1 added, 1 deleted{Style.RESET}")
        self.msg("")
        self.msg(f"{Style.DIM}Tip: Use /submit to submit these changes for review{Style.RESET}")
        self.msg("")

    def cmd_review(self, args: str):
        """查看审核状态"""
        if not self.state.current_project:
            self.error("No project open")
            return

        # Mock: 模拟审核状态
        if not self.state.submissions:
            self.msg(f"{Style.DIM}No submissions yet.{Style.RESET}")
            self.msg("")
            self.msg(f"{Style.DIM}Use /submit to submit your agent for review.{Style.RESET}")
            self.msg("")
            return

        self.info("review.fetch")
        self.msg(f"            fetching latest status...")
        self.msg("")

        # Mock 审核数据
        submission = {
            "id": "sub_abc123",
            "status": "approved",
            "submitted_at": "2026-06-01 10:30:00",
            "reviewed_at": "2026-06-02 14:15:00",
            "reviewer": "TrisMind Review Team",
            "version": "1.0.0",
            "feedback": [
                {"type": "passed", "category": "security", "message": "No security issues found"},
                {"type": "passed", "category": "performance", "message": "Performance benchmarks passed"},
                {"type": "passed", "category": "documentation", "message": "Documentation is complete"},
                {"type": "minor", "category": "style", "message": "Consider adding more examples in README"},
            ]
        }

        status_color = {
            "pending_review": Style.YELLOW,
            "reviewing": Style.CYAN,
            "approved": Style.GREEN,
            "changes_requested": Style.RED,
        }.get(submission["status"], Style.DIM)

        self.msg(f"{Style.CYAN}{Style.BOLD}Review Status{Style.RESET}")
        self.msg("")

        rows = [
            ("Submission ID", submission["id"]),
            ("Status", f"{status_color}{submission['status']}{Style.RESET}"),
            ("Version", submission["version"]),
            ("Submitted", submission["submitted_at"]),
            ("Reviewed", submission["reviewed_at"]),
            ("Reviewer", submission["reviewer"]),
        ]

        for k, v in rows:
            self.msg(f"  {Style.DIM}{k:<18}{Style.RESET} {v}")

        self.msg("")
        self.msg(f"{Style.CYAN}{Style.BOLD}Feedback{Style.RESET}")
        self.msg("")

        for item in submission["feedback"]:
            if item["type"] == "passed":
                symbol = f"{Style.GREEN}✓{Style.RESET}"
            elif item["type"] == "minor":
                symbol = f"{Style.YELLOW}⚠{Style.RESET}"
            elif item["type"] == "blocker":
                symbol = f"{Style.RED}✗{Style.RESET}"
            else:
                symbol = f"{Style.DIM}▸{Style.RESET}"

            self.msg(f"  {symbol}  {Style.BOLD}{item['category']}{Style.RESET}")
            self.msg(f"      {Style.DIM}{item['message']}{Style.RESET}")

        self.msg("")

        if submission["status"] == "approved":
            self.success("Your agent has been approved! 🎉", [
                "It will be published to the Agent Store within 24 hours.",
                "You will receive an email notification when it's live.",
            ])
        elif submission["status"] == "changes_requested":
            self.msg(f"{Style.YELLOW}Changes requested. Please address the feedback and resubmit.{Style.RESET}")
            self.msg("")

    def cmd_resume(self, args: str):
        """恢复中断的 session"""
        parts = args.split()

        if args == "--list" or not args:
            # 列出可恢复的 sessions
            self.info("resume.list")
            self.msg("")

            if not self.state.sessions:
                self.msg(f"{Style.DIM}No sessions to resume.{Style.RESET}")
                self.msg("")
                return

            self.msg(f"{Style.CYAN}{Style.BOLD}Available Sessions{Style.RESET}")
            self.msg("")

            for sess_id, sess_info in self.state.sessions.items():
                project = sess_info.get("project", "unknown")
                workspace = sess_info.get("workspace", "unknown")
                ctx_pct = sess_info.get("context_pct", 0)
                cost = sess_info.get("cost", 0.0)

                self.msg(f"  {Style.BOLD}{sess_id}{Style.RESET}")
                self.msg(f"    project: {project}")
                self.msg(f"    workspace: {workspace}")
                self.msg(f"    ctx: {ctx_pct}%  cost: ${cost}")
                self.msg("")

            self.msg(f"{Style.DIM}Use /resume <id> to resume a session{Style.RESET}")
            self.msg("")
            return

        # 恢复指定 session
        session_id = parts[0]

        if session_id not in self.state.sessions:
            self.error(f"Session '{session_id}' not found", "", [
                ("/resume --list", "list available sessions")
            ])
            return

        self.info(f"resume.from_session  {session_id}")
        self.msg("")

        # 恢复 session
        sess_info = self.state.sessions[session_id]
        self.state.current_session = session_id
        self.state.current_workspace = sess_info.get("workspace")
        self.state.current_project = sess_info.get("project")

        # 查找项目路径
        project = self.state.get_project(self.state.current_project)
        if project:
            self.state.project_path = project["path"]

        self.state.save()

        self.success(f"Resumed session {session_id}", [
            f"project: {self.state.current_project}",
            f"workspace: {self.state.current_workspace}",
            f"ctx: {sess_info.get('context_pct', 0)}%",
        ])

    def cmd_register(self, args: str):
        """注册账号"""
        if self.state.logged_in:
            self.error("Already logged in", f"account={self.state.account}", [
                ("/logout", "sign out first")
            ])
            return

        self.info("register.start")
        self.msg(f"            Opening browser: http://localhost:53127/register")
        self.msg(f"            {Style.DIM}Waiting for registration...{Style.RESET}")
        self.msg("")

        # Mock 注册
        email = args.strip() or "newuser@example.com"

        self.success("register.success", [
            f"account   {email}",
            "tier      developer (free)",
            "Please check your email to verify your account.",
        ])

        self.msg("")
        self.msg(f"{Style.DIM}Suggested:{Style.RESET}")
        self.msg(f"  {Style.GREEN}/login{Style.RESET}  {Style.DIM}sign in with your new account{Style.RESET}")
        self.msg("")

    def cmd_ide(self, args: str):
        """IDE 连接"""
        parts = args.split()

        if not args or args == "status":
            # 显示 IDE 状态
            self.msg(f"{Style.CYAN}{Style.BOLD}IDE Connection Status{Style.RESET}")
            self.msg("")

            ide_connected = hasattr(self.state, 'ide_name') and self.state.ide_name

            if ide_connected:
                self.msg(f"  Status:  {Style.GREEN}Connected{Style.RESET}")
                self.msg(f"  IDE:     {self.state.ide_name}")
                self.msg(f"  Port:    {getattr(self.state, 'ide_port', 'unknown')}")
            else:
                self.msg(f"  Status:  {Style.DIM}Not connected{Style.RESET}")

            self.msg("")

            if not ide_connected:
                self.msg(f"{Style.DIM}Suggested:{Style.RESET}")
                self.msg(f"  {Style.GREEN}/ide vscode{Style.RESET}   {Style.DIM}connect to VS Code{Style.RESET}")
                self.msg(f"  {Style.GREEN}/ide cursor{Style.RESET}   {Style.DIM}connect to Cursor{Style.RESET}")
                self.msg("")

            return

        # 连接到指定 IDE
        ide_name = parts[0].lower()

        if ide_name not in ["vscode", "cursor", "idea", "pycharm"]:
            self.error(f"Unknown IDE: {ide_name}", "", [
                ("/ide vscode", "connect to VS Code"),
                ("/ide cursor", "connect to Cursor"),
            ])
            return

        self.info(f"ide.connect  {ide_name}")
        self.msg(f"            detecting {ide_name}...")
        self.msg("")

        # Mock IDE 连接
        self.state.ide_name = ide_name
        self.state.ide_port = 53128
        self.state.save()

        self.success(f"Connected to {ide_name}", [
            f"port: 53128",
            "You can now use /edit to open files in the IDE.",
        ])

    def cmd_build(self, args: str):
        """构建项目"""
        if not self.state.current_project:
            self.error("No project open")
            return

        self.info("build.start")
        self.msg(f"            project: {self.state.current_project}")
        self.msg("")

        # Mock 构建过程
        steps = [
            ("validate", "agent.yaml", "✓"),
            ("validate", "skills/", "✓"),
            ("validate", "tools/", "✓"),
            ("validate", "prompts/", "✓"),
            ("package", "agent.zip", "✓"),
        ]

        for step_type, target, status in steps:
            color = Style.GREEN if status == "✓" else Style.RED
            self.msg(f"  {color}{status}{Style.RESET} {step_type:<12} {target}")

        self.msg("")

        self.success("Build complete", [
            "output: agent.zip (2.4 MB)",
            "All validations passed.",
        ])

    def cmd_artifacts(self, args: str):
        """列出当前 workspace 产物"""
        if not self.state.current_workspace:
            self.error("No active workspace")
            return

        self.msg(f"{Style.CYAN}{Style.BOLD}Workspace Artifacts{Style.RESET}")
        self.msg("")
        self.msg(f"  Workspace: {self.state.current_workspace}")
        self.msg(f"  Mode: {self.state.workspace_mode}")
        self.msg("")

        # Mock artifacts
        artifacts = [
            ("comparison-table.md", "2.1 KB", "2024-06-02 10:30"),
            ("metadata.json", "0.4 KB", "2024-06-02 10:30"),
            ("summary.txt", "0.8 KB", "2024-06-02 10:31"),
        ]

        if not artifacts:
            self.msg(f"  {Style.DIM}(no artifacts yet){Style.RESET}")
        else:
            for filename, size, timestamp in artifacts:
                self.msg(f"  {filename:<30} {size:>8}  {Style.DIM}{timestamp}{Style.RESET}")

        self.msg("")
        self.msg(f"{Style.DIM}Tip: Use /open <filename> to view an artifact{Style.RESET}")
        self.msg("")

    def cmd_context(self, args: str):
        """显示当前上下文占用"""
        if not self.state.current_session:
            self.error("No active session")
            return

        sess = self.state.sessions.get(self.state.current_session, {})
        ctx_pct = sess.get("context_pct", 0)

        self.msg(f"{Style.CYAN}{Style.BOLD}Context Usage{Style.RESET}")
        self.msg("")
        self.msg(f"  Session: {self.state.current_session}")
        self.msg(f"  Usage: {ctx_pct}%")
        self.msg("")

        # Mock context breakdown
        breakdown = [
            ("Agent config", 5),
            ("Skills", 15),
            ("Tools", 10),
            ("Prompts", 8),
            ("Conversation history", 62),
        ]

        self.msg(f"  {Style.BOLD}Breakdown:{Style.RESET}")
        for item, pct in breakdown:
            bar_len = int(pct / 2)
            bar = "█" * bar_len
            self.msg(f"    {item:<25} {bar} {pct}%")

        self.msg("")

    def cmd_error(self, args: str):
        """跳转到下一个错误"""
        # 查找所有错误消息
        error_msgs = [msg for msg in self.ui.messages if "✗" in msg.text]

        if not error_msgs:
            self.msg(f"{Style.DIM}No errors found.{Style.RESET}")
            self.msg("")
            return

        self.msg(f"{Style.CYAN}{Style.BOLD}Errors ({len(error_msgs)}){Style.RESET}")
        self.msg("")

        for i, msg in enumerate(error_msgs, 1):
            self.msg(f"  {i}. {msg.text[:80]}")

        self.msg("")
        self.msg(f"{Style.DIM}Use NORMAL mode + E to navigate errors{Style.RESET}")
        self.msg("")

    def cmd_rewind(self, args: str):
        """回滚操作"""
        if not self.state.current_session:
            self.error("No active session")
            return

        self.info("rewind.start")
        self.msg("")

        # Mock 回滚
        self.msg(f"  {Style.YELLOW}⚠{Style.RESET} This will revert recent changes")
        self.msg(f"    Session: {self.state.current_session}")
        self.msg(f"    Files: {args if args else 'all modified files'}")
        self.msg("")

        self.msg(f"  {Style.DIM}(Mock: rewind not fully implemented){Style.RESET}")
        self.msg("")

    def cmd_compact(self, args: str):
        """压缩当前 session 上下文"""
        if not self.state.current_session:
            self.error("No active session")
            return

        sess = self.state.sessions.get(self.state.current_session, {})
        old_ctx = sess.get("context_pct", 0)

        self.info("compact.start")
        self.msg(f"            compressing context...")
        self.msg("")

        # Mock 压缩
        new_ctx = max(10, old_ctx - 20)
        sess["context_pct"] = new_ctx
        self.state.save()

        self.success("Context compressed", [
            f"Before: {old_ctx}%",
            f"After: {new_ctx}%",
            f"Saved: {old_ctx - new_ctx}%",
        ])

    def cmd_copy(self, args: str):
        """复制最后一条助手消息"""
        # 查找最后一条成功消息
        for msg in reversed(self.ui.messages):
            if "✓" in msg.text or "artifact" in msg.text.lower():
                self.msg(f"{Style.GREEN}✓{Style.RESET} Copied to clipboard")
                self.msg(f"  {Style.DIM}{msg.text[:60]}...{Style.RESET}")
                self.msg("")
                return

        self.error("No message to copy")

    def cmd_export(self, args: str):
        """导出当前 session 为 markdown"""
        if not self.state.current_session:
            self.error("No active session")
            return

        filename = args.strip() or f"session_{self.state.current_session}.md"

        self.info(f"export.session  {filename}")
        self.msg("")

        # Mock 导出
        self.msg(f"  {Style.GREEN}✓{Style.RESET} Exported {len(self.ui.messages)} messages")
        self.msg(f"  {Style.GREEN}✓{Style.RESET} Saved to: {filename}")
        self.msg("")

    def cmd_fork(self, args: str):
        """从当前 session fork 一个新 session"""
        if not self.state.current_session:
            self.error("No active session")
            return

        # 创建新 session
        new_sess_id = f"sess_{len(self.state.sessions) + 1:03d}"
        new_ws_id = f"ws_{len(self.state.sessions) + 1:03d}"

        self.state.sessions[new_sess_id] = {
            "project": self.state.current_project,
            "workspace": new_ws_id,
            "context_pct": 0,
            "cost": 0.0,
            "forked_from": self.state.current_session
        }

        old_session = self.state.current_session
        self.state.current_session = new_sess_id
        self.state.current_workspace = new_ws_id
        self.state.save()

        self.success(f"Forked session", [
            f"Old: {old_session}",
            f"New: {new_sess_id}",
            f"Workspace: {new_ws_id}",
        ])

    def cmd_submit(self, args: str):
        """提交审核"""
        if not self.state.current_project:
            self.error("No project open")
            return

        # 解析参数
        parts = args.split()
        bump = None
        version = None
        note = None

        i = 0
        while i < len(parts):
            if parts[i] == "--bump" and i + 1 < len(parts):
                bump = parts[i + 1]
                i += 2
            elif parts[i] == "--version" and i + 1 < len(parts):
                version = parts[i + 1]
                i += 2
            elif parts[i] == "--note" and i + 1 < len(parts):
                note = " ".join(parts[i + 1:])
                break
            else:
                i += 1

        # 如果没有指定版本，询问用户
        if not version and not bump:
            current_version = self.state.current_version
            print(f"\n{Style.CYAN}{Style.BOLD}Version Bump{Style.RESET}\n")
            print(f"Current version: {current_version}")
            print()

            # 计算新版本
            parts = current_version.split(".")
            major, minor, patch = int(parts[0]), int(parts[1]), int(parts[2])

            options = [
                ("Patch", "patch", f"{major}.{minor}.{patch + 1} (bug fixes)"),
                ("Minor", "minor", f"{major}.{minor + 1}.0 (new features)"),
                ("Major", "major", f"{major + 1}.0.0 (breaking changes)"),
                ("Custom", "custom", "Enter version manually"),
            ]

            selector = Selector(options, "")
            result = selector.run()

            if result is None:
                self.error("Submit cancelled")
                return

            if result == "patch":
                version = f"{major}.{minor}.{patch + 1}"
            elif result == "minor":
                version = f"{major}.{minor + 1}.0"
            elif result == "major":
                version = f"{major + 1}.0.0"
            elif result == "custom":
                print(f"\n{Style.GREEN}Enter version:{Style.RESET} ", end='')
                version = input().strip()
                if not version:
                    self.error("Version required")
                    return

        # 如果没有 note，打开编辑器
        if not note:
            print(f"\n{Style.CYAN}Release Note{Style.RESET}")
            print(f"{Style.DIM}Press Enter to open $EDITOR, or type note directly:{Style.RESET}")
            note = input().strip()

            if not note:
                note = "Update"

        self.info("submit.prepare")
        self.msg("")

        # 检查清单
        checks = [
            ("✓", Style.GREEN, "tests_passed", "4/4 tests ok"),
            ("✓", Style.GREEN, "build_success", "agent.zip ready"),
            ("✓", Style.GREEN, "metadata_complete", "all fields filled"),
            ("⚠", Style.YELLOW, "documentation", "README.md missing"),
        ]

        for sym, color, check, status in checks:
            self.msg(f"  {color}{sym}{Style.RESET} {check:<22} {Style.DIM}{status}{Style.RESET}")

        self.msg("")

        # 显示摘要
        self.msg(f"{Style.CYAN}{Style.BOLD}Submit Summary{Style.RESET}")
        self.msg("")
        self.msg(f"  Project:       {self.state.current_project}")
        self.msg(f"  Version:       {self.state.current_version} → {version}")
        self.msg(f"  Note:          {note}")
        self.msg("")

        # 确认提交
        print(f"{Style.YELLOW}Confirm submission? (y/n):{Style.RESET} ", end='')
        confirm = input().strip().lower()

        if confirm != 'y':
            self.error("Submit cancelled")
            return

        # 模拟提交
        self.info("submit.upload")
        self.msg(f"            uploading  agent.zip (2.4 MB)")
        self.msg(f"            progress   ████████████████████ 100%")
        self.msg("")

        # 更新版本
        self.state.current_version = version
        self.state.submissions.append({
            "id": f"sub_{len(self.state.submissions) + 1:03d}",
            "version": version,
            "note": note,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
        })
        self.state.save()

        self.success("Submitted for review", [
            f"Submission ID: sub_{len(self.state.submissions):03d}",
            f"Version: {version}",
            "Status: pending_review",
            "",
            "You will be notified when review is complete.",
            "Estimated review time: 1-2 business days",
        ])

        self.msg("")
        self.msg(f"{Style.DIM}Suggested:{Style.RESET}")
        self.msg(f"  {Style.GREEN}/review{Style.RESET}  {Style.DIM}check review status{Style.RESET}")
        self.msg("")

    def cmd_status(self, args: str):
        """状态摘要"""
        self.msg(f"{Style.CYAN}{Style.BOLD}DevKit Status{Style.RESET}")
        self.msg("")

        rows = [
            ("logged_in", str(self.state.logged_in)),
            ("account", self.state.account or "(none)"),
            ("project", self.state.current_project or "(none)"),
            ("session", self.state.current_session or "(none)"),
            ("workspace", f"{self.state.current_workspace} ({self.state.workspace_mode})"
                         if self.state.current_workspace else "(none)"),
        ]

        for k, v in rows:
            self.msg(f"  {Style.DIM}{k:<18}{Style.RESET} {v}")

        self.msg("")

    def cmd_help(self, args: str):
        """帮助"""
        self.msg(f"{Style.CYAN}{Style.BOLD}DevKit 命令清单{Style.RESET}")
        self.msg("")

        groups = [
            ("账号", [
                ("/login [account]", "登录开发者中心"),
                ("/register [email]", "注册新账号"),
                ("/logout", "登出"),
                ("/usage", "查看用量统计"),
                ("/quota", "查看配额"),
                ("/cost", "查看费用"),
            ]),
            ("项目", [
                ("/new <name> [path]", "新建项目"),
                ("/open [name]", "打开项目"),
                ("/build", "构建项目"),
                ("/doctor", "环境自检"),
                ("/search <query>", "跨项目搜索"),
            ]),
            ("编辑", [
                ("/edit <file>", "编辑文件"),
                ("/ide [name]", "连接 IDE"),
                ("/ide status", "查看 IDE 状态"),
            ]),
            ("资源", [
                ("/skill <new|list|edit|validate|import|remove>", "管理 Skills"),
                ("/tool <new|list|edit|validate|remove>", "管理 Tools"),
                ("/prompt <new|list|edit|validate>", "管理 Prompts"),
            ]),
            ("MCP", [
                ("/mcp add <name>", "添加 MCP 服务"),
                ("/mcp auth <name>", "鉴权 MCP 服务"),
                ("/mcp list", "列出已安装 MCP"),
                ("/mcp status <name>", "查看 MCP 状态"),
                ("/mcp enable/disable", "启用/禁用 MCP"),
                ("/mcp test/tools/logs", "测试/查看工具/日志"),
            ]),
            ("运行", [
                ("/run [\"<prompt>\"]", "运行 Agent"),
                ("/test", "运行测试"),
                ("/resume [id]", "恢复 session"),
                ("/resume --list", "列出可恢复的 sessions"),
            ]),
            ("Session", [
                ("/context", "显示上下文占用"),
                ("/artifacts", "列出 workspace 产物"),
                ("/error", "列出所有错误"),
                ("/rewind", "回滚操作"),
                ("/compact", "压缩上下文"),
                ("/copy", "复制最后消息"),
                ("/export", "导出为 markdown"),
                ("/fork", "Fork 新 session"),
            ]),
            ("发布", [
                ("/diff", "查看变更"),
                ("/submit [--bump] [--version] [--note]", "提交审核"),
                ("/review", "查看审核状态"),
            ]),
            ("其他", [
                ("/status", "状态摘要"),
                ("/clear", "清空屏幕"),
                ("/config [key] [value]", "配置设置"),
                ("/theme [name]", "主题设置"),
                ("/upgrade", "检查更新"),
                ("/normal", "切换到 NORMAL 模式"),
                ("/help", "本帮助"),
                ("/exit", "退出"),
            ]),
        ]

        for title, items in groups:
            self.msg(f"  {Style.MAGENTA}{Style.BOLD}{title}{Style.RESET}")
            for cmd, desc in items:
                self.msg(f"    {Style.GREEN}{cmd:<35}{Style.RESET} {Style.DIM}{desc}{Style.RESET}")
            self.msg("")

    def cmd_clear(self, args: str):
        """清空屏幕"""
        self.ui.clear_screen()
        self.msg(f"{Style.DIM}(screen cleared){Style.RESET}")
        self.msg("")

    def cmd_exit(self, args: str):
        """退出"""
        raise SystemExit(0)


# ============================================================================
# 文件监听
# ============================================================================

class FileChangeHandler(FileSystemEventHandler):
    """文件变化处理器"""

    def __init__(self, app):
        super().__init__()
        self.app = app
        self.last_event_time = {}
        self.debounce_seconds = 0.5  # 防抖：同一文件 0.5 秒内只触发一次

    def _should_ignore(self, path: str) -> bool:
        """判断是否应该忽略该文件"""
        ignore_patterns = [
            '.git/', '__pycache__/', '.pyc', '.swp', '.tmp',
            '.DS_Store', 'node_modules/', '.trismind/'
        ]
        return any(pattern in path for pattern in ignore_patterns)

    def _debounce(self, path: str) -> bool:
        """防抖：同一文件短时间内只触发一次"""
        now = time.time()
        last_time = self.last_event_time.get(path, 0)
        if now - last_time < self.debounce_seconds:
            return False
        self.last_event_time[path] = now
        return True

    def on_modified(self, event):
        """文件修改事件"""
        if event.is_directory or self._should_ignore(event.src_path):
            return

        if not self._debounce(event.src_path):
            return

        rel_path = os.path.relpath(event.src_path, self.app.state.project_path or ".")
        self.app.ui.add_message(
            f"{Style.DIM}📝 {rel_path} modified{Style.RESET}",
            is_navigable=False
        )

    def on_created(self, event):
        """文件创建事件"""
        if event.is_directory or self._should_ignore(event.src_path):
            return

        rel_path = os.path.relpath(event.src_path, self.app.state.project_path or ".")
        self.app.ui.add_message(
            f"{Style.DIM}✨ {rel_path} created{Style.RESET}",
            is_navigable=False
        )

    def on_deleted(self, event):
        """文件删除事件"""
        if event.is_directory or self._should_ignore(event.src_path):
            return

        rel_path = os.path.relpath(event.src_path, self.app.state.project_path or ".")
        self.app.ui.add_message(
            f"{Style.DIM}🗑️  {rel_path} deleted{Style.RESET}",
            is_navigable=False
        )


# ============================================================================
# 主应用
# ============================================================================

class DevKitApp:
    """DevKit 主应用"""

    def __init__(self):
        self.state = AppState.load()
        self.ui = UI(self.state)
        self.handler = CommandHandler(self.state, self.ui, app=self)
        self.running = True

        # 文件监听器
        self.file_observer = None
        self.file_handler = None

    def show_banner(self):
        """显示欢迎信息"""
        if not self.state.logged_in:
            self.ui.add_message(f"{Style.CYAN}{Style.BOLD}TrisMind DevKit v{VERSION}{Style.RESET}", is_navigable=False)
            self.ui.add_message("", is_navigable=False)
            self.ui.add_message(f"{Style.DIM}DevKit 是 TrisMind Agent Store 的本地开发台。{Style.RESET}", is_navigable=False)
            self.ui.add_message("", is_navigable=False)
            self.ui.add_message(f"{Style.CYAN}  Agent      {Style.RESET}一个可被调用的智能体", is_navigable=False)
            self.ui.add_message(f"{Style.CYAN}  Session    {Style.RESET}一次连续对话的上下文", is_navigable=False)
            self.ui.add_message(f"{Style.CYAN}  Workspace  {Style.RESET}一次运行的产物目录", is_navigable=False)
            self.ui.add_message("", is_navigable=False)
            self.ui.add_message(f"{Style.DIM}下一步：{Style.RESET}", is_navigable=False)
            self.ui.add_message(f"  {Style.GREEN}/login{Style.RESET}     连接到开发者中心", is_navigable=False)
            self.ui.add_message(f"  {Style.GREEN}/new <name>{Style.RESET} 新建 Agent 项目", is_navigable=False)
            self.ui.add_message(f"  {Style.GREEN}/help{Style.RESET}      查看完整命令", is_navigable=False)
            self.ui.add_message("", is_navigable=False)

    def dispatch(self, cmd: str):
        """分发命令"""
        cmd = cmd.strip()
        if not cmd:
            return

        self.ui.add_message(f"{Style.CYAN}{Style.BOLD}devkit ▸{Style.RESET} {cmd}", msg_type="command", is_navigable=False)
        self.ui.add_message("", msg_type="normal", is_navigable=False)

        if cmd.startswith("/"):
            parts = cmd[1:].split(maxsplit=1)
            if not parts:
                return
            name = parts[0]
            args = parts[1] if len(parts) > 1 else ""

            handler = getattr(self.handler, f"cmd_{name}", None)
            if handler:
                handler(args)
            else:
                self.handler.error(f"Unknown command: /{name}", "",
                                   [("/help", "查看全部命令")])
        else:
            self.handler.error("请使用 / 前缀命令", "",
                               [("/help", "查看全部命令"), ("/run \"<prompt>\"", "运行 Agent")])

        # 命令执行后，重置光标到最后一条可导航消息
        navigable_count = sum(1 for msg in self.ui.messages if msg.is_navigable)
        if navigable_count > 0:
            self.state.cursor_line = navigable_count - 1

    def render(self):
        """渲染整个界面"""
        self.ui.clear_screen()

        # Topbar
        print(self.ui.render_topbar())
        print()

        # Stream
        print(self.ui.render_messages())
        print()

        # Statusbar
        print(self.ui.render_statusbar())

    def start_file_watcher(self):
        """启动文件监听器"""
        if not self.state.project_path or not os.path.exists(self.state.project_path):
            return

        # 如果已有监听器在运行，先停止
        if self.file_observer is not None:
            self.stop_file_watcher()

        self.file_handler = FileChangeHandler(self)
        self.file_observer = Observer()
        self.file_observer.schedule(
            self.file_handler,
            self.state.project_path,
            recursive=True
        )
        self.file_observer.start()

    def stop_file_watcher(self):
        """停止文件监听器"""
        if self.file_observer is not None:
            self.file_observer.stop()
            self.file_observer.join()
            self.file_observer = None
            self.file_handler = None

    def run(self):
        """主循环"""
        self.show_banner()

        # 如果有打开的项目，启动文件监听
        self.start_file_watcher()

        try:
            while self.running:
                self.render()

                if self.state.edit_mode == "INSERT":
                    # INSERT 模式：使用 input() 读取命令
                    prompt = f"{Style.GREEN}{Style.BOLD}devkit ▸{Style.RESET} "
                    try:
                        cmd = input(prompt)
                        print()

                        # 检查是否是切换到 NORMAL 模式的快捷命令
                        if cmd.strip() == "/normal":
                            self.state.edit_mode = "NORMAL"
                            self.state.save()
                            self.ui.add_message(f"{Style.BLUE}Switched to NORMAL mode{Style.RESET}", is_navigable=False)
                            self.ui.add_message(f"{Style.DIM}Use 'i' to return to INSERT mode{Style.RESET}", is_navigable=False)
                            continue

                        self.dispatch(cmd)
                    except EOFError:
                        break
                else:
                    # NORMAL 模式：使用 readchar 读取单个按键
                    try:
                        key = readchar.readkey()
                        self.handle_normal_mode_key(key)
                    except EOFError:
                        break

        except KeyboardInterrupt:
            print()
            print(f"{Style.DIM}Goodbye!{Style.RESET}")
        except SystemExit:
            print()
            print(f"{Style.DIM}Goodbye!{Style.RESET}")
        finally:
            # 停止文件监听
            self.stop_file_watcher()

    def handle_normal_mode_key(self, key: str):
        """处理 NORMAL 模式按键"""
        # 获取可导航的消息数量（只计算可见消息中的可导航消息）
        max_lines = 20
        visible = self.ui.messages[-max_lines:] if len(self.ui.messages) > max_lines else self.ui.messages
        navigable_count = sum(1 for msg in visible if msg.is_navigable)

        if key == 'i':
            # 进入 INSERT 模式
            self.state.edit_mode = "INSERT"
            self.state.save()

        elif key == 'j' or key == readchar.key.DOWN:
            # 向下移动
            if navigable_count > 0:
                self.state.cursor_line = min(self.state.cursor_line + 1, navigable_count - 1)

        elif key == 'k' or key == readchar.key.UP:
            # 向上移动
            if navigable_count > 0:
                self.state.cursor_line = max(self.state.cursor_line - 1, 0)

        elif key == readchar.key.ENTER or key == '\r' or key == '\n' or key == 'o':
            # 展开/折叠当前节点
            self.toggle_current_node()

        elif key == 'q':
            # 退出应用
            self.running = False

        elif key == readchar.key.ESC or key == '\x1b':
            # ESC 在 NORMAL 模式下不做任何事（已在 NORMAL 模式）
            pass

    def toggle_current_node(self):
        """展开/折叠当前光标所在的 Waterfall 节点"""
        # 获取可见消息
        max_lines = 20
        visible = self.ui.messages[-max_lines:] if len(self.ui.messages) > max_lines else self.ui.messages
        start_idx = len(self.ui.messages) - len(visible)

        # 找到当前光标对应的消息
        navigable_messages = [(i, msg) for i, msg in enumerate(visible) if msg.is_navigable]

        if self.state.cursor_line < len(navigable_messages):
            visible_idx, msg = navigable_messages[self.state.cursor_line]
            actual_idx = start_idx + visible_idx

            # 只有 waterfall 类型的消息可以展开/折叠
            if msg.msg_type == "waterfall":
                current_state = self.state.expanded_nodes.get(actual_idx, False)
                self.state.expanded_nodes[actual_idx] = not current_state


if __name__ == "__main__":
    app = DevKitApp()
    app.run()
