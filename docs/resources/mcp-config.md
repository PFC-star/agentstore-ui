# MCP 配置

MCP 用于把外部能力接入 Agent 项目。例如，GitHub MCP 可以提供仓库查询和 Issue 创建工具，本地文件 MCP 可以提供指定目录的文件工具。每个 MCP 的配置文件位于：

```text
tools/mcp/<mcp_name>/config.yaml
```

这个文件只描述 MCP 的静态配置，包括名称、连接字段、认证引用、工具清单、工具权限和超时设置。本页逐项解释这些字段的含义和填写规则；添加、发现、连接和删除 MCP 的操作步骤统一见 [MCP 命令](../cli/4-5-resource-commands.md#mcp)。

## 配置结构

使用 [`add`](../cli/4-5-resource-commands.md#添加-mcp) 添加 MCP 时，CLI 会根据您输入的名称和连接信息生成 `config.yaml`，因此通常不需要手动填写名称和连接字段。如果 MCP 的地址或启动命令发生变化，您也可以在 IDE 中修改对应字段。

例如，添加一个名为 `github` 的远程 MCP 后，生成的最简配置如下：

```yaml
name: github
type: remote
url: https://mcp.github.example.com/mcp
```

连接不需要认证时，这份配置已经包含使用 MCP 所需的连接信息。需要认证、工具权限或自定义超时时，再添加对应字段。

`config.yaml` 支持以下顶层字段：

| 字段 | 是否必填 | 写入方式 | 说明 |
|---|---:|---|---|
| [`name`](#连接字段) | 是 | `add` 自动写入 | MCP 在项目中的名称，必须与所在目录名一致 |
| [`type`](#连接字段) | 是 | `add` 自动写入 | 连接类型：`remote` 或 `local` |
| [`url`](#远程-mcp) | remote 必填 | `add` 自动写入 | 远程 MCP 的 HTTPS 接口地址 |
| [`command`](#本地-mcp) | local 必填 | `add` 自动写入 | 本机用于启动 MCP 的可执行程序 |
| [`args`](#本地-mcp) | local 可选 | `add` 自动写入 | 按顺序传给启动程序的参数列表 |
| [`auth`](#认证配置) | 按需 | 需要 token 时由您添加 | MCP 使用的 token 引用或临时明文 token |
| [`tools`](#发现并登记工具) | 发现工具后出现 | `discover` 自动写入工具名称；权限由您填写 | MCP 提供的工具及其启用状态和权限 |
| [`timeout`](#超时配置) | 可选 | 需要覆盖默认超时时由您添加 | 连接和单次工具调用的超时时间 |

MCP 名称遵循项目统一的[名称规则](index.md#名称规则)。例如目录为 `tools/mcp/github/` 时，配置必须写 `name: github`。

## 连接字段

`type` 决定其余连接字段应采用哪一种结构。`remote` 和 `local` 只能选择一个，两种结构的专用字段不能混用。

这些字段由 `add` 根据您在命令界面中的选择自动写入。通常不需要直接编辑；需要更换远程地址或本地启动方式时，可以修改对应字段并重新连接 MCP。

### 远程 MCP

`remote` 表示 MCP 已经运行在远程环境中，TrisMind 通过 HTTPS 地址连接。适合云端服务、团队共享服务或由第三方托管的 MCP。

远程配置必须填写 `url`：

```yaml
name: github
type: remote
url: https://mcp.github.example.com/mcp
```

`url` 必须以 `https://` 开头，并指向 MCP 接口地址。remote 配置不填写 `command` 和 `args`。

### 本地 MCP

`local` 表示 MCP 由 TrisMind 在本机启动。适合本地文件访问、项目自带脚本或只在开发机器上运行的 MCP。

本地配置必须填写 `command`，需要参数时再填写 `args`：

```yaml
name: local_docs
type: local
command: npx
args:
  - -y
  - '@modelcontextprotocol/server-filesystem'
  - /Users/alice/docs
```

`command` 只填写可执行程序，例如 `npx`、`node` 或 `python`。`args` 中每一项表示一个独立参数，排列顺序与程序接收参数的顺序一致。没有参数时可以省略 `args` 或写成 `args: []`。local 配置不填写 `url`。

## 认证配置

`add` 不要求输入认证信息。不需要认证的 MCP 可以省略 `auth`；需要 token 时，请在生成的 `config.yaml` 中添加 `auth`，并选择以下一种字段：

| 字段 | 说明 |
|---|---|
| `token_env` | 环境变量名称；运行时读取 `trismind/config.yaml` 中同名的 `env` 配置 |
| `token` | 直接写入 token 明文；只适合不会提交或共享的临时配置 |

`token_env` 和 `token` 只填写一个。推荐使用 `token_env`，让项目中的凭据统一由 `trismind/config.yaml` 管理。

例如，先在项目 Config 中定义 `GITHUB_TOKEN`：

```yaml
# trismind/config.yaml
env:
  GITHUB_TOKEN: ${local_secure_store:GITHUB_TOKEN}
```

然后在 MCP 配置中引用这个名称：

```yaml
auth:
  token_env: GITHUB_TOKEN
```

`token_env` 的值必须与 Config 中的 env key 完全一致。Config 的完整写法见 [config.yaml 的 env 字段](config-yaml.md#env)。

直接填写 token 时使用：

```yaml
auth:
  token: ghp_example_token
```

明文 token 会保存在项目文件中，可能随版本控制或项目包一同传播，因此不建议用于需要提交或共享的项目。

## 发现并登记工具

`tools` 是一个以工具名称为 key 的对象，用于保存该 MCP 向项目提供的工具。工具名称由 MCP 定义，例如 `github.search_repos`；这个名称也是 Node 引用工具时使用的名称，因此不需要也不应手动改写。

执行 [`discover <name>`](../cli/4-5-resource-commands.md#发现与连接) 后，CLI 会自动写入工具名称并将工具保持关闭，配置如下：

```yaml
tools:
  github.search_repos:
    enabled: false
    capabilities: []
    control: null
  github.create_issue:
    enabled: false
    capabilities: []
    control: null
```

每个工具包含以下字段：

| 字段 | 是否必填 | 写入方式 | 说明 |
|---|---:|---|---|
| `enabled` | 是 | `discover` 自动写为 `false`；审核后由您修改 | 是否向 Agent 提供这个工具 |
| `capabilities` | 启用前必填 | 由您填写 | 工具执行时需要的能力列表；详细规则见[权限配置](#权限配置) |
| `control` | 启用前必填 | 由您填写 | 工具调用时的权限裁决；三个可选值详见[权限配置](#权限配置) |

## 权限配置

您需要检查每个工具的用途，为需要使用的工具填写 `capabilities` 和 `control`，再把 `enabled` 改为 `true`。没有完成权限配置的工具应保持关闭。

`capabilities` 表示工具可能执行的受控操作。例如，只读取网络内容的工具需要 `web.read`，创建外部工单的工具需要 `ticket.create`。每项 capability 已经包含操作类型，工具配置中不需要另设 HTTP 请求方法。可配置的能力名称、适用场景和项目级裁决规则见 [Policy 的能力权限](policy-yaml.md#能力权限)。

只读仓库搜索可以配置为：

```yaml
github.search_repos:
  enabled: true
  capabilities:
    - web.read
  control: allow
```

创建 Issue 会修改外部系统，通常需要用户确认：

```yaml
github.create_issue:
  enabled: true
  capabilities:
    - ticket.create
  control: user_confirm
```

`control` 的三个值分别表示：

- `allow`：工具可以直接执行；
- `user_confirm`：每次调用前必须取得用户确认；
- `deny`：禁止调用，即使 `enabled` 为 `true` 也不会执行。

工具权限不能突破项目 Policy。项目 Policy 拒绝某项 capability 时，MCP 工具不能通过更宽松的 `control` 放行。能力名称、裁决规则和项目级限制见 [policy.yaml 的能力权限](policy-yaml.md#能力权限)。

## 超时配置

省略 `timeout` 时，MCP 使用 TrisMind 的默认超时时间。需要覆盖默认值时，请在 `config.yaml` 中添加 `timeout`，分别限制连接和工具调用的最长等待时间：

```yaml
timeout:
  connect_sec: 10
  tool_sec: 60
```

| 字段 | 说明 |
|---|---|
| `connect_sec` | 建立连接和完成握手的最长等待秒数，必须是大于 0 的整数 |
| `tool_sec` | 单次工具调用的最长等待秒数，必须是大于 0 的整数 |

只有在 MCP 正常工作但确实需要更长处理时间时才提高 `tool_sec`；连接持续超时应先检查地址、命令和认证配置。

## 完整示例

下面是一个已经完成认证和工具权限配置的远程 GitHub MCP：

```yaml
name: github
type: remote
url: https://mcp.github.example.com/mcp

auth:
  token_env: GITHUB_TOKEN

tools:
  github.search_repos:
    enabled: true
    capabilities:
      - web.read
    control: allow
  github.create_issue:
    enabled: true
    capabilities:
      - ticket.create
    control: user_confirm

timeout:
  connect_sec: 10
  tool_sec: 60
```
