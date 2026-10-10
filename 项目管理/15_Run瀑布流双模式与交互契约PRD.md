# Run 瀑布流双模式与交互契约 PRD（N 系列）

> **文档状态：当前方案（PRD）**
>
> 本文汇总 DevKit 原型 `run` 期瀑布流在 N 系列迭代（N1–N13）中确立的**交互契约与语义**，是 [14_Run瀑布流开发者例程线稿](./14_Run瀑布流开发者例程线稿.md) 的落地补充。凡本文与 doc 14 旧描述冲突处，**以本文为准**。
>
> **上位文档**：运行语义以 [12_Prompt_Workflow混合编排架构](./12_Prompt_Workflow混合编排架构_PPT示例.md) 为准；视觉/键位以 [devkit产品交互设计](./devkit产品交互设计.md) §13 为准；本文补充双瀑布流分层、审批/需求收集语义、模式切换执行链路、轨迹字段。

---

## 1. 两种运行模式（mode）

| 模式 | 触发 | Plan 形态 | 瀑布流层级 | 调试 |
|---|---|---|---|---|
| **auto 自动协作** | 默认 | **纯文字 TODO 步骤**（`☐/☑` + 序号 + 目标文字，**不带 node**） | step→node→op（主 Agent 自行编排） | 无 |
| **specialized 专项处理** | `/mode` 选专项 workflow，或 Shift+Tab 切入 | 不产生 Plan（固定 workflow 已定义步骤） | **首层就是 node**（node→tool/final_response，层级更少） | **默认进入调试模式** |

- **模式只在输入框角标标识**：`run:<session> · auto ▸` / `run:<session> · <workflow名> ▸`。Topbar / Todo / Statusbar 一律不标模式，run setup 摘要也**不再打印**"改模式用 /mode（可切 specialized：…）"提示行（N1）。
- auto 的 plan 是纯文字步骤，绝不出现 node 引用（N2/N12）。node 编排是 specialized 模式独有。

## 2. 两层瀑布流（tier）

瀑布流按可见性分两层，由 op 的 `tier` 字段（`user` / `developer`）控制：

| 瀑布流 | 何时看到 | 显示内容 | 渲染开关 |
|---|---|---|---|
| **用户瀑布流** | 运行中（INSERT 模式），面向用户 | 只显 `tier=user` 的 op：step/node 骨架、审批、产物、面向用户的 final_response、以及**所有报错/警告** | `render_rows(developer_mode=False)` |
| **开发者瀑布流** | 按 ESC 进入 NORMAL 全屏浏览 | 显全部 op，含 `tier=developer` 的运行细节 | `render_rows(developer_mode=True)`（默认） |

- **developer 层**：`prompt_rendered`、`skill_call`、`hook.*`、`tdc_decision`、成功的低层 `tool.*` 细节。这些"面向用户的输出"在开发者模式其实是某模块的 output，归到对应模块下。
- **关闭开发者瀑布流回到用户瀑布流时**，developer 层 op 及其整棵子树隐藏，只显用户瀑布流。
- 报错/警告 op **永远**在用户瀑布流可见（用户需要看到失败）。
- 已操作过的交互（审批、需求收集）在瀑布流留结果，交互区提示（footer 面板）在操作完即消失，不重复显示。
- 实现：`OP.tier`、`Stream.is_visible(idx, developer_mode)`、`_tag_developer_tier_ops()`。

## 3. user.ask 的两种归类（N6）

运行期的 `user.ask` **只有两类**，各有专门块，不再有泛化 confirm：

1. **需求收集（requirement collection）**：有专门的问卷块。提交后：
   - 用户瀑布流：`需求收集 · 用户已回答` 结果块，每题显示 `问题 → 回答`（问题文本+选择都清楚，N7）。
   - 开发者瀑布流：额外一条 `user.ask · 需求收集` 工具调用 op，含 `mode / question / options / selected`（ESC 下按工具调用形式呈现，可在最上层）。
2. **权限审批（approval）**：所有工具/内容确认统一走 `approval.required` → `approval.resolved`，用审批面板。**必须真的暂停等待用户应答**，不是回放。

## 4. 审批交互（真实暂停）

- auto 演示（PPT）运行到第一处网络访问时**真实暂停**（`run_state=waiting_approval`），在输入框上方交互区弹审批面板：`允许一次 / 本会话允许 / 拒绝`，↑↓ 选择、Enter 确认、Esc 保持暂停。
- 应答后继续运行剩余段（`_resume_ppt_demo`）；拒绝则该工具降级为 ⚠ 警告并用本地知识兜底。
- **防死循环**：接受 Plan 时必须同时清掉 `pending_plan_panel`，否则交互区 Enter 会一直命中 Plan 面板→重复触发运行（N 修复）。footer 分派顺序：wait_block 优先于 plan_panel。

