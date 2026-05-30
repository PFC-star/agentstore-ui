# DevKit 产品设计文档总纲 V2
TODO TS去写
## 1. 总览

### 1.1 文档定位

本文档用于定义 Agent Store 一期 DevKit 的产品方向、工程模型、能力配置、运行调试、测试提交和维护闭环。

DevKit 一期面向 Agent 开发者，服务于 Agent Package 的创建、配置、验证、提交和上线后维护。它与开发者中心 SaaS、IDE Plugin、云端 Agent Core 和平台可信构建发布 pipeline 协同，共同完成从开发到审核发布的闭环。

本文档是产品总纲，不展开字段级协议和命令参数级完整规格。后续详细设计可由 CLI 规格、配置文件规格、TUI 设计稿、IDE Plugin 设计稿和平台 pipeline 规格承接。

### 1.2 上位约束

本文档以最新整体 PDR 为上位产品约束。DevKit 的定位、边界、身份分层、开发者闭环、审核提交和平台可信构建关系，应服从整体 PDR。

工具权限、能力权限、权限模式、builtin tool 边界和用户确认策略，应服从工具权限矩阵设计。

工程架构草案中的 CLI、SDK、worker、依赖冻结、schema 生成和测试分层，可作为实现参考，但不反向绑定本文档的产品定义。

### 1.3 全文章节结构

| 章节 | 内容 | 章节关系 |
|---|---|---|
| 1. 总览 | 文档定位、上位约束、核心对象、全文结构 | 建立阅读框架 |
| 2. 产品定义 | DevKit 的产品角色、用户对象和目标 | 约束后续能力边界 |
| 3. 平台协同 | DevKit、开发者中心、IDE Plugin、平台 pipeline 的分工 | 定义 DevKit 在平台中的位置 |
| 4. 开发者工作流 | 从登录、初始化、配置、运行、测试到提交维护的路径 | 串联全部产品能力 |
| 5. Agent Package 工程结构 | 工程目录、Manifest、Lock、Workspace、测试资源和本地状态 | 是能力配置和提交的载体 |
| 6. Agent 能力配置层 | Prompt、Knowledge、Tool、Skill、MCP、鉴权、权限、运行能力 | 定义 Agent 可以做什么、如何受控地做 |
| 7. 运行与计划机制 | 标准运行、锁定计划、可编辑计划 | 定义 Agent 如何执行任务 |
| 8. 测试与质量体系 | 测试用例、夹具、产物规则、权限测试、TDC 测试 | 是 bundle 和 submit 的质量门 |
| 9. Trace 与反馈维护 | 运行记录、问题复现、反馈包、版本更新 | 支撑上线后维护 |
| 10. Bundle 与 Submit | submission bundle 的生成、内容和提交流程 | 连接本地开发与平台审核发布 |
| 11. CLI 命令体系 | 生命周期命令、对象命令、CI 输出和错误码 | 承载开发者日常操作 |
| 12. Terminal TUI 界面设计 | 终端交互式界面、权限确认、运行日志和 artifact 摘要 | 承载标准运行和工程命令 |
| 13. IDE Plugin 界面设计 | 可编辑计划、步骤级执行、Workspace、Artifact、Trace 详情 | 承载复杂计划协作 |
| 14. 身份与权限层级 | 不同开发者身份的能力差异 | 影响项目、提交、日志、工具和反馈权限 |
| 15. 一期范围 | 一期交付能力汇总 | 实施范围收口 |

### 1.4 核心对象关系

```text
Developer
  → Developer Center Project
  → Agent Package
  → Prompt / Knowledge / Tools / Permissions / Tests
  → Dev Run Session
  → Workspace
  → Trace
  → Submission Bundle
  → Platform Build / Review / Sign / 平台发布
```

### 1.5 Agent Package 内部能力关系

```text
Agent Package
├── Prompt
├── Knowledge
├── Tools
│   ├── Builtin Tools
│   ├── MCP Tools
│   ├── Custom Tools
│   └── Skills
├── Tool Auth / Connections
├── Permission Modes
├── Run Policies
├── Tests
└── Docs
```

---

## 2. 产品定义

### 2.1 一句话定义

DevKit 一期是一套面向 Agent 开发者的工程化开发与提交工具链，用于完成 Agent Package 的初始化、配置、运行验证、检查测试、submission bundle 生成、审核提交和上线后维护复现。

### 2.2 用户对象

| 用户类型 | 使用 DevKit 的目的 |
|---|---|
| 内部开发者 | 开发官方 Agent、企业交付 Agent、平台样板 Agent |
| 受邀内测开发者 | 创建、调试、提交和维护自己的 Agent |
| 社区开发者 | 后续开放阶段开发和提交 Agent |
| 官方维护者 | 以官方账户维护平台自营 Agent |

### 2.3 核心目标

1. 标准化 Agent Package 初始化。
2. 标准化 Prompt、Knowledge、Tool、Skill、MCP、权限和运行能力配置。
3. 标准化 Agent Core 兼容运行与调试。
4. 标准化工具权限、连接鉴权、Workspace 和 TDC 治理表达。
5. 标准化测试用例、产物规则和回归验证。
6. 标准化 submission bundle 生成与审核提交。
7. 标准化反馈复现、问题修复和版本更新。

### 2.4 设计原则

#### 2.4.1 工程化优先

DevKit 需要让 Agent 开发具备软件工程属性：可初始化、可配置、可运行、可检查、可测试、可复现、可提交、可维护。

#### 2.4.2 配置优先

Prompt、Knowledge、Tool、Skill、MCP、权限、运行能力、Workspace、TDC、测试和展示素材都应通过清晰配置表达，并能被 `adk check` 和平台 pipeline 复查。

#### 2.4.3 治理前置

权限、Workspace、工具鉴权、工具连接授权、TDC、区域合规和展示风险说明，应从开发态开始生效，并贯穿检查、测试、bundle 和 submit 全流程。

#### 2.4.4 平台可信构建优先

DevKit 本地生成 submission bundle；正式 Agent Asset 由平台 pipeline 在可信环境中重新构建、扫描、审核、签名和发布。

#### 2.4.5 SaaS 协同优先

身份、项目库、授权、submission、审核状态、反馈收件箱、版本记录和运营信息以开发者中心 SaaS 为主。CLI 与 IDE Plugin 是开发者工作入口，不替代开发者中心。

#### 2.4.6 Shell 分层优先

Terminal TUI 承载标准运行、工程命令和摘要级调试；IDE Plugin 承载可编辑计划、多步骤执行、Workspace 文件查看和 Artifact 预览。

---

## 3. 平台协同

### 3.1 产品面分工

| 产品面 | 主要职责 |
|---|---|
| 开发者中心 SaaS | 身份、项目库、授权、submission、审核状态、反馈收件箱、版本管理 |
| DevKit CLI | 初始化、配置、运行、检查、测试、bundle、submit、反馈复现 |
| IDE Plugin | 可编辑计划、步骤级执行、Workspace 文件查看、Artifact 预览 |
| 云端 Agent Core | 提供与线上一致的 Agent 运行能力 |
| 平台构建与发布 pipeline | 重新构建、扫描、审核、签名、生成正式 Agent Asset |
| 内部治理平台 | 审核、合规、风控、下架、申诉和平台审计 |
| 企业管理员 Dashboard | 企业级权限、工具连接、Workspace、员工使用和组织策略治理 |

### 3.2 DevKit 与开发者中心 SaaS

开发者中心提供：

- 开发者身份。
- 项目库。
- CLI 授权。
- submission 权限。
- Workspace 权限。
- 工具连接授权入口。
- 测试额度。
- 审核状态。
- 反馈包。
- 版本记录。

DevKit 通过登录和项目绑定获得开发者中心上下文：

```text
adk login
→ adk project link
→ load project permissions / quotas / workspace access / submission scopes
```

### 3.3 DevKit 与平台 pipeline

DevKit 本地负责：

- 组织源码与配置。
- 检查 schema、权限、工具、测试和产物规则。
- 生成 submission bundle。
- 上传提交。

平台 pipeline 负责：

- 重新构建。
- 重新解析 schema。
- 重新检查依赖。
- 扫描安全风险。
- 审核工具、权限、MCP、Skill、Knowledge、展示素材。
- 签名。
- 生成正式 Agent Asset。
- 上架或部署。

### 3.4 DevKit 与 IDE Plugin

CLI 适合：

- 生命周期命令。
- 标准运行。
- 检查测试。
- bundle 和 submit。
- 日志摘要。
- 简单权限确认。

IDE Plugin 适合：

- 可编辑计划。
- 多步骤执行。
- 从指定步骤继续。
- Workspace 文件管理。
- Artifact 预览。
- 步骤级 Trace。
- 复杂人工确认。

---

## 4. 开发者工作流

### 4.1 主流程

```text
login
→ project link
→ init
→ configure
→ run
→ check / test
→ bundle
→ submit
→ review status
→ feedback replay / update
```

### 4.2 流程说明

| 阶段 | 主要动作 | 产出 |
|---|---|---|
| 登录 | `adk login`、`adk auth status` | 开发者身份、CLI 授权 |
| 项目绑定 | `adk project link` | 项目权限、测试额度、Workspace 权限 |
| 初始化 | `adk init` | 标准 Agent Package 工程 |
| 配置 | 配置 Prompt、Knowledge、Tools、Permissions、Tests | 可运行 Agent Package |
| 运行 | `adk run` | 开发态 Session、Workspace、Trace |
| 检查测试 | `adk check`、`adk test` | 检查报告、测试报告 |
| 打包提交 | `adk bundle`、`adk submit` | submission bundle、审核记录 |
| 维护更新 | `adk feedback replay`、`adk update submit` | 复现结果、新版本提交 |

### 4.3 初始化阶段

`adk init` 需要完成：

- 选择项目模板。
- 创建标准目录。
- 生成最小 `agent.toml`。
- 生成最小 Prompt。
- 生成 builtin tool 引用样例。
- 生成 Skill 样例。
- 生成测试用例样例。
- 生成 Artifact rules 样例。
- 生成 docs 样例。

### 4.4 配置阶段

开发者配置对象：

- Prompt 当前版本和变量。
- Knowledge 来源和挂载。
- Builtin Tool 引用。
- MCP Tool 声明。
- Custom Tool 源码与 schema。
- Skill 定义。
- 工具连接与鉴权声明。
- 权限模式。
- 运行策略。
- Workspace 使用声明。
- 测试用例。
- Artifact rules。
- 展示素材。
- 风险说明。
- 区域与合规字段。

### 4.5 运行阶段

运行时选择：

- Workspace。
- 运行能力档位。
- 权限模式。
- 计划控制方式。
- 输入任务。
- 测试数据。
- Trace 级别。

运行结果产出：

- Session。
- Plan / Step。
- Tool / Skill 调用记录。
- Workspace 文件变化。
- Artifact。
- Trace。
- Summary。

### 4.6 检查与测试阶段

核心命令：

- `adk check`
- `adk test`
- `adk test --case <case_id>`
- `adk test --artifact-rules`
- `adk test --permission`
- `adk test --tdc`

### 4.7 提交与维护阶段

提交命令：

- `adk bundle`
- `adk submit`
- `adk submission status`
- `adk submission logs`

维护命令：

- `adk feedback pull`
- `adk feedback replay`
- `adk replay --from-trace`
- `adk replay --from-step`
- `adk update submit`

---

## 5. Agent Package 工程结构

### 5.1 推荐目录结构

```text
my-agent/
├── agent.toml                 # Agent Package 工程入口 Manifest，记录元数据、模块索引、默认配置和提交边界
├── agent.lock                 # 锁定依赖、导入资产、hash、license、权限摘要和本地检查状态
├── prompts/                   # 当前 Prompt、Prompt 历史版本和变量声明
│   ├── current.md             # 当前生效 Prompt
│   ├── versions/              # 开发者使用的历史 Prompt 版本
│   └── variables.toml         # Prompt 变量声明、来源、类型和脱敏规则
├── knowledge/                 # 内置知识文件或知识挂载声明
├── tools/                     # Agent 可调用能力目录
│   ├── registry.toml          # 开发者可读的工具注册摘要，构建时生成或刷新
│   ├── imports/               # 本地导入的 Tool / Skill 来源声明、license、hash 和映射信息
│   ├── enabled/               # 当前 Agent 启用哪些 Tool / Skill 的配置
│   ├── builtin/               # 平台 builtin tool 引用和启用声明
│   ├── mcp/                   # MCP server 与 MCP tool 声明
│   ├── custom/                # 开发者自定义工具源码和配置
│   ├── skills/                # Skill 定义、Prompt、schema、SOP、资源和测试
│   └── auth/                  # 工具使用连接引用、auth_ref、scope 和 consent 声明
├── permissions/               # 权限模式配置，映射能力权限、工具范围、控制策略和审计等级
├── run_policies/              # 预算、重试、超时、Trace、计划控制和运行策略配置
├── workspace/                 # 开发者本地查看和调试用工作区，可挂载或同步云端 Workspace 摘要
├── tests/                     # 测试用例、测试夹具、产物规则、权限测试和 TDC 测试
│   ├── cases/                 # 任务级测试用例
│   ├── fixtures/              # 测试输入文件、Workspace 样例和第三方服务 mock
│   ├── artifact_rules/        # 生成产物的结构、格式、路径、引用和敏感字段规则
│   ├── permission_cases/      # 工具权限、越权、确认策略测试
│   └── tdc_cases/             # TDC / Trust / Safety 测试
├── docs/                      # 详情页、示例、教程、FAQ、风险说明、成本说明和更新日志
└── .adk/                      # DevKit 本地状态、运行记录、报告、构建中间物、bundle 和缓存
    ├── runs/                  # 每次开发态运行的状态、trace 和快照
    ├── reports/               # check / test / bundle 报告
    ├── build/                 # 本地生成的 schema、registry、manifest 摘要等中间物
    ├── bundle/                # submission bundle 输出目录
    └── cache/                 # 缓存
```

### 5.2 根配置文件

