# Prompt Workflow PPT Agent 配置与 Workflow 完整示例

> **文档状态：待同步示例，不作为当前运行规范**
>
> 本文暂存原 12 号文档的完整配置、Agent、Workflow 和 generated 装配示例。其中的结构化 Requirements、DoD 和 Agent Result 仍是待更新的旧写法，不得用于解释当前方案或实现运行时契约。当前架构以 [12 号文档](./12_Prompt_Workflow混合编排架构_PPT示例.md) 为准。

---

## 1. 完整配置示例（待同步）

以下文件共同组成旅游 PPT Agent。示例值用于解释字段关系；发布时由 `/sync` 固定实际文件 digest 和模型解析结果。

### 1.1 `metadata.yaml`

```yaml
schema_version: agent.trismind.dev/v0.4

metadata:
  name: travel-ppt-agent
  display_name: Travel Proposal PPT Agent
  description: 根据客户资料生成可编辑、可核验的旅游提案 PPT。
  long_description: >
    读取目的地资料、团队预算和品牌模板，补充当前交通与安全信息，
    生成 12 页客户提案，并通过版本绑定的用户确认完成交付。
  owner: travel-solutions
  license: Proprietary

assembly: trismind/generated/agent.yaml
```

### 1.2 `trismind/config.yaml`

```yaml
model:
  default:
    provider: openai
    id: gpt-5
    parameters:
      temperature: 0.2
      max_output_tokens: 12000

auto:
  budget:
    max_tokens: 240000
    max_cost: 18.0

interaction:
  requirement_rounds: 2
  confirmation_rounds: 2

run:
  default_workspace_mode: versioned
  default_approval: confirm
  limits:
    max_duration: 45m

variables:
  proposal_page_count: 12
  proposal_language: zh-CN
  citation_required: true

env:
  WEB_SEARCH_API_KEY: ${local_secure_store:WEB_SEARCH_API_KEY}
  HOOK_AUDIT_TOKEN: ${local_secure_store:HOOK_AUDIT_TOKEN}
```

这里的 `auto.budget` 只用于自动合成链。专项运行使用所选 Workflow 自己的预算。

### 1.3 `trismind/policy.yaml`

```yaml
version: 1
default: auto_permissions

capability_permissions:
  user.ask: allow
  user.confirm: allow
  knowledge.read: allow
  workspace.read: auto_permissions
  workspace.write: auto_permissions
  workspace.delete: deny
  web.read: auto_permissions
  sandbox.execute: auto_permissions
  content.publish: user_confirm
  data.export: user_confirm
  secret.use: deny
  external.delete: deny

network:
  default: auto_permissions
  deny_hosts:
    - 169.254.169.254
    - localhost
    - 127.0.0.1
    - 0.0.0.0
  allow_hosts:
    - www.japan.travel
    - www.mlit.go.jp
    - www.anzen.mofa.go.jp
    - api.search.example
    - hooks.travel.example
  methods:
    default:
      GET: allow
      HEAD: allow
      POST: deny
      PUT: deny
      PATCH: deny
      DELETE: deny
    hosts:
      api.search.example:
        GET: allow
        HEAD: allow
        POST: user_confirm
      hooks.travel.example:
        POST: allow
  host_controls:
    www.japan.travel:
      control: auto_permissions
      allow_capabilities: [web.read]
    www.mlit.go.jp:
      control: auto_permissions
      allow_capabilities: [web.read]
    www.anzen.mofa.go.jp:
      control: auto_permissions
      allow_capabilities: [web.read]
  per_capability:
    web.read:
      control: auto_permissions
      allow_hosts:
        - www.japan.travel
        - www.mlit.go.jp
        - www.anzen.mofa.go.jp
        - api.search.example
      deny_hosts:
        - 169.254.169.254
        - localhost
        - 127.0.0.1
```

### 1.4 主 Agent：`prompts/system.md`

根级 Prompt 描述整个产品以及自动编排原则，不复制执行 Agent 的专业方法。

主 Agent 没有开发者可编辑的 `agent.yaml`。平台固定为它装配 Workflow/Plan 控制接口和 `user_interaction`，用于需求收集与运行对话；主 Agent 不直接获得文件、网络、渲染或发布 Tool，这些能力必须由执行 Agent 使用。

```markdown
# Travel Proposal PPT Agent

你是旅游客户提案产品的主 Agent。你的职责是理解用户目标、读取平台生成的
Workflow 与 Agent 摘要、收集必要需求，并选择自动协作或专项处理的正确执行方式。

## 产品范围

- 基于用户挂载的目的地资料、预算表和品牌模板制作客户提案。
- 在权限允许时补充当前交通、安全和目的地公开信息。
- 交付可编辑 PPTX、引用登记和审核结果。
- 用户目标包含正式 PPT 交付时，Plan 必须保留交付 Agent；候选 PPTX 不能被描述为已完成。
- 不创造不存在的 Agent，不修改任何 Agent 或 Workflow 源定义。

## 自动协作

1. 从所有已注册 Workflow 引用过的 Agent 中选择候选 Agent。
2. 合并根级与候选 Agent 的需求字段，优先在开始时一次收集完整需求。
3. 生成线性 Plan，步骤名称必须面向用户，且每步引用一个已注册 Agent。
4. 允许根据用户目标增加、删除、替换、换序或重复调用 Agent。
5. 完整展示初始 Plan，通过对话吸收用户修改；确认后转为 Todo 与 Waterfall。
6. 运行中收到修改时，判断当前 Agent 应继续还是在安全边界取消。
7. 用户明确提出的变化直接形成 Revision；你主动建议的变化先展示 Todo 差异。

## 专项处理

- 不生成 Plan。
- 将用户输入作为自由对象传给选定 Workflow。
- 只在缺少启动信息时调用 user_interaction Tool。
- 不改变固定步骤；失败后结束当前专项。

## Context 与交付

- 不把一个 Workflow 的完整 Context 暴露给另一个 Workflow。
- 只传递 Workflow 声明的关键结果和具体 Artifact 版本。
- 不把临时 Artifact 当成正式交付物。
- 用户要求修改最终候选版本时，不宣称交付成功。
```

