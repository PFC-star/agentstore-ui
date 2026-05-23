# Agent 工具权限矩阵设计

## 1. 文档定位

本文档用于定义 Agent 平台中的工具权限体系，重点回答：

1. 平台应提供哪些原子工具
2. 开发者自定义工具如何接入权限体系
3. 能力权限、工具权限、控制策略如何分层
4. 平台、企业、开发者、用户如何共同配置权限
5. 用户确认、管理员审批和越权拦截如何处理

本文档只描述顶层产品与架构设计，不展开字段级协议和具体 SDK 实现。

---

## 2. 核心结论

Agent 工具权限体系建议采用以下模型：

> **平台定义原子工具和能力权限；开发者声明工具能力、参数和默认控制策略；企业和用户通过权限方案决定最终授权；运行时基于最终有效权限对每次工具调用做工具级、能力级、参数级和控制策略级校验。**

核心分层：

```text
平台原子工具
开发者自定义工具
能力权限
工具权限
控制策略 / 权限方案
运行时校验
```

其中：

- **原子工具**：平台提供的通用基础工具。
- **自定义工具**：开发者实现的业务工具。
- **能力权限**：描述 Agent 被允许做哪类事情。
- **工具权限**：描述某个工具是否可用，以及该工具的参数范围是什么。
- **控制策略**：描述执行时是否需要用户确认、管理员审批、沙箱、审计或拒绝。

---

## 3. 设计原则

### 3.1 原子工具少而清晰

平台不应提供过多重叠工具。原子工具只保留通用、边界清晰、必须治理、开发者重复造轮子成本高的能力。

不建议把以下能力做成 P0 原子工具：

- 通用表格处理
- 通用结构化转换
- 通用文档导出
- 通用外部系统写入
- 通用支付工具
- 通用工单创建工具
- 通用上传文件解析工具

这些能力要么边界模糊，要么业务差异过大，应交给模型、沙箱、自定义工具或平台底层能力处理。

### 3.2 工具和权限不要一一绑定

原子工具集合不等于能力权限集合。

例如：

- 平台可以没有 `payment` 原子工具；
- 但必须有 `payment.pay`、`order.create` 等能力权限；
- 具体支付动作由 `stripe.create_payment`、`procurement.submit_order` 等自定义工具声明并接入治理。

### 3.3 参数范围是权限的一部分

很多越权不是因为调用了错误工具，而是因为使用了越权参数。

例如：

- 允许写文件，但只能写 `workspace/output/**`
- 允许读取网页，但只能访问白名单域名
- 允许发送消息，但只能发给企业成员
- 允许支付，但金额和收款方必须受限

所以工具权限必须同时包含：

```text
工具是否启用
允许哪些动作语义或动作参数
允许哪些参数范围
超出范围如何处理
```

说明：不建议把 `operations` 设计成独立于能力权限和参数之外的第三套动作体系。工具内部动作应优先落到两处：

1. **能力权限**：例如 `workspace.write`、`workspace.delete`、`order.create`、`payment.pay`。
2. **参数约束**：例如 `workspace_file.action=write/delete`、`send_message.channel=email/slack`。

工具权限里可以保留“动作范围”的产品表达，但底层应由能力权限和权限相关参数共同确定。

### 3.4 开发者不能自我授权

开发者只能声明工具需要什么权限，以及推荐什么权限方案。最终授权来自平台、企业和用户。

---

## 4. 平台原子工具

### 4.1 定义

原子工具是平台提供的、可治理、可审计、可复用的基础能力单元。

它可以被：

- Agent 直接调用；
- Skill 编排调用；
- 开发者自定义工具通过 SDK 组合调用。

### 4.2 P0 原子工具清单

| 原子工具 | 作用 | 边界 |
|---|---|---|
| `web_search` | 搜索公开信息源 | 只返回候选结果，不读取完整正文，不提交表单 |
| `web_read` | 读取 URL / 只读 HTTP 内容 | 只能读取，不能创建、修改、发送、支付 |
| `workspace_file` | workspace 内文件读写管理 | 只访问授权 workspace，不访问系统任意路径 |
| `knowledge_search` | 检索已挂载知识库 | 不联网，不读任意本地文件 |
| `ask_user` | 向用户询问补充信息 | 只补充信息，不代表授权 |
| `confirm_action` | 对具体高影响动作做确认 | 不执行业务动作，只产生确认结果 |
| `sandbox_execute` | 沙箱执行代码或命令 | 默认只能访问 workspace，默认禁网 |
| `send_message` | 发邮件、IM、短信或通知 | 只做消息发送，不做工单、CRM、支付等业务写入 |

