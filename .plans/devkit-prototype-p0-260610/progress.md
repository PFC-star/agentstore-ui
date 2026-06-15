# Progress: DevKit Prototype P0 Interaction Migration

## 2026-06-10

- Created implementation plan for P0 prototype migration.
- Loaded `executing-plans` and `ralph-wiggum` skill instructions because the user requested end-to-end implementation from a written diff.
- Decided to start with run lifecycle and command migration, then MCP and Waterfall.
- Completed P0 runtime migration for the focused developer journey:
  - `/run --plan` and `/run plan-*` are now the primary plan controls; `/plan` only returns a migration hint.
  - Run lifecycle now uses `executing` for active work and `waiting_prompt` after `run_end`.
  - `/tool mcp ...` is the primary MCP management path; `/mcp` only returns a migration hint.
  - Waterfall main path now uses `tool.mcp.github.create_issue`, `approval.required`, `approval.resolved`, `related_ops`, and `run_end`.
  - `/new` and `/init` create `.trismind/policy.yaml`, `.trismind/tdc.yaml`, and `.trismind/mcp.yaml` without overwriting existing seed files.
- Updated focused tests under `原型/devkit/tests/` to v0.4.2 semantics.
- Verification passed:
  - `./venv/bin/python -B -m py_compile devkit/app.py devkit/commands/handlers.py devkit/state.py devkit/models.py devkit/op_builders.py devkit/ui/statusbar.py devkit/ui/stream.py devkit/ui/completion.py devkit/tests/test_waterfall.py devkit/tests/test_p1.py devkit/tests/test_p2.py devkit/tests/test_p3.py devkit/tests/test_integration.py`
  - `./venv/bin/python -B -m devkit.tests.test_waterfall`
  - `./venv/bin/python -B -m devkit.tests.test_p1`
  - `./venv/bin/python -B -m devkit.tests.test_p2`
  - `./venv/bin/python -B -m devkit.tests.test_p3`
  - `./venv/bin/python -B -m devkit.tests.test_integration`
- Remaining follow-up:
  - Root-level legacy scripts and validation guides still contain old `/plan`, `/mcp`, and old OP examples.
  - Some generated `__pycache__` files are dirty from earlier runs; they were not intentionally edited.
  - P1 NORMAL navigation test still emits real render output in headless mode; it passes but is noisy.

## 2026-06-10 Continued

- Completed remaining P1/P2 runtime migration from the diff document:
  - Added workspace registry and `/workspace list/show/new/edit/download/upload/archive/delete/clean`.
  - Converted `/skill new`, `/tool new`, and `/prompt new` to source/reference-separated scaffolds.
  - Added `/prompt render-preview`, `/tool schema/test`, `/test --case`, and `test new` file output.
  - Added IDE-first `/diff --since=submit`.
  - Expanded `/submit` preflight and `/review --history/--watch` mock feedback loop.
  - Added dotted config keys: `run.default_capability_tier` and `workspace.default_mode`.
  - Added Kiro-style editable plan phases: requirement -> design -> task.
  - Added cwd `agent.yaml` auto-open and `/open` cloud/missing mock handling.
  - Added safer `/delete` project confirmation model while preserving legacy session deletion.
  - Updated `devkit_v04.py` header to v0.4.2 current semantics.
  - Marked old P0/P1/P2 validation guides and root-level legacy scripts as legacy; updated README/USAGE current path notes.
- Verification passed after this batch:
  - `./venv/bin/python -B -m py_compile ...`
  - `./venv/bin/python -B -m devkit.tests.test_waterfall`
  - `./venv/bin/python -B -m devkit.tests.test_p1`
  - `./venv/bin/python -B -m devkit.tests.test_p2`
  - `./venv/bin/python -B -m devkit.tests.test_p3`
  - `./venv/bin/python -B -m devkit.tests.test_input`
  - `./venv/bin/python -B -m devkit.tests.test_integration`
- Remaining known caveats:
  - Focused P1 test still emits real render output during NORMAL trace navigation; assertion passes.
  - Legacy files intentionally still contain old tokens under explicit LEGACY headers.
  - `__pycache__` files are dirty from local test execution and were not intentionally edited.

