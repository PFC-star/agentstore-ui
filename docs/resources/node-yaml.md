# node.yaml

Node 是 Ability 内部负责一项具体任务的执行单元。Manager Agent 只选择 Ability；Ability 再根据 `ability.yaml` 和当前上下文调用自己拥有的 Node。

文件位置：`abilities/<ability-name>/nodes/<node-name>/node.yaml`

## 创建后的配置

使用 CLI 创建 `review` 后，会生成一个只包含当前 Node 的 `node.yaml`：

```yaml
name: review
description: review
instructions: ""
requirements: ""
dod: ""
skills: []
tools: []
knowledge: []
```

创建后，您需要补充职责、执行规则、所需信息和完成条件，再按需填写资源引用。具体命令见 [Node 命令](../cli/4-5-resource-commands.md#node)。

## 完整示例

```yaml
name: collect_info
description: 按目的地与日期采集天气、活动、交通和住宿信息，登记来源。
instructions: |
  你是信息采集 Node。按目的地与日期采集天气、活动、交通和住宿素材。
  每条外部事实必须附来源和获取日期；无法获取的信息标记为 information_gap。
requirements: |
  执行前需要目的地、出行日期或天数，以及用户偏好。
dod: |
  天气、活动、交通和住宿信息均已处理；
  每条外部事实附有来源与获取日期；
  缺失项已明确标记。
skills:
  - collect
tools:
  - weather_query
  - activity_query
knowledge:
  - guides
```

## 配置结构

| 字段 | 类型 | 是否必填 | 说明 |
|---|---|---:|---|
| [`name`](#名称和职责) | string | 是 | Node 名称，与目录名相同 |
| [`description`](#名称和职责) | string | 是 | Node 的单一职责，供 Ability 判断何时调用 |
| [`instructions`](#执行指令) | string | 是 | Node 执行任务时使用的角色、步骤和约束 |
| [`requirements`](#执行前信息) | string | 否 | 执行前必须具备或向用户确认的信息 |
| [`dod`](#完成条件) | string | 否 | Node 返回结果前必须满足的条件 |
| [`skills`](#资源引用) | list[string] | 是 | 项目级 Skill 名称 |
| [`tools`](#资源引用) | list[string] | 是 | 本地 Tool 或 MCP Tool 名称 |
| [`knowledge`](#资源引用) | list[string] | 是 | Knowledge 名称 |

## 名称和职责

`name` 必须以小写英文字母开头，后面只能使用小写英文字母、数字和下划线。它必须与 `nodes/<name>/` 的目录名一致，并且在所属 Ability 内唯一。不同 Ability 可以拥有同名 Node。

`description` 应说明 Node 负责什么以及会产出什么，不要描述整个 Ability。例如，“采集天气、活动和交通信息并保留来源”比“处理旅游攻略”更容易让 Ability 正确选择。

## 执行指令

`instructions` 只约束当前 Node。建议写清输入如何处理、执行步骤、输出格式、不能猜测的内容，以及工具失败时怎样处理。

Ability 的整体调用规则写在 [`ability.yaml`](ability-yaml.md#执行规则)，Manager Agent 的项目级行为写在 [Instructions 文件](instructions.md)。

## 执行前信息

`requirements` 描述 Node 开始执行前必须具备的信息。信息缺失时，Ability 可以据此向用户集中提问。它不是执行步骤，也不用于保存默认值。没有额外要求时可以填写空字符串。

## 完成条件

`dod` 描述 Node 在返回结果前必须满足的检查条件，例如必填输出、来源要求和质量标准。条件未满足时，Node 应继续修正或明确报告无法完成的原因。没有额外完成条件时可以填写空字符串。

## 资源引用

三个列表都使用资源的 `name`：

- `skills` 引用项目 `skills/<name>/SKILL.md`，详见 [Skill](skill-md.md)。
- `tools` 可以引用本地 Tool 名称或已启用的 MCP Tool 名称，详见[本地 Tool](tool-py.md)和 [MCP Tool](mcp-config.md#发现并登记工具)。
- `knowledge` 引用 `knowledge/<name>/retrieval.yaml` 定义的 Knowledge 名称，详见 [Knowledge](retrieval-yaml.md#node-引用)。

没有引用时保留空数组 `[]`。同一列表中不能重复名称。引用不存在、MCP Tool 未启用或资源名称错误时，`validate` 会报告无法解析的引用。

Node 是否为入口只由所属 Ability 的 [`entry`](ability-yaml.md#入口-node) 决定，不在 `node.yaml` 重复配置。

## 编辑和校验

您可以直接编辑 `node.yaml`，也可以从 `Ability(<name>) ▸` 进入 Node 页面后使用 IDE。修改后执行 `validate`，校验名称、字段类型、入口关系和所有资源引用。
