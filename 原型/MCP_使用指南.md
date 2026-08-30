# MCP 使用指南（DevKit）

DevKit 复刻了 Claude Code 的 MCP 命令，放在 `/tool mcp` 下（**不带 `claude` 前缀**，直接 `add`/`list`/`discover` 等）。
每个 MCP 一个独立文件夹：`tools/mcp/<name>/config.yaml`，里面配置该 server 的工具、env、参数与**每工具权限**。

---

## 0. 启动

```bash
cd 原型
python devkit_v04.py
```

进入 TUI 后先打开一个项目（示例用自带 demo）：

```
/open travel-ppt-agent
```

> 之后所有 `/tool mcp ...` 命令都在这个项目上下文里执行。
> 打开 MCP 页后可以省略 `/tool mcp` 前缀，直接敲 `list`、`discover github` 等（下文命令都写全，照抄即可）。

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

> **权限与启用不再有独立命令**：旧版的 `perm`/`show`/`test`/`ide`/`reload`/`reset`/`logs` 已移除。工具的**启用**（`enabled`）与**权限**（`control`）改为直接编辑 `tools/mcp/<name>/config.yaml`，改完跑 `/sync mcp` 生效；连接与鉴权统一走 `connect`。

---

## 2. 三种权限值（每工具）

| 值 | 含义 |
|---|---|
| `auto_permissions` | 自动放行，不打断 |
| `user_confirm` | 每次调用都要用户确认 |
| `deny` | 禁止调用 |

权限写在配置的两个地方，**改配置时两处保持一致**：
- `permissions:` 映射（概览）
- `tools.<tool>.control`（**权威字段**，运行时以它为准）

---

## 3. 设置权限与启用工具：改配置 + `/sync mcp`

权限控制现在走"编辑配置文件"这条路（不再有 `perm` 命令）：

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
# 1) 看已装的 MCP
/tool mcp list

# 2) 探测 github 暴露的工具（写入配置，enabled: false）
/tool mcp discover github

# 3) 编辑 tools/mcp/github/config.yaml：
#    把要用的工具 enabled 改 true，按需设 control 权限，同步 permissions 映射

# 4) 认证并连接（校验配置 + 鉴权 + 握手）
/tool mcp connect github

# 5) 看某工具的能力/方法/权限
/tool mcp schema github github.search_repos

# 6) 重新生成装配（只把 enabled 工具生成进去）
/sync mcp
```

---

## 5. 新增一个 MCP（可选练习）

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

新增后：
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

- 改完配置跑 `/sync mcp` 让改动生效；`permissions:` 和 `tools.<tool>.control` 两处请保持一致（运行时以 `control` 为准）。
- 旧的扁平布局 `tools/mcp/<name>.yaml` 仍可读（兼容），但新建一律走文件夹布局。

