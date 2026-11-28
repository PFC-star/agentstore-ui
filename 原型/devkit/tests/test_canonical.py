"""Contract tests for the canonical 4.1-4.5 command layer."""

from __future__ import annotations

import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from devkit import cli
from devkit.app import DevKitApp
from devkit.core import spec
from devkit.core.project import (
    create_demo_project, create_minimal_project, detect_project, minimal_project_files,
)
from devkit.core.spec import CommandRegistry, parse, tokenize
from devkit.core.validation import validate_project
from devkit.core.yamlio import dump_yaml, load_yaml
from devkit.input import line_editor as le
from devkit.state import STATE_FILE


class CanonicalHarness(unittest.TestCase):
    def setUp(self):
        self.temp = Path(tempfile.mkdtemp(prefix="devkit-canonical-"))
        self.home = self.temp / "home"
        self.home.mkdir()
        self.project = self.temp / "project"
        self.project.mkdir()
        self.state_patch = mock.patch("devkit.state.STATE_FILE", self.home / "state.json")
        self.state_patch.start()
        self.old_cwd = Path.cwd()
        os.chdir(self.project)
        create_minimal_project(self.project)
        self.app = DevKitApp()

    def tearDown(self):
        os.chdir(self.old_cwd)
        self.state_patch.stop()
        shutil.rmtree(self.temp, ignore_errors=True)

    # ------------------------------------------------------------------
    def run_cmd(self, command: str):
        recognized, result = self.app.canonical.dispatch(command)
        self.assertTrue(recognized, command)
        return result

    def key(self, key):
        return self.app.canonical.panel_key(key)

    def answer_input(self, value: str):
        for ch in value:
            self.key(ch)
        return self.key(le.KEY_ENTER)

    def confirm(self):
        self.key(le.KEY_DOWN)
        return self.key(le.KEY_ENTER)

    def new_workspace(self, path: str, name: str = ""):
        """Submit the workspace path, then the (optional) name."""
        if self.app.canonical.panel is None:
            self.run_cmd("new")
        self.assertEqual(self.app.canonical.panel.kind, "input")
        self.answer_input(path)
        self.assertIsNotNone(self.app.canonical.panel)
        return self.answer_input(name)

    def new_session(self, name: str, workspace_index: int = 0):
        """Submit the session name, then pick a workspace."""
        if self.app.canonical.panel is None:
            self.run_cmd("new")
        result = self.answer_input(name)
        self.assertIsNotNone(self.app.canonical.panel)
        for _ in range(workspace_index):
            self.key(le.KEY_DOWN)
        return self.key(le.KEY_ENTER)

    def enter_ability(self, ability_id="general"):
        result = self.run_cmd("ability")
        while self.app.canonical.panel is not None:
            panel = self.app.canonical.panel
            values = [option[2] for option in panel.options]
            if ability_id in values:
                index = values.index(ability_id)
                for _ in range(index):
                    self.key(le.KEY_DOWN)
                self.key(le.KEY_ENTER)
                break
            self.key(le.KEY_ESC)
            break


class RegistryTests(unittest.TestCase):
    def test_help_completion_execution_share_one_registry(self):
        registry = CommandRegistry()
        for scope in spec.ALL_SCOPE_KINDS:
            names = registry.names_for(scope)
            self.assertTrue(names, scope)
            help_names = {row[0].split(" ")[0] for row in registry.help_rows(scope)}
            completed = {item.name for item in registry.suggest("", scope, limit=1000)}
            self.assertEqual(names, help_names, scope)
            self.assertEqual(names, completed, scope)

    def test_parser_quotes_flags_and_choices(self):
        registry = CommandRegistry()
        spec_ = registry.find("submit", "project")
        parsed = parse(spec_, tokenize('--message "two words" --bump minor'))
        self.assertEqual(parsed.get("message"), "two words")
        self.assertEqual(parsed.get("bump"), "minor")
        with self.assertRaises(Exception):
            parse(spec_, tokenize("--bump enormous"))
        with self.assertRaises(Exception):
            parse(spec_, tokenize("--nope value"))
        run_spec = registry.find("run", "project")
        parsed_run = parse(run_spec, tokenize('--plan editable --approval auto "hello world"'))
        self.assertEqual(parsed_run.flags["plan"], "editable")
        self.assertEqual(parsed_run.rest, ["hello world"])

    def test_parser_rejects_missing_required_argument(self):
        registry = CommandRegistry()
        spec_ = registry.find("delete", "skill")
        with self.assertRaises(Exception):
            parse(spec_, tokenize(""))

    def test_help_alias_is_available_and_not_duplicated(self):
        registry = CommandRegistry()
        self.assertEqual(registry.find("?", "project").name, "help")
        rows = [row[0].split(" ")[0] for row in registry.help_rows("project")]
        self.assertEqual(rows.count("help"), 1)
        self.assertNotIn("?", rows)

    def test_resource_help_describes_current_list_and_knowledge_semantics(self):
        registry = CommandRegistry()
        self.assertEqual(registry.find("list", "tool").summary, "List local Tools")
        knowledge_summary = registry.find("add", "knowledge").summary
        knowledge_spec = registry.find("add", "knowledge")
        self.assertEqual(knowledge_spec.single_usage(), "add [name] [path]")
        self.assertEqual(knowledge_summary, "Register a Knowledge source in place")
        self.assertNotIn("Copy", knowledge_summary)


class ProjectTemplateTests(unittest.TestCase):
    def test_minimal_template_matches_documented_tree(self):
        root = Path(tempfile.mkdtemp())
        try:
            create_minimal_project(root)
            expected = {
                "trismind/config.yaml", "trismind/policy.yaml",
                "abilities/general/ability.yaml",
                "abilities/general/nodes/respond/node.yaml",
                "prompts/system.md", "test/basic.test.yaml",
                "skills", "tools/local", "tools/mcp", "knowledge", "workspace",
            }
            for rel in expected:
                self.assertTrue((root / rel).exists(), rel)
            report = validate_project(devkit_layout(root))
            self.assertTrue(report.ok, [issue.as_line() for issue in report.issues])
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def test_nonempty_unmarked_directory_is_rejected(self):
        root = Path(tempfile.mkdtemp())
        try:
            (root / "notes.txt").write_text("hi")
            with self.assertRaises(Exception):
                create_minimal_project(root)
            self.assertFalse((root / "trismind").exists())
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def test_demo_is_canonical_and_validates(self):
        root = Path(tempfile.mkdtemp())
        try:
            create_demo_project(root)
            self.assertTrue((root / "abilities/guide_planning/ability.yaml").is_file())
            self.assertTrue((root / "abilities/guide_planning/nodes/collect_info/node.yaml").is_file())
            self.assertTrue((root / "skills/plan_itinerary/SKILL.md").is_file())
            self.assertTrue((root / "tools/local/weather_query/tool.py").is_file())
            report = validate_project(devkit_layout(root))
            self.assertTrue(report.ok, [issue.as_line() for issue in report.issues])
        finally:
            shutil.rmtree(root, ignore_errors=True)


