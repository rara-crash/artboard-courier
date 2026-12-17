# Artboard Courier - interactive-session job runner (no window).
# Reads request.txt (one job id), refuses to launch Illustrator if it is
# not already running in this session, then runs the JSX via COM/VBScript.
$ErrorActionPreference = 'Stop'
$base = Split-Path -Parent $MyInvocation.MyCommand.Path
$id = (Get-Content (Join-Path $base 'request.txt') -Raw).Trim()
if ($id -notmatch '^[A-Za-z0-9_-]+$') { exit 2 }
$jsx = Join-Path $base ("jobs\$id.jsx")
$result = Join-Path $base ("jobs\$id.result.txt")
$tmp = "$result.tmp"
function Finish([string]$text) {
    [IO.File]::WriteAllText($tmp, $text, (New-Object Text.UTF8Encoding $false))
    Move-Item -Force $tmp $result
}
try {
    $session = [Diagnostics.Process]::GetCurrentProcess().SessionId
    $ai = Get-Process Illustrator -ErrorAction SilentlyContinue |
        Where-Object { $_.SessionId -eq $session }
    if (-not $ai) { Finish "ERROR: Illustrator is not running in session $session (Artboard Courier never launches it)"; exit 0 }
    if (-not (Test-Path $jsx)) { Finish "ERROR: job file missing"; exit 0 }
    $p = Start-Process cscript.exe -ArgumentList @('//nologo', (Join-Path $base 'runner.vbs'), $jsx, $tmp) -WindowStyle Hidden -PassThru -Wait
    if (Test-Path $tmp) { Move-Item -Force $tmp $result }
    else { Finish "ERROR: runner produced no result (exit $($p.ExitCode))" }
} catch {
    Finish ("ERROR: " + $_.Exception.Message)
}
