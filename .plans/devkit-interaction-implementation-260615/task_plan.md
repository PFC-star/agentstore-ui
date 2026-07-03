# DevKit Interaction Implementation Plan

## Goal

按用户确认的口径执行 `项目管理/DevKit交互实现差异清单_20260615.md`：`auto_allow` 统一改为 `auto_permissions`，其余尽量按差异清单、开发者旅程和 `devkit产品交互设计.md` 实现。

## Scope

- 修改当前主原型 `原型/devkit/`。
- 修改 demo 项目配置和说明 `原型/demo_projects/market-research-agent-demo/`。
- 修订交互设计文档中的关键不一致口径。
- 尽量兼容现有测试；必要时更新测试断言到新规范。

## Phases

| Phase | Status | Acceptance |
|---|---|---|
| 1. Normalize policy vocabulary | completed | No current user-facing prototype/demo text uses `auto_allow` as control value; `auto_permissions/user_confirm/deny` are the primary controls |
| 2. Fix scaffolds | completed | `/tool new` emits capability declarations only; `/skill new` emits `SKILL.md`; no generated capability map contains control strategies |
| 3. Add missing commands | completed | `/policy`, `/skill import`, `/tool import`, richer `/tool validate/schema/test`, improved `/tool mcp schema` |
| 4. Improve run/submit flows | completed | `/run --plan` picker path, `/run --capability`, `/run --end` summary, `/submit` preflight branch |
| 5. Update demo/docs | completed | demo MCP/policy/docs and interaction doc reflect final vocabulary and structure |
| 6. Verify | completed | Existing focused tests pass; remaining `auto_allow` mentions are migration/history references only |
| 7. Latest diff comment follow-up | completed | Capability tier examples, `/workspace init`, local-only workspace flows, and `/tool mcp add` explanation are reflected in docs/prototype/tests |
| 8. Generated config / MCP / Prompt revision | completed | Generated config sync, Codex-style MCP, L5-only prompt, no register, and run prompt changes are implemented and verified |
| 9. Prompt label / page menus / demo MCP cleanup | completed | Prompt label is context-correct, resource commands default to control pages, demo generated MCP is per-server, and docs clarify unified auth |
| 10. Command scope / developer journey doc revision | completed | `devkit产品交互设计.md` clearly separates global/devkit/project/page/run scopes, lists valid commands per page, and adds success/failure demo scripts without changing code |
| 11. Unified market-research-agent journey rewrite | completed | §20/§23/§24 are aligned to the single market-research-agent journey, knowledge/workspace/MCP scope rules, generated asset snippets, and docs-only verification checks |
| 12. Example-first command manual rewrite | completed | §23 is now the primary command manual with detailed usage, edit rules, file impacts, success/failure outputs, and project-layer `/resume` semantics |
| 13. Reapply after external doc drift | completed | Latest `devkit产品交互设计.md` again has §23 as the primary example-first command manual, §24 aligned scope supplement, project-layer `/resume`, page-based Prompt/Knowledge editing, and no old offline/workspace clean/reset/MCP update command designs |

## Decisions

- Per user instruction, `auto_allow ---> auto_permissions`: use `auto_permissions` for automatic/platform-decided control in developer-visible configs and terminal output.
- Keep existing `.trismind/` project template for generated projects in this batch; demo `trismind/` structure remains documented as demo-specific unless a later product decision changes it.
- Workspace creation is now documented as `/workspace init`; prototype keeps `/workspace new` only as a compatibility alias and no longer advertises cloud workspace upload/download.
- Generated config is now planned as `trismind/generated/*`; `policy.yaml` remains developer-editable and `effective_policy.yaml` is generated.
- New project scaffold now uses `metadata.yaml`, `trismind/project.yaml`, `trismind/policy.yaml`, `prompts/system.md`, and `trismind/generated/`; root `agent.yaml` is legacy compatibility, not the new edit surface.
- MCP design follows Codex MCP transports and fields: streamable HTTP and stdio are primary, legacy SSE is compatibility only, and reload refreshes discovered schema without upgrading server packages.
- Prompt design is L5-only for developers: `/prompt init/edit/render-preview/validate system` manages `prompts/system.md`; L6/L7 come from `SKILL.md` and generated tool contracts.
- The active developer journey is the single `market-research-agent` path in §23; old A-G/J1-J5 fragmented scripts are no longer the primary specification.
- Session restoration is exposed through project-layer `/resume`; run/session control commands stay in `run:<session_id> ▸`.

## Risks

- Existing tests asserting old `*.skill.yaml` paths were updated to `SKILL.md` and pass.
- Test runs touched tracked `__pycache__` files; they are generated artifacts and should not be reviewed as product changes.
