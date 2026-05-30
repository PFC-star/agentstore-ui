# Textual 内建 Widget 速查

来源：<https://textual.textualize.io/widgets/>

| Widget | 导入 | 用途 |
|---|---|---|
| **Button** | `from textual.widgets import Button` | 可点击按钮，按下时发事件 |
| **Input** | `from textual.widgets import Input` | 单行输入框 |
| **TextArea** | `from textual.widgets import TextArea` | 多行编辑器，支持语法高亮 |
| **Static** | `from textual.widgets import Static` | 显示静态文本或可渲染对象 |
| **Label** | `from textual.widgets import Label` | 简单文本标签（Static 的轻量包装） |
| **DataTable** | `from textual.widgets import DataTable` | 可滚动表格 |
| **Tree** | `from textual.widgets import Tree` | 通用层次树控件 |
| **Markdown** | `from textual.widgets import Markdown` | 渲染 Markdown |
| **MarkdownViewer** | `from textual.widgets import MarkdownViewer` | Markdown + 目录侧栏 |
| **ListView** | `from textual.widgets import ListView` | 纵向可选列表 |
| **ListItem** | `from textual.widgets import ListItem` | ListView 的单项 |
| **OptionList** | `from textual.widgets import OptionList` | 可滚动选项列表 |
| **Select** | `from textual.widgets import Select` | 下拉选择器 |
| **SelectionList** | `from textual.widgets import SelectionList` | 多选列表（带 checkbox） |
| **Switch** | `from textual.widgets import Switch` | on/off 开关 |
| **Checkbox** | `from textual.widgets import Checkbox` | 二元复选 |
| **RadioButton** | `from textual.widgets import RadioButton` | 单选按钮 |
| **RadioSet** | `from textual.widgets import RadioSet` | 互斥单选组 |
| **ProgressBar** | `from textual.widgets import ProgressBar` | 进度条 |
| **Sparkline** | `from textual.widgets import Sparkline` | 紧凑迷你图表 |
| **LoadingIndicator** | `from textual.widgets import LoadingIndicator` | 加载动画 |
| **Log** | `from textual.widgets import Log` | 纯文本流式日志 |
| **RichLog** | `from textual.widgets import RichLog` | 接受 Rich 渲染对象的日志 |
| **Tabs** | `from textual.widgets import Tabs` | 标签头 |
| **TabbedContent** | `from textual.widgets import TabbedContent` | 标签 + 切换面板 |
| **TabPane** | `from textual.widgets import TabPane` | TabbedContent 的单面板 |
| **Header** | `from textual.widgets import Header` | 应用顶部栏 |
| **Footer** | `from textual.widgets import Footer` | 显示绑定键的底栏 |
| **Placeholder** | `from textual.widgets import Placeholder` | 布局占位（原型阶段最爱） |
| **Pretty** | `from textual.widgets import Pretty` | 美化打印 Python 对象 |
| **Rule** | `from textual.widgets import Rule` | 横向/纵向分隔线 |
| **Collapsible** | `from textual.widgets import Collapsible` | 可折叠容器 |
| **Link** | `from textual.widgets import Link` | 可点击超链接 |
| **Digits** | `from textual.widgets import Digits` | 大字号数字（计时/计数） |

## 选型建议（Agent Store 场景）

- **Agent / Session / Thread 列表** → `DataTable`（可排序/滚动）或 `ListView`（更轻量）
- **左侧导航树（Workspace → Agent）** → `Tree`
- **Agent 输出渲染** → `Markdown`（结果型） + `RichLog`（事件流）
- **设置面板** → `Switch` / `Checkbox` / `Select` / `SelectionList`
- **多模态切换（Mode 切换）** → `Tabs` + `TabbedContent` + `TabPane`
- **TDC 四维约束折叠展示** → 多个 `Collapsible`
- **任务进度** → `ProgressBar` / `LoadingIndicator`
- **原型占位** → `Placeholder`
