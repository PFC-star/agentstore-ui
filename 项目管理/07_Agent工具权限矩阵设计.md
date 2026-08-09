# Agent 工具权限矩阵设计

## 1. 文档定位

本文档定义 Agent 平台的工具权限体系，重点回答：

1. 平台提供哪些 builtin 原子工具；
2. 开发者自定义工具如何接入权限体系；
3. 能力权限、工具权限、权限模式如何分层；
4. 平台、企业、开发者、用户分别能配置什么；
5. 运行时如何校验工具调用和越权参数。

本文档只描述产品与架构层设计，不展开字段级协议和 SDK 实现。

---

## 2. 核心结论

Agent 工具权限体系采用“**平台固定底座 + 开发者模式 + 用户选择模式 + 运行时强制校验**”的模型。

一句话：

> **平台定义 builtin 工具、能力权限和默认模式；开发者定义自定义工具和若干 Agent 模式；用户只能选择模式；模式只能控制能力开关、常用能力范围、自定义工具控制策略和用户确认策略，不能编辑具体工具参数。**

核心分层：

```text
能力权限
  ↓
工具权限定义
  ↓
权限模式
  ↓
运行时校验
```

其中：

- **能力权限**：描述 Agent 被允许做哪类事，例如读文件、写文件、联网、发送消息、支付。
- **工具权限定义**：描述工具映射哪些能力。builtin 工具由平台固定；自定义工具由开发者声明。
- **权限模式**：用户可选择的权限包，由平台提供默认模式，开发者为 Agent 提供多个模式。
- **运行时校验**：每次工具调用都必须经过能力、模式、工具和参数边界校验。

---

## 3. 设计原则

### 3.1 用户只选择模式

用户不编辑权限矩阵。

用户不能：

- 新建模式；
- 修改模式；
- 修改工具是否启用；
- 修改工具参数范围；
- 修改读写路径、域名白名单、收件人范围等底层字段。

用户只能选择：

1. 平台默认模式；
2. 开发者为当前 Agent 提供的模式；
3. 企业策略允许的模式。

### 3.2 开发者不能修改 builtin 工具权限

builtin 工具由平台提供，平台固定其：

- 能力映射；
- 参数边界；
- 沙箱策略；
- 用户确认策略；
- 审计策略；
- 错误结构。

开发者不能为 builtin 工具单独改权限，不能改它的参数范围，也不能绕过平台固定边界。

### 3.3 自定义工具只对外暴露控制策略

开发者可以实现自定义工具，但外部模式只控制工具调用策略：

```text
custom_tool.control = auto_permissions / user_confirm / deny
```

含义：

- `auto_permissions`：当前模式下允许自动调用；
- `user_confirm`：当前模式下允许调用，但执行前必须由用户确认；
- `deny`：当前模式下禁止调用。

自定义工具的参数范围必须由开发者在工具实现或工具声明中固定，并接受平台审核。

例如：

- 金额上限；
- 可操作客户范围；
- 可写字段集合；
- 可访问项目空间；
- 可发送收件人范围；
- 可调用 endpoint 范围。

这些参数范围不允许用户、企业或安装流程修改。

### 3.4 模式只保留粗粒度配置

开发者模式只允许配置：

1. 能力权限开启 / 关闭；
2. 常用能力范围；
3. 自定义工具控制策略；
4. 能力或工具是否需要用户确认；
5. 用户可读说明。

其中“常用能力范围”只覆盖高频、可理解、跨工具通用的范围，例如：

- workspace 可读范围；
- workspace 可写范围；
- 网络访问白名单 / 黑名单；
- 消息发送是否需要用户确认；
- 沙箱是否允许联网；
- 产物是否允许覆盖。

不允许模式配置单个工具的细粒度参数。

### 3.5 只提供用户确认

本设计只提供当前用户确认能力。

控制策略只保留：

```text
auto_permissions
user_confirm
deny
```

企业可以禁用能力、禁用模式、限制 Agent 安装或运行，但不在 P0 提供额外确认角色。

### 3.6 `user_confirm` 的用户侧确认选项

`user_confirm` 是产品运行时能力，不是开发者可细配的权限字段。

当某次工具调用触发 `user_confirm` 时，用户可以在确认弹窗中选择：

