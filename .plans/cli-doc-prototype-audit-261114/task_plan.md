# Task Plan: CLI 4.1–4.5 文档与原型一致性审计

## Goal
系统比对 `docs/cli/4-1` 至 `4-5` 与当前 `原型/devkit` 的可观察命令契约，交付带证据、优先级和修订顺序的差异清单与执行计划。

## Current Phase
Complete

## Phases

### Phase 1: 范围与基线发现
- [x] 确认目标文档及主原型目录
- [x] 提取文档声明的命令、参数、作用域与交互行为
- [x] 确认原型的当前入口、命令层与契约测试
- **Status:** complete

### Phase 2: 逐章契约比对
- [x] 对 4.1–4.5 逐项建立文档—原型映射
- [x] 标注缺失、命名/参数不符、行为不符和文档遗漏
- [x] 为每项差异保留文件与行号证据
- **Status:** complete

### Phase 3: 风险核验
- [x] 用现有契约测试及命令帮助验证高风险差异
- [x] 区分历史/遗留代码与当前可达行为
- **Status:** complete

### Phase 4: 计划与交付
- [x] 按影响和修复归属排序
- [x] 给出文档修订计划与验收清单
- **Status:** complete

### Phase 5: 已确认差异修正
- [x] 修正 Knowledge `add` 的命令摘要，不再描述为复制文件
- [x] 修正 Knowledge 路径交互提示，明确允许项目外绝对路径
- [x] 修正 MCP remote URL 文案为 HTTPS
- [x] 修正 Tool `list` 命令摘要，使其与分 scope 的文档及现有实现一致
- [x] 添加或更新对应契约测试并运行回归
- **Status:** complete

### Phase 6: 第二轮逐点审计
- [x] 重新核验 MCP add 的 Remote / Local 入口及二级配置能力
- [x] 逐章复查命令摘要、参数、交互提示、列表动作与错误文案
- [x] 记录新增差异；P3 启动参数覆盖不纳入本轮
- **Status:** complete

## Key Questions
1. 4.1–4.5 规定的规范命令，是否都能从当前原型入口执行并符合参数/作用域/输出契约？
2. 哪些不一致来自文档滞后，哪些是原型未实现或实现偏离？

## Decisions Made

| Decision | Rationale |
|---|---|
| 以当前 `原型/devkit` 与其 canonical/document contract tests 为主基线 | 原型内明确标注这是 4.1–4.5 的 canonical command layer，可避免误把 legacy 文件当成现状。 |
| 首轮先审计后计划，第二轮按用户确认项实施修复 | 保持“先了解、再计划、后修正”的顺序。 |
| MCP `add` 的 Remote / Local 选择视为已支持 | canonical 交互已明确提供两种来源；后续只继续核验 headers/auth/env/工具启用等二级能力。 |
| P3 启动参数覆盖不处理 | 用户明确要求忽略。 |

## Errors Encountered

| Error | Attempt | Resolution |
|---|---:|---|
| 无 | 1 | — |
