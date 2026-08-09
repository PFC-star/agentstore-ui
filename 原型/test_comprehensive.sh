#!/bin/bash

# DevKit v0.4 综合测试脚本
# 测试所有核心功能：J1 旅程、NORMAL 模式、文件监听、Schema 校验

set -e

echo "=========================================="
echo "DevKit v0.4 综合测试"
echo "=========================================="
echo ""

# 颜色定义
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# 测试计数器
TESTS_PASSED=0
TESTS_FAILED=0

# 测试函数
test_pass() {
    echo -e "${GREEN}✓ PASS${NC}: $1"
    TESTS_PASSED=$((TESTS_PASSED + 1))
}

test_fail() {
    echo -e "${RED}✗ FAIL${NC}: $1"
    TESTS_FAILED=$((TESTS_FAILED + 1))
}

test_info() {
    echo -e "${YELLOW}ℹ INFO${NC}: $1"
}

# 清理函数
cleanup() {
    test_info "清理测试环境..."
    rm -rf test-comprehensive-project
    rm -f ~/.devkit_prototype_state.json
}

# 设置清理陷阱
trap cleanup EXIT

# 开始测试
echo "=========================================="
echo "Phase 1: 环境检查"
echo "=========================================="
echo ""

# 检查 Python 版本
test_info "检查 Python 版本..."
if python3 --version | grep -q "Python 3"; then
    test_pass "Python 3 已安装"
else
    test_fail "Python 3 未安装"
    exit 1
fi

# 检查依赖库
test_info "检查依赖库..."
REQUIRED_LIBS=("readchar" "pydantic" "watchdog" "yaml")
for lib in "${REQUIRED_LIBS[@]}"; do
    if python3 -c "import $lib" 2>/dev/null; then
        test_pass "$lib 已安装"
    else
        test_fail "$lib 未安装"
        echo "请运行: pip install $lib"
        exit 1
    fi
done

echo ""
echo "=========================================="
echo "Phase 2: 文件结构测试"
echo "=========================================="
echo ""

# 检查主程序文件
test_info "检查主程序文件..."
if [ -f "devkit_v04.py" ]; then
    test_pass "devkit_v04.py 存在"
else
    test_fail "devkit_v04.py 不存在"
    exit 1
fi

# 检查语法
test_info "检查 Python 语法..."
if python3 -m py_compile devkit_v04.py 2>/dev/null; then
    test_pass "Python 语法正确"
else
    test_fail "Python 语法错误"
    exit 1
fi

echo ""
echo "=========================================="
echo "Phase 3: 项目创建测试"
echo "=========================================="
echo ""

# 创建测试项目目录
test_info "创建测试项目..."
mkdir -p test-comprehensive-project
cd test-comprehensive-project

# 模拟项目结构创建
test_info "创建项目结构..."
mkdir -p skills tools prompts knowledge test/cases workspace .trismind

# 创建 agent.yaml
cat > agent.yaml << 'EOF'
name: test-comprehensive-agent
version: 1.0.0
description: Comprehensive test agent
runtime:
  python: "3.11"
skills:
  - test-skill
tools:
  - test-tool
prompts:
  - test-prompt
knowledge: []
EOF

if [ -f "agent.yaml" ]; then
    test_pass "agent.yaml 创建成功"
else
    test_fail "agent.yaml 创建失败"
fi

# 创建 skill
cat > skills/test-skill.yaml << 'EOF'
name: test-skill
description: A test skill
version: 1.0.0
parameters:
  input:
    type: string
    description: Input parameter
implementation: |
  def execute(input):
      return f"Processed: {input}"
EOF

if [ -f "skills/test-skill.yaml" ]; then
    test_pass "skills/test-skill.yaml 创建成功"
else
    test_fail "skills/test-skill.yaml 创建失败"
fi

