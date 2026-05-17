1. 文档定位
本文档是《Agent Store 正式技术架构文档》的配套组件规格说明，目标是把正式架构中的逻辑分层进一步拆解为可实现、可分工、可验收的系统组件说明。
本文档聚焦：
- 组件清单与职责边界
- 组件间接口与调用方向
- 输入/输出契约
- 安全边界与故障语义
- 部署位置（本地 / 云端 / 沙箱内外）
- 实施优先级与演进方向
本文档不承担以下职责：
- 不展开 Run 内部状态迁移细节
- 不定义完整数据库表结构
- 不提供 API 全量字段级协议
这些内容由《运行时状态机 / 数据模型文档（Runbook + Schema）》承接。

---
2. 组件设计原则
2.1 分层原则
平台采用四层结构：
1. 开发者层（Developer Layer）：DevKit、SDK、构建输入与本地调试。
2. 供应链层（Supply Chain Layer）：构建、签名、发布、验证。
3. 控制平面层（Control Plane）：策略、审批、审计、状态、模型与出口治理。
4. 执行平面层（Data Plane）：受控运行 Agent、执行工具、提交 Observation 与 Checkpoint。
2.2 设计不变量
组件设计必须满足以下不变量：
1. 平台控制“可执行内容”，运行时控制“执行方式”。
2. 所有高风险能力必须经过策略评估。
3. 所有副作用执行必须进入审计与重放控制链路。
4. 沙箱内不得直接持有高权限凭证。
5. 所有外部内容必须进入受控证据通道，不得直接成为高优先级指令。
6. 默认拒绝，显式放行。
2.2A 任务交付契约不变量
除权限与审批外，系统还必须满足以下交付不变量：
1. 每个 Run 必须可绑定一个可解析的 Task Delivery Contract（TDC）；
2. 每次工具执行前，除 Policy 决策外，还必须进行 Contract 级判断；
3. 每个工具结果在进入最终交付层前，必须经过发布资格判断；
4. 所有写行为必须同时满足权限允许与 TDC 允许；
5. TDC 校验器不可用时，不得默认放行高风险交付；
6. 开发者扩展的交付类型必须挂靠在平台根类型之下，不得绕过平台风险语义。
2.3 组件分类方式
本文档将组件分为以下六类：
- Developer Tooling Components
- Build & Registry Components
- Client Components
- Control Plane Components
- Runtime Components
- Storage & Knowledge Components

---
3. 顶层组件总览
3.1 组件总表
暂时无法在飞书文档外展示此内容

---
4. Developer Tooling Components
4.1 DevKit CLI
4.1.1 组件定位
DevKit CLI 是开发者侧的统一入口，负责将 Agent 项目的创建、调试、测试、打包与上传收敛为标准流程。
4.1.2 主要职责
1. 初始化标准目录结构。
2. 管理开发环境与锁文件。
3. 加载 prompts / tools / knowledge / manifest。
4. 运行本地语义测试（L1）。
5. 触发本地生产近似验证（L2）。
6. 导出可提交的构建输入。
7. 解析 pyproject.toml 并生成开发态锁文件
8. 使用 DevKit 托管 Python 解释器同步项目环境
9. 导出 pylock.toml 与带 hashes 的 requirements 安装输入
10. 检查本地环境与锁文件、目标平台兼容性是否偏离
4.1.3 输入/输出
输入
- 开发者源码目录
- agent.yaml
- prompt assets
- tool modules
- kb 资产
- 依赖描述文件
- pyproject.toml
- uv.lock / pylock.toml
- build config
输出
- 本地测试报告
- build manifest 草案
- resolution lock
- 可上传的构建输入包
- python dependency manifest 草案
- requirements.txt with hashes（可选导出）
4.1.4 约束
1. DevKit 不承诺完全复制生产沙箱边界。
2. DevKit 必须明确区分 L1 与 L2/L3 结果。
3. DevKit 输出不得直接跳过平台构建流程进入生产运行时。

---
4.2 Python SDK / Tool SDK
4.2.1 组件定位
SDK 负责把开发者实现的工具映射成平台可识别的 ToolSpec，并与 Rust Core 形成清晰边界。
4.2.2 主要职责
1. 提供 @tool 风格声明式工具注册。
2. 从函数签名生成 input schema。
3. 建立 registry。
4. 提供 dispatcher。
5. 屏蔽 WASM / hostcall / ABI 细节。
6. 对接内核执行接口（如 command exec、kernel call）。
7. 标注工具模块是否允许进入 compiled subset，并输出 Python 依赖兼容性声明。
4.2.3 接口边界
SDK 不负责：
- 最终权限决策
- 审批逻辑
- 审计落盘
- 网络策略执行
- 高风险命令的最终放行
这些能力必须由 Core / Policy / Runtime 托管。
4.2.4 输入/输出
输入
- 工具函数定义
- 类型注解
- 权限与风险元数据
输出
- ToolSpec
- registry entries
- 标准化 ToolResult

