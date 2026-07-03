# DevKit 产品设计文档总纲

## 1. 文档定位

本文档用于重新定义 Agent 平台一期的 **DevKit 产品方向**，作为后续详细设计、原型设计、CLI 规格设计、配置文件设计的上位文档。

本文档只回答 4 个核心问题：

1. DevKit 一期到底是什么
2. DevKit 一期不是什么
3. DevKit 一期最小可用闭环由哪些模块组成
4. DevKit 一期应如何与发布端、运行端、平台能力协同

本文档是 **产品总纲**，不展开字段级协议，也不展开命令参数级规格。后续详细实现应由单独文档承接。

### 1.1 上位约束与参考关系

本文档需要同时对齐两类外部材料，但二者优先级不同：

1. `agent-store-overall-pdr.md` 是上位产品约束，定义 Agent Store 一期的产品边界、用户角色、商业模式、双轨运营、治理与开发者闭环。DevKit 总纲若与 PDR 冲突，应优先服从 PDR。
2. `开发架构草案.md` 是实现参考，提供 Rust CLI、Python SDK、Python worker、冻结打包、依赖锁定、测试分层等工程方案。它可以被吸收为实现建议，但不能反向绑定产品总纲。
3. 当 PDR、架构草案和本文档出现差异时，处理原则是：
    - 属于产品范围、用户角色、治理责任、商业边界、区域隔离的问题，以 PDR 为准。
    - 属于项目结构、依赖管理、工具发现、schema 生成、打包链路的问题，可吸收架构草案，但必须标注为实现参考。
    - 属于一期是否必须交付的问题，以“开发者能否完成创建、调试、校验、打包、提交和更新 Agent”这一最小闭环为判断标准。

本文档只保留产品总纲应有的稳定结论，不记录推导过程、历史纠错过程或实现方案争议。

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

一期 DevKit 的核心目标只有 6 个：

1. **标准化项目初始化**
2. **标准化本地运行**
3. **标准化检查与测试**
4. **标准化配置与治理表达**
5. **标准化发布前收口**
6. **标准化开发者反馈与维护闭环**

换句话说，一期必须先解决：

- 项目怎么开始
- Agent 怎么配置
- 本地怎么跑
- 出问题怎么定位
- 质量怎么验证
- 发布前怎么收口
- 上线后问题怎么回到开发者并推动版本更新

这些目标需要与 PDR 中的开发者旅程保持一致：DevKit 不只是把 Agent 跑起来，还要支撑内部开发者和受邀内测开发者完成创建、调试、提交、审核失败修复、版本更新和质量反馈处理。

### 3.2 一期非目标

以下方向不应成为一期主目标：

1. 完整低代码拖拽编排
2. 重型本地 IDE 壳
3. 单 Tool 交互式调试器
4. 单 Skill 交互式调试器
5. 多面板复杂调试工作台
6. 大而全的评测后台
7. 团队协作与企业治理后台
8. 完整开放式开发者市场、结算和分成系统
9. 面向普通用户的自由 API 自动化平台
10. 运行期开放 Skill 市场、用户自选 Skill、任意第三方 Skill 动态复用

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
6. 企业管理端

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
2. **积木编排层**
3. **运行与观测层**
4. **运维质量层**
5. **发布层**

这 5 层共同组成 DevKit 一期最小闭环。

### 6.1 工程底座层

这一层回答：**项目怎么开始，配置放在哪里，运行靠什么命令驱动。**

核心职责：

- 初始化标准目录
- 生成模板文件
- 生成最小配置
- 管理本地状态目录
- 提供统一 CLI 入口

核心对象：

- `agent.toml`：Agent 工程入口 Manifest，承载 Agent 元数据、默认选择、发布边界和对各模块配置的引用；可由 DevKit 根据模块配置生成或刷新
- `agent.lock`：导入资产锁定文件，记录 Skill / Tool / MCP 包来源、版本、hash、许可证、权限摘要和兼容性摘要
- 项目模板：由 `adk init` 生成最小可运行工程
- `prompts/`：Prompt 分层、风格模式和版本文件
- `src/skills/`：Agent 内置 Skill 源码目录，用于定义任务方法、流程、提示词、引用资料和可调用工具清单
- `src/agent_tools/`：开发者自定义 Tool 源码包目录
- `tools/`：builtin / mcp / custom tool /skills 的接入声明、注册、导出与启用配置；
- `packages/`：可选导入包缓存或源码型复用包工作区，不作为运行期动态插件目录
- `models/`：可选模型配置拆分目录
- `permissions/`：权限方案配置目录，定义可启用的 `permission_profile`
- `run_policies/`：运行策略配置目录，定义计划、预算、时延、重试、观测等执行参数
- `tests/`：Tool、协议、线程和治理边界测试目录
- `evals/`：自动化评测目录
- `workspace/`：本地工作区，作为开发态与运行态统一输入输出边界
- `.adk/`：本地状态、缓存、trace、报告、生成物和构建中间产物目录
- `pyproject.toml` / `uv.lock`：Python Tool 场景下的依赖声明与锁定文件（如项目使用 Python Tool）

开发架构草案中的“Rust CLI + Python SDK + Python worker / frozen worker”只作为实现参考，本总纲不强绑定具体技术栈。一期产品心智应先固定：**配置集中、源码有边界、依赖可冻结、测试可复现、产物可打包、运行记录可追溯**。

#### 6.1.1 工程 Manifest 与生成规则

一期建议明确 `agent.toml` 是工程入口 Manifest，但不要求开发者把所有细节手写到一个大文件里。更合理的方式是：各模块维护自己的配置，`agent.toml` 只保留全局元数据、默认选择和模块引用；DevKit 可根据模块配置自动生成、刷新和校验 `agent.toml`。

`agent.toml` 至少承担：

- Agent 元数据：id、name、description、version
- 模块索引：Prompt、Skill、Tool、Model、permission profile、run policy、Workspace 的配置入口
- 默认选择：默认 `prompt_style`、默认 `permission_profile`、默认 `run_policy`
- Profile 覆盖：dev / test / prod / enterprise custom
- 区域与发布目标：目标版本、区域可用性、数据驻留要求、模型 / 工具区域差异和合规声明
- 发布边界：哪些源码、配置、依赖、schema、测试报告和审核摘要进入发布准备
- 可信展示素材引用：能力说明、限制说明、风险提示、更新日志和维护者说明

`agent.toml` 不应承载：

- Skill 的完整任务流程与 Prompt 正文，这些应放在 `src/skills/<skill_id>/`
- Tool 的完整源码，这些应放在 `src/agent_tools/`
- 大段权限矩阵，这些应放在 `permissions/`
- 模型密钥、开发测试额度、Mock Server 凭据和本地调试凭据

建议生成规则：

- `adk init` 生成最小 `agent.toml`。
- `adk schema generate` 根据模块配置刷新 schema 与 manifest 摘要。
- `adk build` 生成 `.adk/build/agent.manifest.json`、`.adk/build/callable.registry.json` 和 `.adk/build/effective-mode.json`。
- `adk check` 校验 `agent.toml` 与各模块配置是否一致。
- `adk publish` 只使用通过检查的 Manifest、锁定文件、schema、依赖和报告。

需要注意：开发者本地配置的模型 provider、API Key、测试额度、Mock Server 和调试凭据，只是开发 / 测试资源，不应被打包进 Agent Artifact，也不应自动成为线上用户运行该 Agent 的 provider。

#### 6.1.2 依赖管理与冻结边界

如果项目包含 Python Tool，一期建议采用可锁定、可复现的依赖管理方式。

最低要求：

- 依赖必须有声明文件
- 依赖必须能锁定版本
- dev 依赖和 runtime 依赖应分离
- 发布前必须能验证“开发态依赖”和“发布态依赖”的一致性
- 构建产物需要记录依赖摘要、schema 摘要和 hash 摘要

参考草案中的做法：

- `pyproject.toml` 维护 Python runtime / dev 依赖
- `uv.lock` 锁定依赖解析结果
- dev SDK 仅用于测试、schema、诊断和打包准备
- runtime SDK 才进入最终运行产物
- CLI 自动生成的 worker bootstrap、schema、manifest、打包 spec 等内部文件应放入 `.adk/build/`，开发者不应手写或依赖其稳定路径
- 开发态工具包与发布态打包产物必须保持 tool id、schema、协议、错误结构和权限元数据一致

