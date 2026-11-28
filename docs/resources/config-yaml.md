# config.yaml

`trismind/config.yaml` 是项目的主配置。它保存项目名称和说明、可使用的模型档位、Manager Agent 的默认模型、运行时默认值，以及 Tool 或 MCP 可以引用的安全凭据。

项目启动、校验、构建和运行都会读取这个文件。`metadata` 帮助平台识别项目，`model_tiers` 和 `main_agent` 决定使用哪些模型，`run` 决定默认怎样运行，`env` 则集中登记需要安全注入的 token、密码或 API key。

## 项目模板中的配置

创建项目时，模板会生成 `trismind/config.yaml` 并写入标准字段。下面是旅游攻略 Agent 使用的配置：

```yaml
metadata:
  name: travel_guide_agent
  display_name: 旅游攻略生成器
  description: 按目的地与偏好生成可执行的逐日行程。

model_tiers:
  fast:
    provider: anthropic
    model: claude-haiku-4-5
    max_output_tokens: 4000
  normal:
    provider: anthropic
    model: claude-sonnet-4-6
    max_output_tokens: 8000
  advanced:
    provider: anthropic
    model: claude-opus-4-8
    max_output_tokens: 16000

main_agent:
  model:
    provider: anthropic
    model: claude-opus-4-8

run:
  default_ability: main
  default_plan_control: none
  default_workspace_mode: versioned
  default_capability_tier: advanced
  limits:
    max_duration: 30m
    max_tool_calls: 50

env:
  BING_API_KEY: ${local_secure_store:BING_API_KEY}
  WEATHER_API_KEY: ${local_secure_store:WEATHER_API_KEY}
```

模板会根据项目类型填写基础值。项目名称、说明、默认 Ability 和模型应按实际项目调整；只有项目需要访问外部服务时才添加相应的 `env` 条目。

## 配置结构

`config.yaml` 支持以下顶层字段：

