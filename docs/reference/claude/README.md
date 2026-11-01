# Claude Code 文档参考快照

本目录保存用于规划 TrisMind DevKit 第四章 CLI 教程的 Claude Code 官方文档快照。

## 来源

抓取日期：2026-10-24

- `llms.txt`：<https://code.claude.com/docs/llms.txt>
- `overview.md`：<https://code.claude.com/docs/en/overview.md>
- `commands.md`：<https://code.claude.com/docs/en/commands.md>
- `cli-reference.md`：<https://code.claude.com/docs/en/cli-reference.md>
- `common-workflows.md`：<https://code.claude.com/docs/en/common-workflows.md>
- `interactive-mode.md`：<https://code.claude.com/docs/en/interactive-mode.md>
- `troubleshooting.md`：<https://code.claude.com/docs/en/troubleshooting.md>
- `SHA256SUMS`：以上官方快照文件的 SHA-256 校验值
- `ANALYSIS.md`：对信息架构、命令参考、任务教程、交互说明和故障排查写法的研究结论

## 用途

这些文件仅作为信息架构、命令参考格式、任务教程、交互说明和故障排查写法的研究材料。TrisMind 文档应借鉴其组织方法，不照搬 Claude Code 的产品术语、命令或内容。

## 更新方式

```bash
curl -fsSL https://code.claude.com/docs/llms.txt \
  -o docs/reference/claude/llms.txt

for page in overview commands cli-reference common-workflows interactive-mode troubleshooting; do
  curl -fsSL "https://code.claude.com/docs/en/${page}.md" \
    -o "docs/reference/claude/${page}.md"
done
```
