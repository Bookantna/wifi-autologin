#!/bin/bash
# Install wifi_login as a macOS LaunchAgent that runs on network change.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PLIST_NAME="com.user.wifi-autologin"
PLIST_PATH="$HOME/Library/LaunchAgents/$PLIST_NAME.plist"
PYTHON=$(command -v python3)

echo "Installing dependencies..."
pip3 install -q -r "$SCRIPT_DIR/requirements.txt"

echo "Writing LaunchAgent plist → $PLIST_PATH"
cat > "$PLIST_PATH" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>$PLIST_NAME</string>

  <key>ProgramArguments</key>
  <array>
    <string>$PYTHON</string>
    <string>$SCRIPT_DIR/wifi_login.py</string>
    <string>--config</string>
    <string>$SCRIPT_DIR/config.yaml</string>
  </array>

  <!-- Trigger on network interface change -->
  <key>WatchPaths</key>
  <array>
    <string>/Library/Preferences/SystemConfiguration</string>
  </array>

  <!-- Also run at login -->
  <key>RunAtLoad</key>
  <true/>

  <key>StandardOutPath</key>
  <string>/tmp/wifi-autologin.log</string>
  <key>StandardErrorPath</key>
  <string>/tmp/wifi-autologin-err.log</string>

  <key>ThrottleInterval</key>
  <integer>10</integer>
</dict>
</plist>
EOF

launchctl unload "$PLIST_PATH" 2>/dev/null || true
launchctl load -w "$PLIST_PATH"
echo "LaunchAgent loaded. Triggers on network change and at login."
echo "Logs: /tmp/wifi-autologin.log"
