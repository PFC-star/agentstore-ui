# 账号、工作区、会话与编辑器

进入项目后，还需要登录账号、创建工作区、会话等，本小节介绍以下命令。

- [账号管理](#账号管理)：登录平台，或登出当前账号
- [工作区管理](#工作区管理)：创建运行目录，用快照记录版本，需要时回滚
- [会话管理](#会话管理)：保存每次运行的输入、状态和对应的运行目录
- [编辑器管理](#编辑器管理)：选择外部编辑器，用编辑器打开项目文件
- [帮助与退出](#帮助与退出)：查看当前位置可用的命令，离开当前位置

这些命令都在 [project ▸](4-1-command-system.md#项目开发) 下输入；其中工作区、会话和编辑器会进入各自的子命令管理模式。

## 账号管理

使用 TrisMind 需要账号。在平台注册账号后，即可登录 TrisMind，用于提交项目，以及运行需要访问平台服务的 Agent。注册完成后，可以按下面的方式登录或登出。

### 登录

进入 TrisMind 项目后（进入项目见[打开已有项目](4-2-shell-commands.md#打开已有项目)），在 `project ▸` 输入 `login`。TrisMind 会打开浏览器完成登录：

```text
project ▸ login
opening   https://agent.trismind/login
waiting for browser...
```

多数情况下浏览器会自动打开。如果超过 3 秒仍未打开，可以点击终端中显示的链接，或把地址复制到浏览器访问。在登录页完成授权后，终端显示当前登录的账号：

```text
successfully logged in as alice@example.com
```

登录后，切换项目无需重复登录。已经登录时再执行 `login`，只显示当前账号，不会再次打开浏览器。需要更换账号时，先执行 [`logout`](#登出)，再通过 `login` 登录新的账号。

### 登出

`logout` 退出当前账号，TrisMind 回到未登录状态：

```text
project ▸ logout
successfully logged out alice@example.com
```

登出不影响项目文件、工作区、会话和构建产物。本地编辑、校验、构建照常进行，只有需要登录的命令会被拒绝执行，包括 [`submit`](4-4-project-commands.md#submit)、[`run`](4-4-project-commands.md#run)，以及运行过程中访问远端服务的操作。重新执行 `login` 即可恢复登录。

## 工作区管理

工作区是 Agent 运行时读写文件的目录。运行产生的结果、下载的素材和中间文件都写入工作区，不会改动项目源码目录。

工作区不绑定项目：同一台机器上的工作区可以跨项目使用，同一个工作区也可以被不同项目的会话绑定。工作区有两个特点：

- **可以放在任意位置。** 项目内的子目录、项目外的独立目录都可以。但项目根目录及其上级目录不能作为工作区，项目源码目录（如 `abilities/`、`skills/`）也不能，避免运行结果覆盖源码。
- **可以记录版本。** 每个工作区都能创建快照，比较任意两个版本，需要时回滚到旧版本。

### 进入工作区管理

在 `project ▸` 输入 `workspace`，进入工作区管理：

```text
project ▸ workspace
Workspace ▸
```

进入后提示符变为 `Workspace ▸`，此时可以使用 `new`、`list`、`snapshot`、`diff`、`revert`、`delete` 和 `exit`。这些命令不能在 `project ▸` 直接输入。

`workspace` 不接收参数，只能在 `project ▸` 下执行。需要离开时执行 [`exit`](#退出工作区管理)。

### 新建工作区

`new` 创建一个新的工作区。创建后得到一个以 `ws_` 开头的 id，例如 `ws_003`；快照、会话和运行都用这个 id 指定工作区。

```text
Workspace ▸ new ./workspace/guide
✓ created ws_003

ws_003
  name       guide
  path       /Users/alice/agents/travel-guide/workspace/guide
  created    2026-10-24 14:30
  modified   2026-10-24 14:30
  files      0 files · 0 B
  snapshots  (none)
  sessions   (none)
```

省略路径时，`new` 打开输入界面，要求填写目录：

```text
Workspace ▸ new
  工作区路径 ▏
```

路径的写法分两种：

- **相对路径**从项目根目录开始。例如项目位于 `/Users/alice/agents/travel-guide` 时，输入 `./workspace/guide` 表示 `/Users/alice/agents/travel-guide/workspace/guide`。
- **绝对路径**按原地址使用。例如 `/Volumes/project-data/travel-guide` 会直接使用该目录作为工作区。

创建前会依次检查：

1. 路径不能是项目根目录或它的上级目录；
2. 路径不能落在项目源码目录里，例如 `abilities/`、`skills/`；
3. 路径不能与已有的工作区重复；
4. 父目录必须可写。

任何一项不满足时，命令直接拒绝，并说明是哪一条限制：

```text
Workspace ▸ new abilities
✗ workspace path must not be the project root, an ancestor, or project source: /Users/alice/agents/travel-guide/abilities
```

如果目标目录不存在，TrisMind 会直接创建。如果目录已存在但为空，就直接使用这个目录。若目录非空，会先要求确认：

```text
┌ Create workspace ──────────────────────────────────────┐
│ /Users/alice/agents/travel-guide/workspace/guide       │
│ 已包含 12 个文件，共 1.8 MB                            │
│                                                       │
│ 继续创建后，Agent 运行时可能会修改该目录中的文件。     │
│                                                       │
│   Cancel                                  Continue     │
└───────────────────────────────────────────────────────┘
```

选择 **Continue** 把该目录用作工作区，目录中的现有文件保持原样；选择 **Cancel** 不修改目录，也不创建记录。

非空目录同样可以作为工作区，原有的文件不会被清空或删除。但工作区是 Agent 运行时读写文件的目录，运行过程中产生的文件会写入这里，也可能覆盖同名文件。因此，如果目录中的内容需要保留，建议先复制到工作区之外，或换一个新的空目录。

### 列出工作区

`list` 列出这台机器上的全部工作区，包括其它项目使用的工作区。每个工作区显示目录、创建和修改时间、文件统计、快照，以及绑定到它的会话。

```text
Workspace ▸ list

ws_001
  name       guide
  path       /Users/alice/agents/travel-guide/workspace/guide
  created    2026-10-24 09:12
  modified   2026-10-24 16:40
  files      18 files · 2.4 MB
  snapshots
    id        created            message
    snap_001  2026-10-24 09:15   initial
    snap_002  2026-10-24 13:30   before-refactor
    snap_003  2026-10-24 16:40   final-draft
  sessions
    id        project             name
    sess_001  travel-guide-agent  东京三日游
    sess_004  food-blog-agent     京都攻略

ws_002
  name       draft
  path       /Users/alice/work/draft
  created    2026-10-24 14:30
  modified   2026-10-24 14:30
  files      0 files · 0 B
  snapshots  (none)
  sessions   (none)
```

每个字段的含义：

| 字段 | 含义 |
|---|---|
| `ws_` 开头的标题行 | 工作区 id，其它命令用它指定工作区 |
| `name` | 工作区名称，取自目录名，用于识别用途 |
| `path` | 工作区目录的绝对路径 |
| `created` | 创建时间 |
| `modified` | 目录内容最近一次变化的时间 |
| `files` | 工作区内的文件数量与总大小 |
| `snapshots` | 已创建的快照，列出 id、创建时间和说明；没有时显示 `(none)` |
| `sessions` | 绑定到该工作区的会话，列出会话 id、所属项目和名称；没有时显示 `(none)` |

同一个工作区可能被多个项目的会话绑定，因此 `sessions` 中会标出每个会话所属的项目。没有工作区时，`list` 输出空列表并提示先用 [`new`](#新建工作区) 创建。命令只读取磁盘状态，不会修复、清理或重建任何内容。

### 创建快照

`snapshot` 把工作区当前的文件状态记录成一个版本。有了快照，才能比较不同时间的改动，或回滚到某个版本。

```text
Workspace ▸ snapshot ws_001 before-refactor
✓ successfully created snap_004
  workspace ws_001
  message   before-refactor
```

命令的第一个参数是工作区 id，第二个参数是快照说明信息。说明信息必须填写，省略时会打开输入界面要求补充：

```text
Workspace ▸ snapshot ws_001
  快照说明 ▏
```

说明信息用于在快照列表和补全候选中区分不同版本，应写清这次快照对应的状态，例如 `before-refactor`、`final-draft`。说明信息为空时不能提交。

快照只记录当前状态，不修改工作区文件，也不删除之前的快照。快照 id 形如 `snap_004`，在该工作区下唯一，可以用于 `diff` 和 `revert`。

### 比较版本

`diff` 比较工作区的两个状态，按文件列出新增、修改和删除。它只读取文件，不修改工作区，也不创建快照。

```text
Workspace ▸ diff ws_001 snap_001 snap_002

workspace  ws_001 · /Users/alice/agents/travel-guide/workspace/guide
from       snap_001 · initial
to         snap_002 · before-refactor

modified  itinerary.md
added     notes/day1.md
deleted   old-plan.md

3 files changed
```

`from` 是被比较的起始版本，`to` 是结束版本；`modified`、`added`、`deleted` 分别表示文件被修改、新增和删除。

参数可以逐步省略，省略的规则如下：

- `diff ws_001` 打开快照选择器，依次选择起始版本和结束版本；
- `diff ws_001 snap_001` 比较该快照与工作区此刻的文件内容；
- `diff ws_001 snap_001 snap_002` 比较两个快照。

选择工作区后按 `Tab`，候选只包含这个工作区自己的快照，不会出现其它工作区的快照。省略结束版本时，“工作区此刻的文件内容”指磁盘上的实际状态，不需要先创建快照。

工作区还没有任何快照时，命令无法比较，并提示先执行 [`snapshot`](#创建快照)。

### 回滚

`revert` 把工作区恢复到某个快照的状态。这是一次会删除内容的操作：回滚后，工作区文件恢复到目标快照，目标之后的快照会被删除，且无法通过 TrisMind 找回。当前内容如果需要保留，应先把文件复制到工作区外。

```text
Workspace ▸ revert ws_001 snap_002
```

只给工作区 id 时，`revert` 先打开该工作区的快照选择器；同时给出快照 id 时，直接选定该快照，但仍要经过确认界面。

确认界面会列出工作区路径、目标快照，以及将被删除的快照：

```text
┌ Revert workspace ──────────────────────────────────────┐
│ ws_001 · /Users/alice/agents/travel-guide/workspace/guide │
│ 回滚到 snap_002 · before-refactor                      │
│                                                       │
│ 将删除                                                 │
│   • snap_003 · final-draft                             │
│   • snap_004 · review-complete                         │
│                                                       │
│   Cancel                              Revert           │
└───────────────────────────────────────────────────────┘
```

回滚只影响该工作区的文件和快照，不修改项目源码，也不删除会话记录。回滚完成后停在 `Workspace ▸`。

### 删除工作区

`delete` 移除一个工作区记录，并同时删除绑定在它下面的会话。工作区目录和其中的文件不会被删除。

```text
Workspace ▸ delete ws_001
```

执行后先显示影响范围，再要求确认：

```text
┌ Delete workspace ──────────────────────────────────────┐
│ ws_001 · /Users/alice/agents/travel-guide/workspace/guide │
│                                                       │
│ 将删除                                                 │
│   • 工作区记录及其快照                                 │
│   • sess_001 · travel-guide-agent · 东京三日游         │
│   • sess_004 · food-blog-agent · 京都攻略              │
│                                                       │
│ 不会删除                                               │
│   • 上面显示的目录路径中的文件                         │
│                                                       │
│   Cancel                              Delete           │
└───────────────────────────────────────────────────────┘
```

确认后工作区从 [`list`](#列出工作区) 中消失，绑定它的会话也一并移除。id 不存在时不做任何修改，只提示该工作区不存在。

### 退出工作区管理

`exit` 回到进入 `Workspace ▸` 之前的提示符：

```text
Workspace ▸ exit
project ▸
```

## 会话管理

会话保存一次运行的名称、用户输入、运行状态和对应的运行目录。运行产生的实际文件保存在工作区里，会话只记录它们的位置。因此查看某次运行产生了什么，需要同时看会话和它绑定的工作区。

每次运行都归属于一个会话，每个会话绑定一个工作区。因此新建会话时必须指定工作区；绑定关系创建后不能修改，需要换工作区时新建一个会话。

### 进入会话管理

在 `project ▸` 输入 `session`，进入会话管理：

```text
project ▸ session
Session ▸
```

进入后可以使用 `new`、`list`、`delete` 和 `exit`。离开时执行 [`exit`](#退出会话管理)。

### 新建会话

`new` 创建一个会话，并把它绑定到一个工作区。

```text
Session ▸ new 东京三日游 --workspace ws_001
✓ created sess_001
  name       东京三日游
  workspace  ws_001 · guide · /Users/alice/agents/travel-guide/workspace/guide
```

名称可以省略，省略时打开输入界面：

```text
Session ▸ new
  会话名称 ▏
```

工作区也可以省略，省略时打开工作区选择器，列表中默认停在最近创建的工作区，仍需确认：

```text
Session ▸ new 东京三日游
  选择工作区
  ● ws_001  /Users/alice/agents/travel-guide/workspace/guide
  ○ ws_002  /Users/alice/work/draft
```

名称和工作区都省略时，先询问名称，再选择工作区。整个过程中按 `Esc` 取消，不会留下会话记录。

还没有任何工作区时，命令停止并提示先进入 `Workspace ▸` 执行 [`new`](4-3-common-commands.md#新建工作区)。会话创建过程不会自动创建工作区。

创建成功后，TrisMind 生成形如 `sess_001` 的唯一 id。名称只用于识别，允许重复；后续命令一律使用 id。一个工作区可以绑定多个会话，但一个会话只能绑定一个工作区。需要换工作区时，新建一个会话。

### 列出会话

`list` 显示当前项目的全部会话，包括 id、名称、绑定的工作区、最后修改时间和最后一次输入。

```text
Session ▸ list

sess_001
  name       东京三日游
  workspace  ws_001 · guide · /Users/alice/agents/travel-guide/workspace/guide
  modified   2026-10-24 10:15
  last       帮我排一次东京三日游

sess_002
  name       京都两日游
  workspace  ws_001 · guide · /Users/alice/agents/travel-guide/workspace/guide
  modified   2026-10-24 11:40
  last       换成京都
```

| 字段 | 含义 |
|---|---|
| `sess_` 开头的标题行 | 会话 id，其它命令用它指定会话 |
| `name` | 创建时填写的名称，用于识别用途 |
| `workspace` | 绑定的工作区 id、名称和目录 |
| `modified` | 最后一次运行或修改的时间 |
| `last` | 最后一条用户输入，便于回忆这个会话在做什么 |

没有会话时显示 `(none)`。列表只读取会话记录，不读取工作区文件。

### 删除会话

`delete` 移除一条会话记录。工作区和其中的文件保留。

```text
Session ▸ delete sess_003
```

执行后显示会话名称和绑定的工作区，再要求确认：

```text
┌ Delete session ────────────────────────────────────────┐
│ sess_003 · 东京三日游                                  │
│ workspace · ws_001                                     │
│             /Users/alice/agents/travel-guide/workspace/guide │
│                                                       │
│ 只删除会话记录，不删除工作区和其中的文件。             │
│                                                       │
│   Cancel                              Delete           │
└───────────────────────────────────────────────────────┘
```

正在运行的会话不能删除，需要先从运行中结束，再重新执行 `delete`。删除成功后停在 `Session ▸`。

### 退出会话管理

`exit` 回到进入 `Session ▸` 之前的提示符：

```text
Session ▸ exit
project ▸
```

## 编辑器管理

编辑器管理用于把项目文件交给外部编辑器打开，也就是用 Visual Studio Code、Cursor、IntelliJ IDEA 等编辑器编辑 TrisMind 项目中的文件。TrisMind 不内置编辑器，因此需要先在系统中安装这些编辑器之一。

使用时有两种方式：

- **直接打开文件**：输入 `ide <file>`，TrisMind 用当前配置的编辑器打开这个文件，不进入编辑器管理位置。
- **管理编辑器设置**：输入 `ide` 进入 `IDE ▸`，查看当前使用哪个编辑器，或重新选择。

文件路径必须位于当前项目内，越出项目目录的路径会被拒绝。

### 进入编辑器管理

在 `project ▸` 输入 `ide`（不带文件路径），进入编辑器管理：

```text
project ▸ ide
IDE ▸
```

进入后可以使用 `status`、`config` 和 `exit`。离开时执行 [`exit`](#退出编辑器管理)。

### 打开文件

不需要进入编辑器管理，直接给出文件即可打开：

```text
project ▸ ide abilities/guide_planning/ability.yaml
```

`ide <file>` 接受三种写法：

- **文件名**，例如 `ability.yaml`。TrisMind 在项目内查找同名文件。
- **项目内相对路径**，例如 `trismind/config.yaml`，从项目根目录开始计算。
- **绝对路径**，按原地址使用。路径仍需位于项目内。

只给文件名且项目里存在多个同名文件时，TrisMind 打开选择器列出完整路径，选择后打开对应文件：

```text
  Select file
  ● abilities/guide_planning/nodes/collect_info/node.yaml
  ○ abilities/guide_review/nodes/collect_info/node.yaml
```

系统里没有可用的编辑器时，`ide <file>` 不报错，而是显示文件的绝对路径，提示手动打开。

### 查看状态

`status` 显示当前使用哪个编辑器、系统中还检测到哪些编辑器，以及连接状态。

```text
IDE ▸ status

  editor      Visual Studio Code
  source      project setting
  detected    Visual Studio Code · Cursor · IntelliJ IDEA
  status      connected
```

| 字段 | 含义 |
|---|---|
| `editor` | 当前用于打开文件的编辑器 |
| `source` | 这个选择来自哪里：`project setting` 表示本项目手动选择过，`VISUAL` / `EDITOR` 表示来自同名环境变量，`detected` 表示自动检测到 |
| `detected` | 系统中已安装、TrisMind 支持的编辑器 |
| `status` | 与编辑器的连接状态：`connected` 表示可以正常打开文件 |

没有手动选择编辑器时，TrisMind 会按下面的顺序自动选择一个：

1. `VISUAL` 环境变量指定的编辑器；
2. `EDITOR` 环境变量指定的编辑器；
3. 当前已经打开的受支持编辑器；
4. 系统中已安装的受支持编辑器。

`VISUAL` 和 `EDITOR` 是终端中常见的环境变量，许多命令行工具用它们指定首选编辑器。如果不确定当前使用的是哪个编辑器，直接执行 `status` 查看即可。

`status` 只读取信息，不修改任何设置。

### 选择编辑器

`config` 打开检测到的编辑器列表，选定后 TrisMind 会记住当前项目使用的编辑器：

```text
IDE ▸ config
  Select editor
  ● Visual Studio Code
  ○ Cursor
  ○ IntelliJ IDEA
```

确认后，之后执行 `ide <file>` 都使用这个编辑器。这个选择只作用于当前项目，不修改项目源码，也不随项目提交。取消则保持原来的选择。

### 退出编辑器管理

`exit` 回到进入 `IDE ▸` 之前的提示符：

```text
IDE ▸ exit
project ▸
```

## 帮助与退出

### help

`help` 显示当前位置可以使用的命令。每个位置只列出在这里真正能执行的命令，不列出其它位置或已经不可用的命令。

```text
project ▸ help

project ▸
  help                    显示当前可用命令
  login                   登录账号
  logout                  登出当前账号
  validate [target]       校验项目或当前资源
  build                   构建提交产物
  submit [options]        提交上架
  ability                 选择或新建 Ability
  ...
```

每行左侧是命令的完整用法，右侧是一句简短说明。`help` 不接受参数，只输出文本，不修改任何文件。

### exit

`exit` 离开当前位置，回到进入之前的地方。

```text
Workspace ▸ exit
project ▸
```

| 当前提示符 | 结果 |
|---|---|
| Ability、Node 或其它资源 | 回到进入该资源之前的提示符 |
| `Workspace ▸`、`Session ▸`、`IDE ▸` | 回到进入管理位置之前的提示符 |
| `project ▸` | 退出 TrisMind |

退出 TrisMind 不删除项目文件、工作区、会话或登录状态，下次在同一目录启动时仍然可用。运行层的退出规则见 [4.6](4-6-run.md)。

普通输入状态下按 `Ctrl+D` 也会直接退出 TrisMind。确认界面打开时，按键先由该界面处理。

## 下一步

账号、工作区和编辑器准备好后，项目就可以进入发布流程：校验、测试、构建、提交和运行。这部分命令见[项目生命周期命令](4-4-project-commands.md)。
