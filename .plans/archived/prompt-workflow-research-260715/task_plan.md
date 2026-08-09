# Task Plan: Prompt Workflow 现状调研

## Goal
基于 PRD2 优先级梳理当前 Prompt Workflow 的流程、约束与主要问题，形成可追溯的初步认知。

## Current Phase
Complete

## Phases

### Phase 1: 范围与文档定位
- [x] 明确用户目标为调研诊断，不进入方案设计
- [x] 定位 P0-P2 中相关章节及 Prompt Workflow 专项文档
- [x] 记录文档依据与版本关系
- **Status:** complete

### Phase 2: 当前流程还原
- [x] 还原入口、编排、执行、反馈与回流链路
- [x] 标记 Agent/Session/Thread/Mode/Workspace/TDC 的参与点
- [x] 区分已定义、原型已实现与待设计内容
- **Status:** complete

### Phase 3: 问题诊断
- [x] 识别流程断点、语义冲突和缺失约束
- [x] 按影响与依据整理问题
- [ ] 显式记录 MVP 假设
- [x] 显式记录 MVP 假设
- **Status:** complete

### Phase 4: 校验与交付
- [x] 复核结论是否符合 PRD2 优先级
- [x] 汇总完成项、未完成项、风险与下一步
- [x] 向用户交付初步理解
- **Status:** complete

## Key Questions
1. 当前 Prompt Workflow 从创建到运行、评测、回流的完整流程是什么？
2. Prompt、Workflow、Profile、TDC 与核心运行时对象分别如何关联？
3. 文档目前存在哪些冲突、断点、不可验证点和实现缺口？

## Decisions Made
| Decision | Rationale |
|----------|-----------|
| 只做读取与诊断，不修改产品文档 | 用户要求先形成初步了解 |
| 以 PRD2 为最终校验基线 | 遵循 AGENTS.md 的 P0 优先级 |

## Errors Encountered
| Error | Attempt | Resolution |
|-------|---------|------------|
| shellenv 尝试调用 `/bin/ps` 被沙箱拒绝 | 1 | 不影响命令结果，后续忽略该环境噪声 |

## Notes
- 直接相关文档也必须接受 PRD2 和 P1 总纲的语义校验。
