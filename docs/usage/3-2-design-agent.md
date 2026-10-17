---
title: 设计 Agent
description: 设计agent，包括目标边界、功能拆解，工具、skill、权限等的设计【这个你在我说的基础上润色一下】。
---

# 设计 Agent

整章用 `travel-ppt-agent` 作为示例，设计agent，包括目标边界、功能拆解，工具、skill、权限等的设计【这个你在我说的基础上润色一下】。
---

## 3.2.1 定义核心功能

第一件事：**这个 Agent的核心功能**。

落到磁盘的位置是两个文件：`prompts/system.md` 第一段 + `metadata.yaml` 的 `description`。【这个现在提很突兀，还没到具体的实现呢】


【先描述agent的核心功能 几句话概述一下，从需求洞察出发，到功能设计，其中包括边界，但是不用具体单开下面的一小段内容】
**travel-ppt-agent 的边界**：【这个融入到核心功能里面去】

- 做：给外企市场部做一份企业级 PPT 提案（旅行提案 / 产品提案 / 团队介绍）
- 不做：CV 排版设计、网页生成、数据分析报告
- 听众：市场部决策人
- 输出物：单页或多页 PPT，即点即用的 .pptx


> 落到 `prompts/system.md` 第一段 ≈ 【这个暂时不能写，需要等功能拆分之后，也就是3.2.3之后的新增3.2.4一个某个小章节或者小段落再写，现在写不够具体】
> ```
> 你是 travel-ppt-agent，一款为企业市场部生成 PPT 提案的 Agent。
> 你的输出是结构化、可交付的 .pptx，目标读者是市场部决策人。
> 你不负责排版设计、不做调研访谈、不产出长文档。
> ```

【这个地方可以自然引入说要修改什么地方的文档，然后不用给出下面的写了什么内容了，这些全都放到资源页的页面里面即可，其中description肯定算metadata.yaml的一个小段落，所以直接给的是总metadata.yaml页面链接中的description小段链接】
> 落到 `metadata.yaml` 的 `description` ≈

> ```yaml
> description: 为企业市场部生成结构化 PPT 提案的 Agent。输出 .pptx。
> ```

**能想清楚的标志**：你能用三行话回答 "这 Agent 解决什么问题、给 谁 看、不做什么"。

👉 写这段的落点：[prompts/system.md 写法](../resources/prompts.md) · [metadata.yaml 字段](../resources/metadata-yaml.md)【如上所述，要给到具体的小点的链接哈，不过此处可以先留空吧，占位符一下，知道之后要索引到什么地方即可】

---

## 3.2.2 拆 Workflow 还是拆 Node【这段不是这样定义的哈，你没理解什么是workflow和node，workflow是由node组成的哈，应该是对上述核心功能进行拆分，例如拆分出三个子功能，每个子功能（workflow）的由多个环节（node）串行组成，相对固定，所以首先就是拆分子功能，然后再对子功能拆分为node，node是可以复用的哈，以及也可以有一些不被任何workflow使用的node，这个会在灵活模式的时候由Agent自动读取，因为这个地方涉及到灵活模式和功能模式，所以说你还需要简要介绍一下我们的灵活模式和功能模式，只需要简要介绍即可，然后再展开具体的功能和node拆分】

第二步是拆**做事的方式**。DevKit 提供两条路：【这个根据上述标注同步修正一下】

| 路径 | 怎么定义 | 什么时候用 |
|---|---|---|
| **Workflow（串行线）** | `workflows/<id>.yaml` 里写 `steps[]` —— 一条串行线走到底 | 生产路径**已经定了**，要按这个顺序跑 |
| **Node（动态组合）** | `nodes/<id>/node.yaml` 一颗一颗，主 Agent 自己组合 | 生产路径**不确定**，让主 Agent 现场编 |

