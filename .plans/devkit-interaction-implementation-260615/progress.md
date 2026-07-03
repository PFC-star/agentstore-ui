# DevKit Interaction Implementation Progress

## 2026-06-15

- Created implementation plan.
- Confirmed user decision: use `auto_permissions` instead of `auto_allow`.
- Implemented DevKit interaction gaps across CLI command handlers, completion registry, tests, demo config, and interaction docs.
- Added `/policy show|edit|validate|explain`, `/skill import`, `/tool import`, expanded `/tool validate/schema/test`, and improved `/tool mcp schema` parsing.
- Updated `/skill new` to scaffold `skills/<name>/SKILL.md` and `/tool new` to keep capability declarations separate from policy controls.
- Updated `/run` behavior for `--plan` selection, `--capability`, `--end` summary handling, editable plan flows, and submit/review paths.
- Updated demo MCP/policy/custom tool documentation so MCP exposure lives in `tools/mcp/mcp.yaml`, capability/control strategy lives in `trismind/policy.yaml`, and tool YAML separates editable and generated regions.
- Replaced repository user-facing `auto_allow` control values with `auto_permissions`; remaining `auto_allow` mentions are limited to migration/history notes and code validation that flags old configs.
- Fixed `test_p1` failure by adding an internal `plan.yaml` subset parser fallback when PyYAML is unavailable, preserving clear `plan.validate failed` output for missing `target`.
- Continued implementation after follow-up request:
  - Added `/submit` preflight blocker path for enabled HTTP tools missing `network.allowed_hosts` or `rate_limit`.
  - Added `plan_context_summary.md` writing for `/reject` and Ctrl+C Keep/Revert paths, sharing the `/run --end` summary format.
  - Added demo `trismind/agent.yaml` CLI/UI managed and developer-review section markers.
  - Marked `原型/MISSING_FEATURES.md`, `原型/devkit_prototype_simple.py`, and `原型/devkit_v04_legacy.py` as historical/legacy sources.
  - Kept `/tool mcp` discoverable through `/tool` parameter completion while preserving the v0.4 rule that there is no top-level `/mcp`.

## Verification

- `python3 -m py_compile 原型/devkit/app.py 原型/devkit/commands/handlers.py 原型/devkit/ui/completion.py`
- `python3 -m devkit.tests.test_p1`
- `python3 -m devkit.tests.test_p2`
- `python3 -m devkit.tests.test_p3`
- `python3 -m devkit.tests.test_developer_journey`
- `python3 -m devkit.tests.test_integration`
- `python3 -m devkit.tests.test_input`
- `python3 -m devkit.tests.test_waterfall`

All commands passed. The shell printed `/bin/ps: Operation not permitted` from Homebrew shellenv during test startup, but it did not affect test results.

## Follow-up Verification

- `python3 -m py_compile 原型/devkit/app.py 原型/devkit/commands/handlers.py 原型/devkit/ui/completion.py 原型/devkit_prototype_simple.py 原型/devkit_v04_legacy.py`
- `python3 -m devkit.tests.test_developer_journey`
- `python3 -m devkit.tests.test_p2`
- `python3 -m devkit.tests.test_p3`
- `python3 -m devkit.tests.test_p1`
- `python3 -m devkit.tests.test_integration`
- `python3 -m devkit.tests.test_input`
- `python3 -m devkit.tests.test_waterfall`

All follow-up checks passed.

## Diff Comment Follow-up

- Updated demo test YAML to use `prompt` templates plus `variables` placeholder values instead of top-level `input.industry/competitors/dimensions`.
- Removed `test/cases/` as the current structure. Demo test files now live directly under `test/`, and DevKit `/new`, `/init`, `/doctor`, and `/test new` use `test/*.test.yaml`.
- Updated demo `trismind/agent.yaml` test references to direct `test/*.test.yaml` paths.
- Revised the interaction design doc:
  - Test section now documents `prompt`, `variables`, and `assertions`.
  - Skill sections now align with Agent Skills `SKILL.md` frontmatter and Markdown body structure.
  - tool.yaml field tables and examples now align with the complete demo `market_research_exporter/tool.yaml`.
  - Review command semantics now explain `/review`, `/review <submission_id>`, `/review --watch`, and `/review --history`.
  - MCP config wording no longer places control strategy in the MCP file; policy/effective_policy owns control.