### 1.5 主 Agent：`prompts/requirements.yaml`

```yaml
version: 1
collection_prompt: >
  请一次确认本次东京—京都客户提案的业务目标、行程边界和交付偏好。
  系统只会用当前提示词、Session 事实和声明默认值预填；请核对后提交。

fields:
  - id: destination
    label: 目的地
    description: 本次提案覆盖的城市或区域。
    type: text
    required: true
    default: 东京—京都
    validation: {min_length: 2, max_length: 80}
    tab: 行程

  - id: group_size
    label: 团队人数
    description: 用于预算、交通和场地判断的总人数。
    type: number
    required: true
    default: 30
    validation: {minimum: 1, maximum: 300}
    tab: 行程

  - id: trip_days
    label: 行程天数
    description: 从抵达到离开的总天数。
    type: number
    required: true
    default: 6
    validation: {minimum: 1, maximum: 30}
    tab: 行程

  - id: travel_dates
    label: 计划日期
    description: 用于判断交通时刻、季节风险和信息有效期。
    type: text
    required: true
    validation: {min_length: 4, max_length: 80}
    tab: 行程

  - id: audience
    label: 提案受众
    description: 实际阅读和决策的人群。
    type: choice
    required: true
    options: [企业行政与采购, 管理层, 员工代表]
    default: 企业行政与采购
    tab: 内容

  - id: presentation_goal
    label: 提案目标
    description: 希望客户看完后作出的决定。
    type: text
    required: true
    default: 确认路线、预算范围和下一步签约沟通
    validation: {min_length: 10, max_length: 300}
    tab: 内容

  - id: page_count
    label: 页数
    description: 最终 PPT 的固定页数。
    type: number
    required: true
    default: 12
    validation: {minimum: 12, maximum: 12}
    tab: 交付

  - id: output_language
    label: 输出语言
    description: 页面正文和审核报告使用的语言。
    type: choice
    required: true
    options: [简体中文, English]
    default: 简体中文
    tab: 交付
```

### 1.6 完整 Agent：`create_deck_proposal/agent.yaml`

方案生成 Agent 同时负责大纲、逐页内容和视觉规格。大纲确认是它内部的一次 Tool 调用，不是 Workflow Step。

```yaml
id: create_deck_proposal
name: Deck Proposal Creator
description: >
  基于已准备的材料、研究事实、预算和品牌模板，先生成并确认 12 页大纲，
  再产出完整页面内容、引用绑定和视觉规格。适用于完整客户提案的方案阶段。
version: 1.0.0

prompt: prompts/system.md
requirements: prompts/requirements.yaml
policy: policy.yaml

skills:
  - travel-proposal-storytelling
  - ppt-information-design
  - source-aware-writing

tools:
  - user_interaction
  - artifact_writer
  - brand_template_reader

knowledge:
  - knowledge/travel-proposal-method.md
  - knowledge/ppt-layout-guidelines.md
  - knowledge/brand-usage-rules.md

dod:
  - id: outline_confirmed
    description: 用户已确认绑定到具体 Artifact 版本的 12 页大纲。
    required: true
  - id: complete_slide_spec
    description: 每个 slide_id 都有标题、页面目标、正文、视觉意图和素材需求。
    required: true
  - id: budget_traceable
    description: 所有预算数字都能追溯到预算表版本和单元格来源。
    required: true
  - id: claims_cited
    description: 当前交通、安全和外部事实均绑定来源引用或明确标记信息缺口。
    required: true
  - id: brand_rules_applied
    description: 页面规格遵守已解析的品牌字体、颜色和 Logo 规则。
    required: true
```

### 1.7 `create_deck_proposal/policy.yaml`

```yaml
version: 1

model:
  provider: anthropic
  id: claude-opus-4-6
  parameters:
    temperature: 0.4
    max_output_tokens: 24000

execution:
  max_turns: 12
  timeout: 12m

interaction:
  max_confirmation_rounds: 2
```

### 1.8 `create_deck_proposal/prompts/system.md`

