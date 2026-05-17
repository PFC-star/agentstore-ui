# DevKit 终端 UI 设计策略（一期）

## 1. 文档定位

本文档用于指导 DevKit 一期的终端 UI 设计与原型绘制。

适用范围：
- 仅面向 **终端 UI**（Terminal UI）
- 不包含复杂本地 GUI、Web IDE、多面板图形工作台
- 与当前产品方向保持一致：编辑器写代码 + 终端完成运行/检查/测试/发布

本文档目标：
1. 给产品经理一套可直接画原型的终端交互框架
2. 给研发一套可实现的终端信息结构与交互约束
3. 保证 UI 简洁、可折叠、可追踪、可定位问题

---

## 2. 一期 UI 设计总原则

### 2.1 极简优先

终端 UI 的目标不是“展示全部信息”，而是“先让用户看对信息”。

默认只显示：
- 当前任务状态
- 当前步骤
- 当前阻塞原因
- 本步关键输入/输出摘要
- 下一步建议动作

补充：
- 冗长日志默认折叠，仅显示占位提示（如 `[View 124 lines of output...]`）
- 长输出必须“先摘要、后详情”，避免刷屏淹没关键状态

### 2.2 结构化优先

所有输出应可归入固定模块，避免自由散文式日志。

统一模块：
1. Run Header
2. Plan Status
3. Waterfall Steps
4. Diagnostics / Errors
5. Summary
6. File Pointers

### 2.3 折叠优先

默认折叠详细内容，按需展开。

- 默认层级：显示摘要行
- 展开后：显示完整 payload
- 详情视图：单模块深挖（输入、输出、耗时、token、错误）

### 2.4 键盘优先

终端 UI 必须无鼠标可用。

建议键位：
- `↑ / ↓`：切换模块
- `→`：展开模块
- `←`：收起模块
- `Enter`：进入模块详情
- `Esc`：退出详情
- `f`：仅显示失败步骤
- `a`：显示全部步骤
- `p`：聚焦 Plan 区
- `t`：聚焦 Tracing 区

### 2.5 可追溯优先

每一屏信息都必须能落到文件证据。

至少展示：
- `run_id`
- `trace_id`
- 当前 trace 文件路径
- 一键提示开发者去查看 `.adk/runs/<run_id>/trace.jsonl`

补充：
- 对产物路径输出可点击链接（支持终端超链接时优先）
- 示例：`file://./output/main.py` 或终端 OSC-8 链接

### 2.6 视觉一致性优先

一期终端 UI 必须统一：
- Icon 体系（同一语义只用一套图标）
- 语义颜色（success/error/warn/info/running）
- 排版（仅等宽字体）
- 边界容器（Artifact 卡片、详情框）

避免同一状态在不同页面出现不同符号与不同色义。

---

## 3. 终端 UI 参考风格（对标 Claude Code 类体验）

参考方向不是复制视觉，而是借鉴交互心智：

1. 输出分块明确，而非连续滚屏
2. 正在发生的动作始终可见
3. 错误出现时上下文不丢失
4. 摘要与详情之间切换成本低
5. 屏幕占用受控，不靠巨量日志轰炸

补充体验要求：
6. AI 文本输出支持“打字机效应”（匀速流动，不突兀跳块）
7. 耗时任务具备进度反馈（Spinner 或 Progress Bar）
8. 优先使用行内覆盖刷新，而非持续换行刷屏

---

## 4. 信息架构（IA）

## 4.1 顶部：Run Header（固定）

字段建议：
- Agent 名称
- 命令（run/check/test/publish）
- `run_id`
- `profile`
- workspace 模式（ephemeral/persistent）
- 当前状态（running/blocked/failed/completed）
- 启动时间 + 已耗时

## 4.2 第二层：Plan Status（固定/半固定）

字段建议：
- `plan_id`
- `plan_state`（drafted/executing/blocked/replanned/completed/failed）
- 总步骤数 / 已完成数
- 当前步骤标题
- 阻塞原因（如 `HIL_REQUIRED`, `POLICY_DENY`）

设计要求：
- Plan 必须常驻可见（至少摘要常驻）
- 发生 replanned 时明显提示版本变化

## 4.3 主体：Tracing Waterfall（可滚动）

按 step 卡片化展示，建议每步结构一致：

- Step 标题：`[Step 03] Tool Call: mcp.github.create_issue`
- 状态：`success / failed / blocked / skipped`
- 核心指标：`duration_ms`, `token_in`, `token_out`
- 摘要一行
- 可展开详情（输入、输出、错误、证据）

建议事件类型顺序：
1. LLM Input
2. Reasoning Summary
3. Plan Update（可选）
4. Tool Call
5. Knowledge Retrieval
6. Approval/HIL
7. TDC Check
8. Output

## 4.4 底部：Summary + Next Action

必须有：
- 总耗时
- 最大耗时步骤
- token 统计
- 失败步骤计数
- 推荐下一步命令（如 `adk run --from-step step_05`）

---

## 5. 折叠/展开策略

### 5.1 折叠层级

建议三层：
- L0（默认）：仅摘要
- L1（展开）：关键信息 + 简短 payload
- L2（详情）：完整 JSON / 原始文本

### 5.2 默认展开规则

默认展开：
- 当前执行步骤
- 最近一个失败步骤
- 最近一个 blocked 步骤

默认折叠：
- 历史成功步骤
- 大 payload 内容

### 5.3 大内容处理

对于大 JSON / 长文本：
- 主屏仅显示前 N 行 + 字节长度
- 提供“进入详情”查看全部
- 主屏禁止无限展开挤占空间

---

## 6. 状态与视觉语义（终端可实现）

### 6.1 Icon 体系（统一）

建议固定图标映射：
- `✅` success
- `❌` failed
- `⏳` running
- `⛔` blocked
- `⚠️` warning
- `ℹ️` info
- `🧠` LLM
- `🛠️` Tool
- `📚` Retrieval
- `🗺️` Plan
- `📦` Artifact

同一语义不应在不同页面切换图标。

### 6.2 语义配色（Semantic Coloring）

建议采用高对比但柔和的暗色语义配色（终端友好）：
- 背景：深灰（约 `#1A1A1A`）
- Success：磷光绿
- Info：冰蓝
- Warning：余烬橙
- Error：高对比红
- Muted：中灰

