"""Focused checks for the canonical Subagent source and isolated-run contract.

Run:
  python -m devkit.tests.test_agent_contract
"""

import os
import shutil
import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import devkit.state as state_mod

state_mod.STATE_FILE = Path(tempfile.gettempdir()) / "devkit_agent_contract_test_state.json"
if state_mod.STATE_FILE.exists():
    state_mod.STATE_FILE.unlink()

from devkit.app import DevKitApp
from devkit.style import strip_ansi
from devkit.ui.stream import render_plan
from devkit.ui.waterfall import render_op


_fails = []


def check(condition, message):
    if condition:
        print(f"  ✓ {message}")
    else:
        print(f"  ✗ FAIL: {message}")
        _fails.append(message)


def all_text(app):
    lines = []
    for message in app.stream.messages:
        if message.op:
            lines.append(render_op(message.op))
        elif message.plan:
            lines.append(render_plan(message.plan))
        elif message.text:
            lines.append(message.text)
    return strip_ansi("\n".join(lines))


def fresh_app(suffix):
    root = Path(tempfile.gettempdir()) / f"devkit_agent_contract_{suffix}"
    if root.exists():
        shutil.rmtree(root)
    (root / "trismind" / "generated").mkdir(parents=True)
    (root / "workspace" / "temp").mkdir(parents=True)
    (root / "workspace" / "output").mkdir(parents=True)
    (root / "metadata.yaml").write_text(
        "name: agent-contract-test\nassembly: trismind/generated/agent.yaml\n",
        encoding="utf-8",
    )
    (root / "trismind" / "policy.yaml").write_text(
        "version: 1\n"
        "default: auto_permissions\n"
        "capability_permissions:\n"
        "  workspace.write: allow\n"
        "  content.publish: user_confirm\n"
        "  workspace.delete: deny\n"
        "network:\n"
        "  default: deny\n"
        "  allow_hosts: [docs.example.test]\n",
        encoding="utf-8",
    )
    app = DevKitApp()
    app.state.current_project = "agent-contract-test"
    app.state.project_path = str(root)
    app.state.current_scope = "page"
    app.state.current_page = "Agent"
    app.state.current_agent = None
    app.state.current_workflow = None
    app.state.current_session = None
    app.state.current_workspace = None
    app.state.sessions = {}
    app.state.workspaces = {}
    app.state.pending_agent_run = None
    app.state.pending_workflow_run = None
    app.state.pending_object_picker = None
    app.state.run_state = "idle"
    app.state.save()
    return app, root


def create_agent(app, agent_id="proposal_writer"):
    app.handler._agent_new(agent_id)
    return Path(app.state.project_path) / "agents" / agent_id


