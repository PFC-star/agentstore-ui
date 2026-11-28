"""Tests for the Skill and Knowledge resource services."""

from __future__ import annotations

import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

import yaml

from devkit.core.layout import ProjectLayout
from devkit.core.project import create_minimal_project
from devkit.core.result import CommandError, ErrorCode
from devkit.core.txn import FileTransaction
from devkit.core.yamlio import dump_yaml, load_yaml
from devkit.services import knowledge, skill

_ORIGINAL_APPLY = FileTransaction._apply


def _explode_after_apply(tx: FileTransaction) -> None:
    """Apply every queued operation, then fail so rollback is exercised."""
    _ORIGINAL_APPLY(tx)
    raise RuntimeError("injected transaction failure")


class ServiceTestBase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name) / "project"
        create_minimal_project(self.root)
        self.layout = ProjectLayout(self.root)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    # -- helpers -------------------------------------------------------
    def write(self, relative: str, text: str) -> Path:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def set_refs(self, section: str, values: list) -> None:
        path = self.layout.node_yaml("general", "respond")
        data = load_yaml(path, default={}) or {}
        data[section] = values
        path.write_text(dump_yaml(data), encoding="utf-8")


class SkillServiceTests(ServiceTestBase):
    def test_create_skill_creates_frontmatter_and_resource_dirs(self) -> None:
        record = skill.create_skill(self.layout, "parse_intent",
                                    "Parse a user's travel intent.")
        self.assertEqual(record["name"], "parse_intent")
        self.assertEqual(record["description"], "Parse a user's travel intent.")
        self.assertEqual(record["path"], "skills/parse_intent")
        self.assertEqual(record["used_by"], [])

        directory = self.layout.skill_dir("parse_intent")
        text = (directory / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\n"))
        meta = yaml.safe_load(text.split("---", 2)[1])
        self.assertEqual(meta["name"], "parse_intent")
        self.assertEqual(meta["description"], "Parse a user's travel intent.")
        self.assertIn("Write the execution steps here.", text)
        for resource in ("scripts", "templates", "references", "assets"):
            self.assertTrue((directory / resource).is_dir())
            self.assertEqual(list((directory / resource).iterdir()), [])

        report = skill.validate_skills(self.layout, "parse_intent")
        self.assertTrue(report.ok, [issue.as_line() for issue in report.issues])

    def test_create_skill_defaults_description(self) -> None:
        record = skill.create_skill(self.layout, "empty_notes")
        self.assertEqual(record["description"], "Describe what this Skill does and when to use it.")
        self.assertTrue(skill.validate_skills(self.layout, "empty_notes").ok)

    def test_create_skill_rejects_duplicate_and_invalid_name(self) -> None:
        skill.create_skill(self.layout, "parse_intent")
        with self.assertRaises(CommandError) as duplicate:
            skill.create_skill(self.layout, "parse_intent")
        self.assertEqual(duplicate.exception.code, ErrorCode.ALREADY_EXISTS)

        for bad_name in ("Bad_Name", "bad-name", "1bad", "../escape", "with/slash", ""):
            with self.assertRaises(CommandError) as invalid:
                skill.create_skill(self.layout, bad_name)
            self.assertEqual(invalid.exception.code, ErrorCode.INVALID_VALUE)
        self.assertFalse((self.layout.skills_dir / "Bad_Name").exists())

    def test_list_skills_counts_and_used_by(self) -> None:
        skill.create_skill(self.layout, "beta", "Beta skill.")
        skill.create_skill(self.layout, "alpha", "Alpha skill.")
        directory = self.layout.skill_dir("alpha")
        (directory / "scripts" / "run.py").write_text("print('ok')\n", encoding="utf-8")
        (directory / "templates" / "out.md").write_text("# {{value}}\n", encoding="utf-8")
        (directory / "references" / "guide.md").write_text("# Guide\n", encoding="utf-8")
        self.set_refs("skills", ["alpha", {"ref": "alpha"}])

        records = skill.list_skills(self.layout)
        self.assertEqual([r["name"] for r in records], ["alpha", "beta"])
        alpha = records[0]
        self.assertEqual(alpha["counts"], {
            "scripts": 1, "templates": 1, "references": 1, "assets": 0,
        })
        self.assertEqual(alpha["used_by"], ["general/respond"])
        self.assertEqual(records[1]["counts"]["scripts"], 0)
        self.assertEqual(records[1]["used_by"], [])

    def test_validate_checks_frontmatter_but_does_not_parse_scripts(self) -> None:
        skill.create_skill(self.layout, "broken", "Broken skill.")
        self.layout.skill_md("broken").write_text("# no frontmatter\n", encoding="utf-8")
        report = skill.validate_skills(self.layout)
        self.assertFalse(report.ok)
        self.assertIn("invalid_syntax", {issue.code for issue in report.issues})

        skill.create_skill(self.layout, "scripted", "Scripted skill.")
        self.write("skills/scripted/scripts/bad.py", "def broken(:\n")
        report = skill.validate_skills(self.layout, "scripted")
        self.assertTrue(report.ok, [issue.as_line() for issue in report.issues])

    def test_validate_unknown_name_reports_issue(self) -> None:
        report = skill.validate_skills(self.layout, "missing_skill")
        self.assertFalse(report.ok)
        self.assertEqual(report.issues[0].code, "unresolved_reference")

    def test_delete_skill_repairs_node_refs(self) -> None:
        skill.create_skill(self.layout, "parse_intent", "Parse intent.")
        self.set_refs("skills", ["parse_intent", {"ref": "keep_me"}, "other"])

        result = skill.delete_skill(self.layout, "parse_intent")
        self.assertEqual(result["name"], "parse_intent")
        self.assertEqual(result["owners"], ["general/respond"])
        self.assertEqual(
            result["touched_files"],
            ["abilities/general/nodes/respond/node.yaml"],
        )
        self.assertFalse(self.layout.skill_dir("parse_intent").exists())
        data = load_yaml(self.layout.node_yaml("general", "respond"))
        self.assertEqual(data["skills"], [{"ref": "keep_me"}, "other"])

    def test_delete_skill_not_found(self) -> None:
        with self.assertRaises(CommandError) as exc:
            skill.delete_skill(self.layout, "nope")
        self.assertEqual(exc.exception.code, ErrorCode.NOT_FOUND)

    def test_create_skill_rollback_leaves_no_state(self) -> None:
        before = sorted(path.name for path in self.layout.skills_dir.iterdir())
        with mock.patch.object(FileTransaction, "_apply", _explode_after_apply):
            with self.assertRaises(RuntimeError):
                skill.create_skill(self.layout, "rollback_skill")
        self.assertFalse(self.layout.skill_dir("rollback_skill").exists())
        self.assertEqual(
            sorted(path.name for path in self.layout.skills_dir.iterdir()), before,
        )
        leftovers = [p.name for p in self.root.iterdir() if "stage" in p.name]
        self.assertEqual(leftovers, [])


class KnowledgeServiceTests(ServiceTestBase):
    def make_source_tree(self) -> Path:
        source = self.root / "source" / "guides"
        (source / "nested" / "deep").mkdir(parents=True)
        (source / "index.md").write_text(
            "# Index\n\nTokyo transport overview.\n", encoding="utf-8")
        (source / "nested" / "details.markdown").write_text(
            "# Details\n\nMetro passes.\n", encoding="utf-8")
        (source / "nested" / "deep" / "rules.yaml").write_text(
            "rules:\n  - id: 1\n", encoding="utf-8")
        (source / "ignored.txt").write_text("not knowledge\n", encoding="utf-8")
        return source

    def test_add_knowledge_registers_source_in_place(self) -> None:
        source = self.make_source_tree()
        result = knowledge.add_knowledge(self.layout, "travel_guides",
                                         "source/guides")

        self.assertEqual(result["name"], "travel_guides")
        self.assertEqual(result["files"], 3)
        self.assertEqual(result["destination"], "source/guides")
        self.assertEqual(result["retrieval"],
                         "knowledge/travel_guides/retrieval.yaml")
        # Nothing is copied: the Knowledge directory only contains config.
        self.assertTrue((source / "index.md").is_file())
        self.assertTrue((source / "nested" / "details.markdown").is_file())
        self.assertTrue(self.layout.knowledge_retrieval("travel_guides").is_file())

    def test_add_knowledge_writes_retrieval_entry(self) -> None:
        self.make_source_tree()
        knowledge.add_knowledge(self.layout, "travel_guides", "source/guides")

        retrieval = load_yaml(self.layout.knowledge_retrieval("travel_guides"))
        self.assertEqual(retrieval["name"], "travel_guides")
        self.assertEqual(retrieval["sources"], [
            {"path": "source/guides", "type": "directory", "format": "markdown"},
            {"path": "source/guides", "type": "directory", "format": "yaml"},
        ])
        self.assertEqual(retrieval["retrieval"], knowledge.DEFAULT_RETRIEVAL)
        report = knowledge.validate_knowledge_bases(
            self.layout, "travel_guides")
        self.assertTrue(report.ok, [issue.as_line() for issue in report.issues])

    def test_add_single_file_and_duplicate(self) -> None:
        self.write("docs/guide.md", "# Guide\n\nContent.\n")
        knowledge.add_knowledge(self.layout, "doc_base", "docs/guide.md")
        retrieval = load_yaml(self.layout.knowledge_retrieval("doc_base"))
        self.assertEqual(retrieval["sources"], [{
            "path": "docs/guide.md", "type": "file", "format": "markdown",
        }])

        with self.assertRaises(CommandError) as duplicate:
            knowledge.add_knowledge(self.layout, "doc_base", "docs/guide.md")
        self.assertEqual(duplicate.exception.code, ErrorCode.ALREADY_EXISTS)

    def test_add_knowledge_allows_absolute_but_rejects_parent_and_missing(self) -> None:
        self.write("docs/guide.md", "# Guide\n")
        absolute = str((self.root / "docs" / "guide.md").resolve())
        # An absolute path is registered in place as well.
        knowledge.add_knowledge(self.layout, "abs_inside", absolute)
        retrieval = load_yaml(self.layout.knowledge_retrieval("abs_inside"))
        self.assertEqual(retrieval["sources"][0]["path"], "docs/guide.md")
        self.assertTrue((self.root / "docs" / "guide.md").is_file())
        for bad in ("docs/../docs/guide.md", "../outside.md"):
            with self.assertRaises(CommandError) as exc:
                knowledge.add_knowledge(self.layout, "bad_source", bad)
            self.assertEqual(exc.exception.code, ErrorCode.INVALID_PATH)

        with self.assertRaises(CommandError) as missing:
            knowledge.add_knowledge(self.layout, "bad_source", "docs/missing.md")
        self.assertEqual(missing.exception.code, ErrorCode.NOT_FOUND)

    def test_add_knowledge_rejects_unsupported_format(self) -> None:
        self.write("docs/notes.txt", "plain text")
        with self.assertRaises(CommandError) as exc:
            knowledge.add_knowledge(self.layout, "bad_format", "docs/notes.txt")
        self.assertEqual(exc.exception.code, ErrorCode.UNSUPPORTED)
        self.assertFalse((self.layout.knowledge_dir / "bad_format").exists())

    def test_add_knowledge_accepts_dir_without_supported_files(self) -> None:
        self.write("source/plain/notes.txt", "plain text")
        result = knowledge.add_knowledge(self.layout, "plain_dir", "source/plain")
        self.assertEqual(result["name"], "plain_dir")
        self.assertEqual(result["files"], 0)
        entry = load_yaml(self.layout.knowledge_retrieval("plain_dir"))
        self.assertEqual(entry["sources"], [
            {"path": "source/plain", "type": "directory", "format": "markdown"},
            {"path": "source/plain", "type": "directory", "format": "yaml"},
        ])

    def test_add_knowledge_rollback_leaves_zero_changes(self) -> None:
        self.make_source_tree()
        with mock.patch.object(FileTransaction, "_apply", _explode_after_apply):
            with self.assertRaises(RuntimeError):
                knowledge.add_knowledge(self.layout, "rollback_kb", "source/guides")

        self.assertFalse((self.layout.knowledge_dir / "rollback_kb").exists())
        self.assertEqual(self.layout.knowledge_names(), [])
        leftovers = [p.name for p in self.root.iterdir() if "stage" in p.name]
        self.assertEqual(leftovers, [])

    def test_list_knowledge_fields(self) -> None:
        self.make_source_tree()
        knowledge.add_knowledge(self.layout, "travel_guides", "source/guides")
        self.set_refs("knowledge", ["travel_guides"])

        records = knowledge.list_knowledge(self.layout)
        self.assertEqual(len(records), 1)
        record = records[0]
        self.assertEqual(record["name"], "travel_guides")
        self.assertEqual(record["path"], "source/guides")
        self.assertNotIn("external", record)
        self.assertEqual(record["file_count"], 3)
        self.assertEqual(record["format"], "markdown, yaml")
        self.assertEqual(record["mode"], "hybrid")
        self.assertEqual(record["top_k"], 10)
        self.assertEqual(record["config"],
                         "knowledge/travel_guides/retrieval.yaml")
        self.assertEqual(record["used_by"], ["general/respond"])
        datetime.fromisoformat(record["modified"])

    def test_directory_source_without_supported_files_is_valid(self) -> None:
        source = self.root / "source" / "rust_learn"
        source.mkdir(parents=True)
        (source / "lib.rs").write_text("fn main() {}\n", encoding="utf-8")
        knowledge.add_knowledge(self.layout, "rust_learn", "source/rust_learn")
        report = knowledge.validate_knowledge_bases(self.layout, "rust_learn")
        self.assertTrue(report.ok, [issue.as_line() for issue in report.issues])

    def test_validate_unknown_and_bad_retrieval(self) -> None:
        report = knowledge.validate_knowledge_bases(self.layout, "missing")
        self.assertFalse(report.ok)
        self.assertEqual(report.issues[0].code, "unresolved_reference")

        self.make_source_tree()
        knowledge.add_knowledge(self.layout, "travel_guides", "source/guides")
        path = self.layout.knowledge_retrieval("travel_guides")
        retrieval = load_yaml(path)
        retrieval["sources"][0]["path"] = "source/missing"
        path.write_text(dump_yaml(retrieval), encoding="utf-8")
        report = knowledge.validate_knowledge_bases(self.layout, "travel_guides")
        self.assertFalse(report.ok)
        self.assertIn("missing_file", {issue.code for issue in report.issues})

    def test_preview_query_reports_line_range(self) -> None:
        self.write(
            "source/kb/tokyo.md",
            "# Tokyo\n"
            "\n"
            "Tokyo transport is efficient.\n"
            "\n"
            "The metro uses Suica.\n",
        )
        self.write("source/kb/other.md", "# Other\n\nNothing relevant.\n")
        knowledge.add_knowledge(self.layout, "travel", "source/kb")
        before = (self.root / "source/kb/tokyo.md").read_text(encoding="utf-8")

        results = knowledge.preview_knowledge(self.layout, "travel",
                                              "tokyo transport")
        self.assertTrue(results)
        top = results[0]
        self.assertEqual(top["file"], "source/kb/tokyo.md")
        self.assertLessEqual(top["start_line"], 3)
        self.assertGreaterEqual(top["end_line"], 3)
        self.assertGreater(top["score"], 0)
        self.assertIn("transport", top["excerpt"].lower())
        self.assertEqual((self.root / "source/kb/tokyo.md").read_text(encoding="utf-8"),
                         before)

        limited = knowledge.preview_knowledge(self.layout, "travel", "the",
                                              limit=1)
        self.assertEqual(len(limited), 1)

    def test_preview_without_query_returns_first_blocks(self) -> None:
        for index in range(7):
            self.write(f"source/kb/file{index}.md", f"# Title {index}\n\nBody.\n")
        knowledge.add_knowledge(self.layout, "many", "source/kb")
        results = knowledge.preview_knowledge(self.layout, "many")
        self.assertEqual(len(results), 5)
        for item in results:
            self.assertEqual(item["start_line"], 1)
            self.assertEqual(item["score"], 0.0)
            self.assertTrue(item["excerpt"])

    def test_delete_knowledge_removes_refs_and_retrieval(self) -> None:
        self.write("source/a/one.md", "# A\n\nAlpha.\n")
        self.write("source/b/two.yaml", "beta: true\n")
        knowledge.add_knowledge(self.layout, "alpha_kb", "source/a")
        knowledge.add_knowledge(self.layout, "beta_kb", "source/b")
        self.set_refs("knowledge", ["alpha_kb", {"ref": "beta_kb"}])

        result = knowledge.delete_knowledge(self.layout, "alpha_kb")
        self.assertEqual(result["name"], "alpha_kb")
        self.assertEqual(result["owners"], ["general/respond"])
        self.assertEqual(
            result["touched_files"],
            ["abilities/general/nodes/respond/node.yaml"],
        )
        # The sources are registered in place and must survive the delete.
        self.assertTrue((self.root / "source/a/one.md").is_file())
        self.assertTrue((self.root / "source/b/two.yaml").is_file())

        self.assertFalse(self.layout.knowledge_base_dir("alpha_kb").exists())
        self.assertTrue(self.layout.knowledge_retrieval("beta_kb").is_file())
        node = load_yaml(self.layout.node_yaml("general", "respond"))
        self.assertEqual(node["knowledge"], [{"ref": "beta_kb"}])

    def test_delete_knowledge_not_found(self) -> None:
        with self.assertRaises(CommandError) as exc:
            knowledge.delete_knowledge(self.layout, "nope")
        self.assertEqual(exc.exception.code, ErrorCode.NOT_FOUND)


if __name__ == "__main__":
    unittest.main()
