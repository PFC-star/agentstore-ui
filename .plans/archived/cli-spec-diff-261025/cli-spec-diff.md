# DevKit CLI 4.1–4.5 规范—当前原型详细差异审计

> **权威基线：** `docs/cli/4-1-command-system.md` ～ `docs/cli/4-5-resource-commands.md`  
> **审计对象：** 当前工作树 `原型/devkit/` 包；安装入口为 `trismind = devkit.cli:main`（`原型/pyproject.toml:20-24`）  
> **日期：** 2026-10-25  
> **范围：** 本报告只分析，不修改产品代码。工作树本来已有大量未提交修改，本报告按当前磁盘状态审计。

---

## 0. 先说结论

当前原型不是“什么都没做”：全屏 TUI、页面栈、footer 交互面板、真实文件脚手架、部分校验、Git workspace、build 打包、IDE launcher、部分资源 CRUD 都可复用。

但它实现的是一套更早的 **`project → Node/Workflow → run`** 产品模型，而最新文档要求的是 **`project → Ability → Node`**。这导致问题不是“补几个命令”，而是四类结构性错位：

1. **命令真相源分裂：** 执行 allowlist、router、help、completion 各自维护，已出现“help 有、执行不了”“handler 有、入口不可达”“补全表有、UI 不触发”。
2. **资源模型错位：** Ability 完全缺失，Node 在错误的 scope/目录中，Workflow 是最新规范之外的旧资源。
3. **真实逻辑与 mock 混杂且无边界标识：** init/build/workspace Git 是真的；login/run/test/submit/MCP 核心流程大量是固定输出或模拟成功。
4. **契约测试基线过时：** 当前 31 个 `test_document_contract` 用例通过，但它们验证的是上一轮 TODO 收敛后的旧契约，不等于符合这五份最新文档。

### 0.1 统计口径

做了两层统计：

1. **严格语义差异：** 每个可独立失败的规范行为计一项，用于回答“差了多少”；
2. **实施工作包：** 将强依赖、应一起改的差异合并成一个实现单元，用于排期。正文按 **49 个工作包** 展开；严格逐项矩阵共 **51 项**。

| 章节 | 严格语义差异 | 部分实现 | 未实现 | 与文档有出入 | 原型额外项 |
|---|---:|---:|---:|---:|---:|
| 4.1 命令系统 | 7 | 3 | 1 | 2 | 1 |
| 4.2 Shell 命令 | 6 | 1 | 2 | 3 | 0 |
| 4.3 通用命令 | 17 | 8 | 2 | 6 | 1 |
| 4.4 项目命令 | 5 | 3 | 0 | 2 | 0 |
| 4.5 资源命令 | 16 | 5 | 3 | 6 | 2 |
| **合计** | **51** | **20** | **8** | **19** | **4** |

正文把相互依赖的条目合并为 49 个实施工作包；例如 Workspace snapshot/diff/revert 在严格矩阵里拆开，在正文里合并为同一个版本管理工作包。

> 另外有 **12 个跨章节“可用原型补充项”**，它们不计入文档符合率，见第 6 节。

### 0.2 最优先处理的 8 件事

1. **P0：** 建立单一 `CommandSpec` 注册表，统一执行、help、补全、签名和 scope。
2. **P0：** 将 scope 模型改为 `project → Ability(id) → Node(id)`；冻结并迁移旧 Workflow/顶层 Node。
3. **P0：** 按 4.2 重做启动三态：已有项目打开、空目录原子生成、非空非项目拒绝写入。
4. **P0：** 给所有多文件 mutation 建立事务层，保证取消/失败零部分结果。
5. **P0：** 修复 `!` 的无权限 `shell=True` 执行，至少接入 Policy、确认、cwd 和 timeout 契约。
6. **P1：** 补齐 Session `new`，并重做 Workspace/Session 的真实持久化和删除边界。
7. **P1：** 让 validate 成为唯一一致性引擎，build/submit/resource create 全部复用。
8. **P1：** 将 login/run/test/submit/MCP 的“永远成功 mock”改成可注入 success/failure/timeout 的明确 sandbox adapter。

---

# 1. 4.1 命令系统

规范依据：`docs/cli/4-1-command-system.md:3-204`。

## 1.1 已有、可以保留的基础

- 非 run 页面已使用裸词，run 页面使用 slash；路由边界存在（`原型/devkit/app.py:885-915`）。
- pending panel 会优先接管输入，面板答案不会进入命令历史（`原型/devkit/app.py:782-789,1537-1680`）。
- fuzzy match、Levenshtein、候选排序已有算法（`原型/devkit/ui/completion.py:18-65,199-256`）。
- line editor 已覆盖 Enter、Tab、Esc、方向键、Ctrl-C/D 等基础按键（`原型/devkit/input/line_editor.py:16-49,81-194`）。
- 页面栈和全局命令从资源页返回的基础路由可复用（`原型/devkit/app.py:1003-1039`）。

## 1.2 详细差异

### 4.1-01｜命令元数据有四套真相源

- **状态：** 与文档有出入｜**P0**
- **文档要求：** 当前 prompt 的可执行命令、help 和补全必须完全一致；无效命令不执行、不修改状态、也不出现在候选中（`4-1:65-74,92,144`；`4-3:350-366`）。
- **当前实现：** execution allowlist/page map 在 `原型/devkit/app.py:29-54,120-169`；router 在 `:772-1138`；补全表在 `原型/devkit/ui/completion.py:68-196`；help 又手写于 `原型/devkit/commands/handlers.py:13784-13929`。
- **直接后果：** `/switch` 有 handler 但被 run allowlist 拦截；DevKit help 宣传 version/upgrade，但 `_cmd_available` 不允许；多个 handler 永远不可达。
- **要实现：** 引入单一 `CommandSpec`：`name/aliases/scopes/signature/args/completion/destructive/handler/help/order`；执行、help、补全、未知命令建议和契约测试都从它生成。
- **验收：** 对每个 scope 自动断言 `executable == help == completion`；任意新增命令只改一处注册表。

### 4.1-02｜scope 树不是规范的 Ability/Node 模型

- **状态：** 与文档有出入｜**P0**
- **文档要求：** `project ▸ → Ability(<id>) ▸ → Node(<id>) ▸`；Node 只能经当前 Ability 进入（`4-1:35-72`; `4-5:11-23,63-78,171-185`）。
- **当前实现：** project 直接暴露 `node` 和 `workflow`，页面 map 有 Node/Workflow，没有 Ability（`原型/devkit/app.py:40-54,124-129`）。
- **要实现：** 用显式 scope stack 表示 `ProjectScope / AbilityScope(id) / NodeScope(ability_id,node_id) / ToolScope / McpScope / ...`；移除 project 根的 Node 入口；Workflow 进入迁移/隐藏策略。
- **验收：** project help 无 `node`/`workflow`；`ability` selector 后才能进入 Node；不同 Ability 可有同名 Node 且不会串 scope。

### 4.1-03｜prompt 文案和默认目标语义不符

