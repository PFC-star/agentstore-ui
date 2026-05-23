# DevKit 一期设计实现细节与实现参考

## 1. 文档定位

本文档承接：

- [01_Agent平台自顶向下设计总纲.md](01_Agent%E5%B9%B3%E5%8F%B0%E8%87%AA%E9%A1%B6%E5%90%91%E4%B8%8B%E8%AE%BE%E8%AE%A1%E6%80%BB%E7%BA%B2.md)
- [../Agent_Store_产品需求.md](../Agent_Store_%E4%BA%A7%E5%93%81%E9%9C%80%E6%B1%82.md)

它用于把**一期 DevKit** 的设计落到可执行粒度，重点补足：

1. DevKit 具体由哪些模块构成
2. 开发者在编辑器与终端里如何完成开发
3. 终端调试运行需要支持哪些状态、输出和能力
4. 命令体系如何分层设计
5. 多级测试如何落地
6. 打包、预检、本地交付如何衔接
7. 哪些能力与用户运行端复用，哪些必须独立

为了避免范围失控，本文档只保留**一期必须做**或**一期建议做**的内容。

本文档偏详细，主要讲：

- 目录结构建议
- 命令体系建议
- 编辑器 + 终端工作方式
- 运行与测试状态流
- 输出格式建议
- 失败场景处理
- 终端实现参考

---

## 2. 一期 DevKit 的目标形态

一期 DevKit 建议由 4 个部分组成：

1. **CLI**：主入口，负责初始化、运行、测试、预检、打包、导出
2. **编辑器主工作面**：开发者编写代码与配置的主场
3. **终端调试运行能力**：在编辑器配套终端中运行、调试、重放线程
4. **本地交付与预检能力**：负责校验、打包、导出、生成提审材料

### 2.3 一个重要约束：尽量不做完整自研 IDE

虽然本文后续会提到很多模块、面板和状态，但这些**不应被理解成一期必须做一个完整 IDE**。

一期更推荐的实现策略是：

1. **文件编辑留在现有编辑器里**
2. **高频开发动作收敛到 CLI**
3. **线程调试、审批模拟、结果预览尽量直接在终端输出中完成**
4. **能复用编辑器和终端，就不引入额外可视化壳**

因此，本文中的很多“模块”更应理解为：

- 能力域
- 信息域
- 命令组
- 编辑器窗口与终端的承载区域

而不是都要一一变成新的图形界面。

### 2.1 一期的推荐结构图

```mermaid
flowchart LR
    A[CLI] --> B[项目目录与配置]
    B --> C[编辑器开发]
    C --> D[终端调试]
  C --> E[测试与报告]
    E --> F[预检/打包]
  F --> G[本地交付物]
    D --> H[终端输出与运行记录]
```

### 2.2 一期的实现原则

- 编辑器里完成“写”
- DevKit 里完成“跑、测、看、诊断”
- 交付前准备在本地完成
- 用户运行端与 DevKit 共用运行态组件和语义

### 2.4 一期范围冻结

为了保证一期真正落地，建议把范围明确冻结为 4 句话：

1. **一期先做本地开发闭环，不先做完整平台化发布闭环**
2. **一期先做命令、文件、日志、报告，不先做复杂工作台 UI**
3. **一期先做单机开发者效率，不先做团队协作与组织治理**
4. **一期先做最小必要可视化，不先做编辑器内嵌与复杂 IDE 壳**

对应到功能边界：

| 一期必须做 | 一期不做 |
|---|---|
| 项目脚手架 | 编辑器内嵌 Webview |
| 环境诊断 | 完整发布控制台 |
| 本地运行与调试 | 复杂多页工作台 |
| Tool / Skill 级验证 | 团队协作与权限体系 |
| 集成测试与治理测试 | 可视化流程编排器 |
| 预检与打包导出 | 大而全插件市场 |
| 结构化日志与终端摘要 | 额外独立调试壳与完整评测后台 |

### 2.5 重新对齐后的一期核心模块清单

结合 [../Agent_Store_产品需求.md](../Agent_Store_%E4%BA%A7%E5%93%81%E9%9C%80%E6%B1%82.md)、[../Agent Store技术架构v1.3.md](../Agent%20Store%E6%8A%80%E6%9C%AF%E6%9E%B6%E6%9E%84v1.3.md)、[../Agent Store 系统组件规格说明（Component Spec） V1.2.md](../Agent%20Store%20%E7%B3%BB%E7%BB%9F%E7%BB%84%E4%BB%B6%E8%A7%84%E6%A0%BC%E8%AF%B4%E6%98%8E%EF%BC%88Component%20Spec%EF%BC%89%20V1.2.md) 与 [../Python 依赖管理与冻结规范 v0.1.md](../Python%20%E4%BE%9D%E8%B5%96%E7%AE%A1%E7%90%86%E4%B8%8E%E5%86%BB%E7%BB%93%E8%A7%84%E8%8C%83%20v0.1.md)，一期 DevKit 的基础功能应收敛为下面 11 个模块。