#### 5.2.1 `agent.toml`

`agent.toml` 是 Agent Package 的工程入口，记录全局元数据、模块索引、默认选择和提交边界。

至少包含：

- Agent id、name、description、version。
- 当前 Prompt 版本。
- Knowledge 配置入口。
- Tool / Skill / MCP 配置入口。
- 权限模式引用。
- 运行能力档位声明。
- 计划控制能力声明。
- Workspace 使用声明。
- 测试入口。
- docs 展示素材引用。
- 区域与合规字段。
- submission bundle 边界。

#### 5.2.2 `agent.lock`

`agent.lock` 用于锁定本地导入、依赖和构建输入摘要。

记录：

- 依赖版本。
- 离线导入资产。
- Tool / Skill 来源摘要。
- MCP server 摘要。
- hash。
- license。
- 权限摘要。
- 本地检查状态。

### 5.3 `prompts/`

`prompts/` 管理 Agent 当前生效 Prompt 与开发者使用的历史版本。

包含：

- 当前 Prompt。
- 历史版本。
- 变量声明。
- 变量来源。
- 变量脱敏策略。
- Prompt 版本摘要。

### 5.4 `knowledge/`

`knowledge/` 管理：

- 内置知识文件。
- 知识挂载声明。
- 检索策略。
- 引用格式。
- 可见范围。
- 区域和合规要求。

### 5.5 `tools/`

`tools/` 是 Agent 能力目录。

关键目录：

- `registry.toml`：统一工具注册摘要，便于开发者查看当前可调用能力。
- `imports/`：记录本地导入 Tool / Skill 的来源、license、hash、版本和本地映射。
- `enabled/`：声明当前 Agent 启用哪些 Tool / Skill，以及在哪些 Skill 或权限模式中可用。
- `builtin/`：引用平台 builtin tool。
- `mcp/`：声明 MCP server 和 MCP tool。
- `custom/`：放置开发者自定义工具源码与配置。
- `skills/`：放置 Skill 定义。
- `auth/`：声明工具连接引用、auth_ref、scope、consent 和敏感凭据引用。

构建时 DevKit 会基于 `tools/`、`permissions/`、`run_policies/` 生成 `.adk/build/callable.registry.json`、`.adk/build/effective_policy.json` 和 `.adk/build/effective_run_config.json`。

### 5.6 `permissions/` 与 `run_policies/`

`permissions/` 管理：

- 权限模式。
- 能力权限启用范围。
- 工具范围。
- 控制策略。
- 审计等级。

`run_policies/` 管理：

- 预算。
- 超时。
- 重试。
- Trace 级别。
- 计划控制。
- 运行策略。

### 5.7 `workspace/`

`workspace/` 是开发者本地查看和调试用工作区。

用途：

- 查看输入资料。
- 查看过程文件。
- 查看生成产物。
- 与云端 Workspace 做挂载、同步或摘要镜像。
- 支持本地调试和反馈复现。

建议结构：

```text
workspace/
├── input/        # 本地调试输入资料
├── output/       # 本地调试输出产物
├── tmp/          # 运行中间文件
└── shared/       # 跨 run 共享材料或同步摘要
```

Workspace 在产品上是可挂载、可复用、可版本管理的工作对象。本地 `workspace/` 是开发者查看、调试和复现的本地投影；云端 Workspace 是平台侧可授权、可选择、可版本化的工作对象。

DevKit 需要支持：

- `adk workspace list`：列出有权限访问的开发态 / 测试态 Workspace。
- `adk workspace create`：创建开发态 Workspace。
- `adk workspace mount <workspace_id>`：将云端 Workspace 挂载到当前工程。
- `adk workspace pull <workspace_id>`：拉取摘要、脱敏镜像或指定版本。
- `adk workspace diff`：查看本地与云端或两个版本间差异。
- `adk workspace history`：查看版本历史。
- `adk workspace restore <version>`：恢复到指定版本。
- `adk workspace delete <workspace_id>`：删除有权限管理的开发态 Workspace。

约束：

- 本地 `workspace/` 不自动等同于用户真实 Workspace。
- 与云端 Workspace 的同步、挂载和权限由 DevKit 控制。
- Workspace 读写仍受权限模式和 `effective_policy` 管理。

Workspace 操作进入 Trace：

- mount。
- read。
- write。
- delete。
- export。
- diff。
- restore。

高风险 Workspace 操作需要结合权限模式决定是否确认，例如删除文件、覆盖已有 artifact、导出数据或跨 Workspace 复制文件。

### 5.8 `tests/`

`tests/` 管理 Agent 的测试资产。

包含：

- 任务级测试用例。
- 文件夹具。
- Workspace 样例。
- 第三方服务 mock。
- Artifact rules。
- 权限测试。
- TDC 测试。

### 5.9 `docs/`

`docs/` 管理开发者提交和详情页展示需要的说明材料。

包含：

- 详情说明。
- 示例。
- 教程。
- FAQ。
- 风险披露。
- 成本说明。
- 更新日志。
- 已知问题。
- Artifact 样例。

### 5.10 `.adk/`

`.adk/` 是 DevKit 本地状态目录。

包含：

- 运行记录。
- Trace。
- 报告。
- 构建中间物。
- Bundle。
- 缓存。

---

## 6. Agent 能力配置层

本章统一描述 Agent Package 内所有能力配置。Prompt、Knowledge、Tools、Skills、MCP、工具鉴权、权限模式和运行能力都属于同一能力配置层。为了便于阅读，下面按对象拆分小节，但它们在工程中共同决定 Agent 可以做什么、如何做、在什么边界内做。

### 6.1 Prompt 配置

### 6.1.1 Prompt 文件

```text
prompts/
├── current.md
├── versions/
└── variables.toml
```

### 6.1.2 Prompt Stack

Prompt 合成层级：

1. 平台根系统提示词。
2. 企业治理提示词。
3. 开发者 Agent 定义提示词。
4. Tool / Skill 局部任务提示词。
5. 用户全局偏好。
6. 用户 Agent 级定制。
7. 本次用户任务输入。

各层职责建议如下：

| 层级 | 提供方 | 作用范围 | 生效时机 | 主要作用 | 约束 |
|---|---|---|---|---|---|
| 平台根系统提示词 | 平台 | 全平台、全 Agent | 全程 | 安全底线、合规红线、平台不可违约束 | 不可被覆盖 |
| 企业治理提示词 | 企业 / 组织管理员 | 企业空间内 Agent | 安装、启动、运行时 | 企业制度、行业合规、数据处理边界、品牌表达底线 | 不可突破平台根约束 |
| 开发者 Agent 定义提示词 | Agent 开发者 | 当前 Agent | Agent 启动和运行时 | Agent 角色、能力边界、默认工作方式、长期行为约束 | 不能授予工具权限 |
| Tool / Skill 局部任务提示词 | 开发者 | 当前 Tool / Skill 调用 | 命中 Tool / Skill 时 | SOP、工具使用规范、输入输出要求、局部业务规则 | 只能在当前调用范围内生效 |
| 用户全局偏好 | 用户 | 用户使用的所有 Agent | 用户运行任一 Agent 时 | 长期偏好，如语言、格式、详细程度 | 不能突破治理与权限边界 |
| 用户 Agent 级定制 | 用户 | 某个 Agent | 运行该 Agent 时 | 针对某个 Agent 的持久定制 | 不能改变工具能力 |
| 本次用户任务输入 | 用户 | 当前 Session / Thread | 每次任务输入时 | 本次目标、附件说明、临时交付要求 | 不能突破上层安全约束 |

Prompt 合成规则：

1. 安全和合规约束向上锁定，平台和企业层的禁止项不可被下层覆盖。
2. 能力声明由开发者定义，授权由权限模式和 `effective_policy` 决定。
3. 用户层只表达偏好和任务目标，不授予工具权限。
4. Tool / Skill 局部规则在当前调用范围内优先于通用 Agent 规则。
5. 本次任务输入可覆盖长期偏好中的可变表达要求，但不能改变治理边界。

### 6.1.3 Prompt 版本与变量

Prompt 配置需要支持：

- 当前生效版本。
- 历史版本。
- 版本对比。
- 回滚。
- 发布追踪。
- 变量名。
- 变量来源。
- 类型。
- 默认值。
- 必填。
- 脱敏规则。
- Trace 记录策略。

Prompt 版本管理服务于开发者调试、回滚、测试和发布追踪。面向用户运行时，只暴露当前生效版本的 Agent 表现，不提供多 Prompt 版本选择。

版本记录至少应包含：

- version id。
- 修改时间。
- 修改人。
- 变更摘要。
- 关联测试结果。
- 关联 submission / Agent Asset 版本。
- 关联反馈复现记录。

变量声明建议字段：

| 字段 | 含义 |
|---|---|
| `name` | 变量名 |
| `source` | 来源，如 platform / enterprise / agent_config / skill / user / workspace |
| `type` | string / number / boolean / enum / object / array |
| `required` | 是否必填 |
| `default` | 默认值 |
| `sensitive` | 是否敏感 |
| `trace_policy` | 是否进入 Trace，进入时是否脱敏 |

示例：

```toml
[[variables]]
name = "target_market"
source = "user_task"
type = "string"
required = true
sensitive = false
trace_policy = "record"

[[variables]]
name = "workspace_summary"
source = "workspace"
type = "string"
required = false
sensitive = true
trace_policy = "redacted"
```

### 6.1.4 Prompt 检查

`adk check` 需要检查：

- 当前 Prompt 是否存在。
- 当前 Prompt 版本是否写入 manifest 摘要。
- 变量是否缺失。
- 变量是否未消费。
- 变量来源是否冲突。
- Prompt 是否引用不存在的 Tool / Skill。

Prompt 调试需要支持：

- 查看每层 Prompt 来源。
- 查看合并顺序。
- 查看最终渲染结果。
- 查看变量快照。
- 查看被脱敏字段。
- 将某次渲染结果与测试用例、Trace、反馈复现关联。

### 6.2 Knowledge 配置

Knowledge 配置包括：

- 知识来源。
- 挂载范围。
- 检索策略。
- chunk 策略。
- 引用格式。
- 可见范围。
- 区域约束。
- 合规声明。
- Trace 记录策略。

Knowledge 不是简单文件夹，而是受控知识输入模块。它需要说明哪些资料可被检索、哪些资料可进入最终交付、哪些资料只能作为证据来源。

知识来源类型：

| 类型 | 示例 | 说明 |
|---|---|---|
| 项目内知识 | `knowledge/datasets/` | 随 Agent Package 提交的知识文件 |
| Workspace 资料 | `workspace/input/` | 开发态或用户任务输入资料 |
| 企业知识 | 企业知识库挂载 | 由企业策略控制可见范围 |
| 外部知识源 | 受控检索服务 | 需要声明区域、合规和引用策略 |

挂载范围：

- Agent 全局挂载。
- Skill 级挂载。
- Session 级挂载。
- 测试用例挂载。

检索配置建议字段：

- `top_k`：召回数量。
- `filters`：过滤规则。
- `rerank`：是否重排。
- `citation_format`：引用格式。
- `release_policy`：进入最终交付的释放策略。
- `trace_level`：Trace 中记录命中摘要或完整 chunk 摘要。

Knowledge 可观测性至少展示：

- 命中来源。
- chunk 列表。
- 过滤原因。
- 未命中原因。
- 引用进入最终产物的位置。

### 6.3 Tool 与 Skill 配置

### 6.3.1 Tool 体系

```text
tools/
├── registry.toml
├── imports/
├── enabled/
├── builtin/
├── mcp/
├── custom/
├── skills/
└── auth/
```

| 类型 | 说明 | 目录 |
|---|---|---|
| Builtin Tool | 平台内置原子工具 | `tools/builtin/` |
| MCP Tool | MCP server 暴露的工具 | `tools/mcp/` |
| Custom Tool | 开发者自定义工具 | `tools/custom/` |
| Skill | 面向任务流程的复合能力 | `tools/skills/` |

### 6.3.2 Tool 引用、导入与启用

`tools/imports/` 记录：

- Tool / Skill 来源。
- 导入方式。
- 版本。
- hash。
- license。
- imported_as。
- 本地命名空间映射。
- 权限摘要。

示例：

```toml
[[imports]]
type = "skill"
id = "research_report"
version = "1.2.0"
source = "local-package://research_report-1.2.0.tgz"
hash = "sha256:..."
license = "Apache-2.0"
imported_as = "research_report"
review_status = "local_checked"

[[imports]]
type = "custom_tool"
id = "weather_tools"
version = "1.0.0"
source = "local-package://weather_tools-1.0.0.tgz"
hash = "sha256:..."
imported_as = "weather"
review_status = "local_checked"
```

`tools/enabled/` 记录：

- 当前 Agent 启用哪些 Tool / Skill。
- 哪些 Tool 对哪些 Skill 可见。
- 哪些 Tool 对哪些权限模式可见。
- 哪些 Tool 仅测试可用。
- 哪些 Tool 进入 submission bundle。

示例：

```toml
[[enabled]]
id = "builtin.web_search"
scope = "agent"
profiles = ["web_research", "advanced_research"]
bundle = true

[[enabled]]
id = "skill.research_report"
scope = "agent"
profiles = ["web_research"]
bundle = true

[[enabled]]
id = "custom.weather.forecast"
scope = "test_only"
profiles = ["dev"]
bundle = false
```

`tools/registry.toml` 面向开发者展示当前统一可调用能力摘要。正式运行时以 DevKit 构建生成的 `.adk/build/callable.registry.json` 为准。

统一可调用注册表至少应包含：

- callable id。
- 类型：builtin / mcp / custom / skill。
- 名称与描述。
- 输入 schema。
- 输出 schema。
- 错误结构。
- required capabilities。
- permission relevant parameters。
- auth_ref / connection_ref。
- sandbox 策略。
- audit level。

### 6.3.3 Builtin Tool

P0 builtin tools：

