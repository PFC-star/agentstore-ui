# DevKit 交互设计细节增强 - 进度

## 已完成（2026-06-01）

### §13 Waterfall 详情增强 ✓

**§13.1 OP 流**：
- 补充 8 种核心 OP 的完整展开结构（折叠态 + 展开态）
- `prompt_rendered`：layers 展开（system/user/knowledge/skill_context/tool_context）+ cache_hit
- `knowledge_retrieval`：query + index + hits 列表（doc_id/score/snippet）+ filtered
- `skill_call`：inputs + sub_ops（嵌套 tool_call）+ outputs + duration + trace_ref
- `tool_call`：request（endpoint/method/params/auth）+ response + side_effects + duration
- `mcp_call`：server + capability + control + decision + request + auth_event + suggested_fix
- `permission_decision`：policy_ref + rule_matched + payload_summary + user_choice + scope + history
- `tdc_decision`：constraint_type + rule_ref + check_result + checks 列表
- `file_write`：path + size + mode + diff_summary + preview（前 5 行）
- `user_interaction`：prompt + options + timeout + default + context

**§13.2 Plan 审阅块**：
- 补充 plan.yaml 完整格式（steps 数组 + id/type/target/params 结构）
- 编辑后的实时反馈（file_changed → validate → Stream 刷新）
- 校验失败示例（依赖检查、引用检查）
- `/plan reset` 恢复机制

**§13.4 等待用户输入**：
- 带超时的输入（timeout 倒计时 + default 自动选择）
- 带默认值的输入（直接回车使用 default）
- 输入校验失败（格式检查 + 重新提示）
- 多行输入（`e` 打开 $EDITOR）
- 中断等待（Esc / Ctrl+C / /skip）

**§13.5 错误定位**：
- 错误 OP 折叠态（fix_hint 一行显示）
- 错误 OP 展开态（error + context + related_ops + fix_hint + trace_ref）
- 警告 OP 展开态（warning + partial_result + impact + fix_hint）
- 相关 OP 高亮（青色边框标记因果链）
- 错误链（多个错误的 caused by 关系）

**§13.6 中断/完成**：
- 中断流程（partial writes 检测 + 4 选项 picker）
- partial writes diff 预览（complete/incomplete 标记 + 前几行预览）
- 恢复点选择（resume from event_N + retry/skip 选项）
- 完成时详情（artifacts 列表 + session state + suggested）
- 失败完成（errors 列表 + suggested）
- Statusbar 闪烁（成功绿 1s / 失败红 2s）

### §5 命令补全 UI 增强 ✓

**§5.1 触发与下拉**：
- 布局精确定义（宽度 min(60, 终端-10) / 高度 max 8 行滚动）
- 模糊匹配算法（fuzzy score 排序：连续匹配 100 > 首字母 95 > 单词内 60 > 分散 55）
- 上下文不可用命令（灰 + 删除线 + 原因标注）
- 参数提示（空格触发 + 实时过滤 + Examples 段）
- `@` 文件补全（cwd + 最近编辑 + 路径解析规则）
- `!` bash 历史补全（来源 + 过滤 + 去重）
- 键位（↑↓/jk + Enter/Tab + Esc + Ctrl+N/P）

**§5.2 不存在的命令**：
- 实时提示（Levenshtein ≤ 2 给建议）
- 无建议时（Levenshtein > 2 提示 `?` 列出全部）

**§5.3 高亮规则**：
- 6 种状态的精确色彩（hex + ANSI fallback）
- 参数名/参数值的独立色彩

### §2 状态条与 Topbar 增强 ✓

**Topbar 字段动态更新规则**：
- 9 个字段的更新频率（静态/延迟/实时）
- 触发条件与色彩规则表

**ctx% 色彩阈值**：
- 4 档精确定义（≤50% 绿 / 50-75% 黄 / 75-90% 橙 / >90% 红）

**Statusbar 模式切换动画**：
- 3 帧渐变模拟（0ms / 50ms / 100ms）

**Statusbar 闪烁提示**：
- 4 种临时状态（Run OK/FAILED + Test OK + Submit OK）
- 持续时长（成功 1s / 失败 2s / submit 1.5s）

## 待完成

### §23 旅程细节增强（优先级：高）

**J1 需补充**：
- [ ] 步骤 1：onboarding banner 完整 ASCII 布局
- [ ] 步骤 2：OAuth 浏览器跳转 + 等待动画
- [ ] 步骤 3：`/new` 向导完整表单交互（Tab 切换 + 路径补全）
- [ ] 步骤 7：`/run` Waterfall 实时输出（用新增的 OP 展开格式）
- [ ] 步骤 8：artifact 预览完整 UI（Markdown 渲染 + 快捷键）
- [ ] 步骤 10：测试失败完整诊断（trace 片段 + diff + 建议）
- [ ] 步骤 14：approval 拦截完整交互（payload 展开 + policy 引用）

**J2 需补充**：
- [ ] 步骤 1：`/review` 反馈结构化输出（severity 色彩 + file 跳转）
- [ ] 步骤 4：`/ide` 连接发现过程（扫描 + 握手 + feature negotiation）
- [ ] 步骤 7：`/rewind` 完整历史列表（时间戳 + diff 预览 + 依赖检查）
- [ ] 步骤 8：`/resume` session 恢复详情（ctx 重建 + workspace 校验）

### 其他章节细节（优先级：中）

- [ ] §21 错误模板：三段式精确格式（缩进/符号/换行）
- [ ] §3.4 / 附录 B：NORMAL 模式键位冲突处理 + cheat-sheet 布局
- [ ] §4 启动方式：banner 完整 ASCII 布局
- [ ] §8 项目入口：`/new` `/open` `/delete` 的完整交互流程

## 文档质量评估

| 维度 | 当前状态 | 目标 |
|---|---|---|
| Waterfall 可观测性 | ✓ 完整 | 可直接指导前端实现 |
| 命令补全 UI | ✓ 完整 | 可直接指导前端实现 |
| 状态条动态规则 | ✓ 完整 | 可直接指导前端实现 |
| 旅程端到端验证 | 部分（缺细节） | 需补充真实输出 |
| 错误处理细节 | ✓ 完整 | 可直接指导前端实现 |

## 下一步建议

优先补充 §23 旅程细节，因为：
1. 旅程是端到端验证的唯一途径
2. 旅程中的真实输出可以暴露其他章节的遗漏
3. 旅程是产品演示的直接素材
