# 项目生命周期命令

项目写好后，需要依次确认它能通过检查、测试用例能跑通、能生成产物，最后提交到智能体商店并启动运行。本节介绍完成这条流程的五组命令，以及进入各类资源的入口。

- [validate](#validate)：检查项目结构和文件格式
- [test](#test待对齐-run-环节后修正)：管理并运行测试用例
- [build](#build)：生成本地构建产物
- [submit](#submit)：生成新版本并提交上架
- [run](#run)：启动 Agent
- [资源管理入口](#资源管理入口)：进入 Ability、Skill、Tool 等资源

这些命令都在 [project ▸](4-1-command-system.md#项目开发) 下输入，其中 `validate` 也可以在资源管理位置使用，`test` 会进入 `Test ▸`子命令界面。

## validate

`validate` 检查项目结构和文件格式，只读取项目源码，不修改任何文件。它支持两种用法：

- **省略 target**：校验范围由当前提示符决定。在 `project ▸` 校验整个项目，在某个资源位置只校验该资源。
- **指定 target**：在任意位置缩小或改变校验范围，例如 `validate skill` 只校验全部 Skill。

两种用法分别见下文。

### 省略 target

校验范围由当前提示符决定：

| 当前提示符 | `validate` 校验什么 |
|---|---|
| `project ▸` | 整个项目 |
| `Ability(name) ▸` | 当前 Ability，以及它下面的全部 Node |
| `Node(name) ▸` | 当前 Node |
| `Skill ▸` | 全部 Skill |
| `Tool ▸` | 全部本地 Tool 和 MCP 服务器 |
| `MCP ▸` | 全部 MCP 服务器 |
| `Knowledge ▸` | 全部 Knowledge |
| `Prompt ▸` | 项目最外层 Manager Agent 的 Prompt |
| `Policy ▸` | Policy |
| `Config ▸` | Config |
| `Test ▸` | 全部测试用例 |

### 指定 target

在任意提示符下，都可以用 `target` 指定校验范围。target 有两种写法：

- **资源类型**，例如 `validate skill`，校验这一类资源的全部项；
- **资源类型.名称**，例如 `validate skill.parse_intent`，只校验这一项。

在集合资源位置（`Skill ▸`、`Tool ▸`、`Knowledge ▸`）也可以只写名称，例如在 `Skill ▸` 输入 `validate parse_intent`，效果等同于 `validate skill.parse_intent`。

可用的 target 如下：

| 目标 | 校验范围 | 格式说明 |
|---|---|---|
| `config` | 主配置 | [config.yaml](../resources/config-yaml.md) |
| `policy` | 权限策略 | [policy.yaml](../resources/policy-yaml.md) |
| `prompt` | 项目最外层 Manager Agent 的 Prompt | [Prompt 文件](../resources/prompts.md) |
| `knowledge` | 全部 Knowledge | [retrieval.yaml](../resources/retrieval-yaml.md) |
| `knowledge.<name>` | 指定 Knowledge | [retrieval.yaml](../resources/retrieval-yaml.md) |
| `skill` | 全部 Skill | [SKILL.md](../resources/skill-md.md) |
| `skill.<name>` | 指定 Skill | [SKILL.md](../resources/skill-md.md) |
| `tool` | 全部本地 Tool 和 MCP 服务器 | [tool.py](../resources/tool-py.md)、[MCP 配置](../resources/mcp-config.md) |
| `tool.<name>` | 指定本地 Tool | [tool.py](../resources/tool-py.md) |
| `ability` | 全部 Ability，以及各自的 Node | [ability.yaml](../resources/ability-yaml.md) |
| `ability.<ability_name>` | 指定 Ability，以及它下面的 Node | [ability.yaml](../resources/ability-yaml.md) |
| `test` | 全部测试用例 | [测试用例](../resources/test-yaml.md) |

Node 只属于 Ability，因此不作为与 Ability 平级的 target。需要校验单个 Node 时，先进入所属 Ability，再进入该 Node，最后执行 `validate`。

Prompt 当前只有 `prompts/system.md`，因此只使用 `prompt`，不区分名称。MCP 属于 Tool，也没有独立的 target；`validate tool` 会一起校验 MCP。

target 支持 `Tab` 补全。目标不存在时不开始校验，而是提示该目标不存在，并列出可用目标。

### 校验输出

校验按“范围 → 文件 → 检查项”逐层展开，每一项只有两种状态：

- `✅ successful`：通过。
- `❎ error`：不通过，以红色显示，并在下面给出定位信息。

为了减少重复检查，`validate` 会复用上一次的结果：自上次校验以来没有修改的文件直接视为通过，只有新增和修改过的文件会重新检查。输出开头会说明这一点：

```text
project ▸ validate

changed since last validate   3 files
reused without re-checking    39 files

project
  ✅ trismind/config.yaml
  ✅ trismind/policy.yaml

config
  ✅ required fields
  ✅ field types
  ✅ default ability reference

ability · guide_planning
  ✅ abilities/guide_planning/ability.yaml
  ✅ abilities/guide_planning/ability.md
  ❎ node references
     error     unresolved_reference
     message   node does not exist: review
     file      abilities/guide_planning/ability.yaml
     line      18
     fix       create nodes/review/, or remove the reference

  node · collect_info
    ✅ node.yaml
    ✅ prompt.md
    ✅ description.md
    ✅ resource references

summary
  checked     13
  successful  12
  error        1
  status      error
```

第一次校验，或项目文件变化较多时，`changed since last validate` 一行的数值会相应增大；文件没有变化时直接显示 `no changes since last validate`。

Ability 下的 Node 显示在该 Ability 内，不作为项目顶层资源单独列出。

没有使用某类可选资源时，不显示空分组，也不报错。例如项目没有 Skill，不会出现 `skill` error。只有配置中已经引用某个资源、但该资源不存在时，才显示 `unresolved_reference`。

全部通过时仍显示完整检查清单，末尾状态为：

```text
summary
  checked     42
  successful  42
  error        0
  status      successful
```

### 错误信息

每条 error 都包含错误类型、出错位置和修复建议，按下表给出定位方式：

| 错误类型 | 什么时候出现 | 输出的定位信息 |
|---|---|---|
| `missing_file` | 必需文件不存在 | `expected`：文件应存在的路径 |
| `missing_field` | 必填字段缺失或为空 | `file`：文件路径；`field`：字段名 |
| `invalid_type` | 字段类型不符合定义 | `file`：文件路径；`field`：字段名；`expected`：要求的类型 |
| `invalid_value` | 枚举、格式或取值范围不合法 | `file`：文件路径；`field`：字段名；`allowed`：允许的取值 |
| `invalid_syntax` | YAML、Markdown、JSON 或 Python 无法解析 | `file`：文件路径；`line`：出错行号 |
| `invalid_path` | 路径越出项目或指向不允许的位置 | `file`：文件路径；`field`：字段名；`path`：非法路径 |
| `duplicate_name` | 同一范围中出现重复名称 | `first`、`second`：两个冲突位置 |
| `unresolved_reference` | 引用的 Ability、Node、Skill、Tool、MCP 或 Knowledge 不存在 | `file`：声明引用的文件；`line`：行号；`message`：缺少的对象 |
|                        |                                                            |                                                             |

以缺少必需文件为例，输出如下：

```text
❎ ability.md
   error     missing_file
   expected  abilities/guide_planning/ability.md
   fix       create the file, or run `new` in `Ability ▸` to create a complete Ability
```

每份配置还会按自己的格式说明进行检查。例如 Config 的字段见 [config.yaml](../resources/config-yaml.md)，Node 的文件和字段见 [node.yaml](../resources/node-yaml.md)。第四章不重复列出配置字段。

只要出现一个 `❎`，最终状态就是 `error`，并阻止 `build`。修改输出中指出的文件或字段后，重新执行相同的 `validate`，只有改动过的文件会被重新检查。

## test【待对齐 run 环节后修正】



`test` 用于管理和运行项目测试用例。`test` 本身在 `project ▸` 输入，其余测试命令都在 `Test ▸` 下执行。

### 进入测试管理

在 `project ▸` 输入 `test`，进入测试管理：

```text
project ▸ test
Test ▸
```

进入后可以使用 `list`、`new`、`run`、`delete` 和 `exit`。

### 列出用例

`list` 列出全部测试用例，显示名称、文件位置、运行次数和最近一次运行的结果。选中某条用例并按 `Enter`，可以查看它的运行记录。

```text
Test ▸ list

basic_travel_guide
  file      test/basic_travel_guide.test.yaml
  runs      5
  last      2026-10-24 15:20 · successful

tokyo_route
  file      test/tokyo_route.test.yaml
  runs      2
  last      2026-10-24 15:22 · error

↑↓ select · Enter view run records · Esc close
```

每段第一行是用例名称，下面缩进列出文件和运行概况。没有用例时显示 `(none)`。`list` 只读取用例文件和运行记录，不执行测试。

### 查看运行记录

在用例列表中选中一条用例并按 `Enter`，打开它的运行记录。记录按时间从新到旧排列，每次运行显示时间、结果和耗时；失败的运行还能展开查看具体差异。

```text
tokyo_route

  time                 result      duration
  2026-10-24 15:22     error       0.8s
  2026-10-24 14:05     successful  1.1s

↑↓ select · Enter view detail · Esc back
```

运行记录保存在本机，不写入用例文件。尚未运行过的用例显示 `no runs yet`。

### 新建用例

`new <name>` 创建一条测试用例。名称只使用小写字母、数字和下划线，并且不能以数字开头，例如 `tokyo_route`。

```text
Test ▸ new tokyo_route
✓ created test case tokyo_route
  file  test/tokyo_route.test.yaml
```

省略名称时打开输入界面。名称同时用作用例标识和文件名，不支持大写字母、空格和中划线，输入 `东京路线` 这类名称时会要求改成合法的英文名称。同名文件已存在时不覆盖，并提示重新输入或取消创建。文件格式见[测试用例](../resources/test-yaml.md)。

创建成功后停在 `Test ▸`，不会自动打开编辑器。

### 运行用例

`run` 按名称顺序运行全部用例。每条结果显示用例名称、`successful` 或 `error` 以及耗时；失败时紧跟实际结果与预期结果的差异。

```text
Test ▸ run

basic_travel_guide   successful  1.2s
tokyo_route          error       0.8s
  expected  itinerary contains "浅草寺"
  actual    itinerary does not contain "浅草寺"

summary
  total       2
  successful  1
  error       1
  status      error
```

全部通过时整体状态为 `successful`；任意一条失败时为 `error`。运行不修改用例或项目资源，但会在运行记录中新增一次结果。

`run --case <name>` 只运行指定用例，名称支持 `Tab` 补全。目标不存在时不执行，并列出可用名称。没有任何用例时，`run` 提示先执行 [`new`](#新建用例)。

### 删除用例

`delete <name>` 删除指定用例，名称支持 `Tab` 补全。确认界面显示文件路径；确认后删除 YAML 文件及其运行记录，成功后停在 `Test ▸`。

### 退出测试管理

`exit` 回到 `project ▸`：

```text
Test ▸ exit
project ▸
```

## build

`build` 校验当前源码，并生成可以检查或提交的本地产物。

`build` 不接受参数，也不要求先手动执行 `validate`。它会自动先完成完整校验，再打包，因此不需要重复操作。如果项目自上次成功校验以来没有修改过，`build` 会直接复用校验结果，只提示校验通过。

`build` 按下面的顺序执行：

1. 执行完整项目校验。自上次成功校验后没有改动时，跳过检查，直接标记校验通过。
2. 任何检查项为 `error` 时停止，不生成或覆盖产物。
3. 收集 Config、Policy、Ability、Ability 下的 Node、Skill、Tool、MCP、Knowledge、Prompt 和测试用例。
4. 产出 manifest 和 package。

成功输出：

```text
project ▸ build

validate
  no changes since last successful validate
  status  successful

build
  version    0.1.0
  abilities  2
  nodes      5
  skills     3
  tools      2 local · 1 MCP
  knowledge  1
  prompts    1
  tests      4

output
  manifest   /Users/alice/agents/travel-guide/.trismind/builds/manifest.yaml
  package    /Users/alice/agents/travel-guide/.trismind/builds/travel-guide-agent-0.1.0.zip
  size       2.1 MB

status      successful
```

校验失败时，`build` 在校验阶段停止，输出与 [`validate`](#校验输出) 相同，并显示：

```text
validate
  status  error

build
  status  stopped · validation failed

fix the errors above, then run `build` again
```

`manifest.yaml` 记录项目元信息、当前项目版本、资源清单、文件摘要和构建时间。zip 是同一份 manifest 所描述的完整包。

构建产物写入 `.trismind/builds/`，默认不提交版本控制。再次构建同一版本时，只有新构建完全成功后才替换旧产物；失败时保留上一次成功构建。

`build` 不修改源文件，也不修改项目版本。需要改变版本时，先在 Config 中修改项目版本，再重新构建。

## submit

`submit` 生成一个新版本并提交到智能体商店。用法如下：

```text
submit [--bump <patch|minor|major>] [--version <x.y.z>] [--note "<text>"]
```

| 参数 | 说明 |
|---|---|
| `--bump` | 按级别计算新版本，默认 `patch` |
| `--version` | 直接指定新版本，例如 `0.2.0` |
| `--note` | 本次提交说明，省略时使用 `Update` |

需要已登录并且网络可用。`--bump` 和 `--version` 不能同时使用；同时出现时命令直接拒绝。省略两者时等同 `--bump patch`。

### 提交步骤

`submit` 自带校验和打包，和 `build` 一样不需要提前手动执行。提交按下面的步骤执行：

1. 根据 Config 中的当前项目版本计算新版本，或使用 `--version`。
2. 执行完整项目校验。自上次成功校验后没有改动时复用结果。
3. 用新版本生成 manifest 和 package。自上次成功构建后没有改动时复用产物。
4. 执行提交前检查（preflight）。
5. 上传 package。
6. 远端接受后，更新 Config 中的项目版本，并保存本次成功产物。

以上步骤作为一次完整提交执行。校验、打包、提交前检查或上传任何一步失败，都不修改 Config，也不覆盖上一次成功构建。

提交前检查：

| 检查 | 什么时候为 error |
|---|---|
| 登录与网络 | 未登录、离线或认证失效 |
| 版本 | 新版本不高于远端版本，或格式不合法 |
| 上架信息 | 名称、描述等必填内容缺失 |
| 权限 | Policy 不完整，或资源使用了未声明的权限 |
| 敏感信息 | package 中包含 token、密钥、凭据文件或项目外路径 |
| 包一致性 | manifest、package 和目标版本不一致 |

成功输出会显示校验与打包结果、每项检查的状态，以及提交后的版本、提交编号和审核状态：

```text
project ▸ submit --bump minor --note "增加行程审核"

validate
  no changes since last successful validate
  status  successful

build
  version  0.2.0
  package  /Users/alice/agents/travel-guide/.trismind/builds/travel-guide-agent-0.2.0.zip

preflight
  ✅ login and network
  ✅ version 0.2.0
  ✅ listing info
  ✅ permissions
  ✅ secrets
  ✅ package consistency

upload
  ✅ package sent

submit successful
  project     travel-guide-agent
  version     0.2.0
  submission  sub_001
  status      pending_review
  review      https://agent-store.example/submissions/sub_001
```

提交前检查失败时，输出会停在失败的那一项，并说明原因：

```text
preflight
  ✅ login and network
  ✅ version 0.2.0
  ❎ listing info
     message  description is empty

submit stopped · nothing was uploaded
```

| 字段 | 含义 |
|---|---|
| `project` | 提交的项目名称，与 Config 中的 `metadata.name` 一致 |
| `version` | 本次生成并提交的版本 |
| `submission` | 本次提交的唯一编号；查询、撤回和反馈问题时使用 |
| `status` | 当前审核状态；提交成功后首先是 `pending_review` |
| `review` | 提交详情页地址 |

详情页显示提交说明、资源清单、权限声明、检查结果和审核进度。`pending_review` 表示版本已进入审核，尚未替换商店中正在发布的版本。

提交成功后，Config、manifest、package 和远端记录使用同一个版本。需要撤回待审核版本时，打开 `review` 地址操作；删除本地 package 不会撤回远端提交。

## run

【待对齐后完善】



`run` 启动 Agent。会话选择、能力模式、Ultra 模式、运行命令和退出规则见[运行命令](4-6-run.md)。

## 资源管理入口

从 `project ▸` 进入资源管理。

| 命令 | 描述 |
|---|---|
| [`ability`](4-5-resource-commands.md#ability) | 选择或新建 Ability |
| [`skill`](4-5-resource-commands.md#skill) | 管理 Skill |
| [`tool`](4-5-resource-commands.md#tool) | 管理本地 Tool；从这里进入 MCP |
| [`knowledge`](4-5-resource-commands.md#knowledge) | 管理 Knowledge |
| [`prompt`](4-5-resource-commands.md#prompt) | 查看和校验 Prompt |
| [`policy`](4-5-resource-commands.md#policy) | 查看和修改 Policy |
| [`config`](4-5-resource-commands.md#config) | 查看和修改 Config |

Node 只能从选定的 Ability 进入。MCP 只能从 `Tool ▸` 进入。项目根不提供 `node` 或 `mcp` 入口。

## 下一步

上面这些命令处理的是项目整体，具体到 Ability、Node、Skill 等资源的创建和维护，都在各自的管理位置中完成，见[资源管理命令](4-5-resource-commands.md)。
