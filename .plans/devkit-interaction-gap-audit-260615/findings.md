# DevKit Interaction Gap Audit Findings

## Initial Repository Scan

- Repository is a documentation-first Agent Store repo, per `AGENTS.md`.
- Relevant implementation/prototype files surfaced by `rg --files` and content search:
  - `原型/devkit/`
  - `原型/devkit_v04_legacy.py`
  - `原型/devkit_prototype_simple.py`
  - `原型/demo_projects/market-research-agent-demo/`
  - `原型/MISSING_FEATURES.md`
  - `原型/完成总结.md`
  - `项目管理/devkit产品交互设计.md`
  - `项目管理/devkit产品设计文档总纲V2.md`
  - `项目管理/agent-store-overall-pdr(2).md`
  - `项目管理/05_DevKit一期原型页面细化_第一批*.html`

## Constraints Confirmed

- PRD2 has highest priority when product semantics conflict.
- DevKit interaction details should follow `devkit产品交互设计.md`.
- This round is an audit/backlog round: no implementation code changes.

## Open Findings

## Source Requirements Extracted

- `devkit产品交互设计.md` v0.4.2 is the only terminal interaction spec.
- MCP commands should appear as `/tool mcp ...`; top-level `/mcp` is migration-only.
- DevKit provides scaffolding, run/test/submit/trace/MCP tooling only; no AI-assisted editing.
- `/run` owns plan behavior through `plan_control`: `none`, `locked`, `editable`.
- `/run` without prompt should enter/resume session/workspace but not execute.
- Policy/effective controls should converge to `auto_allow`, `user_confirm`, `deny`.
- Tool/skill skeletons should be static templates, then edited by developers through `$EDITOR`.

## Implementation Inventory

- Current command implementation: `原型/devkit/commands/handlers.py`.
- REPL/input routing: `原型/devkit/app.py`.
- Completion: `原型/devkit/ui/completion.py`.
- Current demo: `原型/demo_projects/market-research-agent-demo/`.
- Legacy or stale references: `原型/devkit_v04_legacy.py`, `原型/devkit_prototype_simple.py`, `原型/MISSING_FEATURES.md`.

## Key Gaps

- No `cmd_policy` and no `/policy` completion entry.
- `/tool new` generated template still mixes capability declarations with control strategies.
- `/skill import` and `/tool import` are absent from current main implementation.
- `/tool validate`, `/tool schema`, and `/tool test` are mostly static mock outputs.
- `/run --capability` is listed in completion but not parsed.
- `/run --plan` without value does not open the specified plan-control selector.
- `/submit` supports version options but preflight is static success/warning.
- Current `/new` template uses `agent.yaml + .trismind/*`; demo uses `metadata.yaml + trismind/* + tools/mcp/mcp.yaml`.
- Demo tool examples are closer to the new user convention than `/tool new` output.
- Skill structure conflicts: interaction doc says `<name>.skill.yaml + <name>.md`; demo and user requirement prefer `SKILL.md` per agentskills.io.
