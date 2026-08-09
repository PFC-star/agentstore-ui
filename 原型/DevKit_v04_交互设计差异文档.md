# DevKit v0.4 原型与交互设计差异文档

> 生成日期：2026-06-10  
> 范围：`原型/`，重点运行入口为 `./venv/bin/python devkit_v04.py`  
> 规范依据：`项目管理/devkit产品交互设计.md`（交互唯一规范）与 PRD2 对齐语义  
> 目的：作为后续“逐项修改原型代码”的执行清单。本文件只记录差异，不修改运行行为。

## 0. 结论摘要

当前 `devkit_v04.py` 是兼容入口，实际实现已经迁移到 `原型/devkit/`。原型仍大量保留旧交互模型，尤其是：

- 顶层 `/plan`、`/mcp` 仍是主要命令；新规范要求计划控制进入 `/run --plan` 与 `/run plan-*`，MCP 进入 `/tool mcp ...`。
- Waterfall 仍包含 `mcp_call`、`permission_decision`、`user_interaction`、`model_output`、`sub_ops`；新规范要求 MCP 作为 `tool_call` 的 `tool.mcp.<server>.<tool>`，批准与提问作为等待块 `approval.required` / `user.ask`。
- Workspace 仍是 `append/write`；新规范要求 `versioned/direct/readonly`。
- Skill/Tool/Prompt 骨架还是单文件；新规范要求源码目录与引用分离，`skill new` / `tool new` / `prompt new` 生成完整项目结构或配置文件。
- 测试文件正在保护旧行为，后续必须先改测试或同步改测试，否则实现无法向新规范迁移。

二次复扫补充结论：

- 交互规范已是 `v0.4.2（2026-06-10）`，不再只是早期 v0.4；`devkit_v04.py` 文件头与测试脚本仍按旧 v0.4/legacy API 叙述。
- `/new` / `/init` 未生成 `.trismind/policy.yaml`、`.trismind/tdc.yaml`、`.trismind/mcp.yaml`，且项目目录已存在时仍可能直接覆盖 `agent.yaml` 与 `config.toml`，不符合“缺失补齐、写前确认、权限治理从开发态生效”。
- 命令补全与 `/help` 仍展示 `/plan`、`/mcp`，缺 `/workspace`、`/tool mcp ...`、`/run plan-*`、`/config set run.default_plan_control` 等新入口。
- `/run` 生命周期只有 `idle/running/waiting/plan_review`，无法区分“执行中”和“run_end 后等待下一轮 prompt”；后续会影响普通文本追加、运行层命令禁用、Inputbar `devkit ⏳` 与 `waiting for next prompt` 的展示。
- 根目录多个测试脚本仍通过 `devkit_v04.py` 的 `UI` / `CommandHandler` 兼容 shim 测旧 API，应标记 legacy 或重写为 `DevKitApp.dispatch`，否则会继续把实现拉回旧单文件心智。

建议后续按本文件的 P0 → P1 → P2 顺序逐项执行。

## 1. 已检查文件范围

### 1.1 运行入口与核心实现

| 文件 | 作用 | 主要发现 |
|---|---|---|
| `原型/devkit_v04.py` | 兼容入口 | 只导入 `devkit.app`，注释仍写“v0.4 / 13 种 OP 类型”等旧描述 |
| `原型/devkit/app.py` | 主循环、命令分发、作用域 | 命令作用域仍包含 `/plan`、`/mcp`；等待态仍叫 `pending_interaction` |
| `原型/devkit/state.py` | 全局状态 | `workspace_mode = append/write`；缺 `capability_tier`、workspace state、policy 等关键状态 |
| `原型/devkit/commands/handlers.py` | 命令实现 | `/plan`、`/mcp`、旧资源脚手架、旧 test/diff/workspace 行为集中于此 |
| `原型/devkit/models.py` | OP / Plan / Message 模型 | OP 类型仍包含旧项；PlanStep 结构不支持 Kiro 三阶段 |
| `原型/devkit/op_builders.py` | mock Waterfall 数据 | 大量旧 OP 与旧提示硬编码 |
| `原型/devkit/ui/completion.py` | 命令补全 | 顶层 `/plan`、`/mcp` 仍在命令表与参数表 |
| `原型/devkit/ui/stream.py` | Plan 块渲染 | editable plan 提示仍使用 `/plan edit/del/add` |
| `原型/devkit/ui/statusbar.py` | 状态栏 | plan review hint 仍是 `/plan edit/del/add` |
| `原型/devkit/ui/topbar.py` | 顶栏 | workspace 显示仍直接使用旧 mode 文案 |
| `原型/devkit/input/prefixes.py` | `/ @ ! #` 前缀路由 | `@` 与 `!` 有雏形，但缺运行期权限/审计语义与路径补全覆盖测试 |
| `原型/devkit/commands/interactive.py` | 选择器/向导 | 支持基础 selector/wizard，但 `/run` workspace picker 仍是 append/write，缺 cloud/missing/download path |
| `原型/devkit_v04.py` | 兼容 shim | 文件头仍写 v0.4 与 13 种 OP；向旧测试暴露 `UI` / `CommandHandler` |

### 1.2 测试与验证文档