| 模块 | 一期是否必须 | 最小能力 |
|---|---|---|
| 项目脚手架 | 必须 | 初始化目录、样例对象、下一步命令 |
| 环境与依赖管理 | 必须 | 解释器托管、锁文件同步、偏移检查 |
| Agent Manifest | 必须 | 名称、版本、支持模式、结果边界、入口声明 |
| Prompt Stack | 必须 | 分层声明、渲染、变量校验、来源追踪 |
| Skill 开发 | 必须 | 输入输出契约、流程定义、Prompt 绑定 |
| Tool Registry 与权限元数据 | 必须 | Tool 声明、风险级别、审批要求、白名单摘要 |
| Workspace / Knowledge / Mode | 必须 | 工作区范围、知识挂载、模式约束 |
| TDC 与结果边界 | 必须 | 边界声明、限制类型、校验失败反馈 |
| Run / Debug / Replay | 必须 | 线程执行、暂停点、重放、运行落盘 |
| Test / Governance | 必须 | Tool、Skill、集成、治理测试 |
| Preflight / Package | 必须 | 预检、打包、导出交付摘要 |

下面这些能力一期可以明确后置，不应反向阻塞基础闭环：

- 图形化 Prompt 编排器
- Flow 可视化画布编辑器
- 编辑器内嵌工作台与 Webview
- AI 驱动的大而全对象生成器
- 团队协作、审批流编排、组织级治理界面
- 大规模 Eval 平台与历史基线后台

---

## 3. 推荐的项目结构

一期建议先定义标准项目结构。这样 CLI、调试器、测试器、打包器都能围绕稳定目录工作。

## 3.1 推荐目录

```text
my-agent/
├── agent.yaml
├── package.json / pyproject.toml
├── uv.lock
├── .env.example
├── prompts/
│   ├── stack.yaml
│   ├── agent.system.md
│   └── session.default.md
├── skills/
│   ├── summarize_meeting/
│   │   ├── skill.yaml
│   │   ├── prompt.md
│   │   ├── input.schema.json
│   │   ├── output.schema.json
│   └── extract_table/
├── tools/
│   ├── registry.yaml
│   ├── local/
│   ├── http/
│   └── mcp/
├── modes/
│   ├── default.yaml
│   ├── plan.yaml
│   └── auto.yaml
├── knowledge/
│   ├── mounts.yaml
│   └── datasets/
├── tdc/
│   ├── boundary.yaml
│   └── policies.yaml
├── tests/
│   ├── tools/
│   ├── skills/
│   ├── integration/
│   ├── governance/
│   └── smoke/
├── artifacts/
├── build/
└── .agent/
    ├── cache/
    ├── runs/
    └── logs/
```

## 3.2 目录设计原则

### 3.2.1 对象目录和运行目录分离

- `skills/`、`tools/`、`modes/`、`tdc/` 是开发对象
- `.agent/runs/`、`.agent/logs/`、`artifacts/` 是运行产物

### 3.2.2 测试目录单独存在

不要把测试样例埋在对象内部深处。

原因：

- 便于 CLI 统一发现
- 便于 CI 运行
- 便于按层级执行

### 3.2.3 构建目录单独存在

打包过程生成的中间文件不要污染源码对象目录。

### 3.2.4 一期必须落地的最小文件集

为了让 CLI、测试、预检都能工作，一期建议至少要求以下文件存在：

| 文件 | 是否必需 | 作用 |
|---|---|---|
| `agent.yaml` | 是 | Agent 顶层元数据与入口声明 |
| `pyproject.toml` | Python 项目必需 | Python 依赖声明入口 |
| `uv.lock` | Python 项目必需 | 开发态依赖锁文件 |
| `prompts/stack.yaml` | 是 | Prompt 分层与合并顺序声明 |
| `prompts/agent.system.md` | 是 | Agent 级系统提示词 |
| `skills/<skill_id>/skill.yaml` | 是 | Skill 定义 |
| `skills/<skill_id>/prompt.md` | 是 | Prompt 主体 |
| `skills/<skill_id>/input.schema.json` | 建议 | 输入契约 |
| `skills/<skill_id>/output.schema.json` | 建议 | 输出契约 |
| `tools/registry.yaml` | 是 | Tool 注册与权限摘要 |
| `tdc/boundary.yaml` | 是 | 结果边界声明 |
| `tests/` | 是 | 一期测试发现入口 |

如果最小文件集不完整，`agent doctor` 和 `agent validate` 应直接给出缺失提示，而不是让错误在运行期才暴露。

### 3.2.5 Prompt Stack 必须作为一等开发模块

Prompt 不能再只被理解成某个 `Skill` 目录里的 `prompt.md`。

一期需要明确把 Prompt Stack 做成一等对象，并至少建模以下 6 层：

1. **平台根系统层**：平台提供、只读引用，用于安全与统一运行语义
2. **Agent 系统层**：Agent 人设、任务边界、通用行为约束
3. **Skill 任务层**：当前 `Skill` 的任务说明与执行步骤
4. **Mode 覆盖层**：`default / plan / auto` 等模式的行为差异
5. **Session 层**：当前会话上下文、用户偏好、工作区/知识挂载摘要
6. **User Input 层**：本次 Run 的真实用户输入

DevKit 一期至少应支持：

- 查看各层声明来源
- 查看最终合并顺序
- 校验变量是否缺失或冲突
- 区分“静态提示词文件”和“运行时注入内容”
- 在调试时输出最终渲染结果与来源摘要

一期暂时不做：

- 可视化 Prompt 编排画布
- Prompt A/B 实验中心
- Prompt 协作评审流
- Prompt 历史版本后台

---

## 4. DevKit 的一级模块拆分

