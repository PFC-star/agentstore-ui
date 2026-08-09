# Prompt Workflow Agent 链式编排架构与开发流程：旅游 PPT 示例

> **文档状态：当前方案**
>
> 本文定义 Prompt Workflow 的当前产品与开发方案。开发者定义可复用 Agent 和固定 Workflow；运行时由主 Agent 负责自动编排，或由引擎严格执行专项 Workflow。

CLI 的作用域、Picker、Editor、Run Setup、Todo 与 Waterfall 视觉语言沿用 [DevKit 产品交互设计](./devkit产品交互设计.md)；本文只补充 Agent 链式编排所需的配置、作用域和运行语义。已抽离的详细配置示例见 [PPT Agent 配置与 Workflow 完整示例](./13_Prompt_Workflow_PPTAgent配置与Workflow完整示例.md)；该文档目前是待同步材料，不是运行规范。

## 1. 先说结论

Prompt Workflow 只有一种可编排执行单元：**Agent**。

```text
开发者定义主 Agent
  + 定义若干职责隔离的执行 Agent
  + 用固定 Workflow 描述 Agent 的标准串联顺序
  + 为每个 Agent 装配独立 Prompt、Skill、Tool、Knowledge、模型和 DoD
  -> /sync 生成只读运行装配
  -> 自动协作：主 Agent 生成本次线性 Plan
  -> 专项处理：引擎执行选定的固定 Workflow
```

当前方案的核心边界是：

1. 开发者只定义 Agent 和固定 Workflow，不维护自动模式专用流程。
2. 主 Agent 的产品身份和自动编排原则写在根级 `prompts/system.md`。
3. 自动协作可以在本次 Run 中增删、替换、换序或重复调用已注册 Agent，但不修改 Agent 或源 Workflow。
4. 专项处理的首轮没有 Plan，严格执行固定 Workflow。
5. Agent 只能运行自身模型循环和调用自身 Tool，不能调度 Agent、Workflow 或主 Agent。
6. 同一 Workflow Invocation 中的 Agent 共享累积 Context，但 Prompt、Skill、Tool、Knowledge、Policy 和模型都不传递。
7. 确定性代码能力是 Tool；Tool 的前后校验、拦截和审计通过 Hook 挂载。
8. Requirements 和 DoD 是自然语言 Prompt，不是业务字段 Schema 或 Agent 必须提交的证据表。
9. Agent 的返回值是普通最终消息；状态、用量、Tool 调用、Artifact 和错误由平台记录。

## 2. 两种运行模式

| 项目 | 自动协作 | 专项处理 |
| --- | --- | --- |
| 用户入口 | `/run` Setup 选择“自动协作” | `/run` Setup 选择“专项处理”后选 Workflow |
| 能力来源 | 所有已注册 Workflow 引用过的 Agent | 选中 Workflow 的固定 Agent 链 |
| 首轮执行前 | 集中收集需求，展示并确认 Plan | 展示固定 Todo，不生成 Plan |
| 首轮执行结构 | 本次 Run 的线性 Agent 链 | 开发者定义的线性 Agent 链 |
| 执行中修改 | 可在安全边界生成新 Revision | 不改变当前 Workflow Invocation |
| 失败处理 | 主 Agent 可提议新 Todo 后缀 | 当前 Workflow Invocation 结束 |
| 用户界面 | 首次 Plan，确认后 Todo + Waterfall | Todo + Waterfall |

### 2.1 自动协作

```text
用户目标
  -> 主 Agent 读取 generated Workflow 和 Agent 摘要
  -> 选择候选 Agent
  -> 语义合并根级和候选 Agent 的 Requirements
  -> 尽量一次收集必要信息
  -> 生成完整 Plan
  -> 用户通过对话修改并确认
  -> 切换到 Todo + Waterfall
  -> 必要时生成不可变 Revision
```

Plan 只在自动协作中存在。首次必须完整展示；确认后默认折叠，但可再次展开只读查看。用户执行中提出修改时，界面以 Todo 差异为主，不重新强制展示整份 Plan。

主 Agent 可以调整本次调用关系，但所有新增能力必须来自 generated registry 中对自动编排可见的 Agent。

### 2.2 专项处理

```text
选择专项 Workflow
  -> 确认版本、预算、入参边界和固定步骤
  -> 创建独立 Workflow Invocation
  -> 直接展示固定 Todo
  -> 执行 Agent 按需调用用户交互 Tool
  -> 串行执行直到完成或失败
```

专项首轮不展示 Plan，也不允许修改正在执行的步骤。Workflow 完成后，同一 Session 不结束；第二轮起的普通文本由主 Agent 接管，只注入该 Workflow 的摘要和 Artifact 引用。系统不会自动重放 Workflow，也不会让最后一个执行 Agent 继续充当聊天 Agent。

### 2.3 模式切换

主 `/run` 会话可在自动协作和专项处理之间切换，但只能发生在没有 Agent 或 Tool 正在执行的安全边界。切换不修改已创建的 Plan Revision 或 Workflow Invocation：

- 自动协作进入专项时，主 Agent 将必要 Context 组装为 Workflow 入参。
- 专项完成后回到自动协作时，主 Agent 只接收摘要和 Artifact 引用，再决定下一轮行为。

## 3. 核心对象

| 对象 | 作用 | 边界 |
| --- | --- | --- |
| 主 Agent | 描述产品能力，理解目标，生成自动 Plan，调用 Agent 或 Workflow | 不进入 Workflow `steps[]`，不继承执行 Agent 的资源 |
| 执行 Agent | 使用独立模型循环完成一个专业职责 | 只能调用自身声明的 Tool，不能调度其它能力 |
| Workflow | 开发者定义的标准 Agent 串联顺序 | 只有线性 `steps[]`，每步只引用一个 Agent |
| Workflow Invocation | 一次固定 Workflow 执行 | 拥有独立入参、Context、预算、游标和 Trace |
| Plan Revision | 自动协作的当前线性执行版本 | 只追加，不覆盖已发生的步骤 |
| Todo | Plan 或 Workflow 的用户可见执行投影 | 只表示状态，不是配置真源 |
| Tool | Agent 可调用的确定性、外部系统或交互能力 | 不进入 Workflow，不拥有 DoD 或调度权 |
| Hook | Tool 生命周期上的校验、拦截、变换或观察逻辑 | 不能调度 Agent 或 Workflow |
| Requirements | 告诉模型执行前应尽量明确哪些信息 | 是 Markdown Prompt，不是字段 Schema |
| DoD | 告诉当前 Agent 何时可以结束 | 是 Markdown Prompt，不要求结构化 verdict |
| Context | 当前 Invocation 内由引擎维护的累积信息 | 不包含上一个 Agent 的私有配置 |
| Artifact | Tool 产生、由运行时登记的持久化文件或结构化资料 | Agent 只引用已登记版本；具体版本不可变，正式别名延后发布 |
| Invocation Record | 平台产生的运行记录 | 保存状态、用量、Tool/Hook、Artifact、错误和可观测消息 |

## 4. Agent 的执行模型

### 4.1 Agent 是独立 Subagent

每个执行 Agent 可以有不同的：

- 模型 provider、model ID、reasoning effort、调用参数、最大回合数和超时；
- System Prompt、Requirements 和 DoD；
- Tool、Skill 和 Knowledge；
- 在项目 Policy 上进一步收窄的 Agent Policy。

Agent 启动时只接收：

```text
平台通用约束
+ 当前 Agent 的 system Prompt、Requirements 和 DoD
+ 当前 Agent 声明的 Skill、Tool 和 Knowledge
+ 当前 Workflow 或 Plan 投影的累积 Context
```

它不接收主 Agent 的完整编排 Prompt，也不接收前一个 Agent 的模型设置或私有资源。

### 4.2 Agent 与 Skill

| 维度 | Agent | Skill |
| --- | --- | --- |
| 模型调用 | 有独立模型调用和回合循环 | 没有独立模型调用 |
| Prompt | 有自身 system Prompt | 是当前模型加载的 SOP 或方法模块 |
| Context | 获得 Invocation Context | 不拥有独立 Context |
| Tool | 有 Tool allowlist | 只能指导当前 Agent 使用已允许 Tool |
| 生命周期 | 有启动、回合、最终响应和终态 | 随当前 Agent 加载和释放 |
| DoD | 有 | 没有 |
| 调度权 | 不能调度其它 Agent | 也不能调度 Agent 或 Workflow |

### 4.3 Requirements

Requirements 使用自由 Markdown 描述需要的业务信息和补问原则。例如：

```markdown
执行旅游 PPT 方案前，尽量明确：
- 目的地城市、人数、天数和日期；
- 页数、受众、品牌模板和交付格式；
- 是否允许搜索当前交通与安全信息。

已能从用户提示、Context 或 Artifact 中确认的信息不要重复询问。
缺失信息时尽量合并成一次询问。
```

这种写法不再提供字段 ID 去重、静态类型校验、条件式 Tab 或确定性表单生成。自动协作由主 Agent 语义合并候选 Requirements；专项处理则由当前 Agent 按需调用通用交互 Tool。

需求收集默认最多 2 轮，平台硬上限是 3 轮。超过上限不会继续弹出新问题；当前 Agent 使用已有信息继续，实在无法满足 DoD 时结束为失败。

### 4.4 DoD

DoD 是 Agent 的自然语言结束指引，例如：

```markdown
只有同时满足以下条件时才结束：
- 已产生 12 页可编辑 PPTX；
- 引用和预算检查没有未解决的阻断项；
- 向下游说明产物版本、审核结果和仍存在的限制。
```

Agent 在模型循环中自行判断是否可以结束。开发者不需要定义 `id`、`required`、`passed` 或 `evidence`，Agent 也不需要提交逐项 verdict。页数、文件可打开、预算数字一致等确定性检查应实现在 Tool、Hook 或测试中，不伪装成模型证据数组。

### 4.5 最终响应与运行记录

Agent 结束时返回一条普通的最终 assistant 消息。它应说明做了什么、得到什么结果、引用了哪些已登记 Artifact，以及未完成时的原因，但不必包装成固定 JSON。

平台根据实际运行自动记录：

- `completed | failed | cancelled` 生命周期状态；
- 模型用量、费用、耗时和 Attempt；
- 可观测的模型消息，但不保存隐藏推理；
- Tool 调用、Hook 结果和 Approval；
- Tool 实际登记的 Artifact 引用；
- 异常、取消原因和可恢复诊断。

Tool 可以在 Agent 内部返回 `partial`。Agent 自行决定修复、再次调用或返回失败说明；`partial` 不是 Workflow Step 的公开终态。

## 5. Workflow 的执行模型

### 5.1 Workflow 只定义标准串联关系

一个 Workflow 包含：

- 身份、用途和自由对象入参说明；
- 整条链共享的 token 和费用预算；
- 有序 `steps[]`；
- 可选的关键返回选择；
- 是否作为专项入口展示。

每个 Step 只有两个开发者字段：

```yaml
- name: 用户界面显示的步骤名称
  agent_ref: 已注册的 Agent ID
```

`name` 是业务步骤名，不是 Agent 名。同一 Agent 可在一个 Workflow 中出现多次，每次由引擎生成独立 Step 实例和 Agent Invocation。

### 5.2 Context 传递