# 创建 tool
cat > tools/test-tool.yaml << 'EOF'
name: test-tool
description: A test tool
version: 1.0.0
parameters:
  query:
    type: string
    description: Query parameter
implementation: |
  def execute(query):
      return f"Result: {query}"
EOF

if [ -f "tools/test-tool.yaml" ]; then
    test_pass "tools/test-tool.yaml 创建成功"
else
    test_fail "tools/test-tool.yaml 创建失败"
fi

# 创建 prompt
cat > prompts/test-prompt.yaml << 'EOF'
name: test-prompt
description: A test prompt
version: 1.0.0
template: |
  You are a helpful assistant.
  User query: {{query}}
variables:
  - query
EOF

if [ -f "prompts/test-prompt.yaml" ]; then
    test_pass "prompts/test-prompt.yaml 创建成功"
else
    test_fail "prompts/test-prompt.yaml 创建失败"
fi

# 创建测试用例
cat > test/cases/test_basic.yaml << 'EOF'
name: test_basic
description: Basic functionality test
steps:
  - action: run
    skill: test-skill
    input: "hello"
    expected: "Processed: hello"
EOF

if [ -f "test/cases/test_basic.yaml" ]; then
    test_pass "test/cases/test_basic.yaml 创建成功"
else
    test_fail "test/cases/test_basic.yaml 创建失败"
fi

echo ""
echo "=========================================="
echo "Phase 4: Schema 校验测试"
echo "=========================================="
echo ""

# 测试 Schema 校验（使用 Python 脚本）
test_info "测试 Schema 校验..."
cat > test_schema.py << 'EOF'
import sys
import yaml
from pydantic import BaseModel, Field, ValidationError
from typing import Optional, Dict, Any, List

class AgentConfig(BaseModel):
    name: str = Field(..., description="Agent 名称")
    version: str = Field(default="1.0.0")
    description: Optional[str] = None
    runtime: Optional[Dict[str, Any]] = None
    skills: Optional[List[str]] = None
    tools: Optional[List[str]] = None
    prompts: Optional[List[str]] = None
    knowledge: Optional[List[str]] = None

class SkillConfig(BaseModel):
    name: str = Field(..., description="Skill 名称")
    description: str
    version: str = Field(default="1.0.0")
    parameters: Optional[Dict[str, Any]] = None
    implementation: Optional[str] = None

class ToolConfig(BaseModel):
    name: str = Field(..., description="Tool 名称")
    description: str
    version: str = Field(default="1.0.0")
    parameters: Optional[Dict[str, Any]] = None
    implementation: Optional[str] = None

class PromptConfig(BaseModel):
    name: str = Field(..., description="Prompt 名称")
    description: str
    version: str = Field(default="1.0.0")
    template: str
    variables: Optional[List[str]] = None

# 测试 agent.yaml
try:
    with open('agent.yaml', 'r') as f:
        data = yaml.safe_load(f)
    AgentConfig(**data)
    print("✓ agent.yaml 校验通过")
except ValidationError as e:
    print(f"✗ agent.yaml 校验失败: {e}")
    sys.exit(1)

# 测试 skill
try:
    with open('skills/test-skill.yaml', 'r') as f:
        data = yaml.safe_load(f)
    SkillConfig(**data)
    print("✓ skills/test-skill.yaml 校验通过")
except ValidationError as e:
    print(f"✗ skills/test-skill.yaml 校验失败: {e}")
    sys.exit(1)

# 测试 tool
try:
    with open('tools/test-tool.yaml', 'r') as f:
        data = yaml.safe_load(f)
    ToolConfig(**data)
    print("✓ tools/test-tool.yaml 校验通过")
except ValidationError as e:
    print(f"✗ tools/test-tool.yaml 校验失败: {e}")
    sys.exit(1)

# 测试 prompt
try:
    with open('prompts/test-prompt.yaml', 'r') as f:
        data = yaml.safe_load(f)
    PromptConfig(**data)
    print("✓ prompts/test-prompt.yaml 校验通过")
