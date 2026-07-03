# DevKit Journey Gap Implementation Plan

## Goal
Bring the `原型/` DevKit prototype closer to `项目管理/devkit产品交互设计.md` §23 by first documenting implementation gaps, then correcting the highest-impact command, asset, scope, and test behaviors.

## Current Phase
Phase 1

## Phases

### Phase 1: Gap Document
- [x] Read §23 developer journey and current prototype implementation.
- [x] Compare against `handlers.py`, `state.py`, `app.py`, `ui/completion.py`, and existing journey tests.
- [ ] Create `原型/DevKit_开发者旅程实现差异文档_20260703.md`.
- **Status:** in_progress

### Phase 2: Prototype Semantics
- [ ] Add explicit page/scope state for project pages, run, and editor.
- [ ] Align project templates with §23 file structure.
- [ ] Reject generated-file edits and path escapes.
- **Status:** pending

### Phase 3: Missing Journey Commands
- [ ] Implement Knowledge page commands.
- [ ] Align Tool page with `tool.py` + `README.md` source and generated contracts.
- [ ] Align Workspace commands with snapshot/revert/diff/prune-missing.
- [ ] Align Run setup with `--session`, `--workspace`, `--plan`, and `--approval`.
- **Status:** pending

### Phase 4: Tests
- [ ] Expand §23 headless tests for file tree, scope, generated edit rejection, Knowledge, Workspace, Run setup, and offline submit.
- [ ] Run the existing and expanded tests.
- **Status:** pending

### Phase 5: Delivery
- [ ] Update `findings.md` and `progress.md` with implemented evidence.
- [ ] Summarize changed files and verification.
- **Status:** pending

## Key Questions
1. Does the prototype need full runtime behavior or a faithful deterministic terminal prototype? Answer: deterministic prototype is acceptable, but command outputs and asset effects must match §23 unless marked as mock.
2. Should historical commands remain? Answer: only as migration errors or aliases where §23 explicitly allows shortcuts.

## Decisions Made
| Decision | Rationale |
|----------|-----------|
| Use §23 as direct acceptance contract | User explicitly asked to follow the developer journey almost strictly. |
| Keep edits scoped to `原型/` and this `.plans/` directory | Repository has many existing changes that must not be reverted. |
| Preserve existing headless testing style | Current tests instantiate `DevKitApp` directly and are fast enough for repeated verification. |

## Errors Encountered
| Error | Attempt | Resolution |
|-------|---------|------------|
| Existing worktree contains many unrelated changes | 1 | Do not revert; edit only task-owned files. |

## Notes
- Reference priority: PRD2 semantics, DevKit V2纲, then §23 interaction details.
- Existing `devkit.tests.test_developer_journey` passing means old broad journey coverage passes, not full §23 compliance.
