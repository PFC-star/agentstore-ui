# CLI 4.1–4.5 差异审计发现

## 审计口径
- **权威基线：** `docs/cli/4-1-command-system.md` 至 `4-5-resource-commands.md`。
- **比较对象：** 当前原型中用户可观察到的 UI、命令行为、状态变化、错误反馈、持久化和测试。
- **差异状态：** 已实现 / 部分实现 / 未实现 / 与文档有出入 / 原型额外实现。
- **实现层级：** 纯视觉 / 可交互但无状态闭环 / mock 状态闭环 / 真实逻辑闭环。
- **补充类型：** 文档明确要求 / 从文档隐含约束推导 / 专家建议（可用原型必需）。

## 初始发现
- 项目根路径没有 `CLAUDE.md`。搜索到的 `CLAUDE.md` 仅位于隔离 worktree 或 `参考资料/claude-code/`，不作为当前仓库指导直接套用。
- 当前仓库并非典型前端项目；根目录无 `package.json`。主要原型位于 `原型/`，包含多个 Python 入口、测试脚本、说明文件和 `pyproject.toml`。
- `原型/pyproject.toml:20-24` 定义已打包 CLI 入口为 `trismind = devkit.cli:main`，wheel 包为 `devkit`；当前权威实现应以 `原型/devkit/` 包为主。包内明确分为 `commands/`、`input/`、`ui/`、状态/模型以及 16 个测试模块，具备系统化实现结构。
- `docs/GETTING-STARTED.md:21-24` 仍声称仓库没有 `pyproject.toml`，但 `原型/pyproject.toml` 已存在；运行文档自身已过期。审计命令功能时应以包入口和源码为准，另将启动文档不一致列为外围问题而非 4.1–4.5 功能统计项。
- `原型/README.md:1-4` 自称旧版历史说明，并指向 `docs/GETTING-STARTED.md`；README 中的命令清单不能直接代表当前实现。
- README 仍记录旧单文件原型的局限：全部操作基本为 mock（`原型/README.md:122-127`）、`!bash`/`@file` 未实现（同处）、状态写入 `~/.devkit_prototype_state.json`（`原型/README.md:129-141`）。这些需对照当前包实现核验，不能直接当结论。
- 可能的主入口包括 `原型/devkit_prototype.py`、`原型/devkit_v04.py` 及多个 legacy/simple/rich/curses 版本；必须通过 GETTING-STARTED、包入口、git 状态和引用关系确认当前权威原型，避免把旧文件计入现状。
- Git 工作树非常脏，当前分支 `devkit-mcp-cleanup`，包含大量用户修改、删除及未跟踪文件；本次绝不能清理/还原或把 `HEAD` 当当前原型。五份 `docs/cli` 本身也是未跟踪文件，比较必须基于当前磁盘内容。
- 根 `CLAUDE.md` 在工作树中被删除（git 状态显示 `D CLAUDE.md`）；如需了解历史指导可只读 `HEAD:CLAUDE.md`，但不能还原。
- 历史 `HEAD:CLAUDE.md` 将仓库定位为文档型原型仓库，并要求长任务使用文件计划、按证据交付；其默认文档优先级以 PRD2 为首。但本次用户明确指定 `docs/cli/4-1..4-5` 为准，因此本任务内以用户指定的五份文档覆盖历史默认优先级。
- 使用绝对路径执行 `unittest discover` 只发现并通过 31 个 `test_document_contract` 用例（0.457s）；这证明当前分支已有针对文档契约的回归测试，但不能据此断言全部测试模块通过。后续需确认其余测试是 pytest 风格、导入失败被遮蔽，还是 discovery 配置问题。
- 审计规模：5 份规范共 1,797 行；核心实现约 17,861 行，其中 `原型/devkit/commands/handlers.py` 单文件 14,323 行。需要以命令注册/分派结构为索引做映射，不能靠全文顺序阅读，否则容易遗漏或重复统计。
- `docs/TODO-implementation-20261018.md` 是基于一套旧章节命名/语义完成的实现清单，而不是当前 4.1–4.5 基线。它明确把启动语义设计成“进入 project 后手动 `init`”（`:49-59`），与当前 4.2 要求空目录执行 `trismind` 自动生成最小项目冲突。
- 旧 TODO 有意移除了项目层 `new/open/delete/edit` 并保留 `init`（`:9-16`），而当前 4.1–4.5 根本没有 `init` in-project 命令。这解释了当前原型的额外命令和 shell 初始化缺口。
- 旧 TODO 的资源模型以 Node/Workflow 为主（`:89-115`），当前规范则是 Ability→Node，且没有 Workflow 资源命令。这是结构级而非单命令级偏差，必须作为迁移主线处理，不能只补几个 help 条目。
- 旧 TODO 明确把 Policy 页收敛成 `validate/test/exit`、Config 页只留 `set/exit`（`:107-115`）；当前 4.5 要求 Policy `list/get/set/validate`、Config `list/get/set/validate`，因此 list/get 及 Policy set 是已知未实现面。
- 旧 TODO 的 Session 页面只保留 `list/delete/exit`（`:70-75`），当前 4.3 要求 `new [name] [--workspace id]`，故 Session 创建是已知缺口。
- 旧 TODO 的 workspace 命令语法（`:63-69`）仍含 mode/path 设计，与当前 4.3 `new [path]`、snapshot/diff/revert 精确定义存在偏差；需按新文档逐项重验，不能因旧契约测试全绿就判符合。
- 旧 TODO 声称契约测试通过并把旧测试排除门禁（`:140-148`），因此目前 31/31 通过仅表示“符合旧 TODO 改造后的契约”，并不证明符合用户指定的最新五份规范。
- `原型/MISSING_FEATURES.md:1-9` 自身标注为早期历史快照，后续统计不得引用其“26% 完成度”或命令缺口数字；它对应旧斜杠命令体系，与当前五份规范口径不同。

