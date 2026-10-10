# MCP 使用与设计（DevKit）

> ## ✅ MCP 可用版 · 优先使用本文档
> 本文档是 **MCP 功能的唯一收敛入口**（使用流程 + 设计说明合一）。
> 当前 MCP 命令面已定稿并通过 headless 测试（`test_devkit_scope`），**开发者接入 MCP 请优先照本文档操作**，不要参考散落在旧 commit / 代码注释里的过时命令（`perm`/`show`/`test`/`ide`/`reload`/`reset`/`logs` 均已移除）。
>
> **一句话流程**：`add` 注册 → `discover` 探测工具 → 编辑 `config.yaml` 启用+设权限 → `connect` 认证连接 → `/sync mcp` 生成装配。

---

## 目录

- [第一部分 · 使用流程](#第一部分--使用流程)
  - [0. 启动与打开项目](#0-启动与打开项目)
  - [1. 命令总览](#1-命令总览)
  - [2. 三种权限值](#2-三种权限值)
  - [3. 启用工具与设权限：改配置 + /sync mcp](#3-启用工具与设权限改配置--sync-mcp)
  - [4. 完整样例：照着走一遍](#4-完整样例照着走一遍)
  - [5. 新增一个 MCP](#5-新增一个-mcp)
  - [6. 配置文件长什么样](#6-配置文件长什么样)
- [第二部分 · 设计说明](#第二部分--设计说明)
  - [7. 命令面设计（为什么是这几个命令）](#7-命令面设计为什么是这几个命令)
  - [8. 每 MCP 一个文件夹（布局与兼容）](#8-每-mcp-一个文件夹布局与兼容)
  - [9. connect 的状态机](#9-connect-的状态机)
  - [10. 权限双写与运行时裁决](#10-权限双写与运行时裁决)
  - [11. 已移除命令与迁移指引](#11-已移除命令与迁移指引)

---

# 第一部分 · 使用流程

## 0. 启动与打开项目

```bash
cd 原型
python devkit_v04.py
```

进入 TUI 后先打开一个项目（示例用自带 demo，它自带 `github`(remote) 与 `local_docs`(local) 两个 MCP）：

```
/open travel-ppt-agent
```

> 之后所有 `/tool mcp ...` 命令都在这个项目上下文里执行。
> 进入 `tool → mcp` 页后可以省略 `/tool mcp` 前缀，**直接敲 `list`、`discover github`、`connect github`**（下文样例都写全，照抄即可）。

---

## 1. 命令总览

进入 MCP 页看帮助：

```
/tool mcp
```

| 命令 | 作用 |
|---|---|
| `add <name> [url\|-- cmd]` | 注册 MCP server（远程/本地） |
| `add-json <name> '<json>'` | 用 JSON 定义注册（复刻 `claude mcp add-json`） |
| `discover <name>` | 探测 server 暴露的工具，写进配置（`enabled: false`） |
| `connect <name>` | 认证并连接 server（校验配置+鉴权+握手，落 `authenticated`/`status`） |
| `list` | 列出已装 server + 工具 + 配置路径 |
| `schema <name> <tool>` | 查看某工具的能力/方法/权限 |
| `remove <name>` | 移除 server |

对齐 Claude Code 的 flag（都放在 name 前）：
`--transport stdio|sse|http`、`--scope local|project|user`、`--env K=V`（可重复）、`--header "K: V"`、`--` 之后是本地 server 的启动命令。

> **权限与启用不再有独立命令**：`perm`/`show`/`test`/`ide`/`reload`/`reset`/`logs` 已移除。工具的**启用**（`enabled`）与**权限**（`control`）改为直接编辑 `tools/mcp/<name>/config.yaml`，改完跑 `/sync mcp` 生效；连接与鉴权统一走 `connect`。

---

## 2. 三种权限值

| 值 | 含义 |
|---|---|
| `auto_permissions` | 自动放行，不打断 |
| `user_confirm` | 每次调用都要用户确认 |
| `deny` | 禁止调用 |

权限写在配置的两个地方，**改配置时两处保持一致**：
- `permissions:` 映射（概览）
- `tools.<tool>.control`（**权威字段**，运行时以它为准）

---

## 3. 启用工具与设权限：改配置 + /sync mcp

权限控制走"编辑配置文件"这条路（不再有 `perm` 命令）：

1. 用编辑器打开 `tools/mcp/<name>/config.yaml`
2. 改 `tools.<tool>.enabled`（`true` 才暴露给运行时）与 `tools.<tool>.control`（权限），并同步 `permissions:` 映射
3. 跑 `/sync mcp` 让生成的装配文件生效

例：把 github 的 `create_issue` 收紧为禁止调用、`search_repos` 改成每次确认：

```yaml
permissions:
  github.search_repos: user_confirm   # ← 改这里
  github.create_issue: deny           # ← 改这里
tools:
  github.search_repos:
    enabled: true
    control: user_confirm             # ← 权威字段，同步更新
  github.create_issue:
    enabled: true
    control: deny
```

```
/sync mcp
```

---

## 4. 完整样例：照着走一遍

在 `/open travel-ppt-agent` 之后，依次输入：

```
# 1) 看已装的 MCP（此时 github 应为 ⚠ auth required）
/tool mcp list

# 2) 探测 github 暴露的工具（写入配置，enabled: false）
/tool mcp discover github

# 3) 编辑 tools/mcp/github/config.yaml：
#    把要用的工具 enabled 改 true，按需设 control 权限，同步 permissions 映射

# 4) 认证并连接（校验配置 + 鉴权 + 握手，落 authenticated/status）
/tool mcp connect github

# 5) 再看一次 list：github 应变为 ✓ ready
/tool mcp list

# 6) 看某工具的能力/方法/权限
/tool mcp schema github github.search_repos

# 7) 重新生成装配（只把 enabled 工具生成进去）
/sync mcp
```

**预期关键输出**：
- 第 4 步 `connect` → `mcp.connected   github` + `authenticated true · status ready`
- 第 5 步 `list` → 该 server 从 `⚠ auth required` 变 `✓ ready`（最直观的验证点）

---

## 5. 新增一个 MCP

**远程（http）**：
```
/tool mcp add weather https://mcp.weather.example.com/mcp --transport http --env API_KEY=abc123
```

**本地（stdio，`--` 后是启动命令）**：
```
/tool mcp add fs --transport stdio -- npx -y @modelcontextprotocol/server-filesystem /tmp
```

**JSON 方式**：
```
/tool mcp add-json gh '{"type":"http","url":"https://mcp.gh.example.com/mcp","env":{"TOKEN":"abc"}}'
```

新增后统一收尾：
```
/tool mcp discover weather      # 探测工具（写入 enabled: false）
# 编辑 config.yaml 把要用的工具改 enabled: true、设 control 权限
/tool mcp connect weather       # 认证 + 连接
/sync mcp
```

---

## 6. 配置文件长什么样

`tools/mcp/<name>/config.yaml`（每个 MCP 一个文件夹）：

```yaml
name: github
type: remote                 # remote | local
url: https://mcp.github.example.com/mcp
auth:
  token_env: GITHUB_MCP_TOKEN
  env:
    GITHUB_TOKEN: ${local_secure_store:GITHUB_TOKEN}
permissions:                 # 概览映射
  github.search_repos: auto_permissions
  github.create_issue: user_confirm
tools:                       # discover 写入
  github.search_repos:
    enabled: true            # true 才暴露给运行时
    capabilities: [web.read]
    control: auto_permissions   # ← 权威权限字段
    methods: [GET]
  github.create_issue:
    enabled: false
    capabilities: [ticket.create]
    control: user_confirm
    methods: [POST]
```

本地（stdio）server 用 `type: local` + `command`/`args`/`cwd`：

```yaml
name: local_docs
type: local
command: node
args: ["./mcp/local-docs-server.js"]
cwd: .
auth:
  token_env: LOCAL_DOCS_MCP_TOKEN
  env:
    DOCS_ROOT: knowledge
```

- 改完配置跑 `/sync mcp` 让改动生效；`permissions:` 和 `tools.<tool>.control` 两处请保持一致（运行时以 `control` 为准）。
- 旧的扁平布局 `tools/mcp/<name>.yaml` 仍可读（兼容），但新建一律走文件夹布局。

---

# 第二部分 · 设计说明

> 这部分解释"为什么这么设计"，给需要改 MCP 代码或对齐 PRD 的人看；只想用的看第一部分即可。

## 7. 命令面设计（为什么是这几个命令）

复刻 Claude Code 的 `claude mcp` 语义，但**收敛为最小可用集**：

| 保留 | 理由 |
|---|---|
| `add` / `add-json` | 注册 server 的两条路径（命令行 flag / JSON 定义），对齐 `claude mcp add`/`add-json` |
| `discover` | server 的工具目录是运行期才知道的，探测后落到配置供开发者取舍 |
| `connect` | **一条命令完成"连上并可用"**：配置校验 → 鉴权 → 握手 → 落状态，取代旧的 test+reload+auth 三条 |
| `list` / `schema` | 只读查询：server 全量 / 单工具 |
| `remove` | 卸载 |

**设计原则**：命令只负责"注册/探测/连接/查询/卸载"这些**生命周期动作**；工具的启用与权限是**配置事实**，走"编辑 config.yaml + `/sync mcp`"，不做成命令——避免命令与配置文件两个真相源打架。

## 8. 每 MCP 一个文件夹（布局与兼容）

- 新布局：`tools/mcp/<name>/config.yaml`，一个 MCP 一个目录，未来可在同目录放该 server 的附属文件（脚本、schema 缓存等）。
- 兼容：resolver（`_mcp_config_file`）优先读 `tools/mcp/<name>/config.yaml`，只有旧扁平 `tools/mcp/<name>.yaml` 存在时回退读它；两者都不在时返回文件夹路径，**新写一律落文件夹布局**。
- 迁移无强制：旧扁平文件能继续跑，但建议逐步迁到文件夹。

## 9. connect 的状态机

`connect <name>` 依次做：

1. `_find_mcp` 确认 server 已注册（否则引导 `add`）
2. 配置存在性检查（否则引导 `add`）
3. `_validate_editor_file` 校验 config（type/url/command/tools 等）——失败则报 `mcp.connect.config_invalid`，引导**编辑配置后重连**
4. 解析 `auth.token_env`：环境变量存在与否都不阻断（原型阶段 `missing (prototype: 不阻断)`）
5. 握手（模拟），统计 `enabled` 工具数
6. **落状态**：`m["authenticated"]=True`、`m["status"]="ready"`、`m["last_connect"]=<时间>`

`list` 与 `/doctor` 依据 `authenticated` 展示 `✓ ready` / `⚠ auth required`——所以"connect 后 list 变绿"是设计上的可见反馈。

## 10. 权限双写与运行时裁决

权限存在两处：
- `permissions:` 映射——人读的概览
- `tools.<tool>.control`——**权威字段**

运行时裁决以 `tools.<tool>.control` 为准（`permissions:` 只是概览）。之所以留双写：概览映射方便一眼看全，逐工具 `control` 方便精确控制。**编辑时务必两处一致**，`/sync mcp` 生成装配时以 `control` 为源。

三态：`auto_permissions`（放行）/ `user_confirm`（每次确认）/ `deny`（禁止）。

## 11. 已移除命令与迁移指引

| 旧命令 | 现在怎么做 |
|---|---|
| `perm <name> [tool] [值]` | 编辑 `config.yaml` 的 `control` + `/sync mcp` |
| `show <name>` / `status` / `get` | `list`（全量）或直接看 `config.yaml` |
| `test <name>` | `connect <name>`（连接+握手）；工具能力看 `schema` |
| `ide <name>` / `edit` | 直接用编辑器打开 `tools/mcp/<name>/config.yaml` |
| `reload <name>` | `connect <name>`（重连即重新校验+握手） |
| `reset <name>` | 手动改回 `config.yaml`（不再有一键重置） |
| `logs <name>` | 原型阶段无独立日志命令 |
| `enable` / `disable` | 编辑 `config.yaml` 的 `enabled` + `/sync mcp` |

在 MCP 页敲这些已移除命令，会得到 `mcp.command.removed` 提示，并引导到 `connect` / `schema` / `/sync mcp`。
