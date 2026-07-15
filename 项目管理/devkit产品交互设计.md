# DevKit 产品交互设计

文档版本：v0.4.2（交互规范 - 2026-06-10 修订版）
产品版本：trismind v0.5.1（banner / 提示符中显示的发行版本）
日期：2026-06-10
状态：心智模型重构版 · 对齐 Claude Code / Codex / Vim 体验范式 · 与《devkit 产品设计文档总纲 V2》对齐

**v0.4.2 主要修订**（2026-06-10）：
- 权限控制策略统一为 auto_permissions/user_confirm/deny 三级
- 明确 agent.yaml 自动生成与可编辑边界
- Tool/Skill 源码与引用分离，完善项目结构
- Workspace 模式重构为 versioned/direct/readonly
- 项目层 `/run --plan` 仅作为启动前参数；进入 Run 后使用 `/mode` 进入 Run 模式选择面板
- 完善 Prompts 管理命令体系
- 瀑布流设计优化（删除 sub_ops，简化 OPs）
- MCP 命令归入 /tool 子命令体系
- 统一使用 market-research-agent 作为示例项目

> 本文是 DevKit 终端产品的**唯一交互规范**：终端心智、模式系统、命令、补全、Waterfall、批准操作、Plan 审阅、测试/提交/审核交互、键位、端到端旅程均以本文为准。
> **产品心智与能力语义**（产品定义、Agent Package 能力模型、权限/鉴权/TDC 语义、Trace 语义、一期范围）以《devkit 产品设计文档总纲 V2》为上位文档。两者冲突时：交互以本文为准，心智与能力语义以总纲 V2 为准。
> 新增主流程阶段、新页面级模块、新云端协作 / 发布 / 分发 / 存储生命周期 / 身份分层能力，需先单独确认再写入本文。

> **术语对齐**：本文用 `approval` / `approval_required` / `external_write` 等词描述运行期的确认拦截。它们与总纲 V2 的控制策略一一对应：凡命中“需用户确认”的规则即 V2 的 `user_confirm`，自动放行即 `auto_permissions`，拒绝即 `deny`。风险评估可以作为平台内部判断依据，但不作为开发者配置、命令交互或 Waterfall 展示的主轴。详见 §13.1A。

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
| 长任务恢复 | 无 | 由 Run/session setup 承接，项目层不展示 `/resume` 主命令 |
| 命令补全 UI | 仅"高亮 / 不高亮" | **fzf 风内联下拉 + 描述 + 模糊匹配 + 参数提示** |
| Waterfall 键位 | 部分待定 | 全部定死，**避开瀑布流原型的 `:` 命令前缀** |
| `/configure` | 与 `/init` 概念重叠 | 删除，编辑改用 `/edit <file>`，检查归 `/validate` |

---

## 1. 设计哲学

### 1.1 三句话总纲

1. **没有传统页面，只有固定 Topbar + 滚动 Stream + 固定 Inputbar；Run 内才增加 Run Statusbar**。所有"欢迎页 / 项目主页"在 v0.4 里都退化成 Stream 中的一次性 banner。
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
- **不做任何 AI 辅助开发能力**（不做 AI 改文件、不做 AI 提案、不做 AI 修复测试、不做 `/ai` 命令）。DevKit 只提供 Agent 工程骨架、运行、测试、提交、查 trace、改 mcp/auth 等纯工具能力；开发者编辑 `metadata.yaml`、`trismind/config.yaml`、`trismind/policy.yaml`、skill、tool、`tools/mcp/*.yaml` 和 `prompts/system.md`，generated `agent.yaml` 由平台同步生成

---

## 2. 心智模型与界面骨架

### 2.1 三区布局（永久成立）

```text
┌─────────────────────────────────────────────────────────────────────┐
│ TrisMind DevKit · market-research-agent · sess_042 · ws_008:v      │  ← Topbar (固定)
│ Online · dev@example.com · ctx 41% · $0.12 · plan:locked · approval:confirm · capability:auto │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   [09:42:00] ✓ session_start  project=market-research-agent          │
│   [09:42:00] ✓ prompt_rendered  scope=agent layers=7                 │  ← Stream (滚动)
│   [09:42:00] ▸ knowledge_retrieval  top_k=8 hits=6                   │
│   [09:42:01] ✗ mcp.github.create_issue  CONNECTION_REQUIRED          │
│   [09:42:01] ⏸ approval.required  next=Approval ▸                   │
│                                                                      │
├─────────────────────────────────────────────────────────────────────┤
│ devkit ▸                                                       _    │  ← Inputbar
└─────────────────────────────────────────────────────────────────────┘
```

进入 Run 后，底部固定区扩展为 Run Statusbar + Inputbar：

```text
├─────────────────────────────────────────────────────────────────────┤
│ -- INSERT -- · run:sess_042 · ws_008:v · ctx 41% · $0.12           │  ← Run Statusbar（仅 Run）
│ /diff · /artifacts · /mode · /exit · Esc=NORMAL                    │
│ run:sess_042 ▸                                                _     │  ← Inputbar
└─────────────────────────────────────────────────────────────────────┘
```

| 区域 | 永久内容 | 例外 |
|---|---|---|
| **Topbar** | 项目 / session / workspace + 在线状态 / 账号 / context% / cost / plan_control 档位 | 第一次启动且未识别到项目时仅显示账号与版本 |
| **Stream** | 时间戳 + 状态符号 + OP 名 + summary，可展开为 Waterfall 详情 | 启动 banner 一次性显示，滚走不回 |
| **Run Statusbar** | 当前模式、Run/session/workspace 状态和当前可用键位摘要 | 只在 Run scope 出现；项目外、项目层和各对象页面不得显示 |
| **Inputbar** | 全局层使用 `devkit ▸`；进入项目后使用 `<project_name> ▸`；进入 run 后使用 `run:<session_id> ▸` + 实时高亮 + 内联补全下拉 | 命令运行中变 `run:<session_id> ⏳`，可 `Ctrl+C` 中断；Run 进行中可继续输入追加 prompt（多轮对话） |

输入角标不能跨层级残留：首次打开 DevKit 或关闭项目后必须是 `devkit ▸`；打开 `market-research-agent` 后必须是 `market-research-agent ▸`；只有 `/run` 进入 session 后才显示 `run:sess_001 ▸`。

**全屏与滚动规则**：

- DevKit 使用终端 alternate screen 运行，任何命令或按键只重绘当前帧，不把 Topbar / Inputbar 追加到 shell 历史。
- Topbar 永远占据顶部固定行；Inputbar 永远占据最后一行；Run Statusbar 仅在 Run 中固定于 Inputbar 上方。
- Stream 使用上下固定区之外的全部可用高度，并按真实渲染行数计算窗口；展开 OP、Plan 和多行错误必须占用真实行数，不能按消息条数粗略截断。
- 新输出默认跟随 Stream 尾部；鼠标滚轮/触控板按行滚动，`PageUp` / `PageDown` 按视口翻页，NORMAL 模式 `j/k` 移动到屏幕外项目时自动滚动使选中项可见。
- 补全、Picker 和临时选择列表显示在 Inputbar 上方的底部保留区，只压缩 Stream 高度，不移动 Topbar 或 Inputbar。
- 每次重绘都读取当前终端宽高。终端 resize 后立即重新分配三区高度并裁切超宽行，不能出现重叠、额外换行或越过最后一行。
- 极短终端优先保留 Inputbar，其次保留 Topbar；极窄终端按字段优先级裁切，但不得抛异常。

**Topbar 字段动态更新规则**：

| 字段 | 更新频率 | 触发条件 | 色彩规则 |
|---|---|---|---|
| 项目名 | 静态 | 仅在 `/new` `/open` 时变化 | 白色 |
| session | 静态 | 仅在 `/run` 新建或 setup picker 选择已有 session 时变化 | 白色 |
| workspace | 静态 | 仅在 `/run --workspace` 时变化 | 白色，mode 用单字母标注 `ws_008:v`（versioned）/ `ws_003:d`（direct）/ `ws_001:r`（readonly） |
| 在线状态 | 实时 | 网络状态变化时立即更新 | `Online` 绿 / `Offline` 红 |
| 账号 | 静态 | 仅在 `/login` `/logout` 时变化 | 白色 |
| ctx% | 延迟 | 每次 OP 结束后更新（不实时） | <50% 绿 / 50-75% 黄 / >75% 红 |
| cost | 延迟 | 每次 OP 结束后累加（不实时） | 白色，session 级累计 |
| plan_control | 静态 | 在项目层 `/run --plan`、项目层 `/config set run.default_plan_control` 或 Run 层 `/mode` 选择后变化 | `none` 灰 / `locked` 蓝 / `editable` 黄 |

**ctx% 色彩阈值**（精确定义）：

```text
ctx ≤ 50%    →  绿 (#34d399)   正常
50% < ctx ≤ 75%  →  黄 (#fbbf24)   接近上限，建议 /compact
75% < ctx ≤ 90%  →  橙 (#fb923c)   即将触发自动压缩
ctx > 90%    →  红 (#f87171)   自动压缩已触发或即将 OOM
```

**模式切换反馈**：

```text
项目外、项目层和对象页面直接更新固定 Inputbar 的模式提示，不额外插入 Statusbar，也不播放会造成布局抖动的三帧动画。

Run 内切换 INSERT / NORMAL 时，Run Statusbar 在原位置直接更新模式色彩：INSERT 为绿，NORMAL 为蓝；Topbar、Stream 视口和 Inputbar 行位不变。
```

**Run Statusbar 闪烁提示**（临时状态，仅 Run）：

```text
Run 完成（成功）：
  [0-1000ms]   RUN OK · 18s · 3 artifacts    (绿底白字，覆盖整个 Statusbar)
  [1000ms]     恢复到 -- INSERT --

Run 完成（失败）：
  [0-2000ms]   RUN FAILED · 12s · 2 errors   (红底白字)
  [2000ms]     恢复到 -- INSERT --

项目层 Test / Submit 完成状态写入 Stream，不临时创建第二状态栏。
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
| **`locked`** | 确认式计划。Agent 先产出 plan 摘要 → 暂停显示 `Accept and execute / Other information`；开发者可用对话补充信息，但不能手动编辑步骤或单步调试。接受后执行；本档不触发模型追问 | 复杂任务的可观测性、demo、审计场景 | `plan:locked`（蓝） |
| **`editable`** | 可编辑计划。Agent 可先追问缺失变量 → 进入 `Requirement ▸` 收集/确认用户需求 → 产出 plan → 暂停进入计划审阅块；开发者可确认、手动改、对话补充、单步或从当前步骤继续 | 复杂任务的严格可控、首次跑陌生 Agent、生产前验证 | `plan:editable`（黄） |

#### 3.2.1 切换方式

**Run 层切换**：

```text
run:sess_001 ▸ /mode

Mode ▸
  Plan control
    ○ none       No plan, stream Waterfall directly
    ● locked     Show plan, accept or add other information, then execute
    ○ editable   Open editable plan block before execution

  Approval behavior
    ○ auto       Auto-allow low-risk actions
    ● confirm    Ask on user_confirm actions
    ○ all        Ask before every tool/MCP/network action

  Model capability
    ○ basic      普通  Use the normal model capability tier
    ○ advanced   高级  Use the advanced model capability tier
    ● auto       自动  Let DevKit choose per task and plan mode

  ↑↓/jk move   Space toggle   Enter apply   Esc cancel
```

选择完成后，Topbar 的固定区域立即更新：

```text
[14:32:15] ✓ run.mode.updated
            session        sess_001
            plan_control   locked -> editable
            approval_mode  confirm -> all
            capability     auto -> advanced
            applies_to     next turn and next tool decision

Topbar: market-research-agent · sess_001 · ws_008:v · plan:editable · approval:all · capability:advanced
```

`/mode` 必须进入 `Mode ▸` 选择面板；即使后续实现支持快捷路径，也要输出同样的 picker/resolved 结果，不能静默改状态。

**项目层启动前切换**：

```text
/run --plan editable           本次 run 临时用 editable
/run --plan none               本次 run 临时关闭 plan
/run --plan locked             本次 run 临时用确认式 plan
/config set run.default_plan_control editable   设置项目默认档位
/config show run.default_plan_control           查看当前默认档位
```

**启动前 Mode 面板**（`/run` setup 中统一选择）：

```text
market-research-agent ▸ /run

[14:33:02] ▸ Mode picker

  当前默认：plan=none approval=confirm

  Plan control:

  > ● none       直接执行，不产出 plan             当前默认，适合快速试跑
    ○ locked     产出 plan，等待接受或补充信息       需显式选择
    ○ editable   产出可编辑 plan，需手动批准        严格可控

  Approval behavior:

    ○ auto       自动放行低风险动作
    ● confirm    命中 user_confirm 时询问
    ○ all        每个 tool/MCP/network 动作都询问

    ↑↓/jk 移动   Space 切换   Enter 确认   Esc 取消

  档位说明：
    - none：Agent 收到 prompt 后直接执行，Waterfall 即时出 OP
    - locked：先产出 plan 摘要，等待 Accept and execute 或 Other information；不触发模型追问
    - editable：先产出 plan，暂停进入计划审阅块，由面板确认后执行

  作用范围：
    本次 /run。若要修改项目默认，请使用 /config set run.default_plan_control <档位>
```

选中后：

```text
[14:33:08] ✓ run.mode.selected
            plan_control   none -> editable
            approval_mode  confirm -> all
            本次 /run 将使用 plan:editable · approval:all · capability:advanced
```

#### 3.2.2 /run 不带 prompt 时的行为

**重要规则**：`/run` 不加 prompt 时进入 run setup；先选择新 session 或已有 session，再选择 workspace、plan control、approval mode 和 capability。选择完成前不触发瀑布流执行；项目层不再提供独立 `/resume` 主命令：

```text
market-research-agent ▸ /run

[14:35:10] ▸ Session picker
            options     New session / sess_042 / sess_041
            workspace   ws_008 (versioned, mounted)

            等待输入 prompt 启动瀑布流...

run:sess_001 ▸ 输入行业=AI编程助手 关键词=Cursor,Copilot,Claude Code

[14:35:20] ▸ run.start   ...（开始执行）
```

这避免了无意触发执行，也让 `/run` 成为新 run 与继续已有 session 的统一入口。完整 `/run` setup 设计见 §23.13 / §24.4。

#### 3.2.3 档位优先级与持久化

档位优先级（从高到低）：

1. `/run --plan <档位>`（本次 run 临时覆盖）
2. `/config set run.default_plan_control <档位>`（项目默认，写入 `trismind/config.yaml`）
3. `trismind/config.yaml` 的 `run.default_plan_control = "none"`（项目默认）
4. 内置默认（`none`）

持久化规则：

- `/run --plan <档位>` 仅影响本次 run，不写盘
- 项目级默认在 `trismind/config.yaml` 中配置，可通过 `/config set run.default_plan_control <档位>` 或 `/edit config` 修改

默认档位：项目首次创建为 `none`。开发者必须通过 `/run --plan locked|editable`、`/config set run.default_plan_control <档位>` 或 Run 内 `/mode` picker 显式进入计划流；这避免 `/run` 默认误入 editable 或确认式计划。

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
│    选择 Continue to Design 进入下一阶段                    │
│    选择 Other information 补充澄清信息                     │
│    选择 Exit run 结束当前 run                              │
└────────────────────────────────────────────────────────────┘

run:sess_001 ▸ 行业=AI编程助手 对比=功能+定价+亮点 格式=Markdown表格 竞品=Cursor,Copilot,Claude Code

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
│    j/k 查看设计项                                          │
│    Other information 补充约束                              │
│    e Editor 打开内置编辑器修改设计草案                     │
│    选择 Generate Task Plan 生成可执行 Task plan            │
│    选择 Exit run 结束当前 run                              │
└────────────────────────────────────────────────────────────┘

Plan ▸ Generate Task Plan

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
│  j/k 选择步骤                                             │
│  e 打开 Editor 修改 plan.yaml                             │
│  Other information 用对话补充计划约束                     │
│  Start execution 确认计划后显示 s/c 执行控制              │
└────────────────────────────────────────────────────────────┘

Plan ▸ Start execution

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

Run INSERT 模式命令：
  /mode       进入 Mode ▸ 选择面板，切换 plan_control 与 approval behavior
  /exit       结束当前 run，回到项目层
```

**向下兼容**：

- `plan_control = none / locked` 时，**不启用三阶段机制**，Agent 行为与旧版一致
- `plan_control = editable` 时，Agent 使用三阶段，默认 `capability_tier=advanced`
- 三阶段产物（requirement.yaml / design.yaml / plan.yaml）写入 `.trismind/runs/<run_id>/` 供审计

**退出 editable 的上下文压缩**：

当开发者在计划审阅块中选择 `Start execution`、`Exit run`，或用 `Ctrl+C` 中断 editable plan 时，DevKit 将三阶段内容压缩成一条 `plan_context_summary` 写入当前 session：

```text
[14:43:02] ✓ plan_context_compacted
            requirement  4 fields captured
            design       6 decisions captured
            task_plan    9 steps captured
            stored       .trismind/runs/run_20260610_001/plan_context_summary.md
```

压缩内容包含：用户补充输入、关键设计决策、Editor 修改摘要、最终 plan、未执行原因（如 exit / interrupt）。后续多轮 prompt 和 `/run` setup 选择已有 session 时只注入摘要，不把完整 `requirement.yaml` / `design.yaml` / `plan.yaml` 全量塞入上下文；完整文件仍可通过 Trace 打开。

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

> NORMAL 模式 `:` 进入 ex 命令，与 INSERT 的 `/` slash 不冲突。瀑布流原型 P05 的 `:open-trace` `:next-error` `:answer` 在 v0.4 里被吸收为 `T` / `E` / `Approval ▸`、`Choice ▸` 等专用等待页面。

---

## 4. 启动方式

### 4.1 入口命令矩阵

| 命令 | 行为 |
|---|---|
| `trismind` | 当前目录有 `metadata.yaml` 或 `trismind/generated/agent.yaml` → 直接进入项目；否则显示 banner + 命令提示 |
| `trismind <name>` | 直接打开命名项目（最近本地项目或本地路径） |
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

  Agent     一个可被调用的智能体，装配由 trismind/generated/agent.yaml 生成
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

✓ Detected project: market-research-agent (./metadata.yaml)
  Session: sess_042 (last active 2h ago, ctx 41%)
  Workspace: ws_008 (12 artifacts)

  /run           Continue or start a session
  /validate      Show project state
  ?              Show all commands
```

未在项目目录：

```text
TrisMind DevKit v0.5.1   dev@example.com · Online

  /new           Create a new Agent project
  /open          Pick from recent local projects
  /status        Show DevKit state
  ?              Show all commands
```

> Banner 被首次输入回车后即滚走，永不再返回。

---

## 5. 命令补全 UI

### 5.1 触发与下拉

输入 `/` 立即弹出下拉，根据当前上下文过滤。

**基本布局**：

```text
market-research-agent ▸ /su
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
market-research-agent ▸ /sb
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
market-research-agent ▸ /su
        ┌────────────────────────────────────────────────────┐
        │ /submit         Submit current project             │ ◀ 可用（绿）
        │ /submit --bump  Submit with version bump (patch...)│
        │ /submit --ai    Submit with AI review   (offline)  │ ◀ 不可用（灰 + 删除线）
        │ /usage          Show quota and usage     (offline) │
        └────────────────────────────────────────────────────┘
```

**参数提示**（空格触发）：

```text
market-research-agent ▸ /submit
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
  market-research-agent ▸ /submit --b
          ┌──────────────────────────────────────────┐
          │ --bump <level>   patch | minor | major   │ ◀ 高亮
          └──────────────────────────────────────────┘
```

**`@` 文件补全**（路径解析）：

```text
market-research-agent ▸ /run @work
        ┌────────────────────────────────────────────────────┐
        │ @workspace/input/brief.pdf          2.1 MB  (cwd)  │ ◀ 高亮
        │ @workspace/output/report.md         8.4 KB  (cwd)  │
        │ @metadata.yaml                      1.2 KB  (cwd)  │
        │ ──────────────────────────────────────────────────│
        │ Recently edited:                                   │
        │ @skills/SKILL.md  (2h ago)      │
        │ @tools/web_search/tool.yaml          (5h ago)      │
        └────────────────────────────────────────────────────┘
        
  路径解析规则：
  - 相对路径：从 cwd 开始
  - 绝对路径：从项目根开始
  - ~ 开头：从用户 home 开始
  - 最近编辑：按时间倒序，最多显示 5 个
```

**`!` bash 历史补全**：

```text
market-research-agent ▸ ! git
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
market-research-agent ▸ /sumbit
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
| `/login` `/logout` | ✓ | ✗（提示需网络） |
| `/new` `/open` 本地项目 | ✓ | ✓ |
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

## 7. 登录

### 7.1 触发

- 启动时 banner 出现 `/login` 提示
- 任何上下文输入 `/login` / `/logout`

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

DevKit 不提供 `/register`。账号注册、组织邀请和开发者身份开通在 SaaS/开发者中心完成；CLI 只负责 `/login` 绑定已有账号。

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
  + metadata.yaml
  + trismind/config.yaml
  + trismind/policy.yaml
  + trismind/generated/
  + test/
  + workspace/

Continue? [Y/n]
```

### 8.2 `/open`

```text
devkit ▸ /open

Recent projects (8)
> ● market-research-agent       local      /Users/dev/projects/market-research-agent
  ○ old-demo-agent              unavailable /Users/dev/old-demo-agent (弱化)
  ──
  ▸ Type to filter or paste path

  Enter open    /  search    Esc cancel
```

| 状态 | 行为 |
|---|---|
| `local` | Enter 直接进入 |
| `unavailable` | Enter 提示路径不存在，询问是否从最近列表移除或重新选择本地路径 |

### 8.3 `/delete`

```text
devkit ▸ /delete market-research-agent

⚠ Delete: market-research-agent

> ● Remove from recent list only      (safe)
  ○ Delete local files                 (irreversible)
  ○ Cancel
```

- 本地文件：二次输入完整路径才执行
- 移除最近：单击 Enter 即可

---

## 9. 项目上下文与 init / doctor / edit

### 9.1 三个命令各司其职

| 命令 | 作用 | 写盘 |
|---|---|---|
| `/init` | 创建或补齐 DevKit 必需文件（`metadata.yaml`、`trismind/config.yaml`、`trismind/policy.yaml`、`trismind/generated/`、`test/`、`workspace/`） | ✓ |
| `/validate` | 仅检查并报告问题，**不修改** | ✗ |
| `/edit <file>` | 在 DevKit 内置 `Editor ▸` 中打开文件 | 由编辑器命令决定 |

> v0.3 的 `/configure` 删除：它的检查归 `/validate`，编辑归 `/edit`。

### 9.2 `/validate` 输出示例

```text
market-research-agent ▸ /validate

Project: market-research-agent
Path: /Users/dev/projects/market-research-agent

✓ metadata.yaml exists
✓ trismind/config.yaml exists
⚠ generated_config missing agent.yaml, mcp/, effective_policy.yaml — run /sync
⚠ test/ is empty
✗ workspace/ is missing
✗ MCP github: auth not bound

Suggested:
  /init                         create missing dirs
  /tool mcp auth github              bind GitHub auth
  /edit test/             添加 test case
```

---

## 10. 开发：手动编辑（DevKit 不提供 AI 辅助）

> **v0.4 完全取消 AI 辅助开发能力**。DevKit 只提供工程脚手架、运行、测试、提交等工具能力。agent.yaml、skill、tool、prompt、knowledge、test case 等所有内容由开发者直接编辑或借助 DevKit 内置 `Editor ▸` 完成。

### 10.1 编辑入口

```text
/edit                      # 打开 DevKit 内置 Editor
/edit metadata             # metadata.yaml
/edit config               # trismind/config.yaml
/edit policy               # trismind/policy.yaml
/prompt                    # 进入 Prompt 页面，再用 Prompt ▸ edit system
/knowledge                 # 进入 Knowledge 页面，再用 Knowledge ▸ edit <name>
/skill                     # 进入 Skill 页面，再用 Skill ▸ edit <name>
/tool                      # 进入 Tool 页面，再编辑 tools/<name>/tool.py 或 tool.yaml
```

所有编辑通过 `$EDITOR`（默认 vim，可通过环境变量 `EDITOR=` 覆盖）在终端内完成。

### 10.2 资源骨架生成（仅模板，不含 AI）

`/skill new <name>` / `/tool new <name>` 用**内置模板**生成骨架文件（YAML schema 占位 + 文档片段），不调用任何模型。生成后开发者在对应页面用 `edit` 完成具体逻辑。

Prompt 不提供通用 `/prompt new <name>`。开发者只能通过 `Prompt ▸ init system` 创建或补齐 L5 Agent system 文件 `prompts/system.md`，再用 `Prompt ▸ edit system` 编辑。

### 10.3 关于"AI"的话术

DevKit 不再回应任何自然语言 prompt。INSERT 模式下：

- **Run 进行中**：纯文本被解释为"追加给当前 session 的下一轮 prompt"（多轮对话，详见 §13.3）
- **Run 未进行**：DevKit 报错并给出 Suggested（提示用 `/run` 启动、`/edit` 编辑或 `/help` 查看命令）

---

## 11. Skill / Tool / Prompt 本地管理

```text
/skill                       打开 Skill Control Page
  new <name>
  import <project.skill>
  list
  edit <name>
  validate <name>
  remove <name>

/tool                        打开 Tool Control Page
  new <name>
  import <path|registry-coordinate>
  list
  edit <name>
  validate <name>
  test <name>
  remove <name>
  mcp                       进入 MCP Control Page

/tool mcp                    打开 MCP Control Page
  add
  list
  status <name>
  show <name>
  edit <name>
  auth <name>
  schema <name> <tool>
  logs <name>
  reload <name>
  remove <name>

/prompt                      打开 Prompt Control Page
  init system
  edit system
  validate system
  render-preview system      只预览 L5 Agent system：prompts/system.md

/knowledge                   打开 Knowledge Control Page
  list
  add <path>
  edit <name>
  validate <name>
  preview <name>
  reindex
  remove <name>

