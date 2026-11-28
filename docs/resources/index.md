# 资源字段参考

Agent 项目使用不同资源分别描述项目配置、业务能力、执行步骤、工具、知识和权限。Manager Agent 选择 Ability，Ability 组织 Node，Node 按需引用 Skill、Tool、MCP 和 Knowledge；项目配置、Instructions 和 Policy 对整条执行链生效。首次了解这些概念时，建议先阅读 [TrisMind DevKit 总览](../overview.md)。

本页说明各类资源在项目中的位置，并提供对应的字段文档入口。创建、列出、删除和校验资源的操作见[资源管理命令](../cli/4-5-resource-commands.md)。

## 项目目录

目录图中的尖括号表示需要替换成实际名称的内容，不是路径的一部分。例如，将 Ability 命名为 `main` 后，`abilities/<ability_name>/ability.yaml` 的实际路径是 `abilities/main/ability.yaml`。`<source files>` 和 `<knowledge files or directories>` 表示该位置可以按项目需要放置一个或多个文件。

```text
<project>/
├── trismind/
│   ├── config.yaml                         # 项目信息、模型和运行默认值
│   └── policy.yaml                         # 能力权限和网络访问规则
├── instructions/
│   └── system.md                           # Manager Agent 的角色和行为准则
├── abilities/
│   └── <ability_name>/
│       ├── ability.yaml                    # Ability 的职责、Node 清单和调用规则
│       └── nodes/
│           └── <node_name>/
│               └── node.yaml               # Node 的任务、输入、完成条件和资源引用
├── skills/
│   └── <skill_name>/
│       ├── SKILL.md                        # Skill 的适用场景和执行步骤
│       ├── scripts/                        # 可选：Skill 使用的脚本
│       ├── references/                     # 可选：详细参考资料
│       ├── templates/                      # 可选：输出模板
│       └── assets/                         # 可选：图片等静态资源
├── tools/
│   ├── local/
│   │   └── <tool_name>/
│   │       ├── tool.py                     # 固定入口和 @tool 元数据
│   │       └── <supporting Python files>   # 可选：辅助实现模块
│   └── mcp/
│       └── <mcp_name>/
│           └── config.yaml                 # MCP 的连接、认证和工具权限
├── knowledge/
│   └── <knowledge_name>/
│       └── retrieval.yaml                  # 当前 Knowledge 的来源和检索参数
└── test/
    └── <test_name>.test.yaml               # 测试输入和预期结果
```

Knowledge 的源文件可以位于项目内其它目录，也可以使用项目外绝对路径；每个 Knowledge 用自己的 `retrieval.yaml` 登记来源和检索参数。本地 Tool 可以包含多个 Python 文件，但入口固定为 `tool.py`，具体写法见[本地 Tool](tool-py.md)。

## 名称规则

Ability、Node、Skill、本地 Tool、MCP 和 Knowledge 的名称会用于目录、配置字段、资源引用和 CLI 参数，同一个资源在这些位置必须使用相同名称。

名称必须以小写英文字母开头，后面可以使用小写英文字母、数字和下划线。例如 `main`、`collect_info` 和 `weather_query` 都是有效名称。名称不能使用大写字母、空格、中划线或以数字开头。

Ability 名称在整个项目内不能重复。Node 名称只需要在所属 Ability 内唯一，因此不同 Ability 可以各自拥有名为 `review` 的 Node。其他项目级资源的名称在各自资源类型内不能重复。

## 编辑方式

`trismind/config.yaml` 和 `trismind/policy.yaml` 可以通过 CLI 查看和修改单个字段，也可以使用 IDE 编辑完整文件。其他资源的 CLI 页面用于创建、列出、删除、发现或校验资源，文件正文通过 IDE 编写。

- Config 命令见[Config](../cli/4-5-resource-commands.md#config)，字段格式见 [config.yaml](config-yaml.md)。
- Policy 命令见[Policy](../cli/4-5-resource-commands.md#policy)，字段格式见 [policy.yaml](policy-yaml.md)。
- 按资源目标打开文件的方法见 [`ide <target>`](../cli/4-3-common-commands.md#打开文件)。
- 项目级检查见 [`validate`](../cli/4-4-project-commands.md#validate)。

## 字段文档

建议先确定项目配置和权限，再定义 Ability 与 Node，最后按 Node 的实际需要补充 Skill、Tool、MCP 和 Knowledge。

- [config.yaml](config-yaml.md)：项目信息、模型配置、运行默认值和环境变量
- [policy.yaml](policy-yaml.md)：能力权限和网络访问规则
- [ability.yaml](ability-yaml.md)：Ability 的职责、Node 清单和调用规则
- [node.yaml](node-yaml.md)：Node 的任务、输入、完成条件和资源引用
- [SKILL.md](skill-md.md)：Skill 目录、适用场景和正文规范
- [本地 Tool](tool-py.md)：Tool 配置、代码入口和源文件要求
- [MCP 配置](mcp-config.md)：MCP 的连接、认证和工具权限字段
- [retrieval.yaml](retrieval-yaml.md)：Knowledge 来源与检索配置
- [Instructions 文件](instructions.md)：Manager Agent 项目级指令的编写约定
- [测试用例](test-yaml.md)：测试输入和预期结果
