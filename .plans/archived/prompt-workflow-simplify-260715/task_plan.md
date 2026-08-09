# Task Plan: 简化 Prompt Workflow 架构文档

## Goal
将 PPT 混合编排架构文档改成易读、字段清楚、流程完整的版本，明确共享 Node Registry、DoD、开发者目录和固定/灵活 Workflow 的关系。

## Current Phase
Complete

## Phases
### Phase 1: 现状与简化范围
- [x] 阅读现有文档结构和用户反馈对应章节
- [x] 定义必须保留、合并和删除的内容
- **Status:** complete

### Phase 2: 文档重构
- [x] 增加共享 Node Registry 设计
- [x] 简化并解释 DoD 和术语
- [x] 重写目录、软/硬定义文件和字段说明
- [x] 统一展示固定/灵活 Workflow 调用同一 Node 的完整流程
- [x] 增加两类 Gate 和 Node Report/Artifact 返回协议
- **Status:** complete

### Phase 3: 复核与交付
- [x] 检查用户是否能顺读完整流程
- [x] 检查字段示例与叙述一致
- [x] 保留必要的可建设性和边界说明
- [x] 归档计划
- **Status:** complete

## Decisions
| Decision | Rationale |
|----------|-----------|
| Node 只在 Registry 定义一次 | 固定和灵活 Workflow 共用同一执行能力 |
| DoD 用简单的完成条件列表表达 | 比复杂质量 DSL 更易理解和落地 |
| 先讲一条 PPT 主流程，再讲动态分支 | 让读者先建立整体心智模型 |

## Acceptance Criteria
- 明确回答固定/灵活 Workflow 如何调用同一个 Node。
- 解释 DoD、Node、Workflow、Plan、Artifact、Engine 等术语。
- 展示开发者目录、主要定义文件和字段含义。
- 以 PPT 为例，从定义到执行、返工和交付完整闭环。
- 删除或折叠不影响基本理解的高级规则。

## Errors Encountered
| Error | Attempt | Resolution |
|-------|---------|------------|
| 长篇替换补丁中有 Markdown 行缺少补丁前缀 | 1 | 改用工具自动为每行生成补丁前缀 |
| 第二次长篇替换仍出现补丁前缀遗漏 | 2 | 分批重写并使用自动前缀方式，成功完成 |
| 执行流程组合补丁的旧上下文不匹配 | 1 | 读取当前章节后拆成更小补丁 |
