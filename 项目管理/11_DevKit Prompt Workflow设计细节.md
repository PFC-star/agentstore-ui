# DevKit Prompt Workflow 设计细节

文档版本：v0.2  
日期：2026-07-02  
状态：设计细节  
适用对象：DevKit 产品交互设计、Agent Package 规范、Agent Core 运行器、开发者中心审核链路  

> 本文是 `devkit产品交互设计.md` 与 `devkit产品设计文档总纲V2.md` 的补充设计，不替代现有交互规范。具体终端 REPL、状态条、Waterfall、approval、workspace、submit 等交互仍以 `devkit产品交互设计.md` 为准；Prompt/Tool/Skill/Permission/TDC/Trace 语义仍以总纲 V2 与 PRD2 为准。

---

## 1. 文档定位

### 1.1 要解决的问题

现有 DevKit 已支持 Prompt、Skill、Tool、Knowledge、MCP、权限、TDC、`plan_control`、Trace 和测试提交链路。但垂类 Agent 真正运行时会遇到一个更核心的矛盾：

```text
纯大模型动态规划很灵活，但流程质量不稳定；
传统工作流编排很稳定，但过于死板，难以适配用户的个性化任务。
```

如果完全依赖大模型根据开发者 prompt、skill、tool 和用户输入即时生成任务流程，它确实可以临场发挥，但常见问题是：

- 阶段拆分不稳定，同类任务每次跑出的步骤不同。
- 阶段质量不可控，关键校验、资料补齐、权限确认、产物收口容易遗漏。
- 中间状态没有清晰契约，后续阶段经常继承错误、丢失事实或重复工作。
- 工具选择和切换理由难以复现，Trace 只能解释“发生了什么”，很难解释“为什么应该这样发生”。
- 对垂类 Agent 来说，开发者沉淀的专业工作方法没有被稳定复用，最终效果仍然像临场 prompt。

如果采用传统工作流编排，问题则相反：

- 流程固定，用户稍微改变目标、输入材料、深度要求或输出格式，就需要改图。
- 分支和异常处理容易越写越复杂，开发者维护成本高。
- 个性化任务很难自然插入，例如“先只做资料收集”“跳过调研直接写初稿”“从第三阶段继续”。
- 工作流节点像自动化脚本，缺少 prompt 对语义目标、质量标准和上下文解释的表达力。

因此 Prompt Workflow 要解决的不是“再加一个流程层”，而是建立一种介于两者之间的机制：

```text
用 prompt 描述阶段目标、判断标准和可变策略；
用 workflow 约束阶段边界、控制流、切换点、权限和质量检查。
```

Prompt Workflow 用于解决以下问题：

- 让开发者把垂类任务经验沉淀为可复用的阶段图，而不是每次让模型临时规划。
- 让每个阶段仍保留 prompt 的语义弹性，可以根据用户任务个性化调整执行方式。
- 让用户可以通过对话修改 workflow plan，而不是被固定流程绑死。
- 让 Agent Core 能对阶段输入、输出、handoff、切换、权限、TDC 和 Trace 做治理。
- 让 workflow 切换既能理解自然语言意图，又能被结构化校验、测试和审计。

一句话定义：

```text
Prompt Workflow 是一种用 Prompt Profile 驱动阶段行为、用 Workflow Graph 约束控制流的垂类任务执行机制。
```

它不是独立编排产品，也不是可视化 low-code 工作流编辑器。它是一个工程化配置层，负责把开发者沉淀的垂类任务方法变成 Agent Core 可执行、用户可调整、可测试、可审计、可治理的阶段图。

### 1.2 与既有对象的关系

```text
Agent Package
  -> Prompt / Knowledge / Tool / Skill / MCP / Policy / TDC
  -> Prompt Workflow             # 新增：开发者定义的任务阶段图
  -> Workflow Plan Instance      # 某次 /run 对 workflow 的实例化
  -> Stage Plan                  # 某个 stage 执行前即时生成的微计划
  -> Trace / Artifact / Summary
```

| 对象 | 归属 | 作用 | 是否用户可见 |
|---|---|---|---|
| Prompt | 开发者配置 | Agent / stage 的指令内容 | 部分摘要可见 |
| Skill / Tool | 开发者配置 | 可调用能力 | 权限摘要可见 |
| Prompt Workflow | 开发者配置 | 定义阶段图、切换点、handoff、routing 规则 | 用户只看简化计划 |
| Workflow Plan Instance | 运行时生成 | 某次任务实际要走的 workflow/stage 图 | 是，简化展示 |
| Stage Plan | 运行时生成 | 单个 stage 内部如何执行 | 默认只读，开发调试可展开 |
| Trace | 运行时生成 | 记录真实执行、决策、权限、TDC | 开发者可展开 |

### 1.3 与 Apple Dynamic Profiles 的关系

Apple Foundation Models 中 `LanguageModelSession` 支持 dynamic profile、instructions、tools、transcript/history、structured output 和 usage/context 管理。Prompt Workflow 借鉴的是“按任务阶段切换 profile”的思想，但不照搬 Apple API。

DevKit 需要额外补齐：

- 双运行环境统一语义：Web 云端 + Desktop 本地。
- Agent / Session / Thread / Workspace / TDC 对齐。
- 权限治理、approval、Trace、审计、提交审核。
- 多 workflow 调度与切换。
- 面向最终用户的简化计划交互。

---

## 2. 设计原则

### 2.0 文档阅读顺序

本文按“先统一概念，再展开细节，最后用同一个例子串起来”的顺序组织：

```text
设计原则
  -> 贯穿示例
  -> 核心对象模型
  -> 文件结构
  -> 运行模式
  -> 用户交互
  -> Dispatcher / switch / handoff
  -> 控制流、权限、Trace、命令、测试
  -> 端到端开发者流程
```

贯穿示例统一使用“市场研究 Agent”：

- `market_research_quick`：快速扫描，适合 flexible/no-plan。
- `market_research_deep`：深度报告，适合 workflow/editable。
- `publish_github_issue`：发布到 GitHub Issue，涉及权限扩大。

后续 YAML、Waterfall、debug、测试和端到端示例都围绕这三个 workflow 展开，避免每一章使用不同案例导致概念割裂。

### 2.1 用户侧简单

最终用户不应看到：

- tool allowlist
- `effective_policy`
- model / reasoning 参数
- Stage Capsule 内部字段
- router evaluator 细节
- schema 路径
- switch DSL

用户只应看到：

- 会分几个阶段做。
- 每个阶段的目标是什么。
- 每个阶段会产出什么。
- 哪些阶段可能需要用户确认。
- 能否跳过、单独执行、从某阶段继续。
- 切换到另一个模式时会带来什么变化。

### 2.2 开发者侧可配置

开发者通过文件定义 workflow，而不是让 DevKit 自动替开发者设计 workflow。DevKit 只提供骨架、校验、预览、运行、测试、Trace 与提交预检。

这与现有 DevKit 原则一致：

```text
配置优先 + 手动编辑 + DevKit 只生成骨架和运行工具链
```

### 2.3 Agent Core 侧可治理

Agent Core 不能把 workflow 当作自由 prompt 拼接。它必须在每个关键点执行：

- 输入完整性检查与输出契约校验
- permission / auth / policy 合成
- workspace 边界校验
- TDC 检查
- stage capsule 写入
- switch precheck
- Trace 记录

### 2.4 Plan 分层

Prompt Workflow 引入后，计划分两层：

```text
Workflow Plan：run 级别，定义本次任务会走哪些 stage 和分支。
Stage Plan：stage 级别，定义当前 stage 内部如何执行。
```

运行模式以 `--mode flexible|guided|workflow` 为主；`plan_control` 仅作为旧参数兼容映射，不再作为 Prompt Workflow 的主概念。

### 2.5 切换必须可解释

workflow 切换不是简单换 prompt，而是一次受控状态迁移。

每次切换必须回答：

- 为什么切换？
- 谁触发？
- 从哪个 workflow/stage 切到哪个 workflow/stage？
- 传递了哪些 Stage Capsule、artifact 和用户决策？
- 丢弃了哪些上下文？
- 权限是否扩大？
- 是否需要用户确认？
- 是否进入 Trace？

---

## 3. 核心对象模型

### 3.1 Workflow 排列文件

Workflow 排列文件定义一个 workflow 内部有哪些 stage、默认入口、阶段顺序、decision point 和用户可见计划生成方式。跨 workflow 的初始选择与切换规则不写在单个 workflow 文件中，而写在 `workflows/workflow_switch.yaml`。

```yaml
id: market_research_deep
description: 从任务澄清、资料收集、综合分析到最终报告的完整研究流程。
entry: intake

plan:
  prompt: |
    根据用户目标和本 workflow 的 stage 列表，生成面向用户的阶段化执行计划。
    计划必须使用自然语言说明每个阶段要做什么、需要什么输入、会产出什么。
    不展示工具 allowlist、权限策略、模型参数或内部 evaluator。

stages:
  - id: intake
    file: stages/01_intake.yaml
  - id: research
    file: stages/02_research.yaml
  - id: synthesize
    file: stages/03_synthesize.yaml
  - id: report
    file: stages/04_report.yaml

flow:
  - stage: intake
    next: research

  - stage: research
    next_decision: research_quality_gate

  - decision: research_quality_gate
    on:
      pass: synthesize
      repair: research
      ask_user: intake

  - stage: synthesize
    next_decision: delivery_mode_gate

  - decision: delivery_mode_gate
    on:
      continue: report
      switch_workflow: workflow_switch
      ask_user: synthesize

  - stage: report
    next: end

decision_points:
  research_quality_gate:
    description: 判断资料是否足够进入综合分析。
    combine:
      strategy: model_with_code_guard
    evaluators:
      - id: source_quality
        type: code
        ref: evaluators/source_quality.py
      - id: research_sufficiency
        type: model
        prompt: |
          判断当前资料是否足以支撑用户目标。
          只能输出 pass、repair 或 ask_user。
      - id: user_clarify
        type: user
        when: model_outputs_ask_user
    outputs: [pass, repair, ask_user]
    routes:
      pass:
        next: synthesize
        handoff:
          id: analysis_ready
          to_stage: synthesize
          prompt: |
            为综合分析阶段准备交接摘要。
            只保留能够支撑分析的内容：用户目标、已确认事实、来源列表、证据缺口、需要避免的推断。
            不要复制原始搜索结果、无关链接、失败尝试和低可信临时判断。
          include:
            stage_summary: required
            artifacts: auto
            tool_results: summary
            user_decisions: true
            open_questions: true
          output_style:
            max_tokens: 1200
            format: markdown

      repair:
        next: research
        handoff:
          id: repair_focused
          to_stage: research
          prompt: |
            为资料修复阶段准备交接摘要。
            重点说明哪些结论缺证据、哪些来源质量不足、建议补充哪些资料。
            不要重复已经确认充分的事实。
          include:
            stage_summary: brief
            failed_checks: true
            artifacts: auto
            user_decisions: true
          output_style:
            max_tokens: 800
            format: markdown

      ask_user:
        next: intake
        handoff:
          id: clarification_focused
          to_stage: intake
          prompt: |
            为用户澄清阶段准备上下文。
            把当前无法继续的原因改写成 2-3 个清晰选项，并说明每个选项对后续执行的影响。
            不展示内部 evaluator、工具日志或模型推理细节。
          include:
            stage_summary: brief
            open_questions: true
            user_decisions: true
          output_style:
            max_tokens: 600
            format: choices

  delivery_mode_gate:
    description: 判断继续当前报告，还是切换到其他 workflow。
    evaluators:
      - id: delivery_intent
        type: model
        prompt: |
          判断用户是否要求继续当前报告、切换为发布流程，或需要澄清。
      - id: user_choice
        type: user
        when: model_outputs_ask_user
    outputs: [continue, switch_workflow, ask_user]
    routes:
      continue:
        next: report
        handoff:
          id: final_delivery
          to_stage: report
          prompt: |
            为最终报告阶段准备交接摘要。
            保留报告结构、关键结论、引用来源、风险提示和用户明确要求的输出格式。
          include:
            stage_summary: required
            artifacts: auto
            user_decisions: true
            open_questions: true
          output_style:
            max_tokens: 1200
            format: markdown

      switch_workflow:
        next: workflow_switch
        handoff:
          id: workflow_switch_context
          to_stage: null
          prompt: |
            为跨 workflow 切换准备交接摘要。
            保留用户原始目标、当前 workflow 已完成的阶段、可复用产物、不能复用的临时信息、切换原因和待确认事项。
            目标 workflow 尚未确定时，不要假设目标阶段需要的固定字段。
          include:
            stage_summary: required
            artifacts: auto
            user_decisions: true
            open_questions: true
            risk_notes: true
          output_style:
            max_tokens: 1200
            format: markdown

      ask_user:
        next: synthesize
        handoff:
          id: decision_summary
          to_stage: synthesize
          prompt: |
            为用户选择交付方向准备摘要。
            说明继续当前报告、切换为发布流程、先补资料三种方向分别会发生什么。
          include:
            stage_summary: brief
            user_decisions: true
            open_questions: true
          output_style:
            max_tokens: 600
            format: choices
```

