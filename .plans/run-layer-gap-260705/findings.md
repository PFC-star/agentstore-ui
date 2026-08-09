# Findings

## Sources
- `项目管理/devkit产品交互设计.md`
- `原型/DevKit_开发者旅程实现差异文档_20260703.md`
- Current implementation under `原型/devkit`

## Initial Anchors
- Run-related interaction design is mainly in `项目管理/devkit产品交互设计.md` §13, §19, §20.4, §23.14, and §23.16.
- The old full gap document has a run section at `原型/DevKit_开发者旅程实现差异文档_20260703.md` lines around 703-770, but parts are stale because current code now parses `--session`, `--approval`, and unknown run flags.

## Current Implementation Notes
- Run scope now uses the allowlist `help/mode/artifacts/diff/exit`; plain text appends the next prompt.
- `cmd_run()` still parses project-layer setup flags: `--session`, `--workspace`, `--plan`, `--approval`, and `--capability`. `/run --end` returns `run.command.removed` and points to Run `/exit`.
- `/run` without prompt renders the setup boundary in headless mode: `run.setup`, `Session picker`, `Workspace picker`, `Mode picker`, and `session.started`.
- `Plan ▸ e` writes `.trismind/sessions/<session_id>/plan.yaml` and enters the unified built-in `Editor ▸` page.
- Approval waiting renders `Approval ▸` with picker labels. Hidden y/n/d aliases remain only as compatibility input; visible UI and tests use `Allow once`, `Deny`, and `Details`.
- 2026-07-06 audit found one remaining Run help leak: the command rows were correct, but the footer still displayed blocked commands (`/login /submit /test /approve ...`) as a negative list. This has been removed, and tests now assert forbidden commands are absent from the full Run help output.

## 2026-07-05 Implementation Slice 1

Implemented:

- Run scope command allowlist is now `plain text`, `/help`, `/mode`, `/artifacts`, `/diff`, `/exit`.
- Run `/help` has a dedicated run-scope table.
- Run scope slash routing blocks `/login`, `/submit`, `/test`, `/approve`, `/approval`, `/reject`, `/skip`, and `/run "..."` before legacy handlers can execute.
- Completion and statusbar no longer surface `/approve`, `/skip`, `/run --end`, `/test`, or `/submit` while in Run scope.
- Added minimal `Mode ▸` state via `/mode`, with pending `set plan=...` / `set approval=...` changes applied only on Enter.
- Topbar now renders both `plan:<mode>` and `approval:<behavior>`.
- Added `原型/devkit/tests/test_run_scope_commands.py`.

Verified:

- `python -m devkit.tests.test_run_scope_commands`
- `python -m py_compile devkit/app.py devkit/state.py devkit/commands/handlers.py devkit/ui/completion.py devkit/ui/statusbar.py devkit/ui/topbar.py devkit/ui/stream.py devkit/tests/test_run_scope_commands.py`
- `python -m devkit.tests.test_devkit_scope`
- `git diff --check` for touched code files.

Status:

- `resolve_wait_block()` has been split for `Approval ▸`, `Choice ▸`, and `Input ▸`. It still keeps hidden y/n/d aliases for compatibility, but the visible UI and tests use picker labels.
- Legacy plan and approval slash handlers are no longer part of the Run command surface. `/approve`, `/reject`, `/skip`, `/run plan-*`, `/run step/from`, and `/run --end` are blocked in Run scope or emit removed-command migration messages if reached from old paths.
- Waterfall artifacts and finish output now use the market research demo artifacts and `turn.completed`. `build_run_end()` remains only as a backward-compatible alias in `op_builders.py`.

## 2026-07-05 Implementation Slice 2

Implemented:

- `approval.required` now renders a dedicated `Approval ▸` panel with `Allow once`, `Deny`, and `Details`; no option is preselected and the visible UI no longer teaches y/n/d answers.
- `Approval ▸ Details` shows payload details and keeps the run paused in the approval panel.
- `Approval ▸ Deny` clears the wait block and returns to `run:<session_id> ▸` waiting for the next prompt without requiring a reason command.
- The market research trigger `研究 AI coding assistants 的定价...` now pauses on `user.ask` and opens `Choice ▸` with `US`, `EU`, `Global`, `Custom`.
- `Choice ▸ Custom` opens `Input ▸`; entering a custom region records `query.rewritten` and continues the run.
- `test_run_scope_commands.py` now covers Approval, Choice, and Input panels.

Verified:

- `python -m devkit.tests.test_run_scope_commands`
- `python -m py_compile devkit/app.py devkit/commands/handlers.py devkit/tests/test_run_scope_commands.py`
- `python -m devkit.tests.test_devkit_scope`
- `git diff --check` for touched files.

Status:

- Old compatibility aliases in `resolve_wait_block()` still accept y/n/d for non-visible test compatibility, but all visible UI and Run-scope tests use picker labels.
- `Plan ▸` owns editable plan behavior with panel actions and input/editor subflows.
- Finish OPs and artifact names are converted to `turn.completed`, `reports/`, `data/`, and `evidence/`.

## 2026-07-05 Implementation Slice 3

Implemented:

- `Plan ▸` owns editable plan review. The current target surface is: before approval, `Start execution`, `Other information`, `e Editor`, `j/k`, and `Exit run`; after approval, `s` step and `c` continue. Earlier `Regenerate plan`, `i/a` insert, and `dd/delete` actions are superseded by the latest UX comments and should return removed-action feedback.
- `/approve`, `/reject`, `/skip`, `/run plan-*`, `/run step/from`, and `/run --end` are no longer executable Run interactions. They are blocked by the Run router or converted to removed-command messages.
- Run Waterfall now writes `reports/ai-coding-assistants.md`, `data/pricing.csv`, and `evidence/sources.jsonl`.
- Completion OPs now render `turn.completed`; `run_end` remains only as an internal compatibility alias.
- Run `/artifacts` and `/diff` list the new market research artifact paths.
- `test_run_scope_commands.py` covers Plan page behavior, blocked legacy commands, Waterfall artifacts, and `turn.completed`.
- `test_waterfall.py` now asserts Approval panel wording, market research file previews, and `turn.completed`.
- Ctrl+C interrupt summary no longer crashes when `project_path` is missing.

Verified:

- `python -m devkit.tests.test_run_scope_commands`
- `python -m devkit.tests.test_waterfall`
- `python -m devkit.tests.test_devkit_scope`
- `python -m py_compile devkit/app.py devkit/commands/handlers.py devkit/op_builders.py devkit/models.py devkit/ui/completion.py devkit/tests/test_run_scope_commands.py devkit/tests/test_waterfall.py devkit/tests/test_p2.py`
- `git diff --check` for touched Run files.

Known residual:

- `python -m devkit.tests.test_p2` has been migrated and now passes. The old independent `/resume` expectations were intentionally replaced with current `/run --session/--workspace` setup semantics.

## 2026-07-06 Implementation Slice 4

Implemented:

- `/run` without prompt now explicitly emits the setup sequence expected by §23.13: `run.setup`, `Session picker`, `Workspace picker`, `Mode picker`, and `session.started`.
- The Run setup output records selected `plan=<mode>` and `approval=<behavior>` before entering `run:<session_id> ▸` waiting for prompt.
- `test_p2.py` no longer uses the removed `/new p <path> full` setup. It creates a minimal project state directly so Run tests exercise the current command surface.
- `test_p2.py` now verifies `run.start` effective config output, including `effective_run_config.yaml`, `plan_control`, `capability_tier`, `effective_policy`, `tool_allowlist`, `budget`, and `tdc`.
- The old independent `/resume` test was migrated to the current design: `/resume` is unavailable, while project-layer `/run --session <id> --workspace <id>` restores or switches sessions/workspaces.

Verified:

- `python -m devkit.tests.test_p2`
- `python -m devkit.tests.test_run_scope_commands`
- `python -m devkit.tests.test_waterfall`
- `python -m devkit.tests.test_devkit_scope`
- `python -m py_compile devkit/commands/handlers.py devkit/tests/test_p2.py devkit/tests/test_run_scope_commands.py`
- `git diff --check` for the touched Run setup and plan files.

