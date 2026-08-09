# DevKit Run 层命令实现差异清单（2026-07-05）

## 0. 范围与依据

本文件只审计进入 `run:<session_id> ▸` 之后的 Run 层命令体系，以及项目层 `/run` setup 与 Run 层状态的交界。不覆盖项目层 `/help` 白名单、项目初始化、资源页命令、提交审核、测试命令等内容。

合并依据：

- `项目管理/devkit产品交互设计.md` §13 Run 期 Waterfall、审批、计划审阅、多轮 prompt。
- `项目管理/devkit产品交互设计.md` §20.4 Run INSERT 层命令。
- `项目管理/devkit产品交互设计.md` §23.13 Run、Waterfall、审批、计划、多轮与中断。
- `项目管理/devkit产品交互设计.md` §24 命令作用域系统。
- `原型/DevKit_开发者旅程实现差异文档_20260703.md` 中 Run 相关差异。
- 当前代码实现：`原型/devkit/app.py`、`原型/devkit/commands/handlers.py`、`原型/devkit/ui/*`、`原型/devkit/tests/*`。

本文原则：**代码实现向交互设计文档靠齐**。如果当前代码和旧差异文档仍保留 `/approve`、`/approval`、`/plan-*` 等旧口径，应视为实现差异，而不是继续扩展旧命令。

## 1. 最新 Run 层命令边界

进入 `run:<session_id> ▸` 后，Run INSERT 层只允许：

```text
普通文本
/help
/mode
/artifacts
/diff
/exit
```

Run 层 `/help` 必须存在，但只能展示上面的 Run 层命令，不得展示全局层、项目层、资源页或历史命令。

Run 层明确不包含：

```text
/approve
/reject
/approval
/plan
/step
/from
/plan-edit
/plan-add
/plan-del
/plan-move
/skip
/back
/run --end

/login
/logout
/version
/upgrade
/submit
/review
/test
/workspace
/skill
/tool
/prompt
/knowledge
/policy
/sync
/build
/edit
/config
/env
/resume
```

需要交互选择时，不在 `run:<session_id> ▸` 下增加更多 slash 命令，而是进入专用页面或面板：

```text
Mode ▸       /mode 打开，选择 plan_control、approval behavior 与 capability tier
Approval ▸   模型触发 approval.required 后自动进入
Choice ▸     模型触发 user.ask 选项问题后自动进入
Confirm ▸    模型触发 yes/no 确认后自动进入
Input ▸      模型触发短文本输入后自动进入
Editor ▸     模型触发多行输入或 Plan 审阅块按 e 后进入
Plan ▸       plan_control=editable 时 Agent 产出 plan 后自动进入
```

## 2. 评论覆盖表

| Comment | 交互要求 | 本文差异项 |
|---|---|---|
| 1 | 进入 run 后输入 prompt 不再加 `/run`；需要完整 Waterfall，展示工具调用审批；固定显示计划模式 | `RUN-P0-02`、`RUN-P0-04`、`RUN-P1-01` |
| 2 | 不需要 `/approve`、`/approval`、`/reject` 命令；模型主动发起询问后进入选择页面 | `RUN-P0-01`、`RUN-P0-05` |
| 3 | `/approval` 改成 `/mode`，进入 picker 页面；选择完成后固定显示模式 | `RUN-P0-04` |
| 4 | `/step`、`/from`、`/plan-edit`、`/plan-add`、`/plan-move`、`/plan-del` 不作为命令；editable 模式用 NORMAL/INSERT 编辑和调试式键位 | `RUN-P0-06` |
| 5 | Run scope 内任务 prompt 必须是普通文本；Waterfall 要前置到主流程，并包含多次真实等待、工具权限询问和不同选择分支 | `RUN-P0-02`、`RUN-P0-05`、`RUN-P1-01`、`RUN-P1-02` |
| 6 | plan 不能突然变 editable；必须通过 `/run` setup 初始选择，或显式 `/mode` picker 切换 | `RUN-P0-03`、`RUN-P0-04`、`RUN-P0-06` |
| 7 | Plan 审阅块确认前只保留 `Start execution`、`Other information`、`e Editor`、`j/k` 和 `Exit run`；确认后才显示 `s/c`；不提供插入、删除、Regenerate 或 `/plan-*` 命令 | `RUN-P0-06` |
| 8 | Run 层需要模型能力切换：普通/basic、高级/advanced、自动/auto；通过 `/mode` picker 切换，并像 plan 状态一样固定显示 | `RUN-P0-03`、`RUN-P0-04`、`RUN-P1-03` |
| 9 | `plan:locked` 不再自动执行，也不触发模型追问；计划出来后只能 `Accept and execute` 或 `Other information` 对话补充 | `RUN-P0-06`、`RUN-P1-01` |
| 10 | `plan:editable` 主流程是模型提问、用户回答、生成计划、确认/手动修改/对话修改、单步、从当前步骤继续、审批、结束 | `RUN-P0-06`、`RUN-P1-01`、`RUN-P1-02` |
| 11 | Run scope 已经显示 `run:sess_* ▸` 后，任务 prompt 必须直接输入普通文本；主瀑布流要包含多次真实暂停、工具权限询问和不同选择分支 | `RUN-P0-02`、`RUN-P1-01`、`RUN-P1-02` |
| 12 | editable 不能在示例中突然出现；必须先经过 `/run --plan editable` setup 或 `/mode` picker 确认切换 | `RUN-P0-03`、`RUN-P0-04`、`RUN-P0-06` |
| 13 | `Choice ▸`、`Input ▸`、`Plan ▸`、`Approval ▸` 的交互要更细：无默认、无效输入停留、Esc 只暂停、分支反馈明确 | `RUN-P0-05`、`RUN-P0-06`、`RUN-P1-01`、`RUN-P1-02` |

