# retrieval.yaml

Knowledge 的检索配置位于项目级 `knowledge/retrieval.yaml`。每个 Knowledge 名称对应一个条目，由 `knowledge add` 自动维护；通常不需要手动编辑。

## 项目内 Knowledge（复制）

```yaml
travel_guides:
  path: knowledge/travel_guides
  external: false
  formats:
    - markdown
    - yaml
```

`knowledge add travel_guides ./source/guides` 会把受支持的 `.md`、`.markdown`、`.yaml`、`.yml` 文件复制到 `knowledge/travel_guides/`，目录源保留内部结构。

## 外部 Knowledge（原地引用）

```yaml
rust:
  path: /Users/alice/shared/rust-learn
  external: true
  formats:
    - markdown
```

`knowledge add rust /Users/alice/shared/rust-learn` 只登记绝对路径，不复制文件。`knowledge/<name>/SOURCE.md` 记录源位置和文件数；删除 Knowledge 时只删除指针和本条目，外部源目录保持不变。

## 字段说明

| 字段 | 说明 |
|---|---|
| `<name>` | Knowledge 名称，后续 `list`、`validate`、`preview`、`delete` 使用 |
| `path` | 项目内条目为 `knowledge/<name>`；外部条目为源目录/文件的绝对路径 |
| `external` | `true` 表示原地引用，`false` 表示已复制到项目 |
| `formats` | 检测到的格式：`markdown`、`yaml` 或两者都有 |

只有受支持的 Markdown/YAML 文件参与检索；外部目录中的其他文件（例如 `.rs`、`.txt`）会被忽略。

使用 `knowledge list` 查看知识库，`knowledge validate` 校验源和配置，`knowledge preview <name> [--query <text>]` 查看命中片段。