## 4.1 Command System
规范核心检查面：shell/in-project 两套命令域、基于 prompt 的上下文路由、Ability/Node 选中对象、同源 help/补全/执行、动态参数补全、按项目历史、交互面板输入所有权、命令级原子取消、上下文栈 exit，以及只有 run 层接受自然语言和 `/` 前缀（`docs/cli/4-1-command-system.md:3-204`）。

## 4.2 Shell Commands
规范只有四个 shell 入口：`trismind`、`trismind demo`、`trismind --version`、`trismind upgrade`；空目录启动/生成必须原子，非空非项目目录拒绝写入，demo 必须当前空目录生成，version 两行固定信息，upgrade 需安装级事务和延迟项目迁移（`docs/cli/4-2-shell-commands.md:1-159`）。

## 4.3 Common Commands
规范覆盖 login/logout、Workspace 完整生命周期、Session 完整生命周期、IDE 选择/打开、help/? 和 exit。关键不只是命令是否存在，还包括选择器、确认影响说明、文件保留/删除语义、Git-like snapshot/diff/revert、浏览器登录、项目外路径防护、局部设置与按项目历史（`docs/cli/4-3-common-commands.md:1-382`）。

## 4.4 Project Commands
规范项目层要求 `validate`、`test`、`build`、`submit`、`run` 及资源入口。validate 有严格 scope/target/error tree；build、submit 都以完整校验为门禁且保持上一次成功产物；submit 还要求版本、preflight、远端接受后的事务提交（`docs/cli/4-4-project-commands.md:1-280`）。

## 4.5 Resource Commands
规范资源模型为 Ability→Node，加项目级 Skill、local Tool→MCP、Knowledge、固定 Prompt、Policy、Config。创建/删除/引用修复必须原子；各资源有精确目录、命名、命令面、验证范围、退出目标和删除语义（`docs/cli/4-5-resource-commands.md:1-768`）。

## 可保留/复用的现有基础
- 全屏 TUI layout、topbar/statusbar、stream/panel 渲染与 raw-terminal 输入栈已有成熟骨架，不需要重写 UI 框架。
- footer-owned pending panel 已能隔离命令历史和输入，是实现规范选择/输入/确认模型的良好基础。
- workspace 的真实 Git snapshot/diff/revert、build 的 manifest/zip、init/resource scaffolding、validate 的部分文件检查可抽成 service 后复用。
- Skill/Tool/Knowledge/MCP 的扫描与文件 CRUD、IDE launcher、completion fuzzy matcher 均可保留算法层，但必须改为新 CommandSpec/scope/目录模型驱动。
- 旧 handler 中大量 orphan/dead 分支不应继续打补丁；迁移时应先写新 registry/service，再逐步把可用实现挂载过去，最后删除旧路由。

