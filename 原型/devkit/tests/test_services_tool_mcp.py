"""Tests for the local Tool and MCP service modules."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from devkit.core.layout import ProjectLayout
from devkit.core.project import create_minimal_project
from devkit.core.result import CommandError, ErrorCode
from devkit.core.yamlio import dump_yaml, load_yaml
from devkit.services.mcp import (
    add_server,
    connect,
    delete_server,
    discover,
    list_servers,
    parse_add_json,
    schema,
    validate_servers,
)
from devkit.services.tool import (
    create_tool,
    delete_tool,
    list_tools,
    validate_tools,
)


class ToolMcpServiceTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name) / "project"
        create_minimal_project(self.root)
        self.layout = ProjectLayout(self.root)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    # ------------------------------------------------------------- helpers
    def _node_path(self) -> Path:
        return self.layout.node_yaml("general", "respond")

    def _set_node_tools(self, tools: list[str]) -> None:
        path = self._node_path()
        data = load_yaml(path, default={}) or {}
        data["tools"] = tools
        path.write_text(dump_yaml(data), encoding="utf-8")

    def _node_tools(self) -> list[str]:
        data = load_yaml(self._node_path(), default={}) or {}
        return list(data.get("tools") or [])

    def _server_config(self, name: str) -> dict:
        return load_yaml(self.layout.mcp_config(name), default={}) or {}

    # --------------------------------------------------------- local Tools
    def test_create_tool_and_duplicate(self) -> None:
        record = create_tool(self.layout, "weather_query")
        self.assertEqual(record["name"], "weather_query")
        self.assertEqual(record["entry"], "tools/local/weather_query/tool.py")
        self.assertEqual(record["function"], "weather_query")
        self.assertTrue(self.layout.tool_py("weather_query").is_file())
        self.assertTrue(self.layout.tool_readme("weather_query").is_file())

        report = validate_tools(self.layout, "weather_query")
        self.assertTrue(report.ok, [issue.as_line() for issue in report.issues])

        # The generated Tool is runnable on its own.
        completed = subprocess.run(
            [sys.executable, str(self.layout.tool_py("weather_query"))],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("prototype", completed.stdout)

        with self.assertRaises(CommandError) as ctx:
            create_tool(self.layout, "weather_query")
        self.assertEqual(ctx.exception.code, ErrorCode.ALREADY_EXISTS)

        with self.assertRaises(CommandError) as ctx:
            create_tool(self.layout, "Bad-Name")
        self.assertEqual(ctx.exception.code, ErrorCode.INVALID_VALUE)

    def test_validation_failure_on_bad_annotation(self) -> None:
        create_tool(self.layout, "needs_types")
        self.layout.tool_py("needs_types").write_text(
            '"""Bad annotations."""\n\n'
            "def needs_types(arg):\n"
            '    return {"arg": arg}\n',
            encoding="utf-8",
        )
        report = validate_tools(self.layout, "needs_types")
        self.assertFalse(report.ok)
        fields = {issue.field for issue in report.issues}
        self.assertIn("parameters", fields)
        self.assertIn("return", fields)

        missing = validate_tools(self.layout, "does_not_exist")
        self.assertFalse(missing.ok)
        self.assertEqual(missing.issues[0].code, "unresolved_reference")

    def test_delete_tool_repairs_refs_and_keeps_mcp(self) -> None:
        create_tool(self.layout, "weather_query")
        add_server(self.layout, "weather_server", {
            "type": "remote",
            "url": "https://mcp.example.com/mcp",
        })
        self._set_node_tools(["weather_query", "weather_server"])

        result = delete_tool(self.layout, "weather_query")
        self.assertEqual(result["owners"], ["general/respond"])
        self.assertEqual(result["touched"],
                         ["abilities/general/nodes/respond/node.yaml"])
        self.assertEqual(self._node_tools(), ["weather_server"])
        self.assertFalse(self.layout.tool_dir("weather_query").exists())
        self.assertTrue(self.layout.mcp_config("weather_server").is_file())

        with self.assertRaises(CommandError) as ctx:
            delete_tool(self.layout, "weather_query")
        self.assertEqual(ctx.exception.code, ErrorCode.NOT_FOUND)

    def test_list_tools_never_imports_project_python(self) -> None:
        create_tool(self.layout, "side_effect")
        tool_py = self.layout.tool_py("side_effect")
        tool_py.write_text(
            "from pathlib import Path\n\n"
            'Path(__file__).with_name("imported.flag").write_text("x")\n\n\n'
            "def side_effect(arg: str) -> dict:\n"
            '    """Side effect tool."""\n'
            "    return {}\n",
            encoding="utf-8",
        )
        listing = list_tools(self.layout)
        local = {entry["name"]: entry for entry in listing["local"]}
        self.assertIn("side_effect", local)
        self.assertEqual(local["side_effect"]["function"], "side_effect")
        self.assertEqual(local["side_effect"]["description"], "Side effect tool.")
        self.assertFalse(
            (tool_py.parent / "imported.flag").exists(),
            "list imported project Python and ran a module side effect",
        )
        self.assertEqual(listing["mcp"], [])

    # ---------------------------------------------------------------- MCP
    def test_add_list_and_discover_failure_preserves_config(self) -> None:
        result = add_server(self.layout, "demo", {
            "type": "remote",
            "url": "https://mcp.example.com/mcp",
            "auth": {"token_env": "DEMO_MCP_TOKEN"},
        })
        self.assertEqual(result["state"], "not_connected")
        self.assertEqual(result["next"], "connect demo")
        self.assertEqual(result["config"], "tools/mcp/demo/config.yaml")
        self.assertTrue(self.layout.mcp_config("demo").is_file())

        servers = list_servers(self.layout)
        self.assertEqual(len(servers), 1)
        self.assertEqual(servers[0]["name"], "demo")
        self.assertEqual(servers[0]["type"], "remote")
        self.assertEqual(servers[0]["endpoint"], "https://mcp.example.com/mcp")
        self.assertEqual(servers[0]["state"], "not_connected")
        self.assertEqual(servers[0]["auth"], "required")
        self.assertEqual(servers[0]["discovered"], 0)
        self.assertEqual(servers[0]["enabled"], 0)

        config_path = self.layout.mcp_config("demo")
        before = config_path.read_bytes()
        bad_catalogs = [
            "not-a-list",
            [{"description": "missing name"}],
            [{"name": "Bad Name"}],
            [{"name": "dup"}, {"name": "dup"}],
            [{"name": "enabled_without_permissions", "enabled": True}],
        ]
        for bad in bad_catalogs:
            with self.assertRaises(CommandError):
                discover(self.layout, "demo", catalog=bad)
            self.assertEqual(config_path.read_bytes(), before)

        with self.assertRaises(CommandError) as ctx:
            add_server(self.layout, "demo", {
                "type": "remote", "url": "https://other.example.com/mcp",
            })
        self.assertEqual(ctx.exception.code, ErrorCode.ALREADY_EXISTS)

        first = discover(self.layout, "demo")
        self.assertEqual(first["state"], "prototype")
        self.assertEqual(first["adapter"], {"state": "prototype"})
        self.assertEqual(
            (first["found"], first["added"], first["updated"], first["disabled"]),
            (3, 3, 0, 3),
        )
        self.assertEqual(first["tools"], ["weather", "search", "fetch"])
        config = self._server_config("demo")
        self.assertTrue(all(not entry.get("enabled") for entry in config["tools"]))
        self.assertTrue(all(entry.get("permissions") for entry in config["tools"]))

        second = discover(self.layout, "demo")
        self.assertEqual(
            (second["found"], second["added"], second["updated"]),
            (3, 0, 0),
        )

        config["tools"][0]["enabled"] = True
        config_path.write_text(dump_yaml(config), encoding="utf-8")
        servers = list_servers(self.layout)
        self.assertEqual(servers[0]["discovered"], 3)
        self.assertEqual(servers[0]["enabled"], 1)

        listing = list_tools(self.layout)
        self.assertEqual(listing["mcp"][0]["discovered"], 3)
        self.assertEqual(listing["mcp"][0]["enabled"], 1)

    def test_connect_requires_env_and_never_writes_token(self) -> None:
        add_server(self.layout, "secure", {
            "type": "remote",
            "url": "https://mcp.example.com/mcp",
            "auth": {"token_env": "DEVKIT_TEST_MISSING_TOKEN"},
        })
        config_path = self.layout.mcp_config("secure")
        before = config_path.read_bytes()

        import os
        os.environ.pop("DEVKIT_TEST_MISSING_TOKEN", None)
        with self.assertRaises(CommandError) as ctx:
            connect(self.layout, "secure", env={})
        self.assertEqual(ctx.exception.code, ErrorCode.AUTH_REQUIRED)
        self.assertEqual(config_path.read_bytes(), before)
        self.assertEqual(self._server_config("secure")["state"], "not_connected")

        secret = "super-secret-token-value"
        result = connect(
            self.layout, "secure", env={"DEVKIT_TEST_MISSING_TOKEN": secret}
        )
        self.assertEqual(result["state"], "connected")
        self.assertEqual(result["adapter"], {"state": "prototype"})
        self.assertTrue(result["connected_at"])
        config = self._server_config("secure")
        self.assertEqual(config["state"], "connected")
        self.assertTrue(config.get("connected_at"))
        self.assertNotIn(secret, config_path.read_text(encoding="utf-8"))
        self.assertEqual(list_servers(self.layout)[0]["auth"], "authenticated")

    def test_add_json_rejects_non_object_and_inline_secrets(self) -> None:
        for raw in ("[]", "null", "42", '"text"'):
            with self.assertRaises(CommandError) as ctx:
                parse_add_json(raw)
            self.assertEqual(ctx.exception.code, ErrorCode.INVALID_VALUE)
        with self.assertRaises(CommandError) as ctx:
            parse_add_json("{not json")
        self.assertEqual(ctx.exception.code, ErrorCode.PARSE_ERROR)

        parsed = parse_add_json(
            '{"type":"remote","url":"https://mcp.example.com/mcp",'
            '"headers":{"Authorization":"${ENV:MCP_TOKEN}"},'
            '"auth":{"token_env":"MCP_TOKEN"}}'
        )
        self.assertEqual(parsed["type"], "remote")
        self.assertEqual(parsed["transport"], "remote")

        with self.assertRaises(CommandError) as ctx:
            parse_add_json(
                '{"type":"remote","url":"https://mcp.example.com/mcp",'
                '"headers":{"Authorization":"Bearer plaintext"}}'
            )
        self.assertEqual(ctx.exception.code, ErrorCode.INVALID_VALUE)

        with self.assertRaises(CommandError) as ctx:
            parse_add_json('{"type":"remote","url":"http://insecure.example.com"}')
        self.assertEqual(ctx.exception.code, ErrorCode.INVALID_VALUE)

        with self.assertRaises(CommandError):
            parse_add_json('{"type":"local"}')

    def test_schema_reads_inventory_without_network(self) -> None:
        add_server(self.layout, "catalog", {
            "type": "local",
            "command": "npx",
            "args": ["example-mcp"],
        })
        discover(self.layout, "catalog", catalog=[{
            "name": "lookup",
            "description": "Look something up.",
            "input_schema": {
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
            },
            "returns": {"type": "object"},
            "permissions": ["knowledge.read"],
        }])

        with mock.patch("socket.socket", side_effect=AssertionError("network used")), \
                mock.patch("socket.create_connection",
                           side_effect=AssertionError("network used")):
            info = schema(self.layout, "catalog", "lookup")

        self.assertEqual(info["tool"], "lookup")
        self.assertEqual(info["description"], "Look something up.")
        self.assertEqual(info["required"], ["query"])
        self.assertEqual(info["returns"], {"type": "object"})
        self.assertEqual(info["permissions"], ["knowledge.read"])
        self.assertEqual(info["input_schema"]["properties"]["query"]["type"], "string")

        with self.assertRaises(CommandError) as ctx:
            schema(self.layout, "catalog", "unknown")
        self.assertEqual(ctx.exception.code, ErrorCode.NOT_FOUND)

    def test_delete_server_removes_config_refs_and_policy(self) -> None:
        add_server(self.layout, "github", {
            "type": "remote",
            "url": "https://mcp.github.example/mcp",
        })
        self._set_node_tools(["github", "github.search_repo", "keep_me"])
        policy_path = self.layout.policy_path
        policy = load_yaml(policy_path, default={}) or {}
        policy.setdefault("permissions", {})["mcp"] = {
            "github": "ask",
            "github.search_repo": "allow",
            "other": "deny",
        }
        policy_path.write_text(dump_yaml(policy), encoding="utf-8")

        result = delete_server(self.layout, "github")
        self.assertEqual(result["owners"], ["general/respond"])
        self.assertTrue(result["policy_updated"])
        self.assertIn("abilities/general/nodes/respond/node.yaml", result["touched"])
        self.assertIn("trismind/policy.yaml", result["touched"])
        self.assertEqual(self._node_tools(), ["keep_me"])

        updated_policy = load_yaml(policy_path, default={}) or {}
        self.assertEqual(updated_policy["permissions"]["mcp"],
                         {"other": "deny"})
        self.assertFalse(self.layout.mcp_server_dir("github").exists())

        fresh = ProjectLayout(self.root)
        self.assertNotIn("github", fresh.mcp_names())
        self.assertNotIn("github", fresh.mcp_configs())
        self.assertNotIn("github", [s["name"] for s in list_servers(fresh)])
        report = validate_servers(fresh)
        self.assertTrue(report.ok, [issue.as_line() for issue in report.issues])


if __name__ == "__main__":
    unittest.main()
