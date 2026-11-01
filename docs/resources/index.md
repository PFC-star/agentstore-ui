# 资源字段总目录

项目资源统一位于项目根目录：配置与权限在 `trismind/`，Ability 及其 Node、Skill、Tool、MCP、Knowledge 和 Prompt 由对应资源页管理。

- [config.yaml](config-yaml.md)：项目元信息、版本与运行默认值
- [policy.yaml](policy-yaml.md)：项目级权限策略
- [ability.yaml](ability-yaml.md)：Ability 定义与 Node 清单
- [ability.md](ability-md.md)：Ability 的选择与编排说明
- [node.yaml](node-yaml.md)：Node 定义、文件模型与共享资源引用
- [retrieval.yaml](retrieval-yaml.md)：Knowledge 检索配置（项目内复制或外部原地引用）
- [mcp-config.md](mcp-config.md)：MCP 服务器配置
- [skill-md.md](skill-md.md)：Skill 定义
- [tool-py.md](tool-py.md) / [tool-readme.md](tool-readme.md)：本地 Tool
- [prompts.md](prompts.md)：Prompt 文件约定

> `workflow.yaml` 是旧版资源模型的说明，不属于 4.1–4.5 的当前资源命令面。旧项目启动时会提示迁移，Workflow 文件保留原位。