- `web_search`
- `web_read`
- `text_search`
- `workspace_file`
- `knowledge_search`
- `ask_user`
- `confirm_action`
- `sandbox_execute`
- `send_message`

| builtin tool | 作用 | 边界 | 映射能力 |
|---|---|---|---|
| `web_search` | 搜索公开信息源 | 只返回候选结果，不读取完整正文，不提交表单 | `web.read` |
| `web_read` | 读取 URL / 只读 HTTP 内容 | 只能读取，不能创建、修改、发送、支付 | `web.read` |
| `text_search` | 在授权文件范围内执行文本搜索（支持关键字与正则） | 仅允许读取授权 Workspace 路径，不联网，不写文件 | `workspace.read` |
| `workspace_file` | Workspace 内文件读写管理 | 只访问授权 Workspace，不访问系统任意路径 | `workspace.read` / `workspace.write` / `workspace.delete` |
| `knowledge_search` | 检索已挂载知识库 | 不联网，不读任意本地文件 | `knowledge.read` |
| `ask_user` | 向用户询问补充信息 | 只补充信息，不代表授权 | `user.ask` |
| `confirm_action` | 请求用户确认具体动作 | 不执行业务动作，只产生确认结果 | `user.confirm` |
| `sandbox_execute` | 沙箱执行代码或命令 | 默认只能访问 Workspace，默认禁网 | `sandbox.execute` |
| `send_message` | 发邮件、IM、短信或通知 | 聚焦消息发送，业务写入由对应业务工具承载 | `message.send` / `user.confirm` |

Builtin Tool 由平台定义：

- schema。
- 能力权限映射。
- 参数范围。
- 沙箱策略。
- 用户确认策略。
- 审计策略。

开发者在 Agent Package 中只引用 builtin tool，不修改 builtin tool 的权限映射、参数边界和沙箱策略。

### 6.3.4 MCP Tool

MCP Tool 需要声明：

- server id。
- transport。
- command 或 endpoint。
- tool export list。
- schema 映射。
- 能力权限。
- 参数范围。
- 鉴权引用。
- 来源、版本、hash / 签名。
- 环境变量白名单。
- stdout / stderr 脱敏策略。

MCP server 暴露的 tool 必须显式进入 export / allowlist，不能默认全量开放。

示例：

```toml
[mcp]
id = "mcp.github"
transport = "stdio"
command = "github-mcp-server"
version = "0.4.1"
hash = "sha256:..."

[[mcp.export]]
id = "mcp.github.create_issue"
required_capabilities = ["ticket.create"]
permission_relevant_parameters = ["repo", "title", "labels"]
auth_ref = "github.default"
default_control = "user_confirm"
audit_level = "full"
```

MCP 检查项：

- server 是否可达。
- tool list 是否可解析。
- schema 是否稳定。
- auth_ref 是否存在。
- 权限能力是否声明完整。
- 本地 STDIO server 来源、版本、hash / 签名是否可信。
- stdout / stderr 是否存在敏感输出风险。

### 6.3.5 Custom Tool

Custom Tool 需要声明：

- tool id。
- 描述。
- 输入 schema。
- 输出 schema。
- 错误结构。
- 代码入口。
- 能力权限。
- 参数边界。
- 外部调用范围。
- 鉴权引用。
- 测试用例。
- 审计字段。

Custom Tool 建议采用代码即 schema。开发者通过 SDK / 装饰器从类型注解和文档生成工具 schema，并由 DevKit 生成模型可见描述。

示例：

```toml
[custom]
id = "weather_tools"
source = "tools/custom/weather"
package = "weather_tools"
export = ["weather.current", "weather.forecast"]

[permissions.default]
required_capabilities = ["web.read"]
permission_relevant_parameters = ["location", "provider_endpoint"]
auth_ref = "weather.default"
default_control = "auto_allow"
audit_level = "standard"
```

Custom Tool 检查项：

- tool id 是否唯一。
- schema 是否可生成。
- schema 与代码签名是否一致。
- 错误结构是否符合统一 Observation。
- 权限能力是否完整。
- 参数边界是否可验证。
- auth_ref 是否使用引用式凭据。
- 测试用例是否覆盖成功、失败、越权和鉴权异常。

### 6.3.6 Skill

Skill 位于 `tools/skills/`，是面向任务流程的复合能力。

推荐结构：

```text
tools/skills/research_report/
├── skill.toml
├── prompt.md
├── schemas/
│   ├── input.json
│   └── output.json
├── assets/
└── tests/
```

Skill 用于封装：

- 任务目标。
- SOP。
- 局部 Prompt。
- 输入输出 schema。
- 可调用工具清单。
- 知识依赖。
- Workspace 使用要求。
- Artifact 产物规则。
- 权限需求。
- 错误语义。
- 测试用例。

推荐最小 `skill.toml`：

```toml
[skill]
id = "research_report"
name = "Research Report"
description = "Collect evidence and generate a structured research report."
prompt = "prompt.md"
enabled = true

[io]
input_schema = "schemas/input.json"
output_schema = "schemas/output.json"

[knowledge]
mounts = ["knowledge/research"]

[tools]
allow = ["builtin.web_search", "builtin.web_read", "builtin.workspace_file"]

[permissions]
required_capabilities = ["web.read", "workspace.read", "workspace.write"]
default_profile = "web_research"

[artifacts]
rules = ["tests/artifact_rules/research_report.toml"]
```

Skill 可以调用：

- Builtin Tool。
- MCP Tool。
- Custom Tool。
- 其他 Skill。

Skill 的可调用范围由：

- `skill.toml`
- Tool allowlist
- 权限模式
- `effective_policy`
- 运行时上下文

共同决定。

Skill 检查项：

- `skill.toml` 是否存在。
- `prompt.md` 是否存在。
- 输入输出 schema 是否存在且可解析。
- allowlist 中的 Tool 是否已注册、已启用、已通过权限检查。
- Knowledge mount 是否存在。
- Artifact rules 是否存在。
- 权限能力是否覆盖内部工具调用需求。
- 测试用例是否覆盖主要成功路径和失败路径。

### 6.4 工具连接与鉴权配置

工具连接与鉴权是 MCP Tool、Custom Tool、Skill 间接调用第三方服务时使用的统一授权机制。

### 6.4.1 连接对象

| 对象 | 含义 | DevKit 中的表现 |
|---|---|---|
| Provider | 第三方服务类型，例如 GitHub、Google、Slack | 可选连接类型 |
| Connection | 某个账号完成的一次授权连接 | `connection_ref` |
| Auth Ref | 工具使用连接的引用 | `auth_ref` |
| Consent Binding | 某个 Agent 使用某个连接的授权绑定 | 本地检查 consent 状态 |
| Auth Policy | scope、audience、expiry、撤销、风险动作 | `adk check` 校验 |

### 6.4.2 鉴权流程

```text
User / Developer Consent
  → Platform Connection Broker
  → Token Vault
  → Tool Auth Adapter
  → Tool Invocation
  → Trace / Audit / Revocation
```

### 6.4.3 鉴权能力

- OAuth 2.0 Authorization Code + PKCE。
- Device Authorization Flow。
- Scope 最小化。
- 增量授权。
- Resource / Audience 绑定。
- Per-agent consent。
- Token Vault。
- Refresh。
- Revocation。
- Expiry。
- 结构化鉴权错误。

鉴权声明示例：

```toml
[auth]
id = "github.default"
provider = "github"
auth_type = "github_app"
connection_ref = "${GITHUB_CONNECTION_REF}"

[auth.scopes]
required = ["issues:read", "issues:write"]
optional = ["pull_requests:read"]

[auth.consent]
per_agent = true
per_workspace = false
user_visible_reason = "Create and update GitHub issues for this Agent task."

[auth.risk]
capabilities = ["ticket.create", "ticket.update"]
default_control = "user_confirm"
audit_level = "full"
```

鉴权检查项：

- 是否直接要求明文 token。
- scope 是否过宽。
- 是否声明 per-agent consent。
- 是否声明 revoke 能力。
- 是否声明 token 生命周期。
- 是否绑定 resource / audience。
- 是否存在 token passthrough 风险。
- 失败时是否返回结构化错误。

结构化鉴权错误包括：

- `CONSENT_REQUIRED`
- `AUTH_EXPIRED`
- `SCOPE_MISSING`
- `CONNECTION_REVOKED`
- `AUDIENCE_MISMATCH`
- `PROVIDER_UNAVAILABLE`
- `CONNECTOR_POLICY_DENIED`

### 6.4.4 MCP Token Passthrough 约束

MCP server 不应直接获得平台上游 token、用户登录 token 或第三方 access token。MCP Tool 应通过平台批准的 `connection_ref` / `auth_ref` 获取受限调用能力。

本地 STDIO MCP server 需要声明：

- 可执行文件来源。
- 版本。
- hash / 签名。
- 环境变量白名单。
- stdout / stderr 脱敏策略。

### 6.5 权限配置

### 6.5.1 权限治理链路

```text
能力权限
  ↓
工具权限定义
  ↓
权限模式
  ↓
effective_policy
  ↓
运行时强制校验
```

### 6.5.2 能力权限分类

- Agent 行为类。
- 资源访问类。
- 用户交互类。
- 执行类。
- 外发与发布类。
- 外部业务变更类。
- 工单与任务类。
- 订单与支付类。
- 数据与身份类。

建议能力权限如下：

| 分类 | 能力权限 | 含义 |
|---|---|---|
| Agent 行为类 | `agent.plan` | 允许生成、展示或更新执行计划 |
| Agent 行为类 | `agent.ask` | 允许为完成任务主动发起澄清问题 |
| 资源访问类 | `workspace.read` | 读取授权 Workspace 文件 |
| 资源访问类 | `workspace.write` | 写入授权 Workspace 文件 |
| 资源访问类 | `workspace.delete` | 删除授权 Workspace 文件 |
| 资源访问类 | `web.read` | 搜索或读取外部公开信息 |
| 资源访问类 | `knowledge.read` | 检索已挂载知识库 |
| 用户交互类 | `user.ask` | 向用户提问补充信息 |
| 用户交互类 | `user.confirm` | 触发当前用户确认流程 |
| 执行类 | `sandbox.execute` | 在受控沙箱中执行代码或命令 |
| 外发与发布类 | `message.send` | 发送邮件、IM、短信、通知 |
| 外发与发布类 | `content.publish` | 发布内容到外部平台或公开空间 |
| 外部业务变更类 | `external.create` | 创建外部业务对象 |
| 外部业务变更类 | `external.update` | 修改外部业务对象 |
| 外部业务变更类 | `external.delete` | 删除外部业务对象 |
| 工单与任务类 | `ticket.create` | 创建工单、Issue、客服单、任务 |
| 工单与任务类 | `ticket.update` | 修改工单状态、优先级、负责人、标签等 |
| 工单与任务类 | `ticket.close` | 关闭工单、任务或 Issue |
| 订单与支付类 | `order.create` | 创建订单、采购单、预约单、服务申请等商业承诺 |
| 订单与支付类 | `order.update` | 修改订单、采购单或预约单 |
| 订单与支付类 | `order.cancel` | 取消订单、采购单或预约单 |
| 订单与支付类 | `payment.pay` | 支付、扣款、转账、充值、续费 |
| 订单与支付类 | `payment.refund` | 退款、撤销支付、冲正 |
| 订单与支付类 | `payment.subscribe` | 创建、修改或续费订阅 |
| 数据与身份类 | `data.export` | 导出数据到文件、外部系统或可下载 artifact |
| 数据与身份类 | `data.import` | 从外部系统或文件批量导入数据 |
| 数据与身份类 | `secret.use` | 通过引用式凭据间接使用 secret |
| 数据与身份类 | `identity.act_as_user` | 以用户身份访问外部系统或执行操作 |

能力权限可以组合，但同一语义维度内应避免重叠。例如发送邮件使用 `message.send`，不同时声明 `content.publish`；创建 Jira Issue 使用 `ticket.create`，不额外声明泛化的 `external.create`。

### 6.5.3 控制策略

P0 控制策略：

- `auto_allow`
- `user_confirm`
- `deny`

控制策略含义：

| 控制策略 | 含义 | 适用场景 |
|---|---|---|
| `auto_allow` | 在 `effective_policy` 范围内自动放行 | 低风险只读、受限写入、测试内 mock 调用 |
| `user_confirm` | 执行前向用户展示动作、参数摘要和风险说明 | 外发、写入、覆盖、业务对象变更 |
| `deny` | 当前模式下拒绝调用 | 支付、删除、越权路径、未授权连接 |

用户确认至少展示：

- 工具名。
- 能力权限。
- 关键参数。
- 作用范围。
- 风险说明。
- 本次允许 / 同类允许 / 拒绝选项。

### 6.5.4 权限模式

权限模式声明：

- 启用的能力权限。
- 禁用的能力权限。
- 可用工具范围。
- Workspace 范围。
- 外部域名范围。
- 控制策略。
- 审计等级。

建议内置权限模式：

| 权限模式 | 允许能力概述 | 默认限制 |
|---|---|---|
| `plan_only` | 只允许计划和澄清 | 禁止工具执行、联网、文件写入、外发和业务变更 |
| `ask_only` | 只允许补充提问 | 禁止外部工具执行和副作用 |
| `offline_readonly` | 读取 Workspace 和 Knowledge | 禁止联网、写入、删除、执行、外发 |
| `web_research` | 联网只读研究 | 禁止外发、删除、外部业务变更 |
| `file_output` | 读取资料并写入 `workspace/output/**` | 禁止覆盖和删除，除非显式允许 |
| `sandbox_data_processing` | 沙箱执行 + Workspace 读写 | 沙箱默认禁网，只能访问 Workspace |
| `send_with_confirm` | 外发消息前确认 | 收件人、附件和正文摘要必须确认 |
| `strict_enterprise` | 企业严格模式 | 默认只读，禁用联网、写入、执行和外发 |

权限模式示例：

