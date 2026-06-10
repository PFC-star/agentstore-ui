# Task Plan: DevKit 文档重构 - 删除IDE依赖 & 完善TUI体验

**Feature**: devkit-docs-refactor-260609  
**Date**: 2026-06-09  
**Goal**: 根据用户需求重构 DevKit 产品文档(交互设计 & 总纲V2),删除IDE相关内容,完善TUI内的交互体验,对齐Claude Code/Codex/Copilot的最佳实践

---

## Context

**当前状态**:
- 已有 HANDOFF.md 交接文档
- `项目管理/devkit产品交互设计.md` (v0.4.1, 3865行) - 交互规范
- `项目管理/devkit产品设计文档总纲V2.md` (V2.1) - 能力语义

**核心问题**:
1. 文档中有大量IDE辅助相关内容(§13.2A 可编辑Plan的轻量IDE辅助),但用户要求删除并改为TUI内实现
2. workspace操作、plan模式切换、权限确认体系等交互细节不完善
3. 缺少复杂任务模式(需求/设计/任务三模式,类似Kiro)的设计
4. 自定义工具开发的模板和体系设计细节缺失

---

## Phases

### Phase 1: 理解现状与需求分析 【completed】
**Goal**: 彻底理解现有文档结构,梳理所有待改动点,建立改动优先级

**Tasks**:
- [x] 阅读 HANDOFF.md
- [x] 阅读总纲V2完整内容
- [x] 阅读交互设计完整内容(全部3865行)
- [x] 提取所有IDE相关段落位置(9处)
- [x] 梳理用户提出的13个改动点
- [x] 建立改动优先级矩阵(P0/P1/P2)
- [x] 识别文档间冲突点
- [x] 用户确认4个关键设计决策

**Acceptance**:
- ✅ findings.md 中有完整的现状分析
- ✅ 改动点优先级清晰,有依赖关系图
- ✅ 用户已确认继续,采用推荐方案

---

### Phase 2: 删除IDE内容 & 改为TUI实现 【in_progress】
**Goal**: 移除所有IDE辅助相关章节,重新设计TUI内的可编辑plan交互

**Tasks**:
- [x] 删除总纲V2 §12.2 "可编辑plan的轻量IDE辅助"
- [x] 删除交互设计 §13.2A "可编辑Plan的轻量IDE辅助"
- [x] 删除 `/ide` 命令相关所有描述(§10.2)
- [x] 重新设计 §13.2 Plan审阅块 - 纯TUI方案:
  - [x] 设计TUI内的step编辑交互(类似debug面板)
  - [x] 设计从某个step开始执行的机制(/plan run from <n>)
  - [x] 设计单独执行某个step的机制(/plan run <n>)
  - [x] 设计step参数修改的inline编辑
- [⏳] 更新命令清单(移除 /ide 相关) - 后台Agent处理中
- [⏳] 更新§23 J1/J2旅程(移除IDE引用) - 后台Agent处理中
- [⏳] 更新§24补充说明(移除IDE命令) - 后台Agent处理中

**Acceptance**:
- 文档中无任何IDE、VSCode、Cursor等IDE相关描述
- plan编辑全部在TUI终端内完成
- 提供了可行的TUI交互方案(参考vim/lazygit的面板切换)

**Status**: 等待后台Agent完成剩余修改

---

### Phase 3: Workspace操作完善 【completed】
**Goal**: 补充workspace的完整生命周期操作

**Tasks**:
- [x] 设计 `/workspace new` 命令
- [x] 设计 `/workspace list` 命令
- [x] 设计 `/workspace show <id>` 查看详情
- [x] 设计 `/workspace edit <id>` 修改属性(mode切换、重命名等)
- [x] 设计 `/workspace delete <id>` 删除确认流程
- [x] 设计 `/workspace archive <id>` 归档功能
- [x] 设计 `/workspace clean` 批量清理
- [x] 设计workspace picker增强(显示更多meta、支持搜索)
- [x] 插入到交互设计文档§12.7
- [⏳] 补充到命令清单 §20 (后台Agent处理中)

**Acceptance**:
- ✅ workspace有完整的CRUD操作
- ✅ 交互设计中有详细的输出示例
- ✅ 删除保护机制和智能清理策略已设计

---

### Phase 4: Plan模式切换机制 【in_progress】
**Goal**: 优化plan_control三档的切换体验,支持session内快捷切换

**Tasks**:
- [ ] 取消独立的 `/plan` 命令,改为 `/run` 的参数和session级快捷键
- [ ] 设计快捷键方案(如 `Shift+P` 循环切换 none/locked/editable)
- [ ] 设计命令面板中的plan档位切换命令
- [ ] 设计Statusbar中plan档位的实时显示
- [ ] 更新 §3.2 plan_control三档的描述
- [ ] 如果 `/run` 不加prompt,只进入session不触发瀑布流

**Acceptance**:
- 可以在session内随时切换plan档位
- 快捷键和命令面板都支持
- Statusbar有清晰的档位指示

---

### Phase 5: 复杂任务模式(Kiro机制) 【in_progress】
**Goal**: 将"可编辑plan"升级为"复杂任务模式",引入需求/设计/任务三阶段

**Tasks**:
- [ ] 研究Kiro的三模式机制(需求、设计、任务)
- [ ] 设计DevKit中的对应物:
  - [ ] Requirement模式: 澄清需求、明确目标、定义验收
  - [ ] Design模式: 方案设计、技术选型、风险评估
  - [ ] Task模式: 执行计划、step编排、资源调度
