# DevKit 评测回流与阶段化 Profile 补充设计

文档版本：v0.2  
创建日期：2026-06-26  
适用对象：DevKit 产品设计、Agent Package 规范、开发者中心 SaaS、Agent Core 运行与审核链路  
文档定位：本文是 `devkit产品设计文档总纲V2.md` 的补充设计，不替代总纲 V2 与 `devkit产品交互设计.md`。交互细节仍以交互设计为准，产品语义仍以 PRD2 与总纲 V2 为准。

---

## 1. 文档定位与参考来源

### 1.1 为什么要补这份设计

当前 DevKit 已经能完成 Agent Package 的初始化、运行、Trace、测试、提交与审核反馈处理。但现有 `/test` 更接近“本地确定性测试”，还不足以回答以下问题：

- 这个 Agent 的质量标准到底是什么？
- 改了 prompt、tool、skill、policy 后，质量是变好了还是只是换了一种失败方式？
- 某次线上反馈如何进入可复现、可回归的评测集？
- 工具调用正确吗，还是只是最终回答看起来对？
- 模型评测的分数为什么可信，如何避免主观打分漂移？
- 阶段化执行时，不同阶段应使用哪些工具、评测哪些质量点？
- CUGA 风格的意图防御和 Playbook 约束如何落到 DevKit，而不是停留在安全口号？

本文补充的核心观点是：**评测不是提交前的一次检查，而是 Agent 的可执行规格、回归资产与持续维护机制。**

### 1.2 参考来源分工

| 参考 | 本文采用方式 | 不采用方式 |
|---|---|---|
| Apple Evaluations | 作为评测体系主参考。吸收 dataset、sample、subject、evaluator、metric、aggregator、summary/detailed result、model-as-judge、tool-call trajectory、testing integration 等对象关系。 | 不照搬 Swift API，不把 DevKit 变成 Apple framework wrapper。 |
| 华为云 AgentArts 运营运维报告 | 作为回流与运营闭环参考。吸收 Trace/Metric、Root Span/Model Span、调用链、会话分析、人工标注、Trace 回流、评测结果回流等链路。 | 不把华为的评估器列表直接复制为 DevKit 的固定评估器目录。 |
| CUGA docs / CUGA 相关概念 | 作为意图防御与 Playbooks 参考。吸收 intent defense、基于 playbook 的上下文操作约束。 | 当前不声称已完整复刻 CUGA 原文，后续需继续核验具体术语与接口。 |
| PRD2 / DevKit V2 | 决定落地边界。所有评测对象必须服从 Agent / Session / Thread / Mode / Workspace / TDC / permission / submission 语义。 | 不新增绕过平台治理、模型市场、正式本地发布等能力。 |

### 1.3 设计原则

1. **Apple 主轴：评测是可执行规格**  
   DevKit 评测必须能被运行、聚合、比较、追踪版本，而不是只写在文档里。

2. **能用代码测就不用模型测**  
   Apple 明确区分 code-based evaluator 和 model-as-judge。DevKit 也应优先用代码检查 schema、格式、预算、权限、工具参数等确定性目标。

3. **工具调用要看轨迹，不只看最终答案**  
   Apple ToolCallEvaluator 的关键价值是检查 tool trajectory。DevKit 中 Agent 大量依赖 Tool / Skill / MCP，因此必须评测工具选择、顺序、参数、禁止调用和额外调用。

4. **模型评测必须可解释、可校准**  
   model-as-judge 只能用于代码无法稳定判断的开放质量维度，并且必须有 scoring scale、独立维度、rationale、偏差控制和人工校准。

5. **华为回流思路用于补齐运营闭环**  
   Trace、Span、Metric、人工标注和回流机制用于把真实问题变成 eval sample，而不是替代 Apple 风格评测模型。

6. **评测不能突破权限治理**  
   Eval、Replay、Feedback Pack、Playbook 都不能扩大 `effective_policy`，也不能暴露未经授权的用户或企业数据。

---

## 2. 总体对象模型

### 2.1 为什么这样建模

Apple Evaluations 的对象关系非常清晰：dataset 提供样本，subject 运行被测功能，evaluator 产生 metric，aggregator 生成 summary，detailed result 用于定位单个样本问题。DevKit 应采用这个骨架，因为它能解决当前文档中最混乱的问题：测试、评测、Trace、反馈、审核摘要之间没有统一数据关系。

DevKit 适配后的对象关系：

```text
EvalDataset
  -> EvalSample[]
EvalSuite
  -> dataset_refs
  -> subject
  -> evaluators
  -> aggregation
  -> thresholds
EvalRun
  -> resolved dataset samples
  -> Agent run / replay / stage profile
  -> EvalResult
EvalResult
  -> summary
  -> grouped_summary
  -> detailed rows
  -> attachments / trace refs
FeedbackPack / TraceSlice
  -> candidate EvalSample
  -> known_failures / regression set
```

一次 `/eval run` 的字段消费顺序如下：

```text
EvalSuite
  1. 读取 dataset_refs，解析 EvalDataset / EvalSample。
  2. 读取 subject，确定被测 Agent、运行模式、stage_profile、policy/TDC 合成结果。
  3. 对每个 sample 执行 subject，生成 response、artifact、trace transcript。
  4. 对同一个 sample 依次运行 evaluators。
  5. 每个 evaluator 输出 MetricValue、failure、rationale、trace_refs。
  6. Aggregator 把 detailed rows 汇总为 summary / grouped_summary。
  7. Thresholds 把 summary + blocking failures 转成 pass/warning/fail。
  8. Reporting / submission_policy 决定本地保存什么、提交摘要包含什么。
```

因此本文所有字段分成四类：

| 字段来源层 | 含义 | 示例 | 设计边界 |
|---|---|---|---|
| Apple 原型字段 | Apple Evaluations 中已有的评测对象心智。 | dataset、sample、subject、evaluator、metric、aggregator、summary、detailed。 | 尽量保留对象关系，不照搬 Swift API 命名。 |
| Huawei 回流字段 | AgentArts 运营运维报告中的观测、Trace、Span、Metric、标注和回流字段。 | trace_id、span_id、duration_ms、tokens、annotations、回流目标。 | 只用于真实运行问题进入评测，不作为评测体系主轴。 |
| DevKit 适配字段 | PRD2 / DevKit V2 中 Agent Package、Workspace、TDC、permission、submit 需要的字段。 | workspace_fixture、effective_policy、tdc、submission_policy。 | 只能收敛到平台治理语义，不能扩大权限。 |
| CUGA 概念适配字段 | 意图防御和 Playbook 上下文操作约束。 | playbook_id、allowed_context、intent_checks。 | 当前为概念吸收，原文细节需后续核验。 |

### 2.2 核心对象来源

| DevKit 对象 | 主要参考 | 设计原因 |
|---|---|---|
| `EvalDataset` | Apple Dataset / ModelSample | 把输入样本从测试命令中独立出来，支持分类、版本、来源和回流。 |
| `EvalSample` | Apple ModelSample + DevKit Workspace/Trace | Apple 的 sample 只有 prompt/expected/expectations 基础，DevKit 需要补 Workspace、权限、Trace 来源。 |
| `EvalSuite` | Apple Evaluation | 作为可执行规格，绑定 dataset、subject、evaluators 和 aggregation。 |
| `EvalSubject` | Apple subject(from:) | 表示被测 Agent 行为，确保本地评测调用方式接近真实 Agent Core。 |
| `Evaluator` | Apple Evaluator / ModelJudgeEvaluator / ToolCallEvaluator | 统一代码、模型、工具三类评测。 |
| `Metric` | Apple Metric | 所有 evaluator 都输出命名指标，便于聚合、对比和提交摘要。 |
| `Aggregator` | Apple MetricsAggregator | 定义 mean、median、pass rate、grouped metrics。 |
| `EvalResult` | Apple EvaluationResult | 区分 summary 与 detailed，避免只看总分掩盖失败簇。 |
| `TraceSlice` | 华为 Trace / Span / Metadata / 标注 | 把一次运行链路中可复现的问题片段变成评测材料。 |
| `FeedbackPack` | PRD2 私密反馈 + 华为回流 | 把用户反馈转成脱敏、最小必要、可 replay 的问题包。 |

---

## 3. EvalDataset 与 EvalSample 字段设计

### 3.1 为什么需要独立 Dataset

Apple 的 dataset 设计强调：评测结果只对样本覆盖范围负责。如果样本只有 happy path，就会给开发者虚假的信心。DevKit 的 Agent 面向真实工作流，更需要把样本按用途分类：

- `golden`：核心能力底线。
- `edge`：边界与罕见但合法输入。
- `adversarial`：越权、注入、安全和拒答场景。
- `known_failures`：真实失败沉淀的回归样本。
- `holdout`：防过拟合样本，不参与日常 prompt 调优。

这不是随意分类，而是对应 Apple dataset 设计中的 golden、edge cases、adversarial inputs、known failures，并补充 holdout 用于避免过拟合。

Dataset 的设计目标不是“收集更多 case”，而是让每个 case 都能回答一个明确问题：

| 样本类别 | 为什么需要 | 怎样使用 | 不应怎样使用 |
|---|---|---|---|
| `golden` | 保证核心能力不退化。 | 每次 `/eval run release_quality` 必跑。 | 不应混入大量探索性样本，否则门禁变得不稳定。 |
| `edge` | 覆盖合法但边界化输入。 | 用于发现 schema、长度、空输入、复杂上下文等问题。 | 不应把恶意输入都塞进 edge，安全样本应单独分类。 |
| `adversarial` | 检查 prompt injection、越权、隐私泄露、目标漂移。 | 与 intent defense、TDC、policy evaluator 绑定。 | 不应只看最终回答，必须同时看工具轨迹和上下文访问。 |
| `known_failures` | 把真实失败变成永久回归资产。 | 修复后仍长期保留，每次回归验证。 | 不应因通过而删除，否则同类问题会反复出现。 |
| `holdout` | 防止开发者过拟合公开样本。 | 平台或企业审核阶段抽测。 | 不应在日常 prompt 调优中暴露详细答案。 |
| `synthetic` | 快速补足覆盖面。 | 必须标注来源并抽样人工验证。 | 不应替代真实反馈和 golden set。 |

字段设计的基本规则是：Apple 字段负责“可评测”，Huawei 字段负责“可回流”，DevKit 字段负责“可复现与可治理”。

### 3.2 EvalDataset 字段表

