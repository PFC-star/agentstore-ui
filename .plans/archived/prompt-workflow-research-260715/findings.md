# Findings & Decisions

## Requirements
- 阅读当前 Prompt Workflow 相关文档，形成初步认知。
- 重点说明现有流程及其存在的问题。
- 结论需遵循 PRD2 优先级，并覆盖双运行环境、核心对象、权限治理和 TDC。

## Research Findings
- 仓库存在专项文档 `项目管理/11_DevKit Prompt Workflow设计细节.md`。
- 核心校验材料至少包括 PRD2、DevKit 总纲 V2、总纲修订策略，以及 P2 三份架构/组件文档。
- 仓库是文档型仓库；需要区分规范描述、实施方案、原型现状，避免把文档设计误称为已实现能力。
- PRD2 把 Prompt、Workflow、Skill、Tool、Knowledge、规则与评测经验视为 Agent 知识资产；普通用户不应理解或配置这些底层对象。
- PRD2 的用户运行基线是 `Agent Asset → Session + Workspace → Artifact`，Session 隔离上下文和过程，Workspace 可跨 Agent/Session 复用。
- 总纲 V2 定义 Prompt Stack：平台根、企业治理、开发者 Agent、Tool/Skill 局部、运行环境、用户任务；下层不能突破上层约束，Prompt 本身不能授予工具权限。
- 总纲 V2 要求运行前生成 `effective_run_config`，运行器只信任合成结果；Trace 需覆盖 Prompt 渲染、Plan、Tool/Skill/MCP、权限、Artifact 与 TDC。
- 专项文档扩展出 Workflow 排列、Stage Profile、Workflow Plan Instance、Stage Capsule、Transition Record、Dispatcher、切换机制和控制流，并定义三种运行模式。
- `09_DevKit总纲修订策略.md` 明确 `mode` 只表示 `cwork|kiro`，`prompt_style` 和 `permission_profile` 是不同维度；因此专项文档中的“三种运行模式”需核查是否发生术语碰撞。
- 专项文档将核心矛盾概括为：纯模型动态规划灵活但不稳定，传统工作流稳定但僵硬；其解法是 Prompt 描述阶段目标/判断标准/可变策略，Workflow 约束阶段边界/控制流/切换/权限/质量。
- 当前主链路可概括为：选择 Workflow → 生成 Workflow Plan Instance 与 User Plan Brief → 执行 Stage/Stage Plan → 写 Stage Capsule → decision point → continue/repair/ask_user/switch → switch precheck、权限与 TDC 重算 → Transition Record、Trace、Artifact。
- Dispatcher 使用模型理解语义，但必须输出结构化 decision；跨 workflow 切换要求安全切换点、用户确认策略、权限增量检查和 Transition Record。
- 权限语义基本符合总纲：workflow/stage 只声明期望能力，最终由 agent allowlist、policy、workspace、平台/企业政策合成 `effective_policy`；Plan Patch 不得授权。
- TDC 被设置在 workflow 全局、最终输出、切换前后等 gate，但专项文档以 `tdc.workflow_checks/quality_gates/switch_checks` 示例表达，需要核查它与唯一权威 `.trismind/tdc.yaml` 的归属是否冲突或重复。
- 专项文档 MVP 同时包含图控制流、三运行方式、自然语言 Plan Patch、模型 Dispatcher、动态切换、handoff、Transition、Trace、验证/调试/测试/提交链路，范围显著偏大。

## Preliminary Issues
1. `mode` 术语疑似冲突：P1 修订策略限定为 `cwork|kiro`，专项文档又用 `flexible|guided|workflow` 表示计划控制方式。
2. Workflow/Stage/TDC/effective config 的配置归属可能重复，存在多源真相风险。
3. MVP 跨越配置 DSL、运行器、TUI、Trace、测试、审核多个系统，难以一次形成可验证闭环。
4. 模型 Dispatcher、模型 evaluator、模型 handoff 摘要均引入非确定性，但当前主要依赖 routing tests，整体可复现性仍需评估。
5. `Flexible With Plan` 明示“展示计划可调整，但执行不承诺严格遵循 graph”，这会造成用户所见计划与真实执行语义分裂，只能靠偏离解释补救。
6. Stage Profile 的 input/output 可以只是描述且 `required:false`，Stage Capsule 又主要由模型摘要生成；跨阶段事实一致性缺少强类型契约和确定性校验底座。
7. 当前原型检索到的仍是 `plan_control=none|locked|editable`、通用 `/mode` picker 和 ExecutionPlan；尚未发现 Dispatcher、Stage Capsule、Transition Record、`/workflow` 命令的实现证据。
8. 专项文档状态是“设计细节 v0.2”，且声明不替代 PRD2/总纲/交互规范；它应被视为候选详细设计，而非已落地当前态。

## Technical Decisions
| Decision | Rationale |
|----------|-----------|
| 按 P0→P1→专项文档→P2/实现差异的顺序阅读 | 先固定最高层语义，再判断细节是否一致 |
| 将专项文档定义为“目标设计态”，将原型定义为“当前实现态” | 专项文档自述为补充设计，且原型缺少其核心对象的实现证据 |

## MVP Assumptions
- 第一版应优先证明一个 workflow、顺序 stage、确定性 gate、人工确认、Artifact/Trace/TDC 闭环；动态跨 workflow 调度不应成为首个闭环的前置条件。
- `mode=cwork|kiro` 保持 P1 定义；计划约束继续使用独立字段 `plan_control`，避免再创造第二套 mode。
- Stage 间最少需要结构化 envelope 和 artifact 引用；纯自然语言摘要只能作为补充，不能成为事实传递的唯一载体。
- Workflow 规则、权限和 TDC 的源配置必须各有唯一权威位置，运行前统一编译进 `effective_run_config`。

## Issues Encountered
| Issue | Resolution |
|-------|------------|
| 文档数量多且存在历史稿 | 用关键词和标题定位相关章节，只在冲突时追溯低优先级材料 |

## Resources
- `项目管理/agent-store-overall-pdr(2).md`
- `项目管理/devkit产品设计文档总纲V2.md`
- `项目管理/09_DevKit总纲修订策略.md`
- `项目管理/11_DevKit Prompt Workflow设计细节.md`

## Visual/Browser Findings
- 本任务暂不涉及视觉或浏览器材料。
