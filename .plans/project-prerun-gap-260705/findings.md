# Findings

This file records the document-to-code comparison for project-layer commands before `/run`.

## 2026-07-05 Scope Revision

The user clarified that the gap document should cover the project-layer command set, not only commands before `/run`.

Project `/help` must expose only:

```text
/help /init /validate /edit /env /config /tool /tool mcp /skill /prompt
/knowledge /policy /sync /build /test /exit /submit /review /workspace /run
```

Scope updates:

- `/submit` and `/review` are project-layer commands and are included.
- `/test` is a project-layer command and is included.
- `/run` project setup is included; run-scope execution remains out of this document.
- `/doctor` is merged into `/validate`; only `/validate` remains as the project-layer validation command.
- `/diff` and `/resume` are removed from the project-layer primary command set.
- `Policy ▸ edit`, `Skill ▸ edit`, `Tool ▸ edit`, and `MCP ▸ edit` are required page commands. They must use the unified built-in editor and validate on save/exit.
- Workspace should reuse the already refined §23.10/shared implementation. Project-layer work should only ensure `/workspace` enters that page and that help/completion scope is correct.
- The new merged document is `原型/DevKit_项目层命令实现差异清单_20260705.md`.

## Scope Anchors

- Document range: `项目管理/devkit产品交互设计.md` §23.3 through §23.13, excluding §23.14 Run.
- Prototype routing: `原型/devkit/app.py`, especially `_cmd_available()` and `_dispatch_text()`.
- Prototype handlers: `原型/devkit/commands/handlers.py`, especially project commands and page commands.
- Completion/help: `原型/devkit/ui/completion.py` and `cmd_help()`.

## Key Gaps

| Priority | Area | Document expectation | Current implementation | Evidence |
|---|---|---|---|---|
| P0 | Page command routing | After `/prompt`, `/knowledge`, `/skill`, `/tool`, `/tool mcp`, `/policy`, commands like `help`, `list`, `new`, `edit`, `back` run inside the page scope. | Only Workspace page routes plain text to its page handler. Other pages show `Prompt ▸ help`, then error that plain text is only valid during `/run`. | `app.py:397-424`; headless sample `/prompt` then `help` failed. |
| P0 | Policy page | `/policy` opens `Policy ▸`; `Policy ▸ show/edit/validate/explain/test/back` work. | `/policy` defaults to `show`; it does not open a Policy page scope. | `handlers.py:1053-1060`; sample `/policy` printed summary under `MCP ▸`. |
| P0 | `/edit` syntax/editor | `/edit <alias|path> set <field.path> <value>`; built-in terminal editor; generated files read-only; validation page. | Only `/edit set key=value` works; `/edit config set run.default_plan_control locked` is treated as a filename. It still targets `$EDITOR`/IDE mock, not the built-in editor UI. | `handlers.py:915-982`; sample `/edit config set ...` failed as file not found. |
| P0 | Tool flow | `Tool ▸ new market_research_exporter` with no `--kind`; developer edits `tool.py`/README; generated contract is `trismind/generated/tools/<name>/tool.yaml`; import accepts `<path|registry-coordinate>`. | UI and completion still advertise `--kind <http|custom>` and `import <project.tool>`; relative path import is rejected. | `handlers.py:3593-3657`; `completion.py:152-153`; sample `/tool import ./tools/...` rejected. |
| P0 | Old generated/source paths | §23 removed `trismind/project.yaml` as main source; generated agent should source `metadata.yaml`, config/policy, prompts, knowledge, tools/mcp, skills/tools. | Seed/generated/doctor/tests still reference `trismind/project.yaml`. | `handlers.py:520`, `806-809`, `3093-3095`; tests also reference it. |
| P1 | Help/menu scope | Project help should reflect pre-run command boundaries and page entries, not old commands. | Project help still includes `/ide`, `/status`, `/compact`, `/context`, `/artifacts`, and broad groups not aligned to §23. | `handlers.py:5055-5060`; `completion.py:82,109-110`. |
| P1 | Prompt | Document shows `Prompt ▸ help`, Jinja2 variables and conditional preview/validate behavior. | Prompt page menu uses slash examples; no page `help`; `init system` errors if file exists; preview is synthetic and does not validate undefined variables/Jinja2 deeply. | `handlers.py:3957-4054`. |
| P1 | Knowledge | Document supports page commands, file/dir add, retrieval.yaml per source, `validate [name|--all]`, `preview --query`, `reindex [name|--all]`, `back`. | Slash command supports simplified `validate` and `preview <path>` only; no page routing; absolute path is always rejected instead of modeling upload/DevKit accessible path. | `handlers.py:3801-3946`. |
| P1 | Skill | Document requires duplicate handling picker, import not_found vs inspect/confirm flow, market research SOP content. | Duplicate immediately errors; import writes placeholder without registry-not-found branch or confirmation. | `handlers.py:3472-3543`. |
| P1 | MCP | Document uses `MCP ▸ discovered/exports`, `reload` vs `reload --refresh-schema`, detailed `tools/mcp/github.yaml`; no `tools` command name. | Menu still shows `tools <name>` and `status/get`; `reload` always says schema refreshed; `--refresh-schema` not distinguished. | `handlers.py:4071-4091`, `4200+`; `completion.py:164`. |
| P1 | Sync/build/diff | `/sync` output should list demo inputs and generated agent/effective policy/MCP/tool contracts; `/diff` should use current demo paths. | Generated agent still references `trismind/project.yaml`; `mcp/.gitkeep` generated when no MCP config; `/diff` still shows `tools/web_search/tool.yaml`. | `handlers.py:3061-3141`, `4416-4433`; sample `/diff` output. |
| P1 | Test | Document lists six demo cases, `/test new` opens editor and validates test schema, `/test --failed` selector. | Prototype only has two cases, old `empty-keywords-should-error`, `test new` writes directly without editor/validation page. | `handlers.py:2991-3046`. |
| P2 | Config/env | Document lists market research variables and env as key-value. | Config only exposes three fields plus env vars; demo variables (`default_market`, `default_competitors`, etc.) are not listed/settable. | `handlers.py:4668-4764`; sample `/config list`. |
| P2 | Init | Document shows template choice and failure states for non-empty/read-only/existing metadata. | `/init` just scaffolds missing files, no template picker/failure flow. | `handlers.py:894-913`. |
| P2 | Resume | Document shows session picker for `/resume` with no args. | Current code uses `_resume_list()` for no args, but not a stateful picker. | `handlers.py:4341-4413`. |

