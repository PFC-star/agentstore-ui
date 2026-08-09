# Progress

- 2026-07-05: Started gap check focused on project-layer commands before `/run`.
- 2026-07-05: Read §23.3-§23.13 developer journey anchors and prototype command routing/handlers.
- 2026-07-05: Ran headless sample commands on `market-research-agent-demo`; confirmed non-Workspace page commands are not routed and several old Tool/Policy/Edit/Diff semantics remain.
- 2026-07-05: Wrote prioritized gap table and recommended implementation order to `findings.md`.
- 2026-07-05: Merged the 2026-07-03 full §23 audit, the project pre-run findings, and the five new review comments into `原型/DevKit_项目层命令实现差异清单_20260705.md`.
- 2026-07-05: Updated scope per user review: project-layer `/help` must only expose the requested whitelist; `/doctor` is merged into `/validate`; `/diff` and `/resume` are removed; `/submit`, `/review`, and project-layer `/run` are included.
- 2026-07-05: Added missing project-layer `/test` command to the whitelist, help expectations, detailed gap section, and acceptance commands.
- 2026-07-05: Refined the project-layer gap list per follow-up: `Policy/Skill/Tool/MCP ▸ edit` are explicit required page commands with unified Editor validation, and Workspace is marked as a reuse/integration item for the already completed §23.10/shared implementation.
