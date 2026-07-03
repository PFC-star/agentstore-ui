# DevKit 产品设计文档总纲修订策略

## 1. 修订目标

本次修订的目标不是在现有总纲上做零散补丁，而是基于最新 PDR(2)、差异分析和工具权限矩阵，重新校准 DevKit 一期的产品边界。

修订后的总纲应明确回答：

1. DevKit 如何与开发者中心 SaaS 协同；
2. DevKit 本地验证、bundle、submit 与平台正式 build / sign / publish 的边界；
3. `cwork` 与 `kiro` 两种运行模式如何在同一后端能力下落地；
4. Workspace 如何作为可挂载、可复用、可版本管理的云盘式工作对象进入开发流程；
5. Tool / Skill 如何从“可分享资产”收缩为“随 Agent Package 提交的内部组成部分”；
6. 工具权限如何按最新权限矩阵收缩用户与开发者的操作粒度；
7. 测试能力如何从线程跑通扩展到 artifact 规则检验；
8. 身份分层如何影响 DevKit 能力、审核、提交和维护路径。

---

## 2. 总体修订原则

### 2.1 以 PDR(2) 为上位约束

当前总纲中的旧 PDR 表述需要全部改成以 `agent-store-overall-pdr(2).md` 为准。

需要明确：

- PDR(2) 是总体产品边界，不等同于 Phase 1 可执行交付范围；
- DevKit 一期优先服务内部开发者和受邀内测开发者；
- 正式 Agent Asset 由平台 pipeline 生成；
- DevKit 本地只生成 `submission bundle`，不生成可信正式产物。

### 2.2 从“本地发布工具”改成“开发验证与提交工具”

总纲中所有容易暗示本地 `publish` 生成正式包的表述都要收缩。

建议统一为：

> 开发者本地验证可行性，生成并上传 `submission bundle`；平台重新编译、审核、签名、扫描并发布可信正式产物。

### 2.3 从“CLI 单体”改成“开发者中心 SaaS + CLI + IDE Plugin”

DevKit 总纲需要明确三者关系：

| 产品面 | 主要职责 |
|---|---|
| 开发者中心 SaaS | 身份、项目库、授权、submission、审核状态、反馈收件箱、轻量编辑、版本与运营管理 |
| CLI | 工程初始化、配置、本地/云端兼容运行、check、test、bundle、submit、日志拉取、复现与更新 |
| IDE Plugin | Kiro full 场景的开发态联调 Shell，支持多步骤计划执行、workspace 挂载、日志与 artifact 查看 |

### 2.4 从“资产自由复用”改成“Agent Package 内部固化”

Skill 和 Tool 不再作为可以独立分享、自动下载、动态复用的资产。

新的原则：

- Skill 不能单独分享；
- Tool 不能单独分享；
- Skill / Tool 都随 Agent Package 提交、审核、版本更新；
- Skill 导入只能通过开发者已获得的离线下载包手动导入；
- 不支持自动下载 Skill；
- 不支持运行期动态拉取 Skill / Tool；
- 不做 Skill / Tool 分享命令和分享包设计。

### 2.5 从“复杂模型配置”改成“初级 / 高级运行能力档位”

模型选择要从开发者和普通用户侧进一步收缩。

运行能力档位建议只保留：

1. `basic` / 初级模式
   - 解决简单、短链路、低成本任务；
   - 平台选择较低成本、较快响应、较弱推理或较短上下文组合；
   - 开发者只声明 Agent 是否支持初级模式，不绑定具体模型。
2. `advanced` / 高级模式
   - 解决复杂、多步骤、长上下文、强工具调用任务；
   - 平台自行路由模型、思考程度、上下文、工具调用策略和 fallback；
   - 开发者声明需要高级能力的原因、预算预估和降级行为。

不再让开发者在产品总纲层面直接选择“具体模型 + 思考程度”。这些由平台路由策略负责。

---

## 3. 章节级修订策略

### 3.1 第 1 章：文档定位与上位约束

当前总纲写的是 `agent-store-overall-pdr.md`，需要改为最新 PDR(2)。

建议新增：

> 本文档以 `agent-store-overall-pdr(2).md` 为最新上位产品约束。若本文与 PDR(2) 冲突，以 PDR(2) 为准。此前 PDR 或架构草案中的本地运行、桌面端、发布打包等表述，只作为历史参考，不再作为当前一期边界。

需要强调：

- DevKit 是 Agent Package 的开发与提交工具；
- 正式 Agent Asset 由平台 pipeline 生成；
- DevKit 不定义普通用户运行体验本身，只提供开发者验证和联调能力。

### 3.2 第 2 章：一句话定义

建议定义：

> DevKit 一期是一套面向 Agent 开发者的工程化开发与提交工具链，用于在编辑器、终端和轻量 IDE 插件中完成 Agent Package 的配置、开发、Agent Core 兼容运行、检查、测试、submission bundle 生成、审核提交和上线后复现维护。

需要避免：

- 不说 DevKit 生成正式发布包；
- 不说 DevKit 是用户侧运行端；
- 不说 DevKit 支持离线运行或本地客户端正式交付。

### 3.3 第 3 章：产品目标

建议从 6 个目标调整为 7 个目标：

1. 标准化项目初始化；
2. 标准化 Agent Package 配置；
3. 标准化 Agent Core 兼容运行与联调；
4. 标准化检查、测试与 artifact 规则验证；
5. 标准化权限、工具、知识、预算和治理表达；
6. 标准化 submission bundle 生成与审核提交；
7. 标准化反馈复现、版本更新和维护闭环。

### 3.4 第 4 章：核心设计原则

建议新增原则：

- **平台可信构建优先**：DevKit 只负责本地验证、源码组织和 submission bundle 生成。正式产物必须由平台 pipeline 在可信环境中重新编译、审核、签名、扫描和发布。
- **SaaS 协同优先**：身份、项目库、提交记录、审核状态、反馈收件箱、轻量编辑和运营信息，以开发者中心 SaaS 为主。
- **Shell 分层优先**：同一套后端能力可以有不同前端 Shell：Terminal Shell 用于 `cwork` 与工程命令，IDE Plugin Shell 用于完整 `kiro`。
- **资产不独立流通**：Skill 和 Tool 都是 Agent Package 的内部组成部分，不提供自动下载、独立分享、开放市场或运行期动态复用。

