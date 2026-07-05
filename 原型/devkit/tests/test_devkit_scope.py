"""Headless checks for the devkit global scope.

Run:
  python -m devkit.tests.test_devkit_scope
"""

import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import devkit.state as state_mod

state_mod.STATE_FILE = Path(tempfile.gettempdir()) / "devkit_scope_test_state.json"
if state_mod.STATE_FILE.exists():
    state_mod.STATE_FILE.unlink()

from devkit.app import DevKitApp
from devkit.style import strip_ansi
from devkit.ui.stream import render_plan
from devkit.ui.waterfall import render_op

_fails = []


def check(cond, msg):
    if cond:
        print(f"  ✓ {msg}")
    else:
        print(f"  ✗ FAIL: {msg}")
        _fails.append(msg)


def all_text(app):
    lines = []
    for m in app.stream.messages:
        if m.op:
            lines.append(render_op(m.op))
        elif m.plan:
            lines.append(render_plan(m.plan))
        elif m.text:
            lines.append(m.text)
    return strip_ansi("\n".join(lines))


class FakeReadchar:
    class key:
        UP = "UP"
        DOWN = "DOWN"
        LEFT = "LEFT"
        RIGHT = "RIGHT"
        ENTER = "\r"
        BACKSPACE = "\x7f"
        ESC = "\x1b"
        TAB = "\t"
        CTRL_C = "\x03"
        CTRL_D = "\x04"

    def __init__(self, key):
        self._key = key

    def readkey(self):
        return self._key


def press(app, key):
    app._insert_loop(FakeReadchar(key))


