# DevKit 产品设计文档总纲

## 1. 文档定位

本文档用于重新定义 Agent 平台一期的 **DevKit 产品方向**，作为后续详细设计、原型设计、CLI 规格设计、配置文件设计的上位文档。

本文档只回答 4 个核心问题：

1. DevKit 一期到底是什么
2. DevKit 一期不是什么
3. DevKit 一期最小可用闭环由哪些模块组成
4. DevKit 一期应如何与发布端、运行端、平台能力协同

本文档是 **产品总纲**，不展开字段级协议，也不展开命令参数级规格。后续详细实现应由单独文档承接。

终端 UI 设计策略详见：

- [06_DevKit终端UI设计策略.md](06_DevKit%E7%BB%88%E7%AB%AFUI%E8%AE%BE%E8%AE%A1%E7%AD%96%E7%95%A5.md)

---

## 2. 一句话定义

DevKit 不是一个可视化低代码平台，也不是一个复杂本地 IDE。

DevKit 一期应被定义为：

> **一套面向 Agent 开发者的工程化工具链，用于在编辑器与终端中完成 Agent 的配置、开发、运行、检查、测试和发布准备。**

它的目标不是“让开发者拼出一个演示 Agent”，而是：

- 让 Agent 开发具备类似 Cargo / NPM / Python 工程的标准心智
- 让 Prompt、模型、工具、权限、工作区、TDC 进入统一工程范式
- 让 Agent 的运行、测试、治理、打包进入可重复、可检查、可交付的流程

---

## 3. 产品目标

### 3.1 一期目标

一期 DevKit 的核心目标只有 5 个：

1. **标准化项目初始化**
2. **标准化本地运行**
3. **标准化检查与测试**
4. **标准化配置与治理表达**
5. **标准化发布前收口**

换句话说，一期必须先解决：

- 项目怎么开始
- Agent 怎么配置
- 本地怎么跑
- 出问题怎么定位
- 质量怎么验证
- 发布前怎么收口

### 3.2 一期非目标

以下方向不应成为一期主目标：

1. 完整低代码拖拽编排
2. 重型本地 IDE 壳
3. 单 Tool 交互式调试器
4. 单 Skill 交互式调试器
5. 多面板复杂调试工作台
6. 大而全的评测后台
7. 团队协作与企业治理后台

---

## 4. 核心设计原则

### 4.1 终端优先

一期 DevKit 的主要执行面应是终端，而不是复杂 GUI。

开发者主要工作方式应是：

- 在编辑器里写代码和配置
- 在终端里执行 `init / run / check / test / publish`
- 在终端和报告文件里查看结果、错误和运行记录

### 4.2 配置优先

Prompt、模型、权限、工作区、MCP、TDC 等能力，必须优先通过配置文件表达。

一期不要把这些核心能力设计成分散的隐式逻辑或临时 UI 状态。

### 4.3 线程优先，不做对象级复杂调试

一期的核心验证对象是 **完整线程运行**，不是单个对象的交互式调试体验。

可以有：

- Tool 级自动化测试
- Prompt 渲染检查
- 配置合法性检查
- 线程级运行与回放

但不应把产品重点放在：

- 单 Tool 手动调试器
- 单 Skill 手动调试器
- 可视化对象级断点系统

### 4.4 工程化优先

DevKit 必须让 Agent 开发具备软件工程属性：

- 可初始化
- 可检查
- 可测试
- 可复现
- 可打包
- 可发布

### 4.5 治理前置

权限、工作区、审批、TDC、模型限制，不应只在发布时才出现。

它们必须从开发态起就是一等对象。

---

## 5. DevKit 在整个平台中的位置

整个平台建议分为以下几个产品面：

1. 用户商店端
2. 用户运行端
3. 开发者开发端（DevKit）
4. 开发者发布端
5. 平台审核/控制后台

其中 DevKit 的职责很清楚：

> **把 Agent 以工程化方式开发出来，并在提交平台前完成本地验证和发布准备。**

DevKit 不负责：

- 商店分发
- 用户侧安装体验
- 平台审核流本身
- 企业治理后台

---

## 6. DevKit 整体产品结构

为了让产品逻辑更清晰，一期 DevKit 不建议再按“零散功能点”理解，而建议明确拆成 5 层：

1. **工程底座层**
2. **积木层（编排层）**
3. **运行与观测层**
4. **运维质量层**
5. **发布收口层**

这 5 层共同组成 DevKit 一期最小闭环。

### 6.1 工程底座层

这一层回答：**项目怎么开始，配置放在哪里，运行靠什么命令驱动。**

核心职责：

- 初始化标准目录
- 生成样例文件
- 生成最小配置
- 管理本地状态目录
- 提供统一 CLI 入口

核心对象：

- `agent.toml`
- 项目模板
- `.adk/` 本地状态目录
- `workspace/` 本地工作区
- `evals/` 自动化评测目录

#### 6.1.1 Workspace 生命周期与清理机制

工作区必须定义生命周期，否则测试会被脏数据污染。

一期建议提供两种模式：

