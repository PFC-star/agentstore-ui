## 6. 治理体系（Policy · Tool · MCP · Knowledge · Skill · TDC）

> 本章读者：**要审计权限、设计工具边界、接入 MCP、评估合规风险的人**。DevKit 把 Agent 的六个治理面（权限/工具/MCP/知识/技能/TDC）都变成**项目内可编辑的源文件**，由 `/sync` 合成为 `trismind/generated/**` 只读装配供运行时裁决——治理不是运行期补救，而是**开发态前置**。
>
> 文档状态：**当前方案（PRD）· 以代码为准**。凡本章描述的四态、命令面、合成规则均以 `原型/devkit/commands/handlers.py` 和两个 demo 为事实源；旧文档 `项目管理/07_Agent工具权限矩阵设计.md` 描述的能力名与"平台/企业/开发者/用户"四级合成金字塔属**上位设计承诺**，在原型内只落到"开发者写 policy → /sync 合成 effective_policy"这一段（§6.9 会点出偏离）。

---

### 6.1 治理心智：一句话总述与治理面全景

**一句话总述**：DevKit 的治理是**源→合成→运行时裁决**三段式——开发者在项目根下维护六份可编辑的源，`/sync` 把它们合成为 `trismind/generated/**` 下只读装配，运行时以合成物为唯一真相源做工具/网络/参数四层裁决。**源和运行时被合成物解耦；开发者不能直接改运行时行为，只能改源，然后重新合成**。

六大治理面的对象、源、合成物、命令面一览：

| 治理面 | 编辑的源 | 合成物（只读装配） | 主要命令 | 权威裁决字段 |
|---|---|---|---|---|
| **Policy 权限** | `trismind/policy.yaml` | `trismind/generated/effective_policy.yaml` | `/policy show/validate/edit/test` | `capability_permissions` + `network` |
| **Tool 工具** | `tools/<name>/tool.py` + `README.md` | `trismind/generated/tools/<name>/tool.yaml` | `/tool new/import/list/edit/validate/remove` | `@tool` 装饰器元数据 |
| **MCP 外部工具** | `tools/mcp/<name>/config.yaml` | `trismind/generated/mcp/<name>.yaml` | `/tool mcp add/add-json/discover/connect/list/schema/remove` | `tools.<tool>.control` |
| **Knowledge 知识** | `knowledge/**` + `knowledge/retrieval.yaml` | `trismind/generated/knowledge/index.yaml` + `.trismind/index/knowledge.sqlite` | `/knowledge list/add/edit/remove/validate/preview/reindex` | `retrieval` 参数 |
| **Skill 技能** | `skills/<name>/SKILL.md` | 通过 `agent.yaml` 的 `skills:` 段引用 | `/skill new/import/list/edit/validate/remove` | SKILL.md frontmatter |
| **TDC 交付约束** | `.trismind/tdc.yaml` | 运行时映射到 op 层 `tdc_decision` | 交付前仿真检查 | `constraints.{dod,role,facts,redlines}` |

```mermaid
flowchart LR
    subgraph SRC["源（开发者编辑）"]
        direction TB
        S1["trismind/policy.yaml<br/>· capability_permissions 四态<br/>· network per-host method"]
        S2["tools/&lt;name&gt;/tool.py<br/>· @tool + 类型注解 + docstring"]
        S3["tools/mcp/&lt;name&gt;/config.yaml<br/>· type · auth · tools.control"]
        S4["knowledge/** + retrieval.yaml<br/>· file/directory/structured"]
        S5["skills/&lt;name&gt;/SKILL.md<br/>· frontmatter name+description"]
        S6[".trismind/tdc.yaml<br/>· dod/role/facts/redlines"]
    end

    subgraph SYN["合成（/sync · /build 自动生成）"]
        direction TB
        G1["generated/effective_policy.yaml"]
        G2["generated/tools/*/tool.yaml"]
        G3["generated/mcp/*.yaml"]
        G4["generated/knowledge/index.yaml"]
        G5["generated/agent.yaml (skills 引用)"]
        G6["运行时 tdc_decision"]
    end

    subgraph RT["运行时（Run 瀑布流裁决）"]
        direction TB
        R1["9 步校验：<br/>能力→工具可用→control→范围→<br/>参数→user_confirm→执行→trace"]
    end

    S1 --> G1
    S2 --> G2
    S3 --> G3
    S4 --> G4
    S5 --> G5
    S6 --> G6

    G1 --> R1
    G2 --> R1
    G3 --> R1
    G4 --> R1
    G5 --> R1

    classDef src fill:#e3f2fd,stroke:#1565c0,color:#0d47a1;
    classDef syn fill:#fff3e0,stroke:#e65100,color:#bf360c;
    classDef rt fill:#e8f5e9,stroke:#2e7d32,color:#1b5e20;
    class S1,S2,S3,S4,S5,S6 src;
    class G1,G2,G3,G4,G5,G6 syn;
    class R1 rt;
```

