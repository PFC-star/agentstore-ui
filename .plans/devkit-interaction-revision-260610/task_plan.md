# Task Plan: DevKit 产品交互设计文档修订

**Feature**: devkit-interaction-revision
**Date**: 2026-06-10
**Status**: in_progress

## Goal

根据用户提出的详细修订需求，系统性地修改 `项目管理/devkit产品交互设计.md`，使其成为一个清晰、完善、可演示的产品原型交互设计文档。

**执行模式**: 完整执行所有 10 个 Phase，修改全部需要修订的内容，交付完善、清晰、完整的最终文档。

## Context

- 主要修改目标：`项目管理/devkit产品交互设计.md`（7184行，约45k tokens）
- 参考文档：`项目管理/devkit产品设计文档总纲V2.md`（仅参考产品逻辑/心智，交互方面不参考）
- 定位：这是一个产品原型，通过触发词方式演示产品逻辑

## Phases

### Phase 1: 阅读并理解当前文档结构 ✅ complete

**Goal**: 完整理解交互设计文档的当前内容结构和组织方式

**Tasks**:
- [x] 读取交互设计文档的目录结构和主要章节
- [x] 识别所有需要修改的关键模块
- [x] 记录当前文档的问题点
- [x] 整合用户最新反馈（产品原型已有，重点完善逻辑设计）

**Status**: complete

**Output**:
- 文档共24章 + 附录，7184行
- 已定位所有关键修改模块的章节位置
- 明确修订重点：完善逻辑设计，使文档可作为演示脚本

---

### Phase 2: 权限与鉴权体系重构 ✅ complete

**Goal**: 统一权限控制策略和鉴权操作体验

**Tasks**:
- [x] 删除风险等级作为配置主轴，改为 auto_allow / user_confirm / deny 三级策略
- [x] 明确工具启用不能限制具体参数，参数边界由 Tool schema / 代码 / effective_policy 负责
- [x] 明确 builtin 工具权限开发者不可修改
- [x] 统一 MCP 和 Tool 的鉴权操作体验
- [x] 完善 agent.yaml 自动生成与可编辑部分的界定

**Status**: complete
**Output**:
- 文首术语桥接改为三级策略，不再将 R0-R4 作为交互和配置主轴
- §11.7 policy.yaml 模板、字段说明、场景示例改为 `controls.capabilities` / `overrides`
- §13.1A approval 删除 `permission_decision` OP 残留，改为 `approval.required` / `approval.resolved`

---

### Phase 3: 工具与技能配置重构 ✅ complete

**Goal**: 理清 Tool/Skill 的源码与引用分离，完善配置文件

**Tasks**:
- [x] 重新设计 Tool 分类，统一为 Builtin / Custom / MCP，不再单列"网络相关工具"
- [x] 分离 Tool 源码和 Tool 引用
- [x] 分离 Skill 源码和 Skill 引用
- [x] 补充 skill.yaml 缺失内容（step 步骤等）
- [x] 设计 Tool 的完整项目结构（源文件目录 + 概要文件）
- [x] 设计 Skill 的完整项目结构（scripts, templates, reference, skill.md等）

**Status**: complete
**Output**:
- §11.0 已定义源码与引用分离、完整项目结构、Tool 分类和权限控制边界
- §11.1 / §11.2 / §11.5 已包含 skill.yaml、tool.yaml、agent.yaml 字段和骨架示例

---

### Phase 4: Workspace 属性与权限优化 ✅ complete

**Goal**: 重新设计 Workspace 模式和权限配置

**Tasks**:
- [x] 删除核心 Workspace 章节中的 append/write 模式
- [x] 新增三种模式：versioned / direct / readonly
- [x] 完善 Workspace 权限配置与工作空间属性的冲突提示机制
- [x] 修改路径配置为路径变量（全局变量名）
- [x] 更新 Workspace 核心配置示例

**Status**: complete
**Output**:
- §12.2 / §12.3 已定义 versioned / direct / readonly 及冲突提示
- §12.7 Workspace 操作命令已从 append/write 更新为三档模式
- 仍需在 Phase 10 统一开发者旅程中的旧 `(append)` 示例

---

### Phase 5: 运行与计划模式重构 ✅ complete

**Goal**: 删除独立 plan 命令，合并到 run 参数体系

**Tasks**:
- [x] 删除独立 /plan 命令作为有效命令入口
- [x] 将 plan 相关参数整合到 /run 命令（none, locked, editable）
- [x] 进入 editable plan 模式时自动进入 Kiro 三阶段模式（默认 advanced 档位）
- [x] 设计从 editable plan 退出时的上下文压缩机制
- [x] 新增运行能力档位：auto 模式（自动切换 basic/advanced）