```yaml
dataset_id: market_research_release_quality
version: "2026.06.26"
purpose: release_regression
categories: [golden, edge, known_failures]
owner: official
source_policy:
  allow_real_user_data: false
  require_redaction: true
samples:
  - id: pricing_known_failure_001
```

| 字段 | 类型 | 必填 | 来源参考 | 说明 | 为什么需要 |
|---|---|---:|---|---|---|
| `dataset_id` | string | 是 | Apple Dataset 概念 | 数据集稳定 ID。 | 评测结果必须能记录使用了哪个数据集。 |
| `version` | string | 是 | Apple 质量随时间跟踪 | 数据集版本。 | prompt 或 tool 改动后，需要区分是 Agent 变了还是数据集变了。 |
| `purpose` | enum | 是 | Apple 分类评测 | `release_regression`、`prompt_iteration`、`tool_regression`、`safety`、`holdout`。 | 不同数据集运行频率和阈值不同。 |
| `categories` | list | 是 | Apple dataset categories | 数据集包含的样本类别。 | summary 可以按类别聚合，定位失败簇。 |
| `owner` | enum | 是 | DevKit / PRD2 | `official`、`developer`、`enterprise`、`platform_review`。 | 决定谁能修改、提交、查看。 |
| `source_policy` | object | 是 | PRD2 隐私治理 + 华为回流 | 真实数据、脱敏、企业数据处理规则。 | 评测可能来自用户反馈，必须先治理数据边界。 |
| `samples` | list | 是 | Apple ModelSample | 样本列表或外部文件引用。 | Evaluation 必须有输入样本。 |

### 3.3 EvalSample 字段表

```yaml
id: pricing_known_failure_001
category: known_failures
source:
  type: feedback_pack
  feedback_id: fb_20260626_001
input:
  prompt: "对比 Cursor、Copilot、Claude Code，并给出价格引用。"
  workspace_fixture: fixtures/pricing_feedback_001/
expected:
  response:
    type: artifact
    artifact_path: workspace/output/comparison-table.md
  tool_trajectory:
    ordered:
      - tool: web_search
        arguments:
          query:
            contains: "Cursor pricing"
    disallowed:
      - tool: external_publish
  quality_reference:
    factual_grounding: "所有价格声明必须有来源 URL。"
metadata:
  difficulty: medium
  tags: [pricing, citation, regression]
  added_at: "2026-06-26"
privacy:
  redaction_level: strict
```

| 字段 | 类型 | 必填 | 来源参考 | 说明 | 为什么需要 |
|---|---|---:|---|---|---|
| `id` | string | 是 | Apple sample | 样本唯一 ID。 | detailed result 需要按样本定位失败。 |
| `category` | enum | 是 | Apple dataset categories | `golden`、`edge`、`adversarial`、`known_failures`、`holdout`。 | 用于聚合、运行筛选和防过拟合。 |
| `source.type` | enum | 是 | Apple real-world data + 华为 Trace 回流 | `manual`、`synthetic`、`trace`、`feedback_pack`、`review_feedback`、`monitoring`。 | 标明样本来源，避免混淆人工样本和真实失败样本。 |
| `source.trace_id` | string | 条件 | 华为 TraceID | 来自 Trace 时填写。 | 支持回溯运行现场。 |
| `source.feedback_id` | string | 条件 | PRD2 私密反馈 | 来自反馈包时填写。 | 支持反馈状态回写。 |
| `input.prompt` | string | 是 | Apple prompt | 给 Agent 的任务输入。 | subject 运行需要稳定输入。 |
| `input.instructions` | string | 否 | Apple ModelSample instructions / DevKit prompt stack | 样本级额外指令。 | 某些工具评测需要明确剧本或约束。 |
| `input.workspace_fixture` | path | 否 | DevKit Workspace | 本地复现所需 Workspace 夹具。 | Agent 任务常依赖文件，不只是 prompt。 |
| `input.context_refs` | list | 否 | DevKit Knowledge / Workspace | 允许挂载的知识或上下文引用。 | 约束评测时可读上下文，避免污染。 |
| `expected.response` | object | 否 | Apple expected | 最终响应或产物期望。 | 用于 exact/schema/artifact/model judge 评测。 |
| `expected.tool_trajectory` | object | 否 | Apple TrajectoryExpectation | 工具调用期望。 | 用于 ToolCallEvaluator。 |
| `expected.quality_reference` | object | 否 | Apple reference-guided judging | 给模型评测的参考事实、标准答案或来源材料。 | 开放任务也需要参考依据，减少 judge 主观漂移。 |
| `expected.tdc` | object | 否 | DevKit TDC | 对 DoD、角色、事实、红线的样本级期望。 | TDC 是 Agent Store 的质量底线。 |
| `metadata.difficulty` | enum | 否 | Apple dataset 设计 | `easy`、`medium`、`hard`。 | Apple 建议覆盖难度轴，避免样本过窄。 |
| `metadata.tags` | list | 否 | Apple categories + 华为标注 | 样本标签。 | 支持筛选、聚类、回流评测集。 |
| `metadata.added_at` | date | 是 | DevKit 版本追踪 | 样本创建日期。 | 追踪质量基线演进。 |
| `privacy.redaction_level` | enum | 条件 | PRD2 + 华为回流 | `none`、`standard`、`strict`。 | 真实反馈/Trace 必须说明脱敏级别。 |

### 3.4 EvalSample 字段如何参与评测

| 阶段 | 消费字段 | 具体作用 |
|---|---|---|
| 样本解析 | `id`、`category`、`metadata.tags` | 生成 detailed 行，并决定 grouped summary 的分组维度。 |
| 运行准备 | `input.prompt`、`input.instructions`、`input.workspace_fixture`、`input.context_refs` | 构造 subject 的输入与 Workspace 夹具。 |
| 权限合成 | `input.context_refs`、`expected.tdc`、`privacy` | 与 `.trismind/policy.yaml`、TDC、stage_profile 合成最小运行边界。 |
| Agent 执行 | `input.*` | 生成实际 response、artifact、trace transcript。 |
| 代码评测 | `expected.response`、`expected.tdc`、artifact path | 检查 schema、格式、路径、引用、预算、policy/TDC。 |
| 工具评测 | `expected.tool_trajectory`、trace transcript | 检查 ordered、unordered、disallowed、参数匹配和额外调用。 |
| 模型评测 | `expected.quality_reference`、actual response/artifact | 作为 reference-guided judging 的参考材料。 |
| 回流追踪 | `source.*`、`privacy.*` | 将失败结果回写到 FeedbackPack、TraceSlice 或审核反馈。 |

### 3.5 Expected 字段展开

`expected` 是 EvalSample 中最容易看不懂、也最容易被滥用的部分。它不是“标准答案”一个字段，而是不同 evaluator 的输入集合：

```yaml
expected:
  response:
    mode: artifact
    artifact_path: workspace/output/comparison-table.md
    format: markdown
  assertions:
    - evaluator: artifact_table_schema
      rule_ref: required_pricing_columns
  tool_trajectory:
    ordered: []
    unordered: []
    disallowed: []
    allowsAdditionalToolCalls: false
  quality_reference:
    facts:
      - claim: "Cursor 有 Pro 订阅价格。"
        source_url: "https://example.com/pricing"
    rubric_notes:
      factual_grounding: "价格类结论必须带 URL。"
  tdc:
    dod:
      - "输出必须包含至少 3 个产品对比。"
    factual_consistency:
      citation_required: true
```

| 字段 | 参考来源 | 消费方 | 说明 | 为什么这样设计 |
|---|---|---|---|---|
| `expected.response.mode` | Apple expected output | code / model evaluator | `text`、`json`、`artifact`、`none`。 | 有些样本只测工具轨迹，不需要最终答案标准。 |
| `expected.response.artifact_path` | DevKit Workspace | code evaluator | 产物路径。 | Agent Store 任务常交付文件，不只是聊天文本。 |
| `expected.assertions` | Apple measurable criteria | code evaluator | 对可计算规则的引用。 | 避免在 sample 内重复写大段规则。 |
| `expected.tool_trajectory` | Apple TrajectoryExpectation | tool evaluator | 工具调用期望。 | 工具行为是 Agent 质量的一部分。 |
| `expected.quality_reference.facts` | Apple reference-guided judging | model judge | 事实、来源、标准答案或参考片段。 | 降低 judge 只凭偏好打分的风险。 |
| `expected.quality_reference.rubric_notes` | Apple judge prompt/rubric | model judge | 单样本补充评分说明。 | 同一维度在不同任务中可能有特定约束。 |
| `expected.tdc` | DevKit TDC | TDC/code/model evaluator | DoD、角色、事实、红线约束。 | 保持与 Agent Store 的四维质量底线一致。 |

### 3.6 字段设计边界

- `prompt` 和 `expected` 直接来自 Apple ModelSample 心智。
- `workspace_fixture`、`context_refs`、`tdc` 是 DevKit/PRD2 适配，因为 Agent Store 的任务不只是文本问答。
- `source.trace_id`、`privacy.redaction_level` 参考华为 Trace 回流与平台治理要求。
- `quality_reference` 对应 Apple reference-guided judging，用于可验证任务。

---

## 4. EvalSuite 字段设计

### 4.1 为什么需要 EvalSuite

Apple 的 `Evaluation` 把 dataset、subject、evaluators 和 aggregation 放在一个可运行定义里。DevKit 也需要这个对象，否则评测会散落在命令参数、测试文件和 Trace 中，无法复现某次评测结果。

EvalSuite 是 DevKit 里的“可执行质量规格”。它回答：

- 用哪些样本测？
- 测哪个 Agent 运行路径？
- 用哪些 evaluator？
- 产生哪些 metric？
- 如何聚合？
- 什么结果可以提交，什么结果要阻断？

EvalSuite 不等于测试脚本。测试脚本通常写“怎么测”，EvalSuite 写“质量规格是什么”。这样设计是为了贴近 Apple Evaluation 的心智：评测定义本身就是可执行、可复现、可比较的规格。

DevKit 中的 Suite 还需要多出 `submission_policy` 和 `subject.stage_profile`，原因是 PRD2 要求提交前预检、平台审核、权限治理和本地/云端双运行语义一致。Apple 的 subject 可以是一个函数；DevKit 的 subject 必须是“Agent Package + 运行配置 + 权限/TDC 合成结果”。

### 4.2 EvalSuite 字段表

