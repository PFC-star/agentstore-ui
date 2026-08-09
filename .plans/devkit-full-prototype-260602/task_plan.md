# Task Plan: DevKit 完整可交互原型

**Goal:** 实现一个完整可交互的 DevKit 产品原型，按照 `devkit产品交互设计.md` 的 J1 旅程规范，在 Mac 终端可直接运行演示。

**Date:** 2026-06-02

**Status:** in_progress

---

## Requirements

### 核心约束
1. **几乎全部可交互**：除了 Agent run 的核心逻辑（可 mock），其他所有功能都要真实实现
2. **支持 J1 旅程**：完整支持从安装到首次审核的全流程
3. **灵活交互**：用户可能不完全按旅程操作，所以每个命令都要独立可用
4. **Mac 终端运行**：使用最新可用的 Python 技术栈

### J1 旅程覆盖（步骤 1-17）
- [x] 步骤 1: 首次启动 onboarding
- [ ] 步骤 2: /login 登录
- [ ] 步骤 3: /new 新建项目（交互式向导）
- [ ] 步骤 4: /edit 手写 agent.yaml
- [ ] 步骤 5: /skill new, /tool new, /prompt new 生成骨架
- [ ] 步骤 6: /doctor 环境自检
- [ ] 步骤 7: /run 第一次运行（Waterfall）
- [ ] 步骤 8: /open 查看 artifacts
- [ ] 步骤 9: /test new 固化测试
- [ ] 步骤 10: /test 运行测试
- [ ] 步骤 11: 手动修复测试失败
- [ ] 步骤 12: /mcp add 添加 MCP
- [ ] 步骤 13: /mcp auth 鉴权
- [ ] 步骤 14: /run 再次运行（approval 拦截）
- [ ] 步骤 15: /diff 查看变更
- [ ] 步骤 16: /submit 提交审核
- [ ] 步骤 17: /review 查看审核状态

---

## Phases

### Phase 1: 核心架构 ✅ COMPLETE
**Status:** complete

**Tasks:**
- [x] 三区布局：Topbar + Stream + Statusbar + Inputbar
- [x] 双模式：INSERT / NORMAL
- [x] ANSI 颜色系统
- [x] 状态持久化（AppState）
- [x] 基础命令框架

**Files Created:**
- `原型/devkit_v04.py` (基础版本)

---

### Phase 2: 交互式向导系统
**Status:** in_progress

**Tasks:**
- [ ] 实现 Wizard 基类（多步表单）
- [ ] /new 项目向导（name → path → template）
- [ ] 选择器 UI（方向键/jk + Enter，数字快捷键）
- [ ] 路径验证与目录创建
- [ ] 模板系统（minimal / full / template）

**Implementation Notes:**
- 使用 `readchar` 或 `pynput` 捕获方向键
- 实时高亮当前选项
- 支持 Esc 取消

---

### Phase 3: 文件编辑集成
**Status:** pending

**Tasks:**
- [ ] /edit 命令（打开 $EDITOR）
- [ ] 文件监听（检测保存）
- [ ] Schema 校验（agent.yaml, skill.yaml, tool.yaml）
- [ ] IDE 连接（/ide vscode/cursor）

**Implementation Notes:**
- 使用 `subprocess` 调用 $EDITOR
- 使用 `watchdog` 监听文件变化
- 使用 `jsonschema` 或 `pydantic` 校验

---

### Phase 4: 资源骨架生成
**Status:** pending

**Tasks:**
- [ ] /skill new <name> 生成 skill 骨架
- [ ] /tool new <name> 生成 tool 骨架
- [ ] /prompt new <name> 生成 prompt 骨架
- [ ] 内置模板（YAML schema + 文档片段）

**Templates:**
```
skills/<name>/
  <name>.skill.yaml
  <name>.md

tools/
  <name>.tool.yaml

prompts/
  <name>.md
```

---

### Phase 5: /doctor 环境自检
**Status:** pending

**Tasks:**
- [ ] 检查 runtime（Python 版本）
- [ ] 检查 agent.yaml schema
- [ ] 检查 skills/tools/prompts 有效性
- [ ] 检查环境变量（BING_API_KEY 等）
- [ ] 检查 MCP 配置
- [ ] 输出结构化报告 + Suggested

---

### Phase 6: /run Waterfall 实时展示
**Status:** pending

