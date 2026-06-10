### 11.8 运行能力档位配置说明

运行能力档位（`basic` vs `advanced`）定义 Agent 可使用的资源、工具范围和复杂度上限。本节说明两档的能力边界、配置合成规则和运行策略，对齐总纲 V2 §6.6。

---

#### 11.8.1 能力档位概述

| 档位 | 适用场景 | 典型能力 | 资源限制 |
|------|----------|----------|----------|
| **basic** | 简单问答、轻量处理、快速验证 | 单工具调用、简单产物、短时任务 | 低成本、短时限、少量工具 |
| **advanced** | 长任务、多步骤、复杂产物 | 多工具编排、并行调用、复杂推理 | 高成本、长时限、完整工具集 |

**关键区别**（对齐总纲 V2 §6.6）：
- 运行能力档位**不决定工具权限**：工具是否启用、路径是否越权、是否需要确认，由权限策略与 `effective_policy` 决定
- 档位**决定资源上限**：最大时长、成本、并发度、工具调用次数
- 档位**影响 Agent 行为**：advanced 档允许更复杂的计划和推理

---

#### 11.8.2 basic 档能力清单

##### 允许的工具类型

| 工具类型 | basic 档限制 |
|----------|--------------|
| Builtin Tool | 仅基础工具（text_analyzer, markdown_renderer, json_parser） |
| Custom Tool | 允许，但单 session 最多调用 20 次 |
| MCP Tool | 仅只读工具（如 github_mcp 的 read 操作） |
| Skill | 仅简单 Skill（不含嵌套 Skill 调用） |

##### 资源限制

| 资源 | basic 档限制 | 说明 |
|------|--------------|------|
| 最大时长 | 5 分钟 | 超时后自动终止 |
| 最大成本 | $0.50 | 超出后拒绝继续 |
| 最大 token | 50K output | 输出 token 上限 |
| 并发工具调用 | 1 | 串行执行，不支持并行 |
| Workspace 写入 | 5 个文件 | 单 session 最多生成 5 个文件 |
| 外部 API 调用 | 10 次 | 网络工具单 session 最多 10 次 |

##### 行为约束

- **禁止生成计划**：`plan_control` 强制为 `none`（忽略用户设置）
- **禁止多轮推理**：单轮对话，不支持 `/run` 后追加 prompt
- **禁止复杂产物**：输出限制为单个文件或简单 JSON

---

#### 11.8.3 advanced 档能力清单

##### 允许的工具类型

| 工具类型 | advanced 档能力 |
|----------|----------------|
| Builtin Tool | 完整工具集 |
| Custom Tool | 无限制调用（受 rate_limit 约束） |
| MCP Tool | 完整权限（读写、订阅、推送） |
| Skill | 支持嵌套 Skill、Skill 组合编排 |

##### 资源限制

| 资源 | advanced 档限制 | 说明 |
|------|----------------|------|
| 最大时长 | 30 分钟 | 可配置更长（项目级或运行时覆盖） |
| 最大成本 | $10.00 | 可配置更高 |
| 最大 token | 500K output | 输出 token 上限 |
| 并发工具调用 | 5 | 支持并行编排（如同时调用多个搜索 API） |
| Workspace 写入 | 100 个文件 | 支持复杂产物（如批量生成报告） |
| 外部 API 调用 | 1000 次 | 支持大规模数据收集 |

##### 行为能力

- **支持所有 plan_control 档**：none / locked / editable
- **支持多轮对话**：`/run` 后可追加 prompt，共享上下文
- **支持复杂推理**：多步骤计划、条件分支、循环处理
- **支持复杂产物**：多文件、嵌套结构、大型表格

---

#### 11.8.4 配置文件：.trismind/config.toml

**文件位置**：`.trismind/config.toml`（项目级默认配置）

**完整示例**：

