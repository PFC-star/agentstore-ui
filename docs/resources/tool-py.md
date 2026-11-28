# 本地 Tool

本地 Tool 是项目中由 Python 实现、可被 Node 调用的工具。每个 Tool 固定以 `tool.py` 作为入口文件；名称、用途、输入、输出、权限、超时和重试次数都通过入口函数上的 `@tool` 装饰器声明。

目录位置：`tools/local/<tool-name>/`

## 创建后的文件

执行 `Tool ▸ new weather_query` 后，CLI 创建 `tools/local/weather_query/tool.py`：

```python
from typing import Any

from devkit.decorators import tool


@tool(
    name="weather_query",
    description="Describe what this Tool does.",
    input_schema={
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "Describe this parameter.",
            },
        },
        "required": ["query"],
    },
    output_schema={
        "type": "object",
        "properties": {
            "ok": {
                "type": "boolean",
                "description": "Whether the call completed successfully.",
            },
        },
        "required": ["ok"],
    },
    capabilities=[],
    timeout="30s",
    max_retries=0,
)
def run(query: str) -> dict[str, Any]:
    raise NotImplementedError("Implement weather_query")
```

创建后，您需要补充装饰器中的说明和结构，并实现入口函数。CLI 不创建 `tool.yaml` 或 README。操作方式见 [Tool 命令](../cli/4-5-resource-commands.md#tool)。

## 完整示例

```python
from typing import Any

from devkit.decorators import tool


@tool(
    name="weather_query",
    description="查询目的地指定日期的天气与季节建议。",
    input_schema={
        "type": "object",
        "properties": {
            "destination": {
                "type": "string",
                "description": "需要查询的城市或地区名称。",
            },
            "date": {
                "type": "string",
                "description": "查询日期，格式为 YYYY-MM-DD。",
            },
        },
        "required": ["destination", "date"],
    },
    output_schema={
        "type": "object",
        "properties": {
            "ok": {
                "type": "boolean",
                "description": "查询是否成功。",
            },
            "summary": {
                "type": "string",
                "description": "天气概况和季节建议。",
            },
        },
        "required": ["ok", "summary"],
    },
    capabilities=["web.read"],
    timeout="30s",
    max_retries=2,
)
def run(destination: str, date: str) -> dict[str, Any]:
    return {
        "ok": True,
        "summary": f"{destination} 在 {date} 的天气结果",
    }
```

## 目录和入口

`tool.py` 是固定入口文件，但 Tool 不必只有一个 Python 文件。复杂实现可以拆分为同目录模块：

```text
tools/local/report_export/
├── tool.py
├── formatter.py
├── schemas.py
└── clients/
    └── storage.py
```

`tool.py` 中由 `@tool` 修饰的函数是调用入口；其它文件只提供实现代码。入口文件和辅助模块不能通过相对路径跳出当前 Tool 目录，也不能依赖个人机器上的未登记文件。

一个 `tool.py` 只定义一个对外 Tool 入口。入口函数使用具名参数，参数名称和必填关系必须与 `input_schema` 一致；返回值必须符合 `output_schema`。

## 装饰器字段

| 字段 | 类型 | 是否必填 | 说明 |
|---|---|---:|---|
| [`name`](#名称和说明) | string | 是 | Tool 名称，与目录名和 Node 引用一致 |
| [`description`](#名称和说明) | string | 是 | Tool 做什么以及何时调用 |
| [`input_schema`](#输入和输出) | JSON Schema object | 是 | 输入参数、类型、说明和必填项 |
| [`output_schema`](#输入和输出) | JSON Schema object | 是 | 返回字段、类型、说明和必填项 |
| [`capabilities`](#权限和凭据) | list[string] | 是 | Tool 可能执行的受控能力 |
| [`timeout`](#超时和重试) | duration string | 是 | 单次调用最长运行时间 |
| [`max_retries`](#超时和重试) | integer | 是 | 首次失败后最多重试的次数 |

## 名称和说明

`name` 必须以小写英文字母开头，后面只能使用小写英文字母、数字和下划线。目录 `tools/local/weather_query/`、装饰器 `name="weather_query"` 和 Node 引用必须一致。

`description` 应准确说明操作对象、动作和主要结果。它用于帮助 Agent 判断何时调用 Tool，不要只写“查询工具”或“辅助函数”。

## 输入和输出

`input_schema` 与 `output_schema` 使用 JSON Schema 的对象结构。每个字段至少写明 `type` 和 `description`；必填字段列在 `required` 中。数组应说明 `items`，对象应继续说明 `properties`。

入口函数的参数名称、Python 类型标注和 `input_schema.properties` 应保持一致。返回结果应为可序列化值，并符合 `output_schema`。失败时可以抛出带有可读信息的异常，或返回 schema 中明确声明的错误字段。

## 超时和重试

`timeout` 使用大于零的整数加时间单位，例如 `30s`、`2m`。

`max_retries` 是首次调用失败后允许再次尝试的最大次数：

- `0`：不重试；
- `1`：最多再调用一次；
- `2`：最多再调用两次。

可能创建重复外部内容或重复写入数据的 Tool 应使用 `0`，除非实现具备幂等性。超时和重试不会绕过 Policy。

## 权限和凭据

`capabilities` 必须列出 Tool 可能执行的全部受控操作。完整名称和裁决规则见 [Policy 的能力权限](policy-yaml.md#能力权限)。

API key、token 和密码登记在 Config 的 [`env`](config-yaml.md#安全凭据) 中，由 Python 代码从环境变量读取。不要把真实凭据写进源码。

## Node 引用

Node 在 `tools` 列表中填写 Tool 名称：

```yaml
tools:
  - weather_query
```

本地 Tool 与 MCP Tool 共用该列表；名称必须能唯一解析到已配置的工具。

## 编辑和校验

您可以在 Tool 目录中增加辅助模块，但必须保留 `tool.py` 入口。校验会检查目录与装饰器名称、入口函数、输入输出 schema、超时、重试次数、capability 和 Node 引用。