- **状态：** 与文档有出入｜**P1**
- **文档要求：** 固定 prompt 集合，Ability/Node 必须显示对象 id；当前对象是后续命令默认目标（`4-1:48-72`）。
- **当前实现：** Node/Workflow 使用旧对象标签；大多数 page prompt 由 `current_page.lower()` 生成，所以实际是 `tool/session/ide` 等小写，Workspace 只有特定分支大写。资源页状态由多组 page/current 字段组合；没有 Ability id，也没有规范的 owning Ability 绑定（`原型/devkit/app.py:174-270`）。
- **要实现：** prompt 由 scope object 单点渲染；Node scope 同时持有 `ability_id` 与 `node_id`；handler 不再自行猜当前对象。
- **验收：** 任一 scope 的 prompt、help target、validate target 和 exit parent 一致；重启恢复后不出现悬空对象 prompt。

### 4.1-04｜非 run 命令补全基本不可用

- **状态：** 非 run 裸词补全未实现；Enter 候选行为与文档有出入｜**P1**
- **文档要求：** 输入前缀即出现当前上下文匹配候选，Up/Down、Enter、Tab、Esc 行为固定（`4-1:76-94`）。
- **当前实现：** slash completion 在非 run 明确禁用（`原型/devkit/app.py:1381-1389`），而非 run 使用裸词，却没有裸词命令补全；状态栏仍宣传 Tab 补全（`原型/devkit/ui/statusbar.py:208-223`）。即使候选存在，Enter 仍按当前 buffer 直接提交，不会像规范那样先接受并执行选中候选；现有测试还锁定了这一反向行为（`原型/devkit/input/line_editor.py:90-96`; `原型/devkit/app.py:1471-1480,1682-1694`; `原型/devkit/tests/test_p3.py:200-212`）。
- **要实现：** completion controller 接收当前 scope 和 tokenizer cursor；命令位对裸词匹配；候选只来自当前 CommandSpec。候选打开时 Enter=接受并执行、Tab=只补全文本不执行、Esc=关闭并保留输入。
- **验收：** 在 Project/Ability/Node/Workspace/MCP 等每个 scope 输入 1–2 个字符均只显示合法命令；Esc 保留文本；候选打开时 Up/Down 不浏览历史。

### 4.1-05｜参数补全是静态表，缺少级联动态 provider

- **状态：** 部分实现｜**P1**
- **文档要求：** workspace/session/snapshot/resource/file 都是动态候选；`diff` 选 workspace 后只显示该 workspace 的 snapshot（`4-1:96-130`）。
- **当前实现：** `PARAM_SPECS` 是独立静态表（`原型/devkit/ui/completion.py:115-196`），大量条目在当前路由下不可达；缺少以已解析参数驱动下一参数候选的统一机制。
- **要实现：** 每个 argument 定义 async/sync completion provider，输入为 scope、已解析 AST 和当前 token；snapshot provider 必须依赖 workspace id。
- **验收：** 删除 workspace 后候选立即消失；`diff ws_a <Tab>` 不出现 ws_b 的 snapshot；文件补全严格限制项目内路径。

### 4.1-06｜tokenizer/参数解析不一致

- **状态：** 部分实现｜**P1**
- **文档要求：** 空格分隔、带空格值可引用；相似命令不得自动执行（`4-1:132-144`）。
- **当前实现：** router 只 split 一次，handler 混用 `split`、`split(maxsplit=...)`、`shlex.split`；前导空白不会被 prefix classifier 清理（`原型/devkit/input/prefixes.py:18-28`; `原型/devkit/app.py:885-888,1095-1100`）。
- **要实现：** 统一 tokenizer + typed parser；集中处理 quotes/escape/flags/重复 flag/未知 flag/缺参；parse failure 不进入 handler。
- **验收：** `submit --note "修复 行程"` 在所有入口解析一致；畸形引号、重复互斥 flag、未知 flag 返回稳定错误且零副作用。

### 4.1-07｜未知命令纠错链路实际被绕过

- **状态：** 部分实现｜**P2**
- **文档要求：** 拒绝无效输入并展示最接近候选，绝不自动执行；非 run 自然语言不发给 Agent（`4-1:144`）。
- **当前实现：** fuzzy/Levenshtein 有实现，但 run allowlist 在 correction 之前拒绝未知 slash（`原型/devkit/app.py:903-915,953-962`）；非 run 的建议也没有和 CommandSpec 同源。
- **要实现：** parse → scope lookup → exact/alias → suggestion 的统一链路；建议只展示，不替用户执行。
- **验收：** `buid` 显示 `build`；`delte` 在不同 scope 只建议合法 delete；自然语言在 project 被拒绝，在 run 才进入 Agent。

### 4.1-08｜历史不是“按项目、本地持久化”

- **状态：** 部分实现｜**P1**
- **文档要求：** 执行命令按项目本地保存；空输入时 Up/Down 浏览；表单名称/路径/描述不入历史；不写项目目录/提交（`4-1:146-150`）。
- **当前实现：** history 只在进程内，最多 100 条（`原型/devkit/app.py:73-75,811-816,1481-1502`）；不在 `AppState`，重启丢失；`bash_history` 虽持久化但补全读 shell history 文件而非它（`原型/devkit/state.py:101-108`; `prefixes.py:195-238`）。
- **要实现：** 全局状态目录下以 canonical project id 分区的 history store；仅在 command successfully submitted 后写；panel/masked input 永不写。
- **验收：** A/B 两项目历史隔离；重启保留；MCP secret、Config masked value、workspace path 表单不出现于历史。

### 4.1-09｜交互面板输入所有权已实现，但 mutation 原子性未统一

- **状态：** 部分实现｜**P0**
- **文档要求：** selection/input/confirmation 打开时独占输入；Esc 返回原 prompt，零文件/记录/部分结果（`4-1:152-181`）。
- **当前实现：** footer ownership 基础正确；但 Node/Skill/Tool/MCP/Knowledge 等 create/delete 直接在 final path 逐个 mkdir/write/rmtree，没有共同 staging/rollback（`原型/devkit/commands/handlers.py:8351-8369,8431-8456,8514-8538,8993-9047,10131-10161,11312-11344`）。因此 UI 取消可靠不等于命令内部失败也原子。
- **要实现：** `MutationTransaction`：prepare 到临时目录/内存，validate 后原子 replace；state 与文件一起 commit；cancel 只丢弃 draft。
- **验收：** 在 create/delete/import/build 每一步注入异常，磁盘和 state 都与命令前完全一致；Esc 不留下目录或 id 消耗。

### 4.1-10｜存在规范外前缀、alias 和未接线快捷键

- **状态：** 原型额外项｜**P0（`!` 安全）/P2（其余清理）**
- **当前实现：** 非 run 还有 `!`、`@`、`#`；`!` 会在项目 cwd 通过 `subprocess.run(..., shell=True)` 真实执行，30 秒 timeout，但没有 scope restriction、Policy 或确认（`原型/devkit/input/prefixes.py:182-192`; `app.py:976-991`）。alias handler 不可达且不展开；Shift-Tab/Shift-Enter/Alt-Enter/F keys 被 normalize/宣传但 event loop 不处理（`prefixes.py:18-28`; `handlers.py:13253-13280`; `line_editor.py:19-29,223-240`; `app.py:1456-1786`）。
- **处理建议：** `!/@/#/NORMAL` 若保留，应明确列为“扩展能力”，不得污染 4.1 命令清单；`!` 必须经过 Policy/确认/cwd sandbox；不可用快捷键从 UI 移除或真正接线；删除死 alias，除非另立规范。
- **验收：** UI 不宣传不可触发行为；扩展前缀有权限、帮助和测试；规范 help 与扩展 help 分区。

