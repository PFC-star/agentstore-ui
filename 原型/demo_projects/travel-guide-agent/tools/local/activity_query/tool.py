'''私有 Tool: activity_query。查询目的地活动。'''
from devkit.decorators import tool
from typing import Dict


@tool(
    name="activity_query",
    description="查询目的地当季活动、开放时间与票务提示",
    capabilities=["web.read"],
    network={
        "allowed_hosts": ["example.com"],
        "methods": ["GET"],
    },
)
def run(destination: str, date: str) -> Dict:
    '''查询目的地活动信息。

    Args:
        destination: 目的地城市
        date: 出行日期 YYYY-MM-DD

    Returns:
        {"summary": "...", "items": [...]}
    '''
    return {
        "ok": True,
        "destination": destination,
        "date": date,
        "items": [],
        "summary": "stub activity result; verify with official sources",
    }
