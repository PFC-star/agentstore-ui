# TrisMind DevKit 总览

TrisMind DevKit 用于把业务目标、执行步骤、工具、知识和权限组织成可运行、可检查的 Agent 项目。项目内容以文件形式保存在本地，您可以在 IDE 中直接查看和修改，也可以通过 CLI 创建资源、检查配置并运行 Agent。

## 核心理念

### 用明确分工组织复杂任务

一个 Agent 项目由多类资源协同完成任务，而不是把所有要求写进一段 Prompt。Manager Agent 负责理解用户目标并选择合适的 Ability；Ability 代表一项完整业务能力，并组织多个 Node 完成具体步骤；Node 再按需使用 Skill、Tool、MCP 和 Knowledge。

这种分层方式让每项职责都有明确位置。业务能力发生变化时，可以修改对应的 Ability 或 Node；操作方法需要复用时，可以沉淀为 Skill；需要连接外部系统时，可以使用本地 Tool 或 MCP，而不必重写整套 Agent。

[查看资源体系和项目目录](resources/index.md)

### 配置、执行与权限彼此分离

项目配置决定 Agent 的默认运行方式，Prompt 规定 Agent 如何理解任务和组织回答，Policy 则定义文件、网络及外部系统操作的权限上限。执行资源可以声明自己需要哪些能力，但不能绕过项目 Policy。

这种分离让业务逻辑保持清晰，也让高风险操作能够统一设置为直接允许、请求确认或拒绝。

[查看项目配置](resources/config-yaml.md) · [查看权限策略](resources/policy-yaml.md)

### 源文件可读、可校验、可复用

Ability、Node、Skill、Tool、MCP 和 Knowledge 都使用可读的 YAML 或 Markdown 文件描述。资源通过名称互相引用，CLI 可以在运行前检查文件结构、名称和引用关系，避免缺失资源或错误配置进入运行阶段。

[查看资源字段参考](resources/index.md) · [查看资源管理命令](cli/4-5-resource-commands.md)

## 一次请求如何执行

一次请求进入项目后，Manager Agent 先理解用户希望完成的目标，并选择最合适的 Ability。Ability 根据当前任务组织一个或多个 Node；Node 可以读取 Knowledge、遵循 Skill，并通过本地 Tool 或 MCP Tool 执行具体操作。

Node 的结果会返回所属 Ability。Ability 判断任务是否完成、是否需要补充信息或继续调用其他 Node，再把完整结果交回 Manager Agent。Manager Agent 最后按照项目 Prompt 整理并返回面向用户的响应。Policy 在整个过程中持续生效，对受控操作作出权限裁决。

## 从哪里开始

- 第一次创建项目：阅读[登录与新建项目](usage/3-1-login-and-new.md)。
- 了解项目由哪些文件组成：阅读[资源体系总览](resources/index.md)。
- 设计 Ability、Node 和执行资源：阅读[设计 Agent](usage/3-2-design-agent.md)。
- 查找 CLI 命令：阅读[命令体系](cli/4-1-command-system.md)。
- 查找具体配置字段：进入[资源字段参考](resources/index.md)。
