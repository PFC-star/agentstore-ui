"""Headless checks for Subagent and Workflow developer CLI flows.

Run:
  python -m devkit.tests.test_workflow_cli
"""

import os
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import devkit.state as state_mod

state_mod.STATE_FILE = Path(tempfile.gettempdir()) / "devkit_workflow_cli_test_state.json"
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
    for message in app.stream.messages:
        if message.op:
            lines.append(render_op(message.op))
        elif message.plan:
            lines.append(render_plan(message.plan))
        elif message.text:
            lines.append(message.text)
    return strip_ansi("\n".join(lines))


def delta_text(app, start):
    lines = []
    for message in app.stream.messages[start:]:
        if message.op:
            lines.append(render_op(message.op))
        elif message.text:
            lines.append(message.text)
    return strip_ansi("\n".join(lines))


def fresh_app():
    root = Path(tempfile.gettempdir()) / "devkit_workflow_cli_project"
    if root.exists():
        shutil.rmtree(root)
    (root / "trismind" / "generated").mkdir(parents=True)
    (root / "workspace" / "temp").mkdir(parents=True)
    (root / "workspace" / "output").mkdir(parents=True)
    (root / "metadata.yaml").write_text(
        "name: travel-ppt-agent\nassembly: trismind/generated/node.yaml\n",
        encoding="utf-8",
    )
    (root / "trismind" / "config.yaml").write_text(
        "run:\n  default_plan_control: none\n  default_capability_tier: auto\n"
        "  default_workspace_mode: versioned\n",
        encoding="utf-8",
    )
    (root / "trismind" / "policy.yaml").write_text(
        "network:\n  default: deny\ncapability_permissions:\n  workspace.write: allow\n",
        encoding="utf-8",
    )
    app = DevKitApp()
    app.state.current_project = "travel-ppt-agent"
    app.state.project_path = str(root)
    app.state.current_scope = "project"
    app.state.current_page = "Project"
    app.state.current_session = None
    app.state.current_workspace = None
    app.state.current_node = None
    app.state.current_workflow = None
    app.state.page_stack = []
    app.state.pending_object_picker = None
    app.state.pending_node_run = None
    app.state.pending_workflow_run = None
    app.state.run_state = "idle"
    app.state.save()
    return app, root


def select_new_agent(app, agent_id):
    if app.state.current_scope == "page":
        app.dispatch("back")
    app.dispatch("/node")
    app.dispatch("New Node")
    app.dispatch(f"new {agent_id}")


def select_new_workflow(app, workflow_id):
    if app.state.current_scope == "page":
        app.dispatch("back")
    app.dispatch("/workflow")
    app.dispatch("New Workflow")
    app.dispatch(f"new {workflow_id}")


