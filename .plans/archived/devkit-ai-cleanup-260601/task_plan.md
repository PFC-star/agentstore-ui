# DevKit 交互设计 v0.4 AI 辅助内容清理

## 目标
清理 `项目管理/devkit产品交互设计.md` 中残留的 AI 辅助内容，使全文与 v0.4 "完全取消 AI 辅助"决定保持一致。

## 范围（文档当前未清理点）
- §0 修订对比表中 v0.3 那一栏的"AI 单档"描述仍在（保留，作为对比）
- §2.1 Topbar 模板带 `AI:--` 字段
- §20.3 命令清单仍有 `/ai /apply /apply --review /discard` 和 `/submit --ai`
- §20.4 `/tasks` 说明仍是"AI 拆出的任务清单"
- §22 关键约束第 3 条仍写"AI 改文件前必须有可见摘要"
- 附录 C 仍写 `黄  ... / PLAN mode`
- §23 J1/J2 旅程整段建立在 AI 提案/`/apply` 之上
- 修订记录"AI 单档 → 四档"措辞不准确

## 阶段

### Phase 1：小修补（非旅程） — complete
- [x] §2.1 Topbar 示意去 `· AI:--`
- [x] §20.3 命令清单删除 AI 命令组与 `/submit --ai`
- [x] §20.4 `/tasks` 改为非 AI 说明，或删除
- [x] §22 关键约束删除第 3 条（AI 摘要要求）
- [x] 附录 C 颜色表去 PLAN mode 引用
- [x] 修订记录 v0.4 那条把"AI 单档 → 四档"改为"AI 单档 → 完全取消"

### Phase 2：§23 J1 旅程重写 — complete
- 把 `?design`、`?generate all`、`?fix`、`/ai`、`/apply`、AI proposal 全部替换为：
  - 开发者用 `/edit` 或 IDE 直接编辑 agent.yaml / skill / tool / prompt
  - `/skill new` `/tool new` `/prompt new` 用模板生成骨架
  - `/doctor` 自检报错后开发者自己改
  - 测试失败由开发者自己改（不是 `?fix`）
- 保留：安装、登录、`/new`、`/doctor`、`/run`、`/test`、`/test new`、MCP 添加+鉴权+approval、`/diff`、`/submit`、`/review`

### Phase 3：§23 J2 旅程重写 — complete
- 反馈收到后开发者自己用 `/edit` 修，不是 `/review fix N` AI 修
- 离线场景不再提"本地小模型"，改为"离线下仍可 `/edit` `/test` `/run`"
- 去掉 `/rewind` 关于 AI 顺手改错文件的剧情（开发者手动改不会有这种问题），改为"开发者改错保存后想回滚到上次 `/test` 通过点"
- 保留：审核反馈结构、网络中断/恢复、`/ide`、`/resume`、`/diff --since=submit`、`/submit --bump patch`、`/review --watch`

### Phase 4：核查 — complete
- grep 全文确认 `?design`、`?generate`、`?fix`、`/ai`、`ai.proposal`、`ai.reasoning`、`AI:` 等无残留
- 复读 §0、§1.3、§10、§22 保证一致

## 决策
- 不删除 §23 旅程整章：用户明确说"旅程中都是开发者自己编辑即可"，意思是把旅程改写成开发者手动编辑，不是删掉旅程
- 不动 §3.1 关于"取消 PLAN 模式"的说明（那是模式系统的历史背景，需要保留）
- §20.3 标题"开发辅助"保留，但内容收紧为骨架生成、本地校验、MCP 管理