/sync
/sync agent
/sync tool <name>
/sync mcp <name>
```

> 所有 `new` 命令只生成**静态骨架模板**（不调用任何模型）。骨架是占位 + 注释，业务逻辑由开发者 `/edit` 填写。
> 文档主流程采用页面式入口：先输入 `/tool`、`/skill`、`/prompt`、`/knowledge` 或 `/tool mcp` 进入控制页，再选择 action；`/tool new ...`、`/skill new ...` 等直达命令仍作为快捷路径保留。
> `/prompt` 只允许开发者维护 L5 Agent system（`prompts/system.md`）。Skill/Tool 局部提示来自 `SKILL.md`、源码注释和 generated contract，不通过 `/prompt new` 创建。
> 本节只作为索引；字段、失败态、资产写入和完整例程以 §23 为准。

### 11.0 项目结构：源码与引用分离

DevKit 采用**开发者源文件 + 平台生成配置**的结构。开发者编辑 `skills/`、`tools/`、`prompts/system.md`、`trismind/config.yaml`、`trismind/policy.yaml`、`tools/mcp/*.yaml`；`agent.yaml`、generated MCP config、tool contract、`effective_policy.yaml` 由 `/sync` 或 `/build` 写入 `trismind/generated/`，开发者不可手改。

#### 11.0.1 完整项目结构

```text
market-research-agent/               # Agent Package 根目录
├── trismind/
│   ├── config.yaml                  # 开发者可编辑：变量、模型、run 默认值、env 引用
│   ├── policy.yaml                  # 开发者可编辑：权限策略
│   └── generated/                   # DevKit 生成，只读
│       ├── agent.yaml               # Agent 装配
│       ├── mcp/<server>.yaml        # 每个 MCP server 一个 generated 配置
│       ├── effective_policy.yaml    # policy + 平台默认合成结果
│       └── tools/<name>/tool.yaml   # generated tool contract
│
├── prompts/                         # Prompt 源码目录
│   └── system.md                    # L5 Agent system，唯一开发者可编辑 Prompt
│
├── skills/                          # Skill 源码目录
│   ├── research_planner/
│   │   ├── SKILL.md    # Skill 定义文件
│   │   └── research_planner.md            # Skill 局部提示词
│   └── table_composer/
│       ├── SKILL.md
│       └── table_composer.md
│
├── tools/                           # Tool 源码目录
│   ├── web_search/
│   │   ├── tool.yaml                # Tool 定义文件（http 工具）
│   │   └── README.md                # 工具说明文档（可选）
│   └── url_fetcher/
│       ├── tool.yaml                # Tool 定义文件（custom 工具）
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
    ├── basic-ai-coding-assistants.test.yaml
    ├── empty-keywords-should-error.test.yaml
    └── columns-order-stable.test.yaml
```

#### 11.0.2 源码与引用的关系

| 组件类型 | 源码位置 | 引用位置 | 说明 |
|---------|---------|---------|------|
| **Skill** | `skills/<name>/SKILL.md` | `trismind/generated/agent.yaml` | Agent 通过 generated assembly 引用 Skill |
| **Tool (Custom)** | `tools/<name>/` 源码 | `trismind/generated/tools/<name>/tool.yaml` 与 `trismind/generated/agent.yaml` | Contract 由源码/注释/CLI 元数据生成 |
| **Tool (Builtin)** | 平台内置（不在项目中） | `trismind/generated/agent.yaml` | 只能通过 DevKit 页面启用/禁用 |
| **Tool (MCP)** | `/tool mcp` 页面选择 | `trismind/generated/mcp/<server>.yaml` 与 `trismind/generated/agent.yaml` | MCP 配置由 `/sync mcp <name>` 生成；每个 server 一个文件 |
| **Prompt** | `prompts/system.md` | `trismind/generated/agent.yaml` | 仅 L5 Agent system 可由开发者编辑 |

**核心原则**：
- **源码完整性**：每个 Skill/Tool 的源码目录包含完整的定义文件、代码实现、文档。
- **引用简洁性**：generated `agent.yaml` 只引用 id 或路径，不重复定义。
- **独立可移植**：`skills/<name>/` 和 `tools/<name>/` 可独立导出/导入/分享。
- **权限分离**：工具权限策略在 `trismind/policy.yaml` 中统一配置，不在 generated tool contract 中硬编码。

#### 11.0.3 工具分类说明

DevKit 将工具统一分为三类（不再细分"网络相关工具"等子类）：

| 分类 | 说明 | 定义位置 | 权限可修改 |
|-----|------|---------|-----------|
| **Builtin** | 平台内置工具（如 `text_analyzer`、`markdown_renderer`） | 平台代码 | ❌ 不可修改 |
| **Custom** | 开发者自定义工具（HTTP API 或 Python 代码工具） | `tools/` 目录 | ✓ 可在 policy.yaml 配置 |
| **MCP** | 通过 MCP 协议接入的外部工具（如 GitHub MCP） | `trismind/generated/mcp/<server>.yaml` | ✓ 可在 policy.yaml 配置 |

**工具权限控制边界**：
- `trismind/generated/agent.yaml` 中的 `tools.*` 字段**仅控制启用/禁用**，不控制权限。
- `trismind/generated/agent.yaml` 不能限制工具的具体调用参数；参数边界由 Tool 源码 / generated tool contract / 开发者代码写死，运行期再由 `effective_policy` 校验路径、网络、鉴权与控制策略。
- **Builtin 工具权限由平台定义**，开发者无法覆盖（保障安全基线）。
- **Custom 和 MCP 工具权限可配置**，通过 `trismind/policy.yaml` 设置网络和控制策略；workspace 读写边界由运行时 workspace 挂载属性控制。

---

### 11.1 Skill 模板（`/skill new <name>`）

`/skill new research_planner` 生成：

```text
[10:05:12] ✓ skill.scaffold   skills/research_planner/
                              ├ SKILL.md
                              ├ references/
                              ├ scripts/
                              └ templates/
```

`SKILL.md` 骨架遵循 Agent Skills specification（https://agentskills.io/specification）。
它是 Markdown 文件，不是 legacy `*.skill.yaml`。结构化必填信息只放在 YAML frontmatter 中：
`name` 和 `description`。详细的 schema、示例、模板、脚本、参考资料应放在同级目录
`references/`、`scripts/`、`templates/`、`assets/` 或 `agents/` 中。

```markdown
# skills/research_planner/SKILL.md
---
name: research-planner
description: Use this skill when the agent needs to plan source-backed market research, identify competitors, define evidence requirements, and prepare a stable comparison-table workflow.
---

# research-planner

Skill specification: https://agentskills.io/specification

## When To Use

Use this skill for market research planning tasks where the output must be comparable, source-backed, and reviewable.

Do not use this skill for investment advice, legal conclusions, procurement recommendations, or unsupported claims.

## Workflow

1. Clarify the research goal, target industry, competitors, expected output format, and required dimensions.
2. Create an evidence plan before calling search or fetch tools.
3. Prefer official sources: pricing pages, product pages, docs, release notes, and public repositories.
4. Normalize each competitor into comparable fields before composing prose.
5. Record source URL, access date, fact category, and confidence for every material claim.

## Required Outputs

- `comparison-table.md`: stable Markdown table with one row per competitor.
- `evidence-log.md`: source list with access dates and fact categories.
- `metadata.json`: input summary, source summary, tool summary, and generation timestamp.

## Quality Rules

- Keep competitor order aligned with user input when known.
- Keep table columns stable unless the user explicitly requests different columns.
- Mark stale, missing, or uncertain facts instead of inventing them.
```

Skill 的可调用工具、权限控制和启用关系不写在 `SKILL.md` 中：

- 工具启用：由 DevKit 同步到 `trismind/generated/agent.yaml` 后引用。
- 能力/权限控制：由 `policy.yaml` 与运行时 `effective_policy` 处理。
- 详细 schema / 示例：放入 `references/`，需要时由 Skill 文本显式指向。
- 可执行脚本：放入 `scripts/`，模板放入 `templates/`。

### 11.2 工具开发（`/tool new <name>`）

`/tool new <name>` 只创建代码工具模板。HTTP 访问不是独立 tool kind；如工具需要访问外部 API，由 Python 实现或 `@tool(network=...)` 声明，再由 `trismind/policy.yaml` 控制 host/method。

`/tool new url_fetcher` 生成 `tools/url_fetcher/tool.yaml` 和 `tools/url_fetcher/tool.py`。开发者只维护最小元信息与源码；schema/contract 由 `@tool` 和源码解析后在 `/sync tool` 中生成到 `trismind/generated/tools/<name>/tool.yaml`。

```yaml
# tools/url_fetcher/tool.yaml
name: url_fetcher
entry: tool.py:fetch
description: Fetch a URL and return normalized text.
```

```python
from devkit.decorators import tool

@tool(
    capabilities=["web.read"],
    audit_level="standard",
)
def fetch(url: str, limit: int = 10) -> dict:
    ...
```

旧的 `--kind http|custom` 与 `schema <name>` 不再是主流程命令。开发者通过 `edit <name>` 修改源码和 `@tool` 元数据，通过 `test <name>` 输入示例参数验证工具。

历史 code-as-schema YAML 形态如下，仅作为迁移参考：

```yaml
# tools/url_fetcher/tool.yaml
# ==================== Developer / CLI editable section ====================
id: url_fetcher
kind: custom
interpreter:
  language: python
  version: ">=3.11"
  package_manager: pip
entry: tools/url_fetcher/src/main.py
export:
  - url_fetcher.fetch

# ==================== Source parsed / CLI generated section ====================
description: TODO
capabilities:
  - web.read
schema:
  input: {}                          # 由类型注解 + docstring 生成
  output: {}
timeout: 15s
audit_level: standard
```

- `kind=custom` 推荐**代码即 schema**：从函数类型注解与 docstring 生成 input/output schema，`/tool validate` 校验代码签名与声明一致。
- `auth` 一律用引用式凭据（`env:` / `connection_ref`），明文 token 会被 `/submit` 预检的 secret 扫描拦下。
- `network.allowed_hosts` 为空且代码会联网时，`/validate`、`/tool validate` 与审核都会告警（PRD2 网络治理）。
- workspace 挂载和 `auto_permissions/user_confirm/deny` 不写进 tool.yaml；运行时 workspace 属性和 `policy.yaml` 合成 `effective_policy`。

### 11.3 导入操作

#### `/skill import <path>` — 导入外部 Skill

```text
market-research-agent ▸ /skill import ./external/source_cleaner

[10:20:01] ▸ skill.import.inspect
            source     ./external/source_cleaner
            detected   SKILL.md + references/scripts/templates
            license    Apache-2.0
            hash       sha256:1a2b...
```

命名冲突时：

```text
⚠ Skill "source_cleaner" already exists.

> ● Rename imported as source_cleaner_v2     (safe，推荐)
  ○ Replace local skill                       (irreversible, recover from run snapshot when applicable)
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
            next     /edit skills/source_cleaner_v2/SKILL.md
```

- `Replace` 不可逆；如果该操作发生在 run 内并产生了 workspace snapshot，可在 run 层用 `/rewind` 回到对应 snapshot。项目层不展示 `/rewind`。
- license 缺失或不可识别时给 `⚠`，提交审核会被标记。
- 导入只落地文件，**不自动启用**；需通过 `/skill` 页面启用后由 `/sync agent` 写入 `trismind/generated/agent.yaml`。

#### `/tool import <project.tool>` 与 MCP 导入

工具的外部导入只接受 registry 坐标 `项目名.tool名`，例如：

```text
market-research-agent ▸ /tool import shared_tools.csv_writer
```

不接受相对路径或绝对路径：

```text
market-research-agent ▸ /tool import ./tools/csv_writer
✗ tool.import rejected
  reason    use registry coordinate: <project>.<tool>

market-research-agent ▸ /tool import /Users/alice/tools/csv_writer
✗ tool.import rejected
  reason    use registry coordinate: <project>.<tool>
```

导入后的冲突 / license / hash / 不自动启用规则同 `/skill import`。MCP server 的导入（`/tool mcp add` 的 remote HTTP / local stdio / legacy SSE 兼容来源、export allowlist、鉴权绑定）见 §17.2。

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
schema:
  input:
    input_pattern: { type: string, required: true }
    output_format: { type: string, enum: [json, yaml, csv], required: true }
    filter_empty: { type: boolean, required: false, default: true }
    max_files: { type: integer, required: false }
  output:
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
market-research-agent ▸ /tool validate file_processor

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
- `allowed_hosts` 为空但代码中有网络调用 → `/validate` 告警
- `workspace` 路径与实际读写不一致 → 运行时权限拒绝

**调试技巧**：
- 使用 `/tool test <name> --dry-run` 查看生成的 schema
- 使用 `/run --trace detailed` 查看工具调用的完整参数与响应
- 使用 `/validate` 检查权限配置完整性

---
### 11.5 tool.yaml / SKILL.md / agent.yaml 完整字段说明

本节提供三种配置文件的**完整字段清单**，包括必填/可选、类型、默认值、枚举范围和与总纲 V2 的对应关系。

---

#### 11.5.1 tool.yaml 完整字段

**适用范围**：Custom Tool（`kind: custom`）和 HTTP Tool（`kind: http`）

`tool.yaml` 不最小化，它是开发者查看工具契约的总览。字段分为两块：

- **开发者 / CLI 编辑区**：定位工具类型、解释器、入口与导出函数。
- **源码解析 / CLI 生成区**：从源码、`@tool(...)`、函数签名、类型注解、docstring 或 CLI 初始化信息生成，方便审阅但不建议手改。

##### 开发者 / CLI 编辑区

| 字段 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `id` | string | ✓ | - | 工具唯一标识符（snake_case） |
| `kind` | enum | ✓ | - | 工具类型：`custom` / `http` |
| `interpreter.language` | string | custom 必填 | - | 运行语言，例如 `python` |
| `interpreter.version` | string | custom 必填 | - | 解释器版本约束，例如 `">=3.11"` |
| `interpreter.package_manager` | string | - | - | 依赖管理器，例如 `pip` |
| `entry` | string | custom 必填 | - | 源码入口，相对项目根，例如 `tools/market_research_exporter/tool.py` |
| `export` | List[string] | custom 必填 | - | 暴露的 callable，例如 `market_research_exporter.export_report` |
| `http.endpoint` | string | http 必填 | - | HTTP API 端点 |
| `http.method` | enum | http 必填 | `GET` | HTTP 方法 |
| `http.auth.env` | string | - | - | 从环境变量读取凭据，不写明文 |

##### 源码解析 / CLI 生成区

| 字段 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `name` | string | - | `id` | 工具显示名称；Custom Tool 可从 `@tool(...)` 解析 |
| `description` | string | ✓ | - | 工具用途；Custom Tool 可从 `@tool(...)` 解析 |
| `version` | string | - | `"0.1.0"` | 由 CLI 初始化或发布流程维护 |
| `author` | string | - | `"internal"` | 由 CLI 初始化或发布流程维护 |
| `license` | string | - | - | 许可证 |
| `capabilities` | List[string] | ✓ | - | 纯能力声明，例如 `workspace.write`、`data.export`、`web.read`；不得写 `allow/user_confirm/deny/auto_permissions` |
| `schema.input` | object | ✓ | - | 输入契约；Custom Tool 从函数签名、`Annotated`、`TypedDict`、`Literal`、默认值和 docstring 生成 |
| `schema.output` | object | ✓ | - | 输出契约；Custom Tool 从返回类型和输出 `TypedDict` 生成 |
| `timeout` | string | - | `"30s"` | 工具调用超时 |
| `audit_level` | enum | - | `"standard"` | 审计级别：`none` / `standard` / `detailed` |
| `retryable` | boolean | - | `true` | 失败时是否可重试 |
| `errors` | List[object] | - | - | 结构化错误目录 |

##### Schema 字段

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `schema.input` | object | ✓ | 输入 schema（JSON Schema 子集） |
| `schema.output` | object | ✓ | 输出 schema |

**schema.input 子字段格式**：

```yaml
schema:
  input:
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

##### 权限与治理边界

- `tool.yaml` 可以声明 `network.allowed_hosts` / `network.methods` 作为 HTTP 工具自身的网络边界。
- `tool.yaml` 不写 workspace 挂载策略；实际读写边界由运行时 Workspace 属性和 `effective_policy` 控制。
- `tool.yaml` 不写 `allow/user_confirm/deny/auto_permissions`；控制策略统一放在 `policy.yaml`。
- `capabilities` 只是能力声明，不等于权限放行。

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
# tools/market_research_exporter/tool.yaml
# ==================== 开发者/CLI 编辑区 ====================
id: market_research_exporter
kind: custom

interpreter:
  language: python
  version: ">=3.11"
  package_manager: pip

entry: tools/market_research_exporter/tool.py
export:
  - market_research_exporter.export_report

# ==================== 源码解析 / CLI 生成区 ====================
name: Market Research Exporter
description: Export normalized market research records into Markdown and JSON artifacts.
version: 0.1.0
author: demo-team
license: MIT

capabilities:
  - workspace.write
  - data.export

schema:
  input:
    records:
      type: array
      required: true
      description: Normalized market research records to export.
    output_dir:
      type: string
      required: false
      default: workspace/output
  output:
    type: object
    required: [ok, markdown_path, json_path, record_count]

timeout: 30s
audit_level: detailed
retryable: false
errors:
  - code: INVALID_RECORDS
    retryable: false
    message: "Input records are empty or missing required fields."
```

---

#### 11.5.2 SKILL.md 完整字段与目录说明

**适用范围**：Skill（按 Agent Skills specification 组织的能力说明与资源目录）

`SKILL.md` 是 Markdown 文件，不是 legacy `*.skill.yaml`。DevKit 只要求 frontmatter 中有必要的识别字段，其余执行指导写在正文中；复杂 schema、示例、模板、脚本、参考资料放到同级目录。

##### Frontmatter

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `name` | string | ✓ | Skill 名称，必须与父目录名一致，建议使用 lowercase letters、numbers、hyphens |
| `description` | string | ✓ | 触发语义：什么时候应该使用这个 Skill，以及它解决什么任务 |

##### 正文推荐结构

| 章节 | 必填 | 说明 |
|------|------|------|
| `# <name>` | ✓ | Markdown 标题，和 frontmatter `name` 对齐 |
| `Skill specification` | - | 指向 https://agentskills.io/specification，便于开发者确认编辑规范 |
| `When To Use` | ✓ | 明确适用场景、触发条件和边界 |
| `Workflow` | ✓ | 可执行 SOP，按步骤描述 Agent 应如何完成任务 |
| `Required Outputs` | - | 约定产物文件、字段、格式、证据要求 |
| `Quality Rules` | - | 稳定列顺序、引用规则、禁止编造、失败处理等质量约束 |
| `Optional Resources` | - | 指向 `references/`、`scripts/`、`templates/`、`assets/` 中的辅助文件 |

##### 同级目录

| 目录 | 说明 |
|------|------|
| `references/` | 详细 schema、证据标准、字段说明、示例数据说明 |
| `scripts/` | 可执行脚本或确定性处理示例 |
| `templates/` | 输出模板、提示片段、报告格式模板 |
| `assets/` | UI/editor 预览或静态资源，不应默认加载 |
| `agents/` | 可选：子 Agent 或协作说明 |

##### 完整示例

```markdown
---
name: full-market-research-workflow
description: Use this comprehensive market research workflow skill when the agent must plan evidence collection, retrieve source-backed facts, normalize competitor records, compose a stable comparison table, run quality checks, and produce a cited market research deliverable.
---

# full-market-research-workflow

Skill specification: https://agentskills.io/specification

## When To Use

Use this skill for end-to-end competitive market research tasks where the output must be traceable, source-backed, and formatted for review.

Do not use this skill for investment advice, legal conclusions, procurement recommendations, or unsupported claims about pricing or availability.

## Workflow

1. Clarify the research goal, target industry, competitors, expected output format, and required dimensions.
2. Create a compact evidence plan before calling search or fetch tools.
3. Prefer official sources: pricing pages, product pages, docs, release notes, and public repositories.
4. Normalize each competitor into comparable fields before composing prose.
5. Record source URL, access date, fact category, and confidence for every material claim.
6. Compose a stable Markdown comparison table.
7. Write an evidence log separate from the table.
8. Run report quality checks before finalizing.
9. Mark stale, missing, or uncertain facts instead of inventing them.

## Required Outputs

- `comparison-table.md`: stable Markdown table with one row per competitor.
- `evidence-log.md`: source list with access dates and fact categories.
- `metadata.json`: input summary, source summary, tool summary, and generation timestamp.
- `summary.txt`: short demo-friendly narrative summary.

## Quality Rules

- Keep competitor order aligned with user input when known.
- Keep table columns stable unless the user explicitly requests different columns.
- Do not mix multiple competitors into a single row.
- Do not put long citations in every table cell; keep detailed citations in the evidence log.
- Use `manual verification needed` for unclear pricing, availability, or product positioning.

## Optional Resources

- Read `references/evidence-schema.md` when you need the normalized fact schema.
- Read `references/source-quality.md` when deciding whether a source is reliable enough.
- Use `templates/comparison-table.md` when composing the final table.
- Use `scripts/normalize_research_items.py` for deterministic normalization examples.
```

Skill 的启用关系仍由 Agent 装配文件维护；权限控制由 `policy.yaml` 与运行时 `effective_policy` 处理，不写入 `SKILL.md`。

---

#### 11.5.3 trismind/generated/agent.yaml 完整字段

**适用范围**：平台生成的 Agent 装配文件。该文件位于 `trismind/generated/agent.yaml`，只由 `/sync` 或 `/build` 更新，开发者不可手改。

开发者可编辑的源文件是：

- `metadata.yaml`：最小 Agent 元数据，`assembly` 指向 `trismind/generated/agent.yaml`。
- `trismind/config.yaml`：项目级变量、模型默认值、run 默认值和 env 引用。
- `trismind/policy.yaml`：能力权限、网络策略、callable override。
- `prompts/system.md`：唯一开发者可编辑 Prompt（L5 Agent system）。
- `skills/<name>/SKILL.md`、`tools/<name>/` 源码：Skill/Tool 源。

##### Generated Header

每个 generated YAML 顶部必须包含：

| 字段/注释 | 说明 |
|---|---|
| `DO NOT EDIT BY HAND` | 明确不可手动修改 |
| `Source` | 生成来源目录：`metadata.yaml`、`trismind/config.yaml`、`skills/`、`tools/`、`tools/mcp/*.yaml`、`prompts/system.md`、`trismind/policy.yaml` |
| `Generated by` | 触发命令：`/sync`、`/sync agent` 或 `/build` |
| `Generated at` | 生成时间 |

##### 装配字段

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `version` | integer | ✓ | generated assembly schema 版本 |
| `managed_by` | string | ✓ | 固定为 `devkit` |
| `source.config` | string | ✓ | `trismind/config.yaml` |
| `source.policy` | string | ✓ | `trismind/policy.yaml` |
| `source.prompts` | string | ✓ | `prompts/system.md` |
| `source.skills` | string | - | Skill 源文件 glob，例如 `skills/*/SKILL.md` |
| `source.tools` | string | - | Tool 源码或 tool source glob |
| `prompts.system` | string | ✓ | 固定指向 `prompts/system.md`；不提供 `user`、`scratch`、`additional` 手工 prompt |
| `skills` | List[string] | - | 已启用 Skill id；由 `/skill` 页面和 `/sync agent` 写入 |
| `tools.builtin` | List[string] | - | 已启用 Builtin tool id |
| `tools.custom` | List[string] | - | 已启用 Custom tool id |
| `tools.mcp` | List[string] | - | 已 export 的 MCP tool id；server/tool 详情在 `trismind/generated/mcp/<server>.yaml` |
| `mcp.servers_dir` | string | ✓ | `trismind/generated/mcp/` |
| `mcp.servers.<name>` | string | - | 单个 MCP server 的 generated 配置，例如 `trismind/generated/mcp/github.yaml` |
| `policy` | string | ✓ | `trismind/policy.yaml` |
| `effective_policy` | string | - | `trismind/generated/effective_policy.yaml` |
| `run.default_plan_control` | enum | - | `none` / `locked` / `editable` |
| `run.default_capability_tier` | enum | - | `basic` / `advanced` / `auto` |
| `tests` | List[string] | - | `test/*.test.yaml`，不再有 `test/cases/` |

##### 完整示例

```yaml
# GENERATED FILE - DO NOT EDIT BY HAND.
# Source: metadata.yaml, trismind/config.yaml, prompts/system.md, skills/*/SKILL.md,
#         tools/*, tools/mcp/*.yaml, trismind/policy.yaml.
# Generated by: /sync agent
# Generated at: 2026-06-19T10:00:00+08:00

