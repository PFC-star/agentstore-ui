"""Runtime tests for the workspace, session and IDE service modules.

The tests use real temporary directories and a real Git binary.  Git-backed
tests are skipped when Git is not installed; everything else is pure stdlib.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from devkit.core.layout import ProjectLayout
from devkit.core.result import CommandError, ErrorCode
from devkit.services import ide as ide_service
from devkit.services import session as session_service
from devkit.services import workspace as workspace_service

GIT = shutil.which("git")


class ServiceTestBase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="devkit_services_")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.root = self.tmp / "project"
        (self.root / "trismind").mkdir(parents=True)
        (self.root / "trismind" / "config.yaml").write_text("name: demo\n", encoding="utf-8")
        self.layout = ProjectLayout(self.root)
        self.workspaces: dict[str, dict] = {}
        self.sessions: dict[str, dict] = {}
        self.save_calls = 0

    def save(self) -> None:
        self.save_calls += 1

    def make_workspace(self, path: str | None = None) -> tuple[str, Path]:
        result = workspace_service.create_workspace(
            self.layout, self.workspaces, self.save, path=path
        )
        ws_id = result["id"]
        return ws_id, self.root / result["path"]

    def git(self, path: Path, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["git", "-C", str(path), *args], capture_output=True, text=True
        )


@unittest.skipUnless(GIT, "git is required")
class WorkspaceServiceTests(ServiceTestBase):
    def test_create_default_workspace_has_no_snapshot(self):
        result = workspace_service.create_workspace(
            self.layout, self.workspaces, self.save
        )

        self.assertEqual(result["id"], "ws_001")
        self.assertEqual(result["path"], "workspace/ws_001")
        self.assertEqual(result["snapshots"], [])
        self.assertEqual(self.save_calls, 1)

        path = self.layout.root / "workspace" / "ws_001"
        self.assertTrue((path / ".git").is_dir())
        # git init is performed, but no commit is created.
        self.assertNotEqual(self.git(path, "rev-parse", "--verify", "HEAD").returncode, 0)

        listed = workspace_service.list_workspaces(
            self.layout, self.workspaces, self.sessions
        )
        self.assertEqual(len(listed), 1)
        item = listed[0]
        self.assertEqual(item["id"], "ws_001")
        self.assertEqual(item["path"], str((self.layout.root / "workspace" / "ws_001").resolve()))
        self.assertEqual(item["file_count"], 0)
        self.assertEqual(item["size_bytes"], 0)
        self.assertEqual(item["snapshots"], [])
        self.assertEqual(item["sessions"], [])
        self.assertEqual(self.save_calls, 1, "listing must be read-only")

    def test_create_rejects_project_root_ancestor_and_duplicates(self):
        with self.assertRaises(CommandError) as raised:
            workspace_service.create_workspace(
                self.layout, self.workspaces, self.save, path=str(self.layout.root)
            )
        self.assertEqual(raised.exception.code, ErrorCode.FORBIDDEN_PATH)

        with self.assertRaises(CommandError) as raised:
            workspace_service.create_workspace(
                self.layout, self.workspaces, self.save, path=str(self.tmp)
            )
        self.assertEqual(raised.exception.code, ErrorCode.FORBIDDEN_PATH)

        workspace_service.create_workspace(
            self.layout, self.workspaces, self.save, path="custom/ws"
        )
        with self.assertRaises(CommandError) as raised:
            workspace_service.create_workspace(
                self.layout, self.workspaces, self.save, path="custom/ws"
            )
        self.assertEqual(raised.exception.code, ErrorCode.ALREADY_EXISTS)
        self.assertEqual(self.save_calls, 1)

        # Directories outside the project are explicitly allowed.
        outside = self.tmp / "outside-ws"
        created = workspace_service.create_workspace(
            self.layout, self.workspaces, self.save, path=str(outside),
            name="outside_ws",
        )
        self.assertEqual(created["path"], str(outside))
        self.assertTrue((outside / ".git").is_dir())
        self.assertEqual(self.save_calls, 2)

    def test_nonempty_requires_confirmation_then_keeps_files(self):
        target = self.layout.root / "existing"
        target.mkdir()
        (target / "a.txt").write_text("a", encoding="utf-8")
        (target / "b.txt").write_text("bb", encoding="utf-8")

        with self.assertRaises(CommandError) as raised:
            workspace_service.create_workspace(
                self.layout, self.workspaces, self.save, path="existing"
            )
        error = raised.exception
        self.assertEqual(error.code, ErrorCode.CONFIRM_REQUIRED)
        self.assertEqual(error.data["file_count"], 2)
        self.assertEqual(error.data["size_bytes"], 3)
        self.assertIn("existing", error.data["path"])
        self.assertTrue((target / "a.txt").exists())
        self.assertEqual(self.save_calls, 0)

        result = workspace_service.create_workspace(
            self.layout, self.workspaces, self.save, path="existing", confirm=True
        )
        self.assertEqual(result["snapshots"], [])
        self.assertTrue((target / "a.txt").exists())
        self.assertTrue((target / "b.txt").exists())
        self.assertEqual((target / "b.txt").read_text(encoding="utf-8"), "bb")
        self.assertTrue((target / ".git").is_dir())
        self.assertEqual(self.save_calls, 1)

    def test_confirmed_nonempty_creation_keeps_directory_when_preparation_fails(self):
        target = self.layout.root / "rollback"
        target.mkdir()
        (target / "keep.txt").write_text("precious", encoding="utf-8")

        with mock.patch(
            "devkit.services.workspace._init_git", side_effect=RuntimeError("boom")
        ):
            with self.assertRaises(RuntimeError):
                workspace_service.create_workspace(
                    self.layout, self.workspaces, self.save,
                    path="rollback", confirm=True,
                )

        self.assertEqual((target / "keep.txt").read_text(encoding="utf-8"), "precious")
        self.assertEqual(self.workspaces, {})
        self.assertEqual(self.save_calls, 0)

    def test_create_rejects_unwritable_location(self):
        readonly = self.tmp / "readonly"
        readonly.mkdir()
        os.chmod(readonly, 0o555)
        self.addCleanup(os.chmod, readonly, 0o755)

        with self.assertRaises(CommandError) as raised:
            workspace_service.create_workspace(
                self.layout, self.workspaces, self.save,
                path=str(readonly / "ws"),
            )
        self.assertEqual(raised.exception.code, ErrorCode.IO_ERROR)
        self.assertEqual(self.save_calls, 0)

    def test_snapshot_ids_and_all_diff_forms(self):
        ws_id, path = self.make_workspace()
        (path / "a.txt").write_text("l1\nl2\n", encoding="utf-8")

        first = workspace_service.snapshot(
            self.layout, self.workspaces, self.save, ws_id, "first"
        )
        self.assertEqual(first["id"], "snap_001")
        self.assertEqual(first["workspace"], ws_id)
        self.assertEqual(first["message"], "first")

        (path / "a.txt").write_text("l1\nl2\nl3\n", encoding="utf-8")
        (path / "b.txt").write_text("new\n", encoding="utf-8")
        second = workspace_service.snapshot(
            self.layout, self.workspaces, self.save, ws_id, "second"
        )
        self.assertEqual(second["id"], "snap_002")

        self.assertEqual(
            workspace_service.diff(self.layout, self.workspaces, ws_id),
            {"needs": "two snapshots"},
        )

        # One snapshot: compare against the working tree.  Untracked files are
        # part of "current content" and must be reported as added.
        (path / "b.txt").unlink()
        (path / "untracked.txt").write_text("nope\n", encoding="utf-8")
        one = workspace_service.diff(self.layout, self.workspaces, ws_id, "snap_001")
        self.assertEqual(one["base"], "snap_001")
        self.assertEqual(one["target"], "current")
        by_path = {item["path"]: item for item in one["files"]}
        self.assertEqual(set(by_path), {"a.txt", "untracked.txt"})
        self.assertEqual(by_path["a.txt"]["status"], "M")
        self.assertEqual(by_path["a.txt"]["added_lines"], 1)
        self.assertEqual(by_path["untracked.txt"]["status"], "A")

        # Two snapshots: modified + added.
        two = workspace_service.diff(
            self.layout, self.workspaces, ws_id, "snap_001", "snap_002"
        )
        self.assertEqual((two["base"], two["target"]), ("snap_001", "snap_002"))
        by_path = {item["path"]: item for item in two["files"]}
        self.assertEqual(by_path["a.txt"]["status"], "M")
        self.assertEqual(by_path["a.txt"]["added_lines"], 1)
        self.assertEqual(by_path["b.txt"]["status"], "A")
        self.assertEqual(by_path["b.txt"]["added_lines"], 1)

        # Snapshot vs. current: deletion is reported and untracked files are
        # part of the on-disk current content.
        current = workspace_service.diff(self.layout, self.workspaces, ws_id, "snap_002")
        by_path = {item["path"]: item for item in current["files"]}
        self.assertEqual(by_path["b.txt"]["status"], "D")
        self.assertEqual(by_path["b.txt"]["deleted_lines"], 1)
        self.assertEqual(by_path["untracked.txt"]["status"], "A")

        with self.assertRaises(CommandError) as raised:
            workspace_service.diff(self.layout, self.workspaces, ws_id, "snap_999")
        self.assertEqual(raised.exception.code, ErrorCode.NOT_FOUND)

    def test_revert_truncates_and_cleans_untracked(self):
        ws_id, path = self.make_workspace()
        (path / "a.txt").write_text("v1\n", encoding="utf-8")
        workspace_service.snapshot(
            self.layout, self.workspaces, self.save, ws_id, "v1"
        )
        (path / "a.txt").write_text("v2\n", encoding="utf-8")
        workspace_service.snapshot(
            self.layout, self.workspaces, self.save, ws_id, "v2"
        )
        (path / "a.txt").write_text("dirty\n", encoding="utf-8")
        (path / "untracked.txt").write_text("junk\n", encoding="utf-8")

        session = session_service.create_session(
            self.layout, self.sessions, self.workspaces, self.save,
            name="keep_me", workspace=ws_id,
        )
        saves_before = self.save_calls

        impact = workspace_service.impact_revert(
            self.layout, self.workspaces, ws_id, "snap_001"
        )
        self.assertEqual(impact["removed_snapshot_ids"], ["snap_002"])
        self.assertGreaterEqual(impact["dirty_files"], 2)
        self.assertEqual(self.save_calls, saves_before, "impact must be read-only")

        result = workspace_service.revert(
            self.layout, self.workspaces, self.save, ws_id, "snap_001"
        )
        self.assertEqual(result["removed_snapshot_ids"], ["snap_002"])
        self.assertEqual((path / "a.txt").read_text(encoding="utf-8"), "v1\n")
        self.assertFalse((path / "untracked.txt").exists())
        self.assertEqual(
            [snap["id"] for snap in self.workspaces[ws_id]["snapshots"]],
            ["snap_001"],
        )
        self.assertIn(session["id"], self.sessions, "revert preserves sessions")
        self.assertEqual(self.save_calls, saves_before + 1)
        self.assertEqual(self.git(path, "status", "--porcelain").stdout.strip(), "")

    def test_delete_cascades_records_but_keeps_files(self):
        ws_id, path = self.make_workspace()
        (path / "keep.txt").write_text("stay", encoding="utf-8")
        other_id, other_path = self.make_workspace("other_ws")

        first = session_service.create_session(
            self.layout, self.sessions, self.workspaces, self.save,
            name="one", workspace=ws_id,
        )
        second = session_service.create_session(
            self.layout, self.sessions, self.workspaces, self.save,
            name="two", workspace=ws_id,
        )
        unrelated = session_service.create_session(
            self.layout, self.sessions, self.workspaces, self.save,
            name="other", workspace=other_id,
        )

        impact = workspace_service.impact_delete(
            self.layout, self.workspaces, self.sessions, ws_id
        )
        self.assertEqual(impact["sessions"], [first["id"], second["id"]])
        self.assertEqual(
            [item["id"] for item in impact["session_details"]],
            [first["id"], second["id"]],
        )
        self.assertTrue(impact["files_kept"])

        saves_before = self.save_calls
        result = workspace_service.delete_workspace(
            self.layout, self.workspaces, self.sessions, self.save, ws_id
        )
        self.assertEqual(result["workspace"], ws_id)
        self.assertEqual(self.save_calls, saves_before + 1, "delete saves exactly once")
        self.assertNotIn(ws_id, self.workspaces)
        self.assertNotIn(first["id"], self.sessions)
        self.assertNotIn(second["id"], self.sessions)
        self.assertIn(unrelated["id"], self.sessions)
        self.assertTrue(path.is_dir(), "workspace files are never deleted")
        self.assertEqual((path / "keep.txt").read_text(encoding="utf-8"), "stay")
        self.assertTrue(other_path.is_dir())


@unittest.skipUnless(GIT, "git is required")
class SessionServiceTests(ServiceTestBase):
    def test_create_requires_an_existing_workspace(self):
        with self.assertRaises(CommandError) as raised:
            session_service.create_session(
                self.layout, self.sessions, self.workspaces, self.save
            )
        self.assertEqual(raised.exception.code, ErrorCode.PRECONDITION)
        self.assertIn("workspace → new", raised.exception.remediation)
        self.assertEqual(self.sessions, {})
        self.assertEqual(self.save_calls, 0)

    def test_create_defaults_listing_and_immutable_binding(self):
        ws_id, _ = self.make_workspace()
        first = session_service.create_session(
            self.layout, self.sessions, self.workspaces, self.save
        )
        self.assertEqual(first["id"], "sess_001")
        self.assertEqual(first["name"], "sess_001")
        self.assertEqual(first["workspace"], ws_id)
        self.assertEqual(first["status"], "idle")
        self.assertEqual(first["last_input"], "")
        self.assertTrue(first["modified"])

        with self.assertRaises(CommandError) as raised:
            session_service.create_session(
                self.layout, self.sessions, self.workspaces, self.save,
                name=first["name"], workspace=ws_id,
            )
        self.assertEqual(raised.exception.code, ErrorCode.DUPLICATE_NAME)
        second = session_service.create_session(
            self.layout, self.sessions, self.workspaces, self.save,
            name="second", workspace=ws_id,
        )
        self.assertEqual(second["id"], "sess_002")
        self.assertEqual(second["name"], "second")

        other_id, _ = self.make_workspace("second_ws")
        touched = session_service.touch_session(
            self.sessions, self.save, first["id"], "hello workspace"
        )
        self.assertEqual(touched["last_input"], "hello workspace")
        self.assertEqual(self.sessions[first["id"]]["workspace"], ws_id)
        self.assertNotEqual(self.sessions[first["id"]]["workspace"], other_id)

        listed = session_service.list_sessions(self.sessions)
        self.assertEqual([item["id"] for item in listed], ["sess_001", "sess_002"])
        self.assertEqual(
            set(listed[0]),
            {"id", "number", "name", "workspace", "workspace_name",
             "last_input", "modified", "status"},
        )

    def test_delete_rejects_running_session(self):
        ws_id, _ = self.make_workspace()
        created = session_service.create_session(
            self.layout, self.sessions, self.workspaces, self.save,
            workspace=ws_id,
        )
        sid = created["id"]

        with self.assertRaises(CommandError) as raised:
            session_service.delete_session(
                self.sessions, self.save, sid, running_session=sid
            )
        self.assertEqual(raised.exception.code, ErrorCode.RUNNING)

        self.sessions[sid]["status"] = "running"
        with self.assertRaises(CommandError) as raised:
            session_service.delete_session(self.sessions, self.save, sid)
        self.assertEqual(raised.exception.code, ErrorCode.RUNNING)
        self.assertIn(sid, self.sessions)

        self.sessions[sid]["status"] = "idle"
        result = session_service.delete_session(self.sessions, self.save, sid)
        self.assertTrue(result["deleted"])
        self.assertEqual(result["workspace"], ws_id)
        self.assertNotIn(sid, self.sessions)
        self.assertIn(ws_id, self.workspaces, "the workspace is untouched")
        self.assertTrue((self.root / self.workspaces[ws_id]["path"]).is_dir())


class IdeServiceTests(ServiceTestBase):
    def make_executable(self, name: str, directory: Path | None = None) -> Path:
        directory = directory or (self.tmp / "bin")
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / name
        path.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        os.chmod(path, 0o755)
        return path

    def test_detect_available_lists_supported_commands(self):
        entries = ide_service.detect_available()
        self.assertEqual(
            [entry["command"] for entry in entries],
            ["code", "cursor", "zed", "subl", "nvim", "vim"],
        )
        for entry in entries:
            self.assertEqual(set(entry), {"name", "command", "available"})
            self.assertIsInstance(entry["available"], bool)

    def test_resolve_precedence(self):
        bin_dir = self.tmp / "bin"
        code = self.make_executable("code", bin_dir)
        cursor = self.make_executable("cursor", bin_dir)
        vim = self.make_executable("vim", bin_dir)

        preferences: dict[str, str] = {}
        ide_service.set_preference(preferences, str(self.layout.root), "cursor")
        key = str(self.layout.root.resolve())
        self.assertEqual(preferences[key], "cursor")

        with mock.patch.dict(os.environ, {"PATH": str(bin_dir)}, clear=False):
            with mock.patch.dict(
                os.environ, {"VISUAL": str(vim), "EDITOR": str(code)}, clear=False
            ):
                chosen = ide_service.resolve(
                    self.layout, preferences, str(self.layout.root)
                )
                self.assertEqual(chosen["command"], "cursor")
                self.assertEqual(chosen["source"], "project")
                self.assertTrue(chosen["available"])
                self.assertEqual(chosen["connection"], "not_connected")

            empty_preferences: dict[str, str] = {}
            with mock.patch.dict(
                os.environ, {"VISUAL": str(vim), "EDITOR": str(code)}, clear=False
            ):
                chosen = ide_service.resolve(
                    self.layout, empty_preferences, str(self.layout.root)
                )
                self.assertEqual(chosen["command"], str(vim))
                self.assertEqual(chosen["source"], "VISUAL")

            with mock.patch.dict(
                os.environ, {"VISUAL": "", "EDITOR": str(code)}, clear=False
            ):
                chosen = ide_service.resolve(
                    self.layout, empty_preferences, str(self.layout.root)
                )
                self.assertEqual(chosen["command"], str(code))
                self.assertEqual(chosen["source"], "EDITOR")

            with mock.patch.dict(
                os.environ, {"VISUAL": "", "EDITOR": ""}, clear=False
            ):
                chosen = ide_service.resolve(
                    self.layout, empty_preferences, str(self.layout.root)
                )
                self.assertEqual(chosen["command"], "code")
                self.assertEqual(chosen["source"], "installed")
                self.assertEqual(len(chosen["candidates"]), 6)

    def test_resolve_reports_none_when_no_ide_is_available(self):
        empty = self.tmp / "empty-bin"
        empty.mkdir()
        with mock.patch.dict(
            os.environ,
            {"PATH": str(empty), "VISUAL": "", "EDITOR": ""},
            clear=False,
        ):
            chosen = ide_service.resolve(self.layout, {}, str(self.layout.root))
            self.assertEqual(chosen["command"], "")
            self.assertEqual(chosen["source"], "none")
            self.assertFalse(chosen["available"])
            self.assertEqual(chosen["connection"], "not_connected")

    def test_set_preference_is_local_only(self):
        before = sorted(str(path.relative_to(self.layout.root))
                        for path in self.layout.root.rglob("*"))
        preferences: dict[str, str] = {}
        result = ide_service.set_preference(
            preferences, str(self.layout.root), "code"
        )
        after = sorted(str(path.relative_to(self.layout.root))
                       for path in self.layout.root.rglob("*"))

        self.assertEqual(before, after)
        self.assertEqual(preferences[str(self.layout.root.resolve())], "code")
        self.assertEqual(result["ide"], "code")
        with self.assertRaises(CommandError) as raised:
            ide_service.set_preference(preferences, str(self.layout.root), "not-an-ide")
        self.assertEqual(raised.exception.code, ErrorCode.INVALID_VALUE)

    def test_resolve_file_paths_and_multiple_matches(self):
        (self.layout.root / "pkg").mkdir()
        (self.layout.root / "a.py").write_text("", encoding="utf-8")
        (self.layout.root / "pkg" / "a.py").write_text("", encoding="utf-8")
        (self.layout.root / "pkg" / "b.py").write_text("", encoding="utf-8")

        relative = ide_service.resolve_file(self.layout, "pkg/b.py")
        self.assertEqual(relative["path"], "pkg/b.py")
        self.assertEqual(
            Path(relative["absolute"]),
            (self.layout.root / "pkg" / "b.py").resolve(),
        )

        absolute = ide_service.resolve_file(
            self.layout, str(self.layout.root / "a.py")
        )
        self.assertEqual(absolute["path"], "a.py")

        bare = ide_service.resolve_file(self.layout, "b.py")
        self.assertEqual(bare["path"], "pkg/b.py")

        multiple = ide_service.resolve_file(self.layout, "a.py")
        self.assertEqual(
            set(multiple["multiple"]),
            {
                str((self.layout.root / "a.py").resolve()),
                str((self.layout.root / "pkg" / "a.py").resolve()),
            },
        )

        with self.assertRaises(CommandError) as raised:
            ide_service.resolve_file(self.layout, "../outside.txt")
        self.assertEqual(raised.exception.code, ErrorCode.FORBIDDEN_PATH)

        outside = self.tmp / "outside.txt"
        outside.write_text("", encoding="utf-8")
        with self.assertRaises(CommandError) as raised:
            ide_service.resolve_file(self.layout, str(outside))
        self.assertEqual(raised.exception.code, ErrorCode.FORBIDDEN_PATH)

        with self.assertRaises(CommandError) as raised:
            ide_service.resolve_file(self.layout, "missing.py")
        self.assertEqual(raised.exception.code, ErrorCode.NOT_FOUND)

    def test_open_file_rejects_missing_and_launches_without_shell(self):
        target = self.layout.root / "a.py"
        target.write_text("", encoding="utf-8")

        with self.assertRaises(CommandError) as raised:
            ide_service.open_file("definitely-not-an-editor-xyz", target)
        self.assertEqual(raised.exception.code, ErrorCode.NOT_FOUND)

        opener = shutil.which("true") or "/usr/bin/true"
        result = ide_service.open_file(f"{opener} --wait", target)
        self.assertEqual(result["launched"], [opener, "--wait", str(target)])
        self.assertEqual(result["command"], f"{opener} --wait")
        self.assertGreater(result["pid"], 0)

    def test_status_reports_resolution_and_alternatives(self):
        empty = self.tmp / "empty-bin"
        empty.mkdir()
        with mock.patch.dict(
            os.environ,
            {"PATH": str(empty), "VISUAL": "", "EDITOR": ""},
            clear=False,
        ):
            state = ide_service.status(self.layout, {}, str(self.layout.root))
        self.assertEqual(state["source"], "none")
        self.assertEqual(state["connection"], "not_connected")
        self.assertEqual(state["current"], "")
        self.assertEqual(state["project"], str(self.layout.root.resolve()))
        self.assertEqual(len(state["candidates"]), 6)
        self.assertEqual(state["others"], [])


if __name__ == "__main__":
    unittest.main()
