# DevKit 终端原型开发计划

## 目标
创建可在 Mac 终端运行的 DevKit 完整交互原型，实现交互设计文档中 J1/J2 旅程的所有命令与交互。除 Agent run 的核心推理逻辑用预置数据模拟外，其他全部真实交互。

## 当前状态分析

**已有代码**：`原型/devkit_prototype.py` (54KB, Textual TUI)
- 基础架构：Topbar / Stream / Statusbar / Inputbar 四区布局 ✓
- 状态管理：AppState 持久化到 `~/.devkit_prototype_state.json` ✓
- 模式系统：INSERT / NORMAL / PLAN 三模 ✓
- 命令注册：`_registry` 字典 + Handlers 类 ✓

**问题**：
1. 依赖未安装（已解决：创建 venv + 安装 textual/rich）
2. 未实际运行测试（需要交互式终端）
3. 不清楚已实现哪些命令

## 策略：MVP → 迭代

### MVP 范围（Phase 1）
**目标**：J1 旅程核心链路可演示（30 分钟内完成）

**必须实现**：
1. 启动 banner（onboarding 或已登录提示）
2. `/login`（mock OAuth，直接设 logged_in=True）
3. `/new`（向导式：项目名 + 路径 + 模板选择）
4. `/edit agent.yaml`（打开 $EDITOR 或显示"已在 IDE 打开"）
5. `/skill new` `/tool new` `/prompt new`（生成骨架文件到内存状态）
6. `/doctor`（检查 state 中的 skills/tools/prompts，输出诊断）
7. `/run "<prompt>"`（预置 waterfall trace，逐行输出 OP）
8. `/test`（预置测试结果）
9. `/diff`（显示 mock 文件变更）
10. `/submit`（向导式：version + note）

**不实现**（Phase 1）：
- `/mcp` 系列
- `/review` 系列
- `/rewind` `/resume`
- `/ide` 连接
- 真实文件系统操作（全部用内存 state）

### Phase 2：完整 J1 旅程
**新增**：
- `/mcp add` `/mcp auth`（mock）
- approval 拦截交互
- `/submit` 后的 `/review` 反馈

### Phase 3：J2 旅程（离线/恢复/回滚）
**新增**：
- 网络状态切换（Online ↔ Offline）
- `/ide` 连接（mock VSCode）
- `/rewind` 历史列表
- `/resume` session 恢复

### Phase 4：细节打磨
- 命令补全下拉（fuzzy match）
- Waterfall OP 展开/折叠
- Statusbar 闪烁动画
- ctx% 色彩阈值

## Phase 1 实施步骤

### Step 1：代码审查 — in_progress
- [x] 读取现有代码结构
- [ ] 列出已实现的命令
- [ ] 识别缺失的命令
- [ ] 评估代码质量（能否直接运行）

### Step 2：MVP 命令实现
- [ ] 补全 `/login` `/new` `/edit` `/skill new` `/tool new` `/prompt new`
- [ ] 补全 `/doctor` `/run` `/test` `/diff` `/submit`
- [ ] 每个命令写入 `_registry` + Handlers 方法

### Step 3：预置数据
- [ ] mock waterfall trace（`/run` 输出）
- [ ] mock test results
- [ ] mock diff output
- [ ] mock submit response

### Step 4：测试与修复
- [ ] 在终端运行完整 J1 旅程
- [ ] 记录 bug 并修复
- [ ] 确保所有命令可交互

### Step 5：Phase 2/3/4 迭代
- [ ] 按优先级逐步补全

## 决策记录

### 技术栈
- **TUI 框架**：Textual（已选定，代码已用）
- **状态持久化**：JSON 文件（已实现）
- **文件操作**：内存 mock（Phase 1），真实文件系统（Phase 2+）

### 架构
- **命令路由**：`_registry` 字典 + `Handlers` 类方法
- **模式切换**：`edit_mode` (INSERT/NORMAL) + `plan_mode_active` (PLAN)
- **Waterfall 输出**：`_trace_queue` + 定时器逐行输出

## 风险

| 风险 | 影响 | 缓解 |
|------|------|------|
| Textual 学习曲线 | 延期 | 复用现有代码结构 |
| 交互细节过多 | 延期 | MVP 先跑通主链路 |
| 真实文件操作复杂 | Bug | Phase 1 用内存 mock |

## 验收标准

**MVP（Phase 1）**：
- [ ] 可在 Mac 终端启动
- [ ] J1 旅程核心 10 个命令全部可交互
- [ ] `/run` 输出完整 waterfall（预置）
- [ ] 状态持久化（重启后恢复）

**完整版（Phase 4）**：
- [ ] J1 + J2 旅程全部命令可交互
- [ ] 命令补全下拉
- [ ] Waterfall OP 展开/折叠
- [ ] 离线模式切换
- [ ] `/rewind` `/resume` 可用
