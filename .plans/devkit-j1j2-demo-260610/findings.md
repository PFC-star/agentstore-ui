# Findings: DevKit 原型现状分析

**Date:** 2026-06-10

## 当前实现状态

### 已实现命令 (23个)
根据 README.md：
- 账号管理: `/login`, `/logout`, `/register`
- 项目管理: `/new`, `/open`, `/delete`, `/init`, `/doctor`
- AI 提案: `/ai`, `?<text>`, `/apply`, `/discard` (注：但交互设计 v0.4.2 已取消 AI 辅助)
- Run/产物/测试: `/run`, `/artifacts`, `/test`
- 提交/审核: `/submit`, `/review`
- 辅助命令: `/status`, `/context`, `/clear`, `/version`, `/help`, `/exit`

### 主要差异（来自差异文档）

#### P0 差异（必须先改）
1. **顶层 `/plan` 仍存在** - 需改为 `/run --plan` 和 `/run plan-*`
2. **顶层 `/mcp` 仍存在** - 需改为 `/tool mcp ...`
3. **Waterfall OP 类型旧** - 仍有 `mcp_call`, `permission_decision`, `user_interaction`, `model_output`, `sub_ops`
4. **Approval 等待态** - 仍用 `pending_interaction` 而非 `approval.required`
5. **Run 生命周期状态** - 只有 `idle/running/waiting/plan_review`，无法区分执行中和等待 prompt
6. **项目治理文件缺失** - `/new` 不生成 `policy.yaml`, `tdc.yaml`, `mcp.yaml`

#### P1 差异（核心旅程）
1. **Workspace 模式** - 仍是 `append/write`，需改为 `versioned/direct/readonly`
2. **`/workspace` 命令族缺失** - 缺 list/show/new/edit/upload/download 等
3. **Kiro 三阶段 plan** - editable plan 没有 Requirement → Design → Task 三阶段
4. **Skill/Tool/Prompt** - 生成单文件而非目录化结构
5. **`/prompt render-preview` 缺失**
6. **`/config` 命名** - 仍是 `plan_control` 而非 `run.default_plan_control`

#### P2 差异（补充完整性）
1. **命令补全** - `ALL_COMMANDS` 仍含 `/plan`, `/mcp`，缺 `/workspace`
2. **`/help` 输出** - 仍分组为旧命令
3. **Config 能力档位** - 缺 `run.default_capability_tier`

### J1 旅程分析 (23.10)

J1 需要的命令步骤：
1. `/login` ✓
2. `/new` ✓ (但缺治理文件生成)
3. `/skill new <name>` ✗ (应生成目录，目前只生成单文件)
4. `/tool new <name> --kind http` ✗ (缺 --kind 参数)
5. `/prompt new <name>` ✓
6. `/edit agent.yaml` ✓
7. `/prompt list` ✗ (缺 L1-L7 表格展示)
8. `/prompt render-preview <name>` ✗ (缺失)
9. `/edit .trismind/policy.yaml` ✗ (文件不存在)
10. `/doctor` ✓ (但检查项不全)
11. `/run "<prompt>"` ✓
12. Waterfall 展示 ✗ (OP 类型旧)
13. `/artifacts` ✓
14. `/test` ✓
15. `/submit` ✓ (但预检不全)
16. `/review` ✓ (但功能简单)

**J1 缺失/待修复：8个重要项**

### J2 旅程分析 (23.11)

J2 需要的功能：
1. `/run --plan editable "<prompt>"` ✗ (缺 --plan 参数)
2. Requirement 阶段 ✗ (无三阶段)
3. Design 阶段 ✗
4. Task 阶段 ✗
5. `/approve requirement` ✗
6. `/approve design` ✗
7. `/run plan-edit <n>` ✗
8. Waterfall 新 OP 类型 ✗

**J2 缺失：三阶段 plan 完全未实现**

## 文件结构发现

### 核心实现文件
```
原型/
  devkit_v04.py              # 兼容入口
  devkit/
    app.py                   # 主循环、命令分发
    state.py                 # 全局状态
    models.py                # OP/Plan/Message 模型
    op_builders.py           # mock Waterfall 数据
    commands/
      handlers.py            # 命令实现主体
      interactive.py         # 选择器/向导
    ui/
      completion.py          # 命令补全
      stream.py              # Plan 块渲染
      statusbar.py           # 状态栏
      topbar.py              # 顶栏
    input/
      prefixes.py            # / @ ! # 前缀路由
    tests/
      test_waterfall.py      # Waterfall 测试
      test_p1.py             # P1 功能测试
      test_p2.py             # P2 功能测试
      test_p3.py             # P3 功能测试
      test_integration.py    # 集成测试
```

### 测试问题
所有测试文件都在保护旧行为：
- `test_waterfall.py` - 断言 `sub_ops`, `mcp_call`, `user_interaction`
- `test_p1.py` - 断言 `/plan edit/add/del`
- `test_p2.py` - 断言 `/mcp auth`, `mcp_call`
- `test_p3.py` - 命令矩阵保护 `/plan`, `/mcp`
- `test_integration.py` - J1 路径用旧命令