```text
Workflow 自由对象入参
  -> 完整传给 Agent 1
  -> 引擎记录 Agent 1 最终响应摘要、Tool 结果和 Artifact
  -> Agent 2 读取原始入参 + 当前累积 Context
  -> 继续串行执行
  -> 返回 Workflow 摘要和 Artifact 引用给主 Agent
```

引擎保留每个 Step 的原始最终消息和 Trace，同时生成适合后续 Agent 读取的累积摘要。Agent 不直接写共享 Context，也不得覆盖历史消息或 Artifact 版本。

不同 Workflow Invocation 之间不共享 Context。需要串联两个 Workflow 时，主 Agent 必须把前者的摘要和 Artifact 引用组装成后者的入参。

### 5.3 完成与失败

Workflow 没有独立 DoD。固定 Workflow Invocation 完成要求：

1. 每个 Agent Invocation 都正常 `completed`；
2. 整条链未超过共享 token 和费用预算；
3. 声明的关键 Artifact、最终响应或稳定运行元数据可解析。

任一 Agent `failed` 或 `cancelled` 时，当前 Workflow 停止，不访问后续 Step。该 Agent 的最终说明、Trace 和临时 Artifact 仍保留，但不更新正式交付别名。

### 5.4 明确不支持的结构

固定 Workflow 不支持 Workflow 引用 Workflow、条件分支、并行、Join、循环、回边、递归、Step 级资源覆盖或 Agent 间直接调用。

集合任务放在 Agent 的一次 Tool 调用中。例如 12 页 PPT 由一次批量渲染 Tool 处理，不展开成 12 个 Workflow Step。

## 6. 自动 Plan、Todo 与 Revision

### 6.1 Plan 的来源

`/sync` 生成 Workflow 目录和它们引用的 Agent 摘要。主 Agent 只能从这个并集选择 Agent，再结合用户目标和根级 system Prompt 生成本次 Plan。

自动 Plan 使用 `trismind/config.yaml` 的自动协作总预算，不累加源 Workflow 的预算。它可以增删、替换、换序或重复 Agent，但不能修改 Agent 源定义。

### 6.2 首次确认

首次 Plan 完整展示用户可见步骤、`agent_ref`、选择原因、预计结果和总预算。用户通过对话提出修改，系统生成候选差异并重新校验。候选版本校验失败时阻断，不静默回退或自动修复。

确认后：

- Plan Revision 冻结并保存到 `.trismind/sessions/<session_id>/plan.yaml`；
- Plan 默认折叠，可展开只读查看；
- 主界面切换为 Todo + Waterfall；
- 后续普通文本作为修改意图，不直接编辑 Plan 文件。

### 6.3 执行中的 Revision

用户主动提出的 Todo 修改可直接生成新 Revision。主 Agent 基于运行结果主动建议时，必须展示 Todo 差异并等待确认。

取消当前 Agent 只能发生在模型回合边界或 Tool 声明的安全边界。已完成步骤、Invocation Record 和 Artifact 保持不变；新 Revision 只改变当前未完成部分和后缀。

自动 Run 完成要求 active Revision 中未被替代的 Agent 都完成、总预算未超限，且必要 Artifact 或稳定运行输出可解析。旧失败保留在历史中，新 Step 通过 `supersedes` 明确替代，不把旧记录改写为成功。

## 7. Context、Artifact 与 Trace

### 7.1 Context 的累积方式

Context 不要求开发者声明通用 I/O Schema。引擎按 Invocation 和 Step 追加以下信息：

```text
invocation input
+ user-provided facts and interaction answers
+ each Agent final response and runtime summary
+ Tool results selected for downstream use
+ immutable Artifact references
+ failures, cancellations and recovery diagnostics
```

后续 Agent 看到的是这些信息的累积投影，而不是其它 Agent 的隐藏推理或私有配置。用户确认过的业务事实、原始入参、历史消息和 Artifact 具体版本都不能被后续 Agent 覆盖。

### 7.2 Artifact 版本

```text
artifact://deck_candidate@v1
artifact://deck_candidate@v2
artifact://outline@v3
```

每次写文件都产生新的具体版本。`workspace/output/final.pptx` 是逻辑别名；只有交付 Agent 完成版本绑定的用户确认并通过发布 Approval 时，引擎才原子切换别名。

失败或取消的 Agent 已生成文件可登记为 temporary Artifact，供诊断或自动恢复使用，但不得发布正式别名。

### 7.3 Trace

Trace 是平台追加式记录，包含 Invocation、Step、Attempt、可观测消息、Tool/Hook、Approval、Artifact、用量、耗时和错误。Waterfall 只是 Trace 的可展开投影。两者都不保存原始隐藏推理、secret 或不必要的完整大文件内容。

## 8. 开发者源目录

本方案保留 DevKit 现有项目结构，只新增 `agents/`、`workflows/` 和对应 generated 装配：

```text
travel-ppt-agent/
├── metadata.yaml
├── trismind/
│   ├── config.yaml
│   ├── policy.yaml
│   └── generated/
│       ├── agent.yaml
│       ├── effective_policy.yaml
│       ├── agents/<agent_id>.yaml
│       ├── workflows/<workflow_id>.yaml
│       └── tools/<tool_id>/tool.yaml
├── prompts/
│   ├── system.md
│   └── requirements.md
├── agents/
│   └── <agent_id>/
│       ├── agent.yaml
│       ├── policy.yaml
│       ├── prompts/
│       │   ├── system.md
│       │   ├── requirements.md
│       │   └── dod.md
│       ├── skills/                 # 可选 Agent 私有资源
│       ├── tools/                  # 可选 Agent 私有资源
│       └── knowledge/              # 可选 Agent 私有资源
├── workflows/<workflow_id>/workflow.yaml
├── skills/<skill_id>/SKILL.md           # 项目共享
├── tools/
│   ├── <tool_id>/
│   │   ├── tool.py
│   │   ├── tool.yaml
│   │   └── README.md
│   └── mcp/<server>.yaml
├── knowledge/
├── workspace/
│   ├── input/
│   ├── output/
│   └── temp/
├── test/
└── .trismind/sessions/<session_id>/plan.yaml   # 仅自动协作
```

不给每个子 Agent 复制 `metadata.yaml`、`trismind/` 或 `workspace/`。所有 Agent 仍属于同一 Agent Package。

| 资源类型 | 共享源 | Agent 私有源 | 装配规则 |
| --- | --- | --- | --- |
| Prompt | `prompts/system.md` | `agents/<id>/prompts/system.md` | 执行 Agent 只加载自己的 Prompt |
| Requirements | `prompts/requirements.md` | `agents/<id>/prompts/requirements.md` | 根级供主 Agent 使用，Agent 级只描述当前专业需求 |
| DoD | 无根级强制文件 | `agents/<id>/prompts/dod.md` | 只约束当前执行 Agent |
| Skill | `skills/` | `agents/<id>/skills/` | 共享用 `ref`，私有用 `source` |
| Tool | `tools/` | `agents/<id>/tools/` | 共享用 `ref`，私有用 `source` |
| Knowledge | `knowledge/` | `agents/<id>/knowledge/` | 共享用 `ref`，私有用 `source` |

`trismind/generated/**` 全部由 `/sync` 写入，开发者不得手改。

## 9. 配置字段与编写规则

### 9.1 根级文件

`metadata.yaml`、`trismind/config.yaml`、`trismind/policy.yaml`、根级 Skill、Tool 和 Knowledge 沿用 DevKit 现有字段。本文只增加以下编排相关约定：

| 文件 | 新增或强调的职责 |
| --- | --- |
| `prompts/system.md` | 主 Agent 身份、整体产品能力、自动编排和模式切换原则 |
| `prompts/requirements.md` | 通用需求收集 Prompt，不定义机器字段 Schema |
| `trismind/config.yaml` | 主 Agent 默认模型、自动协作总预算、需求收集轮次和 Run 默认值 |
| `trismind/policy.yaml` | Tool、网络、文件、MCP 和 Approval 权限上限 |

### 9.2 `agents/<agent_id>/agent.yaml`

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | ---: | --- |
| `id` | string | 是 | 项目内唯一 Agent ID，使用 snake_case |
| `name` | string | 是 | 开发者、Picker 和诊断界面显示名 |
| `description` | string | 是 | 职责、适用条件、边界和预期结果 |
| `version` | string | 是 | Agent 源定义版本 |
| `prompt` | string | 是 | 相对 Agent 目录的 `prompts/system.md` |
| `requirements` | string | 否 | 相对 Agent 目录的 `prompts/requirements.md` |
| `dod` | string | 是 | 相对 Agent 目录的 `prompts/dod.md` |
| `policy` | string | 是 | 相对 Agent 目录的 `policy.yaml` |
| `skills` | list | 否 | 共享 `ref` 或私有 `source` 列表 |
| `tools` | list | 否 | 共享 `ref` 或私有 `source` 列表 |
| `knowledge` | list | 否 | 共享 `ref` 或私有 `source` 列表 |

资源引用只有两种形式：

```yaml
skills:
  - ref: deck_storytelling
  - source: skills/client_narrative/SKILL.md
tools:
  - ref: web_search
  - source: tools/local_slide_analyzer/tool.py
knowledge:
  - ref: corporate_travel_policy
  - source: knowledge/client-brand/
```

`ref` 指向项目共享资源；`source` 相对当前 Agent 目录解析。不允许越出 Agent 目录，不允许共享和私有资源生成相同有效 ID，也不在 `agent.yaml` 内嵌完整 Skill、Tool 或 Knowledge 内容。

### 9.3 `nodes/<node_id>/policy.yaml`

> 注：子执行单元统一称为 **Node**（源目录 `nodes/<node_id>/node.yaml`），主编排者仍称主 Agent。CLI 入口为 `/node`。

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | ---: | --- |
| `version` | integer | 是 | Node Policy Schema 版本 |
| `model.capability` | string | 是 | 能力档位：`fast` / `normal` / `advanced`，在 `trismind/config.yaml` 的 `model_tiers` 解析为具体模型 |
| `model.parameters` | object | 否 | 温度等调用参数（**不含 `max_output_tokens`**，输出上限由档位决定） |
| `execution.max_turns` | integer | 是 | Node 内部模型回合上限 |
| `execution.timeout` | duration | 是 | Node Invocation 总超时 |
| `interaction.max_requirement_rounds` | integer | 否 | 当前 Node 最多补问轮次，不得超过项目和平台上限 |
| `interaction.max_confirmation_rounds` | integer | 否 | Artifact 确认往返上限 |
| `permissions` | object | 否 | 对项目 Policy 进一步收窄 |

模型不再用 `inherit` / `provider` / `id` 直接配置，而是通过 `model.capability` 三档选择；`trismind/config.yaml` 的 `model_tiers` 定义每档对应的 `provider`、`id` 和 `max_output_tokens`：

```yaml
# trismind/config.yaml
model_tiers:
  fast:     {provider: anthropic, id: claude-haiku-4-5,  max_output_tokens: 4000}
  normal:   {provider: anthropic, id: claude-sonnet-4-6, max_output_tokens: 8000}
  advanced: {provider: anthropic, id: claude-opus-4-8,   max_output_tokens: 16000}
```

```yaml
# nodes/<node_id>/policy.yaml
version: 1
model:
  capability: normal        # fast | normal | advanced
  parameters:
    temperature: 0.3
```