def main():
    print("=" * 60)
    print("devkit scope command checks")
    print("=" * 60)

    root = Path(tempfile.gettempdir()) / "devkit_scope_project"
    other = Path(tempfile.gettempdir()) / "devkit_scope_project_2"
    for path in (root, other):
        if path.exists():
            shutil.rmtree(path)

    app = DevKitApp()
    app.state.current_project = None
    app.state.project_path = None
    app.state.current_scope = "devkit"
    app.state.projects = []
    app.state.save()

    app.dispatch("/help")
    help_text = all_text(app)
    check("TrisMind DevKit Help · devkit scope" in help_text, "/help shows devkit scope")
    check("/version" in help_text, "/version appears in devkit help")
    check("/workspace" in help_text, "/workspace appears in devkit help")
    for forbidden in ("/approve", "/config", "/error", "/reject", "/skip", "/normal", "/retry", "/sync", "/offline", "/theme", "/status", "/quit"):
        check(forbidden not in help_text, f"{forbidden} hidden from devkit help")

    slash_suggestions = [c.text for c in app.registry.suggest("/")]
    check("/version" in slash_suggestions, "/version appears in devkit dropdown")
    check("/workspace" in slash_suggestions, "/workspace appears in devkit dropdown")

    for forbidden in ("/approve", "/config", "/error", "/reject", "/skip", "/normal", "/retry", "/sync", "/offline", "/theme", "/status", "/quit"):
        before = len(app.stream.messages)
        app.dispatch(forbidden)
        delta = strip_ansi("\n".join(m.text or "" for m in app.stream.messages[before:]))
        check(("✗" in delta or "Unknown command" in delta) and "Switched to NORMAL mode" not in delta, f"{forbidden} is not executable in devkit scope")

    app.dispatch("/login --token abc")
    check("Usage: /login" in all_text(app), "/login rejects mode arguments")
    app.dispatch("/login")
    check(app.state.logged_in and app.state.account == "alice@example.com", "/login succeeds with one flow")

    app.dispatch("/version")
    version_text = all_text(app)
    check("DevKit v" in version_text and "Agent Core v" in version_text, "/version shows both versions")
    app.dispatch("/upgrade devkit")
    check("target:  DevKit" in all_text(app), "/upgrade devkit works")
    app.dispatch("/upgrade agent-core")
    check("target:  Agent Core" in all_text(app), "/upgrade agent-core works")

    app.dispatch("/workspace list")
    check("Workspaces" in all_text(app), "/workspace list works in devkit scope")
    app.dispatch("/workspace init versioned")
    devkit_ws = app.state.current_workspace
    check(devkit_ws in app.state.workspaces, "/workspace init works in devkit scope")
    app.dispatch("/workspace snapshot devkit checkpoint")
    check("workspace.snapshot" in all_text(app), "/workspace snapshot works in devkit scope")
    app.dispatch(f"/workspace diff {devkit_ws}")
    check("workspace.diff" in all_text(app), "/workspace diff works in devkit scope")

    app.dispatch("/new market-research-agent")
    check("new.arg.unexpected" in all_text(app), "/new rejects arguments")

    root.mkdir(parents=True)
    (root / "existing.txt").write_text("keep", encoding="utf-8")
    app.dispatch("/new")
    app.dispatch("market-research-agent-demo")
    press(app, "\r")
    app.dispatch(str(root))
    check("new.path.not_empty" in all_text(app), "/new warns on non-empty path")
    app.dispatch("n")
    check("Enter another empty project path" in all_text(app), "/new n asks for another path")
    app.dispatch(str(other))
    check((other / "metadata.yaml").exists(), "/new writes project files")
    check(app.state.current_project is None, "/new does not auto-open project")
    app.dispatch("n")
    check(app.state.current_project is None and app.state.current_scope == "devkit", "/new open n stays in devkit")
    app.dispatch(f"/open {other}")
    check(app.state.current_project == "market-research-agent-demo", "/open path opens project")
    app.dispatch("/workspace list")
    check("Workspaces" in all_text(app), "/workspace list works in project scope")
    app.dispatch("/workspace init versioned")
    check(app.state.current_workspace in app.state.workspaces, "/workspace init works in project scope")
    project_ws = app.state.current_workspace
    app.dispatch("/workspace")
    check(app._prompt_label() == "Workspace", "/workspace opens Workspace page")
    app.dispatch("list")
    check("Workspaces" in all_text(app), "Workspace page list works")
    app.dispatch(f"show {project_ws}")
    check("snapshots" in all_text(app), "Workspace show includes snapshots section")
    app.dispatch("mode direct")
    check(app.state.workspaces[project_ws]["mode"] == "direct", "Workspace page mode direct works")
    app.dispatch("snapshot")
    check("workspace.snapshot.unsupported" in all_text(app), "Workspace snapshot rejects direct mode")
    app.dispatch("mode")
    check("Mode picker" in all_text(app), "Workspace mode uses picker display")
    press(app, "j")
    press(app, "\r")
    check(app.state.workspaces[project_ws]["mode"] == "readonly", "Workspace mode picker j/enter selects readonly")
    app.dispatch("mode")
    press(app, "k")
    press(app, "\r")
    check(app.state.workspaces[project_ws]["mode"] == "direct", "Workspace page mode picker works")
    app.dispatch("mode invalid")
    check("workspace mode must be versioned/direct/readonly" in all_text(app), "Workspace mode invalid value fails")
    press(app, "\x1b")
    app.dispatch("edit")
    check("Unknown workspace subcommand: edit" in all_text(app), "Workspace edit is not a workspace command")
    app.dispatch("init")
    press(app, "\r")
    app.dispatch("workspace/custom_ws")
    wizard_ws = app.state.current_workspace
    check(app.state.workspaces[wizard_ws]["path"] == "workspace/custom_ws", "Workspace page init wizard accepts path")
    nonempty_ws = other / "nonempty-workspace"
    nonempty_ws.mkdir(parents=True)
    (nonempty_ws / "note.txt").write_text("exists", encoding="utf-8")
    app.dispatch("init")
    press(app, "\r")
    app.dispatch(str(nonempty_ws))
    check("workspace.path.not_empty" in all_text(app), "Workspace init warns on non-empty path")
    app.dispatch("n")
    check("Enter another workspace path" in all_text(app), "Workspace init n asks for another path")
    app.dispatch("workspace/empty_ws")
    empty_ws = app.state.current_workspace
    check(app.state.workspaces[empty_ws]["path"] == "workspace/empty_ws", "Workspace init after non-empty n accepts new path")
    app.dispatch(f"init versioned --path {nonempty_ws}")
    check("workspace.path.not_empty" in all_text(app), "Workspace direct init warns on non-empty path")
    app.dispatch("y")
    accepted_ws = app.state.current_workspace
    check(app.state.workspaces[accepted_ws]["path"] == str(nonempty_ws), "Workspace init y accepts non-empty path")
    app.dispatch("switch")
    check("Workspace picker" in all_text(app), "Workspace page switch without id shows picker")
    press(app, "j")
    press(app, "k")
    press(app, "\r")
    check(app.state.current_workspace == accepted_ws, "Workspace switch picker j/k/enter works")
    app.dispatch("switch")
    app.dispatch(f"switch {project_ws}")
    check(app.state.current_workspace == project_ws, "Workspace page switch id works")
    app.dispatch("mode versioned")
    app.dispatch("snapshot before-run")
    snap_id = app.state.workspaces[project_ws].get("current_snapshot")
    app.dispatch(f"show {project_ws}")
    check("before-run" in all_text(app), "Workspace show lists snapshot messages")
    check("current_snapshot" in all_text(app), "Workspace show includes current snapshot")
    check(snap_id and app._prompt_label() == f"Workspace({snap_id})", "Workspace prompt shows current version")
    app.dispatch(f"revert {snap_id}")
    check("workspace.reverted" in all_text(app), "Workspace revert snapshot id uses current workspace")
    app.dispatch("revert")
    check("snapshot.picker" in all_text(app), "Workspace revert without args opens picker")
    press(app, "\x1b")
    app.dispatch(f"delete {project_ws}")
    check("Cannot delete active workspace" in all_text(app), "Workspace delete active workspace fails")
    app.dispatch(f"delete {wizard_ws}")
    check("workspace.delete.confirm" in all_text(app), "Workspace delete asks for confirmation")
    app.dispatch("n")
    check(wizard_ws in app.state.workspaces, "Workspace delete n keeps record")
    app.dispatch(f"delete {wizard_ws}")
    app.dispatch("y")
    check(wizard_ws not in app.state.workspaces, "Workspace delete y removes record")
    app.dispatch("back")
    check(app._prompt_label() == "market-research-agent-demo", "Workspace back returns to project scope")

    app.dispatch("/close")
    close_text = all_text(app)
    check("Session saved. Use /resume" not in close_text, "/close does not suggest /resume")
    check(app.state.current_project is None, "/close returns to devkit")

    app.dispatch("/delete project market-research-agent-demo")
    delete_text = all_text(app)
    check("action   remove-recent" in delete_text and "files    not deleted" in delete_text, "/delete project confirms remove-recent")
    app.dispatch("n")
    check(app.state.get_project("market-research-agent-demo") is not None, "/delete n keeps project")
    app.dispatch("/delete project market-research-agent-demo")
    app.dispatch("y")
    check(app.state.get_project("market-research-agent-demo") is None, "/delete y removes recent project")
    app.dispatch("/delete project missing-project")
    check("delete.project.not_found" in all_text(app), "/delete missing project reports not_found")

    if _fails:
        print("\nFAILURES:")
        for f in _fails:
            print(" -", f)
        raise SystemExit(1)
    print("\nAll devkit scope checks passed.")


if __name__ == "__main__":
    main()
