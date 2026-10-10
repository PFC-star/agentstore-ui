"""私有 Tool: image_search — 搜索高质量免版权图片用于 PPT 配图。code-as-schema（doc §11.4）。"""
from devkit.decorators import tool
from typing import List, Dict, Optional


@tool(
    name="image_search",
    description="搜索高质量免版权图片，用于 PPT 页面配图（支持关键词/风格/尺寸筛选）",
    capabilities=["web.read"],
    network={
        "allowed_hosts": [
            "api.unsplash.com",
            "pixabay.com",
            "api.pexels.com",
        ],
        "methods": ["GET"],
    },
    params={
        "query": {"type": "str", "required": True, "description": "搜索关键词（建议用英文获取更多结果）"},
        "style": {"type": "str", "required": False, "description": "图片风格（photography/illustration/minimal）"},
        "orientation": {"type": "str", "required": False, "description": "方向（landscape/portrait/square）"},
        "min_width": {"type": "int", "required": False, "description": "最小宽度（像素），PPT 建议 ≥1920"},
        "limit": {"type": "int", "required": False, "description": "最大返回条数"},
        "color_tone": {"type": "str", "required": False, "description": "色调偏好（warm/cool/neutral），可选"},
    },
)
def run(
    query: str,
    style: str = "photography",
    orientation: str = "landscape",
    min_width: int = 1920,
    limit: int = 5,
    color_tone: Optional[str] = None,
) -> List[Dict]:
    """搜索高质量免版权图片

    Args:
        query: 搜索关键词（建议用英文获取更多结果）
        style: 图片风格（photography/illustration/minimal）
        orientation: 方向（landscape/portrait/square）
        min_width: 最小宽度（像素），PPT 建议 ≥1920
        limit: 最大返回条数
        color_tone: 色调偏好（warm/cool/neutral），可选

    Returns:
        [{"url": "...", "thumbnail": "...", "width": int, "height": int, "photographer": "...", "license": "...", "tags": [...]}]
    """
    return [
        {
            "url": "https://images.unsplash.com/photo-tokyo-tower-sunset",
            "thumbnail": "https://images.unsplash.com/photo-tokyo-tower-sunset?w=400",
            "width": 3840,
            "height": 2160,
            "photographer": "Masashi Wakui",
            "license": "Unsplash License (free for commercial use)",
            "tags": ["tokyo", "tower", "sunset", "cityscape", "japan"],
            "color_dominant": "#1a1a2e",
            "quality_score": 0.94,
        },
        {
            "url": "https://images.unsplash.com/photo-shibuya-crossing",
            "thumbnail": "https://images.unsplash.com/photo-shibuya-crossing?w=400",
            "width": 4096,
            "height": 2304,
            "photographer": "Jezael Melgoza",
            "license": "Unsplash License (free for commercial use)",
            "tags": ["shibuya", "crossing", "people", "night", "tokyo"],
            "color_dominant": "#2d3436",
            "quality_score": 0.91,
        },
        {
            "url": "https://images.unsplash.com/photo-senso-ji-temple",
            "thumbnail": "https://images.unsplash.com/photo-senso-ji-temple?w=400",
            "width": 3600,
            "height": 2400,
            "photographer": "Su San Lee",
            "license": "Unsplash License (free for commercial use)",
            "tags": ["asakusa", "temple", "traditional", "red", "lantern"],
            "color_dominant": "#c0392b",
            "quality_score": 0.89,
        },
    ]