1. `ephemeral`（临时态）
    - 每次 `run` 创建干净沙盒
    - 运行结束即销毁
    - 适合回归测试与稳定复现
2. `persistent`（持久态）
    - 保留上一次运行结果
    - 适合模拟真实用户连续使用场景

同时建议提供快速清理命令：

- `adk workspace reset`

用于把当前工作区恢复到初始状态。

#### 6.1.2 Workspace 输入输出目录设计（配置 + 上传）

Workspace 不仅是“挂载路径”，还应是开发态与运行态统一的数据入口。

一期建议：

1. 默认目录结构（可覆盖）
    - `workspace/input/`：任务输入资料（文档、表格、PDF、文本等）
    - `workspace/output/`：任务输出产物（报告、代码、表格、导出文档）
    - `workspace/tmp/`：运行中间文件（建议默认临时清理）
    - `workspace/shared/`：跨 run 共享材料（仅 `persistent` 模式保留）
2. 路径可配置
    - 通过 `agent.toml` 配置输入/输出目录映射（如 `[workspace.paths]`）
    - 允许项目按业务场景把 `input/output` 重定向到子目录
3. 可直接上传到 Workspace
    - 用户文件可直接上传到 `workspace/input/`（或配置后的输入路径）
    - 上传文件默认即作为本次任务工作目录可见输入
4. 读写边界
    - 默认只允许访问 workspace 白名单路径
    - 跨边界访问必须经过显式权限声明与审批策略

### 6.2 积木层（编排层）

这一层回答：**开发者到底在组装什么，Agent 是由哪些可治理积木拼起来的。**

一期建议把积木层明确拆成以下模块：

1. `Prompt`
2. `Knowledge`
3. `Tool`（含 `skill` 子类型）
4. `Model`
5. `Mode`（支持系统自动选择）
6. `TDC`

说明：`Workspace` 不放在编排层，归入工程底座层（6.1）。

其中，`Skill` 在工程归属上放到 `Tool` 之下（`skill` 作为 `Tool` 子类型），负责把 Prompt、Knowledge、Model、Mode、TDC 串成可执行任务单元。

`MCP` 在产品语义上归入 `Tool` 体系，而不是平级积木：

- `builtin`：平台内置工具
- `mcp`：通过 MCP Server 暴露的工具
- `custom`：开发者自定义工具
- `skill`：技能单元（可被编排和复用）

也就是说，模型看到的是统一 Tool 接口，不应因为来源不同而改变调用心智。

#### 6.2.1 Prompt 模块

Prompt 不是一段孤立文本，而是一个有版本、有分层、有变量注入规则的系统。

一期至少要有以下概要能力：

**1）Prompt 分级 / 分层（清晰版）**

为了避免“看不懂层级”，一期建议固定为 6 层，并明确每层“谁提供、何时生效、是否可覆盖”：

| 层级 | 提供方 | 生效时机 | 主要作用 | 覆盖优先级 |
|---|---|---|---|---|
| L0 平台根系统层 | 平台 | 全程 | 安全底线、合规红线、全局不可违约束 | 最低（不可被下层覆盖） |
| L1 Agent 系统层 | 开发者 | Agent 启动/运行时 | 角色设定、长期行为边界、能力声明 | 低 |
| L2 Skill 任务层 | 开发者 | 命中 Skill 时 | 任务 SOP、输入输出要求、执行策略 | 中高 |
| L3 Mode 策略层 | 系统优先（可被开发者约束） | run 时按上下文选择 | 推理深度、工具激进度、成本/时延偏好 | 中 |
| L4 Session 注入层 | 运行时 | 每次 Session | 会话上下文、工作区摘要、知识挂载摘要、工具观察摘要 | 高 |
| L5 User Input 层 | 用户 | 每次 Run | 用户本次真实意图与附件说明 | 最高 |

执行顺序按 L0 → L5 合并，冲突项遵循“后层覆盖前层”。

覆盖约束建议：

- L0 不可被覆盖
- L3（Mode）默认不覆盖 L2（Skill）的业务 SOP，只覆盖策略参数
- L5 仅覆盖与本次任务相关的可变参数，不可突破 L0/L1 安全边界

**2）Prompt 版本管理**

- Prompt 文件跟随代码版本管理
- 每次改动可追溯到版本差异
- 可以比较不同版本 Prompt 的变更
- 发布时能知道当前包实际带的是哪个 Prompt 版本

**3）变量注入机制**

一期至少要支持：

- `{{variable}}` 形式的变量占位
- 变量来源显式区分：平台注入 / Session 注入 / 用户输入注入 / Workspace 元数据注入
- 支持默认值、必填项、类型声明与来源追踪
- 检查变量缺失、未消费、重复定义、冲突覆盖
- 生成“最终变量快照”用于 tracing 和复盘

**4）Prompt 可观测性**

DevKit 至少要能看到：

- 每一层 Prompt 来源
- 合并顺序
- 最终渲染结果
- 本次运行实际注入了哪些变量
- 被覆盖片段与覆盖来源

#### 6.2.2 Knowledge 模块

Knowledge 不只是“塞几份文档进去”，而是受控的知识输入模块。