---

# 2. 4.2 Shell 命令

规范依据：`docs/cli/4-2-shell-commands.md:1-159`。

## 2.1 详细差异

### 4.2-01｜`trismind` 没有执行目录三态判定

- **状态：** 与文档有出入｜**P0**
- **文档要求：** 有 `trismind/config.yaml` 打开；空目录原子生成最小项目；非空无 marker 拒绝且零写入（`4-2:14-31`）。
- **当前实现：** App 启动时总把 cwd 注册为 current project 并进入 project scope，即使 marker 不存在（`原型/devkit/app.py:724-737`）；用户再执行额外 `init`。
- **要实现：** 把 launch resolver 放在 TUI 启动前；使用 `os.scandir` 判空，只认 marker；错误时不创建 state/project record。
- **验收：** 三种目录状态分别测试；`.DS_Store`、`.git`、`node_modules` 都算非空但不是项目；失败目录 hash 不变。

### 4.2-02｜最小项目结构只能通过额外 `init`，且模板模型不同

- **状态：** 未实现｜**P0**
- **文档要求：** 空目录 `trismind` 直接生成 general Ability/respond Node、Prompt、Policy、Config、basic test、空资源目录与 workspace（`4-2:33-66`）。
- **当前实现：** `init` 有真实文件生成（`原型/devkit/commands/handlers.py:1563-1739`），但模板基于旧 Node/Workflow 体系且不是 shell 启动事务。
- **要实现：** 建立 canonical template manifest，生成最新 Ability/Node 目录；先在 staging 构建并 validate，再移动到 cwd。
- **验收：** 精确目录快照匹配文档；任一文件写入失败时 cwd 恢复原空状态；生成后直接进入 `project ▸`。

### 4.2-03｜`trismind demo` 位置、参数和内容语义不同

- **状态：** 与文档有出入｜**P1**
- **文档要求：** 仅在“当前空目录”生成规范旅游规划 demo，并进入 project；非空拒绝；失败恢复空目录（`4-2:68-122`）。
- **当前实现：** 支持可选 target 与 `--setup-only`，默认目标不是 cwd；如果目标已经含 `trismind/config.yaml` 会直接复用；复制逐项发生且无回滚。安装文档还定义默认 `~/agents/travel-guide-agent`（`原型/devkit/cli.py:28-53,80-89`; `docs/INSTALL-PACKAGE.md:59-74`）。Bundled demo 仍是顶层 Node/Workflow 形状，而非 `abilities/guide_planning/...`。
- **要实现：** canonical `demo` 无目标参数，以 cwd 为唯一目标；若要保留 `--setup-only/target`，标为扩展并不得改变默认规范行为；更新 bundled demo 到 Ability 模型。
- **验收：** 空/非空/已有项目/写失败四种用例；demo 通过完整 validate 且可以创建 workspace/session 后 run。

### 4.2-04｜`--version` 输出不完整

- **状态：** 部分实现｜**P2**
- **文档要求：** 固定两行 `TrisMind DevKit <version>` 与 `Agent Core <version>`，不读项目，exit 0（`4-2:124-139`）。
- **当前实现：** argparse 能输出包版本，但 Agent Core 在 TUI handler 里硬编码，shell 入口没有可靠的双版本来源（`原型/devkit/cli.py:56-78`; `handlers.py:14154-14158`）。
- **要实现：** build metadata 同时携带 CLI/Core version；shell handler 固定两行输出；禁止读取 cwd。
- **验收：** 任意 cwd 输出字节一致，恰好两行，exit 0；版本来自打包 metadata 而非 handler 常量。

### 4.2-05｜`upgrade` 是说明文字，不是升级事务

- **状态：** 未实现｜**P1**
- **文档要求：** check latest、download、原子替换、失败保留旧版本；必要时下次启动列出项目迁移文件并确认（`4-2:141-159`）。
- **当前实现：** outer CLI 只打印 reinstall 指引（`原型/devkit/cli.py:91-95`）；TUI upgrade 也明确是 mock（`handlers.py:440-460`）。
- **要实现：** provider-aware upgrader（pipx/uv tool/standalone）+ staging install + health check + swap；project migration 采用版本化 migration plan，必须先 preview/confirm。
- **验收：** up-to-date、可升级、check 失败、download 失败、health check 失败、迁移取消六类用例；任何失败仍可启动旧版本。

---

# 3. 4.3 通用命令

规范依据：`docs/cli/4-3-common-commands.md:1-382`。

## 3.1 详细差异

### 4.3-01｜Account：login 是固定账号 mock，logout 输出也不符合契约

- **状态：** 与文档有出入 / 部分实现｜**P1**
- **文档要求：** login 打印 URL、尝试开浏览器、3 秒 fallback、等待 callback、持久化账号；已登录只显示账号（`4-3:17-39`）。logout 要打印被登出的账号；未登录时精确输出 `not logged in`（`4-3:41-54`）。
- **当前实现：** login 直接设置 `alice@example.com`，没有浏览器/callback/auth；重复 login 返回错误而不是显示账号（`原型/devkit/commands/handlers.py:402-424`）。logout 会清本地字段，但只输出 `logout done`，未登录也走泛化错误（`:431-438`）。
- **要实现：** AuthAdapter（prototype 可 fake）提供 device/browser URL、callback future、timeout/cancel、token store；UI 明确 mock/sandbox 状态。logout 先捕获账号再清 credential，输出规范两种结果，不能改项目/workspace/session。
- **验收：** success、browser open failure、timeout、cancel、already logged in；登录态跨项目保留且 secret 不进入 state JSON 明文。logout 输出账号，第二次输出 `not logged in`，其他 state 字节不变。

### 4.3-02｜Workspace 新建的路径约束和清空事务不完整

- **状态：** 部分实现 + 原型额外 mode 模型｜**P0**
- **文档要求：** 支持项目内/外目录；禁止项目根及祖先；检查 writable/duplicate/source overwrite；非空目录展示 count/size 后确认清空（`4-3:56-60,117-159`）。
- **当前实现：** parser 主要接受 `--path/--mode`，规范的 positional `new ./workspace/guide` 不会按预期使用该路径；没有完整 root/ancestor/duplicate/writable 验证，且 registry record 可在 mkdir 成功前写入。非空目录面板只显示 Cancel/Continue，不给 count/size/永久删除说明；Continue 会保留原文件并可能添加 `.git`，与规范的 **Clear and create** 相反。另仍保留 versioned/direct/readonly mode 和默认 initial snapshot（`handlers.py:3836-3884,4048-4053,4272-4300,4597-4649`; `app.py:581-617`）。
- **要实现：** 收敛为 `new [path]`；canonical path + symlink containment；清空先移动到临时备份，workspace 初始化成功后才删除备份。
- **验收：** project root、其祖先、重复 canonical path、unwritable、解析后落到受保护 project source 的 symlink 被拒绝；合法的 project 外 workspace（包括合法 symlink target）仍允许；取消和初始化失败均保留原目录。

### 4.3-03｜Workspace list 缺 created/modified/session/完整 snapshot 字段

