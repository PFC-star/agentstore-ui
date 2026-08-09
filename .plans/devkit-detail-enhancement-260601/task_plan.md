# DevKit 交互设计细节增强计划

## 目标
增强 `devkit产品交互设计.md` 的细节完整度，使其达到可直接指导前端实现的精度。

## 范围

### 1. 命令行交互细节（§5 命令补全 UI）
- [ ] 补全下拉的精确布局（宽度、最大高度、滚动）
- [ ] 模糊匹配算法说明（fuzzy score 排序）
- [ ] 参数提示的触发时机与格式
- [ ] `@` 文件补全的路径解析规则
- [ ] `!` bash 历史补全的来源与格式
- [ ] 不可用命令的视觉处理（灰色 + 删除线 + 原因标注位置）

### 2. 旅程细节增强（§23）
**J1 需补充**：
- [ ] 步骤 1：onboarding banner 的完整 ASCII 布局（当前仅文字）
- [ ] 步骤 2：浏览器 OAuth 页面跳转提示（终端显示 URL + 等待动画）
- [ ] 步骤 3：`/new` 向导的完整表单交互（Tab 切换字段、路径自动补全）
- [ ] 步骤 7：`/run` 的 Waterfall 实时输出（当前仅 summary，需展开 section 详情）
- [ ] 步骤 8：artifact 预览的完整 UI（Markdown 渲染 + 快捷键提示）
- [ ] 步骤 10：测试失败的完整诊断输出（trace 片段、diff、建议）
- [ ] 步骤 14：approval 拦截的完整交互（payload 展开、policy 引用、历史决策）

**J2 需补充**：
- [ ] 步骤 1：`/review` 反馈的完整结构化输出（severity 色彩、file 跳转链接、hint 折叠）
- [ ] 步骤 4：`/ide` 连接的发现过程（扫描端口、握手协议、feature negotiation）
- [ ] 步骤 7：`/rewind` 的完整历史列表（时间戳、文件 diff 预览、依赖检查）
- [ ] 步骤 8：`/resume` 的 session 恢复详情（ctx 重建、workspace 校验、中断点定位）

### 3. Waterfall 详情（§13）
- [ ] §13.1 OP 流：每种 OP 的完整 section 结构（当前仅 summary）
  - `prompt_rendered`：layers 展开（system / user / knowledge / skill context）
  - `knowledge_retrieval`：hits 列表（doc_id / score / snippet）
  - `skill_call`：inputs / outputs / sub-ops / duration
  - `tool_call`：request / response / side_effects / trace_ref
  - `mcp_call`：capability / control / decision / auth_event
  - `permission_decision`：policy_ref / rule_matched / user_choice / scope
  - `tdc_decision`：constraint_type / check_result / violation_detail
  - `file_write`：path / size / mode / diff_summary
- [ ] §13.2 Plan 审阅块：editable 档的编辑 UI（YAML 语法高亮、step 拖拽、inline add/del）
- [ ] §13.3 多轮 prompt：turn 之间的分隔符、ctx 累积提示、历史折叠
- [ ] §13.4 等待用户输入：超时提示、默认值、输入校验
- [ ] §13.5 错误定位：错误 OP 的 fix_hint 格式、相关 OP 高亮、跳转链接
- [ ] §13.6 中断/完成：partial writes 的 diff 预览、恢复点选择、trace 导出格式

### 4. 状态条与 Topbar（§2）
- [ ] Topbar 字段的动态更新规则（哪些实时、哪些延迟）
- [ ] Statusbar 的模式切换动画（颜色渐变、闪烁时长）
- [ ] ctx% 的色彩阈值（<50% 绿、50-75% 黄、>75% 红）
- [ ] cost 的累积规则（session 级 / run 级 / 实时）
- [ ] plan_control 档位的 Topbar 标记位置与色彩

### 5. 错误模板细化（§21）
- [ ] 三段式的精确格式（缩进、符号、换行）
- [ ] Suggested 的排序规则（最可能 → 次选 → 兜底）
- [ ] 错误码的命名规范（UPPER_SNAKE_CASE）
- [ ] trace_id 的显示与跳转

### 6. 键位与快捷键（§3.4 / 附录 B）
- [ ] NORMAL 模式键位的冲突处理（与终端默认绑定）
- [ ] 快捷键的 cheat-sheet 布局（分组、对齐、色彩）
- [ ] `?` 触发的帮助面板完整 UI

## 实施顺序
1. 先补 §13 Waterfall（核心可观测性）
2. 再补 §23 旅程（端到端验证）
3. 最后补 §5 命令补全 + §2 状态条（交互细节）

## 输出要求
- 所有 ASCII 布局用等宽字体对齐
- 所有色彩用 hex 值 + 终端 256 色 fallback
- 所有交互用"用户输入 → 屏幕显示 → 下一步"三段式描述
- 所有数据结构用 YAML/JSON 示例
