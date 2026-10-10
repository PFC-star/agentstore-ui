"""私有 Tool: extract_slide（optimize_target_slides 专用）。code-as-schema（doc §11.4）。"""
from devkit.decorators import tool
from typing import List, Dict, Optional


@tool(
    name="extract_slide",
    description="从基准 PPTX 中抽取指定页面及其关联依赖（母版/图片/引用链），用于定向优化",
    capabilities=["workspace.read"],
)
def run(
    baseline: str,
    slide_id: str,
    include_master: bool = True,
    include_linked_assets: bool = True,
) -> Dict:
    """从基准 PPTX 抽取目标页及其依赖

    Args:
        baseline: 基准 PPTX 文件路径
        slide_id: 目标页 ID（如 slide_08）
        include_master: 是否包含母版布局信息
        include_linked_assets: 是否提取页面引用的图片/图表资源

    Returns:
        {"slide": {...}, "dependencies": [...], "master_layout": {...}, "assets": [...]}
    """
    return {
        "slide": {
            "id": slide_id,
            "title": "预算总览",
            "layout_type": "data_page",
            "content": {
                "heading": "东京 5 日团建预算明细",
                "body_text": "人均 ¥15,000 | 总计 ¥300,000（含税）",
                "chart_type": "stacked_bar",
                "data_source": "budget:Q2预算.xlsx:Sheet1",
            },
            "visual_spec": {
                "background": "#FFFFFF",
                "accent_color": "#2563EB",
                "font_title": "PingFang SC Semibold 24pt",
                "font_body": "PingFang SC Regular 14pt",
            },
        },
        "dependencies": [
            {"type": "data_source", "ref": "budget:Q2预算.xlsx:Sheet1"},
            {"type": "image", "ref": "assets/chart_budget_breakdown.png"},
            {"type": "citation", "ref": "web:booking.com/tokyo-hotels#2025-03"},
        ],
        "master_layout": {
            "name": "数据展示-左图右表",
            "slots": ["title", "subtitle", "chart_area", "legend", "footer"],
            "brand_template": "brand_2024_v3.pptx",
        },
        "assets": [
            {"path": "assets/chart_budget_breakdown.png", "size_kb": 145, "resolution": "1920x1080"},
        ],
    }
