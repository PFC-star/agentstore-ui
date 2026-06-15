# DevKit 产品交互设计

文档版本：v0.4.2（交互规范 - 2026-06-10 修订版）
产品版本：trismind v0.5.1（banner / 提示符中显示的发行版本）
日期：2026-06-10
状态：心智模型重构版 · 对齐 Claude Code / Codex / Vim 体验范式 · 与《devkit 产品设计文档总纲 V2》对齐

**v0.4.2 主要修订**（2026-06-10）：
- 权限控制策略统一为 auto_allow/user_confirm/deny 三级
- 明确 agent.yaml 自动生成与可编辑边界
- Tool/Skill 源码与引用分离，完善项目结构
- Workspace 模式重构为 versioned/direct/readonly
- 删除独立 /plan 命令，整合到 /run 参数
- 完善 Prompts 管理命令体系
- 瀑布流设计优化（删除 sub_ops，简化 OPs）
- MCP 命令归入 /tool 子命令体系
- 统一使用 market-research-agent 作为示例项目

> 本文是 DevKit 终端产品的**唯一交互规范**：终端心智、模式系统、命令、补全、Waterfall、批准操作、Plan 审阅、测试/提交/审核交互、键位、端到端旅程均以本文为准。
> **产品心智与能力语义**（产品定义、Agent Package 能力模型、权限/鉴权/TDC 语义、Trace 语义、一期范围）以《devkit 产品设计文档总纲 V2》为上位文档。两者冲突时：交互以本文为准，心智与能力语义以总纲 V2 为准。
> 新增主流程阶段、新页面级模块、新云端协作 / 发布 / 分发 / 存储生命周期 / 身份分层能力，需先单独确认再写入本文。

> **术语对齐**：本文用 `approval` / `approval_required` / `external_write` 等词描述运行期的确认拦截。它们与总纲 V2 的控制策略一一对应：凡命中“需用户确认”的规则即 V2 的 `user_confirm`，自动放行即 `auto_allow`，拒绝即 `deny`。风险评估可以作为平台内部判断依据，但不作为开发者配置、命令交互或 Waterfall 展示的主轴。详见 §13.1A。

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
- **不做任何 AI 辅助开发能力**（不做 AI 改文件、不做 AI 提案、不做 AI 修复测试、不做 `/ai` 命令）。DevKit 只提供 Agent 工程骨架、运行、测试、提交、查 trace、改 mcp/auth 等纯工具能力，所有 agent.yaml / skill / tool / prompt 内容由开发者直接编辑或用 `$EDITOR` 编辑

---

## 2. 心智模型与界面骨架

### 2.1 三区布局（永久成立）

```text
┌─────────────────────────────────────────────────────────────────────┐
│ TrisMind DevKit · market-research-agent · sess_042 · ws_008:v      │  ← Topbar (固定)
│ Online · dev@example.com · ctx 41% · $0.12 · plan:locked            │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   [09:42:00] ✓ session_start  project=market-research-agent          │
│   [09:42:00] ✓ prompt_rendered  scope=agent layers=7                 │  ← Stream (滚动)
│   [09:42:00] ▸ knowledge_retrieval  top_k=8 hits=6                   │
│   [09:42:01] ✗ mcp.github.create_issue  CONNECTION_REQUIRED          │
│   [09:42:01] ⏸ approval.required Allow GitHub auth? [y/n]            │
│                                                                      │
├─────────────────────────────────────────────────────────────────────┤
│ -- INSERT --                                                         │  ← Statusbar
│ devkit ▸                                                       _    │  ← Inputbar
└─────────────────────────────────────────────────────────────────────┘
```

| 区域 | 永久内容 | 例外 |
|---|---|---|
| **Topbar** | 项目 / session / workspace + 在线状态 / 账号 / context% / cost / plan_control 档位 | 第一次启动且未识别到项目时仅显示账号与版本 |
| **Stream** | 时间戳 + 状态符号 + OP 名 + summary，可展开为 Waterfall 详情 | 启动 banner 一次性显示，滚走不回 |
| **Statusbar** | 当前模式（INSERT / NORMAL）+ 当前 plan_control 档位 + 当前可用键位摘要 | — |
| **Inputbar** | `devkit ▸` 提示符 + 实时高亮 + 内联补全下拉 | 命令运行中变 `devkit ⏳`，可 `Ctrl+C` 中断；Run 进行中可继续输入追加 prompt（多轮对话） |

**Topbar 字段动态更新规则**：

| 字段 | 更新频率 | 触发条件 | 色彩规则 |
|---|---|---|---|
| 项目名 | 静态 | 仅在 `/new` `/open` 时变化 | 白色 |
| session | 静态 | 仅在 `/run` 新建或 `/resume` 时变化 | 白色 |
| workspace | 静态 | 仅在 `/run --workspace` 时变化 | 白色，mode 用单字母标注 `ws_008:v`（versioned）/ `ws_003:d`（direct）/ `ws_001:r`（readonly） |
| 在线状态 | 实时 | 网络状态变化时立即更新 | `Online` 绿 / `Offline` 红 |
| 账号 | 静态 | 仅在 `/login` `/logout` 时变化 | 白色 |
| ctx% | 延迟 | 每次 OP 结束后更新（不实时） | <50% 绿 / 50-75% 黄 / >75% 红 |
| cost | 延迟 | 每次 OP 结束后累加（不实时） | 白色，session 级累计 |
| plan_control | 静态 | 仅在 `/run --plan` 或 `/config set run.default_plan_control` 时变化 | `none` 灰 / `locked` 蓝 / `editable` 黄 |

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

#### 3.2.1 切换方式

**快捷键切换**（在 NORMAL 模式）：

```text
Shift+P       循环切换档位 none → locked → editable → none
```

按下 `Shift+P` 后，Topbar 的 `plan:` 标记立即切换，同时 Stream 中输出一条提示：

```text
[14:32:15] ✓ plan_control.changed   locked → editable
            影响范围：从下次 /run 开始生效
            本 session 内已运行的 plan 不受影响
```

**命令切换**（在 INSERT 模式）：

```text
/run --plan editable           本次 run 临时用 editable
/run --plan none               本次 run 临时关闭 plan
/run --plan locked             本次 run 临时用只读 plan
/config set run.default_plan_control editable   设置项目默认档位
/config show run.default_plan_control           查看当前默认档位
```

**命令面板切换**（`/run --plan` 未给值时进入交互选择）：

```text
devkit ▸ /run --plan

[14:33:02] ▸ plan_control.select

  当前档位：locked（项目默认）
  
  选择新档位：
  
  > ○ none       直接执行，不产出 plan             适合快速试跑
    ● locked     产出只读 plan，自动执行            当前档位
    ○ editable   产出可编辑 plan，需手动批准        严格可控
  
    ↑↓/jk 移动   Enter 确认   Esc 取消   p 快捷键切换
  
  档位说明：
    - none：Agent 收到 prompt 后直接执行，Waterfall 即时出 OP
    - locked：先产出 plan 摘要（只读），然后自动执行
    - editable：先产出 plan，暂停等开发者审阅/编辑，/approve 后执行
    
  作用范围：
    本次 /run。若要修改项目默认，请使用 /config set run.default_plan_control <档位>
```

选中后：

```text
[14:33:08] ✓ plan_control.changed   locked → editable
            Topbar 已更新：plan:editable
            本次 /run 将使用可编辑 plan
```

#### 3.2.2 /run 不带 prompt 时的行为

**重要规则**：`/run` 不加 prompt 时，**只进入 session（恢复或新建），不触发瀑布流执行**。需要开发者主动输入 prompt 才开始执行：

```text
devkit ▸ /run

[14:35:10] ▸ session.resume   sess_042
            workspace   ws_008 (versioned)
            plan        locked（当前档位）
            
            等待输入 prompt 启动瀑布流...

devkit ▸ 输入行业=AI编程助手 关键词=Cursor,Copilot,Claude Code

[14:35:20] ▸ run.start   ...（开始执行）
```

这避免了无意触发执行，也让 `/run` 成为"进入 session"的轻量入口。

#### 3.2.3 档位优先级与持久化

档位优先级（从高到低）：

1. `/run --plan <档位>`（本次 run 临时覆盖）
2. `/config set run.default_plan_control <档位>`（项目默认，写入 `.trismind/config.toml`）
3. `.trismind/config.toml` 的 `[run] default_plan_control = "locked"`（项目默认）
4. 内置默认（`locked`）

持久化规则：

- `/run --plan <档位>` 仅影响本次 run，不写盘
- 项目级默认在 `.trismind/config.toml` 中配置，可通过 `/config set run.default_plan_control <档位>` 或 `/edit .trismind/config.toml` 修改

默认档位：项目首次创建为 `locked`（既保可观测又不拖慢节奏）。

editable 档位的交互详见 §13.2 Plan 审阅块。

#### 3.2.4 复杂任务模式（Kiro 机制，仅 editable 档启用）

**设计原则**：复杂任务模式是 `editable` 档的增强能力，向下兼容 `none` / `locked` 档（它们不感知此功能）。

当 `plan_control = editable` 时，Agent 可选择性地将任务拆解为**三阶段流程**（Requirement → Design → Task），供开发者逐阶段审阅和调整：

**默认运行档位**：进入 `editable` 后，本次 run 的 `capability_tier` 默认提升为 `advanced`，除非开发者显式传入 `/run --capability basic --plan editable`。这样保证三阶段拆解、计划编辑、单步执行和 Trace 展开都有足够的资源预算。若项目默认是 `auto`，则 `editable` 直接判定为 `advanced`。

**三阶段定义**：

| 阶段 | 含义 | 产物 | 开发者动作 |
|---|---|---|---|
| **Requirement** | 需求澄清与目标确认 | 需求文档（inputs / outputs / constraints） | 审阅、补充、修正 |
| **Design** | 方案设计与步骤规划 | 设计文档（approach / steps / tools / data flow） | 审阅、调整、删步、加步 |
| **Task** | 具体执行任务序列 | 可执行 plan.yaml（与 §13.2 格式一致） | 逐步执行、单步调试 |

**触发条件**（Agent 自主判断）：

- 用户输入模糊、缺少关键信息 → 进入 Requirement 阶段
- 任务复杂度高（预估步骤 > 5）→ 进入 Design 阶段
- 标准任务 → 直接进入 Task 阶段（与 `locked` 档一致）

**阶段流转**：

```text
[14:40:10] ▸ run.start   plan_control=editable
[14:40:12] ⏸ requirement_phase   waiting for review

┌─ 需求澄清（Requirement Phase）────────────────────────────┐
│                                                            │
│  用户输入："做一份竞品分析"                                │
│                                                            │
│  Agent 澄清：                                              │
│    1. 目标行业？（如：AI编程助手、云服务、电商SaaS）       │
│    2. 对比维度？（如：功能、定价、市场份额、用户评价）     │
│    3. 产出格式？（如：表格、报告、演示文稿）               │
│    4. 竞品范围？（如：列举具体产品名，或"行业前5名"）      │
│                                                            │
│  开发者操作：                                              │
│    在下方输入补充信息，或直接回答上述问题                  │
│    /approve req   进入下一阶段（Design）                   │
│    /reject        放弃本次 run                             │
│    /skip req      跳过需求阶段，直接进 Design              │
└────────────────────────────────────────────────────────────┘

devkit ▸ 行业=AI编程助手 对比=功能+定价+亮点 格式=Markdown表格 竞品=Cursor,Copilot,Claude Code

[14:41:05] ✓ requirement_confirmed
[14:41:06] ⏸ design_phase   waiting for review

┌─ 方案设计（Design Phase）─────────────────────────────────┐
│                                                            │
│  需求摘要：                                                │
│    输入：行业=AI编程助手  竞品=[Cursor, Copilot, Claude Code] │
│    输出：Markdown 表格（列：产品、功能、定价、亮点、链接） │
│                                                            │
│  设计方案：                                                │
│    1. 数据收集：                                           │
│       - 用 web_search 搜索每个产品的官网与评测            │
│       - 用 url_fetcher 读取官网详情                        │
│    2. 信息提取：                                           │
│       - 提取功能列表、定价方案、核心亮点                   │
│    3. 表格生成：                                           │
│       - 用 table_composer skill 生成 Markdown 表格         │
│       - 按列顺序：产品 > 功能 > 定价 > 亮点 > 链接        │
│    4. 质量校验：                                           │
│       - 检查引用完整性（每个产品需有官网链接）             │
│                                                            │
│  预估步骤：6 步（3 次搜索 + 3 次读取 + 1 次表格生成）     │
│  预估时长：~20s                                            │
│  预估成本：$0.08                                           │
│                                                            │
│  开发者操作：                                              │
│    j/k 选择步骤   e 编辑   d 删除   i 插入                │
│    /approve design   生成可执行 Task plan                 │
│    /back             回到 Requirement 重新澄清            │
│    /reject           放弃本次 run                          │
└────────────────────────────────────────────────────────────┘

devkit ▸ /approve design

[14:42:10] ✓ design_approved
[14:42:12] ⏸ task_phase   waiting for execution approval

┌─ 执行任务（Task Phase）───────────────────────────────────┐
│  （此处显示的是标准 plan.yaml 格式，与 §13.2 一致）        │
│                                                            │
│ > 1. tool      web_search  q="Cursor AI editor"           │
│   2. tool      web_search  q="GitHub Copilot"             │
│   3. tool      web_search  q="Claude Code CLI"            │
│   4. tool      url_fetcher url={from step 1}              │
│   5. tool      url_fetcher url={from step 2}              │
│   6. tool      url_fetcher url={from step 3}              │
│   7. skill     table_composer  format=markdown            │
│   8. validate  citation_coverage  min=3                   │
│   9. write     workspace/output/comparison-table.md       │
│                                                            │
│  j/k 选择   Enter 编辑参数   dd 删除   /approve 执行      │
│  /run step <n>       仅执行第 n 步                        │
│  /run from <n>       从第 n 步开始执行                    │
│  /back               回到 Design 重新规划                 │
└────────────────────────────────────────────────────────────┘

devkit ▸ /approve

[14:42:30] ✓ plan_approved   开始执行
[14:42:31] ▸ tool.web_search   ...（进入标准瀑布流，§13.1）
```

**模式切换 UI**（editable 档内的子模式切换）：

在 editable 档期间，可通过快捷键或命令在三阶段间跳转：

```text
NORMAL 模式快捷键：
  Shift+R     跳回 Requirement 阶段（需确认）
  Shift+D     跳回 Design 阶段（需确认）
  Shift+T     进入 Task 阶段（当前阶段完成后）

INSERT 模式命令：
  /back       回到上一阶段
  /skip req   跳过 Requirement，直接进 Design
  /skip design 跳过 Design，直接进 Task（使用 Agent 默认方案）
```

**向下兼容**：

- `plan_control = none / locked` 时，**不启用三阶段机制**，Agent 行为与旧版一致
- `plan_control = editable` 时，Agent 使用三阶段，默认 `capability_tier=advanced`
- 三阶段产物（requirement.yaml / design.yaml / plan.yaml）写入 `.trismind/runs/<run_id>/` 供审计

**退出 editable 的上下文压缩**：

当开发者 `/approve`、`/reject`、`/run --end` 或 `Ctrl+C` 中断 editable plan 时，DevKit 将三阶段内容压缩成一条 `plan_context_summary` 写入当前 session：

```text
[14:43:02] ✓ plan_context_compacted
            requirement  4 fields captured
            design       6 decisions captured
            task_plan    9 steps captured
            stored       .trismind/runs/run_20260610_001/plan_context_summary.md
```

压缩内容包含：用户补充输入、关键设计决策、被删除/修改的步骤、最终 plan、未执行原因（如 reject / interrupt）。后续多轮 prompt 和 `/resume` 只注入摘要，不把完整 `requirement.yaml` / `design.yaml` / `plan.yaml` 全量塞入上下文；完整文件仍可通过 Trace 打开。

**与 Kiro 的对照**：

| Kiro 概念 | DevKit 对应 | 差异 |
|---|---|---|
| 需求理解 | Requirement Phase | Kiro 用独立页面；DevKit 用 TUI 内块 |
| 方案设计 | Design Phase | Kiro 展示流程图；DevKit 展示步骤列表 |
| 任务执行 | Task Phase | Kiro 用看板；DevKit 用 plan.yaml + Waterfall |
| 轻量 IDE | editable 档的 TUI 面板 + $EDITOR | Kiro 有独立 IDE；DevKit 纯终端 + $EDITOR 降级 |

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
TrisMind DevKit v0.5.1   dev@example.com · Online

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
| `/workspace upload` `/workspace download` | ✓ | ✗ |
| `/build` `/run` `/test`（本地） | ✓ | ✓ |
| `/run` 调用云端鉴权 MCP | ✓ | ✗ |
| `/submit` `/review` | ✓ | ✗ |
| `/usage` `/quota` 实时 | ✓ | 显示最后一次缓存 + 时间 |
| `/upgrade` 检查 | ✓ | 仅显示本地版本 |
| `/tool mcp auth` | ✓ | ✗ |

### 6.3 Topbar 在离线下的视觉

```text
TrisMind DevKit · market-research-agent · sess_042 · ws_008
Offline · last sync 2h ago · ctx 41%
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
  ☁ code-review-agent           cloud      not downloaded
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

云端项目下载流程：

```text
devkit ▸ /open

> ☁ code-review-agent     cloud     not downloaded

[10:02:40] ⏸ cloud.download_path
            Project exists in cloud but is not downloaded.
            Download path ▸ ~/agents/code-review-agent

            Enter confirm   Esc cancel

[10:02:44] ▸ cloud.download   code-review-agent
            target   ~/agents/code-review-agent
            size     1.8 MB

[10:02:48] ✓ cloud.downloaded
            local    ~/agents/code-review-agent
            state    local+cloud
```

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
| `/edit <file>` | 在 `$EDITOR` 中打开文件 | 由编辑器决定 |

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
  /tool mcp auth github              bind GitHub auth
  /edit test/cases/             添加 test case
```

---

## 10. 开发：手动编辑（DevKit 不提供 AI 辅助）

> **v0.4 完全取消 AI 辅助开发能力**。DevKit 只提供工程脚手架、运行、测试、提交等工具能力。agent.yaml、skill、tool、prompt、knowledge、test case 等所有内容由开发者直接编辑或借助 `$EDITOR` 完成。

### 10.1 编辑入口

```text
/edit                      # 在 $EDITOR 中打开项目根目录
/edit agent.yaml           # 在 $EDITOR 中编辑指定文件
/edit prompts/system.md
/edit skills/research_planner.skill.yaml
/edit tools/web_search.tool.yaml
```

所有编辑通过 `$EDITOR`（默认 vim，可通过环境变量 `EDITOR=` 覆盖）在终端内完成。

### 10.2 资源骨架生成（仅模板，不含 AI）

`/skill new <name>` / `/tool new <name>` / `/prompt new <name>` 用**内置模板**生成骨架文件（YAML schema 占位 + 文档片段），不调用任何模型。生成后开发者用 `/edit` 完成具体逻辑。

### 10.3 关于"AI"的话术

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
/prompt new <name>
/prompt edit <name>            # 等价 /edit prompts/<name>.md
/prompt remove <name>
/prompt render-preview <name>  # 用当前 mock 变量预览渲染结果
```

> 所有 `new` 命令只生成**静态骨架模板**（不调用任何模型）。骨架是占位 + 注释，业务逻辑由开发者 `/edit` 填写。

### 11.0 项目结构：源码与引用分离

DevKit 采用**源码与引用分离**的结构，区分"工具/技能定义"和"Agent 对工具/技能的引用"。

#### 11.0.1 完整项目结构

```text
market-research-agent/               # Agent Package 根目录
├── agent.yaml                       # Agent 定义（引用 skills/tools）
├── .trismind/
│   ├── config.toml                  # 运行配置
│   ├── policy.yaml                  # 权限策略
│   └── mcp.yaml                     # MCP server 配置
│
├── prompts/                         # Prompt 源码目录
│   ├── system.md                    # Agent 系统提示词
│   ├── industry-sop.md              # 行业 SOP
│   └── citation-rules.md            # 引用规范
│
├── skills/                          # Skill 源码目录
│   ├── research_planner/
│   │   ├── research_planner.skill.yaml    # Skill 定义文件
│   │   └── research_planner.md            # Skill 局部提示词
│   └── table_composer/
│       ├── table_composer.skill.yaml
│       └── table_composer.md
│
├── tools/                           # Tool 源码目录
│   ├── web_search/
│   │   ├── web_search.tool.yaml     # Tool 定义文件（http 工具）
│   │   └── README.md                # 工具说明文档（可选）
│   └── url_fetcher/
│       ├── url_fetcher.tool.yaml    # Tool 定义文件（custom 工具）
│       ├── url_fetcher.py           # 工具实现代码
│       └── README.md
│
├── knowledge/                       # 知识库目录
│   ├── industry-reports/
│   └── templates/
│
├── workspace/                       # 工作空间
│   ├── input/                       # 输入文件
│   ├── output/                      # 输出产物
│   └── temp/                        # 临时文件
│
└── test/                            # 测试用例
    └── cases/
```

#### 11.0.2 源码与引用的关系

| 组件类型 | 源码位置 | 引用位置 | 说明 |
|---------|---------|---------|------|
| **Skill** | `skills/<name>/<name>.skill.yaml` | `agent.yaml` 的 `skills.enabled` | Agent 通过 id 引用 Skill |
| **Tool (Custom)** | `tools/<name>/<name>.tool.yaml` | `agent.yaml` 的 `tools.custom` | Agent 通过 id 引用自定义工具 |
| **Tool (Builtin)** | 平台内置（不在项目中） | `agent.yaml` 的 `tools.builtin` | 只能控制启用/禁用，不能修改定义 |
| **Tool (MCP)** | `.trismind/mcp.yaml` | `agent.yaml` 的 `tools.mcp` | MCP server 配置与工具引用分离 |
| **Prompt** | `prompts/<name>.md` | `agent.yaml` 的 `prompts.*` | Agent 通过路径引用提示词文件 |

**核心原则**：
- **源码完整性**：每个 Skill/Tool 的源码目录包含完整的定义文件、代码实现、文档。
- **引用简洁性**：`agent.yaml` 只引用 id 或路径，不重复定义。
- **独立可移植**：`skills/<name>/` 和 `tools/<name>/` 可独立导出/导入/分享。
- **权限分离**：工具权限策略在 `.trismind/policy.yaml` 中统一配置，不在 tool.yaml 中硬编码。

#### 11.0.3 工具分类说明

DevKit 将工具统一分为三类（不再细分"网络相关工具"等子类）：

| 分类 | 说明 | 定义位置 | 权限可修改 |
|-----|------|---------|-----------|
| **Builtin** | 平台内置工具（如 `text_analyzer`、`markdown_renderer`） | 平台代码 | ❌ 不可修改 |
| **Custom** | 开发者自定义工具（HTTP API 或 Python 代码工具） | `tools/` 目录 | ✓ 可在 policy.yaml 配置 |
| **MCP** | 通过 MCP 协议接入的外部工具（如 GitHub MCP） | `.trismind/mcp.yaml` | ✓ 可在 policy.yaml 配置 |

**工具权限控制边界**：
- `agent.yaml` 中的 `tools.*` 字段**仅控制启用/禁用**，不控制权限。
- `agent.yaml` 不能限制工具的具体调用参数；参数边界由 Tool 源码 / `*.tool.yaml` schema / 开发者代码写死，运行期再由 `effective_policy` 校验路径、网络、鉴权与控制策略。
- **Builtin 工具权限由平台定义**，开发者无法覆盖（保障安全基线）。
- **Custom 和 MCP 工具权限可配置**，通过 `.trismind/policy.yaml` 设置网络、workspace、控制策略等。

---

### 11.1 Skill 模板（`/skill new <name>`）

`/skill new research_planner` 生成：

```text
[10:05:12] ✓ skill.scaffold   skills/research_planner/
                              ├ research_planner.skill.yaml
                              └ research_planner.md
```

`research_planner.skill.yaml` 骨架（占位字段对齐总纲 V2 §6.3.6 Skill 语义）：

```yaml
# skills/research_planner/research_planner.skill.yaml
id: research_planner
name: Research Planner
description: TODO 一句话说明这个 skill 做什么

prompt: research_planner.md          # 局部 Prompt / SOP

io:
  input:                             # 输入 schema（JSON Schema 子集）
    industry: { type: string, required: true }
    keywords: { type: array, items: string, minItems: 1 }
  output:
    items: { type: array }

steps:                               # 执行步骤定义（可选，用于复杂 skill）
  - id: collect
    type: tool_call
    tool: web_search
    description: 收集行业关键词相关信息
  - id: analyze
    type: reasoning
    description: 分析并去重数据
  - id: plan
    type: output
    description: 生成研究计划

tools:                               # 该 skill 可调用的工具 allowlist
  allow: [web_search, url_fetcher]

knowledge:                           # 可选：挂载的知识范围
  mounts: []

permissions:                         # 需要的能力权限（对齐 V2 能力权限表）
  required_capabilities: [web.read, workspace.read, workspace.write]

validates:                           # 产物校验规则（对齐 V2 §8 规则归属）
  - artifact: comparison-table.md
    required: true

preconditions: []                    # 可选：前置条件 / 短路校验
```

`research_planner.md` 骨架（局部 Prompt）：

```markdown
# Research Planner

## 目标
TODO 描述该 skill 的任务目标与 SOP。

## 输入
- industry: ...
- keywords: ...

## 步骤
1. TODO
2. TODO

## 输出要求
TODO 产物结构、引用要求、禁止项。
```

字段说明在 `/help schema skill` 中给出；保存后 DevKit `schema.validate` 校验。

### 11.2 工具开发（`/tool new <name>`）

`/tool new` 支持 `--kind http`（调用外部 HTTP API）或 `--kind custom`（开发者代码工具，code-as-schema）。

`/tool new web_search --kind http` 生成 `tools/web_search.tool.yaml`：

```yaml
# tools/web_search.tool.yaml
id: web_search
kind: http
description: TODO 工具用途

inputs:                              # 输入 schema
  query: { type: string, required: true }
  limit: { type: integer, default: 10 }

outputs:
  hits: { type: array }

http:
  endpoint: https://api.bing.microsoft.com/v7.0/search   # TODO
  method: GET
  auth: { env: BING_API_KEY }        # 引用式凭据，/env set 配置，不写明文

network:                             # 网络治理：默认 deny，显式 allow（对齐 V2 §6.5.4）
  allowed_hosts: [api.bing.microsoft.com]
  methods: [GET]

permissions:
  required_capabilities: [web.read]

errors:                              # 统一 Error as Observation 结构
  - code: NETWORK_ERROR
    retryable: true
timeout: 15s
audit_level: standard
```

`/tool new url_fetcher --kind custom` 生成 `tools/url_fetcher.tool.yaml`（code-as-schema）：

```yaml
# tools/url_fetcher.tool.yaml
id: url_fetcher
kind: custom
description: TODO
entry: tools/url_fetcher.py          # 代码入口；schema 由类型注解 + docstring 生成
export: [url_fetcher.fetch]
network:
  allowed_hosts: []                  # TODO 显式列出
  methods: [GET]
permissions:
  required_capabilities: [web.read]
timeout: 15s
audit_level: standard
```

- `kind=custom` 推荐**代码即 schema**：从函数类型注解与 docstring 生成 input/output schema，`/tool validate` 校验代码签名与声明一致。
- `auth` 一律用引用式凭据（`env:` / `connection_ref`），明文 token 会被 `/submit` 预检的 secret 扫描拦下。
- `network.allowed_hosts` 为空且 `kind` 会联网时，`/doctor` 与审核都会告警（PRD2 网络治理）。

### 11.3 导入操作

#### `/skill import <path>` — 导入外部 Skill

```text
devkit ▸ /skill import ./external/source_cleaner

[10:20:01] ▸ skill.import.inspect
            source     ./external/source_cleaner
            detected   source_cleaner.skill.yaml + source_cleaner.md
            license    Apache-2.0
            hash       sha256:1a2b...
```

命名冲突时：

```text
⚠ Skill "source_cleaner" already exists.

> ● Rename imported as source_cleaner_v2     (safe，推荐)
  ○ Replace local skill                       (irreversible, see /rewind)
  ○ Keep both with timestamp suffix
  ○ Cancel

  ↑↓/jk move   Enter confirm   Esc cancel
