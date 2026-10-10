# market_research_exporter

## Purpose

旅游市场调研导出工具。针对指定目的地，自动采集竞品方案、分析价格带定位、
获取季节趋势数据，并生成结构化调研报告，供提案中的"方案对比"和"预算说服力"页面引用。

## 核心能力

1. **竞品方案采集**：从携程/途牛/Klook 等平台获取同目的地团队方案
2. **价格带分析**：确定经济/标准/高端三档价格范围及我方定位
3. **季节趋势**：近 12 个月价格与需求变化，辅助时间决策
4. **市场洞察**：趋势/机会/风险/建议四类结构化 insight

## Input

| 字段 | 类型 | 必需 | 说明 |
|---|---|---|---|
| `destination` | string | 是 | 目的地城市名 |
| `group_size` | int | 是 | 团队人数，筛选合适方案 |
| `travel_dates` | object | 是 | `{start, end}` 出行日期 |
| `research_dimensions` | string[] | 否 | 调研维度子集，默认全部 |
| `competitor_count` | int | 否 | 竞品数量 1-5，默认 3 |
| `output_format` | string | 否 | structured / markdown / csv |
| `include_trend` | bool | 否 | 是否含趋势数据，默认 true |

### research_dimensions 可选值

- `competitor_packages` — 竞品整包方案
- `price_band` — 价格带分析
- `seasonal_trend` — 季节趋势
- `hotel_market` — 酒店市场行情
- `activity_market` — 活动/体验市场
- `flight_market` — 机票市场行情

## Output

```json
{
  "report_id": "mkt_20250315_tokyo_001",
  "destination": "Tokyo",
  "generated_at": "2025-03-15T09:30:00+08:00",
  "competitor_packages": [
    {
      "provider": "途牛旅游",
      "package_name": "东京5日精品团建游",
      "price_per_person": 14800,
      "includes": [...],
      "excludes": [...],
      "rating": 4.6,
      "source": "web:tuniu.com/..."
    }
  ],
  "price_band": {
    "economy": {"range": "10000-13000", ...},
    "standard": {"range": "13000-17000", ...},
    "premium": {"range": "17000-25000", ...},
    "our_position": {"per_person": 15100, "percentile": 62, ...}
  },
  "seasonal_trend": [
    {"month": "2024-04", "avg_price": 15200, "demand_index": 92, ...}
  ],
  "market_insights": [
    {"type": "trend|opportunity|risk|recommendation", "insight": "...", "source": "..."}
  ],
  "citations": [...],
  "summary": "一句话市场定位结论"
}
```

## 使用场景

- **提案方案页**：引用竞品对比数据说明我方差异化
- **预算页**：引用价格带定位证明性价比
- **下一步页**：引用季节趋势辅助决策时机
- **需求收集阶段**：快速给用户一个市场概况

## 数据来源与可靠性

| 来源 | 可靠性 | 更新频率 |
|---|---|---|
| 携程商旅 | B 级（价格实时变动） | 每日 |
| 途牛旅游 | B 级 | 每日 |
| Klook 企业 | B 级 | 每周 |
| 马蜂窝报告 | A 级（综合分析） | 每月/季 |
| Booking.com | A 级（价格权威） | 实时 |
| TripAdvisor | A 级（评价权威） | 每日 |

## 注意事项

- 竞品价格有时效性，报告生成后 7 天内有效
- 季节趋势基于历史数据，不代表未来价格承诺
- 所有价格均为 CNY，如需其他币种需指定 currency 参数
