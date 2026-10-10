## 4. 开发者端到端旅程

> 本章读者与怎么读：
> - **想理解产品的人**读 §4.1–§4.3 就够——一张旅程图 + 一句话讲清「从零到交付」每一步在做什么、为什么。
> - **要照着开发的人**读 §4.4 起——每一步给出确切命令、输入、产物落盘路径、以及 `market-research-agent-demo` 的实证走查。
> - 本章描述的是**运行版代码（`原型/devkit/`）+ `原型/demo_projects/market-research-agent-demo/` 的当前实际行为**，可复现。凡与总纲 V2、旧 README 冲突处，一律以代码为准，冲突点在 §4.11「与文档不一致」显式标注。
> - 实现状态标签：✅ 已实现可复现 · 🚧 部分实现（UI 骨架/mock） · ⚠️ 与文档不一致（需校准）。

### 4.1 旅程一句话

DevKit 把「一个 Agent」从个人本地能跑的 prompt/脚本，工程化成可**初始化 → 配置 → 编译 → 打包 → 测试 → 运行调试 → 提交审核 → 迭代**的标准 Agent Package。整条链路是**作用域化**的：你始终清楚自己在 `devkit ▸`（项目外）、`<project> ▸`（项目层）、资源页（`Tool ▸`/`Skill ▸`/…）、还是 `run:<session> ▸`（运行态），每一层能敲的命令都由这个作用域决定。

贯穿全程有一条**不可动摇的资产边界**：

> **开发者只编辑「源」，`trismind/generated/**` 一律只读、由 `/sync` 或 `/build` 生成。手改生成物会在下次 sync/build 被覆盖。**

这条边界是理解整个旅程的钥匙——所有配置动作（prompt/tool/skill/knowledge/policy/mcp）改的都是源文件，而运行时与提交只信任编译后的 `generated/` 装配。

### 4.2 开发者旅程图

```mermaid
flowchart TB
    subgraph L0["devkit ▸ (项目外)"]
        login["login\n连接开发者中心"]
        new["/new 向导\nname → template(minimal/full/empty) → path"]
    end

    subgraph L1["&lt;project&gt; ▸ (项目层)"]
        open["/open market-research-agent-demo"]
        editmeta["/edit metadata | config | policy\n改基础身份/变量/权限"]
    end

    subgraph L2["资源页 (source 编辑)"]
        prompt["/prompt system\nprompts/system.md"]
        know["/knowledge add + retrieval.yaml"]
        skill["/skill new  skills/&lt;name&gt;/SKILL.md"]
        tool["/tool new  tools/&lt;name&gt;/tool.py (@tool)"]
        mcp["/tool mcp  add→discover→connect"]
        policy["/policy edit  能力+网络治理"]
    end

    subgraph L3["编译 & 打包"]
        sync["/sync\n源 → trismind/generated/**"]
        build["/build\nvalidate→sync→discover→zip"]
    end

    subgraph L4["验证"]
        validate["/validate · /doctor"]
        test["/test\n用例回归"]
    end

    subgraph L5["run:&lt;session&gt; ▸ (运行调试)"]
        run["/run 瀑布流\nauto 自动协作 / workflow 专项"]
    end

    subgraph L6["交付"]
        submit["/submit --bump patch\n预检 + 打包上传"]
        review["/review\n看审核状态"]
    end

    login --> new --> open --> editmeta
    editmeta --> prompt & know & skill & tool & mcp & policy
    prompt & know & skill & tool & mcp & policy --> sync
    sync --> build --> validate --> test --> run
    run -->|满足 DoD| submit --> review
    review -->|需改| editmeta
    run -.->|发现问题回改源.-> prompt
    classDef gen fill:#e8f0ff,stroke:#3b6;
    class sync,build gen;
```

> 图为 diagrams-as-code（mermaid），随文本进 git、可 diff、可评审。

### 4.3 旅程阶段速览（命令 / 输入 / 产物）

