# Progress

- 2026-07-03: Created task tracking files.
- 2026-07-03: Updated §23.1-§23.6 for menu removals, version/upgrade/help/exit wireframes, new/open/delete/init flows, integrated edit UI, config/env, Knowledge retrieval config, and Policy/MCP permission examples.
- 2026-07-03: Updated §23.11, §23.16 and §24 references to use `trismind/config.yaml`, `knowledge/retrieval.yaml`, and integrated editor terminology.
- 2026-07-03: Ran targeted §23 checks for removed commands and required new terms; code fences in §23 are balanced.
- 2026-07-03: Implemented second-round 51-comment revision across §23.2-§23.15, including scope-aware help, key-value env, Jinja2 prompt rules, Knowledge file/folder flows, Policy page flow, Skill duplicate/import states, Tool template and `@tool` schema generation, MCP editable config under `tools/mcp`, Workspace pickers, Test before Run, Run setup/plan/approval flows, and latest-review/network recovery behavior.
- 2026-07-03: Updated §23.16, §24 and this plan directory with the 51-comment coverage map.
- 2026-07-03: Deepened §23 market research demo: added consistent demo variables, outputs and project tree; expanded `/new`, `/open`, `/delete`, `/init`, `/edit`, `/config`, Prompt, Knowledge, Policy, Tool, MCP, Workspace, Sync, Test, Run and Submit/Review examples.
- 2026-07-03: Corrected policy HTTP semantics so `network.methods.default` coexists with host-specific `network.methods.hosts.<host>` and `network.hosts.<host>` control policy.
- 2026-07-03: Corrected Tool flow so developer edits `tools/market_research_exporter/tool.py` and generated contract is `trismind/generated/tools/market_research_exporter/tool.yaml`.
