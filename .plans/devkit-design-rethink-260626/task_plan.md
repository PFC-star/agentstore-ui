# DevKit Design Rethink Plan - 2026-06-26

## Goal
Produce a grounded set of DevKit design improvement opportunities and introducible patterns, based on PRD2 first, existing DevKit design second, and selected references from Huawei AgentArts, local devikit reference folder, CUGA docs, Apple Evaluations, and adjacent agent development platforms.

## Scope
- In scope: design analysis, opportunity framing, capability suggestions, MVP sequencing, risks, and next steps.
- Out of scope: rewriting canonical product docs in this pass, prototype implementation, detailed visual mockups.

## Source Priority
1. `项目管理/agent-store-overall-pdr(2).md`
2. `项目管理/devkit产品设计文档总纲V2.md`
3. `项目管理/devkit产品交互设计.md`
4. `项目管理/09_DevKit总纲修订策略.md`, related DevKit and permission docs
5. Reference materials and public platform docs, only when consistent with PRD2 semantics

## Phases

### Phase 1 - Baseline Extraction
Status: complete

Inputs:
- PRD2
- DevKit V2 overview
- DevKit interaction design
- Revision strategy and permission docs

Outputs:
- Current design baseline and gaps recorded in `findings.md`

Acceptance:
- Must cover Agent / Session / Thread / Mode / Workspace / TDC.
- Must identify constraints from permissions and dual Web/Desktop runtime.

### Phase 2 - Reference Scan
Status: complete

Inputs:
- Huawei AgentArts PDF
- `devikit设计思路参考/`
- local platform references
- CUGA docs and Apple Evaluations docs when accessible

Outputs:
- Transferable patterns and rejected/non-fit patterns in `findings.md`

Acceptance:
- Each introduced idea must explain how it maps to Agent Store semantics.
- Ideas that conflict with PRD2 must be rejected or reframed.

### Phase 3 - Synthesis
Status: complete

Outputs:
- Prioritized improvement opportunities
- MVP / V1 / later sequencing
- Risks and validation path

Acceptance:
- Result must be actionable enough to become a future doc patch.
- Must separate product IA, workflow, evaluation, operations, governance, and developer experience.

## Progress Log
- 2026-06-26: Created plan and began baseline extraction.
- 2026-06-26: Completed baseline extraction from PRD2, DevKit V2, interaction design, gap analysis, and permission matrix.
- 2026-06-26: Completed reference scan of Huawei PDF TOC/excerpts, local visual references, and locally available platform reference notes. External CUGA/Apple pages could not be directly fetched due DNS/network restrictions.
- 2026-06-26: Completed synthesis into prioritized improvement themes.

## Errors Encountered
| Error | Attempt | Resolution |
|---|---|---|
| Initial path `devikit设计思路参考文件夹` not found | `rg --files` against that path | Located actual directory as `devikit设计思路参考` |
| External docs unavailable through local curl | `curl -I` to CUGA, Apple, OpenAI, LangSmith docs | Marked external web material as not fully verified in this pass; relied on PRD2, local docs, Huawei PDF, and local reference images |