### 4.3 不作为 P0 原子工具的能力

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

开发者自定义工具用于承接业务语义明确、平台不适合统一抽象的动作。

典型示例：

- `github.create_issue`
- `jira.transition_ticket`
- `crm.update_customer_stage`
- `notion.update_page`
- `stripe.create_payment`
- `procurement.submit_order`

### 5.2 自定义工具必须声明的内容

每个自定义工具必须声明：

1. 工具用途
2. 映射的能力权限
3. 输入参数
4. 哪些参数影响权限边界
5. 默认控制策略
6. 审计要求
7. 运行环境
8. 依赖的 token / secret 引用

### 5.3 自定义工具示例

#### CRM 更新工具

```text
tool_id: crm.update_customer_stage
required_capabilities:
  - external.update
permission_relevant_parameters:
  - customer_id
  - stage
default_control:
  require_user_confirm: true
```

#### 支付工具

```text
tool_id: stripe.create_payment
required_capabilities:
  - payment.pay
permission_relevant_parameters:
  - amount
  - currency
  - payee
default_control:
  require_admin_approval: true
  audit_level: full
```

---

## 6. 三层权限模型

### 6.1 第一层：能力权限

能力权限描述：

> Agent 被允许做哪一类事情。

它是跨工具、跨 Agent、跨开发者的统一治理语义。能力权限不要求与原子工具一一对应，应覆盖平台原子工具、自定义工具和托管连接器的常见动作类型。

#### 6.1.1 Agent 行为类

| 能力权限 | 含义 |
|---|---|
| `agent.plan` | Agent 是否允许生成、展示或更新执行计划 |
| `agent.ask` | Agent 是否允许为完成任务主动发起澄清问题 |

说明：

- `agent.plan` 适合“先规划、不执行”的低风险模式；
- `agent.ask` 是产品层 Ask 能力，也可与 `user.ask` 在实现上合并。

#### 6.1.2 资源访问类

| 能力权限 | 含义 |
|---|---|
| `workspace.read` | 读取授权 workspace 文件 |
| `workspace.write` | 写入授权 workspace 文件 |
| `workspace.delete` | 删除授权 workspace 文件 |
| `web.read` | 搜索或读取外部公开信息 |
| `knowledge.read` | 检索已挂载知识库 |

#### 6.1.3 用户交互与审批类

| 能力权限 | 含义 |
|---|---|
| `user.ask` | Agent 是否允许主动向用户提问补充信息 |
| `user.confirm` | Agent 是否允许触发当前用户确认流程 |
| `admin.approval` | Agent 是否允许触发企业管理员、团队负责人或审批流确认 |

说明：

- `user.ask` 不等于审批；
- `user.confirm` 不等于业务动作，只代表当前用户确认；
- `admin.approval` 用于企业审批、主管审批、双人审批等组织流程；
- 它们属于交互 / 控制类能力。

#### 6.1.4 执行类

| 能力权限 | 含义 |
|---|---|
| `sandbox.execute` | 在受控沙箱中执行代码或命令 |

#### 6.1.5 外发与发布类

| 能力权限 | 含义 |
|---|---|
| `message.send` | 发送邮件、IM、短信、通知等消息 |
| `content.publish` | 发布内容到外部平台、社媒、官网、知识库或公开空间 |

#### 6.1.6 外部业务变更类

| 能力权限 | 含义 |
|---|---|
| `external.create` | 创建外部业务对象 |
| `external.update` | 修改外部业务对象 |
| `external.delete` | 删除外部业务对象 |

示例：

- 创建 GitHub Issue：`external.create`
- 更新 CRM 客户阶段：`external.update`
- 删除 Notion 页面：`external.delete`

#### 6.1.7 工单与任务类

| 能力权限 | 含义 |
|---|---|
| `ticket.create` | 创建工单、Issue、客服单、任务 |
| `ticket.update` | 修改工单状态、优先级、负责人、标签等 |
| `ticket.close` | 关闭工单、任务或 Issue |

说明：具体工具仍应是 `github.create_issue`、`jira.transition_ticket`、`zendesk.close_ticket` 等语义明确的业务工具。

#### 6.1.8 订单与支付类

