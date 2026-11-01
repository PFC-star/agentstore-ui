# node.yaml

Node 源文件位于 `abilities/<ability_id>/nodes/<id>/node.yaml`，只声明 Node 本身和对项目级资源的引用。

```yaml
id: collect_info
name: Collect information
description: Ask for destination, dates, budget and preferences.
prompt: prompt.md
requirements: requirements.md
dod: dod.md
skills: [plan_itinerary]
tools: [weather_query]
knowledge: [travel_guides]
```

必备文件：

| 文件 | 说明 |
|---|---|
| `node.yaml` | Node 定义 |
| `prompt.md` | 执行提示 |
| `description.md` | 供 Ability 判断何时调用 |

可选文件：

| 文件 | 说明 |
|---|---|
| `requirements.md` | 执行前需要向用户确认的信息 |
| `dod.md` | 完成条件 |

`node.yaml` 中的 `requirements`/`dod` 只应在对应文件存在时声明。`skills`、`tools`、`knowledge` 引用项目级资源 id。

使用 `node list/switch/validate/delete` 管理。Node 只能从所属 Ability 进入。
