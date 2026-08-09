"""私有 Tool: web_search。code-as-schema：签名类型注解 + docstring 自动生成 contract（doc §11.4）。"""
from devkit.decorators import tool
from typing import List, Dict, Optional


@tool(
    name="web_search",
    description="搜索公开信息源并返回结果摘要",
    capabilities=["web.read"],
    network={"allowed_hosts": ["www.japan.travel", "www.mlit.go.jp"], "methods": ["GET"]},
)
def run(query: str, limit: int = 10) -> List[Dict]:
    """搜索公开信息源并返回结果摘要

    Args:
        query: 参数说明
        limit: 参数说明

    Returns:
        [{"title": "", "url": "", "snippet": ""}]
    """
    return [{"title": "", "url": "", "snippet": ""}]
