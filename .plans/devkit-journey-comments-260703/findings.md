# Findings

- Target changes now span §23.1-§23.16 plus §24 scope/navigation references.
- Existing repo has many unrelated modified files. This task only edits `项目管理/devkit产品交互设计.md` and this `.plans/` directory.
- Knowledge retrieval parameters should live in Knowledge-owned files, not project config. The final design uses project default `knowledge/retrieval.yaml` plus per-library overrides such as `knowledge/vendor-notes/retrieval.yaml`.
- §23 should behave as an end-to-end developer journey that reuses the command semantics already defined earlier in the document.

## Comment Coverage: Second Round 1-51

| Comment | Coverage |
|---|---|
| 1 | §23.2 rewrites `/help` as scope-aware command reference with command, usage, description and examples. |
| 2 | §23.3 removes unnecessary config fields from `trismind/config.yaml`. |
| 3 | §23.3 removes the second unnecessary config field. |
| 4 | §23.3 changes env to ordinary key-value pairs. |
| 5 | §23.6 keeps `network.methods.default` and adds per-host `network.methods.hosts.<host>` HTTP method controls. |
| 6 | §23.6 and §23.9 move MCP editable config to `tools/mcp/*.yaml`; generated MCP is read-only. |
| 7 | §23.3 integrated editor now has Vim-like `INSERT` and `NORMAL` modes. |
| 8 | §23.3 removes unnecessary env nested field from config reference. |
| 9 | §23.3 removes the second unnecessary env nested field from config reference. |
| 10 | §23.3 documents env as direct key-value map. |
| 11 | §23.3 expands config variables using Prompt variable design: project, user, workspace, session, run and business defaults. |
| 12 | §23.4 removes the `Prompt ▸ init user` failure flow. |
| 13 | §23.5 removes Knowledge-specific config command; editing uses `edit`. |
| 14 | §23.5 removes Knowledge-specific edit-config command; editing uses unified Editor. |
| 15 | §23.5 removes Knowledge-specific validate-config command; validation uses `validate`. |
| 16 | §23.5 supports knowledge as file or folder and documents per-library config. |
| 17 | §23.5 add flow requires developer to provide/upload a reachable path before `Knowledge ▸ add <project-path>`. |
| 18 | §23.6 changes `Policy ▸ show` to cat-like file content output. |
| 19 | §23.6 changes `Policy ▸ edit` to enter the unified Editor. |
| 20 | §23.6 uses one detailed commented `trismind/policy.yaml` example and avoids duplicate policy examples. |
| 21 | §23.6 keeps manual `Policy ▸ validate`, while edit save already validates. |
| 22 | §23.6 adds `/policy` page entry and preserves `/policy show/edit/validate/explain/test` shortcuts. |
| 23 | §23.7 adds Skill duplicate-name interaction. |
| 24 | §23.7 adds Skill import not-found and recognized-before-confirm flows. |
| 25 | §23.8 removes separate HTTP tool kind flow. |
| 26 | §23.8 makes `Tool ▸ mcp` enter `MCP ▸` directly. |
| 27 | §23.8 moves generated tool schema/contract to `trismind/generated/tools/*`. |
| 28 | §23.8 changes tool creation to create a template, then developer edits implementation and YAML. |
| 29 | §23.9 moves developer-editable MCP config to `tools/mcp/*.yaml` and provides detailed examples. |
| 30 | §23.9 renames MCP inspection commands to `discovered`/`exports` to avoid collision with Tool page. |
| 31 | §23.9 explains `reload <name>` vs `reload <name> --refresh-schema`. |
| 32 | §23.10 explains auto snapshot after each run/turn and editable snapshot messages. |
| 33 | §23.10 adds snapshot picker for `Workspace ▸ revert` without args. |
| 34 | §23.10 adds Workspace picker for `Workspace ▸ switch` without args. |
| 35 | §23.10 removes `archive` from the Workspace journey menu. |
| 36 | §23.11 removes `/ide` from project journey menu. |
| 37 | §23.14 approval UI includes allow once and allow for this session options where allowed. |
| 38 | §23.14 removes unnecessary run command from the journey menu. |
| 39 | §23.14 adds dialog-style `user.ask` with option waterfall OP. |
| 40 | §23.14 removes the second unnecessary run command from the journey menu. |
| 41 | §23.14 makes `/run` or `/run --plan editable` without prompt enter interactive input, not a failure. |
| 42 | §23.12 moves Test before Run. |
| 43 | §23.12 adds more test candidates. |
| 44 | §23.12 removes unreliable `warnings` field from test output. |
| 45 | §23.12 adds `/test --failed` selector wireframe. |
| 46 | §23.15 removes impossible network waiting queue behavior; recovery requires re-running `/submit`. |
| 47 | §23.15 adds `/review` latest submission wireframe. |
| 48 | §23.14 adds Session picker, Workspace picker, three plan modes, approval mode and multi-step interactions. |
| 49 | §23.8 references §11.4 `@tool` decorator and uses it in the example. |
| 50 | §23.14 brings Session picker and Workspace picker into Run setup. |
| 51 | §23.4 adds Jinja2 variable injection and conditional rendering examples. |

## Follow-up Coverage: Market Research Demo Deepening