| 字段 | 含义 |
|---|---|
| `id` | workflow 稳定 ID。 |
| `description` | workflow 的用途说明，用于开发者、审核、Dispatcher 摘要和用户计划生成。 |
| `entry` | 入口 stage。 |
| `plan.prompt` | 生成用户可见阶段计划的 prompt。 |
| `stages` | 当前 workflow 内 stage 文件列表。 |
| `flow` | stage 与 decision point 的排列关系。 |
| `decision_points` | 复杂判断点，支持 code / model / user evaluator，并在 `routes` 中定义下一步和对应 handoff。 |

`flow` 不直接承载复杂判断。复杂判断由 `decision_points` 完成，`flow` 只声明不同 decision 结果流向哪个 stage、是否结束、是否进入 workflow switch。

decision point 的 handoff 应写在 workflow 排列文件中，因为它依赖“从哪个 decision 结果走向哪个目标”。Stage Profile 只定义 stage 自己的默认 handoff，不承载所有分支场景。

### 3.2 Stage Profile

Stage Profile 是阶段能力的最小配置单元。stage prompt 直接写在 stage YAML 中。

```yaml
id: research
description: 收集并整理与用户目标相关的资料、证据和来源。

prompt: |
  你负责资料收集阶段。
  目标是为后续分析准备可靠材料。
  优先使用用户上传材料，其次使用允许的知识库和工具。
  输出时说明：资料是否足够、缺口在哪里、建议下一步是什么。

allowed:
  tools:
    - web_search
    - web_read
  skills:
    - source_extractor
    - citation_checker
  knowledge:
    - market_research_basics
    - workspace_input

input:
  required: false
  description: |
    输入可能来自用户任务、上一个 stage 的 capsule、workspace 文件或空输入。

output:
  required: false
  description: |
    输出可以是资料摘要、来源引用、artifact 或是否需要补充资料的判断。

handoff:
  default:
    id: research_default_summary
    to_stage: null
    prompt: |
      为后续未知阶段准备通用交接摘要。
      保留用户目标、本阶段完成内容、关键事实、来源引用、明显缺口、用户已经做出的选择。
      不要输出完整工具日志、临时搜索噪声、未验证推断和与后续任务无关的细节。
    include:
      stage_summary: required
      artifacts: auto
      tool_results: summary
      user_decisions: true
      open_questions: true
      failed_checks: false
      risk_notes: optional
    output_style:
      max_tokens: 1000
      format: markdown
```

| 字段 | 用户是否可见 | 说明 |
|---|---:|---|
| `description` | 是 | 用户计划和审核摘要可使用。 |
| `prompt` | 否 | 阶段局部 prompt，直接内联在 stage YAML。 |
| `allowed.tools` | 摘要可见 | 阶段可使用的工具集合，最终仍由 `effective_policy` 决定。 |
| `allowed.skills` | 摘要可见 | 阶段可使用的 skill 集合。 |
| `allowed.knowledge` | 摘要可见 | 阶段可检索的知识范围。 |
| `input` / `output` | 否 | 描述性契约，可选，不要求每个 stage 都有严格 schema。 |
| `handoff.default` | 否 | 默认交接策略。只有 workflow route、decision point 或 workflow switch 未定义目标 handoff 时才使用。 |

`handoff.default` 参数说明：

| 参数 | 含义 | 可行性说明 |
|---|---|---|
| `id` | handoff strategy 的稳定 ID。 | 只用于 Trace、调试和引用，不暴露给最终用户。 |
| `to_stage` | 目标 stage。 | 默认策略不知道目标时填 `null`；明确目标的 handoff 应写在 workflow `routes` 中。 |
| `prompt` | 生成 Stage Capsule 的交接 prompt。 | 由 Agent Core 在 stage 完成后调用模型生成摘要，不要求开发者手写业务字段。 |
| `include.stage_summary` | 是否必须包含阶段摘要。 | 可设 `required` / `brief` / `false`，用于控制摘要颗粒度。 |
| `include.artifacts` | 是否带 artifact 引用。 | `auto` 表示运行时收集本 stage 产物引用；没有产物时为空。 |
| `include.tool_results` | 是否总结工具结果。 | 只能取 `summary` / `none`，避免把原始工具输出全部传给后续阶段。 |
| `include.user_decisions` | 是否保留用户选择。 | 适合输出格式、范围取舍、确认项等对后续有影响的信息。 |
| `include.open_questions` | 是否保留未解决问题。 | 用于后续 stage 决定是否继续、修复或询问用户。 |
| `include.failed_checks` | 是否保留失败检查。 | 默认 `false`，repair 类 handoff 才打开。 |
| `include.risk_notes` | 是否保留风险提示。 | `optional` 表示有风险才写，没有则为空。 |
| `output_style.max_tokens` | 交接摘要长度上限。 | 防止 Stage Capsule 膨胀，不作为强语义字段。 |
| `output_style.format` | 输出形态。 | 建议 `markdown` / `json` / `choices`，实际由 Agent Core 校验格式。 |

### 3.3 Workflow Plan Instance

Workflow Plan Instance 是某次 `/run` 对 workflow 的实例化。它必须包含面向用户的阶段化文字计划，而不是只保存一份 YAML 聚合结果。

```yaml
run_id: run_042
workflow_id: market_research_deep
run_mode: editable_workflow_plan
display_plan:
  title: 深度市场研究报告
  intro: 本次任务将按照可编辑 workflow 编排执行，阶段之间会保留必要交接摘要。
  stages:
    - number: 1
      id: intake
      title: 明确研究目标和输入材料
      body: 确认分析对象、输出格式、深度要求和已有资料。
      expected_output: 已确认的研究范围和输出要求。
      status: pending
    - number: 2
      id: research
      title: 收集资料与证据
      body: 读取你上传的材料，并补充公开来源，整理可引用证据。
      expected_output: 资料摘要、来源列表和证据缺口。
      status: pending
    - number: 3
      id: synthesize
      title: 综合分析
      body: 对竞品定位、能力差异、价格和风险进行归纳。
      expected_output: 分析结论、风险和机会点。
      status: pending
    - number: 4
      id: report
      title: 生成最终报告
      body: 输出一份带引用和结论摘要的 Markdown 报告。
      expected_output: workspace/output/market-report.md
      status: pending

execution_graph:
  - id: intake
    next: research
  - id: research
    next_decision: research_quality_gate
  - id: synthesize
    next_decision: delivery_mode_gate
  - id: report
confirm_points:
  - before_external_publish
  - before_final_report
patches: []
status: waiting_for_approval
```

`display_plan.stages` 是用户看到的计划，也是运行态 stage 状态的主记录；`execution_graph` 只保存必要的执行关系，不再另起一套独立的 stage 列表，避免用户计划和运行计划分裂。

Workflow Plan Instance 落盘到：

```text
.trismind/runs/<run_id>/workflow_plan.yaml
```

如果进入开发者调试模式，Stage Plan 可以继续落盘为：

```text
.trismind/runs/<run_id>/stage_plans/<stage_id>.yaml
```

### 3.4 Stage Capsule

Stage 执行完成后生成 Stage Capsule。Stage Capsule 是运行时交接材料，不要求开发者预先声明业务字段，也不要求每个 stage 都产生固定中间文件。

```yaml
stage_capsule:
  run_id: run_042
  workflow_id: market_research_deep
  stage_id: research
  to_stage: synthesize
  handoff_strategy: research_summary
  summary: 本阶段完成了资料收集，整理了公开来源，覆盖官网、价格页和官方文档。
  artifacts:
    - id: source_notes
      path: workspace/output/source_notes_20260701_102400.md
      media_type: text/markdown
  retained:
    user_decisions:
      - 本轮只纳入 Cursor、GitHub Copilot、Claude Code。
    open_questions:
      - 是否纳入国内竞品？
    risk_notes:
      - 价格信息可能随时间变化，最终输出前需要二次校验。
  omitted:
    - raw_search_pages
    - duplicate_sources
  checks:
    - id: source_quality
      result: pass
      note: 覆盖主要官方来源，但价格仍需最终输出前复核。
```

设计规则：

- 后续 stage 默认读取 Stage Capsule 和 artifact refs，不读取完整 transcript。
- Stage Capsule 由当前 stage 的 `handoff` 策略生成。
- `to_stage` 表示该 Capsule 面向哪个后续 stage；为空表示没有后续 stage，或当前仅生成默认 handoff。
- 同一个 stage 可以为不同 `to_stage` 或 workflow switch 生成不同 Stage Capsule。
- handoff strategy 不是静态字段导出，而是让 Agent Core 按策略 prompt 生成面向目标的摘要、保留项和省略项。
- `retained` 下的字段都是可选项，运行时没有就为空，不要求每个 stage 都产生用户决策、问题或风险。
- `checks` 记录可解释的 code/model/user gate 结果，不记录模型自报的通用可信度。
- Stage Capsule 可以为空摘要、仅 artifact、仅用户决策或完整摘要。
- artifact 使用 runtime 生成的 `artifact_id/path/media_type`，不要求固定文件名。
- 敏感信息按 Trace 脱敏规则处理。
- 当 stage 没有可交接内容时，Trace 记录 `stage_capsule_written empty=true`。

### 3.5 Transition Record

Workflow 切换时生成 Transition Record。它是审计、恢复和目标 workflow 初始化的记录，不承担业务字段搬运。

```yaml
transition_record:
  id: trans_007
  from_workflow: market_research_quick
  from_stage: synthesize
  to_workflow: market_research_deep
  to_stage: intake_from_scan
  reason: 用户要求正式深度报告。
  trigger:
    type: user_confirmed_switch
    source: dispatcher_suggestion
    user_message: "这个太浅了，按正式报告展开"
  handoff_strategy: workflow_switch_context
  context:
    stage_capsules:
      - .trismind/runs/run_042/stage_capsules/synthesize.yaml
    artifacts:
      - workspace/output/quick_scan.md
    user_message: "这个太浅了，按正式报告展开"
  precheck:
    input_ready: true
    permission_expansion: false
    approval_required: false
  user_choice:
    selected: market_research_deep
    alternatives:
      - continue_current_workflow
      - source_repair
  decision: approved
```

切换时的 handoff 必须可配置：

- 从 quick scan 切 deep report，需要保留用户目标、初步结论、证据缺口。
- 从 research 切 publish，需要保留最终产物、发布目标、外发风险。
- 从任意 workflow 切 repair，需要保留失败检查、缺失项和可复用 artifact。
- 从当前 workflow 继续下一 stage，可以使用更短的 stage-to-stage handoff。

handoff 选择规则用于回答“当前 stage 完成后，应该按哪个目标改写交接摘要”。规则按从具体到通用匹配：

```text
1. workflow route 指定了目标 stage 的 handoff
   例如 research_quality_gate.pass -> synthesize 使用 analysis_ready

2. workflow_switch.yaml 指定了跨 workflow handoff
   例如 quick_to_deep 使用 quick_to_deep_context

3. 目标 stage 声明了 recommended_handoff
   例如 publish.entry 推荐 publish_context

4. 源 stage 使用 handoff.default
   适用于不知道下一步或没有专用 handoff 的情况

5. Agent Core 使用 generic_summary fallback
   仅用于配置缺失的兜底，并在 Trace 中标记 fallback=true
```

如果目标 stage 或目标 workflow 对上下文有特殊偏好，必须通过 handoff strategy 表达，而不是要求上游 stage 永远导出同一套字段。handoff 的核心是“面向目标的上下文重写”：同一段运行历史切到分析阶段、修复阶段、发布阶段时，应生成不同摘要、不同风险提示和不同 artifact 优先级。

---

## 4. 文件结构

### 4.1 推荐目录结构

在现有 Agent Package 结构中新增 `workflows/`：

```text
my-agent/
├── agent.yaml
├── prompts/
│   └── system.md
├── workflows/
│   ├── workflow_switch.yaml
│   ├── market_research_deep/
│   │   ├── workflow.yaml
│   │   ├── evaluators/
│   │   │   └── source_quality.py
│   │   └── stages/
│   │       ├── 01_intake.yaml
│   │       ├── 02_research.yaml
│   │       ├── 03_synthesize.yaml
│   │       └── 04_report.yaml
│   ├── market_research_quick/
│   │   ├── workflow.yaml
│   │   └── stages/
│   └── publish_github_issue/
│       ├── workflow.yaml
│       └── stages/
├── schemas/
│   └── workflows/
│       ├── collect_sources.input.json
│       └── collect_sources.output.json
└── .trismind/
    └── runs/<run_id>/
        ├── effective_run_config.json
        ├── workflow_plan.yaml
        ├── stage_plans/              # 开发者高级调试时生成
        ├── stage_capsules/
        ├── transitions/
        └── trace.jsonl
```

