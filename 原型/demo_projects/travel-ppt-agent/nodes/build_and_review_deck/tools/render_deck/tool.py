"""私有 Tool: render_deck（build_and_review_deck 专用）。code-as-schema（doc §11.4）。"""
from devkit.decorators import tool
from typing import List, Dict, Optional


@tool(
    name="render_deck",
    description="按页面规格批量渲染 PPTX",
    capabilities=["workspace.write"],
)
def run(specs: List[Dict], template: str, output_name: str) -> Dict:
    """按页面规格批量渲染 PPTX

    Args:
        specs: 参数说明
        template: 参数说明
        output_name: 参数说明

    Returns:
        {"status": "success", "artifact": output_name}
    """
    return {"status": "success", "artifact": output_name}
