# Run 瀑布流内容设计 PRD：运行态 · 双模式 · 并行子代理 · 两套 demo

> 状态：当前方案（PRD，待实现）。补充 15 号 PRD 的"内容层"——15 号定义分几层/命令何时可用，本文定义瀑布流里"流动什么、怎么流动"。
> 参考：~/Downloads/session.jsonl（turn/step、assistant/chunk 流式生命周期 block-start→text-delta→tool-call-delta→usage→finish、tool/call↔tool/result、subagent / agent/inbox/spliced 并行）。demo log 用中性占位路径，不写死用户名。

## 1. 核心理念：瀑布流是"活的"
当前问题：结果一次性平铺吐出，没有过程感。
目标：像 Claude Code 逐状态流式推进（先思考→执行→边执行边出字→交互暂停→终态）。原型无真实模型，用自动定时 tick 模拟推进（也支持按键单步）。

## 2. 运行态状态机（OP.run_state）
queued ○(静态灰) / thinking ✻(呼吸3帧✻✳✱) / streaming ▸(闪烁) / waiting ⏸(静态黄) / done ✓ / error ✗ / warn ⚠。
流转：queued→thinking→streaming→(waiting)→done/error/warn。thinking/streaming 携 partial_text(已流出前缀)+full_text(完整目标)，每 tick 追加若干字符。动画帧由渲染循环按 tick 轮换。

## 3. 用户模式（Claude Code 风格，运行中默认）
极简、关键动作+答案，隐藏内部细节(prompt层/hooks/tdc/低层tool payload 全归 developer)。行首 ⏺(动作圆点)或运行态符号。
auto 全流程示例：
  ✻ 思考中… 拆解需求：竞品定价/定位/差异，输出 Markdown+CSV
  ⏺ 检索知识库 industry-overview  ⎿ 6 条命中
  ⏺ 并行调研 3 家竞品          ▸ 2/3
     ⎿ Cursor      ✓ 定价页已抓取($20/mo)
     ⎿ Copilot     ▸ 抓取 github.com/features/copilot…
     ⎿ Claude Code ✻ 思考中…
  ⏸ 需要联网访问 cursor.com  › 允许一次  本会话允许  拒绝
  ⏺ 汇总写产物  ⎿ reports/…md  ⎿ data/pricing.csv  ⎿ evidence/sources.jsonl
  ✓ 完成 · 3 产物 · 18.4s
要点：思考态先流式吐一句摘要(逐字符)；并行块折叠成汇总行(▸2/3实时)+N子行各自流动；审批就地暂停(面板在下方交互区,处理后消失)；产物相对路径 ⎿；报错/警告永远可见。
workflow 用户模式：node 地铁进度，当前 node ◉ 展开实时子行(如"并行渲染12页 ▸7/12")，未来 node ○ 折叠。node 为第一层级(对齐15号N11)。

## 4. 开发者模式（ESC全屏 / F12看板）
保留全部 developer 细节(15号N8+O系列)：每个用户动作展开为完整子树 prompt_rendered(各层)→skill_call→tool.*(payload/result/timing)→hook.*→tdc_decision→final_response。并行子代理=各自独立完整子树可单独展开折叠。运行态可见(某子代理此刻卡在哪个tool streaming)。F12看板 timeline 泳道并行子代理色块时间重叠，体现同时在跑。

## 5. 并行子代理模型（两种模式都有）
参考 session.jsonl subagent/agent-inbox-spliced。数据模型：父 op kind=parallel(lane_total/lane_done) + N 条 kind=subagent(各自parent_id指父,独立run_state/partial_text)。开发者模式下每个 subagent 再挂自己的 tool/final_response 子树。
推进：每 tick 各 subagent 独立推进(互不阻塞)→真并行；父 op ▸done/total 实时更新；全部到终态→父done汇总产物。用户模式=父行+N子行(折叠内部)；开发者模式=每 subagent 展开完整子树；timeline=Model/Tools 泳道画时间重叠色块。

## 6. 自动 tick 推进机制
起 run 后主循环用非阻塞定时(select超时/readkey timeout)每~120ms 触发 tick()，推进所有非终态 op。tick()：对 thinking/streaming op 追加若干字符到 partial_text；流完→转下一态；到交互点→waiting 暂停 tick(等用户)。Ctrl+C 打断(复用现有中断)。兼容按键单步：设置 stream_mode=auto|step，step 每按推进键走一步(演示/截图)。headless 测试直接调 tick() N 次确定性推进。动画帧渲染时按 animation_frame 轮换,不依赖 tick。

## 7. auto demo 运行 log 脚本
阶段：1 需求收集(已有,提交落结果块) 2 思考(thinking 流式"拆解需求…") 3 检索知识库(streaming→done 6命中) 4 并行竞品调研 parallel(3)：Cursor先done/Copilot中途streaming/ClaudeCode最后,其中一个触发 5 审批(waiting 真实暂停等联网批准,复用O系列pause/resume) 6 汇总写产物(streaming→3产物) 7 完成(done摘要)。开发者层同步挂 prompt_rendered/skill_call/tool payload/tdc(tier=developer)。

## 8. workflow demo 运行 log 脚本
4 固定 node,每 node 内 进入→thinking→tool(可含并行)→产出：
1 prepare_trip_context: thinking→tool.file_reader/tool.web_search→final
2 create_deck_proposal: thinking→skill_call→并行渲染大纲页 parallel→审批确认→final
3 build_and_review_deck: thinking→tool.render_deck(含1次失败重试)→tool.link_checker(降级warn)→final
4 deliver_deck: thinking→审批发布→final
调试模式(15号N11/M7)：node 间 F10 单步暂停；node 内 tick 自动流。

## 9. 数据模型改动
models.OP 新增：run_state(默认done,兼容旧op直接终态)、partial_text/full_text、lane_total/lane_done(并行父)。kind 扩展 parallel/subagent。waterfall.render_op 按 run_state 选符号+动画帧+渲染 partial_text。stream/is_visible 并行子代理 tier 归属沿用15号N8。app 主循环加 tick() 定时推进+stream_mode 设置。

## 10. 实现分期
P1(先做,本轮)：运行态状态机+tick推进+auto用户模式全流程(含并行竞品调研+审批暂停),先出效果。
P2：开发者模式并行子代理子树展开+F12看板timeline重叠。
P3：workflow demo 的 node 内运行态+并行渲染。
每期跟 headless 测试(tick() 确定性推进断言)。

## 11. 实现索引（预留）
models.py: OP.run_state/partial_text/full_text/lane_total/kind∈{parallel,subagent}
ui/waterfall.py: 运行态符号+动画帧+partial_text 渲染
commands/handlers.py: _run_ppt_demo 改带 run_state 脚本序列+tick()推进器+并行块构造器
app.py: 主循环非阻塞 tick+stream_mode(auto/step)
测试: tick() N 次后断言瀑布流可见内容(用户vs开发者)
