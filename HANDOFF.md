# DevKit 原型 — 交接文档（2026-06-07）

## 项目位置

```
/Users/amstroy/Downloads/AgentStore/
├── 原型/devkit/              ← 主代码包（Python 模块）
├── 项目管理/devkit产品交互设计.md  ← 唯一交互规范（必读）
├── .plans/                   ← 历史计划文件
└── HANDOFF.md                ← 本文件
```

运行方式：
```bash
cd /Users/amstroy/Downloads/AgentStore/原型
./venv/bin/python -m devkit
```

---

## 代码结构

```
原型/devkit/
├── __init__.py       # VERSION = "0.5.1"
├── app.py            # 主应用/事件循环（INSERT/NORMAL 模式）
├── state.py          # AppState（持久化到 ~/.devkit_state.json）
├── style.py          # ANSI 颜色、Style、Color、ctx_color
├── models.py         # OP、Message 数据模型
├── op_builders.py    # build_run_ops() 等 OP 构建函数
├── commands/
│   └── handlers.py   # 所有 /cmd 命令实现（~2000行）
├── input/
│   ├── line_editor.py  # 行编辑器、EditorState
│   └── prefixes.py     # @ ! # 前缀检测、bash 执行
├── ui/
│   ├── stream.py       # Stream（消息列表+渲染）
│   ├── topbar.py       # render_topbar()
│   ├── statusbar.py    # render_statusbar()
│   ├── waterfall.py    # Waterfall OP 展开渲染
│   └── completion.py   # 补全下拉（CommandRegistry）
└── tests/
    ├── test_p1.py      # P1 功能测试（通过）
    └── ...
```

---

## 当前状态（已完成的功能）

根据最新 git log（`6abcca1`）和测试结果：

### ✅ 已实现
- **三区布局**：Topbar（2行）+ Stream + Statusbar + Inputbar
- **双模式**：INSERT（绿）/ NORMAL（蓝），Esc/i/a 切换，动画 3 帧
- **命令补全**：`/` 触发 fzf 风下拉，模糊匹配，参数提示，上下文禁用命令
- **`@` `!` `#` 前缀**：`@file` 文件引用，`!bash` 执行，`#memo` 写入 session
- **NORMAL 模式导航**：jk/↑↓，gg/G，E/W 跳错误/警告，Enter/o/c 展开折叠
- **NORMAL 搜索**：`/pattern` 增量搜索，n/N 跳转
- **ex 命令**：`:write`、`:diff`、`:q`、`:open-trace`（T 键）
- **命令系统**：/login /new /open /run /test /submit /review /doctor /edit /skill /tool /prompt /mcp /plan /diff /resume /rewind /compact /context /artifacts /export /fork /search /ide /env /alias /page 等全部主要命令
- **Waterfall 瀑布流**：OP 折叠/展开，prompt_rendered/skill_call/tool_call/mcp_call/file_write/user_interaction 等 OP 类型
- **plan_control 三档**：none/locked/editable，editable 支持 /approve /reject /plan edit/add/del/move
- **多轮 prompt**：run 期间追加 prompt（turn N）
- **Ctrl+C 中断**：Keep/Revert/Continue 选择
- **Bell + 状态条闪烁**：RUN OK / RUN FAILED / TEST OK / SUBMITTED
- **Approval 拦截**：🔒 高风险动作 y/n/a/d 确认
- **P1 全部测试通过**（`python3 -m devkit.tests.test_p1`）

---

## 🔴 已知问题（待修复）

### 问题 1：Topbar 启动时自动识别 cwd 的 agent.yaml
- **位置**：`app.py` line 121-136，`show_banner()` 方法
- **问题**：如果当前目录有 `agent.yaml`，启动时会自动设置 `current_project`，导致 Topbar 显示项目名，但设计文档要求只有用户手动 `/new`、`/open` 时才切换项目
- **修复**：删除 `show_banner()` 中 lines 121-136 的 cwd 自动检测块（保留 banner 显示逻辑）

### 问题 2：NORMAL 模式 j/k 方向相反
- **位置**：`app.py` `_normal_loop()` method，line 633-635
- **问题**：`j` 调用 `_move_cursor(nav, -1)` 实际是向上，但 Vim 约定 `j`=down（较大索引/较新消息）
- **修复**：
  ```python
  # 当前（错误）：
  elif key in ("j", readchar.key.DOWN):  self._move_cursor(nav, -1)
  elif key in ("k", readchar.key.UP):    self._move_cursor(nav, +1)
  
  # 应改为：
  elif key in ("j", readchar.key.DOWN):  self._move_cursor(nav, +1)
  elif key in ("k", readchar.key.UP):    self._move_cursor(nav, -1)
  ```