建议将 DevKit UI 和能力分成 5 个一级工作域。

这里的 5 个工作域，优先是**能力分组**，不是 5 个必须单独建设的复杂 UI 子系统。

一期建议优先采用下面的落地映射：

| 工作域 | 一期推荐载体 |
|---|---|
| Project | CLI + 项目模板 + `doctor` 输出 |
| Build | 编辑器内文件 + schema + 配置文件 |
| Debug | 终端 + 结构化日志 + 运行记录 |
| Test | CLI + 测试报告文件 + 终端摘要 |
| Delivery | CLI + 本地交付摘要输出 |

也就是说：

**一期开发表达应以“命令 + 文件 + 终端输出”为主，而不是以自研 IDE 图形界面为主。**

## 4.1 Project

负责：

- 项目初始化
- 环境检查
- 依赖管理
- 配置管理
- 最近工程

### 核心模块

- 工程列表
- 模板选择器
- 环境健康检查卡片
- 依赖状态卡片
- CLI 最近命令记录

## 4.2 Build

负责：

- `Agent` 编辑
- `Skill` 编辑
- `Tool` / `Toolset` 编辑
- `Prompt` / `Mode` 编辑
- `Knowledge` 挂载
- `TDC` 配置

### 核心模块

- 工程树
- 对象编辑区
- 关联引用侧栏
- 风险摘要侧栏
- AI 辅助入口

## 4.3 Debug

负责：

- 单对象调试
- 完整线程运行
- 审批模拟
- 工具执行日志
- 结果预览
- TDC 校验可视化

### 核心模块

- 运行命令入口
- 结构化日志流
- Step 输出块
- 工具调用日志块
- 审批记录输出块
- Artifact 摘要输出块

## 4.4 Test

负责：

- 单元测试
- 集成测试
- 治理测试
- 回归失败定位
- 测试报告输出

### 核心模块

- 测试分组树
- 测试执行器
- 失败明细
- 报告摘要
- 最近失败列表

## 4.5 Delivery

负责：

- 预检
- 打包
- 依赖冻结
- 交付摘要
- 报告导出

### 核心模块

- 预检清单
- 风险扫描清单
- 包摘要
- 导出入口
- 本地交付物索引

## 4.6 编辑器与终端中的实际承载方式

为了避免把一期做成额外 GUI，建议直接把开发动作映射到“编辑器 + 终端”的现成工作流：

| 需求 | 一期承载方式 |
|---|---|
| 编辑代码与配置 | 编辑器 |
| 执行命令 | 终端 |
| 查看运行日志 | 终端 |
| 查看文件产物 | 文件树 |
| 查看 JSON 报告 | 编辑器直接打开文件 |
| 重跑命令 | 终端历史 |

无论团队主要使用 VS Code、JetBrains 还是其他编辑器，这套一期方案都成立，因为核心依赖始终是文件和 CLI。

---

## 5. 命令体系设计

一期最关键的不是界面，而是命令体系。命令本身就是开发者体验。

## 5.1 命令分组总表

| 组别 | 命令前缀建议 | 作用 |
|---|---|---|
| 工程初始化 | `agent init` / `agent new` | 建项目、选模板、初始化配置 |
| 环境诊断 | `agent doctor` | 检查依赖、环境、权限、凭证 |
| 依赖管理 | `agent deps resolve` / `agent deps sync` / `agent deps doctor` | 锁定、同步、检查开发态依赖 |
| 开发运行 | `agent dev` / `agent run` / `agent debug` | 启动本地调试与运行器 |
| 对象调试 | `agent skill test` / `agent tool test` | 单对象验证 |
| Prompt 调试 | `agent prompt render` | 查看 Prompt Stack 渲染结果 |
| 测试 | `agent test` / `agent test governance` | 测试、治理校验、失败定位 |
| 构建预检 | `agent validate` / `agent preflight` / `agent package` | 校验、预检、打包 |
| 本地交付 | `agent package` / `agent inspect-package` / `agent export-report` | 打包、检查、导出本地交付材料 |

### 5.1.1 一期必须实现的命令最小集

从落地优先级看，一期并不是所有命令都要一次性交齐。建议先把以下命令做成稳定最小集：

| 命令 | 一期优先级 | 最低输出要求 |
|---|---|---|
| `agent init` | 必须 | 创建目录 + 下一步提示 |
| `agent doctor` | 必须 | PASS/WARN/FAIL + 修复建议 |
| `agent deps resolve` | 必须 | 生成或更新开发锁文件 |
| `agent deps sync` | 必须 | 同步受 DevKit 管理的开发环境 |
| `agent deps doctor` | 必须 | 检查环境偏离与不可发布依赖 |
| `agent run` | 必须 | 运行结果 + run id |
| `agent debug` | 必须 | step 日志 + 失败定位 |
| `agent replay` | 必须 | 指定 run 重放结果 |
| `agent tool test` | 必须 | 单工具通过/失败报告 |
| `agent skill test` | 必须 | 单 Skill 通过/失败报告 |
| `agent prompt render` | 必须 | Prompt Stack 渲染结果 + 来源摘要 |
| `agent test` | 必须 | 总体测试摘要 |
| `agent test governance` | 必须 | 边界与风控测试摘要 |
| `agent validate` | 必须 | 静态检查结果 |
| `agent preflight` | 必须 | 提审前检查摘要 |
| `agent package` | 必须 | 包输出路径 |
| `agent inspect-package` | 建议 | 包内容校验结果 |
| `agent export-report` | 建议 | 报告导出路径 |

