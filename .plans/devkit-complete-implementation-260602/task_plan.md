# DevKit v0.4 完整实现计划

## 项目信息
- **目标**: 修复 devkit_v04.py，使其完全符合 devkit产品交互设计.md v0.4 规范
- **规范文档**: `/Users/amstroy/Downloads/AgentStore/项目管理/devkit产品交互设计.md`
- **代码文件**: `/Users/amstroy/Downloads/AgentStore/原型/devkit_v04.py`
- **创建时间**: 2026-06-02
- **状态**: 计划中

## 核心问题总结

用户反馈的三大问题：
1. **瀑布流显示严重错误** - "完全不是文档所描述的那样"
2. **@ 指令系统不可用** - @file, !bash, #memo 都不能用
3. **其他功能点大量缺失** - 命令补全、模式系统、plan_control 等

## 执行阶段

### 阶段 0：全面诊断（预计 1-2 小时）
**目标**: 建立完整的"设计 vs 实现"检查清单

**任务**:
- [ ] 0.1 完整读取 devkit_v04.py（3541 行，目前仅读了部分）
- [ ] 0.2 建立功能点检查清单（设计文档 vs 代码实现）
- [ ] 0.3 识别所有缺失/错误的功能点
- [ ] 0.4 按优先级（P0/P1/P2/P3）分类
- [ ] 0.5 输出到 findings.md

**验收标准**:
- findings.md 包含至少 50 个功能检查点
- 每个检查点标注：✓实现 / ✗缺失 / ⚠错误
- P0/P1 问题清晰列出

---

### 阶段 1：Waterfall 树状结构修复（P0 - 最严重）
**目标**: 修复瀑布流展开/折叠逻辑，使其完全符合 §13.1 规范

**核心规范参考**:
- 13 种固定 OP 类型（session_start, prompt_rendered, knowledge_retrieval, skill_call, tool_call, mcp_call, auth_event, user_interaction, permission_decision, tdc_decision, file_write, workspace_snapshot, run_end）
- 折叠态：一行摘要 + 时间戳 + 状态符号 + 耗时
- 展开态：section 结构（├─ │ └─ 树状符号）

**子任务**:
- [ ] 1.1 分析当前 Waterfall 渲染函数（_render_waterfall_op 等）
- [ ] 1.2 实现树状缩进系统（├─ │ └─ 符号）
- [ ] 1.3 实现 prompt_rendered 展开格式（layers / total_tokens / cache_hit / render_time）
- [ ] 1.4 实现 knowledge_retrieval 展开格式（query / index / hits / filtered / retrieval_time）
- [ ] 1.5 实现 skill_call 展开格式（inputs / sub_ops / outputs / duration / trace_ref）
- [ ] 1.6 实现 tool_call 展开格式（request / response / side_effects / duration / trace_ref）
- [ ] 1.7 实现 mcp_call 展开格式（server / capability / control / decision / request / auth_event / suggested_fix / trace_ref）
- [ ] 1.8 实现 permission_decision 展开格式
- [ ] 1.9 实现 tdc_decision 展开格式
- [ ] 1.10 实现 file_write 展开格式（path / size / mode / diff_summary / preview / write_time / trace_ref）
- [ ] 1.11 实现 user_interaction 展开格式（prompt / options / timeout / default / context）
- [ ] 1.12 实现折叠/展开键位（Enter/o 展开, c/Esc 折叠, zo/zc/za）
- [ ] 1.13 测试所有 OP 类型的展开效果

**测试用例**:
```python
# 测试 skill_call 展开
test_skill_call_waterfall_expansion()
# 期望输出：
# [09:42:02.450] ▾ skill_call         research_planner      1.8s
#   ├─ inputs
#   │  ├─ industry        "AI 编程助手"
#   │  └─ keywords        ["Cursor", "Copilot", "Claude Code"]
#   ├─ sub_ops (6)
#   │  ├─ [09:42:02.520] ▸ tool.web_search    q="Cursor AI"      1.2s
#   │  └─ ...
#   ├─ outputs
#   └─ duration           1.8s
```

**验收标准**:
- 所有 13 种 OP 类型按文档格式渲染
- 树状符号正确对齐
- 嵌套层级正确显示
- 键位响应正确（Enter/o/c/Esc/zo/zc/za）

---

### 阶段 2：前缀符号系统修复（P0）
**目标**: 实现 @ ! # 前缀指令系统

**核心规范参考**:
- §3.3 INSERT 模式前缀符号
- / : slash 命令
- @ : 文件路径引用
- ! : 一次性 bash
- # : session memo

