# Project Layer Command Gap Check

## Goal
Compare the implemented DevKit prototype against the developer journey document for project-layer commands after entering a project.

## Scope
- Include only the project-layer command whitelist requested by the user: `/help`, `/init`, `/validate`, `/edit`, `/env`, `/config`, `/tool`, `/tool mcp`, `/skill`, `/prompt`, `/knowledge`, `/policy`, `/sync`, `/build`, `/test`, `/exit`, `/submit`, `/review`, `/workspace`, `/run`.
- Treat `/doctor` as merged into `/validate`; it should not remain as a project-layer primary command.
- Treat `/diff` and `/resume` as removed from the project-layer primary command set.
- Exclude implementing fixes in this phase unless explicitly requested after the gap report.
- Include project-layer `/run` setup command availability and argument entry, but exclude run scope execution behavior after setup.

## Phases
1. Complete - Locate relevant §23 developer journey sections and project-layer command list.
2. Complete - Inspect prototype routing, handlers, completions, state, and tests.
3. Complete - Build a gap table: documented behavior vs current implementation.
4. Complete - Identify highest-risk mismatches and recommended implementation order.

## Outputs
- `.plans/project-prerun-gap-260705/findings.md`
- `.plans/project-prerun-gap-260705/progress.md`
- `原型/DevKit_项目层命令实现差异清单_20260705.md`
- Final concise gap report to user.

## Verification
- Findings reference concrete files/sections or handler names.
- No prototype code edits during gap discovery.
