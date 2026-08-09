# DevKit Fixes 260607 Task Plan

## Goal

Bring the DevKit prototype in `原型/devkit/` back in line with `项目管理/devkit产品交互设计.md` v0.4 and the handoff priorities.

## Authority

- P0 interaction authority: `项目管理/devkit产品交互设计.md` v0.4
- Handoff: `HANDOFF.md`
- Repository rule: PRD2 remains the highest product-level authority; this task is scoped to DevKit prototype interaction parity.

## Phases

| Phase | Status | Inputs | Outputs | Acceptance |
|---|---|---|---|---|
| 1. Context and plan | complete | `HANDOFF.md`, v0.4 design doc, current code | `.plans/devkit-fixes-260607/` files | Plan captures P0/P1 scope and known risks |
| 2. P0 fixes | complete | `app.py` banner and NORMAL loop | Startup no longer auto-switches project from cwd; `j` moves down and `k` moves up | `test_p1` includes focused banner and jk regression checks |
| 3. P1 guards and prefix verification | complete | `cmd_submit()`, `run_bash()` tests | `cmd_submit(None)` safe; `!bash` path verified | `test_p1`, `test_input`, and `test_integration` pass |
| 4. Waterfall §13.1 parity | complete | `op_builders.py`, `ui/waterfall.py`, `tests/test_waterfall.py`, design §13.1 | Expanded OP details include required fields | `test_waterfall` and `test_integration` pass with `sub_ops (6)` restored |
| 5. Regression | complete | Existing test suite subset | Test evidence in progress log | `test_p1`, input, waterfall, integration all pass |
| 6. Core interaction expansion | complete | User-approved implementation plan, design §§13.4/13.5/13.7/20 | Approval multi-branch mock, assistant response OP, error/trace navigation, command matrix | `test_p1`, `test_waterfall`, `test_p3`, `test_input`, `test_integration` pass |

## Errors Encountered

| Error | Attempt | Resolution |
|---|---|---|

## Risks

- Existing untracked files (`.agents/`, `AGENTS.md`, `HANDOFF.md`) appear user-provided and must not be removed.
- Manual TUI validation may be limited by non-interactive terminal constraints; prefer unit-level tests and targeted function calls where possible.
- `test_p1` NORMAL trace navigation calls render and prints a full TUI frame during tests; behavior is existing render coupling, not a failing assertion.
