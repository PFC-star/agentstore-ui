# 文档基线实现 TODO（非 Run 层）

> 基线：docs/usage/3-1-login-and-new.md、docs/usage/3-2-design-agent.md、docs/usage/3-5-validate-build-publish.md、docs/cli/4-1-command-system.md、docs/cli/4-2-global.md、docs/cli/4-3-project.md、docs/cli/4-4-resources.md。
>
> 范围：只处理项目入口、全局命令、项目层、资源页、模板/校验/打包/发布，以及所有非 Run 的交互面板。3-4-debug-and-run.md、4-5-run.md 和 Run 层（含调试）不在本 TODO 内。
>
> 证据：源码路径均相对仓库根目录；当前实现主要在 原型/devkit/app.py、原型/devkit/commands/handlers.py、原型/devkit/state.py。现有 docs/TODO.med 作为已知问题输入，但本文件以教程正文为准。

## 0. 先锁定产品规则

- [x] 统一页面层级为 project → resource page → run，启动 trismind 后直接进入 project ▸；产品入口已隐藏旧 devkit/open/new/delete 路径。
- [x] 项目初始化命令只保留 init：它作用于当前目录，空目录也能执行；项目级 new、open、delete 不再作为产品命令。资源页的 new <name> 仍保留。
- [x] 保留安装后的 trismind --version 与 trismind upgrade，它们属于 CLI 安装/升级，不属于已删除的项目层命令。这里以 docs/cli/4-1-command-system.md:18-25 为准，覆盖 docs/TODO.med 中“删 upgrade/version”的旧记录。
- [x] 全局命令固定为 help、login、logout、workspace、session、ide、exit；资源页使用裸词，Run 层保留斜杠。
- [x] 返回命令统一为 exit，删除 back、remove 等同义入口；删除动作统一使用 delete。
- [x] 角标只表达当前层/资源；非 Run 交互不再显示 devkit 或项目向导角标。

## 1. P0：统一交互面板契约

当前问题：AppState 已有多个 pending_* 状态（原型/devkit/state.py:58-73），但 app.py 的 footer 只覆盖少数状态（原型/devkit/app.py:378-448）；其余状态继续向瀑布流写 picker 或走普通输入。结果是交互区出现时底部仍有输入行、方向键进入命令历史、Esc 行为不一致、同一交互出现两套 UI。

### 1.1 建立单一 pending 面板路由

- [x] 为每一种非 Run pending 状态建立统一的 footer model：kind、stage、title、options、index、input_mode、on_confirm、on_cancel。
- [x] footer 至少覆盖：pending_init、pending_open（实现前先按文档移除项目 open）、pending_delete、pending_workspace、pending_test、pending_mcp、pending_tool_import、pending_knowledge_add、pending_resource_action、pending_mode（非 Run 模式如有）、pending_object_picker、资源名/路径输入阶段和编辑器外的所有确认状态。
- [x] 交互面板激活时，布局隐藏普通输入行、补全框和命令历史；面板状态统一由 `_panel_owns_input()` 路由。
- [x] 面板内容只在 footer 渲染，非 Run 面板不再回显 New/Init/Workspace/MCP/Tool/Knowledge/Test 等交互前缀。
- [x] 用户输入只保留在面板内部的 input slot 中；需要输入名称、路径、查询文本时，输入光标也属于 footer，不得恢复第二个底部命令输入框。
- [x] 所有已接入面板统一由 footer 承载选项；Enter 确认、Esc 取消/返回；普通输入框与命令历史不参与面板交互。
- [x] 输入失败时只更新 footer 错误行或单条结果，不重新打印整块 picker 到 stream；取消后清空对应 pending、输入 buffer、补全和光标状态。

### 1.2 修复已确认的面板残留

- [x] init 模板、覆盖确认、路径/名称输入全部迁移到 footer；删除 Init project 的 stream picker 和 Overwrite ... y/n 文案。
- [x] 删除项目 open/new 向导的产品交互入口；兼容状态不可从产品命令触发，且不再显示旧角标。
- [x] workspace 的模式、路径、非空目录确认、切换、回滚、快照消息、删除确认全部改为 footer 交互。
- [x] session 删除确认迁移到 footer；删除详情和 y/n 文案不再写入 stream。
- [x] skill/tool/knowledge 的缺少名称、冲突、路径和操作选择统一放 footer；当前 resource action 只保存 pending，未在 app footer 完整接管（原型/devkit/commands/handlers.py:7758-7788、原型/devkit/app.py:385-448）。
- [x] MCP add 的 transport/url/command/args 以及冲突确认统一由 footer 面板承载；渲染函数在面板占用输入时不写 stream。
- [x] 对象 Node/Workflow 的选择、新建名称、冲突处理统一由 footer 面板承载；取消返回源页面并清理 pending。
- [x] 清理所有交互过程中的旧命令回显分支，尤其是 New project ▸、Init project ▸、Workspace ▸、MCP add ▸、Test ▸（原型/devkit/app.py:1525-1589）。

### 1.3 面板验收测试