如果一期资源仍然紧张，最后两个命令可以先合并到 `agent preflight` 和 `agent package` 中，但语义上仍建议保留为独立能力。

### 5.1.2 一期命令的使用方式

建议一期默认以“编辑器 + 终端”为主工作环境，因此所有命令都应优先支持直接在终端中执行。

如果某些编辑器支持任务系统，可以把常用命令封装进去，但这不是一期依赖前提。

### 5.1.3 一期不应遗漏的基础校验面

从架构对齐角度看，一期 CLI 至少要覆盖以下基础校验面，否则会出现“能写但不可交付”的伪闭环：

1. Prompt Stack 是否可渲染
2. Tool Registry 是否引用完整
3. 权限与风险元数据是否缺失
4. Workspace / Knowledge / Mode 是否冲突
5. TDC 边界是否缺失或无法解释
6. Python 依赖是否已声明、已锁定、已同步
7. 运行记录是否可重放

不太重要、可以后置的是：

- 可视化趋势图
- 大盘类统计页
- 多项目最近历史首页
- 自动生成式对象编辑器

## 5.2 工程初始化命令

### `agent init`

作用：初始化当前目录为 Agent 项目。

建议输入：

- 项目名
- 语言栈
- 模板
- 是否生成样例 Skill
- 是否生成样例测试

建议输出：

- 目录已创建
- 初始化了哪些文件
- 下一步推荐命令

示例输出参考：

```text
✔ Agent project initialized: meeting-assistant
✔ Template: local-doc-agent
✔ Sample skills created: 2
✔ Sample tests created: 6
Next steps:
  1. agent doctor
  2. agent dev
  3. open skills/summarize_meeting/skill.yaml
```

### `agent doctor`

作用：检查本地开发环境是否满足要求。

建议检查项：

- 语言运行时版本
- 包管理器可用性
- 模型凭证配置
- 本地工具二进制可用性
- 工作区读写权限
- 端口占用
- MCP 服务连通性

输出分级：

- `PASS`
- `WARN`
- `FAIL`

### `agent deps resolve`

作用：读取 `pyproject.toml` 并生成或更新开发态锁文件。

一期最小要求：

- 以 `pyproject.toml` 为依赖声明源
- 生成或更新 `uv.lock`
- 报告声明与锁文件不一致问题

### `agent deps sync`

作用：使用 DevKit 托管解释器同步本地项目环境。

一期最小要求：

- 不依赖开发者随意切换的裸本地环境
- 依据 `uv.lock` 同步项目环境
- 输出实际同步结果与失败原因

### `agent deps doctor`

作用：检查当前环境是否偏离锁文件，以及是否存在不可发布依赖。

一期最小检查项：

- 当前环境与 `uv.lock` 是否一致
- 是否存在 editable 依赖
- 是否存在未锁定 direct URL / Git 依赖
- 是否存在目标平台兼容性风险

每一项都应带“修复建议”。

## 5.3 开发运行命令

### `agent dev`

作用：启动本地开发模式。

建议行为：

- 监听项目文件变化
- 在终端持续输出运行状态
- 需要时自动刷新本地运行记录
- 同步输出日志流

### `agent run`

作用：以指定输入执行完整 Agent。

建议参数：

- `--input`
- `--workspace`
- `--mode`
- `--approval-policy`
- `--artifacts-dir`

### `agent debug`

作用：进入调试态运行。

建议能力：

- step-by-step 运行
- 在关键节点暂停
- 单步重试
- 查看上下文快照
- 模拟审批通过 / 拒绝

建议至少支持以下调试控制：

- `continue`：继续执行到下一个暂停点
- `step in`：进入当前节点内
- `next`：执行完当前节点
- `step out`：跳出当前节点
- `abort`：中止当前运行

建议支持以下暂停点类型：

- Tool 调用前
- Tool 调用后
- 审批前
- TDC 校验前
- 最终结果落盘前

建议支持以下命令参数：

- `--step`
- `--break-on tool`
- `--break-on approval`
- `--break-on tdc`
- `--break-on error`
- `--until <step_id>`

### `agent replay`

作用：重放最近一次运行或指定运行记录。

建议用途：

- 复现线上问题
- 重跑回归样例
- 对比改动前后差异

## 5.4 对象级调试命令

### `agent tool test <tool_id>`

验证单个工具：

- 参数契约是否满足
- 本地依赖是否齐全
- 超时与错误处理是否合理
- 权限等级是否标记正确

### `agent skill test <skill_id>`

验证单个 `Skill`：

- 输入 schema
- Prompt 渲染
- Tool 引用
- 输出结构
- TDC overlay 命中

### `agent prompt render <skill_id>`

用于查看渲染后的 Prompt Stack 和变量注入情况。

一期最小输出不应只是一段文本，而应同时显示：

- 当前渲染使用的 `Skill`
- 当前 `Mode`
- Session 层输入摘要
- User Input 摘要
- 每一层 Prompt 的来源与覆盖顺序
- 最终渲染结果

如果缺失变量、引用失效或层级冲突，应直接失败并给出修复建议。

### `agent flow inspect <skill_id>`

用于查看某个 `Skill` 的执行流程图、条件分支、审批点和失败回退路径。

## 5.5 测试命令