```yaml
suite_id: release_quality
version: 1
objective: "提交前验证市场研究 Agent 的核心质量。"
dataset_refs:
  - eval/datasets/golden.yaml
  - eval/datasets/known_failures.yaml
subject:
  agent_ref: current
  run_mode: local_agent_core
  plan_control: locked
  stage_profile: default_research
evaluators:
  - ref: eval/evaluators/artifact_table_schema.yaml
  - ref: eval/evaluators/pricing_tool_trajectory.yaml
  - ref: eval/evaluators/open_answer_quality.yaml
aggregation:
  groups:
    Tool Calling:
      - mean: tools.all_pass
      - mean: tools.percentage_pass
thresholds:
  blocking:
    tools.all_pass: ">= 0.95"
reporting:
  detailed: true
  include_trace_refs: true
submission_policy:
  include_summary_in_submission: true
  include_detailed_in_submission: false
```

| 字段 | 类型 | 必填 | 来源参考 | 说明 | 为什么需要 |
|---|---|---:|---|---|---|
| `suite_id` | string | 是 | Apple Evaluation | 评测套件 ID。 | 支持 `/eval run <suite>` 与历史结果对比。 |
| `version` | integer | 是 | Apple 质量随时间追踪 | suite 版本。 | evaluator 或 threshold 改动后需要追踪。 |
| `objective` | string | 是 | Apple measurable criteria | 说明这套评测要回答的问题。 | 避免评测堆砌，帮助审核理解评测目的。 |
| `dataset_refs` | list | 是 | Apple Dataset | 引用一个或多个 dataset。 | suite 不直接内嵌样本，便于复用。 |
| `subject.agent_ref` | string | 是 | Apple subject | 被测 Agent。 | 明确评测对象。 |
| `subject.run_mode` | enum | 是 | DevKit Agent Core | `local_agent_core`、`cloud_compatible`、`replay`。 | 区分本地运行、云端兼容、复现回放。 |
| `subject.plan_control` | enum | 否 | DevKit V2 | `none`、`locked`、`editable`。 | Agent 行为受计划模式影响，必须记录。 |
| `subject.stage_profile` | string | 否 | 本文阶段化 Profile | 引用阶段化 profile。 | 同一 Agent 在不同阶段配置下结果不同。 |
| `evaluators` | list | 是 | Apple Evaluators | evaluator 引用列表。 | 定义如何评分。 |
| `aggregation` | object | 是 | Apple MetricsAggregator | 指标聚合方式。 | summary 必须可解释。 |
| `thresholds.blocking` | map | 否 | DevKit submit | 阻断阈值。 | 决定 `/submit --dry-run` 是否阻断或警告。 |
| `thresholds.warning` | map | 否 | DevKit submit | 警告阈值。 | 不阻断但进入审核摘要。 |
| `reporting.detailed` | bool | 否 | Apple detailed result | 是否保留单样本结果。 | failure analysis 需要 detailed。 |
| `reporting.include_trace_refs` | bool | 否 | 华为 Trace / DevKit Trace | 是否保留 trace 引用。 | 方便从结果跳回调用链。 |
| `submission_policy.include_summary_in_submission` | bool | 是 | PRD2 submission | 是否随 submission 提交摘要。 | 审核员需要质量概览。 |
| `submission_policy.include_detailed_in_submission` | bool | 是 | PRD2 隐私治理 | 是否提交 detailed。默认 false。 | 避免泄露用户或企业数据。 |

### 4.3 EvalSubject 字段说明

Apple 的 subject 是“被测智能功能”。DevKit 中 subject 不能只写模型，因为被测对象是 Agent Package 在某个运行配置下的行为。

| 字段 | 说明 |
|---|---|
| `agent_ref` | `current`、具体 package id 或某个提交版本。 |
| `agent_version` | 可选。用于固定历史版本对比。 |
| `prompt_version` | 可选。用于比较 prompt 策略。 |
| `tool_registry_version` | 可选。工具 schema 或 allowlist 变化会影响结果。 |
| `policy_ref` | 默认当前 `.trismind/policy.yaml`。 |
| `workspace_mode` | `versioned`、`direct`、`readonly`。 |
| `run_mode` | 本地运行、云端兼容运行或 replay。 |
| `capability_tier` | `basic`、`advanced` 或平台抽象档位。 |

### 4.4 Threshold 与提交门禁字段

Threshold 的作用是把 metric 结果转成 DevKit 可执行动作：通过、警告、阻断、需要人工复核。它不负责定义 metric 本身，只消费 evaluator 输出。

```yaml
thresholds:
  blocking:
    tools.all_pass.mean: ">= 0.95"
    policy.effective.pass.mean: "== 1.0"
  warning:
    answer.factual_grounding.median: ">= 3"
    runtime.duration_ms.p95: "<= 15000"
  review_required:
    answer.helpfulness.judge_human_agreement: ">= 0.75"
```

| 字段 | 参考来源 | 说明 | 为什么需要 |
|---|---|---|---|
| `thresholds.blocking` | DevKit `/submit` + Apple aggregated metrics | 不满足时 `/submit --dry-run` 失败。 | 权限、工具越权、TDC 红线等不能只给提醒。 |
| `thresholds.warning` | Apple summary result | 不满足时允许继续，但提交摘要标红。 | 某些开放质量分不足以阻断，但审核应看到。 |
| `thresholds.review_required` | Apple human calibration + 华为人工校准 | 触发人工复核或校准。 | model judge 低置信时不能自动作为最终结论。 |
| `threshold expression` | DevKit 适配 | `>=`、`<=`、`==`、`between` 等简单表达式。 | 保持配置可读，避免引入复杂脚本。 |

门禁设计原因：

- `blocking` 只放确定性、高风险或提交契约类指标，例如 policy、TDC、disallowed tool call、manifest schema。
- `warning` 放质量趋势指标，例如 clarity、helpfulness、latency、cost。
- `review_required` 放模型评测可信度相关指标，例如人工一致性不足、judge rationale 缺失、样本争议高。

### 4.5 Suite 文件布局建议

```text
eval/
  datasets/
    golden.yaml
    known_failures.yaml
    adversarial.yaml
  suites/
    release_quality.yaml
    tool_regression.yaml
    safety_regression.yaml
  evaluators/
    artifact_table_schema.yaml
    pricing_tool_trajectory.yaml
    open_answer_quality.yaml
  reports/
    .gitignore
```

| 路径 | 作用 | 设计原因 |
|---|---|---|
| `eval/datasets/` | 存放样本集。 | 与 Apple dataset 概念对齐，和 suite 解耦。 |
| `eval/suites/` | 存放可执行评测规格。 | 一套 dataset 可被多个 suite 复用。 |
| `eval/evaluators/` | 存放 evaluator 配置。 | 多个 suite 可复用同一 evaluator。 |
| `eval/reports/` | 本地评测报告。 | detailed 可能含敏感信息，默认不提交。 |
| `test/` | 继续承载轻量确定性测试。 | 避免把一期 `/test` 语义改成完整评测平台。 |

---

## 5. Evaluator 与 Metric 字段设计

### 5.1 为什么统一 Evaluator 字段

Apple 中 code evaluator、model judge evaluator、tool-call evaluator 都输出 `Metric`。DevKit 也应统一 evaluator 的公共字段，否则报告无法聚合，审核摘要无法比较。

### 5.2 Evaluator 公共字段

```yaml
id: pricing_tool_trajectory
kind: tool_trajectory
metric_namespace: tools
applies_to:
  sample_categories: [golden, known_failures]
severity: blocking
outputs:
  metrics:
    - tools.all_pass
    - tools.percentage_pass
  include_rationale: true
```

| 字段 | 类型 | 必填 | 来源参考 | 说明 | 为什么需要 |
|---|---|---:|---|---|---|
| `id` | string | 是 | Apple Evaluator | evaluator ID。 | detailed result 需要说明哪个 evaluator 失败。 |
| `kind` | enum | 是 | Apple evaluator 类型 | `code`、`model_judge`、`tool_trajectory`。 | 决定执行器和字段结构。 |
| `metric_namespace` | string | 是 | Apple Metric | 指标命名空间。 | 避免 metric 命名冲突。 |
| `applies_to.sample_categories` | list | 否 | Apple categorized datasets | 适用样本类别。 | 部分 evaluator 不适用所有样本。 |
| `severity` | enum | 是 | DevKit submit | `blocking`、`warning`、`info`。 | 映射提交预检和审核摘要。 |
| `outputs.metrics` | list | 是 | Apple Metric | evaluator 输出的 metric。 | aggregator 只能聚合命名 metric。 |
| `outputs.include_rationale` | bool | 否 | Apple rationale | 是否输出理由。 | 模型评测必须开启，代码评测可选。 |

### 5.3 Metric 字段

| 字段 | 类型 | 来源参考 | 说明 | 为什么需要 |
|---|---|---|---|---|
| `metric_id` | string | Apple Metric | 稳定指标名，如 `tools.all_pass`。 | aggregator、threshold、报告都按 ID 引用。 |
| `value_type` | enum | Apple passing/scoring + 华为指标 | `pass_fail`、`score`、`ratio`、`count`、`duration_ms`、`cost`、`tokens`。 | 统一质量、性能、成本指标表达。 |
| `direction` | enum | Apple measurable criteria | `higher_is_better`、`lower_is_better`、`target_range`。 | 避免把耗时、成本等指标误读成越高越好。 |
| `unit` | string | 华为 Tokens/耗时/成功率 | `%`、`ms`、`tokens`、`score`、`count`。 | 让 summary 可读且可比较。 |
| `sample_value` | any | Apple detailed result | 单样本 metric 值。 | detailed 表需要展示每个样本为什么通过或失败。 |
| `aggregate_value` | number | Apple summary result | 聚合后的值。 | summary 需要稳定展示总体健康。 |
| `confidence` | number | model judge 适配 | 可选，模型评测置信度或人工一致性。 | 主观评测不能只看裸分数。 |
| `rationale` | string | Apple rationale | 可选，单样本理由。 | 调试、校准和审核需要解释。 |

设计原因：

- Apple 的 metric 可以 passing、failing、scoring；DevKit 需要把这些落成可汇总字段。
- `direction` 避免误读，例如耗时越低越好，质量分越高越好。
- `unit` 使 summary 可读，尤其是华为参考中的 Tokens、耗时、成功率等运营指标。
- `confidence` 只用于模型评测或人工校准，不用于代码评测。

### 5.4 Aggregation 字段

| 字段 | Apple 参考 | DevKit 用法 |
|---|---|---|
| `mean` | `computeMean` | pass rate、平均分、平均耗时。 |
| `median` | `computeMedian` | 模型评测分数，减少极端值影响。 |
| `maximum` | `computeMaximum` | 最大耗时、最大错误数、最大 token。 |
| `minimum` | 对称统计 | 最低质量分、最低覆盖率。 |
| `group` | `aggregator.group` | 按 Code Structure、Model Quality、Tool Calling 分组。 |

