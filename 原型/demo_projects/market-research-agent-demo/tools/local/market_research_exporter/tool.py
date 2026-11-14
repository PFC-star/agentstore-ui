"""Custom Tool template: market_research_exporter.

This file demonstrates the recommended Custom Tool style from the DevKit design:

- Use a Python interpreter selected by `tool.yaml -> interpreter`.
- Use `@tool` for code-as-schema.
- Use the function signature, TypedDict, Literal, and docstrings so DevKit can
  generate input/output schema from source.
- Keep parameter boundary checks inside the tool implementation.
- Declare capabilities in `@tool`; do not hard-code allow/deny policy here.

DevKit source parser reads:
- `@tool(...)` for tool name, description, capabilities, timeout, audit level,
  and retry behavior.
- `export_report(...)` annotations/defaults for input schema.
- `ResearchRecord` and `ExportResult` TypedDict definitions for nested object
  and output schema.
- The function docstring for human-readable field descriptions and errors.

The import below is intentionally guarded so this demo file remains readable even
when the DevKit SDK is not installed in the local documentation repository.
"""

from __future__ import annotations

import re
from pathlib import Path, PurePosixPath
from typing import Annotated, Literal, TypedDict

try:
    from devkit.decorators import tool
except ImportError:  # pragma: no cover - documentation fallback for this demo repo.
    def tool(**_metadata):
        """Fallback decorator used only when DevKit SDK is unavailable."""

        def _wrap(func):
            func.__tool_metadata__ = _metadata
            return func

        return _wrap


class ResearchRecord(TypedDict):
    """Normalized market research fact."""

    competitor: Annotated[str, "Competitor or product name."]
    dimension: Annotated[str, "Research dimension, such as positioning or pricing."]
    claim: Annotated[str, "Normalized fact or claim extracted from evidence."]
    source_url: Annotated[str, "Evidence URL used to support the claim."]
    confidence: Annotated[Literal["high", "medium", "low"], "Confidence level assigned by the Agent."]


class ExportResult(TypedDict):
    """Result returned to the Agent after export."""

    ok: Annotated[bool, "Whether the export completed successfully."]
    markdown_path: Annotated[str, "Workspace-relative Markdown artifact path."]
    json_path: Annotated[str, "Workspace-relative JSON artifact path."]
    record_count: Annotated[int, "Number of records exported."]


@tool(
    name="market_research_exporter",
    description="Export normalized market research records into Markdown and JSON artifacts.",
    # Capabilities are declarations, not permission decisions.
    # DevKit combines them with trismind/policy.yaml into effective_policy.
    capabilities=["workspace.write", "data.export"],
    timeout="30s",
    audit_level="detailed",
    retryable=False,
    errors=[
        {
            "code": "INVALID_RECORDS",
            "retryable": False,
            "message": "Input records are empty or missing required fields.",
        },
        {
            "code": "INVALID_OUTPUT_PATH",
            "retryable": False,
            "message": "Output path must stay under workspace/output.",
        },
        {
            "code": "OUTPUT_EXISTS",
            "retryable": False,
            "message": "Output file already exists and overwrite is disabled.",
        },
    ],
    params={
        "records": {"type": "list", "required": True, "description": "待导出的规范化市场调研记录，每条需含 competitor、dimension、claim、source_url、confidence"},
        "output_dir": {"type": "str", "required": False, "description": "工作区相对输出目录，仅允许 workspace/output 下的路径"},
        "basename": {"type": "str", "required": False, "description": "输出文件名前缀（不含扩展名）"},
        "format": {"type": "str", "required": False, "description": "导出格式，本 demo 仅支持 markdown_and_json"},
    },
)
def export_report(
    records: Annotated[list[ResearchRecord], "Normalized market research records to export."],
    output_dir: Annotated[str, "Workspace-relative output directory under workspace/output."] = "workspace/output",
    basename: Annotated[str, "Output filename prefix without extension."] = "market-research-export",
    format: Annotated[Literal["markdown_and_json"], "Export format supported by this demo tool."] = "markdown_and_json",
) -> ExportResult:
    """Export normalized market research records.

    Args:
        records: Normalized market research facts. Each record must include
            competitor, dimension, claim, source_url, and confidence.
        output_dir: Workspace-relative output directory. The tool only allows
            paths under workspace/output.
        basename: Output filename prefix without extension.
        format: Export format. This demo supports markdown_and_json.

    Returns:
        Export status and generated artifact paths.

    Raises:
        ValueError: If records are empty, malformed, or output_dir is outside
            the allowed workspace/output boundary.
        FileExistsError: If output files already exist.
    """
    if format != "markdown_and_json":
        raise ValueError("Only markdown_and_json is supported.")
    if not records:
        raise ValueError("records must not be empty.")

    output_path = _safe_output_dir(output_dir)
    safe_basename = _safe_basename(basename)
    output_path.mkdir(parents=True, exist_ok=True)

    markdown_path = output_path / f"{safe_basename}.md"
    json_path = output_path / f"{safe_basename}.json"
    for path in (markdown_path, json_path):
        if path.exists():
            raise FileExistsError(f"{path} already exists.")

    normalized = [_validate_record(record) for record in records]
    markdown_path.write_text(_to_markdown(normalized), encoding="utf-8")
    json_path.write_text(_to_json(normalized), encoding="utf-8")

    return {
        "ok": True,
        "markdown_path": str(markdown_path),
        "json_path": str(json_path),
        "record_count": len(normalized),
    }


def _safe_output_dir(output_dir: str) -> Path:
    """Allow writes only under workspace/output."""
    path = PurePosixPath(output_dir)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("output_dir must be a relative path under workspace/output.")
    if path.parts[:2] != ("workspace", "output"):
        raise ValueError("output_dir must be under workspace/output.")
    return Path(*path.parts)


def _safe_basename(basename: str) -> str:
    """Restrict filenames so a caller cannot escape output_dir."""
    value = basename.strip()
    
    if not value or value in {".", ".."}:
        raise ValueError("basename must not be empty, '.', or '..'.")
    
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}", value):
        raise ValueError("basename may contain only letters, numbers, dots, dashes, and underscores, and must be 1-80 characters.")
    
    return value


def _validate_record(record: ResearchRecord) -> dict[str, str]:
    """Validate and normalize one record."""
    required = ["competitor", "dimension", "claim", "source_url", "confidence"]
    missing = [field for field in required if not str(record.get(field, "")).strip()]
    if missing:
        raise ValueError(f"record missing required fields: {', '.join(missing)}")
    confidence = record["confidence"]
    if confidence not in {"high", "medium", "low"}:
        raise ValueError("confidence must be high, medium, or low.")
    return {field: str(record[field]).strip() for field in required}


def _to_markdown(records: list[dict[str, str]]) -> str:
    """Render records as a Markdown table."""
    lines = [
        "| Competitor | Dimension | Claim | Source | Confidence |",
        "|---|---|---|---|---|",
    ]
    for record in records:
        lines.append(
            "| {competitor} | {dimension} | {claim} | {source_url} | {confidence} |".format(
                **{key: _escape_cell(value) for key, value in record.items()}
            )
        )
    return "\n".join(lines) + "\n"


def _to_json(records: list[dict[str, str]]) -> str:
    """Render records as stable pretty JSON."""
    import json

    return json.dumps(records, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def _escape_cell(value: str) -> str:
    """Escape Markdown table cell separators."""
    return value.replace("|", "\\|").replace("\n", " ")
