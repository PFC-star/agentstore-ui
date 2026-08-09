"""私有 Tool: extract_slide（optimize_target_slides 专用）。code-as-schema（doc §11.4）。"""
from devkit.decorators import tool
from typing import List, Dict, Optional


@tool(
    name="extract_slide",
    description="从基准 PPTX 抽取目标页及其依赖",
    capabilities=["workspace.read"],
)
def run(baseline: str, slide_id: str) -> Dict:
    """从基准 PPTX 抽取目标页及其依赖

    Args:
        baseline: 参数说明
        slide_id: 参数说明

    Returns:
        {"slide": slide_id, "dependencies": []}
    """
    return {"slide": slide_id, "dependencies": []}