| 文件 | 主要旧断言 |
|---|---|
| `原型/devkit/tests/test_waterfall.py` | 断言 `sub_ops`、`mcp_call`、`user_interaction`、`permission_decision`、`model_output` |
| `原型/devkit/tests/test_p1.py` | 断言 `/plan edit/add/del/move/reset` 与旧 approval 事件 |
| `原型/devkit/tests/test_p2.py` | 断言 `build_mcp_call`、`/mcp auth` 修复建议 |
| `原型/devkit/tests/test_p3.py` | 命令矩阵仍保护 `/plan`、`/mcp`、`/update` |
| `原型/devkit/tests/test_integration.py` | J1 关键路径仍使用 `/plan locked`、`/mcp add/auth`、`sub_ops`、`model_output` |
| `原型/test_j1_journey.py` | 旧兼容 API，测试 `/mcp add/auth` 与旧 handler 构造 |
| `原型/test_mcp_commands.py` | 专门验证顶层 `/mcp` |
| `原型/test_all_phases.py`、`test_run_fix.py` | 检查 `_request_approval`、`CommandHandler`、旧 phase 名称，和当前模块化实现不一致 |
| `原型/P0_验证指南.md`、`P1_验证指南.md`、`P2_验证指南.md` | 旧 `/plan`、`/mcp`、`user_interaction`、`mcp_call` 教程 |
| `原型/README.md`、`USAGE.md`、`使用说明.md`、`演示文档.md` | 仍有 `append` workspace、顶层 `/mcp` 等旧描述 |

## 2. P0 差异：必须先改，否则后续新交互无法成立

### P0-01 删除顶层 `/plan`，收敛到 `/run`

**规范目标**

- 不再有独立 `/plan` 命令。
- 计划档位通过 `/run --plan none|locked|editable` 临时指定。
- 默认档位通过 `/config set run.default_plan_control <mode>` 配置。
- editable plan 操作通过 `/run plan-edit`、`/run plan-add`、`/run plan-del`、`/run plan-move`、`/run plan-reset`。

**当前实现**

- `原型/devkit/commands/handlers.py` 有 `cmd_plan`，支持 `/plan none|locked|editable` 与 `/plan edit/add/del/move/reset`。
- `原型/devkit/app.py` 将 `plan` 放入项目层命令。
- `原型/devkit/ui/completion.py` 的 `ALL_COMMANDS` 和 `PARAM_SPECS["plan"]` 暴露 `/plan`。
- `原型/devkit/ui/stream.py` 和 `statusbar.py` 提示 `/plan edit/del/add`。
- 测试 `test_p1.py`、`test_integration.py`、`test_p2.py`、`test_p3.py` 大量调用 `/plan`。

**改造动作**

1. 从命令表和作用域中移除 `/plan`。
2. 在 `cmd_run` 中解析：
   - `/run --plan <mode>`
   - `/run plan-edit`
   - `/run plan-add ...`
   - `/run plan-del <n>`
   - `/run plan-move <from> <to>`
   - `/run plan-reset`
   - `/run step <n>`
   - `/run from <n>`
3. 将原 `_plan_*` 方法改成 `_run_plan_*` 或保留私有函数但只由 `cmd_run` 调用。
4. 所有错误提示替换为 `/run --plan editable`、`/run plan-*`。
5. 更新 Plan 审阅块和 Statusbar 提示。

**验收标准**

- 输入 `/plan` 返回 unknown command 或迁移提示，不再执行真实功能。
- `/run --plan editable "..."` 进入 editable 审阅。
- `/run plan-add ...` 等操作能修改当前 editable plan。
- `/run step <n>`、`/run from <n>` 只在 Task Phase / plan paused 状态可用，非法状态给出引导。
- `/config set run.default_plan_control editable` 能改项目默认档位。
- 补全与 `/help` 不再显示 `/plan`。

**测试改造**

- `test_p1.py` 的所有 `/plan ...` 改为 `/run --plan ...` 或 `/run plan-*`。
- `test_integration.py` 的步骤 5/12 改写。
- `test_p3.py` 的命令矩阵不得要求 `cmd_plan` 存在。
- `test_p2.py` 的 `/plan none` 改成 `/run --plan none "<prompt>"` 或先通过 config 设默认档。

### P0-02 MCP 命令归入 `/tool mcp`

**规范目标**

- MCP 属于 Tool 的一种。
- 所有 MCP 管理命令使用 `/tool mcp ...`：
  - `/tool mcp add`
  - `/tool mcp list`
  - `/tool mcp status`
  - `/tool mcp auth <name>`
  - `/tool mcp tools <name>`
  - `/tool mcp schema <name> <tool>`
  - `/tool mcp logs <name>`
  - `/tool mcp remove <name>`
  - `/tool mcp enable|disable <name>`
  - `/tool mcp test <name>`

**当前实现**

- `handlers.py` 有独立 `cmd_mcp`。
- `_mcp_add` 只支持 registry name，不支持 local config / stdio / endpoint URL 三种来源与 export allowlist。
- 鉴权提示为 `/mcp auth github`。
- `doctor`、`offline`、`completion`、`help`、测试文档均使用顶层 `/mcp`。

**改造动作**

1. 在 `cmd_tool` 中增加分支：`tool mcp <subcommand>`。
2. 将 `cmd_mcp` 降级为迁移提示或删除。
3. MCP state 仍可暂存 `state.mcps`，但输出命令必须统一为 `/tool mcp ...`。
4. `_mcp_add` 改造成三来源模拟：
   - local config file
   - stdio command
   - endpoint URL
5. add 流程必须展示 export allowlist、required_capabilities、control 策略。
6. 所有 fix_hint 改成 `/tool mcp auth github`。