```toml
# .trismind/config.toml

# ==================== 运行能力档位 ====================
[run]
default_capability_tier = "advanced"     # 默认档位：basic / advanced
default_plan_control = "locked"          # plan_control 默认档：none / locked / editable

# ==================== 资源限制（覆盖档位默认值）====================
[run.limits]
max_duration = "30m"                     # 最大运行时长
max_cost = 10.00                         # 最大成本（美元）
max_output_tokens = 500000               # 最大输出 token
max_concurrent_tools = 5                 # 最大并发工具调用数
max_workspace_files = 100                # 最大 Workspace 文件数
max_api_calls = 1000                     # 最大外部 API 调用次数

# ==================== 重试与超时策略 ====================
[run.retry]
max_retries = 3                          # 工具调用失败最大重试次数
backoff = "exponential"                  # 退避策略：linear / exponential / fixed
initial_delay = "1s"                     # 初始延迟
max_delay = "30s"                        # 最大延迟

[run.timeout]
tool_default = "30s"                     # 工具调用默认超时
network_default = "15s"                  # 网络请求默认超时
llm_default = "60s"                      # LLM 调用默认超时

# ==================== Trace 与审计 ====================
[run.trace]
level = "standard"                       # Trace 级别：none / standard / detailed
include_payloads = true                  # 是否记录完整 payload
redact_secrets = true                    # 是否脱敏凭据
retention_days = 30                      # Trace 保留天数

# ==================== Artifact 输出策略 ====================
[run.artifacts]
output_format = "markdown"               # 默认输出格式：markdown / json / yaml
auto_index = true                        # 是否自动生成 index.md
compress_large_files = true              # 是否压缩大文件（>1MB）
max_file_size = "50MB"                   # 单文件大小上限

# ==================== 失败降级策略 ====================
[run.fallback]
on_timeout = "graceful_stop"             # 超时行为：graceful_stop / force_stop / extend
on_cost_exceeded = "stop"                # 超出成本：stop / downgrade / continue
on_tool_failure = "retry_then_skip"      # 工具失败：retry_then_skip / fail_fast / ignore

# ==================== 并发与并行控制 ====================
[run.concurrency]
max_parallel_tools = 5                   # 最大并行工具数（advanced 档）
max_parallel_skills = 2                  # 最大并行 Skill 数
queue_strategy = "fifo"                  # 队列策略：fifo / priority

# ==================== 开发模式选项 ====================
[run.dev]
hot_reload = true                        # 是否热加载 Prompt/Tool 变更
verbose_logging = false                  # 是否输出详细日志
mock_expensive_tools = false             # 是否 mock 昂贵工具（如 LLM）
```

---

#### 11.8.5 effective_run_config 合成规则

**合成优先级**（总纲 V2 §7.1）：

```text
/run --capability advanced --max-cost 5.0
  ↓ (最高优先级)
/config set run.default_capability_tier advanced
  ↓
.trismind/config.toml
  ↓
档位内置默认值（basic / advanced）
  ↓ (最低优先级)
平台全局默认值
```

**合成示例**：

```text
档位默认（advanced）:
  max_duration = 30m
  max_cost = $10.00

项目配置（.trismind/config.toml）:
  max_duration = 20m                     # 覆盖档位默认
  max_output_tokens = 300000             # 补充档位默认

运行时覆盖（/run --max-cost 5.0）:
  max_cost = $5.00                       # 覆盖项目配置

effective_run_config:
  max_duration = 20m                     # 来自项目配置
  max_cost = $5.00                       # 来自运行时覆盖
  max_output_tokens = 300000             # 来自项目配置
  max_concurrent_tools = 5               # 来自档位默认
```

---

#### 11.8.6 运行时覆盖机制

##### /run 命令参数

```text
devkit ▸ /run --capability advanced \
             --max-duration 15m \
             --max-cost 3.0 \
             --plan locked \
             "对比 Cursor 和 GitHub Copilot"

[11:05:10] ▸ run.starting   sess_120
            capability    advanced (override)
            max_duration  15m (override)
            max_cost      $3.00 (override)
            plan_control  locked (override)
            workspace     ws_042 (current)
```

##### /config 命令（会话级设置）

```text
devkit ▸ /config set run.default_capability_tier advanced

[11:06:05] ✓ config.updated
            key     run.default_capability_tier
            value   advanced
            scope   session
            effect  后续 /run 默认使用 advanced 档

devkit ▸ /config show run

[11:06:20] ✓ config.show

run.default_capability_tier = "advanced"  (session override)
run.default_plan_control = "locked"       (from .trismind/config.toml)
run.limits.max_duration = "30m"           (from .trismind/config.toml)
run.limits.max_cost = 10.00               (from .trismind/config.toml)
```

---

#### 11.8.7 档位切换场景

##### 场景 1：快速验证（basic → advanced）

```text
# 快速验证用 basic 档
devkit ▸ /run --capability basic "列出 Cursor 的核心功能"

[11:10:10] ✓ run.completed   sess_121
            duration   45s
            cost       $0.12
            output     简单列表（5 条）

# 发现需要更复杂的分析，切换到 advanced 档
devkit ▸ /run --capability advanced "对比 Cursor、Copilot、Claude Code 的功能矩阵"

[11:15:30] ✓ run.completed   sess_122
            duration   8m20s
            cost       $2.45
            output     完整对比表（15 维度）
```