一期至少要明确：

- 知识来源类型：本地文件、项目内知识、外部知识源、用户上传资料
- 挂载方式：全局挂载、Skill 级挂载、Session 级挂载
- 索引与检索策略：召回数量、过滤规则、重排策略、引用格式
- 释放策略：哪些内容仅可作为 evidence，哪些允许进入最终交付
- 可观测性：展示命中来源、chunk 列表、过滤原因、未命中原因

#### 6.2.3 Skill（Tool 子类型）

`Skill` 是 `Tool` 体系中的高阶子类型（Skill as Tool），用于把多个基础工具与策略编排成任务单元。

设计约束：

- 目录归属：`tools/skills/`
- 注册归属：通过 Tool 注册链路统一注册
- 调用形态：可被 Planner 当作 tool 调用，也可由上层 skill 复用

它至少应定义：

- 这个 Skill 解决什么问题
- 输入输出结构
- 使用哪个 Prompt
- 可调用哪些 Tool
- 使用哪个 Model
- 依赖哪些 Knowledge
- 受哪些 TDC 与权限约束

一期重点是把 `Skill` 写清楚、能在完整线程里稳定运行，而不是做复杂 Skill 调试器。

补充建议：支持 `skill-import` 机制（Skill Registry）。

- 支持引用组织内受信任 Skill
- 支持引用平台公开 Skill（经过审核）
- 支持版本锁定与依赖声明

目标是避免跨 Agent 复制粘贴同类 Skill 逻辑。

#### 6.2.4 Tool 模块

Tool 是最需要被工程化和治理化的积木。

Tool 建议按来源分成 4 类：

1. `builtin`（平台内置）
2. `mcp`（MCP Server 提供，含本地 MCP 解析）
3. `custom`（开发者自定义）
4. `skill`（Skill as Tool，可被其它 Skill 调用）

四类 Tool 必须走统一执行契约：

- 统一参数校验
- 统一权限判定
- 统一审计字段
- 统一输出结构
- 统一错误语义

并补充统一运行元数据：

- 统一 `runtime` 声明（`host` / `uv` / `docker`）
- 统一 `auth` 声明（token 来源、作用域、刷新策略）
- 统一 API 权限矩阵（endpoint / method / scope / profile）

补充建议：对外发调用链（尤其 MCP / HTTP）增加数据脱敏网关（Privacy Gateway）。

- 默认对姓名、账号、手机号、邮箱等字段做识别
- 通过策略决定“脱敏后再外发”或“允许明文外发”
- 明文外发必须有显式合规声明与审计记录

一期至少要支持：

**1）代码即 Schema**

- 通过 SDK / 装饰器从类型注解与文档生成 schema
- 自动生成模型可见的 Tool 描述

**1.1）启用与注册（必须清晰）**

建议固定流程：

1. 声明：在 `tools/` 下声明 tool 元数据（id/source/runtime/auth/permissions/risk）
2. 注册：`adk tool register`（或 `adk check` 自动发现并注册）
3. 启用：在 Skill 的 allowlist 显式启用需要的 tool
4. 预检：`adk check` 校验 schema、权限、auth、可达性
5. 运行：仅已启用且通过预检的 tool 可在 run 中被调用

**1.2）本地 MCP 解析（必须）**

本地 MCP 需要被 DevKit 显式解析与校验：

- 支持从 `tools/mcp/` 或 `mcp.json` 解析 server 定义
- 支持 `stdio` / `http(sse)` 连接方式
- 校验 server 可达性、tool 列表、参数 schema
- 将 MCP tool 映射为统一 Tool 契约（含错误结构）

**1.3）运行时位置（uv 还是 docker）**

一期建议两者都支持，并给出默认策略：

- `uv`：默认用于 Python custom tool（启动快、开发效率高）
- `docker`：默认用于高风险执行与受控命令/code execution（隔离更强）
- `host`：仅限受信任只读 builtin 场景

推荐默认：

- `controlled_command_code_execution` 强制 `docker`
- 写/删/支付类高风险工具优先 `docker`
- 其余开发态 custom 工具可先 `uv`，发布前可切换 `docker`

**2）权限元数据**

- 风险级别
- `side_effect` 声明（`read` / `write` / `delete` / `execute`）
- 是否只读
- 是否允许写工作区
- 是否允许联网
- 是否需要审批
- 是否需要限速/预算控制
- API 作用域（scope）与 endpoint 白名单
- access token 引用（`auth_ref`）

建议支持策略路由示例：

- “所有 `side_effect=delete` 的 Tool，在本地运行阶段强制 HIL”。

**2.1）风险等级分层（必须显式）**

风险分级建议采用“动作语义 + 风险等级”双轴模型，既清楚又可落地。

**A. 动作语义标签（必选，可多选）**

- `read` / `write` / `send` / `delete` / `approval` / `payment_or_order` / `execute`

**B. 风险等级（系统判定，可人工提升）**

- `R0`：只读、无外发、无副作用
- `R1`：workspace 内可回滚写入
- `R2`：外发或不可逆本地变更
- `R3`：删除、系统执行、跨边界写入
- `R4`：支付/下单、资金承诺、高合规风险动作