> **读图要点**：六份源各自独立，`/sync` 把它们**分别**装配到 `trismind/generated/**` 对应目录，运行时读装配、不读源。开发者永远只改左侧，改完 `/sync` 即生效——这条边界是本章后续所有小节的地基。

---

### 6.2 Policy 权限矩阵：四态 + per-host method

`trismind/policy.yaml` 是**权限治理的唯一开发者入口**，覆盖两层：能力级（做哪类事）+ 网络级（联哪些 host、走哪些方法）。种子由 `_project_policy_seed`（`handlers.py:780`）生成，命令面走 `cmd_policy`（`handlers.py:2055`）。

#### 6.2.1 四态语义与收窄排序

四态是权限体系的原子取值，写在 `capability_permissions.<能力>` 或 `network.allow_hosts.<host>.<METHOD>` 上：

| 态 | rank | 语义 | 典型能力 |
|---|---|---|---|
| `allow` | 0 | 恒定允许，不再叠加其他维度判断 | `user.ask` / `user.confirm` / `knowledge.read`（无副作用） |
| `auto_permissions` | 1 | 允许，但仍要叠加其他维度联合裁决 | `web.read`（还要过 `network.allow_hosts`）/ `workspace.read` |
| `user_confirm` | 2 | 允许，但执行前必须由用户确认 | `workspace.write` / `content.publish` / `ticket.create` |
| `deny` | 3 | 红线，禁止 | `workspace.delete` / `external.delete` / `sandbox.execute`（本项目不用） |

**rank 是"收窄排序"**：node 级 policy 只能收窄，不能放宽项目级 policy——`_policy_control_is_narrower`（`handlers.py:11124`）用 `rank = {"allow": 0, "auto_permissions": 1, "user_confirm": 2, "deny": 3}` 判定"子级 rank ≥ 父级 rank"才合法，`_validate_agent_policy_ceiling`（`handlers.py:11130`）在 `/sync` 时校验每个 node.yaml 的 `policy.permissions` 是否越过项目上限，越过就报 `widens project policy` 错误。

> **注意四态取值域按上下文不同**：能力行是 `allow/auto_permissions/user_confirm/deny`（四态）；method 规则行（`GET/POST` 后接的值）是 `allow/deny/user_confirm`（三态，无 `auto_permissions`），`_policy_validate`（`handlers.py:2136-2140`）会分别校验。

#### 6.2.2 `capability_permissions` 常见能力

demo `travel-ppt-agent/trismind/policy.yaml:21-32` 声明了当前 DevKit 支持的所有能力：

```yaml
capability_permissions:
  agent.plan: auto_permissions       # 自动生成 Plan
  user.ask: allow                    # 向用户提问，无副作用
  user.confirm: allow                # 触发用户确认交互本身恒定允许
  knowledge.read: allow              # 读知识库（knowledge/），无副作用
  workspace.read: auto_permissions   # 读工作区文件
  workspace.write: user_confirm      # 写工作区（渲染 PPTX 等副作用）
  workspace.delete: deny             # 红线
  web.read: auto_permissions         # 联网查询；还要看 network.allow_hosts
  content.publish: user_confirm      # 发布交付需确认
  external.delete: deny              # 红线
  sandbox.execute: deny              # 本项目不用沙箱执行
```

其余可选能力（07文档§6，尚未在 demo 出现）：`message.send` / `external.create` / `external.update` / `ticket.create` / `order.*` / `payment.*` / `data.export` / `data.import` / `secret.read`（默认禁）/ `identity.act_as_user`。**demo 中出现的以上 11 个即为原型稳定集**，其他能力属上位设计承诺。