Node Policy 只能收窄项目权限，不能让已拒绝或需要 Approval 的能力直接放行。`/sync` 时把档位解析为具体模型并连同 Policy 写入 Run Snapshot，运行中不热更新。

### 9.4 Requirements 与 DoD 的编写

`requirements.md` 应写“需要什么信息、什么时候可以从 Context 推断、如何合并补问”，不写 UI Tab、字段 ID 或 JSON Schema。`dod.md` 应写“什么结果足以结束、什么情况必须继续、什么情况应说明失败”，不复制 Tool 的确定性校验逻辑。

`/validate` 对这两个文件只检查存在、可读、非空、引用可解析和文件大小上限，不做字段级语义证明。

### 9.5 `workflows/<workflow_id>/workflow.yaml`

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | ---: | --- |
| `id` | string | 是 | 项目内唯一 Workflow ID |
| `name` | string | 是 | Picker、Todo 和诊断界面显示名 |
| `description` | string | 是 | 用途、适用条件和预期结果 |
| `version` | string | 是 | Workflow 源定义版本 |
| `input_description` | string | 是 | 自由对象入参应包含的信息 |
| `budget.max_tokens` | integer | 是 | 整条链共享 token 上限 |
| `budget.max_cost` | number | 是 | 整条链共享费用上限 |
| `steps` | list | 是 | 至少一个有序 Agent Step |
| `steps[].name` | string | 是 | 当前 Workflow 内唯一的用户可见名称 |
| `steps[].agent_ref` | string | 是 | 已注册 Agent ID |
| `outputs` | list | 否 | 关键返回别名；缺省时返回运行摘要和所有 Artifact 引用 |
| `outputs[].name` | string | 是 | 返回给主 Agent 的名称 |
| `outputs[].from_step` | string | 是 | 当前 Workflow 中的 Step `name` |
| `outputs[].select` | enum | 是 | `final_response | artifacts | runtime_summary` |
| `specialized.enabled` | boolean | 是 | 是否出现在专项处理 Picker |

`outputs` 不能读取最终消息内部的任意 JSON 路径。选择 `artifacts` 时返回该 Step 实际登记的 Artifact 引用；不要求 Agent 预先声明 Artifact Schema。

### 9.6 Tool 与 Hook

Tool 的 I/O contract 继续由实现代码、类型注解和说明生成。`tool.yaml` 只保存不能从代码稳定推导的描述、capability、超时、可重试性和 Hook。

`/sync tool` 采用 **code-as-schema**：从 `@tool` 修饰器、函数签名类型注解和 **docstring** 解析，生成对齐 MCP `inputSchema` 风格的契约到 `trismind/generated/tools/<name>/tool.yaml`——每个入参带 `type` / `required` / `description`（description 取自 docstring 的 `Args:`），输出带 `description`（取自 docstring 的 `Returns:`），顶层 `description` 取 docstring 摘要。开发者只维护源码与最小元信息，不手写 schema。

首版 Hook 只支持 `PreToolUse`、`PostToolUse` 和 `PostToolUseFailure`，并只开放 `command` 和 `http` 实现。它们的输入、JSON 输出、退出码、`if`、超时和并发语义沿用 Claude Code Hook 的核心模式。异步 Hook 只能观察，不得修改输入输出、拦截、请求 Approval 或唤醒模型。

Hook 的 `additionalContext` 只注入当前 Agent 回合。后续 Agent 能看到的内容由引擎根据当前 Agent 的最终响应、Tool 结果和 Artifact 生成累积摘要，不依赖 Agent 提交结构化增量。

### 9.6A MCP 统一配置（local + remote）

MCP server 用**一份** `tools/mcp/<server>.yaml` 描述，通过 `type` 区分本地与远程（`type` 是唯一分类轴，旧 `transport` 字段已移除）：

| 字段 | 适用 | 说明 |
| --- | --- | --- |
| `name` | 两者 | server 唯一名 |
| `type` | 两者 | `local` \| `remote` |
| `version` | 两者 | server 版本 |
| `command` / `args` / `cwd` | local | 本地启动命令 |
| `docker_id` | local（可选） | 以容器方式启动时的镜像/容器 ID |
| `registry` / `url` | remote | 远程按名称自动下载 + 连接端点 |
| `auth` | 两者（可选） | `connection_ref`、`token_env`（token 环境变量）、`env`（额外鉴权环境变量，写进配置运行时注入） |
| `permissions` | 两者 | 每个 tool 的批准控制（`auto_permissions` \| `user_confirm`） |
| `tools` | 两者 | `discover` 探测写入；每个 tool 带 `enabled`（`true` 才暴露给运行时）+ capabilities/control/methods |

```yaml
# 本地：启动命令 + 可选 docker
name: local_docs
type: local
version: 1.0.0
command: node
args: ["./mcp/local-docs-server.js"]
docker_id:                 # 可选
auth:
  token_env: LOCAL_DOCS_MCP_TOKEN
  env: {DOCS_ROOT: knowledge}
permissions:
  local_docs.search: auto_permissions
tools:
  local_docs.search: {enabled: true, capabilities: [web.read], control: auto_permissions, methods: [GET]}
```

```yaml
# 远程：传入名称自动下载
name: github
type: remote
version: 1.4.0
registry: github-mcp
url: https://mcp.github.example.com/mcp
auth:
  connection_ref: github_oauth
  token_env: GITHUB_MCP_TOKEN
  env: {GITHUB_TOKEN: ${local_secure_store:GITHUB_TOKEN}}
permissions:
  github.search_repos: auto_permissions
  github.create_issue: user_confirm
tools:
  github.search_repos: {enabled: true,  capabilities: [web.read], control: auto_permissions, methods: [GET]}
  github.create_issue: {enabled: false, capabilities: [ticket.create], control: user_confirm, methods: [POST]}
```

**开发者例程**（`MCP ▸` 页命令，直接输入不带 `/`）：

```text
1) add                                     # 建配置，选 type: local | remote
2) discover github                         # 探测 server 全部工具，写入 tools:（默认 enabled: false）
3) ide github                              # 外部 IDE 打开配置：把要用的工具改 enabled: true，
                                           #   并填 auth.token_env / auth.env 鉴权
4) test github                             # 测 server 连接（先校验配置：type/url/command/tools）
5) test github github.search_repos --input '{"q":"mcp"}'   # 测某个已启用工具
6) /sync mcp                               # 只把 enabled: true 的工具生成进装配
```

其它页命令：`list`（列已装 server）、`show <name>`（看配置与工具/权限）、`schema <name> <tool>`、`logs <name>`、`reload <name>`、`remove <name>`。鉴权不再有独立 `auth` 命令，全部写在配置的 `auth` 段；配置编辑用 `ide <name>`（或内置 Editor），没有独立 `edit` 命令。

`/validate` 与 `test` 检查：`type` 必须为 `local`/`remote`；`remote` 需 `url` 或 `registry`；`local` 需 `command`；必须有 `tools`。`/sync mcp` 只把 `enabled: true` 的 tool 写进 `trismind/generated/mcp/<server>.yaml`，并投影 `type`/`docker_id`/`registry`/`auth`(含 env)/`permissions`。

### 9.6B Knowledge 来源与检索参数

Knowledge 通过 `knowledge/retrieval.yaml` 声明来源和检索配置。来源支持三类：

| `type` | 说明 | 附加字段 |
| --- | --- | --- |
| `file` | 单个本地文件（.md/.txt 等） | `path` |
| `directory` | 本地目录，递归纳入 | `path` |
| `structured` | 结构化数据 | `path` + `format`（`csv` \| `json` \| `db`） |

检索参数 `retrieval`：`top_k`（返回段数）、`chunk_size`（切块字符数）、`chunk_overlap`（相邻块重叠）。

```yaml
# knowledge/retrieval.yaml
version: 1
sources:
  - {type: file, path: travel_proposal_method.md}
  - {type: directory, path: destinations/}
  - {type: structured, path: budget_reference.csv, format: csv}
retrieval:
  top_k: 6
  chunk_size: 800
  chunk_overlap: 120
```

`/knowledge validate` 校验来源 `type`/`path`/`format` 与 `retrieval` 三参数（非负整数）；兼容旧的纯字符串 `sources` 列表。`/sync knowledge` 生成 `trismind/generated/knowledge/index.yaml`，`/knowledge reindex` 重建本地索引。

### 9.7 `/sync` 与 `/validate`

`/sync` 扫描 Agent、Workflow、Tool、Skill 和 Knowledge 源，解析共享 `ref` 与私有 `source`，生成只读装配。`/validate` 只检查，不写盘。以下问题必须阻断同步或运行：

- Agent、Workflow 或资源 ID 冲突；
- Prompt、Requirements、DoD、Policy 或私有 source 缺失；
- 私有 source 越出当前 Agent 目录；
- Agent Policy 扩大项目 Policy；
- Workflow `agent_ref` 不可解析、Step 名重复或出现禁止结构；
- Workflow 关键输出引用不存在的 Step 或不受支持的 selector；
- generated 装配缺失或比源文件旧。

### 9.8 CLI 命名兼容说明

本文从当前方案起将项目层 `/agent` 定义为 Subagent Control Page，`/workflow` 定义为 Workflow Control Page。[DevKit 产品交互设计](./devkit产品交互设计.md) 中现存的 `/agent page` 外部页面快捷方式是待单独同步的旧命名；本文不使用该旧入口，本次也不跨文档修改它。

> 原第 10–13 节已迁移到 13 号待同步示例文档。为保留已有 CLI 线稿和运行案例的引用稳定性，以下暂从第 14 节继续编号。

## 14. Workflow 模式下的开发者例程

本节从一个已经初始化的 `travel-ppt-agent` 项目开始。DevKit 不自动编写业务 Prompt、Skill、Tool、Knowledge、Agent 或 Workflow；`new` 只生成静态骨架，开发者在 Editor 中完成内容。

项目层 `/edit`、Skill/Tool/Knowledge 控制页、Editor、`validate`、`sync`、`remove` 以及通用成功/失败事件，全部沿用 [DevKit 产品交互设计](./devkit产品交互设计.md) 第 23 节的开发者例程，本节不重复它们的输出线稿。只有 Agent/Workflow 新作用域、隔离 Run、Workflow 调试层级和返回栈是本节的增量规范。

### 14.1 作用域和命令

```text
travel-ppt-agent ▸        项目层
Agent ▸                  Agent 选择和新建页
Agent(create_deck_proposal) ▸
                         某个 Agent 的开发页
Workflow ▸               Workflow 选择和新建页
Workflow(deck_production) ▸
                         某个 Workflow 的开发页
agent-run:<invocation_id> ▸
                         无 Session 的 Agent tmp 隔离试跑
run:<session_id> ▸        Workflow 或主 Agent 的持久运行作用域
Editor ▸                 内置编辑器，保存后先校验再返回来源页
```

项目层新增：

```text
/agent                  进入 Agent Control Page
/workflow               进入 Workflow Control Page
```

Agent 页命令：

```text
Agent ▸ new / list / back

Agent(<agent_id>) ▸
  edit <agent-relative-source>
  prompt
  requirements
  dod
  policy
  skill
  tool
  knowledge
  validate
  sync
  run "<prompt>"
  remove
  list
  back
```