**验收标准**

- `/tool mcp add github` 或 `/tool mcp add` 能进入 mock add 流程。
- `/tool mcp auth github` 能完成统一鉴权。
- `/mcp add github` 不再是主要路径，至少提示迁移。
- `/help` 和补全只显示 `/tool mcp`。

**测试改造**

- 删除或重写 `test_mcp_commands.py`，改为 `test_tool_mcp_commands.py`。
- `test_j1_journey.py` 步骤 12/13 改为 `/tool mcp add/auth`。
- `test_p2.py` 中 `/mcp auth` 断言改成 `/tool mcp auth`。

### P0-03 Waterfall OP 类型收敛

**规范目标**

固定 OP 类型应至少覆盖：

```text
session_start
prompt_rendered
knowledge_retrieval
skill_call
tool_call
auth_event
approval.required
user.ask
tdc_decision
file_write
workspace_snapshot
run_end
```

其中：

- MCP 调用不是 `mcp_call`，而是 `tool_call`，label 为 `tool.mcp.<server>.<tool>`。
- `permission_decision` 不作为独立 OP，决策结果用 `approval.resolved` 审计事件或等待块状态表达。
- `user_interaction` 不作为 OP；需要批准用 `approval.required`，需要自然语言回答用 `user.ask`。
- `skill_call` 没有 `sub_ops`，只显示 `related_ops` 指向同级 tool_call。
- `model_output` 不在规范 OP 枚举中；最终可见结果由 `run_end`、artifact block 或普通 Stream 文本表达。

**当前实现**

- `models.py` 的 `OP_TYPES` 包含 `mcp_call`、`model_output`、`user_interaction`、`permission_decision`。
- `op_builders.py` 有 `build_mcp_call`、`build_user_interaction`、`build_permission_decision`、`build_model_output`。
- `build_skill_call` 内含 `sub_ops` section。
- `build_rich_j1_trace` 阶段里直接插入 `mcp_call`、`user_interaction`、`model_output`。

**改造动作**

1. 更新 `OP_TYPES`。
2. 用 `build_mcp_tool_call` 替代 `build_mcp_call`，返回 `OP(op_type="tool_call", label="tool.mcp.github.create_issue")`。
3. 用 `build_approval_required` 替代 `build_user_interaction`。
4. 用 `approval.resolved` 普通事件或更新等待 OP 的 section 替代 `build_permission_decision`。
5. `build_skill_call` 移除 `sub_ops`，新增 `prompt_injected`、`related_ops`、`outputs`。
6. `build_prompt_rendered` 展示 L1-L7、variables、redaction、trace_ref；L6/L7 标注动态注入。
7. `build_rich_j1_trace` 改成新规范的 J2/J3 流程。

**验收标准**

- `rg "mcp_call|permission_decision|user_interaction|sub_ops|model_output" 原型/devkit --glob '*.py'` 不再命中运行实现，兼容注释除外。
- Waterfall 展开 `skill_call` 时只有 `related_ops`，没有 `sub_ops`。
- MCP 失败折叠态显示 `✗ tool.mcp.github.create_issue` 与 `/tool mcp auth github`。

**测试改造**

- `test_waterfall.py` 重写为：
  - `test_skill_call_related_ops`
  - `test_mcp_tool_call_error`
  - `test_approval_required_waiting`
  - `test_prompt_rendered_layers`
  - `test_run_end_artifacts`
- `test_p1.py` 旧 permission decision 断言改为 `approval.required` + `approval.resolved`。

### P0-04 Approval 等待态与鉴权统一

**规范目标**

- `user_confirm` 命中时，Stream 输出 `⏸ approval.required`。
- 等待块展示工具、能力权限、控制策略、作用范围、payload_summary、输入选项 `y/n/a/t/d or Esc`。
- `d` 展示 payload；`y` allow once；`a` allow scope；`n` deny；`t` 打开 trace。
- 鉴权不只 MCP，Custom Tool 也可触发统一 auth 流程。

**当前实现**

- `pending_interaction` 只服务旧 `user_interaction`。
- approval 触发靠 prompt 关键词 `github/issue/create/发/publish`。
- 自动批准 key 写死为 `sess:mcp.github.create_issue`。
- `d` 展示 payload，但没有 `t`、没有作用域区分 once/tool@session/target@session。
- 鉴权只在 `cmd_mcp` 中模拟。

**改造动作**

1. 将 `pending_interaction` 重命名或扩展为 `pending_wait_block`，支持 `approval.required` 与 `user.ask`。
2. 将策略值统一为 `auto_permissions/user_confirm/deny`。
3. 增加 approval scope 数据结构：
   - once
   - tool@session
   - target@session
4. 添加 `auth_event` 模拟，Custom Tool 与 MCP 共用。
5. 更新 `/skip`：跳过当前等待块，不生成 `permission_decision` OP。

**验收标准**

- 触发外部写动作后出现 `approval.required`，不是 `user_interaction`。
- `d` 展开 payload，`t` 输出 trace/open hint，`y/n/a` 更新等待块状态。
- 拒绝后 `run_end` 失败原因清晰，不出现 `permission_decision`。

### P0-05 Run 生命周期状态必须重构

**规范目标**

