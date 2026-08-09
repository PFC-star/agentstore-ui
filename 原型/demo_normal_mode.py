#!/usr/bin/env python3
"""
DevKit NORMAL 模式演示脚本
自动演示 NORMAL 模式的各项功能
"""

import time
import sys

def print_step(step_num, description):
    """打印步骤信息"""
    print(f"\n{'='*60}")
    print(f"步骤 {step_num}: {description}")
    print('='*60)
    time.sleep(2)

def main():
    print("""
╔══════════════════════════════════════════════════════════╗
║     DevKit NORMAL 模式功能演示                            ║
╚══════════════════════════════════════════════════════════╝

本演示将展示以下功能：
1. INSERT 模式 → NORMAL 模式切换
2. 光标导航（j/k 或 ↑/↓）
3. Waterfall 节点展开/折叠（Enter）
4. NORMAL 模式 → INSERT 模式切换

注意：
- 在 INSERT 模式下，按 Esc 进入 NORMAL 模式
- 在 NORMAL 模式下，按 i 返回 INSERT 模式
- 使用 j/k 或方向键在消息间导航
- 按 Enter 展开/折叠 Waterfall 节点
""")

    input("按 Enter 开始演示...")

    print_step(1, "启动 DevKit")
    print("命令: python3 devkit_v04.py")
    print("\n提示：DevKit 将以 INSERT 模式启动")

    print_step(2, "执行登录命令")
    print("在 INSERT 模式下输入: /login")
    print("\n观察：")
    print("- 命令提示符: devkit ▸")
    print("- Statusbar 显示: -- INSERT --")

    print_step(3, "执行 run 命令生成 Waterfall trace")
    print("在 INSERT 模式下输入: /run \"test prompt\"")
    print("\n观察：")
    print("- 生成多条 Waterfall 消息")
    print("- 每条消息显示时间戳、图标、操作名称和详情")

    print_step(4, "切换到 NORMAL 模式")
    print("按键: Esc")
    print("\n观察：")
    print("- Statusbar 变为: -- NORMAL --")
    print("- 提示信息变为: j/k move · Enter expand · i for INSERT")
    print("- 光标自动定位到最后一条可导航消息")
    print("- 当前行显示绿色箭头 ▸ 和蓝色背景高亮")

    print_step(5, "使用 j/k 导航")
    print("按键: j (向下) 或 k (向上)")
    print("\n观察：")
    print("- 绿色箭头 ▸ 跟随光标移动")
    print("- 当前行背景高亮（蓝色背景 + 白色文字）")
    print("- 光标只在可导航消息上移动")

    print_step(6, "展开 Waterfall 节点")
    print("操作: 移动到某个 Waterfall 节点，按 Enter")
    print("\n观察：")
    print("- 展开图标从 ▶ 变为 ▼")
    print("- 显示节点的详细信息（缩进显示）")
    print("  例如:")
    print("    model: claude-opus-4")
    print("    temperature: 0.7")

    print_step(7, "折叠 Waterfall 节点")
    print("操作: 在已展开的节点上再次按 Enter")
    print("\n观察：")
    print("- 展开图标从 ▼ 变回 ▶")
    print("- 详细信息隐藏")

    print_step(8, "返回 INSERT 模式")
    print("按键: i")
    print("\n观察：")
    print("- Statusbar 变回: -- INSERT --")
    print("- 显示命令输入提示符: devkit ▸")
    print("- 可以继续输入命令")

    print_step(9, "测试完整工作流")
    print("建议测试序列:")
    print("1. /login")
    print("2. /new test-project")
    print("3. /run \"test\"")
    print("4. 按 Esc 进入 NORMAL 模式")
    print("5. 使用 j/k 导航所有消息")
    print("6. 对多个 Waterfall 节点进行展开/折叠")
    print("7. 按 i 返回 INSERT 模式")
    print("8. /doctor")
    print("9. 重复步骤 4-7")

    print("\n" + "="*60)
    print("演示说明完成！")
    print("="*60)
    print("\n现在可以启动 DevKit 进行实际测试：")
    print("  cd /Users/amstroy/Downloads/AgentStore/原型")
    print("  python3 devkit_v04.py")
    print("\n快捷键参考：")
    print("  Esc     - 进入 NORMAL 模式")
    print("  i       - 进入 INSERT 模式")
    print("  j / ↓   - 向下移动")
    print("  k / ↑   - 向上移动")
    print("  Enter   - 展开/折叠节点")
    print()

if __name__ == "__main__":
    main()