1. **仅本次允许**：只允许当前这一次工具调用；
2. **本次运行内允许同类动作**：在当前 run / thread 内，对同一工具、同一能力、同一目标范围的后续调用免重复确认；
3. **本 Session 内允许同类动作**：在当前 session 内，对同一工具、同一能力、同一目标范围的后续调用免重复确认；
4. **拒绝**：拒绝当前调用。

说明：

- 用户确认不能扩大模式权限；
- 用户确认不能修改工具参数范围；
- 用户确认只在当前模式允许的能力和范围内生效；
- 如果关键参数变化，例如收件人、金额、目标系统、写入路径变化，必须重新确认；
- 高风险能力可由平台强制只允许“仅本次允许”。

---

## 4. 平台 builtin 原子工具

### 4.1 定义

builtin 原子工具是平台提供的、通用、可治理、可审计的基础工具。

它可以被：

- Agent 直接调用；
- Skill 编排调用；
- 自定义工具通过平台 SDK 组合调用。

### 4.2 P0 builtin 工具清单

| builtin 工具 | 作用 | 边界 |
|---|---|---|
| `web_search` | 搜索公开信息源 | 只返回候选结果，不读取完整正文，不提交表单 |
| `web_read` | 读取 URL / 只读 HTTP 内容 | 只能读取，不能创建、修改、发送、支付 |
| `workspace_file` | workspace 内文件读写管理 | 只访问授权 workspace，不访问系统任意路径 |
| `knowledge_search` | 检索已挂载知识库 | 不联网，不读任意本地文件 |
| `ask_user` | 向用户询问补充信息 | 只补充信息，不代表授权 |
| `confirm_action` | 请求用户确认具体动作 | 不执行业务动作，只产生确认结果 |
| `sandbox_execute` | 沙箱执行代码或命令 | 默认只能访问 workspace，默认禁网 |
| `send_message` | 发邮件、IM、短信或通知 | 只做消息发送，不做工单、CRM、支付等业务写入 |

### 4.3 不作为 P0 builtin 工具的能力

| 能力 | 处理方式 |
|---|---|
| 文件上传解析 | 作为平台底层输入预处理，或由模型、沙箱、自定义工具处理 |
| 文档导出 | 统一通过 `workspace_file.write` 生成文件产物 |
| 表格处理 | 由 `sandbox_execute` 或自定义工具完成 |
| 结构化数据转换 | 由模型、沙箱或自定义工具完成 |
| 外部系统写入 | 使用自定义工具或托管连接器 |
| 工单创建 | 使用 `github.create_issue`、`jira.create_ticket` 等具体业务工具 |
| 支付 / 下单 | 使用具体支付或采购工具，并声明 `payment.pay`、`order.create` 等能力权限 |

---

## 5. 开发者自定义工具

### 5.1 定义

自定义工具用于承接业务语义明确、平台不适合统一抽象的动作。

典型示例：

- `github.create_issue`
- `jira.transition_ticket`
- `crm.update_customer_stage`
- `notion.publish_page`
- `stripe.create_payment`
- `procurement.submit_order`

### 5.2 自定义工具必须声明的内容

每个自定义工具必须声明：

1. 工具用途；
2. 映射的能力权限；
3. 输入参数 schema；
4. 工具内部固定参数策略；
5. 默认控制策略；
6. 审计要求；
7. 运行环境；
8. token / secret 引用方式。

示例：

```text
tool_id: crm.update_customer_stage
required_capabilities:
  - external.update
parameters:
  - customer_id
  - stage
internal_parameter_policy:
  stage_enum: lead/qualified/proposal/closed
  batch_update: false
default_control:
  user_confirm: true
audit_level: full
```

```text
tool_id: stripe.create_payment
required_capabilities:
  - payment.pay
parameters:
  - amount
  - currency
  - payee
internal_parameter_policy:
  max_amount: fixed_by_tool
  payee_allowlist: fixed_by_tool
default_control:
  user_confirm: true
audit_level: full
```

---

## 6. 能力权限

能力权限描述 Agent 被允许做哪类事。能力权限不要求与 builtin 工具一一对应，也用于治理自定义工具和托管连接器。

### 6.1 Agent 行为类

| 能力权限 | 含义 |
|---|---|
| `agent.plan` | 允许生成、展示或更新执行计划 |
| `agent.ask` | 允许为完成任务主动发起澄清问题 |

