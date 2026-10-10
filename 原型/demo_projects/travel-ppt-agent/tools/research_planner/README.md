# research_planner

## Purpose

调研计划规划工具。在正式执行调研（web_search / market_research_exporter / image_search）
之前，先根据提案需求和已知信息，自动规划最优的调研路径。

它是 Agent 内部的"调研调度器"：
1. 分析提案需要什么数据
2. 检查已有知识库中哪些信息可复用
3. 确定哪些信息需要联网获取
4. 规划执行顺序和并行策略
5. 预估时间预算和 token 消耗

## 为什么需要它

直接让 Agent 逐个调用 web_search 会导致：
- 重复查询已有信息（浪费时间和 token）
- 遗漏关键维度（临时想到才去查）
- 无法并行优化（不知道哪些步骤可以同时执行）
- 无法预估完成时间（用户等待体验差）

research_planner 解决这些问题：先规划再执行，like a research coordinator。

## Input

| 字段 | 类型 | 必需 | 说明 |
|---|---|---|---|
| `destination` | string | 是 | 目的地城市 |
| `travel_dates` | object | 是 | `{start, end}` |
| `group_profile` | object | 是 | 团队画像（人数/类型/特殊需求） |
| `proposal_pages` | string[] | 否 | 提案页面类型，决定需要什么数据 |
| `known_facts` | object[] | 否 | 已知信息，跳过重复调研 |
| `time_budget_sec` | int | 否 | 时间预算，影响调研深度 |
| `depth` | string | 否 | quick / standard / deep |

## Output

```json
{
  "plan_id": "rp_20250315_tokyo_001",
  "total_steps": 12,
  "estimated_duration_sec": 95,
  "phases": [
    {
      "phase": 1,
      "name": "基础信息核验",
      "priority": "critical",
      "steps": [
        {
          "step_id": "s01",
          "tool": "web_search",
          "action": "核验签证政策",
          "query": "...",
          "expected_output": "签证类型/所需天数/材料清单",
          "estimated_sec": 8
        }
      ]
    }
  ],
  "tool_calls_planned": [...],
  "gaps_from_known": [...],
  "priority_matrix": {...},
  "optimization_notes": [...]
}
```

## 调研深度说明

| 深度 | 预计步骤 | 预计时间 | 适用场景 |
|---|---|---|---|
| quick | 4-6 步 | 30-50s | 快速估算/需求阶段 |
| standard | 10-14 步 | 80-120s | 正式提案生产 |
| deep | 16-22 步 | 150-200s | 高端定制/竞品深度分析 |

## 优化策略

- **跳过已知**：known_facts 中的信息直接复用，标记来源
- **并行分组**：无数据依赖的步骤分到同一 phase 内并行执行
- **降级策略**：时间不足时按 priority 从 low 开始裁剪
- **缓存利用**：7 天内同目的地调研结果可部分复用

## 使用场景

- prepare_trip_context 节点在开始调研前调用，获取执行计划
- 主 Agent 在生成 Plan 时调用，预估 Workflow 耗时
- 单页优化时调用，确定需要更新哪些数据
