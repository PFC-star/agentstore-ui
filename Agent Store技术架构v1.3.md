1. 文档定位
本文档定义 Agent Store 的正式技术架构，覆盖以下内容：
- 平台目标与非目标
- 运行模式定义
- 角色、信任边界与威胁模型
- Artifact 与供应链体系
- Runtime 执行与沙箱隔离模型
- Policy、工具与网络出口治理
- 本地状态、会话存储与知识库架构
- DevKit、构建发布与测试体系
- 审计、可观测性与故障安全策略
本文档面向以下对象：
- 平台架构设计者
- Core Runtime 开发者
- DevKit / Build Pipeline 开发者
- Desktop / Web 客户端开发者
- 企业部署与安全治理人员

---
2. 目标、非目标与一等约束
2.1 核心目标
Agent Store 的核心目标是构建一个可分发、可本地运行、可治理的 Agent 平台，使开发者可以交付 AgentPackage，终端用户可以在本地或受控环境中安装并运行 Agent。
系统目标包括：
1. 可分发：平台可将开发者提交的 Agent 项目构建为不可变、可验证、可回滚的 AgentPackage。
可回滚：这意味着平台能够将 AgentPackage 恢复到之前的版本。如果某个版本的 AgentPackage 发布后出现了问题或错误，平台允许用户回滚到先前一个已验证且稳定的版本。这种能力通常依赖于平台为每个 AgentPackage 分配一个摘要来确保其不可变性，一旦构建并发布后，就可以通过此摘要来标识和回滚到该版本。
可验证：每个 AgentPackage 必须经过平台的验证过程，确保其真实性和完整性。这通常包括通过 签名、Provenance（溯源）以及 SBOM（软件物料清单） 等技术手段来证明该软件包未被篡改，且来自可信的源头。验证过程确保每个 AgentPackage 可以追溯到其开发者和构建流水线，避免供应链攻击。
2. 可本地运行：用户可在桌面端或企业环境中本地安装并执行 Agent（包含 Core + Agent Package）。
3. 可治理：所有工具调用、外部访问、状态变更与构建产物可被约束、审计、恢复与追溯。
约束：
对所有操作和行为进行明确限制，确保只有符合安全、合规和策略要求的操作被允许。例如，平台对工具调用、外部网络访问等都设置了严格的规则和权限控制，防止不合规的行为发生。
审计：
所有关键操作和决策都会被记录在审计日志中，包括工具执行、网络请求、策略评估等。审计日志确保了操作的可追溯性，便于事后检查和合规审核。
恢复：
恢复指的是在出现故障或异常情况下，平台能够根据 checkpoint（检查点）信息将系统恢复到某个安全的状态。这确保在系统故障时，用户可以通过回滚和恢复机制迅速恢复到正常运行状态，不会丢失重要数据或操作。
追溯：
追溯能力意味着平台能够追溯到每个 Agent 的来源、构建过程、执行记录以及所有的输入和输出。这样即使出现安全事件或错误，也可以追溯到具体的操作源头，从而定位问题并进行修复。
4. 开发者友好：为开发者提供可离线调试、快速迭代、与生产运行时语义尽量一致的 DevKit。
DevKit 主要是为开发者提供的工具包，用于开发和调试 Agent 项目，具体功能包括：
可离线调试：
开发者可以在没有互联网连接的环境下，使用 DevKit 工具进行本地调试。平台为开发者提供完整的开发工具链，确保他们可以在无外部依赖的情况下进行调试和开发，而不受网络环境限制。
快速迭代：
DevKit 设计上支持快速开发和调试，开发者能够在本地迅速修改代码、调试问题、运行测试并将其交付到平台。它帮助开发者在短时间内测试、验证和调整 Agent 的行为。
与生产运行时语义尽量一致：
DevKit 不仅仅是一个调试工具，它应尽量模拟生产环境中的运行时语义。这样，开发者可以在开发阶段尽量避免与生产环境不一致的行为和配置问题。例如，DevKit 会使用与生产环境类似的工具集、配置、接口等，确保在本地开发过程中不会引入在生产环境中无法复现的错误。
5. 企业可接入：支持企业内网部署、私有模型接入、私有知识系统接入与策略治理。
2.2 非目标
以下内容不属于本阶段的核心目标：
1. 不追求开发环境与生产隔离环境的完全底层等价。
生产隔离环境：真实用户实际使用系统的运行环境。也就是软件真正对外提供服务、处理真实业务和真实数据的环境。与开发环境、测试环境或其他非生产环境（如预发布环境、QA 环境等）隔离的专门环境，用于承载 生产系统或 生产级应用。疑问：开发环境是程序员写代码的地方，生产环境是用户真正用产品的地方。那开发环境和生产环境怎么会完全底层等价？
2. 不默认允许 Agent 直接访问宿主机或外部互联网。
3. 不将云同步目录视为数据库活跃数据目录的标准方案。
前端（客户端应用）需要：使用应用私有目录存数据库
客户端可以：自动选择安全目录、不让用户自定义数据库路径、或检测路径是否在同步目录
4. 不将第三方 prompt、resource 或工具输出自动视为可信控制输入。
即便这些内容来自外部来源，平台不会假设它们是可靠的，必须经过验证或审批，才能被用作平台的输入或进行控制操作。
5. 不以可用性为由在控制面故障时默认放松安全边界。
前端：UI 不自动绕过审批或策略；后端：控制服务故障时默认 DENY / fail-secure
2.3 一等约束
以下约束属于系统级不变量：
1. 默认拒绝，显式放行。
2. 平台控制可执行内容，运行时控制执行方式。
3. 所有外部输入均视为不受信任。
4. 所有外部网络访问必须经受控出口。
5. 所有高风险能力必须经策略评估，并可要求用户批准。
6. 所有可执行 Artifact 必须可验证、可追溯、可按摘要锁定。
7. 所有副作用执行必须可审计、可恢复、可重放控制。
2.4 任务交付契约（Task Delivery Contract, TDC）—— 重点
Agent Store 引入 Task Delivery Contract（TDC） 作为 Run 级一等约束对象，用于限制一次任务“最终允许交付什么语义对象”，以及“允许产生什么副作用产物”。
TDC 的目标不是保证模型一定正确，也不是单纯约束输出格式，而是保证：
1. Agent 最终只能交付被任务允许的语义类型；
2. 工具读写行为只能落在被契约允许的效果边界内；
3. 外部网页、RAG、MCP resource、工具原始返回、模型中间推断即使被读取，也不自动具备发布资格；
4. 所有越界交付尝试必须被阻断、降级、要求审批或进入审计。
TDC 属于系统级安全边界的一部分，不得仅以 prompt 约定实现，必须由运行时与控制面协同执行。
TDC 不替代 Policy Service：
- Policy Service 负责判断“这个动作能不能做”；
- TDC 负责判断“即使能做，也只能交付成什么”。
TDC 应至少覆盖以下维度：
- Delivery Type：根交付类型，如 answer.summary、artifact.report、artifact.table、action.email_draft、action.file_write；
- Semantic Scope：允许回答什么、不允许回答什么；
- Effect Policy：允许哪些写行为、允许哪些产物类型、哪些副作用必须禁止或审批；
- Release Policy：哪些内容可以进入最终用户可见交付层，哪些只能保留在内部 evidence / observation 层。
平台必须提供通用 TDC 根类型与默认模板；开发者可在平台根类型之下进行受限扩展，但不得绕过平台风险语义与副作用分类。

---
3. 运行模式定义
“离线”不是单一概念，系统必须将运行模式显式建模为一等公民，因此定义多种运行模式
3.1 Fully Offline（完全离线模式）
定义：
- 不允许访问公共互联网或外部控制平面。
- 不依赖远程 LLM、远程 embedding 服务、远程 HTTP 工具。
- 所有能力必须由本地模型、本地索引、本地工具、本地审计存储完成。
约束：
- 若某 Agent 的部分能力依赖远程服务，则这些能力在运行时必须被显式禁用。
- 用户界面必须准确显示该 Agent 在完全离线模式下的能力退化情况。
原型负责：
1）新建任务页
要能让用户明确看到自己选的是“完全离线”。
2）Agent 详情页
要显示：
- 支持完全离线 / 不支持完全离线
- 在离线模式下哪些能力会降级
3）运行页
要体现：
- 当前模式：完全离线
- 联网相关能力不可用
4）失败态 / 灰置态
不能让用户点了才报错。
最好提前灰掉并提示：
- 当前模式下不可用
- 该能力依赖远程服务
3.2 Restricted Network（受限联网模式）
定义：
- 运行主体在本地。
- 允许外部访问，但仅限经策略批准并通过统一出口代理的外部流量。
适用场景：
- 本地运行 + 调用受控 LLM 网关
- 本地运行 + 使用受限 HTTP 工具
- 本地运行 + 使用远程 embedding 服务
原型负责：
1）模式说明
不是“可以联网”，而是“受限联网”。
2）联网审批感知
某些动作可能会出现：
- 请求访问外部资源
- 等待审批
- 已被策略拦截
3）能力提示
例如：
- 已启用远程模型能力
- 外部访问受企业/平台策略控制
*3.3 Private Network / On-Prem（企业内网模式）
定义：
- 运行主体部署于企业本地或私有云环境。
- 仅允许访问企业内网资源、私有模型、私有知识系统。
- 可禁止访问公共互联网。
原型负责：
1）模式标签
不要只写“企业模式”，更好的是：
- 企业内网模式
- 私有部署模式
2）资源说明
在这个模式下要告诉用户：
- 可访问企业内部资源
- 公网访问可能已禁用
3）审批和策略文案
企业版里很多动作会被企业策略控制，所以页面要有：
- 受企业策略管理
- 当前访问范围限于企业内网
3.4 Cloud（云端托管模式）
定义：
- Agent 运行于云端受控环境。
- 用户通过 Web 或客户端中访问。
- 工作区语义、审批语义、审计语义应与本地保持一致。
原型负责：
1）不要让核心交互完全不同
例如：
- 本地版有审批，云端版没有
- 本地版有工作区，云端版没概念
这样会很乱。
2）要有“当前运行位置”的感知
例如：
- 本地运行
- 云端托管运行
但不要让这件事打断主流程太多。
3.5 模式切换原则
运行模式切换必须满足：
1. Mode 是 Session / Agent 安装配置中的显式字段。
2. Mode 会影响： 
  - 网络策略
  - 可见工具集
  - *模型网关路由
  - *知识库检索策略
  - 用户审批默认值