### 3.5 第 5 章：DevKit 在整个平台中的位置

建议把当前“几个产品面”改成 PDR(2) 的产品面：

1. 个人用户 Web 入口；
2. 企业用户 Web 入口；
3. 企业管理员 Dashboard；
4. 开发者中心 SaaS；
5. DevKit / CLI；
6. IDE Plugin；
7. 内部治理平台；
8. 云端 Agent Core；
9. 平台构建与发布 pipeline。

DevKit 职责改为：

> DevKit 负责帮助开发者以工程化方式创建、配置、运行验证、检查、测试、生成 submission bundle、提交审核，并在上线后基于脱敏反馈包进行复现、修复和版本更新。

DevKit 不负责新增：

- 不负责正式包签名；
- 不负责正式产物发布；
- 不负责完整审核流；
- 不负责收益结算；
- 不负责开发者资料和反馈收件箱主界面；
- 不负责 Skill / Tool 市场。

### 3.6 第 6 章：整体产品结构

建议仍保留 5 层，但改名：

| 当前层 | 建议调整 |
|---|---|
| 工程底座层 | Agent Package 工程层 |
| 积木编排层 | Agent 能力配置层 |
| 运行与观测层 | Session / Mode / Trace 联调层 |
| 运维质量层 | 测试、反馈与维护层 |
| 发布层 | Bundle 与提交层 |

“发布层”容易被误解为本地发布，建议改为“Bundle 与提交层”。

---

## 4. 关键模块修订策略

### 4.1 Skill 模块修订策略

需要删除或收缩：

- Skill 分享包规则；
- `adk skill share`；
- `adk skill fork <source>` 中的远程来源导入心智；
- Skill 作为组织内模板、平台自营模板、受信任来源自动导入的开放式描述；
- Skill 分享 manifest；
- Skill 作为可复用生态资产独立流通的表述。

保留：

- Skill 作为 Agent 内置资产；
- Skill 放在 `src/skills/<skill_id>/`；
- Skill 随 Agent Package 提交、审核、更新；
- Skill 不独立上架、不独立购买、不由用户自由配置；
- Skill 可以被 Planner 调度或被上层 Skill 复用，但只在当前 Agent Package 内部。

新增：

> 开发者可以从已获得授权的离线 Skill 包手动导入 Skill。DevKit 只负责本地解包、结构校验、license/hash 检查、id 冲突检查和写入 `agent.lock`；DevKit 不自动从远程下载 Skill，不在运行期拉取 Skill，不提供 Skill 分享市场。

建议命令：

保留：

- `adk skill new`
- `adk skill list`
- `adk skill validate`
- `adk skill import-local <package_path>`
- `adk skill deps`

删除：

- `adk skill share`
- `adk skill fork <source>`

### 4.2 Tool 模块修订策略

需要删除或收缩：

- Tool 分享包；
- `adk tool share`；
- `adk share pack <asset_id>` 面向 Tool / Skill 的分享；
- `adk tool export-mcp` 作为共享生态能力的强表达；
- custom tool 作为长期跨团队复用包的开放生态描述。

保留：

- builtin / MCP / custom 三类工具接入；
- 所有工具必须注册、声明、审核、授权、审计；
- custom tool 随 Agent Package 提交；
- MCP server 和 connector 需要平台审核；
- Tool 不运行期热插拔。

新增平台托管连接器 / 登录态工具适配：

- 登录、OAuth、scope、token refresh、callback、revoke、consent 由平台连接器范式统一承接；
- 开发者不直接裸接登录态 API；
- 开发者声明工具需要访问的数据、动作范围、费用、风险等级和适用场景；
- 平台负责校验 audience/resource/scope/expiry/tenant/user 绑定；
- 每个 Agent / client / connector 都需要独立授权和 per-client consent；
- 所有关键访问、写入、发送、删除、审批动作进入 trace 和审计。

建议命令：

保留：

- `adk tool discover`
- `adk tool list`
- `adk tool schema`
- `adk tool register`
- `adk tool test <tool_id>`
- `adk tool import-local <package_path>`

新增：

- `adk connector list`
- `adk connector inspect <connector_id>`
- `adk connector bind <connector_id>`

删除或降级：

- `adk tool share`
- `adk tool export-mcp`
- `adk import <remote_source>` 自动识别远程导入
- `adk share pack / inspect / verify` 面向开放分享的描述

#### 4.2.1 第三方工具与 MCP 鉴权链接标准

大量 MCP server、connector 和自定义工具会连接 GitHub、Google、Slack、Notion、Jira、邮箱、云盘等第三方服务。这里不建议让每个开发者各自实现登录、授权、token 刷新和撤销逻辑，而应增加一个平台统一的 **Connection / Auth Broker** 能力。

产品设计上，这一层不应被设计成“开发者在配置里填 API Key”，也不应设计成“用户在运行 Agent 时临时把 token 粘贴给工具”。它应该是一个平台级连接管理能力：用户、开发者、企业管理员或官方账户在平台授权中心完成第三方账号连接；Agent、Tool、MCP 和 connector 只引用经过平台管理的连接对象。

建议把第三方鉴权拆成 5 个产品对象：

| 对象 | 含义 | 谁管理 | DevKit 中如何出现 |
|---|---|---|---|
| `Provider` | 第三方服务类型，例如 GitHub、Google、Slack、Notion | 平台 | 作为可选连接器类型展示 |
| `Connection` | 某个用户 / 企业 / 官方账户对第三方服务完成的一次授权连接 | 用户、企业管理员、官方账户、平台 | 以 `connection_ref` 引用，不暴露 token |
| `Connector` | 平台对某类第三方 API 的受控封装，例如 GitHub Issues、Google Drive Reader | 平台或受邀开发者提交后由平台审核 | 在 `tools/connectors/` 中声明依赖和用途 |
| `Consent Binding` | 某个 Agent 使用某个 Connection / Connector 的授权绑定 | 用户或企业管理员确认 | DevKit 只检查是否需要 consent，不保存 consent 结果 |
| `Auth Policy` | scope、audience、token 生命周期、撤销、风险动作、审计等级 | 平台和企业策略 | `adk check` 校验声明是否完整 |

推荐的用户体验：

