# Non-Run Documentation Contract Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the non-Run DevKit prototype follow the current `docs/` tutorial contract, with one footer-owned interaction model, canonical project initialization, and consistent page/resource commands.

**Architecture:** Keep the existing single-process TUI and handler structure, but centralize pending-state ownership in `DevKitApp` so all non-Run panels suppress the normal editor and command history. Move project detection/init to the current working directory and use `trismind/config.yaml` as the canonical project marker; then progressively narrow command handlers and validation to the documented page contracts.

**Tech Stack:** Python 3.9 prototype, `readchar`, `PyYAML`, unittest-style executable test modules.

## Global Constraints

- Do not modify `docs/usage/3-4-debug-and-run.md`, `docs/cli/4-5-run.md`, or Run/debug behavior.
- Preserve all pre-existing user changes and do not reset, checkout, or clean the worktree.
- Follow the current tutorial text over `docs/TODO.med` when they conflict.
- Non-Run panels render only in the reserved footer; they do not append picker choices, `Keys:`, `y/n`, or prompt echoes to the stream.
- Every non-Run page returns with `exit`; project/resource commands use bare words.

### Task 1: Establish the new contract tests

**Files:**
- Create: `原型/devkit/tests/test_document_contract.py`
- Modify: none

- [ ] **Step 1: Write failing tests** for empty-directory `init`, canonical template paths, pending footer ownership, no history mutation, and documented command availability.
- [ ] **Step 2: Run the focused test module** and confirm failures identify missing behavior rather than import errors.

### Task 2: Centralize non-Run pending panel ownership

**Files:**
- Modify: `原型/devkit/app.py`
- Modify: `原型/devkit/state.py` only if a new non-Run pending field is required
- Test: `原型/devkit/tests/test_document_contract.py`

- [ ] **Step 1: Make one helper enumerate every non-Run pending state.** It must cover init, delete, workspace, test, MCP, resource import/add/action, object pickers, and editor input stages.
- [ ] **Step 2: Route key events through that helper before completion/history handling.** Arrow/j/k only update the panel; Enter/Esc dispatch to the panel resolver; ordinary input cannot reach the line editor.
- [ ] **Step 3: Remove non-Run command echoes and duplicate footer labels.** Keep final result messages only.
- [ ] **Step 4: Run the focused panel tests and the existing UI interaction tests.** Update stale tests only where the tutorial intentionally changed the contract.

### Task 3: Implement current-directory canonical init

**Files:**
- Modify: `原型/devkit/app.py`
- Modify: `原型/devkit/commands/handlers.py`
- Modify: `原型/devkit/tests/test_document_contract.py`

- [ ] **Step 1: Make project root be `Path.cwd()` and allow `init` without a pre-existing project.**
- [ ] **Step 2: Generate only the documented minimal/full/empty files, with metadata inside `trismind/config.yaml`.**
- [ ] **Step 3: Remove top-level `metadata.yaml` from detection, validation, and edit aliases while preserving read-only migration handling where needed.**
- [ ] **Step 4: Verify initialization, conflict handling, and project-page navigation in isolated temporary directories.**

### Task 4: Align page routing and command surfaces

**Files:**
- Modify: `原型/devkit/app.py`
- Modify: `原型/devkit/commands/handlers.py`
- Modify: `原型/devkit/ui/completion.py` if registry assumptions require it
- Test: `原型/devkit/tests/test_document_contract.py`

- [ ] **Step 1: Narrow global/project/page command sets to the tutorial commands and make `exit` the only return command.**
- [ ] **Step 2: Implement independent workspace, session, and IDE page entry/exit behavior.**
- [ ] **Step 3: Rename visible Agent terminology to Node and remove obsolete page commands without changing Run internals.**
- [ ] **Step 4: Align resource-page command routing for skill, tool, knowledge, policy, config, test, MCP, Node, and Workflow.**
- [ ] **Step 5: Run page-level focused tests and compile checks.**

### Task 5: Unify resources, validation, build, and publish preflight

**Files:**
- Modify: `原型/devkit/commands/handlers.py`
- Modify: relevant demo fixtures under `原型/demo_projects/`
- Create/modify: `docs/resources/*.md` only for links required by the tutorial
- Test: `原型/devkit/tests/test_document_contract.py`

- [ ] **Step 1: Normalize project-level resource references and canonical Node/Workflow paths.**
- [ ] **Step 2: Implement validate target parsing for project, resource type, and named resource.**
- [ ] **Step 3: Reuse the same validator from build and submit preflight.**
- [ ] **Step 4: Verify minimal/full/empty templates and update the implementation TODO with completed items and remaining evidence.**

### Task 6: Final non-Run verification

- [ ] **Step 1: Run focused contract tests, existing non-Run tests, and `compileall`.**
- [ ] **Step 2: Run static scans for old visible terms and stream-written picker prompts.**
- [ ] **Step 3: Run `git diff --check` and summarize any pre-existing or unrelated failures without modifying Run code.**