Workflow 页命令：

```text
Workflow ▸ new / list / back

Workflow(<workflow_id>) ▸
  edit
  agent
  validate
  sync
  run [--session new|<session_id>] [--workspace <workspace_id>]
      [--approval auto|confirm|all] [--capability basic|advanced|auto] ["<prompt>"]
  remove
  list
  back
```

Workflow 页不提供 `preview`、`steps`、`history` 或 `clone`。`workflow.yaml` 仍有 `steps[]`，但只通过 `edit` 进入 Editor 维护，不增加另一套 Step 命令。

`edit <agent-relative-source>` 直接打开指定文件，不进入 Picker；`prompt`、`requirements`、`dod` 和 `policy` 是对固定文件的快捷命令。Workflow 只有一个结构真源，因此 `edit` 直接打开 `workflow.yaml`。

Agent 页的 `skill`、`tool` 和 `knowledge` 直接进入对应的 Agent 作用域控制页，进入后使用与项目级 Skill/Tool/Knowledge 页相同的 REPL 命令，不再打开一层 Picker。`list` 才负责列出资源，`edit <name>` 直接编辑，`new/import/validate/test/remove/back` 的行为和输出沿用 DevKit 既有控制页。

只有对象选择才使用 Picker：项目层 `/agent`、`/workflow`、对象页 `list`，以及 Workflow `agent` 的关联 Agent 选择。对象页 `list` 选中另一个对象后进入它的开发页，`Esc` 保留当前对象。

### 14.2 完整开发路径

| 顺序 | 操作 | 为什么需要 | 主要输入 | 资产或结果 | 下一步 |
| ---: | --- | --- | --- | --- | --- |
| 1 | `/agent` 后 `new` | 先建立可独立试跑的专业能力 | Agent ID 和显示名 | Agent 骨架 | 编辑 Agent |
| 2 | `edit <source>` 或文件快捷命令 | 确定职责、模型、需求和结束条件 | 业务方法和模型选择 | Agent 源定义 | 装配资源 |
| 3 | `skill/tool/knowledge` | 让 Agent 只拥有完成职责必需的资源 | 共享 ref 或私有 source | 可解析资源装配 | Agent `validate` |
| 4 | Agent `validate` | 在运行前发现引用、Policy 和 Prompt 问题 | 当前 Agent 源文件 | 只读检查结果 | Agent `sync` |
| 5 | Agent `sync` | 生成当前 Agent 的只读运行装配 | 通过校验的源 | generated Agent | Agent `run` |
| 6 | Agent `run "<prompt>"` | 隔离检查 Prompt、Tool、Hook、DoD 和最终响应 | 命令行中唯一的首轮 Prompt | tmp Agent Invocation 和临时 Artifact | 修复或创建 Workflow |
| 7 | `/workflow` 后 `new/edit` | 将已验证 Agent 组合成标准顺序 | 预算、入参说明、`name + agent_ref` | Workflow 源定义 | 检查关联 Agent |
| 8 | Workflow `agent` | 从当前 Step 直达对应 Agent 修复 | Workflow 已引用 Agent | Agent Editor，并保留返回栈 | Workflow `validate` |
| 9 | Workflow `validate/sync` | 检查顺序、预算、引用和关键返回 | Workflow 与 Agent generated | generated Workflow | Workflow `run` |
| 10 | Workflow `run` | 复用主 Run 的 Session/Workspace，先逐步检查，再连续验证整链 | Session、Workspace 和 Workflow 首轮 Prompt | Workflow 分层 Waterfall、Artifact 和运行摘要 | 项目全量检查 |
| 11 | 项目 `/sync` 和 `/validate` | 确保整包 generated 一致 | 全部开发者源 | 可运行 Agent Package | 主 Agent 联调 |
| 12 | 项目 `/run` | 验证自动协作与专项处理的真实交互 | 用户目标或专项 Workflow | 完整 Session | 可选固化测试 |
| 13 | 项目 `/test` | 将已跑通行为固化为回归用例 | test fixture | 可重复测试结果 | 提交或继续开发 |

Agent 和 Workflow 页不再新建独立 `test` 命令。它们的 `run` 是手动隔离试跑和调试入口；需要可重复回归时，使用 DevKit 现有项目级 `/test`。

表中 `new/edit/skill/tool/knowledge/validate/sync/remove` 的事件格式、资产影响、失败恢复和 Editor 行为与 DevKit 第 23 节保持一致，下文只展开 Workflow 模式的差异。

### 14.3 新建并选择 Agent

```text
travel-ppt-agent ▸ /agent

Agent ▸
  ● New Agent
  ○ prepare_trip_context       资料准备
  ○ create_deck_proposal       方案生成
  ○ build_and_review_deck      构建审核
  ○ deliver_deck               交付验收
  ○ optimize_target_slides     定向优化
  ↑↓/j/k select · Enter open · type filter · Esc back
```

选择 `New Agent` 后输入 `create_deck_proposal`。`new` 的交互和输出与 DevKit 既有 Skill/Tool `new` 一致：只创建 `agent.yaml`、`policy.yaml`、三个 Prompt 文件和可选私有资源目录，标记 generated 待 `sync`，然后进入 `Agent(create_deck_proposal) ▸`。同 ID 已存在时不覆盖，处理方式仍为 `Open existing / Rename / Cancel`。

### 14.4 编辑 Agent 和资源

编辑命令直接带目标，不经过 Definition Picker：

```text
Agent(create_deck_proposal) ▸ edit agent.yaml
Agent(create_deck_proposal) ▸ edit policy.yaml
Agent(create_deck_proposal) ▸ prompt
Agent(create_deck_proposal) ▸ requirements
Agent(create_deck_proposal) ▸ dod
```

`edit` 没有目标时只返回 Usage，不打开 Picker。进入 Editor 后的 INSERT/NORMAL、保存、搜索、结构化文件校验和失败恢复完全沿用 DevKit 第 23.3 节。

除内置 `Editor ▸` 外，`ide <file>` 用**外部 IDE** 打开同一文件：优先用 `trismind/config.yaml` 的 `ide_command`，否则 `$VISUAL`/`$EDITOR`，再否则 `code`；都不可用或非 TTY 时只打印绝对路径供手动打开。`ide` 在项目层、Node/Workflow 对象页和资源页均可用（如 `Node(create_deck_proposal) ▸ ide node.yaml`）。

`skill`、`tool` 和 `knowledge` 进入带 Agent 作用域的对应控制页，而不是资源 Picker。以 Tool 为例：

```text
Agent(create_deck_proposal) ▸ tool

Agent Tool(create_deck_proposal) ▸ help
Actions:
  new <name>
  import <project-tool|path|registry-coordinate>
  list
  edit <name>
  validate [name]
  test <name> --input <json>
  remove <name>
  mcp
  back
  exit
```

这些命令的输入形式、Editor、Tool 测试、MCP 跳转和事件输出与项目级 `Tool ▸` 一致，只有资产作用域不同：

- `new <name>` 在 `nodes/<id>/tools/` 下创建私有 Tool。
- `import <project-tool>` 向 `node.yaml` 增加共享 `ref`，不复制项目级源文件；导入路径或 registry 资源时，生成当前 Node 的私有 source。
- `list` 以文本列表区分 `shared ref`、`private source` 和 `inherited from main Agent`，不是 Picker。
- `edit <name>` 直接打开私有源；编辑共享源时明示影响范围，确认后跳到项目级 Tool 页。
- `remove <shared-ref>` 只解除当前 Node 引用；私有资源的删除沿用标准引用检查和确认流程。
- `back` 回到 `Node(create_deck_proposal) ▸`。

**从主 Agent 批量继承 Tool（黑/白名单，不复制文件夹）**：在 `nodes/<id>/tools/` 下放一个 `main_tools.yaml` 配置文件即可按名单引用项目级（主 Agent）工具：

```yaml
# nodes/<node_id>/tools/main_tools.yaml
mode: whitelist          # whitelist（只引用列出的）| blacklist（引用除列出外的全部）
tools:
  - web_search           # 主 Agent（项目级 tools/）里的工具名
```

`/sync` 与 `validate` 会把它展开成 `ref` 条目并入当前 Node 的工具集，只引用不复制源文件；名单里出现未注册的主 Agent 工具会阻断校验。

Agent Skill 和 Agent Knowledge 使用各自项目级控制页的命令集和输出规范，同样只增加共享 `ref`/私有 `source` 的作用域区分。

### 14.5 Agent 校验、同步与隔离 Run

Agent 页的 `validate` 和 `sync` 使用 DevKit 现有校验、generated stale 和失败恢复格式。它们只将作用域收窄到当前 Agent：校验 Definition、Policy 收窄、Prompt/Requirements/DoD、共享 `ref`、私有 `source` 和 Tool contract；同步时生成 `trismind/generated/agents/<id>.yaml`。本节不再复制 `/validate` 与 `/sync` 的输出线稿。

Agent 隔离 Run 只有一种入口，而且 Prompt 必须作为 `run` 参数同时提交：

```text
Agent(create_deck_proposal) ▸ run "为 30 人、6 天东京—京都企业团生成 12 页客户提案大纲；将这段文本作为主 Agent 传入的累积 Context。"
```

`run` 不带 Prompt 时只返回 `Usage: run "<prompt>"`，不进入输入页。它没有 Session Picker、Workspace Picker、模式选择、持久 Session 或后续主动输入；平台直接创建一个使用默认 `tmp` 的 Agent Invocation。该 Prompt 是开发者唯一一次主动输入，用于模拟主 Agent 传递的记忆、Workflow 入参和前序摘要。

Agent 隔离 Run 沿用 DevKit Waterfall 的单色 OP、Enter/`o` 展开和 `c`/Esc 折叠规则，但不会出现 Session 和 Workflow 层：

```text
Agent Invocation agent_inv_021 · tmp
├── Initial prompt                      simulated parent Context
├── Agent definition snapshot            Prompt / Policy / Skill / Tool / Knowledge
├── Observable model turns
│   ├── Tool call
│   │   └── Hook results
│   └── Input / Choice / Confirm / Approval   only when Agent requests it
├── Final response                      ordinary assistant message
├── Temporary Artifacts                 immutable versions, no formal alias update
└── Usage / duration / error            platform record
```

执行开始后，开发者只能回答 Agent 主动发起的 `Input ▸`、`Choice ▸`、`Confirm ▸` 或 `Approval ▸`，不能追加第二条 Prompt。Agent 返回普通最终消息后，Invocation 立即结束并回到 `Agent(create_deck_proposal) ▸`。状态、Tool/Hook、Artifact、Token、费用、耗时和错误由平台记录，不要求 Agent 提交结构化结果包。

### 14.6 新建并编辑 Workflow

```text
travel-ppt-agent ▸ /workflow

Workflow ▸
  ● New Workflow
  ○ material_prepare          旅游提案资料准备
  ○ deck_production          完整旅游客户提案
  ○ single_slide_optimize    优化指定 PPT 页面
  ↑↓/j/k select · Enter open · type filter · Esc back
```

选择 `New Workflow` 后输入 `deck_production`。`new` 按 DevKit 通用资源创建规则写入 `workflows/deck_production/workflow.yaml`，标记 generated 待 `sync`，然后进入对象页。`edit` 直接打开该 `workflow.yaml`，不显示文件 Picker。开发者在其中编写 `id`、`name`、`description`、`version`、`input_description`、共享 `budget`、`steps[]`、可选 `outputs` 和专项可见性。

