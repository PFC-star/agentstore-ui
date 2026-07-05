# DevKit Gap Implementation Plan

## Goal

Implement the prototype changes required by `原型/DevKit_开发者旅程实现差异文档_20260703.md`, using `项目管理/devkit产品交互设计.md` §23 as the acceptance reference.

## Scope

- Repository: `/Users/amstroy/Downloads/AgentStore`
- Prototype code: `原型/devkit/**`
- Primary references:
  - `原型/DevKit_开发者旅程实现差异文档_20260703.md`
  - `项目管理/devkit产品交互设计.md`

## Version Management

- Base branch at start: `codex-devkit-interaction-revision-260610`
- Working branch: `codex-devkit-gap-implementation-260703`
- Note: `codex/` branch namespace could not be used because the repository already has incompatible refs/permissions; existing branch naming uses `codex-...`.

## Phases

| Phase | Status | Inputs | Outputs | Acceptance |
|---|---|---|---|---|
| 1. Baseline and strict tests | complete | Gap doc, current tests, prototype code | Updated §23-focused tests for P0 behavior | `devkit.tests.test_developer_journey` passes with new assertions |
| 2. Asset structure and config | complete | §23.1-23.3, §23.11 | `config.yaml`, generated contracts, doctor/build/sync updates | Full project assets match §23 paths in journey test |
| 3. Page scope and edit constraints | complete | §23.1, §23.3-23.4 | Page/scope state, generated readonly/path escape rejection, `edit.validation` | Prompt/Tool/etc. pages expose correct scope; edit safety tests pass |
| 4. Knowledge command group | complete | §23.5 | `knowledge list/add/edit/remove/validate/preview/reindex` | Knowledge flow outputs expected events and handles files/directories |
| 5. Tool and MCP alignment | in_progress | §23.8-23.9 | `tool.py + README.md`, generated tool schema, MCP additions | Tool schema/test and MCP show/edit/discovered/exports pass |
| 6. Workspace and Run setup | complete | §23.10, §23.13-23.14 | §23 workspace commands, strict run setup parsing and blocking | Workspace snapshot/revert/diff/prune and run setup tests pass |
| 7. P1 polish and regression | pending | §23.6, §23.12, §23.15-23.16 | Policy test, Test/Submit/Review failure states, docs cleanup | Legacy and new §23 regression tests pass |

## Current Batch After Gap Doc Update

The gap document was updated at 2026-07-03 18:54:38 CST and expanded P0 scope. Current batch is limited to:

- `/new --template full --path` full demo asset generation.
- `/new` no longer auto-opens the project or creates session/workspace.
- `/open <dir>` validates `metadata.yaml`.
- Page scope reflected in prompt label for page commands.
- Tests updated to open the project explicitly after creation.

## Risks

- Existing tests may encode legacy behavior; keep compatibility where possible, but update tests when legacy behavior conflicts with §23.
- Prototype is a Python TUI/mock, so some behaviors should remain deterministic mocks rather than real external actions.
- User or another session may modify files concurrently; check `git status` before each edit batch.

## Errors Encountered

| Error | Attempt | Resolution |
|---|---|---|
| `git switch -c codex/devkit-gap-implementation-260703` failed due ref namespace conflict | Create `codex/` branch | Use repository's existing `codex-...` naming style |
| `git switch -c codex-devkit-gap-implementation-260703` failed with `.git` write permission | Create branch in sandbox | Requested escalated permission and created branch |