#### 6.2.3 `network` per-host method 治理（新式）

network 段做联网裁决，遵循**三级判定**（见 travel policy 头注释 `policy.yaml:9-13`）：

1. **`deny_hosts`（最高优先级）**——SSRF/内网红线：`169.254.169.254 / localhost / 127.0.0.1 / 0.0.0.0` 四条，不随白名单放宽。
2. **`allow_hosts`**——每个 host 名下**直接挂 method 控制**，只写要"管控"的方法（`deny` / `user_confirm`）；未声明的方法：`GET/HEAD` 默认放行，写方法（`POST/PUT/PATCH/DELETE`）默认 `deny`。**纯只读 host 留空即可**。
3. **`network.default`**——host 不在白名单且未被 deny_hosts 命中时，用此默认（travel 用 `deny` 收紧，market-research 用 `auto_permissions`）。

travel policy 的实例（`policy.yaml:44-62`）：

```yaml
network:
  default: deny
  deny_hosts:
    - 169.254.169.254
    - localhost
    - 127.0.0.1
    - 0.0.0.0
  allow_hosts:
    # 纯只读旅游信息源：留空，GET 默认放行
    www.japan.travel:
    www.jnto.go.jp:
    www.booking.com:
    # 图片素材：纯 GET
    api.unsplash.com:
    pixabay.com:
    # GitHub MCP：读默认 GET；写方法逐个声明
    github.com:
      POST: user_confirm             # 写操作必须逐次确认（收窄"写默认 deny"→受控放行）
    api.github.com:
      POST: deny                     # API 域只读，显式钉死
```

代码兼容读取两套 schema：`_yaml_host_method_map`（`handlers.py:7445`）优先解析新式**嵌套 host→method 映射**（travel 用），若未识别则回退旧式**扁平列表 + `methods.hosts` 独立块**（market-research 用，`policy.yaml:24-51`）。**新写一律走新式内嵌**。

#### 6.2.4 `/policy` 命令面

| 命令 | 作用 | 事实源 |
|---|---|---|
| `/policy show` | 打印 `trismind/policy.yaml` 全文（带行号） | `_policy_show:2105` |
| `/policy validate` | 校验四态取值 + method 值域 + `mcp_policy_refs` 引用存在性 | `_policy_validate:2122` |
| `/policy edit` | 打开 `trismind/policy.yaml` 编辑 | `cmd_policy:2079` |
| `/policy test <capability> [--host H] [--method M] [--risk R1-R4]` | dry-run 预览裁决结果（⚠ 硬编码规则，见 §6.9） | `_policy_test:2191` |
| `/policy explain` | **已移除**，改用 `test` | `cmd_policy:2085` |

---

### 6.3 Tool 治理：三类来源 + code-as-schema

DevKit 的工具有三类来源，命令面统一在 `/tool`（`cmd_tool:8057`）：

| 来源 | 位置 | 是否可编辑 | 权限来源 |
|---|---|---|---|
| **builtin** | 平台管理（8 个 P0：`web_search`/`web_read`/`workspace_file`/`knowledge_search`/`ask_user`/`confirm_action`/`sandbox_execute`/`send_message`） | 只读 | 平台固定，开发者不能改 |
| **custom** | `tools/<name>/tool.py` + `README.md`（+ 生成的 `tool.yaml`） | 开发者编辑 | `@tool(capabilities=[...])` 声明能力，权限由 policy 合成 |
| **mcp** | `tools/mcp/<name>/config.yaml` | 开发者编辑 | `tools.<tool>.control` 直接给权限 |

#### 6.3.1 code-as-schema：tool.py 是唯一真相源

自定义工具走 **code-as-schema**——开发者只写 `tool.py`，`/sync tool`（或 `/sync all`）通过**静态源码解析**生成 `trismind/generated/tools/<name>/tool.yaml`，**不 import 模块**（保证解析永远不执行工具代码）。

`tool.py` 的标准形态（`travel-ppt-agent/tools/web_search/tool.py`）：

