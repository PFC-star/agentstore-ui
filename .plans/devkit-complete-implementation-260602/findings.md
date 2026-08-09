# Findings — DevKit v0.4 设计 vs 实现 差距分析

## 诊断时间：2026-06-02

## 关键架构问题（根因）

### 🔴 根因 1：INSERT 模式使用 `input()` 阻塞读取整行
**位置**: `DevKitApp.run()` 第 3452 行 `cmd = input(prompt)`

**问题**: Python 的 `input()` 一次读一整行，**无法**支持：
- 逐字符的实时补全下拉（§5 命令补全 UI）
- 输入时的前缀检测和高亮（§5.3）
- `@` / `!` / `#` 前缀的实时识别
- 输入时的颜色高亮（绿/黄/红/青/灰）

**影响**: 这是导致"@ 指令不能用"和"命令补全缺失"的**根本原因**。
必须用 readchar 实现逐字符行编辑器。

### 🔴 根因 2：`dispatch()` 只处理 `/` 前缀
**位置**: `DevKitApp.dispatch()` 第 3374-3389 行

```python
if cmd.startswith("/"):
    # 处理 / 命令
else:
    self.handler.error("请使用 / 前缀命令", ...)  # @ ! # 全部走这里报错
```

**问题**: `@file`、`!bash`、`#memo` 三种前缀**完全未实现**，任何非 `/` 输入直接报错。

**影响**: 用户说的"@ 这些指令都不能用" = 真的从未实现。

### 🔴 根因 3：Waterfall 渲染是扁平 key:value，不是树状结构
**位置**: `UI._render_waterfall_message()` 第 649-677 行

**当前实现**:
```python
for key, value in data['extra_info'].items():
    extra_lines.append(f"      {key}: {value}")  # 扁平平铺
```

**设计要求**（§13.1）:
```text
[09:42:02.450] ▾ skill_call         research_planner      1.8s
  ├─ inputs
  │  ├─ industry        "AI 编程助手"
  │  └─ keywords        ["Cursor", "Copilot", "Claude Code"]
  ├─ sub_ops (6)
  │  ├─ [09:42:02.520] ▸ tool.web_search    q="Cursor AI"      1.2s
  │  └─ ...
  ├─ outputs
  └─ duration           1.8s
```

**问题**: 缺少树状符号（├─ │ └─）、缺少多级嵌套 section、缺少 sub_ops 嵌套。
**影响**: 用户说的"瀑布流完全不是文档描述的那样" = 数据模型和渲染都不对。

### 🟡 根因 4：CommandCompleter 是死代码
**位置**: `CommandCompleter` 类（第 314-523 行）

**问题**: 类定义完整但**从未在主循环中调用**（因为根因 1 用了 input()）。
`render_completion_ui` / `get_command_suggestions` 等方法没有被任何地方调用。

---

## 逐节功能检查清单

### §2 心智模型与界面骨架

| 功能点 | 状态 | 说明 |
|-------|------|------|
| 三区布局（Topbar/Stream/Statusbar/Inputbar） | ⚠ 部分 | 布局有，但 Inputbar 无补全下拉 |
| Topbar 第一行（项目/session/workspace） | ✓ | render_topbar 已实现 |
| Topbar 第二行（在线/账号/IDE/ctx/cost） | ⚠ 部分 | 缺 plan_control 字段 |
| ctx% 色彩阈值（4 档：绿/黄/橙/红） | ⚠ | 只有 3 档（绿/黄/红），缺橙色 75-90% |
| plan_control Topbar 标记 | ✗ | 完全缺失 |
| 状态符号系统（✓✗⏸▸▾⚠⏳🔒） | ⚠ | 部分使用，▾/⏳/🔒 未用 |
| Statusbar 模式切换动画 | ✗ | 无渐变动画 |
| Statusbar 闪烁提示（Run/Test/Submit 完成） | ✗ | 完全缺失 |

### §3 模式系统

| 功能点 | 状态 | 说明 |
|-------|------|------|
| INSERT / NORMAL 双模式 | ⚠ | 有切换，但 INSERT 用 input() 无实时编辑 |
| plan_control 三档（none/locked/editable） | ✗ | state 有 plan_control 字段但无逻辑 |
| `/` slash 命令 | ✓ | 已实现 |
| `@` 文件引用前缀 | ✗ | **完全缺失** |
| `!` bash 前缀 | ✗ | **完全缺失** |
| `#` memo 前缀 | ✗ | **完全缺失** |
| NORMAL: jk 移动 | ✓ | 已实现 |
| NORMAL: gg/G 顶底 | ✗ | 缺失 |
| NORMAL: Ctrl+D/U 半屏 | ✗ | 缺失 |
| NORMAL: Enter/o 展开 | ⚠ | 有 Enter/o，但展开内容不对 |
| NORMAL: c/Esc 折叠 | ✗ | 缺 c 键折叠 |
| NORMAL: zo/zc/za | ✗ | 缺失 |
| NORMAL: E 跳错误 | ✗ | cmd_error 有但无键位绑定 |
| NORMAL: W 跳警告 | ✗ | 缺失 |
| NORMAL: T 打开 trace | ✗ | 缺失 |
| NORMAL: /pattern 搜索 | ✗ | 缺失 |
| NORMAL: n/N 跳转 | ✗ | 缺失 |
| NORMAL: ? cheat-sheet | ✗ | 缺失 |
| ex 命令（:write :diff :q 等） | ✗ | 缺失 |

