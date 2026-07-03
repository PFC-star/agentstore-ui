# DevKit 产品设计文档总纲 V2

版本：V2.1
状态：与《devkit 产品交互设计 v0.4》对齐版
定位：本文是 **产品心智与能力语义** 的上位文档，定义 DevKit 是什么、Agent Package 的能力模型、权限治理语义、运行与测试语义。**具体终端交互、命令行为、界面线稿、键位与流程演示，以《devkit 产品交互设计》为唯一规范**，本文不重复界面级细节，只在需要时指向它。

> 命名与文件布局对齐交互设计：CLI 为 `trismind`（交互态提示符 `devkit ▸`），工程入口为 `agent.yaml`，本地状态目录为 `.trismind/`。

---

## 1. 总览

### 1.1 文档定位与分工

| 文档 | 定位 | 负责 |
|---|---|---|
| **本文（总纲 V2）** | 产品心智 + 能力语义 | 产品定义、设计原则、Agent Package 能力模型、Prompt/Knowledge/Tool/Skill/MCP/鉴权/权限/运行/TDC 语义、Trace 语义、一期范围 |
| **《devkit 产品交互设计》** | 交互全规范 | 终端心智模型、模式系统、命令体系与补全、Waterfall、批准操作、Plan 审阅、测试/提交/审核交互、错误模板、键位、端到端旅程 |

出现冲突时：**心智与能力语义以本文为准；交互、命令、文件名、目录布局以交互设计为准**。

### 1.2 上位约束

本文以最新整体 PDR（PRD2）为上位产品约束。DevKit 的定位、边界、开发者闭环、审核提交和平台可信构建关系，服从整体 PDR。

工具权限、能力权限、权限模式、builtin tool 边界和用户确认策略，服从工具权限矩阵设计。

### 1.3 一期边界（与交互设计一致）

一期是**单开发者**的本地工程工具链，纯终端 TUI。明确**不做**：

- 不做多人协作、项目成员角色与身份分层。
- 不做上线后 feedback replay / 反馈复现闭环（上线后的问题处理通过 `/review` 反馈 + 重新 `/submit` 迭代完成）。
- 不做独立 `check` / `bundle` 命令；其能力并入 `/submit` 的预检与上传。
- 不做 AI 辅助开发（DevKit 不替开发者写 agent.yaml / skill / tool / prompt；只提供骨架模板、运行、测试、提交、Trace、MCP 等工具能力）。
- 不做 IDE 集成或 IDE 辅助功能。所有交互在终端 TUI 内完成，文件编辑使用 `$EDITOR`（vim/nano等）。

### 1.4 全文章节结构

| 章节 | 内容 |
|---|---|
| 1. 总览 | 文档定位分工、上位约束、一期边界、核心对象 |
| 2. 产品定义 | 产品角色、用户对象、目标、设计原则 |
| 3. 平台协同 | DevKit、开发者中心、平台 pipeline 的分工 |
| 4. 开发者工作流 | 登录、初始化、配置、运行、测试、提交、迭代路径 |
| 5. Agent Package 工程结构 | 工程目录、`agent.yaml`、`.trismind/`、能力载体 |
| 6. Agent 能力配置层 | Prompt、Knowledge、Tool、Skill、MCP、鉴权、权限、运行、TDC 语义 |
| 7. 运行与计划机制 | 标准运行、`plan_control` 三档、续跑、运行配置合成 |
| 8. 测试与质量体系 | 测试用例、产物规则、权限/TDC 约束归属、Error as Observation |
| 9. Trace 语义 | 运行记录的事件、落盘与脱敏（不含 feedback replay） |
| 10. 提交与平台审核 | `/submit` 预检与上传、平台可信构建（不含独立 bundle/check） |
| 11. 命令地图 | 命令分层概览（详规见交互设计） |
| 12. 终端与 IDE 承载 | 终端为主、可编辑 plan 轻量 IDE 辅助（界面细节见交互设计） |
| 13. 本地凭据与单开发者身份 | 登录态、本地凭据存储（不含多角色/scope 矩阵） |
| 14. 一期范围 | 交付能力汇总、验收标准、里程碑 |

### 1.5 核心对象关系

```text
Developer
  → Agent Package（agent.yaml）
  → Prompt / Knowledge / Tools / Skills / MCP / Permissions / Tests
  → Dev Run Session（可恢复）
  → Workspace（运行产物目录，append / write）
  → Trace
  → Submission（/submit 预检 + 上传）
  → Platform Build / Review / Sign / 平台发布
```

### 1.6 Agent Package 内部能力关系

```text
Agent Package
├── Prompt（prompts/）
├── Knowledge（knowledge/）
├── Tools（tools/，含 builtin 引用 / MCP / custom）
├── Skills（skills/）
├── 工具鉴权与连接（.trismind/mcp.yaml + OS keychain）
├── 权限策略（.trismind/policy.yaml → effective_policy）
├── 运行策略与 plan_control（.trismind/config.toml）
├── TDC 约束（.trismind/tdc.yaml）
└── Tests（test/cases/）
```

---

## 2. 产品定义

### 2.1 一句话定义

DevKit 一期是一套面向 Agent 开发者的**单人本地工程化开发与提交工具链**，用于完成 Agent Package 的初始化、配置、运行验证、测试、提交审核和按反馈迭代。

### 2.2 用户对象

| 用户类型 | 使用 DevKit 的目的 |
|---|---|
| 内部开发者 | 开发官方 Agent、平台样板 Agent |
| 受邀内测开发者 | 创建、调试、提交和迭代自己的 Agent |
| 社区开发者 | 后续开放阶段开发和提交 Agent |

> 一期不区分项目内多角色；每个开发者以自己的开发者中心账户独立工作。

### 2.3 核心目标