---
5. Supply Chain Components
5.1 Build Pipeline
5.1.1 组件定位
Build Pipeline 是开发者输入到可分发 AgentPackage 之间的唯一可信构建入口。
5.1.2 主要职责
1. 校验 source dependency declaration
2. 验证开发态锁文件
3. 冻结构建时依赖
4. 冻结运行时依赖
5. 构建或收集目标平台 wheels
6. 生成 wheelhouse / 预装依赖资产
7. 执行静态扫描
8. 执行 smoke test
9. 构建 package
10. 生成 SBOM
11. 签名与附加 provenance
12. 发布到 registry
5.1.3 阶段划分
- Validate
- Freeze Deps
- Freeze Tools
- Static Scan
- Smoke Test
- Package Assemble
- Sign
- Attach Provenance
- Publish
5.1.4 失败语义
以下任一失败都必须阻断发布：
- manifest 校验失败
- lock 不完整
- tool registry 冻结失败
- smoke test 失败
- 签名失败
- provenance 生成失败（按安全级别至少阻断“可安装等级”发布）
5.1.5 Python 依赖冻结输出
- build dependency lock ref
- runtime dependency lock ref
- python_dependency_manifest
- wheelhouse ref
- platform variants ref

---
5.2 Artifact Registry
5.2.1 组件定位
Artifact Registry 存储可分发工件与其附属引用物。
5.2.2 存储对象
1. Core Runtime Artifact
2. DevKit Artifact
3. AgentPackage Artifact
4. Signature
5. Provenance
6. SBOM
7. 安全扫描报告
5.2.3 关键要求
1. 支持按 digest 拉取。
2. 支持 referrers / 关联引用物查询。
3. 不允许生产运行时依赖可变 tag 作为真实信任依据。

---
5.3 Verification Service / Verifier
5.3.1 组件定位
Verifier 负责在安装或启动前验证工件真实性与完整性。
5.3.2 主要职责
1. digest 校验
2. 签名验证
3. provenance 验证
4. 验证结果写入审计
5. Python ABI / platform compatibility 校验
6. selected dependency variant 审计写入
5.3.3 输入/输出
输入
- artifact digest
- signature ref
- provenance ref
输出
- verified / rejected
- verification metadata
- audit event

---
6. Client Components
6.1 Desktop App
6.1.1 组件定位
Desktop App 是本地安装、运行、审批、工作区授权与审计查看的主入口。
6.1.2 主要职责
1. 安装 Core / Runtime 依赖。
2. 安装 AgentPackage。
3. 拉起或连接本地控制平面。
4. 选择 Mode。
5. 发起 Session / Thread / Run。
6. 展示审批 UI。
7. 管理工作区授权。
8. 展示结果与产物。
9. 展示审计与导出入口。
6.1.3 内部分层
非特权主应用
- UI
- 商店
- 会话编排
- 普通更新
特权辅助进程
- 安装底层运行时
- 启停系统服务
- 最小化执行特权动作
6.1.4 关键约束
1. UI 进程不得长期持有过宽权限。
2. 特权动作必须可审计。
3. 工作区挂载授权必须经过用户显式选择。

---
6.2 Web App
6.2.1 组件定位
Web App 承接商店发现、云运行、审批与结果查看。
6.2.2 主要职责
1. Agent 发现 / 购买 / 启动。
2. 云端 Session 管理。
3. 审批交互。
4. 文件上传 / 下载。
5. 运行状态展示。
6. 审计与产物查看。
6.2.3 一致性要求
与 Desktop 保持以下语义一致：
- Mode
- 工作区概念
- 审批语义
- Run 状态展示
- Artifact 交付方式
7. Control Plane Components
7.1 Policy Service
7.1.1 组件定位
Policy Service 是所有高风险能力的确定性守门组件。
7.1.2 主要职责
1. 接收结构化 Intent。
2. 综合 mode、tool risk、session override、grant、budget、environment policy 做决策。
3. 输出 ALLOW / ASK / DENY。
4. 返回 reason code、条件、预算扣减建议、审批 payload。
7.1.3 输入
- tool intent / state transition intent
- Session mode
- visible tool metadata
- risk meta
- grants
- budget snapshot
- environment constraints
7.1.4 输出
- decision
- reason_code
- approval_payload（如需要）
- budget_delta
- idempotency requirements
7.1.5 故障语义
不可用时默认 DENY。
TDC 相关职责补充
Policy Service 的输入中应增加 contract context，包括：
- delivery_contract_ref
- root_delivery_type
- effect_class
- semantic_scope tags
Policy Service 不负责解释完整 TDC，但必须在策略评估时感知当前任务交付边界，以避免出现“权限允许但任务语义不允许”的误判。