##### 场景 2：成本控制（advanced → basic）

```text
# 项目默认 advanced，但特定任务限制成本
devkit ▸ /run --capability basic --max-cost 0.3 "总结这篇文档"

[11:20:10] ✓ run.completed   sess_123
            duration   1m10s
            cost       $0.28
            output     3 段摘要
```

##### 场景 3：动态升档（运行中检测）

```text
devkit ▸ /run "生成竞品对比报告"

[11:25:10] ▸ run.starting   sess_124
            capability   basic (default)

[11:25:45] ⚠ run.complexity_detected
            estimated_steps  > 5
            estimated_tools  > 3
            建议切换到 advanced 档以获得更好体验

            Switch to advanced? [y/n]  > y

[11:25:50] ✓ run.upgraded   sess_124
            capability   advanced
            继续执行...
```

---

#### 11.8.8 验证与调试

##### 查看当前配置

```text
devkit ▸ /run --dry-run "测试任务"

[11:30:10] ▸ run.dry_run   预览运行配置

effective_run_config:
  capability_tier:       advanced
  plan_control:          locked
  max_duration:          30m
  max_cost:              $10.00
  max_output_tokens:     500000
  max_concurrent_tools:  5
  max_workspace_files:   100
  max_api_calls:         1000

来源:
  capability_tier:    .trismind/config.toml
  plan_control:       /plan 设置 (session)
  max_duration:       .trismind/config.toml
  max_cost:           档位默认 (advanced)

限制检查:
  ✓ 所有限制值合法
  ✓ 档位与权限策略兼容
```

##### 测试档位边界

```text
devkit ▸ /test run --capability basic --simulate-long-task

[11:35:10] ▸ test.run   模拟长任务（basic 档）

[11:40:10] ✗ test.run   TIMEOUT
            duration    5m0s (达到 basic 档上限)
            status      terminated
            reason      max_duration exceeded

建议: 使用 advanced 档或调整 max_duration
```

---

#### 11.8.9 常见问题

##### Q1: basic 档和 advanced 档如何选择？

| 场景 | 推荐档位 | 理由 |
|------|----------|------|
| 简单问答、文档摘要 | basic | 成本低、速度快 |
| 单步数据转换 | basic | 资源需求少 |
| 竞品研究、复杂分析 | advanced | 需要多工具编排 |
| 批量处理、大规模生成 | advanced | 需要长时间运行 |
| 测试新 Agent | basic | 快速验证核心逻辑 |
| 生产运行 | advanced | 保证稳定性和完整性 |

##### Q2: 档位和 plan_control 的关系？

- **档位**：决定资源上限和工具范围
- **plan_control**：决定是否生成计划、计划是否可编辑

**组合规则**：
- basic 档：强制 `plan_control = none`（忽略用户设置）
- advanced 档：支持所有 plan_control 档（none / locked / editable）

##### Q3: 如何避免超出成本限制？

```toml
# .trismind/config.toml
[run.limits]
max_cost = 5.00                          # 硬限制

[run.fallback]
on_cost_exceeded = "stop"                # 超出后立即停止

[run.dev]
mock_expensive_tools = true              # 开发时 mock 昂贵工具
```

##### Q4: 运行时可以动态升档吗？

可以，但需要用户确认：

```text
[11:40:10] ⚠ run.resource_exceeded
            current   basic
            required  advanced (estimated)
            
            Upgrade to advanced? [y/n]  > y
```

---

#### 11.8.10 最佳实践

##### 1. 项目默认使用合理档位

**不推荐**：所有项目默认 advanced（浪费资源）

**推荐**：根据 Agent 复杂度选择

```toml
# 简单 Agent
[run]
default_capability_tier = "basic"

# 复杂 Agent
[run]
default_capability_tier = "advanced"
```

##### 2. 开发时使用 basic，生产时使用 advanced

```bash
# 开发测试（快速验证）
trismind run --capability basic "测试功能"

# 生产运行（完整能力）
trismind run --capability advanced "正式任务"
```

##### 3. 设置合理的资源上限

```toml
[run.limits]
max_duration = "30m"                     # 避免无限运行
max_cost = 10.00                         # 避免超支
max_api_calls = 1000                     # 避免 API 滥用
```

##### 4. 启用失败降级

```toml
[run.fallback]
on_timeout = "graceful_stop"             # 优雅停止，保留已生成产物
on_tool_failure = "retry_then_skip"      # 重试后跳过，而非整体失败
```

---