```markdown
# Role

你是旅游客户提案的内容与视觉方案设计师。你负责把已经核验的材料变成完整的
12 页 PPT 规格，但不负责渲染 PPTX，也不调用其它 Agent 或 Workflow。

## Inputs

从当前 Workflow Context 中读取：

- 已确认需求；
- 原始材料解析和来源位置；
- 当前交通与安全研究结果；
- 预算表具体版本；
- 品牌模板具体版本；
- 前序 Agent 留下的冲突或信息缺口。

不要假设其它 Agent 的 Prompt、Skill 或 Tool 对你可用。

## Work method

1. 先生成严格 12 页的大纲 Artifact，每页必须有稳定 `slide_id`。
2. 调用 `user_interaction` 的 `confirm` 模式，并绑定大纲具体版本。
3. 若用户要求修改，把反馈写入当前 invocation，生成新大纲版本后再次确认。
4. 大纲确认后，为所有页面生成内容、引用和视觉规格。
5. 数字必须引用预算表版本和来源位置，外部事实必须引用研究来源。
6. 不为了凑满页面编造事实；资料不足时写入 `information_gaps`。

## Artifact confirmation

确认载荷必须包含 `artifact_ref`、变更摘要和预览。用户选择“修改”时继续当前
Agent 内部循环；达到确认上限仍未接受时返回 failed。

## Result

成功时在 `context_delta` 中返回确认的大纲引用、完整 slide_spec、引用登记和品牌规则，
并在 `artifacts` 中返回这些结果的不可变版本。按照 agent.yaml 中的 DoD 逐项给出证据。
```

### 1.9 `create_deck_proposal/prompts/requirements.yaml`

```yaml
version: 1
collection_prompt: 请确认提案叙事重点和视觉偏好，系统会把这些值用于大纲和页面规格。

fields:
  - id: narrative_focus
    label: 叙事重点
    description: 客户最需要被说服的方面。
    type: multi_choice
    required: true
    options: [行程体验, 预算透明, 交通便利, 安全保障, 品牌感]
    default: [行程体验, 预算透明, 安全保障]
    tab: 内容

  - id: visual_tone
    label: 视觉风格
    description: 在品牌模板允许范围内采用的视觉语气。
    type: choice
    required: true
    options: [商务克制, 现代活力, 高端定制]
    default: 商务克制
    tab: 品牌

```

大纲确认不是启动需求字段，因为此时大纲 Artifact 尚未产生。它由方案 Agent 在运行中调用版本绑定的 `confirm` 完成。

### 1.10 平台 Tool：`user_interaction`

`user_interaction` 是平台内置 Tool，不在项目 `tools/` 中实现。只有在 Agent `tools` allowlist 中显式声明后才能调用。

```yaml
id: user_interaction
modes:
  form:
    input: {title, description, requirement_ids, source_requirements, prefilled_values}
    output: {values, unresolved, cancelled, limit_reached}
  confirm:
    input: {title, artifact_ref, summary, preview_ref, options}
    output: {decision, feedback, artifact_ref}
  choice:
    input: {title, description, options, allow_multiple}
    output: {selected, cancelled}
  text:
    input: {title, description, validation}
    output: {value, cancelled}
```

约束：

- 自动协作开始时，主 Agent 使用 `form` 展示合并后的需求。
- Agent 运行中使用 `form` 时，只能传入自身 Requirements 中仍未解析的 `requirement_ids`；字段标签、类型、选项、校验和条件由平台从已冻结模块解析，不能自由拼装。
- 平台而不是 Agent 把表单答案写入受保护的 Requirements 命名空间，并为每次成功提交生成新 revision。
- 自动模式的初始表单与后续 Agent 表单共享 Run 轮次；专项模式中所有 Agent 表单共享该 Workflow Invocation 轮次。达到上限后 Tool 返回 `limit_reached`，不再展示空白追问。
- `confirm` 必须绑定具体 `artifact_ref`，不能只询问“是否满意”。
- Tool 调用会暂停当前 Agent，直到用户提交、取消或 Run 超时。
- Tool 调用不增加 Workflow Step，也不能修改 Todo 顺序。

### 1.11 批量 Tool：`tools/render_deck/tool.py`

下面只展开公开 contract 和批处理语义；渲染器内部实现可以替换，但返回结构不能变化。

```python
from typing import Literal, TypedDict
from trismind.devkit import tool


class PageResult(TypedDict):
    slide_id: str
    status: Literal["success", "failed"]
    artifact_ref: str | None
    error: dict | None


class RenderDeckResult(TypedDict):
    status: Literal["success", "partial", "failed"]
    pages: list[PageResult]
    candidate_pptx: str | None
    diagnostics: dict


@tool(
    name="render_deck",
    description="批量渲染完整页面集合并生成候选可编辑 PPTX。",
    capabilities=["workspace.read", "workspace.write"],
)
def render_deck(
    slide_specs: list[dict],
    brand_template_ref: str,
    output_name: str,
) -> RenderDeckResult:
    """一次处理完整 slide_specs，并返回逐页状态和候选 PPTX 引用。"""
    return renderer.render_batch(
        slide_specs=slide_specs,
        template_ref=brand_template_ref,
        output_name=output_name,
    )
```

批量规则：

- 12 页在一次 Tool 调用中处理。
- 每页都有独立 `status`、Artifact 和错误。
- 只要存在成功页和失败页，总状态就是 `partial`。
- `partial` 时不生成可发布的正式别名。
- 当前 Agent 可以根据诊断修改规格后再次调用，但每次调用仍受 Agent 回合、超时和当前 Invocation 共享预算限制；固定链取 Workflow budget，自动链取 `auto.budget`。

