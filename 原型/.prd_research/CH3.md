## 3. 命令面与 Scope 分层

> 本章读者：想理解产品的人读 3.1–3.3（scope 是什么、怎么切、命令怎么敲）；照着开发的人重点看 3.4 命令清单大表、3.5 输入约定、3.6 实现索引。
> 上位依据：本章描述 **DevKit 运行版（MAIN，`原型/devkit/`）的已实现当前行为**，可在 headless 下复现。与总纲 V2 §11「命令地图」冲突处，**以本章 + 代码为准**（总纲仍是扁平命令表，未反映四层 scope 收窄）。
> 唯一事实源：命令可用性由 `app.py:_cmd_available()`（app.py:134-183）裁决；scope 由 `state.current_scope` + `state.current_project` + `state.run_state` 三者共同推导。

### 3.1 为什么要分 Scope：一个命令面，四种上下文

DevKit 是纯 TUI（`readchar` 逐字符读键 + 自绘 ANSI 帧，无 Textual/Rich 框架依赖）。它没有菜单、没有按钮，**唯一的操作面就是一行输入框**。为了��同一行输入在「刚打开工具」「项目里」「编辑某个 Tool」「Agent 正在跑」这些完全不同的上下文里都表意清晰、不误触，DevKit 把命令面切成四层**作用域（scope）**，每层只暴露该层有意义的命令：

| Scope | 触发条件（代码判据） | 心智：你现在在哪 | 可用 `/` 命令数 |
|---|---|---|---|
| **devkit** | `current_project is None`（隐式，无枚举值） | 工具已启动、尚未进入任何项目 | 10 |
| **project** | 有 `current_project` 且 `current_scope == "project"` | 项目已打开，可编辑源、调 run/test/submit | 21（登录+在线时 23） |
| **page** | `current_scope == "page"` | 进入了某个资源子页（Tool/Skill/Policy…） | 3（narrowed）/ 21（Editor 例外） |
| **run** | `run_state ∈ RUN_STATES` | 一次 Agent run 正在进行（含等待/审批/调试） | 7 |

> 设计原则：**命令可用性随上下文收窄，而非全量罗列**。补全下拉里灰掉的命令 = 该 scope 下真的不能执行——因为补全过滤、`/help` 展示、执行分发、拼写纠错四处复用同一个 `_cmd_available()` 门（app.py:134）。这保证「看得见的就能用」。

这四层数字是**可复现基线**（headless 探测 `_cmd_available` 全量命令得到）：devkit 10 / project 21 / page-narrowed 3 / page-Editor 21 / run 7。下面每一项都能落到代码。

### 3.2 Scope 分层模型与状态机

四层不是并列关系，而是一条**导航栈**：`devkit → project → page → run`。进入靠具体命令（`/open`、页面命令、`/run`），返回靠 `back` / `/exit` 逐层回退。注意几个反直觉但已实现的语义：

- **`/new` 不进项目**：新建只落盘源文件，仍停在 devkit，需再 `/open`（`test_devkit_scope.py:153` 断言「`/new` … stays in devkit」）。
- **page 是可嵌套栈**：`current_page` 单值，但 `page_stack`（state.py:82）支持多级（如 Node 页 → 其私有 Tool 页），`navigate_back()` 逐帧弹栈。
- **run 内 `/run` 被拒**：已在 run scope 时再敲 `/run`，回 `already in Run scope; type the prompt directly`（app.py:1227）。
- **`current_scope` 字段只存 `project/page/run` 三值**（state.py:76）；**devkit 层没有显式枚举**，靠 `current_project is None` 推导——这是一处易漂移点（见 3.7）。

```mermaid
stateDiagram-v2
    [*] --> devkit
    devkit: devkit ▸ (10 cmds)
    project: <project> ▸ (21/23 cmds)
    page: 资源页 ▸ (3 narrowed / 21 Editor)
    run: run:&lt;sess&gt; ▸ (7 cmds)

    devkit --> project: /open &lt;name｜path&gt;
    devkit --> devkit: /new（只建文件·不进入）
    devkit --> [*]: /exit（退出程序）

    project --> page: /tool /skill /policy /prompt<br/>/knowledge /workspace（直接开页）
    project --> page: /node /workflow（先弹 picker 再进页）
    project --> run: /run [flags] "prompt"
    project --> devkit: /exit｜/close（弹确认面板）

    page --> page: 裸词子命令 list/edit/new…<br/>（自环·可 push page_stack）
    page --> project: back｜/exit（navigate_back 弹一帧）

    run --> run: 裸文本=追加 prompt<br/>/mode /switch /artifacts /diff /inspect
    run --> project: /exit（弹 session Keep/Delete/Cancel）
```

