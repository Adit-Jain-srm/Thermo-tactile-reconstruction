# Full local Milestone-1 validation, run sequentially (never two Harbor jobs at once):
#   28 static checks -> Oracle x3 linux/amd64 -> Nop -> Oracle x3 linux/arm64
# Usage: powershell -File authoring_notes\tools\validate_all.ps1
$ErrorActionPreference = "Continue"
$project = "C:\Users\aditj\New Projects\Thermo-tactile-reconstruction"
Set-Location $project
$env:PATH = "$env:USERPROFILE\.local\bin;$env:PATH"
$env:PYTHONIOENCODING = "utf-8"
# Docker Desktop's stored Docker Hub login is broken on this machine; use a credential-free config.
$env:DOCKER_CONFIG = "$env:TEMP\docker-anon"
$jobs = "$project\authoring_notes\harbor_jobs"
$py = "$project\.venv\Scripts\python.exe"
$task = "tasks/thermotactile-reconstruction"

function Latest-Job { (Get-ChildItem $jobs -Directory | Sort-Object Name | Select-Object -Last 1).FullName }

Get-ChildItem -Recurse -Force $task | Where-Object { $_.Name -eq '__pycache__' } | Remove-Item -Recurse -Force
& $py authoring_notes\tools\normalize_eol.py | Select-Object -Last 1

Write-Output "VALIDATE: static checks"
& "C:\Program Files\Git\bin\bash.exe" "/c/Users/aditj/New Projects/Thermo-tactile-reconstruction/authoring_notes/tools/run_static_checks.sh"

foreach ($step in @(@{n="oracle-amd64"; a="oracle"; p="linux/amd64"; k=3},
                    @{n="nop-amd64"; a="nop"; p="linux/amd64"; k=1},
                    @{n="oracle-arm64"; a="oracle"; p="linux/arm64"; k=3})) {
    Write-Output "VALIDATE: $($step.n) start $(Get-Date -Format s)"
    $env:DOCKER_DEFAULT_PLATFORM = $step.p
    harbor run -p $task --agent $step.a -k $step.k -o $jobs 2>&1 | Select-Object -Last 8
    $job = Latest-Job
    Write-Output "VALIDATE: $($step.n) job $job"
    & $py authoring_notes\tools\inspect_job.py $job
    Write-Output "VALIDATE: $($step.n) done $(Get-Date -Format s)"
}
Write-Output "VALIDATE: ALL STEPS FINISHED"
