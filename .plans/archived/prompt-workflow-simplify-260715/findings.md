# Findings & Decisions

## Requirements
- 用户认为当前文档太复杂、理解成本高。
- 固定 Workflow 和灵活 Workflow 的节点应通用；Node 只定义一次，两个 Workflow 都可调用。
- 即使模型在灵活编排中想调用固定 Workflow 内部的某个 Node，也应支持。
- DoD、专业术语、开发者目录和定义文件字段必须写清楚。
- 保留完整主流程，但规则不必过度复杂。
- Gate Node 分为模型判断 `model_gate` 和代码判断 `code_gate`。
- 灵活 Workflow 由软定义和硬定义共同组成：软定义类似 Prompt，描述编排方法；硬定义表达必须遵守的结构规则。
- 固定 Workflow 只是 Workflow Instance 中的一种 Node，与 Agent/Tool/Gate/Human Node 一起被编排和执行。
- Workflow Instance 在执行过程中允许由核心节点提出并提交修改。
- Node Definition 需要说明什么时候调用、产生什么 Artifact，以及向核心节点返回什么 Node Report。

## Research Findings
- 现有主文档约 1992 行，包含大量高级 Patch、失效传播、预算和测试细节；需要把基础解释前置，把高级能力降为可选扩展。
- 现有文档已存在 Node Definition、Fixed/Adaptive Workflow、Task Report、Artifact 等对象，但共享 Node Registry 的边界没有用最简单的方式讲清楚。

## Design Direction
```text
Node Registry（定义一次）
  ├── Fixed Workflow 引用 Node
  └── Flexible Workflow / LLM Planner 引用 Node
```

DoD 采用“节点完成标准”和“整个任务完成标准”两层：

- Node DoD：该 Node 输出什么，才算完成。
- Workflow DoD：最终交付什么，才算整个任务完成。

## Revised Core Model
```text
Soft Definition（编排 Prompt / 方法）
+ Hard Definition（允许节点 / 必经节点 / 顺序底线）
→ Core Planner 生成 Workflow Instance
→ Instance 包含 Agent / Tool / Model Gate / Code Gate / Human / Fixed Workflow Node
→ Engine 执行 Node
→ Node Report + Artifact 返回核心节点
→ 核心节点按新结果修改 Workflow Instance
→ DoD 满足后交付
```

## Delivery Findings
- 主文档由 1992 行详细稿重构为约 1150 行简明稿，词数约减半。
- 固定 Workflow 不再被描述为独立顶层执行链，而是 `workflow` 类型 Node。
- Flexible Workflow 明确拆为软定义 `*.soft.md` 和硬定义 `*.hard.yaml`。
- Gate 明确拆为 Model Gate 与 Code Gate，并进入完整 PPT 执行流程。
- Node 字段补充 `when_to_use`、`report` 和 `dod`，可说明调用逻辑、产物和向核心节点的汇报。
