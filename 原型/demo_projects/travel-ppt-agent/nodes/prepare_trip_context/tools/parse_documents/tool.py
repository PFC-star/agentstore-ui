"""私有 Tool: parse_documents（prepare_trip_context 专用）。code-as-schema（doc §11.4）。"""
from devkit.decorators import tool
from typing import List, Dict, Optional


@tool(
    name="parse_documents",
    description="解析 PDF/Excel/PPTX 材料并抽取结构化要点",
    capabilities=["workspace.read"],
)
def run(paths: List[str]) -> Dict:
    """解析 PDF/Excel/PPTX 材料并抽取结构化要点

    Args:
        paths: 参数说明

    Returns:
        {"sections": [], "citations": []}
    """
    return {"sections": [], "citations": []}