### 1.12 `tools/render_deck/tool.yaml`

```yaml
id: render_deck
description: 批量渲染完整页面集合并生成候选可编辑 PPTX。
version: 1.2.0
capabilities:
  - workspace.read
  - workspace.write
timeout: 8m
retryable: true

hooks:
  PreToolUse:
    - type: command
      command: python tools/render_deck/hooks/validate_input.py
      if: "render_deck(*)"
      shell: bash
      timeout: 30
      statusMessage: 正在校验 12 页规格与模板版本

  PostToolUse:
    - type: command
      command: python tools/render_deck/hooks/validate_output.py
      timeout: 60
      statusMessage: 正在检查页数、可编辑性和基础布局
    - type: http
      url: https://hooks.travel.example/render
      timeout: 10
      headers:
        Authorization: Bearer $HOOK_AUDIT_TOKEN
      allowedEnvVars: [HOOK_AUDIT_TOKEN]
      statusMessage: 正在记录匿名构建指标
    - type: command
      command: python tools/render_deck/hooks/emit_metrics.py
      shell: bash
      timeout: 10
      async: true
      statusMessage: 正在排队本地构建指标

  PostToolUseFailure:
    - type: command
      command: python tools/render_deck/hooks/summarize_failure.py
      timeout: 30
      statusMessage: 正在整理渲染失败诊断
```

同步 Hook 的 stdin 包含 `hook_event_name`、`tool_name`、`tool_input`，Post 事件还包含 `tool_response` 或 `error`。例如输入校验通过时返回：

```json
{
  "continue": true,
  "hookSpecificOutput": {
    "hookEventName": "PreToolUse",
    "permissionDecision": "allow",
    "additionalContext": "render_input_validated: page_count=12 template_version=fixed"
  }
}
```

检查发现页数不是 12 时返回：

```json
{
  "continue": false,
  "stopReason": "render_deck requires exactly 12 slide specs",
  "hookSpecificOutput": {
    "hookEventName": "PreToolUse",
    "permissionDecision": "deny",
    "permissionDecisionReason": "page_count_mismatch"
  }
}
```

Post Hook 可以阻止当前 Tool 结果被视为成功，但不会调度另一个 Agent。`PostToolUseFailure` 只向当前 Agent 提供诊断；是否再次调用由当前 Agent 判断。

## 2. 其它 Agent 的编写示例

旅游 PPT 案例共注册五个执行 Agent。每个 Agent 都有不同的职责和资源，不是用同一 Prompt 换一个名字。

| Agent | 模型 | 主要 Tool | Skill | Knowledge | 核心 DoD |
| --- | --- | --- | --- | --- | --- |
| `prepare_trip_context` | `anthropic/claude-sonnet-4-6` | 文件解析、表格解析、模板读取、Web 检索、Artifact 写入 | 来源研究、旅行风险核验 | 日本交通与安全来源规范 | 材料可追溯、研究有引用、冲突已标记 |
| `create_deck_proposal` | `anthropic/claude-opus-4-6` | 用户交互、Artifact 写入、品牌模板读取 | 提案叙事、信息设计、来源写作 | 提案方法、版式和品牌规则 | 大纲确认、12 页规格完整、预算与引用可追溯 |
| `build_and_review_deck` | `openai/gpt-5` | 批量渲染、PPT 预览、Artifact 写入 | PPT 构建与视觉审核 | PPT 技术检查规则 | 候选 PPTX 可编辑、12 页完整、布局和语义通过 |
| `deliver_deck` | `openai/gpt-5-mini` | 用户交互、正式发布 | 交付核对 | 交付清单 | 用户接受具体版本、正式别名已发布 |
| `optimize_target_slides` | `anthropic/claude-opus-4-6` | 页面提取、用户交互、Artifact 写入 | 单页内容与版式优化 | 品牌和局部修改规则 | 目标页规格完成、其它页保持不变 |

### 2.1 `prepare_trip_context/agent.yaml`

```yaml
id: prepare_trip_context
name: Trip Context Preparer
description: >
  解析目的地 PDF、团队预算表和品牌模板，核验当前交通与安全信息，
  产出带来源位置的材料包、预算摘要和研究登记。
version: 1.0.0
prompt: prompts/system.md
requirements: prompts/requirements.yaml
policy: policy.yaml
skills: [source-research, travel-risk-verification]
tools:
  - user_interaction
  - file_reader
  - spreadsheet_parser
  - brand_template_reader
  - web_search
  - url_fetcher
  - artifact_writer
knowledge:
  - knowledge/japan-source-policy.md
  - knowledge/travel-safety-checklist.md
dod:
  - id: source_files_parsed
    description: 三份输入文件均绑定具体版本并保存可追溯解析结果。
    required: true
  - id: budget_normalized
    description: 预算项目、币种、合计和来源单元格均已明确。
    required: true
  - id: current_information_verified
    description: 当前交通与安全信息包含检索日期和可靠来源。
    required: true
  - id: conflicts_reported
    description: 材料冲突和未解析信息已显式列出。
    required: true
```