1. 标准化 Agent Package 初始化与工程骨架。
2. 标准化 Prompt、Knowledge、Tool、Skill、MCP、权限和运行能力配置。
3. 标准化 Agent Core 兼容运行与调试。
4. 标准化工具权限、连接鉴权、Workspace 和 TDC 治理表达。
5. 标准化测试用例、产物规则和回归验证。
6. 标准化提交与审核迭代。

### 2.4 设计原则

#### 2.4.1 工程化优先

让 Agent 开发具备软件工程属性：可初始化、可配置、可运行、可测试、可复现、可提交、可迭代。

#### 2.4.2 配置优先 + 手动编辑

Prompt、Knowledge、Tool、Skill、MCP、权限、运行能力、TDC、测试都通过清晰的 `agent.yaml` / `*.yaml` 配置表达。所有内容由开发者通过 `/edit`（`$EDITOR` 或外部 IDE）手动编辑，DevKit 只生成骨架模板。

#### 2.4.3 治理前置

权限、Workspace、工具鉴权、TDC 和红线约束，从开发态开始生效，并贯穿运行、测试、提交全流程。高风险动作在运行时通过 approval 拦截（详见交互设计的批准操作章节）。

#### 2.4.4 平台可信构建优先

DevKit 本地 `/submit` 打包并上传 submission；正式 Agent Asset 由平台 pipeline 在可信环境中重新构建、扫描、审核、签名和发布。

#### 2.4.5 终端优先、轻量 IDE 辅助

交互以终端 REPL 为主（学 Claude Code / Codex / Vim 心智）。仅 `plan_control = editable` 提供类 Kiro 的轻量计划编辑辅助。

---

## 3. 平台协同

### 3.1 产品面分工

| 产品面 | 主要职责 |
|---|---|
| 开发者中心 SaaS | 开发者身份、登录授权、submission、审核状态 |
| DevKit（trismind CLI / TUI） | 初始化、配置、运行、测试、提交、Trace、MCP 管理 |
| 云端 Agent Core | 提供与线上一致的 Agent 运行能力 |
| 平台构建与发布 pipeline | 重新构建、扫描、审核、签名、生成正式 Agent Asset |
| 内部治理平台 | 审核、合规、风控、下架与平台审计 |

### 3.2 DevKit 与开发者中心 SaaS

开发者中心提供：开发者身份、CLI 授权、submission 入口与审核状态。DevKit 通过 `/login` 获得登录态上下文（在线/离线判定见交互设计）。

### 3.3 DevKit 与平台 pipeline

DevKit 本地负责：组织源码与配置、运行 `/test` 与 `/submit` 预检、打包并上传 submission。

平台 pipeline 负责：重新构建、重新解析 schema、依赖检查、安全扫描、审核工具/权限/MCP/Skill/Knowledge/展示素材、签名、生成正式 Agent Asset、上架或部署。

---

## 4. 开发者工作流

### 4.1 主流程

```text
login
→ new / open（创建或打开项目）
→ edit（手写 agent.yaml / skill / tool / prompt）
→ doctor（环境自检）
→ run（运行验证，多轮 prompt）
→ test（用例与回归）
→ submit（预检 + 上传审核）
→ review（审核状态与反馈）
→ edit + submit --bump（按反馈迭代）
```

### 4.2 流程说明

| 阶段 | 主要命令 | 产出 |
|---|---|---|
| 登录 | `/login`、`/logout` | 开发者身份、在线态 |
| 项目入口 | `/new`、`/open` | 标准 Agent Package 工程 |
| 配置 | `/edit`、`/skill new`、`/tool new`、`/prompt new` | 可运行 Agent Package |
| 自检 | `/doctor` | 环境与配置问题报告 |
| 运行 | `/run` | 开发态 Session、Workspace、Trace、Artifact |
| 测试 | `/test`、`/test new`、`/test --failed` | 测试报告 |
| 提交 | `/submit`、`/submit --bump` | submission、审核记录 |
| 迭代 | `/review`、`/edit`、`/submit --bump patch` | 反馈处理、新版本 |

详细命令行为、参数与交互见交互设计。

### 4.3 初始化

`/new` 生成标准工程骨架（Minimal / Full / Template 三种初始化方式见交互设计）。`/skill new`、`/tool new`、`/prompt new` 用内置模板生成骨架文件（不调用模型），开发者随后 `/edit` 填写业务逻辑。

### 4.4 配置对象

Prompt、Knowledge、Builtin Tool 引用、MCP 声明、Custom Tool、Skill、工具鉴权、权限策略、运行策略、`plan_control`、TDC 约束、测试用例、展示素材、区域与合规字段。

### 4.5 运行

运行时选择：Session、Workspace（append / write）、`plan_control` 档位、输入任务。运行产出：Session、Plan / Step（按档位）、Tool / Skill / MCP 调用记录、Workspace 文件变化、Artifact、Trace、Summary。

---

## 5. Agent Package 工程结构

### 5.1 推荐目录结构（对齐交互设计）

```text
my-agent/
├── agent.yaml                  # 工程入口 Manifest：元数据、inputs/outputs、skills/tools/prompts 索引
├── prompts/                    # 当前生效 Prompt 文件
│   ├── system.md
│   └── user.md
├── knowledge/                  # 内置知识文件或挂载声明
├── skills/                     # Skill 定义，每个 skill 一个子目录
│   └── <name>/
│       ├── <name>.skill.yaml   # Skill 配置：io schema、tools allowlist、权限、产物校验
│       └── <name>.md           # Skill 局部 Prompt / SOP 文档
├── tools/                      # 工具定义
│   └── <name>.tool.yaml        # 单个工具：kind(http/custom)、schema、network、auth 引用
├── test/                       # 测试资产
│   ├── cases/                  # 任务级用例（<name>.test.yaml）
│   ├── fixtures/               # 多用例共用输入（可选）
│   └── reports/                # 本地报告（可选，gitignored）
├── workspace/                  # 运行产物目录（按 run / 版本）
│   ├── input/
│   └── output/
└── .trismind/                  # DevKit 本地状态与项目级治理配置
    ├── config.toml             # 项目配置：run.plan_control 默认值等
    ├── policy.yaml             # 项目级权限策略（default deny + per-tool allow）
    ├── tdc.yaml                # TDC 约束：DoD / 角色 / 事实一致性 / 红线
    ├── mcp.yaml                # MCP server 声明与 export allowlist
    ├── .env                    # 项目级密钥（gitignored）
    └── runs/<run_id>/          # 每次运行的 trace、effective_run_config、plan.yaml 快照
```