```yaml
id: deck_production
name: 完整旅游客户提案
description: 从材料准备到客户验收的标准 12 页 PPT 生产链。
version: 1.0.0
input_description: >
  客户目标、旅行边界、输入文件引用、搜索范围和交付偏好。
budget:
  max_tokens: 220000
  max_cost: 18.0
steps:
  - name: 资料准备
    agent_ref: prepare_trip_context
  - name: 方案生成
    agent_ref: create_deck_proposal
  - name: 构建并审核 PPT
    agent_ref: build_and_review_deck
  - name: 交付验收
    agent_ref: deliver_deck
outputs:
  - name: delivery
    from_step: 交付验收
    select: artifacts
specialized:
  enabled: true
```

### 14.7 从 Workflow 跳转到关联 Agent

```text
Workflow(deck_production) ▸ agent

Workflow Agent ▸ deck_production
  ○ 资料准备          prepare_trip_context
  ● 方案生成          create_deck_proposal
  ○ 构建并审核 PPT   build_and_review_deck
  ○ 交付验收          deliver_deck
  Enter open Agent · Esc back
```

选中后进入同一个 `Agent(create_deck_proposal) ▸` 开发页。导航栈记录进入来源；此时 `back` 回到 `Workflow(deck_production) ▸`，而不是项目层。从项目 `/agent` 进入同一 Agent 时，`back` 则回项目层。

### 14.8 Workflow 校验、同步和删除

Workflow 页的 `validate`、`sync` 和 `remove` 沿用 DevKit 第 23 节相同的命令输入、成功/失败事件、generated stale、引用阻断和确认行为，本节不重复输出线稿。

Workflow 作用域只增加以下检查：Step `name` 唯一、`agent_ref` 可解析、共享预算合法、`outputs` 选择器稳定，以及不存在分支、循环、并行和 Workflow 嵌套。`sync` 生成 `trismind/generated/workflows/<id>.yaml` 并冻结所引用 Agent 的装配版本。删除 Workflow 只删除源目录，generated 残留由下一次项目 `/sync` 清理；Agent 仍被任一 Workflow 引用时，Agent `remove` 必须阻断，首版不提供强制删除。

### 14.9 Workflow Run 与逐步调试

Workflow `run` 复用主 Agent `/run` 的 Session、Workspace、Approval、Capability 和 Run 输入归属规则，但把首轮任务固定为当前 Workflow：

```text
Workflow(deck_production) ▸ run [--session new|<session_id>] [--workspace <workspace_id>]
                                  [--approval auto|confirm|all]
                                  [--capability basic|advanced|auto] ["<prompt>"]
```

- 显式提供 `--session`、`--workspace` 或 Prompt 时，和主 `/run` 一样跳过对应 Picker，并在开始前展示解析结果。
- 省略 Session 或 Workspace 时，使用 DevKit 第 23.13 节相同的 Session Picker 和 Workspace Picker；本文不复制这两张通用线稿。
- 未携带 Prompt 时，Setup 完成后进入 `run:<session_id> ▸` 等待普通文本；进入 Run 作用域后不能再次输入 `run`。
- 第一个被接受的 Prompt 连同当前 Session 摘要和 Workspace 引用组成 Workflow Invocation 入参。首轮不生成 Plan，也不允许改变固定 Step。
- Approval、Capability、Artifact 和多轮 Session 语义沿用主 Run。固定首轮不接受 `--plan`；主 Run 的 Plan Control 在这里被 Workflow 专属的执行控制替代。

例如，参数直达后进入 Workflow 专有的执行控制：

```text
Workflow(deck_production) ▸ run --session new --workspace ws_030 "为 30 人、6 天东京—京都企业团生成 12 页可编辑客户提案。"

Execution control ▸ deck_production
  ○ Continuous
  ● Step debug
  Enter start · Esc cancel
```

`Continuous` 串行执行到完成、失败、取消或真实交互暂停。`Step debug` 在每个 Agent 开始前暂停，并提供以下面板动作；它们不是 slash 命令：

```text
Step debug ▸ 2/4 方案生成
  ● Continue step
  ○ Run to end
  ○ Re-run current step
  ○ Stop invocation
```

不提供 Skip。`Re-run current step` 从当前 Step 执行前冻结的 Context 创建新的 Attempt，旧 Attempt 仍保留在 Waterfall；下游 Step 已开始后不能重跑上游 Step。开发者可先逐步检查一个或多个 Step，再用 `Run to end` 完成当前 Invocation。若修改了 Agent 或 Workflow 源文件，必须退出当前 Invocation，在对应对象页完成 `validate` 和 `sync` 后，再新建 `Continuous` Invocation 做整链回归。

Workflow Run 的 OP 名称、颜色、折叠键和等待面板沿用 DevKit Waterfall，但层级比主 Agent Run 多出 `Workflow Invocation → Step → Attempt → Agent Invocation`。代表性展开结构如下：

```text
Session sess_030 · Workspace ws_030
└── Turn 1 · fixed Workflow
    └── Workflow Invocation wf_inv_030 · deck_production@1.0.0
        ├── Invocation input / definition snapshot / shared budget
        ├── Step 1 资料准备
        │   └── Attempt 1 · completed
        │       ├── Pre-step Context snapshot
        │       ├── Agent Invocation inv_001 · prepare_trip_context
        │       │   ├── prompt_rendered · this Agent only
        │       │   ├── observable model turns
        │       │   ├── Tool call
        │       │   │   ├── PreToolUse Hook
        │       │   │   ├── Tool result / temporary Artifact
        │       │   │   └── PostToolUse or PostToolUseFailure Hook
        │       │   ├── Final response
        │       │   └── Artifact / usage / duration / error
        │       └── Context handoff to next Step
        ├── Step 2 方案生成
        │   ├── Attempt 1 · historical
        │   └── Attempt 2 · active
        │       └── Agent Invocation inv_003 · create_deck_proposal
        ├── Step 3 构建并审核 PPT
        ├── Step 4 交付验收
        └── Workflow summary / selected Artifacts / budget usage / error
```

主 Run 原有的 Session、Turn 和 OP 层仍然存在；Workflow 只是把一次固定链作为 Turn 内的复合 Invocation 展开。每个 Step 显示输入 Context、Agent Snapshot、Tool/Hook、普通最终响应、Artifact 和平台运行元数据；Agent 的 Prompt、Skill、Tool、Knowledge 和模型配置不会混入后续 Step。Waterfall 不展示或保存隐藏推理。

Workflow 完成后，引擎把运行摘要和 Artifact 引用交回主 Agent，并保留当前 Session 与 Workspace。从第二轮开始，普通文本按主 Agent 的多轮规则处理，不重跑 `deck_production`，也不续聊末步 `deliver_deck`：

```text
run:sess_030 ▸ 请给我总结客户最可能追问的三个问题。
                 handler=main_agent · turn=2
```

### 14.10 项目全量同步、联调与回归

所有 Agent 和 Workflow 隔离跑通后回到项目层，依次执行 `/sync` 和 `/validate`。命令参数、事件输出、generated stale、失败修复和下一步提示完全沿用 DevKit 第 23.11 节，本节不再重复终端线稿；全量扫描只额外纳入 `agents/`、`workflows/`、共享/私有资源引用和 Workflow 结构检查。

随后使用主 Agent `/run` 联调两种产品入口：

1. 自动协作：确认主 Agent 能语义合并 Requirements、生成 Plan、通过对话修改、确认后展示 Todo，并在失败时提出 Revision。
2. 专项处理：选择 `single_slide_optimize`，确认首轮无 Plan、按固定 Todo 执行，完成后第二轮由主 Agent 接管。

主 `/run` 的 Session、Workspace、模式、Approval、Capability、Waterfall 和多轮输入继续以 DevKit 第 23.13 节为基础；本文第 2、16–19 节只定义自动协作与专项处理的差异。项目 `/test` 仍负责把已跑通行为固化为 fixture，Agent/Workflow 页面不增加独立 `test` 命令。

### 14.11 与既有初始化例程的关系

`/init` 不属于本节开发主线，其 Picker、模板创建、事件输出和失败恢复完全沿用 DevKit 第 23.3 节。Full 模板只需在既有目录上增加 `agents/`、`workflows/` 和对应 generated 目录；开发者从项目层 `/agent` 或 `/workflow` 开始本文例程。

## 15. 旅游 PPT 案例基线

### 15.1 用户目标和输入

用户要为 30 人企业客户制作一份 6 天东京—京都提案：

> 基于我提供的目的地资料、预算表和品牌模板，做一份 12 页中文客户提案。请补充当前交通与安全信息，最终给我可编辑 PPTX、引用和审核结果。

Workspace 输入：

```text
workspace/input/destination-guide.pdf
workspace/input/team-budget.xlsx
workspace/input/brand-template.pptx
```

已知要求：

- 目的地：东京—京都；
- 团队：30 人；
- 行程：6 天；
- 受众：企业行政、采购和管理层；
- 固定 12 页；
- 使用 `web_search` 与 `url_fetcher` 核验当前交通和安全信息；
- 预算数字必须可追溯到 Excel 版本和单元格；
- 最终文件必须可编辑；
- 大纲和最终交付都要通过版本绑定的用户确认。

### 15.2 12 页内容边界

方案 Agent 可以根据材料调整页标题，但必须覆盖以下页面目标：

| 页码 | 页面目标 |
| ---: | --- |
| 1 | 客户与提案主题 |
| 2 | 需求摘要与方案原则 |
| 3 | 6 天路线总览 |
| 4 | 东京阶段体验 |
| 5 | 东京到京都交通 |
| 6 | 京都阶段体验 |
| 7 | 预算结构与口径 |
| 8 | 酒店与餐饮建议 |
| 9 | 团队活动与品牌体验 |
| 10 | 当前交通和安全信息 |
| 11 | 执行保障与风险预案 |
| 12 | 下一步与确认事项 |

这个页面边界是案例输入，不是写死在平台里的统一模板。

## 16. 自动协作：成功路径

### 16.1 `/run` Setup

开发者在项目层启动 Run：

```text
travel-ppt-agent ▸ /run
[10:00:00] ▸ run.setup
            prompt     empty
            next       choose session, workspace, run mode, approval and capability
```

```text
Session picker ▸
  ● New session
  ○ sess_018  上次的东京提案审核
  ↑↓ select · Enter continue · Esc cancel

Workspace picker ▸
  ● New versioned workspace
  ○ ws_021  readonly  imported-client-files
  ↑↓ select · Enter continue · Esc cancel

Mode picker ▸
  Run mode
    ● 自动协作    plan:locked · 先收集需求并确认 Plan
    ○ 专项处理    plan:none · 选择固定 Workflow，直接进入 Todo

  Approval behavior
    ○ auto
    ● confirm
    ○ all

  Model capability
    ○ basic
    ● advanced
    ○ auto

  Enter apply · Esc cancel
```

