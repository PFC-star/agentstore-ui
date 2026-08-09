# DevKit Fixes 260607 Findings

## 2026-06-07 Initial Context

- `HANDOFF.md` identifies five primary issues: cwd `agent.yaml` auto-detection, inverted NORMAL `j/k`, incomplete Waterfall expansion, uncertain `!bash`, and `cmd_submit()` with `args=None`.
- `项目管理/devkit产品交互设计.md` v0.4 is the sole DevKit interaction authority.
- §2.1 Topbar update rules say project name changes only on `/new` or `/open`, supporting removal of startup cwd auto-project mutation.
- §3.4 defines `j / k` as down/up.
- §13.1 requires expanded OP content for `prompt_rendered`, `knowledge_retrieval`, `skill_call`, and `tool_call`.

## Code Findings

- `原型/devkit/app.py` `show_banner()` still auto-detects `agent.yaml` in cwd and mutates `current_project`.
- `原型/devkit/app.py` `_normal_loop()` maps `j`/down to `-1` and `k`/up to `+1`.
- `原型/devkit/commands/handlers.py` `cmd_submit()` still calls `args.split()` directly.
- `原型/devkit/tests/test_input.py` already contains a direct `run_bash("echo devkit_test")` test.

## Implementation Findings

- Removing cwd `agent.yaml` auto-detection from `show_banner()` aligns with §2.1 Topbar rules: project changes only on `/new` or `/open`.
- Existing Waterfall code already covered `prompt_rendered`, `knowledge_retrieval`, `tool_call.request`, `tool_call.response`, and `tool_call.side_effects`.
- Existing tests had an obsolete assertion that `skill_call` must not include `sub_ops`; §13.1 explicitly requires `sub_ops (6)`, so the mock builder and tests were corrected to match v0.4.
- `!bash` works in both direct prefix helper tests and the application dispatch integration path.

## Core Interaction Expansion Findings

- §13.4 requires approval answers to produce auditable OP branches, not only text messages. The prototype now emits `permission_decision` for allow once, always this session, deny, and skip.
- The run trace needed a visible Agent/model output before `run_end`; `assistant_response` was added as a mock output OP while preserving the v0.4 rule that DevKit does not perform real AI-assisted editing.
- §13.5 and §13.7 share the same selection model: the current OP cursor controls `E`, `Shift+E`, `/error`, `T`, and `:open-trace`. Shared handler logic prevents shortcut/ex-command drift.
- §20 command exposure had handler gaps for `/upgrade` and `/copy`; `/agent page` is now supported as a mock metadata action while `/update` remains an explicit migration path to `/submit`.
