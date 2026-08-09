# Workflow CLI Prototype Plan

## Goal

Extend `devkit_v04.py` with Subagent and Workflow developer controls plus their Run flows, reusing existing DevKit command, editor, resource, validation, session, workspace, and Waterfall behavior wherever possible.

## Scope

- Add project `/agent` and `/workflow` entry points.
- Add Agent and Workflow control-page commands from document 12 section 14.
- Add tmp-only single-prompt Agent isolated Run.
- Add session/workspace-aware Workflow Run with continuous and step-debug execution.
- Preserve existing main Agent behavior and avoid unrelated refactors.

## Phases

| Phase | Status | Deliverable |
| --- | --- | --- |
| 1. Inspect prototype and run current CLI | completed | Architecture and reuse map |
| 2. Define tests and command/state contracts | completed | `devkit/tests/test_workflow_cli.py` fails against missing Agent/Workflow state and handlers |
| 3. Implement Agent developer controls | completed | Agent CRUD, resources, validate/sync/run |
| 4. Implement Workflow developer controls | completed | Workflow CRUD, Agent jump, validate/sync |
| 5. Implement Workflow Run and Waterfall | completed | Core execution/debug/handoff, setup picker and first-prompt behavior |
| 6. Verify end-to-end developer journey | completed | In-scope suites 134/134 green; §14.2 steps 1-9 walked in one scripted session; step 6 hook-run and step 10 Workflow Run confirmed |
| 7. Document results and archive plan | completed | Findings, progress, plan updated |

## Constraints

- Reuse existing command/page implementations where behavior matches.
- Agent isolated Run requires `run "<prompt>"`, uses default tmp, and has no Session or Workspace picker.
- Workflow Run reuses main Run Session/Workspace behavior and preserves fixed Workflow first-turn semantics.
- Do not modify unrelated user changes.

## Errors Encountered

| Error | Attempt | Resolution |
| --- | --- | --- |
| `devkit_v04.py` not found at repository root | 1 | Located entry point at `原型/devkit_v04.py`; run commands from `原型/` |
| Login shell emits `/bin/ps: Operation not permitted` via Homebrew shellenv | 1 | Use `login: false` for subsequent prototype commands; command results themselves were valid |
| New Workflow CLI test stops at missing `AppState.resource_owner` after reporting expected command/scaffold failures | 1 | Expected red baseline; implement the scoped state model before rerunning |
| Concurrent legacy test runs interfered through shared temporary project/state paths | 1 | Re-run stateful test modules sequentially before treating failures as regressions |
| Prototype needs Python 3.10+ (`dict \| None` syntax); system python3 is 3.9 | 1 | Created `原型/venv` with python3.12 and installed `pyyaml rich textual`; run tests as `PYTHONPATH=原型 原型/venv/bin/python <test>` |
| Missing PyYAML made Agent/Workflow validate+sync fail silently, producing 51 misleading `test_workflow_cli` failures | 1 | Added `pyyaml` to requirements.txt; `_load_yaml_file` now returns an actionable "PyYAML is not installed" message instead of a bare ModuleNotFoundError string |
| `zoxide` shim intercepts `cd` inside Bash tool, breaking `cd 原型 && ...` | 1 | Use absolute paths + `PYTHONPATH`, avoid `cd` |