## 当前实现关键盘点（`原型/devkit/`）
- **权威入口：** `原型/pyproject.toml:20-21` → `devkit.cli:main`；`原型/devkit/cli.py:56-99` 再启动 `devkit.app.main`。`devkit_v04.py` 只是兼容入口。
- **四套命令真相源漂移：** execution allowlist/page map（`原型/devkit/app.py:29-54,120-169`）、router（`:772-1138`）、completion `ALL_COMMANDS/PARAM_SPECS`（`原型/devkit/ui/completion.py:68-196`）、manual help（`原型/devkit/commands/handlers.py:13784-13929`）彼此独立。
- **scope 模型错位：** 当前 project 暴露 `node`/`workflow`，页面包含 Node/Workflow；没有 Ability aggregate。Run 仅允许 5 个 slash 命令（`原型/devkit/app.py:29-33,885-915`），非 run 拒绝 slash。
- **补全/纠错：** fuzzy 算法存在（`原型/devkit/ui/completion.py:18-65`），但非 run 裸词无命令补全；unknown run slash 又在纠错前被 allowlist 拦截（`原型/devkit/app.py:903-915,953-962`）。参数表多为不可达静态定义。
- **历史/别名：** command history 只在进程内、非按项目持久化（`原型/devkit/app.py:73-75,811-816,1481-1502`）；alias handler 不可达、dispatch 不展开、动态字段不持久化（`原型/devkit/commands/handlers.py:13253-13280`; `app.py:1094-1107`; `state.py:12-123`）。
- **交互面板：** pending panel 在命令回显/历史之前接管输入，Enter/Esc 和方向键已有统一路由（`原型/devkit/app.py:782-789,1537-1680`），这是可复用基础；但 Shift-Tab/Shift-Enter/Alt-Enter/F keys 只被 normalize/宣传，事件循环未实现（`line_editor.py:19-29,223-240`; `app.py:1456-1786`）。
- **真实 side effects：** `!` 使用 `shell=True` 真实执行，且无 scope/权限/确认（`原型/devkit/input/prefixes.py:182-192`; `app.py:976-991`）；init/build/workspace Git/部分资源 CRUD 是真实文件操作。`@` 只显示路径、不会注入内容，`# memo` 只保存不消费。
- **大量 mock：** login 固定 alice、upgrade mock、usage/quota/cost 固定、diff/artifacts/search 静态；run 是 inner-kernel mock，test 永远成功，submit 不联网；MCP discover/connect 模拟（详见 handlers 对应行段 `402-489,4824-5596,7223-7322,8115-8197,10285-10409`）。
- **Shell 差异：** `trismind demo` 支持目标/`--setup-only` 且默认复制，而规范要求当前空目录；`upgrade` 仅打印重装提示（`原型/devkit/cli.py:28-53,80-95`）。启动总把 cwd 注册成项目 scope（`app.py:724-737`），不执行规范的三态判定/空目录自动生成。
- **通用命令：** login 是 mock；workspace 使用真实 Git 但有 unreachable dead branches；Session 页面缺 new；IDE 能真实调用 launcher 但 bare-name 重名直接取第一个；帮助与可执行面不一致。
- **项目命令：** init/validate/build 有真实本地逻辑；run/test/submit 的关键执行或远端阶段是模拟。validate/build 当前围绕 Node/Workflow 旧资源模型。
- **资源命令：** Skill/Tool/Knowledge/MCP 有部分真实文件 CRUD，但验证浅、import/discovery/connect 多为占位；MCP delete 只删 state 不删 config，随后会从磁盘复活（`handlers.py:9656-9665,9721-9735`）。Prompt/Policy/Config 的 page allowlist 与最新规范显著不一致。
- **状态：** 单一用户全局 JSON `~/.devkit_v04_state.json`（`原型/devkit/state.py:1-126`），保存/加载异常全部吞掉；构造 App 强制 online=true（`app.py:56-64`），不满足按项目历史/本地设置边界和可诊断性。
- **测试：** 当前 `test_document_contract.py` 31 项通过，但多项旧脚本/模块仍期待旧 slash/命令/方法；没有 registry-help-completion 一致性、重启持久化、MCP delete、shell 失败/timeout、安全策略、真实网络/runtime 等覆盖。