| 能力权限 | 含义 |
|---|---|
| `order.create` | 创建订单、采购单、预约单、服务申请等商业承诺 |
| `order.update` | 修改订单、采购单或预约单 |
| `order.cancel` | 取消订单、采购单或预约单 |
| `payment.pay` | 支付、扣款、转账、充值、续费 |
| `payment.refund` | 退款、撤销支付、冲正 |
| `payment.subscribe` | 创建、修改或续费订阅 |

说明：

- 支付和下单应拆开。下单可能尚未付款，但已经形成商业承诺；
- 一期产品展示可把它们聚合为“支付 / 订单类高风险能力”。

#### 6.1.9 数据与身份类

| 能力权限 | 含义 |
|---|---|
| `data.export` | 导出数据到文件、外部系统或可下载 artifact |
| `data.import` | 从外部系统或文件批量导入数据 |
| `secret.read` | 读取密钥、token、凭据或敏感配置，默认禁止 |
| `identity.act_as_user` | 以用户身份访问外部系统或执行操作 |

说明：

- `secret.read` 默认不应授予 Agent，大多数场景应通过 `auth_ref` 间接使用凭据；
- `identity.act_as_user` 用于区分“平台服务账号调用”和“以用户身份调用”。

---

### 6.2 第二层：工具权限定义

工具权限定义描述：

> 某个工具本身需要哪些能力权限、哪些入参会影响权限边界，以及默认如何控制。

一个工具可以映射一个或多个能力权限。

#### 6.2.1 原子工具能力映射

| 工具 | 映射能力权限 |
|---|---|
| `web_search` | `web.read` |
| `web_read` | `web.read` |
| `workspace_file` | `workspace.read` / `workspace.write` / `workspace.delete` |
| `knowledge_search` | `knowledge.read` |
| `ask_user` | `user.ask` |
| `confirm_action` | `user.confirm`，企业场景可触发 `admin.approval` |
| `sandbox_execute` | `sandbox.execute`，可叠加 `workspace.read/write`、`web.read` |
| `send_message` | `message.send`，通常叠加 `user.confirm` |

#### 6.2.2 自定义工具能力映射

| 工具 | 映射能力权限 |
|---|---|
| `github.create_issue` | `ticket.create`，必要时叠加 `external.create` |
| `jira.transition_ticket` | `ticket.update`，必要时叠加 `external.update` |
| `crm.update_customer_stage` | `external.update` |
| `notion.delete_page` | `external.delete` |
| `stripe.create_payment` | `payment.pay` |
| `stripe.refund_payment` | `payment.refund` |
| `procurement.submit_order` | `order.create`，必要时叠加 `payment.pay` |

#### 6.2.3 工具权限定义字段

工具权限定义建议包含：

| 字段 | 含义 |
|---|---|
| `tool_id` | 工具唯一标识 |
| `tool_type` | `atomic` / `custom` / `connector` |
| `required_capabilities` | 工具需要的能力权限 |
| `parameters` | 工具入参定义 |
| `permission_relevant_parameters` | 会影响权限边界的参数 |
| `default_control` | 默认用户确认、管理员审批、沙箱、审计策略 |
| `audit_level` | 审计等级 |

说明：

- 不再把 `operations` 作为必填独立字段；
- 如果工具存在动作选择，应建模为权限相关参数，例如 `action=create/update/delete`；
- 平台再根据 `action` 映射到对应能力权限和控制策略。

#### 6.2.4 工具可用性与参数权限必须放在一起

工具级配置不应只表达是否启用，还必须表达参数范围。

示例：

```text
workspace_file:
  enabled: true
  action: list/read/write   # action 是权限相关参数，不是独立 operations 体系
  read_scope: workspace/input/**
  write_scope: workspace/output/**
  overwrite: false
  delete: false
```

```text
send_message:
  enabled: true
  channels: email/slack
  recipients: company_users_only
  attachments: workspace/output/**
  require_confirm: true
```

---

### 6.3 第三层：权限配置 / 控制策略方案

第三层描述当前 Agent 在当前用户、企业和场景下最终采用的权限方案。

它包含：

1. 能力权限配置
2. 工具是否启用
3. 工具动作参数范围
4. 工具参数范围
5. 用户确认 / 管理员审批 / 沙箱 / 审计策略

---

## 7. 各方配置方案

### 7.1 平台配置

平台负责定义基础规则：

1. 能力权限全集
2. 原子工具全集
3. 原子工具到能力权限的映射
4. 默认权限方案
5. 平台安全底线
6. 运行时权限校验规则

平台底线示例：