---
7.2 Contract Validator / Delivery Validator
7.2.1 组件定位
Contract Validator / Delivery Validator 负责对 Run 绑定的 Task Delivery Contract（TDC）进行解释、校验与执行，是 Policy Service 的平行控制组件。
7.2.2 主要职责
1. 解析平台内置与开发者受限扩展的 TDC；
2. 校验 tool intent 是否与 TDC 一致；
3. 校验工具副作用是否落在允许的 effect policy 内；
4. 校验 Observation 是否只能保留为内部 evidence；
5. 校验 final text / artifact / report / table / draft 是否具备发布资格；
6. 输出 contract decision，并将结果写入审计与 checkpoint 语义链路。
7.2.3 输入
- run_id
- delivery_contract_ref
- root_delivery_type
- semantic_scope tags
- tool_call / effect intent
- normalized observation
- candidate final delivery / candidate artifact metadata
7.2.4 输出
- ALLOW
- DENY
- TRANSFORM
- REQUIRE_REVIEW
- contract reason codes
- release eligibility metadata
7.2.5 关键约束
1. 不得仅依赖模型自评判断是否满足契约；
2. 对 mime / extension / path / domain / effect class 的约束应优先使用确定性校验；
3. 对语义范围判断可引入审核器，但不得替代平台硬规则；
4. 不可用时默认拒绝高风险交付。

---
7.3 Consent Broker
7.3.1 组件定位
Consent Broker 负责把 ASK 转化为用户可理解、可批准、可撤销的授权流程。
7.3.2 主要职责
1. 生成 ApprovalRequest。
2. 支持 once / run / session / TTL 授权。
3. 生成 Grant。
4. 记录批准 / 拒绝 / 修改参数。
7.3.3 输出对象
- approval request
- grant
- audit records
7.3.4 故障语义
不可用时不得自动放行 ASK 请求。

---
7.4 Session Store
7.4.1 组件定位
Session Store 是所有业务状态的统一读写入口。
7.4.2 主要职责
1. 保存 sessions / threads / runs / checkpoints 元数据。
2. 管理状态迁移。
3. 提供恢复所需读取能力。
4. 管理导出 / 导入 / 备份 / 恢复。
7.4.3 边界约束
1. 沙箱不直接持有数据库 root 权限。
2. Session Store 负责隔离 schema 变化对运行时的影响。
7.4.4 故障语义
不可用时停止执行，避免无状态继续跑动。
TDC 相关职责补充
Session Store 必须支持保存和读取：
- session 默认 delivery contract 偏好（可选）
- run 级 delivery_contract_ref
- contract state / contract override metadata
- delivery validation status

---
7.5 Audit Store
7.5.1 组件定位
Audit Store 保存 append-only 审计事件流。
7.5.2 主要职责
1. 记录工具调用、审批、验证、checkpoint、网络访问等事件。
2. 支持按时间范围、Agent、Session、User、Domain 导出。
3. 支持企业审计视图。
7.5.3 故障语义
按安全等级可选择中止执行，但不得无痕运行。
TDC 相关职责补充
Audit Store 必须新增以下最小事件类型支持：
- CONTRACT_BOUND
- CONTRACT_DECISION
- EFFECT_BLOCKED
- DELIVERY_TRANSFORMED
- DELIVERY_VALIDATED
- DELIVERY_REJECTED

---
7.6 Model Gateway
7.6.1 组件定位
Model Gateway 是沙箱访问模型能力的唯一合法入口。
7.6.2 主要职责
1. 管理 provider credentials。
2. 路由模型请求。
3. 执行预算、速率限制与配额控制。
4. 记录模型调用审计。
5. 根据 mode / policy 执行模型选择与降级策略。
7.6.3 关键约束
1. 沙箱不持有 provider key。
2. 调用通过短期令牌、工作负载身份或 mTLS 完成。