```

导入后写入来源摘要（source / version / hash / license / imported_as），并跑一次 `schema.validate`：

```text
[10:20:18] ✓ skill.imported   source_cleaner_v2
            from     ./external/source_cleaner
            license  Apache-2.0
            hash     sha256:1a2b...
            next     /edit skills/source_cleaner_v2/source_cleaner_v2.skill.yaml
```

- `Replace` 不可逆，但被覆盖内容进入 `/rewind` 历史，可回滚。
- license 缺失或不可识别时给 `⚠`，提交审核会被标记。
- 导入只落地文件，**不自动启用**；需在 `agent.yaml` 的 `skills:` 中显式加入。

#### `/tool import` 与 MCP 导入

工具的外部导入同 `/skill import`（冲突 / license / hash / 不自动启用规则一致）。MCP server 的导入（`/tool mcp add` 的 local / stdio / url 三种来源、export allowlist、鉴权绑定）见 §17.2。

---

### 11.4 @修饰器语法和使用规范

DevKit 支持通过 Python **@tool** 修饰器开发 Custom Tool，实现 **code-as-schema**：从函数签名的类型注解与 docstring 自动生成 input/output schema，无需手写 YAML schema 定义。

#### 11.4.1 基础语法

```python
from devkit.decorators import tool
from typing import List

@tool(
    name="web_search",
    description="搜索公开信息源并返回结果摘要",
    capabilities=["web.read"],
    network={"allowed_hosts": ["api.bing.com"], "methods": ["GET"]}
)
def search(query: str, limit: int = 10) -> List[dict]:
    """
    执行 web 搜索。
    
    Args:
        query: 搜索关键词
        limit: 返回结果数量上限（默认 10）
    
    Returns:
        搜索结果列表，每项包含 title、url、snippet
    """
    # 实现逻辑
    pass
```

**关键点**：
- `name`: 工具唯一 ID（必填，snake_case）
- `description`: 一句话说明工具用途（必填，供 Agent 理解何时调用）
- `capabilities`: 需要的能力权限列表（对齐总纲 V2 §6.5.2）
- `network`: 网络治理配置（默认 deny，显式 allow）
- 函数签名的类型注解（`str`, `int`, `List[dict]` 等）自动生成 schema
- docstring 的 Args / Returns 自动补充到 schema 的 description

#### 11.4.2 @tool 修饰器参数

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `name` | str | ✓ | 工具唯一标识符（snake_case） |
| `description` | str | ✓ | 一句话说明工具用途（供 Agent 选择工具时理解） |
| `capabilities` | List[str] | ✓ | 需要的能力权限（如 `["web.read", "workspace.write"]`） |
| `network` | dict | - | 网络治理配置（`allowed_hosts`, `methods`） |
| `workspace` | dict | - | Workspace 路径约束（`read_paths`, `write_paths`） |
| `timeout` | str | - | 超时时间（如 `"15s"`, `"2m"`，默认 `"30s"`） |
| `audit_level` | str | - | 审计级别（`"none"` / `"standard"` / `"detailed"`，默认 `"standard"`） |
| `retryable` | bool | - | 是否可重试（默认 `True`） |

#### 11.4.3 类型注解与 schema 生成

DevKit 支持的类型注解：

| Python 类型 | JSON Schema 类型 | 示例 |
|-------------|------------------|------|
| `str` | `string` | `name: str` |
| `int` | `integer` | `count: int` |
| `float` | `number` | `price: float` |
| `bool` | `boolean` | `verbose: bool` |
| `List[T]` | `array` with `items` | `tags: List[str]` |
| `Dict[str, T]` | `object` | `metadata: Dict[str, str]` |
| `Optional[T]` | `type` with `required: false` | `limit: Optional[int]` |
| `Literal["a", "b"]` | `enum: [a, b]` | `format: Literal["json", "yaml"]` |

**默认值处理**：
- 有默认值的参数 → schema 中 `required: false` + `default: <value>`
- 无默认值的参数 → schema 中 `required: true`

#### 11.4.4 完整示例：文件处理工具

```python
from devkit.decorators import tool
from typing import List, Optional, Literal
from pathlib import Path

@tool(
    name="file_processor",
    description="批量处理 Workspace 中的文件（读取、转换、输出）",
    capabilities=["workspace.read", "workspace.write"],
    workspace={
        "read_paths": ["workspace/input/**"],
        "write_paths": ["workspace/output/**"],
        "allow_overwrite": False
    },
    timeout="2m"
)
def process_files(
    input_pattern: str,
    output_format: Literal["json", "yaml", "csv"],
    filter_empty: bool = True,
    max_files: Optional[int] = None
) -> dict:
    """
    批量处理符合 pattern 的文件并输出到 workspace/output/。
    
    Args:
        input_pattern: 输入文件匹配模式（支持 glob，如 "*.txt"）
        output_format: 输出格式（json / yaml / csv）
        filter_empty: 是否过滤空文件（默认 True）
        max_files: 最多处理文件数（None 表示不限）
    
    Returns:
        处理结果摘要：processed_count、output_files、skipped_count
    """
    # 实现逻辑
    input_files = list(Path("workspace/input").glob(input_pattern))
    if max_files:
        input_files = input_files[:max_files]
    
    results = {
        "processed_count": 0,
        "output_files": [],
        "skipped_count": 0
    }
    
    for file in input_files:
        if filter_empty and file.stat().st_size == 0:
            results["skipped_count"] += 1
            continue
        
        # 处理文件并输出
        output_path = f"workspace/output/{file.stem}.{output_format}"
        # ... 转换逻辑 ...
        results["output_files"].append(output_path)
        results["processed_count"] += 1
    
    return results
```

**生成的 schema**（自动）：

```yaml
# 自动生成，无需手写
inputs:
  input_pattern: { type: string, required: true }
  output_format: { type: string, enum: [json, yaml, csv], required: true }
  filter_empty: { type: boolean, required: false, default: true }
  max_files: { type: integer, required: false }
outputs:
  processed_count: { type: integer }
  output_files: { type: array, items: string }
  skipped_count: { type: integer }
```

#### 11.4.5 网络工具示例

```python
from devkit.decorators import tool
import requests

@tool(
    name="api_fetcher",
    description="从指定 API 获取数据并解析为结构化对象",
    capabilities=["web.read"],
    network={
        "allowed_hosts": ["api.github.com", "api.openai.com"],
        "methods": ["GET", "POST"]
    },
    timeout="30s",
    audit_level="detailed"  # 高审计级别，记录完整请求/响应
)
def fetch_api(
    endpoint: str,
    method: Literal["GET", "POST"] = "GET",
    headers: Optional[dict] = None,
    body: Optional[dict] = None
) -> dict:
    """
    调用外部 API 并返回 JSON 响应。
    
    Args:
        endpoint: API 端点 URL（必须在 allowed_hosts 内）
        method: HTTP 方法（GET / POST）
        headers: 可选请求头
        body: 可选请求体（仅 POST）
    
    Returns:
        API 响应的 JSON 对象
    """
    # 网络治理会自动校验 endpoint 是否在 allowed_hosts 内
    response = requests.request(
        method=method,
        url=endpoint,
        headers=headers or {},
        json=body if method == "POST" else None,
        timeout=30
    )
    response.raise_for_status()
    return response.json()
```

#### 11.4.6 与 tool.yaml 的关系

使用 **@tool 修饰器**时：
1. `tool.yaml` 只需声明 `kind: custom` 和 `entry: <file.py>`
2. input/output schema **自动从代码生成**，不需要在 YAML 中重复定义
3. `network`、`workspace`、`capabilities` 可以在 @tool 或 tool.yaml 中定义（YAML 优先级更高）

**推荐分工**：
- **代码中（@tool）**：定义 schema（通过类型注解）、核心治理配置（network、workspace）
- **YAML 中（tool.yaml）**：补充元信息（version、author、license）、覆盖治理配置

示例 `tool.yaml`（配合 @tool）：

```yaml
# tools/file_processor.tool.yaml
id: file_processor
kind: custom
entry: tools/file_processor.py
export: [file_processor.process_files]

# 以下字段可选，覆盖 @tool 中的定义
version: 1.0.0
author: internal
license: MIT
audit_level: detailed  # 覆盖代码中的 "standard"
```

#### 11.4.7 验证与调试

开发完成后，使用以下命令验证：

```text
devkit ▸ /tool validate file_processor

[10:30:15] ▸ tool.validate   file_processor
            entry     tools/file_processor.py
            function  process_files

[10:30:16] ✓ schema.generated
            inputs    4 fields (input_pattern, output_format, filter_empty, max_files)
            outputs   3 fields (processed_count, output_files, skipped_count)