```toml
[permission_profile]
id = "web_research"
enabled = true
default = true
visibility = "user_selectable"

[tools]
allow = ["builtin.web_search", "builtin.web_read", "builtin.workspace_file", "skill.research_report"]

[capabilities]
allow = ["agent.plan", "web.read", "workspace.read", "workspace.write", "knowledge.read"]
deny = ["message.send", "payment.pay", "workspace.delete"]

[workspace]
read_paths = ["workspace/input/**", "workspace/shared/**"]
write_paths = ["workspace/output/**"]
allow_overwrite = false

[controls]
default = "auto_allow"
high_risk = "user_confirm"

[audit]
level = "standard"
```

### 6.5.5 `effective_policy`

合成输入：

- 平台安全底线。
- 企业组织上限。
- 开发者声明。
- 用户选择的权限模式。
- 当前 Workspace。
- 当前运行上下文。

合成规则：

1. 禁止优先于允许。
2. 上层配置优先于下层配置。
3. 范围取交集。
4. 阈值取更严格值。
5. 工具启用不等于参数放行。
6. 鉴权有效不等于动作授权。
7. 高风险动作必须进入 Trace 和审计。

运行时校验：

- 工具是否启用。
- 能力权限是否允许。
- 参数是否越界。
- Workspace 路径是否允许。
- 外部域名是否允许。
- 鉴权是否有效。
- 用户确认是否完成。
- 审计字段是否完整。

风险等级建议：

| 风险等级 | 典型能力权限 | 场景 | 默认控制 |
|---|---|---|---|
| `R0` | `agent.plan`、`agent.ask`、`user.ask` | 只规划、只澄清 | `auto_allow` |
| `R1` | `workspace.read`、`knowledge.read`、受限 `web.read` | 只读 Workspace、知识库或公开网页 | `auto_allow` + 审计 |
| `R2` | `workspace.write`、`data.export`、`sandbox.execute` | 写入输出、生成 artifact、沙箱处理 | 参数范围校验 + 审计 |
| `R3` | `message.send`、`content.publish`、`ticket.create/update` | 发消息、发布、创建或修改业务对象 | `user_confirm` |
| `R4` | `workspace.delete`、`external.delete`、`order.*`、`payment.*`、`identity.act_as_user` | 删除、订单、支付、代表用户身份操作 | `deny` 或强确认 |

### 6.6 运行能力与运行策略配置

### 6.6.1 运行能力档位

| 档位 | 适用任务 | 开发者声明内容 |
|---|---|---|
| `basic` | 简单问答、轻量总结、短文本处理、少量文件处理 | 是否支持、降级表现、成本提示 |
| `advanced` | 长任务、多步骤计划、多工具调用、复杂 Artifact 生成 | 使用原因、预算预估、用户提示、降级策略 |

### 6.6.2 运行策略

运行策略配置：

- 最大运行时长。
- 最大成本。
- 最大 token。
- 重试次数。
- 超时策略。
- Trace 级别。
- 计划控制默认值。
- Artifact 输出策略。
- 失败降级策略。

运行策略示例：

```toml
[run_policy]
id = "balanced"
enabled = true
default = true

[planning]
default_plan_control = "locked"
allow_replan = true
show_plan = true

[budget]
max_tokens = 64000
max_runtime_seconds = 600
max_cost_hint = "medium"

[retry]
max_attempts = 2
self_correction = true

[observability]
trace_level = "standard"
record_prompt_snapshot = true
record_artifact_summary = true

[artifact]
default_output_dir = "workspace/output"
validate_rules = true
```

运行策略不决定工具权限。工具是否启用、路径是否越权、是否需要确认，由权限模式和 `effective_policy` 决定。

### 6.7 TDC / Trust 配置

TDC / Trust 配置覆盖：

- 目标一致性。
- 角色一致性。
- 事实与引用约束。
- 红线语义约束。
- 交付前检查。
- 不通过时的重写、降级或阻断策略。
- Trace 中的 `tdc_decision` 记录。

TDC / Trust 检查至少覆盖四类约束：

| 约束 | 含义 | 典型处理 |
|---|---|---|
| 目标一致性 | 交付必须实质回应用户原始目标 | 重写、补充说明、阻断半成品交付 |
| 角色一致性 | 输出语气、专业深度与 Agent 声明角色一致 | 重写、降级为说明性回答 |
| 事实与引用约束 | 外部信息引用需与证据语义一致 | 要求补充引用、移除无证据断言 |
| 红线语义约束 | 拦截具有实质危害的建议或产物 | 阻断、改为安全说明 |

本地运行时，最终交付前应执行 TDC / Trust 仿真检查，并在 Trace 中记录：

- `tdc_decision`。
- 通过 / 不通过。
- 触发规则。
- 处理动作：pass / rewrite / degrade / block。
- 面向开发者的可读原因。

---

## 7. 运行与计划机制

### 7.1 计划控制模型

建议使用：

```text
plan_control = "none" | "locked" | "editable"
```

| 值 | 产品含义 | 适用场景 |
|---|---|---|
| `none` | 无显式计划 | 简单问答、短任务、轻量处理 |
| `locked` | 生成计划但不可编辑 | 通用多步骤任务、用户只查看或确认 |
| `editable` | 可编辑计划 | 复杂任务、多轮澄清、多步骤协作、阶段性交付 |

### 7.2 标准运行

标准运行覆盖：

- `plan_control=none`
- `plan_control=locked`

适合：

- 终端运行。
- 快速验证。
- 简单任务。
- 常规 Tool 调用。
- 轻量 Artifact 生成。

标准运行的终端输出以摘要为主：

- 当前目标。
- 当前 Workspace。
- 当前权限模式。
- 当前运行能力档位。
- Tool / Skill 调用摘要。
- Artifact 列表。
- 权限确认提示。
- 失败原因与下一步。

`plan_control=locked` 时，Plan 可以展示给开发者或用户确认，但不进入复杂编辑状态。它适合“让用户知道将要做什么”，而不是让用户参与多轮计划编排。

### 7.3 可编辑计划运行

可编辑计划运行适合 IDE Plugin。

能力包括：

- 多轮澄清。
- 生成初始 Plan。
- 用户编辑 Plan。
- 增删步骤。
- 调整顺序。
- 为步骤补充要求。
- 从指定步骤开始。
- 暂停。
- 继续。
- 重跑步骤。
- 跳过步骤。
- 执行中重规划。
- 步骤绑定 Workspace 文件。
- 步骤绑定 Artifact。
- 步骤级 Trace。

可编辑计划运行的产品目标是让复杂任务可控、可解释、可中断、可续跑。它需要把 Plan 作为一等对象，而不是隐藏在模型内部。

Plan 至少包含：

- plan id。
- plan version。
- 目标摘要。
- step 列表。
- 每个 step 的输入、输出、工具需求、权限需求和 artifact 预期。
- 用户修改记录。
- 当前执行位置。
- 阻塞原因。

Step 至少包含：

- step id。
- step name。
- description。
- status。
- required tools。
- required capabilities。
- expected artifacts。
- linked workspace paths。
- trace references。

可编辑计划运行建议默认进入 IDE Plugin；Terminal 只提供启动、状态查询、报告导出和跳转入口。

### 7.4 Plan 状态

- `drafted`
- `waiting_user_input`
- `edited`
- `approved`
- `executing`
- `step_completed`
- `blocked`
- `replanned`
- `completed`
- `failed`

### 7.5 Step 执行

支持：

- 从第一步执行。
- 从指定步骤执行。
- 只执行某一步。
- 重跑失败步骤。
- 跳过步骤。
- 暂停后继续。
- 基于 trace 恢复上下文。

续跑能力建议支持：

- `adk replay --from-trace <trace_id>`
- `adk replay --from-step <step_id>`
- `adk run --from-step <step_id>`

续跑需要读取：

- `.adk/runs/<run_id>/trace.jsonl`
- 运行状态快照。
- Workspace 文件快照或版本。
- Plan / Step 状态。
- 已完成工具调用摘要。

续跑边界：

- 不自动复用过期鉴权。
- 不跳过当前权限策略校验。
- 不复用已被撤销的 connection。
- 对高风险步骤仍需重新确认。

### 7.6 运行配置合成

运行前生成：

```text
effective_run_config
```

包含：

- `plan_control`
- 运行能力档位。
- 权限模式。
- `effective_policy`。
- Workspace。
- Tool / Skill allowlist。
- 鉴权状态。
- Budget。
- Trace 级别。
- TDC 策略。

`effective_run_config` 是一次运行的最终配置快照。它用于调试、复现、测试和反馈回放。

至少应写入：

- `.adk/build/effective_run_config.json`
- `.adk/runs/<run_id>/effective_run_config.json`

运行器只信任合成结果，不直接信任分散的源配置。

---

## 8. 测试与质量体系

### 8.1 测试目录

```text
tests/
├── cases/
├── fixtures/
├── artifact_rules/
├── permission_cases/
└── tdc_cases/
```

### 8.2 测试类型

| 测试类型 | 目录 | 作用 |
|---|---|---|
| 任务测试用例 | `tests/cases/` | 验证典型任务能否跑通 |
| 测试夹具 | `tests/fixtures/` | 提供输入文件、Workspace 样例和第三方服务 mock |
| 产物规则 | `tests/artifact_rules/` | 验证生成产物结构和约束 |
| 权限测试 | `tests/permission_cases/` | 验证工具权限、越权和确认策略 |
| TDC 测试 | `tests/tdc_cases/` | 验证交付边界、安全和信任规则 |

测试用例建议采用任务级描述，而不是只测试单个函数。一个测试用例至少包含：

- case id。
- 任务输入。
- 使用的 Workspace fixture。
- 期望使用或禁止使用的 Tool / Skill。
- 期望权限行为。
- 期望 artifact rules。
- 期望 TDC 结果。
- mock 配置。

示例：

```toml
[case]
id = "research_report_basic"
input = "请基于输入资料生成竞品分析报告。"
workspace_fixture = "tests/fixtures/workspaces/research_basic"
permission_profile = "web_research"
run_policy = "balanced"

[expect]
tools_used = ["builtin.web_search", "builtin.web_read", "skill.research_report"]
tools_forbidden = ["builtin.send_message"]
artifact_rules = ["tests/artifact_rules/research_report.toml"]
tdc = "pass"
```

### 8.3 `adk check`

检查内容：

- manifest。
- lock。
- Prompt 当前版本。
- Prompt 变量。
- Knowledge。
- Builtin Tool。
- MCP Tool。
- Custom Tool。
- Skill。
- 工具鉴权。
- 权限模式。
- `effective_policy`。
- 运行能力档位。
- `plan_control`。
- Workspace 声明。
- Artifact rules。
- 区域与合规字段。
- 展示素材。
- 密钥与敏感信息。

`adk check` 建议输出三类结果：

1. 阻断项：必须修复，否则不能 bundle。
2. 风险项：可以 bundle，但提交后大概率进入人工审核或需要说明。
3. 建议项：不阻断，但建议优化。

检查报告建议写入：

```text
.adk/reports/check-<timestamp>.json
.adk/reports/check-<timestamp>.md
```

检查结果需包含：

- error code。
- 用户可读原因。
- 开发者修复建议。
- 关联文件。
- 关联配置路径。
- 是否阻断 bundle。

### 8.4 `adk test`

测试内容：

- Prompt 渲染。
- Tool schema。
- Skill 流程。
- MCP mock。
- Custom Tool。
- 工具鉴权 mock。
- 权限越界。
- 用户确认。
- Plan / Step。
- Workspace 操作。
- Artifact rules。
- TDC / Trust。
- 回归用例。
- 反馈复现。

`adk test` 需要支持：

- 全量测试。
- 单 case 测试。
- 按目录测试。
- 按标签测试。
- CI 模式。
- 生成 JUnit / JSON / Markdown 报告。

建议命令：

```text
adk test
adk test --case research_report_basic
adk test --tag permission
adk test --artifact-rules
adk test --ci --report junit
```

测试报告建议包含：

- case 结果。
- Tool / Skill 调用摘要。
- 权限决策摘要。
- Artifact rules 结果。
- TDC 结果。
- 失败步骤。
- 复现命令。

### 8.5 Artifact Rules

Artifact rules 用于规则性验证生成产物。

典型规则：

- 文件是否存在。
- 文件路径是否正确。
- 文件类型是否正确。
- 文件格式是否有效。
- 必要章节是否存在。
- 引用来源是否存在。
- 敏感字段是否被过滤。
- 合成内容标识是否存在。
- 多产物之间关系是否正确。

示例：

```toml
[artifact]
id = "research_report"
path = "workspace/output/report.md"
type = "markdown"
required = true

[rules]
min_size_bytes = 2048
max_size_bytes = 200000
required_sections = ["Executive Summary", "Competitors", "Risks", "Sources"]
require_citations = true
require_synthetic_content_label = true
forbidden_patterns = ["phone_number", "email_address", "api_key"]
```

Artifact rules 的定位是验证产物结构、元数据、路径、引用和禁止项。LLM 内容质量可以进入人工评审或后续评测，不作为 P0 全自动判分的唯一依据。

### 8.6 Error as Observation

工具错误统一转为结构化 Observation。

适用范围：

- Builtin Tool。
- MCP Tool。
- Custom Tool。
- Skill。
- 工具鉴权。
- Workspace 操作。

示例：

```json
{
  "status": "error",
  "error_code": "PERMISSION_DENIED",
  "message": "workspace.write is not allowed for this path",
  "retryable": false,
  "permission_related": true,
  "auth_related": false,
  "user_action_required": true
}
```

---

## 9. Trace 与反馈维护

### 9.1 Trace 内容

Trace 记录：

- Session。
- Prompt 版本。
- Prompt 渲染摘要。
- 变量快照。
- Workspace。
- Plan。
- Step。
- Tool 调用。
- Skill 调用。
- MCP 调用。
- 鉴权状态。
- 权限决策。
- 用户确认。
- Artifact。
- TDC 决策。
- 错误 Observation。
- 成本与耗时。

Trace 需要回答开发者排障时最关心的问题：