> 与早期草案相比，本版采用交互设计的**扁平布局**：不再使用 `tools/{imports,enabled,builtin,custom,auth}/`、`permissions/`、`run_policies/` 等多级目录；工具引用与启用收敛到 `agent.yaml` 的 `tools:` 段，权限收敛到 `.trismind/policy.yaml`，鉴权收敛到 `.trismind/mcp.yaml` + OS keychain。能力**概念**（builtin / mcp / custom / skill / auth / 可调用注册表）保持不变，仅承载文件位置变化。

### 5.2 工程入口 `agent.yaml`

`agent.yaml` 记录全局元数据、输入输出契约与模块索引，至少包含：

- `name` / `version` / `description`（version 用于 `/submit --bump`）。
- `inputs:` / `outputs:`：Agent 的输入契约与产物声明（产物声明同时承担 artifact rules，见第 8 章）。
- `skills:` / `tools:` / `prompts:`：启用的能力索引。
- 可选 `examples:`：使用示例（提交审核时建议补充）。

示例：

```yaml
name: market-research-agent
version: 0.1.0
description: 输入行业与关键词，产出竞品对照表

inputs:
  industry: { type: string, required: true }
  keywords: { type: array, items: string, required: true }

outputs:
  table: { type: file, path: comparison-table.md }

skills: [research_planner, table_composer]
tools: [web_search, url_fetcher]
prompts: { system: prompts/system.md, user: prompts/user.md }
```

### 5.3 `.trismind/` 项目状态与治理配置

| 文件 | 作用 |
|---|---|
| `config.toml` | 项目配置，含 `[run] plan_control` 默认值 |
| `policy.yaml` | 项目级权限策略：网络/工具/Workspace 的 default deny + 显式 allow |
| `tdc.yaml` | TDC 约束：DoD、角色一致性、事实一致性、红线语义 |
| `mcp.yaml` | MCP server 声明、export allowlist、鉴权引用 |
| `runs/<run_id>/` | trace.jsonl、effective_run_config、plan.yaml（editable 档）等运行快照 |

---

## 6. Agent 能力配置层

本章统一描述 Agent Package 内的能力配置语义。Prompt、Knowledge、Tools、Skills、MCP、工具鉴权、权限和运行能力共同决定 Agent 可以做什么、如何做、在什么边界内做。

### 6.1 Prompt 语义

#### 6.1.1 Prompt 文件

当前生效 Prompt 放在 `prompts/`（如 `system.md` / `user.md`）。一期面向运行时只暴露当前生效版本；版本对比与回滚由开发者借助 git / 外部工具完成，DevKit 不内置 Prompt 版本库。

#### 6.1.2 Prompt Stack（合成层级）

| 层级 | 提供方 | 作用范围 | 主要作用 | 约束 |
|---|---|---|---|---|
| 平台根系统提示词 | 平台 | 全平台 | 安全底线、合规红线 | 不可被覆盖 |
| 企业治理提示词 | 企业 / 组织 | 企业空间 Agent | 企业制度、数据边界 | 不可突破平台根约束 |
| 开发者 Agent 定义提示词 | 开发者 | 当前 Agent | 角色、能力边界、默认工作方式 | 不能授予工具权限 |
| Tool / Skill 局部提示词 | 开发者 | 当前 Tool / Skill 调用 | SOP、工具使用规范、局部业务规则 | 仅当前调用范围内生效 |
| 用户全局偏好 | 用户 | 用户所有 Agent | 语言、格式、详细程度 | 不能突破治理与权限边界 |
| 用户 Agent 级定制 | 用户 | 某个 Agent | 针对该 Agent 的持久定制 | 不能改变工具能力 |
| 本次用户任务输入 | 用户 | 当前 Session | 本次目标、附件说明 | 不能突破上层安全约束 |

合成规则：

1. 安全和合规约束向上锁定，平台/企业层禁止项不可被下层覆盖。
2. 能力声明由开发者定义，授权由权限策略和 `effective_policy` 决定。
3. 用户层只表达偏好和任务目标，不授予工具权限。
4. Tool / Skill 局部规则在当前调用范围内优先于通用 Agent 规则。
5. 本次任务输入可覆盖长期偏好中的可变表达要求，但不能改变治理边界。

> Prompt 渲染的层级、变量注入、脱敏的可视化在交互设计的 `prompt_rendered` OP 中展示。

### 6.2 Knowledge 语义

Knowledge 是受控知识输入模块，需说明哪些资料可被检索、哪些可进入最终交付、哪些只能作为证据来源。

知识来源类型：项目内知识（`knowledge/`）、Workspace 资料（`workspace/input/`）、企业知识（受企业策略控制）、外部受控检索服务（需声明区域、合规和引用策略）。

检索配置要点：`top_k`、`filters`、`rerank`、`citation_format`、进入最终交付的释放策略、Trace 记录级别。

可观测性：命中来源、chunk 列表、过滤原因、未命中原因、引用进入产物的位置（见交互设计 `knowledge_retrieval` OP）。

