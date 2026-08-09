### 11.4 @修饰器语法和使用规范

DevKit 支持通过 Python **@tool** 修饰器开发 Custom Tool，实现 **code-as-schema**：从函数签名的类型注解与 docstring 自动生成 input/output schema，无需手写 YAML schema 定义。

#### 11.4.1 基础语法

```python
from devkit.decorators import tool
from typing import List

@tool(
    name="web_search",
    description="搜索公开信息源并返回结果摘要",
    capabilities=["web.read"],
    network={"allowed_hosts": ["api.bing.com"], "methods": ["GET"]}
)
def search(query: str, limit: int = 10) -> List[dict]:
    """
    执行 web 搜索。
    
    Args:
        query: 搜索关键词
        limit: 返回结果数量上限（默认 10）
    
    Returns:
        搜索结果列表，每项包含 title、url、snippet
    """
    # 实现逻辑
    pass
```

**关键点**：
- `name`: 工具唯一 ID（必填，snake_case）
- `description`: 一句话说明工具用途（必填，供 Agent 理解何时调用）
- `capabilities`: 需要的能力权限列表（对齐总纲 V2 §6.5.2）
- `network`: 网络治理配置（默认 deny，显式 allow）
- 函数签名的类型注解（`str`, `int`, `List[dict]` 等）自动生成 schema
- docstring 的 Args / Returns 自动补充到 schema 的 description

#### 11.4.2 @tool 修饰器参数

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `name` | str | ✓ | 工具唯一标识符（snake_case） |
| `description` | str | ✓ | 一句话说明工具用途（供 Agent 选择工具时理解） |
| `capabilities` | List[str] | ✓ | 需要的能力权限（如 `["web.read", "workspace.write"]`） |
| `network` | dict | - | 网络治理配置（`allowed_hosts`, `methods`） |
| `workspace` | dict | - | Workspace 路径约束（`read_paths`, `write_paths`） |
| `timeout` | str | - | 超时时间（如 `"15s"`, `"2m"`，默认 `"30s"`） |
| `audit_level` | str | - | 审计级别（`"none"` / `"standard"` / `"detailed"`，默认 `"standard"`） |
| `retryable` | bool | - | 是否可重试（默认 `True`） |

#### 11.4.3 类型注解与 schema 生成

DevKit 支持的类型注解：

| Python 类型 | JSON Schema 类型 | 示例 |
|-------------|------------------|------|
| `str` | `string` | `name: str` |
| `int` | `integer` | `count: int` |
| `float` | `number` | `price: float` |
| `bool` | `boolean` | `verbose: bool` |
| `List[T]` | `array` with `items` | `tags: List[str]` |
| `Dict[str, T]` | `object` | `metadata: Dict[str, str]` |
| `Optional[T]` | `type` with `required: false` | `limit: Optional[int]` |
| `Literal["a", "b"]` | `enum: [a, b]` | `format: Literal["json", "yaml"]` |

**默认值处理**：
- 有默认值的参数 → schema 中 `required: false` + `default: <value>`
- 无默认值的参数 → schema 中 `required: true`

#### 11.4.4 完整示例：文件处理工具

```python
from devkit.decorators import tool
from typing import List, Optional, Literal
from pathlib import Path

@tool(
    name="file_processor",
    description="批量处理 Workspace 中的文件（读取、转换、输出）",
    capabilities=["workspace.read", "workspace.write"],
    workspace={
        "read_paths": ["workspace/input/**"],
        "write_paths": ["workspace/output/**"],
        "allow_overwrite": False
    },
    timeout="2m"
)
def process_files(
    input_pattern: str,
    output_format: Literal["json", "yaml", "csv"],
    filter_empty: bool = True,
    max_files: Optional[int] = None
) -> dict:
    """
    批量处理符合 pattern 的文件并输出到 workspace/output/。
    
    Args:
        input_pattern: 输入文件匹配模式（支持 glob，如 "*.txt"）
        output_format: 输出格式（json / yaml / csv）
        filter_empty: 是否过滤空文件（默认 True）
        max_files: 最多处理文件数（None 表示不限）
    
    Returns:
        处理结果摘要：processed_count、output_files、skipped_count
    """
    # 实现逻辑
    input_files = list(Path("workspace/input").glob(input_pattern))
    if max_files:
        input_files = input_files[:max_files]
    
    results = {
        "processed_count": 0,
        "output_files": [],
        "skipped_count": 0
    }
    
    for file in input_files:
        if filter_empty and file.stat().st_size == 0:
            results["skipped_count"] += 1
            continue
        
        # 处理文件并输出
        output_path = f"workspace/output/{file.stem}.{output_format}"
        # ... 转换逻辑 ...
        results["output_files"].append(output_path)
        results["processed_count"] += 1
    
    return results
```

**生成的 schema**（自动）：

```yaml
# 自动生成，无需手写
inputs:
  input_pattern: { type: string, required: true }
  output_format: { type: string, enum: [json, yaml, csv], required: true }
  filter_empty: { type: boolean, required: false, default: true }
  max_files: { type: integer, required: false }
outputs:
  processed_count: { type: integer }
  output_files: { type: array, items: string }
  skipped_count: { type: integer }
```

#### 11.4.5 网络工具示例

```python
from devkit.decorators import tool
import requests

@tool(
    name="api_fetcher",
    description="从指定 API 获取数据并解析为结构化对象",
    capabilities=["web.read"],
    network={
        "allowed_hosts": ["api.github.com", "api.openai.com"],
        "methods": ["GET", "POST"]
    },
    timeout="30s",
    audit_level="detailed"  # 高审计级别，记录完整请求/响应
)
def fetch_api(
    endpoint: str,
    method: Literal["GET", "POST"] = "GET",
    headers: Optional[dict] = None,
    body: Optional[dict] = None
) -> dict:
    """
    调用外部 API 并返回 JSON 响应。
    
    Args:
        endpoint: API 端点 URL（必须在 allowed_hosts 内）
        method: HTTP 方法（GET / POST）
        headers: 可选请求头
        body: 可选请求体（仅 POST）
    
    Returns:
        API 响应的 JSON 对象
    """
    # 网络治理会自动校验 endpoint 是否在 allowed_hosts 内
    response = requests.request(
        method=method,
        url=endpoint,
        headers=headers or {},
        json=body if method == "POST" else None,
        timeout=30
    )
    response.raise_for_status()
    return response.json()
```

#### 11.4.6 与 tool.yaml 的关系

使用 **@tool 修饰器**时：
1. `tool.yaml` 只需声明 `kind: custom` 和 `entry: <file.py>`
2. input/output schema **自动从代码生成**，不需要在 YAML 中重复定义
3. `network`、`workspace`、`capabilities` 可以在 @tool 或 tool.yaml 中定义（YAML 优先级更高）

**推荐分工**：
- **代码中（@tool）**：定义 schema（通过类型注解）、核心治理配置（network、workspace）
- **YAML 中（tool.yaml）**：补充元信息（version、author、license）、覆盖治理配置

示例 `tool.yaml`（配合 @tool）：