- Verified with py_compile and focused script tests.

## Diff Comment Follow-up 2

- Addressed latest interaction-doc comments:
  - Replaced the invalid `/test run --capability basic --simulate-long-task` example with usable `/run --capability ...` and `/config set run.default_capability_tier ...` flows.
  - Renamed workspace creation semantics from `/workspace new` to `/workspace init` in the interaction doc, and documented transient versus persistent capability tier switching.
  - Removed cloud workspace upload/download states and commands from workspace docs, command coverage maps, developer journey scripts, precise J4 script, and acceptance criteria.
  - Expanded `/tool mcp add` to explain purpose, lifecycle, written config, export allowlist, auth relationship, and policy boundary.
- Updated the DevKit prototype to support `/workspace init`, `/workspace switch`, and `/workspace reset`; `/workspace new` remains as a compatibility alias.
- Removed prototype completion entries for `/workspace upload/download`; those commands now return a removed-command error instead of advertising cloud sync.
- Updated workspace journey tests from cloud upload/download to local `init/switch/unavailable/archive/delete` behavior.

## Follow-up 2 Verification

- `python3 -m py_compile 原型/devkit/app.py 原型/devkit/commands/handlers.py 原型/devkit/ui/completion.py`
- `python3 -m devkit.tests.test_p3`
- `python3 -m devkit.tests.test_developer_journey`
- `python3 -m devkit.tests.test_integration`
- `rg` check confirmed no remaining `/workspace upload`, `/workspace download`, `/workspace new`, `local+cloud`, `ws_cloud`, or cloud workspace download-path references in the active interaction doc/prototype/test paths.

All follow-up 2 checks passed. The shell still prints `/bin/ps: Operation not permitted` from Homebrew shellenv during test startup; test results are unaffected.

## Generated Config / MCP / Prompt Revision

- Implemented the generated-config structure in the active DevKit prototype:
  - New project scaffold writes `metadata.yaml`, `trismind/project.yaml`, `trismind/policy.yaml`, `trismind/config.toml`, `prompts/system.md`, and `trismind/generated/`.
  - `/sync` writes `trismind/generated/agent.yaml`, `mcp.yaml`, `effective_policy.yaml`, and generated tool contracts with "DO NOT EDIT BY HAND" headers.
  - `/doctor`, `/build`, run summaries, submit preflight, and tests now prefer generated assembly and `trismind/policy.yaml`.
- Revised MCP behavior and docs:
  - `/tool mcp` page exposes remote streamable HTTP, local stdio, and legacy SSE compatibility only.
  - `/tool mcp reload` now explains reconnect/reinit plus schema refresh and explicitly does not upgrade server packages.
  - Removed product/test wording that used Docker as a negative lifecycle example.
  - Demo generated MCP config now uses Codex-style fields such as `url`, `bearer_token_env_var`, `env_http_headers`, `approval_mode`, `startup_timeout_sec`, and `tool_timeout_sec`.
- Revised Prompt behavior:
  - `/prompt` only manages L5 `prompts/system.md`.
  - Non-system prompt creation is rejected.
  - Waterfall `prompt_rendered` still shows L1-L7, but L6/L7 are sourced from `SKILL.md` and generated tool contracts.
- Removed `/register` from command help/completion behavior; `/login` remains the only CLI account binding command.
- Updated demo and interaction docs:
  - `metadata.yaml` assembly points to `trismind/generated/agent.yaml`.
  - Demo config/index docs point to generated Agent/MCP files.
  - Interaction doc now documents generated config boundaries, `/sync`, Codex/Claude-style MCP status/reload semantics, L5-only Prompt, registry-coordinate-only `/tool import`, local-only workspace behavior, and run prompt label `run:<session> ▸`.