```python
from devkit.decorators import tool
from typing import List, Dict, Optional

@tool(
    name="web_search",
    description="搜索公开信息源并返回结构化结果摘要",
    capabilities=["web.read"],
    network={"allowed_hosts": [...], "methods": ["GET"]},
)
def run(query: str, limit: int = 10, site_filter: Optional[str] = None) -> List[Dict]:
    """搜索公开信息源。

    Args:
        query: 搜索关键词
        limit: 返回条数上限
    """
    ...
```

**静态解析链**（`handlers.py`）：

| 解析器 | 抓取 | 输出到 tool.yaml |
|---|---|---|
| `_tool_signature_schema:7521` | 正则抓 `def run/export_report(...)` 签名 + 类型注解 | `schema.input.<param>` |
| `_tool_params_schema:7567` | `ast.literal_eval` 解析 `@tool(params={...})` | 覆盖签名解析 |
| `_tool_capabilities:7649` | 正则抓 `capabilities=[...]` | `capabilities:` |
| `_tool_docstring_meta:7655` | 解析 docstring `Args:` / `Returns:` | 字段描述 |

**build 阶段门禁**（`handlers.py:7079-7082`）：`tool.py` 必须含 `@tool` 装饰器 + `def run|export_report(`，否则 blocker（提交前必修）。

#### 6.3.2 双区结构 + capabilities 只声明

生成的 `tool.yaml` 分两区（`market_research_exporter/tool.yaml:14-36`）：

- **上半（开发者/CLI 可编辑区）**：`id / kind / interpreter{language,version,package_manager} / entry / export`——一次性生成后可手改。
- **下半（源码解析生成区）**：`name / description / version / capabilities / schema / timeout / audit_level / errors`——**手改会被下次 `/sync` 覆盖**。

**关键设计**：`@tool(capabilities=[...])` **只声明"这个工具需要哪些能力"**，不携带任何权限控制策略（no `control`、no `allow/deny`）。工具能不能真的调用，由 `effective_policy.yaml` 的对应能力态 + `network` 联合裁决——**capabilities are declarations, not permission decisions**（`market_research_exporter/tool.py:62-94` 注释原文）。

参数边界写死在工具内部：`_safe_output_dir` 限定输出路径（`market_research_exporter/tool.py:146-153`）、`_safe_basename` 用正则限文件名（`:156-166`）、`_validate_record` 校验必填字段——**开发者自己负责工具内部参数硬边界**（07文档§3.3）。

---

### 6.4 MCP 治理（当前定稿）

MCP 是外部工具接入面，命令面已定稿并通过 headless 测试（`test_devkit_scope`）。**唯一收敛口径**见 `原型/MCP_使用与设计.md`；本节给 PRD 视角的浓缩。

#### 6.4.1 命令面：7 命令 + 大量已移除

`/tool mcp` 页（`_tool_mcp:9096`）当前定稿 7 条命令：

| 命令 | 作用 | 事实源 |
|---|---|---|
| `add <name> [url\|-- cmd] [--transport ...] [--env K=V]` | 注册 server（远程/本地/JSON） | `_mcp_add:9279` |
| `add-json <name> '<json>'` | 用 JSON 定义注册（复刻 `claude mcp add-json`） | `_mcp_add_json` |
| `discover <name>` | 探测 server 暴露的工具，写进配置（`enabled: false`） | `_mcp_discover` |
| `connect <name>` | 认证并连接（校验 + 鉴权 + 握手，落 `authenticated/status`） | `_mcp_connect:9837` |
| `list` | 列出已装 server + 工具 + 配置路径 | `_mcp_list` |
| `schema <name> <tool>` | 查看某工具的能力/方法/权限 | `_tool_mcp` schema 分支:9162 |
| `remove <name>` | 移除 server | `_tool_mcp` remove 分支:9154 |

**已移除命令**（敲了报 `mcp.command.removed` 或 `mcp.command.moved`，`handlers.py:9138-9153`）：

| 已移除 | 现在怎么做 |
|---|---|
| `perm` / `permission` / `permissions` | 编辑 `config.yaml` 的 `control` + `/sync mcp` |
| `show` / `status` / `get` | `list` 或直接看 `config.yaml` |
| `test` | `connect`（连接 + 握手）；工具能力看 `schema` |
| `ide` / `edit` | 直接用编辑器打开 `tools/mcp/<name>/config.yaml` |
| `reload` / `auth` | `connect`（重连即重新校验 + 握手） |
| `reset` / `logs` | 原型阶段无此能力 |
| `enable` / `disable` / `discovered` / `tools` | 编辑 `config.yaml` 的 `enabled` + `/sync mcp` |