```text
[10:00:12] ✓ session.started
            session       sess_023
            workspace     ws_023 versioned
            run_mode      automatic
            plan_control  locked
            mode_source   run setup
            approval_mode confirm
            capability    advanced
            prompt        waiting

Topbar: travel-ppt-agent · sess_023 · ws_023:v · mode:auto · plan:locked · approval:confirm · capability:advanced

run:sess_023 ▸ 基于三份输入材料，制作 12 页东京—京都企业客户提案，补充当前交通与安全信息。
```

进入 Run scope 后，用户直接输入普通提示词，不再重复 `/run`。

此时 `/mode` 面板仍遵循 DevKit Run 菜单：

```text
run:sess_023 ▸ /mode
Mode ▸ before first prompt
  Structure    automatic (plan:locked) | specialized (plan:none)
  Approval     auto | confirm | all
  Capability   basic | advanced | auto
  Enter apply · Esc keep current values

During an active Agent or Workflow Invocation:
  Structure    unavailable until the next safe boundary
  Approval / Capability remain adjustable where policy permits

At a safe boundary:
  Structure    automatic | specialized
  The switch creates a new invocation; it never rewrites the current one
```

### 16.2 候选 Agent 和需求收集

```text
[10:00:20.040] ✓ prompt.accepted
               session       sess_023
               run_mode      automatic
               plan_control  locked
               mode_source   run setup
               topbar        mode:auto · plan:locked · approval:confirm · capability:advanced
[10:00:20.160] ✓ registry.loaded
               workflows     3
               agent_pool    5
[10:00:20.340] ✓ candidates.selected
               agents        prepare_trip_context
                             create_deck_proposal
                             build_and_review_deck
                             deliver_deck
[10:00:20.410] ✓ requirements.sources.loaded
               root          prompts/requirements.md
               agents        4 Markdown requirement prompts
[10:00:20.415] ✓ requirements.synthesized
               source        prompt + session facts + candidate requirements
               known         东京—京都、30 人、6 天、12 页、品牌模板、交付格式
               missing       具体出行日期
               round         1/2
[10:00:20.420] ⏸ user_interaction.form
               next          Form ▸
```

```text
┌─ Form ▸ 补充旅游提案信息 ──────────────────────────────────────────────┐
│ 已从提示和材料中确认：东京—京都、30 人、6 天、12 页。     │
│                                                                      │
│ 请补充具体出行日期，用于核验交通和安全信息的时效性：   │
│  2026-10-12 至 2026-10-17                                      │
│                                                                      │
│ 该问题由主 Agent 根据 Markdown Requirements 临时生成；             │
│ 它不对应固定字段 ID、Tab 或开发者手写的表单 Schema。        │
│                                                                      │
│  Submit    Cancel                                                    │
└──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

提交后，引擎把用户回答作为已确认会话事实追加到当前 Session。后续 Agent 可以读取，但不能改写用户的原始回答。如果后续仍发现关键信息缺失，主 Agent 可在轮次上限内再补问，但不重复询问已确认信息。

### 16.3 首次 Plan 与对话修改

```text
[10:01:04] ✓ requirements.completed
            round        1/2
            added_fact   travel dates: 2026-10-12 to 2026-10-17
            remaining    none known
[10:01:04] ✓ plan.generated
            revision     plan_rev_001
            budget       240000 tokens / 18.0
            outputs      final_pptx -> s04_deliver
                         source_register -> s01_prepare_customer_materials
                         review_report -> s03_build_review
            next         Plan ▸
```

```text
┌─ Plan ▸ 东京—京都 12 页客户提案 ─────────────────────────────────────┐
│ Revision: plan_rev_001 · Budget: 240000 tokens / 18.0               │
│ Required outputs: editable PPTX · source register · review report   │
│                                                                      │
│ 1. 准备客户资料                                                     │
│    Agent: prepare_trip_context                                      │
│    Reason: 后续方案必须基于可追溯材料和当前信息。                   │
│    Output: material package + source register                       │
│                                                                      │
│ 2. 生成提案方案                                                     │
│    Agent: create_deck_proposal                                      │
│    Reason: 在高成本构建前锁定叙事、预算口径和版式规格。             │
│    Output: confirmed outline + slide spec + citation map            │
│                                                                      │
│ 3. 构建并审核 PPT                                                   │
│    Agent: build_and_review_deck                                     │
│    Reason: 将规格批量构建并完成确定性与语义审核。                   │
│    Output: candidate PPTX + review report                           │
│                                                                      │
│ 4. 确认并发布交付                                                   │
│    Agent: deliver_deck                                              │
│    Reason: 最终交付必须绑定具体版本并获得用户接受。                 │
│    Output: published PPTX alias + receipt                           │
│                                                                      │
│  Confirm and execute    Other information    Exit run               │
└──────────────────────────────────────────────────────────────────────┘
```

用户通过对话补充：

```text
Plan ▸ Other information
Input ▸ 第 7 页预算必须同时给出人均和总额，第 10 页把安全信息按出发前、在途、现场三类组织。

[10:01:32] ✓ plan.feedback.received
            context_added user_feedback.plan
            structure     unchanged
            reasons       step 2 and step 3 updated
            revision      plan_rev_002

Plan diff ▸
  ~ 生成提案方案
    + 第 7 页同时输出人均和总额，并保持 Excel 单元格引用
    + 第 10 页按出发前、在途、现场组织安全信息

  No Agent added, removed, replaced or reordered.
  Confirm and execute    Other information
```

用户确认后，完整 Plan 默认折叠：

```text
[10:01:50] ✓ plan.confirmed
            revision      plan_rev_002
            source        conversation
            file          .trismind/sessions/sess_023/plan.yaml
            next          Todo + Waterfall

┌─ Run ▸ Todo + Waterfall ─────────────────────────────────────────────┐
│ Plan ▸ plan_rev_002 · confirmed · 4 steps · Enter expand read-only │
├─ Todo ───────────────────────┬─ Waterfall · 准备客户资料 ───────────┤
│ ◉ 准备客户资料              │ ◉ agent.start                        │
│ ○ 生成提案方案              │   prepare_trip_context · inv_001     │
│ ○ 构建并审核 PPT            │ ○ model turn                         │
│ ○ 确认并发布交付            │ ○ Tool calls                         │
│                              │ ○ Final response                     │
├──────────────────────────────┴───────────────────────────────────────┤
│ Focus: Waterfall · Enter expand event · ↑↓ move · Plan stays folded │
└──────────────────────────────────────────────────────────────────────┘
```

### 16.4 资料准备 Agent

```text
[10:02:00.010] ▸ agent.start
               step          准备客户资料
               agent         prepare_trip_context
               invocation    inv_001
               model         anthropic/claude-sonnet-4-6
               context       plan input + confirmed session facts

[10:02:00.180] ▸ tool_call   file_reader
               input         destination-guide.pdf@v1
[10:02:01.020] ✓ tool_result sections=18 citations=42

[10:02:01.100] ▸ tool_call   spreadsheet_parser
               input         team-budget.xlsx@v1
[10:02:01.760] ✓ tool_result sheets=3 cells_mapped=64 currency=JPY

[10:02:01.820] ▸ tool_call   brand_template_reader
               input         brand-template.pptx@v1
[10:02:02.400] ✓ tool_result layouts=6 fonts=2 colors=8

[10:02:02.520] ⚠ approval.required
               capability    web.read
               hosts         www.japan.travel www.mlit.go.jp www.anzen.mofa.go.jp
               next          Approval ▸

Approval ▸
  ○ Allow once
  ○ Deny
  ○ Details
  Enter submit · no default selected

[10:02:15.000] ▸ approval.selection  Allow once
[10:02:15.000] ✓ approval.allowed once
[10:02:15.120] ▸ tool_call   web_search queries=4
[10:02:19.800] ▸ tool_call   url_fetcher urls=7
[10:02:24.100] ✓ research    sources=7 current_as_of=2026-07-26

[10:02:25.000] ✓ agent.completed
               invocation    inv_001
               artifacts     material_package@v1 source_register@v1
               final         材料、预算、品牌和当前来源已准备完成。
```

Todo 更新：

```text
Todo
  ✓ 准备客户资料              25s
  ◉ 生成提案方案
  ○ 构建并审核 PPT
  ○ 确认并发布交付
```

### 16.5 方案 Agent 内部的大纲确认

```text
[10:02:25.080] ▸ agent.start
               step          生成提案方案
               agent         create_deck_proposal
               invocation    inv_002
               model         anthropic/claude-opus-4-6
               context       complete materialized Context

[10:02:39.200] ✓ artifact.created
               ref           artifact://outline@v1
               pages         12
[10:02:39.260] ⏸ tool_call   user_interaction mode=confirm
               artifact      artifact://outline@v1
               next          Confirm ▸
```

```text
┌─ Confirm ▸ 12 页提案大纲 · outline@v1 ──────────────────────────────┐
│  1 客户与提案主题        7 预算结构与口径                          │
│  2 需求摘要              8 酒店与餐饮建议                          │
│  3 6 天路线总览          9 团队活动与品牌体验                       │
│  4 东京阶段体验         10 当前交通和安全信息                      │
│  5 东京到京都交通       11 执行保障与风险预案                      │
│  6 京都阶段体验         12 下一步与确认事项                        │
│                                                                      │
│  ○ Accept this version                                             │
│  ○ Request changes                                                 │
│  ○ Cancel run                                                      │
│  Enter submit · no default selected                                │
└──────────────────────────────────────────────────────────────────────┘
```

用户反馈：

```text
Confirm ▸ Request changes
Input ▸ 第 7 页先给总额再给人均；第 10 页分成出发前、在途、现场三栏。

[10:03:10] ✓ interaction.feedback
            artifact      outline@v1
            round         1/2
[10:03:18] ✓ artifact.created outline@v2
[10:03:18] ⏸ user_interaction.confirm artifact=outline@v2 round=2/2

[10:03:25] ▸ interaction.selection Accept this version
[10:03:26] ✓ artifact.confirmed outline@v2
```

方案 Agent 随后生成完整规格：

```text
[10:03:58] ✓ agent.completed
            invocation    inv_002
            artifacts     outline@v2 slide_spec@v1 citation_map@v1 visual_rules@v1
            final         已根据用户确认大纲生成完整页面规格。
```

### 16.6 批量构建、Hook 与审核

```text
[10:03:58.080] ▸ agent.start
               step          构建并审核 PPT
               agent         build_and_review_deck
               invocation    inv_003
               model         openai/gpt-5

[10:04:05.000] ▸ tool_call   render_deck
               specs         slide_spec@v1 count=12
               template      brand-template.pptx@v1
               output_name   tokyo-kyoto-proposal.pptx

[10:04:05.020] ▸ hook.PreToolUse
               command       validate_input.py
               tool_use_id   tool_014
[10:04:05.240] ✓ hook.result page_count=12 template=fixed citations=complete

[10:04:05.260] ▸ tool.execute render_deck batch=12
[10:04:22.900] ✓ tool.result
               status        success
               pages         12/12
               candidate     artifact://deck_candidate@v1

[10:04:22.920] ▸ hook.PostToolUse hooks=3 sync=2 async=1
[10:04:23.760] ✓ hook.result
               editable      true
               page_count    12
               layout        pass
[10:04:23.780] … hook.async   audit metrics queued; Trace only

[10:04:24.000] ▸ tool_call   ppt_preview
[10:04:31.500] ✓ tool.result previews=12
[10:04:43.000] ✓ agent.completed
               invocation    inv_003
               artifacts     deck_candidate@v1 review_report@v1 preview_set@v1
               final         12 页候选 PPTX 已构建，布局、引用和预算检查完成。
