# Findings: DevKit Prototype P0 Interaction Migration

## Initial Scope

- The prototype runtime is modular: `原型/devkit_v04.py` is a compatibility shim; implementation lives in `原型/devkit/`.
- This plan intentionally starts with P0 blockers that affect the developer journey before lower-priority docs and visual refinements.
- Existing root tests use legacy `CommandHandler`/`UI` compatibility aliases; focused tests under `原型/devkit/tests/` are the better target for behavior migration.

## Targeted P0 Findings

- `/plan` exists as `Handler.cmd_plan`; new spec wants `/run --plan` and `/run plan-*`.
- `Handler._finish_run()` leaves `state.run_state = "running"` after `run_end`; this blocks project commands and conflates actual execution with waiting for next prompt.
- `/tool` currently uses generic `_resource()` and does not route `mcp` subcommands.
- `/mcp` is still a primary handler and appears in help/completion/fix hints.
- OP builders still expose `mcp_call`, `permission_decision`, `user_interaction`, `model_output`, and `sub_ops`.

## Assumptions

- For this prototype pass, `/plan` can remain as a migration hint rather than being fully removed.
- The demo can use mock state and fixed triggers; full backend policy/runtime enforcement is not required.
- Tests can be adjusted to v0.4.2 semantics; old root-level test scripts should be treated as legacy unless rewritten.

## 2026-06-10 Continuation Findings

- The earlier P0/P1/P2 migration was mostly complete in runtime code, but P2-05 observability still needed explicit tests for effective run config, budget/termination reason, and TDC four-dimensional output.
- `run_state == "waiting"` was still used as the live approval state. This was semantically too broad for the v0.4.2 state model, so runtime now uses `waiting_approval` for approval blocks and reserves `waiting_user` for future `user.ask` blocks.
- Plain text during actual `executing` state previously started another mock run turn. That conflicted with the spec distinction between active execution and `run_end` waiting for next prompt; now only `waiting_prompt` accepts plain text as the next turn.

## 2026-06-10 Developer Journey Findings

- The focused unit tests were green, but §23 manual journey still exposed real interaction gaps: requirement text did not advance editable plan phases, `/run step/from` behaved like a full run, and `/tool mcp add` without a server name did not follow the demo shortcut.
- Headless validation initially hung on `/edit` because the prototype launched `vim` when no TTY was attached. The runtime now treats non-TTY editing as a mock open, while real TTY use still launches `$EDITOR`.
- The J3 auth sequence requires two distinct states: user approval can be granted while the MCP connection is still missing; in that case the run should fail with `auth_event CONNECTION_REQUIRED`, not silently proceed. After `/tool mcp auth github`, the same approval path succeeds.

## 2026-06-10 Overall Audit Findings

- The second audit found that the journey test covered `/workspace download ...` directly, but did not yet cover the §23.13 path where `/run` selects a cloud-only workspace and then waits for a download path. This is now implemented as a `waiting_user` / `workspace.download_path` wait block.
- A state preservation bug in `_ensure_workspace()` could overwrite an existing `local+cloud` workspace state with `local` when `/workspace ...` commands were invoked after a download. This would make manual workspace validation inconsistent. The helper now preserves existing `state`, `path`, and `archived` values unless a caller explicitly supplies a new state.
- Plan file validation previously accepted YAML steps with an empty `target`. During a manual `$EDITOR` journey this would not produce the expected `plan.validate failed` diagnosis. Reload now rejects missing targets and duplicate ids with concrete repair suggestions.
- Residual risk: some §23 plan TUI gestures (`a`, `dd`, `p`, structured in-place form editing) are still represented primarily through command equivalents and generic NORMAL navigation, not a full modal plan editor. The core acceptance path remains covered by `/run plan-*`, `/run step`, `/run from`, `$EDITOR` reload validation, and NORMAL trace/search/diff controls.