| Comment / Request | Coverage |
|---|---|
| HTTP policy should still allow `methods.default` while supporting per-URL control | §23.2 and §23.6 keep `network.methods.default`, add `network.methods.hosts.<host>`, add `network.hosts.<host>`, and document the decision order. |
| Tool `tool.yaml` must be generated | §23.1, §23.8, §23.11 and §23.16 now treat `trismind/generated/tools/market_research_exporter/tool.yaml` as the generated contract; developer edits `tools/market_research_exporter/tool.py` and README only. |
| Run needs session/workspace selection and parameters | §23.14 adds `/run --session --workspace --plan --approval`, picker flow, parameter-resolved flow, and all three plan modes with session/workspace/approval displayed. |
| Market research demo needs consistent detailed examples | §23 now standardizes the demo around AI coding assistants, competitors Cursor/GitHub Copilot/Claude Code/Windsurf, outputs report/CSV/evidence log, and matching Prompt/Knowledge/Skill/Tool/Test/Run/Submit examples. |
| Commands need detailed displays | Added or expanded command outputs for `/new`, `/open`, `/delete`, `/init`, `/edit`, `/config`, Prompt, Knowledge, Policy, Skill, Tool, MCP, Workspace, Sync, Test, Run and Submit/Review with success, failure and next-step states. |

## Follow-up Coverage: DevKit Global Scope

| Comment / Request | Coverage |
|---|---|
| `/login` should not distinguish browser/token | §23.2 and `cmd_login` now expose one `/login` flow and reject extra mode arguments. |
| `/new` must not accept args | §23.2 and `cmd_new` now require `/new` with interactive name/template/path input. |
| Non-empty `/new` path needs y/n overwrite loop | `pending_new` handles non-empty paths with `Overwrite...? y/n`; `n` returns to path input. |
| New project should ask whether to open | Creation leaves the prompt in `devkit ▸` and asks `Open project now? y/n`; `y` opens, `n` stays global. |
| `/close` should not suggest `/resume` | `cmd_close` now only reports `Session saved.` |
| `/delete project` removes recent/current context only | §23.2 and `cmd_delete` now show `action remove-recent`, `files not deleted`, and use y/n confirmation. |
| DevKit scope should hide project/run commands | `_cmd_available` and `/help` now restrict global scope to login/logout/new/open/delete project/version/upgrade/help/exit. |
| Remove `/offline`, `/theme`, `/quit` from global behavior | Command tables and handlers were pruned; focused tests verify these are hidden/unavailable in `devkit ▸`. |
| `/version` missing from devkit dropdown/help | Focused tests now assert `/version` appears in both `devkit ▸ /help` and `/` dropdown suggestions. |
| Workspace should be fully available in devkit and project scope | `cmd_workspace` now uses the same list/show/init/switch/edit/delete/prune-missing/snapshot/revert/diff command surface outside and inside projects. |
| `/new` wizard choices should not be entered as `devkit ▸` commands | Pending wizard input is rendered under `New project ▸` and §23.2 examples use wizard labels such as `Template selected Full` and `Open project now ▸ n`. |
| Global `/delete session` example is invalid | §23.2 removed the `/delete session` wireframe and replaced it with devkit-scope workspace examples. |
| Workspace page must actually open | `/workspace` now sets `current_page=Workspace`; page-local commands such as `list`, `init`, `mode`, `delete`, and `back` execute without a slash. |
| Workspace init needs mode/path selection | `init` now prompts for mode and path; direct `init <mode> --path <path>` remains available. |
| Workspace init non-empty path failure/confirmation | Non-empty paths produce `workspace.path.not_empty` and require y/n; `n` returns to path input, `y` registers and mounts existing path without deleting files. |
| Workspace edit is not supported | `edit` now returns a replaced-command error; `mode [id] [versioned|direct|readonly]` is the supported mode-switch command. |
| Workspace delete needs project-delete-like confirmation | `delete <id>` now asks y/n, blocks current mounted workspace, and removes only the registry record. |
| Workspace show needs snapshot records | `show` now renders a `snapshots` section with empty state and recent snapshot rows. |
| Snapshot UI needs a clearer wireframe | §23.10 now shows snapshot message input, created snapshot output, and subsequent `show` output with snapshot history. |
| Mode selection should be picker-style | Workspace init/mode now render a `Mode picker` with selected marker, options and key hints; tests assert picker output. |
| Workspace page should not expose `exit` or `edit` | §23.10 and §24 remove Workspace page-local `exit` and `edit`; the code only supports `back` for leaving the page and `mode` for mode changes. |
| Mode picker must actually select | Workspace mode/init now keep pending picker state and support `j/k/Enter/Esc` plus typed fallback in the prototype. |
| Switch/revert no-arg pickers must actually work | `switch` and `revert` now enter pending picker state; `j/k/Enter/Esc` select/cancel, and typed id fallback remains available. |
| Snapshot needs commit-style message | `snapshot <message>` records the message on the current workspace; no-message usage opens a message input. |
| `revert snap_<id>` should work | Revert now treats a first argument that is not a workspace id as the snapshot id for the current workspace and updates `current_snapshot/current_version`. |
| Workspace prompt should show current version | In versioned mode, the Workspace page prompt becomes `Workspace(<snapshot_id>) ▸` after a snapshot/revert. |
| Picker runtime bug | Root cause: INSERT mode handled `↑↓` as command history and `j/k` as ordinary text before pending pickers saw the key. `_insert_loop` now routes active picker keys to the pending resolver first. |
| `/new` template should be a real picker | The template step now uses a stateful `Template picker` with default Full selection and supports `↑↓/j/k/Enter/Esc` plus typed fallback. |