**C. 默认控制策略（落地规则）**

- `R0`：自动放行 + 审计
- `R1`：自动放行 + 速率限制 + 审计
- `R2`：策略放行（需权限和 scope）+ 可选审批
- `R3`：强制 HIL/HIT + 隔离运行（优先 docker）
- `R4`：默认拒绝或双重审批 + 强审计 + 二次确认

要求：

- 任一 Tool 必须声明动作标签，系统据此计算默认风险等级
- `send/delete/payment_or_order/execute` 默认不低于 `R2`
- 高风险事件（`R3/R4`）必须在 tracing 里单独记录审批链路

**2.2）builtin tools 一期最小能力清单（必须）**

`builtin` 工具在一期至少应提供以下能力，并纳入统一权限与错误语义体系：

1. `web_search`：用于受控联网检索
2. `web_fetch`：用于抓取和读取指定网页内容
3. `workspace_file_read_write`：用于在 workspace 内读取、写入和管理文件
4. `file_upload_parsing`：用于读取用户上传文档、表格、PDF、文本和常见资料格式
5. `document_generation_export`：用于生成、保存、下载或导出常见文档型 artifact
6. `table_structured_data_handling`：用于轻量表格解析、汇总、转换和输出
7. `knowledge_rag_retrieval`：用于检索 Agent 内置知识、企业知识和用户任务资料
8. `user_confirmation_approval`：用于高风险动作前请求用户或管理员确认
9. `controlled_command_code_execution`：用于受控命令或代码类任务；必须运行在隔离环境，默认仅可访问 workspace

补充约束：

- 上述 builtin tools 必须支持统一输入 schema、统一错误结构、统一审计字段
- `controlled_command_code_execution` 必须默认禁用外网与系统敏感路径访问
- `user_confirmation_approval` 必须可关联具体风险动作（如 `delete` / `payment_or_order`）

**2.3）Access Token 自动化与 API 权限矩阵（必须）**

Tool 接入外部 API 时，应支持 token 自动化与权限矩阵控制。

Access Token 能力：

- 支持 `auth_ref` 引用（环境变量 / 本地密钥链 / Secret Manager）
- 支持 token 自动刷新（refresh token 或短期凭证续签）
- 支持过期检测、重试刷新、失败降级
- tracing 默认脱敏，不记录明文 token

API 权限矩阵能力：

- 按 `tool_id + endpoint + method + scope + profile` 定义可调用权限
- 支持只读/读写分离（如 `GET` 可放行、`POST/DELETE` 需审批）
- 支持按环境限制（`dev/test/prod`）
- 与风险等级联动触发 HIL/HIT

**3）HIT / HIL（人工介入）**

对高风险 Tool，必须能声明：

- 自动允许
- 需要人工确认
- 默认拒绝

典型高风险场景包括：

- 文件写入
- 外部 HTTP 写操作
- 系统命令执行
- 涉及资金、发送、删除、覆盖等动作

对 `mcp` 工具同样适用，不应因为是外部工具就绕开 HIL/HIT。

**4）Error as Observation**

当 Tool 执行报错时，绝不能直接抛出异常让进程 Crash。

一期必须明确：

- SDK 拦截异常
- 将异常转成结构化 Observation
- 把错误结果返回给模型，而不是直接中断整个线程
- 对 `mcp` 工具也返回同样结构化错误，而不是只返回“调用失败”文本

例如：

```json
{
	"status": "error",
	"message": "ValueError: 无效的股票代码。请检查参数是否正确并重试。"
}
```

这样模型可以基于错误结果进行自我修正，而不是让运行器直接崩掉。

针对你的问题，结论应写死：

**是的，MCP 工具执行错误必须返回结构化错误信息。**

例如：

```json
{
    "status": "error",
    "tool_type": "mcp",
    "tool_name": "mcp.github.create_issue",
    "error_code": "MCP_TIMEOUT",
    "message": "MCP server timeout after 5000ms",
    "retryable": true
}
```

#### 6.2.5 Model 模块

Model 是独立积木，不应被藏在环境变量和临时参数里。

一期至少要支持：

- 默认模型
- 按 Skill 指定模型
- Provider 配置引用
- endpoint / deployment / API version
- token / timeout / budget 限制
- fallback 策略
- 禁用策略
- 与 Mode 联动的动态路由策略

产品目标是让开发者能明确回答：

- 当前线程实际用了哪个模型
- 为什么用了这个模型
- 某个 Skill 为什么命中这套模型映射
- 是否因为 Mode 自动选择发生了模型切换

#### 6.2.6 Mode 模块（支持系统自动选择）

Mode 不是仅靠用户手动切换；一期应支持系统按上下文自动选择。

至少支持：

- 手动指定：`default/plan/auto/...`
- 系统自动选择：根据任务复杂度、风险等级、预算、时延目标、profile 选择 mode
- 可解释性：在 tracing 中记录“为何选择该 mode”
- 可约束性：开发者可在配置中限制可选 mode 集合