- **状态：** 部分实现｜**P2**
- **文档要求：** id/path/created/目录最新修改时间/file count/size/全部 snapshots/绑定 sessions（`4-3:75-115`）。
- **当前实现：** file count/size 是实时目录扫描，Git chain 也实时读取；实际缺口是没有 `created`、目录 `modified`、bound sessions，且 Git history 只显示最近四条，不是全部 snapshot（`handlers.py:3975-3994,4531-4565`; `state.py:24-30`）。
- **要实现：** WorkspaceSummary service，明确 follow-symlink 策略、不可读文件错误和大目录扫描上限；稳定排序。
- **验收：** fixture 精确断言全部字段、`(none)`、相对/绝对路径显示以及只读性。

### 4.3-04｜snapshot/diff/revert 有真实 Git 基础，但语法和删除语义需重做

- **状态：** 部分实现｜**P1**
- **文档要求：** snapshot message omission 打开输入；diff 三种 forms；revert 确认列出 unsaved changes 与之后 snapshots，并删除后续 snapshots（`4-3:161-210`）。
- **当前实现：** 使用真实 Git commit/diff/revision（`handlers.py:3886-3962,4706-4799`），这是可复用基础；但 snapshot 对外直接暴露短 Git hash，不是稳定 `snap_NNN`；无 snapshot 参数的 diff 默认 oldest snapshot 对 `HEAD`，不是选择两个版本，且 `--stat` 不提供规范的明确 added/modified/deleted 分类；revert 选中后立即 `git reset --hard`，没有影响确认，不清 untracked 文件，也不删除后续 snapshot metadata（`handlers.py:4179-4212,4438-4475,4747-4799`）。
- **要实现：** 明确 SnapshotRepository；diff resolver 区分 current 与 snapshot；revert 先生成 impact plan，确认后 reset + prune records 原子提交。
- **验收：** 覆盖三种 diff；revert 后工作树字节级匹配目标、后续 snapshot 不可见、session 仍存在、project source 不变。

### 4.3-05｜Workspace delete 的“只删记录、保留文件、级联 session”边界未形成单一服务

- **状态：** 部分实现｜**P1**
- **文档要求：** 显示 bound sessions；确认后删 workspace/session records，实际目录和文件保留（`4-3:212-234`）。
- **当前实现：** 确认模型主要只有 id/path；删除 workspace 后并不删除绑定 session，而是把它们的 `workspace` 字段置空，造成孤儿 session；实体文件确实会保留（`handlers.py:4311-4345`）。
- **要实现：** `delete_workspace_record(id)` 统一生成 impact + 原子更新 state；明确不调用任何 filesystem delete。
- **验收：** 删除后 state 无 workspace/绑定 sessions，目录 hash 完全不变；取消零变化；其他 workspace/session 不受影响。

### 4.3-06｜Session `new` 完全缺失于页面命令面

- **状态：** 未实现｜**P1**
- **文档要求：** `new [name] [--workspace id]`；省略时分别打开输入/选择器；无 workspace 时停止；名字可重复、id 唯一、绑定不可改（`4-3:240-277`）。
- **当前实现：** Session page map 只有 `list/delete/help/exit`（`原型/devkit/app.py:40-54`）；session list/delete 在 `handlers.py:14072-14152`。
- **要实现：** SessionRepository + footer two-stage wizard；workspace completion/selector；生成稳定 unique id；不自动创建 workspace。
- **验收：** name supplied/omitted、workspace supplied/omitted、无 workspace、重复 name、取消；重启后记录仍在。

### 4.3-07｜Session list/delete 的 runtime 边界和字段不完整

- **状态：** 部分实现｜**P1**
- **文档要求：** list 显示 id/name/workspace/last input/modified；delete 正在运行的 session 必须拒绝，且只删 record（`4-3:254-296`）。
- **当前实现：** 有持久化 list/delete 和 footer confirmation，但记录缺 canonical `name/modified`；没有 active-run deletion guard。更严重的是 workspace switch 会直接改当前 session 的 workspace 绑定，违反“绑定创建后不可变”（`原型/devkit/state.py:158-181`; `handlers.py:4155-4177,14107-14153`）。
- **要实现：** Session state machine `idle/running/stopping/ended`；list 从 repository 读取；delete precondition 依赖真实 run ownership。
- **验收：** running session 删除返回稳定错误；ended session 删除不触碰 workspace 文件；list 不读取 workspace。

### 4.3-08｜IDE 选择顺序、重名 selector 和项目边界不完整

- **状态：** 部分实现｜**P1**
- **文档要求：** project explicit → VISUAL → EDITOR → running supported → installed supported；重名 bare filename 打开 selector；escaping project 拒绝；配置仅本地（`4-3:302-339`）。
- **当前实现：** `ide config` 从四个硬编码选项写全局 `state.ide_name`，但 `_ide_open_file` 完全不读取这个选择；它只看项目源码里的 `ide_command`、`VISUAL`、`EDITOR` 或 `code`，所以用户选 Cursor 也未必启动 Cursor。status 也不报告真实 source/availability/connection。bare filename 重名直接取第一个（`handlers.py:10555-10660`; `state.py:89-92`）。
- **要实现：** IDE resolver 返回 candidate + source + connection status；所有路径 resolve 后检查 project containment；重名走 footer selector；project preference 存到本地 project-state。
- **验收：** 每级 precedence 独立测试；absolute path 仍必须项目内；重名可选择；无 IDE 时打印绝对路径且不改 prompt。

### 4.3-09｜help 与 `?` 别名不符合“精确等于可执行命令”

- **状态：** 部分实现｜**P1**
- **文档要求：** `help`/`?`；当前 prompt + 完整签名 + 描述；只显示 `help` 不重复 `?`（`4-3:341-366`）。
- **当前实现：** resource page 会把精确的 `?` 转成 help，但 project/root 的 `?` 没有 handler，会落到 invalid plain text；help 又是与 dispatch 分离的手写表，并未输出文档要求的 terminal documentation hyperlinks（`app.py:1054-1068,1094-1138`; `handlers.py:13784-13929`）。
- **要实现：** 从 CommandSpec 渲染；parser 只把完整 token `?` 解析为 help alias，`?foo` 不隐式执行别的功能。
- **验收：** 每 scope snapshot test；对 help 中每条签名做可执行性探测；`?` 输出与 help 相同。

## 3.2 已符合、应保留的退出行为

`exit` 已能 pop resource/management page 或在 project 退出，空 buffer Ctrl+D 也会退出；active panel 在 line editor 前接管按键。当前没有证据表明 4.3 的 exit/Ctrl+D 契约存在实际缺口，因此不列为待实现项（`handlers.py:13952-13973`; `app.py:1465,1528-1529,1537-1561`）。

---

# 4. 4.4 项目命令

规范依据：`docs/cli/4-4-project-commands.md:1-280`。

## 4.1 已有、可以保留的基础

- validate 已有真实文件存在性/部分 schema/reference 检查（`handlers.py:1318-1397`）。
- build 会生成 manifest 和真实 ZIP（`handlers.py:7490-7557,7625-7644`）。
- submit 已有 semver/preflight 形状和本地状态记录（`handlers.py:8115-8197`）。
- Test/Config/资源页的 footer 基础可以继续使用。