## 3. 当前状态

截至 2026-07-06，Run 层核心命令面、模式切换、计划审阅和 market research Waterfall 原型已按最新交互设计基本收敛。本文保留各 `RUN-*` 的原始差异描述，便于追溯为什么要改；每项下方以“当前实现状态”标明是否已关闭。

已收敛的主线：

1. Run INSERT 层只允许普通文本、`/help`、`/mode`、`/artifacts`、`/diff`、`/exit`。
2. Run `/help` 存在，但只展示 Run 命令本身；不再显示“不可用命令”负向列表。
3. `/approve`、`/reject`、`/approval`、`/plan`、`/step`、`/from`、`/plan-*`、`/skip`、`/back`、`/run --end` 不再是 Run 正向命令。
4. `/mode` 进入 `Mode ▸` picker，统一切换 plan、approval 和 capability，并固定更新 Topbar/statusbar。
5. `Approval ▸`、`Choice ▸`、`Confirm ▸`、`Input ▸` 和 `Plan ▸` 已承接模型触发的等待交互，不通过额外 Run slash 命令回答。
6. `plan:locked` 会先展示计划并等待 `Accept and execute` 或 `Other information`，不会打开 `Choice ▸ user.ask`；接受后仍会在工具/网络动作前进入 `Approval ▸`。
7. `plan:editable` 已覆盖模型追问、用户回答、生成计划、对话修改、`Editor ▸` 修改、`Start execution`、确认后 `s/c` 单步/续跑、审批和结束。
8. market research Waterfall 已包含多次真实暂停、不同 Choice 分支、两次网络审批、Deny/Details 分支、三类产物、snapshot、`turn.completed` 和多轮模式继承。

仍需作为后续 P1/P2 继续跟踪的边界：

1. `RUN-P1-02` 目前覆盖了 demo 所需的 `Choice ▸`、`Confirm ▸`、`Input ▸` 和 Plan Editor 路径，但尚未把所有未来模型追问类型抽象成统一状态机。
2. `RUN-P1-06` 的 `Revert files touched in this run` 仍是原型级输出，没有执行真实 workspace 文件回滚。

## 4. P0 差异

### RUN-P0-01 Run `/help`、补全和 allowlist 已收敛

**应实现**

`run:<session_id> ▸` 下 `/help` 输出：

```text
Run commands
  plain text    append next prompt to current session
  /help         show Run commands only
  /mode         open Mode picker
  /artifacts    list artifacts produced by current run/session
  /diff         open current run diff
  /exit         exit current run and return to project scope
```

Run 补全只显示：

```text
/help
/mode
/artifacts
/diff
/exit
```

**原始实现差异**

- `app.py` 的 Run 命令可用性仍以 `global_cmds` 为基础，容易带入 `/login`、`/logout`、`/version`、`/upgrade` 等全局命令。
- 旧实现仍包含 `approve`、`reject`、`skip`、`run` 等 Run 内可用命令。
- `cmd_help()` 仍可能使用全局/项目层分组，不是 Run 专用 help。
- `statusbar.py` 曾在 Run 等待 prompt 时提示 `/test`、`/submit`，这些不属于 Run 层。
- `ui/completion.py` 仍有旧 plan 参数和旧 run 命令提示风险。

**当前实现状态（2026-07-06 已收敛）**

- `app.py` 的 `RUN_COMMANDS` 已收紧为 `help/mode/artifacts/diff/exit`。
- Run `/help` 只输出普通文本、`/help`、`/mode`、`/artifacts`、`/diff`、`/exit`；不再显示 `/login`、`/submit`、`/test`、`/approve`、`/approval`、`/reject`、`/skip`、`/back`、`/run --end` 的负向列表。
- Run completion 和 statusbar 只展示 Run 命令面，不再提示项目层或全局层命令。
- Run scope 下输入被禁止命令会返回 `command.blocked scope=run`，不会执行原 handler。
- 覆盖测试：`python -m devkit.tests.test_run_scope_commands` 的 Run help/completion/blocking 断言。

**需要修改**

- 为 Run scope 定义独立 allowlist：`help/mode/artifacts/diff/exit`。
- `/help` 根据当前 scope 输出 Run 专用表，不复用项目层 help。
- 补全、状态条、错误提示都从同一个 Run allowlist 派生。
- 输入 `/login`、`/submit`、`/test` 等命令时，必须返回 `command.blocked scope=run`，不得执行原命令。

**验收**

```text
run:sess_001 ▸ /help
```

断言：

- `/help` 输出只包含 Run allowlist。
- 以下字符串只作为负向 probe，不属于 Run 菜单、补全或旅程步骤：`/login`、`/submit`、`/test`、`/approve`、`/approval`、`/plan-add`、`/skip`、`/back`、`/run --end`。
- 负向 probe 进入 router 时必须返回 `command.blocked scope=run`，不得执行原 handler。