3. AgentPackage 必须声明其支持模式并*可带有审核后的自定义模式
原型负责：
把 Mode 做成显式对象 
方案 A：安装时配置
用户安装 Agent 时选择默认模式
方案 B：新建任务时配置
用户每次发起任务时选择模式
更现实的做法通常是：
- 安装时有默认模式
- 新建任务时允许切换
1）模式切换后，能力要跟着变
比如：
- 离线模式下搜索工具灰掉
- 企业内网模式下公网搜索不可用
- 受限联网模式下可以申请联网审批
2）模式切换后，页面提示也要变
不能只改后台行为，不改 UI 提示。

---
4. 角色与生命周期
这套系统里都有哪些人/模块参与，以及一个 Agent 从“被开发出来”到“被用户运行”经历了什么过程。

---
4.1 角色
系统主要角色如下：
1. Developer：开发 Agent 项目并提交到平台。
2. Platform Build System：接收开发者项目并构建、测试、签名、发布 Artifact。
3. Registry / Artifact Store：存储 AgentPackage、签名、SBOM、provenance 等。
4. Desktop / Web App：用户侧安装、运行、审批与查看审计的入口。
5. Local / Cloud Control Plane：执行策略评估、审批管理、会话存储、审计存储、模型代理、出口代理。
6. Runtime Data Plane：在沙箱内实际运行 Agent。
7. End User / Enterprise Admin：使用、审批、审计与治理 Agent 执行。
4.2 开发者生命周期
1. 开发者创建 Agent 项目。
2. 使用 DevKit 本地运行与调试。
3. 平台接收源码 / zip / repo 提交。
4. Build Pipeline 验证、冻结依赖、冻结工具注册表、执行测试、构建 AgentPackage。
5. 平台为构建产物签名并附加 provenance / SBOM。
6. 发布到 Artifact Registry。
原型：
普通用户视角
关心：
- 安装
- 发起任务
- 看结果
- 审批
- 看历史
管理员视角
关心：
- 策略
- 来源
- 审计
- 模式
- 风险控制
4.3 local用户生命周期
1. 用户安装 Desktop App 或接入企业部署环境。
2. App 确保本地运行时、容器底座、Core 镜像和状态存储就绪。
3. 用户通过版本或 digest 安装 Agent。
4. App 验证签名与来源后加载 AgentPackage。
5. 用户启动 Session / Thread / Run。
6. Agent 在沙箱中执行，所有工具调用经过统一 Gate。
7. 检查点、审计日志、产物与状态写入本地存储。
原型：
商店页、安装页的产品表达：
- 已验证来源
- 已通过平台构建
- 可信发布版本
页面流程：
安装客户端
  ↓
安装 Agent
  ↓
验证 Agent
  ↓
创建任务
  ↓
运行 / 审批
  ↓
得到结果
  ↓
查看历史 / 审计

---
5. 信任边界与威胁模型
整份文档的“安全底线”。
5.1 威胁模型原则
本平台默认运行不受信任的代码与不受信任的输入。必须假设以下对象都可能恶意或被污染：
- 开发者提交的代码、依赖、提示词与工具声明
- 用户输入与用户上传文件
- 外部网页、API、MCP 服务返回内容
- 第三方模型输出
- 远程 prompt/resource 模板
系统不能因为“看起来正常”就默认信任。
对原型：
1）不要默认说“已安全”
除非经过验证。
2）外部来源内容要标注来源
不要做成“系统自己知道的事实”。
3）审批、校验、验证这些步骤不能省略
因为这不是多余流程，而是系统设计核心。
系统不能以“开发者善意”或“外部内容正常”为安全前提。
5.2 核心信任边界
边界 A： Developer ⇄ Platform Build System
要求：
- 平台将开发者提交视为不受信任输入。
- 平台不直接将开发者原始提交作为运行时输入。
- 运行时只接受平台构建并签名的 AgentPackage。
原型：
安装页、商店页要体现：
- 来源验证
- 版本可信
- 已签名
边界 B： Runtime ⇄ Host Machine
要求：
- 宿主机文件系统、用户目录、系统命令、密钥、系统服务均为高敏资源。
- 任何对宿主机的访问必须通过中介层完成。
- Agent 不应直接继承宿主机原生权限。
原型：
要在文件授权、工作区、命令执行这些页面里体现：
- 受控访问
- 只读默认
- 写入需审批
- 不直接访问宿主机敏感目录
边界 C： Sandbox ⇄ External Services
要求：
- 沙箱内不持有 provider API key。
- 沙箱只通过短期令牌或工作负载身份访问控制面。
- 所有外部服务访问必须经模型网关或出口代理。
原型：
不要让用户误以为：
- Agent 自己保存了各种云服务密钥
- Agent 可以自由接第三方服务
合适的表达是：
- 外部访问经受控出口
- 模型调用经平台网关
- 运行时使用短期授权
边界 D： Sandbox ⇄ State Store
要求：
- 沙箱不直接拥有数据库 root 访问能力。
- 业务状态通过 Session Store / KB Store / Audit API 间接访问。
- Schema migration、导出导入、备份恢复由状态服务统一管理。
原型：
留出这些“风险落点”的交互空间：
- 验证
- 审批
- 只读默认
- 来源提示
- 审计
- 错误中止
5.3 主要威胁类别
系统需重点防御：
1. 供应链污染-边界A应对
2. 恶意工具调用-Policy Gate 应对  
3. 宿主机越权访问 -边界 B + gVisor 应对
4.  Agent 绕过出口代理直接访问外网-边界 C + NetworkPolicy 应对
5. 利用 DNS 查询或子进程偷传数据  -边界 C + 沙箱隔离应对   
6. prompt / resource 注入  -边界 D + TDC 应对
7. 数据库活跃目录损坏或不一致恢复  -边界 D + Checkpoint 应对 
8. 审计缺失导致不可追溯 -Audit Store 应对  
9. 控制面故障导致默认放行  -fail-secure 原则应对 
5.4 为什么需要任务交付契约
仅有工具权限控制并不足以保证 Agent 的安全。
即使某个工具调用经过策略批准、某段外部内容被允许读取、某个模型输出结构合法，系统仍可能出现以下风险：
1. final answer 结构合法，但语义越界；
2. final 文本被限制，但中间工具已写出不应生成的文件、脚本、补丁或 API 请求；
3. 外部 web / RAG / MCP 内容混入最终交付，造成来源漂移；
4. 多源低敏信息被聚合为高敏推断或个人画像；
5. 间接提示注入诱导模型生成超出任务边界的行动意图。
因此，Agent Store 必须在“权限是否允许”之外，再增加一层“任务交付语义是否允许”的控制。
该控制由 TDC 提供，其核心思想是：
- 证据层可以宽；
- 交付层必须窄；
- 允许知道更多，不代表允许交付更多；
- 允许读取，不代表允许发布；
- 允许规划，不代表允许落地副作用。
原型：
运行页
可以展示过程摘要，但不是所有中间结果都能进结果页。
结果页
只能展示被允许交付的内容。
审批弹窗
有些审批不是审批“能不能执行工具”，而是审批“能不能把这个结果正式交付”。
过程详情页
可以给用户或管理员看证据摘要，但要和最终结果分层。

---
2. 顶层架构概览【整个系统由哪些大块组成，它们怎么配合。】
- 控制层：负责策略、审批、审计、模型路由与网络出口治理。
- 数据层：负责实际执行 Agent、调用工具、提交观察结果与写入检查点。
6.1 高层组件
开发者侧
- DevKit【开发者的工作台。】
写 Agent
调试 Agent
本地测试
打包准备提交
- Agent Project【开发者写的源代码项目。】
这还不是用户能安装的东西。它只是“原材料”。这个区分很重要，因为原型里不要把：开发者项目和正式安装包混为一谈，经过build pipeline之后，可以变为AgentPackage
平台侧
- Build Pipeline【它把开发者交上来的原材料，变成正式可安装成品。】
检查格式、冻结依赖、运行测试、打包、签名、生成追溯信息
- Artifact Registry【正式成品仓库。】
已经构建好的 Agent 安装包
可供用户下载安装的版本
- Signature / Provenance Store【成品的身份证 + 出厂记录仓库。】
它记录：
这个包是不是平台签发的
是谁构建的
用什么构建的
构建过程能不能追溯
用户侧 / 企业侧（这块感觉有点混乱，没有和什么东西对应上）
- Desktop App / Web App
- Local / Enterprise Control Plane【控制】
  - 这是控制层的核心，负责：策略评估、审批管理、会话状态存储、审计存储、模型代理、出口代理。后面 Section 14 会详细展开这 7 个子组件。