### 6.2 资源访问类

| 能力权限 | 含义 | 常用模式范围 |
|---|---|---|
| `workspace.read` | 读取 workspace 文件 | `read_paths` |
| `workspace.write` | 写入 workspace 文件 | `write_paths`、`allow_overwrite` |
| `workspace.delete` | 删除 workspace 文件 | 通常默认禁用 |
| `web.read` | 搜索或读取外部公开信息 | `allowed_domains`、`blocked_domains` |
| `knowledge.read` | 检索已挂载知识库 | `knowledge_scopes` |

### 6.3 用户交互类

| 能力权限 | 含义 |
|---|---|
| `user.ask` | 允许向用户提问补充信息 |
| `user.confirm` | 允许触发当前用户确认流程 |

### 6.4 执行类

| 能力权限 | 含义 | 常用模式范围 |
|---|---|---|
| `sandbox.execute` | 在受控沙箱中执行代码或命令 | `network_enabled`、`workspace_only` |

### 6.5 外发与发布类

| 能力权限 | 含义 | 常用模式范围 |
|---|---|---|
| `message.send` | 发送邮件、IM、短信、通知 | `require_user_confirm` |
| `content.publish` | 发布内容到外部平台或公开空间 | `require_user_confirm` |

### 6.6 外部业务变更类

| 能力权限 | 含义 |
|---|---|
| `external.create` | 创建外部业务对象 |
| `external.update` | 修改外部业务对象 |
| `external.delete` | 删除外部业务对象 |

### 6.7 工单与任务类

| 能力权限 | 含义 |
|---|---|
| `ticket.create` | 创建工单、Issue、客服单、任务 |
| `ticket.update` | 修改工单状态、优先级、负责人、标签等 |
| `ticket.close` | 关闭工单、任务或 Issue |

### 6.8 订单与支付类

| 能力权限 | 含义 |
|---|---|
| `order.create` | 创建订单、采购单、预约单、服务申请等商业承诺 |
| `order.update` | 修改订单、采购单或预约单 |
| `order.cancel` | 取消订单、采购单或预约单 |
| `payment.pay` | 支付、扣款、转账、充值、续费 |
| `payment.refund` | 退款、撤销支付、冲正 |
| `payment.subscribe` | 创建、修改或续费订阅 |

### 6.9 数据与身份类

| 能力权限 | 含义 |
|---|---|
| `data.export` | 导出数据到文件、外部系统或可下载 artifact |
| `data.import` | 从外部系统或文件批量导入数据 |
| `secret.read` | 读取密钥、token、凭据或敏感配置，默认禁止 |
| `identity.act_as_user` | 以用户身份访问外部系统或执行操作 |

---

## 7. 工具权限定义

### 7.1 builtin 工具权限

builtin 工具权限完全由平台固定。

开发者不能修改：

- builtin 工具能力映射；
- builtin 工具参数范围；
- builtin 工具沙箱策略；
- builtin 工具用户确认策略；
- builtin 工具审计策略。

示例映射：

| builtin 工具 | 映射能力 |
|---|---|
| `web_search` | `web.read` |
| `web_read` | `web.read` |
| `workspace_file` | `workspace.read` / `workspace.write` / `workspace.delete` |
| `knowledge_search` | `knowledge.read` |
| `ask_user` | `user.ask` |
| `confirm_action` | `user.confirm` |
| `sandbox_execute` | `sandbox.execute` |
| `send_message` | `message.send` / `user.confirm` |

### 7.2 自定义工具权限

自定义工具由开发者声明能力映射，平台审核。

外部模式只控制自定义工具的调用策略：

```text
custom_tools:
  crm.lookup_customer: auto_permissions
  crm.update_customer_stage: user_confirm
  stripe.create_payment: deny
```

外部模式不能配置自定义工具参数范围。

### 7.3 模式中的工具表达

模式中只表达：

```text
capabilities: enabled / disabled
capability_scopes: common scopes only
custom_tools: auto_permissions / user_confirm / deny
control: auto_permissions / user_confirm / deny
```

模式中不表达：

```text
单个 builtin 工具参数
单个 builtin 工具权限
单个自定义工具参数范围
用户自定义工具开关
额外确认角色策略
```

