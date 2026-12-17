# Register one on-demand interactive task for the current Windows user.
# No administrator rights, trigger, polling service, or network listener.
$ErrorActionPreference = 'Stop'
$base = Split-Path -Parent $MyInvocation.MyCommand.Path
New-Item -ItemType Directory -Force (Join-Path $base 'jobs') | Out-Null
$action = New-ScheduledTaskAction -Execute 'wscript.exe' -Argument ('"' + (Join-Path $base 'hidden.vbs') + '"')
$user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 5) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName 'ArtboardCourierBridge' -Action $action -Principal $principal -Settings $settings -Description 'Artboard Courier on-demand desktop runner (no trigger)' -Force | Out-Null
'installed'