def test_agent_developer_flow():
    print("\n[TEST] Agent control page, resources, validation, sync and tmp run")
    app, root = fresh_app()

    app.dispatch("/help")
    text = all_text(app)
    check("agent" in text and "workflow" in text, "project help exposes Agent and Workflow controls")

    select_new_agent(app, "create_deck_proposal")
    agent_root = root / "nodes" / "create_deck_proposal"
    for rel in (
        "node.yaml",
        "prompts/system.md",
        "prompts/requirements.md",
        "prompts/dod.md",
    ):
        check((agent_root / rel).exists(), f"Agent scaffold writes {rel}")
    check(not (agent_root / "policy.yaml").exists(),
          "Agent scaffold no longer writes a separate policy.yaml (inlined into node.yaml)")
    check(app._prompt_label() == "Node(create_deck_proposal)", "Agent detail has an object prompt label")

    before = len(app.stream.messages)
    app.dispatch("edit")
    check("Usage: edit <source>" in delta_text(app, before), "Agent edit requires a direct source and never opens a Picker")
    before = len(app.stream.messages)
    app.dispatch("edit ../metadata.yaml")
    check("agent.edit.rejected" in delta_text(app, before) and app.state.current_page == "Node",
          "Agent edit rejects paths outside the selected Agent source tree")

    app.dispatch("requirements")
    check(app.state.current_page == "Editor", "requirements directly opens the requirements prompt")
    app.handler._quit_editor_if_clean()
    check(app.state.current_page == "Node" and app.state.current_node == "create_deck_proposal",
          "Editor returns to the originating Agent")

    app.dispatch("tool")
    check(app.state.current_page == "Tool", "Agent tool directly enters the reusable Tool control page")
    check((app.state.resource_owner or {}).get("agent") == "create_deck_proposal",
          "Tool page is scoped to the selected Agent")
    app.dispatch("new render_deck")
    check((agent_root / "tools" / "render_deck" / "tool.py").exists(),
          "Agent Tool uses the Agent-private resource root")
    tool_sidecar = agent_root / "tools" / "render_deck" / "tool.yaml"
    check(tool_sidecar.exists(), "Agent-private Tool scaffold includes the Hook sidecar")
    tool_sidecar.write_text(
        "id: render_deck\nname: Render deck\ndescription: Render a PPTX.\n"
        "capabilities: []\ntimeout: 60s\nretryable: false\n"
        "hooks:\n"
        "  PreToolUse:\n"
        "    - type: command\n      command: ./hooks/check-render-input.sh\n      async: false\n"
        "  PostToolUse:\n"
        "    - type: http\n      url: https://hooks.example.test/rendered\n      async: true\n"
        "  PostToolUseFailure: []\n",
        encoding="utf-8",
    )
    before = len(app.stream.messages)
    app.dispatch("validate render_deck")
    check("Hooks use PreToolUse/PostToolUse/PostToolUseFailure" in delta_text(app, before),
          "Agent Tool validate accepts command/http Hook sidecars")
    app.dispatch("back")
    check(app.state.current_page == "Node" and app.state.current_node == "create_deck_proposal",
          "Tool back restores the Agent page")

    app.dispatch("validate")
    check("agent.validate" in all_text(app), "Agent validate checks the current source assembly")
    definition_file = agent_root / "node.yaml"
    definition_text = definition_file.read_text(encoding="utf-8")
    definition_file.write_text(
        definition_text.replace("skills: []\n", "skills:\n  - source: ../skills/escapes/SKILL.md\n"),
        encoding="utf-8",
    )
    valid, errors = app.handler._validate_node("create_deck_proposal", emit=False)
    check(not valid and any("source must stay inside" in item for item in errors),
          "Agent validation rejects private resource paths outside its source tree")
    definition_file.write_text(definition_text, encoding="utf-8")
    app.dispatch("sync")
    generated = root / "trismind" / "generated" / "nodes" / "create_deck_proposal.yaml"
    check(generated.exists(), "Agent sync writes a generated Agent assembly")

    system_prompt = agent_root / "prompts" / "system.md"
    system_prompt.write_text(system_prompt.read_text(encoding="utf-8") + "\nUpdated after sync.\n", encoding="utf-8")
    before = len(app.stream.messages)
    app.dispatch('run "This must not use a stale Agent assembly"')
    check("generated Agent assembly is missing or stale" in delta_text(app, before),
          "Agent run blocks when any Agent source changed after sync")
    app.dispatch("sync")

    sessions_before = dict(app.state.sessions)
    workspaces_before = dict(app.state.workspaces)
    before = len(app.stream.messages)
    app.dispatch("run")
    # doc 14 §6 / G7 / K1：node run 不带 prompt 直接用代表性 Context 起隔离试跑（node→op 两级）
    check(app.state.run_kind == "node" and app.state.run_state == "waiting_prompt",
          "Agent run without prompt starts an isolated node demo run")
    text = all_text(app)
    check("node-run.completed" in text and "create_deck_proposal" in text,
          "isolated node run emits a node→op Waterfall and terminal event")
    check("initial prompt" in text and "tool.file_reader" in text,
          "isolated node run shows the demo prompt and private Tool op")
    check(app.state.sessions == sessions_before and app.state.workspaces == workspaces_before,
          "Agent run does not select or mutate Session and Workspace")
    # 继续敲纯文本 = 用新 Context 再跑一次该 node（不进入多轮 append）
    # 注意：node demo 每次重跑会 stream.clear()，故断言全量文本而非增量
    app.dispatch("Draft a 12-slide Tokyo and Kyoto proposal")
    check("node-run.completed" in all_text(app)
          and app.state.run_kind == "node" and app.state.current_page == "Node",
          "follow-up prompt re-runs the isolated node instead of entering a multi-turn Run")


