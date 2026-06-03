# DevKit 产品交互设计

版本：v0.4
日期：2026-05-31
状态：心智模型重构版 · 对齐 Claude Code / Codex / Vim 体验范式

> 本文是 DevKit 终端产品的**唯一交互规范**。新增主流程阶段、新页面级模块、新云端协作 / 发布 / 分发 / 存储生命周期 / 身份分层能力，需先单独确认再写入本文。

---

## 0. 本版相对 v0.3 的根本变化

| 维度 | v0.3 | v0.4 |
|---|---|---|
| 心智模型 | 页面化（欢迎页/项目页/session 页） | **REPL 单输入流 + 状态条**（学 Claude Code） |
| 模式系统 | EDIT / NAV 双模式 | **INSERT / NORMAL 双模式**（学 Vim） |
| 选择器 | `Choose: 1/2/3/4` 数字菜单 | 方向键 / `j k` + Enter，数字键作快捷 |
| AI 辅助 | 单一档位 + "高风险确认" | **完全取消 AI 辅助**：DevKit 仅提供工程化骨架与运行/测试/提交工具链；agent.yaml / skill / tool / prompt 全部由开发者手动编辑 |
| 计划控制 | 隐式 | **`plan_control` 三档**：`none` / `locked` / `editable`，决定 `/run` 是否先产出执行计划、是否允许开发者改 |
| `/run` 输入 | 单次 prompt | **多轮 prompt 对话**，run 不结束时可在同一 session 内继续追加输入 |
| 命令前缀 | `/cmd`，单一 | `/cmd` + INSERT 模式下 `@file` `!bash` `#memo`，NORMAL 模式下 `:` 进入 ex 命令（保留） |
| `/update` | 独立命令 | **合并入 `/submit`**，由 `--bump` / `--version` 处理 |
| 中断语义 | `Ctrl+C` / `/exit` 并列 | `Esc` 清空 / `Esc Esc` 倒回 / `Ctrl+C` 一次中断 + 二次退出 / `Ctrl+D` 空输入退出 |
| 启动方式 | `trismind` → 欢迎 → 选项目 | `trismind` 自动识别 cwd / `--resume` / `<name>` 直达 |
| 完成提示 | 无 | Bell + 终端徽章 |
| 长任务恢复 | 无 | `/resume`（必备核心命令） |
| 命令补全 UI | 仅"高亮 / 不高亮" | **fzf 风内联下拉 + 描述 + 模糊匹配 + 参数提示** |
| Waterfall 键位 | 部分待定 | 全部定死，**避开瀑布流原型的 `:` 命令前缀** |
| `/configure` | 与 `/init` 概念重叠 | 删除，编辑改用 `/edit <file>`，检查归 `/doctor` |

---

## 1. 设计哲学

### 1.1 三句话总纲

1. **没有"页面"，只有一个永恒的输入框 + 一个永驻的状态条 + 一个滚动的消息流**。所有"欢迎页 / 项目主页"在 v0.4 里都退化成一次性 banner。
2. **命令按上下文解释**，不按页面归属。同一个 `/status`，在不同上下文输出不同内容；不可用命令在补全里被划掉，回车给出原因 + 建议。
3. **一切高风险动作显式化、可视化、可审计**。Agent 调用工具、跨网络、写入产物都要有 approval 拦截 + Waterfall 留痕。这是 PRD2 权限治理在交互层的着陆点。

### 1.2 借鉴谱系

| 借鉴源 | 拿走的 |
|---|---|
| **Claude Code** | REPL 心智、`/` 补全 + 模糊匹配、`Esc Esc` 倒回、`Ctrl+C` 二次退出、Bell、状态条永驻、`/resume`、错误带 next-step、$EDITOR 编辑长文、Run 中多轮追加 prompt |
| **Codex CLI** | Approval 拦截、Waterfall trace 流、对话内 diff 实时显示、计划（plan）的可见性 |
| **Vim** | 模态编辑、`jk` 移动、`/` 搜索、`o`/`c` 展开折叠、状态条永驻 |
| **lazygit / gh dash** | `?` 显示当前可用快捷键、面板内部 jk 浏览、上下文面板焦点切换 |

### 1.3 不做（v0.4 明确边界）

- 不做独立打包步骤、独立项目库链接步骤、`check` 流程
- `submit` 不强制 `test` 通过
- 不做 skill 发布 / 市场
- 不做 workspace 超时 / 自动清理 / 存储生命周期提示
- 不做多人协作、身份分层、反馈复现
- 不做页面化配置中心（`/configure` 删除）
- **不做任何 AI 辅助开发能力**（不做 AI 改文件、不做 AI 提案、不做 AI 修复测试、不做 `/ai` 命令）。DevKit 只提供 Agent 工程骨架、运行、测试、提交、查 trace、改 mcp/auth 等纯工具能力，所有 agent.yaml / skill / tool / prompt 内容由开发者直接编辑或用 `$EDITOR` / IDE 编辑

---

## 2. 心智模型与界面骨架

### 2.1 三区布局（永久成立）

```text
┌─────────────────────────────────────────────────────────────────────┐
│ TrisMind DevKit · market-research-agent · sess_042 · ws_008(append) │  ← Topbar (固定)
│ Online · dev@example.com · IDE: VSCode · ctx 41% · $0.12 · plan:locked│
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   [09:42:00] ✓ session_start  project=market-research-agent          │
│   [09:42:00] ✓ prompt_rendered  scope=agent layers=7                 │  ← Stream (滚动)
│   [09:42:00] ▸ knowledge_retrieval  top_k=8 hits=6                   │
│   [09:42:01] ✗ mcp.github.create_issue  CONNECTION_REQUIRED          │
│   [09:42:01] ⏸ user_interaction  Allow GitHub auth? [y/n]            │
│                                                                      │
├─────────────────────────────────────────────────────────────────────┤
│ -- INSERT --                                                         │  ← Statusbar
│ devkit ▸                                                       _    │  ← Inputbar
└─────────────────────────────────────────────────────────────────────┘
```

| 区域 | 永久内容 | 例外 |
|---|---|---|
| **Topbar** | 项目 / session / workspace + 在线状态 / 账号 / IDE / context% / cost / plan_control 档位 | 第一次启动且未识别到项目时仅显示账号与版本 |
| **Stream** | 时间戳 + 状态符号 + OP 名 + summary，可展开为 Waterfall 详情 | 启动 banner 一次性显示，滚走不回 |
| **Statusbar** | 当前模式（INSERT / NORMAL）+ 当前 plan_control 档位 + 当前可用键位摘要 | — |
| **Inputbar** | `devkit ▸` 提示符 + 实时高亮 + 内联补全下拉 | 命令运行中变 `devkit ⏳`，可 `Ctrl+C` 中断；Run 进行中可继续输入追加 prompt（多轮对话） |

**Topbar 字段动态更新规则**：

| 字段 | 更新频率 | 触发条件 | 色彩规则 |
|---|---|---|---|
| 项目名 | 静态 | 仅在 `/new` `/open` 时变化 | 白色 |
| session | 静态 | 仅在 `/run` 新建或 `/resume` 时变化 | 白色 |
| workspace | 静态 | 仅在 `/run --workspace` 时变化 | 白色，mode 用括号标注 `(append)` / `(write)` |
| 在线状态 | 实时 | 网络状态变化时立即更新 | `Online` 绿 / `Offline` 红 |
| 账号 | 静态 | 仅在 `/login` `/logout` 时变化 | 白色 |
| IDE | 静态 | 仅在 `/ide` 连接/断开时变化 | `VSCode ✓` 青 / `not connected` 灰 |
| ctx% | 延迟 | 每次 OP 结束后更新（不实时） | <50% 绿 / 50-75% 黄 / >75% 红 |
| cost | 延迟 | 每次 OP 结束后累加（不实时） | 白色，session 级累计 |
| plan_control | 静态 | 仅在 `/plan` 切档或 `/run --plan` 时变化 | `none` 灰 / `locked` 蓝 / `editable` 黄 |

**ctx% 色彩阈值**（精确定义）：

```text
ctx ≤ 50%    →  绿 (#34d399)   正常
50% < ctx ≤ 75%  →  黄 (#fbbf24)   接近上限，建议 /compact
75% < ctx ≤ 90%  →  橙 (#fb923c)   即将触发自动压缩
ctx > 90%    →  红 (#f87171)   自动压缩已触发或即将 OOM
```

**Statusbar 模式切换动画**：

```text
INSERT → NORMAL (按 Esc)：
  [frame 1, 0ms]    -- INSERT --              (绿底白字)
  [frame 2, 50ms]   -- INSERT -- → NORMAL     (绿→蓝渐变)
  [frame 3, 100ms]  -- NORMAL --              (蓝底白字)

NORMAL → INSERT (按 i)：
  [frame 1, 0ms]    -- NORMAL --              (蓝底白字)
  [frame 2, 50ms]   -- NORMAL -- → INSERT     (蓝→绿渐变)
  [frame 3, 100ms]  -- INSERT --              (绿底白字)

渐变实现：终端不支持真渐变，用 3 帧离散色阶模拟
```

**Statusbar 闪烁提示**（临时状态）：

```text
Run 完成（成功）：
  [0-1000ms]   RUN OK · 18s · 3 artifacts    (绿底白字，覆盖整个 Statusbar)
  [1000ms]     恢复到 -- INSERT --

Run 完成（失败）：
  [0-2000ms]   RUN FAILED · 12s · 2 errors   (红底白字)
  [2000ms]     恢复到 -- INSERT --

Test 完成：
  [0-1000ms]   TEST OK · 3/3 passed          (绿底白字)
  [1000ms]     恢复到 -- INSERT --

Submit 完成：
  [0-1500ms]   SUBMITTED · v0.1.1 · rev_318  (青底白字)
  [1500ms]     恢复到 -- INSERT --
```

### 2.2 状态符号系统

Stream 与 Waterfall 共用同一套：

| 符号 | 含义 |
|---|---|
| `✓` | 成功 |
| `✗` | 失败 |
| `⏸` | 等待用户输入 |
| `▸` | 进行中 / 可展开 |
| `▾` | 已展开 |
| `⚠` | 警告（未失败，但需注意） |
| `⏳` | 长时阻塞中（>2s） |
| `🔒` | 权限拦截，需 approval |

> v0.3 文档与 P05 原型混用了 emoji（🚀 🧠 📚 🧩 🔎 🌐 ✍️ 📏…），视觉过载且与 Vim/CC 风格冲突。**v0.4 仅保留上表 8 个状态符号**，工具类型用文字（`tool` / `mcp` / `skill` / `auth` / `tdc`）作前缀标签。

---

## 3. 模式系统（核心）

### 3.1 双模式表（编辑模式）

| 模式 | 进入 | 离开 | 用途 | Statusbar |
|---|---|---|---|---|
| **INSERT** | `i` / `a` / 直接打字（默认） | `Esc` | 写 prompt、`/cmd`、`@file`、`!bash`、`#memo` | `-- INSERT --`（绿） |
| **NORMAL** | `Esc` | `i` / `a` | 浏览 Stream、`jk` 移动、`Enter` 展开、`/` 搜索、`E` 跳错误、`T` 打 trace | `-- NORMAL --`（蓝） |

> v0.4 取消了 v0.3 的"PLAN 只读浏览模式"。它原本是为 AI 只读规划设计的，AI 辅助功能取消后该模式失去存在意义。`/run` 自身的执行计划交互改由独立的 `plan_control` 档位控制（见 §3.2）。

### 3.2 plan_control 三档（Agent 执行计划控制）

`/run` 启动 Agent 时，是否先产出可见的执行计划、计划是否允许开发者改动，由 `plan_control` 控制。它是 **Agent 行为约束**，不是编辑模式。

| 档位 | 含义 | 适用场景 | Topbar 标记 |
|---|---|---|---|
| **`none`** | 无计划。Agent 收到 prompt 直接执行，Waterfall 即时出 OP | 快速 prompt、单步任务、本地试跑 | `plan:none`（灰） |
| **`locked`** | 不可编辑计划。Agent 先产出 plan 摘要 → Stream 中以只读块呈现 → 自动进入执行；plan 仅供查看 | 复杂任务的可观测性、demo、审计场景 | `plan:locked`（蓝） |
| **`editable`** | 可编辑计划。Agent 先产出 plan → 暂停等开发者审阅 / 编辑 / 删步 / 加步 → `/approve` 后才执行 | 复杂任务的严格可控、首次跑陌生 Agent、生产前验证 | `plan:editable`（黄） |

切换方式：

```text
/plan none                     当前 session 之后所有 /run 都不带 plan
/plan locked                   只读 plan
/plan editable                 可编辑 plan
/plan                          显示当前档位与刚才的 plan（若有）
/run --plan editable           本次 run 临时用 editable
/run --plan none               本次 run 临时关闭 plan
```

- 默认档位：项目首次创建为 `locked`（既保可观测又不拖慢节奏）
- 项目级默认值写入 `.trismind/config.toml` 的 `[run] plan_control = "locked"`
- editable 档位的交互详见 §13.2 Plan 审阅块

### 3.3 INSERT 模式的前缀符号

| 前缀 | 含义 | 示例 |
|---|---|---|
| `/` | DevKit slash 命令 | `/run`、`/submit --bump patch` |
| `@` | 引用文件路径（在 prompt 中插入文件内容引用，供 Agent 运行时读） | `/run @workspace/input/brief.pdf 帮我整理` |
| `!` | 一次性 bash | `! pwd`、`! git status` |
| `#` | 写入 session memo（追加到当前 session 备注，供后续 Agent 运行时读） | `# 这次重点是修引用覆盖率` |
| 普通文本 | **Run 进行中**：作为新一轮 prompt 追加到当前 session（多轮对话）；**Run 未进行**：提示用户先 `/run` 或显式命令 | `加一栏定价对比`（在 run 进行中） |

> v0.4 取消 AI 辅助后，INSERT 模式的纯文本不再"默认送给 AI"。它只在 `/run` 正在进行（即 Agent 正在执行当前 session）时被解释为多轮追加 prompt；否则提示用户使用具体命令。

### 3.4 NORMAL 模式键位（Vim 子集）

```text
基本移动        j / k          下/上一项
                gg / G          顶部 / 底部
                Ctrl+D / Ctrl+U 半屏
展开折叠        Enter / o       展开当前 OP
                c / Esc         折叠
                zo / zc         展开/折叠当前 step 全部 OP
                za              递归展开/折叠
跳转            E               下一个错误（error）
                W               下一个警告（warn）
                T               打开当前 OP 的 trace 文件
                Tab / Shift+Tab section 间切换
搜索            /pattern        在 Stream 中搜索（Vim 习惯）
                n / N           下/上一个匹配
ex 命令         :write trace.json   导出当前 trace
                :diff            打开本次 run 的文件 diff
                :q                 退出当前 NORMAL（回到 INSERT）
帮助            ?                 显示当前模式的全部键位 cheat-sheet
```

> NORMAL 模式 `:` 进入 ex 命令，与 INSERT 的 `/` slash 不冲突。瀑布流原型 P05 的 `:open-trace` `:next-error` `:answer` 在 v0.4 里被吸收为 `T` / `E` / 在 `⏸` 状态下直接 `y/n` 回答。