## 4.2 详细差异

### 4.4-01｜validate target/scope 仍基于旧 Node/Workflow 模型

- **状态：** 与文档有出入｜**P0**
- **文档要求：** project target 包含 config/policy/prompt/knowledge/skill/tool/ability/test；Ability/Node scope 有固定默认目标；MCP 归 Tool（`4-4:16-67`）。
- **当前实现：** target parser 围绕 `node/workflow/tool/skill...`，没有 Ability、named Knowledge；未知 target 会落回 whole-project validation，而不是拒绝。页面 routing 还让 MCP/Prompt/Config/Test 无法执行 validate，Skill/Tool 又要求 name，不能 bare validate collection（`handlers.py:1318-1386`; `app.py:40-50`）。当前契约测试仍验证旧 targets（`原型/devkit/tests/test_document_contract.py:257-270,344-353`）。
- **要实现：** Validator registry 以新 resource graph 为输入；`ability` 包含其 Nodes；单 Node 只能在 Ability→Node scope 校验；project 无 node/mcp 独立 target。
- **验收：** 文档 target 表参数化测试；不存在 target 在校验前失败并列出合法项；scope 默认值逐页验证。

### 4.4-02｜validate 深度、错误 taxonomy 和完整 check tree 不够

- **状态：** 部分实现｜**P1**
- **文档要求：** scope→file→check；每 check 为 ✅/❎；稳定 error code/location/message；任一 error 阻断 build（`4-4:69-141`）。
- **当前实现：** 文件/部分字符串/schema 检查是真实的，但 Skill/Tool/Prompt/Knowledge 等验证常直接报告成功或只检查存在，未覆盖完整 taxonomy/reference/load error。
- **要实现：** `ValidationIssue(code,path,line,field,message)`；各 resource validator 不直接打印；renderer 统一输出 tree/summary；build 只消费 report。
- **验收：** 为 9 个规范 error code 各建 fixture；成功仍输出完整 checklist；可选未使用资源不显示空错误组。

### 4.4-03｜Test 页缺 delete，run 是固定成功模拟

- **状态：** 部分实现｜**P1**
- **文档要求：** list/new/run/run --case/delete/exit；run 执行真实 case、失败显示 expected/actual（`4-4:143-165`）。
- **当前实现：** Test page map 为 `list/run/new/help/exit`，无 delete（`原型/devkit/app.py:50`）；duplicate `new` 会静默生成 `-2/-3` 而非拒绝；list 缺 name/latest result；发现测试文件但执行总打印成功和固定时长，不评估 YAML（`handlers.py:7223-7322,7438-7468`）；还有规范外 `run --failed` 旧语义。
- **要实现：** TestCaseRepository + deterministic runner interface；prototype 至少执行 schema/fixture assertion，不得永远成功；补 delete impact confirmation。
- **验收：** 一通过一失败 fixture；all 按 id 排序；`--case` 只跑一个；不存在/无 case 错误；delete 只删目标 YAML。

### 4.4-04｜build 有真实产物，但 last-good 原子替换和 manifest 契约不完整

- **状态：** 部分实现｜**P1**
- **文档要求：** full validate→collect→manifest/package；写 `.trismind/builds/`；同版本仅在新 build 全成功后替换（`4-4:167-198`）。
- **当前实现：** 会生成 manifest/ZIP，但参数被静默忽略；build 使用另一套 blocker 而非统一 validation report，会先改 generated files，再直接写 manifest 和未版本化 `<project>.zip`，无 staging/rollback。manifest 也缺完整 inventory/digest/build-time/Config version，资源仍是顶层 Node/Workflow（`handlers.py:7490-7650`）。
- **要实现：** `BuildService` 在临时目录生成；manifest 包含规范 metadata/version/inventory/digests/time；zip 与 manifest 一致；成功后 atomic rename。
- **验收：** 在 validate、manifest、zip、swap 四阶段注入失败，旧 artifact hash 不变；成功 package 可按 manifest 重算全部 digest。

### 4.4-05｜submit 事务模型与规范不同，不只是缺真实上传

- **状态：** 与文档有出入｜**P0**
- **文档要求：** bump/version 互斥、默认 patch/note；validation/build/preflight/upload/remote accept 后才更新 Config 和 artifacts（`4-4:200-260`）。
- **当前实现：** parser 没有拒绝同时传 `--bump` 与 `--version`；版本从 `AppState.current_version` 而非 Config 读取；没有执行同版本 build/package；本地 preflight 后打印 100% upload，再更新 prototype state，不发网络请求，也不把 Config/manifest/package 对齐（`handlers.py:8115-8221`; `state.py:38-41`）。
- **要实现：** StoreAdapter；prototype fake 也必须模拟 accepted/rejected/network timeout/version conflict；Config/artifact commit 在 remote accepted 后一次完成。
- **验收：** flag 互斥立即拒绝；每阶段失败 Config 与 last-good build 不变；成功时 Config/manifest/package/remote record 同版本。

### 4.4-06｜资源入口包含旧 `workflow/node`，缺 Ability 路由

- **状态：** 原型额外项 + 缺失｜**P1**
- **文档要求：** project 入口为 ability/skill/tool/knowledge/prompt/policy/config；Node 只经 Ability，MCP 只经 Tool（`4-4:266-280`）。
- **当前实现：** project allowlist 有 `node`、`workflow`，没有 `ability`（`原型/devkit/app.py:124-129`）。
- **要实现：** 添加 ability selector/create；删除 project node/workflow 可见入口；MCP 保持 Tool 子页。
- **验收：** project help/补全/执行三者命令集一致；输入 `node`/`mcp` 不执行且给出进入父级的 remediation。

---

# 5. 4.5 资源管理命令

规范依据：`docs/cli/4-5-resource-commands.md:1-768`。

## 5.1 共性差异

### 4.5-01A｜create atomicity 未实现

- **状态：** 未实现｜**P0**
- **文档要求：** new/add 只有完整目录/base files 生成并 validate 成功后才可见；失败或取消无不完整目录（`4-5:29-35`）。
- **当前实现：** Node/Skill/Tool/MCP/Knowledge 都直接在 final path 逐步 mkdir/write，没有 staged validation 或 rollback（`handlers.py:8351-8369,8514-8538,8993-9047,10131-10161,11312-11344`）。
- **要实现：** ResourceRepository + same-filesystem staging；validate staged tree 后 atomic promote。
- **验收：** 每类资源在每个 mkdir/write/validate 阶段注入失败；list/scanner 看不到新对象，旧文件 hash 不变，staging 被清理。

### 4.5-01B｜delete/reference-repair atomicity 未实现

- **状态：** 未实现｜**P0**
- **文档要求：** delete 先列 target/references；资源删除与引用修复全成或全不成（`4-5:49-61`）。
- **当前实现：** Skill/Tool/Knowledge 直接 rmtree/unlink 且不完整 repair；Node 遇到引用时阻塞而不是修复；MCP delete 只删 state 不删 config，之后从磁盘复活（`handlers.py:8431-8456,8653-8659,9078-9093,9656-9665,9721-9735,12190-12214,13667-13697`）。
- **要实现：** ReferenceIndex 先生成 impact plan；所有改写文件、resource tombstone 和 state 在一个 MutationTransaction 中 validate/commit。
- **验收：** 对每种 reference replacement/final remove 注入失败，资源和引用文件 hash 全部恢复；取消零变化。

