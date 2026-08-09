# Task Plan: DevKit 自定义工具开发体系文档补充

**Date**: 2026-06-09  
**Feature**: Phase 6 - 自定义工具开发体系（§11.4-11.9）  
**Status**: `completed`

## Goal

在 `devkit产品交互设计.md` 的 §11 之后添加 §11.4-11.9 六个小节，完整描述自定义工具开发体系，包括 @修饰器语法、配置文件规范、Prompt 体系、权限配置、运行档位和开发者指南。

## Success Criteria (DoD)

- [x] 所有六个小节（§11.4-11.9）内容完整且详实
- [x] 代码示例可运行且符合 Python 规范
- [x] 与 PRD2 和总纲 V2 保持语义一致
- [x] 文档格式符合现有章节风格（Markdown 格式、代码块高亮）
- [x] 所有配置模板字段完整且有说明
- [x] 交叉引用章节号正确（与总纲 V2 对齐）

## Context

**目标文档**: `/Users/amstroy/Downloads/AgentStore/项目管理/devkit产品交互设计.md` (4048 行)

**参考文档**:
- `/Users/amstroy/Downloads/AgentStore/DEVKIT_REFACTOR_PHASES_4-10_COMPLETION.md` (详细的 Phase 6 规划)
- `/Users/amstroy/Downloads/AgentStore/项目管理/devkit产品设计文档总纲V2.md` (总纲)
- `/Users/amstroy/Downloads/AgentStore/项目管理/agent-store-overall-pdr(2).md` (PRD2 - 最高优先级)

**插入位置**: §11 之后，§12 之前

## Phases

### Phase 1: 定位插入点并读取现有 §11 内容
**Status**: `completed`  
**Goal**: 确定 §11 结束位置，了解现有章节编号结构和写作风格

**Actions**:
- [ ] 读取 `devkit产品交互设计.md` 中 §11 部分
- [ ] 找到 §11 的结束行号
- [ ] 检查 §12 是否存在（确认插入位置）
- [ ] 记录现有章节的编号格式和 Markdown 风格

**Output**: `findings.md` 中记录插入点行号和风格要求

---

### Phase 2: 研读参考文档，提取关键信息
**Status**: `completed`  
**Goal**: 从 PRD2、总纲 V2 和 Phase 6 规划中提取工具开发体系的准确语义

**Actions**:
- [ ] 读取 `DEVKIT_REFACTOR_PHASES_4-10_COMPLETION.md` 中 Phase 6 部分（行 86-145）
- [ ] 读取总纲 V2 中权限体系相关章节（§6.5.x）
- [ ] 读取 PRD2 中工具开发相关部分
- [ ] 提取关键字段、枚举值、配置结构
- [ ] 识别必须对齐的术语（如 `capabilities`、`network.allowed_hosts`）

**Output**: `findings.md` 中整理结构化信息

---

### Phase 3: 编写 §11.4 @修饰器语法和使用规范
**Status**: `completed`  
**Goal**: 提供可运行的 Python 代码示例，展示 @tool 修饰器的完整用法

**Actions**:
- [ ] 编写完整的 @tool 修饰器示例
- [ ] 说明参数：name, description, capabilities, network, workspace 等
- [ ] 展示类型注解自动生成 schema 的机制
- [ ] 提供 2-3 个不同场景的示例（web_search, file_processor, db_query）
- [ ] 说明与 tool.yaml 的关系

**Output**: §11.4 完整内容（约 100-150 行）

---

### Phase 4: 编写 §11.5 tool.yaml/skill.yaml/agent.yaml 完整字段说明
**Status**: `completed`  
**Goal**: 提供三种配置文件的完整字段清单和类型说明

**Actions**:
- [ ] 列出 tool.yaml 所有字段（必填/可选、类型、默认值、枚举）
- [ ] 列出 skill.yaml 所有字段（含 tools 引用、prompts 引用）
- [ ] 列出 agent.yaml 所有字段（含 skills 组合、role 定义）
- [ ] 说明嵌套结构（如 network.rules、workspace.read_paths）
- [ ] 提供完整的 YAML 示例
- [ ] 标注与 PRD2 的对应关系

**Output**: §11.5 完整内容（约 200-250 行）

---

### Phase 5: 编写 §11.6 Prompt 体系模板结构
**Status**: `completed`  
**Goal**: 说明四层 Prompt 体系和变量注入机制

**Actions**:
- [ ] 说明平台根系统提示词 / 企业治理提示词 / Agent 定义提示词 / Tool/Skill 局部提示词
- [ ] 展示变量注入语法：`{{user.input}}`、`{{workspace.path}}`
- [ ] 展示条件渲染：`{% if plan_control == 'editable' %}`
- [ ] 提供完整的 Prompt 模板示例
- [ ] 说明模板文件位置和加载顺序

**Output**: §11.6 完整内容（约 120-150 行）

---