- `/run` 无 prompt：进入或恢复 session/workspace，但不启动 Waterfall。
- `/run --plan none|locked|editable "<prompt>"`：开始一次 run turn。
- `run_end` 后进入“等待下一轮 prompt”的 session 状态；普通文本可追加为下一轮 prompt，但这不等于仍有后台任务执行中。
- 运行层命令禁用只在实际执行中生效；`run_end` 后应允许 `/test`、`/submit`、`/edit` 等项目层命令。
- 运行中输入 slash 命令必须走命令路由，不被当成 prompt。

**当前实现**

- `AppState.run_state` 只有 `idle / running / waiting / plan_review`。
- `_finish_run()` 将 `run_state` 设置为 `running`，用它表达“可多轮追加 prompt”。
- `_cmd_available()` 因 `run_state == "running"` 禁用 `/submit /build /test /edit /doctor /diff`，导致 run_end 后仍像执行中。
- P2 测试 `test_ctrl_c_interrupt()` 把普通 run 完成后仍为 `running` 当作正确行为。
- `/run` 无 prompt 在非 TTY 或无 session picker 场景仍会继续 `run.start` 并执行 mock trace。

**改造动作**

1. 拆分状态，例如：
   - `idle`
   - `session_open`
   - `executing`
   - `waiting_approval`
   - `waiting_user`
   - `plan_requirement`
   - `plan_design`
   - `plan_task`
   - `plan_paused`
   - `interrupt_choice`
2. `_finish_run()` 改为 `session_open` 或 `waiting_prompt`，并在 `run_end` 展示 `waiting for next prompt`。
3. `_dispatch_text()` 判断 `session_open/waiting_prompt` 时追加下一轮 prompt；判断 `executing` 时按规范决定是排队追加还是提示当前执行中。
4. `_cmd_available()` 按实际执行态禁用命令，`/diff` 在运行层允许。
5. `/run --end` 结束 session/run 状态并写入上下文压缩/summary mock。

**验收标准**

- `/run` 无 prompt 只输出 `session.resume/new` 和 workspace 信息，不产生 `prompt_rendered`。
- `/run --plan none "..."` 完成后 `run_state` 不是 `executing`，但普通文本可触发 turn 2。
- run_end 后 `/test`、`/submit`、`/edit` 不再被 `run in progress` 拦截。
- Ctrl+C 只有在 `executing/waiting_* / plan_*` 状态触发中断选择。

**测试改造**

- `test_p2.py::test_ctrl_c_interrupt` 不应在普通 run 完成后期待 `running`；需用显式 mock executing 状态或长任务触发词测试中断。
- `test_integration.py` 多轮 prompt 测试应断言 `run_end` 后普通文本进入 turn 2，而不是依赖 `run_state == "running"`。
- 新增 `test_run_without_prompt_session_only`、`test_run_end_allows_project_commands`。

### P0-06 项目治理文件与写盘边界

**规范目标**

- `/new` 和 `/init` 创建或补齐 DevKit 必需文件：
  - `agent.yaml`
  - `.trismind/config.toml`
  - `.trismind/policy.yaml`
  - `.trismind/tdc.yaml`
  - `.trismind/mcp.yaml`
  - `test/cases/`
  - `workspace/`
- 目录存在且非空时，必须显示写入清单并只补齐缺失文件；覆盖 DevKit 文件需要显式确认。
- `agent.yaml` 只保存引用关系和少量元信息，不保存权限策略和工具参数边界。
- 权限策略使用 `auto_permissions/user_confirm/deny`，不使用高风险等级作为开发者配置主轴。
- DevKit 不提供 AI 写业务配置，只生成静态骨架，内容由开发者 `/edit`。

**当前实现**

- `_create_project()` 对 `agent.yaml` 与 `.trismind/config.toml` 直接 `write_text`，存在覆盖已有文件风险。
- `config.toml` 写入 `[run] plan_control = "locked"`，不是 `[run] default_plan_control = "locked"`。
- `_agent_stub()` 是旧字段：`inputs/outputs/skills/tools/prompts` 简化结构，未对齐源码/引用分离。
- `/init` 只补 `test/cases`、`workspace`、`.trismind`、`agent.yaml`，不生成 `policy.yaml`、`tdc.yaml`、`mcp.yaml`。
- `/doctor` 不校验 `policy.yaml`、`tdc.yaml`、`mcp.yaml`、`effective_policy`、MCP export allowlist。

**改造动作**

1. `_create_project()` 与 `cmd_init()` 改成“检查 → 列出 will write → 补齐缺失 → 不覆盖”的统一流程。
2. 增加默认 `policy.yaml`，控制策略只用 `auto_permissions/user_confirm/deny`。
3. 增加默认 `tdc.yaml`，覆盖 DoD、角色、事实一致性、红线语义四类占位。
4. 增加默认 `.trismind/mcp.yaml`，包含 server 声明、export allowlist、auth ref 占位。
5. `_agent_stub()` 对齐 v0.4.2 示例：metadata、prompts 引用、skills enabled、tools builtin/custom/mcp 引用、run 默认项；权限不放入 agent.yaml。
6. `/doctor` 增加治理文件、引用一致性、policy 合成、secret 扫描 mock 检查。

**验收标准**

- 已存在 `agent.yaml` 时 `/new` 或 `/init` 不覆盖用户内容。
- 新项目包含 `.trismind/policy.yaml`、`.trismind/tdc.yaml`、`.trismind/mcp.yaml`。
- `rg "plan_control =|append / write|risk_level" 新项目模板` 不命中旧配置主轴。
- `/doctor` Suggested 使用 `/tool mcp auth github`、`/edit .trismind/policy.yaml` 等新路径。

