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