这部分属于实现建议，不作为产品层唯一选型。

#### 6.1.3 本地状态与生成物目录

`.adk/` 不只是日志目录，还应承接本地运行状态和 CLI 生成物。

建议结构：

```text
.adk/
├── runs/          # 每次 run 的状态、trace、快照
├── traces/        # 可选 trace 索引或聚合视图
├── reports/       # check/test/publish 报告
├── build/         # CLI 生成的 worker、schema、manifest、打包中间产物
└── cache/         # 依赖、索引、模型或知识处理缓存
```

约束：

- 开发者不应手写 `.adk/build/` 内部文件
- `adk check` 应能重新生成或校验内部生成物
- `adk publish` 应只使用通过检查的配置、schema、依赖锁和构建输入
- `.adk/runs/<run_id>/trace.jsonl` 是运行复盘的核心事实来源

#### 6.1.4 Workspace 生命周期与清理机制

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

#### 6.1.5 Workspace 输入输出目录设计（配置 + 上传）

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

### 6.2 积木编排层

这一层回答：**开发者到底在组装什么，Agent 是由哪些可治理积木拼起来的。**

一期建议把积木层明确拆成以下模块：

1. `Prompt`
2. `Knowledge`
3. `Skill`
4. `Tool`
5. `Model`
6. `Mode`（由 Prompt 风格、权限方案、运行策略组合而成）
7. `TDC`（暂不重构，沿用现有定义）
8. `Workspace`

积木层的基本心智是：`Skill` 定义任务方法，`Tool` 提供动作能力，`Mode` 选择本次运行采用的风格、权限与运行策略。三者可以在运行时进入统一调度与追踪链路，但在项目结构和配置文件中必须分层维护，避免一个章节或一个配置文件承担过多职责。

#### 6.2.1 Prompt 模块

Prompt 不是一段孤立文本，而是一个有来源、有层级、有版本、有风格模式、有变量注入规则的系统。

一期至少要有以下概要能力：

**1）Prompt 分级 / 分层（重构版）**

Prompt Stack 建议固定为 7 层，并明确每层“谁提供、作用范围、何时生效、是否可覆盖”。这里不再把 `Mode` 直接写成 Prompt 层，而是把“Prompt 风格模式”作为可选叠加包挂载到开发者 Agent Prompt、Skill Prompt 或用户偏好 Prompt 之上。

| 层级 | 推荐名称 | 提供方 | 作用范围 | 生效时机 | 主要作用 | 覆盖约束 |
|---|---|---|---|---|---|---|
| L0 | 平台根系统提示词 | 平台 | 全平台、全 Agent | 全程 | 安全底线、合规红线、平台不可违约束 | 不可被覆盖 |
| L1 | 企业治理提示词 | 企业 / 组织管理员 | 企业内每一个 Agent | Agent 安装、启动和运行时 | 企业制度、行业合规、数据处理边界、品牌表达底线 | 不可突破 L0；可收紧开发者与用户配置 |
| L2 | 开发者 Agent 定义提示词 | Agent 开发者 | 当前 Agent | Agent 启动和运行时 | Agent 角色、能力边界、默认工作方式、长期行为约束 | 不可突破 L0/L1 |
| L3 | Skill / Tool 任务提示词 | 开发者 / Skill 提供方 | 当前 Skill 或 Tool 调用 | 命中 Skill / Tool 时 | 任务 SOP、工具使用规范、输入输出要求、局部业务规则 | 不可突破 L0/L1/L2 |
| L4 | 用户全局偏好提示词 | 用户 | 该用户使用的所有 Agent | 用户运行任一 Agent 时 | 用户长期偏好，如语言、格式、详细程度、常用约束 | 只能表达偏好，不能授权或突破治理边界 |
| L5 | 用户 Agent 级定制提示词 | 用户 | 该用户安装 / 使用的某一个 Agent | 运行该 Agent 的所有 Session | 针对某个 Agent 的持久定制，如报告格式、默认口径、固定上下文 | 高于 L4，但不能突破 L0-L3 |
| L6 | 本次用户任务提示词 | 用户 | 当前 Run / 当前 Thread | 每次任务输入时 | 用户本次真实目标、附件说明、临时约束、交付要求 | 最高任务意图层，但不能突破 L0-L5 的安全与治理边界 |

执行顺序按 L0 → L6 合并。冲突处理不再简单理解为“后层覆盖前层”，而是遵循：

1. **安全与合规约束向上锁定**：L0/L1 的禁止项和强制项不可被下层覆盖。
2. **能力声明由开发者定义，授权由权限策略决定**：L2/L3 可以声明能力和使用方式，但不能自行授予工具权限。
3. **用户层只表达偏好和任务目标**：L4/L5/L6 可以改变表达风格、输出格式、业务偏好和本次目标，但不能提高权限、绕过审批或改变企业红线。
4. **局部任务规则优先于通用角色规则**：在不冲突的前提下，L3 的 Skill / Tool SOP 优先于 L2 的通用 Agent 行为。
5. **本次任务意图优先于长期偏好**：在不突破上层约束的前提下，L6 可以覆盖 L4/L5 中与本次任务相关的可变偏好。

**2）Prompt 风格模式与版本管理**

一个 Agent 可以提供多个可选的 Prompt 风格模式。它不是权限模式，也不是运行环境模式，而是 Prompt Stack 中可选择的“风格 / 方法论叠加包”。

典型示例：

- `concise`：简洁直接，只输出结论和关键依据
- `professional`：正式商务风格，适合报告和对外材料
- `research`：研究分析风格，强调证据、引用和不确定性
- `creative`：创意发散风格，适合命名、营销和构思
- `step_by_step`：过程透明风格，输出步骤、假设和推导摘要

产品要求：

- 开发者可以为 Agent 声明多个 Prompt 风格模式
- 用户可以在运行前选择允许范围内的风格模式
- 企业可以禁用不符合组织要求的风格模式（如过度创意、过度口语化）
- 风格模式可绑定到 Agent Prompt、Skill Prompt 或输出模板，但不能覆盖 L0/L1 的治理约束
- tracing 必须记录本次实际使用的 `prompt_style`、Prompt 版本、来源层级和被覆盖片段

Prompt 版本管理要求：

- Prompt 文件跟随代码版本管理
- 每次改动可追溯到版本差异
- 可以比较不同版本 Prompt 的变更
- 发布时能知道当前包实际带的是哪个 Prompt 版本
- Prompt 风格模式本身也要有版本号，避免“同一风格名但内容已漂移”

**3）变量注入机制**

一期至少要支持：

- `{{variable}}` 形式的变量占位
- 变量来源显式区分：平台注入 / 企业注入 / 开发者配置 / Skill 注入 / 用户全局偏好 / 用户 Agent 级定制 / 本次用户输入 / Workspace 元数据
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

#### 6.2.3 Skill 模块

`Skill` 是 Agent Artifact 中的一类内置资产，用于封装“如何完成一类任务”的过程知识、操作流程、Prompt、模板资源、输入输出结构和可调用工具清单。它可以在运行时被 Planner 调度，也可以被上层 Skill 复用，但产品归属仍是当前 Agent 的内部资产。

目录心智：

- Skill 源码放在 `src/skills/<skill_id>/`。
- `src/skills/<skill_id>/skill.toml` 是 Skill 入口配置。
- `src/skills/<skill_id>/prompt.md` 是 Skill 局部任务提示词 / SOP。
- `src/skills/<skill_id>/assets/` 放模板、静态参考材料、脚本片段等随 Skill 版本管理的资源。
- `tools/` 只管理工具接入，不放 Skill 定义本体。

设计约束：

- 注册归属：通过构建过程生成 `skill_invocation` 调度入口，但 Skill 不脱离 Agent Artifact 独立运行。
- 调用形态：可被 Planner 当作受控任务方法调度，也可由上层 Skill 复用。
- 维护方式：跟随 Agent 版本更新、审核、回滚，不为一期单独建立面向终端用户的 Skill 上架、购买或自由配置入口。
- 运行边界：Skill 内部只能调用其 `allowlist` 中已注册、已启用、已通过权限检查的 Tool。

Skill 至少应定义：