## 2026-06-10 Continued 2

- Resumed remaining interaction-design migration against `原型/DevKit_v04_交互设计差异文档.md`, focusing on uncovered P2 observability and run-state semantics.
- Completed additional runtime fixes:
  - Renamed active approval wait state from generic `waiting` to `waiting_approval` while keeping legacy `waiting` only as a tolerated compatibility value in rendering guards.
  - Updated status/input hints to distinguish `executing`, `waiting_prompt`, `waiting_approval`, and `waiting_user`.
  - Prevented plain text entered during actual `executing` state from starting a nested run turn; text is accepted as the next prompt only after `run_end` / `waiting_prompt`.
  - Expanded `/run` start telemetry with `effective_run_config.yaml`, `plan_control`, `capability_tier`, `effective_policy`, tool/skill allowlists, auth, budget, and TDC summary.
  - Expanded `tdc_decision` with PRD2-aligned four dimensions: DoD, role constraints, fact consistency, semantic redlines, plus triggered rules and developer-readable reason.
- Added focused regression coverage:
  - `test_tdc_decision_four_dimensions`
  - `test_run_start_effective_config`
  - `test_run_end_budget_and_termination_reason`
  - `test_executing_text_does_not_start_nested_turn`
  - Updated approval tests to assert `waiting_approval`.
- Verification passed:
  - `./venv/bin/python -B -m py_compile devkit/app.py devkit/commands/handlers.py devkit/state.py devkit/op_builders.py devkit/ui/statusbar.py devkit/tests/test_p1.py devkit/tests/test_p2.py devkit/tests/test_p3.py devkit/tests/test_waterfall.py devkit/tests/test_integration.py devkit/tests/test_input.py`
  - `./venv/bin/python -B -m devkit.tests.test_waterfall`
  - `./venv/bin/python -B -m devkit.tests.test_p1`
  - `./venv/bin/python -B -m devkit.tests.test_p2`
  - `./venv/bin/python -B -m devkit.tests.test_p3`
  - `./venv/bin/python -B -m devkit.tests.test_input`
  - `./venv/bin/python -B -m devkit.tests.test_integration`
- Remaining known caveats:
  - P1 NORMAL navigation test still emits real render output in headless mode; assertions pass.
  - `rg` still finds old tokens in explicit migration hints, legacy compatibility guards, generated `__pycache__`, and the diff document itself.
  - `__pycache__` files remain dirty from local test execution and were not intentionally edited.

## 2026-06-10 Continued 3

- Completed the remaining §23 developer journey hardening requested by the user.
- Added a dedicated headless journey test: `devkit/tests/test_developer_journey.py`.
- Covered the manual validation path from `项目管理/devkit产品交互设计.md` §23.10-23.15:
  - J1: `market-research-agent` creation, governance files, Skill/Tool/Prompt scaffolds, prompt list/render-preview, doctor.
  - J2: editable plan requirement text input -> design -> task, quoted `/run plan-add`, `/run plan-move`, `/run plan-del`, `/run step`, `/run from`.
  - J3: `/tool mcp add`, approval payload `d`, allow once `y`, auth-required failure, `/tool mcp auth github`, successful retry.
  - J4: workspace `local`, `local+cloud`, `cloud`, and `missing` states, upload/download/delete.
  - J5: submit, review watch/status, feedback file paths, manual edit/test/diff, second submit.
- Runtime fixes completed for the journey:
  - Plain text during `requirement_phase` now confirms requirements and advances to `design_phase`.
  - `/run step <n>` now emits focused OP output and pauses at `plan_paused`; `/run from <n>` emits `plan.partial_run` then completes.
  - `/run plan-add 'tdc citation_check min_sources=3'` now handles quoted script input.
  - `/tool mcp add` without a name now follows the demo shortcut and installs GitHub after showing discover/export allowlist.
  - Approval `y` now fails with `auth_event CONNECTION_REQUIRED` when GitHub MCP is unauthenticated, then succeeds after `/tool mcp auth github`.
  - `/workspace list/upload/download/delete` now exposes the journey's cloud and missing workspace states.
  - `/edit` skips launching an interactive editor in non-TTY test mode while preserving TTY editor behavior.
  - `/review` feedback now uses the §23 file paths and CHANGES_REQUESTED status.
