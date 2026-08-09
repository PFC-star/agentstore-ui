#!/bin/bash
# J1 旅程测试脚本

cd "$(dirname "$0")"

echo "=== J1 Journey Test ==="
echo ""
echo "Step 1: 启动 DevKit（应该显示欢迎信息）"
echo "Step 2: /login（登录）"
echo "Step 3: /new（创建项目 - 快速模式）"
echo "Step 4: /skill new（创建 Skill - 快速模式）"
echo "Step 5: /run（运行 Agent）"
echo "Step 6: /test（运行测试）"
echo "Step 7: /build（构建项目）"
echo "Step 8: /submit（提交审核）"
echo "Step 9: /status（查看状态）"
echo ""

# 创建测试项目目录
TEST_PROJECT_DIR="/tmp/devkit-test-$(date +%s)"
mkdir -p "$TEST_PROJECT_DIR"

echo "Test project directory: $TEST_PROJECT_DIR"
echo ""

# 运行测试
python3 devkit_v04.py <<EOF
/login alice@example.com
/new test-journey $TEST_PROJECT_DIR/test-journey full
/skill new greeting
/run "Say hello to the user"
/test skill greeting
/build
/submit
/status
/exit
EOF

echo ""
echo "=== Test Complete ==="
echo "Project created at: $TEST_PROJECT_DIR/test-journey"
echo ""
echo "Checking created files..."
ls -la "$TEST_PROJECT_DIR/test-journey" 2>/dev/null || echo "Project directory not found"