1. 开发者在 Agent 工程中声明需要 GitHub Issues、Google Drive Reader 等 connector。
2. `adk check` 检查 connector 的 scope、风险动作、权限模式、用户可读说明是否完整。
3. `adk run` 命中未授权 connector 时，不要求开发者粘贴 token，而是提示“需要在开发者中心 / 浏览器中完成连接授权”。
4. 用户或开发者在浏览器中完成第三方授权，平台生成 `connection_ref`。
5. 当前 Agent 需要使用该连接时，还需要形成 per-agent consent binding。
6. Tool 调用时只拿到平台下发的短期、受限、可审计调用凭据，不能读取 refresh token。
7. 用户、企业管理员或平台可以随时撤销 Connection 或只撤销某个 Agent 的 consent binding。

推荐的开发者体验：

- 开发者只声明“我需要什么 connector、做什么动作、需要哪些 scope、风险是什么”。
- 开发者不处理 OAuth callback、不存 token、不实现 refresh token 轮换。
- 本地调试如果需要真实第三方服务，CLI 通过平台 Connection Broker 获取临时调用能力。
- submission bundle 中只包含 connector 声明和 `connection_ref` 占位，不包含任何密钥。

推荐的企业体验：

- 企业管理员可以限制企业空间允许哪些 provider、connector、scope 和风险动作。
- 企业可以要求员工使用企业级 OAuth App / SSO / service account / GitHub App installation，而不是个人 token。
- 企业管理员可以撤销某个 Agent 对连接的使用权，而不一定撤销整个第三方账号连接。

建议采用的标准与行业惯例：

1. **OAuth 2.0 Authorization Code + PKCE**
   - 作为 Web、CLI、IDE Plugin 触发用户授权的默认方式。
   - CLI / IDE Plugin 可通过浏览器跳转、loopback redirect、deep link 或 device authorization flow 完成授权。
   - 不允许开发者在工具配置中直接收集用户账号密码。

2. **OIDC 只用于身份声明，不用于 API 调用授权**
   - `id_token` 用来证明用户身份。
   - 调第三方 API 必须使用带 scope、audience/resource、expiry 的 access token。
   - 不应把 `id_token` 当作 GitHub / Google API access token 使用。

3. **Scope 最小化与增量授权**
   - 工具声明自己需要的最小 scope。
   - 用户首次只授权当前 Agent / connector 所需 scope。
   - 后续需要更高权限时触发增量授权，而不是一次性申请全部权限。

4. **Resource / Audience 绑定**
   - token 必须绑定目标资源或 API audience。
   - MCP server 不应接受发给其他资源、其他服务、其他 MCP server 或其他 client 的 token。
   - 对支持 resource indicator / audience 的 provider，应强制使用。

5. **Per-client / Per-agent consent**
   - 用户对某个 Agent、某个 connector、某个 MCP server 的授权，不自动扩展到其他 Agent、其他 connector 或其他 MCP server。
   - 同一第三方账号可以复用平台连接记录，但每个 Agent 使用前仍需要明确 consent 绑定。

6. **Token Vault 与引用式凭据**
   - access token、refresh token、installation token 等由平台安全存储。
   - DevKit、Agent Package、submission bundle、trace、日志中只出现 `connection_ref` / `auth_ref`，不出现明文 token。
   - 本地开发态如需调用真实服务，也应通过平台授权代理或本地安全凭据引用，不把 token 写入项目文件。

7. **Refresh / Revocation / Expiry 标准化**
   - 平台统一处理 token 过期、刷新、撤销和失效降级。
   - 用户、企业管理员、官方账户维护方和平台应能按权限查看连接状态、撤销授权或停用 connector。
   - 工具调用失败时返回结构化错误，例如 `AUTH_EXPIRED`、`SCOPE_MISSING`、`CONSENT_REQUIRED`、`CONNECTION_REVOKED`。

8. **GitHub 类工具优先使用 App / Installation 模型**
   - GitHub 场景优先考虑 GitHub App installation token，而不是长期个人 token。
   - 权限粒度按 repository / organization / installation 限制。
   - 创建 issue、读仓库、发 PR、写文件等动作分别映射到不同能力权限和确认策略。

9. **Google 类工具遵守敏感 / 受限 scope 治理**
   - Google Drive、Gmail、Calendar 等工具需要区分 readonly、metadata、write、send 等 scope。
   - 涉及 Gmail 发送、Drive 全盘访问、敏感或受限 scope 的 connector，应进入更严格审核、用户提示和企业策略控制。
   - 不应默认申请宽泛的全账户权限。

10. **MCP Token Passthrough 默认禁止**
    - Agent 不应把平台上游 token、用户登录 token 或第三方 access token 直接透传给未知 MCP server。
    - MCP server 必须通过平台批准的 connection / auth_ref 获取受限凭据。
    - 本地 STDIO MCP server 需要固定可执行文件来源、版本、hash / 签名、环境变量白名单和 stdout/stderr 脱敏策略。

建议在 DevKit 中新增 connector 声明模型：

```toml
[connector]
id = "github.issues"
provider = "github"
auth_type = "oauth_app" # oauth_app / github_app / service_account / api_key_ref / enterprise_sso
connection_ref = "${GITHUB_CONNECTION_REF}" # 本地/平台注入的引用，不写死真实 token

[connector.product]
display_name = "GitHub Issues"
user_visible_purpose = "Create and update GitHub issues for this Agent."
data_access_summary = "Read repository metadata and create/update issues in authorized repositories."
user_risk_summary = "This Agent may create or update issues after confirmation."

[connector.scopes]
required = ["issues:read", "issues:write"]
optional = ["pull_requests:read"]

[connector.consent]
per_agent = true
per_workspace = false
user_visible_reason = "Create and update GitHub issues for this Agent task."

[connector.risk]
capabilities = ["ticket.create", "ticket.update"]
default_control = "user_confirm"
audit_level = "full"

[connector.lifecycle]
supports_refresh = true
supports_revoke = true
requires_per_agent_consent = true
```

建议在 DevKit 中新增检查项：