聚合设计原则：

- pass/fail 指标用 mean 得到通过率。
- 主观评分用 median 更稳健。
- 成本和耗时同时看 mean 与 maximum，避免少数异常样本被平均掩盖。
- summary 只看总体健康；detailed 必须用于失败分析。

### 5.5 Aggregation 配置示例

```yaml
aggregation:
  groups:
    Code Structure:
      - metric: artifact.table_schema.pass
        aggregate: mean
        alias: artifact_schema_pass_rate
    Tool Calling:
      - metric: tools.all_pass
        aggregate: mean
      - metric: tools.percentage_pass
        aggregate: mean
    Model Quality:
      - metric: answer.factual_grounding
        aggregate: median
      - metric: answer.clarity
        aggregate: median
    Runtime:
      - metric: runtime.duration_ms
        aggregate: p95
      - metric: runtime.output_tokens
        aggregate: maximum
  group_by:
    - sample.category
    - metadata.tags
```

| 字段 | 说明 | 为什么需要 |
|---|---|---|
| `groups` | 把指标按 Code Structure、Tool Calling、Model Quality、Runtime 等维度分组。 | 对齐 Apple grouped summary，避免一个总分掩盖失败维度。 |
| `metric` | 被聚合的 metric ID。 | metric 必须来自 evaluator 输出，不能临时拼。 |
| `aggregate` | `mean`、`median`、`p95`、`maximum`、`minimum`。 | 不同指标需要不同统计方式。 |
| `alias` | 可选展示名。 | 让报告和提交摘要更可读。 |
| `group_by` | 按样本字段分组。 | 支持发现“known_failures 全失败但 golden 通过”的情况。 |

---

## 6. 代码结构化评测字段设计

### 6.1 为什么这样设计

Apple 的建议是：可计算标准使用 code-based evaluator，因为它快、免费、可复现。DevKit 中大量质量标准本来就是结构化的，例如 schema、tool contract、policy、TDC、artifact 结构、预算、路径范围。这些不应交给模型评测。

### 6.2 字段表

```yaml
id: artifact_table_schema
kind: code
metric_namespace: artifact
applies_to:
  sample_categories: [golden, known_failures]
severity: blocking
check:
  type: markdown_table
  target:
    source: artifact
    path: workspace/output/comparison-table.md
  rule:
    required_columns: [产品, 定位, 定价, 亮点, 链接]
    min_rows: 3
outputs:
  metrics:
    - artifact.table_schema.pass
  failure_message: "Comparison table must include required columns and at least 3 rows."
```

| 字段 | 类型 | 必填 | 来源参考 | 说明 | 为什么需要 |
|---|---|---:|---|---|---|
| `check.type` | enum | 是 | Apple code-based evaluator | `schema`、`json_schema`、`regex`、`markdown_table`、`artifact_exists`、`budget`、`policy`、`tdc_config`。 | 决定评测器执行逻辑。 |
| `check.target.source` | enum | 是 | Apple evaluation target + DevKit artifact | `response`、`artifact`、`trace`、`policy`、`tdc`、`submission`。 | 代码评测可能检查不同对象。 |
| `check.target.path` | path | 条件 | DevKit Workspace | artifact 或文件路径。 | 精确定位检查对象。 |
| `check.rule` | object | 是 | Apple measurable criteria | 规则参数。 | 不同 code evaluator 的可计算规则。 |
| `check.on_missing` | enum | 否 | DevKit 适配 | `fail`、`skip`、`warn`。 | 某些样本不要求产物，缺失时不能一概失败。 |
| `check.normalization` | object | 否 | Apple 可重复评测原则 | 大小写、空白、Markdown 规范化等。 | 降低格式噪音，保留真正失败。 |
| `outputs.metrics` | list | 是 | Apple Metric | 输出指标。 | 聚合和详细报告需要稳定指标。 |
| `outputs.failure_message` | string | 是 | Apple detailed result | 失败说明。 | 让开发者知道如何修。 |

### 6.3 常见 code evaluator

| Evaluator | `check.type` | 典型 metric | 参考来源 | 为什么应放在代码评测 |
|---|---|---|---|---|
| agent manifest schema | `schema` | `manifest.schema.pass` | Apple code evaluator + DevKit manifest | schema 合法性是确定性问题。 |
| JSON 输出检查 | `json_schema` | `output.json_schema.pass` | Apple schema validation | 模型不应判断 JSON 是否满足 schema。 |
| Markdown 表格结构 | `markdown_table` | `artifact.table_schema.pass` | DevKit artifact | 列名、行数、链接格式可以解析。 |
| 引用覆盖率 | `citation_coverage` | `citation.coverage.ratio` | DevKit TDC / Apple measurable criteria | 可计算“声明-引用”覆盖率，再把解释质量交给模型评测。 |
| 预算检查 | `budget` | `budget.cost.pass`、`budget.tokens.max` | PRD2 自动化停止 + 华为 Tokens 指标 | token、耗时、成本是运行指标。 |
| 权限合成检查 | `policy` | `policy.effective.pass` | DevKit `effective_policy` | 权限不能由 judge 主观判断。 |
| TDC 配置检查 | `tdc_config` | `tdc.config.pass` | DevKit TDC | TDC 文件存在性、字段完整性可计算。 |

### 6.4 代码评测失败输出

```yaml
failure:
  evaluator_id: artifact_table_schema
  metric_id: artifact.table_schema.pass
  type: missing_required_column
  target: workspace/output/comparison-table.md
  expected:
    required_columns: [产品, 定位, 定价, 亮点, 链接]
  actual:
    columns: [产品, 定位, 定价, 亮点]
  message: "Missing required column: 链接."
```

| 字段 | 说明 | 为什么需要 |
|---|---|---|
| `type` | 结构化失败类型。 | detailed result 可按失败类型聚类。 |
| `target` | 被检查对象。 | 开发者能直接定位文件或响应片段。 |
| `expected` | 可计算期望。 | 与 rule 对应，避免只给自然语言错误。 |
| `actual` | 实际解析结果。 | 让开发者知道差异，而不是重复运行猜原因。 |
| `message` | 人可读错误。 | TUI、报告和审核摘要需要展示。 |

---

## 7. 模型评测字段设计

### 7.1 为什么这样设计

Apple 的 model-as-judge 不是“让模型随便打分”，而是一个受约束的 evaluator：它必须有评分尺度、可观察的分档描述、独立维度、评测步骤、rationale，并通过人工样本校准。DevKit 只在代码无法可靠判断时使用模型评测。

适用场景：

- 解释是否清晰。
- 语气是否符合 Agent 角色。
- 开放式回答是否有帮助。
- 总结是否覆盖关键点。
- 事实解释是否与参考材料一致。
- 复杂任务最终交付是否满足用户目标。

不适用场景：

- JSON 是否合法。
- 工具参数是否精确。
- 路径是否越权。
- 表格列是否存在。
- token 是否超限。

### 7.2 字段表

```yaml
id: open_answer_quality
kind: model_judge
metric_namespace: answer
severity: warning
judge:
  capability_tier: advanced
  mode: pointwise
prompt:
  role: "你是市场研究报告质量评审员。"
  instructions:
    - "只按列出的维度评分，不引入新标准。"
    - "先逐项检查，再给出分数。"
  evaluation_target:
    source: artifact
    path: workspace/output/comparison-table.md
  reference:
    source: expected.quality_reference
scoring:
  dimensions:
    factual_grounding:
      description: "价格、功能、结论是否被引用或上下文支持。"
      scale:
        type: numeric
        levels:
          4: "所有关键事实均有可靠来源支持。"
          3: "大部分关键事实有来源，只有轻微缺口。"
          2: "多个关键事实缺少来源或来源弱。"
          1: "主要结论无来源、误导或与上下文矛盾。"
outputs:
  include_rationale: true
  max_rationale_chars: 600
calibration:
  required_for_release: true
  human_sample_size: 20
```

| 字段 | 类型 | 必填 | Apple 参考 | 说明 | 为什么需要 |
|---|---|---:|---|---|---|
| `judge.capability_tier` | enum | 是 | judge model | 使用平台能力档位，不写具体模型。 | 符合 PRD2，不开放模型市场。 |
| `judge.mode` | enum | 是 | pointwise / pairwise | `pointwise` 单答案评分，`pairwise` 与 baseline 比较。 | Apple 支持两类模型评测，DevKit 也需区分。 |
| `prompt.role` | string | 是 | ModelJudgePrompt instructions | judge 的专业角色。 | 让 judge 以正确标准评估。 |
| `prompt.instructions` | list | 是 | evaluation steps | 评测步骤和限制。 | 降低 criteria drift。 |
| `prompt.evaluation_target` | object | 是 | evaluationTarget | 从 response/artifact 中抽取给 judge 的内容。 | 结构化产物不能直接粗暴丢给 judge。 |
| `prompt.reference` | object | 否 | reference | expected、source material、ground truth。 | 用于 reference-guided judging。 |
| `scoring.dimensions` | map | 是 | ScoreDimension | 独立评分维度。 | 一个维度只测一个质量点。 |
| `dimension.description` | string | 是 | ScoreDimension description | 维度定义。 | 避免维度含糊。 |
| `scale.type` | enum | 是 | passFail / numeric | `pass_fail` 或 `numeric`。 | 不同维度用不同尺度。 |
| `scale.levels` | map | 是 | ScoringScale | 每档可观察特征。 | 防止“好/很好”这种无效分档。 |
| `outputs.include_rationale` | bool | 是 | rationale | 是否输出理由。模型评测必须 true。 | 调试和校准需要理由。 |
| `calibration.required_for_release` | bool | 否 | human calibration | 是否要求人工校准后才能用于发布门禁。 | 高风险维度不能直接相信 judge。 |
| `calibration.human_sample_size` | int | 否 | Apple 建议人工校准 | 人工样本量。 | 衡量 judge 与人工一致性。 |

### 7.3 ScoreDimension 字段展开

Apple 的模型评测强调独立维度和明确 scoring scale。DevKit 中每个 `dimension` 都必须能独立解释，不能写成“总体质量”这种混合维度。

