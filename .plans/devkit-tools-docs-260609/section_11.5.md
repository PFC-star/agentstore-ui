### 11.5 tool.yaml / skill.yaml / agent.yaml 完整字段说明

本节提供三种配置文件的**完整字段清单**，包括必填/可选、类型、默认值、枚举范围和与总纲 V2 的对应关系。

---

#### 11.5.1 tool.yaml 完整字段

**适用范围**：Custom Tool（`kind: custom`）和 HTTP Tool（`kind: http`）

##### 核心字段

| 字段 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `id` | string | ✓ | - | 工具唯一标识符（snake_case） |
| `kind` | enum | ✓ | - | 工具类型：`custom` / `http` |
| `name` | string | - | `id` | 工具显示名称 |
| `description` | string | ✓ | - | 一句话说明工具用途（供 Agent 理解） |
| `version` | string | - | `"0.1.0"` | 语义化版本号 |
| `author` | string | - | `"internal"` | 作者标识 |
| `license` | string | - | - | 许可证（如 MIT、Apache-2.0） |

##### Custom Tool 专用字段

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `entry` | string | ✓ | Python 文件路径（相对于项目根，如 `tools/my_tool.py`） |
| `export` | List[string] | ✓ | 导出的函数列表（如 `[my_tool.process]`） |

##### HTTP Tool 专用字段

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `http.endpoint` | string | ✓ | API 端点 URL |
| `http.method` | enum | ✓ | HTTP 方法：`GET` / `POST` / `PUT` / `DELETE` |
| `http.auth` | object | - | 鉴权配置（见下文） |
| `http.headers` | dict | - | 静态请求头（如 `{"Content-Type": "application/json"}`） |
| `http.timeout` | string | - | 超时时间（默认 `"30s"`） |

**http.auth 结构**：

```yaml
auth:
  env: BING_API_KEY              # 从环境变量读取（推荐）
  # 或
  connection_ref: bing_conn      # 引用 .trismind/mcp.yaml 中的连接
```

##### Schema 字段（仅 HTTP Tool 需要手写）

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `inputs` | object | ✓ | 输入 schema（JSON Schema 子集） |
| `outputs` | object | ✓ | 输出 schema |

**inputs/outputs 子字段格式**：

```yaml
inputs:
  <param_name>:
    type: string | integer | number | boolean | array | object
    required: true | false
    default: <value>
    enum: [<value1>, <value2>]      # 可选，枚举约束
    items: <schema>                 # type=array 时必填
    properties: <schema>            # type=object 时必填
    minItems: <int>                 # array 约束
    maxItems: <int>
    minLength: <int>                # string 约束
    maxLength: <int>
```

##### 权限与治理字段

| 字段 | 类型 | 必填 | 说明 | 对应总纲 V2 |
|------|------|------|------|-------------|
| `permissions.required_capabilities` | List[string] | ✓ | 需要的能力权限 | §6.5.2 能力权限 |
| `network.allowed_hosts` | List[string] | - | 允许的域名白名单 | §6.5.4 权限策略 |
| `network.methods` | List[enum] | - | 允许的 HTTP 方法（`GET`/`POST`/`PUT`/`DELETE`） | §6.5.4 |
| `workspace.read_paths` | List[string] | - | 可读路径（glob 模式，如 `workspace/input/**`） | §6.5.4 |
| `workspace.write_paths` | List[string] | - | 可写路径 | §6.5.4 |
| `workspace.allow_overwrite` | boolean | - | 是否允许覆盖已有文件（默认 `false`） | §6.5.4 |

##### 运行控制字段

| 字段 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `timeout` | string | - | `"30s"` | 超时时间（如 `"15s"`, `"2m"`） |
| `audit_level` | enum | - | `"standard"` | 审计级别：`none` / `standard` / `detailed` |
| `retryable` | boolean | - | `true` | 失败时是否可重试 |
| `errors` | List[object] | - | - | 错误码定义（Error as Observation） |

**errors 结构**：

```yaml
errors:
  - code: NETWORK_ERROR
    retryable: true
    message: "网络请求失败"
  - code: AUTH_FAILED
    retryable: false
    message: "鉴权失败，请检查凭据"
```

##### 完整示例：Custom Tool

