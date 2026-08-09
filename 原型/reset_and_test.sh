#!/bin/bash
# 重置 DevKit 原型状态并测试

echo "=== DevKit 原型重置与测试 ==="
echo ""

# 1. 删除旧状态
if [ -f ~/.devkit_prototype_state.json ]; then
    echo "✓ 删除旧状态文件"
    rm ~/.devkit_prototype_state.json
else
    echo "✓ 没有旧状态文件"
fi

echo ""
echo "=== 现在可以运行原型 ==="
echo ""
echo "运行命令："
echo "  cd /Users/amstroy/Downloads/AgentStore/原型"
echo "  source venv/bin/activate"
echo "  python devkit_prototype.py"
echo ""
echo "首次使用流程："
echo "  1. /login alice"
echo "  2. /new"
echo "     - 项目名称: test-agent"
echo "     - 项目路径: ~/test-agent"
echo "     - 模板: basic"
echo "  3. /doctor"
echo "  4. /run \"hello\""
echo "  5. /artifacts"
echo "  6. /help"
echo ""
echo "退出: /exit 或 Ctrl+C"
echo ""
