#!/usr/bin/env bash
# DevKit 原型一键部署脚本
# 用法: ./serve.sh        启动
#       ./serve.sh stop    关闭

set -e
PORT=3000
DIR="$(cd "$(dirname "$0")" && pwd)"
VENV="$DIR/../.venv/bin/python3"
ENTRY="$DIR/devkit_v04.py"

stop() {
    pkill -f "ttyd.*$PORT" 2>/dev/null || true
    pkill -f "localtunnel --port $PORT" 2>/dev/null || true
    echo "已关闭"
}

if [ "${1:-}" = "stop" ]; then
    stop
    exit 0
fi

stop
sleep 0.5

echo "启动 ttyd ..."
ttyd -p "$PORT" -W --interface 0.0.0.0 "$VENV" "$ENTRY" >/dev/null 2>&1 &
sleep 1

echo "启动 localtunnel ..."
npx --yes localtunnel --port "$PORT" 2>&1 | while IFS= read -r line; do
    echo "$line"
    if [[ "$line" == *"your url is:"* ]]; then
        echo ""
        echo "==> 对方浏览器打开上面的 URL 即可访问"
        echo "==> 按 Ctrl+C 关闭"
    fi
done

stop
