# policy.yaml

`trismind/policy.yaml` 是项目的权限配置。它规定 Agent 可以执行哪些操作、哪些操作需要先取得您的确认、哪些操作始终禁止，并限制项目能够访问的网络主机。

Policy 对整个项目生效。Ability、Node、本地 Tool 和 MCP Tool 可以声明自己需要某项能力，但不能获得比 Policy 更宽松的权限。例如，Policy 禁止 `ticket.create` 时，MCP Tool 即使配置为直接执行，也不能创建外部工单。

## 项目模板中的配置

项目模板会创建 `trismind/policy.yaml`。下面以旅游攻略 Agent 为例：读取知识和工作区内容可以直接执行，写入工作区或读取互联网前需要确认，删除和执行代码默认禁止。

```yaml
default: user_confirm

capabilities:
  agent.plan: allow
  user.ask: allow
  knowledge.read: allow
  workspace.read: allow
  workspace.write: user_confirm
  workspace.delete: deny
  web.read: user_confirm
  ticket.create: user_confirm
  sandbox.execute: deny
  external.delete: deny

network:
  default: deny
  allow_hosts:
    - api.github.com
    - docs.github.com
    - github.com
    - anthropic.com
  deny_hosts:
    - 169.254.169.254
    - localhost
    - 127.0.0.1
```

您可以根据项目需要调整这些规则。建议从严格权限开始，只放宽 Agent 完成任务确实需要的操作。

## 配置结构

`policy.yaml` 包含以下顶层字段：