## 初步实施路线（待差异矩阵验证）
1. **先收敛契约层（P0）：** 建立 CommandSpec、scope stack、typed parser、统一结果/错误模型；冻结旧 Node/Workflow 命令新增功能。
2. **再修 shell 与本地状态边界（P0/P1）：** 按当前目录识别/原子初始化、demo、version/upgrade；拆分全局与项目状态、历史和 IDE 配置。
3. **迁移核心资源模型（P0）：** 引入 Ability aggregate，Node 迁到 `abilities/<ability>/nodes/`；提供一次性迁移器或明确 prototype reset 策略；隐藏/移除 Workflow 旧入口。
4. **补齐通用管理闭环（P1）：** Workspace/Session/IDE/登录的选择器、确认、持久化、失败恢复和精确删除语义。
5. **补齐资源命令（P1）：** 按 Skill/Tool/MCP/Knowledge/Prompt/Policy/Config 各自目录与 CRUD/validate 契约实现原子服务。
6. **最后接项目流水线（P1）：** validate 作为唯一一致性引擎，build/submit 复用并保证 last-good artifact；远端依赖先用可注入 fake adapter。
7. **收口（P2）：** golden help/completion、错误码、终端可访问性、迁移与旅程测试；删除旧契约测试或重写为最新规范。

## 跨章节可用性补充
除文档明示项外，最终报告需用“专家补充”单列以下最低可用闭环：
- **单一 CommandSpec 注册表：** context、签名、参数类型、补全 provider、权限/破坏性、handler、help 文案、测试 id 同源生成；禁止 app/help/completion/handler 各维护一份字符串表。
- **结构化解析：** tokenizer 必须支持引号、转义、`--flag=value`/`--flag value`（若决定支持）、重复/未知 flag、`--` 终止符；解析错误不进入 handler。
- **显式 scope 栈：** `project → Ability(id) → Node(id)`、`project → Tool → MCP`、各管理页用统一 push/pop；不能靠散落布尔值拼 prompt。
- **OperationResult/错误码：** 每个 handler 返回稳定 status/code/message/details/remediation/next_prompt，UI 只负责渲染，便于测试和未来非 TUI 调用。
- **原子文件事务：** 多文件 create/delete/reference repair/build/submit 先在 staging 目录完成并 fsync/replace；失败回滚，取消零写入。
- **路径安全：** canonicalize 后再检查 containment，显式处理 `..`、绝对路径、symlink escape、大小写/Unicode 归一和 project-root/ancestor 禁区。
- **异步任务生命周期：** 登录、升级、MCP connect/discover、submit 等要有 loading、timeout、retry/cancel、幂等键与迟到结果丢弃策略。
- **持久化契约：** 按项目状态和全局状态分库，带 schema version、迁移、锁和损坏恢复；history/IDE preference/login/session 各自遵守文档边界。
- **秘密信息：** masked input、history exclusion、日志/异常 redaction、环境变量引用、打包 secrets scan；不能只在 UI 隐藏。
- **能力适配层：** Prototype 可用 deterministic fake adapter 替代真实浏览器/网络/store/MCP，但 UI 必须明确 sandbox/mock，且能注入 success/failure/timeout，不能永远打印成功。
- **可访问性/终端健壮性：** 键盘-only、窄终端重排、resize、无色模式、Unicode 宽度、焦点可见、屏幕阅读友好文本，不用颜色作为唯一状态信号。
- **契约测试矩阵：** 每命令至少 happy path + parse error + precondition failure + cancel + side-effect assertion + restart persistence；再加 golden help/completion/registry consistency 和端到端旅程。
- 每个用户动作都要有可见反馈（成功/进行中/失败/取消），异步动作显示状态且允许安全取消。
- 每个核心命令至少覆盖 happy path、一个输入错误状态、一个运行时失败状态；破坏性操作需确认与可恢复策略。
- 命令发现性应统一：帮助、补全、参数提示、未知命令纠错建议必须由同一命令元数据驱动，避免展示与执行漂移。
- 状态变化要有单一来源、前置条件、原子更新和持久化边界；mock 也要形成可信闭环，而不是只打印成功文案。
- 验收不只看“命令能敲”，还要量化核心旅程完成率、错误数、恢复能力、响应反馈和键盘可达性。
- 核心旅程建议覆盖：首次启动→创建/打开项目→检查状态→操作资源→验证结果→退出/重启后恢复；并至少验证一个错误恢复旅程。
