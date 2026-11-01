# CLI 4.1–4.5 差异审计进度

## 2026-10-25
- 初始化 `.plans/cli-spec-diff-261025/`。
- 明确以五份 CLI 文档为权威基线。
- 明确最终输出按 4.1–4.5 分节，并包含统计、实施内容、验收标准与专家补充。
- 创建详细报告骨架 `.plans/cli-spec-diff-261025/cli-spec-diff.md`。
- 确认当前权威入口为 `原型/devkit/cli.py` / `原型/devkit/` 包；旧版单文件 README 不作为实现基线。
- 发现工作树包含大量用户未提交修改，审计严格基于当前磁盘状态，未触碰这些改动。
- 启动两路只读审计：规范要求提取、当前实现盘点。
- 追加两路章节级直接比对：4.1–4.3 与 4.4–4.5，要求逐项给出实现内容、验收标准、优先级和双边行号证据。
- 完成两轮独立复核并修正：Workspace 实际语义、IDE config 未接线、Prompt alternate route、Workflow delete 残留源文件、Tool/MCP 列表与 schema 缺口等。
- 最终统计：51 个严格语义差异（20 部分实现、8 未实现、19 与文档有出入、4 原型额外项），正文归并为 49 个实施工作包，并补充 12 个跨章节可用性基础项。
- 未修改产品代码，仅新增 `.plans/cli-spec-diff-261025/` 审计工作文件。

## Files Created
- `.plans/cli-spec-diff-261025/task_plan.md`
- `.plans/cli-spec-diff-261025/findings.md`
- `.plans/cli-spec-diff-261025/progress.md`
- `.plans/cli-spec-diff-261025/cli-spec-diff.md`

## Verification Log
- `python -m unittest discover -s /Users/amstroy/Downloads/agentstore-ui/原型/devkit/tests -t /Users/amstroy/Downloads/agentstore-ui/原型 -v`
  - 结果：31/31 个 `test_document_contract` 契约测试通过。
  - 限制：其余测试模块未被 unittest discovery 发现；当前环境无 pytest，未安装新依赖。
- 报告结构校验：`report_structure=ok`。
- 报告无 `待填/TBD/FIXME` 占位；49 个正文工作包，614 行。
- 审计目录是唯一新增路径；原有用户工作树未清理、未还原、未提交。
