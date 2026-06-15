# Prototype Interaction Diff Plan

## Goal

Create a detailed, executable gap document comparing the current DevKit prototype under `原型/` with `项目管理/devkit产品交互设计.md`, especially the runtime opened by `./venv/bin/python devkit_v04.py`.

## Scope

- Source of truth: `项目管理/devkit产品交互设计.md` with PRD2-aligned semantics.
- Prototype entry: `原型/devkit_v04.py`.
- Prototype implementation: `原型/devkit/`.
- Tests and validation docs: `原型/devkit/tests/`, root-level `原型/test_*.py`, `原型/P*_验证指南.md`, `原型/README.md`, `原型/USAGE.md`, and related markdown guides.
- Output: a standalone gap document in `原型/` that can drive later one-by-one implementation tasks.

## Phases

| Phase | Status | Input | Output | Acceptance |
|---|---|---|---|---|
| 1. Plan setup | complete | User request, repo constraints | `.plans/prototype-interaction-diff-260610/` files | Planning files exist and task scope is explicit |
| 2. Extract spec anchors | complete | `devkit产品交互设计.md` | Findings grouped by interaction area | Current expected commands, OPs, flows, config semantics are captured |
| 3. Inspect prototype runtime | complete | `devkit_v04.py`, `原型/devkit/` | Findings with file/line references | Runtime behavior and command handlers are mapped |
| 4. Inspect tests and docs | complete | Prototype tests and guides | Findings with stale/required test changes | All old `/plan`, `/mcp`, `sub_ops`, `permission_decision`, `mcp_call`, etc. references are classified |
| 5. Write gap document | complete | Findings | `原型/DevKit_v04_交互设计差异文档.md` | Each gap has current state, expected state, impact, files, suggested tests, priority |
| 6. Verify coverage | complete | Gap doc + `rg` checks | Final review notes | Gap doc covers command, UI, Waterfall, config, workspace, tests, docs |
| 7. Second-pass expansion | complete | v0.4.2 interaction spec, PRD2/V2 anchors, runtime/tests scan | Expanded gap doc P0/P1/P2 sections | Added run lifecycle, governance files, submit/review, startup/open/delete, completion/help, TDC/budget, legacy boundaries |

## DoD

- Difference document is actionable for staged implementation.
- It includes test-related gaps, not just implementation gaps.
- It separates current prototype gaps from historical-reference files.
- It uses the same project example where relevant: AI coding assistant market research.
- It does not modify prototype behavior in this pass.

## Errors Encountered

| Error | Attempt | Resolution |
|---|---|---|
| None yet | - | - |

## Final Notes

- Created `原型/DevKit_v04_交互设计差异文档.md`.
- Did not modify prototype runtime behavior.
- Verification used keyword scans over `原型/devkit`, prototype root tests, and prototype guide docs.
- 2026-06-10 second pass expanded the document from 8 sections to 812 lines and added missing v0.4.2 surfaces. Runtime code remains unchanged.