- `adk connector inspect <connector_id>`：检查 provider、scope、consent、token 存储、撤销能力、风险动作和区域可用性。
- `adk check`：检查工具是否直接要求明文 token、是否声明过宽 scope、是否缺少 revoke 机制、是否存在 token passthrough、是否缺少 per-agent consent。
- `adk run`：当本地运行命中未授权 connector 时，返回 `CONSENT_REQUIRED` 并引导到开发者中心或浏览器授权，而不是要求开发者手动粘贴 token。

建议将鉴权链接从“工具实现细节”上升为平台能力：

```text
User / Developer consent
  → Platform Connection Broker
  → Token Vault
  → Connector / MCP Auth Adapter
  → Tool Invocation
  → Trace / Audit / Revocation
```

这样可以避免三类风险：

- 每个工具重复造 OAuth，质量不可控；
- token 被写入项目、日志、trace 或 MCP STDIO 环境变量；
- 用户授权一个 Agent 后，被其他 Agent、MCP server 或工具越权复用。

建议在总纲中把这部分明确命名为 **连接器与鉴权层**，并放在 Tool / MCP 模块下，作为所有需要第三方登录、scope、token 刷新或撤销能力的工具的统一入口。

### 4.3 工具权限模块修订策略

当前总纲中的权限模型比工具权限矩阵更开放，需要收缩。

核心收缩点：

1. 用户只选择模式，不编辑权限矩阵；
2. 用户不能新建、修改模式，不能修改工具开关、参数范围、确认策略；
3. 开发者不能修改 builtin 工具权限；
4. 开发者模式只保留粗粒度配置；
5. 自定义工具参数范围由开发者在工具内部固定，并接受平台审核；
6. P0 只保留 `auto_permissions / user_confirm / deny`，不引入复杂审批角色；
7. 企业只定义组织级上限，不编辑工具参数。

建议替换当前 `permission_profile` 描述，将其改成与 `07_Agent工具权限矩阵设计.md` 一致的结构：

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

沿用工具权限矩阵的能力分组：

- Agent 行为类；
- 资源访问类；
- 用户交互类；
- 执行类；
- 外发与发布类；
- 外部业务变更类；
- 工单与任务类；
- 订单与支付类；
- 数据与身份类。

确认策略 P0 建议只写：

```text
auto_permissions / user_confirm / deny
```

企业可禁用能力、模式或 Agent，但不在 DevKit P0 里提供额外确认角色配置。

### 4.4 运行能力档位修订策略

当前总纲中 Model 模块包含默认模型、按 Skill 指定模型、provider 配置、endpoint、deployment、API version、推理强度、fallback 等过细内容。

建议改成两级运行能力档位。

#### 初级模式 / `basic`

用于：

- 简单问答；
- 轻量总结；
- 短文本改写；
- 少量文件处理；
- 低工具调用任务；
- 低成本快速响应场景。

平台负责：模型选择、上下文长度、推理强度、fallback、成本控制。

#### 高级模式 / `advanced`

用于：

- 长线任务；
- 多步骤计划执行；
- 长上下文；
- 多工具调用；
- 复杂 artifact 生成；
- 更强推理和更高预算任务。

平台负责：自动切换更强模型、自动调整思考程度、动态控制上下文和工具调用、按成本/区域/质量/可用性路由。

开发者只声明：

- 当前 Agent 支持 `basic`、`advanced` 或二者都支持；
- 默认运行能力档位；
- 哪些 Skill 或任务建议使用 `advanced`；
- 如果只能使用 `basic`，有哪些降级行为；
- 高级模式的成本和用户提示。

不声明：具体模型、具体思考程度、具体 provider、具体模型 fallback 顺序。

### 4.5 两种运行模式修订策略：`cwork` 与 `kiro`

两种运行模式不是两套后端能力，而是同一后端能力的两种前端组织方式。

共享后端能力：

- Session；
- Plan；
- Task；
- Tool 权限；
- Workspace；
- Trace；
- Artifact；
- Budget；
- TDC / Trust 检查。

两个前端载体：

| Shell | 支持模式 | 定位 |
|---|---|---|
| Terminal Shell | `cwork` | 终端里完成简单对话、快速运行、check / test / bundle / submit、日志摘要查看 |
| IDE Plugin Shell | `kiro` | 承载完整 Kiro 模式，支持计划拆解、多步骤分布执行、workspace 文件查看、artifact 预览、步骤级状态与结果回传 |

统一字段：

```text
mode = "cwork" | "kiro"
```

其中：

- `cwork`：简单协作模式，适合短线任务、快速对话、轻量 artifact；
- `kiro`：复杂计划模式，适合先生成计划、按步骤执行、阶段性交付、人工确认、多 artifact 管理。

产品边界建议调整为：

- `cwork` 可以在 Terminal Shell 中运行和展示；
- `kiro` 不在 Terminal Shell 中提供完整运行展示；
- `kiro` 的计划、步骤、文件、artifact、确认点、状态流转和结果回传，都在 IDE Plugin Shell 中实现；
- Terminal Shell 只保留少量 Kiro 相关触发类 CLI，用于启动、打开、提交、状态查询等，不承载复杂交互界面。

这样可以避免终端交互过度复杂。Kiro 的核心体验是“按计划步骤分布执行 + 多文件/多 artifact 可视化协作”，天然更适合 IDE Plugin Shell；如果强行在 Terminal Shell 中实现，会导致 TUI 状态、计划树、文件树、artifact 预览、确认弹窗和日志详情混在一起，产品心智不清。

建议的 Kiro CLI 仅保留触发类命令：

| 命令 | 作用 | 是否展示复杂 Kiro UI |
|---|---|---|
| `adk kiro open` | 打开 IDE Plugin 中的 Kiro 工作区 | 否，跳转 IDE |
| `adk run --mode kiro --open-ide` | 创建 Kiro Session 并打开 IDE Plugin | 否，跳转 IDE |
| `adk kiro status <session_id>` | 查看 Kiro Session 简要状态 | 否，只显示摘要 |
| `adk kiro attach <session_id>` | 将当前工程关联到已有 Kiro Session | 否，跳转 IDE |
| `adk kiro export-report <session_id>` | 导出 Kiro run 报告 | 否，只导出报告 |

Terminal Shell 中如果执行 `adk run --mode kiro`，建议默认提示：

```text
Kiro mode requires IDE Plugin Shell for plan-step execution and artifact interaction.
Run with --open-ide or use `adk kiro open`.
```