```

Hook 通过只说明 Tool 生命周期检查通过，最终 Agent 仍要完成自己的语义 DoD。

### 16.7 最终验收与发布

```text
[10:04:43.080] ▸ agent.start
               step          确认并发布交付
               agent         deliver_deck
               invocation    inv_004
               model         openai/gpt-5-mini
[10:04:44.200] ✓ delivery.package
               pptx          artifact://deck_candidate@v1
               sources       artifact://source_register@v1
               review        artifact://review_report@v1
[10:04:44.260] ⏸ tool_call   user_interaction mode=confirm
               artifact      artifact://deck_candidate@v1
               next          Confirm ▸
```

```text
┌─ Confirm ▸ 最终交付 · deck_candidate@v1 ────────────────────────────┐
│ Preview       12 pages · editable · layout passed                   │
│ Budget        total and per-person values traced to Excel           │
│ Sources       7 current Web sources + 3 input files                 │
│ Review        narrative / brand / citations / file checks passed    │
│                                                                      │
│  ○ Accept and publish                                               │
│  ○ Request changes                                                  │
│  ○ Cancel run                                                       │
│  Enter submit · no default selected                                │
└──────────────────────────────────────────────────────────────────────┘
```

用户接受后：

```text
[10:05:04] ▸ interaction.selection decision=accept_and_publish
[10:05:05] ✓ interaction.confirmed artifact=deck_candidate@v1
[10:05:05] ⚠ approval.required capability=content.publish
[10:05:05] ⏸ Approval ▸
            action       update workspace delivery aliases
            target       workspace/output/{final.pptx,sources.json,review.md}
            payload      deck_candidate@v1 source_register@v1 review_report@v1
            choices      Allow once / Deny / Details
            state        no default selected
[10:05:11] ▸ approval.selection Allow once
[10:05:12] ✓ approval.allowed once
[10:05:12] ✓ alias.updated
            workspace/output/final.pptx -> artifact://deck_candidate@v1
[10:05:12] ✓ alias.updated
            workspace/output/sources.json -> artifact://source_register@v1
[10:05:12] ✓ alias.updated
            workspace/output/review.md -> artifact://review_report@v1
[10:05:12] ✓ agent.completed invocation=inv_004 final="delivery accepted and published"
[10:05:12] ✓ run.completed
            plan          plan_rev_002
            output        workspace/output/final.pptx
```

## 17. 自动协作：运行中提示词修改

Plan 已确认后，用户仍可输入普通提示词，但界面不重新强制展开完整 Plan。

本节是从 16.3 的 `plan_rev_002` 确认点分出的独立演示分支，不与 16.4 至 16.7 的成功时间线同时发生。

假设方案 Agent 正在生成页面规格，用户说：

```text
run:sess_023 ▸ 第 9 页取消晚宴活动，改成客户联合工作坊，并把节省的预算留作机动金。
```

主 Agent 判断当前 Agent 可以在模型回合边界取消：

```text
[10:03:34] ✓ prompt.appended
            requested     change slide 9 scope
[10:03:34] ▸ cancellation.assessed
            current       create_deck_proposal inv_002
            tool_active   false
            decision      cancel_at_model_boundary
[10:03:35] ✓ agent.cancelled_safely
            preserved     outline@v2 confirmed
            discarded     uncommitted model response
[10:03:35] ✓ agent.cancelled
            status        cancelled
            reason        superseded by explicit user revision
[10:03:35] ✓ plan.revised
            revision      plan_rev_003
            source        explicit user request
            replacement   s02_proposal_retry@plan_rev_003
            supersedes    s02_proposal_retry replaces cancelled s02_proposal@plan_rev_002
            outputs       selectors revalidated
            plan_panel    remains collapsed
```

```text
Todo diff ▸ applied from user request
  ~ 生成提案方案
    target       第 9 页改为客户联合工作坊
    budget       节省金额转入机动金
    restart      create_deck_proposal new invocation

Todo
  ✓ 准备客户资料
  ◉ 生成提案方案             restarted · inv_005
  ○ 构建并审核 PPT
  ○ 确认并发布交付
```

如果当前 Agent 正在执行不可中断的批量渲染 Tool，主 Agent 必须等待 Tool 返回并登记逐页结果，然后才能取消 Agent 和修改后续 Todo。

## 18. 自动协作：部分页面失败后的重编

本节同样从 `plan_rev_002` 分出另一条独立演示分支，用于说明模型主动建议恢复；它不承接第 17 节的用户主动修改分支。

### 18.1 Tool 返回部分成功

假设 `render_deck` 第一次调用中第 7 页和第 10 页失败：

```text
[10:14:05] ▸ tool.execute render_deck batch=12 tool_use_id=tool_031
[10:14:23] ⚠ tool.result
            status        partial
            success       10
            failed        slide_07 slide_10
            temporary     10 successful page Artifacts, each with an immutable version
            candidate     null
[10:14:23] ▸ hook.PostToolUse
[10:14:23] ✓ hook.result
            additional_context
              slide_07: budget chart labels overflow
              slide_10: safety source card exceeds content region
```

这里触发 `PostToolUse`，因为 Tool 正常返回了结构化 `partial`。只有 Tool 抛错、中断或无法形成 contract 响应时才触发 `PostToolUseFailure`。

构建 Agent 在自己的内部循环中修改规格并再次调用同一个 Tool。每次调用都会获得新的 `tool_use_id` 并重新触发完整 Hook 生命周期：

```text
[10:14:38] ▸ tool_call render_deck attempt=2 tool_use_id=tool_032
[10:14:54] ⚠ tool.result status=partial failed=slide_10
[10:15:01] ✗ agent.failed
            invocation    inv_003
            reason        max_turns reached with DoD still unmet
            detail        slide_10 still fails the layout check after the final allowed repair attempt
            fix           inspect render_diagnostics@v2, then confirm a Todo Revision using a registered recovery Agent
            retained      render_diagnostics@v2
                          recovery_page_set@v2 (11 pages + source specs)
            final         第 10 页仍无法满足布局要求，已保留诊断和 11 页临时结果。
```

当前自动 Plan 停止，交付 Agent 不执行：

```text
Todo
  ✓ 准备客户资料
  ✓ 生成提案方案
  ✗ 构建并审核 PPT           failed · diagnostics available
  ○ 确认并发布交付           not started
```

### 18.2 主 Agent 提出 Revision

主 Agent 读取失败 invocation、临时页面和诊断，从注册 Workflow 引用过的 Agent 中选择 `optimize_target_slides`：

```text
[10:15:02] ▸ recovery.assessed
            failed_agent  build_and_review_deck
            diagnostics   slide_10 layout overflow
            candidate     optimize_target_slides
[10:15:02] ✓ recovery.context.checked
            agent         optimize_target_slides
            source        recovery diagnostics + temporary artifacts
            available     recovery_page_set render_diagnostics target_slide_ids
            missing       none known
[10:15:02] ⏸ todo.revision.proposed
            source        main Agent recommendation
            next          Todo diff ▸
```

```text
┌─ Todo diff ▸ proposed recovery · plan_rev_003 ───────────────────────┐
│ Frozen history                                                       │
│  ✓ 准备客户资料                                                     │
│  ✓ 生成提案方案                                                     │
│  ✗ 构建并审核 PPT · inv_003                                         │
│                                                                      │
│ Proposed suffix                                                      │
│  + 修复失败页面                                                     │
│    Agent: optimize_target_slides                                    │
│    Input: source=recovery + slide_10 + recovery_page_set@v2          │
│           + render_diagnostics@v2                                   │
│                                                                      │
│  + 重新构建并审核                                                   │
│    Agent: build_and_review_deck                                     │
│                                                                      │
│  + 确认并发布交付                                                   │
│    Agent: deliver_deck                                              │
│                                                                      │
│  ○ Confirm revision                                                 │
│  ○ Keep run stopped                                                 │
│  Enter submit · no default selected                                │
└──────────────────────────────────────────────────────────────────────┘
```

这是主 Agent 主动建议，因此必须等待确认。用户确认后才生成新的执行 Revision：

```text
[10:15:24] ▸ revision.selection Confirm revision
[10:15:25] ✓ todo.revision.confirmed
            revision      plan_rev_003
            frozen        previous results and artifacts
            supersedes    s05_rebuild@plan_rev_003 replaces s03_build_review@plan_rev_002
            outputs       rebound to active delivery/review steps
            next          optimize_target_slides

Todo
  ✓ 准备客户资料
  ✓ 生成提案方案
  ✗ 构建并审核 PPT           historical failure
  ◉ 修复失败页面
  ○ 重新构建并审核
  ○ 确认并发布交付
```

修复 Agent 只修改失败页规格；重新构建 Agent 读取完整累积 Context，对 12 页执行完整批量构建和审核。旧临时页、失败诊断和候选版本都不会被覆盖。

确认 Revision 后，Waterfall 继续显示恢复后缀，而不是停在差异卡：

```text
[10:15:25] ▸ agent.start optimize_target_slides invocation=inv_005
[10:15:31] ✓ recovery.input
            page_set      artifact://recovery_page_set@v2
            diagnostics   artifact://render_diagnostics@v2
            target        slide_10
[10:15:52] ✓ agent.completed
            artifacts     target_spec_slide_10@v2
            final         已针对第 10 页溢出诊断产生修正规格。

[10:15:52] ▸ agent.start build_and_review_deck invocation=inv_006
[10:15:58] ▸ tool_call render_deck batch=12 attempt=1
[10:16:16] ✓ tool.result status=success candidate=artifact://deck_candidate@v2
[10:16:28] ✓ agent.completed artifacts=deck_candidate@v2 review_report@v2
            final         新候选文件已通过全量布局和审核。

[10:16:28] ▸ agent.start deliver_deck invocation=inv_007
[10:16:29] ⏸ user_interaction.confirm artifact=deck_candidate@v2
Confirm ▸
  ○ Accept and publish
  ○ Request changes
  ○ Cancel run
  Enter submit · no default selected
[10:16:44] ▸ interaction.selection decision=accept_and_publish
[10:16:45] ⚠ approval.required capability=content.publish target=workspace/output/final.pptx
[10:16:45] ⏸ Approval ▸ choices=Allow once/Deny/Details state=no_default_selected
[10:16:51] ▸ approval.selection Allow once
[10:16:52] ✓ alias.updated workspace/output/final.pptx -> artifact://deck_candidate@v2
[10:16:52] ✓ agent.completed invocation=inv_007 final="delivery accepted and published"
```

```text
┌─ Run ▸ Todo + Waterfall · completed ─────────────────────────────────┐
│ Plan ▸ plan_rev_003 · confirmed · active · Enter expand read-only  │
├─ Todo ─────────────────────────┬─ Waterfall · 确认并发布交付 ────────┤
│ ✓ 准备客户资料                │ ✓ confirmation deck_candidate@v2   │
│ ✓ 生成提案方案                │ ✓ explicit publish approval        │
│ ✗ 构建并审核 PPT · historical │ ✓ aliases updated                  │
│ ✓ 修复失败页面                │ ✓ required outputs resolved        │
│ ✓ 重新构建并审核              │ ✓ automatic budget within limit    │
│ ✓ 确认并发布交付              │ ✓ run.completed                    │
└───────────────────────────────┴──────────────────────────────────────┘
[10:16:52] ✓ run.completed
            active_plan    plan_rev_003
            superseded     inv_003 preserved as historical failure
            output         workspace/output/final.pptx
