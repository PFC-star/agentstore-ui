# CLI 4.1–4.5 规范差异审计计划

## Goal
以 `docs/cli/4-1` 至 `4-5` 为权威基线，全面盘点当前原型的缺失、偏差与额外实现，并补充文档未细化但“真正可用原型”必需的交互和逻辑，形成按章节组织、可直接实施的详细 diff。

## Current Phase
Complete

## Phases

### Phase 1: 建立基线与项目定位
- [x] 明确用户目标和输出结构
- [x] 读取仓库指导、项目入口与测试方式
- [x] 提取 4.1–4.5 全部可验证需求
- **Status:** complete

### Phase 2: 盘点当前原型
- [x] 定位命令系统实现与 UI 入口
- [x] 盘点 shell/common/project/resource 命令现状
- [x] 盘点状态、错误处理、持久化与测试
- **Status:** complete

### Phase 3: 逐项映射与统计
- [x] 建立 文档要求 ↔ 当前实现 映射
- [x] 分类为已实现/部分实现/未实现/有出入/原型额外项
- [x] 统计章节与整体差异
- **Status:** complete

### Phase 4: 可用性补充设计
- [x] 补全文档未细化但可用原型必需的逻辑
- [x] 标注依赖、验收标准与实施优先级
- [x] 区分“文档要求”和“建议补充”
- **Status:** complete

### Phase 5: 核验与交付
- [x] 复核引用路径与行号
- [x] 确认统计口径一致
- [x] 输出按 4.1–4.5 分节的详细 diff
- **Status:** complete

## Key Questions
1. 原型的权威实现入口、命令注册表、状态层和模拟数据分别在哪里？
2. 文档中的每个命令、别名、参数、状态转换和输出是否有对应实现？
3. 哪些只是视觉展示/硬编码 mock，而非可交互闭环？
4. 达到真正可用原型还缺哪些基础设施、边界处理和一致性规则？
5. 如何给每个差异定义明确的实施内容和验收标准？

## Decisions Made
| Decision | Rationale |
|---|---|
| 本次仅分析，不修改产品代码 | 用户要求先统计并做详细 diff |
| 按 4.1–4.5 分节输出 | 用户明确要求最好按小节组织 |
| 将文档差异与专家补充严格分栏 | 避免把推断误写成文档要求 |
| 以可观察行为为比较单位 | 便于统计、实施和验收 |

## Errors Encountered
| Error | Attempt | Resolution |
|---|---:|---|
| `/Users/amstroy/Downloads/agentstore-ui/CLAUDE.md` 不存在 | 1 | 通过只读 `git show HEAD:CLAUDE.md` 了解历史指导；不还原用户删除 |
| `python -m unittest discover -s devkit/tests -v` 从 `/Users/amstroy` 执行导致 start directory 不可导入 | 1 | 改用绝对 `-s` 和 `-t` 路径，31 个契约测试通过 |
| 当前 Python 环境缺少 `pytest` | 1 | 不安装新依赖、不污染环境；通过源码测试清单和现有 unittest 契约测试评估覆盖 |
| `notify_when_idle` 不支持 subagent | 1 | 依赖系统自动任务通知，不再订阅或轮询 |
| 更新报告统计表时 exact replacement 因一句文本差异未匹配 | 1 | 重新读取报告顶部并使用精确文本完成替换；未重复原调用 |

## Notes
- 每两次查看/搜索后立即更新 `findings.md`。
- 所有结论尽量引用文件与行号。
- 最终差异项必须包含：状态、证据、影响、要实现内容、验收标准、优先级。