def test_workflow_developer_and_run_flow():
    print("\n[TEST] Workflow control page, Agent jump, continuous and debug run")
    app, root = fresh_app()
    for agent_id in ("prepare_trip_context", "create_deck_proposal", "build_and_review_deck"):
        select_new_agent(app, agent_id)
        app.dispatch("sync")
        app.dispatch("back")

    select_new_workflow(app, "deck_production")
    workflow_file = root / "workflows" / "deck_production.yaml"
    scaffold = workflow_file.read_text(encoding="utf-8")
    check("input_description:" not in scaffold and "outputs:" not in scaffold,
          "Workflow scaffold omits the removed input_description and outputs fields")
    check("specialized:\n  enabled: false" in scaffold,
          "Workflow scaffold declares specialized Picker visibility")
    workflow_file.write_text(
        "id: deck_production\n"
        "name: Deck production\n"
        "description: Build a reviewed travel proposal.\n"
        "version: 0.1.0\n"
        "budget:\n  max_tokens: 50000\n  max_cost: 4.00\n"
        "steps:\n"
        "  - name: Prepare trip context\n    node_ref: prepare_trip_context\n"
        "  - name: Create deck proposal\n    node_ref: create_deck_proposal\n"
        "  - name: Build and review deck\n    node_ref: build_and_review_deck\n"
        "specialized:\n  enabled: true\n",
        encoding="utf-8",
    )

    app.dispatch("agent")
    check("Workflow Agent picker" in all_text(app), "Workflow agent opens a referenced-Agent Picker")
    app.dispatch("esc")
    check(app.state.current_page == "Workflow" and app.state.current_workflow == "deck_production",
          "Workflow Agent Picker cancel returns to the originating Workflow")
    app.dispatch("agent")
    app.dispatch("create_deck_proposal")
    check(app.state.current_page == "Node" and app.state.current_node == "create_deck_proposal",
          "Workflow Agent selection enters the referenced Agent")
    app.dispatch("back")
    check(app.state.current_page == "Workflow" and app.state.current_workflow == "deck_production",
          "Agent back returns to the originating Workflow")

    app.dispatch("validate")
    check("workflow.validate" in all_text(app), "Workflow validate checks refs, order and budget")
    app.dispatch("sync")
    generated = root / "trismind" / "generated" / "workflows" / "deck_production.yaml"
    check(generated.exists(), "Workflow sync writes a generated Workflow assembly")

    # Project Run starts in automatic mode, then /mode can select a fixed
    # specialized Workflow for exactly one ordinary-text turn.
    app.dispatch("back")
    app.dispatch("/run --session new --workspace new")
    # doc 14 F2：新 session 会清空旧瀑布流，故 setup 回显从头开始读
    setup_text = all_text(app)
    check(app.state.run_structure == "automatic" and app.state.selected_workflow is None,
          "project Run setup resets inherited structure state to automatic")
    # N1：/run setup 不再在瀑布流打印 specialized 列表提示；specialized 选择改由 /mode 发现
    check("structure      automatic" in setup_text,
          "project Run setup reports automatic structure")
    check("deck_production" in app.handler._specialized_workflow_ids(),
          "registered specialized Workflow is available via /mode")
    app.dispatch("/mode")
    app.dispatch("set workflow=deck_production")
    check((app.state.pending_mode or {}).get("run_structure") == "specialized"
          and (app.state.pending_mode or {}).get("selected_workflow") == "deck_production",
          "Run Mode picker binds the selected specialized Workflow")
    app.dispatch("Enter")
    check(app.state.run_structure == "specialized" and app.state.plan_control == "none",
          "applying specialized mode disables Plan for the fixed first turn")
    before = len(app.stream.messages)
    app.dispatch("--keep-title Build the proposal through the specialized Workflow")
    specialized_text = delta_text(app, before)
    check("workflow.invocation" in specialized_text and "deck_production" in specialized_text,
          "the next ordinary project-Run prompt invokes the selected fixed Workflow")
    check("--keep-title Build the proposal" in specialized_text,
          "specialized handoff preserves a prompt beginning with dashes as ordinary input")
    check(not any(message.plan for message in app.stream.messages[before:]),
          "specialized project-Run execution never creates a Plan panel")
    # N9：specialized workflow 运行默认进入调试模式（debug），需开发者 Run to end 收尾
    check((app.state.pending_workflow_run or {}).get("stage") == "debug",
          "specialized run defaults into step-debug mode")
    app.dispatch("Run to end")
    check(app.state.run_structure == "automatic" and app.state.selected_workflow is None
          and app.state.run_state == "waiting_prompt",
          "specialized completion hands the same Session back to the main Agent in automatic mode")
    invocation_count = all_text(app).count("workflow.invocation")
    app.dispatch("Summarize the specialized result")
    check(all_text(app).count("workflow.invocation") == invocation_count,
          "the second project-Run prompt does not replay the one-shot Workflow")

    app.state.run_state = "idle"
    app.state.current_scope = "page"
    app.state.current_page = "Workflow"
    app.state.current_workflow = "deck_production"
    app.state.save()

    before = len(app.stream.messages)
    app.dispatch('run --session new --workspace new --execution continuous "Build the 12-slide proposal"')
    first_run = delta_text(app, before)
    run_ops = [m.op for m in app.stream.messages[before:] if m.op]
    run_types = {op.op_type for op in run_ops}
    # N11：workflow 专项瀑布流第一层级就是 node（去掉 workflow.step 中文步骤层），层级更少
    for label in ("workflow.invocation", "workflow.completed"):
        check(label in first_run, f"continuous Workflow Waterfall includes {label}")
    for op_type in ("agent.invocation", "tool_call"):
        check(op_type in run_types,
              f"continuous Workflow Waterfall includes {op_type} op")
    check("workflow.step" not in run_types,
          "Workflow Waterfall drops the workflow.step layer (node is the first level)")
    # node(depth0) → tool/final_response(depth1)；仅 headers 用到 depth2
    step_run_ops = [op for op in run_ops
                    if op.op_type in ("agent.invocation", "tool_call", "agent.final_response")]
    step_depths = {op.depth for op in step_run_ops}
    check(step_depths.issubset({0, 1}),
          "Workflow Waterfall node/tool hierarchy is node(0)→tool(1)")
    check(app.state.run_state == "waiting_prompt" and app.state.current_scope == "run",
          "Workflow completion remains in the reusable main Run session")
    # outputs were removed from the schema; Run falls back to runtime summary + all artifacts.
    selected_outputs = app.state.sessions[app.state.current_session].get("workflow_outputs", {})
    check("runtime_summary" in selected_outputs and "artifacts" in selected_outputs
          and "reviewed_deck" not in selected_outputs,
          "Workflow Run declares no selectors; defaults to runtime summary and artifacts")
    workflow_count = all_text(app).count("workflow.invocation")
    app.dispatch("Explain the review result")
    check(all_text(app).count("workflow.invocation") == workflow_count,
          "second-turn text is handled by the main Agent without replaying Workflow")
    check("╌" in all_text(app), "second turn reuses the existing multi-turn Run path (doc 14 淡分隔线)")

    app.state.run_state = "idle"
    app.state.current_scope = "page"
    app.state.current_page = "Workflow"
    app.state.current_workflow = "deck_production"
    app.state.save()
    before = len(app.stream.messages)
    app.dispatch('run --execution debug "Debug deck production"')
    check(app.state.pending_workflow_run is not None, "debug run pauses after the first Step")
    app.dispatch("Re-run current Step")
    rerun_ops = [m.op for m in app.stream.messages[before:] if m.op]
    # N11：re-run 以递增 attempt 重跑当前 node（attempt 存入 agent.invocation 的 section）
    def _op_attempt(op):
        for n in op.sections:
            if n.key == "attempt":
                return n.value
        return None
    check(any(op.op_type == "agent.invocation" and _op_attempt(op) == "2" for op in rerun_ops),
          "re-run creates a new Attempt (attempt=2) for the current node")
    app.dispatch("Continue")
    app.dispatch("Run to end")
    check(app.state.pending_workflow_run is None and app.state.run_state == "waiting_prompt",
          "Run to end completes the fixed Workflow and returns to main Run input")

    # Omitting both execution mode and prompt must complete the shared
    # Session/Workspace setup without synthesizing a Workflow input.
    app.state.run_state = "idle"
    app.state.current_scope = "page"
    app.state.current_page = "Workflow"
    app.state.current_workflow = "deck_production"
    app.state.save()
    before = len(app.stream.messages)
    app.dispatch("run --session new --workspace new")
    setup_text = delta_text(app, before)
    check((app.state.pending_workflow_run or {}).get("stage") == "execution_mode",
          "Workflow Run without --execution opens Execution control")
    check("连续执行" in setup_text and "单步调试" in setup_text,
          "Execution control presents continuous and step-debug choices")
    check("workflow.invocation" not in setup_text,
          "Workflow setup does not start an Invocation before mode and prompt are accepted")
    app.dispatch("Step debug")
    check((app.state.pending_workflow_run or {}).get("stage") == "waiting_prompt",
          "mode selection without an inline prompt enters the Workflow prompt wait")
    check(app.state.run_state == "waiting_prompt" and app._prompt_label().startswith("run:sess_"),
          "Workflow prompt wait uses the shared run:<session> scope")
    before_prompt = len(app.stream.messages)
    app.dispatch("Build the proposal from the mounted Workspace")
    prompt_text = delta_text(app, before_prompt)
    check("workflow.prompt.accepted" in prompt_text and "workflow.invocation" in prompt_text,
          "first ordinary Run text becomes the fixed Workflow Invocation input")
    check((app.state.pending_workflow_run or {}).get("stage") == "debug",
          "the selected Step debug mode governs the first Workflow turn")
    check(not any(message.plan for message in app.stream.messages[before_prompt:]),
          "fixed Workflow first turn does not create a Plan panel")
    app.dispatch("Run to end")

    # An inline prompt skips the prompt wait, but not the execution choice.
    app.state.run_state = "idle"
    app.state.current_scope = "page"
    app.state.current_page = "Workflow"
    app.state.current_workflow = "deck_production"
    app.state.save()
    before = len(app.stream.messages)
    app.dispatch('run --session new --workspace new "Run after choosing execution mode"')
    check((app.state.pending_workflow_run or {}).get("stage") == "execution_mode",
          "inline Workflow input still waits for an explicit execution-mode choice")
    check("workflow.invocation" not in delta_text(app, before),
          "inline input is not executed while Execution control is open")
    app.dispatch("Continuous")
    check(app.state.pending_workflow_run is None and app.state.run_state == "waiting_prompt",
          "Continuous selection executes the fixed Workflow and hands the Session to main Agent")
    invocation_count = all_text(app).count("workflow.invocation")
    app.dispatch("Summarize the Workflow output")
    check(all_text(app).count("workflow.invocation") == invocation_count,
          "post-Workflow ordinary text remains a main-Agent turn after interactive setup")

    app.state.run_state = "idle"
    app.state.current_scope = "page"
    app.state.current_page = "Workflow"
    app.state.current_workflow = "deck_production"
    app.state.save()
    workflow_text = workflow_file.read_text(encoding="utf-8")
    workflow_file.write_text(workflow_text.replace("max_tokens: 50000", "max_tokens: 1000"), encoding="utf-8")
    app.dispatch("sync")
    before = len(app.stream.messages)
    app.dispatch('run --session new --workspace new --execution continuous "Exercise shared budget"')
    budget_text = delta_text(app, before)
    check("workflow.failed" in budget_text and "workflow_budget_exceeded" in budget_text,
          "Workflow Run stops before a Step that would exceed the shared chain budget")
    check(app.state.sessions[app.state.current_session].get("status") == "failed"
          and app.state.run_state == "waiting_prompt",
          "budget failure preserves the Session and hands control back to the main Agent")

    app.dispatch("/mode")
    app.dispatch("set workflow=deck_production")
    app.dispatch("Enter")
    before = len(app.stream.messages)
    app.dispatch("Run the low-budget specialized chain")
    specialized_failure = delta_text(app, before)
    check("workflow.failed" in specialized_failure and app.state.run_structure == "automatic"
          and app.state.selected_workflow is None,
          "a failed one-shot specialized Workflow also restores automatic mode")
    invocation_count = all_text(app).count("workflow.invocation")
    app.dispatch("Explain why the specialized run failed")
    check(all_text(app).count("workflow.invocation") == invocation_count,
          "a main-Agent follow-up after specialized failure cannot replay the Workflow")

    build_dir = root / ".trismind" / "builds"
    build_dir.mkdir(parents=True, exist_ok=True)
    manifest = build_dir / "manifest.yaml"
    manifest.write_text("project: travel-ppt-agent\n", encoding="utf-8")
    package = build_dir / "travel-ppt-agent.zip"
    app.handler._write_build_package(root, package, manifest)
    with zipfile.ZipFile(package) as archive:
        names = set(archive.namelist())
    check("nodes/create_deck_proposal/node.yaml" in names,
          "project package includes Subagent source trees")
    check("workflows/deck_production.yaml" in names,
          "project package includes Workflow source trees")