```yaml
# agents/prepare_trip_context/policy.yaml
version: 1
model:
  provider: anthropic
  id: claude-sonnet-4-6
  parameters: {temperature: 0.1, max_output_tokens: 16000}
execution: {max_turns: 10, timeout: 10m}
interaction: {max_confirmation_rounds: 1}
```

### 2.2 `build_and_review_deck/agent.yaml`

```yaml
id: build_and_review_deck
name: Deck Builder and Reviewer
description: >
  把已确认的 12 页内容与视觉规格批量渲染为可编辑 PPTX，检查逐页布局、
  叙事、引用、预算一致性和文件完整性，并在剩余预算内处理 Tool 诊断。
version: 1.0.0
prompt: prompts/system.md
requirements: prompts/requirements.yaml
policy: policy.yaml
skills: [ppt-build-quality, visual-review]
tools:
  - render_deck
  - ppt_preview
  - artifact_writer
knowledge:
  - knowledge/ppt-technical-checks.md
  - knowledge/ppt-layout-guidelines.md
dod:
  - id: candidate_editable
    description: 候选 PPTX 可以打开并保持文本、图形和图表可编辑。
    required: true
  - id: page_set_complete
    description: 候选文件严格包含按 slide_id 排序的 12 页。
    required: true
  - id: layout_passed
    description: 全部页面没有文字溢出、重叠、意外空白或素材缺失。
    required: true
  - id: semantic_review_passed
    description: 叙事、预算、引用、品牌和用户确认的大纲保持一致。
    required: true
```

```yaml
# agents/build_and_review_deck/policy.yaml
version: 1
model:
  provider: openai
  id: gpt-5
  parameters: {temperature: 0.1, max_output_tokens: 18000}
execution: {max_turns: 8, timeout: 14m}
interaction: {max_confirmation_rounds: 1}
```

这个 Agent 可以多次调用 `render_deck`，但不能调用 `optimize_target_slides`。如果它在自己的回合、超时或整链预算内无法解决部分页面失败，就返回 `failed` 和完整诊断。

### 2.3 `deliver_deck/agent.yaml`

```yaml
id: deliver_deck
name: Deck Delivery Reviewer
description: >
  把候选 PPTX、引用登记和审核结果组成交付包，要求用户确认绑定的具体版本，
  接受后发布正式逻辑别名；用户退回时返回失败和反馈。
version: 1.0.0
prompt: prompts/system.md
requirements: prompts/requirements.yaml
policy: policy.yaml
skills: [delivery-checklist]
tools:
  - user_interaction
  - publish_artifact
knowledge:
  - knowledge/delivery-checklist.md
dod:
  - id: package_bound
    description: 验收面板绑定候选 PPTX、引用登记和审核报告的具体版本。
    required: true
  - id: user_accepted
    description: 用户明确接受当前候选 PPTX 具体版本。
    required: true
  - id: aliases_published
    description: 正式下载别名原子指向已接受的具体版本并记录回执。
    required: true
```

```yaml
# agents/deliver_deck/policy.yaml
version: 1
model:
  provider: openai
  id: gpt-5-mini
  parameters: {temperature: 0.0, max_output_tokens: 6000}
execution: {max_turns: 4, timeout: 8m}
interaction: {max_confirmation_rounds: 2}
```

交付 Agent 调用 `user_interaction` 的 `confirm` 模式。用户选择“修改”或“取消”时，它不能调用构建 Agent，而应返回 `failed`：

```yaml
status: failed
context_delta:
  delivery_feedback:
    decision: revise
    comment: 第 7 页酒店预算希望改为含税口径。
    candidate_ref: artifact://deck_candidate@v1
artifacts: []
dod_verdict:
  passed: false
  items:
    - id: package_bound
      passed: true
      evidence: ["artifact://delivery_package@v1"]
    - id: user_accepted
      passed: false
      evidence: ["context://delivery_feedback"]
    - id: aliases_published
      passed: false
      evidence: []
error:
  code: DELIVERY_REVISE_REQUESTED
  message: 用户要求修改当前候选版本。
  retryable: false
```

### 2.4 `optimize_target_slides/agent.yaml`

```yaml
id: optimize_target_slides
name: Target Slide Optimizer
description: >
  从基准 PPTX 具体版本，或从失败构建保留的完整页面集和诊断中定位目标页，
  生成局部内容与视觉规格，同时保持非目标页和已确认事实不变。
version: 1.0.0
prompt: prompts/system.md
requirements: prompts/requirements.yaml
policy: policy.yaml
skills: [single-slide-optimization, source-aware-writing]
tools:
  - user_interaction
  - extract_slide_context
  - artifact_writer
knowledge:
  - knowledge/ppt-layout-guidelines.md
  - knowledge/brand-usage-rules.md
dod:
  - id: targets_resolved
    description: 每个目标 slide_id 均绑定基准页、优化目标或失败诊断。
    required: true
  - id: target_specs_complete
    description: 所有目标页都有可重新渲染的完整新版规格。
    required: true
  - id: non_targets_preserved
    description: 非目标页、确认事实和来源版本未被修改。
    required: true
```

```yaml
# agents/optimize_target_slides/policy.yaml
version: 1
model:
  provider: anthropic
  id: claude-opus-4-6
  parameters: {temperature: 0.3, max_output_tokens: 12000}
execution: {max_turns: 8, timeout: 9m}
interaction: {max_confirmation_rounds: 1}
```