### 6.3 Tool 与 Skill 语义

#### 6.3.1 工具类型

| 类型 | 说明 | 位置 |
|---|---|---|
| Builtin Tool | 平台内置原子工具 | 在 `agent.yaml` 的 `tools:` 中引用 |
| MCP Tool | MCP server 暴露的工具 | `.trismind/mcp.yaml` 声明 + export allowlist |
| Custom Tool | 开发者自定义工具 | `tools/<name>.tool.yaml`（kind=custom） |
| Skill | 面向任务流程的复合能力 | `skills/<name>/` |

#### 6.3.2 可调用注册表（概念）

DevKit 在 build 时基于 `agent.yaml`、各 `*.tool.yaml`、`skills/`、`.trismind/mcp.yaml`、`.trismind/policy.yaml` 生成一份**统一可调用注册表**与 `effective_policy`，供运行时使用。注册表条目至少含：callable id、类型（builtin/mcp/custom/skill）、名称与描述、输入/输出 schema、错误结构、required capabilities、permission relevant parameters、auth 引用、沙箱策略、审计等级。

注册表是构建产物（运行时以它为准），开发者不直接手写；开发者维护的是 `agent.yaml` 的 `tools:`/`skills:` 与各能力的 `*.yaml`。

#### 6.3.3 Builtin Tool

P0 builtin tools 及边界：

| builtin tool | 作用 | 边界 | 映射能力 |
|---|---|---|---|
| `web_search` | 搜索公开信息源 | 只返回候选，不读完整正文、不提交表单 | `web.read` |
| `web_read` | 读取 URL / 只读 HTTP | 只读，不创建/修改/发送/支付 | `web.read` |
| `text_search` | 授权文件范围内文本搜索 | 只读授权 Workspace 路径，不联网、不写 | `workspace.read` |
| `workspace_file` | Workspace 内文件读写 | 只访问授权 Workspace | `workspace.read/write/delete` |
| `knowledge_search` | 检索已挂载知识库 | 不联网、不读任意本地文件 | `knowledge.read` |
| `ask_user` | 向用户询问补充信息 | 只补充信息，不代表授权 | `user.ask` |
| `confirm_action` | 请求用户确认具体动作 | 不执行业务动作，只产生确认结果 | `user.confirm` |
| `sandbox_execute` | 沙箱执行代码或命令 | 默认只访问 Workspace、默认禁网 | `sandbox.execute` |
| `send_message` | 发邮件/IM/短信/通知 | 聚焦消息发送 | `message.send` / `user.confirm` |

Builtin Tool 的 schema、能力映射、参数范围、沙箱策略、确认策略、审计策略由平台定义；开发者只引用，不修改其权限映射与边界。

#### 6.3.4 MCP Tool

MCP server 在 `.trismind/mcp.yaml` 声明：server id、transport（stdio/http/sse）、command 或 endpoint、export 的 tool allowlist、schema 映射、能力权限、参数范围、鉴权引用、来源/版本/hash、环境变量白名单、stdout/stderr 脱敏策略。

MCP server 暴露的 tool **必须显式进入 export / allowlist**，不能默认全量开放。MCP server 不应直接获得平台上游 token、用户登录 token 或第三方 access token，应通过平台批准的连接引用获取受限调用能力（Token Passthrough 约束）。

MCP 的添加、鉴权、测试交互见交互设计的 MCP 章节与导入流程。

#### 6.3.5 Custom Tool

`tools/<name>.tool.yaml` 声明：tool id、描述、kind（http/custom）、输入/输出 schema、错误结构、代码入口（custom）或 endpoint（http）、能力权限、参数边界、`network`（allowed_hosts / methods）、鉴权引用、审计字段。建议采用**代码即 schema**：从类型注解与文档生成工具 schema。

#### 6.3.6 Skill

`skills/<name>/` 包含 `<name>.skill.yaml` 与 `<name>.md`（局部 Prompt / SOP）。Skill 封装：任务目标、SOP、局部 Prompt、输入输出 schema、可调用工具 allowlist、知识依赖、Workspace 使用要求、产物校验规则、权限需求、错误语义、前置条件。

Skill 可调用 Builtin / MCP / Custom Tool 及其他 Skill；可调用范围由 `*.skill.yaml` 的 allowlist、`.trismind/policy.yaml` 与 `effective_policy` 共同决定。

> `*.skill.yaml` 与 `*.tool.yaml` 的骨架字段实样见交互设计的 skill 模板 / 工具开发章节。

### 6.4 工具连接与鉴权语义

工具连接与鉴权是 MCP / Custom Tool / Skill 间接调用第三方服务时的统一授权机制。

| 对象 | 含义 |
|---|---|
| Provider | 第三方服务类型（GitHub、Google、Slack…） |
| Connection | 某账号完成的一次授权连接 |
| Auth Ref | 工具使用连接的引用 |
| Consent Binding | 某 Agent 使用某连接的授权绑定（一期默认 per-agent 绑定） |
| Auth Policy | scope、audience、expiry、撤销、风险动作 |

鉴权流程：用户/开发者 consent → 平台 Connection Broker → Token Vault → Tool Auth Adapter → Tool 调用 → Trace / 审计 / 撤销。

鉴权能力：OAuth 2.0 Authorization Code + PKCE、Device Flow、Scope 最小化、增量授权、Resource/Audience 绑定、per-agent consent、Token Vault、Refresh、Revocation、Expiry、结构化鉴权错误。

结构化鉴权错误：`CONSENT_REQUIRED`、`AUTH_EXPIRED`、`SCOPE_MISSING`、`CONNECTION_REVOKED`、`AUDIENCE_MISMATCH`、`PROVIDER_UNAVAILABLE`、`CONNECTOR_POLICY_DENIED`。

