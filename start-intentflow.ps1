[CmdletBinding()]
param(
    [Parameter()]
    [string]$ProjectPath = (Join-Path ([Environment]::GetFolderPath('Desktop')) 'IntentFlowWorkspace'),

    [Parameter()]
    [switch]$NoLaunch,

    [Parameter()]
    [string]$TraePath
)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()
$env:PYTHONUTF8 = '1'

$repoRoot = $PSScriptRoot
$venvPath = Join-Path $repoRoot '.venv'
$venvPython = Join-Path $venvPath 'Scripts\python.exe'
$specify = Join-Path $venvPath 'Scripts\specify.exe'
$extensionPath = Join-Path $repoRoot 'extensions\intentflow'
$presetPath = Join-Path $repoRoot 'presets\intentflow'
$projectPathFull = [System.IO.Path]::GetFullPath($ProjectPath)

function Write-Step {
    param([string]$Message)
    Write-Host "`n==> $Message" -ForegroundColor Cyan
}

function Invoke-Checked {
    param(
        [Parameter(Mandatory)]
        [string]$FilePath,

        [Parameter()]
        [string[]]$ArgumentList = @()
    )

    & $FilePath @ArgumentList
    if ($LASTEXITCODE -ne 0) {
        throw "Command failed with exit code ${LASTEXITCODE}: $FilePath $($ArgumentList -join ' ')"
    }
}

try {
    Write-Host 'IntentFlow V0.1 one-click launcher' -ForegroundColor Green
    Write-Host "Source:    $repoRoot"
    Write-Host "Workspace: $projectPathFull"

    if (-not (Test-Path -LiteralPath $venvPython -PathType Leaf)) {
        Write-Step 'Creating the Python virtual environment'

        $pythonLauncher = Get-Command 'py.exe' -ErrorAction SilentlyContinue
        if ($pythonLauncher) {
            Invoke-Checked -FilePath $pythonLauncher.Source -ArgumentList @('-3', '-m', 'venv', $venvPath)
        }
        else {
            $pythonCommand = Get-Command 'python.exe' -ErrorAction SilentlyContinue
            if (-not $pythonCommand) {
                throw 'Python 3.11 or newer was not found. Install Python and run this launcher again.'
            }
            Invoke-Checked -FilePath $pythonCommand.Source -ArgumentList @('-m', 'venv', $venvPath)
        }
    }

    if (-not (Test-Path -LiteralPath $specify -PathType Leaf)) {
        Write-Step 'Installing the local Spec Kit checkout'
        Invoke-Checked -FilePath $venvPython -ArgumentList @(
            '-m', 'pip', 'install', '--disable-pip-version-check', '-e', $repoRoot
        )
    }
    else {
        Write-Step 'Reusing the installed Spec Kit CLI'
    }

    if (-not (Test-Path -LiteralPath $projectPathFull)) {
        New-Item -ItemType Directory -Path $projectPathFull -Force | Out-Null
    }
    if (-not (Test-Path -LiteralPath $projectPathFull -PathType Container)) {
        throw "Workspace is not a directory: $projectPathFull"
    }

    Push-Location $projectPathFull
    try {
        if (-not (Test-Path -LiteralPath '.specify' -PathType Container)) {
            Write-Step 'Initializing the official Spec Kit Trae integration'
            Invoke-Checked -FilePath $specify -ArgumentList @(
                'init', '--here', '--force', '--non-interactive',
                '--integration', 'trae', '--ignore-agent-tools', '--script', 'py'
            )
        }
        else {
            Write-Step 'Reusing the existing Spec Kit workspace'
        }

        if (-not (Test-Path -LiteralPath '.specify\extensions\intentflow\extension.yml' -PathType Leaf)) {
            Write-Step 'Installing the IntentFlow extension'
            Invoke-Checked -FilePath $specify -ArgumentList @('extension', 'add', '--dev', $extensionPath)
        }
        else {
            Write-Step 'IntentFlow extension is already installed'
        }

        if (-not (Test-Path -LiteralPath '.specify\presets\intentflow\preset.yml' -PathType Leaf)) {
            Write-Step 'Installing the IntentFlow preset'
            Invoke-Checked -FilePath $specify -ArgumentList @('preset', 'add', '--dev', $presetPath)
        }
        else {
            Write-Step 'IntentFlow preset is already installed'
        }

        $requiredSkills = @(
            'speckit-intentflow-field',
            'speckit-intentflow-propose',
            'speckit-intentflow-intent',
            'speckit-intentflow-verify',
            'speckit-intentflow-outcome'
        )
        $missingSkills = @(
            $requiredSkills | Where-Object {
                -not (Test-Path -LiteralPath ".trae\skills\$_\SKILL.md" -PathType Leaf)
            }
        )
        if ($missingSkills.Count -gt 0) {
            throw "Trae skills were not generated: $($missingSkills -join ', ')"
        }
    }
    finally {
        Pop-Location
    }

    Write-Step 'IntentFlow is ready'
    Write-Host 'Start in Trae with: /speckit-intentflow-field' -ForegroundColor Green

    if (-not $NoLaunch) {
        $traeCandidates = @()
        if ($TraePath) {
            $traeCandidates += [System.IO.Path]::GetFullPath($TraePath)
        }
        $traeCommand = Get-Command 'trae.exe' -ErrorAction SilentlyContinue
        if ($traeCommand) {
            $traeCandidates += $traeCommand.Source
        }
        if ($env:LOCALAPPDATA) {
            $traeCandidates += (Join-Path $env:LOCALAPPDATA 'Programs\Trae\Trae.exe')
            $traeCandidates += (Join-Path $env:LOCALAPPDATA 'Trae\Trae.exe')
            $traeCandidates += (Join-Path $env:LOCALAPPDATA 'Programs\Trae CN\Trae CN.exe')
            $traeCandidates += (Join-Path $env:LOCALAPPDATA 'Trae CN\Trae CN.exe')
        }
        if ($env:ProgramFiles) {
            $traeCandidates += (Join-Path $env:ProgramFiles 'Trae\Trae.exe')
            $traeCandidates += (Join-Path $env:ProgramFiles 'Trae CN\Trae CN.exe')
        }
        if (${env:ProgramFiles(x86)}) {
            $traeCandidates += (Join-Path ${env:ProgramFiles(x86)} 'Trae\Trae.exe')
            $traeCandidates += (Join-Path ${env:ProgramFiles(x86)} 'Trae CN\Trae CN.exe')
        }

        $traeExecutable = $traeCandidates | Where-Object {
            $_ -and (Test-Path -LiteralPath $_ -PathType Leaf)
        } | Select-Object -First 1

        if ($traeExecutable) {
            Write-Step 'Opening the workspace in Trae'
            Write-Host "Trae: $traeExecutable"
            Start-Process -FilePath $traeExecutable -ArgumentList @($projectPathFull)
        }
        else {
            Write-Warning "Trae was not found. Open this folder manually in Trae: $projectPathFull"
        }
    }

    exit 0
}
catch {
    Write-Host "`nIntentFlow startup failed: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
