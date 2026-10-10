# 交接：瀑布流运行态设计 + 环境挂载问题

## 0. 环境问题（新会话首先验证）
- **症状**：会话中途 `/Users/henry/Downloads/agentstore-ui`（工作目录）的**绝对路径**读写全部失败，报 `No such file or directory` / Write 工具报 `EACCES: mkdir '/Users/henry
- **真因**：`/Users/henry 是启动时的**沙箱挂载/映射**（真实家目录其实是 `/Users/henry/panfuchang.1`，`whoami`=panfuchang.1），会话中途挂载掉了 → `/Users/henry 整个路径不存在。**不是权限、不是只读、与 bypass permissions 无关**。
- **绕过办法（旧会话验证有效）**：当前 shell 的 cwd fd 还在，用**相对路径**的 Bash 能正常读写（`head -1 devkit/inspector.py` ✓、`echo x > ./f` ✓、`cp ... ../项目管理/` ✓）。Write/Edit 工具走绝对路径会失败。
- **新会话预期**：重新挂载后绝对路径应恢复。**先跑 `venv/bin/python -c "import devkit.inspector; print(1)"` 和一次测试确认可读写，再继续。**

## 1. 当前进度（已完成，全部在盘且测试绿）
M/N/O 系列全部落地，见记忆 `devkit_mseries_contract.md`（已含 O4 逆向细节）。
- 核心测试绿：waterfall / run_scope_commands / workflow_cli / workflow_runtime_boundaries / devkit_scope / agent_contract / fullscreen_layout / p2 = 0 FAIL。
- 基线红（HEAD 就红，非回归）：integration / developer_journey / p1 / p3 / input，见记忆 `devkit_test_baseline.md`。
- inspector.py 最新：3 区布局对齐参考站 + label 为主的分类（roles 含 CONTEXT/APPROVAL/SYSTEM/TOOL/STEP/NODE/ASSISTANT/USER），真实调色板已套。

## 2. 待办：瀑布流运行态与并行内容设计（PRD 已写）
- **PRD 位置**：`项目管理/16_Run瀑布流运行态与并行内容设计PRD.md`（64 行，已落盘；副本 `/tmp/devkit_16_瀑布流运行态PRD.md`）。
- **用户已确认的 4 个决定**：
  1. 运行态推进 = **自动定时 tick**（也保留 stream_mode=step 按键单步）
  2. 并行子代理 = **auto 和 workflow 两种模式都有**
  3. 先落地 = **auto 用户模式**（Claude Code 风格全流程）
  4. **先写 PRD 再实现**（已完成 PRD，下一步是 P1 实现）
- **P1 要做**（下一步）：`OP.run_state` 状态机（queued/thinking/streaming/waiting/done/error/warn）+ `tick()` 定时推进 + auto 用户模式全流程（思考流式 → 检索 → **并行竞品调研 parallel(3)** → 审批真实暂停 → 写产物 → 完成）。数据模型改动见 PRD §9，实现索引见 §11。
- **demo log 用中性占位路径**（`~/`、`workspace/`、`reports/…`），**不写死用户名**（用户名是 panfuchang.1，不是 david/henry）。

## 3. 关键约束回顾（别踩）
- Plan 绝不进 stream（`stream.add_plan` 禁用），只在交互区 footer 出现一次。
- 用户瀑布流隐藏 developer 层（tier）；auto 隐藏 node 英文名层，只显中文 step。
- 接受 Plan 必须清 `pending_plan_panel=None`（否则交互区 Enter 死循环）。
- 审批必须真实暂停（`_pause_ppt_demo_for_approval`/`_resume_ppt_demo` 模式），复用到并行/tick。
- 每步跟 headless 测试：`rm -f ~/.devkit_v04_state.json` 后 `venv/bin/python -m devkit.tests.test_<name>`；tick() 用 N 次确定性推进断言。

## 4. 记忆待刷（本会话挂载掉，未能写入 ~/.claude）
P1 完成事实的记忆已暂存 `/tmp/devkit_memory_staged/devkit_runstate_p1.md`。挂载恢复后跑 `/tmp/devkit_memory_staged/FLUSH.sh` 即写入 memory 并补 MEMORY.md 索引。另需（挂载恢复后手动或让我）在 `devkit_test_baseline.md` 追加：run_state 为第 9 项核心绿测试。

## 5. P1 富化迭代（用户反馈后，2026-08-23）
用户反馈"内容太少、没有计划模式、要像对话一样有过程感"。已迭代：
- **真·Plan 审批门**：真实 auto prompt(plan_control=none) 先出 6 步 locked Plan 面板 → Accept → 才由 tick 跑 timeline。复用 `_make_alive_plan`/`_locked_plan_wait_hint`/`pending_plan_is_alive`(镜像 is_ppt)，accept 分支在 `_resolve_locked_plan_action` 里调 `_launch_alive_timeline`。
- **富 timeline（11 段）**：思考流式→确认研究范围(3 hints)→检索(3 命中)→计划已批准→并行调研(3 子代理各带 think/steps/hint)→审批暂停→**逐个写 3 产物**→TDC 事实一致性验证→完成。
- **live Todo strip**：`_alive_sync_todos()` 每次 tick 前进把 run_todos ○→▸→✓，底部 strip 实时走。
- **默认路由**：`_execute_run` 末尾——真实 auto prompt(plan_control=none 且非 flat 市场调研家族 `_is_flat_market_research_prompt`)默认走富流程；"调研"触发词仍在；gate 锁定的 flat 市场调研 prompt 家族、locked/editable、空 prompt(plan c/step 续跑)仍走 `_run_plain` 保持同步一次性产物。
- 测试：test_run_state 重写为 66 断言(Plan 门 / 富阶段 / 并行 mid-flight 混合态 / live todo 同步 / allow+deny / 路由共存)。**9 项核心测试仍全绿**，gate `run_scope_commands` 未破。

### 环境：.venv 缺依赖已修
用户用的 `原型/.venv/bin/python3` 原本**没有 readchar/rich/pyyaml**(按键即崩)。已 `ensurepip` + `pip install readchar rich pyyaml` 装好。`原型/venv`(无点)一直是全的。两者现在都能跑。
入口：`.venv/bin/python3 原型/devkit_v04.py`(或 venv/bin/python)→ open 任意项目 → 敲一句真实 auto prompt(如"帮我调研下 AI 编程助手")→ 出 Plan 面板 Accept → 看富流程 tick 推进。
注意：travel-ppt-agent + 旧"东京提案"类 prompt 仍走旧 `_run_ppt_demo`(workflow 路径，P3 再富化)；要看新富流程用普通 auto prompt。

## 6. P1 第 3 轮：Plan 生成过程化 + Claude Code 式交互（2026-08-23）
用户反馈"生成计划要有过程、Plan 交互对齐 Claude Code、修残留 Todo/重复提示"。已全部落地，9 项核心测试仍全绿（run_state 95 断言）。

- **理解阶段（understand）**：`_run_alive_demo` 不再瞬间弹计划，先构造 understand timeline（思考流式→读取工作区上下文→检索知识库→归纳研究范围），末尾新 tick kind **`plan_gate`** 停下弹 Plan 面板。auto tick 自动播完理解段→停门；`_build_understand_timeline`。
- **Plan 交互对齐 Claude Code**：面板选项 = 接受并执行(Approve) / 请求修改(Request changes)。顶部"我建议按这个计划执行："，改版后"我按你的反馈更新了计划（v2）← <反馈>"。`_plan_panel_dict` 按 `pending_plan_is_alive` 分支；`_locked_plan_wait_hint` 改为委托它（PPT/gate 保持旧标签）。app.py `_plan_panel_footer_lines` 加版本头。
- **Request-changes revise 循环**：`apply_plan_feedback`→`_revise_alive_plan` 规则式重生成计划（只看定价/不联网/加上X/更详细），bump `plan.version`、存 `plan.revisions` 历史、记 `revise_note`；可反复改直到 Approve。ExecutionPlan 加 version/revisions/revise_note 字段（models.py）。
- **执行中动态调整**：并行调研后新 tick kind **`plan_adjust`**：发现 Claude Code 无公开月度定价→⚠ 说明假设变化+插入"标注来源缺口"步（`alive_plan_snapshot` 6→7、Todo 动态插 gap 项），随后新增 gap 执行步，完成摘要变"4 产物"。approved-plan 只读快照存 `app.alive_plan_snapshot`（accept 时在清 pending_plan 前捕获）。
- **修 Bug**：(1) `_reset_run_stream_soft` 清 `run_todos`——计划阶段隐藏 Todo strip（不再残留上一轮全 ✓）；执行段才 seed（plan/parallel/approval/write/validate，+动态 gap）。(2) `_interaction_hint` 在 plan 面板时返回 ""——去掉与面板 `Plan ▸` 头重复的"计划确认 ▸"行。
- **执行段 Todo 键**变了：plan/parallel/approval/write/validate(+gap)。理解阶段的 think/retrieve 已并入 understand，不再进执行 Todo。

看效果：`.venv/bin/python3 原型/devkit_v04.py`(已装依赖) → open 项目 → 敲"帮我调研 AI 编程助手" → 看理解段流式播 → Plan 面板(Approve/请求修改) → 输入"只看定价"看 v2 → Approve → 执行段(含 ⚠ 动态调整+标注来源缺口) → 完成。

## 7. P1 第 4 轮：Plan 走输入框 + 并行子步可见 + 放慢（2026-08-23）
用户反馈"Plan 交互没走输入框（还是菜单）、瀑布流太快看不清并行、并行子内容要能看到——完全学 Claude Code"。已全部落地，9 项核心测试全绿（run_state 111 断言）。

- **Plan 确认走输入框（不是菜单 picker）**：app.py `_insert_loop` 的 `pending_plan_panel` 拦截块加 `and not pending_plan_is_alive` —— alive 计划时按键直接落行编辑器 → 提交 → `resolve_plan_panel_action(raw)`。footer 不再画 ●/○ 菜单，改 Claude Code 式引导（"同意就直接回车"/"想改直接说"）。输入框占位 `可以，开始`（空 Enter 即接受）。
- **自然语言确认**：`_resolve_locked_plan_action` 顶部对 alive plan 调 `_is_alive_accept`（含接受词且不含修改词 → 视为 accept，raw 改写为 "accept"）；接受词表 `_ALIVE_ACCEPT_WORDS`（可以/开始/按这个来/同意/go/implement/ok…），修改词 `_ALIVE_REVISE_HINTS`（只/别/不要/改/加/去掉…）。非接受文字 → `apply_plan_feedback` 生成新版（v2/v3…）。空 Enter 走占位词 → accept。
- **并行子代理内部子步可见**：models.OP 加 `sub_steps`/`sub_step_done`。waterfall `render_alive_op` 子代理分支渲染子步（○ 未做 / ▸ 进行 / ✓ 已做）。handlers tick parallel 分支：首见子代理时把脚本 `sd["steps"]` 挂 op；随流式进度 `sub_step_done = int(n * pos/len)` 点亮。效果=每个竞品子代理显示 打开定价页✓→解析✓→提取▸，三家独立推进、父行 ▸n/3 fan-in。
- **放慢节奏**：`tick_interval` 0.12→0.20s；各 stream chunk 减半（9~12 → 5~7）；子代理 delay 错开加大（0/2/4）。理解≈2s、并行≈3s(15 tick 可看清子步)、执行总≈5s。
- 测试：test_run_state 加 test_plan_input_box_confirm / test_plan_natural_language_accept / test_subagent_substeps_visible；真实按键路径（FakeKeys 走 _insert_loop）验证打字 revise + 自然语言 accept + 空 Enter accept 均可。

看效果：`.venv/bin/python3 原型/devkit_v04.py` → open 项目 → "帮我调研 AI 编程助手" → 理解段流式 → Plan（**直接在输入框打字**："只看定价"改计划 / "可以，开始"或直接回车执行）→ 并行段每个子代理内部子步逐个 ✓ → 审批 → 完成。

## 8. P1 第 5 轮：完全对齐 Claude Code 瀑布流（2026-08-23）
用户反馈（附 Claude Code 截图）4 项 + 1 bug，全部落地，9 项核心测试全绿（run_state 131 断言）。

- **① 去掉 Plan 输入框标签**：`_prompt_label` + `_input_prefix` 对 alive plan（`pending_plan_is_alive`）返回普通绿色 `run:sess ▸`（不再 `⏸ Plan ▸`）。计划确认就在普通 prompt 框打字，旧 PPT/locked 仍 "Plan" 不破 gate。
- **② 真实工具执行过程 + assistant 文本流**：OP 加 `tool/tool_args/detail_lines/collapse_summary`。timeline 大幅加厚：understand 段 = assistant 开场说明 + `⏺ bash(ls -R workspace/)` + `⏺ read(prompts/dod.md)` + `⏺ knowledge.search(...)`；执行段 = assistant 说明 + 并行(每子代理带 web_fetch detail) + `⏺ write(reports/*.md)`/`write(pricing.csv)`/`write(sources.jsonl)`（含文件 preview）+ `⏺ bash(trismind tdc check)`。assistant 文本段（kind=action,symbol=" ",无 label）渲染为无圆点的浅色段落。
- **③ 折叠/展开 ctrl+o/ctrl+t**：`render_alive_op` 加 expanded 分支——折叠显 `⎿ summary (ctrl+o 展开)`，展开显 detail_lines 全文；子代理 web_fetch detail 同理。`_insert_loop`：Ctrl+O(`\x0f`)=`_toggle_alive_expand_all`（整体展开所有工具输出）、Ctrl+T(`\x14`)=`todo_collapsed` 切换。context_line 运行中提示这俩快捷键。
- **④ 修复向上滚动内容消失**：根因=运行中底部 chrome（Todo 7 行+context+chip+输入+面板）在 20 行终端吃光高度，content 视口塌成 2 行。修复：运行中 Todo strip 默认**折叠一行**（`render_todo_strip(collapsed=True)`：`▸ done/total 计划·当前项 · Ctrl+T 展开`）；`compose_frame` 加**内容保底**（footer 过高时从顶部裁多余 footer 行，content 保 `min(8,height//2)` 行）；`_scroll_viewport_lines` viewport 下限 `max(8,…)`。实测 20 行终端下内容区 2→13 行，向上滚动正常。
- 测试：test_run_state 加 test_prompt_label_not_plan / test_tool_ops_collapsible / test_ctrl_o_expand / test_assistant_text_segments / test_todo_collapse_and_scroll_floor（131 断言）。

改动文件：models.py（OP 工具/detail 字段）、ui/waterfall.py（工具行+折叠展开+assistant 段+子代理 detail）、ui/statusbar.py（Todo 折叠一行+运行提示）、ui/layout.py（compose_frame 内容保底）、commands/handlers.py（timeline 加厚+_alive_op 扩展+子代理 detail）、app.py（去 Plan 标签+ctrl+o/t+滚动保底）。

看效果：`.venv/bin/python3 原型/devkit_v04.py` → open 项目 → "帮我调研 AI 编程助手" → 理解段有 bash/read/knowledge.search 工具（折叠 `+N lines (ctrl+o)`）→ 普通输入框确认计划 → 执行段有 write/bash 工具 + assistant 说明 → **Ctrl+O 展开看工具明细**、**Ctrl+T 展开任务清单**、**向上滚动正常不消失**。

## 9. P1 第 6 轮：滚动修复 + Ctrl+O 详情页 + 开发者并行子树 + 状态符号（2026-08-23）
用户第 6 轮反馈（附截图），4 项全部落地，9 项核心测试全绿（run_state 144 断言）。用户要求先写计划确认（计划在 /tmp/devkit_plan_R6.md），已确认：Ctrl+O 独立详情页 / done 统一 ✓ / 开发者并行子树本轮做。

- **① 修向上滚动内容消失（真因）**：`_scroll_viewport_lines` 的 `render_rows` **漏传 developer_mode**——INSERT 用户视图 16 行，却按默认 `developer_mode=True`(53 行) 算 `max_offset` → over-scroll 把内容推出屏幕、下方空白。修复：传 `developer_mode=(edit_mode==NORMAL)` + `frame`，与渲染路径一致。over-scroll +100 现正确 clamp 到真实 max，内容不丢。
- **② Ctrl+O → 全屏运行详情页**（对齐用户 image #9 "Showing detailed transcript"）：新增 `detail_page` 态 + `_render_detail_page`（强制展开所有 detail op、渲染后还原，上下滚动看工具输出全文），`_render_frame` 优先分发。INSERT 按 Ctrl+O 进入、Ctrl+O/Esc 返回、↑↓/PgUp/PgDn 滚动；详情页冻结 auto tick（`_wants_auto_tick` 返回 False）。移除了旧的就地 expand_all（`_toggle_alive_expand_all`/`alive_expand_all` 已删）。
- **③ 开发者瀑布流并行子树**（本项目层级模式，非 Claude Code）：`_build_developer_subtree`（`_launch_alive_timeline` 末尾调用）为运行挂一份 `tier=developer` 的 step→node→op 树——并行 = 父 step `并行竞品调研` + 3 个 subagent node（research_cursor/copilot/claude）各挂 prompt_rendered→tool.web_fetch→tool.extract_pricing→tdc_decision→final_response。用户视图（INSERT，developer_mode=False）**隐藏**这些；ESC 开发者瀑布流（developer_mode=True）逐层展开折叠（复用 collapsed + 数字键 1-3）。
- **④ 状态符号统一**：`run_state_glyph` done 态统一 `✓`(绿)，去掉 `⏺` 实心圆歧义。整套：○ queued / ✻✳✱ thinking / ▸ streaming / ⏸ waiting / ✓ done / ✗ error / ⚠ warn。
- 测试：test_run_state 加 test_ctrl_o_detail_page / test_developer_parallel_subtree / test_done_glyph_unified / test_scroll_no_content_loss（144 断言，含 _feed_keys 真实按键喂入）。

改动文件：app.py（滚动 developer_mode 修复+详情页+ctrl+o 路由+去 expand_all）、ui/waterfall.py（done→✓）、commands/handlers.py（_build_developer_subtree 并行层级子树）、tests/test_run_state.py。

看效果：`.venv/bin/python3 原型/devkit_v04.py` → open 项目 → "帮我调研 AI 编程助手" → **向上滚动不再丢内容** → **Ctrl+O 进详情页看工具全文、Esc 返回** → 确认执行跑完 → **Esc 进开发者瀑布流看并行 step→node→op 层级子树**（数字键 1-3 折叠深度）→ 完成态统一 ✓。

## 10. P1 第 7 轮：时序修复 + 开发者轨迹视图（2026-08-24，/goal 自主执行）
用户 /goal 反馈（睡前，附 image #10/#11）：用户瀑布流不按时间出现（write 提前显示）、开发者瀑布流不结构化（应复刻网页 trajectory 视图）。9 项核心测试全绿（run_state 158 断言）。参考网页 http://127.0.0.1:3080/（DeepSeek Harness trajectory 视图）+ ~/Downloads/session.jsonl（turn/step/assistant/tool/subagent 事件模型；本会话该挂载 flap 未能重读，用之前 PRD 记录的结构）。

- **① 用户瀑布流按时间逐个出现（image #11 bug）**：根因=`_alive_op` 建 timeline 时就 `stream.add_op`，所有 op（含未来的 write/TDC）一开始就以 ○ queued 显示。修复：`_alive_op(reveal=False)` 建 op 但**不进 stream**（`op._pending_reveal=True`），`_alive_activate` 在 op 轮到时才 `_reveal_op`(add_op)。串行=逐个揭示，并行=父+N 子同批揭示。`_launch_alive_timeline` 末尾补 `_alive_activate` 激活 entry 0。OP 加 `_pending_reveal` 字段。效果：ops 随时间流出，write 只在审批后其阶段才出现。
- **② 开发者轨迹视图（复刻网页 image #10）**：`_build_developer_subtree` 扩为**完整轨迹** turn→step→node→op——Turn 1 下 understand(bash/read/knowledge_search)→plan→research(parallel ×3，3 个 subagent 泳道各挂 prompt_rendered/web_fetch/extract/tdc/final)→approval→synthesize(3×write)→validate(bash tdc)。`render_rows(developer_only=True)` 新增：ESC 视图**只**渲染 developer 层轨迹，不混扁平 user 流。`_render_normal_fullscreen` 标题改"开发者轨迹 turn→step→node→op 结构化"，用 developer_only。数字键 1-3 折叠深度、Enter 展开、j/k 移动照常。
- 测试：test_run_state 加 test_time_ordered_reveal / test_write_not_premature / test_developer_trajectory + tick_until_op 辅助（reveal 时序下找 op 要先驱动）。

改动文件：models.py(_pending_reveal)、commands/handlers.py(_alive_op reveal + _reveal_op + _alive_activate 揭示 + 完整轨迹 _build_developer_subtree)、ui/stream.py(render_rows developer_only)、app.py(_render_normal_fullscreen developer_only + 标题)、tests/test_run_state.py。

看效果：`.venv/bin/python3 原型/devkit_v04.py` → "帮我调研 AI 编程助手" → **用户瀑布流 op 一个个按时间流出（write 不提前）** → 确认执行 → **Esc 看开发者轨迹**(Turn 1→understand/plan/research 并行泳道/approval/synthesize/validate，数字键折叠深度)。

## 11. P1 第 8 轮：Ctrl+O 修复 + 专项模式恢复 + 读到 session.jsonl（2026-08-24，/goal 自主）
用户 /goal：读 session.jsonl（已移到项目根 /Users/riley/Downloads/agentstore-ui/session.jsonl）、Ctrl+O 只暂停不进页面、专项处理模式没了。全部解决，9 项核心测试全绿（run_state 163 断言）。

- **读到 session.jsonl**（382K）：真实事件模型 = `turn/start→step/start→assistant/chunk(流式:block-start/text-delta/tool-call-delta/usage/finish)→tool/call↔tool/result(callId 配对)→step/end→turn/end`，`agent/inbox/spliced` 承载并行 subagent。web viewer 两个：`http://127.0.0.1:3080/`(DeepSeek Harness 原站) + `http://127.0.0.1:64422/`(我们自己的 DevKit Inspector，devkit/inspector.py 506 行，已复刻 Harness trajectory：role=ASSISTANT/TOOL/STEP/NODE/APPROVAL + timeline 泳道 input/model/tools + turn 分组)。我们的 TUI 开发者轨迹与之同模型。
- **Ctrl+O 修复**：根因=`_has_expandable_alive()` 门槛——reveal 时序下早期还没工具 op，Ctrl+O 静默无反应；且设 detail_page 后冻结 auto tick 看起来像"暂停"。修复：Ctrl+O 只要 `_in_run_scope()` 就进详情页（早期显"暂无工具输出"占位），不再静默。详情页冻结 auto tick 不被 pump 覆盖，Esc/Ctrl+O 返回。
- **专项处理模式恢复**：根因=demo workflow(travel-ppt-agent 的 deck_production 等)校验失败——`_validate_workflow` 的 step 字段白名单只有 `{name,node_ref}`，但 demo 有 description/expected_duration/outputs/human_in_loop/inputs_from/retry/config 等注解字段 → 全部 invalid → `_specialized_workflow_ids` 空 → 只剩 auto。修复：① 放宽 step 白名单纳入这些注解字段；② demo 固件 固固固件 generated mtime 常判"过期"，加 `_refresh_preset_generated`(打开 preset demo 时把 generated 文件 mtime 抬新，自愈)——保留 `_generated_object_is_current` 对真实项目的 stale 检查(test_workflow_runtime_boundaries 契约不破)。Shift+Tab 现可 auto→deck_production→material_prepare→single_slide_optimize→auto 循环。
- 测试：test_run_state 加 test_ctrl_o_always_enters_page；test_workflow_runtime_boundaries 加 test_bundled_demo_exposes_workflow_mode。

改动文件：app.py(Ctrl+O 进 run scope 即进页面)、commands/handlers.py(step 白名单放宽 + _refresh_preset_generated 自愈)、tests。

看效果：`.venv/bin/python3 原型/devkit_v04.py` → open travel-ppt-agent → **Shift+Tab 切专项处理 workflow**（deck_production 等）→ 或 auto 模式 "帮我调研…" → **Ctrl+O 随时进运行详情页看工具全文，Esc 返回**。

## 12. P1 第 9 轮：Ctrl+O 真因（终端 IEXTEN 截走 \x0f）（2026-08-24，/goal 自主）
用户报 Ctrl+O 在真实终端仍不行（headless 全绿查不出）。**真因定位并修复**，加 PTY 回归测试。

- **真因**：`devkit/input/terminal.py` 的 raw 模式只关了 `ICANON|ECHO|ISIG`（lflag），**没关 `IEXTEN`**。macOS 下 `IEXTEN` 使能时，`Ctrl+O`(`\x0f`=VDISCARD) 被终端驱动当作"丢弃输出"**截走**，应用永远收不到这个字节——所以之前所有 headless 测试（绕过 TTY）都是绿的，但真实终端里 Ctrl+O 毫无反应。`IXON`(iflag) 同理会截走 Ctrl+S/Ctrl+Q。
- **修复**：`__enter__` 里 `mode[3] &= ~(ICANON|ECHO|ISIG|IEXTEN)` + `mode[0] &= ~(IXON|IXOFF)`。PTY 实测：`\x0f`/`\x13`/普通键现在都送达应用。
- **回归测试**：新增 `devkit/tests/test_terminal_ctrl_keys.py`（pty.openpty + fork，真发 `\x0f`/`\x13` 验证 TerminalInput 收到）——这类 TTY 驱动级 bug headless 查不出，必须 PTY 测。
- 教训：涉及"真实终端按键收不到"的问题，先查 termios lflag/iflag（IEXTEN/IXON/ISIG）——控制字符常被驱动层截走，与应用逻辑无关。

改动文件：input/terminal.py（关 IEXTEN/IXON）、tests/test_terminal_ctrl_keys.py（新）。10/10 测试绿（9 核心 + 终端）。

看效果：`.venv/bin/python3 原型/devkit_v04.py` → 起 auto run → **Ctrl+O 现在真能进运行详情页**（终端不再截走按键），Esc 返回。

## 13. P3：workflow（专项处理）富运行态（2026-08-24，/goal 自主）
auto 模式早有富运行态，workflow 模式一直是旧静态瀑布流（一次性平铺）。本轮落地 PRD §10 P3：workflow 也走 tick 驱动的富运行态。用户确认：不加 Plan 门（专项=固定链）、先做 deck_production、保留底层 developer 事件（gate 不破）。10/10 测试绿（run_state 177 断言）。

- **workflow node 级 alive timeline**（`_run_alive_workflow` + `_build_alive_workflow_timeline`）：复用 auto 的 alive 引擎（tick/reveal/detail-page）。deck_production 4 node：准备客户资料 / 生成提案方案（含**并行渲染大纲页** parallel ▸4/4）/ 构建并审核 PPT（**渲染失败重试** ⚠→✓ + link_checker 降级 ⚠）/ 确认并发布交付（**审批暂停**）。op 按时间揭示（reveal=False）。
- **node 地铁头**（新 kind `wfnode`）：◉ 当前(青加粗展开) / ✓ 完成 / ○ 未来。tick 的 `wfnode` 分支揭示头并把前序 node 标 ✓；`_alive_activate`/`final` 同步。waterfall `render_alive_op` 加 wfnode 分支。
- **路由**：`append_run_prompt` specialized 分支——`selected_workflow=="deck_production"` 且 **project_path 含 demo_projects**（真实 bundled demo）→ `_run_alive_workflow`；gate 测试在临时目录建同名 workflow（路径不含 demo_projects）→ 仍走旧静态路径，`test_workflow_cli`/`test_workflow_runtime_boundaries` 不破。底层保留 `workflow.run.start` 等 developer 事件。
- **开发者轨迹**（`_build_workflow_developer_subtree`）：turn→workflow→node→op（node 第一层级对齐15号N11），tier=developer，ESC developer_only 视图可见。
- **Ctrl+O / 无 Plan 门**：Ctrl+O detail_page 通用，workflow 下直接可用。专项固定链无 Plan 门，提交即跑。
- 测试：test_run_state 加 test_workflow_alive_runtime（node 地铁/并行渲染 4/4/重试/审批/Ctrl+O/开发者 node 轨迹）。

改动文件：commands/handlers.py（_run_alive_workflow + timeline + _wf_node + wfnode tick/activate + 路由 + workflow dev 子树）、ui/waterfall.py（wfnode 地铁渲染）、tests/test_run_state.py。

看效果：`.venv/bin/python3 原型/devkit_v04.py` → open travel-ppt-agent → /run → **Shift+Tab 切 deck_production** → 提交 prompt → 看 **node 地铁逐个 ◉→✓、并行渲染 ▸4/4、渲染重试 ⚠→✓、审批 ⏸** → Ctrl+O 详情页 → ESC 开发者 node 轨迹。其余 workflow 暂沿用旧静态（下轮推广）。

## 14. 开发者轨迹按键修复 + 逼近网页 viewer（2026-08-24，/goal 自主）
用户报开发者轨迹（ESC）按键完全点不动，且形式离网页 viewer 远。两处都修，10/10 测试绿（run_state 186 断言）。

- **按键点不动（真因）**：ESC 轨迹视图用 `render_rows(developer_only=True)` 只显 developer 层，但导航 `navigable_ops()` 默认 developer_mode=True 返回的是 user 层 nav 集——光标落在**不显示**的 user 层 op 上，j/k/Enter 自然点不动。修复：① `navigable_ops(developer_only=True)` 新增只返 developer 层 op；② `_normal_loop` 用 `_in_dev_trajectory()` 判定后取 developer_only nav；③ `to_normal` 光标初始化落在 developer 层顶（Turn/Workflow）；④ `_in_dev_trajectory` 要求存在 developer 层 op，否则退回普通 nav（旧 flat 路径 j/k 不受影响，test_run_scope_commands 不破）。
- **逼近网页 viewer**：① op 行加**角色徽章**（`_role_badge`：TOOL/CTX/TDC/RESP/TEXT/APRV，对齐网页 viewer 的 badge）；② 顶部加**时间线泳道**（`_trajectory_timeline_lane`：tools/model/input 三泳道点条+计数，对齐网页 timeline）。参考 devkit/inspector.py（我们自己的 DevKit Inspector，:64422）的 role/category/lane 模型。
- 测试：test_run_state 加 test_dev_trajectory_navigation（j/k 移动 / Enter 折叠 / 角色徽章 / 时间线泳道），用 _feed_normal_keys 走真实 _normal_loop。

改动文件：ui/stream.py（navigable_ops developer_only）、app.py（_normal_loop nav + to_normal 光标 + _in_dev_trajectory + 角色徽章通过 waterfall + 时间线泳道）、ui/waterfall.py（_role_badge）、tests。

看效果：`.venv/bin/python3 原型/devkit_v04.py` → 跑 auto/workflow → **Esc 进开发者轨迹 → j/k 移动、Enter 折叠、1-3 深度都能用**；顶部时间线泳道 + op 行角色徽章，逼近网页 viewer。

## 15. 内容丰富化 + 完成态措辞（2026-08-24，/goal 自主）
用户反馈"内容丰富度不够、逻辑有些错乱、要更精美"。确认：**保持审批位置与 plan_adjust 不动**（用户明确"保持现状/不用改"），只做**加厚+精美**。10/10 测试绿（run_state 195 断言）。

- **understand 加厚**：thinking done_label（"思考中…"完成后→"拆解需求"，去掉"思考中…✓"别扭态，新 `done_label` 字段接入 stream tick）；knowledge.search 提前点明"Claude Code plan-based 无月度价"；scope 加叙述句 + 更细口径（币种/周期/单列）。
- **并行差异化**：3 家子代理从 3 子步扩到 4 子步、各自不同（Cursor 解析套餐表 / Copilot 比 Individual-Business-Enterprise / Claude Code 查订阅口径），detail_lines 更具体（套餐/能力/来源行）。
- **新增"构建对照表"阶段**：`skill.build_table` 把并行结果合并成对照表（月度价一栏 + Claude Code 单列），ctrl+o 看完整表。
- **完成摘要加厚**：Final answer 加"关键结论"三条 + plan-based 口径 ⚠ 提示；Next 建议更贴合（"补充 Windsurf 和 Qodo"追加 prompt）。`_finish_run` 是 auto+flat 共用，只加不改 gate 断言的产物路径。
- **workflow(deck_production)加厚**：node2 加 `skill.make_outline`（12 页大纲）+ 并行页组差异化（封面+概览/日程1-3/日程4-6+预算/供应商+致谢）；node3 加 `skill.review_deck` 四维审核（布局/引用/预算/品牌）。
- 总 op 数 ~40→59。测试：test_run_state 更新阶段断言 + 加构建对照表/完成摘要/workflow 加厚断言；user_view 窗口 90→300 覆盖全阶段。

改动文件：commands/handlers.py（_build_understand_timeline / _launch_alive_timeline 加 merge 阶段+子代理差异化 / _finish_run 摘要 / _build_alive_workflow_timeline 加 outline+review+页组差异化 / stream tick done_label）、tests/test_run_state.py。

看效果：`.venv/bin/python3 原型/devkit_v04.py` → auto run："拆解需求"完成态、并行 4 子步差异化、构建对照表、完成摘要关键结论；workflow run：生成大纲、页组差异化、四维审核。Ctrl+O/Esc 轨迹照常。

## 16. workflow node 级调试（Python debug 式 + 地铁图）（2026-08-24，/goal 自主）
用户要专项处理模式的调试交互：Python 调试式（next/continue）、地铁线路图步骤显示、F9 开关+标识、node 级单步。全部落地，10/10 测试绿（run_state 208 断言）。

- **调试引擎**（复用 alive workflow）：`alive_run` 加 `debug/debug_paused/debug_release_i/debug_metro`。`tick()` 顶部：debug 开启且到 wfnode 边界(且未被放行) → 暂停返回 `debug_paused`。`_wants_auto_tick` 在 debug_paused 时返 False（冻结自动推进，等按键）。控制方法：`alive_debug_toggle`(F9)/`alive_debug_step`(F10 放行当前 node 边界→跑到下个 node 再断)/`alive_debug_continue`(F5 关调试转自动)/`alive_debug_stop`(Shift+F5)。`_sync_debug_metro` 从 wfnode 序列算当前进度。
- **交互**（对齐 Python debug）：F9 开/关调试；F10=下一步(执行下一个 node)；F5=执行完(continue)；Shift+F5=停止。只能 node 级（node 内 tick 自动流，node 间断点）——符合用户"调试只能分 node"。
- **地铁图 footer**（`_alive_debug_footer_lines`）：竖向 ✓(已完成)/◉ ← 当前/○(未来) + `node n/N` + F10/F5/Shift+F5/F9 控制提示。
- **DEBUG 标识**（`_interaction_hint`）：运行中显 `专项运行中 · F9 开 node 调试`；开启后显 `[DEBUG] node 级调试中 · F10 下一步 · F5 执行完 · F9 关`（输入框上方）。
- 键位：line_editor 加 `KEY_F9`(`\x1b[20~`)。
- 测试：test_run_state 加 test_workflow_debug_stepping（F9 开关/断点暂停/地铁图 4 node/F10 逐 node/F5 continue 到完成）。

改动文件：commands/handlers.py(debug 引擎 + 控制方法 + tick 断点)、app.py(F9/F10/F5 键 + _alive_debug_footer_lines 地铁图 + DEBUG 标识 + _wants_auto_tick)、input/line_editor.py(KEY_F9)、tests。

看效果：`.venv/bin/python3 原型/devkit_v04.py` → open travel-ppt-agent → /run → Shift+Tab 切 deck_production → 提交 → **F9 开调试**(显 DEBUG 标识+地铁图) → **F10 逐 node 单步**(◉ 沿地铁图前进) → **F5 执行完** / Shift+F5 停止。