### RUN-P0-02 进入 Run 后 prompt 使用普通文本已收敛

**应实现**

项目层只有进入 Run 时使用 `/run`：

```text
market-research-agent ▸ /run
...
run:sess_001 ▸ 研究 AI coding assistants 的定价、定位和差异，输出 Markdown 报告和 CSV
```

进入 `run:<session_id> ▸` 后，普通文本就是下一轮 prompt，不再加 `/run`。

**原始实现差异**

- 旧示例、测试或代码路径可能仍引导用户在 Run 内输入 `/run --approval`、`/run --plan` 或 `/run --end`。
- `cmd_run()` 同时承担项目层启动和 run 内子命令，容易误创建/复用 session，而不是追加 prompt 或更新当前 run 状态。

**当前实现状态（2026-07-06 已收敛）**

- Run scope 下普通文本统一走 `append_run_prompt()`。
- Run scope 下输入 `/run "another prompt"` 会被 router 阻断为 `command.blocked scope=run`，不会新建或切换 session。
- 交互设计 §23.13 已明确：项目层直达才使用 `/run "<prompt>"`，进入 `run:sess_* ▸` 后任务输入直接写 prompt。

**需要修改**

- 在 command router 层区分项目层 `/run` 和 Run 层普通文本。
- Run 层输入 `/run ...` 应返回 `command.blocked scope=run` 或提示“当前已在 Run 中，直接输入 prompt”。
- 移除 `/run --end`，Run 结束统一 `/exit`。

**验收**

```text
market-research-agent ▸ /run
run:sess_001 ▸ 研究 AI coding assistants 的定价、定位和差异，输出 Markdown 报告和 CSV
```

期望：进入 Run 后，第一条普通文本触发 `prompt.appended` 或 `run.start`。如果实现收到 Run scope 下的 `/run "another prompt"` 负向 probe，不得新建 run，并给出“当前已在 Run 中，直接输入 prompt”的错误提示。

### RUN-P0-03 `/run` setup Mode picker 与固定状态显示已收敛

**应实现**

项目层 `/run` setup 依次输出：

```text
run.setup
Session picker
Workspace picker
Mode picker
session.started
```

`Mode picker` 同时选择：

```text
plan_control: none | locked | editable
approval behavior: auto | confirm | all
capability tier: basic | advanced | auto
```

完成后固定展示：

```text
Topbar: market-research-agent · sess_001 · ws_008:v · plan:locked · approval:confirm · capability:auto
```

**原始实现差异**

- `cmd_run()` 只有部分参数路径输出 `run.setup.resolved`。
- setup 中缺少统一 `Mode picker`；旧口径把 plan 与 approval 拆成 `plan_control.picker`、`approval mode.picker`，但进入 Run 后又试图用 `/plan`、`/approval` 修改。
- `plan_control`、`approval_mode` 未稳定写入 session/run config，后续 turn 不一定继承。
- Topbar/statusbar 未固定展示 `plan:<mode>`、`approval:<behavior>` 与 `capability:<tier>`。
- 交互设计里的主流程应先展示 `plan=locked approval=confirm`，不能在没有 setup 选择或 `/mode` 切换记录时突然进入 editable。

**当前实现状态（2026-07-06 已收敛）**

- `/run` 无 prompt 会输出 `run.setup`、`Session picker`、`Workspace picker`、`Mode picker`、`session.started`。
- setup/resolved 输出包含 plan、approval、capability 和 `mode_source`。
- Topbar/statusbar 固定显示 `plan:<mode>`、`approval:<behavior>`、`capability:<tier>`。
- `/run --capability` 支持 `basic`、`advanced`、`auto` 及中文别名，显式参数会记录 `mode_source explicit /run flags`。

**需要修改**

- 抽出 `RunSetup` 状态机。
- setup 参数直达也要输出 resolved，并写入 session config。
- headless 测试中输出 picker/resolved mock，保证可断言。
- Topbar/statusbar 从 session config 渲染当前 plan、approval 和 capability。
- 测试必须覆盖从 `plan:locked · approval:confirm · capability:auto` 到 `plan:editable · approval:all · capability:advanced` 的显式 `/mode` 切换。

### RUN-P0-04 Run 内模式切换已统一为 `/mode`

**应实现**

Run 层唯一模式切换命令：

```text
run:sess_001 ▸ /mode

Mode ▸
  Current
    plan_control   locked
    approval       confirm
    capability     auto

  Plan control
    ○ none
    ● locked
    ○ editable

  Approval behavior
    ○ auto
    ● confirm
    ○ all

  Model capability
    ○ basic
    ○ advanced
    ● auto

Mode ▸ Enter
✓ run.mode.updated
  plan_control   locked -> editable
  approval_mode  confirm -> all
  capability     auto -> advanced
  topbar         plan:editable · approval:all · capability:advanced
```

**原始实现差异**

- 差异文档旧版建议实现 `/approval` 和 `/plan`，现在应废弃。
- 代码没有 `cmd_mode()` / `Mode ▸` 状态。
- `requested_approval` 可能只影响单次 `_execute_run()`，缺持久模式状态。

