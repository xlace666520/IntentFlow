[CmdletBinding()]
param(
    [int]$Port = 8880, [switch]$NoBrowser, [switch]$CheckOnly,
    [switch]$AutoSetup, [switch]$AllowEnvironmentRepair,
    [switch]$AllowDependencyInstall, [switch]$AllowWebBuild,
    [switch]$AllowRepositoryPathRepair, [switch]$AllowDatabaseMigration,
    [switch]$AllowStopExisting, [string]$DataDirectory = '', [string]$LogDirectory = '',
    [switch]$PrepareOnly
)
$ErrorActionPreference = 'Stop'
$teachingRoot = Split-Path -Parent $PSScriptRoot
$teachingPython = Join-Path $teachingRoot '.venv\Scripts\python.exe'
$teachingData = Join-Path $teachingRoot '.intentflow-data'
$teachingProbe = Join-Path $PSScriptRoot 'launcher_probe.py'

function Invoke-Checked {
    param([string]$Executable, [string[]]$CommandArguments)
    & $Executable @CommandArguments | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "Command failed ($LASTEXITCODE): $Executable $($CommandArguments -join ' ')" }
}

function Get-EnvironmentProblem {
    if (-not (Test-Path -LiteralPath $teachingPython)) { return 'Independent .venv is missing.' }
    if ((Get-Item -LiteralPath (Join-Path $teachingRoot '.venv')).Attributes -band [IO.FileAttributes]::ReparsePoint) {
        throw 'Refusing a linked .venv. Use an independent environment in this directory.'
    }
    $savedPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        $result = & $teachingPython -B $teachingProbe environment 2>&1
        $probeExitCode = $LASTEXITCODE
    } finally { $ErrorActionPreference = $savedPreference }
    if ($probeExitCode -ne 0) { return "Independent .venv cannot run correctly: $($result -join ' ')" }
    Write-Host "Python environment: $result"
    return $null
}

function Get-MachinePython {
    $candidates = @()
    $pyLauncher = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($pyLauncher) {
        $candidates += @(& $pyLauncher.Source -0p 2>$null | ForEach-Object {
            if ($_ -match '((?:[A-Za-z]:[\\/]|\\\\).*?python(?:3)?\.exe)\s*$') { $Matches[1].Trim() }
        })
    }
    foreach ($name in @('python.exe', 'python3.exe')) {
        $command = Get-Command $name -ErrorAction SilentlyContinue
        if ($command) { $candidates += $command.Source }
    }
    foreach ($directory in @("$env:LOCALAPPDATA\Programs\Python", "$env:ProgramFiles\Python")) {
        if (Test-Path -LiteralPath $directory) {
            $candidates += @(Get-ChildItem -LiteralPath $directory -Filter python.exe -Recurse -File | Select-Object -ExpandProperty FullName)
        }
    }
    foreach ($candidate in ($candidates | Select-Object -Unique)) {
        # Never rebuild from a launcher inside this project's environment.
        if ($candidate.StartsWith((Join-Path $teachingRoot '.venv'), [StringComparison]::OrdinalIgnoreCase)) { continue }
        try {
            $version = & $candidate -B -c 'import sys; print(sys.version.split()[0]); sys.exit(0 if sys.version_info >= (3,11) else 1)' 2>$null
            if ($LASTEXITCODE -eq 0) { return $candidate }
        } catch {}
    }
    throw 'No usable machine Python 3.11+ found. Install Python with pip/venv, then retry.'
}

function Repair-TeachingEnvironment {
    $machinePython = Get-MachinePython
    $venvRoot = [IO.Path]::GetFullPath((Join-Path $teachingRoot '.venv'))
    if ([IO.Path]::GetDirectoryName($venvRoot) -ne [IO.Path]::GetFullPath($teachingRoot)) {
        throw 'Environment repair target is outside this teaching project.'
    }
    if (Test-Path -LiteralPath $venvRoot) {
        if ((Get-Item -LiteralPath $venvRoot).Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw 'Refusing to repair a linked .venv. Use an independent environment in this directory.'
        }
        $backup = "$venvRoot.backup-$(Get-Date -Format 'yyyyMMdd-HHmmss')-$([Guid]::NewGuid().ToString('N').Substring(0,8))"
        Move-Item -LiteralPath $venvRoot -Destination $backup
        Write-Host "Previous environment preserved: $backup"
    }
    Invoke-Checked $machinePython @('-B', '-m', 'venv', $venvRoot)
    Invoke-Checked $teachingPython @('-B', '-m', 'pip', 'install', '-r', (Join-Path $teachingRoot 'requirements-v02.txt'))
    $problem = Get-EnvironmentProblem
    if ($problem) { throw $problem }
}

