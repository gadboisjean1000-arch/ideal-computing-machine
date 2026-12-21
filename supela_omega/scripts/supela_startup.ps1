<#
.SYNOPSIS
    Integration additive au demarrage de session Windows pour Supela-K3-Omega.
    Ne modifie jamais les autres programmes au demarrage deja presents sur le PC.
    Mode -DryRun par defaut pour Install/Uninstall ; -Apply explicite requis.
#>
[CmdletBinding()]
param(
    [ValidateSet("Status", "RunOnce", "Install", "Uninstall")]
    [string]$Action = "Status",
    [string]$TaskName = "SupelaK3OmegaLogonCheck",
    [string]$Scale = "MICRO",
    [string]$LogDir = "",
    [switch]$Standalone,
    [switch]$Apply
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if ($TaskName -notmatch '^[A-Za-z0-9_-]+$') {
    Write-Error "FAIL_CLOSED: TaskName invalide ('$TaskName')."
    exit 1
}

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path

function Get-DefaultLogDir {
    $base = $env:LOCALAPPDATA
    if ([string]::IsNullOrWhiteSpace($base)) {
        $base = $env:XDG_STATE_HOME
    }
    if ([string]::IsNullOrWhiteSpace($base)) {
        $homeDir = $env:HOME
        if (-not [string]::IsNullOrWhiteSpace($homeDir)) {
            $base = Join-Path $homeDir ".local/state"
        }
    }
    if ([string]::IsNullOrWhiteSpace($base)) {
        $base = [System.IO.Path]::GetTempPath()
    }
    return Join-Path (Join-Path $base "SupelaK3Omega") "logs"
}

function Test-IsInsideRepo {
    param(
        [string]$Candidate,
        [string]$Root
    )
    $normCandidate = [System.IO.Path]::GetFullPath($Candidate).TrimEnd([char[]]@('\', '/'))
    $normRoot = [System.IO.Path]::GetFullPath($Root).TrimEnd([char[]]@('\', '/'))
    if ([string]::Equals($normCandidate, $normRoot, [System.StringComparison]::OrdinalIgnoreCase)) {
        return $true
    }
    foreach ($sep in @([System.IO.Path]::DirectorySeparatorChar, [System.IO.Path]::AltDirectorySeparatorChar)) {
        if ($normCandidate.StartsWith($normRoot + $sep, [System.StringComparison]::OrdinalIgnoreCase)) {
            return $true
        }
    }
    return $false
}

if ([string]::IsNullOrWhiteSpace($LogDir)) {
    $LogDir = Get-DefaultLogDir
}
$ResolvedLogDir = [System.IO.Path]::GetFullPath($LogDir)
if (Test-IsInsideRepo -Candidate $ResolvedLogDir -Root $RepoRoot) {
    Write-Error "FAIL_CLOSED: LogDir doit etre situe hors du depot Git ('$ResolvedLogDir')."
    exit 1
}

$LatestLogPath = Join-Path $ResolvedLogDir "startup_latest.json"

function Get-PythonExecutable {
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $cmd3 = Get-Command python3 -ErrorAction SilentlyContinue
    if ($cmd3) { return $cmd3.Source }
    return "python"
}

switch ($Action) {
    "Status" {
        $taskExists = $false
        $taskState = "NOT_REGISTERED_OR_UNREADABLE"
        try {
            $taskObj = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
            if ($taskObj) {
                $taskExists = $true
                $taskState = [string]$taskObj.State
            } else {
                $taskState = "NOT_REGISTERED"
            }
        }
        catch {
            $taskState = "UNREADABLE_IN_SANDBOX"
        }

        $statusObj = [ordered]@{
            schema = "supela-windows-startup-status/v1"
            task_name = $TaskName
            task_registered = $taskExists
            task_state = $taskState
            repo_root = $RepoRoot
            log_dir = $ResolvedLogDir
            latest_log_exists = (Test-Path -LiteralPath $LatestLogPath)
            standalone = [bool]$Standalone
            additive_only = $true
        }
        $statusObj | ConvertTo-Json -Depth 4
        exit 0
    }
    "RunOnce" {
        New-Item -ItemType Directory -Force -Path $ResolvedLogDir | Out-Null
        $env:SERENA_USAGE_REPORTING = "false"
        $py = Get-PythonExecutable
        $pyArgs = @("-m", "supela_omega.premium_ops", "--mode", "audit", "--repo-root", $RepoRoot, "--scale", $Scale)
        if ($Standalone) {
            $pyArgs += "--standalone"
        }
        Push-Location $RepoRoot
        try {
            $output = & $py @pyArgs
            $exitCode = $LASTEXITCODE
            ($output -join "`n") | Set-Content -LiteralPath $LatestLogPath -Encoding UTF8
            $output
            exit $exitCode
        }
        finally {
            Pop-Location
        }
    }
    "Install" {
        $scriptPath = (Resolve-Path $MyInvocation.MyCommand.Path).Path
        $psArgs = "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$scriptPath`" -Action RunOnce -Scale $Scale -LogDir `"$ResolvedLogDir`""
        if ($Standalone) {
            $psArgs += " -Standalone"
        }

        if (-not $Apply) {
            $preview = [ordered]@{
                mode = "DRY_RUN"
                action = "Install"
                task_name = $TaskName
                trigger = "AtLogOn ($env:USERNAME)"
                executable = "powershell.exe"
                arguments = $psArgs
                touches_other_startup_items = $false
                note = "Relancer avec -Apply pour enregistrer la tache planifiee utilisateur."
            }
            $preview | ConvertTo-Json -Depth 4
            exit 0
        }

        $actionObj = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $psArgs -WorkingDirectory $RepoRoot
        $triggerObj = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
        $settingsObj = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable
        $principalObj = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Limited
        Register-ScheduledTask -TaskName $TaskName -Action $actionObj -Trigger $triggerObj -Settings $settingsObj -Principal $principalObj -Description "Audit additif Supela-K3-Omega au demarrage de session utilisateur." -Force | Out-Null

        Write-Output "INSTALLED_TASK:$TaskName (AtLogOn, additive-only)"
        exit 0
    }
    "Uninstall" {
        if (-not $Apply) {
            $preview = [ordered]@{
                mode = "DRY_RUN"
                action = "Uninstall"
                task_name = $TaskName
                touches_other_startup_items = $false
                note = "Relancer avec -Apply pour supprimer uniquement $TaskName."
            }
            $preview | ConvertTo-Json -Depth 4
            exit 0
        }
        $existing = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
        if ($existing) {
            Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
            Write-Output "UNINSTALLED_TASK:$TaskName"
        } else {
            Write-Output "TASK_NOT_FOUND:$TaskName"
        }
        exit 0
    }
}