目标：在不增加用户操作负担前提下，提升稳定性与成本效率。

#### 6.2.7 TDC 模块（含本地仿真）

`TDC`（Task Delivery Contract）不是单纯的“运行时限流规则”，而是平台、开发者、用户三方对任务交付边界的动态契约。

一期应与 PRD 保持一致，至少覆盖四类语义约束：

1. 目标一致性约束（DoD）
    - 交付必须实质回应用户原始目标，不允许偏题或半成品交付
2. 人设与角色约束
    - 输出语气、专业深度与 Agent 声明角色一致
3. 事实与幻觉约束
    - 外部信息引用需与证据语义一致，禁止伪造或过度发散
4. 红线语义约束
    - 在语义层面拦截具有实质危害的建议或产物

本地仿真建议：

- 在 `agent.toml` 或独立治理配置中声明 TDC 规则
- `adk run` 在最终交付前执行 TDC 语义检查
- 不通过时触发“重写/降级/拦截”策略并记录原因
- tracing 中单独记录 `tdc_decision` 与阻断原因

目标是让开发者在本地就能验证“可交付边界”是否真实生效，而不是只验证格式是否正确。

### 6.3 运行与观测层

这一层回答：**Agent 跑起来之后，开发者到底能看到什么。**

一期不做复杂本地可视化调试工作台，但必须把 `Tracing` 做细。

#### 6.3.1 Tracing 必须回答的问题

当 Agent 执行失败时，开发者必须能清楚看到：

- 大模型原始输入了什么
- Prompt 最终是如何渲染出来的
- 意图识别成了什么
- 选择了哪个 Tool
- Tool 调用 JSON 参数是否正确
- Knowledge 召回了哪些文本
- 哪一步失败了
- 哪一步耗时最长
- 哪一步 Token 消耗最多
- 是否发生了自我纠错

#### 6.3.2 一期 Tracing 的最小观测面

一期至少应记录以下链路：

1. `LLM Input`
2. `Plan Generation / Plan Update`
2. `LLM Reasoning Summary`
3. `Intent / Action Selection`
4. `Tool Call Inputs`
5. `Tool Output / Error Observation`
6. `Knowledge Retrieval`
7. `Approval / HIL Events`
8. `TDC Decision`
9. `Final Answer / Final Artifact`
10. `Timing / Token / Cost Summary`

其中 Plan 是运行时一等状态，不是隐藏中间信息。

建议最小 Plan 状态集合：

- `drafted`（已生成）
- `executing`（执行中）
- `blocked`（被审批/策略阻塞）
- `replanned`（已重规划）
- `completed`（已完成）
- `failed`（执行失败）

#### 6.3.3 Tracing 输出形态

本地 `run` 时，终端应打印出可折叠的瀑布流日志。

交互目标：

- 默认只展示每个模块的一行摘要，减少屏幕占用
- 每个模块可展开查看完整内容
- 支持键盘交互进入细节查看

并应默认展示 Plan 摘要区：

- 当前 Plan 版本
- 总步骤数 / 已完成步骤数
- 当前执行步骤
- 阻塞原因（如 HIL 等待）
- 是否发生 replanned

建议的一期键盘交互：

- `↑ / ↓`：在模块间移动
- `→`：展开当前模块
- `←`：收起当前模块
- `Enter`：进入详情面板
- `Esc`：退出详情面板并回到主瀑布流

例如：

```text
[Tracing] 🚀 Agent Start
├── 🗺️ Plan Status
│   ├── plan_id: plan_01
│   ├── state: executing
│   ├── step: 2/5
│   └── current: fetch_stock_price
├── 🧠 LLM Input Ready
│   ├── Model: gpt-4.1-mini
│   ├── Prompt Version: prompt@v12
│   └── Injected Vars: {"symbol": "AAPL", "currency": "USD"}
├── 🧠 LLM Reasoning: 用户想知道 AAPL 的股价，我需要调用 fetch_stock_price 工具。
├── 🛠️ Tool Calling: [fetch_stock_price]
│   ├── Inputs: {"symbol": "AAPL", "currency": "USD"}
│   └── Output: "AAPL price is 150 USD"  (✅ Success, 120ms)
├── 📚 Knowledge Retrieval
│   ├── Source: kb/stocks.md
│   └── Chunks: ["AAPL is Apple Inc.", "All prices are delayed by 15 min"]
├── 🧠 LLM Reasoning: 价格获取成功，我还需要把结果写入工作区文件。
├── 🛠️ Tool Calling: [builtin.fs.write]
│   ├── Inputs: {"path": "/workspace/result.txt", "content": "150 USD"}
│   └── Output: Error - Permission Denied (❌ Failed, 15ms)
├── 🛠️ Tool Calling: [mcp.github.create_issue]
│   ├── Inputs: {"repo": "org/repo", "title": "bug"}
│   └── Output: Error - MCP Timeout (❌ Failed, 5000ms)
├── ⚠️ Error as Observation
│   └── {"status": "error", "message": "Permission Denied: write_file requires approval"}
├── 🔁 LLM Self-Correction: 写入失败，可能是权限未获批准，改为请求审批。
├── 🗺️ Plan Update: state=blocked, reason=HIL_REQUIRED
└── 📊 Summary: total=1.8s, prompt_tokens=2120, completion_tokens=340, max_step=tool.fetch_stock_price
```