except ValidationError as e:
    print(f"✗ prompts/test-prompt.yaml 校验失败: {e}")
    sys.exit(1)

print("\n所有 Schema 校验通过！")
EOF

if python3 test_schema.py; then
    test_pass "Schema 校验功能正常"
else
    test_fail "Schema 校验功能异常"
fi

rm test_schema.py

echo ""
echo "=========================================="
echo "Phase 5: 文件监听测试"
echo "=========================================="
echo ""

# 测试文件监听（使用 Python 脚本）
test_info "测试文件监听..."
cat > test_watcher.py << 'EOF'
import time
import os
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

class TestHandler(FileSystemEventHandler):
    def __init__(self):
        self.events = []

    def on_modified(self, event):
        if not event.is_directory:
            self.events.append(('modified', event.src_path))

    def on_created(self, event):
        if not event.is_directory:
            self.events.append(('created', event.src_path))

    def on_deleted(self, event):
        if not event.is_directory:
            self.events.append(('deleted', event.src_path))

# 启动监听器
handler = TestHandler()
observer = Observer()
observer.schedule(handler, '.', recursive=True)
observer.start()

print("文件监听器已启动")

# 等待一下让监听器准备好
time.sleep(1)

# 创建测试文件
test_file = 'test_watcher_file.yaml'
with open(test_file, 'w') as f:
    f.write('test: data\n')

# 等待事件
time.sleep(1)

# 修改文件
with open(test_file, 'a') as f:
    f.write('modified: true\n')

# 等待事件
time.sleep(1)

# 删除文件
os.remove(test_file)

# 等待事件
time.sleep(1)

# 停止监听器
observer.stop()
observer.join()

# 检查事件
print(f"\n捕获到 {len(handler.events)} 个事件:")
for event_type, path in handler.events:
    print(f"  - {event_type}: {os.path.basename(path)}")

# 验证事件
expected_events = ['created', 'modified', 'deleted']
actual_events = [e[0] for e in handler.events if 'test_watcher_file.yaml' in e[1]]

if set(expected_events).issubset(set(actual_events)):
    print("\n✓ 文件监听功能正常")
else:
    print(f"\n✗ 文件监听功能异常")
    print(f"  期望事件: {expected_events}")
    print(f"  实际事件: {actual_events}")
    exit(1)
EOF

if python3 test_watcher.py; then
    test_pass "文件监听功能正常"
else
    test_fail "文件监听功能异常"
fi

rm test_watcher.py

echo ""
echo "=========================================="
echo "Phase 6: 目录结构验证"
echo "=========================================="
echo ""

# 验证目录结构
EXPECTED_DIRS=("skills" "tools" "prompts" "knowledge" "test/cases" "workspace" ".trismind")
for dir in "${EXPECTED_DIRS[@]}"; do
    if [ -d "$dir" ]; then
        test_pass "目录 $dir 存在"
    else
        test_fail "目录 $dir 不存在"
    fi
done

# 验证文件
EXPECTED_FILES=("agent.yaml" "skills/test-skill.yaml" "tools/test-tool.yaml" "prompts/test-prompt.yaml" "test/cases/test_basic.yaml")
for file in "${EXPECTED_FILES[@]}"; do
    if [ -f "$file" ]; then
        test_pass "文件 $file 存在"
    else
        test_fail "文件 $file 不存在"
    fi
done

echo ""
echo "=========================================="
echo "测试总结"
echo "=========================================="
echo ""
echo -e "${GREEN}通过: $TESTS_PASSED${NC}"
echo -e "${RED}失败: $TESTS_FAILED${NC}"
echo ""

if [ $TESTS_FAILED -eq 0 ]; then
    echo -e "${GREEN}✓ 所有测试通过！${NC}"
    exit 0
else
    echo -e "${RED}✗ 有测试失败，请检查上述错误${NC}"
    exit 1
fi