- `order.*` 默认不可自动执行；
- `payment.*` 默认不可自动执行；
- `sandbox_execute` 默认禁网；
- `workspace_file` 默认不能访问 workspace 外路径；
- `send_message` 默认需要确认；
- `admin.approval` 只能由企业策略或平台策略触发，开发者不能绕过；
- token / secret 不得明文进入 trace。

### 7.2 企业配置

企业定义组织级上限。

示例：

- 禁止 `order.create`
- 禁止 `payment.*`
- 禁止 `external.delete`
- 禁止 `secret.read`
- 消息不得发送到组织外部
- `sandbox_execute` 必须禁网
- `web.read` 只能访问白名单域名
- 所有 `message.send` 必须用户确认
- 所有 `external.update` 必须管理员审批

### 7.3 开发者配置

开发者声明 Agent 所需工具和推荐权限方案。

开发者可以提供多个预设方案，例如：

- 只读分析
- 联网研究
- 生成报告
- 生成报告 + 发送前确认

开发者配置只是建议，不能突破平台和企业限制。

### 7.4 用户配置

用户在安装或运行 Agent 时选择权限方案。

用户可以：

1. 选择平台默认方案；
2. 选择开发者推荐方案；
3. 在企业允许范围内自定义方案。

用户可配置项包括：

- 是否只允许 Plan、不允许执行工具
- 是否允许 Agent 主动 Ask / 询问补充信息
- 是否允许联网
- 是否允许写文件
- 是否允许执行沙箱
- 是否允许发送消息
- 是否允许触发用户确认
- 是否允许触发管理员审批
- 路径范围
- 域名范围
- 收件人范围
- 金额范围
- 是否每次确认

---

## 8. 平台默认权限方案

平台默认权限方案应覆盖从“只规划不执行”到“高风险审批”的常见模式。用户看到的是产品化方案，底层落到能力权限、工具开关、参数范围和控制策略。

### 8.1 Plan only

允许：

- `agent.plan`
- `agent.ask`
- `user.ask`

禁止：

- 所有工具执行
- 联网
- 文件写入
- 外发
- 外部业务变更
- 订单 / 支付

适合：

- 用户先让 Agent 给出执行计划；
- 企业要求高风险任务先走人工确认；
- 新安装 Agent 的默认安全模式。

### 8.2 Ask only

允许：

- `agent.ask`
- `user.ask`

禁止：

- 所有外部工具执行
- 文件写入
- 外发
- 支付 / 订单

适合：

- 需求澄清；
- 表单式任务收集；
- Agent 在缺少输入时先补充信息。

### 8.3 离线只读

允许：

- `agent.plan`
- `workspace.read`
- `knowledge.read`
- `user.ask`

禁止：

- `web.read`
- `workspace.write`
- `workspace.delete`
- `sandbox.execute`
- `message.send`
- `external.*`
- `ticket.*`
- `order.*`
- `payment.*`

### 8.4 联网研究

允许：

- `agent.plan`
- `web.read`
- `workspace.read`
- `knowledge.read`
- `user.ask`

禁止：

- 写文件
- 删除文件
- 执行沙箱
- 外发消息
- 外部业务变更
- 支付
- 下单

### 8.5 文件产出

允许：

- `agent.plan`
- `workspace.read`
- `workspace.write`
- `knowledge.read`
- `user.ask`

限制：

- 只能写 `workspace/output/**`
- 默认禁止覆盖
- 禁止删除

### 8.6 数据处理沙箱

允许：

- `agent.plan`
- `sandbox.execute`
- `workspace.read`
- `workspace.write`
- `user.ask`

限制：

- 沙箱默认禁网
- 只能访问 workspace
- 只能写 `workspace/output/**`

### 8.7 外发前确认

允许：

- `agent.plan`
- `message.send`
- `user.confirm`
- `workspace.read`
- `knowledge.read`

限制：

- 发送前必须确认
- 收件人受 allowlist 限制
- 附件只能来自 `workspace/output/**`

### 8.8 外部业务变更审批

允许：

- `external.create`
- `external.update`
- `ticket.create`
- `ticket.update`
- `user.confirm`
- `admin.approval`

限制：

- 默认必须用户确认；
- 企业可要求管理员审批；
- 禁止 `external.delete`，除非企业显式允许；
- 所有变更必须记录修改前后摘要。

### 8.9 订单 / 支付强审批

允许：

