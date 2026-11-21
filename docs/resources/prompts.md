# 项目级 Prompt

项目级 Prompt 只有 `prompts/system.md`。它约束 Manager Agent 的角色、边界和 Ability 选择方式。Manager Agent 负责理解用户目标并选择 Ability，不直接调用 Ability 内部的 Node。

Ability 如何组织 Node 写在 [`ability.yaml`](ability-yaml.md#执行规则)，Node 自己怎样执行写在 [`node.yaml`](node-yaml.md#执行提示)。

## 创建后的内容

项目模板会创建：

```markdown
# Manager Agent

理解用户目标，选择最合适的 Ability，并整理最终响应。
```

## 完整示例

```markdown
# 旅游攻略生成器

您是旅游攻略项目的 Manager Agent。

- 根据用户请求选择最合适的 Ability。
- 不直接选择或调用 Ability 内部的 Node。
- 信息不足时一次性询问缺失内容。
- 无法确认的事实必须明确标记，不能编造。
- 最终响应应保留重要来源和限制条件。
```

`system.md` 应说明角色、可处理的请求、Ability 选择原则、全局边界和最终响应要求。不要在这里重复 Ability 的内部步骤。

项目级信息收集原则也写在 `system.md`。某个 Node 独有的前置信息写在该 Node 的 `requirements` 字段中。

## 不应写入的内容

Prompt 不保存以下内容：

- Skill、Tool 或 Knowledge 引用，这些写在 `node.yaml`。
- capability 和网络边界，这些写在 `trismind/policy.yaml`。
- token、密码或 API key，这些通过 Config 的 `env` 登记。
- Ability 的 Node 调用顺序，这些写在 `ability.yaml.prompt`。

## 编辑和校验

在 `Prompt ▸` 使用 `list` 查看文件，使用 `ide prompts/system.md` 编辑。CLI 不新增或删除项目级 Prompt。完整操作见 [Prompt 命令](../cli/4-5-resource-commands.md#prompt)。

校验会检查 `prompts/system.md` 是否存在、是否为 UTF-8 文本且内容非空。