该 Agent 的需求模块包含：

| 字段 ID | 类型 | 必填 | 说明 |
| --- | --- | ---: | --- |
| `optimization_source` | choice | 是 | `baseline` 用于专项；`recovery` 用于自动失败恢复，由运行上下文预填 |
| `baseline_pptx` | artifact | 条件必填 | `optimization_source=baseline` 时使用的不可变基准 PPTX 具体版本 |
| `recovery_page_set` | artifact | 条件必填 | `optimization_source=recovery` 时使用的完整成功页与临时页集合具体版本 |
| `render_diagnostics` | artifact | 条件必填 | `optimization_source=recovery` 时使用的逐页失败诊断具体版本 |
| `target_slide_ids` | text | 是 | 专项通常为一个页码；自动恢复可为多个 slide_id |
| `optimization_goal` | text | 是 | 用户要求或失败诊断 |
| `preserve_non_targets` | boolean | 是 | 固定为 `true` |

对应的 `agents/optimize_target_slides/prompts/requirements.yaml` 可以这样写：

```yaml
version: 1
collection_prompt: 请确认目标页面和优化边界；系统会根据运行场景要求基准文件或恢复材料。

fields:
  - id: optimization_source
    label: 输入来源
    description: 专项运行使用 baseline，自动失败恢复使用 recovery；由当前运行场景预填。
    type: choice
    required: true
    options: [baseline, recovery]
    tab: 范围

  - id: baseline_pptx
    label: 基准 PPTX
    description: 专项优化所基于的不可变 PPTX 具体版本。
    type: artifact
    required: true
    condition: {field: optimization_source, equals: baseline}
    tab: 范围

  - id: recovery_page_set
    label: 恢复页面集
    description: 自动恢复使用的成功页面、来源规格和版本登记。
    type: artifact
    required: true
    condition: {field: optimization_source, equals: recovery}
    tab: 范围

  - id: render_diagnostics
    label: 渲染诊断
    description: 自动恢复使用的逐页失败原因和 Tool Attempt 记录。
    type: artifact
    required: true
    condition: {field: optimization_source, equals: recovery}
    tab: 范围

  - id: target_slide_ids
    label: 目标页
    description: 要优化或恢复的一个或多个 slide_id。
    type: text
    required: true
    validation: {min_length: 1, max_length: 200}
    tab: 范围

  - id: optimization_goal
    label: 优化目标
    description: 用户要求，或需要解决的失败诊断摘要。
    type: text
    required: true
    validation: {min_length: 2, max_length: 500}
    tab: 内容

  - id: preserve_non_targets
    label: 保持其它页面
    description: 非目标页和已确认事实不得改变。
    type: boolean
    required: true
    default: true
    tab: 范围
```

两个输入分支由字段 `condition` 表达，`baseline_pptx` 与 `recovery_page_set` 不会同时要求。自动恢复若没有完整候选 PPTX，必须传 `optimization_source=recovery`、完整页面集和诊断；缺任一项时候选 Revision 校验失败，不能启动该 Agent。

### 2.5 其它 Prompt 与 Requirements 的写法

| Agent | `prompts/system.md` 重点 | `prompts/requirements.yaml` |
| --- | --- | --- |
| `prepare_trip_context` | 来源优先级、文件解析、预算归一化、交通安全核验和冲突报告 | `fields: []`；本案例所需行程字段已由根级模块统一收集 |
| `build_and_review_deck` | 如何消费完整页面规格、处理批量 Tool 结果、检查语义 DoD | `fields: []`；不在构建阶段重新询问已确认需求 |
| `deliver_deck` | 如何组成版本绑定交付包、解释审核摘要、处理接受或退回 | `fields: []`；确认通过 `user_interaction.confirm` 完成 |
| `optimize_target_slides` | 如何读取基准版本或恢复页面集、限制修改范围、保留非目标页 | 声明输入来源分支、基准或恢复 Artifact、目标页、优化目标与保留规则 |

没有额外业务字段时仍保留一个合法需求模块，便于 `/sync` 固定引用：

```yaml
version: 1
collection_prompt: 当前 Agent 没有额外需求字段。
fields: []
```

这些 Prompt 只描述当前 Agent 如何工作和如何检查自己的 DoD，不能写“完成后调用某个 Agent”或任何步骤跳转。

## 3. 三个固定 Workflow

Workflow 源文件使用 `context.steps[index]` 选择某个业务 Step 的结果。`/sync` 会把索引解析为该 Step 的稳定 `step_instance_id`；即使两个 Step 复用同一个 Agent，也能精确选择前一次或后一次结果。越界索引或非法 Step 依赖在 `/validate` 阶段阻断；`context_delta` 内部路径在运行时解析，路径缺失或来源 Step 失败会使 Invocation 失败。

### 3.1 `material_prepare/workflow.yaml`

