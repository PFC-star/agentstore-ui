---
title: 设计 Agent
description: 写任何资源之前，先把 Agent 的核心功能拆成 Ability 和 Node，并确定每个 Node 需要的 Skill、Tool、Knowledge 和权限。
---

# 设计 Agent

开发之前需要先明确：Agent 解决什么问题，Manager Agent 可以选择哪些 Ability，每个 Ability 包含哪些 Node，每个 Node 需要哪些 Skill、Tool 和 Knowledge，以及项目权限如何设计。本章以旅游攻略生成器为例说明完整过程。

## 3.2.1 定义核心功能

第一步，定义清楚Agent要解决什么问题、给谁用、做什么、不做什么、产出什么。

**旅游攻略生成器**的核心功能：

> 用户描述一次出行计划（目的地、天数、人数、预算、偏好），Agent 生成一份可直接使用的旅游攻略——含逐日行程、预算分项、天气/活动等真实信息，并标注来源。它不做酒店预订、不代付款、不生成行程外内容；信息不足处标"未获取"，不编造。

核心功能写进 `config.yaml` 的 `metadata`，会显示在 Agent 主页上。

> 字段详解见 [config 字段](../resources/config-yaml.md)

## 3.2.2 拆分 Ability 与 Node

核心功能确定后，把它拆成两层：

- **Ability**：Manager Agent 可以选择的业务能力，例如“旅游攻略规划”。Ability 持有自己的 Node，并通过 `ability.yaml` 的 `instructions` 决定如何组织它们。
- **Node**：Ability 内负责一项具体任务的执行单元，例如“需求解析”或“审核”。Node 只属于一个 Ability，不作为项目级平行资源。

### 旅游攻略生成器的拆分

创建一个 `main` Ability，并在其中创建五个 Node：

- `parse_requirements`（需求解析）
- `classify_intent`（意图分类与补问）
- `review`（审核）
- `collect_info`（信息采集）
- `generate_itinerary`（行程生成）

创建方式：

| 命令 | 描述 | 示例 |
|---|---|---|
| `ability` | 选择或创建 Ability | `ability` |
| `node` | 在当前 Ability 中选择或创建 Node | `node` |
| `new <name>` | 在当前页新建一条资源 | `new intent_recognition` |

资源文件的具体配置方式见：

> - Ability → [abilities/<name>/ability.yaml](../resources/ability-yaml.md)
> - Node → [abilities/<ability-name>/nodes/<name>/node.yaml](../resources/node-yaml.md)

## 3.2.3 资源拆解

拆完后，给每个 Node 拆解所需的 Knowledge、Skill、Tool 和 Instructions 等资源。

- **Manager Agent 有自己的项目级 Instructions**（`instructions/system.md`）。
- **知识库、skill、tool等都是统一定义，主Agent和node 均可使用**。
- **每个 node 通过配置 node.yaml 的方式引用知识库、skill、tool 等项目级资源**。


Node 的角色、输入和完成标准统一写在一个 `node.yaml` 中：

| 文件 | 作用 |
|---|---|
| `instructions` | 角色与职责：这个 Node 是谁、做什么、遵守什么 |
| `requirements` | 执行前必须获得或确认的输入 |
| `dod` | 满足哪些条件才算完成 |

### 知识库

攻略生成器需要三个知识库：

| 知识库 | 内容与用途 |
|---|---|
| `rules`（规则约束） | 审核用：信息不编造、来源必标注、矛盾要打回 |
| `guides`（攻略库） | 景点、交通、天气等真实素材，采集时用 |
| `templates`（模板示例） | 好攻略的样式，生成时参考 |

> 知识库怎么建、怎么配检索 → [knowledge 资源页](../resources/retrieval-yaml.md)

### 每个 node 的资源清单

| Node | skill | tool | 知识库 | system（职责） | requirements（收集信息） | dod（结束条件） |
|---|---|---|---|---|---|---|
| `parse_requirements` | `parse` | — | — | 从用户描述中抽取目的地、天数、人数、预算、偏好，结构化输出 | 用户出行描述 | 目的地/天数/人数/预算已抽取；缺失字段标"未提供"，不猜值 |
| `classify_intent` | `intent` | — | — | 判断本次输入是新增行程、追问细节还是修改行程 | 用户输入 + 已抽取的行程要素 | 意图已归类；信息不足时已生成补问清单 |
| `review` | `review` | `verify` | `rules` | 对行程内容做事实与自洽校验，输出通过或驳回 | 待审内容 + 来源标注 | 逐条给出通过/驳回；驳回项附原因与修改建议 |
| `collect_info` | `collect` | `weather_query`、`activity_query` | `guides` | 按目的地与日期采集天气、活动、交通、住宿，登记来源 | 目的地、出行日期 | 四类信息已采集；每条附来源与获取日期；缺失项标 `information_gap` |
| `generate_itinerary` | `plan` | — | `templates` | 把素材编排成逐日行程，含预算分项与备选方案 | collect_info 的素材包 + 用户偏好 | 逐日行程已排；预算已分项；至少一个备选方案 |

资源创建方式：

| 命令 | 描述 |
|---|---|
| `skill` | 进入 skill 页 |
| `tool` | 进入 tool 页 |
| `knowledge` | 进入 knowledge 页 |

进入后 `new <name>` 新建，如 `new parse`、`new weather_query`、`new rules`。

资源建好后，在 Node 的 `node.yaml` 中声明要引用的 Tool、Skill 和 Knowledge：

```yaml
# abilities/main/nodes/generate_itinerary/node.yaml
tools:
  - verify
skills:
  - review
knowledge:
  - rules
```

各类资源的具体配置见 [资源页总目录](../resources/index.md)

### 完善 Manager Agent 的 Instructions

资源确定后，编写 Manager Agent 的 `instructions/system.md`：说明角色、行为准则，以及哪类请求应选择哪个 Ability。Manager Agent 只选择 Ability，不直接编排 Ability 内部的 Node。

配置修改示例：进入项目后使用 `config` 打开配置页，再执行 `set metadata.description "旅行规划助手"`；也可以直接执行 `config set metadata.description "旅行规划助手"`。

> Manager Agent 的项目级指令怎么写 → [Instructions 资源页](../resources/instructions.md)

## 3.2.4 权限与红线设计

权限统一在 `trismind/policy.yaml` 中配置：`default` 处理未单独声明的操作，`capabilities` 控制能力，`network` 控制可访问和禁止访问的主机。裁决值为 `allow`、`user_confirm`、`deny` 和 `auto`；使用 `auto` 时由平台根据操作风险和运行环境决定最终裁决。

攻略生成器的规则示例：

```yaml
capabilities:
  workspace.delete: deny          # 禁止删除工作区文件
  external.delete: deny           # 禁止删除外部资源
  sandbox.execute: deny           # 不使用沙箱执行
  workspace.write: user_confirm   # 写行程产物需确认
  web.read: user_confirm          # 查天气或活动前向用户确认
```

> policy.yaml 字段 → [policy-yaml](../resources/policy-yaml.md)

---

至此，设计 Agent 的核心流程就完成了。

下一步：

- [3.4 调试与运行](3-4-debug-and-run.md)
- [3.5 校验、打包与发布](3-5-validate-build-publish.md)

> 命令详解见 [第 4 章 CLI 命令](../cli/4-5-resource-commands.md)，资源字段见 [资源页总目录](../resources/index.md)
