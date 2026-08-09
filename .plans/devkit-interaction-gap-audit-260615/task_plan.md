# DevKit Interaction Gap Audit Plan

## Goal

根据 `项目管理/devkit产品交互设计.md`，系统梳理 AgentStore 仓库中 DevKit/原型交互相关内容与代码尚未实现或不一致的功能。本轮按用户要求先不写实现代码。

## Source Priority

1. P0: `项目管理/agent-store-overall-pdr(2).md`
2. P1: `项目管理/devkit产品设计文档总纲V2.md`
3. Interaction source: `项目管理/devkit产品交互设计.md`
4. Existing implementation/prototype: `原型/devkit/`, `原型/devkit_v04*.py`, `原型/demo_projects/market-research-agent-demo/`, `项目管理/*原型*`

## Scope

- CLI 命令交互
- `/tool`, `/skill`, `/mcp`, `/policy`, `/run`, `/submit` 流程
- 原型 demo 中的配置展示方式
- 开发者编辑体验
- 生成区/可编辑区展示和注释
- 字段、命令、说明、示例与交互设计文档的不一致项

## Phases

| Phase | Status | Input | Output | Acceptance |
|---|---|---|---|---|
| 1. Establish plan | complete | AGENTS.md, plan-with-files | `.plans/...` files | Plan, findings, progress files exist |
| 2. Read source docs | complete | PRD2, 总纲 V2, 交互设计 | Extracted requirements | Requirements are traceable to files/sections |
| 3. Locate implementation | complete | `rg`, repo tree | Implementation inventory | Relevant files listed with roles |
| 4. Compare commands/flows | complete | Requirements + code | Gap matrix | Covers requested command groups |
| 5. Compare demo/config UX | complete | Demo files + docs | Config display/editing gaps | Covers editable/generated zones and policy semantics |
| 6. Produce backlog document | complete | Findings | Markdown report | Prioritized actionable list with evidence and next steps |

## DoD

- Uses PRD2 and 总纲 V2 as semantic guardrails.
- Treats `devkit产品交互设计.md` as the primary interaction reference.
- Does not invent implementation locations; all file references come from `rg`/file reads.
- Does not modify DevKit implementation code in this round.
- Produces a traceable gap/backlog report in the repository.

## Errors Encountered

| Error | Attempt | Resolution |
|---|---|---|
| `/Users/amstroy/.codex/skills/.system/plan-with-files/SKILL.md` missing | Tried system skill path from skill list | Used repository skill path `.agents/skills/plan-with-files/SKILL.md` |