- Runtime Cluster【执行】
  - Agent 实际在这里运行——在沙箱里执行，工具调用都从这里发出。
- Local State Store 【存储】
  - 存储 Session、Thread、Run、Checkpoint、知识库等所有需要持久化的状态。
6.2 顶层逻辑流
【开发者先把 Agent 做出来，平台把它做成可信成品，用户下载后在受控环境里运行，运行过程中所有动作都被管理和记录】
1. Developer 使用 DevKit 开发与测试 Agent。
开发者先在自己的开发工具里把 Agent 做出来。
2. Platform Build Pipeline 构建 AgentPackage 并附加签名与 provenance。
平台工厂把它加工成正式安装包，并附上可信证明。
3. User App 拉取或旁路安装已签名 AgentPackage。
用户从商店安装，或者通过企业侧分发安装。
4. App 验证工件后将其装载进 Runtime。
安装前先验货，确认没问题再加载运行。
5. Runtime 在 gVisor 沙箱内执行 Agent。
Agent 不是直接在用户电脑上裸跑，而是在受控隔离环境里跑。
6. 所有工具调用经 Policy Gate 决策。
Agent 想读文件、发请求、调工具，不是想做就做，要先过规则。
7. 所有网络访问经统一出口代理。
联网不能偷偷绕过平台，必须统一经过平台允许的通道。
8. 所有状态写入经 Session Store / Audit Store 落盘。
任务过程和操作记录都要被保存，方便恢复和审计。

---
7. Artifact 模型与供应链体系 
用户安装的那个 Agent 包，到底是什么东西？里面装了什么？怎么证明它没被篡改？
安装、更新、版本、可信、安全提示这些产品能力怎么设计。
7.1 Artifact 类型
系统定义四类核心 Artifact。
Artifact 直译是"工件"，在这里就是构建出来的、可以被存储和分发的文件包。
  类比：
- 写了一段 Java 代码 → 编译出来的 .jar 文件就是 Artifact
- 写了一个 Docker 应用 → 构建出来的镜像就是 Artifact
  在 Agent Store 里，Artifact 就是经过平台构建、签名、可以被安装运行的各种包。

7.1.1 Core Runtime Artifact 
平台自己提供的运行底座，类似IOS系统
内容：
- Rust Core Runtime
- 固定基础镜像        
- Python Hosted Runtime 适配层
- 内置工具与一般工具 Runtime 适配层
- 兼容性与版本声明
特性：
- 由平台维护
- 以容器镜像形式分发
- 必须以 digest pinning 方式引用
用户安装的不只是 Agent，还隐含依赖一个“运行环境版本兼容关系”。
所以原型上要考虑：
- 是否显示“需要 Runtime 版本 x.x”
- 安装前是否检查兼容性
- 不兼容时怎么提示
7.1.2 DevKit Artifact 
给开发者用的开发工具包，类似Xcode
如果有开发者生态，这部分会对应：
开发者文档入口
本地测试工具
打包上传入口
内容：
- Rust CLI 
- 嵌入式或托管式 Core Runtime 
- Python runtime  embedding / hosting 层：pyo3
- Python 工具开发 SDK
- 本地调试、测试、打包能力
特性：
- 面向开发者本地使用
- 尽量复刻生产语义
- 不承诺完全复制生产沙箱边界
- Python 工具可运行（*可编译）

7.1.2A Python 依赖管理职责
开发者开发时用到的 Python 依赖，必须在开发阶段就被明确记录和锁定；运行时不能临时上网装包。
DevKit 是 Source Package 中 Python 依赖解析、锁定、同步与本地构建的唯一受支持入口。
Python 依赖必须以 pyproject.toml作为声明源；开发态锁文件由 DevKit 生成并维护；Build Pipeline 在发布时重新验证锁文件并物化为平台认可的冻结依赖资产。
Runtime 不进行在线依赖解析、版本选择或源码构建，只装载已验证的 wheelhouse、预装 site-packages 或等价冻结资产。
7.1.3 AgentPackage Artifact
内容建议固定为（*具体以开发设计为准）：
- agent.yaml
   包含：
  - 名称、版本、描述
  - 支持哪些运行模式（Offline / Cloud 等）
  - TDC 声明（允许交付什么、不允许交付什么）
  - 权限需求（需要哪些工具权限）
  - 知识库配置
  - 这个文件是平台审核的核心依据，也是用户在商店详情页看到的信息来源。
- tool_registry.json
  - 声明这个 Agent 用到哪些工具、每个工具的调用方式、参数格式。
  - 这个文件在构建时被"冻结"——构建完成后不能再改。运行时 Policy Gate 会对照这个文件来判断工具调用是否合法。
- resolution_lock.json
  - 记录这个 Agent 依赖的所有外部库、工具、模型的精确版本和摘要（digest）。？？？
- prompts/
- tools/
- kb/（可选）
- kb_index.bundle（可选）
  - 如果开发者给 Agent 配了知识库（比如一批文档），这里存的是向量化后的索引，方便 Agent 做 RAG 检索。
- Python wheelhouse/ 或预装 site-packages/
- python_dependency_manifest.json
- build_dependency_lock 引用
- platform_variant_manifest.json（当包含平台相关依赖时）
- build_manifest.json  资源索引清单
- provenance statement 引用  
特性：
- 不可变
每个版本应该可唯一识别
用户可以看到版本信息
安装后内容不能被“热改成别的东西”而不提示
- 可签名
原型：
安装页可以有“已验证来源”
企业版可显示“可信发布者”
- 可离线安装
原型：
可能存在“本地导入安装包”
企业可能有“旁路安装”入口
- 可按 digest 回滚【版本出问题时能退回旧版。】
7.1.4 Referrer Artifacts
贴在安装包外面的证明文件。
附加在主体 digest 上：
- Signature
- SLSA provenance ：溯源记录
- SBOM
- 安全扫描报告
普通用户可能只看到简化版：
已验证
发布者可信
已通过安全检查
企业管理员可能能展开看更多：
签名状态
provenance 状态
SBOM 摘要
风险告警
原型上做“分层展示”：
普通用户看简洁可信标识
管理员看详细元数据
7.2 依赖冻结
依赖冻结必须满足：
1. 版本精确锁定
2. 所有依赖具备完整哈希
3. 平台控制依赖解析过程
4. 不允许浮动版本进入可发布构建
5. 构建时依赖与运行时依赖必须分别冻结
6. 带原生扩展的依赖必须按平台/ABI 管理构建变体
7. 运行时不得在线补装依赖
约束：
- 运行环境包括云服务（默认Linux环境）/Windows/macOS/Linux发行版 因此Python依赖可能需要打包多平台
- DevKit 需本地原生运行，则 DevKit 分发方案必须显式区分平台变体。
1）版本可信度展示
Agent 详情里可以有：
已验证版本
可回滚
发布环境兼容信息
2）安装预检
安装前可能要提示：
当前系统是否兼容
是否需要对应平台变体
是否支持本机架构
3）离线能力说明
有些 Agent 可以完整离线跑，有些不能。
这跟依赖有没有提前打包好很有关。
4）更新与回滚设计
如果每个版本都是冻结的，产品上就可以理直气壮提供：
版本历史
恢复到旧版本
比较版本差异
7.3 签名、真实性与 Provenance
一个安装包不是“能下载到”就能运行，必须先完成可信验证。
平台必须将以下链路视为安装与运行前置条件：
1. 摘要锁定（digest pinning）
2. 签名验证
3. provenance 验证（可按部署等级决定是否强制）
4. SBOM 关联
5. 构建记录可追溯
运行时要求：
- 未经验证的 Artifact 不得装载。
- 验签结果必须写入审计日志。
- 安装记录必须包含 package digest、signature status、verification timestamp。
没验过的包不能运行
验证结果要记日志
安装记录要保存验证时间和状态


---
8. Build Pipeline 设计
【平台怎么把开发者的东西做成正式可发布版本】
开发者提交的 Agent，平台如何“加工成正式发行版”。
这部分更偏“开发者后台 / 平台后台 / 发布管理”。
8.1 Build Pipeline 阶段
标准构建流水线包含：
1. validate_source
  - 检查开发者提交的项目结构是否符合平台规范
  - agent.yaml 格式是否正确、必填字段是否齐全
  - 文件编码、大小、类型是否合规
2. verify_dev_lock
  - 验证开发者提交的 Dev Lock File 中记录的依赖版本是否真实存在
  - 检查锁定文件本身有没有被篡改（通过摘要比对）
  - 确认开发者锁定的版本没有已知的严重安全漏洞
3. freeze_build_deps
  - 把构建过程本身需要的工具（编译器、打包工具等）的版本锁死
  - 将这些工具的精确摘要（digest）记录进构建记录
4. freeze_runtime_deps
  - 把 Agent 运行时依赖的所有库（Python 包、工具库等）版本锁死
  - 基于 Dev Lock File，生成平台最终确认的 Runtime Lock（比开发者的锁更严格）
  - 每个依赖记录精确的 name + version + digest
5. build_platform_variants
  - 针对不同运行平台（macOS / Windows / 云端容器）分别构建
  - 每个变体都是独立的 Artifact，有各自的摘要
