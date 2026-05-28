# DevKit 总纲与最新 PDR(2) 对齐差异分析

## 1. 结论摘要

本次对比以 `agent-store-overall-pdr(2).md` 为最新上位约束。当前 `devkit产品设计文档总纲.md` 已经覆盖了大量开发者工程化能力，例如项目初始化、Prompt / Skill / Tool / MCP / Knowledge / Permission / Run Policy / Trace / Test / Publish 等模块。但 PDR(2) 相比旧 PDR 出现了几个关键变化，导致当前 DevKit 总纲需要调整：

1. **PDR(2) 明确 Phase 1 以浏览器 SaaS + 云端 Agent Core 为主，DevKit/CLI 是开发工具，不是用户侧运行端。** 当前 DevKit 总纲仍有较强“本地 workspace / 本地运行环境 / 发布包生成”心智，需要改为“本地开发与复现沙盒 + 云端兼容调试 + submission bundle 生成”。
2. **PDR(2) 明确正式 package / build / sign / scan / publish 由平台侧 pipeline 完成。** 当前 DevKit 总纲中的 `publish`、`package`、`build` 语义需要收敛，避免让开发者误以为本地 CLI 生成正式线上发布包。
3. **PDR(2) 将开发者体系拆成“开发者中心 SaaS + DevKit/CLI + 轻量 IDE 插件”。** 当前 DevKit 总纲主要写 CLI，弱化了开发者中心在身份、授权、反馈、轻量编辑、审核状态、收益/运营面板中的主职责。
4. **PDR(2) 的用户旅程核心是 Workspace + Session + Artifact，而 Workspace 是云端、独立、可跨 Agent 复用的对象。** 当前 DevKit 总纲中的 workspace 更像 Agent 项目内本地目录，需要增加“云端 Workspace 镜像 / 拉取 / 同步 / 回放”的开发者适配。
5. **PDR(2) 新增或强化了 VSCode + Kiro / Cowork 两类用户工作模式。** 当前 DevKit 总纲把 Mode 定义为 `prompt_style + permission_profile + run_policy` 的合成结果，与 PDR(2) 中面向用户的工作模式概念冲突。
6. **PDR(2) 对 MCP / 登录态 API / token / scope / per-client consent / STDIO 安全提出更细约束。** 当前 DevKit 总纲已有 MCP 和权限模型，但需要补齐具体安全检查项。
7. **PDR(2) 明确普通用户不理解底层 Prompt、模型、MCP、RAG、工具权限；开发者要提供详情页、风险提示、样例产物、费用/用量说明、更新日志、社区内容等可理解材料。** 当前 DevKit 总纲有发布展示素材检查，但需要更贴近 PDR(2) 的“可信展示 + 社区运营 + 维护者经营”链路。

建议处理方式：**不要推翻当前 DevKit 总纲，而是增加一层“与 PDR(2) 对齐的职责边界修订”**，重点修正发布边界、Workspace/Session 语义、Mode 命名、开发者中心协同、反馈闭环和 MCP/API 安全检查。

---

## 2. PDR(2) 对 DevKit 的最新上位约束

### 2.1 产品形态约束

PDR(2) 明确总体产品形态包含：

- 个人用户 Web 入口
- 企业用户 Web 入口
- 企业管理员 Dashboard
- 内部治理平台
- 开发者 DevKit/CLI
- 云端 Agent Core

并明确：

- 总体产品以云应用为主。
- DevKit/CLI 早期主要服务内部开发者，后续通过邀请制支持受邀内测开发者。
- 正式 `package / build / sign / scan / publish` 由平台侧 pipeline 完成。
- Phase 1 不做本地客户端、离线运行、私有化部署。

对 DevKit 的含义：

> DevKit 一期应定位为“Agent Package 的本地工程化开发、云端兼容调试、校验测试、submission bundle 生成与提交工具”，而不是“本地生成最终线上 Agent Asset 的发布系统”。

### 2.2 开发者角色与账户约束

PDR(2) 明确：

- 统一用户账户是个人侧、社区侧、开发者侧的主账户。
- 同一账户满足条件时开启开发者身份。
- 开发者身份不自动等于公开上架、收益结算或高风险权限。
- CLI 登录授权、设备绑定、token / scope、项目选择、workspace 拉取权限、测试额度、provider 配置都要与开发者中心联动。