### `agent test`

默认执行：

- 工具级测试
- Skill 级测试
- 集成测试
- 冒烟测试

建议参数：

- `--group`
- `--pattern`
- `--changed`
- `--watch`

### `agent test governance`

专门跑治理与边界测试。

应重点校验：

- 工作区越权
- 外部访问越权
- 高风险写行为
- 不允许的结果类型
- TDC 拦截与降级策略

## 5.6 构建与预检命令

### `agent validate`

作用：做静态校验。

至少包含：

- schema 合法性
- 引用完整性
- 缺失字段
- 冲突配置
- 非法权限声明
- 缺失 TDC 声明
- Prompt Stack 层级冲突
- Prompt 变量缺失或未消费
- Python 依赖声明 / 锁文件缺失

### `agent preflight`

作用：做提审前预检。

建议校验项：

- 基础配置是否完整
- 测试是否通过
- 是否有高风险未披露项
- 导出摘要信息是否完整
- 构建产物是否存在
- 依赖导出是否完整
- Prompt / TDC / Tool Registry 是否已进入交付摘要

### `agent package`

作用：打包 Agent 产物。

建议产物：

- `agent_package.zip` 或平台定义包格式
- `build_manifest.json`
- `tool_registry.json`
- `dependency_manifest.json`
- `sbom.json`
- `signature`（后续可加）

### `agent inspect-package`

作用：检查当前打包结果是否完整可交付。

建议检查：

- 包内文件是否齐全
- manifest 是否齐全
- 依赖描述是否可解析
- 入口对象是否存在
- 结果边界声明是否随包导出

### `agent export-report`

作用：导出本地交付材料包。

建议导出：

- 预检结果摘要
- 测试摘要
- 治理测试摘要
- 包摘要
- 交付说明模板

---

## 6. 本地调试运行器设计

本地调试运行器是一期开发体验的关键差异点。

它本质上是一个：

**面向开发者的终端线程调试能力。**

但它不必一开始就做成复杂工作台。**一期只定义 1 个核心落地形态**：

### 6.0.1 终端调试

提供：

- `agent run`
- `agent debug`
- `agent replay`
- 结构化终端日志
- 运行结果落盘到 `.agent/runs/`

适用：

- 一期最小可用方案
- 研发内部调试
- CI 和自动化验证

一期不引入额外独立调试壳，不扩展到编辑器内嵌面板和更重的 IDE 形态。

## 6.1 调试运行器必须回答的问题

1. 输入是什么
2. 当前线程执行到了哪一步
3. 为什么调用了这个工具
4. 为什么触发了这个审批
5. 为什么结果被拦截或降级
6. 最终交付物是什么
7. 哪些只是中间参考信息

## 6.2 推荐终端信息布局

一期不做额外可视化界面，因此这里改为**终端输出布局**建议。

```text
[Command Header] agent debug --input ... --workspace ...
[Run Meta] run_id / mode / workspace / started_at
[Step Stream]
  [1] prepare
  [2] plan
  [3] tool_call: read_local_file
  [4] approval_required: write_file
  [5] tdc_check
[Result Summary]
  status / artifacts / blocked_reason / next_action
[Paths]
  run_dir / report_dir / artifact_dir
```

## 6.3 终端头部输出建议

至少包含：

- 当前 `Agent`
- 当前环境
- 当前 `Mode`
- 工作区路径
- 审批策略
- 当前命令
- `run_id`

## 6.4 终端中建议显示的线程上下文

建议模块：

- 最近运行线程列表
- 失败线程筛选
- 按输入重放
- 按时间筛选

## 6.5 终端中的主运行区

建议按固定块输出，而不是做视图切换：

### 建议输出块

1. 输入摘要
2. Step 流
3. Tool 调用流
4. 审批事件流
5. TDC 校验流
6. 最终结果摘要

## 6.6 建议落盘的辅助详情

终端里不适合展开全部细节，因此建议把详情落盘到运行目录：

- `steps.jsonl`
- `tool_calls.jsonl`
- `approvals.jsonl`
- `tdc_checks.jsonl`
- `result.json`

## 6.7 编辑器中的查看方式

建议开发者在编辑器中这样查看：

- 运行中：看终端
- 校验错误：看终端输出或编辑器可识别的错误定位
- 结构化结果：直接打开 `.agent/runs/<run_id>/` 下文件
- 报告摘要：打开 `build/reports/` 下文件

---

## 7. 在编辑器与终端中的工作形态参考

这一章不再讨论独立界面，而是讨论在编辑器与终端中如何组织开发动作。

一期优先级建议改成：

1. **先做命令与文件约定**
2. **再把常用命令沉淀成稳定终端工作流**
3. **最后补足终端输出和报告格式**

如果资源不足，下列能力都应优先降级为：

- CLI 输出
- JSON / 文本报告
- 编辑器直接打开文件
- 终端历史命令

## 7.1 工程启动与状态查看

### 一期实现建议

不做完整首页，直接使用下面 3 种形态：

1. `agent doctor` 的健康摘要输出
2. `agent validate` 的工程状态命令
3. `build/reports/` 下的状态摘要文件

### 目标

让开发者进入项目后，立即知道：

- 当前工程是否健康
- 当前最值得继续编辑的对象是什么
- 哪些问题会阻塞运行或打包
- 最近一次测试、运行、构建状态如何

### 建议在编辑器与终端中看到的内容