- Verification passed:
  - `./venv/bin/python -B -m py_compile devkit/app.py devkit/commands/handlers.py devkit/state.py devkit/models.py devkit/op_builders.py devkit/ui/statusbar.py devkit/ui/stream.py devkit/ui/completion.py devkit/tests/test_developer_journey.py devkit/tests/test_waterfall.py devkit/tests/test_p1.py devkit/tests/test_p2.py devkit/tests/test_p3.py devkit/tests/test_input.py devkit/tests/test_integration.py`
  - `./venv/bin/python -B -m devkit.tests.test_developer_journey`
  - `./venv/bin/python -B -m devkit.tests.test_waterfall`
  - `./venv/bin/python -B -m devkit.tests.test_p1`
  - `./venv/bin/python -B -m devkit.tests.test_p2`
  - `./venv/bin/python -B -m devkit.tests.test_p3`
  - `./venv/bin/python -B -m devkit.tests.test_input`
  - `./venv/bin/python -B -m devkit.tests.test_integration`
- Scan results:
  - `rg "mcp_call|permission_decision|user_interaction|sub_ops|model_output" 原型/devkit --glob '*.py'` returns no matches.
  - `/plan` and `/mcp` remain only as migration hints, documentation text, and tests asserting they are not top-level primary commands.

## 2026-06-10 Continued 4

- Performed an additional overall implementation audit against `原型/DevKit_v04_交互设计差异文档.md` and `项目管理/devkit产品交互设计.md` §23.10-23.15.
- Closed two remaining journey-level gaps found during the audit:
  - `/run --workspace ws_cloud_017` and the interactive `/run` workspace picker now enter a `workspace.download_path` waiting block for cloud-only workspaces; entering a path downloads the workspace, marks it `local+cloud`, switches the active workspace, and resumes the session waiting for a prompt.
  - Workspace registry preservation was fixed so `_ensure_workspace()` no longer downgrades an existing `local+cloud` workspace back to `local`.
  - `plan.yaml` reload now validates missing `target` fields and duplicate ids, and reports a concrete `plan.validate failed` error with `/run plan-edit`, `/run plan-reset`, and `E` jump suggestions.
- Added/expanded coverage:
  - `test_developer_journey.py` now covers the §23.13 cloud workspace selection and download-path wait flow.
  - `test_p1.py` now covers broken `plan.yaml` save validation for a missing `target`.
- Verification passed:
  - `./venv/bin/python -B -m py_compile devkit/app.py devkit/commands/handlers.py devkit/state.py devkit/models.py devkit/op_builders.py devkit/ui/statusbar.py devkit/ui/stream.py devkit/ui/completion.py devkit/tests/test_developer_journey.py devkit/tests/test_waterfall.py devkit/tests/test_p1.py devkit/tests/test_p2.py devkit/tests/test_p3.py devkit/tests/test_input.py devkit/tests/test_integration.py`
  - `./venv/bin/python -B -m devkit.tests.test_developer_journey`
  - `./venv/bin/python -B -m devkit.tests.test_p1`
  - `./venv/bin/python -B -m devkit.tests.test_p2`
  - `./venv/bin/python -B -m devkit.tests.test_p3`
  - `./venv/bin/python -B -m devkit.tests.test_waterfall`
  - `./venv/bin/python -B -m devkit.tests.test_input`
  - `./venv/bin/python -B -m devkit.tests.test_integration`
- Current audit result:
  - No runtime Python matches remain for removed OP names: `mcp_call`, `permission_decision`, `user_interaction`, `sub_ops`, `model_output`.
  - Remaining `/plan` and `/mcp` matches are migration hints, explicit legacy documents/scripts, or tests asserting the old top-level commands are not primary.
