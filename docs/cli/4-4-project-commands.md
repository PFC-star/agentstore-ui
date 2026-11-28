# 项目生命周期命令

项目开发过程中，需要编写各类配置文件和代码，并对项目进行校验、打包提交到智能体商店并启动运行。本节介绍完成这条流程的五组命令，以及进入各类资源管理的入口。

- [validate](#validate)：检查项目结构和文件格式
- [Test](#test待对齐后完善)：管理并运行测试用例
- [build](#build)：生成本地构建产物
- [submit](#submit)：生成新版本并提交上架
- [run](#run)：启动 Agent
- [资源管理入口](#资源管理入口)：进入 Ability、Skill、Tool 等资源

这些命令都在 [project ▸](4-1-command-system.md#项目开发) 下输入，其中 `validate` 也可以在资源管理位置使用，`test` 会进入 `Test ▸` 子命令界面。

## validate

```text
validate [target]
```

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
| `Instructions ▸` | 项目最外层 Manager Agent 的 Instructions |
| `Policy ▸` | Policy |
| `Config ▸` | Config |
| `Test ▸` | 全部测试用例 |

### 指定 target

在任意提示符下，都可以用 `target` 指定校验范围。target 有两种写法：

- **资源类型**，例如 `validate skill`，校验这一类资源的全部项；
- **资源类型.名称**，例如 `validate skill.parse_intent`，只校验这一项。

在具体的资源管理位置（如`Skill ▸`、`Tool ▸`、`Knowledge ▸`）也可以只写名称，例如在 `Skill ▸` 输入 `validate parse_intent`，效果等同于在 `project ▸` 输入`validate skill.parse_intent`。

可选的 target 如下：

| 目标 | 校验范围 | 格式说明 |
|---|---|---|
| `config` | 主配置 | [config.yaml](../resources/config-yaml.md) |
| `policy` | 权限策略 | [policy.yaml](../resources/policy-yaml.md) |
| `instructions` | 项目最外层 Manager Agent 的 Instructions | [Instructions 文件](../resources/instructions.md) |
| `knowledge` | 全部 Knowledge | [retrieval.yaml](../resources/retrieval-yaml.md) |
| `knowledge.<name>` | 指定 Knowledge | [retrieval.yaml](../resources/retrieval-yaml.md) |
| `skill` | 全部 Skill | [SKILL.md](../resources/skill-md.md) |
| `skill.<name>` | 指定 Skill | [SKILL.md](../resources/skill-md.md) |
| `tool` | 全部本地 Tool 和 MCP 服务器 | [tool.py](../resources/tool-py.md)、[MCP 配置](../resources/mcp-config.md) |
| `tool.<name>` | 指定本地 Tool | [tool.py](../resources/tool-py.md) |
| `ability` | 全部 Ability，以及各自的 Node | [ability.yaml](../resources/ability-yaml.md) |
| `ability.<ability_name>` | 指定 Ability，以及它下面的 Node | [ability.yaml](../resources/ability-yaml.md) |
| `ability.<ability_name>.node.<node_name>` | 指定 Ability 下的单个 Node | [node.yaml](../resources/node-yaml.md) |
| `test` | 全部测试用例 | [测试用例](../resources/test-yaml.md) |

target 支持 `Tab` 补全。目标不存在时不开始校验，而是提示该目标不存在。

### 校验输出

校验按“范围 → 文件 → 检查项”逐层展开，每一项只有两种状态：

- ANSI 绿色 `✓`：通过，符号本身使用绿色渲染。
- ANSI 红色 `×`：不通过，符号本身使用红色渲染，并在下面给出定位信息。

`validate` 一项一项地执行并渐进式输出。每个文件检查完成后，对应行立即出现；终端不会在所有检查结束后一次性刷出全部结果。

为了减少重复检查，项目自上次校验以来完全没有修改时，`validate` 会复用上一次的完整结果；只要有文件发生变化，就重新执行完整项目校验。输出中的 `changed` 和 `reused` 用于说明文件的变化情况。

```text
    changed since last validate   3 files
    reused without re-checking   39 files

    project
      ✓ trismind/config.yaml
      ✓ trismind/policy.yaml
      ✓ instructions/system.md
    ability · guide_planning
      ✓ abilities/guide_planning/ability.yaml
      node · collect_info
        ✓ node.yaml

    summary
      checked      42
      successful   42
      error        0
      status       successful
```

### 错误信息

每条 error 都包含错误类型、出错位置和修复建议，按下表给出定位方式：

| 错误类型 | 什么时候出现 | 输出的定位信息 |
|---|---|---|
| `missing_file` | 必需文件不存在 | `expected`：文件应存在的路径，`note`：需要的文件信息 |
| `missing_field` | 必填字段缺失或为空 | `file`：文件路径；`field`：字段名 |
| `invalid_type` | 字段类型不符合定义 | `file`：文件路径；`field`：字段名；`expected`：要求的类型 |
| `invalid_value` | 枚举、格式或取值范围不合法 | `file`：文件路径；`field`：字段名；`allowed`：允许的取值 |
| `invalid_syntax` | YAML、Markdown、JSON 或 Python 无法解析 | `file`：文件路径；`line`：出错行号 |
| `invalid_path` | 路径越出项目或指向不允许的位置 | `file`：文件路径；`field`：字段名；`path`：非法路径 |
| `duplicate_name` | 同一范围中出现重复名称 | `first`、`second`：两个冲突位置 |
| `unresolved_reference` | 引用的 Ability、Node、Skill、Tool、MCP 或 Knowledge 不存在 | `file`：声明引用的文件；`line`：行号；`note`：缺少的对象 |

以缺少必需文件为例：

```text
× validation error

  project
    × trismind/config.yaml is required
       error     missing_file
       note      trismind/config.yaml is required
       expected  trismind/config.yaml
       fix       create the file at the expected path

  summary
    checked      1
    successful   0
    error        1
    status       error
```

每份配置还会按自己的格式说明进行检查。例如 Config 的字段见 [config.yaml](../resources/config-yaml.md)，Node 的文件和字段见 [node.yaml](../resources/node-yaml.md)。第四章不重复列出配置字段。

只要出现一个红色 `×`，最终状态就是 `error`，并阻止 `build`。修改输出中指出的文件或字段后，重新执行相同的 `validate`；项目有任何变化时都会重新执行完整校验。

## Test

```text
test
```

`test` 用于管理和运行项目测试用例。`test` 本身在 `project ▸` 输入，其余测试命令都在 `Test ▸` 下执行。

### 进入测试管理

在 `project ▸` 输入 `test`，进入测试管理：

```text
project ▸ test
Test ▸
```

进入后可以使用 `list`、`new`、`run`、`validate` 和 `exit`。

### 列出用例

`list` 打开整页列表，显示全部测试用例的名称、运行次数和文件位置。选中用例后按 `Enter` 进入详情页。

```text
  ╭──────────────────────────────────────────────────────────────────────────╮
  │ ⌕ Search…                                                                │
  ╰──────────────────────────────────────────────────────────────────────────╯

  ❯ basic_travel_guide
    5 runs · test/basic_travel_guide.test.yaml

    tokyo_route
    2 runs · test/tokyo_route.test.yaml

  ↑↓ select · Enter details · Type to search · Esc close
```

每段第一行是用例名称，下面缩进列出文件和运行概况。没有用例时显示 `(none)`。`list` 只读取用例文件和运行记录，不执行测试。

### 查看运行记录

在用例列表中选中一条用例并按 `Enter`，进入详情页。详情页提供 `Rename` 和 `Delete` 操作，并按时间从新到旧显示运行记录；每次运行显示时间、结果和耗时，失败的运行还会显示差异。

```text
  tokyo_route

    time                 result      duration
    2026-10-24 15:22     error       0.8s
    2026-10-24 14:05     successful  1.1s

  Ctrl+R rename · Ctrl+D delete · Esc back
```

运行记录保存在本机，不写入用例文件。尚未运行过的用例显示 `no runs yet`。

### 新建用例

`new [name]` 创建一条测试用例。名称只使用小写字母、数字和下划线，并且不能以数字开头，例如 `tokyo_route`。

```text
Test ▸ new tokyo_route
created test case tokyo_route
  file  test/tokyo_route.test.yaml
```

省略名称时打开输入界面。名称同时用作用例标识和文件名，不支持大写字母、空格和中划线，输入 `东京路线` 这类名称时会要求改成合法的英文名称。同名文件已存在时不覆盖，并提示重新输入或取消创建。文件格式见[测试用例](../resources/test-yaml.md)。

创建成功后停在 `Test ▸`，不会自动打开编辑器。

### 运行用例

`run` 按名称顺序运行全部用例。每条结果显示用例名称、`successful` 或 `error` 以及耗时；失败时紧跟实际结果与预期结果的差异。

```text
Test ▸ run

× test run failed

  basic_travel_guide           successful   1.2s
  tokyo_route                  error        0.8s
    expected  itinerary contains "Senso-ji"
    actual    itinerary does not contain "Senso-ji"

  summary
    total       2
    successful  1
    error       1
    status      error
```

全部通过时整体状态为 `successful`；任意一条失败时为 `error`。运行不修改用例或项目资源，但会在运行记录中新增一次结果。

`run --case <name>` 只运行指定用例，名称支持 `Tab` 补全。目标不存在时不执行，并列出可用名称。没有任何用例时，`run` 提示先执行 [`new`](#新建用例)。

### 删除用例

执行 `list` 打开列表页，选中用例后按 `Enter` 进入详情页，再选择 `Delete`。

确认界面显示用例名称和文件路径；确认后删除 YAML 文件及其运行记录，列表自动刷新，仍停在 `Test ▸`。

### 退出测试管理

`exit` 回到 `project ▸`：

```text
Test ▸ exit
project ▸
```

## build

```text
build
```

`build` 用于在提交前生成一份可本地检查、分发或留存的 package。当您需要验证项目能否被完整打包，但还不准备上传到商店时，使用 `build`。

`build` 不接受参数，也不要求先手动执行 `validate`。它会自动先完成完整校验，再打包，因此不需要重复操作。如果项目自上次成功校验以来没有修改过，`build` 会直接复用校验结果。

`build` 按下面的顺序执行：

1. 执行完整项目校验。自上次成功校验后没有改动时，跳过检查，直接标记校验通过。
2. 任何检查项为 `error` 时停止，不生成或覆盖产物。
3. 收集 Config、Policy、Ability、Ability 下的 Node、Skill、Tool、MCP、Knowledge、Instructions 和 Test。
4. 生成一个包含项目元数据、资源清单、文件摘要和构建时间的 package。

`build` 渐进式输出。校验、资源收集和 package 写入每完成一项就显示一行，无需等到整个命令结束。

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
      instructions  1
      tests      2

    output
      package    /Users/alice/agents/travel-guide/.trismind/builds/travel_guide_agent-0.1.0.zip
      size       2.1 MB

    status      successful
```

校验失败时，`build` 在校验阶段停止，输出与 [`validate`](#校验输出) 相同，并显示：

```text
× build stopped · validation failed

  validate
    status  error

  ability · guide_planning
    × required field missing: description
       error     missing_field
       note      required field missing: description
       file      abilities/guide_planning/ability.yaml
       fix       add the field and give it a value

  summary
    checked      61
    successful   60
    error        1
    status       error

  fix the errors above, then run `build` again
```

构建产物写入 `.trismind/builds/`，默认不提交版本控制。再次构建同一版本时，只有新构建完全成功后才替换旧产物；失败时保留上一次成功构建。

`build` 不修改源文件或发布版本。项目还没有成功提交记录时，构建版本为 `0.1.0`；有成功提交记录后，构建使用本地记录中最高的版本。只有 `submit` 会生成新版本。

## submit

`submit` 用于把已准备好审核的项目生成新版本并上传到智能体商店。当本地校验已通过、您已确认权限和变更内容，并准备开始商店审核时，使用 `submit`。

```text
submit [--bump <patch|minor|major>] [--version <x.y.z>] [--note "<text>"]
```
| 参数 | 说明 |
|---|---|
| `--bump` | 根据上一个成功版本自动计算新版本。修复和小调整用 `patch`，向后兼容的新功能用 `minor`，不兼容变更用 `major`；默认为 `patch` |
| `--version` | 直接指定确定的新版本，例如 `0.2.0`。只在团队发布计划、外部版本约定或补发流程已经确定目标版本时使用；新版本必须高于已成功提交的最高版本 |
| `--note` | 本次提交说明，用于审核者理解变更原因和范围；省略时使用 `Update` |

需要已登录并且网络可用。`--bump` 和 `--version` 不能同时使用；同时出现时命令直接拒绝。省略两者时等同 `--bump patch`。

版本号采用 `x.y.z`：`x` 是 major，`y` 是 minor，`z` 是 patch。选择时只提高最左侧发生变化的那一段，右侧段归零：

| 变化类型 | 应选择 | `1.4.2` 的下一个版本 | 典型情况 |
|---|---|---|---|
| 兼容修复 | `--bump patch`，提高 `z` | `1.4.3` | 修复错误、改正文案、优化性能或内部实现，现有用户不需要修改配置或调用方式 |
| 兼容新增 | `--bump minor`，提高 `y` 并把 `z` 归零 | `1.5.0` | 新增 Ability、Tool、可选字段或新功能，同时旧项目、旧配置和旧调用仍能继续使用 |
| 不兼容变更 | `--bump major`，提高 `x` 并把 `y.z` 归零 | `2.0.0` | 删除或重命名已有字段、命令或资源，改变既有行为，或者要求用户迁移项目和调用方式 |

如果一次发布同时包含多类变化，选择影响最大的级别。例如同时包含错误修复和不兼容字段重命名时使用 major。`--version x.y.z` 不用于绕过这些判断，只用于把已经决定好的级别映射到团队指定的准确版本；例如当前是 `1.4.2`，团队已预留 `1.6.0` 发布兼容新功能时，可使用 `--version 1.6.0`。

### 提交步骤

`submit` 自带校验和打包，和 `build` 一样不需要提前手动执行。提交按下面的步骤执行：

1. 执行提交前检查，先确认登录、网络、项目可提交状态和参数合法性。
2. 读取本地成功提交记录中的最高版本，计算或校验目标版本；没有记录时以 `0.1.0` 为起点。
3. 执行完整项目校验。自上次成功校验后没有改动时复用结果。
4. 用新版本生成 package。
5. 上传 package。
6. 远端接受后，保存本次的 package 和本地提交记录。

`submit` 渐进式输出。提交前检查、版本确认、校验、打包、上传和远端接受每完成一项就立即显示一行。

以上步骤作为一次完整提交执行。校验、打包、提交前检查或上传任何一步失败，都不写入提交记录，也不覆盖上一次成功构建。

提交前检查：

| 检查 | 什么时候为 error |
|---|---|
| login and network | 未登录、离线或认证失效 |
| version | 新版本不高于远端版本，或格式不合法 |

成功输出会显示校验与打包结果、每项检查的状态，以及提交后的版本、提交编号和详情页地址：

```text
project ▸ submit --bump minor --note "Add itinerary review"

  preflight
    ✓ login and network
    ✓ version 0.2.0

  validate
    status  successful

  summary
    checked      61
    successful   61
    error        0
    status       successful

  build
    version  0.2.0
    package  /Users/alice/agents/travel-guide/.trismind/builds/travel_guide_agent-0.2.0.zip

  upload
    ✓ package sent

  submit successful
    project     travel_guide_agent
    version     0.2.0
    submission  sub_001
    review      https://agent-store.example/submissions/sub_001
```

提交前检查失败时，输出会停在失败的那一项，并说明原因：

```text
× submit stopped · nothing was uploaded

  preflight
    ✓ login and network
    × version 0.1.1
       note  version 0.1.1 is not greater than current version 0.2.0
```

| 字段 | 含义 |
|---|---|
| `project` | 提交的项目名称，与 Config 中的 `metadata.name` 一致 |
| `version` | 本次生成并提交的版本 |
| `submission` | 本次提交的唯一编号；查询、撤回和反馈问题时使用 |
| `review` | 提交详情页地址 |

详情页显示提交说明、资源清单、权限声明、检查结果和审核进度。

提交成功后，package、本地提交记录和远端记录使用同一个版本。需要撤回待审核版本时，打开 `review` 地址操作；删除本地 package 不会撤回远端提交。

## run

```text
run [options] [request]
```

`run` 启动 Agent。会话选择、能力模式、Ultra 模式、运行命令和退出规则见[运行命令](4-6-run.md)。

## 资源管理入口

从 `project ▸` 进入资源管理。

| 命令 | 描述 |
|---|---|
| [`ability`](4-5-resource-commands.md#ability) | 选择或新建 Ability |
| [`skill`](4-5-resource-commands.md#skill) | 管理 Skill |
| [`tool`](4-5-resource-commands.md#tool) | 管理本地 Tool；从这里进入 MCP |
| [`knowledge`](4-5-resource-commands.md#knowledge) | 管理 Knowledge |
| [`instructions`](4-5-resource-commands.md#instructions) | 查看 Instructions |
| [`policy`](4-5-resource-commands.md#policy) | 查看和修改 Policy |
| [`config`](4-5-resource-commands.md#config) | 查看和修改 Config |

Node 只能从选定的 Ability 进入。MCP 只能从 `Tool ▸` 进入。项目根不提供 `node` 或 `mcp` 入口。

## 下一步

上面这些命令处理的是项目整体，具体到 Ability、Node、Skill 等资源的创建和维护，都在各自的管理位置中完成，见[资源管理命令](4-5-resource-commands.md)。
