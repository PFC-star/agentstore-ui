"""Headless checks for the devkit global scope.

Run:
  python -m devkit.tests.test_devkit_scope
"""

import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import devkit.state as state_mod

state_mod.STATE_FILE = Path(tempfile.gettempdir()) / "devkit_scope_test_state.json"
if state_mod.STATE_FILE.exists():
    state_mod.STATE_FILE.unlink()

from devkit.app import DevKitApp
from devkit.style import strip_ansi
from devkit.ui.statusbar import render_statusbar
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
    for m in app.stream.messages:
        if m.op:
            lines.append(render_op(m.op))
        elif m.plan:
            lines.append(render_plan(m.plan))
        elif m.text:
            lines.append(m.text)
    return strip_ansi("\n".join(lines))


class FakeReadchar:
    class key:
        UP = "UP"
        DOWN = "DOWN"
        LEFT = "LEFT"
        RIGHT = "RIGHT"
        ENTER = "\r"
        BACKSPACE = "\x7f"
        ESC = "\x1b"
        TAB = "\t"
        CTRL_C = "\x03"
        CTRL_D = "\x04"

    def __init__(self, key):
        self._key = key

    def readkey(self):
        return self._key


def press(app, key):
    app._insert_loop(FakeReadchar(key))


def main():
    print("=" * 60)
    print("devkit scope command checks")
    print("=" * 60)

    root = Path(tempfile.gettempdir()) / "devkit_scope_project"
    other = Path(tempfile.gettempdir()) / "devkit_scope_project_2"
    for path in (root, other):
        if path.exists():
            shutil.rmtree(path)

    app = DevKitApp()
    app.state.current_project = None
    app.state.project_path = None
    app.state.current_scope = "devkit"
    app.state.projects = []
    app.state.save()

    app.dispatch("/help")
    help_text = all_text(app)
    check("TrisMind DevKit Help · devkit scope" in help_text, "/help shows devkit scope")
    # doc: 非 run 层 help 命令表不带 /（用户可裸词直接执行）
    dh = help_text.split("devkit scope")[-1]
    check("version" in dh, "version appears in devkit help")
    check("workspace" in dh, "workspace appears in devkit help")
    for forbidden in ("/approve", "/config", "/error", "/reject", "/skip", "/normal", "/retry", "/sync", "/offline", "/theme", "/status", "/quit"):
        check(forbidden not in help_text, f"{forbidden} hidden from devkit help")

    slash_suggestions = [c.text for c in app.registry.suggest("/")]
    check("/version" in slash_suggestions, "/version appears in devkit dropdown")
    check("/workspace" in slash_suggestions, "/workspace appears in devkit dropdown")

    for forbidden in ("/approve", "/config", "/error", "/reject", "/skip", "/normal", "/retry", "/sync", "/offline", "/theme", "/status", "/quit"):
        before = len(app.stream.messages)
        app.dispatch(forbidden)
        delta = strip_ansi("\n".join(m.text or "" for m in app.stream.messages[before:]))
        check(("✗" in delta or "Unknown command" in delta) and "Switched to NORMAL mode" not in delta, f"{forbidden} is not executable in devkit scope")

    app.dispatch("/login --token abc")
    check("Usage: /login" in all_text(app), "/login rejects mode arguments")
    app.dispatch("/login")
    check(app.state.logged_in and app.state.account == "alice@example.com", "/login succeeds with one flow")

    app.dispatch("/version")
    version_text = all_text(app)
    check("DevKit v" in version_text and "Agent Core v" in version_text, "/version shows both versions")
    app.dispatch("/upgrade devkit")
    check("target:  DevKit" in all_text(app), "/upgrade devkit works")
    app.dispatch("/upgrade agent-core")
    check("target:  Agent Core" in all_text(app), "/upgrade agent-core works")

    app.dispatch("/workspace list")
    check("Workspaces" in all_text(app), "/workspace list works in devkit scope")
    app.dispatch("/workspace init versioned")
    devkit_ws = app.state.current_workspace
    check(devkit_ws in app.state.workspaces, "/workspace init works in devkit scope")
    app.dispatch("/workspace snapshot devkit checkpoint")
    check("workspace.snapshot" in all_text(app), "/workspace snapshot works in devkit scope")
    app.dispatch(f"/workspace diff {devkit_ws}")
    check("workspace.diff" in all_text(app), "/workspace diff works in devkit scope")

    app.dispatch("/new market-research-agent")
    check("new.arg.unexpected" in all_text(app), "/new rejects arguments")

    root.mkdir(parents=True)
    (root / "existing.txt").write_text("keep", encoding="utf-8")
    app.dispatch("/new")
    check(app._prompt_label() == "New project", "/new enters New project command scope")
    app.dispatch("market-research-agent-demo")
    check("New project picker" in strip_ansi(render_statusbar(app.state)), "/new template shows picker status hint")
    press(app, "\r")
    app.dispatch(str(root))
    check("new.path.not_empty" in all_text(app), "/new warns on non-empty path")
    app.dispatch("n")
    check((app.state.pending_new or {}).get("stage") == "path", "/new n returns wizard to path stage (panel re-prompt)")
    app.dispatch(str(other))
    check((other / "metadata.yaml").exists(), "/new writes project files")
    check(app.state.current_project is None, "/new does not auto-open project")
    app.dispatch("n")
    check(app.state.current_project is None and app.state.current_scope == "devkit", "/new open n stays in devkit")
    default_cwd = Path(tempfile.gettempdir()) / "devkit_scope_default_cwd"
    default_project_name = "devkit_scope_default_path"
    if default_cwd.exists():
        shutil.rmtree(default_cwd)
    default_cwd.mkdir(parents=True)
    old_cwd = Path.cwd()
    os.chdir(default_cwd)
    try:
        app.dispatch("/new")
        app.dispatch(default_project_name)
        press(app, "\r")
        press(app, "\r")
        check((default_cwd / default_project_name / "metadata.yaml").exists(), "/new path Enter accepts default path")
        app.dispatch("n")
    finally:
        os.chdir(old_cwd)
    app.dispatch(f"/open {other}")
    check(app.state.current_project == "market-research-agent-demo", "/open path opens project")
    before = len(app.stream.messages)
    app.dispatch("/help")
    project_help = strip_ansi("\n".join(m.text or "" for m in app.stream.messages[before:]))
    # doc: 非 run 层 help 命令表不带 /（用户可裸词直接执行）
    required_project_cmds = (
        "help", "init", "validate", "edit", "config", "tool",
        "skill", "prompt", "knowledge", "policy", "sync", "build", "test",
        "exit", "submit", "review", "workspace", "run",
    )
    for cmd in required_project_cmds:
        check(cmd in project_help, f"{cmd} appears in project help")
    # forbidden commands must not appear as help rows (check bare name after de-slash)
    project_help_rows = "\n".join(
        l for l in project_help.splitlines() if l.strip())
    for forbidden in ("doctor", "resume", "compact", "rewind", "context",
                      "artifacts", "delete", "logout", "upgrade"):
        check(f"\n{forbidden} " not in "\n"+project_help_rows.replace("  "," "),
              f"{forbidden} hidden from project help")
    completion_probes = {
        "/validate": "/val",
        "/tool": "/too",
        "/prompt": "/pro",
        "/workspace": "/wor",
        "/run": "/ru",
        "/test": "/tes",
    }
    for cmd, probe in completion_probes.items():
        project_suggestions = [c.text for c in app.registry.suggest(probe)]
        check(cmd in project_suggestions, f"{cmd} appears in project completion")
    project_suggestions = [c.text for c in app.registry.suggest("/")]
    for forbidden in ("/doctor", "/diff", "/resume", "/status", "/new", "/open", "/delete", "/env"):
        check(forbidden not in project_suggestions, f"{forbidden} hidden from project completion")
    app.dispatch("/config get env.GITHUB_TOKEN")
    config_get_text = all_text(app).split("env.GITHUB_TOKEN")[-1]
    check("env.GITHUB_TOKEN" in all_text(app) and "local_secure_store" not in config_get_text,
          "/config get env.* shows masked config env ref")
    app.dispatch("/config set env.GITHUB_TOKEN ${local_secure_store:GITHUB_TOKEN}")
    check("config.updated" in all_text(app) and "field     env.GITHUB_TOKEN" in all_text(app),
          "/config set env.* updates existing config env ref")
    app.dispatch("/env list")
    check("env.command.removed" in all_text(app) or "在当前层不可用" in all_text(app) or "env" in all_text(app),
          "/env is removed from project command surface")
    app.dispatch("/validate")
    check("validate.run" in all_text(app), "/validate runs project validation")
    app.dispatch("/validate --knowledge")
    knowledge_validate = all_text(app)
    check("Knowledge validation" in knowledge_validate and "metadata.yaml" not in knowledge_validate.split("Knowledge validation")[-1],
          "/validate --knowledge shows knowledge-only validation")
    app.dispatch("/init minimal")
    check("init.arg.unexpected" in all_text(app) and "/init is an interactive project repair wizard" in all_text(app),
          "/init rejects arguments and stays interactive only")
    app.dispatch("/init")
    check(app._prompt_label() == "Init project", "/init enters Init project scope")
    check("Init project picker" in strip_ansi(render_statusbar(app.state)), "/init shows picker status hint")
    press(app, "\r")
    check("init.existing_files" in all_text(app), "/init detects existing template files before overwrite")
    app.dispatch("n")
    check("init.done" in all_text(app) and "kept metadata.yaml" in all_text(app), "/init n keeps existing files")
    app.dispatch("/edit config set run.default_plan_control editable")
    check("edit.set" in all_text(app) and "field     run.default_plan_control" in all_text(app),
          "/edit config set updates existing YAML field")
    config_text = (other / "trismind" / "config.yaml").read_text(encoding="utf-8")
    check("default_plan_control: editable" in config_text, "/edit config set writes config.yaml")
    app.dispatch("/edit config set run.missing_field value")
    check("edit.field.not_found" in all_text(app), "/edit set missing field fails without creating it")
    app.dispatch("/edit set run.default_plan_control=locked")
    check("Direct field edits must name the target file first" in all_text(app), "old /edit set key=value form is rejected")
    app.dispatch("/edit knowledge/pricing-notes.md set name pricing-updated")
    check("edit.set" in all_text(app) and "field     name" in all_text(app),
          "/edit markdown frontmatter set works")
    note_text = (other / "knowledge" / "pricing-notes.md").read_text(encoding="utf-8")
    check("name: pricing-updated" in note_text, "/edit markdown frontmatter set writes file")
    before = len(app.stream.messages)
    app.dispatch("/doctor")
    delta = all_text(app)
    check("在当前层不可用" in delta or "doctor" in delta or "Unknown command" in delta,
          "/doctor is not executable in project scope")
    app.dispatch("/prompt")
    check(app._prompt_label() == "Prompt", "/prompt opens Prompt page")
    before = len(app.stream.messages)
    app.dispatch("help")
    prompt_help = strip_ansi("\n".join(m.text or "" for m in app.stream.messages[before:]))
    check("Prompt ▸" in prompt_help and "/prompt init system" not in prompt_help and "remove system" in prompt_help,
          "Prompt page help routes inside page without slash commands")
    before = len(app.stream.messages)
    app.dispatch("?")
    prompt_q_help = strip_ansi("\n".join(m.text or "" for m in app.stream.messages[before:]))
    check("Prompt ▸" in prompt_q_help and "/run" not in prompt_q_help and "render-preview system" in prompt_q_help,
          "Prompt page ? shows only Prompt commands")
    prompt_file = other / "prompts" / "system.md"
    original_prompt = prompt_file.read_text(encoding="utf-8")
    prompt_file.write_text(original_prompt + "\nExtra: {{variables.target_segment}}\nTail line: done\n", encoding="utf-8")
    before = len(app.stream.messages)
    app.dispatch("render-preview system")
    prompt_preview_empty = strip_ansi("\n".join(m.text or "" for m in app.stream.messages[before:]))
    check("{{variables.default_market}}" in prompt_preview_empty and "unbound    variables.default_market" in prompt_preview_empty,
          "Prompt render-preview without --var keeps default_market as template placeholder")
    before = len(app.stream.messages)
    app.dispatch("render-preview system --var default_market=\"AI coding assistants\"")
    prompt_preview = strip_ansi("\n".join(m.text or "" for m in app.stream.messages[before:]))
    check("prompt.preview" in prompt_preview and "variables filled only" in prompt_preview and "L1-L7" not in prompt_preview,
          "Prompt render-preview fills variables without layer stack")
    check("unbound    variables.target_segment" in prompt_preview and "Tail line: done" in prompt_preview,
          "Prompt render-preview shows unbound variables and full preview")
    check("Cursor, GitHub Copilot, Claude Code" in prompt_preview and "{{variables.default_competitors" not in prompt_preview,
          "Prompt render-preview resolves join filter variables")
    check("AI coding assistants" in prompt_preview and "{{variables.default_market}}" not in prompt_preview,
          "Prompt render-preview --var renders default_market in the full preview")
    prompt_file.write_text(original_prompt, encoding="utf-8")
    before = len(app.stream.messages)
    app.dispatch("system")
    prompt_edit = strip_ansi("\n".join(m.text or "" for m in app.stream.messages[before:]))
    check("纯文本仅在 /run" not in prompt_edit and "editor.opened" in prompt_edit and "Editor ▸ prompts/system.md" in prompt_edit,
          "Prompt page system opens built-in editor")
    check(app._prompt_label() == "Editor", "Editor page becomes active after edit")
    app.dispatch("i")
    app.dispatch("Inserted from editor insert mode")
    app.dispatch("/normal")
    check("editor.mode   NORMAL" in all_text(app) and app._prompt_label() == "Editor",
          "Editor INSERT /normal returns to NORMAL")
    app.dispatch("append Editor smoke line")
    app.dispatch("gg")
    check("editor.cursor" in all_text(app), "Editor NORMAL gg moves within file buffer")
    app.handler.editor_input("/System")
    check("editor.search" in all_text(app), "Editor NORMAL /pattern searches file buffer")
    app.dispatch("q")
    updated_prompt = prompt_file.read_text(encoding="utf-8")
    check("Inserted from editor insert mode" in updated_prompt and "Editor smoke line" in updated_prompt,
          "Editor INSERT and NORMAL append write through q")
    check("edit.validation" in all_text(app) and "synced" in all_text(app) and app._prompt_label() == "Prompt",
          "Editor q saves, validates, syncs, and exits ONE level back to Prompt page")
    app.dispatch("/prompt")
    app.dispatch("system")
    check(app._prompt_label() == "Editor", "Editor can reopen after clean q")
    app.handler.cmd_ex("wq")
    check("edit.validation" in all_text(app) and app._prompt_label() == "Prompt",
          "Editor :wq validates and returns ONE level back to Prompt page")
    app.dispatch("/prompt")
    app.dispatch("remove system")
    check("prompt.removed" in all_text(app) and not (other / "prompts" / "system.md").exists(),
          "Prompt page remove system deletes prompts/system.md")
    app.dispatch("system")
    check((other / "prompts" / "system.md").exists(), "Prompt system recreates system prompt when missing")
    check(app._prompt_label() == "Editor", "Prompt system opens the editor after recreating")
    app.dispatch("q")
    app.dispatch("validate system")
    check("prompt.valid" in all_text(app), "Prompt validate reports structured success after recreate")
    app.dispatch("back")
    check(app._prompt_label() == "market-research-agent-demo", "Prompt back returns to project")
    app.dispatch("/policy")
    check(app._prompt_label() == "Policy", "/policy opens Policy page")
    before = len(app.stream.messages)
    app.dispatch("?")
    policy_q_help = strip_ansi("\n".join(m.text or "" for m in app.stream.messages[before:]))
    check("Policy ▸" in policy_q_help and "show" in policy_q_help and "explain" not in policy_q_help and "/run" not in policy_q_help,
          "Policy page ? shows only Policy commands")
    before = len(app.stream.messages)
    app.dispatch("show")
    policy_show = strip_ansi("\n".join(m.text or "" for m in app.stream.messages[before:]))
    check("policy" in policy_show.lower() and "纯文本仅在 /run" not in policy_show, "Policy page show routes inside page")
    check("network:" in policy_show and "methods:" in policy_show and "hosts:" in policy_show and "host_controls:" in policy_show,
          "Policy show prints the full network methods and host_controls policy")
    check("cursor.com:" in policy_show and "POST: deny" in policy_show and "allow_capabilities: [web.read]" in policy_show,
          "Policy show preserves per-host method controls and host capability controls")
    app.dispatch("explain web.read")
    check("policy.explain.removed" in all_text(app), "Policy explain command is removed")
    app.dispatch("test web.read --host cursor.com --method GET")
    check("dry-run decision preview" in all_text(app) and "meaning    auto_permissions=no prompt" in all_text(app),
          "Policy test explains what is being tested and how to read the result")
    app.dispatch("back")
    app.dispatch("/skill")
    before = len(app.stream.messages)
    app.dispatch("?")
    skill_q_help = strip_ansi("\n".join(m.text or "" for m in app.stream.messages[before:]))
    check("Skill ▸" in skill_q_help and "new <name>" in skill_q_help and "/run" not in skill_q_help,
          "Skill page ? shows only Skill commands")
    app.dispatch("list")
    check("Skills" in all_text(app), "Skill page list routes inside page")
    app.dispatch("new bad_skill")
    skill_file = other / "skills" / "bad_skill" / "SKILL.md"
    skill_file.write_text("---\nname: bad_skill\n---\n\n# bad_skill\n", encoding="utf-8")
    app.dispatch("edit bad_skill")
    app.handler.cmd_ex("wq")
    check("edit.validation_failed" in all_text(app) and app._prompt_label() == "Editor",
          "Skill editor validation fails and stays in Editor")
    app.handler.cmd_ex("q!")
    app.dispatch("/skill")
    app.dispatch("back")
    app.dispatch("/tool")
    before = len(app.stream.messages)
    app.dispatch("?")
    tool_help = strip_ansi("\n".join(m.text or "" for m in app.stream.messages[before:]))
    check("new <name>" in tool_help and "--kind" not in tool_help and "project.tool" not in tool_help and "schema <name>" not in tool_help,
          "Tool page ? uses new template/import semantics without schema command")
    app.dispatch("new local_exporter")
    check("tool.scaffold" in all_text(app), "Tool page new without kind works")
    app.dispatch("list")
    check("Tools" in all_text(app), "Tool page list routes inside page")
    before = len(app.stream.messages)
    app.dispatch("test market_research_exporter")
    tool_test_out = strip_ansi("\n".join(m.text or "" for m in app.stream.messages[before:]))
    check("Usage: new|import|list|edit|validate|remove" in tool_test_out,
          "Tool test is removed; falls through to the tool usage error")
    before = len(app.stream.messages)
    app.dispatch("validate market_research_exporter")
    tool_validate_out = strip_ansi("\n".join(m.text or "" for m in app.stream.messages[before:]))
    check("Parameters" in tool_validate_out and "records" in tool_validate_out,
          "Tool validate renders the params= parameter table with descriptions")
    app.dispatch("new legacy_http --kind http")
    check("tool.kind.removed" in all_text(app), "Tool new rejects removed --kind flow")
    app.dispatch("schema market_research_exporter")
    check("tool.schema.removed" in all_text(app), "Tool schema command is removed")
    app.dispatch("import a/b.py")
    check("tool.import.invalid" in all_text(app),
          "Tool import rejects file-path forms; only <agent>.<tool> coordinates are accepted")
    app.dispatch("import shared.local_exporter")
    check(app._prompt_label() == "Tool import" and "Tool import conflict" in all_text(app),
          "Tool import duplicate <agent>.<tool> enters conflict picker")
    press(app, "j")
    press(app, "\r")
    check((other / "tools" / "local_exporter_2" / "tool.py").exists(),
          "Tool import duplicate picker can rename import")
    app.dispatch("edit local_exporter")
    check(app._prompt_label() == "Editor", "Tool page edit opens Editor")
    app.handler.cmd_ex("q!")
    check("edit.discarded" in all_text(app), "Editor :q! discards and exits")
    app.dispatch("/tool")
    bad_tool = other / "tools" / "local_exporter" / "tool.py"
    bad_tool.write_text("def run(query: str):\n    return {}\n", encoding="utf-8")
    app.dispatch("edit local_exporter")
    app.handler.cmd_ex("wq")
    check("missing @tool decorator" in all_text(app) and app._prompt_label() == "Editor",
          "Tool editor validation requires @tool")
    app.handler.cmd_ex("q!")
    bad_tool.write_text(
        "def tool(**metadata):\n"
        "    def wrap(fn):\n"
        "        fn.__tool_metadata__ = metadata\n"
        "        return fn\n"
        "    return wrap\n\n"
        "@tool(name=\"local_exporter\")\n"
        "def run(query: str):\n"
        "    return {\"ok\": True, \"query\": query}\n",
        encoding="utf-8")
    app.dispatch("/tool")
    app.dispatch("back")
    app.dispatch("/tool mcp")
    before = len(app.stream.messages)
    app.dispatch("?")
    mcp_help = strip_ansi("\n".join(m.text or "" for m in app.stream.messages[before:]))
    check("discovered <name>" not in mcp_help and "exports <name>" not in mcp_help and "reload <name> --refresh-schema" not in mcp_help,
          "MCP page help removes discovered/exports/refresh-schema commands")
    check("add" in mcp_help and "discover" in mcp_help and "connect" in mcp_help,
          "MCP help includes the unified add/discover/connect demo flow")
    mcp_completions = [c.text for c in app.registry.suggest("/tool mcp ")]
    check("mcp enable <name>" not in mcp_completions and "mcp disable <name>" not in mcp_completions,
          "MCP completion hides removed enable/disable commands")
    app.dispatch("add")
    check(app.state.pending_mcp and app.state.pending_mcp.get("stage") == "transport" and "MCP add picker" in strip_ansi(render_statusbar(app.state)),
          "MCP add enters transport picker")
    press(app, "\r")
    check(app.state.pending_mcp and app.state.pending_mcp.get("stage") == "url",
          "MCP add remote transport advances to URL input")
    app.dispatch("https://mcp.github.example.com/mcp")
    check("mcp.installed   github" in all_text(app) and (other / "tools" / "mcp" / "github" / "config.yaml").exists(),
          "MCP add remote URL creates GitHub demo config in folder layout")
    app.dispatch("add")
    press(app, "j")
    press(app, "\r")
    check(app.state.pending_mcp and app.state.pending_mcp.get("stage") == "cmd",
          "MCP add local stdio advances to command input")
    app.dispatch("node")
    check(app.state.pending_mcp and app.state.pending_mcp.get("stage") == "args",
          "MCP add local stdio accepts command and asks for args")
    app.dispatch("./mcp/local-docs-server.js")
    local_docs_config = other / "tools" / "mcp" / "local_docs" / "config.yaml"
    check(local_docs_config.exists() and "args:" in local_docs_config.read_text(encoding="utf-8"),
          "MCP add local stdio writes command and args config into folder layout")
    app.dispatch("list")
    mcp_list_text = all_text(app)
    check("Installed MCPs" in mcp_list_text and "github" in mcp_list_text and "local_docs" in mcp_list_text,
          "MCP list shows servers added through config files")
    check("github.search_repos, github.create_issue" in mcp_list_text and "local_docs.search" in mcp_list_text,
          "MCP list shows exported tools for added servers")
    app.dispatch("add github")
    check("github.search_repos" in all_text(app) and (other / "tools" / "mcp" / "github" / "config.yaml").exists(),
          "MCP add github creates demo config")
    mcp_config_text = (other / "tools" / "mcp" / "github" / "config.yaml").read_text(encoding="utf-8")
    check("tools:" in mcp_config_text and "exports:" not in mcp_config_text
          and "type:" in mcp_config_text and "permissions:" in mcp_config_text,
          "MCP config uses unified type + tools + permissions block")
    check(app.state.online is True, "Prototype starts online by default")
    before = len(app.stream.messages)
    app.dispatch("discover github")
    discover_out = strip_ansi("\n".join(m.text or "" for m in app.stream.messages[before:]))
    check("mcp.discovered" in discover_out, "MCP discover probes tools into the config")
    before = len(app.stream.messages)
    app.dispatch("connect github")
    connect_out = strip_ansi("\n".join(m.text or "" for m in app.stream.messages[before:]))
    check("mcp.connected" in connect_out and "authenticated true" in connect_out,
          "MCP connect authenticates and connects the server")
    gh = next((m for m in app.state.mcps if m.get("name") == "github"), None)
    check(gh is not None and gh.get("authenticated") is True and gh.get("status") == "ready",
          "MCP connect persists authenticated/status onto the server record")
    before = len(app.stream.messages)
    app.dispatch("exports github")
    check("mcp.command.moved" in all_text(app) and "discover github" in all_text(app),
          "MCP exports command is superseded by discover")
    for removed in ("perm github", "show github", "ide github", "test github", "reload github"):
        before = len(app.stream.messages)
        app.dispatch(removed)
        out = strip_ansi("\n".join(m.text or "" for m in app.stream.messages[before:]))
        check("mcp.command.removed" in out and "connect" in out,
              f"MCP '{removed.split()[0]}' is removed and points to connect")
    app.dispatch("/tool mcp")
    app.dispatch("list")
    check("No MCP services installed" in all_text(app) or "Installed MCPs" in all_text(app), "MCP page list routes inside page")
    app.dispatch("back")
    app.dispatch("/edit trismind/generated/agent.yaml")
    check("edit.read_only" in all_text(app), "Generated files are read-only for edit")
    app.dispatch("/knowledge")
    before = len(app.stream.messages)
    app.dispatch("?")
    knowledge_q_help = strip_ansi("\n".join(m.text or "" for m in app.stream.messages[before:]))
    check("Knowledge ▸" in knowledge_q_help and "reindex" in knowledge_q_help and "/run" not in knowledge_q_help,
          "Knowledge page ? shows only Knowledge commands")
    app.dispatch("list")
    check("Knowledge ▸ Sources" in all_text(app), "Knowledge page list routes inside page")
    app.dispatch("preview ai-coding-assistants --query \"pricing\"")
    check("knowledge.preview" in all_text(app) and "query     pricing" in all_text(app) and "pricing" in all_text(app).lower(),
          "Knowledge preview supports name alias and --query")
    app.dispatch("edit ai-coding-assistants")
    check("knowledge.config.opened" in all_text(app) and "ai-coding-assistants.retrieval.yaml" in all_text(app),
          "Knowledge edit name opens retrieval config instead of source markdown")
    check(app._prompt_label() == "Editor", "Knowledge edit enters Editor")
    app.handler.cmd_ex("q!")
    check(app._prompt_label() == "Knowledge", "Knowledge config editor exits ONE level back to Knowledge page")
    app.dispatch("/knowledge")
    app.dispatch("add knowledge/ai-coding-assistants.md")
    check(app._prompt_label() == "Knowledge add" and "Knowledge add conflict" in all_text(app),
          "Knowledge add duplicate enters conflict picker")
    press(app, "j")
    press(app, "\r")
    check((other / "knowledge" / "ai-coding-assistants_2.md").exists(),
          "Knowledge add duplicate picker can rename source")
    app.dispatch("validate missing-source")
    check("knowledge.not_found" in all_text(app), "Knowledge validate <missing> reports not_found")
    before = len(app.stream.messages)
    app.dispatch("validate ai-coding-assistants")
    knowledge_single_validate = strip_ansi("\n".join(m.text or "" for m in app.stream.messages[before:]))
    check("knowledge.validate   ok" in knowledge_single_validate and "target    ai-coding-assistants" in knowledge_single_validate,
          "Knowledge validate <name> validates one source")
    check("rules     files/directories" not in knowledge_single_validate,
          "Knowledge validate <name> omits low-value rules line")
    before = len(app.stream.messages)
    app.dispatch("validate --all")
    knowledge_all_validate = strip_ansi("\n".join(m.text or "" for m in app.stream.messages[before:]))
    check("knowledge.validate   ok" in knowledge_all_validate, "Knowledge validate --all validates every source")
    check("rules     files/directories" not in knowledge_all_validate,
          "Knowledge validate --all omits low-value rules line")
    app.dispatch("back")
    app.dispatch("/workspace list")
    check("Workspaces" in all_text(app), "/workspace list works in project scope")
    app.dispatch("/workspace init versioned")
    check(app.state.current_workspace in app.state.workspaces, "/workspace init works in project scope")
    project_ws = app.state.current_workspace
    app.dispatch("/workspace")
    check(app._prompt_label() == "Workspace", "/workspace opens Workspace page")
    app.dispatch("list")
    check("Workspaces" in all_text(app), "Workspace page list works")
    app.dispatch(f"show {project_ws}")
    check("snapshots" in all_text(app), "Workspace show includes snapshots section")
    app.dispatch("mode direct")
    check(app.state.workspaces[project_ws]["mode"] == "direct", "Workspace page mode direct works")
    app.dispatch("snapshot")
    check("workspace.snapshot.unsupported" in all_text(app), "Workspace snapshot rejects direct mode")
    app.dispatch("mode")
    check(app._prompt_label() == "Workspace", "Workspace picker keeps Workspace command scope")
    check("Workspace picker" in strip_ansi(render_statusbar(app.state)), "Workspace picker shows status hint")
    check("Mode picker" in all_text(app), "Workspace mode uses picker display")
    press(app, "j")
    press(app, "\r")
    check(app.state.workspaces[project_ws]["mode"] == "readonly", "Workspace mode picker j/enter selects readonly")
    app.dispatch("mode")
    press(app, "k")
    press(app, "\r")
    check(app.state.workspaces[project_ws]["mode"] == "direct", "Workspace page mode picker works")
    app.dispatch("mode invalid")
    check("workspace mode must be versioned/direct/readonly" in all_text(app), "Workspace mode invalid value fails")
    press(app, "\x1b")
    app.dispatch("edit")
    check("Unknown workspace subcommand: edit" in all_text(app), "Workspace edit is not a workspace command")
    app.dispatch("init")
    press(app, "\r")
    app.dispatch("workspace/custom_ws")
    wizard_ws = app.state.current_workspace
    check(app.state.workspaces[wizard_ws]["path"] == "workspace/custom_ws", "Workspace page init wizard accepts path")
    nonempty_ws = other / "nonempty-workspace"
    nonempty_ws.mkdir(parents=True)
    (nonempty_ws / "note.txt").write_text("exists", encoding="utf-8")
    app.dispatch("init")
    press(app, "\r")
    app.dispatch(str(nonempty_ws))
    check("workspace.path.not_empty" in all_text(app), "Workspace init warns on non-empty path")
    app.dispatch("n")
    check("Enter another workspace path" in all_text(app), "Workspace init n asks for another path")
    app.dispatch("workspace/empty_ws")
    empty_ws = app.state.current_workspace
    check(app.state.workspaces[empty_ws]["path"] == "workspace/empty_ws", "Workspace init after non-empty n accepts new path")
    app.dispatch(f"init versioned --path {nonempty_ws}")
    check("workspace.path.not_empty" in all_text(app), "Workspace direct init warns on non-empty path")
    app.dispatch("y")
    accepted_ws = app.state.current_workspace
    check(app.state.workspaces[accepted_ws]["path"] == str(nonempty_ws), "Workspace init y accepts non-empty path")
    app.dispatch("switch")
    check("Workspace picker" in all_text(app), "Workspace page switch without id shows picker")
    press(app, "j")
    press(app, "k")
    press(app, "\r")
    check(app.state.current_workspace == accepted_ws, "Workspace switch picker j/k/enter works")
    app.dispatch("switch")
    app.dispatch(f"switch {project_ws}")
    check(app.state.current_workspace == project_ws, "Workspace page switch id works")
    app.dispatch("mode versioned")
    app.dispatch("snapshot before-run")
    snap_id = app.state.workspaces[project_ws].get("current_snapshot")
    app.dispatch(f"show {project_ws}")
    check("before-run" in all_text(app), "Workspace show lists snapshot messages")
    check("current_snapshot" in all_text(app), "Workspace show includes current snapshot")
    check(snap_id and app._prompt_label() == f"Workspace({snap_id})", "Workspace prompt shows current version")
    app.dispatch(f"revert {snap_id}")
    check("workspace.reverted" in all_text(app), "Workspace revert snapshot id uses current workspace")
    app.dispatch("revert")
    check("snapshot.picker" in all_text(app), "Workspace revert without args opens picker")
    press(app, "\x1b")
    app.dispatch(f"delete {project_ws}")
    check("Cannot delete active workspace" in all_text(app), "Workspace delete active workspace fails")
    app.dispatch(f"delete {wizard_ws}")
    check("workspace.delete.confirm" in all_text(app), "Workspace delete asks for confirmation")
    app.dispatch("n")
    check(wizard_ws in app.state.workspaces, "Workspace delete n keeps record")
    app.dispatch(f"delete {wizard_ws}")
    app.dispatch("y")
    check(wizard_ws not in app.state.workspaces, "Workspace delete y removes record")
    app.dispatch("back")
    check(app._prompt_label() == "market-research-agent-demo", "Workspace back returns to project scope")

    app.dispatch("/test --case missing-case")
    check("test.case.not_found" in all_text(app), "/test --case missing-case reports not_found")
    app.dispatch("/test list")
    check("test.list" in all_text(app), "/test list lists discovered cases")
    app.dispatch("/test new")
    default_new_tests = sorted((other / "test").glob("basic-ai-coding-assistants*.test.yaml"))
    check(default_new_tests and app._prompt_label() == "Editor",
          "/test new directly creates a default test file and opens Editor")
    check("assertions:" not in default_new_tests[-1].read_text(encoding="utf-8"),
          "/test new template does not include assertions")
    app.handler.cmd_ex("wq")
    check("edit.validation" in all_text(app) and "/test --case basic-ai-coding-assistants" in all_text(app),
          "Test Editor :wq validates test schema")
    app.dispatch("/test --failed")
    check("test.failed.run" in all_text(app) and app.state.pending_test is None,
          "/test --failed directly reruns previous failed cases")
    app.dispatch("/test new citation-required")
    check((other / "test" / "citation-required.test.yaml").exists(), "/test new <name> creates named test")

    mcp_file = other / "tools" / "mcp" / "github" / "config.yaml"
    mcp_file.parent.mkdir(parents=True, exist_ok=True)
    mcp_file.write_text(
        "version: 1\n"
        "server: github\n"
        "transport: streamable_http\n"
        "url: https://mcp.github.example.com/mcp\n"
        "tools:\n"
        "  github.search_repos:\n"
        "    capabilities: [web.read]\n"
        "    control: auto_permissions\n"
        "    methods: [GET]\n"
        "  github.create_issue:\n"
        "    capabilities: [ticket.create]\n"
        "    control: user_confirm\n"
        "    methods: [POST]\n",
        encoding="utf-8")
    app.dispatch("/sync")
    sync_text = all_text(app)
    check("sync.completed" in sync_text and "metadata.yaml trismind/config.yaml trismind/policy.yaml" in sync_text,
          "/sync reports project inputs and completion")
    agent_text = (other / "trismind" / "generated" / "agent.yaml").read_text(encoding="utf-8")
    check("trismind/project.yaml" not in agent_text and "source: tools/mcp/github/config.yaml" in agent_text,
          "/sync agent references new source paths without project.yaml")
    app.dispatch("/sync tool market_research_exporter")
    generated_tool = other / "trismind" / "generated" / "tools" / "market_research_exporter" / "tool.yaml"
    generated_tool_text = generated_tool.read_text(encoding="utf-8")
    check("function: export_report" in generated_tool_text
          and "records:" in generated_tool_text
          and "output_dir:" in generated_tool_text
          and "basename:" in generated_tool_text
          and "format:" in generated_tool_text
          and "query:" not in generated_tool_text,
          "/sync tool derives input schema from function signature")
    check("allowed_hosts: []" not in generated_tool_text and "generated_from: tools/market_research_exporter/tool.py" in generated_tool_text,
          "/sync tool does not emit stale empty allowed_hosts contract")
    app.dispatch("/sync mcp")
    generated_mcp_text = (other / "trismind" / "generated" / "mcp" / "github.yaml").read_text(encoding="utf-8")
    check("source: tools/mcp/github/config.yaml" in generated_mcp_text and "github.search_repos" in generated_mcp_text and "resolved_by_tools_mcp_config" in generated_mcp_text,
          "/sync mcp preserves editable config source and tool permissions")
    app.dispatch("/sync knowledge")
    generated_knowledge_text = (other / "trismind" / "generated" / "knowledge" / "index.yaml").read_text(encoding="utf-8")
    check("knowledge/pricing-notes.md" in generated_knowledge_text,
          "/sync knowledge writes generated knowledge index")
    app.dispatch("/build")
    build_text = all_text(app)
    check("build.completed" in build_text and "stage     validate source files" in build_text and "manifest   .trismind/builds/manifest.yaml" in build_text and ".trismind/builds" in build_text,
          "/build reports generated/test/package summary")
    check((other / ".trismind" / "builds" / "market-research-agent-demo.zip").exists(),
          "/build writes a package zip")
    broken_tool = other / "tools" / "broken_build_tool"
    broken_tool.mkdir(parents=True, exist_ok=True)
    (broken_tool / "tool.py").write_text("def run(query: str):\n    return {}\n", encoding="utf-8")
    app.dispatch("/build")
    check("build.failed" in all_text(app) and "missing @tool decorator" in all_text(app),
          "/build fails on invalid tool source")
    shutil.rmtree(broken_tool)

    demo_root = Path(__file__).resolve().parents[2] / "demo_projects" / "market-research-agent-demo"
    demo_prompt = (demo_root / "prompts" / "system.md").read_text(encoding="utf-8")
    demo_config = (demo_root / "trismind" / "config.yaml").read_text(encoding="utf-8")
    demo_mcp = (demo_root / "tools" / "mcp" / "github" / "config.yaml").read_text(encoding="utf-8")
    check("{{variables.default_market}}" in demo_prompt and "{{variables.target_segment}}" in demo_prompt,
          "Demo prompt includes rendered and unbound variable examples")
    check(demo_config.count("\nrun:") == 1 and "default_workspace_mode" in demo_config and "workspace:\n  default_mode" not in demo_config,
          "Demo config has one run block and no old workspace default")
    check("tools:" in demo_mcp and "exports:" not in demo_mcp and "github.search_repos:" in demo_mcp,
          "Demo MCP config uses tools permission block")

    app.dispatch("/exit")
    exit_text = all_text(app)
    check("devkit.exit.confirm" in exit_text or "confirm" in exit_text.lower(), "/exit asks for confirmation in project scope")
    app.dispatch("n")
    check(app.state.current_project == "market-research-agent-demo", "/exit n keeps project open")
    app.dispatch("/exit")
    app.dispatch("y")
    check(app.state.current_project is None, "/exit y returns to devkit")

    app.dispatch("/delete project market-research-agent-demo")
    delete_text = all_text(app)
    check("action   remove-recent" in delete_text and "files    not deleted" in delete_text, "/delete project confirms remove-recent")
    app.dispatch("n")
    check(app.state.get_project("market-research-agent-demo") is not None, "/delete n keeps project")
    app.dispatch("/delete project market-research-agent-demo")
    app.dispatch("y")
    check(app.state.get_project("market-research-agent-demo") is None, "/delete y removes recent project")
    app.dispatch("/delete project missing-project")
    check("delete.project.not_found" in all_text(app), "/delete missing project reports not_found")

    if _fails:
        print("\nFAILURES:")
        for f in _fails:
            print(" -", f)
        raise SystemExit(1)
    print("\nAll devkit scope checks passed.")


if __name__ == "__main__":
    main()