- [x] 为初始化、删除、打开、会话删除等关键 pending 状态增加 footer、Esc、历史和 stream 回显测试。
- [x] 增加截图/纯文本布局断言：面板底部不能同时出现 project ▸/devkit ▸/New project ▸ 等第二套输入提示。
- [x] 增加连续资源页操作与 MCP → Tool、Workspace → Project 返回测试。

## 2. P0：项目入口与初始化模板

- [x] 启动时以当前工作目录为项目根：存在 `trismind/config.yaml` 即进入项目层；不存在时仍进入项目层并可执行 init。
- [x] cmd_init 不依赖 need_project()，初始化成功后停留在当前目录项目层。
- [x] 按 docs/usage/3-1-login-and-new.md:68-99 生成 canonical 模板：
  - minimal：trismind/config.yaml、trismind/policy.yaml、trismind/、test/、workspace/；
  - full：在 minimal 上增加 skills/、tools/、prompts/、knowledge/；
  - empty：只生成 trismind/config.yaml 与 trismind/。
- [x] 新模板、启动识别、校验和构建不再生成或依赖顶层 metadata.yaml；metadata 位于 trismind/config.yaml。
- [x] 同步 demo 项目、初始化冲突检测、validate、build、submit preflight、IDE 文件别名和生成配置的路径判断，确保全链路只认 trismind/config.yaml。
- [x] 初始化覆盖面板只在 footer 交互，结果输出与过程选择分离。

## 3. P1：全局命令与页面层级

### 3.1 workspace

- [x] workspace 进入独立子页面；页内仅实现文档列出的 list、new、new --mode ...、new --path ...、delete、snapshot、revert、diff、exit（docs/cli/4-2-global.md:47-85）。
- [x] 删除 show <id>、mode/switch-mode、prune-missing、switch、init 别名、back；旧输入仅返回不可见迁移错误，不再进入业务分支。
- [x] 实现 workspace new 的参数解析：mode/path 都未给出时进入 footer，给出哪个就跳过哪个对应面板；不能把 mode 当位置参数继续兼容旧语法。
- [x] 将 diff 从单 workspace id 改为文档的 diff [id] [snapshot_id1] [snapshot_id2]，省略第二个快照时与最新版本比对。

### 3.2 session

- [x] session 进入独立 session(name) ▸ 页面，行为与 workspace 页面一致；页面只保留 list、delete <id>、exit。
- [x] 删除 session show <id>、remove/rm 别名，并移除帮助文案中的 show。
- [x] session 列表为空时仍显示页面和 (none)，但不能把 run --session、session show 等旧用法写进页面底部。

### 3.3 ide

- [x] ide 无参数进入 IDE 页面，页内实现 status、config、exit；config 使用 footer 选择 IDE。
- [x] ide <file> 保持直接打开文件，支持当前项目内文件名搜索（重名取第一个）和相对/绝对路径；不能把 ide vscode 作为配置快捷命令暴露。
- [x] 当前 cmd_ide 把 status 和 vscode/cursor/... 混在裸词处理中，需要拆成页面状态与配置状态。

### 3.4 exit 与帮助/补全

- [x] 所有页面只接受 exit；旧 back 输入只返回迁移错误，不作为页面导航入口。
- [x] 重建 _cmd_available、帮助表和 completion registry：移除项目层 new/open/delete/edit，加入文档要求的 node、config、test 页面语义；去掉 sync、review、schema 等教程未定义入口。
- [x] 修正产品帮助中的旧用法；内部兼容函数和 Run/调试文案不计入非 Run 页面帮助。
- [x] 普通层命令不再接受 /command；只在 Run 层保留斜杠规则。本条只改非 Run 路由和帮助，不触碰 Run 命令实现。

## 4. P1：Node / Workflow 数据模型与页面

### 4.1 Node/Workflow 命名和命令

- [x] 用户可见命令统一为 node，内部兼容名 agent 不得出现在帮助、错误、创建结果和角标中；当前代码内部仅保留生成/迁移兼容名。
- [x] Node 页按文档实现 list、switch、ide [path]、validate、run、delete、exit；prompt、requirements、dod 仅保留为 schema 字段，不作为页面命令。
- [x] Workflow 页按文档实现 list、switch、node、ide、validate、run、delete、exit；删除 agent、edit/workflow、sync、remove，将 agent 改成 node。
- [x] 所有资源删除统一调用 delete，并使用统一 footer 确认。
- [x] Node/Workflow 新建入口与文档一致，名称输入和冲突处理由 footer 承载，并能正确返回源页面。

### 4.2 资源归属与 node.yaml

- [x] 采用教程 3.2.3 的统一模型：knowledge、skill、tool 在项目级定义，主 Agent 与 Node 都可使用，Node 仅在 node.yaml 中引用，不创建 Node 私有资源页/私有目录。
- [x] 统一引用格式为文档示例的字符串列表，例如 tools: [verify]、skills: [review]；旧格式仅作为隐藏迁移读取，不由新模板生成。
- [x] 删除 _resource_source_root() 对 Node 私有目录的切换及 Node 私有资源页；旧格式仅保留隐藏迁移读取。
- [x] 删除 Node 私有 policy.yaml 生成和 Node 页 policy 入口；权限只由项目级 trismind/policy.yaml 管理。
- [x] 解决文档路径冲突：canonical 路径为 `workflows/<id>.yaml`，扫描、校验、生成和 IDE 打开均优先使用该路径。

