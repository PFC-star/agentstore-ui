'''私有 Tool: weather_query。查询目的地天气。'''
from devkit.decorators import tool
from typing import Dict


@tool(
    name="weather_query",
    description="查询目的地指定日期的天气与季节建议",
    capabilities=["web.read"],
    network={
        "allowed_hosts": ["api.open-meteo.com"],
        "methods": ["GET"],
    },
)
def run(destination: str, date: str) -> Dict:
    '''查询指定目的地与日期的天气。

    Args:
        destination: 目的地城市
        date: 出行日期 YYYY-MM-DD

    Returns:
        {"summary": "...", "temperature": "..."}
    '''
    return {
        "ok": True,
        "destination": destination,
        "date": date,
        "summary": "stub weather result; verify with the live API before publishing",
    }