**测试改造**

- `test_integration.py` `/new` 断言增加 policy/tdc/mcp 文件。
- 新增 `test_new_does_not_overwrite_existing_agent_yaml`。
- 新增 `test_init_backfills_governance_files`。
- 新增 `test_doctor_reports_missing_policy_tdc_mcp`。

## 3. P1 差异：核心旅程完整度

### P1-01 `/run` 无 prompt 的 session/workspace picker

**规范目标**

- `/run` 无参数时只进入 session，不触发 Waterfall。
- 先选 session，再选 workspace。
- Workspace 新建模式为 `versioned/direct/readonly`。
- 云端 workspace 下载需输入目标路径。

**当前实现**

- `cmd_run` 无参数在 TTY 下有 picker，但 workspace 只支持 append/write。
- 非 TTY 下仍会继续 `run.start` 并可能触发执行。
- 缺云端 workspace、missing workspace、下载路径等待块。

**改造动作**

1. 无 prompt 一律不执行 Agent。
2. Workspace options 改为：
   - current versioned/direct/readonly
   - New workspace (versioned)
   - New workspace (direct)
   - New workspace (readonly)
   - cloud/missing mock entries
3. 增加 `workspace.download_path` 等待块。

**测试改造**

- 新增 `test_run_without_prompt_enters_session_only`。
- 新增 workspace picker 状态测试，可用非交互 fallback mock。

### P1-02 Workspace 模式与权限说明

**规范目标**

- Workspace 模式：
  - `versioned`：版本管理，可回滚，不删除任何东西
  - `direct`：直接写入，无版本管理
  - `readonly`：只读
- 如果 Workspace 属性与权限策略冲突，选择时提示用户。

**当前实现**

- `state.workspace_mode = "append"`。
- 新建 session 默认 `append`。
- UI 显示 `ws_001(append)`。
- `/workspace` 命令基本缺失；只有 `/delete workspace` 提示未实现。

**改造动作**

1. `AppState.workspace_mode` 默认改为 `versioned`。
2. 新增 workspace registry：id、mode、state(local/cloud/missing/local+cloud)、path、last_used。
3. 新增 `/workspace list/show/new/edit/upload/download/archive/delete/clean` 命令族。
4. `file_write` 与 `workspace_snapshot` 根据 mode 输出不同文案。

**测试改造**

- 更新所有 `append` 断言。
- 新增 workspace 命令测试覆盖 list/new/edit/delete/clean。

### P1-03 Kiro 三阶段 editable plan

**规范目标**

`plan_control=editable` 时进入 Requirement → Design → Task 三阶段，默认 `capability_tier=advanced`，退出时生成 `plan_context_summary`。

**当前实现**

- `ExecutionPlan` 只有单层 steps。
- `cmd_run --plan editable` 直接生成 6 步 task plan。
- 无 Requirement / Design / Task 阶段。
- 无 `plan_context_summary`。
- `capability_tier` 状态缺失。

**改造动作**

1. `AppState` 增加 `capability_tier`，默认 `auto`。
2. editable run 设置 `capability_tier=advanced`。
3. 增加三阶段状态：
   - `requirement_phase`
   - `design_phase`
   - `task_phase`
4. `/approve requirement`、`/approve design`、`/approve` 分别推进阶段。
5. 中断、reject、approve 后写入 mock `plan_context_summary`。

**测试改造**

- 新增 `test_editable_plan_three_phase`。
- 旧 `test_plan_edit` 改成先进入 Task phase 后再执行 `/run plan-*`。

### P1-04 Skill / Tool / Prompt 源码与引用分离

**规范目标**

- `/skill new research_planner` 生成目录：
  - `skills/research_planner/research_planner.skill.yaml`
  - `skills/research_planner/research_planner.md`
- `/tool new web_search --kind http` 生成 `tools/web_search/web_search.tool.yaml`。
- `/tool new url_fetcher --kind custom` 生成 tool yaml + source file。
- `/prompt new <name>` 生成 prompt 文件，并能 list/edit/remove/render-preview。
- `agent.yaml` 只保存引用与少量元信息。

**当前实现**

- `_resource()` 对 skill/tool/prompt 统一生成单文件：`skills/<name>.yaml`、`tools/<name>.yaml`、`prompts/<name>.md`。
- `cmd_prompt` 只有 list/new/edit/validate/remove，缺 `render-preview` 真实流程。
- `cmd_tool` 无 `--kind http/custom`，无 import/test/schema。
- `agent.yaml` stub 是旧字段 `skills: [] tools: [] prompts: {}`。

**改造动作**

1. 拆掉 `_resource()` 的一刀切逻辑，分别实现 `cmd_skill`、`cmd_tool`、`cmd_prompt`。
2. Skill/Tool 生成目录与完整骨架。
3. Prompt list 输出 L1-L7 表；Skill/Tool 局部提示词只摘要。
4. `prompt render-preview` 说明变量合成和脱敏 mock。
5. `agent.yaml` stub 对齐源码/引用分离。

**测试改造**

- `test_integration.py` 的 `/skill new` 断言从 `skills/research_planner.yaml` 改为目录结构。
- 新增 `/tool new --kind http/custom` 文件结构测试。
- 新增 `/prompt list/render-preview/remove` 测试。

### P1-05 `/test` 命令精简与 `--case`

**规范目标**

只展示：

```text
/test
/test --failed
/test --case <id>
/test new <name>
```