要求：
- 颜色只做增强，不做唯一信息承载
- 所有状态必须带文字（如 `status=failed`）

### 6.3 排版规范

仅使用等宽字体（Monospaced Fonts），建议：
- JetBrains Mono
- Fira Code
- 或终端默认等宽字体

目标：
- 代码与表格对齐稳定
- 卡片边界与缩进层级清晰

### 6.4 实时刷新机制（ANSI 控制符）

对于运行中状态，优先使用 ANSI 控制符覆盖刷新当前行或当前块，而不是不断追加新行。

适用场景：
- Spinner 动画
- 进度条更新
- 当前步骤耗时实时增长

目标：
- 降低滚屏噪声
- 保持关键信息常驻可见

建议所有状态都带文本关键词：
- `status=failed`
- `state=blocked`

### 6.5 代码与差异高亮

必须支持 ANSI 高亮：
- 代码片段语法高亮（至少关键字/字符串/注释）
- JSON 字段层级高亮
- 差异预览高亮

文件树变更预览建议对齐 Git 心智：
- 绿色：新增（`A`）
- 红色：删除（`D`）
- 黄色：修改（`M`）

示例：
```text
A  output/main.py
M  workspace/report.md
D  workspace/old_notes.txt
```

### 6.6 进度反馈规范

耗时任务（如 RAG 检索、Skill 执行）优先显示进度条：

```text
[====>      ] 40%
```

无法估算进度时使用 Spinner：

```text
/ - \\ |
```

选择规则：
- 可估算总量：用进度条
- 不可估算总量：用 Spinner

---

## 7. 错误态设计（重点）

### 7.1 Tool / MCP 错误

必须显示：
- tool 类型（builtin/mcp/custom）
- tool 名称
- 输入参数摘要
- 错误码
- 错误信息
- 是否可重试（retryable）

### 7.2 Error as Observation 呈现

当工具报错时：
- 不打断整条 waterfall
- 在当前 step 内输出结构化 observation
- 后续显示模型是否触发自我修正

### 7.3 失败后引导

失败后底部必须给“下一步操作建议”：
- 重试命令
- 从某步续跑命令
- 查看 trace 文件命令

补充：
- 若存在日志折叠块，应显示可展开提示（如 `[View 124 lines of output...]`）
- 错误必须附带最短修复路径（命令或文件位置）

---

## 8. 终端原型最小页面集（给产品画图）

为了保证原型“全面细致”，一期建议按“页面目录 + 页面定位 + 链接关系”来画，而不是只画单页示意。

### 8.1 页面目录（Page Catalog）