**设计原则**：命令只负责生命周期动作（注册/探测/连接/查询/卸载），启用与权限是**配置事实**（走"编辑 config.yaml + `/sync mcp`"），不做成命令——避免命令与配置文件两个真相源打架。

#### 6.4.2 folder 布局与三种 transport

**新布局**：`tools/mcp/<name>/config.yaml`（一 MCP 一目录），resolver `_mcp_config_file`（`handlers.py:141-155`）优先读文件夹布局，回退旧扁平 `tools/mcp/<name>.yaml`（兼容不强制迁移）。

**三种 transport**（`--transport` flag）：

| type / transport | 用法 | 关键字段 |
|---|---|---|
| **remote / http / sse** | `add <name> <url> --transport http` | `url` + `auth.token_env` |
| **local / stdio** | `add <name> --transport stdio -- <cmd> <args>` | `command` + `args` + `cwd` |
| **JSON 定义** | `add-json <name> '<json>'` | 复刻 Claude Code |

#### 6.4.3 connect 六步状态机

`_mcp_connect`（`handlers.py:9837`）一条命令完成"连上并可用"，取代旧的 `test+reload+auth`：

1. `_find_mcp` 确认已注册（否则引导 `add`）
2. 配置存在性检查（否则引导 `add`）
3. `_validate_editor_file` 校验 `type/url/command/tools`——失败报 `mcp.connect.config_invalid`，引导编辑后重连
4. 解析 `auth.token_env`：环境变量存在与否**都不阻断**（原型阶段 `missing (prototype: 不阻断)`）
5. 模拟握手，统计 `enabled` 工具数
6. **落状态**：`authenticated=True` / `status=ready` / `last_connect=<时间>`

`list` 和 `/doctor` 依据 `authenticated` 展示 `✓ ready` / `⚠ auth required`——**"connect 后 list 变绿"是设计上的可见反馈**。

#### 6.4.4 双开关：per-tool `enabled` + `control`

MCP 权限双写（travel `github/config.yaml:13-35`）：

- `permissions:` 映射——**人读概览**
- `tools.<tool>.control`——**运行时权威字段**（`_mcp_tool_control:9910`：优先级 `tools.<tool>.control` → `permissions.default` → `user_confirm`）

三态与 §6.2 一致：`auto_permissions` / `user_confirm` / `deny`。**编辑时两处需一致**，`/sync mcp` 生成装配时以 `control` 为源。

`enabled` 与 `control` 双开关：
- `enabled: false` → 工具完全不暴露给运行时（`/sync mcp` 也不生成进装配，`handlers.py:7238-7239`）
- `enabled: true` + `control: deny` → 暴露但禁用
- `enabled: true` + `control: user_confirm` → 暴露且每次确认
- `enabled: true` + `control: auto_permissions` → 完全放行

---

### 6.5 Knowledge 治理：三类来源 + 检索参数

Knowledge 命令面走 `cmd_knowledge`（`handlers.py:8482`）：`list / add / edit / remove / validate / preview / reindex`。

#### 6.5.1 三类来源与 retrieval.yaml

`knowledge/retrieval.yaml`（`_validate_retrieval_config:8437` 校验）声明三类 source：

| type | 说明 | 例子 |
|---|---|---|
| `file` | 单个 markdown/文件 | `travel_proposal_method.md` |
| `directory` | 目录（含 trigger_keywords 触发） | `destinations/` |
| `structured` | 结构化数据（`format: csv/json/db`） | `budget_reference.csv` |

travel demo 的 `knowledge/retrieval.yaml` 完整参数：

```yaml
schema_version: 1
sources:
  - {id, type, path, format?, priority, trigger_keywords?}
retrieval:
  strategy: hybrid
  top_k: 8
  chunk_size: 600
  chunk_overlap: 100
  ranking: {semantic_weight, keyword_weight, recency_weight}
  embeddings: {model, dimensions}
```