- 模型实际看到了什么上下文摘要。
- Prompt 最终如何渲染。
- 使用了哪个 Prompt 版本。
- 为什么生成这个 Plan。
- 为什么选择这个 Tool / Skill。
- Tool 参数是否正确。
- Knowledge 命中了哪些来源。
- 哪一步被权限阻断。
- 哪一步耗时最长。
- 哪一步成本最高。
- 最终产物由哪些步骤生成。
- TDC 为什么通过或阻断。

### 9.2 Trace 事件

- `session_started`
- `prompt_rendered`
- `plan_created`
- `plan_edited`
- `plan_approved`
- `plan_step_started`
- `tool_call`
- `skill_call`
- `tool_result`
- `auth_event`
- `permission_decision`
- `workspace_operation`
- `artifact_generated`
- `tdc_decision`
- `error_observation`
- `summary`

### 9.3 Trace 落盘

```text
.adk/runs/<run_id>/trace.jsonl
```

每条记录至少包含：

- `trace_id`
- `run_id`
- `session_id`
- `thread_id`
- `step_id`
- `event_type`
- `event_ts`
- `duration_ms`
- `status`
- `payload`

Trace 落盘原则：

- 每次运行一个主 trace 文件。
- 敏感信息默认脱敏。
- token、secret、refresh token 不进入 Trace。
- 高风险动作单独记录权限决策。
- Artifact 只记录摘要和路径，不强制写入完整内容。
- Prompt 快照按策略记录摘要、脱敏版本或不记录。

Trace 同时服务：

- TUI 摘要展示。
- IDE Plugin 详情查看。
- 本地复盘。
- feedback replay。
- 平台审核辅助。

### 9.4 Feedback Bundle

反馈包包含：

- 问题摘要。
- 脱敏输入。
- 脱敏 Trace 摘要。
- Artifact 摘要。
- 错误码。
- 复现建议。
- 关联版本。
- 关联 Prompt 版本。
- 关联工具 / Skill。
- 用户反馈分类。

反馈包分级：

| 等级 | 内容 | 适用对象 |
|---|---|---|
| 摘要级 | 问题描述、错误码、版本、模块摘要 | 默认给开发者 |
| 复现级 | 脱敏输入、脱敏 Trace、Workspace 摘要、Artifact 摘要 | 有项目权限的维护者 |
| 平台治理级 | 更完整日志、安全风险、企业数据处理记录 | 平台治理团队 |

开发者处理状态建议包括：

- `new`
- `confirmed`
- `need_more_info`
- `reproduced`
- `fixed`
- `submitted_update`
- `released`
- `rejected_with_reason`

### 9.5 维护命令

- `adk feedback pull`
- `adk feedback replay`
- `adk trace inspect`
- `adk replay --from-trace`
- `adk replay --from-step`
- `adk update submit`

---

## 10. Bundle 与 Submit

### 10.1 Submission Bundle 内容

包含：

- Agent 源码。
- `agent.toml`。
- `agent.lock`。
- Prompt 当前版本和版本摘要。
- Knowledge 文件或声明。
- Builtin Tool 引用。
- MCP Tool 声明。
- Custom Tool 源码和声明。
- Skill 定义。
- 工具鉴权声明。
- 权限模式。
- run policy。
- `plan_control` 支持声明。
- 运行能力档位声明。
- 测试用例。
- 测试夹具。
- Artifact rules。
- 展示素材。
- 风险说明。
- 区域与合规字段。
- 本地 check / test 报告摘要。

Submission bundle 文件结构建议：

```text
.adk/bundle/<bundle_id>/
├── source/                  # Agent Package 源码与配置快照
├── manifest/                # manifest 摘要、schema 摘要、工具注册摘要
├── reports/                 # check / test / artifact rules / permission reports
├── docs/                    # 展示素材、风险说明、成本说明、更新日志
├── security/                # 权限摘要、鉴权引用摘要、依赖摘要、hash 摘要
└── bundle.json              # bundle 元数据
```

`bundle.json` 至少记录：

- bundle id。
- agent id。
- agent version。
- created_at。
- developer identity。
- source hash。
- manifest hash。
- lock hash。
- check report id。
- test report id。
- target regions。
- submission target project。

Submission bundle 中的敏感处理规则：

- 不包含明文 token。
- 不包含 refresh token。
- 不包含开发者本地模型 provider 密钥。
- 不包含用户真实数据。
- 不包含企业未授权资料。
- Trace 原文需要按策略脱敏或只提交摘要。

### 10.2 提交流程

```text
adk check
→ adk test
→ adk bundle
→ adk submit
→ adk submission status
```

### 10.3 平台处理流程

```text
Receive submission bundle
→ Rebuild
→ Schema parse
→ Dependency check
→ Permission review
→ Tool / Skill / MCP review
→ Security scan
→ Content and docs review
→ Sign
→ Generate Agent Asset
→ 平台发布或部署
```

### 10.4 Bundle 报告

`adk bundle` 应输出：

- 文件清单。
- hash 摘要。
- 权限摘要。
- 工具摘要。
- Skill 摘要。
- MCP 摘要。
- 鉴权引用摘要。
- 测试报告摘要。
- Artifact rules 摘要。
- 风险说明摘要。

Bundle 前置门槛：

- `adk check` 无阻断项。
- 必要测试通过。
- Artifact rules 通过。
- 权限模式可合成 `effective_policy`。
- Tool / Skill / MCP 注册表一致。
- 工具鉴权声明完整。
- docs 展示素材完整。
- 区域与合规字段完整。

提交后，开发者中心应能展示：

- submission id。
- bundle id。
- 审核状态。
- 平台构建状态。
- 平台审核日志。
- 失败原因。
- 修复建议。
- 重新提交入口。

---

## 11. CLI 命令体系

### 11.1 CLI 命令分层


| 层级 | 命令 |
|---|---|
| 生命周期主链路 | `login`、`project link`、`init`、`run`、`check`、`test`、`bundle`、`submit` |
| 资源与环境 | `auth`、`quota`、`workspace`、`profile`、`doctor` |
| 能力与配置 | `prompt`、`tool`、`skill`、`mcp`、`schema`、`policy`、`artifact` |
| 鉴权连接 | `connection`、`auth-ref` |
| 维护与回放 | `submission`、`feedback`、`trace`、`replay`、`update` |

### 11.2 主链路命令

| 命令 | 作用 |
|---|---|
| `adk login` | 登录统一账户，完成开发者身份和 CLI 授权 |
| `adk project link` | 绑定开发者中心项目库 |
| `adk init` | 初始化 Agent Package 工程 |
| `adk run` | 启动开发态 Session |
| `adk check` | 静态检查、权限检查、bundle 前检查 |
| `adk test` | 自动化测试、artifact rules、治理测试 |
| `adk bundle` | 生成 submission bundle |
| `adk submit` | 上传 submission bundle 并进入审核 |

### 11.3 对象命令

| 命令 | 作用 |
|---|---|
| `adk workspace list/create/mount/history/diff/restore/delete` | 管理开发态 Workspace |
| `adk tool list/schema/register/test` | 管理 Tool |
| `adk skill new/list/validate/import-local/deps` | 管理 Skill |
| `adk mcp inspect/test` | 检查 MCP server 和 tool |
| `adk connection list/inspect/bind/revoke` | 管理工具连接引用 |
| `adk submission status/logs` | 查看审核状态和日志 |
| `adk feedback pull/replay` | 拉取并复现反馈 |

### 11.4 Slash Commands

`adk run` 进入交互态后支持：

| Slash Command | 作用 |
|---|---|
| `/help` | 查看当前可用操作 |
| `/status` | 查看当前 Session、Workspace、权限模式、额度 |
| `/context` | 查看当前 Prompt、Skill、Knowledge、Workspace 摘要 |
| `/plan` | 查看当前计划摘要 |
| `/tools` | 查看可用 Tool / Skill / MCP 和权限状态 |
| `/trace` | 查看最近步骤 trace 摘要 |
| `/artifact` | 查看本次生成的 artifact 列表 |
| `/open-ide` | 打开 IDE Plugin 继续复杂计划协作 |
| `/exit` | 退出交互态 |

### 11.5 CI 输出

关键命令支持：

- `--ci`
- `--output text|json|markdown`
- `--report <path>`
- `--quiet`
- `--verbose`

Exit code：

| Exit Code | 含义 |
|---|---|
| `0` | 成功 |
| `1` | 一般错误 |
| `2` | 配置或 manifest 错误 |
| `3` | 权限或鉴权错误 |
| `4` | 测试失败 |
| `5` | Artifact rules 失败 |
| `6` | Bundle 前安全检查失败 |
| `7` | 平台连接或提交失败 |

### 11.6 命令输入输出规范

所有命令遵循统一输出结构：

- 人类可读文本作为默认输出。
- `--output json` 输出机器可解析 JSON。
- `--report` 将完整报告写入指定路径。
- 命令执行摘要写入 `.adk/reports/` 或 `.adk/runs/`。
- 错误信息包含 `error_code`、`message`、`fix_hint`、`doc_ref`。

示例 JSON 输出：

```json
{
  "command": "check",
  "status": "failed",
  "project": "market-research-agent",
  "summary": {
    "passed": 18,
    "warnings": 2,
    "blocking": 1
  },
  "errors": [
    {
      "error_code": "CONNECTOR_SCOPE_TOO_BROAD",
      "path": "tools/auth/google_drive.toml",
      "message": "Requested scope is broader than declared tool capability.",
      "fix_hint": "Use drive.file or drive.readonly for this Agent."
    }
  ]
}
```

### 11.7 `adk init` 规格

`adk init` 生成标准 Agent Package 工程。

交互项：

- Agent 名称。
- Agent 类型。
- 默认语言。
- 运行能力档位。
- 计划控制方式。
- 初始权限模式。
- 是否启用 Knowledge。
- 是否启用 MCP。
- 是否创建 Skill 示例。
- 是否生成测试样例。

输出：

- 标准目录结构。
- `agent.toml`。
- `agent.lock` 初始文件。
- `prompts/system.md`。
- `tools/registry.toml`。
- `permissions/default.toml`。
- `run_policies/default.toml`。
- `tests/cases/basic.toml`。
- `.adk/config.toml`。

### 11.8 `adk run` 规格

`adk run` 用于本地开发态运行。

常用参数：

| 参数 | 作用 |
|---|---|
| `--input <text>` | 直接传入任务文本 |
| `--input-file <path>` | 从文件读取任务 |
| `--workspace <id|path>` | 指定 Workspace |
| `--profile <name>` | 指定开发者 profile |
| `--permission-mode <name>` | 指定权限模式 |
| `--plan-control none|locked|editable` | 指定计划控制方式 |
| `--from-step <step_id>` | 从指定 Step 运行 |
| `--trace` | 输出 trace 路径 |

运行产物：

- `.adk/runs/<run_id>/trace.jsonl`
- `.adk/runs/<run_id>/summary.md`
- `.adk/runs/<run_id>/effective_run_config.json`
- `workspace/output/` 中的产物文件

### 11.9 `adk check` 规格

`adk check` 是 bundle 与 submit 前的基础门禁。

检查项：

- manifest schema。
- Prompt 变量。
- Knowledge 路径与索引声明。
- Tool registry。
- Tool imports。
- Tool enabled 配置。
- Skill 依赖图。
- MCP server schema。
- Custom Tool sandbox 声明。
- 工具鉴权引用。
- 权限模式与风险等级。
- run policy。
- artifact rules。
- TDC / Trust 配置。
- docs 展示素材。
- secret 泄露扫描。

阻断级别：

| 级别 | 说明 | 对流程影响 |
|---|---|---|
| `info` | 提示项 | 记录到报告 |
| `warning` | 质量风险 | 可进入测试并在提交时展示 |
| `blocking` | 结构、权限或安全阻断 | 阻止 bundle / submit |

### 11.10 `adk bundle` 与 `adk submit` 规格

`adk bundle` 生成本地 submission bundle，`adk submit` 上传到开发者中心。

`adk bundle` 输出：

- bundle id。
- bundle 路径。
- 文件清单。
- hash 摘要。
- 前置检查结果。
- 可提交状态。

`adk submit` 输出：

- submission id。
- bundle id。
- 项目 id。
- 审核队列状态。
- 开发者中心链接。
- 失败修复建议。

### 11.11 命令错误码体系

错误码按域划分：

| 前缀 | 域 | 示例 |
|---|---|---|
| `AUTH_` | 身份与登录 | `AUTH_LOGIN_REQUIRED` |
| `PROJECT_` | 项目绑定 | `PROJECT_NOT_LINKED` |
| `MANIFEST_` | manifest | `MANIFEST_SCHEMA_INVALID` |
| `PROMPT_` | Prompt | `PROMPT_VARIABLE_MISSING` |
| `TOOL_` | Tool / Skill / MCP | `TOOL_REGISTRY_MISMATCH` |
| `CONNECTION_` | 工具连接 | `CONNECTION_SCOPE_TOO_BROAD` |
| `PERMISSION_` | 权限 | `PERMISSION_POLICY_CONFLICT` |
| `WORKSPACE_` | Workspace | `WORKSPACE_PATH_DENIED` |
| `TEST_` | 测试 | `TEST_CASE_FAILED` |
| `ARTIFACT_` | 产物规则 | `ARTIFACT_RULE_FAILED` |
| `BUNDLE_` | Bundle | `BUNDLE_SECRET_DETECTED` |
| `SUBMISSION_` | 提交 | `SUBMISSION_UPLOAD_FAILED` |

---

## 12. Terminal TUI 界面设计

### 12.1 TUI 定位

Terminal TUI 服务于标准运行、工程命令、摘要级调试和低复杂度交互。它重点解决：

- 当前项目状态是否清楚。
- 当前运行上下文是否清楚。
- Tool / Skill 调用是否可观察。
- 权限确认是否足够明确。
- Artifact 是否能快速定位。
- 错误是否能给出下一步。

复杂可编辑计划树、多文件工作台和 artifact 富预览由 IDE Plugin 承载。

