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
- Remaining contract gaps are narrow: canonical Workflow fields (`input_description`, structured outputs, `specialized.enabled`, unique Step names), object `list` picker behavior, duplicate `new` handling, and Workflow Run setup/first-prompt behavior.
- Document 12 section 14 requires Workflow Run without an inline Prompt to finish Session/Workspace setup and wait in `run:<session>`; execution control is a picker, not a required command flag.

## Decisions

- Keep `devkit_v04.py` as a compatibility entry point; extend modular package code.
- Reuse page dispatch and handler conventions rather than create a second CLI framework.
- Keep `--execution` only as an optional headless/prototype convenience; the canonical interactive path selects Continuous or Step debug from a pending picker.