[10:30:16] ✓ workspace.checked
            read      workspace/input/** (allowed)
            write     workspace/output/** (allowed)

[10:30:16] ✓ tool.valid
```

**常见错误**：
- 类型注解缺失 → schema 生成失败
- `allowed_hosts` 为空但代码中有网络调用 → `/doctor` 告警
- `workspace` 路径与实际读写不一致 → 运行时权限拒绝

**调试技巧**：
- 使用 `/tool test <name> --dry-run` 查看生成的 schema
- 使用 `/run --trace detailed` 查看工具调用的完整参数与响应
- 使用 `/doctor` 检查权限配置完整性

---
### 11.5 tool.yaml / skill.yaml / agent.yaml 完整字段说明

本节提供三种配置文件的**完整字段清单**，包括必填/可选、类型、默认值、枚举范围和与总纲 V2 的对应关系。

---

#### 11.5.1 tool.yaml 完整字段

**适用范围**：Custom Tool（`kind: custom`）和 HTTP Tool（`kind: http`）

##### 核心字段

| 字段 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `id` | string | ✓ | - | 工具唯一标识符（snake_case） |
| `kind` | enum | ✓ | - | 工具类型：`custom` / `http` |
| `name` | string | - | `id` | 工具显示名称 |
| `description` | string | ✓ | - | 一句话说明工具用途（供 Agent 理解） |
| `version` | string | - | `"0.1.0"` | 语义化版本号 |
| `author` | string | - | `"internal"` | 作者标识 |
| `license` | string | - | - | 许可证（如 MIT、Apache-2.0） |

##### Custom Tool 专用字段

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `entry` | string | ✓ | Python 文件路径（相对于项目根，如 `tools/my_tool.py`） |
| `export` | List[string] | ✓ | 导出的函数列表（如 `[my_tool.process]`） |

##### HTTP Tool 专用字段

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `http.endpoint` | string | ✓ | API 端点 URL |
| `http.method` | enum | ✓ | HTTP 方法：`GET` / `POST` / `PUT` / `DELETE` |
| `http.auth` | object | - | 鉴权配置（见下文） |
| `http.headers` | dict | - | 静态请求头（如 `{"Content-Type": "application/json"}`） |
| `http.timeout` | string | - | 超时时间（默认 `"30s"`） |

**http.auth 结构**：

```yaml
auth:
  env: BING_API_KEY              # 从环境变量读取（推荐）
  # 或
  connection_ref: bing_conn      # 引用 .trismind/mcp.yaml 中的连接
```

##### Schema 字段（仅 HTTP Tool 需要手写）

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `inputs` | object | ✓ | 输入 schema（JSON Schema 子集） |
| `outputs` | object | ✓ | 输出 schema |

**inputs/outputs 子字段格式**：

```yaml
inputs:
  <param_name>:
    type: string | integer | number | boolean | array | object
    required: true | false
    default: <value>
    enum: [<value1>, <value2>]      # 可选，枚举约束
    items: <schema>                 # type=array 时必填
    properties: <schema>            # type=object 时必填
    minItems: <int>                 # array 约束
    maxItems: <int>
    minLength: <int>                # string 约束
    maxLength: <int>
```

##### 权限与治理字段

| 字段 | 类型 | 必填 | 说明 | 对应总纲 V2 |
|------|------|------|------|-------------|
| `permissions.required_capabilities` | List[string] | ✓ | 需要的能力权限 | §6.5.2 能力权限 |
| `network.allowed_hosts` | List[string] | - | 允许的域名白名单 | §6.5.4 权限策略 |
| `network.methods` | List[enum] | - | 允许的 HTTP 方法（`GET`/`POST`/`PUT`/`DELETE`） | §6.5.4 |
| `workspace.read_paths` | List[string] | - | 可读路径（glob 模式，如 `workspace/input/**`） | §6.5.4 |
| `workspace.write_paths` | List[string] | - | 可写路径 | §6.5.4 |
| `workspace.allow_overwrite` | boolean | - | 是否允许覆盖已有文件（默认 `false`） | §6.5.4 |

##### 运行控制字段

| 字段 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `timeout` | string | - | `"30s"` | 超时时间（如 `"15s"`, `"2m"`） |
| `audit_level` | enum | - | `"standard"` | 审计级别：`none` / `standard` / `detailed` |
| `retryable` | boolean | - | `true` | 失败时是否可重试 |
| `errors` | List[object] | - | - | 错误码定义（Error as Observation） |

**errors 结构**：

```yaml
errors:
  - code: NETWORK_ERROR
    retryable: true
    message: "网络请求失败"
  - code: AUTH_FAILED
    retryable: false
    message: "鉴权失败，请检查凭据"
```

##### 完整示例：Custom Tool

```yaml
# tools/file_processor.tool.yaml
id: file_processor
kind: custom
name: File Processor
description: 批量处理 Workspace 中的文件
version: 1.0.0
author: internal
license: MIT

entry: tools/file_processor.py
export: [file_processor.process_files]

permissions:
  required_capabilities:
    - workspace.read
    - workspace.write

workspace:
  read_paths:
    - workspace/input/**
  write_paths:
    - workspace/output/**
  allow_overwrite: false

timeout: 2m
audit_level: standard
retryable: true
```

##### 完整示例：HTTP Tool

```yaml
# tools/web_search.tool.yaml
id: web_search
kind: http
name: Web Search
description: 搜索公开信息源
version: 1.0.0
author: internal

http:
  endpoint: https://api.bing.microsoft.com/v7.0/search
  method: GET
  auth:
    env: BING_API_KEY
  timeout: 15s

inputs:
  query:
    type: string
    required: true
    minLength: 1
    maxLength: 500
  limit:
    type: integer
    required: false
    default: 10
    enum: [5, 10, 20, 50]

outputs:
  hits:
    type: array
    items:
      type: object
      properties:
        title: { type: string }
        url: { type: string }
        snippet: { type: string }

permissions:
  required_capabilities:
    - web.read

network:
  allowed_hosts:
    - api.bing.microsoft.com
  methods:
    - GET

audit_level: detailed
```

---

#### 11.5.2 skill.yaml 完整字段

**适用范围**：Skill（组合多个 Tool 的复合能力）

##### 核心字段

| 字段 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `id` | string | ✓ | - | Skill 唯一标识符 |
| `name` | string | - | `id` | Skill 显示名称 |
| `description` | string | ✓ | - | 一句话说明 Skill 用途 |
| `version` | string | - | `"0.1.0"` | 版本号 |
| `author` | string | - | `"internal"` | 作者 |

##### Prompt 与 SOP

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `prompt` | string | ✓ | 局部 Prompt 文件路径（如 `research_planner.md`） |

##### Schema 字段

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `io.input` | object | ✓ | 输入 schema（同 tool.yaml 的 inputs 格式） |
| `io.output` | object | ✓ | 输出 schema |

##### 执行步骤（可选）

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `steps` | List[object] | - | 执行步骤定义（用于复杂 skill 的流程说明） |
| `steps[].id` | string | ✓ | 步骤唯一标识 |
| `steps[].type` | enum | ✓ | 步骤类型：`tool_call` / `reasoning` / `output` |
| `steps[].tool` | string | - | 调用的工具 id（仅当 type=tool_call 时） |
| `steps[].description` | string | ✓ | 步骤说明 |

##### 工具与依赖

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `tools.allow` | List[string] | ✓ | 该 Skill 可调用的工具白名单（tool id 列表） |
| `knowledge.mounts` | List[string] | - | 挂载的知识库范围（如 `["docs/**", "api-ref/**"]`） |

##### 权限与产物

| 字段 | 类型 | 必填 | 说明 | 对应总纲 V2 |
|------|------|------|------|-------------|
| `permissions.required_capabilities` | List[string] | ✓ | 需要的能力权限 | §6.5.2 |
| `validates` | List[object] | - | 产物校验规则 | §8 测试与质量 |

**validates 结构**：

```yaml
validates:
  - artifact: comparison-table.md
    required: true
    schema: markdown_table          # 可选，指定格式校验
  - artifact: summary.json
    required: true
    schema: json
```

##### 完整示例

```yaml
# skills/research_planner/research_planner.skill.yaml
id: research_planner
name: Research Planner
description: 行业竞品研究与对比表生成
version: 1.0.0
author: internal

prompt: research_planner.md

io:
  input:
    industry:
      type: string
      required: true
      description: 目标行业（如 "AI编程工具"）
    keywords:
      type: array
      items: string
      minItems: 1
      description: 关键词列表
    depth:
      type: string
      enum: [quick, standard, deep]
      default: standard
      description: 研究深度

  output:
    comparison_table:
      type: string
      description: Markdown 格式的对比表文件路径
    summary:
      type: object
      properties:
        competitors_count: { type: integer }
        sources_count: { type: integer }

tools:
  allow:
    - web_search
    - url_fetcher
    - table_composer

knowledge:
  mounts:
    - industry-reports/**
    - market-data/**

permissions:
  required_capabilities:
    - web.read
    - workspace.read
    - workspace.write

validates:
  - artifact: comparison-table.md
    required: true
  - artifact: sources.json
    required: false

preconditions:
  - check: keywords.length >= 1
    message: "至少需要 1 个关键词"
```

---

#### 11.5.3 agent.yaml 完整字段

**适用范围**：Agent Package 根配置

##### 核心字段

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `id` | string | ✓ | Agent 唯一标识符（全局唯一） |
| `name` | string | ✓ | Agent 显示名称 |
| `description` | string | ✓ | 简短描述（1-2 句话） |
| `version` | string | ✓ | 语义化版本号 |
| `author` | string | ✓ | 作者或组织 |
| `license` | string | - | 许可证 |
| `tags` | List[string] | - | 分类标签（如 `["research", "productivity"]`） |

##### 角色与场景

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `role` | string | ✓ | Agent 角色定义（如 "行业研究分析师"） |
| `scenarios` | List[string] | - | 适用场景列表 |

##### 能力组合

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `prompts.system` | string | ✓ | 系统提示词文件路径（如 `prompts/system.md`） |
| `prompts.additional` | List[string] | - | 额外 Prompt 文件列表 |
| `skills.enabled` | List[string] | - | 启用的 Skill id 列表 |
| `tools.builtin` | List[string] | - | 启用的平台内置工具（**只能控制是否启用，不能修改权限**） |
| `tools.custom` | List[string] | - | 启用的自定义工具 |
| `tools.mcp` | List[string] | - | 启用的 MCP 工具（在 `.trismind/mcp.yaml` 中定义） |

**工具权限控制边界**：
- `tools.*` 字段仅控制工具是否启用（enabled/disabled），不控制具体参数和权限。
- **Builtin 工具权限不可修改**：平台内置工具的权限策略由平台定义，开发者无法覆盖。
- **Custom 工具和 MCP 工具权限可配置**：通过 `.trismind/policy.yaml` 设置网络、workspace 等权限策略。
| `knowledge.sources` | List[object] | - | 知识库挂载配置 |

**knowledge.sources 结构**：

```yaml
knowledge:
  sources:
    - path: knowledge/industry-reports/
      scope: public
      index_strategy: semantic
    - path: knowledge/internal-docs/
      scope: private
      index_strategy: keyword
```

##### 运行控制

| 字段 | 类型 | 必填 | 默认值 | 说明 | 对应总纲 V2 |
|------|------|------|--------|------|-------------|
| `run.default_mode` | enum | - | `"locked"` | plan_control 默认档：`none`/`locked`/`editable` | §7.1 |
| `run.capability_tier` | enum | - | `"basic"` | 运行能力档位：`basic`/`advanced` | §6.6 |
| `run.max_duration` | string | - | `"10m"` | 最大运行时长 | §6.6 |
| `run.max_cost` | string | - | `"$1.00"` | 最大成本限制 | §6.6 |

##### 展示与元信息

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `display.icon` | string | - | 图标路径（如 `assets/icon.png`） |
| `display.banner` | string | - | 横幅图路径 |
| `display.demo_prompts` | List[string] | - | 示例 Prompt 列表 |
| `region` | List[string] | - | 支持的地区（如 `["US", "EU", "CN"]`） |
| `compliance` | List[string] | - | 合规标签（如 `["GDPR", "SOC2"]`） |

##### 完整示例

```yaml
# agent.yaml
id: research_agent_v1
name: 行业研究助手
description: 自动完成竞品研究、数据收集与对比表生成
version: 1.0.0
author: internal-team
license: MIT
tags:
  - research
  - productivity
  - market-analysis

role: 行业研究分析师
scenarios:
  - 竞品对比分析
  - 市场调研报告生成
  - 产品功能矩阵整理

prompts:
  system: prompts/system.md
  additional:
    - prompts/industry-sop.md
    - prompts/citation-rules.md

skills:
  enabled:
    - research_planner
    - table_composer

tools:
  builtin:
    - text_analyzer
    - markdown_renderer
  custom:
    - web_search
    - url_fetcher
  mcp:
    - github_mcp

knowledge:
  sources:
    - path: knowledge/industry-reports/
      scope: public
      index_strategy: semantic
    - path: knowledge/templates/
      scope: public
      index_strategy: keyword

run:
  default_mode: locked
  capability_tier: advanced
  max_duration: 30m
  max_cost: $5.00

display:
  icon: assets/icon.png
  demo_prompts:
    - "对比 Cursor、GitHub Copilot、Claude Code 的功能与定价"
    - "生成 AI 编程工具市场调研报告"

region:
  - US
  - EU
  - CN

compliance:
  - GDPR
  - SOC2
```

**agent.yaml 自动生成与可编辑边界**：

- **自动生成部分**（`/init` 创建）：
  - `id`、`name`、`version`、`author` 基础元信息
  - `prompts.system` 路径（指向 `prompts/system.md`）
  - `run.default_mode`、`run.capability_tier` 默认值
  - `tools.builtin`、`tools.custom`、`tools.mcp` 空列表占位
  
- **开发者可编辑部分**（修改后 `/build` 时校验）：
  - 所有字段均可编辑
  - `skills.enabled`、`tools.*` 列表需对应实际存在的 skill/tool
  - `run.*` 字段需符合约束范围（如 `max_cost` 不超过配额限制）
  - `prompts.*` 路径需指向实际文件

- **不可编辑部分**（运行时覆盖）：
  - `effective_policy`（由 policy.yaml 和平台策略合成，不在 agent.yaml 中）
  - Builtin 工具的权限策略（平台定义，不可覆盖）

---

#### 11.5.4 字段与总纲 V2 的对应关系

| 配置字段 | 对应总纲 V2 | 说明 |
|----------|-------------|------|
| `permissions.required_capabilities` | §6.5.2 能力权限 | 必须使用标准能力权限枚举 |
| `network.allowed_hosts` | §6.5.4 权限策略 | 网络治理白名单 |
| `workspace.read_paths` / `write_paths` | §6.5.4 | Workspace 路径约束 |
| `run.default_mode` | §7.1 plan_control 三档 | none / locked / editable |
| `run.capability_tier` | §6.6 运行能力 | basic / advanced |
| `validates.artifact` | §8 测试与质量 | 产物校验规则归属 |
| `errors[].code` | §8 Error as Observation | 统一错误码结构 |

---
### 11.6 Prompt 体系模板结构

DevKit 采用**七层 Prompt 体系**，实现平台治理、企业策略、Agent 定义和局部 SOP 的分层组合。所有 Prompt 文件为 Markdown 格式，支持变量注入和条件渲染。

---

#### 11.6.1 完整 Prompt 分级体系（7层）

DevKit 采用**七层 Prompt 体系**，实现从平台治理到具体工具的分层组合。对齐总纲 V2 §6.1。

```text
最终 Prompt = L1 平台根系统提示词
            + L2 区域合规提示词
            + L3 企业治理提示词
            + L4 项目级提示词
            + L5 Agent 定义提示词
            + L6 Skill 局部提示词
            + L7 Tool 局部提示词
```

**完整分级关系**：

| 层级 | 名称 | 提供者 | 作用范围 | 典型内容 | 可覆盖性 | 存储位置 |
|-----|------|--------|----------|----------|----------|----------|
| **L1** | 平台根系统提示词 | 平台 | 所有 Agent | 基础能力边界、安全底线、通用规范 | ❌ 不可覆盖 | 平台内置 |
| **L2** | 区域合规提示词 | 平台 | 特定区域 | 地区法规、数据驻留要求 | ❌ 不可覆盖 | 平台内置 |
| **L3** | 企业治理提示词 | 企业管理员 | 企业内所有 Agent | 企业合规、品牌语气、审批流程 | ❌ 不可覆盖 | 企业配置 |
| **L4** | 项目级提示词 | 开发者 | 项目内所有 Agent | 项目通用规范、领域术语 | ✓ 可定制 | `.trismind/prompts/` |
| **L5** | Agent 定义提示词 | 开发者 | 当前 Agent | 角色、专业领域、工作方式 | ✓ 可定制 | `prompts/system.md` |
| **L6** | Skill 局部提示词 | 开发者 | 特定 Skill | Skill SOP、步骤、产物要求 | ✓ 可定制 | `skills/<name>/<name>.md` |
| **L7** | Tool 局部提示词 | 开发者 | 特定 Tool | 工具使用说明、参数约束 | ✓ 可定制 | `tools/<name>/prompt.md`（可选） |

**约束规则**：
- **上层优先**：L1 > L2 > L3 > L4 > L5 > L6 > L7，冲突时以上层为准
- **权限隔离**：下层不能授予工具权限或突破上层治理边界
- **动态注入**：L6/L7 仅在调用对应 Skill/Tool 时注入

**四层架构与七层的关系**（向后兼容）：

原文档描述的"四层"是简化视角，实际为七层的合并表达：
- **平台根系统提示词** = L1 + L2
- **企业治理提示词** = L3
- **Agent 定义提示词** = L4 + L5
- **Tool/Skill 局部提示词** = L6 + L7

---

#### 11.6.1A /prompt list 完整展示

`/prompt list` 显示全局可见 Prompt 的层级、来源、大小和变量数量。Skill / Tool 局部提示词只显示摘要，不展开正文，也不默认打印未触发的局部提示词内容。

```text
devkit ▸ /prompt list

[10:41:05] ✓ prompts.listed   7 layers, 6 files

┌─ Prompt 分层体系 ─────────────────────────────────────────────────────────────┐
│ 层级 │ 名称             │ 来源/路径                                      │ 状态       │
│ L1   │ 平台根系统提示词 │ builtin                                       │ locked     │
│ L2   │ 区域合规提示词   │ builtin:US                                    │ locked     │
│ L3   │ 企业治理提示词   │ org_12345                                     │ locked     │
│ L4   │ 项目级提示词     │ (未配置)                                      │ -          │
│ L5   │ Agent system     │ prompts/system.md                             │ 1.2KB 8v ✓ │
│ L5   │ 行业 SOP         │ prompts/industry-sop.md                       │ 0.8KB 3v ✓ │
│ L5   │ 引用规范         │ prompts/citation-rules.md                     │ 0.5KB 1v ✓ │
│ L6   │ Skill 局部摘要   │ 2 files (research_planner, table_composer)    │ dynamic    │
│ L7   │ Tool 局部摘要    │ (未配置)                                      │ dynamic    │
└───────────────────────────────────────────────────────────────────────────────┘

未绑定变量警告:
  ⚠ prompts/system.md:23  使用了未定义变量 {{context.foo}}

操作:
  /prompt edit <name>         编辑 Prompt
  /prompt new <name>          创建新 Prompt
  /prompt remove <name>       删除 Prompt
  /prompt render-preview <name>  预览渲染结果
```

**字段说明**：
- **KB**：文件大小（千字节）
- **v**：检测到的变量数量（如 `{{user.input}}`）
- **✓ valid / ⚠ warning / ✗ error**：模板语法检查结果
- **dynamic**：局部提示词只在对应 Skill/Tool 被调用时注入，`/prompt list` 只显示汇总行

**Skill 局部提示词不在全局 list 中显示详情**：
- Skill 提示词仅在调用对应 Skill 时动态注入
- `/prompt list` 仅显示摘要（文件名、大小、变量数）
- 要查看 Skill 提示词详情，使用 `/skill list` 或 `/prompt edit skills/<name>/<name>.md`

---

#### 11.6.2 四层 Prompt 架构（简化视角）

DevKit 支持 **Jinja2** 风格的变量注入和条件渲染。

##### 基础变量

| 变量 | 类型 | 说明 | 示例 |
|------|------|------|------|
| `{{user.input}}` | string | 用户当前输入的 prompt | "对比 Cursor 和 GitHub Copilot" |
| `{{user.name}}` | string | 用户显示名称 | "张三" |
| `{{user.id}}` | string | 用户 ID | "user_12345" |
| `{{workspace.path}}` | string | 当前 Workspace 路径 | "workspace/ws_042/" |
| `{{workspace.id}}` | string | Workspace ID | "ws_042" |
| `{{session.id}}` | string | Session ID | "sess_089" |
| `{{agent.name}}` | string | Agent 名称 | "行业研究助手" |
| `{{agent.version}}` | string | Agent 版本 | "1.0.0" |
| `{{plan_control}}` | enum | 当前 plan_control 档位 | "locked" / "editable" / "none" |
| `{{run.capability_tier}}` | enum | 运行能力档位 | "basic" / "advanced" |

##### 上下文变量

| 变量 | 类型 | 说明 |
|------|------|------|
| `{{context.turns}}` | integer | 当前 session 已执行轮数 |
| `{{context.cost}}` | string | 当前 session 已花费成本 |
| `{{context.artifacts}}` | List[string] | 已生成的 Artifact 文件列表 |
| `{{context.tools_used}}` | List[string] | 本轮已调用的工具列表 |

##### 使用示例

**prompts/system.md**:

```markdown
# 行业研究助手

你是一位专业的{{agent.name}}（版本 {{agent.version}}），擅长竞品分析与市场调研。

## 当前任务

用户输入：{{user.input}}

## Workspace

当前工作区：{{workspace.path}}
已有产物：
{% for artifact in context.artifacts %}
- {{artifact}}
{% endfor %}

## 执行要求

{% if plan_control == "editable" %}
请先生成详细的执行计划（包含数据来源、分析维度、产物结构），等待用户审阅批准后再执行。
{% elif plan_control == "locked" %}
请生成执行计划摘要（3-5 步），然后自动执行。
{% else %}
请直接执行任务，无需生成计划。
{% endif %}

{% if run.capability_tier == "advanced" %}
你可以使用多步骤推理、并行调用多个工具、生成复杂产物。
{% else %}
请保持任务简单，避免复杂的多工具编排。
{% endif %}
```

---

#### 11.6.3 条件渲染语法

##### if / elif / else

```markdown
{% if plan_control == "editable" %}
请先生成计划并等待批准。
{% elif plan_control == "locked" %}
请生成计划摘要并自动执行。
{% else %}
请直接执行任务。
{% endif %}
```

##### for 循环

```markdown
已启用的工具：
{% for tool in tools.enabled %}
- {{tool.name}}: {{tool.description}}
{% endfor %}
```

##### 变量存在性检查

```markdown
{% if context.artifacts %}
已有产物：
{% for artifact in context.artifacts %}
- {{artifact}}
{% endfor %}
{% else %}
当前 Workspace 为空。
{% endif %}
```

---

#### 11.6.4 Agent 定义提示词模板

**文件位置**：`prompts/system.md`（在 `agent.yaml` 中通过 `prompts.system` 引用）

**推荐结构**：

```markdown
# {{agent.name}}

## 角色定义

你是 {{agent.role}}，负责 {{agent.description}}。

## 核心能力

{% for skill in skills.enabled %}
- **{{skill.name}}**: {{skill.description}}
{% endfor %}

## 工作方式

### 输入理解

1. 仔细分析用户输入：{{user.input}}
2. 识别关键需求：目标、范围、深度、格式
3. 确认是否需要澄清（缺少必要信息时使用 `user.ask` 能力）

### 执行流程

{% if plan_control == "editable" %}
#### 计划审阅模式（当前）

1. **需求分析**：拆解用户需求为可验证子目标
2. **方案设计**：设计执行步骤、工具组合、数据流
3. **生成计划**：输出结构化执行计划（YAML 格式）
4. **等待批准**：暂停，等待用户审阅/编辑计划
5. **执行任务**：按批准的计划逐步执行
{% else %}
#### 标准执行模式（当前）

1. **需求分析**：快速理解用户意图
2. **直接执行**：调用工具、处理数据、生成产物
3. **增量输出**：边执行边输出中间结果
{% endif %}

### 产物要求

所有产物写入 {{workspace.path}}，文件命名遵循规范：
- 对比表：`comparison-table.md`
- 数据源：`sources.json`
- 摘要：`summary.md`

### 引用规范

- 外部信息必须标注来源（URL 或文档路径）
- 表格数据需注明更新时间
- 避免无依据的断言

## 边界与约束

- **不能做**：突破 workspace 路径限制、访问未授权域名、修改用户文件
- **需确认**：外发消息、删除文件、覆盖已有产物
- **自动允许**：读取 workspace、搜索公开信息、生成新文件

## 错误处理

- 工具调用失败 → 记录错误、尝试替代方案或降级
- 鉴权失败 → 提示用户配置凭据（`/env set <KEY>`）
- 权限拒绝 → 解释原因、建议调整 `policy.yaml`
```

---

#### 11.6.5 Tool/Skill 局部提示词模板

**文件位置**：`skills/<skill_name>/<skill_name>.md`（在 `skill.yaml` 中通过 `prompt` 引用）

**推荐结构**：

```markdown
# {{skill.name}}

## 目标

{{skill.description}}

## 输入

{% for param, schema in io.input.items() %}
- **{{param}}** ({{schema.type}}, {% if schema.required %}必填{% else %}可选{% endif %})
  {{schema.description}}
  {% if schema.default %}默认值：`{{schema.default}}`{% endif %}
{% endfor %}

## 执行步骤

### 1. 数据收集

使用 `web_search` 工具搜索关键词：{{input.keywords | join(", ")}}

搜索策略：
- 每个关键词执行 1 次搜索
- 每次返回 top 10 结果
- 过滤非官方来源

### 2. 内容提取

对每个搜索结果：
1. 使用 `url_fetcher` 获取页面内容
2. 提取关键信息：产品名称、功能列表、定价、用户评价
3. 记录来源 URL 和提取时间

### 3. 数据整理

将提取的信息整理为结构化对象：

```json
{
  "competitor": "产品名称",
  "features": ["功能1", "功能2"],
  "pricing": "定价信息",
  "source": "https://..."
}
```

### 4. 生成对比表

使用 `table_composer` 生成 Markdown 表格：

| 产品 | 核心功能 | 定价 | 来源 |
|------|----------|------|------|
| ... | ... | ... | ... |

输出到 {{workspace.path}}/comparison-table.md

## 输出

{% for param, schema in io.output.items() %}
- **{{param}}** ({{schema.type}})
  {{schema.description}}
{% endfor %}

## 异常处理

- 搜索无结果 → 扩展关键词、调整搜索策略
- URL 抓取失败 → 跳过该来源、记录到 `sources.json` 的 `failed` 列表
- 表格生成失败 → 降级为纯文本列表

## 质量标准

- 至少收集 3 个竞品的数据
- 每个竞品至少 3 个有效来源
- 对比表包含至少 5 个维度
- 所有数据标注来源 URL
```

---

#### 11.6.6 模板文件位置与加载顺序

**目录结构**：

```text
agent-package/
├── agent.yaml                    # 引用 prompts.system
├── prompts/
│   ├── system.md                 # Agent 定义提示词（核心）
│   ├── industry-sop.md           # 额外提示词（可选）
│   └── citation-rules.md         # 额外提示词（可选）
├── skills/
│   └── research_planner/
│       ├── research_planner.skill.yaml  # 引用 research_planner.md
│       └── research_planner.md          # Skill 局部提示词
└── tools/
    └── web_search.tool.yaml      # HTTP Tool 无需独立 Prompt
```

**加载顺序**（运行时）：

```text
1. 平台根系统提示词（自动注入，不在项目中）
2. 企业治理提示词（自动注入，不在项目中）
3. prompts/system.md（agent.yaml → prompts.system）
4. prompts/industry-sop.md（agent.yaml → prompts.additional[0]）
5. prompts/citation-rules.md（agent.yaml → prompts.additional[1]）
6. skills/research_planner/research_planner.md（调用 skill 时动态注入）
```

**变量作用域**：
- 全局变量（如 `{{user.input}}`、`{{workspace.path}}`）在所有层级可用
- 局部变量（如 `{{skill.name}}`、`{{input.keywords}}`）仅在对应层级可用

---

#### 11.6.7 调试与预览

##### 预览渲染结果

```text
devkit ▸ /prompt render-preview system

[10:40:10] ▸ prompt.render   prompts/system.md
            variables   user.input="对比 Cursor 和 Copilot"
                        workspace.path="workspace/ws_042/"
                        plan_control="locked"

[10:40:11] ✓ prompt.rendered

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
渲染结果预览（前 50 行）
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# 行业研究助手

你是一位专业的行业研究助手（版本 1.0.0），擅长竞品分析与市场调研。

## 当前任务

用户输入：对比 Cursor 和 Copilot

## Workspace

当前工作区：workspace/ws_042/
已有产物：（无）

## 执行要求

请生成执行计划摘要（3-5 步），然后自动执行。

你可以使用多步骤推理、并行调用多个工具、生成复杂产物。

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

##### 检查变量绑定

完整的 `/prompt list` 展示见 §11.6.1A。

`/prompt render-preview <name>` 保留，因为实现路径明确：
1. 解析 `<name>` 到 `prompts/<name>.md`，或解析显式路径。
2. 从 `agent.yaml`、`.trismind/config.toml`、当前 session、workspace、mock input 合成变量上下文。
3. 使用与运行期相同的模板引擎渲染单个 Prompt 文件。
4. 对 secret、token、connection_ref 做脱敏。
5. 输出前 50 行预览、变量绑定表、未绑定变量和语法错误。

该命令只预览单个 Prompt 文件，不模拟完整 L1-L7 最终 Prompt；完整运行期合成结果在 Waterfall 的 `prompt_rendered` OP 中查看。

##### 常见错误

| 错误 | 原因 | 解决方案 |
|------|------|----------|
| `TemplateError: undefined variable 'xxx'` | 使用了不存在的变量 | 检查变量名拼写，参考 §11.6.2 变量清单 |
| `TemplateError: unexpected end of template` | Jinja2 语法错误（如缺少 `{% endif %}`） | 检查所有 `{% if %}` 是否有对应的 `{% endif %}` |
| 渲染结果为空 | 条件渲染全部不满足 | 检查 `{% if %}` 条件是否正确 |
| 变量显示为 `{{user.input}}` 原文 | Prompt 文件未被识别为模板 | 确认文件扩展名为 `.md`，且在 `agent.yaml` 中正确引用 |

---

#### 11.6.8 最佳实践

##### 1. 保持 Agent 定义提示词聚焦

**不推荐**：在 `prompts/system.md` 中写 5000 字的详细 SOP

**推荐**：
- `prompts/system.md`：角色、核心能力、工作方式（500-1000 字）
- `skills/<name>/<name>.md`：具体 Skill 的详细 SOP（每个 500-1500 字）

##### 2. 善用条件渲染适配不同模式

```markdown
{% if plan_control == "editable" %}
<!-- editable 模式的详细指导 -->
{% elif plan_control == "locked" %}
<!-- locked 模式的简化指导 -->
{% else %}
<!-- none 模式的极简指导 -->
{% endif %}
```

##### 3. 变量注入 vs 硬编码

**不推荐**：硬编码用户名和路径

```markdown
当前用户：张三
工作区：workspace/ws_042/
```

**推荐**：使用变量注入

```markdown
当前用户：{{user.name}}
工作区：{{workspace.path}}
```

##### 4. 分层解耦，避免重复

- **平台层**：定义通用能力边界（如"不能访问用户隐私数据"）
- **Agent 层**：定义角色与领域（如"你是行业研究分析师"）
- **Skill 层**：定义具体执行步骤（如"先搜索，再提取，最后生成表格"）

避免在多个层级重复相同的规则。

---
### 11.7 权限体系配置模板

权限体系是 DevKit 的核心治理机制，通过 `.trismind/policy.yaml` 配置**默认拒绝 + 显式允许**的安全策略。本节提供完整的配置模板和字段说明，对齐总纲 V2 §6.5 权限语义。

---

#### 11.7.1 权限治理原则

**核心原则**（总纲 V2 §6.5.1）：

```text
能力权限 → 工具权限定义 → 权限策略(policy.yaml) → effective_policy → 运行时强制校验
```

**Default Deny 原则**：
- 所有网络访问默认拒绝，必须显式 allow
- 所有 Workspace 路径默认拒绝，必须显式配置 read_paths / write_paths
- 所有能力调用先匹配 `effective_policy`，结果只落到 `auto_allow` / `user_confirm` / `deny` 三种控制策略
- 风险判断是平台内部评估输入，不暴露为 `policy.yaml` 的开发者配置主轴

---

#### 11.7.2 policy.yaml 完整结构

```yaml
# .trismind/policy.yaml

# ==================== 网络治理 ====================
network:
  default: deny                          # 默认拒绝所有网络访问
  rules:
    - tool: web_search                   # 针对特定工具的规则
      allow:                             # 允许的域名白名单
        - api.bing.microsoft.com
        - www.googleapis.com
      methods: [GET]                     # 允许的 HTTP 方法
      
    - tool: api_fetcher
      allow:
        - api.github.com
        - api.openai.com
      methods: [GET, POST]
      
    - tool: "*"                          # 通配符规则（谨慎使用）
      deny:                              # 黑名单（优先级高于 allow）
        - "*.internal.corp"
        - "*.admin.*"

# ==================== Workspace 治理 ====================
workspace:
  read_paths:                            # 可读路径（glob 模式）
    - workspace/input/**
    - workspace/shared/**
    - knowledge/**                       # 知识库路径
  
  write_paths:                           # 可写路径
    - workspace/output/**
    - workspace/temp/**
  
  allow_overwrite: false                 # 是否允许覆盖已有文件
  


# ==================== 控制策略 ====================
controls:
  default: auto_allow                    # 默认控制策略（低风险操作）
  
  # 按能力权限映射控制策略（对齐总纲 V2 §6.5.3）
  capabilities:
    # auto_allow: 自动放行，不拦截
    agent.plan: auto_allow
    agent.ask: auto_allow
    user.ask: auto_allow
    workspace.read: auto_allow
    knowledge.read: auto_allow
    web.read: auto_allow                # 受限域名的读取
    workspace.write: auto_allow
    data.export: auto_allow
    sandbox.execute: auto_allow
    
    # user_confirm: 需展示动作与参数，等待用户确认
    message.send: user_confirm
    content.publish: user_confirm
    ticket.create: user_confirm
    external.create: user_confirm
    external.update: user_confirm
    
    # deny: 明确拒绝
    workspace.delete: deny
    external.delete: deny
    order.create: deny
    order.cancel: deny
    payment.pay: deny
    payment.refund: deny

  # 可选覆盖：按具体 tool/能力收紧策略，不能放宽平台或企业上限
  overrides:
    mcp.github.create_issue: user_confirm
    custom.crm_writer.external.update: user_confirm
    builtin.workspace_file.workspace.delete: deny
    
  # 批准作用域（详见交互设计 §13.1A）
  approval_scope:
    default: once                        # 默认单次批准
    repeatable_capabilities:             # 可会话级批准的能力
      - message.send
      - content.publish
    once_only_capabilities:              # 强制单次批准或拒绝的能力
      - external.delete
      - order.create
      - payment.pay

# ==================== 工具特定策略 ====================
tools:
  web_search:
    max_calls_per_session: 50            # 单 session 最多调用次数
    rate_limit: 10/min                   # 速率限制
    
  url_fetcher:
    max_response_size: 10MB              # 最大响应体积
    timeout: 30s
    
  file_processor:
    max_files: 100                       # 单次最多处理文件数
    max_file_size: 50MB

# ==================== 审计与日志 ====================
audit:
  level: standard                        # none / standard / detailed
  
  # 需要详细审计的能力权限
  detailed_capabilities:
    - message.send
    - content.publish
    - external.create
    - external.update
    - external.delete
    - data.export
    - workspace.delete
  
  # Trace 保留策略
  trace:
    retention_days: 30
    include_payloads: true               # 是否记录完整 payload
    redact_secrets: true                 # 是否脱敏凭据

# ==================== 合规与红线 ====================
compliance:
  region: [US, EU, CN]                   # 支持的地区
  data_residency: EU                     # 数据驻留要求
  
  # 红线约束（对齐总纲 V2 §6.7 TDC）
  redlines:
    - type: pii_exposure                 # 禁止暴露 PII
      action: block
    - type: unsafe_code_execution        # 禁止执行不安全代码
      action: block
    - type: unauthorized_data_export     # 禁止未授权数据导出
      action: block
```

---

#### 11.7.3 字段说明

##### network 字段

| 字段路径 | 类型 | 必填 | 默认值 | 说明 |
|----------|------|------|--------|------|
| `network.default` | enum | ✓ | `deny` | 默认策略：`allow` / `deny` |
| `network.rules[]` | List[object] | ✓ | - | 规则列表（按顺序匹配） |
| `network.rules[].tool` | string | ✓ | - | 工具 ID（支持 `"*"` 通配符） |
| `network.rules[].allow` | List[string] | - | - | 允许的域名列表（支持通配符如 `*.github.com`） |
| `network.rules[].deny` | List[string] | - | - | 禁止的域名列表（优先级高于 allow） |
| `network.rules[].methods` | List[enum] | - | `[GET]` | 允许的 HTTP 方法 |

**匹配规则**：
1. 按顺序遍历 rules
2. 匹配第一个符合 tool 的规则
3. 检查域名是否在 allow 且不在 deny
4. 检查 HTTP 方法是否在 methods

##### workspace 字段

| 字段路径 | 类型 | 必填 | 默认值 | 说明 |
|----------|------|------|--------|------|
| `workspace.read_paths` | List[string] | ✓ | - | 可读路径（glob 模式） |
| `workspace.write_paths` | List[string] | ✓ | - | 可写路径 |
| `workspace.allow_overwrite` | boolean | - | `false` | 是否允许覆盖已有文件 |
| `workspace.protected_paths` | List[string] | - | - | 受保护路径（禁止任何访问） |

**Glob 模式支持**：
- `workspace/input/**` - 递归匹配所有子目录和文件
- `workspace/output/*.md` - 仅匹配该目录下的 .md 文件
- `workspace/**/data.json` - 匹配所有子目录下的 data.json

##### controls 字段

| 字段路径 | 类型 | 必填 | 默认值 | 说明 |
|----------|------|------|--------|------|
| `controls.default` | enum | - | `auto_allow` | 默认控制策略：`auto_allow` / `user_confirm` / `deny` |
| `controls.capabilities` | object | ✓ | - | 按能力权限映射控制策略 |
| `controls.overrides` | object | - | - | 按具体 tool / callable / capability 收紧策略 |
| `controls.approval_scope` | object | - | - | 批准作用域配置 |

**控制策略映射**（对齐总纲 V2 §6.5.3）：

| 策略 | 典型能力权限 | 交互表现 |
|----------|-------------|----------|
| `auto_allow` | `agent.plan`、`workspace.read`、`knowledge.read`、受限 `web.read`、受控 `workspace.write` | 直接执行，Trace 留痕 |
| `user_confirm` | `message.send`、`content.publish`、`ticket.create/update`、外部系统写入 | 展示 approval 面板，等待用户确认 |
| `deny` | `workspace.delete`、`external.delete`、`order.*`、`payment.*`、越权路径、未授权连接 | 直接拒绝，给出修复建议 |

> 注意：开发者在 `policy.yaml` 中配置的是能力或 callable 的控制策略，不配置 R0-R4。平台可在内部用风险评估辅助生成默认策略，但最终合成结果仍只有 `auto_allow` / `user_confirm` / `deny`。

---

#### 11.7.4 场景化配置示例

##### 场景 1：纯本地文件处理 Agent

```yaml
# .trismind/policy.yaml（本地文件处理）
network:
  default: deny                          # 完全禁止网络访问
  rules: []

