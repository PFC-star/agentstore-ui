"""Focused regression checks for fixed Workflow runtime boundaries.

Run:
  python -m devkit.tests.test_workflow_runtime_boundaries
"""

import os
import shutil
import sys
import tempfile
from pathlib import Path


sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import devkit.state as state_mod


STATE_FILE = Path(tempfile.gettempdir()) / "devkit_workflow_runtime_boundaries_state.json"
state_mod.STATE_FILE = STATE_FILE

from devkit.app import DevKitApp


_fails = []


def check(condition, message):
    if condition:
        print(f"  ✓ {message}")
    else:
        print(f"  ✗ FAIL: {message}")
        _fails.append(message)


def fresh_app():
    if STATE_FILE.exists():
        STATE_FILE.unlink()
    root = Path(tempfile.gettempdir()) / "devkit_workflow_runtime_boundaries_project"
    if root.exists():
        shutil.rmtree(root)
    (root / "trismind" / "generated" / "nodes").mkdir(parents=True)
    (root / "trismind" / "generated" / "workflows").mkdir(parents=True)
    (root / "workspace" / "output").mkdir(parents=True)
    (root / "metadata.yaml").write_text(
        "name: workflow-runtime-boundaries\nassembly: trismind/generated/node.yaml\n",
        encoding="utf-8",
    )
    app = DevKitApp()
    app.state.current_project = "workflow-runtime-boundaries"
    app.state.project_path = str(root)
    app.state.current_scope = "page"
    app.state.current_page = "Workflow"
    app.state.current_workflow = None
    app.state.current_node = None
    app.state.pending_object_picker = None
    app.state.pending_workflow_run = None
    app.state.run_state = "idle"
    app.state.run_turn = 0
    app.state.sessions = {}
    app.state.workspaces = {}
    app.state.save()
    return app, root


def write_agent(root: Path, agent_id: str):
    source = root / "nodes" / agent_id / "node.yaml"
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_text(f"id: {agent_id}\n", encoding="utf-8")
    generated = root / "trismind" / "generated" / "nodes" / f"{agent_id}.yaml"
    generated.write_text(f"source: nodes/{agent_id}/node.yaml\n", encoding="utf-8")


def workflow_text(workflow_id: str, *, enabled=True, valid=True):
    budget = "budget:\n  max_tokens: 10000\n  max_cost: 1.00\n" if valid else ""
    return (
        f"id: {workflow_id}\n"
        f"name: {workflow_id.replace('_', ' ').title()}\n"
        "description: Exercise fixed Workflow runtime boundaries.\n"
        "version: 0.1.0\n"
        f"{budget}"
        "steps:\n"
        "  - name: 资料准备\n    node_ref: build_deck\n"
        "  - name: 构建审核\n    node_ref: build_deck\n"
        f"specialized:\n  enabled: {str(enabled).lower()}\n"
    )


def write_workflow(root: Path, workflow_id: str, *, enabled=True, valid=True):
    source = root / "workflows" / workflow_id / "workflow.yaml"
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_text(workflow_text(workflow_id, enabled=enabled, valid=valid), encoding="utf-8")
    generated = root / "trismind" / "generated" / "workflows" / f"{workflow_id}.yaml"
    generated.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    return source, generated


def select_workspace(app, workspace_id: str, mode: str):
    session_id = app.state.new_session()
    app.state.current_workspace = workspace_id
    app.state.workspace_mode = mode
    app.state.workspaces[workspace_id] = {
        "project": app.state.current_project,
        "mode": mode,
        "state": "local",
        "path": f"workspace/{workspace_id}",
        "archived": False,
    }
    app.state.sessions[session_id]["workspace"] = workspace_id
    app.state.save()
    return session_id


def workflow_run_config(session_id: str, workspace_id: str, *, execution: str):
    return {
        "session": session_id,
        "workspace": workspace_id,
        "execution": execution,
        "approval": "confirm",
        "capability": "auto",
        "prompt": "Build and review the travel proposal",
    }


def test_specialized_registry_filters_invalid_and_stale_sources():
    print("\n[TEST] specialized Picker uses valid, current generated Workflows")
    app, root = fresh_app()
    write_agent(root, "build_deck")
    write_workflow(root, "current_specialized")
    stale_source, stale_generated = write_workflow(root, "stale_specialized")
    write_workflow(root, "invalid_specialized", valid=False)
    write_workflow(root, "current_internal", enabled=False)

    stale_mtime = stale_generated.stat().st_mtime_ns + 1_000_000_000
    os.utime(stale_source, ns=(stale_mtime, stale_mtime))

    check(
        app.handler._specialized_workflow_ids() == ["current_specialized"],
        "specialized discovery hides stale, invalid, and disabled Workflow sources",
    )


