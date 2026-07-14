# Run Layer Command Gap Check and Implementation

## Goal
Create a run-layer-only implementation gap document comparing the current DevKit prototype code with the developer journey requirements for Run, Waterfall, approval, planning, multi-turn interaction, and interruption, then incrementally update prototype code to move toward that document.

## Scope
- Include only commands and interactions after project-layer `/run` enters the Run scope.
- Compare against `项目管理/devkit产品交互设计.md` §23 run-related sections and `原型/DevKit_开发者旅程实现差异文档_20260703.md`.
- Use PRD2 semantics when product intent conflicts with older drafts.
- Focus on code gaps: implementation must move toward the interaction design document.

## Out of Scope
- Project-layer command whitelist and pre-run setup, except where run entry state affects run-layer commands.
- Non-run sections of the developer journey.

## Phases
- [x] Create plan files.
- [x] Identify run-related document anchors and expected command set.
- [x] Inspect current prototype run command implementation and tests.
- [x] Compare old gap document with current findings.
- [x] Write run-layer-only gap document.
- [x] Verify scope, terminology, and file consistency.
- [x] Implement first Run P0 slice: Run allowlist, Run `/help`, blocked legacy commands, minimal `/mode` picker, statusbar/completion/topbar alignment.
- [x] Implement Approval/Choice dedicated page behavior instead of inline y/n/d answers.
- [x] Implement Plan page behavior for editable plan actions instead of slash commands.
- [x] Align market research Waterfall artifacts and `turn.completed` output with §23.13.
- [x] Reconcile or replace old tests that still encode `/approve`, `/run plan-*`, `/skip`, or `/run --end` for the current Run scope surface.
- [x] Close Run setup/effective-config observability and migrate the old `/resume` P2 test to current `/run --session/--workspace` semantics.
- [x] Implement Run interrupt panel details: partial writes, Show diff, Continue from event, and Exit run.
- [x] Tighten Run `/exit` output with snapshot, artifact count, trace summary, and next project scope.
- [x] Route `Plan ▸ e` into the unified built-in `Editor ▸` page with a session-scoped plan file.

## Acceptance Criteria
- A new markdown document exists under `原型/` and only covers run-layer command gaps.
- The document includes expected behavior, current implementation gaps, failure cases, and suggested acceptance tests.
- Waterfall, approval, plan control, multi-turn, interruption, resume semantics, workspace restrictions, and TDC/permission governance are represented where applicable.
- The document explicitly avoids reusing project-layer-only commands as run-layer commands.
- Run scope code exposes only plain text, `/help`, `/mode`, `/artifacts`, `/diff`, and `/exit`.
- Run scope rejects project/global/legacy Run commands without executing their handlers.
- `/mode` opens a picker-like flow and only applies plan/approval/capability changes after confirmation.
- Run topbar/status output shows `plan:<mode>`, `approval:<behavior>`, and `capability:<tier>`.
- `plan:locked` waits for `Accept and execute` or `Other information`, never opens `Choice ▸ user.ask`, and still enforces tool/network `Approval ▸`.
- `plan:editable` covers the main waterfall: model question before plan, user answer, plan review, conversational feedback or `Editor ▸` edits, `Start execution` approval, post-approval step/continue, approval, and completion.

## Errors Encountered
| Error | Attempt | Resolution |
|---|---|---|
| Legacy `test_p2` failed on old effective-config/resume expectations | Ran `python -m devkit.tests.test_p2` after Run migration | Added Run setup picker output, fixed the effective-config test setup, and migrated `/resume` assertions to current `/run --session/--workspace` semantics. `test_p2` now passes. |