### Phase 6: 编写 §11.7 权限体系配置模板
**Status**: `completed`  
**Goal**: 提供 .trismind/policy.yaml 的完整示例和字段说明

**Actions**:
- [ ] 编写完整的 policy.yaml 示例（network、workspace、controls 三大块）
- [ ] 说明 default: deny 的安全原则
- [ ] 说明规则匹配逻辑（tool → allow/deny → methods）
- [ ] 说明风险等级映射（R0-R4 → auto_allow / user_confirm / deny）
- [ ] 提供多场景示例（web API、本地文件、数据库）
- [ ] 交叉引用总纲 V2 §6.5.x

**Output**: §11.7 完整内容（约 150-180 行）

---

### Phase 7: 编写 §11.8 运行能力档位配置说明
**Status**: `completed`  
**Goal**: 说明 basic vs advanced 档位的能力边界和配置合成规则

**Actions**:
- [ ] 列出 basic 档位的能力清单（允许的工具、权限、资源限制）
- [ ] 列出 advanced 档位的额外能力
- [ ] 说明 effective_run_config 合成规则
- [ ] 说明 Budget / 超时 / 重试策略配置
- [ ] 提供配置示例（.trismind/config.toml 中的 run_config 段）
- [ ] 说明 /run --capability 运行时覆盖机制

**Output**: §11.8 完整内容（约 100-120 行）

---

### Phase 8: 编写 §11.9 开发者 Step-by-Step 指南
**Status**: `completed`  
**Goal**: 提供从零创建 Custom Tool 和 Skill 的完整流程

**Actions**:
- [ ] 编写"创建 Custom Tool"的步骤（1. 写 Python → 2. 加 @tool → 3. 测试 → 4. 写 tool.yaml → 5. 注册）
- [ ] 编写"创建 Skill"的步骤（1. 规划 → 2. 组合 tools → 3. 写 prompts → 4. 写 skill.yaml → 5. 测试）
- [ ] 提供测试 / 调试最佳实践（/tool test、/skill dry-run）
- [ ] 说明提交流程（本地 → 企业仓库 → Agent Store）
- [ ] 提供故障排查清单

**Output**: §11.9 完整内容（约 150-180 行）

---

### Phase 9: 插入内容到目标文档
**Status**: `completed`  
**Goal**: 将所有编写好的小节按顺序插入到文档中

**Actions**:
- [ ] 读取目标文档确定最新状态
- [ ] 在 §11 结束位置插入六个小节
- [ ] 确保章节编号连续（§11.4 → §11.5 → ... → §11.9）
- [ ] 检查后续章节编号是否需要调整
- [ ] 验证 Markdown 格式和代码块语法高亮

**Output**: 修改后的 `devkit产品交互设计.md`

---

### Phase 10: 验证和质量检查
**Status**: `completed`  
**Goal**: 确保所有验收标准满足

**Actions**:
- [ ] 运行代码示例验证 Python 语法正确
- [ ] 检查与 PRD2 的语义一致性（关键术语对齐）
- [ ] 检查与总纲 V2 的交叉引用正确性
- [ ] 检查文档格式（标题层级、代码块、列表缩进）
- [ ] 检查所有配置字段是否完整
- [ ] 更新 `task_plan.md` 标记所有 DoD 完成

**Output**: 质量检查清单，所有 DoD 打勾

---

## Constraints

- **优先级**: PRD2 > 总纲 V2 > 旧版文档
- **语义一致性**: 必须使用 PRD2 定义的术语（如 `capabilities`、`network.allowed_hosts`）
- **代码规范**: Python 示例必须符合 PEP 8，类型注解完整
- **文档风格**: 保持与现有章节一致的 Markdown 格式
- **长度控制**: 六个小节总计约 900-1100 行，单个小节 100-250 行

## Risks

| Risk | Impact | Mitigation |
|------|--------|------------|
| PRD2 中缺少某些字段定义 | 配置模板不完整 | 参考总纲 V2 和现有原型代码补充 |
| 插入位置后章节编号冲突 | 需调整后续所有章节号 | 先检查 §12 之后的结构，评估调整范围 |
| 代码示例与实际原型不一致 | 开发者参照错误 | 读取 `原型/devkit/` 中的实际代码验证 |
| 与总纲 V2 的交叉引用失效 | 文档链接断裂 | 读取总纲 V2 确认章节号 |

## Errors Encountered

| Error | Attempt | Resolution |
|-------|---------|------------|
| _None yet_ | - | - |

## Decisions Log

| Decision | Rationale | Date |
|----------|-----------|------|
| 采用增量插入方式（Phase 3-8 逐节编写） | 便于逐步验证，降低一次性插入的风险 | 2026-06-09 |

## Notes

- Phase 6 是 P2 优先级，但用户明确要求先执行"工具任务"
- 完成后需提交 git commit: `feat(devkit): Phase 6 自定义工具开发体系文档`
- 后续还有 Phase 7（P0）、Phase 8-9（P1）、Phase 10（P3）待完成