| 字段 | 类型 | 是否必填 | 写入方式 | 说明 |
|---|---|---:|---|---|
| [`metadata`](#项目信息) | mapping | 是 | 模板自动写入，按项目修改 | 项目 ID、显示名称和用途说明 |
| [`model_tiers`](#模型档位) | mapping | 是 | 模板自动写入，可按可用模型修改 | `fast`、`normal`、`advanced` 三个模型档位 |
| [`main_agent`](#manager-agent-模型) | mapping | 是 | 模板自动写入，可按项目修改 | Manager Agent 默认使用的模型 |
| [`run`](#运行默认值) | mapping | 是 | 模板自动写入，按项目修改 | 默认 Ability、运行模式和运行限制 |
| [`env`](#安全凭据) | mapping | 否 | 需要外部凭据时由您添加 | 从本机安全存储注入的环境变量 |

`config.yaml` 只识别本页列出的顶层字段。自行添加 `region: jp` 等字段，不会让 Agent、Instructions 或运行环境自动读取或使用这个值。项目的行为规则应写在 Instructions、Ability、Node 或 Skill 中；Tool 和 MCP 使用的凭据应登记在 `env` 中。不要为其它信息自行创建新的 Config 顶层字段。

## 项目信息

`metadata` 用于识别项目并向用户说明项目用途：

| 字段 | 类型 | 是否必填 | 说明 |
|---|---|---:|---|
| [`metadata.name`](#项目信息) | string | 是 | 项目 ID，供 TrisMind 在校验、构建和运行时稳定识别项目 |
| [`metadata.display_name`](#项目信息) | string | 是 | 面向用户显示的项目名称，可以使用中文和空格 |
| [`metadata.description`](#项目信息) | string | 是 | 用一到三句话说明项目用途、主要输入和主要输出 |

`metadata.name` 是项目的稳定 ID，不是面向用户显示的名称。TrisMind 使用它识别项目及其构建产物；创建项目后通常不应随意修改。`metadata.display_name` 才是界面中展示给用户的项目名称。

项目 ID 与其它资源名称使用同一规则：必须以小写英文字母开头，后面只能使用小写英文字母、数字和下划线。ID 中不能包含空格、中划线、点号、斜杠或反斜杠。例如：

- `travel_guide_agent`：有效，适合作为旅游攻略项目的 ID；
- `travel-guide-agent`：无效，包含中划线；
- `Travel Guide`：无效，包含大写字母和空格；
- `../travel-guide`：无效，包含路径跳转内容。

完整规则见[资源名称规则](index.md#名称规则)。

`metadata.description` 应说明项目实际能完成什么，而不是只写“Agent 项目”或“智能助手”。例如，“按目的地、日期和偏好生成包含交通、住宿与活动建议的逐日行程”比“旅游助手”更容易帮助用户和平台理解项目。

## 模型档位

`model_tiers` 把不同成本和能力的模型组织为三个固定档位。Node 或运行配置只需要选择档位，不需要在每个位置重复填写具体模型名。

| 档位 | 适用任务 |
|---|---|
| `fast` | 分类、提取、格式转换等简单且需要快速返回的任务 |
| `normal` | 常规分析、内容生成和大多数业务任务 |
| `advanced` | 复杂推理、长内容生成或对质量要求较高的任务 |

每个档位包含以下字段：

| 字段 | 类型 | 是否必填 | 说明 |
|---|---|---:|---|
| [`provider`](#模型档位) | string | 是 | 模型提供商，例如 `anthropic` |
| [`model`](#模型档位) | string | 是 | 该提供商实际可用的模型名称 |
| [`max_output_tokens`](#模型档位) | integer | 是 | 单次响应最多生成的 token 数，必须大于 `0` |

三个档位都必须存在。您可以让不同档位使用不同模型，也可以暂时使用同一模型并设置不同的输出上限。填写的提供商和模型必须能够在当前运行环境中访问。

`max_output_tokens` 限制单次模型输出长度。值过小可能导致结果被截断，值过大会增加响应时间和资源消耗，应根据该档位承担的任务设置。

## Manager Agent 模型

`main_agent.model` 指定 Manager Agent 默认使用的具体模型：

```yaml
main_agent:
  model:
    provider: anthropic
    model: claude-opus-4-8
```

| 字段 | 类型 | 是否必填 | 说明 |
|---|---|---:|---|
| [`main_agent.model.provider`](#manager-agent-模型) | string | 是 | Manager Agent 使用的模型提供商 |
| [`main_agent.model.model`](#manager-agent-模型) | string | 是 | Manager Agent 使用的具体模型名称 |

Manager Agent 负责理解用户目标、选择 Ability 并整理最终响应，因此这里直接指定模型，而不是引用 `model_tiers` 中的档位。模型必须能够在当前运行环境中访问。

## 运行默认值

`run` 定义没有在本次运行中另行指定时采用的默认行为：

| 字段 | 类型 | 是否必填 | 允许值或限制 |
|---|---|---:|---|
| [`run.default_ability`](#默认-ability) | string | 是 | 项目中已经存在的 Ability 名称 |
| [`run.default_plan_control`](#plan-控制方式) | string | 是 | `none`、`locked` 或 `editable` |
| [`run.default_workspace_mode`](#工作区模式) | string | 是 | 默认工作区使用方式：`versioned`、`direct` 或 `readonly` |
| [`run.default_capability_tier`](#默认模型档位) | string | 是 | `fast`、`normal` 或 `advanced` |
| [`run.limits.max_duration`](#运行限制) | duration | 是 | 大于 `0` 的整数加时间单位，例如 `30s`、`10m`、`2h` |
| [`run.limits.max_tool_calls`](#运行限制) | integer | 是 | 大于或等于 `0`；`0` 表示本次运行不能调用 Tool |

### 默认 Ability

`run.default_ability` 是项目默认处理请求的 Ability。它填写 Ability 的 `name`，并且该名称必须已经存在于 `abilities/` 中。

```yaml
run:
  default_ability: main
```

重命名或删除默认 Ability 时，需要同步修改该字段，否则项目校验会报告资源引用不存在。

### Plan 控制方式

`run.default_plan_control` 决定运行开始后如何处理任务计划：

| 值 | 含义 |
|---|---|
| `none` | 不要求使用固定计划，Agent 根据任务直接组织执行 |
| `locked` | 使用已经确定的计划，运行过程中不能修改计划内容 |
| `editable` | 运行过程中可以根据新信息调整计划 |

### 工作区模式

`run.default_workspace_mode` 决定 Agent 如何使用本次运行的工作区：

| 值 | 含义 |
|---|---|
| `versioned` | 使用 TrisMind 管理的工作区，可通过 Workspace 命令创建快照、比较差异和恢复内容 |
| `direct` | 直接使用当前绑定的工作区，不提供 `versioned` 模式的版本管理保障 |
| `readonly` | 只允许读取工作区内容，不允许创建、修改或删除文件 |

`versioned` 不会在每次修改后自动创建快照；快照由您通过 Workspace 命令创建。完整操作见 [工作区管理](../cli/4-3-common-commands.md#工作区管理)。工作区模式也不会放宽 Policy。即使使用 `direct`，`workspace.write` 被 Policy 拒绝时仍不能写入文件。

### 默认模型档位

`run.default_capability_tier` 指定本次运行没有单独选择模型档位时使用的默认值。它只能填写 `fast`、`normal` 或 `advanced`，并引用 [`model_tiers`](#模型档位) 中的同名配置。该字段选择档位，不直接填写模型提供商或模型名称。

### 运行限制

`run.limits` 为单次运行设置资源上限：

- `max_duration` 达到上限后停止继续执行，避免任务无限等待；
- `max_tool_calls` 达到上限后不再调用 Tool，避免重复调用或意外消耗外部服务额度。

这些限制是项目默认值。具体运行可以在产品允许的范围内使用更严格的限制，但不能绕过平台设置的上限。

## 安全凭据

`env` 用于登记 Tool 或 MCP 需要的 token、密码和 API key。key 是提供给运行环境的变量名称，必须以大写英文字母开头，后面可以使用大写英文字母、数字和下划线。

value 使用本机安全存储引用，不在项目文件中保存真实凭据：

```yaml
env:
  GITHUB_TOKEN: ${local_secure_store:GITHUB_TOKEN}
```

`${local_secure_store:GITHUB_TOKEN}` 表示运行时从本机安全存储读取名为 `GITHUB_TOKEN` 的值，再以同名环境变量提供给需要它的资源。项目文件只保存引用，因此可以提交到版本控制；真实 token 不会写入 `config.yaml`。

例如，MCP 可以通过 `auth.token_env: GITHUB_TOKEN` 引用这里登记的环境变量。完整配置见 [MCP 认证配置](mcp-config.md#认证配置)。

不要在 `env` 中直接填写 token、密码或 API key。CLI 展示 `env` 时应隐藏真实值，只显示变量名称和安全引用状态。

## 编辑和校验

您可以使用 IDE 编辑完整的 `trismind/config.yaml`。在 `Config ▸` 中，`list` 用于查看全部配置项，`get <key>` 用于查看一个字段，`set <key> <value>` 用于修改已有的标量字段。完整操作方法见 [Config 命令](../cli/4-5-resource-commands.md#config)。

列表、映射和新增的 `env` 条目使用 IDE 编辑。修改后执行 `validate`；校验会检查：

- 必填顶层字段是否存在，字段类型是否正确；
- 项目 ID、显示名称和说明是否符合要求；
- 三个模型档位及其模型字段是否完整；
- 默认 Ability 是否存在；
- 运行模式、模型档位和限制值是否合法；
- `env` 是否使用有效的变量名称和安全存储引用。

CLI 修改单个字段时，会先校验修改后的完整文件；校验失败则保留原文件。Config 存在校验错误时，`build` 不会生成项目产物。
