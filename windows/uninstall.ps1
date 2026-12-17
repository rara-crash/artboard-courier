# Remove the scheduled task only. Files and job results are left in place so
# the user can inspect them and delete the install directory deliberately.
$ErrorActionPreference = 'Stop'
$task = Get-ScheduledTask -TaskName 'ArtboardCourierBridge' -ErrorAction SilentlyContinue
if ($task) {
    if ($task.State -eq 'Running') { throw 'Artboard Courier task is running; wait for it to finish first' }
    Unregister-ScheduledTask -TaskName 'ArtboardCourierBridge' -Confirm:$false
    'task removed; install and jobs directories left in place'
} else {
    'task was not installed; no files removed'
}
