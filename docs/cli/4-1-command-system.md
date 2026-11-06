# 命令体系

TrisMind 是在终端中使用的 Agent 开发工具。进入具体的项目开发前，可以用 `trismind` 打开或创建项目，也可以查看版本、升级程序。进入项目后，再使用账号、项目、资源、工作区、会话和运行命令进行单个项目的开发。

## 项目创建、打开与TrisMind版本维护
常用以下三个命令：

| 命令 | 作用 | 详见 |
|---|---|---|
| `trismind` | 打开当前目录中的项目；空目录会进入项目创建流程 | [启动 TrisMind](4-2-shell-commands.md#启动-trismind) |
| `trismind --version` | 查看 TrisMind 与 Agent Core 的版本 | [查看版本](4-2-shell-commands.md#查看版本) |
| `trismind upgrade` | 检查并安装新版本 | [升级](4-2-shell-commands.md#升级) |

执行 `trismind` 后有三种结果：【这个直接是放到具体的4-2-shell-commands.md#启动-trismind里面即可,不用在这里赘述】

- 当前目录是已有 TrisMind 项目：直接打开，提示符显示 `project ▸`。
- 当前目录为空：进入项目创建选择区【项目创建流程】，可选择创建空项目【需要稍微解释一下空项目，包含最基本的项目骨架以及一些模版配置】或旅游 Agent 项目【改为或其他demo，例如旅游Agent等】。
- 当前目录非空，但不是 TrisMind 项目：不写入任何文件，提示切换到空目录或已存在项目目录。

项目创建和识别规则见 [shell 命令](4-2-shell-commands.md)。

## 项目开发

创建或打开项目后，进入项目开发界面，提示符显示：

```text
project ▸
```

此时可以使用以下几类命令【此时可以进行账号管理、项目编译、进入具体的资源管理界面等，主要包含以下几类命令，注意下面的需要按照顺序排序吧，不能4.3排在4.5后面吧，最好可以连接到具体的每个小节上去】：

| 功能 | 命令 | 说明 |
|---|---|---|
| [账号管理](4-3-common-commands.md#账号管理) | `login`【注意连接到具体的小节，要尽量能够全面覆盖后面的小节，都能连接到】、`logout` | 登录平台或退出当前账号 |
| [项目生命周期](4-4-project-commands.md) | `validate`、`test`、`build`、`submit`、`run` | 校验、测试、构建、提交和运行项目 |
| [资源管理](4-5-resource-commands.md) | `ability`、`skill`、`tool`、`knowledge`、`prompt`、`policy`、`config` | 创建和维护 Agent 使用的资源 |
| [工作区管理](4-3-common-commands.md#工作区管理) | `workspace` | 管理运行文件、快照和回滚 |
| [会话管理](4-3-common-commands.md#会话管理) | `session` | 管理运行记录及其绑定的工作区 |
| [编辑器管理](4-3-common-commands.md#编辑器管理) | `ide` | 选择外部编辑器，或打开项目文件 |
| [帮助与退出](4-3-common-commands.md#帮助与退出) | `help`、`exit` | 查看当前位置可用的命令，或离开当前位置 |

Node 不在项目级单独管理。先进入一个 Ability，再从该 Ability 进入它自己的 Node。MCP 也不在项目级单独管理，需要先进入 Tool，再进入 MCP。【删掉】

## 提示符规则【这个最好是先介绍一下层级树，就是提示符的嵌套关系，可以和下面的| 提示符 | 当前管理的内容 | 主要操作 | 详见 |合并，然后再介绍这个进入退出】

提示符位于输入框左侧，表示当前正在管理什么。进入新的管理位置时，提示符会变化；退出当前层级时，提示符回到上一级。

例如，从项目进入 Tool 管理：

```text
project ▸ tool
Tool ▸
```

`Tool ▸` 表示当前正在管理本地 Tool。此时可以新建、列出、校验和删除 Tool。

输入 `exit` 后回到上一级即项目级：

```text
Tool ▸ exit
project ▸
```

不同提示符代表不同的操作范围。常见提示符如下：

| 提示符 | 当前管理的内容 | 主要操作 | 详见 |
|---|---|---|---|
| `project ▸` | 整个项目 | 校验、测试、构建、提交、运行、进入各类资源 | [项目生命周期](4-4-project-commands.md) |
| `Ability(<name>) ▸` | 当前 Ability | 新建和切换 Ability、校验、进入 Node、删除 | [Ability](4-5-resource-commands.md#ability) |
| `Node(<name>) ▸` | 当前 Node | 新建和切换 Node、校验、删除 | [Node](4-5-resource-commands.md#node) |
| `Skill ▸` | 项目中的 Skill | 新建、列出、校验、删除 | [Skill](4-5-resource-commands.md#skill) |
| `Tool ▸` | 本地 Tool | 新建、列出、校验、删除、进入 MCP | [Tool](4-5-resource-commands.md#tool) |
| `MCP ▸` | MCP 服务器 | 添加、连接、发现工具、校验、删除 | [MCP](4-5-resource-commands.md#mcp) |
| `Knowledge ▸` | 知识库 | 添加、列出、校验、预览、删除 | [Knowledge](4-5-resource-commands.md#knowledge) |
| `Prompt ▸` | Manager Agent 的 Prompt | 列出、校验、用 IDE 编辑 | [Prompt](4-5-resource-commands.md#prompt) |
| `Policy ▸` | 权限策略 | 查看、修改、校验 | [Policy](4-5-resource-commands.md#policy) |
| `Config ▸` | 项目主配置 | 查看、修改、校验 | [Config](4-5-resource-commands.md#config) |
| `Test ▸` | 测试用例 | 新建、列出、运行、删除 | [Test](4-4-project-commands.md#test) |
| `Workspace ▸` | 工作区 | 新建、列出、创建快照、比较、回滚、删除 | [工作区管理](4-3-common-commands.md#工作区管理) |
| `Session ▸` | 会话 | 新建、列出、删除 | [会话管理](4-3-common-commands.md#会话管理) |
| `IDE ▸` | 编辑器设置 | 查看状态、选择编辑器 | [编辑器管理](4-3-common-commands.md#编辑器管理) |
| `run ▸` | 正在运行的 Agent | 与 Agent 交互、查看产物、结束运行 | [运行命令](4-6-run.md) |

Ability 和 Node 的提示符会显示当前对象的 name。例如：

```text
Ability(guide_planning) ▸
Node(collect_info) ▸
```

这里的 `guide_planning` 是当前 Ability 的 name，`collect_info` 是当前 Node 的 name。资源 name 同时是命令中使用的唯一标识：Ability name 在项目内唯一，Node name 在所属 Ability 内唯一。`validate`、`delete` 等命令默认作用于提示符中显示的对象。

输入 `help` 可以查看当前提示符下的完整命令清单。不属于当前位置的命令不会出现在提示区，也不会被执行。

## 命令提示区

在输入框中键入命令的前几个字符，输入框上方会显示匹配的命令。

```text
─────────────────────────────────────────────────────────
  help        显示当前可用命令
─────────────────────────────────────────────────────────
 project ▸ ▏he
```

使用方式：【这个修改注意写到TODO里面去，后面原型也需要跟着修改，不过不用现在改】

- 上下方向键在候选之间移动。
- `Enter` 把选中的命令写入输入框，但不立即执行。
- 命令写入输入框后，再按一次 `Enter` 才提交执行。
- `Esc` 关闭提示区，已经输入的文字保留。
- 没有匹配项时，提示区关闭，输入内容保留。

提示区打开时，上下方向键用于选择候选，不翻阅命令历史。

## 参数提示

命令写入输入框后，按 `Tab` 可以查看下一项参数的候选。命令后有没有手动输入空格都可以按 `Tab`；`Tab` 只打开或刷新参数提示，不会把候选自动写入输入框。

例如，在 `Workspace ▸` 输入 `diff` 后按 `Tab`，提示区先列出工作区：【这个举其他的例子，能方便用户快速实验的，你这个diff的命令不好实验】

```text
─────────────────────────────────────────────────────────
  ws_001   ./workspace/guide
  ws_002   ./workspace/draft
─────────────────────────────────────────────────────────
 Workspace ▸ ▏diff
```

用方向键选中 `ws_001`，按 `Enter` 后，TrisMind 自动添加分隔空格，把工作区 id 写入输入框：

```text
Workspace ▸ ▏diff ws_001
```

再次按 `Tab`，提示区显示该工作区的快照：

```text
─────────────────────────────────────────────────────────
  snap_001   initial
  snap_002   before-refactor
─────────────────────────────────────────────────────────
 Workspace ▸ ▏diff ws_001
```

选中 `snap_001` 并按 `Enter` 后，输入框变为：

```text
Workspace ▸ ▏diff ws_001 snap_001
```

参数填写完成后，按 `Enter` 提交整条命令。

空格键只输入空格，不打开参数提示，也不触发补全。提交说明、快照说明等自由文本没有候选，需要直接输入。

本手册只使用两种参数占位写法：

- `<name>` 表示必填参数，输入命令时要替换成实际值。
- `[name]` 表示可选参数，可以省略。

例如，`snapshot <workspace_id> [message]` 表示工作区 id 必填，快照说明可选。尖括号和方括号本身都不需要输入。

参数中包含空格时使用引号，例如：

```text
submit --note "修复行程生成"
```

只有运行层命令使用 `/` 前缀；其它位置直接输入命令名。

## 命令历史

执行过的命令按项目保存在本机。输入框为空时，按上下方向键可以翻阅历史。

命令提示区或参数提示区打开时，方向键用于选择候选，不翻阅历史。在输入界面中填写的名称、路径和说明不进入命令历史。历史不写入项目目录，也不随项目提交。

## 退出

在资源或管理位置输入 `exit`，默认回到上一级提示符。例如在 `Tool ▸` 输入 `exit` 会回到 `project ▸`，在 `MCP ▸` 输入 `exit` 会回到 `Tool ▸`。

在 `project ▸` 输入 `exit` 会退出 TrisMind。普通输入状态下按 `Ctrl+D` 也会直接退出 TrisMind。

退出不会删除项目文件、工作区、会话或登录状态。运行层的退出规则见 [4.6](4-6-run.md)。