```yaml
# tools/file_processor.tool.yaml
id: file_processor
kind: custom
name: File Processor
description: 批量处理 Workspace 中的文件
version: 1.0.0
author: internal
license: MIT

entry: tools/file_processor.py
export: [file_processor.process_files]

permissions:
  required_capabilities:
    - workspace.read
    - workspace.write

workspace:
  read_paths:
    - workspace/input/**
  write_paths:
    - workspace/output/**
  allow_overwrite: false

timeout: 2m
audit_level: standard
retryable: true
```

##### 完整示例：HTTP Tool

```yaml
# tools/web_search.tool.yaml
id: web_search
kind: http
name: Web Search
description: 搜索公开信息源
version: 1.0.0
author: internal

http:
  endpoint: https://api.bing.microsoft.com/v7.0/search
  method: GET
  auth:
    env: BING_API_KEY
  timeout: 15s

inputs:
  query:
    type: string
    required: true
    minLength: 1
    maxLength: 500
  limit:
    type: integer
    required: false
    default: 10
    enum: [5, 10, 20, 50]

outputs:
  hits:
    type: array
    items:
      type: object
      properties:
        title: { type: string }
        url: { type: string }
        snippet: { type: string }

permissions:
  required_capabilities:
    - web.read

network:
  allowed_hosts:
    - api.bing.microsoft.com
  methods:
    - GET

audit_level: detailed
```

---

#### 11.5.2 skill.yaml 完整字段

**适用范围**：Skill（组合多个 Tool 的复合能力）

##### 核心字段

| 字段 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `id` | string | ✓ | - | Skill 唯一标识符 |
| `name` | string | - | `id` | Skill 显示名称 |
| `description` | string | ✓ | - | 一句话说明 Skill 用途 |
| `version` | string | - | `"0.1.0"` | 版本号 |
| `author` | string | - | `"internal"` | 作者 |

##### Prompt 与 SOP

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `prompt` | string | ✓ | 局部 Prompt 文件路径（如 `research_planner.md`） |

##### Schema 字段

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `io.input` | object | ✓ | 输入 schema（同 tool.yaml 的 inputs 格式） |
| `io.output` | object | ✓ | 输出 schema |

##### 工具与依赖

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `tools.allow` | List[string] | ✓ | 该 Skill 可调用的工具白名单（tool id 列表） |
| `knowledge.mounts` | List[string] | - | 挂载的知识库范围（如 `["docs/**", "api-ref/**"]`） |

##### 权限与产物

| 字段 | 类型 | 必填 | 说明 | 对应总纲 V2 |
|------|------|------|------|-------------|
| `permissions.required_capabilities` | List[string] | ✓ | 需要的能力权限 | §6.5.2 |
| `validates` | List[object] | - | 产物校验规则 | §8 测试与质量 |

**validates 结构**：

```yaml
validates:
  - artifact: comparison-table.md
    required: true
    schema: markdown_table          # 可选，指定格式校验
  - artifact: summary.json
    required: true
    schema: json
```

##### 完整示例

```yaml
# skills/research_planner/research_planner.skill.yaml
id: research_planner
name: Research Planner
description: 行业竞品研究与对比表生成
version: 1.0.0
author: internal

prompt: research_planner.md

io:
  input:
    industry:
      type: string
      required: true
      description: 目标行业（如 "AI编程工具"）
    keywords:
      type: array
      items: string
      minItems: 1
      description: 关键词列表
    depth:
      type: string
      enum: [quick, standard, deep]
      default: standard
      description: 研究深度

  output:
    comparison_table:
      type: string
      description: Markdown 格式的对比表文件路径
    summary:
      type: object
      properties:
        competitors_count: { type: integer }
        sources_count: { type: integer }

tools:
  allow:
    - web_search
    - url_fetcher
    - table_composer

knowledge:
  mounts:
    - industry-reports/**
    - market-data/**

permissions:
  required_capabilities:
    - web.read
    - workspace.read
    - workspace.write

validates:
  - artifact: comparison-table.md
    required: true
  - artifact: sources.json
    required: false

preconditions:
  - check: keywords.length >= 1
    message: "至少需要 1 个关键词"
```

---

#### 11.5.3 agent.yaml 完整字段

**适用范围**：Agent Package 根配置

##### 核心字段

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `id` | string | ✓ | Agent 唯一标识符（全局唯一） |
| `name` | string | ✓ | Agent 显示名称 |
| `description` | string | ✓ | 简短描述（1-2 句话） |
| `version` | string | ✓ | 语义化版本号 |
| `author` | string | ✓ | 作者或组织 |
| `license` | string | - | 许可证 |
| `tags` | List[string] | - | 分类标签（如 `["research", "productivity"]`） |