- [ ] 设计模式切换命令和快捷键
- [ ] 设计每个模式的UI布局和交互
- [ ] 更新 §3.2 和 §13.2

**Acceptance**:
- 有清晰的三模式定义和切换机制
- 每个模式有独立的UI和操作语义
- 向下兼容原有的plan_control三档

---

### Phase 6: 自定义工具开发体系 【pending - 已规划】
**Goal**: 补充自定义工具、skill、prompt的完整开发指南

**Tasks**:
- [ ] 设计@修饰器语法和使用规范
- [ ] 补充 tool.yaml 完整字段说明和示例
- [ ] 补充 skill.yaml 完整字段说明和示例
- [ ] 补充 agent.yaml 完整字段说明和示例
- [ ] 设计prompt体系的模板结构
- [ ] 设计workspace配置文件(如果在TUI中可定义,评估是否还需要)
- [ ] 补充权限体系的配置模板和使用示例
- [ ] 补充运行能力档位的配置说明
- [ ] 编写开发者开发指南(step-by-step)
- [ ] 在 §11 Skill/Tool/Prompt本地管理 中补充

**Acceptance**:
- 开发者可以按照文档独立开发自定义工具
- 有完整的模板和字段说明
- 有典型示例代码

---

### Phase 7: 权限确认体系优化 【pending - 已规划】
**Goal**: 重新设计用户确认体系,参考Claude Code/Codex/Copilot

**Tasks**:
- [ ] 研究Claude Code的approval交互模式
- [ ] 研究Codex的权限确认模式
- [ ] 研究Copilot的权限确认模式
- [ ] 重新设计 §13.1A 批准操作(approval):
  - [ ] 简化payload展示,避免信息过载
  - [ ] 设计分级确认(低风险自动/中风险快速确认/高风险详细确认)
  - [ ] 优化选项设计(y/n/a/d 是否最优?)
  - [ ] 设计批量确认机制(同类操作一次确认)
- [ ] 移除permission中的target字段(如果实现复杂)
- [ ] 设计统一的鉴权操作体验(MCP和tool都适用)

**Acceptance**:
- 确认体验接近Claude Code的流畅度
- 有清晰的风险分级和对应的确认方式
- 文档中有详细的交互示例

---

### Phase 8: 多轮对话瀑布流完善 【pending - 已规划】
**Goal**: 完善多轮对话的瀑布流设计和触发词

**Tasks**:
- [ ] 设计清晰的turn分隔符(视觉上区分不同轮次)
- [ ] 设计追加prompt的触发规则(何时被解释为新turn)
- [ ] 设计 `/run --end` 的显式结束机制
- [ ] 设计turn历史的浏览和跳转(如跳到turn 2)
- [ ] 更新 §13.3 多轮prompt

**Acceptance**:
- turn边界清晰可见
- 用户明确知道何时在追加prompt
- 有完善的turn导航机制

---

### Phase 9: 模型询问OP设计 【pending - 已规划】
**Goal**: 设计模型询问用户的交互,支持多选项+自定义补充

**Tasks**:
- [ ] 研究Claude Code的AskUserQuestion机制
- [ ] 设计 `user_interaction` OP的增强版:
  - [ ] 支持单选/多选
  - [ ] 支持预定义选项+自定义输入
  - [ ] 支持选项带描述和预览
  - [ ] 支持选项分组
- [ ] 设计交互UI(在TUI中如何呈现)
- [ ] 更新 §13.4 等待用户输入

**Acceptance**:
- 支持复杂的用户选择场景
- UI清晰易用
- 有详细的交互示例

---

### Phase 10: 文档一致性校验 【pending - 已规划】
**Goal**: 确保两份文档内容一致,无冲突,无遗漏

**Tasks**:
- [ ] 交叉检查总纲V2和交互设计的所有引用
- [ ] 确保术语统一(如approval/user_confirm等)
- [ ] 确保命令清单完整且一致
- [ ] 确保所有改动在两份文档中都体现
- [ ] 删除所有标记为"老旧错误"的内容
- [ ] 运行拼写检查和格式检查

**Acceptance**:
- 两份文档无冲突
- 术语统一
- 格式规范

---

## Errors Encountered

| Error | Attempt | Resolution |
|-------|---------|------------|
| 交互设计文档过长(3865行),首次Read被截断 | 1 | 使用offset继续读取剩余部分 |

---

## Notes

- 优先级: Phase 2 (删除IDE) > Phase 3 (workspace) > Phase 4 (plan切换) > Phase 5 (复杂任务模式)
- Phase 6 (自定义工具体系) 是大块,可能需要拆分
- Phase 7 (权限确认) 需要实际研究Claude Code等产品
- 所有phase完成后需要Phase 10做最终校验

---

## Dependencies

```
Phase 1 (理解现状)
  ├─> Phase 2 (删除IDE)
  │     └─> Phase 4 (plan切换)
  │           └─> Phase 5 (复杂任务模式)
  ├─> Phase 3 (workspace操作) - 独立
  ├─> Phase 6 (自定义工具体系) - 独立
  ├─> Phase 7 (权限确认) - 独立
  ├─> Phase 8 (多轮对话) - 独立
  └─> Phase 9 (模型询问) - 独立

Phase 10 (最终校验) 依赖所有前置phase完成
```