```yaml
# tools/file_processor.tool.yaml
id: file_processor
kind: custom
entry: tools/file_processor.py
export: [file_processor.process_files]

# 以下字段可选，覆盖 @tool 中的定义
version: 1.0.0
author: internal
license: MIT
audit_level: detailed  # 覆盖代码中的 "standard"
```

#### 11.4.7 验证与调试

开发完成后，使用以下命令验证：

```text
devkit ▸ /tool validate file_processor

[10:30:15] ▸ tool.validate   file_processor
            entry     tools/file_processor.py
            function  process_files

[10:30:16] ✓ schema.generated
            inputs    4 fields (input_pattern, output_format, filter_empty, max_files)
            outputs   3 fields (processed_count, output_files, skipped_count)

[10:30:16] ✓ workspace.checked
            read      workspace/input/** (allowed)
            write     workspace/output/** (allowed)

[10:30:16] ✓ tool.valid
```

**常见错误**：
- 类型注解缺失 → schema 生成失败
- `allowed_hosts` 为空但代码中有网络调用 → `/doctor` 告警
- `workspace` 路径与实际读写不一致 → 运行时权限拒绝

**调试技巧**：
- 使用 `/tool test <name> --dry-run` 查看生成的 schema
- 使用 `/run --trace detailed` 查看工具调用的完整参数与响应
- 使用 `/doctor` 检查权限配置完整性

---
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
### 11.6 Prompt 体系模板结构

DevKit 采用**四层 Prompt 体系**，实现平台治理、企业策略、Agent 定义和局部 SOP 的分层组合。所有 Prompt 文件为 Markdown 格式，支持变量注入和条件渲染。

---

#### 11.6.1 四层 Prompt 架构

```text
最终 Prompt = 平台根系统提示词
            + 企业治理提示词（可选）
            + Agent 定义提示词（agent.yaml 中的 prompts.system）
            + Tool/Skill 局部提示词（tool/skill 特定 SOP）
```

**层级关系**（对应总纲 V2 §6.1）：

| 层级 | 提供者 | 作用范围 | 典型内容 | 可覆盖性 |
|------|--------|----------|----------|----------|
| **平台根系统提示词** | 平台 | 所有 Agent | 基础能力边界、通用行为规范、安全底线 | 不可覆盖 |
| **企业治理提示词** | 企业管理员 | 企业内所有 Agent | 企业合规要求、品牌语气、审批流程 | 不可覆盖 |
| **Agent 定义提示词** | 开发者 | 当前 Agent | 角色、专业领域、工作方式、产物格式 | 可定制 |
| **Tool/Skill 局部提示词** | 开发者 | 特定 Tool/Skill | 工具使用 SOP、参数说明、错误处理 | 可定制 |

**约束规则**（总纲 V2 §6.1）：
- 下层不能突破上层的治理与权限边界
- 下层不能授予工具权限（权限由 `permissions` 和 `policy.yaml` 决定）
- 上层优先级高于下层（冲突时以上层为准）

---

#### 11.6.2 变量注入语法

DevKit 支持 **Jinja2** 风格的变量注入和条件渲染。

##### 基础变量

| 变量 | 类型 | 说明 | 示例 |
|------|------|------|------|
| `{{user.input}}` | string | 用户当前输入的 prompt | "对比 Cursor 和 GitHub Copilot" |
| `{{user.name}}` | string | 用户显示名称 | "张三" |
| `{{user.id}}` | string | 用户 ID | "user_12345" |
| `{{workspace.path}}` | string | 当前 Workspace 路径 | "workspace/ws_042/" |
| `{{workspace.id}}` | string | Workspace ID | "ws_042" |
| `{{session.id}}` | string | Session ID | "sess_089" |
| `{{agent.name}}` | string | Agent 名称 | "行业研究助手" |
| `{{agent.version}}` | string | Agent 版本 | "1.0.0" |
| `{{plan_control}}` | enum | 当前 plan_control 档位 | "locked" / "editable" / "none" |
| `{{run.capability_tier}}` | enum | 运行能力档位 | "basic" / "advanced" |

##### 上下文变量

| 变量 | 类型 | 说明 |
|------|------|------|
| `{{context.turns}}` | integer | 当前 session 已执行轮数 |
| `{{context.cost}}` | string | 当前 session 已花费成本 |
| `{{context.artifacts}}` | List[string] | 已生成的 Artifact 文件列表 |
| `{{context.tools_used}}` | List[string] | 本轮已调用的工具列表 |

##### 使用示例

**prompts/system.md**:

```markdown
# 行业研究助手

你是一位专业的{{agent.name}}（版本 {{agent.version}}），擅长竞品分析与市场调研。

## 当前任务

用户输入：{{user.input}}

## Workspace

当前工作区：{{workspace.path}}
已有产物：
{% for artifact in context.artifacts %}
- {{artifact}}
{% endfor %}

## 执行要求

{% if plan_control == "editable" %}
请先生成详细的执行计划（包含数据来源、分析维度、产物结构），等待用户审阅批准后再执行。
{% elif plan_control == "locked" %}
请生成执行计划摘要（3-5 步），然后自动执行。
{% else %}
请直接执行任务，无需生成计划。
{% endif %}

{% if run.capability_tier == "advanced" %}
你可以使用多步骤推理、并行调用多个工具、生成复杂产物。
{% else %}
请保持任务简单，避免复杂的多工具编排。
{% endif %}
```

---

#### 11.6.3 条件渲染语法

##### if / elif / else

```markdown
{% if plan_control == "editable" %}
请先生成计划并等待批准。
{% elif plan_control == "locked" %}
请生成计划摘要并自动执行。
{% else %}
请直接执行任务。
{% endif %}
```

##### for 循环

```markdown
已启用的工具：
{% for tool in tools.enabled %}
- {{tool.name}}: {{tool.description}}
{% endfor %}
```

##### 变量存在性检查

```markdown
{% if context.artifacts %}
已有产物：
{% for artifact in context.artifacts %}
- {{artifact}}
{% endfor %}
{% else %}
当前 Workspace 为空。
{% endif %}
```

---

#### 11.6.4 Agent 定义提示词模板

**文件位置**：`prompts/system.md`（在 `agent.yaml` 中通过 `prompts.system` 引用）

**推荐结构**：

```markdown
# {{agent.name}}

## 角色定义

你是 {{agent.role}}，负责 {{agent.description}}。

## 核心能力

{% for skill in skills.enabled %}
- **{{skill.name}}**: {{skill.description}}
{% endfor %}

## 工作方式

### 输入理解

1. 仔细分析用户输入：{{user.input}}
2. 识别关键需求：目标、范围、深度、格式
3. 确认是否需要澄清（缺少必要信息时使用 `user.ask` 能力）

### 执行流程

{% if plan_control == "editable" %}
#### 计划审阅模式（当前）

1. **需求分析**：拆解用户需求为可验证子目标
2. **方案设计**：设计执行步骤、工具组合、数据流
3. **生成计划**：输出结构化执行计划（YAML 格式）
4. **等待批准**：暂停，等待用户审阅/编辑计划
5. **执行任务**：按批准的计划逐步执行
{% else %}
#### 标准执行模式（当前）

1. **需求分析**：快速理解用户意图
2. **直接执行**：调用工具、处理数据、生成产物
3. **增量输出**：边执行边输出中间结果
{% endif %}

### 产物要求

所有产物写入 {{workspace.path}}，文件命名遵循规范：
- 对比表：`comparison-table.md`
- 数据源：`sources.json`
- 摘要：`summary.md`

### 引用规范

- 外部信息必须标注来源（URL 或文档路径）
- 表格数据需注明更新时间
- 避免无依据的断言

## 边界与约束

- **不能做**：突破 workspace 路径限制、访问未授权域名、修改用户文件
- **需确认**：外发消息、删除文件、覆盖已有产物
- **自动允许**：读取 workspace、搜索公开信息、生成新文件

## 错误处理

- 工具调用失败 → 记录错误、尝试替代方案或降级
- 鉴权失败 → 提示用户配置凭据（`/env set <KEY>`）
- 权限拒绝 → 解释原因、建议调整 `policy.yaml`
```

