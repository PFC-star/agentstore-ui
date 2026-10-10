
---

## 附录 A · 校验基线与已知失败

> 事实源：`原型/devkit/tests/`，跑法 `cd 原型 && python3 -m devkit.tests.<模块>`；每次跑前 `rm -f ~/.devkit_v04_state.json` 清瞬态。

**回归判据**：看签名而非绝对失败数（`DevKit已实现功能变更记录.md §0`）。

### A.1 稳定绿测试模块（回归必看）
| 模块 | 覆盖点 |
|---|---|
| `test_waterfall` | 三级瀑布流树、折叠钻取、tier 可见性 |
| `test_run_scope_commands` | run scope 命令白名单、Ctrl+C 中断 |
| `test_workflow_cli` | workflow 命令面 |
| `test_workflow_runtime_boundaries` | workflow node 级调试断点、tick 边界 |
| `test_devkit_scope` | 命令 scope 分层、page 路由、MCP 全命令面 |
| `test_agent_contract` | Agent Package 契约（metadata/policy/tools） |
| `test_p2` | 瀑布流 op 结构化（含 auth_event/suggested_fix） |
| `test_fullscreen_layout` | 五区布局、Topbar/Todo strip 位置 |
| `test_run_state` | run_state 状态机（208 个断言 · 含 workflow node 调试全链路） |

### A.2 已知红（HEAD 基线破损，与功能无关）
| 模块 | 根因 |
|---|---|
| `test_p1` `test_p3` `test_integration` `test_developer_journey` `test_input` | 历史 fixture 破损：`/login <email>` 不再置 `logged_in`、`/new <name> <path> full` 静默 no-op、部分测试用 `/new` 内联参数（现 `/new` 是纯向导），首个 login/scaffold 断言失败后级联全红 |

**判断某次改动是否引入回归**：`git stash` 我的改动 → 跑同样的 headless 模块 → 对比"哪些绿变红 / 红的签名是否变化"，而非看绝对失败数。

---

## 附录 B · 命令-作用域可用性矩阵

> 事实源：`原型/devkit/app.py:_cmd_available()`（`app.py:134-183`），四组白名单裁决。scope 由 `state.current_scope` + `state.current_project` + `state.run_state` 共同推导。

| 命令 | devkit（未开项目） | project（已开项目） | page（资源页内） | run（会话中） |
|---|:---:|:---:|:---:|:---:|
| `/help` `/version` `/upgrade` `/exit` `/login` `/logout` | ✅ | ✅ | ✅ | ✅ |
| `/new` `/open` `/close` `/delete` | ✅ | ✅ | ❌ | ❌ |
| `/workspace` | ✅ | ✅ | ❌ | ❌ |
| `/init` `/doctor` `/edit` `/config` `/env` `/ide` | ❌ | ✅ | ❌ | ❌ |
| `/sync` `/build` `/test` `/validate` | ❌ | ✅ | ❌ | ❌ |
| `/tool` `/skill` `/prompt` `/knowledge` `/policy` `/mcp` | ❌ | ✅ → page | 裸词子命令 | ❌ |
| `/node`(agent) `/workflow` | ❌ | ✅ → page | 裸词子命令 | ❌ |
| `/run` | ❌ | ✅ → run | ❌ | ❌ |
| `/mode` `/approve` `/reject` `/skip` `/resume` `/fork` `/rewind` `/diff` `/artifacts` `/compact` `/context` | ❌ | 部分 ✅ | ❌ | ✅ |
| `/submit` `/review` | ❌ | ✅（需登录+在线） | ❌ | ❌ |

**page scope 特殊约定**：进入资源页后（如 `/tool` → Tool ▸），命令**无需 `/` 前缀**，裸词直接执行（`add` / `list` / `edit <name>` 等）。项目级 slash 命令此时被 block（除 `help`/`exit`/`ide`），返回 project scope 用 `back`/`exit`。

**run scope 特殊约定**：run 中输入无前缀纯文本 = 追加多轮 prompt（同 session）；`/` 开头命令仅限 `RUN_COMMANDS`（`app.py:34`）；`Esc` 空行进 NORMAL 模式；`Ctrl+C` 中断进 `interrupt_choice`。