**当前实现状态（2026-07-06 已收敛）**

- `/mode` 只在 Run scope 可用，直接参数如 `/mode all` 会返回 `mode.arg.invalid`。
- `/mode` 进入 `Mode ▸` picker，pending change 只有 Enter/apply 后才写入状态。
- `Mode ▸` 覆盖 plan、approval、capability，应用后输出 `run.mode.updated`、`mode_source explicit /mode` 和更新后的 Topbar。
- `/approval`、`/plan` 不在 Run allowlist、help 或 completion 中。

**需要修改**

- 新增 `/mode` Run 命令。
- 删除 Run 层 `/approval`、`/plan` 命令入口与补全。
- 将 plan_control、approval behavior 与 capability tier 写入当前 session/run config。
- `/mode` 必须进入 picker；不做静默状态修改。
- editable 计划面板只允许在 setup 已选 `editable` 或 `/mode` 已确认切换后出现。

**失败态**

```text
run:sess_001 ▸ /mode all
✗ mode.arg.invalid
  reason     /mode opens a picker; direct values are not accepted in Run scope
  fix        /mode
```

### RUN-P0-05 审批已页面化为 `Approval ▸` picker

**应实现**

模型或工具命中 `approval.required` 后自动进入 `Approval ▸`：

```text
⚠ approval.required      network.http.get
  target     https://cursor.com/pricing
  control    user_confirm
  next       Approval ▸

Approval ▸
  ○ Allow once
  ○ Allow this host for current session
  ○ Deny
  ○ Details

  ↑↓/jk move   Enter choose   Esc keep run paused

… waiting for user input
```

拒绝不需要 reason 命令：

```text
Approval ▸ Deny
✓ approval.denied
  target     network.http.get cursor.com
  effect     step blocked; run continues with fallback/local artifacts
```

**原始实现差异**

- `cmd_approve()` / `cmd_reject()` 仍是命令式 handler，且和 plan 三阶段耦合。
- approval.required 的处理可能仍依赖旧的 inline 输入或 `/approve`，没有稳定 `Approval ▸` page state。
- 旧代码里 `/skip` 可跳过 approval，这在最新交互中应删除。
- 高危动作的 session-scope 拒绝可能仍用旧 R4 风险文本；设计主轴应是 `control=user_confirm` 与具体 payload。

**当前实现状态（2026-07-06 已收敛）**

- `approval.required` 进入 `Approval ▸`，可见选项为 `Allow once`、`Allow this host for current session`、`Deny`、`Details`。
- `Deny` 不要求 reason 命令，直接输出拒绝/降级结果并保持治理轨迹。
- `Details` 展示当前目标的 policy/payload 后仍停留在 `Approval ▸`。
- `/approve`、`/reject`、`/approval`、`/skip` 在 Run scope 会被 `command.blocked`，不会回答审批。

**需要修改**

- 删除 Run 层 `/approve`、`/reject`、`/approval` 命令与补全。
- `pending_wait_block` 类型化：`approval_required` 进入 `Approval ▸`。
- `Approval ▸` 的选择项直接调用等待块 resolver。
- `Approval ▸` 不预设答案，必须停住等待用户选择。
- Deny 不接收 reason 参数，不要求用户输入额外命令。
- 高危敏感动作只展示可选项：`Allow once`、`Deny`、`Details`。

### RUN-P0-06 plan 不使用 slash 命令，应使用 Plan 审阅块

**应实现**

`plan_control=locked` 时自动进入 `Plan ▸`，但只允许确认或对话补充：

```text
Plan ▸
  Accept and execute
  Other information

Plan ▸ Other information
Input ▸ 也比较企业安全能力，并保持 CSV 字段顺序稳定
✓ plan.feedback.received
  interaction plan_feedback_not_user_ask
  next       Plan ▸ Accept and execute | Other information

Plan ▸ Accept and execute
✓ plan.accepted
  mode       locked
  next       Waterfall step 1
```

locked 不触发 `Choice ▸ user.ask`；接受执行后如果命中工具/网络权限，仍进入 `Approval ▸`。

`plan_control=editable` 时自动进入 `Plan ▸` 审阅块：

```text
run:sess_001 ▸ /mode
✓ run.mode.updated
  plan_control   locked -> editable
  approval_mode  confirm -> all
  capability     auto -> advanced

┌─ Execution plan (editable) ───────────────────────────────┐
│ > 1. Retrieve local knowledge about AI coding assistants  │
│   2. Search official pricing pages                       │
│   3. Compare positioning and differentiators              │
│   4. Export Markdown report, CSV, evidence log            │
│                                                           │
│ j/k move selected step                                   │
│ Start execution  Other information  e Editor  Exit run   │
└───────────────────────────────────────────────────────────┘

… waiting for user input
```

确认前输入 `s/c` 必须阻断：

```text
Plan ▸ s
✗ plan.not_approved
  reason     Step execution is available only after Start execution approves the plan
  fix        Start execution
```

确认后才显示执行控制：

```text
Plan ▸ Start execution
✓ plan.approved
  mode       editable
  next       Plan ▸ s step current | c continue from current
```

不再有：

```text
/step
/from
/plan-edit
/plan-add
/plan-del
/plan-move
/approve
/reject
/plan
```

**原始实现差异**