---

## 8. 权限模式

权限模式是用户唯一可选择的权限载体。

### 8.1 平台默认模式

平台只提供一种默认模式，作为所有 Agent 的安全兜底模式。

建议默认模式为：**安全只读模式**。

允许：

- `agent.plan`
- `agent.ask`
- `workspace.read`
- `knowledge.read`
- `user.ask`

默认范围：

- `read_paths = workspace/input/**`
- `knowledge_scopes = agent_default`

禁止：

- `web.read`
- `workspace.write`
- `workspace.delete`
- `sandbox.execute`
- `message.send`
- `content.publish`
- `external.*`
- `ticket.*`
- `order.*`
- `payment.*`

### 8.2 开发者模式

开发者可为 Agent 提供多个模式。模式是用户可选择的最小权限单元。

开发者模式可配置：

1. **能力权限开关**
   - 例如是否启用 `web.read`、`workspace.write`、`sandbox.execute`、`message.send`。
2. **常用能力范围**
   - `workspace.read.read_paths`
   - `workspace.write.write_paths`
   - `workspace.write.allow_overwrite`
   - `web.read.allowed_domains`
   - `web.read.blocked_domains`
   - `sandbox.execute.network_enabled`
   - `message.send.require_user_confirm`
3. **自定义工具控制策略**
  - 例如 `crm.lookup_customer = auto_permissions`、`crm.update_customer_stage = user_confirm`、`stripe.create_payment = deny`。
4. **用户确认策略**
   - 对高影响能力或工具要求 `user_confirm`。
5. **用户可读说明**
   - 说明该模式会做什么、不会做什么。

开发者模式不可配置：

1. builtin 工具内部参数；
2. builtin 工具能力映射；
3. 自定义工具参数范围；
4. 额外确认角色；
5. 用户可编辑项。

#### 常见模式示例

##### 联网研究模式

允许：

- `agent.plan`
- `agent.ask`
- `web.read`
- `workspace.read`
- `knowledge.read`
- `user.ask`

常用范围：

- `web.read.allowed_domains = optional`
- `web.read.blocked_domains = optional`
- `workspace.read.read_paths = workspace/input/**`

禁止：

- `workspace.write`
- `workspace.delete`
- `sandbox.execute`
- `message.send`
- `external.*`
- `order.*`
- `payment.*`

##### 文件产出模式

允许：

- `agent.plan`
- `workspace.read`
- `workspace.write`
- `knowledge.read`
- `user.ask`

常用范围：

- `workspace.read.read_paths = workspace/input/**`
- `workspace.write.write_paths = workspace/output/**`
- `workspace.write.allow_overwrite = false`

禁止：

- `workspace.delete`
- `message.send`
- `external.*`
- `order.*`
- `payment.*`

##### 数据处理沙箱模式

允许：

- `agent.plan`
- `sandbox.execute`
- `workspace.read`
- `workspace.write`
- `user.ask`

常用范围：

- `sandbox.execute.network_enabled = false`
- `sandbox.execute.workspace_only = true`
- `workspace.write.write_paths = workspace/output/**`

##### 外发前确认模式

允许：

- `agent.plan`
- `workspace.read`
- `knowledge.read`
- `message.send`
- `user.confirm`

常用范围：

- `message.send.require_user_confirm = true`

说明：收件人、附件、内容边界由平台 builtin `send_message` 固定策略或自定义工具内部策略校验，不在模式中细配。

##### 业务变更模式

允许：

- `external.create`
- `external.update`
- `ticket.create`
- `ticket.update`
- `user.confirm`

模式配置：

- 低影响查询类自定义工具可配置为 `auto_permissions`；
- 创建、更新类自定义工具通常配置为 `user_confirm`；
- 不在当前模式内使用的自定义工具配置为 `deny`。

##### 订单 / 支付模式

允许：

- `order.create`
- `payment.pay`
- `user.confirm`

模式配置：

- 具体订单或支付自定义工具通常配置为 `user_confirm`；
- 当前模式不允许的支付工具配置为 `deny`；
- 金额、收款方、供应商由自定义工具内部固定策略校验。

---

## 9. 各方配置边界

### 9.1 平台

平台负责：