对 DevKit 的含义：

> `adk login` 不能只是拿一个开发者 token，而应与开发者中心 SaaS 的 CLI 授权、设备绑定、scope、项目权限、测试额度和审计联动。

### 2.3 开发者旅程约束

PDR(2) 中开发者关键旅程包括：

1. 基于经验定义 Agent 的目标、边界、成功标准和不应做的事情。
2. 按官方指导和模板设计 Prompt、工具、知识库、规则、输出格式和必要 workflow。
3. 为本地测试配置运行资源：认可 API provider 或平台测试算力；使用平台算力时选择统一运行能力档位，不直接选具体模型。
4. 在 Agent Core 兼容环境中测试典型输入、边界情况和失败场景。
5. DevKit 检查 manifest、依赖、网络访问、权限声明、知识文件、样例任务和风险说明。
6. 生成 submission bundle 并提交审核；该提交包不是正式线上发布包。
7. 审核通过后，由平台 pipeline 负责正式 package、build、sign、scan、publish。

对 DevKit 的含义：

> 当前 DevKit 工作流应从“init → run → check → test → publish”调整为“init → run/validate → test → bundle → submit → review status / fix / resubmit”。`publish` 可以保留为用户心智命令，但必须明确只是提交审核或触发平台发布链路，不是本地发布。

### 2.4 用户旅程对 DevKit 的反向约束

PDR(2) 中普通用户旅程分为：

- 计划驱动长线任务：先确认目标、输入资料、阶段步骤、验收标准、风险点，再分阶段执行并交付 artifact。
- 对话驱动短线任务：快速理解、必要追问、少量轮次完成，可转成长线计划模式。
- Workspace 内持续协作：材料、过程、版本、产物持续沉淀，可跨 Agent 复用。

对 DevKit 的含义：

> DevKit 的样例任务、测试夹具、trace、artifact 验证不能只验证“模型回答是否正确”，还要能验证 Agent 在计划驱动和对话驱动两种模式下是否能正确管理 Session、Workspace、Artifact、计划状态、阶段产物、用户确认和结果回溯。

---

## 3. 当前 DevKit 总纲已覆盖且基本对齐的内容

| PDR(2) 要求 | 当前 DevKit 总纲覆盖情况 | 评价 |
|---|---|---|
| 标准化 Agent 工程项目 | 已有 `agent.toml`、目录结构、模板、CLI 心智 | 基本对齐 |
| Prompt、Skill、Tool、Knowledge、Model、Workspace 模块化 | 已有完整积木层 | 基本对齐 |
| Skill 作为 Agent 内置资产，随 Agent 提交、审核、更新 | 已明确 Skill 在 `src/skills/`，不做独立市场 | 对齐 |
| MCP / custom tool 需要声明、注册、权限、测试、审核 | 已有统一 callable registry、权限元数据和导入锁定 | 大体对齐，但安全细节不足 |
| 开发者自带 API provider 不进入线上产物 | 已在模型模块和 manifest 规则中提及 | 对齐，但需强化为硬检查 |
| 运行能力声明而非用户侧直接模型选择 | 已有运行能力声明、线上平台路由 | 基本对齐 |
| 权限治理、HIL/HIT、风险等级、审计 | 已有能力权限、风险等级、控制策略 | 基本对齐 |
| Trace、成本、工具调用、错误、TDC 记录 | 已有细粒度 tracing 和 jsonl 落盘 | 对齐，但需适配云端 trace 摘要 |
| Feedback replay / link / maintenance | 已有反馈闭环轻量命令 | 方向对齐，但职责应让位于开发者中心 SaaS |
| 中国大陆 / 国际版字段 | 已预留区域字段、数据驻留、工具/模型差异 | 基本对齐 |

---

## 4. 主要冲突与缺口

### 4.1 发布边界冲突：DevKit 不应生成正式线上发布包

**PDR(2) 最新约束**

- DevKit 本地 build 的边界是生成用于审核的 `submission bundle`。
- 正式 Agent Package 的 build、sign、scan、publish，以及最终可上架 Agent Asset 的生成由平台侧 pipeline 完成。

**当前总纲问题**

- `adk publish` 在当前总纲中承担“提交到平台发布链路”“发布准备”“触发云端构建”等语义，整体还可接受，但部分表述容易被理解为本地 CLI 完成发布。
- `adk package` 和 `.adk/build/` 的边界需要更明确：只能是本地中间产物和审核输入，不能是正式发布包。