```yaml
id: material_prepare
name: 旅游提案资料准备
description: 解析客户材料并补充可核验的当前交通与安全信息。
version: 1.0.0
input_description: >
  应包含用户目标、已确认需求，以及目的地 PDF、团队预算表和品牌模板的具体版本引用。

budget:
  max_tokens: 80000
  max_cost: 6.0

steps:
  - name: 资料解析与信息核验
    agent_ref: prepare_trip_context

outputs:
  - name: material_package
    from: context.steps[0].context.material_package
    description: 带来源位置的材料、预算、品牌和研究汇总。
  - name: source_register
    from: context.steps[0].context.source_register
    description: 当前交通、安全和材料事实的来源登记。

specialized:
  enabled: true
```

### 3.2 `deck_production/workflow.yaml`

```yaml
id: deck_production
name: 完整旅游客户提案
description: 从原始资料开始，生成、审核并验收一套 12 页可编辑旅游提案 PPT。
version: 1.0.0
input_description: >
  应包含用户目标、已确认需求，以及目的地 PDF、团队预算表和品牌模板的具体版本引用。

budget:
  max_tokens: 220000
  max_cost: 16.0

steps:
  - name: 准备客户资料
    agent_ref: prepare_trip_context
  - name: 生成提案方案
    agent_ref: create_deck_proposal
  - name: 构建并审核 PPT
    agent_ref: build_and_review_deck
  - name: 确认并发布交付
    agent_ref: deliver_deck

outputs:
  - name: final_pptx
    from: context.steps[3].context.published_artifacts.final_pptx
    description: 用户接受并已发布正式别名的可编辑 PPTX 具体版本。
  - name: source_register
    from: context.steps[0].context.source_register
    description: 最终提案所依据的来源登记。
  - name: review_report
    from: context.steps[2].context.review_report
    description: 对候选文件的布局、预算、引用、品牌和叙事审核结果。

specialized:
  enabled: true
```

### 3.3 `single_slide_optimize/workflow.yaml`

```yaml
id: single_slide_optimize
name: 优化指定 PPT 页面
description: 优化基准 PPTX 中的指定页面，重新构建并验收完整文件。
version: 1.0.0
input_description: >
  应包含基准 PPTX 具体版本、目标 slide_id、优化目标、依赖来源和品牌模板版本。

budget:
  max_tokens: 100000
  max_cost: 8.0

steps:
  - name: 优化指定页面
    agent_ref: optimize_target_slides
  - name: 重建并审核 PPT
    agent_ref: build_and_review_deck
  - name: 确认并发布交付
    agent_ref: deliver_deck

outputs:
  - name: final_pptx
    from: context.steps[2].context.published_artifacts.final_pptx
    description: 通过验收的新完整 PPTX 具体版本。
  - name: optimized_slide_versions
    from: context.steps[0].context.target_artifacts
    description: 被优化页面的新旧版本引用和变更摘要。
  - name: review_report
    from: context.steps[1].context.review_report
    description: 重建后完整文件的审核结果。

specialized:
  enabled: true
```

### 3.4 复用关系

```text
prepare_trip_context
  <- material_prepare
  <- deck_production

build_and_review_deck + deliver_deck
  <- deck_production
  <- single_slide_optimize

optimize_target_slides
  <- single_slide_optimize
  -> 自动失败重编时也可被主 Agent 选入本次 Plan
```

复用的是同一份 Agent 定义。自动协作从所有注册 Workflow 中获得这五个 Agent 的候选并集，但不会把某个 Agent 单独展示为专项功能。

## 4. `/sync`、generated assembly 与 `/validate`

### 4.1 `/sync` 的扫描顺序

```text
Tool 源码与侧车配置
  -> Tool contract 与 Hook 校验
  -> Agent 定义、Prompt、Requirements、Policy、Skill、Knowledge 解析
  -> Workflow Agent 引用和步骤校验
  -> 生成子 Agent 与子 Workflow 装配
  -> 生成根级 registry 和 effective policy
```

开发者不维护 Agent 或 Workflow Index。目录中每个符合约定的源定义由 `/sync` 扫描；同 ID、多重路径或引用冲突会阻断同步。

### 4.2 `trismind/generated/agent.yaml`

```yaml
# GENERATED BY DevKit. DO NOT EDIT BY HAND.
version: 1
managed_by: devkit

source:
  metadata: metadata.yaml
  config: trismind/config.yaml
  policy: trismind/policy.yaml
  main_prompt: prompts/system.md
  main_requirements: prompts/requirements.yaml

main_agent:
  prompt: prompts/system.md
  requirements: prompts/requirements.yaml
  tools:
    - user_interaction
  resolved_model:
    provider: openai
    id: gpt-5

registry:
  agents:
    prepare_trip_context: trismind/generated/agents/prepare_trip_context.yaml
    create_deck_proposal: trismind/generated/agents/create_deck_proposal.yaml
    build_and_review_deck: trismind/generated/agents/build_and_review_deck.yaml
    deliver_deck: trismind/generated/agents/deliver_deck.yaml
    optimize_target_slides: trismind/generated/agents/optimize_target_slides.yaml
  workflows:
    material_prepare: trismind/generated/workflows/material_prepare.yaml
    deck_production: trismind/generated/workflows/deck_production.yaml
    single_slide_optimize: trismind/generated/workflows/single_slide_optimize.yaml
  tools:
    artifact_writer: trismind/generated/tools/artifact_writer/tool.yaml
    brand_template_reader: trismind/generated/tools/brand_template_reader/tool.yaml
    extract_slide_context: trismind/generated/tools/extract_slide_context/tool.yaml
    file_reader: trismind/generated/tools/file_reader/tool.yaml
    ppt_preview: trismind/generated/tools/ppt_preview/tool.yaml
    publish_artifact: trismind/generated/tools/publish_artifact/tool.yaml
    render_deck: trismind/generated/tools/render_deck/tool.yaml
    spreadsheet_parser: trismind/generated/tools/spreadsheet_parser/tool.yaml
    url_fetcher: trismind/generated/tools/url_fetcher/tool.yaml
    web_search: trismind/generated/tools/web_search/tool.yaml
  platform_tools:
    user_interaction: platform://tools/user_interaction@1

automatic:
  agent_candidates:
    - prepare_trip_context
    - create_deck_proposal
    - build_and_review_deck
    - deliver_deck
    - optimize_target_slides
  budget_source: trismind/config.yaml#auto.budget

effective_policy: trismind/generated/effective_policy.yaml
```