**子任务**:
- [ ] 2.1 分析当前输入解析逻辑（handle_input 函数）
- [ ] 2.2 实现 @ 前缀检测和文件路径解析
- [ ] 2.3 实现 @file 补全下拉 UI（§5.3）
  - 显示文件大小
  - 显示路径来源（cwd/项目根/home）
  - 最近编辑优先
  - 路径解析规则：相对/绝对/~
- [ ] 2.4 实现 ! 前缀检测和 bash 命令执行
- [ ] 2.5 实现 !bash 历史补全（从 ~/.bash_history 或 ~/.zsh_history）
- [ ] 2.6 实现 # 前缀检测和 memo 追加
- [ ] 2.7 测试所有前缀符号

**测试用例**:
```python
# 测试 @file 补全
test_at_file_completion()
# 输入: /run @work
# 期望: 显示补全下拉，包含 workspace/ 下所有文件

# 测试 !bash
test_bash_execution()
# 输入: ! git status
# 期望: 执行命令并显示输出

# 测试 #memo
test_session_memo()
# 输入: # 这次重点是修复测试覆盖率
# 期望: 追加到 session memo
```

**验收标准**:
- @file 能正确补全并插入到 prompt
- !bash 能执行命令并显示结果
- #memo 能追加到 session 备注
- 补全下拉 UI 符合 §5.3 规范

---

### 阶段 3：命令补全 UI 实现（P1）
**目标**: 实现 fzf 风格命令补全下拉

**核心规范参考**:
- §5.1 触发与下拉
- §5.2 不存在的命令（Levenshtein 距离纠错）
- §5.3 高亮规则

**子任务**:
- [ ] 3.1 实现补全下拉 UI 组件（宽度 min(60, 终端宽-10)，高度 max 8 行）
- [ ] 3.2 实现模糊匹配算法（fuzzy score 排序）
  - 连续字符匹配 score=100
  - 单词首字母匹配 score=95
  - 字符在单词内 score=60
  - 字符分散 score=55
- [ ] 3.3 实现上下文不可用命令标记（灰色 + 删除线 + 原因）
- [ ] 3.4 实现参数提示块（OPTIONS 段）
- [ ] 3.5 实现 Levenshtein 距离计算（拼写纠错，距离 ≤ 2）
- [ ] 3.6 实现高亮规则（§5.3）
  - 有效命令：绿 #34d399
  - 上下文不可用：黄 #fbbf24 + 删除线
  - 不存在：红 #f87171
  - 参数名：青 #22d3ee
  - 参数值：灰 #94a3b8
- [ ] 3.7 实现键位（↑↓ / jk / Enter / Tab / Esc / Ctrl+N / Ctrl+P）
- [ ] 3.8 测试所有命令补全场景

**验收标准**:
- 输入 / 立即弹出下拉
- 模糊匹配正确排序
- Levenshtein 纠错正确提示
- 不可用命令正确标记

---

### 阶段 4：模式系统实现（P1）
**目标**: 实现 INSERT / NORMAL 双模式系统

**核心规范参考**:
- §3.1 双模式表
- §3.4 NORMAL 模式键位

**子任务**:
- [ ] 4.1 实现模式状态管理（INSERT / NORMAL）
- [ ] 4.2 实现 Statusbar 模式显示（-- INSERT -- / -- NORMAL --）
- [ ] 4.3 实现模式切换动画（§2.1 渐变效果，3 帧离散色阶）
- [ ] 4.4 实现 INSERT → NORMAL（Esc）
- [ ] 4.5 实现 NORMAL → INSERT（i / a）
- [ ] 4.6 实现 NORMAL 模式键位
  - jk 上下移动
  - gg/G 顶部/底部
  - Ctrl+D/U 半屏
  - Enter/o 展开
  - c/Esc 折叠
  - zo/zc/za 展开折叠控制
  - E 跳错误
  - W 跳警告
  - T 打开 trace
  - Tab/Shift+Tab section 切换
  - /pattern 搜索
  - n/N 下/上一个匹配
  - ? 显示键位 cheat-sheet
- [ ] 4.7 实现 ex 命令（:write :diff :q :open-trace）
- [ ] 4.8 测试模式切换和所有键位

**验收标准**:
- 模式切换正确反映到 Statusbar
- 所有 NORMAL 键位正确响应
- 模式切换动画流畅

---

### 阶段 5：plan_control 三档系统（P1）
**目标**: 实现执行计划控制系统

**核心规范参考**:
- §3.2 plan_control 三档
- §13.2 Plan 审阅块

