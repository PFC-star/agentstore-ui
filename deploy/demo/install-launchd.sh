#!/usr/bin/env bash
# Optional: start the public demo at login.
#
#   ./deploy/demo/install-launchd.sh            # install and start
#   ./deploy/demo/install-launchd.sh uninstall  # remove
#
# The LaunchAgent only runs `democtl.sh start`; it does not reset state on its own.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
LABEL="com.agentstore.demo"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
UID_NUM="$(id -u)"

if [ "${1:-install}" = "uninstall" ]; then
    launchctl bootout "gui/$UID_NUM/$LABEL" 2>/dev/null || true
    rm -f "$PLIST"
    echo "已卸载 $LABEL"
    exit 0
fi

mkdir -p "$HOME/Library/LaunchAgents" "$ROOT/deploy/state"

cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>$LABEL</string>
  <key>ProgramArguments</key>
  <array>
    <string>/bin/bash</string>
    <string>$ROOT/deploy/demo/democtl.sh</string>
    <string>start</string>
  </array>
  <key>WorkingDirectory</key>
  <string>$ROOT</string>
  <key>RunAtLoad</key>
  <true/>
  <key>KeepAlive</key>
  <false/>
  <key>ThrottleInterval</key>
  <integer>10</integer>
  <key>StandardOutPath</key>
  <string>$ROOT/deploy/state/launchd.log</string>
  <key>StandardErrorPath</key>
  <string>$ROOT/deploy/state/launchd.err.log</string>
</dict>
</plist>
EOF

launchctl bootout "gui/$UID_NUM/$LABEL" 2>/dev/null || true
launchctl bootstrap "gui/$UID_NUM" "$PLIST"
echo "已安装并启动 $LABEL"
echo "plist: $PLIST"
echo "卸载: $ROOT/deploy/demo/install-launchd.sh uninstall"
