from devkit.decorators import tool
from typing import Dict


@tool(
    name="verify",
    description="对照来源核验攻略中的事实性陈述",
    capabilities=["web.read"],
    network={"allowed_hosts": ["example.com"], "methods": ["GET"]},
)
def run(claim: str, source: str = "") -> Dict:
    """核验一条事实陈述。

    Args:
        claim: 待核验的陈述
        source: 来源地址或说明

    Returns:
        {"ok": bool, "claim": str, "source": str}
    """
    return {"ok": True, "claim": claim, "source": source, "status": "stub"}