def load_yaml(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def write_yaml(path, data):
    path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")


def test_canonical_scaffold_and_optional_requirements():
    print("\n[TEST] canonical Agent scaffold and optional requirements")
    app, _ = fresh_app("scaffold")
    agent_root = create_agent(app)
    definition = load_yaml(agent_root / "agent.yaml")
    policy = load_yaml(agent_root / "policy.yaml")

    check(definition["prompt"] == "prompts/system.md", "prompt is a relative path string")
    check(definition["requirements"] == "prompts/requirements.md", "requirements is a path string")
    check(definition["dod"] == "prompts/dod.md" and definition["policy"] == "policy.yaml",
          "DoD and Policy are relative path strings")
    check(all(isinstance(definition[key], list) for key in ("skills", "tools", "knowledge")),
          "resource fields are canonical lists")
    check(policy.get("version") == 1 and "execution" in policy and "parameters" in policy["model"],
          "Policy uses the documented model/execution shape")
    valid, errors = app.handler._validate_agent("proposal_writer", emit=False)
    check(valid, f"fresh canonical Agent validates: {errors}")

    definition.pop("requirements")
    write_yaml(agent_root / "agent.yaml", definition)
    (agent_root / "prompts" / "requirements.md").unlink()
    valid, errors = app.handler._validate_agent("proposal_writer", emit=False)
    check(valid, f"requirements and its file are both optional: {errors}")


def test_resource_refs_sources_and_containment():
    print("\n[TEST] declared shared/private resources and source containment")
    app, root = fresh_app("resources")
    agent_root = create_agent(app)
    (root / "skills" / "storytelling").mkdir(parents=True)
    (root / "skills" / "storytelling" / "SKILL.md").write_text("# Shared skill\n", encoding="utf-8")
    (root / "tools" / "web_search").mkdir(parents=True)
    (root / "tools" / "web_search" / "tool.py").write_text("def run():\n    return None\n", encoding="utf-8")
    (root / "knowledge").mkdir(parents=True)
    (root / "knowledge" / "travel_policy.md").write_text("# Policy\n", encoding="utf-8")
    (agent_root / "skills" / "client_story").mkdir(parents=True)
    (agent_root / "skills" / "client_story" / "SKILL.md").write_text("# Private skill\n", encoding="utf-8")
    (agent_root / "tools" / "render_deck").mkdir(parents=True)
    (agent_root / "tools" / "render_deck" / "tool.py").write_text("def run():\n    return None\n", encoding="utf-8")
    (agent_root / "tools" / "render_deck" / "tool.yaml").write_text(
        "id: render_deck\nhooks: {}\n", encoding="utf-8"
    )
    (agent_root / "knowledge" / "brand").mkdir(parents=True)
    (agent_root / "knowledge" / "brand" / "rules.md").write_text("# Brand\n", encoding="utf-8")

    definition_path = agent_root / "agent.yaml"
    definition = load_yaml(definition_path)
    definition["skills"] = [
        {"ref": "storytelling"},
        {"source": "skills/client_story/SKILL.md"},
    ]
    definition["tools"] = [
        {"ref": "web_search"},
        {"source": "tools/render_deck/tool.py"},
    ]
    definition["knowledge"] = [
        {"ref": "travel_policy"},
        {"source": "knowledge/brand/"},
    ]
    write_yaml(definition_path, definition)
    valid, errors = app.handler._validate_agent("proposal_writer", emit=False)
    check(valid, f"declared ref/source resources validate: {errors}")

    definition["skills"][0] = {"ref": "storytelling", "source": "skills/client_story/SKILL.md"}
    write_yaml(definition_path, definition)
    valid, errors = app.handler._validate_agent("proposal_writer", emit=False)
    check(not valid and any("exactly one of ref or source" in item for item in errors),
          "a resource entry cannot contain both ref and source")

    definition["skills"][0] = {"ref": "storytelling"}
    definition["knowledge"][1] = {"source": "../outside/"}
    write_yaml(definition_path, definition)
    valid, errors = app.handler._validate_agent("proposal_writer", emit=False)
    check(not valid and any("must stay inside" in item for item in errors),
          "private sources cannot escape the Agent directory")


def test_policy_ceiling_and_legacy_fixture_compatibility():
    print("\n[TEST] Agent Policy ceiling and narrow legacy compatibility")
    app, _ = fresh_app("policy")
    agent_root = create_agent(app)
    policy_path = agent_root / "policy.yaml"
    policy = load_yaml(policy_path)
    policy["permissions"] = {
        "capability_permissions": {
            "content.publish": "allow",
            "workspace.delete": "allow",
        },
        "network": {"default": "allow"},
    }
    write_yaml(policy_path, policy)
    valid, errors = app.handler._validate_agent("proposal_writer", emit=False)
    check(not valid and sum("widens project policy" in item for item in errors) >= 3,
          "Agent Policy cannot relax approval, deny, or network restrictions")

    policy["permissions"] = {
        "capability_permissions": {
            "content.publish": "deny",
            "workspace.write": "user_confirm",
        },
        "network": {"default": "deny", "allow_hosts": ["docs.example.test"]},
    }
    write_yaml(policy_path, policy)
    valid, errors = app.handler._validate_agent("proposal_writer", emit=False)
    check(valid, f"Agent Policy may narrow project permissions: {errors}")

    definition_path = agent_root / "agent.yaml"
    definition = load_yaml(definition_path)
    for field in ("prompt", "requirements", "dod", "policy"):
        definition[field] = {"source": definition[field]}
    definition["skills"] = {"shared_refs": [], "private_source": "skills/"}
    definition["tools"] = {"shared_refs": [], "private_source": "tools/"}
    definition["knowledge"] = {"shared_refs": [], "private_source": "knowledge/"}
    write_yaml(definition_path, definition)
    policy_path.write_text(
        "model:\n  provider: anthropic\n  id: legacy-fixture-model\n"
        "limits:\n  max_turns: 4\n  timeout: 60s\n"
        "permissions:\n  inherit_project: true\n  network: inherit\n  workspace_write: true\n",
        encoding="utf-8",
    )
    valid, errors = app.handler._validate_agent("proposal_writer", emit=False)
    check(valid, f"previous scaffold shape remains readable for existing fixtures: {errors}")


def test_isolated_question_scope_and_cancellation():
    print("\n[TEST] isolated Agent question cannot escape into developer commands")
    app, _ = fresh_app("isolated")
    create_agent(app)
    app.handler._sync_agent_assembly("proposal_writer", emit=False)
    sessions_before = dict(app.state.sessions)
    workspaces_before = dict(app.state.workspaces)

    app.dispatch('run "[ask] draft only after receiving the city"')
    check(app.state.pending_agent_run is not None and app.state.run_state == "waiting_user",
          "Agent-initiated question enters the isolated waiting state")
    app.dispatch("/workflow")
    check(app.state.pending_agent_run is not None and app.state.current_page == "Agent",
          "slash commands cannot leave an Agent that is waiting for an answer")
    check("agent.command.blocked" in all_text(app), "blocked slash command explains the valid choices")

    app.dispatch("/cancel")
    check(app.state.pending_agent_run is None and app.state.run_state == "idle",
          "explicit cancellation ends the isolated invocation")
    check(app.state.current_page == "Agent" and app.state.current_agent == "proposal_writer",
          "cancellation returns to the same Agent page")
    check(app.state.sessions == sessions_before and app.state.workspaces == workspaces_before,
          "isolated wait/cancel never creates a Session or Workspace")

    app.dispatch('run "[ask] draft only after receiving the city"')
    app.dispatch("Tokyo")
    check(app.state.pending_agent_run is None and app.state.run_state == "idle",
          "an answer resumes and completes the one-shot Agent invocation")
    check("agent.final_response" in all_text(app), "answer path returns the normal Agent final response")


if __name__ == "__main__":
    test_canonical_scaffold_and_optional_requirements()
    test_resource_refs_sources_and_containment()
    test_policy_ceiling_and_legacy_fixture_compatibility()
    test_isolated_question_scope_and_cancellation()
    if _fails:
        print(f"\n{len(_fails)} failure(s)")
        raise SystemExit(1)
    print("\nAll Agent contract checks passed.")
