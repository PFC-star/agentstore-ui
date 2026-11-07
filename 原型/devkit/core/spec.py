"""Canonical command catalog, tokenizer, parser and completion.

Everything the UI needs to know about a command lives in one ``CommandSpec``.
Execution, ``help``, completion and typo suggestions are all derived from the
same catalog, so they cannot drift apart.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Optional, Sequence

from .result import CommandError, ErrorCode


# ---------------------------------------------------------------------------
# Scopes
# ---------------------------------------------------------------------------

SCOPE_PROJECT = "project"
SCOPE_ABILITY = "ability"
SCOPE_NODE = "node"
SCOPE_SKILL = "skill"
SCOPE_TOOL = "tool"
SCOPE_MCP = "mcp"
SCOPE_KNOWLEDGE = "knowledge"
SCOPE_PROMPT = "prompt"
SCOPE_POLICY = "policy"
SCOPE_CONFIG = "config"
SCOPE_TEST = "test"
SCOPE_WORKSPACE = "workspace"
SCOPE_SESSION = "session"
SCOPE_IDE = "ide"
SCOPE_RUN = "run"

RESOURCE_SCOPES = (
    SCOPE_ABILITY, SCOPE_NODE, SCOPE_SKILL, SCOPE_TOOL, SCOPE_MCP,
    SCOPE_KNOWLEDGE, SCOPE_PROMPT, SCOPE_POLICY, SCOPE_CONFIG, SCOPE_TEST,
)

GLOBAL_COMMANDS = frozenset({"help", "login", "logout", "workspace", "session", "ide", "exit"})

# Commands that are valid in the "management" pages in addition to global ones.
PAGE_COMMANDS = {
    SCOPE_WORKSPACE: frozenset({"list", "new", "snapshot", "diff", "revert", "delete", "exit"}),
    SCOPE_SESSION: frozenset({"list", "new", "delete", "exit"}),
    SCOPE_IDE: frozenset({"status", "config", "exit"}),
}

PROMPT_LABELS = {
    SCOPE_PROJECT: "project",
    SCOPE_SKILL: "Skill",
    SCOPE_TOOL: "Tool",
    SCOPE_MCP: "MCP",
    SCOPE_KNOWLEDGE: "Knowledge",
    SCOPE_PROMPT: "Prompt",
    SCOPE_POLICY: "Policy",
    SCOPE_CONFIG: "Config",
    SCOPE_TEST: "Test",
    SCOPE_WORKSPACE: "Workspace",
    SCOPE_SESSION: "Session",
    SCOPE_IDE: "IDE",
}


def prompt_for(scope_kind: str, object_id: str = "") -> str:
    if scope_kind == SCOPE_ABILITY:
        return f"Ability({object_id})"
    if scope_kind == SCOPE_NODE:
        return f"Node({object_id})"
    if scope_kind == SCOPE_RUN:
        return "run"
    return PROMPT_LABELS.get(scope_kind, scope_kind)


# ---------------------------------------------------------------------------
# Specs
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ArgSpec:
    name: str
    kind: str = "positional"          # positional | flag | rest
    required: bool = False
    takes_value: bool = True
    choices: tuple[str, ...] = ()
    completer: str = ""
    metavar: str = ""
    description: str = ""


@dataclass(frozen=True)
class CommandSpec:
    name: str
    scopes: tuple[str, ...]
    signature: str
    summary: str
    args: tuple[ArgSpec, ...] = ()
    aliases: tuple[str, ...] = ()
    destructive: bool = False
    group: str = ""
    handler: str = ""

    def single_usage(self) -> str:
        return f"{self.name}{(' ' + self.signature) if self.signature else ''}"

    def arg(self, name: str) -> Optional[ArgSpec]:
        for spec in self.args:
            if spec.name == name:
                return spec
        return None

    def positional_specs(self) -> list[ArgSpec]:
        return [a for a in self.args if a.kind in ("positional", "rest")]

    def flag_specs(self) -> list[ArgSpec]:
        return [a for a in self.args if a.kind == "flag"]


# ---------------------------------------------------------------------------
# Parser
# ---------------------------------------------------------------------------

@dataclass
class ParsedCommand:
    spec: CommandSpec
    raw: str
    positionals: list[str] = field(default_factory=list)
    flags: dict[str, object] = field(default_factory=dict)
    rest: list[str] = field(default_factory=list)

    def get(self, name: str, default: object = None) -> object:
        if name in self.flags:
            return self.flags[name]
        for spec in self.spec.positional_specs():
            if spec.name == name:
                index = self.spec.positional_specs().index(spec)
                if index < len(self.positionals):
                    return self.positionals[index]
                return default
        return default

    def positional(self, index: int, default: Optional[str] = None) -> Optional[str]:
        return self.positionals[index] if index < len(self.positionals) else default

    @property
    def remainder(self) -> str:
        return " ".join(self.rest)


class Token:
    __slots__ = ("value", "quoted")

    def __init__(self, value: str, quoted: bool = False):
        self.value = value
        self.quoted = quoted

    def __repr__(self) -> str:  # pragma: no cover - debug helper
        return f"Token({self.value!r}, quoted={self.quoted})"


def tokenize(line: str) -> list[Token]:
    """Split a command line, honouring single/double quotes and backslash."""
    tokens: list[Token] = []
    buf: list[str] = []
    quote: Optional[str] = None
    escaped = False
    quoted_token = False

    def flush() -> None:
        nonlocal buf, quoted_token
        if buf or quoted_token:
            tokens.append(Token("".join(buf), quoted_token))
        buf = []
        quoted_token = False

    for ch in line:
        if escaped:
            buf.append(ch)
            escaped = False
            continue
        if ch == "\\" and quote != "'":
            escaped = True
            continue
        if quote:
            if ch == quote:
                quote = None
            else:
                buf.append(ch)
            continue
        if ch in ("'", '"'):
            quote = ch
            quoted_token = True
            continue
        if ch.isspace():
            flush()
            continue
        buf.append(ch)
    if escaped:
        buf.append("\\")
    if quote is not None:
        raise CommandError(ErrorCode.PARSE_ERROR, "unterminated quote")
    flush()
    return tokens


def parse(command: CommandSpec, tokens: Sequence[Token]) -> ParsedCommand:
    """Validate tokens against a CommandSpec and return structured arguments."""
    parsed = ParsedCommand(spec=command, raw=" ".join(t.value for t in tokens))
    positional_specs = command.positional_specs()
    flag_specs = {a.name: a for a in command.flag_specs()}
    positional_index = 0
    index = 0
    end_of_flags = False

    while index < len(tokens):
        token = tokens[index]
        value = token.value
        if not end_of_flags and value == "--":
            end_of_flags = True
            index += 1
            continue
        if not end_of_flags and value.startswith("--") and len(value) > 2:
            raw_name = value[2:]
            inline_value: Optional[str] = None
            if "=" in raw_name:
                raw_name, inline_value = raw_name.split("=", 1)
            name = raw_name.replace("-", "_")
            spec = flag_specs.get(name)
            if spec is None:
                raise CommandError(
                    ErrorCode.INVALID_INPUT,
                    f"unknown option --{raw_name} for {command.name}",
                    remediation=[f"see `help` for `{command.name}`"],
                )
            if not spec.takes_value:
                if inline_value is not None:
                    raise CommandError(
                        ErrorCode.INVALID_INPUT,
                        f"--{raw_name} does not take a value",
                    )
                parsed.flags[name] = True
            else:
                if inline_value is None:
                    index += 1
                    if index >= len(tokens):
                        raise CommandError(
                            ErrorCode.INVALID_INPUT,
                            f"--{raw_name} requires a value",
                        )
                    inline_value = tokens[index].value
                if spec.choices and inline_value not in spec.choices:
                    raise CommandError(
                        ErrorCode.INVALID_VALUE,
                        f"--{raw_name} must be one of: {', '.join(spec.choices)}",
                        remediation=[f"got {inline_value!r}"],
                    )
                parsed.flags[name] = inline_value
            index += 1
            continue

        if positional_index >= len(positional_specs):
            if command.args and command.args[-1].kind == "rest":
                parsed.rest.append(value)
                index += 1
                continue
            raise CommandError(
                ErrorCode.INVALID_INPUT,
                f"unexpected argument: {value}",
                remediation=[f"usage: {command.single_usage()}"],
            )
        spec = positional_specs[positional_index]
        if spec.kind == "rest":
            parsed.rest.append(value)
        else:
            if spec.choices and value not in spec.choices:
                raise CommandError(
                    ErrorCode.INVALID_VALUE,
                    f"{spec.name} must be one of: {', '.join(spec.choices)}",
                    remediation=[f"got {value!r}"],
                )
            parsed.positionals.append(value)
            positional_index += 1
        index += 1

    for position, spec in enumerate(positional_specs):
        if spec.kind != "rest" and spec.required and position >= len(parsed.positionals):
            raise CommandError(
                ErrorCode.INVALID_INPUT,
                f"missing required argument: {spec.name}",
                remediation=[f"usage: {command.single_usage()}"],
            )
    if positional_specs:
        tail = positional_specs[-1]
        if tail.kind == "rest" and tail.required and not parsed.rest:
            raise CommandError(
                ErrorCode.INVALID_INPUT,
                f"missing required argument: {tail.name}",
                remediation=[f"usage: {command.single_usage()}"],
            )
    for spec in command.flag_specs():
        if spec.required and spec.name not in parsed.flags:
            raise CommandError(
                ErrorCode.INVALID_INPUT,
                f"missing required option: --{spec.name.replace('_', '-')}",
                remediation=[f"usage: {command.single_usage()}"],
            )
    return parsed


# ---------------------------------------------------------------------------
# Catalog
# ---------------------------------------------------------------------------

def _a(name: str, *, kind: str = "positional", required: bool = False,
       takes_value: bool = True, choices: tuple[str, ...] = (),
       completer: str = "", metavar: str = "", description: str = "") -> ArgSpec:
    return ArgSpec(name, kind, required, takes_value, choices, completer, metavar, description)


# Commands are declared once.  ``handler`` is the method name implemented by
# devkit.commands.canonical.CanonicalCommands.
CATALOG: list[CommandSpec] = [
    # ---- global -------------------------------------------------------
    CommandSpec("help", (), "", "Show commands available at the current prompt",
                aliases=("?",), handler="help"),
    CommandSpec("login", (), "", "Log in to the developer center through the browser", handler="login"),
    CommandSpec("logout", (), "", "Log out the current account", handler="logout"),
    CommandSpec("workspace", (), "", "Enter workspace management", handler="enter_workspace"),
    CommandSpec("session", (), "", "Enter session management", handler="enter_session"),
    CommandSpec("ide", (), "[file]",
                "Open a project file in the configured IDE; without an argument enter IDE management",
                args=(_a("file", completer="project_file"),),
                handler="ide"),
    CommandSpec("exit", (), "", "Leave the current context", handler="exit"),

    # ---- project lifecycle -------------------------------------------
    CommandSpec("validate", (SCOPE_PROJECT, *RESOURCE_SCOPES), "[target]",
                "Validate the current project or a specific target",
                args=(_a("target", completer="validate_target"),),
                handler="validate"),
    CommandSpec("test", (), "", "Enter test case management", handler="enter_test"),
    CommandSpec("build", (), "", "Validate, then build a manifest and package", handler="build"),
    CommandSpec("submit", (), "[--bump <patch|minor|major>] [--version <x.y.z>] [--note <text>]",
                "Create a new version and submit it to the store",
                args=(
                    _a("bump", kind="flag", choices=("patch", "minor", "major"), description="version bump"),
                    _a("version", kind="flag", description="explicit version"),
                    _a("note", kind="flag", description="release note"),
                ),
                handler="submit"),
    CommandSpec("run", (), "[--session <id>] [--workspace <id>] [--plan <mode>] [--approval <mode>] [--capability <tier>] [--new] [prompt]",
                "Start a run (runtime commands are defined in chapter 4.6)",
                args=(
                    _a("session", kind="flag", completer="session"),
                    _a("workspace", kind="flag", completer="workspace"),
                    _a("plan", kind="flag", choices=("none", "locked", "editable")),
                    _a("approval", kind="flag", choices=("auto", "confirm", "all")),
                    _a("capability", kind="flag", choices=("basic", "advanced", "auto")),
                    _a("new", kind="flag", takes_value=False),
                    _a("prompt", kind="rest"),
                ),
                handler="run"),

    # ---- project resource entries ------------------------------------
    CommandSpec("ability", (), "", "Select or create an Ability", handler="enter_ability"),
    CommandSpec("skill", (), "", "Manage project Skills", handler="enter_skill"),
    CommandSpec("tool", (), "", "Manage local Tools and MCP servers", handler="enter_tool"),
    CommandSpec("knowledge", (), "", "Manage Knowledge sources", handler="enter_knowledge"),
    CommandSpec("prompt", (), "", "Inspect and validate the project Prompt", handler="enter_prompt"),
    CommandSpec("policy", (), "", "Inspect and modify project Policy", handler="enter_policy"),
    CommandSpec("config", (), "", "Inspect and modify project Config", handler="enter_config"),

    # ---- Ability ------------------------------------------------------
    CommandSpec("new", (SCOPE_ABILITY,), "[id]", "Create an Ability",
                args=(_a("id", completer="new_id"),), handler="ability_new"),
    CommandSpec("list", (SCOPE_ABILITY,), "", "List Abilities", handler="ability_list"),
    CommandSpec("switch", (SCOPE_ABILITY,), "[id]", "Switch the current Ability",
                args=(_a("id", completer="ability"),), handler="ability_switch"),
    CommandSpec("node", (SCOPE_ABILITY,), "", "Select a Node owned by this Ability",
                handler="ability_node"),
    CommandSpec("validate", (SCOPE_ABILITY,), "[target]", "Validate this Ability or a target",
                args=(_a("target", completer="validate_target"),), handler="validate"),
    CommandSpec("delete", (SCOPE_ABILITY,), "", "Delete the current Ability", destructive=True,
                handler="ability_delete"),

    # ---- Node ---------------------------------------------------------
    CommandSpec("new", (SCOPE_NODE,), "[id]", "Create a Node in the current Ability",
                args=(_a("id", completer="new_id"),), handler="node_new"),
    CommandSpec("list", (SCOPE_NODE,), "", "List Nodes in the current Ability", handler="node_list"),
    CommandSpec("switch", (SCOPE_NODE,), "[id]", "Switch the current Node",
                args=(_a("id", completer="node"),), handler="node_switch"),
    CommandSpec("validate", (SCOPE_NODE,), "[target]", "Validate this Node or a target",
                args=(_a("target", completer="validate_target"),), handler="validate"),
    CommandSpec("delete", (SCOPE_NODE,), "", "Delete the current Node", destructive=True,
                handler="node_delete"),

    # ---- Skill --------------------------------------------------------
    CommandSpec("new", (SCOPE_SKILL,), "[name]", "Create a Skill",
                args=(_a("name", completer="new_id"),), handler="skill_new"),
    CommandSpec("list", (SCOPE_SKILL,), "", "List Skills", handler="skill_list"),
    CommandSpec("validate", (SCOPE_SKILL,), "[target]", "Validate Skills or a target",
                args=(_a("target", completer="validate_target"),), handler="validate"),
    CommandSpec("delete", (SCOPE_SKILL,), "<name>", "Delete a Skill",
                args=(_a("name", required=True, completer="skill"),), destructive=True,
                handler="skill_delete"),

    # ---- Tool ---------------------------------------------------------
    CommandSpec("new", (SCOPE_TOOL,), "[name]", "Create a local Tool",
                args=(_a("name", completer="new_id"),), handler="tool_new"),
    CommandSpec("list", (SCOPE_TOOL,), "", "List local Tools and MCP servers", handler="tool_list"),
    CommandSpec("validate", (SCOPE_TOOL,), "[target]", "Validate Tools and MCP or a target",
                args=(_a("target", completer="validate_target"),), handler="validate"),
    CommandSpec("delete", (SCOPE_TOOL,), "<name>", "Delete a local Tool",
                args=(_a("name", required=True, completer="tool"),), destructive=True,
                handler="tool_delete"),
    CommandSpec("mcp", (SCOPE_TOOL,), "", "Enter MCP server management", handler="enter_mcp"),

    # ---- MCP ----------------------------------------------------------
    CommandSpec("add", (SCOPE_MCP,), "[name]", "Add an MCP server",
                args=(_a("name", completer="new_id"),), handler="mcp_add"),
    CommandSpec("add-json", (SCOPE_MCP,), "<name> <json>",
                "Add an MCP server from a JSON object",
                args=(_a("name", required=True), _a("json", required=True, kind="rest")),
                handler="mcp_add_json"),
    CommandSpec("discover", (SCOPE_MCP,), "<name>", "Discover the server's tool inventory",
                args=(_a("name", required=True, completer="mcp"),), handler="mcp_discover"),
    CommandSpec("connect", (SCOPE_MCP,), "<name>", "Authenticate and connect an MCP server",
                args=(_a("name", required=True, completer="mcp"),), handler="mcp_connect"),
    CommandSpec("list", (SCOPE_MCP,), "", "List MCP servers", handler="mcp_list"),
    CommandSpec("schema", (SCOPE_MCP,), "<name> <tool>", "Show a discovered tool schema",
                args=(_a("name", required=True, completer="mcp"),
                      _a("tool", required=True, completer="mcp_tool")), handler="mcp_schema"),
    CommandSpec("validate", (SCOPE_MCP,), "[target]", "Validate MCP or a target",
                args=(_a("target", completer="validate_target"),), handler="validate"),
    CommandSpec("delete", (SCOPE_MCP,), "<name>", "Delete an MCP server",
                args=(_a("name", required=True, completer="mcp"),), destructive=True,
                handler="mcp_delete"),

    # ---- Knowledge ----------------------------------------------------
    CommandSpec("add", (SCOPE_KNOWLEDGE,), "<name> <path>", "Copy project files into a Knowledge base",
                args=(_a("name", required=True, completer="new_id"),
                      _a("path", required=True, completer="project_path")), handler="knowledge_add"),
    CommandSpec("list", (SCOPE_KNOWLEDGE,), "", "List Knowledge bases", handler="knowledge_list"),
    CommandSpec("validate", (SCOPE_KNOWLEDGE,), "[target]", "Validate Knowledge or a target",
                args=(_a("target", completer="validate_target"),), handler="validate"),
    CommandSpec("preview", (SCOPE_KNOWLEDGE,), "<name> [--query <text>]",
                "Preview representative or matching excerpts",
                args=(_a("name", required=True, completer="knowledge"),
                      _a("query", kind="flag", description="search text")), handler="knowledge_preview"),
    CommandSpec("delete", (SCOPE_KNOWLEDGE,), "<name>", "Delete a Knowledge base",
                args=(_a("name", required=True, completer="knowledge"),), destructive=True,
                handler="knowledge_delete"),

    # ---- Prompt -------------------------------------------------------
    CommandSpec("list", (SCOPE_PROMPT,), "", "List the project Prompt", handler="prompt_list"),
    CommandSpec("validate", (SCOPE_PROMPT,), "[target]", "Validate the Prompt or a target",
                args=(_a("target", completer="validate_target"),), handler="validate"),

    # ---- Policy -------------------------------------------------------
    CommandSpec("list", (SCOPE_POLICY,), "", "List Policy keys and values", handler="policy_list"),
    CommandSpec("get", (SCOPE_POLICY,), "<key>", "Show one Policy key",
                args=(_a("key", required=True, completer="policy_key"),), handler="policy_get"),
    CommandSpec("set", (SCOPE_POLICY,), "<key> <value>", "Set one Policy key",
                args=(_a("key", required=True, completer="policy_key"),
                      _a("value", required=True)), handler="policy_set"),
    CommandSpec("validate", (SCOPE_POLICY,), "[target]", "Validate Policy or a target",
                args=(_a("target", completer="validate_target"),), handler="validate"),

    # ---- Config -------------------------------------------------------
    CommandSpec("list", (SCOPE_CONFIG,), "", "List flattened Config keys", handler="config_list"),
    CommandSpec("get", (SCOPE_CONFIG,), "<key>", "Show one Config key",
                args=(_a("key", required=True, completer="config_key"),), handler="config_get"),
    CommandSpec("set", (SCOPE_CONFIG,), "<key> [value]", "Set one Config key",
                args=(_a("key", required=True, completer="config_key"),
                      _a("value")), handler="config_set"),
    CommandSpec("validate", (SCOPE_CONFIG,), "[target]", "Validate Config or a target",
                args=(_a("target", completer="validate_target"),), handler="validate"),

    # ---- Test ---------------------------------------------------------
    CommandSpec("list", (SCOPE_TEST,), "", "List test cases", handler="test_list"),
    CommandSpec("new", (SCOPE_TEST,), "[name]", "Create a test case",
                args=(_a("name", completer="new_id"),), handler="test_new"),
    CommandSpec("run", (SCOPE_TEST,), "[--case <id>]", "Run all tests or one case",
                args=(_a("case", kind="flag", completer="test_case"),), handler="test_run"),
    CommandSpec("delete", (SCOPE_TEST,), "<id>", "Delete a test case",
                args=(_a("id", required=True, completer="test_case"),), destructive=True,
                handler="test_delete"),
    CommandSpec("validate", (SCOPE_TEST,), "[target]", "Validate test cases or a target",
                args=(_a("target", completer="validate_target"),), handler="validate"),

    # ---- Workspace ----------------------------------------------------
    CommandSpec("list", (SCOPE_WORKSPACE,), "", "List workspaces", handler="workspace_list"),
    CommandSpec("new", (SCOPE_WORKSPACE,), "[path]", "Create a workspace",
                args=(_a("path", completer="project_path"),), handler="workspace_new"),
    CommandSpec("snapshot", (SCOPE_WORKSPACE,), "<workspace_id> [message]",
                "Create a snapshot of a workspace",
                args=(_a("workspace_id", required=True, completer="workspace"),
                      _a("message")), handler="workspace_snapshot"),
    CommandSpec("diff", (SCOPE_WORKSPACE,), "<workspace_id> [snapshot_a] [snapshot_b]",
                "Compare snapshots or current workspace content",
                args=(_a("workspace_id", required=True, completer="workspace"),
                      _a("snapshot_a", completer="snapshot"),
                      _a("snapshot_b", completer="snapshot")), handler="workspace_diff"),
    CommandSpec("revert", (SCOPE_WORKSPACE,), "<workspace_id> [snapshot_id]",
                "Restore a workspace to a snapshot",
                args=(_a("workspace_id", required=True, completer="workspace"),
                      _a("snapshot_id", completer="snapshot")), destructive=True,
                handler="workspace_revert"),
    CommandSpec("delete", (SCOPE_WORKSPACE,), "<workspace_id>", "Delete a workspace record",
                args=(_a("workspace_id", required=True, completer="workspace"),),
                destructive=True, handler="workspace_delete"),

    # ---- Session ------------------------------------------------------
    CommandSpec("list", (SCOPE_SESSION,), "", "List sessions", handler="session_list"),
    CommandSpec("new", (SCOPE_SESSION,), "[name] [--workspace <id>]",
                "Create a session bound to a workspace",
                args=(_a("name"), _a("workspace", kind="flag", completer="workspace")),
                handler="session_new"),
    CommandSpec("delete", (SCOPE_SESSION,), "<session_id>", "Delete a session record",
                args=(_a("session_id", required=True, completer="session"),),
                destructive=True, handler="session_delete"),

    # ---- IDE ----------------------------------------------------------
    CommandSpec("status", (SCOPE_IDE,), "", "Show IDE selection and availability", handler="ide_status"),
    CommandSpec("config", (SCOPE_IDE,), "", "Select the project IDE", handler="ide_config"),
]

# Make help/login/... valid everywhere by injecting scopes.
ALL_SCOPE_KINDS = (
    SCOPE_PROJECT, SCOPE_ABILITY, SCOPE_NODE, SCOPE_SKILL, SCOPE_TOOL, SCOPE_MCP,
    SCOPE_KNOWLEDGE, SCOPE_PROMPT, SCOPE_POLICY, SCOPE_CONFIG, SCOPE_TEST,
    SCOPE_WORKSPACE, SCOPE_SESSION, SCOPE_IDE, SCOPE_RUN,
)

_CATALOG: list[CommandSpec] = []
for _spec in CATALOG:
    scopes = _spec.scopes or (SCOPE_PROJECT,)
    if _spec.name in GLOBAL_COMMANDS:
        scopes = ALL_SCOPE_KINDS
    _CATALOG.append(
        CommandSpec(
            name=_spec.name, scopes=tuple(scopes), signature=_spec.signature,
            summary=_spec.summary, args=_spec.args, aliases=_spec.aliases,
            destructive=_spec.destructive, group=_spec.group, handler=_spec.handler,
        )
    )

CATALOG = _CATALOG


class CommandRegistry:
    """Scope-aware catalog lookup, help and completion."""

    def __init__(self, specs: Iterable[CommandSpec] | None = None):
        self.specs = list(specs if specs is not None else CATALOG)
        self._by_name: dict[str, list[CommandSpec]] = {}
        for spec in self.specs:
            self._by_name.setdefault(spec.name, []).append(spec)
            for alias in spec.aliases:
                self._by_name.setdefault(alias, []).append(spec)

    # ------------------------------------------------------------------
    def find(self, name: str, scope_kind: str) -> Optional[CommandSpec]:
        candidates = [
            spec for spec in self._by_name.get(name, [])
            if self._available(spec, scope_kind)
        ]
        if not candidates:
            return None
        # Prefer a command declared for exactly this scope over a shared one
        # (for example a page-specific `validate` over the project validator).
        candidates.sort(key=lambda spec: (
            0 if spec.scopes == (scope_kind,) else 1,
            -len(spec.scopes),
            spec.signature,
        ))
        return candidates[0]

    def _available(self, spec: CommandSpec, scope_kind: str) -> bool:
        if spec.name in GLOBAL_COMMANDS:
            return True
        return scope_kind in spec.scopes

    def commands_for(self, scope_kind: str) -> list[CommandSpec]:
        chosen: dict[str, CommandSpec] = {}
        for spec in self.specs:
            if not self._available(spec, scope_kind):
                continue
            # Page help/completion only advertises commands for that page.
            # Global commands remain executable, but login/logout/workspace/
            # session/ide are not recommended from a resource page.
            if (scope_kind != SCOPE_PROJECT and spec.name in GLOBAL_COMMANDS
                    and spec.name not in ("help", "exit")):
                continue
            existing = chosen.get(spec.name)
            if existing is None or self._specificity(spec, scope_kind) < self._specificity(existing, scope_kind):
                chosen[spec.name] = spec
        priority = {name: i for i, name in enumerate(
            ("help", "login", "logout", "workspace", "session", "ide", "exit")
        )}
        result = list(chosen.values())
        result.sort(key=lambda s: (priority.get(s.name, 50), s.name))
        return result

    @staticmethod
    def _specificity(spec: CommandSpec, scope_kind: str) -> tuple[int, int, str]:
        return (
            0 if spec.scopes == (scope_kind,) else 1,
            -len(spec.scopes),
            spec.signature,
        )

    def names_for(self, scope_kind: str) -> set[str]:
        return {s.name for s in self.commands_for(scope_kind)}

    def suggest(self, prefix: str, scope_kind: str, *, limit: int = 8) -> list[CommandSpec]:
        from .text import fuzzy_score

        candidates = []
        for spec in self.commands_for(scope_kind):
            score = fuzzy_score(prefix, spec.name)
            if score is not None:
                candidates.append((score, spec))
        candidates.sort(key=lambda item: (-item[0], item[1].name))
        return [spec for _, spec in candidates[:limit]]

    def did_you_mean(self, name: str, scope_kind: str) -> Optional[str]:
        from .text import levenshtein

        best: tuple[int, str] | None = None
        for spec in self.commands_for(scope_kind):
            distance = levenshtein(name, spec.name)
            if distance <= 2 and (best is None or distance < best[0]):
                best = (distance, spec.name)
        return best[1] if best else None

    # ------------------------------------------------------------------
    def help_rows(self, scope_kind: str) -> list[tuple[str, str]]:
        return [(spec.single_usage(), spec.summary) for spec in self.commands_for(scope_kind)]

    def render_help(self, scope_kind: str, prompt: str,
                    width: Optional[int] = None) -> list[str]:
        import shutil

        rows = self.help_rows(scope_kind)
        terminal = max(40, width or shutil.get_terminal_size(fallback=(100, 30)).columns)
        usage_width = min(max((len(usage) for usage, _ in rows), default=0), max(16, terminal // 2))
        lines = [f"{prompt} ▸"]
        for usage, summary in rows:
            shown_usage = usage if len(usage) <= usage_width else usage[: max(1, usage_width - 1)] + "…"
            remaining = max(8, terminal - usage_width - 5)
            shown_summary = summary if len(summary) <= remaining else summary[: max(1, remaining - 1)] + "…"
            lines.append(f"  {shown_usage:<{usage_width}}  {shown_summary}")
        return lines

    # ------------------------------------------------------------------
    def complete_tokens(self, tokens: Sequence[Token], scope_kind: str,
                        cursor_prefix: str = "") -> list[tuple[str, str]]:
        """Return (text, description) candidates for the current token."""
        if not tokens:
            return [(spec.name, spec.summary) for spec in self.suggest(cursor_prefix, scope_kind)]
        command_name = tokens[0].value
        spec = self.find(command_name, scope_kind)
        if spec is None:
            return [(s.name, s.summary) for s in self.suggest(command_name, scope_kind)]
        if len(tokens) == 1 and not cursor_prefix:
            return [(spec.name, spec.summary)]
        # Identify which argument slot the cursor is in.
        arg_index = max(0, len(tokens) - 2)
        positional = spec.positional_specs()
        if arg_index < len(positional):
            arg = positional[arg_index]
            if arg.completer:
                return [(arg.completer, arg.description or arg.metavar or "value")]
        # Offer flags when the cursor starts with '-'.
        if cursor_prefix.startswith("-"):
            return [(f"--{f.name.replace('_', '-')}", f.description) for f in spec.flag_specs()]
        return []