**travel-ppt-agent 同时用了两条**：【改为两个子功能，第一个子功能3个node，第二个功能3个node，其中有两个node是复用的，外加一个不属于任何workflow独立node，所以总过是2+2+1+1=6个node，你可以在之前demo上完善，不用非常局限于之前写的】【这个地方在上面拆分的时候，就可以给出具体的文件名称了，然后给个资源页的子链接】

- `deck_production.yaml`（一条完整生产线：5 个 Node 串）—— 用它做"从需求到 PPT 交付"的产业化路径
- `optimize_target_slides`（一颗独立 Node）—— 用它做"已有 PPT 改某一页"的精准调用（不进 Workflow）

> travel-ppt-agent 的 `workflows/deck_production.yaml` ≈ 【这个实际属于资源页的一部分了哈，不用放到这里来，放到资源页里面去】
> ```yaml
> id: deck_production
> steps:
>   - node_ref: prepare_trip_context
>   - node_ref: create_deck_proposal
>   - node_ref: build_and_review_deck
>   - node_ref: deliver_deck
> ```

**怎么选**：

- 你的拆法**每次跑顺序都一样** → Workflow（有 token_allocation 预算管理，稳定可控）
- 你的拆法**取决于这次用户问什么** → Node（主 Agent 自己组合，灵活）

👉 每条 Workflow 怎么写：[workflows/<id>.yaml 字段](../resources/workflow-yaml.md) · [node.yaml 字段](../resources/node-yaml.md)

---

## 3.2.3 拆到资源类型【我们主agent只有自己的prompt，node阶段拥有自己的知识库，skill，tool等，然后node也可以直接通过引用其它node资源的方式把对应的资源引用到自己的node里面，但是不需要重复写了，类似import那样哈】

第二条想清楚之后，**每个 Node 最终要它做什么** —— 拆到资源类型的粒度。【应该是想清楚功能和node后，就是拆解其所需要的资源（知识库，skill，tool】【这个地方又是一个叙述，其中拆解完了之后会附上具体的资源名称，还有具体的资源介绍页面的链接，注意要能拆为三个知识库，每个node都有独立的一个skill，其中一个node有两个，不过第二个是引用其它node的，有些node可以有自己的tool，每个node有自己的prompt】

### 拆 skill（写规则 / SOP）

规则的、SOP 的、让 Node 一次一次学一次的"专业知识"，写成 `skills/<id>/SKILL.md`。

travel-ppt-agent 拆了 4 个：

- `research_planner` —— 接到需求后先产出调研计划的 SOP
- `source_aware_writing` —— 写作时保持引用来源清晰
- `ppt_information_design` —— PPT 信息分层原则
- `visual_consistency_check` —— 视觉一致性自检规则

每个 skill 给到 SKILL.md 一段清楚的 name + description，Node 按 `ref` 引用。

👉 SKILL.md 怎么写：[skills/<id>/SKILL.md 章节约定](../resources/skill-md.md)

### 拆 tool（调外能力）

要调外能力（搜索 / HTTP / 计算 / 文件操作）的，写成 `tools/<id>/tool.py + tool.yaml`。

travel-ppt-agent 拆了 3 个私有 Tool：

- `web_search` —— 用 SSE 搜目的地的资料
- `image_search` —— 拿到 PPT 用的图片 URL
- `research_planner` —— 把需求拆成调研子问题

> tools/yaml 关键字段 `id / name / description / timeout / retryable / hooks.PreToolUse|PostToolUse`。tool.py 用 `@tool(...)` 装饰器暴露接口。

👉 tool.yaml / tool.py 写法：[tools/<id>/tool.py + tool.yaml](../resources/tool-yaml.md)

### 拆 MCP（接远程服务）

要接外部 MCP 服务的（GitHub / 内网文档 / IM），写到 `tools/mcp/<name>/config.yaml`。

travel-ppt-agent 挂了 `local_docs` 和 `github` 两个。

> mcp 配置关键是 `type: remote / url / auth.connection_ref / capabilities / enabled / timeout`。