##### 角色与场景

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `role` | string | ✓ | Agent 角色定义（如 "行业研究分析师"） |
| `scenarios` | List[string] | - | 适用场景列表 |

##### 能力组合

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `prompts.system` | string | ✓ | 系统提示词文件路径（如 `prompts/system.md`） |
| `prompts.additional` | List[string] | - | 额外 Prompt 文件列表 |
| `skills.enabled` | List[string] | - | 启用的 Skill id 列表 |
| `tools.builtin` | List[string] | - | 启用的平台内置工具 |
| `tools.custom` | List[string] | - | 启用的自定义工具 |
| `tools.mcp` | List[string] | - | 启用的 MCP 工具（在 `.trismind/mcp.yaml` 中定义） |
| `knowledge.sources` | List[object] | - | 知识库挂载配置 |

**knowledge.sources 结构**：

```yaml
knowledge:
  sources:
    - path: knowledge/industry-reports/
      scope: public
      index_strategy: semantic
    - path: knowledge/internal-docs/
      scope: private
      index_strategy: keyword
```

##### 运行控制

| 字段 | 类型 | 必填 | 默认值 | 说明 | 对应总纲 V2 |
|------|------|------|--------|------|-------------|
| `run.default_mode` | enum | - | `"locked"` | plan_control 默认档：`none`/`locked`/`editable` | §7.1 |
| `run.capability_tier` | enum | - | `"basic"` | 运行能力档位：`basic`/`advanced` | §6.6 |
| `run.max_duration` | string | - | `"10m"` | 最大运行时长 | §6.6 |
| `run.max_cost` | string | - | `"$1.00"` | 最大成本限制 | §6.6 |

##### 展示与元信息

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `display.icon` | string | - | 图标路径（如 `assets/icon.png`） |
| `display.banner` | string | - | 横幅图路径 |
| `display.demo_prompts` | List[string] | - | 示例 Prompt 列表 |
| `region` | List[string] | - | 支持的地区（如 `["US", "EU", "CN"]`） |
| `compliance` | List[string] | - | 合规标签（如 `["GDPR", "SOC2"]`） |

##### 完整示例

```yaml
# agent.yaml
id: research_agent_v1
name: 行业研究助手
description: 自动完成竞品研究、数据收集与对比表生成
version: 1.0.0
author: internal-team
license: MIT
tags:
  - research
  - productivity
  - market-analysis

role: 行业研究分析师
scenarios:
  - 竞品对比分析
  - 市场调研报告生成
  - 产品功能矩阵整理

prompts:
  system: prompts/system.md
  additional:
    - prompts/industry-sop.md
    - prompts/citation-rules.md

skills:
  enabled:
    - research_planner
    - table_composer

tools:
  builtin:
    - text_analyzer
    - markdown_renderer
  custom:
    - web_search
    - url_fetcher
  mcp:
    - github_mcp

knowledge:
  sources:
    - path: knowledge/industry-reports/
      scope: public
      index_strategy: semantic
    - path: knowledge/templates/
      scope: public
      index_strategy: keyword

run:
  default_mode: locked
  capability_tier: advanced
  max_duration: 30m
  max_cost: $5.00

display:
  icon: assets/icon.png
  demo_prompts:
    - "对比 Cursor、GitHub Copilot、Claude Code 的功能与定价"
    - "生成 AI 编程工具市场调研报告"

region:
  - US
  - EU
  - CN

compliance:
  - GDPR
  - SOC2
```

---

#### 11.5.4 字段与总纲 V2 的对应关系

| 配置字段 | 对应总纲 V2 | 说明 |
|----------|-------------|------|
| `permissions.required_capabilities` | §6.5.2 能力权限 | 必须使用标准能力权限枚举 |
| `network.allowed_hosts` | §6.5.4 权限策略 | 网络治理白名单 |
| `workspace.read_paths` / `write_paths` | §6.5.4 | Workspace 路径约束 |
| `run.default_mode` | §7.1 plan_control 三档 | none / locked / editable |
| `run.capability_tier` | §6.6 运行能力 | basic / advanced |
| `validates.artifact` | §8 测试与质量 | 产物校验规则归属 |
| `errors[].code` | §8 Error as Observation | 统一错误码结构 |

---
