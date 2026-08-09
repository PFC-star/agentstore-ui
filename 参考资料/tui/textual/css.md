# Textual CSS

来源：<https://textual.textualize.io/guide/CSS/>

Textual 用类似浏览器的 CSS 给终端 widget 上样式。

## 规则集

```css
Header {
  dock: top;
  height: 3;
  content-align: center middle;
  background: blue;
  color: white;
}
```

每条规则 `name: value;`。

## CSS 文件

App 设 `CSS_PATH` 引入。Textual CSS 用 `.tcss` 后缀以与浏览器 CSS 区分。`CSS_PATH` 接受单路径或路径列表（多个文件合并）。注释 `/* ... */`。

`textual run my_app.py --dev` 支持热重载样式。

## 选择器

### 类型
匹配 Python 类名，含基类（与浏览器 CSS 不同）：

```css
Alert { border: solid red; }
```

### ID
`#id`，构造时设置后不可变：

```css
#next { outline: red; }
```

### 类名
`.classname`，构造时通过 `classes=` 传入：

```css
.error.disabled { background: darkred; }
```

运行时方法：`add_class()` / `remove_class()` / `toggle_class()` / `has_class()` / `set_class()`。

### 通配
`*` 匹配所有：

```css
VerticalScroll * { background: red; }
```

### 伪类
- `:hover` 鼠标悬停
- `:focus` / `:blur` 是否获得焦点
- `:focus-within` 后代有焦点
- `:disabled` / `:enabled`
- `:dark` / `:light` 当前主题
- `:first-child` / `:last-child` / `:first-of-type` / `:last-of-type`
- `:even` / `:odd`
- `:empty` 无可见子元素
- `:inline` 内联模式

```css
Button:hover { background: green; }
```

## 组合器

后代（空格）：
```css
#dialog Button { text-style: bold; }
```

直接子（`>`）：
```css
#sidebar > Button { text-style: underline; }
```

## 优先级

依次比较：ID 数量 > class 数量（伪类计入 class）> 类型选择器数量。

`!important` 可强制覆盖，但要克制：

```css
Button:hover { background: blue !important; }
```

## CSS 变量

`$` 前缀，仅在值里用：

```css
$border: wide green;

#foo { border: $border; }
```

主题变量：`$primary` / `$success` / `$error` / `$panel` / `$background` / `$text`：

```css
#dialog {
    background: $panel;
    color: $text;
    border: tall $background;
}
```

## initial

把属性重置为默认值：

```css
.dialog Button { background: initial; }
```

## 常用尺寸单位

- 整数（字符格）：`height: 3;`、`padding: 1 2;`
- 百分比：`width: 100%;`
- `fr`：剩余空间分数 `width: 1fr;`
- `auto`：按内容 `height: auto;`

## Dock

```css
Header { dock: top; }
```

## 嵌套（0.47.0+）

规则集可嵌套，`&` 不带空格：

```css
#questions {
    border: heavy $primary;
    align: center middle;

    .button {
        width: 1fr;
        padding: 1 2;
        margin: 1 2;
        text-align: center;
        border: heavy $panel;

        &.affirmative { border: heavy $success; }
        &.negative    { border: heavy $error; }
    }
}
```

`&.affirmative` 解析为 `#questions .button.affirmative`；不带 `&` 则是后代。
