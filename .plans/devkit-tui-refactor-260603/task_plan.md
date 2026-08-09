# DevKit TUI Deep Refactor — Task Plan
Date: 2026-06-03  Goal: Claude Code quality TUI

## Core Problem Statement
DevKit feels like "printed text", not a real TUI product. Root causes:
1. `render()` rewrites entire screen every frame — no partial updates
2. Waterfall alignment inconsistent (timestamps, labels don't column-align)  
3. Phase headers visually weak — cyan bold text only, no visual weight
4. NORMAL cursor barely visible (small BG_GREEN ▶ gutter only)
5. `/run` has no interactive session/workspace picker — jumps straight to execution
6. Line editor missing Ctrl+W, Ctrl+L, path-completion in parameters
7. Error OP inline hints get lost in stream noise
8. Completion dropdown doesn't show file metadata (size, time)
9. Command scope enforcement incomplete at dispatch level
10. op_builders examples thin — sections don't feel like real agent data

## Phases

### Phase A: Rendering Engine Upgrade [priority: CRITICAL]
- [x] Terminal-width-adaptive layout (os.get_terminal_size())
- [x] NORMAL cursor: full-line highlight with inverted colors
- [x] Phase headers: ─── bordered separator, not just bold text
- [x] Error OP: red left-border character (│ in red)
- [x] Warning OP: yellow left-border
- [x] Waterfall column alignment: timestamp/symbol/label at fixed columns
- [x] Phase spacing: blank line before each Phase header

### Phase B: Input Experience Upgrade [priority: HIGH]
- [x] Ctrl+W — delete previous word
- [x] Ctrl+L — clear screen and redraw
- [x] Path completion for /edit, /open, /export parameters (after space)
- [x] File completion shows size + modification time in dropdown
- [x] History navigation: ↑↓ already done, verify works cleanly

### Phase C: Session/Workspace Interactive Selector [priority: HIGH]
- [x] /run with no args → show session picker (j/k + Enter)
- [x] Session picker: default=last used, shows ctx%, last prompt, time ago
- [x] Workspace picker: default=last used, append/write toggle with Tab
- [x] /run --new → skip picker, create fresh session+workspace

### Phase D: Richer Waterfall Data [priority: MEDIUM]
- [x] op_builders: more realistic section data
- [x] run_end: detailed artifact list with sizes/paths
- [x] Error OP: structured diagnostic with actionable fix hints
- [x] knowledge_retrieval: realistic document scoring data

### Phase E: Command Scope Polish [priority: MEDIUM]
- [x] dispatch: scope error messages tell user what layer they're in
- [x] Completion dropdown: run-disabled commands show strikethrough + "run in progress"
- [x] /close command feedback

### Phase F: Tests + Git [priority: REQUIRED]
- [x] All 6 test suites pass
- [x] git commit + push

## Success Criteria
- `./venv/bin/python devkit_v04.py` feels alive, not printed
- NORMAL mode: clear cursor, snappy expand/collapse
- /run: session/workspace picker shows up with defaults
- Waterfall: columns align, error OPs have visual weight
- Error/warning OPs visually distinct from success OPs
