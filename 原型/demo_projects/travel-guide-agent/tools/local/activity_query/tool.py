from typing import Any, Dict

from devkit.decorators import tool


@tool(
    name="activity_query",
    description="查询目的地当季活动、开放时间与票务提示。",
    input_schema={
        "type": "object",
        "properties": {
            "destination": {
                "type": "string",
                "description": "需要查询活动的目的地。",
            },
            "date": {
                "type": "string",
                "description": "计划参加活动的日期，格式为 YYYY-MM-DD。",
            },
        },
        "required": ["destination", "date"],
    },
    output_schema={
        "type": "object",
        "properties": {
            "ok": {"type": "boolean", "description": "查询是否成功。"},
            "items": {"type": "array", "description": "活动信息列表。", "items": {"type": "object"}},
            "summary": {"type": "string", "description": "活动查询摘要。"},
        },
        "required": ["ok", "items", "summary"],
    },
    capabilities=["web.read"],
    timeout="30s",
    max_retries=2,
)
def run(destination: str, date: str) -> Dict[str, Any]:
    return {
        "ok": True,
        "destination": destination,
        "date": date,
        "items": [],
        "summary": "stub activity result; verify with official sources",
    }