## 2026-07-06 Implementation Slice 5

Implemented:

- Ctrl+C interrupt panel now shows `Run interrupted at event_07`, partial writes, and the trace path.
- Interrupt choices now include `Keep partial outputs`, `Revert files touched in this run`, `Show diff`, `Continue from event_07`, and `Exit run`.
- `D` / Show diff renders current partial artifact paths and remains in `interrupt_choice`.
- `C` / Continue emits `resume.from_event` with `event_07` and returns to `executing`.
- Statusbar interrupt hint now shows `K/R/D/C/E`.
- P2 interrupt tests now assert partial writes, trace, partial diff, and `resume.from_event`.

Verified:

- `python -m devkit.tests.test_p2`
- `python -m devkit.tests.test_run_scope_commands`
- `python -m py_compile devkit/app.py devkit/ui/statusbar.py devkit/tests/test_p2.py`

Known residual:

- `R` is still prototype-level revert: it records the revert decision and summary, but does not perform real file rollback. This matches the previous prototype boundary and remains a lower-level workspace implementation task.

## 2026-07-06 Implementation Slice 6

Implemented:

- Run `/exit` now emits `run.exited` with the concrete session, workspace, `snapshot snap_005`, `artifacts 3`, trace path, and `next project scope`.
- The previous vague `current run artifacts retained` output was removed.
- `test_run_scope_commands.py` now asserts the full `/exit` summary.

Verified:

- `python -m devkit.tests.test_run_scope_commands`
- `python -m devkit.tests.test_p2`
- `python -m py_compile devkit/commands/handlers.py devkit/tests/test_run_scope_commands.py`

## 2026-07-06 Implementation Slice 7

Implemented:

- `Plan ▸ e` now opens the session-scoped plan file through the unified built-in `Editor ▸` flow instead of only printing a simulated editor result.
- The plan file path is `.trismind/sessions/<session_id>/plan.yaml`.
- `test_run_scope_commands.py` asserts that `Plan ▸ e` enters `current_page=Editor`, sets `pending_editor`, renders the Editor panel, and can exit through `:q!`.

Verified:

- `python -m devkit.tests.test_run_scope_commands`
- `python -m py_compile devkit/commands/handlers.py devkit/tests/test_run_scope_commands.py`

## 2026-07-06 Implementation Slice 8

Implemented:

- Closed `RUN-P2-02` by adding structured budget, TDC, audit, and workspace snapshot fields.
- `run.start` now prints stable `budget.max_turns`, `budget.max_tool_calls`, `budget.max_cost`, `tdc.dod`, `tdc.role_constraints`, `tdc.fact_consistency`, `tdc.semantic_redlines`, and `audit.actor/action/resource/result`.
- `approval.required`, `approval.resolved`, `tdc_decision`, `file_write`, `workspace_snapshot`, `turn.completed`, and `run.exited` now expose structured audit or snapshot fields.
- `test_p2.py` now inspects OP section paths directly, so coverage is against structured nodes rather than only rendered text.
- `DevKit_Run层命令实现差异清单_20260705.md` marks `RUN-P2-02` as converged with current verification commands.

Verified:

- `python -m devkit.tests.test_p2`
- `python -m devkit.tests.test_run_scope_commands`
- `python -m devkit.tests.test_waterfall`
- `python -m devkit.tests.test_devkit_scope`
- `python -m py_compile devkit/op_builders.py devkit/commands/handlers.py devkit/tests/test_p2.py devkit/tests/test_run_scope_commands.py`
- `git diff --check` for touched Run files.

## 2026-07-06 Implementation Slice 9

Implemented:

- Closed `RUN-P2-01` by adding focused Run NORMAL-mode coverage to `test_run_scope_commands.py`.
- Verified `j/k`, `Enter`, `c`, `E/W`, `T`, `/pattern`, `n/N`, `:diff`, `:open-trace`, `:next-error`, `:write <path>`, `:q`, and `Esc` in Run NORMAL context.
- Fixed `Esc` in Run NORMAL to collapse the selected OP and return to INSERT, matching the interaction design.
- Fixed `:write <path>` trace export to create nested parent directories for relative paths such as `normal/trace.json`.
- Verified `Shift+P` and `Shift+A` do not open the Mode picker or mutate plan/approval mode.
- `DevKit_Run层命令实现差异清单_20260705.md` marks `RUN-P2-01` as converged.

Verified:

- `python -m devkit.tests.test_run_scope_commands`
- `python -m devkit.tests.test_p2`
- `python -m devkit.tests.test_waterfall`
- `python -m devkit.tests.test_devkit_scope`
- `python -m py_compile devkit/app.py devkit/commands/handlers.py devkit/tests/test_run_scope_commands.py`
- `git diff --check` for touched Run files.

## 2026-07-06 Implementation Slice 10

Implemented:

- Closed `RUN-P1-03` by routing follow-up plain text through `append_run_prompt()` instead of directly calling `_execute_run()`.
- Follow-up prompts now emit `prompt.appended` with `session`, `turn`, `plan`, `approval`, and fixed Topbar state.
- Follow-up prompts now inherit the current `plan_control` / `approval_behavior`: `locked` shows a read-only Plan before execution, `editable` enters `Plan ▸` and waits, and `none` executes directly.
- `test_run_scope_commands.py` now covers locked and editable multi-turn inheritance via `check_multiturn_mode_inheritance()`.
- `DevKit_Run层命令实现差异清单_20260705.md` marks `RUN-P1-03` as converged.

Verified:

- `python -m devkit.tests.test_run_scope_commands`
- `python -m devkit.tests.test_p2`
- `python -m devkit.tests.test_waterfall`
- `python -m devkit.tests.test_devkit_scope`
- `python -m py_compile devkit/app.py devkit/commands/handlers.py devkit/tests/test_run_scope_commands.py`
- `git diff --check` for touched Run files.

## 2026-07-06 Implementation Slice 11

Implemented:

- Closed the remaining `RUN-P1-01` Waterfall interaction gap against the latest §23.13 comments.
- Market research `Choice ▸` branches now emit distinct feedback for `US`, `EU`, `Global`, and `Custom` instead of a generic region line.
- `Choice ▸ Custom` now treats empty input as a real submitted value: it emits `input.validation_failed`, keeps the run paused, and stays in `Input ▸`.
- Network approval now has two real pauses: approving `https://cursor.com/pricing` with `Allow once` fetches only that URL and then opens a second `Approval ▸` for `https://github.com/features/copilot/plans`.
- The second approval supports `Allow this host for current session`; only after it resolves does the run fetch remaining official sources, export the market research artifacts, snapshot the workspace, and emit `turn.completed`.
- `Approval ▸ Details` now reports the policy path for the current target host instead of always mentioning `cursor.com`.
- `DevKit_Run层命令实现差异清单_20260705.md` marks `RUN-P1-01` as converged and records `RUN-P1-02` as partially converged for the current demo-specific Choice/Input routes.

Verified:

- `python -m devkit.tests.test_run_scope_commands`
- `python -m devkit.tests.test_p2`
- `python -m devkit.tests.test_waterfall`
- `python -m devkit.tests.test_devkit_scope`
- `python -m py_compile devkit/app.py devkit/commands/handlers.py devkit/tests/test_run_scope_commands.py`

## 2026-07-06 Implementation Slice 12

Implemented:

- Removed the remaining positive Plan rendering hints for `/approve`, plan add/delete/edit slash commands, `i/a`, `dd`, and `Regenerate plan` from `ui/stream.py`.
- Added `ExecutionPlan.phase` so `render_plan()` can distinguish draft editable plans from approved editable plans.
- Locked plan rendering now shows `Accept and execute` / `Other information` instead of the old auto-executing wording.
- Editable Plan statusbar now branches by phase: before approval it shows `Start execution`, `Other information`, `e Editor`, and `j/k`; after approval it shows only `s/c` execution controls and `Exit run`.
- Added `run_mode_source` to state and command output so setup, explicit `/run` flags, `/mode`, and follow-up prompts report where the active plan/approval/capability mode came from.
- Strengthened editable Plan execution behavior: the Plan Editor has explicit `j/k` movement coverage, approved plans reject additional conversation or editor edits with `plan.frozen`, and `Plan ▸ c` reports the selected start step/title before continuing.