### 4.5-02｜Ability 资源完全缺失

- **状态：** 未实现｜**P0**
- **文档要求：** selector/new/list/switch/validate/node/delete/exit；目录 `abilities/<id>/`，拥有 Nodes（`4-5:63-169`）。
- **当前实现：** 无 Ability page/handler/model；当前是 project-level Node/Workflow。
- **要实现：** Ability aggregate、id validator、selector、scaffold、list/switch、nested validation、delete reference repair；Config 引用迁移。
- **验收：** 无 Ability 时 selector 只有 New；创建后进入 `Ability(id) ▸`；两个 Ability 可各有同名 Node；删除回 project 且 references 全修复。

### 4.5-03｜Node 的所有权、目录、命令面和文件模型都错位

- **状态：** 与文档有出入｜**P0**
- **文档要求：** Node 只能属于一个 Ability，目录 `abilities/<ability>/nodes/<id>/`；required 3 files + optional requirements/dod；命令 new/list/switch/validate/delete/exit（`4-5:171-259`）。
- **当前实现：** Node 全局唯一并位于 `nodes/<id>/`；prompt 文件嵌在 `prompts/`，没有规范的 `description.md`，当前 validation 还把 DoD 当 required。Node 被顶层 Workflow 引用。页面省略 canonical `new`，额外提供 `ide/run`；由于没有 Ability context，page exit 和 confirmed delete 通常回 Project（`app.py:41`; `handlers.py:200-219,10853-10954,11262-11359,11768-11823,13684-13697`）。
- **要实现：** NodeRepository key 改为 `(ability_id,node_id)`；迁移 `prompt.md/description.md/requirements.md/dod.md`；删除 Node 时更新 owning ability.yaml/ability.md 并 pop 到 Ability。
- **验收：** duplicate 只在同 Ability 拒绝；optional 缺失不报错、存在 malformed 报错；删除失败零变化。

### 4.5-04｜Skill scaffold 接近，但 validate 只是存在性检查

- **状态：** 部分实现｜**P1**
- **文档要求：** `SKILL.md + scripts/templates/references/assets`；validate frontmatter/body、引用存在、脚本 parse、path confinement（`4-5:261-342`）。
- **当前实现：** new/list/delete 有真实文件行为（`handlers.py:8317-8458`），但 bare `Skill ▸ validate` 会以空 name 失败，不会校验全集；named validate 主要只检查 `SKILL.md` 后硬编码报告 frontmatter/layout 成功。list 也缺 description、SKILL.md path、四类 resource count 和完整 Ability/Node `used_by`；旧 import 是 placeholder。
- **要实现：** Markdown frontmatter parser、引用解析、脚本按扩展名 parse、symlink/path confinement、ReferenceIndex。
- **验收：** 缺文件、坏 frontmatter、坏脚本、越界引用各产生规范 issue；list 不执行脚本、不隐式 validate。

### 4.5-05｜Skill list/delete 缺完整引用和原子 repair

- **状态：** 部分实现｜**P1**
- **文档要求：** list 包含资源计数和引用 Ability/Node；delete 显示并修复引用，原子完成（`4-5:298-342`）。
- **当前实现：** 有 list/delete，但引用模型仍是旧 Node/Workflow，repair 不是统一事务。
- **要实现：** 从新 Ability/Node schema 构建反向引用；delete plan 与 commit 分离。
- **验收：** fixture 有多 Ability/Node 引用；确认前只读；成功后所有引用消失且项目 validate 通过。

### 4.5-06｜Local Tool 的目录和 scaffold 不是 `tools/local/<id>/`

- **状态：** 与文档有出入｜**P1**
- **文档要求：** local Tool 与 MCP 分 namespace；创建 `tools/local/<name>/tool.py|README.md`（`4-5:344-383`）。
- **当前实现：** 真实创建 tool.py/README 和 contract，但沿用旧 `tools/<name>`/registry import 模型；list 枚举 `tools/` 的所有直接子目录，所以 `tools/mcp` 可能被当成本地 Tool，且没有规范要求的 local/MCP 两段展示（`handlers.py:8503-8648`）。
- **要实现：** 迁移 scanner/scaffold/reference 到 `tools/local/`；明确 local/MCP 名称可相同；移除规范外 import 的可见入口。
- **验收：** 同名 local tool/MCP 共存；delete local 不触碰 `tools/mcp`；旧路径有一次性迁移诊断。

### 4.5-07｜Tool validate 没有完成规范的 parse/import/signature/type 检查

- **状态：** 部分实现｜**P1**
- **文档要求：** 文件存在、Python parse/import、callable、参数/返回类型完整、id 匹配、路径 confinement（`4-5:407-423`）。
- **当前实现：** 主要做源码字符串/contract inspection，不安全执行；部分条件放宽且 import placeholder（`handlers.py:8722-8765`）。
- **要实现：** 两阶段验证：AST 静态检查 + 隔离 subprocess import probe（timeout、clean env、禁止 project cwd 注入）；结构化 signature report。
- **验收：** syntax error/import error/missing callable/type/id mismatch/timeout/越界引用各有独立 issue；list 仍绝不 import。

### 4.5-08｜MCP add/add-json 的配置交互部分实现，但 secret/HTTPS/原子性不足

- **状态：** 部分实现｜**P1**
- **文档要求：** remote/local 分支，remote 仅 HTTPS；secret masked/no history；add-json 顶层 object+schema，失败不建目录（`4-5:442-482`）。
- **当前实现：** add/add-json 会真实写 YAML/state（`handlers.py:9783-9896,10131-10169`），但省略 name 时当前向导先问 transport/URL/command 再推导 name，而规范要求先收集显式 name；name validation/同名禁止覆盖不完整，`add-json` 可经 finalize 覆盖已有 config。parser 还支持一套额外 flags，secret 生命周期和 schema/rollback 没有统一保证。
- **要实现：** typed MCP config schema、masked field type、env reference validator；staging write+validate；禁止 token command-line 明文。
- **验收：** http URL、bad JSON、bad schema、inline token 都拒绝且零目录；masked input 不出现在 history/log/state plaintext。

### 4.5-09｜MCP discover/connect 是固定模拟

- **状态：** 部分实现｜**P1**
- **文档要求：** discover 同步真实 tool inventory，失败保留旧 inventory；connect 做 auth/handshake；两者语义分离（`4-5:484-505`）。
- **当前实现：** discover 写入固定三工具 catalog；connect auth/handshake 模拟，缺 token env 也可 ready（`handlers.py:10285-10409`）。
- **要实现：** McpAdapter 接口；prototype fake 必须支持 configurable inventory、auth fail、network fail、schema change；production adapter 再接真实协议。
- **验收：** connect 不改变 inventory；discover failure 保留旧 hash；新增 tool 默认 disabled；统计 found/added/updated/disabled 正确。

### 4.5-10｜MCP validate 缺入口，delete 会“复活”