**Status**: complete
**Output**:
- §3.2 删除 `/plan` 切档入口，改为 `/run --plan` 与 `/config set run.default_plan_control`
- §3.2.4 补充 editable 默认 `capability_tier=advanced`
- §3.2.4 补充 `plan_context_summary` 上下文压缩机制
- §20 / §24 命令清单移除 `/plan`，增加 `/run step`、`/run from`、`/run plan-edit`

---

### Phase 6: Prompts 体系完善 ✅ complete

**Goal**: 完善 Prompt 管理指令和分级体系

**Tasks**:
- [x] 新增 /prompt remove, /prompt new 等指令
- [x] 完善 /prompt list 的表格展示（包含分级信息）
- [x] 对齐总纲V2中的完整 Prompt 分级模式
- [x] 评估 /prompt render-preview 的实现可行性
- [x] 明确 Skill 局部提示词的展示策略（不在全局 list 中）

**Status**: complete
**Output**:
- §11.6 改为七层 Prompt 体系
- §11.6.1A `/prompt list` 改为表格展示 L1-L7
- §11.6.7 保留 `/prompt render-preview` 并补充可实现流程
- 明确 Skill/Tool 局部提示词只显示摘要，运行时动态注入

---

### Phase 7: 瀑布流设计完善 ✅ complete

**Goal**: 完善多轮对话的瀑布流设计和触发词体系

**Tasks**:
- [x] 详细设计 prompt_rendered OP 的展示内容
- [x] 修正 skill_call OP（删除 sub_ops，与其他工具调用同级）
- [x] 删除 permission_decision OP
- [x] 简化 user_interaction 和 model_ask OP（通过触发词体现）
- [x] 定义完整的开发者旅程触发词和流程
- [x] 确保本阶段示例继续使用 market-research-agent / AI 编程助手竞品研究案例

**Status**: complete
**Output**:
- §13.1 OP 类型改为 `approval.required` / `user.ask` 等待块
- `prompt_rendered` 展开增加 L4、variables、redaction
- `skill_call` 用 `related_ops` 引用同级工具 OP，不再嵌套 sub_ops
- §13.4 增加产品原型演示触发词表

---

### Phase 8: MCP 指令体系精简与归并 ✅ complete

**Goal**: 将 MCP 相关指令归入 Tool 命令体系

**Tasks**:
- [x] 将 MCP 相关指令移至 /tool mcp 子命令体系
- [x] 保留 /tool mcp add 作为 MCP 添加入口
- [x] 统一 MCP 和普通 Tool 的鉴权操作体验
- [x] 精简当前 MCP 的复杂操作流程

**Status**: complete
**Output**:
- §17 统一为 `/tool mcp ...`
- 全文有效命令引用从 `/mcp ...` 归并为 `/tool mcp ...`
- 开发者旅程 J3 以 `/tool mcp add`、`/tool mcp auth github` 演示统一鉴权与 `user_confirm`

---

### Phase 9: 命令体系优化 ✅ complete

**Goal**: 优化命令参数和作用域定义

**Tasks**:
- [x] 精简 /test 指令参数，补充参数使用说明
- [x] 为 /diff 等展示类命令设计 VSCode 集成（IDE连接时）或终端展示（无IDE时）
- [x] 明确命令作用域分类（全局/进入项目前/进入项目后对话前/对话中）
- [x] 为每个命令标注作用域

**Status**: complete
**Output**:
- §14.2 `/test` 精简为全量、`--failed`、`--case`、`new`
- §23.6 明确 `/diff`：已连 IDE 用 VSCode/Cursor diff，否则终端 Claude Code 风格 diff
- §20 / §24 保持命令作用域分层

---

### Phase 10: 统一项目案例贯穿 ✅ complete

**Goal**: 选择或设计一个统一项目案例，贯穿整个文档

**Tasks**:
- [x] 选择或设计一个完整的项目案例（market-research-agent）
- [x] 将主要演示示例统一改为该项目的不同部分
- [x] 确保案例覆盖主要功能场景
- [x] 按用户补充要求，将完整触发词、Waterfall、user_confirm、Workspace 云端流程写入开发者旅程

**Status**: complete
**Output**:
- §23 重写为可照着演示的端到端脚本
- §23.1 提供演示触发词总表
- §23.3 提供 Run 三阶段、Waterfall 展开、多轮 prompt 的完整演示
- §23.4 提供 MCP 鉴权与 `approval.required` 输入 `d/y` 的完整演示
- §23.5 提供 Workspace 上传、云端下载、手动删除浅色 missing、命令删除不显示的完整演示

---

### Phase 11: 文档验证与交叉检查 ✅ complete

**Goal**: 验证修改后文档的一致性和完整性

**Tasks**:
- [x] 检查所有修改点是否完成
- [x] 验证文档内部引用是否正确
- [x] 确认与总纲V2的语义一致性（仅心智与能力层面）
- [x] 生成修订摘要报告