---
7.7 Egress Proxy
7.7.1 组件定位
Egress Proxy 是唯一对外网络出口。
7.7.2 主要职责
1. 执行域名 allowlist / denylist。
2. 可选执行 method / path 限制。
3. 记录网络审计。
4. 与 Policy Service 配合实现网络权限治理。
7.7.3 关键约束
1. 工具和子进程不能绕过该代理直接联网。
2. NetworkPolicy 的作用是确保“只能与代理通信”，而不是取代代理的业务决策。

---
7.8 Mount Broker
7.8.1 组件定位
Mount Broker 管理挂载式工作区的授权、路径约束与审计。
7.8.2 主要职责
1. 路径白名单管理。
2. canonical path 校验。
3. symlink 逃逸防护。
4. 签发 mount grant。
5. 默认只读。
6. 审计记录。
7. revoke / TTL。
7.8.3 风险定位
它不是默认路径，而是 Mounted Workspace 模式下的受控例外守门器。

---
7.9 MCP Server Registry
7.9.1 组件定位
MCP Server Registry 负责管理 MCP server 的身份、能力缓存、信任级别与策略绑定。
7.9.2 主要职责
1. 记录 server_id、transport、auth、trust_level。
2. 管理 capability cache。
3. 跟踪 capability hash。
4. 管理 server 级默认策略与 Session 绑定。
7.9.3 关键约束
1. 新发现的 MCP 工具不能默认自动进入可见工具集。
2. capability 变化必须进入审计与复审流程。

---
8. Data Plane Components
8.1 Runtime Scheduler / Run Engine
8.1.1 组件定位
Run Engine 是 Agent Loop 的执行核心，按 super-step 驱动模型调用、工具执行、Observation 提交与 Checkpoint 写入。
8.1.2 主要职责
1. 组装上下文。
2. 发起模型调用。
3. 解析意图。
4. 调用 Policy Gate。
5. 调度工具执行。
6. 标准化输出。
7. 写入 checkpoint。
8. 判断终止条件。
8.1.3 输入/输出
输入
- Session state
- Thread history summary
- visible tool set
- mode
- budget snapshot
- evidence pack
输出
- model outputs
- gate decisions
- tool executions
- observations
- checkpoint refs
- run state transitions
TDC 相关职责补充
Run Engine 必须负责：
1. 在 Run 创建时绑定 delivery contract；
2. 在每个 super-step 中将 contract context 传入模型上下文、Gate 判断与执行链路；
3. 在 finalization 阶段触发 delivery validate；
4. 在 contract violation 时决定 DENY、TRANSFORM、ASK 或 REQUIRE_REVIEW 的后续流程；
5. 将 contract decision 写入 checkpoint 与 thread event。

---
8.2 Tool Execution Adapter Layer
8.2.1 组件定位
Adapter Layer 为各类工具提供统一执行接口和统一结果标准化。
8.2.2 子适配器
1. Builtin Tool Adapter
2. Python Tool Adapter
3. MCP Tool Adapter
4. Command Exec Adapter
5. Retrieval Adapter
8.2.3 统一契约
无论底层工具来源如何，输出都必须统一为：
- status
- summary
- data
- errors
- artifacts
- truncation info
- security flags
TDC 相关职责补充
Tool Adapter 不仅负责执行适配，还必须负责 effect-aware 标准化：
1. 将工具结果映射到标准 effect class；
2. 对 artifact 候选执行 mime / extension / storage path / write mode 校验；
3. 为 Observation 标注 publishability、security flags、release constraints；
4. 对不满足 TDC 的结果禁止直接进入 released artifact 层。

---
8.3 Command Exec Subsystem
8.3.1 组件定位
Command Exec 提供受控命令执行能力，是代码/数据处理类 Agent 的高风险基础能力。
8.3.2 主要职责
1. 执行 allowlist 命令。
2. 强制结构化 program + argv[]。
3. 注入资源约束。
4. 控制 cwd / env。
5. 记录 stdout/stderr 摘要与 artifacts。
6. 执行进程树清理。
8.3.3 禁止事项
1. 不暴露任意 shell。
2. 不允许无策略直连宿主机命令空间。
3. 不允许绕过 Policy Service。

---
8.4 Checkpoint Manager
8.4.1 组件定位
Checkpoint Manager 负责在关键边界持久化恢复点，并提供回放 / 恢复控制。
8.4.2 主要职责
1. 在规定时机写入 checkpoint。
2. 记录 state snapshot ref。
3. 记录 idempotency anchors。
4. 支持 replay / resume。
8.4.3 关键约束
1. 副作用工具必须绑定 idempotency key。
2. 恢复时命中相同 key 不得重复执行副作用。
TDC 相关职责补充
Checkpoint Manager 必须保存：
- contract hash
- latest contract decision
- denied effect refs
- release eligibility snapshot
- final delivery validation status
  
