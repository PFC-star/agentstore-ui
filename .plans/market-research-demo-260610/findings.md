# Findings: market-research-agent-demo

## Initial Findings

- `/open` currently shows `cloud-demo-agent` and `missing-local-agent` only when no recent projects exist.
- `/open <name>` first treats path-like arguments as file paths only when a project is already open, then checks explicit cloud demo handling, then checks `state.projects`.
- A preset project can be wired by adding a helper that returns `原型/demo_projects/market-research-agent-demo` and adding it to `/open` no-arg and `/open market-research-agent-demo`.
- Existing tests use `test_p3.py` for `/open` cloud/missing behavior; extending that file is the lowest-risk coverage path.

## Completion Findings

- The preset demo is intentionally stored inside the prototype repo rather than generated into `~/agents`, so the demo remains reproducible and can be opened on any machine with the repo.
- `cmd_open()` now exposes this preset both in the empty recent-projects view and as a direct project name.
- The field reference is extensive enough for screen narration: it covers `agent.yaml`, `.trismind/config.toml`, `.trismind/policy.yaml`, `.trismind/tdc.yaml`, `.trismind/mcp.yaml`, Skill YAML, and Tool YAML fields.
- Existing cloud/missing `/open` behavior remains intact after adding the preset.