**Tasks:**
- [ ] 实现 OP 流（session_start → prompt_rendered → tool_call → skill_call → artifact.write → run_end）
- [ ] 时间戳 + 状态符号（✓ ✗ ▸ ⏸）
- [ ] 可展开/折叠（Enter/o 展开，c/Esc 折叠）
- [ ] 错误定位（E 跳到下一个错误）
- [ ] Mock Agent 执行逻辑（根据 prompt 关键词返回不同结果）

**Mock Logic:**
```python
if "竞品" in prompt or "research" in prompt:
    # 模拟 web_search + url_fetcher + research_planner + table_composer
    return comparison_table.md
elif "fix" in prompt:
    # 模拟修复流程
    return fixed_files
```

---

### Phase 7: /test 测试系统
**Status:** pending

**Tasks:**
- [ ] /test new <name> 固化测试用例
- [ ] /test 运行全部测试
- [ ] /test --failed 仅运行失败用例
- [ ] 测试报告（✓ passed / ✗ failed）
- [ ] 测试用例格式（.test.yaml）

---

### Phase 8: /mcp MCP 管理
**Status:** pending

**Tasks:**
- [ ] /mcp add <name> 添加 MCP
- [ ] /mcp auth <name> 鉴权（浏览器 OAuth）
- [ ] /mcp list 列出已安装 MCP
- [ ] /mcp status <name> 查看状态
- [ ] Mock 鉴权流程（本地 HTTP server + 回调）

---

### Phase 9: Approval 拦截系统
**Status:** pending

**Tasks:**
- [ ] 高风险动作检测（network write, file delete, etc.）
- [ ] 用户确认 UI（y/n/a/d）
- [ ] Session 级权限记忆（a = always this session）
- [ ] Payload 预览（d = show detail）

---

### Phase 10: /diff 变更查看
**Status:** pending

**Tasks:**
- [ ] 文件 diff（vs last submit）
- [ ] 按文件聚合
- [ ] jk 浏览，Enter 展开
- [ ] 颜色高亮（+ 绿 / - 红）

---

### Phase 11: /submit 提交审核
**Status:** pending

**Tasks:**
- [ ] 提交向导（version → note → 预检）
- [ ] 版本管理（--bump patch/minor/major）
- [ ] Release note 编辑（$EDITOR）
- [ ] 预检（doctor / tests / secrets）
- [ ] Mock 上传（生成 submission_id）

---

### Phase 12: /review 审核状态
**Status:** pending

**Tasks:**
- [ ] 查看最新提交状态
- [ ] /review --watch 监控（Bell 通知）
- [ ] 结构化反馈（blocker / minor）
- [ ] Mock 审核流程（queued → reviewing → approved/changes_requested）

---

### Phase 13: NORMAL 模式导航
**Status:** pending

**Tasks:**
- [ ] jk 上下移动
- [ ] Enter/o 展开
- [ ] c/Esc 折叠
- [ ] E 跳到下一个错误
- [ ] / 搜索
- [ ] i 回到 INSERT

---

### Phase 14: 完整集成测试
**Status:** pending

**Tasks:**
- [ ] 完整跑通 J1 旅程（步骤 1-17）
- [ ] 测试边界情况（空输入、错误命令、中断等）
- [ ] 性能优化（大文件、长 trace）
- [ ] 文档完善（README + 使用说明）

---

## Technical Stack

| Component | Technology | Reason |
|-----------|-----------|--------|
| 终端控制 | ANSI 转义序列 | 最大兼容性 |
| 键盘输入 | `readchar` 或 `pynput` | 捕获方向键 |
| 文件监听 | `watchdog` | 检测文件变化 |
| Schema 校验 | `pydantic` | 类型安全 |
| HTTP Server | `http.server` | Mock OAuth 回调 |
| 状态持久化 | JSON | 简单可靠 |

---

## Errors Encountered

| Error | Phase | Resolution |
|-------|-------|------------|
| (none yet) | - | - |

---

## Next Steps

1. 实现 Phase 2：交互式向导系统
2. 测试 /new 命令的完整流程
3. 继续 Phase 3-14

---

## Notes

- 优先实现 J1 旅程的关键路径
- 每个 Phase 完成后立即测试
- Mock 逻辑要足够真实，能支持演示