### 4.2 `agent.yaml` 索引

`agent.yaml` 增加 `workflows:` 索引。

```yaml
name: market-research-agent
version: 0.1.0

prompts:
  system: prompts/system.md

skills:
  - research_planner
  - table_composer

tools:
  - web_search
  - web_read
  - knowledge_search

workflows:
  switch: workflows/workflow_switch.yaml
  default: market_research_quick
  items:
    - id: market_research_quick
      path: workflows/market_research_quick/workflow.yaml
    - id: market_research_deep
      path: workflows/market_research_deep/workflow.yaml
    - id: publish_github_issue
      path: workflows/publish_github_issue/workflow.yaml
```

规则：

- `workflows.default` 是未显式指定时的默认 workflow。
- `workflows.switch` 指向全局 workflow 选择与切换配置。
- `workflows.items[].id` 必须全局唯一。
- workflow 中引用的 tools/skills 不能超出 `agent.yaml` 已启用集合。
- 权限仍由 `.trismind/policy.yaml` 和合成出的 `effective_policy` 决定。

---

## 5. 三种运行模式

### 5.1 模式定义

Prompt Workflow 不再把 `none / locked / editable` 简单理解为“有没有计划、能不能改计划”。更准确的产品语义是三种运行模式：

| 模式 | 对应参数 | 核心语义 | 是否固定按 workflow 图执行 | 是否展示整体计划 | 用户是否可改 |
|---|---|---|---:|---:|---:|
| Flexible No-Plan | `--mode flexible` 或兼容 `--plan none` | 把 workflow 的 stage profile 当作垂类能力包使用，由 Agent Core 按当前任务动态选择阶段能力。 | 否 | 否 | 可继续对话、可单步运行 stage |
| Flexible With Plan | `--mode guided` 或兼容 `--plan locked` | 先展示阶段计划，用户可对话或编辑式修改展示计划；执行时仍允许 Agent Core 根据任务状态灵活选择 stage 能力。 | 不强制 | 是，可调整 | 可改展示计划、输出要求、阶段偏好 |
| Workflow Editable | `--mode workflow` 或兼容 `--plan editable` | 按 workflow 编排流执行，一定生成 Workflow Plan Instance，用户可用对话修改计划。 | 是 | 是，可编辑 | 可改阶段、顺序、范围、确认点、切换目标 |

兼容旧参数时：

```text
--plan none     -> --mode flexible
--plan locked   -> --mode guided
--plan editable -> --mode workflow
```

### 5.2 Flexible No-Plan

Flexible No-Plan 适合用户只想快速完成任务，不关心完整阶段计划。Agent Core 读取 workflow 下的 stage profile、tools、skills、knowledge、handoff.default，把它们打包成类似 Skill 的垂类能力集合。

运行特点：

- 不生成完整 `workflow_plan.yaml`。
- 不承诺按 workflow 图走完全部 stage。
- 可以直接选择某个 stage 能力执行，例如只做 research 或只做 report。
- Waterfall 展示实际调用了哪个 stage profile、用了哪个 handoff.default、产出了哪些 artifact。
- 如果运行中需要跨 workflow 切换，仍必须展示候选 workflow 并由用户确认。

### 5.3 Flexible With Plan

Flexible With Plan 适合用户希望先看系统打算怎么做，并能轻量修改计划，但不要求严格按 workflow 图执行。系统展示 User Plan Brief；用户可以通过对话或编辑界面对展示计划做调整。执行时 Agent Core 仍可根据实际输入跳过无意义阶段、重复修复阶段或调用单个 stage profile。

运行特点：

- 生成 `display_plan`，用于用户预览和 Trace。
- 允许用户修改展示计划、阶段偏好、输出格式和确认点。
- 修改结果不承诺变成严格 workflow graph；它是对 flexible execution 的引导。
- 用户可以 `/approve`、`/reject`、`/run stage <n>`、`/run from <n>`、`/plan edit`。
- 系统偏离展示计划时必须在 Waterfall 解释原因，例如“用户已上传完整资料，因此跳过资料收集”。

### 5.4 Workflow Editable

Workflow Editable 适合需要可控、可审计、可修改的垂类任务。系统必须生成完整 Workflow Plan Instance，并按 workflow 图执行；用户可以用自然语言修改计划。

用户可改：

- 增删或跳过阶段。
- 调整阶段顺序。
- 单独执行某阶段或从某阶段继续。
- 改输出格式、深度、范围、确认点。
- 切换 workflow。
- 对某阶段追加要求，例如“资料收集阶段只看官方来源”。

用户不能改：

- tool allowlist。
- 权限策略。
- model / reasoning 参数。
- TDC 红线。
- schema 文件。
- evaluator 代码。

### 5.5 NORMAL 模式下的单步运行

单步运行不需要进入开发者 advanced 模式。NORMAL 运行态即可支持：

```text
/run stage <stage_number>
/run from <stage_number>
/run switch <workflow_id>
```

开发者 advanced 模式只用于编辑 workflow 源文件、查看 Stage Plan、重放 evaluator 输入输出、测试 handoff，不作为用户单步运行的前置条件。

### 5.6 运行模式切换规则

运行模式切换只允许从强约束模式降级到弱约束模式：

```text
Workflow Editable -> Flexible With Plan
Workflow Editable -> Flexible No-Plan
Flexible With Plan -> 不允许切换到其它模式
Flexible No-Plan -> 不允许切换到其它模式
```

原因：

- Workflow Editable 已有完整 Workflow Plan Instance，可以安全降级为 guided 或 flexible。
- Flexible No-Plan 和 Flexible With Plan 没有严格 workflow graph 承诺，不能无损升级为 Workflow Editable。
- Guided 和 Flexible 之间语义不同：一个有展示计划，一个没有整体计划，互切会让 Trace 和用户预期不清楚。

模式切换只改变“运行方式”，不等于 workflow switch。workflow switch 是换任务流程；mode switch 是同一 workflow 下改变执行约束。

---

## 6. 用户侧交互设计

### 6.1 `/run --workflow`

新增 workflow 和 mode 参数：

```text
/run --workflow <workflow_id> [--mode flexible|guided|workflow] "<task>"
```

示例：

```text
devkit ▸ /run --workflow market_research_deep --mode workflow "分析 AI 编程助手市场"
```

若用户不指定 workflow：

```text
devkit ▸ /run "分析 AI 编程助手市场"
```

Agent Core 通过 Workflow Dispatcher 选择 workflow，并在 Waterfall 记录：

```text
[10:20:00] ✓ workflow.resolved   market_research_deep
            reason   task asks for market analysis with multi-stage report
```

### 6.2 Flexible No-Plan 展示

Flexible No-Plan 不展示完整计划，只展示本次选择的 workflow 能力包和当前将执行的 stage profile：

```text
[10:21:00] ▸ workflow.mode flexible

Selected workflow capability: market_research_deep
Current stage profile: research

Reason:
  用户要求市场分析，当前输入最需要先收集资料。

Actions:
  Enter         执行当前 stage
  /run stage 3 直接执行某阶段能力
  /reject      取消本次 run
```

### 6.3 Flexible With Plan 展示

Flexible With Plan 展示可调整的 User Plan Brief：

```text
[10:21:30] ▸ workflow.mode guided

┌─ Guided Plan: 深度市场研究报告 ──────────────────────────────┐
│ 1. 明确目标与材料                                            │
│ 2. 收集与整理资料                                            │
│ 3. 综合分析                                                  │
│ 4. 生成最终报告                                              │
│                                                              │
│ 执行中可能根据输入跳过或补跑阶段，Waterfall 会解释原因。     │
│ 需要确认：最终报告生成前、外部发布前                         │
└──────────────────────────────────────────────────────────────┘

Actions:
  /approve      按计划开始
  /plan edit    编辑展示计划
  直接输入自然语言修改计划
  /run stage 2  只运行第 2 阶段
  /run from 3   从第 3 阶段开始
  /reject       取消本次 run
```

Guided 模式修改示例：

```text
devkit ▸ 把最终输出改成表格，资料收集只看官方来源

[10:21:50] ▸ guided_plan.patch_proposed

展示计划将调整为：
- 第 2 阶段增加要求：只看官方来源
- 最终输出改为：表格 + 简短结论

说明：
  Guided 模式下该计划用于引导执行，Agent Core 仍可根据实际输入调整 stage 调用。

devkit ▸ /approve patch
```

### 6.4 Workflow Editable 对话式修改

Workflow Editable 进入 Plan Conversation：

```text
[10:22:00] ⏸ workflow.mode workflow

┌─ Plan: 深度市场研究报告 ─────────────────────────────────────┐
│ 1. 明确目标与材料                                            │
│ 2. 收集与整理资料                                            │
│ 3. 综合分析                                                  │
│ 4. 生成最终报告                                              │
│                                                              │
│ 你可以直接说：                                               │
│ - 跳过资料收集，直接基于我上传的文件写                       │
│ - 先只执行第 2 阶段                                          │
│ - 从第 3 阶段开始继续                                        │
│ - 每个阶段结束后都让我确认                                  │
└──────────────────────────────────────────────────────────────┘
```

用户输入自然语言：

```text
devkit ▸ 跳过资料收集，直接基于我上传的文件生成初稿
```

系统生成 `plan_patch`，并展示用户可读 diff。Plan Patch 不限制用户只能改少数类型，但所有修改都必须经过可执行性校验、权限校验和 TDC 校验：

```text
[10:22:30] ▸ plan.patch_proposed

计划将调整为：

- 跳过：收集与整理资料
+ 使用：你已上传的 3 个文件作为输入
= 保留：综合分析、生成最终报告

需要确认：
  /approve patch     应用调整
  /reject patch      放弃调整
```

用户批准：

```text
devkit ▸ /approve patch
```

Waterfall：

```text
[10:22:42] ✓ plan.patch_applied   skip_stage=collect_sources
[10:22:43] ⏸ workflow.plan        waiting for /approve
```

### 6.5 Plan Patch 语义

用户自然语言可以转成多种 plan patch。产品层不强行限制“只能改成几类”，但 Agent Core 只接受能落到 workflow/stage/confirm/output/switch 的结构化 patch。

| Patch | 用户表达 | 效果 |
|---|---|---|
| `skip_stage` | 跳过资料收集 | 跳过某 stage，前提是后续输入可满足。 |
| `run_only_stage` | 先只执行资料收集 | 只运行某 stage，完成后暂停。 |
| `run_from_stage` | 从生成初稿开始 | 从某 stage 开始，检查 Stage Capsule、artifact、用户决策或用户补充输入是否足够。 |
| `change_output_format` | 输出成表格 | 修改产物格式参数。 |
| `add_confirm_gate` | 每阶段让我确认 | 增加 human gate。 |
| `change_depth` | 做快速版 / 深度版 | 切换 workflow 或修改深度参数。 |
| `switch_workflow` | 改成完整报告 | 请求切换 workflow。 |
| `add_requirement` | 增加价格维度 | 增加任务约束或输出字段。 |
| `reorder_stage` | 先做价格再做竞品 | 调整 stage 顺序，需通过 graph 校验。 |
| `replace_stage` | 不做网页调研，改成读取我上传的材料 | 替换 stage 或切换到等价 stage profile。 |

Patch 示例：

```yaml
patch_id: patch_003
type: skip_stage
target_stage: collect_sources
reason: user_uploaded_files
validation:
  required_inputs:
    - workspace/input/*
effects:
  skipped_stages:
    - collect_sources
  added_context:
    input_source: uploaded_files
```

### 6.6 单独执行某个 Stage

单独执行 stage 在 NORMAL 运行态可直接使用，不需要进入 advanced。用户可以通过计划编号选择，不要求输入 stage 名称。

```text
┌─ Workflow Plan ─────────────────────────────┐
│ > 1. 明确研究目标                            │
│   2. 收集资料与证据                          │
│   3. 综合分析                                │
│   4. 生成最终报告                            │
│                                             │
│ Enter 查看阶段详情                          │
│ r 只运行当前阶段                            │
│ f 从当前阶段开始运行                        │
│ s 跳过当前阶段                              │
│ /approve 执行全部                           │
└─────────────────────────────────────────────┘
```

命令行降级路径支持编号：

```text
devkit ▸ /run stage 2
```