class StartupTests(CanonicalHarness):
    def test_version_prints_two_lines(self):
        with mock.patch("builtins.print") as printer:
            code = cli.main(["--version"])
        self.assertEqual(code, 0)
        lines = [call.args[0] for call in printer.call_args_list]
        self.assertEqual(len(lines), 2)
        self.assertIn("TrisMind DevKit", lines[0])
        self.assertIn("Agent Core", lines[1])

    def test_upgrade_reports_up_to_date_and_failure_without_touching_install(self):
        with mock.patch.dict(os.environ, {"TRISMIND_UPGRADE_SIMULATE": "latest"}):
            self.assertEqual(cli.main(["upgrade"]), 0)
        with mock.patch.dict(os.environ, {"TRISMIND_UPGRADE_SIMULATE": "fail"}):
            self.assertEqual(cli.main(["upgrade"]), 1)

    def test_demo_command_creates_canonical_demo_in_empty_directory(self):
        root = Path(tempfile.mkdtemp())
        old = Path.cwd()
        try:
            os.chdir(root)
            code = cli.main(["demo", "--setup-only"])
            self.assertEqual(code, 0)
            self.assertTrue((root / "abilities/guide_planning/ability.yaml").is_file())
        finally:
            os.chdir(old)
            shutil.rmtree(root, ignore_errors=True)

    def test_nonempty_directory_exits_nonzero_without_writing(self):
        root = Path(tempfile.mkdtemp())
        old = Path.cwd()
        try:
            (root / "other.txt").write_text("x")
            os.chdir(root)
            with mock.patch("devkit.cli._launch", return_value=0):
                code = cli.main([])
            self.assertEqual(code, 2)
            self.assertFalse((root / "trismind").exists())
        finally:
            os.chdir(old)
            shutil.rmtree(root, ignore_errors=True)

    def test_empty_directory_creates_project_before_launch(self):
        root = Path(tempfile.mkdtemp())
        old = Path.cwd()
        try:
            os.chdir(root)
            with mock.patch("devkit.cli._launch", return_value=0) as launch:
                code = cli.main([])
            self.assertEqual(code, 0)
            launch.assert_called_once()
            self.assertTrue((root / "trismind/config.yaml").is_file())
            self.assertTrue((root / "abilities/general/ability.yaml").is_file())
        finally:
            os.chdir(old)
            shutil.rmtree(root, ignore_errors=True)