6. freeze_tools
  - 把 tool_registry.json（工具声明清单）里的内容和平台官方工具目录进行比对
  - 确认 Agent 声明使用的所有工具都在平台批准范围内
  - 生成最终的"冻结工具清单"，计算其摘要并锁入包中
7. static_scan
  - 对源码和依赖进行静态分析：
  - 已知 CVE 漏洞扫描
  - 危险 API 调用检测（比如直接调用 os.system、eval 等）
  - 敏感信息硬编码检测（API key、密码写在代码里）
  - 提示词内容安全初筛
8. smoke_test
  - 在隔离环境中真实启动 Agent，运行一组基础测试用例
  - 验证 Agent 能正常初始化、基本工具调用正常、TDC 约束能被运行时识别
  - 不测试完整功能，只测"能不能跑起来"
9. package_assemble
  - 把前面所有阶段的产物组装成最终的 AgentPackage：
    - agent.yaml（经平台校验后的版本）
    - tool_registry.json（冻结后的版本）
    - prompt_bundle（提示词包）
    - kb_index.bundle（知识库索引，如有）
    - dependency_lock（运行时依赖锁，第 4 阶段的产物）
    - 平台元数据（构建时间、构建 ID、运行时版本等）
    - 计算整个包的摘要（digest）
10. sign
11. attach_provenance
  - 生成 SLSA Provenance（构建溯源记录），记录：
    - 源码 commit hash
    - 构建时间
    - 构建流水线版本
    - 所有构建输入的摘要
    - 构建环境信息
  - 生成 SBOM（软件物料清单）：列出包内所有第三方组件和版本
  - 将这些信息作为 Referrer Artifacts 挂在 AgentPackage 上
12. publish
  - 将签名好的 AgentPackage 和所有 Referrer Artifacts 推送到 Artifact Registry
  - 更新商店索引，让用户能够发现这个新版本
  - 触发通知（开发者收到"发布成功"通知）
8.2 构建输入
- 源码仓库 / zip
- Agent manifest
- 工具实现
- prompts
- KB 资产
- 锁定文件（如存在）
- AgentPackage
- signature
- provenance
- SBOM
- 构建元数据
- 测试报告摘要
8.4 发布门禁
发布前必须通过以下门禁：
1. Manifest 校验通过
2. 依赖冻结完整
3. 工具注册表冻结完成
4. 核心 smoke test 通过
5. 签名成功
6. provenance 生成成功

---
9. Runtime 架构与执行拓扑
9.1 执行底座
运行时推荐采用：
- 本地：kind / k3s / 受控容器底座
  - kind：Kubernetes in Docker，开发和测试场景用
  - k3s：极度精简的 Kubernetes，桌面端和边缘部署用
- 运行时：containerd + RuntimeClass = gvisor
  -  containerd：业界标准的容器运行时，负责拉取镜像、创建容器、管理容器生命周期
  - gVisor： Google 开源的应用内核沙箱
  - 普通容器的隔离问题：
      普通 Docker 容器
          └── 直接调用 Linux 内核的 syscall（系统调用）
          └── 如果容器内代码有漏洞 → 可能直接影响宿主机内核
  -  gVisor 怎么解决这个问题：
      gVisor 容器
          └── 容器内的 syscall 被拦截
          └── 交给 gVisor 的用户态内核（Sentry）处理
          └── Sentry 再决定是否真正调用宿主机内核
          └── 宿主机内核暴露面极大缩小
- 执行单元：每个 Run 对应受控工作负载
  - 一次任务执行（Run）对应一个独立的 Kubernetes 工作负载（Pod）
  - 不同 Run 之间完全隔离，互不影响。Run 结束后容器销毁，不会留下残留状态。
9.2 Runtime 工作负载模型
每个 Run 的标准执行单元包括：
- initContainer: package fetch / verify / unpack
- 受控网络策略与最小安全上下文
 每个 Run 对应的 Pod 不是一个容器，而是两个容器协作：
  Pod（一次 Run）
  ├── initContainer   ← 先跑，负责"验货和开箱"
  └── main container  ← 后跑，负责"真正执行 Agent"
  这是 Kubernetes 的标准 initContainer 模式：initContainer 跑完并成功退出，main container 才会启动。

9.3 InitContainer 责任
InitContainer 必须执行：
1. 签名验证
2. provenance / manifest 校验
3. 解包至只读路径
4. 将 package digest、toolset hash、verification result 注入启动元数据
  - package_digest：这个包的精确摘要
  - toolset_hash：冻结工具清单的哈希值
  - verification_result：刚才验证的结果状态
9.4 Main Container 责任
Main Container 必须执行：
1. 检查 Core 兼容性
2. 加载 frozen tool registry
3. 进入 Agent loop
  
    开始真正执行 Agent 的推理逻辑：
    接收用户 prompt
        → 模型推理（调用 Model Gateway）
        → 决定下一步动作（调用工具 or 生成回复）
        → 执行动作
        → 观察结果
        → 继续推理（循环）
        → 直到任务完成或达到终止条件
4. 在关键边界写入 checkpoint
5. 所有工具调用经统一 Gate
  这是最重要的一条约束。
    Main Container 里的 Agent 代码不能直接调用任何工具，必须通过统一 Gate
    Agent 想调用工具
        → 向 Core 提交调用意图
        → Core 送入 Policy Gate
        → Policy Gate 返回 ALLOW / ASK / DENY
        → 执行 or 等待用户审批 or 拒绝
        → 结果归一化
        → 写入 Observation
        → 写入 Checkpoint

---
10. 沙箱、安全上下文与准入控制
  Section 9 说了"用 gVisor 跑沙箱"，Section 10 说的是：这个沙箱到底要配成什么样子才算安全？谁来保证配置没被绕过？
10.1 基线要求
以下安全能力属于基线要求，而非可选增强：
1. RuntimeClass 使用 gVisor
2. Pod Security Admission 启用 enforcement
   Kubernetes 有一个叫 Pod Security Admission 的机制，可以检查 Pod 的安全配置是否符合标准。有三种模式：
  - audit：不合规但不阻止，只记录
  - warn：不合规但不阻止，给警告
  - enforce：不合规直接拒绝创建
    这里要求必须用 enforce 模式——不合规的 Pod 直接拒绝，不是警告，不是记录。
3. Admission Policy 启用 hostPath / runtime / egress / securityContext 校验
4. 包内容只读挂载
  Agent 运行时不能修改自己的代码文件。代码是"只能读，不能改"的状态。
10.2 Pod Security 基线
除了上面 4 条铁律，每个沙箱容器（Pod）还必须满足这 5 个安全配置：
沙箱工作负载必须满足：
- readOnlyRootFilesystem: true
- 禁用 host PID / IPC / Network namespace
- drop all capabilities
    Linux 的 capabilities 是一种细粒度的"超级权限"系统，比如：
  - CAP_NET_ADMIN：修改网络配置
  - CAP_SYS_ADMIN：几乎等同于 root
  - CAP_CHOWN：修改文件所有权
- 最小 seccomp / apparmor 配置
  - gVisor 已经拦截了大部分 syscall，seccomp 和 apparmor 是"双保险"——就算 gVisor 有漏洞，还有内核级别的防线。
- 非特权用户运行，或采用受控 uid/gid 写入模型
10.3 Admission Policy 基线
校验：
1. runtimeClassName == gvisor
 每个 Pod 必须明确声明使用 gVisor，而且 Admission Policy 会在 Pod 创建时验证这个字段。
  为什么单独列出来： 因为 Pod Security Admission（基线 2）检查的是 Pod 的整体安全等级，但不一定检查具体用哪个 runtime。这条规则专门确保 gVisor 不会被省略。
2. 禁止任意 hostPath
3. 只允许白名单 hostPath 且默认只读
*10.4 兼容性要求
gVisor 不是完整 Linux 内核仿真层。系统必须承认并管理兼容性差异：
- 某些 syscall 不可用
- 大量文件 I/O 存在额外开销
- 某些 Python / 原生依赖在沙箱内可能表现不同
因此必须提供显式兼容性测试层级，而不是假设本地调试与生产沙箱完全一致。

---
11. 文件系统与工作区模型
11.1 设计原则
文件系统访问是最高风险边界之一。系统必须区分“受控复制”与“直接挂载”两种工作区模式。
11.2 Workspace Mode A：Copy-in / Copy-out（默认）
定义：
- 用户选择输入文件或目录。
- App 将其复制到本次 Session/Run 的工作区副本中。
- Agent 仅对副本进行操作。
- 输出通过受控导出流程写回用户选择的位置。
优点：
- 安全边界清晰
- 跨平台稳定
- 不依赖 hostPath 语义
缺点：
- 对大目录、大文件和持续增量编辑不够友好
11.3 Workspace Mode B：Mounted Workspace（显式启用）
- 用户显式授权一个宿主机目录。
- 目录通过虚拟机共享层 + extraMounts + hostPath 暴露给工作负载。
- 默认只读，写入需要额外批准。
约束：
11.4 Mount Broker
挂载必须经过 Mount Broker。
职责：
1. 管理路径白名单
2. 进行 canonical path 校验
  用户或程序提交的路径在被使用前，必须先"规范化"，然后检验它真正指向的是什么位置。
  为什么需要这步？ 防御路径穿越攻击（Path Traversal）：
  用户提交：/workspace/files/../../../etc/passwd
  规范化后：/etc/passwd
  → 不在白名单里 → 直接拒绝
  如果不做 canonical path 校验，攻击者可以用 ../ 跳出授权目录，访问敏感文件。
