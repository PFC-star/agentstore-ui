# DevKit Journey Comment Fix Plan

Goal: Update `项目管理/devkit产品交互设计.md` §23 and §24 to cover the second-round 51 diff comments, while preserving the first-round 23-comment fixes.

## Tasks

- [x] Update §23.1-§23.3 asset boundaries, scope-aware help, config/env variables, integrated Vim-like editor and validation journeys.
- [x] Update §23.4 Prompt Jinja2 variable and conditional rendering behavior.
- [x] Update §23.5 Knowledge commands to reuse edit/validate, and support file/folder knowledge sources with default and per-library retrieval config.
- [x] Update §23.6 Policy page flow, cat-like show, unified edit/validate, HTTP method controls and MCP policy refs.
- [x] Update §23.7-§23.9 Skill, Tool and MCP flows, including duplicate/import handling, `@tool` schema generation and editable `tools/mcp/*.yaml`.
- [x] Update §23.10-§23.15 Workspace, Sync, Test, Resume, Run, Submit and Review journeys.
- [x] Update §23.16 and §24 scope references.
- [x] Verify comment coverage, removed terms, required terms, code fences and whitespace.
- [x] Deepen §23 as a market-research-agent product-development demo with consistent competitors, variables, artifacts and command outputs.
- [x] Fix HTTP policy semantics so `network.methods.default` coexists with per-host method control and host-level control policy.
- [x] Fix Tool semantics so developer edits `tools/<name>/tool.py` and generated contract lives at `trismind/generated/tools/<name>/tool.yaml`.
- [x] Expand Run examples with `/run --session --workspace --plan --approval`, picker flow, and three plan modes that show session/workspace/approval.

## Acceptance

- Comments 1-51 have explicit coverage.
- §23 no longer presents removed commands in the developer journey menus.
- Knowledge retrieval parameters live in Knowledge-owned files, with `knowledge/retrieval.yaml` as project default and `knowledge/<name>/retrieval.yaml` as directory override.
- `/edit` supports terminal editing, INSERT/NORMAL modes, save validation, field set and field-not-found failures.
- Tool and MCP examples distinguish developer-editable source files from generated read-only files.
- Run setup includes session/workspace pickers, plan control, approval mode and interactive no-prompt start.
- §23 uses one consistent market research demo: `AI coding assistants`, competitors `Cursor / GitHub Copilot / Claude Code / Windsurf`, and artifacts `reports/ai-coding-assistants.md`, `data/pricing.csv`, `evidence/sources.jsonl`.
- `network.methods.default` remains valid and per-host `network.methods.hosts.<host>` overrides it.
- `tools/market_research_exporter/tool.yaml` is not a developer-edited file in §23.