- `order.create`
- `order.update`
- `order.cancel`
- `payment.pay`
- `payment.refund`
- `payment.subscribe`
- `user.confirm`
- `admin.approval`

限制：

- 默认关闭；
- 启用时必须用户确认；
- 企业场景必须管理员审批；
- 金额、币种、收款方、供应商必须受限；
- 全量审计。

### 8.10 企业严格模式

允许：

- `agent.plan`
- `workspace.read`
- `knowledge.read`
- `user.ask`

默认禁止：

- 联网
- 写文件
- 删除
- 执行
- 外发
- 外部业务变更
- 支付
- 下单

---

## 9. 权限配置合成

权限来源优先级：

```text
平台安全底线 > 企业配置 > 用户配置 > 开发者默认配置 > 平台默认建议
```

合成规则：

1. 禁止优先于允许；
2. 上层配置优先于下层配置；
3. 范围取交集；
4. 阈值取更严格值；
5. 确认 / 审批取更严格策略；
6. 最终生成 `effective_policy`。

确认 / 审批强度建议按以下顺序递增：

```text
auto_allow < user_confirm < admin_approval < dual_approval < deny
```

其中：

- `user_confirm`：当前用户确认；
- `admin_approval`：企业管理员、主管或审批流确认；
- `dual_approval`：用户确认 + 管理员审批；
- `deny`：直接拒绝。

`effective_policy` 是运行时唯一可信权限依据。

---

## 10. 权限校验流程

每次工具调用必须走统一权限校验。

校验顺序：

```text
1. Agent 发起工具调用
2. 平台读取工具权限定义
3. 检查工具是否在 effective_policy 中启用
4. 检查 required_capabilities 是否被允许
5. 检查本次动作参数是否映射到被允许的能力权限
6. 检查本次入参是否在参数权限范围内
7. 判断是否触发用户确认 / 管理员审批 / 沙箱 / 审计策略
8. 如需用户确认，触发 confirm_action；如需管理员审批，触发企业审批流
9. 确认通过后执行工具
10. 记录 trace、参数摘要、结果摘要、权限决策
11. 如果失败，返回结构化 error observation
```

一句话：

> **先查工具，再查能力，再查动作参数和参数范围，再查控制策略，最后执行。**

---

## 11. 使用案例

### 11.1 市场研究 Agent

使用工具：

- `web_search`
- `web_read`
- `workspace_file`
- `knowledge_search`

推荐权限方案：

1. 只读研究：只检索知识库和已授权文件；
2. 联网研究：允许搜索和读取网页；
3. 联网研究 + 输出报告：允许写 `workspace/output/**`。

典型校验：

```text
web_read(url)
→ 检查 web_read 是否启用
→ 检查 web.read 是否允许
→ 检查 url 是否在允许域名
→ 执行读取并记录 trace
```

### 11.2 数据分析 Agent

使用工具：

- `workspace_file`
- `sandbox_execute`
- `ask_user`

推荐权限方案：

- 数据处理沙箱

限制：

- 沙箱默认禁网；
- 只能访问 workspace；
- 输出只能写 `workspace/output/**`。

### 11.3 客服回复 Agent

使用工具：

- `knowledge_search`
- `ask_user`
- `confirm_action`
- `send_message`

推荐权限方案：

1. 只生成草稿；
2. 生成草稿 + 发送前确认；
3. 企业客服审批模式。

典型校验：

```text
send_message(to, body)
→ 检查 message.send 是否允许
→ 检查 send_message 是否启用
→ 检查 to 是否在允许范围
→ 触发 confirm_action
→ 用户确认后发送
→ 记录完整审计
```

### 11.4 CRM 更新 Agent

自定义工具：

- `crm.update_customer_stage`

能力权限：

- `external.update`

参数权限：

- `customer_id` 必须在授权客户范围内；
- `stage` 必须在允许枚举内；
- 批量更新需要管理员审批。

### 11.5 支付 / 采购 Agent

自定义工具：

- `stripe.create_payment`
- `procurement.submit_order`

能力权限：

- `order.create`
- `payment.pay`

默认控制：

- 默认禁用；
- 启用后必须审批；
- 金额、币种、收款方必须受限；
- 全量审计。

### 11.6 内容发布 Agent

自定义工具：

- `notion.publish_page`
- `wordpress.publish_post`
- `linkedin.publish_post`

能力权限：

- `content.publish`

默认控制：

- 默认需要用户确认；
- 企业可限制发布平台、账号和可见范围；
- 公开发布必须记录最终内容快照。

