#!/usr/bin/env bash
# DevKit web deployment helper.
# Local URL is stable: http://127.0.0.1:3000
# For a stable public URL, set CLOUDFLARE_TUNNEL_TOKEN and run start.

set -e
PORT=3000
DOCS_PORT=3001
DIR="$(cd "$(dirname "$0")" && pwd)"
VENV="$DIR/.venv/bin/python3"
if [ ! -x "$VENV" ]; then VENV="$DIR/../.venv/bin/python3"; fi
ENTRY="$DIR/devkit_v04.py"
LOG_DIR="$DIR/.trismind/serve"
PID_FILE="$LOG_DIR/ttyd.pid"
DOCS_PID_FILE="$LOG_DIR/docs.pid"
TUNNEL_PID_FILE="$LOG_DIR/tunnel.pid"
mkdir -p "$LOG_DIR"

# ttyd 访问鉴权：不设则默认 admin / devkit（暴露公网前务必改成强口令）。
# 优先级：环境变量 > 默认值。
TTYD_USER="${TTYD_USER:-admin}"
TTYD_PASS="${TTYD_PASS:-devkit}"

port_listening() {
    lsof -nP -iTCP:"$1" -sTCP:LISTEN >/dev/null 2>&1
}

stop() {
    if [ -f "$PID_FILE" ]; then kill "$(cat "$PID_FILE")" 2>/dev/null || true; rm -f "$PID_FILE"; fi
    if [ -f "$DOCS_PID_FILE" ]; then kill "$(cat "$DOCS_PID_FILE")" 2>/dev/null || true; rm -f "$DOCS_PID_FILE"; fi
    if [ -f "$TUNNEL_PID_FILE" ]; then kill "$(cat "$TUNNEL_PID_FILE")" 2>/dev/null || true; rm -f "$TUNNEL_PID_FILE"; fi
    echo "已关闭"
}

status() {
    if { [ -f "$PID_FILE" ] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null; } || port_listening "$PORT"; then
        echo "运行中: http://127.0.0.1:$PORT"
    else
        echo "未运行"
        return 1
    fi
    if { [ -f "$DOCS_PID_FILE" ] && kill -0 "$(cat "$DOCS_PID_FILE")" 2>/dev/null; } || port_listening "$DOCS_PORT"; then
        echo "教程站: http://127.0.0.1:$DOCS_PORT"
    else
        echo "教程站未运行"
    fi
}

if [ "${1:-}" = "stop" ]; then
    stop
    exit 0
fi

if [ "${1:-}" = "update" ] || [ "${1:-}" = "restart" ]; then
    "$0" stop
    shift || true
fi

if [ "${1:-}" = "status" ]; then
    status
    exit $?
fi
sleep 0.5

if port_listening "$PORT"; then
    echo "端口 $PORT 已被占用（可能是 deploy/demo 公网演示），跳过本地 ttyd。"
    echo "公网演示更新请执行: deploy/demo/democtl.sh restart"
else
    echo "启动 ttyd ..."
    nohup ttyd -p "$PORT" -W --interface 0.0.0.0 --credential "$TTYD_USER:$TTYD_PASS" "$VENV" "$ENTRY" >"$LOG_DIR/ttyd.log" 2>&1 < /dev/null &
    echo $! > "$PID_FILE"
    sleep 1
fi
status

if port_listening "$DOCS_PORT"; then
    echo "教程站已在运行: http://127.0.0.1:$DOCS_PORT"
else
    echo "启动教程站 ..."
    nohup "$VENV" -m http.server "$DOCS_PORT" --bind 0.0.0.0 --directory "$DIR/../docs/site" >"$LOG_DIR/docs.log" 2>&1 < /dev/null &
    echo $! > "$DOCS_PID_FILE"
    sleep 1
    echo "教程站: http://127.0.0.1:$DOCS_PORT"
fi

if [ -n "${CLOUDFLARE_TUNNEL_TOKEN:-}" ]; then
    echo "启动 Cloudflare named tunnel ..."
    nohup cloudflared tunnel run --no-autoupdate --token "$CLOUDFLARE_TUNNEL_TOKEN" >"$LOG_DIR/cloudflared.log" 2>&1 < /dev/null &
    echo $! > "$TUNNEL_PID_FILE"
    echo "固定公网域名由 Cloudflare Tunnel 配置决定，服务更新后保持不变。"
else
    echo "未启动公网隧道：缺少 CLOUDFLARE_TUNNEL_TOKEN。"
    if [ -f "$DIR/../deploy/state/cloudflared.yml" ]; then
        echo "检测到已有 deploy/demo 命名隧道配置: https://demo.amstroy.com.co/"
    fi
    echo "本机稳定地址: http://127.0.0.1:$PORT"
    echo "教程站地址: http://127.0.0.1:$DOCS_PORT"
    echo "要让他人长期访问，请配置命名 Tunnel token 后重新运行。"
fi
