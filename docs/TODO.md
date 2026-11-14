# 原型待改清单（第四章文档驱动）

本文件记录第四章用户文档改写过程中确定的原型改动。原则是：文档描述的是最终产品行为，原型按本清单对齐；在原型完成之前，文档先按目标状态书写。

标注方式：`【交互】` 需要改变按键或界面流程，`【日志】` 需要改变输出格式或字段，`【行为】` 需要改变命令的实际处理逻辑。每项末尾注明对应的文档位置。

## 一、通用输出规范

- [ ] 【日志】所有数值带单位，例如 `18 files · 2.4 MB`、`2.1 MB`、`1.2s`；不再输出裸数字。依据：[4.3](cli/4-3-common-commands.md#列出工作区)
- [ ] 【日志】所有路径输出绝对路径，不再出现 `./workspace/guide` 这类相对写法。依据：[4.3](cli/4-3-common-commands.md#列出工作区)
- [ ] 【日志】列表统一采用「名称标题行 + 缩进字段」的块状格式，取消需要用户自己对齐的宽表格；多条记录之间空一行。依据：[4.3](cli/4-3-common-commands.md#列出会话)、[4.5](cli/4-5-resource-commands.md#列出-ability)
- [ ] 【日志】`❎ error` 使用红色渲染，`✅ successful` 使用绿色；同一文档内不混用 `✅/❎` 与 `✓/✗` 表达同一语义。依据：[4.4](cli/4-4-project-commands.md#校验输出)
- [ ] 【日志】跨项目共享的对象必须标出所属项目，例如工作区下的会话列表增加 `project` 列。依据：[4.3](cli/4-3-common-commands.md#列出工作区)
- [ ] 【日志】错误输出支持结构化定位字段：`error`（错误类型）、`message`、`file`、`line`、`expected`、`allowed`、`fix`，按错误类型输出其中相关项。依据：[4.4](cli/4-4-project-commands.md#错误信息)
- [ ] 【日志】创建、修改、删除的成功提示统一为 `✓ created` / `✓ updated` / `✓ deleted`，详细信息在下一行缩进输出。依据：[4.5](cli/4-5-resource-commands.md#新建-ability)
- [ ] 【日志】对照类输出统一使用 `from` / `to`、`modified` / `added` / `deleted`、`before` / `after`，不使用 `base`、`target`、`M`、`A` 等 Git 术语。依据：[4.3](cli/4-3-common-commands.md#比较版本)

## 二、启动与项目创建

- [ ] 【日志】`trismind --version` 的 DevKit 行在右侧显示是否有新版本：有新版本显示版本号（`0.4.3 available`），已最新显示 `up to date`，无法联网显示 `not checked`。依据：[4.2](cli/4-2-shell-commands.md#查看版本)
- [ ] 【日志】`trismind upgrade` 的 `current`、`latest`、`done` 三行同时输出 TrisMind DevKit 和 Agent Core 两组版本，升级后分别显示 `0.4.2 → 0.4.3`、`0.8.4 → 0.8.5`。依据：[4.2](cli/4-2-shell-commands.md#升级)
- [ ] 【日志】`trismind upgrade` 失败时区分 `latest checking failed` 与下载失败两个阶段，并给出原因行 `error`。依据：[4.2](cli/4-2-shell-commands.md#升级)
- [ ] 【交互】项目创建选择区隐藏普通输入框，只显示模板列表和底部 `Enter create · Esc cancel`；`Esc` 直接退出 TrisMind，不写入任何文件。依据：[4.2](cli/4-2-shell-commands.md#在空目录创建项目)
- [ ] 【行为】非空目录但没有 `trismind/config.yaml` 时拒绝启动，不修改任何文件，提示切换到空目录或已有项目目录。依据：[4.2](cli/4-2-shell-commands.md#启动-trismind)
- [ ] 【行为】删除 `trismind demo` 命令及其帮助、补全和入口分支。依据：[4.2](cli/4-2-shell-commands.md#在空目录创建项目)

## 三、命令提示区与参数补全

- [ ] 【交互】输入命令前缀时，候选区只列出当前提示符下可执行的命令和一行说明；候选区打开时上下方向键不翻阅历史。依据：[4.1](cli/4-1-command-system.md#命令提示区)
- [ ] 【交互】命令候选中按 `Enter` 只把候选写入输入框，不执行；完整输入准备好后再次按 `Enter` 才执行。依据：[4.1](cli/4-1-command-system.md#命令提示区)
- [ ] 【交互】`Tab` 只打开或刷新下一项参数候选，不把候选写入输入框；命令后有没有手动空格都可以按 `Tab`。依据：[4.1](cli/4-1-command-system.md#参数提示)
- [ ] 【交互】参数候选中按 `Enter` 才写入选中值，缺少分隔空格时自动补一个。依据：[4.1](cli/4-1-command-system.md#参数提示)
- [ ] 【交互】空格键只输入空格，没有打开候选或补全的特殊行为。依据：[4.1](cli/4-1-command-system.md#命令提示区)
- [ ] 【交互】`Esc` 关闭提示区并保留已输入内容。依据：[4.1](cli/4-1-command-system.md#命令提示区)
- [ ] 【行为】参数候选按上下文过滤：工作区、会话、快照、资源和文件只显示当前范围内有效值。依据：[4.1](cli/4-1-command-system.md#参数提示)

## 四、账号

- [ ] 【行为】`login` 打开平台登录页 `https://agent.trismind/login`，不再使用本地端口回调地址。依据：[4.3](cli/4-3-common-commands.md#登录)
- [ ] 【行为】已登录时再次执行 `login` 只显示当前账号，不重复打开浏览器。依据：[4.3](cli/4-3-common-commands.md#登录)
- [ ] 【日志】`login` 输出`opening`、`waiting for browser...`、`successfully logged in as <email>` 三类行；`logout` 输出 `successfully logged out <email>`。依据：[4.3](cli/4-3-common-commands.md#登出)

## 五、工作区

- [ ] 【行为】工作区不绑定项目：`Workspace ▸ list` 列出本机全部工作区，包括其它项目使用的工作区。依据：[4.3](cli/4-3-common-commands.md#列出工作区)
- [ ] 【行为】工作区记录跨项目全局存储，`ws_` id 全局唯一。依据：[4.3](cli/4-3-common-commands.md#新建工作区)
- [ ] 【日志】`new` 成功后输出与该工作区在 `list` 中完全相同的块状条目（`path`、`created`、`modified`、`files`、`snapshots`、`sessions`）。依据：[4.3](cli/4-3-common-commands.md#新建工作区)
- [ ] 【交互】目标目录非空时弹出确认框，列出目录路径、文件数量与总大小，并提示「继续创建后，Agent 运行时可能会修改该目录中的文件」；按钮为 `Cancel` / `Continue`。选择 **Continue** 时不清空、不删除目录中的任何文件，直接把该目录用作工作区；选择 **Cancel** 时不修改目录，也不创建记录。依据：[4.3](cli/4-3-common-commands.md#新建工作区)
- [ ] 【行为】路径校验顺序固定为：是否为项目根或上级目录 → 是否落在源码目录 → 是否与已有工作区重复 → 父目录是否可写；失败时指出是哪一条限制。依据：[4.3](cli/4-3-common-commands.md#新建工作区)
- [ ] 【日志】`list` 的 `snapshots` 子表输出 `id`、`created`、`message` 三列表头；`sessions` 子表输出 `id`、`project`、`name` 三列表头；没有内容时显示 `(none)`。依据：[4.3](cli/4-3-common-commands.md#列出工作区)
- [ ] 【日志】`snapshot` 的说明参数必填，省略时打开输入界面，不允许省略提交。依据：[4.3](cli/4-3-common-commands.md#创建快照)
- [ ] 【日志】`diff` 输出 `workspace`、`from`、`to` 三行头部，正文每条为 `<变更类型>  <文件名>`，末尾输出 `N files changed`；不再输出行数增删或 `M`/`A` 标记。依据：[4.3](cli/4-3-common-commands.md#比较版本)
- [ ] 【交互】`diff <ws>` 省略快照时打开快照选择器，依次选择起始和结束版本；只给一个快照时与磁盘当前内容比较。依据：[4.3](cli/4-3-common-commands.md#比较版本)
- [ ] 【交互】`revert` 确认框只列出工作区路径、目标快照和将被删除的快照；不输出「当前未保存的文件改动」这类行，因为文件系统里的内容都已保存。依据：[4.3](cli/4-3-common-commands.md#回滚)
- [ ] 【交互】`delete` 确认框分「将删除」和「不会删除」两组，列出工作区记录、快照和绑定会话（含所属项目），并说明目录文件不会删除。依据：[4.3](cli/4-3-common-commands.md#删除工作区)

## 六、会话

- [ ] 【日志】`new` 成功后显示 `name` 和 `workspace`（带绝对路径）；`list` 输出 `name`、`workspace`、`modified`、`last` 四个字段。依据：[4.3](cli/4-3-common-commands.md#列出会话)
- [ ] 【交互】省略工作区时打开工作区选择器，默认停在最近创建的工作区，但仍需手动确认。依据：[4.3](cli/4-3-common-commands.md#新建会话)
- [ ] 【交互】名称和工作区都省略时先询问名称、再选择工作区；全程 `Esc` 取消不留下会话记录。依据：[4.3](cli/4-3-common-commands.md#新建会话)
- [ ] 【行为】一个会话只能绑定一个工作区，绑定后不可修改；需要换工作区时新建会话。依据：[4.3](cli/4-3-common-commands.md#会话管理)
- [ ] 【行为】正在运行的会话不能删除，需先从运行中结束。依据：[4.3](cli/4-3-common-commands.md#删除会话)

## 七、编辑器

- [ ] 【日志】`IDE ▸ status` 输出 `editor`、`source`、`detected`、`status` 四个字段，编辑器使用完整名称（`Visual Studio Code`、`Cursor`、`IntelliJ IDEA`）。依据：[4.3](cli/4-3-common-commands.md#查看状态)
- [ ] 【行为】自动选择顺序为：`VISUAL` → `EDITOR` → 已打开的受支持编辑器 → 系统中已安装的受支持编辑器。依据：[4.3](cli/4-3-common-commands.md#查看状态)
- [ ] 【行为】`ide <file>` 支持文件名、项目内相对路径、绝对路径三种写法；只给文件名且命中多个同名文件时打开选择器。路径越出项目时拒绝。依据：[4.3](cli/4-3-common-commands.md#打开文件)
- [ ] 【交互】系统中没有可用编辑器时，`ide <file>` 不报错，改为输出文件绝对路径并提示手动打开。依据：[4.3](cli/4-3-common-commands.md#打开文件)
- [ ] 【行为】`IDE ▸ config` 的选择只作用于当前项目，不写入项目源码，也不随项目提交。依据：[4.3](cli/4-3-common-commands.md#选择编辑器)

## 八、项目生命周期

### validate

- [ ] 【日志】输出开头增加增量说明行：`changed since last validate   3 files` 与 `reused without re-checking    39 files`；无变化时输出 `no changes since last validate`。依据：[4.4](cli/4-4-project-commands.md#校验输出)
- [ ] 【行为】复用上次校验结果：自上次校验以来未修改的文件直接视为通过，只重新检查新增和修改的文件。依据：[4.4](cli/4-4-project-commands.md#校验输出)
- [ ] 【日志】校验结果按「范围 → 文件 → 检查项」缩进展开，error 项下依次输出 `error`、`message`、`file`、`line`、`fix`。依据：[4.4](cli/4-4-project-commands.md#校验输出)
- [ ] 【日志】末尾固定输出 `summary` 块：`checked`、`successful`、`error`、`status`。依据：[4.4](cli/4-4-project-commands.md#校验输出)
- [ ] 【日志】没有使用某类可选资源时不输出空分组，也不报错；只有配置中引用了不存在的资源时才输出 `unresolved_reference`。依据：[4.4](cli/4-4-project-commands.md#校验输出)
- [ ] 【行为】`validate <target>` 在任意提示符下可用，target 支持「资源类型」和「资源类型.名称」两种写法；在集合资源位置可以只写名称。target 支持 `Tab` 补全，不存在时列出可用目标。依据：[4.4](cli/4-4-project-commands.md#指定-target)

### build

- [ ] 【行为】`build` 先自动执行完整校验，再打包；不要求用户预先执行 `validate`。依据：[4.4](cli/4-4-project-commands.md#build)
- [ ] 【日志】`build` 输出必须先给 `validate` 段：自上次成功校验后无改动时输出 `no changes since last successful validate` 与 `status  successful`；有错误时输出校验错误并停止，再加一行 `build · status  stopped · validation failed`。依据：[4.4](cli/4-4-project-commands.md#build)
- [ ] 【日志】`build` 成功段输出各类资源计数（`version`、`abilities`、`nodes`、`skills`、`tools`、`mcp`、`knowledge`、`prompts`、`tests`），再输出 `output` 段（`manifest`、`package`、`size`），最后 `status  successful`。依据：[4.4](cli/4-4-project-commands.md#build)
- [ ] 【行为】任何检查项为 error 时不生成也不覆盖产物；再次构建同一版本时，只有新构建完全成功才替换旧产物。依据：[4.4](cli/4-4-project-commands.md#build)

### submit

- [ ] 【行为】`submit` 自带校验和打包；校验、打包、提交前检查或上传任一步失败，都不修改 Config，也不覆盖上一次成功构建。依据：[4.4](cli/4-4-project-commands.md#提交步骤)
- [ ] 【行为】`--bump` 与 `--version` 互斥，同时出现时直接拒绝；都不写时等同 `--bump patch`。依据：[4.4](cli/4-4-project-commands.md#submit)
- [ ] 【日志】输出 `validate` 段、`build` 段、`preflight` 六项检查（`login and network`、`version`、`listing info`、`permissions`、`secrets`、`package consistency`）、`upload` 段，最后 `submit successful` 段输出 `project`、`version`、`submission`、`status`、`review`。依据：[4.4](cli/4-4-project-commands.md#提交步骤)
- [ ] 【日志】`preflight` 失败时停在失败项并输出 `message`，末尾输出 `submit stopped · nothing was uploaded`。依据：[4.4](cli/4-4-project-commands.md#提交步骤)
- [ ] 【行为】自上次成功构建后没有改动时复用校验和产物，不重复执行。依据：[4.4](cli/4-4-project-commands.md#提交步骤)

### test

- [ ] 【交互】`Test ▸ list` 改为可交互区域：显示用例列表，`↑↓` 选择，`Enter` 查看运行记录，`Esc` 关闭；不再只打印一次性结果。依据：[4.4](cli/4-4-project-commands.md#列出用例)
- [ ] 【交互】选中用例后打开运行记录界面，按时间从新到旧显示 `time`、`result`、`duration`，失败的运行可展开查看差异。依据：[4.4](cli/4-4-project-commands.md#查看运行记录)
- [ ] 【行为】运行记录保存在本机，不写入用例文件；尚未运行过的用例显示 `no runs yet`。依据：[4.4](cli/4-4-project-commands.md#查看运行记录)
- [ ] 【日志】`Test ▸ run` 每条用例输出名称、结果和耗时，失败时紧跟 `expected` 与 `actual` 两行；末尾输出 `summary` 块。依据：[4.4](cli/4-4-project-commands.md#运行用例)
- [ ] 【行为】用例名称只允许小写字母、数字和下划线，且不能以数字开头；名称同时作为文件名，不再区分 id 与 name。依据：[4.4](cli/4-4-project-commands.md#新建用例)

## 九、资源命令

- [ ] 【行为】删除资源 id 概念，统一使用 name；提示符、参数、文件名和补全候选都显示 name。依据：[4.5](cli/4-5-resource-commands.md#资源管理命令)
- [ ] 【行为】创建名称必须是小写字母、数字和下划线，不能以数字开头；不符合时拒绝创建并提示合法写法。依据：[4.5](cli/4-5-resource-commands.md#新建-ability)
- [ ] 【日志】各类资源的 `list` 统一输出块状条目，字段按资源类型固定（如 Ability 输出 `description`、`nodes`、`path`）。Ability 的 `nodes` 字段同时给出数量和 Node 名称，例如 `2 nodes · collect_info, generate_itinerary`；没有 Node 时显示 `none`。依据：[4.5](cli/4-5-resource-commands.md#列出-ability)
- [ ] 【日志】`Config ▸ set` 输出 `✓ updated <key>`，并给出 `before`、`after`、`validation` 三行。依据：[4.5](cli/4-5-resource-commands.md#修改配置项)
- [ ] 【交互】创建类命令说明创建后停留在哪个提示符、生成哪些文件、哪些文件可选。依据：[4.5](cli/4-5-resource-commands.md#新建-ability)

## 十、章节结构遗留

- [ ] 【文档】`4.4` 的 `## run` 一节仍为 `【待对齐后完善】`，等 run 层（[4.6](cli/4-6-run.md)）行为定稿后补齐。
- [ ] 【文档】`4.3` 账号管理提到「在平台注册账号」，注册章节尚未建立，待产品侧确定后补链接。

## 十一、原型审计（2026-11-07）

审计范围：`原型/devkit`。实际生效的是 `commands/canonical.py` + `core/spec.py` + `services/*`（`app.py:943` 把非运行输入交给 `canonical.dispatch`）；`commands/handlers.py` 里的 `cmd_*`（约 1.4 万行）在多数命令上已不可达，历史实现不能作为行为依据。下表只列生效路径的偏差，末尾单列「原型更合理」项。

### 启动与版本

- [ ] 【日志】`trismind --version` 只有 `TrisMind DevKit 0.6.1` / `Agent Core 0.6.1` 两行，缺少最新版本列与 `available` / `up to date` / `not checked`；两列未对齐；Agent Core 与 DevKit 是同一个常量（`cli.py:55-56`、`cli.py:28`）。
- [ ] 【日志】`trismind upgrade` 输出 `current 0.6.1` / `latest …` / `done 0.6.1 → 0.6.2`，缺少产品名与 Agent Core 一行；检查失败时输出 `check failed: …` + `the current installation is unchanged`（stderr），文档要求 `latest   checking failed` + `error    …`（`cli.py:139-187`）。
- [ ] 【交互】空目录启动直接创建 minimal 模板并打印 `Created a minimal TrisMind project in <path>` / `  marker: <path>`，没有模板选择区，也没有 `Empty project` / `Travel agent` 两项（`cli.py:82-83`，`app.py:636-702` 的向导未接入该路径）。
- [ ] 【交互】目录非空且无 `trismind/config.yaml` 时打印英文三行 stderr 并 `exit 2`；TUI banner 里有中文提示但与文档措辞不同（`cli.py:97-103`，`app.py:757-763`）。

### 工作区 / 会话 / 编辑器

- [ ] 【行为】`Workspace ▸ new` 对非空目录仍然 `os.replace` + `shutil.rmtree` 永久删除原目录，按钮为 `Clear and create`（`canonical.py:1886-1904`，`services/workspace.py:344-397`）。与[4.3](cli/4-3-common-commands.md#新建工作区)冲突，优先级最高。
- [ ] 【日志】`Workspace ▸ list` 是 `field/value` 表格而不是块状条目；`files` 输出 `18 (2.4 MB)`（缺单位、用括号）；`path` 为项目内相对路径；`sessions` 子表只有 `id`/`name`，缺 `project` 列；快照子表表头为 `time` 而非 `created`（`canonical.py:1821-1877`）。
- [ ] 【行为】`Workspace ▸ list` 只列当前项目的工作区，文档要求列出本机全部（`services/workspace.py:251`）。
- [ ] 【日志】`diff` 使用 `base`/`target`、无工作区头部、快照只显示 id 不带说明、无 `N files changed` 汇总；变更为表格状态列（`canonical.py:1939-2008`）。
- [ ] 【交互】`revert` / `delete` 确认面板标题带 id（`Revert ws_001?`、`Delete workspace ws_001?`），按钮为 `Revert workspace` / `Delete record`；快照和会话只列 id，缺说明、所属项目和名称；无「将删除 / 不会删除」分组（`canonical.py:2010-2100`）。
- [ ] 【行为】`snapshot` 说明为空时仍可提交并回退用快照 id 当说明（`canonical.py:1916`，`services/workspace.py:434`）。
- [ ] 【日志】`Session ▸ list` 是表格，表头 `last input`；`workspace` 列只有 id 无路径；`new`/`delete` 的 `workspace` 同样只有 id（`canonical.py:2120-2200`）。
- [ ] 【日志】`IDE ▸ status` 字段为 `current`/`source`/`connection`/`available`，`connection` 恒为 `not_connected`；候选编辑器只支持 VS Code / Cursor / Zed / Sublime / Neovim / Vim，无 IntelliJ IDEA；`config` 面板标题 `Select IDE`（`canonical.py:2254-2288`，`services/ide.py:32-39`）。
- [ ] 【交互】`ide <file>` 同名文件选择器标题为 `Multiple files match`，选项是绝对路径，文档为 `Select file` + 项目内相对路径（`canonical.py:2233`）。
- [ ] 【日志】`login` 把 URL 单独放在 `url` 行，`opening` 行不带地址，且多一行 `auth adapter: prototype sandbox`（`canonical.py:713-714`）。

### 项目生命周期

- [ ] 【日志】`validate` 无增量说明（`changed since last validate` / `reused without re-checking` / `no changes since last validate`），无缓存，每次全量重查；无 `summary` 块（键叫 `checks`）；错误是单行 `code path message`，缺 `error`/`message`/`file`/`line`/`fix` 结构化字段；`❎` 用 DIM 而非红色；路径全为绝对路径（`canonical.py:588-690`，`core/validation.py:35-72`）。
- [ ] 【行为】`validate <target>` 只在 `project ▸` 生效；在 `Skill ▸` 等处被页面级 `validate` 遮蔽，`validate skill.x` 被当成名称；未知 target 不列出可用目标；`validate tool.<name>` 对 MCP 名也生效（`canonical.py:830-859`，`core/spec.py:401-485`）。
- [ ] 【日志】`build` 只输出一行 `resources  abilities 2 · … `，缺 `prompts` 计数、`tools 2 local · 1 MCP` 写法、`size`、`validate`/`build`/`output` 分段与末尾 `status successful`；校验失败时只抛 `validation failed; build aborted`，没有 `build  status  stopped · validation failed` 与 `fix the errors above…`（`canonical.py:861-879`，`services/build.py:61-82`）。
- [ ] 【日志】`submit` 无 `preflight` 分段与六项检查、无 `upload` 分段、无 `submit stopped · nothing was uploaded`；成功标题为 `submitted for review`，多出 `manifest`/`package`/`note` 三行（`canonical.py:881-926`，`services/submit.py:99-197`）。
- [ ] 【交互】`Test ▸ list` 是一次性表格，无 `↑↓` 选择、无 `Enter` 查看运行记录、无运行记录界面（`canonical.py:1739-1750`）。
- [ ] 【行为】用例名用 `slugify` 而非校验：`Tokyo` 静默转 `tokyo`，`tokyo-route` 和 `123abc` 被接受（`core/text.py:51-55`）；删除用例不删运行记录（`services/testrunner.py:96-103`）。
- [ ] 【日志】`test run` 耗时用毫秒（`1ms`），差异输出为 `expected to contain: '<repr>'`，无 `summary` 块，多一行 `runtime prototype (deterministic adapter)`（`canonical.py:1769-1791`）。

### 资源命令

- [ ] 【日志】所有资源 `list` 用 `format_table` 列式表格 + `─` 分隔行，文档要求块状条目（Ability、Node、Skill、Tool、MCP、Knowledge、Prompt）。
- [ ] 【日志】数值缺单位：Ability `nodes`、Skill `scripts/templates/references/assets`、Knowledge `files`、Tool/MCP `tools`/`enabled`、MCP `discover found`、Prompt `size`（`2150 B`）均为裸数字。
- [ ] 【日志】Ability `list` 把 `id` 和 `name` 并列成两列，`nodes` 只有数字、无 Node 名称，缺 `path`（`canonical.py:1023-1032`）。
- [ ] 【日志】Node `list` 缺 `entry`，`requirements`/`dod` 输出 `yes/no` 而非 `present/absent`，多出 `id`/`name` 两列（`canonical.py:1127-1145`）。
- [ ] 【日志】Path 输出无结尾 `/`，删除 Ability/Node 后报告的 `path` 是绝对路径（`services/ability.py:72,152`）。
- [ ] 【日志】Policy/Config 的 `list`/`get`/`set` 用 `repr()` 输出值，带单引号；`set` 的字段是 `previous`/`value`，Config 直接缺 `before`；敏感值掩码为 `su********et`（`canonical.py:1634-1727`，`core/yamlio.py:146-152`）。
- [ ] 【日志】`MCP ▸ discover` 输出 `discovery successful (prototype adapter)` / `found 3`，缺服务器名与 `tools` 单位；`connect` 输出 `status connected` / `server` / `address` / `adapter` 四行（`canonical.py:1411-1437`）。
- [ ] 【日志】`Knowledge ▸ add` 的 `files  18`（无单位、无大小）、`mode  copied 18 file(s)` / `registered in place (not copied)`；`list` 的 `modified` 是 ISO 时间戳（`canonical.py:1532-1558`）。

### 终端界面

- [ ] 【交互】顶部 Topbar 已被移除（`app.py:1333` `top_lines = []`），`ui/topbar.py` 仍在但无调用方。需要恢复为常驻单行：logo + 产品名 + 项目 + 会话/工作区 + 右侧在线状态与账号。
- [ ] 【交互】确认/选择面板统一为左侧竖线风格（`canonical.py:477-514`），没有文档示例中的 `┌ ─ ┐ │ └` 边框；`ui/panels.py` 的 `render_card` 无调用方。

### 与文档不一致、已按文档修正

- `validate` 的未知 target：原来提示「node 不是项目级校验目标」并给替代写法，现改为文档约定的 `unknown validation target: <x>` + `available: …`。
- 提交成功的 `review` 地址：原来指向 `https://store.trismind.local`，现改为文档中的 `https://agent-store.example/submissions/<id>`。
- 资源 `list` 的 `used_by`：Knowledge 列表按文档去掉；Skill、Tool 列表文档本身就有，保留。

## 十二、本轮完成情况（2026-11-07）

以下内容已在 `原型/devkit` 中实现并通过全部 155 个单元测试（`venv/bin/python -m unittest discover -s devkit/tests -t .`）。

### 已对齐

- 工作区创建改为非破坏式：非空目录弹「Create workspace」确认框，显示路径、文件数与总大小，提示 Agent 运行时可能修改其中的文件；按钮 `Cancel` / `Continue`；选择 Continue 后原地使用该目录，不删除、不移动任何文件。`services/workspace.py` 移除了备份与 `rmtree` 逻辑。
- 工作区、会话、Ability、Node、Skill、Tool、MCP、Knowledge、Prompt 的 `list` 全部改为「标题行 + 缩进字段」块状输出；数值带单位（`18 files · 2.4 MB`、`2 nodes · a, b`），空值显示 `none` 或 `(none)`。
- `Workspace ▸ list` 输出本机全部工作区，路径为绝对路径；会话子表带 `project` 列；快照子表表头为 `id / created / message`。
- `Ability ▸ list` 的 `nodes` 字段同时给出数量和名称。
- `Policy ▸ list` / `Config ▸ list` 去掉 `repr()` 引号；`policy get` 与 `config get` 改为 `key  value`；`set` 统一为 `before` / `after` / `validation`，Config 也补回了 `before`。
- `diff` 输出 `workspace`、`from`、`to` 头部，正文为 `added / modified / deleted`，末尾 `N files changed`；快照带说明。
- `revert` / `delete workspace` / `delete session` 的确认面板改为文档中的标题与「将删除 / 不会删除」分组，快照与会话带说明、所属项目和名称，按钮为 `Revert` / `Delete`。
- 确认与选择面板加上了 `┌ ─ │ └` 边框，CJK 按显示宽度截断；输入面板支持必填校验（快照说明为空时拒绝提交并提示）。
- `validate` 增加增量机制：`.trismind/validate-cache.json` 记录文件指纹，输出 `changed since last validate N files` / `reused without re-checking N files` / `no changes since last validate`；结果按 `project / ability · x / node · y / skill · z …` 分组，末尾固定 `summary` 块；错误给出 `error / message / file / line / field / fix` 结构化字段；`✅` 绿色、`❎` 红色。
- `build` 输出 `validate` / `build` / `output` 三段，包含 `prompts` 计数、`tools N local · M MCP`、`size` 与末尾 `status successful`；校验失败时输出 `build stopped · validation failed` 与修复提示。
- `submit` 输出 `validate` / `build` / `preflight`（六项检查逐行 ✅/❎）/ `upload`，成功块为 `submit successful` + `project / version / submission / status / review`；失败统一为 `submit stopped · nothing was uploaded`。
- `Test ▸ list` 改为块状输出（`file / runs / last`），并记录每次运行的本地历史（`.trismind/test-results/<case>.history.jsonl`），`test run` 的耗时为秒、差异改为可读的 `expected / actual`、末尾 `summary` 块；删除用例时一并删除运行记录。
- 用例名改为严格校验：只允许小写字母、数字和下划线，且不能以数字开头；演示项目中的 `basic-travel-guide` 已改为 `basic_travel_guide`。
- `trismind --version` 输出 `TrisMind DevKit 0.6.1   0.6.3 available` 形式（`up to date` / `not checked`）；`trismind upgrade` 同时显示 DevKit 与 Agent Core，失败输出 `latest   checking failed` + `error    …`。
- 空目录启动改为模板选择区：`┌ Create TrisMind project ┐`，两项 `Empty project` / `Travel agent`，`↑↓` 选择、`Enter` 创建、`Esc` 取消；成功后输出 `successfully created <template>` 与绝对路径。非 TTY 时默认 Empty project。
- 非空且非项目目录的拒绝提示改为中文，并说明「未创建或修改任何文件」。
- 常驻 Topbar 已恢复：`◆ TrisMind DevKit · 项目 · 会话 · 工作区`，右侧为账号与在线状态；窄终端自动省略末尾字段。
- `login` 输出 `opening   <url>` + `waiting for browser...`；`IDE ▸ status` 字段改为 `editor / source / detected / status`，`ide config` 面板标题为 `Select editor`，同名文件选择器为 `Select file` 且显示项目内相对路径；`MCP add` / `connect` / `discover` 的措辞与单位已对齐。

### 仍待处理

- ~~`Test ▸ list` 尚未接入按键交互~~：已接入，`list` 打印列表后同时打开选择器，`↑↓` 选择、`Enter` 查看运行记录、`Esc` 关闭。
- `trismind demo` 命令仍然保留，文档未提及；未删除以免影响现有脚本。
- `4.4` 的 `## run` 一节仍为占位，run 层输出尚未对齐。
- `4.5` 的 MCP `add` 只支持 URL / 本地命令两种交互，文档中描述的鉴权与请求头步骤未实现。
- 本机 `trismind` 指向 `~/.local/share/trismind/venv/.../site-packages/devkit` 的旧副本；测试当前源码请用 `PYTHONPATH=/Users/amstroy/Downloads/agentstore-ui/原型 trismind`，或 `cd 原型 && venv/bin/python -m devkit`。

## 十三、第二轮交互与 UI 修正（2026-11-07）

- 交互区改为面板自带输入行：打开输入面板时底部输入框让位，面板内显示 `▏` 输入行和反色块光标；`workspace`/`session`/`ability`/`node`/`skill`/`mcp`/`knowledge`/`config` 的输入都走这一套。
- 工作区改为全局解析：`snapshot`/`diff`/`revert`/`delete` 与工作区选择器不再按项目过滤，跨项目创建的 `ws_001` 也能直接使用；`session new` 可绑定任意已登记工作区。
- `validate <target>` 在任意提示符可用；集合页（`Skill ▸`、`Tool ▸`、`Knowledge ▸`）支持只写名称；未知目标统一提示 `unknown validation target` 并列出可用目标；`validate skill`/`tool`/`test` 等整类校验也有分组 ✅ 树。
- `Prompt ▸ list` 去掉 `purpose`、`status`；`Policy ▸ list` 去掉 `source`（文档同步删除）。
- Knowledge 改为单一模式：始终原地引用、不复制文件。`add` 只登记路径，输出 `source`/`files`/`config`；`list` 去掉 `external`；`delete` 只删登记与引用，不删源文件；文档同步删除两种模式、`mode`、`external` 与「项目外只读支持格式」的说明。
- 面板标题移入上边框（`┌─ Title ───┐`），底部项目名条改为 `↑↓ history · Tab complete · Ctrl+D exit` 提示，避免与 Topbar 重复。
- Topbar 改为面包屑：`◆ trismind › 项目 › 会话 › 工作区`，右侧账号与状态点；窄终端从右往左省略段。
- 打开面板时不再把面板标题重复写进消息流。

## 十四、第三轮字段与欢迎页（2026-11-07）

- `ability new` / `node new` 的输入提示由 `Ability id:` / `Node id:` 改为 `Ability name:` / `Node name:`。
- 只有 Session 和 Workspace 使用 id：`ws_` 记录新增 `name`（取自目录名），`Workspace ▸ list` 与 `new` 输出都先显示 `name` 再显示绝对路径；会话列表的 `workspace` 字段显示为 `ws_001 · guide · /abs/path`，`sessions` 子表保留 `id / project / name`。
- 删除 Skill、Tool 列表中的 `used_by` 字段（文档同步删除）。
- 模板选择区改用 `readchar` 读取按键，修复方向键被当成 Esc、无法选择模板的问题；已用伪终端验证 `↓ + Enter` 能创建 Travel agent。
- 启动欢迎页重做：ASCII 字标 + `T R I S M I N D` / 版本副标题、分隔线、欢迎语与账号、项目名与资源统计、`Quick start` 常用命令；打开已有项目和新建项目进入时都会显示。
- 与文档对齐的其它细节：`validate` 首次运行也输出 `changed since last validate` / `reused without re-checking`；`switch` / 进入 / 退出层级只改变提示符，不再额外打印 `returned to …` 之类消息；`validate`、`build`、`test run` 成功时不再打印多余标题行；Ability/Node 选择器的「新建」项显示为 `+ New Ability` / `+ New Node`；知识库删除面板显示源路径而不是目录；MCP `connect` 只输出 `status connected`。