### 问题 3：瀑布流（Waterfall）内容与文档不符
- **位置**：`ui/waterfall.py` 和 `op_builders.py`
- **问题**：/run 产生的 OP 展开内容格式、字段不完全符合 §13.1 描述
  - prompt_rendered 展开应显示 layers（system/user/knowledge/skill_context/tool_context）
  - knowledge_retrieval 应显示 hits 列表
  - skill_call 应显示 sub_ops 嵌套
  - tool_call 应显示 request/response/side_effects
- **参考**：`项目管理/devkit产品交互设计.md` §13.1 所有展开示例

### 问题 4：`! <bash>` 执行指令当前状态不确定
- **位置**：`app.py` `_dispatch_bang()` 和 `input/prefixes.py` `run_bash()`
- **问题**：用户反馈 `!` 指令无法使用，需要测试验证 bash 执行是否正常
- **测试**：在原型中输入 `! pwd`，观察输出

### 问题 5：submit 命令潜在的 NoneType 问题
- **位置**：`commands/handlers.py` `cmd_submit()` line 1048-1075
- **问题**：`args` 参数可能为 None 时 `args.split()` 报错（已识别，待确认修复状态）

---

## 📋 下一个会话的工作任务

按优先级排序：

**P0（必须先修）：**
1. 修复 Topbar 启动 cwd 自动检测（app.py line 121-136）
2. 修复 jk 方向（app.py line 633-635）

**P1（重要）：**
3. 验证 `!bash` 执行是否正常工作
4. 修复 submit args=None 问题
5. 核对 Waterfall OP 展开格式与设计文档 §13.1 比对，逐 OP 修复

**P2（细节）：**
6. 确认 `@file` 补全在 `/run @xxx` 场景下工作
7. `#memo` 在 run 外是否也正常保存
8. 确认 Statusbar 闪烁时序正确

---

## 📁 历史计划文件

最相关的（最新）：
```
.plans/devkit-full-prototype-260602/FINAL_COMPLETION_REPORT.md  ← 最终完成报告
.plans/devkit-full-prototype-260602/task_plan.md
.plans/devkit-gap-analysis-260602/task_plan.md                  ← 比对分析
.plans/devkit-complete-implementation-260602/findings.md        ← 发现记录
```

归档计划：
```
.plans/archived/  ← 旧版本已归档
```

---

## 📚 必读文档

| 文档 | 路径 | 说明 |
|------|------|------|
| 交互规范（唯一权威） | `项目管理/devkit产品交互设计.md` | v0.4，3000+ 行，所有交互的最终标准 |
| PRD2 | `项目管理/agent-store-overall-pdr(2).md` | P0 最高权限文档 |
| 总纲 V2 | `项目管理/devkit产品设计文档总纲V2.md` | P1 |

---

## 🛠 Skills 使用策略

### 新会话开始时
```
1. plan-with-files  → 创建 .plans/devkit-fixes-260607/
2. executing-plans  → 按 task_plan.md 逐项执行
```

### 修复 Waterfall 等复杂功能时
```
3. ralph-wiggum     → 复杂循环任务，直到 DoD 满足
```

### 测试验证
```bash
cd /Users/amstroy/Downloads/AgentStore/原型
./venv/bin/python -m devkit.tests.test_p1   # 回归测试
./venv/bin/python -m devkit                 # 手动测试
```

---

## 快速验证命令

```bash
# 进入原型目录
cd /Users/amstroy/Downloads/AgentStore/原型

# 运行测试
./venv/bin/python -m devkit.tests.test_p1

# 启动原型
./venv/bin/python -m devkit

# 在原型中验证的命令序列：
# /login → /new → (填名字) → /run "测试" → Esc → j/k → Enter 展开 → c 折叠
# ! pwd   → 验证 bash 执行
# @agent.yaml  → 验证 @ 前缀
# # 备注  → 验证 memo
# /submit --bump patch → 验证 submit
```

---

## Git 状态

最新提交：`6abcca1 汇报初步可用版`

已实现并提交的里程碑：
- `3cb4ce5` tui-v2 渲染引擎全面升级
- `f264212` P2 NORMAL 搜索、session/run_end 展开
- `f583d28` P0+P1 全面比对修复
- `6abcca1` 初步可用版（当前）

---

## 注意事项

1. **不要删除 venv**：`原型/venv/` 已安装 readchar、pydantic、watchdog 等依赖
2. **state 文件**：`~/.devkit_state.json` 是持久化状态，调试时可 `rm ~/.devkit_state.json` 重置
3. **唯一规范**：一切以 `项目管理/devkit产品交互设计.md` 为准，不参考旧版 PRD 或 v0.3 文档
4. **不做 AI 辅助**：设计文档明确禁止，原型中无任何 AI 调用