## Generated Config / MCP / Prompt Verification

- `python3 -m py_compile 原型/devkit/app.py 原型/devkit/commands/handlers.py 原型/devkit/ui/completion.py 原型/devkit/op_builders.py`
- `python3 -m devkit.tests.test_p3`
- `python3 -m devkit.tests.test_developer_journey`
- `python3 -m devkit.tests.test_integration`
- `python3 -m devkit.tests.test_input`
- `python3 -m devkit.tests.test_p1`

All checks passed. The shell still prints `/bin/ps: Operation not permitted` from Homebrew shellenv; it does not affect test results.

## Prompt Label / Page Menus / Demo MCP Cleanup

- Fixed the DevKit input label rules:
  - Global/no project: `devkit ▸`.
  - Project layer: `<project_name> ▸`.
  - Run/session layer only: `run:<session_id> ▸`.
  - Startup now clears stale run states including `waiting_prompt`, `plan_review`, and `plan_paused`, so a previous session cannot leak `run:sess_*` into global/project input.
- Implemented page-style resource command entries:
  - `/tool` opens Tool Control Page with actions for new/import/list/validate/schema/test/remove/mcp.
  - `/skill` opens Skill Control Page with actions for new/import/list/edit/validate/remove.
  - `/tool mcp` opens MCP Control Page with actions for add/list/status/auth/tools/schema/logs/reload/remove.
  - `/prompt` remains Prompt Control Page for L5 system actions.
  - Direct shortcuts such as `/tool new ...`, `/skill new ...`, `/tool mcp add ...`, `/prompt init system` still work.
- Cleaned the demo configuration shape:
  - Removed stale `prompts/user.md`.
  - Removed legacy `trismind/agent.yaml`.
  - Removed legacy `tools/mcp/mcp.yaml`.
  - Replaced aggregated generated MCP config with per-server `trismind/generated/mcp/github.yaml`.
  - Updated `trismind/generated/agent.yaml`, `trismind/config.toml`, README, and config field reference to point at per-server MCP files.
- Clarified unified auth:
  - MCP generated files use `auth.connection_ref`, token env, env headers, and OAuth login command references.
  - HTTP and Custom Tools use the same reference-based credential model.
  - Policy/effective policy remains responsible for `auto_permissions/user_confirm/deny`; auth never implies authorization.
- Updated the interaction design doc:
  - Inputbar layer labels.
  - Page-first `/tool`/`/skill`/`/prompt`/`/tool mcp` flows.
  - `trismind/generated/mcp/<server>.yaml` per-server model.
  - MCP unified auth and reload semantics.

## Prompt Label / Page Menus / Demo MCP Verification

- `python3 -m py_compile 原型/devkit/app.py 原型/devkit/commands/handlers.py 原型/devkit/ui/completion.py 原型/devkit/op_builders.py`
- `python3 -m devkit.tests.test_p3`
- `python3 -m devkit.tests.test_developer_journey`
- `python3 -m devkit.tests.test_integration`

All checks passed. The shell still prints `/bin/ps: Operation not permitted` from Homebrew shellenv; it does not affect test results.

## Command Scope / Developer Journey Doc Revision

- Revised `项目管理/devkit产品交互设计.md` only; no DevKit code changes in this pass.
- Added a command scope model for:
  - global anytime commands,
  - DevKit project-outside scope (`devkit ▸`),
  - project scope (`<project_name> ▸`),
  - page scopes (`Tool ▸`, `Skill ▸`, `Prompt ▸`, `MCP ▸`),
  - run INSERT scope (`run:<session_id> ▸`),
  - run NORMAL scope,
  - external editor scope.
- Updated the developer journey so project commands use `market-research-agent ▸`, run commands use `run:sess_001 ▸`, and project-outside commands stay under `devkit ▸`.
- Added command/page menus, failure scripts, and line diagrams for invalid cross-scope commands such as `/approve`, `/config`, `/workspace list`, `/offline status`, `/submit` during run, path-based tool/skill imports, unsupported Prompt layers, and unsupported MCP lifecycle update.
- Removed project-outside `/search` advertising and restricted search to project/NORMAL contexts.
- Kept MCP aligned to HTTP/stdio/legacy SSE compatibility without external lifecycle/source wording.

