# Knowledge retrieval.yaml

每个 Knowledge 都有独立目录和检索配置：

```text
knowledge/<knowledge-name>/
└── retrieval.yaml
```

Node 使用 Knowledge 名称引用该目录。不同 Knowledge 可以配置不同的来源、召回数量、分数阈值和检索模式。

## 创建后的配置

执行 `Knowledge ▸ add travel_guides source/guides` 后，CLI 创建 `knowledge/travel_guides/retrieval.yaml`：

```yaml
name: travel_guides
sources:
  - path: source/guides
    type: directory
    format: markdown
  - path: source/guides
    type: directory
    format: yaml

retrieval:
  top_k: 10
  score_threshold: 0.75
  retrieval_mode: hybrid
  max_chunks: 5
```

CLI 检测来源是文件还是目录，并根据扩展名填写 `format`。一个 Knowledge 需要检索多种格式时，可以在 `sources` 中登记多个来源。您可以继续调整 `retrieval` 参数。添加、预览和删除方式见 [Knowledge 命令](../cli/4-5-resource-commands.md#knowledge)。

## 单文件示例

```yaml
name: rules
sources:
  - path: knowledge/rules.md
    type: file
    format: markdown

retrieval:
  top_k: 6
  score_threshold: 0.8
  retrieval_mode: semantic
  max_chunks: 4
```

## 配置结构

| 字段 | 类型 | 写入方式 | 说明 |
|---|---|---|---|
| [`name`](#名称) | string | CLI 写入 | Knowledge 名称，与目录名相同 |
| [`sources`](#来源和格式) | list | CLI 写入，可编辑 | 一个或多个知识来源 |
| [`sources[].path`](#来源和格式) | string | CLI 写入 | 文件或目录路径 |
| [`sources[].type`](#来源和格式) | string | CLI 检测 | `file` 或 `directory` |
| [`sources[].format`](#来源和格式) | string | CLI 检测 | 该来源的可检索文件格式 |
| [`retrieval`](#检索参数) | mapping | CLI 写入默认值，可编辑 | 当前 Knowledge 的检索参数 |
| [`retrieval.top_k`](#检索参数) | integer | CLI 默认 `10` | 初步召回的候选片段数量 |
| [`retrieval.score_threshold`](#检索参数) | number | CLI 默认 `0.75` | 保留结果的最低相关度分数 |
| [`retrieval.retrieval_mode`](#检索参数) | string | CLI 默认 `hybrid` | 检索方式 |
| [`retrieval.max_chunks`](#检索参数) | integer | CLI 默认 `5` | 最终提供给 Agent 的最大片段数 |

## 名称

`name` 是 Knowledge 的唯一名称，必须与 `knowledge/<name>/` 目录名以及 Node 中的引用一致。名称必须以小写英文字母开头，后面只能使用小写英文字母、数字和下划线。

## 来源和格式

`path` 可以使用项目内相对路径或项目外绝对路径。相对路径以项目根目录为基准，不能使用 `..` 跳出项目。

`type` 与 CLI 的来源类型一致：

| 值 | 含义 |
|---|---|
| `file` | 单个知识文件 |
| `directory` | 包含一个或多个知识文件的目录 |

`format` 当前支持：

| 值 | 文件扩展名 |
|---|---|
| `markdown` | `.md`、`.markdown` |
| `yaml` | `.yaml`、`.yml` |

一个来源只声明一种 `format`。同一个目录需要检索 Markdown 和 YAML 时，在 `sources` 中登记两项，并分别填写对应格式。隐藏文件、符号链接和不支持的格式不参与检索。

来源内容原地读取，不复制到 Knowledge 目录。删除 Knowledge 时只删除 `knowledge/<name>/retrieval.yaml` 和 Node 引用，不删除 `sources[].path` 指向的内容。

## 检索参数

`top_k` 决定初步取回多少候选片段。`score_threshold` 取值范围为 `0` 到 `1`，分数低于阈值的片段会被过滤。

`retrieval_mode` 支持：

| 值 | 含义 |
|---|---|
| `semantic` | 侧重语义相似度 |
| `keyword` | 侧重关键词匹配 |
| `hybrid` | 合并语义与关键词结果 |

`max_chunks` 是过滤和排序后最终提供给 Agent 的最大片段数，必须小于或等于 `top_k`。这些参数只对当前 Knowledge 生效。

## Node 引用

Node 在 `knowledge` 列表中填写 Knowledge 名称：

```yaml
knowledge:
  - travel_guides
```

不要填写配置路径或来源路径。一个 Knowledge 可以被多个 Node 引用。

## 编辑和校验

通常由 `knowledge add` 创建配置，再使用 IDE 调整检索参数。校验会检查目录与 `name` 是否一致、来源路径和格式是否有效、参数范围是否合法，以及 Node 引用能否解析。