初期 IDE Plugin Shell 可以复用 TUI 的信息架构，但只增加少量 Kiro 专属操作：

- 查看 Plan / Task 树；
- 启动 / 暂停 / 继续某个计划步骤；
- 查看步骤输入、输出、工具调用和 trace 摘要；
- 打开当前步骤关联的 workspace 文件；
- 预览和接受 artifact；
- 对高风险步骤做确认或拒绝；
- 对失败步骤发起重跑或从指定步骤继续。

这些能力初期不需要做成复杂 IDE 工作台，但必须在 IDE Plugin 中承载，而不是在 Terminal 中承载。

需要替换当前 Mode 模块：

- `mode` 只表示 `cwork | kiro`；
- `prompt_style` 仍是 Prompt 风格；
- `permission_mode` 或 `permission_profile` 是权限模式；
- `run_policy` 是预算、重试、trace 等运行策略；
- `effective_run_config` 是最终合成结果，不再叫 `effective-mode.json`。

### 4.6 Workspace 修订策略

新定义：Workspace 类似可挂载云盘：

- 可以创建多个独立 Workspace；
- 可以被多个 Session 选择和复用；
- 可以被不同 Agent 的不同 Session 共享；
- 保存输入资料、过程文件、中间结果、最终 artifact；
- 支持版本管理操作；
- 开发者可以手动删除有权限管理的开发态 Workspace；
- 启动 Session 时可以选择已有 Workspace 或创建新 Workspace。

删除：

- 删除 `ephemeral / persistent` 作为产品核心概念；
- 删除“每次 run 自动销毁 workspace”的默认心智；
- 删除把用户上传直接等同于本地 `workspace/input/` 的表述。

DevKit 侧需要支持：

- `adk workspace list`：列出有权限访问的开发态 / 测试态 Workspace；
- `adk workspace create`：创建开发态 Workspace；
- `adk workspace mount <workspace_id>`：将云端 Workspace 挂载到本地调试上下文；
- `adk workspace pull <workspace_id>`：拉取摘要或脱敏镜像；
- `adk workspace diff`：查看版本差异；
- `adk workspace history`：查看版本历史；
- `adk workspace restore <version>`：恢复到指定版本；
- `adk workspace delete <workspace_id>`：手动删除有权限的 Workspace。

项目结构中的 `workspace/` 应改名或注释为：

```text
workspace_fixtures/    # 本地测试夹具，不等同于用户云端 Workspace
```

### 4.7 Test 修订策略

建议新增 Artifact Contract Test。

开发者可以配置产物规则性检验，例如：

- 是否生成指定文件类型；
- 文件是否存在；
- 文件大小范围；
- 是否包含必要章节；
- 是否符合 JSON / CSV / Markdown / DOCX 等格式；
- 是否包含引用来源；
- 是否禁止包含敏感字段；
- 是否生成到指定 Workspace 路径；
- 是否满足合成内容标识要求；
- 是否生成多个阶段 artifact。

建议测试分层：

1. 配置与 schema 测试；
2. Prompt 渲染测试；
3. Tool 权限与参数边界测试；
4. Session / Plan / Task 流程测试；
5. Artifact Contract Test；
6. Trust / Safety / TDC 测试；
7. 回归测试；
8. 反馈复现测试。

LLM 结果内容本身不一定作为首期自动判分对象，但 artifact 的结构、类型、路径、元数据、引用和禁止项可以做规则检验。

### 4.8 Submission bundle 修订策略

开发者本地负责：

- 验证能编译；
- 验证能运行；
- 验证能通过 check / test；
- 生成 submission bundle；
- 上传源码和必要声明。

平台侧负责：

- 重新编译；
- 重新解析 schema；
- 重新检查依赖；
- 审核工具、权限、MCP、知识、风险和展示素材；
- 签名；
- 安全扫描；
- 生成可信正式产物；
- 上架或部署。

submission bundle 包含：

- Agent 源码；
- manifest；
- lock；
- Skill 源码；
- custom tool 源码或声明；
- MCP / connector 声明；
- 内置知识文件；
- 样例任务；
- tests / evals；
- artifact contract；
- 权限模式；
- run policy；
- `mode=cwork|kiro` 支持声明；
- 运行能力档位声明；
- 展示素材；
- 风险说明；
- 区域和合规字段；
- 本地 check / test 报告摘要。

submission bundle 不包含：

- 开发者本地 API Key；
- 开发者测试 provider 密钥；
- 用户数据；
- 企业未授权资料；
- 本地调试凭据；
- 本地 trace 原文中的敏感信息；
- 平台正式签名；
- 平台正式构建产物。

建议命令：

- `adk bundle`：生成 submission bundle；
- `adk submit`：上传 submission bundle；
- `adk submission status`：查看审核状态；
- `adk submission logs`：查看失败原因；
- `adk submission fix`：关联修复并重新提交。

### 4.9 开发旅程修订策略

建议替换当前 8 步工作流：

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

逐步说明：

1. `login`
   - 统一账户登录；
   - 开发者身份验证；
   - CLI 设备授权；
   - token / scope 绑定。
2. `project link`
   - 绑定开发者中心 SaaS 中的项目库；
   - 获取项目权限、submission 权限、workspace 权限、测试额度。
3. `init`
   - 创建 Agent Package 工程；
   - 选择 `cwork` / `kiro` 支持模板；
   - 选择初级 / 高级运行能力支持；
   - 生成样例任务和 artifact contract。
4. `configure`
   - 配置 Prompt、Skill、Tool、Knowledge、权限模式、Workspace、运行能力档位、展示素材、风险声明。
5. `run`
   - 启动 Session；
   - 选择已有 Workspace 或新建 Workspace；
   - 选择 `mode=cwork|kiro`；
   - 在 Terminal Shell 或 IDE Plugin Shell 中联调。
6. `check / test`
   - 检查 manifest、依赖、权限、工具、MCP、connector、knowledge、预算、artifact contract、展示素材和区域字段。
7. `bundle`
   - 生成 submission bundle。
8. `submit`
   - 上传到平台。
9. `review status`
   - 查看审核结果、失败原因、平台构建日志。
10. `feedback replay / update`
   - 拉取脱敏反馈包；
   - 复现问题；
   - 修复并提交新版本。

### 4.10 身份分层修订策略