**适配建议**

1. 将 `publish` 文案改为：`submit` 或 `publish submit`，明确“提交审核 / 提交 submission bundle”。
2. 增加 `adk bundle`：生成 submission bundle。
3. 增加 `adk submit`：上传 submission bundle 并进入审核。
4. 增加 `adk review status` / `adk review logs`：查看审核状态、失败原因、平台构建日志。
5. 明确 `adk build` 只生成本地校验中间产物，不能作为线上包安装。

### 4.2 Workspace 语义冲突：当前 DevKit 过于本地目录化

**PDR(2) 最新约束**

- Workspace 是浏览器 SaaS 中独立于 Agent 和 Session 的云盘文件夹。
- 一个 Workspace 可以被多个 Agent 的多个 Session 复用。
- Workspace 保存输入资料、协作内容、中间文件、最终产物、历史版本和隐式 Git 变更。

**当前总纲问题**

- 当前总纲中的 `workspace/` 更像 Agent 项目下的本地测试目录。
- “用户文件可直接上传到 `workspace/input/`”这类表述容易被理解为用户侧本地工作区，而 PDR(2) 中用户文件首先进入云端 Workspace。

**适配建议**

1. 将 DevKit 项目内 `workspace/` 重命名语义为 `local_workspace_fixture/` 或说明其为“开发态本地 workspace 镜像 / 测试夹具”。
2. 增加 `adk workspace pull <workspace_id>`：在权限允许范围内拉取平台侧 Workspace 摘要、脱敏文件、artifact、trace 引用。
3. 增加 `adk workspace mirror`：将云端 Workspace 镜像成本地复现沙盒。
4. 增加 `adk replay --workspace <workspace_id> --session <session_id>`：用于问题复现。
5. 在 manifest 中区分：
   - Agent 内置知识与模板资产
   - 本地测试夹具
   - 云端 Workspace 输入
   - 用户任务动态资料

### 4.3 Mode 概念冲突：用户工作模式 vs DevKit 内部运行配置

**PDR(2) 最新约束**

- 用户在 Session 正式开始前选择或确认工作模式，例如 VSCode + Kiro 模式或 Cowork 模式。
- 不同模式对应不同交互流程、界面组织和任务编排方式。

**当前总纲问题**

- 当前 DevKit 将 `Mode` 定义为 `prompt_style + permission_profile + run_policy` 的合成结果。
- 这会与 PDR(2) 的用户可见工作模式混淆。

**适配建议**

1. 保留 `prompt_style`、`permission_profile`、`run_policy`，但不再把三者直接命名为产品级 `Mode`。
2. 新增 `interaction_mode` 或 `work_mode`：`kiro` / `cowork` / 后续扩展。
3. 将当前 `.adk/build/effective-mode.json` 改名为 `.adk/build/effective-run-config.json`。
4. manifest 中明确：
   - `default_work_mode`
   - `supported_work_modes`
   - `default_prompt_style`
   - `default_permission_profile`
   - `default_run_policy`
5. `adk run` 支持 `--work-mode kiro|cowork`，并在 trace 中记录该模式如何影响计划、确认、artifact 和 UI 流程。

### 4.4 开发者中心 SaaS 协同缺口

**PDR(2) 最新约束**

开发者中心 SaaS 负责：

- 开发者资料
- 项目 / Agent 列表
- CLI 授权
- submission 记录
- 审核状态
- 反馈收件箱
- 收益面板
- 活动入口
- 轻量编辑和运营管理

**当前总纲问题**

- 当前 DevKit 总纲更像纯 CLI 产品总纲，对开发者中心 SaaS 只间接提及。
- 缺少 CLI 与 SaaS 的职责分工。

**适配建议**

1. 在 DevKit 总纲中新增“开发者中心协同层”。
2. 明确 CLI 负责：本地工程化开发、运行、测试、bundle、submit、日志拉取、复现。
3. 明确 SaaS 负责：身份、授权、项目列表、轻量编辑、审核流、反馈收件箱、收益与运营。
4. 新增 CLI 授权对象：device、token、scope、project、workspace read permission、test quota。
5. 新增命令：
   - `adk auth status`
   - `adk auth refresh`
   - `adk project link`
   - `adk quota status`
   - `adk submission list`
   - `adk submission status <id>`

