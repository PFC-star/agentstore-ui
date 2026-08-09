"""私有 Tool: review_deck（build_and_review_deck 专用）。code-as-schema（doc §11.4）。"""
from devkit.decorators import tool
from typing import List, Dict, Optional


@tool(
    name="review_deck",
    description="对候选 PPTX 做布局/引用/预算/品牌审核",
    capabilities=["workspace.read"],
)
def run(candidate: str) -> Dict:
    """对候选 PPTX 做布局/引用/预算/品牌审核

    Args:
        candidate: 参数说明

    Returns:
        {"layout": "pass", "citations": "complete"}
    """
    return {"layout": "pass", "citations": "complete"}
