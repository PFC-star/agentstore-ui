# Findings & Decisions

## Requirements
- 重新生成更完整的混合 Prompt Workflow 架构。
- 灵活 Workflow 的编排规则必须详细、明确、可落地。
- 固定 `ppt_build` 必须由具体节点编排，而非文字步骤概述。
- 实际执行过程必须清晰到可以向他人讲懂。
- 输出为 Markdown 文档。

## Research Findings
- 前序讨论已收敛为：顶层灵活 Workflow 调度 Agent/Tool/Gate/Human/Workflow 节点，确定性任务封装为固定复合 Workflow。
- 固定和灵活 Workflow 应共用 Node Definition；每次运行均实例化为 Node Instance 和 Workflow Plan Instance。
- 子 Agent 应通过 Artifact + Structured Task Report 汇报；平级委派首期经核心编排器登记。
- PRD2 P0 规定 Session 是运行单元、Workspace 是独立工作对象、Artifact 是核心交付，Session 必须记录启动配置、模式、Workspace、Trace、产物和结束状态。
- PRD2 首期假设不做多 Agent 协作，只预留接口；目标架构必须给出可由单 Agent Core 顺序执行多个角色节点的 MVP 映射。
- 总纲 V2 要求 Prompt 不授予权限，所有源配置在运行前合成为 `effective_run_config`，运行器只信任合成结果。
- TDC 四维必须覆盖 DoD、角色、事实/引用和红线，最终交付前写 `tdc_decision`。
- 现有 v0.2 将 Prompt Workflow 定义为开发者阶段图；灵活顶层由 LLM 动态生成/修正图属于扩展设计，必须显式标注假设与兼容方式。
- v0.2 已定义 Stage 完成后的 output check、decision、handoff、capsule、switch precheck、confirm、commit 基线，可复用为 Node 完成后的统一提交协议。
- 图模型可复用 DAG、decision、join、human/quality/TDC gate、bounded loop；多 Agent 自由协作图不应进入首期默认能力。
- P2 核心组件架构明确标准输出应包含 `status/summary/data/errors/artifacts`，大输出只把摘要和引用放入上下文，全文进入 Artifact。
- P2 同样明确当前不做多 Agent 编排；MVP 可由单一 Agent Core 通过不同 Node Profile 顺序执行，未来替换为真实子 Agent Executor，而不改变 Workflow 契约。
- 固定 Workflow 的“固定”应解释为拓扑、合法路由和循环边界由开发者固定，不代表只能串行，也不代表节点不能使用大模型。

## Technical Decisions
| Decision | Rationale |
|----------|-----------|
| 大模型输出 Plan/Patch proposal，Engine 校验后才生效 | 保留语义灵活性，同时保证可治理和可恢复 |
| 固定 Workflow 可作为 `workflow` 类型复合节点 | 支持灵活顶层图复用稳定子流程 |
| 动态修改采用增量 Patch，而非整图重写 | 便于审计、冲突检测、失效传播和恢复 |
| 将现有 Stage 泛化为 Node，将固定 Workflow 表达为 composite Workflow Node | 保留现有语义并支持 Agent/Tool/Gate/Human/Workflow 多执行器 |
| 目标架构和 MVP 分层呈现 | 避免与 PRD2 首期范围冲突，也保证未来可演进 |

## Issues Encountered
| Issue | Resolution |
|-------|------------|
| 现有专项文档 MVP 与 PRD2 首期多 Agent 范围存在张力 | 文档区分目标架构与建议 MVP，不宣称当前已实现 |
| 首次计划更新补丁上下文顺序不匹配 | 拆分为更小补丁并基于当前文件内容更新 |

## Resources
- `项目管理/agent-store-overall-pdr(2).md`
- `项目管理/devkit产品设计文档总纲V2.md`
- `项目管理/11_DevKit Prompt Workflow设计细节.md`

## Delivery Summary
- 主文档：`项目管理/12_Prompt_Workflow混合编排架构_PPT示例.md`
- 目标架构已覆盖真正子 Agent；MVP 映射为单 Agent Core 多 Node Profile。
- 固定/灵活 Workflow 共用 Node Definition、Execution Engine、Plan Instance、Task Report、Artifact、Trace 和 TDC。
- 待产品确认项已集中在主文档第 17 章，不影响架构可实施性。