3. 签发 session/run scoped mount grant
 挂载授权不是永久性的，而是有范围限制的"令牌"：
- session scoped：这个授权仅在当前 Session 有效
- run scoped：这个授权仅在当前 Run 有效
  Run 结束后，mount grant 自动失效，沙箱不再能访问对应目录。
4. 默认只读
5. 记录授权与审计
6. 支持 TTL 与 revoke
11.5 共享层适配
对 macOS / Windows，宿主机与虚拟机之间的文件共享应视为平台差异变量：
- 性能不稳定
- 权限映射存在差异
- 元数据语义可能不完全一致
因此系统必须支持：
1. 安全默认的 copy 模式
2. 显式启用的 mount 模式

---
12. 工具执行模型与统一 Gate
12.1 设计原则
Core 必须是工具调用的唯一收口点。任何工具调用不得绕过 Core 直接触达宿主机、网络或系统命令环境。
把动作可视化成：
请求读取文件
请求联网
请求执行工具
已批准 / 已拒绝 / 已执行
12.2 标准工具调用链
所有工具调用遵循统一链路：
Intent -> Core Parse -> Policy Gate -> Approval/Deny/Allow -> Execution Adapter -> Normalize -> Observation Commit -> Checkpoint
Intent
Agent 先表达它想干什么：
 意图对象包含：
- 要调用哪个工具
- 参数是什么
- 期望的结果类型
Core Parse
Core 把这个意图解析清楚
  Core 收到意图后，做两件事：
  1. 解析：把意图对象解析成标准化的内部表示——工具名、参数、调用类型、风险标签
  2. 校验：这个工具调用在语法上是否合法？参数格式对不对？工具名是否在 frozen tool registry 里？
  如果这步失败（工具不存在、参数格式错误、工具不在声明清单里）→ 直接拒绝，不进入 Policy Gate。
 Policy Gate 
Policy 判断能不能做
这是整条链里最重要的一步。
  Policy Gate 向 Policy Service 发起查询，输入：
- agent_id：哪个 Agent
- tool_name：要调用哪个工具
- mode：当前运行模式（Offline / Restricted / Cloud…）
- context_tags：本次调用的上下文风险标签
- workspace_scope：工作区范围
- consent_grants：用户已批准的授权列表
- budget_state：当前预算使用状态
Approval/Deny/Allow
如果需要，等用户审批
路径 A：ALLOW → 直接进入第 5 步执行
  无需用户介入，流水线继续。
 路径 B：ASK → 暂停，等待用户审批
- 向用户推送审批请求（界面弹窗 / 通知）
- 运行暂停，当前状态写入 Checkpoint（防止等待期间崩溃）
- 用户批准 → 生成 consent grant → 进入第 5 步执行
- 用户拒绝 → 生成拒绝记录 → Agent 感知到拒绝，需要寻找替代方案或终止
  路径 C：DENY → 直接终止此次调用
- 生成拒绝记录，写入审计
- Agent 感知到拒绝，必须给出替代方案或降级处理
- 不执行，流水线在此结束
 Execution Adapter 
由具体适配器去执行

 Builtin Tool Adapter   ← 平台内置工具（Web Search、文件读写等）
  Python Tool Adapter    ← 开发者写的 Python 工具
  MCP Tool Adapter       ← 通过 MCP 协议接入的外部工具
  Command Exec Adapter   ← 系统命令执行（高风险）
  Retrieval Adapter      ← 知识库/RAG 检索
Normalize
把结果整理成统一格式
Adapter 执行完后，返回原始结果（Raw Tool Result）。
  这步把各种格式各异的原始结果，转换成统一的 Observation 对象：
  {
    "tool_name": "web_search",
    "action_type": "search",
    "request": { "query": "..." },
    "result_status": "success",
    "timestamp": "...",
    "duration_ms": 1240,
    "requires_approval": false,
    "raw_result_digest": "sha256:...",
    "evidence_refs": [...]
  }
  为什么需要归一化：
- 不同工具的原始返回格式完全不同（JSON、HTML、文本、二进制…）
- 系统的后续环节（审计、展示、Checkpoint）需要处理统一格式的数据
- 用户界面不应该"这次看到 JSON，那次看到 HTML"——应该统一展示为"动作类型 + 结果状态 + 时间"

Observation Commit（观察写入）
记入系统观察层
 把归一化后的 Observation 对象写入系统的观察层（Evidence Layer）。
  观察层是一个只追加、不修改的内部记录层：
- 记录了 Run 过程中所有工具调用的完整经过
- 供审计查看、供模型下一轮推理参考（作为上下文）
  - 但不等于最终交付给用户的内容（这点在 12.5 会重点讲）
写 checkpoint，方便恢复和审计
对原型意味着什么
最适合可视化成：
发起操作请求
审核中 / 等待批准
已执行
已记录
可恢复
12.3 工具可见性
可见工具集由以下因素共同决定：
- AgentPackage 声明工具集
- 运行模式
- 用户 / 企业策略
- Session grants
- 运行时风险策略
- 当前环境可用能力
同一个 Agent，在不同场景下能力可能不一样。
所以原型里最好有：
能力标签
模式切换后的能力变化提示
“当前环境下不可用”的灰置说明
比如：
在离线模式下，联网检索不可用
在未授权目录时，文件写入不可用
12.4 工具执行适配器
后台执行方法可以不同，但系统对外记录和展示时，必须用统一格式。
工具执行由不同 Adapter 负责：
- Builtin Tool Adapter
- Python Tool Adapter
- MCP Tool Adapter
- Command Exec Adapter #13
- Retrieval Adapter
所有 Adapter 必须输出统一结构化的 Observation，而不是任意拼接文本。
运行页、审计页不要按“这次是 Python 工具，那次是 MCP 工具”去区分展示逻辑。
更好的方式是统一展示为：
- 动作类型
- 请求对象
- 结果状态
- 时间
- 是否需要审批
12.5 Artifact 发布边界与 TDC —— 重点
Artifact 不仅是执行产物索引对象，也是 TDC 约束下的“可发布对象”。
系统必须区分以下三层：
1. Raw Tool Result：工具原始返回；
2. Observation / Evidence：标准化后的内部可追踪对象；
3. Released Artifact / Final Delivery：允许展示给用户或允许导出的最终交付对象。
并非所有 Observation 都可以转化为 Released Artifact。只有同时满足以下条件时，Observation 或中间产物才可进入最终发布层：
- 满足本次 Run 绑定的 TDC；
- 满足 mime / extension / path / release policy 约束；
- 若包含外部事实，满足来源释放规则；
- 若包含敏感字段，满足脱敏规则；
- 若属于高风险输出类别，满足审批或人工复核要求。
因此，Artifact 的生成不应被理解为“工具执行的自然副产物”，而应被理解为“受契约约束的最终发布动作”。
例子说明：
在任务执行过程中，Agent 可能会读取用户上传的文档、访问外部网页、调用内部工具获取报价或项目信息。这些工具返回的网页原文、JSON 数据、日志输出等，都属于 Raw Tool Result，它们只是执行过程中拿到的原始材料，内容可能杂乱、未脱敏，也可能包含不适合直接展示给用户的信息。系统会先将这些原始材料整理为可追踪、可审计的 Observation / Evidence，例如“已读取哪些文件”“提取了哪些关键字段”“信息来自哪个来源”。但这些证据层内容仍然只是内部过程记录，不自动等于最终结果。只有当系统确认：这次任务本身允许交付“邮件草稿”这一类型、草稿内容符合格式和路径规则、引用来源可以释放、敏感信息已处理、且高风险内容已通过审批或复核后，才会把最终生成的“邮件草稿”作为 Released Artifact / Final Delivery 展示给用户。
因此，产品上必须明确区分：过程中的原始输出、内部证据、最终可交付结果，避免出现“工具一返回什么，系统就直接展示什么”的情况。

---
13. 命令执行子系统
13.1 设计原则
命令执行不能直接暴露 shell。必须以结构化、受约束、可审计的方式执行。
13.2 Command Exec 规则
要求：
1. 禁止默认 shell 执行
2. 只允许 execve(program, argv[]) 风格结构化执行
3. 程序必须命中 allowlist
4. 固定 PATH 与最小 env allowlist
  - PATH 固定为平台指定的路径列表，不继承宿主机的 PATH
  - 其他环境变量只允许出现在最小 env 白名单里的那些
  - 宿主机的其他环境变量（可能含有 API key、数据库密码等敏感信息）不能被继承