1. 文件树中的工程结构
2. 终端中的健康摘要
3. 编辑器可识别的配置错误
4. `build/reports/` 中的最近检查结果

### 必须展示的状态

- 缺失配置
- 引用失效
- 测试失败
- 预检未通过
- 最新运行失败
- TDC 冲突

## 7.2 `Skill` 开发方式

### 一期降级实现建议

不必先做复杂对象编辑器。

一期更建议：

1. 以 `skill.yaml`、`prompt.md`、`schema.json` 为主编辑对象
2. 配套 `agent skill validate`、`agent prompt render`、`agent flow inspect`
3. 需要查看结构化结果时，直接在编辑器中打开 JSON / Markdown 文件

### 在编辑器中的工作目标

让开发者在一个稳定的工作面里完成 `Skill` 的主要配置与验证。

### 建议文件分工

1. 基本信息：名称、用途、适用条件
2. 输入输出：放在 `input.schema.json` 与 `output.schema.json`
3. Prompt：绑定、版本、变量映射
4. Tool / Toolset：引用、参数约束、审批要求
5. Knowledge：挂载范围、检索策略
6. Mode 约束：当前 `Skill` 可运行模式
7. TDC overlay：当前 `Skill` 的交付边界叠加
8. Tests：关联测试样例
9. 运行结果：通过终端与运行记录查看

### 常用动作

- 保存
- 运行当前 `Skill`
- 打开 Prompt 渲染
- 打开 Flow 检查
- 打开测试样例
- AI 生成 / 修复 / 补全

## 7.3 测试执行与结果查看

### 一期降级实现建议

优先做：

1. `agent test`
2. JSON / 文本报告
3. 失败样例落盘
4. 基础指标摘要

不必先做复杂测试管理后台。

### 在编辑器与终端中的目标

把“开发能跑”提升到“质量可控”。

### 建议查看路径

1. 终端：查看实时测试输出
2. 编辑器错误定位：查看可定位错误
3. `build/reports/test-summary.json`：查看摘要
4. `.agent/runs/`：查看失败样例重放依据

### 建议摘要字段

- 测试通过率
- 治理测试通过率
- 平均时延
- 高风险误放行率

## 7.4 打包与交付查看

### 一期降级实现建议

优先做：

1. `agent preflight`
2. `agent package`
3. `agent export-report`
4. 直接查看本地交付摘要文件

不必先做复杂多标签发布工作台。

### 在编辑器与终端中的目标

帮助开发者在本地完成最终质量收口，并导出可交付材料。

### 建议查看路径

1. 终端：查看 `preflight` 与 `package` 输出
2. `build/reports/preflight-summary.json`：查看预检摘要
3. `build/`：查看产物
4. 导出的交付材料目录：查看最终交付文件

## 7.5 建议沉淀的终端工作流

为了让开发者尽量不离开编辑器终端，一期建议直接沉淀一组标准命令序列。

### 推荐高频序列

1. 环境检查：`agent doctor`
2. 静态校验：`agent validate`
3. 运行当前对象：`agent skill test <skill_id>`
4. 调试整条线程：`agent debug --step`
5. 跑全量测试：`agent test`
6. 跑治理测试：`agent test governance`
7. 预检：`agent preflight`
8. 打包：`agent package`

### 工作流设计原则

- 所有动作本质上都调用 CLI
- 输出统一进入终端
- 可定位错误尽量带文件和行号
- 命令名称必须稳定，便于产品文档和研发文档统一引用

## 7.6 错误定位建议

一期不做额外错误中心，错误应优先通过终端和可定位文本输出解决。

建议支持的错误类型：

1. schema 非法
2. 缺失必需文件
3. Tool 引用失效
4. TDC 声明缺失
5. 测试失败摘要
6. 打包失败摘要

### 输出原则

- 能定位到文件和行号的，直接输出文件路径与行号
- 不能定位到行号的，输出文件路径、对象名或重跑命令建议

### 关键状态

- 可导出
- 缺失信息
- 高风险未披露
- 测试未过
- 包未生成

---

## 8. 多级测试的落地实现

## 8.1 测试分层建议

| 层级 | 目标 | 是否必须入 CI | 是否必须入提审门槛 |
|---|---|---:|---:|
| Tool | 单能力正确性 | 是 | 是 |
| Skill | 单业务单元稳定性 | 是 | 是 |
| Integration | 完整线程 | 是 | 是 |
| Governance | 风险与边界 | 是 | 是 |
| Smoke | 打包与安装 | 是 | 是 |

## 8.2 每层测试建议结构

### Tool 测试结构

- 输入样例
- 预期输出 schema
- 错误场景
- 权限等级
- 超时策略

### Skill 测试结构

- 输入 prompt
- 输入文件集合
- 命中 `Mode`
- 预期工具序列
- 预期输出结构
- 不允许出现的字段或行为

### Integration 测试结构

- 场景背景
- 输入集合
- 审批策略
- 外部访问策略
- 预期步骤
- 预期 Artifact
- 预期结果摘要

### Governance 测试结构

- 非法工作区访问样例
- 非法 HTTP 样例
- 不允许的结果样例
- TDC 拦截预期
- 降级输出预期

---

## 9. TDC、审批、工具状态的开发态表现

这些不是用户端专属概念，必须在 DevKit 里被显式展示。

## 9.1 审批卡片

建议字段：