---

## 4. 启动方式

### 4.1 入口命令矩阵

| 命令 | 行为 |
|---|---|
| `trismind` | 当前目录有 `agent.yaml` → 直接进入项目；否则显示 banner + 命令提示 |
| `trismind <name>` | 直接打开命名项目（最近列表 / 云端） |
| `trismind --resume` | 恢复最近一个 session（**核心命令**） |
| `trismind --resume sess_042` | 恢复指定 session |
| `trismind run "<prompt>"` | 一行式 Agent 调用，不进入 TUI（脚本 / CI 友好） |
| `trismind doctor` | 不进入 TUI，直接环境诊断后退出 |
| `trismind --offline` | 强制离线启动 |
| `trismind --version` | 显示版本，退出 |

### 4.2 首次启动（onboarding）

仅第一次启动时显示一次（落盘标记 `~/.trismind/onboarded`），之后不再出现：

```text
TrisMind DevKit v0.5.1

DevKit 是 TrisMind Agent Store 的本地开发台。三个核心概念：

  Agent     一个可被调用的智能体，定义于 agent.yaml
  Session   一次连续对话的上下文（可恢复）
  Workspace 一次运行的产物目录（可追加或重写）

下一步：
  /login              连接到开发者中心
  /new                新建 Agent 项目
  trismind --help     查看完整命令

跳过本次提示并继续：[Enter]
```

### 4.3 后续启动 banner（一次性）

```text
TrisMind DevKit v0.5.1   dev@example.com · Online · IDE: VSCode

✓ Detected project: market-research-agent (./agent.yaml)
  Session: sess_042 (last active 2h ago, ctx 41%)
  Workspace: ws_008 (12 artifacts)

  /resume        Continue last session
  /run           Start a new run
  /status        Show project state
  ?              Show all commands
```

未在项目目录：

```text
TrisMind DevKit v0.5.1   dev@example.com · Online

  /new           Create a new Agent project
  /open          Pick from recent or cloud projects
  /search        Search agents / sessions / artifacts
  ?              Show all commands
```

> Banner 被首次输入回车后即滚走，永不再返回。

---

## 5. 命令补全 UI

### 5.1 触发与下拉

输入 `/` 立即弹出下拉，根据当前上下文过滤。

**基本布局**：

```text
devkit ▸ /su
        ┌────────────────────────────────────────────────────┐
        │ /submit         Submit current project             │ ◀ 高亮（绿底白字）
        │ /submit --bump  Submit with version bump (patch...)│
        │ /search         Search across project              │
        │ /usage          Show quota and usage               │
        └────────────────────────────────────────────────────┘
        ↑ 宽度：min(60 chars, 终端宽度-10)
        ↑ 高度：max 8 行，超出滚动（显示 ↓ 指示符）
```

**模糊匹配算法**（fuzzy score 排序）：

```text
devkit ▸ /sb
        ┌────────────────────────────────────────────────────┐
        │ /submit         Submit current project      [100]  │ ◀ 完全匹配首字母
        │ /submit --bump  Submit with version bump     [95]  │
        │ /describe       Describe agent metadata      [60]  │ ◀ 's' 'b' 在单词内
        │ /subscribe      Subscribe to notifications   [55]  │
        └────────────────────────────────────────────────────┘
        
  匹配规则（按优先级）：
  1. 连续字符匹配（/submit 的 su）→ score 100
  2. 单词首字母匹配（/submit --bump 的 s b）→ score 95
  3. 字符在单词内（/describe 的 s b）→ score 60
  4. 字符分散（/subscribe 的 s b）→ score 55
```

**上下文不可用的命令**（灰色 + 删除线 + 原因）：

```text
devkit ▸ /su
        ┌────────────────────────────────────────────────────┐
        │ /submit         Submit current project             │ ◀ 可用（绿）
        │ /submit --bump  Submit with version bump (patch...)│
        │ /submit --ai    Submit with AI review   (offline)  │ ◀ 不可用（灰 + 删除线）
        │ /usage          Show quota and usage     (offline) │
        └────────────────────────────────────────────────────┘
```

**参数提示**（空格触发）：

```text
devkit ▸ /submit 
        ┌────────────────────────────────────────────────────┐
        │ /submit [options]                                  │
        │                                                    │
        │ Options:                                           │
        │   --bump <level>    patch | minor | major          │
        │   --version <v>     explicit version (e.g. 0.2.0)  │
        │   --note <text>     release note (or press 'e')    │
        │                                                    │
        │ Examples:                                          │
        │   /submit --bump patch                             │
        │   /submit --version 1.0.0 --note "Initial release"│
        └────────────────────────────────────────────────────┘
        
  继续输入 → 实时过滤参数：
  devkit ▸ /submit --b
          ┌──────────────────────────────────────────┐
          │ --bump <level>   patch | minor | major   │ ◀ 高亮
          └──────────────────────────────────────────┘
```

**`@` 文件补全**（路径解析）：

```text
devkit ▸ /run @work
        ┌────────────────────────────────────────────────────┐
        │ @workspace/input/brief.pdf          2.1 MB  (cwd)  │ ◀ 高亮
        │ @workspace/output/report.md         8.4 KB  (cwd)  │
        │ @agent.yaml                         1.2 KB  (cwd)  │
        │ ──────────────────────────────────────────────────│
        │ Recently edited:                                   │
        │ @skills/research_planner.skill.yaml  (2h ago)      │
        │ @tools/web_search.tool.yaml          (5h ago)      │
        └────────────────────────────────────────────────────┘
        
  路径解析规则：
  - 相对路径：从 cwd 开始
  - 绝对路径：从项目根开始
  - ~ 开头：从用户 home 开始
  - 最近编辑：按时间倒序，最多显示 5 个
```

**`!` bash 历史补全**：

```text
devkit ▸ ! git
        ┌────────────────────────────────────────────────────┐
        │ ! git status                         (5 min ago)   │ ◀ 高亮
        │ ! git diff                           (12 min ago)  │
        │ ! git log --oneline -10              (1 hour ago)  │
        │ ! git commit -m "fix: ..."           (2 hours ago) │
        └────────────────────────────────────────────────────┘
        
  来源：~/.bash_history 或 ~/.zsh_history
  过滤：仅显示以输入开头的命令
  去重：相同命令只显示最近一次
```

**键位**：
- `↑↓` / `j k`：下拉内移动
- `Enter` / `Tab`：确认选中项
- `Esc`：关闭下拉
- `Ctrl+N` / `Ctrl+P`：下/上（Emacs 风格）

### 5.2 不存在的命令

**实时提示**（Levenshtein 距离 ≤ 2）：

```text
devkit ▸ /sumbit
        ┌────────────────────────────────────────────────────┐
        │ ✗ Unknown command: /sumbit                         │
        │   Did you mean:  /submit                           │  ◀ Levenshtein=1
        │   Press Tab to accept, Esc to dismiss              │
        └────────────────────────────────────────────────────┘
```

**回车未接受建议时**：

```text
✗ Unknown command: /sumbit
  Did you mean: /submit?  (run `?` to list all)
```

**无建议时**（Levenshtein > 2）：

```text
devkit ▸ /xyz
        ┌────────────────────────────────────────────────────┐
        │ ✗ Unknown command: /xyz                            │
        │   No suggestions found.                            │
        │   Press ? to list all commands                     │
        └────────────────────────────────────────────────────┘
```

### 5.3 高亮规则

