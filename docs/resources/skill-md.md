# SKILL.md

Skill 是项目级的可复用执行方法，例如信息采集流程、审核清单或固定输出规范。多个 Node 可以通过 `skills` 引用同一个 Skill；Skill 不负责选择 Ability，也不单独运行。

文件位置：`skills/<skill-name>/SKILL.md`

## 创建后的目录

执行 `Skill ▸ new collect` 后，CLI 创建：

```text
skills/collect/
├── SKILL.md
├── scripts/
├── references/
├── templates/
└── assets/
```

生成的 `SKILL.md` 包含名称、待补充的说明和正文：

```markdown
---
name: collect
description: Describe what this Skill does and when to use it.
---

# collect

Write the execution steps here.
```

四个附属目录可以保持为空；只有实际需要时才添加文件。创建、列出和删除方式见 [Skill 命令](../cli/4-5-resource-commands.md#skill)。

## 完整示例

```markdown
---
name: collect
description: 采集目的地的天气、活动、交通与住宿素材并登记来源，用于生成行程前的信息收集。
---

# 信息采集

## 输入

需要目的地和出行日期；有用户偏好时一并使用。

## 步骤

1. 查询天气与季节特点。
2. 查询当地活动与开放时间。
3. 整理机场或车站到市区的交通。
4. 给出住宿区域建议。

每条外部信息必须附来源和获取日期。无法获取的信息标记为 `information_gap`。

## 输出

按天气、活动、交通和住宿四部分返回素材清单。
```

## 文件结构

`SKILL.md` 由 YAML frontmatter 和 Markdown 正文组成。frontmatter 必须位于文件开头，并由两行 `---` 包围。

| 部分 | 是否必填 | 说明 |
|---|---:|---|
| [`name`](#名称) | 是 | Skill 名称，与目录名相同 |
| [`description`](#说明和正文) | 是 | 说明 Skill 做什么以及何时使用 |
| [Markdown 正文](#说明和正文) | 是 | Agent 执行该方法时遵循的步骤和要求 |

## 名称

名称必须以小写英文字母开头，后面只能使用小写英文字母、数字和下划线。目录 `skills/collect/`、frontmatter 中的 `name: collect` 和 Node 中的 `skills: [collect]` 必须一致。

Skill 名称在项目内唯一。不要另外添加 `id` 或版本字段。

## 说明和正文

`description` 用于帮助 Node 和运行时理解 Skill 的用途，应同时回答“做什么”和“什么时候使用”。详细步骤不要塞进说明，写在正文中。

正文应让第一次执行该任务的 Agent 能独立完成工作。通常包括输入、步骤、输出、质量要求和失败处理。涉及外部事实时，应说明来源要求；信息不足时，应说明是提问、跳过还是报告缺口。

## 资源目录

| 目录 | 适用内容 |
|---|---|
| [`scripts/`](#资源目录) | 可重复运行的确定性脚本；正文应说明参数、输出和失败处理 |
| [`references/`](#资源目录) | 较长的规范、字段说明和参考材料 |
| [`templates/`](#资源目录) | 报告、表格、代码或其它输出模板 |
| [`assets/`](#资源目录) | 图片、样式和其它非文本资源 |

正文中的相对路径以 Skill 目录为起点，例如 `references/source-quality.md`。不要引用个人机器上的绝对路径，也不要在 Skill 中保存 token、密码或 API key。

## Node 引用

Node 在 `node.yaml` 的 `skills` 列表中填写 Skill 名称：

```yaml
skills:
  - collect
```

引用规则和空数组写法见 [Node 的资源引用](node-yaml.md#资源引用)。

## 编辑和校验

CLI 负责创建、列出、删除和校验 Skill；`SKILL.md` 正文及附属文件使用 IDE 编辑。校验会检查 frontmatter、名称与目录是否一致，以及 Node 引用是否有效。
