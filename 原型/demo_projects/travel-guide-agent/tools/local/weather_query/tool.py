from typing import Any, Dict

from devkit.decorators import tool


@tool(
    name="weather_query",
    description="查询目的地指定日期的天气与季节建议。",
    input_schema={
        "type": "object",
        "properties": {
            "destination": {
                "type": "string",
                "description": "需要查询的城市或地区名称。",
            },
            "date": {
                "type": "string",
                "description": "查询日期，格式为 YYYY-MM-DD。",
            },
        },
        "required": ["destination", "date"],
    },
    output_schema={
        "type": "object",
        "properties": {
            "ok": {"type": "boolean", "description": "查询是否成功。"},
            "summary": {"type": "string", "description": "天气概况和季节建议。"},
        },
        "required": ["ok", "summary"],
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
        "summary": "stub weather result; verify with the live API before publishing",
    }