---

## 附录 C · 实现索引（file:symbol）

> 事实源：`原型/devkit/`。这份索引让 PRD 需求可追溯到代码，改需求前先看代码，改代码后同步 PRD。

### C.1 顶层
| 概念 | 位置 |
|---|---|
| 入口 shim | `devkit_v04.py` |
| 主 App 与事件循环 | `devkit/app.py::main()` |
| 版本常量 | `devkit/__init__.py:6` `VERSION = "0.4.0"` |

### C.2 状态模型
| 概念 | 位置 |
|---|---|
| AppState 全字段 | `devkit/state.py:12-108` |
| 瞬态字段（重启清空） | `devkit/state.py:116-119` `_TRANSIENT` |
| Session/Workspace 配对 | `devkit/state.py:166-189` `new_session()` |
| 持久化路径 | `~/.devkit_v04_state.json` |

### C.3 命令面
| 命令族 | 定义位置 |
|---|---|
| Scope 裁决 | `devkit/app.py:134-183` `_cmd_available()` |
| 命令补全 | `devkit/ui/completion.py:245-278` `CommandRegistry.suggest()` |
| `/tool mcp` 子命令分发 | `devkit/commands/handlers.py:9096` `_tool_mcp()` |
| Policy 命令 | `handlers.py:2055` `cmd_policy()` |
| MCP `connect` 实现 | `handlers.py:9837` `_mcp_connect()` |
| Tool code-as-schema | `handlers.py:7521` `_tool_signature_schema()` |
| Node 校验 | `handlers.py::_validate_node()` |
| Workflow 校验 | `handlers.py::_validate_workflow()` |

### C.4 运行态
| 概念 | 位置 |
|---|---|
| `alive_run` 结构 | `devkit/app.py:125` |
| `tick()` 引擎 | `handlers.py:6472` |
| 自动推进冻结 | `app.py:3214` `_wants_auto_tick()` |
| F9 调试开关 | `handlers.py:6201` `alive_debug_toggle()` |
| F10 单步 | `handlers.py:6215` `alive_debug_step()` |
| F5 continue | `handlers.py:6225` `alive_debug_continue()` |
| Shift+F5 停止 | `handlers.py:6234` `alive_debug_stop()` |
| Shift+Tab 切换模式 | `app.py:1509` `_shift_tab_switch_mode()` + `handlers.py:4579` `apply_mode_switch()` |
| Ctrl+C 中断 | `app.py:1439` `interrupt_choice` |
| 审批解析 | `handlers.py:6655` `_resume_alive_demo()` |

### C.5 构建
| target | 分支 |
|---|---|
| `cmd_sync` 入口 | `handlers.py:7126` |
| `_sync_generated` 分派 | `handlers.py:7180` |
| effective_policy 合成 | `handlers.py:7311-7356` |
| MCP 生成 | `handlers.py:7225-7309` |
| Tool contract 反解 | `handlers.py:7367-7409` |
| Node 装配 | `handlers.py:11424` `_sync_node_assembly()` |
| `cmd_build` | `handlers.py:6995` |

### C.6 治理
| 概念 | 位置 |
|---|---|
| Policy 校验 | `handlers.py:2122` `_policy_validate()` |
| policy.yaml 种子 | `handlers.py:780-852` `_project_policy_seed()` |
| Node 权限收窄校验 | `handlers.py:11130` `_validate_agent_policy_ceiling()` |
| 每 host method 解析 | `handlers.py:7445` `_yaml_host_method_map()` |
| MCP config resolver | `handlers.py:141-155` `_mcp_config_file()` |
| Tool 参数 schema | `handlers.py:7567` `_tool_params_schema()` |
| Retrieval 校验 | `handlers.py:8437` `_validate_retrieval_config()` |
| TDC 种子 | `handlers.py:770-777` |

---

## 附录 D · 术语表

