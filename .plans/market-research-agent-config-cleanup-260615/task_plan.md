# market-research-agent-demo config cleanup plan

## Goal

Reorganize `market-research-agent-demo` so `agent.yaml` is clean, developer-editable, and not overloaded with generated tool/skill/runtime/governance/review/submission details.

## Decisions

- `agent.yaml` remains the developer-facing manifest.
- CLI/tool-managed imported Skills, Tools, run, workspace, and tests are grouped in `.trismind/devkit.yaml`.
- Governance remains split across `.trismind/policy.yaml`, `.trismind/tdc.yaml`, and `.trismind/mcp.yaml`.
- `demo_scenarios`, `examples`, `field_reference`, `metadata.repository`, `metadata.tags`, `review`, and `submission` are removed from `agent.yaml`.
- Test definitions stay in `test/cases/` and are no longer duplicated in `agent.yaml`.

## Acceptance Criteria

- `agent.yaml` clearly marks developer-editable vs CLI-managed references.
- Generated/imported Skill, Tool, run, workspace, and test registrations are grouped outside `agent.yaml`.
- Governance files remain separate by policy/TDC/MCP responsibility.
- Removed fields match the requested cleanup.
- YAML/TOML/Python syntax checks pass.

## Phases

1. Review existing config - complete
2. Restructure files - complete
3. Update docs and validate - complete

## Validation

- Parsed all active YAML config files with Ruby `YAML.load_file`.
- Parsed `.trismind/config.toml` with Python `tomllib`.
- Scanned for removed manifest fields: `demo_scenarios`, top-level `examples`, `submission`, `review`, `repository`, `tags`, and `field_reference`.
- Confirmed no `__pycache__` or `.pyc` artifacts remain in the demo directory.
- Corrected over-splitting by grouping Skill, Tool, run, workspace, and test assembly into `.trismind/devkit.yaml`.