### 4.5 轻量 IDE 插件缺口

**PDR(2) 最新约束**

- 针对 VSCode + Kiro 模式，平台提供轻量 IDE 插件。
- 插件用于测试 Kiro 模式下的 Session 启动、Workspace 挂载、模式切换、日志查看和结果回传。
- 插件复用 DevKit、测试算力和 Agent Core 的同一能力模型。

**当前总纲问题**

- 当前总纲强调“终端优先，不做重型 IDE”，这与 PDR(2) 不冲突。
- 但缺少“轻量 IDE 插件作为 Kiro 模式联调入口”的必要描述。

**适配建议**

1. 在“不做重型 IDE”下补充：一期需要轻量 IDE 插件，但仅用于 Kiro 模式联调，不承担完整 IDE/低代码职责。
2. 插件能力范围限定为：项目识别、Session 启动、Workspace 挂载、work mode 切换、trace/log 查看、artifact 回传。
3. 插件不引入独立运行链路，不绕过 DevKit 和 Agent Core。

### 4.6 Knowledge / RAG 配置过度暴露

**PDR(2) 最新约束**

- 平台侧自动完成资料导入、解析、切分、索引、混合检索、排序和引用。
- 用户、企业员工和开发者不需要直接理解底层索引。
- 开发者只配置少量与 Agent 行为相关的知识参数，例如用途、适用场景、优先级、更新方式、是否要求引用、语言或文件类型限制。

**当前总纲问题**

- 当前 Knowledge 模块写了召回数量、过滤规则、重排策略等底层配置。
- 这可能让 DevKit 产品心智变成 RAG 调参工具，不符合 PDR(2) 的低配置方向。

**适配建议**

1. 将底层检索策略从 P0 开发者配置中下沉为平台内部能力或高级实验配置。
2. DevKit P0 只保留：知识来源、用途、适用 Skill、是否要求引用、优先级、文件类型、区域/权限边界。
3. `adk check` 重点检查知识文件是否存在、是否授权、是否含敏感信息、是否声明引用策略、是否进入 submission bundle。

### 4.7 Builtin tools 清单与 PDR(2) 不完全一致

**PDR(2) 最新约束**

早期 builtin tools 候选包含：

- Web search
- Web fetch
- Workspace file read/write
- File upload / parsing
- Document generation / export
- Table / structured data handling
- Knowledge / RAG retrieval
- User confirmation / approval
- User answer questions / selections
- Controlled command / code execution
- Tool trace / cost metering

**当前总纲问题**

- 当前 DevKit 将文件上传解析、文档导出、表格处理、结构化转换排除在 P0 原子工具之外，建议由输入预处理或自定义工具承接。
- PDR(2) 已将这些列为早期 builtin tools 候选，至少需要 DevKit 能声明、校验、测试和 trace 它们。

**适配建议**

1. 更新 builtin tools 最小候选清单，增加：
   - `builtin.file_parse`
   - `builtin.document_export`
   - `builtin.table_process`
   - `builtin.tool_trace_meter`
2. 可以保留“不是所有候选都是 Phase 1 首批交付”的优先级，但 DevKit manifest/schema 应预留。
3. 对这些 builtin tools 同样要求权限、成本、trace 和风险字段。

### 4.8 MCP / 登录态 API 安全检查不足

**PDR(2) 最新约束**

MCP 安全需要防范：

- confused deputy
- session hijacking
- local MCP server compromise
- token passthrough
- STDIO transport 泄露
- audience / resource 绑定缺失
- per-client consent 缺失
- session ID 被当作认证凭据

**当前总纲问题**

- 当前总纲已有 MCP 解析、auth、token 刷新、权限矩阵，但没有明确上述安全威胁模型和检查项。

**适配建议**

1. 在 `adk mcp inspect` 和 `adk check` 中新增安全检查：
   - token 是否有 `audience/resource/scope/expiry/tenant/user` 绑定
   - 是否存在 token passthrough
   - 是否声明 per-client consent
   - session id 是否被误用为凭据
   - STDIO command 是否固定来源、版本、hash 或签名
   - 环境变量、启动参数、stdout/stderr 是否可能泄露 secret
2. 对登录态 API 工具新增连接器范式字段：
   - auth flow
   - consent scope
   - revoke URL / revoke capability
   - callback handling
   - cost / fee disclosure
   - risk actions