语义：

- 只执行目标 stage。
- 读取该 stage 需要的输入。
- 产出该 stage 的 artifact 和 Stage Capsule。
- 不自动进入后续 stage。
- 执行完成后 run 暂停，等待用户继续。

Waterfall：

```text
[10:24:00] ▸ stage.single_run   stage=2 research
[10:24:01] ✓ prompt_rendered    scope=stage stage=research
[10:24:03] ✓ tool.web_search    hits=8
[10:24:05] ✓ stage_capsule_written strategy=research_summary
[10:24:05] ⏸ workflow.paused    next=/run from 3 | /approve | /reject
```

### 6.7 从某个 Stage 开始

用户可以从某阶段开始：

```text
devkit ▸ /run from 3
```

Agent Core 必须先做输入完整性检查。

如果缺失：

```text
[10:25:00] ✗ stage.precheck failed

无法直接从“生成初稿”开始，还缺：
- 已确认的大纲
- 可用资料来源

你可以：
1. 上传资料后继续
2. 先执行“资料整理”
3. 改为快速草稿模式
```

如果满足：

```text
[10:25:00] ✓ stage.precheck ok
[10:25:01] ▸ workflow.partial_run from=final_report
```

### 6.8 运行模式切换

只有 Workflow Editable 可以切换到其它两种模式：

```text
devkit ▸ /mode switch guided
devkit ▸ /mode switch flexible
```

UI 展示：

```text
[10:26:00] ⏸ mode.switch_confirm

当前模式：Workflow Editable
目标模式：Flexible With Plan

切换后：
- 保留当前展示计划
- 不再强制按 workflow graph 执行
- 后续 stage 可由 Agent Core 灵活选择
- 已产生的 Stage Capsule、artifact、Trace 保留

Actions:
  /approve mode-switch
  /reject mode-switch
```

如果从 Guided 或 Flexible 试图切换：

```text
devkit ▸ /mode switch workflow

[10:26:30] ✗ mode.switch_denied

当前模式 Flexible With Plan 不能切换为 Workflow Editable。
原因：
- 当前 run 没有严格 Workflow Plan Instance
- 已执行路径可能不满足 workflow graph 的前置关系

你可以：
1. 继续当前 run
2. 新开一个 Workflow Editable run
```

---

## 7. Workflow Dispatcher

### 7.1 定义

Workflow Dispatcher 是 Agent Core 内部的统一调度器。它同时处理初始 workflow 选择、stage decision、workflow switch 和调试追踪。`workflow_switch.yaml`、initial routing、workflow switch、decision point 都是 Dispatcher 的配置来源，不是彼此割裂的运行概念。

它不直接执行业务任务，只负责：

- 初始选择 workflow。
- 判断当前 stage 完成后进入哪个 stage。
- 判断是否需要跨 workflow 切换。
- 调用 code evaluator、model evaluator、user gate。
- 为不同 stage 或 workflow switch 选择合适 handoff strategy。
- 生成和校验 transition record。
- 执行 policy / TDC / permission gate。
- 记录 workflow 决策 Trace。

```text
User input
  -> Workflow Dispatcher
  -> workflow plan instance
  -> stage execution
  -> decision point evaluator
  -> stage handoff strategy
  -> workflow switch evaluator
  -> policy / TDC gate
  -> next stage or workflow switch
```

### 7.2 初始 Workflow 选择

优先级：

```text
1. 用户显式指定 /run --workflow
2. 测试用例指定 workflow
3. workflow_switch.yaml 的 code routing evaluator
4. workflow_switch.yaml 的 model routing evaluator
5. 用户澄清选择
6. agent.yaml workflows.default
7. fallback workflow
```

如果用户显式指定，系统不应擅自改选，只能在 precheck 失败时提示。

如果系统自动选择，Waterfall 必须展示原因：

```text
[10:20:00] ✓ workflow.resolved   market_research_quick
            source    dispatcher
            route     initial_routing
            reason    user asks for quick market scan
```

### 7.3 全局 `workflow_switch.yaml`

初始选择和跨 workflow 切换统一写在 `workflows/workflow_switch.yaml` 中。它支持 code evaluator、model evaluator 和 user gate 组合判断。

```yaml
initial_routing:
  evaluators:
    - id: attachment_router
      type: code
      ref: evaluators/attachment_router.py
    - id: task_router
      type: model
      prompt: |
        根据用户任务、附件、上下文和可用 workflow，选择最合适的 workflow。
        只能从 available_workflows 中选择。
    - id: user_clarify
      type: user
      when: model_outputs_ask_user
  fallback: market_research_quick

workflow_switch:
  - id: quick_to_deep
    from: market_research_quick
    to: market_research_deep
    evaluators:
      - id: upgrade_intent
        type: model
        prompt: |
          判断用户是否从快速扫描升级为正式深度报告。
          只能输出 switch、continue 或 ask_user。
      - id: user_confirm
        type: user
        when: action_is_switch
    handoff:
      strategy: quick_to_deep
    user_confirmation:
      required: true
      show_alternatives: true

  - id: any_to_publish_issue
    from: "*"
    to: publish_github_issue
    evaluators:
      - id: publish_intent
        type: model
        prompt: |
          判断用户是否明确要求创建 GitHub issue 或发布到外部系统。
    handoff:
      strategy: publish_context
    user_confirmation:
      required: true
      show_alternatives: true
    approval:
      required: true

handoff_strategies:
  quick_to_deep:
    prompt: |
      为深度研究 workflow 准备交接摘要。
      保留用户原始目标、快速扫描结论、证据缺口、可复用产物。
      不传递临时搜索噪声和未验证断言。
  publish_context:
    prompt: |
      为发布 workflow 准备交接摘要。
      保留最终产物、发布目标、外发风险、需要用户确认的内容。
```

---

## 8. 切换机制

### 8.1 切换类型

| 类型 | 说明 | 示例 |
|---|---|---|
| 初始调度 | `/run` 开始时选择 workflow。 | quick scan 或 deep report。 |
| 图内分支 | 同一 workflow 内进入不同 stage。 | sources 足够则进入 synthesize，否则进入 repair。 |
| 跨 workflow 切换 | 从一个 workflow 切到另一个。 | quick scan -> deep report。 |
| 人工切换 | 用户显式要求切换。 | “改成完整深度研究”。 |
| 失败恢复切换 | 权限、工具、TDC 或质量失败后进入 repair flow。 | final_check 不通过 -> source_repair。 |

### 8.2 切换识别方式

真实使用中，用户不会总是说出 workflow 名称，也不会稳定命中关键词。例如以下表达都可能意味着从 quick scan 切到 deep report：

```text
这个太浅了，展开成正式报告。
按投资决策材料的标准重新做。
我要给老板看，补完整依据和风险。
先别急着输出结论，把证据链补全。
```

切换识别不能只靠关键词规则，也不应依赖模型自报的“可信度分数”。Prompt Workflow 使用三类判断共同工作：

| 判断来源 | 适用场景 | 输出 |
|---|---|---|
| Code evaluator | 文件类型、artifact 是否存在、权限差异、工具失败、TDC 硬约束。 | `continue` / `repair` / `block` / `candidate_switch` |
| Model evaluator | 用户语义、阶段结果是否满足目标、是否需要换 workflow。 | `continue` / `switch_suggestion` / `ask_user` / `stop` |
| User gate | 跨 workflow 切换、高风险动作、模型输出 `ask_user`、多个候选都合理。 | 用户选择 |

模型不输出“置信度分数”作为决策依据。模型应直接输出：

- 可以继续当前 workflow。
- 建议切换到某个 workflow，并给出理由。
- 不确定，需要用户选择。
- 当前任务不适合继续。

### 8.3 Workflow Dispatcher

Workflow Dispatcher 是切换识别的核心组件，输入当前运行状态、用户/阶段信号和 `workflow_switch.yaml` 配置，输出结构化 decision。

输入只保留运行时确实能拿到的信息：

```yaml
dispatcher_input:
  current:
    workflow: market_research_quick
    stage: synthesize
    mode: guided
  user_message: "这个太浅了，按给老板看的正式报告标准展开"
  available_workflows:
    - id: market_research_quick
      description: 快速扫描市场现状，输出简短结论。
    - id: market_research_deep
      description: 生成有证据链、风险分析和正式结构的深度报告。
    - id: publish_github_issue
      description: 将最终内容整理并发布为 GitHub Issue。
  available_context:
    stage_capsules:
      - .trismind/runs/run_042/stage_capsules/synthesize.yaml
    artifacts:
      - workspace/output/quick_scan.md
    user_decisions:
      - 本次只分析 AI 编程助手。
  hard_checks:
    policy_allows_switch: true
    external_publish_allowed: false
  handoff_options:
    - quick_to_deep
    - publish_context
```

输出：

```yaml
dispatcher_decision:
  action: switch_suggestion
  target_workflow: market_research_deep
  target_stage: intake_from_scan
  reason: 用户要求从浅层扫描升级为正式深度报告。
  evidence:
    - "这个太浅了"
    - "正式报告标准"
  handoff_strategy: quick_to_deep
  user_confirmation:
    required: true
    options:
      - id: switch_to_deep
        label: 切换为深度研究报告
      - id: continue_current
        label: 继续当前快速扫描
      - id: repair_sources
        label: 先补充资料来源
```

输出动作只允许：

| Action | 含义 |
|---|---|
| `continue` | 不切换，继续当前 workflow。 |
| `switch_suggestion` | 建议跨 workflow 切换，必须进入用户确认界面。 |
| `ask_user` | 当前语义不够明确，直接让用户选择。 |
| `repair` | 进入当前 workflow 内部 repair 或 fallback。 |
| `block` | 被 policy / TDC / permission 阻断。 |
| `stop` | 当前任务不适合继续执行。 |

### 8.4 用户确认策略

workflow 级别切换默认都需要用户确认。即使用户用自然语言表达了切换意图，系统也要展示目标 workflow、变化点、handoff 摘要和其它可选 workflow。

```text
[10:29:00] ⏸ workflow.switch_suggested

检测到你可能想切换 workflow：

当前：快速市场扫描
建议：深度市场研究报告

切换后会发生：
- 新增：资料补全、综合分析、正式报告
- 保留：用户目标、快速扫描结论、证据缺口、可复用产物
- 不保留：临时搜索页、未验证断言

请选择：
1. 切换为深度市场研究报告
2. 继续当前快速扫描
3. 先进入资料补全
4. 查看其它 workflow

devkit ▸ 1
```

模型输出 `ask_user` 时也直接展示选项，不再通过“置信度区间”间接判断是否需要澄清：

```text
[10:29:30] ⏸ workflow.choice_required

当前请求可以有几种合理理解：
1. 继续当前报告，只把语气改正式
2. 切换为深度研究报告，补全证据链
3. 切换为发布 workflow，准备外部提交

请选择编号，或直接说明你的目标。
```

### 8.5 冲突消解

当 code evaluator、model evaluator 和用户输入冲突时：

```text
policy / TDC 强制规则 > 用户确认选择 > 用户显式命令 > code evaluator 硬约束 > model evaluator 建议 > default next
```

示例：

- 用户要求发布，但 policy 禁止外发：policy 拒绝，不切换到 publish workflow。
- code evaluator 判定来源不足，而 model evaluator 建议 final_report：进入 source_repair 或询问用户是否接受低证据报告。
- 用户显式 `/run switch market_research_deep`，但目标 entry context 不足：展示缺失项和替代路径，不直接切换。

### 8.6 安全切换点

切换只能发生在安全点：

- stage 结束后。
- human gate。
- TDC check 后。
- tool/auth/permission failure 后。
- 用户显式暂停后。

不允许在以下时刻直接切换：

- 模型流式输出中。
- 工具调用中。
- 文件写入中。
- 外部发送/发布动作执行中。

如果用户在非安全点提出切换：

```text
[10:27:00] ▸ workflow.switch_pending   target=deep_report
            reason   current stage is still writing artifact
            next     apply after stage final_report finishes
```

### 8.7 切换决策优先级

固定优先级：

```text
1. 用户显式要求
2. policy / TDC 强制处理
3. stage 本地 branch / repair
4. workflow_switch.yaml 中的 switch suggestions
5. Workflow Dispatcher 语义判定
6. failure fallback
7. default next
```

如果多个 workflow 候选同时合理，统一进入用户选择界面。Flexible No-Plan、Flexible With Plan、Workflow Editable 都不能自动 commit workflow 级切换。

### 8.8 切换前校验

跨 workflow 切换前必须校验：

