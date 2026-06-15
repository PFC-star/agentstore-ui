# market_research_exporter

This is a complete Custom Tool example for developers.

## Files

- `tool.yaml`: Developer-readable tool overview. The top section is the editable locator/runtime entry; the generated section is synced from source so developers can inspect metadata, capabilities, schemas, runtime controls, and errors without opening Python.
- `tool.py`: Python implementation using `@tool` code-as-schema style. The decorator, type annotations, `TypedDict`, `Literal`, defaults, and docstrings are the source of truth for generated metadata and input/output schema.
- `examples/input.json`: Example payload for manual testing.
- `tests/test_exporter.py`: Minimal unit tests that exercise validation and export behavior.

## Development Notes

- Keep `tool.yaml` complete enough for developers to inspect. Generated fields should be updated by CLI from source, not hand-edited.
- Put capability declarations in `@tool(...)`; CLI sync writes them into `tool.yaml` for readability. Do not put `allow`, `user_confirm`, `deny`, `auto_permissions`, or `auto_allow` in a custom tool definition.
- Put `allow`/`deny`/`user_confirm` strategy in `trismind/policy.yaml`.
- Prefer Python type annotations and docstrings over hand-written YAML schemas.
- Use the `interpreter` block to tell DevKit which runtime should execute the tool.
- Use `@tool(...)` in code for code-as-schema and implementation-level metadata such as capabilities, timeout, audit level, retry behavior, and error catalog.
- Keep workspace mount policy outside the tool definition. Runtime workspace attributes decide what can actually be mounted.
- Keep destructive or external side effects behind explicit capability declarations.
- Use `/tool validate market_research_exporter` after editing.

## CLI Editing Flow

```text
/tool new market_research_exporter --kind custom --language python
/edit tools/market_research_exporter/tool.yaml
/edit tools/market_research_exporter/tool.py
/tool validate market_research_exporter
/tool test market_research_exporter
```

## Capability vs Permission

For Custom Tools, source is the source of truth for metadata, capabilities,
input schema, and output schema. `tool.yaml` mirrors that parsed contract so
developers can review it quickly.

`trismind/policy.yaml` answers: "Should this Agent allow, deny, or ask the user before using that capability?"

## Expected Commands

```text
/tool validate market_research_exporter
/tool test market_research_exporter
```