---

#### 11.6.5 Tool/Skill 局部提示词模板

**文件位置**：`skills/<skill_name>/<skill_name>.md`（在 `skill.yaml` 中通过 `prompt` 引用）

**推荐结构**：

```markdown
# {{skill.name}}

## 目标

{{skill.description}}

## 输入

{% for param, schema in io.input.items() %}
- **{{param}}** ({{schema.type}}, {% if schema.required %}必填{% else %}可选{% endif %})
  {{schema.description}}
  {% if schema.default %}默认值：`{{schema.default}}`{% endif %}
{% endfor %}

## 执行步骤

### 1. 数据收集

使用 `web_search` 工具搜索关键词：{{input.keywords | join(", ")}}

搜索策略：
- 每个关键词执行 1 次搜索
- 每次返回 top 10 结果
- 过滤非官方来源

### 2. 内容提取

对每个搜索结果：
1. 使用 `url_fetcher` 获取页面内容
2. 提取关键信息：产品名称、功能列表、定价、用户评价
3. 记录来源 URL 和提取时间

### 3. 数据整理

将提取的信息整理为结构化对象：

```json
{
  "competitor": "产品名称",
  "features": ["功能1", "功能2"],
  "pricing": "定价信息",
  "source": "https://..."
}
```

### 4. 生成对比表

使用 `table_composer` 生成 Markdown 表格：

| 产品 | 核心功能 | 定价 | 来源 |
|------|----------|------|------|
| ... | ... | ... | ... |

输出到 {{workspace.path}}/comparison-table.md

## 输出

{% for param, schema in io.output.items() %}
- **{{param}}** ({{schema.type}})
  {{schema.description}}
{% endfor %}

## 异常处理

- 搜索无结果 → 扩展关键词、调整搜索策略
- URL 抓取失败 → 跳过该来源、记录到 `sources.json` 的 `failed` 列表
- 表格生成失败 → 降级为纯文本列表

## 质量标准

- 至少收集 3 个竞品的数据
- 每个竞品至少 3 个有效来源
- 对比表包含至少 5 个维度
- 所有数据标注来源 URL
```

---

#### 11.6.6 模板文件位置与加载顺序

**目录结构**：

```text
agent-package/
├── agent.yaml                    # 引用 prompts.system
├── prompts/
│   ├── system.md                 # Agent 定义提示词（核心）
│   ├── industry-sop.md           # 额外提示词（可选）
│   └── citation-rules.md         # 额外提示词（可选）
├── skills/
│   └── research_planner/
│       ├── research_planner.skill.yaml  # 引用 research_planner.md
│       └── research_planner.md          # Skill 局部提示词
└── tools/
    └── web_search.tool.yaml      # HTTP Tool 无需独立 Prompt
```

**加载顺序**（运行时）：

```text
1. 平台根系统提示词（自动注入，不在项目中）
2. 企业治理提示词（自动注入，不在项目中）
3. prompts/system.md（agent.yaml → prompts.system）
4. prompts/industry-sop.md（agent.yaml → prompts.additional[0]）
5. prompts/citation-rules.md（agent.yaml → prompts.additional[1]）
6. skills/research_planner/research_planner.md（调用 skill 时动态注入）
```

**变量作用域**：
- 全局变量（如 `{{user.input}}`、`{{workspace.path}}`）在所有层级可用
- 局部变量（如 `{{skill.name}}`、`{{input.keywords}}`）仅在对应层级可用

---

#### 11.6.7 调试与预览

##### 预览渲染结果

```text
devkit ▸ /prompt render-preview system

[10:40:10] ▸ prompt.render   prompts/system.md
            variables   user.input="对比 Cursor 和 Copilot"
                        workspace.path="workspace/ws_042/"
                        plan_control="locked"

[10:40:11] ✓ prompt.rendered

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
渲染结果预览（前 50 行）
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# 行业研究助手

你是一位专业的行业研究助手（版本 1.0.0），擅长竞品分析与市场调研。

## 当前任务

用户输入：对比 Cursor 和 Copilot

## Workspace

当前工作区：workspace/ws_042/
已有产物：（无）

## 执行要求

请生成执行计划摘要（3-5 步），然后自动执行。

你可以使用多步骤推理、并行调用多个工具、生成复杂产物。

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

##### 检查变量绑定

```text
devkit ▸ /prompt list

[10:41:05] ✓ prompts.listed

系统提示词:
  prompts/system.md         (1.2 KB, 变量: 8)

额外提示词:
  prompts/industry-sop.md   (0.8 KB, 变量: 3)
  prompts/citation-rules.md (0.5 KB, 变量: 1)

Skill 提示词:
  skills/research_planner/research_planner.md  (2.1 KB, 变量: 12)

未绑定变量警告:
  ⚠ prompts/system.md:23  使用了未定义变量 {{context.foo}}
```

##### 常见错误

| 错误 | 原因 | 解决方案 |
|------|------|----------|
| `TemplateError: undefined variable 'xxx'` | 使用了不存在的变量 | 检查变量名拼写，参考 §11.6.2 变量清单 |
| `TemplateError: unexpected end of template` | Jinja2 语法错误（如缺少 `{% endif %}`） | 检查所有 `{% if %}` 是否有对应的 `{% endif %}` |
| 渲染结果为空 | 条件渲染全部不满足 | 检查 `{% if %}` 条件是否正确 |
| 变量显示为 `{{user.input}}` 原文 | Prompt 文件未被识别为模板 | 确认文件扩展名为 `.md`，且在 `agent.yaml` 中正确引用 |

---

#### 11.6.8 最佳实践

##### 1. 保持 Agent 定义提示词聚焦

**不推荐**：在 `prompts/system.md` 中写 5000 字的详细 SOP

**推荐**：
- `prompts/system.md`：角色、核心能力、工作方式（500-1000 字）
- `skills/<name>/<name>.md`：具体 Skill 的详细 SOP（每个 500-1500 字）

##### 2. 善用条件渲染适配不同模式

```markdown
{% if plan_control == "editable" %}
<!-- editable 模式的详细指导 -->
{% elif plan_control == "locked" %}
<!-- locked 模式的简化指导 -->
{% else %}
<!-- none 模式的极简指导 -->
{% endif %}
```

##### 3. 变量注入 vs 硬编码

**不推荐**：硬编码用户名和路径

```markdown
当前用户：张三
工作区：workspace/ws_042/
```

**推荐**：使用变量注入

```markdown
当前用户：{{user.name}}
工作区：{{workspace.path}}
```

##### 4. 分层解耦，避免重复

- **平台层**：定义通用能力边界（如"不能访问用户隐私数据"）
- **Agent 层**：定义角色与领域（如"你是行业研究分析师"）
- **Skill 层**：定义具体执行步骤（如"先搜索，再提取，最后生成表格"）

避免在多个层级重复相同的规则。

---
### 11.7 权限体系配置模板

权限体系是 DevKit 的核心治理机制，通过 `.trismind/policy.yaml` 配置**默认拒绝 + 显式允许**的安全策略。本节提供完整的配置模板和字段说明，对齐总纲 V2 §6.5 权限语义。

---

#### 11.7.1 权限治理原则

**核心原则**（总纲 V2 §6.5.1）：

```text
能力权限 → 工具权限定义 → 权限策略(policy.yaml) → effective_policy → 运行时强制校验
```

**Default Deny 原则**：
- 所有网络访问默认拒绝，必须显式 allow
- 所有 Workspace 路径默认拒绝，必须显式配置 read_paths / write_paths
- 高风险操作（R3-R4）默认需要用户确认

---

#### 11.7.2 policy.yaml 完整结构

```yaml
# .trismind/policy.yaml

