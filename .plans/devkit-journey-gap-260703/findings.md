# DevKit Journey Gap Findings

## Source Documents
- `项目管理/devkit产品交互设计.md` §23 is the command-level and journey-level acceptance contract.
- `项目管理/devkit产品设计文档总纲V2.md` provides product semantics and confirms DevKit is a pure terminal engineering tool with no AI-assisted development.
- `项目管理/agent-store-overall-pdr(2).md` is the highest-level PRD2 constraint for Agent/Session/Thread/Mode/Workspace/TDC and permission governance semantics.

## Current Implementation Shape
- Main prototype implementation is `原型/devkit/commands/handlers.py`, with app dispatch in `原型/devkit/app.py` and persistent state in `原型/devkit/state.py`.
- Existing tests live under `原型/devkit/tests/`, especially `test_developer_journey.py`.
- The existing test suite passes, but it tolerates older behaviors such as `trismind/config.toml`, `tool.yaml + src/`, and historical workspace commands.

## Initial P0 Gaps
- `trismind/config.toml` is still generated and checked; §23 requires `trismind/config.yaml`.
- `/edit` opens `$EDITOR` or mock output; §23 requires an `Editor ▸` scope, path guardrails, generated-file rejection, direct field set, and validation output.
- `Knowledge ▸` is missing as a real page/command group.
- `Tool ▸` is centered on `tools/<name>/tool.yaml`; §23 requires developer source `tools/<name>/tool.py` + `README.md` and generated contract under `trismind/generated/tools/<name>/tool.yaml`.
- `Workspace ▸` still exposes old `archive/clean/reset` behavior and lacks `snapshot/revert/diff/prune-missing`.
- `/run` does not strictly parse `--session` and `--approval`, and picker output is incomplete.
- Output style is inconsistent with §23 event/input/field/asset/next format.

## Detailed Evidence Captured
- `state.py` has no reliable page/editor scope model in the baseline shape; the prototype primarily tracks project/session/workspace/run state.
- `app.py` prompt label distinguishes project/devkit/run only, while §23 requires Prompt/Knowledge/Skill/Tool/MCP/Workspace/Editor scopes.
- `handlers.py` project seed and doctor logic still show the old `trismind/config.toml` and `trismind/project.yaml` assumptions.
- `handlers.py` `/edit` behavior is external editor oriented and does not provide the §23 built-in Editor validation model.
- `rg cmd_knowledge` found no Knowledge command handler.
- `handlers.py` Tool flow creates and validates source `tool.yaml + src/`, conflicting with §23 `tool.py + README.md`.
- `handlers.py` Workspace flow implements `archive/clean/reset` but not `snapshot/revert/diff/prune-missing`.
- `handlers.py` Run parser handles `--plan`, `--new`, `--workspace`, `--capability`, and `--end`, but not strict `--session` and `--approval`.
- Existing tests assert old behaviors, including `trismind/config.toml`, `tools/<name>/tool.yaml`, and `tools/<name>/src`.
- `README.md` and historical prototype files still describe `/ai`, `?<text>`, and `/apply`, which conflict with the v0.4/§23 no-AI-assisted-development direction.

## Verification Baseline
- Ran `./venv/bin/python -m devkit.tests.test_developer_journey` from `原型/`.
- Result: all existing tests passed.
- Interpretation: current tests are a baseline safety check, not the final §23 conformance suite.
