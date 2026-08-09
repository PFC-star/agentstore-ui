# Task Plan: DevKit Prototype P0 Interaction Migration

## Goal

Modify the DevKit prototype under `原型/` so the runtime launched by `./venv/bin/python devkit_v04.py` follows the v0.4.2 interaction design closely enough for the developer journey demo to run.

## Source Of Truth

- P0: `项目管理/agent-store-overall-pdr(2).md`
- Interaction: `项目管理/devkit产品交互设计.md`
- Gap checklist: `原型/DevKit_v04_交互设计差异文档.md`
- Runtime entry: `原型/devkit_v04.py`
- Runtime implementation: `原型/devkit/`

## Phases

| Phase | Status | Input | Output | Acceptance |
|---|---|---|---|---|
| 1. Setup and baseline | complete | Existing diff doc, code tree | Plan files and focused scope | P0 scope is explicit |
| 2. Run lifecycle + `/run plan-*` | complete | P0-01, P0-05 | Updated state/app/handlers/UI hints | `/plan` is a migration hint; run completion waits for next prompt without blocking project commands |
| 3. `/tool mcp` migration | complete | P0-02 | Tool command delegates MCP subcommands; help/completion updated | `/tool mcp auth github` works; `/mcp` gives migration hint |
| 4. Waterfall OP migration | complete | P0-03, P0-04 | OP builders and tests use approval/tool_call semantics | Removed old OPs from the main runtime path |
| 5. Governance files | complete | P0-06 | `/new`/`/init` create policy/tdc/mcp and avoid overwrite | New projects contain governance files |
| 6. Focused tests and doc journey sanity | complete | Tests + §23 journey | Updated focused tests and verification logs | Focused suite passes |

## DoD

- Developer journey commands prefer `/run --plan`, `/run plan-*`, and `/tool mcp`.
- Run lifecycle separates executing from waiting for next prompt.
- Project commands are available after `run_end`.
- Waterfall no longer presents removed OPs as the main runtime path.
- Focused headless tests pass for the changed surfaces.

## Errors Encountered

| Error | Attempt | Resolution |
|---|---|---|
| Test strings broke after mechanical migration | Batch-replaced `/plan` with `/run --plan "test"` | Fixed Python string quoting and lifecycle assertions manually |
| Waterfall tests still expected old prompt layer labels | Ran `test_waterfall` after OP migration | Updated assertions to L1-L7 and `trace_ref` |
| Integration tail-window assertion missed `run_end` | Checked only last 8 messages after new artifact output | Switched assertion to all OPs in the stream |
| Statusbar indentation broke after patch | `py_compile` caught `IndentationError` in `statusbar.py` | Fixed hint block indentation and reran focused tests |

## Continuation Scope 2026-06-10

Additional P2 closure completed after the first migration batch:

- Run-state semantics now distinguish `executing`, `waiting_prompt`, `waiting_approval`, and `waiting_user`.
- `/run` start output now exposes mock `effective_run_config` details: plan/capability, effective policy, allowlists, auth, budget, and TDC.
- `tdc_decision` now covers the PRD2/TDC four dimensions and explains triggered rules.
- Focused tests were added for observability and for preventing nested prompt execution while a run is actually executing.

## Developer Journey Closure 2026-06-10

Additional §23 journey acceptance has been completed:

- J1-J5 journey coverage lives in `原型/devkit/tests/test_developer_journey.py`.
- The journey now validates all major scripted inputs from §23.10-23.15 without relying on ad hoc manual interpretation.
- The manual path launched by `./venv/bin/python devkit_v04.py` should now support the intended sequence:
  `/login`, `/new market-research-agent ... full`, resource scaffolds, `/prompt list`, `/prompt render-preview`, `/doctor`, editable `/run`, plan step operations, MCP add/auth/approval, workspace cloud/missing states, submit/review/diff/resubmit.
