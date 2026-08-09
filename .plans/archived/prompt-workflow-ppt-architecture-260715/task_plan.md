# Task Plan: Prompt Workflow 混合编排架构（PPT 示例）

## Goal
产出一份可向他人完整讲解的 Markdown 设计文档，详细说明开发者如何设计灵活/固定 Workflow、节点和契约，执行引擎如何编排，以及 PPT 任务如何端到端运行与返工。

## Current Phase
Complete

## Phases

### Phase 1: 依据与范围收敛
- [x] 复核 PRD2、总纲 V2 和 Prompt Workflow v0.2 的相关约束
- [x] 明确目标架构与当前规范的差异/假设
- [x] 确定文档目录与验收标准
- **Status:** complete

### Phase 2: 架构与设计产物
- [x] 定义统一对象模型与节点类型
- [x] 定义灵活 Workflow 的完整编排规则
- [x] 定义固定 `ppt_build` Workflow 的节点图与契约
- [x] 给出开发者目录和配置示例
- **Status:** complete

### Phase 3: 引擎与端到端执行
- [x] 定义 Planner/Validator/Scheduler/Executor/State/Trace 等职责
- [x] 展开一次完整 PPT 任务的事件序列
- [x] 展开动态修正、失效传播、固定子流程返工和人工确认
- **Status:** complete

### Phase 4: 可建设性与质量复核
- [x] 给出 MVP 建设边界、状态机、异常与验收标准
- [x] 从开发者、用户、平台治理三方检查可理解性
- [x] 复核 Mermaid、YAML 和术语一致性
- **Status:** complete

### Phase 5: 交付
- [x] 完成文档并记录依据、假设、风险和未完成项
- [x] 归档计划文件
- **Status:** complete

## Key Questions
1. 灵活 Workflow 的编排逻辑如何足够明确，又不把大模型退化成固定路由器？
2. 固定和灵活 Workflow 如何复用同一 Node Definition，并统一进入运行态？
3. 动态改图、子 Agent 汇报、Artifact、权限、TDC 和 Trace 如何形成可恢复闭环？
4. 哪些能力可在 MVP 落地，哪些必须后置？

## Decisions Made
| Decision | Rationale |
|----------|-----------|
| 使用“灵活顶层 Workflow + 固定复合 Workflow”作为贯穿方案 | 这是用户已认可并要求细化的方向 |
| 输出到 `项目管理/12_Prompt_Workflow混合编排架构_PPT示例.md` | 紧随现有 11 号专项文档，便于继续评审 |
| 固定/灵活 Workflow 共用 Node Definition 和运行引擎 | 避免两套节点、权限、Trace 和恢复语义 |

## Acceptance Criteria
- 灵活 Workflow 至少覆盖节点选择、依赖、路由、并行、Join、动态 Patch、失效传播、预算、权限、TDC、终止条件。
- `ppt_build` 必须以固定节点图呈现，并写清每个节点输入输出和失败路径。
- 端到端执行必须逐步说明计划版本、节点实例、Artifact、汇报、Gate、Patch 和最终交付。
- 明确区分 LLM 决策与执行引擎的确定性责任。
- 明确与 PRD2 首期“不以多 Agent 协作为必要条件”的范围关系。

## Errors Encountered
| Error | Attempt | Resolution |
|-------|---------|------------|
| shellenv 调用 `/bin/ps` 被沙箱拒绝 | 1 | 环境噪声，不影响读取和写入 |
| `apply_patch` 上下文顺序不匹配 | 1 | 读取当前文件后拆分补丁更新 |
