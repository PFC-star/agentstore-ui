# market-research-agent-demo balanced config plan

## Goal

Adjust the demo configuration so it is not split too finely, while still showing editable vs CLI/DevKit-managed fields clearly. The demo source should be readable and every field in the main example files should have comments.

## Decisions

- Keep `agent.yaml` as the primary demo source and developer-editable manifest.
- Merge skills, tools, run, workspace, and tests into one `.trismind/devkit.yaml`.
- Keep governance files separate: `.trismind/policy.yaml`, `.trismind/tdc.yaml`, `.trismind/mcp.yaml`.
- Remove the overly granular `.trismind/generated/*.yaml`, `.trismind/run.yaml`, `.trismind/workspace.yaml`, and `.trismind/tests.yaml`.
- Add field-level comments to `agent.yaml` and `.trismind/devkit.yaml`.

## Acceptance Criteria

- `agent.yaml` and `.trismind/devkit.yaml` are the two main annotated example sources.
- Skill/tool/run/workspace/test settings are together in one file.
- Governance remains split by concern.
- YAML/TOML validation passes.
- Docs match the new structure.

## Phases

1. Review current split - complete
2. Merge DevKit config and annotate fields - in_progress
3. Update docs and validate - pending