> 阅读要点：**进入边**标的是命令，**返回边**标的是 `back`/`/exit`/`/close`。`/exit` 是「scope 感知」的同一个命令（`cmd_exit` handlers.py:13494），在不同层做不同事——这正是 3.3「退出漏斗」要讲的。

#### 退出层级漏斗（`/exit` 的四种行为）

`cmd_exit`（handlers.py:13494-13519）按当前 scope 分派，一个命令逐层剥壳：

```mermaid
flowchart TD
    A["用户敲 /exit 或 back"] --> B{run_state<br/>in RUN_STATES?}
    B -- 是 --> R["run 层：_begin_session_exit()<br/>弹 session 面板 Keep/Delete/Cancel<br/>【保留项目】回 project"]
    B -- 否 --> C{scope==page<br/>且非 Project?}
    C -- 是 --> P["page 层：navigate_back()<br/>回 project/上一页【不关项目】"]
    C -- 否 --> D{有 current_project?}
    D -- 是 --> Q["project 层：弹 pending_exit 面板<br/>close/cancel【关项目】回 devkit"]
    D -- 否 --> X["devkit 层：raise SystemExit(0)<br/>退出整个程序"]
```

- `back`（裸词，仅 page 层）：等价 page 层 `/exit`，只退一级不关项目（app.py:1346）。
- `/close`（handlers.py:13601）：跳过确认，直接关项目回 devkit。
- run 层 `/exit` 走 session 退出面板（保留项目上下文，便于 `/open` 后 resume）。

### 3.3 命令输入约定：何时带 `/`、何时裸词、何时是纯文本

DevKit 输入框的**第一个字符**决定一切。`detect_prefix()`（input/prefixes.py:18）把输入分成五类：

| 首字符 | 前缀类型 | 分派方法 | 语义 |
|---|---|---|---|
| `/` | slash | `_dispatch_slash`（app.py:1220） | DevKit 命令（scope 门控执行） |
| `@` | at | `_dispatch_at`（app.py:1264） | 引用文件路径（提示用法，通常嵌在 `/run @file` 里） |
| `!` | bang | `_dispatch_bang`（app.py:1276） | 一次性 bash（`! ls`，输出截前 30 行） |
| `#` | hash | `_dispatch_hash`（app.py:1293） | 写入 session memo |
| 其它 | text | `_dispatch_text`（app.py:1327） | **裸词 / 追加 prompt / 页内子命令**（随 scope 而变） |

纯文本（text）的处理**强依赖 scope**，这是最容易踩坑的地方：

```mermaid
flowchart TD
    T["输入纯文本（非 / @ ! #）"] --> S{当前 scope?}
    S -- devkit / project --> B["_try_bareword_command()<br/>裸词若匹配可用 cmd_* → 等价 /cmd<br/>（quit/q 归一为 exit）"]
    B -- 不匹配 --> BE["_emit_cmd_unavailable / 报错"]
    S -- page --> PG{哪个 page?}
    PG -- Workspace --> W["cmd_workspace(raw)"]
    PG -- Editor --> E["editor_input(raw)（模态编辑）"]
    PG -- 其它 narrowed --> PR["page_routes 分派到该页 cmd_<br/>（back/exit→navigate_back）"]
    S -- run --> RN{run_state?}
    RN -- exit 特判 --> RX["cmd_exit"]
    RN -- plan_review/paused --> RP["resolve_plan_panel_action"]
    RN -- waiting_prompt/running --> RA["append_run_prompt（追加多轮 prompt）"]
    RN -- executing --> RB["报错：本轮执行中，请等待"]
```

三条必须记住的规则：

1. **devkit / project 层：裸词即命令**。`open market-research-agent-demo`、`validate`、`run "..."` 都不用带 `/`（`_try_bareword_command` app.py:1303 复用 slash 的门控与执行）。`/help` 在非 run 层刻意去掉 `/`，暗示用户可直接裸词执行（cmd_help 注释）。
2. **run 层：只有 6+1 个命令要带 `/`，其余纯文本 = 追加 prompt**。`RUN_COMMANDS = {help, mode, artifacts, diff, exit, switch, inspect}`（app.py:34）。敲其它 `/命令`（如 `/tool`）会被拦成 `command.blocked scope=run`（app.py:1224）；敲纯文本则 `append_run_prompt` 作为下一轮 prompt。
3. **page 层：裸词 = 页内子命令，`/` 层只剩 `help/exit/ide`**。在 Tool 页敲 `list`、`edit web_search`、`validate`、`back` 都是裸词，交回 `cmd_tool` 在页内路由（app.py:1351 `page_routes`）。

