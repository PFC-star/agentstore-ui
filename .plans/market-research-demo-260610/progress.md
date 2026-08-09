# Progress: market-research-agent-demo

## 2026-06-10

- Created plan files.
- Inspected `/open`, project scaffold, project activation, and existing `/open` tests.
- Selected preset location: `原型/demo_projects/market-research-agent-demo/`.
- Created complete preset demo project contents:
  - `agent.yaml`
  - `.trismind/config.toml`, `policy.yaml`, `tdc.yaml`, `mcp.yaml`
  - skills: `research_planner`, `table_composer`
  - tools: `web_search`, `url_fetcher`, `report_quality_checker`
  - prompts: `system`, `user`, `review`
  - knowledge notes, test cases, workspace sample input/output/shared files
  - `docs/config-field-reference.md` with field-by-field explanations
- Wired `/open`:
  - `/open` with no recent projects now lists `market-research-agent-demo`.
  - `/open market-research-agent-demo` activates the preset directly.
  - Opening the demo prints the field-reference doc path.
- Added `test_open_market_research_demo_preset` and expanded `/open` list assertions.

## Verification

```bash
cd /Users/amstroy/Downloads/AgentStore/原型
./venv/bin/python -B -m py_compile devkit/commands/handlers.py devkit/tests/test_p3.py demo_projects/market-research-agent-demo/tools/report_quality_checker/report_quality_checker.py
./venv/bin/python -B -m devkit.tests.test_p3
./venv/bin/python -B -m devkit.tests.test_developer_journey
./venv/bin/python -B -m devkit.tests.test_integration
./venv/bin/python -B -m devkit.tests.test_p1
```

All commands passed.

## 2026-06-10 Follow-up Closure

Addressed the latest manual validation feedback:

- Implemented `/env list`, `/env get KEY`, and `/env remove KEY`.
- Changed `/delete` into a scoped confirmation flow:
  - inside a project: `/delete` targets the current project and requires `/delete confirm <name>`;
  - outside a project: `/delete` lists available projects like `/open`;
  - prototype deletion removes registry/current context only and does not remove local files.
- Fixed resource scaffolds:
  - `/skill new <name>` now creates `<name>.skill.yaml`, `<name>.md`, `scripts/`, `templates/`, `reference/`;
  - `/tool new <name>` now creates `tool.yaml`, `src/`, `README.md`;
  - `/tool remove <name>` removes the local tool directory.
- Fixed completion behavior so Enter submits full commands even when the dropdown is open; Tab accepts completion.
- Added session-layer exit semantics: plain `exit` and `/exit` during run/session state close the current session but keep the project open.
- Expanded `/run --plan none ...` output:
  - Waterfall includes `prompt_rendered`, `knowledge_retrieval`, `tool_call`, `skill_call`, `file_write`, `workspace_snapshot`, `plan_context_compacted`, and `run_end`;
  - final visible result is shown as normal Stream text plus artifact block, without reintroducing deprecated `model_output`.
- Expanded `market-research-agent-demo/agent.yaml` with demo scenarios, detailed schemas, governance, testing, review, submission, and examples.
- Migrated preset demo tools to `tools/<name>/tool.yaml + src/ + README.md`.
- Added missing preset skill directories: `scripts/`, `templates/`, `reference/`.

## Follow-up Verification

```bash
cd /Users/amstroy/Downloads/AgentStore/原型
./venv/bin/python -B -m py_compile devkit/app.py devkit/commands/handlers.py devkit/state.py devkit/models.py devkit/op_builders.py devkit/ui/completion.py devkit/tests/test_p1.py devkit/tests/test_p2.py devkit/tests/test_p3.py devkit/tests/test_developer_journey.py devkit/tests/test_integration.py devkit/tests/test_waterfall.py devkit/tests/test_input.py demo_projects/market-research-agent-demo/tools/report_quality_checker/report_quality_checker.py
./venv/bin/python -B -m devkit.tests.test_p3
./venv/bin/python -B -m devkit.tests.test_developer_journey
./venv/bin/python -B -m devkit.tests.test_p1
./venv/bin/python -B -m devkit.tests.test_p2
./venv/bin/python -B -m devkit.tests.test_integration
./venv/bin/python -B -m devkit.tests.test_waterfall
./venv/bin/python -B -m devkit.tests.test_input
rg -n "mcp_call|permission_decision|user_interaction|sub_ops|model_output" 原型/devkit --glob '*.py'
```

All test commands passed. The static scan returned no matches.

## 2026-06-10 Manual Journey Follow-up

Addressed additional manual validation feedback:

- Copied the preset demo project to the normal project location:
  - `/Users/amstroy/agents/market-research-agent-demo`
  - `/open market-research-agent-demo` now prefers this normal directory when present.
- Improved editable plan NORMAL behavior:
  - entering NORMAL during `plan_review` focuses the latest editable plan block;
  - `j/k/Enter/a/dd/p` can operate the plan without first manually selecting the plan message;
  - when the cursor is on a Waterfall OP, plan shortcuts no longer intercept OP navigation/expand behavior.
- Changed `/approve design` to append a real navigable plan message instead of plain text, so plan selection and editing works.
- Reworked `/prompt render-preview system` to show:
  - single-file preview mode;
  - explicit note that it does not simulate full L1-L7;
  - variable bindings, redaction summary, unbound variables, and preview lines.
- Reworked MCP/user_confirm demo display:
  - `approval.required` now shows `mcp.github.create_issue`, `ticket.create`, `user_confirm`, effect, payload, and y/a/t/n/d options;
  - `d` now emits `approval.payload`;
  - `t` is treated as target/session approval in the prototype.

Verification:

```bash
cd /Users/amstroy/Downloads/AgentStore/原型
./venv/bin/python -B -m py_compile devkit/app.py devkit/commands/handlers.py devkit/op_builders.py devkit/tests/test_p3.py devkit/tests/test_developer_journey.py
./venv/bin/python -B -m devkit.tests.test_p3
./venv/bin/python -B -m devkit.tests.test_developer_journey
./venv/bin/python -B -m devkit.tests.test_p1
./venv/bin/python -B -m devkit.tests.test_input
rg -n "mcp_call|permission_decision|user_interaction|sub_ops|model_output" 原型/devkit --glob '*.py'
```

All test commands passed. The static scan returned no matches.
