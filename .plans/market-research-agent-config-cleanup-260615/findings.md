# Findings

- Current `agent.yaml` contains runtime guardrails, governance summaries, test commands, review mock feedback, submission packaging, demo scenarios, examples, and full Skill/Tool registration.
- `metadata.repository`, `metadata.tags`, and `field_reference` conflict with the desired developer SaaS ownership model.
- `review` and `submission` are not part of the Agent runtime contract and should be owned by DevKit/Agent Store workflow outside the manifest.
- Skill and Tool YAML files already exist in `skills/` and `tools/`; the main manifest only needs to point at CLI-managed generated registries.
- Existing `.trismind/config.toml` mixes project, run, workspace, and UI. Splitting run/workspace into YAML makes the boundaries easier to explain in this demo.
