"""Contract tests for the current non-Run tutorial (chapters 4.1-4.5).

The Run layer is covered by the existing run-scope and workflow tests.  This
module replaces the previous Node/Workflow-era contract with the canonical
Ability -> Node model and the shared command registry.
"""

import contextlib
import io
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from devkit.app import DevKitApp
from devkit.core.project import create_minimal_project
from devkit.core.spec import CommandRegistry
from devkit.core.validation import validate_project
from devkit.core.yamlio import load_yaml
from devkit.input import line_editor as le
from devkit.style import strip_ansi
import devkit.state as state_mod


class DocumentContractTests(unittest.TestCase):
    def setUp(self):
        self.temp_root = Path(tempfile.mkdtemp(prefix="devkit_doc_contract_"))
        self.old_cwd = Path.cwd()
        os.chdir(self.temp_root)
        self.old_state_file = state_mod.STATE_FILE
        state_mod.STATE_FILE = self.temp_root / "state.json"
        create_minimal_project(self.temp_root)
        self.app = DevKitApp()
        self.app.canonical.refresh_scope_state()

    def tearDown(self):
        os.chdir(self.old_cwd)
        state_mod.STATE_FILE = self.old_state_file
        shutil.rmtree(self.temp_root, ignore_errors=True)

    @contextlib.contextmanager
    def quiet(self):
        with contextlib.redirect_stdout(io.StringIO()):
            yield

    def run_cmd(self, command):
        recognized, result = self.app.canonical.dispatch(command)
        self.assertTrue(recognized, command)
        self.app.canonical.emit(result)
        return result

    def output(self):
        return strip_ansi("\n".join(message.text or "" for message in self.app.stream.messages))

    def answer_input(self, value):
        for char in value:
            self.app.canonical.panel_key(char)
        return self.app.canonical.panel_key(le.KEY_ENTER)

    def new_workspace(self, path, name=""):
        self.run_cmd("new")
        self.answer_input(path)
        return self.answer_input(name)

    def new_session(self, name, workspace_index=0):
        self.run_cmd("new")
        self.answer_input(name)
        for _ in range(workspace_index):
            self.app.canonical.panel_key(le.KEY_DOWN)
        return self.app.canonical.panel_key(le.KEY_ENTER)

    # ------------------------------------------------------------------
    def test_startup_uses_current_directory_and_marker(self):
        with self.quiet():
            self.app.show_banner()
        self.assertEqual(Path(self.app.state.project_path).resolve(), self.temp_root.resolve())
        self.assertEqual(self.app.state.current_scope, "project")
        self.assertEqual(self.app.state.current_page, "Project")
        self.assertIsNone(self.app.state.current_session)

    def test_startup_ignores_stale_persisted_project(self):
        self.app.state.current_project = "stale"
        self.app.state.project_path = str(self.temp_root / "elsewhere")
        with self.quiet():
            self.app.show_banner()
        self.assertEqual(Path(self.app.state.project_path).resolve(), self.temp_root.resolve())
        self.assertEqual(self.app.state.current_project, load_yaml(
            self.temp_root / "trismind/config.yaml")["metadata"]["name"])

    def test_canonical_panel_owns_input_and_history(self):
        self.app.command_history = ["old command"]
        self.app.state.command_history[str(self.temp_root.resolve())] = ["old command"]
        self.run_cmd("ability")
        self.assertIsNotNone(self.app.canonical.panel)
        self.assertTrue(self.app._panel_owns_input())
        self.assertEqual(self.app.editor.buffer, "")
        before = len(self.app.stream.messages)
        with self.quiet():
            self.app._handle_pending_picker_key(le.KEY_DOWN)
        self.assertEqual(len(self.app.stream.messages), before)
        footer = strip_ansi("\n".join(self.app._picker_footer_lines(100)))
        self.assertIn("Select ability", footer)
        self.assertNotIn("project ▸", footer)
        with self.quiet():
            self.app._handle_pending_picker_key(le.KEY_ESC)
        self.assertIsNone(self.app.canonical.panel)
        self.assertFalse(self.app._panel_owns_input())

    def test_prompt_labels_use_ability_and_node_ids(self):
        from devkit.commands.canonical import Scope
        from devkit.core.spec import SCOPE_ABILITY, SCOPE_NODE, SCOPE_TOOL

        self.app.canonical.scopes = [Scope(SCOPE_ABILITY, "guide_planning")]
        self.assertEqual(self.app._prompt_label(), "Ability(guide_planning)")
        self.app.canonical.scopes = [Scope(SCOPE_ABILITY, "guide_planning"),
                                     Scope(SCOPE_NODE, "collect_info", "guide_planning")]
        self.assertEqual(self.app._prompt_label(), "Node(collect_info)")
        self.app.canonical.scopes = [Scope(SCOPE_TOOL)]
        self.assertEqual(self.app._prompt_label(), "Tool")

    def test_project_help_matches_registry_and_hides_legacy_commands(self):
        result = self.run_cmd("help")
        text = self.output()
        for name in ("ability", "validate", "build", "submit", "run", "config", "policy"):
            self.assertIn(name, text)
        registry = CommandRegistry()
        project_commands = registry.names_for("project")
        for legacy in ("workflow", "init", "open", "review", "sync"):
            self.assertNotIn(legacy, project_commands)
        self.assertEqual({row[0].split(" ")[0] for row in registry.help_rows("project")},
                         project_commands)

    def test_policy_page_exposes_documented_commands(self):
        self.run_cmd("policy")
        self.run_cmd("help")
        text = self.output()
        for command in ("list", "get <key>", "set <key> <value>", "validate", "exit"):
            self.assertIn(command, text)
        self.assertNotIn("show", text)
        self.assertNotIn("edit", text)
        self.assertEqual(self.app.canonical.prompt_label(), "Policy")

    def test_global_commands_work_on_resource_pages_and_restore_scope(self):
        self.run_cmd("skill")
        self.assertEqual(self.app.canonical.prompt_label(), "Skill")
        self.run_cmd("workspace")
        self.assertEqual(self.app.canonical.prompt_label(), "Workspace")
        self.run_cmd("exit")
        self.assertEqual(self.app.canonical.prompt_label(), "Skill")
        self.run_cmd("session")
        self.assertEqual(self.app.canonical.prompt_label(), "Session")
        self.run_cmd("exit")
        self.assertEqual(self.app.canonical.prompt_label(), "Skill")
        self.run_cmd("logout")
        self.assertFalse(self.app.state.logged_in)

    def test_mcp_can_only_be_entered_from_tool(self):
        result = self.run_cmd("tool mcp")
        self.assertFalse(result.ok)
        self.assertEqual(self.app.canonical.prompt_label(), "project")
        self.run_cmd("tool")
        self.run_cmd("mcp")
        self.assertEqual(self.app.canonical.prompt_label(), "MCP")
        self.run_cmd("exit")
        self.assertEqual(self.app.canonical.prompt_label(), "Tool")

    def test_workspace_exit_returns_to_project(self):
        self.run_cmd("workspace")
        self.run_cmd("exit")
        self.assertEqual(self.app.canonical.prompt_label(), "project")
        self.assertEqual(self.app.state.current_page, "Project")

    def test_list_and_detail_shortcuts_match_documentation(self):
        self.run_cmd("workspace")
        self.new_workspace("workspace/guide", "guide")
        self.run_cmd("list")
        page = self.app.canonical.list_page
        list_text = strip_ansi("\n".join(self.app.canonical.list_page_lines(100)))
        self.assertIn("↑↓ select · Enter details · Type to search · Esc close", list_text)
        self.app.canonical._list_page_key(le.KEY_ENTER)
        self.assertEqual(page.mode, "detail")
        detail_text = strip_ansi("\n".join(self.app.canonical.list_page_lines(100)))
        self.assertIn("Ctrl+R rename · Ctrl+D delete · Esc back", detail_text)

    def test_status_symbols_include_ansi_colors(self):
        from devkit.style import Color, Style

        self.app.canonical._emit_detail("✓ valid")
        self.app.canonical._emit_detail("× invalid")
        raw = "\n".join(message.text or "" for message in self.app.stream.messages)
        self.assertIn(f"{Color.green()}✓ valid{Style.RESET}", raw)
        self.assertIn(f"{Color.red()}× invalid{Style.RESET}", raw)

    def test_session_delete_requires_confirmation_and_escape_keeps_record(self):
        self.run_cmd("workspace")
        self.new_workspace("workspace/ws_a", "ws_a")
        self.run_cmd("exit")
        self.run_cmd("session")
        self.new_session("demo")
        self.run_cmd("list")
        self.app._handle_pending_picker_key(le.KEY_ENTER)
        self.app._handle_pending_picker_key(self.app.canonical.LIST_CTRL_D)
        page = self.app.canonical.list_page
        self.assertEqual(page.mode, "confirm")
        confirm = strip_ansi("\n".join(self.app.canonical.list_page_lines(80)))
        self.assertIn("demo", confirm)
        self.assertIn("● Cancel", confirm)
        self.assertIn("○ Delete", confirm)
        with self.quiet():
            self.app._handle_pending_picker_key(le.KEY_ESC)
        self.assertEqual(page.mode, "list")
        self.assertIn("sess_001", self.app.state.sessions)

    def test_resources_are_project_level_and_never_node_private(self):
        self.run_cmd("skill")
        self.run_cmd("new shared_review")
        self.run_cmd("exit")
        self.run_cmd("tool")
        self.run_cmd("new verify")
        self.run_cmd("exit")
        self.assertTrue((self.temp_root / "skills/shared_review/SKILL.md").is_file())
        self.assertTrue((self.temp_root / "tools/local/verify/tool.py").is_file())
        self.assertFalse((self.temp_root / "abilities/general/nodes/respond/skills").exists())
        self.assertFalse((self.temp_root / "abilities/general/nodes/respond/tools").exists())

    def test_build_blocks_invalid_ability(self):
        ability = self.temp_root / "abilities/general/ability.yaml"
        data = load_yaml(ability)
        data.pop("description", None)
        ability.write_text(__import__("devkit.core.yamlio", fromlist=["dump_yaml"]).dump_yaml(data),
                           encoding="utf-8")
        result = self.run_cmd("build")
        self.assertFalse(result.ok)
        self.assertFalse((self.temp_root / ".trismind/builds").exists())

    def test_submit_uses_local_history_and_default_note(self):
        self.app.state.logged_in = True
        self.app.state.account = "dev@example.com"
        self.app.state.online = True
        result = self.run_cmd("submit")
        self.assertTrue(result.ok, result.details)
        config = load_yaml(self.temp_root / "trismind/config.yaml")
        self.assertNotIn("version", config["metadata"])
        self.assertEqual(result.data["version"], "0.1.1")
        submissions = list((self.temp_root / ".trismind/submissions").glob("*.json"))
        self.assertEqual(len(submissions), 1)
        import json
        record = json.loads(submissions[0].read_text(encoding="utf-8"))
        self.assertEqual(record["note"], "Update")
        self.assertEqual(record["status"], "pending_review")

    def test_cli_prepare_demo_creates_canonical_demo(self):
        from devkit import cli
        target = self.temp_root / "cli-demo"
        result = cli.prepare_demo(target)
        self.assertEqual(result, target.resolve())
        self.assertTrue((target / "trismind/config.yaml").is_file())
        self.assertTrue((target / "abilities/guide_planning/ability.yaml").is_file())
        self.assertTrue((target / "abilities/guide_planning/nodes/collect_info/node.yaml").is_file())
        self.assertTrue((target / "tools/local/weather_query/tool.py").is_file())
        self.assertFalse((target / "nodes").exists())
        self.assertFalse((target / ".trismind").exists())

    def test_minimal_project_validates_after_startup(self):
        report = validate_project(self.app.canonical.layout())
        self.assertTrue(report.ok, [issue.as_line() for issue in report.issues])


if __name__ == "__main__":
    unittest.main()