本地 token 用 OS keychain（macOS Keychain / Windows Credential Manager / Linux Secret Service，不可用则降级 0600 加密文件）；token 不打印到终端、不进入 Trace。鉴权交互（`/mcp auth`、浏览器回调、scope 错误修复）见交互设计。

### 6.5 权限语义

#### 6.5.1 权限治理链路

```text
能力权限 → 工具权限定义 → 权限策略(policy.yaml) → effective_policy → 运行时强制校验
```

#### 6.5.2 能力权限

| 分类 | 能力权限 | 含义 |
|---|---|---|
| Agent 行为类 | `agent.plan` / `agent.ask` | 生成计划 / 主动澄清 |
| 资源访问类 | `workspace.read/write/delete` | 读写删授权 Workspace 文件 |
| 资源访问类 | `web.read` | 搜索或读取外部公开信息 |
| 资源访问类 | `knowledge.read` | 检索已挂载知识库 |
| 用户交互类 | `user.ask` / `user.confirm` | 提问 / 触发确认 |
| 执行类 | `sandbox.execute` | 受控沙箱执行 |
| 外发与发布类 | `message.send` / `content.publish` | 发消息 / 发布内容 |
| 外部业务变更类 | `external.create/update/delete` | 创建/修改/删除外部业务对象 |
| 工单与任务类 | `ticket.create/update/close` | 工单/Issue/任务 |
| 订单与支付类 | `order.create/update/cancel`、`payment.pay/refund/subscribe` | 订单与支付 |
| 数据与身份类 | `data.export/import`、`secret.use`、`identity.act_as_user` | 数据进出、凭据使用、代用户身份 |

能力权限可组合，但同一语义维度内应避免重叠（如发邮件用 `message.send`，不再叠加 `content.publish`）。

#### 6.5.3 控制策略

| 控制策略 | 含义 | 适用场景 |
|---|---|---|
| `auto_permissions` | 在 `effective_policy` 内自动放行 | 低风险只读、受限写入、测试 mock |
| `user_confirm` | 执行前向用户展示动作/参数/风险，等待批准（approval） | 外发、写入、覆盖、业务对象变更 |
| `deny` | 当前策略下拒绝调用 | 支付、删除、越权路径、未授权连接 |

> 交互设计用 `approval_required` / `external_write` 等策略词描述同一机制：凡命中需用户确认的规则，等价于本文的 `user_confirm`，在运行时以 approval 拦截呈现。批准的作用域（本次 / 同目标会话内 / 同工具会话内）见交互设计的批准操作章节。

`user_confirm` 至少展示：工具名、能力权限、关键参数、作用范围、风险说明、批准选项（本次允许 / 同类允许 / 拒绝）。

#### 6.5.4 权限策略与权限模式

一期权限以 `.trismind/policy.yaml` 表达：项目级 `default: deny` + per-tool / per-capability 的显式 allow（含 Workspace 读写路径、外部域名 allowed_hosts）。可选择性预置若干命名权限模式（如 `web_research` / `file_output` / `send_with_confirm` / `strict`）作为常用组合模板，但运行时一律以合成出的 `effective_policy` 为准。

示例：

```yaml
# .trismind/policy.yaml
network:
  default: deny
  rules:
    - tool: web_search
      allow: ["api.bing.microsoft.com", "www.googleapis.com"]
      methods: [GET]
workspace:
  read_paths:  ["workspace/input/**", "workspace/shared/**"]
  write_paths: ["workspace/output/**"]
  allow_overwrite: false
controls:
  default: auto_permissions
  high_risk: user_confirm
```

#### 6.5.5 `effective_policy`

合成输入：平台安全底线、企业组织上限、开发者声明（`policy.yaml`）、当前 Workspace、当前运行上下文。

合成规则：禁止优先于允许；上层优先于下层；范围取交集；阈值取更严格值；工具启用 ≠ 参数放行；鉴权有效 ≠ 动作授权；高风险动作必须进入 Trace 和审计。

风险等级（控制默认值的依据）：

| 风险等级 | 典型能力权限 | 默认控制 |
|---|---|---|
| `R0` | `agent.plan`、`agent.ask`、`user.ask` | `auto_permissions` |
| `R1` | `workspace.read`、`knowledge.read`、受限 `web.read` | `auto_permissions` + 审计 |
| `R2` | `workspace.write`、`data.export`、`sandbox.execute` | 参数范围校验 + 审计 |
| `R3` | `message.send`、`content.publish`、`ticket.create/update` | `user_confirm` |
| `R4` | `workspace.delete`、`external.delete`、`order.*`、`payment.*`、`identity.act_as_user` | `deny` 或强确认 |

### 6.6 运行能力与运行策略

运行能力档位：`basic`（简单问答/轻量处理）与 `advanced`（长任务/多步骤/多工具/复杂产物）。运行策略（`.trismind/config.toml`）配置：最大时长/成本/token、重试、超时、Trace 级别、`plan_control` 默认值、Artifact 输出策略、失败降级。

运行策略不决定工具权限——工具是否启用、路径是否越权、是否需要确认，由权限策略与 `effective_policy` 决定。

### 6.7 TDC / Trust 语义

TDC 约束（`.trismind/tdc.yaml`）覆盖四类：

| 约束 | 含义 | 典型处理 |
|---|---|---|
| 目标一致性（DoD） | 交付必须实质回应用户原始目标 | 重写、补充、阻断半成品 |
| 角色一致性 | 输出语气/专业深度与声明角色一致 | 重写、降级为说明 |
| 事实与引用约束 | 外部引用与证据语义一致 | 补充引用、移除无证据断言 |
| 红线语义约束 | 拦截具有实质危害的产物 | 阻断、改为安全说明 |

