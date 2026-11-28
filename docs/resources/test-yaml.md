# 测试用例【待对齐后完善】

项目测试用例位于 `test/<name>.test.yaml`，用于给 Agent 输入一段请求，并检查最终输出是否包含预期内容。测试文件描述“输入什么、检查什么”；运行、历史记录和删除由 Test CLI 管理。

## 创建后的配置

执行 `Test ▸ new tokyo_route` 后生成：

```yaml
id: tokyo_route
name: tokyo_route
input: hello
expect_contains: hello
```

创建后应把 `name`、`input` 和断言改成真实场景。操作方式见 [Test 命令](../cli/4-5-resource-commands.md#test待对齐后完善)。

## 完整示例

```yaml
id: basic_travel_guide
name: 旅游攻略包含逐日安排
input: 计划一次东京三日游，2 人，预算 8000 元，偏好美食和城市漫步。
expect_contains:
  - Day 1
  - 东京
```

## 字段说明

| 字段 | 类型 | 是否必填 | 说明 |
|---|---|---:|---|
| [`id`](#用例标识) | string | 是 | 用例 ID，与文件名中的 `<name>` 相同 |
| [`name`](#用例标识) | string | 是 | 列表和运行记录中显示的可读名称 |
| [`input`](#输入) | string | 是 | 发送给 Agent 的用户输入 |
| [`expect_contains`](#结果断言) | string 或 list[string] | 是 | 最终输出必须包含的文本 |

## 用例标识

`id` 必须以小写英文字母开头，后面只能使用小写英文字母、数字和下划线。例如文件 `test/basic_travel_guide.test.yaml` 必须填写 `id: basic_travel_guide`。

`name` 可以使用中文和空格。它只用于显示，不参与资源引用。

## 输入

`input` 是测试运行时发送给 Agent 的完整用户请求。它必须是非空字符串；需要多行输入时使用 YAML 的 `|` 块格式。

## 结果断言

`expect_contains` 可以是一个字符串，也可以是字符串列表。列表中的每项都必须出现在实际输出中，测试才会通过。断言应检查稳定、重要的结果，避免依赖容易变化的完整措辞。

## 资源和运行环境

当前测试格式验证项目最终输出，不在文件中直接指定 Ability、Node 或 Tool，也不定义 fixture 或 mock。运行时使用项目当前的 Config、Prompt、Policy 和全部有效资源；缺失引用会先由 `validate` 报告。

运行记录保存在 `.trismind/test-results/`，不写回测试 YAML，不作为项目资源进入构建包。删除用例时会同时删除该用例的本地运行记录。

## 编辑和校验

CLI 创建、列出、运行和删除测试；用例字段通过 IDE 编辑。校验会检查必填字段、ID 与文件名是否一致，以及至少存在一项受支持的输出断言。