| 术语 | 含义 | 事实源 |
|---|---|---|
| **DevKit** | Agent Store 开发者侧本地终端工具（纯 TUI） | `devkit/__init__.py`、`app.py` |
| **Agent Package** | 一个 Agent 项目的磁盘工程单元；根 `metadata.yaml` + 开发者源 + `trismind/generated/**` 装配 + `.trismind/` 本地状态 | `demo_projects/*/metadata.yaml` |
| **Agent（主 Agent）** | 可被调用的智能体本体；auto 心智下自主生成 Plan 并组合 Node | `trismind/generated/agent.yaml` |
| **Node（Subagent）** | 职责隔离的执行单元；`nodes/<id>/node.yaml`；有独立 prompt/dod/requirements/model/execution/interaction/permissions；可被主 Agent 组合或被 Workflow 串联 | `demo_projects/travel-ppt-agent/nodes/` |
| **Workflow** | 固定 node 链；`workflows/<id>.yaml` 扁平单文件；`steps[]` 用 `node_ref` 串联 | `travel-ppt-agent/workflows/deck_production.yaml` |
| **Session** | 可恢复对话上下文；`sess_NNN`；与 Workspace 一一配对 | `state.py:166` |
| **Workspace** | 产物目录；`ws_NNN`；mode 三档 versioned/direct/readonly | `state.py:166` |
| **Run** | 一次运行，三种入口：agent（主）/ node（单跑）/ workflow（专项）；每次运行合成 `effective_run_config` | `.trismind/runs/<run_id>/` |
| **Turn** | 一次运行内的一轮 prompt-response；多轮共享同一 session/workspace | 运行态 |
| **OP** | 瀑布流的最小可见事件单元；`kind` ∈ `step/node/op/wfnode/stream/parallel/approval/plan_gate/final` 等；`run_state` ∈ `queued/thinking/streaming/waiting/done/error/warn` | `models.py::OP` |
| **run_state（会话级）** | AppState 的状态机：`idle/waiting_prompt/executing/plan_review/plan_paused/waiting_approval/waiting_user/interrupt_choice` | `state.py:54` |
| **auto 模式** | 自动协作；主 Agent 现场生成/修订 Plan | `run_structure="automatic"` |
| **specialized 模式** | 专项处理；跑固定 workflow，无 Plan 门，可 node 级调试 | `run_structure="specialized"` |
| **capability 能力权限** | `agent.plan / workspace.read/write/delete / web.read / knowledge.read / content.publish / ticket.create / sandbox.execute / external.* / order.* / payment.* / user.ask / user.confirm` 等 | `handlers.py:_project_policy_seed()` |
| **控制策略四态** | `allow / auto_permissions / user_confirm / deny`；rank 0-3；节点级 policy 只能收窄（rank 只增不减） | `handlers.py:11125` |
| **effective_policy** | `policy.yaml` + mcp 配置 + workspace mode 合成产物；运行时以此为准 | `trismind/generated/effective_policy.yaml` |
| **TDC** | 四维交付治理：DoD（目标一致性）/ 角色一致性 / 事实与引用一致性 / 红线语义；交付前仿真检查落 `tdc_decision`(pass/rewrite/degrade/block) | `.trismind/tdc.yaml` |
| **code-as-schema** | Custom Tool 的契约从 `@tool` 装饰器 + 类型注解 + docstring **反解**生成（不 import 模块，纯正则解析源码） | `handlers.py:7521` |
| **submission bundle** | `/build` 打包产物；`.trismind/builds/<project>.zip` + `manifest.yaml`；是 `/submit` 上传给平台审核的对象 | `.trismind/builds/` |
| **瀑布流三级树** | step（中文步骤/todo）→ node（英文子代理）→ op（工具/技能/审批/artifact 等具体动作） | 14 号交互设计线稿 §3.1 |
| **五区布局** | Topbar / Waterfall / Todo strip / Interaction area / Inputbar；固定，交互面板在 Inputbar 上方保留区 | 14 号线稿 §3.1 |

---

## 附录 E · 与旧文档的偏离清单

> 本 PRD 以代码为准。以下是运行版实现相对旧文档的关键演进，PRD 各章节已在正文标 ⚠️ 并说明；此附录是集中索引。

