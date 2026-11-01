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
        "version": 1,
        "metadata": {
            "name": "demo-agent",
            "display_name": "Demo Agent",
            "description": "A test agent",
            "version": "1.0.0",
        },
        "variables": {
            "enabled": True,
            "count": 2,
            "ratio": 1.5,
            "tags": ["a", "b"],
            "limits": {"max": 5},
            "label": "hello",
        },
        "run": {"default_plan_control": "none"},
    }


def _policy_document() -> dict:
    return {
        "version": 1,
        "permissions": {
            "web": {"read": "ask", "write": "deny"},
            "tools": {"default_control": "ask"},
        },
    }


class _ServiceCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.layout = ProjectLayout(self.root)
        self.layout.config_path.parent.mkdir(parents=True, exist_ok=True)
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
        self.assertIs(by_key["variables.enabled"], True)
        self.assertEqual(by_key["variables.count"], 2)
        self.assertEqual(by_key["variables.ratio"], 1.5)
        self.assertEqual(by_key["variables.tags"], ["a", "b"])
        self.assertEqual(by_key["variables.limits.max"], 5)
        self.assertEqual(by_key["metadata.name"], "demo-agent")
        self.assertTrue(all(set(row) == {"key", "value"} for row in rows))

    def test_get_returns_value_and_masked_flag(self) -> None:
        result = config_service.get_config(self.layout, "metadata.name")
        self.assertEqual(result, {"key": "metadata.name", "value": "demo-agent", "masked": False})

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

    def test_sensitive_values_are_masked_in_list_and_get(self) -> None:
        document = _config_document()
        document["variables"]["client_secret"] = "super-secret-value"
        self.write_config(document)

        rows = {row["key"]: row["value"] for row in config_service.list_config(self.layout)}
        masked_row = rows["variables.client_secret"]
        self.assertNotEqual(masked_row, "super-secret-value")
        self.assertIn("*", masked_row)

        result = config_service.get_config(self.layout, "variables.client_secret")
        self.assertTrue(result["masked"])
        self.assertNotEqual(result["value"], "super-secret-value")
        self.assertNotIn("super-secret-value", repr(result))

    def test_validate_config_uses_canonical_report(self) -> None:
        self.assertTrue(config_service.validate_config(self.layout).ok)
        document = _config_document()
        document["metadata"]["version"] = "not-a-version"
        self.write_config(document)
        report = config_service.validate_config(self.layout)
        self.assertFalse(report.ok)
        self.assertTrue(any(issue.field == "metadata.version" for issue in report.issues))


