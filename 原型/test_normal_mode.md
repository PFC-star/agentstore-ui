# DevKit NORMAL 模式测试指南

## 已实现的功能

### 1. 模式切换
- **INSERT → NORMAL**: 按 `Esc` 键
- **NORMAL → INSERT**: 按 `i` 键
- 当前模式显示在 Statusbar 中

### 2. NORMAL 模式导航
- **j** 或 **↓**: 向下移动光标
- **k** 或 **↑**: 向上移动光标
- **Enter**: 展开/折叠当前 Waterfall 节点
- **i**: 返回 INSERT 模式

### 3. 视觉反馈
- 当前光标行使用 `▸` 绿色箭头标记
- 光标行背景高亮（蓝色背景 + 白色文字）
- Waterfall 节点显示展开/折叠图标：
  - `▶` 表示折叠
  - `▼` 表示展开

### 4. Waterfall 节点展开/折叠
- 折叠状态：只显示节点标题行
- 展开状态：显示节点的详细信息（参数、返回值等）
- 按 Enter 键切换当前节点的展开/折叠状态

## 测试步骤

### 测试 1: 基本模式切换
1. 启动 DevKit: `python3 devkit_v04.py`
2. 执行命令: `/login`
3. 按 `Esc` 键进入 NORMAL 模式
4. 观察 Statusbar 显示 `-- NORMAL --`
5. 按 `i` 键返回 INSERT 模式
6. 观察 Statusbar 显示 `-- INSERT --`

### 测试 2: 光标导航
1. 在 INSERT 模式下执行: `/run "test prompt"`
2. 按 `Esc` 进入 NORMAL 模式
3. 按 `j` 或 `↓` 向下移动光标
4. 按 `k` 或 `↑` 向上移动光标
5. 观察绿色箭头 `▸` 跟随光标移动
6. 观察当前行背景高亮

### 测试 3: Waterfall 节点展开/折叠
1. 在 INSERT 模式下执行: `/run "test"`
2. 按 `Esc` 进入 NORMAL 模式
3. 使用 `j`/`k` 移动到某个 Waterfall 节点
4. 按 `Enter` 展开节点，观察详细信息显示
5. 再按 `Enter` 折叠节点，观察详细信息隐藏
6. 观察展开/折叠图标变化（▶ ↔ ▼）

### 测试 4: 多命令场景
1. 执行多个命令:
   - `/login`
   - `/new test-project`
   - `/run "test"`
   - `/doctor`
2. 按 `Esc` 进入 NORMAL 模式
3. 使用 `j`/`k` 在所有消息中导航
4. 对不同的 Waterfall 节点进行展开/折叠操作
5. 按 `i` 返回 INSERT 模式继续输入命令

## 技术实现要点

### 数据结构
- `AppState.edit_mode`: 当前编辑模式（INSERT/NORMAL）
- `AppState.cursor_line`: 光标位置（相对于可导航消息）
- `AppState.expanded_nodes`: 节点展开状态字典 {msg_index: bool}

### Message 对象
```python
@dataclass
class Message:
    text: str
    msg_type: str = "normal"  # normal / waterfall / command
    waterfall_data: Optional[Dict[str, Any]] = None
    is_navigable: bool = True  # 是否可以被光标选中
```

### Waterfall 数据结构
```python
waterfall_data = {
    "timestamp": "[00:00.112]",
    "icon": "✓",
    "operation": "session_start",
    "detail": "7ms",
    "extra_info": {
        "model": "claude-opus-4",
        "temperature": "0.7"
    }
}
```

### 键盘处理
- INSERT 模式: 使用 `input()` 读取整行命令
- NORMAL 模式: 使用 `readchar.readkey()` 读取单个按键

## 已知限制

1. 光标只能在可导航消息上移动（`is_navigable=True`）
2. 只有 Waterfall 类型的消息可以展开/折叠
3. 展开/折叠状态在会话期间保持，但不持久化到磁盘
4. 最多显示最近 20 条消息（可在代码中调整 `max_lines`）

## 下一步改进建议

1. 添加搜索功能（`/` 键）
2. 添加跳转功能（`gg` 跳到顶部，`G` 跳到底部）
3. 添加滚动功能（`Ctrl+D`/`Ctrl+U` 半页滚动）
4. 持久化展开/折叠状态
5. 支持鼠标点击选择
6. 添加复制功能（`yy` 复制当前行）