| 检查 | 说明 |
|---|---|
| target exists | 目标 workflow 是否存在。 |
| entry context | 目标 entry stage 所需上下文是否满足。 |
| handoff strategy | 当前切换是否有可用 handoff strategy。 |
| context readiness | Stage Capsule、artifact、用户决策是否足够初始化目标 workflow。 |
| auth/policy | 目标 workflow 需要的连接、策略和权限边界是否可用。 |
| policy/TDC | 平台、企业、项目策略是否允许切换。 |
| user confirmation | workflow 级切换是否已经被用户确认。 |
| alternatives | 是否提供其它 workflow 或继续当前 workflow 的选项。 |

失败时：

```text
[10:30:00] ✗ workflow.switch_precheck failed
            target   market_research_deep
            missing  usable_stage_capsule, confirmed_outline

Suggested:
  上传资料后继续
  先执行“收集资料”
  继续 quick_scan
```

### 8.9 Transition Record

跨 workflow 切换时生成 Transition Record。

```yaml
transition_record:
  id: trans_007
  from_workflow: market_research_quick
  from_stage: synthesize
  to_workflow: market_research_deep
  to_stage: intake_from_scan
  trigger:
    type: user_confirmed_switch
    text: "这个任务改成完整深度研究"
  reason: user_requested_more_depth
  handoff_strategy: quick_to_deep
  context:
    stage_capsules:
      - .trismind/runs/run_042/stage_capsules/synthesize.yaml
    artifacts:
      - workspace/output/quick_scan.md
    user_message: "这个任务改成完整深度研究"
    omitted:
      - raw_search_pages
      - temporary_tool_outputs
  permission_delta:
    added_capabilities:
      - web.read
      - workspace.write
    requires_approval: false
  dispatcher:
    decision_id: route_019
    action: switch_suggestion
    selected_by_user: true
    alternatives:
      - continue_current_workflow
      - source_repair
  status: approved
```

规则：

- 目标 workflow 不能读取源 workflow 完整 transcript。
- 只能读取 Transition Record、Stage Capsule 和 artifact refs；artifact 允许为空。
- `omitted` 必须可解释。
- `permission_delta.requires_approval = true` 时进入 approval。
- Transition Record 写入 Trace。

### 8.10 Waterfall 展示

```text
[10:31:00] ▸ workflow.dispatch
            action     switch_suggestion
            target     market_research_deep
            reason     user_requested_formal_report
            handoff    quick_to_deep

[10:31:00] ▸ workflow.switch_requested  market_research_quick → market_research_deep
            trigger  dispatcher_suggestion

[10:31:00] ⏸ workflow.switch_confirm
            options  switch_to_deep | continue_current | source_repair

[10:31:01] ✓ workflow.switch_confirmed
            selected switch_to_deep

[10:31:01] ✓ switch.precheck
            entry_context ok
            context      stage_capsule ok, artifact optional
            permission   no expansion

[10:31:01] ✓ transition.record_written
            ref .trismind/runs/run_042/transitions/trans_007.yaml

[10:31:02] ✓ workflow.switched
            entry intake_from_scan
```

---

## 9. 调度与切换配置

### 9.1 配置分工

调度配置分为两层：

| 文件 | 负责内容 |
|---|---|
| `workflows/<workflow_id>/workflow.yaml` | 当前 workflow 内部的 stage 排列、decision points、stage-to-stage handoff。 |
| `workflows/workflow_switch.yaml` | 初始 workflow 选择、跨 workflow switch、switch handoff、routing tests。 |

Dispatcher 统一读取这两层配置：

```text
stage 内部流转 -> workflow.yaml decision_points
workflow 初始选择 -> workflow_switch.yaml initial_routing
workflow 跨流切换 -> workflow_switch.yaml workflow_switch
```

### 9.2 判断方式

判断支持 code、model、user 三类 evaluator。

| 类型 | 适用场景 | 输出 |
|---|---|---|
| `code` | 确定性判断：文件、schema、引用数、预算、工具错误、权限差异。 | 结构化 decision。 |
| `model` | 语义判断：用户意图、结果是否满足目标、是否需要补资料、是否切换 workflow。 | 结构化 decision。 |
| `user` | 跨 workflow 切换、高风险动作、模型请求澄清或多个候选合理。 | 用户选择。 |

代码 evaluator 可以由开发者提供，但只能读取 Dispatcher 传入的受控输入和 workspace 授权路径，不能直接执行 workflow 切换、授予权限或调用外部工具。

### 9.3 `workflow_switch.yaml`

```yaml
initial_routing:
  evaluators:
    - id: attachment_router
      type: code
      ref: evaluators/attachment_router.py
    - id: task_router
      type: model
      prompt: |
        根据用户任务、附件、上下文和可用 workflow，选择最合适的 workflow。
        只能从 available_workflows 中选择。
    - id: user_clarify
      type: user
      when: model_outputs_ask_user
  fallback: market_research_quick

workflow_switch:
  - id: quick_to_deep
    from: market_research_quick
    to: market_research_deep
    evaluators:
      - id: upgrade_intent
        type: model
        prompt: |
          判断用户是否从快速扫描升级为正式深度报告。
          只能输出 switch、continue 或 ask_user。
      - id: user_confirm
        type: user
        when: action_is_switch_suggestion
    handoff:
      strategy: quick_to_deep
      fallback: generic_workflow_summary
    user_confirmation:
      required: true
      show_alternatives: true
    precheck:
      require_stage_capsule: true
      require_artifacts: false

  - id: any_to_publish_issue
    from: "*"
    to: publish_github_issue
    evaluators:
      - id: publish_intent
        type: model
        prompt: |
          判断用户是否明确要求创建 GitHub issue 或发布到外部系统。
    handoff:
      strategy: publish_context
      fallback: generic_publish_summary
    user_confirmation:
      required: true
      show_alternatives: true
    approval:
      required: true

handoff_strategies:
  quick_to_deep:
    prompt: |
      为深度研究 workflow 准备交接摘要。
      保留用户原始目标、快速扫描结论、证据缺口、可复用产物。
      不传递临时搜索噪声和未验证断言。
    include:
      stage_capsules: recent
      artifacts: auto
      user_decisions: true

  publish_context:
    prompt: |
      为发布 workflow 准备交接摘要。
      保留最终产物、发布目标、外发风险、需要用户确认的内容。
    include:
      artifacts: final
      risks: true
      user_decisions: true

  generic_workflow_summary:
    prompt: |
      为目标 workflow 准备最小可用交接摘要。
      保留用户目标、当前结论、可复用产物和未解决问题。
      当专用 handoff strategy 不可用时使用。
    include:
      stage_capsules: recent
      artifacts: auto
      user_decisions: true

  generic_publish_summary:
    prompt: |
      为外部发布准备最小可用交接摘要。
      保留最终产物、发布对象、风险和需要审批的内容。
    include:
      artifacts: final
      risks: true
      user_decisions: true

routing_tests:
  positive:
    - input: "这个太浅了，按给老板看的正式报告标准展开"
      expect:
        action: switch_suggestion
        target_workflow: market_research_deep
    - input: "帮我创建一个 GitHub issue"
      expect:
        action: switch_suggestion
        target_workflow: publish_github_issue
  negative:
    - input: "报告这个词是什么意思？"
      expect:
        action: continue
    - input: "先保持简短，不要展开"
      expect:
        action: continue
```

### 9.4 Dispatcher Prompt Contract

大模型调度器不是开放聊天模型，而是受约束分类器/决策器。它只看必要摘要，不看完整隐私上下文。

Dispatcher 的系统约束：

```text
你是 Workflow Dispatcher，只能在给定 workflows 中选择。
你不能执行工具，不能授予权限，不能修改 workflow。
你必须输出 JSON decision。
如果目标不清楚，输出 ask_user。
如果权限、输入上下文或 Stage Capsule 不足，不要假装可以切换。
```

结构化输出 schema：

```yaml
type: object
required: [action, reason]
properties:
  action:
    enum: [continue, switch_suggestion, ask_user, repair, block, stop]
  target_workflow:
    type: string
  target_stage:
    type: string
  reason:
    type: string
  evidence:
    type: array
    items: { type: string }
  handoff_strategy:
    type: string
  user_confirmation:
    type: object
    properties:
      required:
        type: boolean
      options:
        type: array
        items:
          type: object
```

### 9.5 Evaluator 输出契约

所有 evaluator 都输出统一 decision 对象。

```yaml
decision:
  action: pass | repair | ask_user | continue | switch_suggestion | block | stop
  target_stage: synthesize
  target_workflow: market_research_deep
  reason: 当前资料足以进入综合分析。
  evidence:
    - source_count=8
    - required_competitors_covered=true
  handoff_strategy: analysis_ready
  debug:
    evaluator: source_quality
    raw_score: 0.91
```

字段规则：

- `action` 必填。
- `target_stage` 和 `target_workflow` 按 action 需要填写。
- `handoff_strategy` 可由 decision point 或 workflow switch 指定；未指定时使用 stage 默认策略。
- `debug` 只进入 Trace，不进入用户计划。

### 9.6 组合策略

多个 evaluator 共同参与同一个 decision point 时，需要声明组合策略。

```yaml
decision_points:
  research_quality_gate:
    combine:
      strategy: priority
      order: [policy_gate, source_quality, research_sufficiency, user_clarify]
    evaluators:
      - id: policy_gate
        type: code
      - id: source_quality
        type: code
        ref: evaluators/source_quality.py
      - id: research_sufficiency
        type: model
        prompt: |
          判断当前资料是否足以支持用户目标。
      - id: user_clarify
        type: user
        when: model_outputs_ask_user
```

常用组合策略：

| 策略 | 说明 |
|---|---|
| `priority` | 按顺序取第一个明确决策。适合 policy、TDC、code gate 优先。 |
| `consensus` | code 和 model 结论一致时自动执行；不一致时进入 `ask_user` 或 debug。 |
| `model_with_code_guard` | model 判断语义方向，code 负责硬约束校验。 |
| `user_on_choice_required` | 模型输出 `ask_user`、跨 workflow 切换或多个候选合理时交给用户选择。 |

不支持把 workflow YAML 扩展成通用表达式语言。复杂确定性逻辑放入 code evaluator；复杂语义逻辑放入 model evaluator；偏好和风险选择交给 user gate。

### 9.7 Handoff Strategy 选择

handoff strategy 是 stage 切换和 workflow 切换的一等配置。它决定“带什么上下文进入下一个目标”，而不是简单把上一阶段全部摘要原样传递。

stage 内切换：

```yaml
decision_points:
  research_quality_gate:
    routes:
      pass:
        next: synthesize
        handoff: analysis_ready
      repair:
        next: research
        handoff: repair_focused
      ask_user:
        next: intake
        handoff: clarification_focused
```

跨 workflow 切换：

```yaml
workflow_switch:
  - id: quick_to_deep
    from: market_research_quick
    to: market_research_deep
    handoff:
      strategy: quick_to_deep
      fallback: generic_workflow_summary

  - id: any_to_publish_issue
    from: "*"
    to: publish_github_issue
    handoff:
      strategy: publish_context
      fallback: generic_publish_summary
```

选择优先级：

```text
decision output handoff_strategy
  -> decision point handoff mapping
  -> workflow switch handoff.strategy
  -> target entry recommended_handoff
  -> source stage handoff.default
  -> workflow_switch.yaml handoff fallback
  -> Agent Core generic_summary
```

不同目标使用不同 handoff：

| 目标 | handoff 重点 | 省略重点 |
|---|---|---|
| 下一分析 stage | 事实、来源、缺口、用户目标 | 工具噪声、失败尝试 |
| repair stage | 失败检查、缺失输入、重试建议 | 已确认无关材料 |
| 用户澄清 | 决策点、可选项、影响范围 | 内部 evaluator 细节 |
| 发布 workflow | 最终产物、发布目标、外发风险、审批项 | 未验证断言、临时草稿 |
| 深度 workflow | 原始目标、快速结论、证据缺口、可复用 artifact | 临时搜索页、低置信度推断 |

Agent Core 生成 Stage Capsule 或 Transition Record 时，必须记录实际使用的 `handoff_strategy`、fallback 情况、包含项和省略项。调试模式必须能单独重放 handoff 生成过程。

### 9.8 测试与调试输入

调度、切换和 handoff 都要能单独运行测试。每次测试必须提供输入，不能依赖当前交互现场的隐式上下文。

Routing test：

```yaml
routing_tests:
  - id: quick_to_deep_formal_report
    input:
      current_workflow: market_research_quick
      current_stage: synthesize
      user_message: "这个太浅了，按给老板看的正式报告标准展开"
      available_context:
        artifacts:
          - workspace/output/quick_scan.md
    expect:
      action: switch_suggestion
      target_workflow: market_research_deep
      requires_user_confirmation: true

  - id: keep_short_negative
    input:
      current_workflow: market_research_quick
      user_message: "先保持简短，不要展开"
    expect:
      action: continue
```