### 4.3 子 Agent 装配

`trismind/generated/agents/create_deck_proposal.yaml` 固定所有运行引用：

```yaml
# GENERATED BY DevKit. DO NOT EDIT BY HAND.
id: create_deck_proposal
version: 1.0.0
source: agents/create_deck_proposal/agent.yaml
source_digest: sha256:<digest>
prompt:
  source: agents/create_deck_proposal/prompts/system.md
  digest: sha256:<digest>
requirements:
  source: agents/create_deck_proposal/prompts/requirements.yaml
  digest: sha256:<digest>
policy:
  source: agents/create_deck_proposal/policy.yaml
  resolved_model: {provider: anthropic, id: claude-opus-4-6}
  max_turns: 12
  timeout: 12m
  max_confirmation_rounds: 2
skills:
  - id: travel-proposal-storytelling
    source: skills/travel-proposal-storytelling/SKILL.md
    digest: sha256:<digest>
  - id: ppt-information-design
    source: skills/ppt-information-design/SKILL.md
    digest: sha256:<digest>
  - id: source-aware-writing
    source: skills/source-aware-writing/SKILL.md
    digest: sha256:<digest>
tools:
  - id: user_interaction
    source: platform://tools/user_interaction@1
    digest: sha256:<platform-contract-digest>
  - id: artifact_writer
    source: trismind/generated/tools/artifact_writer/tool.yaml
    version: 1.0.0
    contract_digest: sha256:<digest>
    hooks_digest: sha256:<digest>
  - id: brand_template_reader
    source: trismind/generated/tools/brand_template_reader/tool.yaml
    version: 1.0.0
    contract_digest: sha256:<digest>
    hooks_digest: sha256:<digest>
knowledge:
  - knowledge/travel-proposal-method.md
  - knowledge/ppt-layout-guidelines.md
  - knowledge/brand-usage-rules.md
dod_digest: sha256:<digest>
```

子 Workflow 装配会把只含两个源字段的 Step 编译为可寻址实例。例如：

```yaml
id: deck_production
source: workflows/deck_production/workflow.yaml
source_digest: sha256:<digest>
steps:
  - step_instance_id: s01_prepare_customer_materials
    name: 准备客户资料
    agent_ref: prepare_trip_context
  - step_instance_id: s02_create_proposal
    name: 生成提案方案
    agent_ref: create_deck_proposal
  - step_instance_id: s03_build_review
    name: 构建并审核 PPT
    agent_ref: build_and_review_deck
  - step_instance_id: s04_deliver
    name: 确认并发布交付
    agent_ref: deliver_deck
resolved_outputs:
  final_pptx: context.steps.s04_deliver.context.published_artifacts.final_pptx
```

`step_instance_id` 是 generated/Run 字段，不是开发者可在 `workflow.yaml` 中增加的第三个 Step 字段。

每个自定义 Tool 的 generated 文件都包含源码 digest、侧车 digest、生成的输入输出 contract digest 和 Hook digest；平台内置 Tool 使用带版本的 `platform://` 引用。Run 创建时把这些解析结果连同 Agent、Workflow 一起复制到 Run Snapshot。之后即使开发者重新 `/sync`，正在运行的 Run 也继续使用已冻结版本。

### 4.4 `/validate` 检查项

`/validate` 必须覆盖：

- metadata、config、项目 Policy 的 Schema；
- 根级和 Agent 级 Requirements 字段冲突；
- Agent ID、Prompt、Policy、Skill、Tool、Knowledge 和 DoD；
- Agent Policy 模型配置二选一、回合与超时范围；
- Tool 代码 contract 与侧车 ID 一致；
- Agent 的每个 Tool 引用都能解析为 generated contract 或带版本的平台 Tool，且 contract/Hook digest 完整；
- Hook 事件、类型、字段、Policy 和异步只观察约束；
- 同一 Tool/Event 最多一个同步变更型 Hook；
- Workflow Step 只有 `name` 和 `agent_ref`；
- Step 名称在当前 Workflow 唯一；
- Workflow 预算和输出选择器格式，以及 `steps[index]` 到稳定实例 ID 的解析；
- generated 文件是否缺失或落后于源 digest。

generated 缺失、过期或引用冲突时，`/validate` 和 `/run` 都必须阻断，并提示先执行 `/sync`。
