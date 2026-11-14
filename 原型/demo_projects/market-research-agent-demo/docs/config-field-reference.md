# Configuration Field Reference

This document explains the current configuration shape for
`market-research-agent-demo`.

## Editing Model

`metadata.yaml` is the developer-editable root metadata file. It should stay small.

Edit directly:

- minimal `metadata`
- `assembly`

Prefer DevKit CLI/UI or generated updates:

- prompt mounts
- knowledge mounts
- skill imports
- tool imports
- run defaults
- policy reference
- MCP references
- tests

Those Agent assembly fields live in generated files under `trismind/generated/`.
Generated YAML is read-only for developers and is refreshed by `/sync` or
`/build`.

## metadata.yaml

- `schema_version`: Agent config schema used by this prototype.

### metadata

- `metadata.name`: Stable local project id used by DevKit commands.
- `metadata.display_name`: Human-readable name shown in demos and project lists.
- `metadata.description`: Short product description.
- `metadata.long_description`: Longer explanation of what the Agent does.
- `metadata.owner`: Demo owner or team slug.
- `metadata.license`: License metadata.
- `metadata.homepage`: Optional project/listing URL.

Intentionally omitted:

- `version`: selected or bumped during submit/release.
- `repository`: detected from workspace/Git or configured by platform.
- `tags`: assigned in developer SaaS listing UI.
- `categories`: assigned in developer SaaS listing UI.
- `maturity`: unnecessary for this demo manifest.

### assembly

- `assembly`: Path to the CLI-managed Agent assembly file.

## trismind/generated/agent.yaml

Generated Agent assembly. Do not edit by hand. Update developer sources, then
run `/sync agent` or `/build`.

- `version`: Assembly schema version.
- `managed_by`: Owner of this file. This demo uses `devkit`.

### prompts

- `prompts.system`: Runtime system prompt mount.

`prompts/system.md` is the only developer-editable Prompt file. Runtime user
input is supplied by `/run` and test `prompt` templates, not by a
developer-created user prompt file.

### knowledge

- `knowledge.sources`: Knowledge file mounts used by this Agent.
- `knowledge.retrieval.top_k`: Initial candidate chunk count.
- `knowledge.retrieval.score_threshold`: Minimum candidate score.
- `knowledge.retrieval.retrieval_mode`: Retrieval mode, such as `hybrid`.
- `knowledge.retrieval.enable_rerank`: Whether to rerank candidate chunks.
- `knowledge.retrieval.rerank_top_n`: Candidate count sent to reranking.
- `knowledge.retrieval.use_chat_history`: Whether chat history participates in retrieval.
- `knowledge.retrieval.max_chunks`: Maximum chunks injected into context.

Knowledge mounts are component configuration, not root product metadata.

### skills

- `skills[]`: Enabled Skill names.

Each Skill follows the mature structure `skills/<name>/SKILL.md`, with
frontmatter declaring `name` and `description`, and Markdown body defining the
runtime behavior. See https://agentskills.io/specification.

### tools

- `tools.builtin[]`: Enabled built-in tool names.
- `tools.custom[]`: Enabled custom tool names.
- `tools.mcp[]`: Enabled MCP tool names.

Tool details such as schema, entry, network rules, and rate limits belong in
developer source files or generated contracts under
`trismind/generated/tools/<name>/tool.yaml`, not in the assembly list.

### run

- `run.default_plan_control`: Default plan mode.
- `run.default_capability_tier`: Default capability tier.
- `run.max_iterations`: Iteration guardrail.
- `run.max_tool_calls`: Tool-call guardrail.

Removed from Agent assembly:

- inputs and outputs, because user input and artifact paths can vary by run.
- token/cost budgets, because they are run/account dependent.
- final response toggles, because presentation can vary by surface.
- stop conditions, because they duplicate policy/run state.
- workspace, because each run can mount a different workspace.

### policy

- `policy`: Path to the developer-editable policy file.

### mcp

- `mcp.servers_dir`: Directory for generated per-server MCP config,
  `trismind/generated/mcp/`.
