# 完整执行计划 - 一次性完成所有功能

## 阶段 1: 补全所有缺失命令（不中断）

### 1.1 补全 /submit 参数支持
- [ ] --bump patch/minor/major
- [ ] --version
- [ ] --note
- [ ] 交互式版本选择（Selector）

### 1.2 补全资源校验命令
- [ ] /skill validate
- [ ] /skill import
- [ ] /skill remove
- [ ] /tool validate
- [ ] /tool remove

### 1.3 补全 MCP 增强命令
- [ ] /mcp enable
- [ ] /mcp disable
- [ ] /mcp test
- [ ] /mcp tools
- [ ] /mcp schema
- [ ] /mcp logs
- [ ] /mcp remove

### 1.4 补全 Session/Run 命令
- [ ] /compact
- [ ] /copy
- [ ] /export
- [ ] /fork

### 1.5 补全其他命令
- [ ] /config
- [ ] /usage
- [ ] /quota
- [ ] /cost
- [ ] /delete (项目)
- [ ] /init
- [ ] /version
- [ ] /upgrade
- [ ] /search
- [ ] /quit (alias for /exit)
- [ ] ? (alias for /help)

### 1.6 NORMAL 模式 ex 命令
- [ ] :q - 回到 INSERT
- [ ] :diff - 打开 diff
- [ ] :write - 导出 trace
- [ ] :open-trace - 打开 trace
- [ ] :next-error - 下一个错误

---

## 阶段 2: 优化交互体验（参考 Claude Code）

### 2.1 修复键盘输入问题
- [ ] 重构输入系统，完全使用 readchar
- [ ] 支持真正的 ESC 键切换模式
- [ ] 支持 ↑↓ 历史命令
- [ ] 支持 Tab 补全

### 2.2 优化命令输出格式
- [ ] 统一错误格式（三段式 + Suggested）
- [ ] 优化 Waterfall 输出
- [ ] 添加进度条/加载动画
- [ ] 优化表格显示

### 2.3 优化交互流程
- [ ] Selector 优化（数字快捷键）
- [ ] Wizard 优化（可返回上一步）
- [ ] 确认提示优化（y/n 交互）
- [ ] 长输出分页显示

### 2.4 NORMAL 模式完善
- [ ] 高亮当前行
- [ ] 显示导航提示
- [ ] 搜索功能 (/)
- [ ] 错误跳转 (E/W)
- [ ] 折叠功能 (c/za)

---

## 执行策略

1. 先补全所有命令（阶段 1）
2. 再优化交互体验（阶段 2）
3. 每完成一个阶段，进行测试
4. 最后进行完整的 J1 旅程验证

---

开始执行...