### 4.9 反馈闭环职责需重新分配

**PDR(2) 最新约束**

反馈分为三类：

1. 公开社区反馈：评论、讨论、问答、评价。
2. 私密详细反馈：关联 Agent 版本、workspace、artifact、trace 摘要、工具调用、RAG 引用、错误码、用户期望，经脱敏后转交开发者。
3. 平台举报：隐私、安全、严重违规、法律风险、下架诉求等由平台处理。

开发者中心 SaaS 是私密详细反馈的主要处理入口，DevKit 用于复现、修复和版本更新。

**当前总纲问题**

- 当前总纲中 `adk feedback pull/replay/link` 容易让 CLI 成为反馈处理主入口。
- 缺少公开反馈、私密反馈、平台举报三分法与权限脱敏边界。

**适配建议**

1. 在 DevKit 中明确：反馈收件箱和状态流转以开发者中心 SaaS 为主。
2. CLI 只提供复现辅助：`feedback replay`、`workspace pull`、`trace fetch`、`fix link`。
3. CLI 拉取内容必须是最小必要、脱敏后的调试上下文。
4. 增加反馈状态枚举：已收到、处理中、需要补充信息、已修复、已随版本发布、无法复现、转交平台治理、拒绝修复并说明原因。

### 4.10 运行预算与自动化停止需要成为 manifest / run_policy 硬要求

**PDR(2) 最新约束**

- 每个 Agent Asset 必须声明默认运行预算。
- 包括最大迭代次数、最大连续运行时长、最大工具调用次数、最大外部 API 调用次数、最大 token / 成本、工具 timeout、失败重试次数、高风险动作次数等。
- 开发者只能更严格，不能绕过平台、会员、企业策略或工具策略上限。

**当前总纲问题**

- 当前 run_policy 已有预算字段，但范围不够完整，且没有明确“manifest 必填 + hard limit + 不可绕过上层策略”。

**适配建议**

1. 将运行预算提升为 `agent.toml` 或 `run_policies/` 的必填检查项。
2. 增加预算字段：
   - max_turns
   - max_tool_calls
   - max_external_api_calls
   - max_high_risk_actions
   - max_handoffs / sub_tasks
   - max_cost
   - max_runtime_seconds
   - tool_timeout_seconds
   - max_retries
3. `adk check` 校验预算是否缺失、是否超出平台/企业/会员策略上限。
4. `adk run` 模拟 soft warning、hard stop 和部分结果交付。

### 4.11 可信展示与社区运营素材不足

**PDR(2) 最新约束**

Agent 详情页需要聚合：

- 官方说明
- 维护者更新
- 精选教程
- 真实案例
- 产物展示
- 用户评价
- 问答
- 相关合集
- 风险提示
- 费用说明
- 开发者信息
- 内容来源标识

**当前总纲问题**

- 当前总纲已有详情页素材、风险提示、更新日志、维护者说明，但没有完整覆盖社区内容来源、教程/案例/产物展示、问答、合集、商业披露、维护者运营素材。

**适配建议**

1. 在 `docs/` 或 `metadata/` 中增加发布展示与社区素材结构：
   - `docs/detail.md`
   - `docs/examples/`
   - `docs/tutorials/`
   - `docs/artifact_samples/`
   - `docs/faq.md`
   - `docs/changelog.md`
   - `docs/known_issues.md`
   - `docs/risk_disclosure.md`
   - `docs/cost_usage.md`
2. `adk check` 检查素材完整性、来源标识、隐私脱敏和商业披露。

### 4.12 合成内容标识缺口

**PDR(2) 最新约束**

- 对 AI 生成或辅助生成的 artifact，保存、下载、复制、导出或发布前必须经过生成合成内容标识处理。
- 中国大陆版支持显式标识、隐式标识、文件元数据或水印，并记录标识状态。

**当前总纲问题**

- DevKit 总纲中未显式要求 artifact 输出声明合成内容标识策略。

**适配建议**

1. 在 manifest 增加 artifact 标识策略字段。
2. `adk check` 检查目标区域为中国大陆时是否声明合成内容标识方式。
3. `adk run` 在本地 artifact 模拟输出中记录标识状态。

---

## 5. 按用户旅程倒推的 DevKit 适配清单

### 5.1 Journey 1：计划驱动长线任务

