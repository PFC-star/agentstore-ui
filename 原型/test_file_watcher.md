# 文件监听功能测试指南

## 测试目标
验证 DevKit v0.4 的文件监听功能是否正常工作。

## 前置条件
1. 已安装 watchdog 库：`pip install watchdog`
2. 已创建测试项目

## 测试步骤

### 测试 1：文件修改检测

1. 启动 DevKit：
   ```bash
   cd /Users/amstroy/Downloads/AgentStore/原型
   python3 devkit_v04.py
   ```

2. 创建测试项目：
   ```
   /new test-file-watcher
   ```
   - 选择 "full" 模板

3. 在另一个终端窗口中修改文件：
   ```bash
   cd /Users/amstroy/Downloads/AgentStore/原型/test-file-watcher
   echo "# Modified" >> agent.yaml
   ```

4. 预期结果：
   - DevKit 界面应该显示文件变化通知
   - 消息格式：`📝 File modified: agent.yaml`

### 测试 2：文件创建检测

1. 在另一个终端窗口中创建新文件：
   ```bash
   cd /Users/amstroy/Downloads/AgentStore/原型/test-file-watcher/skills
   touch new-skill.yaml
   ```

2. 预期结果：
   - DevKit 界面应该显示文件创建通知
   - 消息格式：`📝 File created: skills/new-skill.yaml`

### 测试 3：文件删除检测

1. 在另一个终端窗口中删除文件：
   ```bash
   cd /Users/amstroy/Downloads/AgentStore/原型/test-file-watcher/skills
   rm new-skill.yaml
   ```

2. 预期结果：
   - DevKit 界面应该显示文件删除通知
   - 消息格式：`📝 File deleted: skills/new-skill.yaml`

### 测试 4：文件模式匹配

1. 在另一个终端窗口中创建非 YAML 文件：
   ```bash
   cd /Users/amstroy/Downloads/AgentStore/原型/test-file-watcher
   touch test.txt
   ```

2. 预期结果：
   - 如果配置了文件模式匹配（只监听 .yaml 文件），则不应该显示通知
   - 如果未配置文件模式匹配，则应该显示通知

### 测试 5：多文件同时修改

1. 在另一个终端窗口中同时修改多个文件：
   ```bash
   cd /Users/amstroy/Downloads/AgentStore/原型/test-file-watcher
   echo "# Modified 1" >> agent.yaml
   echo "# Modified 2" >> skills/test-skill.yaml
   echo "# Modified 3" >> tools/test-tool.yaml
   ```

2. 预期结果：
   - DevKit 界面应该显示所有文件的变化通知
   - 通知应该按时间顺序显示

### 测试 6：文件监听器启动和停止

1. 创建项目后，验证文件监听器已启动：
   ```
   /status
   ```
   - 应该看到 "File watcher: active" 或类似信息

2. 切换到另一个项目：
   ```
   /open another-project
   ```
   - 旧项目的文件监听器应该停止
   - 新项目的文件监听器应该启动

3. 退出应用：
   ```
   /exit
   ```
   - 文件监听器应该正确停止，不应该有资源泄漏

## 验证清单

- [ ] 文件修改能被正确检测
- [ ] 文件创建能被正确检测
- [ ] 文件删除能被正确检测
- [ ] 文件模式匹配正常工作（如果配置）
- [ ] 多文件同时修改能被正确检测
- [ ] 文件监听器在项目切换时正确启动和停止
- [ ] 文件监听器在应用退出时正确停止
- [ ] 通知消息格式清晰易读
- [ ] 通知不会干扰正常的命令输入

## 已知问题

1. 文件监听器可能会检测到临时文件（如编辑器的备份文件）
2. 大量文件变化时可能会产生过多通知
3. 可能需要添加通知去重功能
4. 可能需要添加通知静默模式

## 下一步

如果所有测试通过，可以继续实现：
1. 文件模式匹配配置
2. 通知去重功能
3. 通知静默模式
4. 更详细的文件变化信息（如文件大小、修改时间等）