> 设计原则：**「单一隐含对象」场景收敛为裸动词**。run 里隐含对象就是「当前这次运行」，所以纯文本直接进 prompt；page 里隐含对象是「当前这个资源」，所以裸词直接是它的子命令。带 `/` 反而是少数需要跳出上下文的全局动作。

命令不可用时统一走 `_emit_cmd_unavailable`（app.py:1199），给可执行的下一步而非干瘪报错：无项目→`→ new · open`；未登录→`→ login`；离线→`NETWORK_OFFLINE`；run 中→`→ exit`；在 project 里敲 `new/open/delete`→`先 exit 回到 devkit`。

### 3.4 完整命令清单（按 Scope 分组）

下表是**按 scope 实测可用**的命令全集（由 `_cmd_available` 全量探测生成，与 3.1 数字一致）。可用性标记：`✓` 可执行 · `⚿` 需登录 · `⊘` 需在线 · `→` 该层裸词即可（不必带 `/`） · 空 = 该 scope 不可用。

> 二次门控（叠加在 scope 之上，app.py:148-149）：`login_required = {submit, review, usage, quota, cost}`；`online_required = {submit, review}`。即使 scope 允许，未登录/离线仍拒。

#### devkit 层（10 条 · 项目外全局）

| 命令 | 作用 | 关键参数 | devkit |
|---|---|---|---|
| `login` / `logout` | 登录 / 登出开发者中心 | — | ✓ → |
| `new` | 建本地 Agent 项目（向导：名称→模板→路径，落盘源文件，**不自动打开**） | `<name>` | ✓ → |
| `open` | 打开最近项目或路径（进 project scope） | `<project｜path>` | ✓ → |
| `delete` | 从最近列表移除项目 | `project <name>` | ✓ → |
| `workspace` | 工作区管理（devkit 层亦可用） | `list｜show｜init…` | ✓ → |
| `version` | 显示 DevKit / Agent Core 版本 | — | ✓ → |
| `upgrade` | 检查并安装更新 | `devkit｜agent-core` | ✓ → |
| `help` | scope 感知帮助（devkit 表） | — | ✓ → |
| `exit` | **退出整个程序** | — | ✓ → |

#### project 层（21 条 · 登录+在线时 23）

| 命令 | 作用 | 关键参数 | project | 备注 |
|---|---|---|---|---|
| `init` | 交互式初始化/修复项目资产 | 模板 picker `minimal｜full｜empty` | ✓ → | 已存在文件默认 keep |
| `validate` | 校验项目/源/生成态 | `[--all｜<target>]` | ✓ → | |
| `edit` | 内置编辑器打开文件 | `<path>` | ✓ → | 进 Editor 页 |
| `ide` | 连接外部 IDE（原型 mock） | — | ✓ → | |
| `config` | 项目配置 | — | ✓ → | 取代旧 `/env` |
| `sync` | 源→`trismind/generated/**` 装配 | `[all｜agent｜tool｜mcp｜policy｜knowledge]` | ✓ → | |
| `build` | 校验+sync+发现测试+打 zip/manifest | — | ✓ → | 产物 `.trismind/builds/` |
| `prompt` | 进 Prompt 页 | — | ✓ → | 直接开页 |
| `knowledge` | 进 Knowledge 页 | `list｜add｜edit…` | ✓ → | 直接开页 |
| `skill` | 进 Skill 页 | `new｜import｜list｜edit…` | ✓ → | 直接开页 |
| `tool` | 进 Tool 页（含 MCP 子体系） | `new｜import｜list｜mcp…` | ✓ → | 直接开页 |
| `policy` | 进 Policy 页 | `show｜validate｜edit` | ✓ → | 直接开页 |
| `node` | 打开 Node（子 Agent）picker 再进页 | 无参弹 picker | ✓ → | **真实入口，非 `/agent`** |
| `workflow` | 打开 Workflow picker 再进页 | 无参弹 picker | ✓ → | |
| `workspace` | 进 Workspace 页 | `list｜show｜init｜switch…` | ✓ → | |
| `session` / `sessions` | 列/删项目 session | `list｜show｜delete` | ✓ → | |
| `test` | 管理/运行测试（原型结果为 mock） | `[--failed｜--case <id>｜new]` | ✓ → | |
| `run` | 进入 run setup（见 3.4 参数） | 见下 | ✓ → | |
| `submit` | 提交当前版本审核 | `[--bump patch｜minor｜major]` | ✓⚿⊘ → | 需登录+在线 |
| `review` | 查看审核状态 | — | ✓⚿⊘ → | 需登录+在线 |
| `help` / `exit` | 帮助 / 关项目回 devkit | — | ✓ → | |