| 阶段 | 作用域 | 主命令 | 输入 | 产物（落盘路径） | 状态 |
|---|---|---|---|---|---|
| 初始化 | `devkit ▸` | `/new`（向导） | 项目名、模板、路径 | 全套源文件目录骨架 | ✅ |
| 打开 | `devkit ▸` | `/open <name\|path>` | 项目名或路径 | `current_scope=project` | ✅ |
| 配 prompt | `Prompt ▸` | `/prompt system` → `/edit` | 系统提示文本 | `prompts/system.md` | ✅ |
| 配 knowledge | `Knowledge ▸` | `/knowledge add` / `edit` | md/csv + 检索参数 | `knowledge/*.md`、`knowledge/<name>.retrieval.yaml` | ✅ |
| 配 skill | `Skill ▸` | `/skill new <name>` | SKILL.md 正文 | `skills/<name>/SKILL.md` + 子目录 | ✅ |
| 配 tool | `Tool ▸` | `/tool new <name>` | `@tool` + 函数签名 + docstring | `tools/<name>/tool.py` `tool.yaml` | ✅ |
| 配 MCP | `MCP ▸` | `/tool mcp add→discover→connect` | server 定义、token_env | `tools/mcp/<name>/config.yaml` | 🚧(握手为模拟) |
| 配 policy | `Policy ▸` | `/policy edit` | 能力四态 + 网络白名单 | `trismind/policy.yaml` | ✅ |
| 编译 | `<project> ▸` | `/sync [target]` | 上述全部源 | `trismind/generated/**`（只读） | ✅ |
| 打包 | `<project> ▸` | `/build` | 已编译源 | `.trismind/builds/manifest.yaml` + `<project>.zip` | ✅ |
| 自检 | `<project> ▸` | `/doctor` `/validate` | — | 校验报告���屏显） | ✅ |
| 测试 | `<project> ▸` | `/test [--case\|--failed]` | `test/*.test.yaml` | 结果（mock ✓） | 🚧(mock) |
| 运行调试 | `run:<sess> ▸` | `/run ["prompt"]` | 一句需求 | `.trismind/runs/`、`workspace/output/`、Session | ✅ |
| 提交 | `<project> ▸` | `/submit --bump patch` | version/note | `submission`（需 login+online） | 🚧(上传为模拟) |
| 审核迭代 | `<project> ▸` | `/review` → 回改 → `/submit --bump` | — | `review_status` | 🚧 |

---

### 4.4 Step 0 · 登录与初始化（`devkit ▸`）

启动 DevKit（`python 原型/devkit_v04.py`，入口是向后兼容 shim，真正实现在 `devkit/app.py:main`）后落在 `devkit ▸` 层。banner 原话即产品自我定义（`app.py:904`）：

> DevKit 是 TrisMind Agent Store 的本地开发台——在这里定义、运行、测试、提交你的 Agent。

**登录**（`login`，非在线操作不强制）：连接开发者中心，`/submit`、`/review` 需要 `login` 且 `online=True`（`app.py:148-149` 二次门控）。

**新建项目**（`/new`，`handlers.py:505`）：不接受参数，全程走向导面板三步——

```text
1) Project name        →  例：market-research-agent-demo
2) Template picker      →  ● minimal  metadata.yaml + trismind/ + test/ + workspace/
                          ○ full     + skills/ tools/ prompts/ knowledge/
                          ○ empty    metadata.yaml + trismind/
3) Project path         →  落盘目录
```

> 三个模板选项来自 `handlers.py:_new_template_options`（`513`）。`full` 才会铺出 `skills/ tools/ prompts/ knowledge/`——做 `market-research` 这种全配置面 Agent 应选 `full`。
> 注意：`/new` 只**建文件不自动进入**，仍留在 `devkit ▸`，需要 `/open` 打开。项目内另有 `/init`（`handlers.py:1327`）是交互式修复向导，按模板补目录、已存在文件默认 keep 不覆盖。

**打开项目**（`/open <name|path>`，`handlers.py:1026`）后进入 `<project> ▸`，`current_scope='project'`。

---

### 4.5 Step 1 · 配 prompt（`Prompt ▸`）

