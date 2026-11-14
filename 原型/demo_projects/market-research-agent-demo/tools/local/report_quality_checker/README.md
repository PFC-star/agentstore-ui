# report_quality_checker

Checks generated Markdown output before review/submission.

This is a small Custom Tool. Its `tool.yaml` only declares the capability it
needs (`workspace.read`). It does not decide whether that capability is allowed;
runtime control is resolved through `trismind/policy.yaml`.

For a complete Custom Tool template with interpreter metadata, `@tool`
code-as-schema, examples, and tests, see `tools/local/market_research_exporter/`.

## Input

- `table_text`: Markdown table content.
- `evidence_text`: Evidence log content.

## Output

- `ok`: Whether required columns and evidence are present.
- `missing_columns`: Missing required table columns.
- `evidence_count`: Number of detected source links.