- 任务目标：这个 Skill 解决什么问题。
- 输入输出：输入 schema、输出 schema、错误语义。
- Prompt：使用哪个局部 Prompt 和风格兼容范围。
- Tool allowlist：可调用哪些 builtin / MCP / custom tool。
- Model：需要哪类运行能力或模型映射。
- Knowledge：依赖哪些知识挂载。
- 权限与 TDC：需要哪些能力权限、受哪些交付边界约束。

一期重点是把 `Skill` 写清楚、能在完整线程里稳定运行，而不是做复杂 Skill 调试器。

Skill 复用采用开发期受控复用模式：

- 可以从组织内模板、平台自营模板或受信任来源导入 Skill。
- 导入后落到 `src/skills/<skill_id>/`，并写入 `agent.lock`。
- 发布时必须把引用的 Skill 固化到当前 Agent Artifact 中，并记录来源、版本、hash 和授权。
- 线上运行时不临时拉取未知 Skill，也不让终端用户自由组合 Skill。

Skill 分享采用“Skill 包”规则，而不是把 Skill 伪装成 Tool：

- 分享对象：`src/skills/<skill_id>/` 目录、Skill 元数据、Prompt、输入输出 schema、测试夹具、可选模板资源。
- 不直接分享：开发者本地密钥、用户数据、运行 trace 原文、未脱敏知识库内容。
- 依赖声明：Skill 可以声明依赖哪些 builtin / MCP / custom tool、knowledge mount、运行能力、Prompt 风格模式。
- 导入规则：导入时允许重命名 `skill_id`、选择性接受依赖、映射本地 Tool、生成迁移提示。
- 固化规则：导入后 Skill 成为当前 Agent Artifact 的内部资产，跟随当前 Agent 审核、发布、回滚。

Skill 包最小元数据建议：

```toml
[package]
type = "skill"
id = "research_report"
version = "1.2.0"
publisher = "agent-store.official"
license = "Apache-2.0"
source = "agentstore://skills/research_report"
hash = "sha256:..."

[compatibility]
adk = ">=0.3.0"
agent_manifest = ">=1.0"
platform = ["desktop", "cloud"]
regions = ["cn", "intl"]

[share]
visibility = "organization" # private / organization / platform_trusted / public_reviewed
allow_fork = true
allow_modify = true
requires_review_on_import = true

[dependencies]
builtin_tools = ["builtin.web_search", "builtin.web_read"]
mcp_tools = []
custom_tools = []
knowledge_mounts = ["knowledge/research"]

[security]
required_capabilities = ["web.read", "workspace.read", "workspace.write"]
secret_refs = []
data_classes = ["public_web", "workspace_user_file"]
```

推荐最小 `skill.toml` 心智：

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

[package]
version = "1.0.0"
source = "local"
license = "project-internal"

[share]
visibility = "private"
allow_fork = true
requires_review_on_import = true
```

#### 6.2.4 Tool 模块

Tool 是最需要被工程化和治理化的积木。

Tool 建议按来源分成 3 类，并和 Skill 一起生成统一可调用注册表：

1. `builtin`（平台内置）
2. `mcp`（MCP Server 提供，含本地 MCP 解析）
3. `custom`（开发者自定义）

Skill 不作为 Tool 来源，但可作为 `skill_invocation` 进入统一可调用注册表。这样开发者看到的文件结构仍然清楚：Skill 在 `src/skills/`，Tool 接入声明在 `tools/`；运行时调度心智统一。

Tool 与 MCP 的分享规则应尽量一致，但不强制所有自定义 Tool 都封装成 MCP：

- `mcp` 的天然分享单元是 MCP Server 声明和其暴露的 tool 集合。
- `custom` 的天然分享单元是 Tool Package，包括源码 / 构建产物、schema、权限元数据、依赖、测试和许可证。
- DevKit 应允许自定义 Tool Package 生成 MCP 兼容适配层，便于跨 Agent、跨运行环境复用。
- 如果自定义 Tool 需要长期跨团队复用，推荐提供 MCP 兼容出口；如果只在当前 Agent 内使用，可以保持 native custom 形态。
- 无论是 MCP 还是 custom，导入后都必须进入同一套 `tool_id`、schema、权限、auth、沙箱和测试规则。

因此一期不需要另起完全不同的分享体系，而应采用统一 `Tool Package Manifest`，其中 `type` 区分 `mcp` 和 `custom`，并允许 `custom` 声明 `mcp_compatible = true`。

所有可调度能力必须走统一执行契约：

- 统一参数校验
- 统一权限判定
- 统一审计字段
- 统一输出结构
- 统一错误语义

并补充统一治理元数据：

- 统一 `auth` 声明（token 来源、作用域、刷新策略）
- 统一能力权限声明（如 `workspace.read`、`workspace.write`、`web.read`、`message.send`、`payment.pay`）
- 统一权限相关参数声明（如路径、域名、收件人、金额、endpoint、method、scope）
- 统一控制策略声明（自动放行、用户确认、管理员审批、双重审批、拒绝、审计等级）
- 统一工具来源说明（builtin、MCP server、自定义工具、Skill 调度入口），但它不替代权限判定

也就是说，模型看到的是统一调用接口，不应因为来源不同而改变调用心智；但产品治理上仍需区分外部工具调用和 Agent 内置 Skill 调度。

对外发调用链（尤其 MCP / HTTP）建议增加数据脱敏网关（Privacy Gateway）。

- 默认对姓名、账号、手机号、邮箱等字段做识别
- 通过策略决定“脱敏后再外发”或“允许明文外发”
- 明文外发必须有显式合规声明与审计记录

一期至少要支持：

**1）代码即 Schema**

- 通过 SDK / 装饰器从类型注解与文档生成 schema
- 自动生成模型可见的 Tool 描述

**1.1）统一接入声明（必须清晰）**

不管是 `builtin`、`mcp`、`custom` 还是 `skill_invocation`，最终都应进入统一可调用注册表。统一注册表的最小字段建议如下：

```toml
[callable]
id = "builtin.web_search"
type = "builtin" # builtin / mcp / custom / skill_invocation
name = "Web Search"
description = "Search public web pages."

[schema]
input = "schemas/input.json"
output = "schemas/output.json"

[permissions]
required_capabilities = ["web.read"]
permission_relevant_parameters = ["query", "domains"]
default_control = "auto_permissions"
audit_level = "standard"

[runtime]
sandbox = true
network = "policy_controlled"
```

统一字段含义：

- `id`：全局唯一可调用 id。
- `type`：来源类型，取值为 `builtin`、`mcp`、`custom`、`skill_invocation`。
- `schema`：输入输出结构，供模型调用、校验和测试使用。
- `permissions`：能力权限、参数边界、控制策略和审计级别。
- `runtime`：一期不展开运行实现细节，默认按平台沙箱策略运行。

**1.2）各类型接入方式**

`builtin` 接入：

- 开发者只引用平台内置工具 id，不实现代码。
- 在 `tools/builtin.toml` 中声明本 Agent 允许引用哪些 builtin。
- 需要声明使用目的、能力权限、参数范围和默认控制策略。

```toml
[[tool]]
id = "builtin.web_search"
type = "builtin"
required_capabilities = ["web.read"]
domains = ["allowlist_or_policy"]
default_control = "auto_permissions"
```

`mcp` 接入：

- 在 `tools/mcp.<name>.toml` 中声明 MCP server。
- DevKit 解析 server、拉取 tool list、映射为统一 schema 和权限元数据。
- MCP 暴露的每个 tool 都必须显式进入 export / allowlist，不能默认全量开放。

```toml
[mcp]
id = "mcp.github"
transport = "stdio"
command = "github-mcp-server"

[[mcp.export]]
id = "mcp.github.create_issue"
required_capabilities = ["ticket.create"]
default_control = "user_confirm"
```

MCP 分享包建议字段：

```toml
[package]
type = "mcp"
id = "github_mcp"
version = "0.4.1"
publisher = "trusted-org"
source = "registry://mcp/github"
license = "MIT"
hash = "sha256:..."

[mcp]
server_id = "mcp.github"
transport = "stdio"
command = "github-mcp-server"

[share]
visibility = "organization"
allow_fork = false
requires_review_on_import = true

[[exports]]
id = "mcp.github.create_issue"
required_capabilities = ["ticket.create"]
default_control = "user_confirm"
auth_refs = ["GITHUB_TOKEN"]
```

`custom` 接入：

- 在 `src/agent_tools/` 中写 `@tool` 函数。
- 在 `tools/custom.<name>.toml` 或 `agent.toml` 中声明 source、package、export、权限和认证。
- DevKit 负责发现、生成 schema、注册、测试和发布前一致性检查。

```toml
[custom]
id = "weather_tools"
source = "src/agent_tools"
package = "agent_tools"
export = ["weather.current", "weather.forecast"]