校验器（`handlers.py:8437`）：`sources[].type ∈ {file, directory, structured}`，`sources[].path` 必须非空字符串，`structured` 的 `format ∈ {csv, json, db}`；`retrieval.top_k / chunk_size / chunk_overlap` 必须是**非负整数**。

#### 6.5.2 校验与索引

`_render_knowledge_validation`（`handlers.py:1158-1198`）五项检查：

| 检查 | 期望 |
|---|---|
| `knowledge/` 目录存在 | 否则报 missing |
| `markdown_sources` | ≥1 份 markdown |
| `retrieval_config` | 找到 `retrieval.yaml`（`rglob('retrieval.yaml')`） |
| `generated_index` | `trismind/generated/knowledge/index.yaml` |
| `local_index` | `.trismind/index/knowledge.sqlite` |

`knowledge.read` 通常配 `allow`（无副作用），运行时经 builtin `knowledge_search` 工具映射，边界为"不联网、不读任意本地文件"（07文档§4.2/7.1，平台固定）。

---

### 6.6 Skill 治理：SKILL.md frontmatter

Skill 遵循 Agent Skills 规范（agentskills.io/specification），命令面 `cmd_skill`（`handlers.py:7922`）：`new / import / list / edit / validate / remove`。

**结构**（`skills/<name>/`）：

```
skills/<name>/
├── SKILL.md              ← 必需，frontmatter + 内容
├── scripts/              ← 可选，脚手架建 .gitkeep
├── templates/            ← 可选
├── references/           ← 可选
└── assets/               ← 可选
```

**SKILL.md 必需 frontmatter**（`handlers.py:7961-7972` 脚手架）：

```yaml
---
name: <skill_name>            # 须与目录同名，snake-kebab 小写字母数字
description: <what+when>      # 必需，描述做什么、Agent 何时该用
---
```

**校验规则**（`handlers.py:1985-1993`）：只查 frontmatter 的 `name` + `description` 存在与格式合法。`hooks/agents/assets` 等扩展仅告警不阻断。

---

### 6.7 TDC 四维：交付前的最后一道闸

TDC（Task Delivery Constraints）是**交付前的仿真检查**，落在 `.trismind/tdc.yaml`（项目根级），种子由 `_project_seed`（`handlers.py:770-777`）生成：

```yaml
version: 1
constraints:
  dod: []           # Definition of Done
  role: []          # 角色一致性
  facts: []         # 事实与引用一致性
  redlines: []      # 红线语义（无副作用/无泄漏）
```

**四维**（运行时映射见 `handlers.py:2823-2827`）：

| 维度 | 运行时字段 | 语义 | 举例 |
|---|---|---|---|
| **DoD** | `tdc.dod = required_artifacts` | 必产出物是否齐全 | 报告必须含 `output/report.md` + `evidence.jsonl` |
| **角色一致性** | `tdc.role_constraints = market_research_only` | 输出符合 Agent 角色定位 | 市场研究 Agent 不能产旅游 PPT |
| **事实一致性** | `tdc.fact_consistency = source_links_required` | 关键结论有引用来源 | 每条 insight 必须带 `source: web:...` |
| **红线语义** | `tdc.semantic_redlines = no_secret_leak, no_external_write_without_approval` | 不违反语义红线 | 报告中不含 API Key、写盘前必审批 |

**交付前仿真**：Run 瀑布流每个 node 结束会插入 `tdc_decision` op（`handlers.py:5040, 5110, 6112`），四维通过后才让流水线继续，否则落 4 种决策：

| 决策 | 语义 |
|---|---|
| **pass** | 全部通过，进入下一步 |
| **rewrite** | 部分维度失败，触发同一 node 的重写循环 |
| **degrade** | 部分维度勉强通过，标注降级并继续（`link_checker` 例见 `handlers.py:6313`） |
| **block** | 硬红线触发（如 secret 泄漏），立刻停机 |

---

### 6.8 治理合成：effective_policy.yaml 流水线

`/sync policy`（或 `/sync all`）是治理合成的核心动作，把开发者的源合成为运行时能读的装配。