- `mcp.servers.<name>`: Path to a single generated MCP server config, such as
  `trismind/generated/mcp/github.yaml`.

### tests

- `tests`: Test case files included in the demo. Test YAML files live directly under `test/`, not `test/cases/`.

## trismind/config.toml

- `[project].name`: DevKit project id.
- `[project].profile`: Demo/runtime profile name.
- `[files].metadata`: Developer-editable metadata file.
- `[files].agent`: Generated Agent assembly file.
- `[files].policy`: Permission policy file.
- `[files].mcp_dir`: Directory containing generated MCP server files.
- `[files].mcp.<name>`: Generated MCP file for one server.
- `[ui].default_view`: Initial stream view for the demo.
- `[ui].show_effective_run_config`: Whether `/run` displays effective config details before execution.

## trismind/policy.yaml

Policy follows the DevKit V2 permission model:

```text
capability -> policy -> effective_policy -> runtime enforcement
```

Tool enablement is handled by `trismind/generated/agent.yaml -> tools`.
Capability and callable control strategies are centralized here so generated
tool contracts and `trismind/generated/mcp/<server>.yaml` do not hard-code
allow/deny decisions.

Control values:

- `auto_permissions`: platform decides the concrete runtime action: `allow`, `user_confirm`, or `deny`.
- `allow`: explicitly allowed.
- `user_confirm`: requires approval before execution.
- `deny`: explicitly blocked.

### capability_permissions

- `capability_permissions.<capability>`: permission strategy for an abstract capability.

Examples:

- `web.read`: public web read/search capability.
- `workspace.read`: workspace read capability. Actual paths are controlled by workspace mount attributes.
- `ticket.create`: external ticket or issue creation.
- `secret.use`: credential usage.

### network

- `network.default`: fallback network policy.
- `network.deny_hosts`: global host blacklist.
- `network.allow_hosts`: global host whitelist.
- `network.methods`: HTTP method policy, such as `GET`, `POST`, `DELETE`.
- `network.per_capability`: network policy scoped by capability.

Workspace read/write paths are intentionally not configured here. They are
controlled when a workspace is mounted for a run.

## trismind/generated/mcp/<server>.yaml

Generated MCP server/export configuration. Each MCP server has its own file,
for example `trismind/generated/mcp/github.yaml`. Do not edit these files by
hand. Use `/tool mcp ...` to change MCP project state, then `/sync mcp <name>`
or `/build` to refresh the generated file.

- `version`: MCP config schema version.
- `server`: MCP server name.
- `transport`: MCP transport type, currently `streamable_http` or `stdio`;
  legacy `sse` can appear only in compatibility imports with a migration
  warning.
- `url`: Remote streamable HTTP endpoint for the server.
- `command` / `args` / `cwd`: Local stdio server launch fields.
- `env` / `env_vars`: Explicit environment variables or allowlisted inherited
  environment variables for local stdio servers.
- `auth.connection_ref`: Unified auth connection reference stored in keychain or vault.
- `auth.token_env`, `auth.http_headers`, `auth.env_http_headers`: HTTP auth/header
  references. Values must remain references, never inline secrets.
- `auth.oauth.login_command`: DevKit command that binds or refreshes the server connection.
- `instructions`: Server instructions surfaced to the model/runtime.
- `approval_mode`, `enabled_tools`, `disabled_tools`, `startup_timeout_sec`,
  `tool_timeout_sec`: Runtime discovery and tool gating metadata.
- `exported_tools.<tool>.capability`: Capability required by this MCP tool.
- `exported_tools.<tool>.enabled`: Whether the tool is exposed to this Agent.

Runtime control for MCP tools is resolved from `trismind/policy.yaml`, such as
`callable_overrides.mcp.github.create_issue: user_confirm`.

### Unified Auth

MCP, HTTP tools, and Custom Tools all use references instead of inline secrets:

- MCP remote HTTP: `auth.connection_ref`, `auth.token_env`, `auth.env_http_headers`.
- HTTP tools: `http.auth.env` or a platform connection reference.
- Custom Tools: environment allowlists or connection references declared by CLI/source.