`/run` 的参数契约（`cmd_run` handlers.py:2583，flag 放 prompt 前）：

```text
/run [--plan none|locked|editable]
     [--session new|<id>] [--workspace <id>|new]
     [--approval auto|confirm|all]
     [--capability basic|advanced|auto]
     ["<prompt>"]
```

> 已移除子命令（敲了报 `run.command.removed`，handlers.py:2596-2671）：`/run plan-*`、`/run step`、`/run from`、`/run --end`。改用 `/run --plan editable`、run 内 `/mode`、或 `/exit`。

#### page 层（narrowed 3 条 + 页内裸词子命令）

进入 9 个 narrowed 资源页（Node/Workflow/Skill/Tool/Knowledge/Policy/Prompt/MCP/Workspace）后，`/` 层**只剩 3 条**；真正的操作是**裸词子命令**：

| `/` 层可用 | 作用 | narrowed page |
|---|---|---|
| `/help` | 镜像该页自身 help | ✓ |
| `/exit` | `navigate_back` 回 project | ✓ |
| `/ide` | 连接 IDE | ✓ |

| 页内裸词子命令（示例，因页而异） | 作用 |
|---|---|
| `list` | 列出该类资源 |
| `edit <name>` / `new <name>` | 编辑 / 新建 |
| `validate` / `remove <name>` / `show <name>` | 校验 / 删除 / 查看 |
| `back` / `exit` | 回上一层（`navigate_back`） |
| `?` / `help` | 页内帮助 |

> **Editor 页例外**：内置文件编辑器保留**整套 project `/` 命令（21 条）**（app.py:157-166 注释：它是模态文件编辑器，不是命令页）。所以别把 Editor 当「对象页」。

#### run 层（7 条 · `/` 命令白名单）

| 命令 | 作用 | run | 是否可发现 |
|---|---|---|---|
| `/help` | run scope 帮助表 | ✓ | 在 help 表 |
| `/mode` | 开 Mode picker（plan/approval/capability） | ✓ | 在 help 表 |
| `/artifacts` | 列本次 run 产物 | ✓ | 在 help 表 |
| `/diff` | 打开当前 run diff | ✓ | 在 help 表 |
| `/exit` | 退出 run 回 project（弹 session 面板） | ✓ | 在 help 表 |
| `/switch` | 切 auto ↔ 专项 workflow（等价 Shift+Tab） | ✓ | **隐藏**（见 3.7） |
| `/inspect` | 运行态检视 | ✓ | **隐藏**（见 3.7） |
| 纯文本 | 追加下一轮 prompt | ✓ | — |

### 3.5 MCP 命令面（已收敛，勿写已删命令）

MCP 已并入 Tool 体系：**顶层 `/mcp` 仅留迁移提示**（`cmd_mcp` handlers.py:9087），真正入口是 **`/tool mcp <sub>`**（`_tool_mcp` handlers.py:9096）。现存七个子命令，flag 放 name 前：

| 子命令 | 作用 | 状态 |
|---|---|---|
| `add` / `add-json` | 注册 server（`type: local｜remote`）/ 从 JSON 定义注册 | ✓ |
| `discover <name>` | 探测 server 暴露工具，写入配置（`enabled: false`） | ✓ |
| `connect <name>` | 认证并连接（校验配置+鉴权+握手，落 `authenticated/status`） | ✓ |
| `list` | 列已装 server | ✓ |
| `schema <name> <tool>` | 查某工具能力/方法/权限 | ✓ |
| `remove <name>` | 移除 server | ✓ |

