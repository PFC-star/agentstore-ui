"""Service-level tests for Policy and Config.

Run:
  python -m unittest devkit.tests.test_services_policy_config -v
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from devkit.core.layout import ProjectLayout
from devkit.core.result import CommandError, ErrorCode
from devkit.core.yamlio import dump_yaml, load_yaml
from devkit.services import config as config_service
from devkit.services import policy as policy_service


def _config_document() -> dict:
    return {
        "metadata": {
            "name": "demo_agent",
            "display_name": "Demo Agent",
            "description": "A test agent",
        },
        "model_tiers": {
            "fast": {"provider": "anthropic", "model": "fast", "max_output_tokens": 1000},
            "normal": {"provider": "anthropic", "model": "normal", "max_output_tokens": 2000},
            "advanced": {"provider": "anthropic", "model": "advanced", "max_output_tokens": 4000},
        },
        "main_agent": {"model": {"provider": "anthropic", "model": "advanced"}},
        "run": {
            "default_ability": "main",
            "default_plan_control": "none",
            "default_workspace_mode": "versioned",
            "default_capability_tier": "normal",
            "limits": {"max_duration": "30m", "max_tool_calls": 50},
        },
        "env": {"GITHUB_TOKEN": "${local_secure_store:GITHUB_TOKEN}"},
    }


def _policy_document() -> dict:
    return {
        "default": "user_confirm",
        "capabilities": {
            "web.read": "user_confirm",
            "workspace.write": "deny",
        },
        "network": {"default": "deny", "allow_hosts": [], "deny_hosts": ["localhost"]},
    }


class _ServiceCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.layout = ProjectLayout(self.root)
        self.layout.config_path.parent.mkdir(parents=True, exist_ok=True)
        self.layout.ability_yaml("main").parent.mkdir(parents=True, exist_ok=True)
        self.layout.ability_yaml("main").write_text("name: main\n", encoding="utf-8")
        self.write_config(_config_document())
        self.write_policy(_policy_document())

    def tearDown(self) -> None:
        self._tmp.cleanup()

    # ----- fixtures ----------------------------------------------------
    def write_config(self, data: dict) -> None:
        self.layout.config_path.write_text(dump_yaml(data), encoding="utf-8")

    def write_policy(self, data: dict) -> None:
        self.layout.policy_path.write_text(dump_yaml(data), encoding="utf-8")

    def read_config(self) -> dict:
        return load_yaml(self.layout.config_path, default={})

    def read_policy(self) -> dict:
        return load_yaml(self.layout.policy_path, default={})

    def config_bytes(self) -> bytes:
        return self.layout.config_path.read_bytes()

    def policy_bytes(self) -> bytes:
        return self.layout.policy_path.read_bytes()

    def assert_command_error(self, code: str, callback) -> CommandError:
        with self.assertRaises(CommandError) as ctx:
            callback()
        self.assertEqual(ctx.exception.code, code)
        return ctx.exception


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

class ConfigReadTests(_ServiceCase):
    def test_list_flattens_dotted_keys_and_values(self) -> None:
        rows = config_service.list_config(self.layout)
        by_key = {row["key"]: row["value"] for row in rows}
        self.assertEqual(by_key["metadata.name"], "demo_agent")
        self.assertEqual(by_key["run.default_capability_tier"], "normal")
        self.assertEqual(by_key["run.limits.max_tool_calls"], 50)
        self.assertEqual(by_key["env.GITHUB_TOKEN"],
                         "${local_secure_store:GITHUB_TOKEN}")
        self.assertTrue(all(set(row) == {"key", "value"} for row in rows))

    def test_get_returns_value(self) -> None:
        result = config_service.get_config(self.layout, "metadata.name")
        self.assertEqual(result, {"key": "metadata.name", "value": "demo_agent"})

    def test_get_missing_key_is_not_found(self) -> None:
        self.assert_command_error(
            ErrorCode.NOT_FOUND,
            lambda: config_service.get_config(self.layout, "metadata.missing"),
        )

    def test_get_invalid_key_syntax(self) -> None:
        for key in ("Metadata.name", "metadata..name", "metadata.name-x", ".metadata"):
            self.assert_command_error(
                ErrorCode.INVALID_VALUE,
                lambda key=key: config_service.get_config(self.layout, key),
            )

    def test_env_lists_secure_reference_not_a_secret(self) -> None:
        rows = {row["key"]: row["value"] for row in config_service.list_config(self.layout)}
        self.assertEqual(rows["env.GITHUB_TOKEN"],
                         "${local_secure_store:GITHUB_TOKEN}")

    def test_validate_config_uses_canonical_report(self) -> None:
        self.assertTrue(config_service.validate_config(self.layout).ok)
        document = _config_document()
        document["metadata"]["name"] = "demo-agent"
        self.write_config(document)
        report = config_service.validate_config(self.layout)
        self.assertFalse(report.ok)
        self.assertTrue(any(issue.field == "metadata.name" for issue in report.issues))


class ConfigWriteTests(_ServiceCase):
    def test_set_preserves_existing_scalar_types(self) -> None:
        cases = [
            ("metadata.description", "Updated", "Updated"),
            ("model_tiers.fast.max_output_tokens", "1200", 1200),
            ("run.limits.max_duration", "45m", "45m"),
            ("run.limits.max_tool_calls", "25", 25),
        ]
        for key, raw, expected in cases:
            result = config_service.set_config(self.layout, key, raw)
            self.assertEqual(result["key"], key)
            self.assertEqual(result["value"], expected, key)
            self.assertEqual(result["validation"], "successful")
            self.assertEqual(self._leaf(self.read_config(), key), expected, key)

    def test_set_rejects_missing_key(self) -> None:
        self.assert_command_error(
            ErrorCode.NOT_FOUND,
            lambda: config_service.set_config(self.layout, "metadata.owner", "Alice"),
        )

    def test_set_rejects_mapping(self) -> None:
        self.assert_command_error(
            ErrorCode.INVALID_VALUE,
            lambda: config_service.set_config(self.layout, "run.limits", '{"max_tool_calls": 1}'),
        )

    def test_env_rejects_plaintext(self) -> None:
        self.assert_command_error(
            ErrorCode.VALIDATION_FAILED,
            lambda: config_service.set_config(self.layout, "env.GITHUB_TOKEN", "plain"),
        )

    def test_missing_value_requests_input_and_does_not_write(self) -> None:
        before = self.config_bytes()
        result = config_service.set_config(self.layout, "env.GITHUB_TOKEN")
        self.assertEqual(result, {"needs_input": True})
        self.assertEqual(self.config_bytes(), before)

        plain = config_service.set_config(self.layout, "metadata.description")
        self.assertEqual(plain, {"needs_input": True})
        self.assertEqual(self.config_bytes(), before)

    def test_invalid_result_leaves_file_byte_identical(self) -> None:
        before = self.config_bytes()
        self.assert_command_error(
            ErrorCode.VALIDATION_FAILED,
            lambda: config_service.set_config(self.layout, "metadata.name", "not-valid"),
        )
        self.assertEqual(self.config_bytes(), before)
        self.assertEqual(self.read_config()["metadata"]["name"], "demo_agent")

    def test_delete_is_ide_only(self) -> None:
        error = config_service.delete_not_supported()
        self.assertIsInstance(error, CommandError)
        self.assertEqual(error.code, ErrorCode.UNSUPPORTED)
        text = error.message + " " + " ".join(error.remediation)
        self.assertIn("IDE", text)
        self.assertIn("ide trismind/config.yaml", text)

    @staticmethod
    def _leaf(document: dict, key: str):
        current = document
        for part in key.split("."):
            current = current[part]
        return current


# ---------------------------------------------------------------------------
# Policy
# ---------------------------------------------------------------------------

class PolicyReadTests(_ServiceCase):
    def test_list_is_sorted_with_source_and_category(self) -> None:
        rows = policy_service.list_policy(self.layout)
        keys = [row["key"] for row in rows]
        self.assertEqual(keys, sorted(keys))
        self.assertIn("capabilities.web.read", keys)
        by_key = {row["key"]: row for row in rows}
        self.assertEqual(by_key["capabilities.web.read"]["value"], "user_confirm")
        self.assertEqual(by_key["capabilities.web.read"]["source"], "trismind/policy.yaml")
        self.assertEqual(by_key["capabilities.web.read"]["category"], "capabilities")

    def test_get_returns_item(self) -> None:
        self.assertEqual(
            policy_service.get_policy(self.layout, "capabilities.web.read"),
            {"key": "capabilities.web.read", "value": "user_confirm"},
        )

    def test_get_rejects_bad_key_and_missing_path(self) -> None:
        self.assert_command_error(
            ErrorCode.INVALID_VALUE,
            lambda: policy_service.get_policy(self.layout, "capabilities..web"),
        )
        self.assert_command_error(
            ErrorCode.NOT_FOUND,
            lambda: policy_service.get_policy(self.layout, "capabilities.web.missing"),
        )

    def test_validate_policy_reports_bad_decision(self) -> None:
        self.assertTrue(policy_service.validate_policy(self.layout).ok)
        document = _policy_document()
        document["capabilities"]["web.read"] = "maybe"
        self.write_policy(document)
        report = policy_service.validate_policy(self.layout)
        self.assertFalse(report.ok)
        self.assertTrue(any(issue.field == "capabilities.web.read" for issue in report.issues))


class PolicyWriteTests(_ServiceCase):
    def test_set_accepts_documented_decisions(self) -> None:
        previous = "user_confirm"
        for decision in ("allow", "user_confirm", "deny", "auto"):
            result = policy_service.set_policy(self.layout, "capabilities.web.read", decision)
            self.assertEqual(result["key"], "capabilities.web.read")
            self.assertEqual(result["previous"], previous)
            self.assertEqual(result["value"], decision)
            self.assertEqual(result["validation"], "successful")
            self.assertEqual(self.read_policy()["capabilities"]["web.read"], decision)
            previous = decision

    def test_set_rejects_missing_fields(self) -> None:
        before = self.policy_bytes()
        self.assert_command_error(
            ErrorCode.NOT_FOUND,
            lambda: policy_service.set_policy(self.layout, "capabilities.ticket.create", "allow"),
        )
        self.assertEqual(self.policy_bytes(), before)

    def test_set_rejects_invalid_decision_and_preserves_bytes(self) -> None:
        before = self.policy_bytes()
        self.assert_command_error(
            ErrorCode.VALIDATION_FAILED,
            lambda: policy_service.set_policy(self.layout, "capabilities.web.read", "maybe"),
        )
        self.assertEqual(self.policy_bytes(), before)
        self.assertEqual(self.read_policy()["capabilities"]["web.read"], "user_confirm")

    def test_set_rejects_scalar_traversal(self) -> None:
        before = self.policy_bytes()
        # capabilities.web.read is a scalar.
        self.assert_command_error(
            ErrorCode.NOT_FOUND,
            lambda: policy_service.set_policy(
                self.layout, "capabilities.web.read.value", "deny"
            ),
        )
        self.assertEqual(self.policy_bytes(), before)

    def test_set_rejects_list_traversal(self) -> None:
        document = _policy_document()
        document["capabilities"] = ["user_confirm"]
        self.write_policy(document)
        before = self.policy_bytes()
        self.assert_command_error(
            ErrorCode.NOT_FOUND,
            lambda: policy_service.set_policy(self.layout, "capabilities.web.read", "deny"),
        )
        self.assertEqual(self.policy_bytes(), before)

    @staticmethod
    def _leaf(document: dict, key: str):
        current = document
        for part in key.split("."):
            current = current[part]
        return current


class PolicyTestTests(_ServiceCase):
    def test_decisions_come_from_capabilities_with_default_fallback(self) -> None:
        self.assertEqual(
            policy_service.test_policy(self.layout, "web.read")["decision"], "user_confirm"
        )
        self.assertEqual(
            policy_service.test_policy(self.layout, "workspace.write")["decision"], "deny"
        )
        unknown = policy_service.test_policy(self.layout, "web.unknown")
        self.assertEqual(unknown["decision"], "user_confirm")
        self.assertTrue(unknown["fallback"])

        policy_service.set_policy(self.layout, "capabilities.web.read", "allow")
        allowed = policy_service.test_policy(self.layout, "web.read")
        self.assertEqual(allowed["decision"], "allow")
        self.assertTrue(allowed["allowed"])
        self.assertFalse(allowed["requires_confirmation"])

        # test_policy is read-only.
        before = self.policy_bytes()
        policy_service.test_policy(self.layout, "web.read")
        self.assertEqual(self.policy_bytes(), before)

        result = policy_service.test_policy(self.layout, "web.read")
        self.assertTrue(result["sandbox"])
        self.assertTrue(result["prototype"])

    def test_auto_remains_unresolved(self) -> None:
        document = _policy_document()
        document["capabilities"]["web.read"] = "auto"
        self.write_policy(document)
        result = policy_service.test_policy(self.layout, "web.read")
        self.assertEqual(result["decision"], "auto")
        self.assertFalse(result["fallback"])

    def test_empty_capability_is_rejected(self) -> None:
        self.assert_command_error(
            ErrorCode.INVALID_INPUT,
            lambda: policy_service.test_policy(self.layout, "  "),
        )


if __name__ == "__main__":
    unittest.main()
