# Task Plan: DevKit Interaction Design and Prototype

## Goal
Modify the DevKit developer journey interaction design and corresponding prototype code to support explicit Session deletion, project-level Session List deletion, and corrected `/run` + `/mode` + trigger-word flows for no-plan, plan, and editable modes.

## Current Phase
Phase 5

## Phases

### Phase 1: Requirements & Discovery
- [x] Capture user intent
- [x] Read execution/design skill rules
- [x] Read priority reference documents
- [x] Inspect current interaction design document
- [x] Locate and inspect DevKit prototype code
- [x] Document findings in findings.md
- **Status:** complete

### Phase 2: Scope & Change Plan
- [x] Identify concrete gaps between PRD2, DevKit overview, interaction document, and prototype
- [x] Define proposed document edits and prototype edits
- [x] Confirm or assume MVP scope where unspecified
- **Status:** complete

### Phase 3: Documentation Update
- [x] Update interaction design document with traceable design decisions
- [x] Preserve PRD2 priority over older drafts
- [x] Record assumptions, risks, and unresolved items
- **Status:** complete

### Phase 4: Prototype Update
- [x] Update DevKit prototype code to match revised interaction design
- [x] Run local verification where available
- [x] Capture command-output evidence in progress.md
- **Status:** complete

### Phase 5: Review & Handoff
- [x] Review against PRD2, DevKit overview, and AGENTS.md constraints
- [x] Summarize completed items, incomplete items, risks, and next steps
- **Status:** complete

## Key Questions
1. What does PRD2 require for Session/Thread/Mode semantics and permission-governed flows?
2. What does the current interaction design say about developer journey, `/run`, plan mode, and editable mode?
3. Where does the prototype currently encode session lifecycle, project-level session list, `/run`, `/mode`, and prompt trigger behavior?
4. What minimal changes make the documentation and prototype agree with the user's intended flow?

## Decisions Made
| Decision | Rationale |
|----------|-----------|
| Use PRD2 as the highest-priority source | Repository AGENTS.md defines PRD2 as P0 and forbids older docs overriding it. |
| Preserve existing dirty worktree changes | Many relevant files are already modified; they may be user or prior-session work and must not be reverted. |
| Use `/session` as the project-layer Session List command | It provides a concrete project-page Session List surface without reintroducing `/resume`; `/run` remains the only start/continue entry. |
| Make no-plan (`plan_control=none`) the prototype default | User explicitly corrected the default: `/run` should enter no-plan mode unless flags, config, or `/mode` choose another mode. |

## Errors Encountered
| Error | Attempt | Resolution |
|-------|---------|------------|
| `test_developer_journey` fails on old `/new ... --path ... --template full` quick-mode assumptions | 1 | Logged as existing stale test mismatch; current `test_devkit_scope` verifies `/new` rejects arguments. |
| `test_integration` fails on old quick-mode `/new`, `/doctor`, `config.toml`, MCP setup assumptions | 1 | Logged as existing stale test mismatch; not caused by current Session/Run change. |
| `test_p3` expects immediate `/delete session` without confirmation | 1 | Current product requirement adds confirmation; high-relevance Run scope test now covers confirmed deletion. |

## Notes
- Current date: 2026-07-06.
- Repository is document-oriented; avoid treating it as a normal business-source repo without checking structure first.
