"""私有 Tool: publish_delivery（deliver_deck 专用）。code-as-schema（doc §11.4）。"""
from devkit.decorators import tool
from typing import List, Dict, Optional


@tool(
    name="publish_delivery",
    description="发布交付并原子切换正式别名",
    capabilities=["content.publish"],
)
def run(candidate: str, alias: str) -> Dict:
    """发布交付并原子切换正式别名

    Args:
        candidate: 参数说明
        alias: 参数说明

    Returns:
        {"published": True, "alias": alias}
    """
    return {"published": True, "alias": alias}
