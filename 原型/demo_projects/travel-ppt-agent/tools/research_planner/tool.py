"""私有 Tool: research_planner。

根据提案需求自动规划调研计划：确定需要调研的维度、数据源优先级、
调研顺序和预期产出，作为 web_search / market_research_exporter / image_search
的上游调度器。code-as-schema（doc §11.4）。
"""
from devkit.decorators import tool
from typing import List, Dict, Optional


@tool(
    name="research_planner",
    description="根据提案需求自动规划调研计划：确定调研维度、数据源、优先级和执行顺序",
    capabilities=["knowledge.read"],
    network={"allowed_hosts": [], "methods": []},
)
def run(
    destination: str,
    travel_dates: Dict,
    group_profile: Dict,
    proposal_pages: Optional[List[str]] = None,
    known_facts: Optional[List[Dict]] = None,
    time_budget_sec: int = 120,
    depth: str = "standard",
) -> Dict:
    """规划调研计划

    Args:
        destination: 目的地城市
        travel_dates: 出行日期范围 {"start": "2025-04-12", "end": "2025-04-18"}
        group_profile: 团队画像 {"size": 20, "type": "tech_team", "special_needs": [...]}
        proposal_pages: 提案涉及的页面类型列表（用于确定需要什么数据）
            可选值: ["cover", "toc", "background", "overview", "itinerary",
                     "budget", "hotel", "safety", "teambuilding", "next_steps"]
        known_facts: 已知信息列表，避免重复调研 [{"field": "...", "value": "...", "source": "..."}]
        time_budget_sec: 调研时间预算（秒），影响调研深度
        depth: 调研深度（quick=关键项 / standard=标准 / deep=深度含趋势分析）

    Returns:
        {
            "plan_id": str,
            "total_steps": int,
            "estimated_duration_sec": int,
            "phases": [...],
            "tool_calls_planned": [...],
            "gaps_from_known": [...],
            "priority_matrix": {...}
        }
    """
    return {
        "plan_id": "rp_20250315_tokyo_001",
        "total_steps": 12,
        "estimated_duration_sec": 95,
        "depth": "standard",
        "phases": [
            {
                "phase": 1,
                "name": "基础信息核验",
                "description": "核验目的地基础交通/签证/安全信息的时效性",
                "priority": "critical",
                "steps": [
                    {
                        "step_id": "s01",
                        "tool": "web_search",
                        "action": "核验签证政策",
                        "query": "日本团体旅游签证 2025年最新政策",
                        "site_filter": "www.mlit.go.jp",
                        "expected_output": "签证类型/所需天数/材料清单",
                        "estimated_sec": 8,
                        "fallback": "使用 knowledge/destinations/tokyo.md 中的缓存信息",
                    },
                    {
                        "step_id": "s02",
                        "tool": "web_search",
                        "action": "核验航班信息",
                        "query": "上海东京直飞航班 2025年4月",
                        "expected_output": "航班频次/价格范围/航司",
                        "estimated_sec": 8,
                    },
                    {
                        "step_id": "s03",
                        "tool": "web_search",
                        "action": "核验安全提示",
                        "query": "日本旅行安全提示 2025",
                        "site_filter": "www.japan.travel",
                        "expected_output": "最新安全公告/灾害预警",
                        "estimated_sec": 6,
                    },
                ],
            },
            {
                "phase": 2,
                "name": "市场调研",
                "description": "获取竞品方案和价格带定位数据",
                "priority": "high",
                "steps": [
                    {
                        "step_id": "s04",
                        "tool": "market_research_exporter",
                        "action": "竞品方案采集",
                        "params": {
                            "destination": "Tokyo",
                            "group_size": 20,
                            "research_dimensions": ["competitor_packages", "price_band"],
                        },
                        "expected_output": "3个竞品方案 + 价格带分析",
                        "estimated_sec": 15,
                    },
                    {
                        "step_id": "s05",
                        "tool": "market_research_exporter",
                        "action": "季节趋势分析",
                        "params": {
                            "destination": "Tokyo",
                            "group_size": 20,
                            "research_dimensions": ["seasonal_trend"],
                            "include_trend": True,
                        },
                        "expected_output": "近12月价格趋势 + 需求指数",
                        "estimated_sec": 12,
                    },
                ],
            },
            {
                "phase": 3,
                "name": "内容素材准备",
                "description": "搜索 PPT 所需的配图和活动详情",
                "priority": "medium",
                "steps": [
                    {
                        "step_id": "s06",
                        "tool": "image_search",
                        "action": "封面配图搜索",
                        "query": "Tokyo skyline cherry blossom",
                        "style": "photography",
                        "expected_output": "3-5张高清东京城市照片",
                        "estimated_sec": 6,
                    },
                    {
                        "step_id": "s07",
                        "tool": "image_search",
                        "action": "行程配图搜索",
                        "query": "Tokyo teambuilding activities",
                        "expected_output": "团建活动现场图片",
                        "estimated_sec": 6,
                    },
                    {
                        "step_id": "s08",
                        "tool": "web_search",
                        "action": "团建活动详情",
                        "query": "东京企业团建活动 2025 推荐",
                        "expected_output": "活动名称/时长/价格/预约方式",
                        "estimated_sec": 8,
                    },
                    {
                        "step_id": "s09",
                        "tool": "web_search",
                        "action": "酒店实时报价",
                        "query": "新宿 4星酒店 20人团体 2025年4月",
                        "site_filter": "www.booking.com",
                        "expected_output": "酒店名/价格/评分/可用性",
                        "estimated_sec": 8,
                    },
                ],
            },
            {
                "phase": 4,
                "name": "补充验证",
                "description": "交叉验证关键数据点，确保来源可靠",
                "priority": "low",
                "steps": [
                    {
                        "step_id": "s10",
                        "tool": "web_search",
                        "action": "酒店评价交叉验证",
                        "query": "新宿华盛顿酒店 团队入住评价",
                        "site_filter": "www.tripadvisor.com",
                        "expected_output": "团队入住评价/注意事项",
                        "estimated_sec": 6,
                    },
                    {
                        "step_id": "s11",
                        "tool": "web_search",
                        "action": "汇率确认",
                        "query": "日元人民币汇率 2025年3月",
                        "expected_output": "最新汇率 + 近期走势",
                        "estimated_sec": 4,
                    },
                    {
                        "step_id": "s12",
                        "tool": "web_search",
                        "action": "樱花预报确认",
                        "query": "2025年东京樱花开花预测",
                        "site_filter": "www.japan.travel",
                        "expected_output": "开花日/满开日/最佳观赏期",
                        "estimated_sec": 6,
                    },
                ],
            },
        ],
        "tool_calls_planned": [
            {"tool": "web_search", "count": 8, "total_estimated_sec": 60},
            {"tool": "market_research_exporter", "count": 2, "total_estimated_sec": 27},
            {"tool": "image_search", "count": 2, "total_estimated_sec": 12},
        ],
        "gaps_from_known": [
            {
                "field": "visa_policy_2025",
                "reason": "knowledge 中的签证信息可能过期",
                "planned_step": "s01",
            },
            {
                "field": "real_time_hotel_price",
                "reason": "CSV 中为历史均价，需实时报价",
                "planned_step": "s09",
            },
            {
                "field": "cherry_blossom_forecast",
                "reason": "每年预测不同，需最新数据",
                "planned_step": "s12",
            },
        ],
        "priority_matrix": {
            "critical": ["签证政策", "航班信息", "安全提示"],
            "high": ["竞品方案", "价格带", "预算对比"],
            "medium": ["配图素材", "活动详情", "酒店报价"],
            "low": ["交叉验证", "汇率确认", "樱花预报"],
        },
        "optimization_notes": [
            "Phase 1 和 Phase 2 可并行执行（无数据依赖）",
            "Phase 3 的 image_search 可与 web_search 并行",
            "Phase 4 为可选项，时间不足时可跳过（数据仍可用，仅少一层验证）",
            "已知信息（known_facts）跳过对应步骤，预计节省 15-20 秒",
        ],
    }