### 11.7 工单处理 Agent

自定义工具：

- `github.create_issue`
- `jira.transition_ticket`
- `zendesk.close_ticket`

能力权限：

- `ticket.create`
- `ticket.update`
- `ticket.close`

默认控制：

- 创建普通工单可用户确认后执行；
- 关闭工单或提高优先级可要求管理员审批；
- 目标项目、队列、负责人必须受参数约束。

---

## 12. 越权处理

### 12.1 声明权限与实际行为不一致

如果开发者声明工具只需要 `workspace.read`，但实际代码调用支付 API、下单接口或外部写接口，应通过以下机制处理：

1. 发布前代码审核；
2. 工具声明审核；
3. SDK 强制入口；
4. 出网代理 / API 网关；
5. 沙箱限制；
6. 运行时 trace；
7. 异常行为审计。

一期重点应先做：

- 工具声明完整性；
- 参数权限校验；
- SDK 强制入口；
- 沙箱和网络边界；
- 审计留痕。

更底层的系统调用观测可以作为后续能力。

### 12.2 参数越权

如果工具被允许，但参数越界，应拒绝执行。

示例：

```text
workspace_file.write(path=/etc/hosts)
→ path 不在 workspace 范围
→ 拒绝执行
```

```text
send_message(to=external@example.com)
→ 收件人不在 allowlist
→ 拒绝或请求更高审批
```

### 12.3 结构化错误返回

工具调用失败或越权时，不应直接导致线程崩溃，而应返回结构化错误观察。

示例：

```text
status: error
error_code: PERMISSION_DENIED
message: workspace.delete is denied by enterprise policy
retryable: false
```

模型可以基于错误结果自我修正。

---

## 13. 完整使用流程

### 第一步：平台定义基础体系

平台定义：

- 能力权限全集；
- 原子工具全集；
- 原子工具能力映射；
- 默认权限方案；
- 平台安全底线；
- 权限校验流程。

### 第二步：开发者创建 Agent

开发者选择原子工具，并声明自定义工具。

例如：

- 使用 `web_search`、`web_read`、`workspace_file`；
- 定义 `crm.update_customer_stage`；
- 声明 `external.update`、`ticket.update`、`order.create` 或 `payment.pay` 等能力权限；
- 声明参数和默认确认策略。

### 第三步：开发者提供推荐权限方案

开发者提供：

- 只读模式；
- 联网研究模式；
- 生成报告模式；
- 外发前确认模式。

### 第四步：平台审核

平台审核：

- 工具声明是否完整；
- 能力映射是否合理；
- 参数权限是否清楚；
- 高风险动作是否有控制策略；
- 是否存在声明与行为不一致风险。

### 第五步：企业设置组织策略

企业配置组织上限。

例如：

- 禁止 `order.create`；
- 禁止 `payment.*`；
- 禁止 `external.delete`；
- 只允许访问白名单域名；
- 发送消息必须确认。

### 第六步：用户选择权限方案

用户选择平台方案、开发者方案，或在企业范围内自定义。

用户看到的是产品化说明，而不是底层字段。

### 第七步：生成最终有效权限

平台合成所有配置，生成 `effective_policy`。

### 第八步：Agent 运行

Agent 每次调用工具时，平台进行：

- 工具校验；
- 能力校验；
- 动作参数校验；
- 参数校验；
- 控制策略校验；
- 审计记录。

### 第九步：确认、审批、执行

如果触发高影响动作：

- 通过 `confirm_action` 请求用户确认；
- 或触发企业审批流；
- 必要时执行用户确认 + 管理员审批；
- 参数变化后必须重新确认。

### 第十步：记录与复盘

所有关键调用记录到 trace：

- 工具名；
- 能力权限；
- 参数摘要；
- 权限决策；
- 确认 / 审批记录；
- 执行结果；
- 错误信息；
- 耗时和成本。

---

## 14. 总结

Agent 工具权限体系应避免把所有能力都做成平台原子工具，也不能只靠工具开关做粗粒度授权。

最终建议是：

```text
原子工具保持少而清晰
业务动作交给自定义工具
能力权限用于跨工具统一治理
工具权限用于控制工具可用性和参数范围
控制策略用于确认、审批、沙箱和审计
运行时基于 effective_policy 做强制校验
```

一句话总结：

> **能力权限定义能做什么，工具权限定义用什么做和怎么做，控制策略定义做到什么程度需要确认、审批、沙箱或审计。**