| 字段 | 类型 | 是否必填 | 写入方式 | 说明 |
|---|---|---:|---|---|
| [`default`](#默认裁决) | string | 是 | 模板自动写入，可由您修改 | 未单独列出的 capability 使用的裁决值 |
| [`capabilities`](#能力权限) | mapping | 是 | 模板写入基础能力，按项目需要由您修改 | 每项受控能力及其裁决值 |
| [`network`](#网络边界) | mapping | 是 | 模板写入安全默认值，按项目需要由您修改 | 可访问和禁止访问的网络主机 |

三个顶层字段共同决定运行权限。`default` 处理未单独配置的能力，`capabilities` 处理具体操作，`network` 进一步限制网络访问的目标主机。

## 裁决值

Policy 中的权限裁决支持以下四个值：

| 值 | 运行时效果 | 适用场景 |
|---|---|---|
| `allow` | 操作可以直接执行，不再单独询问 | 低风险且是项目正常运行所必需的操作 |
| `user_confirm` | 执行前说明将要进行的操作，并等待您确认 | 写入文件、访问网络、修改外部系统等有副作用或涉及外部数据的操作 |
| `deny` | 操作被拒绝，不显示放行选项 | 删除数据、执行代码或项目明确不应使用的能力 |
| `auto` | 平台根据操作风险、运行环境和当前上下文决定使用 `allow`、`user_confirm` 或 `deny` | 希望使用平台安全策略动态裁决，而不是固定一种处理方式 |

请完整填写 `user_confirm`，不要简写为 `ask` 或 `confirm`。`auto` 不是直接执行许可；平台会先把它解析为一个明确裁决，再按该裁决继续处理操作。

## 默认裁决

`default` 用于处理 `capabilities` 中没有单独列出的能力。例如：

```yaml
default: user_confirm
```

当 Tool 声明了一个有效 capability，但项目没有为该能力配置单独规则时，运行时采用 `default`。建议使用 `user_confirm` 或 `deny`，避免新加入的工具因为缺少明确规则而直接执行。

`default` 不会覆盖已有的 capability 规则。例如，`workspace.delete` 已配置为 `deny` 时，不会因为 `default: user_confirm` 而允许用户临时放行。

如果希望未单独配置的 capability 由平台根据风险和运行环境决定，可以使用：

```yaml
default: auto
```

## 能力权限

`capabilities` 是“能力名称到裁决值”的映射。能力名称由多个小写单词和点号组成：点号前表示操作对象，点号后表示动作。例如，`workspace.write` 表示写入 Agent 的运行工作区，`web.read` 表示从互联网读取内容。

下面列出当前资源体系使用的 capability：

| capability | 控制的操作 | 常用裁决 | 说明 |
|---|---|---|---|
| `agent.plan` | Agent 制定和调整任务计划 | `allow` | 只影响 Agent 内部的任务组织，不直接修改文件或外部系统 |
| `user.ask` | Agent 向用户询问缺失信息或请求确认 | `allow` | 用于补充完成任务所需的信息 |
| `knowledge.read` | 检索项目登记的 Knowledge | `allow` | 只读取已配置的知识来源，不代表可以访问任意网络地址 |
| `workspace.read` | 读取 Agent 当前运行工作区中的文件 | `allow` | 允许检查用户提供的文件和已有运行产物 |
| `workspace.write` | 在运行工作区中创建或修改文件 | `user_confirm` | 可能改变用户文件或生成新产物，通常应先确认 |
| `workspace.delete` | 删除运行工作区中的文件 | `deny` | 删除可能无法恢复，建议默认禁止 |
| `web.read` | 通过网络读取网页或 API 数据 | `user_confirm` | 还必须同时通过 [`network`](#网络边界) 的目标主机检查 |
| `ticket.create` | 在外部工单或 Issue 系统中创建内容 | `user_confirm` | 会修改外部系统，执行前应说明目标和内容 |
| `sandbox.execute` | 在受控运行环境中执行命令或代码 | `deny` | 可能运行项目提供的脚本或第三方程序，除非业务确实需要，否则保持禁止 |
| `external.delete` | 删除项目外部系统中的资源 | `deny` | 包括删除远程工单、云端文件或其它外部对象 |

只使用产品规范中已经定义的 capability。为 Tool 或 MCP 填写权限时，应选择最准确、范围最小的能力；一个工具涉及多种受控操作时，需要列出全部能力。

例如，一个只读取 GitHub 仓库信息的 MCP Tool 可以声明：

```yaml
capabilities:
  - web.read
```

一个既读取仓库信息又创建 Issue 的工具需要同时声明：

```yaml
capabilities:
  - web.read
  - ticket.create
```

MCP Tool 如何填写 capability 和自身调用控制，见 [MCP 权限配置](mcp-config.md#权限配置)。本地 Tool 的 capability 配置将在[本地 Tool](tool-py.md)中说明。

## 网络边界

`network` 只对网络访问生效。一个网络操作除了需要相应 capability，还必须通过目标主机检查。

| 字段 | 类型 | 是否必填 | 说明 |
|---|---|---:|---|
| [`network.default`](#网络边界) | string | 是 | 目标主机既不在允许列表也不在拒绝列表时使用的裁决值 |
| [`network.allow_hosts`](#网络边界) | list[string] | 是 | 项目可以访问的主机名列表 |
| [`network.deny_hosts`](#网络边界) | list[string] | 是 | 项目始终禁止访问的主机名列表；优先于允许列表 |

`allow_hosts` 和 `deny_hosts` 只填写主机名，不填写协议、端口、路径或查询参数。例如：

```yaml
network:
  default: deny
  allow_hosts:
    - api.github.com
    - docs.github.com
  deny_hosts:
    - localhost
    - 127.0.0.1
```

`api.github.com` 是有效主机名；`https://api.github.com/repos` 是完整 URL，不能写入主机列表。

目标主机在 `deny_hosts` 中时直接拒绝。目标主机在 `allow_hosts` 中时继续检查 capability。两个列表都没有包含该主机时，使用 `network.default`；该字段也可以设置为 `auto`，由平台根据目标地址和当前运行环境决定是否允许、请求确认或拒绝。

建议默认拒绝本机回环地址和云环境元数据地址，例如 `localhost`、`127.0.0.1` 和 `169.254.169.254`，避免外部工具访问不应暴露的本机或运行环境服务。

## 最终权限怎样确定

一次操作可能同时受到多层规则约束：

1. Policy 中该 capability 的裁决；未单独配置时使用 `default`。
2. 网络操作的目标主机裁决。
3. 本地 Tool 或 MCP Tool 自身的调用控制。

平台先将每个 `auto` 解析为 `allow`、`user_confirm` 或 `deny`，再采用最严格的结果：`deny` 高于 `user_confirm`，`user_confirm` 高于 `allow`。任何一层为 `deny`，操作都会被拒绝；没有 `deny` 但至少一层为 `user_confirm`，操作会在执行前请求确认；只有所有相关规则都是 `allow`，操作才会直接执行。

| Policy capability | Tool 或 MCP control | 最终结果 |
|---|---|---|
| `allow` | `allow` | 直接执行 |
| `allow` | `user_confirm` | 请求确认 |
| `user_confirm` | `allow` | 请求确认 |
| `deny` | `allow` | 拒绝执行 |
| `auto` | `allow` | 由平台解析 `auto` 后确定 |

当 Policy capability 或 `network.default` 使用 `auto` 时，最终结果取决于平台对本次操作的风险判断。例如，同一个网络读取操作可能在访问公开文档时直接允许，在访问敏感地址时要求确认或拒绝。

## 编辑和校验

您可以使用 IDE 编辑完整的 `trismind/policy.yaml`。在 `Policy ▸` 中，`list` 用于查看当前策略，`get <key>` 用于查看单个字段，`set <key> <value>` 用于修改已有的标量字段。完整操作方法见 [Policy 命令](../cli/4-5-resource-commands.md#policy)。

主机列表等数组字段使用 IDE 编辑。修改后执行 `validate`；校验会检查：

- 顶层字段和字段类型是否正确；
- 裁决值是否为 `allow`、`user_confirm`、`deny` 或 `auto`；
- capability 名称是否属于当前规范；
- 主机列表是否只包含主机名；

校验失败时，Policy 不应进入构建产物。CLI 修改单个字段时，会先校验修改后的完整文件；校验失败则保留原文件。