def test_reference_safe_remove():
    print("\n[TEST] referenced Agent removal is blocked")
    app, root = fresh_app()
    select_new_agent(app, "prepare_trip_context")
    app.dispatch("back")
    select_new_workflow(app, "material_prepare")
    workflow_file = root / "workflows" / "material_prepare.yaml"
    workflow_file.write_text(
        "id: material_prepare\nname: Material prepare\ndescription: Prepare sources.\nversion: 0.1.0\n"
        "budget:\n  max_tokens: 10000\n  max_cost: 1.00\n"
        "steps:\n  - name: Prepare material\n    node_ref: prepare_trip_context\n"
        "specialized:\n  enabled: false\n",
        encoding="utf-8",
    )
    app.dispatch("back")
    app.dispatch("/node")
    app.dispatch("prepare_trip_context")
    app.dispatch("remove")
    check("agent.remove.blocked" in all_text(app) and "material_prepare" in all_text(app),
          "Agent removal reports Workflow references and preserves the source")
    check((root / "nodes" / "prepare_trip_context").exists(), "blocked removal leaves Agent files intact")


def test_object_picker_switch_and_duplicate_resolution():
    print("\n[TEST] object list Picker switching and duplicate new resolution")
    app, root = fresh_app()

    select_new_agent(app, "proposal_writer")
    select_new_agent(app, "proposal_reviewer")
    # doc 14 K5：list = 纯展示（不进 picker）；switch 才进选择
    app.dispatch("list")
    check(app.state.pending_object_picker is None
          and app._prompt_label() == "Node(proposal_reviewer)",
          "Agent list 纯展示当前节点，不开 picker")
    app.dispatch("switch")
    check(app.state.pending_object_picker is not None,
          "Agent switch 打开选择 Picker")
    app.dispatch("proposal_writer")
    check(app.state.current_page == "Node" and app.state.current_node == "proposal_writer",
          "switch 选择直接切到目标 Agent")
    app.dispatch("switch")
    app.dispatch("esc")
    check(app.state.current_scope == "page" and app.state.current_page == "Node"
          and app.state.current_node == "proposal_writer",
          "switch Esc 保留当前 Agent 对象页")

    # Object pages no longer accept `new`; creating a duplicate happens via /agent → New.
    before = len(app.stream.messages)
    app.dispatch("new proposal_writer")
    blocked = delta_text(app, before)
    check("agent.new.unavailable" in blocked,
          "object-page new is blocked; new only on the /agent picker")

    app.dispatch("back")
    before = len(app.stream.messages)
    app.dispatch("/node")
    app.dispatch("New Node")
    app.dispatch("proposal_writer")
    conflict = delta_text(app, before)
    check("Open existing" in conflict and "Rename" in conflict
          and "Cancel" in conflict and "Replace" not in conflict,
          "duplicate Agent new offers Open existing, Rename and Cancel without Replace")
    app.dispatch("cancel")
    check((root / "nodes" / "proposal_writer" / "node.yaml").exists(),
          "duplicate Agent Cancel keeps the existing source")
    app.dispatch("/node")
    app.dispatch("New Node")
    app.dispatch("proposal_writer")
    app.dispatch("rename")
    check(app.state.current_node == "proposal_writer_2"
          and (root / "nodes" / "proposal_writer_2" / "node.yaml").exists(),
          "duplicate Agent Rename creates the next available source and selects it")
    app.dispatch("back")
    app.dispatch("/node")
    app.dispatch("New Node")
    app.dispatch("proposal_writer")
    app.dispatch("Open existing")
    check(app.state.current_node == "proposal_writer",
          "duplicate Agent Open existing switches to the existing object")

    app.dispatch("back")
    app.dispatch("/node")
    app.dispatch("esc")
    check(app.state.current_scope == "project" and app.state.current_page == "Project"
          and app.state.current_node is None,
          "project /agent Picker Esc still returns to Project")

    select_new_workflow(app, "deck_delivery")
    select_new_workflow(app, "deck_production")
    # Workflow object-page `list` shows this Workflow's ordered Agent nodes (read-only),
    # it does not open a switch Picker. Switching Workflows goes through /workflow.
    workflow_file = root / "workflows" / "deck_production.yaml"
    workflow_file.write_text(
        "id: deck_production\nname: Deck production\ndescription: d\nversion: 0.1.0\n"
        "budget:\n  max_tokens: 50000\n  max_cost: 4.00\n"
        "steps:\n  - name: 资料准备\n    node_ref: prepare_trip_context\n"
        "  - name: 方案生成\n    node_ref: create_deck_proposal\n"
        "specialized:\n  enabled: true\n",
        encoding="utf-8",
    )
    before = len(app.stream.messages)
    app.dispatch("list")
    nodes = delta_text(app, before)
    check(app.state.pending_object_picker is None
          and "workflow.agents" in nodes and "资料准备" in nodes and "方案生成" in nodes,
          "Workflow list shows this Workflow's ordered Agent nodes, not a switch Picker")
    check(app.state.current_scope == "page" and app.state.current_page == "Workflow"
          and app.state.current_workflow == "deck_production",
          "Workflow list keeps the current Workflow object page")

    app.dispatch("back")
    before = len(app.stream.messages)
    app.dispatch("/workflow")
    app.dispatch("New Workflow")
    app.dispatch("deck_production")
    conflict = delta_text(app, before)
    check("Open existing" in conflict and "Rename" in conflict
          and "Cancel" in conflict and "Replace" not in conflict,
          "duplicate Workflow new offers Open existing, Rename and Cancel without Replace")
    app.dispatch("cancel")
    check((root / "workflows" / "deck_production.yaml").exists(),
          "duplicate Workflow Cancel keeps the existing source")
    app.dispatch("/workflow")
    app.dispatch("New Workflow")
    app.dispatch("deck_production")
    app.dispatch("rename")
    check(app.state.current_workflow == "deck_production_2"
          and (root / "workflows" / "deck_production_2.yaml").exists(),
          "duplicate Workflow Rename creates the next available source and selects it")
    app.dispatch("back")
    app.dispatch("/workflow")
    app.dispatch("New Workflow")
    app.dispatch("deck_production")
    app.dispatch("open")
    check(app.state.current_workflow == "deck_production",
          "duplicate Workflow Open existing switches to the existing object")

    app.dispatch("back")
    app.dispatch("/workflow")
    app.dispatch("esc")
    check(app.state.current_scope == "project" and app.state.current_page == "Project"
          and app.state.current_workflow is None,
          "project /workflow Picker Esc still returns to Project")