> **已移除，不要写成现存功能**（敲了报 `mcp.command.removed`，handlers.py:9147-9153）：`perm｜show｜status｜get｜ide｜edit｜test｜reload｜auth｜reset｜logs｜log`。
> **已迁移**（报 `mcp.command.moved`，handlers.py:9138-9146）：`enable/disable`（改为编辑 `tools/mcp/<server>/config.yaml` 的 `enabled` 开关后 `/sync mcp`）、`discovered/tools/exports`（改用 `discover`）。
> 一句话流程：`add → discover →（编辑 config 把要用的 tool 改 enabled:true + 设 control 权限）→ connect → /sync mcp`。

### 3.6 实现索引（原型代码，供开发者追溯）

| 契约点 | file:symbol |
|---|---|
| 命令可用性唯一裁决 | `原型/devkit/app.py:_cmd_available`（134-183） |
| run scope 判定 | `app.py:_in_run_scope`（185）· `RUN_STATES`/`RUN_COMMANDS`（30-34） |
| slash 分派 + run 拦截 | `app.py:_dispatch_slash`（1220） |
| 裸词命令归一执行 | `app.py:_try_bareword_command`（1303）· `_dispatch_text`（1327） |
| 前缀识别 | `input/prefixes.py:detect_prefix`（18） |
| 不可用统一提示 | `app.py:_emit_cmd_unavailable`（1199） |
| scope 字段 | `state.py:current_scope`（76，值域 project/page/run）· `current_project`（隐式 devkit） |
| 进 project | `handlers.py:cmd_open→_activate`（1132 置 scope=project） |
| 进 page | `handlers.py:_set_page`（232-235）· `_open_object_picker`（node/workflow） |
| 进 run | `handlers.py:cmd_run`（2583，多处置 scope=run） |
| 逐层退出 | `handlers.py:cmd_exit`（13494）· `cmd_close`（13601）· `navigate_back`（200） |
| scope 感知 help | `handlers.py:cmd_help`（13303-13446） |
| MCP 入口/迁移 | `handlers.py:cmd_mcp`（9087）· `_tool_mcp`（9096） |
| 补全全量表/参数表 | `ui/completion.py:ALL_COMMANDS`（73）· `PARAM_SPECS`（123） |
| scope 契约测试 | `原型/devkit/tests/test_devkit_scope.py`（`/new` 停 devkit:153；MCP removed:480） |

**可复现基线**（headless 探测 `_cmd_available` 全量命令）：devkit **10** · project **21**（登录+在线 **23**）· page-narrowed **3** · page-Editor **21** · run **7**。判回归看**签名（各 scope 命令集）**而非绝对数。

### 3.7 与文档/补全的已知缺口（⚠️ 需校准，勿当现存能力）

以下是 help/补全表与真实可执行集的**三处漂移**，PRD 显式记录以免读者被误导：

| 缺口 | 现象 | 事实源 |
|---|---|---|
| ⚠️ `/agent` 名实不符 | project `/help`（handlers.py:13397）与补全 `ALL_COMMANDS`（completion.py:117��都列 `/agent`「Develop and run Subagents」，但**无 `cmd_agent` 方法、`agent` 不在 project 白名单**→ `/agent` 落 Unknown、裸词 `agent` 落 append-prompt 报错。**真实入口是 `/node`**（`cmd_node` 内部 `kind='agent'`）。 | 3.1 探测：project 集不含 `agent` |
| ⚠️ `/switch`、`/inspect` 隐藏但可用 | 二者在 `RUN_COMMANDS`、run 层实测可执行，但**既不在 run `/help` 表**（只列 help/mode/artifacts/diff/exit）**也不在补全 `ALL_COMMANDS`**→ 用户无从发现。`cmd_switch` 仅 `scope=='run'` 且有 session 时生效（handlers.py:4542）。 | 3.1 探测：run 集含 `switch/inspect` |
| ⚠️ 补全 `PARAM_SPECS` 过时 | 仍列 `tool test <name>`、`mcp schema/enable/disable` 等，但 scope 契约测试断言这些已删/移（`tool.schema.removed`、MCP `perm/show/ide/test/reload` removed）→ 补全会引导用户敲出废弃命令。 | `test_devkit_scope.py:383,480` |

> 另注：`ALL_COMMANDS`（completion.py:73）含 `/doctor /compact /context /copy /export /fork /rewind /alias /search` 等大量条目，但多数被 scope 门挡在任一层之外或无对应入口——**补全全量表 ≠ 任一 scope 的真实可用集**，真实可用集永远以 `_cmd_available` 为准。这些历史 `cmd_*` 方法仍在，但靠键位/面板/迁移提示触达，不走 scope 白名单。
