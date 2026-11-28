# ability.yaml

Ability 是 Manager Agent 可以选择的一类完整能力，例如“生成旅游攻略”或“审核合同”。Manager Agent 根据用户请求和 Ability 的 `description` 选择合适的 Ability，但不会直接选择其中的 Node。

每个 Ability 都有自己的 `ability.yaml` 和 `nodes/` 目录。`ability.yaml` 登记这个 Ability 能处理什么任务、包含哪些 Node，以及应怎样根据任务上下文选择和调用这些 Node。

文件位置：`abilities/<ability-name>/ability.yaml`

## 创建后的配置

使用 CLI 创建 `guide_review` 后，会生成 `abilities/guide_review/ability.yaml`。新建时还没有 Node，因此 `nodes` 为空，也不设置 `entry`：

```yaml
name: guide_review
description: guide_review
nodes: []
instructions: ""
```

创建后，您需要把 `description` 改成 Manager Agent 可以据此判断适用场景的说明。添加 Node 后，把它登记到 `nodes`；如果希望固定首个调用的 Node，再设置可选的 `entry`。具体命令见 [Ability 命令](../cli/4-5-resource-commands.md#ability)。

## 完整示例

下面是旅游攻略 Agent 的主 Ability。Manager Agent 选择它之后，先从 `classify_intent` 开始；后续调用哪些 Node，由 Ability 根据用户请求、当前信息和 `instructions` 中的规则决定。

```yaml
name: main
description: 根据用户需求解析、采集、生成并审核旅游攻略。
entry: classify_intent

nodes:
  - name: classify_intent
    description: 判断本轮输入是新增行程、追问细节还是修改行程，并生成补问清单。
  - name: parse_requirements
    description: 从用户描述中抽取目的地、天数、人数、预算与偏好，结构化输出。
  - name: collect_info
    description: 按目的地与日期采集天气、活动、交通与住宿信息，登记来源。
  - name: generate_itinerary
    description: 把素材编排成逐日行程，包含预算分项与备选方案。
  - name: review
    description: 对行程内容做事实、来源与自洽校验，输出通过或驳回。

instructions: |
  # 旅游攻略规划

  这个 Ability 处理完整的旅游攻略需求。

  1. 先调用 classify_intent 判断用户是在创建、追问还是修改行程。
  2. 需要创建或重做行程时，调用 parse_requirements 提取目的地、日期、人数、预算和偏好。
  3. 必要信息不足时，先生成一次性补问清单。
  4. 信息完整后调用 collect_info 采集带来源的天气、活动、交通和住宿信息。
  5. 调用 generate_itinerary 生成逐日安排、预算分项和备选方案。
  6. 最后调用 review；审核驳回时，根据原因返回对应 Node 修正。

  不代替用户预订、付款或执行行程外操作。无法验证的信息必须明确标记，不能编造。
```

## 配置结构

`ability.yaml` 包含以下字段：

| 字段 | 类型 | 是否必填 | 说明 |
|---|---|---:|---|
| [`name`](#名称) | string | 是 | Ability 的唯一名称，与目录名相同 |
| [`description`](#用途说明) | string | 是 | 供 Manager Agent 判断何时选择这个 Ability |
| [`entry`](#入口-node) | string | 否 | 可选的首个调用 Node 名称 |
| [`nodes`](#node-清单) | list | 是 | 当前 Ability 拥有并可以调用的 Node |
| [`instructions`](#执行规则) | string | 是 | Ability 选择、调用和组合 Node 时遵循的规则 |

## 名称

`name` 是 Ability 在项目中的唯一名称，也用于目录名和 CLI 命令。例如：

```yaml
name: main
```

名称必须以小写英文字母开头，后面只能使用小写英文字母、数字和下划线。`main`、`travel_plan` 和 `review2` 是有效名称；`Travel Plan`、`travel-plan` 和 `travel.plan` 无效。

配置中的 `name` 必须与目录名一致。例如，文件位于 `abilities/travel_plan/ability.yaml` 时，名称必须是 `travel_plan`。项目中的不同 Ability 不能使用相同名称。

## 用途说明

`description` 告诉 Manager Agent 这个 Ability 能解决什么问题。Manager Agent 会结合用户请求阅读所有 Ability 的说明，再选择最合适的一项。

说明应写清任务类型、主要输入和主要结果，不要只重复名称。例如，“根据目的地、日期、人数和偏好生成逐日旅游攻略”比“旅游能力”更容易正确选择。

## 入口 Node

`entry` 可选。填写时，它表示 Manager Agent 选中这个 Ability 后首先调用的 Node：

```yaml
entry: classify_intent
```

填写的 `entry` 必须引用 `nodes` 中已经登记的名称，并且对应的 `nodes/<name>/node.yaml` 必须存在。未填写时，Ability 根据用户请求、当前上下文和 `instructions` 选择最合适的首个 Node。

入口只决定第一步，不会把 Ability 固定成一条线性流程。入口 Node 返回结果后，Ability 根据 `instructions`、用户请求和当前上下文决定是否调用其它 Node，以及调用顺序。

## Node 清单

`nodes` 登记当前 Ability 拥有的 Node。每一项包含名称和职责说明：

```yaml
nodes:
  - name: collect_info
    description: 按目的地与日期采集天气、活动、交通与住宿信息，登记来源。
```

| 字段 | 类型 | 是否必填 | 说明 |
|---|---|---:|---|
| [`nodes[].name`](#node-清单) | string | 是 | Node 名称，与 `nodes/<name>/` 目录名相同 |
| [`nodes[].description`](#node-清单) | string | 是 | 说明这个 Node 负责什么，以及它会产出什么结果 |

Node 名称遵循与 Ability 相同的字符规则，但只需要在当前 Ability 内唯一。不同 Ability 可以拥有同名 Node。`description` 应保持单一、明确，让 Ability 能根据当前任务判断是否需要调用它。

只在清单中写入当前 Ability 自己的 Node。Ability 不能直接登记或调用其它 Ability 目录中的 Node。

## 执行规则

`instructions` 说明这个 Ability 应怎样完成任务。它由 Ability 使用，不是 Manager Agent 的项目级 Instructions，也不是某个 Node 自身的执行说明。

建议写清以下内容：

- 哪些情况需要调用哪些 Node；
- 信息不足时怎样补充；
- Node 之间需要传递哪些结果；
- 检查失败或工具不可用时怎样处理；
- 这个 Ability 不应执行哪些操作。

`instructions` 可以规定常用顺序，但应保留根据上下文跳过、重复或返回某个 Node 的空间。每个 Node 自己的输入、执行要求和完成条件写在对应的 [`node.yaml`](node-yaml.md) 中。

## 编辑和校验

您可以使用 IDE 编辑完整的 `abilities/<name>/ability.yaml`。在 `Ability(<name>) ▸` 中可以创建、列出、切换和删除 Ability，也可以进入该 Ability 的 Node 管理页面。完整操作方法见 [Ability 命令](../cli/4-5-resource-commands.md#ability)。

修改后执行 `validate`；校验会检查：

- 必填字段和字段类型是否正确；
- Ability 名称是否有效并与目录名一致；
- 可选的 `entry` 是否引用清单中存在的 Node；
- Node 名称是否有效、是否重复，并与各自目录一致；
- 清单中引用的 Node 文件是否存在。