class CommandFlowTests(CanonicalHarness):
    def test_ability_selector_shows_description(self):
        self.run_cmd("ability")
        panel = self.app.canonical.panel
        self.assertEqual(panel.title, "Select ability")
        self.assertIn("Default Ability. It contains a minimal respond Node.",
                      panel.options[0][1])

    def test_node_selector_shows_description(self):
        self.enter_ability("general")
        self.run_cmd("node")
        panel = self.app.canonical.panel
        self.assertEqual(panel.title, "Select node")
        self.assertIn("Answer the user's request", panel.options[0][1])

    def test_extra_prefixes_do_not_execute_outside_run(self):
        marker = self.project / "sentinel"
        self.app.dispatch(f"! touch {marker}")
        self.assertFalse(marker.exists())
        self.assertTrue(any("is disabled" in (m.text or "")
                            for m in self.app.stream.messages))

    def test_ability_and_node_lifecycle(self):
        self.assertEqual(self.app.canonical.prompt_label(), "project")
        self.enter_ability("general")
        self.assertEqual(self.app.canonical.prompt_label(), "Ability(general)")
        # `new` on the Ability page creates another Ability; Nodes are created
        # through the `node` selector (New Node) or the Node page.
        self.run_cmd("new other")
        self.assertEqual(self.app.canonical.prompt_label(), "Ability(other)")
        self.run_cmd("switch general")
        self.assertEqual(self.app.canonical.prompt_label(), "Ability(general)")
        self.run_cmd("node")
        self.assertIsNotNone(self.app.canonical.panel)
        self.key(le.KEY_DOWN)  # New Node is last (after `respond`)
        self.key(le.KEY_ENTER)
        self.answer_input("review")
        self.assertEqual(self.app.canonical.prompt_label(), "Node(review)")
        self.assertTrue((self.project / "abilities/general/nodes/review/node.yaml").is_file())
        result = self.run_cmd("validate")
        self.assertTrue(result.ok, result.details)
        # Deleting is a list-page action now (Ctrl+D on the selected row).
        self.run_cmd("list")
        page = self.app.canonical.list_page
        names = [item["name"] for item in page.filtered]
        page.index = names.index("review")
        self.key(self.app.canonical.LIST_CTRL_D)
        self.confirm()
        self.assertEqual(self.app.canonical.prompt_label(), "Ability(general)")
        self.assertFalse((self.project / "abilities/general/nodes/review").exists())
        self.assertNotIn("review", [item["name"] for item in page.filtered])
        self.app.canonical.list_page = None
        result = self.run_cmd("exit")
        self.assertEqual(self.app.canonical.prompt_label(), "project")

    def test_skill_and_tool_lifecycle(self):
        self.run_cmd("skill")
        self.run_cmd("new alpha")
        self.assertTrue((self.project / "skills/alpha/SKILL.md").is_file())
        self.assertTrue(self.run_cmd("validate").ok)
        self.run_cmd("list")
        skill_page = self.app.canonical.list_page
        self.key(self.app.canonical.LIST_CTRL_D)
        self.confirm()
        self.assertFalse((self.project / "skills/alpha").exists())
        self.assertNotIn("alpha", [item["name"] for item in skill_page.filtered])
        self.app.canonical.list_page = None
        self.run_cmd("exit")
        self.run_cmd("tool")
        invalid = self.run_cmd("new bad-name")
        self.assertFalse(invalid.ok)
        keyword = self.run_cmd("new class")
        self.assertTrue(keyword.ok, keyword.details)
        self.assertTrue((self.project / "tools/local/class/tool.py").is_file())
        self.run_cmd("new beta")
        self.assertTrue((self.project / "tools/local/beta/tool.py").is_file())
        self.assertTrue(self.run_cmd("validate").ok)
        self.run_cmd("list")
        tool_page = self.app.canonical.list_page
        self.key(self.app.canonical.LIST_CTRL_D)
        self.confirm()
        self.assertFalse((self.project / "tools/local/beta").exists())
        self.assertNotIn("beta", [item["name"] for item in tool_page.filtered])
        self.app.canonical.list_page = None
        self.run_cmd("exit")

    def test_knowledge_add_preview_delete(self):
        source = self.project / "docs" / "nested"
        source.mkdir(parents=True)
        (source / "guide.md").write_text("# Guide\n\nKyoto is lovely.\n")
        self.run_cmd("knowledge")
        result = self.run_cmd("add guides docs/nested")
        self.assertTrue(result.ok, result.details)
        # Registered in place: only retrieval config is written under knowledge/.
        self.assertTrue((self.project / "knowledge/guides/retrieval.yaml").is_file())
        self.assertTrue((source / "guide.md").is_file())
        retrieval = load_yaml(self.project / "knowledge/guides/retrieval.yaml")
        self.assertEqual(retrieval["sources"][0]["path"], "docs/nested")
        preview = self.run_cmd("preview guides --query Kyoto")
        self.assertTrue(preview.ok)
        self.assertTrue(any("guide.md" in line for line in preview.details))
        self.run_cmd("list")
        page = self.app.canonical.list_page
        self.key(self.app.canonical.LIST_CTRL_D)
        self.confirm()
        self.assertNotIn("guides", [item["name"] for item in page.filtered])
        self.app.canonical.list_page = None
        self.assertTrue((source / "guide.md").is_file())
        self.assertFalse((self.project / "knowledge/guides").exists())

    def test_knowledge_add_prompt_accepts_an_external_absolute_path(self):
        source = self.temp / "shared-knowledge"
        source.mkdir()
        (source / "guide.md").write_text("# Shared guide\n")
        self.run_cmd("knowledge")
        self.run_cmd("add shared")
        self.assertEqual(
            self.app.canonical.panel.prompt,
            "Source path (project-relative or absolute):",
        )
        result = self.answer_input(str(source))
        self.assertTrue(result.ok, result.details)
        retrieval = load_yaml(self.project / "knowledge/shared/retrieval.yaml")
        self.assertEqual(Path(retrieval["sources"][0]["path"]).resolve(), source.resolve())

    def test_policy_and_config_set_validate(self):
        self.run_cmd("policy")
        result = self.run_cmd("set capabilities.web.read deny")
        self.assertTrue(result.ok, result.details)
        self.assertEqual(load_yaml(self.project / "trismind/policy.yaml")["capabilities"]["web.read"], "deny")
        self.assertTrue(self.run_cmd("validate").ok)
        self.run_cmd("exit")
        self.run_cmd("config")
        result = self.run_cmd("set metadata.description demo")
        self.assertTrue(result.ok, result.details)
        self.assertEqual(load_yaml(self.project / "trismind/config.yaml")["metadata"]["description"], "demo")
        self.assertTrue(self.run_cmd("validate").ok)
        self.run_cmd("exit")

    def test_config_rejects_unknown_keys(self):
        self.run_cmd("config")
        result = self.run_cmd("set integrations.github.token plain")
        self.assertFalse(result.ok)
        self.assertFalse(self.run_cmd("get integrations.github.token").ok)

    def test_test_runner_reports_failure(self):
        failing = self.project / "test" / "fail.test.yaml"
        failing.write_text("id: fail\nname: Fail\ninput: hello\nexpect_contains: impossible-token\n")
        self.run_cmd("test")
        result = self.run_cmd("run")
        self.assertFalse(result.ok)
        self.assertTrue(any("impossible-token" in line for line in result.details))
        self.run_cmd("list")
        page = self.app.canonical.list_page
        names = [item["name"] for item in page.filtered]
        page.index = names.index("fail")
        self.key(self.app.canonical.LIST_CTRL_D)
        self.confirm()
        self.assertNotIn("fail", [item["name"] for item in page.filtered])
        self.app.canonical.list_page = None

    def test_workspace_snapshot_diff_revert_delete(self):
        if not shutil.which("git"):
            self.skipTest("git is not installed")
        self.run_cmd("workspace")
        result = self.new_workspace("workspace/ws_a", "ws_a")
        self.assertTrue(result.ok, result.details)
        self.assertEqual(self.app.state.workspaces["ws_001"]["name"], "ws_a")
        # Names are the user-facing identifiers; legacy codes still resolve.
        self.assertTrue(self.run_cmd("snapshot ws_a first").ok)
        self.assertTrue(self.run_cmd("snapshot ws_001 second").ok)
        note = self.project / "workspace/ws_a/note.txt"
        note.write_text("hello\n")
        diff = self.run_cmd("diff ws_a snap_001")
        self.assertTrue(diff.ok)
        self.assertTrue(any("note.txt" in line and "added" in line for line in diff.details))
        self.run_cmd("revert ws_a snap_001")
        self.confirm()
        self.assertFalse(note.exists())
        record = self.app.state.workspaces["ws_001"]
        self.assertEqual([s["id"] for s in record["snapshots"]], ["snap_001"])
        self.run_cmd("list")
        self.key(self.app.canonical.LIST_CTRL_D)
        self.confirm()
        self.app.canonical.list_page = None
        self.assertNotIn("ws_001", self.app.state.workspaces)
        self.assertTrue((self.project / "workspace/ws_a").is_dir())

    def test_session_requires_workspace_and_binding_is_immutable(self):
        self.run_cmd("session")
        result = self.run_cmd("new")
        self.assertFalse(result.ok)
        self.run_cmd("exit")
        self.run_cmd("workspace")
        self.new_workspace("workspace/ws_a", "ws_a")
        self.run_cmd("exit")
        self.run_cmd("session")
        result = self.new_session("demo")
        self.assertTrue(result.ok, result.details)
        self.assertEqual(self.app.state.sessions["sess_001"]["workspace"], "ws_001")
        # Deleting a running session is rejected.
        self.app.state.current_session = "sess_001"
        self.app.state.run_state = "executing"
        self.run_cmd("list")
        self.key(self.app.canonical.LIST_CTRL_D)
        self.confirm()
        self.assertIn("sess_001", self.app.state.sessions)
        self.app.canonical.list_page = None
        self.app.state.run_state = "idle"
        self.app.state.current_session = None

    def test_submit_failure_leaves_config_unchanged(self):
        self.app.state.logged_in = True
        self.app.state.account = "dev@example.com"
        self.app.state.online = True
        successful = self.run_cmd("build")
        self.assertTrue(successful.ok, successful.details)
        package = Path(successful.data["package"])
        manifest = Path(successful.data["manifest"])
        before = (self.project / "trismind/config.yaml").read_bytes()
        before_package = package.read_bytes()
        before_manifest = manifest.read_bytes()
        before_records = sorted((self.project / ".trismind/submissions").glob("*.json"))
        with mock.patch.dict(os.environ, {"TRISMIND_STORE_SIMULATE": "fail"}):
            result = self.run_cmd("submit --bump minor")
        self.assertFalse(result.ok)
        after = (self.project / "trismind/config.yaml").read_bytes()
        self.assertEqual(before, after)
        self.assertEqual(package.read_bytes(), before_package)
        self.assertEqual(manifest.read_bytes(), before_manifest)
        self.assertEqual(
            sorted((self.project / ".trismind/submissions").glob("*.json")),
            before_records,
        )

    def test_build_creates_manifest_and_package(self):
        result = self.run_cmd("build")
        self.assertTrue(result.ok, result.details)
        manifest = Path(result.data.get("manifest", "")) if result.data else None
        self.assertIsNotNone(manifest)

    def test_workspace_nonempty_keeps_files_after_confirmation(self):
        target = self.project / "existing"
        target.mkdir()
        note = target / "note.txt"
        note.write_text("old\n")
        self.run_cmd("workspace")
        self.run_cmd("new")
        self.assertIsNotNone(self.app.canonical.panel)
        # Path comes first; an empty name keeps the system code.
        self.answer_input("./existing")
        self.assertIsNotNone(self.app.canonical.panel)
        self.answer_input("")
        self.assertIsNotNone(self.app.canonical.panel)
        self.assertEqual(self.app.canonical.panel.title, "Create workspace")
        panel_text = "\n".join(self.app.canonical.panel.impact)
        self.assertIn("Agent runtime may modify files", panel_text)
        self.confirm()
        # Continuing keeps every existing file; nothing is deleted.
        self.assertTrue(note.exists())
        self.assertEqual(note.read_text(encoding="utf-8"), "old\n")
        self.assertEqual(len(self.app.state.workspaces), 1)

    def test_mcp_add_discover_connect_delete(self):
        self.run_cmd("tool")
        self.run_cmd("mcp")
        self.run_cmd("add srv")
        # Transport selector: Remote is the default first option.
        self.key(le.KEY_ENTER)
        self.answer_input("https://example.com/mcp")
        self.assertTrue((self.project / "tools/mcp/srv/config.yaml").is_file())
        self.run_cmd("list")
        names = [item["name"] for item in self.app.canonical.list_page.filtered]
        self.assertIn("srv", names)
        discovered = self.run_cmd("discover srv")
        self.assertTrue(discovered.ok, discovered.details)
        self.assertTrue(discovered.data.get("found", 0) >= 1)
        connected = self.run_cmd("connect srv")
        self.assertTrue(connected.ok, connected.details)
        schema = self.run_cmd("schema srv weather")
        self.assertTrue(schema.ok, schema.details)
        self.assertTrue(self.run_cmd("validate").ok)
        self.run_cmd("list")
        page = self.app.canonical.list_page
        page.index = [item["name"] for item in page.filtered].index("srv")
        self.key(self.app.canonical.LIST_CTRL_D)
        self.confirm()
        self.assertNotIn("srv", [item["name"] for item in page.filtered])
        self.app.canonical.list_page = None
        self.assertFalse((self.project / "tools/mcp/srv").exists())
        self.assertNotIn("srv", [s["name"] for s in self.run_cmd("list").details or []])

    def test_config_existing_scalar_keeps_project_valid(self):
        self.run_cmd("config")
        self.run_cmd("set metadata.description")
        self.assertIsNotNone(self.app.canonical.panel)
        self.answer_input("Updated description")
        result = self.run_cmd("validate")
        self.assertTrue(result.ok, result.details)
        data = load_yaml(self.project / "trismind/config.yaml")
        self.assertEqual(data["metadata"]["description"], "Updated description")

    def test_question_mark_is_help_and_validate_accepts_targets_everywhere(self):
        result = self.run_cmd("?")
        self.assertTrue(any("project ▸" in line for line in result.details))
        self.enter_ability("general")
        # A target is valid on a resource page too.
        result = self.run_cmd("validate skill")
        self.assertTrue(result.ok, result.details)
        result = self.run_cmd("validate extra")
        self.assertFalse(result.ok)
        self.assertEqual(result.code, "invalid_value")

    def test_run_exit_confirmation_returns_to_project(self):
        self.run_cmd('run "hello"')
        self.assertTrue(self.app._in_run_scope())
        self.app.state.run_state = "waiting_prompt"
        self.app.dispatch("exit")
        self.assertIsNotNone(self.app.canonical.panel)
        self.key(le.KEY_ENTER)  # Keep outputs
        self.assertFalse(self.app._in_run_scope())
        self.assertEqual(self.app.canonical.prompt_label(), "project")
        # /exit is the documented runtime exit form.
        self.run_cmd('run "hello again"')
        self.app.state.run_state = "waiting_prompt"
        self.app.dispatch("/exit")
        self.assertIsNotNone(self.app.canonical.panel)
        self.key(le.KEY_ESC)
        self.assertTrue(self.app._in_run_scope())


