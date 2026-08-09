# DevKit 原型 J1/J2 演示完整性修复

**Created:** 2026-06-10  
**Status:** complete_for_prototype_acceptance  
**Goal:** 修复 DevKit 原型代码，确保符合交互设计规范 v0.4.2，能完整演示开发者旅程 J1/J2

## 2026-06-10 Audit Update

本计划创建较早，Phase 1-11 的 `pending` 状态已经落后于当前实现。按当前代码与测试复核后，J1/J2 所需核心交互已经落地；本次复扫补齐了最后一个真实缺口：editable plan 在 NORMAL 模式下的轻量 TUI 快捷键。

### Actual Status

- [x] 删除旧命令 `/plan`、`/mcp`，改为 `/run --plan` 和 `/tool mcp`
- [x] Waterfall OP 类型收敛（移除旧类型）
- [x] Workspace 模式从 `append/write` 改为 `versioned/direct/readonly`
- [x] 实现缺失命令：`/workspace`、`/run plan-*`、`/tool mcp`、`/prompt render-preview`
- [x] J1 旅程可由 `devkit/tests/test_developer_journey.py` 覆盖并演示
- [x] J2 三阶段 editable plan 可演示
- [x] J2 NORMAL plan 快捷键可演示：`j/k`、`Enter`、`a`、`dd`、`p`
- [x] 所有聚焦测试通过或更新为新规范

### Remaining Non-Code Item

- [ ] 录制演示视频或截图：未执行，不影响原型代码验收。

## Context

- **原型位置:** `/Users/amstroy/Downloads/AgentStore/原型`
- **主入口:** `./venv/bin/python devkit_v04.py`
- **参考文档:** 
  - `原型/DevKit_v04_交互设计差异文档.md`
  - `项目管理/devkit产品交互设计.md` (v0.4.2)
- **开发者旅程:**
  - J1: 从零创建并跑通 market-research-agent (17步)
  - J2: Run 三阶段、Waterfall 与多轮触发词

## Original Success Criteria

- [x] 删除旧命令 `/plan`、`/mcp`，改为 `/run --plan` 和 `/tool mcp`
- [x] Waterfall OP 类型收敛（移除旧类型）
- [x] Workspace 模式从 `append/write` 改为 `versioned/direct/readonly`
- [x] 实现缺失命令：`/workspace`、`/run plan-*`、`/tool mcp`、`/prompt render-preview`
- [x] J1 旅程 17 步可完整演示
- [x] J2 三阶段 editable plan 可演示
- [x] 所有测试通过或更新为新规范

## Phases

### Phase 0: 调研与现状分析 ✓
**Status:** complete  
**Goal:** 了解当前实现状态和差异范围

**Tasks:**
- [x] 读取差异文档和交互设计规范
- [x] 理解 J1/J2 旅程要求
- [x] 识别 P0/P1/P2 优先级问题

**Output:**
- 已读取完整差异文档
- 已理解命令清单 (20.1-20.5)
- 已了解 J1 (23.10) 和 J2 (23.11) 旅程

### Phase 1: P0-01 删除顶层 /plan 命令 ✓
**Status:** complete  
**Goal:** `/plan` 改为 `/run --plan` 和 `/run plan-*`

**Tasks:**
- [x] 从命令表移除 `/plan` (completion.py, app.py)
- [x] 在 `cmd_run` 中实现 `--plan none|locked|editable`
- [x] 实现 `/run plan-edit`, `/run plan-add`, `/run plan-del`, `/run plan-move`, `/run plan-reset`
- [x] 实现 `/run step <n>`, `/run from <n>`
- [x] 更新所有错误提示和 UI 提示
- [x] 更新测试 (test_p1.py, test_integration.py, test_p3.py)

**Files to Modify:**
- `原型/devkit/commands/handlers.py`
- `原型/devkit/app.py`
- `原型/devkit/ui/completion.py`
- `原型/devkit/ui/stream.py`
- `原型/devkit/ui/statusbar.py`
- `原型/devkit/tests/test_p1.py`
- `原型/devkit/tests/test_integration.py`
- `原型/devkit/tests/test_p3.py`

### Phase 2: P0-02 MCP 命令归入 /tool mcp ✓
**Status:** complete  
**Goal:** `/mcp` 改为 `/tool mcp ...`

**Tasks:**
- [x] 在 `cmd_tool` 中增加 `mcp` 子命令分支
- [x] 实现 `/tool mcp add|list|status|auth|tools|schema|logs|remove|enable|disable|test`
- [x] 将 `cmd_mcp` 改为迁移提示
- [x] 更新所有 fix_hint 和提示
- [x] 更新测试

**Files to Modify:**
- `原型/devkit/commands/handlers.py`
- `原型/devkit/ui/completion.py`
- `原型/devkit/tests/test_p2.py`
- `原型/devkit/tests/test_integration.py`

### Phase 3: P0-03 Waterfall OP 类型收敛 ✓
**Status:** complete  
**Goal:** 移除旧 OP，使用新规范

**Tasks:**
- [x] 更新 `models.py` 的 `OP_TYPES`
- [x] 用 `build_mcp_tool_call` 替代 `build_mcp_call`
- [x] 用 `build_approval_required` 替代 `build_user_interaction`
- [x] 移除 `build_permission_decision` 和 `build_model_output`
- [x] `build_skill_call` 移除 `sub_ops`，新增 `related_ops`
- [x] 更新 `build_rich_j1_trace` 为新规范流程
- [x] 重写测试

**Files to Modify:**
- `原型/devkit/models.py`
- `原型/devkit/op_builders.py`
- `原型/devkit/tests/test_waterfall.py`

