"""私有 Tool: web_search。code-as-schema：签名类型注解 + docstring 自动生成 contract（doc §11.4）。"""
from devkit.decorators import tool
from typing import List, Dict, Optional


@tool(
    name="web_search",
    description="搜索公开信息源并返回结构化结果摘要，支持限定站点和语言",
    capabilities=["web.read"],
    network={
        "allowed_hosts": [
            "www.japan.travel",
            "www.mlit.go.jp",
            "www.jnto.go.jp",
            "www.narita-airport.jp",
            "www.haneda-airport.jp",
            "www.jreast.co.jp",
            "www.booking.com",
            "www.tripadvisor.com",
        ],
        "methods": ["GET"],
    },
)
def run(
    query: str,
    limit: int = 10,
    site_filter: Optional[str] = None,
    language: str = "ja",
    freshness: str = "recent",
) -> List[Dict]:
    """搜索公开信息源并返回结构化结果摘要

    Args:
        query: 搜索关键词，支持自然语言或精确短语（用引号包裹）
        limit: 最大返回条数，范围 1-20
        site_filter: 限定搜索站点域名，如 "japan.travel"
        language: 搜索语言偏好（ja/en/zh）
        freshness: 时效性要求（recent=最近3月 / any=不限）

    Returns:
        [{"title": "...", "url": "...", "snippet": "...", "published_date": "...", "source_reliability": "A|B|C"}]
    """
    return [
        {
            "title": "2025年春季 東京桜開花予想",
            "url": "https://www.japan.travel/sakura-forecast-2025",
            "snippet": "2025年東京の桜は3月22日頃に開花、3月末〜4月上旬に満開を迎える見込み。",
            "published_date": "2025-02-15",
            "source_reliability": "A",
        },
        {
            "title": "成田空港 ターミナル間移動ガイド",
            "url": "https://www.narita-airport.jp/terminal-guide",
            "snippet": "第1〜第3ターミナル間は無料シャトルバス（5分間隔）で接続。",
            "published_date": "2025-01-10",
            "source_reliability": "A",
        },
    ]