- 代码或测试仍可能保留 `_plan_add()`、`_run_plan_step_command()`、插入步骤 picker、删除确认或 Regenerate plan 等旧入口。
- `_plan_edit()` 可能写 `.trismind/runs/<run_id>/plan.yaml` 并打开 `$EDITOR`/IDE，而设计要求 Plan 审阅块按 `e` 进入统一 `Editor ▸`，文件为 `.trismind/sessions/<session_id>/plan.yaml`。
- stream/completion/test 仍可能提示 `plan-add <type> <target>`、`i/a`、`dd`、`Regenerate plan` 或旧 `/plan-*`。

**需要修改**

- Run INSERT allowlist 中移除所有 `/plan-*`、`/step`、`/from`。
- 将确认、对话补充、Editor、确认后单步/续跑转移到 `Plan ▸` page state。
- 删除 `Plan ▸ i/a` 插入面板、`Plan ▸ dd` 删除动作、`Plan ▸ Regenerate plan`。
- `Plan ▸ e` 进入统一内置 Editor，退出后输出 `edit.validation`。
- `Plan ▸ s/c` 只在 `Start execution` 确认计划后出现并实现 debug-style 单步/续跑，不暴露 slash 命令。
- `Plan ▸ Other information` 进入 `Input ▸`，以对话方式更新计划草案，不能当作 `user.ask`。

**当前实现状态（2026-07-06 已收敛）**

- Run INSERT allowlist 已阻断 `/plan-*`、`/step`、`/from`、`/approve`、`/reject`、`/skip` 和 `/run --end`。
- `Plan ▸ i/a`、`Plan ▸ dd`、`Plan ▸ Regenerate plan` 已改为 removed action，不作为正向交互。
- `Plan ▸ e` 已进入统一 `Editor ▸`，文件路径为 `.trismind/sessions/<session_id>/plan.yaml`。
- `Plan ▸ Other information` 已进入 `Input ▸`，并以 `plan.feedback.received` / `conversation_feedback` 更新 editable 计划草案。
- `Plan ▸ s/c` 在计划确认前输出 `plan.not_approved`，在 `Start execution` 后作为调试式单步/续跑操作实现，不暴露 Run slash 命令。
- 覆盖测试：`python -m devkit.tests.test_run_scope_commands` 中的 `check_plan_panel()`。

### RUN-P0-07 `/skip`、`/back`、`/run --end` 已从 Run 层删除

**应实现**

- Run 结束只用 `/exit`。
- 等待块取消或拒绝通过对应 picker 完成。
- Run 层没有 `/back`。

**原始实现差异**

- `app.py` Run 命令集仍包含 `skip`。
- `cmd_skip()` 仍可能写 `approval.resolved skip`。
- `cmd_run()` 支持 `--end`，并连接 `_end_run_with_summary()`。
- 文档、补全、测试中可能残留 `/back`、`/skip`、`/run --end`。

**当前实现状态（2026-07-06 已收敛）**

- `RUN_COMMANDS` 不包含 `skip`、`back` 或 `run`。
- Run scope 下 `/skip`、`/back` 和 `/run --end` 会被 `command.blocked scope=run`。
- 项目层兼容路径若触达 `cmd_skip()` 或 `/run --end`，只输出 removed/migration 提示，不作为 Run 正向 UX。
- `/exit` 是唯一 Run 结束入口，输出 `run.exited`、snapshot、artifact count、trace 和 `next project scope`。

**需要修改**

- 从 router、help、completion、statusbar、tests 删除 `/skip`、`/back`、`/run --end`。
- `/exit` 输出 `run.exited`，写 snapshot/artifact summary，回项目层。

## 5. P1 差异

### RUN-P1-01 Waterfall 已对齐 market research demo 主流程

**应实现**

主任务：

```text
研究 AI coding assistants 的定价、定位和差异，输出 Markdown 报告和 CSV
```

Waterfall 至少覆盖：

```text
prompt_rendered
knowledge_retrieval
editable or none: user.ask -> Choice ▸
editable: user.answer US / Custom -> plan.generated -> Plan ▸
locked: plan.accepted -> query.scoped auto/global without Choice ▸
tdc.check
tool_call market_research_exporter.prepare
approval.required network.http.get
Approval ▸ waiting without default choice
approval.granted / approval.denied / approval.details
network.http.get official pricing pages
source.gap when network is denied
tool_call market_research_exporter.export_report
file_write reports/ai-coding-assistants.md
file_write data/pricing.csv
file_write evidence/sources.jsonl
workspace_snapshot
turn.completed
```

产物：

```text
reports/ai-coding-assistants.md
data/pricing.csv
evidence/sources.jsonl
```

**原始实现差异**

- `_finish_run()` 仍可能展示 `workspace/output/comparison-table.md`、`metadata.json`、`summary.txt`。
- 默认计划仍可能使用 `web_search/url_fetcher/table_composer` 旧 demo。
- TDC、citation、secret redaction 多数是文本展示，缺可断言 OP。
- 审批、工具调用、文件写入之间缺完整因果链。
- 现有 mock 往往一次性给出结果，缺少 `Choice ▸` 和 `Approval ▸` 两类真实暂停，以及 Allow/Deny/Details/Custom 的分支反馈。

