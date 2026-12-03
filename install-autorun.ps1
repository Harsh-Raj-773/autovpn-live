# Registers a Windows scheduled task that refreshes the live VPN list
# 1 minute after you log in and 1 minute after the PC wakes from sleep.
# Runs as you (no admin rights for the task itself). Remove with uninstall-autorun.bat.
$ErrorActionPreference = 'Stop'
$dir  = $PSScriptRoot
$name = 'AutoVPN live list refresh'

$py = Get-Command pyw.exe -ErrorAction SilentlyContinue
if ($py) { $exe = $py.Source; $pyArgs = "-3 `"$dir\prune.py`"" }
else {
  $py = Get-Command pythonw.exe -ErrorAction SilentlyContinue
  if (-not $py) { Write-Host "Python not found. Install Python 3 (Microsoft Store or python.org) and run this again."; exit 1 }
  $exe = $py.Source; $pyArgs = "`"$dir\prune.py`""
}

$action = New-ScheduledTaskAction -Execute $exe -Argument $pyArgs -WorkingDirectory $dir
$logon  = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
$logon.Delay = 'PT1M'
$cls  = Get-CimClass -ClassName MSFT_TaskEventTrigger -Namespace Root/Microsoft/Windows/TaskScheduler
$wake = $cls | New-CimInstance -ClientOnly
$wake.Enabled = $true
$wake.Delay = 'PT1M'
$wake.Subscription = "<QueryList><Query Id='0' Path='System'><Select Path='System'>*[System[Provider[@Name='Microsoft-Windows-Power-Troubleshooter'] and EventID=1]]</Select></Query></QueryList>"
$settings  = New-ScheduledTaskSettingsSet -StartWhenAvailable -RunOnlyIfNetworkAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 10) -MultipleInstances IgnoreNew
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited

try {
  Register-ScheduledTask -TaskName $name -Action $action -Trigger @($logon, $wake) -Settings $settings -Principal $principal -Force | Out-Null
} catch {
  Write-Host "Windows refused to create the task: $($_.Exception.Message)"
  Write-Host "Right-click install-autorun.bat and choose 'Run as administrator', then try again."
  exit 1
}
Write-Host "Done. The list will refresh 1 minute after you log in or wake the PC."
Write-Host "Running it once now..."
Start-ScheduledTask -TaskName $name