| 页面 ID | 页面名称 | 功能定位 | 典型入口 | 典型去向 |
|---|---|---|---|---|
| [P00](#P00) | 工程总览页 | 展示当前工程健康度、最近运行、快捷命令入口 | `adk` / `adk doctor` | [P01](#P01) / [P10](#P10) / [P20](#P20) |
| [P01](#P01) | 项目库列表页 | 管理本地项目库，选择或创建工程 | `adk projects` / P00 快捷入口 | [P02](#P02) / [P04](#P04) / [P07](#P07) |
| [P02](#P02) | 新建项目向导页 | 建立项目库中的新项目（模板、Profile、Workspace） | P01 中 `New Project` | [P03](#P03) |
| [P03](#P03) | 初始化结果页 | 展示脚手架生成结果、下一步命令 | P02 提交后 | [P04](#P04) / [P08](#P08) |
| [P04](#P04) | 项目工作台页 | 文件树、最近编辑、待办、快捷运行入口 | P01 进入项目 | [P05](#P05) / [P10](#P10) / [P07](#P07) |
| [P05](#P05) | 文件编辑页 | 编辑单文件（Prompt/Config/Code）并查看变更 | P04 选择文件 | [P06](#P06) / [P10](#P10) |
| [P06](#P06) | 文件编辑逻辑页 | 编辑规则检查、变量注入预览、schema 校验 | P05 触发 `Validate` | [P05](#P05) / [P09](#P09) |
| [P07](#P07) | 使用指南页 | 面向开发者的分步使用说明和最佳实践 | P01/P04 Help | [P08](#P08) / [P09](#P09) / [P10](#P10) |
| [P08](#P08) | 终端命令指南页 | 命令速查、参数说明、常见组合命令 | P03/P07 | [P10](#P10) / [P20](#P20) / [P40](#P40) |
| [P09](#P09) | Tool 文件编辑指南页 | tool 声明文件编辑、权限声明、错误映射规则 | P06/P07 | [P05](#P05) / [P10](#P10) |
| [P10](#P10) | 运行中主界面 | 主执行面，展示 Run Header + Plan + Waterfall | `adk run` | [P11](#P11) / [P12](#P12) / [P13](#P13) / [P14](#P14) |
| [P11](#P11) | Plan 详情页 | 展示 plan 版本、步骤清单、replan 历史 | P10 按 `p` / `Enter` | [P10](#P10) / [P12](#P12) |
| [P12](#P12) | Step 详情页 | 单步输入输出、token、耗时、证据、错误 | P10 选中 step 后 `Enter` | [P10](#P10) / [P13](#P13) / [P15](#P15) |
| [P13](#P13) | Tool/MCP 错误页 | 错误语义化展示 + 修复建议 + 重试入口 | P10/P12 遇错误自动进入 | [P10](#P10) / [P16](#P16) |
| [P14](#P14) | HIL 阻塞页 | 审批等待、阻塞原因、可恢复动作 | P10 遇 `blocked` 自动进入 | [P10](#P10) / [P11](#P11) |
| [P15](#P15) | Knowledge 详情页 | 展示召回来源、chunks、过滤结果 | P12 中 retrieval step | [P12](#P12) / [P10](#P10) |
| [P16](#P16) | Error as Observation 页 | 错误结构化对象 + 模型自纠正状态 | P13 进入详情 | [P13](#P13) / [P10](#P10) |
| [P20](#P20) | Check 结果页 | 配置、依赖、权限、环境一致性检查结果 | `adk check` | [P21](#P21) / [P22](#P22) / [P00](#P00) |
| [P21](#P21) | Check 问题详情页 | 单问题定位、文件路径、修复命令 | P20 选中问题 `Enter` | [P20](#P20) |
| [P22](#P22) | Safety Linter 页 | 语义风险提示与严重级别分组 | `adk check --safety` | [P20](#P20) |
| [P30](#P30) | Test / Eval 结果页 | 测试通过率、失败用例、断言类型统计 | `adk test` | [P31](#P31) / [P32](#P32) / [P00](#P00) |
| [P31](#P31) | 用例详情页 | 单用例输入、预期、实际、断言差异 | P30 选中用例 `Enter` | [P30](#P30) |
| [P32](#P32) | 回归对比页 | 当前版本 vs 基线版本差异 | `adk test --compare` | [P30](#P30) |
| [P40](#P40) | Publish 预检页 | 发布前清单、风险项、阻塞项 | `adk publish --dry-run` | [P41](#P41) / [P42](#P42) |
| [P41](#P41) | Publish 执行页 | 构建/上传/签发进度 | `adk publish` | [P42](#P42) |
| [P42](#P42) | 发布结果页 | 版本号、产物摘要、后续操作 | P41 完成后 | [P00](#P00) / [P10](#P10) |
| [P50](#P50) | Trace 浏览页 | 按 run/trace 查询历史日志 | `adk trace open <run_id>` | [P51](#P51) / [P10](#P10) |
| [P51](#P51) | Trace JSONL 详情页 | 单条 event 结构化查看 | P50 选中 event `Enter` | [P50](#P50) |

说明：
- [P01](#P01)-[P09](#P09) 覆盖“项目库建立到文件编辑”的开发前置链路。
- [P10](#P10) 是运行态核心页，[P20](#P20)/[P30](#P30)/[P40](#P40) 是质量与发布主路径。
- [P11](#P11)/[P12](#P12)/[P13](#P13)/[P15](#P15)/[P16](#P16) 属于“运行态子页面”。
- [P50](#P50)/[P51](#P51) 是历史复盘页，不直接参与本次执行但强依赖排障。

### 8.2 页面大体样式模板（统一骨架）

所有页面建议采用同一终端骨架，保证心智一致：

1. `Header`（固定）：页面名、run_id/profile、状态
2. `Primary Panel`（主体）：当前页面主内容
3. `Secondary Panel`（可选）：详情/证据/差异
4. `Footer`（固定）：快捷键 + 下一步命令

页面样式不做花式变化，重点保持：
- 同一图标语义
- 同一色义
- 同一折叠行为
- 同一键位模型

### 8.3 页面低保真定义（按页面）

下面不是“画图成稿”，而是每页线框定义，可直接交给设计师落图。

#### P10 运行中主界面（核心）

**功能定位**：执行主控台。开发者 80% 时间停留在此页。

**线框结构**：
- Header：Agent / cmd / run_id / profile / status
- Plan Strip：plan_id / state / step x/y / blocked reason
- Waterfall List：按 step 折叠展示
- Summary Strip：耗时、token、失败计数
- Footer：`Enter` 详情、`p` Plan、`f` 失败过滤

#### P01 项目库列表页

**功能定位**：开发者入口页，管理项目库、检索项目、查看状态。

**线框结构**：
- Project Search：关键字、标签、最近打开
- Project List：名称 / 最近修改时间 / profile / 健康度
- Quick Actions：新建、克隆模板、导入已有目录
- Footer：`n` 新建、`Enter` 打开、`?` 帮助

#### P02 新建项目向导页

**功能定位**：标准化建库流程，避免手工初始化不一致。

**线框结构**：
- Stepper：基础信息 -> 模板 -> Profile -> Workspace 授权
- Form：project_id、display_name、template、runtime
- Preview：将生成的目录结构和关键文件
- Footer：`Ctrl+S` 创建、`Esc` 取消

#### P03 初始化结果页

**功能定位**：展示初始化产物和“下一步命令”。

**线框结构**：
- Result Banner：success/warn/fail
- Created Files：`agent.toml`、`prompt/`、`tools/`、`tests/`
- Next Cmd：`adk run` / `adk check` / `adk help`
- Footer：`Enter` 进入工作台

#### P04 项目工作台页

**功能定位**：项目内导航中心，承接“文件编辑”和“运行”。

**线框结构**：
- Left：文件树（Prompt、Tool、Config、Test）
- Right Top：最近变更文件
- Right Bottom：快捷命令卡片
- Footer：`e` 编辑、`r` 运行、`h` 指南

#### P05 文件编辑页

**功能定位**：单文件编辑视图，支持差异预览与保存前校验。

**线框结构**：
- Header：文件路径、类型、是否脏标记
- Main Editor：文本编辑区（支持行号）
- Diff Panel：当前修改与上次保存差异
- Footer：`Ctrl+S` 保存、`v` 校验、`d` 差异

#### P06 文件编辑逻辑页

**功能定位**：解释“编辑后的系统行为”，防止配置改动不可见。

**线框结构**：
- Validation Summary：schema / lint / policy 结果
- Variable Injection Preview：渲染后的变量样例
- Runtime Impact：影响到的 mode/tool/permission
- Footer：`r` 返回编辑、`o` 打开 Tool 指南

#### P07 使用指南页

**功能定位**：开发者任务导向使用说明，不是纯文档列表。

**线框结构**：
- Quick Start：3 步起跑（建库、编辑、运行）
- Task Recipes：新增工具、调试失败、发布前检查
- Common Pitfalls：常见错误与定位方式
- Footer：`c` 命令指南、`t` Tool 指南

#### P08 终端命令指南页

**功能定位**：命令速查和参数说明。

**线框结构**：
- Command Groups：`project`/`run`/`check`/`test`/`publish`
- Command Detail：语法、参数、示例
- Preset Flows：常用命令组合（从建库到发布）
- Footer：`Enter` 执行示例、`b` 回指南

#### P09 Tool 文件编辑指南页

**功能定位**：规范 Tool 文件编辑逻辑，统一参数、权限、错误映射。

**线框结构**：
- Tool Schema：字段定义与必填校验
- Permission Matrix：read/write/net/hil 声明
- Error Mapping：错误码与 retryable 规则
- Footer：`e` 回编辑、`x` 复制模板

#### P11 Plan 详情页

**功能定位**：解释“为什么这么执行、为何重规划”。

**线框结构**：
- Plan Meta：plan_id、version、created_at
- Step Table：step_id / title / state / owner
- Replan History：旧 plan -> 新 plan diff
- Footer：返回主页、跳转到具体 step

#### P12 Step 详情页

**功能定位**：单步排障中心。

**线框结构**：
- Step Header：step_id / event_type / status
- Input Block（折叠）
- Output Block（折叠）
- Metrics：duration/token/cost
- Evidence Links：trace_id / artifact path

#### P13 Tool/MCP 错误页

**功能定位**：工具失败时快速定位“参数错、权限错、连通错、超时错”。

**线框结构**：
- Error Header：tool_type/tool_name/error_code
- Inputs 摘要
- Error Observation JSON（可展开）
- Retryability + 建议命令
- Related Trace Link

#### P14 HIL 阻塞页

**功能定位**：把“等待审批”解释清楚，避免误判系统卡死。

**线框结构**：
- Block Header：state=blocked
- Approval Reason
- Requested Action Summary
- Wait / Cancel / Back

#### P20 Check 结果页

**功能定位**：静态检查总入口。

**线框结构**：
- Result Header：PASS/WARN/FAIL 计数
- Issue List：按严重级别分组
- 每项显示：code / file / quick-fix cmd

#### P30 Test/Eval 结果页

**功能定位**：质量门禁页。

**线框结构**：
- Pass Rate + Assertion 分布
- 失败用例列表
- deterministic / llm_judge / schema_check 三分栏统计

#### P40 Publish 预检页

**功能定位**：发布前收口清单。

**线框结构**：
- Checklist：依赖/权限/治理/测试/版本
- Blocking Items
- `publish` 前置确认

#### P50 Trace 浏览页

**功能定位**：历史复盘入口。

**线框结构**：
- Run Selector
- Event Timeline（折叠）
- JSONL Preview
- Jump to run/step

### 8.4 页面链接关系定义（Navigation Graph）

#### 主链路

`[P00](#P00) -> [P01](#P01) -> [P02](#P02) -> [P03](#P03) -> [P04](#P04) -> [P05](#P05) -> [P06](#P06) -> [P10](#P10) -> [P20](#P20) -> [P30](#P30) -> [P40](#P40) -> [P41](#P41) -> [P42](#P42) -> [P00](#P00)`

`[P07](#P07) -> [P08](#P08) -> [P10](#P10)`

`[P06](#P06) -> [P09](#P09) -> [P05](#P05)`

#### 运行态支链路

`[P10](#P10) -> [P11](#P11)`

`[P10](#P10) -> [P12](#P12) -> ([P13](#P13) | [P15](#P15) | [P16](#P16)) -> [P10](#P10)`

`[P10](#P10) -> [P14](#P14) -> [P10](#P10)`

#### 质量与复盘支链路

`[P20](#P20) -> [P21](#P21) -> [P20](#P20)`

`[P20](#P20) -> [P22](#P22) -> [P20](#P20)`

`[P30](#P30) -> [P31](#P31) -> [P30](#P30)`

`[P30](#P30) -> [P32](#P32) -> [P30](#P30)`

`[P10](#P10) -> [P50](#P50) -> [P51](#P51) -> [P50](#P50)`

### 8.5 原型绘制顺序建议

建议按优先级分两批画：

**第一批（必须）**
1. [P01](#P01) 项目库列表页
2. [P02](#P02) 新建项目向导页
3. [P05](#P05) 文件编辑页
4. [P06](#P06) 文件编辑逻辑页
5. [P10](#P10) 运行中主界面
6. [P13](#P13) Tool/MCP 错误页

**第二批（增强）**
1. [P07](#P07) 使用指南页
2. [P08](#P08) 终端命令指南页
3. [P09](#P09) Tool 文件编辑指南页
4. [P40](#P40) Publish 预检页
5. [P50](#P50) Trace 浏览页

### 8.6 完整流程示例（串联全部页面）

下面给一条“从开发到发布，再到复盘”的完整示例，确保页面关系可直接用于画图与走查。

#### 场景设定

- Agent：`finance-assistant`
- 任务：读取财报 -> 检索知识 -> 调用 MCP 写 issue -> 产出报告
- 问题：MCP 调用超时 + 一次 HIL 阻塞

#### 页面流转（端到端）

1. 进入 [P00](#P00)（工程总览）查看工程健康和最近运行
2. 跳转 [P01](#P01)（项目库列表）选择项目或新建
3. 在 [P01](#P01) 选择 `New Project` 进入 [P02](#P02) 完成项目初始化配置
4. 在 [P03](#P03) 查看初始化结果与下一步命令
5. 进入 [P04](#P04)（项目工作台），从文件树打开目标文件到 [P05](#P05)
6. 在 [P05](#P05) 编辑 Prompt/Tool 文件并触发校验，进入 [P06](#P06)
7. 在 [P06](#P06) 检查变量注入与运行影响；若是 Tool 文件，跳 [P09](#P09) 查看编辑指南
8. 如需操作说明，从 [P04](#P04) 打开 [P07](#P07)（使用指南）再到 [P08](#P08)（命令指南）
9. 执行 `adk run` 进入 [P10](#P10)（运行中主界面）
10. 在 [P10](#P10) 打开 Plan 进入 [P11](#P11)，确认当前 plan 与 step
11. 回到 [P10](#P10)，进入某个 step 详情到 [P12](#P12)
12. 在 [P12](#P12) 发现 retrieval step，跳转 [P15](#P15) 查看知识召回细节
13. 回到 [P12](#P12)，下一个 tool step 报错，进入 [P13](#P13)
14. 在 [P13](#P13) 展开错误 observation，进入 [P16](#P16) 查看结构化错误与自纠正
15. 运行继续时触发审批，自动进入 [P14](#P14)（HIL 阻塞）
16. 审批通过后返回 [P10](#P10)，任务结束
17. 执行 `adk check` 进入 [P20](#P20)（检查结果）
18. 在 [P20](#P20) 打开单问题进入 [P21](#P21)，查看修复命令
19. 在 [P20](#P20) 打开语义风险进入 [P22](#P22)（Safety Linter）
20. 执行 `adk test` 进入 [P30](#P30)（测试总览）
21. 从 [P30](#P30) 进入 [P31](#P31)（用例详情）和 [P32](#P32)（回归对比）
22. 执行 `adk publish --dry-run` 进入 [P40](#P40)（发布预检）
23. 执行 `adk publish` 进入 [P41](#P41)（发布执行）
24. 发布完成进入 [P42](#P42)（发布结果）
25. 后续复盘执行 `adk trace open <run_id>` 进入 [P50](#P50)，选中 event 进入 [P51](#P51)
26. 复盘后可回 [P10](#P10) 重跑，或回 [P00](#P00) 开启下一轮

#### 链路总结

`[P00](#P00) -> [P01](#P01) -> [P02](#P02) -> [P03](#P03) -> [P04](#P04) -> [P05](#P05) -> [P06](#P06) -> [P09](#P09) -> [P05](#P05) -> [P07](#P07) -> [P08](#P08) -> [P10](#P10) -> [P11](#P11) -> [P10](#P10) -> [P12](#P12) -> [P15](#P15) -> [P12](#P12) -> [P13](#P13) -> [P16](#P16) -> [P13](#P13) -> [P10](#P10) -> [P14](#P14) -> [P10](#P10) -> [P20](#P20) -> [P21](#P21) -> [P20](#P20) -> [P22](#P22) -> [P20](#P20) -> [P30](#P30) -> [P31](#P31) -> [P30](#P30) -> [P32](#P32) -> [P30](#P30) -> [P40](#P40) -> [P41](#P41) -> [P42](#P42) -> [P50](#P50) -> [P51](#P51) -> [P50](#P50) -> [P10](#P10)/[P00](#P00)`

### 8.7 每个页面的简版画图稿（ASCII 草图）

说明：以下是“可直接画低保真”的细化框架。每页统一包含：输入上下文、输出结果、错误信息、恢复动作。

<a id="P00"></a>
#### P00 工程总览页

```text
┌─ P00 工程总览 ─ profile=dev ───────────────────────────────────────────────────┐
│ 输入上下文   profile=dev  workspace=persistent  last_open=finance-assistant    │
│ 输出结果     health: PASS12/WARN2/FAIL0  recent_runs: run_101✅ run_102❌       │
│ 错误信息     最近失败: run_102 code=MCP_TIMEOUT step=tool_call                 │
│ 恢复动作     [1]进入项目库(P01) [2]查看失败运行(P10) [3]打开复盘(P50)         │
│ Footer       Enter=项目库  r=run  c=check  t=test  p=publish  ?=帮助            │
└───────────────────────────────────────────────────────────────────────────────────┘
```

<a id="P01"></a>
#### P01 项目库列表页

```text
┌─ P01 项目库列表 ─ filter=all sort=updated ─────────────────────────────────────┐
│ 输入上下文   query="finance" tag=prod-ready                                   │
│ 输出结果     ▶ finance-assistant(dev,WARN)  hr-ops-agent(test,PASS)           │
│ 错误信息     support-bot 打开失败: workspace_path_not_found                    │
│ 恢复动作     n=新建(P02)  i=导入目录  Enter=打开(P04)  l=查看日志               │
│ Footer       ↑↓选择  /搜索  Del删除  Esc返回(P00)                               │
└───────────────────────────────────────────────────────────────────────────────────┘
```

<a id="P02"></a>
#### P02 新建项目向导页

```text
┌─ P02 新建项目向导 ─ step 2/4 模板选择 ─────────────────────────────────────────┐
│ 输入上下文   project_id=finance-assistant  runtime=python3.12                │
│ 输入表单     template=[analysis_rag] profile=dev workspace_mode=persistent   │
│ 输出预览     create: agent.toml / prompt/ / tools/ / tests/                  │
│ 错误信息     project_id 冲突: finance-assistant already exists                │
│ 恢复动作     rename_id / use --force / 返回上一步                              │
│ Footer       Ctrl+S创建  Tab下一步  Shift+Tab上一步  Esc取消                   │
└───────────────────────────────────────────────────────────────────────────────────┘
```

<a id="P03"></a>
#### P03 初始化结果页

```text
┌─ P03 初始化结果 ─ status=success ───────────────────────────────────────────────┐
│ 输入上下文   source=P02 template=analysis_rag profile=dev                    │
│ 输出结果     A agent.toml A prompt/system.md A tools/github_issue.yaml       │
│ 错误信息     tools/mcp_jira.yaml 初始化警告: missing auth placeholder         │
│ 恢复动作     open_file(P05) / open_guide(P09) / re-init with template         │
│ Next Cmd      adk run / adk check / adk test                                  │
│ Footer        Enter=工作台(P04)  c=命令指南(P08)                               │
└───────────────────────────────────────────────────────────────────────────────────┘
```

<a id="P04"></a>
#### P04 项目工作台页

```text
┌─ P04 项目工作台 ─ finance-assistant ───────────────────────────────────────────┐
│ 输入上下文   selected_profile=dev  selected_branch=main                      │
│ 输出结果     文件树 + Recent Changes(M prompt/task.md, A tools/mcp_jira.yaml)│
│ 错误信息     tests/cases/smoke_eval.yaml parse_error(line=17)                │
│ 恢复动作     e=编辑(P05) fix_test_file / r=运行(P10) / h=指南(P07)           │
│ Quick Cmd    adk run | adk check | adk test | adk publish --dry-run          │
│ Footer       Enter打开文件  /过滤  t=trace(P50)                               │
└───────────────────────────────────────────────────────────────────────────────────┘
```

<a id="P05"></a>
#### P05 文件编辑页

```text
┌─ P05 文件编辑 ─ prompt/task.md ─ dirty=* ──────────────────────────────────────┐
│ 输入区(Line)  01 # Task Prompt                                                │
│               02 你是财报分析助手...                                           │
│               03 {{company}} {{fiscal_year}} {{company_code}}                 │
├────────────────────────────────────────────────────────────────────────────────┤
│ 输出区(Diff)  - {{year}}   + {{fiscal_year}}                                  │
│ 输出区(预览)  render_stub: 你是财报分析助手，请分析 {{company}} 在 {{fiscal... │
│ 错误信息      unresolved var: company_code (rule=PL204, severity=WARN)       │
│ 恢复动作      添加默认值 / profile注入映射 / 跳转校验(P06)                    │
│ Footer        Ctrl+S保存  v校验  d差异  o打开Tool指南(P09)  b返回(P04)         │
└───────────────────────────────────────────────────────────────────────────────────┘
```

<a id="P06"></a>
#### P06 文件编辑逻辑页

```text
┌─ P06 编辑逻辑校验 ─ prompt/task.md ────────────────────────────────────────────┐
│ 输入上下文     source=P05 save_draft=on profile=dev                          │
│ 输出结果       schema=PASS lint=WARN(1) injection_preview=generated          │
│ 输入变量渲染   company=Apple fiscal_year=2025 company_code=<missing>         │
│ 输出渲染       你是财报分析助手，请分析 Apple 在 2025 财年的表现...           │
│ 错误信息       PL204 variable_not_bound(company_code)                         │
│ 恢复动作       add var mapping / set default / 回编辑(P05) / Tool指南(P09)   │
└───────────────────────────────────────────────────────────────────────────────────┘
```

<a id="P07"></a>
#### P07 使用指南页

```text
┌─ P07 使用指南 ─ task-oriented ─────────────────────────────────────────────────┐
│ 输入上下文   当前任务=“新增 Tool 并发布”                                       │
│ 输出结果     推荐路径: P01->P02->P05->P06->P10->P20->P30->P40                │
│ 常见报错      MCP_TIMEOUT / PROFILE_MISMATCH / SCHEMA_FAIL                    │
│ 修复建议      timeout重试、profile对齐、schema模板补全                        │
│ 恢复动作      c=命令指南(P08) t=Tool指南(P09) r=开始运行(P10)                 │
└───────────────────────────────────────────────────────────────────────────────────┘
```

<a id="P08"></a>
#### P08 终端命令指南页

```text
┌─ P08 终端命令指南 ─ group=run/check/test ──────────────────────────────────────┐
│ 输入上下文   cmd_group=run  profile=dev                                       │
│ 输出结果     adk run --input q.md --profile dev                               │
│ 输出示例     success: run_id=run_201  fail: code=MCP_TIMEOUT step=07          │
│ 错误信息     unknown option: --profle (did you mean --profile?)              │
│ 恢复动作     Enter执行示例  y复制命令  b回指南(P07)                            │
└───────────────────────────────────────────────────────────────────────────────────┘
```

<a id="P09"></a>
#### P09 Tool 文件编辑指南页

```text
┌─ P09 Tool 文件编辑指南 ─ tools/mcp_jira.yaml ─────────────────────────────────┐
│ 输入定义      input_schema: {issue_title:string, assignee:string?}           │
│ 输出定义      output_schema: {issue_id:string, url:string, status:string}    │
│ 错误映射      E_TIMEOUT->retryable=true / E_AUTH->retryable=false            │
│ 观测结构      observation: {status,error_code,message,retry_after_ms?}        │
│ 错误信息      permission missing: net:https://api.atlassian.com               │
│ 恢复动作      x插入模板  e回编辑(P05)  v重新校验(P06)                          │
└───────────────────────────────────────────────────────────────────────────────────┘
```

<a id="P10"></a>
#### P10 运行中主界面

```text
┌─ P10 运行中 ─ run_id=run_102 profile=dev status=running ───────────────────────┐
│ 输入上下文   cmd=adk run --input q1.md  workspace=persistent elapsed=00:48    │
│ Plan状态     plan_09 executing step=2/6 current=fetch_filing                  │
├────────────────────────────────────────────────────────────────────────────────┤
│ ▶ Step01 LLM Input                 ✅ 120ms tk:210/30                           │
│ ▼ Step02 Tool:mcp.sec_api          ⏳  80ms tk:0/0                              │
│   输入(input)  {ticker:"AAPL", year:2025}                                     │
│   输出(output) pending... spinner:/-\|                                          │
│   错误(error)  none                                                             │
│ ▶ Step03 Retrieval                 ○  --                                       │
├────────────────────────────────────────────────────────────────────────────────┤
│ 汇总输出     total=1.8s fail=0 blocked=0 token=2120                            │
│ 恢复动作     Enter=Step详情(P12) p=Plan(P11) f=失败筛选 t=Trace(P50)           │
└───────────────────────────────────────────────────────────────────────────────────┘
```

<a id="P11"></a>
#### P11 Plan 详情页

```text
┌─ P11 Plan 详情 ─────────────────────────────────────────────────────────────────┐
│ 输入上下文   run_id=run_102 selected_plan=plan_09:v3                          │
│ 输出结果     step_01 completed / step_02 executing / step_03 pending           │
│ 变更信息     replan v2->v3 reason=timeout policy=auto_replan                   │
│ 错误信息     step_04 被标记 blocked: approval_required                         │
│ 恢复动作     Enter看step(P12)  b回运行页(P10)                                  │
└───────────────────────────────────────────────────────────────────────────────────┘
```

<a id="P12"></a>
#### P12 Step 详情页

```text
┌─ P12 Step 详情 ─ step_02 tool_call ────────────────────────────────────────────┐
│ 输入(input)     tool=mcp.sec_api args={ticker:AAPL,year:2025}                │
│ 输出(output)    {price:150.0,currency:USD,source:sec_cache}                  │
│ 指标(metrics)   duration=80ms token=0/0 cost=$0.00                            │
│ 证据(evidence)  trace_id=trc_01J... artifact=output/price.json               │
│ 错误(error)     none / last_error=MCP_TIMEOUT(attempt=1)                      │
│ 恢复动作        open_error(P13) open_retrieval(P15) back(P10)                 │
└───────────────────────────────────────────────────────────────────────────────────┘
```

<a id="P13"></a>
#### P13 Tool/MCP 错误页

```text
┌─ P13 Tool/MCP 错误 ────────────────────────────────────────────────────────────┐
│ 输入(input)     tool=mcp.github.create_issue args={repo, title, body}        │
│ 输出(output)    none (call_failed)                                              │
│ 错误(error)     code=MCP_TIMEOUT message="upstream timeout 30s"              │
│ 错误细节        retryable=true retry_after_ms=5000 transport=http             │
│ 观测对象        observation={status:error,code:MCP_TIMEOUT,tool:mcp.github...}│
│ 恢复动作        retry_now / adk run --from-step step_07 / open_trace(P50)     │
└───────────────────────────────────────────────────────────────────────────────────┘
```

<a id="P14"></a>
#### P14 HIL 阻塞页

```text
┌─ P14 HIL 阻塞 ──────────────────────────────────────────────────────────────────┐
│ 输入上下文     step=09 action=write_file target=workspace/report.md           │
│ 输出结果       state=blocked approver=owner@company.com                       │
│ 错误/风险      policy gate: high-risk file overwrite                           │
│ 恢复动作       wait / request_again / cancel_run / back(P10)                  │
│ 审批结果区     approved_at / denied_reason / audit_id                          │
└───────────────────────────────────────────────────────────────────────────────────┘
```

<a id="P15"></a>
#### P15 Knowledge 详情页

```text
┌─ P15 Knowledge 详情 ───────────────────────────────────────────────────────────┐
│ 输入(query)     "AAPL 2025 fiscal guidance"                                   │
│ 输出(results)   selected_chunks=4/20 source=kb/finance_2025.md               │
│ 过滤(filters)   policy=on confidence>0.7 recency<365d                         │
│ 错误(error)     chunk_11 dropped: low_confidence(0.42)                        │
│ 恢复动作        relax_filter / open_chunk / back(P12)                         │
└───────────────────────────────────────────────────────────────────────────────────┘
```

<a id="P16"></a>
#### P16 Error as Observation 页

```text
┌─ P16 Error as Observation ─────────────────────────────────────────────────────┐
│ 输入上下文     from=P13 model=gpt-5.3-codex mode=auto                         │
│ 输出(observation) {status:error,code:MCP_TIMEOUT,retryable:true,...}          │
│ 输出(自纠正)    self_correction=triggered strategy=retry_with_backoff          │
│ 错误信息        second_attempt_failed: E_AUTH token_expired                    │
│ 恢复动作        refresh_auth / fallback_tool / back(P13)/continue(P10)        │
└───────────────────────────────────────────────────────────────────────────────────┘
```

<a id="P20"></a>
#### P20 Check 结果页

```text
┌─ P20 Check 结果 ───────────────────────────────────────────────────────────────┐
│ 输入上下文     cmd=adk check --profile dev                                     │
│ 输出结果       PASS=18 WARN=3 FAIL=1                                           │
│ 失败项         [FAIL] C102 profile mismatch file=profile.dev.toml             │
│ 警告项         [WARN] C205 prompt var unused file=prompt/task.md              │
│ 错误信息       check_aborted_items=0  parser_error=none                        │
│ 恢复动作       Enter问题详情(P21)  s=safety(P22)  f=auto-fix                  │
└───────────────────────────────────────────────────────────────────────────────────┘
```

<a id="P21"></a>
#### P21 Check 问题详情页

```text
┌─ P21 问题详情 ─ C102 ──────────────────────────────────────────────────────────┐
│ 输入上下文     issue_id=C102 from=P20                                          │
│ 输出结果       file=profile.dev.toml reason=runtime version mismatch          │
│ 错误信息       expected=python3.12 actual=python3.11                           │
│ 恢复动作       adk check --fix profile.dev.runtime                             │
│ 验证动作       rerun_check / open_file(P05) / back(P20)                        │
└───────────────────────────────────────────────────────────────────────────────────┘
```

<a id="P22"></a>
#### P22 Safety Linter 页

```text
┌─ P22 Safety Linter ────────────────────────────────────────────────────────────┐
│ 输入上下文     cmd=adk check --safety profile=dev                             │
│ 输出结果       HIGH=1 MED=1 LOW=1                                              │
│ 错误信息       HIGH S311 prompt requests sensitive identity data               │
│ 规则命中       MED S207 tool delete missing HIL declaration                    │
│ 恢复动作       open_rule / apply_safe_template / recheck / back(P20)          │
└───────────────────────────────────────────────────────────────────────────────────┘
```

<a id="P30"></a>
#### P30 Test / Eval 结果页

```text
┌─ P30 Test/Eval 结果 ───────────────────────────────────────────────────────────┐
│ 输入上下文     cmd=adk test --suite smoke --profile dev                       │
│ 输出结果       pass_rate=86% fail_case=4                                       │
│ 断言分布       deterministic 12/14  llm_judge 7.9/10  schema_check 9/10       │
│ 错误信息       fail_top=case_009(schema) case_014(timeout)                    │
│ 恢复动作       Enter=case详情(P31)  c=回归对比(P32)  r=rerun failed           │
└───────────────────────────────────────────────────────────────────────────────────┘
```

<a id="P31"></a>
#### P31 用例详情页

```text
┌─ P31 用例详情 ─ case_009 ──────────────────────────────────────────────────────┐
│ 输入(input)     company=AAPL year=2025 mode=plan                              │
│ 预期(expected)  artifact.report exists + schema.summary.items[]               │
│ 实际(actual)    schema_fail field=summary.items type=string!=array            │
│ 错误信息        assertion=schema_check  severity=FAIL                          │
│ 恢复动作        open_output / open_schema / rerun case_009 / back(P30)        │
└───────────────────────────────────────────────────────────────────────────────────┘
```

<a id="P32"></a>
#### P32 回归对比页

```text
┌─ P32 回归对比 ─ baseline=v1.2 current=v1.3-rc1 ───────────────────────────────┐
│ 输入上下文     compare_suite=smoke                                              │
│ 输出结果       success_rate 91%->86% (-5%)  latency 1.4s->1.8s (+0.4s)        │
│ 错误信息       regressions: mcp_timeout(+2), schema_mismatch(+1)               │
│ 风险判断       publish_gate=BLOCK (threshold: success_drop >3%)                │
│ 恢复动作       open_failed_cases(P31) / run_fix_suite / back(P30)             │
└───────────────────────────────────────────────────────────────────────────────────┘
```

<a id="P40"></a>
#### P40 Publish 预检页

```text
┌─ P40 Publish 预检 ─────────────────────────────────────────────────────────────┐
│ 输入上下文     cmd=adk publish --dry-run profile=prod                          │
│ 输出结果       checklist: deps✅ tests⚠ safety❌ tdc✅                          │
│ 错误信息       blocking=1 code=S311 severity=HIGH                              │
│ 警告信息       warnings=2 (doc_missing, canary_not_set)                        │
│ 恢复动作       fix_blocking / re-check / continue_with_risk_ack                │
└───────────────────────────────────────────────────────────────────────────────────┘
```

<a id="P41"></a>
#### P41 Publish 执行页

```text
┌─ P41 Publish 执行 ─────────────────────────────────────────────────────────────┐
│ 输入上下文     version=v1.3.0 target=store-prod                                │
│ 输出进度       build[====>    ]40% upload[======>  ]70% sign[-->]running      │
│ 输出结果       upload_id=up_01J... sign_job=sig_01J...                         │
│ 错误信息       none / last_warn=network_jitter(retried=1)                      │
│ 恢复动作       pause / retry_step(upload) / view_log(124 lines folded)         │
└───────────────────────────────────────────────────────────────────────────────────┘
```

<a id="P42"></a>
#### P42 发布结果页

```text
┌─ P42 发布结果 ─────────────────────────────────────────────────────────────────┐
│ 输入上下文     from=P41 publish_job=pub_01J...                                 │
│ 输出结果       status=success version=v1.3.0 artifact=pkg_01J...              │
│ 附加输出       release_note_url / store_page_url                                │
│ 错误信息       none (若失败显示 code/message/failed_stage)                      │
│ 恢复动作       open_store_page / open_run(P10) / back_overview(P00)            │
└───────────────────────────────────────────────────────────────────────────────────┘
```

<a id="P50"></a>
#### P50 Trace 浏览页

```text
┌─ P50 Trace 浏览 ─ run_102 ─────────────────────────────────────────────────────┐
│ 输入上下文     filters=tool_call,error,plan_blocked                           │
│ 输出结果       events=182  matched=27                                           │
│ 时间线输出     step02 tool_call ❌  step04 hil_blocked ⛔  step05 replan ℹ️     │
│ 错误信息       trace_gap_detected: event_seq missing(117->119)                │
│ 恢复动作       open_event(P51) / reload_trace / back_run(P10)                 │
└───────────────────────────────────────────────────────────────────────────────────┘
```

<a id="P51"></a>
#### P51 Trace JSONL 详情页

```text
┌─ P51 Trace Event 详情 ─────────────────────────────────────────────────────────┐
│ 输入上下文     trace_id=trc_01J... event_type=tool_call step_id=step_07       │
│ 输入(payload)   request.args={repo:"x",title:"bug",body:"..."}             │
│ 输出(payload)   response.status=error code=MCP_TIMEOUT duration=120ms          │
│ 错误信息        retryable=true retry_after_ms=5000 correlation_id=req_77       │
│ 恢复动作        jump_prev_event / jump_next_event / copy_json / back(P50)      │
└───────────────────────────────────────────────────────────────────────────────────┘
```

---

## 9. 低保真线框（ASCII）

```text
┌──────────────────────────────────────────────────────────────┐
│ Agent: finance-assistant   cmd: adk run   run_id: run_001  │
│ profile: dev  workspace: ephemeral  status: running  00:42  │
├──────────────────────────────────────────────────────────────┤
│ Plan: plan_01  state: executing  step: 2/6  current: fetch  │
├──────────────────────────────────────────────────────────────┤
│ ▶ [Step 01] LLM Input Ready              ✅  120ms tk:210/30 │
│ ▼ [Step 02] Tool Call: fetch_stock_price ⏳   80ms tk:0/0    │
│   Inputs: {"symbol":"AAPL"}                                   │
│   Output: "AAPL price is 150 USD"                              │
│ ▶ [Step 03] Knowledge Retrieval          ...                  │
│ ▶ [Step 04] Tool Call: mcp.github.issue  ...                  │
├──────────────────────────────────────────────────────────────┤
│ Summary: total 1.8s | max_step step_04 | prompt tk 2120      │
│ Next: adk run --from-step step_04                             │
│ Trace: .adk/runs/run_001/trace.jsonl                          │
└──────────────────────────────────────────────────────────────┘
```

### 9.1 Artifact 容器样式（卡片感）

当 Agent 生成代码或文档时，建议使用边界线包裹，模拟编辑器卡片感：

```text
┌─ Artifact: output/main.py (python) ──────────────────────────┐
│ def main():                                                   │
│     print("hello")                                            │
└───────────────────────────────────────────────────────────────┘
```

并在容器底部提供路径链接：

```text
Open: file://./output/main.py
```

---

## 10. 与产品总纲的对齐关系

本策略与以下方向保持一致：
- 终端优先
- 折叠瀑布流 tracing
- Plan 状态展示
- Tool/MCP 统一错误语义
- `trace.jsonl` 单次运行落盘

---

## 11. 验收标准（UI 设计侧）

画图完成后，至少检查以下项：

1. 是否能在 3 秒内看懂“现在执行到哪一步”
2. 是否能在 5 秒内定位“为什么被阻塞/失败”
3. 是否能不滚屏看到 Plan 状态
4. 是否能通过键盘完成折叠/展开/详情查看
5. 是否能明确找到 trace 文件路径
6. 是否能区分摘要信息与完整 payload
7. 是否具备统一 icon 与语义配色
8. 是否对耗时任务提供进度条或 Spinner
9. 是否支持 ANSI 高亮与行内覆盖刷新
10. 是否为 Artifact 提供边界容器与可点击路径

---

## 12. 后续输出建议

在此策略基础上，下一步建议产出：

1. 终端 UI 状态机（run/check/test/publish）
2. 终端交互键位规范 v0.1
3. trace.jsonl 字段规范 v0.1
4. 页面目录对应的低保真原型第一批（P10/P12/P13/P14/P20/P30）
5. 页面目录对应的低保真原型第二批（P11/P15/P40/P50）
6. 页面链接关系图（主链路 + 支链路）
