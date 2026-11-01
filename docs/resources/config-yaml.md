# config.yaml

入口文件为 `trismind/config.yaml`。`metadata` 是项目名片与版本信息，`runtime` 保存运行默认值，`variables` 供 Prompt 模板和测试引用。

```yaml
metadata:
  name: travel-guide-agent
  description: 按目的地与偏好生成可执行的逐日行程
  version: 0.2.0
runtime:
  default_ability: guide_planning
  default_model: normal
variables:
  default_destination: 东京
  default_days: 3
  default_travelers: 2
  default_budget: 8000 CNY
```

字段说明：

| 字段 | 说明 |
|---|---|
| `metadata.name` | 项目标识；不能包含 `/`、`\` 或 `..` |
| `metadata.description` | 项目说明，提交商店时必填 |
| `metadata.version` | `x.y.z` 语义版本；`build`/`submit` 使用 |
| `runtime.default_ability` | 默认 Ability id |
| `runtime.default_model` | 默认模型档位 |
| `variables.*` | Prompt 模板和测试可引用的变量 |

`metadata.version` 由 `submit` 在远端接受后更新；直接 `config set metadata.version ...` 只改本地值。

使用 `config list/get/set/validate` 管理字段。`set` 不会删除字段；删除字段请用 `ide trismind/config.yaml` 显式编辑。
