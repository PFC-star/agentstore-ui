# DevKit v0.4 Bug 修复说明

## 修复日期
2026-06-02

## 问题描述

### 问题 1：AttributeError: 'CommandHandler' object has no attribute 'start_file_watcher'
- **位置**：第 1039 行和 1119 行
- **原因**：`CommandHandler` 类中的 `_create_project()` 和 `_activate_project()` 方法调用了 `self.start_file_watcher()`，但该方法只在 `DevKitApp` 类中定义
- **影响**：执行 `/new` 或 `/open` 命令时程序崩溃

### 问题 2：路径输入没有提示和自动补全
- **位置**：`/new` 命令的向导流程（第 925-931 行）
- **原因**：使用简单的 `input()` 函数，没有路径浏览和自动补全功能
- **影响**：用户体验差，需要手动输入完整路径，容易出错

## 修复方案

### 修复 1：建立 CommandHandler 与 DevKitApp 的引用关系

**变更点 1：CommandHandler.__init__**
```python
# 修改前
def __init__(self, state: AppState, ui: UI):
    self.state = state
    self.ui = ui

# 修改后
def __init__(self, state: AppState, ui: UI, app=None):
    self.state = state
    self.ui = ui
    self.app = app  # 引用主应用，用于调用文件监听等功能
```

**变更点 2：DevKitApp.__init__**
```python
# 修改前
self.handler = CommandHandler(self.state, self.ui)

# 修改后
self.handler = CommandHandler(self.state, self.ui, app=self)
```

**变更点 3：调用 start_file_watcher 的地方**
```python
# 修改前（第 1039 和 1119 行）
self.start_file_watcher()

# 修改后
if self.app:
    self.app.start_file_watcher()
```

### 修复 2：添加交互式路径选择器

**新增类：PathSelector**
- **位置**：第 743 行之后（Selector 类之后）
- **功能**：
  - 支持键盘导航（↑/↓ 或 j/k）浏览目录
  - 支持 Enter 进入目录或确认选择
  - 支持 `/` 键切换到手动输入模式
  - 支持 Esc 取消选择
  - 显示当前路径和目录结构
  - 只显示目录，不显示文件

**关键特性**：
```python
class PathSelector:
    """交互式路径选择器"""
    
    def __init__(self, title: str = "Select Path", initial_path: str = ""):
        # 初始化路径，默认为用户主目录
        
    def get_items(self):
        # 获取当前目录的项目列表（父目录 + 当前目录 + 子目录）
        
    def render(self):
        # 渲染路径选择界面（浏览模式或输入模式）
        
    def run(self) -> Optional[str]:
        # 运行选择器，返回选中的路径
```

**变更点 4：Wizard.run 支持 path 类型**
```python
# 在 Wizard.run() 方法中添加
elif step["type"] == "path":
    # 路径选择器
    initial = step.get("default", "")
    path_selector = PathSelector(step['prompt'], initial)
    result = path_selector.run()
    if result is None:
        return None
    self.results[step["name"]] = result
```

**变更点 5：/new 命令使用路径选择器**
```python
# 修改前
wizard.add_step(
    "path",
    "Enter project path (or press Enter for default):",
    "input",
    required=False,
    default=""
)

# 修改后
wizard.add_step(
    "path",
    "Choose project path:",
    "path",
    default=str(Path.home() / "agents")
)
```

### 修复 3：Pydantic 兼容性修复

**问题**：原代码使用 Pydantic v2 的 API (`field_validator`)，但系统安装的是 v1

**解决方案**：将所有 `field_validator` 替换为 v1 的 `validator`

```python
# 修改前
from pydantic import BaseModel, Field, ValidationError, field_validator

@field_validator('name')
@classmethod
def validate_name(cls, v):
    ...

# 修改后
from pydantic import BaseModel, Field, ValidationError, validator

@validator('name')
@classmethod
def validate_name(cls, v):
    ...
```

## 使用方法

### 运行 DevKit
```bash
cd /Users/amstroy/Downloads/AgentStore/原型
python devkit_v04.py
```

