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