## Actual Command Sample Notes

- Opened preset demo successfully: `current_project=market-research-agent-demo`, `current_scope=project`.
- `/prompt` then `help` failed with `纯文本仅在 /run 进行中作为追加 prompt`.
- `/knowledge` then `help`, `/skill` then `help`, `/tool` then `help`, `/tool mcp` then `help` failed the same way.
- `/policy` while prompt label was `MCP ▸` printed policy summary, showing it did not open a `Policy ▸` page.
- `/edit config set run.default_plan_control locked` failed as `File not found: config set run.default_plan_control locked`.
- `/tool import ./tools/market_research_exporter` was rejected, conflicting with the current document plan.
- `/diff` reported `tools/web_search/tool.yaml`, an old source-side path.

## Recommended Implementation Order

1. Add a generic page-router in `_dispatch_text()` for Prompt/Knowledge/Policy/Skill/Tool/MCP, matching Workspace behavior, with `help/back/exit` semantics.
2. Convert `/policy` to open `Policy ▸` by default while keeping `/policy show|edit|validate|explain|test` shortcuts.
3. Fix Tool page/menu/completion and import/new semantics: remove `--kind`, allow path or registry coordinate import, keep generated `tool.yaml` read-only.
4. Fix `/edit` syntax and editor behavior: support `/edit <alias|path> set <field.path> <value>`, generated read-only, validation page.
5. Remove old paths and commands from code/help/completion/tests: `trismind/project.yaml` as source, source-side `tools/*/tool.yaml`, `/ide`, `/status`, `/compact`, `/rewind` where not in §23 pre-run.
6. Bring Prompt/Knowledge/Skill/MCP/Test outputs up to the market research demo examples.
7. Update tests to cover page-scope commands and the pre-run command journey before touching `/run`.
