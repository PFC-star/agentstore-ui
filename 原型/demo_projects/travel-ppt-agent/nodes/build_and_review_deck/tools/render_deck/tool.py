"""私有 Tool: render_deck（build_and_review_deck 专用）。code-as-schema（doc §11.4）。"""
from devkit.decorators import tool
from typing import List, Dict, Optional


@tool(
    name="render_deck",
    description="按页面规格和品牌模板批量渲染 PPTX，支持增量渲染和格式校验",
    capabilities=["workspace.write"],
)
def run(
    specs: List[Dict],
    template: str,
    output_name: str,
    render_mode: str = "full",
    quality_check: bool = True,
) -> Dict:
    """按页面规格批量渲染 PPTX

    Args:
        specs: 页面规格列表，每项含 page_id/title/content/layout/visual_spec
        template: 品牌模板文件路径（工作区相对路径）
        output_name: 输出 PPTX 文件名
        render_mode: 渲染模式（full=全量 / incremental=增量仅渲染变更页）
        quality_check: 渲染后是否自动执行格式校验（字体溢出/图片分辨率/配色合规）

    Returns:
        {"status": "success", "artifact": str, "pages_rendered": int, "warnings": [...]}
    """
    return {
        "status": "success",
        "artifact": output_name,
        "pages_rendered": 12,
        "file_size_mb": 8.4,
        "render_duration_ms": 4520,
        "warnings": [
            {"page": 5, "type": "image_low_res", "detail": "景点图片分辨率低于 300dpi，建议替换"},
            {"page": 9, "type": "text_overflow", "detail": "正文超出文本框 2 行，建议精简"},
        ],
        "quality_check_result": {
            "font_compliance": "pass",
            "color_compliance": "pass",
            "layout_compliance": "warning",
            "total_issues": 2,
        },
    }
