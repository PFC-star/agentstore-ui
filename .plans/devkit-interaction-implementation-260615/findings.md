# DevKit Interaction Implementation Findings

## Initial Findings

- Current main prototype is `原型/devkit/`.
- Current demo custom tool example already models the desired complete `tool.yaml` structure.
- Current `/tool new` and `/skill new` are the highest-impact misleading scaffolds.
- `/policy` is absent from command registry and handlers.

## Completed Findings

- `auto_permissions/user_confirm/deny` is now the active developer-facing control vocabulary across the main interaction doc, DevKit prototype defaults, demo policy, and historical reference docs.
- Capabilities in tool contracts are now treated as declarations only. Policy control lives in `policy.yaml`, including MCP callable overrides.
- DevKit prototype command coverage now includes the interaction-doc flows for `/policy`, `/skill import`, `/tool import`, richer tool schema/validate/test paths, `/tool mcp schema`, `/run --plan`, `/run --capability`, and `/run --end`.
- Demo MCP config now describes server/tool exposure, while `trismind/policy.yaml` carries callable controls for `mcp.github.get_repo`, `mcp.github.create_issue`, and `mcp.github.delete_repo`.
- The plan editing path no longer depends on PyYAML being installed for the subset of `plan.yaml` DevKit writes itself.

## Residual Product Decision

- Generated projects still use root `agent.yaml + .trismind/*`, while the curated demo uses `metadata.yaml + trismind/agent.yaml + trismind/policy.yaml + tools/mcp/mcp.yaml`. The implementation now supports both where practical, but the final product directory convention still needs an explicit decision.