[permissions.default]
required_capabilities = ["web.read", "secret.use"]
auth_ref = "WEATHER_API_KEY"
```

Custom Tool 分享包建议字段：

```toml
[package]
type = "custom"
id = "weather_tools"
version = "1.0.0"
publisher = "team-data"
source = "git+ssh://git.example.com/agent-tools/weather.git"
license = "internal"
hash = "sha256:..."

[custom]
source = "src/agent_tools"
package = "agent_tools"
export = ["weather.current", "weather.forecast"]
mcp_compatible = true
mcp_adapter = "generated"

[dependencies]
python = ">=3.11"
packages = ["httpx>=0.27"]

[share]
visibility = "organization"
allow_fork = true
allow_modify = true
requires_review_on_import = true

[permissions.default]
required_capabilities = ["web.read", "secret.use"]
auth_refs = ["WEATHER_API_KEY"]
```

Custom Tool 与 MCP 的关系：

- 统一项：schema、权限元数据、auth、测试、hash、许可证、导入锁定、审核摘要。
- 差异项：MCP 以 server 暴露 tool；custom 以源码 / 包 / 构建产物暴露 tool。
- 推荐策略：共享规则一致，运行接入形态可不同；需要生态化复用时由 DevKit 生成 MCP 兼容适配层。

`skill_invocation` 接入：

- Skill 本体定义在 `src/skills/<skill_id>/skill.toml`。
- DevKit 根据 Skill 定义生成可调度入口。
- Skill 内部可调用哪些 Tool，由 `skill.toml` 的 `[tools].allow` 决定。

```toml
[skill]
id = "research_report"
prompt = "prompt.md"

[tools]
allow = ["builtin.web_search", "builtin.web_read", "builtin.workspace_file"]
```

**1.3）启用与注册流程**

建议固定为“源码声明 → 发现 → 导出 → 注册 → 启用 → 预检 → 运行”的流程：

1. 源码声明：开发者在约定源码目录中编写 `@tool` 函数或等价声明
2. 发现：`adk check` 扫描工具包，解析 tool id、描述、入参类型、返回结构和权限声明
3. 导出：`agent.toml` 的 tool export list 明确最终允许进入 Agent 的工具清单，避免实验函数被误发布
4. 注册：`adk tool register` 或 `adk check` 自动生成 registry / schema / manifest
5. 启用：Skill 的 allowlist 显式启用需要调用的工具
6. 预检：校验 schema、权限、auth、依赖、可达性和导出边界
7. 运行：仅已导出、已注册、已启用且通过预检的工具可在 run 中被调用

**1.4）导入、分享与锁定流程**

`Skill`、`MCP`、`custom Tool` 都应遵循同一条受控复用流程：

```text
发现 / 指定来源 → 拉取元数据 → 安全与许可证预检 → 依赖映射 → 导入到本地目录 → 写入锁定文件 → 生成 schema / registry → 测试 → 纳入发布审核
```

导入时至少检查：

- 来源是否可信，hash 是否匹配，包是否被撤回或标记高风险。
- 许可证是否允许当前 Agent 使用、修改、再分享或商业化。
- `tool_id` / `skill_id` 是否冲突，是否需要 namespace 或重命名。
- 权限能力是否超出当前 Agent 或组织策略允许范围。
- secret / auth 引用是否只导入引用名，不导入密钥值。
- 区域可用性、数据驻留和外部网络访问是否符合目标发布区域。
- 测试夹具是否通过，导入后 schema 是否稳定。

分享时至少生成：

- 包 manifest：类型、id、版本、发布者、来源、hash、许可证、兼容性。
- schema 摘要：输入、输出、错误结构。
- 权限摘要：能力权限、参数边界、默认控制策略、审计等级。
- 依赖摘要：builtin / MCP / custom / knowledge / runtime capability。
- 测试摘要：最小用例、mock、预期输出或错误。
- 安全摘要：secret 引用、数据类型、网络访问、区域约束。

`agent.lock` 或等价锁定文件应记录所有导入资产：

```toml
[[imports]]
type = "skill"
id = "research_report"
version = "1.2.0"
source = "agentstore://skills/research_report"
hash = "sha256:..."
imported_as = "research_report"
review_status = "local_checked"