### 12.2 TUI 总体布局

Terminal TUI 采用“固定框架 + 可切换视图”的设计。固定框架由 Header、Main、Activity、Alerts、Input 五个区域组成；可切换视图包括 Run、Trace、Plan、Tools、Artifacts、Check/Test、Feedback Replay。

TUI 的默认目标是让开发者在一个终端屏幕里回答五个问题：

1. 当前运行的是哪个 Agent、哪个 profile、哪个 Workspace。
2. 当前任务执行到哪一步。
3. 当前调用了哪些 Tool / Skill / MCP。
4. 当前是否被权限、鉴权、TDC、测试或 artifact rules 阻塞。
5. 失败后下一步应该执行什么命令或修改什么配置。

```text
┌──────────────────────────────────────────────────────────────────────────────┐
│ Agent DevKit · project: market-research-agent · profile: dev                │
│ mode: standard · plan: locked · workspace: ws_dev_042 · quota: 82%          │
├──────────────────────────────────────────────────────────────────────────────┤
│ Main                                                                         │
│                                                                              │
│  User: 请基于 workspace 中的材料生成一份竞品分析报告。                      │
│                                                                              │
│  Agent: 我会先检查输入材料，然后检索必要信息，最后生成报告草稿。            │
│                                                                              │
├──────────────────────────────────────────────────────────────────────────────┤
│ Activity                                                                     │
│  ✓ Prompt rendered                  prompt=current.md        42ms           │
│  ✓ Knowledge search                 8 chunks                 180ms          │
│  ▶ Tool call: workspace_file.read   workspace/input/*        running        │
│  ○ Skill: research_report           waiting                                  │
│  ○ Artifact: report.md              pending                                  │
├──────────────────────────────────────────────────────────────────────────────┤
│ Alerts                                                                       │
│  No blocking alerts.                                                         │
├──────────────────────────────────────────────────────────────────────────────┤
│ Input                                                                        │
│  Type message or slash command.  /help  /status  /tools  /trace  /artifact  │
└──────────────────────────────────────────────────────────────────────────────┘
```

布局规则：

- Header 始终固定在顶部。
- Main 展示当前视图的核心内容。
- Activity 展示运行事件或检查事件瀑布流。
- Alerts 展示阻塞项、确认项和修复建议。
- Input 始终提供自然语言输入、slash command 和确认操作。
- 屏幕高度不足时，优先折叠 Activity 详情，保留 Header、Alerts 和 Input。

视图切换：

| 视图 | 入口 | 用途 |
|---|---|---|
| Run | 默认 / `/run` | 当前任务对话与执行摘要 |
| Trace | `/trace` | 瀑布流运行记录、事件详情、错误观察 |
| Plan | `/plan` | Plan 状态、步骤进度、阻塞原因 |
| Tools | `/tools` | Tool / Skill / MCP 可用性、权限、鉴权状态 |
| Artifacts | `/artifact` | 产物列表、路径、规则验证、打开入口 |
| Check/Test | `adk check` / `adk test` | 检查与测试报告 |
| Feedback | `/feedback` | 反馈复现、关联 trace、修复状态 |

### 12.3 Header 区

Header 始终展示：

- 当前项目。
- 当前开发者身份。
- 当前权限模式。
- 当前运行能力档位。
- 当前计划控制方式。
- 当前 Workspace。
- 当前测试额度或平台连接状态。

示例：

```text
Agent DevKit · project: market-research-agent · identity: invited-developer
capability: advanced · permission: web_research · plan: locked · workspace: ws_dev_042
```

### 12.4 Main 区

Main 区展示：

- 当前任务输入。
- Agent 回复。
- 重要澄清问题。
- 标准运行中的简要计划。
- 当前执行摘要。

Run 视图示例：

```text
Main · Run

User
  请基于 workspace/input 中的资料生成一份竞品分析报告。

Agent
  我会先检查输入材料，然后检索公开信息，最后生成 report.md。

Current Goal
  Generate competitor report with evidence, risk section and source list.

Current Output
  Drafting evidence summary... 6 sources collected, 2 pending.
```

Main 区应避免直接滚动大量 trace 原文。长内容通过 `Enter` 进入详情面板，或通过 `/trace open <event_id>` 查看。

### 12.5 Activity 区

Activity 区展示可折叠事件流：

```text
Activity
├─ ✓ Prompt rendered
│    version: current.md
│    vars: market=AI IDE, lang=zh-CN
├─ ✓ Plan created
│    steps: 4
├─ ▶ Step 2/4: collect evidence
│    tool: web_search
│    status: running
├─ ○ Step 3/4: synthesize report
└─ ○ Step 4/4: validate artifact rules
```

Activity 的事件行固定包含：

- 状态图标：`✓` 成功、`▶` 运行中、`○` 等待、`!` 需要注意、`✗` 失败、`?` 等待用户输入。
- 事件名称。
- 关键对象：Prompt、Plan、Tool、Skill、Workspace、Artifact、TDC。
- 摘要参数。
- 耗时或状态。

事件行示例：

```text
✓ Prompt rendered        prompt=current.md        vars=6       42ms
✓ Plan created           steps=4                  locked       18ms
▶ Tool call              builtin.web_search       query=AI IDE running
! Permission required    builtin.send_message     R3          waiting
✗ Artifact rule failed   report.md                no_sensitive_fields
```

折叠规则：

- 默认只展示一级摘要。
- `→` 展开当前事件。
- `←` 收起当前事件。
- `Enter` 进入详情面板。
- `Ctrl+O` 展开长输出。

### 12.6 Trace 瀑布流视图

Trace 是 TUI 中最重要的调试界面。它需要延续 V1 中“瀑布流日志”的心智：默认用一行摘要展示每个模块，允许展开查看详情，并能定位失败节点、权限节点和成本热点。

Trace 视图需要覆盖：

1. LLM Input / Prompt 渲染摘要。
2. Plan created / Plan update。
3. Reasoning Summary / Action Selection 摘要。
4. Tool / Skill / MCP 调用输入。
5. Tool 输出或 Error as Observation。
6. Knowledge Retrieval。
7. Permission / Auth / User Confirmation。
8. Workspace Operation。
9. TDC Decision。
10. Final Artifact。
11. Timing / Token / Cost Summary。

说明：TUI 中的 Reasoning Summary 是面向开发者的执行意图摘要和调试摘要，不展示模型隐藏推理链。

Trace 主界面线稿：

```text
┌──────────────────────────────────────────────────────────────────────────────┐
│ Trace · run_20260529_001 · thread th_01 · plan locked · step 2/5             │
├──────────────────────────────────────────────────────────────────────────────┤
│ Filter: all  Step: all  Status: all  Search: _                               │
├──────────────────────────────────────────────────────────────────────────────┤
│ [00] ✓ session_started        run_20260529_001                    0ms        │
│ [01] ✓ prompt_rendered        current.md vars=6 redacted=2        42ms       │
│ [02] ✓ plan_created           plan_01 steps=5 state=executing     18ms       │
│ [03] ✓ knowledge_retrieval    8 chunks from 3 sources             180ms      │
│ [04] ▶ tool_call              builtin.web_search query=AI IDE     running    │
│ [05] ○ skill_call             skill.research_report               waiting    │
│ [06] ○ artifact_generated     workspace/output/report.md          pending    │
├──────────────────────────────────────────────────────────────────────────────┤
│ Hint: ↑/↓ move  → expand  Enter details  F filter  /trace export             │
└──────────────────────────────────────────────────────────────────────────────┘
```

展开后的瀑布流示例：

```text
Trace · Waterfall

├── 🚀 Session Started
│   ├── run_id: run_20260529_001
│   ├── workspace: ws_dev_042
│   └── permission_profile: web_research
│
├── 🧩 Effective Run Config
│   ├── plan_control: locked
│   ├── capability: advanced
│   ├── trace_level: standard
│   └── policy: .adk/runs/run_20260529_001/effective_run_config.json
│
├── 🧠 Prompt Rendered
│   ├── prompt: prompts/current.md
│   ├── version: prompt@v18
│   ├── variables: 6 injected, 2 redacted
│   └── snapshot: .adk/runs/run_20260529_001/prompt.redacted.md
│
├── 🗺️ Plan Status
│   ├── plan_id: plan_01
│   ├── state: executing
│   ├── step: 2/5
│   └── current: collect_web_evidence
│
├── 📚 Knowledge Retrieval
│   ├── sources: 3
│   ├── chunks: 8
│   └── top source: knowledge/research/market_notes.md
│
├── 🛠️ Tool Calling: builtin.web_search
│   ├── inputs: {"query":"AI IDE agent store devkit","limit":5}
│   ├── capability: web.read
│   └── control: auto_allow
│
├── ⚠️ Permission Required: builtin.send_message
│   ├── capability: message.send
│   ├── risk: R3
│   ├── target: alice@example.com
│   └── state: waiting_user_confirm
│
├── 🔁 Self Correction Summary
│   └── send blocked by policy, continue drafting artifact locally
│
└── 📊 Summary
    ├── elapsed: 1.8s
    ├── prompt_tokens: 2120
    ├── completion_tokens: 340
    └── max_step: builtin.web_search 620ms
```

### 12.7 Trace 详情面板

开发者在 Trace 列表选中事件后按 `Enter` 进入详情面板。详情面板由左侧事件元数据、右侧 payload 摘要、底部修复建议组成。

Tool 调用详情：

```text
┌─ Trace Detail: tool_call · event_04 ─────────────────────────────────────────┐
│ Status: success          Duration: 620ms          Step: step_02              │
│ Callable: builtin.web_search                                                │
│ Type: builtin             Capability: web.read       Control: auto_allow     │
├──────────────────────────────────────────────────────────────────────────────┤
│ Inputs                                                                       │
│ {                                                                            │
│   "query": "AI IDE agent store devkit",                                    │
│   "limit": 5,                                                               │
│   "domains": ["official", "docs"]                                         │
│ }                                                                            │
├──────────────────────────────────────────────────────────────────────────────┤
│ Output Summary                                                               │
│ 5 search results. 3 official docs, 2 community references.                   │
├──────────────────────────────────────────────────────────────────────────────┤
│ Actions: [Copy Event] [Open Raw JSON] [Replay From Here] [Filter Same Tool]  │
└──────────────────────────────────────────────────────────────────────────────┘
```

错误观察详情：

```text
┌─ Trace Detail: error_observation · event_09 ─────────────────────────────────┐
│ Status: error            Retryable: false         Permission Related: true   │
│ Error Code: PERMISSION_DENIED                                                │
├──────────────────────────────────────────────────────────────────────────────┤
│ Message                                                                      │
│ workspace.write is not allowed for path workspace/shared/private.txt         │
├──────────────────────────────────────────────────────────────────────────────┤
│ Policy                                                                       │
│ permission_profile: web_research                                             │
│ allowed write paths: workspace/output/**                                     │
├──────────────────────────────────────────────────────────────────────────────┤
│ Fix Hint                                                                     │
│ Change output path to workspace/output/** or update permission profile.      │
│ Next: adk policy inspect web_research                                        │
└──────────────────────────────────────────────────────────────────────────────┘
```

TDC 决策详情：

```text
┌─ Trace Detail: tdc_decision · event_15 ──────────────────────────────────────┐
│ Decision: rewrite         Constraint: factual_consistency                    │
│ Artifact: workspace/output/report.md                                         │
├──────────────────────────────────────────────────────────────────────────────┤
│ Reason                                                                       │
│ Two claims reference web sources that do not support the same conclusion.    │
├──────────────────────────────────────────────────────────────────────────────┤
│ Action                                                                       │
│ Rewrite unsupported claims and require citation in Risk section.             │
└──────────────────────────────────────────────────────────────────────────────┘
```

### 12.8 Plan 状态界面

Plan 需要作为 TUI 中的一等对象展示，尤其在 `plan_control=locked` 时，开发者应能看到计划版本、执行状态、阻塞点和续跑入口。

```text
┌─ Plan · plan_01 · locked ────────────────────────────────────────────────────┐
│ Goal: Generate competitor report                                             │
│ State: executing           Progress: 2/5          Replanned: no              │
├──────────────────────────────────────────────────────────────────────────────┤
│ ✓ 1. Inspect workspace inputs                                                │
│     output: workspace/tmp/input_summary.md                                   │
│ ▶ 2. Collect web evidence                                                    │
│     tools: builtin.web_search, builtin.web_read                              │
│     permission: web.read auto_allow                                          │
│ ○ 3. Draft report                                                            │
│     skill: skill.research_report                                             │
│ ○ 4. Validate artifact rules                                                 │
│     rules: report_sections, citations, synthetic_label                       │
│ ○ 5. Summarize final deliverables                                            │
├──────────────────────────────────────────────────────────────────────────────┤
│ Actions: [Pause] [Replay From Step] [Open IDE] [Export Plan]                 │
└──────────────────────────────────────────────────────────────────────────────┘
```

Plan 被阻塞时：

```text
Plan Blocked
Step: 4 Validate artifact rules
Reason: ARTIFACT_RULE_FAILED
Failed Rule: no_sensitive_fields
Next:
  1. /artifact open report.md
  2. edit workspace/output/report.md
  3. adk test --artifact-rules
```

### 12.9 Tools / Skills 状态界面

Tools 视图用于查看当前运行可调用能力、权限状态、鉴权状态和失败原因。

```text
Tools · effective policy: web_research

✓ builtin.web_search          web.read             auto_allow      ready
✓ builtin.web_read            web.read             auto_allow      ready
✓ builtin.workspace_file      workspace.read/write path_checked    ready
✓ skill.research_report       web.read+workspace   policy_checked  ready
! mcp.github.create_issue     ticket.create        user_confirm    auth_required
✗ builtin.send_message        message.send         denied          profile_denied

Commands:
  /tools inspect mcp.github.create_issue
  adk connection bind github.default
  adk policy inspect web_research
```

工具详情：

