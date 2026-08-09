# Task Plan: DevKit Fullscreen Terminal Layout

## Goal
Convert the DevKit prototype from repeated print output into a responsive fullscreen TUI with a persistent top bar, scrollable content viewport, persistent input area, and a Run-only secondary status bar.

## Current Phase
Complete

## Phases

### Phase 1: Requirements and Current Architecture
- [x] Capture the annotated-screen requirements
- [x] Inspect render loop, stream storage, input handling, resize handling, and tests
- [x] Record constraints and current behavior in findings.md
- **Status:** complete

### Phase 2: Testable Layout Design
- [x] Define row allocation and narrow-terminal degradation rules
- [x] Add failing tests for frame composition, scrolling, Run-only bar, and resize
- [x] Review implementation plan against current architecture
- **Status:** complete

### Phase 3: Fullscreen Renderer Implementation
- [x] Implement terminal-size-aware frame composition
- [x] Keep top and bottom regions stable while content scrolls
- [x] Show the secondary status bar only in Run scope
- [x] Integrate completion, prompts, and transient UI without repeated chrome
- **Status:** complete

### Phase 4: Interaction and Resize Verification
- [x] Verify keyboard scrolling and follow-tail behavior
- [x] Verify resize reflow across large, narrow, and short terminals
- [x] Run focused and regression tests
- [x] Exercise the prototype in a PTY and inspect captured frames
- **Status:** complete

### Phase 5: Documentation and Delivery
- [x] Update interaction documentation if implementation changes normative behavior
- [x] Record evidence, residual risks, and modified files
- [x] Confirm all acceptance criteria and deliver
- **Status:** complete

### Phase 6: Real Terminal Wheel Input
- [x] Compare Claude Code ScrollBox bindings and mouse parsing
- [x] Add failing tests for SGR/X10 wheel sequences and raw escape reads
- [x] Enable mouse tracking only while the alternate screen is active
- [x] Connect wheel events to bounded line scrolling and sticky-tail recovery
- [x] Verify mouse wheel and PageUp/PageDown in a real PTY
- **Status:** complete

### Phase 7: Raw-Mode Screen Corruption Regression
- [x] Diagnose the staircase rendering from the user screenshot
- [x] Add a regression test that frames do not depend on newline output processing
- [x] Preserve terminal output flags while enabling character-at-a-time input
- [x] Verify aligned rendering and wheel scrolling in a real PTY
- **Status:** complete

## Acceptance Criteria
- Topbar remains visible and is not appended to command history.
- Input prompt remains visible at the bottom in every non-exited scope.
- Middle content uses all remaining rows and supports history scrolling.
- New output follows the tail unless the user is intentionally viewing older content.
- The secondary mode/session status row is absent outside Run and visible inside Run.
- The interface recomputes layout when terminal dimensions change and fills the screen.
- Narrow and short terminals degrade without tracebacks, incoherent overlap, or unbounded lines.
- Existing command, Run, approval, completion, and input tests remain green or are intentionally updated to the new contract.

## Key Questions
1. Can the existing ANSI renderer support reliable fullscreen redraw without a new dependency?
2. Which existing Stream messages are chrome versus scrollable content?
3. How do completion/picker overlays participate in the fixed bottom region?
4. What minimum terminal dimensions need an explicit compact fallback?

## Decisions Made
| Decision | Rationale |
|----------|-----------|
| Start with the existing ANSI/readchar architecture | It minimizes dependency and behavioral churn; validate after architecture inspection. |
| Treat this as a screen compositor change, not command-output styling | The requested behavior requires stable regions and one authoritative frame. |
| Use testable pure frame/layout functions where possible | Terminal rendering is otherwise difficult to verify deterministically. |
| Allocate top and bottom rows first, then give all remaining rows to Stream | This directly implements the requested fixed/scroll/fixed hierarchy. |
| Outside Run, bottom chrome is one command/mode line; inside Run, prepend the Run statusbar | The crossed-out secondary row must not appear globally. |
| Clip physical rows to terminal width and use an explicit compact fallback | Prevents terminal auto-wrap from breaking the row budget. |
| Follow Claude Code's Scroll context: PageUp/PageDown plus wheel line scrolling | Users expect trackpad/mouse scrolling, not only keyboard pagination. |
| Replace per-key `readchar` reads with a persistent raw terminal reader | `readchar` truncates variable-length SGR mouse sequences and leaves bytes behind. |
| Change only input-related termios flags and use CSI next-line movement | Full raw mode disables ONLCR; fullscreen output must not depend on newline translation. |

## Errors Encountered
| Error | Attempt | Resolution |
|-------|---------|------------|
| executing-plans references unavailable superpowers worktree/finishing skills | 1 | Apply its batch/checkpoint discipline in the current user-owned workspace and document the limitation. |
| Existing `test_input` expects Workspace `snapshot/prune-missing` completions that are absent | 1 | Record as a pre-existing command-completion gap; do not conflate it with fullscreen layout behavior. |
| Final test commands were first launched from the repository root where `./venv` does not exist | 1 | Re-ran from `原型/`; all targeted commands passed. |
| Sandbox blocked restoring test-generated tracked bytecode because `.git/index.lock` is read-only | 1 | Used narrowly approved escalation to restore only generated `.pyc` files. |
| Persistent `tty.setraw()` disabled ONLCR and produced staircase rendering | 1 | Changed to input-only termios flags and CSI next-line frame movement. |

## Notes
- Preserve PRD2 Session, Workspace, permission, TDC, and Run semantics.
- Do not revert unrelated user changes.
- Completion requires tests plus PTY-level screen evidence.