5. cwd 必须位于授权工作区内
6. timeout / CPU / memory / output cap 必须显式设置
7. 必须支持进程树终止
当命令被终止时（超时、用户取消、策略拒绝），必须能终止整个进程树，不只是父进程。
8. 所有 stdout/stderr 均需审计摘要
原型里不要把命令能力表达成：
“运行终端”
“打开 shell”
“执行脚本命令行”
更适合表达成：
执行受控命令
运行已授权程序
执行结构化任务步骤
这会极大影响用户对风险的理解。
后端：
不是机器里有什么程序都能跑
只有平台点名允许的程序才能执行
环境变量也不能乱继承，避免偷偷带出敏感信息
只能在允许的工作目录里执行
不能无限跑
不能无限吃资源
不能一直往外吐日志
必须能被强制停掉，包括它拉起来的子进程
命令跑过之后，系统至少要留下一份摘要记录
不是把一切原始输出都展示给用户
但必须可审计、可回看
原型：
原型里不要让用户以为：
这个 Agent 可以任意调用系统程序。
更合理的产品表达是：
此 Agent 支持的本地执行能力有限
仅允许受控工具和已批准程序
系统命令执行受策略限制
预留这些状态：
命令执行中
命令超时
资源超限
输出过大被截断
命令已终止
需要输出：
运行页的“过程摘要”
管理员审计页的“命令执行摘要”
错误详情页的“失败原因摘要”
13.3 命令意图结构化【Agent 每次想执行命令，都必须先填一张“申请单”】
每次命令执行意图应表示为：
- program
- argv[]
- cwd
- env_policy
- timeout_ms
- resource_limits
- risk_tags
这样 Policy Service 才能进行确定性评估，而不是面对不可解释的 shell 字符串。
后端：Agent 每次想执行命令，都必须先填一张“申请单”。
申请单上必须写清：
- 我要运行哪个程序
- 带什么参数
- 在哪个目录跑
- 用什么环境变量策略
- 最多跑多久
- 最多吃多少资源
- 这个动作是什么风险级别
这样系统才能判断：
- 能不能放行
- 要不要审批
- 该怎么记审计
对原型意味着什么
需要在审批弹窗、运行详情、管理员审计页里，要体现这种“结构化动作请求”的感觉。
比如审批弹窗最好写成：
- 请求动作：执行本地命令
- 程序：python
- 位置：当前任务工作区
- 风险等级：中
- 限制：仅本次任务有效
而不是写成：
- “Agent 想执行一条命令”


---
14. Policy、Consent 与控制层
【这章其实是整个平台的“管理中枢”。】
14.1 最小控制层集合
用户看到的一次简单点击，背后其实会经过一整套“判断、授权、记账、存档”的机制。
后端负责
系统最小控制层包含以下服务：
1. Policy Service    ← 裁判：判断这个动作能不能做
2. Consent Broker    ← 审批员：处理"需要问用户"的情况
3. Session Store     ← 档案室：统一保存所有状态
4. Audit Store       ← 记者：只追加、不修改的历史记录
5. Model Gateway     ← 模型代理：唯一的 LLM 访问通道
6. Egress Proxy      ← 网关：唯一的对外网络出口
7. Mount Broker      ← 文件门卫：管理文件挂载授权（Section 11 讲过）
14.2 Policy Service
职责：
- 对结构化 Intent 进行确定性策略评估
- 返回 ALLOW / ASK / DENY
- 附带 reason code、条件、TTL 与审计上下文
原型部分：
所有审批和失败态，都应该建立在这三种结果上。
这是非常适合产品化的地方：
- 自动放行
- 请求审批
- 已被策略拦截
不要做成一堆模糊状态。
14.3 Consent Broker
职责：
- 承接 ASK 决策
- 生成 grant
- 支持 once / run / session / TTL 级授权
- 记录批准 / 拒绝历史
当 Policy 说 ASK 时，它负责：
- 弹出授权请求
- 生成 grant
- 记录用户批准/拒绝
- 支持不同授权粒度：
  - once
  - run
  - session
  - TTL
用户点了“允许”之后，这个允许不是一句口头同意，而是一张真正有范围和时效的授权。
原型负责：
 请求动作：访问外部网站
  目标：    example.com
  原因：    需要检索公开信息
  授权范围：
    ○ 仅这一次
    ● 当前任务期间        ← 用户选择
    ○ 当前会话期间
    ○ 在 10 分钟内有效

14.4 Session Store
职责：
- 统一状态读写入口
- 维护 session / thread / run / checkpoint 元数据
- 管理 migration / export / import / backup
它负责存：
- session
- thread
- run
- checkpoint 元数据
- 迁移 / 导入 / 导出 / 备份
系统的历史、进度、恢复点，不是散落在各处，而是统一在一个状态中心管理。
原型负责：
历史记录页
可恢复任务
导出 / 导入
多轮会话管理
14.5 Audit Store
职责：
- 维护 append-only 审计事件流
- 支持按用户、run、agent、时间范围导出
- 面向企业审查与问题追溯
要求是 append-only，也就是：
只能追加
不能随便改历史
支持按：
- 用户
- run
- agent
- 时间范围
导出。
原型负责：
管理员端：
- 审计筛选页
- 导出按钮
- 按用户 / Agent / 时间过滤
普通用户端，则至少能支撑：
- 我做过什么任务
- 哪次任务审批过什么
- 哪次任务为什么失败
14.6 控制层故障策略
控制层组件故障时必须默认安全失败：
- Policy Service 不可用：默认 DENY
- Consent Broker 不可用：ASK 无法自动转为 ALLOW
- Egress Proxy 不可用：外部访问失败，不允许绕过
- Session Store 不可用：停止执行
- Audit Store 不可用：按部署等级决定是否中止，但不得静默丢失关键审计
原型负责：
必须预留“安全失败”的页面和文案。
比如不要设计成：
- “审批系统挂了，那就先默认放行吧”
正确的产品表达应该是：
- 当前审批服务不可用，相关操作暂时无法继续
- 当前网络出口不可用，外部访问已停止
- 当前状态存储异常，任务已暂停
- 当前审计服务异常，任务按安全策略中止

第 14 章对原型最重要的影响
所有高风险动作都要有三态
- 自动允许
- 请求审批
- 拒绝执行
这是运行页和审批弹窗的核心模型。

---
授权要有范围和时效
不要只做“允许 / 拒绝”两个按钮。
最好补上：
- 仅本次
- 本任务内有效
- 本会话内有效

---
故障不是“系统崩了”，而是“按安全原则中断”
错误页文案要能体现：
- 是什么服务不可用
- 导致什么动作无法继续
- 系统没有绕过安全机制

---
审计和历史页要能解释原因
比如：
- 被拒绝原因
- 审批记录
- 网络被拦原因
- 任务中止原因

---
15. 网络出口与身份模型
Agent 想联网时，只能从哪出去、拿什么身份出去。
15.1 网络不变量
必须建立如下网络不变量：
1. 沙箱默认无互联网访问能力。
2. 沙箱只允许访问： 
  - 指定 DNS
  - 控制平面服务
  - 模型网关
  - 出口代理
3. 所有外部 HTTP(S) 访问必须经过出口代理。
4. DNS 只能访问受控解析器，不能放任任意 53 端口外连。
5. 工具、子进程、脚本均不得绕过代理直接联网。
原型负责：
运行页、模式页、审批弹窗都要体现：
- 默认无外网
- 需要联网时可能触发审批
- 联网不是 Agent 自己决定的，而是走受控出口
15.2 Egress Proxy
职责：
- 统一对外访问出口
- 执行域名 allowlist / denylist
- 可选执行 method / path 级约束
- 记录目标域名、SNI、IP、字节数、结果码
- 输出审计与策略上下文
原型负责：
对普通用户
- 请求访问外部网站
- 外部访问受策略控制
- 当前模式下不允许联网
对管理员
- 域名访问日志
- 被拒绝域名
- 按 Agent / 用户 / 时间过滤
15.3 NetworkPolicy / CNI
NetworkPolicy 属于必要但不充分的控制层：
- 其有效性依赖 CNI 插件支持
- Desktop / 部署系统必须在健康检查中验证其已生效
- 其作用是限制“只能与代理通信”，而不是定义最终的业务允许域名集合
原型负责：
不需要把 NetworkPolicy 露给普通用户。
可以在系统健康页或管理员页里，抽象成：
- 网络隔离状态：正常 / 异常
- 受控出口策略：已启用
15.4 Model Gateway
Agent 自己不直接拿 OpenAI 或别的模型 key，它只能通过平台的模型网关来用模型。
职责：
- 管理 provider keys
- 执行 provider 路由
- 控制 token budget / rate limit
- 记录模型调用审计
- 为沙箱提供统一的模型访问入口
原型负责：
管理员配置页：
- 模型来源
- 默认模型
- 预算限制
- 企业私有模型配置
普通用户页：
- 当前模式下可用模型
- 当前 Agent 依赖本地 / 远程模型能力
15.5 身份模型
要求：
- 沙箱不持有长期 provider keys
- 沙箱通过工作负载身份、短期令牌或 mTLS 调用模型网关
- token 必须具备自动轮换与最小权限语义
原型需要负责：
不要让用户以为 Agent 自己保存第三方平台长期密钥
企业版可以有“凭证由平台托管”的设置说明
安全页可以写“运行时使用短期授权访问模型与网络能力”

第十三章到第十五章的总结：
审批弹窗一定要做得“具体”
不要只写：
- 是否允许继续？
更好的写法是：
- 请求操作：访问外部网站
- 原因：需要检索公开资料
- 范围：仅本次任务
- 结果：批准后将通过受控网络出口访问
或者：
- 请求操作：执行本地受控命令
- 程序：python
- 位置：当前任务工作区
- 限制：超时后自动终止

---
运行页一定要有“被拦”和“等待批准”的状态
因为很多动作不会直接执行，而是先进入：
- ASK
- DENY
- ALLOW
所以运行页适合显示：
- 请求联网中
- 等待审批
- 已被策略拒绝
- 已自动放行
- 已执行完成

---
管理员页一定要能“解释为什么”
企业场景里，最怕的是：
- 被拦了，但不知道为什么
- 放行了，但不知道谁批准的
所以原型上最好预留：
- reason code / 原因说明
- 审批人
- 审批范围
- 生效时间
- 被拒绝的策略依据