CI/JSON/复杂 watch 不作为交互主命令展示。

**当前实现**

- `cmd_test` 支持 `--failed`、`--watch`、`new`、默认。
- `--case <id>` 在补全中有，但 handler 没有实现。
- 输出文本与规范示例不完全一致。

**改造动作**

1. 移除或隐藏 `--watch`。
2. 实现 `/test --case <id>`。
3. `new <name>` 生成 `test/cases/<id>.test.yaml` mock 文件。
4. 输出包含 cases 数、失败诊断、Suggested。

**测试改造**

- 新增 `test_test_case_arg`。
- 修改 completion 参数表，删除 `--watch`。

### P1-06 `/diff` IDE 优先展示

**规范目标**

- 已连接 VSCode/Cursor 等 IDE 时默认打开 IDE diff。
- 未连接 IDE 时终端显示 Claude Code 风格 diff。

**当前实现**

- `cmd_diff` 只打印 mock summary。
- 不区分 IDE 连接状态。

**改造动作**

1. `cmd_diff` 检查 `state.ide_name`。
2. 有 IDE 输出 `diff.open_ide`，无 IDE 输出 terminal diff。
3. 支持 `--since=submit`。

**测试改造**

- 新增 IDE connected/unconnected 两种断言。

### P1-07 `/submit` 与 `/review` 审核闭环

**规范目标**

- `/submit` 合并旧 `/update` 能力，支持首次提交、版本 bump、显式版本、note。
- `/submit` 不强制 test 全部通过，但必须展示预检摘要：doctor、schema、secret、effective_policy、Tool/Skill/MCP 注册、TDC、测试状态。
- `/review` 支持 latest、指定 submission、`--watch`、`--history`，展示审核反馈、严重级别、定位文件、建议下一步。
- 离线时 `/submit`、`/review` 不可用，补全中划线并标注 needs online。

**当前实现**

- `cmd_submit` 有简单版本 bump、tests/secrets/tdc mock，但不检查 policy/TDC/MCP 注册一致性。
- `cmd_review` 只展示最后一次 submission 的简单状态；`--watch` 只作为 Suggested 文案。
- `cmd_update` 仍是 handler，`ALL_COMMANDS` 未列出但 `test_p3.py` 仍要求它可用。
- 离线和登录门槛只覆盖 `submit/review/usage/quota/cost` 的一部分，补全文案为 `offline`，不是规范的 `needs online`。

**改造动作**

1. `/submit` 增加 v0.4.2 预检项目与 submission summary mock。
2. `/review --watch` 与 `/review --history` 输出固定演示状态。
3. `/review` 反馈项包含 blocker/minor、文件路径、建议 `/edit`、`/test --failed`、`/diff --since=submit`。
4. `/update` 降级为迁移提示即可，不纳入命令矩阵验收。
5. 补全不可用原因统一为 `(needs online)` / `(needs login)`。

**测试改造**

- `test_p3.py` 不再要求 `/update` 是常用 handler；只保留迁移提示测试。
- 新增 `test_submit_preflight_includes_policy_tdc_registry`。
- 新增 `test_review_watch_and_history`。
- 新增离线补全不可用断言。

### P1-08 启动、打开、删除与层级退出

**规范目标**

- `trismind` 在 cwd 有 `agent.yaml` 时直接进入项目；否则显示 banner。
- `/open` 无参展示 recent/cloud/missing 项目选择器。
- `/open <file>` 仅在项目层作为文件预览；全局层提示先打开项目。
- `/delete` 交互提供 remove recent、delete local files、delete cloud project、cancel，危险删除需要二次确认。
- `/exit` 退出当前层级；`/close` 关闭项目回到全局层。

**当前实现**

- `show_banner()` 只根据已有 state 显示项目，没有扫描 cwd 的 `agent.yaml` 直接进入项目。
- `cmd_open()` 用简单启发式区分项目名与文件路径；没有 cloud/missing/download path 选择器。
- `cmd_delete()` 是 `/delete session|workspace|project`，不符合项目删除确认态；workspace 删除未实现。
- `test_p1.py::test_banner_does_not_auto_open_cwd_agent` 断言“不自动识别 cwd agent.yaml”，与 v0.4.2 启动方式相反。

**改造动作**

1. 启动时检测 cwd `agent.yaml` 并建立 current_project/current_session/current_workspace。
2. `/open` 引入 local/cloud/missing mock 状态和 cloud download path 等待块。
3. `/delete` 项目层改成项目删除确认模型；session/workspace 删除迁移到 `/workspace delete` 或 `/resume` 管理范围。
4. `/exit` / `/close` 补齐层级语义测试。

**测试改造**

- 反转或删除 `test_banner_does_not_auto_open_cwd_agent`。
- 新增 cwd agent auto-open 测试。
- 新增 `/open` cloud/missing 状态测试。
- 新增 `/delete` safe/remove recent 与危险确认测试。

## 4. P2 差异：补充完整性与一致性

### P2-01 命令作用域系统

**规范目标**

命令分全局层、项目层、运行层；运行中禁用 `/submit /build /test /edit /doctor` 等，并给出引导。MCP 只通过 `/tool mcp` 出现。

**当前实现**

- `_cmd_available()` 有三层雏形，但：
  - `project_cmds` 含 `mcp`、`plan`。
  - `run_disabled` 包含 `diff`，但规范运行层允许 `/diff`。
  - `submit/build/test/edit/doctor` 禁用只在 `run_state == running`，不含 waiting/plan_review。