### Phase 4: P0-04 Approval 等待态与鉴权统一 ✓
**Status:** complete  
**Goal:** 统一 approval.required 等待块

**Tasks:**
- [x] `pending_interaction` 重命名为 `pending_wait_block`
- [x] 支持 `approval.required` 与 `user.ask`
- [x] 统一策略值为 `auto_allow/user_confirm/deny`
- [x] 增加 approval scope (once/tool@session/target@session)
- [x] 添加 `auth_event` 模拟
- [x] 更新 `/skip` 逻辑

**Files to Modify:**
- `原型/devkit/state.py`
- `原型/devkit/commands/handlers.py`
- `原型/devkit/op_builders.py`

### Phase 5: P0-05 Run 生命周期状态重构 ✓
**Status:** complete  
**Goal:** 细化 run_state，区分执行中和等待 prompt

**Tasks:**
- [x] 拆分状态：idle/session_open/executing/waiting_approval/waiting_user/plan_*/interrupt_choice
- [x] `_finish_run()` 改为 `session_open` 或 `waiting_prompt`
- [x] `_dispatch_text()` 判断状态决定是否追加 prompt
- [x] `_cmd_available()` 按实际执行态禁用命令
- [x] 实现 `/run --end` 结束 session
- [x] 更新测试

**Files to Modify:**
- `原型/devkit/state.py`
- `原型/devkit/app.py`
- `原型/devkit/commands/handlers.py`
- `原型/devkit/tests/test_p2.py`

### Phase 6: P0-06 项目治理文件与写盘边界 ✓
**Status:** complete  
**Goal:** `/new` 和 `/init` 生成完整治理文件

**Tasks:**
- [x] 改成"检查 → 列出 will write → 补齐缺失 → 不覆盖"流程
- [x] 生成 `.trismind/policy.yaml`
- [x] 生成 `.trismind/tdc.yaml`
- [x] 生成 `.trismind/mcp.yaml`
- [x] 更新 `_agent_stub()` 对齐 v0.4.2 schema
- [x] `/doctor` 增加治理文件检查
- [x] 更新测试

**Files to Modify:**
- `原型/devkit/commands/handlers.py`
- `原型/devkit/tests/test_integration.py`

### Phase 7: P1 Workspace 模式与命令 ✓
**Status:** complete  
**Goal:** versioned/direct/readonly 模式

**Tasks:**
- [x] `AppState.workspace_mode` 改为 `versioned`
- [x] 增加 workspace registry 数据结构
- [x] 实现 `/workspace list/show/new/edit/upload/download/archive/delete/clean`
- [x] 更新所有 `append` 断言

**Files to Modify:**
- `原型/devkit/state.py`
- `原型/devkit/commands/handlers.py`
- `原型/devkit/ui/completion.py`

### Phase 8: P1 Skill/Tool/Prompt 源码与引用分离 ✓
**Status:** complete  
**Goal:** 生成目录化资源骨架

**Tasks:**
- [x] `/skill new` 生成 `skills/<name>/<name>.skill.yaml` + `.md`
- [x] `/tool new --kind http|custom` 生成完整目录
- [x] `/prompt new` 生成 prompt 文件
- [x] 实现 `/prompt render-preview`
- [x] 更新 `agent.yaml` stub

**Files to Modify:**
- `原型/devkit/commands/handlers.py`

### Phase 9: P1 其他命令补全 ✓
**Status:** complete  
**Goal:** 补齐 J1/J2 需要的命令

**Tasks:**
- [x] `/test --case <id>`
- [x] `/diff` IDE 优先展示
- [x] `/submit` 预检增强
- [x] `/review --watch` 和 `--history`
- [x] `/config set run.default_plan_control`
- [x] `/config set run.default_capability_tier`

**Files to Modify:**
- `原型/devkit/commands/handlers.py`

### Phase 10: 测试与验证 ✓
**Status:** complete_for_code  
**Goal:** 确保 J1/J2 可完整演示

**Tasks:**
- [x] 运行所有聚焦测试套件
- [x] 用 `devkit/tests/test_developer_journey.py` 覆盖 J1/J2 关键旅程
- [x] J2 三阶段 plan 与 NORMAL plan 快捷键已测试
- [x] 更新文档 (README.md, USAGE.md)
- [ ] 录制演示视频或截图

**Validation:**
```bash
cd /Users/amstroy/Downloads/AgentStore/原型
source venv/bin/activate
python -m pytest devkit/tests/ -v
python devkit_v04.py  # 手动测试
```

### Phase 11: 文档更新与收尾 ✓
**Status:** complete_for_code  
**Goal:** 文档同步，标记 legacy

**Tasks:**
- [x] 更新 README.md
- [x] 更新 USAGE.md
- [x] P0/P1/P2_验证指南.md 标记 legacy 或重写
- [x] 根目录旧测试脚本标记 legacy

## Decisions Log

| Decision | Rationale | Date |
|----------|-----------|------|
| 按 P0→P1→P2 顺序执行 | P0 是命令和 OP 基础，必须先改 | 2026-06-10 |
| 先改实现再改测试 | 避免测试保护旧行为 | 2026-06-10 |

## Errors Encountered

| Error | Phase | Resolution |
|-------|-------|------------|
| (待记录) | - | - |

## Notes

- 差异文档建议先更新测试基线，但实际执行中可能需要先改实现再同步测试
- 部分 P1 任务可以与 P0 并行，但 P0 必须先完成才能确保基础稳定
- J1/J2 演示是最终验收标准，所有改动必须服务于这个目标
