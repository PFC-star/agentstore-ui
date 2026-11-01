#!/usr/bin/env bash
# Control the public DevKit terminal demo.
#
#   ./deploy/demo/democtl.sh start
#   ./deploy/demo/democtl.sh status
#   ./deploy/demo/democtl.sh credentials
#   ./deploy/demo/democtl.sh package
#   ./deploy/demo/democtl.sh stop
#   ./deploy/demo/democtl.sh restart
#
# The demo binds ttyd to 127.0.0.1:3000 and expects a named Cloudflare tunnel
# created by deploy/demo/setup-tunnel.sh. It runs the installed `trismind`
# command from deploy/state/venv, generated from dist/*.whl.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
STATE="$ROOT/deploy/state"
DEMO_HOME="$STATE/home"
DEMO_WORKSPACE="$STATE/workspace"
DEMO_VENV="$STATE/venv"
TRISMIND="$DEMO_VENV/bin/trismind"
SITE_CUSTOMIZE_DIR="$ROOT/deploy/demo"
TTYD="$(command -v ttyd || echo /opt/homebrew/bin/ttyd)"
CLOUDFLARED="$(command -v cloudflared || echo /opt/homebrew/bin/cloudflared)"
TMUX="$(command -v tmux || true)"
TMUX_SOCKET="devkit-demo"
TMUX_CONF="$ROOT/deploy/demo/tmux.conf"
PORT=3000
TUNNEL_NAME="${TUNNEL_NAME:-devkit-demo}"
TUNNEL_CONFIG="$STATE/cloudflared.yml"
CREDENTIALS="$STATE/credentials.env"
TTYD_PID_FILE="$STATE/ttyd.pid"
TUNNEL_PID_FILE="$STATE/tunnel.pid"
CAFFEINATE_PID_FILE="$STATE/caffeinate.pid"

mkdir -p "$STATE" "$DEMO_HOME" "$DEMO_WORKSPACE"

ensure_credentials() {
    if [ ! -f "$CREDENTIALS" ]; then
        local pass
        pass="$(openssl rand -hex 16)"
        cat > "$CREDENTIALS" <<EOF
TTYD_USER=devkit
TTYD_PASS=$pass
EOF
        chmod 600 "$CREDENTIALS"
    fi
    # shellcheck disable=SC1090
    source "$CREDENTIALS"
}

is_running() {
    local pid_file="$1"
    [ -f "$pid_file" ] && kill -0 "$(cat "$pid_file")" 2>/dev/null
}

stop_pid() {
    local pid_file="$1"
    if is_running "$pid_file"; then
        kill "$(cat "$pid_file")" 2>/dev/null || true
        sleep 0.3
        if is_running "$pid_file"; then
            kill -9 "$(cat "$pid_file")" 2>/dev/null || true
        fi
    fi
    rm -f "$pid_file"
}

prepare_workspace() {
    rm -rf "$DEMO_WORKSPACE"
    mkdir -p "$DEMO_WORKSPACE"
    # Reset the demo's persisted project/session state together with its files.
    rm -f "$DEMO_HOME/.devkit_v04_state.json"
    # Use the documented shell path: an empty directory plus `trismind demo`.
    if ! (cd "$DEMO_WORKSPACE" && HOME="$DEMO_HOME" PATH="$DEMO_VENV/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin" \
        "$TRISMIND" demo --setup-only >/dev/null); then
        echo "无法用 trismind demo 生成演示项目，请检查 $DEMO_VENV" >&2
        exit 1
    fi
    # The demo project may carry placeholder secrets; never publish them.
    if [ -f "$DEMO_WORKSPACE/trismind/config.yaml" ]; then
        sed -i '' -E \
            's/(GITHUB_TOKEN:[[:space:]]*).*/\1"<redacted>"/; s/(BING_API_KEY:[[:space:]]*).*/\1"<redacted>"/' \
            "$DEMO_WORKSPACE/trismind/config.yaml"
    fi
}