DevKit 需要适配：

- Agent 模板中支持计划型任务样例。
- `adk run --work-mode kiro` 模拟先确认计划再执行。
- 测试用例支持目标、输入资料、阶段步骤、验收标准、风险点。
- Trace 中必须记录 plan created / updated / blocked / completed。
- Artifact 测试应验证阶段产物、最终产物、引用来源和待核对点。
- 权限测试覆盖偏离计划、高风险动作、关键信息缺失时的用户确认。

### 5.2 Journey 2：对话驱动短线任务

DevKit 需要适配：

- `adk run --work-mode cowork` 模拟短线对话。
- 支持轻量追问、快速输出、保存为 artifact。
- 支持从对话模式切换到计划模式的测试夹具。
- 检查 Agent 是否在短线任务中不过度启动重流程。

### 5.3 Journey 3：开发者构建与验证 Agent

DevKit 需要适配：

- 初始化模板必须引导开发者填写目标、边界、成功标准、不应做的事。
- `adk provider` 或 `adk quota` 支持认可 API provider 与平台测试算力两种开发资源。
- 使用平台算力时选择运行能力档位，而不是具体模型。
- `adk check` 检查 manifest、依赖、网络访问、权限声明、知识文件、样例任务、风险说明。
- `adk bundle` 生成 submission bundle。
- `adk submit` 提交审核。
- `adk submission status/logs` 查看审核状态和失败原因。

### 5.4 Journey 4：企业 Agent 上线

DevKit 需要适配：

- Agent manifest 支持企业专属版本、公共标准版本、可定制版本的标识。
- 支持企业权限、企业知识、企业工具、审计要求和试点范围声明。
- `adk check --profile enterprise` 检查企业空间权限、数据边界、审计字段、成本说明。
- 支持导出给企业管理员查看的能力说明、数据来源、工具权限、安全审核和使用成本摘要。

### 5.5 Journey 5：企业经验公共化

DevKit 需要适配：

- 支持公共化候选 bundle：脱敏、重命名、边界重定义、来源授权、复用范围。
- `adk share inspect/verify` 增加企业上下文脱敏检查。
- Skill / Tool / Knowledge 模板导出时必须去除客户名称、企业数据、内部流程细节和未经授权上下文。

### 5.6 Journey 6：开发者持续维护

DevKit 需要适配：

- 与开发者中心反馈收件箱联动。
- 支持从反馈生成本地复现任务。
- 支持按 Agent 版本、trace 摘要、工具错误、RAG 引用问题复现。
- 支持修复后关联版本更新说明和反馈状态。
- `adk test` 支持将已确认问题转成回归用例，但 LLM 结果类问题不强制作为自动判分样例。

### 5.7 Journey 7：登录态 API 智能入口

DevKit 需要适配：

- 增加 connector / app API tool 模板。
- 支持认证流程、scope、token 刷新、回调、撤销、费用、风险动作声明。
- 强制 per-client consent。
- `adk check` 对登录态 API 做安全与隐私专项检查。
- 对所有关键访问、写入、发送、删除、审批动作生成审计字段。

### 5.8 Journey 8：未来本地客户端

DevKit 需要适配：

- 当前只预留 Agent Asset、Workspace、权限模型、工具声明、Agent Core capability 的端云一致边界。
- 不应把一期 DevKit 写成面向终端用户的本地客户端运行系统。

### 5.9 Journey 9：反馈、风险处置和持续改进

DevKit 需要适配：

- CLI 只处理进入开发者的私密详细反馈的复现与修复。
- 平台举报、安全、隐私、企业数据问题默认进入平台治理流。
- 所有反馈上下文必须权限检查和脱敏。
- 修复结果能关联版本、FAQ、风险声明或更新日志。

### 5.10 Journey 10 / 11：社区内容与维护方经营

DevKit 需要适配：

- 发布素材结构要覆盖教程、案例、产物展示、FAQ、问答种子、更新日志、已知问题、风险提示、费用说明。
- `adk check` 做素材完整性、来源标识、商业披露、隐私脱敏检查。
- 支持维护方更新说明、路线图、模板更新和风险提示随版本提交。

---

## 6. 建议修改当前 DevKit 总纲的优先级

### P0：必须马上改，否则与 PDR(2) 冲突