最终交付前执行 TDC 仿真检查，在 Trace 记录 `tdc_decision`：通过/不通过、触发规则、处理动作（pass / rewrite / degrade / block）、开发者可读原因。

---

## 7. 运行与计划机制

### 7.1 plan_control 三档

`/run` 启动 Agent 时，是否先产出可见执行计划、计划是否允许开发者改动，由 `plan_control` 控制。它是 **Agent 行为约束**，不是编辑模式。

| 档位 | 含义 | 适用场景 |
|---|---|---|
| `none` | 无计划，收到 prompt 直接执行 | 快速 prompt、单步任务、本地试跑 |
| `locked` | 先产出 plan 摘要（只读块）→ 自动执行 | 复杂任务可观测、demo、审计 |
| `editable` | 先产出 plan → 暂停等开发者审阅/编辑/增删步 → `/approve` 后执行 | 严格可控、首次跑陌生 Agent、生产前验证 |

档位优先级：`/run --plan` > `/plan` 设置 > `.trismind/config.toml` 项目默认 > 内置默认（`locked`）。`editable` 档的可视化编辑（含类 Kiro 轻量 IDE 辅助）与 plan.yaml 格式见交互设计。

### 7.2 标准运行

`plan_control = none / locked` 属标准运行，适合终端快速验证。终端输出以摘要为主：当前目标、Workspace、`plan_control`、Tool/Skill 调用摘要、Artifact、批准提示、失败原因与下一步。

### 7.3 多轮 prompt

`/run` 启动后 session 进入 running，可在 INSERT 模式继续输入纯文本作为下一轮 prompt 追加到同一 session（多轮对话）。每轮共享同一 session / workspace / plan_control。详见交互设计。

### 7.4 续跑

支持从指定 step 续跑、重跑失败步骤、跳过步骤、中断后 `/resume`。续跑边界：不自动复用过期鉴权、不跳过当前权限校验、不复用已撤销连接、高风险步骤仍需重新确认。续跑读取 `.trismind/runs/<run_id>/` 的 trace、运行状态快照、Workspace 快照与 plan/step 状态。

### 7.5 运行配置合成

运行前生成 `effective_run_config`（写入 `.trismind/runs/<run_id>/`），包含：`plan_control`、运行能力档位、`effective_policy`、Workspace、Tool/Skill allowlist、鉴权状态、Budget、Trace 级别、TDC 策略。运行器只信任合成结果，不直接信任分散的源配置。

---

## 8. 测试与质量体系

### 8.1 测试目录与规则归属

```text
test/
├── cases/        # 任务级用例（<name>.test.yaml）
├── fixtures/     # 多用例共用输入（可选）
└── reports/      # 本地报告（可选，gitignored）
```

> **规则归属（与交互设计一致）**：产物规则、权限策略、TDC 约束**不放在 test/ 下**，它们是 Agent 项目的常规组成：
> - 产物规则 → `agent.yaml` 的 `outputs:` 段 / `skills/<name>.skill.yaml` 的 `validates:` 段
> - 权限策略 → `.trismind/policy.yaml`
> - TDC 约束 → `.trismind/tdc.yaml`
>
> `test/` 只放**用例**：给定输入 + 期望行为/产物。

### 8.2 测试用例

每个 `cases/<name>.test.yaml` 至少声明 `input`（本次 run 输入）与 `expect`（期望，任选其一或多项）：

```yaml
input:
  industry: AI 编程助手
  keywords: [Cursor, Copilot, Claude Code]
expect:
  artifact: comparison-table.md       # 期望产物存在
  rows_at_least: 3                     # 行数下限
  column_order_equals: [产品, 定位, 定价, 亮点, 链接]
  # 或：fail_with: INPUT_INVALID       # 期望特定错误码
fixture:
  workspace: empty                     # 可选
```

测试运行（`/test`、`/test --case`、`/test --tag`、`/test --failed`、`/test --ci`、`/test --watch`、`/test new`）与报告交互见交互设计。`/test new` 可把最近一次成功 `/run` 的输入/产物固化为用例。

### 8.3 Error as Observation

工具错误统一转为结构化 Observation（适用 Builtin / MCP / Custom Tool / Skill / 鉴权 / Workspace 操作）：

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

### 8.4 测试与提交关系

`/submit` 不强制 test 全部通过，但会在提交摘要展示 test 状态并固化测试快照（passed / failed / not run since change）；未全绿的提交会被标记给审核员。

---

## 9. Trace 语义

### 9.1 Trace 内容

Trace 记录：Session、Prompt 渲染摘要、变量快照、Workspace、Plan、Step、Tool/Skill/MCP 调用、鉴权状态、权限决策（含 approval）、用户确认、Artifact、TDC 决策、错误 Observation、成本与耗时。

Trace 回答开发者排障最关心的问题：模型看到了什么上下文摘要、Prompt 如何渲染、为什么生成此 Plan、为什么选此 Tool/Skill、参数是否正确、Knowledge 命中哪些来源、哪一步被权限阻断、哪一步最慢/最贵、最终产物由哪些步骤生成、TDC 为什么通过或阻断。

### 9.2 Trace 事件

`session_started`、`prompt_rendered`、`plan_created`、`plan_edited`、`plan_approved`、`plan_step_started`、`tool_call`、`skill_call`、`mcp_call`、`tool_result`、`auth_event`、`permission_decision`、`workspace_operation`、`artifact_generated`、`tdc_decision`、`error_observation`、`summary`。

> 交互设计的 Waterfall OP 类型与此一一对应（如 `tool_call` → `tool.<name>` OP）。

### 9.3 Trace 落盘与脱敏

落盘到 `.trismind/runs/<run_id>/trace.jsonl`，每条至少含 `trace_id`、`run_id`、`session_id`、`thread_id`、`step_id`、`event_type`、`event_ts`、`duration_ms`、`status`、`payload`。

