# Schema 校验功能测试指南

## 测试目标
验证 DevKit v0.4 的 YAML Schema 校验功能是否正常工作。

## 前置条件
1. 已安装 pydantic 库：`pip install pydantic`
2. 已安装 PyYAML 库：`pip install pyyaml`
3. 已创建测试项目

## 测试步骤

### 测试 1：agent.yaml 校验

1. 启动 DevKit：
   ```bash
   cd /Users/amstroy/Downloads/AgentStore/原型
   python3 devkit_v04.py
   ```

2. 创建测试项目：
   ```
   /new test-schema-validation
   ```
   - 选择 "full" 模板

3. 编辑 agent.yaml 并引入错误：
   ```
   /edit agent.yaml
   ```
   
4. 在编辑器中，删除 `name` 字段（必填字段），保存退出

5. 预期结果：
   - 应该看到红色错误消息："❌ YAML validation failed"
   - 应该看到具体的错误信息（缺少 name 字段）

6. 修复错误：
   ```
   /edit agent.yaml
   ```
   - 恢复 `name` 字段
   - 保存退出

7. 预期结果：
   - 应该看到绿色成功消息："✓ YAML validation passed"

### 测试 2：skill YAML 校验

1. 创建新 skill：
   ```
   /skill new test-skill
   ```

2. 编辑 skill 并引入错误：
   ```
   /edit skills/test-skill.yaml
   ```

3. 在编辑器中，将 `type` 字段改为无效值（如 "invalid_type"），保存退出

4. 预期结果：
   - 应该看到红色错误消息
   - 应该看到具体的错误信息（type 字段值无效）

5. 修复错误：
   ```
   /edit skills/test-skill.yaml
   ```
   - 将 `type` 改回有效值（如 "function"）
   - 保存退出

6. 预期结果：
   - 应该看到绿色成功消息

### 测试 3：tool YAML 校验

1. 创建新 tool：
   ```
   /tool new test-tool
   ```

2. 编辑 tool 并引入错误：
   ```
   /edit tools/test-tool.yaml
   ```

3. 在编辑器中，删除 `description` 字段（必填字段），保存退出

4. 预期结果：
   - 应该看到红色错误消息
   - 应该看到具体的错误信息（缺少 description 字段）

5. 修复错误并验证

### 测试 4：prompt YAML 校验

1. 创建新 prompt：
   ```
   /prompt new test-prompt
   ```

2. 编辑 prompt 并引入错误：
   ```
   /edit prompts/test-prompt.yaml
   ```

3. 在编辑器中，删除 `template` 字段（必填字段），保存退出

4. 预期结果：
   - 应该看到红色错误消息
   - 应该看到具体的错误信息（缺少 template 字段）

5. 修复错误并验证

## 验证清单

- [ ] agent.yaml 校验能捕获缺少必填字段的错误
- [ ] agent.yaml 校验能捕获字段类型错误
- [ ] skill YAML 校验能捕获无效的 type 值
- [ ] tool YAML 校验能捕获缺少必填字段的错误
- [ ] prompt YAML 校验能捕获缺少必填字段的错误
- [ ] 校验通过时显示绿色成功消息
- [ ] 校验失败时显示红色错误消息和具体错误信息
- [ ] 编辑非 YAML 文件时不触发校验

## 已知问题

1. 错误消息可能需要更友好的格式化
2. 可能需要添加修复建议
3. 可能需要支持警告级别的校验（非致命错误）

## 下一步

如果所有测试通过，可以继续实现：
1. 更友好的错误消息格式
2. 基于错误的修复建议
3. 警告级别的校验