**改造动作**

1. 更新命令分层表。
2. `/diff` 在 running 中允许。
3. waiting / plan_review 下禁用命令按规范分别处理。
4. `/close`、`/exit` 层级语义补足测试。

### P2-01A 命令补全与 `/help` 命令清单

**规范目标**

- `ALL_COMMANDS` 和 `/help` 必须与 v0.4.2 §20 命令清单一致。
- 顶层不出现 `/plan`、`/mcp`；MCP 只作为 `/tool mcp ...`。
- 需要出现 `/workspace` 命令族、`/run plan-*` 参数、`/config show/set run.default_*`、`/help schema skill|tool|agent`。
- `/test` 参数不展示 `--watch`。
- INSERT `/` 命令补全与 NORMAL `/pattern` 搜索严格分工。

**当前实现**

- `completion.ALL_COMMANDS` 仍包含 `/plan`、`/mcp`，缺 `/workspace`。
- `PARAM_SPECS["plan"]` 存在，`PARAM_SPECS["run"]` 缺 `plan-edit/plan-add/plan-del/plan-move/plan-reset/step/from`。
- `PARAM_SPECS["test"]` 暴露 `--watch`。
- `cmd_help()` 分组仍把 `/plan` 与 `/mcp` 作为主命令。
- `test_p3.py::test_command_matrix_and_common_handlers` 用 `ALL_COMMANDS` 反推 handler，当前会保护旧命令表。

**改造动作**

1. 更新 `ALL_COMMANDS`，删除 `/plan` `/mcp`，增加 `/workspace` 与必要项目命令。
2. 为 `/tool` 增加 mcp 子命令参数提示。
3. 为 `/run` 增加 plan 操作、step/from、`--capability` 参数提示。
4. `/help` 改成全局/项目/开发辅助/session-run/normal-ex 分组。
5. command matrix 测试从“每个顶层命令有 handler”改成“规范命令表与补全/help 一致”。

**测试改造**

- 新增 `test_completion_no_top_level_plan_mcp`。
- 新增 `test_completion_workspace_and_tool_mcp`。
- 新增 `test_help_groups_match_spec`.
- 更新拼写纠错测试，确保 `/mcp` 不再被推荐为主路径。

### P2-02 Prompt 渲染细节

**规范目标**

`prompt_rendered` 展示 L1-L7、variables、redaction、total_tokens、cache_hit、trace_ref；`/prompt list` 是表格；`render-preview` 不模拟完整 L1-L7。

**当前实现**

- `build_prompt_rendered()` 用 `system/user/knowledge/skill_context/tool_context`，不是 L1-L7。
- `cmd_prompt` 没有专门 prompt list 表格与 render-preview。

**改造动作**

1. 更新 `build_prompt_rendered`。
2. 增加 `/prompt render-preview <name>`。
3. Prompt list 输出 L1-L7 汇总表。

### P2-03 Config 命名与能力档位

**规范目标**

- `run.default_plan_control`
- `run.default_capability_tier = basic|advanced|auto`
- `workspace.default_mode = versioned|direct|readonly`

**当前实现**

- `_config_list()` 只有 `bell_on`、`plan_control`、`edit_mode`。
- `_config_set()` 只支持 `bell_on` 和 `plan_control`。
- `.trismind/config.toml` 写的是 `[run] plan_control = "locked"`。

**改造动作**

1. 增加 dotted config key 支持。
2. 兼容旧 `plan_control` 但提示迁移。
3. 默认写入 `default_plan_control` 和 `default_capability_tier`。

### P2-04 Agent YAML 与 policy

**规范目标**

- `agent.yaml` 只控制启用/引用，不控制权限和具体参数。
- `.trismind/policy.yaml` 使用 `auto_permissions/user_confirm/deny`。
- Builtin 工具权限不可修改。

**当前实现**

- `_agent_stub()` 非新 schema。
- 无 `.trismind/policy.yaml` 生成。
- 无 `auto_permissions/user_confirm/deny` policy 文件。

**改造动作**

1. `/new` 和 `/init` 生成 `policy.yaml`。
2. `agent.yaml` stub 改成新字段。
3. `/doctor` 校验 policy 与 tools/skills/prompts 引用。

### P2-05 TDC 与运行预算可观测性

**规范目标**

- TDC 四维约束：DoD、角色约束、事实一致性、红线语义约束。
- `tdc_decision` 记录通过/不通过、触发规则、处理动作、开发者可读原因。
- 运行前生成 `effective_run_config` mock，包含 plan_control、capability_tier、effective_policy、workspace、tool/skill allowlist、auth、budget、trace、TDC。
- 自动化运行必须有最大迭代、连续运行时长、工具调用、token/cost、重试限制；接近或触达 limit 时说明状态。

**当前实现**

- `build_tdc_decision()` 只有 `artifact_rules` 与 3 个简单 checks。
- `cmd_run` 没有 budget/effective_run_config 输出。
- `run_end` 展示 duration/tokens/cost，但没有 termination reason、budget usage、partial result/continue 选项。
- `cmd_compact()` 只是降低 context_pct，不关联 `plan_context_summary` 或 run summary。

**改造动作**

1. `build_tdc_decision` 增加四维约束 section。
2. `session_start` 或 `run.start` 输出 `effective_run_config` 路径。
3. `run_end` 增加 `termination_reason`、budget 使用和 next actions。
4. 可增加 `budget.warning` mock OP 覆盖接近上限。