class ConfigWriteTests(_ServiceCase):
    def test_set_preserves_existing_types_and_parses_new_values(self) -> None:
        cases = [
            ("variables.enabled", "false", False),
            ("variables.count", "7", 7),
            ("variables.ratio", "2.5", 2.5),
            ("variables.tags", '["x", "y"]', ["x", "y"]),
            ("variables.limits", '{"max": 9}', {"max": 9}),
            # Existing string keeps its type even when the input looks numeric.
            ("variables.label", "42", "42"),
            ("variables.new_bool", "true", True),
            ("variables.new_int", "42", 42),
            ("variables.new_float", "3.14", 3.14),
            ("variables.new_list", '["a", "b"]', ["a", "b"]),
            ("variables.new_object", '{"region": "jp"}', {"region": "jp"}),
            ("variables.new_string", "hello", "hello"),
        ]
        for key, raw, expected in cases:
            result = config_service.set_config(self.layout, key, raw)
            self.assertEqual(result["key"], key)
            self.assertEqual(result["value"], expected, key)
            self.assertEqual(result["validation"], "successful")
            self.assertEqual(self._leaf(self.read_config(), key), expected, key)

    def test_set_creates_missing_nested_mappings(self) -> None:
        result = config_service.set_config(self.layout, "metadata.owner.name", "Alice")
        self.assertEqual(result["value"], "Alice")
        document = self.read_config()
        self.assertEqual(document["metadata"]["owner"]["name"], "Alice")
        # The rest of metadata is untouched and still valid.
        self.assertEqual(document["metadata"]["name"], "demo-agent")
        self.assertTrue(config_service.validate_config(self.layout).ok)

    def test_set_rejects_scalar_traversal_without_writing(self) -> None:
        before = self.config_bytes()
        self.assert_command_error(
            ErrorCode.INVALID_VALUE,
            lambda: config_service.set_config(self.layout, "variables.label.nested", "x"),
        )
        self.assertEqual(self.config_bytes(), before)

    def test_set_rejects_list_traversal_without_writing(self) -> None:
        document = _config_document()
        document["variables"]["tags"] = ["only"]
        self.write_config(document)
        before = self.config_bytes()
        self.assert_command_error(
            ErrorCode.INVALID_VALUE,
            lambda: config_service.set_config(self.layout, "variables.tags.first", "x"),
        )
        self.assertEqual(self.config_bytes(), before)

    def test_sensitive_key_rejects_inline_value(self) -> None:
        before = self.config_bytes()
        error = self.assert_command_error(
            ErrorCode.INVALID_INPUT,
            lambda: config_service.set_config(
                self.layout, "integrations.github.token", "super-secret-value"
            ),
        )
        self.assertIn("masked", (error.message + " " + " ".join(error.remediation)).lower())
        self.assertNotIn("super-secret-value", repr(error))
        self.assertEqual(self.config_bytes(), before)

    def test_missing_value_requests_masked_input_and_does_not_write(self) -> None:
        before = self.config_bytes()
        result = config_service.set_config(self.layout, "integrations.github.token")
        self.assertEqual(result, {"needs_input": True, "masked": True})
        self.assertEqual(self.config_bytes(), before)

        plain = config_service.set_config(self.layout, "metadata.description")
        self.assertEqual(plain, {"needs_input": True, "masked": False})
        self.assertEqual(self.config_bytes(), before)

    def test_masked_input_writes_secret_but_response_is_masked(self) -> None:
        secret = "super-secret-value"
        result = config_service.set_config(
            self.layout,
            "integrations.github.token",
            secret,
            masked_input=True,
        )
        self.assertEqual(result["key"], "integrations.github.token")
        self.assertEqual(result["validation"], "successful")
        self.assertNotEqual(result["value"], secret)
        self.assertIn("*", result["value"])
        self.assertNotIn(secret, repr(result))

        # The user explicitly supplied the value, so it is persisted; it is
        # just never echoed by the service.
        document = self.read_config()
        self.assertEqual(document["integrations"]["github"]["token"], secret)

        # A follow-up prompt-style call must not overwrite it.
        before = self.config_bytes()
        again = config_service.set_config(self.layout, "integrations.github.token")
        self.assertEqual(again, {"needs_input": True, "masked": True})
        self.assertEqual(self.config_bytes(), before)

    def test_invalid_result_leaves_file_byte_identical(self) -> None:
        before = self.config_bytes()
        self.assert_command_error(
            ErrorCode.VALIDATION_FAILED,
            lambda: config_service.set_config(self.layout, "metadata.version", "not-a-version"),
        )
        self.assertEqual(self.config_bytes(), before)
        self.assertEqual(self.read_config()["metadata"]["version"], "1.0.0")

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
        self.assertIn("permissions.web.read", keys)
        by_key = {row["key"]: row for row in rows}
        self.assertEqual(by_key["permissions.web.read"]["value"], "ask")
        self.assertEqual(by_key["permissions.web.read"]["source"], "trismind/policy.yaml")
        self.assertEqual(by_key["permissions.web.read"]["category"], "permissions")

    def test_get_returns_item(self) -> None:
        self.assertEqual(
            policy_service.get_policy(self.layout, "permissions.web.read"),
            {"key": "permissions.web.read", "value": "ask"},
        )

    def test_get_rejects_bad_key_and_missing_path(self) -> None:
        self.assert_command_error(
            ErrorCode.INVALID_VALUE,
            lambda: policy_service.get_policy(self.layout, "permissions..web"),
        )
        self.assert_command_error(
            ErrorCode.NOT_FOUND,
            lambda: policy_service.get_policy(self.layout, "permissions.web.missing"),
        )

    def test_validate_policy_reports_bad_decision(self) -> None:
        self.assertTrue(policy_service.validate_policy(self.layout).ok)
        document = _policy_document()
        document["permissions"]["web"]["read"] = "maybe"
        self.write_policy(document)
        report = policy_service.validate_policy(self.layout)
        self.assertFalse(report.ok)
        self.assertTrue(any(issue.field == "permissions.web.read" for issue in report.issues))