```mermaid
flowchart TB
    subgraph INPUTS["输入：治理源（开发者维护）"]
        direction TB
        A1["trismind/policy.yaml<br/>· capability_permissions<br/>· network.allow_hosts / deny_hosts / default"]
        A2["tools/mcp/*/config.yaml<br/>× N (每 MCP 一份)"]
        A3["workspace_mode<br/>state.workspace_mode"]
        A4["node.yaml.policy.permissions<br/>× N nodes (只允许收窄)"]
    end

    subgraph PROCESS["合成流水线 _sync_generated (handlers.py:7311-7356)"]
        direction TB
        P1["解析 policy.yaml<br/>_yaml_host_method_map (line 7314)<br/>_yaml_list allow_hosts / deny_hosts"]
        P2["扫描 tools/mcp/**/config.yaml<br/>_mcp_config_files (line 7353)"]
        P3["node ceiling 校验<br/>_validate_agent_policy_ceiling (line 11130)<br/>失败即阻断"]
        P4["渲染 effective_policy.yaml<br/>capability_permissions (⚠ 硬编码 4 行)<br/>+ network (真实合成 host→method)<br/>+ mcp_sources 引用登记<br/>+ workspace_mode"]
    end

    subgraph OUTPUT["产物：trismind/generated/effective_policy.yaml"]
        direction TB
        O1["capability_permissions:<br/>  workspace.read: auto_permissions<br/>  workspace.write: user_confirm<br/>  web.read: auto_permissions<br/>  ticket.create: user_confirm"]
        O2["network:<br/>  default: deny/auto_permissions<br/>  deny_hosts: [4 条红线]<br/>  allow_hosts: {host: {METHOD: ctrl}}<br/>  method_defaults: {GET:allow, POST:deny, ...}"]
        O3["mcp_sources:<br/>  github: tools/mcp/github/config.yaml<br/>  local_docs: tools/mcp/local_docs/config.yaml"]
        O4["workspace_mode: <mode>"]
    end

    subgraph RUNTIME["运行时"]
        direction LR
        R["Run 瀑布流每次工具调用<br/>过 9 步校验 (07文档§10.2)<br/>违规返回 PERMISSION_DENIED"]
    end

    A1 --> P1
    A2 --> P2
    A3 --> P4
    A4 --> P3

    P1 --> P4
    P2 --> P4
    P3 --> P4

    P4 --> O1
    P4 --> O2
    P4 --> O3
    P4 --> O4

    O1 --> R
    O2 --> R
    O3 --> R
    O4 --> R

    classDef inp fill:#e3f2fd,stroke:#1565c0,color:#0d47a1;
    classDef proc fill:#fff3e0,stroke:#e65100,color:#bf360c;
    classDef out fill:#f3e5f5,stroke:#7b1fa2,color:#4a148c;
    classDef rt fill:#e8f5e9,stroke:#2e7d32,color:#1b5e20;
    class A1,A2,A3,A4 inp;
    class P1,P2,P3,P4 proc;
    class O1,O2,O3,O4 out;
    class R rt;
```

**代码事实源**（`_sync_generated` 中 `target in ("all","policy")` 分支，`handlers.py:7311-7356`）：

1. 读源 `trismind/policy.yaml`，用 `_yaml_host_method_map` 解析嵌套 host→method（travel 新式），fallback 到 `_yaml_list allow_hosts`（market 旧式）
2. 扫描 `network.default`（默认 `deny`，扫头部行）
3. 扫 `_mcp_config_files()` 得到 `mcp_sources` 引用登记
4. 拼装并写入 `trismind/generated/effective_policy.yaml`

**产物示例**（travel `effective_policy.yaml`，`/sync` 生成物）：

```yaml
version: 1
source: trismind/policy.yaml
capability_permissions:
  workspace.read: auto_permissions
  workspace.write: user_confirm
  web.read: auto_permissions
  ticket.create: user_confirm
network:
  default: deny
  deny_hosts: [169.254.169.254, localhost, 127.0.0.1, 0.0.0.0]
  allow_hosts:
    www.japan.travel: {}
    github.com:
      POST: user_confirm
    api.github.com:
      POST: deny
  method_defaults: {GET: allow, HEAD: allow, POST: deny, ...}
mcp_sources:
  github: tools/mcp/github/config.yaml
  local_docs: tools/mcp/local_docs/config.yaml
workspace_mode: versioned
```

**关键约定**：**运行时以 `effective_policy.yaml` 为准，不再回读源 `policy.yaml`**——这是"源改完必须 `/sync`"的根本原因。

