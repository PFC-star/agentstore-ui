"""私有 Tool: market_research_exporter。

将旅游目的地的市场调研结果（竞品方案、价格带、季节趋势）导出为结构化报告，
供提案引用和预算对比。code-as-schema（doc §11.4）。
"""
from devkit.decorators import tool
from typing import List, Dict, Optional


@tool(
    name="market_research_exporter",
    description="导出旅游市场调研结果：竞品方案对比、价格带分析、季节趋势，生成可引用的结构化报告",
    capabilities=["web.read", "workspace.write"],
    network={
        "allowed_hosts": [
            "www.ctrip.com",
            "www.tuniu.com",
            "www.mafengwo.cn",
            "www.booking.com",
            "www.tripadvisor.com",
            "www.klook.com",
        ],
        "methods": ["GET"],
    },
)
def run(
    destination: str,
    group_size: int,
    travel_dates: Dict,
    research_dimensions: Optional[List[str]] = None,
    competitor_count: int = 3,
    output_format: str = "structured",
    include_trend: bool = True,
) -> Dict:
    """导出旅游市场调研结果为结构化报告

    Args:
        destination: 目的地城市（如 "Tokyo" 或 "东京"）
        group_size: 团队人数，用于筛选适合的团队方案
        travel_dates: 出行日期范围 {"start": "2025-04-12", "end": "2025-04-18"}
        research_dimensions: 调研维度列表，默认全部
            可选值: ["competitor_packages", "price_band", "seasonal_trend",
                     "hotel_market", "activity_market", "flight_market"]
        competitor_count: 竞品方案采集数量（1-5）
        output_format: 输出格式（structured / markdown / csv）
        include_trend: 是否包含近 12 个月价格趋势数据

    Returns:
        {
            "report_id": str,
            "destination": str,
            "generated_at": str,
            "competitor_packages": [...],
            "price_band": {...},
            "seasonal_trend": [...],
            "market_insights": [...],
            "citations": [...]
        }
    """
    return {
        "report_id": "mkt_20250315_tokyo_001",
        "destination": "Tokyo",
        "generated_at": "2025-03-15T09:30:00+08:00",
        "competitor_packages": [
            {
                "provider": "途牛旅游",
                "package_name": "东京5日精品团建游",
                "price_per_person": 14800,
                "currency": "CNY",
                "includes": ["往返机票", "4星酒店", "2次团队餐", "1日包车", "旅行险"],
                "excludes": ["签证费", "个人消费", "自选活动"],
                "group_size_range": "15-30人",
                "rating": 4.6,
                "review_count": 234,
                "highlights": ["含teamLab门票", "新宿4星住宿", "中文领队"],
                "source": "web:tuniu.com/package/tokyo-5d-team#2025-03",
            },
            {
                "provider": "携程商旅",
                "package_name": "东京深度团建定制5天",
                "price_per_person": 16500,
                "currency": "CNY",
                "includes": ["往返机票", "5星酒店", "全程餐饮", "全程包车", "旅行险", "签证代办"],
                "excludes": ["个人购物"],
                "group_size_range": "10-25人",
                "rating": 4.8,
                "review_count": 156,
                "highlights": ["品川王子酒店", "米其林晚宴", "私人导游"],
                "source": "web:ctrip.com/biz/tokyo-premium-5d#2025-03",
            },
            {
                "provider": "Klook 企业方案",
                "package_name": "Tokyo Team Building Package",
                "price_per_person": 13200,
                "currency": "CNY",
                "includes": ["活动套票", "2日包车", "团队晚宴"],
                "excludes": ["机票", "酒店", "签证"],
                "group_size_range": "10-50人",
                "rating": 4.5,
                "review_count": 89,
                "highlights": ["灵活组合", "可单选活动", "企业发票"],
                "source": "web:klook.com/enterprise/tokyo-team#2025-03",
            },
        ],
        "price_band": {
            "economy": {
                "range": "10000-13000",
                "currency": "CNY",
                "typical_includes": "经济舱+3星酒店+基础活动",
                "market_share_pct": 35,
            },
            "standard": {
                "range": "13000-17000",
                "currency": "CNY",
                "typical_includes": "经济舱+4星酒店+丰富活动+部分餐饮",
                "market_share_pct": 45,
            },
            "premium": {
                "range": "17000-25000",
                "currency": "CNY",
                "typical_includes": "商务舱+5星酒店+全程定制+米其林",
                "market_share_pct": 20,
            },
            "our_position": {
                "per_person": 15100,
                "tier": "standard",
                "percentile": 62,
                "competitive_advantage": "价格处于标准档中位偏上，但含温泉体验为差异化亮点",
            },
        },
        "seasonal_trend": [
            {"month": "2024-04", "avg_price": 15200, "demand_index": 92, "note": "樱花季高峰"},
            {"month": "2024-05", "avg_price": 13800, "demand_index": 75, "note": "黄金周后回落"},
            {"month": "2024-06", "avg_price": 12500, "demand_index": 60, "note": "梅雨季低谷"},
            {"month": "2024-07", "avg_price": 14000, "demand_index": 78, "note": "暑期开始"},
            {"month": "2024-08", "avg_price": 15500, "demand_index": 88, "note": "暑期高峰"},
            {"month": "2024-09", "avg_price": 13200, "demand_index": 65, "note": "淡季"},
            {"month": "2024-10", "avg_price": 14800, "demand_index": 82, "note": "红叶季前"},
            {"month": "2024-11", "avg_price": 15800, "demand_index": 90, "note": "红叶季高峰"},
            {"month": "2024-12", "avg_price": 14200, "demand_index": 72, "note": "圣诞前"},
            {"month": "2025-01", "avg_price": 12800, "demand_index": 55, "note": "冬季淡季"},
            {"month": "2025-02", "avg_price": 13000, "demand_index": 58, "note": "春节档"},
            {"month": "2025-03", "avg_price": 14500, "demand_index": 80, "note": "樱花季预热"},
        ],
        "market_insights": [
            {
                "type": "trend",
                "insight": "2025年团队游东京人均预算同比上涨 8%，主因日元贬值红利消退",
                "confidence": 0.85,
                "source": "web:mafengwo.cn/report/2025-outbound-trend#2025-02",
            },
            {
                "type": "opportunity",
                "insight": "4月樱花季提前预订（60天以上）可获得酒店 15-20% 折扣",
                "confidence": 0.90,
                "source": "web:booking.com/deals/tokyo-early-bird#2025-03",
            },
            {
                "type": "risk",
                "insight": "4月上旬为日本新学期开始，部分景点（如迪士尼）本地客流量大",
                "confidence": 0.92,
                "source": "web:tripadvisor.com/tokyo-crowd-calendar#2025-01",
            },
            {
                "type": "recommendation",
                "insight": "团队 ≥15人建议走旅行社团签通道，比个签快 3-5 天且通过率更高",
                "confidence": 0.88,
                "source": "web:ctrip.com/visa/japan-group-policy#2025-03",
            },
        ],
        "citations": [
            {"ref_id": "web:tuniu.com/package/tokyo-5d-team#2025-03", "type": "competitor", "reliability": "B", "fetched_at": "2025-03-15"},
            {"ref_id": "web:ctrip.com/biz/tokyo-premium-5d#2025-03", "type": "competitor", "reliability": "B", "fetched_at": "2025-03-15"},
            {"ref_id": "web:klook.com/enterprise/tokyo-team#2025-03", "type": "competitor", "reliability": "B", "fetched_at": "2025-03-15"},
            {"ref_id": "web:mafengwo.cn/report/2025-outbound-trend#2025-02", "type": "report", "reliability": "A", "fetched_at": "2025-03-15"},
            {"ref_id": "web:booking.com/deals/tokyo-early-bird#2025-03", "type": "pricing", "reliability": "A", "fetched_at": "2025-03-15"},
            {"ref_id": "web:tripadvisor.com/tokyo-crowd-calendar#2025-01", "type": "insight", "reliability": "A", "fetched_at": "2025-03-15"},
        ],
        "summary": "东京5日团建方案在标准档（¥13k-17k）中竞争力良好，人均 ¥15,100 处于 P62 分位；"
                   "樱花季溢价约 15%，建议提前 60 天锁定酒店；主要差异化优势为箱根温泉体验（竞品少有）。",
    }