建议新增“开发者身份与权限分层”。

| 身份 | 定义 | DevKit 能力 |
|---|---|---|
| 内部开发者 | 平台团队成员 | 完整内部项目权限、官方 Agent、企业交付、平台模板、调试日志访问更高 |
| 受邀内测开发者 | 早期受邀合作方 | 可创建项目、提交审核、使用受控工具、查看自己项目反馈和日志摘要 |
| 社区开发者 | 后续开放用户 | 能启用开发者身份，但公开上架、高风险工具、收益能力受额外审核 |
| 官方账户 | 以官方身份开发和维护 | Agent 以官方身份展示，权限和责任归属进入平台官方账户审计 |

DevKit 需要体现：

- `adk login` 后显示当前身份层级；
- `adk project link` 只展示有权限的项目；
- `adk submit` 根据身份决定可提交范围；
- 高风险 connector / MCP / Tool 根据身份开放；
- 官方账户提交的 Agent 进入官方身份审计链；
- 受邀内测开发者和社区开发者看到的日志、feedback、workspace 只能是脱敏最小必要内容。

---

## 5. CLI 命令修订策略

### 5.1 主命令建议

建议从 6 个主命令改成 8 个主命令：

| 命令 | 定位 |
|---|---|
| `login` | 登录统一账户，完成开发者身份和 CLI 授权 |
| `project link` | 绑定开发者中心项目库 |
| `init` | 初始化 Agent Package 工程 |
| `run` | 启动开发态 Session，选择 Workspace 和 `mode=cwork|kiro` |
| `check` | 静态检查、权限检查、bundle 前检查 |
| `test` | 自动化测试、artifact contract、治理测试 |
| `bundle` | 生成 submission bundle |
| `submit` | 上传 submission bundle 并进入审核 |

关于 `publish`：建议不再作为主命令。

如果保留，应改为别名：

```text
adk publish = adk bundle + adk submit
```

并明确提示：

> `publish` does not publish a trusted production artifact locally. The platform pipeline will rebuild, review, sign, scan and publish after approval.

### 5.2 删除或降级的命令

建议删除：

- `adk skill share`
- `adk tool share`
- `adk share pack`
- `adk share inspect`
- `adk share verify`
- 远程自动下载式 `adk import <source>`

建议改名：

- `adk package` → `adk bundle`
- `adk build` → 保留为本地构建检查，不产出正式包
- `adk publish` → `adk submit` 或 submit 别名

### 5.3 新增命令

- `adk auth status`
- `adk quota status`
- `adk submission status`
- `adk submission logs`
- `adk workspace list/create/mount/history/diff/restore/delete`
- `adk connector list/inspect/bind`
- `adk feedback replay`
- `adk update submit`

### 5.4 CLI 产品设计优化方向

可以参考 Kiro CLI、Claude Code CLI、Codex CLI 等常见 Agent CLI 的产品形态，但不能照搬其“通用代码助手”定位。我们的 CLI 应围绕 Agent Package 生命周期设计。

#### 5.4.1 CLI 心智分层

建议把 CLI 分成 4 类入口，避免所有能力都堆成一级命令：

| 层级 | 典型命令 | 产品目的 |
|---|---|---|
| 生命周期主链路 | `login`、`project link`、`init`、`run`、`check`、`test`、`bundle`、`submit` | 覆盖从开发到提交的黄金路径 |
| 资源与环境 | `auth`、`quota`、`workspace`、`connector`、`profile`、`doctor` | 管理登录、额度、Workspace、连接器、环境状态 |
| 资产与配置 | `skill`、`tool`、`mcp`、`schema`、`policy`、`artifact` | 管理 Agent Package 内部组成部分 |
| 维护与回放 | `submission`、`feedback`、`trace`、`replay`、`update` | 审核失败修复、线上反馈复现、版本更新 |

主链路命令要少，辅助命令可以多，但必须围绕对象分组。

#### 5.4.2 交互式与非交互式双形态

参考 Kiro CLI 的 interactive chat 与 headless mode，建议我们的 CLI 同时支持：

1. **交互式开发态**
    - 用于 `adk run --mode cwork`、`adk init`、`adk check --fix-guide`、`adk connector bind` 等。
    - 重点是向开发者解释当前状态、风险、下一步操作。
    - 可以使用 TUI，但只承载 `cwork` 和工程流程，不承载完整 `kiro`。
2. **非交互式 CI / pipeline 态**
    - 用于 `adk check --ci`、`adk test --ci`、`adk bundle --ci`。
    - 输出稳定 JSON / JUnit / SARIF / Markdown 报告。
    - 必须有明确 exit code，便于 CI 阻断。
    - 不允许在无交互模式中临时请求用户授权或确认高风险工具。

建议增加：

```text
adk check --ci --output json
adk test --ci --report junit
adk bundle --ci
adk run --mode cwork --no-interactive --input task.md
```

但 `--no-interactive` 只能用于低风险、已预授权、无中途确认需求的开发测试场景，不应绕过权限确认。

#### 5.4.3 Slash Command 与对象命令并存

参考 Claude / Kiro / Codex 类工具的 TUI 习惯，`adk run --mode cwork` 进入交互态后，可以提供少量 slash commands：

| Slash Command | 作用 |
|---|---|
| `/help` | 查看当前可用操作 |
| `/status` | 查看当前 Session、Workspace、mode、profile、quota |
| `/context` | 查看当前加载的 Prompt、Skill、Knowledge、Workspace 摘要 |
| `/plan` | 查看当前计划摘要；仅 cwork 的轻量计划，不做 Kiro 完整计划树 |
| `/tools` | 查看可用 Tool / connector / MCP 和权限状态 |
| `/trace` | 查看最近步骤 trace 摘要 |
| `/artifact` | 查看本次生成的 artifact 列表 |
| `/handoff kiro` | 将当前 cwork Session 升级/转交到 IDE Plugin 的 Kiro 模式 |
| `/exit` | 退出交互态 |

原则：slash command 只服务当前交互态，不替代对象级 CLI 命令。例如完整 Workspace 版本操作仍用 `adk workspace history/diff/restore`。

#### 5.4.4 Context / Steering 机制

Kiro CLI 的 steering 文件对我们有参考价值，但应改造成 Agent 开发上下文机制。