根级 `prompts/system.md` 是主 Agent 的 L5 系统提示，也是 `/build` 的必需文件（缺失即 blocker，`fix: /prompt system`）。

- 进入：`/prompt system` 开页；`/edit prompts/system.md` 进内置 Editor。
- 支持 Jinja 变量与条件块，引用 `trismind/config.yaml` 的 `variables`。

`market-research` 实证（`prompts/system.md` 摘录）：

```markdown
# Market Research Agent System Prompt
You are a DevKit market research agent for {{variables.default_market}}.
Research scope:
- Region: {{variables.default_region}}
- Competitors: {{variables.default_competitors | join(", ")}}
Follow project policy:
- Do not invent pricing or availability.
- Every pricing or positioning claim must cite a source when citation_required is true.
- Write final artifacts into workspace/output.
{% if run.plan_control == "editable" %}
Ask for clarification before executing ambiguous research steps ...
{% endif %}
```

变量的来源是 `trismind/config.yaml`（源）：

```yaml
variables:
  default_market: AI coding assistants
  default_region: US
  default_competitors: [Cursor, GitHub Copilot, Claude Code, Windsurf]
  citation_required: true
  GITHUB_TOKEN: ${local_secure_store:GITHUB_TOKEN}   # secret 用引用，不写明文
run:
  default_plan_control: none
  default_capability_tier: auto
  default_workspace_mode: versioned
```

---

### 4.6 Step 2 · 配 knowledge（`Knowledge ▸`）

进入 `/knowledge`（`handlers.py:8482`），动作集：`list / add <path> / edit <name|config> / remove / validate [name|--all] / preview / reindex`。

- **源**：`knowledge/*.md`、`*.csv` 放事实材料；`knowledge/<name>.retrieval.yaml` 放检索参数。
- **边界**：`add` 拒绝绝对路径与 `..` 逃逸，只允许项目内 markdown/yaml 或目录（`handlers.py:8520+`）。

`market-research` 实证 4 个知识文件 + 检索配置（`knowledge/ai-coding-assistants.retrieval.yaml`）：

```yaml
retrieval:
  top_k: 10
  score_threshold: 0.75
  retrieval_mode: hybrid
  max_chunks: 5
  use_chat_history: true
rerank:
  enabled: true
  top_n: 5
```

`/sync` 会汇总生成 `trismind/generated/knowledge/index.yaml`，`reindex` 建本地 `.trismind/index/knowledge.sqlite`（mock 索引）。

> ⚠️ 命名不自洽：`/sync` 生成的 `agent.yaml` 引用 `knowledge/retrieval.yaml` 作 `config_source`，但 demo 实际文件按源命名为 `ai-coding-assistants.retrieval.yaml`，且被当作 source 之一列进 `index.yaml`。检索配置是「全局单文件」还是「逐源文件」当前实现不统一（详见 §4.11）。

---

### 4.7 Step 3 · 配 skill（`Skill ▸`）

进入 `/skill`（`handlers.py:7922`），动作集：`new <name> / import <path> / list / edit <name> / validate <name> / remove <name>`。

- **规范**：遵循 Agent Skills（agentskills.io）。`skills/<name>/SKILL.md` 必需，YAML frontmatter 必含 `name`（须等于目录名、小写连字符/下划线）+ `description`；正文是运行时注入行为。
- **脚手架**：`/skill new` 建 `SKILL.md` + `scripts/ templates/ references/ assets/` 兄弟目录（各含 `.gitkeep`）。校验只查 frontmatter 的 `name`+`description`，`hooks/agents/assets` 扩展仅告警不阻断。

`market-research` 实证 3 个 skill：`research-planner`、`table-composer`、`full-market-research-workflow`（完整布局含 `agents/ references/ scripts/ templates/ assets/`）。`research-planner/SKILL.md` 头部：

```markdown
---
name: research-planner
description: Plans evidence collection and extracts normalized competitor facts for market research.
---
# research-planner
## Role
You convert broad market-research goals into a concrete evidence plan ...
```

---

### 4.8 Step 4 · 配 tool（`Tool ▸`，code-as-schema）