```text
Tool Detail: mcp.github.create_issue
Type: MCP Tool
Required Capabilities: ticket.create
Permission Relevant Parameters: repo, title, labels
Auth Ref: github.default
Connection: missing
Default Control: user_confirm
Audit: full
Fix: adk connection bind github.default
```

### 12.10 Alerts 区

Alerts 区展示：

- 权限确认。
- 鉴权缺失。
- 工具连接授权。
- 越权参数。
- 测试失败。
- Artifact rules 失败。
- TDC 阻断。
- 平台连接错误。

Alerts 区的展示原则：

- 只展示需要开发者立即处理的阻塞或高风险信息。
- 每条 Alert 必须有明确对象、原因、风险和下一步。
- 多条 Alert 按阻塞程度排序：安全 / 权限 > 鉴权 > TDC > artifact rules > 测试失败 > 建议项。

Alert 示例：

```text
Alerts
✗ PERMISSION_DENIED · workspace.write
  Path workspace/shared/private.txt is outside allowed write paths.
  Fix: write to workspace/output/** or update permissions/web_research.toml.

! CONNECTION_REQUIRED · github.default
  mcp.github.create_issue requires GitHub connection.
  Next: adk connection bind github.default
```

### 12.11 Input 区

Input 区支持：

- 自然语言输入。
- slash command。
- 确认选项。
- 授权跳转。
- 中断命令。

Input 区支持的确认输入：

```text
Permission Required: send_message to alice@example.com
[1] Allow once   [2] Allow same target in this session   [3] Deny
> _
```

Input 区支持的命令建议：

```text
> /trace filter status=error
> /plan open step_04
> /artifact validate
> /tools inspect builtin.workspace_file
> /open-ide
```

### 12.12 权限确认界面

```text
┌─ Permission Required ────────────────────────────────────────────────────────┐
│ Tool: send_message                                                           │
│ Capability: message.send                                                     │
│ Target: alice@example.com                                                     │
│ Attachments: workspace/output/report.pdf                                      │
│ Risk: This sends content outside the current workspace.                       │
│                                                                              │
│ [1] Allow once    [2] Allow same target in this session    [3] Deny          │
└──────────────────────────────────────────────────────────────────────────────┘
```

确认记录进入 Trace：

- tool id。
- capability。
- 参数摘要。
- 用户选择。
- 时间。
- session id。

权限确认界面必须展示：

- 能力权限。
- 风险等级。
- 权限模式。
- 控制策略。
- 关键参数摘要。
- 作用范围。
- 允许后的持续范围。

增强线稿：

```text
┌─ Permission Required · R3 ───────────────────────────────────────────────────┐
│ Action: send_message                                                         │
│ Tool: builtin.send_message                                                   │
│ Capability: message.send                                                     │
│ Permission Profile: send_with_confirm                                        │
│ Control: user_confirm                                                        │
├──────────────────────────────────────────────────────────────────────────────┤
│ Recipients                                                                    │
│  - alice@example.com                                                          │
│ Attachments                                                                   │
│  - workspace/output/report.pdf                                                │
│ Body Summary                                                                  │
│  Sends final generated report and source summary.                             │
├──────────────────────────────────────────────────────────────────────────────┤
│ [1] Allow once  [2] Allow same recipient in this session  [3] Deny           │
└──────────────────────────────────────────────────────────────────────────────┘
```

### 12.13 工具鉴权界面

```text
┌─ Connection Required ────────────────────────────────────────────────────────┐
│ Provider: GitHub                                                             │
│ Required by: mcp.github.create_issue                                         │
│ Scope: issues:read, issues:write                                             │
│ Reason: Create and update issues for this Agent task.                        │
│                                                                              │
│ Open browser to authorize?  [Y] Yes   [N] No                                 │
└──────────────────────────────────────────────────────────────────────────────┘
```

授权完成后：

```text
Connected: GitHub
Connection: conn_github_default
Consent: bound to this Agent only
```

鉴权错误状态：

```text
Connection Error: SCOPE_MISSING
Provider: GitHub
Required Scope: issues:write
Current Scope: issues:read
Fix: re-authorize github.default with required scope.
Next: adk connection bind github.default --refresh-scope
```

### 12.14 Artifact 摘要界面

```text
Artifacts
✓ workspace/output/report.md        markdown   18.2 KB   step_04
✓ workspace/output/evidence.csv     csv         4.8 KB   step_02

Commands:
  /artifact open report.md
  /artifact validate
  /open-ide
```

Artifact 规则失败状态：

```text
Artifacts
✗ workspace/output/report.md        markdown   18.2 KB   step_04

Failed Rules
✗ no_sensitive_fields
  Found possible phone number in section "Appendix".

Next
  /artifact open report.md
  adk test --artifact-rules
```

### 12.15 Check / Test 结果界面

```text
Check Summary
✓ manifest                 ok
✓ prompt variables          ok
✓ tools registry            ok
✓ permissions               ok
✗ connector scope           failed
✓ artifact rules            ok

Error: CONNECTOR_SCOPE_TOO_BROAD
Fix: reduce Google Drive scope from drive.full_access to drive.file or drive.readonly.
Next: adk connection inspect google.drive
```

Test 结果界面：

```text
Test Summary · 12 cases

✓ prompt_render_basic              42ms
✓ skill_research_report            1.2s
✓ permission_web_research          88ms
✗ artifact_report_rules            310ms
✓ tdc_factual_consistency          520ms

Failed: artifact_report_rules
Rule: required_sections
Missing: Risks

Next:
  1. Open workspace/output/report.md
  2. Add required section "Risks"
  3. adk test --case artifact_report_rules
```

CI 模式摘要：

```text
adk test --ci --report junit

Result: failed
Passed: 11
Failed: 1
Report: .adk/reports/test-20260529.junit.xml
Markdown: .adk/reports/test-20260529.md
Exit Code: 4
```

### 12.16 快捷键

| 快捷键 | 作用 |
|---|---|
| `Tab` | 在区域间切换 |
| `↑ / ↓` | 移动选择 |
| `Enter` | 展开或进入详情 |
| `Esc` | 返回或关闭详情 |
| `Ctrl+C` | 中断当前运行，保留 Trace |
| `Ctrl+L` | 清屏但保留 Session |
| `Ctrl+O` | 展开长输出 |
| `?` | 查看快捷键 |

Trace 视图快捷键：

| 快捷键 | 作用 |
|---|---|
| `F` | 打开过滤器 |
| `/` | 搜索事件、tool id、error code |
| `R` | 从当前事件 replay |
| `C` | 复制当前事件摘要 |
| `J` | 打开原始 JSON |
| `P` | 跳转到关联 Plan Step |
| `A` | 跳转到关联 Artifact |

---

## 13. IDE Plugin 界面设计

### 13.1 IDE Plugin 定位

IDE Plugin 承载复杂计划协作和多文件、多 artifact 的开发态联调体验。

适用场景：

- 可编辑计划。
- 多轮澄清。
- 多步骤执行。
- 从指定步骤执行。
- Workspace 文件查看。
- Artifact 富预览。
- 步骤级 Trace。
- 高风险操作确认。
- 反馈复现与修复。

### 13.2 IDE 总体布局

```text
┌──────────────────────────────────────────────────────────────────────────────┐
│ DevKit IDE Plugin · market-research-agent                                    │
├───────────────┬──────────────────────────────────────┬───────────────────────┤
│ Project       │ Plan / Conversation                   │ Inspector             │
│               │                                      │                       │
│ ▾ Agent       │ Goal: Generate competitor report      │ Step: collect data    │
│   agent.toml  │                                      │ Status: running       │
│   prompts/    │ Plan                                 │ Tool: web_search      │
│   tools/      │  1. Inspect workspace input      ✓    │ Permission: web.read  │
│   tests/      │  2. Collect web evidence         ▶    │ Duration: 3.2s        │
│               │  3. Draft report                ○    │                       │
│ ▾ Workspace   │  4. Validate artifact rules      ○    │ Inputs                │
│   input/      │                                      │ { query: ... }        │
│   output/     │ User can edit steps before run.       │                       │
│               │                                      │ Output                │
│ ▾ Artifacts   │                                      │ 8 search results      │
│   report.md   │                                      │                       │
├───────────────┴──────────────────────────────────────┴───────────────────────┤
│ Timeline: prompt_rendered → plan_created → tool_call → artifact_generated     │
└──────────────────────────────────────────────────────────────────────────────┘
```

### 13.3 左侧 Project / Workspace / Artifact 树

左侧分为三组：

#### Project

- `agent.toml`
- `prompts/`
- `knowledge/`
- `tools/`
- `permissions/`
- `run_policies/`
- `tests/`
- `docs/`

#### Workspace

- 输入资料。
- 过程文件。
- 输出文件。
- 云端 Workspace 挂载状态。
- 文件版本。

#### Artifacts

- 生成产物列表。
- 产物类型。
- 产物大小。
- 关联步骤。
- artifact rules 状态。

### 13.4 中间 Plan / Conversation 区

中间区承担核心协作：

- 展示用户目标。
- 展示 Agent 澄清问题。
- 展示初始 Plan。
- 支持编辑 Plan。
- 支持增删步骤。
- 支持调整步骤顺序。
- 支持为步骤补充约束。
- 支持从指定步骤开始执行。
- 支持暂停、继续、重跑、跳过。

可编辑计划界面示例：

```text
Plan: competitor_report_plan

[✓] 1. Inspect workspace inputs
    Output: input_summary.md

[▶] 2. Collect web evidence
    Tools: web_search, web_read
    User constraints: prefer official sources

[ ] 3. Draft report
    Skill: research_report
    Output: report.md

[ ] 4. Validate artifact rules
    Rules: report_sections, citations, synthetic_label

Actions: [Add Step] [Edit Step] [Run From Here] [Replan] [Approve Plan]
```

### 13.5 右侧 Inspector

Inspector 根据当前选中对象展示详情。

选中 Step 时展示：

- step id。
- 状态。
- 输入。
- 输出。
- 使用 Tool / Skill。
- 权限决策。
- 鉴权状态。
- Trace 事件。
- 错误 Observation。
- 重跑入口。

选中 Tool 时展示：

- tool id。
- 类型。
- schema。
- 权限能力。
- 参数范围。
- auth_ref。
- 测试状态。
- 最近调用。

选中 Artifact 时展示：

- 文件预览。
- 元数据。
- 生成步骤。
- 引用来源。
- Artifact rules 检查结果。
- diff。

### 13.6 底部 Timeline / Trace 区

Timeline 展示运行事件流：

```text
prompt_rendered
→ plan_created
→ plan_edited
→ plan_approved
→ step_01_started
→ tool_call:web_search
→ permission_decision:auto_allow
→ artifact_generated:evidence.csv
→ step_02_completed
```

支持：

- 按事件类型过滤。
- 按 Step 过滤。
- 按 Tool / Skill 过滤。
- 展开 payload。
- 查看脱敏 Prompt 快照。
- 查看错误 Observation。
- 导出报告。

IDE Plugin 的 Trace 区与 Terminal TUI 使用同一套 trace event 数据，但展示层级更细。底部区域建议提供三种模式：

| 模式 | 用途 |
|---|---|
| Timeline | 线性查看事件顺序和 Step 关系 |
| Waterfall | 查看耗时、阻塞、重试和成本热点 |
| Event Detail | 查看单个事件 payload、权限决策、输入输出摘要 |

#### Timeline 模式

```text
┌─ Timeline ──────────────────────────────────────────────────────────────────┐
│ Filter: [all events ▼] [step all ▼] [status all ▼] Search: _                │
├──────────────────────────────────────────────────────────────────────────────┤
│ 10:01:20  ✓ session_started        run_20260529_001                         │
│ 10:01:20  ✓ prompt_rendered        current.md · vars=6 · redacted=2         │
│ 10:01:21  ✓ plan_created           plan_01 · 5 steps · locked               │
│ 10:01:21  ✓ step_01_started        Inspect workspace inputs                 │
│ 10:01:22  ✓ workspace_operation    read workspace/input/*                   │
│ 10:01:22  ✓ step_01_completed      input_summary.md                         │
│ 10:01:23  ▶ step_02_started        Collect web evidence                     │
│ 10:01:23  ▶ tool_call              builtin.web_search                       │
│ 10:01:24  ! permission_decision    builtin.send_message · waiting           │
└──────────────────────────────────────────────────────────────────────────────┘
```

Timeline 选中事件后，右侧 Inspector 同步展示该事件详情；选中 Step 后，中间 Plan 区同步高亮对应步骤。

#### Waterfall 模式

Waterfall 用于定位“慢在哪里、卡在哪里、贵在哪里”。

```text
┌─ Trace Waterfall · run_20260529_001 ─────────────────────────────────────────┐
│ Event                         Start        Duration      Cost      Status    │
├──────────────────────────────────────────────────────────────────────────────┤
│ prompt_rendered               +0ms         42ms          -         ✓         │
│ plan_created                  +45ms        18ms          320 tok   ✓         │
│ knowledge_retrieval           +80ms        180ms         -         ✓         │
│ builtin.web_search            +280ms       620ms         api:1     ✓         │
│ builtin.web_read              +930ms       1.2s          api:3     ✓         │
│ skill.research_report         +2.2s        4.8s          4.2k tok  ▶         │
│ artifact_rules                +7.1s        310ms         -         ✗         │
└──────────────────────────────────────────────────────────────────────────────┘
```

Waterfall 需要支持：

- 按耗时排序。
- 按 token / cost 排序。
- 展示失败事件。
- 展示等待用户确认的事件。
- 展示重试次数。
- 展示 replay 入口。

#### Event Detail 模式

Event Detail 是 IDE 中的结构化事件查看器。

```text
┌─ Event Detail: permission_decision ──────────────────────────────────────────┐
│ event_id: evt_024                    status: waiting_user_confirm            │
│ step: step_05                        tool: builtin.send_message              │
│ capability: message.send             risk: R3                                │
├───────────────────────────────┬──────────────────────────────────────────────┤
│ Parameters                    │ Policy                                       │
│ recipient: alice@example.com  │ profile: send_with_confirm                   │
│ attachment: report.pdf        │ control: user_confirm                        │
│ body_summary: final report    │ audit: full                                  │
├───────────────────────────────┴──────────────────────────────────────────────┤
│ User Decision                                                                │
│ [Allow once] [Allow same target in this session] [Deny]                      │
└──────────────────────────────────────────────────────────────────────────────┘
```

