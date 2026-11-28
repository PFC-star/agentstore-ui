# 资源管理命令

**资源**是 Agent 开发时需要编写的内容，例如能力、技能、工具和知识库。本章的命令用于新建、查看和删除这些资源，以及维护项目的主配置和权限策略。

资源按管理方式分为两类：

| 分类 | 包含 | 可以做什么 |
|---|---|---|
| 增删资源 | Ability、Node、Skill、Tool、MCP、Knowledge | 新建、列出、删除 |
| 项目配置 | Policy、Config | 列出、读取、修改 |

资源的入口都在 [project ▸](4-1-command-system.md#项目开发) 下输入，进入后提示符变为对应的管理位置。但 Node 和 MCP 除外，Node 只从 Ability 进入，MCP 只从 Tool 进入。

每类资源对应的提示符和文件位置如下：

| 资源 | 提示符 | 文件位置 |
|---|---|---|
| [Ability](#ability待对齐后完善) | `Ability(name) ▸` | `abilities/<name>/` |
| [Node](#node待对齐后完善) | `Node(name) ▸` | `abilities/<ability>/nodes/<name>/` |
| [Skill](#skill) | `Skill ▸` | `skills/<name>/` |
| [Tool](#tool) | `Tool ▸` | `tools/local/<name>/` |
| [MCP](#mcp) | `MCP ▸` | `tools/mcp/<name>/` |
| [Knowledge](#knowledge) | `Knowledge ▸` | `knowledge/` |
| [Instructions](#instructions) | `Instructions ▸` | `instructions/` |
| [Policy](#policy) | `Policy ▸` | `trismind/policy.yaml` |
| [Config](#config) | `Config ▸` | `trismind/config.yaml` |

本地 Tool 放在 `tools/local/`，MCP 放在 `tools/mcp/`，两者不会发生名称或删除范围冲突。

本章输出中的 `path` 都相对项目根目录，例如 `abilities/guide_planning/`；指向项目之外的位置时使用绝对路径，例如外部 Knowledge 目录。

各类资源的命令形式基本一致：`new` 创建，`list` 查看，`switch` 切换当前对象，`exit` 返回上一层。需要输入名称的参数都支持 `Tab` 补全。

`list` 打开整页列表，原来的日志内容被暂时覆盖，退出列表后恢复：

```text
  ╭──────────────────────────────────────────────────────────────────────────╮
  │ ⌕ Search…                                                                │
  ╰──────────────────────────────────────────────────────────────────────────╯

  ❯ collect_info
    entry · requirements

    generate_itinerary
    normal · dod

  ↑↓ select · Enter details · Type to search · Esc close
```

`↑` `↓` 选择条目，`Enter` 打开选中条目的详情页，`Esc` 返回或关闭列表。详情页提供 `Rename` 和 `Delete`；重命名输入和删除确认在详情页的后续界面中完成。删除资源时，TrisMind 会同时清理其它配置中对它的引用，并把删除与引用修复作为一次完整操作：全部成功才写入，任一步失败则所有文件保持原样。名称不符合规则或已存在时，错误统一显示在当前名称输入框下方。

打开资源文件可使用 [`ide <target>`](4-3-common-commands.md#打开文件)。

## Ability

Ability 是 Agent 可以直接选择和调用的能力单位。

每个 Ability 自己持有一组 Node，并用 `ability.yaml` 中的 `instructions` 说明如何选择和组织这些 Node；Manager Agent 不直接调用 Node。

### 进入 Ability

在 `project ▸` 输入 `ability`，打开 Ability 选择器：

```text
project ▸ ability
  Select ability
  ● guide_planning  行程规划  2 nodes
  ○ guide_review  行程审核  1 node
  + New Ability  create a new Ability
  ↑↓ select · Enter confirm · Esc cancel
```

上下方向键选择 Ability，按 `Enter` 进入，提示符变为 `Ability(guide_planning) ▸`。选中 **New Ability** 则新建一个 Ability，见[新建 Ability](#新建-ability)。

项目还没有 Ability 时，选择器只有 **New Ability**，选中后先创建第一个 Ability。

进入后可以使用 `new`、`list`、`switch`、`node`、`validate` 和 `exit`。

### 新建 Ability

在 `Ability(name) ▸` 输入 `new [name]`，或从选择器选择 **New Ability**，创建一个新 Ability。

名称只能包含小写字母、数字和下划线，必须以字母开头，在项目内唯一。名称同时用作目录名和提示符中显示的标识，后续命令一律使用这个名称。名称必填：可以直接在命令后给出，也可以在打开的输入界面中填写，留空无法提交。

```text
Ability(guide_planning) ▸ new guide_review
created ability guide_review
  path   abilities/guide_review/
  file   ability.yaml
```

创建成功后进入新建的 `Ability(guide_review) ▸`，并生成以下文件：

| 路径 | 作用 | 详细说明 |
|---|---|---|
| `abilities/<name>/ability.yaml` | 名称、描述、Node 清单，以及选择和调用 Node 的规则 | [ability.yaml](../resources/ability-yaml.md) |
| `abilities/<name>/nodes/` | 该 Ability 持有的 Node | [Node](#node待对齐后完善) |

`nodes/` 初始为空。Ability 可以先存在，加入 Node 后再通过校验和运行。

### 列出 Ability

`list` 打开整页列表，按名称排序列出项目中的全部 Ability。按 `Enter` 查看详情，显示描述、Node 和路径，并提供 `Rename` 和 `Delete`：

```text
  guide_planning

    description  Collect requirements and generate an itinerary.
    nodes        2
      collect_info
      generate_itinerary
    path         abilities/guide_planning/

  Ctrl+R rename · Ctrl+D delete · Esc back
```

| 字段 | 含义 |
|---|---|
| 标题行 | Ability 的 name，其它命令用它指定 Ability |
| `description` | 这个 Ability 适合处理什么任务，默认配置为 Ability 的 name |
| `nodes` | 当前 Ability 下的 Node 数量，每个 Node 名称单独一行；没有 Node 时显示 `none` |
| `path` | Ability 目录 |

`list` 只读，不切换当前 Ability，也不修改文件。没有 Ability 时列表页显示 `(none)`。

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
  ● guide_planning  行程规划  2 nodes
  ○ guide_review  行程审核  1 node
  ↑↓ select · Enter confirm · Esc cancel
```

名称支持 `Tab` 补全。切换只改变当前操作对象，不修改任何文件。切换后提示符中的名称随之改变，`new`、`list` 等命令都作用于新的 Ability。

### 进入 Node

`node` 打开当前 Ability 的 Node 选择器。选择器只显示当前 Ability 自己的 Node，并提供 **New Node**。选中后进入 `Node(name) ▸`，见 [Node](#node待对齐后完善)。

### 删除 Ability

删除从详情页发起。执行 `list` 打开 Ability 列表页，选中条目后按 `Enter`，再选择 `Delete`。确认界面显示 Ability 目录、包含的 Node 数量，以及需要同步移除引用的配置文件：

```text
  guide_planning
  path   abilities/guide_planning/
  nodes  2

  Will also update
    • trismind/config.yaml

  ● Cancel
  ○ Delete

  ↑↓ select · Enter confirm · Esc cancel
```

确认后删除整个 `abilities/<name>/`，并从 Config 和其它相关配置中移除该 Ability 的引用。删除不可由 TrisMind 撤回；资源删除和引用修复中的任何一步失败时，所有文件都保持原样。

### 退出 Ability

`exit` 回到 `project ▸`：

```text
Ability(guide_planning) ▸ exit
project ▸
```

## Node

Node 是 Ability 内部的执行单元。每个 Node 只属于一个 Ability；不同 Ability 可以使用同一个 Node 名称，配置互不影响。

Node 只能从 Ability 进入，项目根不提供 Node 入口。

### 进入 Node

在 `Ability(name) ▸` 输入 `node`，打开当前 Ability 的 Node 选择器：

```text
Ability(guide_planning) ▸ node
  Select node
  ● collect_info  收集信息  entry
  ○ generate_itinerary  生成行程
  + New Node  create a Node in this Ability
  ↑↓ select · Enter confirm · Esc cancel
```

选择器只显示当前 Ability 自己的 Node，不会列出其它 Ability 下的同名 Node。选中后进入 `Node(name) ▸`，可以使用 `new`、`list`、`switch`、`validate` 和 `exit`。

### 新建 Node

`new [name]` 在当前 Ability 下创建 Node。名称规则与 Ability 相同，只需要在当前 Ability 内唯一。名称必填：可以直接在命令后给出，也可以在打开的输入界面中填写，留空无法提交。

```text
Ability(guide_planning) ▸ node
Node(collect_info) ▸ new review
created node review
  ability  guide_planning
  path     abilities/guide_planning/nodes/review/
```

创建成功后进入新建的 `Node(review) ▸`，并生成以下文件：

| 路径 | 必需 | 作用 | 详细说明 |
|---|---|---|---|
| `node.yaml` | 是 | Node 的名称、职责、提示、输入要求、完成条件和资源引用 | [node.yaml](../resources/node-yaml.md) |

`node.yaml` 存在 `requirements` 时，Ability 在计划阶段读取要求并向用户提问；缺失时不增加额外提问。`dod` 缺失时以 Node 正常返回结果作为完成；存在时还要满足字段中定义的条件。

### 列出 Node

`list` 打开整页列表，按名称排序列出当前 Ability 的全部 Node。按 `Enter` 查看详情，并使用详情页中的 `Rename` 或 `Delete`：

```text
  collect_info

    entry         yes
    requirements  present
    dod           absent
    path          abilities/guide_planning/nodes/collect_info/

  Ctrl+R rename · Ctrl+D delete · Esc back
```

| 字段 | 含义 |
|---|---|
| 标题行 | Node 的 name，只在本 Ability 内唯一 |
| `entry` | 是否为显式入口 Node；未设置入口时，Ability 根据 `instructions` 和上下文选择首个 Node |
| `requirements` | `node.yaml` 是否声明 `requirements` |
| `dod` | `node.yaml` 是否声明 `dod` |
| `path` | Node 目录 |

`list` 只读，只显示当前 Ability 的 Node。

### 切换 Node

`switch` 换到当前 Ability 下的另一个 Node：

```text
Node(collect_info) ▸ switch generate_itinerary
Node(generate_itinerary) ▸
```

省略名称时打开当前 Ability 的 Node 选择器。名称支持 `Tab` 补全，候选只包含当前 Ability 的 Node。切换不修改文件。

### 删除 Node

删除从 Node 详情页发起。执行 `list` 打开当前 Ability 的 Node 列表页，选中条目后按 `Enter`，再选择 `Delete`。确认界面显示 Node 目录，以及 `ability.yaml` 中需要移除的引用：

```text
  review
  ability  guide_planning
  path     abilities/guide_planning/nodes/review/

  同步更新
    • abilities/guide_planning/ability.yaml

  ● Cancel
  ○ Delete

  ↑↓ select · Enter confirm · Esc cancel
```

确认后删除整个 Node 目录并同步移除引用，列表自动刷新。任何一步失败时，所有文件保持原样。

### 退出 Node

`exit` 回到所属 Ability：

```text
Node(collect_info) ▸ exit
Ability(guide_planning) ▸
```

## Skill

Skill 是项目级的可复用流程或规则，可以被不同 Ability 下的 Node 引用。

### 进入 Skill

在 `project ▸` 输入 `skill`，进入 `Skill ▸`：

```text
project ▸ skill
Skill ▸
```

进入后可以使用 `new`、`list`、`validate` 和 `exit`。

### 新建 Skill

`new` 创建一个新的 Skill 目录。名称规则与 Ability 相同：只能包含小写字母、数字和下划线，必须以字母开头；省略名称时打开输入界面：

```text
Skill ▸ new parse_intent
created skill parse_intent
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

`list` 打开整页列表，按名称排序列出全部 Skill。按 `Enter` 查看各资源目录的文件数量，并使用详情页中的 `Rename` 或 `Delete`：

```text
  parse_intent

    scripts      2 files
    templates    1 file
    references   none
    assets       none
    path         skills/parse_intent/

  Ctrl+R rename · Ctrl+D delete · Esc back
```

| 字段 | 含义 |
|---|---|
| 标题行 | Skill 的 name |
| `scripts` 等 | 各资源目录中的文件数量；空目录显示 `none` |
| `path` | Skill 目录 |

没有 Skill 时显示 `(none)`。`list` 只读取文件，不执行脚本，也不校验内容。

### 删除 Skill

删除从 Skill 详情页发起。执行 `list` 打开 Skill 列表页，选中条目后按 `Enter`，再选择 `Delete`。确认界面显示整个 `skills/<name>/` 目录，以及需要同步清理引用的 Node。

确认后删除 Skill 目录，并从相关配置中移除该 Skill。资源删除和引用修复全部成功后才写入；失败时所有文件保持原样。列表自动刷新，仍停在 `Skill ▸`：

```text
deleted parse_intent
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

进入后可以使用 `new`、`list`、`mcp`、`validate` 和 `exit`。

### 新建本地 Tool

`new` 创建一个本地 Tool。名称只能包含小写字母、数字和下划线，必须以字母开头；省略名称时打开输入界面。已有同名 Tool 时不覆盖：

```text
Tool ▸ new weather_query
created tool weather_query
  entry  tools/local/weather_query/tool.py
```

创建成功后停在 `Tool ▸`，并生成以下文件：

| 路径 | 作用 | 详细说明 |
|---|---|---|
| `tools/local/<name>/tool.py` | Tool 入口、输入输出 schema、权限和运行限制 | [本地 Tool](../resources/tool-py.md) |

Tool 可以包含多个 Python 文件，但入口固定为 `tool.py`。CLI 不创建 `tool.yaml` 或 README。

### 列出 Tool

`list` 打开整页列表，显示本地 Tool 的入口文件和函数名。MCP 服务器在 `MCP ▸` 中执行 `list` 查看。按 `Enter` 查看详情，并使用详情页中的 `Rename` 或 `Delete`：

```text
  weather_query

    entry         tools/local/weather_query/tool.py
    function      run
    timeout       30s
    max_retries   0
    capabilities  none

  Ctrl+R rename · Ctrl+D delete · Esc back
```

`list` 静态读取 `tool.py` 中的 `@tool` 装饰器，不执行 Tool，也不连接服务器。字段含义见[本地 Tool](../resources/tool-py.md)。MCP 服务器在 `MCP ▸` 的 `list` 中查看。

### 删除本地 Tool

删除从 Tool 详情页发起。执行 `list` 打开列表页，选中本地 Tool 后按 `Enter`，再选择 `Delete`。只删除 `tools/local/<name>/`，不会触碰 `tools/mcp/`。

确认界面列出 Tool 目录，以及需要同步清理引用的 Node。确认后删除 Tool，并从相关 Node 配置中移除它的引用。全部修改成功后输出：

```text
deleted weather_query
```

任一步失败时，Tool 和引用文件都保持原样。列表自动刷新，仍停在 `Tool ▸`。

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

MCP 为项目提供外部工具。每个 MCP 都有连接配置和发现到的工具清单；配置字段、认证引用和工具权限见 [MCP 配置](../resources/mcp-config.md)。

### 进入 MCP

MCP 只能从 Tool 进入。在 `Tool ▸` 输入 `mcp`，进入 `MCP ▸`：

```text
Tool ▸ mcp
MCP ▸
```

进入后可以使用 `add`、`discover`、`connect`、`list`、`schema`、`validate` 和 `exit`。项目根不提供 MCP 入口。

### 添加 MCP

`add [name]` 添加一个 MCP 服务器。名称只能包含小写字母、数字和下划线，必须以字母开头；省略名称时先要求输入名称。已有同名服务器时不覆盖。

随后选择连接类型：

| 类型 | 需要输入 |
|---|---|
| `remote` | HTTPS URL |
| `local` | 可执行命令与参数，在同一行输入 |

remote URL 必须以 HTTPS 开头。`add` 向导不收集请求头、认证信息或环境变量；需要 token 时，创建后按 [MCP 认证配置](../resources/mcp-config.md#认证配置)编辑 `auth.token_env`。

确认后生成 `tools/mcp/<name>/config.yaml`，状态为 `not_connected`。具体字段见 [MCP 配置](../resources/mcp-config.md)。

完整的交互示例（remote）：

```text
Tool ▸ mcp
MCP ▸ add github
  Add MCP github
  ● Remote  HTTPS endpoint
  ○ Local  spawn a local command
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
added MCP server github
  type    remote
  config  tools/mcp/github/config.yaml
  state   not_connected
  next    run `connect github`
```

完整交互示例（local，命令和参数写在同一行）：

```text
MCP ▸ add local_docs
  Add MCP local_docs
  ● Remote
  ○ Local
  ↑↓ select · Enter confirm

  Add MCP local_docs · command
  Command: npx -y @modelcontextprotocol/server-filesystem /Users/alice/docs
  Enter confirm · Esc cancel
```

省略名称时先输入名称：

```text
MCP ▸ add
  Add MCP server
  Server name: weather
  Enter confirm · Esc cancel
```

随后仍然是连接类型选择与 URL/命令输入。

### 发现与连接

MCP 有两个常用操作：

- **`connect <name>`**：完成认证与握手，确认服务器当前可用。
- **`discover <name>`**：连接服务器并读取工具名、说明、输入结构和权限信息，同步工具清单。

`discover <name>` 成功后更新 `config.yaml` 中的工具清单；新发现的工具默认关闭。发现完成后，您需要按 [MCP 权限配置](../resources/mcp-config.md#权限配置)检查每个工具，并明确配置启用状态和调用权限。

```text
MCP ▸ discover github
discovered github
  found     3 tools
  added     3
  updated   0
  disabled  3
```

`connect <name>` 需要 OAuth 时自动打开浏览器；超过 3 秒未打开时显示可点击链接。使用 token 的 MCP 通过 `auth.token_env` 引用 `trismind/config.yaml` 中同名的 `env` 配置，详见 [MCP 认证配置](../resources/mcp-config.md#认证配置)。连接成功后输出 MCP 名称和连接状态：

```text
MCP ▸ connect github
connected github
  status  connected
```

已有工具清单的服务器可以只重新连接，不必每次执行 `discover`。

### 列出和查看

`list` 打开整页列表，显示服务器名称与类型。按 `Enter` 查看地址或启动命令、连接状态、认证状态、已发现工具数和已启用工具数，并使用详情页中的 `Rename` 或 `Delete`：

```text
  github

    type      remote
    endpoint  https://mcp.github.example/mcp
    state     connected
    auth      none
    tools     3 tools
    enabled   0 tools

  Ctrl+R rename · Ctrl+D delete · Esc back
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

### 删除 MCP 服务器

删除从 MCP 详情页发起。执行 `list` 打开列表页，选中服务器后按 `Enter`，再选择 `Delete`。确认界面显示服务器目录，以及需要同步清理引用的 Node。确认后删除 `tools/mcp/<name>/`，并从 Node 的 `tools` 列表中移除服务器名及其提供的工具引用。

全部修改成功后才写入；失败时服务器目录和引用文件保持原样。列表自动刷新，仍停在 `MCP ▸`。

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

进入后可以使用 `add`、`list`、`preview`、`validate` 和 `exit`。

### 添加 Knowledge

`add [name] [source]` 添加一个知识库。名称只能包含小写字母、数字和下划线，必须以字母开头。源路径可以是 Markdown、YAML 文件，或任意目录。

知识库按**原地引用**登记：TrisMind 只记录源路径，不复制任何文件。源路径可以是项目内的相对路径，也可以是绝对路径；源目录中的变化会直接反映到检索结果里。目录中暂时没有 `.md`、`.markdown`、`.yaml` 或 `.yml` 文件时也可以登记，后续加入文件即可被检索到。

省略名称时先要求输入名称；省略源路径时要求输入项目内相对路径或项目外绝对路径。

添加时会检查源路径是否存在，然后创建 `knowledge/<name>/retrieval.yaml`，写入来源信息和默认检索参数。

```text
project ▸ knowledge
Knowledge ▸ add travel_guides ./source/guides
added Knowledge travel_guides
  source      source/guides
  files       18 files · 1.2 MB
  format      markdown, yaml
  config      knowledge/travel_guides/retrieval.yaml
```

源路径位于项目外时写法相同，只是显示为绝对路径：

```text
Knowledge ▸ add rust /Users/alice/shared/rust-learn
added Knowledge rust
  source      /Users/alice/shared/rust-learn
  files       42 files · 3.6 MB
  format      markdown
  config      knowledge/rust/retrieval.yaml
```

添加后可以直接验证检索：

```text
Knowledge ▸ preview rust --query "ownership"
```

`preview` 会显示命中的源文件和行号，例如：

```text
    /Users/alice/shared/rust-learn/src/ownership.md:12-24  score=0.82
      Rust ownership means each value has exactly one owner.
```

名称已存在时不覆盖。任何一步失败时，不创建 Knowledge 目录。

### 列出 Knowledge

`list` 打开整页列表，显示知识库名称、文件数量和格式。按 `Enter` 查看源路径和最后修改时间，并使用详情页中的 `Rename` 或 `Delete`：

```text
  travel_guides

    files      18 files · 1.2 MB
    format     markdown, yaml
    mode       hybrid
    top_k      10
    modified   2026-10-24 16:40
    path       source/guides
    config     knowledge/travel_guides/retrieval.yaml

  Ctrl+R rename · Ctrl+D delete · Esc back
```

| 字段 | 含义 |
|---|---|
| 标题行 | 后续命令使用的知识库名称 |
| `path` | 登记的源路径：项目内相对路径，或项目外绝对路径 |
| `files` | 源中可检索文件的数量与总大小 |
| `format` | CLI 检测到的可检索格式，例如 `markdown`、`yaml` |
| `mode` | 当前 Knowledge 的检索模式 |
| `top_k` | 初步召回的候选片段数量 |
| `modified` | 可检索文件最近一次变更时间 |
| `config` | 当前 Knowledge 的独立检索配置 |

列表不执行检索，也不修改文件。

### 预览检索

`preview <name>` 用来确认检索配置是否有效。不带查询时展示代表性片段；带 `--query` 时展示命中片段、来源文件、行号和相关度。查询含空格时用引号包裹。

```text
Knowledge ▸ preview travel_guides --query "东京交通"

    source/guides/tokyo.md:42-58  score=0.91
      东京地铁使用 Suica 或 PASMO 进站……

    source/guides/transport.md:10-21  score=0.84
      高峰时段建议避开山手线……
```

`preview` 只执行检索，不调用模型，不修改文件。

### 删除 Knowledge

删除从 Knowledge 详情页发起。执行 `list` 打开列表页，选中条目后按 `Enter`，再选择 `Delete`。确认界面显示源路径、`knowledge/<name>/retrieval.yaml`，以及需要同步清理引用的 Node。

确认后删除该 Knowledge 目录并移除相关引用，**不会删除配置中 `sources[].path` 指向的源文件或目录**。所有修改成功后才写入；失败时文件保持原样。列表自动刷新，仍停在 `Knowledge ▸`。

### 退出 Knowledge

`exit` 回到 `project ▸`：

```text
Knowledge ▸ exit
project ▸
```

## Instructions

Instructions 管理 Manager Agent 使用的项目级指令文件 `instructions/system.md`。Ability 和 Node 的指令分别在各自 YAML 的 `instructions` 字段中维护。

### 进入 Instructions

在 `project ▸` 输入 `instructions`，进入 `Instructions ▸`：

```text
project ▸ instructions
Instructions ▸
```

进入后可以使用 `list`、`validate` 和 `exit`。

### 列出 Instructions

`list` 显示 Instructions 名称、路径和文件大小：

```text
Instructions ▸ list

    system
      path  instructions/system.md
      size  2.1 KB

```

| 字段 | 含义 |
|---|---|
| 标题行 | Instructions 名称 |
| `path` | 文件位置 |
| `size` | 文件大小 |

`list` 只读取文件信息。

### 编辑 Instructions

Instructions 页面不新建或删除文件。输入 `ide instructions` 打开项目级指令；目标支持 `Tab` 补全，并显示在命令提示区：

```text
Instructions ▸ ide instructions
opening  instructions/system.md
opened   instructions
```

`opening` 和 `opened` 按顺序逐行显示。编辑器打开后，提示符仍是 `Instructions ▸`。

### 退出 Instructions

`exit` 回到 `project ▸`：

```text
Instructions ▸ exit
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

      key                                   value
      capabilities.agent.plan               allow
      capabilities.external.delete          deny
      capabilities.knowledge.read           allow
      capabilities.sandbox.execute           deny
      capabilities.ticket.create             user_confirm
      capabilities.user.ask                  allow
      capabilities.web.read                  user_confirm
      capabilities.workspace.delete          deny
      capabilities.workspace.read            allow
      capabilities.workspace.write           user_confirm
      default                                user_confirm
      network.allow_hosts                    api.github.com, docs.github.com, github.com, anthropic.com
      network.default                        deny
      network.deny_hosts                     169.254.169.254, localhost, 127.0.0.1
```

| 字段 | 含义 |
|---|---|
| `key` | 权限项的点号路径 |
| `value` | 当前的权限值；裁决字段使用 `allow`、`user_confirm`、`deny` 或 `auto` |

列表按 key 排序，只读取文件，不修改任何配置。

### 查看策略项

`get <key>` 只显示一项：

```text
Policy ▸ get capabilities.web.read
▸  capabilities.web.read  user_confirm
```

`key` 使用点号表示 YAML 层级，例如 `capabilities.web.read`、`network.default`。`get` 支持 `Tab` 补全已有 key。Policy 的字段结构和 capability 名称见 [policy.yaml](../resources/policy-yaml.md)。

### 修改策略项

`set <key> <value>` 修改已有的标量项，例如默认裁决或某项 capability。主机列表等数组字段使用 IDE 编辑。

value 的允许范围由 [policy.yaml](../resources/policy-yaml.md) 中对应字段决定。裁决值可以使用 `allow`、`user_confirm`、`deny` 或 `auto`。`set` 支持 `Tab` 补全已有 key。

写入前先校验修改后的完整 Policy；失败时原文件保持不变。成功后显示修改前后的值，并输出校验结果：

```text
Policy ▸ set capabilities.web.read allow
updated capabilities.web.read
  before      user_confirm
  after       allow
  validation  successful
```

### 退出 Policy

`exit` 回到 `project ▸`：

```text
Policy ▸ exit
project ▸
```

## Config

Config 是项目的主配置，包含项目身份、模型档位、Manager Agent 模型、运行默认值和安全凭据引用。具体字段见 [config.yaml](../resources/config-yaml.md)。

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

      key                                     value
      env.BING_API_KEY                        ${local_secure_store:BING_API_KEY}
      env.WEATHER_API_KEY                     ${local_secure_store:WEATHER_API_KEY}
      main_agent.model.model                  claude-opus-4-8
      main_agent.model.provider               anthropic
      metadata.description                    旅游攻略生成器：按目的地与偏好生成可执行的逐日行程。
      metadata.display_name                   旅游攻略生成器
      metadata.name                           travel_guide_agent
      model_tiers.advanced.max_output_tokens  16000
      model_tiers.advanced.model              claude-opus-4-8
      model_tiers.advanced.provider           anthropic
      model_tiers.fast.max_output_tokens      4000
      model_tiers.fast.model                  claude-haiku-4-5
      model_tiers.fast.provider               anthropic
      model_tiers.normal.max_output_tokens    8000
      model_tiers.normal.model                claude-sonnet-4-6
      model_tiers.normal.provider             anthropic
      run.default_ability                     main
      run.default_capability_tier             advanced
      run.default_plan_control                none
      run.default_workspace_mode              versioned
      run.limits.max_duration                 30m
      run.limits.max_tool_calls               50
```

| 字段 | 含义 |
|---|---|
| `key` | 配置项的点号路径 |
| `value` | 当前值 |

列表按 key 排序，只读取文件。

### 查看配置项

`get <key>` 只显示一项：

```text
Config ▸ get metadata.name
▸  metadata.name  travel_guide_agent
```

`key` 使用点号表示 YAML 层级，例如 `metadata.name`、`run.default_ability`。`get` 支持 `Tab` 补全已有 key。字段结构和允许值见 [config.yaml](../resources/config-yaml.md)。

### 修改配置项

`set <key> <value>` 修改已有的标量字段，例如项目说明、默认 Ability 或运行限制。`set` 不创建规范外字段，也不用于整体替换列表或映射；这类修改使用 IDE 编辑完整文件。`set` 支持 `Tab` 补全已有 key。含空格的字符串使用引号包裹。

写入前，TrisMind 按 [config.yaml](../resources/config-yaml.md) 校验修改后的完整配置。失败时输出与 [`validate`](4-4-project-commands.md#校验输出) 相同的错误块，原文件保持不变。成功后显示 key、修改后的值和校验状态：

```text
Config ▸ set metadata.description "旅行规划助手"
updated metadata.description
  before      旅行助手
  after       旅行规划助手
  validation  successful
```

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
