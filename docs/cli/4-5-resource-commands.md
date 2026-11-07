# 资源管理命令

**资源**是 Agent 运行时使用的内容，例如能力、技能、工具和知识库。本章的命令用于新建、查看、校验和删除这些资源，以及维护项目的主配置和权限策略。

资源按管理方式分为两类：

| 分类 | 包含 | 可以做什么 |
|---|---|---|
| 增删资源 | Ability、Node、Skill、Tool、MCP、Knowledge | 新建、列出、校验、删除 |
| 项目配置 | Policy、Config | 列出、读取、修改、校验 |

资源的入口都在 [project ▸](4-1-command-system.md#项目开发) 下输入，进入后提示符变为对应的管理位置。但Node和MCP除外，Node 只从 Ability 进入，MCP 只从 Tool 进入。

每类资源对应的提示符和文件位置如下：

| 资源 | 提示符 | 文件位置 |
|---|---|---|
| [Ability](#ability) | `Ability(name) ▸` | `abilities/<name>/` |
| [Node](#node) | `Node(name) ▸` | `abilities/<ability>/nodes/<name>/` |
| [Skill](#skill) | `Skill ▸` | `skills/<name>/` |
| [Tool](#tool) | `Tool ▸` | `tools/local/<name>/` |
| [MCP](#mcp) | `MCP ▸` | `tools/mcp/<name>/` |
| [Knowledge](#knowledge) | `Knowledge ▸` | `knowledge/` |
| [Prompt](#prompt) | `Prompt ▸` | `prompts/` |
| [Policy](#policy) | `Policy ▸` | `trismind/policy.yaml` |
| [Config](#config) | `Config ▸` | `trismind/config.yaml` |

本地 Tool 放在 `tools/local/`，MCP 放在 `tools/mcp/`，两者不会发生名称或删除范围冲突。

本章输出中的 `path` 都相对项目根目录，例如 `abilities/guide_planning/`；指向项目之外的位置时使用绝对路径，例如外部 Knowledge 目录。

各类资源的命令形式基本一致：`new` 创建，`list` 查看，`validate` 校验，`delete` 删除，`switch` 切换当前对象，`exit` 返回上一层。需要输入名称的参数都支持 `Tab` 补全。删除资源时，TrisMind 会同时清理其它配置中对它的引用，并把删除与引用修复作为一次完整操作：全部成功才写入，任一步失败则所有文件保持原样。

打开资源文件可使用 [`ide <path>`](4-3-common-commands.md#打开文件)。

## Ability

Ability 是 Manager Agent 可以直接选择和调用的能力单位。Manager Agent 是项目最外层、负责理解用户请求并选择 Ability 的 Agent。

每个 Ability 自己持有一组 Node，并用 `ability.md` 说明如何选择和组织这些 Node；Manager Agent 不直接调用 Node。

### 进入 Ability

在 `project ▸` 输入 `ability`，打开 Ability 选择器：

```text
project ▸ ability
  Select ability
  ● guide_planning  行程规划   2 nodes
  ○ guide_review    行程审核   1 node
  + New Ability
```

上下方向键选择 Ability，按 `Enter` 进入，提示符变为 `Ability(guide_planning) ▸`。选中 **New Ability** 则新建一个 Ability，见[新建 Ability](#新建-ability)。

项目还没有 Ability 时，选择器只有 **New Ability**，选中后先创建第一个 Ability。

进入后可以使用 `new`、`list`、`switch`、`validate`、`node`、`delete` 和 `exit`。

### 新建 Ability

在 `Ability(name) ▸` 输入 `new <name>`，或从选择器选择 **New Ability**，创建一个新 Ability。

名称只能包含小写字母、数字和下划线，必须以字母开头，在项目内唯一。名称同时用作目录名和提示符中显示的标识，后续命令一律使用这个名称。省略名称时打开输入界面：

```text
Ability(guide_planning) ▸ new guide_review
✓ created ability guide_review
  path   abilities/guide_review/
  files  ability.yaml · ability.md
```

创建成功后进入新建的 `Ability(guide_review) ▸`，并生成以下文件：

| 路径 | 作用 | 详细说明 |
|---|---|---|
| `abilities/<name>/ability.yaml` | 名称、描述、Node 清单和运行配置 | [ability.yaml](../resources/ability-yaml.md) |
| `abilities/<name>/ability.md` | 如何选择、组织和调用自己的 Node | [ability.md](../resources/ability-md.md) |
| `abilities/<name>/nodes/` | 该 Ability 持有的 Node | [Node](#node) |

`nodes/` 初始为空。Ability 可以先存在，加入 Node 后再通过校验和运行。

### 列出 Ability

`list` 列出项目中的全部 Ability，按名称排序：

```text
Ability(guide_planning) ▸ list

guide_planning
  description  行程规划：收集需求并生成日程
  nodes        2 nodes · collect_info, generate_itinerary
  path         abilities/guide_planning/

guide_review
  description  行程审核：检查路线和时间冲突
  nodes        1 node · collect_info
  path         abilities/guide_review/
```

| 字段 | 含义 |
|---|---|
| 标题行 | Ability 的 name，其它命令用它指定 Ability |
| `description` | 这个 Ability 适合处理什么任务，默认配置为Ability 的 name |
| `nodes` | 当前 Ability 下的 Node 数量和名称，按名称排序；没有 Node 时显示 `none` |
| `path` | Ability 目录 |

`list` 只读，不切换当前 Ability，也不修改文件。没有 Ability 时显示 `(none)`。Node 名称在这里一并列出，便于确认每个 Ability 覆盖了哪些执行步骤，而不必逐个进入查看。

### 切换 Ability

`switch` 换到另一个 Ability：

```text
Ability(guide_planning) ▸ switch guide_review
Ability(guide_review) ▸
```

省略名称时打开选择器：

```text
Ability(guide_planning) ▸ switch
  Select ability
  ● guide_planning  行程规划   2 nodes
  ○ guide_review    行程审核   1 node
```

名称支持 `Tab` 补全。切换只改变当前操作对象，不修改任何文件。切换后提示符中的名称随之改变，`new`、`list`、`validate` 等命令都作用于新的 Ability。

### 校验 Ability

`validate` 输出当前 Ability 的检查树，检查以下内容：

- `ability.yaml`、`ability.md` 和 `nodes/` 是否存在；
- 两个 Ability 文件是否符合各自格式；
- `ability.yaml` 声明的 Node 是否都位于当前 `nodes/`；
- Node 名称是否重复；
- Ability 引用的其它项目级资源是否存在；
- 当前 Ability 下每个 Node 的必需文件、字段和资源引用是否合法。

Node 的检查结果嵌套显示在当前 Ability 下，与项目级 `validate ability.<name>` 的输出一致。

### 进入 Node

`node` 打开当前 Ability 的 Node 选择器。选择器只显示当前 Ability 自己的 Node，并提供 **New Node**。选中后进入 `Node(name) ▸`，见 [Node](#node)。

### 删除 Ability

`delete` 删除当前 Ability。确认界面显示 Ability 目录、包含的 Node 数量，以及需要同步移除引用的配置文件：

```text
┌ Delete ability ────────────────────────────────────────┐
│ guide_planning                                         │
│ path   abilities/guide_planning/                       │
│ nodes  2                                               │
│                                                       │
│ 同步更新                                               │
│   • trismind/config.yaml                               │
│                                                       │
│   Cancel                              Delete           │
└───────────────────────────────────────────────────────┘
```

确认后删除整个 `abilities/<name>/`，并从 Config 和其它相关配置中移除该 Ability 的引用。成功后回到 `project ▸`。

删除不可由 TrisMind 撤回；资源删除和引用修复中的任何一步失败时，所有文件都保持原样。

### 退出 Ability

`exit` 回到 `project ▸`：

```text
Ability(guide_planning) ▸ exit
project ▸
```

## Node

Node 是 Ability 内部的执行单元。每个 Node 只属于一个 Ability；不同 Ability 可以使用同一个 Node 名称，配置互不影响。

Node 只能从 Ability 进入，项目根不提供 Node 入口，项目级 `validate` 也没有单独的 Node 目标。

### 进入 Node

在 `Ability(name) ▸` 输入 `node`，打开当前 Ability 的 Node 选择器：

```text
Ability(guide_planning) ▸ node
  Select node
  ● collect_info        收集信息    entry
  ○ generate_itinerary  生成行程
  + New Node
```

选择器只显示当前 Ability 自己的 Node，不会列出其它 Ability 下的同名 Node。选中后进入 `Node(name) ▸`，可以使用 `new`、`list`、`switch`、`validate`、`delete` 和 `exit`。

### 新建 Node

`new` 在当前 Ability 下创建 Node。名称规则与 Ability 相同，只需要在当前 Ability 内唯一；省略名称时打开输入界面：

```text
Ability(guide_planning) ▸ node
Node(collect_info) ▸ new review
✓ created node review
  ability  guide_planning
  path     abilities/guide_planning/nodes/review/
```

创建成功后进入新建的 `Node(review) ▸`，并生成以下文件：

| 路径 | 必需 | 作用 | 详细说明 |
|---|---|---|---|
| `node.yaml` | 是 | Node 的基本信息、调度条件、资源引用与输入输出声明 | [node.yaml](../resources/node-yaml.md) |
| `prompt.md` | 是 | Node 执行任务时使用的提示 | [Node prompt](../resources/node-prompt.md) |
| `description.md` | 是 | 说明 Node 做什么，供 Ability 判断何时调用 | [description.md](../resources/node-description.md) |
| `requirements.md` | 否 | 定义执行前需要向用户确认的信息 | [requirements.md](../resources/node-requirements.md) |
| `dod.md` | 否 | 定义完成条件 | [dod.md](../resources/node-dod.md) |

存在 `requirements.md` 时，Ability 在计划阶段统一读取要求并向用户提问；缺失时不增加额外提问。`dod.md` 缺失时以 Node 正常返回结果作为完成；存在时还要满足文件中定义的条件。

### 列出 Node【具体log字段待对齐后修正】

`list` 列出当前 Ability 的全部 Node，按名称排序：

```text
Node(collect_info) ▸ list

collect_info
  entry         yes
  requirements  present
  dod           absent
  path          abilities/guide_planning/nodes/collect_info/

generate_itinerary
  entry         no
  requirements  absent
  dod           present
  path          abilities/guide_planning/nodes/generate_itinerary/
```

| 字段 | 含义 |
|---|---|
| 标题行 | Node 的 name，只在本 Ability 内唯一 |
| `entry` | 是否为入口 Node；入口 Node 由 Ability 首先调用 |
| `requirements` | 是否存在 `requirements.md` |
| `dod` | 是否存在 `dod.md` |
| `path` | Node 目录 |

`list` 只读，只显示当前 Ability 的 Node。

### 切换 Node

`switch` 换到当前 Ability 下的另一个 Node：

```text
Node(collect_info) ▸ switch generate_itinerary
Node(generate_itinerary) ▸
```

省略名称时打开当前 Ability 的 Node 选择器。名称支持 `Tab` 补全，候选只包含当前 Ability 的 Node。切换不修改文件。

### 校验 Node

`validate` 只校验当前 Node，检查必需文件、各文件格式，以及引用的 Skill、Tool 和 Knowledge 是否存在。

`requirements.md` 与 `dod.md` 缺失不算 error；文件存在但格式不合法时仍为 error。输出与项目级 `validate ability.<name>` 中该 Node 的检查结果一致。

### 删除 Node

`delete` 删除当前 Node。确认界面显示 Node 目录，以及 `ability.yaml`、`ability.md` 中需要移除的引用：

```text
┌ Delete node ───────────────────────────────────────────┐
│ review                                                 │
│ ability  guide_planning                                │
│ path     abilities/guide_planning/nodes/review/        │
│                                                       │
│ 同步更新                                               │
│   • abilities/guide_planning/ability.yaml              │
│   • abilities/guide_planning/ability.md                │
│                                                       │
│   Cancel                              Delete           │
└───────────────────────────────────────────────────────┘
```

确认后删除整个 Node 目录并同步移除引用，成功后回到所属 Ability。任何一步失败时，所有文件保持原样。

### 退出 Node

`exit` 回到所属 Ability：

```text
Node(collect_info) ▸ exit
Ability(guide_planning) ▸
```

## Skill

Skill 是项目级的可复用流程或规则，可以被不同 Ability 和 Node 引用。

### 进入 Skill

在 `project ▸` 输入 `skill`，进入 `Skill ▸`：

```text
project ▸ skill
Skill ▸
```

进入后可以使用 `new`、`list`、`validate`、`delete` 和 `exit`。

### 新建 Skill

`new` 创建一个新的 Skill 目录。名称规则与 Ability 相同：只能包含小写字母、数字和下划线，必须以字母开头；省略名称时打开输入界面：

```text
Skill ▸ new parse_intent
✓ created skill parse_intent
  path  skills/parse_intent/
```

创建成功后停在 `Skill ▸`，并生成以下目录：

| 路径 | 作用 | 详细说明 |
|---|---|---|
| `skills/<name>/SKILL.md` | Skill 定义与执行说明 | [SKILL.md](../resources/skill-md.md) |
| `skills/<name>/scripts/` | Skill 使用的脚本 | [资源目录](../resources/skill-md.md#资源目录) |
| `skills/<name>/templates/` | 输出模板 | [资源目录](../resources/skill-md.md#资源目录) |
| `skills/<name>/references/` | 参考资料 | [资源目录](../resources/skill-md.md#资源目录) |
| `skills/<name>/assets/` | 图片等静态资源 | [资源目录](../resources/skill-md.md#资源目录) |

四个资源目录可以为空。已有同名 Skill 时不覆盖。

### 列出 Skill

`list` 按名称排序列出全部 Skill，显示资源文件数量、路径，以及被哪些 Ability 或 Node 引用：

```text
Skill ▸ list

parse_intent
  scripts     2 files
  templates   1 file
  references  none
  assets      none
  path        skills/parse_intent/
  used_by     guide_planning/collect_info
```

| 字段 | 含义 |
|---|---|
| 标题行 | Skill 的 name |
| `scripts` 等 | 各资源目录中的文件数量；空目录显示 `none` |
| `path` | Skill 目录 |
| `used_by` | 引用该 Skill 的 Ability 或 Node；没有时显示 `(none)` |

没有 Skill 时显示 `(none)`。`list` 只读取文件，不执行脚本，也不校验内容。

### 校验 Skill

`validate` 不带名称时校验全部 Skill，带名称时只校验指定项，例如 `validate parse_intent`。名称支持 `Tab` 补全。

检查内容包括：

- `SKILL.md` 是否存在，frontmatter 和正文结构是否合法；
- `SKILL.md` 引用的脚本、模板、参考资料和静态资源是否存在；
- `scripts/` 中脚本是否可解析；
- 文件路径是否仍位于当前 Skill 目录内。

输出使用与项目级 [`validate`](4-4-project-commands.md#validate) 相同的 `✅` / `❎` 检查树。

### 删除 Skill

`delete <name>` 支持 `Tab` 补全。确认界面显示整个 `skills/<name>/` 目录，以及需要同步清理引用的 Ability 和 Node。

确认后删除 Skill 目录，并从相关配置中移除该 Skill。资源删除和引用修复全部成功后才写入；失败时所有文件保持原样。成功后停在 `Skill ▸`：

```text
✓ deleted skill parse_intent
  updated  abilities/guide_planning/ability.yaml
  updated  abilities/guide_planning/nodes/collect_info/node.yaml
```

### 退出 Skill

`exit` 回到 `project ▸`：

```text
Skill ▸ exit
project ▸
```

## Tool

Tool 包含项目级的本地 Python 工具，以及通过 MCP 接入的外部工具。两者使用不同目录：

```text
tools/
├── local/<name>/
└── mcp/<name>/
```

### 进入 Tool

在 `project ▸` 输入 `tool`，进入 `Tool ▸`：

```text
project ▸ tool
Tool ▸
```

进入后可以使用 `new`、`list`、`validate`、`delete`、`mcp` 和 `exit`。

### 新建本地 Tool

`new` 创建一个本地 Tool。名称只能包含小写字母、数字和下划线，必须以字母开头；省略名称时打开输入界面。已有同名 Tool 时不覆盖：

```text
Tool ▸ new weather_query
✓ created tool weather_query
  entry  tools/local/weather_query/tool.py
```

创建成功后停在 `Tool ▸`，并生成以下文件：

| 路径 | 作用 | 详细说明 |
|---|---|---|
| `tools/local/<name>/tool.py` | 可调用函数、参数类型与返回值 | [tool.py](../resources/tool-py.md) |
| `tools/local/<name>/README.md` | 用途和使用说明 | [Tool README](../resources/tool-readme.md) |

### 列出 Tool

`list` 分为 **本地 Tool** 和 **MCP 服务器** 两段：

```text
Tool ▸ list

Local tools
  weather_query
    entry     tools/local/weather_query/tool.py
    function  weather_query
    used_by   guide_planning/collect_info

MCP servers
  github
    type      remote
    state     connected
    tools     12 tools
    enabled   3 tools
```

本地 Tool 显示入口文件、函数名和引用位置；MCP 服务器显示连接状态、已发现工具数和已启用工具数。`list` 只读取配置，不导入 Python，也不连接服务器。

### 校验 Tool

`validate` 不带名称时校验全部本地 Tool 和 MCP 服务器，带名称时只校验指定的本地 Tool，例如 `validate weather_query`。名称支持 `Tab` 补全。

本地 Tool 的检查包括：

- `tool.py` 和 `README.md` 是否存在；
- Python 文件是否可以解析和导入；
- 可调用函数是否存在；
- 参数名、参数类型和返回值是否完整；
- Tool 名称与函数声明是否一致；
- 引用的文件是否仍在 Tool 目录内。

具体格式见 [tool.py](../resources/tool-py.md)。单个 MCP 服务器在 `MCP ▸` 下执行 `validate <name>`。

### 删除本地 Tool

`delete <name>` 支持 `Tab` 补全，只删除 `tools/local/<name>/`，不会触碰 `tools/mcp/`。

确认界面列出 Tool 目录，以及需要同步清理引用的 Ability 和 Node。确认后删除 Tool，并从相关配置中移除它的引用。全部修改成功后输出：

```text
✓ deleted tool weather_query
  updated  abilities/guide_planning/nodes/collect_info/node.yaml
```

任一步失败时，Tool 和引用文件都保持原样。成功后停在 `Tool ▸`。

### 进入 MCP

MCP 只能从 Tool 进入。在 `Tool ▸` 输入 `mcp`，提示符变为 `MCP ▸`：

```text
Tool ▸ mcp
MCP ▸
```

### 退出 Tool

`exit` 回到 `project ▸`：

```text
Tool ▸ exit
project ▸
```

## MCP

MCP 服务器为项目提供外部工具。每个服务器包含连接配置和发现到的工具清单。

### 进入 MCP

MCP 只能从 Tool 进入。在 `Tool ▸` 输入 `mcp`，进入 `MCP ▸`：

```text
Tool ▸ mcp
MCP ▸
```

进入后可以使用 `add`、`add-json`、`discover`、`connect`、`list`、`schema`、`validate`、`delete` 和 `exit`。项目根不提供 MCP 入口。

### 添加MCP

`add <name>` 添加一个 MCP 服务器。名称只能包含小写字母、数字和下划线，必须以字母开头；省略名称时先要求输入名称。已有同名服务器时不覆盖。

随后选择连接类型：

| 类型 | 需要输入 |
|---|---|
| `remote` | HTTPS URL；可选请求头和认证方式 |
| `local` | 可执行命令与参数；可选环境变量 |

remote URL 必须以HTTP开头。

确认后生成 `tools/mcp/<name>/config.yaml`，状态为 `not_connected`。具体字段见 [MCP 配置](../resources/mcp-config.md)。

完整的交互示例（remote）：

```text
Tool ▸ mcp
MCP ▸ add github
  Select transport
  ● Remote        HTTPS endpoint
    Local         spawn a local command
  ↑↓ select · Enter confirm · Esc cancel
```

选择 `Remote` 后输入 URL：

```text
  Add MCP github · HTTPS URL
  URL: https://mcp.github.example/mcp
  Enter confirm · Esc cancel
```

添加完成后输出：

```text
✓ added MCP server github
  type    remote
  config  tools/mcp/github/config.yaml
  state   not_connected
  next    run `connect github`
```

完整交互示例（local，命令和参数写在同一行）：

```text
MCP ▸ add local_docs
  Select transport
  ● Remote
    Local
  → Enter

  Add MCP local_docs · command
  Command: npx -y @modelcontextprotocol/server-filesystem /Users/alice/docs
  Enter confirm · Esc cancel
```

省略名称时先输入名称：

```text
MCP ▸ add
  Add MCP server
  服务器名称：weather
  Enter confirm · Esc cancel
```

随后仍然是连接类型选择与 URL/命令输入。

`add-json` 接受一个完整 JSON 对象，适合已有配置的情况。JSON 顶层必须是对象，且字段符合 [MCP 配置](../resources/mcp-config.md)；解析或校验失败时不创建目录。含 token 的配置不能直接写在命令行，应改用环境变量引用。

### 发现与连接

MCP 有两个常用操作：

- **`connect <name>`**：完成认证与握手，确认服务器当前可用。
- **`discover <name>`**：连接服务器并读取工具名、说明、输入结构和权限信息，同步工具清单。

`discover <name>` 成功后更新 `config.yaml` 中的工具清单；新发现的工具默认关闭，明确启用后才会进入构建产物。：

```text
MCP ▸ discover github
✓ discovered github
  found      12 tools
  added       3
  updated     1
  disabled   12
```

`connect <name>` 需要 OAuth 时自动打开浏览器；超过 3 秒未打开时显示可点击链接。token 从本机环境变量读取，不写入项目。连接成功后输出服务器名称和连接状态：

```text
MCP ▸ connect github
✓ connected github
  status  connected
```

已有工具清单的服务器可以只重新连接，不必每次执行 `discover`。

### 列出、查看和校验

`list` 显示服务器名称、类型、地址或启动命令、连接状态、认证状态、已发现工具数和已启用工具数：

```text
MCP ▸ list

github
  type      remote
  endpoint  https://mcp.github.example
  state     connected
  auth      authenticated
  tools     12 tools
  enabled   3 tools

filesystem
  type      local
  endpoint  npx @modelcontextprotocol/server-filesystem
  state     not_connected
  auth      none
  tools     5 tools
  enabled   2 tools
```

| 字段 | 含义 |
|---|---|
| 标题行 | 服务器的 name |
| `type` | 连接类型，`remote` 或 `local` |
| `endpoint` | remote 的地址，或 local 的启动命令 |
| `state` | 与服务器的连接状态 |
| `auth` | 认证状态 |
| `tools` | 已发现的工具数量 |
| `enabled` | 已启用的工具数量 |

`schema <server> <tool>` 只读，不连接服务器，也不执行工具。它输出工具说明、输入字段、必填项、返回值和权限；服务器和工具名称都支持 `Tab` 补全。

`validate` 省略名称时校验全部服务器，带名称时只校验指定项。它检查配置文件、连接字段、工具清单和启用工具的权限声明，但不发起网络连接。

### 删除服MCP

`delete <name>` 支持 `Tab` 补全。确认界面显示服务器目录，以及需要同步清理引用的 Ability、Node 和 Policy。确认后删除 `tools/mcp/<name>/`，并从相关配置中移除这个服务器提供的工具引用。

全部修改成功后才写入；失败时服务器目录和引用文件保持原样。成功后停在 `MCP ▸`。

### 退出 MCP

`exit` 回到 `Tool ▸`：

```text
MCP ▸ exit
Tool ▸
```

## Knowledge

Knowledge 管理项目可检索的知识库。一个知识库由名称、源文件和检索配置组成。

### 进入 Knowledge

在 `project ▸` 输入 `knowledge`，进入 `Knowledge ▸`：

```text
project ▸ knowledge
Knowledge ▸
```

进入后可以使用 `add`、`list`、`validate`、`preview`、`delete` 和 `exit`。

### 添加 Knowledge

`add <name> <source>` 添加一个知识库。名称只能包含小写字母、数字和下划线，必须以字母开头。源路径可以是 Markdown、YAML 文件，或包含这些文件的目录。

知识库按**原地引用**登记：TrisMind 只记录源路径，不复制任何文件。源路径可以是项目内的相对路径，也可以是绝对路径；源目录中的变化会直接反映到检索结果里。

添加操作依次完成：

1. 在 `knowledge/retrieval.yaml` 中登记名称、源路径和格式；
2. 校验源文件与配置。

```text
project ▸ knowledge
Knowledge ▸ add travel_guides ./source/guides
✓ added Knowledge travel_guides
  source  source/guides
  files   18 files · 1.2 MB
  config  knowledge/retrieval.yaml
```

源路径位于项目外时写法相同，只是显示为绝对路径：

```text
Knowledge ▸ add rust /Users/alice/shared/rust-learn
✓ added Knowledge rust
  source  /Users/alice/shared/rust-learn
  files   42 files · 3.6 MB
  config  knowledge/retrieval.yaml
```

添加后可以直接验证检索：

```text
Knowledge ▸ validate rust
Knowledge ▸ preview rust --query "ownership"
```

`preview` 会显示命中的源文件和行号，例如：

```text
/Users/alice/shared/rust-learn/src/ownership.md:12-24  score=0.82
  Rust ownership means each value has exactly one owner.
```

名称已存在时不覆盖。任何一步失败时，`retrieval.yaml` 保持执行前的状态。

### 列出 Knowledge

`list` 显示知识库名称、文件数量、格式、最后修改时间和源路径：

```text
Knowledge ▸ list

travel_guides
  files     18 files · 1.2 MB
  format    markdown
  modified  2026-10-24 16:40
  path      source/guides

rust
  files     42 files · 3.6 MB
  format    markdown
  modified  2026-10-24 17:10
  path      /Users/alice/shared/rust-learn
```

| 字段 | 含义 |
|---|---|
| 标题行 | 后续命令使用的知识库名称 |
| `path` | 登记的源路径：项目内相对路径，或项目外绝对路径 |
| `files` | 源目录中的文件数量与总大小 |
| `format` | `markdown`、`yaml` 或 `mixed` |
| `modified` | 源内容最近一次变更时间 |

列表不执行检索，也不修改文件。

### 校验 Knowledge

`validate` 检查知识库目录、文件编码、支持的格式、`retrieval.yaml` 配置和资源引用。名称省略时校验全部 Knowledge，带名称时只校验指定项。

### 预览检索

`preview <name>` 用来确认检索配置是否有效。不带查询时展示代表性片段；带 `--query` 时展示命中片段、来源文件、行号和相关度。查询含空格时用引号包裹。

```text
Knowledge ▸ preview travel_guides --query "东京交通"

1. knowledge/travel_guides/tokyo.md:42-58
   relevance  0.91
   东京地铁使用 Suica 或 PASMO 进站……

2. knowledge/travel_guides/transport.md:10-21
   relevance  0.84
   高峰时段建议避开山手线……
```

`preview` 只执行检索，不调用模型，不修改文件。

### 删除 Knowledge

`delete <name>` 支持 `Tab` 补全。确认界面显示源路径、`retrieval.yaml` 中对应配置，以及需要同步清理引用的 Ability 和 Node。

确认后只移除检索配置和相关引用，**不会删除源目录或其中的文件**。所有修改成功后才写入；失败时文件保持原样。成功后停在 `Knowledge ▸`。

### 退出 Knowledge

`exit` 回到 `project ▸`：

```text
Knowledge ▸ exit
project ▸
```

## Prompt

Prompt 管理项目最外层 Manager Agent 使用的提示文件。当前项目级 Prompt 是 `prompts/system.md`；Node 的 Prompt 由各自 Node 管理。

### 进入 Prompt

在 `project ▸` 输入 `prompt`，进入 `Prompt ▸`：

```text
project ▸ prompt
Prompt ▸
```

进入后可以使用 `list`、`validate` 和 `exit`。

### 列出 Prompt

`list` 显示 Prompt 名称、路径和文件大小：

```text
Prompt ▸ list

system
  path     prompts/system.md
  size     2.1 KB
```

| 字段 | 含义 |
|---|---|
| 标题行 | Prompt 名称 |
| `path` | 文件位置 |
| `size` | 文件大小 |

`list` 只读取文件信息。

### 校验 Prompt

`validate` 检查 `prompts/system.md` 是否存在、文本编码、模板语法和变量引用，输出与项目级 [`validate prompt`](4-4-project-commands.md#validate) 相同的检查树。

### 编辑 Prompt

Prompt 页面不新建或删除文件，编辑时用 `ide` 给出明确路径：

```text
Prompt ▸ ide prompts/system.md
```

编辑器打开后，提示符仍是 `Prompt ▸`。修改保存后重新执行 `validate` 即可确认结果。

### 退出 Prompt

`exit` 回到 `project ▸`：

```text
Prompt ▸ exit
project ▸
```

## Policy

Policy 是项目唯一的权限配置，用于控制工具、网络和文件操作是被允许、需要确认还是被拒绝。权限规则在运行 Agent 时生效，因此修改 Policy 会直接影响 Agent 在运行时能做什么。

### 进入 Policy

在 `project ▸` 输入 `policy`，进入 `Policy ▸`：

```text
project ▸ policy
Policy ▸
```

进入后可以使用 `list`、`get`、`set`、`validate` 和 `exit`。

### 列出策略项

`list` 按权限类别显示完整 key 和当前值：

```text
Policy ▸ list

key                     value
web.read                ask
web.write               deny
tools.default_control   ask
```

| 字段 | 含义 |
|---|---|
| `key` | 权限项的点号路径 |
| `value` | 当前的权限值，常见为 `allow`、`ask`、`deny` |

列表按 key 排序，只读取文件，不修改任何配置。

### 查看策略项

`get <key>` 只显示一项：

```text
Policy ▸ get web.read
web.read  ask
```

`key` 使用点号表示 YAML 层级，例如 `web.read`、`tools.default_control`。每一段只能包含小写字母、数字和下划线，必须以字母开头；不能包含空格、连字符、斜杠或连续两个点。`get` 支持 `Tab` 补全已有 key。

### 修改策略项

`set <key> <value>` 修改已有项；key 不存在时按点号路径创建。中间层不存在时一并创建，但不能覆盖已有的标量或列表。例如 `set web.read ask` 可以创建 `web` 映射和 `read` 字段；如果 `web` 已经是字符串，则拒绝修改。

value 的允许范围由 [policy.yaml](../resources/policy-yaml.md) 中对应字段决定，常见权限值是 `allow`、`ask`、`deny`。`set` 支持 `Tab` 补全已有 key。

写入前先校验修改后的完整 Policy；失败时原文件保持不变。成功后显示修改前后的值，并输出校验结果：

```text
Policy ▸ set web.read ask
✓ updated web.read
  before      deny
  after       ask
  validation  successful
```

### 校验 Policy

`validate` 校验整个 `trismind/policy.yaml`，检查字段、取值、HTTP 规则和 MCP 引用是否符合 [policy.yaml](../resources/policy-yaml.md)。

### 退出 Policy

`exit` 回到 `project ▸`：

```text
Policy ▸ exit
project ▸
```

## Config

Config 是项目唯一的主配置，包含元信息、运行默认值和项目变量。它同时保存项目版本和上架信息，`build` 和 `submit` 都从这里读取版本。

### 进入 Config

在 `project ▸` 输入 `config`，进入 `Config ▸`：

```text
project ▸ config
Config ▸
```

进入后可以使用 `list`、`get`、`set`、`validate` 和 `exit`。

### 列出配置项

`list` 按层级显示全部配置：

```text
Config ▸ list

key                         value
metadata.name               travel-guide-agent
metadata.description        旅行规划助手
runtime.default_ability     general
variables.default_region    jp
```

| 字段 | 含义 |
|---|---|
| `key` | 配置项的点号路径 |
| `value` | 当前值；敏感项显示为 `********` |

列表按 key 排序，只读取文件。

### 查看配置项

`get <key>` 只显示一项。敏感值遮罩，不显示明文：

```text
Config ▸ get metadata.name
metadata.name  travel-guide-agent
```

`key` 使用点号表示 YAML 层级，例如 `metadata.name`、`runtime.default_ability`。每一段只能包含小写字母、数字和下划线，必须以字母开头；不能包含空格、连字符、斜杠或连续两个点。`get` 支持 `Tab` 补全已有 key。

### 修改配置项

`set <key> [value]` 修改已有字段，也可以创建新字段。中间层不存在时一并创建，但不能把已有标量或列表改成映射。例如 `set metadata.owner.name Alice` 可以创建 `owner.name`；如果 `metadata.owner` 已经是字符串，则拒绝修改。`set` 支持 `Tab` 补全已有 key。

已有字段沿用原类型。新字段的值按以下规则解析：

| 输入 | 保存类型 |
|---|---|
| `true`、`false` | 布尔值 |
| `42`、`3.14` | 数字 |
| `["a", "b"]` | 列表 |
| `{"region":"jp"}` | 对象 |
| 其它内容 | 字符串 |

含空格的字符串用引号包裹。

对于名称包含 `secret`、`token`、`password`、`api_key` 的敏感 key，命令不接受行内明文。只输入 key，例如 `set integrations.github.token`，随后在遮罩输入界面填写值；明文不显示，也不进入命令历史。普通 key 省略 value 时会提示补充，不能创建空值。

写入前，TrisMind 按 [config.yaml](../resources/config-yaml.md) 校验修改后的完整配置。失败时原文件保持不变。成功后显示 key、修改后的值和校验状态：

```text
Config ▸ set metadata.description "旅行规划助手"
✓ updated metadata.description
  before      旅行助手
  after       旅行规划助手
  validation  successful
```

### 校验 Config

`validate` 校验整个 `trismind/config.yaml`，检查必填字段、类型、取值范围和默认 Ability 引用是否符合 [config.yaml](../resources/config-yaml.md)。

### 删除配置字段

`set` 不删除字段。需要删除时打开源文件手动修改：

```text
Config ▸ ide trismind/config.yaml
```

### 退出 Config

`exit` 回到 `project ▸`：

```text
Config ▸ exit
project ▸
```