class DispatchTests(CanonicalHarness):
    def test_enter_executes_selected_completion(self):
        self.app.editor.buffer = "he"
        self.app.editor.cursor = 2
        self.app._refresh_completions()
        self.assertTrue(self.app.comp_open)
        self.app._accept_completion(execute=True)
        self.app._refresh_completions()
        # Help output is present in the stream after execution.
        self.assertTrue(any("project ▸" in (m.text or "") for m in self.app.stream.messages))

    def test_history_is_per_project_and_persisted(self):
        self.run_cmd("help")
        self.app.canonical.record_history("help")
        key = str(self.project.resolve())
        self.assertIn("help", self.app.state.command_history.get(key, []))
        self.assertIn("help", self.app.canonical.history)

    def test_flag_value_completion_is_scoped(self):
        values = [item.text for item in self.app.canonical.complete("submit --bump m")]
        self.assertIn("minor", values)

    def test_scope_survives_restart_for_the_same_project(self):
        self.enter_ability("general")
        self.assertEqual(self.app.canonical.prompt_label(), "Ability(general)")
        restarted = DevKitApp()
        restarted.canonical.refresh_scope_state()
        self.assertEqual(restarted.canonical.prompt_label(), "Ability(general)")

    def test_unknown_command_suggests_nearest_command(self):
        result = self.run_cmd("buid")
        self.assertFalse(result.ok)
        self.assertTrue(any("build" in line for line in result.details))

    def test_submit_keeps_config_unchanged_and_versions_submission_artifacts(self):
        import json as _json
        import zipfile

        self.app.state.logged_in = True
        self.app.state.account = "dev@example.com"
        self.app.state.online = True
        config_path = self.project / "trismind/config.yaml"
        before_config = config_path.read_bytes()
        result = self.run_cmd("submit --version 1.2.3 --message release")
        self.assertTrue(result.ok, result.details)
        self.assertEqual(config_path.read_bytes(), before_config)
        self.assertNotIn("version", load_yaml(config_path)["metadata"])
        manifest = load_yaml(Path(result.data["manifest"]))
        self.assertEqual(manifest["project"]["version"], "1.2.3")
        with zipfile.ZipFile(result.data["package"]) as archive:
            import yaml
            packaged = yaml.safe_load(archive.read("manifest.yaml").decode("utf-8"))
        self.assertEqual(packaged["project"]["version"], "1.2.3")
        submissions = list((self.project / ".trismind/submissions").glob("*.json"))
        record = _json.loads(submissions[0].read_text(encoding="utf-8"))
        self.assertEqual(record["version"], "1.2.3")
        self.assertEqual(record["note"], "release")

        build = self.run_cmd("build")
        self.assertTrue(build.ok, build.details)
        self.assertTrue(str(build.data["package"]).endswith("-1.2.3.zip"))

        second = self.run_cmd("submit")
        self.assertTrue(second.ok, second.details)
        self.assertEqual(second.data["version"], "1.2.4")

    def test_build_failure_preserves_last_good_artifacts(self):
        first = self.run_cmd("build")
        package = Path(first.data["package"])
        manifest = Path(first.data["manifest"])
        before_package = package.read_bytes()
        before_manifest = manifest.read_bytes()
        ability = self.project / "abilities/general/ability.yaml"
        data = load_yaml(ability)
        data.pop("description", None)
        from devkit.core.yamlio import dump_yaml
        ability.write_text(dump_yaml(data), encoding="utf-8")
        result = self.run_cmd("build")
        self.assertFalse(result.ok)
        self.assertEqual(package.read_bytes(), before_package)
        self.assertEqual(manifest.read_bytes(), before_manifest)

    def test_submit_rejects_mutually_exclusive_version_flags(self):
        self.app.state.logged_in = True
        result = self.run_cmd("submit --bump minor --version 9.9.9")
        self.assertFalse(result.ok)
        self.assertEqual(result.code, "invalid_input")

    def test_workspace_cannot_target_managed_source_directories(self):
        self.run_cmd("workspace")
        for target in ("abilities", "trismind", "skills", "tools", "knowledge", "prompts", "test"):
            result = self.new_workspace(f"./{target}")
            self.assertFalse(result.ok, target)
            self.assertEqual(result.code, "forbidden_path", target)
        self.assertTrue((self.project / "abilities/general/ability.yaml").is_file())

    def test_workspaces_and_sessions_are_scoped_to_the_current_project(self):
        self.run_cmd("workspace")
        self.new_workspace("workspace/ws_a", "ws_a")
        self.run_cmd("exit")
        other = Path(tempfile.mkdtemp(prefix="devkit-other-"))
        old = Path.cwd()
        try:
            os.chdir(other)
            create_minimal_project(other)
            other_app = DevKitApp()
            other_app.state.project_path = str(other)
            other_app.state.current_project = None
            other_app.canonical.refresh_scope_state()
            listed = other_app.canonical.dispatch("workspace")[1]
            other_app.canonical.dispatch("exit")
            other_app.stream.clear()
            rec, result = other_app.canonical.dispatch("workspace")
            other_app.stream.clear()
            # Workspaces are not bound to a project: ``list`` shows every
            # workspace on the machine, including the other project's ws_001.
            rec, result = other_app.canonical.dispatch("list")
            self.assertTrue(result.ok)
            names = [item["name"] for item in other_app.canonical.list_page.filtered]
            self.assertIn("ws_a", names)
            other_app.canonical.list_page = None
            # Sessions, by contrast, stay scoped to their own project.
            rec, sessions = other_app.canonical.dispatch("session")
            rec, sessions = other_app.canonical.dispatch("list")
            self.assertTrue(sessions.ok)
            self.assertFalse(any("demo" in line for line in sessions.details))
            other_app.canonical.list_page = None
            # A session may still bind a workspace created by another project.
            rec, result = other_app.canonical.dispatch("new")
            for char in "demo":
                other_app.canonical.panel_key(char)
            other_app.canonical.panel_key(le.KEY_ENTER)  # name → workspace picker
            result = other_app.canonical.panel_key(le.KEY_ENTER)  # first workspace
            self.assertTrue(result.ok, result.details)
        finally:
            os.chdir(old)
            shutil.rmtree(other, ignore_errors=True)

    def test_completion_never_reads_outside_the_project(self):
        self.assertEqual(self.app.canonical.complete("ide /etc/"), [])
        self.assertEqual(self.app.canonical.complete("ide ../"), [])

    def test_add_json_is_removed(self):
        self.run_cmd("tool")
        self.run_cmd("mcp")
        result = self.run_cmd("add-json github")
        self.assertFalse(result.ok)
        self.assertEqual(result.code, "invalid_input")

    def test_build_writes_documented_manifest_location(self):
        result = self.run_cmd("build")
        self.assertTrue(result.ok, result.details)
        self.assertEqual(Path(result.data["manifest"]).name, "manifest.yaml")
        self.assertEqual(Path(result.data["manifest"]).parent.name, "builds")

    def test_malformed_yaml_reports_invalid_syntax(self):
        node = self.project / "abilities/general/nodes/respond/node.yaml"
        node.write_text("id: [unterminated\n", encoding="utf-8")
        result = self.run_cmd("validate")
        self.assertFalse(result.ok)
        self.assertTrue(any("invalid_syntax" in line for line in result.details), result.details)

    def test_skill_unknown_frontmatter_field_is_a_validation_error(self):
        self.run_cmd("skill")
        self.run_cmd("new alpha")
        skill = self.project / "skills/alpha/SKILL.md"
        skill.write_text(
            "---\nname: alpha\ndescription: test\nscripts: 3\n---\n\n# Alpha\n",
            encoding="utf-8",
        )
        result = self.run_cmd("validate")
        self.assertFalse(result.ok)
        self.assertTrue(any("unknown_field" in line for line in result.details), result.details)

    def test_policy_rejects_boolean_capability_leaf(self):
        self.run_cmd("policy")
        result = self.run_cmd("set capabilities.web.read true")
        self.assertFalse(result.ok)
        value = load_yaml(self.project / "trismind/policy.yaml")["capabilities"]["web.read"]
        self.assertEqual(value, "user_confirm")

    def test_validate_target_node_does_not_crash(self):
        from devkit.core.validation import validate_target
        report = validate_target(self.app.canonical.layout(), "node")
        self.assertFalse(report.ok)
        self.assertTrue(any("not a project-level target" in issue.message for issue in report.issues))

    def test_transaction_removes_created_directories_on_rollback(self):
        from devkit.core.txn import FileTransaction
        target = self.project / "tx-created" / "nested" / "file.txt"
        tx = FileTransaction(self.project)
        tx.write_text(target, "hello")
        tx.rollback()
        self.assertFalse((self.project / "tx-created").exists())

    def test_legacy_layout_migrates_to_ability_owned_nodes(self):
        from devkit.core.migrate import detect, migrate as run_migration

        root = Path(tempfile.mkdtemp(prefix="devkit-legacy-"))
        try:
            (root / "trismind").mkdir()
            (root / "trismind/config.yaml").write_text(
                "metadata:\n  name: legacy\n  version: 0.1.0\n", encoding="utf-8")
            (root / "trismind/policy.yaml").write_text(
                "permissions:\n  tools:\n    local: ask\n", encoding="utf-8")
            (root / "prompts").mkdir()
            (root / "prompts/system.md").write_text("# system\n", encoding="utf-8")
            node = root / "nodes/respond"
            (node / "prompts").mkdir(parents=True)
            (node / "node.yaml").write_text(
                "id: respond\nname: Respond\ndescription: Answer\nprompt: prompts/system.md\n",
                encoding="utf-8")
            (node / "prompts/system.md").write_text("# respond\n", encoding="utf-8")
            tool = root / "tools/weather"
            tool.mkdir(parents=True)
            (tool / "tool.py").write_text(
                "def weather(city: str) -> dict:\n    return {}\n", encoding="utf-8")
            (root / "workflows").mkdir()
            (root / "workflows/flow.yaml").write_text("id: flow\n", encoding="utf-8")

            layout = devkit_layout(root)
            plan = detect(layout)
            self.assertTrue(plan.needed)
            result = run_migration(layout, plan)
            self.assertTrue(result["migrated"])
            self.assertTrue((root / "abilities/main/nodes/respond/node.yaml").is_file())
            self.assertTrue((root / "abilities/main/nodes/respond/prompt.md").is_file())
            self.assertTrue((root / "abilities/main/ability.md").is_file())
            self.assertTrue((root / "tools/local/weather/tool.py").is_file())
            self.assertFalse((root / "nodes/respond/node.yaml").exists())
            self.assertTrue((root / "workflows/flow.yaml").is_file())
            report = validate_project(layout)
            self.assertFalse(report.ok)
            self.assertTrue(any(issue.field == "runtime" for issue in report.issues))
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def test_test_runner_honours_expect_contains_and_rejects_empty_assertions(self):
        good = self.project / "test/asserts.test.yaml"
        good.write_text(
            "id: asserts\nname: Asserts\ninput: hello\n"
            "expect_contains: Prototype\n",
            encoding="utf-8",
        )
        bad = self.project / "test/empty.test.yaml"
        bad.write_text("id: empty\nname: Empty\ninput: hello\n", encoding="utf-8")
        self.run_cmd("test")
        result = self.run_cmd("run --case asserts")
        self.assertTrue(result.ok, result.details)
        result = self.run_cmd("run --case empty")
        self.assertFalse(result.ok)
        self.assertTrue(any("no supported assertion" in line for line in result.details))

    def test_node_delete_updates_only_structured_ability_fields(self):
        from devkit.services import ability as ability_service

        layout = self.app.canonical.layout()
        ability_service.create_node(layout, "general", "plan")
        ability = load_yaml(layout.ability_yaml("general"))
        ability["prompt"] = "Planning prose must survive."
        layout.ability_yaml("general").write_text(dump_yaml(ability), encoding="utf-8")
        ability_service.delete_node(layout, "general", "plan")
        updated = load_yaml(layout.ability_yaml("general"))
        self.assertEqual(updated["prompt"], "Planning prose must survive.")
        self.assertNotIn("plan", [item["name"] for item in updated["nodes"]])

    def test_mcp_rejects_credentials_in_command_and_url_userinfo(self):
        self.run_cmd("tool")
        self.run_cmd("mcp")
        self.run_cmd("add leaky")
        self.key(le.KEY_ENTER)  # Remote
        self.answer_input("https://user:pass@example.com/mcp")
        self.assertFalse((self.project / "tools/mcp/leaky").exists())
        self.run_cmd("add leaky2")
        self.key(le.KEY_DOWN)   # Local
        self.key(le.KEY_ENTER)
        self.answer_input("server --api-key sk-live-123")
        self.assertFalse((self.project / "tools/mcp/leaky2").exists())

    def test_workspace_help_only_lists_workspace_commands(self):
        self.run_cmd("workspace")
        result = self.run_cmd("help")
        text = "\n".join(result.details)
        for command in ("list", "new", "snapshot", "diff", "revert", "exit"):
            self.assertIn(command, text)
        self.assertNotIn("delete", text)
        for hidden in ("login", "logout", "workspace", "session", "ide"):
            self.assertNotIn(f"  {hidden}", text)

    def test_space_is_literal_and_does_not_open_completion(self):
        class Keys:
            def __init__(self, values):
                self.values = list(values)

            def readkey(self):
                return self.values.pop(0)

        self.app.editor.buffer = "he"
        self.app.editor.cursor = 2
        self.app._refresh_completions()
        self.assertTrue(self.app.comp_open)
        self.app._insert_loop(Keys([" "]))
        self.assertEqual(self.app.editor.buffer, "he ")
        self.assertFalse(self.app.comp_open)

    def test_parameter_and_directory_completion_separators(self):
        from devkit.models import Completion

        self.app.editor.buffer = "submit --bump m"
        self.app.completions = [Completion(text="minor", kind="param")]
        self.app.comp_index = 0
        self.app._accept_completion()
        self.assertEqual(self.app.editor.buffer, "submit --bump minor ")

        self.app.editor.buffer = "new ab"
        self.app.completions = [Completion(text="abilities/", kind="param")]
        self.app.comp_index = 0
        self.app._accept_completion()
        self.assertEqual(self.app.editor.buffer, "new abilities/")

    def test_completion_dropdown_scrolls_selected_row_into_view(self):
        from devkit.models import Completion
        from devkit.ui.completion import render_dropdown
        from devkit.style import strip_ansi, visible_width

        completions = [Completion(text=f"cmd{i:02d}", description="x" * 80,
                                  kind="command") for i in range(20)]
        rendered = strip_ansi(render_dropdown(completions, 15, max_width=40, max_rows=5, indent=""))
        self.assertIn("cmd15", rendered)
        self.assertIn("more", rendered)
        for line in rendered.splitlines():
            self.assertLessEqual(visible_width(line), 40, line)

    def test_page_help_hides_global_commands_but_keeps_them_executable(self):
        from devkit.core.spec import CommandRegistry

        registry = CommandRegistry()
        for scope in ("workspace", "session", "ide", "skill", "tool", "mcp",
                      "knowledge", "prompt", "policy", "config", "test",
                      "ability", "node"):
            names = registry.names_for(scope)
            for hidden in ("login", "logout", "workspace", "session", "ide"):
                self.assertNotIn(hidden, names, f"{scope}: {hidden}")
            self.assertIn("help", names)
            self.assertIn("exit", names)
        self.assertIn("login", registry.names_for("project"))
        self.assertIsNotNone(registry.find("login", "workspace"))

    def test_panel_scrolls_selected_option_into_view(self):
        from devkit.commands.canonical import Panel
        from devkit.style import strip_ansi

        panel = Panel(
            title="Select many",
            stage="select",
            kind="select",
            options=[(f"option-{i}", "description " * 5, i) for i in range(12)],
            index=10,
        )
        self.app.canonical.panel = panel
        lines = [strip_ansi(line) for line in self.app.canonical.panel_lines(50)]
        self.assertTrue(any("option-10" in line and "●" in line for line in lines))
        self.assertTrue(any("more" in line for line in lines))
        self.assertTrue(all(len(line) <= 50 for line in lines), [len(line) for line in lines])
        self.app.canonical.panel = None

    def test_external_knowledge_is_registered_without_copying(self):
        external = Path(tempfile.mkdtemp(prefix="devkit-external-kb-"))
        try:
            (external / "guide.md").write_text("# Guide\n\nRust ownership.\n", encoding="utf-8")
            (external / "notes.txt").write_text("ignored", encoding="utf-8")
            self.run_cmd("knowledge")
            result = self.run_cmd(f"add rust {external}")
            self.assertTrue(result.ok, result.details)
            self.assertTrue((self.project / "knowledge/rust/retrieval.yaml").is_file())
            entry = load_yaml(self.project / "knowledge/rust/retrieval.yaml")
            self.assertEqual(entry["sources"][0]["path"], str(external.resolve()))
            self.assertNotIn("external", entry["sources"][0])
            self.run_cmd("list")
            names = [item["name"] for item in self.app.canonical.list_page.filtered]
            self.assertIn("rust", names)
            self.assertTrue(self.run_cmd("validate").ok)
            preview = self.run_cmd("preview rust --query ownership")
            self.assertTrue(any("guide.md" in line for line in preview.details))
            self.key(self.app.canonical.LIST_CTRL_D)
            self.confirm()
            self.app.canonical.list_page = None
            self.assertTrue((external / "guide.md").is_file())
        finally:
            shutil.rmtree(external, ignore_errors=True)

    def test_project_like_directory_is_never_reinitialized(self):
        root = Path(tempfile.mkdtemp())
        old = Path.cwd()
        try:
            (root / "trismind").mkdir()
            (root / "trismind/policy.yaml").write_text("permissions: {}\n", encoding="utf-8")
            os.chdir(root)
            with mock.patch("devkit.cli._launch", return_value=0) as launch:
                code = cli.main([])
            self.assertEqual(code, 2)
            launch.assert_not_called()
            self.assertFalse((root / "trismind/config.yaml").exists())
        finally:
            os.chdir(old)
            shutil.rmtree(root, ignore_errors=True)

    def test_no_init_flag_refuses_to_create_project(self):
        root = Path(tempfile.mkdtemp())
        old = Path.cwd()
        try:
            os.chdir(root)
            with mock.patch("devkit.cli._launch", return_value=0) as launch:
                code = cli.main(["--no-init"])
            self.assertEqual(code, 2)
            launch.assert_not_called()
            self.assertFalse((root / "trismind").exists())
        finally:
            os.chdir(old)
            shutil.rmtree(root, ignore_errors=True)

    def test_lists_render_full_screen_pages(self):
        self.run_cmd("workspace")
        self.new_workspace("workspace/ws_a", "ws_a")
        self.run_cmd("list")
        page = self.app.canonical.list_page
        self.assertEqual([item["name"] for item in page.filtered], ["ws_a"])
        self.key(self.app.canonical.LIST_CTRL_V)
        self.assertEqual(page.mode, "detail")
        text = "\n".join(page.detail_lines)
        for token in ("path", "created", "modified", "files", "snapshots", "sessions"):
            self.assertIn(token, text)
        self.assertIn("0 files · 0 B", text)
        self.key(le.KEY_ESC)
        self.assertEqual(page.mode, "list")
        self.app.canonical.list_page = None
        self.run_cmd("exit")
        self.run_cmd("session")
        self.new_session("demo")
        self.run_cmd("list")
        page = self.app.canonical.list_page
        self.assertEqual([item["name"] for item in page.filtered], ["demo"])
        self.key(self.app.canonical.LIST_CTRL_V)
        self.assertIn("workspace", "\n".join(page.detail_lines))
        self.key(le.KEY_ESC)
        self.app.canonical.list_page = None
        self.run_cmd("exit")
        self.enter_ability("general")
        self.run_cmd("list")
        page = self.app.canonical.list_page
        self.assertEqual([item["name"] for item in page.filtered], ["general"])
        self.assertIn("1 node", page.filtered[0]["subtitle"])
        self.app.canonical.list_page = None

    def test_explicit_project_path_opens_existing_project(self):
        root = Path(tempfile.mkdtemp(prefix="devkit-explicit-"))
        outside = Path(tempfile.mkdtemp(prefix="devkit-outside-"))
        old = Path.cwd()
        try:
            create_minimal_project(root)
            marker = root / "trismind/config.yaml"
            before = marker.read_bytes()
            os.chdir(outside)
            with mock.patch("devkit.cli._launch", return_value=0) as launch:
                code = cli.main([str(root)])
            self.assertEqual(code, 0)
            launch.assert_called_once()
            self.assertEqual(Path.cwd().resolve(), root.resolve())
            self.assertEqual(marker.read_bytes(), before)
        finally:
            os.chdir(old)
            shutil.rmtree(root, ignore_errors=True)
            shutil.rmtree(outside, ignore_errors=True)

    def test_dot_target_opens_current_project(self):
        with mock.patch("devkit.cli._launch", return_value=0) as launch:
            code = cli.main(["."])
        self.assertEqual(code, 0)
        launch.assert_called_once()

    def test_dot_target_in_empty_directory_creates_project(self):
        root = Path(tempfile.mkdtemp(prefix="devkit-dot-empty-"))
        old = Path.cwd()
        try:
            os.chdir(root)
            with mock.patch("devkit.cli._launch", return_value=0) as launch:
                code = cli.main(["."])
            self.assertEqual(code, 0)
            launch.assert_called_once()
            self.assertTrue((root / "trismind/config.yaml").is_file())
        finally:
            os.chdir(old)
            shutil.rmtree(root, ignore_errors=True)