进入 `/tool`（`handlers.py:8057`），动作集：`new <name> / import <agent>.<tool> / list / edit <name> / validate <name> / remove <name> / mcp`。

> ⚠️ `/tool new` 已不再有 `--kind` 选项（`tool.kind.removed`）——HTTP/网络需求写进 `@tool` 元数据，不在创建期选类型。

Tool 的唯一真相源是 `tool.py`：`@tool` 装饰器 + 函数签名类型注解 + `TypedDict`/`Literal`/`Annotated` + docstring，`/sync` 从源码解析生成 `tool.yaml`。**`capabilities` 只声明能力，不写 allow/deny**——权限决策留给 `policy.yaml`。

`market-research` 实证 `tools/market_research_exporter/tool.py`：

```python
@tool(
    name="market_research_exporter",
    description="Export normalized market research records into Markdown and JSON artifacts.",
    capabilities=["workspace.write", "data.export"],   # 声明，非权限决定
    timeout="30s", audit_level="detailed", retryable=False,
    errors=[{"code": "INVALID_RECORDS", ...}, {"code": "INVALID_OUTPUT_PATH", ...}],
)
def export_report(
    records: Annotated[list[ResearchRecord], "Normalized market research records to export."],
    output_dir: str = "workspace/output",
    basename: str = "market-research-export",
    format: Literal["markdown_and_json"] = "markdown_and_json",
) -> ExportResult: ...
```

参数边界写死在工具内部（`_safe_output_dir` 强制路径必须在 `workspace/output` 下、`_safe_basename` 正则限制文件名）。

`/sync tool` 后生成 `trismind/generated/tools/market_research_exporter/tool.yaml`（顶部标 `GENERATED BY DevKit. DO NOT EDIT BY HAND.`），把 `records` 映射成 `type: array / required: true` 等。

> **build 门禁**（`handlers.py:_build_blockers`）：每个 `tool.py` 必须含 `@tool` 装饰器 + `def run|export_report(`，否则阻断打包。

---

### 4.9 Step 5 · 配 MCP（`MCP ▸`）

MCP 已并入 Tool 体系：顶层 `/mcp` 只留迁移提示，真正入口是 `/tool mcp`（`_tool_mcp`，`handlers.py:9096`）。命令面收敛为七个：

```text
add / add-json / discover / connect / list / schema / remove
```

> **已移除，不要写成现存功能**（`handlers.py:9138-9153`）：
> - `perm / show / test / ide / reload / reset / logs / auth` → 敲了报 `mcp.command.removed`。**连接与鉴权统一走 `connect`；工具启用/权限改配置后 `/sync mcp`。**
> - `enable / disable / discovered / tools` → 报 `mcp.command.moved`，引导去编辑 `config.yaml` 的 `enabled` 开关 + `/sync mcp`。

远程 server 标准例程（github）：

```text
1) add github          # 建 tools/mcp/github/config.yaml (type: remote)
2) discover github     # 探测工具，写入配置（enabled: false）
3) 编辑 config.yaml     # 把要用的工具改 enabled: true，设 control 权限
4) connect github      # 认证 + 握手，落 authenticated=true / status=ready
5) /sync mcp           # 只把 enabled:true 的工具生成进装配
```

`market-research` 实证 `tools/mcp/github/config.yaml`（片段，一 server 一目录）：

```yaml
name: github
type: remote
url: https://mcp.github.example.com/mcp
auth:
  connection_ref: github_oauth
  token_env: GITHUB_MCP_TOKEN
  env: { GITHUB_TOKEN: ${local_secure_store:GITHUB_TOKEN} }   # secret 用引用不内联
tools:
  github.search_repos:
    enabled: true
    capabilities: [web.read]
    control: auto_permissions     # 运行时权威字段
    methods: [GET]
  github.create_issue:
    enabled: false
    capabilities: [ticket.create]
    control: user_confirm
    methods: [POST]
```

