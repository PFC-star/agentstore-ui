# 资源、CLI、原型与 Demo 未解决冲突

本文只保留尚未完成对齐的事项。已在资源文档、CLI、canonical 原型和旅游 Demo 中完成对齐的条目已删除。

Ability、Node 和 Test 文档已经按当前目标结构书写，不再保留编辑阶段标题。原型尚未实现的新交互统一记录在 [`docs/TODO.md`](../TODO.md)。

## 1. 遗留命令实现仍与文档冲突

**对齐基准：以当前资源和 CLI 文档为准。**

canonical 命令层、资源文档和 Demo 已使用新协议，但 `原型/devkit/commands/handlers.py`、部分旧 runtime 测试和 `core/migrate.py` 仍包含：

- Workflow 资源与 `trismind/generated/workflows/`；
- `ability.md`、旧版项目级指令文件、`requirements.md` 和 `dod.md`；
- `tool.yaml`、`retryable` 和旧 Tool 模板；
- `capability_permissions`、`auto_permissions`、`host_controls` 和 `per_capability`；
- 旧版指令变量渲染、项目级 `requirements.md` 和旧 Knowledge 复制流程。
- `core/layout.py` 仍保留 `ability.md`、Tool README 和平铺 `tools/mcp/<name>.yaml` 的旧路径访问器；
- MCP 服务仍接受旧的工具 mapping 写法，与当前只文档化 list 写法不一致。

需删除或隔离这套遗留入口，确保用户不会进入与 canonical CLI 不同的第二套资源协议。不需要为旧 Config 或旧资源提供迁移兼容。

## 2. Policy 运行时裁决尚未实现

**对齐基准：以 [`policy.yaml`](policy-yaml.md) 文档为准。**

canonical 已能创建和校验 `default`、`capabilities`、`network`，但运行时还缺少：

- 将 `auto` 解析为 `allow`、`user_confirm` 或 `deny` 的风险裁决器；
- `network.allow_hosts` 和 `network.deny_hosts` 的真实主机匹配；
- deny 优先级、审计日志和失败回退。

## 3. MCP 仍是模拟连接

**对齐基准：字段结构以当前 canonical 原型为准，连接和安全行为以文档为准。**

- `discover` 读取内置 catalog，没有真实连接 MCP 并发现工具；
- `connect` 只校验环境变量并写入连接状态，没有完成真实握手或 OAuth；
- `timeout.connect_sec` 和 `timeout.tool_sec` 尚未被连接器和工具调用实际消费；
- `auth.token_env` 还需与 Config 安全存储注入链路连通，不能只依赖当前进程环境。

## 4. Knowledge 检索模式没有真实区分

**对齐基准：以 [`retrieval.yaml`](retrieval-yaml.md) 文档为准。**

`top_k`、`score_threshold`、`max_chunks` 已被 preview 消费，但 `semantic`、`keyword` 和 `hybrid` 目前都走同一套 token 匹配。需实现文档所述的三种检索语义，或在真实检索后端接入前明确标记为 prototype preview。

## 5. Test 没有真实执行 Agent

**对齐基准：以 [Test CLI](../cli/4-4-project-commands.md#test) 的最终行为为准。**

Test schema、列表、记录和 `expect_contains` 已对齐，但 `PrototypeRuntime` 只生成固定响应，不会真实执行 Manager Agent、Ability、Node、Tool 或 Knowledge。Demo Test 通过不能证明这些资源已被正确消费。

## 6. CLI 输出尚未全部由快照锁定

**对齐基准：交互与字段以原型为准，文档示例必须从原型实际输出更新。**

主要字段已对齐，但尚未对所有资源的大小写、标点、空行、动态表格间距、确认页顺序、删除摘要、Test 失败 diff 和 MCP 日志建立逐字符 golden snapshot。

## 7. YAML 序列化还没有逐字符合同

**对齐基准：语义以资源文档为准；CLI 自动生成文件的排版以 canonical dumper 为准。**

当前文档、Demo 和 canonical 都使用两个空格缩进，且没有已知 Tab 或行尾空格。但手写文档示例与 `dump_yaml` 在引号、空行、块文本和列表排版上尚未用 golden files 锁定。

## 8. 真实端到端消费还未完成

**对齐基准：以文档所描述的用户结果为准。**

Demo 已通过 schema 校验并能正确 build，但还没有一条真实运行链同时证明 Manager Agent 选择 Ability、Ability 选择 Node、Node 加载 Skill/Tool/Knowledge、Policy 裁决 Tool/MCP，以及 Test 对真实响应执行断言。
