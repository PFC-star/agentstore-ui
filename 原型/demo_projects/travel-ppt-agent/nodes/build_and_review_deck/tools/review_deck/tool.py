"""私有 Tool: review_deck（build_and_review_deck 专用）。code-as-schema（doc §11.4）。"""
from devkit.decorators import tool
from typing import List, Dict, Optional


@tool(
    name="review_deck",
    description="对候选 PPTX 执行四维审核（布局/引用/预算/品牌），生成结构化审核报告",
    capabilities=["workspace.read"],
)
def run(
    candidate: str,
    review_dimensions: Optional[List[str]] = None,
    strict_mode: bool = False,
) -> Dict:
    """对候选 PPTX 做布局/引用/预算/品牌审核

    Args:
        candidate: 候选 PPTX 文件路径
        review_dimensions: 审核维度列表，默认全部（layout/citations/budget/brand）
        strict_mode: 严格模式下任何 warning 都视为 fail

    Returns:
        {"overall": "pass|fail", "dimensions": {...}, "issues": [...], "score": float}
    """
    return {
        "overall": "pass",
        "score": 0.92,
        "dimensions": {
            "layout": {
                "status": "pass",
                "score": 0.95,
                "checks": [
                    {"rule": "一页一核心", "result": "pass", "pages_checked": 12},
                    {"rule": "正文不超6行", "result": "pass", "violations": []},
                    {"rule": "留白≥30%", "result": "warning", "violations": [5, 9]},
                ],
            },
            "citations": {
                "status": "pass",
                "score": 0.90,
                "total_claims": 28,
                "cited_claims": 26,
                "uncited_claims": [
                    {"page": 7, "claim": "温泉对肌肉恢复有显著效果", "severity": "low"},
                    {"page": 11, "claim": "回程航班准点率 95%", "severity": "medium"},
                ],
                "expired_sources": [],
            },
            "budget": {
                "status": "pass",
                "score": 0.98,
                "total_referenced": 15,
                "consistent_with_source": 15,
                "currency_format_correct": True,
                "tax_labels_present": True,
            },
            "brand": {
                "status": "pass",
                "score": 0.88,
                "font_compliance": True,
                "color_palette_match": True,
                "logo_safe_zone": True,
                "footer_format": True,
                "issues": [
                    {"page": 3, "type": "secondary_color_deviation", "detail": "辅色偏差 ΔE=3.2，在可接受范围边缘"}
                ],
            },
        },
        "summary": "12 页提案整体质量优良，2 处引用缺失（低优先级），2 页留白不足建议优化",
    }