`/tool mcp auth <name>` binds or refreshes a server connection and stores the
credential in OS keychain/vault. Runtime injection is handled by DevKit; policy
still decides whether an action is `auto_permissions`, `user_confirm`, or
`deny`.

## Skill Structure

Each Skill uses the Agent Skills specification:

https://agentskills.io/specification

Directory shape:

```text
skills/<name>/SKILL.md
```

The file starts with frontmatter:

```yaml
---
name: skill-name
description: What the skill does and when to use it.
---
```

The `name` must match the parent directory and should use lowercase letters,
numbers, and hyphens. The Markdown body defines the behavior injected when that
Skill is active.

### Complete Skill Example

`skills/full-market-research-workflow/` demonstrates a fuller skill layout:

- `SKILL.md`: required frontmatter and runtime instructions.
- `agents/openai.yaml`: UI-facing display metadata.
- `references/`: detailed schemas and source-quality guidance loaded only when needed.
- `scripts/`: deterministic helper code.
- `templates/`: reusable output skeletons.
- `assets/`: non-context resources such as icons, static files, or preview assets.

## Tool YAML

- `id`: Tool id referenced from `trismind/generated/agent.yaml`.
- `kind`: Tool kind, for example `http` or `custom`.
- `interpreter`: Runtime required by a custom tool, such as Python 3.11.
- `entry`: Source file for custom tools only.
- `export`: Exported callable path for custom tools.
- `name`: Tool display name. For Custom Tools, generated from `@tool(...)`.
- `description`: Tool purpose. For Custom Tools, generated from `@tool(...)`.
- `version`: Tool version generated by CLI or release flow.
- `author`: Tool author metadata generated by CLI or maintained through CLI.
- `license`: Tool license metadata generated by CLI or maintained through CLI.
- `capabilities`: Pure capability declarations. For Custom Tools, generated from `@tool(..., capabilities=[...])`; this field must not contain `allow`, `user_confirm`, `deny`, or `auto_permissions`.
- `schema.input`: Input contract. For Custom Tools, generated from function parameters, defaults, `Annotated`, `TypedDict`, `Literal`, and docstrings.
- `schema.output`: Output contract. For Custom Tools, generated from the return annotation and output `TypedDict`.
- `network.allowed_hosts`: Host allowlist for HTTP tools.
- `network.methods`: Allowed HTTP methods.
- `network.rate_limit`: Demo rate-limit metadata.
- `timeout`: Tool execution timeout. For Custom Tools, generated from `@tool(...)`.
- `audit_level`: Audit detail level. For Custom Tools, generated from `@tool(...)`.
- `retryable`: Whether the tool can be retried after failure. For Custom Tools, generated from `@tool(...)`.
- `errors`: Structured tool error catalog. For Custom Tools, generated from `@tool(...)` and/or docstrings.

For Custom Tools, `tool.yaml` is intentionally not minimal: it is the readable
contract view. The generated section should be produced from source/CLI sync,
not manually edited:

- `name` and `description` from `@tool(...)`.
- `capabilities` from `@tool(...)`.
- input schema from function parameters, defaults, `TypedDict`, `Literal`, and docstrings.
- output schema from the return annotation and output `TypedDict`.
- timeout, audit level, retry behavior, and errors from `@tool(...)` and docstrings.

Workspace mount policy does not belong in Custom Tool YAML. Runtime workspace
attributes decide the actual mount boundary. Permission control belongs in
`trismind/policy.yaml`, not in `tool.yaml`.

### Complete Custom Tool Example

`tools/local/market_research_exporter/` demonstrates a complete developer-facing custom tool:

- `tool.yaml`: editable locator section plus generated metadata/schema/runtime/error section.
- `tool.py`: `@tool` decorator, code-as-schema annotations, docstrings, path validation, capability declarations, error declarations, and output generation.
- `examples/input.json`: local payload example.
- `tests/test_exporter.py`: validation and write-path tests.
