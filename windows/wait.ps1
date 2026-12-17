# Called over SSH (session 0): queue one job, start the interactive task,
# wait for the result file, print it base64-encoded. The client makes one SSH call.
param([Parameter(Mandatory=$true)][string]$Id, [int]$TimeoutSec = 60)
$ErrorActionPreference = 'Stop'
if ($Id -notmatch '^[A-Za-z0-9_-]+$') { throw 'bad id' }
$base = Split-Path -Parent $MyInvocation.MyCommand.Path
$result = Join-Path $base ("jobs\$Id.result.txt")
if (Test-Path $result) { Remove-Item $result }
$task = Get-ScheduledTask -TaskName 'ArtboardCourierBridge'
if ($task.State -eq 'Running') { throw 'Artboard Courier task already running' }
[IO.File]::WriteAllText((Join-Path $base 'request.txt'), $Id, (New-Object Text.UTF8Encoding $false))
Start-ScheduledTask -TaskName 'ArtboardCourierBridge'
$deadline = (Get-Date).AddSeconds($TimeoutSec)
while ((Get-Date) -lt $deadline) {
    if (Test-Path $result) {
        Start-Sleep -Milliseconds 200
        [Convert]::ToBase64String([IO.File]::ReadAllBytes($result))
        exit 0
    }
    Start-Sleep -Milliseconds 300
}
throw "timeout after $TimeoutSec s; job may still be running, do not retry automatically"