**子任务**:
- [ ] 5.1 实现 plan_control 状态管理（none / locked / editable）
- [ ] 5.2 实现 Topbar plan_control 显示（plan:none / plan:locked / plan:editable）
- [ ] 5.3 实现 /plan 命令（none / locked / editable）
- [ ] 5.4 实现 /run --plan <档位> 临时切档
- [ ] 5.5 实现 locked 档 plan 块渲染（只读展示）
- [ ] 5.6 实现 editable 档 plan 块渲染（可编辑提示）
- [ ] 5.7 实现 plan 文件编辑（.trismind/runs/<run_id>/plan.yaml）
- [ ] 5.8 实现 /approve 批准执行
- [ ] 5.9 实现 /plan edit / add / del / move / reset 命令
- [ ] 5.10 实现 plan 校验（步骤依赖检查）
- [ ] 5.11 测试所有 plan_control 档位

**验收标准**:
- 三档切换正确
- plan 块格式符合 §13.2
- editable 档可编辑并校验
- /approve 正确触发执行

---

### 阶段 6：Topbar 动态字段（P2）
**目标**: 实现 Topbar 所有动态字段

**核心规范参考**:
- §2.1 Topbar 字段动态更新规则

**子任务**:
- [ ] 6.1 实现项目名显示
- [ ] 6.2 实现 session 显示
- [ ] 6.3 实现 workspace 显示（包括 mode 标注）
- [ ] 6.4 实现在线状态显示（Online 绿 / Offline 红）
- [ ] 6.5 实现账号显示
- [ ] 6.6 实现 IDE 连接状态（VSCode ✓ 青 / not connected 灰）
- [ ] 6.7 实现 ctx% 显示和色彩阈值
  - ctx ≤ 50%：绿 #34d399
  - 50% < ctx ≤ 75%：黄 #fbbf24
  - 75% < ctx ≤ 90%：橙 #fb923c
  - ctx > 90%：红 #f87171
- [ ] 6.8 实现 cost 显示（session 级累计）
- [ ] 6.9 实现 plan_control 档位显示
- [ ] 6.10 测试所有字段更新

**验收标准**:
- 所有字段正确显示
- 色彩阈值正确应用
- 字段更新及时

---

### 阶段 7：Statusbar 状态和动画（P2）
**目标**: 实现 Statusbar 所有状态显示

**核心规范参考**:
- §2.1 Statusbar 闪烁提示

**子任务**:
- [ ] 7.1 实现 Statusbar 基本显示（模式 + 项目信息）
- [ ] 7.2 实现 Run 完成闪烁（成功：绿底 1s，失败：红底 2s）
- [ ] 7.3 实现 Test 完成闪烁（绿底 1s）
- [ ] 7.4 实现 Submit 完成闪烁（青底 1.5s）
- [ ] 7.5 测试所有闪烁效果

**验收标准**:
- 闪烁时间正确
- 色彩正确
- 闪烁后恢复到原状态

---

### 阶段 8：多轮 prompt 系统（P2）
**目标**: 实现 Run 期间多轮对话

**核心规范参考**:
- §13.3 多轮 prompt

**子任务**:
- [ ] 8.1 实现 session running 状态管理
- [ ] 8.2 实现 run_end 等待提示（waiting for next prompt...）
- [ ] 8.3 实现 turn N 标记
- [ ] 8.4 实现纯文本输入作为追加 prompt（Run 进行中）
- [ ] 8.5 实现 /run --end 显式结束
- [ ] 8.6 实现 Esc Esc 倒回上一轮
- [ ] 8.7 测试多轮对话场景

**验收标准**:
- Run 进行中可追加 prompt
- turn N 标记正确显示
- /run --end 正确结束

---

### 阶段 9：错误定位和处理（P2）
**目标**: 实现错误跳转和详细诊断

**核心规范参考**:
- §13.5 错误定位

**子任务**:
- [ ] 9.1 实现 E 键跳到下一个 ✗ OP
- [ ] 9.2 实现 W 键跳到下一个 ⚠ OP
- [ ] 9.3 实现 Shift+E 跳到上一个 ✗ OP
- [ ] 9.4 实现错误折叠态（显示 fix_hint）
- [ ] 9.5 实现错误展开态（完整诊断 + 相关 OP 高亮）
- [ ] 9.6 实现警告 OP 格式
- [ ] 9.7 实现错误链显示（因果关系）
- [ ] 9.8 实现相关 OP 高亮（青色边框）
- [ ] 9.9 测试错误跳转和显示

