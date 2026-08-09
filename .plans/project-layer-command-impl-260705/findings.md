# Findings

## 2026-07-05 Initial Code Read

- `原型/devkit/app.py` currently allows many old commands in project scope: `doctor`, `resume`, `diff`, `ide`, `status`, usage/cost commands, `/new`, `/open`, `/delete`, etc.
- `原型/devkit/commands/handlers.py::cmd_help` still renders grouped legacy help in project scope.
- `原型/devkit/ui/completion.py::ALL_COMMANDS` still includes historical commands. The app registry filters through `_cmd_available`, so project completion can be corrected by availability first.
- `/validate` does not exist as a top-level handler; validation behavior is still split between `/doctor` and resource-specific validate commands.
- Workspace already has a page handler and should not be rewritten in this phase.

## 2026-07-05 Implementation Notes

- Project `_cmd_available` is now whitelist-based for project scope. Old handlers such as `/doctor`, `/diff`, and `/resume` still exist for historical code paths, but they are not executable from project scope.
- Project `/help` now renders only the requested project command list.
- `/validate` exists as the project-level validation entry and reuses the existing diagnostics checks with updated source paths.
- `_dispatch_text` now routes page-scope plain commands for Prompt, Knowledge, Policy, Skill, Tool, and MCP, matching the already working Workspace pattern.
- `/policy` with no args now opens `Policy ▸`; `Policy ▸ show` is the explicit show command.
- Tool page help and completion now use `new <name>` and `import <path|registry-coordinate>`. Old `--kind http|custom` is rejected with `tool.kind.removed` and is no longer advertised.
- MCP page help was revised again after product feedback: `discovered <name>`, `exports <name>`, and advertised `reload <name> --refresh-schema` were removed. Exported tools and permissions now live in `tools/mcp/<server>.yaml`; use `show`, `edit`, `schema`, `reload`, and `/sync mcp`.
- `/edit` now opens a built-in `Editor ▸` page instead of an external editor. `:wq` emits `edit.validation` and returns to project scope; `:q!` discards. Generated paths under `trismind/generated/` return `edit.read_only`.
- `/edit <alias|path> set <field.path> <value>` now updates existing scalar fields in YAML, TOML, and Markdown frontmatter. Missing fields return `edit.field.not_found`; the old `/edit set key=value` shape is rejected.
- Editor `:wq` now runs schema-aware validation for key project files. Invalid Skill frontmatter, Tool source without `@tool`, and MCP config missing the `tools:` permission block fail with `edit.validation_failed` and stay in `Editor ▸`.

## 2026-07-05 User-Reported Pre-Run Command Gaps

- `/init` had scaffold behavior but did not present the project-layer picker/overwrite journey from §23. It now has `pending_init`, picker key handling, statusbar hints, conflict detection, and `y/n` overwrite semantics.
- `/validate --knowledge` previously rendered the full project validation table. It now renders only Knowledge source/config/index checks.
- Prompt page routing worked, but help/errors still advertised slash commands and preview showed an overly detailed layer stack. Page help now uses `list/init/edit/render-preview/validate/remove`, `render-preview --var` writes `.trismind/preview/system.rendered.md`, and `remove system` is implemented.
- Editor opened a page but did not show the file body. It now renders an editor-like file preview with line numbers before validation commands.
- Tool page still exposed `schema <name>`. That command is removed from help/completion and returns a migration message; `test <name>` without `--input` shows a function-shaped JSON example.
- MCP GitHub demo config is now concrete under `tools/mcp/github.yaml` with `github.search_repos` and `github.create_issue`, and MCP help lists a market-research-agent-demo flow.
- The prototype seed `trismind/config.yaml` and docs now use a single `run:` section with `default_plan_control`, `default_workspace_mode`, `default_capability_tier`, and `limits`; old `workspace.default_mode` config surface was migrated to `run.default_workspace_mode`.

## 2026-07-05 Latest Init / Prompt / MCP Adjustments