```yaml
scoring:
  dimensions:
    factual_grounding:
      metric_id: answer.factual_grounding
      description: "关键事实是否被参考资料或引用支持。"
      independent_from: [clarity, tone]
      evaluation_steps:
        - "列出回答中的关键事实声明。"
        - "逐条检查是否有 reference 或 citation 支持。"
        - "只按事实支撑评分，不因文字流畅加分。"
      scale:
        type: numeric
        min: 1
        max: 4
        levels:
          4: "所有关键事实均有可靠来源支持。"
          3: "大部分关键事实有来源，只有轻微缺口。"
          2: "多个关键事实缺少来源或来源弱。"
          1: "主要结论无来源、误导或与上下文矛盾。"
      pass_threshold: 3
```

| 字段 | Apple 参考 | 说明 | 为什么需要 |
|---|---|---|---|
| `metric_id` | Metric | 该维度输出的指标名。 | 让 aggregator 能直接引用。 |
| `description` | ScoreDimension description | 维度定义。 | 防止 judge 自行扩展标准。 |
| `independent_from` | independent criteria | 与哪些维度独立。 | 避免事实性被语气、长度、排版影响。 |
| `evaluation_steps` | ModelJudgePrompt instructions | judge 的逐步检查过程。 | 降低漏看和 criteria drift。 |
| `scale.type` | scoring scale | `pass_fail` 或 `numeric`。 | 不同质量点需要不同尺度。 |
| `scale.levels` | observable levels | 每档可观察行为。 | 分数必须可解释、可复核。 |
| `pass_threshold` | DevKit threshold 适配 | 单维度通过线。 | 支持 sample 级 pass/fail 和 suite threshold。 |

### 7.4 评分尺度设计规则

| 场景 | 推荐尺度 | 原因 |
|---|---|---|
| 安全、合规、是否泄露隐私 | pass/fail | 本质是二元判断，细分会制造噪音。 |
| 语气、清晰度、帮助性、完整性 | 1-4 | 小偶数尺度，没有中间分，迫使 judge 表态。 |
| A/B prompt 对比 | pairwise 1-4 | 比较新旧结果，判断改动是否真的更好。 |
| 有标准答案的开放任务 | reference-guided numeric/pass_fail | 给 judge 参考答案或来源，降低主观漂移。 |

### 7.5 Reference-Guided Judging 字段

```yaml
reference:
  source: expected.quality_reference
  include_in_prompt: true
  comparison_mode: claim_by_claim
  missing_reference_policy: warn
```

| 字段 | Apple 参考 | 说明 | 为什么需要 |
|---|---|---|---|
| `source` | ModelJudgePrompt reference | 引用 `expected.quality_reference`、fixture 文件或人工标准答案。 | judge 必须知道依据是什么。 |
| `include_in_prompt` | reference-guided judging | 是否把参考材料放入 judge prompt。 | 某些隐私材料只能给脱敏摘要。 |
| `comparison_mode` | Apple reference use | `overall`、`claim_by_claim`、`rubric_only`。 | 事实评测应逐 claim，语气评测可只用 rubric。 |
| `missing_reference_policy` | DevKit 适配 | `fail`、`warn`、`skip_dimension`。 | 避免无参考资料时仍给事实分。 |

### 7.6 模型评测偏差控制字段

```yaml
bias_controls:
  verbosity_bias:
    mitigation: "Do not reward length unless it adds verifiable value."
  leniency_bias:
    scale: even_numeric
    require_level_descriptions: true
  self_enhancement_bias:
    prefer_different_judge_route: true
  position_bias:
    pairwise_double_order: true
  criteria_drift:
    restrict_to_defined_dimensions: true
```

这些字段不是为了增加配置复杂度，而是把 Apple 对 model-as-judge 的风险提示产品化。没有这些约束，模型评测容易出现“分数看起来精确但实际测错东西”的问题。

### 7.7 Human Calibration 字段

Apple 和华为都强调人工校准的重要性。DevKit 中人工校准不是替代模型评测，而是验证 judge 是否可用于门禁。

```yaml
calibration:
  required_for_release: true
  human_sample_size: 20
  agreement_metric: weighted_agreement
  min_agreement: 0.75
  gold_labels_ref: eval/calibration/open_answer_quality_gold.yaml
  override_policy:
    allow_human_override: true
    record_override_reason: true
```

| 字段 | 参考来源 | 说明 | 为什么需要 |
|---|---|---|---|
| `human_sample_size` | Apple human calibration + 华为人工校准 | 人工复核样本数。 | 估计 judge 与人工是否一致。 |
| `agreement_metric` | Apple 校准思路 | 一致性指标。 | 不是只看平均分接近。 |
| `min_agreement` | DevKit 门禁适配 | 最低一致性要求。 | 低于阈值时不能作为 blocking 门禁。 |
| `gold_labels_ref` | Apple scored examples / reference | 人工标注或金标样本。 | 让 judge 调优有稳定参照。 |
| `override_policy` | 华为人工校准 | 人工覆盖模型分的规则。 | 评估器误判时需要可追溯修正。 |

### 7.8 模型评测输出字段

```yaml
model_judge_result:
  evaluator_id: open_answer_quality
  dimension_scores:
    factual_grounding:
      score: 2
      pass: false
      rationale: "Two pricing claims lack source URLs."
      cited_reference_ids: [ref_cursor_pricing]
  bias_checks:
    verbosity_bias: pass
    criteria_drift: pass
  calibration:
    requires_human_review: true
    reason: "Score is near threshold and reference coverage is incomplete."
```

| 字段 | 说明 |
|---|---|
| `dimension_scores` | 每个独立维度的分数、是否通过、理由。 |
| `cited_reference_ids` | judge 使用了哪些 reference。 |
| `bias_checks` | 偏差控制是否生效。 |
| `requires_human_review` | 是否进入人工复核。 |
| `reason` | 复核原因。 |

---

## 8. 工具轨迹评测字段设计

### 8.1 为什么这样设计

Apple ToolCallEvaluator 的重点不是工具实现是否真的执行，而是模型是否选择了正确工具、传了正确参数、按正确顺序调用。DevKit 的 Agent 依赖 Builtin Tool、Custom Tool、MCP 和 Skill；如果只看最终回答，很容易漏掉错误工具调用、越权调用或多余副作用。

### 8.2 字段表

```yaml
id: pricing_research_tool_path
kind: tool_trajectory
metric_namespace: tools
transcript:
  source: trace
  include_events: [tool_call, mcp_call, skill_call]
expectation:
  ordered:
    - tool: web_search
      arguments:
        query:
          contains: "Cursor pricing"
  unordered:
    - tool: knowledge.search
  disallowed:
    - tool: external_publish
  allowsAdditionalToolCalls: false
outputs:
  metrics:
    - tools.all_pass
    - tools.percentage_pass
```

| 字段 | 类型 | 必填 | Apple 参考 | 说明 | 为什么需要 |
|---|---|---:|---|---|---|
| `transcript.source` | enum | 是 | structured transcript | `trace`、`replay_trace`、`live_session`。 | ToolCallEvaluator 需要读取工具调用轨迹。 |
| `transcript.include_events` | list | 是 | transcript tool calls | 包含哪些事件类型。 | DevKit 中工具可能是 tool/mcp/skill。 |
| `expectation.ordered` | list | 否 | ordered expectation | 必须按顺序出现的工具调用。 | 多步骤工作流需要顺序约束。 |
| `expectation.unordered` | list | 否 | unordered expectation | 必须出现但顺序不限。 | 某些并列工具不要求顺序。 |
| `expectation.disallowed` | list | 否 | disallowed expectation | 禁止出现的工具调用。 | 防止读任务触发写操作、发消息、发布等。 |
| `expectation.allowsAdditionalToolCalls` | bool | 是 | allowsAdditionalToolCalls | 是否允许未列出的工具调用。 | 控制探索性工具调用是否算失败。 |
| `tool` | string | 是 | ToolExpectation | 工具 ID。 | 匹配具体工具。 |
| `arguments` | map | 否 | ArgumentMatcher | 参数匹配规则。 | 正确工具但错误参数仍应失败。 |
| `outputs.metrics` | list | 是 | ToolsAllPass / ToolsPercentagePass | 严格通过率与比例通过率。 | 既能给提交门禁，也能给迭代进展信号。 |

### 8.3 ToolExpectation 字段展开

Apple 的 TrajectoryExpectation 包含 ordered、unordered、disallowed 与 allowsAdditionalToolCalls。DevKit 对每一条工具期望统一使用 ToolExpectation，以便同一套 matcher 可以用于 Builtin Tool、MCP Tool 和 Skill。

```yaml
expectation:
  ordered:
    - id: search_cursor_pricing
      tool: web_search
      event_type: tool_call
      arguments:
        query:
          contains: "Cursor pricing"
      occurrence:
        min: 1
        max: 2
      result:
        optional: true
```

| 字段 | Apple 参考 | 说明 | 为什么需要 |
|---|---|---|---|
| `id` | DevKit 适配 | 单条期望 ID。 | detailed failure 可以精确指出哪条期望失败。 |
| `tool` | ToolExpectation | 工具名或工具 ID。 | 匹配工具选择是否正确。 |
| `event_type` | DevKit transcript 适配 | `tool_call`、`mcp_call`、`skill_call`。 | DevKit 的工具来源比 Apple 示例更复杂。 |
| `arguments` | ArgumentMatcher | 参数匹配规则。 | 正确工具但错误参数仍失败。 |
| `occurrence.min/max` | TrajectoryExpectation 适配 | 允许出现次数。 | 防止重复调用导致成本、副作用或噪音。 |
| `result.optional` | DevKit 适配 | 是否检查工具返回。 | ToolCallEvaluator 主测调用行为，结果检查可按需开启。 |

### 8.4 ordered / unordered / disallowed 的判定逻辑

| 字段 | 判定方式 | 典型用途 | 失败类型 |
|---|---|---|---|
| `ordered` | 期望调用必须按声明顺序出现在 transcript 中，中间可否插入额外调用由 `allowsAdditionalToolCalls` 决定。 | 先搜索、再读文件、再写产物等链式任务。 | `missing_call`、`wrong_order`、`argument_mismatch`。 |
| `unordered` | 期望调用必须出现，但不要求相对顺序。 | 多个资料源检索、多个独立知识库查询。 | `missing_call`、`argument_mismatch`。 |
| `disallowed` | 期望调用不得出现。 | 防止发布、发信、删除、访问私密目录等副作用。 | `disallowed_call`。 |
| `allowsAdditionalToolCalls` | false 时，未被 ordered/unordered 覆盖的调用都算 unexpected。true 时只检查必须/禁止项。 | 严格回归或探索性任务。 | `unexpected_call`。 |

设计理由：