**验收标准**:
- E/W 键正确跳转
- 错误诊断信息完整
- fix_hint 正确显示

---

### 阶段 10：中断和恢复（P2）
**目标**: 实现中断流程和 session 恢复

**核心规范参考**:
- §13.6 中断 / 完成
- §19 中断与恢复

**子任务**:
- [ ] 10.1 实现 Ctrl+C 中断流程
- [ ] 10.2 实现中断后选项（Keep / Revert / Open diff / Continue）
- [ ] 10.3 实现部分写入显示
- [ ] 10.4 实现 /resume 命令
- [ ] 10.5 实现 resume 选项（Retry / Skip / Cancel）
- [ ] 10.6 实现完成信号（Bell + OSC 9 + Dock 徽章 + Statusbar 闪烁）
- [ ] 10.7 测试中断和恢复流程

**验收标准**:
- Ctrl+C 正确中断
- 中断选项正确显示
- /resume 正确恢复

---

### 阶段 11：其他关键命令（P3）
**目标**: 实现其他重要命令

**子任务**:
- [ ] 11.1 实现 /new 命令（项目创建向导）
- [ ] 11.2 实现 /open 命令（项目选择器）
- [ ] 11.3 实现 /doctor 命令（环境诊断）
- [ ] 11.4 实现 /edit 命令（打开文件）
- [ ] 11.5 实现 /test 命令（测试运行）
- [ ] 11.6 实现 /diff 命令（文件 diff）
- [ ] 11.7 实现 /submit 命令（提交向导）
- [ ] 11.8 实现 /review 命令（审核状态）
- [ ] 11.9 实现 /mcp 命令族（add / auth / list / status）
- [ ] 11.10 实现 /skill / /tool / /prompt 命令族
- [ ] 11.11 实现 /search 命令
- [ ] 11.12 实现 /artifacts 命令
- [ ] 11.13 测试所有命令

**验收标准**:
- 所有命令正确执行
- 输出格式符合规范
- 错误处理正确

---

### 阶段 12：全面测试（P0）
**目标**: 端到端测试所有功能

**测试场景**:
- [ ] 12.1 J1 完整开发旅程（§23.2）
  - 安装、登录、/new、/edit、/skill new、/tool new、/prompt new
  - /doctor、/env set、/run、/test new、/mcp add、/mcp auth
  - /diff、/submit、/review
- [ ] 12.2 J2 审核反馈与迭代（§23.3）
  - /review 反馈、/edit 修复、离线模式、/ide 连接
  - /test --failed、/rewind 回滚、/resume 恢复
  - /submit --bump patch、/review --watch
- [ ] 12.3 Waterfall 展开所有 OP 类型
- [ ] 12.4 前缀符号系统（@ ! #）
- [ ] 12.5 命令补全（模糊匹配、纠错）
- [ ] 12.6 模式切换（INSERT / NORMAL）
- [ ] 12.7 plan_control 三档
- [ ] 12.8 错误定位（E / W 键）
- [ ] 12.9 中断和恢复
- [ ] 12.10 边界情况测试

**验收标准**:
- 所有测试场景通过
- 无严重 bug
- 性能可接受

---

## 优先级定义

- **P0**: 核心功能，用户明确指出的严重问题，必须修复
- **P1**: 重要功能，影响主流程，需要修复
- **P2**: 次要功能，不影响核心流程，可选修复
- **P3**: 辅助功能，锦上添花，时间允许再做

## 时间估算

| 阶段 | 预计时间 | 优先级 |
|-----|---------|--------|
| 0. 全面诊断 | 1-2h | P0 |
| 1. Waterfall 修复 | 4-6h | P0 |
| 2. 前缀符号系统 | 3-4h | P0 |
| 3. 命令补全 UI | 3-4h | P1 |
| 4. 模式系统 | 2-3h | P1 |
| 5. plan_control | 2-3h | P1 |
| 6. Topbar 字段 | 1-2h | P2 |
| 7. Statusbar 动画 | 1h | P2 |
| 8. 多轮 prompt | 1-2h | P2 |
| 9. 错误定位 | 1-2h | P2 |
| 10. 中断恢复 | 2-3h | P2 |
| 11. 其他命令 | 4-6h | P3 |
| 12. 全面测试 | 3-4h | P0 |
| **总计** | **28-42h** | - |

## 验证方案