**测试改造**

- 新增 `test_tdc_decision_four_dimensions`。
- 新增 `test_run_start_effective_config`。
- 新增 `test_run_end_budget_and_termination_reason`。

### P2-06 文档与 legacy 边界

**规范目标**

- 当前原型文档应以 `DevKit_v04_交互设计差异文档.md` 与 v0.4.2 交互设计为准。
- 历史原型和旧测试可保留，但必须标注 legacy，避免后续执行时误作为验收依据。

**当前实现**

- `README.md`、`USAGE.md`、`P0/P1/P2_验证指南.md` 仍指导 `/plan`、`/mcp`、`append`、`user_interaction`、`mcp_call`。
- 根目录 `test_j1_journey.py`、`test_mcp_commands.py`、`test_all_phases.py` 通过 `devkit_v04.py` 的兼容 shim 测旧 API。
- `devkit_v04.py` 文件头仍写 v0.4 与“13 种 OP 类型”，不是 v0.4.2 新 OP 收敛。

**改造动作**

1. 给旧指南加 legacy 标记，或重写为 v0.4.2 验证指南。
2. 根目录旧测试脚本迁移到 `原型/devkit/tests/legacy/` 或在文件头标明不参与新规范 CI。
3. 更新 `devkit_v04.py` 文件头，明确入口是 v0.4.2 兼容启动器，legacy API 仅为过渡。

**测试改造**

- 新增一个文档扫描脚本或测试，确保非 legacy 文档不出现旧主路径。
- 旧脚本不纳入默认 `test_comprehensive.sh`。

## 5. 测试改造总表

| 测试文件 | 当前问题 | 后续处理 |
|---|---|---|
| `devkit/tests/test_waterfall.py` | 保护旧 OP：`sub_ops`、`mcp_call`、`user_interaction`、`permission_decision`、`model_output` | P0-03 前先重写为新 OP 测试 |
| `devkit/tests/test_p1.py` | 保护 `/plan`、旧 permission、run 后 `running`、旧 banner 不识别 cwd | P0-01/P0-05/P1-08 前重写 |
| `devkit/tests/test_p2.py` | 保护 `/mcp auth`、`mcp_call`、普通 run 完成后仍 `running` | P0-02/P0-03/P0-05 前重写 |
| `devkit/tests/test_p3.py` | 命令矩阵保护 `/plan`、`/mcp`、`/update`，config 保护 `plan_control` | P0-01/P0-02/P2-01A/P2-03 前重写 |
| `devkit/tests/test_integration.py` | J1 路径旧命令旧结构，断言 `skills/<name>.yaml`、`model_output`、`sub_ops`、`/mcp` | 改成 §23.10-23.15 新触发词 |
| `test_all_phases.py` | 旧单文件 API、旧 phase、`_request_approval` | 标 legacy 或删除默认运行 |
| `test_run_fix.py` | 旧 workspace append 与 `_request_approval` | 标 legacy 或重写为新 approval.required |
| `test_mcp_commands.py` | 完全旧 MCP 命令 | 删除或改名为 `test_tool_mcp_commands.py` |
| `test_j1_journey.py` | 旧兼容 shim 方式构造 Handler，且步骤断裂 | 建议废弃或重写为 DevKitApp.dispatch |
| `P0/P1/P2_验证指南.md` | 指导旧行为 | 后续根据新实现重写 |

## 6. 建议执行顺序

1. **测试基线迁移**：先更新 `test_waterfall.py`、`test_p1.py`、`test_p2.py`、`test_integration.py` 的期望名称，允许先标记 xfail 或拆成新测试文件。
2. **命令层 P0**：完成 `/plan` → `/run`、`/mcp` → `/tool mcp`。
3. **Waterfall P0**：移除旧 OP，替换 mock trace。
4. **Approval/Auth P0**：统一等待块和鉴权体验。
5. **Workspace P1**：改 mode 与命令族。
6. **资源骨架 P1**：Skill/Tool/Prompt 目录化。
7. **Run 旅程 P1**：补 Kiro 三阶段、多轮、diff、test。
8. **Submit/Review 与启动/open/delete**：补审核反馈、离线 gating、cwd 启动与项目删除确认。
9. **文档与指南收尾**：更新 `README/USAGE/P*_验证指南.md`，标记 legacy 文件不参与新规范。

## 7. 复扫命令

后续每完成一批改造，建议运行：

```bash
rg -n "(/plan\\b|/mcp\\b|mcp_call|permission_decision|user_interaction|sub_ops|model_output|append|write\\)|plan_control =|_request_approval|CommandHandler|\\bUI\\()" 原型/devkit 原型/test_*.py 原型/P*_验证指南.md 原型/README.md 原型/USAGE.md 原型/devkit_v04.py
```

期望：除迁移提示、legacy 说明、历史参考文件外，不再命中旧规范。

## 8. 暂不纳入本轮改造的历史文件

以下文件可作为历史参考，后续如果不再维护，应在文档中标记 legacy，避免与当前原型混淆：

- `原型/devkit_v04_legacy.py`
- `原型/devkit_prototype.py`
- `原型/devkit_prototype_rich.py`
- `原型/devkit_prototype_simple.py`
- `原型/devkit_prototype_curses.py`
- `原型/devkit_prototype.py.backup`
- `原型/devkit_prototype.py.pre_batch_a_backup`

如果后续要做全仓清理，可以单独创建“legacy 标注/归档”任务。