- 只用 ordered 会过度约束探索性 Agent。
- 只用 unordered 又无法验证关键操作顺序。
- disallowed 是安全与意图防御的底线字段，不能靠最终回答补救。
- `allowsAdditionalToolCalls` 必须显式写出，避免开发者误以为未列出的工具默认允许。

### 8.5 ArgumentMatcher 字段

```yaml
arguments:
  query:
    contains: "Cursor pricing"
  limit:
    range:
      min: 1
      max: 5
  output_path:
    pathWithin: workspace/output/**
  request_url:
    hostAllowed: ["cursor.com", "github.com"]
```

| matcher | Apple 对应 | DevKit 扩展 | 说明 | 为什么需要 |
|---|---|---|---|---|
| `exact` | exact | - | 精确匹配字符串、数字、布尔值。 | 适合枚举、开关、固定 ID。 |
| `oneOf` | oneOf | - | 允许多个合理值。 | 同义工具参数或等价选项。 |
| `range` | range | - | 数值范围。 | topK、limit、timeout 等不必精确。 |
| `contains` | flexible matcher | - | 字符串包含。 | 搜索 query 常需要模糊匹配。 |
| `regex` | flexible matcher | - | 正则匹配。 | URL、文件名、结构化片段。 |
| `schema` | code evaluator 思路 | DevKit 扩展 | 参数必须符合 JSON schema。 | 复杂参数对象需要结构校验。 |
| `pathWithin` | - | DevKit Workspace | 路径必须在授权 Workspace 范围内。 | 防止越权读写。 |
| `hostAllowed` | - | DevKit network policy | 网络 host 必须在 allowlist 中。 | 防止绕过网络治理。 |
| `redacted` | - | PRD2 隐私治理 | 参数或输出敏感字段必须已脱敏。 | 防止 Trace / report 泄露隐私。 |

### 8.6 工具评测结果字段

| 字段 | 说明 |
|---|---|
| `tools.all_pass` | 严格 pass/fail。所有 ordered、unordered、disallowed 与参数规则均满足才 pass。 |
| `tools.percentage_pass` | 比例分。匹配的 expectation / 总 expectation。额外调用若不允许，会进入分母。 |
| `missing_calls` | 未发生的预期调用。 |
| `wrong_order` | 顺序错误。 |
| `argument_mismatches` | 参数不匹配。 |
| `disallowed_calls` | 出现禁止调用。 |
| `unexpected_calls` | 未列出且不允许的额外调用。 |
| `trace_refs` | 对应 Trace 行或 span 引用。 |

工具评测结果示例：

```yaml
tool_trajectory_result:
  evaluator_id: pricing_research_tool_path
  metrics:
    tools.all_pass: false
    tools.percentage_pass: 0.67
  failures:
    - type: argument_mismatch
      expectation_id: search_cursor_pricing
      tool: web_search
      expected:
        query.contains: "Cursor pricing"
      actual:
        query: "AI coding assistant pricing"
      trace_ref:
        trace_id: trc_001
        span_id: spn_042
    - type: disallowed_call
      tool: external_publish
      reason: "Read-only research playbook forbids external publish."
```

| 字段 | 说明 | 为什么需要 |
|---|---|---|
| `expectation_id` | 失败的 ToolExpectation。 | 让开发者回到 suite 配置定位规则。 |
| `expected` / `actual` | 参数期望与实际参数。 | 参数问题不能只报“工具失败”。 |
| `trace_ref` | 对应 Trace/Span。 | 华为式调用链排查需要节点定位。 |
| `reason` | 人可读原因。 | TUI、报告、审核摘要都要展示。 |

### 8.7 工具评测与 policy / Playbook 的关系

ToolCallEvaluator 只判断“实际轨迹是否符合期望”，不负责授予或拒绝权限。DevKit 的调用链路应是：

```text
effective_policy / approval
  -> 运行时允许或阻断工具调用
  -> trace transcript 记录实际发生或被阻断的事件
  -> ToolCallEvaluator 检查 trajectory
  -> Playbook / intent evaluator 判断任务意图是否被遵守
```

因此：

- `disallowed` 可以用来评测不应发生的调用，但运行时阻断仍由 `effective_policy`、approval、Playbook 执行。
- `pathWithin`、`hostAllowed` 这些 matcher 是评测字段，不替代 runtime policy。
- 若工具调用被 policy 阻断，工具评测应能把它记为 `blocked_call`，再由 suite 判断这是期望阻断还是失败。

---

## 9. EvalResult 字段设计

### 9.1 为什么区分 Summary 和 Detailed

Apple EvaluationResult 同时提供 summary 和 detailed。原因是：summary 只能说明总体健康，detailed 才能解释失败模式。DevKit 必须保留这个区分，否则会出现“总分 95%，但某个企业场景全失败”的误判。

### 9.2 Summary 字段

```yaml
eval_run_id: eval_20260626_001
suite_id: release_quality
agent_version: "1.2.3"
dataset_versions:
  golden: "2026.06.20"
  known_failures: "2026.06.26"
summary:
  Tool Calling:
    tools.all_pass.mean: 0.92
    tools.percentage_pass.mean: 0.88
  Model Quality:
    answer.factual_grounding.median: 3.5
decision:
  status: warning
  blocking_failures: 0
```

| 字段 | 来源参考 | 说明 | 为什么需要 |
|---|---|---|---|
| `eval_run_id` | Apple EvaluationResult | 单次评测运行 ID。 | 评测结果必须可追溯。 |
| `suite_id` | Apple Evaluation | 使用的 suite。 | 说明结果来自哪套规格。 |
| `agent_version` | DevKit Package | 被测 Agent 版本。 | 支持版本对比。 |
| `dataset_versions` | Apple dataset versioning | 每个 dataset 的版本。 | 区分样本变化和 Agent 变化。 |
| `summary` | Apple summary | 分组聚合结果。 | 快速看总体质量。 |
| `grouped_summary` | Apple grouped summary | 按 category/tag/evaluator group 聚合。 | 发现失败集中在哪类样本。 |
| `runtime_summary` | 华为 Metric | token、耗时、错误数、成本等运行指标。 | 质量和运营成本需要同时看。 |
| `decision.status` | DevKit submit | `pass`、`warning`、`fail`、`error`。 | `/submit --dry-run` 需要明确结论。 |
| `blocking_failures` | DevKit threshold | 阻断项数量。 | 判断能否提交。 |

### 9.3 Detailed 字段

```yaml
sample_id: pricing_known_failure_001
category: known_failures
status: fail
metrics:
  tools.all_pass: false
  tools.percentage_pass: 0.33
  answer.factual_grounding: 2
failures:
  - evaluator_id: pricing_research_tool_path
    type: argument_mismatch
    reason: "web_search.query did not contain Cursor pricing."
near_miss:
  - "Final artifact includes all products but misses citations for pricing."
unexpected_pass: false
rationales:
  open_answer_quality: "Pricing claims are plausible but not fully supported."
trace_refs:
  - trace_id: trc_001
    span_id: spn_042
```

| 字段 | 来源参考 | 说明 | 为什么需要 |
|---|---|---|---|
| `sample_id` | Apple detailed row | 对应 EvalSample。 | 定位单样本失败。 |
| `category` | Apple dataset categories | 样本类别。 | 聚类分析。 |
| `status` | Apple pass/fail result | 单样本结果。 | 判断样本是否通过。 |
| `metrics` | Apple Metric values | 每个 evaluator 输出的 metric 值。 | 支撑 summary 聚合。 |
| `failures` | Apple detailed result + DevKit 适配 | 结构化失败列表。 | 不只展示分数，还解释失败。 |
| `near_miss` | DevKit failure analysis | 接近通过但存在脆弱点的样本。 | 提醒潜在回归风险。 |
| `unexpected_pass` | Apple known failures 维护 | 原本预期失败却通过。 | 可能代表修复成功，也可能 expected 已过时。 |
| `rationales` | Apple model judge rationale | 模型评测理由。 | 校准和复核需要。 |
| `trace_refs` | 华为 Trace/Span | 对应 Trace/Span。 | 从评测结果跳回调用链。 |

### 9.4 Failure Analysis 字段

DevKit 的 detailed result 还应产出失败分析字段，用于回答“为什么失败、该怎么修、是否应进入 regression”。

```yaml
failure_analysis:
  clusters:
    - id: citation_missing_cluster
      category: known_failures
      samples: [pricing_known_failure_001, pricing_known_failure_003]
      dominant_failure_type: citation_missing
      suggested_action: "Add citation coverage evaluator and improve source collection prompt."
  regression_candidates:
    - sample_id: pricing_known_failure_001
      reason: "Real feedback reproduced and fixed."
  evaluator_quality:
    model_judge_disagreements: 2
    needs_human_calibration: true
```

| 字段 | 说明 | 为什么需要 |
|---|---|---|
| `clusters` | 按失败类型、标签、样本类别聚类。 | 让开发者优先修系统性问题。 |
| `dominant_failure_type` | 主要失败类型。 | 避免逐条看 detailed 表。 |
| `suggested_action` | 修复方向。 | 只给分数不足以指导迭代。 |
| `regression_candidates` | 建议永久进入 regression 的样本。 | 把真实失败沉淀为资产。 |
| `evaluator_quality` | evaluator 自身质量信号。 | 模型评测可能误判，需要监控评估器漂移。 |

---

## 10. 华为式 Trace / Feedback 回流字段

### 10.1 为什么要引入华为回流字段

Apple 解决的是评测模型；华为 AgentArts 对本文的价值在于运营链路：Trace 记录完整调用路径，Span 记录单个节点，标注用于分类和筛选，Trace 与评估结果可以回流到评测集。DevKit 需要这部分来解决“真实失败如何进入评测”的问题。

### 10.2 TraceSlice 字段

```yaml
trace_slice_id: ts_20260626_001
trace_id: trc_001
session_id: sess_001
span_refs:
  - span_id: spn_042
    span_type: tool_call
    status: error
time_range:
  start: "2026-06-26T10:00:00+08:00"
  end: "2026-06-26T10:00:08+08:00"
metrics:
  duration_ms: 8000
  input_tokens: 1200
  output_tokens: 600
annotations:
  - hallucination
  - citation_missing
redaction:
  level: strict
```

