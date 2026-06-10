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
