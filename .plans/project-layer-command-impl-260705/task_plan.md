# Project Layer Command Implementation

## Goal
Implement the DevKit project-layer command system incrementally until it matches the project-layer gap list.

## Scope
- Project-layer whitelist: `/help`, `/init`, `/validate`, `/edit`, `/env`, `/config`, `/tool`, `/tool mcp`, `/skill`, `/prompt`, `/knowledge`, `/policy`, `/sync`, `/build`, `/test`, `/exit`, `/submit`, `/review`, `/workspace`, `/run`.
- `/doctor` is merged into `/validate`; it must not be shown as a project-layer command.
- `/diff` and `/resume` are not project-layer primary commands.
- Workspace behavior should reuse the existing shared Workspace implementation.

## Phases
1. Complete - Project-layer command boundary: help, completion, availability, `/validate`.
2. Complete - Generic page router for Prompt/Knowledge/Policy/Skill/Tool/MCP.
3. Complete - Unified editor command behavior and generated read-only guards. Initial Editor page, `:wq`, `:q!`, generated read-only guards, direct field set, and schema-aware save failures for config/policy/skill/tool/mcp/prompt are implemented.
4. In progress - Resource page details: Prompt, Knowledge, Policy, Skill, Tool, MCP.
5. Pending - Sync/build/test/submit/review/run setup alignment.
6. Pending - Broad test cleanup and final verification.

## Verification
- Focused tests for project help/completion/availability.
- Existing Workspace tests stay green.
- `git diff --check`.
