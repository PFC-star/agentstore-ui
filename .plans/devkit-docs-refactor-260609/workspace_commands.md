# Workspace 操作命令设计

**日期**: 2026-06-09
**状态**: 待插入到交互设计文档 §12.7

---

## 设计概述

补充完整的 workspace 生命周期管理命令，解决用户反馈的"缺少workspace的相关操作"问题。

## 命令清单

| 命令 | 功能 | 优先级 |
|------|------|--------|
| `/workspace list` | 列出所有workspace | P0 |
| `/workspace show <id>` | 查看workspace详情 | P0 |
| `/workspace new` | 创建新workspace | P0 |
| `/workspace edit <id>` | 修改workspace属性 | P1 |
| `/workspace archive <id>` | 归档workspace | P1 |
| `/workspace delete <id>` | 删除workspace | P0 |
| `/workspace clean` | 批量清理旧workspace | P2 |
| `/workspace restore <archive>` | 恢复归档的workspace | P2 |

## 关键设计决策

### 1. 删除保护机制
- 当前使用中的workspace不能删除
- 永久删除需要输入workspace ID二次确认
- 推荐使用archive而非直接删除

### 2. Mode切换警告
- 从append切换到write时显示警告
- 建议在切换前备份或归档

### 3. 智能清理策略
- 2周以上未使用：建议清理
- 1周以上未使用：可选清理
- 3天内使用：建议保留

## 完整交互示例

已设计详细的交互输出示例，包含：
- 列表视图的排版和字段
- 详情页面的结构
- 创建向导的流程
- 编辑表单的布局
- 删除确认的多级提示
- 清理界面的批量选择

## 待办事项

- [ ] 等待后台Agent完成IDE删除
- [ ] 将内容插入到交互设计文档§12.7
- [ ] 更新§20命令清单添加workspace命令
- [ ] 在J1/J2旅程中添加workspace操作示例

## 下一步

workspace命令设计已完成，等待文件可写入后插入到文档中。
