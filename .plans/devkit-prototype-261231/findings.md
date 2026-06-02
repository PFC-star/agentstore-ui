# Findings: DevKit Prototype Research

**Date**: 2026-12-31

---

## Current Prototype Analysis

### File Structure
```
原型/
  devkit_prototype.py       600+ lines, broken
  requirements.txt          textual>=0.47.0, rich>=13.7.0
  README.md                 Quick start guide
  演示文档.md               Demo script
```

### Critical Issues in Current Code

1. **Reactive API Error**
   ```python
   project = reactive("", recompute=True)  # ❌ recompute not supported
   ```
   Fix: `project = reactive("")`

2. **Fixed Journey Pattern**
   ```python
   if command == "/login" and self.journey_step == 0:
       self.journey_step = 1
   ```
   Problem: Only works in exact order. Need command router instead.

3. **No State Persistence**
   - Login state lost on restart
   - No project registry
   - No session history

4. **Limited Command Support**
   - Only 6 commands: /login, /new, /ai (2x), /run, /artifacts
   - Rest return "Unknown command"

---

## Textual Framework Key Patterns

### Reactive Properties (Correct Usage)
```python
from textual.reactive import reactive

class MyWidget(Widget):
    count = reactive(0)  # ✓ Correct
    name = reactive("")  # ✓ Correct
    
    def watch_count(self, old, new):  # Auto-called on change
        self.refresh()
```

### Event Handling
```python
def on_input_submitted(self, event: Input.Submitted) -> None:
    command = event.value
    # Handle command
```

### Bindings
```python
BINDINGS = [
    Binding("escape", "toggle_mode", "Toggle Mode"),
    Binding("ctrl+c", "quit", "Quit"),
]

def action_toggle_mode(self) -> None:
    # Handle action
```

### Mounting Widgets
```python
def compose(self) -> ComposeResult:
    yield Header()
    yield Container(id="main")
    yield Footer()

# Later, add to container:
container = self.query_one("#main")
container.mount(NewWidget())
```

---

## Command Router Design

### Command Registry Pattern
```python
class Command:
    def __init__(self, name, handler, requires_login=False, requires_project=False):
        self.name = name
        self.handler = handler
        self.requires_login = requires_login
        self.requires_project = requires_project

commands = {
    "login": Command("login", handle_login, requires_login=False),
    "new": Command("new", handle_new, requires_login=True),
    "run": Command("run", handle_run, requires_login=True, requires_project=True),
}

def route_command(cmd_name, state):
    cmd = commands.get(cmd_name)
    if not cmd:
        return error("Unknown command")
    if cmd.requires_login and not state.logged_in:
        return error("Login required")
    if cmd.requires_project and not state.current_project:
        return error("No project open")
    return cmd.handler(state)
```

---

## State Management Design

### AppState Structure
```python
@dataclass
class AppState:
    # Auth
    logged_in: bool = False
    account: str = ""
    online: bool = True
    
    # Project
    current_project: Optional[str] = None
    project_path: Optional[str] = None
    projects: List[Project] = field(default_factory=list)
    
    # Session
    current_session: Optional[str] = None
    current_workspace: Optional[str] = None
    sessions: Dict[str, Session] = field(default_factory=dict)
    
    # AI
    ai_mode: str = "review"  # plan, review, auto-edit, full
    
    # Mode
    edit_mode: str = "INSERT"  # INSERT, NORMAL, PLAN
    
    def save(self, path=".devkit_prototype_state.json"):
        with open(path, 'w') as f:
            json.dump(asdict(self), f, indent=2)
    
    @classmethod
    def load(cls, path=".devkit_prototype_state.json"):
        if os.path.exists(path):
            with open(path) as f:
                return cls(**json.load(f))
        return cls()
```

---

## Mock Data Patterns

### Realistic Waterfall Trace
```python
def mock_run_trace(competitor_name):
    return [
        ("09:42:00.112", "✓", "session_start", "7ms", ""),
        ("09:42:00.158", "✓", "prompt_rendered", "46ms", "scope=agent layers=7"),
        ("09:42:00.347", "✓", "knowledge_retrieval", "189ms", "top_k=8 hits=6"),
        ("09:42:11.200", "✓", "tool_call", "680ms", "builtin.web_search"),
        ("09:42:12.100", "✓", "tool_call", "900ms", "builtin.web_read"),
        ("09:42:13.500", "✓", "skill_call", "1400ms", "research_report"),
        ("09:42:13.650", "✓", "file_write", "150ms", f"workspace/output/{competitor_name}_report.md"),
        ("09:42:13.680", "✓", "run_end", "", "total 13.5s"),
    ]
```

### AI Response Templates
```python
AI_RESPONSES = {
    "design_agent": {
        "files": [("agent.yaml", "+42 -3")],
        "summary": [
            "- name: market-research-agent",
            "- description: 竞品研究分析 Agent",
            "- input: competitor_name, research_dimensions",
            "- output: structured report (md)",
        ]
    },
    "generate_skill": {
        "files": [
            ("skills/research_report.py", "new"),
            ("skills/research_report/prompt.md", "new"),
        ]
    }
}
```

---

## Interactive Patterns

### Path Input with Validation
```python
def prompt_path(default_path):
    # Show input with default
    # Validate path exists or can be created
    # Return validated path
```

### Template Selection
```python
templates = [
    ("Minimal structure", "minimal"),
    ("Full template", "full"),
    ("From example", "example"),
]
# Show picker with ●/○ indicators
# Return selected template
```

### Confirmation Dialogs
```python
def confirm(message, options):
    # Show message
    # Show options with > ● / ○
    # Return selected option
```

---

## Color Scheme (from design doc)

```python
COLORS = {
    "bg": "#0a1020",
    "panel": "#0f172a",
    "line": "#1e293b",
    "text": "#e5eefc",
    "muted": "#94a3b8",
    "green": "#34d399",    # Success / INSERT
    "blue": "#60a5fa",     # Info / NORMAL
    "yellow": "#fbbf24",   # Warning / PLAN
    "red": "#f87171",      # Error
    "cyan": "#22d3ee",     # Accent
}
```

---

## Key Insights

1. **State First**: Build state management before commands
2. **Router Pattern**: Command registry > if-elif chains
3. **Mock Smartly**: Only mock Agent logic, not UI interactions
4. **Persist Everything**: Login, projects, sessions must survive restart
5. **Error Gracefully**: Every error needs Suggested: section
6. **Test Incrementally**: Test each command as it's built

---

## References

- Textual docs: `/Users/amstroy/Downloads/AgentStore/参考资料/tui/textual/`
- Design doc: `/Users/amstroy/Downloads/AgentStore/项目管理/devkit产品交互设计.md`
- Current prototype: `/Users/amstroy/Downloads/AgentStore/原型/devkit_prototype.py`