## Command Scope Doc Verification

- `rg` checks confirmed remaining `devkit ▸ /approve`, `/config`, `/offline status`, `/workspace list`, and `/clear` examples are only in explicit failure-state sections.
- `rg` checks confirmed no remaining Docker wording in the active interaction doc.
- No Python tests were run because the user requested documentation-only changes for this pass.

## Unified Market Research Journey Rewrite

- Revised `项目管理/devkit产品交互设计.md` only; no DevKit code changes in this pass.
- Reworked §20 command lists so:
  - `devkit ▸` only advertises project entry, account, status/version/upgrade/theme/help/exit commands.
  - project scope owns source/resource/build/test/submit entry commands, including `/knowledge` and `/workspace`.
  - run scope owns session-only commands such as `/approve`, `/run step/from/plan-*`, `/artifacts`, `/diff`, `/rewind`, `/compact`, and `/run --end`.
  - page scopes include `Knowledge ▸`, `Workspace ▸`, `Skill ▸`, `Tool ▸`, `MCP ▸`, and `Prompt ▸`.
- Replaced §23 with a single “从零创建并跑通 market-research-agent” developer journey:
  - startup/login/new project,
  - metadata/project/prompt/knowledge/policy edits,
  - Skill, Tool, MCP, Workspace pages,
  - sync/build/doctor,
  - run approval/Waterfall/artifacts/diff/rewind/compact,
  - test/submit/review/network error,
  - close/logout/exit.
- Added success outputs, command-specific failure outputs, and asset snippets for `metadata.yaml`, `trismind/project.yaml`, `trismind/policy.yaml`, `prompts/system.md`, `knowledge/*.md`, `tools/*/tool.yaml`, `trismind/generated/*`, and `test/*.test.yaml`.
- Updated §24 to align with §20/§23:
  - removed project-layer session controls,
  - removed run-layer workspace management,
  - added Knowledge and Workspace page scopes,
  - documented `/tool mcp add <url>`, `MCP ▸ auth github`, and `reload github --refresh-schema`.
- Replaced old workspace cleanup/reset wording with `prune-missing`, `snapshot`, `revert`, and `diff`; removed the old offline command design in favor of automatic `network.error`.

## Unified Journey Verification

- `rg 'devkit ▸ /(approve|config|clear|normal|error|offline|skill|tool|prompt|run|submit|doctor|workspace|knowledge)' 项目管理/devkit产品交互设计.md` now only returns intentional cross-scope failure examples.
- `rg '/offline|offline status|MCP ▸ update|workspace clean|workspace reset|/workspace clean|/workspace reset|/workspace list/show' 项目管理/devkit产品交互设计.md` returns no matches.
- `rg 'knowledge|/knowledge|Knowledge ▸' 项目管理/devkit产品交互设计.md` confirms coverage across §20, §23, and §24.
- `rg 'trismind/generated|metadata.yaml|policy.yaml|prompts/system.md|knowledge/' 项目管理/devkit产品交互设计.md` confirms command outputs and asset snippets are linked.
- No Python tests were run because this was a documentation-only revision.

## Example-first Command Manual Rewrite

- Revised `项目管理/devkit产品交互设计.md` only; no DevKit code changes in this pass.
- Corrected `/resume` semantics:
  - `/resume`, `/resume <id>`, and `/resume --list` are project-layer commands.
  - Restoring a session enters `run:<session_id> ▸`.
  - Run scope blocks `/resume` and suggests `/run --end, then /resume <id>`.
- Rebuilt §23 as the primary example-driven command manual:
  - Each stage now includes scope, command menu, parameters, edit rules, success output, failure output, and asset impact.
  - Detailed rules from earlier conceptual sections are represented in the relevant journey steps for project entry, source editing, Prompt, Knowledge, Policy, Skill, Tool, MCP, Workspace, sync/build/doctor, resume/run, test, submit, and review.