def test_workflow_schema_contract():
    print("\n[TEST] canonical Workflow schema validation")
    app, root = fresh_app()
    for agent_id in ("prepare_trip_context", "deliver_deck"):
        select_new_agent(app, agent_id)
        app.dispatch("back")
    select_new_workflow(app, "schema_contract")
    workflow_file = root / "workflows" / "schema_contract.yaml"

    def write_contract(*, second_name="Deliver deck", specialized="true",
                        extra=""):
        workflow_file.write_text(
            "id: schema_contract\n"
            "name: Schema contract\n"
            "description: Exercise the canonical Workflow fields.\n"
            "version: 0.1.0\n"
            "budget:\n  max_tokens: 10000\n  max_cost: 1.00\n"
            "steps:\n"
            "  - name: Prepare context\n    node_ref: prepare_trip_context\n"
            f"  - name: {second_name}\n    node_ref: deliver_deck\n"
            f"{extra}"
            f"specialized:\n  enabled: {specialized}\n",
            encoding="utf-8",
        )

    write_contract()
    valid, errors = app.handler._validate_workflow("schema_contract", emit=False)
    check(valid and not errors,
          "canonical linear Workflow (id/name/desc/version/budget/steps/specialized) passes")

    write_contract(second_name="Prepare context")
    valid, errors = app.handler._validate_workflow("schema_contract", emit=False)
    check(not valid and any("steps[2].name must be unique" in item for item in errors),
          "duplicate user-visible Step names are rejected")

    write_contract(extra="input_description: legacy free-form input.\n")
    valid, errors = app.handler._validate_workflow("schema_contract", emit=False)
    check(not valid and any("unsupported Workflow fields (removed)" in item for item in errors),
          "removed input_description field is rejected")

    write_contract(extra="outputs:\n  - name: delivery\n    from_step: Deliver deck\n    select: artifacts\n")
    valid, errors = app.handler._validate_workflow("schema_contract", emit=False)
    check(not valid and any("unsupported Workflow fields (removed)" in item for item in errors),
          "removed outputs field is rejected")

    write_contract(specialized='"true"')
    valid, errors = app.handler._validate_workflow("schema_contract", emit=False)
    check(not valid and any("specialized.enabled must be a boolean" in item for item in errors),
          "specialized.enabled rejects string booleans")


def main():
    print("=" * 68)
    print("Subagent and Workflow developer CLI checks")
    print("=" * 68)
    test_agent_developer_flow()
    test_workflow_developer_and_run_flow()
    test_reference_safe_remove()
    test_object_picker_switch_and_duplicate_resolution()
    test_workflow_schema_contract()
    if _fails:
        print(f"\n{len(_fails)} failure(s):")
        for failure in _fails:
            print(f"  - {failure}")
        raise SystemExit(1)
    print("\nAll Subagent and Workflow CLI checks passed.")


if __name__ == "__main__":
    main()
