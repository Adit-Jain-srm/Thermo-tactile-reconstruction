# Run local Milestone 1 gates on the working tree. A failed gate stops the run.
$ErrorActionPreference = 'Stop'
$project = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$task = 'tasks/thermotactile-reconstruction'
$python = Join-Path $project '.venv/Scripts/python.exe'
$gitDir = Split-Path (Get-Command git.exe).Source -Parent
$bash = Join-Path $gitDir '../bin/bash.exe'
$jobs = Join-Path $project ('authoring_notes/harbor_jobs/validation-' + [guid]::NewGuid().ToString('N'))
$originalBytecode = $env:PYTHONDONTWRITEBYTECODE
$originalEncoding = $env:PYTHONIOENCODING
$originalPlatform = $env:DOCKER_DEFAULT_PLATFORM

Push-Location $project
try {
    $env:PYTHONDONTWRITEBYTECODE = '1'
    $env:PYTHONIOENCODING = 'utf-8'
    & $python authoring_notes/tools/verify_guidelines.py
    if ($LASTEXITCODE -ne 0) { throw 'Task structure or input integrity check failed' }
    & $bash authoring_notes/tools/run_static_checks.sh
    if ($LASTEXITCODE -ne 0) { throw 'Bootcamp static checks failed' }

    $checksumArgs = @()
    foreach ($arch in 'amd64', 'arm64') {
        $env:DOCKER_DEFAULT_PLATFORM = "linux/$arch"
        foreach ($agent in 'oracle', 'nop') {
            $attempts = if ($agent -eq 'oracle') { 3 } else { 1 }
            $reward = if ($agent -eq 'oracle') { 1 } else { 0 }
            $name = "$agent-$arch"
            & harbor run -p $task --agent $agent -k $attempts --jobs-dir $jobs --job-name $name
            if ($LASTEXITCODE -ne 0) { throw "Harbor failed for $name" }
            $job = Join-Path $jobs $name
            & $python authoring_notes/tools/inspect_job.py $job --reward $reward --attempts $attempts @checksumArgs
            if ($LASTEXITCODE -ne 0) { throw "Unexpected trial results for $name" }
            if (-not $checksumArgs.Count) {
                $first = Get-ChildItem -LiteralPath $job -Directory | Select-Object -First 1
                $trial = Get-Content -LiteralPath (Join-Path $first.FullName 'result.json') -Raw | ConvertFrom-Json
                $checksumArgs = @('--expected-checksum', $trial.task_checksum)
            }
        }
    }
    Write-Output "All local gates passed. Harbor results in $jobs"
} finally {
    $env:DOCKER_DEFAULT_PLATFORM = $originalPlatform
    $env:PYTHONDONTWRITEBYTECODE = $originalBytecode
    $env:PYTHONIOENCODING = $originalEncoding
    Pop-Location
}