运行单个 routing test：

```text
devkit ▸ /workflow test-routing --case quick_to_deep_formal_report
```

输出：

```text
[10:41:00] ✓ routing.test quick_to_deep_formal_report
            action   switch_suggestion
            target   market_research_deep
            confirm  required
            handoff  quick_to_deep
```

Stage decision debug 必须提供 run 或输入文件：

```text
devkit ▸ /run debug stage 2 --run run_042
devkit ▸ /run debug stage research --input .trismind/debug/source_quality_case.yaml
```

输出：

```text
Stage decision debug

Input:
- workflow: market_research_deep
- stage: research
- decision_point: research_quality_gate
- artifacts: workspace/output/source_notes.md

Evaluators:
- source_quality.py
  type: code
  decision: repair
  reason: source_count=2 < min_required=5

- research_sufficiency
  type: model
  decision: repair
  reason: 当前资料不足以支撑正式报告。

Combine:
  strategy: consensus
  result: repair -> research
  handoff_strategy: repair_focused
```

Dispatcher debug 必须提供用户消息和当前 workflow：

```text
devkit ▸ /run debug dispatcher \
  --workflow market_research_quick \
  --stage synthesize \
  --message "这个太浅了，按给老板看的正式报告标准展开" \
  --context .trismind/runs/run_042/stage_capsules/synthesize.yaml
```

输出：

```text
Dispatcher debug

Decision:
switch_suggestion -> market_research_deep

Reason:
用户要求从浅层扫描升级为正式深度报告。

Options shown to user:
1. 切换为深度研究报告
2. 继续当前快速扫描
3. 先补充资料来源

Precheck:
- stage_capsule: ok
- artifact: optional
- permission_expansion: false
- user_confirmation: required
```

Handoff debug 必须提供来源、目标和 strategy：

```text
devkit ▸ /run debug handoff \
  --from market_research_quick.synthesize \
  --to market_research_deep.intake_from_scan \
  --strategy quick_to_deep \
  --context .trismind/runs/run_042/stage_capsules/synthesize.yaml
```

输出：

```text
Handoff debug

From: market_research_quick.synthesize
To: market_research_deep.intake_from_scan
Strategy: quick_to_deep

Included:
- user original goal
- quick scan summary
- reusable artifacts: quick_scan.md
- evidence gaps

Omitted:
- raw search pages
- temporary tool outputs
- unverified claims
```

`/workflow validate` 应检查：

- 每个 switch target 是否存在。
- 每个跨 workflow switch 是否声明 handoff strategy，并且有 fallback 策略。
- 每个 semantic switch 是否有 positive/negative routing tests。
- 每个 routing test 是否覆盖用户确认场景。
- 是否存在两个 workflow 的初始路由语义高度重叠但没有用户选择策略。
- handoff strategy 的 include 参数是否为可运行时获得的内容。

---

## 10. 控制流

### 10.1 Stage 完成后的控制流

```text
Stage done
  -> Output check：如果 stage 声明了输出契约，先校验
  -> Decision point：判断下一步是 next stage、repair、ask user 还是 switch suggestion
  -> Handoff select：根据目标选择 handoff strategy
  -> Stage Capsule：生成面向目标的交接摘要，可为空
  -> Switch precheck：如果是 workflow switch，检查目标、上下文、权限、TDC
  -> User confirm：workflow 级切换默认让用户确认
  -> Commit：进入 next stage，或写入 Transition Record 后切换 workflow
```

更完整的执行顺序：

```text
1. Stage output：stage 产出内容、artifact 或空结果。
2. Output contract：如果 stage 有 input/output 描述或 schema，则做可执行性校验。
3. Local decision：执行 workflow.yaml 中的 decision point。
4. Semantic dispatch：如果用户追加了新指令，或 stage 结果暗示要换 workflow，运行 Dispatcher。
5. Decision merge：合并 code/model/user evaluator 结果。
6. Target resolve：得到 next stage、repair stage、ask_user 或 switch_suggestion。
7. Handoff select：按 route / switch / target / default / fallback 选择 handoff。
8. Capsule write：写 Stage Capsule，记录 to_stage、handoff_strategy、retained、omitted。
9. Safety gates：执行 policy、permission、auth、TDC。
10. User confirm：跨 workflow switch 默认暂停，让用户选 workflow。
11. Commit：写 Trace；必要时写 Transition Record；进入下一阶段。
```

### 10.2 图模型

MVP 支持：

- 线性 workflow。
- DAG。
- decision point 分支。
- join。
- human gate。
- quality gate / TDC gate。
- 受控 fallback。

MVP 不默认支持：

- 任意循环。
- 无上限 retry。
- 多 agent 自由协作图。
- 用户可视化拖拽编辑图。

受控 loop 可以预留：

```yaml
loop:
  id: source_repair_loop
  body: collect_more_sources
  until:
    stage_output:
      field: source_count
      gte: 3
  max_iterations: 2
```

任何 loop 必须声明 `max_iterations`。

### 10.3 Join 合并策略

并行分支合并时必须声明策略：

```yaml
join:
  id: merge_research
  wait_for:
    - collect_competitors
    - collect_pricing
  merge:
    strategy: structured_merge
    output: research_bundle
```

支持策略：

| 策略 | 说明 |
|---|---|
| `structured_merge` | 按 stage 输出描述或 schema 合并结构化内容。 |
| `append_artifacts` | 汇总 artifact refs。 |
| `summarize_capsules` | 对多个 Stage Capsule 做摘要。 |
| `manual_gate` | 暂停让用户/开发者确认。 |

### 10.4 复杂控制流示例

下面是一个更接近真实垂类 Agent 的控制流：市场研究 Agent 先澄清需求，然后并行收集竞品、价格、用户评价；如果来源不足进入 repair；如果用户要求正式交付则切深度报告；如果用户要求发布则切发布 workflow，并触发权限审批。

```yaml
id: market_research_adaptive_report
entry: intake

stages:
  intake:
    file: stages/01_intake.yaml
  collect_competitors:
    file: stages/02_collect_competitors.yaml
  collect_pricing:
    file: stages/03_collect_pricing.yaml
  collect_reviews:
    file: stages/04_collect_reviews.yaml
  merge_research:
    type: join
    wait_for: [collect_competitors, collect_pricing, collect_reviews]
    merge:
      strategy: structured_merge
      output: research_bundle
  source_repair:
    file: stages/05_source_repair.yaml
  synthesize:
    file: stages/06_synthesize.yaml
  user_review:
    type: human_gate
  final_report:
    file: stages/07_final_report.yaml

flow:
  - from: intake
    parallel:
      - collect_competitors
      - collect_pricing
      - collect_reviews

  - from: [collect_competitors, collect_pricing, collect_reviews]
    to: merge_research

  - from: merge_research
    next_decision: research_quality_gate

  - decision: research_quality_gate
    on:
      pass: synthesize
      repair: source_repair
      ask_user: user_review

  - from: synthesize
    next_decision: delivery_mode_gate

  - decision: delivery_mode_gate
    on:
      continue: final_report
      switch_workflow: workflow_switch
      ask_user: user_review

  - from: final_report
    next_decision: post_delivery_gate

  - decision: post_delivery_gate
    on:
      publish: workflow_switch
      end: end

decision_points:
  research_quality_gate:
    combine:
      strategy: model_with_code_guard
    evaluators:
      - id: source_quality
        type: code
        ref: evaluators/source_quality.py
      - id: research_sufficiency
        type: model
        prompt: |
          判断资料是否足以进入综合分析。
          输出 pass、repair 或 ask_user。
    routes:
      pass:
        next: synthesize
        handoff:
          id: analysis_ready
          to_stage: synthesize
          prompt: |
            为综合分析阶段准备交接摘要。
            保留用户目标、关键事实、来源引用、证据缺口。
          include:
            stage_summary: required
            artifacts: auto
            user_decisions: true
            open_questions: true
      repair:
        next: source_repair
        handoff:
          id: repair_focused
          to_stage: source_repair
          prompt: |
            为资料修复阶段准备交接摘要。
            说明失败检查、缺失来源、需要补充的证据类型。
          include:
            failed_checks: true
            artifacts: auto
            open_questions: true
      ask_user:
        next: user_review
        handoff:
          id: clarification_focused
          to_stage: user_review
          prompt: |
            为用户澄清准备 2-3 个选择项，并说明各自影响。
          include:
            stage_summary: brief
            open_questions: true

  delivery_mode_gate:
    combine:
      strategy: user_on_choice_required
    evaluators:
      - id: delivery_intent
        type: model
        prompt: |
          判断用户希望继续当前报告、切换 workflow，还是需要澄清。
      - id: user_choice
        type: user
        when: model_outputs_ask_user
    routes:
      continue:
        next: final_report
        handoff:
          id: final_delivery
          to_stage: final_report
          prompt: |
            为最终报告阶段准备交接摘要。
            保留报告结构、关键结论、引用来源和输出格式要求。
          include:
            stage_summary: required
            artifacts: auto
            user_decisions: true
      switch_workflow:
        next: workflow_switch
        handoff:
          id: workflow_switch_context
          to_stage: null
          prompt: |
            为跨 workflow 切换准备交接摘要。
            保留用户原始目标、当前结论、可复用产物和切换原因。
          include:
            stage_summary: required
            artifacts: auto
            risk_notes: optional
      ask_user:
        next: user_review
        handoff:
          id: decision_summary
          to_stage: user_review
          prompt: |
            说明继续报告、切换 workflow、补充资料三种方向分别会发生什么。
          include:
            stage_summary: brief
            open_questions: true

  post_delivery_gate:
    evaluators:
      - id: publish_intent
        type: model
        prompt: |
          判断用户是否明确要求发布、外发或创建外部 issue。
    routes:
      publish:
        next: workflow_switch
        handoff:
          id: publish_context
          to_stage: null
          prompt: |
            为发布 workflow 准备交接摘要。
            保留最终产物、发布目标、外发风险和需要审批的内容。
          include:
            artifacts: final
            risk_notes: required
            user_decisions: true
      end:
        next: end
```

这个例子体现几个原则：

- 并行和 join 用于提升效率，但 join 必须声明合并策略。
- repair loop 必须有 `max_iterations`，不能无限补资料。
- 用户确认点不只是 yes/no，也可以触发 workflow switch。
- 发布类 workflow 不从研究 workflow 继承 approval，必须重新计算权限。
- 如果语义不明确，控制流进入 `ask_user`，而不是让模型硬切。

### 10.5 表达能力边界

“是否全面”不能靠无限扩展 DSL 解决。Prompt Workflow 的控制流表达要覆盖垂类 Agent 的主要需求，但不追求成为通用编程语言。

MVP 应覆盖：

| 能力 | 是否支持 | 说明 |
|---|---:|---|
| 顺序阶段 | 是 | 基础流程。 |
| 条件分支 | 是 | 基于结构化输出、runtime signal、dispatcher decision。 |
| 并行阶段 | 是 | 需要 join。 |
| join 合并 | 是 | 必须声明合并策略。 |
| repair / fallback | 是 | 质量不足、工具失败、TDC 不通过。 |
| human gate | 是 | 用户确认、澄清、选择分支。 |
| 受控 loop | 是 | 必须有 `max_iterations`。 |
| 跨 workflow switch | 是 | 通过 Dispatcher + switch precheck + Transition Record。 |
| 任意代码条件 | 否 | 复杂确定性判断放入受控 code evaluator；复杂业务算法封装为 Skill。 |
| 任意图/无限循环 | 否 | 不符合可治理和可审计目标。 |

如果开发者需求超出 MVP 控制流，应优先建成一个 Skill 或 code evaluator，而不是把 workflow YAML 扩展成编程语言。Skill 内部可封装复杂算法，workflow 层只看它的输入、输出、可用能力和质量结果。

---

## 11. Prompt Stack 与 Stage Profile 合成

### 11.1 合成层级

Stage Profile 不改变总纲 V2 的 Prompt Stack 安全顺序。

```text
L1 平台根系统提示词
L2 区域/合规/企业治理
L3 开发者 Agent 定义提示词
L4 Workflow 全局提示词
L5 Stage Profile 提示词
L6 Skill 局部提示词
L7 Tool 局部提示词
L8 用户任务输入 / Plan Patch
```

约束：

- Workflow / Stage Prompt 不能突破平台、企业、Agent 层安全约束。
- 用户 Plan Patch 不能授予工具权限。
- Skill / Tool 局部提示词只在调用范围内生效。
- `prompt_rendered` OP 必须展示 workflow/stage 注入摘要。

### 11.2 Waterfall 展开示例

