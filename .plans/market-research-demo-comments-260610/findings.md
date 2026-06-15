# Findings

- `agent.yaml` is structurally complete but too terse for demo readers; it depends heavily on `docs/config-field-reference.md`.
- `.trismind/policy.yaml`, `.trismind/tdc.yaml`, `.trismind/config.toml`, and `.trismind/mcp.yaml` encode key governance semantics without inline explanation.
- Tool and skill YAML files define contracts but do not explain how they map into the market-research flow.
- `testing.cases` references `empty-keywords-should-error.test.yaml`, but that file is not present in the current demo directory.
- Worktree contains unrelated uncommitted changes outside this demo; edits should stay narrowly scoped.