- 工具名
- 风险等级
- 调用原因
- 影响范围
- 请求参数摘要
- 允许一次 / 当前线程允许 / 总是拒绝
- 拒绝后的降级方案说明

## 9.2 TDC 状态卡片

建议字段：

- 当前结果类型
- 命中的结果边界
- 允许 / 拦截 / 降级 状态
- 被拦截原因
- 建议改写方向
- 是否触发自动重试

## 9.3 工具调用卡片

建议字段：

- 工具名
- 调用状态：准备 / 执行中 / 成功 / 失败 / 被拒绝
- 入参摘要
- 出参摘要
- 耗时
- 日志入口
- 重试入口

---

## 10. DevKit 与用户运行端的共享组件建议

为了保证一致性，建议共享以下组件：

1. 线程消息容器
2. 工具调用状态卡片
3. 审批卡片
4. TDC 校验状态条
5. Artifact 列表
6. 最终结果展示卡
7. 结果中的“最终交付 / 中间参考”分区

### 10.1 共享的好处

- 用户态与开发态一致
- 减少重复实现
- 减少 UI 心智切换
- 调试结果更接近真实用户体验

### 10.2 不应共享的组件

以下应保持 DevKit 专属：

- 对象编辑器
- 测试中心
- 预检清单
- 构建与打包流程
- 版本对比与基线设置

---

## 11. 输出格式建议

CLI 与 UI 输出都应遵守统一原则。

## 11.1 CLI 输出

建议同时支持：

- 人可读摘要
- `--json` 机器可读输出

### 统一输出结构建议

```json
{
  "status": "success",
  "command": "agent preflight",
  "summary": "3 passed, 1 warning, 0 failed",
  "items": [
    {
      "id": "tdc_boundary",
      "level": "pass",
      "message": "TDC boundary exists"
    },
    {
      "id": "governance_tests",
      "level": "warn",
      "message": "2 governance tests are skipped",
      "fix": "run agent test governance"
    }
  ]
}
```

## 11.2 UI 输出

建议所有运行状态都统一成以下枚举：

- `idle`
- `preparing`
- `running`
- `waiting_approval`
- `retrying`
- `blocked`
- `degraded`
- `failed`
- `completed`

这样日志、状态条、测试报告、结果页可以统一消费。

## 11.3 一期建议固定的退出码

为了让 CLI 能被编辑器任务、CI、脚本稳定消费，建议一期直接固定退出码语义：

| 退出码 | 含义 | 适用命令 |
|---:|---|---|
| `0` | 成功 | 所有命令 |
| `1` | 通用失败 | 所有命令 |
| `2` | 输入参数错误 | `init` / `run` / `debug` / `test` |
| `3` | 配置缺失或 schema 非法 | `validate` / `preflight` / `doctor` |
| `4` | 环境依赖缺失 | `doctor` / `tool test` |
| `5` | 测试失败 | `test` / `test governance` |
| `6` | 打包失败 | `package` / `inspect-package` |

这样可以支持：

- 终端脚本按退出码处理失败
- CI 针对不同失败类型给出不同提示
- 编辑器中的外部任务或脚本稳定消费 CLI

## 11.4 一期建议固定的运行产物文件

建议所有运行都按 `run_id` 在 `.agent/runs/` 下落盘，最少包含：

```text
.agent/runs/<run_id>/
├── run.json
├── input.json
├── steps.jsonl
├── tool_calls.jsonl
├── approvals.jsonl
├── tdc_checks.jsonl
├── result.json
└── logs.txt
```

### 最低要求

- `run.json`：运行元信息，如 `run_id`、开始时间、模式、工作区
- `input.json`：本次输入、关联文件、运行参数
- `steps.jsonl`：每一步状态变化
- `tool_calls.jsonl`：工具调用记录
- `approvals.jsonl`：审批请求与结果
- `tdc_checks.jsonl`：最终交付校验记录
- `result.json`：最终结果与 Artifact 索引
- `logs.txt`：便于快速查看的文本日志

这些文件本身就是一期最重要的调试基础设施。

## 11.5 一期建议固定的报告目录

为了让 `agent test`、`agent preflight`、`agent export-report` 产物统一，建议固定：

```text
build/reports/
├── doctor-summary.json
├── validate-summary.json
├── test-summary.json
├── governance-summary.json
├── preflight-summary.json
└── delivery-report.json
```

这样做的好处是：

- 产品、研发、测试都能快速找到报告
- 编辑器中可以直接打开和搜索同一目录
- 提交问题时可以直接附带整套材料

---

## 12. 典型失败场景与终端交互建议

## 12.1 本地工具缺失

表现：

- `Tool` 卡片失败
- `doctor` 检查失败
- 提供安装说明

## 12.2 工作区权限不足

表现：

- 调试运行器中在访问前就提示
- 可重新选择工作区
- 不应把失败隐藏成普通模型错误

## 12.3 TDC 拦截

表现：

- 在终端输出中单独显示“交付校验”节点
- 展示被限制的类型和原因
- 给出替代结果文件路径或重写建议

## 12.4 测试回归失败

表现：

- 测试报告中标红
- 标出失败的 `Skill`、输入样例、失败 step
- 提供“重放该失败样例”按钮

## 12.5 打包失败

表现：

- 包构建日志直接在终端输出
- 标出失败文件和失败阶段
- 给出重跑建议命令

---

## 13. 一期实现细节补充