start_ttyd() {
    if is_running "$TTYD_PID_FILE"; then
        echo "ttyd 已在运行 (pid $(cat "$TTYD_PID_FILE"))"
        return
    fi
    if lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
        echo "端口 $PORT 已被占用，请先停止占用进程。" >&2
        exit 1
    fi
    if [ ! -x "$TRISMIND" ]; then
        echo "缺少演示环境。请先执行: ./deploy/demo/install-demo-package.sh" >&2
        exit 1
    fi
    ensure_credentials
    prepare_workspace

    local -a child_cmd
    if [ -n "$TMUX" ]; then
        # tmux keeps the TUI alive when the browser WebSocket drops; the next
        # browser connection reattaches to the same session.
        child_cmd=("$TMUX" -L "$TMUX_SOCKET" -f "$TMUX_CONF" new -A -s devkit-demo \
            -c "$DEMO_WORKSPACE" "$TRISMIND")
    else
        child_cmd=("$TRISMIND")
    fi

    # Clean environment: the public demo must not inherit host API keys.
    # PYTHONPATH loads sitecustomize.py, which disables !bash and the editor.
    nohup env -i \
        HOME="$DEMO_HOME" \
        DEVKIT_DEMO_HOME="$DEMO_HOME" \
        DEVKIT_DEMO_WORKSPACE="$DEMO_WORKSPACE" \
        EDITOR="/usr/bin/true" \
        VISUAL="/usr/bin/true" \
        PYTHONPATH="$SITE_CUSTOMIZE_DIR" \
        PATH="$DEMO_VENV/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin" \
        LANG="en_US.UTF-8" \
        LC_ALL="en_US.UTF-8" \
        TERM="xterm-256color" \
        "$TTYD" \
        -p "$PORT" \
        -i 127.0.0.1 \
        -W \
        -m 4 \
        -P 60 \
        -c "$TTYD_USER:$TTYD_PASS" \
        -w "$DEMO_WORKSPACE" \
        "${child_cmd[@]}" \
        >"$STATE/ttyd.log" 2>&1 &
    echo $! > "$TTYD_PID_FILE"
    sleep 1
    if ! is_running "$TTYD_PID_FILE"; then
        echo "ttyd 启动失败，查看 $STATE/ttyd.log" >&2
        tail -20 "$STATE/ttyd.log" >&2 || true
        exit 1
    fi
    start_caffeinate
    echo "ttyd 已启动: http://127.0.0.1:$PORT"
}

start_caffeinate() {
    if ! command -v caffeinate >/dev/null 2>&1; then
        return
    fi
    if is_running "$CAFFEINATE_PID_FILE"; then
        return
    fi
    nohup caffeinate -is -w "$(cat "$TTYD_PID_FILE")" >/dev/null 2>&1 &
    echo $! > "$CAFFEINATE_PID_FILE"
}

start_tunnel() {
    if [ ! -f "$TUNNEL_CONFIG" ]; then
        echo "未找到 $TUNNEL_CONFIG"
        echo "请先执行 deploy/demo/setup-tunnel.sh（需要 Cloudflare 登录）。"
        return 1
    fi
    if is_running "$TUNNEL_PID_FILE"; then
        echo "cloudflared 已在运行 (pid $(cat "$TUNNEL_PID_FILE"))"
        return 0
    fi
    nohup "$CLOUDFLARED" --config "$TUNNEL_CONFIG" tunnel run "$TUNNEL_NAME" \
        >"$STATE/tunnel.log" 2>&1 &
    echo $! > "$TUNNEL_PID_FILE"
    sleep 2
    if ! is_running "$TUNNEL_PID_FILE"; then
        echo "cloudflared 启动失败，查看 $STATE/tunnel.log" >&2
        tail -20 "$STATE/tunnel.log" >&2 || true
        return 1
    fi
    echo "cloudflared 已启动: https://devkit.amstroy.com.co/ (兼容: https://demo.amstroy.com.co/)"
}

status() {
    if is_running "$TTYD_PID_FILE"; then
        echo "ttyd:       运行中 (http://127.0.0.1:$PORT, pid $(cat "$TTYD_PID_FILE"))"
    else
        echo "ttyd:       未运行"
    fi
    if is_running "$TUNNEL_PID_FILE"; then
        echo "cloudflared: 运行中 (https://devkit.amstroy.com.co/, pid $(cat "$TUNNEL_PID_FILE"))"
    else
        echo "cloudflared: 未运行"
    fi
    if is_running "$CAFFEINATE_PID_FILE"; then
        echo "caffeinate: 运行中 (阻止空闲休眠)"
    fi
    if [ -x "$TRISMIND" ]; then
        echo "package:    $("$TRISMIND" --version | head -1)"
    else
        echo "package:    未安装（运行 ./deploy/demo/install-demo-package.sh）"
    fi
    if [ -f "$CREDENTIALS" ]; then
        echo "访问口令:   $CREDENTIALS"
    fi
}

case "${1:-start}" in
    start)
        ensure_credentials
        start_ttyd
        start_tunnel || true
        echo
        echo "用户名: $TTYD_USER"
        echo "密码:   $TTYD_PASS"
        echo "凭证文件: $CREDENTIALS"
        ;;
    stop)
        stop_pid "$CAFFEINATE_PID_FILE"
        stop_pid "$TTYD_PID_FILE"
        if [ -n "$TMUX" ]; then
            "$TMUX" -L "$TMUX_SOCKET" kill-server 2>/dev/null || true
        fi
        stop_pid "$TUNNEL_PID_FILE"
        echo "已停止"
        ;;
    restart)
        "$0" stop
        "$0" start
        ;;
    status)
        status
        ;;
    credentials)
        ensure_credentials
        echo "用户名: $TTYD_USER"
        echo "密码:   $TTYD_PASS"
        ;;
    package)
        "$ROOT/deploy/demo/install-demo-package.sh"
        ;;
    *)
        echo "用法: $0 {start|stop|restart|status|credentials|package}" >&2
        exit 2
        ;;
esac