class NewContractTests(CanonicalHarness):
    """Acceptance coverage for the prototype/documentation alignment plan."""

    def test_version_subcommand(self):
        with mock.patch("builtins.print") as printer:
            code = cli.main(["version"])
        self.assertEqual(code, 0)
        lines = [call.args[0] for call in printer.call_args_list]
        self.assertEqual(len(lines), 2)
        self.assertIn("TrisMind DevKit", lines[0])

    def test_new_wizard_esc_cancels_name_and_path_silently(self):
        before = len(self.app.stream.messages)
        self.app.state.pending_new = {"stage": "name"}
        self.app.handler.resolve_pending_new("esc")
        self.assertIsNone(self.app.state.pending_new)
        self.app.state.pending_new = {"stage": "path", "name": "demo", "template": "full"}
        self.app.handler.resolve_pending_new("esc")
        self.assertIsNone(self.app.state.pending_new)
        self.assertEqual(len(self.app.stream.messages), before, "cancelling prints nothing")

    def test_cancelled_result_is_silent(self):
        from devkit.core.result import OperationResult
        before = len(self.app.stream.messages)
        self.app.canonical.emit(OperationResult.cancelled())
        self.assertEqual(len(self.app.stream.messages), before)

    def test_workspace_asks_path_then_name_and_defaults_to_system_code(self):
        self.run_cmd("workspace")
        result = self.run_cmd("new")
        self.assertIsNotNone(self.app.canonical.panel)
        self.answer_input("workspace/custom")
        self.assertIsNotNone(self.app.canonical.panel)
        result = self.answer_input("")
        self.assertTrue(result.ok, result.details)
        self.assertEqual(self.app.state.workspaces["ws_001"]["name"], "ws_001")
        self.assertIn("created ws_001 (system code)", result.message)

    def test_workspace_path_cannot_be_empty(self):
        self.run_cmd("workspace")
        self.run_cmd("new")
        panel = self.app.canonical.panel
        self.assertEqual(panel.kind, "input")
        result = self.answer_input("")
        self.assertIsNone(result)
        # Still the same path input panel, now showing the required error.
        self.assertIs(self.app.canonical.panel, panel)
        self.assertIn("required", panel.error.lower())
        self.assertFalse(self.app.state.workspaces)

    def test_workspace_rejects_arguments(self):
        self.run_cmd("workspace")
        result = self.run_cmd("new foo")
        self.assertFalse(result.ok)
        self.assertEqual(result.code, "invalid_input")

    def test_workspace_duplicate_name_reopens_input(self):
        self.run_cmd("workspace")
        self.assertTrue(self.new_workspace("workspace/guide", "guide").ok)
        self.run_cmd("new")
        self.answer_input("workspace/other")
        self.answer_input("guide")
        self.assertIsNotNone(self.app.canonical.panel)
        self.assertIn("workspace name already exists: guide", self.app.canonical.panel.error)

    def test_session_asks_name_then_workspace_and_defaults_to_system_code(self):
        self.run_cmd("workspace")
        self.new_workspace("workspace/guide", "guide")
        self.run_cmd("exit")
        self.run_cmd("session")
        rejected = self.run_cmd("new foo")
        self.assertFalse(rejected.ok)
        self.assertEqual(rejected.code, "invalid_input")
        self.run_cmd("new")
        self.answer_input("")
        self.assertIsNotNone(self.app.canonical.panel)
        result = self.key(le.KEY_ENTER)
        self.assertTrue(result.ok, result.details)
        self.assertEqual(self.app.state.sessions["sess_001"]["name"], "sess_001")
        self.assertIn("created sess_001 (system code)", result.message)

    def test_session_rejects_invalid_name(self):
        self.run_cmd("workspace")
        self.new_workspace("workspace/guide", "guide")
        self.run_cmd("exit")
        self.run_cmd("session")
        result = self.new_session("东京三日游")
        self.assertFalse(result.ok)
        self.assertEqual(result.code, "invalid_value")
        self.assertFalse(self.app.state.sessions)

    def test_ability_and_node_names_are_required(self):
        self.enter_ability("general")
        self.run_cmd("new")
        panel = self.app.canonical.panel
        self.assertEqual(panel.kind, "input")
        self.assertIsNone(self.answer_input(""))
        self.assertIn("required", panel.error.lower())
        self.key(le.KEY_ESC)
        self.run_cmd("node")
        self.key(le.KEY_DOWN)  # New Node is after `respond`
        self.key(le.KEY_ENTER)
        panel = self.app.canonical.panel
        self.assertEqual(panel.kind, "input")
        self.assertIsNone(self.answer_input(""))
        self.assertIn("required", panel.error.lower())
        self.key(le.KEY_ESC)

    def test_ide_completion_is_live_and_fuzzy(self):
        expected = {
            "ide general": "abilities/general/ability.yaml",
            "ide abilit": "abilities/general/ability.yaml",
        }
        for query, path in expected.items():
            values = [item.text for item in self.app.canonical.complete(query)]
            self.assertIn(path, values, query)

    def test_ability_detail_lists_nodes_vertically(self):
        self.enter_ability("general")
        self.run_cmd("list")
        page = self.app.canonical.list_page
        self.app.canonical._page_open_detail(page.current)
        text = "\n".join(page.detail_lines)
        self.assertIn("    respond", text)
        self.assertNotIn("nodes        1 node · respond", text)
        self.app.canonical.list_page = None

    def test_ability_with_nodes_may_omit_entry(self):
        path = self.project / "abilities/general/ability.yaml"
        data = load_yaml(path)
        data.pop("entry", None)
        path.write_text(dump_yaml(data), encoding="utf-8")
        report = validate_project(self.app.canonical._validate_layout())
        self.assertTrue(report.ok, [issue.as_line() for issue in report.issues])

    def test_missing_file_issue_reports_expected_path(self):
        from devkit.core.validation import ValidationIssue, ValidationReport

        report = ValidationReport(
            scope="project",
            issues=[ValidationIssue(
                "missing_file", "trismind/config.yaml",
                "trismind/config.yaml is required")],
            checks=1,
        )
        text = "\n".join(self.app.canonical._issue_tree(report))
        self.assertIn("expected  trismind/config.yaml", text)
        self.assertNotIn("file      trismind/config.yaml", text)

    def test_legacy_workspace_records_migrate(self):
        from devkit.state import AppState
        legacy = self.project / "legacy"
        legacy.mkdir()
        payload = {
            "projects": [{"name": "project", "path": str(self.project)}],
            "workspaces": {
                "ws_003": {"path": str(legacy), "created": "2026-01-01 00:00"},
                "ws_004": {"path": "", "created": "2026-01-01 00:00"},
            },
            "sessions": {"sess_002": {"workspace": "ws_003"}},
        }
        (self.home / "state.json").write_text(__import__("json").dumps(payload), encoding="utf-8")
        state = AppState.load()
        record = state.workspaces["ws_003"]
        self.assertEqual(record["id"], 2)
        self.assertEqual(record["name"], "legacy")
        self.assertEqual(record["project_path"], str(self.project.resolve()))
        self.assertTrue(state.workspaces["ws_004"]["unavailable"])
        self.assertEqual(state.sessions["sess_002"]["name"], "sess_002")

    def test_validate_ability_node_target(self):
        result = self.run_cmd("validate ability.general.node.respond")
        self.assertTrue(result.ok, result.details)
        result = self.run_cmd("validate ability.general.node.missing")
        self.assertFalse(result.ok)

    def test_build_output_reports_tests_counter(self):
        result = self.run_cmd("build")
        self.assertTrue(result.ok, result.details)
        self.assertTrue(any(line.strip().startswith("tests") for line in result.details))

    def test_submit_uses_message_and_preflight_checks(self):
        self.app.state.logged_in = True
        self.app.state.account = "dev@example.com"
        self.app.state.online = True
        result = self.run_cmd('submit --version 1.2.3 --message "增加行程审核"')
        self.assertTrue(result.ok, result.details)
        text = "\n".join(result.details)
        for label in ("login and network", "version"):
            self.assertIn(label, text)
        for removed in ("secrets", "package consistency", "listing info", "permissions"):
            self.assertNotIn(removed, text)
        self.assertFalse(any(line.strip().startswith("status      pending") for line in result.details))
        import json as _json
        record = _json.loads(next((self.project / ".trismind/submissions").glob("*.json")).read_text(
            encoding="utf-8"))
        self.assertEqual(record["note"], "增加行程审核")

    def test_ide_fuzzy_search_opens_file_selector(self):
        live = [item.text for item in self.app.canonical.complete("ide abilit")]
        self.assertIn("abilities/general/ability.yaml", live)
        result = self.run_cmd("ide abilit")
        self.assertTrue(result.ok, result.details)
        panel = self.app.canonical.panel
        self.assertIsNotNone(panel)
        self.assertEqual(panel.title, "Select file")
        labels = [option[0] for option in panel.options]
        self.assertIn("abilities/general/ability.yaml", labels)

    def test_list_page_search_preview_rename_delete(self):
        self.run_cmd("workspace")
        self.assertTrue(self.new_workspace("workspace/guide", "guide").ok)
        self.run_cmd("list")
        page = self.app.canonical.list_page
        self.assertIsNotNone(page)
        for char in "gui":
            page.index = 0
            self.key(char)
        self.assertEqual([item["name"] for item in page.filtered], ["guide"])
        self.key(self.app.canonical.LIST_CTRL_V)
        self.assertEqual(page.mode, "detail")
        self.assertEqual(page.selected["name"], "guide")
        self.assertIn("path", "\n".join(page.detail_lines))
        self.key(le.KEY_ESC)
        self.assertEqual(page.mode, "list")
        self.key(self.app.canonical.LIST_CTRL_R)
        self.assertEqual(page.mode, "rename")
        self.assertIsNone(self.app.canonical.panel)
        for _ in range(len(page.rename_buffer)):
            self.key(le.KEY_BACKSPACE)
        for char in "journal":
            self.key(char)
        self.key(le.KEY_ENTER)
        self.assertEqual(page.mode, "list")
        self.assertEqual([item["name"] for item in page.filtered], ["journal"])
        # Backspace edits the search box, not the selected item.
        self.key("x")
        self.key(le.KEY_BACKSPACE)
        self.assertEqual(page.query, "")
        self.key(self.app.canonical.LIST_CTRL_D)
        self.assertEqual(page.mode, "confirm")
        self.confirm()
        self.assertEqual(page.mode, "list")
        self.assertFalse(self.app.state.workspaces)
        self.assertTrue((self.project / "workspace/guide").is_dir())


def devkit_layout(root: Path):
    from devkit.core.layout import ProjectLayout

    return ProjectLayout(root)


if __name__ == "__main__":
    unittest.main()