- **状态：** 部分实现｜**P0**
- **文档要求：** `validate [name]` 离线校验；delete 删除 server 目录并原子修复 Ability/Node/Policy references（`4-5:507-536`）。
- **当前实现：** MCP page allowlist 无 validate（`app.py:45`）；list 主要输出 auth marker/exported names，缺 type/endpoint-or-command/connection/auth/discovered/enabled 完整字段；schema 只输出 capabilities/methods/enabled/control，缺 description/input/required/return/permissions（`handlers.py:9666-9698,10427-10444`）。delete 只删 state、不删 config，扫描后重建 record（`:9656-9665,9721-9735`）。
- **要实现：** 添加 offline validator；delete 使用 ResourceTransaction 删除 `tools/mcp/<name>/` + reference repair + state commit。
- **验收：** 删除后重启/list 不复活；失败目录/reference/state 全保留；validate 不联网。

### 4.5-11｜Knowledge add 的 name/path/copy/retrieval 语义不符

- **状态：** 与文档有出入｜**P1**
- **文档要求：** `add <name> <path>`；仅项目内 md/yaml 文件或目录；复制到 `knowledge/<name>/` 并更新 retrieval.yaml，失败全回滚（`4-5:538-573`）。
- **当前实现：** 有真实文件操作，但不存在 source 会静默创建 TODO Markdown；目录只计数并报告成功，不实际复制/注册（`handlers.py:8952-9047`）。
- **要实现：** 严格 source validator；copy manifest；retrieval.yaml patch in memory；validate 后一次 commit；绝不把 missing source 当 scaffold。
- **验收：** file/dir/mixed/absolute/`..`/missing/duplicate/写失败；成功保持子目录结构，失败 destination/retrieval hash 不变。

### 4.5-12｜Knowledge list/validate/preview/delete 只有部分真实闭环

- **状态：** 部分实现｜**P1**
- **文档要求：** list 格式/mtime；validate encoding/formats/retrieval/references；preview excerpts/query source lines/relevance；delete 修复三类数据（`4-5:575-629`）。
- **当前实现：** list/readability/文本匹配 preview 有真实逻辑；preview 是简单行匹配；reindex 只向 `.sqlite` 写 literal placeholder，且不在 allowlist（`handlers.py:8952-9177`）。
- **要实现：** 轻量 deterministic retrieval index（prototype 可 BM25/关键词评分）；统一 source span；delete transaction 同时处理 directory/retrieval/references；移除死 reindex。
- **验收：** preview 不调用模型、不修改文件；query 返回稳定 source+line+score；delete 后项目 validate 成功。

### 4.5-13｜Prompt 页缺规范 validate，旧 handler 又从另一入口可达

- **状态：** 与文档有出入｜**P1**
- **文档要求：** 只有 list/validate/exit；list 显示 name/path/purpose/size；编辑统一 `ide prompts/system.md`（`4-5:631-660`）。
- **当前实现：** Prompt page allowlist 只有 list/help/exit，因此页面内 bare validate 被拒绝；但 handler 里的 new/init/render-preview/edit/remove/validate 有些仍可通过 project-form（例如 `prompt remove system`）调用，属于“页内不可达、项目形式可达”，不是完全死代码。list 也不是规范的 purpose/size 字段（`app.py:46,1041-1087`; `handlers.py:9312-9574`）。
- **要实现：** 页面只注册 list/validate/exit；复用 PromptValidator；删除或迁移不可达 handler；保留显式 `ide <path>` 全局命令。
- **验收：** help/补全无 new/set/delete/render-preview；validate 与 `project validate prompt` 输出同一 report。

### 4.5-14｜Policy 命令面完全是旧契约

- **状态：** 与文档有出入｜**P1**
- **文档要求：** list/get/set/validate/exit，dot key 规则，set 全文件 validate 后写（`4-5:662-703`）。
- **当前实现：** page 只允许 validate/test/help/exit；test 是硬编码 dry-run decision，`_policy_show` 不可达（`app.py:40-54`; `handlers.py:2308-2519`）。
- **要实现：** dotted-key parser、flatten renderer、typed field validation、copy-on-write YAML patch；移除或另列规范外 `test`。
- **验收：** key completion、invalid key/scalar-to-map/invalid value、successful create/update；失败原文件 hash 不变。

### 4.5-15｜Config 只暴露 set，缺 list/get/validate 和完整类型/secret 语义

- **状态：** 与文档有出入｜**P1**
- **文档要求：** list/get/set/validate/exit；新值类型推断；敏感 key 禁 inline、masked input、全 Config validate（`4-5:707-768`）。
- **当前实现：** page map 只有 set/help/exit（`app.py:40-54`）；set 能改部分 YAML scalar/state，但不是完整 schema/secret transaction（`handlers.py:13332-13366`）。
- **要实现：** YAML path reader/writer、flatten list、masked get、JSON-like value parser、sensitive-key policy、copy-on-write validate。
- **验收：** bool/number/list/object/string 类型；existing type 保留；敏感 inline 拒绝；无 value 进入 masked input；set 不能删除。

### 4.5-16｜命名、路径、引用规则散落且不一致

- **状态：** 部分实现｜**P1**
- **文档要求：** Ability/Node/Tool/MCP/Knowledge/Skill 各有明确 name regex、uniqueness scope、目录和 reference containment（`4-5` 各资源 new/validate 小节）。
- **当前实现：** 各 handler 自行 regex/string/path 判断；Node/Workflow/Tool 路径仍是旧模型；symlink/Unicode/case collision 未形成统一策略。
- **要实现：** ResourceKind schema：id validator、namespace key、path builder、reference fields、validator；所有 create/completion/delete 使用同一 schema。
- **验收：** 参数化 name matrix；大小写敏感策略明确；symlink escape 与 duplicate namespace 测试。

### 4.5-17｜Workflow 是最新 4.5 之外的额外资源

- **状态：** 原型额外项｜**P0（存在删除正确性 bug）/P2（产品面迁移）**
- **当前实现：** project/page/help/scaffold/validate/run 都有 Workflow（`app.py:40-54,124-129`; `handlers.py:10833-11387`）。而且存在具体删除 bug：创建写 `workflows/<id>.yaml`，通用 confirmed delete 却按 `workflows/<id>/` 目录做 `rmtree`，可以报告成功但源 YAML 留在磁盘（`handlers.py:11368-11382,12209-12214,13679-13697`）。
- **处理建议：** 若产品仍需要 Workflow，应另写独立规范并避免冒充 4.5 合规；默认模式先隐藏 Workflow，并提供只读 migration。
- **验收：** 默认 4.1–4.5 命令面无 Workflow；旧项目启动能明确提示迁移；compat delete 绝不能在源文件仍存在时报告成功。

### 4.5-18｜legacy subcommand 从不同入口呈现不同可达性

- **状态：** 原型额外项｜**P2**
- **当前实现：** 通过 project-form 或 orphan handler 仍存在 Skill/Tool `import`、Knowledge `edit/reindex`、Prompt `new/init/edit/remove/render-preview`、Policy `test` 等最新 4.5 未定义命令；部分被 page allowlist 隐藏、部分仍可从另一入口调用，形成“同一功能从哪里输入决定能不能执行”的漂移（`handlers.py:8377-8411,8548-8630,9049-9177,9333-9410,2308-2337`; `app.py:40-50,1041-1087`）。
- **处理建议：** 删除这些 handler，或放入明确版本化的 extension namespace；CommandSpec 必须让 project-form/page-form 的可达性一致。
- **验收：** help/completion/dispatch 枚举完全相等；所有未声明扩展命令都稳定拒绝，不能通过换一种入口绕过。