Verified:

- `python -m devkit.tests.test_run_scope_commands`
- `python -m devkit.tests.test_p1`
- `python -m devkit.tests.test_p2`
- `python -m devkit.tests.test_waterfall`
- `python -m devkit.tests.test_devkit_scope`
- `python -m py_compile devkit/state.py devkit/models.py devkit/ui/stream.py devkit/ui/statusbar.py devkit/commands/handlers.py devkit/tests/test_run_scope_commands.py`

## Final Output
- Created `原型/DevKit_Run层命令实现差异清单_20260705.md`.
- The document is Run-layer-only and keeps project-layer commands such as `/submit`, `/review`, `/test`, `/workspace`, and `/resume` as blocked/negative assertions rather than Run commands.
- 2026-07-06 status refresh: the gap document now distinguishes original gaps from current convergence status. Remaining tracked boundaries are generic future `user.ask` abstraction beyond the current demo routes and real workspace rollback for interrupt revert.
- Verification: `git diff --check` passed.

## 2026-07-05 Run Scope Revision
- User clarified that Run layer keeps `/help`, but Run `/help` must only show Run-layer commands.
- `/reject` has no reason argument.
- `/back`, `/skip`, and `/run --end` are removed from Run layer; `/exit` is the only Run exit command.
- Latest user comments supersede the earlier `/approval` and `/plan` picker idea: Run INSERT should expose only plain text, `/help`, `/mode`, `/artifacts`, `/diff`, and `/exit`.
- `/mode` opens `Mode ▸` and controls both `plan_control` and `approval behavior`; the selected state must be shown in a fixed Topbar/status position.
- Approval is model-initiated only: `approval.required` opens `Approval ▸`; there are no `/approve`, `/approval`, or `/reject` Run commands.
- Editable plan actions are not slash commands. `Plan ▸` uses conversation feedback and the built-in `Editor ▸`; `/step`, `/from`, `/plan-edit`, `/plan-add`, `/plan-del`, and `/plan-move` are removed from Run INSERT.
- Approval/user choice flows should enter dedicated pages such as `Approval ▸`, `Choice ▸`, `Confirm ▸`, `Input ▸`, or `Editor ▸`.

## 2026-07-05 Run Waterfall UX Revision

- After the prompt shows `run:<session_id> ▸`, task prompts must be plain text. `/run "<prompt>"` is only a project-layer entry form.
- The main Run prototype should begin with `plan=locked approval=confirm`; editable mode must only appear after `/run` setup selected editable or after an explicit `/mode` picker transition.
- The market research demo Waterfall must be shown in the primary flow, not only as a later abstract example.
- `Choice ▸` and `Approval ▸` must pause without a preselected answer. The document now shows separate branches for `Choice ▸ US`, `Choice ▸ Custom`, `Approval ▸ Allow once`, `Approval ▸ Deny`, and `Approval ▸ Details`.
- `Plan ▸` editable interactions now use `Other information`, `e Editor`, and explicit `Start execution`; `s/c` appear only after approval. Insert panel, delete action, and regenerate action are removed from the target UX.

## 2026-07-06 Capability and Plan Semantics Revision

