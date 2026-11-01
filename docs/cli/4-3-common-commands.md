# 账号、工作区、会话与编辑器

本页介绍五组命令：账号登录与退出、工作区管理、会话管理、编辑器管理，以及帮助和退出。

- [账号管理](#账号管理)：登录平台，或退出当前账号
- [工作区管理](#工作区管理)：创建运行目录，用快照记录版本，需要时回滚
- [会话管理](#会话管理)：保存每次运行的输入、状态和对应的运行目录
- [编辑器管理](#编辑器管理)：选择外部编辑器，用编辑器打开项目文件
- [帮助与退出](#帮助与退出)：查看当前位置可用的命令，离开当前位置

命令的补全、确认和取消规则见[命令体系](4-1-command-system.md)。

## 账号管理

账号用于提交项目和启动需要联网的运行。同一台机器上的所有项目共用一个登录状态。

### 登录

在任意项目位置输入 `login`，TrisMind 会打开浏览器完成登录，并把账号绑定到本机。

执行后先打印一个本地登录地址：

```text
project ▸ login
opening  http://127.0.0.1:53128/auth
waiting for browser...
```

多数情况下浏览器会自动打开。如果超过 3 秒仍未打开，可以点击终端里的链接，或把地址复制到浏览器。登录页完成授权后，终端显示绑定的账号：

```text
successfully logged in as alice@example.com
```

登录状态保存在本机，换项目不需要重新登录。已经登录时再执行 `login`，只显示当前账号，不会再次打开浏览器。需要更换账号时先执行 `logout`。

[`submit`](4-4-project-commands.md#submit)、[`run`](4-4-project-commands.md#run)，以及运行过程中访问远端服务的操作需要登录。未登录时执行这些命令会提示先登录。登录失败、浏览器无法打开或回调超时见[故障排查](4-7-troubleshooting.md#login)。

### 退出登录

`logout` 清除本机保存的登录状态，TrisMind 回到离线状态。

```text
project ▸ logout
successfully logged out alice@example.com
```

未登录时执行只显示 `not logged in`，不视为错误。退出登录不影响项目文件、工作区、会话和构建产物，本地编辑、校验、构建照常进行，只有需要登录的命令会被拒绝。

## 工作区管理

工作区是 Agent 运行时读写文件的目录。运行产生的结果、下载的素材和中间文件都写入工作区，不会改动项目源码目录。

工作区有两个特点：

- **可以放在任意位置。** 项目内的子目录、项目外的独立目录都可以。项目根目录及其上级目录不能作为工作区，项目源码目录（如 `abilities/`、`skills/`）也不能，避免运行结果覆盖源码。
- **可以记录版本。** 每个工作区都能创建快照，比较任意两个版本，需要时回滚到旧版本。

每个工作区有一个 `ws_` 开头的 id，例如 `ws_001`。后续命令都用这个 id 指定工作区，输入时可以用 `Tab` 补全。

工作区的管理命令都在 `Workspace ▸` 下执行，下面的小节按“先进入，再操作”的顺序排列。

### 进入工作区管理

在 `project ▸` 输入 `workspace`，进入工作区管理：

```text
project ▸ workspace
Workspace ▸
```

进入后提示符变为 `Workspace ▸`，此时可以使用 `list`、`new`、`snapshot`、`diff`、`revert`、`delete` 和 `exit`。这些命令不能在 `project ▸` 直接输入。

`workspace` 不接收参数，也不能从其它资源页面进入。需要离开时执行 [`exit`](#退出工作区管理)。

### 列出工作区

`list` 列出当前项目的全部工作区，并显示每个工作区的路径、时间、文件统计、快照和绑定的会话。这是了解项目运行目录现状的入口，执行后不修改任何内容。

```text
Workspace ▸ list

ws_001  workspace/guide
    created   2026-10-24 09:12
    modified  2026-10-24 16:40
    files     18 (2.4 MB)
    snapshots
      snap_001  2026-10-24 09:15  initial
      snap_002  2026-10-24 13:30  before-refactor
      snap_003  2026-10-24 16:40  final-draft
    sessions
      sess_001  东京三日游
      sess_004  京都攻略

ws_002  workspace/draft
    created   2026-10-24 14:30
    modified  2026-10-24 14:30
    files     0 (0 B)
    snapshots
      (none)
    sessions
      (none)
```

每个字段的含义：

| 字段 | 含义 |
|---|---|
| id | 工作区 id，其它命令用它指定工作区 |
| path | 工作区目录。项目内的目录显示相对路径，项目外的显示绝对路径 |
| created | 创建时间 |
| modified | 目录内容最近一次变化的时间 |
| files | 工作区内的文件数量与总大小 |
| snapshots | 已创建的快照，包含 id、时间和说明；没有时显示 `(none)` |
| sessions | 绑定到该工作区的会话；没有时显示 `(none)` |

没有工作区时，`list` 输出空列表并提示先用 `new` 创建。列表只读取磁盘状态，不会修复、清理或重建任何内容。

### 新建工作区

`new` 创建一个新的运行目录，并把它登记为工作区。创建后可以得到一个工作区 id，供快照、会话和运行使用。

```text
Workspace ▸ new ./workspace/guide
✓ created ws_003
  path workspace/guide
  snapshots (none)
```

省略路径时，`new` 打开输入界面，要求填写目录：

```text
Workspace ▸ new
  工作区路径 ▏
```

路径的写法分两种：

- **相对路径**从项目根目录开始计算。项目位于 `~/agents/travel-guide` 时，输入 `./workspace/guide` 表示 `~/agents/travel-guide/workspace/guide`。
- **绝对路径**按原地址使用，例如 `/Volumes/project-data/travel-guide`。

创建前会依次检查：

1. 路径不能是项目根目录或它的上级目录；
2. 路径不能落在项目源码目录里，例如 `abilities/`、`skills/`；
3. 路径不能与已有的工作区重复；
4. 父目录必须可写。

任何一项不满足时，命令直接拒绝，并说明是哪一条限制：

```text
Workspace ▸ new abilities
✗ workspace path must not be the project root, an ancestor, or project source: .../abilities
```

如果目标目录不存在，TrisMind 会直接创建。如果目录已存在但为空，就直接使用这个目录，不删除也不提示。只有目录里已经有文件时，才进入下一步确认。

```text
┌ Create workspace ──────────────────────────────────────┐
│ ./workspace/guide 已包含 12 个文件，共 1.8 MB          │
│                                                       │
│ 继续创建会永久删除这些文件。                           │
│                                                       │
│   Cancel                         Clear and create      │
└───────────────────────────────────────────────────────┘
```

选择 **Clear and create** 会清空目录并把它变成工作区；选择 **Cancel** 不修改目录，也不创建记录。

创建成功后停在 `Workspace ▸`。新建的工作区还没有快照，因此在创建第一个快照之前，不能比较版本，也不能回滚。创建会话时，工作区选择器会默认停在最近创建的工作区，但仍需要确认。

### 创建快照

`snapshot` 把工作区当前的文件状态记录成一个版本。有了快照，才能比较不同时间的改动，或回滚到某个时间点。

```text
Workspace ▸ snapshot ws_001 before-refactor
✓ successfully created snap_004
  workspace ws_001
  message before-refactor
```

命令的第一个参数是工作区 id，第二个参数是快照说明。说明可以省略，省略时打开输入界面要求填写：

```text
Workspace ▸ snapshot ws_001
  快照说明 ▏
```

说明用于在快照列表和补全候选中区分不同版本，写清这次快照对应的改动即可，例如 `before-refactor`、`final-draft`。

快照只记录当前状态，不修改工作区文件，也不删除之前的快照。每个工作区独立维护自己的快照列表，id 在项目内唯一。

### 比较版本

`diff` 比较工作区的两个状态，按文件列出新增、修改、删除和行数变化。它只读取文件，不修改工作区，也不创建快照。

```text
Workspace ▸ diff ws_001 snap_001 snap_002
  M      itinerary.md      +12 -3
  A      notes/day1.md     +8  -0
  base   snap_001
  target snap_002
```

参数可以逐步省略，省略的规则如下：

- `diff ws_001` 打开快照选择器，依次选择起始版本和结束版本；
- `diff ws_001 snap_001` 比较该快照与工作区此刻的文件内容；
- `diff ws_001 snap_001 snap_002` 比较两个快照。

选择工作区后，`Tab` 只显示该工作区的快照，不会混入其它工作区。省略结束版本时，“工作区此刻的文件内容”指的是磁盘上的实际状态，不需要先创建快照。

工作区还没有任何快照时，命令无法比较，并提示先执行 `snapshot <workspace_id>`。

### 回滚

`revert` 把工作区恢复到某个快照的状态。这是一次会删除内容的操作，执行前必须确认。

```text
Workspace ▸ revert ws_001 snap_002
```

只给工作区 id 时，`revert` 先打开该工作区的快照选择器；同时给出快照 id 时，直接选定该快照，但仍要经过确认界面。

确认界面会列出工作区路径、目标快照，以及将被删除的内容：

```text
┌ Revert workspace ──────────────────────────────────────┐
│ ws_001 · ./workspace/guide                             │
│ 回滚到 snap_002 · before-refactor                      │
│                                                       │
│ 将永久删除                                             │
│   • 当前未保存的文件改动                               │
│   • snap_003 · final-draft                             │
│   • snap_004 · review-complete                         │
│                                                       │
│   Cancel                              Revert           │
└───────────────────────────────────────────────────────┘
```

确认后，工作区文件恢复到目标快照；目标之后的快照和当前未保存的改动都会被删除，且无法通过 TrisMind 找回。当前内容如果需要保留，先把文件复制到工作区外，或另建一个工作区再回滚。

回滚只影响该工作区的文件和快照，不修改项目源码，也不删除会话记录。回滚完成后停在 `Workspace ▸`。

### 删除工作区

`delete` 从项目中移除一个工作区，并删除绑定在它下面的会话。工作区目录和文件不会被删除，需要清理磁盘时在系统中手动处理。

```text
Workspace ▸ delete ws_001
```

执行后先显示影响范围，再要求确认：

```text
┌ Delete workspace ──────────────────────────────────────┐
│ ws_001 · ./workspace/guide                             │
│                                                       │
│ 将删除                                                 │
│   • 工作区记录                                         │
│   • sess_001 · 东京三日游                              │
│   • sess_004 · 京都攻略                                │
│                                                       │
│ 不会删除                                               │
│   • ./workspace/guide 中的实际文件                     │
│                                                       │
│   Cancel                              Delete           │
└───────────────────────────────────────────────────────┘
```

确认后工作区从 `list` 中消失，绑定它的会话也一并移除。id 不存在时不做任何修改，只提示该工作区不存在。

### 退出工作区管理

`exit` 回到进入 `Workspace ▸` 之前的提示符：

```text
Workspace ▸ exit
project ▸
```

## 会话管理

会话保存一次运行的名称、用户输入、运行状态和对应的运行目录。运行产生的实际文件保存在工作区里，会话只记录它们的位置。

每次运行都归属于一个会话，每个会话绑定一个工作区。因此新建会话时必须指定工作区；绑定关系创建后不能修改，需要换工作区时新建一个会话。

会话的管理命令都在 `Session ▸` 下执行。

### 进入会话管理

在 `project ▸` 输入 `session`，进入会话管理：

```text
project ▸ session
Session ▸
```

进入后可以使用 `list`、`new`、`delete` 和 `exit`。离开时执行 [`exit`](#退出会话管理)。

### 列出会话

`list` 显示当前项目的全部会话，包括 id、名称、绑定的工作区、最后一次输入和最后修改时间。

```text
Session ▸ list

  id        name        workspace  modified           last input
  ────────  ──────────  ─────────  ─────────────────  ─────────────────────────
  sess_001  东京三日游  ws_001     2026-10-24 10:15   帮我排一次东京三日游
  sess_002  京都两日游  ws_001     2026-10-24 11:40   换成京都
```

| 字段 | 含义 |
|---|---|
| id | 会话 id，其它命令用它指定会话 |
| name | 创建时填写的名称，用于识别用途 |
| workspace | 绑定的工作区 |
| modified | 最后一次运行或修改的时间 |
| last input | 最后一条用户输入，便于回忆这个会话在做什么 |

没有会话时显示 `(none)`。列表只读取会话记录，不读取工作区文件。

### 新建会话

`new` 创建一个会话，并把它绑定到一个工作区。

```text
Session ▸ new 东京三日游 --workspace ws_001
✓ created sess_001
  name      东京三日游
  workspace ws_001
```

名称可以省略，省略时打开输入界面：

```text
Session ▸ new
  会话名称 ▏
```

工作区也可以省略，省略时打开工作区选择器，列表中默认停在最近创建的工作区，仍需要确认：

```text
Session ▸ new 东京三日游
  选择工作区
  ● ws_001  workspace/guide
  ○ ws_002  workspace/draft
```

名称和工作区都省略时，先询问名称，再选择工作区。整个过程中按 `Esc` 取消，不会留下会话记录。

项目还没有任何工作区时，命令停止并提示先进入 `Workspace ▸` 执行 `new`。会话创建过程不会自动创建工作区。

创建成功后，TrisMind 生成形如 `sess_001` 的唯一 id。名称只用于识别，允许重复；后续命令一律使用 id。一个工作区可以绑定多个会话，但一个会话只能绑定一个工作区，绑定关系创建后不能修改；需要换工作区时新建一个会话。

### 删除会话

`delete` 移除一条会话记录。工作区和其中的文件保留。

```text
Session ▸ delete sess_003
```

执行后显示会话名称和绑定的工作区，再要求确认：

```text
┌ Delete session ────────────────────────────────────────┐
│ sess_003 · 东京三日游                                 │
│ workspace · ws_001                                    │
│                                                       │
│ 只删除会话记录，不删除工作区和其中的文件。             │
│                                                       │
│   Cancel                              Delete           │
└───────────────────────────────────────────────────────┘
```

正在运行的会话不能删除，需要先在运行中结束，再重新执行 `delete`。删除成功后停在 `Session ▸`。

### 退出会话管理

`exit` 回到进入 `Session ▸` 之前的提示符。

## 编辑器管理

编辑器管理负责两件事：选择用哪个外部编辑器打开文件，以及把项目文件交给编辑器打开。

TrisMind 会按下面的顺序选择编辑器：

1. 你为当前项目明确选择的编辑器；
2. `VISUAL` 环境变量指定的编辑器；
3. `EDITOR` 环境变量指定的编辑器；
4. 当前已经打开的受支持编辑器；
5. 系统中已安装的受支持编辑器。

都找不到时，`ide <file>` 不报错，而是显示文件的绝对路径，提示手动打开。

### 进入编辑器管理

在 `project ▸` 输入 `ide`，进入编辑器管理：

```text
project ▸ ide
IDE ▸
```

进入后可以使用 `status`、`config` 和 `exit`。离开时执行 [`exit`](#退出-ide-管理)。

### 打开文件

不需要进入编辑器管理，直接在任意位置给出路径即可打开文件：

```text
project ▸ ide abilities/guide_planning/ability.yaml
```

`ide <file>` 接受三种写法：

- **文件名**，例如 `ability.yaml`。TrisMind 在项目内查找同名文件。
- **项目内相对路径**，例如 `trismind/config.yaml`，从项目根目录开始计算。
- **绝对路径**，按原地址使用。

路径支持 `Tab` 补全。越出项目目录的路径会被拒绝。

只给文件名且项目里存在多个同名文件时，TrisMind 不会随意选一个，而是打开选择器列出完整路径：

```text
  Select file
  ● abilities/guide_planning/nodes/collect_info/node.yaml
  ○ abilities/guide_review/nodes/collect_info/node.yaml
```

选定后启动编辑器，提示符保持不变。`ide` 不带路径只进入编辑器管理，不会猜测并打开某个文件。

### 查看状态

`status` 显示当前使用的编辑器、这个选择来自哪里、还检测到哪些编辑器，以及连接状态。

```text
IDE ▸ status

  selected   vscode
  source     project setting
  detected   vscode · cursor · intellij
  status     connected
```

`status` 只读取信息，不修改任何设置。

### 选择编辑器

`config` 打开检测到的编辑器列表，选定后 TrisMind 会记住当前项目在本机使用的编辑器：

```text
IDE ▸ config
  Select editor
  ● vscode
  ○ cursor
  ○ intellij
```

确认后，之后执行 `ide <file>` 都使用这个编辑器。这个选择只影响当前项目和当前机器，不修改项目源码，也不随项目提交。取消则保持原来的选择。

### 退出 IDE 管理

`exit` 回到进入 `IDE ▸` 之前的提示符。

## 帮助与退出

### help

`help` 显示当前位置可以使用的命令。每个位置只列出在这里真正能执行的命令，不列出其它位置或已经不可用的命令。

```text
project ▸ help

project ▸
  help                    显示当前可用命令
  login                   登录账号
  logout                  退出账号
  validate [target]       校验项目或当前资源
  build                   构建提交产物
  submit [options]        提交上架
  ability                 选择或新建 Ability
  ...
```

每行左侧是完整签名，右侧是简短说明。终端支持链接时，命令名可以直接打开本手册对应小节。`?` 与 `help` 等价，但清单里只显示 `help`，避免重复。

`help` 不接受参数，只输出文本，不改变当前位置。

### exit

`exit` 离开当前位置，回到进入之前的地方。

| 当前提示符 | 结果 |
|---|---|
| Ability、Node 或其它资源 | 回到进入该资源之前的提示符 |
| `Workspace ▸`、`Session ▸`、`IDE ▸` | 回到进入管理位置之前的提示符 |
| `project ▸` | 退出 TrisMind |

退出 TrisMind 不删除项目文件、工作区、会话或登录状态，下次在同一目录启动时仍然可用。运行层的退出规则见 [4.6](4-6-run.md)。

`Ctrl+D` 在普通输入状态下直接退出 TrisMind；确认界面打开时，按键先由该界面处理。
