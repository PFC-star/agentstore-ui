# Prototype Interaction Diff Findings

## Initial Scope Discovery

- `git status --short` shows an existing modified file: `项目管理/devkit产品交互设计.md`.
- `原型/devkit_v04.py` is the runtime entrypoint requested by the user.
- The prototype has both a modular implementation under `原型/devkit/` and older monolithic prototypes such as `devkit_v04_legacy.py`, `devkit_prototype.py`, and backups.
- Root-level prototype tests and guide docs are present and likely stale: `test_all_phases.py`, `test_j1_journey.py`, `test_mcp_commands.py`, `P0_验证指南.md`, `P1_验证指南.md`, `P2_验证指南.md`, `README.md`, `USAGE.md`.

## Known High-Risk Mismatch Keywords

- Old standalone commands: `/plan`, `/mcp`.
- Old Waterfall concepts: `sub_ops`, `mcp_call`, `permission_decision`, `user_interaction`.
- Old MCP auth command hints: `/mcp auth` instead of `/tool mcp auth`.
- Old plan editing hints: `/plan edit/del/add/move/reset` instead of `/run plan-*`.
- Old capability tier enum examples missing `auto`.

## Runtime Findings - First Pass

- `原型/devkit_v04.py` is only a compatibility shim; implementation lives in `原型/devkit/`.
- `原型/devkit/state.py` still uses `workspace_mode: "append"` with comment `append / write`; current spec requires workspace modes `versioned`, `direct`, `readonly`.
- `原型/devkit/app.py` command availability still treats `mcp` and `plan` as project-layer commands, while current spec routes plan controls through `/run --plan` and MCP through `/tool mcp`.
- `原型/devkit/app.py` has a `pending_interaction` concept and comments tied to `user_interaction`; current spec uses waiting blocks `approval.required` and `user.ask`.
- `原型/devkit/models.py` still lists OP types `mcp_call`, `model_output`, `user_interaction`, and `permission_decision`, and comments mention `sub_ops`; current spec removes those as run OPs and models MCP as `tool_call` with label `tool.mcp.<server>.<tool>`.
- `原型/devkit/ui/completion.py` still exposes top-level `/mcp` and `/plan`.
- `原型/devkit/ui/statusbar.py` and `原型/devkit/ui/stream.py` still show plan hints using `/plan edit/del/add`; current spec uses `/run plan-edit`, `/run plan-add`, `/run plan-del`, `/run plan-move`, `/run plan-reset`.

## Spec Findings - v0.4.2 Second Pass

- `项目管理/devkit产品交互设计.md` is now v0.4.2 dated 2026-06-10 and explicitly calls itself the only interaction spec.
- v0.4.2 adds/clarifies large surfaces that the first diff pass only partially covered:
  - REPL skeleton, topbar/statusbar/inputbar behavior, status symbols, ctx/cost/plan dynamic rules.
  - INSERT/NORMAL mode behavior, prefix routing (`/`, `@`, `!`, `#`) and plain-text routing only during a running session.
  - `/run` without prompt must enter/resume a session and workspace only, without starting Waterfall execution.
  - editable plan uses Kiro-like Requirement -> Design -> Task phases, capability tier defaults to `advanced`, and writes `plan_context_summary`.
  - command completion requires fuzzy ranking, unavailable-command reasons, path completion, bash history completion, and unknown-command suggestions.
  - startup/onboarding/login/open/delete/download flows are part of the interaction surface.
  - online/offline mode gates `/submit`, `/review`, cloud open/download/upload, and `/tool mcp auth`.
  - project scaffolding now includes `.trismind/policy.yaml`, config keys, test cases, workspace, source/reference-separated skill/tool/prompt files.
  - DevKit must not provide AI authoring commands; it only scaffolds, runs, tests, submits, reviews, traces, and edits via `$EDITOR`.
  - `/workspace` has a full lifecycle: list/show/new/edit/upload/download/archive/delete/clean plus local/cloud/missing state handling.
  - `/submit`, `/review`, `/rewind`, `/resume`, `/compact`, `/usage`, `/quota`, `/upgrade`, `/env`, `/alias`, `/theme`, `/search`, `/help schema` need explicit classification in the gap document if prototype lacks them or implements stale versions.

## Runtime/Test Findings - Second Pass

- `Handler._finish_run()` sets `run_state = "running"` after `run_end`; this conflates “ready for next prompt” with “currently executing” and breaks command availability semantics.
- `_cmd_available()` disables `/diff` during `running`, while v0.4.2 allows `/diff` in the run layer. It also only checks `running`, not waiting/plan states.
- `/run` without prompt can still enter `run.start` and produce Waterfall in non-TTY paths; spec requires session/workspace selection only.
- `/new` writes `agent.yaml` and `.trismind/config.toml` directly and does not generate `policy.yaml`, `tdc.yaml`, or `mcp.yaml`.
- `/init` only backfills `test/cases`, `workspace`, `.trismind`, and `agent.yaml`; governance files are missing.
- `/doctor` does not check governance files, effective policy, MCP export allowlist, or TDC configuration.
- `completion.ALL_COMMANDS` and `cmd_help()` still expose `/plan` and `/mcp`, and omit `/workspace`; `/test` completion still exposes `--watch`.
- `test_p1.py` has an assertion that cwd `agent.yaml` should not auto-open, conflicting with v0.4.2 startup semantics.
- `test_p2.py` expects plain run completion to leave `run_state == "running"`, conflicting with the needed run lifecycle split.
- Root tests (`test_all_phases.py`, `test_run_fix.py`, `test_j1_journey.py`, `test_mcp_commands.py`) use the legacy `CommandHandler`/`UI` shim and should be marked legacy or rewritten.