**当前实现状态（2026-07-06 已收敛）**

- market research 触发词已进入 `Choice ▸`，且 `US`、`EU`、`Global`、`Custom` 有不同 Waterfall 反馈。
- `Custom` 会进入 `Input ▸`；空输入输出 `input.validation_failed` 并保持在 `Input ▸`，不会猜默认区域。
- `plan:editable` 下，market research 触发词会先进入 `Choice ▸`；用户回答后才生成 editable `Plan ▸`。
- editable `Plan ▸` 支持 `Start execution`、`e Editor`、`Other information` 对话改计划；`s` 单步和 `c` 从当前步骤继续只在计划确认后可用。
- `plan:locked` 下，`Accept and execute` 不进入 `Choice ▸ user.ask`；它使用 `query.scoped region=auto/global`，但仍在网络工具调用前进入 `Approval ▸`。
- `US` 分支会先停在 `Approval ▸` 请求 `network.http.get https://cursor.com/pricing`。
- 第一次 `Approval ▸ Allow once` 只抓取当前 Cursor URL，然后再次停在 `Approval ▸` 请求 GitHub Copilot pricing URL，形成真实多次交互。
- 第二次选择 `Allow this host for current session` 后才继续抓取剩余官方来源、导出 `reports/ai-coding-assistants.md`、`data/pricing.csv`、`evidence/sources.jsonl`，并输出 `turn.completed`。
- `Approval ▸ Deny` 不要求 reason，输出 `source.gap`，使用本地知识降级导出。
- `Approval ▸ Details` 展示当前目标的 policy/payload 后继续停在 `Approval ▸`。
- 最新 §23.13 已把 `/mode` 显式切换前置到 editable 主流程之前，避免示例从 locked 静默跳到 editable。
- 最新 §23.13 已补充 `Choice ▸ Asia` 无效输入、`Choice ▸ Esc` 暂停、`EU` / `Global` / `Custom` 的不同查询重写反馈。
- 覆盖测试：`python -m devkit.tests.test_run_scope_commands` 中的 `check_choice_panel()` 和 `check_waterfall_artifacts()`；同时回归 `test_p2`、`test_waterfall`、`test_devkit_scope`。

### RUN-P1-02 `user.ask` 已页面化，通用抽象仍作为后续边界

**应实现**

```text
⏸ user.ask
  question   Which region should pricing focus on?
  options    US / EU / Global / Custom
  next       Choice ▸

Choice ▸
  ○ US
  ○ EU
  ○ Global
  ○ Custom

… waiting for user input

Choice ▸ US
✓ user.answer
  selected   US

Choice ▸ Custom
Input ▸ EU public sector
✓ user.answer
  selected   Custom
  value      EU public sector
```

**原始实现差异**

- `pending_wait_block` 注释有 `user.ask`，但缺稳定触发场景。
- `_dispatch_text()` 可能直接把普通文本交给 wait resolver，缺 `Choice ▸` page state。
- 默认值、超时、多选、校验失败和多行输入不完整。
- 需要禁止 UI 在 `Choice ▸` 中默认选中 US；用户必须显式选择，或 Esc 保持 run paused。

**当前实现状态（2026-07-06 部分收敛）**

- market research demo 的 `user.ask` 已稳定进入 `Choice ▸`，无默认选项。
- `Choice ▸` 对未列出的输入返回 `choice.invalid` 并保持在选择页；`Esc` 只保持 run paused，不会隐式拒绝、允许或选择默认项。
- 模型触发的 yes/no 确认已进入通用 `Confirm ▸`，无默认选项；`Maybe` 返回 `confirm.invalid`，`Esc` 只保持暂停，`No` 跳过可选步骤并回到 Run prompt，`Yes` 继续 Waterfall。
- `Choice ▸ Custom` 已进入 `Input ▸`，空输入会校验失败并保持等待。
- `EU`、`Global` 和 `Custom` 已有不同查询重写反馈。
- editable market research flow 使用 `after=editable_plan`：回答 Choice/Input 后进入 `Plan ▸`，不会跳过计划直接执行工具。
- `Plan ▸ e` 已覆盖计划审阅中的 `Editor ▸` 路径；`Plan ▸ dd`、`Plan ▸ i/a`、`Plan ▸ Regenerate plan` 应作为 removed action 负向覆盖。
- 尚未把模型触发的多行 `Editor ▸` 等所有 `user.ask` 类型都抽象成统一状态机；后续若新增更多模型追问类型，应复用当前 wait-block 页面路由，而不是扩展 Run slash 命令。

### RUN-P1-03 多轮 prompt 缺模式继承和固定状态展示

**应实现**

每轮追加：

```text
✓ prompt.appended
  session    sess_001
  turn       2
  plan       editable
  approval   all
  capability advanced
  topbar     plan:editable · approval:all · capability:advanced
```

Topbar 固定显示：

```text
plan:editable · approval:all · capability:advanced
```

**当前实现状态（2026-07-06 已收敛）**