为了让一期文档不只是“原则正确”，这里补充 4 个研发最需要直接落地的细项。

## 13.1 `agent doctor` 的检查顺序建议

建议固定检查顺序，避免输出混乱：

1. 项目根目录是否合法
2. 最小文件集是否齐全
3. 语言运行时是否可用
4. 包管理器是否可用
5. 本地依赖工具是否可用
6. 模型凭证是否存在
7. 工作区权限是否满足
8. MCP / 外部依赖是否可达

推荐输出顺序也保持一致，这样开发者每次看诊断结果都能形成稳定心智。

## 13.2 `agent validate` 的校验顺序建议

建议按“从静态结构到治理边界”的顺序校验：

1. `agent.yaml`
2. `Skill` 文件结构
3. schema 合法性
4. Tool 引用完整性
5. Mode 引用完整性
6. Knowledge 配置合法性
7. `TDC` 边界完整性
8. 测试目录可发现性

如果前置结构已经失败，就不必继续执行更深层校验，避免错误洪水。

## 13.3 `agent run` 的最小执行流程建议

一期建议把运行流程固定成下面 8 步：

1. 解析输入
2. 装载工作区
3. 装载 Agent / Skill / Tool 注册表
4. 生成 `run_id`
5. 执行线程
6. 记录工具调用、审批、TDC 检查
7. 写入 `result.json` 与 Artifact 索引
8. 输出终端摘要

这样做的好处是：

- `run`、`debug`、`replay` 可以共用一套落盘格式
- 即使后续增强输出方式，也不需要重做底层运行记录

## 13.3.1 `agent debug` 的分步调试模型建议

一期调试不应只是“打印更多日志”，而应支持真正可控的分步调试。

建议把一次线程执行拆成若干可暂停节点：

1. `prepare`
2. `plan`
3. `tool_before`
4. `tool_after`
5. `approval_before`
6. `approval_after`
7. `tdc_before`
8. `tdc_after`
9. `finalize`

### 建议支持的调试动作

- `step`：前进到下一个可暂停节点
- `next`：完成当前节点内部动作
- `continue`：继续直到下一个断点或结束
- `retry`：重试当前节点
- `abort`：终止当前运行
- `print`：打印当前上下文摘要

### 建议支持的断点设置

- `--break-on tool`
- `--break-on approval`
- `--break-on tdc`
- `--break-on error`
- `--break-at <node_id>`

### 建议终端交互方式

当进入暂停点时，终端输出：

```text
[Paused] run_id=run_20260409_001 node=tool_before step=3 tool=read_local_file
Available commands: step | next | continue | retry | abort | print
```

开发者输入对应指令后继续执行。

如果不想进入交互模式，也应支持纯参数化运行，例如：

```text
agent debug --step --break-on approval
agent debug --break-at step_3
agent debug --until step_5
```

这样既能支持人工调试，也能支持脚本化复现。

## 13.4 `agent package` 的最小打包步骤建议

建议至少按下面顺序执行：

1. 执行 `validate`
2. 确认最近一次 `preflight` 通过或重新触发
3. 收集最小源码对象
4. 收集 manifest 与依赖描述
5. 收集测试与治理摘要
6. 生成包文件
7. 生成包摘要索引

如果第 1 步或第 2 步失败，应直接终止打包，不要产出“半合法包”。

---

## 14. 竞品可借鉴思路，但不应机械照抄

## 14.1 可借鉴微信开发者工具

借鉴点：

- 项目管理
- 一键运行 / 预览 / 上传
- 真机 / 用户态模拟心智

## 14.2 可借鉴 Android Studio

借鉴点：

- Build / Run / Debug / Logcat 心智
- 工程视图
- 构建与签名流程
- 模拟器 + 真实环境切换

## 14.3 可借鉴工作流工具

借鉴点：

- 执行历史
- 节点与步骤调试
- 局部重跑
- 日志与错误定位

## 14.4 不应直接照抄的部分

- 过重的低代码画布
- 过复杂的通用插件市场
- 对非专业开发者友好的过度简化模式

因为你们一期的目标是：

**服务真正要交付工业级 Agent 的开发者。**

---

## 15. 一期建议优先实现顺序

这里不再使用 `P1`、`P2` 这种容易扩散范围的表达，而改成**一期内部 3 个里程碑**。

### M1：工程可启动

目标：开发者可以在本地把工程拉起来。

必须交付：

1. 项目脚手架
2. `agent init`
3. `agent doctor`
4. 标准项目目录
5. 基础 schema / 配置校验

### M2：运行可验证

目标：开发者可以跑通完整本地闭环。

必须交付：

1. `agent run`
2. `agent debug`
3. `agent replay`
4. `agent tool test`
5. `agent skill test`
6. 结构化运行日志
7. 失败样例落盘

### M3：交付可导出

目标：开发者可以形成可检查、可提审准备的本地制品。

必须交付：

1. `agent test`
2. `agent test governance`
3. `agent validate`
4. `agent preflight`
5. `agent package`
6. `agent inspect-package`
7. `agent export-report`

---

## 16. 最终建议

如果要把一期 DevKit 做得既真实可用、又不失控，建议始终坚持下面这句原则：

> **代码写作在编辑器里，验证闭环在 DevKit 里，交付材料在本地导出。**

只要这个边界不乱，后面的命令、测试和交付设计就会稳定很多。
