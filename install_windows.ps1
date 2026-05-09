# install_windows.ps1 — Register wifi_login.py as a Windows Task Scheduler task.
# Run as Administrator.

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$PythonExe = (Get-Command python).Source
$TaskName  = "WiFiAutoLogin"

Write-Host "Installing dependencies..."
& $PythonExe -m pip install -q -r "$ScriptDir\requirements.txt"

# Remove existing task if present
Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue

$Action = New-ScheduledTaskAction `
    -Execute $PythonExe `
    -Argument "`"$ScriptDir\wifi_login.py`" --config `"$ScriptDir\config.yaml`""

# Trigger: on network event (WLAN AutoConfig service start = network join)
$Trigger1 = New-ScheduledTaskTrigger -AtLogOn
$Trigger2 = New-ScheduledTaskTrigger -RepetitionInterval (New-TimeSpan -Minutes 1) -Once -At (Get-Date)

$Settings = New-ScheduledTaskSettingsSet `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 1) `
    -MultipleInstances IgnoreNew `
    -Hidden

$Principal = New-ScheduledTaskPrincipal `
    -UserId $env:USERNAME `
    -LogonType Interactive `
    -RunLevel Highest

Register-ScheduledTask `
    -TaskName  $TaskName `
    -Action    $Action `
    -Trigger   @($Trigger1, $Trigger2) `
    -Settings  $Settings `
    -Principal $Principal `
    -Description "Auto-login captive portal WiFi networks" | Out-Null

Write-Host "Task '$TaskName' registered. Runs at logon + every minute."
Write-Host "To run now: python `"$ScriptDir\wifi_login.py`""