function Test-WebBuildNeeded {
    $webRoot = Join-Path $teachingRoot 'apps\web'
    $dist = Join-Path $webRoot 'dist\index.html'
    if (-not (Test-Path -LiteralPath $dist)) { return $true }
    $inputs = @(Get-ChildItem -LiteralPath $webRoot -File | Where-Object {
        $_.Name -match '^(package.*\.json|.*config.*|index\.html)$'
    })
    $inputs += Get-Item -LiteralPath (Join-Path $teachingRoot 'intentflow_core\release.py')
    foreach ($directory in @('src', 'public')) {
        $source = Join-Path $webRoot $directory
        if (Test-Path -LiteralPath $source) { $inputs += @(Get-ChildItem -LiteralPath $source -Recurse -File) }
    }
    return [bool]($inputs | Where-Object { $_.LastWriteTimeUtc -gt (Get-Item -LiteralPath $dist).LastWriteTimeUtc } | Select-Object -First 1)
}

function Update-TeachingWebBuild {
    param([bool]$CanInstall)
    $npm = Get-Command npm.cmd -ErrorAction Stop
    $node = Get-Command node.exe -ErrorAction Stop
    Invoke-Checked $node.Source @('-e', 'const v=process.versions.node.split(String.fromCharCode(46)).map(Number); process.exit((v[0]===20&&v[1]>=19)||(v[0]===22&&v[1]>=12)||v[0]>22?0:1)')
    Push-Location -LiteralPath (Join-Path $teachingRoot 'apps\web')
    try {
        if ((Test-Path -LiteralPath 'node_modules') -and ((Get-Item -LiteralPath 'node_modules').Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw 'Refusing linked node_modules; use independent Web dependencies.'
        }
        if (-not (Test-Path -LiteralPath 'node_modules\.bin\vite.cmd') -or -not (Test-Path -LiteralPath 'node_modules\.bin\vue-tsc.cmd')) {
            if (-not $CanInstall) { throw 'Web dependencies missing; -AllowDependencyInstall is required.' }
            Invoke-Checked $npm.Source @('ci')
        }
        Invoke-Checked $npm.Source @('run', 'build')
    } finally { Pop-Location }
}

function Get-ControlPython {
    if (Test-Path -LiteralPath $teachingPython) {
        try {
            $base = & $teachingPython -B -c 'import sys; print(sys._base_executable); sys.exit(0 if sys.version_info >= (3,11) else 1)' 2>$null
            if ($LASTEXITCODE -eq 0 -and (Test-Path -LiteralPath ([string]$base))) { return ([string]$base).Trim() }
        } catch {}
    }
    return Get-MachinePython
}

function Invoke-Preparation {
    $canRepair = -not $CheckOnly -and ($AutoSetup -or $AllowEnvironmentRepair)
    $canInstall = -not $CheckOnly -and ($AutoSetup -or $AllowDependencyInstall)
    $canBuild = -not $CheckOnly -and ($AutoSetup -or $AllowWebBuild)
    $problem = Get-EnvironmentProblem
    if ($problem) {
        if (-not ($canRepair -and $canInstall)) { throw "$problem No files changed; run start-intentflow.cmd to set up." }
        Write-Host "Repairing environment: $problem"
        Repair-TeachingEnvironment
    }
    & $teachingPython -B $teachingProbe dependencies
    if ($LASTEXITCODE -ne 0) {
        if (-not $canInstall) { throw 'Python dependency import failed. No packages installed.' }
        Invoke-Checked $teachingPython @('-B', '-m', 'pip', 'install', '--force-reinstall', '-r', (Join-Path $teachingRoot 'requirements-v02.txt'))
        Invoke-Checked $teachingPython @('-B', $teachingProbe, 'dependencies')
    }
    # Application-code errors must not trigger package reinstallation.
    & $teachingPython -B $teachingProbe application
    if ($LASTEXITCODE -ne 0) { throw 'Application import failed. Inspect the code diagnostic above; no dependency reinstall was attempted for this error.' }
    if (-not (Get-Command git.exe -ErrorAction SilentlyContinue)) { throw 'Git is missing. Install Git and retry.' }
    if (Test-WebBuildNeeded) {
        if (-not $canBuild) { throw 'Web build is missing or stale. No build started; run start-intentflow.cmd to rebuild.' }
        Update-TeachingWebBuild -CanInstall $canInstall
    }
    Write-Host 'Web build: ready (Node/npm required only when rebuilding).'
}

function Invoke-IntentFlow {
    if ($Port -lt 1024 -or $Port -gt 65535) { throw 'Port must be between 1024 and 65535.' }
    $env:PYTHONUTF8 = '1'
    $env:PYTHONDONTWRITEBYTECODE = '1'
    $env:PYTHONPATH = "$teachingRoot;$teachingRoot\src"
    # Ignore ambient data/database locations; only explicit parameters select data.
    foreach ($name in @('INTENTFLOW_DATABASE_URL', 'INTENTFLOW_DATA_DIR',
        'INTENTFLOW_ALLOW_DATABASE_MIGRATION', 'INTENTFLOW_ALLOW_REPOSITORY_PATH_REPAIR',
        'INTENTFLOW_LAUNCHER_DATA_DIR', 'INTENTFLOW_LAUNCHER_ROOT', 'INTENTFLOW_LAUNCHER_TOKEN',
        'INTENTFLOW_LAUNCHER_INSTANCE', 'INTENTFLOW_LAUNCHER_PORT')) {
        Remove-Item "Env:$name" -ErrorAction SilentlyContinue
    }
    Push-Location -LiteralPath $teachingRoot
    try {
        $release = Get-Content -LiteralPath (Join-Path $teachingRoot 'intentflow_core\release.py') -Raw
        if ($release -notmatch '(?m)^VERSION\s*=\s*[\x22\x27]([^\x22\x27]+)') { throw 'Application version is missing.' }
        $teachingVersion = $Matches[1]
        Write-Host $teachingVersion
        if ($PrepareOnly) { Invoke-Preparation; return }
        $controlPython = Get-ControlPython
        $configArguments = @('-B', $teachingProbe, 'config', '--port', "$Port")
        if ($DataDirectory) { $configArguments += @('--data-directory', $DataDirectory) }
        if ($LogDirectory) { $configArguments += @('--log-directory', $LogDirectory) }
        $configJson = & $controlPython @configArguments
        if ($LASTEXITCODE -ne 0) { throw "Startup directory validation failed: $configJson" }
        $config = $configJson | ConvertFrom-Json
        if ($CheckOnly) {
            Invoke-Preparation
            Write-Host "Data: $($config.data); Logs: $($config.logs)"
            $probeArguments = @('-B', $teachingProbe, 'schema', '--data-directory', $config.data, '--log-directory', $config.logs)
            $schemaJson = & $teachingPython @probeArguments
            if ($LASTEXITCODE -ne 0) { throw "Database inspection failed: $schemaJson" }
            Write-Host "Database: $schemaJson"
            $schema = $schemaJson | ConvertFrom-Json
            if ($schema.state -eq 'ready') {
                Invoke-Checked $teachingPython @('-B', $teachingProbe, 'paths', '--data-directory', $config.data, '--log-directory', $config.logs)
            }
            Invoke-Checked $controlPython @('-B', $teachingProbe, 'instance', '--data-directory', $config.data, '--log-directory', $config.logs, '--port', "$Port")
            Write-Host "Check complete (read-only). Data: $($config.data); Logs: $($config.logs); URL: http://127.0.0.1:$Port"
            return
        }
        $runnerArguments = @('-B', (Join-Path $PSScriptRoot 'launcher_run.py'), '--version', $teachingVersion,
            '--data-directory', $config.data, '--log-directory', $config.logs, '--port', "$Port")
        foreach ($flag in @(@('NoBrowser', $NoBrowser, 'no-browser'), @('AutoSetup', $AutoSetup, 'auto-setup'),
            @('Environment', $AllowEnvironmentRepair, 'allow-environment-repair'),
            @('Dependencies', $AllowDependencyInstall, 'allow-dependency-install'),
            @('WebBuild', $AllowWebBuild, 'allow-web-build'), @('Paths', $AllowRepositoryPathRepair, 'allow-repository-path-repair'),
            @('Migration', $AllowDatabaseMigration, 'allow-database-migration'), @('Stop', $AllowStopExisting, 'allow-stop-existing'))) {
            if ($flag[1]) { $runnerArguments += '--' + $flag[2] }
        }
        & $controlPython @runnerArguments
        if ($LASTEXITCODE -ne 0) { throw 'IntentFlow startup failed; see the diagnostic above.' }
    } finally { Pop-Location }
}

if ($MyInvocation.InvocationName -ne '.') {
    try { Invoke-IntentFlow } catch {
        [Console]::Error.WriteLine($_.Exception.Message)
        exit 1
    }
}