### §5 命令补全 UI

| 功能点 | 状态 | 说明 |
|-------|------|------|
| 输入 / 弹出下拉 | ✗ | CommandCompleter 是死代码 |
| 模糊匹配 + score 排序 | ⚠ | 算法存在但未接入 |
| 上下文不可用命令标记（删除线） | ⚠ | 逻辑存在但未渲染 |
| 参数提示块 | ⚠ | 部分存在 |
| Levenshtein 拼写纠错 | ✗ | 缺失 |
| @ 文件补全 | ✗ | 缺失 |
| ! bash 历史补全 | ✗ | 缺失 |
| 高亮规则（5 种颜色） | ✗ | 缺失 |

### §13 Run 期 Waterfall

| 功能点 | 状态 | 说明 |
|-------|------|------|
| 13 种 OP 类型 | ⚠ | cmd_run 只造了 6 种简单 OP |
| 折叠态格式 | ⚠ | 格式不完全符合（缺耗时对齐） |
| 展开态树状结构 | ✗ | **扁平 key:value，非树状** |
| prompt_rendered 展开 | ✗ | 无 layers 树 |
| knowledge_retrieval 展开 | ✗ | 无 hits 列表 |
| skill_call 展开（含 sub_ops） | ✗ | 无嵌套 sub_ops |
| tool_call 展开 | ✗ | 无 request/response section |
| mcp_call 展开 | ✗ | 无完整 section |
| permission_decision 展开 | ✗ | 缺失 |
| tdc_decision 展开 | ✗ | 缺失 |
| file_write 展开（含 preview） | ✗ | 缺失 |
| user_interaction 展开 | ✗ | 缺失 |
| Plan 审阅块（locked/editable） | ✗ | 缺失 |
| 多轮 prompt（turn N） | ✗ | 缺失 |
| 等待用户输入（⏸ OP） | ⚠ | approval 有但格式不符 |
| 错误定位（E/W 键 + 展开诊断） | ✗ | 缺失 |
| 中断流程（Ctrl+C 选项） | ✗ | 缺失 |
| 完成信号（Bell/OSC9/闪烁） | ✗ | 缺失 |

### 命令实现情况

| 命令 | 状态 | 说明 |
|------|------|------|
| /login /logout /register | ✓ | 已实现 |
| /usage /quota /cost | ✓ | 已实现 |
| /new /open | ✓ | 已实现 |
| /doctor | ✓ | 已实现（但格式可改进） |
| /edit | ✓ | 已实现 |
| /skill /tool /prompt | ✓ | 已实现 |
| /mcp 命令族 | ✓ | 已实现 |
| /run | ⚠ | OP 生成不符合规范 |
| /test | ✓ | 已实现 |
| /build | ✓ | 已实现 |
| /submit | ✓ | 已实现 |
| /review | ✓ | 已实现 |
| /diff | ✓ | 已实现 |
| /resume | ✓ | 已实现 |
| /ide | ✓ | 已实现 |
| /status | ✓ | 已实现 |
| /help | ✓ | 已实现 |
| /context /artifacts /compact /fork /export /copy /rewind | ✓ | 已实现 |
| **/plan** | ✗ | **缺失**（plan_control 切档） |
| **/approve /reject** | ✗ | **缺失**（plan 审阅） |
| **/env set** | ✗ | **缺失**（环境变量） |
| **/init** | ✗ | **缺失**（补齐文件） |
| **/skip** | ✗ | **缺失**（跳过 user_interaction） |
| **/offline /retry** | ✗ | **缺失** |
| **/agent page /version** | ✗ | **缺失** |
| /clear /exit /quit | ⚠ | /clear /exit 有，/quit 缺 |

---

## 实现策略决策

### 决策 1：修改 devkit_v04.py 而非全新工程
**理由**: 现有 30+ 命令处理器（login/new/open/doctor/mcp/submit 等）基本正确，可复用。
只需重构核心架构层（输入循环 + Waterfall + 补全）。

### 决策 2：核心架构必须重写的部分
1. **行编辑器**: 用 readchar 实现逐字符输入，替换 INSERT 模式的 `input()`
2. **Waterfall 数据模型**: 从扁平 dict 改为支持嵌套 section 的结构化 OP
3. **Waterfall 渲染**: 实现 ├─ │ └─ 树状渲染
4. **前缀分发**: dispatch 增加 @ ! # 处理
5. **补全集成**: 把 CommandCompleter 接入行编辑器

### 决策 3：测试策略（无 TTY 约束）
readchar 需要 TTY，交互测试困难。采用：
- 把渲染/逻辑抽成**纯函数**（输入数据 → 输出字符串）
- 写 headless 测试harness 直接调用纯函数并断言
- 提供录制式 key 序列模拟器测试行编辑器

### 决策 4：优先级
- **P0（先做）**: Waterfall 树状渲染 + @ ! # 前缀 + 行编辑器
- **P1**: 命令补全下拉 + plan_control + 模式键位
- **P2**: 闪烁动画 + 错误定位 + 中断恢复
- **P3**: 剩余命令补全

---

## 错误日志

| 错误 | 尝试 | 解决 |
|------|------|------|
| readchar 模块未安装（系统 python） | 1 | 发现项目有 venv，用 ./venv/bin/python |