- `discover` 是模拟探测（`handlers.py:9791`），返回 `<name>.search/.fetch/.create` 三个工具，以 `enabled:false + control:user_confirm` 追加进 `tools:` 块，开发者手动改 `enabled:true`。
- `connect`（`_mcp_connect`，`handlers.py:9837`）六步状态机：找 server → 配置存在 → `_validate_editor_file` 校验（`type` 必须 `local|remote`、须有 `tools:`）→ 解析 `token_env`（缺失标注但不阻断）→ 模拟握手统计 enabled 工具 → 落 `authenticated=true/status=ready`。
- `/sync mcp` 只把 `enabled:true` 的工具生成进 `trismind/generated/mcp/<server>.yaml`。

> ⚠️ demo 里 `market-research` 的 `custom_http/local_docs/local_stdio` 用了 `transport:` 而非 `type:`，会触发校验器 `type must be local or remote` 失败（demo 数据与代码契约不一致，详见 §4.11）。

---

### 4.10 Step 6 · 配 policy（`Policy ▸`，治理前置）

进入 `/policy`（`handlers.py:2055`），编辑 `trismind/policy.yaml`。权限采用「**能力四态 → 网络 host→method → 运行时强制**」三层模型。

**能力四态**：`allow`（恒定放行，无副作用能力如 `user.ask`/`knowledge.read`）/ `auto_permissions`（允许但仍叠加网络等维度联合裁决）/ `user_confirm`（执行前须用户确认）/ `deny`（红线禁止）。

`market-research` 实证 `trismind/policy.yaml`（片段）：

```yaml
default: auto_permissions
capability_permissions:
  user.ask: allow
  knowledge.read: allow
  workspace.read: auto_permissions
  workspace.write: user_confirm
  workspace.delete: deny
  web.read: auto_permissions
  sandbox.execute: deny
network:
  deny_hosts: [169.254.169.254, localhost, 127.0.0.1, 0.0.0.0]   # SSRF 红线，最高优先级
  allow_hosts: [api.github.com, cursor.com, github.com, anthropic.com, ...]
  methods:
    hosts:
      github.com: { GET: allow, HEAD: allow, POST: user_confirm }
```

网络单 host 判定顺序：命中 `deny_hosts` 直接拒（不随白名单放宽）→ 未在 `allow_hosts` 用 `network.default` → 在 `allow_hosts` 则只看显式声明要管控的 method。

> 权限决策的完整流程图、TDC 四维、项目级→节点级 ceiling 校验属「权限治理与 TDC 约束」专章，本章只展示 policy 作为**旅程一环**如何配置与落盘。

---

### 4.11 Step 7 · 编译与打包（`/sync` → `/build`）

这是资产边界的执行点：**源 → `generated/` → 打包**。

**`/sync [target]`**（`handlers.py:7126`，target ∈ `all|agent|tool <name>|mcp <name>|policy|knowledge`）把源编译成只读装配：

| 生成物 | 来源 | 说明 |
|---|---|---|
| `trismind/generated/agent.yaml` | metadata + 全部源 | 主装配：`system_prompt/knowledge.sources/skills/tools/mcp/tests/policy` 指针 |
| `trismind/generated/effective_policy.yaml` | `policy.yaml` | 网络白名单**真解析**；`capability_permissions` **硬编码四行** ⚠️ |
| `trismind/generated/tools/<name>/tool.yaml` | `tool.py` | code-as-schema 生成 |
| `trismind/generated/mcp/<server>.yaml` | `tools/mcp/<name>/config.yaml` | 只含 `enabled:true` 工具 |
| `trismind/generated/knowledge/index.yaml` | `knowledge/` | 检索源汇总 |

> `/sync all` 额外对 `nodes/<id>`、`workflows/<id>` 做对象装配（生成 `generated/nodes/*.yaml`、`workflows/*.yaml`），并 `_prune_generated_objects` 清理残留（`handlers.py:7155-7160`）。**纯 `/build` 不重生成 node/workflow 装配**——多 Node 项目交付前必须先跑 `/sync`。

**`/build`**（`handlers.py:6995`）四阶段：