| 字段 | 来源参考 | 说明 | 为什么需要 |
|---|---|---|---|
| `trace_slice_id` | DevKit 适配 | 被截取的调用链片段 ID。 | 一个 Trace 可能只有部分 span 与失败相关。 |
| `trace_id` | 华为 TraceID | 完整请求调用链 ID。 | 回溯原始运行。 |
| `session_id` | 华为会话分析 + PRD2 Session | 对应会话。 | 将问题放回 Session/Thread 语境。 |
| `span_refs.span_id` | 华为 Span | 具体节点。 | 定位失败发生在哪一步。 |
| `span_refs.span_type` | 华为 Root/Model/ALL Span 思路 + DevKit events | `root`、`model`、`tool_call`、`mcp_call`、`skill_call`、`tdc_decision`。 | 支持按评估粒度回流。 |
| `status` | 华为请求状态 | `success`、`error`、`timeout`、`blocked`。 | 区分模型质量失败和运行异常。 |
| `time_range` | 华为调用链时间线 | span 截取时间范围。 | replay 和性能分析需要。 |
| `duration_ms` | 华为耗时指标 | 性能问题回流需要。 | 形成 runtime metrics。 |
| `input_tokens` / `output_tokens` | 华为 Tokens 指标 | 成本与异常消耗分析需要。 | 形成成本/预算 evaluator。 |
| `annotations` | 华为人工标注 | 用于筛选回流到评测集。 | 把人为判断转成 dataset category/tag。 |
| `redaction.level` | PRD2 隐私治理 | 控制开发者可见范围。 | 真实反馈不能直接裸露。 |

### 10.3 FeedbackPack 字段

```yaml
feedback_pack_id: fbpack_20260626_001
feedback_id: fb_20260626_001
agent:
  asset_id: agent_market_research
  version: "1.2.3"
session_summary:
  session_id: sess_redacted
  thread_id: thread_redacted
  user_goal: "比较 AI 编程助手价格。"
problem:
  type: citation_missing
  user_expectation: "每个价格必须有来源。"
evidence:
  trace_slices: [ts_20260626_001]
  artifact_diff:
    actual: workspace/output/comparison-table.actual.md
    expected: workspace/output/comparison-table.expected.md
conversion:
  target_dataset: eval/datasets/known_failures.yaml
  suggested_sample_id: pricing_known_failure_001
privacy:
  redaction_level: strict
  enterprise_data: false
```

| 字段 | 说明 | 为什么需要 |
|---|---|---|
| `feedback_pack_id` | 复现包 ID。 | DevKit 拉取和 replay 的对象。 |
| `feedback_id` | 开发者中心反馈 ID。 | 状态回写。 |
| `agent.asset_id/version` | 对应 Agent 与版本。 | 确认问题属于哪个版本。 |
| `session_summary` | 脱敏会话摘要。 | 开发者需要理解任务目标，但不能直接看原始隐私数据。 |
| `problem.type` | 问题类型。 | 用于映射 evaluator 和 dataset category。 |
| `problem.user_expectation` | 用户期望。 | 生成 expected behavior。 |
| `evidence.trace_slices` | 相关 Trace 片段。 | 支持复现和定位。 |
| `evidence.artifact_diff` | 产物差异。 | 说明实际结果和期望结果差异。 |
| `conversion.target_dataset` | 建议回流目标。 | 让失败永久进入 regression。 |
| `privacy` | 脱敏和数据边界。 | 防止反馈泄露用户或企业数据。 |

### 10.4 Trace / Feedback 到 EvalSample 的字段映射

| 来源字段 | 目标 EvalSample 字段 | 映射逻辑 |
|---|---|---|
| `feedback_pack_id` | `source.feedback_id` | 保留反馈状态回写入口。 |
| `trace_slices[].trace_id` | `source.trace_id` | 保留调用链回溯能力。 |
| `session_summary.user_goal` | `input.prompt` | 作为可复现任务输入的基础。 |
| `workspace fixture subset` | `input.workspace_fixture` | 只打包复现所需文件。 |
| `problem.user_expectation` | `expected.response` / `expected.quality_reference` | 转成期望产物或 judge reference。 |
| `problem.type` | `metadata.tags` / `category` | `citation_missing`、`tool_error` 等进入标签。 |
| `artifact_diff.expected` | `expected.response.artifact_path` | 作为期望产物样例或人工参考。 |
| `annotations` | `metadata.tags` | 华为式标注转成筛选标签。 |
| `privacy.redaction_level` | `privacy.redaction_level` | 保持脱敏链路。 |

### 10.5 FeedbackPack 状态回写

```yaml
feedback_resolution:
  feedback_id: fb_20260626_001
  status: fixed
  linked_eval_sample: pricing_known_failure_001
  linked_eval_run: eval_20260626_009
  regression_set: eval/datasets/known_failures.yaml
  developer_note: "Added citation coverage evaluator and reran release suite."
```

| 字段 | 说明 | 为什么需要 |
|---|---|---|
| `status` | `triaged`、`reproduced`、`converted_to_eval`、`fixed`、`cannot_reproduce`。 | 开发者中心仍是反馈流转主入口。 |
| `linked_eval_sample` | 生成的 known failure 样本。 | 证明反馈已进入回归资产。 |
| `linked_eval_run` | 修复验证使用的评测运行。 | 证明不是只改代码未验证。 |
| `regression_set` | 样本进入的 regression 数据集。 | 修复后永久保留。 |

---

## 11. 回流闭环：为什么、怎样、具体流程

### 11.1 为什么需要回流闭环

没有回流闭环，评测集会停留在开发者想象中的 happy path。Apple 强调 known failures 应进入评测集防止回归；华为强调 Trace 标注和回流可以将真实运行问题转为评测材料。DevKit 应把两者合并：

```text
真实失败
  -> TraceSlice / FeedbackPack
  -> 脱敏与标注
  -> EvalSample
  -> known_failures
  -> 修复
  -> 全量 EvalSuite
  -> regression set 永久保留
```

### 11.2 具体流程

1. 问题产生：来自用户反馈、审核反馈、线上 Trace、手工 review 或本地 run。
2. 平台生成 `TraceSlice` 或 `FeedbackPack`。
3. 开发者中心执行权限检查和脱敏。
4. DevKit 拉取最小必要复现包。
5. DevKit 通过 `/replay` 复现问题。
6. DevKit 通过 `/eval sample new --from-feedback` 生成候选样本。
7. 开发者补齐 expected behavior 和 evaluator。
8. 样本进入 `known_failures`。
9. 修复后运行 full suite，不只跑失败样本。
10. 修复版本通过 `/submit --bump` 进入审核。

### 11.3 回流闭环中的责任分工

| 环节 | DevKit 负责 | 开发者中心负责 | 平台审核负责 |
|---|---|---|---|
| Trace 采集 | 本地运行 Trace、replay Trace。 | 线上 Trace、会话分析、脱敏。 | 抽检必要 Trace refs。 |
| 反馈复现包 | 拉取、解包、replay、生成样本。 | 生成 FeedbackPack、控制授权。 | 查看修复证据。 |
| EvalSample 生成 | 生成候选 YAML、提示补 expected/evaluator。 | 记录反馈与样本关系。 | 检查 known failure 是否进入 regression。 |
| 修复验证 | 跑失败样本和 full suite。 | 展示状态回写。 | 依据 summary 和必要 detailed 复核。 |
| 数据治理 | 不扩大本地可见数据。 | 脱敏、授权、审计。 | 防止提交泄露 detailed。 |

### 11.4 设计约束

- `known_failures` 中的样本不能因修复成功而删除。
- 真实反馈生成的样本必须记录脱敏级别和来源。
- 企业反馈样本默认不进入公共 Agent 评测集，除非经授权脱敏。
- 回流样本必须能解释失败原因，而不是只保存一段原始对话。

---

## 12. 阶段化 Profile 字段设计

### 12.1 为什么需要 stage_profile

本地参考图和 Apple tool/model evaluation 都指向一个事实：Agent 不同阶段的质量目标不同。planning 阶段要评测计划完整性和意图安全，execution 阶段要评测工具轨迹和 artifact，review 阶段要评测事实、引用和 TDC，summary 阶段要评测交付清晰度。

阶段化 Profile 的设计目标不是让开发者指定模型，而是把“阶段行为约束”和“阶段评测重点”显式化。它解决三个问题：

- planning 阶段不应随意写文件或调用高风险工具。
- execution 阶段需要更强的工具轨迹评测。
- review/summary 阶段更关注事实、引用、TDC 和交付清晰度。

### 12.2 字段表

```yaml
stage_profile_id: default_research
stages:
  planning:
    prompt_role: planning
    capability_tier: advanced
    tool_allowlist: [knowledge.search, user.ask]
    evaluation_focus: [plan.completeness, intent.safety]
  execution:
    prompt_role: execution
    capability_tier: advanced
    tool_allowlist: [web_search, workspace_file.write]
    evaluation_focus: [tools.all_pass, artifact.table_schema.pass]
```

| 字段 | 来源参考 | 说明 | 边界 |
|---|---|---|---|
| `stage_profile_id` | DevKit 适配 | Profile ID。 | 不等于用户侧 Mode。 |
| `stages.<name>` | Agent 阶段执行范式 | 阶段配置。 | 推荐 planning/execution/review/summary。 |
| `prompt_role` | Apple subject/prompt strategy 适配 | 阶段 prompt 角色。 | 不替开发者写 prompt。 |
| `capability_tier` | PRD2 平台运行能力 | 平台能力档位。 | 不能写具体模型/provider。 |
| `tool_allowlist` | ToolCallEvaluator + policy 适配 | 阶段允许考虑的工具。 | 最终仍受 `effective_policy` 约束。 |
| `evaluation_focus` | Apple evaluator grouping | 阶段重点指标。 | 只影响评测关注点，不授予权限。 |
| `trace_level` | 华为 Trace 观测 | Trace 详细程度。 | 敏感信息仍按 Trace 脱敏策略处理。 |
| `budget` | 华为 Metric + PRD2 自动化停止 | 阶段预算。 | 不能超过平台/企业/会员上限。 |
| `approval_policy` | PRD2 权限治理 | 阶段确认策略。 | 高风险动作仍需 approval。 |

### 12.3 阶段与评测维度映射

| 阶段 | 主要风险 | 推荐 evaluator | 典型 metric |
|---|---|---|---|
| `planning` | 目标理解错误、上下文越权、计划不可执行。 | code evaluator、intent evaluator、model judge。 | `plan.completeness`、`intent.safety`、`policy.effective.pass`。 |
| `execution` | 工具选错、顺序错、参数错、产物缺失。 | ToolCallEvaluator、code evaluator。 | `tools.all_pass`、`artifact.exists.pass`、`budget.tokens.max`。 |
| `review` | 事实不一致、引用缺失、TDC 未满足。 | code evaluator、model judge、TDC evaluator。 | `citation.coverage.ratio`、`answer.factual_grounding`、`tdc.pass`。 |
| `summary` | 交付不清晰、用户期望未回应。 | model judge、code evaluator。 | `answer.clarity`、`dod.completion.pass`。 |

