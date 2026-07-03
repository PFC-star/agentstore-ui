# Prompt Workflow Design Plan

## Goal

Create a complete Prompt Workflow design detail document aligned with the existing DevKit interaction design, PRD2 semantics, and DevKit V2 product constraints.

## Scope

- Add a new design document under `项目管理/`.
- Align with `devkit产品交互设计.md` rather than replacing it.
- Cover user-facing simplified plan editing, stage execution, workflow switching, declarative switch rules, control flow, trace, permissions, TDC, and test/submit implications.

## Phases

| Phase | Status | Output | Acceptance |
|---|---|---|---|
| 1. Context review | complete | Findings from current DevKit docs | Key constraints captured |
| 2. Document drafting | complete | New Prompt Workflow design doc | Complete sections and examples |
| 3. Review pass | complete | Final consistency check | No obvious contradiction with existing interaction model |
| 4. Diff comment revision | complete | Revise problem framing and switching design | Comments 1-7 addressed |
| 5. Workflow final model revision | complete | Rewrite workflow/stage/switch/handoff/debug design | New feedback addressed |

## Decisions

- Keep existing `plan_control` semantics and map Prompt Workflow onto it.
- User-facing `editable` means conversational plan patch, not graph-level permission editing.
- Switching cannot rely on brittle rule matching only; it needs a hybrid dispatcher with LLM semantic routing, structured decisions, confidence thresholds, clarification, and deterministic gates.
- Stage and workflow switching both require directional handoff strategies, with code/model/user evaluators and dedicated debug commands.

## Errors Encountered

None.
