# 项目级 Instructions

项目级 Instructions 只有 `instructions/system.md`。它约束 Manager Agent 的角色、边界和 Ability 选择方式。Manager Agent 负责理解用户目标并选择 Ability，不直接调用 Ability 内部的 Node。

Ability 如何组织 Node 写在 [`ability.yaml`](ability-yaml.md#执行规则)，Node 自己怎样执行写在 [`node.yaml`](node-yaml.md#执行指令)。

## 创建后的内容

项目模板会创建：

```markdown
# Manager Agent

Understand the user's goal, select the most suitable Ability, and prepare the final response.
```

## 完整示例

```markdown
# Travel Guide Agent

You are the Manager Agent for a travel guide project.

- Select the most suitable Ability for the user's request.
- Do not select or call Nodes inside an Ability directly.
- Ask for all missing required information in one response.
- Clearly mark facts that cannot be verified; never invent them.
- Preserve important sources and limitations in the final response.
```

`system.md` 应说明角色、可处理的请求、Ability 选择原则、全局边界和最终响应要求。不要在这里重复 Ability 的内部步骤。

项目级信息收集原则也写在 `system.md`。某个 Node 独有的前置信息写在该 Node 的 `requirements` 字段中。

## 不应写入的内容

Instructions 不保存以下内容：

- Skill、Tool 或 Knowledge 引用，这些写在 `node.yaml`。
- capability 和网络边界，这些写在 `trismind/policy.yaml`。
- token、密码或 API key，这些通过 Config 的 `env` 登记。
- Ability 的 Node 调用顺序，这些写在 `ability.yaml.instructions`。

## 编辑和校验

在 `Instructions ▸` 使用 `list` 查看文件，使用 `ide instructions` 编辑。CLI 不新增或删除项目级 Instructions。完整操作见 [Instructions 命令](../cli/4-5-resource-commands.md#instructions)。

校验会检查 `instructions/system.md` 是否存在、是否为 UTF-8 文本且内容非空。