---

# 6. 文档未写细、但“真正有用原型”必须补的 12 项

这些不是把生产系统一次做完，而是让 prototype 能可信演示成功、失败、取消和恢复。

1. **单一 CommandSpec 注册表**：scope、签名、参数、补全、handler、help、危险级别和 test id 同源。
2. **结构化 tokenizer/parser**：quotes、escape、flag、互斥、未知参数、`--`、错误 span；handler 只收 typed args。
3. **显式 scope stack**：所有 prompt/push/pop/默认 target/exit 由一个状态机驱动。
4. **统一 OperationResult**：`status/code/message/details/remediation/next_scope`；handler 不直接拼散乱 UI 文案。
5. **文件事务层**：staging、validate、atomic replace、rollback、last-good artifact；多文件命令必须可注入失败。
6. **路径安全层**：canonicalize、containment、symlink escape、项目根/祖先禁区、Unicode/case normalization。
7. **异步任务生命周期**：loading、timeout、cancel、retry、幂等键、迟到结果丢弃；适用于 login/upgrade/MCP/submit。
8. **持久化 schema**：global/project 分离、schema version、migration、锁、corruption recovery；禁止静默吞掉 save/load 异常。
9. **secret hygiene**：masked input、history exclusion、log/exception redaction、env refs、package secret scan；不能只做视觉遮罩。
10. **明确 fake adapter 边界**：Auth/Store/Runtime/MCP/Upgrade 都可先 fake，但必须显示 sandbox，并能配置 success/failure/timeout，不得永远成功。
11. **终端可访问性**：keyboard-only、resize、窄宽度、无色模式、Unicode 宽度、焦点文本；颜色不是唯一状态信号。
12. **契约测试矩阵**：每命令至少 happy/parse error/precondition failure/cancel/side effect/restart；另有 help-completion-execution 一致性和端到端旅程。

---

# 7. 建议实施路线

## Phase A｜P0：先重建契约骨架

- CommandSpec + typed parser + scope stack + OperationResult。
- 把现有 handler 包装到新 registry，先不改变业务；建立 parity tests。
- 关闭/隐藏 dead handlers、旧 alias、不可达快捷键和 Workflow 默认入口。

**完成门：** 每个 scope 的 help/completion/execution 集合自动一致；未知命令和 parse error 零副作用。

## Phase B｜P0：Shell 启动与资源模型迁移

- 重做 `trismind` 三态与原子 template generation。
- 引入 Ability aggregate，把 Node 迁到 `abilities/<ability>/nodes/`。
- 明确旧 Node/Workflow 项目的迁移策略：一次性 converter，或 prototype 明确 reset；不能静默混读。

**完成门：** 空目录启动后结构完全符合 4.2；Ability→Node 主旅程可完成 create/list/switch/validate/delete。

## Phase C｜P1：通用管理闭环

- Workspace repository/impact plan；复用现有 Git engine。
- Session new/list/delete + runtime state machine。
- IDE resolver、project-local preference、重名 selector。
- AuthAdapter fake/real 边界。

**完成门：** Workspace/Session/IDE 在重启后状态一致；删除语义不会误删实体文件。

## Phase D｜P1：资源命令与 validation graph

- 按 Skill/Tool/MCP/Knowledge/Prompt/Policy/Config 建 ResourceKind + validator。
- ReferenceIndex 和 ResourceTransaction 覆盖 create/delete/repair。
- 先让所有资源“可创建→可验证→可列出→可删除”，再做增强预览。

**完成门：** 每类资源至少一个成功 fixture 和一个失败 fixture；任何失败不留部分文件。

## Phase E｜P1/P2：项目流水线与测试收口

- validate 成为 build/submit/create 的唯一 consistency gate。
- BuildService last-good；StoreAdapter 可失败 fake。
- Test runner 不再永远成功。
- 更新文档契约测试，保留有价值的旧 UI/layout tests，删除或改写旧产品契约。

**完成门：** 下面第 8 节十条旅程全部自动化；故障注入通过。

---

# 8. 建议验收旅程

1. **首次启动：** 空目录 `trismind` → 自动生成最小项目 → `project ▸` → help/补全一致。
2. **拒绝误初始化：** 非空无 marker 目录启动 → 零文件/零 state record。
3. **资源主路径：** Ability new → Node new → Skill/Tool/Knowledge 引用 → validate → delete/repair。
4. **Workspace/Session：** new workspace → snapshot/diff/revert → new session → 删除 session/workspace，验证实体文件边界。
5. **错误恢复：** 在资源创建第 2 个文件、build zip、submit upload 分别注入失败，确认无半成品且 last-good 保留。
6. **MCP：** add → connect → discover → schema → validate → delete → 重启不复活；另跑 auth/network/discover failure。
7. **Config/Policy：** list/get/set/validate；敏感输入不进 history/log；invalid set 不改原文件。
8. **命令系统：** 每 scope 自动比较 registry/help/completion；拼写错误只建议不执行；panel 打开时方向键不走 history。
9. **重启持久化：** 项目历史隔离、IDE preference、workspace/session、login 分别按规范保留；损坏 state 可诊断恢复。
10. **终端可用性：** 80/120 列、resize、无色、keyboard-only、Ctrl-D/modal、Unicode 路径全部通过。

建议核心旅程目标：任务完成率 ≥ 85%，P0 旅程 100%；每条旅程至少覆盖一个失败状态；所有 destructive action 在确认前必须展示 impact。

---

# 9. 测试与证据说明

- 已执行：`python -m unittest discover -s /Users/amstroy/Downloads/agentstore-ui/原型/devkit/tests -t /Users/amstroy/Downloads/agentstore-ui/原型 -v`
- 结果：31/31 个 `test_document_contract` 用例通过，耗时 0.457s。
- 限制：当前环境没有 pytest；其余很多 `test_*.py` 是自定义 `main()/check()` 脚本，未被 unittest discovery 运行。
- 旧测试中仍有与当前 router 冲突的 slash 命令、旧 workspace completion 和已删除 helper 期待；不能把“31 绿”解释为全套测试绿。
- 建议新增最高价值测试：
  1. registry/help/completion parity；
  2. restart-level history/state；
  3. shell timeout/stderr/nonzero/policy；
  4. MCP delete 不复活；
  5. mutation failure injection；
  6. Ability→Node namespace；
  7. build/submit last-good；
  8. real vs fake adapter failure states。

---

# 10. 最终判断

当前原型的 **UI 基础和若干本地能力值得保留**，但命令与资源契约已发生代际变化。最不建议的做法，是继续在 14K 行 `handlers.py` 上逐条加 if/else 去“补命令”；那会继续放大 help、completion、router、handler 和测试的漂移。

正确方向是：

1. 先做单一命令/作用域/结果模型；
2. 再迁移 Ability→Node；
3. 抽出 repository/transaction/validator；
4. 最后把现有可用逻辑逐个挂回新契约。

这样既能保住现有 TUI 和真实本地实现，也能让 mock 具备可信失败路径，最终达到“可演示、可验证、可恢复、可继续工程化”的真正有用原型。