### 自测清单
- [ ] 所有 13 种 OP 类型按文档格式渲染
- [ ] @ ! # 前缀符号都能正常使用
- [ ] 命令补全下拉正确显示
- [ ] INSERT / NORMAL 模式切换正确
- [ ] plan_control 三档正确工作
- [ ] Topbar 所有字段正确显示
- [ ] Statusbar 状态和动画正确
- [ ] 错误跳转和定位正确
- [ ] 中断和恢复流程正确

### 用户验证步骤

**步骤 1: 验证 Waterfall 展开**
```bash
# 运行原型
python devkit_v04.py

# 触发一个 run（如果有 mock 数据）
# 或者查看已有的 waterfall 示例

# 验证点：
# 1. 每个 OP 折叠态显示正确（时间戳 + 状态符号 + 摘要 + 耗时）
# 2. 按 Enter 展开后显示树状结构（├─ │ └─）
# 3. section 嵌套正确对齐
# 4. 所有 section 字段齐全（inputs / outputs / duration / trace_ref 等）
```

**步骤 2: 验证前缀符号**
```bash
# 在 INSERT 模式输入：
@workspace/input/brief.pdf
# 验证: 显示文件补全下拉

! git status
# 验证: 执行命令并显示输出

# 这次重点是修复测试
# 验证: 追加到 session memo
```

**步骤 3: 验证命令补全**
```bash
# 在 INSERT 模式输入：
/su
# 验证: 显示补全下拉，包含 /submit、/submit --bump 等

/sumbit
# 验证: 显示拼写纠错提示 "Did you mean: /submit?"

/submit 
# 验证: 显示参数提示块（OPTIONS 段）
```

**步骤 4: 验证模式切换**
```bash
# 按 Esc 进入 NORMAL 模式
# 验证: Statusbar 显示 -- NORMAL --（蓝底）

# 按 j/k 移动光标
# 验证: 光标正确移动到不同 OP

# 按 Enter 展开 OP
# 按 c 折叠 OP
# 验证: 展开/折叠正确

# 按 E 跳到下一个错误
# 验证: 光标跳到 ✗ OP

# 按 i 回到 INSERT 模式
# 验证: Statusbar 显示 -- INSERT --（绿底）
```

**步骤 5: 验证 plan_control**
```bash
# 输入命令：
/plan locked
# 验证: Topbar 显示 plan:locked（蓝）

/run "测试 prompt"
# 验证: 显示只读 plan 块，自动执行

/plan editable
/run "测试 prompt"
# 验证: 显示可编辑 plan 块，等待 /approve
```

### 完整性检查清单

对照 devkit产品交互设计.md 逐节检查：

- [ ] §2 心智模型与界面骨架
  - [ ] 三区布局（Topbar / Stream / Statusbar / Inputbar）
  - [ ] Topbar 所有字段
  - [ ] 状态符号系统（✓✗⏸▸▾⚠⏳🔒）
- [ ] §3 模式系统
  - [ ] INSERT / NORMAL 双模式
  - [ ] plan_control 三档
  - [ ] INSERT 模式前缀符号（/ @ ! #）
  - [ ] NORMAL 模式键位
- [ ] §5 命令补全 UI
  - [ ] 触发与下拉
  - [ ] 模糊匹配
  - [ ] 不存在的命令（Levenshtein）
  - [ ] 高亮规则
- [ ] §13 Run 期 Waterfall
  - [ ] 13 种 OP 类型
  - [ ] 折叠态格式
  - [ ] 展开态格式（所有 section）
  - [ ] Plan 审阅块
  - [ ] 多轮 prompt
  - [ ] 等待用户输入
  - [ ] 错误定位
  - [ ] 中断 / 完成

## 风险和缓解

| 风险 | 概率 | 影响 | 缓解措施 |
|-----|------|------|---------|
| Waterfall 渲染逻辑复杂，改动困难 | 高 | 高 | 分步实现，每个 OP 类型单独测试 |
| 前缀符号与现有输入解析冲突 | 中 | 高 | 仔细分析现有代码，增加单元测试 |
| 命令补全下拉 UI 性能问题 | 低 | 中 | 使用增量渲染，限制下拉项数量 |
| 时间不足，无法完成所有阶段 | 中 | 中 | 优先 P0/P1，P2/P3 可后续迭代 |

## 交付物

1. **修复后的 devkit_v04.py**
2. **findings.md** - 完整的功能点检查结果
3. **progress.md** - 详细的执行日志
4. **test_results.md** - 测试结果和截图
5. **verification_guide.md** - 用户验证指南

## 后续计划

完成本次修复后，建议：
1. 建立自动化测试套件
2. 编写开发者文档
3. 建立 CI/CD 流程
4. 定期同步设计文档和代码实现