- 多轮普通文本输入统一走 `append_run_prompt()`，输出 `prompt.appended`。
- `prompt.appended` 已包含 `session`、`turn`、`plan`、`approval`、`capability` 和固定 Topbar 状态。
- 后续 turn 继承当前 `plan_control` / `approval_behavior` / `capability_tier`：`locked` 会重新展示 Plan 并等待 `Accept and execute` 或 `Other information`，`editable` 会进入 `Plan ▸` 并等待用户确认，`none` 直接执行 Waterfall。
- 覆盖测试：`python -m devkit.tests.test_run_scope_commands` 中的 `check_multiturn_mode_inheritance()`。

### RUN-P1-04 `/artifacts` 与 `/diff` 已按当前 Run scope 输出

**应实现**

```text
/artifacts
✓ artifacts.list
  workspace  ws_008
  files      reports/ai-coding-assistants.md data/pricing.csv evidence/sources.jsonl
```

```text
/diff
✓ diff.opened
  scope      run
  files      reports/ai-coding-assistants.md data/pricing.csv evidence/sources.jsonl
```

**原始实现差异**

- `cmd_artifacts()` 可能列 project/workspace 全量或旧 artifact。
- `cmd_diff()` 仍可能展示旧路径，如 `tools/web_search/tool.yaml`。
- NORMAL `:diff` 未明确绑定 current run/session。

**当前实现状态（2026-07-06 已收敛）**

- Run `/artifacts` 输出当前 market research 产物：`reports/ai-coding-assistants.md`、`data/pricing.csv`、`evidence/sources.jsonl`。
- Run `/diff` 输出当前 workspace output 下的三类 market research 文件，不再展示 `tools/web_search/tool.yaml`。
- NORMAL `:diff` 走当前 diff 输出；`test_run_scope_commands.py` 覆盖 `/artifacts` 与 `/diff`。

### RUN-P1-05 `/exit` 是唯一 Run 结束命令，输出已收口

**应实现**

```text
/exit
✓ run.exited
  session    sess_001
  workspace  ws_008
  snapshot   snap_005
  artifacts  3
  next       project scope
```

**原始实现差异**

- `_end_run_with_summary()` 仍服务 `/run --end`。
- `exit_current_session()` 可能输出 `session.closed` 并清空过多状态。
- 缺 snapshot、artifact count、trace summary。

**当前实现状态（2026-07-06 已收敛）**

- `/exit` 在 Run scope 输出 `run.exited`。
- 输出包含 session、workspace、`snapshot snap_005`、`workspace.snapshot_id`、artifact count、trace、audit 和 `next project scope`。
- `/run --end` 不再是 Run 层入口；保留的 `_end_run_with_summary()` 仅是内部兼容/遗留路径，不作为 Run UX。

### RUN-P1-06 中断流程已补 Show diff、partial writes 和可恢复点

**应实现**

Ctrl+C 一次进入中断选择：

```text
Run interrupted at event_07
Workspace state: partial writes detected
Trace saved: .trismind/runs/.../trace.jsonl

Keep partial outputs
Revert files touched in this run
Show diff
Continue from event_07
Exit run
```

**原始实现差异**

- `_handle_run_interrupt()` 只有 K/R/C。
- R 分支未真实回滚。
- 缺 Show diff、partial writes 详情和 resume.from_event。

**当前实现状态（2026-07-06 部分收敛）**

- Ctrl+C 中断面板已展示 event id、partial writes、trace path。
- 选择项已包含 `Keep partial outputs`、`Revert files touched in this run`、`Show diff`、`Continue from event_07`、`Exit run`。
- `Show diff` 展示 partial artifact paths 并保持在中断面板。
- `Continue from event_07` 输出 `resume.from_event` 并回到 executing。
- 剩余边界：`Revert files touched in this run` 仍是原型级输出，没有执行真实 workspace 文件回滚。

## 6. P2 差异

### RUN-P2-01 NORMAL 模式 Run 快捷键需要按新职责收口

**应实现**

Run NORMAL 层用于浏览 Waterfall：

```text
j/k
Enter/o
c
E/W
T
/pattern
n/N
:write <path>
:diff
:open-trace
:next-error
:q
Esc
```

`Shift+P`、`Shift+A` 不再作为主流程模式切换；Run INSERT 使用 `/mode`，并进入 `Mode ▸` picker。

**当前实现状态（2026-07-06 已收敛）**

- Run NORMAL 已覆盖 `j/k`、`Enter/o`、`c`、`E/W`、`T`、`/pattern`、`n/N`、`:write <path>`、`:diff`、`:open-trace`、`:next-error`、`:q`、`Esc`。
- `Esc` 已修正为折叠当前 OP 并返回 INSERT。
- `Shift+P`、`Shift+A` 不打开 Mode picker，也不修改 `plan_control` / `approval_behavior`。
- `:write <path>` 支持嵌套相对路径，会创建目标父目录。
- 覆盖测试：`python -m devkit.tests.test_run_scope_commands` 中的 `check_run_normal_mode()`。

### RUN-P2-02 预算、TDC 和审计需要结构化断言

**应实现**

Run start、approval、Waterfall、turn.completed 和 run.exited 中应有：

```text
budget.max_turns
budget.max_tool_calls
budget.max_cost
tdc.dod
tdc.role_constraints
tdc.fact_consistency
tdc.semantic_redlines
audit.actor/action/resource/result
workspace.snapshot_id
```

**当前实现状态（2026-07-06 已收敛）**

