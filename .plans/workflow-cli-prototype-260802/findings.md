# Findings

## Source Of Truth

- Product/developer contract: `项目管理/12_Prompt_Workflow混合编排架构_PPT示例.md`, especially section 14.
- Existing interaction behavior: `项目管理/devkit产品交互设计.md`, especially section 23.
- Prototype entry point: `devkit_v04.py`, run with `./venv/bin/python devkit_v04.py`.

## Discoveries

- The prototype is rooted at `原型/`; the requested command is `cd 原型 && ./venv/bin/python devkit_v04.py`.
- `原型/devkit_v04.py` is the entry point, while implementation is split across `原型/devkit/` modules.
- Existing automated coverage lives in `原型/devkit/tests/` plus several top-level prototype test scripts.
- The repository-root lookup failure was a path assumption, not a missing prototype.
- `devkit_v04.py` is a 75-line compatibility shim; implementation belongs in the modular `devkit/` package.
- Primary extension points are `devkit/app.py` (dispatch/scope), `devkit/state.py` (persistent UI state), `devkit/models.py` (OP/plan models), and `devkit/commands/handlers.py` (commands and flows).
- Existing project resource pages already implement reusable Skill, Tool, Knowledge, Editor, validate, sync, Session, Workspace, and Run patterns.
- Existing tests are script-style/headless checks in `devkit/tests/`, especially `test_devkit_scope.py`, `test_run_scope_commands.py`, and `test_waterfall.py`.
- Bare `/agent` currently reaches the legacy `/agent page` handler but is blocked by the project command whitelist; `/workflow` has no completion entry or handler.
- Existing page navigation has no return stack. Nested Workflow -> Agent -> resource -> Editor flows need explicit page frames, because Editor currently returns all non-Plan edits to Project.
- Agent isolated Run and Workflow Run cannot share the same setup entry unchanged: the former must not touch Session/Workspace, while the latter must reuse them and hand its second turn to the main Agent.
- `devkit/tests/test_workflow_cli.py` now captures the intended red baseline for object controls, private resources, generated assemblies, nested Waterfall depth, debug Attempts, and reference-safe deletion.
- Agent and Workflow object controls, nested page return, isolated Agent Run, Workflow continuous/debug Run, generated assemblies, project-level discovery, and reference-safe Agent removal are now implemented.
- Remaining contract gaps at hand-off were narrow and are now closed:
  - Private-resource containment is enforced for the canonical list form (`agent.<section>[i].source must stay inside`); the test was updated to match doc 12 §9.2 instead of the legacy dict-form message.
  - Agent-scope `tool new`/`import` now declares the private source in `agent.yaml` via `_register_agent_private_source`, so validate/sync/isolated-run all see private tools and emit their configured Hooks.
  - Canonical Workflow fields, structured outputs, `specialized.enabled`, unique Step names, and Run setup/first-prompt behavior are covered by `test_workflow_cli` / `test_workflow_runtime_boundaries`.
- Document 12 section 14 requires Workflow Run without an inline Prompt to finish Session/Workspace setup and wait in `run:<session>`; execution control is a picker, not a required command flag.

## Environment

- Prototype requires Python 3.10+ (`dict | None`); the machine's `python3` is 3.9. Use `原型/venv` (python3.12) with `pyyaml rich textual`.
- Run any test with `PYTHONPATH=原型 原型/venv/bin/python 原型/devkit/tests/<test>.py`.
- PyYAML is required for Agent/Workflow validate+sync; it is now declared in `原型/requirements.txt`.
- The `zoxide` shell shim intercepts `cd`; prefer absolute paths in tooling.

## Decisions

- Keep `devkit_v04.py` as a compatibility entry point; extend modular package code.
- Reuse page dispatch and handler conventions rather than create a second CLI framework.
- Keep `--execution` only as an optional headless/prototype convenience; the canonical interactive path selects Continuous or Step debug from a pending picker.
