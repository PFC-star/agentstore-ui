# DevKit v0.4 设计文档比对分析与修复计划

日期：2026-06-02  
状态：进行中

## 目标
对照 devkit产品交互设计.md v0.4 逐节比对，修复所有差距。

---

## 完整比对表

### P0（阻塞级，立即修复）

| § | 功能点 | 设计要求 | 当前状态 | 差距 |
|---|--------|----------|----------|------|
| §4.1 | 启动识别 cwd | `trismind` 时若 cwd 有 agent.yaml → 自动切换到该项目 | 未实现：cwd 里有项目文件也不识别 | cwd 检测缺失 |
| §4.3 | 无项目时 banner | 显示 `(no project)` 外还应显示**当前目录路径** | 只显示 `(no project)`，不显示 cwd | 缺少 cwd 显示 |
| §3.3 | 无项目时 /run | 无项目/session 时 /run 应报 guard 错误 | 有 guard（"No project open"）✓，但 /fork /delete 等没有 | guard 不完整 |
| §3.3 | 纯文本输入 | 无 run 时纯文本应提示"请先 /run" | 已实现 ✓ | 无 |
| §13.6 | /rewind 命令 | 回滚工作区文件变更，列出历史变更点 | **完全未实现**：/rewind 报 Unknown command | 整个功能缺失 |
| §15.4 | /update 迁移 | /update 输入时给出迁移提示并自动转发到 /submit | 报 Unknown command，无迁移提示 | 缺迁移逻辑 |
| §20.2 | /submit guard | /submit 需要登录才能提交 | **无登录也能提交**（测试显示直接成功）| need_online/need_login guard 缺失 |

### P1（重要，影响主流程）

| § | 功能点 | 设计要求 | 当前状态 | 差距 |
|---|--------|----------|----------|------|
| §2.1 | Statusbar 格式 | `-- INSERT -- project/sess · ws(mode) · ctx% · $cost` | 只有 `project · sess · ws(append)`，缺 ctx% 和 cost | 缺少 ctx/cost |
| §4.3 | 后续启动 banner | 已有项目时 banner 显示 session ctx%/artifacts/last active 等 | 只显示 `Detected project: p` 和 session/workspace | 缺 ctx%/last active/artifacts 统计 |
| §8.1 | /new 目录存在提示 | 目录非空时显示 `⚠ Directory exists and is not empty` + 四选项选择器 | 直接创建，无冲突检测 | 无目录冲突处理 |
| §12.1 | /run 默认沿用上次 | `/run` 无参时："Resuming sess_042 + ws_008... Continue? [Y/n/c]" | 无确认提示，直接执行 | 缺沿用上次确认对话 |
| §12.3 | workspace picker | `/run --new` 时出 workspace 选择器（append/write 模式） | 无 picker，直接新建 | picker 缺失 |
| §12.4 | session picker | `/run --new` 时出 session 选择器 | 无 picker | picker 缺失 |
| §13.3 | 多轮 run 状态 | run 完成后显示 `waiting for next prompt...` + turn N 标记 | 完成后 run_state=running 但无"waiting"提示行 | 等待提示格式不符 |
| §14.2 | /test --failed | 只跑上次失败的测试 | 未实现 --failed 参数 | 参数解析缺失 |
| §14.2 | /test --watch | 文件变更自动重跑 | 未实现 | 功能缺失 |
| §19.1 | Esc 语义分层 | Esc 在 run 期间=取消当前 prompt（不中断 run） | 未区分 run 期间的 Esc | 语义不完整 |
| §20 | /quit | /quit 等同 /exit | /quit 报 Unknown command（虽 help 里有）| 命令未注册 |
| §20 | /version | 显示当前版本 | 未实现 | 缺失 |

### P2（优化，影响体验）