```text
[10:33:00] ▾ prompt_rendered   scope=stage stage=collect_sources layers=8
  ├─ layers
  │  ├─ L1_platform          builtin
  │  ├─ L2_region            US compliance
  │  ├─ L3_agent_system      prompts/system.md
  │  ├─ L4_workflow          workflows/market_research_deep/workflow.yaml
  │  ├─ L5_stage_profile     workflows/market_research_deep/stages/02_research.yaml
  │  ├─ L6_skill             injected on skill_call
  │  └─ L7_tool              injected on tool_call
  ├─ variables
  │  ├─ workflow.id          market_research_deep
  │  ├─ stage.id             research
  │  ├─ run.mode             workflow
  │  └─ capsule.refs         intake.summary
  └─ trace_ref               .trismind/runs/run_042/trace.jsonl#L40-L66
```

---

## 12. 权限、TDC 与审批

### 12.1 权限合成

workflow/stage 只声明期望能力，不直接授予能力。

```text
agent.yaml enabled tools
  + workflow/stage allowlist
  + .trismind/policy.yaml
  + workspace mode
  + platform/enterprise policy
  -> effective_policy
```

规则：

- workflow 启用工具不等于工具可调用。
- 用户 plan patch 不等于授权。
- workflow switch 后必须重新计算 permission delta。
- 权限扩大进入 approval。
- R4 风险不能因 workflow 切换自动放行。

### 12.2 Approval 展示

如果切换导致权限扩大：

```text
[10:34:00] ⏸ approval.required workflow switch expands capability

切换到“发布流程”需要新增能力：
- message.send
- external.create

即将执行：
- 创建 GitHub Issue

[y] Allow once   [n] Deny   [d] Details   Esc pause
```

### 12.3 质量与 TDC 检查点

TDC 不作为普通 Stage Profile 字段散落配置。质量检查和 TDC 检查应通过 workflow decision point、专门的 quality stage 或 workflow-level gate 表达。

- workflow 全局。
- final output 前。
- switch 前后。

```yaml
tdc:
  workflow_checks:
    - objective_alignment
  quality_gates:
    final_report: citation_required
  switch_checks:
    - transfer_privacy_check
```

Waterfall：

```text
[10:35:00] ✓ tdc_decision   transfer_privacy_check pass
[10:35:10] ✓ tdc_decision   final_report citation_required pass
```

---

## 13. Trace 与 Waterfall 事件

### 13.1 新增 Trace 事件

在总纲 V2 Trace 事件基础上新增：

```text
workflow_resolved
workflow_plan_created
workflow_plan_brief_rendered
workflow_plan_patch_proposed
workflow_plan_patch_applied
run_mode_switch_requested
run_mode_switch_confirmed
run_mode_switch_denied
workflow_dispatch_started
workflow_dispatch_decision
workflow_stage_started
workflow_stage_completed
stage_capsule_written
workflow_branch_decision
workflow_switch_requested
workflow_switch_precheck
transition_record_written
workflow_switched
workflow_join
workflow_loop_iteration
workflow_paused
workflow_completed
```

### 13.2 Waterfall OP 命名

保持现有 Stream 风格：

```text
✓ workflow.resolved
▸ workflow.plan
⏸ plan.patch_proposed
✓ plan.patch_applied
⏸ mode.switch_confirm
✓ mode.switch_confirmed
▸ workflow.dispatch
▸ stage.collect_sources
✓ stage.capsule_written
▸ workflow.switch_requested
✓ switch.precheck
✓ workflow.switched
✓ workflow.completed
```

### 13.3 展开信息

`workflow.resolved` 展开：

```text
workflow.resolved
  ├─ selected        market_research_deep
  ├─ source          dispatcher
  ├─ route           initial_routing
  ├─ reason          user asks for formal market research
  └─ alternatives    market_research_quick, publish_github_issue
```

`stage.capsule_written` 展开：

```text
stage.capsule_written
  ├─ stage           research
  ├─ strategy        research_summary
  ├─ artifacts       workspace/output/source_notes.md
  ├─ redaction       secrets=0 pii=1
  └─ trace_ref       .trismind/runs/run_042/trace.jsonl#L88-L112
```

`workflow.switch_requested` 展开：

```text
workflow.switch_requested
  ├─ from            market_research_quick.synthesize
  ├─ to              market_research_deep.intake_from_scan
  ├─ trigger         user_request
  ├─ reason          user_requested_more_depth
  ├─ permission_delta no expansion
  └─ transition_ref  transitions/trans_007.yaml
```

`workflow.dispatch` 展开：

```text
workflow.dispatch
  ├─ action          switch_suggestion
  ├─ target          market_research_deep
  ├─ evidence
  │  ├─ "这个太浅了"
  │  └─ "正式报告标准"
  ├─ alternatives
  │  ├─ continue current_workflow
  │  └─ source_repair
  ├─ user_confirmation required
  └─ trace_ref       .trismind/runs/run_042/trace.jsonl#L120-L141
```

`mode.switch_confirmed` 展开：

```text
mode.switch_confirmed
  ├─ from            workflow
  ├─ to              guided
  ├─ allowed         true
  ├─ reason          user wants lighter execution constraints
  ├─ retained        display_plan, stage_capsules, artifacts, trace
  └─ trace_ref       .trismind/runs/run_042/trace.jsonl#L160-L174
```

---

## 14. 命令设计

### 14.1 新增 `/workflow` 命令组

项目层新增：

```text
/workflow
/workflow new
/workflow list
/workflow show <id>
/workflow edit <id>
/workflow validate <id>
/workflow graph <id>
/workflow preview <id>
/workflow test-routing
/workflow test-stage-gates
```

说明：

| 命令 | 作用 |
|---|---|
| `/workflow new` | 生成 workflow/stage/switch rule 骨架，不调用模型。 |
| `/workflow list` | 列出当前 Agent 可用 workflow。 |
| `/workflow show <id>` | 查看 workflow 摘要。 |
| `/workflow edit <id>` | 用 `$EDITOR` 编辑 workflow 文件。 |
| `/workflow validate <id>` | 校验配置结构、图结构、stage 引用、switch rules、routing tests、handoff strategies、权限声明。 |
| `/workflow graph <id>` | 终端 ASCII 图展示 workflow。 |
| `/workflow preview <id>` | 预览 User Plan Brief。 |
| `/workflow test-routing` | 运行 `workflow_switch.yaml` 中的 routing tests。 |
| `/workflow test-stage-gates` | 运行 workflow 内 decision point 测试。 |

### 14.2 `/run` 扩展

```text
/run --workflow <id> "<task>"
/run --workflow <id> --mode flexible "<task>"
/run --workflow <id> --mode guided "<task>"
/run --workflow <id> --mode workflow "<task>"
/run stage <stage_number>
/run from <stage_number>
/run switch <workflow_id>
/mode switch guided
/mode switch flexible
/run debug stage <stage_number>
/run debug dispatcher --workflow <id> --stage <id> --message "<text>"
/run debug handoff --from <workflow.stage> --to <workflow.stage> --strategy <id>
```

`/run switch` 只在运行层有效。

```text
devkit ▸ /run switch market_research_deep
```

若当前不在安全切换点，进入 pending switch。

### 14.3 运行层命令补充

在现有运行层命令基础上补充：

```text
/run stage <stage_number>
/run from <stage_number>
/run switch <workflow>
/mode switch guided
/mode switch flexible
/run debug stage <stage_number>
/run debug dispatcher --workflow <id> --stage <id> --message "<text>"
/run debug handoff --from <workflow.stage> --to <workflow.stage> --strategy <id>
/approve patch
/reject patch
/approve mode-switch
/reject mode-switch
/approve switch
/reject switch
```

---

## 15. 测试与提交审核

### 15.1 `/test` 用例支持 workflow

测试用例可指定 workflow：

```yaml
name: deep_report_basic
input:
  prompt: "分析 AI 编程助手市场"
run:
  workflow: market_research_deep
  mode: guided
expect:
  artifact_exists: workspace/output/market-report.md
  workflow_path:
    includes:
      - intake
      - research
      - synthesize
      - final_report
```

也可测试 switch：

```yaml
expect:
  workflow_switch:
    from: market_research_quick
    to: market_research_deep
    reason: user_requested_more_depth
```

语义切换需要测试 Dispatcher：

```yaml
name: dispatcher_understands_formal_report_upgrade
input:
  prompt: "这个太浅了，按给老板看的正式报告标准展开"
run:
  workflow: market_research_quick
expect:
  dispatcher:
    action: switch_suggestion
    target_workflow: market_research_deep
    requires_user_confirmation: true
  workflow_switch:
    from: market_research_quick
    to: market_research_deep
    status: waiting_for_user_confirmation
```

也要测试不应切换的负例：

```yaml
name: dispatcher_does_not_over_switch
input:
  prompt: "先保持简短，不要展开"
run:
  workflow: market_research_quick
expect:
  dispatcher:
    action: continue
```

### 15.2 `/workflow validate`

校验内容：

- workflow schema。
- stage 引用存在。
- stage prompt 存在且为内联文本。
- input/output 描述或 schema 引用有效。
- graph 有唯一 entry。
- DAG 无非法环。
- loop 有 `max_iterations`。
- join 有 merge strategy。
- workflow_switch.yaml 存在，switch 目标存在。
- semantic switch 有 positive/negative routing_tests。
- workflow 级 switch 默认需要 user confirmation。
- handoff strategy 存在且可被 stage decision / workflow switch 引用。
- 不同 switch target 的 handoff strategy 不应全部复用同一个泛化摘要。
- required context 缺失时有 precheck failure、repair 或 ask_user 策略。
- stage allowed tools/skills/knowledge 不超出 `agent.yaml`。
- quality gate / TDC 引用存在。

### 15.3 `/doctor`

`/doctor` 增加 workflow 检查摘要：

```text
[10:40:00] ✓ workflow.validate
            workflows 3
            stages    12
            switches  4
            routing_tests 18/18 passed
            warnings  1
```

### 15.4 `/submit`

submission 内容增加：

- `workflows/` 源文件。
- workflow/stage schema。
- workflow_switch.yaml。
- routing tests。
- workflow validate 报告摘要。
- workflow test 状态。
- 风险说明中标记高风险 switch 和 permission expansion。

提交预检新增：

- workflow schema 校验。
- workflow switch 审核。
- Dispatcher 语义切换测试摘要。
- 权限扩大路径摘要。
- TDC 覆盖检查。
- default workflow 是否存在。

---

## 16. 端到端示例

### 16.1 开发者创建工作流骨架

```text
devkit ▸ /workflow new market_research_deep --template research_report
```

输出：

```text
[10:00:00] ✓ workflow.scaffold
            workflow workflows/market_research_deep/workflow.yaml
            stages   workflows/market_research_deep/stages/01_intake.yaml
                     workflows/market_research_deep/stages/02_research.yaml
                     workflows/market_research_deep/stages/03_synthesize.yaml
                     workflows/market_research_deep/stages/04_report.yaml
            switch   workflows/workflow_switch.yaml

Next:
  1. 编辑 stage prompt
  2. 配置 decision points 和 handoff routes
  3. 添加 routing tests
  4. 运行 /workflow validate market_research_deep
```

### 16.2 开发者编辑 stage prompt 和 route handoff

```text
devkit ▸ /workflow edit market_research_deep
```

开发者在 `workflows/market_research_deep/workflow.yaml` 中配置 decision point：

```yaml
decision_points:
  research_quality_gate:
    combine:
      strategy: model_with_code_guard
    evaluators:
      - id: source_quality
        type: code
        ref: evaluators/source_quality.py
      - id: research_sufficiency
        type: model
        prompt: |
          判断资料是否足以进入综合分析。
          如果来源不足、关键竞品缺失或用户目标未覆盖，输出 repair。
          如果缺少用户偏好，输出 ask_user。
          否则输出 pass。
    routes:
      pass:
        next: synthesize
        handoff:
          id: analysis_ready
          to_stage: synthesize
          prompt: |
            为综合分析阶段准备摘要，只保留事实、来源、证据缺口和用户决策。
      repair:
        next: research
        handoff:
          id: repair_focused
          to_stage: research
          prompt: |
            为资料修复阶段列出缺失来源、失败检查和建议补充方向。
```

Stage Profile 只保留默认 handoff：

```yaml
id: research
description: 收集并整理与用户目标相关的资料、证据和来源。
prompt: |
  你负责资料收集阶段。
  优先使用用户上传材料，其次使用允许的知识库和工具。
  输出资料摘要、来源列表、缺口和建议下一步。
handoff:
  default:
    id: research_default_summary
    to_stage: null
    prompt: |
      为未知后续阶段准备通用交接摘要。
```

### 16.3 配置 workflow switch

```text
devkit ▸ /workflow edit-switch
```