---
网络访问要单独做感知，不要藏进“工具执行”
因为联网是高风险动作。
用户通常会很在意：
- 它有没有访问外网
- 访问了哪里
- 为什么要访问
- 能不能禁止
所以联网不应该只是某个工具的一部分文案。
更适合单独有：
- 联网请求标签
- 外部访问审批弹窗
- 网络访问摘要

---
故障页要体现“系统保护了你”，不是“系统坏掉了”
比如：
- 审批服务不可用，相关高风险操作已暂停
- 网络代理不可用，所有外部访问已停止
- 审计服务异常，任务按安全策略中止
这种表达会比“系统错误，请稍后再试”更符合这类产品。

---
运行页补充
- 当前策略状态：自动允许 / 等待审批 / 已拒绝
- 最近一次高风险动作
- 最近一次网络访问请求
- 最近一次命令执行请求
- 当前任务是否因控制层异常而暂停
审批弹窗补充
- 请求动作
- 请求原因
- 影响范围
- 授权范围
- 授权有效期
- 拒绝后的影响
结果页补充
- 是否包含外部来源内容
- 是否经过审批/复核
- 是否允许导出
- 是否存在受限发布条件
管理员页补充
- 策略命中记录
- 审批记录
- 网络访问记录
- 命令执行摘要
- 故障中止原因
- 审计导出

---
*16. MCP 纳管模型
16.1 MCP 作为外部能力接入层
MCP server 是一个独立的 publisher 与 trust domain。每个 MCP server 必须具有可审计身份：
- server_id
- transport
- auth_mode
- trust_level
- capability_hash
- policy_profile_binding
16.2 MCP 三类输入分治
MCP 接入内容必须分类治理：
16.2.1 Resources
- 只能进入 Evidence Channel
- 不得直接进入系统级控制指令层
16.2.2 Tool Outputs
- 必须经过结构化标准化
- 作为 Observation / Evidence 被引用
16.2.3 Prompt Templates
- 不能直接覆盖平台系统提示或 Agent 高优先级控制层
- 只能作为受控模板或低信任参考材料使用
16.3 MCP 权限策略
MCP server 的可见性取决于：
- 用户安装或企业纳管状态
- Session 当前模式
- server trust level
   platform   ← 平台自己维护的 MCP Server，信任等级最高
    enterprise ← 企业部署并审核过的，次高
    user       ← 用户自己安装的，中等
    untrusted  ← 未经验证的，最低——功能最受限，输出最不可信
- policy profile
- 是否需要用户额外批准

---
2. Session、Thread、Run 与 Checkpoint 模型
 Session  =  打开了一个 App 的会话（可以包含多次对话）
  Thread   =  一个对话窗口（可以包含多次任务执行）
  Run      =  一次具体的任务执行（有开始、有结束）
  Checkpoint = 执行过程中的自动存档
17.1 Session
Session 是长期交互容器，持有：
- 运行模式
- 用户偏好
- 授权状态
- 可见工具集
- 工作区绑定
- KB 绑定
- MCP 绑定
- 预算与策略覆盖项
17.2 Thread
Thread 是一个可重放的执行轨迹容器，持有：
- message items
- tool call summaries
- approvals / denials
- checkpoint refs
- intermediate summaries
17.3 Run
Run 是一次可计量、可观测、可审计的实际执行实例。

推荐状态机：
- CREATED
- RUNNING 
  - MODEL_THINKING
  - TOOL_PENDING
  - TOOL_RUNNING
  - OBSERVATION_COMMITTED
- WAITING_FOR_HITL
- COMPLETED
- ABORTED
- FAILED
- TIMED_OUT
- BUDGET_EXCEEDED
- EXPIRED


CREATED
     ↓
  RUNNING ─────────────────────────────────────────────────┐
     ├── MODEL_THINKING      ← 模型正在推理                  │
     ├── TOOL_PENDING        ← 工具调用已提交，等待 Policy    │
     ├── TOOL_RUNNING        ← 工具正在执行                  │
     └── OBSERVATION_COMMITTED ← 工具结果已写入证据层         │
                                                            │
  WAITING_FOR_HITL ← 等待用户审批（Human-In-The-Loop）      │
     ↓（用户批准）                                           │
  RUNNING ← 继续执行 ──────────────────────────────────────┘
  COMPLETED      ← 任务正常完成
  ABORTED        ← 被用户或系统主动中止
  FAILED         ← 执行失败（内部错误）
  TIMED_OUT      ← 超过 timeout 限制
  BUDGET_EXCEEDED ← 超过 token/预算 限制
  EXPIRED        ← Run 因超过存活期限而失效
17.4 Checkpoint
Checkpoint 用于恢复与重放控制，必须在以下时机写入：
1. 模型调用完成后
2. 工具调用前
3. 工具调用后 observation 提交后
4. 进入 WAITING_FOR_HITL 前
5. 从 WAITING_FOR_HITL 恢复后
6. 关键状态迁移后
17.5 checkpoint与重放控制
所有checkpoint工具必须支持：
- idempotency_key

每个 Checkpoint 有一个唯一的 idempotency_key，标识"这个 Checkpoint 对应哪次操作"。
  为什么需要幂等键：
  想象这个场景：
  Agent 调用 "发送邮件" 工具
  邮件发送成功
  → 正在写 Checkpoint...
  → 系统崩溃了！Checkpoint 没写完
  → 系统恢复后，需要从上一个 Checkpoint 继续
  → 系统认为"发送邮件"还没完成，要重试
  → 用户收到了两封邮件！
  有了 idempotency_key：
- 每次"发送邮件"操作有唯一 key
- 恢复时，系统先查"这个 key 对应的操作有没有完成过"
- 已完成 → 直接回放结果，不重新发送
- 未完成 → 才真正重试
- effect summary hash
- result replay
在恢复或重放时：
- 命中相同 key 的已提交副作用调用不得再次执行，应直接回放结果或进入人工确认。

- effect summary hash
每个 Checkpoint 记录"到目前为止产生了哪些副作用"的摘要哈希。
  用途：
- 验证恢复时的状态一致性——恢复后的状态哈希应该和 Checkpoint 里记录的一致
- 发现"状态被篡改"的情况


- result replay
在恢复或重放时：
- 命中相同 key 的已提交副作用调用不得再次执行，应直接回放结果或进入人工确认。
 当系统从 Checkpoint 恢复时，对于已经完成的操作，不需要重新执行——直接从 Checkpoint 里读取之前的结果。
  恢复流程：
      ↓
  遇到一个操作意图
      ↓
  查询：这个 idempotency_key 的操作完成过吗？
      ├── 是 → 直接从 Checkpoint 读取结果（result replay）
      └── 否 → 真正执行这个操作



---
18. 本地状态、数据库与知识库架构
系统产生的所有状态数据（Session、Run、Checkpoint、审计、知识库）需要存在某个地方。这章讲的是：存哪里、怎么存、本地和云端怎么保持一致、知识库怎么分层管理、以及离线模式下 RAG 的矛盾怎么解决。
18.1 数据存储原则
状态存储必须满足：
1. 由应用统一管理
2. 不直接暴露数据库活跃目录给用户同步工具
3. 支持显式导出 / 导入 / 备份 / 恢复
4. 对沙箱只暴露受控 API，而非裸数据库能力
 沙箱内的 Agent 代码不能直接连接数据库（不能有 PostgreSQL 连接字符串）。
  必须通过 Session Store / Audit Store 提供的 API 来读写数据。
  这对应 Section 5 的信任边界 D——沙箱和状态存储之间必须有受控的 API 层隔离。
18.2 PostgreSQL 使用原则
local用户使用本地 PostgreSQL 作为统一状态存储，云端则使用统一的云数据库，但数据结构一致。
承载内容：
- sessions
- threads
- runs
- checkpoints
- audit metadata
- KB metadata
- vector index metadata
约束：
- PGDATA 必须位于应用私有本地目录。
  比如：
  ~/Library/Application Support/AgentStore/pgdata/   (macOS)
  %APPDATA%\AgentStore\pgdata\                       (Windows)
  不能放在用户的文档、桌面、下载等可能被同步工具扫描的目录。
- 不将活跃 PGDATA 放在云同步文件夹中作为标准方案。
18.3 local数据可移植性方案
场景： 用户换了一台新电脑，想把旧电脑上的所有数据迁移过来。
跨设备迁移应通过显式导出 / 导入实现：
- Session / KB / Artifact bundle 导出
   适合场景： 迁移特定项目的数据，不需要迁移全部历史。
  App 提供一个"导出"功能，把指定的数据打包成 bundle 文件：
  - session_bundle.zip：包含 Session、Thread、Run 记录
  - kb_bundle.zip：包含知识库数据
  - artifact_bundle.zip：包含 Run 产生的文件产物
- pg_dump / pg_restore 逻辑导出导入
  适合场景： 完整迁移，包含所有历史数据。
    PostgreSQL 原生的备份工具：
  - pg_dump：把数据库以 SQL 脚本形式导出（人类可读、跨版本兼容）
  - pg_restore：在新数据库上执行这些 SQL，还原数据
- 可选物理备份方案用于快速恢复
   适合场景： 数据量大、需要快速恢复的企业场景。
   直接复制 PGDATA 目录的物理文件（通常配合 pg_basebackup），恢复速度比逻辑备份快得多。