建议在 DevKit 中提供 `dev_context` 或 `steering` 目录，用于放开发约定，而不是 Agent 运行时 Prompt：

```text
.adk/steering/             # 本地开发助手上下文，不进入 submission bundle
docs/developer_notes.md     # 可进入开发者维护文档，按配置决定是否进入 bundle
```

建议基础文件：

- `product.md`：Agent 的产品目标、目标用户、边界；
- `structure.md`：项目结构约定；
- `quality.md`：测试、artifact contract、评审标准；
- `security.md`：权限、connector、数据处理约定。

边界：

- `steering` 只辅助开发，不自动成为 Agent 运行 Prompt；
- 能否进入 submission bundle 必须显式声明；
- 不得包含密钥、用户数据、企业敏感资料。

#### 5.4.5 Hooks 机制要谨慎收缩

Kiro CLI 的 hooks 很强，但我们的产品不应开放任意 hook 破坏治理链路。

建议 P0 只支持受控 hook 点：

| Hook 点 | 用途 | 是否可阻断 |
|---|---|---|
| `before_check` | check 前生成/刷新 schema | 否 |
| `after_check` | 汇总报告、提示修复 | 否 |
| `before_test` | 准备测试 fixture | 否 |
| `after_test` | 生成测试摘要 | 否 |
| `before_bundle` | bundle 前最后一致性检查 | 是 |
| `pre_tool_use` | 自定义工具执行前的本地校验 | 是，但必须受平台策略约束 |
| `post_tool_use` | 工具结果摘要、日志脱敏 | 否 |

限制：

- hook 不得修改权限合成结果；
- hook 不得读取 Token Vault 明文凭据；
- hook 不得跳过平台 builtin 工具边界；
- hook 输出必须进入 trace 或报告；
- CI 中 hook 超时必须失败或降级，不得无限挂起。

#### 5.4.6 自动补全与可发现性

参考 Kiro CLI 的 autocomplete / inline suggestion，建议 DevKit 提供：

- shell completion：zsh / bash / fish；
- 子命令补全：`adk workspace <tab>`、`adk connector <tab>`；
- 项目对象补全：Skill id、Tool id、connector id、profile、workspace id；
- 错误修复建议：命令失败时给出下一步命令；
- `adk explain <error_code>`：解释错误码与修复方式。

#### 5.4.7 Exit Code 与机器可读输出

CI / 平台联动需要稳定 exit code：

| Exit Code | 含义 |
|---|---|
| `0` | 成功 |
| `1` | 一般错误 |
| `2` | 配置或 manifest 错误 |
| `3` | 权限 / connector / auth 错误 |
| `4` | 测试失败 |
| `5` | artifact contract 失败 |
| `6` | bundle 前安全检查失败 |
| `7` | 平台连接或提交失败 |

所有关键命令建议支持：

```text
--output text|json|markdown
--report <path>
--quiet
--verbose
```

### 5.5 TUI 设计思路

TUI 只服务 Terminal Shell 下的 `cwork` 和工程命令，不承载完整 `kiro`。设计目标是“少屏、清楚、可中断、可复制、可落盘”，而不是做一个复杂终端 IDE。

#### 5.5.1 TUI 信息架构

建议固定为 5 个区域：

```text
┌─ Header: project / mode / workspace / profile / quota ─────────────┐
├─ Main: conversation or command progress ───────────────────────────┤
├─ Activity: plan summary / tool calls / checks / artifacts ─────────┤
├─ Alerts: permission / connector / risk / errors ───────────────────┤
└─ Input: prompt / slash command / confirmation ─────────────────────┘
```

Header 始终展示：

- 当前项目；
- 当前 `mode=cwork`；
- 当前 Workspace；
- 当前 profile；
- 当前运行能力档位 `basic/advanced`；
- 测试额度或平台连接状态。

#### 5.5.2 默认折叠，按需展开

学习 Claude / Codex / Kiro 类工具的经验，TUI 默认不展示全部细节，只显示摘要：

- Tool call 默认一行摘要；
- Trace 默认一行摘要；
- Artifact 默认显示文件名、类型、路径；
- 权限确认显示关键参数；
- 详细 JSON、Prompt 渲染、完整日志默认折叠。

建议快捷键：

| 快捷键 | 作用 |
|---|---|
| `Tab` | 在区域间切换 |
| `↑ / ↓` | 移动选择 |
| `Enter` | 展开 / 进入详情 |
| `Esc` | 返回 / 关闭详情 |
| `Ctrl+C` | 中断当前运行，保留 trace |
| `Ctrl+L` | 清屏但保留 session |
| `Ctrl+O` | 展开长输出 |
| `?` | 查看快捷键 |

#### 5.5.3 权限确认设计

高风险动作确认必须清楚显示：

- 工具名；
- 能力权限；
- 关键参数；
- 作用范围；
- 风险说明；
- 本次允许 / 本 Session 同类允许 / 拒绝。

示例：

```text
Confirm action: send_message
Capability: message.send
To: alice@example.com
Attachments: report.pdf
Risk: This sends content outside the workspace.

[1] Allow once   [2] Allow same target in this session   [3] Deny
```

TUI 不允许用户编辑底层权限矩阵，只允许在当前模式范围内做确认。

#### 5.5.4 Connector 授权提示

当工具需要 GitHub / Google 等连接但未授权时，TUI 不要求粘贴 token，而是显示：

```text
Connector authorization required: GitHub Issues
Reason: This Agent needs to create issues in authorized repositories.

Open browser to authorize? [Y/n]
```

授权完成后显示：

```text
Connected: GitHub Issues
Connection: conn_github_default
Consent: bound to this Agent only
```

#### 5.5.5 Cwork 轻量 Plan 展示

`cwork` 可以展示轻量计划摘要，但不做 Kiro 的完整计划树。

建议只展示：

- 当前目标；
- 预计步骤数；
- 当前步骤；
- 阻塞原因；
- 已生成 artifact。

如果用户需要多步骤分布执行、步骤级重跑、文件树和 artifact 预览，应提示切换到 IDE Plugin 的 `kiro`。

#### 5.5.6 Artifact 展示

Artifact 不在 TUI 里做复杂预览，只展示摘要和打开方式：