**测试改造策略：先标记 xfail，改完实现后再修测试**

## 关键代码位置

### 命令注册
- `devkit/app.py`: `_cmd_available()` - 命令作用域
- `devkit/ui/completion.py`: `ALL_COMMANDS` - 命令列表

### 命令实现
- `devkit/commands/handlers.py`:
  - `cmd_plan()` - 需删除或迁移
  - `cmd_mcp()` - 需迁移到 `cmd_tool` 子命令
  - `cmd_run()` - 需增加 `--plan` 和 `plan-*` 操作
  - `cmd_tool()` - 需增加 `mcp` 子命令
  - `cmd_prompt()` - 需增加 `render-preview`
  - `cmd_config()` - 需支持 dotted key

### OP 类型定义
- `devkit/models.py`: `OP_TYPES` - 需更新
- `devkit/op_builders.py`: 所有 `build_*` 函数 - 需更新

### 状态管理
- `devkit/state.py`:
  - `AppState.run_state` - 需细化
  - `AppState.workspace_mode` - 需改为 `versioned`
  - 需增加 `capability_tier`

## 优先级排序依据

1. **P0 最高** - 命令路径和 OP 类型是基础，不改无法演示
2. **P1 次之** - J1/J2 旅程需要的核心功能
3. **P2 最后** - 补全和配置命名，不影响核心流程

## 建议的执行策略

### 分批执行
1. **Batch A (P0 命令层)**: Phase 1-2 - 删除 `/plan`, `/mcp`
2. **Batch B (P0 数据层)**: Phase 3-5 - OP 类型、Approval、Run 状态
3. **Batch C (P0 治理)**: Phase 6 - 项目文件生成
4. **Batch D (P1 核心)**: Phase 7-8 - Workspace、资源骨架
5. **Batch E (P1 补全)**: Phase 9 - 其他命令
6. **Batch F (验证)**: Phase 10-11 - 测试与文档

### 每批验证点
- Batch A/B/C 完成后：P0 功能可用
- Batch D/E 完成后：J1 旅程可演示
- Batch F 完成后：J2 旅程可演示

## 风险与依赖

### 风险
1. **测试大面积失败** - 预期，需同步修改测试
2. **状态迁移复杂** - `run_state` 细化可能影响多处逻辑
3. **Mock 数据量大** - `op_builders.py` 有大量硬编码需更新

### 依赖关系
- Phase 3 (OP 类型) 依赖 Phase 1-2 (命令改完才能测)
- Phase 7 (Workspace) 依赖 Phase 5 (Run 状态)
- Phase 10 (测试) 依赖所有前置 Phase

## 参考文档清单

### 规范文档
- ✓ `项目管理/devkit产品交互设计.md` - v0.4.2 唯一交互规范
- ✓ `原型/DevKit_v04_交互设计差异文档.md` - 差异执行清单
- ✓ `项目管理/devkit产品设计文档总纲V2.md` - 上位心智文档
- ✓ `项目管理/agent-store-overall-pdr(2).md` - PRD2

### 原型文档
- ✓ `原型/README.md` - 快速开始
- ✓ `原型/USAGE.md` - 使用指南
- ✗ `原型/P0_验证指南.md` - 旧行为，需标记 legacy
- ✗ `原型/P1_验证指南.md` - 旧行为，需标记 legacy
- ✗ `原型/P2_验证指南.md` - 旧行为，需标记 legacy

## 2026-06-10 Audit Findings

### Plan Accuracy

This plan was accurate when created, but became stale after the broader v0.4.2 prototype migration. The original Phase 1-11 sections were still marked `pending` even though the runtime now implements the requested command migration, OP migration, workspace model, governance files, resource scaffolds, run-state split, and J1/J2 journey tests.

### Actual Remaining Gap Found

The only code-level J1/J2 gap found in this audit was the J2 editable-plan TUI gesture layer:

- Command equivalents existed: `/run plan-add`, `/run plan-del`, `/run plan-move`, `/run plan-edit`, `/run step`, `/run from`.
- Generic NORMAL navigation existed: `j/k`, `Enter`, search, trace, diff.
- Missing before this pass: when the cursor is on the editable plan block, direct `j/k`, `Enter`, `a`, `dd`, `p` gestures did not produce the scripted plan edit feedback.

This has now been implemented as a prototype-level lightweight plan TUI:

- `j/k`: select plan step inside the block.
- `Enter`: show edit panel and emit `plan.step_updated`.
- `a`: insert a demo `tool.url_fetcher` step.
- `dd`: delete selected step and copy it to a plan clipboard.
- `p`: paste the copied step.

### Current Acceptance

- J1/J2 key paths are covered by `原型/devkit/tests/test_developer_journey.py`.
- J2 plan command and NORMAL plan-key behavior are covered by `原型/devkit/tests/test_p1.py`.
- Removed OP names no longer appear in runtime Python implementation.
- `/plan` and `/mcp` remain only as migration hints and legacy references, not primary command paths.

### Residual Notes

- The plan TUI edit panel is a deterministic prototype mock, not a full multi-field terminal form engine.
- Demo video/screenshot recording remains a non-code artifact and has not been produced.