#### 6.3.4 Tracing 落盘内容

除终端输出外，一期还应把每次运行写入 **单个 jsonl 文件**，并为每条记录提供清晰标识符。

建议路径：

- `.adk/runs/<run_id>/trace.jsonl`

建议每条记录至少包含：

- `trace_id`（全局唯一）
- `run_id`
- `thread_id`
- `step_id`
- `event_type`（llm_input / reasoning / tool_call / retrieval / approval / tdc / output / summary）
- `event_ts`
- `duration_ms`
- `token_in` / `token_out`
- `status`
- `payload`

`event_type` 建议补充 plan 事件：

- `plan_created`
- `plan_step_started`
- `plan_step_completed`
- `plan_blocked`
- `plan_replanned`
- `plan_completed`

示例（单行）：

```json
{"trace_id":"trc_01J...","run_id":"run_20260506_001","thread_id":"th_01","step_id":"step_07","event_type":"tool_call","event_ts":"2026-05-06T12:01:22.123Z","duration_ms":120,"token_in":0,"token_out":0,"status":"success","payload":{"tool_type":"builtin","tool_name":"fetch_stock_price","inputs":{"symbol":"AAPL"},"output":"150 USD"}}
```

这样可同时满足：

- 终端快速排查（折叠瀑布流）
- 深入排查（按键进入详情）
- 离线复盘（打开 `trace.jsonl` 原文件）

#### 6.3.6 Shadow Execution（影子执行，可后置）

影子执行的价值：用于发现“开发环境可通过、线上镜像环境失败”的差异，尤其是 Tool 选择、权限策略、产物结构差异。

实现复杂度：中高（需要双运行上下文、结果对齐、差异比较器）。

一期建议：

- 作为 `P1` 可后置能力，不作为 `P0` 硬门槛
- 先落地替代方案：`profile parity check` + `frozen parity test`
- 当开发态与发布态偏差问题高发时，再引入 `adk run --shadow <profile_or_snapshot>`

这样可以先保证落地效率，再按实际收益引入复杂能力。

#### 6.3.5 Replay from Step（断点续跑）

针对长线程场景，一期建议支持基于历史 trace 的续跑机制：

- `adk run --from-step <step_id>`
- `adk run --from-trace <trace_id>`

配套能力：

- 从 `.adk/runs/<run_id>/` 读取状态快照
- 注入指定步骤前的上下文状态
- 从目标步骤继续执行

这样可以显著降低每次修改 Prompt 后从头重跑的成本。

### 6.4 运维质量层

这一层回答：**开发者怎么长期维护 Agent，而不是只跑通一次。**

一期建议把以下能力明确放在运维质量层：

- Tracing
- Prompt 版本管理
- 配置版本管理
- Eval 自动测试
- 回归对比
- 运行成本分析

#### 6.4.1 Prompt / 配置版本管理

一期至少要有一个概要层面的版本能力：

- Prompt 随代码版本管理
- `agent.toml` 随代码版本管理
- 发布前可看到当前 Prompt / Model / Tool 配置版本摘要
- 问题回溯时可知道线上问题对应哪一版 Prompt 与配置

#### 6.4.2 Eval 自动测试

Eval 不是锦上添花，而是 Agent 工程质量的核心一环。

一期至少应支持：

- 用例输入
- 期望输出 / 期望行为
- 期望 Tool 调用
- 安全与边界测试
- 版本回归对比

并明确支持三类断言（Assertions）：

1. `deterministic`（确定性断言）
    - 指定文件是否生成
    - 指定 Tool 是否被调用 / 调用次数是否满足预期
2. `llm_judge`（LLM-as-a-Judge）
    - 使用高阶评审模型按 expectation 规则打分
3. `schema_check`（结构断言）
    - 强制校验最终输出是否满足 Skill 定义的 schema

同时建议把 Prompt 单测收敛到 `agent-test-suite` 中：

- Prompt 改动后自动回归关键用例
- 防止“修一个问题，引入多个新问题”

### 6.5 发布收口层

这一层回答：**本地验证通过后，如何收敛为可提交的发布输入。**

核心职责：

- 打包
- 导出构建输入
- 导出报告摘要
- 提交到平台发布链路
- 形成发布前清单

发布收口建议增加两项：

1. `Safety Linter`
    - 扫描 Prompt 与 Tool 元数据
    - 提醒潜在语义风险与缺失二次确认声明
2. Canary 发布能力（可后置）
    - 支持灰度到指定测试用户/试点部门
    - 观察成功产物交付率后再全量

---

## 7. 开发者核心工作流

一期开发者工作流建议固定为 8 步：

### 第 1 步：登录与初始化

- `login`
- `init`

### 第 2 步：配置全局工程文件

主要配置：

