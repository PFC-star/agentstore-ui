# policy.yaml

权限统一配置在 `trismind/policy.yaml`，Node 不拥有私有 policy 文件。所有 Node 共享项目级策略。

```yaml
permissions:
  tools:
    local: ask
    mcp: ask
  network:
    enabled: false
  filesystem:
    project_write: ask
    workspace: allow
```

`permissions` 的叶子值使用统一裁决词：

| 值 | 含义 |
|---|---|
| `allow` | 直接允许 |
| `ask` | 执行前确认 |
| `deny` | 拒绝 |

`permissions.network.enabled` 是布尔开关，不是裁决值。

字段说明：

| 字段 | 说明 |
|---|---|
| `permissions.tools.local` | 本地 Tool 调用策略 |
| `permissions.tools.mcp` | MCP Tool 调用策略 |
| `permissions.network.enabled` | 是否允许网络访问 |
| `permissions.filesystem.project_write` | 写项目文件的策略 |
| `permissions.filesystem.workspace` | 写工作区的策略 |

使用 `policy list` 查看全部 key，`policy get <key>` 查看单项，`policy set <key> <value>` 修改，`policy validate` 校验整个文件。`set` 会创建缺失的映射层级，但不能把已有标量/列表改成映射；写入前会校验完整 Policy，失败时原文件不变。