- `run.start` headless 输出已包含 `budget.max_turns`、`budget.max_tool_calls`、`budget.max_cost`、`tdc.*` 和 `audit.*` 字段。
- `approval.required`、`approval.resolved`、`tdc_decision`、`file_write`、`workspace_snapshot`、`turn.completed` 已写入结构化 `audit.actor/action/resource/result`。
- `tdc_decision` 已补 `tdc.dod`、`tdc.role_constraints`、`tdc.fact_consistency`、`tdc.semantic_redlines`。
- `workspace_snapshot`、`turn.completed` 和 `run.exited` 已包含 `workspace.snapshot_id`。
- 覆盖测试：`python -m devkit.tests.test_p2`、`python -m devkit.tests.test_run_scope_commands`、`python -m devkit.tests.test_waterfall`。

## 7. 建议实现顺序

1. **Run scope allowlist**
   - Run 命令只保留 `help/mode/artifacts/diff/exit`。
   - Run `/help` 单独输出。
   - 删除 `/approve`、`/reject`、`/approval`、`/plan`、`/step`、`/from`、`/plan-*`、`/skip`、`/back`、`/run --end`。

2. **Run setup 与 Mode picker**
   - 抽 `RunSetup`。
   - `/run` 所有启动路径输出 setup/resolved。
   - 新增 `/mode` 与 `Mode ▸` page state。
   - session config 持久化 plan_control、approval behavior、workspace。

3. **等待块页面化**
   - `approval.required` -> `Approval ▸`。
   - `user.ask` -> `Choice ▸` / `Confirm ▸` / `Input ▸` / `Editor ▸`。
   - Deny/Allow 通过 picker 完成，不通过 slash 命令。

4. **Plan 审阅块**
   - 将 plan add/edit/del/move/step/from 转成 `Plan ▸` 键位与面板动作。
   - `Plan ▸ e` 进入内置 Editor。
   - plan 文件路径改成 `.trismind/sessions/<session_id>/plan.yaml`。

5. **Waterfall demo 对齐**
   - 切到 market research artifact：`reports/`、`data/`、`evidence/`。
   - 补工具调用审批、TDC、snapshot、turn.completed。

6. **Run 结束与中断**
   - `/exit` 输出 `run.exited`。
   - Ctrl+C 增加 Show diff、partial writes、continue from event。

## 8. 建议新增验收测试

建议新增：

```text
原型/devkit/tests/test_run_scope_commands.py
```

最小验收：

```text
/open market-research-agent-demo
/run --session new --workspace ws_008 --plan locked --approval confirm --capability auto

run:sess_* ▸ /help

run:sess_* ▸ 研究 AI coding assistants 的定价、定位和差异，输出 Markdown 报告和 CSV

Plan ▸
Plan ▸ Other information
Input ▸ 也比较企业安全能力，并保持 CSV 字段顺序稳定
Plan ▸ Accept and execute

Approval ▸
Approval ▸ Deny

run:sess_* ▸ /mode
Mode ▸ picker selection
  plan_control   editable
  approval       all
  capability     advanced
Mode ▸ Enter

run:sess_* ▸ 研究 AI coding assistants 的定价、定位和差异，输出 Markdown 报告和 CSV

Choice ▸
Choice ▸ US
Plan ▸
Plan ▸ Other information
Input ▸ 增加企业安全能力，并确保 CSV 字段顺序稳定
Plan ▸ e
Editor ▸ :wq
Plan ▸ Start execution
Plan ▸ s
Plan ▸ c

Approval ▸
Approval ▸ Allow once
Approval ▸ Details
Approval ▸ Allow this host for current session

run:sess_* ▸ 继续同一份报告，但补充 Windsurf 和 Qodo，并检查 CSV 字段顺序

Plan ▸
Plan ▸ e
Editor ▸ :wq
Plan ▸ Start execution
Plan ▸ c

run:sess_* ▸ 补充官网链接，并固定 CSV 字段顺序
run:sess_* ▸ /artifacts
run:sess_* ▸ /diff
run:sess_* ▸ /exit
```

负向断言：

```text
Run help contains only plain text, /help, /mode, /artifacts, /diff, /exit.
Run help does not contain /approve /reject /approval /plan /step /from /plan-edit /plan-add /plan-del /plan-move.
Run help does not contain /submit /review /test /resume /workspace /skill /tool /prompt /login /version.
Run completion does not suggest blocked project/page/global commands.
Statusbar waiting_prompt does not suggest /submit or /test.
/back /skip /run --end are not Run commands.
Entering /approve, /approval, /plan-add in Run scope returns command.blocked and does not execute old handlers.
Plan ▸ i, Plan ▸ dd, and Plan ▸ Regenerate plan return plan.action.removed.
Plan ▸ s/c before Start execution returns plan.not_approved.
```

中断验收：

```text
Ctrl+C during executing
Keep partial outputs writes summary
Revert reports exact touched files
Show diff displays partial writes
Continue emits resume.from_event and continues from event id
Exit run returns to project scope
```

## 9. 当前状态说明

本文件是 Run 层实现差异清单，不是修复完成记录。后续实现应按 `RUN-*` 编号推进，并以最新 `项目管理/devkit产品交互设计.md` 为准；不要把旧的 `/approve`、`/approval`、`/plan-*`、`/step`、`/from` 重新加入 Run INSERT 层。