- Run mode now includes model capability: `basic` / `advanced` / `auto`.
- Capability switching uses the existing Run `/mode` picker; no extra Run INSERT command is added.
- Topbar/status output must always show `plan:<mode> · approval:<behavior> · capability:<tier>`.
- Project-layer `/run` accepts `--capability basic|advanced|auto`, including Chinese aliases in the prototype (`普通` -> `basic`, `高级` -> `advanced`, `自动` -> `auto`).
- `plan:locked` no longer means auto-execute after a read-only plan. It pauses on `Plan ▸` and offers only `Accept and execute` and `Other information`.
- `plan:locked` does not open `Choice ▸ user.ask`; `Other information` is plan feedback (`plan_feedback_not_user_ask`), and accepting executes with an auto/global scope when needed.
- Tool/network governance still applies in locked mode: after `Accept and execute`, market research network fetches pause in `Approval ▸`.
- `plan:editable` owns the full main waterfall: model asks for missing region -> user answers -> editable plan is generated -> user can accept, edit in `Editor ▸`, or provide conversational feedback -> after `Start execution`, user can step or continue -> tool approval -> turn completion.
- Updated tests are in `devkit/tests/test_run_scope_commands.py`: locked accept with tool approval, editable pre-plan Choice, editable `Other information`, step/continue, and multi-approval completion.

## 2026-07-06 Follow-up Audit

- Most P0/P1 headings in `DevKit_Run层命令实现差异清单_20260705.md` still use the original "current implementation gap" wording even where code/tests now cover the behavior.
- Superseded finding: the temporary `Plan ▸ dd` delete-confirmation path is no longer part of the target UX. The latest design removes inline delete; structural changes go through `Editor ▸`, and `Plan ▸ dd` should return removed-action feedback.

## 2026-07-06 Run UX Comment Revision

- Updated §23.13 so the Run prompt examples under `run:<session_id> ▸` never use `/run "<prompt>"`; prompt text is plain input after setup.
- Moved the explicit `/mode` picker before the editable main flow so `plan_control=editable` is never introduced without `/run --plan editable` setup or a confirmed `/mode` transition.
- Expanded the main Waterfall to show real pauses and branch feedback: Choice invalid input, Choice Esc pause, Custom empty input, EU/Global query rewrites, multiple Approval pauses, Details staying in Approval, and Deny without a reason command.
- Updated `原型/DevKit_Run层命令实现差异清单_20260705.md` comment coverage so these latest review comments map to `RUN-P0-02`, `RUN-P0-03`, `RUN-P0-04`, `RUN-P0-05`, `RUN-P0-06`, `RUN-P1-01`, and `RUN-P1-02`.

## 2026-07-06 Code Cleanup Audit

- Removed remaining positive implementation paths for inline editable-plan insert/delete/regenerate:
  `resolve_pending_plan_action()` now only accepts locked/editable feedback states, and old insert/delete pending states return removed-action feedback if encountered.
- Deleted legacy `_plan_add`, `_plan_del`, `_plan_move`, `_plan_edit`, and `_reload_plan_file` helpers. The only Plan structural edit path is now `Plan ▸ e` into the built-in `Editor ▸`, backed by `_load_plan_editor_file()`.
- Updated Run NORMAL Plan key handling: `j/k` move selection, `e` opens Editor, `s/c` delegate to the Plan state machine, and `Enter/i/a/d/p` no longer mutate the plan.
- Updated `test_p1.py` so it no longer treats `/approve`, `/run plan-*`, `/skip`, inline step edit, insert, delete, paste, or `run_end` as valid Run behavior.
- `test_developer_journey.py`, `test_integration.py`, and `test_p3.py` still contain broader project-layer legacy assumptions outside this Run slice; their current failures are not evidence against the Run command surface, but they should be handled in the project-layer cleanup track.

## 2026-07-06 Generic Confirm Wait Block

- Added a model-triggered `pending_wait_block.kind=user_confirm` route that renders as `Confirm ▸` instead of a Run slash command.
- `Confirm ▸` has no default answer. Invalid input returns `confirm.invalid`; `Esc` records `run.paused` and keeps the page active.
- `Confirm ▸ No` records `user.answer selected No`, skips the optional step, and returns to `run:<session_id> ▸`.
- `Confirm ▸ Yes` records confirmation, continues the Waterfall, writes the market research artifacts, and returns to Run prompt after `turn.completed`.
- `devkit/tests/test_run_scope_commands.py` now covers invalid, Esc, No, and Yes branches for the generic Confirm wait block.
