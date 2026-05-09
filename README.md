# WiFi Auto-Login

Auto-login captive portal WiFi networks on **macOS** and **Windows**.

Detects current SSID → probes for captive portal → parses login form → submits credentials automatically.

---

## Requirements

- Python 3.8+
- pip

```bash
pip install -r requirements.txt
```

---

## Setup

### 1. Find your portal's field selectors

Connect to the WiFi. When the captive portal opens in browser:

1. Right-click username field → **Inspect**
2. Note the `name` or `id` attribute on the `<input>` element
3. Repeat for password field

### 2. Edit `config.yaml`

```yaml
portals:
  - ssid: "YourWiFiName"
    portal_url: "http://10.0.0.1/login"
    fields:
      username: "input[name='username']"
      password: "input[name='password']"
    credentials:
      username: "youruser"
      password: "yourpassword"
```

### 3. Test

```bash
# Dry-run (no form submission)
python wifi_login.py --ssid "YourWiFiName" --dry-run -v

# Real run
python wifi_login.py -v
```

---

## Auto-Run

### macOS

```bash
bash install_mac.sh
```

Installs a LaunchAgent that triggers on network change and at login.

Logs: `/tmp/wifi-autologin.log`

### Windows

Run PowerShell as Administrator:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\install_windows.ps1
```

Registers a Task Scheduler task at logon + every minute.

---

## Cancel Auto-Run

### macOS

```bash
# Remove
launchctl unload ~/Library/LaunchAgents/com.user.wifi-autologin.plist
rm ~/Library/LaunchAgents/com.user.wifi-autologin.plist

# Temporarily pause
launchctl unload ~/Library/LaunchAgents/com.user.wifi-autologin.plist

# Re-enable
launchctl load -w ~/Library/LaunchAgents/com.user.wifi-autologin.plist
```

### Windows

```powershell
# Remove
Unregister-ScheduledTask -TaskName "WiFiAutoLogin" -Confirm:$false

# Temporarily disable / re-enable
Disable-ScheduledTask -TaskName "WiFiAutoLogin"
Enable-ScheduledTask  -TaskName "WiFiAutoLogin"
```

---

## CLI Reference

| Flag | Description |
|------|-------------|
| `-c`, `--config PATH` | Path to config file (default: `./config.yaml`) |
| `--ssid NAME` | Override SSID detection |
| `--dry-run` | Detect portal only, skip submission |
| `-v`, `--verbose` | Debug logging |

---

## Files

| File | Purpose |
|------|---------|
| `wifi_login.py` | Main tool |
| `config.yaml` | Portal definitions (SSID → credentials + selectors) |
| `install_mac.sh` | macOS LaunchAgent installer |
| `install_windows.ps1` | Windows Task Scheduler installer |
| `user_manual.md` | Full user manual with troubleshooting |
