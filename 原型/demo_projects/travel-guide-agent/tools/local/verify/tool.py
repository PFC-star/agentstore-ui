from typing import Any, Dict

from devkit.decorators import tool


@tool(
    name="verify",
    description="对照来源核验攻略中的事实性陈述。",
    input_schema={
        "type": "object",
        "properties": {
            "claim": {"type": "string", "description": "需要核验的事实性陈述。"},
            "source": {"type": "string", "description": "用于核验的来源地址或说明。"},
        },
        "required": ["claim"],
    },
    output_schema={
        "type": "object",
        "properties": {
            "ok": {"type": "boolean", "description": "核验过程是否成功。"},
            "status": {"type": "string", "description": "核验结果。"},
            "claim": {"type": "string", "description": "原始陈述。"},
            "source": {"type": "string", "description": "实际使用的来源。"},
        },
        "required": ["ok", "status", "claim"],
    },
    capabilities=["web.read"],
    timeout="30s",
    max_retries=1,
)
def run(claim: str, source: str = "") -> Dict[str, Any]:
    return {"ok": True, "claim": claim, "source": source, "status": "stub"}