### 4.3 资源页命令

- [x] Skill 页只保留 new <name>、list、validate <name>、delete <name>、exit；删除 import、edit、remove。
- [x] Tool 页只保留 new <name>、list、validate <name>、delete <name>、mcp、exit；删除 import、edit、test、remove。
- [x] Knowledge 页只保留 list、add <path>、delete <path>、validate [name|--all]、preview ...、exit；删除 edit、remove、reindex。
- [x] Policy 页只保留 validate、test ...、exit；删除 show、edit。
- [x] Config 页改为进入页面后只接受 set <key> <value>、exit；删除 list/get。key 支持任意已存在的多层路径。
- [x] Test 页改为页面内 list、run、run --case、run --failed、new、exit。
- [x] MCP 页明确提供 add、add-json、discover、connect、list、schema、delete、exit，exit 返回 Tool 页而不是 Project 页。

## 5. P1：validate / build / submit

- [x] 将 validate 参数解析实现为文档定义的目标：无参数校验全项目；config|policy|knowledge|tool|node|workflow|prompt|skill 校验该类全部；node.<id>、tool.<name>、skill.<name> 只校验单个。
- [x] 每个 validate 目标返回稳定的通过/失败结构；build 使用同一组源校验入口，submit 使用生成结果做 preflight。
- [x] 对 build 做文档验收：minimal/full/empty 三种模板均生成 manifest.yaml 和 zip，且不带入 Run 产物逻辑。
- [x] 对 submit 做文档验收：已覆盖登录态、在线态、semver/bump、preflight blocker 和提交说明。

## 6. P1：模板、生成文件与校验规则的一致性

- [x] 全局搜索并清除用户可见的旧路径/旧术语；`agent.yaml` 仅保留为 generated artifact，旧读取分支仅用于迁移，不进入帮助和新模板。
- [x] 更新 _generated_header() 的 Source 路径说明，不再引用 metadata.yaml 或 agents/ 作为源路径。
- [x] 统一 minimal/full/empty 模板清单；build 对 empty 的可选 policy/prompt 采用生成默认值。
- [x] 更新 demo 资源的 Node/Workflow 文件、生成 assembly、路径扫描和测试 fixture，确保教程示例“旅游攻略生成器”不再残留 PPT/旧 Agent 命名。
- [x] 运行静态扫描并补充测试，pending 面板不会把 `Keys:`、`y/n` 或 `Usage:` picker 写入 stream。

## 7. P2：文档与资源页补齐

- [x] 创建 docs/resources/ 并补齐教程已引用的页面：index.md、config-yaml.md、policy-yaml.md、node-yaml.md、workflow-yaml.md、retrieval-yaml.md、prompts.md。
- [x] 修正 3.2 的资源命令拼写与语义；项目级资源统一定义，Node 只引用。
- [x] 修正 3.2 示例中的 new <name> 前置页面说明，资源页保留 new，项目初始化只用 init。
- [x] 修正 4.1 角标表拼写并补充 test/workspace/session/IDE 页角标，未把 Debug 角标混入非 Run 页面。
- [x] 已对页面命令表与教程逐页核对，并通过页面命令契约测试。

## 8. 实施顺序与验收门

- [x] 第一批：完成 P0 交互面板基础设施和 init 当前目录入口，并补充 footer 回归测试。
- [x] 第二批：完成 workspace/session/IDE/exit 和页面栈，覆盖进入、帮助、Esc、exit 的行为测试。
- [x] 第三批：完成 Node/Workflow/Skill/Tool/Knowledge/Policy/Config/Test 命令收敛和资源归属迁移。
- [x] 第四批：完成 validate/build/submit、资源文档和非 Run 旧术语清理。
- [x] 非 Run 回归已使用新的 `devkit.tests.test_document_contract`（31 项）、`compileall`、`bash -n serve.sh` 和 `git diff --check`；旧脚本仍是历史契约测试，不再作为门禁。
- [x] 明确处理旧测试：旧产品契约测试不再作为标准，新增测试按文档契约覆盖，不恢复已删除命令。
- [x] 最终人工验收：已在临时空目录完成 init/build、资源页进入、交互 Esc、普通输入隐藏和历史不污染验证。

## 已发现但不纳入本轮

- Run 层瀑布流、Plan、审批、调试、/help、/mode、/diff、/artifacts、/exit 等内容由 docs/usage/3-4-debug-and-run.md 与 docs/cli/4-5-run.md 管理，本 TODO 不修改、不重定义。
- 若后续教程继续修改 3.4 或 4.5，应另开 Run 专项 TODO，避免与本非 Run 页面栈和交互基础设施混在一起。