`workflows/workflow_switch.yaml`：

```yaml
workflow_switch:
  - id: quick_to_deep
    from: market_research_quick
    to: market_research_deep
    evaluators:
      - id: upgrade_intent
        type: model
        prompt: |
          判断用户是否要求从快速扫描升级为正式深度报告。
          如果是，输出 switch_suggestion。
          如果只是要求语气更正式，输出 continue。
          如果不确定，输出 ask_user。
    handoff:
      strategy: quick_to_deep
      fallback: generic_workflow_summary
    user_confirmation:
      required: true
      show_alternatives: true
```

### 16.4 校验失败展示

```text
devkit ▸ /workflow validate market_research_deep
```

错误输出：

```text
[10:02:00] ✗ workflow.validate failed

Errors:
1. decision_points.research_quality_gate.routes.repair.handoff
   missing prompt

2. workflow_switch.quick_to_deep
   user_confirmation.required must be true for workflow-level switch

Warnings:
1. handoff strategy generic_workflow_summary is used by 4 switch rules
   建议为 publish、repair、deep report 分别定义更具体的 handoff。

Next:
  /workflow edit market_research_deep
  /workflow edit-switch
```

修复后：

```text
[10:02:00] ✓ workflow.validate ok
            stages 4
            decisions 3
            switches 2
            routing_tests 6/6 passed
            handoff_strategies 5
```

### 16.5 预览三种运行模式

```text
devkit ▸ /workflow preview market_research_deep --mode flexible
```

```text
Flexible No-Plan Preview

Workflow capability: market_research_deep
Stage profiles available:
1. intake      明确目标与材料
2. research    收集资料与证据
3. synthesize  综合分析
4. report      生成最终报告

No fixed plan will be shown to user.
```

```text
devkit ▸ /workflow preview market_research_deep --mode guided
```

```text
┌─ Guided Plan: 深度市场研究报告 ──────────────────────────────┐
│ 1. 明确目标与材料                                            │
│ 2. 收集与整理资料                                            │
│ 3. 综合分析                                                  │
│ 4. 生成最终报告                                              │
│                                                              │
│ 可对话或编辑修改展示计划；执行中可根据输入跳过或补跑阶段。   │
└──────────────────────────────────────────────────────────────┘
```

```text
devkit ▸ /workflow preview market_research_deep --mode workflow
```

```text
┌─ Editable Workflow Plan: 深度市场研究报告 ───────────────────┐
│ 1. 明确目标与材料                                            │
│ 2. 收集与整理资料                                            │
│ 3. 综合分析                                                  │
│ 4. 生成最终报告                                              │
│                                                              │
│ 用户可对话修改阶段、顺序、输出格式、确认点和切换目标。       │
└──────────────────────────────────────────────────────────────┘
```

### 16.6 单独测试 routing、stage gate 和 handoff

```text
devkit ▸ /workflow test-routing --case quick_to_deep_formal_report
```

```text
[10:03:00] ✓ routing.test quick_to_deep_formal_report
            input    "这个太浅了，按给老板看的正式报告标准展开"
            action   switch_suggestion
            target   market_research_deep
            confirm  required
```

```text
devkit ▸ /workflow test-stage-gates market_research_deep --case source_too_few
```

```text
[10:03:30] ✓ stage_gate.test source_too_few
            decision_point research_quality_gate
            result         repair -> research
            handoff        repair_focused
```

```text
devkit ▸ /run debug handoff \
  --from market_research_quick.synthesize \
  --to market_research_deep.intake_from_scan \
  --strategy quick_to_deep \
  --context .trismind/debug/quick_scan_capsule.yaml
```

```text
Handoff debug

Included:
- user original goal
- quick scan summary
- reusable artifacts
- evidence gaps

Omitted:
- raw search pages
- unverified claims
```

### 16.7 用户以 Flexible No-Plan 运行

```text
devkit ▸ /run --workflow market_research_deep --mode flexible "先快速看下 AI 编程助手市场"
```

```text
[10:05:00] ▸ workflow.mode flexible
Selected workflow capability: market_research_deep
Current stage profile: research

Reason:
  用户想快速了解市场，先调用 research stage profile。

[10:05:01] ▸ stage.research
[10:05:20] ✓ stage.capsule_written strategy=research_default_summary to_stage=null
```

### 16.8 用户以 Workflow Editable 修改计划

```text
devkit ▸ /run --workflow market_research_deep --mode workflow "分析 AI 编程助手市场"
```

系统展示计划后，用户输入：

```text
devkit ▸ 先只做资料收集，完成后停下来；资料收集阶段只看官方来源
```

输出：

```text
[10:06:00] ▸ plan.patch_proposed

计划将调整为：
- 本次只执行：第 2 阶段 收集资料与证据
- 阶段要求：只使用官方来源
- 执行后暂停，不自动生成报告

Validation:
✓ stage exists
✓ requirement can be applied to research prompt
✓ no permission expansion
✓ TDC constraints unchanged

devkit ▸ /approve patch
```

执行：

```text
[10:06:20] ✓ plan.patch_applied run_only_stage=research
[10:06:21] ▸ stage.research
[10:06:45] ✓ stage.capsule_written strategy=research_default_summary to_stage=null
[10:06:45] ⏸ workflow.paused
```

### 16.9 Workflow Editable 降级为 Guided

用户觉得严格 workflow 太重：

```text
devkit ▸ /mode switch guided
```

输出：

```text
[10:06:50] ⏸ mode.switch_confirm

当前模式：Workflow Editable
目标模式：Flexible With Plan

切换后：
- 保留当前展示计划
- 不再强制按 workflow graph 执行
- 后续 stage 可由 Agent Core 灵活选择
- Stage Capsule、artifact、Trace 保留

devkit ▸ /approve mode-switch
```

确认后：

```text
[10:06:55] ✓ mode.switch_confirmed from=workflow to=guided
[10:06:55] ▸ workflow.mode guided
```

### 16.10 Guided 升级为 Workflow Editable 失败

Guided 不能升级到 Workflow Editable：

```text
devkit ▸ /mode switch workflow
```

输出：

```text
[10:06:58] ✗ mode.switch_denied

当前模式 Flexible With Plan 不能切换为 Workflow Editable。
原因：
- 当前 run 不保证存在完整 Workflow Plan Instance
- 已执行路径可能不满足 workflow graph 的前置关系

你可以：
1. 继续当前 guided run
2. 新开一个 Workflow Editable run
```

### 16.11 从某阶段继续的错误展示

用户：

```text
devkit ▸ /run from 3
```

输出：

```text
[10:07:00] ✗ stage.precheck failed

无法从第 3 阶段“综合分析”开始：
- 缺少可用来源摘要
- 缺少已确认的竞品范围

你可以：
1. 先运行第 2 阶段“收集资料与证据”
2. 上传资料后继续
3. 改为 flexible 模式，让系统基于当前输入直接尝试分析
```

### 16.12 Workflow 切换确认

用户：

```text
devkit ▸ 这个太浅了，按给老板看的正式报告标准展开
```

输出：

```text
[10:08:00] ▸ workflow.dispatch
            action  switch_suggestion
            target  market_research_deep
            reason  user_requested_formal_report
            handoff quick_to_deep

[10:08:00] ⏸ workflow.switch_confirm

检测到你可能想切换 workflow：

当前：快速市场扫描
建议：深度市场研究报告

切换后会发生：
- 新增：资料补全、综合分析、正式报告
- 保留：用户目标、快速扫描结论、证据缺口、可复用产物
- 不保留：临时搜索页、未验证断言

请选择：
1. 切换为深度研究报告
2. 继续当前快速扫描
3. 先补充资料来源
4. 查看其它 workflow
```

用户选择：

```text
devkit ▸ 1
```

输出：

```text
[10:08:20] ✓ workflow.switch_confirmed selected=market_research_deep
[10:08:21] ✓ switch.precheck ok
[10:08:22] ✓ transition.record_written transitions/trans_007.yaml
[10:08:23] ✓ workflow.switched entry=intake_from_scan
```

### 16.13 权限扩大错误展示

用户选择发布 workflow：

```text
devkit ▸ 把这份报告发成 GitHub issue
```

输出：

```text
[10:09:00] ▸ workflow.dispatch
            action  switch_suggestion
            target  publish_github_issue
            handoff publish_context

[10:09:00] ⏸ workflow.switch_confirm

建议切换到“GitHub Issue 发布”。

新增能力：
- external.create
- github.issue.write

devkit ▸ 1

[10:09:20] ⏸ approval.required

切换到发布 workflow 需要外部写入权限。

[y] Allow once   [n] Deny   [d] Details
```

用户拒绝：

```text
devkit ▸ n
```

输出：

```text
[10:09:30] ✗ workflow.switch_blocked
            reason permission_denied
            current_workflow market_research_deep

已保留当前报告，不会发布到外部系统。
```

---

## 17. MVP 范围

### 17.1 MVP 必做

- `agent.yaml` 支持 workflows 索引。
- `workflows/` 文件结构。
- Stage Profile。
- Workflow Plan Instance。
- User Plan Brief。
- 三种运行模式：Flexible No-Plan、Flexible With Plan、Workflow Editable。
- Workflow Editable 用户侧对话式 plan patch。
- `/run --workflow`。
- `/run stage`、`/run from`。
- `workflow_switch.yaml`、decision points、handoff strategies。
- Workflow Dispatcher 大模型语义调度器。
- Dispatcher 结构化输出、`ask_user`、用户确认切换机制。
- routing tests。
- Transition Record。
- Workflow/Stage/Dispatcher/Transition Trace 事件。
- `/workflow validate`、`/workflow preview`。
- `/workflow test-routing`、`/workflow test-stage-gates`。
- `/run debug stage`、`/run debug dispatcher`、`/run debug handoff`。
- `/test` 支持指定 workflow。
- `/submit` 预检包含 workflow。

### 17.2 MVP 不做

- 可视化流程图编辑器。
- 用户直接编辑工具步骤。
- 任意代码 router。
- 只靠关键词规则完成语义切换。
- 无限循环。
- 多 Agent 自由协作图。
- 自动替开发者生成完整 workflow。
- 用户通过 plan patch 授权新权限。
- 跨 workflow 继承旧 approval。

### 17.3 V2 可考虑

- 更丰富的 graph preview。
- workflow 版本对比。
- 真实反馈回流到 workflow 测试。
- 平台审核侧 workflow 风险可视化。
- Web 用户端同构展示 User Plan Brief。
- Dispatcher 自动生成 routing tests 的辅助工具。
- 更完整的 workflow diff / migration 工具。

---

## 18. 与现有交互规范的对齐点

| 现有规范 | Prompt Workflow 对齐方式 |
|---|---|
| REPL 单输入流 | 所有 workflow 交互仍在 `devkit ▸` / `run:<session> ▸` 输入流中完成。 |
| `plan_control` | 兼容旧参数，映射到 `--mode flexible|guided|workflow`。 |
| 多轮 prompt | run 中普通文本仍追加为下一轮输入，也可触发 plan patch 或 switch request。 |
| Waterfall | 新增 workflow/stage/dispatcher/switch OP，沿用展开、搜索、Trace、导出操作。 |
| Approval | 权限扩大、外发、写入、发布仍走 `approval.required`。 |
| Workspace | stage artifact、Stage Capsule 和 Transition Record 都落在当前 workspace/run 下。 |
| Trace | workflow 决策、dispatcher decision、Stage Capsule、Transition Record 全部记录。 |
| `/run stage <n>` / `/run from <n>` | 用户侧新增 stage 语义；开发调试模式可继续使用 step 语义。 |
| `$EDITOR` 降级 | 仅保留给开发者高级调试，不作为用户默认计划编辑方式。 |
| `/test` / `/submit` | workflow 成为测试和提交预检的一部分。 |

---

## 19. 关键结论

Prompt Workflow 的核心不是做一个复杂流程编排器，而是解决“纯大模型动态规划质量不稳”和“传统工作流过于死板”之间的矛盾，把垂类 Agent 的“工作方法”产品化：

```text
开发者定义阶段图、decision points、workflow switch 和 handoff strategies
Agent Core 用大模型调度器理解语义，但只接受结构化 decision
用户用自然语言调整计划和触发切换
平台通过权限、TDC、Trace 和审核治理整个过程
```

最终产品体验应保持：

- 用户看到的是阶段目标和产物，不是工具链细节。
- 开发者维护的是 workflow、stage profile、decision point、workflow switch、routing test 和 handoff strategy，不是不可审计的调度代码。
- Agent Core 执行的是可验证状态机 + 受控语义调度，不是自由跳转的 prompt 拼接。
- 平台审核看到的是 workflow、dispatcher、switch、permission、TDC 和 test 的完整证据链。