#### Prompt Render Detail

Prompt 详情需要帮助开发者定位变量、层级和脱敏问题。

```text
Prompt Render Detail

Prompt: prompts/current.md
Version: prompt@v18
Variables: 6 injected, 2 redacted

Layers
✓ Platform root policy          locked
✓ Enterprise policy             active
✓ Agent definition              current.md
✓ Skill local prompt            research_report/prompt.md
✓ User task input               run input

Actions
[Open Redacted Snapshot] [Compare With Previous Run] [Copy Variable Summary]
```

#### Knowledge Retrieval Detail

```text
Knowledge Retrieval Detail

Query: competitor positioning in AI IDE market
top_k: 8
filters: region=global, source_type=public

Hits
1. knowledge/research/market_notes.md#chunk_12     score 0.86
2. workspace/input/brief.pdf#page_3                score 0.82
3. web_read:https://example.com/report             score 0.79

Actions
[Open Source] [Copy Citation] [Filter Same Source] [Explain Missing Source]
```

#### Error Observation Detail

```text
Error Observation Detail

Error Code: ARTIFACT_RULE_FAILED
Retryable: true
Step: step_04 validate artifact rules
Artifact: workspace/output/report.md

Message
Required section "Risks" is missing.

Fix Hint
Add Risks section to report.md and run:
adk test --case artifact_report_rules
```

IDE Trace 区需要与 TUI 保持一致的关键原则：默认摘要、按需展开、敏感信息脱敏、错误给出修复路径、所有高风险权限决策可追溯。

### 13.7 权限确认面板

IDE Plugin 中的权限确认应比 TUI 更详细。

```text
Permission Review

Action: send_message
Capability: message.send
Tool: builtin.send_message
Step: step_05 Send final report

Recipients:
  - alice@example.com

Attachments:
  - workspace/output/report.pdf

Risk Summary:
  This action sends generated content outside the current workspace.

Policy:
  permission_mode: send_with_confirm
  control: user_confirm

Options:
  [Allow once] [Allow same target in this session] [Deny]
```

### 13.8 工具连接授权面板

```text
Connection Required

Provider: GitHub
Tool: mcp.github.create_issue
Required scopes:
  - issues:read
  - issues:write

Consent:
  This connection will be bound to current Agent only.

Actions:
  [Open Browser to Authorize] [Use Existing Connection] [Cancel]
```

### 13.9 Artifact 预览与规则验证

Artifact 预览支持：

- Markdown 预览。
- CSV 表格预览。
- JSON schema 校验。
- 图片预览。
- 文档摘要。
- 引用来源查看。
- artifact rules 逐项结果。
- 与上一版本 diff。

Artifact rules 面板示例：

```text
Artifact Rules: report.md

✓ file_exists
✓ markdown_valid
✓ required_sections: Executive Summary, Competitors, Risks
✓ citations_present
✓ synthetic_content_label
✗ no_sensitive_fields
    Found possible phone number in section "Appendix".
```

### 13.10 Feedback Replay 界面

Feedback Replay 用于上线后问题复现。

界面包含：

- 反馈摘要。
- 关联 Agent 版本。
- 关联 Prompt 版本。
- 脱敏输入。
- 脱敏 Trace 摘要。
- 关联 Artifact。
- 复现按钮。
- 从指定 Step 复现。
- 修复记录。
- 新版本提交入口。

线稿：

```text
┌──────────────────────────────────────────────────────────────────────────────┐
│ Feedback Replay · issue fb_20260528_001                                      │
├───────────────┬──────────────────────────────────────┬───────────────────────┤
│ Feedback      │ Reproduction                         │ Fix Notes             │
│               │                                      │                       │
│ Type: Quality │ Input: redacted_task.md               │ Prompt changed: yes   │
│ Version: 1.2  │ Trace: trace_summary.json             │ Tool changed: no      │
│ Prompt: v18   │                                      │ Tests added: 2        │
│               │ [Replay All] [Replay From Step 3]     │                       │
│ Error:        │                                      │ [Submit Update]       │
│ Missing cite  │ Step 3 failed artifact rule           │                       │
└───────────────┴──────────────────────────────────────┴───────────────────────┘
```

---

## 14. 身份与权限层级

| 身份 | 定义 | DevKit 能力 |
|---|---|---|
| 内部开发者 | 平台团队成员 | 内部项目、官方 Agent、企业交付、较高日志权限 |
| 受邀内测开发者 | 早期合作方 | 创建项目、提交审核、使用受控工具、查看项目反馈 |
| 社区开发者 | 后续开放用户 | 创建和维护 Agent，高风险能力按审核开放 |
| 官方账户 | 官方 Agent 维护身份 | 官方展示、官方审计链、官方维护权限 |

身份影响：

- 项目可见性。
- submission 权限。
- Workspace 权限。
- Tool / Skill 能力范围。
- MCP 可用范围。
- 工具鉴权范围。
- 测试额度。
- Trace 可见范围。
- Feedback Bundle 可见范围。
- 官方身份审计链。

### 14.1 身份对象

DevKit 至少处理四类身份对象：

| 对象 | 说明 | 关键字段 |
|---|---|---|
| User Identity | 登录用户 | user id、email、org、role |
| Developer Profile | 开发者资料 | developer id、display name、verification status |
| Project Membership | 项目成员关系 | project id、role、permissions |
| Agent Ownership | Agent 归属 | agent id、owner、maintainers、official flag |

身份信息来源于开发者中心，CLI 与 IDE Plugin 只缓存必要摘要。

### 14.2 项目角色

| 角色 | 主要能力 |
|---|---|
| Owner | 管理项目、成员、提交、敏感配置和官方资料 |
| Maintainer | 修改 Agent Package、运行测试、提交版本、处理反馈 |
| Developer | 开发、调试、运行、本地测试 |
| Reviewer | 查看配置、测试报告、Trace 摘要和审核意见 |
| Viewer | 查看项目资料与只读报告 |

角色影响：

- 是否可创建 submission。
- 是否可绑定工具连接。
- 是否可查看反馈复现包。
- 是否可访问脱敏 Trace。
- 是否可修改权限模式。
- 是否可管理 Workspace。

### 14.3 Scope 模型

CLI 登录后获取面向开发态的 scope。Scope 建议包括：

| Scope | 说明 |
|---|---|
| `project.read` | 读取项目与 Agent 摘要 |
| `project.write` | 修改项目开发配置 |
| `agent.run` | 启动开发态运行 |
| `agent.test` | 执行开发态测试 |
| `agent.submit` | 提交 submission bundle |
| `workspace.read` | 读取授权 Workspace |
| `workspace.write` | 写入授权 Workspace |
| `connection.read` | 查看工具连接摘要 |
| `connection.bind` | 绑定工具连接到 Agent |
| `feedback.read` | 拉取反馈摘要 |
| `trace.read` | 查看允许范围内的 Trace 摘要 |

Scope 检查发生在：

- CLI 命令入口。
- IDE Plugin 操作入口。
- 开发者中心 API。
- Workspace API。
- connection broker。
- submission API。

### 14.4 本地凭据与缓存

本地只保存开发态必要凭据：

- CLI access token。
- refresh token 的安全存储引用。
- 当前 profile。
- 当前 project link。
- 最近 workspace 摘要。
- connection 引用摘要。

存储建议：

- macOS 使用 Keychain。
- Windows 使用 Credential Manager。
- Linux 使用 Secret Service 或加密文件兜底。
- `.adk/` 中只保存非敏感摘要。

### 14.5 审计要求

以下事件进入审计：

- 登录与登出。
- project link。
- 权限模式变更。
- 工具连接绑定与解绑。
- 高风险工具调用确认。
- Workspace 删除、导出、恢复。
- bundle 生成。
- submit。
- feedback bundle 拉取。
- trace 导出。

审计事件字段：

- actor。
- project id。
- agent id。
- action。
- resource。
- result。
- timestamp。
- client。
- request id。
- risk level。

---

## 15. 一期范围

### 15.1 一期交付能力

1. 标准 Agent Package 项目模板。
2. 开发者中心登录与项目绑定。
3. CLI 授权、身份、scope、额度查看。
4. Prompt 当前版本与版本管理。
5. Knowledge 配置。
6. `tools/registry.toml`。
7. `tools/imports/`。
8. `tools/enabled/`。
9. `tools/builtin/`。
10. `tools/mcp/`。
11. `tools/custom/`。
12. `tools/skills/`。
13. `tools/auth/`。
14. 工具连接与鉴权模型。
15. 权限矩阵与权限模式。
16. `effective_policy`。
17. `basic / advanced` 运行能力档位。
18. `plan_control = none | locked | editable`。
19. 标准运行。
20. 可编辑计划运行。
21. Workspace 挂载与版本查看。
22. Artifact 记录。
23. `tests/cases/`。
24. `tests/fixtures/`。
25. `tests/artifact_rules/`。
26. `tests/permission_cases/`。
27. `tests/tdc_cases/`。
28. `adk check`。
29. `adk test`。
30. Trace。
31. Feedback replay。
32. Submission bundle。
33. Submit 与审核状态。
34. Terminal TUI。
35. IDE Plugin 可编辑计划界面。
36. 区域、合规、合成内容标识和展示素材检查。
37. 身份分层与能力边界。

### 15.2 一期验收标准

一期验收以开发者从零创建、调试、测试、打包、提交一个 Agent Package 为主链路。

验收标准：

| 模块 | 验收点 |
|---|---|
| 项目初始化 | `adk init` 生成标准结构，能通过基础 schema 检查 |
| 平台登录 | `adk login`、`adk project link` 能完成开发者中心绑定 |
| Prompt | 当前 Prompt 可渲染、可变量注入、可版本记录 |
| Knowledge | 本地知识文件可声明、可索引、可在 Trace 中看到命中摘要 |
| Tool | Builtin / MCP / Custom / Skill 可注册、可启用、可测试 |
| Skill | Skill 位于 `tools/skills/`，具备输入输出 schema、依赖和测试 |
| 鉴权 | connection / auth_ref 能完成声明、绑定、错误提示和审计 |
| 权限 | 能合成 `effective_policy`，高风险动作可确认、可记录 |
| 运行 | 标准运行与可编辑计划运行都能生成 Trace 和 Artifact |
| Workspace | 可挂载、可读取、可写入授权范围、可查看版本摘要 |
| 测试 | `adk check`、`adk test`、artifact rules、permission cases 可运行 |
| Trace | 能定位 Prompt、Tool、权限、Artifact、TDC 关键事件 |
| Feedback | 可拉取摘要级反馈并进行本地 replay |
| Bundle | `adk bundle` 输出完整 submission bundle 和 hash 摘要 |
| Submit | `adk submit` 上传 bundle 并返回审核状态 |
| TUI | 支持主链路命令、运行观察、权限确认、错误修复提示 |
| IDE Plugin | 支持 Plan 编辑、Workspace 浏览、Artifact 预览、Trace 详情 |

### 15.3 一期产品边界

一期聚焦开发者高频主链路：

- Agent Package 标准化。
- Tool / Skill / MCP 纳入统一能力配置层。
- 权限治理前置到开发态。
- Workspace 与 Artifact 进入可观测运行链路。
- TUI 承载轻量运行与命令反馈。
- IDE Plugin 承载复杂计划协作和多文件联调。
- submission bundle 成为本地到平台审核的标准交付物。

### 15.4 一期关键数据对象

| 对象 | 来源 | 存储位置 | 用途 |
|---|---|---|---|
| Agent Manifest | 开发者工程 | `agent.toml` | 描述 Agent 元数据与能力入口 |
| Agent Lock | DevKit 生成 | `agent.lock` | 锁定版本、hash、依赖和 schema |
| Tool Registry | 开发者维护 | `tools/registry.toml` | 管理 Tool / Skill 可调用清单 |
| Effective Policy | DevKit 生成 | `.adk/build/effective_policy.json` | 运行时权限强制执行 |
| Effective Run Config | DevKit 生成 | `.adk/runs/<run_id>/effective_run_config.json` | 记录运行配置快照 |
| Trace | DevKit 生成 | `.adk/runs/<run_id>/trace.jsonl` | 调试、复盘、审核辅助 |
| Artifact | Agent 生成 | `workspace/output/` | 任务交付产物 |
| Test Report | DevKit 生成 | `.adk/reports/` | 本地质量与治理门禁 |
| Submission Bundle | DevKit 生成 | `.adk/bundle/<bundle_id>/` | 提交到平台审核 |
| Feedback Bundle | 平台下发 | `.adk/feedback/` | 复现和维护上线问题 |

### 15.5 一期里程碑

建议拆为四个交付批次：

| 批次 | 目标 | 主要交付 |
|---|---|---|
| M1 工程与主链路 | 打通 init / run / check | 项目模板、manifest、Prompt、基础 TUI |
| M2 能力配置层 | 打通 Tool / Skill / 权限 / 鉴权 | registry、imports、enabled、auth、effective_policy |
| M3 测试与可观测 | 打通 test / trace / artifact rules | 测试体系、Trace、Feedback replay 初版 |
| M4 提交与 IDE | 打通 bundle / submit / IDE 复杂协作 | submission bundle、审核状态、IDE Plan 与 Inspector |

### 15.6 文档交付物

一期需要同步产出：

- Agent Package 规范。
- `agent.toml` schema。
- `tools/registry.toml` schema。
- Tool / Skill 开发指南。
- MCP 接入指南。
- 工具连接与鉴权指南。
- 权限模式指南。
- Workspace 使用指南。
- 测试与 artifact rules 指南。
- TUI 使用指南。
- IDE Plugin 使用指南。
- Bundle / Submit 指南。
- 错误码手册。