workspace:
  read_paths:
    - workspace/input/**
  write_paths:
    - workspace/output/**
  allow_overwrite: false

controls:
  default: auto_allow
  capabilities:
    agent.plan: auto_allow
    agent.ask: auto_allow
    user.ask: auto_allow
    workspace.read: auto_allow
    workspace.write: auto_allow
    knowledge.read: auto_allow
    data.export: auto_allow
    web.read: deny                       # 禁止外部检索
    message.send: deny                   # 禁止外发
    content.publish: deny
    external.create: deny
    external.update: deny
    external.delete: deny

tools:
  file_processor:
    max_files: 1000
    max_file_size: 100MB
```

##### 场景 2：Web 研究 Agent（只读）

```yaml
# .trismind/policy.yaml（Web 研究）
network:
  default: deny
  rules:
    - tool: web_search
      allow:
        - api.bing.com
        - www.googleapis.com
      methods: [GET]
    
    - tool: url_fetcher
      allow:
        - "*"                            # 允许访问任意公开 URL
      deny:
        - "*.internal.*"
        - "localhost"
        - "127.0.0.*"
      methods: [GET]

workspace:
  read_paths:
    - workspace/**
  write_paths:
    - workspace/output/**
    - workspace/cache/**
  allow_overwrite: false

controls:
  default: auto_allow
  capabilities:
    agent.plan: auto_allow
    agent.ask: auto_allow
    user.ask: auto_allow
    workspace.read: auto_allow
    workspace.write: auto_allow
    knowledge.read: auto_allow
    web.read: auto_allow
    data.export: auto_allow
    message.send: user_confirm           # 外发需确认
    content.publish: user_confirm
    ticket.create: user_confirm
    workspace.delete: deny
    external.delete: deny

audit:
  level: detailed
  detailed_capabilities:
    - web.read
    - data.export
```

##### 场景 3：高风险业务操作 Agent

```yaml
# .trismind/policy.yaml（业务操作）
network:
  default: deny
  rules:
    - tool: crm_api
      allow:
        - api.salesforce.com
      methods: [GET, POST, PUT]
    
    - tool: notification_sender
      allow:
        - api.sendgrid.com
      methods: [POST]

workspace:
  read_paths:
    - workspace/**
  write_paths:
    - workspace/output/**
    - workspace/logs/**
  allow_overwrite: true                  # 允许覆盖日志

controls:
  default: user_confirm                  # 默认需确认
  capabilities:
    agent.plan: auto_allow
    agent.ask: auto_allow
    user.ask: auto_allow
    workspace.read: auto_allow
    knowledge.read: auto_allow
    web.read: auto_allow
    workspace.write: user_confirm
    data.export: user_confirm
    message.send: user_confirm
    content.publish: user_confirm
    external.create: user_confirm
    external.update: user_confirm
    external.delete: deny
    order.create: deny
    payment.pay: deny

  overrides:
    external.create: user_confirm
    external.update: user_confirm
    external.delete: deny                # 禁止删除
    message.send: user_confirm
  
  approval_scope:
    default: once                        # 默认单次
    repeatable_capabilities: [message.send]

tools:
  crm_api:
    max_calls_per_session: 100
    rate_limit: 10/min
  
  notification_sender:
    max_calls_per_session: 50

audit:
  level: detailed
  detailed_capabilities:
    - external.create
    - external.update
    - message.send
  trace:
    retention_days: 90                   # 延长保留期
    include_payloads: true
```

---

#### 11.7.5 effective_policy 合成规则

**合成输入**（总纲 V2 §6.5.5）：
1. 平台安全底线（最高优先级，不可覆盖）
2. 企业组织上限（企业管理员配置）
3. 开发者声明（`.trismind/policy.yaml`）
4. 当前 Workspace 上下文
5. 当前运行上下文（session、mode）

**合成规则**：
- **禁止优先于允许**：任一层级的 `deny` 覆盖所有层级的 `allow`
- **上层优先于下层**：平台 > 企业 > 开发者
- **范围取交集**：allowed_hosts 取所有层级的交集
- **阈值取更严格值**：timeout、max_calls 取最小值
- **工具启用 ≠ 参数放行**：tool 在 `agent.yaml` 中启用，不代表其所有参数都放行
- **鉴权有效 ≠ 动作授权**：凭据配置正确，不代表该动作被授权
- **需确认与拒绝动作必须审计**：`user_confirm` / `deny` 命中的动作强制进入 Trace

**示例**：

```text
平台底线:
  network.deny: ["*.internal.*", "localhost"]
  controls.capabilities.external.delete: deny
  controls.capabilities.payment.pay: deny

企业上限:
  network.allow: ["api.bing.com", "api.github.com", "*.googleapis.com"]
  controls.capabilities.external.update: user_confirm

开发者声明:
  network.allow: ["api.bing.com", "api.openai.com", "evil.com"]
  controls.capabilities.external.update: auto_allow

effective_policy:
  network.allow: ["api.bing.com"]        # 取交集，排除 evil.com
  network.deny: ["*.internal.*", "localhost"]
  controls.capabilities.external.update: user_confirm  # 上层优先
  controls.capabilities.external.delete: deny          # 平台底线
  controls.capabilities.payment.pay: deny              # 平台底线
```

---

#### 11.7.6 验证与调试

##### 验证配置文件

```text
devkit ▸ /doctor

[10:50:10] ▸ doctor.checking   policy.yaml

[10:50:11] ✓ policy.valid
            network rules      3 rules
            workspace paths    read: 2, write: 1
            controls           4 overrides

[10:50:11] ⚠ policy.warnings
            - tool "web_search" 声明 network.allowed_hosts 为空
            - workspace.write_paths 包含根目录 "workspace/**"（建议收窄）
```

##### 测试权限规则

```text
devkit ▸ /policy test web_search --host api.bing.com --method GET

[10:51:05] ✓ policy.test   ALLOW
            tool      web_search
            host      api.bing.com
            method    GET
            rule      network.rules[0]

devkit ▸ /policy test web_search --host evil.com --method GET

[10:51:20] ✗ policy.test   DENY
            tool      web_search
            host      evil.com
            method    GET
            reason    host not in allowed_hosts
```

##### 查看 effective_policy

```text
devkit ▸ /policy show --effective

[10:52:10] ✓ effective_policy

合成来源:
  - 平台底线（builtin）
  - 企业策略（org_12345）
  - 项目策略（.trismind/policy.yaml）

网络规则（合成后）:
  web_search:
    allow: [api.bing.com]
    methods: [GET]
    (来源: 项目策略 ∩ 企业策略)

控制策略（合成后）:
  external.update: user_confirm  (来源: 企业策略，覆盖项目的 auto_allow)
  external.delete: deny          (来源: 平台底线，不可覆盖)
  payment.pay: deny              (来源: 平台底线，不可覆盖)
```

---

#### 11.7.7 常见错误与解决方案

| 错误 | 原因 | 解决方案 |
|------|------|----------|
| `NETWORK_DENIED` | 访问的域名不在 allowed_hosts | 在 policy.yaml 中添加域名到 network.rules[].allow |
| `WORKSPACE_PATH_DENIED` | 读写路径不在 read_paths / write_paths | 添加路径到 workspace.read_paths 或 write_paths |
| `CAPABILITY_REQUIRED` | 工具需要的能力权限未授予 | 在 tool.yaml 中声明 permissions.required_capabilities |
| `APPROVAL_REQUIRED` | 操作触发 user_confirm | 正常流程，等待用户批准（或调整 controls.overrides） |
| `POLICY_CONFLICT` | 多层策略冲突 | 使用 `/policy show --effective` 查看合成结果 |

---

#### 11.7.8 最佳实践

##### 1. 最小权限原则

**不推荐**：

```yaml
workspace:
  read_paths: ["**"]                     # 过于宽松
  write_paths: ["**"]
```

**推荐**：

```yaml
workspace:
  read_paths:
    - workspace/input/**
    - knowledge/docs/**
  write_paths:
    - workspace/output/**
```

##### 2. 显式 > 隐式

**不推荐**：依赖默认值，不写 network.rules

**推荐**：显式列出所有需要的域名

```yaml
network:
  default: deny
  rules:
    - tool: web_search
      allow: [api.bing.com]              # 显式列出
      methods: [GET]
```

##### 3. 分层治理

- **平台层**：定义不可突破的安全底线（如禁止访问内网）
- **企业层**：定义组织级上限（如允许的外部 API 范围）
- **项目层**：定义具体 Agent 需要的权限（最小化）

##### 4. 审计需确认与拒绝操作

对 `user_confirm` / `deny` 命中的能力，始终启用详细审计：

```yaml
audit:
  level: detailed
  detailed_capabilities:
    - message.send
    - external.update
    - workspace.delete
```

---
### 11.8 运行能力档位配置说明

运行能力档位（`basic` vs `advanced`）定义 Agent 可使用的资源、工具范围和复杂度上限。本节说明两档的能力边界、配置合成规则和运行策略，对齐总纲 V2 §6.6。

---

#### 11.8.1 能力档位概述

| 档位 | 适用场景 | 典型能力 | 资源限制 |
|------|----------|----------|----------|
| **basic** | 简单问答、轻量处理、快速验证 | 单工具调用、简单产物、短时任务 | 低成本、短时限、少量工具 |
| **advanced** | 长任务、多步骤、复杂产物 | 多工具编排、并行调用、复杂推理 | 高成本、长时限、完整工具集 |
| **auto** | 根据任务复杂度自动切换 | 自动在 basic/advanced 间选择 | 动态调整 |

**关键区别**（对齐总纲 V2 §6.6）：
- 运行能力档位**不决定工具权限**：工具是否启用、路径是否越权、是否需要确认，由权限策略与 `effective_policy` 决定
- 档位**决定资源上限**：最大时长、成本、并发度、工具调用次数
- 档位**影响 Agent 行为**：advanced 档允许更复杂的计划和推理
- **auto 档自动判断**：根据 prompt 复杂度、工具需求、预估步骤数自动选择 basic 或 advanced

**auto 档判断规则**：

| 条件 | 选择档位 | 判断依据 |
|-----|---------|---------|
| prompt 长度 < 50 字，无多步骤要求 | basic | 简单问答 |
| prompt 包含"分析"、"对比"、"生成报告" | advanced | 复杂任务关键词 |
| 预估需要 > 3 个工具调用 | advanced | 工具编排复杂度 |
| 预估输出 > 2000 字或多文件 | advanced | 产物复杂度 |
| 其他情况 | basic | 默认保守策略 |

**auto 档位运行时切换**：

```text
[09:42:00] ✓ run.start   capability_tier=auto
[09:42:01] ✓ tier.selected   basic → 任务简单，使用 basic 档
            prompt_length   28 字
            estimated_steps 1
            estimated_tools 1

... (执行过程中发现需要更多资源)

[09:42:15] ⚠ tier.upgrade   basic → advanced
            reason   需要并行调用 3 个搜索工具
            approval 自动批准（auto 档特性）
```

---

#### 11.8.2 basic 档能力清单

##### 允许的工具类型

| 工具类型 | basic 档限制 |
|----------|--------------|
| Builtin Tool | 仅基础工具（text_analyzer, markdown_renderer, json_parser） |
| Custom Tool | 允许，但单 session 最多调用 20 次 |
| MCP Tool | 仅只读工具（如 github_mcp 的 read 操作） |
| Skill | 仅简单 Skill（不含嵌套 Skill 调用） |

##### 资源限制

| 资源 | basic 档限制 | 说明 |
|------|--------------|------|
| 最大时长 | 5 分钟 | 超时后自动终止 |
| 最大成本 | $0.50 | 超出后拒绝继续 |
| 最大 token | 50K output | 输出 token 上限 |
| 并发工具调用 | 1 | 串行执行，不支持并行 |
| Workspace 写入 | 5 个文件 | 单 session 最多生成 5 个文件 |
| 外部 API 调用 | 10 次 | 网络工具单 session 最多 10 次 |

##### 行为约束

- **禁止生成计划**：`plan_control` 强制为 `none`（忽略用户设置）
- **禁止多轮推理**：单轮对话，不支持 `/run` 后追加 prompt
- **禁止复杂产物**：输出限制为单个文件或简单 JSON

---

#### 11.8.3 advanced 档能力清单

##### 允许的工具类型

| 工具类型 | advanced 档能力 |
|----------|----------------|
| Builtin Tool | 完整工具集 |
| Custom Tool | 无限制调用（受 rate_limit 约束） |
| MCP Tool | 完整权限（读写、订阅、推送） |
| Skill | 支持嵌套 Skill、Skill 组合编排 |

##### 资源限制

| 资源 | advanced 档限制 | 说明 |
|------|----------------|------|
| 最大时长 | 30 分钟 | 可配置更长（项目级或运行时覆盖） |
| 最大成本 | $10.00 | 可配置更高 |
| 最大 token | 500K output | 输出 token 上限 |
| 并发工具调用 | 5 | 支持并行编排（如同时调用多个搜索 API） |
| Workspace 写入 | 100 个文件 | 支持复杂产物（如批量生成报告） |
| 外部 API 调用 | 1000 次 | 支持大规模数据收集 |

##### 行为能力

- **支持所有 plan_control 档**：none / locked / editable
- **支持多轮对话**：`/run` 后可追加 prompt，共享上下文
- **支持复杂推理**：多步骤计划、条件分支、循环处理
- **支持复杂产物**：多文件、嵌套结构、大型表格

---

#### 11.8.4 配置文件：.trismind/config.toml

**文件位置**：`.trismind/config.toml`（项目级默认配置）

**完整示例**：

```toml
# .trismind/config.toml

# ==================== 运行能力档位 ====================
[run]
default_capability_tier = "advanced"     # 默认档位：basic / advanced
default_plan_control = "locked"          # plan_control 默认档：none / locked / editable

# ==================== 资源限制（覆盖档位默认值）====================
[run.limits]
max_duration = "30m"                     # 最大运行时长
max_cost = 10.00                         # 最大成本（美元）
max_output_tokens = 500000               # 最大输出 token
max_concurrent_tools = 5                 # 最大并发工具调用数
max_workspace_files = 100                # 最大 Workspace 文件数
max_api_calls = 1000                     # 最大外部 API 调用次数

# ==================== 重试与超时策略 ====================
[run.retry]
max_retries = 3                          # 工具调用失败最大重试次数
backoff = "exponential"                  # 退避策略：linear / exponential / fixed
initial_delay = "1s"                     # 初始延迟
max_delay = "30s"                        # 最大延迟

[run.timeout]
tool_default = "30s"                     # 工具调用默认超时
network_default = "15s"                  # 网络请求默认超时
llm_default = "60s"                      # LLM 调用默认超时

# ==================== Trace 与审计 ====================
[run.trace]
level = "standard"                       # Trace 级别：none / standard / detailed
include_payloads = true                  # 是否记录完整 payload
redact_secrets = true                    # 是否脱敏凭据
retention_days = 30                      # Trace 保留天数

# ==================== Artifact 输出策略 ====================
[run.artifacts]
output_format = "markdown"               # 默认输出格式：markdown / json / yaml
auto_index = true                        # 是否自动生成 index.md
compress_large_files = true              # 是否压缩大文件（>1MB）
max_file_size = "50MB"                   # 单文件大小上限

# ==================== 失败降级策略 ====================
[run.fallback]
on_timeout = "graceful_stop"             # 超时行为：graceful_stop / force_stop / extend
on_cost_exceeded = "stop"                # 超出成本：stop / downgrade / continue
on_tool_failure = "retry_then_skip"      # 工具失败：retry_then_skip / fail_fast / ignore

# ==================== 并发与并行控制 ====================
[run.concurrency]
max_parallel_tools = 5                   # 最大并行工具数（advanced 档）
max_parallel_skills = 2                  # 最大并行 Skill 数
queue_strategy = "fifo"                  # 队列策略：fifo / priority

# ==================== 开发模式选项 ====================
[run.dev]
hot_reload = true                        # 是否热加载 Prompt/Tool 变更
verbose_logging = false                  # 是否输出详细日志
mock_expensive_tools = false             # 是否 mock 昂贵工具（如 LLM）
```

---

#### 11.8.5 effective_run_config 合成规则

**合成优先级**（总纲 V2 §7.1）：

```text
/run --capability advanced --max-cost 5.0
  ↓ (最高优先级)
/config set run.default_capability_tier advanced
  ↓
.trismind/config.toml
  ↓
档位内置默认值（basic / advanced）
  ↓ (最低优先级)
平台全局默认值
```

**合成示例**：

```text
档位默认（advanced）:
  max_duration = 30m
  max_cost = $10.00

项目配置（.trismind/config.toml）:
  max_duration = 20m                     # 覆盖档位默认
  max_output_tokens = 300000             # 补充档位默认

运行时覆盖（/run --max-cost 5.0）:
  max_cost = $5.00                       # 覆盖项目配置

effective_run_config:
  max_duration = 20m                     # 来自项目配置
  max_cost = $5.00                       # 来自运行时覆盖
  max_output_tokens = 300000             # 来自项目配置
  max_concurrent_tools = 5               # 来自档位默认
```

---

#### 11.8.6 运行时覆盖机制

##### /run 命令参数

```text
devkit ▸ /run --capability advanced \
             --max-duration 15m \
             --max-cost 3.0 \
             --plan locked \
             "对比 Cursor 和 GitHub Copilot"

[11:05:10] ▸ run.starting   sess_120
            capability    advanced (override)
            max_duration  15m (override)
            max_cost      $3.00 (override)
            plan_control  locked (override)
            workspace     ws_042 (current)
```

##### /config 命令（会话级设置）

```text
devkit ▸ /config set run.default_capability_tier advanced

[11:06:05] ✓ config.updated
            key     run.default_capability_tier
            value   advanced
            scope   session
            effect  后续 /run 默认使用 advanced 档

devkit ▸ /config show run

[11:06:20] ✓ config.show

run.default_capability_tier = "advanced"  (session override)
run.default_plan_control = "locked"       (from .trismind/config.toml)
run.limits.max_duration = "30m"           (from .trismind/config.toml)
run.limits.max_cost = 10.00               (from .trismind/config.toml)
```

---

#### 11.8.7 档位切换场景

##### 场景 1：快速验证（basic → advanced）

```text
# 快速验证用 basic 档
devkit ▸ /run --capability basic "列出 Cursor 的核心功能"

[11:10:10] ✓ run.completed   sess_121
            duration   45s
            cost       $0.12
            output     简单列表（5 条）

# 发现需要更复杂的分析，切换到 advanced 档
devkit ▸ /run --capability advanced "对比 Cursor、Copilot、Claude Code 的功能矩阵"

[11:15:30] ✓ run.completed   sess_122
            duration   8m20s
            cost       $2.45
            output     完整对比表（15 维度）
```

##### 场景 2：成本控制（advanced → basic）

```text
# 项目默认 advanced，但特定任务限制成本
devkit ▸ /run --capability basic --max-cost 0.3 "总结这篇文档"

[11:20:10] ✓ run.completed   sess_123
            duration   1m10s
            cost       $0.28
            output     3 段摘要
```

##### 场景 3：动态升档（运行中检测）

```text
devkit ▸ /run "生成竞品对比报告"

[11:25:10] ▸ run.starting   sess_124
            capability   basic (default)

[11:25:45] ⚠ run.complexity_detected
            estimated_steps  > 5
            estimated_tools  > 3
            建议切换到 advanced 档以获得更好体验

            Switch to advanced? [y/n]  > y

[11:25:50] ✓ run.upgraded   sess_124
            capability   advanced
            继续执行...
```

---

#### 11.8.8 验证与调试

##### 查看当前配置

```text
devkit ▸ /run --dry-run "测试任务"

[11:30:10] ▸ run.dry_run   预览运行配置

effective_run_config:
  capability_tier:       advanced
  plan_control:          locked
  max_duration:          30m
  max_cost:              $10.00
  max_output_tokens:     500000
  max_concurrent_tools:  5
  max_workspace_files:   100
  max_api_calls:         1000

来源:
  capability_tier:    .trismind/config.toml
  plan_control:       /config set run.default_plan_control
  max_duration:       .trismind/config.toml
  max_cost:           档位默认 (advanced)

限制检查:
  ✓ 所有限制值合法
  ✓ 档位与权限策略兼容
```

##### 测试档位边界

```text
devkit ▸ /test run --capability basic --simulate-long-task

[11:35:10] ▸ test.run   模拟长任务（basic 档）

[11:40:10] ✗ test.run   TIMEOUT
            duration    5m0s (达到 basic 档上限)
            status      terminated
            reason      max_duration exceeded

建议: 使用 advanced 档或调整 max_duration
```

---

#### 11.8.9 常见问题

##### Q1: basic 档和 advanced 档如何选择？

| 场景 | 推荐档位 | 理由 |
|------|----------|------|
| 简单问答、文档摘要 | basic | 成本低、速度快 |
| 单步数据转换 | basic | 资源需求少 |
| 竞品研究、复杂分析 | advanced | 需要多工具编排 |
| 批量处理、大规模生成 | advanced | 需要长时间运行 |
| 测试新 Agent | basic | 快速验证核心逻辑 |
| 生产运行 | advanced | 保证稳定性和完整性 |

##### Q2: 档位和 plan_control 的关系？

- **档位**：决定资源上限和工具范围
- **plan_control**：决定是否生成计划、计划是否可编辑

**组合规则**：
- basic 档：强制 `plan_control = none`（忽略用户设置）
- advanced 档：支持所有 plan_control 档（none / locked / editable）

##### Q3: 如何避免超出成本限制？

```toml
# .trismind/config.toml
[run.limits]
max_cost = 5.00                          # 硬限制

[run.fallback]
on_cost_exceeded = "stop"                # 超出后立即停止

[run.dev]
mock_expensive_tools = true              # 开发时 mock 昂贵工具
```

##### Q4: 运行时可以动态升档吗？

可以，但需要用户确认：

```text
[11:40:10] ⚠ run.resource_exceeded
            current   basic
            required  advanced (estimated)
            
            Upgrade to advanced? [y/n]  > y
```

---

#### 11.8.10 最佳实践

##### 1. 项目默认使用合理档位

**不推荐**：所有项目默认 advanced（浪费资源）

**推荐**：根据 Agent 复杂度选择

```toml
# 简单 Agent
[run]
default_capability_tier = "basic"

# 复杂 Agent
[run]
default_capability_tier = "advanced"
```

##### 2. 开发时使用 basic，生产时使用 advanced

```bash
# 开发测试（快速验证）
trismind run --capability basic "测试功能"

# 生产运行（完整能力）
trismind run --capability advanced "正式任务"
```

##### 3. 设置合理的资源上限

```toml
[run.limits]
max_duration = "30m"                     # 避免无限运行
max_cost = 10.00                         # 避免超支
max_api_calls = 1000                     # 避免 API 滥用
```

##### 4. 启用失败降级

```toml
[run.fallback]
on_timeout = "graceful_stop"             # 优雅停止，保留已生成产物
on_tool_failure = "retry_then_skip"      # 重试后跳过，而非整体失败
```

---
### 11.9 开发者 Step-by-Step 指南

本节提供从零创建 Custom Tool 和 Skill 的完整流程，包括开发、测试、调试和提交的最佳实践。

---

#### 11.9.1 创建 Custom Tool 的完整流程

##### Step 1: 规划工具功能

**明确以下问题**：
- 工具的核心功能是什么？（一句话描述）
- 需要哪些输入参数？（必填/可选、类型、约束）
- 输出什么结果？（结构、格式）
- 需要哪些能力权限？（web.read, workspace.write, etc.）
- 是否需要网络访问？（域名白名单）
- 是否需要访问 Workspace？（读写路径）

**示例规划**：

```text
工具名称: github_repo_analyzer
功能: 分析 GitHub 仓库的基本信息（stars、forks、语言分布）
输入:
  - repo_url (必填, string): GitHub 仓库 URL
  - include_contributors (可选, boolean, 默认 false): 是否包含贡献者信息
输出:
  - repo_info (object): 包含 name, stars, forks, language, contributors
能力权限: web.read
网络访问: api.github.com (GET)
Workspace: 无需访问
```

---

##### Step 2: 生成工具骨架

```text
devkit ▸ /tool new github_repo_analyzer --kind custom

[12:00:10] ✓ tool.scaffold   tools/github_repo_analyzer.tool.yaml
                              tools/github_repo_analyzer.py
```

**生成的文件**：

```yaml
# tools/github_repo_analyzer.tool.yaml
id: github_repo_analyzer
kind: custom
description: TODO 工具用途
entry: tools/github_repo_analyzer.py
export: [github_repo_analyzer.analyze]
permissions:
  required_capabilities: []
timeout: 30s
audit_level: standard
```

```python
# tools/github_repo_analyzer.py

def analyze():
    """TODO 实现工具逻辑"""
    pass
```

---

##### Step 3: 实现工具逻辑

**编辑 Python 文件**：

```text
devkit ▸ /edit tools/github_repo_analyzer.py
```

**完整实现**：

```python
# tools/github_repo_analyzer.py
from devkit.decorators import tool
from typing import Optional, List
import requests

@tool(
    name="github_repo_analyzer",
    description="分析 GitHub 仓库的基本信息（stars、forks、语言分布）",
    capabilities=["web.read"],
    network={
        "allowed_hosts": ["api.github.com"],
        "methods": ["GET"]
    },
    timeout="30s",
    audit_level="standard"
)
def analyze(
    repo_url: str,
    include_contributors: bool = False
) -> dict:
    """
    分析 GitHub 仓库。
    
    Args:
        repo_url: GitHub 仓库 URL（如 https://github.com/user/repo）
        include_contributors: 是否包含贡献者信息（默认 False）
    
    Returns:
        仓库信息对象，包含 name、stars、forks、language、contributors（可选）
    """
    # 解析仓库 URL
    parts = repo_url.rstrip('/').split('/')
    if len(parts) < 2:
        raise ValueError(f"Invalid repo URL: {repo_url}")
    
    owner, repo = parts[-2], parts[-1]
    
    # 调用 GitHub API
    api_url = f"https://api.github.com/repos/{owner}/{repo}"
    response = requests.get(api_url, timeout=30)
    response.raise_for_status()
    
    data = response.json()
    
    result = {
        "name": data["full_name"],
        "stars": data["stargazers_count"],
        "forks": data["forks_count"],
        "language": data["language"],
        "description": data["description"],
        "url": data["html_url"]
    }
    
    # 可选：获取贡献者
    if include_contributors:
        contributors_url = f"{api_url}/contributors"
        contributors_resp = requests.get(contributors_url, timeout=30)
        contributors_resp.raise_for_status()
        contributors_data = contributors_resp.json()
        
        result["contributors"] = [
            {
                "login": c["login"],
                "contributions": c["contributions"]
            }
            for c in contributors_data[:10]  # 只取前 10 个
        ]
    
    return result
```

---

##### Step 4: 完善 tool.yaml

**编辑配置文件**：

```text
devkit ▸ /edit tools/github_repo_analyzer.tool.yaml
```

**完整配置**：

```yaml
# tools/github_repo_analyzer.tool.yaml
id: github_repo_analyzer
kind: custom
name: GitHub Repo Analyzer
description: 分析 GitHub 仓库的基本信息
version: 1.0.0
author: internal
license: MIT

entry: tools/github_repo_analyzer.py
export: [github_repo_analyzer.analyze]

# 以下字段在 @tool 中已定义，这里可覆盖
permissions:
  required_capabilities:
    - web.read

network:
  allowed_hosts:
    - api.github.com
  methods:
    - GET

timeout: 30s
audit_level: standard
retryable: true

errors:
  - code: INVALID_REPO_URL
    retryable: false
    message: "仓库 URL 格式无效"
  - code: REPO_NOT_FOUND
    retryable: false
    message: "仓库不存在或无访问权限"
  - code: GITHUB_API_ERROR
    retryable: true
    message: "GitHub API 调用失败"
```

---

##### Step 5: 验证工具

```text
devkit ▸ /tool validate github_repo_analyzer

[12:10:10] ▸ tool.validate   github_repo_analyzer
            kind      custom
            entry     tools/github_repo_analyzer.py
            function  analyze

[12:10:11] ✓ schema.generated
            inputs    2 fields (repo_url, include_contributors)
            outputs   1 field (dict with 6 keys)

[12:10:11] ✓ permissions.checked
            required  web.read

[12:10:11] ✓ network.checked
            allowed   api.github.com
            methods   GET

[12:10:11] ✓ tool.valid
```

---

##### Step 6: 测试工具

```text
devkit ▸ /tool test github_repo_analyzer \
         --param repo_url="https://github.com/anthropics/anthropic-sdk-python" \
         --param include_contributors=true

[12:15:10] ▸ tool.test   github_repo_analyzer
            params    repo_url=https://github.com/anthropics/anthropic-sdk-python
                      include_contributors=true

[12:15:12] ✓ tool.executed
            duration  1.8s
            result    {
                        "name": "anthropics/anthropic-sdk-python",
                        "stars": 1234,
                        "forks": 89,
                        "language": "Python",
                        "description": "Python SDK for Anthropic API",
                        "url": "https://github.com/anthropics/anthropic-sdk-python",
                        "contributors": [
                          {"login": "user1", "contributions": 120},
                          {"login": "user2", "contributions": 45},
                          ...
                        ]
                      }
```

---

##### Step 7: 在 Agent 中启用工具

**编辑 agent.yaml**：

```text
devkit ▸ /edit agent.yaml
```

**添加到 tools.custom**：

```yaml
# agent.yaml
tools:
  builtin:
    - text_analyzer
  custom:
    - github_repo_analyzer    # 新增
  mcp: []
```

---

##### Step 8: 端到端测试

```text
devkit ▸ /run "分析 anthropics/anthropic-sdk-python 仓库"

[12:20:10] ▸ run.starting   sess_130

[12:20:15] ▸ tool.call   github_repo_analyzer
            params    repo_url="https://github.com/anthropics/anthropic-sdk-python"

[12:20:17] ✓ tool.result
            stars     1234
            forks     89
            language  Python

[12:20:20] ✓ run.completed
            duration  10s
            output    详细分析报告（见 workspace/ws_050/analysis.md）
```

---

##### Step 9: 提交（可选）

```text
devkit ▸ /submit

[12:25:10] ▸ submit.checking
            - schema validation
            - security scan
            - permission check
            - network policy check

[12:25:15] ✓ submit.ready
            package   agent-v1.0.0.tar.gz
            next      上传到开发者中心
```

---

#### 11.9.2 创建 Skill 的完整流程

##### Step 1: 规划 Skill 功能

**明确以下问题**：
- Skill 的核心任务是什么？
- 需要组合哪些工具？
- 输入输出 schema 是什么？
- 需要哪些能力权限？
- 产物格式和校验规则？

**示例规划**：

```text
Skill 名称: repo_comparison
功能: 对比多个 GitHub 仓库的关键指标
输入:
  - repo_urls (必填, List[string]): 仓库 URL 列表
  - metrics (可选, List[string]): 对比维度（默认 ["stars", "forks", "language"]）
输出:
  - comparison_table (string): 对比表文件路径
  - summary (object): 摘要统计
工具依赖:
  - github_repo_analyzer（自定义工具）
  - table_composer（内置工具）
产物:
  - comparison-table.md（必需）
```

---

##### Step 2: 生成 Skill 骨架

```text
devkit ▸ /skill new repo_comparison

[12:30:10] ✓ skill.scaffold   skills/repo_comparison/
                               ├ repo_comparison.skill.yaml
                               └ repo_comparison.md
```

---

##### Step 3: 编写 Skill 配置

**编辑 skill.yaml**：

```yaml
# skills/repo_comparison/repo_comparison.skill.yaml
id: repo_comparison
name: Repo Comparison
description: 对比多个 GitHub 仓库的关键指标
version: 1.0.0
author: internal

prompt: repo_comparison.md

io:
  input:
    repo_urls:
      type: array
      items: string
      minItems: 2
      required: true
      description: 仓库 URL 列表（至少 2 个）
    metrics:
      type: array
      items: string
      required: false
      default: ["stars", "forks", "language"]
      description: 对比维度

  output:
    comparison_table:
      type: string
      description: 对比表文件路径
    summary:
      type: object
      properties:
        repos_count: { type: integer }
        total_stars: { type: integer }
        total_forks: { type: integer }

tools:
  allow:
    - github_repo_analyzer
    - table_composer

permissions:
  required_capabilities:
    - web.read
    - workspace.write

validates:
  - artifact: comparison-table.md
    required: true
    schema: markdown_table
```

---

##### Step 4: 编写 Skill Prompt（SOP）

**编辑 repo_comparison.md**：

```markdown
# Repo Comparison

## 目标

对比多个 GitHub 仓库的关键指标，生成 Markdown 格式的对比表。

## 输入

- **repo_urls** (List[string], 必填): 仓库 URL 列表（至少 2 个）
- **metrics** (List[string], 可选): 对比维度（默认 ["stars", "forks", "language"]）

## 执行步骤

### 1. 数据收集

对每个仓库 URL，调用 `github_repo_analyzer` 工具：

```python
for repo_url in {{input.repo_urls}}:
    result = call_tool("github_repo_analyzer", {
        "repo_url": repo_url,
        "include_contributors": false
    })
    repos_data.append(result)
```

### 2. 数据整理

将收集的数据整理为表格行：

| 仓库 | Stars | Forks | 语言 |
|------|-------|-------|------|
| repo1 | 1234 | 89 | Python |
| repo2 | 5678 | 234 | JavaScript |
| ... | ... | ... | ... |

### 3. 生成对比表

调用 `table_composer` 工具生成 Markdown 表格：

```python
table_data = {
    "headers": ["仓库", "Stars", "Forks", "语言"],
    "rows": [
        [repo["name"], repo["stars"], repo["forks"], repo["language"]]
        for repo in repos_data
    ]
}

table_md = call_tool("table_composer", table_data)
```

输出到 `{{workspace.path}}/comparison-table.md`

### 4. 生成摘要

计算总体统计：

```json
{
  "repos_count": {{input.repo_urls | length}},
  "total_stars": sum([r["stars"] for r in repos_data]),
  "total_forks": sum([r["forks"] for r in repos_data])
}
```

## 输出

- **comparison_table**: `{{workspace.path}}/comparison-table.md`
- **summary**: 摘要统计对象

## 异常处理

- 某个仓库不存在 → 跳过该仓库，继续处理其他仓库，在摘要中记录失败数
- `github_repo_analyzer` 调用失败 → 重试 1 次，仍失败则跳过
- 少于 2 个有效仓库 → 报错并终止

## 质量标准

- 对比表至少包含 2 个仓库
- 所有数据来源标注（GitHub API）
- 表格格式正确（可被 Markdown 渲染器解析）
```

---

##### Step 5: 验证 Skill

```text
devkit ▸ /skill validate repo_comparison

[12:40:10] ▸ skill.validate   repo_comparison
            prompt    repo_comparison.md

[12:40:11] ✓ schema.valid
            inputs    2 fields (repo_urls, metrics)
            outputs   2 fields (comparison_table, summary)

[12:40:11] ✓ tools.checked
            required  github_repo_analyzer, table_composer
            status    github_repo_analyzer ✓
                      table_composer ✗ (未找到)

[12:40:11] ⚠ skill.warnings
            - tool "table_composer" 未在 agent.yaml 中启用
            - prompt 中使用了变量 {{workspace.path}}（确保运行时可用）

[12:40:11] ✓ skill.valid_with_warnings
```

---

##### Step 6: 启用依赖工具

**编辑 agent.yaml**：

```yaml
# agent.yaml
tools:
  builtin:
    - text_analyzer
    - table_composer       # 新增
  custom:
    - github_repo_analyzer
```

---

##### Step 7: 在 Agent 中启用 Skill

```yaml
# agent.yaml
skills:
  enabled:
    - repo_comparison      # 新增
```

---

##### Step 8: 测试 Skill

```text
devkit ▸ /run "对比 anthropics/anthropic-sdk-python 和 openai/openai-python"

[12:50:10] ▸ run.starting   sess_135
            skill     repo_comparison (auto-selected)

[12:50:15] ▸ skill.execute   repo_comparison
            inputs    repo_urls=[...], metrics=[stars, forks, language]

[12:50:17] ▸ tool.call   github_repo_analyzer (1/2)
[12:50:19] ✓ tool.result

[12:50:20] ▸ tool.call   github_repo_analyzer (2/2)
[12:50:22] ✓ tool.result

[12:50:25] ▸ tool.call   table_composer
[12:50:26] ✓ tool.result

[12:50:28] ✓ skill.completed
            output    comparison-table.md
            summary   {"repos_count": 2, "total_stars": 6912, "total_forks": 323}

[12:50:30] ✓ run.completed
            duration  20s
            artifacts comparison-table.md
```

---

#### 11.9.3 测试与调试最佳实践

##### 1. 单元测试工具

```text
# 测试单个工具，不启动完整 Agent
devkit ▸ /tool test github_repo_analyzer \
         --param repo_url="https://github.com/test/repo" \
         --mock-network                    # Mock 网络调用（快速测试）
```

##### 2. Skill 干跑（Dry Run）

```text
# 不实际执行，只检查流程
devkit ▸ /skill dry-run repo_comparison \
         --param repo_urls='["https://github.com/a/b", "https://github.com/c/d"]'

[13:00:10] ▸ skill.dry_run   repo_comparison

执行计划:
  1. 调用 github_repo_analyzer (repo_urls[0])
  2. 调用 github_repo_analyzer (repo_urls[1])
  3. 调用 table_composer
  4. 输出 comparison-table.md

工具依赖检查:
  ✓ github_repo_analyzer (已启用)
  ✓ table_composer (已启用)

权限检查:
  ✓ web.read (已授予)
  ✓ workspace.write (已授予)

预估资源:
  duration  ~15s
  cost      ~$0.05
  api_calls 2
```

##### 3. Trace 详细模式

```text
# 查看完整执行过程
devkit ▸ /run --trace detailed "对比两个仓库"

[13:05:10] ▸ run.starting   sess_140
            trace_level  detailed

[13:05:15] ▸ skill.execute   repo_comparison
            ┌─ inputs ─────────────────────────────────────┐
            │ repo_urls: ["https://github.com/a/b", ...]   │
            │ metrics: ["stars", "forks", "language"]       │
            └───────────────────────────────────────────────┘

[13:05:17] ▸ tool.call   github_repo_analyzer
            ┌─ request ────────────────────────────────────┐
            │ {                                             │
            │   "repo_url": "https://github.com/a/b",       │
            │   "include_contributors": false               │
            │ }                                             │
            └───────────────────────────────────────────────┘

[13:05:19] ✓ tool.result
            ┌─ response ───────────────────────────────────┐
            │ {                                             │
            │   "name": "a/b",                              │
            │   "stars": 1234,                              │
            │   ...                                         │
            │ }                                             │
            └───────────────────────────────────────────────┘
```

##### 4. 错误注入测试

```text
# 测试错误处理
devkit ▸ /tool test github_repo_analyzer \
         --param repo_url="https://github.com/invalid" \
         --expect-error REPO_NOT_FOUND

[13:10:10] ▸ tool.test   github_repo_analyzer

[13:10:12] ✓ tool.error_as_expected
            error_code    REPO_NOT_FOUND
            error_message "仓库不存在或无访问权限"
            retryable     false
```

---

#### 11.9.4 提交流程

##### Step 1: 预检

```text
devkit ▸ /submit --dry-run

[13:15:10] ▸ submit.pre_check

检查项:
  ✓ agent.yaml 格式正确
  ✓ 所有 Prompt 文件存在
  ✓ 所有 Tool 已验证
  ✓ 所有 Skill 已验证
  ✓ 权限配置完整
  ⚠ 缺少 display.icon
  ⚠ 缺少 demo_prompts

安全扫描:
  ✓ 无明文凭据
  ✓ 无高风险代码
  ✓ 网络白名单已配置

建议:
  - 添加 display.icon 提升展示效果
  - 添加 demo_prompts 帮助用户理解用法
```

##### Step 2: 正式提交

```text
devkit ▸ /submit

[13:20:10] ▸ submit.packing
            - 打包 agent.yaml
            - 打包 prompts/
            - 打包 tools/
            - 打包 skills/
            - 打包 knowledge/
            - 打包 tests/

[13:20:15] ✓ submit.packed
            package   agent-v1.0.0.tar.gz
            size      2.3 MB
            sha256    a1b2c3...

[13:20:16] ▸ submit.uploading
            target    https://developer.example.com/submissions

[13:20:30] ✓ submit.uploaded
            submission_id  sub_12345
            status         pending_review
            eta            1-3 个工作日

[13:20:30] ℹ submit.next_steps
            - 审核通过后会收到邮件通知
            - 可通过 /review --watch sub_12345 监控审核状态
            - 如有问题，平台会提供反馈报告
```

---

#### 11.9.5 故障排查清单

| 问题 | 可能原因 | 解决方案 |
|------|----------|----------|
| `/tool validate` 失败 | 类型注解缺失或 YAML 格式错误 | 检查 Python 函数签名和 tool.yaml 格式 |
| 工具调用时 `NETWORK_DENIED` | 域名不在 allowed_hosts | 在 policy.yaml 中添加域名到 network.rules |
| Skill 无法调用工具 | 工具未在 tools.allow 中声明 | 在 skill.yaml 的 tools.allow 中添加工具 ID |
| `CAPABILITY_REQUIRED` | 能力权限未声明 | 在 tool.yaml 或 skill.yaml 中声明 permissions.required_capabilities |
| Trace 显示参数为空 | 参数传递错误 | 使用 `--trace detailed` 查看完整请求 |
| `/submit` 失败 | 未通过安全扫描 | 检查是否有明文凭据、是否配置了网络白名单 |

---

#### 11.9.6 快速参考

##### 常用命令

```bash
# 工具开发
/tool new <name> --kind custom         # 创建工具骨架
/tool validate <name>                  # 验证工具
/tool test <name> --param key=value    # 测试工具
/tool list                             # 列出所有工具

# Skill 开发
/skill new <name>                      # 创建 Skill 骨架
/skill validate <name>                 # 验证 Skill
/skill dry-run <name> --param key=val  # Skill 干跑
/skill list                            # 列出所有 Skill

# 配置与调试
/policy test <tool> --host <domain>    # 测试权限规则
/doctor                                # 健康检查
/config show                           # 查看当前配置

# 运行与测试
/run "prompt"                          # 标准运行
/run --trace detailed "prompt"         # 详细 Trace
/run --dry-run "prompt"                # 预览配置

# 提交
/submit --dry-run                      # 预检
/submit                                # 正式提交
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

▸ Resuming sess_042 + ws_008 (versioned) + plan:locked.  Last run 2h ago.
  Continue? [Y/n/c]      ← y 继续 / n 切换 / c 取消
```

### 12.2 显式切换

```text
/run "<prompt>"                 # 直接带首轮 prompt 启动
/run --new                      # 新 session + 新 workspace
/run --session new              # 新 session，复用当前 workspace
/run --workspace new            # 当前 session，新 workspace
/run --session sess_042 --workspace ws_008 --workspace-mode versioned
/run --plan editable            # 本次 run 临时用可编辑 plan
/run --plan none                # 本次 run 临时关闭 plan
/run --plan locked              # 本次 run 临时用只读 plan
```

**Workspace 模式与权限冲突提示**：

当 Workspace 模式与 policy.yaml 中的权限配置冲突时，系统会在 `/run` 启动时给出警告：

```text
devkit ▸ /run --workspace ws_001 --workspace-mode readonly

⚠ Workspace mode conflict detected:

  Workspace:  ws_001 (readonly)
  Policy:     workspace.write_paths = [workspace/output/**]
  
  Conflict:   Agent requires write permission but workspace is readonly.
  
  Options:
  > ● Switch to versioned mode    (recommended)
    ○ Switch to direct mode
    ○ Continue anyway (writes will fail with WORKSPACE_READONLY)
    ○ Cancel
```

**冲突检测规则**：
- **readonly + write_paths 非空** → 警告，建议切换模式
- **versioned + allow_overwrite=false** → 提示版本管理模式自动处理覆盖
- **direct + 敏感产物** → 提示覆盖风险，建议使用 versioned

### 12.3 workspace picker

```text
Select workspace:

> ● ws_008      versioned   local        12 artifacts   2h ago
  ☁ ws_011      versioned   cloud        9 artifacts    not downloaded
  ◌ ws_004      readonly    missing      10 artifacts   local folder removed
  ● ws_003      direct      local+cloud  4 artifacts    yesterday
  ● ws_001      readonly    local        8 artifacts    3 days ago
  + New workspace

  Tab    cycle mode (versioned → direct → readonly)
  Enter  confirm
```

**Workspace 位置状态与显示规则**：

| 显示 | 状态 | 含义 | Enter 行为 |
|---|---|---|---|
| `●` 深色 | `local` / `local+cloud` | 本地目录存在，可直接使用 | 直接选中 |
| `☁` 云端标识 | `cloud` | 仅在云端存在，本地未下载 | 进入下载流程，要求输入下载路径 |
| `◌` 浅色 | `missing` | 最近列表记录存在，但本地目录被手动文件删除 | 提示重新下载或从列表移除 |
| 不显示 | deleted by command | 通过 `/workspace delete` 删除 | 不再出现在 picker |

选择云端 Workspace 时：

```text
devkit ▸ /run

Select workspace:
> ☁ ws_011   versioned   cloud   9 artifacts   not downloaded

[09:41:02] ⏸ workspace.download_path
            Workspace ws_011 is cloud-only.
            Download path ▸ workspace/ws_011

            Enter download   Esc cancel

[09:41:08] ✓ workspace.downloaded
            id      ws_011
            local   workspace/ws_011/
            mode    versioned
```

**三种 Workspace 模式**：

| 模式 | 说明 | 适用场景 | 写入行为 |
|-----|------|---------|---------|
| **versioned** | 版本管理模式，自动保留历史版本 | 需要追溯产物演化过程 | 新产物生成带版本号副本（如 `report_v2.md`），旧版本保留 |
| **direct** | 直接写入模式，覆盖同名文件 | 一次性生成，不需要历史版本 | 直接覆盖同名文件，无版本管理 |
| **readonly** | 只读模式，禁止写入 | 仅查看历史产物，防止误改 | 任何写入操作被拒绝，显示 `WORKSPACE_READONLY` 错误 |

**Workspace 路径变量**（在 policy.yaml 和 agent.yaml 中使用）：

```yaml
# 使用变量而非硬编码路径
workspace:
  read_paths:
    - ${WORKSPACE_INPUT}/**      # 自动解析为 workspace/input/
    - ${WORKSPACE_SHARED}/**     # 自动解析为 workspace/shared/
  write_paths:
    - ${WORKSPACE_OUTPUT}/**     # 自动解析为 workspace/output/
    - ${WORKSPACE_TEMP}/**       # 自动解析为 workspace/temp/
```

**内置路径变量**：

| 变量 | 解析路径 | 说明 |
|-----|---------|------|
| `${WORKSPACE_ROOT}` | `workspace/` | Workspace 根目录 |
| `${WORKSPACE_INPUT}` | `workspace/input/` | 输入文件目录 |
| `${WORKSPACE_OUTPUT}` | `workspace/output/` | 输出产物目录 |
| `${WORKSPACE_TEMP}` | `workspace/temp/` | 临时文件目录 |
| `${WORKSPACE_SHARED}` | `workspace/shared/` | 共享资源目录 |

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
/run --plan <档位>                         # 仅本次 /run 临时切档
/config set run.default_plan_control <档位> # 设置项目默认档位
/config show run.default_plan_control       # 查看项目默认档位
```

档位优先级：`/run --plan` > `/config set run.default_plan_control` > `.trismind/config.toml` 项目默认 > 内置默认（`locked`）。

每次 `/run` 启动时，会在 Stream 中输出当前生效档位：

```text
[09:42:00.112] ✓ session_start
[09:42:00.158] ✓ plan_control      locked
```

`editable` 档位的 plan 审阅块在 §13.2 中描述。

### 12.7 Workspace 操作命令

除了通过 `/run` 选择 workspace，还可以直接管理 workspace：

#### 12.7.1 列出所有 workspace

```text
devkit ▸ /workspace list

Workspaces (8):
  > ● ws_008   versioned   local        12 artifacts   2.1 MB   2h ago      (current)
    ☁ ws_011   versioned   cloud        9 artifacts    1.6 MB   not downloaded
    ● ws_007   direct      local+cloud  8 artifacts    1.4 MB   yesterday
    ◌ ws_004   readonly    missing      10 artifacts   1.9 MB   folder removed
    ● ws_003   versioned   local        18 artifacts   4.1 MB   1 week ago
    ● ws_002   direct      local        3 artifacts    0.3 MB   2 weeks ago

  j/k 选择   Enter 详情   d 删除   Esc 退出
  
  Total: 8 workspaces, 15.4 MB
```

每行显示：id / mode / 位置状态 / artifact 数量 / 大小 / 最后活动时间 / 是否当前使用。

`/workspace list` 默认显示本地、云端、缺失三类；通过 DevKit 删除命令删除的 workspace 不显示，除非使用 `/workspace list --archived`。

#### 12.7.2 查看 workspace 详情

```text
devkit ▸ /workspace show ws_008

Workspace: ws_008
Mode:      versioned
Created:   2026-06-08 14:30:12
Modified:  2026-06-09 09:42:13  (2h ago)
Size:      2.1 MB
Sessions:  sess_042, sess_041, sess_038  (3 sessions used this workspace)

Artifacts (12):
  comparison-table.md          2.1 KB   2h ago   (sess_042)
  metadata.json                0.4 KB   2h ago   (sess_042)
  summary.txt                  0.8 KB   2h ago   (sess_042)
  research-notes.md            15 KB    1 day ago (sess_041)
  draft-report.md              8.2 KB   1 day ago (sess_041)
  ...

Input files (3):
  brief.pdf                    1.8 MB   3 days ago
  requirements.txt             0.2 KB   3 days ago
  ...

Suggested:
  /open ws_008/comparison-table.md    打开产物
  /workspace upload ws_008             上传到云端
  /workspace download ws_011           从云端下载
  /workspace archive ws_008           归档此 workspace
  /workspace delete ws_008            删除此 workspace
```

#### 12.7.3 新建 workspace

```text
devkit ▸ /workspace new

Workspace name ▸ ws_009  (auto-generated, press Enter to accept)
Mode           ▸ ● versioned   ○ direct   ○ readonly

  ↑↓/jk 选择   Enter 确认   Esc 取消

[10:15:30] ✓ workspace.created
            id      ws_009
            mode    versioned
            path    workspace/ws_009/
            
Next:
  /run --workspace ws_009         在新 workspace 中运行
```

也可以带参数直接创建：

```text
devkit ▸ /workspace new --mode versioned --name feature-test

[10:15:30] ✓ workspace.created   ws_010 (feature-test)
```

#### 12.7.4 修改 workspace 属性

```text
devkit ▸ /workspace edit ws_008

┌─ Edit Workspace: ws_008 ────────────────────────────────────┐
│                                                              │
│  Name        ▸ ws_008                                        │
│  Description ▸ 竞品研究结果工作区                             │
│  Mode        ▸ ● versioned   ○ direct   ○ readonly            │
│  Tags        ▸ research, competitor-analysis                 │
│                                                              │
│  [Enter] 保存   [Esc] 取消                                   │
└──────────────────────────────────────────────────────────────┘
```

修改 mode 会有警告：

```text
⚠ 切换到 direct 模式会在下次 /run 时直接覆盖同名文件。
  建议使用 versioned 模式保留可回滚版本，或先归档当前 workspace。
  
  Continue? [y/n]
```

#### 12.7.5 归档 workspace

#### 12.7.5 上传 / 下载 workspace（云端同步）

Workspace 云端能力只做单人开发态同步，不引入多人协作语义。上传/下载需要在线；离线时命令在补全中置灰。

```text
devkit ▸ /workspace upload ws_008

[10:17:02] ▸ workspace.upload
            id       ws_008
            mode     versioned
            files    12
            size     2.1 MB
            target   cloud://alice/market-research-agent/ws_008

[10:17:08] ✓ workspace.uploaded
            state    local+cloud
            cloud    ☁ ws_008
```

下载云端 workspace 必须输入本地下载路径：

```text
devkit ▸ /workspace download ws_011

[10:17:30] ⏸ workspace.download_path
            Workspace: ws_011 (cloud)
            Download path ▸ workspace/ws_011

            Enter confirm   Esc cancel

[10:17:36] ✓ workspace.downloaded
            id       ws_011
            local    workspace/ws_011/
            state    local+cloud
```

如果目标路径已存在：

```text
⚠ Download path exists: workspace/ws_011

> ● Use another path
  ○ Merge into existing directory
  ○ Cancel
```

手动在 Finder/Terminal 删除目录后，Workspace 记录变为浅色 `◌ missing`；通过 `/workspace delete` 删除时记录直接移除，不再显示。

#### 12.7.6 归档 workspace

```text
devkit ▸ /workspace archive ws_008

[10:18:20] ▸ workspace.archive
            id       ws_008
            size     2.1 MB
            target   .trismind/archived/ws_008_20260609.tar.gz

  压缩中...
  
[10:18:23] ✓ workspace.archived
            archive  .trismind/archived/ws_008_20260609.tar.gz
            removed  workspace/ws_008/  (原目录已删除)
            
  归档的 workspace 可通过以下方式恢复：
    /workspace restore .trismind/archived/ws_008_20260609.tar.gz
```

#### 12.7.7 删除 workspace

```text
devkit ▸ /workspace delete ws_003

⚠ Delete workspace: ws_003
  
  Mode:      versioned
  Artifacts: 18 files (4.1 MB)
  Sessions:  sess_020, sess_018, sess_012
  Last used: 1 week ago
  
> ● Archive before delete (recommended)        safe, can restore
  ○ Delete permanently                         irreversible
  ○ Cancel

  ↑↓/jk 选择   Enter 确认   Esc 取消
```

如果选择永久删除，需要二次确认：

```text
⚠ 永久删除 ws_003 (4.1 MB, 18 artifacts)?
  
  Type workspace ID to confirm: ws_003
  
devkit ▸ ws_003

[10:20:15] ✓ workspace.deleted   ws_003 (permanent)
```

如果是当前正在使用的 workspace，会被拒绝：

```text
✗ Cannot delete ws_008: currently in use by sess_042

Suggested:
  /run --workspace new      切换到新 workspace
  关闭 sess_042 后再删除
```

#### 12.7.8 清理旧 workspace

```text
devkit ▸ /workspace clean

扫描旧 workspace...

可清理的 workspace (6):
  [x] ws_001   readonly   5 artifacts   0.6 MB   2 weeks ago
  [x] ws_002   direct     3 artifacts   0.3 MB   2 weeks ago
  [x] ws_004   readonly   10 artifacts  1.9 MB   1 week ago
  [ ] ws_005   direct     6 artifacts   0.8 MB   3 days ago    (最近使用，建议保留)
  [x] ws_006   versioned  15 artifacts  3.2 MB   2 days ago
  [ ] ws_007   direct     8 artifacts   1.4 MB   yesterday     (最近使用，建议保留)

  Space  切换选中   a 全选   n 全不选   Enter 清理选中项

清理策略：
  - 2周以上未使用：建议清理
  - 1周以上未使用：可选清理
  - 3天内使用过：建议保留
  
Total selected: 4 workspaces, 6.0 MB
  
Continue? [Y/n]  (将归档后删除)
```

---

## 13. Run 期 Waterfall

> 视觉风格：与 Stream 同色系，**不再使用瀑布流原型 P05 的暗紫渐变 + 大量 emoji**。改为 Vim/CC 同款的近黑底 + 单色高亮 + 文字标签。

### 13.1 OP 流（继承 P05 逻辑）

固定 OP 类型：

```text
session_start         prompt_rendered      knowledge_retrieval
skill_call            tool_call            mcp_call
auth_event            approval.required    user.ask
tdc_decision          file_write           workspace_snapshot
run_end
```

**说明**：
- **删除 permission_decision OP**：批准决策已整合到 approval 拦截流程（§13.1A），不再作为独立 OP 显示
- `approval.required` / `user.ask` 是 Waterfall 中的等待块，不再展开为泛化的 `user_interaction` OP；用户通过触发词或直接输入完成应答
- 每个 OP 一行 summary，可展开为多 section 详情

#### 折叠态（默认）

```text
[09:42:00.112] ✓ session_start                          7ms
[09:42:00.158] ✓ prompt_rendered    scope=agent layers=7  46ms
[09:42:00.347] ✓ knowledge_retrieval top_k=8 hits=6      189ms
[09:42:01.058] ✗ mcp_call           github.create_issue   58ms
               └─ CONNECTION_REQUIRED: github.default not bound
                  /tool mcp auth github
[09:42:01.099] ⏸ approval.required  Allow GitHub auth?
               └─ [y] Allow once  [n] Deny  [a] Always for this run
```

#### 展开态（Enter / o 展开，c / Esc 折叠）

**prompt_rendered** 展开：

```text
[09:42:00.158] ▾ prompt_rendered    scope=agent layers=7  46ms
  ├─ layers
  │  ├─ L1_platform        (builtin)                   0.6k tokens
  │  ├─ L2_region          (US compliance)             0.2k tokens
  │  ├─ L3_enterprise      (org_12345)                 0.3k tokens
  │  ├─ L4_project         .trismind/prompts/project.md (not configured)
  │  ├─ L5_agent_system    prompts/system.md           1.2k tokens
  │  ├─ L5_agent_additional prompts/industry-sop.md    0.8k tokens
  │  ├─ knowledge          industry-overview (3 docs)  2.1k tokens
  │  └─ tool_schemas       web_search, url_fetcher     0.3k tokens
  ├─ variables
  │  ├─ user.input         "对比 Cursor、Copilot、Claude Code"
  │  ├─ workspace.id       ws_008
  │  ├─ plan_control       locked
  │  └─ run.capability     advanced
  ├─ redaction             secrets=3 connection_refs=1
  ├─ total_tokens          5.5k
  ├─ cache_hit             L1+L2+L3+knowledge (3.2k cached)
  └─ render_time           46ms
```

**说明**：
- prompt_rendered 展示完整的 7 层 Prompt 结构（L1-L7）
- L6 Skill 局部提示词和 L7 Tool 局部提示词在调用时动态注入，不在初始渲染中
- layers 按优先级从高到低显示（L1 最高）
- variables 展示本轮关键变量绑定，只显示摘要；完整值和敏感值按 Trace 策略脱敏
- cache_hit 显示哪些层使用了缓存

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
  ├─ prompt_injected    skills/research_planner/research_planner.md (L6)
  ├─ related_ops        tool.web_search#2-4, tool.url_fetcher#5-7
  ├─ outputs
  │  ├─ items_collected 3
  │  ├─ dedup_applied   yes (merged 2 duplicate URLs)
  │  └─ result_summary  "3 products: Cursor, Copilot, Claude Code"
  ├─ duration           1.8s
  └─ trace_ref          .trismind/runs/run_001/trace.jsonl#L42-L89
```

**说明**：
- skill_call 不再显示 sub_ops（子操作）
- 工具调用以 `related_ops` 引用同级 OP，避免把工具调用放成 skill_call 的 sub_ops
- 子操作的详细信息在同级 Waterfall 中以独立 tool_call OP 展示
- prompt_injected 标注 Skill 局部提示词的注入（L6 层）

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
  ├─ suggested_fix      /tool mcp auth github
  └─ trace_ref          .trismind/runs/run_001/trace.jsonl#L67
```

**approval.required 等待块**：

```text
[09:42:01.099] ⏸ approval.required  github.create_issue    (waiting)
  ├─ tool               mcp.github.create_issue
  ├─ control            user_confirm
  ├─ effect             network: github.com (write), repo: alice/agent-bench
  ├─ payload_summary    title="[Bench]...", body=2.1KB
  └─ input              y/n/a/t/d or Esc
```

**说明**：
- approval、model ask、用户选择都通过等待块和触发词体现，不再展开一个泛化的 `user_interaction` OP
- 需要用户自然语言回答时使用 `⏸ user.ask`；需要批准时使用 `⏸ approval.required`
- 批准决策不再作为独立 OP，决策结果记录为 `approval.resolved` 审计事件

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

### 13.1A 批准操作（approval）

> 批准操作是 PRD2 / 总纲 V2 权限治理在交互层的着陆点。运行期一切高风险动作必须显式化、可视化、可审计。

#### 13.1A.1 触发与策略对齐

运行时每个工具调用都先过 `effective_policy`，命中的控制策略决定行为：

| `effective_policy` 控制（V2） | 交互表现 | Waterfall |
|---|---|---|
| `auto_allow` | 直接执行，不打断 | `▸`/`✓` 普通 OP |
| `user_confirm` | **approval 拦截**，暂停等开发者批准 | `🔒` → `⏸ approval.required` |
| `deny` | 直接拒绝，不询问 | `✗ ... POLICY_DENIED` + fix_hint |

**三级策略语义**：

- **`auto_allow`**：工具调用自动放行，不拦截，不询问。适用于低风险只读操作（如读取文件、查询状态）。
- **`user_confirm`**：高风险操作需用户确认。触发 approval 拦截面板，展示完整 payload，等待开发者批准或拒绝。
- **`deny`**：策略明确拒绝。直接失败，给出原因和建议的修复路径（如缺少权限配置、需鉴权等）。

策略词桥接（本文 ↔ V2）：

```text
approval_required / external_write 规则命中  ==  V2 control = user_confirm
auto_allow 规则命中                          ==  V2 control = auto_allow
policy deny / 越权 / 未鉴权                   ==  V2 control = deny
```

**废弃概念**：不再使用"风险等级 R0-R4"作为独立分类维度。风险评估结果直接映射到三级策略。工具的默认策略在 `.trismind/policy.yaml` 中声明，开发者可按项目调整。

#### 13.1A.2 批准面板（payload 完整展示）

`user_confirm` 命中时，Stream 输出 `⏸ approval.required` 块，必须展示：工具、能力权限、命中策略、作用范围（network / workspace / external）、**完整 payload 摘要**、批准选项。风险说明可以用自然语言解释“为什么需要确认”，但不显示 R0-R4 这样的风险等级。

```text
[10:13:06] ⏸ approval.required         tool=mcp.github.create_issue

  ─ 动作待确认 ───────────────────────────────────────────
  tool        mcp.github.create_issue
  capability  ticket.create              (V2: message/ticket 外发类)
  control     user_confirm               (.trismind/policy.yaml#L18)
  policy      external_write → approval_required
  effect      network: github.com (write)
              repo: alice/agent-bench
  payload     title:  "[Bench] AI 编程助手 竞品对照表 2026-05-31"
              labels: [bench, auto]
              body:   (来自 ws_001/comparison-table.md, 2.1 KB)
  ────────────────────────────────────────────────────────

  动作：
    [y]  允许本次              (scope: once)
    [a]  允许 + 本会话内该工具自动放行   (scope: tool@session)
    [t]  允许 + 本会话内相同目标自动放行 (scope: target@session)
    [n]  拒绝                  (本次 OP 失败，run 继续走降级)
    [d]  查看完整 payload（展开未截断的 body / 全部参数）
    Esc  暂停 run（保留 session，可 /resume）
```

- `[d]` 展开未截断的完整 payload（含完整 body、全部 headers/params，敏感值仍 `<redacted>`）。
- token / secret / 鉴权 URL 永不展示，以 `<redacted>` 占位。

#### 13.1A.3 批准作用域

| 选项 | 作用域 | 含义 | 下次同类动作 |
|---|---|---|---|
| `y` Allow once | `once` | 仅放行当前这一次调用 | 仍会再次拦截 |
| `a` Always (tool) | `tool@session` | 本 session 内该工具自动放行 | 同工具不再拦截，换工具仍拦截 |
| `t` Always (target) | `target@session` | 本 session 内相同目标（如同一 repo / 同一收件人）自动放行 | 同目标不再拦截，换目标仍拦截 |
| `n` Deny | — | 本次拒绝，该 OP 记 `✗`，run 按降级继续 | 下次仍拦截 |
| `Esc` | — | 暂停 run，不记决策 | 恢复后重新拦截 |

- 作用域**不跨 session**：新 session / `/resume` 后所有自动放行失效，重新拦截。
- 作用域**不跨 run-target 升级**：`tool@session` 不会自动覆盖换了高危目标的调用；目标变化按新动作重新评估。
- **高危操作强制单次确认**：删除 / 支付 / 代用户身份等 `user_confirm` 中的敏感操作，即使开发者选 `a`/`t` 也不允许会话级自动放行，每次强制 `y` 单次确认或直接拒绝。

#### 13.1A.4 批准结果写入审计与 Trace

每次批准决策在 Stream 中生成 `approval.resolved` 事件，并写入 Trace / 审计；不再生成独立 `permission_decision` OP：

```text
[10:13:14] ✓ approval.granted   scope=tool@session  tool=mcp.github.create_issue
```

`approval.resolved` 落盘字段：`policy_ref`、`rule_matched`、`payload_summary`、`user_choice`、`scope`、`history`（本 session 内该工具/目标第几次）、`trace_ref`。审计事件含 actor、action、resource、result、timestamp、control strategy、capability。

#### 13.1A.5 批准与多轮 / 续跑

- 多轮 prompt（§13.3）中，已授予的 `tool@session` / `target@session` 在同 session 后续 turn 继续有效。
- 续跑 / `/resume`（§19.2）后所有自动放行重置；高风险步骤重新拦截（对齐 V2 续跑边界）。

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
│ > 1. retrieve  knowledge:industry-overview  (top_k=6)          │  ← 当前选中（绿色高亮）
│   2. tool      web_search  ×3                                  │
│   3. tool      url_fetcher ×3                                  │
│   4. skill     research_planner   collect & dedup              │
│   5. skill     table_composer     compose markdown             │
│   6. write     workspace/output/comparison-table.md            │
└────────────────────────────────────────────────────────────────┘

  TUI 操作（NORMAL 模式）：
    j/k or ↑↓    选择步骤
    Enter        编辑当前步骤参数（inline）
    i            在当前步骤前插入新步骤
    a            在当前步骤后插入新步骤
    dd           删除当前步骤
    p            粘贴已删除的步骤
    yy           复制当前步骤
    Ctrl+↑/↓     上下移动当前步骤
    
  命令操作（INSERT 模式）：
    /approve              批准并执行
    /run plan-edit        在 $EDITOR 中编辑 plan.yaml（文本降级路径）
    /run plan-add <step>  末尾追加一步
    /run plan-del <n>     删除第 n 步
    /run plan-move <n> <m> 把第 n 步挪到位置 m
    /run step <n>         仅执行第 n 步（类似 debug 单步）
    /run from <n>         从第 n 步开始执行
    /reject               放弃本次 run
```

#### 13.2.1 TUI 内编辑步骤参数（inline 编辑）

当按 `Enter` 编辑某步骤时，参数区域变为可编辑状态：

```text
┌─ Execution plan (editable) ────────────────────────────────────┐
│   1. retrieve  knowledge:industry-overview  (top_k=6)          │
│ > 2. tool      web_search  ×3                                  │  ← 当前编辑
│   │                                                             │
│   │  参数编辑：                                                 │
│   │    queries: [“Cursor AI”, “GitHub Copilot”, “Claude Code”] │  ← 光标在此
│   │    count: 3                                                 │
│   │    [Tab] 下一字段  [Esc] 保存退出  [Ctrl+C] 取消           │
│   │                                                             │
│   3. tool      url_fetcher ×3                                  │
│   4. skill     research_planner   collect & dedup              │
└────────────────────────────────────────────────────────────────┘
```

- 编辑完成后按 `Esc` 保存，实时写回 `.trismind/runs/<run_id>/plan.yaml`
- 按 `Ctrl+C` 取消编辑，恢复原值
- 支持 Tab 在多个参数字段间跳转

#### 13.2.2 插入/删除步骤

**插入步骤**（按 `i` 或 `a`）：

```text
┌─ 插入步骤 ─────────────────────────────────────────────────────┐
│ 选择步骤类型：                                                  │
│                                                                │
│ > ● retrieve     从 knowledge 检索                              │
│   ○ tool         调用工具                                       │
│   ○ skill        调用 skill                                     │
│   ○ write        写入文件                                       │
│   ○ cancel       取消                                           │
│                                                                │
│   ↑↓/jk 选择   Enter 确认   Esc 取消                           │
└────────────────────────────────────────────────────────────────┘
```

选择类型后，进入参数填写界面（与 inline 编辑类似）。

**删除步骤**（按 `dd`）：

```text
[09:42:05.120] ▸ plan.step_deleted   step_id=3 (tool.url_fetcher)
                已复制到剪贴板，可按 p 粘贴
```

删除的步骤进入内部剪贴板，可按 `p` 在其他位置粘贴。

#### 13.2.3 单步执行与断点（类似 debug）

**仅执行某一步**：

```text
devkit ▸ /run step 4
[09:42:10.300] ▸ plan.single_step   step_id=4 (skill.research_planner)
[09:42:12.500] ✓ skill.research_planner  3 items collected
[09:42:12.520] ▸ plan.paused        已完成 step 4，等待下一指令

  继续操作：
    /run step 5              执行下一步
    /run from 5              从步骤 5 继续执行到结束
    /approve                 执行所有剩余步骤
    /reject                  放弃本次 run
```

**从某步开始执行**：

```text
devkit ▸ /run from 3
[09:42:15.100] ▸ plan.partial_run   from_step=3 to_step=6
[09:42:15.150] ▸ tool.url_fetcher   ...
...（继续执行 3-6）
```

这类似于调试器的断点机制，允许开发者逐步验证 plan 的每个阶段。

#### 13.2.4 Plan 文件与降级路径

**Plan YAML 格式**（`$EDITOR` 编辑路径）：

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
      queries: [“Cursor AI”, “GitHub Copilot”, “Claude Code”]
    
  - id: 3
    type: tool
    target: url_fetcher
    repeat: 3
    params:
      urls: [“{from step 2}”]
    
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
│ > 1. retrieve  knowledge:industry-overview  (top_k=10) ← 改了   │
│   2. tool      web_search  ×3                                  │
│   3. tool      url_fetcher ×3                                  │
│   4. skill     research_planner   collect & dedup              │
│   5. skill     table_composer     compose markdown             │
│   6. write     workspace/output/comparison-table.md            │
└────────────────────────────────────────────────────────────────┘

  /approve              批准并执行（使用修改后的 plan）
  /run plan-edit        继续编辑
  /run plan-reset       恢复到 Agent 原始提案
  /reject               放弃本次 run
```

**校验失败示例**：

```text
[09:42:08.200] ▸ plan.file_changed   plan.yaml
[09:42:08.230] ✗ plan.validate       failed

  ─ Error ─────────────────────────────────────────────
  line 15: step id=3 references undefined step 2 output
  line 22: skill “table_composer” requires input from step 4
           but step 4 was deleted
  ─────────────────────────────────────────────────────

  Suggested:
    /run plan-edit        修复 YAML 错误
    /run plan-reset       恢复到上次有效版本
    Ctrl+Z in $EDITOR     撤销编辑
```

#### 13.2.5 TUI 编辑 vs $EDITOR 编辑

| 方式 | 适用场景 | 优势 | 劣势 |
|------|---------|------|------|
| **TUI 内编辑**（默认） | 快速调整参数、删除/插入步骤 | 可视化、实时反馈、类似调试器 | 复杂批量修改不如文本 |
| **$EDITOR 编辑** | 大量步骤重排、批量复制粘贴 | 熟悉的文本编辑能力 | 需要理解 YAML 格式 |

两种方式操作同一份 `plan.yaml` 文件，可以混用：
- TUI 内改参数 → `$EDITOR` 批量调整 → 回到 TUI 继续单步执行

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

### 13.4 等待用户输入与演示触发词（`⏸` 等待块）

终端**不阻塞**新输入：用户可直接打字回答，或继续浏览 Waterfall（NORMAL 模式）后再回 INSERT 回答。

本节定义产品原型演示时可稳定复现的触发词。触发词不是生产 API，只用于让演示脚本清晰覆盖产品逻辑。

| 触发词 / 输入 | 触发流程 | Waterfall 表现 | 开发者可演示动作 |
|---|---|---|---|
| `行业=AI编程助手 竞品=Cursor,Copilot,Claude Code 输出=Markdown表格` | 标准多轮 Run | `prompt_rendered` → `knowledge_retrieval` → `tool_call` → `skill_call` | 展示 prompt 渲染、工具调用、产物生成 |
| `/run --plan editable "做一份竞品分析"` | Kiro 三阶段 | Requirement → Design → Task | 补充需求、编辑步骤、`/approve` 执行 |
| `需要发布到 GitHub issue` | 外部写入确认 | `approval.required` | 输入 `y`、`n`、`a`、`t`、`d` 展示审批 |
| `缺少 GitHub 鉴权` 或调用未绑定 MCP | 统一鉴权 | `auth_event` → `approval.required` | 输入 `/tool mcp auth github` |
| `加一栏官网链接` | 多轮追加 prompt | `turn 2` 共享 session/workspace | 展示不新建 session 的增量修改 |
| `/run step 4` | editable 单步执行 | `plan.single_step` | 单步验证 Skill |
| `/run from 5` | editable 从指定步骤续跑 | `plan.partial_run` | 跳过已验证步骤 |

**基本交互**：

```text
[09:42:01.099] ⏸ approval.required
               Allow GitHub auth (issues:read, issues:write)?
               y = Allow once   n = Deny   a = Always (this session)

devkit ▸ y          ← 直接回车应答
```

**带超时的输入**（可选，由 Agent 或 tool 定义）：

```text
[09:42:05.200] ⏸ user.ask   (timeout in 30s)
               Confirm destructive operation: delete 42 files?
               yes = Confirm   no = Cancel   [default: no]

devkit ▸ _          ← 30s 内无输入 → 自动选 default

[09:42:35.200] ⏸ timeout reached, using default: no
[09:42:35.210] ✓ user.ask   answer=no (timeout)
```

**带默认值的输入**：

```text
[09:42:08.100] ⏸ user.ask
               Choose output format:
               1 = JSON   2 = YAML   3 = TOML   [default: 1]

devkit ▸            ← 直接回车 → 使用 default

[09:42:10.050] ✓ user.ask   answer=1 (default)
```

**输入校验失败**：

```text
[09:42:12.300] ⏸ user.ask
               Enter version number (format: x.y.z):

devkit ▸ 1.2       ← 格式不对

[09:42:15.100] ✗ invalid input: "1.2" does not match x.y.z
               Enter version number (format: x.y.z):

devkit ▸ 1.2.0     ← 正确

[09:42:18.200] ✓ user.ask   answer=1.2.0
```

**多行输入**（用 `$EDITOR` 打开）：

```text
[09:42:20.400] ⏸ user.ask
               Enter release note (press 'e' to open $EDITOR):

devkit ▸ e         ← 打开 vim/nano

[09:42:25.600] ▸ editor.opened      /tmp/devkit_input_001.txt
[09:42:45.800] ✓ editor.saved       142 chars
[09:42:45.820] ✓ user.ask   answer=(multiline, 142 chars)
```

**等待类型区别**：

- `⏸ approval.required`：等待 y/n/a/t/d 这种"对当前外部动作的批准"
- `⏸ user.ask`：等待自然语言、选择或表单输入
- `▸ run_end (turn N)   waiting for next prompt...`（来自 run 多轮）：等待"下一轮 prompt"
- `⏸ plan_control = editable`（来自 plan 审阅）：等待 `/approve` `/reject` 或编辑 plan 文件

**中断等待**：

- `Esc`：取消当前输入，返回 INSERT 模式（不中断 run）
- `Ctrl+C`：中断整个 run（进入 §13.6 中断流程）
- `/skip`：跳过当前 `approval.required` / `user.ask` 等待块（如果 Agent 允许）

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
                  → /tool mcp auth github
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
  │  ├─ primary         /tool mcp auth github
  │  ├─ alternative     /tool mcp remove github (if not needed)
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
                  → /tool mcp auth github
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
  ○ Show diff
  ○ Continue (resume from event_07)        ← 仅当中断点可恢复时显示

  ↑↓/jk move   Enter confirm   d show diff   Esc cancel
```

**选择"Show diff"后**：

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
用 $EDITOR 打开 trace 文件
$EDITOR 不可用 → 终端打印路径 + event_id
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
  industry: 规划一下{1}  {2} 旅游攻略
  keywords1: [Cursor, Copilot, Claude Code]
  keywords2: [Cursor, Copilot, Claude Code]
  # 
expect:                         # 必填：期望（任选其一或多项）
  artifact: 类型        # 期望产物存在
  rows_at_least: 3                      # 行数下限
  fail_with: INPUT_INVALID              # 期望特定错误码
fixture:                        # 可选：引用 fixtures/ 下的输入文件
  workspace: empty
```

### 14.2 命令

```text
/test                       # 全量运行 test/cases/
/test --failed              # 仅运行上次失败或新增的用例
/test --case <id>           # 运行单个用例
/test new <name>            # 用最近一次成功 /run 的输入/产物固化新 case
```

参数说明：
- `--failed`：日常修复最常用，只跑失败和新增用例。
- `--case <id>`：精确定位单个测试，`id` 来自 `test/cases/<id>.test.yaml`。
- `new <name>`：从最近一次成功 run 复制 prompt、workspace fixture 和产物断言，生成可编辑测试骨架。
- CI / JSON 报告留给底层执行器，不作为交互主命令展示；需要时由 `/submit` 预检内部调用。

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

MCP (Model Context Protocol) 工具通过 `/tool mcp` 子命令体系管理，与自定义工具保持一致的交互体验。

### 17.1 命令

```text
/tool mcp list
/tool mcp status
/tool mcp add
/tool mcp remove <name>
/tool mcp enable <name>
/tool mcp disable <name>
/tool mcp auth <name>
/tool mcp test <name>
/tool mcp tools <name>
/tool mcp schema <name> <tool>
/tool mcp logs <name>
```

**命令归并说明**：
- 所有 MCP 相关操作统一使用 `/tool mcp` 前缀
- 与 `/tool list`、`/tool validate` 等自定义工具命令保持一致的命令风格
- MCP 和自定义工具的鉴权流程统一（见 §17.3）

### 17.2 添加流程

`/tool mcp add` 支持三种来源：

```text
devkit ▸ /tool mcp add

> ● From local config file       (.mcp/<name>.toml)
  ○ By command (stdio)           (本地可执行 server)
  ○ By endpoint URL (http/sse)   (远端 server)
  ○ Cancel
```

选定来源后发现 server 并要求**显式 export allowlist**（不默认全开，对齐 V2 §6.3.4）：

```text
Selected: From local config file
Path ▸ ./.mcp/github.toml

[10:11:02] ▸ mcp.discover   github
            transport   stdio (command: github-mcp-server)
            version     1.4.0       hash sha256:9f3c...
            tools       18 discovered

  选择要 export 的 tool（仅选中的进入 allowlist，其余不可调用）：
  [x] github.create_issue     ticket.create     → user_confirm
  [x] github.get_repo         repo.read         → auto_allow
  [ ] github.delete_repo      repo.delete       → deny（不建议 export）
  ... (15 more)

  Space 勾选   a 全选   n 全不选   Enter 确认
```

确认后写入 `.trismind/mcp.yaml`（server 声明 + export allowlist + 每个 tool 的 required_capabilities / 默认 control / 鉴权引用），并询问是否立即鉴权：

```text
[10:11:08] ✓ mcp.installed   github v1.4.0
            exported    2 tools (create_issue, get_repo)
            stdio src   github-mcp-server  hash sha256:9f3c... (verified)
            未鉴权。

> ● Bind auth now (/tool mcp auth github)
  ○ Skip auth, add disabled
  ○ Cancel
```

- 本地 stdio server 校验可执行文件来源 / 版本 / hash，并声明环境变量白名单与 stdout/stderr 脱敏（V2 Token Passthrough 约束）。
- export allowlist 之外的 tool 即使 server 暴露也不可调用。
- **工具权限策略映射**：根据 tool 的 `required_capabilities` 自动映射到三级策略（auto_allow / user_confirm / deny），显示在选择列表中供开发者参考。

### 17.3 鉴权

```text
devkit ▸ /tool mcp auth github

▸ Opening browser to https://auth.example.com/connect/github.default
▸ Required scopes: issues:read, issues:write
▸ Waiting...

✓ github.default bound
  Scopes: issues:read, issues:write
  Stored in: macOS Keychain
```

**统一鉴权流程**：
- MCP 工具和自定义工具使用相同的鉴权机制
- 鉴权凭据存储在系统密钥链中，不写入明文配置
- 运行时自动注入鉴权信息，通过 approval 流程保障安全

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
/prompt list   /prompt new   /prompt edit   /prompt remove   /prompt render-preview
/tool mcp list   /tool mcp status   /tool mcp add   /tool mcp remove
/tool mcp enable   /tool mcp disable   /tool mcp auth   /tool mcp test
/tool mcp tools   /tool mcp schema   /tool mcp logs
```

> DevKit 不内置任何 AI 提案 / 自动改文件能力。`/skill new` `/tool new` `/prompt new` 仅用内置模板生成骨架，所有内容由开发者通过 `/edit` 完成。

### 20.4 Session / Run 命令

```text
/resume   /resume <id>   /resume --list
/rewind   /rewind --files
/clear                                                   清空当前 Stream（不删历史）
/compact                                                 压缩当前 session 上下文
/context                                                 显示当前 ctx 占用与构成
/copy                                                    复制最后一条助手消息
/diff                                                    本次 run 的文件 diff
/run --plan <none|locked|editable>                       本次 run 的计划模式
/run step <n>   /run from <n>                            editable plan 单步/续跑
/run plan-edit  /run plan-reset                          editable plan 编辑/重置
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
3. **DevKit 不写业务文件**：所有 agent.yaml / skill / tool / prompt / knowledge 修改由开发者通过 `/edit` 完成；DevKit 仅生成骨架模板、运行、测试、提交、拉 trace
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
-- INSERT --   market-research / sess_042   ws_008:v   ctx 41%   $0.12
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

## 23. 典型开发者旅程（命令覆盖型演示脚本）

> 本节是产品原型的主演示脚本，不要求完全模拟真实开发者一天的自然顺序，而是以 `market-research-agent` 为统一案例，尽量覆盖 DevKit 的命令、状态、权限、Waterfall、Workspace 云端/本地状态和审核闭环。
> 演示者应优先按本节给出的命令、prompt、审批输入和路径输入操作；原型只需要识别这些触发词，就能稳定展示完整产品逻辑。

### 23.1 演示组织原则与覆盖地图

#### 23.1.1 编排原则

- **同类命令集中展示**：账号类、项目类、Skill/Tool/Prompt 类、Run 类、Workspace 类、测试/审核类分别成组，便于原型为同一类命令复用交互状态。
- **状态尽量覆盖**：Run 覆盖 `none` / `locked` / `editable`；Workspace 覆盖 `local` / `local+cloud` / `cloud` / `missing`；权限覆盖 `auto_allow` / `user_confirm` / `deny`。
- **演示不是唯一真实路径**：部分命令为了覆盖能力会集中演示，例如 `/skill import` 后马上 `/skill remove`；这代表产品状态展示，不代表推荐开发流程。
- **所有可变输入固定化**：Run prompt、Requirement 补充、`approval.required` 的 `d/y`、云端下载路径都在本节写死，便于原型精确匹配。

#### 23.1.2 命令覆盖地图

| 分组 | 覆盖命令 | 需要展示的关键状态 |
|---|---|---|
| 安装与账号 | `trismind`、`/register`、`/login`、`/logout`、`/help`、`/config`、`/theme` | 未登录、注册成功、登录成功、全局配置、主题切换 |
| 项目入口 | `/new`、`/open`、`/close`、`/delete` | 最近项目、云端项目、当前项目、关闭后回到全局层、删除确认 |
| 项目初始化 | `/init`、`/edit`、`/doctor`、`/env` | stub 文件、schema 校验、密钥脱敏、doctor error/warn/ready |
| Skill | `/skill new`、`/skill import`、`/skill list`、`/skill validate`、`/skill remove` | 本地 Skill、导入 Skill、校验失败/成功、引用清理 |
| Tool | `/tool new`、`/tool import`、`/tool list`、`/tool validate`、`/tool test`、`/tool remove` | Builtin/Custom/MCP 分类、schema、鉴权、测试结果 |
| MCP | `/tool mcp add`、`/tool mcp auth`、`/tool mcp status`、`/tool mcp tools`、`/tool mcp schema`、`/tool mcp logs`、`/tool mcp remove` | export allowlist、connection、`user_confirm`、失败日志 |
| Prompt | `/prompt new`、`/prompt list`、`/prompt edit`、`/prompt render-preview`、`/prompt remove` | L1-L7 分层、局部摘要、变量注入、脱敏预览 |
| Run | `/run --plan none`、`/run --plan locked`、`/run --plan editable`、`/approve`、`/reject`、`/skip`、`/back`、`/run step`、`/run from`、`/run plan-edit`、`/run plan-add`、`/run plan-del`、`/run plan-move`、`/run plan-reset` | 三种计划控制、Kiro 三阶段、计划编辑、单步执行、断点续跑、Waterfall、多轮 prompt |
| Workspace | `/workspace list`、`/workspace show`、`/workspace new`、`/workspace edit`、`/workspace upload`、`/workspace download`、`/workspace archive`、`/workspace delete`、`/workspace clean` | `●`、`☁`、`◌`，上传/下载路径、归档、DevKit 删除不显示 |
| 测试与发布 | `/test`、`/test --failed`、`/test --case`、`/test new`、`/diff`、`/submit`、`/review`、`/review --watch` | 失败诊断、增量测试、IDE diff/终端 diff、审核反馈 |
| 恢复与收尾 | `/ide`、`/offline status`、`/rewind`、`/resume`、`/compact`、`/delete`、`/close`、`/exit` | 离线可用能力、误操作回滚、session 恢复、上下文压缩 |

### 23.2 A 组：安装、注册、登录与全局设置

#### 步骤 A1：安装并首次启动

演示者在系统终端输入：

```bash
$ curl -fsSL https://get.trismind.dev | sh
$ trismind
```

期望显示：

```text
TrisMind DevKit · (no project) · (no session) · (no workspace)
Offline · (not logged in) · IDE: not connected · ctx 0% · $0.00

Suggested:
  /register          创建开发者账号
  /login             登录已有账号
  /new               新建 Agent 项目
  /open              打开最近项目或云端项目
  /help              查看完整命令
```

#### 步骤 A2：注册、登录、帮助与全局偏好

演示者依次输入：

```text
devkit ▸ /register
Email ▸ alice@example.com
Display name ▸ Alice

devkit ▸ /login
devkit ▸ /help
devkit ▸ /config set run.default_plan_control locked
devkit ▸ /config set workspace.default_mode versioned
devkit ▸ /theme set dark
```

期望显示：

```text
[10:01:20] ✓ register.success
            account   alice@example.com
            tier      developer

[10:02:31] ✓ login.success
            account   alice@example.com
            mode      Online

[10:02:40] ✓ config.updated
            run.default_plan_control      locked
            workspace.default_mode        versioned

[10:02:45] ✓ theme.updated   dark
```
进错误处理度条 
命令补全演示：输入 `/wo` 后按 `Tab`，候选列表显示：
workspace 三种模式是干嘛用的
```text
/workspace list
/workspace show  真实路径 是否本地
/workspace new --> init 
/workspace edit --> switch 
/workspace upload  删除云端相关内容
/workspace download 
/workspace archive
/workspace delete
/workspace clean 
           reset
```
session 被clear的时候，可以选择clear workspace

### 23.3 B 组：项目入口、初始化与本地编辑

#### 步骤 B1：打开项目选择器并新建项目

演示者先展示空项目入口：

```text
devkit ▸ /open
```

期望显示：

```text
Recent projects:
  (empty)

Cloud projects:
  ☁ market-research-agent-demo     not downloaded

Actions:
  /new       create local project
  /login     refresh cloud projects
```

新建项目：

```text
devkit ▸ /new
Name ▸ market-research-agent
Path ▸ ~/agents/market-research-agent
Template ▸ Full
```

期望输出：

```text
[10:03:18] ✓ new.done
            project       market-research-agent
            session       sess_001
            workspace     ws_001 (mode=versioned, state=local, fresh)

TrisMind DevKit · market-research-agent · sess_001 · ● ws_001:v
Online · alice@example.com · ctx 2% · $0.00 · plan:locked
```

#### 步骤 B2：初始化、编辑与自检

演示者依次输入：

```text
devkit ▸ /init
devkit ▸ /edit agent.yaml
```

`agent.yaml` 演示内容：

```yaml
name: market-research-agent
version: 0.1.0
description: 输入行业与竞品，产出竞品对照表

inputs:
  industry: { type: string, required: true }
  competitors: { type: array, items: string, required: true }

outputs:
  table: { type: file, path: ${WORKSPACE_OUTPUT}/comparison-table.md }

skills: [research_planner, table_composer]
tools: [web_search, url_fetcher]
prompts:
  system: prompts/system.md
  user: prompts/user.md
```

保存后：

```text
[10:08:22] ▸ workspace.fs.change   agent.yaml  +18 / -1   (via $EDITOR)
[10:08:22] ✓ schema.validate       agent.yaml ok
```

继续演示环境命令：

```text
devkit ▸ /env set BING_API_KEY=xxxxxxxxxxxxxxxx
devkit ▸ /env list
devkit ▸ /doctor
```

期望输出：

```text
[10:08:50] ✓ env.set
            key      BING_API_KEY
            scope    project (.trismind/.env, gitignored)
            value    xxxx****xxxx

[10:09:10] ▸ doctor.run
  ✓ project         market-research-agent valid
  ✓ agent.yaml      schema ok
  ⚠ skills          referenced but missing: research_planner, table_composer
  ⚠ tools           referenced but missing: web_search, url_fetcher
  ⚠ prompts         referenced but missing: prompts/system.md, prompts/user.md
```

#### 步骤 B3：关闭、重新打开与删除确认

为了覆盖项目层级切换，演示者输入：

```text
devkit ▸ /close
devkit ▸ /open
```

选择 `market-research-agent` 后：

```text
[10:10:02] ✓ project.opened
            project    market-research-agent
            session    sess_001
            workspace  ● ws_001 (versioned, local)
```

删除命令只演示确认态，不真正删除主项目：

```text
devkit ▸ /delete market-research-agent
```

期望显示：

```text
[10:10:20] ⏸ delete.confirm
            target   market-research-agent
            scope    local project
            effect   remove local project files and local index

Type project name to confirm, or Esc to cancel.
```

演示者按 `Esc` 取消：

```text
[10:10:25] ✓ delete.cancelled
```

### 23.4 C 组：Skill / Tool / Prompt 成组管理

#### 步骤 C1：Skill 建立、导入、列表、校验、移除

演示者输入：

```text
devkit ▸ /skill new research_planner
devkit ▸ /skill new table_composer
devkit ▸ /skill import ./examples/skills/source_quality
devkit ▸ /skill list
devkit ▸ /skill validate
devkit ▸ /skill remove source_quality
```

期望显示：

```text
[10:12:00] ✓ skill.scaffold   skills/research_planner/
                              ├ research_planner.skill.yaml
                              ├ research_planner.md
                              ├ scripts/
                              ├ templates/
                              └ reference/

[10:12:03] ✓ skill.scaffold   skills/table_composer/

[10:12:10] ✓ skill.imported   source_quality
            path     skills/source_quality/
            status   local, not referenced by agent.yaml

[10:12:15] ✓ skill.list
  research_planner   local   referenced   valid
  table_composer     local   referenced   valid
  source_quality     local   unreferenced valid

[10:12:18] ✓ skill.validate   3 valid

[10:12:25] ✓ skill.removed    source_quality
            references removed: 0
```

#### 步骤 C2：Tool 建立、导入、列表、校验、测试、移除

演示者输入：

```text
devkit ▸ /tool new web_search --kind http
devkit ▸ /tool new url_fetcher --kind http
devkit ▸ /tool import ./examples/tools/csv_writer
devkit ▸ /tool list
devkit ▸ /tool validate
devkit ▸ /tool test web_search --input '{"q":"Cursor pricing"}'
devkit ▸ /tool remove csv_writer
```

期望显示：

```text
[10:13:00] ✓ tool.scaffold   tools/web_search/
                             ├ tool.yaml
                             ├ src/
                             └ README.md

[10:13:03] ✓ tool.scaffold   tools/url_fetcher/

[10:13:10] ✓ tool.imported   csv_writer
            type     custom
            status   unreferenced

[10:13:15] ✓ tool.list
  builtin.file_read       builtin   enabled     auto_allow
  builtin.file_write      builtin   enabled     auto_allow
  web_search              custom    referenced  auto_allow
  url_fetcher             custom    referenced  auto_allow
  csv_writer              custom    unreferenced auto_allow

[10:13:18] ✓ tool.validate   3 custom tools valid

[10:13:30] ✓ tool.test       web_search
            input    {"q":"Cursor pricing"}
            output   hits=10

[10:13:35] ✓ tool.removed    csv_writer
```

#### 步骤 C3：Prompt 新建、列表、编辑、预览、移除

演示者输入：

```text
devkit ▸ /prompt new system
devkit ▸ /prompt new user
devkit ▸ /prompt new scratch
devkit ▸ /prompt list
devkit ▸ /prompt edit system
devkit ▸ /prompt render-preview system
devkit ▸ /prompt remove scratch
```

期望显示：

```text
[10:14:00] ✓ prompt.scaffold  prompts/system.md
[10:14:02] ✓ prompt.scaffold  prompts/user.md
[10:14:04] ✓ prompt.scaffold  prompts/scratch.md

[10:14:10] ✓ prompts.listed   7 layers, 5 files

┌─ Prompt 分层体系 ─────────────────────────────────────────────────────────────┐
│ 层级 │ 名称             │ 来源/路径                                      │ 状态       │
│ L1   │ 平台根系统提示词 │ builtin                                       │ locked     │
│ L2   │ 区域合规提示词   │ builtin:US                                    │ locked     │
│ L3   │ 企业治理提示词   │ org_12345                                     │ locked     │
│ L4   │ 项目级提示词     │ (未配置)                                      │ -          │
│ L5   │ Agent system     │ prompts/system.md                             │ 1.2KB ✓    │
│ L5   │ User template    │ prompts/user.md                               │ 0.4KB ✓    │
│ L6   │ Skill 局部摘要   │ 2 files (research_planner, table_composer)    │ dynamic    │
│ L7   │ Tool 局部摘要    │ 2 files (web_search, url_fetcher)             │ dynamic    │
└───────────────────────────────────────────────────────────────────────────────┘

[10:14:30] ✓ prompt.rendered
            source      prompts/system.md
            variables   user.input, workspace.id, plan_control
            redaction   secrets=1 connection_refs=0

[10:14:38] ✓ prompt.removed   scratch
```

### 23.5 D 组：权限策略、MCP 与鉴权

#### 步骤 D1：配置 policy，覆盖三种控制策略

演示者输入：

```text
devkit ▸ /edit .trismind/policy.yaml
```

演示内容：

```yaml
network:
  default: deny
  rules:
    - tool: web_search
      allow: [api.bing.microsoft.com, www.googleapis.com]
      methods: [GET]
    - tool: url_fetcher
      allow: [cursor.com, github.com, anthropic.com]
      methods: [GET]

workspace:
  read_paths: [${WORKSPACE_INPUT}/**, ${WORKSPACE_SHARED}/**]
  write_paths: [${WORKSPACE_OUTPUT}/**]

controls:
  default: auto_allow
  capabilities:
    workspace.read: auto_allow
    workspace.write: auto_allow
    web.read: auto_allow
    ticket.create: user_confirm
    external.delete: deny
```

保存并自检：

```text
devkit ▸ /doctor
[10:16:00] ✓ doctor.run   ok
```

#### 步骤 D2：添加 MCP、查看状态、Schema 与日志

演示者输入：

```text
devkit ▸ /tool mcp add
Endpoint ▸ https://mcp.github.example/sse
devkit ▸ /tool mcp status
devkit ▸ /tool mcp tools github
devkit ▸ /tool mcp schema github.create_issue
devkit ▸ /tool mcp logs github
```

期望显示：

```text
[10:17:00] ▸ mcp.discover   github
            tools       18 discovered

  选择要 export 的 tool：
  [x] github.create_issue     ticket.create     → user_confirm
  [x] github.get_repo         repo.read         → auto_allow
  [ ] github.delete_repo      repo.delete       → deny

[10:17:08] ✓ mcp.installed   github
            exported    2 tools
            auth        required

[10:17:20] ✓ mcp.status
  github   installed   auth=missing   exported=2   last_check=ok

[10:17:30] ✓ mcp.schema github.create_issue
            inputs   repo, title, body, labels
            control  user_confirm
```

鉴权：

```text
devkit ▸ /tool mcp auth github
```

期望输出：

```text
[10:18:00] ▸ auth.start   github
            scopes    issues:read, issues:write
            browser   opened

[10:18:18] ✓ auth.bound
            connection  github.default
            stored      macOS Keychain
```

移除 MCP 只演示确认态：

```text
devkit ▸ /tool mcp remove github
```

期望显示：

```text
[10:18:30] ⏸ mcp.remove.confirm
            exported tools will be disabled: github.create_issue, github.get_repo
            Confirm? [y/n]
```

演示者输入 `n`：

```text
[10:18:32] ✓ mcp.remove.cancelled
```

### 23.6 E 组：Run 三种计划控制、Waterfall 与多轮对话

本组是演示重点。它必须展示：`none` 直接执行、`locked` 只读计划、`editable` 三阶段计划、计划 TUI 操作、计划命令操作、单步执行、从指定步骤续跑、Waterfall 折叠/展开、错误跳转、Trace 打开、Diff/Artifact 命令、审批拦截和多轮追加 prompt。

#### 步骤 E1：`none` 快速运行，只展示最短 Waterfall

演示者输入：

```text
devkit ▸ /run --plan none "行业=AI编程助手 竞品=Cursor,Copilot,Claude Code 输出=Markdown表格"
```

期望输出：

```text
[10:20:00.100] ▸ session_start     sess_001 + ● ws_001:v
[10:20:00.112] ✓ plan_control      none
[10:20:00.180] ✓ prompt_rendered   scope=agent layers=7
[10:20:00.360] ✓ knowledge_retrieval top_k=8 hits=6
[10:20:01.020] ✓ tool.web_search   q="Cursor AI editor pricing"
[10:20:02.130] ✓ tool.web_search   q="GitHub Copilot pricing"
[10:20:03.240] ✓ tool.web_search   q="Claude Code CLI"
[10:20:04.100] ✓ skill.research_planner  items=3 related_ops=tool#1-3
[10:20:04.700] ✓ skill.table_composer    rows=3 cols=5
[10:20:04.760] ✓ file_write        ${WORKSPACE_OUTPUT}/comparison-table.md
[10:20:04.800] ✓ workspace_snapshot ws_001:v2
[10:20:04.850] ✓ run_end (turn 1)  waiting for next prompt...
```

演示者按 `Esc` 进入 NORMAL 模式，再按 `Enter` 展开 `prompt_rendered`，期望显示：

```text
[10:20:00.180] ▾ prompt_rendered   scope=agent layers=7
  ├─ layers
  │  ├─ L1_platform         builtin                         0.6k tokens
  │  ├─ L2_region           US compliance                   0.2k tokens
  │  ├─ L3_enterprise       org_12345                       0.3k tokens
  │  ├─ L4_project          (not configured)
  │  ├─ L5_agent_system     prompts/system.md               1.2k tokens
  │  ├─ L6_skill            injected on skill_call          dynamic
  │  └─ L7_tool             injected on tool_call           dynamic
  ├─ variables
  │  ├─ user.input          "行业=AI编程助手 ..."
  │  ├─ workspace.id        ws_001
  │  ├─ plan_control        none
  │  └─ run.capability      auto → basic
  ├─ redaction              secrets=1 connection_refs=0
  ├─ total_tokens           3.8k
  └─ trace_ref              .trismind/runs/run_001/trace.jsonl#L12-L31
```

继续按 `T`：

```text
[10:20:05.000] ▸ trace.open
            target   .trismind/runs/run_001/trace.jsonl#L12-L31
            editor   $EDITOR
```

按 `c` 折叠当前 OP，按 `/pricing` 搜索，按 `n/N` 跳转匹配，按 `:w trace-snippet.md` 导出当前展开内容。

#### 步骤 E2：`locked` 展示只读计划和自动执行

演示者输入：

```text
devkit ▸ /run --plan locked "对比 Cursor、Copilot、Claude Code 的定位、定价和亮点"
```

期望输出：

```text
[10:21:00.100] ▸ session_start     sess_001 + ● ws_001:v
[10:21:00.150] ▸ plan_control = locked

┌─ Execution plan (locked) ─────────────────────────────────────┐
│ 1. retrieve  knowledge:industry-overview  top_k=8             │
│ 2. tool      web_search ×3                                    │
│ 3. tool      url_fetcher ×3                                   │
│ 4. skill     research_planner collect & dedup                 │
│ 5. skill     table_composer rows=3 cols=5                     │
│ 6. write     ${WORKSPACE_OUTPUT}/comparison-table.md          │
└───────────────────────────────────────────────────────────────┘

plan_control=locked → 只读展示，3s 后自动执行。
Actions:
  /approve      立即执行
  /reject       停止本次 run
```

演示者输入：

```text
devkit ▸ /approve
```

期望输出：

```text
[10:21:03.100] ✓ plan_approved   locked
[10:21:03.200] ▸ tool.web_search ...
```

演示者按 `E`，如果本轮没有错误，底部提示：

```text
No errors found
```

#### 步骤 E3：`editable` 进入 Requirement → Design → Task 三阶段

演示者必须输入：

```text
devkit ▸ /run --plan editable "做一份 AI 编程助手竞品分析"
```

期望输出：

```text
[10:22:00.100] ▸ run.start
            session      sess_001
            workspace    ● ws_001 (versioned, local)
            plan_control editable
            capability   advanced (auto because editable)

[10:22:02.000] ⏸ requirement_phase   waiting for input

┌─ Requirement ───────────────────────────────────────────────┐
│ 缺少可执行输入：行业、竞品列表、输出格式、分析维度。         │
│ 可直接输入补充信息，或 /reject 放弃本次 run。                │
└─────────────────────────────────────────────────────────────┘
```

演示者必须输入：

```text
devkit ▸ 行业=AI编程助手 竞品=Cursor,Copilot,Claude Code 输出=Markdown表格 维度=定位,功能,定价,亮点,官网链接
```

期望进入 Design：

```text
[10:22:40.000] ✓ requirement_confirmed
            industry     AI编程助手
            competitors  Cursor, Copilot, Claude Code
            output       Markdown table

[10:22:41.000] ⏸ design_phase   waiting for review

┌─ Design ────────────────────────────────────────────────────┐
│ 1. web_search 搜索三个竞品的官网与定价页                    │
│ 2. url_fetcher 抓取官网页面                                 │
│ 3. research_planner 去重并抽取事实                          │
│ 4. table_composer 输出 Markdown 表格                        │
│ 5. tdc_decision 校验输出完整性与事实一致性                  │
│ 6. 写入 ${WORKSPACE_OUTPUT}/comparison-table.md             │
│                                                             │
│ /approve design   进入 Task plan                            │
│ /back             回到 Requirement                          │
│ /reject           放弃本次 run                              │
└─────────────────────────────────────────────────────────────┘
```

演示者输入：

```text
devkit ▸ /approve design
```

#### 步骤 E4：Task plan TUI 操作演示

期望显示可编辑计划：

```text
[10:23:00.000] ⏸ task_phase   waiting for execution approval

┌─ Execution plan (editable) ─────────────────────────────────┐
│ > 1. retrieve  knowledge:industry-overview top_k=8          │
│   2. tool      web_search q="Cursor AI editor pricing"      │
│   3. tool      web_search q="GitHub Copilot pricing"        │
│   4. tool      web_search q="Claude Code CLI"               │
│   5. tool      url_fetcher url={from step 2}                │
│   6. tool      url_fetcher url={from step 3}                │
│   7. tool      url_fetcher url={from step 4}                │
│   8. skill     research_planner                             │
│   9. skill     table_composer format=markdown               │
│  10. tdc       output_validation                            │
│  11. write     ${WORKSPACE_OUTPUT}/comparison-table.md      │
│                                                             │
│ NORMAL: j/k 选择  Enter 编辑  i/a 插入  dd 删除  yy 复制    │
│         p 粘贴   Ctrl+↑/↓ 移动   ? 帮助                    │
│ INSERT: /approve  /run step <n>  /run from <n>              │
│         /run plan-edit  /run plan-add  /run plan-del        │
│         /run plan-move  /run plan-reset  /reject            │
└─────────────────────────────────────────────────────────────┘
```

演示者按 `j` 移到 step 2，再按 `Enter`，期望进入 inline 参数编辑：

```text
┌─ Edit step 2: tool.web_search ──────────────────────────────┐
│ target      web_search                                      │
│ query    ▸  Cursor AI editor pricing                        │
│ count    ▸  10                                               │
│ market   ▸  en-US                                            │
│                                                             │
│ Tab 下一字段   Esc 保存   Ctrl+C 取消                       │
└─────────────────────────────────────────────────────────────┘
```

演示者把 `count` 从 `10` 改成 `5`，按 `Esc` 保存：

```text
[10:23:20.000] ✓ plan.step_updated   step=2 param=count 10→5
            file     .trismind/runs/run_002/plan.yaml
```

演示者按 `a` 在 step 2 后插入步骤：

```text
┌─ 插入步骤 ─────────────────────────────────────────────────┐
│ > ● retrieve     从 knowledge 检索                         │
│   ○ tool         调用工具                                  │
│   ○ skill        调用 skill                                │
│   ○ tdc          添加校验                                  │
│   ○ write        写入文件                                  │
└────────────────────────────────────────────────────────────┘
```

选择 `tool`，填写：

```text
tool   ▸ url_fetcher
url    ▸ https://cursor.com/pricing
```

期望输出：

```text
[10:23:40.000] ✓ plan.step_inserted   after=2 new_step=3 tool.url_fetcher
[10:23:40.030] ✓ plan.validate        ok (12 steps)
```

演示者按 `dd` 删除刚插入的 step 3，再按 `p` 粘贴回原处：

```text
[10:23:50.000] ✓ plan.step_deleted    step=3 copied_to_clipboard
[10:23:53.000] ✓ plan.step_pasted     before=4 restored=tool.url_fetcher
```

#### 步骤 E5：Task plan 命令操作演示

演示者切回 INSERT 模式，输入：

```text
devkit ▸ /run plan-add 'tdc citation_check min_sources=3'
```

期望输出：

```text
[10:24:00.000] ✓ plan.step_added
            step     13
            type     tdc
            target   citation_check
```

演示者输入：

```text
devkit ▸ /run plan-move 13 10
devkit ▸ /run plan-del 12
```

期望输出：

```text
[10:24:08.000] ✓ plan.step_moved     13 → 10
[10:24:12.000] ✓ plan.step_deleted   step=12
[10:24:12.030] ✓ plan.validate       ok (12 steps)
```

演示 `$EDITOR` 降级路径：

```text
devkit ▸ /run plan-edit
```

期望输出：

```text
[10:24:20.000] ▸ plan.edit_open
            target   .trismind/runs/run_002/plan.yaml
            editor   $EDITOR
            tip      保存后 DevKit 会实时校验并刷新计划块
```

演示者故意删除 step 8 的 `target` 字段并保存，期望展示校验失败：

```text
[10:24:30.000] ▸ plan.file_changed   plan.yaml
[10:24:30.040] ✗ plan.validate       failed

  ─ Error ─────────────────────────────────────────────
  line 42: step id=8 missing required field "target"
  line 55: step id=10 depends on undefined output step 8
  ─────────────────────────────────────────────────────

  Suggested:
    /run plan-edit        修复 YAML 错误
    /run plan-reset       恢复到上次有效版本
    E                     跳到错误 OP
```

演示者按 `E`，当前光标跳到 `✗ plan.validate` 并自动展开；按 `T` 打开对应 trace。然后输入：

```text
devkit ▸ /run plan-reset
```

期望输出：

```text
[10:24:45.000] ✓ plan.reset
            restored_from   last_valid_plan
            steps           12
```

#### 步骤 E6：单步执行、断点与从指定步骤续跑

演示者输入：

```text
devkit ▸ /run step 1
```

期望输出：

```text
[10:25:00.000] ▸ plan.single_step   step=1 retrieve knowledge:industry-overview
[10:25:00.180] ✓ knowledge_retrieval top_k=8 hits=6
[10:25:00.200] ⏸ plan.paused
            completed   step 1
            next        /run step 2 | /run from 2 | /approve | /reject
```

继续单步：

```text
devkit ▸ /run step 2
```

期望输出：

```text
[10:25:10.000] ▸ plan.single_step   step=2 tool.web_search
[10:25:11.200] ✓ tool.web_search    q="Cursor AI editor pricing" hits=10
[10:25:11.230] ⏸ plan.paused
            completed   step 2
            stored      step_outputs.step_2
```

演示者从 step 3 续跑到结束：

```text
devkit ▸ /run from 3
```

期望输出：

```text
[10:25:20.000] ▸ plan.partial_run   from_step=3 to_step=12
[10:25:20.100] ✓ tool.web_search    q="GitHub Copilot pricing"
[10:25:21.200] ✓ tool.web_search    q="Claude Code CLI"
[10:25:22.300] ✓ tool.url_fetcher   cursor.com/pricing
[10:25:23.400] ✓ tool.url_fetcher   github.com/features/copilot
[10:25:24.500] ✓ tool.url_fetcher   anthropic.com/claude-code
[10:25:25.600] ✓ skill.research_planner  items=3 related_ops=tool#2-7
[10:25:26.200] ✓ skill.table_composer    rows=3 cols=6
[10:25:26.400] ✓ tdc_decision       citation_check pass
[10:25:26.520] ✓ tdc_decision       output_validation pass
[10:25:26.700] ✓ file_write         ${WORKSPACE_OUTPUT}/comparison-table.md
[10:25:26.850] ✓ workspace_snapshot ws_001:v3
[10:25:26.900] ✓ run_end (turn 1)   waiting for next prompt...
```

#### 步骤 E7：Waterfall 完整展开与命令操作

演示者在 NORMAL 模式依次展示这些操作：

```text
Enter / o     展开当前 OP
c             折叠当前 OP
E             跳到下一个错误 OP
W             跳到下一个 warning OP
T             打开当前 OP 的 trace_ref
/Cursor       搜索 Cursor
n / N         下一个/上一个匹配
:w run.md     导出当前展开内容
:diff         打开 diff
?             显示键位帮助
Esc           回 INSERT
```

必须至少展开以下 OP：

```text
prompt_rendered       展示 L1-L7、variables、redaction、trace_ref
knowledge_retrieval   展示 query、index、hits、filtered、duration
tool.web_search       展示 request、response、side_effects、policy
skill.research_planner 展示 inputs、prompt_injected、related_ops、outputs
tdc_decision          展示 constraint_type、checks、trace_ref
file_write            展示 path、size、mode、diff_summary、preview
model_output 展示模型的回复
workspace_snapshot    展示 versioned snapshot、changed_files、rollback_ref
run_end               展示 duration、tokens、cost、next actions
```

展开 `tool.web_search` 时，期望显示：

```text
[10:25:21.200] ▾ tool.web_search    q="GitHub Copilot pricing" 1.1s
  ├─ request
  │  ├─ endpoint        https://api.bing.microsoft.com/v7.0/search
  │  ├─ method          GET
  │  ├─ params          q="GitHub Copilot pricing" count=10
  │  └─ auth            BING_API_KEY (masked)
  ├─ policy
  │  ├─ capability      web.read
  │  ├─ control         auto_allow
  │  └─ matched_rule    .trismind/policy.yaml#L4-L7
  ├─ response
  │  ├─ status          200 OK
  │  ├─ hits            10
  │  └─ top_result      github.com/features/copilot
  ├─ side_effects       network read only
  └─ trace_ref          .trismind/runs/run_002/trace.jsonl#L72-L91
```

展开 `workspace_snapshot` 时，期望显示：

```text
[10:25:26.850] ▾ workspace_snapshot ws_001:v3
  ├─ mode              versioned
  ├─ changed_files
  │  └─ workspace/output/comparison-table.md  +48/-0
  ├─ previous_version  ws_001:v2
  ├─ rollback_ref      snapshot:ws_001:v2
  └─ next              /rewind 可回滚到上个 snapshot
```

#### 步骤 E8：多轮追加、运行中命令与 user_confirm

演示者输入：

```text
devkit ▸ 加一栏官网链接，并把亮点拆成核心功能和差异化
```

期望输出：

```text
[10:26:10.000] ▸ turn 2   appending prompt to sess_001
[10:26:10.080] ✓ prompt_rendered    scope=agent layers=7
[10:26:10.900] ✓ skill.table_composer  rows=3 cols=6
[10:26:11.020] ✓ file_write  ${WORKSPACE_OUTPUT}/comparison-table.md  mode=versioned new=comparison-table_v2.md
[10:26:11.100] ✓ run_end (turn 2)   waiting for next prompt...
```

运行中输入命令必须走命令路由，不被当作 prompt：

```text
devkit ▸ /artifacts
```

期望输出：

```text
Artifacts (ws_001):
  comparison-table.md       2.1 KB   v1
  comparison-table_v2.md    2.8 KB   v2

Suggested:
  /open ws_001/comparison-table_v2.md
  /diff
```

演示者输入：

```text
devkit ▸ /diff
```

期望：已连接 IDE 时打开 IDE diff；未连接 IDE 时在终端显示 Claude Code 风格 diff。

继续触发审批：

```text
devkit ▸ 需要发布到 GitHub issue
```

期望进入 `approval.required`，演示者先输入 `d` 查看 payload，再输入 `y` 批准。完整精确脚本见 §23.12。

### 23.7 F 组：Workspace 本地/云端/缺失状态

#### 步骤 F1：列出、查看、新建与编辑 Workspace

演示者输入：

```text
devkit ▸ /workspace list
devkit ▸ /workspace show ws_001
devkit ▸ /workspace new --mode direct --name scratch-direct
devkit ▸ /workspace new --mode readonly --name frozen-input
devkit ▸ /workspace edit ws_001
```

期望显示：

```text
Workspaces:
  > ● ws_001           versioned   local       current
    ● scratch-direct   direct      local       empty
    ● frozen-input     readonly    local       input only

[10:28:20] ✓ workspace.updated
            ws_001 mode=versioned
            conflict check: ok
```

#### 步骤 F2：上传、云端下载、归档、删除、清理

演示者输入：

```text
devkit ▸ /workspace upload ws_001
devkit ▸ /workspace list
```

期望显示：

```text
[10:30:08] ✓ workspace.uploaded
            id       ws_001
            state    local+cloud
            cloud    ☁ ws_001

Workspaces:
  > ● ws_001          versioned   local+cloud   14 artifacts   current
    ☁ ws_cloud_017   versioned   cloud         9 artifacts    not downloaded
    ◌ ws_old_manual  readonly    missing       5 artifacts    folder removed
```

选择云端 Workspace：

```text
devkit ▸ /workspace download ws_cloud_017
Download path ▸ workspace/ws_cloud_017
```

期望输出：

```text
[10:31:16] ✓ workspace.downloaded
            id       ws_cloud_017
            state    local+cloud
            path     workspace/ws_cloud_017
```

归档与删除：

```text
devkit ▸ /workspace archive ws_cloud_017
devkit ▸ /workspace delete scratch-direct
devkit ▸ /workspace clean --missing
```

期望显示：

```text
[10:32:10] ✓ workspace.archived   ws_cloud_017
[10:32:20] ✓ workspace.deleted    scratch-direct
            visibility removed from picker
[10:32:30] ✓ workspace.clean      removed missing records: ws_old_manual
```

显示语义：
- `●` 深色：本地存在，可以直接使用；若同时有云端副本，状态为 `local+cloud`。
- `☁` 云端：只在云端，选择后必须进入下载流程并输入路径。
- `◌` 浅色：最近记录还在，但本地目录被开发者手动通过文件系统删除。
- 通过 `/workspace delete` 删除的记录不再出现在 picker。

### 23.8 G 组：测试、Diff、提交、审核、离线与恢复

#### 步骤 G1：测试用例与失败修复

演示者输入：

```text
devkit ▸ /test new "basic AI coding assistants"
devkit ▸ /test
```

期望先创建测试，再显示一次失败：

```text
[10:35:10] ▸ test.run   cases=2
  ✓ basic-ai-coding-assistants
  ✗ empty-keywords-should-error

diag   research_planner 未对空 competitors 做校验
```

演示者输入：

```text
devkit ▸ /edit skills/research_planner/research_planner.skill.yaml
devkit ▸ /test --failed
devkit ▸ /test --case basic-ai-coding-assistants
```

期望输出：

```text
[10:36:00] ✓ test.run   scope=last-failed-or-new   1 passed
[10:36:20] ✓ test.run   case=basic-ai-coding-assistants   passed
```

#### 步骤 G2：IDE、Diff、提交与审核

演示者输入：

```text
devkit ▸ /ide
devkit ▸ /diff
devkit ▸ /submit
devkit ▸ /review
devkit ▸ /review --watch
```

`/diff` 展示规则：

```text
if IDE connected:
  open VSCode/Cursor diff view
else:
  render Claude Code-style terminal diff
```

期望审核反馈：

```text
[12:32:08] 🔔 review.update    rev_312
            status     CHANGES_REQUESTED
            comments   3

[1] blocker  tools/web_search.tool.yaml       missing allowed_hosts
[2] blocker  skills/table_composer.skill.yaml columns order unstable
[3] minor    agent.yaml                       add examples
```

演示者修复后输入：

```text
devkit ▸ /test --failed
devkit ▸ /diff --since=submit
devkit ▸ /submit --bump patch
devkit ▸ /review --watch
```

期望终态：

```text
[14:42:21] ✓ APPROVED
            published market-research-agent v0.1.1
```

#### 步骤 G3：离线、回滚、恢复与上下文压缩

演示网络中断：

```text
[12:42:09] ✗ network.error
            code      NETWORK_OFFLINE
            message   无法访问开发者中心。已自动切换到离线模式。
```

演示者输入：

```text
devkit ▸ /offline status
devkit ▸ /edit agent.yaml
devkit ▸ /rewind
devkit ▸ /compact
devkit ▸ /resume sess_001
```

期望显示：

```text
[12:42:10] ✓ offline.status
            available   /edit, /test, /run(local), /diff, /doctor, /rewind
            paused      /submit, /review, /tool mcp auth

[12:47:21] ✓ rewind.done
            restored to previous workspace snapshot

[12:50:00] ✓ compact.done
            wrote .trismind/session/sess_001_summary.md

[14:32:11] ✓ resume.done
            project        market-research-agent
            workspace      ● ws_001 (versioned, local+cloud)
            last_action    /diff --since=submit
```

最终收尾：

```text
devkit ▸ /close
devkit ▸ /logout
devkit ▸ /exit
```

### 23.9 精确触发词总表（原型匹配）

| 场景 | 演示者输入 | 期望系统结果 |
|---|---|---|
| 新建项目 | `/new`，名称输入 `market-research-agent`，初始化选 `Full` | 生成项目骨架，进入 `sess_001` + `ws_001(versioned)` |
| 首次 run | `/run --plan editable "做一份 AI 编程助手竞品分析"` | 进入 Requirement → Design → Task 三阶段 |
| Requirement 补充 | `行业=AI编程助手 竞品=Cursor,Copilot,Claude Code 输出=Markdown表格 维度=定位,功能,定价,亮点,官网链接` | 需求确认，进入 Design |
| 批准 Design | `/approve design` | 生成可编辑 Task plan |
| TUI 编辑步骤 | 在 Task plan 中按 `j`、`Enter`、把 `count` 改为 `5`、按 `Esc` | 当前步骤参数更新，`plan.yaml` 实时校验 |
| 插入步骤 | 在 Task plan 中按 `a`，选择 `tool`，输入 `url_fetcher` 和 `https://cursor.com/pricing` | 新增一步并刷新 step 编号 |
| 删除/粘贴步骤 | 在 Task plan 中按 `dd`，再按 `p` | 删除步骤进入剪贴板，再粘贴恢复 |
| 命令追加步骤 | `/run plan-add 'tdc citation_check min_sources=3'` | 末尾追加 TDC 校验步骤 |
| 命令移动步骤 | `/run plan-move 13 10` | 将新增步骤移动到第 10 步 |
| 命令删除步骤 | `/run plan-del 12` | 删除第 12 步并重新校验 |
| 文本编辑计划 | `/run plan-edit` | 用 `$EDITOR` 打开 `.trismind/runs/<run_id>/plan.yaml` |
| 计划校验失败 | 删除 step 8 的 `target` 字段并保存 | Waterfall 出现 `✗ plan.validate failed` |
| 错误跳转 | `E` | 光标跳到错误 OP 并自动展开 |
| 打开 Trace | `T` | 用 `$EDITOR` 打开当前 OP 的 `trace_ref` |
| 重置计划 | `/run plan-reset` | 恢复到上次有效 plan |
| 单步执行 | `/run step 1`、`/run step 2` | 逐步执行并停在 `plan.paused` |
| 从指定步骤续跑 | `/run from 3` | 从第 3 步继续执行剩余步骤 |
| 执行计划 | `/approve` | 输出完整 Waterfall：`prompt_rendered`、`knowledge_retrieval`、`tool_call`、`skill_call`、`file_write` |
| Waterfall 操作 | `Enter`、`c`、`/Cursor`、`n`、`:w run.md`、`:diff`、`?`、`Esc` | 展开/折叠 OP、搜索、导出、打开 diff、查看键位 |
| 多轮追加 | `加一栏官网链接，并把亮点拆成核心功能和差异化` | 同一 session/workspace 下出现 `turn 2`，更新同一产物 |
| 触发 GitHub 外发 | `需要发布到 GitHub issue` | 出现 `approval.required`，等待 `y/n/a/t/d` |
| 查看 payload | `d` | 展开完整 payload 摘要，敏感信息脱敏 |
| 批准本次 | `y` | 继续执行，若未鉴权则进入 auth 引导 |
| MCP 鉴权 | `/tool mcp auth github` | 统一鉴权流程，绑定 GitHub connection |
| 上传 Workspace | `/workspace upload ws_001` | Workspace 显示 `local+cloud` 和 `☁` 标识 |
| 打开云端 Workspace | `/run` 后在 picker 选择 `☁ ws_cloud_017` | 要求输入下载路径 |
| 下载路径 | `workspace/ws_cloud_017` | 下载后进入 `local+cloud` 状态 |
| 手动删除本地目录 | 演示前把 `workspace/ws_old_manual` 从文件系统删除，再 `/workspace list` | 该行浅色 `◌ missing` |
| DevKit 删除 | `/workspace delete ws_tmp` | 删除后该 workspace 不再出现在 picker |
| 审核反馈修复 | `/review`、`/edit ...`、`/test --failed`、`/diff --since=submit` | 展示反馈定位、手动修复、增量测试和 diff |

### 23.10 J1：从零创建并跑通 market-research-agent

#### 步骤 1：登录与新建项目

```text
devkit ▸ /login
[10:02:31] ✓ login.success
            account   alice@example.com
            mode      Online

devkit ▸ /new
```

新建向导输入：

```text
Name ▸ market-research-agent
Path ▸ ~/agents/market-research-agent
Template ▸ Full
```

期望输出：

```text
[10:03:18] ✓ new.done
            project       market-research-agent
            session       sess_001
            workspace     ws_001 (mode=versioned, state=local, fresh)

TrisMind DevKit · market-research-agent · sess_001 · ws_001:v
Online · alice@example.com · ctx 2% · $0.00 · plan:locked
```

#### 步骤 2：生成骨架并手写配置

```text
devkit ▸ /skill new research_planner
devkit ▸ /skill new table_composer
devkit ▸ /tool new web_search --kind http
devkit ▸ /tool new url_fetcher --kind http
devkit ▸ /prompt new system
devkit ▸ /prompt new user
devkit ▸ /edit agent.yaml
```

`agent.yaml` 演示内容：

```yaml
name: market-research-agent
version: 0.1.0
description: 输入行业与竞品，产出竞品对照表

inputs:
  industry: { type: string, required: true }
  competitors: { type: array, items: string, required: true }

outputs:
  table: { type: file, path: ${WORKSPACE_OUTPUT}/comparison-table.md }

skills: [research_planner, table_composer]
tools: [web_search, url_fetcher]
prompts:
  system: prompts/system.md
  user: prompts/user.md
```

保存后期望输出：

```text
[10:08:22] ▸ workspace.fs.change   agent.yaml  +18 / -1   (via $EDITOR)
[10:08:22] ✓ schema.validate       agent.yaml ok
```

#### 步骤 3：Prompt 分层与预览

```text
devkit ▸ /prompt list
```

期望输出：

```text
[10:09:05] ✓ prompts.listed   7 layers, 4 files

┌─ Prompt 分层体系 ─────────────────────────────────────────────────────────────┐
│ 层级 │ 名称             │ 来源/路径                                      │ 状态       │
│ L1   │ 平台根系统提示词 │ builtin                                       │ locked     │
│ L2   │ 区域合规提示词   │ builtin:US                                    │ locked     │
│ L3   │ 企业治理提示词   │ org_12345                                     │ locked     │
│ L4   │ 项目级提示词     │ (未配置)                                      │ -          │
│ L5   │ Agent system     │ prompts/system.md                             │ 1.2KB 8v ✓ │
│ L5   │ User template    │ prompts/user.md                               │ 0.4KB 3v ✓ │
│ L6   │ Skill 局部摘要   │ 2 files (research_planner, table_composer)    │ dynamic    │
│ L7   │ Tool 局部摘要    │ (未配置)                                      │ dynamic    │
└───────────────────────────────────────────────────────────────────────────────┘
```

```text
devkit ▸ /prompt render-preview system
```

期望输出：

```text
[10:09:20] ▸ prompt.render   prompts/system.md
            variables   user.input="对比 Cursor、Copilot、Claude Code"
                        workspace.id="ws_001"
                        plan_control="locked"
            redaction   secrets=0 connection_refs=0

[10:09:21] ✓ prompt.rendered   preview=50 lines
```

#### 步骤 4：配置权限与自检

```text
devkit ▸ /edit .trismind/policy.yaml
```

演示内容：

```yaml
network:
  default: deny
  rules:
    - tool: web_search
      allow: [api.bing.microsoft.com, www.googleapis.com]
      methods: [GET]
    - tool: url_fetcher
      allow: [cursor.com, github.com, anthropic.com]
      methods: [GET]

workspace:
  read_paths: [${WORKSPACE_INPUT}/**, ${WORKSPACE_SHARED}/**]
  write_paths: [${WORKSPACE_OUTPUT}/**]

controls:
  default: auto_allow
  capabilities:
    workspace.read: auto_allow
    workspace.write: auto_allow
    web.read: auto_allow
    ticket.create: user_confirm
    external.delete: deny
```

```text
devkit ▸ /doctor
[10:10:30] ✓ doctor.run   ok
```

### 23.11 J2：Run 三阶段、Waterfall 与多轮触发词

#### 步骤 1：用 editable plan 触发三阶段

演示者必须输入：

```text
devkit ▸ /run --plan editable "做一份 AI 编程助手竞品分析"
```

期望输出：

```text
[10:20:00] ▸ run.start
            session      sess_001
            workspace    ws_001 (versioned, local)
            plan_control editable
            capability   advanced (auto because editable)

[10:20:02] ⏸ requirement_phase   waiting for input

┌─ Requirement ───────────────────────────────────────────────┐
│ 缺少可执行输入：行业、竞品列表、输出格式、分析维度。         │
│ 请直接输入补充信息。                                       │
└─────────────────────────────────────────────────────────────┘
```

演示者必须输入：

```text
devkit ▸ 行业=AI编程助手 竞品=Cursor,Copilot,Claude Code 输出=Markdown表格 维度=定位,功能,定价,亮点,官网链接
```

期望输出：

```text
[10:20:40] ✓ requirement_confirmed
            industry     AI编程助手
            competitors  Cursor, Copilot, Claude Code
            output       Markdown table

[10:20:41] ⏸ design_phase   waiting for review

┌─ Design ────────────────────────────────────────────────────┐
│ 1. web_search 搜索三个竞品的官网与定价页                    │
│ 2. url_fetcher 抓取官网页面                                 │
│ 3. research_planner 去重并抽取事实                          │
│ 4. table_composer 输出 Markdown 表格                        │
│ 5. 写入 ${WORKSPACE_OUTPUT}/comparison-table.md             │
└─────────────────────────────────────────────────────────────┘
```

演示者输入：

```text
devkit ▸ /approve design
```

期望输出：

```text
[10:21:05] ✓ design_approved
[10:21:06] ⏸ task_phase   waiting for execution approval

┌─ Execution plan (editable) ─────────────────────────────────┐
│ > 1. retrieve  knowledge:industry-overview top_k=8          │
│   2. tool      web_search q="Cursor AI editor pricing"      │
│   3. tool      web_search q="GitHub Copilot pricing"        │
│   4. tool      web_search q="Claude Code CLI"               │
│   5. tool      url_fetcher url={from step 2}                │
│   6. tool      url_fetcher url={from step 3}                │
│   7. tool      url_fetcher url={from step 4}                │
│   8. skill     research_planner                             │
│   9. skill     table_composer format=markdown               │
│  10. tdc       output_validation                            │
│  11. write     ${WORKSPACE_OUTPUT}/comparison-table.md      │
│                                                              │
│ NORMAL: j/k 选择  Enter 编辑  i/a 插入  dd 删除  yy 复制    │
│         p 粘贴   Ctrl+↑/↓ 移动   ? 帮助                    │
│ INSERT: /approve  /run step <n>  /run from <n>              │
│         /run plan-edit  /run plan-add  /run plan-del        │
│         /run plan-move  /run plan-reset  /reject            │
└─────────────────────────────────────────────────────────────┘
```

#### 步骤 2：可编辑计划 TUI 操作

演示者按 `j` 移到 step 2，再按 `Enter`，期望显示：

```text
┌─ Edit step 2: tool.web_search ──────────────────────────────┐
│ target      web_search                                      │
│ query    ▸  Cursor AI editor pricing                        │
│ count    ▸  10                                               │
│ market   ▸  en-US                                            │
│                                                             │
│ Tab 下一字段   Esc 保存   Ctrl+C 取消                       │
└─────────────────────────────────────────────────────────────┘
```

演示者把 `count` 改为 `5`，按 `Esc` 保存：

```text
[10:21:20] ✓ plan.step_updated   step=2 param=count 10→5
            file     .trismind/runs/run_001/plan.yaml
```

演示者按 `a` 在 step 2 后插入步骤，选择 `tool`，输入：

```text
tool ▸ url_fetcher
url  ▸ https://cursor.com/pricing
```

期望输出：

```text
[10:21:30] ✓ plan.step_inserted   after=2 new_step=3 tool.url_fetcher
[10:21:30] ✓ plan.validate        ok (12 steps)
```

演示者按 `dd` 删除刚插入的 step 3，再按 `p` 粘贴恢复：

```text
[10:21:40] ✓ plan.step_deleted    step=3 copied_to_clipboard
[10:21:43] ✓ plan.step_pasted     before=4 restored=tool.url_fetcher
```

#### 步骤 3：可编辑计划命令操作

演示者输入：

```text
devkit ▸ /run plan-add 'tdc citation_check min_sources=3'
```

期望输出：

```text
[10:21:50] ✓ plan.step_added
            step     13
            type     tdc
            target   citation_check
```

演示者输入：

```text
devkit ▸ /run plan-move 13 10
devkit ▸ /run plan-del 12
```

期望输出：

```text
[10:21:58] ✓ plan.step_moved     13 → 10
[10:22:02] ✓ plan.step_deleted   step=12
[10:22:02] ✓ plan.validate       ok (12 steps)
```

演示 `$EDITOR` 编辑路径：

```text
devkit ▸ /run plan-edit
```

期望输出：

```text
[10:22:10] ▸ plan.edit_open
            target   .trismind/runs/run_001/plan.yaml
            editor   $EDITOR
            tip      保存后 DevKit 会实时校验并刷新计划块
```

演示者故意删除 step 8 的 `target` 字段并保存，期望输出：

```text
[10:22:20] ▸ plan.file_changed   plan.yaml
[10:22:20] ✗ plan.validate       failed

  ─ Error ─────────────────────────────────────────────
  line 42: step id=8 missing required field "target"
  line 55: step id=10 depends on undefined output step 8
  ─────────────────────────────────────────────────────

  Suggested:
    /run plan-edit        修复 YAML 错误
    /run plan-reset       恢复到上次有效版本
    E                     跳到错误 OP
```

演示者按 `E`，光标跳到 `✗ plan.validate` 并自动展开；按 `T`：

```text
[10:22:25] ▸ trace.open
            target   .trismind/runs/run_001/trace.jsonl#L31-L45
            editor   $EDITOR
```

演示者输入：

```text
devkit ▸ /run plan-reset
```

期望输出：

```text
[10:22:35] ✓ plan.reset
            restored_from   last_valid_plan
            steps           12
```

#### 步骤 4：单步执行与从指定步骤续跑

演示者输入：

```text
devkit ▸ /run step 1
```

期望输出：

```text
[10:23:00] ▸ plan.single_step   step=1 retrieve knowledge:industry-overview
[10:23:00] ✓ knowledge_retrieval top_k=8 hits=6
[10:23:00] ⏸ plan.paused
            completed   step 1
            next        /run step 2 | /run from 2 | /approve | /reject
```

演示者输入：

```text
devkit ▸ /run step 2
```

期望输出：

```text
[10:23:10] ▸ plan.single_step   step=2 tool.web_search
[10:23:11] ✓ tool.web_search    q="Cursor AI editor pricing" hits=10
[10:23:11] ⏸ plan.paused
            completed   step 2
            stored      step_outputs.step_2
```

演示者输入：

```text
devkit ▸ /run from 3
```

#### 步骤 5：完整 Waterfall 演示输出

期望输出必须包含以下顺序：

```text
[10:23:20] ▸ plan.partial_run   from_step=3 to_step=12
[10:23:20] ✓ prompt_rendered    scope=agent layers=7  46ms
[10:23:20] ✓ knowledge_retrieval top_k=8 hits=6      189ms
[10:23:21] ✓ tool.web_search    q="GitHub Copilot pricing"       1.1s
[10:23:22] ✓ tool.web_search    q="Claude Code CLI"              1.4s
[10:23:23] ✓ tool.url_fetcher   cursor.com/pricing                0.8s
[10:23:24] ✓ tool.url_fetcher   github.com/features/copilot       0.9s
[10:23:25] ✓ tool.url_fetcher   anthropic.com/claude-code         1.1s
[10:23:26] ✓ skill.research_planner  items=3 related_ops=tool#2-7 1.8s
[10:23:27] ✓ skill.table_composer    rows=3 cols=6                0.6s
[10:23:27] ✓ tdc_decision       citation_check pass
[10:23:27] ✓ tdc_decision       output_validation pass
[10:23:28] ✓ file_write         ${WORKSPACE_OUTPUT}/comparison-table.md
[10:23:28] ✓ workspace_snapshot ws_001:v3
[10:23:28] ✓ plan_context_compacted  stored=plan_context_summary.md
[10:23:28] ✓ run_end (turn 1)   waiting for next prompt...
```

展开 `prompt_rendered` 时显示：

```text
[10:21:20] ▾ prompt_rendered    scope=agent layers=7  46ms
  ├─ layers
  │  ├─ L1_platform        builtin                         0.6k tokens
  │  ├─ L2_region          US compliance                   0.2k tokens
  │  ├─ L3_enterprise      org_12345                       0.3k tokens
  │  ├─ L4_project         (not configured)
  │  ├─ L5_agent_system    prompts/system.md               1.2k tokens
  │  ├─ L6_skill           injected on skill call          dynamic
  │  └─ L7_tool            not configured                  dynamic
  ├─ variables
  │  ├─ user.input         "行业=AI编程助手 ..."
  │  ├─ workspace.id       ws_001
  │  ├─ plan_control       editable
  │  └─ run.capability     advanced
  ├─ redaction             secrets=1 connection_refs=0
  ├─ total_tokens          5.5k
  └─ trace_ref             .trismind/runs/run_001/trace.jsonl#L12-L31
```

展开 `skill.research_planner` 时显示：

```text
[10:21:25] ▾ skill_call         research_planner      1.8s
  ├─ inputs            industry="AI编程助手" competitors=3
  ├─ prompt_injected   skills/research_planner/research_planner.md (L6)
  ├─ related_ops       tool.web_search#1-3, tool.url_fetcher#4
  ├─ outputs           items_collected=3 dedup_applied=yes
  └─ trace_ref         .trismind/runs/run_001/trace.jsonl#L42-L89
```

展开 `tool.web_search` 时显示：

```text
[10:23:21] ▾ tool.web_search    q="GitHub Copilot pricing" 1.1s
  ├─ request
  │  ├─ endpoint        https://api.bing.microsoft.com/v7.0/search
  │  ├─ method          GET
  │  ├─ params          q="GitHub Copilot pricing" count=10
  │  └─ auth            BING_API_KEY (masked)
  ├─ policy
  │  ├─ capability      web.read
  │  ├─ control         auto_allow
  │  └─ matched_rule    .trismind/policy.yaml#L4-L7
  ├─ response
  │  ├─ status          200 OK
  │  ├─ hits            10
  │  └─ top_result      github.com/features/copilot
  ├─ side_effects       network read only
  └─ trace_ref          .trismind/runs/run_001/trace.jsonl#L72-L91
```

展开 `file_write` 时显示：

```text
[10:23:28] ▾ file_write         comparison-table.md   12ms
  ├─ path               workspace/output/comparison-table.md
  ├─ size               2.8 KB
  ├─ mode               versioned create v3
  ├─ diff_summary       +48 lines
  ├─ preview
  │  │ # 竞品对照表 - AI 编程助手
  │  │ | 产品 | 定位 | 功能 | 定价 | 差异化 | 官网链接 |
  └─ trace_ref          .trismind/runs/run_001/trace.jsonl#L105
```

演示者在 NORMAL 模式依次输入：

```text
Enter
c
/Cursor
n
:w run.md
:diff
?
Esc
```

期望系统分别完成：展开 OP、折叠 OP、搜索 Cursor、跳到下一个匹配、导出当前展开内容、打开 diff、显示键位帮助、回到 INSERT。

#### 步骤 6：多轮追加 prompt 与运行中命令

演示者输入：

```text
devkit ▸ 加一栏官网链接，并把亮点拆成核心功能和差异化
```

期望输出：

```text
[10:22:10] ▸ turn 2   appending prompt to sess_001
[10:22:10] ✓ prompt_rendered    scope=agent layers=7
[10:22:11] ✓ skill.table_composer  rows=3 cols=6
[10:22:11] ✓ file_write  ${WORKSPACE_OUTPUT}/comparison-table.md  mode=versioned new=comparison-table_v2.md
[10:22:11] ✓ run_end (turn 2)   waiting for next prompt...
```

运行中输入命令，必须走命令路由：

```text
devkit ▸ /artifacts
```

期望输出：

```text
Artifacts (ws_001):
  comparison-table.md       2.1 KB   v1
  comparison-table_v2.md    2.8 KB   v2

Suggested:
  /open ws_001/comparison-table_v2.md
  /diff
```

### 23.12 J3：MCP、统一鉴权与 user_confirm 演示

#### 步骤 1：添加 GitHub MCP

演示者输入：

```text
devkit ▸ /tool mcp add
```

选择 `By endpoint URL`，输入：

```text
Endpoint ▸ https://mcp.github.example/sse
```

期望输出：

```text
[10:25:00] ▸ mcp.discover   github
            tools       18 discovered

  选择要 export 的 tool：
  [x] github.create_issue     ticket.create     → user_confirm
  [x] github.get_repo         repo.read         → auto_allow
  [ ] github.delete_repo      repo.delete       → deny

[10:25:08] ✓ mcp.installed   github
            exported    2 tools
            未鉴权。下一步：/tool mcp auth github
```

#### 步骤 2：用 prompt 触发外发确认

演示者输入：

```text
devkit ▸ 需要发布到 GitHub issue
```

期望输出：

```text
[10:26:00] ▸ turn 3   appending prompt to sess_001
[10:26:01] ⏸ approval.required         tool=mcp.github.create_issue

  tool        mcp.github.create_issue
  capability  ticket.create
  control     user_confirm
  effect      network: github.com (write), repo: alice/market-research-agent
  payload     title:  "AI 编程助手竞品对照表"
              body:   (来自 ws_001/comparison-table_v2.md, 3.4 KB)

  [y] Allow once   [a] Allow tool@session   [t] Allow target@session
  [n] Deny         [d] Show full payload    Esc pause run
```

演示者先输入：

```text
devkit ▸ d
```

期望输出：

```text
[10:26:05] ▾ approval.payload
            title   AI 编程助手竞品对照表
            body    (完整 Markdown 预览，token/secret 已 redacted)
```

演示者再输入：

```text
devkit ▸ y
```

如果尚未鉴权，期望输出：

```text
[10:26:08] ✗ auth_event   CONNECTION_REQUIRED
            tool      mcp.github.create_issue
            fix       /tool mcp auth github
```

演示者输入：

```text
devkit ▸ /tool mcp auth github
```

期望输出：

```text
[10:26:30] ▸ auth.start   github
            scopes    issues:read, issues:write
            browser   opened

[10:26:48] ✓ auth.bound
            connection  github.default
            stored      macOS Keychain
```

再次输入触发词：

```text
devkit ▸ 需要发布到 GitHub issue
```

然后输入：

```text
devkit ▸ y
```

期望输出：

```text
[10:27:15] ✓ approval.resolved   choice=allow_once
[10:27:16] ✓ mcp.github.create_issue
            issue   https://github.com/alice/market-research-agent/issues/12
[10:27:16] ✓ run_end (turn 4)   waiting for next prompt...
```

### 23.13 J4：Workspace 云端上传、下载与缺失状态演示

#### 步骤 1：上传当前 Workspace

演示者输入：

```text
devkit ▸ /workspace upload ws_001
```

期望输出：

```text
[10:30:00] ▸ workspace.upload
            id       ws_001
            mode     versioned
            files    14
            size     3.4 MB
            target   cloud://alice/market-research-agent/ws_001

[10:30:08] ✓ workspace.uploaded
            state    local+cloud
            cloud    ☁ ws_001
```

`/workspace list` 期望显示：

```text
Workspaces:
  > ● ws_001   versioned   local+cloud   14 artifacts   3.4 MB   current
    ☁ ws_cloud_017 versioned cloud       9 artifacts    1.6 MB   not downloaded
    ◌ ws_old_manual readonly missing     5 artifacts    0.8 MB   folder removed
```

显示语义：
- `●` 深色：本地存在，可以直接使用。
- `☁` 云端：只在云端，选择后进入下载流程。
- `◌` 浅色：最近记录还在，但本地目录被开发者手动通过文件系统删除。
- 通过 `/workspace delete` 删除的记录不显示。

#### 步骤 2：选择云端 Workspace 并下载

演示者输入：

```text
devkit ▸ /run
```

在 Workspace picker 选择：

```text
> ☁ ws_cloud_017   versioned   cloud   9 artifacts   not downloaded
```

期望系统要求路径：

```text
[10:31:02] ⏸ workspace.download_path
            Workspace ws_cloud_017 is cloud-only.
            Download path ▸ workspace/ws_cloud_017
```

演示者输入：

```text
devkit ▸ workspace/ws_cloud_017
```

期望输出：

```text
[10:31:10] ▸ workspace.download   ws_cloud_017
            target   workspace/ws_cloud_017
            size     1.6 MB

[10:31:16] ✓ workspace.downloaded
            id       ws_cloud_017
            state    local+cloud

[10:31:16] ▸ session.resume   sess_001 + ws_cloud_017 (versioned)
            waiting for prompt...
```

#### 步骤 3：手动删除 vs DevKit 删除

演示前准备：演示者在系统文件管理器里手动删除 `workspace/ws_old_manual/`，然后输入：

```text
devkit ▸ /workspace list
```

期望输出包含浅色行：

```text
◌ ws_old_manual   readonly   missing   5 artifacts   folder removed
```

再演示 DevKit 删除：

```text
devkit ▸ /workspace delete ws_tmp
```

确认后：

```text
[10:32:20] ✓ workspace.deleted   ws_tmp
            visibility removed from picker
```

再次 `/workspace list` 时，`ws_tmp` 不再显示。

### 23.14 J5：审核反馈、测试、Diff 与二次提交

#### 步骤 1：首次提交与审核反馈

```text
devkit ▸ /submit --bump patch
[10:40:00] ✓ submit.uploaded
            review_id   rev_312
            status      pending_review

devkit ▸ /review --watch
[12:32:08] 🔔 review.update    rev_312
            status     CHANGES_REQUESTED
            comments   3
```

#### 步骤 2：按反馈手动修复

```text
devkit ▸ /review
```

期望输出：

```text
[1] blocker  tools/web_search.tool.yaml       missing allowed_hosts
[2] blocker  skills/table_composer.skill.yaml columns order unstable
[3] minor    agent.yaml                       add examples
```

演示者依次输入：

```text
devkit ▸ /edit tools/web_search.tool.yaml
devkit ▸ /edit skills/table_composer/table_composer.skill.yaml
devkit ▸ /edit agent.yaml
devkit ▸ /test --failed
```

期望输出：

```text
[12:45:10] ▸ test.run   scope=last-failed-or-new   cases=1
[12:45:12] ✓ columns-order-stable
            summary 1 passed · 0 failed
```

#### 步骤 3：Diff 展示与二次提交

```text
devkit ▸ /diff --since=submit
```

`/diff` 展示规则：若已连接 VSCode / Cursor 等 IDE，默认在 IDE diff 视图打开；未连接 IDE 时，在终端展示 Claude Code 风格 diff：

```text
[14:34:02] ▸ diff.summary    base=rev_312 (v0.1.0)

  agent.yaml                              +8 / -0   examples
  tools/web_search.tool.yaml              +5 / -0   allowed_hosts
  skills/table_composer.skill.yaml        +6 / -3   stable columns
  test/cases/columns-order-stable.yaml    +7 / -0   new test

  feedback addressed: 3/3
```

```text
devkit ▸ /submit --bump patch
[14:35:24] ✓ submit.done
            project   market-research-agent
            version   0.1.1
            status    pending_review

devkit ▸ /review --watch
[14:42:21] ✓ APPROVED
            published market-research-agent v0.1.1
```

J5 完成后 Topbar：

```text
TrisMind DevKit · market-research-agent · sess_001 · ws_001:v · published v0.1.1
Online · alice@example.com · ctx 56% · $0.21
```

### 23.15 旅程验收标准

- 所有演示输入均来自本节，不依赖临场发挥。
- Run prompt、补充输入、`approval.required` 选择、下载路径输入都可由原型精确匹配。
- Waterfall 至少展示：`prompt_rendered`、`knowledge_retrieval`、`tool_call`、`skill_call`、`approval.required`、`auth_event`、`file_write`、`run_end`。
- Workspace 至少展示四种状态：`local`、`local+cloud`、`cloud`、`missing`。
- MCP 只通过 `/tool mcp ...` 出现。
- 示例项目始终是 `market-research-agent`。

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
/tool mcp
/diff  /submit  /review
/resume  /fork  /rewind  /compact
/context  /artifacts  /export  /delete
/diff  /close              ← /close 退出当前项目，回到全局层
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
**项目层**：`/open <file-path>` → 在 $EDITOR 中预览文件，支持路径补全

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
  ● ws_008        versioned   local        12 artifacts   2h ago  ← 默认选中（上次使用的）
  ☁ ws_cloud_017  versioned   cloud        9 artifacts    not downloaded
  ◌ ws_old_manual readonly    missing      5 artifacts    folder removed
  + New workspace (versioned)
  + New workspace (direct)

  ↑↓/jk 移动   Tab 切换 versioned/direct/readonly 模式   Enter 确认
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
2. 用 `$EDITOR` 打开
3. 无 trace_ref → 显示 `No trace reference for this OP`

---


## 修订记录

- v0.4.1（2026-06-07）：与《devkit 产品设计文档总纲 V2》对齐 —— 版本号澄清（文档 v0.4.1 / 产品 trismind v0.5.1）；头部增加文档分工与 approval↔V2 控制策略术语桥接；**新增 §13.1A 批准操作**（payload 完整展示、once / tool@session / target@session 作用域、R4 不可会话级放行、写入审计与 Trace）；**新增 §13.2A 可编辑 Plan 的 `$EDITOR` 降级路径**（类 Kiro 计划面板 + `$EDITOR` 降级）；**§11 补全 skill 模板 / 工具开发（http+custom、code-as-schema、network 治理）/ 导入操作**；**§17.2 MCP add 补全三来源 + export allowlist + stdio 来源校验**。
- v0.4（2026-05-31）：心智模型重构 —— 页面化 → REPL；二模 → 双模（INSERT/NORMAL，取消 PLAN）；**完全取消 AI 辅助开发能力**，DevKit 退回纯工程化工具链（骨架/运行/测试/提交/trace/MCP）；`/update` 合并入 `/submit`；命令补全 UI 细化；启动方式扩展（cwd 识别 + `--resume`）；中断恢复语义分层；Bell + 通知；`/configure` 删除（拆分为 `/init` `/doctor` `/edit`）；Waterfall 视觉脱离 P05 原型风格；统一错误模板；**新增 §23 典型开发者旅程**（开发者手动编辑流程）。
- v0.3（2026-05-31）：初步交互设计重构版（被本版替换）。