version: 1
managed_by: devkit
source:
  metadata: metadata.yaml
  config: trismind/config.yaml
  policy: trismind/policy.yaml
  prompts: prompts/system.md
  skills: skills/*/SKILL.md
  tools: tools/*

prompts:
  system: prompts/system.md

skills:
  - research_planner
  - table_composer

tools:
  builtin:
    - markdown_renderer
  custom:
    - web_search
    - url_fetcher
  mcp:
    - github.create_issue
    - github.get_repo

mcp:
  servers_dir: trismind/generated/mcp/
  servers:
    github: trismind/generated/mcp/github.yaml
policy: trismind/policy.yaml
effective_policy: trismind/generated/effective_policy.yaml

run:
  default_plan_control: none
  default_capability_tier: advanced

tests:
  - test/basic-ai-coding-assistants.test.yaml
  - test/empty-keywords-should-error.test.yaml
```

**生成与编辑边界**：

- `/build` 自动刷新 `trismind/generated/agent.yaml`、`mcp/<server>.yaml`、generated tool contract 和 `effective_policy.yaml`。
- `/sync` 主动同步所有 generated configs；`/sync agent` 只同步 Agent 装配。
- `/validate` 检查 generated 文件是否缺失或过期，并提示 `/sync`。
- 如果开发者手改 `trismind/generated/agent.yaml`，下一次 `/sync` 或 `/build` 会覆盖；产品文案必须明确“不可手改”。
- Builtin 工具权限由平台定义，Custom/MCP 权限由 `trismind/policy.yaml` 与 generated `effective_policy.yaml` 合成。

---

#### 11.5.4 字段与总纲 V2 的对应关系

| 配置字段 | 对应总纲 V2 | 说明 |
|----------|-------------|------|
| `capabilities` | §6.5.2 能力权限 | 工具能力声明，必须使用标准能力权限枚举；不承载控制策略 |
| `network.allowed_hosts` | §6.5.4 权限策略 | 网络治理白名单 |
| Workspace mount attributes | §6.5.4 | 运行时 Workspace 挂载属性决定具体读写边界 |
| `run.default_mode` | §7.1 plan_control 三档 | none / locked / editable |
| `run.capability_tier` | §6.6 运行能力 | basic / advanced / auto |
| `variables` in `test/*.test.yaml` | §8 测试与质量 | 测试用例输入变量；产物断言由测试运行器和 generated contract 解析 |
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
| **L4** | 项目级提示词 | 平台/项目策略 | 项目内所有 Agent | 项目通用规范、领域术语 | ❌ 暂不开放开发者手写 | 平台或 generated |
| **L5** | Agent 定义提示词 | 开发者 | 当前 Agent | 角色、专业领域、工作方式 | ✓ 可定制 | `prompts/system.md` |
| **L6** | Skill 局部提示词 | Skill 源文件 | 特定 Skill | Skill SOP、步骤、产物要求 | 通过 `SKILL.md` 维护 | `skills/<name>/SKILL.md` |
| **L7** | Tool 局部提示词 | Tool contract | 特定 Tool | 工具使用说明、参数约束 | ❌ 不通过 `/prompt` 创建 | 源码/docstring/generated contract |

开发者通过 `/prompt` 只能创建、编辑、校验 L5 `Agent system`：`prompts/system.md`。L4 不提供开发者手写入口；L6 来自 `SKILL.md`；L7 来自工具源码、docstring 和 generated tool contract。运行期 Waterfall 的 `prompt_rendered` 仍展示 L1-L7 合成视图，便于调试来源和冲突。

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
market-research-agent ▸ /prompt list

[10:41:05] ✓ prompts.listed   7 layers, 6 files

┌─ Prompt 分层体系 ─────────────────────────────────────────────────────────────┐
│ 层级 │ 名称             │ 来源/路径                                      │ 状态       │
│ L1   │ 平台根系统提示词 │ builtin                                       │ locked     │
│ L2   │ 区域合规提示词   │ builtin:US                                    │ locked     │
│ L3   │ 企业治理提示词   │ org_12345                                     │ locked     │
│ L4   │ 项目级提示词     │ (未开放开发者手写)                            │ locked     │
│ L5   │ Agent system     │ prompts/system.md                             │ 1.2KB 8v ✓ │
│ L6   │ Skill 局部摘要   │ SKILL.md (research_planner, table_composer)   │ dynamic    │
│ L7   │ Tool 局部摘要    │ generated tool contract                       │ dynamic    │
└───────────────────────────────────────────────────────────────────────────────┘

未绑定变量警告:
  ⚠ prompts/system.md:23  使用了未定义变量 {{context.foo}}

操作:
  /prompt init system            创建 prompts/system.md
  /prompt edit system            编辑 L5 Agent system
  /prompt render-preview system  预览 L5 渲染结果
  /prompt validate system        校验 L5 模板
```

**字段说明**：
- **KB**：文件大小（千字节）
- **v**：检测到的变量数量（如 `{{user.input}}`）
- **✓ valid / ⚠ warning / ✗ error**：模板语法检查结果
- **dynamic**：局部提示词只在对应 Skill/Tool 被调用时注入，`/prompt list` 只显示汇总行

**Skill/Tool 局部提示词不通过 `/prompt` 维护**：
- Skill 局部说明来自 `skills/<name>/SKILL.md`，仅在调用对应 Skill 时动态注入。
- Tool 局部说明来自源码 docstring 和 generated tool contract。
- `/prompt list` 仅显示 L6/L7 摘要；查看或修改 Skill 使用 `/skill` 与 `/edit skills/<name>/SKILL.md`，查看 Tool 使用 `/tool schema` 或 generated contract。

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
| `{{run.capability_tier}}` | enum | 运行能力档位 | "basic" / "advanced" / "auto" |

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
请生成执行计划摘要（3-5 步），等待 DevKit 计划面板确认或补充信息后再执行；不要在本档主动追问用户。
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
请生成计划摘要，等待 DevKit 计划面板确认或补充信息后再执行。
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

**文件位置**：`prompts/system.md`（由 `trismind/generated/agent.yaml` 引用）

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
3. 确认是否需要澄清（仅 `plan_control=editable` 可在缺少必要信息时使用 `user.ask`；`none` / `locked` 使用配置、历史上下文或保守默认继续）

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
- 鉴权失败 → 提示用户配置凭据引用（`/config set env.<KEY> ${local_secure_store:<KEY>}`）
- 权限拒绝 → 解释原因、建议调整 `policy.yaml`
```

---

#### 11.6.5 Skill/Tool 局部说明来源

当前版本不支持通过 `/prompt` 为 Skill/Tool 创建独立 Prompt 文件，也暂不兼容 Skill hooks、agents、assets 等扩展能力。遇到这些字段时，`/skill validate` 和 `/sync` 只输出 warning，不阻断基础 `SKILL.md` 使用。

Skill 局部说明写在 `skills/<skill_name>/SKILL.md` 正文中，遵循 Agent Skills 规范；Tool 局部说明来自源码 docstring、`@tool(...)` 元数据与 generated contract。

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
├── trismind/generated/agent.yaml  # generated 引用 prompts/system.md
├── prompts/
│   └── system.md                 # L5 Agent system，唯一开发者可编辑 Prompt
├── skills/
│   └── research_planner/
│       └── SKILL.md              # Skill 局部说明来源
└── tools/
    └── web_search/src/main.py    # Tool docstring / @tool 元数据来源
```

**加载顺序**（运行时）：

```text
1. 平台根系统提示词（自动注入，不在项目中）
2. 企业治理提示词（自动注入，不在项目中）
3. L4 项目策略提示词（若平台/组织配置，自动注入，不由开发者创建）
4. prompts/system.md（L5 Agent system）
5. skills/research_planner/SKILL.md 摘要（调用 skill 时动态注入）
6. generated tool contract 摘要（调用 tool 时动态注入）
```

**变量作用域**：
- 全局变量（如 `{{user.input}}`、`{{workspace.path}}`）在所有层级可用
- 局部变量（如 `{{skill.name}}`、`{{input.keywords}}`）仅在对应层级可用

---

#### 11.6.7 调试与预览

##### 预览渲染结果

```text
market-research-agent ▸ /prompt render-preview system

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

请生成执行计划摘要（3-5 步），等待 DevKit 计划面板确认或补充信息后再执行。

你可以使用多步骤推理、并行调用多个工具、生成复杂产物。

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

##### 检查变量绑定

完整的 `/prompt list` 展示见 §11.6.1A。

`/prompt render-preview system` 保留，因为实现路径明确：
1. 固定解析到 `prompts/system.md`。
2. 从 `trismind/generated/agent.yaml`、`trismind/config.yaml`、当前 session、workspace、mock input 合成变量上下文。
3. 使用与运行期相同的模板引擎渲染单个 Prompt 文件。
4. 对 secret、token、connection_ref 做脱敏。
5. 输出前 50 行预览、变量绑定表、未绑定变量和语法错误。

该命令只预览 L5 单个 Prompt 文件，不模拟完整 L1-L7 最终 Prompt；完整运行期合成结果在 Waterfall 的 `prompt_rendered` OP 中查看。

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
- `skills/<name>/SKILL.md`：具体 Skill 的详细 SOP（每个 500-1500 字）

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

权限体系是 DevKit 的核心治理机制，通过 `trismind/policy.yaml` 配置**默认拒绝 + 显式允许**的安全策略。本节提供完整的配置模板和字段说明，对齐总纲 V2 §6.5 权限语义。

---

#### 11.7.1 权限治理原则

**核心原则**（总纲 V2 §6.5.1）：

```text
能力权限 → 工具权限定义 → 权限策略(policy.yaml) → effective_policy → 运行时强制校验
```

**Default Deny 原则**：
- 所有网络访问默认拒绝，必须显式 allow
- 所有 Workspace 路径默认拒绝，必须显式配置 read_paths / write_paths
- 所有能力调用先匹配 `effective_policy`，结果只落到 `auto_permissions` / `user_confirm` / `deny` 三种控制策略
- 风险判断是平台内部评估输入，不暴露为 `policy.yaml` 的开发者配置主轴

---

#### 11.7.2 policy.yaml 完整结构

```yaml
# trismind/policy.yaml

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
  default: auto_permissions                    # 默认控制策略（低风险操作）
  
  # 按能力权限映射控制策略（对齐总纲 V2 §6.5.3）
  capabilities:
    # auto_permissions: 自动放行，不拦截
    agent.plan: auto_permissions
    agent.ask: auto_permissions
    user.ask: auto_permissions
    workspace.read: auto_permissions
    knowledge.read: auto_permissions
    web.read: auto_permissions                # 受限域名的读取
    workspace.write: auto_permissions
    data.export: auto_permissions
    sandbox.execute: auto_permissions
    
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
| `controls.default` | enum | - | `auto_permissions` | 默认控制策略：`auto_permissions` / `user_confirm` / `deny` |
| `controls.capabilities` | object | ✓ | - | 按能力权限映射控制策略 |
| `controls.overrides` | object | - | - | 按具体 tool / callable / capability 收紧策略 |
| `controls.approval_scope` | object | - | - | 批准作用域配置 |

**控制策略映射**（对齐总纲 V2 §6.5.3）：

| 策略 | 典型能力权限 | 交互表现 |
|----------|-------------|----------|
| `auto_permissions` | `agent.plan`、`workspace.read`、`knowledge.read`、受限 `web.read`、受控 `workspace.write` | 直接执行，Trace 留痕 |
| `user_confirm` | `message.send`、`content.publish`、`ticket.create/update`、外部系统写入 | 展示 approval 面板，等待用户确认 |
| `deny` | `workspace.delete`、`external.delete`、`order.*`、`payment.*`、越权路径、未授权连接 | 直接拒绝，给出修复建议 |

> 注意：开发者在 `policy.yaml` 中配置的是能力或 callable 的控制策略，不配置 R0-R4。平台可在内部用风险评估辅助生成默认策略，但最终合成结果仍只有 `auto_permissions` / `user_confirm` / `deny`。

---

#### 11.7.4 场景化配置示例

##### 场景 1：纯本地文件处理 Agent

```yaml
# trismind/policy.yaml（本地文件处理）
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
  default: auto_permissions
  capabilities:
    agent.plan: auto_permissions
    agent.ask: auto_permissions
    user.ask: auto_permissions
    workspace.read: auto_permissions
    workspace.write: auto_permissions
    knowledge.read: auto_permissions
    data.export: auto_permissions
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
# trismind/policy.yaml（Web 研究）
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
  default: auto_permissions
  capabilities:
    agent.plan: auto_permissions
    agent.ask: auto_permissions
    user.ask: auto_permissions
    workspace.read: auto_permissions
    workspace.write: auto_permissions
    knowledge.read: auto_permissions
    web.read: auto_permissions
    data.export: auto_permissions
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
# trismind/policy.yaml（业务操作）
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
    agent.plan: auto_permissions
    agent.ask: auto_permissions
    user.ask: auto_permissions
    workspace.read: auto_permissions
    knowledge.read: auto_permissions
    web.read: auto_permissions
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
3. 开发者声明（`trismind/policy.yaml`）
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
  controls.capabilities.external.update: auto_permissions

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
market-research-agent ▸ /validate

[10:50:10] ▸ validate.checking   policy.yaml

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
market-research-agent ▸ /policy test web_search --host api.bing.com --method GET

[10:51:05] ✓ policy.test   ALLOW
            tool      web_search
            host      api.bing.com
            method    GET
            rule      network.rules[0]

market-research-agent ▸ /policy test web_search --host evil.com --method GET

[10:51:20] ✗ policy.test   DENY
            tool      web_search
            host      evil.com
            method    GET
            reason    host not in allowed_hosts
```

##### 查看 effective_policy

```text
market-research-agent ▸ /policy show --effective

[10:52:10] ✓ effective_policy

合成来源:
  - 平台底线（builtin）
  - 企业策略（org_12345）
  - 项目策略（trismind/policy.yaml）

网络规则（合成后）:
  web_search:
    allow: [api.bing.com]
    methods: [GET]
    (来源: 项目策略 ∩ 企业策略)

控制策略（合成后）:
  external.update: user_confirm  (来源: 企业策略，覆盖项目的 auto_permissions)
  external.delete: deny          (来源: 平台底线，不可覆盖)
  payment.pay: deny              (来源: 平台底线，不可覆盖)
```

---

#### 11.7.7 常见错误与解决方案

| 错误 | 原因 | 解决方案 |
|------|------|----------|
| `NETWORK_DENIED` | 访问的域名不在 allowed_hosts | 在 policy.yaml 中添加域名到 network.rules[].allow |
| `WORKSPACE_PATH_DENIED` | 读写路径不在当前 Workspace mount 允许范围 | 切换或调整本次 run 的 Workspace 挂载属性 |
| `CAPABILITY_REQUIRED` | 工具需要的能力权限未声明或未被 policy 允许 | 在 tool.yaml 的 `capabilities` 声明能力，并在 policy.yaml 中配置控制策略 |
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

#### 11.8.4 项目运行配置字段索引

**文件位置**：`trismind/config.yaml`（项目级运行配置）

**完整示例**：

```yaml
# trismind/config.yaml
variables:
  default_market: "AI coding assistants"
  default_region: "US"
  default_competitors:
    - Cursor
    - GitHub Copilot
    - Claude Code
  report_language: "en"
  output_format: "markdown_table_csv_evidence"

model:
  default: gpt-5-mini

run:
  default_plan_control: locked            # none / locked / editable
  default_workspace_mode: versioned       # versioned / direct / readonly
  default_capability_tier: advanced       # basic / advanced / auto
  limits:
    max_duration: 30m
    max_tool_calls: 50

env:
  GITHUB_TOKEN: ${local_secure_store:GITHUB_TOKEN}
  BING_API_KEY: ${local_secure_store:BING_API_KEY}
```

---

#### 11.8.5 effective_run_config 合成规则

**合成优先级**（总纲 V2 §7.1）：

```text
/run --capability advanced --max-cost 5.0
  ↓ (最高优先级)
/config set run.default_capability_tier advanced
  ↓
trismind/config.yaml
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

项目配置（trismind/config.yaml）:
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
market-research-agent ▸ /run --capability advanced \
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

##### /config 命令（项目默认设置）

```text
market-research-agent ▸ /config set run.default_capability_tier advanced

[11:06:05] ✓ config.updated
            key     run.default_capability_tier
            value   advanced
            scope   project
            effect  后续 /run 默认使用 advanced 档

market-research-agent ▸ /config show run

[11:06:20] ✓ config.show

run.default_capability_tier = "advanced"  (from trismind/config.yaml)
run.default_plan_control = "none"         (from trismind/config.yaml)
run.default_workspace_mode = "versioned"  (from trismind/config.yaml)
run.limits.max_duration = "30m"           (from trismind/config.yaml)
```

---

#### 11.8.7 档位切换场景

##### 场景 1：快速验证（basic → advanced）

```text
# 快速验证用 basic 档
market-research-agent ▸ /run --capability basic "列出 Cursor 的核心功能"

[11:10:10] ✓ run.completed   sess_121
            duration   45s
            cost       $0.12
            output     简单列表（5 条）

# 发现需要更复杂的分析，切换到 advanced 档
market-research-agent ▸ /run --capability advanced "对比 Cursor、Copilot、Claude Code 的功能矩阵"

[11:15:30] ✓ run.completed   sess_122
            duration   8m20s
            cost       $2.45
            output     完整对比表（15 维度）
```

##### 场景 2：成本控制（advanced → basic）

```text
# 项目默认 advanced，但特定任务限制成本
market-research-agent ▸ /run --capability basic --max-cost 0.3 "总结这篇文档"

[11:20:10] ✓ run.completed   sess_123
            duration   1m10s
            cost       $0.28
            output     3 段摘要
```

##### 场景 3：动态升档（运行中检测）

```text
market-research-agent ▸ /run "生成竞品对比报告"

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
market-research-agent ▸ /run --dry-run "测试任务"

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
  capability_tier:    trismind/config.yaml
  plan_control:       /config set run.default_plan_control
  max_duration:       trismind/config.yaml
  max_cost:           档位默认 (advanced)

限制检查:
  ✓ 所有限制值合法
  ✓ 档位与权限策略兼容
```

##### 测试档位边界

```text
market-research-agent ▸ /run --capability basic "生成一份竞品对照表"

[11:35:10] ▸ run.start
            capability_tier   basic
            source            command argument

[11:40:10] ✗ test.run   TIMEOUT
            duration    5m0s (达到 basic 档上限)
            status      terminated
            reason      max_duration exceeded

建议: 使用 advanced 档或调整 max_duration
```

档位切换有三种入口：

```text
market-research-agent ▸ /run --capability advanced "继续完成上一次竞品研究"
```

- 命令参数只影响本次 `/run`，适合临时把某次任务从 `basic` 切到 `advanced`，或用 `auto` 交给 DevKit 根据 prompt、工具计划和权限策略判断。
- 持久默认值通过配置修改：`/config set run.default_capability_tier advanced`。修改后，后续没有显式 `--capability` 的 `/run` 都使用该默认档位。
- 在对话中也可以先输入配置命令或带参数的 `/run` 切换档位；当前正在执行的 run 不被静默改档，下一次 run 的终端输出必须显示 `capability_tier` 与来源，避免开发者误判成本和权限上限。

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
# trismind/config.yaml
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
market-research-agent ▸ /tool new github_repo_analyzer

[12:00:10] ✓ tool.scaffold   tools/github_repo_analyzer/tool.yaml
                              tools/github_repo_analyzer/tool.py
```

**生成的文件**：

```yaml
# tools/github_repo_analyzer/tool.yaml
name: github_repo_analyzer
entry: tool.py:analyze
description: TODO 工具用途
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
market-research-agent ▸ /edit tools/github_repo_analyzer.py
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
market-research-agent ▸ /edit tools/github_repo_analyzer.tool.yaml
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
market-research-agent ▸ /tool validate github_repo_analyzer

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
market-research-agent ▸ /tool test github_repo_analyzer \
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

```text
market-research-agent ▸ /tool enable github_repo_analyzer
market-research-agent ▸ /sync agent
```

---

##### Step 8: 端到端测试

```text
market-research-agent ▸ /run "分析 anthropics/anthropic-sdk-python 仓库"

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
market-research-agent ▸ /submit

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
market-research-agent ▸ /skill new repo_comparison

[12:30:10] ✓ skill.scaffold   skills/repo_comparison/
                               ├ SKILL.md
                               └ repo_comparison.md
```

---

##### Step 3: 编写 Skill 配置

**编辑 SKILL.md**：

```yaml
# skills/repo_comparison/SKILL.md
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
market-research-agent ▸ /skill validate repo_comparison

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
            - tool "table_composer" 未在 generated assembly 中启用
            - prompt 中使用了变量 {{workspace.path}}（确保运行时可用）

[12:40:11] ✓ skill.valid_with_warnings
```

---

##### Step 6: 启用依赖工具

```text
market-research-agent ▸ /tool enable table_composer
market-research-agent ▸ /sync agent
```

---

##### Step 7: 在 Agent 中启用 Skill

```text
market-research-agent ▸ /skill enable repo_comparison
market-research-agent ▸ /sync agent
```

---

##### Step 8: 测试 Skill

```text
market-research-agent ▸ /run "对比 anthropics/anthropic-sdk-python 和 openai/openai-python"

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
market-research-agent ▸ /tool test github_repo_analyzer \
         --param repo_url="https://github.com/test/repo" \
         --mock-network                    # Mock 网络调用（快速测试）
```

##### 2. Skill 干跑（Dry Run）

```text
# 不实际执行，只检查流程
market-research-agent ▸ /skill dry-run repo_comparison \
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
market-research-agent ▸ /run --trace detailed "对比两个仓库"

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
market-research-agent ▸ /tool test github_repo_analyzer \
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
market-research-agent ▸ /submit --dry-run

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
market-research-agent ▸ /submit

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
| Skill 无法调用工具 | Agent 装配未启用对应工具，或 policy 拒绝能力 | 在 agent 装配中启用工具，并用 `/policy test <capability>` 查看控制策略 |
| `CAPABILITY_REQUIRED` | 能力未在 tool.yaml 的 `capabilities` 中声明，或未被 policy 允许 | 在 tool.yaml 声明能力，并在 policy.yaml 中配置控制策略 |
| Trace 显示参数为空 | 参数传递错误 | 使用 `--trace detailed` 查看完整请求 |
| `/submit` 失败 | 未通过安全扫描 | 检查是否有明文凭据、是否配置了网络白名单 |

---

#### 11.9.6 快速参考

##### 常用命令

```bash
# 工具开发
/tool new <name>                       # 创建代码工具骨架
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
/validate                              # 健康检查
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
market-research-agent ▸ /run

▸ Resuming sess_042 + ws_008 (versioned) + plan:locked · approval:confirm · capability:auto.  Last run 2h ago.
  Continue? [Y/n/c]      ← y 继续 / n 切换 / c 取消
```

### 12.2 显式切换

```text
/run "<prompt>"                 # 直接带首轮 prompt 启动
/run --new                      # 新 session + 新 workspace
/run --session new              # 新 session，复用当前 workspace
/run --workspace init           # 当前 session，新 workspace
/run --session sess_042 --workspace ws_008 --workspace-mode versioned
/run --plan editable            # 本次 run 临时用可编辑 plan
/run --plan none                # 本次 run 临时关闭 plan
/run --plan locked              # 本次 run 临时用确认式 plan
```

**Workspace 模式与权限冲突提示**：

当 Workspace 模式与 policy.yaml 中的权限配置冲突时，系统会在 `/run` 启动时给出警告：

```text
market-research-agent ▸ /run --workspace ws_001 --workspace-mode readonly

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
  ● ws_003      direct      local        4 artifacts    yesterday
  ◌ ws_004      readonly    unavailable  10 artifacts   local folder removed
  ● ws_001      readonly    local        8 artifacts    3 days ago
  + Init workspace

  Tab    cycle mode (versioned → direct → readonly)
  Enter  confirm
```

**Workspace 位置状态与显示规则**：

| 显示 | 状态 | 含义 | Enter 行为 |
|---|---|---|---|
| `●` 深色 | `local` | 本地目录存在，可直接使用 | 直接选中 |
| `◌` 浅色 | `unavailable` | 最近列表记录存在，但本地目录被开发者手动删除或移动 | 提示重新选择路径、初始化新 workspace 或从列表移除 |
| 不显示 | deleted by command | 通过 `/workspace delete` 删除 | 不再出现在 picker |

选择本地目录已不可用的 Workspace 时：

```text
market-research-agent ▸ /run

Select workspace:
> ◌ ws_004   readonly   unavailable   10 artifacts   local folder removed

[09:41:02] ✗ workspace.unavailable
            Workspace ws_004 points to a local path that no longer exists.
            path    workspace/ws_004

Suggested:
  /workspace init --mode versioned --name ws_004-recovery
  /workspace delete ws_004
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

每行显示：id / 上次 prompt 摘要（首句 30 字）/ ctx% / workspace / 上次状态 / 最后活动。`ctx > 75%` 黄色提示，`ctx > 90%` 红色；进入 run 后可用 `/compact` 压缩 session。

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

档位优先级：`/run --plan` > `/config set run.default_plan_control` > `trismind/config.yaml` 项目默认 > 内置默认（`none`）。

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
market-research-agent ▸ /workspace list

Workspaces (8):
  > ● ws_008   versioned   local        12 artifacts   2.1 MB   2h ago      (current)
    ● ws_007   direct      local        8 artifacts    1.4 MB   yesterday
    ◌ ws_004   readonly    unavailable  10 artifacts   1.9 MB   folder removed
    ● ws_003   versioned   local        18 artifacts   4.1 MB   1 week ago
    ● ws_002   direct      local        3 artifacts    0.3 MB   2 weeks ago

  j/k 选择   Enter 详情   d 删除   Esc 退出
  
  Total: 5 workspaces, 9.9 MB
```

每行显示：id / mode / 本地状态 / artifact 数量 / 大小 / 最后活动时间 / 是否当前使用。

`/workspace list` 只显示本地 workspace registry 中的记录。通过 DevKit 删除命令删除的 workspace 不显示，除非使用 `/workspace list --archived` 查看归档记录；不再展示云端 workspace 或云端同步状态。

#### 12.7.2 查看 workspace 详情

```text
market-research-agent ▸ /workspace show ws_008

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
  /workspace init --mode versioned     初始化新 workspace
  /workspace switch ws_010             切换到另一个本地 workspace
  /workspace archive ws_008           归档此 workspace
  /workspace delete ws_008            删除此 workspace
```

#### 12.7.3 初始化 workspace

```text
market-research-agent ▸ /workspace init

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
market-research-agent ▸ /workspace init --mode versioned --name feature-test

[10:15:30] ✓ workspace.created   ws_010 (feature-test)
```

`/workspace init` 的含义是“在当前本地项目中初始化一个可运行的 workspace 并切换过去”。它不创建云端副本，也不上传文件；若传入已有本地路径，则只把该路径登记为本项目的 workspace。

#### 12.7.4 切换与修改 workspace 属性

切换当前 workspace：

```text
market-research-agent ▸ /workspace switch ws_008

[10:16:10] ✓ workspace.switched
            current   ws_008
            mode      versioned
            path      workspace/ws_008/
```

修改本地 workspace 的展示名、描述、标签或模式：

```text
market-research-agent ▸ /workspace edit ws_008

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

手动在 Finder/Terminal 删除目录后，Workspace 记录变为浅色 `◌ unavailable`；通过 `/workspace delete` 删除时记录直接移除，不再显示。

#### 12.7.6 归档 workspace

```text
market-research-agent ▸ /workspace archive ws_008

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
market-research-agent ▸ /workspace delete ws_003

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
  
market-research-agent ▸ ws_003

[10:20:15] ✓ workspace.deleted   ws_003 (permanent)
```

如果是当前正在使用的 workspace，会被拒绝：

```text
✗ Cannot delete ws_008: currently in use by sess_042

Suggested:
  Workspace ▸ init --mode versioned     切换到新 workspace
  关闭 sess_042 后再删除
```

#### 12.7.8 Workspace 版本管理与 missing registry

Workspace 的完整命令设计移到 §23.10。这里保留索引规则：
- `Workspace ▸ prune-missing` 只清除路径不存在的 registry 记录，不删除真实文件。
- `Workspace ▸ snapshot` / `revert` / `diff` 只适用于 `versioned` workspace，语义接近 git snapshot 回滚。
- 不再展示旧的 `clean` / `reset` 命名，避免把“清 registry”与“删除产物”混淆。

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
turn.completed
```

**说明**：
- **删除 permission_decision OP**：批准决策已整合到 approval 拦截流程（§13.1A），不再作为独立 OP 显示
- `approval.required` / `user.ask` 是 Waterfall 中的等待块，不再展开为泛化的 `user_interaction` OP；用户进入 `Approval ▸`、`Choice ▸`、`Confirm ▸`、`Input ▸` 或 `Editor ▸` 完成应答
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
               └─ next=Approval ▸
```

#### 展开态（Enter / o 展开，c / Esc 折叠）

**prompt_rendered** 展开：

```text
[09:42:00.158] ▾ prompt_rendered    scope=agent layers=7  46ms
  ├─ layers
  │  ├─ L1_platform        (builtin)                   0.6k tokens
  │  ├─ L2_region          (US compliance)             0.2k tokens
  │  ├─ L3_enterprise      (org_12345)                 0.3k tokens
  │  ├─ L4_project         not developer-editable      dynamic
  │  ├─ L5_agent_system    prompts/system.md           1.2k tokens
  │  ├─ L6_skill           SKILL.md summaries          dynamic
  │  └─ L7_tool            generated tool contracts    dynamic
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
  └─ next               Approval ▸
```

**说明**：
- approval、model ask、用户选择都通过等待块和触发词体现，不再展开一个泛化的 `user_interaction` OP
- 需要用户自然语言回答时使用 `⏸ user.ask`；需要批准时使用 `⏸ approval.required`
- 批准决策不再作为独立 OP，决策结果记录为 `approval.resolved` 审计事件

**tdc_decision** 展开：

```text
[09:42:09.120] ▾ tdc_decision       output_validation     pass
  ├─ constraint_type    artifact_rules
  ├─ rule_ref           skills/table_composer/SKILL.md output rules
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
| `auto_permissions` | 直接执行，不打断 | `▸`/`✓` 普通 OP |
| `user_confirm` | **approval 拦截**，暂停等开发者批准 | `🔒` → `⏸ approval.required` |
| `deny` | 直接拒绝，不询问 | `✗ ... POLICY_DENIED` + fix_hint |

**三级策略语义**：

- **`auto_permissions`**：工具调用自动放行，不拦截，不询问。适用于低风险只读操作（如读取文件、查询状态）。
- **`user_confirm`**：高风险操作需用户确认。触发 approval 拦截面板，展示完整 payload，等待开发者批准或拒绝。
- **`deny`**：策略明确拒绝。直接失败，给出原因和建议的修复路径（如缺少权限配置、需鉴权等）。

策略词桥接（本文 ↔ V2）：

```text
approval_required / external_write 规则命中  ==  V2 control = user_confirm
auto_permissions 规则命中                          ==  V2 control = auto_permissions
policy deny / 越权 / 未鉴权                   ==  V2 control = deny
```

**废弃概念**：不再使用"风险等级 R0-R4"作为独立分类维度。风险评估结果直接映射到三级策略。工具的默认策略在 `trismind/policy.yaml` 中声明，开发者可按项目调整。

#### 13.1A.2 批准面板（payload 完整展示）

`user_confirm` 命中时，Stream 输出 `⏸ approval.required` 块，必须展示：工具、能力权限、命中策略、作用范围（network / workspace / external）、**完整 payload 摘要**、批准选项。风险说明可以用自然语言解释“为什么需要确认”，但不显示 R0-R4 这样的风险等级。

```text
[10:13:06] ⏸ approval.required         tool=mcp.github.create_issue

  ─ 动作待确认 ───────────────────────────────────────────
  tool        mcp.github.create_issue
  capability  ticket.create              (V2: message/ticket 外发类)
  control     user_confirm               (trismind/policy.yaml#L18)
  policy      external_write → approval_required
  effect      network: github.com (write)
              repo: alice/agent-bench
  payload     title:  "[Bench] AI 编程助手 竞品对照表 2026-05-31"
              labels: [bench, auto]
              body:   (来自 ws_001/comparison-table.md, 2.1 KB)
  ────────────────────────────────────────────────────────

Approval ▸
  ○ Allow once                         scope: once
  ○ Allow this tool for current session scope: tool@session
  ○ Allow this target for current session scope: target@session
  ○ Deny                               当前 OP 失败，run 继续走降级
  ○ Details                            展开未截断 payload

  ↑↓/jk move   Enter confirm   Esc cancel

  waiting for user input; no option is preselected
```

- `Details` 展开未截断的完整 payload（含完整 body、全部 headers/params，敏感值仍 `<redacted>`）。
- token / secret / 鉴权 URL 永不展示，以 `<redacted>` 占位。

#### 13.1A.3 批准作用域

| 选项 | 作用域 | 含义 | 下次同类动作 |
|---|---|---|---|
| `Allow once` | `once` | 仅放行当前这一次调用 | 仍会再次拦截 |
| `Allow this tool for current session` | `tool@session` | 本 session 内该工具自动放行 | 同工具不再拦截，换工具仍拦截 |
| `Allow this target for current session` | `target@session` | 本 session 内相同目标（如同一 repo / 同一收件人）自动放行 | 同目标不再拦截，换目标仍拦截 |
| `Deny` | — | 本次拒绝，该 OP 记 `✗`，run 按降级继续 | 下次仍拦截 |
| `Esc` | — | 暂停 run，不记决策 | 恢复后重新拦截 |

- 作用域**不跨 session**：新 session / `/run` setup 选择已有 session 后所有自动放行失效，重新拦截。
- 作用域**不跨 run-target 升级**：`tool@session` 不会自动覆盖换了高危目标的调用；目标变化按新动作重新评估。
- **高危操作强制单次确认**：删除 / 支付 / 代用户身份等 `user_confirm` 中的敏感操作，不展示会话级自动放行选项，只允许 `Allow once` 或 `Deny`。

#### 13.1A.4 批准结果写入审计与 Trace

每次批准决策在 Stream 中生成 `approval.resolved` 事件，并写入 Trace / 审计；不再生成独立 `permission_decision` OP：

```text
[10:13:14] ✓ approval.granted   scope=tool@session  tool=mcp.github.create_issue
```

`approval.resolved` 落盘字段：`policy_ref`、`rule_matched`、`payload_summary`、`user_choice`、`scope`、`history`（本 session 内该工具/目标第几次）、`trace_ref`。审计事件含 actor、action、resource、result、timestamp、control strategy、capability。

#### 13.1A.5 批准与多轮 / 续跑

- 多轮 prompt（§13.3）中，已授予的 `tool@session` / `target@session` 在同 session 后续 turn 继续有效。
- 续跑 / `/run` setup 选择已有 session（§19.2）后所有自动放行重置；高风险步骤重新拦截（对齐 V2 续跑边界）。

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

  计划确认前：
    j/k or ↑↓    只移动选中步骤，不修改 plan
    Other information 进入 Input ▸，用对话补充计划约束
    e            打开内置 Editor 编辑当前 plan.yaml
    Start execution   确认计划，冻结 plan，并显示 s/c 执行控制
    Exit run     结束当前 run，写 summary 后回到项目层

  计划确认后：
    s            从当前选中步骤单步执行（debug-style）
    c            从当前步骤继续执行到结束
    Exit run     中断 run，写当前执行摘要

  不提供：
    inline step editor、insert step picker、delete step action、Regenerate plan
```

#### 13.2.1 对话补充与确认前边界

计划确认前，Plan 审阅块只接受三类动作：确认执行、对话补充、打开 Editor。`s/c` 只有在 `Start execution` 之后才出现；`i/a`、`dd`、`Regenerate plan` 不属于本版 Plan 审阅交互。

```text
Plan ▸ Other information
[09:42:03.120] ▸ Input
            label      Other information for this plan
            hint       e.g. add enterprise security comparison and keep CSV column order stable

Input ▸ 增加企业安全能力，并保持 CSV 字段顺序稳定
[09:42:08.200] ✓ plan.feedback.received
            effect     editable plan updated through conversation
            next       Plan ▸ Start execution | Other information | e Editor
```

如果确认前尝试执行：

```text
Plan ▸ s
[09:42:09.100] ✗ plan.not_approved
            reason     Step execution is available only after Start execution approves the plan
            fix        Start execution
```

如果输入旧动作：

```text
Plan ▸ dd
[09:42:09.300] ✗ plan.action.removed
            action     dd
            reason     inline delete was removed; use Editor for structural plan edits
            fix        e Editor
```

#### 13.2.2 Editor 结构化编辑

多行或结构性修改必须进入内置 `Editor ▸`，直接编辑 `.trismind/sessions/<session_id>/plan.yaml`。Editor 是唯一的手动结构编辑入口；如果需要新增、删除或重排步骤，也在 YAML 中完成，保存退出后统一校验 schema、依赖引用和权限。

```text
Plan ▸ e
[09:42:05.120] ✓ editor.opened
            file       .trismind/sessions/sess_001/plan.yaml
            mode       NORMAL
            rule       edit current editable plan only

Editor ▸ :wq
[09:42:08.230] ✓ edit.validation
            file       .trismind/sessions/sess_001/plan.yaml
            schema     valid
            refs       valid
            changed    steps[2].params steps[5].outputs
            next       Plan ▸ Start execution
```

#### 13.2.3 单步执行与断点（类似 debug）

单步执行和从某步继续只在 `plan_control=editable` 且计划已通过 `Start execution` 确认后可用，不是 Run INSERT 层 slash 命令。交互方式参考语言调试器：光标停在步骤上，用 NORMAL 键位执行。

```text
Plan ▸ s
[09:42:10.300] ▸ plan.single_step   step_id=4 (skill.research_planner)
[09:42:12.500] ✓ skill.research_planner  3 items collected
[09:42:12.520] ▸ plan.paused        已完成 step 4，等待下一指令

  继续操作：
    s     执行下一步
    c     从当前步骤继续执行到结束
    Exit run 结束当前 run
```

**从当前步骤开始执行**：

```text
Plan ▸ c
[09:42:15.100] ▸ plan.partial_run   from_step=3 to_step=6
[09:42:15.150] ▸ tool.url_fetcher   ...
...（继续执行 3-6）
```

这类似于调试器的断点机制，允许开发者逐步验证 plan 的每个阶段。

#### 13.2.4 Plan 文件与降级路径

**Plan YAML 格式**（`$EDITOR` 编辑路径）：

```yaml
# .trismind/sessions/sess_001/plan.yaml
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

  Plan actions:
    Start execution       使用修改后的 plan 开始执行
    Open Editor           继续编辑
    Other information     用对话继续补充约束
    Exit run              结束当前 run，回到项目层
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
    Open Editor           修复 YAML 错误
    Restore last valid    恢复上次有效版本
    Exit run              结束当前 run，回到项目层
```

#### 13.2.5 Plan 面板 vs Editor 编辑

| 方式 | 适用场景 | 优势 | 劣势 |
|------|---------|------|------|
| **Plan 面板**（默认） | 确认执行、补充信息、移动当前选中步骤、确认后单步/续跑 | 可视化、实时反馈、类似调试器 | 不提供 inline 插入/删除/重新生成 |
| **Editor 编辑** | 大量步骤重排、批量复制粘贴、结构性修改 | 熟悉的文本编辑能力 | 需要理解 YAML 格式，并通过保存退出校验 |

两种方式操作同一份 `plan.yaml` 文件，可以混用：
- Plan 面板查看/选择步骤 → Editor 批量调整 → 回到 Plan 面板确认执行或继续单步执行

### 13.3 多轮 prompt（Run 进行中追加输入）

`/run` 启动后，session 状态变为 **running**。在 running 期间，开发者可以在 INSERT 模式下**继续输入文本**作为下一轮 prompt 追加给当前 session（不结束 run，不开新 session）：

```text
market-research-agent ▸ /run "行业=AI 编程助手 关键词=Cursor,Copilot,Claude Code"
[09:42:00.112] ✓ session_start
[09:42:13.500] ✓ skill.table_composer  rows=3 cols=5
[09:42:13.650] ✓ file_write  workspace/output/comparison-table.md
[09:42:13.680] ✓ turn.completed (turn 1)   waiting for next prompt...

run:sess_001 ▸ 把"亮点"列拆成"功能"和"差异化"两列
[09:42:30.100] ▸ turn 2   appending prompt to sess_042
[09:42:32.450] ✓ skill.table_composer  rows=3 cols=6 (split)
[09:42:32.520] ✓ file_write  workspace/output/comparison-table.md  (overwrite)
[09:42:32.580] ✓ turn.completed (turn 2)   waiting for next prompt...

run:sess_001 ▸ 加一栏官网链接
[09:42:48.200] ▸ turn 3   ...
```

- 每轮以 `▸ turn N` 标记，所有 turn 共享同一 session / workspace / plan_control
- 每轮 turn 是否再次走 plan 审阅（locked / editable）由 `plan_control` 决定；`none` 档直接执行
- 退出多轮：`/exit` 结束当前 run 并回到项目层；`Esc Esc` 倒回上一轮
- Run 进行中只接受 Run 层命令；`/help` 是 Run 层命令，但只能展示 Run 层命令表。项目层和全局层命令如 `/login`、`/submit`、`/test` 不进入命令路由，也不出现在补全或菜单中

### 13.4 等待用户输入与演示触发词（`⏸` 等待块）

等待块会暂停当前 OP 并进入对应页面：选择题进入 `Choice ▸`，确认进入 `Confirm ▸`，短文本进入 `Input ▸`，多行内容进入 `Editor ▸`，权限进入 `Approval ▸`。用户在这些页面里选择或输入；普通 `run:<session_id> ▸` prompt 不承担这些等待块的回答。

本节定义产品原型演示时可稳定复现的触发词。触发词不是生产 API，只用于让演示脚本清晰覆盖产品逻辑。

| 触发词 / 输入 | 触发流程 | Waterfall 表现 | 开发者可演示动作 |
|---|---|---|---|
| `行业=AI编程助手 竞品=Cursor,Copilot,Claude Code 输出=Markdown表格` | 标准多轮 Run | `prompt_rendered` → `knowledge_retrieval` → `tool_call` → `skill_call` | 展示 prompt 渲染、工具调用、产物生成 |
| Run 中 `/mode` 切到 editable 后输入 `做一份竞品分析` | Kiro 三阶段 | Requirement → Design → Task | 补充需求、在计划审阅块中编辑步骤、选择 Start execution |
| `需要发布到 GitHub issue` | 外部写入确认 | `approval.required` | 自动进入 `Approval ▸` 选择面板 |
| `缺少 GitHub 鉴权` 或调用未绑定 MCP | 统一鉴权 | `auth_event` → `approval.required` | 提示 `/exit` 后到项目层执行 `/tool mcp auth github` |
| `加一栏官网链接` | 多轮追加 prompt | `turn 2` 共享 session/workspace | 展示不新建 session 的增量修改 |
| 计划审阅块中按 `s` | editable 单步执行 | `plan.single_step` | 单步验证 Skill |
| 计划审阅块中按 `c` | editable 从当前步骤续跑 | `plan.partial_run` | 跳过已验证步骤 |

**基本交互**：

```text
[09:42:01.099] ⏸ approval.required
               tool=mcp.github.create_issue
               control=user_confirm
               next=Approval ▸

Approval ▸
  ○ Allow once
  ○ Allow this tool for current session
  ○ Allow this target for current session
  ○ Deny
  ○ Details

  ↑↓/jk move   Enter confirm   Esc cancel

  waiting for user input; no option is preselected
```

**带超时的输入**（可选，由 Agent 或 tool 定义）：

```text
[09:42:05.200] ⏸ user.ask   (timeout in 30s)
               Confirm destructive operation: delete 42 files?
               next=Confirm ▸

Confirm ▸
  ● No
  ○ Yes
  timeout 30s default=No

[09:42:35.200] ⏸ timeout reached, using default: no
[09:42:35.210] ✓ user.ask   answer=no (timeout)
```

**无默认值的选择输入**：

```text
[09:42:08.100] ⏸ user.ask
               Choose output format:
               next=Choice ▸

Choice ▸
  ○ JSON
  ○ YAML
  ○ TOML
  ↑↓/jk move   Enter choose   Esc keep run paused

[09:42:10.050] ✓ user.ask   answer=JSON
```

**输入校验失败**：

```text
[09:42:12.300] ⏸ user.ask
               Enter version number (format: x.y.z):

Input ▸ 1.2       ← 格式不对

[09:42:15.100] ✗ invalid input: "1.2" does not match x.y.z
               Enter version number (format: x.y.z):

Input ▸ 1.2.0     ← 正确

[09:42:18.200] ✓ user.ask   answer=1.2.0
```

**多行输入**（用 `$EDITOR` 打开）：

```text
[09:42:20.400] ⏸ user.ask
               Enter release note:
               next=Editor ▸

[09:42:25.600] ▸ editor.opened      /tmp/devkit_input_001.txt
[09:42:45.800] ✓ editor.saved       142 chars
[09:42:45.820] ✓ user.ask   answer=(multiline, 142 chars)
```

**等待类型区别**：

- `⏸ approval.required`：进入 `Approval ▸`，由 picker 完成当前外部动作批准
- `⏸ user.ask`：进入 `Choice ▸`、`Confirm ▸`、`Input ▸` 或 `Editor ▸`，由专用交互页面完成选择或输入
- `▸ turn.completed (turn N)   waiting for next prompt...`（来自 run 多轮）：等待"下一轮 prompt"
- `⏸ plan_control = editable`（来自 plan 审阅）：进入计划审阅块，用 NORMAL 键位、内置 Editor 和面板选项完成调整或确认

**中断等待**：

- `Esc`：取消当前输入，返回 INSERT 模式（不中断 run）
- `Ctrl+C`：中断整个 run（进入 §13.6 中断流程）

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
  │  └─ policy_ref      trismind/policy.yaml#L18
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
                  → consider increasing timeout in tools/url_fetcher/tool.yaml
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
  │  ├─ immediate       /edit tools/url_fetcher/tool.yaml  # timeout: 30s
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
                  → network.error NETWORK_OFFLINE; retry after network recovers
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
               可在项目层用 /run 打开 session picker 后继续，或启动新 session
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

**完成时**（单轮执行完成或开发者用 `/exit` 结束当前 run）：

```text
[09:42:30.580] ✓ turn.completed (turn 1)   duration=18.4s tokens=4,820 cost=$0.06

  Artifacts (ws_001):
    comparison-table.md      2.1 KB    /open ws_001/comparison-table.md
    metadata.json            0.4 KB
    summary.txt              0.8 KB

  Session state:
    ctx                      31%
    total_cost               $0.10 (session累计)
    approvals                1 (mcp.github.create_issue)

  Suggested in Run:
    /artifacts                           查看当前 run 产物
    /diff                                查看当前 run diff
    直接输入下一轮 prompt                 继续同一 session
    /exit                                回到项目层

  After /exit:
    /test new                            为本次输入固化测试
    /run "..."                           从项目层换一组输入再跑
```

**完成信号**：
- 终端响铃（可 `/config bell off`）
- macOS / iTerm 显示 dock 红点（OSC 9 / iTerm proprietary）
- Statusbar 闪一次绿色 `RUN OK · 18s · 3 artifacts`（持续 1s）

**失败完成**（有错误但 run 结束）：

```text
[09:42:30.580] ✗ turn.completed (turn 1)   duration=12.3s  errors=2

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
  basic-ai-coding-assistants.test.yaml    任务级用例（每个 .test.yaml 一份）
  empty-keywords-should-error.test.yaml
  columns-order-stable.test.yaml
  fixtures/               可选：输入文件 / 复用样例（仅在多个 case 共用时使用）
  reports/                本地报告（可选，gitignored）
```

> **范围说明**：`artifact_rules/`、`permission_cases/`、`tdc_cases/` 等更细的约束规则**不放在 test/ 下**，它们是 **Agent 项目的常规组成部分**，分散在：
>
> - 产物规则：`agent.yaml` 的 `outputs:` 段 / `skills/SKILL.md` 的 `validates:` 段
> - 权限策略：`trismind/policy.yaml`（项目级 default + per-tool overrides）
> - TDC 约束：`.trismind/tdc.yaml`（项目级 DoD / 角色约束 / 事实一致性 / 红线）
>
> `test/` 只放**用例**：给定输入 + 期望行为/产物。

每个 `<name>.test.yaml` 至少声明：

```yaml
id: basic-ai-coding-assistants
description: Generate a comparison table for Cursor, Copilot, and Claude Code.

prompt: |                       # 必填：本次 run 的 prompt 模板
  Create a market research comparison table for {{industry}}.
  Compare {{competitors}} across {{dimensions}}.

variables:                      # 可选：填充 prompt 占位符，同一模板可跑多组关键词
  industry: AI coding assistants
  competitors: Cursor, GitHub Copilot, Claude Code
  dimensions: positioning, core features, pricing, differentiation, official URL

fixture:                        # 可选：引用 fixtures/ 下的输入文件
  workspace: empty
```

### 14.2 命令

```text
/test                       # 全量运行 test/
/test --failed              # 仅运行上次失败或新增的用例
/test --case <id>           # 运行单个用例
/test new [name]            # 创建测试骨架并进入 Editor
```

参数说明：
- `--failed`：日常修复最常用，只跑失败和新增用例。
- `--case <id>`：精确定位单个测试，`id` 来自 `test/<id>.test.yaml`。
- `new [name]`：创建一个只包含输入与变量的测试骨架并进入 `Editor ▸`；不手写 `assertions`，输出断言由测试运行器和 generated contract 解析。
- CI / JSON 报告留给底层执行器，不作为交互主命令展示；需要时由 `/submit` 预检内部调用。

### 14.3 交互输出

```text
market-research-agent ▸ /test

Running 14 cases from test/

  ✓ research_report_basic               12ms
  ✓ permission_web_research             18ms
  ✗ citation_coverage                   41ms
    └─ output/report.md has 2 claims without citation
       rule: test/artifact_rules/research_report.toml#citation_coverage
       trace: .trismind/runs/test_20260531_005/

Summary  12 passed   1 failed   1 skipped   2.3s

Suggested:
  /test --failed                              rerun failed only
  /edit skills/SKILL.md    手动修复
  /edit test/citation_coverage.test.yaml   编辑用例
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
market-research-agent ▸ /submit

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
market-research-agent ▸ /update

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

命令含义：

- `/review`：查看当前项目最近一次 `/submit` 的审核状态。它不会重新提交，也不会修改本地文件，只读取本地提交记录和服务端审核状态。
- `/review <submission_id>`：查看指定提交的审核状态。用于同一项目有多次提交时回看历史审核结果，例如 `sub_20260531_001`。
- `/review --watch`：进入审核状态监听。DevKit 定期刷新最近一次提交的状态；当状态从 `queued` 变为 `in_review`、`changes_requested`、`approved` 或 `rejected` 时触发通知/响铃。它只监听状态，不自动修复和重提。
- `/review --history`：列出当前项目所有提交记录，包括 submission id、版本号、提交时间、备注和最终/当前审核状态。用于选择后续 `/review <submission_id>`。

Review 与 Submit 的职责边界：

- `/submit` 负责预检、打包、上传、创建新的 submission。
- `/review` 负责查看已存在 submission 的审核结果和修改建议。
- 审核反馈中的 blocker/minor 不会自动改文件；开发者按 Suggested 命令进入 `/edit`、`/test --failed`、`/diff --since=submit`、再次 `/submit`。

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

MCP (Model Context Protocol) 工具通过 `/tool mcp` 页面管理，与自定义工具保持一致的交互体验。主流程是输入 `/tool mcp` 打开 MCP Control Page，再在页面内选择 `add/list/status/show/edit/auth/schema/logs/reload/remove`。开发者可编辑配置写在 `tools/mcp/<server>.yaml`；`trismind/generated/mcp/<server>.yaml` 只由 `/sync mcp` 生成，不作为手工编辑入口。

### 17.1 命令

```text
/tool mcp                 打开 MCP Control Page
/tool mcp list
/tool mcp status
/tool mcp add
/tool mcp remove <name>
/tool mcp show <name>
/tool mcp edit <name>
/tool mcp auth <name>
/tool mcp test <name>
/tool mcp schema <name> <tool>
/tool mcp logs <name>
/tool mcp reload <name>
```

**命令归并说明**：
- 所有 MCP 相关操作统一使用 `/tool mcp` 页面入口
- 与 `/tool list`、`/tool validate` 等自定义工具命令保持一致的命令风格
- MCP 和自定义工具的鉴权流程统一（见 §17.3）

### 17.2 添加流程

`/tool mcp add` 的作用是把一个 MCP server 注册为当前 Agent 项目里的**工具提供方**。它不是“直接调用某个 MCP 工具”的命令，而是完成接入前的四件关键工作：

1. 确认 MCP server 来源：远端 streamable HTTP endpoint，或本地 stdio command；legacy SSE 只用于兼容导入并提示迁移到 HTTP。
2. 生成可编辑的 `tools/mcp/<server>.yaml`，记录 transport、auth、tool allowlist、capability、HTTP methods、超时与脱敏设置。
3. 开发者通过 `edit <name>` 调整哪些 MCP tool 可以暴露给 Agent 项目；未写入配置的 tool 即使 server 暴露也不可被 Agent 调用。
4. 需要时引导 `/tool mcp auth <name>` 绑定 connection，再通过 `/sync mcp` 生成 `trismind/generated/mcp/<server>.yaml`。

这个命令的重要性在于：MCP server 往往一次暴露很多外部能力，里面可能包含写入、删除、发布、费用或隐私风险操作。`/tool mcp add` 用“接入来源 → 编辑 allowlist/权限配置 → 鉴权 → /sync 合成 generated”的流程把外部能力纳入 DevKit 的审计、权限和提交前校验，而不是默认把整个 MCP server 交给 Agent 使用。

边界也要明确：`/tool mcp add` 只负责 server 装配和可编辑配置，不授予运行时权限。某个 MCP tool 是 `auto_permissions`、`user_confirm` 还是 `deny`，由 `tools/mcp/<server>.yaml`、`trismind/policy.yaml` 和平台策略合成的 `effective_policy` 决定。

`/tool mcp add` 支持两种主来源和一种兼容来源：

```text
market-research-agent ▸ /tool mcp add

> ● Remote streamable HTTP       (recommended)
  ○ Local stdio command          (local executable server)
  ○ Cancel
```

选定来源后写入可编辑配置。以 GitHub MCP 为例：

```text
Selected: Remote streamable HTTP
URL ▸ https://mcp.github.example.com/mcp

[10:11:02] ✓ mcp.config.created   github
            transport   streamable_http
            config      tools/mcp/github.yaml
            next        edit github | auth github | /sync mcp

tools/mcp/github.yaml
  tools:
    github.search_repos:
      capabilities: [web.read]
      control: auto_permissions
      methods: [GET]
    github.create_issue:
      capabilities: [ticket.create]
      control: user_confirm
      methods: [POST]
```

配置创建后询问是否立即鉴权：

```text
[10:11:08] ✓ mcp.installed   github
            config      tools/mcp/github.yaml
            未鉴权。

> ● Bind auth now (/tool mcp auth github)
  ○ Skip auth, add disabled
  ○ Cancel
```

- 本地 stdio server 校验可执行文件来源 / 版本 / hash，并声明 command、args、cwd、环境变量白名单与 stdout/stderr 脱敏（V2 Token Passthrough 约束）。
- HTTP/SSE 远端断连展示 reconnecting/failed/retry；stdio 失败后不自动重启，只提示检查 command/env/cwd。
- `/tool mcp reload <name>` 只重新初始化连接，不升级 server 包，也不管理外部服务生命周期；generated schema 更新通过 `/sync mcp` 完成。
- `tools/mcp/<server>.yaml` 之外的 tool 即使 server 暴露也不可调用。
- **工具权限策略映射**：根据 tool 的 capability 自动映射到三级策略（auto_permissions / user_confirm / deny），显示在选择列表中供开发者参考；最终控制策略落在 `policy.yaml` / `effective_policy`。

### 17.3 鉴权

```text
market-research-agent ▸ /tool mcp auth github

▸ Opening browser to https://auth.example.com/connect/github.default
▸ Required scopes: issues:read, issues:write
▸ Waiting...

✓ github.default bound
  Scopes: issues:read, issues:write
  Stored in: macOS Keychain
```

**统一鉴权流程**：
- MCP、HTTP Tool、Custom Tool 使用同一套 connection/auth 引用语义。
- MCP remote HTTP：generated `mcp/<server>.yaml` 写 `auth.connection_ref`、`auth.token_env`、`auth.env_http_headers` 等引用，不写明文 token。
- HTTP Tool：`tool.yaml` 写 `http.auth.env` 或平台 connection reference。
- Custom Tool：从源码/CLI 元数据声明需要的 env allowlist 或 connection reference。
- 鉴权凭据存储在系统密钥链或平台 vault 中，运行时由 DevKit 注入；是否允许执行仍由 `trismind/policy.yaml` 与 `effective_policy` 决定。

### 17.4 运行期记录

run 中 MCP 调用在 Waterfall 里以 `mcp_call` OP 出现，section 包含：name / capability / control / decision / input / output / side effects / trace_ref。

---

## 18. 搜索

### 18.1 命令

`/search` 是项目层命令，不在 `devkit ▸` 项目外作用域展示。项目外只能用 `/open` 进入项目后再搜索项目内 session / trace / artifact。

```text
market-research-agent ▸ /search <keyword>
market-research-agent ▸ /search session:sess_042
market-research-agent ▸ /search trace:error
market-research-agent ▸ /search artifact:report.md
market-research-agent ▸ /search tag:permission
```

### 18.2 NORMAL 模式 `/`

NORMAL 模式下 `/keyword` 仅在当前 Stream 内增量搜索，`n`/`N` 跳转。`Enter` 进入命中项详情。这与 INSERT 模式下的项目层 `/search` 命令分开：前者是当前 Waterfall 内查找，后者是项目内 session / trace / artifact 搜索。

### 18.3 结果展示

```text
Search: market

Agents
  ● market-research-agent   local   updated 2h ago        Enter open
  ● market-summary-agent    local   updated yesterday     Enter open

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

中断后 session 不丢。CLI 启动参数仍可恢复；TUI 项目层统一通过 `/run` setup 选择已有 session：

```text
trismind --resume                # 恢复最近一个
/run                              # 在 TUI 内打开 session picker
/run --session sess_042           # 显式选择 session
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

本章只列当前作用域应展示的命令。实现补全、`/help` 和页面菜单时，必须按 §23 / §24 过滤；`devkit ▸` 下不能展示项目、资源、workspace、knowledge 或 run 命令。

### 20.1 DevKit 层命令（项目外，`devkit ▸`）

```text
/new                                      新建本地 Agent 项目
/open                                     打开最近本地项目或指定目录
/delete <project>                        删除本地项目或 missing registry 记录
/login   /logout                         账号
/theme                                   主题偏好
/status                                  当前 DevKit 状态摘要
/version                                 DevKit 版本
/upgrade                                 检查更新
/help   ?                                帮助
/exit   /quit                            退出 DevKit
```

项目外禁止展示：`/approve`、`/config`、`/clear`、`/normal`、`/error`、`/skill`、`/tool`、`/prompt`、`/run`、`/submit`、`/doctor`、`/workspace`、`/knowledge`、`/policy`、`/sync`、`/build`、`/test`。离线没有独立查询命令，只通过 Topbar 和 `network.error` 表达。

### 20.2 项目层命令（已打开项目，`<project_name> ▸`）

```text
/init                                    初始化缺失源文件
/validate                                项目诊断，只检查不写盘
/edit <alias|path>                       编辑项目源文件
/edit metadata                           metadata.yaml
/edit config                             trismind/config.yaml
/edit policy                             trismind/policy.yaml
/config get|set env.<NAME>              项目环境变量引用
/config                                  项目默认配置
/sync   /sync <agent|tool|mcp|knowledge> 同步 generated config
/build                                   构建并刷新 generated config
/knowledge                               Knowledge Control Page
/skill                                   Skill Control Page
/tool                                    Tool Control Page
/tool mcp                                MCP Control Page
/prompt                                  Prompt Control Page
/policy                                  权限策略查看/校验/解释
/workspace                               Workspace Control Page
/session                                 Session List / show / delete
/test                                    测试
/run                                     启动新 run/session，进入 run:<session_id> ▸
/submit   /submit --bump   /submit --version
/review   /review <id>   /review --watch
/exit                                    关闭当前项目，回到 devkit ▸
```

项目层只展示进入 Run 前的项目命令：`/init`、`/validate`、`/edit`、`/config`、`/tool`、`/tool mcp`、`/skill`、`/prompt`、`/knowledge`、`/policy`、`/sync`、`/build`、`/test`、`/exit`、`/submit`、`/review`、`/workspace`、`/session`、`/run`。项目层不展示 session 内控制命令：`/approve`、`/reject`、`/approval`、`/plan`、`/step`、`/from`、`/plan-*`、`/artifacts`。`/doctor` 合并到 `/validate`；`/env` 合并到 `/config get|set env.<NAME>`；`/diff`、`/resume`、`/ide`、`/status` 不属于项目层主命令。

### 20.3 页面命令

```text
Knowledge ▸ list/add/edit/remove/validate/preview/reindex/back
Workspace ▸ list/show/init/switch/mode/delete/prune-missing/snapshot/revert/diff/back
Skill ▸ new/import/list/edit/validate/remove/back
Tool ▸ new/import/list/edit/validate/test/remove/mcp/back
MCP ▸ add/list/status/show/edit/auth/schema/logs/reload/remove/back
Prompt ▸ list/init system/edit system/render-preview system/validate system/remove system/back
```

快捷路径仍可用，但不作为主流程展示：

```text
/prompt init system
/prompt edit system
/knowledge add <path>
/knowledge edit <name>
/workspace
/workspace prune-missing
/skill new <name>
/tool new <name>
/tool import <path|registry-coordinate>
/tool mcp
/tool mcp auth <name>
```

### 20.4 Run INSERT 层命令（`run:<session_id> ▸`）

```text
普通文本                                  追加为下一轮 prompt
/help                                     只展示 Run 层命令
/mode                                     进入 Mode ▸，选择 plan_control 与 approval behavior
/artifacts                                列出当前 run 产物
/diff                                     当前 run 文件 diff
/exit                                     结束/中断当前 run，回到项目层
```

Run 层的 `/help` 只展示本小节 Run 命令。Run 层不展示、不补全、也不执行其他项目层和全局层命令，包括：`/login`、`/logout`、`/version`、`/upgrade`、`/resume`、`/submit`、`/review`、`/build`、`/test`、`/edit`、`/doctor`、`/skill`、`/tool`、`/prompt`、`/workspace`、`/knowledge`、`/policy`、`/sync`。

Run 层也不把模型发起的等待动作设计成 slash 命令：没有 `/approve`、`/reject`、`/approval`；命中 `approval.required` 后进入 `Approval ▸` picker，由开发者选择 `Allow once`、`Allow this host/tool for current session`、`Deny` 或 `Details`。计划控制不使用 `/plan`、`/step`、`/from`、`/plan-edit`、`/plan-add`、`/plan-del`、`/plan-move`；editable 模式下的计划调整在计划审阅块里用 NORMAL 键位和内置 Editor 完成。开发者需要先 `/exit` 回到项目层，再执行项目层命令。

### 20.5 NORMAL 模式键位与 ex 命令

NORMAL 模式不解析 DevKit slash 命令，`/pattern` 是 Waterfall 搜索。

```text
j/k                     上下移动
Enter / o               展开当前 OP
c                       折叠当前 OP
E / W                   下一个错误 / 警告
T                       打开当前 OP trace_ref
/pattern                搜索当前 Stream
n / N                   下/上一个匹配
:write <path>           导出当前 trace
:diff                   打开本次 run 的文件 diff
:open-trace             等价 T 键
:next-error             等价 E 键
:q                      回到 INSERT
Esc                     回 INSERT
```

## 21. 错误模板（统一）

所有错误必须三段式，细节不必过度分类，但必须足够覆盖常见使用失败：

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
  /login
  retry /submit after network recovers
```

## 22. 关键约束（实施时勿违反）

1. **§23 是主规范**：命令细节、文件编辑规则、资产影响、成功/失败输出均以 §23 对应例程为准。
2. **任何输出都要给 next-step**：错误、警告、完成提示都要附 `Suggested:`、`fix` 或 `next`。
3. **DevKit 不写业务内容**：`metadata.yaml`、`trismind/config.yaml`、`trismind/policy.yaml` 由 `/edit` 修改；skill / tool / `prompts/system.md` / knowledge config 由对应页面 `edit` 修改。
4. **generated 不可手改**：`trismind/generated/*` 只由 `/sync` 或 `/build` 写入。
5. **`/` 与 `:` 严格分工**：`/` 是 INSERT slash 命令，`:` 是 NORMAL ex 命令。
6. **token / secret / 鉴权 URL 不打印**；Waterfall 中以 `<redacted>` 显示。
7. **离线状态自动输出**：不提供离线查询命令；Topbar 和 `network.error` 说明暂停命令。
8. **session 永不丢**：中断恢复由 Run/session 体系处理；项目层不展示 `/resume` 主命令。

---

## 附录 A：Run Statusbar 字段含义

以下字段只在 Run scope 的固定底部区域出现；项目外、项目层和对象页面仅显示固定 Inputbar。

```text
-- INSERT --   market-research / sess_042   ws_008:v   ctx 41%   $0.12
└─ 编辑模式  └─ 项目 / session            └─ workspace + mode  └─ 上下文 └─ 本 session 累计
```

附录 B：键位 cheat-sheet（NORMAL 模式 `?` 查看）

```text
移动      j/k      上下                     gg/G  顶/底
          滚轮/触控板  按行滚动              PageUp/PageDown  按 Stream 视口翻页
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

## 23. 典型开发者旅程：从零创建并跑通 market-research-agent

> 本节是 v0.4.1 的主规范。前文章节只保留心智模型、界面和概念索引；凡涉及“命令怎么用、参数是什么、写哪些文件、成功/失败如何输出、如何恢复”的细节，以本节为准。
>
> 主线固定为：启动/登录 → 新建项目 → 编辑 metadata/project/prompt/knowledge/policy → Skill → Tool → MCP → Workspace → Sync/Build/Doctor → Resume/Run → Test → Submit/Review → 网络中断/恢复 → 收尾。示例项目始终是 `market-research-agent`。

### 23.1 例程总规则、资产边界与输出格式

**作用域规则**

```text
devkit ▸                  项目外，只做项目入口、账号、版本、更新、帮助和退出
market-research-agent ▸   项目层，编辑源文件、资源页、构建、测试、提交、恢复 session
Prompt ▸                  Prompt 页面，只管理 prompts/system.md
Knowledge ▸               Knowledge 页面，只管理 knowledge/ 文件、目录、retrieval 配置和索引
Skill ▸                   Skill 页面，只管理 skills/<name>/SKILL.md
Tool ▸                    Tool 页面，只管理 tools/<name>/ 源码；generated tool.yaml 只读
MCP ▸                     MCP 页面，只管理 tools/mcp/*.yaml；generated/mcp/*.yaml 只读
Workspace ▸               Workspace 页面，只管理本地 workspace registry、挂载和 snapshot
run:sess_001 ▸            run/session 内，只做审批、计划控制、artifact/diff/end
-- NORMAL --              Waterfall 浏览层，/pattern 是搜索，不是 DevKit slash 命令
Editor ▸                  DevKit 内置终端编辑器，保存退出后先校验，再回到进入前作用域
```

**资产边界**

| 资产 | 谁能改 | 编辑入口 | 规则 |
|---|---|---|---|
| `metadata.yaml` | 开发者 | 项目层 `/edit metadata` | 只放项目身份、展示名、描述、assembly 指针；不放运行状态 |
| `trismind/config.yaml` | 开发者 | 项目层 `/edit config`、`/config set` | 只放变量、默认模型、运行默认值和 env 引用；不放 secret 明文 |
| `trismind/policy.yaml` | 开发者 | 项目层 `/edit policy` 或 `/policy edit` | 声明能力权限、网络 allowlist/denylist、MCP 配置引用；generated effective policy 不手改 |
| `prompts/system.md` | 开发者 | `Prompt ▸ edit system` | 只编辑 L5 Agent system；L1-L4 平台层、L6 Skill、L7 Tool 由系统合成 |
| `knowledge/*.md`、`knowledge/<name>/` | 开发者 | `Knowledge ▸ add/edit` | 知识源可以是单文件或目录；目录可包含独立 retrieval/index 配置 |
| `knowledge/retrieval.yaml`、`knowledge/<name>/retrieval.yaml` | 开发者 | `Knowledge ▸ edit <path>` 或项目层 `/edit <path>` | 项目默认或目录级知识检索参数；不放全局 run/model/env 配置 |
| `skills/<name>/SKILL.md` | 开发者 | `Skill ▸ new/edit/import` | frontmatter + Markdown；DevKit 只生成骨架，不写业务策略 |
| `tools/<name>/tool.py`、`tools/<name>/README.md` | 开发者 | `Tool ▸ new/edit/import` | 工具源码和说明；schema/contract 由源码、docstring 和 `@tool` 生成 |
| `trismind/generated/tools/<name>/tool.yaml` | DevKit | `/sync tool` 或 `/sync` | 只读 generated tool contract；开发者通过 `Tool ▸ edit <name>` 修改源码后重新生成 |
| `tools/mcp/*.yaml` | 开发者 | `MCP ▸ edit <name>` 或 `/edit tools/mcp/<name>.yaml` | MCP 开发者配置；`trismind/generated/mcp/*` 只用于审阅 |
| `trismind/generated/*` | DevKit | `/sync`、`/build` | 只读 generated；任何手改在下次 sync/build 被覆盖 |
| `workspace registry` | DevKit | `Workspace ▸ ...` | 管理本地路径、mode、current、snapshot；不上传云端 |
| `test/*.test.yaml` | 开发者 | `Editor ▸` 或 `/test new` | 使用 name/prompt/variables；不再使用旧 `test/cases/` 结构 |

**统一 demo 设定**

§23 所有命令示例都围绕同一个 market research demo，不再在不同命令里切换任务：
- 研究对象：`AI coding assistants`。
- 竞品：`Cursor`、`GitHub Copilot`、`Claude Code`、`Windsurf`。
- 运行区：`US`。
- 产物：`reports/ai-coding-assistants.md`、`data/pricing.csv`、`evidence/sources.jsonl`。
- 关键变量：`default_market`、`default_region`、`default_competitors`、`report_language`、`output_format`、`citation_required`、`pricing_currency`。

例程完成后的项目结构：

```text
market-research-agent/
├── metadata.yaml
├── trismind/
│   ├── config.yaml
│   ├── policy.yaml
│   └── generated/
│       ├── agent.yaml
│       ├── effective_policy.yaml
│       ├── mcp/github.yaml
│       └── tools/market_research_exporter/tool.yaml  # full path: trismind/generated/tools/market_research_exporter/tool.yaml
├── prompts/system.md
├── knowledge/
│   ├── retrieval.yaml
│   ├── pricing-notes.md
│   └── vendor-notes/
│       ├── index.yaml
│       ├── retrieval.yaml
│       ├── cursor.md
│       ├── github-copilot.md
│       ├── claude-code.md
│       └── windsurf.md
├── skills/research_planner/SKILL.md
├── tools/
│   ├── market_research_exporter/
│   │   ├── tool.py
│   │   └── README.md
│   └── mcp/github.yaml
├── workspace/
│   ├── input/
│   ├── output/
│   └── temp/
└── test/
    ├── basic-ai-coding-assistants.test.yaml
    ├── empty-competitors-should-error.test.yaml
    ├── csv-columns-order-stable.test.yaml
    ├── citation-required.test.yaml
    ├── tool-permission-denied-fallback.test.yaml
    └── knowledge-directory-indexing.test.yaml
```

**输出格式**

每个命令输出必须包含：事件名、输入、关键字段、资产影响、下一步。失败输出不需要拆成几十类，但必须覆盖开发者常遇到的错误：参数缺失、文件非法、校验失败、鉴权/网络失败、当前状态不允许。

```text
[10:00:00] ✓ command.ok
            input      command or selected option
            field      value
            updated    path/to/file
            output     artifact or generated path
            next       /next-command
```

```text
[10:00:00] ✗ command.failed
            reason     concise cause
            detail     actionable context
            fix        exact command or edit location
```

### 23.2 启动、账号、项目入口：`devkit ▸`

**目标**：从项目外进入一个新的本地 Agent 项目；此处不能展示项目内命令。

**菜单**

```text
/new
/open [project|path]
/delete project <project>
/workspace list|init|show|switch|edit|delete|prune-missing|snapshot|revert|diff
/login
/logout
/version
/upgrade devkit|agent-core
/help
/exit
```

**成功：启动与登录**

```text
$ trismind
TrisMind DevKit v0.5.1   Not signed in · Online

devkit ▸ /login
[10:00:12] ✓ login.start
            input      /login
            url        http://localhost:53127/login?state=<redacted>
            note       one login flow; no browser/token mode argument

[10:00:31] ✓ login.success
            account    alice@example.com
            next       /new
```

**版本、更新、帮助与退出**

```text
devkit ▸ /version
[10:00:40] ✓ version
            DevKit     0.5.1
            Agent Core 0.8.4

devkit ▸ /upgrade devkit
[10:00:45] ✓ upgrade.check
            target     DevKit
            current    0.5.1
            latest     0.5.2

[10:00:50] ▸ upgrade.download
            target     DevKit
            progress   [######--------------] 32%
            received   8.1 MB / 25.4 MB

[10:01:05] ▸ upgrade.install
            target     DevKit
            status     replacing local CLI binary

[10:01:12] ✓ upgrade.completed
            target     DevKit
            version    0.5.2
            restart    required

devkit ▸ /upgrade agent-core
[10:01:20] ✓ upgrade.check
            target     Agent Core
            current    0.8.4
            latest     0.8.4
            result     up_to_date

devkit ▸ /upgrade agent-core
[10:01:30] ✗ upgrade.failed
            target     Agent Core
            reason     NETWORK_OFFLINE during download
            progress   [#########-----------] 48%
            kept       current version 0.8.4
            retry      /upgrade agent-core

devkit ▸ /help
TrisMind DevKit Help · devkit scope

Command                         Usage                                      Description
────────────────────────────────────────────────────────────────────────────────────────
/new                            /new                                      Create local Agent project through wizard
/open                           /open [project|path]                       Open recent project or path
/delete                         /delete project <project>                  Remove project from recent/current context
/workspace                      /workspace list|init|show|switch|...       Manage workspace records
/login                          /login                                    Sign in to developer account
/logout                         /logout                                    Clear local account session
/version                        /version                                   Show DevKit and Agent Core versions
/upgrade                        /upgrade devkit|agent-core                 Check and install updates
/help                           /help                                      Show commands for current scope
/exit                           /exit                                      Exit DevKit

Examples:
  /new
  /open market-research-agent-demo
  /delete project market-research-agent-demo
  /workspace init versioned
  /upgrade devkit

Run /help inside a project to see project commands.

devkit ▸ /exit
Confirm exit?
  Yes, exit DevKit
  No, stay here

devkit ▸ /exit cancel
[10:01:48] ✓ exit.cancelled
            scope      devkit

devkit ▸ /exit confirm
[10:01:55] ✓ devkit.exit
            saved      recent projects and session registry
            goodbye    true
```

**成功：新建项目并写入 Full 资产**

`/new` 先选择模板。进入 template picker 后，下层交互接管 `↑↓/j/k/Enter/Esc`；外层 `devkit ▸` 不再把这些按键当作命令历史或文本输入：

```text
devkit ▸ /new
New Agent project

Project name ▸
  market-research-agent-demo

Template picker

  ○ Minimal  metadata.yaml + trismind/ + test/ + workspace/
  ● Full     + skills/ tools/ prompts/ knowledge/
  ○ Empty    metadata.yaml + trismind/

Keys: ↑↓/j/k select · Enter confirm · Esc cancel · type minimal/full/empty

New project ▸ Enter
template selected  Full

-- INSERT --   New project wizard
New project picker: ↑↓/j/k select · Enter confirm · Esc cancel

Project path ▸
  ./market-research-agent-demo

[10:02:00] ✓ project.created
            input      /new
            project    market-research-agent-demo
            template   full
            path       ./market-research-agent-demo
            wrote      metadata.yaml
            wrote      trismind/config.yaml
            wrote      trismind/policy.yaml
            wrote      knowledge/retrieval.yaml
            wrote      knowledge/pricing-notes.md
            created    knowledge/vendor-notes/
            wrote      prompts/system.md
            wrote      skills/research_planner/SKILL.md
            wrote      tools/market_research_exporter/tool.py
            wrote      tools/market_research_exporter/README.md
            wrote      tools/mcp/github.yaml
            created    knowledge/
            created    skills/
            created    tools/
            created    test/
            created    workspace/
            created    trismind/generated/

Open project now? y/n

Open project now ▸ n
[10:02:05] ✓ project.ready
            project    market-research-agent-demo
            opened     false
            next       /open market-research-agent-demo

devkit ▸ _

devkit ▸ /open market-research-agent-demo
[10:02:12] ✓ project.opened
            project    market-research-agent-demo
            path       ./market-research-agent-demo
            next       /validate

market-research-agent-demo ▸ _
```

如果输入路径非空，`/new` 不会直接失败，而是只询问是否继续覆盖 DevKit 模板文件；回答 `n` 后回到路径输入，直到路径为空或开发者回答 `y`：

```text
Project path ▸
  ./market-research-agent-demo

[10:02:00] ⚠ new.path.not_empty
            path      ./market-research-agent-demo
            effect    DevKit files may be overwritten; unrelated files are kept

Overwrite DevKit files in this path? y/n

Overwrite ▸ n
Project path ▸
  Enter another empty project path.

Project path ▸ ./market-research-agent-demo-v2
```

`/new` 选择 Full 模板后写入的示例资产：

```yaml
# metadata.yaml
# Developer-editable Agent metadata.
#
# 这个文件只保留开发者最常编辑的 Agent 产品描述。
# 组件挂载、Prompt、知识源、Skill、Tool、运行默认值、治理入口和测试索引
# 都放在 `trismind/generated/agent.yaml`，并只能由 DevKit CLI/UI 生成或同步。

# 配置 schema 版本。DevKit 用它识别这是 Agent metadata 文件。
schema_version: agent.trismind.dev/v0.4

# metadata 是面向开发者和展示层的最小产品身份信息。
# 不放 version：版本在提交/发布时通过版本选项生成或 bump。
# 不放 repository：源码来源由工作区/Git 或平台识别。
# 不放 tags/categories：分类和标签在开发者 SaaS 上架页面维护。
metadata:
  # 稳定项目 ID，用于 `/open market-research-agent-demo`、本地索引和运行记录。
  name: market-research-agent-demo
  # 面向人的展示名称。
  display_name: Market Research Agent Demo
  # 一句话说明这个 demo 的用途。
  description: 输入行业与竞品，产出带来源约束的 Markdown 竞品对照表。
  # 更完整的产品说明，不承担运行配置职责。
  long_description: >
    A DevKit demo Agent that turns an industry and competitor list into a cited
    Markdown comparison table, evidence log, metadata summary, and short brief.
  # 维护者或团队标识。
  owner: demo-team
  # 代码/模板许可。
  license: MIT
  # 可选主页。不是源码仓库地址。
  homepage: https://agent-store.local/agents/market-research-agent-demo

# Agent 组件和运行装配入口。
# 它本质上属于 Agent 内容，但由 CLI/UI 管理，不在主清单里展开。
assembly: trismind/generated/agent.yaml

```

```yaml
# trismind/config.yaml
variables:
  author_name: "Alice"
  default_market: "AI coding assistants"
  default_region: "US"
  default_competitors:
    - Cursor
    - GitHub Copilot
    - Claude Code
    - Windsurf
  report_language: "en"
  output_format: "markdown_table_csv_evidence"
  citation_required: true
  pricing_currency: "USD"
model:
  default: gpt-5-mini
run:
  default_plan_control: none
  default_workspace_mode: versioned
  default_capability_tier: advanced
  limits:
    max_duration: 30m
    max_tool_calls: 50
env:
  GITHUB_TOKEN: ${local_secure_store:GITHUB_TOKEN}
  BING_API_KEY: ${local_secure_store:BING_API_KEY}
```

```yaml
# trismind/policy.yaml
# Agent permission policy.
#
# 这个文件支持开发者手动编辑。它只描述 Agent 的能力权限和网络访问策略：
# - 不做工具级权限字段：工具是否启用由 `trismind/generated/agent.yaml -> tools` 决定。
# - 不做 workspace 路径控制：workspace 读写边界由每次挂载 workspace 时的属性决定。
# - 不做 approval UI 字段定义：确认弹窗展示内容由平台统一生成。
#
# 权限值说明：
# - auto_permissions：交给平台根据工具、能力、参数、账号策略和运行上下文自动判定为 allow/user_confirm/deny。
# - allow：明确允许。
# - user_confirm：执行前需要用户确认。
# - deny：明确拒绝。
# - 最终权限由平台根据能力权限、网络策略和运行上下文综合判定。
# policy schema 版本。
version: 1

# 未命中显式能力规则时的默认策略。
default: auto_permissions

# capability_permissions 控制抽象能力权限。
# 能力权限是稳定语义，不绑定具体工具名称。
capability_permissions:
  # Agent 行为类。
  agent.plan: auto_permissions
  agent.ask: auto_permissions

  # 用户交互类。
  user.ask: allow
  user.confirm: user_confirm

  # 已挂载知识库检索。
  knowledge.read: allow

  workspace.read: auto_permissions
  workspace.write: auto_permissions
  workspace.delete: deny

  # 外部公开网页读取。
  web.read: auto_permissions

  # 本地执行默认拒绝，避免市场研究 demo 通过 shell 做不透明操作。
  sandbox.execute: deny

  # 外部发布/业务对象变更。
  ticket.create: user_confirm
  ticket.update: user_confirm
  ticket.close: user_confirm
  content.publish: user_confirm
  message.send: user_confirm
  external.create: user_confirm
  external.update: user_confirm
  external.delete: deny

  # 数据、凭据、身份、支付等高风险能力。
  data.export: user_confirm
  data.import: user_confirm
  secret.use: deny
  identity.act_as_user: deny
  order.create: deny
  order.update: deny
  order.cancel: deny
  payment.pay: deny
  payment.refund: deny
  payment.subscribe: deny

# network 控制外部网络访问。
# 匹配顺序建议：deny_hosts/allow_hosts 与 per_capability 的名单先按并集合成，
# 再叠加每个 host 的 HTTP method 规则，最后受平台/企业上限约束。
network:
  # 没有命中白名单或能力规则时交给平台自动判定。
  default: auto_permissions

  # 全局黑名单。命中后直接拒绝。
  deny_hosts:
    - 169.254.169.254
    - localhost
    - 127.0.0.1
    - 0.0.0.0

  # 全局白名单。只用于这个 demo 明确需要访问的公开来源。
  allow_hosts:
    - api.bing.microsoft.com
    - www.googleapis.com
    - cursor.com
    - github.com
    - docs.github.com
    - anthropic.com
    - windsurf.com

  # HTTP 方法控制。default 是未命中 host 细则时的默认控制方法；
  # hosts.<host> 是每个 URL/host 的细粒度覆盖，两者叠加不冲突。
  methods:
    default:
      GET: allow
      HEAD: allow
      POST: deny
      PUT: deny
      PATCH: deny
      DELETE: deny
    hosts:
      cursor.com:
        GET: allow
        HEAD: allow
        POST: deny
      github.com:
        GET: allow
        HEAD: allow
        POST: user_confirm
      docs.github.com:
        GET: allow
        HEAD: allow
        POST: deny
      anthropic.com:
        GET: allow
        HEAD: allow
        POST: deny
      windsurf.com:
        GET: allow
        HEAD: allow
        POST: deny
      api.bing.microsoft.com:
        GET: allow
        HEAD: allow
        POST: deny

  # 每个 host 也可以声明控制策略和允许能力。method 决策看 methods.hosts；
  # host control/capability 再与 capability_permissions、MCP 配置和平台上限叠加。
  host_controls:
    cursor.com:
      control: auto_permissions
      allow_capabilities: [web.read]
    github.com:
      control: user_confirm
      allow_capabilities: [web.read, ticket.create]
    docs.github.com:
      control: auto_permissions
      allow_capabilities: [web.read]
    anthropic.com:
      control: auto_permissions
      allow_capabilities: [web.read]
    windsurf.com:
      control: auto_permissions
      allow_capabilities: [web.read]

  # 按能力进一步约束网络行为。
  # 每个能力的 allow_hosts / deny_hosts 与全局名单取并集，命中 deny 后优先拒绝。
  per_capability:
    web.read:
      control: auto_permissions
      allow_hosts:
        - api.bing.microsoft.com
        - www.googleapis.com
        - cursor.com
        - github.com
        - anthropic.com
      deny_hosts:
        - 169.254.169.254
        - localhost
        - 127.0.0.1
    content.publish:
      control: user_confirm
      allow_hosts:
        - github.com
      deny_hosts:
        - localhost

    ticket.create:
      control: user_confirm
      allow_hosts:
        - github.com
      deny_hosts:
        - 169.254.169.254

# MCP server 的 tool 暴露边界和 tool 级权限在各自 MCP 配置文件里声明。
# policy.yaml 只引用这些配置文件，/sync 合成 effective_policy 时再统一收紧。
mcp_policy_refs:
  github: tools/mcp/github.yaml

```

```yaml
Agent.yaml 自动生成，无需修改
# GENERATED BY DevKit. DO NOT EDIT BY HAND.
# Source directories:
#   - metadata.yaml
#   - trismind/config.yaml
#   - trismind/policy.yaml
#   - prompts/system.md
#   - knowledge/
#   - knowledge/retrieval.yaml
#   - skills/*/SKILL.md
#   - tools/* source files
#   - test/*.test.yaml
# Update: run /sync or /build.

