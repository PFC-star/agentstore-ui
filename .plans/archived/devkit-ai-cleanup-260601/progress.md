# 进度

## 2026-06-01 完成

所有 AI 辅助残留已清除。文档现在与"完全取消 AI 辅助"决定一致。

### 已修改点

**小修补（Phase 1）**：
- §2.1 Topbar 模板示意：去掉 v0.3 残留的 `AI:--` 字段示意
- §20.3 命令清单：删除 `/ai /apply /apply --review /discard` 整组；删除 `/submit --ai`；标题"开发辅助"下加注释说明 DevKit 不提供 AI 改文件
- §20.4：删除 `/tasks` 行（原说明是"AI 拆出的任务清单"）
- §22 关键约束：删除原第 3 条"AI 改文件前必须有可见摘要"，后面编号递补；新第 3 条改为"DevKit 不写业务文件"约束
- 附录 C 色彩规范：`黄` 行说明从 "PLAN mode" 改为 "plan:editable 档"
- 修订记录 v0.4 条目：把"AI 单档 → 四档"改为"完全取消 AI 辅助开发能力"

**§23 J1 旅程重写（Phase 2）**：
- 步骤 3 末尾 Suggested：`?design` → `/help schema agent`
- 步骤 4：原"AI 辅助设计 agent.yaml（自然语言 → YAML）"整段改为"手写 agent.yaml（/edit）"
- 步骤 5：原"批量生成（`?generate all`）"改为"用模板生成 skill / tool / prompt 骨架"——逐个 `/skill new` `/tool new` `/prompt new` + `/edit` 手编
- 步骤 6 timeout 补丁：原 `?给 url_fetcher 加上 15 秒超时` 改为 `/edit tools/url_fetcher.tool.yaml`
- 步骤 10 失败 Suggested：去 `?fix` 引导，改为 `/edit` + `T` 打开 trace
- 步骤 11：原"AI 修复测试失败"改为"手动修复测试失败"

**§23 J2 旅程重写（Phase 3）**：
- 步骤 1 反馈引导：删除 `/review fix [N]` `all-blockers` 这种 AI 自动修选项，改为 `/edit <file>` 手动修
- 步骤 2：原"让 AI 修第一个 blocker"改为"手动修第一个 blocker"，AI 提案体改为开发者用 `/edit` 修 tool yaml + policy
- 步骤 3 离线说明：去掉"AI（小模型本地推理）"、"AI 大模型云端推理"措辞
- 步骤 5：原"AI 修 blocker [2]（columns 顺序，离线 → 本地小模型）"改为"手动修 blocker [2]（columns 顺序）"
- 步骤 7：原"AI 顺手改错文件 → /rewind 回滚"改为"开发者在 IDE 误改了另一个 tab → /rewind 回滚"；rewind list 的动作名从 `apply` 改为 `edit`
- 步骤 9：网络恢复提示去掉"离线期间被推迟的动作 / 无需 retry"AI 相关措辞

### Phase 4 核查
- `grep -E "ai\.proposal|ai\.reasoning|/apply|\?fix|\?design|\?generate|/review fix|AI:--|本地小模型|让 AI"` 全文无匹配
- §0、§1.3、§3.1、§3.2、§3.3、§10、§22 内部声明一致
- 修订记录措辞与全文一致

### 残留的 "AI" 文字
仅 2 处，均为"声明不做 AI"的反向陈述，刻意保留：
- §1.3 不做条目第 4 条
- §10 章节首段