落盘原则：每次运行一个主 trace 文件；敏感信息默认脱敏；token / secret / refresh token 不进入 Trace；高风险动作单独记录权限决策；Artifact 只记录摘要和路径；Prompt 快照按策略记录摘要或脱敏版本。

> 一期不做 feedback bundle / feedback replay。上线后问题通过 `/review` 反馈定位 + 本地 `/edit` 修复 + `/submit --bump` 迭代处理。

---

## 10. 提交与平台审核

### 10.1 `/submit` 一站式（合并原 check / bundle / update）

一期**不设独立的 `check` 与 `bundle` 命令**。提交相关能力全部并入 `/submit`：

```text
/submit                       # 询问版本与 note，跑预检后打包上传
/submit --bump patch|minor|major
/submit --version <v>
/submit --note "<text>"
```

`/submit` 内部依次完成：

1. **预检**（原 check 的能力，作为提交门禁的非阻塞展示）：doctor 通过性、schema 校验、密钥泄露扫描、`effective_policy` 可合成、Tool/Skill/MCP 注册一致、产物规则与 TDC 配置、展示素材、区域与合规字段、test 状态。
2. **打包**（原 bundle 的能力）：把源码与配置快照、报告摘要、展示素材、安全摘要打成 submission，剔除敏感与超大产物。
3. **上传**：上传到开发者中心进入审核队列，返回 submission/review id 与状态。

> 预检不强制全绿即可提交，但未通过项会随提交标记给审核员（test 失败、warning 等）。具体向导、预检展示与上传交互见交互设计的 Submit 章节。

### 10.2 submission 内容

源码与 `agent.yaml`、当前 Prompt、Knowledge、Tool/Skill/MCP 声明、工具鉴权引用声明、权限策略、运行策略与 `plan_control` 声明、运行能力档位、测试用例与状态快照、产物规则、展示素材、风险说明、区域与合规字段、本地预检报告摘要。

敏感处理：不含明文 token / refresh token / 本地模型 provider 密钥 / 用户真实数据 / 企业未授权资料；Trace 按策略脱敏或只提交摘要。

### 10.3 平台处理流程

```text
Receive submission → Rebuild → Schema parse → Dependency check
→ Permission review → Tool/Skill/MCP review → Security scan
→ Content/docs review → Sign → Generate Agent Asset → 平台发布或部署
```

### 10.4 审核与迭代

`/review` 查看审核状态与结构化反馈；按反馈 `/edit` 修复后 `/submit --bump patch` 二次提交，新提交自动关联上一次审核。审核反馈交互、`--watch`、离线降级见交互设计。

---

## 11. 命令地图

> 本章只给命令分层概览。每条命令的参数、行为、输出、错误码与交互细节，以交互设计为唯一规范。

| 层级 | 命令 |
|---|---|
| 账号与全局 | `/login`、`/logout`、`/register`、`/status`、`/help`、`?`、`/upgrade`、`/config`、`/theme`、`/search`、`/exit` |
| 项目入口 | `/new`、`/open`、`/close`、`/delete` |
| 项目维护 | `/init`、`/doctor`、`/edit`、`/env`、`/ide` |
| 构建与运行 | `/build`、`/run`、`/plan`、`/approve`、`/reject`、`/skip` |
| 测试 | `/test`、`/test new`、`/test --failed`、`/test --ci` |
| 提交与审核 | `/submit`、`/submit --bump`、`/review`、`/review --watch`、`/agent page` |
| 能力管理 | `/skill`、`/tool`、`/prompt`、`/mcp` 子命令 |
| Session/Run | `/resume`、`/fork`、`/rewind`、`/clear`、`/compact`、`/context`、`/diff`、`/artifacts`、`/export`、`/copy` |

退出码与错误码体系（按域划分前缀，如 `AUTH_` / `MANIFEST_` / `PROMPT_` / `TOOL_` / `CONNECTION_` / `PERMISSION_` / `WORKSPACE_` / `TEST_` / `ARTIFACT_` / `SUBMISSION_`）见交互设计的错误模板章节。

---

## 12. 终端 TUI 承载

### 12.1 终端 TUI 为唯一交互界面

DevKit 交互完全在终端 TUI 内完成：永驻状态条 + 单输入流 + 滚动消息流，INSERT / NORMAL 双模式，Waterfall 运行记录，批准操作拦截，错误带 next-step。完整界面规范见交互设计。

**文件编辑**：通过 `/edit` 调用 `$EDITOR`（如 vim、nano、emacs）在终端内编辑文件。不依赖外部 IDE，不提供 IDE 连接功能。

**Plan 编辑**：`plan_control = editable` 时，plan 在 TUI 内通过交互式面板编辑（上下键选择步骤、Enter 编辑参数、插入/删除步骤等），实时校验并刷新 Stream 中的 plan 块。作为降级路径，也可通过 `$EDITOR` 直接编辑 `.trismind/runs/<run_id>/plan.yaml`。详见交互设计的 Plan 审阅章节。

---

## 13. 本地凭据与单开发者身份

一期为单开发者模型，不做项目成员、多角色（Owner/Maintainer/Reviewer/Viewer）与 scope 矩阵。

身份与凭据要点：

- 登录态来自开发者中心（`/login`），在线/离线判定见交互设计。
- 本地只保存开发态必要凭据：CLI access token、refresh token 的安全存储引用、当前账号、当前项目、最近 workspace 摘要、connection 引用摘要。
- 凭据存储：macOS Keychain / Windows Credential Manager / Linux Secret Service，不可用则降级 0600 加密文件；`.trismind/` 中只保存非敏感摘要，密钥放 `.trismind/.env`（gitignored）。
- token 不打印到终端、不进入 Trace、不进入 submission。