```text
Artifacts
✓ workspace/output/report.md      markdown   12.4 KB
✓ workspace/output/data.csv       csv        3.2 KB

Commands:
   /artifact open report.md
   /artifact validate
   /handoff kiro
```

复杂 artifact 预览、版本对比、按计划步骤接受/拒绝，应放在 IDE Plugin。

#### 5.5.7 失败与修复提示

所有失败都应给出三层信息：

1. 用户可读原因；
2. 开发者可执行下一步；
3. 错误码。

示例：

```text
Check failed: connector scope is too broad.
Fix: reduce Google Drive scope from drive.full_access to drive.file or drive.readonly.
Error: CONNECTOR_SCOPE_TOO_BROAD

Next:
   adk connector inspect google.drive
   adk explain CONNECTOR_SCOPE_TOO_BROAD
```

#### 5.5.8 TUI 与 IDE Plugin 的边界

TUI 做：

- `cwork` 对话；
- 工程命令进度；
- check / test / bundle 摘要；
- connector 授权入口；
- 权限确认；
- trace 和 artifact 摘要。

TUI 不做：

- 完整 Kiro 计划树；
- 多文件编辑工作台；
- artifact 富预览；
- 复杂 diff / restore UI；
- 多步骤分布执行编排。

这些全部交给 IDE Plugin。

---

## 6. 项目结构修订策略

建议项目结构变化：

```text
my-agent/
├── agent.toml
├── agent.lock
├── prompts/
├── permissions/
├── run_policies/
├── knowledge/
├── tools/
│   ├── builtin/
│   ├── mcp/
│   ├── connectors/
│   └── custom/
├── src/
│   ├── skills/
│   └── agent_tools/
├── tests/
├── evals/
├── artifact_contracts/
├── workspace_fixtures/
├── docs/
│   ├── detail.md
│   ├── examples/
│   ├── tutorials/
│   ├── artifact_samples/
│   ├── faq.md
│   ├── changelog.md
│   ├── known_issues.md
│   ├── risk_disclosure.md
│   └── cost_usage.md
└── .adk/
    ├── runs/
    ├── reports/
    ├── build/
    ├── bundle/
    └── cache/
```

关键调整：

- 增加 `artifact_contracts/`；
- 增加 `tools/connectors/`；
- 将 `workspace/` 改为 `workspace_fixtures/`；
- `.adk/package/` 不出现，改为 `.adk/bundle/`；
- `docs/` 从维护说明扩展为详情页与社区运营素材。

---

## 7. 一期范围结论修订策略

### 7.1 一期必须做建议改为

1. 标准 Agent Package 项目模板；
2. 开发者中心 SaaS 登录与项目库联动；
3. CLI 授权、设备绑定、scope、测试额度查看；
4. `cwork / kiro` 两种模式配置；
5. Terminal Shell 的 `cwork` 联调与工程命令能力；
6. IDE Plugin Shell 的完整 `kiro` 联调能力；
7. 云盘式 Workspace 选择、挂载、版本查看和开发态复现；
8. 初级 / 高级运行能力档位声明；
9. Prompt Stack 与 Prompt 风格管理；
10. Skill 作为 Agent 内置资产；
11. Tool / MCP / connector 接入声明；
12. 按最新权限矩阵收缩后的权限模式；
13. Agent Core 兼容运行；
14. Trace、Plan、Task、Tool 调用、Artifact 记录；
15. Check 体系；
16. Test 体系；
17. Artifact Contract Test；
18. Safety / Trust / TDC 检查；
19. Submission bundle 生成；
20. Submit 与 review status；
21. 开发者反馈 replay 与 update；
22. 区域、合规、合成内容标识和展示素材检查；
23. 身份分层和能力边界。

### 7.2 一期明确不做建议增加

1. Skill 独立分享；
2. Tool 独立分享；
3. Skill / Tool 自动下载；
4. 运行期动态拉取 Skill / Tool；
5. 开放式 Skill / Tool 市场；
6. 本地生成可信正式发布产物；
7. 用户或开发者直接选择具体模型和思考程度；
8. 用户编辑权限矩阵；
9. 开发者修改 builtin 工具权限；
10. P0 企业多角色审批流；
11. 普通用户自由接入任意业务 API；
12. 本地客户端、离线运行或私有化部署。

---

## 8. 建议的修订顺序

如果开始正式改 `devkit产品设计文档总纲.md`，建议按以下顺序：

1. 先改第 1-5 章，统一上位约束、定义、目标、原则和平台位置；
2. 再改第 6 章整体结构，把“发布层”改成“Bundle 与提交层”；
3. 重写 Skill、Tool、Mode、Workspace、Model、Test、发布收口几个冲突最大的章节；
4. 替换第 7 章开发者工作流；
5. 替换第 8 章 CLI 命令心智；
6. 更新第 9 章项目结构；
7. 最后改第 13 章一期范围结论；
8. 全文搜索并替换高风险词：
   - `publish` → `submit` 或说明为 submit alias；
   - `package` → `submission bundle`；
   - `Agent Artifact` 本地生成 → `Agent Package / submission bundle`；
   - `workspace/` → `workspace_fixtures/` 或云端 Workspace mirror；
   - `Mode` → `mode=cwork|kiro` 或 `effective_run_config`；
   - `share` / `fork` / `自动导入` → 删除或改为本地离线导入。

---

## 9. 最终建议

建议本次修订采用“结构性重写 + 局部保留”的方式。

应保留当前总纲中成熟的部分：

- 工程化心智；
- Prompt Stack；
- Skill 目录结构；
- Tool schema 与 Error as Observation；
- Trace 瀑布流；
- check / test / governance；
- 开发测试 provider 不进入正式产物；
- 区域和合规字段。

应重写或明显收缩的部分：

- Skill / Tool 分享与自动导入；
- 发布 / 打包边界；
- Workspace 生命周期；
- Mode 定义；
- Model 模块复杂度；
- 工具权限配置粒度；
- CLI 主命令；
- 开发者旅程；
- 身份分层；
- 开发者中心 SaaS 协同。

一句话修订方向：

> DevKit 不再是一个试图包办开发、运行、分享、打包、发布的本地全能工具，而是一个与开发者中心 SaaS、IDE Plugin 和平台可信 pipeline 协同的 Agent Package 工程化开发、验证、提交和维护工具。
