# Findings

## 2026-07-03 Baseline

- Gap document exists at `原型/DevKit_开发者旅程实现差异文档_20260703.md`.
- Last modified time observed: 2026-07-03 18:36:38 CST.
- At heartbeat check time it had been stable for more than 10 minutes.
- Reference interaction document exists at `项目管理/devkit产品交互设计.md`.
- Current branch before work: `codex-devkit-interaction-revision-260610`.
- Working branch created: `codex-devkit-gap-implementation-260703`.

## Gap Priorities

- P0: `config.toml` to `config.yaml`; page/scope state; safe `/edit`; Knowledge command group; Tool structure `tool.py + README.md`; generated tool contracts; Workspace command set; Run setup parsing/blocking.
- P1: MCP show/edit/discovered/exports; Policy test; Test/Submit/Review failure states; scoped help/completion.

## Prototype Layout

- Main implementation files are under `原型/devkit/`.
- Key files found:
  - `原型/devkit/state.py`
  - `原型/devkit/app.py`
  - `原型/devkit/commands/handlers.py`
  - `原型/devkit/op_builders.py`
  - `原型/devkit/tests/test_developer_journey.py`

## Implemented in First P0 Batch

- Project scaffold now creates `trismind/config.yaml` instead of `trismind/config.toml`.
- Tool scaffold now creates `tools/<name>/tool.py` and `README.md`; generated contract is `trismind/generated/tools/<name>/tool.yaml`.
- `/sync knowledge` writes `trismind/generated/knowledge/index.yaml`.
- `/edit` now supports aliases `metadata`, `config`, `policy`, rejects path escapes, rejects `trismind/generated/**`, supports `set`, and emits `edit.validation`.
- Added `/knowledge` command group with `list/add/edit/remove/validate/preview/reindex`.
- Added page/scope state and page-open messages for Prompt/Skill/Tool/Knowledge.

## Implemented in Workspace and Run Batch

- `/workspace snapshot`, `/workspace revert`, `/workspace diff`, and `/workspace prune-missing` added.
- `/workspace archive`, `/workspace clean`, and `/workspace reset` now emit migration prompts instead of legacy behavior.
- `/run` parses `--session`, `--workspace`, `--plan`, and `--approval`, emits `run.setup.resolved`, blocks readonly workspaces, and enforces run-layer command restrictions.

## Implemented After Gap Doc Update

- Re-read updated gap document after user reported it changed; it now expands P0 with stricter `/new`, `/open`, scope, full demo assets, and output format expectations.
- `/new --template full --path` now creates the §23 demo assets for Knowledge, Tool, MCP, and Tests.
- `/new` no longer auto-opens the project or auto-creates session/workspace; tests now explicitly `/open <root>`.
- `/open <dir>` rejects directories without `metadata.yaml`.
- Prompt page subcommands now preserve `current_page=Prompt`, and prompt label reflects page scope.

## Implemented in Knowledge and Tool Batch

- `Knowledge ▸ add` rejects absolute paths, path escapes, and unsupported file types.
- `Knowledge ▸ reindex` writes `.trismind/index/knowledge.sqlite` as prototype evidence.
- Tool scaffolds now include a local `@tool` decorator stub in `tool.py`.
- `Tool ▸ validate` checks for `tools/<name>/tool.py`, `@tool`, and `def run`.
- `Tool ▸ test <name> --input <json|@file>` writes §23 workspace artifacts under `workspace/output/reports`, `workspace/output/data`, and `workspace/output/evidence`.

## Implemented in MCP and Submit/Review Batch

- `/tool mcp add` writes `tools/mcp/<name>.yaml`.
- `/sync mcp` reads `tools/mcp/*.yaml` and writes `trismind/generated/mcp/<name>.yaml`.
- `/submit --version <value>` validates semver.
- Offline `/submit` now emits `network.error NETWORK_OFFLINE` even when blocked by command availability.
- `/review <submission_id>` is supported and `/review sub_missing` emits `review.not_found`.
- Review feedback now points at §23 files including `tools/market_research_exporter/tool.py`.