# ==================== 网络治理 ====================
network:
  default: deny                          # 默认拒绝所有网络访问
  rules:
    - tool: web_search                   # 针对特定工具的规则
      allow:                             # 允许的域名白名单
        - api.bing.microsoft.com
        - www.googleapis.com
      methods: [GET]                     # 允许的 HTTP 方法
      
    - tool: api_fetcher
      allow:
        - api.github.com
        - api.openai.com
      methods: [GET, POST]
      
    - tool: "*"                          # 通配符规则（谨慎使用）
      deny:                              # 黑名单（优先级高于 allow）
        - "*.internal.corp"
        - "*.admin.*"

# ==================== Workspace 治理 ====================
workspace:
  read_paths:                            # 可读路径（glob 模式）
    - workspace/input/**
    - workspace/shared/**
    - knowledge/**                       # 知识库路径
  
  write_paths:                           # 可写路径
    - workspace/output/**
    - workspace/temp/**
  
  allow_overwrite: false                 # 是否允许覆盖已有文件
  
  protected_paths:                       # 受保护路径（禁止任何访问）
    - .trismind/**
    - .git/**
    - agent.yaml

# ==================== 控制策略 ====================
controls:
  default: auto_allow                    # 默认控制策略（R0-R1）
  
  # 按风险等级映射控制策略（对齐总纲 V2 §6.5.5）
  risk_levels:
    R0: auto_allow                       # agent.plan, agent.ask, user.ask
    R1: auto_allow                       # workspace.read, knowledge.read, 受限 web.read
    R2: auto_allow                       # workspace.write, data.export, sandbox.execute
    R3: user_confirm                     # message.send, content.publish, ticket.create
    R4: deny                             # workspace.delete, order.*, payment.*
  
  # 按能力权限覆盖策略（细粒度控制）
  overrides:
    workspace.delete: deny               # 禁止删除 workspace 文件
    payment.pay: deny                    # 禁止支付操作
    message.send: user_confirm           # 发送消息需确认
    external.update: user_confirm        # 更新外部对象需确认
    
  # 批准作用域（详见交互设计 §13.1A）
  approval_scope:
    default: once                        # 默认单次批准
    low_risk: tool@session               # 低风险可会话级批准
    high_risk: once                      # 高风险强制单次批准

# ==================== 工具特定策略 ====================
tools:
  web_search:
    max_calls_per_session: 50            # 单 session 最多调用次数
    rate_limit: 10/min                   # 速率限制
    
  url_fetcher:
    max_response_size: 10MB              # 最大响应体积
    timeout: 30s
    
  file_processor:
    max_files: 100                       # 单次最多处理文件数
    max_file_size: 50MB

# ==================== 审计与日志 ====================
audit:
  level: standard                        # none / standard / detailed
  
  # 需要详细审计的能力权限
  detailed_capabilities:
    - message.send
    - content.publish
    - external.create
    - external.update
    - external.delete
    - data.export
    - workspace.delete
  
  # Trace 保留策略
  trace:
    retention_days: 30
    include_payloads: true               # 是否记录完整 payload
    redact_secrets: true                 # 是否脱敏凭据

# ==================== 合规与红线 ====================
compliance:
  region: [US, EU, CN]                   # 支持的地区
  data_residency: EU                     # 数据驻留要求
  
  # 红线约束（对齐总纲 V2 §6.7 TDC）
  redlines:
    - type: pii_exposure                 # 禁止暴露 PII
      action: block
    - type: unsafe_code_execution        # 禁止执行不安全代码
      action: block
    - type: unauthorized_data_export     # 禁止未授权数据导出
      action: block
```

---

#### 11.7.3 字段说明

##### network 字段

| 字段路径 | 类型 | 必填 | 默认值 | 说明 |
|----------|------|------|--------|------|
| `network.default` | enum | ✓ | `deny` | 默认策略：`allow` / `deny` |
| `network.rules[]` | List[object] | ✓ | - | 规则列表（按顺序匹配） |
| `network.rules[].tool` | string | ✓ | - | 工具 ID（支持 `"*"` 通配符） |
| `network.rules[].allow` | List[string] | - | - | 允许的域名列表（支持通配符如 `*.github.com`） |
| `network.rules[].deny` | List[string] | - | - | 禁止的域名列表（优先级高于 allow） |
| `network.rules[].methods` | List[enum] | - | `[GET]` | 允许的 HTTP 方法 |

**匹配规则**：
1. 按顺序遍历 rules
2. 匹配第一个符合 tool 的规则
3. 检查域名是否在 allow 且不在 deny
4. 检查 HTTP 方法是否在 methods

##### workspace 字段

| 字段路径 | 类型 | 必填 | 默认值 | 说明 |
|----------|------|------|--------|------|
| `workspace.read_paths` | List[string] | ✓ | - | 可读路径（glob 模式） |
| `workspace.write_paths` | List[string] | ✓ | - | 可写路径 |
| `workspace.allow_overwrite` | boolean | - | `false` | 是否允许覆盖已有文件 |
| `workspace.protected_paths` | List[string] | - | - | 受保护路径（禁止任何访问） |

**Glob 模式支持**：
- `workspace/input/**` - 递归匹配所有子目录和文件
- `workspace/output/*.md` - 仅匹配该目录下的 .md 文件
- `workspace/**/data.json` - 匹配所有子目录下的 data.json

##### controls 字段

| 字段路径 | 类型 | 必填 | 默认值 | 说明 |
|----------|------|------|--------|------|
| `controls.default` | enum | - | `auto_allow` | 默认控制策略：`auto_allow` / `user_confirm` / `deny` |
| `controls.risk_levels` | object | - | - | 按风险等级映射策略（R0-R4） |
| `controls.overrides` | object | - | - | 按能力权限覆盖策略（优先级最高） |
| `controls.approval_scope` | object | - | - | 批准作用域配置 |

**风险等级映射**（对齐总纲 V2 §6.5.5）：

| 风险等级 | 典型能力权限 | 推荐策略 |
|----------|-------------|----------|
| R0 | agent.plan, agent.ask, user.ask | auto_allow |
| R1 | workspace.read, knowledge.read, 受限 web.read | auto_allow |
| R2 | workspace.write, data.export, sandbox.execute | auto_allow（带审计） |
| R3 | message.send, content.publish, ticket.create | user_confirm |
| R4 | workspace.delete, order.*, payment.*, identity.act_as_user | deny |

---

#### 11.7.4 场景化配置示例

##### 场景 1：纯本地文件处理 Agent

```yaml
# .trismind/policy.yaml（本地文件处理）
network:
  default: deny                          # 完全禁止网络访问
  rules: []

