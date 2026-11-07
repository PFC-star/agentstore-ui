# 命令体系

TrisMind 是运行在终端中的 Agent 开发工具，命令分为两组：

- **启动与维护命令**：在终端中直接执行，用于打开或创建项目、查看版本和升级程序。
- **项目开发命令**：进入项目后，在 TrisMind 输入框中输入，用于管理账号、工作区、会话、资源和项目的发布流程。

## 启动与维护

启动与维护命令不需要先进入项目。三个命令都在终端中执行，写法如下：

| 命令 | 作用 | 详见 |
|---|---|---|
| `trismind` | 打开当前目录中的 TrisMind 项目；目录为空时进入项目创建流程 | [启动 TrisMind](4-2-shell-commands.md#启动-trismind) |
| `trismind --version` | 查看 TrisMind DevKit 和 Agent Core 的版本 | [查看版本](4-2-shell-commands.md#查看版本) |
| `trismind upgrade` | 检查并安装新版本 | [升级](4-2-shell-commands.md#升级) |

打开或创建项目后，TrisMind 进入项目开发界面，后续操作都在这个界面中完成。

## 项目开发

项目开发界面的提示符固定为：

```text
project ▸
```

`project ▸` 表示当前位于项目层，可以管理这个项目的账号、运行目录、会话和编辑器，也可以检查并发布项目，或进入各类资源的管理位置。按功能分为以下几组：

| 功能 | 命令 | 详见 |
|---|---|---|
| 账号管理 | [`login`](4-3-common-commands.md#登录)、[`logout`](4-3-common-commands.md#登出) | 登录平台或退出当前账号 |
| 工作区管理 | [`workspace`](4-3-common-commands.md#工作区管理) | 管理运行文件、快照和回滚 |
| 会话管理 | [`session`](4-3-common-commands.md#会话管理) | 管理运行记录及其绑定的工作区 |
| 编辑器管理 | [`ide`](4-3-common-commands.md#编辑器管理) | 选择外部编辑器，或打开项目文件 |
| 项目生命周期 | [`validate`](4-4-project-commands.md#validate)、[`test`](4-4-project-commands.md#test待对齐-run-环节后修正)、[`build`](4-4-project-commands.md#build)、[`submit`](4-4-project-commands.md#submit)、[`run`](4-4-project-commands.md#run) | 校验、测试、构建、提交和运行项目 |
| 资源管理 | [`ability`](4-5-resource-commands.md#ability)、[`skill`](4-5-resource-commands.md#skill)、[`tool`](4-5-resource-commands.md#tool)、[`knowledge`](4-5-resource-commands.md#knowledge)、[`prompt`](4-5-resource-commands.md#prompt)、[`policy`](4-5-resource-commands.md#policy)、[`config`](4-5-resource-commands.md#config) | 创建和维护 Agent 使用的资源 |

在任意位置都可以输入 [`help`](4-3-common-commands.md#help) 查看当前位置可用的命令，输入 [`exit`](4-3-common-commands.md#exit) 返回上一级。

## 提示符与层级

提示符位于输入框左侧，表示当前所在的管理位置。每个位置只允许执行自己范围内的命令，因此提示符同时也决定了当前能做什么。

TrisMind 的管理位置构成一棵层级树，子位置通过对应的入口命令进入：

```text
project ▸                    项目
├── Ability(name) ▸          能力，内部包含若干 Node
│   └── Node(name) ▸         执行单元
├── Skill ▸                  项目级技能
├── Tool ▸                   本地 Tool
│   └── MCP ▸                MCP 服务器
├── Knowledge ▸              知识库
├── Prompt ▸                 Manager Agent 的 Prompt
├── Policy ▸                 权限策略
├── Config ▸                 项目主配置
├── Test ▸                   测试用例
├── Workspace ▸              工作区
├── Session ▸                会话
├── IDE ▸                    编辑器
└── run ▸                    正在运行的 Agent
```

各位置对应的操作如下：

| 提示符 | 当前管理的内容 | 主要操作 | 详见 |
|---|---|---|---|
| `project ▸` | 整个项目 | 校验、测试、构建、提交、运行，进入各类资源 | [项目生命周期](4-4-project-commands.md) |
| `Ability(name) ▸` | 当前 Ability | 新建和切换 Ability、校验、进入 Node、删除 | [Ability](4-5-resource-commands.md#ability) |
| `Node(name) ▸` | 当前 Node | 新建和切换 Node、校验、删除 | [Node](4-5-resource-commands.md#node) |
| `Skill ▸` | 项目中的 Skill | 新建、列出、校验、删除 | [Skill](4-5-resource-commands.md#skill) |
| `Tool ▸` | 本地 Tool | 新建、列出、校验、删除、进入 MCP | [Tool](4-5-resource-commands.md#tool) |
| `MCP ▸` | MCP 服务器 | 添加、连接、发现工具、校验、删除 | [MCP](4-5-resource-commands.md#mcp) |
| `Knowledge ▸` | 知识库 | 添加、列出、校验、预览、删除 | [Knowledge](4-5-resource-commands.md#knowledge) |
| `Prompt ▸` | Manager Agent 的 Prompt | 列出、校验、用 IDE 编辑 | [Prompt](4-5-resource-commands.md#prompt) |
| `Policy ▸` | 权限策略 | 查看、修改、校验 | [Policy](4-5-resource-commands.md#policy) |
| `Config ▸` | 项目主配置 | 查看、修改、校验 | [Config](4-5-resource-commands.md#config) |
| `Test ▸` | 测试用例 | 新建、列出、运行、删除 | [Test](4-4-project-commands.md#test待对齐-run-环节后修正) |
| `Workspace ▸` | 工作区 | 新建、列出、创建快照、比较、回滚、删除 | [工作区管理](4-3-common-commands.md#工作区管理) |
| `Session ▸` | 会话 | 新建、列出、删除 | [会话管理](4-3-common-commands.md#会话管理) |
| `IDE ▸` | 编辑器设置 | 查看状态、选择编辑器 | [编辑器管理](4-3-common-commands.md#编辑器管理) |
| `run ▸` | 正在运行的 Agent | 与 Agent 交互、查看产物、结束运行 | [运行命令](4-6-run.md) |

### 进入与返回

进入某个位置时，提示符随之变化。例如从 `project ▸` 进入 Tool 管理：

```text
project ▸ tool
Tool ▸
```

此时输入框左侧变为 `Tool ▸`，只能执行 Tool 管理范围内的命令，例如新建、列出、校验和删除本地 Tool。输入 `exit` 回到上一级：

```text
Tool ▸ exit
project ▸
```

层级可以连续嵌套。例如从 Tool 进入 MCP 后，`exit` 先回到 `Tool ▸`，再次 `exit` 才回到 `project ▸`。在 `project ▸` 输入 `exit` 会退出 TrisMind。

### Ability 与 Node 的当前对象

Ability 和 Node 的提示符会在括号中显示当前对象的 name：

```text
Ability(guide_planning) ▸
Node(collect_info) ▸
```

`guide_planning` 是当前 Ability 的 name，`collect_info` 是当前 Node 的 name。

括号中的名称来自你当前选中的对象，和磁盘上的目录名一致：`Ability(guide_planning) ▸` 对应 `abilities/guide_planning/`，`Node(collect_info) ▸` 对应它下面的 `nodes/collect_info/`。用 `switch` 换到另一个对象时，括号里的名字随之改变；提示符变了，说明后续命令作用的对象也变了。

Ability 的 name 在整个项目中唯一；Node 的 name 只需要在自己所属的 Ability 内唯一，因此两个 Ability 都可以有名为 `collect_info` 的 Node。为了区分，Node 的提示符只在进入某个 Ability 之后才出现。

### 查看当前位置的命令

输入 `help` 可以查看当前提示符下的完整命令清单。不属于当前位置的命令不会出现在提示区，也无法执行。

进入和返回的完整规则，包括 `exit` 的返回目标和 `Ctrl+D` 的退出行为，见 [帮助与退出](4-3-common-commands.md#帮助与退出)。

## 命令提示区

在输入框中键入命令的前几个字符，输入框上方会显示匹配的命令和一行说明：

```text
─────────────────────────────────────────────────────────
  help        显示当前可用命令
─────────────────────────────────────────────────────────
 project ▸ ▏he
```

使用方式：

- 上下方向键在候选之间移动。
- `Enter` 把选中的命令写入输入框，但不立即执行。
- 命令写入输入框后，再按一次 `Enter` 才提交执行。
- `Esc` 关闭提示区，已经输入的文字保留。
- 没有匹配项时，提示区关闭，输入内容保留。

提示区打开时，上下方向键用于选择候选，不翻阅命令历史。

按下 `Enter` 只写入、不执行，是为了避免误触直接运行命令。写入后你可以先补上参数、检查写法，再决定是否提交。命令行末尾也不需要手动补空格，TrisMind 会在需要参数时自动分隔。

## 参数提示

命令写入输入框后，按 `Tab` 可以查看下一项参数的候选。命令后有没有手动输入空格都可以按 `Tab`；`Tab` 只打开或刷新参数提示，不会把候选自动写入输入框。

例如，在 `project ▸` 输入 `validate` 后按 `Tab`，提示区列出可以指定的校验目标：

```text
─────────────────────────────────────────────────────────
  ability      校验全部 Ability
  skill        校验全部 Skill
  tool         校验本地 Tool 与 MCP
  knowledge    校验全部 Knowledge
  prompt       校验 Manager Agent 的 Prompt
  policy       校验权限策略
  config       校验项目主配置
  test         校验全部测试用例
─────────────────────────────────────────────────────────
 project ▸ ▏validate
```

用方向键选中 `skill`，按 `Enter` 后，TrisMind 自动补上分隔空格，把目标写入输入框：

```text
project ▸ ▏validate skill
```

参数填写完成后，再按 `Enter` 提交整条命令。

文件路径同样支持 `Tab`。例如输入 `ide` 后按 `Tab`，提示区列出项目内可打开的文件；选中后路径写入输入框，按 `Enter` 用编辑器打开。

空格键只输入空格，不打开参数提示，也不触发补全。提交说明、快照说明等自由文本没有候选，需要直接输入。

本手册只使用两种参数占位写法：

- `<name>` 表示必填参数，输入命令时要替换成实际值。
- `[name]` 表示可选参数，可以省略。

例如，`diff <workspace_id> [from_snapshot] [to_snapshot]` 表示工作区 id 必填，两个快照可以逐步省略。尖括号和方括号本身都不需要输入。

参数中包含空格时使用引号，例如：

```text
submit --note "修复行程生成"
```

只有运行层命令使用 `/` 前缀，例如 `/help`、`/exit`；其它位置直接输入命令名。

## 命令历史

执行过的命令按项目分别保存在本机。输入框为空时，按上下方向键可以翻阅历史。

命令提示区或参数提示区打开时，方向键用于选择候选，不翻阅历史。在输入界面中填写的名称、路径和说明不进入命令历史。历史不写入项目目录，也不随项目提交。

## 下一步

以上是命令体系的整体结构。第一次使用时，需要先在终端中打开或创建一个项目，这部分命令在系统终端执行，见[启动与维护命令](4-2-shell-commands.md)。
