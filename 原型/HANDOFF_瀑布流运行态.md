# 交接：瀑布流运行态设计 + 环境挂载问题

## 0. 环境问题（新会话首先验证）
- **症状**：会话中途 `/Users/david/Downloads/agentstore-ui`（工作目录）的**绝对路径**读写失败，报 `No such file or directory`；Read/Write/Edit 工具走绝对路径全部失败。
- **真因**：`/Users/david 是启动时的**沙箱挂载/映射**（真实家目录是 `/Users/david/panfuchang.1`，`whoami`=panfuchang.1），会话中途挂载会掉 → `/Users/david 整个路径在文件工具的命名空间里不存在。**不是权限、不是只读**。挂载会**反复 flap**（时好时坏）。
- **绕过办法（本会话验证有效）**：Bash 的 cwd fd 仍活着，用**相对路径**能正常读写：`builtin cd 原型` / `builtin cd ..` 相对跳；`/bin/cat -n f`、`sed -n`、`grep` 读；写/改用 `venv/bin/python - <<'PY' ...` 做精确字符串替换（已验证可靠）。**别用 `cd 绝对路径`（会静默失败或触发 zoxide）；用 `builtin cd 相对`。**
- **新会话预期**：重新挂载后绝对路径工具应恢复；先 `venv/bin/python -c "import devkit.app; print(1)"` 和跑一次测试确认可读写，再继续。

## 1. 当前进度：P1 运行态已全部落地，测试绿
M/N/O 系列 + **doc 16 P1 运行态**全部在盘。核心测试 **9 项全绿**：
waterfall / run_scope_commands / workflow_cli / workflow_runtime_boundaries / devkit_scope / agent_contract / fullscreen_layout / p2 / **run_state(新增,44 断言)**。
基线红（HEAD 就红，非本次回归，签名不变）：integration(登录) / developer_journey(缺 config.yaml fixture) / p1(plan selected_step) / p3(session path) / input(补全 snapshot)。见记忆 `devkit_test_baseline.md`。

### P1 改动索引（doc 16 §9/§11）
- `devkit/models.py` OP 新增：`run_state`(默认"done"，向后兼容) / `partial_text` / `full_text` / `lane_total` / `lane_done`；`kind` 扩展 `action|parallel|subagent`（纯附加，旧 op 逐字节不变）。
- `devkit/ui/waterfall.py`：`run_state_glyph()`(queued○/thinking✻✳✱呼吸3帧/streaming▸·闪烁2帧/waiting⏸/done⏺✓/error✗/warn⚠) + `render_alive_op()`(单行动作 + ⎿结果行 + 并行父▸done/total + subagent子行)；`render_op(op,is_cursor,frame)` 按 kind 分派（action/parallel/subagent 走运行态，其余走旧树）。`_alive_text` 对 queued/waiting **不泄露** full_text。
- `devkit/ui/stream.py`：`render_rows(...,frame)` / `render(...,frame)` 透传动画帧。
- `devkit/commands/handlers.py`：`_is_alive_demo_prompt`(触发词 **"调研"**，与既有 flat 路径 "研究 AI coding assistants" 不冲突) / `_run_alive_demo`(建 timeline，所有 op 先 queued○落流) / **`tick()`**(状态机推进器：stream 逐字符 / parallel 各 subagent 独立推进+父 lane_done 实时 / approval 真实暂停 paused+pending_wait_block / final 调 `_finish_run`) / `_resume_alive_demo`(allow→done, deny→warn+fallback)。`_execute_run` 顶部路由；`resolve_wait_block` 加 `alive_demo_approval` 分支复用 `_normalize_ppt_demo_decision`。
- `devkit/app.py`：`__init__` 加 `alive_run/stream_mode(auto|step)/animation_frame/tick_interval(0.12)`；`_render_frame` 用户瀑布流 render_rows 传 `frame=animation_frame`；**`_TickingInput`** 包装 TerminalInput，auto 模式有活跃流时 `select` 定时(~120ms) pump `tick()`+动画帧，**暂停/无流退化为纯阻塞读（零轮询）**；`_pump_once/_alive_active/_wants_auto_tick/step_tick`；step 模式 **F5** 单步（仅活跃流时拦截，不撞 workflow 调试 F5）。

### 手动看效果
`venv/bin/python -m devkit.app` → 起 session（auto 模式）→ 输入含"调研"的 prompt（如 `并行调研 3 家竞品`）→ 看思考流式→检索→并行 3 子代理各自流动 ▸n/3→审批就地暂停→allow/deny→写产物→完成。

## 2. 待办：P2 / P3（doc 16 §10）
- **P2**：开发者模式并行子代理**子树展开**（每 subagent 挂 prompt_rendered/tool/final_response 完整子树，tier=developer，ESC 全屏可见）+ **F12 看板 timeline** 泳道并行色块时间重叠。数据模型已就位（parent kind=parallel + N subagent parent_id 指父）。
- **P3**：workflow demo（东京 PPT，`_run_ppt_demo`）的 **node 内运行态** + 并行渲染大纲页；node 间 F10 单步 / node 内 tick 自动流。可复用 tick() 引擎与 render_alive_op。

## 3. 关键约束回顾（别踩）
- Plan 绝不进 stream（`stream.add_plan` 仅交互区 footer）；接受 Plan 必须清 `pending_plan_panel=None`。
- 用户瀑布流隐藏 developer 层（tier）；auto 隐藏 node 英文名层只显中文 step；运行态 op tier=user 两个视图都显。
- 审批必须真实暂停（paused + pending_wait_block），复用 `_pause/_resume` 模式；tick 在 paused/无流时 no-op。
- demo log 用中性占位路径（`reports/…`、`workspace/`），**不写死用户名**（是 panfuchang.1，不是 david/henry）。测试已断言不含 `panfuchang`/`/Users/`。
- 每步跟 headless：`rm -f ~/.devkit_v04_state.json` 后 `venv/bin/python -m devkit.tests.test_<name>`；运行态用 `tick()` N 次确定性推进断言（见 test_run_state.py 范式，render() 会写 ANSI 需 _hush 静音）。
- **附加式改动原则**：run_scope_commands(gate) 锁死了 flat 同步 market-research 输出（17 断言，dispatch 后产物立即出现）——运行态流是**另起触发词**的独立路径，不能改那条 flat 路径。