👉 mcp config 字段：[tools/mcp/<name>/config.yaml](../resources/mcp-config-yaml.md)

### 拆 knowledge（挂参考资料）

静态资料 / 检索库写到 `knowledge/` 配套 `retrieval.yaml`。

travel-ppt-agent 挂的：

- 单文件：`brand_usage_rules.md`（品牌规矩）+ `travel_proposal_method.md`（提案方法论）+ `budget_reference.csv`
- 目录：`destinations/`（kyoto / tokyo 旅游资料）

> retrieval.yaml 关键是 `sources[].id / type / path / format / priority / trigger_keywords`，检索命中后写进 prompt。

👉 retrieval.yaml 字段：[knowledge/retrieval.yaml](../resources/retrieval-yaml.md)

### 拆 prompt（主 Agent 行为）

最后落 `prompts/system.md` 和 `prompts/requirements.md`。

- `system.md` —— 定义 Agent 角色、行为准则、Plan 生成风格（决定主 Agent 现场怎么编 Plan）
- `requirements.md` —— 需求收集模板，主 Agent 第一轮要先收集清楚哪些信息

> travel-ppt-agent 的 `requirements.md` 收集：目的地、天数、预算、听众。

👉 主 Agent prompt 写法：[prompts/system.md + requirements.md](../resources/prompts.md)

---

## 3.2.4 权限与红线设计

**policy 不是配置，是合约**——上架后被商店按这份运行。

写到 `trismind/policy.yaml` 的核心是四态 + 网络 + MCP refs：

- **capability_permissions**：四类能力
  - `allow`（自动放行）
  - `auto_permissions`（auto 模式放行，specialized 模式拦）
  - `user_confirm`（必填用户审批）
  - `deny`（直接拒绝）
- **network**：`default` + `deny_hosts`（黑名单）+ `allow_hosts[<method>]`（白名单）
- **mcp_policy_refs**：哪些 MCP server 允许被 Node 引用

**先画红线再考虑业务**——`workspace.delete` / `external.delete` / `sandbox.execute` 这类**永远 deny**，最好写进每个新 Agent 的 policy.yaml 模板。

travel-ppt-agent 的红线极简：

```yaml
capability_permissions:
  workspace.delete: deny
  external.delete: deny
  sandbox.execute: deny
  workspace.write: user_confirm   # 写产物 approve 一次
  web.read: allow                 # 查资料放行
```

👉 policy.yaml 字段：[trismind/policy.yaml 三层模型](../resources/policy-yaml.md)

---

## 总结

设计 Agent 的四段循环：

1. **定义边界** ———— 写在 `prompts/system.md` + `metadata.yaml`
2. **拆 Workflow 或 Node** —— `workflows/<id>.yaml` 或 `nodes/<id>/node.yaml`
3. **拆到资源类型** —— `skills/` `tools/` `tools/mcp/` `knowledge/` `prompts/`
4. **画权限红线** —— `trismind/policy.yaml`

想清楚了，下一章进入实现：resource-by-resource 把这棵树里每个文件写出来。

---

## 实现章节导览

| 你要做 | 跳到资源页 |
|---|---|
| 写主 Agent prompt | [prompts 详解](../resources/prompts.md) |
| 写一个 skill | [skill 详解](../resources/skill-md.md) |
| 写一个 tool | [tool 详解](../resources/tool-yaml.md) |
| 挂一个 MCP | [mcp 详解](../resources/mcp-config-yaml.md) |
| 配置 knowledge | [retrieval 详解](../resources/retrieval-yaml.md) |
| 写一个 node | [node.yaml 详解](../resources/node-yaml.md) |
| 写一条 workflow | [workflow.yaml 详解](../resources/workflow-yaml.md) |
| 画 policy 红线 | [policy.yaml 详解](../resources/policy-yaml.md) |
| 填 metadata | [metadata.yaml 详解](../resources/metadata-yaml.md) |
