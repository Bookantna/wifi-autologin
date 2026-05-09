# WiFi Auto-Login — User Manual

## Requirements

- Python 3.8+
- pip

Install dependencies:

```bash
pip install -r requirements.txt
```

---

## Quick Start Guide

### Step 1 — Find your portal's field selectors

1. Connect to the WiFi network
2. Open browser — captive portal login page should appear
3. Right-click username field → **Inspect**
4. Note the `name` or `id` attribute (e.g. `name="username"` → selector is `input[name='username']`)
5. Repeat for password field

### Step 2 — Edit config.yaml

```yaml
portals:
  - ssid: "YourWiFiName"          # exact SSID, case-sensitive
    portal_url: "http://10.0.0.1/login"
    fields:
      username: "input[name='username']"
      password: "input[name='password']"
    credentials:
      username: "youruser"
      password: "yourpassword"
```

If the portal has no credentials (click-through only), leave `fields` and `credentials` empty:

```yaml
portals:
  - ssid: "HotelGuest"
    portal_url: "http://10.0.0.1/welcome"
    fields: {}
    credentials: {}
```

### Step 3 — Test before automating

```bash
# Dry-run: detect portal, skip login
python wifi_login.py --ssid "YourWiFiName" --dry-run

# Real run with debug output
python wifi_login.py --ssid "YourWiFiName" -v
```

Expected output when successful:

```
10:01:05 [INFO] Connected SSID: YourWiFiName
10:01:05 [INFO] Captive portal detected
10:01:06 [INFO] Fetching portal page: http://10.0.0.1/login
10:01:06 [INFO] Submitting login form → http://10.0.0.1/login [POST]
10:01:07 [INFO] Login successful
10:01:08 [INFO] Internet connectivity confirmed
```

### Step 4 — Set up auto-run (see section below)

---

## CLI Reference

| Flag | Description |
|------|-------------|
| `-c`, `--config PATH` | Path to config file (default: `./config.yaml`) |
| `--ssid NAME` | Override SSID detection (for testing) |
| `--dry-run` | Detect portal only, skip form submission |
| `-v`, `--verbose` | Debug logging (shows field names, HTTP details) |

---

## Auto-Run Setup

### macOS

Installs a **LaunchAgent** that triggers automatically when the network changes (e.g. joining a new WiFi) and at login.

```bash
bash install_mac.sh
```

The agent watches `/Library/Preferences/SystemConfiguration` for changes — this directory updates every time macOS switches networks.

**Log files:**

```bash
tail -f /tmp/wifi-autologin.log       # stdout
tail -f /tmp/wifi-autologin-err.log   # stderr
```

---

### Windows

Installs a **Task Scheduler** task that runs at logon and repeats every minute.

Open PowerShell as Administrator, then:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\install_windows.ps1
```

**View logs:** Task Scheduler → Task Scheduler Library → `WiFiAutoLogin` → History tab.

---

## Cancel Auto-Run

### macOS — Unload LaunchAgent

Stop and remove the agent (does not delete any files):

```bash
launchctl unload ~/Library/LaunchAgents/com.user.wifi-autologin.plist
rm ~/Library/LaunchAgents/com.user.wifi-autologin.plist
```

To temporarily pause without removing:

```bash
launchctl unload ~/Library/LaunchAgents/com.user.wifi-autologin.plist
```

To re-enable:

```bash
launchctl load -w ~/Library/LaunchAgents/com.user.wifi-autologin.plist
```

---

### Windows — Remove Scheduled Task

Open PowerShell as Administrator:

```powershell
Unregister-ScheduledTask -TaskName "WiFiAutoLogin" -Confirm:$false
```

To temporarily disable without removing:

```powershell
Disable-ScheduledTask -TaskName "WiFiAutoLogin"
```

To re-enable:

```powershell
Enable-ScheduledTask -TaskName "WiFiAutoLogin"
```

---

## Troubleshooting

**"No portal config for SSID" — but SSID is in config.yaml**
SSID match is case-sensitive and exact. Run with `-v` to see what SSID was detected:
```bash
python wifi_login.py -v 2>&1 | grep "SSID"
```

**"Selector matched nothing on portal page"**
Portal HTML may have changed, or the page requires a prior redirect to set cookies. Try navigating to `portal_url` in browser first, then inspect the actual form HTML.

**Login submits but still behind portal**
- Add `success_string` to config — a unique string from the post-login page
- Check if portal sets a cookie and requires it on subsequent requests (session is preserved automatically)
- Some portals require MAC address registration on first use — complete manually once, then auto-login works

**SSID detection fails on macOS**
`airport` binary path may differ on newer macOS. Fallback to:
```bash
networksetup -getairportnetwork en0
# or for newer Macs:
networksetup -getairportnetwork en1
```
Update `get_current_ssid()` in `wifi_login.py` with the correct interface name.

**SSID detection fails on Windows**
Ensure WiFi adapter is enabled and `netsh wlan show interfaces` returns output. Run:
```powershell
netsh wlan show interfaces
```
