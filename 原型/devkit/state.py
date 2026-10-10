"""全局应用状态（§2.1 Topbar 字段 + session/workspace 模型）。"""

import json
import time
from dataclasses import dataclass, field, asdict
from typing import Optional, List, Dict, Any
from pathlib import Path

STATE_FILE = Path.home() / ".devkit_v04_state.json"


@dataclass
class AppState:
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
    workspace_mode: str = "versioned"   # versioned / direct / readonly
    sessions: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    workspaces: Dict[str, Dict[str, Any]] = field(default_factory=dict)

    # 资源
    skills: List[str] = field(default_factory=list)
    tools: List[str] = field(default_factory=list)
    prompts: List[str] = field(default_factory=list)
    mcps: List[Dict[str, Any]] = field(default_factory=list)
    env_vars: Dict[str, str] = field(default_factory=dict)

    # 版本与提交
    current_version: str = "0.1.0"
    submissions: List[Dict[str, Any]] = field(default_factory=list)
    review_status: Optional[str] = None   # pending / in_queue / changes_requested / approved

    # 模式与运行
    edit_mode: str = "INSERT"             # INSERT / NORMAL
    plan_control: str = "none"            # none / locked / editable
    automatic_plan_control: str = "locked" # restored after a one-shot specialized Workflow
    run_structure: str = "automatic"      # automatic / specialized
    selected_workflow: Optional[str] = None # one-shot fixed Workflow for specialized first turn
    selected_workflow_desc: str = ""        # 当前 workflow 的 description 概要（下方状态区渲染，K4）
    approval_behavior: str = "confirm"    # auto / confirm / all
    capability_tier: str = "auto"         # basic / advanced / auto
    run_mode_source: str = "run setup"    # run setup / explicit /run flags / explicit /mode
    workspace_default_mode: str = "versioned"
    run_state: str = "idle"               # idle / waiting_prompt / executing / waiting_approval / waiting_user / plan_review
    plan_phase: str = ""                  # requirement / design / task
    run_turn: int = 0
    run_todos: List[Dict[str, Any]] = field(default_factory=list)  # doc 14 底部 Todo strip
    session_requirements: Dict[str, Any] = field(default_factory=dict)  # 已确认需求事实
    auto_approved: List[str] = field(default_factory=list)  # 本会话自动放行的工具
    pending_new: Optional[Dict[str, Any]] = None             # line-based /new wizard block
    pending_init: Optional[Dict[str, Any]] = None            # project init/repair wizard block
    pending_delete: Optional[Dict[str, Any]] = None          # deletion confirmation block
    pending_workspace: Optional[Dict[str, Any]] = None       # workspace wizard/confirm block
    pending_test: Optional[Dict[str, Any]] = None            # project test picker block
    pending_mcp: Optional[Dict[str, Any]] = None             # MCP add wizard/picker block
    pending_tool_import: Optional[Dict[str, Any]] = None     # Tool import conflict picker block
    pending_knowledge_add: Optional[Dict[str, Any]] = None   # Knowledge add conflict picker block
    pending_editor: Optional[Dict[str, Any]] = None          # built-in editor block
    pending_mode: Optional[Dict[str, Any]] = None            # Run Mode picker block
    pending_object_picker: Optional[Dict[str, Any]] = None   # Agent / Workflow / referenced Agent picker
    pending_node_run: Optional[Dict[str, Any]] = None       # isolated Subagent run interaction
    pending_workflow_run: Optional[Dict[str, Any]] = None    # Workflow run/debug controls
    pending_requirement: Optional[Dict[str, Any]] = None     # doc 14 问卷式 Requirement 面板
    pending_open_picker: Optional[Dict[str, Any]] = None      # doc 14 L1：open 项目选择（交互区 footer）
    current_page: str = "Project"
    current_scope: str = "project"          # project / page / run

    # Agent / Workflow developer pages
    current_node: Optional[str] = None
    current_workflow: Optional[str] = None
    resource_owner: Optional[Dict[str, Any]] = None
    page_stack: List[Dict[str, Any]] = field(default_factory=list)

    # Run origin and invocation identity
    run_kind: str = ""                       # main / agent / workflow
    run_origin: Optional[Dict[str, Any]] = None
    current_invocation: Optional[str] = None

    # IDE
    ide_name: Optional[str] = None
    ide_port: Optional[int] = None

    # NORMAL 导航
    cursor_line: int = 0

    # 配置
    bell_on: bool = True
    theme: str = "auto"  # light / dark / auto
    notify_on: bool = True

    # session memo（# 前缀写入）
    session_memo: List[str] = field(default_factory=list)

    # bash 历史（! 前缀）
    bash_history: List[str] = field(default_factory=list)

    # 最近编辑文件（@ 补全用）
    recent_files: List[List[str]] = field(default_factory=list)  # [[path, when], ...]

    def save(self):
        try:
            STATE_FILE.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False))
        except Exception:
            pass

    # 不持久化的瞬态运行字段（doc 14：重启后不得残留旧瀑布流/Todo/等待面板）
    _TRANSIENT = {"run_todos", "session_requirements", "pending_requirement",
                  "pending_mode", "pending_object_picker", "pending_node_run",
                  "pending_workflow_run", "run_state", "plan_phase"}

    @classmethod
    def load(cls):
        if STATE_FILE.exists():
            try:
                data = json.loads(STATE_FILE.read_text())
                allowed = {f.name for f in cls.__dataclass_fields__.values()}
                data = {k: v for k, v in data.items()
                        if k in allowed and k not in cls._TRANSIENT}
                inst = cls(**data)
                inst.run_state = "idle"   # 重启回到干净空闲态
                return inst
            except Exception:
                pass
        return cls()

    # ---- helpers ----
    def get_project(self, name: str) -> Optional[Dict[str, Any]]:
        for p in self.projects:
            if p["name"] == name:
                return p
        return None

    def add_project(self, name: str, path: str, template: str = "minimal"):
        p = self.get_project(name)
        now = time.strftime("%Y-%m-%d %H:%M")
        if p:
            p.update(path=path, last_opened=now, template=template)
        else:
            self.projects.append({
                "name": name, "path": path, "template": template,
                "state": "local", "last_opened": now,
            })

    @property
    def session_ctx(self) -> int:
        if self.current_session:
            return self.sessions.get(self.current_session, {}).get("context_pct", 0)
        return 0

    @property
    def session_cost(self) -> float:
        if self.current_session:
            return self.sessions.get(self.current_session, {}).get("cost", 0.0)
        return 0.0

    def new_session(self) -> str:
        n = len(self.sessions) + 1
        sess_id = f"sess_{n:03d}"
        ws_id = f"ws_{n:03d}"
        self.current_session = sess_id
        self.current_workspace = ws_id
        self.workspace_mode = "versioned"
        self.sessions[sess_id] = {
            "project": self.current_project,
            "workspace": ws_id,
            "context_pct": 2,
            "cost": 0.0,
            "status": "fresh",
            "last_prompt": "",
        }
        self.workspaces[ws_id] = {
            "project": self.current_project,
            "mode": "versioned",
            "state": "local",
            "path": f"workspace/{ws_id}",
            "last_used": time.strftime("%Y-%m-%d %H:%M"),
            "archived": False,
        }
        return sess_id