1. 定义能力权限全集；
2. 定义 builtin 工具全集；
3. 固定 builtin 工具权限和参数边界；
4. 提供一个默认模式；
5. 定义平台安全底线；
6. 执行运行时权限校验。

### 9.2 企业

企业定义组织级上限，但不编辑工具参数。

企业可以：

1. 禁用某些能力；
2. 禁用某些开发者模式；
3. 禁止某些 Agent 安装或运行；
4. 设置组织级域名、数据、合规边界。

企业不配置：

- 单个工具参数；
- 单个 builtin 工具权限；
- 自定义工具内部参数边界；
- 额外确认角色。

### 9.3 开发者

开发者负责：

1. 声明自定义工具；
2. 声明自定义工具能力映射；
3. 在自定义工具内部固定参数边界；
4. 提供多个权限模式；
5. 在模式中为自定义工具配置控制策略；
6. 为模式提供用户可读说明。

### 9.4 用户

用户只能选择模式。

用户不能：

- 新建模式；
- 修改模式；
- 修改工具开关；
- 修改参数范围；
- 修改确认策略。

---

## 10. 权限合成与校验流程

### 10.1 权限合成

优先级：

```text
平台安全底线 > 企业策略 > 用户选择的模式 > 开发者模式定义 > 平台默认模式
```

合成结果为 `effective_policy`，包含：

1. 当前选中的模式；
2. 模式允许的能力；
3. 模式配置的常用能力范围；
4. 模式配置的自定义工具控制策略；
5. 用户确认策略；
6. 平台固定 builtin 策略引用；
7. 自定义工具内部策略引用。

### 10.2 运行时校验

每次工具调用按以下顺序校验：

```text
1. 检查当前模式是否允许相关能力
2. 检查工具是否可用
3. 检查自定义工具在当前模式中的控制策略
4. 检查能力范围，例如读路径、写路径、域名、沙箱联网
5. builtin 工具执行平台固定参数策略校验
6. 自定义工具执行工具内部固定参数策略校验
7. 如控制策略为 user_confirm，触发 confirm_action
8. 执行工具
9. 记录 trace、权限决策、参数摘要、结果摘要和错误
```

失败时返回结构化错误观察，而不是让线程崩溃。

---

## 11. 使用案例

### 11.1 市场研究 Agent

使用能力：

- `web.read`
- `workspace.read`
- `knowledge.read`

使用 builtin 工具：

- `web_search`
- `web_read`
- `workspace_file`
- `knowledge_search`

开发者可提供模式：

1. **只读研究**：读取 workspace 输入和知识库，不联网；
2. **联网研究**：允许 `web.read`，可配置域名白名单 / 黑名单；
3. **联网研究 + 报告产出**：增加 `workspace.write`，写入范围为 `workspace/output/**`。

典型校验：

```text
web_read(url)
→ 检查当前模式是否允许 web.read
→ 检查 url 是否满足 web.read.allowed_domains / blocked_domains
→ 执行平台固定 web_read 参数策略
→ 读取内容并记录 trace
```

### 11.2 数据分析 Agent

使用能力：

- `workspace.read`
- `workspace.write`
- `sandbox.execute`
- `user.ask`

使用 builtin 工具：

- `workspace_file`
- `sandbox_execute`
- `ask_user`

开发者可提供模式：

1. **只读分析**：仅读取输入文件，不写入；
2. **沙箱分析**：允许 `sandbox.execute`，默认禁网；
3. **沙箱分析 + 输出结果**：允许写入 `workspace/output/**`。

模式可配置的常用范围：

- `workspace.read.read_paths`
- `workspace.write.write_paths`
- `sandbox.execute.network_enabled`

### 11.3 客服回复 Agent

使用能力：

- `knowledge.read`
- `user.ask`
- `message.send`
- `user.confirm`

使用 builtin 工具：

- `knowledge_search`
- `ask_user`
- `confirm_action`
- `send_message`

开发者可提供模式：

1. **只生成草稿**：不启用 `message.send`；
2. **发送前确认**：启用 `message.send`，并要求 `user_confirm`；
3. **内部通知模式**：限制为平台固定的内部消息策略。

典型校验：

```text
send_message(to, body)
→ 检查当前模式是否允许 message.send
→ 检查 message.send.require_user_confirm 是否为 true
→ 执行平台固定收件人 / 附件 / 内容边界校验
→ 触发 confirm_action
→ 用户确认后发送
→ 记录完整审计
```