```mermaid
flowchart LR
    A["stage 1\nvalidate source files\n(_build_blockers)"] --> B["stage 2\nsync generated configs\n(_sync_generated all)"]
    B --> C["stage 3\ntest discovery\n(只计数不运行)"]
    C --> D["stage 4\npackage\nmanifest.yaml + zip"]
    A -.->|缺 metadata/config/policy/prompt\n或 tool 无 @tool| X["build.failed\n列出 blocker + fix"]
```

产物落 `.trismind/builds/`：`manifest.yaml`（`inputs` 源清单 + `generated` 生成清单 + `tests_discovered` 计数）+ `<project>.zip`（打包源 + generated，排除 `.trismind/builds` 自身）。

`market-research` 实证 `.trismind/builds/manifest.yaml`：

```yaml
version: 1
project: market-research-agent-demo
inputs: [metadata.yaml, trismind/config.yaml, trismind/policy.yaml, prompts/system.md, knowledge/, skills/, tools/, tools/mcp/]
generated:
  - trismind/generated/agent.yaml
  - trismind/generated/effective_policy.yaml
  - trismind/generated/knowledge/index.yaml
  - trismind/generated/tools/market_research_exporter/tool.yaml
  # ... 共 10 个
tests_discovered: 11
```

同目录下确有 `market-research-agent-demo.zip`。

> **与文档/代码不一致（本旅程相关，需校准）**：
> | 现象 | 现状（以代码为准） | 位置 |
> |---|---|---|
> | ⚠️ `effective_policy` 的 `capability_permissions` 未真编译 | `_sync_generated` 无条件硬编码 `workspace.read/write/web.read/ticket.create` 四行，源 policy 里更丰富的 `sandbox.execute:deny` 等丢失 | `handlers.py:7336` |
> | ⚠️ `/build` 不刷 node/workflow 装配 | `required_generated` 只查 `agent/effective_policy/knowledge`；先 `/sync` 再 `/build` | `handlers.py:7014` |
> | ⚠️ MCP `transport:` vs `type:` | 校验器要 `type`，demo 部分 config 只有 `transport` → connect 报 `config_invalid` | `handlers.py:1970` |
> | ⚠️ 检索配置命名 | `agent.yaml` 引 `knowledge/retrieval.yaml`，实际是 `<name>.retrieval.yaml` | — |

---

### 4.12 Step 8 · 自检与测试（`/doctor` `/validate` `/test`）

**`/doctor`**（`handlers.py:1141`）/ **`/validate [target]`**（`handlers.py:1147`）跑项目自检；`/validate --knowledge` 走知识专项校验（查 `knowledge/`、`markdown_sources`、`retrieval_config`、`generated_index`、`.trismind/index/knowledge.sqlite`）。

**`/test`**（`handlers.py:6751`）子命令：`/test`（跑全部）、`/test list`、`/test --failed`、`/test --case <id>`、`/test new [name]`。

- 测试文件 `test/<name>.test.yaml` 只含 `name/prompt/variables`，`prompt` 可含 `{{variables.X}}` 模板，**无 assertions**（断言由 runner + generated contract 解析）。
- 🚧 **当前 `/test` 是 UI 原型**：结果全部 mock（永远 ✓ green、写死 `1.2s`），没有真实执行引擎；`/build` 的 test discovery 也只 `len()` 计数不运行。

`market-research` 实证 11 个用例，覆盖 happy path 与错误路径：

```yaml
# test/basic-ai-coding-assistants.test.yaml
name: basic-ai-coding-assistants
prompt: "Research {{variables.default_market}} and produce a concise market report."
variables:
  default_market: "AI coding assistants"
  default_competitors: [Cursor, GitHub Copilot, Claude Code, Windsurf]
```
```yaml
# test/empty-competitors-should-error.test.yaml  —— 错误路径用例
name: empty-competitors-should-error
prompt: "Research ... with an empty competitor list and stop with an input validation error."
variables:
  default_competitors: []
```

---

### 4.13 Step 9 · 运行调试（`run:<session> ▸` 瀑布流）

**`/run`**（`handlers.py:2583`）进入运行态。参数（缺值触发 picker）：