def test_duplicate_agent_steps_keep_step_identity():
    print("\n[TEST] duplicate Agent refs keep distinct Picker and Context identities")
    app, root = fresh_app()
    write_agent(root, "build_deck")
    write_workflow(root, "repeat_builder")
    app.state.current_workflow = "repeat_builder"

    refs = app.handler._workflow_node_refs("repeat_builder")
    check(
        refs == [("资料准备", "build_deck"), ("构建审核", "build_deck")],
        "Workflow Agent refs preserve every ordered Step even when node_ref repeats",
    )

    app.handler._open_workflow_node_picker("repeat_builder")
    pending_picker = app.state.pending_object_picker or {}
    check(
        len(pending_picker.get("items") or []) == 2
        and len(set(pending_picker.get("items") or [])) == 2
        and list((pending_picker.get("targets") or {}).values()) == ["build_deck", "build_deck"],
        "Workflow Agent Picker uses unique per-Step keys without losing the target Agent",
    )
    app.handler.resolve_pending_object_picker("j")
    app.handler.resolve_pending_object_picker("enter")
    check(
        app.state.current_page == "Node" and app.state.current_node == "build_deck",
        "selecting either repeated Step opens the referenced Agent",
    )

    pending = {
        "workflow_id": "repeat_builder",
        "invocation_id": "wf_repeat_builder_test",
        "prompt": "Build the deck",
        "steps": [
            {"name": "资料准备", "node_ref": "build_deck"},
            {"name": "构建审核", "node_ref": "build_deck"},
        ],
        "budget": {"max_tokens": 10000, "max_cost": 1.0},
        "usage_tokens": 0,
        "usage_cost": 0.0,
        "attempts": {},
        "results": [],
        "artifacts": [],
    }
    app.handler._execute_workflow_step(pending, 0, attempt=1, include_step=True)
    app.handler._execute_workflow_step(pending, 1, attempt=1, include_step=True)
    namespaces = []
    for message in app.stream.messages:
        if not message.op or message.op.op_type != "agent.invocation":
            continue
        namespaces.extend(
            node.value for node in message.op.sections if node.key == "context_namespace"
        )
    check(
        any(".step_1_资料准备." in value for value in namespaces)
        and any(".step_2_构建审核." in value for value in namespaces)
        and len(set(namespaces)) == 2,
        "repeated Agent invocations receive distinct Step-indexed Context namespaces",
    )


def test_readonly_workspace_blocks_before_invocation():
    print("\n[TEST] readonly Workspace blocks Workflow Invocation")
    app, root = fresh_app()
    write_agent(root, "build_deck")
    write_workflow(root, "readonly_block")
    app.state.current_workflow = "readonly_block"
    session_id = select_workspace(app, "ws_readonly", "readonly")

    app.handler._run_workflow(
        "readonly_block",
        "",
        resolved_config=workflow_run_config(session_id, "ws_readonly", execution="continuous"),
    )

    check(
        not any(message.op and message.op.op_type == "workflow.invocation" for message in app.stream.messages),
        "readonly gate runs before the Workflow Invocation event",
    )
    check(
        app.state.pending_workflow_run is None
        and app.state.run_state == "idle"
        and app.state.current_page == "Workflow",
        "blocked Workflow Run does not enter Run scope or leave pending execution state",
    )


def test_debug_stop_records_cancelled_turn_and_handoff():
    print("\n[TEST] debug Stop records a cancelled terminal turn")
    app, root = fresh_app()
    write_agent(root, "build_deck")
    write_workflow(root, "debug_stop")
    app.state.current_workflow = "debug_stop"
    session_id = select_workspace(app, "ws_debug", "versioned")
    initial_context = app.state.sessions[session_id]["context_pct"]
    initial_turn = app.state.run_turn

    app.handler._run_workflow(
        "debug_stop",
        "",
        resolved_config=workflow_run_config(session_id, "ws_debug", execution="debug"),
    )
    check(
        (app.state.pending_workflow_run or {}).get("stage") == "debug",
        "Step debug pauses after the first Agent Step",
    )
    temporary_artifacts = list((app.state.pending_workflow_run or {}).get("artifacts") or [])
    app.handler.resolve_pending_workflow_run("stop")

    op_types = [message.op.op_type for message in app.stream.messages if message.op]
    session = app.state.sessions[session_id]
    check(
        "workflow.cancelled" in op_types and "turn.completed" in op_types,
        "Stop emits Workflow cancellation and turn terminal events",
    )
    check(
        session.get("status") == "cancelled"
        and "cancelled by developer" in session.get("workflow_summary", ""),
        "Session records the cancelled status and Workflow summary",
    )
    check(
        temporary_artifacts
        and session.get("workflow_temporary_artifacts") == temporary_artifacts
        and session.get("workflow_outputs") == {},
        "candidate Artifacts remain temporary and no Workflow output is published",
    )
    check(
        session.get("cost") == 0.03 and session.get("context_pct", 0) > initial_context,
        "Stop settles consumed cost and accumulated Context",
    )
    check(
        app.state.run_turn == initial_turn + 1
        and app.state.pending_workflow_run is None
        and app.state.current_invocation is None
        and app.state.run_kind == "main"
        and app.state.run_state == "waiting_prompt"
        and app.state.current_scope == "run",
        "cancelled Workflow advances the turn and safely hands control to the main Agent",
    )


def test_bundled_demo_exposes_workflow_mode():
    print("\n[TEST] 打开 bundled demo（travel-ppt-agent）恢复专项处理 workflow 模式")
    import io, contextlib
    from devkit.app import DevKitApp
    if STATE_FILE.exists():
        STATE_FILE.unlink()
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        app = DevKitApp()
        app.dispatch("/open travel-ppt-agent")
    ids = app.handler._specialized_workflow_ids()
    cycle = app.handler._mode_cycle()
    check(cycle[0] == "auto", "模式循环以 auto 打头")
    check(len(ids) >= 1, "至少有一个专项 workflow（专项处理模式回归）")
    check("deck_production" in ids, "deck_production 专项 workflow 可切入")


def main():
    print("=" * 72)
    print("Workflow runtime boundary checks")
    print("=" * 72)
    test_specialized_registry_filters_invalid_and_stale_sources()
    test_bundled_demo_exposes_workflow_mode()
    test_duplicate_agent_steps_keep_step_identity()
    test_readonly_workspace_blocks_before_invocation()
    test_debug_stop_records_cancelled_turn_and_handoff()
    if _fails:
        print(f"\n{len(_fails)} failure(s):")
        for failure in _fails:
            print(f"  - {failure}")
        raise SystemExit(1)
    print("\nAll Workflow runtime boundary checks passed.")


if __name__ == "__main__":
    main()
