# Findings: DevKit 完整可交互原型

**Date:** 2026-06-02

---

## 交互设计文档关键发现

### 1. 三区布局（永久成立）
```
┌─────────────────────────────────────────────────────────────────────┐
│ TrisMind DevKit · project · session · workspace                     │  ← Topbar (2行)
│ Online · account · IDE · ctx% · cost                                 │
├─────────────────────────────────────────────────────────────────────┤
│ [timestamp] ✓ op_name  detail                                       │  ← Stream (滚动)
│ [timestamp] ▸ op_name  detail                                       │
├─────────────────────────────────────────────────────────────────────┤
│ -- INSERT --   hint                                                  │  ← Statusbar
│ devkit ▸ _                                                           │  ← Inputbar
└─────────────────────────────────────────────────────────────────────┘
```

### 2. 状态符号系统
| 符号 | 含义 |
|-----|------|
| ✓ | 成功 |
| ✗ | 失败 |
| ⏸ | 等待用户输入 |
| ▸ | 进行中 / 可展开 |
| ▾ | 已展开 |
| ⚠ | 警告 |
| ⏳ | 长时阻塞中 |
| 🔒 | 权限拦截 |

### 3. 色彩规范
```
绿   #34d399   成功 / INSERT mode
蓝   #60a5fa   信息 / NORMAL mode
黄   #fbbf24   警告 / plan:editable
红   #f87171   错误 / offline
青   #22d3ee   section 标题
灰   #94a3b8   meta / 弱化文字
```

### 4. J1 旅程关键步骤

#### 步骤 3: /new 交互式向导
```
┌─ 新建 Agent 项目 ──────────────────────────────────────────────┐
│  名称       ▸ market-research-agent                            │
│  路径       ▸ ~/agents/market-research-agent                   │
│  初始化方式：                                                  │
│    > ●  Minimal      agent.yaml + test/ + workspace/           │
│      ○  Full         + skills/ tools/ prompts/ knowledge/      │
│      ○  Template     从内置模板                                │
│  ↑↓/jk 选择     Enter 确认     Esc 取消                        │
└────────────────────────────────────────────────────────────────┘
```

#### 步骤 7: /run Waterfall
```
[10:07:10] ▸ run.start
[10:07:11] ▸ prompt_rendered   layers=4  tokens=1.2k
[10:07:12] ▸ skill.research_planner  start
[10:07:14]   ▸ tool.web_search       q="Cursor AI"      hits=10
[10:07:16]   ▸ tool.web_search       q="GitHub Copilot" hits=10
[10:07:24] ✓ skill.research_planner  3 items collected
[10:07:28] ✓ skill.table_composer    rows=3 cols=5
[10:07:29] ✓ run.done                duration=18.4s cost=$0.06
```

#### 步骤 14: Approval 拦截
```
[10:13:06] ⏸ approval.required         tool=mcp.github.create_issue

  ─ 高风险动作待确认 ─────────────────────────────────────
  tool       mcp.github.create_issue
  effect     network: github.com (write)
  payload    title: "[Bench] AI 编程助手 竞品对照表"
  ────────────────────────────────────────────────────────

  动作：
    [y]  允许本次
    [a]  允许本次 + 该工具本会话内自动放行
    [n]  拒绝
    [d]  查看完整 payload
```

---

## 技术选型研究

### 1. 终端输入捕获
**选项 A: `readchar`**
- 轻量级，纯 Python
- 支持方向键、Esc、Enter
- 跨平台（Mac/Linux/Windows）

**选项 B: `pynput`**
- 功能更强大
- 支持全局键盘监听
- 依赖较重

**决策：使用 `readchar`**（轻量、够用）

### 2. 文件监听
**选项 A: `watchdog`**
- 成熟稳定
- 跨平台
- 支持递归监听

**选项 B: 手动轮询**
- 简单但低效
- 延迟高

**决策：使用 `watchdog`**

### 3. Schema 校验
**选项 A: `pydantic`**
- 类型安全
- 自动验证
- 错误信息清晰

**选项 B: `jsonschema`**
- 标准 JSON Schema
- 更灵活

**决策：使用 `pydantic`**（类型安全 + 开发体验好）

---

## Mock 逻辑设计

### Agent Run Mock
根据 prompt 关键词返回不同结果：

```python
def mock_agent_run(prompt: str) -> List[OP]:
    if "竞品" in prompt or "research" in prompt:
        return [
            OP("session_start", ...),
            OP("prompt_rendered", ...),
            OP("tool.web_search", q="Cursor AI", hits=10),
            OP("tool.web_search", q="GitHub Copilot", hits=10),
            OP("tool.web_search", q="Claude Code", hits=10),
            OP("tool.url_fetcher", url="cursor.com"),
            OP("tool.url_fetcher", url="github.com/copilot"),
            OP("tool.url_fetcher", url="anthropic.com/claude-code"),
            OP("skill.research_planner", items=3),
            OP("skill.table_composer", rows=3, cols=5),
            OP("artifact.write", path="comparison-table.md", size="2.1 KB"),
            OP("run.done", duration="18.4s", cost="$0.06"),
        ]
    elif "fix" in prompt:
        return [...]
    else:
        return [...]
```

### MCP Auth Mock
使用本地 HTTP server 模拟 OAuth 回调：

```python
import http.server
import webbrowser

def mock_oauth(provider: str):
    # 1. 启动本地 server (localhost:53127)
    # 2. 打开浏览器到 mock auth page
    # 3. 等待回调
    # 4. 返回 token
```

---

## 文件结构设计

```
原型/
  devkit_full.py              # 主程序
  devkit/
    __init__.py
    core/
      state.py                # AppState
      ui.py                   # UI 渲染
      wizard.py               # 交互式向导
    commands/
      __init__.py
      login.py                # /login
      project.py              # /new /open /delete
      edit.py                 # /edit
      resource.py             # /skill /tool /prompt
      doctor.py               # /doctor
      run.py                  # /run
      test.py                 # /test
      mcp.py                  # /mcp
      diff.py                 # /diff
      submit.py               # /submit
      review.py               # /review
    mock/
      agent.py                # Mock Agent 执行
      oauth.py                # Mock OAuth
    templates/
      agent.yaml.j2
      skill.yaml.j2
      tool.yaml.j2
      prompt.md.j2
```

---

## 下一步行动

1. 安装依赖：`pip install readchar watchdog pydantic`
2. 实现 Phase 2：交互式向导系统
3. 测试 /new 命令

---

## 参考资料

- 交互设计文档：`项目管理/devkit产品交互设计.md`
- J1 旅程：§23.2
- 命令清单：§20