class PolicyWriteTests(_ServiceCase):
    def test_set_accepts_allow_ask_deny(self) -> None:
        previous = "ask"
        for decision in ("allow", "ask", "deny"):
            result = policy_service.set_policy(self.layout, "permissions.web.read", decision)
            self.assertEqual(result["key"], "permissions.web.read")
            self.assertEqual(result["previous"], previous)
            self.assertEqual(result["value"], decision)
            self.assertEqual(result["validation"], "successful")
            self.assertEqual(self.read_policy()["permissions"]["web"]["read"], decision)
            previous = decision

    def test_set_parses_boolean_number_and_string(self) -> None:
        cases = [
            ("audit.enabled", "true", True),
            ("audit.retries", "3", 3),
            ("audit.label", "hello", "hello"),
        ]
        for key, raw, expected in cases:
            result = policy_service.set_policy(self.layout, key, raw)
            self.assertEqual(result["value"], expected)
            self.assertEqual(self._leaf(self.read_policy(), key), expected)

    def test_set_creates_missing_levels(self) -> None:
        self.write_policy({"version": 1})
        result = policy_service.set_policy(self.layout, "permissions.web.read", "ask")
        self.assertEqual(result["validation"], "successful")
        self.assertEqual(
            self.read_policy(),
            {"version": 1, "permissions": {"web": {"read": "ask"}}},
        )

    def test_set_rejects_invalid_decision_and_preserves_bytes(self) -> None:
        before = self.policy_bytes()
        self.assert_command_error(
            ErrorCode.VALIDATION_FAILED,
            lambda: policy_service.set_policy(self.layout, "permissions.web.read", "maybe"),
        )
        self.assertEqual(self.policy_bytes(), before)
        self.assertEqual(self.read_policy()["permissions"]["web"]["read"], "ask")

    def test_set_rejects_scalar_traversal(self) -> None:
        before = self.policy_bytes()
        # permissions.web.read is the scalar "ask".
        self.assert_command_error(
            ErrorCode.INVALID_VALUE,
            lambda: policy_service.set_policy(
                self.layout, "permissions.web.read.value", "deny"
            ),
        )
        self.assertEqual(self.policy_bytes(), before)

    def test_set_rejects_list_traversal(self) -> None:
        document = _policy_document()
        document["permissions"]["web"] = ["ask"]
        self.write_policy(document)
        before = self.policy_bytes()
        self.assert_command_error(
            ErrorCode.INVALID_VALUE,
            lambda: policy_service.set_policy(self.layout, "permissions.web.read", "deny"),
        )
        self.assertEqual(self.policy_bytes(), before)

    @staticmethod
    def _leaf(document: dict, key: str):
        current = document
        for part in key.split("."):
            current = current[part]
        return current


class PolicyTestTests(_ServiceCase):
    def test_decisions_come_from_permissions_with_ask_fallback(self) -> None:
        self.assertEqual(
            policy_service.test_policy(self.layout, "web.read")["decision"], "ask"
        )
        self.assertEqual(
            policy_service.test_policy(self.layout, "web.write")["decision"], "deny"
        )
        unknown = policy_service.test_policy(self.layout, "web.unknown")
        self.assertEqual(unknown["decision"], "ask")
        self.assertTrue(unknown["fallback"])

        policy_service.set_policy(self.layout, "permissions.web.read", "allow")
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

    def test_capability_permissions_are_normalised(self) -> None:
        self.write_policy({"capability_permissions": {"web.read": "user_confirm"}})
        result = policy_service.test_policy(self.layout, "web.read")
        self.assertEqual(result["decision"], "ask")
        self.assertFalse(result["fallback"])

    def test_empty_capability_is_rejected(self) -> None:
        self.assert_command_error(
            ErrorCode.INVALID_INPUT,
            lambda: policy_service.test_policy(self.layout, "  "),
        )


if __name__ == "__main__":
    unittest.main()