## 5. 专项 workflow 调试模式（Python debugger 键位）

- specialized workflow 运行后**默认进入调试模式**（`stage=debug`），不在瀑布流打字提示，而用交互区地铁式进度条 + F 键：
  - **F5** 继续执行（跑到结束）· **F10** 单步（下一 node）· **F11** 进入当前 node（重跑本步）· **Shift+F5** 停止
- 调试**按 node 分步**，node 内不可再分步。地铁进度条以 **node_ref** 标注当前/已完成/未来节点（`◉/✓/○`）。
- **模式切换执行链路（N9 修复）**：从 auto Shift+Tab / `/mode` 切到专项 workflow 后输入 prompt，走 `append_run_prompt` 的 `specialized` 分支 → `_run_workflow(execution=debug)` → 进入调试。
  - `_switchable_workflows()` 只列真实注册且已 sync 的专项 workflow，不再退化到会被拒绝的 demo 幽灵列表。

## 6. op 轨迹字段（吸收 session.jsonl，N13）

开发者瀑布流的 op 详情吸收真实 harness 轨迹（session.jsonl）字段，对应 inspector 五标签：

| UI 标签 | op section 字段 | 来源 |
|---|---|---|
| Summary · Hierarchy | `hierarchy`（turn/step/node） | `tool/call.data.turn/step/callId` |
| Summary · Status | 由符号（✓/✗）+ `status` | `tool/result.message.content[].isError` |
| Payload | `payload` | `tool/call.data.arguments`（JSON） |
| Result | `result` | `tool/result.message.content[].text` |
| Schema | 工具描述 | `request/header.data.header.tools[]` |
| Timing | `timing`（started/duration/source） | `tool/call.time` 与 `tool/result.time` 差值 |

- 产物 ref 用**相对路径**（`output/outline.md`），`kind=file`（不再用 `outline@v1` 别名 / `kind=outline`）。开发者可 Ctrl+O 打开对应产物或某一层 prompt。
- `prompt_rendered` 的 `layers` 标识**哪几层 prompt 进来了**（system / instruction / node / skill），删除 `scope` 字段。
- 工具 op 不放冗余 `status: ok`——不报错即 ok，报错才红色标识。

## 7. 命令可用性矩阵（run 期）

| 状态 | 可用交互 |
|---|---|
| `waiting_prompt` | 输入 prompt 起运行；Shift+Tab / `/mode` 换模式；`/run --session/--workspace` 换会话/工作区 |
| `plan_review`（auto locked） | 交互区 Plan 面板：接受并执行 / 对话修改（光标到"对话修改"直接输入） |
| `waiting_approval` | 交互区审批面板：允许一次 / 本会话允许 / 拒绝（↑↓ Enter Esc） |
| `waiting_user`（需求收集） | 问卷交互；提交后落结果块 |
| `debug`（专项 workflow） | F5/F10/F11/Shift+F5；地铁进度条按 node 显示 |
| NORMAL（ESC 全屏） | j/k 移动 · Shift+↑↓ 跳轮次 · Enter 展开/折叠 · 1-3 折叠深度（仅最后一轮）· Shift+Enter 跳错误 · Ctrl+O 开 trace/产物 · / 搜索 · i/Esc 回输入 |

---

## 8. 实现索引（原型代码）

- `devkit/models.py`：`OP.tier`、`ExecutionPlan.style`（todo/metro）
- `devkit/ui/stream.py`：`is_visible(developer_mode)`、`render_rows(developer_mode)`、`_render_plan_todo`（文字型）/`_render_plan_metro`（地铁型）
- `devkit/commands/handlers.py`：`_tag_developer_tier_ops`、`resolve_requirement`（双层结果）、`_run_ppt_demo`/`_pause_ppt_demo_for_approval`/`_resume_ppt_demo`（真实审批暂停）、`_execute_workflow_step`（node 首层 + session.jsonl 字段）、`append_run_prompt`（specialized→debug）、`_switchable_workflows`
- `devkit/app.py`：`_render_frame`（INSERT=user 瀑布流）、`_render_normal_fullscreen`（ESC=developer 瀑布流）、`_workflow_debug_footer_lines`（F 键地铁）
