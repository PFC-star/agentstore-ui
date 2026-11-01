# workflow 文件

Workflow 使用扁平路径 `workflows/<id>.yaml`，按顺序引用已有 Node。

```yaml
id: trip_research
name: Trip Research
description: Research a trip
version: 0.1.0
budget:
  max_tokens: 20000
  max_cost: 2.0
steps:
  - name: gather
    node_ref: gather_context
specialized:
  enabled: false
```

使用 `workflow validate` 校验 Node 引用和线性结构。