- Adjusted earlier sections to avoid conflicting detail:
  - §10, §11, and §12 now act as concept/index sections and defer command detail to §23.
  - §19 recovery now points to project-layer `/resume`.
  - Prompt and Knowledge editing are routed through `Prompt ▸ edit system` and `Knowledge ▸ edit <name>`, with shortcuts under their command groups instead of project-layer `/edit` aliases.

## Example-first Verification

- `rg -n "run:sess_.*▸ /resume" 项目管理/devkit产品交互设计.md` returns only the intentional run-scope blocked examples.
- `rg -n "^### 23\\.|Prompt ▸|Knowledge ▸|Workspace ▸|MCP ▸|Skill ▸|Tool ▸" 项目管理/devkit产品交互设计.md` confirms §23 covers all page scopes.
- `rg -n "metadata.yaml|trismind/project.yaml|trismind/policy.yaml|prompts/system.md|knowledge/|tools/.*/tool.yaml|trismind/generated" 项目管理/devkit产品交互设计.md` confirms asset rules and generated files are represented in the journey.
- `rg -n "/offline|workspace clean|workspace reset|MCP ▸ update" 项目管理/devkit产品交互设计.md` returns no matches.
- `git diff --check -- 项目管理/devkit产品交互设计.md .plans/devkit-interaction-implementation-260615/task_plan.md .plans/devkit-interaction-implementation-260615/progress.md` passes.
- No Python tests are required because this is documentation-only.

## Example-first Reapply After External Doc Drift

- Re-read the current `项目管理/devkit产品交互设计.md` after external tool edits and found §23/§24 had drifted back to the older split A-G/J1-J5 script, with old `/offline`, workspace `clean/reset`, run-layer workspace, and MCP `update` examples.
- Re-applied the example-first rewrite to the latest file:
  - §23 is again the single `market-research-agent` journey and command manual.
  - §24 is a concise scope supplement aligned with §20 and §23.
  - `/resume` remains a project-layer command and is blocked in `run:<session_id> ▸`.
  - Prompt and Knowledge editing are routed through `Prompt ▸ edit system` and `Knowledge ▸ edit <name>`.
  - Workspace management is centralized in `Workspace ▸` with `prune-missing`, `snapshot`, `revert`, and `diff`.
- Cleaned front-matter drift:
  - Updated `/run` without prompt to mean new run selector, not resume.
  - Removed old offline command guidance in favor of `network.error NETWORK_OFFLINE`.
  - Replaced old workspace cleanup/reset wording with §23.10 pointers.
  - Normalized old `.trismind/policy.yaml` and `.trismind/config.toml` references to current source file paths and YAML shape.

## Reapply Verification

- `rg -n '/offline|offline status|workspace clean|workspace reset|/workspace clean|/workspace reset|MCP ▸ update|/workspace list/show' 项目管理/devkit产品交互设计.md` returns no matches.
- `rg -n "run:sess_.*▸ /resume" 项目管理/devkit产品交互设计.md` returns only the intentional run-scope blocked example.
- `rg -n "^### 23\\.|Prompt ▸|Knowledge ▸|Workspace ▸|MCP ▸|Skill ▸|Tool ▸" 项目管理/devkit产品交互设计.md` confirms §23 covers all page scopes.
- `rg -n "metadata.yaml|trismind/project.yaml|trismind/policy.yaml|prompts/system.md|knowledge/|tools/.*/tool.yaml|trismind/generated" 项目管理/devkit产品交互设计.md` confirms asset rules and generated files are represented in the journey.
- `git diff --check -- 项目管理/devkit产品交互设计.md .plans/devkit-interaction-implementation-260615/task_plan.md .plans/devkit-interaction-implementation-260615/progress.md` passes after removing one trailing space in an old `/submit` example.
- No Python tests were run because this is documentation-only.