1. **发布边界**：明确 DevKit 只生成 submission bundle，正式 package/build/sign/scan/publish 由平台 pipeline 完成。
2. **Workspace 语义**：区分云端 Workspace 与本地开发 fixture / mirror。
3. **Mode 命名**：将用户工作模式 `work_mode` 与内部 `prompt_style / permission_profile / run_policy` 分开。
4. **开发者中心协同**：补充 SaaS 与 CLI 分工，尤其是 CLI 授权、submission、反馈收件箱、轻量编辑。
5. **运行资源**：明确平台测试算力选择运行能力档位，不直接选择具体模型；自带 provider 只用于开发调试且不得进入 bundle。
6. **MCP/API 安全**：补齐 token audience/resource、per-client consent、STDIO、session hijacking 等检查。
7. **运行预算**：将 max turns、tool calls、API calls、cost、timeout、retry 等作为硬性 manifest / run_policy 检查。

### P1：应尽快补齐，支撑开发者旅程闭环

1. `adk bundle` / `adk submit` / `adk submission status` 命令心智。
2. 轻量 IDE 插件与 Kiro 模式联调边界。
3. 反馈三分法和 DevKit replay 边界。
4. 详情页、社区内容、更新日志、示例产物、费用说明等素材结构。
5. 合成内容标识策略。
6. 企业版本、公共标准版本、可定制版本、企业专属版本字段。
7. 企业经验公共化候选、脱敏和重审流程。

### P2：可作为后续增强，但需要预留接口

1. 订阅专属 Agent 试点的开发者字段与平台固定订阅档位绑定。
2. 激励计划、收益归因、结算状态在开发者中心展示。
3. 端云一致的未来本地客户端 capability。
4. 更复杂的社区运营素材和创作者活动入口。

---

## 7. 建议的新 DevKit 工作流

当前总纲的 8 步工作流建议改成以下 10 步：

1. **开发者中心启用开发者身份**
   - 统一账户下开通开发者身份。
   - 授权 CLI 设备、scope、项目权限和测试额度。

2. **`adk login` / `adk project link`**
   - 绑定开发者中心项目。
   - 获取 CLI token、scope、测试额度和允许访问的 workspace / submission 范围。

3. **`adk init`**
   - 选择模板：计划驱动、对话驱动、企业交付、登录态 API 连接器、Skill-heavy、Knowledge-heavy 等。
   - 初始化目标、边界、成功标准、不应做的事、样例任务和风险声明。

4. **配置 Agent Package**
   - Prompt、Skill、Tool、Knowledge、运行能力、权限、预算、work mode、区域、展示素材。

5. **配置开发测试运行资源**
   - 认可 API provider 或平台测试算力。
   - 平台测试算力按能力档位选择。
   - 检查 provider 不进入 bundle。

6. **`adk run` / IDE 插件联调**
   - `--work-mode kiro|cowork`
   - 云端 Agent Core 兼容行为或本地兼容沙盒。
   - 记录 trace、artifact、预算、权限、工具调用。

7. **`adk check` / `adk test`**
   - 检查 manifest、依赖、权限、网络、MCP、知识、样例任务、风险、预算、区域、展示素材。
   - 测试典型输入、边界情况、失败场景和治理边界。

8. **`adk bundle`**
   - 生成 submission bundle。
   - 包含 manifest、Skill、Tool 声明、内置知识、样例任务、测试报告、风险说明、展示素材、区域声明。
   - 不包含开发者自带 provider 密钥、本地调试凭据、用户数据、企业未授权资料。

9. **`adk submit` / 开发者中心审核流**
   - 上传 submission bundle。
   - 查看审核状态、失败原因、平台构建日志。
   - 审核通过后由平台 pipeline 完成正式 package/build/sign/scan/publish。

10. **上线后维护**
   - 开发者中心查看公开反馈、私密详细反馈和运营数据。
   - DevKit 拉取脱敏复现包，执行 replay、修复、回归测试。
   - 提交新版本，更新说明、FAQ、风险提示和反馈状态。

---

## 8. 需要纳入 DevKit 总纲的新增命令建议

在保留 6 个主命令心智的基础上，建议新增或调整：

### 主命令层