### 使用 /new 命令创建项目

1. 输入命令：
   ```
   devkit ▸ /new
   ```

2. **Step 1/3**: 输入项目名称
   ```
   Enter project name:
   ▸ my-agent
   ```

3. **Step 2/3**: 选择模板（使用 ↑/↓ 或 j/k 导航）
   ```
   Choose a template:
   
     ▸ Minimal
         Basic structure (agent.yaml + test + workspace)
     
       Full
         Complete structure (skills, tools, prompts, knowledge)
     
       Empty
         Just agent.yaml
   ```

4. **Step 3/3**: 选择项目路径（新增的交互式选择器）
   ```
   Choose project path:
   
   Current path: /Users/amstroy/agents
   
     ▸ 📁 ..
       📍 . (current directory)
       📁 project1/
       📁 project2/
   
   ↑/k up  ·  ↓/j down  ·  Enter select/enter  ·  / manual input  ·  Esc cancel
   ```

   **操作说明**：
   - `↑/↓` 或 `j/k`：上下移动选择
   - `Enter`：
     - 在目录上：进入该目录
     - 在 ". (current directory)" 上：选择当前路径
   - `/`：切换到手动输入模式
   - `Esc`：取消选择

5. **手动输入模式**（按 `/` 键后）：
   ```
   Enter path manually:
   ▸ /Users/amstroy/agents/my-agent
   
   Enter to confirm  ·  Esc to cancel
   ```

## 验证测试

运行测试脚本验证修复：
```bash
python test_devkit.py
```

**预期输出**：
```
============================================================
DevKit v0.4 修复验证
============================================================
测试 1: 检查模块导入...
  ✓ devkit_v04 模块导入成功

测试 2: 检查类结构...
  ✓ PathSelector 类已添加
  ✓ CommandHandler.__init__ 包含 app 参数
  ✓ Wizard 类结构正确

测试 3: 检查应用初始化...
  ✓ CommandHandler.app 引用已设置
  ✓ CommandHandler.app 指向正确

测试 4: 检查文件监听器访问...
  ✓ DevKitApp.start_file_watcher 方法存在
  ✓ CommandHandler 可以通过 self.app.start_file_watcher() 访问

============================================================
测试结果汇总
============================================================
  ✓ 通过  模块导入
  ✓ 通过  类结构
  ✓ 通过  应用初始化
  ✓ 通过  文件监听器访问

============================================================
✓ 所有测试通过！修复成功。
============================================================
```

## 依赖安装

如果遇到依赖缺失问题，运行：
```bash
pip install readchar watchdog pydantic pyyaml
```

## 文件变更清单

- **devkit_v04.py**：主要修复文件
  - 第 30 行：修复 Pydantic 导入
  - 第 81-86 行：修复 SkillConfig validator
  - 第 99-104 行：修复 ToolConfig validator
  - 第 116-127 行：修复 PromptConfig validator
  - 第 142-147 行：修复 AgentConfig validator
  - 第 743-860 行：新增 PathSelector 类
  - 第 816-818 行：CommandHandler.__init__ 添加 app 参数
  - 第 960-966 行：Wizard.run 支持 path 类型
  - 第 1021-1026 行：/new 命令使用路径选择器
  - 第 1039-1040 行：修复 start_file_watcher 调用
  - 第 1119-1120 行：修复 start_file_watcher 调用
  - 第 2293-2294 行：DevKitApp.__init__ 传递 app 引用

- **test_devkit.py**：新增验证测试脚本

- **BUGFIX_README.md**：本文档

## 已知限制

1. PathSelector 只在类 Unix 系统（macOS/Linux）上完全测试
2. 文件监听功能依赖 watchdog 库
3. 键盘交互依赖 readchar 库

## 后续建议

1. 考虑为 PathSelector 添加搜索/过滤功能
2. 可以添加路径历史记录功能
3. 可以添加常用路径收藏功能
4. 考虑支持相对路径和路径补全（Tab 键）
