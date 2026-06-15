# Findings

- Previous cleanup split skills, tools, run, workspace, and tests into separate files. This is accurate but too fragmented for a demo source.
- User wants market-research-agent-demo itself to be the source of the demo and each field annotated.
- `agent.yaml` should not carry tags/repository/demo_scenarios/examples/review/submission, but it should be well-commented.
- A single `.trismind/devkit.yaml` can balance readability and separation: it groups DevKit-managed enablement and runtime config while keeping governance files dedicated.
