# Task Plan: DevKit Demo/Developer Journey Closure

## Goal

Close the remaining prototype gaps reported during developer-journey validation. This includes the preset `market-research-agent-demo`, command semantics, resource scaffolds, completion behavior, run/session behavior, and visible Waterfall output quality.

## Source

- Prototype root: `原型/`
- Runtime entry: `原型/devkit_v04.py`
- Open handler: `原型/devkit/commands/handlers.py`
- Journey reference: `项目管理/devkit产品交互设计.md` §23.10-23.15

## Phases

| Phase | Status | Acceptance |
|---|---|---|
| 1. Inspect open/project patterns | complete | Existing `/open` and project activation behavior understood |
| 2. Add preset project files | complete | `原型/demo_projects/market-research-agent-demo/` contains agent, governance, skills, tools, prompts, tests, workspace samples, docs |
| 3. Wire `/open` discovery | complete | `/open` lists `market-research-agent-demo`; `/open market-research-agent-demo` activates it |
| 4. Add tests | complete | Focused tests cover preset existence, docs, and open behavior |
| 5. Verify | complete | Py compile and focused tests pass |
| 6. Command gap audit | complete | `/env list`, `/delete`, `/skill new`, `/tool new/remove`, completion submit, `exit` in session, and run final output are checked against §23/§24 |
| 7. Implement remaining command fixes | complete | Reported command gaps are fixed and covered by headless tests |
| 8. Expand demo agent config | complete | `market-research-agent-demo/agent.yaml` has rich demo-grade examples and field docs |
| 9. Re-verify developer journey | complete | Focused tests pass and static OP scan does not reintroduce removed OPs |

## Demo Content Requirements

- Agent config with prompt/skill/tool/MCP references.
- `.trismind/config.toml`, `policy.yaml`, `tdc.yaml`, `mcp.yaml`.
- `skills/research_planner` and `skills/table_composer` source docs and YAML.
- `tools/web_search`, `tools/url_fetcher`, and at least one custom source file.
- `prompts/system.md`, `prompts/user.md`, and examples.
- `test/cases/*.test.yaml`.
- `workspace/input`, `workspace/output`, `workspace/shared` sample files.
- Field reference docs explaining every config field.

## Decisions

- Store the preset in `原型/demo_projects/market-research-agent-demo/` so it is versioned with the prototype and can be copied/opened without requiring external downloads.
- Treat the preset as read-only seed content; opening it activates it directly rather than modifying user home directories.
- Do not reintroduce `model_output`: v0.4.2 diff explicitly removes it from the OP enum. Final visible output is represented by `run_end`, artifact/result stream text, and generated files.
- The user-referenced `plans/devkit-j1j2-demo-260610/task_plan.md` path is absent; the actual file is `.plans/devkit-j1j2-demo-260610/task_plan.md`.

## Current Gap List

- [x] `/env list` usable, plus practical `get/remove` support.
- [x] `agent.yaml` demo content expanded beyond a thin minimal config.
- [x] `/delete` targets current project when inside one, asks for second confirmation, and lists selectable projects when outside a project.
- [x] `/skill new` creates `skills/<name>/<name>.skill.yaml`, `<name>.md`, `scripts/`, `templates/`, `reference/`.
- [x] `/tool new` creates `tools/<name>/tool.yaml`, `src/`, `README.md`; `/tool remove <name>` exists.
- [x] Completion dropdown does not prevent full commands like `/env list` or `/tool list` from submitting on Enter.
- [x] `/run --plan none ...` Waterfall includes required OPs and a visible final result/artifact block.
- [x] Plain `exit` inside a run/session exits the current session context instead of closing the project/app.
- [x] Editable plan output stays close enough to §23.11 for manual journey validation.