**Status**: complete
**Output**:
- 已执行全文 `rg` 检查 `/mcp`、`append`、`/plan`、`permission_decision`、`sub_ops`、`user_interaction`
- 残留均为 `.mcp.yaml` 文件名、代码 `.append()`、或“已删除/不再支持”的历史说明语境
- 新增 Workspace 云端状态与命令已覆盖在线/离线、picker、列表、上传、下载和开发者旅程

---

### Phase 12: 开发者旅程重新编排 ✅ complete

**Goal**: 根据用户反馈，将 §23 从偏短的真实路径脚本，改为“命令覆盖型演示脚本”，恢复并重编排此前被压缩掉的注册、登录、项目、Skill/Tool/Prompt、测试、审核、离线、回滚、恢复等操作。

**Tasks**:
- [x] 保留现有精确触发词、Waterfall、`user_confirm`、Workspace 云端演示
- [x] 新增命令覆盖地图，按账号、项目、初始化、Skill、Tool、MCP、Prompt、Run、Workspace、测试发布、恢复收尾分组
- [x] 补回 `/register`、`/login`、`/new`、`/open`、`/delete`、`/close` 等入口与收尾命令
- [x] 补回 `/init`、`/edit`、`/doctor`、`/env` 与手写配置流程
- [x] 补回 Skill / Tool / Prompt 的 new/import/list/validate/test/remove/render-preview 演示
- [x] 补回 `/run --plan none|locked|editable`、`/run step`、`/run from`、`/run plan-edit` 的集中展示
- [x] 补回 `/workspace list/show/new/edit/upload/download/archive/delete/clean` 与 `local/local+cloud/cloud/missing` 四态
- [x] 补回 `/test`、`/test --failed`、`/test --case`、`/test new`、`/diff`、`/submit`、`/review --watch`、离线、`/rewind`、`/resume`、`/compact`

**Status**: complete
**Output**:
- §23 已改为“命令覆盖型演示脚本”
- §23.1-§23.8 是按功能分组的覆盖型旅程
- §23.9-§23.15 保留并顺延原有精确触发词与主演示脚本，供原型精确匹配

---

### Phase 13: Waterfall 与 editable plan 演示细化 ✅ complete

**Goal**: 根据用户反馈，将 §13 已定义的 Waterfall 操作、NORMAL 模式键位、可编辑计划 TUI 操作、命令操作、单步执行和断点续跑完整补入 §23 开发者旅程。

**Tasks**:
- [x] 扩写 §23.6 E 组，覆盖 `none` / `locked` / `editable` 三种 plan 控制下的实际屏幕输出
- [x] 补充 Waterfall OP 折叠/展开、搜索、跳错误、跳 warning、打开 trace、导出、diff、帮助键位
- [x] 补充 `prompt_rendered`、`knowledge_retrieval`、`tool_call`、`skill_call`、`tdc_decision`、`file_write`、`workspace_snapshot`、`run_end` 的展开内容
- [x] 补充 editable plan 的 TUI 操作：`j/k`、`Enter`、`i/a`、`dd`、`p`、`Ctrl+↑/↓`
- [x] 补充 editable plan 的命令操作：`/run plan-add`、`/run plan-del`、`/run plan-move`、`/run plan-edit`、`/run plan-reset`
- [x] 补充计划校验失败、`E` 跳错误 OP、`T` 打开 Trace 的演示
- [x] 补充 `/run step` 单步执行、`/run from` 从指定步骤续跑、`plan.paused` 状态
- [x] 补充运行中命令路由：`/artifacts`、`/diff` 不被当作普通 prompt
- [x] 同步 §23.9 精确触发词表与 §23.11 主演示脚本

**Status**: complete
**Output**:
- §23.6 已成为完整 Run/Waterfall 操作覆盖脚本
- §23.9 触发词表新增 plan 编辑、单步执行、Waterfall 操作触发词
- §23.11 主演示脚本不再跳过可编辑计划操作，改为先编辑/校验/单步/续跑，再展示 Waterfall

---

## Errors Encountered

| Error | Attempt | Resolution |
|-------|---------|------------|
| §23 首次改写过短，删除了太多旧旅程操作 | Phase 10 首版主演示脚本 | Phase 12 将 §23 重编排为命令覆盖型旅程，并保留精确触发词脚本 |
| §23 中 Waterfall 与 editable plan 操作仍不够完整 | Phase 12 覆盖型旅程 | Phase 13 将 §13 已定义操作补入 §23.6 / §23.9 / §23.11 |

## Decisions Made

1. **文档修改策略**：由于文档体积大（7184行），采用分阶段、分模块修改策略
2. **参考文档使用原则**：总纲V2仅用于理解产品逻辑/心智，交互设计完全以交互设计文档自身为准

## Files to Modify

- `项目管理/devkit产品交互设计.md` - 主要修改目标

## Files Created

- `.plans/devkit-interaction-revision-260610/task_plan.md` - 本文件
- `.plans/devkit-interaction-revision-260610/findings.md` - 待创建
- `.plans/devkit-interaction-revision-260610/progress.md` - 待创建