workspace:
  read_paths:
    - workspace/input/**
  write_paths:
    - workspace/output/**
  allow_overwrite: false

controls:
  default: auto_allow
  risk_levels:
    R0: auto_allow
    R1: auto_allow
    R2: auto_allow
    R3: deny                             # 禁止外发
    R4: deny

tools:
  file_processor:
    max_files: 1000
    max_file_size: 100MB
```

##### 场景 2：Web 研究 Agent（只读）

```yaml
# .trismind/policy.yaml（Web 研究）
network:
  default: deny
  rules:
    - tool: web_search
      allow:
        - api.bing.com
        - www.googleapis.com
      methods: [GET]
    
    - tool: url_fetcher
      allow:
        - "*"                            # 允许访问任意公开 URL
      deny:
        - "*.internal.*"
        - "localhost"
        - "127.0.0.*"
      methods: [GET]

workspace:
  read_paths:
    - workspace/**
  write_paths:
    - workspace/output/**
    - workspace/cache/**
  allow_overwrite: false

controls:
  default: auto_allow
  risk_levels:
    R0: auto_allow
    R1: auto_allow
    R2: auto_allow
    R3: user_confirm                     # 外发需确认
    R4: deny

audit:
  level: detailed
  detailed_capabilities:
    - web.read
    - data.export
```

##### 场景 3：高风险业务操作 Agent

```yaml
# .trismind/policy.yaml（业务操作）
network:
  default: deny
  rules:
    - tool: crm_api
      allow:
        - api.salesforce.com
      methods: [GET, POST, PUT]
    
    - tool: notification_sender
      allow:
        - api.sendgrid.com
      methods: [POST]

workspace:
  read_paths:
    - workspace/**
  write_paths:
    - workspace/output/**
    - workspace/logs/**
  allow_overwrite: true                  # 允许覆盖日志

controls:
  default: user_confirm                  # 默认需确认
  risk_levels:
    R0: auto_allow
    R1: auto_allow
    R2: user_confirm
    R3: user_confirm                     # 强制确认
    R4: deny
  
  overrides:
    external.create: user_confirm
    external.update: user_confirm
    external.delete: deny                # 禁止删除
    message.send: user_confirm
  
  approval_scope:
    default: once                        # 高风险强制单次
    low_risk: tool@session

tools:
  crm_api:
    max_calls_per_session: 100
    rate_limit: 10/min
  
  notification_sender:
    max_calls_per_session: 50

audit:
  level: detailed
  detailed_capabilities:
    - external.create
    - external.update
    - message.send
  trace:
    retention_days: 90                   # 延长保留期
    include_payloads: true
```

---

#### 11.7.5 effective_policy 合成规则

**合成输入**（总纲 V2 §6.5.5）：
1. 平台安全底线（最高优先级，不可覆盖）
2. 企业组织上限（企业管理员配置）
3. 开发者声明（`.trismind/policy.yaml`）
4. 当前 Workspace 上下文
5. 当前运行上下文（session、mode）

**合成规则**：
- **禁止优先于允许**：任一层级的 `deny` 覆盖所有层级的 `allow`
- **上层优先于下层**：平台 > 企业 > 开发者
- **范围取交集**：allowed_hosts 取所有层级的交集
- **阈值取更严格值**：timeout、max_calls 取最小值
- **工具启用 ≠ 参数放行**：tool 在 `agent.yaml` 中启用，不代表其所有参数都放行
- **鉴权有效 ≠ 动作授权**：凭据配置正确，不代表该动作被授权
- **高风险动作必须审计**：R3-R4 操作强制进入 Trace

**示例**：

```text
平台底线:
  network.deny: ["*.internal.*", "localhost"]
  controls.R4: deny

企业上限:
  network.allow: ["api.bing.com", "api.github.com", "*.googleapis.com"]
  controls.R3: user_confirm

开发者声明:
  network.allow: ["api.bing.com", "api.openai.com", "evil.com"]
  controls.R3: auto_allow

effective_policy:
  network.allow: ["api.bing.com"]        # 取交集，排除 evil.com
  network.deny: ["*.internal.*", "localhost"]
  controls.R3: user_confirm              # 上层优先
  controls.R4: deny
```

---

#### 11.7.6 验证与调试

##### 验证配置文件

```text
devkit ▸ /doctor

[10:50:10] ▸ doctor.checking   policy.yaml

[10:50:11] ✓ policy.valid
            network rules      3 rules
            workspace paths    read: 2, write: 1
            controls           4 overrides

[10:50:11] ⚠ policy.warnings
            - tool "web_search" 声明 network.allowed_hosts 为空
            - workspace.write_paths 包含根目录 "workspace/**"（建议收窄）
```

##### 测试权限规则

```text
devkit ▸ /policy test web_search --host api.bing.com --method GET

[10:51:05] ✓ policy.test   ALLOW
            tool      web_search
            host      api.bing.com
            method    GET
            rule      network.rules[0]

devkit ▸ /policy test web_search --host evil.com --method GET

[10:51:20] ✗ policy.test   DENY
            tool      web_search
            host      evil.com
            method    GET
            reason    host not in allowed_hosts
```

##### 查看 effective_policy

```text
devkit ▸ /policy show --effective

[10:52:10] ✓ effective_policy

合成来源:
  - 平台底线（builtin）
  - 企业策略（org_12345）
  - 项目策略（.trismind/policy.yaml）

网络规则（合成后）:
  web_search:
    allow: [api.bing.com]
    methods: [GET]
    (来源: 项目策略 ∩ 企业策略)

控制策略（合成后）:
  R3: user_confirm  (来源: 企业策略，覆盖项目的 auto_allow)
  R4: deny          (来源: 平台底线，不可覆盖)
```

---

#### 11.7.7 常见错误与解决方案

| 错误 | 原因 | 解决方案 |
|------|------|----------|
| `NETWORK_DENIED` | 访问的域名不在 allowed_hosts | 在 policy.yaml 中添加域名到 network.rules[].allow |
| `WORKSPACE_PATH_DENIED` | 读写路径不在 read_paths / write_paths | 添加路径到 workspace.read_paths 或 write_paths |
| `CAPABILITY_REQUIRED` | 工具需要的能力权限未授予 | 在 tool.yaml 中声明 permissions.required_capabilities |
| `APPROVAL_REQUIRED` | 操作触发 user_confirm | 正常流程，等待用户批准（或调整 controls.overrides） |
| `POLICY_CONFLICT` | 多层策略冲突 | 使用 `/policy show --effective` 查看合成结果 |

---

#### 11.7.8 最佳实践

##### 1. 最小权限原则

**不推荐**：

```yaml
workspace:
  read_paths: ["**"]                     # 过于宽松
  write_paths: ["**"]
```

**推荐**：

```yaml
workspace:
  read_paths:
    - workspace/input/**
    - knowledge/docs/**
  write_paths:
    - workspace/output/**
```

##### 2. 显式 > 隐式

**不推荐**：依赖默认值，不写 network.rules

**推荐**：显式列出所有需要的域名

```yaml
network:
  default: deny
  rules:
    - tool: web_search
      allow: [api.bing.com]              # 显式列出
      methods: [GET]
```

##### 3. 分层治理

- **平台层**：定义不可突破的安全底线（如禁止访问内网）
- **企业层**：定义组织级上限（如允许的外部 API 范围）
- **项目层**：定义具体 Agent 需要的权限（最小化）

##### 4. 审计高风险操作

对 R3-R4 操作，始终启用详细审计：

```yaml
audit:
  level: detailed
  detailed_capabilities:
    - message.send
    - external.update
    - workspace.delete
```

---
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
### 11.9 开发者 Step-by-Step 指南

本节提供从零创建 Custom Tool 和 Skill 的完整流程，包括开发、测试、调试和提交的最佳实践。

---

#### 11.9.1 创建 Custom Tool 的完整流程

##### Step 1: 规划工具功能

**明确以下问题**：
- 工具的核心功能是什么？（一句话描述）
- 需要哪些输入参数？（必填/可选、类型、约束）
- 输出什么结果？（结构、格式）
- 需要哪些能力权限？（web.read, workspace.write, etc.）
- 是否需要网络访问？（域名白名单）
- 是否需要访问 Workspace？（读写路径）

**示例规划**：

```text
工具名称: github_repo_analyzer
功能: 分析 GitHub 仓库的基本信息（stars、forks、语言分布）
输入:
  - repo_url (必填, string): GitHub 仓库 URL
  - include_contributors (可选, boolean, 默认 false): 是否包含贡献者信息
输出:
  - repo_info (object): 包含 name, stars, forks, language, contributors
能力权限: web.read
网络访问: api.github.com (GET)
Workspace: 无需访问
```

---

##### Step 2: 生成工具骨架

```text
devkit ▸ /tool new github_repo_analyzer --kind custom

[12:00:10] ✓ tool.scaffold   tools/github_repo_analyzer.tool.yaml
                              tools/github_repo_analyzer.py
```

**生成的文件**：

```yaml
# tools/github_repo_analyzer.tool.yaml
id: github_repo_analyzer
kind: custom
description: TODO 工具用途
entry: tools/github_repo_analyzer.py
export: [github_repo_analyzer.analyze]
permissions:
  required_capabilities: []
timeout: 30s
audit_level: standard
```

```python
# tools/github_repo_analyzer.py

def analyze():
    """TODO 实现工具逻辑"""
    pass
```

---

##### Step 3: 实现工具逻辑

**编辑 Python 文件**：

```text
devkit ▸ /edit tools/github_repo_analyzer.py
```

**完整实现**：

```python
# tools/github_repo_analyzer.py
from devkit.decorators import tool
from typing import Optional, List
import requests

@tool(
    name="github_repo_analyzer",
    description="分析 GitHub 仓库的基本信息（stars、forks、语言分布）",
    capabilities=["web.read"],
    network={
        "allowed_hosts": ["api.github.com"],
        "methods": ["GET"]
    },
    timeout="30s",
    audit_level="standard"
)
def analyze(
    repo_url: str,
    include_contributors: bool = False
) -> dict:
    """
    分析 GitHub 仓库。
    
    Args:
        repo_url: GitHub 仓库 URL（如 https://github.com/user/repo）
        include_contributors: 是否包含贡献者信息（默认 False）
    
    Returns:
        仓库信息对象，包含 name、stars、forks、language、contributors（可选）
    """
    # 解析仓库 URL
    parts = repo_url.rstrip('/').split('/')
    if len(parts) < 2:
        raise ValueError(f"Invalid repo URL: {repo_url}")
    
    owner, repo = parts[-2], parts[-1]
    
    # 调用 GitHub API
    api_url = f"https://api.github.com/repos/{owner}/{repo}"
    response = requests.get(api_url, timeout=30)
    response.raise_for_status()
    
    data = response.json()
    
    result = {
        "name": data["full_name"],
        "stars": data["stargazers_count"],
        "forks": data["forks_count"],
        "language": data["language"],
        "description": data["description"],
        "url": data["html_url"]
    }
    
    # 可选：获取贡献者
    if include_contributors:
        contributors_url = f"{api_url}/contributors"
        contributors_resp = requests.get(contributors_url, timeout=30)
        contributors_resp.raise_for_status()
        contributors_data = contributors_resp.json()
        
        result["contributors"] = [
            {
                "login": c["login"],
                "contributions": c["contributions"]
            }
            for c in contributors_data[:10]  # 只取前 10 个
        ]
    
    return result
```

---

##### Step 4: 完善 tool.yaml

**编辑配置文件**：

```text
devkit ▸ /edit tools/github_repo_analyzer.tool.yaml
```

**完整配置**：

```yaml
# tools/github_repo_analyzer.tool.yaml
id: github_repo_analyzer
kind: custom
name: GitHub Repo Analyzer
description: 分析 GitHub 仓库的基本信息
version: 1.0.0
author: internal
license: MIT

entry: tools/github_repo_analyzer.py
export: [github_repo_analyzer.analyze]

# 以下字段在 @tool 中已定义，这里可覆盖
permissions:
  required_capabilities:
    - web.read

network:
  allowed_hosts:
    - api.github.com
  methods:
    - GET

timeout: 30s
audit_level: standard
retryable: true

errors:
  - code: INVALID_REPO_URL
    retryable: false
    message: "仓库 URL 格式无效"
  - code: REPO_NOT_FOUND
    retryable: false
    message: "仓库不存在或无访问权限"
  - code: GITHUB_API_ERROR
    retryable: true
    message: "GitHub API 调用失败"
```

---

##### Step 5: 验证工具

```text
devkit ▸ /tool validate github_repo_analyzer

[12:10:10] ▸ tool.validate   github_repo_analyzer
            kind      custom
            entry     tools/github_repo_analyzer.py
            function  analyze

[12:10:11] ✓ schema.generated
            inputs    2 fields (repo_url, include_contributors)
            outputs   1 field (dict with 6 keys)

[12:10:11] ✓ permissions.checked
            required  web.read

[12:10:11] ✓ network.checked
            allowed   api.github.com
            methods   GET

[12:10:11] ✓ tool.valid
```

---

##### Step 6: 测试工具

```text
devkit ▸ /tool test github_repo_analyzer \
         --param repo_url="https://github.com/anthropics/anthropic-sdk-python" \
         --param include_contributors=true

[12:15:10] ▸ tool.test   github_repo_analyzer
            params    repo_url=https://github.com/anthropics/anthropic-sdk-python
                      include_contributors=true

[12:15:12] ✓ tool.executed
            duration  1.8s
            result    {
                        "name": "anthropics/anthropic-sdk-python",
                        "stars": 1234,
                        "forks": 89,
                        "language": "Python",
                        "description": "Python SDK for Anthropic API",
                        "url": "https://github.com/anthropics/anthropic-sdk-python",
                        "contributors": [
                          {"login": "user1", "contributions": 120},
                          {"login": "user2", "contributions": 45},
                          ...
                        ]
                      }
```

---

##### Step 7: 在 Agent 中启用工具

**编辑 agent.yaml**：

```text
devkit ▸ /edit agent.yaml
```

**添加到 tools.custom**：

```yaml
# agent.yaml
tools:
  builtin:
    - text_analyzer
  custom:
    - github_repo_analyzer    # 新增
  mcp: []
```

---

##### Step 8: 端到端测试

```text
devkit ▸ /run "分析 anthropics/anthropic-sdk-python 仓库"

[12:20:10] ▸ run.starting   sess_130

[12:20:15] ▸ tool.call   github_repo_analyzer
            params    repo_url="https://github.com/anthropics/anthropic-sdk-python"

[12:20:17] ✓ tool.result
            stars     1234
            forks     89
            language  Python

[12:20:20] ✓ run.completed
            duration  10s
            output    详细分析报告（见 workspace/ws_050/analysis.md）
```

---

##### Step 9: 提交（可选）

```text
devkit ▸ /submit

[12:25:10] ▸ submit.checking
            - schema validation
            - security scan
            - permission check
            - network policy check

[12:25:15] ✓ submit.ready
            package   agent-v1.0.0.tar.gz
            next      上传到开发者中心
```

---

#### 11.9.2 创建 Skill 的完整流程

##### Step 1: 规划 Skill 功能

**明确以下问题**：
- Skill 的核心任务是什么？
- 需要组合哪些工具？
- 输入输出 schema 是什么？
- 需要哪些能力权限？
- 产物格式和校验规则？

**示例规划**：

```text
Skill 名称: repo_comparison
功能: 对比多个 GitHub 仓库的关键指标
输入:
  - repo_urls (必填, List[string]): 仓库 URL 列表
  - metrics (可选, List[string]): 对比维度（默认 ["stars", "forks", "language"]）
输出:
  - comparison_table (string): 对比表文件路径
  - summary (object): 摘要统计
工具依赖:
  - github_repo_analyzer（自定义工具）
  - table_composer（内置工具）
产物:
  - comparison-table.md（必需）
```

---

##### Step 2: 生成 Skill 骨架

```text
devkit ▸ /skill new repo_comparison

[12:30:10] ✓ skill.scaffold   skills/repo_comparison/
                               ├ repo_comparison.skill.yaml
                               └ repo_comparison.md
```

---

##### Step 3: 编写 Skill 配置

**编辑 skill.yaml**：

```yaml
# skills/repo_comparison/repo_comparison.skill.yaml
id: repo_comparison
name: Repo Comparison
description: 对比多个 GitHub 仓库的关键指标
version: 1.0.0
author: internal

prompt: repo_comparison.md

io:
  input:
    repo_urls:
      type: array
      items: string
      minItems: 2
      required: true
      description: 仓库 URL 列表（至少 2 个）
    metrics:
      type: array
      items: string
      required: false
      default: ["stars", "forks", "language"]
      description: 对比维度

  output:
    comparison_table:
      type: string
      description: 对比表文件路径
    summary:
      type: object
      properties:
        repos_count: { type: integer }
        total_stars: { type: integer }
        total_forks: { type: integer }

tools:
  allow:
    - github_repo_analyzer
    - table_composer

permissions:
  required_capabilities:
    - web.read
    - workspace.write

validates:
  - artifact: comparison-table.md
    required: true
    schema: markdown_table
```

---

##### Step 4: 编写 Skill Prompt（SOP）

**编辑 repo_comparison.md**：

```markdown
# Repo Comparison

## 目标

对比多个 GitHub 仓库的关键指标，生成 Markdown 格式的对比表。

## 输入

- **repo_urls** (List[string], 必填): 仓库 URL 列表（至少 2 个）
- **metrics** (List[string], 可选): 对比维度（默认 ["stars", "forks", "language"]）

## 执行步骤

### 1. 数据收集

对每个仓库 URL，调用 `github_repo_analyzer` 工具：

```python
for repo_url in {{input.repo_urls}}:
    result = call_tool("github_repo_analyzer", {
        "repo_url": repo_url,
        "include_contributors": false
    })
    repos_data.append(result)
```

### 2. 数据整理

将收集的数据整理为表格行：

| 仓库 | Stars | Forks | 语言 |
|------|-------|-------|------|
| repo1 | 1234 | 89 | Python |
| repo2 | 5678 | 234 | JavaScript |
| ... | ... | ... | ... |

### 3. 生成对比表

调用 `table_composer` 工具生成 Markdown 表格：

```python
table_data = {
    "headers": ["仓库", "Stars", "Forks", "语言"],
    "rows": [
        [repo["name"], repo["stars"], repo["forks"], repo["language"]]
        for repo in repos_data
    ]
}

table_md = call_tool("table_composer", table_data)
```

输出到 `{{workspace.path}}/comparison-table.md`

### 4. 生成摘要

计算总体统计：

```json
{
  "repos_count": {{input.repo_urls | length}},
  "total_stars": sum([r["stars"] for r in repos_data]),
  "total_forks": sum([r["forks"] for r in repos_data])
}
```

## 输出

- **comparison_table**: `{{workspace.path}}/comparison-table.md`
- **summary**: 摘要统计对象

## 异常处理

- 某个仓库不存在 → 跳过该仓库，继续处理其他仓库，在摘要中记录失败数
- `github_repo_analyzer` 调用失败 → 重试 1 次，仍失败则跳过
- 少于 2 个有效仓库 → 报错并终止

## 质量标准

- 对比表至少包含 2 个仓库
- 所有数据来源标注（GitHub API）
- 表格格式正确（可被 Markdown 渲染器解析）
```

---

##### Step 5: 验证 Skill

```text
devkit ▸ /skill validate repo_comparison

[12:40:10] ▸ skill.validate   repo_comparison
            prompt    repo_comparison.md

[12:40:11] ✓ schema.valid
            inputs    2 fields (repo_urls, metrics)
            outputs   2 fields (comparison_table, summary)

[12:40:11] ✓ tools.checked
            required  github_repo_analyzer, table_composer
            status    github_repo_analyzer ✓
                      table_composer ✗ (未找到)

[12:40:11] ⚠ skill.warnings
            - tool "table_composer" 未在 agent.yaml 中启用
            - prompt 中使用了变量 {{workspace.path}}（确保运行时可用）

[12:40:11] ✓ skill.valid_with_warnings
```

---

##### Step 6: 启用依赖工具

**编辑 agent.yaml**：

```yaml
# agent.yaml
tools:
  builtin:
    - text_analyzer
    - table_composer       # 新增
  custom:
    - github_repo_analyzer
```

---

##### Step 7: 在 Agent 中启用 Skill

```yaml
# agent.yaml
skills:
  enabled:
    - repo_comparison      # 新增
```

---

##### Step 8: 测试 Skill

```text
devkit ▸ /run "对比 anthropics/anthropic-sdk-python 和 openai/openai-python"

[12:50:10] ▸ run.starting   sess_135
            skill     repo_comparison (auto-selected)

[12:50:15] ▸ skill.execute   repo_comparison
            inputs    repo_urls=[...], metrics=[stars, forks, language]

[12:50:17] ▸ tool.call   github_repo_analyzer (1/2)
[12:50:19] ✓ tool.result

[12:50:20] ▸ tool.call   github_repo_analyzer (2/2)
[12:50:22] ✓ tool.result

[12:50:25] ▸ tool.call   table_composer
[12:50:26] ✓ tool.result

[12:50:28] ✓ skill.completed
            output    comparison-table.md
            summary   {"repos_count": 2, "total_stars": 6912, "total_forks": 323}

[12:50:30] ✓ run.completed
            duration  20s
            artifacts comparison-table.md
```

---

#### 11.9.3 测试与调试最佳实践

##### 1. 单元测试工具

```text
# 测试单个工具，不启动完整 Agent
devkit ▸ /tool test github_repo_analyzer \
         --param repo_url="https://github.com/test/repo" \
         --mock-network                    # Mock 网络调用（快速测试）
```

##### 2. Skill 干跑（Dry Run）

```text
# 不实际执行，只检查流程
devkit ▸ /skill dry-run repo_comparison \
         --param repo_urls='["https://github.com/a/b", "https://github.com/c/d"]'

[13:00:10] ▸ skill.dry_run   repo_comparison

执行计划:
  1. 调用 github_repo_analyzer (repo_urls[0])
  2. 调用 github_repo_analyzer (repo_urls[1])
  3. 调用 table_composer
  4. 输出 comparison-table.md

工具依赖检查:
  ✓ github_repo_analyzer (已启用)
  ✓ table_composer (已启用)

权限检查:
  ✓ web.read (已授予)
  ✓ workspace.write (已授予)

预估资源:
  duration  ~15s
  cost      ~$0.05
  api_calls 2
```

##### 3. Trace 详细模式

```text
# 查看完整执行过程
devkit ▸ /run --trace detailed "对比两个仓库"

[13:05:10] ▸ run.starting   sess_140
            trace_level  detailed

[13:05:15] ▸ skill.execute   repo_comparison
            ┌─ inputs ─────────────────────────────────────┐
            │ repo_urls: ["https://github.com/a/b", ...]   │
            │ metrics: ["stars", "forks", "language"]       │
            └───────────────────────────────────────────────┘

[13:05:17] ▸ tool.call   github_repo_analyzer
            ┌─ request ────────────────────────────────────┐
            │ {                                             │
            │   "repo_url": "https://github.com/a/b",       │
            │   "include_contributors": false               │
            │ }                                             │
            └───────────────────────────────────────────────┘

[13:05:19] ✓ tool.result
            ┌─ response ───────────────────────────────────┐
            │ {                                             │
            │   "name": "a/b",                              │
            │   "stars": 1234,                              │
            │   ...                                         │
            │ }                                             │
            └───────────────────────────────────────────────┘
```

##### 4. 错误注入测试

```text
# 测试错误处理
devkit ▸ /tool test github_repo_analyzer \
         --param repo_url="https://github.com/invalid" \
         --expect-error REPO_NOT_FOUND

[13:10:10] ▸ tool.test   github_repo_analyzer

[13:10:12] ✓ tool.error_as_expected
            error_code    REPO_NOT_FOUND
            error_message "仓库不存在或无访问权限"
            retryable     false
```

---

#### 11.9.4 提交流程

##### Step 1: 预检

```text
devkit ▸ /submit --dry-run

[13:15:10] ▸ submit.pre_check

检查项:
  ✓ agent.yaml 格式正确
  ✓ 所有 Prompt 文件存在
  ✓ 所有 Tool 已验证
  ✓ 所有 Skill 已验证
  ✓ 权限配置完整
  ⚠ 缺少 display.icon
  ⚠ 缺少 demo_prompts

安全扫描:
  ✓ 无明文凭据
  ✓ 无高风险代码
  ✓ 网络白名单已配置

建议:
  - 添加 display.icon 提升展示效果
  - 添加 demo_prompts 帮助用户理解用法
```

##### Step 2: 正式提交

```text
devkit ▸ /submit

[13:20:10] ▸ submit.packing
            - 打包 agent.yaml
            - 打包 prompts/
            - 打包 tools/
            - 打包 skills/
            - 打包 knowledge/
            - 打包 tests/

[13:20:15] ✓ submit.packed
            package   agent-v1.0.0.tar.gz
            size      2.3 MB
            sha256    a1b2c3...

[13:20:16] ▸ submit.uploading
            target    https://developer.example.com/submissions

[13:20:30] ✓ submit.uploaded
            submission_id  sub_12345
            status         pending_review
            eta            1-3 个工作日

[13:20:30] ℹ submit.next_steps
            - 审核通过后会收到邮件通知
            - 可通过 /review --watch sub_12345 监控审核状态
            - 如有问题，平台会提供反馈报告
```

---

#### 11.9.5 故障排查清单

| 问题 | 可能原因 | 解决方案 |
|------|----------|----------|
| `/tool validate` 失败 | 类型注解缺失或 YAML 格式错误 | 检查 Python 函数签名和 tool.yaml 格式 |
| 工具调用时 `NETWORK_DENIED` | 域名不在 allowed_hosts | 在 policy.yaml 中添加域名到 network.rules |
| Skill 无法调用工具 | 工具未在 tools.allow 中声明 | 在 skill.yaml 的 tools.allow 中添加工具 ID |
| `CAPABILITY_REQUIRED` | 能力权限未声明 | 在 tool.yaml 或 skill.yaml 中声明 permissions.required_capabilities |
| Trace 显示参数为空 | 参数传递错误 | 使用 `--trace detailed` 查看完整请求 |
| `/submit` 失败 | 未通过安全扫描 | 检查是否有明文凭据、是否配置了网络白名单 |

---

#### 11.9.6 快速参考

##### 常用命令

```bash
# 工具开发
/tool new <name> --kind custom         # 创建工具骨架
/tool validate <name>                  # 验证工具
/tool test <name> --param key=value    # 测试工具
/tool list                             # 列出所有工具

# Skill 开发
/skill new <name>                      # 创建 Skill 骨架
/skill validate <name>                 # 验证 Skill
/skill dry-run <name> --param key=val  # Skill 干跑
/skill list                            # 列出所有 Skill

# 配置与调试
/policy test <tool> --host <domain>    # 测试权限规则
/doctor                                # 健康检查
/config show                           # 查看当前配置

# 运行与测试
/run "prompt"                          # 标准运行
/run --trace detailed "prompt"         # 详细 Trace
/run --dry-run "prompt"                # 预览配置

# 提交
/submit --dry-run                      # 预检
/submit                                # 正式提交
```

---