version: 1
managed_by: devkit

prompts:
  system: prompts/system.md

knowledge:
  sources:
    - knowledge/ai-coding-assistants.md
    - knowledge/pricing-notes.md
  retrieval:
    # Synced from knowledge/retrieval.yaml. Do not edit generated values here.
    top_k: 10
    score_threshold: 0.75
    retrieval_mode: hybrid
    enable_rerank: true
    rerank_top_n: 5
    use_chat_history: true
    max_chunks: 5

skills:
  - research-planner
  - table-composer
  - full-market-research-workflow

tools:
  custom:
    - source: tools/market_research_exporter/tool.py
      contract: trismind/generated/tools/market_research_exporter/tool.yaml
  mcp:
    - generated: trismind/generated/mcp/github.yaml
      source: tools/mcp/github.yaml

runtime_defaults:
  # Synced from trismind/config.yaml and run setup. Do not edit generated values here.
  plan_control: editable
  capability_tier: advanced
  max_iterations: 8
  max_tool_calls: 50

policy: trismind/policy.yaml
mcp:
  servers_dir: trismind/generated/mcp/
  servers:
    github: trismind/generated/mcp/github.yaml
effective_policy: trismind/generated/effective_policy.yaml

tests:
  - test/basic-ai-coding-assistants.test.yaml
  - test/empty-competitors-should-error.test.yaml
  - test/csv-columns-order-stable.test.yaml
  - test/citation-required.test.yaml
  - test/tool-permission-denied-fallback.test.yaml
  - test/knowledge-directory-indexing.test.yaml