- Agent 元数据
- 模型映射
- Provider 与 endpoint
- MCP 挂载
- 权限策略
- Workspace 规则
- Prompt / Model / Tool 的版本基线
- 多环境 `profile`（如 `dev/test/prod`）

### 第 3 步：编写 Prompt 与 Skill

开发者主要维护：

- `skill.md` / `prompt.md` / `prompts/`
- Skill 配置
- 输入输出结构
- 结果边界
- Prompt 分层
- Prompt 变量注入规则

### 第 4 步：接入 Tool

通过 SDK 编写工具，并声明：

- schema
- 风险级别
- 权限要求
- access token 引用与自动刷新策略
- API 接入权限矩阵（endpoint / method / scope / profile）
- 注册与启用策略（register + skill allowlist）
- 运行时位置（`uv` / `docker`）
- HIL / HIT 审批策略
- 错误处理
- Error as Observation 行为

### 第 5 步：本地运行线程

通过 `run` 在本地完成完整线程运行。

这一步必须能直接看到清晰 tracing，包括：

- LLM 输入摘要
- Tool 调用参数
- Knowledge 召回结果
- 审批与 TDC 决策
- 耗时 / Token / 成本分布

并支持：

- `--profile <name>` 环境切换
- `--from-step <step_id>` 续跑

### 第 6 步：执行检查

通过 `check` 发现：

- 配置错误
- Prompt 渲染问题
- Prompt 版本与变量注入问题
- schema 冲突
- 依赖问题
- 权限与工作区问题
- 模型映射与 provider 配置问题

### 第 7 步：执行测试与 Eval

通过 `test` 跑自动化验证，包括：

- Tool 测试
- 线程集成测试
- 治理边界测试
- Eval 回归测试
- Prompt 回归测试（`agent-test-suite`）

### 第 8 步：发布

通过 `publish` 提交到平台构建与发布链路。

---

## 8. CLI 产品心智

一期建议把 DevKit CLI 心智收敛为 6 个主命令：

1. `login`
2. `init`
3. `run`
4. `check`
5. `test`
6. `publish`

最终命令前缀可以是：

- `adk`
- `agent`

但命令心智应尽量稳定，不宜过度分裂。

在 6 个主命令之外，可以提供少量辅助命令，不改变主心智：

- `adk workspace reset`

### 8.1 `login`

职责：

- 开发者身份绑定
- 连接云平台
- 获取发布能力

### 8.2 `init`

职责：

- 创建项目
- 选择模板
- 生成最小样例

### 8.3 `run`

职责：

- 本地运行完整线程
- 挂载工作区
- 输出运行记录
- 输出 tracing 瀑布流
- 支持 `--profile <name>`
- 支持 `--from-step <step_id>` / `--from-trace <trace_id>`

### 8.4 `check`

职责：

- 静态检查
- 配置检查
- Prompt 渲染检查
- schema / 依赖 / 权限检查
- 模型映射与变量注入检查
- Runtime 仿真一致性检查（本地与云端运行时版本对齐）
- 模型 API 连通性与 API Key 权限检查
- Safety Linter 预检（可配置严重级别）

### 8.5 `test`

职责：

- 自动化测试
- 治理测试
- Eval

### 8.6 `publish`

职责：

- 提交构建输入
- 触发云端构建
- 对接发布端流程
- 支持可选 Canary 发布参数（后置优先）

---

## 9. 推荐项目结构

```text
my-agent/
├── agent.toml          # 全局配置：模型、权限、MCP、workspace、版本
├── skill.md            # 单 Skill 形态下的核心行为定义（单 Skill 场景）
├── prompts/            # Prompt 分层、版本与变量注入定义
│   ├── agent.system.md
│   ├── modes/
│   └── versions/
├── knowledge/          # 知识源与检索配置
│   ├── mounts.toml
│   └── datasets/
├── tools/              # 工具层（builtin / mcp / custom / skills 均在此管理）
│   ├── builtin/        # 平台内置工具引用声明
│   ├── mcp/            # MCP Server 挂载配置
│   ├── local/          # 开发者自定义工具
│   └── skills/         # Skill 定义（与 Tool 同属编排层，归于此处统一管理）
│       └── research/
├── models/             # 可选的模型配置拆分
├── mocks/              # 本地 Mock Server / Tool Mock 响应
├── evals/              # 自动化评测用例
├── workspace/          # 本地挂载工作区（运行时读写边界）
│   ├── input/          # Agent 运行输入文件（用户可直接上传至此，或通过配置重定向）
│   ├── output/         # Agent 运行产出文件（artifact、报告等，可通过配置重定向）
│   ├── tmp/            # 运行中间产物（ephemeral 模式下自动清理）
│   └── shared/         # 跨 Skill / 跨 run 共享资源（persistent 模式下保留）
└── .adk/               # 本地状态、缓存、日志、运行快照
    ├── runs/
    ├── traces/
    └── reports/
```

如果后续支持更丰富项目结构，也应保持：

- 配置集中
- 运行目录独立
- 测试目录独立
- 工作区边界清晰

`agent.toml` 建议支持 profile 结构，例如：

