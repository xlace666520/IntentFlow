[CmdletBinding()]
param([int]$Port = 8765, [switch]$NoBrowser)
$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
$repoRoot = $PSScriptRoot
$python = Join-Path $repoRoot '.venv\Scripts\python.exe'
function Invoke-Checked {
    param([string]$Executable, [string[]]$Arguments)
    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Command failed: $Executable (exit $LASTEXITCODE)" }
}
try {
    if ($Port -lt 1024 -or $Port -gt 65535) { throw 'Port must be between 1024 and 65535' }
    Push-Location $repoRoot
    try {
        Write-Host 'IntentFlow V0.2 - Independent Engineering Workbench' -ForegroundColor Green
        if (-not (Test-Path -LiteralPath $python)) {
            $launcher = Get-Command py.exe -ErrorAction SilentlyContinue
            if ($launcher) { Invoke-Checked $launcher.Source @('-3', '-m', 'venv', (Join-Path $repoRoot '.venv')) }
            else {
                $launcher = Get-Command python.exe -ErrorAction Stop
                Invoke-Checked $launcher.Source @('-m', 'venv', (Join-Path $repoRoot '.venv'))
            }
        }
        Invoke-Checked $python @('-c', 'import sys; assert sys.version_info >= (3,11)')
        & $python -c "import importlib.util,sys; sys.exit(0 if all(importlib.util.find_spec(m) for m in ['fastapi','uvicorn','sqlalchemy','pydantic','jsonschema','yaml','httpx']) else 1)"
        if ($LASTEXITCODE -ne 0) {
            Invoke-Checked $python @('-m', 'pip', 'install', '-r', (Join-Path $repoRoot 'requirements-v02.txt'))
        }
        $dist = Join-Path $repoRoot 'apps\web\dist\index.html'
        if (-not (Test-Path -LiteralPath $dist)) {
            Write-Host 'Building Web UI. First run needs Node.js 20.19+/22.12+ and network access.'
            $npm = Get-Command npm.cmd -ErrorAction Stop
            Push-Location (Join-Path $repoRoot 'apps\web')
            try {
                Invoke-Checked $npm.Source @('ci')
                Invoke-Checked $npm.Source @('run', 'build')
            } finally { Pop-Location }
        }
        $url = "http://127.0.0.1:$Port"
        $health = $null
        try { $health = Invoke-RestMethod "$url/api/health" -TimeoutSec 2 } catch {}
        if ($health) {
            if ($health.version -ne '0.2.0') { throw "Port $Port is occupied by another application." }
            if (-not $NoBrowser) { Start-Process $url }
            Write-Host "Already running: $url"
            return
        }
        $logDir = Join-Path $repoRoot '.intentflow-data'
        New-Item -ItemType Directory -Path $logDir -Force | Out-Null
        $serverProcess = Start-Process -FilePath $python -WorkingDirectory $repoRoot -ArgumentList @('-m','uvicorn','apps.api.main:app','--host','127.0.0.1','--port',"$Port") -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logDir "server-$Port.log") -RedirectStandardError (Join-Path $logDir "server-$Port-error.log")
        try {
            for ($attempt = 0; $attempt -lt 40; $attempt++) {
                if ($serverProcess.HasExited) { throw "API exited. See $logDir\server-$Port-error.log" }
                try { $health = Invoke-RestMethod "$url/api/health" -TimeoutSec 1 } catch {}
                if ($health -and $health.version -eq '0.2.0') { break }
                Start-Sleep -Milliseconds 250
            }
            if (-not $health) { throw 'API did not become ready in time. Inspect the server log.' }
            Write-Host "Ready: $url" -ForegroundColor Green
            Write-Host 'Keep this window open. Ctrl+C stops the server. No Trae or LLM required.'
            if (-not $NoBrowser) { Start-Process $url }
            Wait-Process -Id $serverProcess.Id
        } finally {
            if (-not $serverProcess.HasExited) { Stop-Process -Id $serverProcess.Id }
        }
    } finally { Pop-Location }
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
}