| 命令 | 建议语义 |
|---|---|
| `adk login` | 登录统一账户并绑定开发者身份 / CLI 授权 |
| `adk init` | 初始化 Agent Package 工程 |
| `adk run` | 在 Agent Core 兼容环境中本地/云端试跑 |
| `adk check` | 静态校验、风险校验、bundle 前校验 |
| `adk test` | 自动化测试、边界测试、回归测试 |
| `adk bundle` | 生成 submission bundle |
| `adk submit` | 提交审核，不等于正式发布 |

### 协同命令层

| 命令 | 建议语义 |
|---|---|
| `adk auth status` | 查看 CLI token、scope、设备绑定状态 |
| `adk project link` | 绑定开发者中心项目 |
| `adk quota status` | 查看测试算力/运行额度 |
| `adk submission status` | 查看提交审核状态 |
| `adk submission logs` | 查看审核失败原因和平台日志 |
| `adk workspace pull` | 拉取有权限的云端 workspace 摘要或脱敏镜像 |
| `adk trace fetch` | 拉取脱敏 trace 摘要 |
| `adk feedback replay` | 基于反馈包复现问题 |
| `adk review fix` | 将修复与审核失败项或反馈项关联 |

---

## 9. 对当前总纲的具体修订建议

建议在 `devkit产品设计文档总纲.md` 中增加或修改以下章节：

1. **1.1 上位约束与参考关系**
   - 明确 `agent-store-overall-pdr(2).md` 为最新上位产品约束。
   - 删除或降级与旧 PDR 双端运行冲突的表述。

2. **5. DevKit 在整个平台中的位置**
   - 增加“开发者中心 SaaS + DevKit/CLI + 轻量 IDE 插件”的三者分工。

3. **6.1 工程底座层**
   - 明确 `agent.toml` 是 Agent Package 工程入口，不是最终 Agent Asset。
   - 增加 `submission bundle` 概念。

4. **6.1.4 / 6.1.5 Workspace**
   - 改写为“本地 workspace fixture / cloud workspace mirror”。
   - 增加云端 Workspace 拉取、镜像、复现边界。

5. **6.2.6 Mode 模块**
   - 将当前 Mode 改为 `effective_run_config`。
   - 新增用户可见 `work_mode`：Kiro / Cowork。

6. **6.2.4 Tool / MCP**
   - 增加登录态 API connector 范式。
   - 增加 MCP 安全威胁模型和检查项。
   - 更新 builtin tools 候选清单。

7. **6.2.2 Knowledge**
   - 降低底层 RAG 参数暴露，改为高层知识用途与引用策略配置。

8. **6.3 运行与观测层**
   - 增加 Session、Workspace、Artifact、work mode、budget stop、synthetic content label 的 trace 字段。

9. **6.4 运维质量层**
   - 将反馈闭环改为开发者中心为主、DevKit 复现为辅。
   - 增加公开反馈 / 私密详细反馈 / 平台举报三分法。

10. **6.5 发布收口层**
    - 将“发布”改为“submission bundle 生成与审核提交”。
    - 明确正式发布由平台 pipeline 完成。

11. **7. 开发者核心工作流**
    - 调整为 10 步新工作流。

12. **8. CLI 产品心智**
    - 增加 `bundle` / `submit` / `submission status`。
    - 弱化或重命名本地 `publish`。

13. **9. 推荐项目结构**
    - 增加 `docs/detail.md`、`docs/examples/`、`docs/tutorials/`、`docs/artifact_samples/`、`docs/risk_disclosure.md`、`docs/cost_usage.md`。
    - 将 `workspace/` 标注为本地测试夹具，不等于用户云端 Workspace。

---

## 10. 最终判断

当前 DevKit 总纲的“工程化工具链”方向仍然正确，且大部分底层模块设计比 PDR(2) 更细，可以作为实现展开基础。但需要用 PDR(2) 重新校准三个核心边界：

1. **产品边界**：DevKit 服务开发者，不是用户侧运行产品；用户侧运行在浏览器 SaaS + 云端 Agent Core 中完成。
2. **发布边界**：DevKit 生成 submission bundle 并提交审核；正式包和上架资产由平台 pipeline 生成。
3. **协同边界**：开发者中心 SaaS 是身份、授权、审核、反馈、轻量编辑和运营的主入口；DevKit/CLI 是工程开发、联调、验证、复现和大版本维护的工具。

只要把这三个边界修正，当前总纲可以较好承接 PDR(2) 的开发者旅程，并进一步补齐用户旅程对 DevKit 的反向要求。