- `[profiles.dev]`
- `[profiles.test]`
- `[profiles.prod]`
- `[profiles.enterprise_a_custom]`

用于覆盖模型映射、endpoint、知识挂载、数据库地址等配置。

同时建议增加 workspace 路径映射配置（示例）：

- `[workspace.paths]`
- `input_dir = "workspace/input"`
- `output_dir = "workspace/output"`
- `tmp_dir = "workspace/tmp"`

---

## 10. 模型配置模块要求

模型配置不能孤立理解，它和 Prompt、Skill、Tool 一起构成积木层的关键部分。

### 10.1 模型配置是一等模块

不是环境变量拼凑，也不是散落在代码里。

### 10.2 至少应支持的配置能力

- 默认模型
- 按 Skill 指定模型
- Provider 配置引用
- endpoint / deployment / API version
- token / timeout / budget 限制
- fallback 策略
- 禁用策略

### 10.3 与 Skill / Prompt 的关系

模型配置必须能和以下对象明确关联：

- 哪个 `Skill` 默认使用哪个模型
- 哪个 `Mode` 会切换模型或推理强度
- 哪些 Prompt 版本只能运行在特定模型上
- 当模型不可用时如何 fallback

### 10.4 产品侧目标

DevKit 必须让开发者能清楚回答：

- 当前线程使用了哪个模型
- 为什么用了这个模型
- 当前配置是否可解析
- 当前模型是否满足当前 Skill 的运行要求
- 当前模型对应的 provider 配置是什么
- 当前模型和 Prompt / Skill 的绑定是否发生了版本漂移

---

## 11. 测试与质量控制原则

Agent 质量不能靠“感觉可用”，必须靠自动化验证。

一期至少建立 4 类质量验证：

1. **配置与渲染正确性**
2. **线程执行正确性**
3. **治理边界正确性**
4. **版本回归稳定性**

具体展开后，一期至少应覆盖：

- Prompt 渲染与变量注入正确性
- Tool schema 与权限声明正确性
- Knowledge 召回与释放边界正确性
- 线程执行链路正确性
- Tracing 完整性
- Eval 回归稳定性
- Runtime 环境一致性
- Profile 配置切换正确性

发布前应至少满足：

- 检查通过
- 基础测试通过
- 治理测试通过
- Eval 达到最低阈值
- Tracing 关键字段完整

---

## 12. UI 与交互原则

虽然本期强调终端优先，但 DevKit 仍然需要交互设计原则。

一期的 UI / 交互重点应是：

- 帮助开发者理解当前工程状态
- 帮助开发者理解当前线程运行过程
- 帮助开发者理解错误原因与修复方向
- 帮助开发者理解当前模型与权限配置
- 帮助开发者理解 Prompt 版本、变量注入与知识召回

但这些内容应尽量通过以下载体承接：

1. 终端输出
2. 配置文件
3. 报告文件
4. 必要的轻量结果查看

而不是先做复杂本地 GUI 工作台。

其中最关键的交互不是复杂界面，而是 **Tracing 瀑布流是否足够清晰**。

终端输出至少应把以下层次分开：

- LLM 输入
- LLM 推理摘要
- Tool 调用
- Knowledge 召回
- Approval / HIL 事件
- TDC 决策
- Final Answer / Artifact
- Timing / Token / Cost Summary

---

## 13. 一期范围结论

### 13.1 一期必须做

1. 标准项目模板
2. 全局配置文件机制
3. 模型配置能力
4. Prompt Stack 管理
5. Prompt 版本管理与变量注入概要能力
6. Knowledge 模块与检索配置
7. Tool / MCP 接入能力
8. Tool 权限与 HIL / HIT 能力
9. 完整线程本地运行
10. 细粒度 Tracing 能力
11. `check` 检查体系
12. `test` 自动化验证体系
13. `publish` 发布准备链路
14. Workspace 生命周期与重置能力
15. Profile 多环境配置切换能力
16. 本地 Mock Server（用于离线/欠费场景下的逻辑测试）
17. Plan 生成与状态展示（含 tracing 记录）
18. Safety Linter 预检能力
19. Tool 风险分层机制（`read/write/send/delete/approval/payment_or_order`）
20. builtin tools 最小能力清单（检索/抓取/文件/解析/文档导出/表格/RAG/审批/受控执行）

### 13.2 一期明确不做

1. 复杂对象级调试器
2. 重型 IDE 壳
3. 大型图形化编排器
4. 大而全评测后台
5. 团队协作与企业治理后台
6. 完整 Playground 文档站与 Web IDE 一体化

但建议作为后续生态方向保留：

- 交互式 Playground 手册
- 公开 Skill Registry 门户
- 完整 Canary 发布控制台

---

## 14. 总结

DevKit 一期的正确方向，不是把 Agent 开发做成一个复杂 IDE，
而是把它做成一套像现代软件工具链一样清晰、稳定、可扩展的工程化产品。

可以用一句话总结：

> **开发在编辑器里完成，运行 / 检查 / 测试在终端里完成，发布通过标准化链路完成。**

这就是 DevKit 一期最应该建立的产品基础。