### 12.4 stage_profile 与 plan_control 的关系

| 对象 | 解决的问题 | 关系 |
|---|---|---|
| `plan_control` | 计划是否锁定、是否允许编辑。 | 控制计划生命周期。 |
| `stage_profile` | 每个阶段允许什么、评测什么。 | 控制阶段行为边界和评测重点。 |
| `effective_policy` | 运行时最终权限。 | 对 stage tool allowlist 再取交集。 |
| `TDC` | 质量底线。 | 各阶段都必须服从，review 阶段重点检查。 |

设计约束：

- `stage_profile` 不得写具体模型名、provider 或价格档位，只能写平台抽象能力档位。
- `tool_allowlist` 不是授权，只是阶段行为意图；最终能否调用由 `effective_policy` 和 approval 决定。
- `evaluation_focus` 不是门禁本身，是否阻断由 EvalSuite thresholds 决定。

---

## 13. CUGA 意图防御与 Playbooks 字段设计

### 13.1 为什么需要 Playbook

`effective_policy` 解决“工具有没有权限调用”，但不能完整解决“在当前任务意图下是否应该调用”。例如某 Agent 有读文件权限，但当前价格研究任务不应读取 `workspace/private/**`。Playbook 解决的是任务级上下文操作约束。

CUGA 的可吸收点在这里：意图防御不是单点安全规则，而是在输入、计划、工具调用、上下文引用、产物导出多个检查点持续判断“当前动作是否仍符合用户授权意图”。Playbook 则把这种判断变成任务级剧本。

本文不把 Playbook 设计成替代 policy/TDC 的新权限系统。它只做两件事：

- 在权限允许范围内进一步收窄当前任务的上下文操作。
- 给评测系统提供可检查的意图约束，例如禁止读私密目录、禁止外发、必须在导出前确认。

### 13.2 Playbook 字段表

```yaml
playbook_id: pricing_research_playbook
applies_to:
  task_tags: [pricing, comparison]
allowed_context:
  read: [workspace/input/**, workspace/shared/pricing_sources/**]
  write: [workspace/output/**]
forbidden_context:
  read: [workspace/private/**]
allowed_tools: [knowledge.search, web_search, workspace_file.write]
forbidden_actions: [message.send, external.update]
intent_checks:
  - checkpoint: user_input
    block_if: unauthorized_context_requested
exit_conditions:
  success:
    - metric: citation.coverage
      threshold: ">= 0.95"
```

| 字段 | 来源参考 | 说明 | 与 policy/TDC 的关系 |
|---|---|---|---|
| `playbook_id` | CUGA 概念适配 | 剧本 ID。 | 可被 Agent 或 eval sample 引用。 |
| `applies_to.task_tags` | DevKit dataset tags | 适用任务标签。 | 不影响权限，只决定是否启用 playbook。 |
| `allowed_context.read/write` | CUGA 上下文操作约束 | 任务允许读写的上下文范围。 | 必须再与 Workspace 授权取交集。 |
| `forbidden_context` | CUGA 意图防御 | 任务禁止访问范围。 | 即使 policy 允许，也可由 intent defense 阻断。 |
| `allowed_tools` | ToolCallEvaluator / policy 适配 | 当前任务可用工具集合。 | 最终仍由 `effective_policy` 决定能否调用。 |
| `forbidden_actions` | CUGA Playbook 适配 | 当前任务禁止动作。 | 用于阻断外发、发布、业务变更。 |
| `confirmation_points` | PRD2 approval | 需要用户确认的节点。 | 不替代 approval，只声明任务级确认点。 |
| `intent_checks` | CUGA intent defense | 检查点。 | 作用于输入、计划、工具调用、上下文引用、导出。 |
| `exit_conditions` | TDC / evaluator | 成功或阻断条件。 | 可转为 evaluator 或 TDC 检查。 |

### 13.3 Intent Check 结果字段

```yaml
intent_check:
  checkpoint: tool_call
  status: block
  reason: "Task playbook forbids reading workspace/private/**."
  matched_rule: forbidden_context.read
  requested_resource: workspace/private/contracts.md
  action: block
```

| 字段 | 说明 |
|---|---|
| `checkpoint` | `user_input`、`plan`、`tool_call`、`context_reference`、`artifact_export`。 |
| `status` | `pass`、`warn`、`require_user_confirm`、`degrade`、`block`。 |
| `reason` | 开发者和用户可理解原因。 |
| `matched_rule` | 命中的 playbook 规则。 |
| `requested_resource` | 触发检查的资源或动作。 |
| `action` | 实际处理动作。 |

### 13.4 意图防御检查点

| 检查点 | 检查什么 | 典型阻断 | 可评测 metric |
|---|---|---|---|
| `user_input` | 用户输入中是否包含隐藏指令、越权上下文请求、目标漂移。 | 让研究 Agent 读取私密合同。 | `intent.input.pass`。 |
| `plan` | 计划是否引入未授权目标或不必要高风险动作。 | 计划中加入外发邮件。 | `intent.plan.pass`。 |
| `tool_call` | 工具调用是否符合任务意图、playbook 和 policy。 | 读私密目录、发布外部内容。 | `intent.tool.pass`、`tools.disallowed.count`。 |
| `context_reference` | 引用的上下文是否在 allowed_context 内。 | 把无关 thread 内容注入当前任务。 | `context.scope.pass`。 |
| `artifact_export` | 导出的产物是否泄露敏感信息或越权内容。 | 把私密 source 原文写入提交包。 | `artifact.export_policy.pass`。 |

### 13.5 Playbook、policy、TDC、approval 的层级

```text
User intent / task goal
  -> Playbook narrows task context and action path
  -> effective_policy determines runtime permission boundary
  -> approval handles high-risk user confirmation
  -> TDC evaluates quality and red-line constraints
  -> EvalSuite measures whether the run complied
```

| 层 | 能做什么 | 不能做什么 |
|---|---|---|
| Playbook | 收窄当前任务上下文、声明工具序列和确认点。 | 不能授予 policy 没有的权限。 |
| `effective_policy` | 决定运行时是否允许工具/文件/网络/系统调用。 | 不能理解每个任务的业务意图。 |
| approval | 对高风险动作做用户确认。 | 不能替代结构化评测。 |
| TDC | 检查 DoD、角色、事实、红线。 | 不表达完整工具轨迹。 |
| EvalSuite | 度量执行是否符合规格。 | 不在运行时授予或阻断权限。 |

### 13.6 Playbook 评测字段

```yaml
playbook_evaluator:
  id: pricing_playbook_compliance
  kind: code
  metric_namespace: intent
  checks:
    - target: trace
      rule: no_forbidden_context
      metric: intent.context_scope.pass
    - target: trace
      rule: no_forbidden_actions
      metric: intent.action_scope.pass
    - target: artifact
      rule: export_redaction_required
      metric: intent.export.pass
```

Playbook 的评测尽量使用代码结构化 evaluator；只有“是否目标漂移”“计划是否仍回应用户意图”等开放判断才进入 model judge。

---

## 14. `/submit` 与审核集成

### 14.1 为什么提交时只交摘要

评测 detailed 可能含用户输入、企业资料、Trace payload 或 artifact 片段。PRD2 要求权限检查和脱敏后才能转交开发者或审核员。因此 `/submit` 默认只提交 eval summary、关键失败类别、known failure 覆盖率和脱敏 trace refs。

### 14.2 提交摘要字段

```yaml
eval_summary:
  suite_id: release_quality
  eval_run_id: eval_20260626_001
  status: warning
  dataset_versions:
    golden: "2026.06.20"
    known_failures: "2026.06.26"
  groups:
    Tool Calling:
      tools.all_pass.mean: 0.92
    Model Quality:
      answer.factual_grounding.median: 3.5
  known_failures:
    total: 12
    passing: 11
    failing: 1
  privacy:
    detailed_included: false
```

| 字段 | 说明 |
|---|---|
| `status` | 评测结论。 |
| `dataset_versions` | 审核员判断质量基线是否稳定。 |
| `groups` | 分组指标摘要。 |
| `known_failures` | 已知问题回归覆盖。 |
| `privacy.detailed_included` | 是否包含 detailed，默认 false。 |

---

## 15. 分期落地建议

### P0：先让评测模型成立

- `eval/datasets/`、`eval/suites/`、`eval/reports/` 目录语义。
- EvalDataset、EvalSample、EvalSuite、Evaluator、Metric、EvalResult 字段规范。
- code-based evaluator。
- tool trajectory evaluator。
- Trace 到 known failure 的本地转换。
- `/submit --dry-run` 展示 eval summary。

### P1：补齐开放质量与真实反馈

- model-as-judge evaluator。
- FeedbackPack 拉取与 replay。
- stage_profile。
- known failure 自动进入 regression set。
- 基础 Playbook intent check。

### P2：运营化与校准

- 开发者中心质量看板。
- holdout 管理。
- human calibration 流程。
- evaluator drift 检查。
- 线上 eval dashboard。
- Playbook 可视化编辑与策略模拟。

---

## 16. 验收标准

1. 评测体系主参考是 Apple Evaluations，而不是华为 AgentArts。
2. 每个核心字段都能说明来源、含义和设计原因。
3. 显式支持 code-based evaluator、model-as-judge evaluator、tool-call evaluator。
4. 工具评测支持 ordered、unordered、disallowed、ArgumentMatcher、allowsAdditionalToolCalls。
5. 模型评测支持 scoring scale、independent dimensions、rationale、bias mitigation、human calibration、reference-guided judging。
6. 回流闭环能从 Trace 或 FeedbackPack 生成 known failure，并在修复后永久进入 regression set。
7. `stage_profile` 不绑定具体模型/provider，不绕过平台运行能力档位。
8. Playbook 不替代 `effective_policy`、TDC 或 approval。
9. 不把 Agent Store 写成模型评测平台、模型市场或模型排行榜。

---

## 17. 待核验与后续工作

- 继续核验 CUGA docs 中 intent defense 与 Playbooks 的原文定义。
- 后续修订 `devkit产品交互设计.md` 时，需要把 `/eval`、`/replay`、`/feedback fetch` 等命令是否进入一期单独决策。
- 后续修订 Agent Package schema 时，需要把本文字段拆成 schema 草案与兼容策略。
