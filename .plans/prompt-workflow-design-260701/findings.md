# Findings

## Existing DevKit Constraints

- DevKit interaction model is terminal REPL + statusbar + stream, not a page-based builder.
- Existing run control uses `plan_control = none | locked | editable`.
- Existing run flow supports `/run`, `/approve`, `/reject`, `/skip`, `/run step <n>`, `/run from <n>`, and `/run plan-edit` in the current plan model.
- Prompt files are manually edited by developers; DevKit generates skeletons and provides preview/validation rather than AI authoring.
- Permissions, workspace, trace, and TDC are core runtime governance concerns and must apply from dev-time through test/submit.

## Design Direction

- Prompt Workflow should be a new workflow layer between prompt assets and run plan instantiation.
- User-facing plan must be simplified to stage goals, outputs, confirmations, and execution options.
- Internal workflow plan can retain graph, stage profiles, memory packets, switch rules, permissions, TDC, and runtime routing.