| § | 功能点 | 设计要求 | 当前状态 | 差距 |
|---|--------|----------|----------|------|
| §3.4 | NORMAL /pattern 搜索 | NORMAL 模式下 `/pattern` 增量搜索 stream | 未实现 | 搜索功能缺失 |
| §3.4 | NORMAL n/N 跳转 | 搜索后 n/N 跳转匹配 | 未实现 | 缺失 |
| §5.1 | 参数提示块 | `/submit ` 空格后显示完整参数面板（OPTIONS段）| 部分实现，格式简单 | 面板不完整 |
| §9.1 | /init vs /new 区别 | /init 仅补齐缺失文件，不改现有 | 已实现但输出过简 | 输出格式可改进 |
| §13.1 | run_end 展开 | run_end 应有 session state/total_cost/approvals sections | 无 sections（展开无内容）| 缺 sections |
| §13.1 | session_start 展开 | 展开显示 model/temperature/session_id | sections 存在但 session_id 缺失 | 不完整 |
| §13.5 | E/W 键跳转 | NORMAL E=下一个✗, W=下一个⚠ | 已实现但跳转后无高亮提示 | 视觉反馈弱 |
| §14.3 | /test 输出格式 | 每行 `✓/✗ case_name  duration` + 汇总 + Suggested | 已实现，但用例名为硬编码 | mock 数据不真实 |
| §15.2 | /submit 向导 | 方向键选版本类型（patch/minor/major）+ e 打开 $EDITOR | 当前用 input()，无方向键选择器 | 交互方式不符 |
| §16 | /review --watch | 每 30s 轮询状态变化并响铃 | 未实现 --watch | 功能缺失 |
| §18 | /search 分类 | 结果按 Agents/Sessions/Artifacts 分类显示 | 只显示文件路径列表 | 分类缺失 |
| §19.3 | Statusbar 闪烁 | Run/Test/Submit 完成后 Statusbar 颜色覆盖 1-2s | 已实现，但只在 TTY 信号触发时 | 触发时机可改进 |
| §21 | 错误统一格式 | 所有错误必须三段式：✗ 简述/根因/Suggested | 大部分已实现，但部分命令缺 Suggested | 不一致 |

### 已正确实现（无需修复）✓

- §3.1 INSERT/NORMAL 双模式切换
- §3.2 plan_control 三档
- §5.1 命令补全下拉 + 模糊匹配
- §5.2 Levenshtein 拼写纠错
- §7 /login /register /logout
- §13.1 瀑布流三层结构（7 Phase + ✗⚠⏸）
- §13.2 Plan 审阅块（locked/editable）
- §13.4 user_interaction y/n/a/d
- §13.5 错误 OP 诊断（diagnosis/auth_event/suggested_fix）
- §19.4 Ctrl+C 中断选项（K/R/C）
- §P3 /delete /export /config /theme /alias

---

## 执行阶段

### 阶段1：P0 修复（已完成）
- [x] 1.1 /rewind 命令实现 ✓
- [x] 1.2 cwd 显示（无项目时 banner 显示当前目录）✓
- [x] 1.3 /update → /submit 迁移提示 ✓
- [x] 1.4 /submit guard（需登录+在线）✓
- [x] 1.5 /fork 实现 ✓
- [x] 1.6 cwd agent.yaml 自动检测（§4.1 启动识别）✓
- [x] 1.7 /quit 命令别名 ✓
- [x] 1.8 /version 命令 ✓
- [x] 1.9 /test --failed / --watch 参数 ✓

### 阶段2：P1 修复（已完成）
- [x] 2.1 Statusbar 格式（ctx%/cost）✓
- [x] 2.2 有项目 banner（ctx + 三个建议命令）✓
- [x] 2.3 无项目 banner（cwd 显示）✓
- [x] 2.4 /new 目录冲突提示 ✓
- [x] 2.5 /run 无参沿用确认 ✓

### 阶段3：P2 修复（已完成）
- [x] 3.1 NORMAL 模式 /pattern 增量搜索 + n/N 跳转 ✓
- [x] 3.2 run_end/session_start 展开 sections 增强 ✓
- [x] 3.3 /search 分类输出（Agents/Sessions/Artifacts）✓

### Git 提交
- f583d28: fix(gap-analysis): P0+P1 全面比对修复（已推送）
- f264212: feat(P2): NORMAL 搜索、session/run_end 展开增强、/search 分类（已推送）

---

## 错误日志

| 时间 | 问题 | 解决 |
|------|------|------|
| 2026-06-02 | /rewind 报 Unknown command | 待实现 |
| 2026-06-02 | /submit 无登录验证 | 待修复 |