- `/init` is strictly interactive. Any argument, including historical `--path`, `--template`, or `--repair` shapes, returns `init.arg.unexpected` and points back to `/init`.
- Prompt `render-preview system --var default_market="AI coding assistants"` now only fills variables, writes `.trismind/preview/system.rendered.md`, prints the full preview body, and reports unbound variables such as `variables.target_segment`.
- Page-local `help` and `?` route to the active resource page, so Prompt/Knowledge/Policy/Skill/Tool/MCP help does not show project or run commands.
- MCP `add` is a subflow: first choose Remote HTTP vs Local stdio, then choose a demo/custom server. The GitHub demo writes `tools/mcp/github.yaml`, and tool export/permission changes are made by editing that file.
- MCP command surface was narrowed: `exports`, `discovered`, and advertised `reload --refresh-schema` were removed from help/completion/docs. `reload <name>` reconnects only; schema/generated updates come from editing config and running `/sync mcp`.
- The demo project now participates in the same behavior instead of being stale sample data: `market-research-agent-demo/trismind/config.yaml` uses the single `run:` shape, `prompts/system.md` includes both resolvable variables and an intentional `variables.target_segment` unbound variable, and `tools/mcp/*.yaml` uses `tools:` permission blocks rather than `exports:`.
- Prompt preview now reads simple values from `trismind/config.yaml`, resolves list values including `{{variables.default_competitors | join(", ")}}`, prints the full preview, and logs unbound variables while preserving them in the rendered output.
- MCP add no longer has a second demo/custom picker after Remote HTTP. Remote HTTP asks for an endpoint URL; Local stdio asks for `cmd` and then `args`. Existing MCP config files under `tools/mcp/*.yaml` are now auto-discovered into the in-memory registry when commands such as `show github`, `edit github`, or `reload github` are used.

## 2026-07-05 `/test` Batch Notes

- `/test new` no longer writes a hidden YAML file and stops. It directly writes a default `test/*.test.yaml` and enters `Editor ▸`.
- `/test new <name>` writes the named test case and enters `Editor ▸`.
- Editor validation now handles `test/*.test.yaml` with required `name:`, `prompt:`, and `variables:` checks. Test files no longer contain hand-written `assertions:`.
- `/test --failed` now reruns previous failed cases directly instead of opening a selector or hard-coding one old case.
- `/test --case <name>` now checks the actual `test/` directory and returns `test.case.not_found` for missing cases.

## 2026-07-05 Latest Project-Layer Refinements

- `/env` is removed from the project command surface. Env refs are managed as existing `trismind/config.yaml` fields via `/config get env.<NAME>` and `/config set env.<NAME> <ref>`.
- Editor slash routing now lets `/normal` return from Editor INSERT to NORMAL. `q`, `:q`, and `:wq` all save, validate only the current file, sync related generated files on success, and avoid sync on validation failure.
- Prompt `validate system` now performs a real prototype validation pass over the prompt body and variable references; undefined variables return `prompt.invalid`.
- Knowledge `validate <name>` returns `knowledge.not_found` for missing names, while `validate --all` validates every source.
- Policy seed/demo/docs now use `network.methods.default`, `network.methods.hosts.<host>`, and `network.host_controls.<host>` to avoid conflicting `hosts` meanings. `Policy ▸ show` renders the full file, and `Policy ▸ test` explains the dry-run decision inputs.
- MCP `list` now auto-discovers current `tools/mcp/*.yaml` files, so servers added by `add` or already present in the project appear consistently.
- `/test list` lists discovered cases; `/test --failed` directly reruns failed existing cases.

## 2026-07-05 Final Alignment Pass

- Sync tool tests now follow the current demo tool signature: `/sync tool market_research_exporter` must generate `function: export_report` with `records`, `output_dir`, `basename`, and `format`, not the old `run(topic, vendors)` contract.
- The interaction design document was updated outside §23 where stale references would mislead implementation: Tool creation is now code-template only, MCP editable config is `tools/mcp/<server>.yaml`, generated MCP files are read-only outputs, and Test YAML no longer documents hand-written `assertions`.
- §20 project/page command summary was corrected to match the project-layer help whitelist: no `/doctor`, `/diff`, `/resume`, `/ide`, `/status`, Tool `schema <name>`, Workspace `edit/archive/exit`, or MCP `enable/disable/tools/discovered/exports` in project-layer main journeys.
- The remaining broad test modules `test_p3`, `test_developer_journey`, and `test_integration` are legacy suites tied to the old quick `/new`, `/doctor`, `trismind/project.yaml`, `config.toml`, and `/tool new --kind http` behavior. The current authoritative coverage for this project-layer command batch is `test_devkit_scope`; those legacy suites should be migrated separately rather than used as evidence for the new §23 project-layer command surface.