审计（本地记录 + 随提交上报必要项）：登录/登出、高风险工具调用确认（approval）、MCP 连接绑定/解绑、Workspace 删除/导出、submit、trace 导出。

---

## 14. 一期范围

### 14.1 一期交付能力

1. 标准 Agent Package 项目模板（`/new` Minimal / Full / Template）。
2. 开发者中心登录与在线/离线态。
3. `agent.yaml` 工程入口与 schema 校验。
4. Prompt 当前版本配置与渲染。
5. Knowledge 配置与命中可观测。
6. Builtin Tool 引用、MCP（`.trismind/mcp.yaml` + export allowlist）、Custom Tool（`tools/<name>.tool.yaml`）、Skill（`skills/<name>/`）。
7. 工具连接与鉴权（OS keychain + `/mcp auth`）。
8. 权限策略（`.trismind/policy.yaml`）与 `effective_policy`。
9. `basic / advanced` 运行能力档位。
10. `plan_control = none | locked | editable`。
11. 标准运行 + 多轮 prompt + 续跑 / `/resume`。
12. Workspace（append / write）与 Artifact 记录。
13. 测试体系（`test/cases/`、`/test` 系列、`/test new`）。
14. Trace（落盘 + 脱敏 + Waterfall 可视）。
15. `/submit`（预检 + 打包 + 上传，合并 check/bundle/update）。
16. `/review` 审核状态与反馈迭代。
17. 终端 TUI（双模式、补全、批准操作、错误模板）。
18. 可编辑 plan 的 TUI 面板（纯终端交互，无 IDE 依赖）。
19. 区域、合规、合成内容标识与展示素材检查（并入 `/submit` 预检）。
20. 单开发者身份与本地凭据。

### 14.2 一期不做（与交互设计一致）

- 多人协作、项目成员角色与身份分层 / scope 矩阵。
- 上线后 feedback replay / 反馈复现闭环。
- 独立 `check` / `bundle` 命令（已并入 `/submit`）。
- AI 辅助开发（AI 改文件 / AI 提案 / AI 修复）。
- IDE 集成或 IDE 辅助功能（纯终端 TUI，使用 `$EDITOR` 编辑文件）。
- skill 发布 / 市场、workspace 自动清理与存储生命周期。

### 14.3 一期验收标准

以单开发者从零创建、调试、测试、提交、按反馈迭代一个 Agent Package 为主链路：

| 模块 | 验收点 |
|---|---|
| 项目初始化 | `/new` 生成标准结构，`agent.yaml` 通过 schema 校验 |
| 登录 | `/login` 完成开发者中心绑定，在离线态正确切换 |
| Prompt | 当前 Prompt 可渲染、可变量注入 |
| Knowledge | 本地知识可声明、可索引、Trace 可见命中摘要 |
| Tool | Builtin / MCP / Custom / Skill 可声明、可启用、可测试 |
| Skill | 位于 `skills/<name>/`，具备 io schema、tools allowlist、产物校验 |
| 鉴权 | `/mcp auth` 完成绑定、错误提示与审计 |
| 权限 | 能合成 `effective_policy`，高风险动作 approval 可确认、可记录 |
| 运行 | 标准运行与可编辑 plan 都能生成 Trace 与 Artifact，多轮 prompt 可用 |
| Workspace | append / write 可选，授权范围内读写 |
| 测试 | `/test`、`/test new`、`/test --failed` 可运行 |
| Trace | 能定位 Prompt、Tool、权限、Artifact、TDC 关键事件 |
| Submit | `/submit` 预检 + 打包 + 上传并返回审核状态 |
| Review | `/review` 拿到结构化反馈，`/submit --bump` 可迭代 |
| TUI | 支持主链路命令、运行观察、批准操作、错误修复提示 |
| 可编辑 plan | TUI 面板可增删步 / 改参 / 选择执行 + 实时校验 |

### 14.4 一期关键数据对象

| 对象 | 来源 | 存储位置 |
|---|---|---|
| Agent Manifest | 开发者工程 | `agent.yaml` |
| 权限策略 | 开发者 | `.trismind/policy.yaml` |
| TDC 约束 | 开发者 | `.trismind/tdc.yaml` |
| MCP 声明 | 开发者 | `.trismind/mcp.yaml` |
| Effective Policy | DevKit 生成 | `.trismind/runs/<run_id>/`（运行时合成） |
| Effective Run Config | DevKit 生成 | `.trismind/runs/<run_id>/effective_run_config.json` |
| Trace | DevKit 生成 | `.trismind/runs/<run_id>/trace.jsonl` |
| Plan（editable） | DevKit 生成 + 开发者编辑 | `.trismind/runs/<run_id>/plan.yaml` |
| Artifact | Agent 生成 | `workspace/output/` |
| Submission | DevKit 生成 | `/submit` 打包上传 |

### 14.5 一期里程碑

| 批次 | 目标 | 主要交付 |
|---|---|---|
| M1 工程与主链路 | 打通 new / edit / run | 项目模板、`agent.yaml`、Prompt、基础 TUI |
| M2 能力配置层 | 打通 Tool / Skill / 权限 / 鉴权 | `*.tool.yaml`、`skills/`、`policy.yaml`、`mcp.yaml`、`effective_policy` |
| M3 测试与可观测 | 打通 test / trace | 测试体系、Trace、Waterfall |
| M4 提交与可编辑 plan | 打通 submit / review / editable plan | submission、审核状态、轻量 plan IDE 辅助 |

### 14.6 文档交付物

Agent Package 规范、`agent.yaml` schema、`*.tool.yaml` / `*.skill.yaml` schema、Tool/Skill 开发指南、MCP 接入指南、工具连接与鉴权指南、权限策略指南、测试指南、TUI 使用指南（指向交互设计）、Submit/Review 指南、错误码手册。