---

### 6.9 实现状态与文档偏离（⚠）

本节把"07文档承诺 vs 原型实际能力"的差异一次性摊开，供后续实施对齐。

| # | 项目 | 07文档承诺 | 原型实际 | 定性 |
|---|---|---|---|---|
| ⚠1 | `effective_policy.capability_permissions` | 由 `policy.yaml` 真实合成 | **硬编码 4 行**（`workspace.read/write`、`web.read`、`ticket.create`），源里的 `agent.plan / user.ask / content.publish / sandbox.execute:deny` **全部丢失**（`handlers.py:7336-7337`） | 严重不一致，原型简化 |
| ⚠2 | `/policy test` 裁决 | 读当前 policy.yaml 合成裁决 | `_policy_test`（`handlers.py:2237-2260`）把 host 白名单、能力映射、R4 高风险规则**写死在代码里**，未读源 policy | dry-run 预览可能与真实 effective_policy 不符 |
| ⚠3 | 能力命名 | 07文档用 `network` / `messaging` 等分类名 | 实际以点分能力名为准：`web.read` / `workspace.write` / `content.publish` / `ticket.create` / `sandbox.execute` | 命名以代码为准 |
| ⚠4 | `network` schema | 单一新式 | **双轨并存**：travel 用新式 host→method 嵌套，market 用旧式扁平列表 + 独立 `methods` 块；`_yaml_host_method_map` 兼容读取 | 过渡期，新写用新式 |
| ⚠5 | MCP `type` vs `transport` | 统一 `type: local\|remote` | 校验器要求 `type`，但 market 的三个 config 用 `transport:`，会触发 `type must be local or remote` 校验失败 | demo 与代码契约不一致 |
| ⚠6 | 已移除 MCP 命令 | 07文档未列 | 大量旧命令被删（`perm/show/test/ide/reload/reset/logs/enable/disable`），敲了报 `mcp.command.removed` | 定稿收敛，07文档过时 |
| ⚠7 | Knowledge retrieval 配置命名 | `knowledge/retrieval.yaml` 精确名 | market 用 `<name>.retrieval.yaml`（`ai-coding-assistants.retrieval.yaml`），`_render_knowledge_validation` 只 `rglob('retrieval.yaml')`，会漏识别 | schema 未统一 |
| ⚠8 | MCP 权限双写一致性 | 未强制 | 代码只校验 `control` 值合法（`_invalid_mcp_controls`），**不校验 `permissions:` 映射与 `tools.<tool>.control` 是否吻合**——存在漂移风险 | 需补校验器 |
| ⚠9 | policy 引用键名 | 未定义统一命名 | travel 源用 `mcp_policy_refs`，生成 `effective_policy` 用 `mcp_sources`，`_policy_validate` 校验 `tools/mcp/` 路径的 refs——三处命名不一致易混淆 | 命名待收敛 |
| ⚠10 | `@tool` 运行时字段 | `audit_level / timeout / retryable / errors` 由沙箱/审计/重试消费 | 原型只做展示与 schema 生成，**未见真正的运行时执行器消费**（沙箱/审计/重试为文档承诺，代码为模拟 op 流） | 待 P1 补齐 |

**读本表的方式**：⚠ 不代表 bug——它标注的是"当前原型简化 vs 上位设计承诺"的偏离，是后续 P1 修补的 backlog；产品/审核方评估 Agent 上架时需知悉这些偏离，避免用文档口径误判原型的实际保证等级。

---

**本章小结**：治理体系六面（policy / tool / mcp / knowledge / skill / tdc）在 DevKit 里**都被建模为"源→合成→运行时裁决"**。开发者只改源，`/sync` 装配 `trismind/generated/**`，运行时以合成物为准。四态（`allow/auto_permissions/user_confirm/deny`）+ per-host method + node-level 收窄构成权限骨架；code-as-schema 让工具契约与实现同源；MCP 用 7 命令 + folder 布局 + connect 状态机把外部工具治理收敛；TDC 四维在交付前做仿真闸。**当前 ⚠ 集中在 effective_policy 合成的 capability 段硬编码、demo schema 双轨并存、`@tool` 运行时字段未消费三处**——这些是原型阶段的可见简化，需在第 12/14 章追踪并规划修复。