其目的是保证 Run 在恢复、重试或 replay 时，不会因丢失契约状态而重新放行已被拒绝的副作用。

---
9. Storage & Knowledge Components
9.1 Postgres + pgvector
9.1.1 组件定位
作为统一状态与向量存储底座。
9.1.2 承载范围
- sessions
- threads
- runs
- checkpoints
- audit metadata
- kb metadata
- vector index metadata
9.1.3 关键约束
1. 本地 PGDATA 位于应用私有目录。
2. 不将活跃 PGDATA 放入云同步目录。

---
9.2 KB Retrieval Service
9.2.1 组件定位
负责执行多层知识库检索，并把结果组装为可引用、可审计的证据包。
9.2.2 主要职责
1. 分层检索：Session → User → Agent。
2. 融合、去重、排序。
3. 输出来源链。
4. 将内容标注为 Evidence Channel。
9.2.3 输出契约
- snippets
- sources
- confidence hints
- truncation policy

---
9.3 KB Index Builder
9.3.1 组件定位
负责构建、更新和维护向量索引。
9.3.2 主要职责
1. 预计算 Agent KB 索引。
2. 构建或延迟构建 Session KB 索引。
3. 处理 TTL、清理与重建。
9.3.3 运行模式适配
- Fully Offline：优先本地 embedding 或关键词检索。
- Restricted / Private / Cloud：允许受控远程 embedding。

---
10. 跨组件调用关系
10.1 安装链路
1. Client 请求安装 Agent。
2. Verifier 拉取 artifact 与 referrers。
3. Verifier 校验 digest / signature / provenance。
4. Registry 提供工件。
5. Client / Runtime 装载成功后写入审计。
10.2 运行链路
1. Client 发起 Run。
2. Session Store 创建 Run，并绑定 `delivery_contract_ref`。
3. Run Engine 组装上下文与 contract context，请求 Model Gateway。
4. Run Engine 解析 Intent，先请求 Policy Service，再请求 Contract Validator。
5. 如任一结果为 ASK / REQUIRE_REVIEW，则通过 Consent Broker 发起审批或复核。
6. 允许后，Adapter Layer 执行工具。
7. Tool Result 标准化后进入 Observation，并执行 observation-level contract check。
8. Checkpoint Manager 写 checkpoint，并保存 latest contract decision。
9. 若产生 candidate final delivery / candidate artifact，则执行 Delivery Validate。
10. Session Store 更新 Run 状态与 release metadata。
11. Audit Store 写入 policy / contract / effect / delivery 审计事件。
10.3 网络链路
1. Run Engine / Tool Adapter 需要外部 HTTP。
2. Policy Service 先决策。
3. 允许后通过 Egress Proxy 发送。
4. 结果返回后经标准化进入 Observation。

---
11. 故障语义矩阵
暂时无法在飞书文档外展示此内容


---
12. 实施优先级
12.1 P0 组件
- DevKit CLI
- Python SDK / Tool SDK
- Build Pipeline
- Artifact Registry
- Verifier
- Desktop App / Web App 基础能力
- Policy Service
- Consent Broker
- Session Store
- Audit Store
- Model Gateway
- Egress Proxy
- Run Engine
- Tool Adapter Layer
- Command Exec Subsystem
- Postgres + pgvector
- Checkpoint Manager
12.2 P1 组件
- Mount Broker
- MCP Server Registry
- KB Index Builder 完整策略
- 企业审计导出增强
- L2/L3 环境自动验证组件
12.3 P2 组件
- 更细粒度 Policy DSL
- 工具搜索与按需 schema 注入
- 自动灰度与回滚控制器
- 更强的多租户配额体系

---
13. 总结
系统组件规格的核心不是枚举模块名称，而是把“谁负责什么、谁绝不能负责什么”说清楚。
Agent Store 的关键工程价值在于以下三点：
1. 供应链组件确保“运行的东西是可信的”。
2. 控制平面组件确保“允许的行为是可治理的”。
3. 执行平面组件确保“每一步执行都可恢复、可审计、可约束”。
如果这三类组件边界混乱，平台最终会退化为：
- 构建不可信
- 执行不可控
- 事故不可追溯
因此，本文档要求所有后续 API、Schema、部署设计与工程任务分解，都必须服从本文定义的组件边界。