<#
.SYNOPSIS
    Lanceur operationnel unifie Supela-K3-Omega Premium (PowerShell 5.1 & 7.x).
    Mode lecture seule par defaut ; -Export exige -Apply et un chemin hors racine/.git.
#>
[CmdletBinding()]
param(
    [ValidateSet("Audit", "Markdown", "Law", "Tooling", "Export", "PublishCheck")]
    [string]$Action = "Audit",
    [string]$Scale = "MICRO",
    [string]$OutputDir = "",
    [switch]$Apply
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
Push-Location $RepoRoot
try {
    switch ($Action) {
        "Audit" {
            & python -m supela_omega.premium_ops --mode audit --scale $Scale
            exit $LASTEXITCODE
        }
        "Markdown" {
            & python -m supela_omega.premium_ops --mode markdown --scale $Scale
            exit $LASTEXITCODE
        }
        "Law" {
            & python -m supela_omega.premium_ops --mode law --scale $Scale --terre 1.0 --ciel 1.0 --turbulences "0.0" --nano-deltas "0.0"
            exit $LASTEXITCODE
        }
        "Tooling" {
            & python -m supela_omega.premium_ops --mode tooling
            exit $LASTEXITCODE
        }
        "PublishCheck" {
            $pubScript = Join-Path $RepoRoot "publish_supela_local.ps1"
            & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $pubScript
            exit $LASTEXITCODE
        }
        "Export" {
            if (-not $Apply) {
                Write-Error "FAIL_CLOSED: L'action Export ecrit des fichiers et exige -Apply avec -OutputDir."
                exit 1
            }
            if ([string]::IsNullOrWhiteSpace($OutputDir)) {
                Write-Error "FAIL_CLOSED: -OutputDir est obligatoire pour -Action Export."
                exit 1
            }
            $resolvedOut = [System.IO.Path]::GetFullPath($OutputDir)
            if ($resolvedOut -eq $RepoRoot -or $resolvedOut -like "$RepoRoot\.git*") {
                Write-Error "FAIL_CLOSED: -OutputDir ne peut pas cibler la racine du depot ni .git."
                exit 1
            }
            & python -m supela_omega.premium_ops --mode export --scale $Scale --output-dir $resolvedOut
            exit $LASTEXITCODE
        }
    }
}
finally {
    Pop-Location
}