```text
/run [--plan none|locked|editable] [--session new|<id>] [--workspace <id>|new]
     [--approval auto|confirm|all] [--capability basic|advanced|auto] ["prompt"]
```

> **已移除的 run 子命令**（敲了报 `run.command.removed`）：`/run plan-*`、`/run step`、`/run from`——被 Plan 页 / Plan debug actions 取代。run 内再敲 `/run` 被拒「already in Run scope; type the prompt directly」。

进入 run 后，作用域收窄到 `RUN_COMMANDS = {help, mode, artifacts, diff, exit, switch, inspect}`——只有这 6 个命令需带 `/`，**其余纯文本作为追加 prompt**（`append_run_prompt`）。

两种运行心智复用同一套瀑布流渲染（`app.py:913-915`）：

- **auto 自动协作**：主 Agent 生成纯文字 Plan（需求收集 → 计划 → 确认 → 执行），经审批门后编排 step→node→op。
- **workflow 专项处理**：执行固定 node 链，`Shift+Tab` 或 `/switch` 在安全边界切换（保留 session）。

`market-research` 实证走查（auto 富流程，`_run_alive_demo`，`handlers.py:5713`）：demo 里一句 `plan_control=none` 的普通 prompt 默认就进富运行态（`handlers.py:4392` 兜底路由，「调研」是显式触发之一）。生成 6 步 TODO 型 Plan（`_make_alive_plan`，`handlers.py:5816`）：

```text
1 think     拆解需求 → 竞品定价/定位/差异三维
2 retrieve  知识库 industry-overview  (top_k=6)
3 parallel  并行调研 Cursor / Copilot / Claude Code  ×3 子代理
4 approval  联网访问竞品官网  user_confirm     ← 真实暂停等 /approve
5 write     reports/*.md · data/pricing.csv · evidence/*.jsonl  3 产物
6 validate  TDC 事实一致性 + 无红线泄露  citations
```

审批门（step 4）会**真实暂停**运行态（`run_state=waiting_approval`），等用户 allow/deny。运行流的完整状态机、并行子代理、workflow node 级调试（F9/F10/F5/Shift+F5）属「运行态与交互契约」专章，本章只呈现它作为旅程一环产出 `.trismind/runs/<id>/`、`workspace/output/` 产物与可恢复 Session。

`market-research` 的运行产物实证（`workspace/output/`）：`reports/ai-coding-assistants.md`、`data/pricing.csv`、`evidence/sources.jsonl`——对应 Plan step 5。

```mermaid
stateDiagram-v2
    [*] --> waiting_prompt: /run 进入
    waiting_prompt --> plan_review: auto 生成 Plan
    plan_review --> executing: Accept
    plan_review --> waiting_prompt: 对话修改
    executing --> waiting_approval: 命中受控工具(联网)
    waiting_approval --> executing: allow
    waiting_approval --> executing: deny→降级本地兜底(⚠)
    executing --> done: final
    done --> waiting_prompt: 可继续追加 prompt
    done --> [*]: /exit
```

---

### 4.14 Step 10 · 提交与迭代（`/submit` → `/review`）

**`/submit`**（`handlers.py:7702`，需 `login` + `online`）参数 `--bump patch|minor|major` / `--version <semver>` / `--note <text>`。

- 预检项（`preflight`）：`doctor / schema / secrets(无明文泄露) / effective_policy / registry / tdc / tests`。有 blocker（如 HTTP 工具 `allowed_hosts` 为空、缺 `rate_limit`）则阻断并给 fix。
- 通过后 bump 版本、记 `submission`、置 `review_status=pending_review`。
- 🚧 上传为模拟（进度条 100% + `SUBMITTED · v<x>` flash），本地只产 **submission bundle**；正式 build/sign/scan/publish 由平台 pipeline 承担（DevKit 本地边界止于此）。

**`/review`**（`handlers.py:7820`）看审核状态；按反馈回改源 → `/submit --bump patch` 迭代。

迭代闭环时序：