### E.1 目录布局演进
| 旧文档（总纲 V2 §5.1） | 运行版实际 | 说明 |
|---|---|---|
| `agent.yaml`（根 Manifest） | `metadata.yaml` + `trismind/generated/agent.yaml`（生成物） | 根 `metadata.yaml` 只保留最小产品身份；真正的装配入口是 `trismind/generated/agent.yaml`（只读） |
| `.trismind/config.toml` | `trismind/config.yaml`（源）+ `trismind/config.toml`（本地身份） | 分层：无点前缀 `trismind/` = 开发者源，`.trismind/` = 本地状态/生成 |
| `.trismind/policy.yaml` | `trismind/policy.yaml` | 同上分层 |
| `.trismind/mcp.yaml` | `tools/mcp/<name>/config.yaml`（folder 布局） | 每个 MCP 一个文件夹，允许附属文件 |
| `skills/<name>/<name>.skill.yaml` + `<name>.md` | `skills/<name>/SKILL.md`（Agent Skills frontmatter） | 无独立 `.skill.yaml` |
| `tools/<name>.tool.yaml` | `tools/<name>/tool.py` + `README.md` + 生成 `trismind/generated/tools/<name>/tool.yaml` | code-as-schema，源是 tool.py |
| `test/cases/<name>.test.yaml` | `test/<name>.test.yaml`（扁平） | 无 cases 子目录 |
| `workflows/<name>/workflow.yaml` | `workflows/<name>.yaml`（扁平单文件） | 变更记录 §3 |

### E.2 命令面演进
| 旧命令 | 现在的做法 | 事实源 |
|---|---|---|
| `mcp perm <name> [tool] [值]` | 编辑 `config.yaml` 的 `control` + `/sync mcp` | MCP_使用与设计.md |
| `mcp show / status / get <name>` | `list`（全量）或直接看 `config.yaml` | 同上 |
| `mcp test <name>` | `connect <name>` + `schema` 查看工具能力 | 同上 |
| `mcp ide / edit <name>` | 直接用编辑器打开 `tools/mcp/<name>/config.yaml` | 同上 |
| `mcp reload <name>` | `connect <name>`（重连即重新校验+握手） | 同上 |
| `mcp reset <name>` | 手动改回 `config.yaml`（不再有一键重置） | 同上 |
| `mcp logs <name>` | 原型阶段无独立日志命令 | 同上 |
| `mcp enable/disable` | 编辑 `config.yaml` 的 `enabled` + `/sync mcp` | 同上 |
| `mcp auth <name>` | `connect <name>` | 同上 |
| `mcp add-json` | 保留：从 JSON 定义注册 | 保留 |
| 独立 `bundle` / `check` 命令 | 并入 `/build` 与 `/submit`（一期不设独立命令） | 总纲 §10.1 |
| `/prompt list/init/edit` 分步 | `/prompt system` 裸词一步到位（`prompts/system.md` 存则打开、不存则先创建） | 变更记录 §1 |
| `/agent` | 命名不一致：命令实现是 `cmd_node`，help 里叫 `/agent`；`node/workflow` 是 `project_cmds` 白名单里的实际入口 | ⚠️ 命名待收敛 |

### E.3 Node/Workflow 演进
| 旧文档 | 现在 | 说明 |
|---|---|---|
| 每 node 独立 `nodes/<id>/policy.yaml` | 四块（model/execution/interaction/permissions）**内联进 `node.yaml` 顶层** | 变更记录 §4 |
| `node.yaml` 有 `policy: policy.yaml` 引用 | 引用行删除 | 同上 |
| node/workflow 的 `version: 1.0.0` 必填 | version 改为**非必填**（脚手架不写、demo 已删） | 变更记录 §6 |
| Node 页有独立 `policy` 子命令 | 用新增的 `node` 命令直接打开 `node.yaml` 编辑四块 | 变更记录 §5 |
| Tool 页有 `test` 子命令 | 从 dispatch 移除；用 `/policy test` 做策略决策预览 | 变更记录 §8 |

### E.4 能力名对齐
文档 `07_Agent工具权限矩阵设计.md` 用了一些代码里不存在的能力名（如 `message.send` / `require_user_confirm` 等）。**以代码为准**：`_project_policy_seed()` 里列的能力才是当前生效的名字。

