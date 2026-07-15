# Findings & Decisions

## Requirements
- Replace repeated three-layer printing with a single fullscreen terminal frame.
- Keep the top status area fixed and always visible.
- Keep the bottom prompt/input area fixed and always visible.
- Make the middle area consume remaining height and scroll through command/run history.
- Remove the annotated secondary status row outside Run; retain it only inside Run.
- Reflow and fill the terminal whenever its size changes.
- Preserve command behavior while changing presentation architecture.

## Research Findings
- The current prototype uses a modular Python package under `原型/devkit`, with ANSI styling, a `Stream` message model, readchar input, and an application event loop.
- The annotated screen shows the desired hierarchy: persistent two-line topbar, central viewport, and persistent bottom input; the duplicated INSERT/session row is explicitly marked for removal outside Run.
- `DevKitApp.render()` currently clears the terminal and then prints Topbar, a blank line, a message-limited Stream, the three-line statusbar, and the input prompt. It does not compose a frame of exactly terminal height.
- Stream truncation is message-based (`messages[-max_lines:]`), but messages such as plans and expanded Waterfall operations render to multiple terminal rows. The current `max_lines` therefore cannot reserve a stable middle viewport.
- Completion output is printed below the input prompt, so opening completion changes total screen height and can push the fixed regions.
- `_switch_mode()` owns a separate ad hoc redraw path, which duplicates the main render structure.
- The event loop redraws after each key but does not enter the alternate screen buffer, hide/restore the cursor consistently, or explicitly clear every rendered row.
- NORMAL mode already has navigable message selection. It can be connected to a line-level viewport so selecting older messages scrolls them into view.
- Claude Code binds `pageup/pageDown` to page scrolling and `wheelup/wheeldown` to line scrolling in `src/keybindings/defaultBindings.ts`.
- Claude Code explicitly parses SGR mouse wheel (`CSI < button;x;y M`) and X10 mouse wheel sequences in `src/ink/parse-keypress.ts`; wheel buttons 64/65 map to up/down.
- Claude Code enables mouse tracking in alternate-screen mode so wheel events reach its ScrollBox.
- Python `readchar` does define PageUp/PageDown, but its POSIX reader consumes escape sequences using a fixed maximum pattern. An SGR mouse sequence is returned only as an initial fragment, so it cannot support wheel input reliably.
- The previous layout tests called `_scroll_viewport()` directly and therefore did not exercise the real terminal input parser. This allowed the missing wheel path to pass verification.
- The follow-up screenshot shows a deterministic staircase: every row begins where the previous row ended. `tty.setraw()` disabled output newline processing on the shared TTY while `frame_to_ansi()` still joined rows with bare `\n`.

## Technical Decisions
| Decision | Rationale |
|----------|-----------|
| Add a pure fullscreen compositor under `devkit/ui` | Keeps row allocation, clipping, padding, and cursor placement deterministic and testable. |
| Flatten rendered messages to physical terminal rows before slicing | Multi-line OPs and plans must consume their real height. |
| Reserve topbar and input/footer rows before allocating the content viewport | Guarantees fixed regions and exact terminal-height frames. |
| Render the secondary statusbar only when `_in_run_scope()` is true | Matches the annotated requirement; non-Run bottom UI remains a minimal prompt plus compact hint as space allows. |
| Use ANSI home + full-frame overwrite, with alternate-screen lifecycle in real TTY | Prevents repeated shell history output and restores the previous shell screen on exit. |
| Keep completion inside the bottom reserved area | Opening suggestions must shrink only the content viewport, not move fixed chrome outside the screen. |
| Enable SGR mouse reporting during alternate-screen ownership | Matches Claude Code and makes wheel/trackpad events available to the application. |
| Parse complete variable-length escape sequences in one raw-mode session | Prevents SGR sequence fragmentation and repeated termios mode changes. |
| Change only input-related termios local flags | Character-at-a-time input must not mutate `OPOST/ONLCR` output processing. |
| Join screen rows with CSI `E` | CSI next-line moves to column one regardless of newline configuration. |

## Issues Encountered
| Issue | Resolution |
|-------|------------|
| None yet | N/A |

## Resources
- `/Users/amstroy/Downloads/AgentStore/原型/devkit/app.py`
- `/Users/amstroy/Downloads/AgentStore/原型/devkit/ui/stream.py`
- `/Users/amstroy/Downloads/AgentStore/原型/devkit/ui/topbar.py`
- `/Users/amstroy/Downloads/AgentStore/原型/devkit/ui/statusbar.py`
- `/Users/amstroy/Downloads/AgentStore/项目管理/devkit产品交互设计.md`

## Visual/Browser Findings
- The screenshot marks the top two status lines as a fixed region.
- The central output/help area is the only main scrolling region.
- The bottom command prompt is a fixed region.
- A duplicated row containing INSERT/project/session/context hints is crossed out and should exist only as Run-specific UI.
- Horizontal separators span the terminal width, implying the layout must derive width from the live terminal size.