18.4 知识库分层
系统将知识库分为两类：
18.4.1 Agent-Level KB（开发者知识库）
特性：
- 不可变
- 随 AgentPackage 一起版本化发布
- 建议预计算索引并打包为 kb_index.bundle
18.4.2 Session-Level KB（用户知识库）
特性：
- 可变
- 属于用户或会话上下文
- 支持 TTL、导出与清理
18.5 离线 RAG 策略
 RAG（Retrieval-Augmented Generation）的标准流程：
  用户提问
      → 把问题向量化（需要 Embedding 模型）
      → 用向量检索知识库
      → 把检索结果和问题一起送给 LLM
但是在完全离线模式下：
- 没有网络 → 不能调用云端 Embedding API
- 没有本地 Embedding 模型 → 无法向量化查询
  这就导致了"离线 + RAG"的矛盾——要 RAG，但没法生成查询向量。
有以下四种解决方案
  策略 1：本地 Embedding 模型
  在本地安装一个轻量级的 Embedding 模型（如 all-MiniLM-L6-v2，约 80MB）。
  用户提问时，直接在本地生成查询向量，不需要联网。
  优点： 完全离线可用，检索质量接近云端
  缺点： 增加本地存储和内存开销，需要管理模型的版本和安装
  策略 2：延迟索引构建
  用户上传文档时，不立即向量化（因为可能在离线状态），而是：
  - 先把文档存储下来
  - 等联网时，后台自动完成向量化和索引构建
  - 索引构建完成前，只能用策略 3（关键词检索）
  优点： 不阻塞用户操作，体验流畅
  缺点： 索引构建前检索质量较差
  策略 3：离线仅关键词 / 元数据检索
  放弃向量检索，改用传统的关键词匹配（BM25 等算法）或元数据过滤。
  向量检索（离线不可用）  →  降级为关键词检索
  优点： 完全不依赖 Embedding，纯本地可运行
  缺点： 检索质量明显低于向量检索，对模糊语义查询效果差
  策略 4：仅使用预计算开发者知识库索引
  如果用户没有自己的知识库，或者 Session-Level KB 的索引还没构建完，就只用 Agent-Level KB（开发者在 Build Pipeline 里预计算好的 kb_index.bundle）。
  优点： 完全离线可用，检索质量好（因为索引是提前计算好的）
  缺点： 只有开发者预置的知识，用户上传的文档不能检索
 

4 种策略的选择逻辑：
  本地有 Embedding 模型？
      ├── 是  →  策略 1（最佳体验）
      └── 否
          ↓
          已联网？
          ├── 是  →  策略 2（后台异步构建索引）
          └── 否
              ↓
              用户上传了文档？
              ├── 是  →  策略 3（降级关键词检索）
              └── 否  →  策略 4（只用开发者知识库）
19. DevKit 与测试体系
为开发者提供高迭代速度、较高语义一致性、低安装复杂度的开发体验。
19.1 DevKit 目标
DevKit 的目标是为开发者提供高迭代速度、较高语义一致性、低安装复杂度的开发体验。
19.2 DevKit 现实约束
DevKit 不应宣称“完全等价的生产环境”。更合理的目标是：
- L1 语义尽量一致
- L2 / L3 承担生产隔离环境验证
L1 环境中的 Python 依赖必须由 DevKit 托管解释器和Lock文件统一管理；L2/L3 则验证冻结依赖资产在生产近似环境与正式环境中的兼容性与装载行为。
19.3 三层测试体系


    L1（本地语义调试）    L2（生产近似集成）    L3（集群回归）
  速度          极快（秒级）         中等（分钟级）        慢（需排队）
  环境          本地进程            kind + gVisor         真实集群
  沙箱          ❌ 无               ✅ gVisor              ✅ gVisor
  多租户        ❌                  ❌                    ✅
  网络隔离      ❌                  部分                  ✅ 完整
  适合时机      每次改代码后        发布前                 平台级发布前
  发现问题类型  语义逻辑错误        沙箱兼容、签名、权限   多租户、网络、配额

L1：本地语义调试
特点：
- 快速
- 不强制使用 K8s/gVisor
- 复刻工具 contract、checkpoint、审批与工作区语义
适用：
- 日常开发
- prompt 调试
- 工具开发
L2：本地生产近似集成测试
特点：
- kind + gVisor
- 验签、装载、政策评估、工具执行、checkpoint 全链路验证
适用：
- 发布前本地验证
- 兼容性与权限回归
L3：预发/共享集群回归
特点：
- 多租户
- NetworkPolicy / PVC / quota / observability 全量启用
适用：
- 平台发布前回归
- 企业环境适配验证
19.4 DevKit 打包策略
DevKit 必须按操作系统定义受支持的分发方案。应避免笼统地假设“嵌入 CPython 可以统一无差别分发”。
要求：
- 为 macOS、Windows、Linux 分别定义交付方案
- 清晰列出 Python runtime 打包方式与动态库要求
- 明确哪些能力属于 DevKit 特有、哪些能力需在 L2/L3 验证

---
20. Desktop / Web 客户端架构
20.1 客户端职责
客户端负责：
- 安装与更新管理
- Mode 选择与切换
- Agent 安装与验证
- Session/Thread/Run 管理
- 用户审批交互
- 工作区选择与授权
- 审计查看与导出
20.2 桌面端分层
非特权主应用
职责：
- UI
- 商店入口
- 会话与审批管理
- 状态存储编排
- 普通更新逻辑
特权辅助进程
职责：
- 安装底层运行时依赖
- 启停系统级服务
- 执行最小范围的特权操作
要求：
- 特权能力最小化
- 与 UI 进程隔离
- 每次特权操作可审计
20.3 云端一致性原则
本地与云端不追求底层完全一致，而追求以下语义一致：
- Session / Thread / Run 模型
- 工具调用审批模型
- 工作区概念
- 审计可见性
- 产物交付形式

---
21. 审计、可观测性与事件响应
21.1 最小审计集
每个 Run 至少应可追溯：
- package digest
- signature status
- provenance status
- toolset hash
- prompt hash
- state snapshot hash
- model call records
- tool call records
- approvals / denials
- network destinations
- output artifact hashes
- termination reason
21.2 Append-only 审计事件
至少包括以下事件类型：
- PACKAGE_VERIFIED
- RUN_CREATED
- POLICY_DECISION
- APPROVAL_GRANTED
- APPROVAL_DENIED
- TOOL_EXECUTED
- NETWORK_REQUEST
- CHECKPOINT_COMMITTED
- RUN_ABORTED
- RUN_COMPLETED
- RUN_FAILED
21.3 可观测性
系统需要支持：
- 运行状态查看
- 资源使用统计
- tool latency / failure rate
- policy deny / ask 比例
- checkpoint 写入健康度
- egress usage 概览
*21.4 企业导出
企业部署必须支持：
- 审计事件按时间范围导出
- Agent / Session / User / Domain 维度过滤
- 产物 digest 与 run 关联查询

---
22. 故障安全与降级策略
22.1 设计原则
系统在故障时必须优先维持安全边界，而不是为了可用性自动放松约束。
22.2 故障处理规则
构建侧
- 签名失败：不可发布
- provenance 缺失：按发布等级阻断或降级为不可安装
- 依赖冻结不完整：不可发布
安装侧
- 验签失败：不可安装
- digest 不匹配：不可安装
- compatibility check 失败：不可运行
运行侧
- Policy Service 不可用：默认拒绝高风险动作
- Session Store 不可用：停止执行并保留当前状态
- Audit Store 不可用：按部署安全等级决定中止；不得无痕运行
- Egress Proxy 不可用：所有对外网络访问失败
- Model Gateway 不可用：模型能力不可用
- Consent Broker 不可用：不得将 ASK 自动转为 ALLOW
22.3 恢复原则
恢复必须基于 checkpoint，而不是依赖内存中的隐式状态。所有恢复动作必须标记为：
- replay
- resume
- user-retry
- system-retry

---
23. 实施优先级建议
23.1 P0（必须首批落地）
1. 运行模式显式化
2. AgentPackage 不可变 + digest pinning
3. 验签后安装 / 运行
4. Core 统一 Gate 工具调用
5. 默认拒绝 egress + 统一代理出口
6. Copy-in / Copy-out 默认工作区
7. Session / Thread / Run / Checkpoint 基础模型
8. 本地私有 PGDATA + 导出导入机制
23.2 P1
1. Pod Security Admission + Admission Policy 基线
2. Mount Broker
3. L2/L3 测试体系
4. MCP 输入分治治理
5. 企业级审计导出
6. 本地 embedding 或延迟索引策略
23.3 P2
1. 更细粒度 path / method 级 egress 策略
2. 更丰富的风险标签和 Policy DSL
3. 基于效果摘要的副作用重放缓存
4. 更强的企业多租户治理与配额管理

---
24. 总结
Agent Store 的核心不是“把 Agent 跑起来”，而是把 Agent 作为可分发软件、可治理执行体和可审计工作负载来设计。
因此，系统必须同时满足三层闭环：
1. 供应链闭环：开发者提交到平台构建、签名、发布、验证、安装的真实性闭环。
2. 执行闭环：从 prompt、tool、filesystem、network 到 checkpoint 的受控执行闭环。
3. 治理闭环：从策略、审批、审计、恢复到企业导出的治理闭环。
若缺失其中任一闭环，系统要么不可控、要么不可恢复、要么不可证明安全。
本架构方案的目标不是追求“理论上无懈可击”，而是建立一套在真实多方参与、多平台运行、第三方输入复杂、故障不可避免的前提下，仍然具备可验证边界、可恢复语义与可持续演进能力的正式平台架构。