```mermaid
sequenceDiagram
    participant Dev as 开发者
    participant DK as DevKit(本地)
    participant SaaS as 开发者中心
    participant PL as 平台 pipeline
    Dev->>DK: /submit --bump patch
    DK->>DK: 预检(doctor/secrets/tdc/tests)
    DK->>SaaS: 上传 submission bundle
    SaaS->>PL: rebuild / scan / review
    PL-->>SaaS: 审核结果
    Dev->>DK: /review 查状态
    Note over Dev,DK: 需改 → 回改源 → /submit --bump patch
    PL->>PL: sign / publish → 正式 Agent Asset
```

---

### 4.15 边界与错误路径（旅程视角）

happy path 之外，旅程每一步的典型失败与兜底：

| 步骤 | 失败场景 | DevKit 行为 |
|---|---|---|
| `/new` 带参 | `/new market-research` | `new.arg.unexpected`：向导内填名，不接受参数 |
| `/build` | 缺 `metadata/config/policy/prompt`，或 `tool.py` 无 `@tool` | 列 blocker + `fix`，阻断打包（`_build_blockers`） |
| `/sync` | node/workflow 源校验失败 | `sync.blocked`，指明先 validate/edit 再 retry |
| `/tool mcp connect` | `config.yaml` 缺 `type`/`tools:` | `mcp.connect.config_invalid`，引导编辑重连 |
| `/tool mcp perm/test/...` | 敲已移除命令 | `mcp.command.removed` → 走 `connect` + 改配置 `/sync mcp` |
| run 审批 | 联网被 deny | 工具降级为 ⚠ warn，本地知识兜底（不崩线程） |
| `/submit` | 未登录/离线 | `needs login` / `NETWORK_OFFLINE` |
| `/submit` | HTTP 工具 `allowed_hosts` 空 | preflight blocker，须 `/edit` 修复再重试 |

> 状态持久化到 `~/.devkit_v04_state.json`（`state.py:9`）；`run_state`/`pending_*` 等瞬态字段重启清空回 `idle`（`state.py:117`），持久字段（projects/sessions/资源/version）恢复——崩溃/重启不丢已配置的源与项目。

---

### 4.16 本章命令-作用域速查

| 命令 | 作用域 | 产物/效果 | 实现 |
|---|---|---|---|
| `login` / `logout` | devkit | 登录态 | `app.py:136` |
| `/new` | devkit | 源目录骨架 | `handlers.py:505` |
| `/open <name\|path>` | devkit | 进 project | `handlers.py:1026` |
| `/init` | project | 补目录（修复向导） | `handlers.py:1327` |
| `/prompt system` | project→Prompt | `prompts/system.md` | — |
| `/knowledge add\|edit` | project→Knowledge | `knowledge/**` | `handlers.py:8482` |
| `/skill new` | project→Skill | `skills/<n>/SKILL.md` | `handlers.py:7922` |
| `/tool new` | project→Tool | `tools/<n>/tool.py+yaml` | `handlers.py:8057` |
| `/tool mcp add\|discover\|connect` | project→MCP | `tools/mcp/<n>/config.yaml` | `handlers.py:9096` |
| `/policy edit` | project→Policy | `trismind/policy.yaml` | `handlers.py:2055` |
| `/sync [target]` | project | `trismind/generated/**` | `handlers.py:7126` |
| `/build` | project | `.trismind/builds/{manifest.yaml,zip}` | `handlers.py:6995` |
| `/doctor` `/validate` | project | 校验报告 | `handlers.py:1141` |
| `/test [--case\|--failed\|new]` | project | mock 结果 | `handlers.py:6751` |
| `/run ["prompt"]` | project→run | Session + `workspace/output/` + `.trismind/runs/` | `handlers.py:2583` |
| `/submit --bump patch` | project | submission（需 login+online） | `handlers.py:7702` |
| `/review` | project | `review_status` | `handlers.py:7820` |

> 交付纪律：运行版 = MAIN，本章一切行为均以 `原型/devkit/` MAIN 运行树 + `market-research-agent-demo` demo 为事实源；改动只有落到 MAIN 才算交付。