```

## 19. 专项处理：优化第 4 页

### 19.1 选择专项 Workflow

```text
travel-ppt-agent ▸ /run
Session picker ▸ New session
Workspace picker ▸ ws_031 versioned

Mode picker ▸
  Run mode
    ○ 自动协作
    ● 专项处理
  Enter continue

Workflow picker ▸
  ○ 旅游提案资料准备          material_prepare
  ○ 完整旅游客户提案          deck_production
  ● 优化指定 PPT 页面         single_slide_optimize
  Enter review · Esc cancel
```

```text
┌─ Workflow ▸ 优化指定 PPT 页面 · read-only ──────────────────────────┐
│ ID / version   single_slide_optimize@1.0.0                          │
│ Budget         100000 tokens / 8.0 · shared by the whole chain      │
│ Input boundary immutable baseline PPTX, target slide IDs, goal      │
│                                                                      │
│ 1. 优化指定页面       optimize_target_slides                       │
│ 2. 重建并审核 PPT     build_and_review_deck                         │
│ 3. 确认并发布交付     deliver_deck                                  │
│                                                                      │
│  ○ Start specialized run     ○ Back                                 │
│  Enter submit · no default selected                                 │
└──────────────────────────────────────────────────────────────────────┘
```

```text
[11:00:11] ▸ workflow.review.selection Start specialized run
[11:00:12] ✓ session.started
            session       sess_031
            workspace     ws_031 versioned
            run_mode      specialized
            plan_control  none
            mode_source   run setup
            approval_mode confirm
            capability    advanced
            workflow      single_slide_optimize@1.0.0
            plan          none

Topbar: travel-ppt-agent · sess_031 · ws_031:v · mode:specialized · plan:none · approval:confirm · capability:advanced

run:sess_031 ▸ 优化第 4 页，减少文字，突出东京团队体验，保持其它页面不变。
```

### 19.2 按需收集启动信息

专项模式不自动展示 Plan。引擎先创建 Workflow Invocation 并显示固定 Todo；第一个执行 Agent 读取自身 `requirements.md`，发现缺少基准 Artifact 版本后选择调用通用交互 Tool：

```text
[11:00:19] ✓ prompt.accepted
            run_mode      specialized
            plan_control  none
            mode_source   run setup
            topbar        mode:specialized · plan:none · approval:confirm · capability:advanced
[11:00:20] ✓ workflow.selected single_slide_optimize@1.0.0
[11:00:20] ✓ workflow.started
            invocation    wf_inv_031
            budget        100000 tokens / 8.0
            todo          3 fixed steps
[11:00:20] ▸ agent.start optimize_target_slides invocation=inv_031
[11:00:20] ✓ requirements.assessed
            agent         optimize_target_slides
            source        user prompt + optimize_target_slides requirements.md
            understood    target=slide_04 goal=减少文字并突出东京团队体验
            preserve      all non-target slides
            missing       baseline PPTX version
[11:00:20] ⏸ tool_call user_interaction mode=form
            source        agents/optimize_target_slides/prompts/requirements.md
            question      请选择作为本次优化基准的 PPTX 具体版本
            round         1/2
            next          Form ▸
```

```text
┌─ Form ▸ 优化指定 PPT 页面 ──────────────────────────────────────────┐
│ 基准 PPTX       artifact://deck_candidate@v3                        │
│                                                                      │
│ Extracted from prompt · read-only                                   │
│  目标页          slide_04                                           │
│  优化目标        减少文字，突出东京团队体验                          │
│  保持其它页      true                                               │
│                                                                      │
│ Submit    Cancel                                                     │
└──────────────────────────────────────────────────────────────────────┘
```

提交后，回答追加到当前 Agent Context，固定 Todo 从暂停处继续：

```text
[11:00:42] ✓ interaction.answer.accepted
            artifact      artifact://deck_candidate@v3
            target        current Agent invocation only
[11:00:42] ▸ agent.resume optimize_target_slides invocation=inv_031

┌─ Run ▸ Todo + Waterfall · fixed Workflow · no Plan ─────────────────┐
├─ Todo ───────────────────────┬─ Waterfall · 优化指定页面 ───────────┤
│ ◉ 优化指定页面              │ ◉ agent.start                        │
│ ○ 重建并审核 PPT            │   optimize_target_slides · inv_031   │
│ ○ 确认并发布交付            │ ○ model turn                         │
│                              │ ○ Tool calls                         │
│                              │ ○ Final response                     │
├──────────────────────────────┴───────────────────────────────────────┤
│ Workflow source is read-only · ↑↓ select Todo · Enter expand event  │
└──────────────────────────────────────────────────────────────────────┘
```

### 19.3 固定执行

```text
[11:00:42] ▸ agent.resume optimize_target_slides invocation=inv_031
[11:00:43] ▸ tool_call extract_slide_context
            baseline      artifact://deck_candidate@v3
            targets       slide_04
[11:00:46] ✓ tool.result
            baseline_set  12 pages
            target        slide_04
            dependencies  8 artifacts
[11:01:12] ✓ agent.completed
            artifacts     target_spec_slide_04@v1
            final         第 4 页规格已优化，其它页面保持不变。

[11:01:12] ▸ agent.start build_and_review_deck invocation=inv_032
[11:01:18] ▸ tool_call render_deck
            specs         complete page set with slide_04 replacement
[11:01:34] ✓ tool.result status=success candidate=deck_candidate@v4
[11:01:45] ✓ agent.completed artifacts=deck_candidate@v4 review_report@v4
            final         已用新第 4 页重建完整 PPTX 并通过审核。

[11:01:45] ▸ agent.start deliver_deck invocation=inv_033
[11:01:46] ⏸ user_interaction.confirm artifact=deck_candidate@v4
Confirm ▸
  ○ Accept and publish
  ○ Request changes
  ○ Cancel run
  Enter submit · no default selected
[11:01:54] ▸ interaction.selection decision=accept_and_publish
[11:01:55] ⏸ Approval ▸ action=update_alias target=workspace/output/final.pptx state=no_default_selected
[11:01:59] ▸ approval.selection Allow once
[11:02:00] ✓ agent.completed published=artifact://deck_candidate@v4
            final         用户已接受候选版本，正式别名已更新。
[11:02:00] ✓ workflow.completed single_slide_optimize@1.0.0
            summary       slide_04 optimized, full deck rebuilt and accepted
            artifacts     deck_candidate@v4 review_report@v4
            handoff       main Agent for subsequent turns

Todo · fixed Workflow · completed
  ✓ 优化指定页面
  ✓ 重建并审核 PPT
  ✓ 确认并发布交付
Waterfall ▸ workflow.completed · output=workspace/output/final.pptx
```

### 19.4 首轮锁定与第二轮主 Agent 接管

下面是一个发生在 `single_slide_optimize` 尚未完成时的独立分支。用户说“顺便新增一页费用说明”时，系统不能把这个要求塞进正在执行的固定链：

```text
run:sess_031 ▸ 顺便新增一页费用说明，放到最后。
[11:01:02] ✗ scope_change.blocked
            scope         active Workflow Invocation
            workflow      single_slide_optimize@1.0.0
            reason        fixed workflow does not change page count or step order
            detail        the new page request is outside the frozen input and steps of the active invocation
            fix           continue or stop this invocation, or queue the request for the main Agent after completion
            options       continue current invocation / stop / queue for main Agent
```

如果任一 Agent 失败，专项 Invocation 立即结束。它不会自动添加修复 Agent，也不会生成 Plan Revision。

但 Workflow 已经完成后，锁定随 Invocation 结束。同一 Session 的第二轮普通文本由主 Agent 处理：

```text
run:sess_031 ▸ 再增加一页费用说明，并告诉我需要哪些补充数据。
[11:02:18] ✓ prompt.accepted
            turn          2
            handler       main_agent
            context       workflow summary + deck_candidate@v4 + review_report@v4
            next          main Agent decides whether to answer, enter automatic planning, or start another Workflow
```

这个提示不会重放 `single_slide_optimize`，也不会让 `deliver_deck` 继续充当会话 Agent。

## 20. 关键运行规则

| 问题 | 当前规则 |
| --- | --- |
| 自动模式能用哪些 Agent | 只使用至少被一个已注册 Workflow 引用的 Agent |
| 自动模式能否修改 Agent | 不能；只能修改本次调用顺序和是否调用 |
| 专项是否有 Plan | 没有，只显示固定 Todo 与 Waterfall |
| Agent 能否调用 Agent | 不能 |
| Agent 能否调用 Workflow | 不能 |
| Workflow 能否引用 Workflow | 不能 |
| Step 能写什么 | 只写用户可见 `name` 和 `agent_ref` |
| Agent 间传什么 | 原始入参、前序最终响应摘要、可供下游使用的 Tool 结果和 Artifact 引用 |
| Agent 资源是否传递 | Prompt、Skill、Tool、Knowledge、模型和 Policy 均不传递 |
| 需求如何收集 | 自动协作由主 Agent 语义合并 Markdown Requirements 并尽量一次询问；专项中执行 Agent 按需调用交互 Tool |
| 需求补问上限 | 项目默认最多 2 轮，平台硬上限 3 |
| 大纲如何确认 | 方案 Agent 内部调用版本绑定的 `confirm` 模式 |
| Agent 如何返回 | 返回普通最终 assistant 消息；状态、用量、Tool/Hook、Artifact 和错误由平台记录 |
| Tool 失败谁重试 | 当前 Agent 决定；Hook 不自动重试 |
| Tool 部分成功 | Agent 内部继续；无法满足 DoD 时返回自然语言失败说明，平台记录 `failed` |
| 失败文件是否保留 | 以 temporary Artifact 和失败 invocation 保存 |
| Artifact 是否覆盖 | 不覆盖，每次产生新具体版本 |
| 正式别名何时更新 | 交付 Agent 获得用户接受并通过发布 Approval 后 |
| 自动运行中修改 | 主 Agent 在安全边界处理，生成不可变 Plan Revision |
| 自动 Plan 如何验收输出 | active Revision 必须解析用户确认的必要 Artifact 或稳定运行输出，不复用已偏离的源 Workflow 输出 |
| 历史失败如何恢复 | 新 active Step 显式替代失败 Step；历史 Invocation Record 不变，但不再计入 active Revision 完成状态 |
| 重复 Agent 如何定位结果 | 引擎用每个 Step 的稳定 `step_instance_id` 定位，不使用 Agent 级 `latest` |
| 专项运行中修改 | 正在执行的 Workflow Invocation 不允许改变范围和步骤；完成后第二轮由主 Agent 接管 |

## 21. 一句话总结

> 开发者用职责隔离的 Agent 定义专业能力，用固定 Workflow 定义标准串联顺序；自动协作由主 Agent 基于已注册 Agent 生成和修订本次 Plan，专项处理直接执行固定 Workflow，而 Context、Agent DoD、Tool Hook、不可变 Artifact 和用户交互 Tool 共同保证整条链可控、可查和可恢复。