### 11.4 CRM 更新 Agent

自定义工具：

- `crm.update_customer_stage`

能力权限：

- `external.update`

开发者模式只能控制：

- 是否允许 `external.update`；
- `crm.update_customer_stage` 的控制策略是 `auto_permissions`、`user_confirm` 还是 `deny`。

工具内部固定：

- `customer_id` 范围；
- `stage` 枚举；
- 是否允许批量更新；
- 可写字段集合。

### 11.5 支付 / 采购 Agent

自定义工具：

- `stripe.create_payment`
- `procurement.submit_order`

能力权限：

- `order.create`
- `payment.pay`

开发者模式只能控制：

- 是否允许 `order.create` / `payment.pay`；
- 具体支付或采购工具的控制策略是 `user_confirm` 还是 `deny`。

工具内部固定：

- 金额上限；
- 币种；
- 收款方 / 供应商范围；
- 幂等键和审计字段。

### 11.6 内容发布 Agent

自定义工具：

- `notion.publish_page`
- `wordpress.publish_post`
- `linkedin.publish_post`

能力权限：

- `content.publish`

开发者模式只能控制：

- 是否允许 `content.publish`；
- 具体发布工具的控制策略是 `user_confirm` 还是 `deny`。

工具内部固定：

- 发布平台；
- 发布账号；
- 可见范围；
- 内容快照记录策略。

### 11.7 工单处理 Agent

自定义工具：

- `github.create_issue`
- `jira.transition_ticket`
- `zendesk.close_ticket`

能力权限：

- `ticket.create`
- `ticket.update`
- `ticket.close`

开发者模式只能控制：

- 是否允许对应工单能力；
- 具体工单工具的控制策略是 `auto_permissions`、`user_confirm` 还是 `deny`。

工具内部固定：

- 项目 / 队列范围；
- 可选负责人；
- 可选优先级；
- 是否允许关闭工单。

---

## 12. 越权处理

### 12.1 声明权限与实际行为不一致

如果自定义工具声明只需要 `workspace.read`，但实际调用支付 API、下单接口或外部写接口，应通过以下机制处理：

1. 发布前代码审核；
2. 工具声明审核；
3. SDK 强制入口；
4. 出网代理 / API 网关；
5. 沙箱限制；
6. 运行时 trace；
7. 异常行为审计。

### 12.2 参数越权

如果工具被允许，但参数越界，应拒绝执行。

参数边界来源：

- builtin 工具：平台固定策略；
- 自定义工具：工具内部固定策略。

示例：

```text
workspace_file.write(path=/etc/hosts)
→ path 不在平台固定 workspace 范围
→ 拒绝执行
```

```text
stripe.create_payment(amount=999999)
→ amount 超出工具内部固定上限
→ 拒绝执行
```

### 12.3 结构化错误返回

工具调用失败或越权时，不应直接导致线程崩溃，而应返回结构化错误观察。

示例：

```text
status: error
error_code: PERMISSION_DENIED
message: workspace.write is denied by current mode
retryable: false
```

---

## 13. 完整使用流程

1. 平台定义能力权限、builtin 工具、默认模式和安全底线。
2. 开发者声明自定义工具、能力映射和工具内部固定参数策略。
3. 开发者提供多个 Agent 模式。
4. 平台审核自定义工具和开发者模式。
5. 企业过滤可用能力、模式或 Agent。
6. 用户选择一个可用模式。
7. 平台生成 `effective_policy`。
8. Agent 运行时，每次工具调用都经过权限校验。
9. 控制策略为 `user_confirm` 的动作触发用户确认。
10. 所有关键调用写入 trace，支持复盘和审计。

---

## 14. 总结

最终建议：

```text
用户只选择模式
平台固定 builtin 工具权限
开发者只定义自定义工具和模式
模式只配置能力开关、常用能力范围、自定义工具控制策略和用户确认策略
自定义工具参数范围写死在工具内部
不提供额外确认角色
运行时基于 effective_policy 强制校验
```

一句话总结：

> **能力权限定义能做什么，模式定义本次允许做什么；builtin 工具权限由平台固定，自定义工具只暴露控制策略；用户不能编辑权限矩阵，参数边界不对外开放。**
