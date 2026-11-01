#!/usr/bin/env bash
# One-time Cloudflare Named Tunnel setup for demo.amstroy.com.co.
#
# Prerequisite: cloudflared tunnel login
#   (opens a browser; authorise the amstroy.com.co zone)
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
STATE="$ROOT/deploy/state"
HOSTNAME="${DEMO_HOSTNAME:-demo.amstroy.com.co}"
ALT_HOSTNAME="${DEMO_ALT_HOSTNAME:-devkit.amstroy.com.co}"
TUNNEL_NAME="${TUNNEL_NAME:-devkit-demo}"
CONFIG="$STATE/cloudflared.yml"
CLOUDFLARED="$(command -v cloudflared || echo /opt/homebrew/bin/cloudflared)"

mkdir -p "$STATE"

if [ ! -f "$HOME/.cloudflared/cert.pem" ]; then
    echo "未找到 ~/.cloudflared/cert.pem，请先执行："
    echo "  cloudflared tunnel login"
    exit 1
fi

if ! "$CLOUDFLARED" tunnel list --output json 2>/dev/null | \
    python3 -c 'import json,sys; sys.exit(0 if any(t.get("name")=="'"$TUNNEL_NAME"'" for t in json.load(sys.stdin)) else 1)'; then
    echo "创建隧道 $TUNNEL_NAME ..."
    "$CLOUDFLARED" tunnel create "$TUNNEL_NAME"
fi

TUNNEL_ID="$("$CLOUDFLARED" tunnel list --output json | python3 -c '
import json, sys
name = sys.argv[1]
for t in json.load(sys.stdin):
    if t.get("name") == name:
        print(t["id"])
        break
' "$TUNNEL_NAME")"

if [ -z "$TUNNEL_ID" ]; then
    echo "无法解析隧道 ID" >&2
    exit 1
fi

cat > "$CONFIG" <<EOF
tunnel: $TUNNEL_ID
credentials-file: $HOME/.cloudflared/$TUNNEL_ID.json
edge-ip-version: "4"
ingress:
  - hostname: $HOSTNAME
    service: http://127.0.0.1:3000
    originRequest:
      httpHostHeader: $HOSTNAME
  - hostname: $ALT_HOSTNAME
    service: http://127.0.0.1:3000
    originRequest:
      httpHostHeader: $ALT_HOSTNAME
  - service: http_status:404
EOF

echo "路由 DNS: $HOSTNAME -> $TUNNEL_ID"
"$CLOUDFLARED" tunnel route dns "$TUNNEL_NAME" "$HOSTNAME" || true
echo "路由 DNS: $ALT_HOSTNAME -> $TUNNEL_ID"
"$CLOUDFLARED" tunnel route dns "$TUNNEL_NAME" "$ALT_HOSTNAME" || true

echo "隧道配置已写入: $CONFIG"
echo "下一步: ./deploy/demo/democtl.sh start"
