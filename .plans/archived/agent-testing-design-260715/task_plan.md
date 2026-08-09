# Task Plan: Agent Testing and Evaluation Product Design

## Goal
Design a traceable, phased Agent testing and evaluation system for Agent Store and DevKit, informed by PRD2 plus Apple, Huawei, OpenAI, and adjacent platform patterns.

## Current Phase
Complete

## Phases

### Phase 1: Baseline and Requirements
- [x] Inspect PRD2, DevKit test interaction, current prototype test schema, and prior rethink findings
- [x] Define target users, jobs, boundaries, and governance constraints
- **Status:** complete

### Phase 2: Reference Research
- [x] Extract Huawei AgentArts evaluation lifecycle and product objects
- [x] Verify Apple Evaluations concepts from official sources
- [x] Compare OpenAI and other useful evaluation patterns, documenting official-source access limits
- **Status:** complete

### Phase 3: Product and Domain Design
- [x] Define Test Case, Dataset, Run, Trace, Evaluator, Result, Baseline, and Feedback Pack
- [x] Design developer journeys and CLI/SaaS responsibilities
- [x] Define metrics, failure taxonomy, governance, and TDC integration
- **Status:** complete

### Phase 4: Architecture and Delivery Plan
- [x] Define local/cloud execution architecture and storage boundaries
- [x] Compare implementation options and recommend a phased path
- [x] Produce MVP acceptance criteria and delivery milestones
- **Status:** complete

### Phase 5: Synthesis
- [x] Verify traceability to sources and PRD2
- [x] Record risks, assumptions, and open decisions
- [x] Deliver concise design proposal
- **Status:** complete

## Key Questions
1. Is the first product a deterministic test runner, an evaluation platform, or a unified quality system?
2. How should trajectory/tool/permission/TDC assertions coexist with final-answer scoring?
3. Which functions belong in local DevKit versus Developer Center SaaS?
4. How do production traces become sanitized regression cases without leaking user data?
5. What is the smallest MVP that materially improves Agent quality?

## Decisions Made
| Decision | Rationale |
|----------|-----------|
| Treat testing as a lifecycle, not one command | Agent quality requires build-time tests, offline evaluation, online monitoring, and feedback regression. |
| Keep PRD2 as the normative source | External platforms are references, not requirements that override Agent Store semantics. |
| Present three implementation options before implementation | The file-based planning workflow requires the architecture choice to remain explicit and user-controlled. |

## Errors Encountered
| Error | Attempt | Resolution |
|-------|---------|------------|
| Browser skill was initially read from an obsolete cache path | 1 | Located and read the currently installed browser skill version. |
| OpenAI Docs MCP tools were unavailable and `codex mcp list` could not load global config because `model_reasoning_effort = "ultra"` is unsupported | 1 | Preserve user global config; use the skill-approved official-domain browser fallback for a narrow docs lookup. |
| Official OpenAI docs browser fallback returned `ERR_CONNECTION_RESET` | 2 | Stop expanding the lookup; treat OpenAI patterns as non-normative context and base decisions on verified PRD2, Apple, and Huawei sources. |

## Notes
- No DevKit business code changes in this task.
- Explicitly separate MVP requirements from later evaluation/operations capabilities.