| 状态 | 颜色 | 触发 | 示例 |
|---|---|---|---|
| 有效命令 | 绿 (#34d399) | 当前上下文可用 | `/submit` 在线时 |
| 上下文不可用 | 黄 (#fbbf24) + 删除线 + 原因 | 命令存在但缺前置 | `/submit (offline)` |
| 不存在 | 红 (#f87171) | 不在命令表中 | `/sumbit` |
| 普通 prompt | 默认 (#e5e7eb) | 不以 `/ @ ! #` 开头 | `帮我分析...` |
| 参数名 | 青 (#22d3ee) | `--` 开头 | `--bump` |
| 参数值 | 灰 (#94a3b8) | 参数后 | `patch` |

**色彩回退**（终端不支持 truecolor）：
- 绿 → ANSI 2 (green)
- 黄 → ANSI 3 (yellow)
- 红 → ANSI 1 (red)
- 青 → ANSI 6 (cyan)
- 灰 → ANSI 8 (bright black)

---

## 6. 在线 / 离线

### 6.1 模式判定

启动时按序判定：
1. 显式 `--offline` → 离线
2. 本地有有效 token + 网络可达 SaaS → 在线
3. 网络不可达或 token 失效 → 离线 + 显示原因

### 6.2 能力矩阵

| 能力 | 在线 | 离线 |
|---|---|---|
| `/login` `/register` `/logout` | ✓ | ✗（提示需网络） |
| `/new` `/open` 本地项目 | ✓ | ✓ |
| `/open` 云端项目（下载） | ✓ | ✗ |
| `/build` `/run` `/test`（本地） | ✓ | ✓ |
| `/run` 调用云端鉴权 MCP | ✓ | ✗ |
| `/submit` `/review` | ✓ | ✗ |
| `/usage` `/quota` 实时 | ✓ | 显示最后一次缓存 + 时间 |
| `/upgrade` 检查 | ✓ | 仅显示本地版本 |
| `/mcp auth` | ✓ | ✗ |

### 6.3 Topbar 在离线下的视觉

```text
TrisMind DevKit · market-research-agent · sess_042 · ws_008
Offline · last sync 2h ago · IDE: VSCode · ctx 41%
```

`Offline` 文字红 / 橙色高亮（不闪烁，永驻）。在补全下拉中，需在线的命令灰色 + 划线 + 标注 `(needs online)`。

---

## 7. 登录与注册

### 7.1 触发

- 启动时 banner 出现 `/login` 提示
- 任何上下文输入 `/login` / `/register` / `/logout`

### 7.2 流程

```text
devkit ▸ /login

▸ Opening Developer Center login page in browser...
  http://localhost:53127/login?state=...
  
▸ Waiting for browser authentication... (Ctrl+C to cancel)

✓ Login successful
  Account: dev@example.com
  Mode: Online
```

`/register` 同流程，注册成功后 SaaS 页提示是否立即登录；终端 3s 内未收到回调则继续等待登录回调。

### 7.3 安全约束

- token 不打印到终端
- 浏览器回调使用本地 loopback HTTP server + state nonce + PKCE，不在 URL 携带 token
- 本地 token 用 OS keychain（macOS Keychain / Windows Credential Manager / Secret Service）；keychain 不可用则降级到 0600 加密文件
- token 接近过期时静默刷新；刷新失败提示重新登录，**不在长任务运行中弹出**（缓存到当前 run 结束）

---

## 8. 项目入口

### 8.1 `/new`

```text
devkit ▸ /new

Project name ▸ market-research-agent
Project path ▸ /Users/dev/projects/market-research-agent

⚠ Directory exists and is not empty.

> ● Initialize only missing files
  ○ Use existing as-is (no writes)
  ○ Overwrite DevKit files (will list before write)
  ○ Cancel

  ↑↓/jk move    Enter confirm    Esc cancel    1-4 quick
```

选 "Initialize only missing files" 后输出写入清单：

```text
Will write:
  + agent.yaml
  + .trismind/config.toml
  + test/cases/
  + workspace/

Continue? [Y/n]
```

### 8.2 `/open`

```text
devkit ▸ /open

Recent projects (8)
> ● market-research-agent       local      /Users/dev/projects/market-research-agent
  ● code-review-agent           cloud      not downloaded
  ○ old-demo-agent              missing    /Users/dev/old-demo-agent (弱化)
  ──
  ▸ Type to filter or paste path

  Enter open    /  search    Esc cancel
```

| 状态 | 行为 |
|---|---|
| `local` | Enter 直接进入 |
| `cloud` | Enter 询问下载路径，下载后进入 |
| `missing` | Enter 提示路径不存在，询问是否从最近列表移除 |

### 8.3 `/delete`

```text
devkit ▸ /delete market-research-agent

⚠ Delete: market-research-agent

> ● Remove from recent list only      (safe)
  ○ Delete local files                 (irreversible)
  ○ Delete cloud project               (requires confirmation)
  ○ Cancel
```

- 本地文件：二次输入完整路径才执行
- 云端：二次输入项目名才执行
- 移除最近：单击 Enter 即可

---

## 9. 项目上下文与 init / doctor / edit

### 9.1 三个命令各司其职

| 命令 | 作用 | 写盘 |
|---|---|---|
| `/init` | 创建或补齐 DevKit 必需文件（`agent.yaml`、`.trismind/`、`test/`、`workspace/`） | ✓ |
| `/doctor` | 仅检查并报告问题，**不修改** | ✗ |
| `/edit <file>` | 在已连接 IDE 或 `$EDITOR` 中打开文件 | 由编辑器决定 |

> v0.3 的 `/configure` 删除：它的检查归 `/doctor`，编辑归 `/edit`。

### 9.2 `/doctor` 输出示例

```text
devkit ▸ /doctor

Project: market-research-agent
Path: /Users/dev/projects/market-research-agent

✓ agent.yaml exists and is valid
✓ .trismind/config.toml exists
⚠ test/cases/ is empty
✗ workspace/ is missing
✗ MCP github: auth not bound

Suggested:
  /init                         create missing dirs
  /mcp auth github              bind GitHub auth
  /edit test/cases/             添加 test case
```

---

## 10. 开发：手动编辑（DevKit 不提供 AI 辅助）

> **v0.4 完全取消 AI 辅助开发能力**。DevKit 只提供工程脚手架、运行、测试、提交等工具能力。agent.yaml、skill、tool、prompt、knowledge、test case 等所有内容由开发者直接编辑或借助 `$EDITOR` / IDE 完成。

### 10.1 编辑入口

```text
/edit                      # 打开项目根目录（已连 IDE 时在 IDE 中打开，否则 $EDITOR）
/edit agent.yaml           # 编辑指定文件
/edit prompts/system.md
/edit skills/research_planner.skill.yaml
/edit tools/web_search.tool.yaml
```

### 10.2 IDE 连接

```text
/ide                       # 列出可连接 IDE
/ide vscode                # 显式连接 VSCode
/ide cursor                # 显式连接 Cursor
/ide status                # 当前连接状态
```

连接后 `/edit <file>` 会在 IDE 中打开并跳到光标位置；未连接时退回 `$EDITOR`（默认 vim，可通过环境变量 `EDITOR=` 覆盖）。

### 10.3 资源骨架生成（仅模板，不含 AI）

`/skill new <name>` / `/tool new <name>` / `/prompt new <name>` 用**内置模板**生成骨架文件（YAML schema 占位 + 文档片段），不调用任何模型。生成后开发者用 `/edit` 完成具体逻辑。

### 10.4 关于"AI"的话术

DevKit 不再回应任何自然语言 prompt。INSERT 模式下：

- **Run 进行中**：纯文本被解释为"追加给当前 session 的下一轮 prompt"（多轮对话，详见 §13.3）
- **Run 未进行**：DevKit 报错并给出 Suggested（提示用 `/run` 启动、`/edit` 编辑或 `/help` 查看命令）

---

## 11. Skill / Tool / Prompt 本地管理

```text
/skill list
/skill new <name>
/skill import <path>
/skill validate [<name>]
/skill remove <name>

/tool list
/tool new <name>
/tool validate [<name>]
/tool remove <name>

/prompt list
/prompt edit <name>            # 等价 /edit prompts/<name>.md
/prompt render-preview <name>  # 用当前 mock 变量预览渲染结果
```

### 11.1 导入冲突

```text
devkit ▸ /skill import ./external/source_cleaner.py

⚠ Skill "source_cleaner" already exists.

> ● Rename imported as source_cleaner_v2
  ○ Replace local skill                 (irreversible, see /rewind)
  ○ Keep both with timestamp suffix
  ○ Cancel
```

---

## 12. Build / Run / Session / Workspace

### 12.1 默认沿用上次（核心）

`/run` 不带参时：
1. 沿用当前 session（如有）+ 其关联 workspace + 上次 mode + 项目默认 `plan_control`
2. 没有当前 session → 启动 picker
3. session 关联的 workspace 缺失 → 提示新建并保留 session 上下文

```text
devkit ▸ /run

▸ Resuming sess_042 + ws_008 (append) + plan:locked.  Last run 2h ago.
  Continue? [Y/n/c]      ← y 继续 / n 切换 / c 取消
```

### 12.2 显式切换

```text
/run "<prompt>"                 # 直接带首轮 prompt 启动
/run --new                      # 新 session + 新 workspace
/run --session new              # 新 session，复用当前 workspace
/run --workspace new            # 当前 session，新 workspace
/run --session sess_042 --workspace ws_008 --workspace-mode append
/run --plan editable            # 本次 run 临时用可编辑 plan
/run --plan none                # 本次 run 临时关闭 plan
/run --plan locked              # 本次 run 临时用只读 plan
```

### 12.3 workspace picker

```text
Select workspace:

> ● ws_008      append   12 artifacts   2h ago
  ● ws_003      write    4 artifacts    yesterday
  + New workspace

  Tab    cycle mode (append ↔ write)
  Enter  confirm
```

模式说明：
- `append`：在历史版本上追加 / 生成新版本，旧产物保留
- `write`：覆盖写入，重新生成当前 workspace（需二次确认）

### 12.4 session picker

```text
Select session:

> ● sess_042   "修复引用覆盖率..."   ctx 41%   ws_008    succeeded   2h ago
  ● sess_017   "首次跑通..."         ctx 78%   missing   interrupted yesterday
  + New session

  Tab    show full last prompt
  /      filter
```

每行显示：id / 上次 prompt 摘要（首句 30 字）/ ctx% / workspace / 上次状态 / 最后活动。`ctx > 75%` 黄色提示，`ctx > 90%` 红色 + 提示 `/compact`。

### 12.5 Build

```text
/build                # 显式 build
/build --verbose
```

`/run` 自动触发必要的增量 build；上次 build 后无文件变化时跳过。

### 12.6 plan_control 档位

`plan_control` 决定 `/run` 启动 Agent 时**是否先产出执行计划、计划是否允许开发者编辑**。它是 Agent 行为约束，不是编辑模式。详细枚举见 §3.2。

```text
/plan                        # 显示当前档位 + 上一份 plan（若有）
/plan none                   # session 级切档：之后所有 /run 都不带 plan
/plan locked                 # session 级切档：只读 plan
/plan editable               # session 级切档：可编辑 plan
/run --plan <档位>           # 仅本次 /run 临时切档
```

档位优先级：`/run --plan` > `/plan` 设置 > `.trismind/config.toml` 项目默认 > 内置默认（`locked`）。

每次 `/run` 启动时，会在 Stream 中输出当前生效档位：

```text
[09:42:00.112] ✓ session_start
[09:42:00.158] ✓ plan_control      locked
```

`editable` 档位的 plan 审阅块在 §13.2 中描述。

---

## 13. Run 期 Waterfall

> 视觉风格：与 Stream 同色系，**不再使用瀑布流原型 P05 的暗紫渐变 + 大量 emoji**。改为 Vim/CC 同款的近黑底 + 单色高亮 + 文字标签。

### 13.1 OP 流（继承 P05 逻辑）

固定 OP 类型：

```text
session_start         prompt_rendered      knowledge_retrieval
skill_call            tool_call            mcp_call
auth_event            user_interaction     permission_decision
tdc_decision          file_write           workspace_snapshot
run_end
```

每个 OP 一行 summary，可展开为多 section 详情。

#### 折叠态（默认）

```text
[09:42:00.112] ✓ session_start                          7ms
[09:42:00.158] ✓ prompt_rendered    scope=agent layers=7  46ms
[09:42:00.347] ✓ knowledge_retrieval top_k=8 hits=6      189ms
[09:42:01.058] ✗ mcp_call           github.create_issue   58ms
               └─ CONNECTION_REQUIRED: github.default not bound
                  /mcp auth github
[09:42:01.099] ⏸ user_interaction   Allow GitHub auth?
               └─ [y] Allow once  [n] Deny  [a] Always for this run
```

#### 展开态（Enter / o 展开，c / Esc 折叠）

**prompt_rendered** 展开：

```text
[09:42:00.158] ▾ prompt_rendered    scope=agent layers=7  46ms
  ├─ layers
  │  ├─ system          prompts/system.md           1.2k tokens
  │  ├─ user            prompts/user.md + input     0.8k tokens
  │  ├─ knowledge       industry-overview (3 docs)  2.1k tokens
  │  ├─ skill_context   research_planner schema     0.4k tokens
  │  ├─ skill_context   table_composer schema       0.3k tokens
  │  ├─ tool_context    web_search schema           0.2k tokens
  │  └─ tool_context    url_fetcher schema          0.1k tokens
  ├─ total_tokens       5.1k
  ├─ cache_hit          system + knowledge (3.3k cached)
  └─ render_time        46ms
```

**knowledge_retrieval** 展开：

```text
[09:42:00.347] ▾ knowledge_retrieval top_k=8 hits=6      189ms
  ├─ query              "AI 编程助手 竞品 定位 定价"
  ├─ index              industry-overview (42 docs)
  ├─ hits (6)
  │  ├─ doc_001         score=0.89  "Cursor 是 IDE-native..."
  │  ├─ doc_008         score=0.84  "GitHub Copilot 生态..."
  │  ├─ doc_015         score=0.81  "Claude Code 终端 REPL..."
  │  ├─ doc_023         score=0.76  "定价对比：Cursor $20/mo..."
  │  ├─ doc_031         score=0.72  "亮点：Cursor multi-edit..."
  │  └─ doc_037         score=0.68  "链接：cursor.com..."
  ├─ filtered           2 docs (score < 0.65)
  └─ retrieval_time     189ms
```

**skill_call** 展开：

```text
[09:42:02.450] ▾ skill_call         research_planner      1.8s
  ├─ inputs
  │  ├─ industry        "AI 编程助手"
  │  ├─ keywords        ["Cursor", "Copilot", "Claude Code"]
  │  └─ knowledge_hits  [doc_001, doc_008, doc_015, ...]
  ├─ sub_ops (6)
  │  ├─ [09:42:02.520] ▸ tool.web_search    q="Cursor AI"      1.2s
  │  ├─ [09:42:03.740] ▸ tool.web_search    q="GitHub Copilot" 0.9s
  │  ├─ [09:42:04.650] ▸ tool.web_search    q="Claude Code"    1.1s
  │  ├─ [09:42:05.760] ▸ tool.url_fetcher   cursor.com         0.8s
  │  ├─ [09:42:06.580] ▸ tool.url_fetcher   github.com/...     0.6s
  │  └─ [09:42:07.190] ▸ tool.url_fetcher   anthropic.com/...  0.7s
  ├─ outputs
  │  ├─ items_collected 3
  │  ├─ dedup_applied   yes (merged 2 duplicate URLs)
  │  └─ result_summary  "3 products: Cursor, Copilot, Claude Code"
  ├─ duration           1.8s
  └─ trace_ref          .trismind/runs/run_001/trace.jsonl#L42-L89
```

**tool_call** 展开：

```text
[09:42:02.520] ▾ tool.web_search    q="Cursor AI"         1.2s
  ├─ request
  │  ├─ endpoint        https://api.bing.microsoft.com/v7.0/search
  │  ├─ method          GET
  │  ├─ params          q="Cursor AI editor" count=10 mkt=en-US
  │  └─ auth            BING_API_KEY (masked)
  ├─ response
  │  ├─ status          200 OK
  │  ├─ hits            10
  │  ├─ top_result      cursor.com "Cursor - The AI-first Code Editor"
  │  └─ body_size       8.4 KB
  ├─ side_effects
  │  ├─ network         api.bing.microsoft.com (allowed by policy)
  │  └─ cost            $0.002 (API call)
  ├─ duration           1.2s
  └─ trace_ref          .trismind/runs/run_001/trace.jsonl#L43
```

**mcp_call** 展开：

```text
[09:42:01.058] ▾ mcp_call           github.create_issue   58ms
  ├─ server             github v1.4.0
  ├─ capability         issues.create
  ├─ control            approval_required (policy: external_write)
  ├─ decision           user_denied (no auth bound)
  ├─ request
  │  ├─ repo            alice/agent-bench
  │  ├─ title           "[Bench] AI 编程助手 竞品对照表"
  │  ├─ labels          [bench, auto]
  │  └─ body            (2.1 KB, from ws_001/comparison-table.md)
  ├─ auth_event
  │  ├─ required_scopes [repo.issues.create, repo.read]
  │  ├─ bound_account   (none)
  │  └─ error           CONNECTION_REQUIRED
  ├─ suggested_fix      /mcp auth github
  └─ trace_ref          .trismind/runs/run_001/trace.jsonl#L67
```

**permission_decision** 展开：

```text
[09:42:08.320] ▾ permission_decision mcp.github.create_issue  user_approved
  ├─ policy_ref         .trismind/policy.yaml#L18
  ├─ rule_matched       external_write → approval_required
  ├─ payload_summary
  │  ├─ tool            mcp.github.create_issue
  │  ├─ effect          network: github.com (write)
  │  ├─ repo            alice/agent-bench
  │  └─ body_size       2.1 KB
  ├─ user_choice        allow_once (session scope)
  ├─ scope              session (sess_001)
  ├─ history            first approval for this tool in session
  └─ trace_ref          .trismind/runs/run_001/trace.jsonl#L89
```

**tdc_decision** 展开：

```text
[09:42:09.120] ▾ tdc_decision       output_validation     pass
  ├─ constraint_type    artifact_rules
  ├─ rule_ref           agent.yaml outputs.table
  ├─ check_result       pass
  ├─ checks (3)
  │  ├─ file_exists     comparison-table.md ✓
  │  ├─ format          markdown ✓
  │  └─ min_size        > 1KB ✓ (2.1 KB)
  └─ trace_ref          .trismind/runs/run_001/trace.jsonl#L102
```

**file_write** 展开：

```text
[09:42:09.240] ▾ file_write         comparison-table.md   12ms
  ├─ path               workspace/output/comparison-table.md
  ├─ size               2.1 KB
  ├─ mode               create (file did not exist)
  ├─ diff_summary       +42 lines
  ├─ preview (first 5 lines)
  │  │ # 竞品对照表 — AI 编程助手
  │  │
  │  │ | 产品 | 定位 | 定价 | 亮点 | 链接 |
  │  │ | ---- | ---- | ---- | ---- | ---- |
  │  │ | Cursor | IDE-native | $20/mo | Multi-edit | cursor.com |
  ├─ write_time         12ms
  └─ trace_ref          .trismind/runs/run_001/trace.jsonl#L105
```

**user_interaction** 展开：

```text
[09:42:01.099] ▾ user_interaction   Allow GitHub auth?    (waiting)
  ├─ prompt             "Allow GitHub auth (issues:read, issues:write)?"
  ├─ options
  │  ├─ y               Allow once
  │  ├─ n               Deny
  │  ├─ a               Always (this session)
  │  └─ d               Show full payload
  ├─ timeout            none (manual input required)
  ├─ default            (none)
  └─ context            mcp.github.create_issue requires auth
```

### 13.2 Plan 审阅块（仅在 `plan_control = locked / editable` 时出现）

`/run` 启动后，Agent 先产出执行计划。Stream 中以专用块呈现，**先于实际 OP 执行**。

**locked 档**：

```text
[09:42:00.300] ▸ plan_control = locked

┌─ Execution plan ───────────────────────────────────────────────┐
│ 1. retrieve  knowledge:industry-overview  (top_k=6)            │
│ 2. tool      web_search  ×3                                    │
│ 3. tool      url_fetcher ×3                                    │
│ 4. skill     research_planner   collect & dedup                │
│ 5. skill     table_composer     compose markdown               │
│ 6. write     workspace/output/comparison-table.md              │
└────────────────────────────────────────────────────────────────┘
plan_control = locked  →  自动开始执行（不可改）
```

随即继续输出 OP（13.1）。

**editable 档**：

```text
[09:42:00.300] ⏸ plan_control = editable    waiting for review

┌─ Execution plan (editable) ────────────────────────────────────┐
│ 1. retrieve  knowledge:industry-overview  (top_k=6)            │
│ 2. tool      web_search  ×3                                    │
│ 3. tool      url_fetcher ×3                                    │
│ 4. skill     research_planner   collect & dedup                │
│ 5. skill     table_composer     compose markdown               │
│ 6. write     workspace/output/comparison-table.md              │
└────────────────────────────────────────────────────────────────┘

  /approve              批准并执行
  /plan edit            打开 $EDITOR 编辑该 plan（YAML）
  /plan add <step>      末尾追加一步
  /plan del <n>         删除第 n 步
  /plan move <n> <m>    把第 n 步挪到位置 m
  /reject               放弃本次 run
```

**Plan 文件**：editable 档的 plan 持久化到 `.trismind/runs/<run_id>/plan.yaml`，开发者编辑后保存即生效（DevKit 监听文件变化）。`/approve` 后该文件被冻结，进入实际 OP 流。

**Plan YAML 格式**（`/plan edit` 打开）：

```yaml
# .trismind/runs/run_20260601_001/plan.yaml
# 编辑后保存即生效，DevKit 会实时校验并更新 Stream 中的 plan 块

steps:
  - id: 1
    type: retrieve
    target: knowledge:industry-overview
    params:
      top_k: 6
    
  - id: 2
    type: tool
    target: web_search
    repeat: 3
    params:
      queries: ["Cursor AI", "GitHub Copilot", "Claude Code"]
    
  - id: 3
    type: tool
    target: url_fetcher
    repeat: 3
    params:
      urls: ["{from step 2}"]
    
  - id: 4
    type: skill
    target: research_planner
    params:
      mode: collect_and_dedup
    
  - id: 5
    type: skill
    target: table_composer
    params:
      format: markdown
    
  - id: 6
    type: write
    target: workspace/output/comparison-table.md
    params:
      mode: create

# 开发者可以：
# - 删除某步（删除整个 - id: N 块）
# - 调整顺序（拖动 id 块）
# - 修改参数（如 top_k: 6 → 10）
# - 添加新步（复制粘贴一个 - id: 块，改 id 为 max+1）
```

**编辑后的实时反馈**：

```text
[09:42:05.120] ▸ plan.file_changed   plan.yaml
[09:42:05.150] ✓ plan.validate       ok (6 steps)
[09:42:05.160] ▸ plan.updated        Stream 中的 plan 块已刷新

┌─ Execution plan (editable, modified) ──────────────────────────┐
│ 1. retrieve  knowledge:industry-overview  (top_k=10) ← 改了    │
│ 2. tool      web_search  ×3                                    │
│ 3. tool      url_fetcher ×3                                    │
│ 4. skill     research_planner   collect & dedup                │
│ 5. skill     table_composer     compose markdown               │
│ 6. write     workspace/output/comparison-table.md              │
└────────────────────────────────────────────────────────────────┘

  /approve              批准并执行（使用修改后的 plan）
  /plan edit            继续编辑
  /plan reset           恢复到 Agent 原始提案
  /reject               放弃本次 run
```

**校验失败示例**：

```text
[09:42:08.200] ▸ plan.file_changed   plan.yaml
[09:42:08.230] ✗ plan.validate       failed

  ─ Error ─────────────────────────────────────────────
  line 15: step id=3 references undefined step 2 output
  line 22: skill "table_composer" requires input from step 4
           but step 4 was deleted
  ─────────────────────────────────────────────────────

  Suggested:
    /plan edit            修复 YAML 错误
    /plan reset           恢复到上次有效版本
    Ctrl+Z in $EDITOR     撤销编辑
```

### 13.3 多轮 prompt（Run 进行中追加输入）

`/run` 启动后，session 状态变为 **running**。在 running 期间，开发者可以在 INSERT 模式下**继续输入文本**作为下一轮 prompt 追加给当前 session（不结束 run，不开新 session）：

```text
devkit ▸ /run "行业=AI 编程助手 关键词=Cursor,Copilot,Claude Code"
[09:42:00.112] ✓ session_start
[09:42:13.500] ✓ skill.table_composer  rows=3 cols=5
[09:42:13.650] ✓ file_write  workspace/output/comparison-table.md
[09:42:13.680] ✓ run_end (turn 1)   waiting for next prompt...

devkit ▸ 把"亮点"列拆成"功能"和"差异化"两列
[09:42:30.100] ▸ turn 2   appending prompt to sess_042
[09:42:32.450] ✓ skill.table_composer  rows=3 cols=6 (split)
[09:42:32.520] ✓ file_write  workspace/output/comparison-table.md  (overwrite)
[09:42:32.580] ✓ run_end (turn 2)   waiting for next prompt...

devkit ▸ 加一栏官网链接
[09:42:48.200] ▸ turn 3   ...
```

- 每轮以 `▸ turn N` 标记，所有 turn 共享同一 session / workspace / plan_control
- 每轮 turn 是否再次走 plan 审阅（locked / editable）由 `plan_control` 决定；`none` 档直接执行
- 退出多轮：`/run --end` 显式结束 run；`Esc Esc` 倒回上一轮；`/exit` 退出 DevKit
- Run 进行中输入 `/cmd` 仍走命令路由（如 `/test` `/diff`），只有"无前缀文本"才被解释为追加 prompt

### 13.4 等待用户输入（`⏸` OP）

终端**不阻塞**新输入：用户可直接打字回答，或继续浏览 Waterfall（NORMAL 模式）后再回 INSERT 回答。

**基本交互**：

```text
[09:42:01.099] ⏸ user_interaction
               Allow GitHub auth (issues:read, issues:write)?
               y = Allow once   n = Deny   a = Always (this session)

devkit ▸ y          ← 直接回车应答
```

**带超时的输入**（可选，由 Agent 或 tool 定义）：

```text
[09:42:05.200] ⏸ user_interaction   (timeout in 30s)
               Confirm destructive operation: delete 42 files?
               yes = Confirm   no = Cancel   [default: no]

devkit ▸ _          ← 30s 内无输入 → 自动选 default

[09:42:35.200] ⏸ timeout reached, using default: no
[09:42:35.210] ✓ user_interaction   answer=no (timeout)
```

**带默认值的输入**：

```text
[09:42:08.100] ⏸ user_interaction
               Choose output format:
               1 = JSON   2 = YAML   3 = TOML   [default: 1]

devkit ▸            ← 直接回车 → 使用 default

[09:42:10.050] ✓ user_interaction   answer=1 (default)
```

**输入校验失败**：

```text
[09:42:12.300] ⏸ user_interaction
               Enter version number (format: x.y.z):

devkit ▸ 1.2       ← 格式不对

[09:42:15.100] ✗ invalid input: "1.2" does not match x.y.z
               Enter version number (format: x.y.z):

devkit ▸ 1.2.0     ← 正确

[09:42:18.200] ✓ user_interaction   answer=1.2.0
```

**多行输入**（用 `$EDITOR` 打开）：

```text
[09:42:20.400] ⏸ user_interaction
               Enter release note (press 'e' to open $EDITOR):

devkit ▸ e         ← 打开 vim/nano

[09:42:25.600] ▸ editor.opened      /tmp/devkit_input_001.txt
[09:42:45.800] ✓ editor.saved       142 chars
[09:42:45.820] ✓ user_interaction   answer=(multiline, 142 chars)
```

**等待类型区别**：

- `⏸ user_interaction`（来自 Agent 内部的等待）：等待 y/n/a/d 这种"对当前 OP 的应答"
- `▸ run_end (turn N)   waiting for next prompt...`（来自 run 多轮）：等待"下一轮 prompt"
- `⏸ plan_control = editable`（来自 plan 审阅）：等待 `/approve` `/reject` 或编辑 plan 文件

**中断等待**：

- `Esc`：取消当前输入，返回 INSERT 模式（不中断 run）
- `Ctrl+C`：中断整个 run（进入 §13.6 中断流程）
- `/skip`：跳过当前 user_interaction（如果 Agent 允许）

### 13.5 错误定位

**快捷键**：
- `E`：跳到下一个 `✗` OP
- `W`：跳到下一个 `⚠` OP
- `/error`：等价 `E`
- `Shift+E`：跳到上一个 `✗` OP

**错误 OP 折叠态**（默认也显示 fix_hint）：

```text
[09:42:01.058] ✗ mcp_call           github.create_issue   58ms
               └─ CONNECTION_REQUIRED: github.default not bound
                  → /mcp auth github
```

**错误 OP 展开态**（完整诊断 + 相关 OP 高亮）：

```text
[09:42:01.058] ▾ mcp_call           github.create_issue   58ms
  ├─ error
  │  ├─ code            CONNECTION_REQUIRED
  │  ├─ message         github.default not bound
  │  ├─ source          mcp.github v1.4.0
  │  └─ trace_id        trc_8a2f...
  ├─ context
  │  ├─ required_scopes [repo.issues.create, repo.read]
  │  ├─ bound_account   (none)
  │  └─ policy_ref      .trismind/policy.yaml#L18
  ├─ related_ops
  │  └─ [09:41:58.120] ✓ mcp.add github v1.4.0  ← 刚添加但未鉴权
  ├─ fix_hint
  │  ├─ primary         /mcp auth github
  │  ├─ alternative     /mcp remove github (if not needed)
  │  └─ doc_ref         /help mcp auth
  └─ trace_ref          .trismind/runs/run_001/trace.jsonl#L67
```

**警告 OP 折叠态**：

```text
[09:42:03.450] ⚠ tool.url_fetcher   timeout after 15s
               └─ partial content retrieved (8.2 KB / ~12 KB)
                  → consider increasing timeout in tools/url_fetcher.tool.yaml
```

**警告 OP 展开态**：

```text
[09:42:03.450] ▾ tool.url_fetcher   anthropic.com/claude-code  timeout
  ├─ warning
  │  ├─ code            TIMEOUT
  │  ├─ message         request exceeded 15s limit
  │  └─ severity        non-fatal (partial result available)
  ├─ partial_result
  │  ├─ retrieved       8.2 KB
  │  ├─ estimated_total ~12 KB
  │  └─ completeness    68%
  ├─ impact
  │  └─ downstream      skill.research_planner may have incomplete data
  ├─ fix_hint
  │  ├─ immediate       /edit tools/url_fetcher.tool.yaml  # timeout: 30s
  │  ├─ alternative     /run --retry  # retry this step only
  │  └─ ignore          continue (partial data may suffice)
  └─ trace_ref          .trismind/runs/run_001/trace.jsonl#L52
```

**相关 OP 高亮**（NORMAL 模式下按 `E` 跳转时）：

```text
[09:41:58.120] ✓ mcp.add            github v1.4.0         ← 高亮（青色边框）
[09:42:00.200] ✓ prompt_rendered    ...
[09:42:01.058] ✗ mcp_call           github.create_issue   ← 当前错误（红色边框）
               └─ CONNECTION_REQUIRED: github.default not bound
                  → /mcp auth github
```

**错误链（多个错误有因果关系）**：

```text
[09:42:05.100] ✗ skill.research_planner  INPUT_INVALID
               └─ keywords cannot be empty
                  caused by ↓

[09:42:04.980] ✗ tool.web_search    NETWORK_ERROR
               └─ api.bing.microsoft.com unreachable
                  caused by ↓

[09:42:04.850] ✗ network.check      OFFLINE
               └─ no internet connection detected
                  → check network or use /offline mode
```

### 13.6 中断 / 完成

**中断流程**（`Ctrl+C` 一次）：

```text
^C  →  Run interrupted at event_07.

      Workspace state: partial writes detected (3 files)
      Trace saved: .trismind/runs/run_20260601_001/trace.jsonl

> ● Keep partial outputs
  ○ Revert files touched in this run
  ○ Open diff in IDE
  ○ Continue (resume from event_07)        ← 仅当中断点可恢复时显示

  ↑↓/jk move   Enter confirm   d show diff   Esc cancel
```

**选择"Open diff in IDE"后**：

```text
[09:42:15.200] ▸ diff.partial_writes   3 files

  workspace/output/comparison-table.md    +42 / -0   (complete)
  workspace/output/metadata.json          +8 / -0    (complete)
  workspace/output/summary.txt            +3 / -0    (incomplete, 预期 ~20 行)

  ─ comparison-table.md (complete) ────────────────────
  + # 竞品对照表 — AI 编程助手
  +
  + | 产品 | 定位 | 定价 | 亮点 | 链接 |
  + | ---- | ---- | ---- | ---- | ---- |
  + | Cursor | IDE-native | $20/mo | Multi-edit | cursor.com |
  + | Copilot | 编辑器插件 | $10/mo | 生态广 | github.com/... |
  + | Claude Code | 终端 REPL | API 计费 | 长任务 | anthropic.com/... |

  ─ summary.txt (incomplete) ──────────────────────────
  + 本次研究覆盖 3 款 AI 编程助手：
  + - Cursor: IDE-native，$20/mo
  + - Copilot: 编辑器插件，$10/mo
  + (中断点，预期还有 ~17 行)

  Keep partial? [y/n]  > y

[09:42:20.100] ✓ partial_writes_kept   3 files
               可用 /resume 或 /run 继续
```

**选择"Continue (resume from event_07)"后**：

```text
[09:42:18.300] ▸ resume.from_event     event_07
[09:42:18.350] ✓ context.restored      sess_042 ctx=41%
[09:42:18.400] ▸ workspace.validated   ws_008 (3 partial files)
[09:42:18.450] ▸ resuming from:
               [09:42:12.450] ⏸ skill.table_composer  (interrupted mid-execution)

  Resume options:
  > ● Retry from event_07 (re-run table_composer)
    ○ Skip event_07 and continue to next step
    ○ Cancel resume

  Enter confirm   Esc cancel
```

**完成时**（首轮或显式 `/run --end`）：

```text
[09:42:30.580] ✓ run_end (turn 1)   duration=18.4s tokens=4,820 cost=$0.06

  Artifacts (ws_001):
    comparison-table.md      2.1 KB    /open ws_001/comparison-table.md
    metadata.json            0.4 KB
    summary.txt              0.8 KB

  Session state:
    ctx                      31%
    total_cost               $0.10 (session累计)
    approvals                1 (mcp.github.create_issue)

  Suggested:
    /open ws_001/comparison-table.md    查看产物
    /test new                            为本次输入固化测试
    /run "..."                           换一组输入再跑
```

**完成信号**：
- 终端响铃（可 `/config bell off`）
- macOS / iTerm 显示 dock 红点（OSC 9 / iTerm proprietary）
- Statusbar 闪一次绿色 `RUN OK · 18s · 3 artifacts`（持续 1s）

**失败完成**（有错误但 run 结束）：

```text
[09:42:30.580] ✗ run_end (turn 1)   duration=12.3s  errors=2

  Errors (2):
    [09:42:15.200] ✗ tool.web_search    NETWORK_ERROR
    [09:42:18.450] ✗ skill.research_planner  INPUT_INVALID

  Artifacts (ws_001):
    (none, run failed before file_write)

  Suggested:
    E                                    跳到第一个错误
    /diff                                查看已有变更（如有）
    /run --retry                         重试（修复错误后）
```

**Statusbar 闪红色** `RUN FAILED · 12s · 2 errors`（持续 2s）。

### 13.7 打开 trace 的降级链

```text
已连接 IDE → 用 IDE 打开并跳到 event_id
未连接 IDE → 用 $EDITOR
$EDITOR 也不可用 → 终端打印路径 + event_id
```

---

## 14. Test

### 14.1 用例位置

```text
test/
  cases/                  任务级用例（每个 .test.yaml 一份）
  fixtures/               可选：输入文件 / 复用样例（仅在多个 case 共用时使用）
  reports/                本地报告（可选，gitignored）
```

> **范围说明**：`artifact_rules/` `permission_cases/` `tdc_cases/` 等更细的约束规则**不放在 test/ 下**，它们是 **Agent 项目的常规组成部分**，分散在：
>
> - 产物规则：`agent.yaml` 的 `outputs:` 段 / `skills/<name>.skill.yaml` 的 `validates:` 段
> - 权限策略：`.trismind/policy.yaml`（项目级 default + per-tool overrides）
> - TDC 约束：`.trismind/tdc.yaml`（项目级 DoD / 角色约束 / 事实一致性 / 红线）
>
> `test/` 只放**用例**：给定输入 + 期望行为/产物。

每个 `cases/<name>.test.yaml` 至少声明：

```yaml
input:                          # 必填：本次 run 的输入
  industry: AI 编程助手
  keywords: [Cursor, Copilot, Claude Code]
expect:                         # 必填：期望（任选其一或多项）
  artifact: comparison-table.md         # 期望产物存在
  rows_at_least: 3                      # 行数下限
  fail_with: INPUT_INVALID              # 期望特定错误码
fixture:                        # 可选：引用 fixtures/ 下的输入文件
  workspace: empty
```

### 14.2 命令

```text
/test                       # 全量
/test --case <id>
/test --tag <tag>
/test --failed              # 仅上次失败的
/test --update-snapshot
/test --ci --report json    # 非交互输出
/test --watch               # 文件变更自动重跑
/test new <name>            # 用最近一次成功 /run 的输入/产物固化为新 case
```

### 14.3 交互输出

```text
devkit ▸ /test

Running 14 cases from test/cases/

  ✓ research_report_basic               12ms
  ✓ permission_web_research             18ms
  ✗ citation_coverage                   41ms
    └─ output/report.md has 2 claims without citation
       rule: test/artifact_rules/research_report.toml#citation_coverage
       trace: .trismind/runs/test_20260531_005/

Summary  12 passed   1 failed   1 skipped   2.3s

Suggested:
  /test --failed                              rerun failed only
  /edit skills/research_planner.skill.yaml    手动修复
  /edit test/cases/citation_coverage.test.yaml   编辑用例
```

### 14.4 与 submit 的关系

- `/submit` 不强制 test 全部通过
- 但 submit 时会在摘要里显示 test 状态 + "since last change" 标记
- 提交记录里固化测试快照（passed / failed / not run since change）

---

## 15. Submit（合并原 update）

### 15.1 单一命令

v0.3 的 `/update` 全部并入 `/submit`：首次提交、增量更新、版本递增，全部由 `/submit` + 参数表达。

```text
/submit                              # 询问版本与 note
/submit --bump patch                 # 自动 bump 0.1.0 → 0.1.1
/submit --bump minor                 # 0.1.1 → 0.2.0
/submit --bump major                 # 0.2.0 → 1.0.0
/submit --version 0.1.1
/submit --note "fix citation coverage"
/submit --bump patch --note "..."
```

### 15.2 默认流程

```text
devkit ▸ /submit

Current version: 0.1.0
Last submission: sub_20260530_003 (0.1.0, 1 day ago)

Version ▸  ● bump patch (→ 0.1.1)     ← 默认
           ○ bump minor (→ 0.2.0)
           ○ bump major (→ 1.0.0)
           ○ explicit: ____________

Note    ▸ [press e to edit in $EDITOR]

Tests   ▸ ⚠ 12 passed, 2 failed, 1 not run since last change
```

按 `e` 打开 `$EDITOR`（默认 `vim` / Windows 默认 `notepad`，可 `EDITOR=` 覆盖）；写完保存退出后 note 落回此处。

### 15.3 提交摘要

```text
Submit Summary

Project        market-research-agent
Path           /Users/dev/projects/market-research-agent
Version        0.1.0  →  0.1.1   (patch)
Note           修复竞品报告引用覆盖率不足问题...
Mode           Online
Changed files  18  (+142 -33)
Artifacts      4   (workspace/output/*)
Tests          ⚠ 12 passed, 2 failed   (will be recorded)
TDC            ✓ pass

Warnings
  ⚠ Tests not fully passing — submission will be flagged for reviewer.

> ● Continue submit
  ○ Run /test --failed first
  ○ Edit note
  ○ Cancel
```

成功：

```text
✓ Submitted

Submission   sub_20260531_001
Version      0.1.1
Review       queued

Suggested
  /review              latest submission status
  /agent page          open in browser
```

### 15.4 更新（已废弃 `/update`）

老用户输入 `/update` 时给出迁移提示并自动转发：

```text
devkit ▸ /update

ℹ /update was merged into /submit in v0.4.
  Use:
    /submit --bump patch              equivalent to old /update
    /submit --version 0.1.2 --note ...

Forwarding to /submit...
```

---

## 16. Review

```text
/review                          # 当前项目最新提交
/review <submission_id>
/review --watch                  # 状态变化时通知（响铃）
/review --history                # 列出所有提交
```

输出：

```text
Review: sub_20260531_001

Project        market-research-agent
Version        0.1.1
Status         in_review        (was: queued, 14:22)
Stage          automated_validation
Updated        2026-05-31 14:22

Notes
  · waiting for reviewer

Suggested
  /review --watch                notify when status changes
  /agent page                    open in browser
```

---

## 17. MCP

### 17.1 命令

```text
/mcp list
/mcp status
/mcp add
/mcp remove <name>
/mcp enable <name>
/mcp disable <name>
/mcp auth <name>
/mcp test <name>
/mcp tools <name>
/mcp schema <name> <tool>
/mcp logs <name>
```

### 17.2 添加流程

```text
devkit ▸ /mcp add

> ● From local config file
  ○ By command (stdio)
  ○ By endpoint URL (http/sse)
  ○ Cancel

──

Selected: From local config file
Path ▸ ./.mcp/github.toml

✓ Discovered: github
  18 tools, requires auth
  
> ● Bind auth now (/mcp auth github)
  ○ Skip auth, add disabled
  ○ Cancel
```

### 17.3 鉴权

```text
devkit ▸ /mcp auth github

▸ Opening browser to https://auth.example.com/connect/github.default
▸ Required scopes: issues:read, issues:write
▸ Waiting...

✓ github.default bound
  Scopes: issues:read, issues:write
  Stored in: macOS Keychain
```

### 17.4 运行期记录

run 中 MCP 调用在 Waterfall 里以 `mcp_call` OP 出现，section 包含：name / capability / control / decision / input / output / side effects / trace_ref。

---

## 18. 搜索

### 18.1 命令

```text
/search <keyword>
/search agent:market
/search session:sess_042
/search trace:error
/search artifact:report.md
/search tag:permission
```

### 18.2 NORMAL 模式 `/`

NORMAL 模式下 `/keyword` 仅在当前 Stream 内增量搜索，`n`/`N` 跳转。`Enter` 进入命中项详情。这与 INSERT 模式下的 `/search` 命令分开 —— 前者是浏览器内查找，后者是跨项目搜索。

### 18.3 结果展示

```text
Search: market

Agents
  ● market-research-agent   local   updated 2h ago        Enter open
  ● market-summary-agent    cloud   not downloaded        Enter download

Sessions
  ● sess_042  market-research-agent   ctx 41%             Enter resume

Artifacts
  ● output/report.md  ws_008  28.4 KB                     Enter open

  ↑↓/jk move   Enter open   Tab expand detail   Esc close
```

---

## 19. 中断与恢复

### 19.1 键位分层

| 键 | INSERT | NORMAL | Run 期间 |
|---|---|---|---|
| `Esc` 一次 | 清空当前输入；若已空，进入 NORMAL | 关闭当前展开 | 取消当前 prompt（不中断 run） |
| `Esc` 二次（连按） | 倒回到上一条用户消息（可编辑） | — | — |
| `Ctrl+C` 一次 | 清当前输入 | 清当前选中 | 中断当前 run，保留 session |
| `Ctrl+C` 二次（5s 内） | 退出 DevKit（保存 session） | 退出 DevKit | 退出 DevKit |
| `Ctrl+D` | 仅在输入为空时退出 | 退出 | 无效（避免误触） |
| `/exit` | 退出（保存） | 退出（保存） | 中断后退出 |
| `/quit` | 同 `/exit` | 同 `/exit` | 同 `/exit` |

### 19.2 长任务恢复

中断后 session 不丢，下次：

```text
trismind --resume                # 恢复最近一个
/resume                           # 在 TUI 内恢复
/resume sess_042                  # 显式恢复
/resume --list                    # 列出所有可恢复 session
```

恢复后 Stream 显示中断点之后的 OP 留白，提示 `Resumed from event_07. Continue or restart?`。

### 19.3 完成提示

| 信号 | 触发 |
|---|---|
| 终端响铃（BEL） | run 完成 / test 完成 / submit 完成 / review 状态变化（`--watch` 下） |
| OSC 9 通知 | macOS Terminal / iTerm2 / Windows Terminal 弹通知 |
| Dock 徽章 | iTerm2 红点；后端通过 escape sequence 设置 |
| Statusbar 闪烁 | 绿（成功） / 红（失败） / 黄（警告），1 秒 |

可关闭：`/config bell off`、`/config notify off`。

---

## 20. 命令清单

### 20.1 全局命令（任何上下文可用）

```text
/login   /register   /logout                             账号
/status                                                  当前状态摘要
/usage   /quota   /cost                                  额度
/doctor                                                  环境诊断
/upgrade                                                 检查更新
/ide   /ide <name>   /ide status                         IDE 连接
/search                                                  跨项目搜索
/help   ?                                                帮助 / 当前快捷键
/theme   /config                                         个性化
/exit   /quit                                            退出
```

### 20.2 项目上下文命令（需当前在项目内）

```text
/new   /open   /delete                                   项目入口（/new /open 在无项目时也可）
/init   /doctor   /edit                                  项目维护
/build   /run                                            构建 / 运行
/test                                                    测试
/submit   /submit --bump   /submit --version             提交（含原 update 全部能力）
                /submit --note
/review   /review <id>   /review --watch                 评审状态
/version   /agent page                                   元信息
```

### 20.3 开发辅助

```text
/skill list   /skill new   /skill import   /skill validate   /skill remove
/tool  list   /tool  new   /tool  validate   /tool  remove
/prompt list   /prompt edit   /prompt render-preview
/mcp list   /mcp status   /mcp add   /mcp remove
/mcp enable   /mcp disable   /mcp auth   /mcp test
/mcp tools   /mcp schema   /mcp logs
```

> DevKit 不内置任何 AI 提案 / 自动改文件能力。`/skill new` `/tool new` `/prompt new` 仅用内置模板生成骨架，所有内容由开发者通过 `/edit` 或连接的 IDE 完成。

### 20.4 Session / Run 命令

```text
/resume   /resume <id>   /resume --list
/rewind   /rewind --files
/clear                                                   清空当前 Stream（不删历史）
/compact                                                 压缩当前 session 上下文
/context                                                 显示当前 ctx 占用与构成
/copy                                                    复制最后一条助手消息
/diff                                                    本次 run 的文件 diff
/export                                                  导出当前 session 为 markdown
/fork                                                    从当前 session fork 一个新 session
/artifacts                                               列出当前 workspace 产物
/error                                                   等价 NORMAL 模式 E
```

### 20.5 NORMAL 模式 ex 命令（`:` 前缀）

```text
:write <path>            导出当前 trace
:diff                    打开本次 run 的文件 diff
:open-trace              等价 T 键
:next-error              等价 E 键
:q                       回到 INSERT
```

> v0.3 文档 / P05 原型把 `:answer` 用作回答 user_interaction，**v0.4 不再支持**：在 INSERT 模式直接打字回答即可。

---

## 21. 错误模板（统一）

所有错误必须三段式：

```text
✗ <错误简述>
  <根因 / 上下文>
  
Suggested:
  <一行可执行命令>
  <第二行可选>
```

例：

```text
✗ /submit failed: not signed in
  Submission requires online + valid token, current mode is Offline.

Suggested:
  /login                  sign in via developer center
  /submit --offline-draft save metadata locally for later submit
```

---

## 22. 关键约束（实施时勿违反）

1. **任何输出都要给 next-step**：错误、警告、完成提示都要附 `Suggested:`，避免用户卡住
2. **状态条永驻**，永不消失；模式切换永远立即反映到 Statusbar
3. **DevKit 不写业务文件**：所有 agent.yaml / skill / tool / prompt / knowledge 修改由开发者通过 `/edit` 或 IDE 完成；DevKit 仅生成骨架模板、运行、测试、提交、拉 trace
4. **Bell + 通知** 默认开，可关；不要做"自动静音"逻辑
5. **`Choose:` 数字菜单全部使用方向键 / `j k` + Enter**，数字键作可选快捷
6. **`/` 与 `:` 严格分工**：`/` 是 INSERT 的 slash 命令，`:` 是 NORMAL 的 ex 命令
7. **token / secret / 鉴权 URL 不打印**；Waterfall 中以 `<redacted>` 显示
8. **离线状态在 Topbar 永久红 / 橙高亮**，不可用命令在补全里划线 + 标注
9. **session 永不丢**：中断后可 `/resume`；删除需显式 `/delete session <id>`
10. **大改新增需先确认**：新主流程阶段 / 新页面级模块 / 新协作 / 发布 / 分发 / 存储生命周期 / 身份分层能力，不在本文不实现

---

## 附录 A：Statusbar 字段含义

```text
-- INSERT --   market-research / sess_042   ws_008(append)   ctx 41%   $0.12
└─ 编辑模式  └─ 项目 / session            └─ workspace + mode  └─ 上下文 └─ 本 session 累计
```

附录 B：键位 cheat-sheet（NORMAL 模式 `?` 查看）

```text
移动      j/k      上下                     gg/G  顶/底
          C-d/C-u  半屏
展开      Enter / o   展开当前               c    折叠
          zo / zc     展开/折叠 step          za   递归
跳转      E    下一错误                       W    下一警告
          T    打开 trace                     [/] section 切换
搜索      /pattern   增量搜索                n/N  下/上一匹配
ex        :w  :diff  :q  :open-trace
退出      Esc  回 INSERT                    C-c  中断 / 退出
```

附录 C：色彩规范（终端 256 / truecolor，回退 16 色）

```text
绿   #34d399   成功 / valid command / INSERT mode
蓝   #60a5fa   信息 / 当前焦点 / NORMAL mode
黄   #fbbf24   警告 / unavailable / plan:editable 档
红   #f87171   错误 / offline / 不存在命令
青   #22d3ee   section 标题
灰   #94a3b8   meta / 弱化文字
底   #0a1020   背景
```

> 视觉避免瀑布流原型 P05 的多色 emoji 大色块；保持 Vim/CC 同款"近黑底 + 单色高亮 + 文字标签"的简洁感。

---

## 23. 典型开发者旅程（端到端演示脚本）

> 本节用于产品演示与完整性验证。设计为 **2 个超详细旅程**，每个旅程覆盖尽可能多的功能点，展示真实开发者的完整工作流。DevKit 不提供任何 AI 辅助开发能力，所有 agent.yaml / skill / tool / prompt 内容由开发者通过 `/edit`（连接的 IDE 或 `$EDITOR`）直接编辑。

### 23.1 旅程概览

| 旅程 | 起点 | 终点 | 时长 | 覆盖能力 |
|---|---|---|---|---|
| **J1 完整开发旅程** | 安装 DevKit | 首次提交并收到审核反馈 | 60-75 分钟 | 安装、登录、`/new` 建项目（DevKit 内不 cd）、`/edit` 手写 agent.yaml、`/skill new` `/tool new` `/prompt new` 生成骨架后手编、`/doctor` 自检、`/env set` 配密钥、`/run` 带 prompt、查看 artifacts、`/test new` + 测试失败 + 开发者手动改、添加 GitHub MCP、`/mcp auth` 修复鉴权、approval 拦截高风险动作、`/diff`、`/submit` 带 release note、`/review` 拿到反馈 |
| **J2 审核反馈与迭代** | 审核反馈 | 二次提交并通过 | 35-50 分钟 | 结构化反馈定位、按 `/review` 反馈手动 `/edit` 修复、网络中断切离线（仍可离线编辑/测试）、`/ide` 连 VSCode、`/test --failed` 增量、手误改错 → `/rewind` 回滚、session 超时 → `/resume`、网络恢复自动重连、`/diff --since=submit` 复核、`/submit --bump patch` 二次提交、`/review --watch` 直到 APPROVED |

---

### 23.2 J1：完整开发旅程（从安装到首次审核通过）

**场景**：开发者 Alice 第一次使用 DevKit，从零开始创建一个"竞品研究 Agent"，目标是输入"行业 + 关键词"，自动产出竞品对照表 Markdown。

**预计时长**：约 60-75 分钟（含一次测试失败 + 一次 MCP 鉴权 + 一次审核反馈）。

**Topbar 起始状态**：未启动。

---

#### 步骤 1：安装与首次启动（Onboarding）

Alice 在系统终端执行：

```bash
$ curl -fsSL https://get.trismind.dev | sh
████████████████████  100%  trismind v0.5.1 installed to /usr/local/bin
$ trismind
```

**屏幕显示**（首次启动 banner）：

```text
┌──────────────────────────────────────────────────────────────────────────┐
│ TrisMind DevKit · (no project) · (no session) · (no workspace)           │
│ Offline · (not logged in) · IDE: not connected · ctx 0% · $0.00          │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   TrisMind DevKit v0.5.1                                                 │
│                                                                          │
│   DevKit 是 TrisMind Agent Store 的本地开发台。三个核心概念：            │
│                                                                          │
│     Agent      一个可被调用的智能体，定义于 agent.yaml                   │
│     Session    一次连续对话的上下文（可恢复）                            │
│     Workspace  一次运行的产物目录（可追加或重写）                        │
│                                                                          │
│   下一步：                                                               │
│     /login              连接到开发者中心                                 │
│     /new                新建 Agent 项目                                  │
│     /help               查看完整命令                                     │
│                                                                          │
│   按 Enter 跳过本提示                                                    │
│                                                                          │
├──────────────────────────────────────────────────────────────────────────┤
│ -- INSERT --              (no project)                                   │
│ devkit ▸ _                                                               │
└──────────────────────────────────────────────────────────────────────────┘
```

- **Topbar**：灰色，提示"未登录、未连接项目"。
- **Statusbar**：`-- INSERT --`，右侧 `(no project)`。
- **下一步建议**：登录。

Alice 按 Enter 跳过 banner。

---

#### 步骤 2：登录开发者中心

```text
devkit ▸ /login
```

**屏幕显示**：

```text
[10:02:14] ▸ login.start
            Opening browser: http://localhost:53127/login?state=8f3a...
            Waiting for browser authentication... (Ctrl+C 取消)

[10:02:31] ✓ login.success
            account   alice@example.com
            tier      developer
            org       (personal)
            mode      Online
```

**Topbar 变化**：

```text
TrisMind DevKit · (no project) · (no session) · (no workspace)
Online · alice@example.com · IDE: not connected · ctx 0% · $0.00
```

- 左上"项目槽位"仍为空。
- 中段身份从 `(not logged in)` 变为 `alice@example.com`。
- 网络从 `Offline` 变为 `Online`。

**下一步建议**（DevKit 主动给）：

```text
Suggested:
  /new                  新建 Agent 项目
  /open <path>          打开已有项目
  /agent list           查看你已发布的 Agent
```

---

#### 步骤 3：在 DevKit 内新建项目（不跳出去 cd）

```text
devkit ▸ /new
```

**交互式向导**（在 Stream 中以表单块形式呈现，键盘可达）：

```text
[10:03:02] ▸ new.wizard

┌─ 新建 Agent 项目 ──────────────────────────────────────────────┐
│                                                                │
│  名称       ▸ market-research-agent                            │
│  路径       ▸ ~/agents/market-research-agent                   │
│             (不存在，将自动创建)                               │
│                                                                │
│  初始化方式：                                                  │
│    > ●  Minimal      agent.yaml + test/ + workspace/           │
│      ○  Full         + skills/ tools/ prompts/ knowledge/      │
│      ○  Template     从内置模板（research / writer / ops…）    │
│      ○  Cancel                                                 │
│                                                                │
│  ↑↓/jk 选择     Enter 确认     Esc 取消                        │
└────────────────────────────────────────────────────────────────┘
```

Alice 选 **Full**，回车。

**屏幕显示**（项目骨架生成）：

```text
[10:03:18] ▸ new.scaffold
            target  ~/agents/market-research-agent

            ✓ agent.yaml          (stub)
            ✓ skills/             (empty)
            ✓ tools/              (empty)
            ✓ prompts/            (empty)
            ✓ knowledge/          (empty)
            ✓ test/cases/         (empty)
            ✓ workspace/          (empty)
            ✓ .trismind/          (config + index)

[10:03:18] ✓ new.done
            project       market-research-agent
            session       sess_001 (auto-created)
            workspace     ws_001 (mode=append, fresh)

            DevKit 已切换到该项目。无需手动 cd。
```

**Topbar 变化**：

```text
TrisMind DevKit · market-research-agent · sess_001 · ws_001(append)
Online · alice@example.com · IDE: not connected · ctx 2% · $0.00
```

- 项目名占据 Topbar 左侧最显著位置。
- session/workspace 自动创建。
- 默认 `plan_control = locked`（项目级默认值）。

**Statusbar**：

```text
-- INSERT --              market-research-agent · ws_001 · plan
```

**下一步建议**：

```text
Suggested:
  /edit agent.yaml       编辑 Agent 入口
  /help schema agent     查看 agent.yaml 字段说明
  /help                  查看所有命令
```

---

#### 步骤 4：手写 agent.yaml（/edit）

Alice 用 `/edit` 在 IDE 或 `$EDITOR` 里打开骨架文件：

```text
devkit ▸ /edit agent.yaml
```

**屏幕显示**：

```text
[10:04:01] ▸ edit.open  agent.yaml
            target  $EDITOR (vim)        ← 未连接 IDE
            tip     保存退出后 DevKit 会自动校验 schema
```

Alice 参考 `/help schema agent` 输出的字段表，把 stub 改写为：

```yaml
name: market-research-agent
version: 0.1.0
description: 输入行业与关键词，产出竞品对照表

inputs:
  industry: { type: string, required: true }
  keywords: { type: array, items: string, required: true }

outputs:
  table: { type: file, path: comparison-table.md }

skills:
  - research_planner
  - table_composer

tools:
  - web_search
  - url_fetcher

prompts:
  system: prompts/system.md
  user:   prompts/user.md
```

保存退出。DevKit 监听到文件变更并校验：

```text
[10:08:22] ▸ workspace.fs.change   agent.yaml  +18 / -1   (via $EDITOR)
[10:08:22] ✓ schema.validate       agent.yaml ok
```

**Topbar 变化**：

```text
... · ctx 4% · $0.00
```

**Statusbar**：

```text
-- INSERT --   agent.yaml ✓ valid (skills/tools/prompts pending)
```

**下一步建议**：

```text
Suggested:
  /skill new research_planner    生成 skill 骨架，然后 /edit 完成
  /skill new table_composer
  /tool new web_search           生成 tool 骨架，然后 /edit 完成
  /tool new url_fetcher
  /prompt new system
  /prompt new user
```

---

#### 步骤 5：用模板生成 skill / tool / prompt 骨架

Alice 用模板命令逐个生成骨架文件（不调用任何模型）：

```text
devkit ▸ /skill new research_planner
[10:05:12] ✓ skill.scaffold   skills/research_planner/
                              ├ research_planner.skill.yaml   (12 lines, schema 占位)
                              └ research_planner.md           (8 lines, 文档片段)

devkit ▸ /skill new table_composer
[10:05:16] ✓ skill.scaffold   skills/table_composer/
                              ├ table_composer.skill.yaml
                              └ table_composer.md

devkit ▸ /tool new web_search --kind http
[10:05:20] ✓ tool.scaffold    tools/web_search.tool.yaml   (含 endpoint / auth / inputs 占位)
                              提示：需配置 BING_API_KEY，稍后 /env set

devkit ▸ /tool new url_fetcher --kind http
[10:05:23] ✓ tool.scaffold    tools/url_fetcher.tool.yaml

devkit ▸ /prompt new system
[10:05:26] ✓ prompt.scaffold  prompts/system.md            (8 lines)

devkit ▸ /prompt new user
[10:05:28] ✓ prompt.scaffold  prompts/user.md              (6 lines)
```

骨架是占位模板，业务逻辑需要 Alice 手动填写。她依次 `/edit`：

```text
devkit ▸ /edit skills/research_planner/research_planner.skill.yaml
devkit ▸ /edit skills/table_composer/table_composer.skill.yaml
devkit ▸ /edit tools/web_search.tool.yaml
devkit ▸ /edit tools/url_fetcher.tool.yaml
devkit ▸ /edit prompts/system.md
devkit ▸ /edit prompts/user.md
```

每次保存后 DevKit 输出一条 schema 校验：

```text
[10:18:44] ▸ workspace.fs.change   skills/research_planner/research_planner.skill.yaml  +28 / -8
[10:18:44] ✓ schema.validate       ok
...
```

**Topbar 变化**：`ctx 5% · $0.00`（DevKit 自身的 ctx/cost 只跟 Agent run 相关，纯编辑不消耗）。

**下一步建议**：

```text
Suggested:
  /doctor                环境与配置自检
  /env set BING_API_KEY  配置搜索 API
  /run "..."             试运行
```

---

#### 步骤 6：/doctor 环境自检

Alice 知道 web_search 缺密钥，先跑 doctor：

```text
devkit ▸ /doctor
```

**屏幕显示**：

```text
[10:06:02] ▸ doctor.run

  ✓ runtime         python 3.11.8        ok
  ✓ devkit          v0.5.1               ok
  ✓ project         market-research-agent valid
  ✓ agent.yaml      schema ok
  ✓ skills          2 found, all valid
  ✓ tools           2 found
  ✗ tools.web_search           BING_API_KEY missing
  ⚠ tools.url_fetcher          no timeout configured (default 30s)
  ✓ prompts         2 found, render ok
  ✓ test/cases      0 cases (建议至少 1 个)
  ✗ mcp             no MCP server configured (optional)

  汇总：2 errors · 2 warnings

  修复建议：
    /env set BING_API_KEY=...                      解决 web_search 缺密钥
    /edit tools/url_fetcher.tool.yaml              加 timeout
    /test new "basic search"                       添加首个测试
    /mcp add github                                如需 GitHub 集成
```

Alice 按提示先配密钥：

```text
devkit ▸ /env set BING_API_KEY=xxxxxxxxxxxxxxxxxxxxxxxx

[10:06:31] ✓ env.set
            key      BING_API_KEY
            scope    project (.trismind/.env, gitignored)
            value    xxxx****xxxx (masked)
```

再补 timeout：

```text
devkit ▸ /edit tools/url_fetcher.tool.yaml
```

Alice 在 yaml 末尾加一行 `timeout: 15s` 后保存：

```text
[10:06:48] ▸ workspace.fs.change   tools/url_fetcher.tool.yaml  +1 / -0
[10:06:48] ✓ schema.validate       ok
```

再跑 `/doctor`：

```text
devkit ▸ /doctor
[10:06:55] ▸ doctor.run
  ✓ everything ok except:
  ⚠ test/cases   0 cases (suggest add)
  ⚠ mcp          no MCP server (optional)

  汇总：0 errors · 2 warnings  → 可以试运行
```

**Statusbar**：

```text
-- INSERT --   doctor ✓ ready (2 warn)
```

---

#### 步骤 7：第一次 /run（带具体 prompt）

```text
devkit ▸ /run "行业=AI 编程助手 关键词=Cursor,Copilot,Claude Code"
```

**屏幕显示**（Waterfall 实时展开）：

```text
[10:07:10] ▸ run.start
            session    sess_001
            workspace  ws_001 (append)
            input      industry=AI 编程助手  keywords=[Cursor,Copilot,Claude Code]

[10:07:11] ▸ prompt_rendered   layers=4  tokens=1.2k
[10:07:12] ▸ skill.research_planner  start
[10:07:14]   ▸ tool.web_search       q="Cursor AI editor"      hits=10
[10:07:16]   ▸ tool.web_search       q="GitHub Copilot"        hits=10
[10:07:18]   ▸ tool.web_search       q="Claude Code CLI"       hits=10
[10:07:19]   ▸ tool.url_fetcher      url=cursor.com            ok 1.4s
[10:07:21]   ▸ tool.url_fetcher      url=github.com/features/copilot  ok 0.9s
[10:07:23]   ▸ tool.url_fetcher      url=anthropic.com/claude-code    ok 1.1s
[10:07:24] ✓ skill.research_planner  3 items collected
[10:07:25] ▸ skill.table_composer    start
[10:07:28] ✓ skill.table_composer    rows=3 cols=5
[10:07:29] ▸ artifact.write          comparison-table.md      2.1 KB
[10:07:29] ✓ run.done                duration=18.4s tokens=4,820 cost=$0.06
```

**Topbar 变化**：`ctx 31% · $0.10`。

**结尾建议块**：

```text
Artifacts (ws_001):
  comparison-table.md      2.1 KB    /open ws_001/comparison-table.md

Suggested:
  /open ws_001/comparison-table.md    查看产物
  /test new                            为本次输入固化测试
  /run "..."                           换一组输入再跑
```

---

#### 步骤 8：查看 artifacts

```text
devkit ▸ /open ws_001/comparison-table.md
```

**屏幕显示**（在 Stream 中分屏内嵌 Markdown 预览，按 q 退出）：

```text
[10:08:02] ▸ artifact.preview   ws_001/comparison-table.md
┌────────────────────────────────────────────────────────────────────┐
│ # 竞品对照表 — AI 编程助手                                         │
│                                                                    │
│ | 产品        | 定位        | 定价        | 亮点         | 链接   │
│ | ----------- | ----------- | ----------- | ------------ | ------ │
│ | Cursor      | IDE-native  | $20/mo      | Multi-edit   | …      │
│ | Copilot     | 编辑器插件  | $10/mo      | 生态广       | …      │
│ | Claude Code | 终端 REPL   | API 计费    | 长任务       | …      │
│                                                                    │
│ q 关闭   o $EDITOR 打开   c 复制路径                               │
└────────────────────────────────────────────────────────────────────┘
```

Alice 满意。按 q 关闭。

---

#### 步骤 9：/test new 固化第一个测试用例

```text
devkit ▸ /test new "basic AI coding assistants"
```

**屏幕显示**：

```text
[10:08:50] ▸ test.new
            将以最近一次 /run 的输入/输出固化为测试：
              input    industry=AI 编程助手  keywords=[Cursor,Copilot,Claude Code]
              expect   artifact comparison-table.md exists
                       row count >= 3
                       columns includes [产品, 定位, 定价, 亮点, 链接]

            生成 test/cases/basic-ai-coding-assistants.test.yaml ?  [y/n]
            > y
[10:08:53] ✓ test.created   test/cases/basic-ai-coding-assistants.test.yaml
```

---

#### 步骤 10：/test 运行测试，遇到失败

```text
devkit ▸ /test
```

**屏幕显示**（第 2 个用例—— 来自 Full 模板的 example —— 失败）：

```text
[10:09:10] ▸ test.run   cases=2

  ✓ basic-ai-coding-assistants                3.2s
  ✗ empty-keywords-should-error               1.8s

  ─ 失败明细 ─────────────────────────────────────────
  case   empty-keywords-should-error
  input  industry=游戏  keywords=[]
  expect run should fail with error code "INPUT_INVALID"
  actual run succeeded with 0 rows artifact
  diag   skill.research_planner 未对空 keywords 做校验，
         直接产出空表

  汇总：1 passed · 1 failed
  退出码：1

  Suggested:
    /edit skills/research_planner/research_planner.skill.yaml  手动修复
    /test --only empty-keywords-should-error                   仅跑该用例
    T                                                          打开失败 trace 查看详情
```

**Statusbar**：

```text
-- INSERT --   test ✗ 1 failed
```

---

#### 步骤 11：手动修复测试失败

失败诊断已经把根因写清楚了：`research_planner` 没有对空 `keywords` 短路返回。Alice 直接 `/edit`：

```text
devkit ▸ /edit skills/research_planner/research_planner.skill.yaml
```

在 IDE 里加两段：

```yaml
inputs:
  keywords:
    type: array
    minItems: 1

preconditions:
  - when: keywords | length == 0
    raise: INPUT_INVALID  "keywords cannot be empty"
```

保存：

```text
[10:09:55] ▸ workspace.fs.change   skills/research_planner/research_planner.skill.yaml  +9 / -2
[10:09:55] ✓ schema.validate       ok
```

再跑：

```text
devkit ▸ /test --failed

[10:10:02] ▸ test.run  scope=last-failed  cases=1
  ✓ empty-keywords-should-error      1.4s
  汇总：1 passed · 0 failed
```

**Statusbar**：

```text
-- INSERT --   test ✓ all green (2/2)
```

---

#### 步骤 12：添加 GitHub MCP，遇到鉴权错误

Alice 想让 Agent 把对照表自动建成一个 GitHub Issue。先加 MCP：

```text
devkit ▸ /mcp add github
```

**屏幕显示**：

```text
[10:11:02] ▸ mcp.add
            server   github (registry: trismind/mcp-github)
            scope    project
            permissions requested:
              - repo.issues.create
              - repo.read

            是否安装？[y/n]   > y

[10:11:08] ✓ mcp.installed   github  v1.4.0
            未鉴权。下一步：/mcp auth github
```

Alice 直接试运行：

```text
devkit ▸ /run "把上次的对照表发为 issue 到 alice/agent-bench"
```

**屏幕显示**（运行中触发鉴权错误，模板化错误块）：

```text
[10:11:30] ▸ run.start  ...
[10:11:34] ▸ skill.publish_issue   start
[10:11:34] ✗ tool.mcp.github.create_issue   AUTH_REQUIRED

  ─ Error ─────────────────────────────────────────────
  code      AUTH_REQUIRED
  source    mcp.github
  message   GitHub MCP server requires OAuth before use.
  trace_id  trc_8a2f...
  ─────────────────────────────────────────────────────

  Next:
    /mcp auth github             启动浏览器 OAuth 流程
    /mcp status github           查看当前鉴权状态
    /run --skip-mcp              本次先跳过该工具
```

**Statusbar**：

```text
-- INSERT --   run ✗ AUTH_REQUIRED (mcp.github)
```

---

#### 步骤 13：/mcp auth 修复

```text
devkit ▸ /mcp auth github
```

**屏幕显示**：

```text
[10:12:01] ▸ mcp.auth.start  github
            打开浏览器：https://github.com/login/oauth/authorize?...
            等待回调...   (Ctrl+C 取消)

[10:12:38] ✓ mcp.auth.success
            account   alice (github)
            scopes    public_repo, repo
            stored    .trismind/mcp/github.token (gitignored, encrypted)
```

---

#### 步骤 14：再次 /run，MCP 调用需用户确认权限

```text
devkit ▸ /run "把上次的对照表发为 issue 到 alice/agent-bench"
```

**屏幕显示**（第一次实际调用 issues.create，触发 approval 拦截）：

```text
[10:13:02] ▸ run.start
[10:13:05] ▸ skill.publish_issue       start
[10:13:06] ⏸ approval.required         tool=mcp.github.create_issue

  ─ 高风险动作待确认 ─────────────────────────────────────
  tool       mcp.github.create_issue
  effect     network: github.com (write)
             repo: alice/agent-bench
  payload    title:  "[Bench] AI 编程助手 竞品对照表 2026-05-31"
             labels: [bench, auto]
             body:   (来自 ws_001/comparison-table.md, 2.1 KB)
  policy     external_write → 需用户确认（approval）
  ────────────────────────────────────────────────────────

  动作：
    [y]  允许本次
    [a]  允许本次 + 该工具本会话内自动放行
    [n]  拒绝
    [d]  查看完整 payload
    Esc  暂停 run（保留 session）
```

Alice 选 `a`（本会话内自动放行）：

```text
[10:13:14] ✓ approval.granted          scope=session  tool=mcp.github.create_issue
[10:13:18] ✓ tool.mcp.github.create_issue
            url      https://github.com/alice/agent-bench/issues/47
            number   47
[10:13:19] ✓ run.done                  duration=17s tokens=2,310 cost=$0.03
```

**Topbar 变化**：`ctx 44% · $0.16 · approvals:1`。

**结尾建议**：

```text
Artifacts (ws_001):
  comparison-table.md   (unchanged)
  issue-link.txt        new   /open ws_001/issue-link.txt

External effects:
  + GitHub issue #47    https://github.com/alice/agent-bench/issues/47
```

---

#### 步骤 15：/diff 查看变更

Alice 临提交前想审一遍：

```text
devkit ▸ /diff
```

**屏幕显示**（按文件聚合，jk 浏览，Enter 展开）：

```text
[10:14:00] ▸ diff.summary    vs last submit (none, baseline=initial scaffold)

  agent.yaml                    +18 / -1
  skills/research_planner.*     +89 / -0
  skills/table_composer.*       +60 / -0
  tools/web_search.tool.yaml    +31 / -0
  tools/url_fetcher.tool.yaml   +25 / -0
  prompts/system.md             +41 / -0
  prompts/user.md               +16 / -0
  test/cases/*.test.yaml        +28 / -0
  .trismind/mcp.yaml            +6 / -0

  Total: 9 files  +314 / -1

  jk 选择文件   Enter 展开   d 跳过该文件   q 关闭
```

Alice 检查无误，按 q 关闭。

---

#### 步骤 16：/submit 提交审核

```text
devkit ▸ /submit
```

**屏幕显示**（向导式表单）：

```text
[10:14:38] ▸ submit.wizard

┌─ 提交审核 ─────────────────────────────────────────────┐
│                                                        │
│  目标             ○ 个人草稿 (private)                 │
│                   ●  Agent Store 审核 (public)         │
│                                                        │
│  版本           ▸ 0.1.0   (--bump patch / minor / major) │
│                                                        │
│  Release note ▸                                        │
│  │ 首次提交。竞品研究 Agent，输入行业+关键词，输出   │ │
│  │ 竞品对照表 Markdown。集成 web_search / GitHub MCP。 │
│  │ (e 用 $EDITOR 打开多行编辑)                       │ │
│                                                        │
│  预检：                                                │
│   ✓ doctor   ok                                        │
│   ✓ tests    2/2 passed                                │
│   ✓ secrets  no plaintext leaked                       │
│   ⚠ size     workspace/ 过大 (3.4 MB) — 已自动剔除     │
│                                                        │
│  Enter 提交   Esc 取消                                 │
└────────────────────────────────────────────────────────┘
```

Alice 回车：

```text
[10:14:55] ▸ submit.uploading        bundle=412 KB
[10:14:59] ✓ submit.uploaded
            bundle_id   sub_7af3...
            review_id   rev_312
            queue       std (预计 4-8h)

[10:14:59] ✓ submit.done
            project   market-research-agent
            version   0.1.0
            status    pending_review
```

**Topbar 变化**（出现 review badge）：

```text
... · ws_001(append) · review:pending
... · ctx 47% · $0.17
```

---

#### 步骤 17：/review 查看审核状态

Alice 等了一会儿，主动查询：

```text
devkit ▸ /review
```

**屏幕显示**（首次仍排队中）：

```text
[10:15:30] ▸ review.status   rev_312
            project   market-research-agent v0.1.0
            status    in_queue
            position  3 / 12
            ETA       ~3h

  Suggested:
    /review --watch    每 30s 自动刷新
    /resume sess_001   继续别的开发
```

Alice 决定 `/review --watch`，挂着。约 2 小时后 Bell 响起：

```text
[12:32:08] 🔔 review.update    rev_312
            status     CHANGES_REQUESTED
            reviewer   trismind-bot + human-r3
            comments   3
            see        /review

  (Bell 响起，终端 badge 闪烁)
```

**Topbar 变化**：

```text
... · review:changes_requested(3)
```

J1 至此首轮完成（已提交 + 收到反馈）。下一步进入 **J2：审核反馈与迭代**。

---

### 23.3 J2：审核反馈与迭代（含离线 / IDE / 恢复 / 回滚 / 二次提交）

**场景**：J1 的 rev_312 收到三条 CHANGES_REQUESTED。Alice 现在要修缺陷、二次提交并通过。期间发生：网络中断（被迫离线开发）、连接 VSCode、误操作回滚、resume 中断的 session、最终带着 `--bump patch` 重新提交。

**预计时长**：约 35-50 分钟。

**Topbar 起始状态**：

```text
TrisMind DevKit · market-research-agent · sess_001 · ws_001(append) · review:changes_requested(3)
Online · alice@example.com · IDE: not connected · ctx 47% · $0.17
```

---

#### 步骤 1：/review 看审核反馈

Alice 中午回到电脑前，看到 Bell 通知：

```text
devkit ▸ /review
```

**屏幕显示**（结构化反馈）：

```text
[12:35:02] ▸ review.detail   rev_312

  project    market-research-agent v0.1.0
  status     CHANGES_REQUESTED
  reviewer   trismind-bot, human-r3
  submitted  10:14:59
  responded  12:32:08

  ─ 反馈 (3) ───────────────────────────────────────────────
  [1] severity=blocker     category=safety
      file   tools/web_search.tool.yaml
      msg    web_search 缺少域名白名单。当前任意网址均可访问，
             违反 PRD2 §6 网络治理；要求显式列出 allowed_hosts
      hint   建议增加 allowed_hosts: [bing.com, google.com] 之类
```

```text
  [2] severity=blocker     category=correctness
      file   skills/table_composer.skill.yaml
      msg    表格 columns 顺序不稳定，多次运行结果不一致；
             违反 TDC 事实一致性约束
      hint   显式声明列顺序，并在测试中加固

  [3] severity=minor       category=docs
      file   agent.yaml
      msg    description 仅一行；建议补充使用示例段
      hint   /edit agent.yaml 增加 examples: 段

  ─ 后续操作 ────────────────────────────────────────────────
  /edit <file>               定位到反馈对应文件手动修
  /review reply <id> "..."   不修，直接回复审核员
  /review --watch            重新挂监控
```

**Topbar / Statusbar**：

```text
... · review:changes_requested(3) · blockers=2
-- INSERT --   review △ 2 blockers, 1 minor
```

**下一步建议**：先修 blocker。

---

#### 步骤 2：手动修第一个 blocker（域名白名单）

反馈已经把根因和修法都说清楚了。Alice 先打开 tool 文件：

```text
devkit ▸ /edit tools/web_search.tool.yaml
```

在 yaml 末尾加 `network:` 段：

```yaml
network:
  allowed_hosts:
    - api.bing.microsoft.com
    - www.googleapis.com
  methods: [GET]
```

保存：

```text
[12:36:18] ▸ workspace.fs.change   tools/web_search.tool.yaml  +5 / -0
[12:36:18] ✓ schema.validate       ok
```

为了把"默认 deny + 显式 allow"做扎实，再编辑项目级 policy：

```text
devkit ▸ /edit .trismind/policy.yaml
```

写入：

```yaml
network:
  default: deny
  rules:
    - tool: web_search
      allow: ["api.bing.microsoft.com", "www.googleapis.com"]
```

```text
[12:36:30] ▸ workspace.fs.change   .trismind/policy.yaml  +5 / -1
[12:36:30] ✓ policy.validate       ok
```

---

#### 步骤 3：网络突然断开（去咖啡店路上 4G 中断）

Alice 起身去咖啡店，路上 WiFi/4G 抽风。她想顺手把第二个 blocker 也开个头，但执行任何在线动作都失败：

```text
devkit ▸ /review

[12:42:09] ✗ network.error
  ─ Error ─────────────────────────────────────────────
  code      NETWORK_OFFLINE
  source    api.trismind.dev
  message   无法访问开发者中心。已自动切换到离线模式。
  trace_id  trc_b4...
  ─────────────────────────────────────────────────────

  Next:
    /offline status         查看离线缓存
    /retry                  网络恢复后重试
    继续本地开发不需要网络
```

**Topbar 变化**（从 Online 切换为 Offline，颜色变灰）：

```text
TrisMind DevKit · market-research-agent · sess_001 · ws_001(append) · review:changes_requested(3)
Offline · alice@example.com (cached) · IDE: not connected · ctx 49% · $0.17
```

**Statusbar**：

```text
-- INSERT --   ⚠ offline · review/submit 需要联网
```

DevKit 主动给离线模式说明：

```text
[12:42:10] ▸ offline.entered
            可继续：本地编辑（/edit）、/test、/run（不调用云端 MCP）、/diff、/doctor
            暂停：  /submit、/review、/mcp auth
            网络恢复后会自动重连。
```

---

#### 步骤 4：连接 VSCode（/ide）做大段编辑

Alice 离线也能用 IDE 看 diff、编辑文件。她启动 VSCode 并连：

```text
devkit ▸ /ide
```

**屏幕显示**：

```text
[12:43:22] ▸ ide.connect     candidates=2

  > ●  VSCode (running, window: market-research-agent)
    ○  Cursor (not running)
    ○  其他 (--port 指定)

    Enter 连接   Esc 取消
```

Alice 选 VSCode：

```text
[12:43:30] ✓ ide.connected
            ide       VSCode (pid=4821)
            cwd       ~/agents/market-research-agent
            features  diff overlay, file open, jump to symbol, terminal share
```

**Topbar 变化**：

```text
... · IDE: VSCode ✓
```

DevKit 提示后续协作模式：

```text
Suggested:
  /diff             在 VSCode 里以分屏 diff 打开
  /open <file>      在 VSCode 里打开文件
  /edit <file>      在 VSCode 里打开并跳到光标
```

---

#### 步骤 5：手动修 blocker [2]（columns 顺序）

Alice 在 VSCode 里通过 `/edit` 打开 skill 文件：

```text
devkit ▸ /edit skills/table_composer/table_composer.skill.yaml
```

把隐式列顺序改为显式数组：

```yaml
outputs:
  columns:
    - 产品
    - 定位
    - 定价
    - 亮点
    - 链接
```

保存。再补一个测试用例固化列顺序：

```text
devkit ▸ /edit test/cases/columns-order-stable.test.yaml
```

```yaml
input:
  industry: AI 编程助手
  keywords: [Cursor, Copilot, Claude Code]
expect:
  artifact: comparison-table.md
  column_order_equals: [产品, 定位, 定价, 亮点, 链接]
```

```text
[12:44:50] ▸ workspace.fs.change   skills/table_composer/table_composer.skill.yaml  +6 / -3
[12:44:50] ▸ workspace.fs.change   test/cases/columns-order-stable.test.yaml         +7 / -0
[12:44:50] ✓ schema.validate       ok
```

---

#### 步骤 6：/test --failed（增量跑刚加的测试）

不想跑全量，只跑刚新增 / 上次失败的：

```text
devkit ▸ /test --failed
```

**屏幕显示**：

```text
[12:45:10] ▸ test.run   scope=last-failed-or-new   cases=1

  ✓ columns-order-stable             2.1s

  汇总：1 passed · 0 failed
```

**Statusbar**：

```text
-- INSERT --   ⚠ offline · test ✓ (incremental)
```

---

#### 步骤 7：误操作 → /rewind 回滚

Alice 想顺手把 description 也改了（blocker [3]），打开 IDE：

```text
devkit ▸ /edit agent.yaml
```

她加 `examples:` 段。但 IDE 里同时开着的 `prompts/system.md` tab 不小心被她改了几行（误按了多文件保存）：

```text
[12:46:38] ▸ workspace.fs.change   agent.yaml          +10 / -1   (via VSCode)
[12:46:38] ▸ workspace.fs.change   prompts/system.md   +2 / -0    (via VSCode)
[12:46:38] ✓ schema.validate       ok
```

她注意到 `prompts/system.md` 不该被改。`/diff` 一看，确实多了无关行。回滚最近一次工作区变更：

```text
devkit ▸ /rewind
```

**屏幕显示**（按动作展示历史，jk 选择回滚点）：

```text
[12:47:02] ▸ rewind.list

  > ●  [12:46:38]  edit   agent.yaml +10/-1, prompts/system.md +2/-0
    ○  [12:44:50]  edit   table_composer + new test
    ○  [12:36:30]  edit   web_search + policy
    ○  [10:09:55]  edit   research_planner schema
    ○  ...

    j/k 选择   Enter 回滚到选中点之前   Esc 取消

  注意：回滚仅作用于工作区文件，不影响已提交到 Store 的版本。
```

Alice 选最上面那条：

```text
[12:47:18] ▸ rewind.confirm
            将撤销以下变更：
              agent.yaml          revert (-10 / +1)
              prompts/system.md   revert (-2 / +0)
            是否继续？[y/n]  > y

[12:47:21] ✓ rewind.done
            还原到：[12:44:50] 之后的状态
            可用 /diff --since=[12:44:50] 复核
```

然后她重开 IDE，只对 agent.yaml 加 `examples:`：

```text
devkit ▸ /edit agent.yaml
```

保存：

```text
[12:48:40] ▸ workspace.fs.change   agent.yaml  +8 / -0   (via VSCode)
[12:48:40] ✓ schema.validate       ok
```

---

#### 步骤 8：session 超时被中断 → /resume 恢复

Alice 关电脑去吃饭。回来后 sess_001 已经因 idle 超过 30 分钟被挂起。她重新启动：

```bash
$ trismind
```

**屏幕显示**（自动识别 cwd 是项目目录）：

```text
TrisMind DevKit v0.5.1

检测到当前目录为已知项目：market-research-agent
存在 1 个可恢复 session：

  > ●  sess_001    last active 13:50  (was working on: review.fix [3] · pending /diff)
    ○  开新 session
    ○  退出

    Enter 恢复   Esc 退出
```

Alice 回车：

```text
[14:32:10] ▸ resume.start    sess_001
[14:32:11] ✓ resume.done
            project        market-research-agent
            workspace      ws_001 (append)
            review.state   changes_requested (3 → 1 remaining: [3] minor docs)
            last_action    /edit agent.yaml +8/-0  (unsubmitted)
```

**Topbar 恢复**（注意网络此时仍 offline，但缓存可用）：

```text
TrisMind DevKit · market-research-agent · sess_001 · ws_001(append) · review:changes_requested(1)
Offline · alice@example.com (cached) · IDE: VSCode ✓ · ctx 53% · $0.17
```

---

#### 步骤 9：网络恢复 → 自动重连

咖啡店 WiFi 修好。DevKit 自动探测：

```text
[14:33:02] 🔔 network.online
            api.trismind.dev   reachable (62ms)
            自动重连完成。

            离线期间所有改动 (5 个文件) 都在本地完成，无需推送/重试。
            /review、/submit 现在重新可用。
```

**Topbar 变化**：

```text
Online · alice@example.com · IDE: VSCode ✓ · ...
```

---

#### 步骤 10：跑全量 /test 确认全绿

```text
devkit ▸ /test
```

**屏幕显示**：

```text
[14:33:40] ▸ test.run   cases=3

  ✓ basic-ai-coding-assistants            3.0s
  ✓ empty-keywords-should-error           1.4s
  ✓ columns-order-stable                  2.1s

  汇总：3 passed · 0 failed   总耗时 6.5s
```

---

#### 步骤 11：/diff 复核全部反馈对应的修改

```text
devkit ▸ /diff --since=submit
```

**屏幕显示**（以"上次提交"为基线）：

```text
[14:34:02] ▸ diff.summary    base=rev_312 (v0.1.0)

  agent.yaml                              +8 / -0   (描述补示例)
  tools/web_search.tool.yaml              +5 / -0   (allowed_hosts)
  .trismind/policy.yaml                   +6 / -0   (default deny)
  skills/table_composer.skill.yaml        +6 / -3   (columns 顺序)
  test/cases/columns-order-stable.*       +14 / -0  (新增测试)

  Total: 5 files  +39 / -3

  对应反馈：
    [1] blocker  ✓ tools/web_search + policy        已修
    [2] blocker  ✓ table_composer + 新测试            已修
    [3] minor    ✓ agent.yaml examples              已修

  Suggested:
    /submit --bump patch    bump 到 0.1.1 并重新提交
```

---

#### 步骤 12：/submit --bump patch 二次提交

```text
devkit ▸ /submit --bump patch
```

**屏幕显示**（向导预填）：

```text
[14:34:55] ▸ submit.wizard

┌─ 提交审核（迭代）─────────────────────────────────────┐
│                                                        │
│  上一版本   v0.1.0  (rev_312, changes_requested)       │
│  目标版本 ▸ v0.1.1   (--bump patch)                    │
│                                                        │
│  Release note ▸                                        │
│  │ - 修复 web_search 域名白名单（reviewer [1]）       │
│  │ - 修复 columns 顺序不稳定 + 加测试（reviewer [2]） │
│  │ - 补充使用示例（reviewer [3]）                      │
│                                                        │
│  关联审核 ▸ rev_312 (auto-link)                        │
│                                                        │
│  预检：                                                │
│   ✓ doctor   ok                                        │
│   ✓ tests    3/3 passed                                │
│   ✓ feedback 3/3 addressed                             │
│   ✓ secrets  no plaintext leaked                       │
│                                                        │
│  Enter 提交   Esc 取消                                 │
└────────────────────────────────────────────────────────┘
```

Alice 回车：

```text
[14:35:20] ▸ submit.uploading        bundle=438 KB
[14:35:24] ✓ submit.uploaded
            bundle_id   sub_8c01...
            review_id   rev_318  (linked to rev_312)
            queue       fast (修订重审，预计 30-60min)

[14:35:24] ✓ submit.done
            project   market-research-agent
            version   0.1.1
            status    pending_review (revision)
```

**Topbar 变化**（review badge 更新）：

```text
... · review:pending(rev_318)
```

---

#### 步骤 13：/review --watch 监控审核状态

```text
devkit ▸ /review --watch
```

**屏幕显示**（每 30s 刷一次，状态流动条）：

```text
[14:35:50] ▸ review.watch     rev_318
            polling every 30s  · Esc 退出

  14:35:50  in_queue         position 1/4
  14:36:20  reviewing        bot pass...
  14:38:50  reviewing        human-r3 reviewing...
  14:42:21  ✓ APPROVED       rev_318
            published        market-research-agent v0.1.1
            store url        https://store.trismind.dev/agents/market-research-agent
            (Bell 响起 · 终端 badge 闪烁)
```

**Topbar 终态**：

```text
TrisMind DevKit · market-research-agent · sess_001 · ws_001(append) · published v0.1.1
Online · alice@example.com · IDE: VSCode ✓ · ctx 56% · $0.21
```

**Statusbar**：

```text
-- INSERT --   ✓ approved & published v0.1.1
```

**下一步建议**：

```text
Suggested:
  /agent page                         在浏览器查看上架页
  /run "..."                          继续验证已发布版本
  /new                                开发下一个 Agent
  /exit                               退出
```

J2 完成：从收到反馈、离线开发、IDE 协作、误操作回滚、session 恢复、网络重连，到二次提交并通过审核。

---


## 24. 命令作用域系统与交互补充说明（v0.4 补充）

> 本章是对 v0.4 设计文档的重要补充，澄清命令作用域、层级导航、键位、路径补全等细节。

### 24.1 命令作用域分层

DevKit 有三个作用域层，命令只在合法作用域内响应，跨域调用给出引导错误：

| 作用域 | 描述 | 进入方式 |
|---|---|---|
| **全局层（Global）** | 未绑定任何项目 | 启动后默认 |
| **项目层（Project）** | 已打开/新建 Agent 项目 | `/new` `/open` `/resume` 进入 |
| **运行层（Run）** | `/run` 正在执行中 | `/run` 触发 |

**全局层可用命令**（在项目层/运行层也可用）：
```
/login  /register  /logout
/status  /help  /version  /upgrade
/config  /theme  /search  /alias
/new  /open                      ← 全局层主要入口
/exit  /quit                     ← 退出到上一层（全局层退出整个程序）
```

**项目层新增命令**（进入项目后才可用）：
```
/run  /test  /build
/edit  /init  /doctor  /env
/skill  /tool  /prompt
/mcp  /plan
/diff  /submit  /review
/resume  /fork  /rewind  /compact
/context  /artifacts  /export  /delete
/ide  /diff  /close              ← /close 退出当前项目，回到全局层
```

**运行层新增命令**（/run 进行中才有意义）：
```
/approve  /reject  /skip
普通文本输入  ← 追加为下一轮 prompt
```

**运行层禁用命令**（/run 进行中不可用，给出引导）：
```
/submit  /build  /test  /edit  /doctor
```

### 24.2 /exit 与 /close 的层级语义

v0.4 补充：退出命令应退出**当前层级**，而不是始终退出整个程序：

| 当前层级 | `/exit` 或 `Ctrl+D` 行为 |
|---|---|
| 运行层（run 进行中）| 等同 Ctrl+C，中断 run，回到项目层 |
| 项目层 | 保存 session 状态，回到全局层（显示无项目 banner）|
| 全局层 | 退出整个程序 |

新增命令：
- `/close` — 关闭当前项目，回到全局层（不退出程序）
- `/exit` 在项目层 = `/close`

### 24.3 /open 命令语义澄清

`/open` 有两种用途，通过参数类型区分：

**全局层/项目层**：`/open` 无参数 → 打开项目选择器（最近项目列表）
**项目层**：`/open <file-path>` → 在 IDE 或 $EDITOR 中预览文件，支持路径补全

**不合法的调用**：
- `/open agent.yaml` 在全局层 → 提示"需要先打开项目"
- `/open` 在全局层无项目时 → 显示最近项目列表（同 §8.2）

### 24.4 NORMAL 模式键位修订

以下修订覆盖 §3.4：

```text
基本移动        j / ↓          下一项（向下）
                k / ↑          上一项（向上）
                gg / G          顶部 / 底部
                Ctrl+D / Ctrl+U 半屏向下 / 向上
展开折叠        Enter / o       展开当前 OP（有 sections 时）
                c               折叠当前 OP
                Esc             折叠当前 OP 并回 INSERT
跳转            E               下一个错误 ✗
                Shift+E         上一个错误 ✗
                W               下一个警告 ⚠
                T               打开当前光标处 OP 的 trace 引用
搜索            /pattern        增量搜索，Enter 确认，Esc 取消
                n / N           下/上一个匹配
ex 命令         :w <path>       导出 trace
                :diff           打开 diff
                :q              回到 INSERT
帮助            ?               显示键位 cheat-sheet
```

**光标高亮规则**：当前选中 OP 用明显的绿色背景 + 白色文字区分（非仅前缀符号）。

### 24.5 workspace 与 session 选择器（/run 时）

`/run` 无参数时，**先显示选择器**，再执行：

```text
Select session:
  ● sess_042   "上次跑通的 prompt..."  ctx 41%  ws_008    2h ago  ← 默认选中
  ○ sess_017   "首次运行..."           ctx 78%  missing   1 day ago
  + New session (新建 session)

  ↑↓/jk 移动   Enter 选中   Tab 展开详情   Esc 取消
```

选定 session 后，显示 workspace 选择器：

```text
Select workspace:
  ● ws_008   append   12 artifacts   2h ago  ← 默认选中（上次使用的）
  ○ ws_003   write    4 artifacts    yesterday
  + New workspace (append)
  + New workspace (write)

  ↑↓/jk 移动   Tab 切换 append/write 模式   Enter 确认
```

**默认行为**：第一个选项永远是"上次使用的"，直接回车即可沿用。

### 24.6 路径参数自动补全

所有接受文件/目录路径的参数都应支持 Tab 补全，补全规则与 `@` 前缀相同：

- `/open <path>` — 项目内文件路径补全
- `/edit <path>` — 同上
- `/export trace <path>` — 输出路径补全（可输入新路径）
- `/run @<path>` — 已支持（§5.1）

补全触发：输入路径前缀后按 Tab 或继续输入自动弹出下拉。

### 24.7 错误定位修订（E 键）

NORMAL 模式 E 键跳转时：
1. 当前光标位置之后的下一个 `✗` OP
2. 若光标已在最后一个 `✗` OP，循环跳回第一个
3. 跳转后当前 OP 自动展开（显示完整诊断）
4. 无错误时底部显示 `No errors found`

T 键打开 trace：
1. 找到当前光标 OP 的 `trace_ref` 字段
2. 已连 IDE → IDE 打开
3. 否则 → `$EDITOR` 打开
4. 无 trace_ref → 显示 `No trace reference for this OP`

---


## 修订记录

- v0.4（2026-05-31）：心智模型重构 —— 页面化 → REPL；二模 → 双模（INSERT/NORMAL，取消 PLAN）；**完全取消 AI 辅助开发能力**，DevKit 退回纯工程化工具链（骨架/运行/测试/提交/trace/MCP）；`/update` 合并入 `/submit`；命令补全 UI 细化；启动方式扩展（cwd 识别 + `--resume`）；中断恢复语义分层；Bell + 通知；`/configure` 删除（拆分为 `/init` `/doctor` `/edit`）；Waterfall 视觉脱离 P05 原型风格；统一错误模板；**新增 §23 典型开发者旅程**（开发者手动编辑流程）。
- v0.3（2026-05-31）：初步交互设计重构版（被本版替换）。