```



**打开、删除、版本与更新**

```text
market-research-agent ▸ /close
[10:01:20] ✓ Closed project: market-research-agent
            Session saved.

devkit ▸ /open market-research-agent
[10:01:26] ✓ project.opened
            input      /open market-research-agent
            project    market-research-agent
            path       ./market-research-agent
            next       /validate

devkit ▸ /open
[10:01:24] ▸ project.picker
            title      Recent projects
            ● market-research-agent  ./market-research-agent  updated 2m ago
            ○ support-triage-agent   ./support-triage-agent   updated 1d ago
            keys       ↑↓ select · Enter open · Esc cancel

devkit ▸ /open ./market-research-agent
[10:01:25] ✓ project.opened
            input      /open ./market-research-agent
            project    market-research-agent
            path       ./market-research-agent
            next       /validate

devkit ▸ /open ./market-research-agent
[10:01:28] ✗ project.open.failed
            reason     path not found or missing metadata.yaml
            detail     current DevKit does not open arbitrary pages directly; use /open to enter a project first
            retry      /open <project>



devkit ▸ /delete project market-research-agent
delete.confirm  project=market-research-agent

  action   remove-recent
  path     ./market-research-agent
  effect   remove project from DevKit recent/current context
  files    not deleted

Confirm remove from recent/current context? y/n

delete.confirm ▸ y
[10:01:40] ✓ Removed project from DevKit: market-research-agent
            path: ./market-research-agent
            files not deleted

devkit ▸ /delete project market-research-agent
[10:01:45] ✗ delete.project.not_found
            reason     project=market-research-agent is not in DevKit recent/current context
            retry      /delete

devkit ▸ /workspace list
[10:01:47] ✓ workspace.list
            scope      devkit
            empty      true
            usage      /workspace init <versioned|direct|readonly>

devkit ▸ /workspace init versioned
[10:01:50] ✓ workspace.created   ws_001
            mode      versioned
            state     local
            policy    versioned snapshots enabled

devkit ▸ /workspace snapshot ws_001
[10:01:54] ✓ workspace.snapshot
            workspace ws_001
            snapshot  snap_1720000000
            files     mocked manifest

devkit ▸ /workspace diff ws_001
[10:01:58] ▸ workspace.diff   ws_001
            workspace/output/comparison-table.md   +18 / -2
            workspace/metadata.json                 +7 / -0
```

**失败态：命令自身问题与作用域问题**

```text
devkit ▸ /login
[10:00:12] ✗ login.failed
            reason     browser auth timed out
            retry      /login
```

```text
devkit ▸ /new market-research-agent
[10:01:00] ✗ new.arg.unexpected
            reason     /new does not accept arguments
            retry      /new
```

```text
devkit ▸ /run
[10:01:50] ✗ command.unavailable
            scope      devkit
            reason     run requires an open project
            available  /new /open /delete project <project> /workspace /login /logout /version /upgrade /help /exit
            retry      /open market-research-agent-demo
```

### 23.3 项目源文件、初始化、配置与诊断：`market-research-agent ▸`

**目标**：把项目源文件补齐并明确哪些内容由开发者编辑，哪些只由 DevKit 生成。

**菜单**

```text
/init
/validate [--all|--knowledge]
/edit metadata
/edit config
/edit policy
/edit <project-relative-path>
/edit <alias|path> set <field.path> <value>
/config list|set|get <key> [value]