[[imports]]
type = "custom"
id = "weather_tools"
version = "1.0.0"
source = "git+ssh://git.example.com/agent-tools/weather.git"
hash = "sha256:..."
imported_as = "weather_tools"
mcp_compatible = true
review_status = "local_checked"
```

**1.5）Custom Tool 源码边界**

Python Tool 场景可采用固定源码边界：

- `src/agent_tools/` 作为默认工具包目录
- 一个 Agent 项目围绕一个主题工具包
- 一个主题工具包下可以有多个 `@tool` 函数
- 开发者主要维护业务函数、内部模块和少量配置
- `@tool` 函数作为代码即 schema 的来源
- `agent.toml` 中维护 `tools.export` 作为发布边界
- CLI 生成工具 schema、worker 启动文件、manifest 和打包输入
- 开发态与发布态使用同一套 tool id、schema 和通信协议，减少“本地可用、发布失败”的差异

这部分属于实现参考，不要求一期把所有 worker / freeze / bundle 细节写死。

**1.6）本地 MCP 解析（必须）**

本地 MCP 需要被 DevKit 显式解析与校验：

- 支持从 `tools/mcp/` 或 `mcp.json` 解析 server 定义
- 支持 `stdio` / `http(sse)` 连接方式
- 校验 server 可达性、tool 列表、参数 schema
- 将 MCP tool 映射为统一 Tool 契约（含错误结构）

**1.7）运行边界（暂不细化）**

一期不在产品总纲中展开 worker、driver、冻结格式或具体进程模型。默认原则是：所有 Tool 和 Skill 调度都在平台受控沙箱边界内运行。

落地规则：

- 工具来源不决定权限等级。
- 权限等级由能力权限、参数范围、作用范围和控制策略决定。
- 沙箱默认只能访问授权 workspace，默认禁用系统敏感路径。
- 网络访问默认由权限策略控制，未声明不得访问。
- 开发态与发布态应保持 tool id、schema、协议、错误结构和权限元数据一致。
- tracing 记录 `callable_id`、`type`、schema 版本、权限决策和沙箱策略摘要，不展开底层运行实现。

**2）权限元数据**

Tool 权限元数据应从“动作标签”升级为“能力权限 + 参数范围 + 控制策略”。

每个 Tool 至少声明：

- `required_capabilities`：需要哪些能力权限
- `permission_relevant_parameters`：哪些入参会影响权限边界
- `default_control`：默认控制策略
- `audit_level`：审计等级
- `auth_ref`：凭据引用（如需要）
- `source_ref`：工具来源引用（如 builtin、mcp server、自定义工具声明、Skill 调度入口），一期可选
- `rate_limit` / `budget`：限速与预算控制（如需要）

能力权限必须边界清晰，但不应要求一个业务动作只能绑定一个权限。真实工具调用可以同时需要多个能力权限，例如“读取 workspace 文件后发送邮件”同时需要 `workspace.read` 与 `message.send`。

更合理的原则是：**能力权限可以组合，但各自语义维度不能重叠**。同一次工具调用可以声明多个能力权限；每个能力权限只表达一个清晰维度，避免在多个相近能力之间做重复选择。

建议把能力权限理解为以下几类可组合维度：

1. 资源访问维度：访问什么资源，如 workspace、knowledge、web
2. 动作效果维度：产生什么副作用，如 write、delete、send、publish、pay
3. 业务对象维度：作用于什么业务对象，如 ticket、record、order、payment
4. 控制流程维度：是否需要 ask、confirm、admin approval
5. 身份与凭据维度：是否使用 secret 或代表用户身份

工具可以组合多个维度，但同一维度内要避免语义重叠。例如：发送邮件用 `message.send`，不要同时再用 `content.publish`；创建 Jira Issue 用 `ticket.create`，不要再额外声明泛化的 `record.create`。

建议的能力权限包括但不限于：

- Agent 行为：`agent.plan`、`agent.ask`
- Workspace：`workspace.read`、`workspace.write`、`workspace.delete`
- Knowledge：`knowledge.read`
- Web：`web.read`
- 用户交互与审批：`user.ask`、`user.confirm`、`admin.approval`
- 执行：`sandbox.execute`
- 消息外发：`message.send`
- 内容发布：`content.publish`
- 工单与任务：`ticket.create`、`ticket.update`、`ticket.close`
- 普通业务记录：`record.create`、`record.update`、`record.delete`
- 订单与支付：`order.create`、`order.update`、`order.cancel`、`payment.pay`、`payment.refund`、`payment.subscribe`
- 数据流转：`data.export`、`data.import`
- 凭据与身份：`secret.use`、`identity.act_as_user`

边界规则：

- `workspace.*` 只管授权 workspace 内文件，不管外部系统文件
- `web.read` 只读公开或授权网页，不表达发送、发布或业务写入
- `message.send` 只表达点对点消息发送，不表达内容发布到公开空间
- `content.publish` 只表达发布到公开或组织空间，不表达工单、订单或支付
- `ticket.*` 只表达工单、Issue、任务对象，不再叠加宽泛的兜底业务变更权限
- `order.*` 表达商业承诺，`payment.*` 表达资金动作，二者需要分开
- `data.export/import` 表达数据批量流转，不替代 workspace 文件读写权限
- `secret.use` 表示通过 `auth_ref` 间接使用凭据；`secret.read` 默认不作为 Agent 可申请能力
- 如遇 CRM、Notion 等普通业务记录，可后续定义 `record.create/update/delete`，但不要与 `ticket.*`、`order.*`、`payment.*` 重叠

建议支持策略路由示例：

- “所有映射到 `workspace.delete` 或 `record.delete` 的 Tool，在本地运行阶段强制用户确认”。
- “所有映射到 `payment.*` 或 `order.*` 的 Tool，在企业 profile 中默认拒绝，显式启用后必须管理员审批”。
- “所有 `message.send` 必须展示收件人、正文摘要和附件清单，确认后才能发送”。

**2.1）风险等级分层（必须显式）**

风险分级建议从旧的“动作语义标签 + 风险等级”升级为“能力权限 + 权限相关参数 + 作用范围 + 控制策略”的四要素模型。

**A. 风险判定输入**

- `required_capabilities`：本次工具调用实际需要的能力权限
- `permission_relevant_parameters`：路径、域名、收件人、金额、订单对象、endpoint、method、scope 等
- `scope`：workspace 内 / workspace 外、企业内 / 企业外、只读 / 写入 / 删除、测试环境 / 生产环境
- `control`：是否需要用户确认、管理员审批、双重审批、沙箱、审计

说明：不再要求每个 Tool 单独声明 `read/write/send/delete/execute` 这类动作标签。动作语义应优先通过能力权限和权限相关参数表达，例如 `workspace_file.action=delete` 映射到 `workspace.delete`。

**B. 建议风险等级**

| 风险等级 | 典型能力权限 | 典型场景 | 默认控制策略 |
|---|---|---|---|
| `R0` | `agent.plan`、`agent.ask`、`user.ask` | 只规划、只澄清、不读取外部资源、不执行工具副作用 | 自动放行 + 基础审计 |
| `R1` | `workspace.read`、`knowledge.read`、受限 `web.read` | 只读 workspace、知识库或受控公开网页 | 自动放行 + 审计；企业可限制域名 |
| `R2` | `workspace.write`、`data.export`、`sandbox.execute` | 写入 `workspace/output/**`、生成 artifact、沙箱内数据处理 | 策略放行 + 参数范围校验 + 审计；沙箱默认禁网 |
| `R3` | `message.send`、`content.publish`、`ticket.create/update`、`record.create/update` | 发消息、发布内容、创建或修改业务对象 | 默认用户确认；企业可要求管理员审批 |
| `R4` | `workspace.delete`、`record.delete`、`order.*`、`payment.*`、`secret.use`、`identity.act_as_user` | 删除、订单 / 支付、使用高敏凭据、代表用户身份操作 | 默认拒绝或强审批；启用时双重确认 + 强审计 |

**C. 默认控制策略（落地规则）**

- 权限来源优先级：平台安全底线 > 企业配置 > 用户配置 > 开发者默认配置 > 平台默认建议
- 禁止优先于允许，上层配置优先于下层配置，范围取交集，阈值取更严格值
- 确认 / 审批强度按 `auto_permissions < user_confirm < admin_approval < dual_approval < deny` 递增
- 最终生成 `effective_policy`，运行时只信任 `effective_policy`
- 高风险事件（`R3/R4`）必须在 tracing 中单独记录权限决策、确认 / 审批链路、参数摘要和执行结果

要求：

- 任一 Tool 必须声明 `required_capabilities` 和权限相关参数
- 开发者只能声明工具需要什么权限以及推荐策略，不能自我授权
- 用户和企业选择的是权限方案，底层落到能力权限、工具开关、参数范围和控制策略
- 越权参数必须被拦截，不能只检查“工具是否启用”

**2.2）平台原子工具 / builtin tools 一期最小能力清单（必须）**

`builtin` 工具应与工具权限矩阵保持一致。一期 P0 不追求“大而全”，只保留通用、边界清晰、必须治理、开发者重复造轮子成本高的原子能力：

1. `web_search`：用于受控联网检索
2. `web_read`：用于读取 URL / 只读 HTTP 内容，不能提交表单或执行写操作
3. `workspace_file`：用于授权 workspace 内文件读写管理，不访问系统任意路径
4. `knowledge_search`：用于检索已挂载知识库，不联网、不读任意本地文件
5. `ask_user`：用于向用户询问补充信息，不代表授权
6. `confirm_action`：用于对具体高影响动作做确认，不执行业务动作
7. `sandbox_execute`：用于受控代码或命令执行，默认只能访问 workspace，默认禁网
8. `send_message`：用于发送邮件、IM、短信或通知，发送前通常需要确认

补充约束：

- 上述 builtin tools 必须支持统一输入 schema、统一错误结构、统一审计字段
- `sandbox_execute` 必须默认禁用外网与系统敏感路径访问
- `confirm_action` 必须可关联具体风险动作、参数摘要、权限决策和审批结果
- 文件上传解析、文档导出、表格处理、结构化转换不建议作为 P0 原子工具；可由平台输入预处理、`workspace_file`、`sandbox_execute`、模型或自定义工具承接
- 外部系统写入、工单、支付、下单不建议抽象为通用原子工具；应由语义明确的自定义工具或托管连接器承接，并声明对应能力权限

**2.3）Access Token 自动化与 API 权限矩阵（必须）**

Tool 接入外部 API 时，应支持 token 自动化与权限矩阵控制。

这里的“外部 API 接入”指平台、应用维护方、企业系统维护方或受邀开发者把 API 抽象成受控 Tool，不表示普通终端用户可以自由填写任意 API endpoint 或把个人自动化脚本直接接给 Agent 执行。用户自带 API provider 只属于模型运行资源来源，不等同于业务 API Tool 接入。

Access Token 能力：

- 支持 `auth_ref` 引用（环境变量 / 本地密钥链 / Secret Manager）
- 支持 token 自动刷新（refresh token 或短期凭证续签）
- 支持过期检测、重试刷新、失败降级
- tracing 默认脱敏，不记录明文 token

API 权限矩阵能力：

- 按 `tool_id + required_capabilities + endpoint + method + scope + profile` 定义可调用权限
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

MCP 工具执行错误也必须返回结构化错误信息。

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

- 运行能力声明：基础文本生成、长上下文、工具调用、结构化输出、代码能力、多模态、低延迟、高可靠、企业合规路由等
- 默认模型 / 默认运行能力映射
- 按 Skill 指定模型或运行能力要求
- Provider 配置引用（仅用于本地开发、平台路由或企业策略，不应让普通用户直接选择具体模型）
- endpoint / deployment / API version
- token / timeout / budget 限制
- fallback 策略
- 禁用策略
- 与 `run_policy` 联动的动态路由策略
- 中国大陆版 / 国际版的 provider 可用性、数据驻留和合规差异

产品目标是让开发者能明确回答：

- 当前线程实际使用了哪类运行能力，以及本地调试时映射到了哪个模型
- 为什么用了这个模型或运行能力映射
- 某个 Skill 为什么命中这套模型映射
- 是否因为 `run_policy` 自动选择发生了模型切换
- 该 Agent 上线后需要平台提供什么运行能力，而不是依赖开发者本地 API Key

边界要求：

- 普通用户侧不暴露具体模型选择器，产品应展示“运行能力”而不是模型清单。
- 开发者自带认可 API provider 或平台测试 LLM 额度只用于开发、调试和本地任务试跑。
- Agent Artifact 只声明所需运行能力、区域要求和能力降级策略，不携带开发者测试 provider 密钥。
- 企业可限制员工是否允许使用自带 API provider、本地模型或特定区域 provider。

#### 6.2.6 Mode 模块（选择结果，不做大而全配置文件）

Mode 不建议再设计成一个承载所有内容的独立大配置文件，否则会重新把“Prompt 风格”“权限管理”“模型路由”“运行策略”混在一起。

一期建议把 Mode 理解为一次运行的**选择结果**，由 3 类独立配置合成：

1. `prompt_style`：Prompt 风格模式，配置在 `prompts/styles/`。
2. `permission_profile`：权限方案 / 控制策略，配置在 `permissions/`。
3. `run_policy`：运行策略，配置在 `run_policies/`。

`agent.toml` 只声明默认选择和可选集合；各配置文件内部通过 `enabled`、`default`、`visibility` 控制是否可用。DevKit 在 `adk build` 或 `adk run` 时生成 `.adk/build/effective-mode.json`，记录最终命中的 `prompt_style`、`permission_profile` 和 `run_policy`。

这样比单独维护大而全的 Mode 文件更清楚：风格、权限和运行策略分别在自己的模块内定义，Mode 只是合成后的结果。

**1）Prompt 风格模式（用户可选）**

Prompt 风格模式用于决定 Agent “怎么表达、用什么方法论回答、输出形态偏正式还是偏简洁”。

特点：

- 由开发者提供可选项，用户在允许范围内选择
- 企业可禁用部分风格模式
- 可绑定 Prompt 版本、输出模板、引用格式和说明深度
- 不能改变工具权限，不能绕过审批，不能突破企业治理提示词

示例：

- `concise`
- `professional`
- `research`
- `creative`
- `step_by_step`

推荐配置位置：`prompts/styles/<style_id>.toml`。

```toml
[prompt_style]
id = "research"
name = "Research"
enabled = true
default = false
visibility = "user_selectable" # hidden / user_selectable / enterprise_only
prompt_overlay = "research.md"
compatible_skills = ["*"]
```

**2）权限方案（Mode 内的治理配置）**

权限方案用于决定 Agent “能做什么、做到什么范围、什么情况下需要确认或审批”。

它应参考工具权限矩阵设计，底层落到：

- 能力权限：如 `workspace.read`、`workspace.write`、`web.read`、`sandbox.execute`、`message.send`、`payment.pay`
- 工具开关：哪些工具在当前 Mode 下启用
- 参数范围：路径、域名、收件人、金额、endpoint、method、scope 等
- 控制策略：自动放行、用户确认、管理员审批、双重审批、拒绝、审计等级

建议内置的权限方案：

| 权限方案 | 允许能力概述 | 默认限制 |
|---|---|---|
| `plan_only` | 只允许计划和澄清 | 禁止工具执行、联网、文件写入、外发和业务变更 |
| `ask_only` | 只允许补充提问 | 禁止外部工具执行和副作用 |
| `offline_readonly` | 读取 workspace 和 knowledge | 禁止联网、写入、删除、执行、外发 |
| `web_research` | 联网只读研究 | 禁止写入、删除、外发、外部业务变更 |
| `file_output` | 读取资料并写入 `workspace/output/**` | 禁止覆盖和删除，除非显式允许 |
| `sandbox_data_processing` | 沙箱执行 + workspace 读写 | 沙箱默认禁网，只能访问 workspace |
| `send_with_confirm` | 外发消息前确认 | 收件人、附件和正文摘要必须确认 |
| `record_change_approval` | 普通业务记录创建 / 更新 | 默认用户确认，企业可要求管理员审批 |
| `strict_enterprise` | 企业严格模式 | 默认只读，禁止联网、写入、执行、外发、支付和下单 |

推荐配置位置：`permissions/<profile_id>.toml`。

```toml
[permission_profile]
id = "web_research"
enabled = true
default = true
visibility = "user_selectable" # hidden / user_selectable / enterprise_only

[tools]
allow = ["builtin.web_search", "builtin.web_read", "builtin.workspace_file"]

[capabilities]
allow = ["web.read", "workspace.read", "workspace.write"]
deny = ["message.send", "payment.pay", "workspace.delete"]

[controls]
default = "auto_permissions"
high_risk = "user_confirm"
```

权限方案合成优先级：

```text
平台安全底线 > 企业配置 > 用户配置 > 开发者默认配置 > 平台默认建议
```

合成后生成 `effective_policy`。运行时只根据 `effective_policy` 判断工具调用是否允许。

**3）运行策略（系统可自动选择）**

运行策略命名为 `run_policy`，避免和权限执行混淆。它用于决定 Agent “怎么组织一次运行”，但不决定工具是否可用、参数是否越权、是否需要审批。这些都归 `permission_profile`。

`run_policy` 只表达以下运行编排参数：

- 计划形态：是否生成计划、计划是否展示给用户、是否允许运行中重规划。
- 模型路由：默认运行能力、推理强度、上下文长度、fallback 顺序。
- 预算与时延：最大 token、最大成本、最大运行时长、单步超时。
- 重试与终止：失败重试次数、是否允许自我修正、何时终止或降级输出。
- 观测粒度：tracing 摘要 / 详细级别、是否记录 Prompt 渲染快照、是否记录中间 artifact 摘要。
- 可解释性：tracing 中记录“为何选择该运行策略”和“为何命中该权限方案”。

推荐配置位置：`run_policies/<policy_id>.toml`。

```toml
[run_policy]
id = "balanced"
enabled = true
default = true

[planning]
enabled = true
show_plan = true
allow_replan = true

[budget]
max_tokens = 64000
max_runtime_seconds = 600

[retry]
max_attempts = 2
self_correction = true

[observability]
trace_level = "standard"
record_prompt_snapshot = true
```

明确不属于 `run_policy` 的内容：

- 工具是否启用
- 工具能访问哪些路径、域名、收件人、金额或 endpoint
- 某个工具调用是否需要用户确认或管理员审批
- 高风险动作是否拒绝

这些内容全部归 `permission_profile`，避免开发者和用户在两个地方做同一类选择。

建议命名约定：

- `prompt_style` 表示 Prompt 风格
- `permission_profile` 表示权限方案
- `run_policy` 表示运行策略
- `mode` 表示一次运行最终选择结果，不建议在配置底层混成一个不可解释字段

目标：既允许用户选择不同 Agent 风格，也让企业、开发者和平台能清楚治理工具权限。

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
- 期望 Tool 调用
- 安全与边界测试
- 版本回归对比
- 不支持期望输出，需要开发者自己去查看

同时建议把 Prompt 单测收敛到 `agent-test-suite` 中：

- Prompt 改动后自动回归关键用例
- 防止“修一个问题，引入多个新问题”

#### 6.4.3 开发者反馈与维护闭环

PDR 明确要求 Agent 质量反馈能触达开发者或维护方，并推动确认、追问、修复、版本发布和用户回告。因此 DevKit 不应只覆盖发布前验证，也应为上线后维护预留最小闭环。

一期建议 DevKit 支持以下对象：

- `feedback_bundle`：平台从评论区、反馈区、运行错误、RAG 引用问题、工具错误中整理出的最小必要调试包
- `trace_summary`：脱敏后的运行 trace 摘要，不默认暴露完整用户输入、企业资料、密钥或完整日志
- `issue_status`：开发者处理状态，如确认、需要更多信息、不可复现、计划修复、已提交修复、已随版本发布、拒绝修复并说明原因
- `fix_link`：将反馈关联到本地复现用例、Prompt 变更、Tool 修复、知识更新或版本发布说明

边界要求：

- 质量问题优先进入开发者 / 维护方处理流；安全、隐私、企业数据、违规、计费、下架和平台工具异常进入平台治理流。
- 面向开发者的调试上下文必须经过权限检查和脱敏处理。
- 企业空间反馈是否能直达开发者，应受企业管理员或企业策略控制。
- LLM 结果类问题不要求一期形成固定自动判分测试；更适合作为问题案例、人工评审样本和回归参考。

对应 CLI 能力可后置为轻量命令或 `publish` / `check` 的扩展，例如：

- `adk feedback pull`：拉取开发者有权限查看的反馈摘要
- `adk feedback replay`：基于脱敏 trace 和复现输入生成本地复现任务
- `adk feedback link`：将修复版本与反馈项关联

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

发布收口还需要对齐 PDR 的产品化上架要求，至少补充以下发布输入：

- 详情页素材：Agent 能做什么、不能做什么、适用场景、输入要求、交付形态、限制说明和风险提示
- 维护信息：维护者、更新日志、已知问题、反馈入口、支持范围和响应承诺
- 商业与运行资源字段：默认免费分发 / 额度内可运行 / 高成本任务提示 / 企业版 / 可定制版等字段预留；这里不等同于一期实现完整分成结算
- 区域字段：目标版本、region availability、模型 / 工具 / MCP 区域可用性、内容同步候选标记、数据驻留和合规声明
- 社区内容挂载素材：官方教程、受邀案例、任务模板、FAQ、问答种子内容或维护者说明；一期只做可信展示素材，不做完整开放社区平台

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
- 默认运行选择（`prompt_style` / `permission_profile` / `run_policy`）
- 运行能力声明与开发测试模型资源
- 权限策略与 `effective_policy` 合成规则
- Workspace 规则
- Prompt / Model / Tool 的版本基线
- 多环境 `profile`（如 `dev/test/prod`）
- 区域发布目标与数据驻留要求

### 第 3 步：编写 Prompt 与 Skill

开发者主要维护：

- `src/skills/<skill_id>/skill.toml`
- `src/skills/<skill_id>/prompt.md`
- `prompts/`
- Skill 配置与可调用工具清单
- 输入输出结构
- 结果边界
- Prompt 分层
- Prompt 风格模式与版本
- Prompt 变量注入规则

### 第 4 步：接入 Tool

通过 SDK 编写工具，并声明：

- schema
- 能力权限要求
- 权限相关参数
- 默认控制策略与风险等级
- access token 引用与自动刷新策略
- API 接入权限矩阵（capability / endpoint / method / scope / profile）
- 注册与启用策略（register + skill allowlist）
- 工具来源与统一可调用注册信息（builtin / MCP / custom / skill_invocation）
- HIL / HIT 审批策略
- 错误处理
- Error as Observation 行为

这一步不应被理解为普通用户自由接入任意 API。DevKit 只帮助开发者把受控 API 抽象为可审核 Tool，并在发布时提交权限、认证、数据、费用和风险边界。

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
- 开发测试 provider 与线上运行能力声明是否隔离
- 区域发布字段、工具区域可用性和合规声明检查
- 详情页素材、交付形态说明、风险说明和维护信息完整性检查

### 第 7 步：执行测试与 Eval

通过 `test` 跑自动化验证，包括：

- Tool 测试
- 线程集成测试
- 治理边界测试
- Eval 回归测试
- Prompt 回归测试（`agent-test-suite`）

### 第 8 步：发布

通过 `publish` 提交到平台构建与发布链路。

发布输入至少应包含：

- Agent Artifact 构建输入
- 权限、工具、知识、模型运行能力和区域声明
- 测试、治理、依赖、schema 和 trace 摘要报告
- 详情页、交付形态说明、风险说明和维护者信息
- 可选的社区内容挂载素材和商业字段预留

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

同时参考开发架构草案，DevKit CLI 内部能力应覆盖项目管理、依赖管理、SDK 管理、Tool Discovery、代码生成、测试运行、开发运行、打包、发布准备和运行环境解析。产品层不要求把所有能力都做成一级命令，但需要在命令组中有稳定入口。

### 8.1 `login`

职责：

- 开发者身份绑定
- 连接云平台
- 获取发布能力

### 8.2 `init`

职责：

- 创建项目
- 选择模板
- 生成最小工程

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
- 统一可调用注册表一致性检查（builtin、MCP、custom、skill_invocation 的 id、schema、权限和沙箱策略对齐）
- 模型 API 连通性与 API Key 权限检查
- 开发测试模型资源与线上运行能力声明隔离检查
- 区域可用性、数据驻留、模型 / 工具差异与合规字段检查
- 发布展示素材完整性检查（详情页、交付形态说明、限制说明、风险提示）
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
- 提交审核所需的能力、权限、区域、风险、展示和维护信息
- 支持可选 Canary 发布参数（后置优先）

### 8.7 辅助命令组

辅助命令用于覆盖草案中的工程能力，但不破坏 6 个主命令心智。

**Project / Doctor**

- `adk doctor`：检查本机环境、CLI 版本、SDK 版本、登录状态、网络连通性。
- `adk validate`：对项目结构、配置文件和生成物做快速校验，可作为 `check` 的轻量入口。

**Dependency**

- `adk deps add <package>`：添加 runtime 依赖。
- `adk deps add --dev <package>`：添加 dev 依赖。
- `adk deps sync`：同步依赖环境。
- `adk deps lock`：刷新依赖锁。
- `adk deps audit`：检查依赖锁、许可证、哈希和发布态依赖边界。

**Tool**

- `adk tool discover`：扫描 `src/agent_tools/`、`tools/`、MCP server，生成候选工具清单。
- `adk tool list`：展示已发现、已导出、已启用的工具。
- `adk tool schema`：生成或刷新工具 schema。
- `adk tool register`：生成统一可调用注册表、manifest 和发布态工具摘要。
- `adk tool test <tool_id>`：运行单个 Tool 的自动化测试，不提供复杂交互式调试器。
- `adk tool import <source>`：导入 custom tool package，写入 `tools/custom/`、源码目录或 `packages/`，并更新锁定文件。
- `adk tool share <tool_id>`：生成 custom tool package manifest、schema、权限摘要、依赖摘要和测试摘要。
- `adk tool export-mcp <tool_id>`：为 custom tool 生成 MCP 兼容适配声明或适配包。

**MCP**

- `adk mcp import <source>`：导入 MCP server 声明，解析 tool list，并要求开发者选择显式 export / allowlist。
- `adk mcp list`：展示当前 Agent 已挂载 MCP server 和已启用 tool。
- `adk mcp inspect <server_id>`：检查 server 可达性、tool schema、权限映射和 auth 引用。
- `adk mcp share <server_id>`：生成 MCP 分享包 manifest、exports 摘要、权限摘要和安装说明。

**Skill**

- `adk skill new <skill_id>`：在 `src/skills/<skill_id>/` 创建 Skill 模板。
- `adk skill list`：展示当前 Agent 内置 Skill。
- `adk skill validate <skill_id>`：检查 Skill 的 prompt、输入输出、工具 allowlist、知识挂载和权限声明。
- `adk skill import <source>`：从组织内、平台自营或受信任来源导入 Skill 到 `src/skills/`，并在发布前固化到当前 Agent Artifact。
- `adk skill share <skill_id>`：生成 Skill 分享包 manifest、Prompt 摘要、schema、依赖、权限和测试摘要。
- `adk skill fork <source> --as <skill_id>`：导入并重命名 Skill，用于基于模板二次开发。
- `adk skill deps <skill_id>`：展示 Skill 依赖的 builtin / MCP / custom tool、knowledge、模型运行能力和权限。

**Import / Share**

- `adk import <source>`：自动识别 source 类型并导入 Skill、MCP 或 custom tool。
- `adk share pack <asset_id>`：按资产类型生成可分享包，不直接发布到开放市场。
- `adk share inspect <package>`：检查分享包 manifest、hash、许可证、权限、依赖、区域和安全摘要。
- `adk share verify <package>`：校验分享包 hash、签名、schema 和测试摘要。

**Schema / Build / Package**

- `adk schema generate`：生成工具、Skill、Agent manifest 的 schema 摘要。
- `adk build`：生成 `.adk/build/` 中间产物。
- `adk package`：生成发布准备包、依赖摘要、hash、SBOM 或等价清单。

**Profile / Parity**

- `adk profile list`：查看可用 profile。
- `adk profile check <profile>`：检查 profile 覆盖后的有效配置。
- `adk parity check`：检查开发态与发布态 schema、依赖、权限、沙箱策略和区域字段是否一致。

**Feedback**

- `adk feedback pull`：拉取有权限查看的脱敏反馈摘要。
- `adk feedback replay`：基于脱敏 trace 和复现输入生成本地复现任务。
- `adk feedback link`：将修复版本与反馈项关联。

---

## 9. 推荐项目结构

```text
my-agent/
├── agent.toml          # 工程入口 Manifest：元数据、默认选择、模块引用、发布边界
├── agent.lock          # 导入资产锁定：来源、版本、hash、许可证、兼容性和审核摘要
├── prompts/            # Prompt 分层、版本与变量注入定义
│   ├── platform.root.md        # 本地仿真用占位，真实平台层由平台注入
│   ├── enterprise.policy.md    # 企业治理提示词本地仿真
│   ├── agent.definition.md     # 开发者 Agent 定义提示词
│   ├── user.global.template.md  # 用户全局偏好提示词模板
│   ├── styles/                 # Prompt 风格模式，如 concise/research/professional
│   └── versions/
├── permissions/        # 权限方案：permission_profile
│   ├── plan_only.toml
│   ├── web_research.toml
│   └── strict_enterprise.toml
├── run_policies/       # 运行策略：计划、预算、重试、观测粒度
│   ├── balanced.toml
│   └── fast.toml
├── knowledge/          # 知识源与检索配置
│   ├── mounts.toml
│   └── datasets/
├── tools/              # 工具接入层（builtin / mcp / custom）
│   ├── builtin/        # 平台内置工具引用声明
│   ├── mcp/            # MCP Server 挂载配置
│   └── custom/         # 开发者自定义工具接入声明
├── packages/           # 可选：导入的源码型复用包或本地分享包缓存，不作为运行期动态插件目录
├── src/                # 源码根目录
│   ├── skills/         # Skill 源码目录：任务方法、局部 Prompt、资产、输入输出约束
│   │   └── research_report/
│   │       ├── skill.toml
│   │       ├── prompt.md
│   │       └── assets/
│   └── agent_tools/    # Custom Tool 默认工具包目录（如使用 Python SDK）
│       ├── __init__.py
│       └── weather.py
├── models/             # 可选的模型配置拆分
├── mocks/              # 本地 Mock Server / Tool Mock 响应
├── tests/              # Tool / 协议 / 治理边界测试
├── evals/              # 自动化评测用例
├── docs/               # 开发者维护说明、FAQ、教程草稿、更新日志素材
├── pyproject.toml      # Python Tool 场景下的依赖声明（可选）
├── uv.lock             # Python Tool 场景下的依赖锁定（可选）
├── workspace/          # 本地挂载工作区（运行时读写边界）
│   ├── input/          # Agent 运行输入文件（用户可直接上传至此，或通过配置重定向）
│   ├── output/         # Agent 运行产出文件（artifact、报告等，可通过配置重定向）
│   ├── tmp/            # 运行中间产物（ephemeral 模式下自动清理）
│   └── shared/         # 跨 Skill / 跨 run 共享资源（persistent 模式下保留）
└── .adk/               # 本地状态、缓存、日志、运行快照
    ├── runs/
    ├── traces/
    ├── reports/
    ├── build/
    └── cache/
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

运行选择建议由独立配置文件和 `agent.toml` 默认引用共同决定，例如：

- `prompt_style = "research"`
- `permission_profile = "web_research"`
- `run_policy = "balanced"`

其中 `permission_profile` 应承接工具权限矩阵设计，表达能力权限、工具开关、参数范围、确认 / 审批策略和审计等级。

模型配置建议优先声明运行能力，而不是把线上模型写死，例如：

- `required_capabilities = ["long_context", "tool_calling", "structured_output"]`
- `dev_provider = "local_approved_provider_alias"`
- `online_routing = "platform_managed"`

区域发布字段建议至少预留：

- `target_regions = ["cn", "intl"]`
- `region_availability.cn.enabled = true / false`
- `region_availability.intl.enabled = true / false`
- `data_residency`
- `model_provider_constraints`
- `tool_region_constraints`
- `content_sync_candidate`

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
- 运行能力声明
- Provider 配置引用
- endpoint / deployment / API version
- token / timeout / budget 限制
- fallback 策略
- 禁用策略
- 区域 provider 可用性与合规约束

### 10.3 与 Skill / Prompt 的关系

模型配置必须能和以下对象明确关联：

- 哪个 `Skill` 默认使用哪个模型
- 哪个 `run_policy` 会切换模型或推理强度
- 哪些 Prompt 版本只能运行在特定模型上
- 当模型不可用时如何 fallback

### 10.4 产品侧目标

DevKit 必须让开发者能清楚回答：

- 当前线程使用了哪个模型
- 当前 Agent 需要哪些运行能力
- 为什么用了这个模型
- 当前配置是否可解析
- 当前模型是否满足当前 Skill 的运行要求
- 当前模型对应的 provider 配置是什么
- 当前模型和 Prompt / Skill 的绑定是否发生了版本漂移
- 开发测试 provider 是否被错误打包进发布产物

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
- Tool schema、能力权限、参数范围与控制策略声明正确性
- Knowledge 召回与释放边界正确性
- 线程执行链路正确性
- Tracing 完整性
- Eval 回归稳定性
- 统一可调用注册表的发布态一致性
- Profile 配置切换正确性
- 开发测试模型资源与线上运行能力声明隔离正确性
- 区域可用性、数据驻留、模型 / 工具差异字段正确性
- 详情页素材、交付形态说明、风险说明和维护信息完整性
- 用户质量反馈复现与修复链路可追踪性

发布前应至少满足：

- 检查通过
- 基础测试通过
- 治理测试通过
- Eval 达到最低阈值
- Tracing 关键字段完整
- 发布展示素材和区域字段完整

---

## 12. UI 与交互原则

虽然本期强调终端优先，但 DevKit 仍然需要交互设计原则。

一期的 UI / 交互重点应是：

- 帮助开发者理解当前工程状态
- 帮助开发者理解当前线程运行过程
- 帮助开发者理解错误原因与修复方向
- 帮助开发者理解当前模型、Mode 与权限配置
- 帮助开发者理解 Prompt 层级、风格模式、版本、变量注入与知识召回

但这些内容应尽量通过下列载体承接：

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
5. Prompt 风格模式、版本管理与变量注入概要能力
6. Knowledge 模块与检索配置
7. Tool / MCP 接入能力
8. Tool 能力权限、参数范围与 HIL / HIT 能力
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
19. Tool 风险分层机制（能力权限 + 参数范围 + 作用范围 + 控制策略）
20. builtin tools / 平台原子工具最小能力清单（搜索/只读网页/文件/知识检索/询问/确认/沙箱执行/消息发送）
21. Skill 作为 Agent 内置资产的提交、调度、版本和维护边界
22. 模型运行能力声明、开发测试模型资源隔离和区域 provider 约束
23. 区域发布字段（中国大陆版 / 国际版）、数据驻留和工具 / 模型可用性声明
24. 发布展示素材检查（详情页、交付形态说明、限制说明、风险提示、维护者信息）
25. 上线后质量反馈的最小维护闭环（脱敏反馈包、复现、修复、版本关联）
26. Skill / MCP / custom Tool 的受控导入、分享、锁定与本地审核摘要

### 13.2 一期明确不做

1. 复杂对象级调试器
2. 重型 IDE 壳
3. 大型图形化编排器
4. 大而全评测后台
5. 团队协作与企业治理后台
6. 完整 Playground 文档站与 Web IDE 一体化
7. 完全开放 Skill 市场
8. 终端用户自由接入任意业务 API 的自动化平台
9. 完整开发者分成、结算和提现系统
10. 完整社区内容平台
11. 运行期任意第三方 Skill 动态加载与复用
12. 跳过审核的运行期 Tool / MCP / Skill 热插拔

但建议作为后续生态方向保留：

- 交互式 Playground 手册
- 受控 Skill 模板库 / 组织内复用库
- 受控 Tool Package / MCP Package 复用库
- 完整 Canary 发布控制台

---

## 14. 总结

DevKit 一期的正确方向，不是把 Agent 开发做成一个复杂 IDE，
而是把它做成一套像现代软件工具链一样清晰、稳定、可扩展的工程化产品。

可以用一句话总结：

> **开发在编辑器里完成，运行 / 检查 / 测试在终端里完成，发布通过标准化链路完成。**

这就是 DevKit 一期最应该建立的产品基础。