```

`/edit` 规则：
- 只接受项目内相对路径或 alias：`metadata`、`config`、`policy`。
- 不接受 `trismind/generated/*`，generated 文件必须通过 `/sync` 或 `/build` 刷新。
- Prompt 与 Knowledge 的主流程不走项目层 `/edit`，而是 `Prompt ▸ edit system`、`Knowledge ▸ edit <name>`。
- `/edit <alias|path>` 进入 DevKit 内置终端编辑器，不打开 VS Code；文件不存在直接报错，不自动创建。
- Editor 有 `INSERT` / `NORMAL` 两种模式：`i` 进入 INSERT；`Esc` 或 `/normal` 回 NORMAL；NORMAL 支持 `h/j/k/l`、`gg/G`、`/` 搜索、`:w` 保存、`q`/`:q` 保存+校验+退出、`:wq` 保存+校验+退出、`:q!` 放弃。
- 原型中的内置 Editor 至少支持真实修改文件：`append <text>` 在 NORMAL 模式追加一行；`i` 后输入文本按行追加；`j/k`、`gg/G`、`/pattern` 在当前文件 buffer 内导航和搜索；`q` 或 `:q` 会写入当前 buffer、只校验当前文件，校验通过后同步相关 generated 文件并退出；`:w` 只写入当前 buffer；`:q!` 放弃退出。
- `/edit <alias|path> set <field.path> <value>` 只修改结构化文件或 Markdown frontmatter 中已存在字段；字段不存在时报错。
- 保存退出后统一进入 `edit.validation` 校验页，校验通过才回到原作用域并同步相关 generated 文件；校验失败不执行 `/sync`。结构化文件校验失败只能 `reopen` 或 `discard`，不能 `save anyway`；Markdown 正文可 `save anyway`，但 frontmatter schema 错误仍必须修复。

**成功：初始化和诊断**

```text
market-research-agent ▸ /init
Template picker
  ○ Minimal   metadata.yaml + trismind/ + test/ + workspace/
  ● Full      + skills/ tools/ prompts/ knowledge/
  ○ Empty     metadata.yaml + trismind/
  keys        ↑↓/j/k select · Enter confirm · Esc cancel

[10:02:00] ✓ init.done
            input      /init
            template   full
            checked    metadata.yaml trismind/config.yaml trismind/policy.yaml prompts/system.md
            created    knowledge/retrieval.yaml knowledge/pricing-notes.md knowledge/vendor-notes/
            created    skills/research_planner/SKILL.md
            created    tools/market_research_exporter/tool.py tools/market_research_exporter/README.md
            created    test/basic-ai-coding-assistants.test.yaml
            next       /validate

market-research-agent ▸ /validate
[10:02:05] ⚠ validate.run
            metadata   ok
            config     ok
            prompt     prompts/system.md exists
            knowledge  sources empty; retrieval config ok
            generated  missing agent.yaml effective_policy.yaml
            next       /knowledge, then /sync
```

`/validate` 是项目健康检查与资源校验入口；`/doctor` 已合并到 `/validate`，不再作为项目层命令展示。`/validate --knowledge` 只显示 Knowledge 源、retrieval config、generated index 和本地索引状态，不混入 metadata、skills、tools 等全项目检查。

```text
market-research-agent ▸ /validate --knowledge
[10:02:08] ▸ validate.run  target=--knowledge

Knowledge validation

  ✓  knowledge/                exists
  ✓  markdown_sources          3 found
  ✓  retrieval_config          knowledge/retrieval.yaml
  ⚠  generated_index           missing — run /sync knowledge
  ⚠  local_index               missing — run /knowledge reindex

  Next: /knowledge validate · /knowledge reindex · /sync knowledge
```

**成功：编辑 metadata 与 config**

```text
market-research-agent ▸ /edit metadata
┌─ Editor ▸ metadata.yaml ───────────────────────────────────────┐
│ NORMAL · YAML · Schema: agent.metadata.v1                      │
│ i insert  /normal NORMAL  / search  :w save  q/:q/:wq validate │
├────────────────────────────────────────────────────────────────┤
│ schema_version: agent.trismind.dev/v0.4                        │
│ metadata:                                                      │
│   name: market-research-agent-demo                             │
│   display_name: Market Research Agent                          │
│   description: "Research AI product categories..."             │
│ assembly: trismind/generated/agent.yaml                        │
└────────────────────────────────────────────────────────────────┘

[10:02:48] ✓ edit.validation
            file       metadata.yaml
            changed    display_name description
            schema     valid
            refs       assembly path ok
            synced     trismind/generated/agent.yaml
            next       /edit config
```

```text
market-research-agent ▸ /edit config
┌─ Editor ▸ trismind/config.yaml ─────────────────────────────────┐
│ NORMAL · YAML · Schema: trismind.config.v1                     │
│ i insert  /normal NORMAL  / search  :w save  q/:q/:wq validate │
├────────────────────────────────────────────────────────────────┤
│ variables:                                                     │
│   default_market: "AI coding assistants"                       │
│   default_region: "US"                                         │
│   default_competitors: ["Cursor", "GitHub Copilot",            │
│     "Claude Code", "Windsurf"]                                 │
│   report_language: "en"                                        │
│   output_format: "markdown_table_csv_evidence"                 │
│   citation_required: true                                      │
│   pricing_currency: "USD"                                      │
│ run: { default_plan_control: none }                            │
│ env: { GITHUB_TOKEN: "${local_secure_store:GITHUB_TOKEN}" }    │
└────────────────────────────────────────────────────────────────┘

[10:03:30] ✓ edit.validation
            file       trismind/config.yaml
            changed    variables.default_market variables.default_competitors env.GITHUB_TOKEN
            schema     valid
            refs       valid
            synced     trismind/generated/agent.yaml
            next       /sync
```

结构化文件校验失败时：

```text
[10:03:32] ✗ edit.validation
            file       trismind/config.yaml
            schema     invalid
            reason     env.GITHUB_TOKEN must be a string value
            options    reopen | discard
```

**直接字段修改**

```text
market-research-agent ▸ /edit config set run.default_plan_control locked
[10:03:34] ✓ edit.field.updated
            file       trismind/config.yaml
            field      run.default_plan_control
            before     editable
            after      locked
            schema     valid

market-research-agent ▸ /edit config set run.missing_field true
[10:03:36] ✗ edit.field.not_found
            file       trismind/config.yaml
            field      run.missing_field
            reason     field does not exist; direct set never creates new fields
            retry      /edit config
```

**项目默认配置与环境变量**

```text
market-research-agent ▸ /config list
[10:03:38] ✓ config.list
            file       trismind/config.yaml
            variables  default_market default_region default_competitors report_language output_format citation_required pricing_currency
            run        default_plan_control default_workspace_mode default_capability_tier limits
            model      default
            env        GITHUB_TOKEN BING_API_KEY

market-research-agent ▸ /config set run.default_plan_control editable
[10:03:40] ✓ config.updated
            key        run.default_plan_control
            value      editable
            wrote      trismind/config.yaml

market-research-agent ▸ /config get env.GITHUB_TOKEN
[10:03:45] ✓ config.value
            key        env.GITHUB_TOKEN
            value      <redacted>

market-research-agent ▸ /config set env.GITHUB_TOKEN ${local_secure_store:GITHUB_TOKEN}
[10:03:50] ✓ config.updated
            key        env.GITHUB_TOKEN
            value      <redacted>
            wrote      trismind/config.yaml
```

`/env` 不再是项目层命令；环境变量引用统一作为 `trismind/config.yaml` 的 `env.<NAME>` 普通键值对管理。`trismind/config.yaml` 字段说明如下。这里列的是文件中可编辑字段；`user.input`、`workspace.*`、`session.*`、`run.plan_control` 等运行时变量由 DevKit 注入，不写入 config 文件：

```yaml
# trismind/config.yaml
variables:                 # Prompt、测试和运行输入默认变量；可被运行参数覆盖
  default_market: string
  default_region: string
  default_competitors: [string]
  report_language: string
  output_format: markdown | csv | evidence | markdown_table_csv_evidence
  citation_required: boolean
  pricing_currency: string
model:
  default: string          # 默认模型；不授予额外工具权限
run:
  default_plan_control: none | locked | editable
  default_workspace_mode: versioned | direct | readonly
  default_capability_tier: basic | advanced | auto
  limits:
    max_duration: duration
    max_tool_calls: integer
env:
  <NAME>: string           # 普通键值对；secret 用 ${local_secure_store:NAME}
```

**失败态**

```text
market-research-agent ▸ /edit trismind/generated/agent.yaml
[10:04:00] ✗ edit.rejected
            reason     generated files are not editable
            retry      edit source files, then /sync
```

```text
market-research-agent ▸ /edit ../secrets.env
[10:04:03] ✗ edit.rejected
            reason     path escapes project root
            retry      use a project-relative path
```

```text
market-research-agent ▸ /edit tools/missing/tool.py
[10:04:05] ✗ edit.file_not_found
            file       tools/missing/tool.py
            reason     edit does not create files
            retry      use the owning page new/add command first
```

```text
market-research-agent ▸ /init
Template picker
  ○ Minimal   metadata.yaml + trismind/ + test/ + workspace/
  ● Full      + skills/ tools/ prompts/ knowledge/
  ○ Empty     metadata.yaml + trismind/
  keys        ↑↓/j/k select · Enter confirm · Esc cancel

[10:04:06] ⚠ init.existing_files
            template  full
            existing  7 DevKit files
            default   keep existing files

Overwrite existing DevKit template files? y/n

Init project ▸ n
[10:04:10] ✓ init.done
            template   full
            kept       metadata.yaml trismind/config.yaml trismind/policy.yaml prompts/system.md
            next       /validate
```

```text
market-research-agent ▸ /init anything
[10:04:07] ✗ init.arg.unexpected
            reason     /init is an interactive project repair wizard and does not accept arguments.
            retry      /init
```

```text
market-research-agent ▸ /config set run.default_plan_control magic
[10:04:08] ✗ config.invalid
            reason     unsupported value
            expected   none | locked | editable
            retry      /config set run.default_plan_control editable
```

```text
market-research-agent ▸ /validate
[10:04:15] ✗ validate.failed
            reason     metadata.yaml has invalid assembly path
            detail     assembly must point to trismind/generated/agent.yaml
            retry      /edit metadata
```

### 23.4 Prompt：`Prompt ▸`

**目标**：只编辑 L5 Agent system prompt，并提供变量填充后的 render preview。`render-preview system --var default_market="AI coding assistants"` 只把参数填进模板并展示渲染后的全文，不展示 L1-L7 多层级合成细节；完整合成只在运行期 Waterfall 的 `prompt_rendered` OP 中查看。

**进入与菜单**

```text
market-research-agent ▸ /prompt
[10:05:00] ✓ page.opened
            page       Prompt Control Page
            scope      Prompt ▸

Prompt ▸ help
Actions:
  list
  init system
  edit system
  render-preview system [--var key=value]
  validate system
  remove system
  help | ?
  back
```

**编辑规则**
- 只允许 `system`，文件固定为 `prompts/system.md`。
- 支持 Jinja2 风格变量注入和条件渲染，例如 `{{variables.default_market}}` 与 `{% if run.plan_control == "editable" %}`。
- 变量来自 `trismind/config.yaml`、当前 run/session/workspace 上下文和运行输入。
- 不允许编辑 L1-L4 平台层，不允许创建 `user`、`developer`、`tool` prompt 文件。

**成功**

```text
Prompt ▸ init system
[10:05:10] ✓ prompt.initialized
            file       prompts/system.md
            existed    true
            next       edit system

Prompt ▸ edit system
[10:05:20] ✓ editor.opened
            file       prompts/system.md
            rule       L5 Agent system only
```

```markdown
<!-- prompts/system.md -->
You are Market Research Agent.

Task:
- Research {{variables.default_market}} for {{variables.default_region}}.
- Compare these competitors: {{variables.default_competitors | join(", ")}}.
- Produce {{variables.output_format}} in {{variables.report_language}}.
- Use {{variables.pricing_currency}} for pricing fields when prices are available.

Output files:
- reports/ai-coding-assistants.md
- data/pricing.csv
- evidence/sources.jsonl

Rules:
- Prefer official product pages, pricing pages, docs, release notes, and public repositories.
- Every factual pricing or positioning claim must cite a source when `citation_required` is true.
- If pricing, availability, or positioning is unclear, write `unknown` and explain why.
- Do not make buying recommendations, investment advice, or legal conclusions.
- Keep CSV columns stable: vendor, price, positioning, team_size, source_url, confidence.

# 暂时不支持
{% if run.plan_control == "editable" %}
Ask for clarification before executing ambiguous research steps or when the competitor list is incomplete.
{% endif %}
```

```text
[10:06:00] ✓ prompt.saved
            file       prompts/system.md
            variables  variables.default_market
            next       validate system

Prompt ▸ render-preview system
[10:06:10] ✓ prompt.preview
            output     .trismind/preview/system.rendered.md
            mode       variables filled only
            unbound    variables.default_market variables.target_segment

Preview:
    │ You are Market Research Agent.
    │
    │ Task:
    │ - Research {{variables.default_market}} for US.
    │ - Compare these competitors: Cursor, GitHub Copilot, Claude Code, Windsurf.
    │ - Target segment: {{variables.target_segment}}.
    │ - Produce markdown_table_csv_evidence in en.
    │ - Use USD for pricing fields when prices are available.
    │
    │ Output files:
    │ - reports/ai-coding-assistants.md
    │ - data/pricing.csv
    │ - evidence/sources.jsonl
    │
    │ Rules:
    │ - Prefer official product pages, pricing pages, docs, release notes, and public repositories.
    │ - Every factual pricing or positioning claim must cite a source when `citation_required` is true.

Note:
    │ `prompts/system.md` keeps `{{variables.default_market}}` as the editable template placeholder.
    │ `--var default_market="AI coding assistants"` only fills the runtime preview context.
    │ The prompt file is not rewritten; the Preview below is the rendered full content.

Prompt ▸ render-preview system --var default_market="AI coding assistants"
[10:06:12] ✓ prompt.preview
            output     .trismind/preview/system.rendered.md
            mode       variables filled only
            unbound    variables.target_segment

Preview:
    │ You are Market Research Agent.
    │
    │ Task:
    │ - Research AI coding assistants for US.
    │ - Compare these competitors: Cursor, GitHub Copilot, Claude Code, Windsurf.
    │ - Target segment: {{variables.target_segment}}.
    │ - Produce markdown_table_csv_evidence in en.
    │ - Use USD for pricing fields when prices are available.
    │
    │ Output files:
    │ - reports/ai-coding-assistants.md
    │ - data/pricing.csv
    │ - evidence/sources.jsonl
    │
    │ Rules:
    │ - Prefer official product pages, pricing pages, docs, release notes, and public repositories.
    │ - Every factual pricing or positioning claim must cite a source when `citation_required` is true.

Prompt ▸ validate system
[10:06:20] ✓ prompt.valid
            file       prompts/system.md
            syntax     jinja2 subset ok
            variables  resolved from trismind/config.yaml + run context
            redaction  no secret placeholder printed
            next       render-preview system or back

Prompt ▸ remove system
[10:06:25] ✓ prompt.removed
            file       prompts/system.md
            next       init system
```

**失败态**

```text
Prompt ▸ validate system
[10:06:40] ✗ prompt.invalid
            reason     undefined variable
            detail     variables.target_segment is not defined by trismind/config.yaml or runtime context
            retry      /edit config or render-preview system --var target_segment="enterprise teams"
```

```text
Prompt ▸ edit ../system.md
[10:06:45] ✗ prompt.edit.rejected
            reason     prompt path is fixed
            fix        edit system
```

### 23.5 Knowledge：`Knowledge ▸`

**目标**：管理可检索知识源，展示源文件、校验、预览、reindex 与 generated agent 的关联。Knowledge 统一放在 `/knowledge` 页面，不再通过项目层 `/edit knowledge` 展示主流程。

**进入与菜单**

```text
market-research-agent ▸ /knowledge
[10:07:00] ✓ page.opened
            page       Knowledge Control Page
            scope      Knowledge ▸

Knowledge ▸ help
Actions:
  list
  add <project-path>
  edit <name|config-path>
  remove <name>
  validate [name|--all]
  preview <name> [--query <text>]
  reindex [name|--all]
  back
  exit

Shortcuts:
  /knowledge add knowledge/pricing-notes.md
  /knowledge add knowledge/vendor-notes/
  /knowledge edit vendor-notes/retrieval.yaml
```

**文件规则**
- 文件或目录必须在项目内，推荐 `knowledge/<name>.md` 或 `knowledge/<name>/`。
- 支持 Markdown + 可选 YAML frontmatter：`title`、`tags`、`source`、`updated_at`。
- `name` 由文件名或目录名推导：`knowledge/ai-coding-assistants.md` → `ai-coding-assistants`，`knowledge/vendor-notes/` → `vendor-notes`。
- `reindex` 只刷新本地索引和 generated 引用，不修改原 Markdown 内容。
- 项目可有默认 `knowledge/retrieval.yaml`；文件知识库可用 `knowledge/<name>.retrieval.yaml` 覆盖默认检索参数，目录知识库可用 `knowledge/<name>/retrieval.yaml` 覆盖默认检索参数。
- `Knowledge ▸ edit <name>` 只编辑该知识库的 retrieval 配置，不编辑 Markdown 知识内容；知识内容通过 `add`、外部文件更新、`remove` 管理。
- 开发者先把文件/文件夹放到项目路径，或通过上传流程放到 DevKit 可访问路径，再执行 `add`。

**成功：添加、编辑、预览、reindex**

```text
Knowledge ▸ add knowledge/ai-coding-assistants.md
[10:07:20] ✓ knowledge.added
            name       ai-coding-assistants
            file       knowledge/ai-coding-assistants.md
            next       preview ai-coding-assistants --query "pricing"

Knowledge ▸ edit ai-coding-assistants
[10:07:30] ▸ knowledge.config.opened
            file      knowledge/ai-coding-assistants.retrieval.yaml
            note      knowledge content is managed by add/remove; edit only changes retrieval config

┌─ Editor ▸ knowledge/ai-coding-assistants.retrieval.yaml ───────┐
│ NORMAL · YAML · Schema: knowledge.retrieval.v1                 │
│ i insert  /normal NORMAL  / search  :w save  q/:q/:wq validate │
├────────────────────────────────────────────────────────────────┤
│ retrieval:                                                     │
│   top_k: 10                                                    │
│   score_threshold: 0.75                                        │
│   retrieval_mode: hybrid                                       │
│   max_chunks: 5                                                │
│   use_chat_history: true                                       │
│ rerank:                                                        │
│   enabled: true                                                │
│   top_n: 5                                                     │
└────────────────────────────────────────────────────────────────┘
```

```markdown
---
title: AI Coding Assistants Market Notes
tags: [ai-coding, developer-tools, pricing]
source: manual_research
updated_at: 2026-07-03
---

# AI coding assistants

- Cursor: IDE-native assistant, common paid plan around $20/user/month.
- GitHub Copilot: editor-integrated assistant, individual plan around $10/user/month.
- Codeium/Windsurf: developer tooling with team-oriented plans and enterprise options.

Use these notes as seed context only; verify current pricing before final claims.
```

```text
Knowledge ▸ add knowledge/pricing-notes.md
[10:08:00] ✓ knowledge.added
            name       pricing-notes
            file       knowledge/pricing-notes.md

Knowledge ▸ add knowledge/vendor-notes/
[10:08:04] ✓ knowledge.added
            name       vendor-notes
            type       directory
            files      12 markdown
            config     knowledge/vendor-notes/retrieval.yaml found
            next       validate vendor-notes

Knowledge ▸ validate --all
[10:08:08] ✓ knowledge.validate   ok
            target    --all
            sources   2
            next       reindex --all

Knowledge ▸ preview ai-coding-assistants --query "pricing"
[10:08:12] ✓ knowledge.preview
            source    knowledge/ai-coding-assistants.md
            query     pricing
            hits      2
            note      retrieval preview only; no model call

    │ - Cursor: IDE-native assistant, common paid plan around $20/user/month.
    │ - GitHub Copilot: editor-integrated assistant, individual plan around $10/user/month.
    │ Use these notes as seed context only; verify current pricing before final claims.

Knowledge ▸ reindex --all
[10:08:20] ✓ knowledge.indexed
            files      2
            index      .trismind/index/knowledge.sqlite
            generated  trismind/generated/agent.yaml -> knowledge.retrieval pending /sync
```

**重名处理**

```text
Knowledge ▸ add knowledge/ai-coding-assistants.md
[10:08:16] ▸ knowledge.add.detected
            source    knowledge/ai-coding-assistants.md
            target    knowledge/ai-coding-assistants.md
            conflict  existing source with same name

Knowledge add conflict

  ● Open existing             open existing source summary; content is not edited here
  ○ Rename to ai-coding-assistants_2.md  add as a new knowledge source
  ○ Replace existing          overwrite the current knowledge file
  ○ Cancel                    leave knowledge unchanged

Keys: ↑↓/j/k select · Enter confirm · Esc cancel · type open/rename/replace/cancel
```

**成功：编辑目录知识库配置**

```text
Knowledge ▸ edit vendor-notes/retrieval.yaml
┌─ Editor ▸ knowledge/vendor-notes/retrieval.yaml ────────────────┐
│ NORMAL · YAML · Schema: knowledge.retrieval.v1                 │
│ i insert  /normal NORMAL  / search  :w save  q/:q/:wq validate │
├────────────────────────────────────────────────────────────────┤
│ retrieval:                                                     │
│   top_k: 10                                                    │
│   score_threshold: 0.75                                        │
│   retrieval_mode: hybrid                                       │
│   max_chunks: 5                                                │
│   use_chat_history: true                                       │
│ rerank:                                                        │
│   enabled: true                                                │
│   top_n: 5                                                     │
└────────────────────────────────────────────────────────────────┘

[10:08:40] ✓ edit.validation
            file       knowledge/vendor-notes/retrieval.yaml
            changed    retrieval.top_k rerank.top_n
            schema     valid
            next       validate vendor-notes, then reindex vendor-notes

Knowledge ▸ validate vendor-notes
[10:08:50] ✓ knowledge.validate   ok
            target    vendor-notes
            sources   12
            next       reindex --all
```

```yaml
# knowledge/vendor-notes/retrieval.yaml
retrieval:
  top_k: 10
  score_threshold: 0.75
  retrieval_mode: hybrid
  max_chunks: 5
  use_chat_history: true
rerank:
  enabled: true
  top_n: 5
```

`/sync knowledge` 后 generated 片段：

```yaml
# trismind/generated/agent.yaml
knowledge:
  retrieval:
    default_config: knowledge/retrieval.yaml
    top_k: 10
    score_threshold: 0.75
    retrieval_mode: hybrid
    max_chunks: 5
    use_chat_history: true
    rerank:
      enabled: true
      top_n: 5
    index: .trismind/index/knowledge.sqlite
    sources:
      - name: ai-coding-assistants
        path: knowledge/ai-coding-assistants.md
      - name: pricing-notes
        path: knowledge/pricing-notes.md
      - name: vendor-notes
        path: knowledge/vendor-notes/
        config: knowledge/vendor-notes/retrieval.yaml
```

**失败态**

```text
Knowledge ▸ add /Users/alice/private.md
[10:08:30] ✗ knowledge.add.rejected
            reason     absolute paths are not allowed
            fix        copy or create a Markdown file under knowledge/
```

```text
Knowledge ▸ add knowledge/logo.png
[10:08:34] ✗ knowledge.add.rejected
            reason     unsupported file type
            expected   .md, .markdown, or directory containing markdown
            fix        add knowledge/<name>.md or knowledge/<name>/
```

```text
Knowledge ▸ validate pricing-notes
[10:08:40] ✗ knowledge.invalid
            reason     malformed frontmatter
            file       knowledge/pricing-notes.md
            retry      edit pricing-notes
```

```text
Knowledge ▸ remove competitor-notes
[10:08:44] ✗ knowledge.not_found
            reason     no knowledge source named competitor-notes
            retry      list
```

```text
Knowledge ▸ validate missing-source
[10:08:46] ✗ knowledge.not_found
            name       missing-source
            retry      list or validate --all
```

```text
Knowledge ▸ validate vendor-notes
[10:08:56] ✗ knowledge.config.invalid
            file       knowledge/vendor-notes/retrieval.yaml
            reason     score_threshold must be between 0 and 1
            field      retrieval.score_threshold
            retry      edit vendor-notes/retrieval.yaml
```

### 23.6 Policy：项目层 `/policy` 与 `trismind/policy.yaml`

**目标**：把权限治理配置放在开发者可审查的 `trismind/policy.yaml`，并通过 `/policy` 校验、解释、测试。自动生成的 `trismind/generated/effective_policy.yaml` 不手改。

**菜单**

```text
/policy
/policy show
/policy edit
/policy validate
/policy test <capability_or_callable> [--host <host>] [--risk R1|R2|R3|R4]
/edit policy                         # 快捷打开 trismind/policy.yaml
```

**成功：进入、查看、编辑和校验**

```text
market-research-agent ▸ /policy
[10:09:00] ✓ page.opened
            page       Policy Control Page
            scope      Policy ▸

Policy ▸ help
Actions:
  show
  edit
  validate
  test <capability_or_callable> [--host <host>] [--method <HTTP_METHOD>]
  back
  exit

market-research-agent ▸ /policy show
[10:09:05] ✓ policy.show
            file       trismind/policy.yaml
            mode       full

--- trismind/policy.yaml ---
# Agent permission policy.
# 权限值：auto_permissions / user_confirm / deny
# HTTP 控制支持 default 与每个 host 的细粒度方法控制。
version: 1
default: auto_permissions
capability_permissions:
  web.read:
    control: auto_permissions
network:
  deny_hosts:
    - localhost
    - 127.0.0.1
  methods:
    default:
      GET: allow
      HEAD: allow
      POST: deny
      PUT: deny
      PATCH: deny
      DELETE: deny
    hosts:
      cursor.com:
        GET: allow
        HEAD: allow
        POST: deny
      github.com:
        GET: allow
        HEAD: allow
        POST: user_confirm
      docs.github.com:
        GET: allow
        HEAD: allow
        POST: deny
  host_controls:
    cursor.com:
      control: auto_permissions
      allow_capabilities: [web.read]
    github.com:
      control: user_confirm
      allow_capabilities: [web.read, ticket.create]
    docs.github.com:
      control: auto_permissions
      allow_capabilities: [web.read]
mcp_policy_refs:
  github: tools/mcp/github.yaml
--- end ---

market-research-agent ▸ /edit policy
[10:09:10] ✓ editor.opened
            file       trismind/policy.yaml
            mode       NORMAL
            rule       permission policy only; no token values
```

```yaml
# trismind/policy.yaml
capability_permissions:
  web.read:
    control: auto_permissions
    allow_hosts:
      - api.github.com
      - docs.github.com
      - cursor.com
      - anthropic.com
      - windsurf.com
    deny_hosts:
      - localhost
  workspace.write:
    control: user_confirm
  ticket.create:
    control: user_confirm
    allow_hosts:
      - github.com
network:
  default: auto_permissions
  allow_hosts:
    - api.github.com
    - docs.github.com
    - cursor.com
    - github.com
    - anthropic.com
    - windsurf.com
  deny_hosts:
    - 169.254.169.254
    - localhost
  methods:
    default:
      GET: allow
      HEAD: allow
      POST: deny
      PUT: deny
      PATCH: deny
      DELETE: deny
    hosts:
      cursor.com:
        GET: allow
        HEAD: allow
        POST: deny
        PUT: deny
        PATCH: deny
        DELETE: deny
      github.com:
        GET: allow
        HEAD: allow
        POST: user_confirm
        PUT: deny
        PATCH: deny
        DELETE: deny
      docs.github.com:
        GET: allow
        HEAD: allow
        POST: deny
      anthropic.com:
        GET: allow
        HEAD: allow
        POST: deny
      windsurf.com:
        GET: allow
        HEAD: allow
        POST: deny
  host_controls:
    cursor.com:
      control: auto_permissions
      allow_capabilities: [web.read]
    github.com:
      control: user_confirm
      allow_capabilities: [web.read, ticket.create]
    docs.github.com:
      control: auto_permissions
      allow_capabilities: [web.read]
    anthropic.com:
      control: auto_permissions
      allow_capabilities: [web.read]
    windsurf.com:
      control: auto_permissions
      allow_capabilities: [web.read]
mcp_policy_refs:
  github: tools/mcp/github.yaml
```

能力级 `allow_hosts` / `deny_hosts` 与全局名单按并集合成；若同一 host 同时命中 allow 与 deny，deny 优先。HTTP method 控制只使用一套结构：`network.methods.default` 是默认 HTTP 方法控制，`network.methods.hosts.<host>` 是每个 host 的细粒度方法覆盖；host 的控制策略放在 `network.host_controls.<host>`，避免与 `network.methods.hosts` 混淆。判定顺序是：先看 `deny_hosts`，再看 `network.methods.hosts.<host>`，未命中时使用 `network.methods.default`，最后叠加 `network.host_controls.<host>.control`、capability、MCP 配置和平台上限。MCP 工具级权限不在 `policy.yaml` 内平铺，而是在对应 MCP 配置文件声明：

```yaml
# tools/mcp/github.yaml
name: github
transport: streamable_http
url: https://mcp.github.example.com/mcp
tools:
  github.search_repos:
    capabilities: [web.read]
    control: auto_permissions
    methods: [GET]
  github.create_issue:
    capabilities: [ticket.create]
    control: user_confirm
    methods: [POST]
```

```text
Policy ▸ edit
[10:09:30] ✓ edit.validation
            file       trismind/policy.yaml
            schema     valid
            mcp_refs   tools/mcp/github.yaml found
            next       validate or /sync

Policy ▸ validate
[10:09:40] ✓ policy.valid
            source     trismind/policy.yaml
            rules      5
            allow_hosts 5
            method_default GET HEAD allow; POST PUT PATCH DELETE deny
            method_hosts cursor.com github.com docs.github.com anthropic.com windsurf.com
            mcp_refs   github ok
            next       /sync

Policy ▸ test web.read --host api.github.com --method GET
[10:10:00] ✓ policy.test
            mode       dry-run decision preview; no tool or network call is executed
            inputs     trismind/policy.yaml + tools/mcp/*.yaml + platform limits
            capability web.read
            host       api.github.com
            method     GET
            method_rule network.methods.default.GET
            host_rule   network.host_controls.<missing>
            decision   auto_permissions
            reason     read method is allowed for approved host
            meaning    auto_permissions=no prompt · user_confirm=approval required · deny=blocked
```

```text
Policy ▸ test ticket.create --host github.com --method POST
[10:10:04] ✓ policy.test
            mode       dry-run decision preview; no tool or network call is executed
            inputs     trismind/policy.yaml + tools/mcp/*.yaml + platform limits
            capability ticket.create
            host       github.com
            method     POST
            method_rule network.methods.hosts.github.com.POST
            host_rule   network.host_controls.github.com.control
            decision   user_confirm
            reason     host POST requires user confirmation and ticket.create is user_confirm
            meaning    auto_permissions=no prompt · user_confirm=approval required · deny=blocked
```

`Policy ▸ test` 不调用工具、不联网、不写文件；它只根据 `trismind/policy.yaml`、`tools/mcp/*.yaml` 和平台上限预演 `/run` 时会得到的权限判定。`auto_permissions` 表示运行中可自动放行，`user_confirm` 表示运行中会出现 approval，`deny` 表示运行中直接阻断。

**失败态**

```text
Policy ▸ validate
[10:10:10] ✗ policy.invalid
            reason     unknown control value
            file       trismind/policy.yaml
            detail     web.read.control: allow
            expected   auto_permissions | user_confirm | deny
            retry      /edit policy
```

```text
Policy ▸ test web.read --host example.org
[10:10:18] ✗ policy.test.denied
            reason     host not in network.allow_hosts
            host       example.org
            retry      add host in trismind/policy.yaml, then /policy validate
```

```text
Policy ▸ test mcp.github.create_issue --risk R4
[10:10:25] ✗ policy.test.blocked
            reason     R4 cannot be auto-approved at session scope
            source     tools/mcp/github.yaml
            retry      keep user_confirm and approve each high-risk action explicitly
```

### 23.7 Skill：`Skill ▸`

**目标**：创建、导入、编辑、校验和移除 Agent Skill。DevKit 只生成 `SKILL.md` 骨架，不写业务内容。

**进入与菜单**

```text
market-research-agent ▸ /skill
[10:11:00] ✓ page.opened
            page       Skill Control Page
            scope      Skill ▸

Skill ▸ help
Actions:
  new <name>
  import <project.skill>
  list
  edit <name>
  validate [name]
  remove <name>
  back
  exit
```

**成功与重名处理**

```text
Skill ▸ new research_planner
[10:11:10] ✓ skill.created
            name       research_planner
            file       skills/research_planner/SKILL.md
            next       edit research_planner

Skill ▸ new research_planner
Skill already exists: research_planner
  Open existing
  Rename to research_planner_2
  Cancel

Skill ▸ new answer "Rename to research_planner_2"
[10:11:14] ✓ skill.created
            name       research_planner_2
            file       skills/research_planner_2/SKILL.md
```

```text
Skill ▸ edit research_planner
[10:11:20] ✓ editor.opened
            file       skills/research_planner/SKILL.md
            mode       NORMAL
```

```markdown
---
name: research_planner
description: Plan a market research outline, evidence needs, and output structure.
capabilities:
  - knowledge.read
  - web.read
---

# Research Planner

Use when the user asks for a market map or competitor comparison.

Steps:
1. Identify category, region, and buyer persona.
2. Retrieve local knowledge first.
3. Search only for missing facts or current pricing.
4. Produce an evidence table before writing conclusions.
```

```text
Skill ▸ import shared_skills.source_quality
[10:12:00] ▸ skill.import.inspect
            coordinate shared_skills.source_quality
            name       source_quality
            description Check citation quality and source reliability
            files      SKILL.md references/source-rubric.md
            license    MIT
            conflicts  none

Import this skill?
  Yes, import
  No, cancel

[10:12:10] ✓ skill.imported
            file       skills/source_quality/SKILL.md
            next       validate source_quality
```

**失败态**

```text
Skill ▸ new Research Planner
[10:12:10] ✗ skill.name.invalid
            reason     name must be kebab_case or snake_case without spaces
            retry      new research_planner
```

```text
Skill ▸ import shared_skills.missing_skill
[10:12:18] ✗ skill.import.not_found
            coordinate shared_skills.missing_skill
            reason     registry coordinate not found
            retry      import <project.skill>
```

```text
Skill ▸ validate research_planner
[10:12:30] ✗ skill.invalid
            reason     missing description in frontmatter
            file       skills/research_planner/SKILL.md
            retry      edit research_planner
```

### 23.8 Tool：`Tool ▸`

**目标**：创建工具模板、编辑实现、从代码和 `@tool` 生成 schema、测试工具，并进入 MCP 管理。HTTP API 不再作为单独工具类型；需要 HTTP 调用时，在工具代码或 `@tool(network=...)` 元数据中声明，再由 policy 控制 host/method。`@tool` 语法详见 §11.4。

**进入与菜单**

```text
market-research-agent ▸ /tool
[10:13:00] ✓ page.opened
            page       Tool Control Page
            scope      Tool ▸

Tool ▸ help
Actions:
  new <name>
  import <path|registry-coordinate>
  list
  edit <name>
  validate [name]
  test <name> --input <json>
  remove <name>
  mcp
  back
  exit
```

**成功：创建模板、编辑、生成只读 contract**

```text
Tool ▸ new market_research_exporter
[10:13:12] ✓ tool.created
            name       market_research_exporter
            wrote      tools/market_research_exporter/tool.py
            wrote      tools/market_research_exporter/README.md
            generated  trismind/generated/tools/market_research_exporter/tool.yaml pending /sync tool
            next       edit market_research_exporter

Tool ▸ edit market_research_exporter
[10:13:20] ✓ editor.opened
            files      tools/market_research_exporter/tool.py tools/market_research_exporter/README.md
            mode       NORMAL
```

```python
# tools/market_research_exporter/tool.py
from devkit.decorators import tool

@tool(
    capabilities=["workspace.write"],
    audit_level="standard",
)
def export_report(
    title: str,
    rows: list[dict],
    evidence: list[dict],
    output_dir: str = "reports",
) -> dict:
    """Write a Markdown report, CSV pricing table, and evidence log into the mounted workspace.

    rows columns: vendor, price, positioning, team_size, source_url, confidence.
    Returns paths for report, csv, and evidence artifacts.
    """
    ...
```

```text
Tool ▸ validate market_research_exporter
[10:14:00] ✓ tool.valid
            source     tools/market_research_exporter/tool.py @tool metadata + README.md
            generated  trismind/generated/tools/market_research_exporter/tool.yaml pending /sync tool
```

```yaml
# trismind/generated/tools/market_research_exporter/tool.yaml
name: market_research_exporter
entry: tools/market_research_exporter/tool.py:export_report
description: Write market research report, CSV pricing table, and evidence log.
capabilities:
  - workspace.write
input_schema:
  type: object
  required: [title, rows, evidence]
  properties:
    title: { type: string }
    rows:
      type: array
      items:
        type: object
        required: [vendor, price, positioning, team_size, source_url, confidence]
    evidence:
      type: array
      items:
        type: object
        required: [claim, source_url, retrieved_at]
    output_dir:
      type: string
      default: reports
output_schema:
  type: object
  required: [report_path, csv_path, evidence_path]
  properties:
    report_path: { type: string }
    csv_path: { type: string }
    evidence_path: { type: string }
generated_from:
  source: tools/market_research_exporter/tool.py
  decorator: "@tool"
  editable: false
```

```text
Tool ▸ test market_research_exporter
[10:14:12] ▸ tool.test.example
            function  export_report(records: list[ResearchRecord], output_dir: str = "workspace/output", basename: str = "market-research-export", format: Literal["markdown_and_json"] = "markdown_and_json")
            json      {"records":[{"competitor":"Cursor","dimension":"pricing","claim":"Cursor has a Pro plan","source_url":"https://cursor.com/pricing","confidence":"medium"}],"output_dir":"workspace/output","basename":"ai-coding-assistants","format":"markdown_and_json"}
            file      @test/fixtures/market_research_exporter.json

Run: test market_research_exporter --input '{"records":[...],"output_dir":"workspace/output","basename":"ai-coding-assistants","format":"markdown_and_json"}'

Tool ▸ test market_research_exporter --input @test/fixtures/basic-market-report.json
[10:14:20] ✓ tool.test.completed
            input      test/fixtures/basic-market-report.json
            wrote      workspace/output/reports/ai-coding-assistants.md
            wrote      workspace/output/data/pricing.csv
            wrote      workspace/output/evidence/sources.jsonl
            next       /sync tool
```

`Tool ▸ schema <name>` 不再是页面命令。Schema/contract 由 `@tool` 和源码解析后在 `/sync tool` 或 `/sync` 中生成到 `trismind/generated/tools/<name>/tool.yaml`，该文件只读，开发者通过 `edit <name>` 修改源码和装饰器元数据。

**失败态**

```text
Tool ▸ import shared_tools.missing
[10:14:34] ✗ tool.import.not_found
            coordinate shared_tools.missing
            reason     registry coordinate not found
            retry      import <path|registry-coordinate>
```

```text
Tool ▸ import ./tools/market_research_exporter
[10:14:36] ▸ tool.import.detected
            name       market_research_exporter
            source     ./tools/market_research_exporter/tool.py
            decorator  @tool found
            generated  trismind/generated/tools/market_research_exporter/tool.yaml pending /sync tool
            conflict   existing tool with same name

Choose:
  Open existing
  Rename to market_research_exporter_2
  Replace existing
  Cancel
```

```text
Tool ▸ validate market_research_exporter
[10:14:40] ✗ tool.invalid
            reason     @tool function entry not found
            entry      tool.py:export_report
            retry      edit market_research_exporter
```

```text
Tool ▸ test market_research_exporter --input @test/fixtures/missing-evidence.json
[10:14:44] ✗ tool.test.failed
            reason     input schema validation failed
            field      evidence
            expected   required array
            fix        edit fixture or update @tool signature, then validate
```

```text
Tool ▸ mcp
[10:14:50] ✓ page.opened
            page       MCP Control Page
            scope      MCP ▸
```

### 23.9 MCP：`MCP ▸`

**目标**：管理当前项目的 MCP server 接入。开发者编辑 `tools/mcp/<server>.yaml`；`trismind/generated/mcp/*` 只由 `/sync mcp` 生成，用于审阅，不手改。

**进入与菜单**

```text
market-research-agent ▸ /tool mcp
[10:15:00] ✓ page.opened
            page       MCP Control Page
            scope      MCP ▸

MCP ▸ help
Actions:
  add
  add github
  list
  show <name>
  edit <name>
  status <name>
  auth <name>
  schema <name> <tool>
  logs <name>
  reload <name>
  remove <name>
  help | ?
  back

Demo flow for market-research-agent-demo:
  add
  add github
  edit github
  auth github
  show github
  schema github github.create_issue
  reload github
```

**Remote HTTP 与可编辑配置**

```text
MCP ▸ add
[10:15:10] ▸ mcp.add
            step      choose transport

  ● Remote HTTP    streamable_http endpoint, OAuth or connection_ref
  ○ Local stdio    local command, args, cwd, env allowlist

Keys: ↑↓/j/k select · Enter confirm · Esc cancel

MCP add ▸ Enter
[10:15:12] ▸ mcp.add
            transport streamable_http
            step      enter endpoint URL

URL ▸ https://mcp.github.example.com/mcp

MCP add ▸ https://mcp.github.example.com/mcp
[10:15:16] ✓ mcp.installed
            name      github
            transport streamable_http
            url       https://mcp.github.example.com/mcp
            tools     2 configured
            config    tools/mcp/github.yaml
            enabled   github.search_repos, github.create_issue
            control   search_repos=auto_permissions · create_issue=user_confirm
            next      edit github
            auth      auth github

MCP ▸ add
[10:15:18] ▸ mcp.add
            step      choose transport

  ○ Remote HTTP    streamable_http endpoint, OAuth or connection_ref
  ● Local stdio    local command, args, cwd, env allowlist

MCP add ▸ Enter
[10:15:19] ▸ mcp.add
            transport stdio
            step      enter command

cmd ▸ node

MCP add ▸ node
[10:15:20] ▸ mcp.add
            transport stdio
            command   node
            step      enter args

args ▸ ./mcp/local-docs-server.js

MCP add ▸ ./mcp/local-docs-server.js
[10:15:22] ✓ mcp.installed
            name      local_docs
            transport stdio
            command   node
            args      ./mcp/local-docs-server.js
            config    tools/mcp/local_docs.yaml
            tools     local_docs.search
            next      edit local_docs

MCP ▸ list
[10:15:24] ✓ mcp.list
            config    tools/mcp/*.yaml

  ⚠ auth required  github      streamable_http · tools/mcp/github.yaml
      tools         github.search_repos, github.create_issue
  ⚠ auth required  local_docs  stdio · tools/mcp/local_docs.yaml
      tools         local_docs.search

MCP ▸ add github
[10:15:20] ✓ mcp.installed
            name       github
            transport  streamable_http
            wrote      tools/mcp/github.yaml
            tools      github.search_repos github.create_issue
            control    create_issue=user_confirm · search_repos=auto_permissions
            next       edit github

MCP ▸ edit github
[10:15:28] ✓ editor.opened
            file       tools/mcp/github.yaml
            mode       NORMAL
```

```yaml
# tools/mcp/github.yaml
name: github
transport: streamable_http
url: https://mcp.github.example.com/mcp
auth:
  connection_ref: github_oauth
tools:
  github.search_repos:
    capabilities: [web.read]
    control: auto_permissions
    methods: [GET]
  github.create_issue:
    capabilities: [ticket.create]
    control: user_confirm
    methods: [POST]
timeout:
  connect_sec: 10
  tool_sec: 60
redaction:
  stdout: true
  stderr: true
```

```text
MCP ▸ reload github
[10:16:10] ✓ mcp.reloaded
            action     reconnect
            package    unchanged

MCP ▸ auth github
[10:16:12] ✓ mcp.auth.start
            name       github
            method     browser
            connection github_oauth
            next       complete OAuth in browser

[10:16:40] ✓ mcp.auth.connected
            name       github
            connection github_oauth
            printed    false

原型默认处于 Online 状态，因此 `auth github` 默认展示上述成功路径。只有显式切到离线或网络中断时才展示失败态：

MCP ▸ auth github
[10:16:42] ✗ network.error NETWORK_OFFLINE
            reason     该操作需要联网；网络恢复后请重新执行当前命令
            retry      auth github

MCP ▸ show github
[10:16:48] ✓ mcp.show
            name       github
            config     tools/mcp/github.yaml
            tools      github.search_repos github.create_issue
            permissions github.search_repos=auto_permissions github.create_issue=user_confirm

MCP ▸ schema github github.create_issue
[10:16:52] ✓ mcp.schema
            tool       github.create_issue
            input      title body repo labels
            control    user_confirm
            generated  trismind/generated/mcp/github.yaml pending /sync
```

如果要调整可用工具、权限或 HTTP 方法，执行 `edit github` 修改 `tools/mcp/github.yaml`；`reload github` 只重新连接，不刷新或升级外部 server 包。修改配置后通过 `/sync mcp` 重新生成 `trismind/generated/mcp/github.yaml`。

**Local stdio 示例**

```yaml
# tools/mcp/local_docs.yaml
name: local_docs
transport: stdio
command: node
args: ["./mcp/local-docs-server.js"]
cwd: .
env:
  DOCS_ROOT: knowledge
env_allowlist:
  - DOCS_ROOT
source:
  package: ./mcp/local-docs-server.js
  hash: sha256:<recorded-hash>
export:
  tools:
    - local_docs.search
timeout:
  startup_sec: 10
  tool_sec: 60
redaction:
  stdout: true
  stderr: true
```

**失败态**

```text
MCP ▸ add ftp://mcp.example.com
[10:17:20] ✗ mcp.add.rejected
            reason     unsupported URL scheme
            expected   https streamable HTTP endpoint, legacy SSE endpoint, or Local stdio form
            retry      add https://mcp.example.com/mcp
```

```text
MCP ▸ reload github
[10:17:48] ✗ mcp.reload.failed
            reason     server unreachable
            detail     NETWORK_OFFLINE
            retry      reload github
```

### 23.10 Workspace：`Workspace ▸`

**目标**：集中管理本地 workspace、挂载、版本化 snapshot 与 revert。Workspace 命令不在 run 层展示；run 中只显示当前挂载状态和自动 snapshot 结果。

**进入与菜单**

```text
market-research-agent ▸ /workspace
[10:18:00] ✓ page.opened
            page       Workspace Control Page
            scope      Workspace ▸

Workspace ▸ help
Command          Usage                                      Description
list             list                                       List registered workspaces.
show             show <id>                                  Show workspace metadata and snapshots.
init             init                                       Open mode picker and path input, then mount.
init             init <mode> [--path <path>]                Direct create when mode/path are known.
switch           switch [id]                                Switch workspace; no id opens Workspace picker.
mode             mode [id] [versioned|direct|readonly]      Switch workspace mode; no mode opens picker.
delete           delete <id>                                Remove an unused workspace registry record.
prune-missing    prune-missing                              Remove registry rows whose path is missing.
snapshot         snapshot [id] <message>                    Create a manual snapshot with commit-style message.
revert           revert [id] [snapshot_id]                  Revert; no id opens snapshot picker.
diff             diff [id]                                  Compare current workspace changes.
back             back                                       Return to project or devkit scope.
```

**模式规则**
- `versioned`：默认模式，保留 snapshot，可 `diff`、`revert`，适合审计和回滚。
- `direct`：直接写入当前文件，不保留版本化 snapshot。
- `readonly`：禁止写入，适合只查看历史产物或保护输入目录。
- 每轮 run/turn 结束时，versioned workspace 可自动 snapshot；默认 message 由 DevKit 生成，例如 `turn 2 completed: pricing report updated`。
- `snapshot` 需要 commit-style message，例如 `snapshot before pricing run`；若不传 message，则进入 message 输入器。
- `mode` 只在 `versioned`、`direct`、`readonly` 三种模式之间切换；不要使用 `edit` 修改 workspace registry。
- `delete` 不能删除当前 mounted workspace；删除非当前 workspace 时采用类似 `/delete project` 的 `y/n` 确认，只移除 registry 记录，不删除本地文件。
- versioned 模式下，Workspace prompt 需要显示当前版本，例如 `Workspace(snap_001) ▸`，否则开发者无法判断当前挂载的是哪个版本。
- 所有 picker 进入后都属于下层交互界面：`↑↓` 或 `j/k` 移动，`Enter` 确认，`Esc` 取消；这些按键不能被外层命令历史或普通文本输入抢走。

**成功：init、snapshot、diff、revert**

```text
Workspace ▸ init
Mode picker
  ● versioned  default; snapshots, diff and revert enabled
  ○ direct     direct writes, no versioned snapshots
  ○ readonly   file writes blocked
  keys         ↑↓/j/k select · Enter confirm · Esc cancel · type mode in prototype

-- INSERT --   Workspace picker
Workspace picker: ↑↓/j/k select · Enter confirm · Esc cancel

Workspace ▸ Enter
Path ▸
  .trismind/workspaces/ws_008

[10:18:20] ✓ workspace.initialized   ws_008
            id         ws_008
            mode       versioned
            path       .trismind/workspaces/ws_008
            mounted    true
            next       snapshot

Workspace ▸ show
Workspace ws_008
  mode             versioned
  state            local
  path             .trismind/workspaces/ws_008
  current_version  (none)
  current_snapshot (none)
  last_used        2026-07-04 23:52
  archived         False

  snapshots
    (none)

Workspace ▸ snapshot initial empty workspace

[10:18:40] ✓ workspace.snapshot.created
            workspace  ws_008
            snapshot   snap_001
            message    initial empty workspace

Workspace(snap_001) ▸ show ws_008
Workspace ws_008
  mode             versioned
  state            local
  path             .trismind/workspaces/ws_008
  current_version  snap_001
  current_snapshot snap_001
  last_used        2026-07-04 23:52
  archived         False

  snapshots
  * snap_001        2026-07-04 23:52:00  initial empty workspace

[10:25:15] ✓ workspace.snapshot.created
            trigger    run.turn.completed
            workspace  ws_008
            snapshot   snap_002
            message    turn 2 completed: pricing report updated
            artifacts  reports/ai-coding-assistants.md data/pricing.csv evidence/sources.jsonl

Workspace(snap_002) ▸ snapshot turn 2 pricing update
Message ▸ turn 2 pricing update
[10:25:30] ✓ workspace.snapshot.created
            workspace  ws_008
            snapshot   snap_003
            message    turn 2 pricing update

Workspace(snap_003) ▸ diff snap_001 snap_003
[10:25:40] ✓ workspace.diff
            added      reports/ai-coding-assistants.md
            added      data/pricing.csv
            added      evidence/sources.jsonl
```

已知 mode/path 时也可以直达：

```text
Workspace ▸ init versioned --path .trismind/workspaces/ws_008
[10:18:24] ✓ workspace.initialized   ws_008
            mode      versioned
            path      .trismind/workspaces/ws_008
            mounted   true
```

**无参数选择器**

```text
Workspace(snap_003) ▸ revert
[10:26:00] ▸ snapshot.picker
            title      Select snapshot to revert
            ● snap_003  turn 2 pricing update
            ○ snap_002  turn 2 completed: pricing report updated
            ○ snap_001  initial empty workspace
            keys       ↑↓/j/k select · Enter revert · Esc cancel

Workspace(snap_003) ▸ j
[10:26:02] ▸ snapshot.picker
            title      Select snapshot to revert
            ○ snap_003  turn 2 pricing update
            ● snap_002  turn 2 completed: pricing report updated
            ○ snap_001  initial empty workspace

Workspace(snap_003) ▸ j
[10:26:04] ▸ snapshot.picker
            title      Select snapshot to revert
            ○ snap_003  turn 2 pricing update
            ○ snap_002  turn 2 completed: pricing report updated
            ● snap_001  initial empty workspace

Workspace(snap_003) ▸ Enter
[10:26:10] ✓ workspace.reverted
            workspace  ws_008
            to         snap_001
            message    initial empty workspace
            effect     current workspace version moved to selected snapshot

Workspace(snap_001) ▸ show
Workspace ws_008
  mode             versioned
  state            local
  path             .trismind/workspaces/ws_008
  current_version  snap_001
  current_snapshot snap_001
  last_used        2026-07-04 23:56
  archived         False
```

```text
Workspace ▸ switch
[10:26:20] ▸ Workspace picker
            title      Select workspace
            ● ws_008  versioned  current    .trismind/workspaces/ws_008
            ○ ws_009  readonly   available  ./input-research
            ○ ws_010  direct     available  ./scratch
            keys       ↑↓/j/k select · Enter switch · Esc cancel

Workspace ▸ j
[10:26:24] ▸ Workspace picker
            title      Select workspace
            ○ ws_008  versioned  current    .trismind/workspaces/ws_008
            ● ws_009  readonly   available  ./input-research
            ○ ws_010  direct     available  ./scratch

Workspace ▸ Enter
[10:26:28] ✓ workspace.switched
            previous   ws_008
            current    ws_009
            mode       readonly

Workspace ▸ mode
Mode picker · workspace=ws_009
  ○ versioned  snapshots, diff and revert enabled
  ○ direct     direct writes, no versioned snapshots
  ● readonly   file writes blocked
  keys         ↑↓/j/k select · Enter confirm · Esc cancel · type mode in prototype

Workspace ▸ k
Mode picker · workspace=ws_009
  ○ versioned  snapshots, diff and revert enabled
  ● direct     direct writes, no versioned snapshots
  ○ readonly   file writes blocked

Workspace ▸ k
Mode picker · workspace=ws_009
  ● versioned  snapshots, diff and revert enabled
  ○ direct     direct writes, no versioned snapshots
  ○ readonly   file writes blocked

Workspace ▸ Enter
[10:26:32] ✓ workspace.mode.switched   ws_009
            from      readonly
            to        versioned
```

**清除 missing registry 记录**

```text
Workspace ▸ prune-missing
[10:26:40] ✓ workspace.pruned
            removed    ws_old_manual
            reason     path missing
            files      untouched
```

**删除 workspace registry 记录**

```text
Workspace ▸ delete ws_010
workspace.delete.confirm  workspace=ws_010

  action   remove-workspace-record
  path     ./scratch
  files    not deleted

Confirm remove from workspace registry? y/n

Workspace ▸ y
[10:26:50] ✓ workspace.deleted   ws_010
            path      ./scratch
            files     not deleted
```

**失败态**

```text
Workspace ▸ snapshot before run
[10:18:12] ✗ workspace.snapshot.failed
            reason     no mounted workspace
            fix        init
```

```text
Workspace ▸ init
Mode picker
  ● versioned  default; snapshots, diff and revert enabled
  ○ direct     direct writes, no versioned snapshots
  ○ readonly   file writes blocked

Workspace ▸ Enter
Path ▸
  ./existing-research-output

[10:18:14] ⚠ workspace.path.not_empty
            path      ./existing-research-output
            effect    register and mount existing workspace path
            files     not deleted

Use this non-empty path? y/n

Workspace ▸ n
Path ▸
  Enter another workspace path.
```

```text
Workspace ▸ init experimental
[10:18:15] ✗ workspace.mode.invalid
            reason     mode must be versioned/direct/readonly
            fix        init
```

```text
Workspace ▸ delete ws_008
[10:18:16] ✗ workspace.delete.blocked
            reason     cannot delete current mounted workspace
            fix        switch <another_id> or close active session first
```

```text
Workspace ▸ snapshot --message "direct mode checkpoint"
[10:18:22] ✗ workspace.snapshot.unsupported
            reason     current workspace mode is direct
            fix        mode versioned or init
```

```text
Workspace ▸ revert snap_999
[10:18:28] ✗ workspace.revert.failed
            reason     snapshot not found
            fix        revert
```

```text
run:sess_001 ▸ /workspace list
[10:18:40] ✗ command.blocked
            scope      run
            reason     workspace management belongs to project Workspace page
            fix        /exit, then /workspace
```

### 23.11 Sync、Build、Validate：项目层

**目标**：把开发者源文件编译成 generated 配置，并用 `/validate` 在构建前检查边界。外部 IDE 入口不在 §23 例程展示，文件编辑统一走 `/edit` 或页面内 `edit`。

**菜单**

```text
/sync
/sync agent|tool|mcp|knowledge
/build
/validate [--all|--knowledge]
```

**成功：sync/build**

```text
market-research-agent ▸ /sync
[10:19:00] ✓ sync.completed
            input      /sync
            inputs     metadata.yaml trismind/config.yaml trismind/policy.yaml prompts/system.md knowledge/ skills/ tools/ tools/mcp/*.yaml test/
            wrote      trismind/generated/agent.yaml
            wrote      trismind/generated/effective_policy.yaml
            wrote      trismind/generated/mcp/github.yaml source=tools/mcp/github.yaml
            wrote      trismind/generated/tools/market_research_exporter/tool.yaml source=tools/market_research_exporter/tool.py
            wrote      trismind/generated/knowledge/index.yaml source=knowledge/
            next       /build
```

```yaml
# trismind/generated/effective_policy.yaml
capability_permissions:
  workspace.read: auto_permissions
  workspace.write: user_confirm
  web.read: auto_permissions
  ticket.create: user_confirm
network:
  allow_hosts:
    - api.github.com
    - docs.github.com
    - cursor.com
    - github.com
    - anthropic.com
    - windsurf.com
  methods:
    default:
      GET: allow
      HEAD: allow
      POST: deny
    hosts:
      github.com:
        GET: allow
        HEAD: allow
        POST: user_confirm
      cursor.com:
        GET: allow
        HEAD: allow
        POST: deny
mcp_sources:
  github: tools/mcp/github.yaml
```

```yaml
# trismind/generated/agent.yaml
name: market-research-agent
system_prompt: prompts/system.md
knowledge:
  defaults:
    config_source: knowledge/retrieval.yaml
  libraries:
    vendor-notes:
      source: knowledge/vendor-notes/
      retrieval_config: knowledge/vendor-notes/retrieval.yaml
skills:
  - skills/research_planner/SKILL.md
tools:
  - generated: trismind/generated/tools/market_research_exporter/tool.yaml
    source: tools/market_research_exporter/tool.py
mcp:
  - generated: trismind/generated/mcp/github.yaml
    source: tools/mcp/github.yaml
tests:
  - test/basic-ai-coding-assistants.test.yaml
policy: trismind/generated/effective_policy.yaml
```

```text
market-research-agent ▸ /build
[10:19:20] ▸ build.start
            stage     validate source files
  ✓ source files valid
            stage     sync generated configs
  ✓ generated refreshed
            stage     test discovery
  ✓ 6 tests discovered
            stage     package

[10:19:24] ✓ build.completed
            validate   ok
            generated  up_to_date
            generated_files 5
            prompt     valid
            policy     valid
            tools      1 valid
            tests      6 discovered
            manifest   .trismind/builds/manifest.yaml
            package    .trismind/builds/market-research-agent.zip
            next       /validate or /test

market-research-agent ▸ /validate
[10:19:28] ✓ validate.run
            config     ok
            generated  ok
            workspace  ws_008 mounted
            auth       github connected
            next       /test or /run
```

**失败态**

**MCP generated 阻塞：鉴权缺失**

```text
market-research-agent ▸ /sync mcp
[10:19:55] ✗ sync.failed
            reason     MCP github auth missing
            source     tools/mcp/github.yaml
            generated  trismind/generated/mcp/github.yaml not updated
            fix        /tool mcp auth github
```

**Tool generated 阻塞：源码缺少 `@tool` 入口**

```text
market-research-agent ▸ /sync tool market_research_exporter
[10:19:58] ✗ sync.failed
            reason     @tool function entry not found
            source     tools/market_research_exporter/tool.py
            generated  trismind/generated/tools/market_research_exporter/tool.yaml not updated
            fix        /tool edit market_research_exporter
```

**Knowledge generated 阻塞：检索配置格式错误**

```text
market-research-agent ▸ /sync knowledge
[10:19:59] ✗ sync.failed
            reason     malformed retrieval config
            source     knowledge/ai-coding-assistants.retrieval.yaml
            generated  trismind/generated/knowledge/index.yaml not updated
            fix        /knowledge edit ai-coding-assistants
```

**Build 阻塞：generated stale**

```text
market-research-agent ▸ /build
[10:20:00] ✗ build.failed
            reason     generated config is stale
            detail     knowledge index changed after last sync
            fix        /sync knowledge, then /build
```

**Build 阻塞：工具源码无效**

```text
market-research-agent ▸ /build
[10:20:04] ✗ build.failed
            reason     missing @tool decorator
            source     tools/broken_build_tool/tool.py
            fix        /tool edit broken_build_tool
```

**Build 阻塞：测试 schema 无效**

```text
market-research-agent ▸ /build
[10:20:08] ✗ build.failed
            reason     test schema missing variables
            source     test/basic-ai-coding-assistants.test.yaml
            fix        /edit test/basic-ai-coding-assistants.test.yaml
```

**Validate 阻塞：generated 引用缺失**

```text
market-research-agent ▸ /validate
[10:20:08] ✗ validate.failed
            reason     generated agent references missing tool
            detail     trismind/generated/tools/market_research_exporter/tool.yaml not found
            fix        /tool validate market_research_exporter, then /sync tool
```

### 23.12 Test：项目层 `/test`

**目标**：在 Run 前验证项目行为、工具输出和产物格式。测试命令在项目层，不在 run 层；`/test new [name]` 直接创建测试模板并进入统一 Editor，保存退出自动校验 test schema。

**菜单**

```text
/test
/test list
/test --failed
/test --case <name>
/test new
/test new <name>
```

**测试文件规则**

`/test new` 不进入选择器，直接创建一个默认测试文件；`/test new <name>` 创建指定名称的测试文件。测试文件只描述输入与变量，不再包含 `assertions`。输出断言与回归检查由测试运行器和 generated contract 解析，不在开发者手写 YAML 中维护。

```yaml
# test/basic-ai-coding-assistants.test.yaml
name: basic-ai-coding-assistants
prompt: "Research {{variables.default_market}} and produce a comparison table."
variables:
  default_market: "AI coding assistants"
  default_region: "US"
  default_competitors: [Cursor, GitHub Copilot, Claude Code, Windsurf]
  citation_required: true
```

**成功**

```text
market-research-agent ▸ /test new
[10:20:30] ✓ test.template.created
            file       test/basic-ai-coding-assistants.test.yaml
            next       edit test/basic-ai-coding-assistants.test.yaml

Editor ▸ NORMAL · YAML · test/basic-ai-coding-assistants.test.yaml
[10:20:42] ✓ edit.validation
            file       test/basic-ai-coding-assistants.test.yaml
            schema     valid
            refs       valid
            next       /test --case basic-ai-coding-assistants
```

```text
market-research-agent ▸ /test new basic-ai-coding-assistants
[10:20:50] ✓ test.template.created
            file       test/basic-ai-coding-assistants-2.test.yaml
            reason     test/basic-ai-coding-assistants.test.yaml already exists
            next       edit test/basic-ai-coding-assistants-2.test.yaml

Editor ▸ NORMAL · YAML · test/basic-ai-coding-assistants-2.test.yaml
[10:21:10] ✓ edit.validation
            file       test/basic-ai-coding-assistants-2.test.yaml
            schema     valid
            refs       valid
            changed    variables.default_competitors
            next       /test --case basic-ai-coding-assistants-2
```

```text
market-research-agent ▸ /test list
[10:21:16] ▸ test.list

  • basic-ai-coding-assistants              test/basic-ai-coding-assistants.test.yaml
  • empty-competitors-should-error          test/empty-competitors-should-error.test.yaml
  • csv-columns-order-stable                test/csv-columns-order-stable.test.yaml
  • citation-required                       test/citation-required.test.yaml

market-research-agent ▸ /test --failed
[10:21:20] ▸ test.failed.run
            scope      failed_or_new
            cases      empty-competitors-should-error csv-columns-order-stable citation-required

  ✓ empty-competitors-should-error          1.2s
  ✓ csv-columns-order-stable                1.2s
  ✓ citation-required                       1.2s

market-research-agent ▸ /test
[10:21:50] ✓ test.completed
            total      6
            passed     6
            failed     0
            cases      basic-ai-coding-assistants empty-competitors-should-error csv-columns-order-stable citation-required tool-permission-denied-fallback knowledge-directory-indexing
            artifacts  .trismind/test-runs/20260703-102150/
            next       /run
```

**失败态**

```text
market-research-agent ▸ /test --case missing-case
[10:21:54] ✗ test.case.not_found
            case       missing-case
            retry      /test
```

```text
market-research-agent ▸ /test --case empty-competitors-should-error
[10:21:58] ✗ test.failed
            case       empty-competitors-should-error
            reason     expected validation error did not occur
            trace      .trismind/test-runs/20260703-102158/trace.jsonl
            fix        inspect trace, then adjust tool validation or test assertion
```

```text
market-research-agent ▸ /test
[10:22:04] ✗ test.blocked
            reason     generated config is stale
            fix        /sync, then /test
```

```text
market-research-agent ▸ /test new invalid-case
Editor ▸ :wq
[10:22:08] ✗ edit.validation_failed
            file       test/invalid-case.test.yaml
            schema     invalid
            reason     missing prompt
            options    reopen | discard
```

### 23.13 Run、Waterfall、审批、计划、多轮与中断：`run:<session_id> ▸`

**目标**：启动新的 run/session，展示 workspace/session 选择、三种计划控制、审批模式、模型追问、多轮 Waterfall 与结束。`/run` 无 prompt 时进入 session/workspace/setup picker，可选择已有 session 继续；不再提供独立项目层 `/resume`。Run 层不展示 `/workspace`、`/skill`、`/tool`、`/prompt`、`/submit`、`/test`、`/resume`。

**项目层入口**

```text
/run [--session new|<session_id>] [--workspace <workspace_id>] [--plan none|locked|editable] [--approval auto|confirm|all] [--capability basic|advanced|auto] ["<prompt>"]
```

```text
market-research-agent ▸ /run
[10:23:00] ▸ run.setup
            prompt     empty
            next       choose session, workspace, plan control, approval mode and capability
```

`/run "<prompt>"` 只属于项目层直达入口。下面的主流程先用 `/run` 进入 Run scope；一旦角标变成 `run:<session_id> ▸`，任务 prompt 一律直接输入文本，不再加 `/run`。本节后续凡是角标为 `run:sess_* ▸` 的示例，只有两类合法输入：普通文本 prompt，或 Run 菜单允许的 `/help`、`/mode`、`/artifacts`、`/diff`、`/exit`。

Run 输入归属规则必须在原型和实现里保持一致：

- 项目层启动：`market-research-agent ▸ /run "...prompt..."` 合法。
- Run 层继续：`run:sess_001 ▸ 研究 AI coding assistants ...` 合法。
- Run 层再次输入 `/run "...prompt..."` 不合法，必须返回 `command.blocked scope=run`，提示“当前已经在 Run scope，直接输入 prompt”。
- Run 层的模型追问、权限审批、计划确认都不通过 slash 命令完成；必须进入 `Choice ▸`、`Input ▸`、`Confirm ▸`、`Approval ▸` 或 `Plan ▸` 面板并停住等待用户选择。

参数直达流只在项目层使用，会跳过对应 picker，但仍展示解析后的 session、workspace、plan 和审批模式：

```text
market-research-agent ▸ /run --session new --workspace ws_008 --plan locked --approval confirm --capability auto "Research AI coding assistants pricing, positioning, and differentiators. Export Markdown report, CSV, and evidence log."
[10:23:02] ✓ run.setup.resolved
            input          /run --session new --workspace ws_008 --plan locked --approval confirm --capability auto "<prompt>"
            session        new -> sess_002
            workspace      ws_008 versioned .trismind/workspaces/ws_008
            plan_control   locked
            approval_mode  confirm
            capability     auto
            prompt         accepted
            next           start run
```

**Run setup**

```text
[10:23:05] ▸ Session picker
            title      Start run in session
            ● New session
            ○ sess_042  "上次跑通的 prompt..."  ctx 41%  ws_008 available
            keys       ↑↓ select · Enter continue · Esc cancel

[10:23:08] ▸ Workspace picker
            title      Mount workspace
            ● ws_008  versioned  current    .trismind/workspaces/ws_008
            ○ ws_009  readonly   available  ./input-research
            ○ New versioned workspace
            keys       ↑↓ select · Enter continue · Esc cancel

[10:23:12] ▸ Mode picker
            title      Run mode
            plan       none | locked | editable
            approval   auto | confirm | all
            capability basic | advanced | auto
            selected   plan=none approval=confirm capability=auto
            keys       ↑↓ move · Space toggle · Enter continue · Esc cancel
```

`/run` 不带 prompt 完成 setup 后进入交互输入界面，不是失败态。进入 `run:<session_id> ▸` 后，下一轮 prompt 直接输入文本，不再加 `/run`：

```text
[10:23:20] ✓ session.started
            session        sess_001
            workspace      ws_008 mounted
            plan_control   none
            approval_mode  confirm
            capability     auto
            prompt         waiting

Topbar: market-research-agent · sess_001 · ws_008:v · plan:none · approval:confirm · capability:auto

run:sess_001 ▸ 研究 AI coding assistants 的定价、定位和差异，输出 Markdown 报告和 CSV
```

**Run 菜单**

```text
普通文本
/help
/mode
/artifacts
/diff
/exit
```

Run 层 `/help` 只展示上面的 Run 命令。Run 层绝对不展示、不补全、也不执行 `/login`、`/submit`、`/test` 等全局层或项目层命令。Run 层也没有 `/approve`、`/approval`、`/reject`、`/plan`、`/step`、`/from`、`/plan-edit`、`/plan-add`、`/plan-del`、`/plan-move`、`/skip`、`/back` 或 `/run --end`。

**触发词与模式匹配规则**

Run scope 中的普通文本 prompt 是唯一任务触发入口；不同瀑布流由当前 `plan_control` 决定，而不是由 Run 层新增 slash 命令决定：

- `plan_control=none`：普通任务 prompt 触发 no-plan 瀑布流，立即进入 OP/approval/结束；不打开 `Choice ▸` / `Input ▸` / `Plan ▸`，缺失变量使用项目配置、历史上下文或 `auto/global` 等保守默认。
- `plan_control=locked`：普通任务 prompt 触发确认式 plan 流，先展示 `Plan ▸ Accept and execute / Other information`，确认后执行。
- `plan_control=editable`：普通任务 prompt 触发可编辑 plan 流，允许模型先追问缺失变量，但必须先进入 `Requirement ▸` 收集/确认用户需求；需求提交后才生成 plan，之后进入对话修改、Editor 手改、确认、单步/续跑。
- `prompt.accepted` 必须写明 `plan_control`、`mode_source` 和 Topbar；只有 `/run --plan <档位>` setup 或 `/mode` picker 确认后的档位能触发对应流程。若 `/mode` 取消，下一轮 prompt 仍按原档位执行，不能突然进入 editable。

**主流程：默认 none 模式首轮 prompt 与 Waterfall**

任务：`研究 AI coding assistants 的定价、定位和差异，输出 Markdown 报告和 CSV`

下面是 Run 层原型契约。它发生在 `/run` setup 已完成、角标已经是 `run:sess_001 ▸` 之后，因此任务输入必须是普通文本。所有 `⏸` 都表示真实暂停：界面进入对应页面并等待开发者选择或输入；没有预设答案、没有隐式自动继续。实现原型时不能把这些步骤一次性流完，也不能在用户尚未选择时预填分支结果。分支示例只在用户已经选择对应选项之后才发生，不表示系统默认答案。

```text
run:sess_001 ▸ 研究 AI coding assistants 的定价、定位和差异，输出 Markdown 报告和 CSV
[10:23:35] ✓ prompt.accepted
            session      sess_001
            turn         1
            workspace    ws_008 versioned .trismind/workspaces/ws_008
            plan_control none
            approval     confirm
            capability   auto
            mode_source  run setup
            trigger      no_plan_prompt
            topbar       plan:none · approval:confirm · capability:auto

[10:23:35.080] ✓ prompt_rendered        layers=7             42ms
[10:23:35.180] ✓ context.loaded         session=sess_001     workspace=ws_008
[10:23:35.260] ✓ run.waterfall.start
               plan_control none
               reason       no-plan mode streams OPs directly
[10:23:35.520] ✓ knowledge_retrieval    hits=5              220ms
[10:23:35.880] ▸ tool_call              market_research_exporter.prepare
               args      vendors=Cursor,GitHub Copilot,Claude Code region=auto/global
[10:23:36.040] ⚠ approval.required      network.http.get
               target     https://cursor.com/pricing
               control    user_confirm
               policy     trismind/generated/effective_policy.yaml
               reason     official pricing source required
               next       Approval ▸

Approval ▸
  action  network.http.get
  target  https://cursor.com/pricing
  state   no default selected

  ○ Allow once
  ○ Allow this host for current session
  ○ Deny
  ○ Details

[10:23:55.040] … waiting for user input
               run paused at trace://sess_001/event_014
```

**显式切到 locked：/mode 或 /run --plan locked 后的计划确认流**

```text
run:sess_001 ▸ /mode
Mode ▸ Enter
[10:23:58] ✓ run.mode.updated
            plan_control   none -> locked
            approval_mode  confirm -> confirm
            capability     auto -> auto
            mode_source    explicit /mode
            topbar         plan:locked · approval:confirm · capability:auto

run:sess_001 ▸ 研究 AI coding assistants 的定价、定位和差异，输出 Markdown 报告和 CSV
[10:24:05] ✓ prompt.accepted
            session      sess_001
            turn         2
            workspace    ws_008 versioned .trismind/workspaces/ws_008
            plan_control locked
            approval     confirm
            capability   auto
            mode_source  explicit /mode
            trigger      locked_plan_prompt
            topbar       plan:locked · approval:confirm · capability:auto

[10:23:35.260] ▸ plan:locked
               editable   false
               reason     locked plan mode shows plan and waits for accept or other information
               topbar     plan:locked · approval:confirm · capability:auto

Plan:
  1. Retrieve local knowledge about AI coding assistants
  2. Use configured or auto/global region without model questions
  3. Search approved official sources for current pricing
  4. Compare positioning, buyer, pricing, and differentiators
  5. Export Markdown report, CSV pricing table, and evidence log

[10:23:35.520] ⏸ Plan ▸
            state      waiting for user input
            options    Accept and execute / Other information
            note       no model question is opened in locked mode

Plan ▸ Other information
[10:23:41] ▸ Input
            label      Other information for this plan
            hint       e.g. also compare enterprise security and keep CSV column order stable

Input ▸ 也比较企业安全能力，并保持 CSV 字段顺序稳定
[10:23:48] ✓ plan.feedback.received
            effect     plan updated through conversation
            interaction plan_feedback_not_user_ask
            next       Plan ▸ Accept and execute | Other information

Plan ▸ Accept and execute
[10:23:54] ✓ plan.accepted
            mode       locked
            interaction conversation_feedback
            next       Waterfall step 1

[10:23:54.120] ✓ knowledge_retrieval    hits=5              220ms
[10:23:54.320] ✓ query.scoped           region=auto/global  source=config|session|capability:auto
[10:23:54.680] ▸ tool_call              market_research_exporter.prepare
               args      vendors=Cursor,GitHub Copilot,Claude Code region=auto/global
[10:23:55.040] ⚠ approval.required      network.http.get
               target     https://cursor.com/pricing
               control    user_confirm
               policy     trismind/generated/effective_policy.yaml
               reason     official pricing source required
               next       Approval ▸

Approval ▸
  action  network.http.get
  target  https://cursor.com/pricing
  state   no default selected

  ○ Allow once
  ○ Allow this host for current session
  ○ Deny
  ○ Details

[10:23:55.040] … waiting for user input
               run paused at trace://sess_001/event_014
```

`locked` 档只允许计划层的对话补充，不进入 `Choice ▸ user.ask`。如果任务缺少变量，Agent 使用项目配置、历史 session 或 `capability:auto` 的默认推断继续；需要模型追问用户时，必须使用 `editable` 档。接受计划后仍会在工具、网络、MCP 或高风险动作前进入 `Approval ▸`，并停住等待用户选择；`Allow once`、`Allow this host for current session`、`Deny`、`Details` 各自都有不同 Waterfall 结果，不允许默认同意。下面的完整“模型提问 → 用户回答 → 需求收集 → 计划 → 调整 → 单步/续跑 → 审批 → 结束”瀑布流属于 `editable` 档。

**显式进入 editable：/run setup 或 /mode**

计划模式不会在 Run 中突然变成 editable。只有两种入口能让下一轮 prompt 使用 editable：项目层 `/run --plan editable ...` 在 setup 阶段已经选定，或当前 Run 中开发者显式输入 `/mode`、进入 `Mode ▸` picker 并按 Enter 应用。下面的 editable 主流程承接一次明确的 `/mode` 切换；如果 `/mode` 取消或未确认，Topbar 仍保持 `plan:locked · approval:confirm · capability:auto`，下一轮普通文本继续按 locked 规则执行。每个 `prompt.accepted` 都必须输出 `mode_source`，用于证明当前计划模式来自 setup 还是 `/mode`，不得在示例或实现中无来源地变成 editable。

```text
run:sess_001 ▸ /mode

Mode ▸
  Current
    plan_control   locked
    approval       confirm
    capability     auto
    applies_to     current run config

  Plan control
    ○ none       No plan, stream Waterfall directly
    ● locked     Show plan, accept or add other information, then execute
    ○ editable   Open editable plan block before execution

  Approval behavior
    ○ auto       Auto-allow low-risk actions
    ● confirm    Ask on user_confirm actions
    ○ all        Ask before every tool/MCP/network action

  Model capability
    ○ basic      普通  Use the normal model capability tier
    ○ advanced   高级  Use the advanced model capability tier
    ● auto       自动  Let DevKit choose per task and plan mode

  Pending changes are preview-only until Enter.
  ↑↓/jk move   Space toggle   Enter apply   Esc cancel

Mode ▸ picker selection
  plan_control   editable
  approval       all
  capability     advanced
Mode ▸ Enter
[10:23:58] ✓ run.mode.updated
            session        sess_001
            plan_control   locked -> editable
            approval_mode  confirm -> all
            capability     auto -> advanced
            applies_to     next prompt and next tool decision
            mode_source    explicit /mode
            topbar         plan:editable · approval:all · capability:advanced

run:sess_001 ▸ /mode
Mode ▸ Esc
[10:24:00] ✓ run.mode.cancelled
            plan_control   locked
            approval_mode  confirm
            capability     auto
            mode_source    unchanged
            topbar         plan:locked · approval:confirm · capability:auto
            next           run:sess_001 ▸
```

**主流程：editable 模式模型追问、计划调整、审批与结束**

固定触发词仍是同一个任务，但本段必须发生在 setup 已选 editable，或上面的 `/mode` 已确认之后。进入 editable 后，如果缺少 region 等关键变量，Agent 先进入 `Choice ▸` 真暂停；用户回答后进入 `Requirement ▸` 收集/确认目标、范围、输出格式和验收标准；需求提交后才生成计划。不同选择回到 Run 后给出不同 Waterfall：

```text
run:sess_002 ▸ 研究 AI coding assistants 的定价、定位和差异，输出 Markdown 报告和 CSV
[10:24:00] ✓ prompt.accepted
            session      sess_002
            turn         1
            workspace    ws_008 versioned .trismind/workspaces/ws_008
            plan_control editable
            approval     all
            capability   advanced
            mode_source  explicit /mode or run setup
            topbar       plan:editable · approval:all · capability:advanced

[10:24:00.210] ✓ knowledge_retrieval    hits=5              220ms
[10:24:00.360] ⏸ user.ask
            question   Which region should pricing focus on?
            options    US / EU / Global / Custom
            reason     plan step 2 needs variables.default_region
            plan_mode  editable
            next       Choice ▸

Choice ▸
  title   Which region should pricing focus on?
  state   no default selected

  ○ US
  ○ EU
  ○ Global
  ○ Custom

  ↑↓/jk move   Enter choose   Esc keep run paused

[10:24:00.360] … waiting for user input
               run paused at trace://sess_002/event_008
```

`Choice ▸` 没有默认值，也不会把第一项当作隐式选择。无效输入不会回到 Run prompt，不会猜默认区域，只会继续停在当前选择页；Esc 也只是保持暂停，等待开发者稍后继续选择。

```text
Choice ▸ Asia
[10:24:02] ✗ choice.invalid
            input      Asia
            expected   US | EU | Global | Custom
            next       Choice ▸

[10:24:02] … waiting for user input
               run paused at trace://sess_002/event_008

Choice ▸ Esc
[10:24:04] ✓ run.paused
            page       Choice
            reason     user kept run paused without answering
            next       Choice ▸
```

如果模型追问是 yes/no 确认，不把答案写回 `run:sess_* ▸`，也不新增 `/yes`、`/no`、`/approve` 或 `/reject` 命令；系统进入 `Confirm ▸`，直到用户选择：

```text
[10:24:06.100] ⏸ user.ask
               question   Continue with this optional step?
               options    Yes / No
               reason     model needs explicit confirmation before continuing
               next       Confirm ▸

Confirm ▸
  title   Continue with this optional step?
  state   no default selected

  ○ Yes
  ○ No

  ↑↓/jk move   Enter choose   Esc keep run paused

Confirm ▸ Maybe
[10:24:07] ✗ confirm.invalid
            expected   Yes | No
            next       Confirm ▸

Confirm ▸ Esc
[10:24:08] ✓ run.paused
            page       Confirm
            reason     user kept run paused without answering
            next       Confirm ▸

Confirm ▸ No
[10:24:10] ✓ user.answer
            selected   No
            effect     optional step skipped; run returns to prompt
            next       prompt | /artifacts | /diff | /exit
```

不同输入对应不同 Waterfall 反馈：

| 用户输入 | 记录到 session | 后续 Waterfall 变化 |
|---|---|---|
| `US` | `variables.default_region=US` | 查询美国公开定价页，优先 Cursor、GitHub Copilot、Claude Code 官方价格页 |
| `EU` | `variables.default_region=EU` | 查询欧盟/欧洲价格、VAT、公共部门条款；报告中增加区域限制说明 |
| `Global` | `variables.default_region=Global` | 不做单一区域假设，输出全球可比口径和缺失项 |
| `Custom` | 进入 `Input ▸` | 等待用户输入自定义市场范围，再重写查询条件 |

分支 A：选择 US，Waterfall 继续查询美国定价页。

```text
Choice ▸ US
[10:23:42] ✓ user.answer
            selected   US
            stored     variables.default_region=US
            next       generate editable plan

[10:23:42.080] ▸ plan:editable
            editable   true
            based_on   variables.default_region=US
            next       Plan ▸

Plan ▸
  > 1. Retrieve local knowledge about AI coding assistants
    2. Prepare vendor/region scope for US
    3. Fetch official pricing pages with policy checks
    4. Compare positioning, buyer, pricing, differentiators
    5. Export Markdown report, CSV pricing table, and evidence log

  Start execution
  Other information
  e Editor
  j/k move selected step
  Exit run

[10:23:42.080] … waiting for user input

Plan ▸ Other information
Input ▸ 增加企业安全能力，并确保 CSV 字段顺序稳定
[10:23:45] ✓ plan.feedback.received
            effect     editable plan updated through conversation
            interaction conversation_feedback
            next       Plan ▸ Start execution | Other information | e Editor

Plan ▸ e
[10:23:47] ✓ editor.opened
            file       .trismind/sessions/sess_002/plan.yaml
            mode       NORMAL
            keys       j/k move · / search · :wq save and return to Plan

Editor ▸ :wq
[10:23:48] ✓ edit.validation
            file       .trismind/sessions/sess_002/plan.yaml
            schema     valid
            refs       valid
            next       Plan ▸ Start execution

Plan ▸ Start execution
[10:23:49] ✓ plan.approved
            mode       editable
            next       Plan ▸ s step current | c continue from current

Plan ▸ s
[10:23:50] ▸ plan.step.running
            step       1
            title      retrieve knowledge:industry-overview

[10:23:50.220] ✓ knowledge_retrieval    hits=5              220ms
[10:23:50.360] ⏸ plan.paused
            cursor     step 2
            next       Plan ▸ s | c | Exit run

Plan ▸ c
[10:23:52] ✓ plan.continue
            from       current cursor
            next       Waterfall

[10:23:52.120] ✓ tdc.check              DoD/role/facts/redlines valid
[10:23:52.260] ▸ tool_call              market_research_exporter.prepare
               args      region=US vendors=Cursor,GitHub Copilot,Claude Code
[10:23:52.640] ⚠ approval.required      network.http.get
               target     https://cursor.com/pricing
               control    user_confirm
               policy     trismind/generated/effective_policy.yaml
               reason     official pricing source required
               next       Approval ▸

Approval ▸
  action  network.http.get
  target  https://cursor.com/pricing
  control user_confirm
  policy  network.hosts.cursor.com.control
  risk    R2 network read
  payload method=GET headers=<redacted-auth> body=<none>
  state   no default selected

  ○ Allow once
  ○ Allow this host for current session
  ○ Deny
  ○ Details

  ↑↓/jk move   Enter choose   Esc keep run paused

[10:23:52.640] … waiting for user input
               run paused at trace://sess_002/event_014
```

`Approval ▸` 是模型主动发起的等待页，不是 Run 命令。用户选择前，`network.http.get` 不会执行；`Esc` 只保持 run 暂停并回到等待状态，不会自动拒绝或自动允许。

分支 A1：允许一次，工具继续执行并写入产物。

```text
Approval ▸ Allow once
[10:23:48] ✓ approval.granted
            scope      once
            target     network.http.get cursor.com
            audit      trace://sess_002/event_014

[10:23:48.180] ✓ network.http.get       cursor.com/pricing                         310ms
[10:23:48.620] ⚠ approval.required      network.http.get
               target     https://github.com/features/copilot/plans
               control    user_confirm
               next       Approval ▸

Approval ▸ Allow this host for current session
[10:23:52] ✓ approval.granted
            scope      session_host
            target     network.http.get github.com
            audit      trace://sess_002/event_019

[10:23:52.410] ✓ network.http.get       github.com/features/copilot/plans          380ms
[10:23:53.050] ✓ network.http.get       anthropic.com/claude-code                  420ms
[10:23:53.520] ✓ tool_call              market_research_exporter.export_report
               wrote      reports/ai-coding-assistants.md
               wrote      data/pricing.csv
               wrote      evidence/sources.jsonl
[10:23:53.760] ✓ tdc.check              citations=valid no_secret_leak=true
[10:23:53.900] ✓ workspace_snapshot     snap_005
[10:23:54.020] ✓ turn.completed         turn=1 artifacts=3
            next       prompt | /artifacts | /diff | /exit
```

分支 A2：拒绝外部网络访问，不需要 reason 命令，Run 使用本地知识和缺口标记继续。

```text
Approval ▸ Deny
[10:23:48] ✓ approval.denied
            target     network.http.get cursor.com
            effect     network step blocked; continue with local knowledge and citation gaps

[10:23:48.220] ⚠ source.gap
               vendor    Cursor
               reason    official pricing page not fetched
               fallback  knowledge/vendor-notes/cursor.md
[10:23:49.100] ✓ tool_call              market_research_exporter.export_report
               wrote      reports/ai-coding-assistants.md
               wrote      data/pricing.csv
               wrote      evidence/sources.jsonl
[10:23:49.360] ⚠ tdc.check              citations=partial network_denied=true
[10:23:49.520] ✓ turn.completed         turn=1 artifacts=3 warnings=2
            next       prompt | /artifacts | /diff | /exit
```

分支 A3：查看详情，只展开 payload 和治理依据，之后仍停在 Approval 面板等待选择。

```text
Approval ▸ Details
[10:23:48] ▸ approval.details
            action     network.http.get
            target     https://cursor.com/pricing
            method     GET
            policy     network.hosts.cursor.com.control=user_confirm
            payload    query=<none> body=<none> headers.authorization=<redacted>
            effect     allow once will fetch this URL only; deny will continue with local notes
            audit      trace://sess_002/event_014
            next       Approval ▸ waiting for decision

Approval ▸
  state   no default selected

  ○ Allow once
  ○ Allow this host for current session
  ○ Deny
  ○ Details
```

分支 B：选择 Custom，先进入短文本输入页，再按用户输入生成不同查询。

```text
Choice ▸ Custom
[10:23:42] ▸ Input
            label      Pricing region or market scope
            hint       e.g. US enterprise, EU public sector, Global startup plans
            keys       Enter submit · Esc keep run paused

Input ▸ EU public sector
[10:23:50] ✓ user.answer
            selected   Custom
            value      EU public sector
            stored     variables.default_region="EU public sector"
            next       generate editable plan

[10:23:50.180] ✓ query.rewritten
               include   EU procurement, VAT, public sector terms
               exclude   US-only enterprise discounts
[10:23:50.420] ▸ plan:editable
               based_on   variables.default_region="EU public sector"
               next       Plan ▸
```

分支 B1：自定义输入为空时，不回到 Run prompt，也不猜默认区域；继续停在 `Input ▸`。

```text
Input ▸ <empty>
[10:23:44] ✗ input.validation_failed
            field      pricing region or market scope
            reason     value is required for Custom
            next       Input ▸

[10:23:44] … waiting for user input
```

分支 C：选择 EU，Waterfall 不复用 US 查询假设，先重写区域查询和报告约束。

```text
Choice ▸ EU
[10:23:42] ✓ user.answer
            selected   EU
            stored     variables.default_region=EU
            next       generate editable plan

[10:23:42.140] ✓ query.rewritten
               include   EU pricing pages, VAT notes, public sector terms
               exclude   US-only promotions
               output    report adds regional caveats and availability gaps

[10:23:42.420] ▸ plan:editable
               based_on   variables.default_region=EU
               next       Plan ▸
```

分支 D：选择 Global，Waterfall 不强行套单一区域；缺失价格以 `unknown` 和 citation gap 明示。

```text
Choice ▸ Global
[10:23:42] ✓ user.answer
            selected   Global
            stored     variables.default_region=Global
            next       generate editable plan

[10:23:42.160] ✓ query.rewritten
               include   globally comparable public pricing
               normalize currency and billing period when available
               mark      missing regional data as unknown with source gap

[10:23:42.460] ▸ plan:editable
               based_on   variables.default_region=Global
               next       Plan ▸
```

高危动作只能允许一次；拒绝仍通过面板完成，不需要 reason 命令：

```text
[10:24:10.210] ⚠ approval.required      mcp.github.create_issue
               control    user_confirm
               sensitivity high
               next       Approval ▸

Approval ▸
  action  mcp.github.create_issue
  target  github.com/org/repo
  control user_confirm
  payload title="[Research] AI coding assistants pricing follow-up" body=<redacted preview>
  state   no default selected

  ○ Allow once
  ○ Deny
  ○ Details

Approval ▸ Deny
[10:24:15] ✓ approval.denied
            target     mcp.github.create_issue
            effect     external write blocked; run continues with local artifacts
```

**Mode picker：生效边界**

`/mode` 的 picker 在上文已经展示。实现上必须保证三点：选项只在 `Mode ▸ Enter` 后生效；`Esc` 不修改当前 Run config；生效后 Topbar 和后续 `prompt.accepted` 都固定显示新的 `plan:<mode> · approval:<behavior> · capability:<tier>`。`/mode plan=editable`、`/approval all` 或 `/plan editable` 这类直接参数命令不属于 Run 层交互。

**editable 模式计划审阅块**

固定触发词仍使用同一个任务。切换到 editable 后，下一轮普通文本 prompt 必须先进入 `Requirement ▸` 收集/确认用户需求；如果上一段 `/mode` 取消或未确认，本段不得出现。`Plan ▸` 只能在 `Requirement ▸` 提交后生成，不是 Run slash 命令体系，它是 Agent 产出计划后的审阅页面。确认前只允许三类调整：确认执行、通过 `Other information` 对话修改、通过 `e Editor` 手动修改。确认前不提供插入步骤 picker、删除步骤确认、Regenerate plan 或 `s/c` 执行控制。

```text
run:sess_001 ▸ 继续同一份报告，但补充 Windsurf 和 Qodo，并检查 CSV 字段顺序
[10:24:40] ✓ prompt.accepted
            session      sess_001
            turn         2
            plan_control editable
            approval     all
            capability   advanced
            mode_source  explicit /mode at 10:24:30
            topbar       plan:editable · approval:all · capability:advanced

[10:24:40.180] ⏸ requirement_phase
            mode       editable
            status     collecting user requirements before plan generation
            next       Requirement ▸

Requirement ▸
            title      Confirm task requirements
            prompt     继续同一份报告，但补充 Windsurf 和 Qodo，并检查 CSV 字段顺序
            ask        补充目标、范围、输出格式、约束或验收标准；确认无补充也请明确输入。

Requirement ▸ 目标=补充 Windsurf 和 Qodo；输出=更新 Markdown 报告和 CSV；验收=CSV 字段顺序保持稳定
[10:24:45.120] ✓ requirement.collected
            effect     generate editable plan
            next       Plan ▸

[10:24:45.180] ▸ plan:editable
            editable     true
            next         Plan ▸

┌─ Execution plan (editable) ────────────────────────────────────┐
│ > 1. Load previous artifacts and current CSV schema            │
│   2. Retrieve local notes for Windsurf and Qodo                │
│   3. Fetch official pricing pages for Windsurf and Qodo        │
│   4. Compare positioning, buyer, pricing, differentiators      │
│   5. Rewrite Markdown report and regenerate CSV/evidence log   │
│                                                                │
│ mode plan:editable · approval:all · capability:advanced        │
│ dirty:false · valid:true                                       │
│ j/k move selected step                                         │
│ Start execution   Other information   e Editor   Exit run      │
└────────────────────────────────────────────────────────────────┘

[10:24:40.180] … waiting for user input
               focus step=1 mode=NORMAL dirty=false
```

`j/k` 只移动当前选中的步骤，方便开发者决定从哪里执行；它不修改 plan。确认前不允许 `s/c`：

```text
Plan ▸ s
[10:24:44] ✗ plan.not_approved
            reason     Step execution is available only after Start execution approves the plan
            fix        Start execution
```

步骤修改只通过两种方式完成：`Other information` 对话修改，或 `e Editor` 手动修改。没有 inline step editor、没有 insert step picker、没有 delete step action、没有 Regenerate plan。

多行修改进入内置 Editor，保存退出后校验 schema、依赖和权限：

```text
Plan ▸ e
[10:24:50] ✓ editor.opened
            file       .trismind/sessions/sess_001/plan.yaml
            mode       NORMAL
            rule       edit current editable plan only

Editor ▸ :wq
[10:24:53] ✓ edit.validation
            file       .trismind/sessions/sess_001/plan.yaml
            schema     valid
            refs       valid
            changed    steps[3].text steps[5].outputs
            next       Plan ▸ Start execution
```

确认计划后，plan 冻结，不能继续修改。此时才出现执行控制：`s` 仅执行当前选中步骤，`c` 从当前步骤继续到 Waterfall。二者仍然是 `Plan ▸` 页面动作，不暴露 `/step` 或 `/from`：

```text
Plan ▸ Start execution
[10:24:56] ✓ plan.approved
            mode       editable
            next       Plan ▸ s step current | c continue from current

Plan ▸ s
[10:24:58] ▸ plan.step.running
            step       1
            title      Load previous artifacts and current CSV schema
            mode       debug-step

[10:24:58.220] ✓ file.read              reports/ai-coding-assistants.md
[10:24:58.260] ✓ file.read              data/pricing.csv
[10:24:58.320] ⏸ plan.paused
            cursor     step 2
            next       Plan ▸ s | c | Exit run

Plan ▸ c
[10:25:02] ✓ plan.continue
            from       current cursor
            mode       debug-continue
            next       Waterfall
```

**三种 plan_control 的同一触发词原型**

同一任务在三种模式下必须使用同一个触发词，差异只来自 `/run` setup 或 `/mode` 选择出的 `plan_control`。实现原型时可固定以下输入作为验收脚本：

```text
研究 AI coding assistants 的定价、定位和差异，输出 Markdown 报告和 CSV
```

#### plan:none

无计划块，普通文本被接受后立即进入 Waterfall；不允许模型追问，也不允许 plan 编辑。若缺少 region 等变量，使用项目配置、历史上下文或 `auto/global` 等保守默认继续；只有工具、网络、MCP 或高风险动作按权限策略进入 `Approval ▸` 真暂停。

```text
run:sess_010 ▸ 研究 AI coding assistants 的定价、定位和差异，输出 Markdown 报告和 CSV
[10:31:00] ▸ plan:none
            plan_control none
            approval     confirm
            capability   auto
            behavior     no plan is shown; Waterfall starts immediately
            trigger      no_plan_prompt
            topbar       plan:none · approval:confirm · capability:auto

[10:31:00.120] ✓ prompt_rendered        layers=7             42ms
[10:31:00.340] ✓ knowledge_retrieval    hits=5              220ms
[10:31:00.420] ✓ query.scoped
               region     auto/global
               reason     no-plan mode uses automatic scope
[10:31:00.520] ✓ tdc.check              DoD/role/facts/redlines valid
[10:31:00.760] ▸ tool_call              market_research_exporter.prepare
               args       vendors=Cursor,GitHub Copilot,Claude Code region=auto/global
[10:31:01.040] ⚠ approval.required      network.http.get
               target     https://cursor.com/pricing
               control    user_confirm
               next       Approval ▸

Approval ▸
  state   no default selected
  ○ Allow once
  ○ Allow this host for current session
  ○ Deny
  ○ Details
```

#### plan:locked

先展示计划并暂停。开发者只能选择 `Accept and execute` 或 `Other information`；`Other information` 通过对话补充计划上下文，不进入手动步骤编辑。locked 档不触发 `Choice ▸ user.ask`；接受后直接执行，遇到工具权限仍进入 `Approval ▸`。

```text
run:sess_011 ▸ 研究 AI coding assistants 的定价、定位和差异，输出 Markdown 报告和 CSV
[10:32:00] ▸ plan:locked
            plan_control locked
            approval     confirm
            capability   auto
            editable     false
            behavior     wait for Accept and execute or Other information
            topbar       plan:locked · approval:confirm · capability:auto

Plan:
  1. Retrieve local knowledge about AI coding assistants
  2. Use configured or auto/global region without model questions
  3. Fetch official pricing sources with policy checks
  4. Compare positioning and differentiators
  5. Export Markdown, CSV and evidence log

Plan ▸
  Accept and execute
  Other information

Plan ▸ Other information
[10:32:04] ✓ plan.feedback.received
            interaction plan_feedback_not_user_ask
            effect     plan updated through conversation
            next       Plan ▸ Accept and execute | Other information

Plan ▸ Accept and execute
[10:32:08] ✓ plan.accepted
            mode       locked
            next       Waterfall step 1

[10:32:08.610] ✓ knowledge_retrieval    hits=5              220ms
[10:32:08.880] ✓ query.scoped           region=auto/global
[10:32:09.360] ⚠ approval.required      network.http.get
               target     https://cursor.com/pricing
               control    user_confirm
               next       Approval ▸

Approval ▸
  state   no default selected
  ○ Allow once
  ○ Allow this host for current session
  ○ Deny
  ○ Details

[10:32:05.360] … waiting for user input
```

#### plan:editable

必须由 `/run --plan editable` setup 或上一段 `/mode` 明确切换得到。若缺少关键变量，先进入 `Choice ▸` / `Input ▸` 真暂停；变量已解析后仍必须进入 `Requirement ▸` 收集/确认用户需求；需求提交后才进入 `Plan ▸`。没有用户确认就不能执行 Waterfall。

```text
run:sess_012 ▸ 研究 AI coding assistants 的定价、定位和差异，输出 Markdown 报告和 CSV
[10:33:00] ▸ plan:editable
            plan_control editable
            approval     all
            capability   advanced
            editable     true
            behavior     ask missing variables, collect requirements, then enter Plan ▸ review block
            topbar       plan:editable · approval:all · capability:advanced

[10:33:00.160] ⏸ user.ask
               question   Which region should pricing focus on?
               options    US / EU / Global / Custom
               reason     editable plan requires explicit variable confirmation
               next       Choice ▸

Choice ▸
  title   Which region should pricing focus on?
  state   no default selected

  ○ US
  ○ EU
  ○ Global
  ○ Custom

[10:33:00.160] … waiting for user input

Choice ▸ Global
[10:33:04] ✓ user.answer
            selected   Global
            stored     variables.default_region=Global
            next       Requirement ▸

[10:33:04.220] ✓ query.rewritten
               include   globally comparable public pricing
               mark      missing regional data as unknown with source gap

[10:33:04.260] ⏸ requirement_phase
               mode       editable
               prefilled  variables.default_region=Global
               status     collecting user requirements before plan generation
               next       Requirement ▸

Requirement ▸
  title   Confirm task requirements
  prompt  研究 AI coding assistants 的定价、定位和差异，输出 Markdown 报告和 CSV
  region  Global
  ask     补充目标、范围、输出格式、约束或验收标准；确认无补充也请明确输入。

Requirement ▸ 目标=比较定价定位差异；输出=Markdown 报告和 CSV；验收=引用完整并输出证据日志
[10:33:08] ✓ requirement.collected
            effect     generate editable plan
            next       Plan ▸

Plan ▸
  > 1. Retrieve local knowledge about AI coding assistants
    2. Use selected region from Choice/Input: Global
    3. Fetch official pricing sources for globally comparable data
    4. Compare positioning, buyer and differentiators
    5. Export Markdown report, CSV and evidence log

  j/k move selected step
  Start execution   Other information   e Editor   Exit run

[10:33:04.300] … waiting for user input
               focus step=1 mode=NORMAL dirty=false

Plan ▸ Other information
[10:33:06] ▸ Input
            label      Other information for this plan
            hint       e.g. include enterprise security and normalize billing periods

Input ▸ 增加企业安全能力，并统一月付/年付价格口径
[10:33:10] ✓ plan.feedback.received
            interaction conversation_feedback
            effect     editable plan updated through conversation
            next       Plan ▸ Start execution | Other information | e Editor

Plan ▸ e
[10:33:12] ✓ editor.opened
            file       .trismind/sessions/sess_012/plan.yaml
            mode       NORMAL
            keys       j/k move · / search · :wq save and return to Plan

Editor ▸ :wq
[10:33:16] ✓ edit.validation
            file       .trismind/sessions/sess_012/plan.yaml
            schema     valid
            refs       valid
            next       Plan ▸ Start execution

Plan ▸ Start execution
[10:33:18] ✓ plan.approved
            mode       editable
            next       Plan ▸ s step current | c continue from current

Plan ▸ c
[10:33:20] ✓ plan.continue
            from       current cursor
            next       Waterfall

[10:33:20.260] ⚠ approval.required      knowledge.retrieval
               target     knowledge/vendor-notes/
               control    user_confirm
               approval   all
               next       Approval ▸

Approval ▸
  state   no default selected
  ○ Allow once
  ○ Deny
  ○ Details

[10:33:20.260] … waiting for user input
```

**artifacts、diff、exit**

```text
run:sess_001 ▸ 补充：报告里增加一列适合团队规模，并把 CSV 字段顺序固定为 vendor,price,positioning,team_size
[10:27:00] ✓ prompt.appended
            session    sess_001
            turn       2
            plan       editable
            approval   all
            capability advanced
            topbar     plan:editable · approval:all · capability:advanced
            next       continue run

run:sess_001 ▸ /artifacts
[10:29:00] ✓ artifacts.list
            workspace  ws_008
            files      reports/ai-coding-assistants.md data/pricing.csv evidence/sources.jsonl

run:sess_001 ▸ /diff
[10:29:10] ✓ diff.opened
            scope      run
            files      reports/ai-coding-assistants.md data/pricing.csv evidence/sources.jsonl

run:sess_001 ▸ /exit
[10:29:30] ▸ run.exit.confirm
            session    sess_001
            workspace  ws_008
            question   Delete this session after exit?
            options    y = exit and delete session / n = exit and keep session / cancel = stay in run

delete.confirm ▸ n
[10:29:34] ✓ run.exited
            session    sess_001
            workspace  ws_008
            session_deleted false
            snapshot   snap_005
            artifacts  3
            next       project scope

market-research-agent ▸ _
```

**项目层 Session List 与删除**

`/run` 仍是开始或继续 Session 的唯一入口；项目层 `/session` 只负责查看和删除 Session 记录，不负责恢复执行，也不替代 `/run --session <id>`。

```text
market-research-agent ▸ /session list
[10:30:00] ▸ Session List
  > sess_001  succeeded  ctx 41%  $0.12  ws:ws_008  研究 AI coding assistants...
    sess_017  failed     ctx 78%  $0.31  ws:ws_009  首次运行...

Usage: /run --session <id> · /session show <id> · /session delete <id>

market-research-agent ▸ /session delete sess_001
[10:30:10] ▸ session.delete.confirm  session=sess_001
            action    remove-session-record
            workspace ws_008
            files     not deleted
            question  Confirm delete session? y/n

delete.confirm ▸ y
[10:30:14] ✓ session.deleted
            session  sess_001
            trace    registry removed from prototype state
            files    not deleted
```

**NORMAL 模式**

```text
run:sess_001 ▸ Esc
-- NORMAL --
  j/k        move
  Enter/o    expand OP
  E/W        next error/warning
  T          open trace_ref
  /pattern   search Waterfall stream
  :diff      open run diff
  :q or Esc  return INSERT
```

**失败态**

```text
Plan ▸ s
[10:23:20] ✗ plan.step.failed
            reason     step out of range
            steps      5
            fix        move cursor to an existing step
```

```text
market-research-agent ▸ /run --session sess_999 --workspace ws_008 --plan editable "Research AI coding assistants"
[10:23:12] ✗ run.setup.failed
            reason     session not found
            session    sess_999
            fix        /run or /run --session new
```

```text
market-research-agent ▸ /run --session new --workspace ws_missing --plan editable "Research AI coding assistants"
[10:23:14] ✗ run.setup.failed
            reason     workspace path missing
            workspace  ws_missing
            fix        /workspace switch or /workspace prune-missing
```

```text
market-research-agent ▸ /run --session new --workspace ws_009 --plan none "Research AI coding assistants and export files"
[10:23:16] ✗ run.setup.blocked
            reason     selected workspace is readonly but task requires workspace.write
            workspace  ws_009 readonly
            fix        choose a versioned workspace or remove export requirement
```

```text
market-research-agent ▸ /run --plan guided "Research AI coding assistants"
[10:23:18] ✗ run.arg.invalid
            argument   --plan
            value      guided
            expected   none | locked | editable
            fix        /run --plan editable "Research AI coding assistants"
```

```text
market-research-agent ▸ /run --approval maybe "Research AI coding assistants"
[10:23:19] ✗ run.arg.invalid
            argument   --approval
            value      maybe
            expected   auto | confirm | all
            fix        /run --approval confirm "Research AI coding assistants"
```

```text
Plan ▸ Start execution
[10:23:30] ✗ plan.edit.failed
            reason     current plan is invalid
            retry      Open Editor or Other information
```

Run 层不把项目层或全局层命令作为可输入项展示。`/submit`、`/test`、`/login` 等命令只在项目层或全局层可见；开发者需要先 `/exit` 回到项目层，再执行对应命令。

### 23.15 Submit、Review、网络错误与恢复：项目层

**目标**：提交前预检、审核状态查询、处理审核反馈；断网没有独立命令，只输出自动 `network.error NETWORK_OFFLINE` 并让开发者在网络恢复后重新执行命令。

**菜单**

```text
/submit [--bump patch|minor|major] [--version <semver>] [--note <text>]
/review
/review <submission_id>
/review --watch
```

**成功：提交和审核**

```text
market-research-agent ▸ /submit --bump minor --note "Add market research demo with MCP and knowledge retrieval"
[10:30:00] ✓ submit.preflight
            generated  ok
            tests      passed
            policy     valid
            secrets    none printed

[10:30:08] ✓ submit.created
            submission sub_20260703_001
            version    0.2.0
            package    .trismind/submissions/sub_20260703_001.zip
            next       /review

market-research-agent ▸ /review
[10:30:20] ✓ review.status
            submission latest sub_20260703_001
            state      changes_requested
            checks     security:passed policy:passed docs:passed tests:passed
            issue      market_research_exporter evidence log must include retrieved_at for every claim

market-research-agent ▸ /review sub_20260703_001
[10:30:28] ✓ review.status
            submission sub_20260703_001
            state      changes_requested
            checks     security:passed policy:passed docs:passed tests:passed
            issue      policy should require confirmation for github.com POST

market-research-agent ▸ /review --watch
[10:32:00] ✓ review.status
            submission sub_20260703_001
            state      changes_requested
            issue      market_research_exporter evidence log must include retrieved_at for every claim
            fix        edit tools/market_research_exporter/tool.py, then /sync tool /test --failed /submit --bump patch
```

审核退回后的修复闭环：

```text
market-research-agent ▸ /edit tools/market_research_exporter/tool.py
[10:32:20] ✓ editor.opened
            file       tools/market_research_exporter/tool.py
            mode       NORMAL

[10:32:50] ✓ edit.validation
            file       tools/market_research_exporter/tool.py
            changed    export_report evidence validation
            refs       valid
            next       /sync tool

market-research-agent ▸ /policy test ticket.create --host github.com --method POST
[10:33:00] ✓ policy.test
            method_rule network.methods.hosts.github.com.POST
            decision    user_confirm
            next        /sync

market-research-agent ▸ /sync tool
[10:33:10] ✓ sync.completed
            inputs     tools/market_research_exporter/tool.py
            wrote      trismind/generated/tools/market_research_exporter/tool.yaml
            next       /test --failed

market-research-agent ▸ /test --failed
[10:33:30] ✓ test.completed
            total      2
            passed     2
            failed     0
            cases      citation-required tool-permission-denied-fallback
            next       /submit --bump patch

market-research-agent ▸ /submit --bump patch --note "Fix evidence log timestamps and policy POST confirmation"
[10:33:50] ✓ submit.created
            submission sub_20260703_002
            version    0.2.1
            package    .trismind/submissions/sub_20260703_002.zip
            next       /review
```

**网络中断：自动错误，不提供离线查询命令**

```text
market-research-agent ▸ /submit
[10:33:00] ✗ network.error NETWORK_OFFLINE
            reason     no internet connection detected
            paused     /submit /review /tool mcp auth /tool mcp reload
            local_ok   /edit /knowledge /workspace /test /validate
            fix        retry command after network recovers
```

网络恢复后，开发者重新执行 `/submit`，输出正常提交日志：

```text
market-research-agent ▸ /submit
[10:34:10] ✓ submit.preflight
            generated  ok
            tests      passed
            policy     valid
            secrets    none printed

[10:34:18] ✓ submit.created
            submission sub_20260703_002
            version    0.2.1
            package    .trismind/submissions/sub_20260703_002.zip
            next       /review
```

**失败态**

**Submit 阻塞：测试失败**

```text
market-research-agent ▸ /submit
[10:30:40] ✗ submit.blocked
            reason     tests failed
            failed     empty-competitors-should-error
            fix        /test --failed
```

**Submit 阻塞：网络策略缺少 host**

```text
market-research-agent ▸ /submit
[10:30:48] ✗ submit.blocked
            reason     HTTP host missing network.allow_hosts
            host       windsurf.com
            fix        /policy, then edit, validate, /sync, /submit
```

**Review 阻塞：提交不存在**

```text
market-research-agent ▸ /review sub_missing
[10:31:00] ✗ review.not_found
            reason     submission id not found for this project
            fix        /review
```

**Submit 阻塞：版本号非法**

```text
market-research-agent ▸ /submit --version two
[10:31:08] ✗ submit.version.invalid
            reason     semantic version required
            expected   1.2.3
            fix        /submit --version 0.2.1
```

### 23.16 收尾、退出与验收

**收尾命令**

```text
market-research-agent ▸ /validate
[10:40:00] ✓ validate.run
            config     ok
            generated  up_to_date
            workspace  ws_008 mounted
            session    sess_001 ended
            submission sub_20260703_001 changes_requested

market-research-agent ▸ /exit
[10:40:10] ✓ project.closed
            project    market-research-agent
            next       /open market-research-agent or /exit

devkit ▸ /logout
[10:40:20] ✓ logout.success
            account    alice@example.com

devkit ▸ /exit
[10:40:25] ✓ devkit.exit
            saved      recent projects and session registry
```

**验收标准**

读者只看 §23 应能完成以下任务：
- 知道每个命令属于哪个作用域，尤其是项目层不展示 `/doctor`、`/diff`、`/resume`，对应能力分别归 `/validate`、Workspace/Run 内部视图和 `/run` setup picker。
- 知道 Prompt、Knowledge、Skill、Tool、MCP、Workspace 都是页面式子作用域，快捷路径只是熟练用户入口。
- 知道 `/help` 是 scope-aware 命令参考，展示当前作用域可用命令、参数、说明和示例。
- 知道 `metadata.yaml`、`trismind/config.yaml`、`trismind/policy.yaml`、`prompts/system.md`、`knowledge/*.md`、`knowledge/<name>/retrieval.yaml`、`skills/*/SKILL.md`、`tools/*/tool.py`、`tools/*/README.md`、`tools/mcp/*.yaml`、`test/*.test.yaml` 的编辑规则。
- 知道 `trismind/generated/*` 不可手改，只由 `/sync` 和 `/build` 生成。
- 知道 `/edit` 使用 DevKit 内置终端编辑器，支持 `INSERT`/`NORMAL` 双模式、直接修改已存在字段和保存后校验。
- 知道 Knowledge 复用 `edit`/`validate`，不再提供独立的配置编辑或配置校验命令；知识源可以是文件或目录。
- 知道 Tool 创建的是源码模板，开发者通过编辑 `tool.py` 和 `@tool` 元数据完成实现，`trismind/generated/tools/<name>/tool.yaml` 是只读 generated contract。
- 知道 MCP 可编辑配置在 `tools/mcp/*.yaml`，`trismind/generated/mcp/*` 是 `/sync mcp` 的只读结果。
- 知道 Run 启动前有 Session picker、Workspace picker、plan_control picker 和 approval mode picker；`/run` 不带 prompt 会进入交互输入。
- 知道 Test 在 Run 前作为项目层验证入口，`/test --failed` 会直接重跑上次失败用例，`/test list` 用于查看可运行用例。
- 知道每个主命令组的成功输出、常见失败输出、资产影响和 next-step。
- 知道断网没有查询命令，只通过 `network.error NETWORK_OFFLINE` 和 Topbar 呈现。

## 24. 命令作用域系统与交互补充说明（v0.4.1）

> §24 只补充作用域、导航和键位；详细命令设计以 §23 为准。

### 24.1 作用域分层

| 作用域 | Prompt 角标 | 进入方式 | 只展示这些命令 |
|---|---|---|---|
| 全局通用 | 随当前层级变化 | 任意时刻 | `/help`、`/version`、`/upgrade`、`/login`、`/logout`、`/exit` |
| DevKit 层 | `devkit ▸` | 首次启动、项目层 `/close` 或 `/exit` | `/new`、`/open`、`/delete`、`/login`、`/logout`、`/version`、`/upgrade`、`/help`、`/exit` |
| 项目层 | `<project_name> ▸` | `/new`、`/open`、启动恢复项目 | `/init`、`/validate`、`/edit`、`/config`、`/sync`、`/build`、`/knowledge`、`/skill`、`/tool`、`/tool mcp`、`/prompt`、`/policy`、`/workspace`、`/session`、`/test`、`/run`、`/submit`、`/review`、`/exit` |
| Prompt 页面 | `Prompt ▸` | 项目层 `/prompt` | `list`、`init system`、`edit system`、`render-preview system`、`validate system`、`remove system`、`back` |
| Knowledge 页面 | `Knowledge ▸` | 项目层 `/knowledge` | `list`、`add <project-path>`、`edit <name\|config-path>`、`validate [name\|--all]`、`preview <name>`、`reindex [name\|--all]`、`remove <name>`、`back`、`exit` |
| Skill 页面 | `Skill ▸` | 项目层 `/skill` | `new`、`import`、`list`、`edit`、`validate`、`remove`、`back`、`exit` |
| Tool 页面 | `Tool ▸` | 项目层 `/tool` | `new`、`import`、`list`、`edit`、`validate`、`test`、`remove`、`mcp`、`back` |
| MCP 页面 | `MCP ▸` | Tool 页面 `mcp` 或项目层 `/tool mcp` | `add`、`list`、`show`、`edit`、`status`、`auth`、`schema`、`logs`、`reload`、`remove`、`back` |
| Workspace 页面 | `Workspace ▸` 或 `Workspace(snap_001) ▸` | DevKit 层或项目层 `/workspace` | `list`、`show`、`init`、`switch`、`mode`、`delete`、`prune-missing`、`snapshot`、`revert`、`diff`、`back` |
| Run INSERT 层 | `run:<session_id> ▸` | 项目层 `/run ...` setup 完成后 | 普通文本、`/help`、`/mode`、`/artifacts`、`/diff`、`/exit` |
| Approval 页面 | `Approval ▸` | Run 中命中 `approval.required` | picker 选择 `Allow once`、`Allow session scope`、`Deny`、`Details`；`Esc` 保持暂停，不默认允许或拒绝 |
| Mode 页面 | `Mode ▸` | Run 中输入 `/mode` 或 Run setup 需要选择运行模式 | picker 选择 `plan_control` 与 `approval behavior`，确认后固定更新 Topbar |
| Plan 审阅块 | `Plan ▸` | `plan_control=editable` 时 Agent 产出 plan 后自动进入 | 确认前：`j/k`、`Start execution`、`Other information`、`e Editor`、`Exit run`；确认后：`s`、`c`、`Exit run` |
| Run NORMAL 层 | `-- NORMAL --` | Run 层按 `Esc` | `j/k`、`Enter/o`、`c`、`E`、`W`、`T`、`/pattern`、`n/N`、`:write`、`:diff`、`:open-trace`、`:next-error`、`:q`、`Esc` |
| 内置编辑器层 | `Editor ▸` | `/edit`、页面 `edit`、Plan 审阅块按 `e` | 终端内编辑、保存、退出、字段跳转；退出后 DevKit 执行校验 |

关键规则：
- `devkit ▸` 不展示项目、资源、workspace、knowledge、run 命令。
- `/resume` 不作为项目层主命令展示；继续已有 session 由 `/run` 无 prompt 进入 setup picker 后选择。
- `/run` 是新 run/session 与继续已有 session 的统一入口。
- Run 层不管理 Workspace；Workspace 的 list/show/init/switch/snapshot/revert 都回到 `Workspace ▸`。
- Run 层 `/help` 只展示 Run 层命令；除此之外，Run 层绝对不展示、不补全、不执行全局/项目层命令，包括 `/login`、`/submit`、`/test`。
- Run 层没有 `/approve`、`/reject`、`/approval`、`/plan`、`/step`、`/from`、`/plan-edit`、`/plan-add`、`/plan-del`、`/plan-move`；对应交互分别进入 Approval、Mode、Plan 审阅块或 Editor。
- Plan 审阅块不提供 inline step editor、insert step picker、delete step action 或 `Regenerate plan`；步骤结构修改统一进入 `Editor ▸`，保存退出后校验。
- Plan 审阅块的 `s/c` 只在 `Start execution` 确认计划之后出现；确认前输入 `s/c` 必须返回 `plan.not_approved`。
- Prompt 和 Knowledge 的编辑主入口分别是 `Prompt ▸ edit system`、`Knowledge ▸ edit <name|config-path>`。
- 页面内跨组命令必须提示 `back` 或项目层快捷路径。

### 24.2 `/exit`、`/close`、`back` 的层级语义

| 当前层级 | `/exit` 行为 | `back` 行为 |
|---|---|---|
| Prompt / Knowledge / Skill / Tool / Workspace 页面 | 返回项目层 | 返回项目层 |
| MCP 页面 | 返回 Tool 页面；若由 `/tool mcp` 直达，可返回项目层 | 返回 Tool 页面 |
| Run INSERT 层 | 进入 `run.exit.confirm`，先写 summary，再询问是否删除当前 Session；确认后回项目层 | 不适用 |
| Approval 页面 | 保持 run 暂停并停留在 `Approval ▸`，等待后续选择 | 不适用 |
| Mode 页面 | 取消未应用的 pending changes，返回 Run INSERT 层 | 不适用 |
| Plan 审阅块 | `Exit run` 结束当前 run，回项目层 | 不适用 |
| 项目层 | 等同 `/close`，关闭当前项目，回到 `devkit ▸` | 不适用 |
| DevKit 层 | 退出程序 | 不适用 |

`/close` 只在项目层展示，用于关闭当前项目但不退出 DevKit。

### 24.3 `/open` 与路径补全

`/open` 在项目外只打开项目或最近项目选择器；项目内可以打开最近项目，也可以作为文件预览入口，但编辑仍推荐 `/edit` 或页面 `edit`。

路径参数统一支持 Tab 补全：
- `/edit <path>`：项目内源文件。
- `Knowledge ▸ add <path>`：项目内 Markdown。
- `Tool ▸ test <name> --input @<path>`：项目内 JSON。
- `:write <path>`：NORMAL trace 导出路径。

不允许路径穿越项目根目录；secret 文件只显示路径和 redacted 状态，不打印值。

### 24.4 `/run` Setup 选择器

`/run` 无 prompt 时进入 run setup；setup 依次选择 session、workspace 和 Mode，完成后进入 `run:<session_id> ▸` 等待输入 prompt。选择已有 session 也在这里完成，不提供项目层 `/resume` 主命令：

```text
[10:23:05] ▸ Session picker
  ● New session
  ○ sess_042  "上次跑通的 prompt..."  ctx 41%  ws_008 available

[10:23:08] ▸ Workspace picker
  ● ws_008  versioned  current
  ○ ws_009  readonly   available

[10:23:12] ▸ Mode picker
  Plan control
    ● none
    ○ locked
    ○ editable
  Approval behavior
    ○ auto
    ● confirm
    ○ all

run:sess_001 ▸ _
```

选择已有 session 时，`/run` setup 显示可恢复 session：

```text
Select session:
  ● sess_042   "上次跑通的 prompt..."  ctx 41%  ws_008 available  2h ago
  ○ sess_017   "首次运行..."           ctx 78%  missing           1 day ago
  Esc cancel
```

若 session 的 workspace missing，不能静默新建；必须提示进入 `Workspace ▸ prune-missing` 或 `Workspace ▸ init`。

### 24.5 NORMAL 模式键位

NORMAL 模式不解析 DevKit slash 命令；`/pattern` 只搜索 Waterfall Stream。

```text
j / k              下一项 / 上一项
gg / G             顶部 / 底部
Ctrl+D / Ctrl+U    半屏下 / 上
Enter / o          展开当前 OP
c                  折叠当前 OP
E / Shift+E        下一个 / 上一个错误
W                  下一个警告
T                  打开当前 OP trace_ref
/pattern           搜索 Stream
n / N              下 / 上一个匹配
:write <path>      导出当前 trace
:diff              打开当前 run diff
:open-trace        等价 T
:next-error        等价 E
:q 或 Esc          回 INSERT
?                  键位帮助
```

### 24.6 错误定位和 Trace

E 键跳转规则：
1. 从当前光标之后找下一个 `✗` OP。
2. 到底后循环到第一个错误。
3. 跳转后自动展开 OP。
4. 无错误时显示 `No errors found`。

T 键打开规则：
1. 读取当前 OP 的 `trace_ref`。
2. 用 `$EDITOR` 打开。
3. 无 `trace_ref` 时显示 `No trace reference for this OP`。

### 24.7 旧命令兼容与删除

- 不提供离线查询命令；断网只通过 Topbar 和 `network.error NETWORK_OFFLINE` 输出。
- 不展示 `clear`、`normal`、`error` 等旧 slash 命令。
- Workspace 不使用旧的清理/重置命名；使用 `prune-missing`、`snapshot`、`revert`、`diff`。
- MCP 不提供外部包更新命令；`reload <name>` 只做 reconnect。工具暴露、schema 与权限通过 `tools/mcp/<server>.yaml` 编辑后由 `/sync mcp` 生成。

---


## 修订记录

- v0.4.1（2026-06-07）：与《devkit 产品设计文档总纲 V2》对齐 —— 版本号澄清（文档 v0.4.1 / 产品 trismind v0.5.1）；头部增加文档分工与 approval↔V2 控制策略术语桥接；**新增 §13.1A 批准操作**（payload 完整展示、once / tool@session / target@session 作用域、R4 不可会话级放行、写入审计与 Trace）；**新增 §13.2A 可编辑 Plan 的 `$EDITOR` 降级路径**（类 Kiro 计划面板 + `$EDITOR` 降级）；**§11 补全 skill 模板 / 工具开发（http+custom、code-as-schema、network 治理）/ 导入操作**；**§17.2 MCP add 补全三来源 + export allowlist + stdio 来源校验**。
- v0.4（2026-05-31）：心智模型重构 —— 页面化 → REPL；二模 → 双模（INSERT/NORMAL，取消 PLAN）；**完全取消 AI 辅助开发能力**，DevKit 退回纯工程化工具链（骨架/运行/测试/提交/trace/MCP）；`/update` 合并入 `/submit`；命令补全 UI 细化；启动方式扩展（cwd 识别 + `--resume`）；中断恢复语义分层；Bell + 通知；`/configure` 删除（拆分为 `/init` `/doctor` `/edit`）；Waterfall 视觉脱离 P05 原型风格；统一错误模板；**新增 §23 典型开发者旅程**（开发者手动编辑流程）。
- v0.3（2026-05-31）：初步交互设计重构版（被本版替换）。
